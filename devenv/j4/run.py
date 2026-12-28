"""J4's scenarios on a test Home Assistant instance (docs/en/testing/reports/README.md).

Usage: scripts/env.sh python devenv/j4/run.py ID... — with HA_INSTANCE set (default 1). Each
scenario starts and ends from a clean state; its result is printed and appended, with its
evidence, to research/<date>-j4-results.md (git-ignored) or the file J4_RESULTS names.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import pathlib
import sys
import time
import traceback

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import contextlib
from itertools import pairwise
from urllib.parse import quote

import fahrenheit
import history_copy
from lib import CONTAINER, DEPLOYED_COMMIT, HA, ROLE_ENTITY, ROOT, SIGNALS, ssh
from options import (
    BASE_GATEWAY,
    CIRCUIT_ASKS,
    CIRCUIT_ASKS_ENTITY,
    CIRCUIT_ASKS_NEED,
    CORRECTION_NOT_OFFERED,
    CORRECTION_OFFERED,
    CUTOFF_FIELDS,
    GATEWAY_ITEMS,
    LINK_BACK_REPEAT_S,
    REMOVE_CIRCUIT,
    VT_HELPER,
    VT_OFF_HOLD_ATTRIBUTE,
    VT_OFF_HOLD_S,
    VT_OFF_HOLD_SOURCE_ATTRIBUTE,
    hold_in_force,
)
from page_checks import (
    WINDOWS,
    burn_windows,
    burns_problems,
    curve_problems,
    days_problems,
    diagnosis_problems,
    draft_problems,
    hot_water_problems,
    installation_problems,
    refusal_problems,
    request_problems,
    restarts_problems,
    sum_problems,
    window_problems,
)
from walk import (
    CONTROL_BLOCKED,
    PAGE_TRIES,
    PAGE_WAIT_S,
    options_shown,
    options_texts,
    page_view,
    save_options,
)

# I11.1: the tick in "Control mode" that switches control; asked again while the entry is not
# running yet, every SWITCH_WAIT_S for SWITCH_TRIES saves.
CONTROL_ON = "control_on"
SWITCH_TRIES = 6
SWITCH_WAIT_S = 5.0

RESULTS = pathlib.Path(
    os.environ.get("J4_RESULTS")
    or ROOT / "research" / f"{dt.datetime.now(dt.UTC):%Y-%m-%d}-j4-results.md"
)
LOWEST = 20.0
SAFE = [("setpoint", LOWEST), ("ch", True), ("setpoint", 0)]
# L43 (J4 on qas 69ece67): the clean state ends once the plugin's boiler data are fresh and no
# hand-back is owed — after a link lost in the scenario, fresh for as long as the plugin waits
# before it takes the boiler again (I13.2, two control steps more) — read every SETTLE_POLL_S, at
# most SETTLE_LIMIT_S; what is left then is said, and no scenario starts on it.
SETTLE_POLL_S = 10.0
SETTLE_LIMIT_S = 900.0
LINK_BACK_S = LINK_BACK_REPEAT_S + 20.0
# The control state's ``hand_back_confirmation`` while a hand-back is owed (``core/hand_back.py``).
OWED = frozenset({"waiting", "not_confirmed"})
TRACE = 310
ZONES = (("zone_living", 20.5), ("zone_bedroom", 19.5), ("zone_bath", 22.0))


# The commit the instance was deployed from, GitHub's: lib has checked that the runner's files
# here are that commit's, so every result names the code it tested (J4 of 2026-10-14; W39).
CODE = DEPLOYED_COMMIT[:8]


def append_result(text: str) -> None:
    with RESULTS.open("a") as f:
        f.write(text)


class Run:
    def __init__(self, ha: HA, ent: dict[str, str]) -> None:
        self.ha, self.ent = ha, ent
        self.notes: list[str] = []
        self.ok = True

    def check(self, cond: bool, what: str) -> bool:
        self.notes.append(("ok   " if cond else "FAIL ") + what)
        self.ok &= bool(cond)
        return bool(cond)

    def note(self, what: str) -> None:
        self.notes.append("     " + what)

    async def st(self, key: str) -> dict:
        return await self.ha.state(self.ent.get(key, key)) or {"state": None, "attributes": {}}

    async def s(self, key: str):
        return (await self.st(key))["state"]

    async def attr(self, key: str, name: str):
        return (await self.st(key))["attributes"].get(name)

    async def vt_off_hold(self) -> float:
        """I26.2: the plugin's hold of VT's "off" in force, in seconds, from Control state's
        ``vt_off_hold_s`` — 0 s included: VT's "off" applied at once; ``VT_OFF_HOLD_S`` where it
        shows none (a plugin from before I26) or no finite number of 0 or more
        (``options.hold_in_force``) —, noted with where it comes from, so a scenario's waits
        follow a learned hold."""
        shown = (await self.st("control_state")).get("attributes") or {}
        raw = shown.get(VT_OFF_HOLD_ATTRIBUTE)
        hold = hold_in_force(raw)
        source = shown.get(VT_OFF_HOLD_SOURCE_ATTRIBUTE)
        said = (
            f"from {source}" if raw is not None and hold == raw else f"shown {raw!r}: the default"
        )
        self.note(f"the hold of VT's 'off' in force: {hold:g} s ({said})")
        return hold

    async def sim(self, service: str, **data):
        return await self.ha.call("boiler_sim", service, **data)

    async def switch(self, on: bool, refusal_ok: bool = False):
        """Control switched as an administrator does it (I11.5, plan-i11-control-switch.md): "Control
        mode", "Control on", saved — nothing else switches it but an automation's action, which
        the runner, a person's token, may not call. The tick must be asked: while the entry is
        not running (just after a reload) it is not shown, and the save is tried again for up to
        30 s rather than passing silently (the test session's review of 2026-11-22). A refusal —
        the window "Control not switched on" — comes back with its ``errors`` and the blocker's
        text where the scenario expects one (``refusal_ok``), and raises otherwise."""
        d: dict = {}
        for _attempt in range(SWITCH_TRIES):
            entry = await self.ha.entry("vtherm_smart_boiler")
            d = await save_options(
                self.ha.rest,
                entry["entry_id"],
                {CONTROL_ON: on},
                ("mode",),
                required=[CONTROL_ON],
                strict=False,
            )
            if d.get("type") != "not_asked":
                break
            await self.ha.wait(SWITCH_WAIT_S)
        errors = d.get("errors")
        if errors and not (refusal_ok and errors.get(CONTROL_ON) == CONTROL_BLOCKED):
            raise RuntimeError(f"control not switched {'on' if on else 'off'}: {errors}")
        return d

    async def journal(self, since: float) -> list[str]:
        """The plugin's journal since ``since`` (seconds, the runner's clock, a few seconds of
        slack for the instance's), by kind — what the Boiler page's Journal shows (I10.6)."""
        d = await self.ha.ws_cmd({"type": "vtherm_smart_boiler/journal", "since": since - 5})
        return [entry["kind"] for entry in (d or {}).get("entries", [])]

    async def override(self) -> bool:
        return bool(await self.attr("sensor.boiler_sim_persistent_writes", "override_active"))

    def cmds(self, t: float, kind: str | None = None):
        return [(k, v) for _t, k, v in self.ha.since(t, kind)]

    async def alarms_on(self) -> list[str]:
        st = await self.ha.states()
        return sorted(
            k
            for k, e in self.ent.items()
            if k.startswith("alarm_") and st.get(e, {}).get("state") == "on"
        )

    async def options(self, control=None, curve=None, behaviour=None, gateway="sim", strict=True):
        """Instance 1's options saved again: its base (options.py), with the given changes, each
        through whichever menu item asks it now (I8) — the groups are only the scenarios' names
        for them. A change no form asks, or a form that refuses one, saves nothing: with
        ``strict`` it raises, otherwise the refusal comes back with its ``errors``."""
        entry = await self.ha.entry("vtherm_smart_boiler")
        given = {**(control or {}), **(curve or {}), **(behaviour or {})}
        changes = {**BASE_GATEWAY, "gateway_id": gateway, **given}
        required = [k for k, v in given.items() if v is not None] if strict else []
        d = await save_options(
            self.ha.rest,
            entry["entry_id"],
            changes,
            GATEWAY_ITEMS,
            required=required,
            strict=strict,
            note=self.note,
            page=self.ha.ws_cmd,  # I14.12: the curve's and the pace's numbers, the page's
        )
        if d.get("errors"):
            return d
        await asyncio.sleep(15)  # the entry reloads
        return d

    async def zones(self, mode="heat"):
        for zone, target in ZONES:
            await self.ha.call(
                "climate", "set_hvac_mode", entity_id=f"climate.{zone}", hvac_mode=mode
            )
            if mode == "heat":
                await self.ha.call(
                    "climate", "set_temperature", entity_id=f"climate.{zone}", temperature=target
                )

    async def zones_enabled(self) -> None:
        """Every VT zone's entry enabled again: a scenario that disables them (H1, S2, N5, R17)
        and stops half-way leaves none disabled for the next (J4 of 2026-11-18)."""
        _s, entries = await self.ha.rest("GET", "/api/config/config_entries/entry")
        names = {zone for zone, _t in ZONES}
        disabled = [
            e
            for e in entries
            if e["domain"] == "versatile_thermostat"
            and e.get("title") in names
            and e.get("disabled_by")
        ]
        for e in disabled:
            await self.ha.ws_cmd(
                {"type": "config_entries/disable", "entry_id": e["entry_id"], "disabled_by": None}
            )
        if disabled:
            await self.ha.wait(45)

    async def link_lost(self) -> bool:
        """L43: whether the boiler link is lost or stale now — control's reasons name
        ``boiler_link_stale``, its alarm is on, or the plugin's connection is off. Read before
        control is switched off: switched off, control shows neither."""
        reasons = await self.attr("control_state", "reasons") or []
        return (
            "boiler_link_stale" in reasons
            or await self.s("alarm_boiler_link_lost") == "on"
            or await self.s("connection") in ("off", "unavailable")
        )

    async def settle(self, link_was_lost: bool) -> list[str]:
        """L43: wait until the plugin's boiler data are fresh — its connection on, or unknown
        with no link signal mapped — and the control state shows no hand-back owed; after a
        link lost in the scenario (``link_was_lost``), until they have been fresh for
        ``LINK_BACK_S``. Read every ``SETTLE_POLL_S``, the time counted by those waits, at most
        ``SETTLE_LIMIT_S``. Returns what is left, said in the notes; nothing once settled."""
        waited = 0.0
        fresh_for: float | None = None
        while True:
            link = await self.s("connection")
            fresh = link not in ("off", "unavailable")
            fresh_for = (0.0 if fresh_for is None else fresh_for) if fresh else None
            owed = await self.attr("control_state", "hand_back_confirmation")
            left: list[str] = []
            if not fresh:
                left.append(f"the boiler's data not fresh (its connection {link})")
            elif link_was_lost and fresh_for is not None and fresh_for < LINK_BACK_S:
                left.append(f"the boiler's data fresh for {fresh_for:g} of {LINK_BACK_S:g} s")
            if owed in OWED:
                left.append(f"a hand-back owed ({owed})")
            if not left or waited >= SETTLE_LIMIT_S:
                break
            await self.ha.wait(SETTLE_POLL_S)
            waited += SETTLE_POLL_S
            if fresh_for is not None:
                fresh_for += SETTLE_POLL_S
        if left:
            self.note(f"not clean after {waited:g} s (L43): {'; '.join(left)}")
        elif waited:
            again = f", the boiler's data fresh for {LINK_BACK_S:g} s" if link_was_lost else ""
            self.note(f"the clean state waited {waited:g} s (L43): nothing owed{again}")
        return left

    async def start_clean(self) -> None:
        """The clean state a scenario starts from (``reset``); not run where it did not settle."""
        left = await self.reset()
        if left:
            raise NotSettled(f"the instance did not settle (L43): {'; '.join(left)}")

    async def reset(self, options=False) -> list[str]:
        """Every signal and fault put back, the rooms and VT as the base has them, control off;
        then ``settle``. Returns what did not settle."""
        ha = self.ha
        link_was_lost = await self.link_lost()
        if await self.s("control") == "on":
            await self.switch(False)
            await ha.wait(10)
        for sig in SIGNALS:
            await self.sim("fail_signal", signal=sig, failed=False)
        for at in ("gateway", "boiler"):
            await self.sim("ignore_writes", enabled=False, at=at)
            await self.sim("clip_setpoint", at=at)
        await self.sim("refuse_id1", enabled=False)
        # T9: the simulator's own device again, whatever device file a scenario left it on.
        await self.sim("set_device")
        await self.sim("force_setpoint")
        for fault in ("low_pressure_fault", "boiler_lockout"):
            await self.sim("set_fault", fault=fault, on=False)
        # L74: the simulator's own circuits and boiler, whatever a scenario that broke off left.
        await self.sim("set_circuits")
        await self.sim("set_lowest_water")
        await self.sim("set_outdoor", temperature=3.0)
        # A room a scenario left cold (E5) or warm warms or cools for hours: back to its target.
        for zone, target in ZONES:
            await self.sim("set_room_temperature", zone=zone, temperature=target)
        await ha.call(
            "select",
            "select_option",
            entity_id="select.central_configuration_central_mode",
            option="Auto",
        )
        await self.zones()
        if options:
            await self.options()
        await ha.wait(20)
        return await self.settle(link_was_lost)


# --- scenarios ------------------------------------------------------------------------------


async def start_log(t: float) -> str:
    """The plugin's start lines in the instance's log since ``t`` (the runner's clock, a few
    seconds of slack for the instance's) — I14.23's "The history at the start"."""
    since = dt.datetime.fromtimestamp(t - 5, dt.UTC).strftime("%Y-%m-%dT%H:%M:%S")
    return await asyncio.to_thread(ssh, history_copy.log_command(since, CONTAINER))


async def B1(r: Run):
    """reload: hand-back, then control resumes as it was; the history read from its copy, the
    page's days and burns as before (I14.23)"""
    await r.switch(True)
    await r.ha.wait(60)
    r.check(await r.override(), "override held before the reload")
    entry = await r.ha.entry("vtherm_smart_boiler")
    before = await history_copy.page_record(r.ha.ws_cmd)
    t = time.time()
    await r.ha.rest("POST", f"/api/config/config_entries/entry/{entry['entry_id']}/reload")
    await r.ha.wait(30)
    c = r.cmds(t)
    r.note(f"commands: {c}")
    r.check(("setpoint", 0) in c, "the reload handed back (setpoint 0 sent)")
    r.check(await r.override() and await r.s("control") == "on", "control resumed after the reload")
    kinds = await r.journal(t)
    r.check(
        in_order(kinds, ["handed_back", "stopped", "started", "took_over"]),
        f"the journal (F18): {kinds}",
    )
    await history_copy.check_kept(r, entry["entry_id"], before, t, log=lambda: start_log(t))


async def B2(r: Run):
    """unload (entry disabled): hand-back, no loop left; enabled again: control as it was"""
    await r.switch(True)
    await r.ha.wait(60)
    entry = await r.ha.entry("vtherm_smart_boiler")
    t = time.time()
    try:
        await r.ha.ws_cmd(
            {"type": "config_entries/disable", "entry_id": entry["entry_id"], "disabled_by": "user"}
        )
        await r.ha.wait(15)
        c = r.cmds(t)
        r.check(("setpoint", 0) in c[-3:], f"hand-back at unload: {c}")
        r.check(not await r.override(), "override released")
        n = len(r.ha.since(t))
        await r.ha.wait(120)
        r.check(len(r.ha.since(t)) == n, "no loop left running for 2 min")
    finally:
        # Enabled again even after a failure: a disabled entry stops every later scenario (the
        # test session's review of 2026-11-22).
        await r.ha.ws_cmd(
            {"type": "config_entries/disable", "entry_id": entry["entry_id"], "disabled_by": None}
        )
    await r.ha.wait(60)
    r.ent.update(await r.ha.entities())
    kinds = await r.journal(t)
    r.check(
        in_order(kinds, ["handed_back", "stopped", "started", "took_over"]),
        f"the journal (F18): {kinds}",
    )
    r.note(
        f"after enabling: switch {await r.s('control')}, state {await r.s('control_state')}, override {await r.override()}"
    )
    r.check(await r.s("control") == "on" and await r.override(), "control back as the user left it")


async def B4(r: Run):
    """a thermostat heats again after a hand-back that followed "off" (CH=0 kept by the PIC)"""
    for zone, _target in ZONES:  # every room warm against its setpoint: no demand
        await r.ha.call("climate", "set_temperature", entity_id=f"climate.{zone}", temperature=15.0)
    await r.ha.wait(20)
    await r.switch(True)
    t = time.time()
    got = await r.ha.until(lambda: _last_ch_false(r, t), 420, 5)
    r.check(got is not None, f"control switched heating off (CH=0) within {got and round(got)} s")
    t2 = time.time()
    await r.switch(False)
    await r.ha.wait(30)
    c = r.cmds(t2)
    r.check(c[-3:] == SAFE, f"the full safe hand-back with CH=1: {c[-3:]}")
    r.check(not await r.override(), "override released")
    wall_calls = float(
        (await r.st("sensor.otgw_sim_thermostat_room_temperature"))["state"]
    ) < float((await r.st("sensor.otgw_sim_thermostat_room_setpoint"))["state"])
    chen = await r.s("binary_sensor.otgw_sim_boiler_master_ch_enabled")
    r.note(f"wall thermostat calling: {wall_calls}; CH enabled on the boiler: {chen}")
    r.check(chen == "on" or not wall_calls, "the thermostat's call reaches the boiler")


async def _last_ch_false(r: Run, t: float) -> bool:
    c = r.cmds(t, "ch")
    return bool(c) and c[-1][1] is False


async def B5(r: Run):
    """three reloads leave exactly one control loop; each start reads the history from its
    copy, the page's days and burns as before (I14.23)"""
    await r.switch(True)
    await r.ha.wait(600)
    t = time.time()
    await r.ha.wait(300)
    one = len(r.ha.since(t))
    entry = await r.ha.entry("vtherm_smart_boiler")
    before = await history_copy.page_record(r.ha.ws_cmd)
    reloaded = time.time()
    for _ in range(3):
        await r.ha.rest("POST", f"/api/config/config_entries/entry/{entry['entry_id']}/reload")
        await r.ha.wait(20)
    await r.ha.wait(300)
    t = time.time()
    await r.ha.wait(300)
    after = len(r.ha.since(t))
    r.check(
        one > 0 and after <= one + 2,
        f"commands in 5 min: one loop {one}, after three reloads {after}",
    )
    r.check(await r.override(), "control resumed")
    await history_copy.check_kept(
        r, entry["entry_id"], before, reloaded, starts=3, log=lambda: start_log(reloaded)
    )


# I23.5 (docs/en/development/plans/plan-i23-5-settings-save.md, J4): a settings save on a route whose
# override lapses by itself keeps control through the reload — no hand-back. The simulator lapses
# the gateway's CS at 60 s and stops a stand-alone boiler without it, so a missed carry shows in
# its override: watched every second through this long after the save.
CARRY_WATCH_S = 90


async def page_slope(r: Run) -> float:
    """The heating curve's slope as the Boiler page shows it now — what a save puts back."""
    return float(((await page_view(r.ha.ws_cmd)).get("curve") or {})["slope"])


async def kept_through_save(r: Run, save) -> None:
    """The proof of I23.5's J4: ``save()`` — a settings save that changes nothing on the route —
    run while the override is watched every second through ``CARRY_WATCH_S`` after it. Checked:
    the override held at every poll; no setpoint 0 (the hand-back's last command) since the
    save; the journal since the save names the save kept (``kept_at_save``) and ``took_over``,
    and no ``handed_back``; control still on, not handed back and heating. Logged: the time from the save
    to each setpoint command in that window (the final keep-alive, then the new run's first
    write) and, as a note only, the simulator's CH flag — it also drops for hot water or
    control's own "off"."""
    t = time.time()
    held: list[bool] = []

    async def watch() -> None:
        while time.time() - t < CARRY_WATCH_S:
            held.append(await r.override())
            await asyncio.sleep(1)

    watcher = asyncio.create_task(watch())
    try:
        await save()
    except BaseException:
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watcher
        raise
    await watcher
    r.check(
        len(held) >= CARRY_WATCH_S // 2 and all(held),
        f"the override held at every poll through {CARRY_WATCH_S} s after the save "
        f"({held.count(True)} of {len(held)} polls)",
    )
    sent = r.cmds(t)
    r.check(("setpoint", 0) not in sent, f"no hand-back since the save: {sent[-6:]}")
    r.note(
        "setpoint commands after the save: "
        + ", ".join(f"{at - t:.0f} s: {value}" for at, _k, value in r.ha.since(t, "setpoint"))
    )
    kinds = await r.journal(t)
    r.check(
        "kept_at_save" in kinds and "took_over" in kinds and "handed_back" not in kinds,
        f"the journal since the save: {kinds}",
    )
    # The rooms still call: control must read "heating" — an unknown or unavailable state is no
    # proof that the save kept control, and fails as a hand-back does.
    state = await r.s("control_state")
    r.check(
        await r.s("control") == "on" and state == "heating",
        f"control on and not handed back, still heating: {state}",
    )
    r.note(f"the simulator's CH flag: {await r.s('binary_sensor.boiler_sim_ch_active')}")


async def B7(r: Run):
    """a curve saved on a gateway with an OpenTherm thermostat keeps control through the reload:
    the override held, no hand-back (I23.5)"""
    for zone, target in ZONES:  # every room 3 K below its setpoint: the boiler heats
        await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
        await r.ha.call(
            "climate", "set_temperature", entity_id=f"climate.{zone}", temperature=target
        )
    await r.switch(True)
    # A whole cycle of VT: the one it was in as the rooms were cooled may still have its off part
    # ahead, and the save would meet a boiler with nobody calling.
    await r.ha.wait(TRACE)

    async def heating() -> bool:
        return await r.s("control_state") == "heating"

    got = await r.ha.until(heating, 120, 5)
    r.check(got is not None, f"control heats before the save: {await r.s('control_state')}")
    r.check(await r.override(), "override held before the save")
    heats = r.cmds(time.time() - 60, "ch")
    r.note(f"the heating bit sent in the last minute: {heats[-3:]}")
    slope = await page_slope(r)
    try:
        await kept_through_save(r, lambda: r.options(curve={"slope": round(slope + 0.02, 2)}))
    finally:
        await r.options()  # the base, its slope included


async def C1(r: Run):
    """stale data (flow): nothing written without fresh data, then the hand-back and the alarm"""
    await r.switch(True)
    await r.ha.wait(60)
    await r.sim("fail_signal", signal="flow")
    t = time.time()
    await r.ha.wait(240)
    r.check(r.cmds(t) == [], f"nothing written for 4 min: {r.cmds(t)}")
    await r.ha.wait(90)
    sp = r.cmds(t, "setpoint")
    r.check(bool(sp) and sp[-1][1] == 0, f"handed back: {r.cmds(t)}")
    r.check(await r.s("control_state") == "handed_back", f"state {await r.s('control_state')}")
    r.check(await r.s("alarm_boiler_link_lost") == "on", "alarm boiler link lost on")


async def C2(r: Run):
    """the outdoor sensor failed: the weather instead, heating goes on"""
    await r.switch(True)
    await r.sim("fail_signal", signal="outdoor")
    await r.ha.wait(400)
    reasons = await r.attr("control_state", "reasons")
    r.check("outdoor_weather" in (reasons or []), f"reasons {reasons}")
    r.check(await r.override(), "override held")


async def C3(r: Run):
    """the gateway's whole link lost: hand-back attempted and retried, state says why"""
    await r.switch(True)
    await r.ha.wait(60)
    await r.sim("fail_signal", signal="gateway_all")
    t = time.time()
    await r.ha.wait(600)
    st = await r.st("control_state")
    r.check(st["state"] == "handed_back", f"state {st['state']}")
    r.check(
        "boiler_link_stale" in (st["attributes"].get("reasons") or []),
        f"reasons {st['attributes'].get('reasons')}",
    )
    r.check(0 in [v for k, v in r.cmds(t, "setpoint")], f"hand-back attempted: {r.cmds(t)}")
    r.check(await r.s("alarm_hand_back_failed") == "on", "hand-back failed alarm on")


async def C4(r: Run):
    """a hand-back while the gateway is away: failed, kept, retried; done once it is back"""
    await r.switch(True)
    await r.ha.wait(60)
    await r.sim("fail_signal", signal="gateway")
    await r.switch(False)
    await r.ha.wait(5)
    r.check(await r.s("alarm_hand_back_failed") == "on", "hand-back failed alarm on at once")
    await r.ha.wait(180)
    r.check(await r.s("alarm_hand_back_failed") == "on", "still on after 3 min")
    t = time.time()
    await r.sim("fail_signal", signal="gateway", failed=False)
    await r.ha.wait(70)
    c = r.cmds(t)
    r.check(c[-2:] == [("ch", True), ("setpoint", 0)], f"retried and taken: {c}")
    r.check(await r.s("alarm_hand_back_failed") == "off", "alarm cleared")
    n = len(r.ha.since(t))
    await r.ha.wait(180)
    r.check(len(r.ha.since(t)) == n, "nothing more sent")


async def C5(r: Run):
    """a gateway reset: the lost command sent again at once once the gateway is back, no hand-back, no alarm"""
    await r.switch(True)
    await r.ha.wait(TRACE)
    t = time.time()
    await r.sim("reset_gateway")
    gone, t_back = await _read_back_again(r, 60)
    await r.ha.wait(25)
    # L35 (J4 on qas 9924a54): the plugin sent the setpoint again in the very second the gateway
    # came back, before the runner had read the read-back known: the sends count from the last
    # read that still found it unknown.
    sp = r.ha.since(gone, "setpoint") if t_back is not None else []
    delay = sp and t_back is not None and round(sp[0][0] - t_back, 1)
    r.check(
        t_back is not None and bool(sp) and sp[0][0] - t_back <= 12,
        f"the gateway back {t_back and round(t_back - t)} s after the reset; sent again {delay} s after it was read back (one control step: 10 s)",
    )
    r.check(await r.override(), "override held again")
    await r.ha.wait(60)
    r.check(0 not in [v for k, v in r.cmds(t, "setpoint")], "no hand-back")
    r.check(
        await r.s("control_state") in ("heating", "idle"), f"state {await r.s('control_state')}"
    )
    r.check(await r.alarms_on() == [], f"alarms on: {await r.alarms_on()}")


RESTART_INDICATOR = "sensor.boiler_sim_gateway_restarts"


async def C8(r: Run):
    """the gateway's restarts counted (W29): with the simulator's restart counter as the restart
    indicator, one gateway reset — the page's count of the last 24 h goes from none to 1, the
    journal has the restart with the seconds until the command went out again, the command is
    sent again as in C5, no alarm, no hand-back; the indicator taken off after"""

    async def counted() -> object:
        return await r.ha.ws_cmd({"type": "vtherm_smart_boiler/gateway"})

    await r.options()  # an indicator a broken run left goes: the count begins anew with the next
    try:
        await r.options(control={"restart_entity": RESTART_INDICATOR})
        await r.switch(True)
        await r.ha.wait(TRACE)
        problems = restarts_problems(await counted(), 0)
        r.check(not problems, f"before the reset, none counted: {problems}")
        t = time.time()
        await r.sim("reset_gateway")
        gone, t_back = await _read_back_again(r, 60)
        await r.ha.wait(25)
        sp = r.ha.since(gone, "setpoint") if t_back is not None else []
        r.check(
            t_back is not None and bool(sp) and sp[0][0] - t_back <= 12,
            f"the gateway back {t_back and round(t_back - t)} s after the reset, the setpoint sent again: {sp[:1]}",
        )
        r.check(await r.override(), "override held again")

        async def one() -> bool:
            return not restarts_problems(await counted(), 1)

        await r.ha.until(one, 60, 5)
        answer = await counted()
        r.check(not restarts_problems(answer, 1), f"one restart counted: {answer}")
        d = await r.ha.ws_cmd({"type": "vtherm_smart_boiler/journal", "since": t - 5})
        told = [e for e in (d or {}).get("entries", []) if e.get("kind") == "interface_restart"]
        r.check(
            len(told) == 1 and isinstance(told[0].get("duration"), (int, float)),
            f"the journal has the restart once, with its seconds: {told}",
        )
        await r.ha.wait(60)
        r.check(0 not in [v for _k, v in r.cmds(t, "setpoint")], "no hand-back")
        r.check(
            await r.s("control_state") in ("heating", "idle"), f"state {await r.s('control_state')}"
        )
        r.check(await r.alarms_on() == [], f"alarms on: {await r.alarms_on()}")
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await r.options()


async def _read_back_known(r: Run) -> bool:
    return (await r.s("sensor.otgw_sim_boiler_control_setpoint")) not in (
        None,
        "unavailable",
        "unknown",
    )


async def _read_back_again(r: Run, within: float) -> tuple[float, float | None]:
    """The gateway's read-back known again after its reset, read every second: when the last
    read that found it unknown was asked — the gateway came back after that — and when it was
    found known (``None`` after ``within`` seconds). A read takes its time over the network, so
    what the plugin sent as the gateway came back can come before the read that finds it."""
    start = gone = time.time()
    while time.time() - start < within:
        asked = time.time()
        if await _read_back_known(r):
            return gone, time.time()
        gone = asked
        await r.ha.wait(1)
    return gone, None


# L34 (J4 on qas 9924a54): with every write dropped or ignored, the boiler heats on the wall
# thermostat's own call — which its program's 17 °C at night does not make, so D1 and D2 failed
# by night and passed by day. The thermostat is set to call throughout, its setting held through
# the program's switches, and put back on its program after. It measures the living room, which
# the reset puts at its setpoint: its setting 1.5 K above it, as the day's 21 °C is 0.5 K above.
WALL_CALLING = ZONES[0][1] + 1.5


async def wall_calling(r: Run) -> None:
    await r.sim("set_wall_setpoint", temperature=WALL_CALLING, hold=True)


async def wall_program(r: Run) -> None:
    await r.sim("set_wall_setpoint")


async def D1(r: Run):
    """a command never taken (dropped at the gateway): ignored from the start, not fought — the
    wall thermostat calling, by day and by night"""
    await wall_calling(r)
    try:
        await r.sim("ignore_writes", enabled=True, at="gateway")
        t = time.time()
        await r.switch(True)
        await r.ha.wait(240)
        r.check(
            await r.s("alarm_write_ignored") == "off", "no alarm before the counted sends (4 min)"
        )
        await r.ha.wait(520)
        r.check(
            await r.s("alarm_write_ignored") == "on",
            "write ignored alarm after them (by 12.7 min)",
        )
        r.check(await r.s("alarm_outside_change") == "off", "never another controller")
        r.check(
            await r.s("control_state") != "handed_back",
            f"not handed back ({await r.s('control_state')})",
        )
        r.check(0 not in [v for k, v in r.cmds(t, "setpoint")], "nothing handed back")
        n = len(r.cmds(t, "setpoint"))
        await r.ha.wait(300)
        r.check(len(r.cmds(t, "setpoint")) == n, "not sent again this session")
    finally:
        await wall_program(r)


async def D2(r: Run):
    """the boiler ignores what the gateway sends: not seen by the read-back (the real path's
    limit) — the wall thermostat calling, by day and by night"""
    await wall_calling(r)
    try:
        await r.sim("ignore_writes", enabled=True, at="boiler")
        t = time.time()
        await r.switch(True)
        await r.ha.wait(900)
        r.check(bool(r.cmds(t, "setpoint")), "setpoints sent")
        r.check(
            await r.s("alarm_write_ignored") == "off"
            and await r.s("alarm_outside_change") == "off",
            "no alarm",
        )
        r.check(await r.s("control_state") != "handed_back", "not handed back")
        r.note(
            f"boiler's setpoint {await r.s('sensor.boiler_sim_ch_setpoint')} (its own curve at 3 °C: 42)"
        )
    finally:
        await wall_program(r)


async def forget_control_memory(r: Run) -> None:
    """The plugin's control memory forgotten, the rest of its stores kept: the control store
    emptied and the entry started again (``j4_faults.restart_with_stores``). The guards keep the
    day's one rewrite after another controller across sessions and restarts (decision 6), so a
    scenario that counts up to it would inherit an earlier one's — D5 after D4 stepped aside at
    its second drop (O2, J4 of 2026-12-02) — and D3 and D6 would step aside without their
    rewrite. The curve's outdoor mean is kept there too (I12.22): U1 and U2 start theirs at
    their own outdoor temperature (L32)."""
    if await r.s("control") == "on":
        await r.switch(False)
        await r.ha.wait(10)
    await r.ha.call("j4_faults", "restart_with_stores", control={})
    await r.ha.wait(30)
    r.ent.update(await r.ha.entities())


async def D3(r: Run):
    """another controller: rewritten once, then the safe hand-back and the latch, no fight — from
    a fresh control memory, as the day's one rewrite another scenario spent (D4, D5, D6) would
    leave none to make"""
    await forget_control_memory(r)
    await r.switch(True)
    await r.ha.wait(60)
    await r.sim("force_setpoint", value=62)
    await r.ha.wait(180)
    r.check(await r.s("alarm_outside_change") == "on", "outside change alarm on")
    st = await r.st("control_state")
    r.check(
        st["state"] == "handed_back",
        f"state {st['state']}, latched {st['attributes'].get('latched_by')}",
    )
    r.check(r.cmds(0)[-3:] == SAFE, f"last three: {r.cmds(0)[-3:]}")
    t = time.time()
    await r.ha.wait(120)
    r.check(r.cmds(t, "setpoint") == [], "no fight")


async def D5(r: Run):
    """overrides dropped: resent at once twice, the third within the hour steps aside — from a
    fresh control memory, as the day's one rewrite another scenario spent (D3, D4, D6) would make
    the second drop the last (O2)"""
    await forget_control_memory(r)
    await r.switch(True)
    await r.ha.wait(TRACE)
    for wait in (0, 600):
        await r.ha.wait(wait)
        t = time.time()
        await r.sim("drop_override")
        await r.ha.wait(12)
        r.check(
            bool(r.cmds(t, "setpoint")) and await r.override(), f"resent within 12 s: {r.cmds(t)}"
        )
        r.check(
            await r.s("control_state") == "heating" or await r.s("control_state") == "idle",
            f"state {await r.s('control_state')}",
        )
        r.check(await r.s("alarm_outside_change") == "off", "no outside change yet")
    await r.ha.wait(1200)
    await r.sim("drop_override")
    await r.ha.wait(25)
    st = await r.st("control_state")
    r.check(
        st["state"] == "handed_back" and st["attributes"].get("latched_by") == ["outside_change"],
        f"stepped aside: {st['state']} {st['attributes'].get('latched_by')}",
    )
    r.check(r.cmds(0)[-3:] == SAFE, f"last three: {r.cmds(0)[-3:]}")
    t = time.time()
    await r.ha.wait(600)
    r.check(r.cmds(t) == [], "no fight")


async def D6(r: Run):
    """a flat setpoint clipped at the gateway: judged another controller — from a fresh control
    memory, as for D3"""
    await forget_control_memory(r)
    await r.switch(True)
    await r.ha.wait(TRACE)
    await r.sim("clip_setpoint", value=38, at="gateway")
    await r.ha.wait(300)
    st = await r.st("control_state")
    r.check(
        st["state"] == "handed_back" and st["attributes"].get("latched_by") == ["outside_change"],
        f"{st['state']} {st['attributes'].get('latched_by')}",
    )
    r.check(r.cmds(0)[-3:] == SAFE, f"last three: {r.cmds(0)[-3:]}")


async def D7(r: Run):
    """ID 1 refused: each send shown confirmed, then dropped; write ignored, not fought — the
    wall thermostat calling, by day and by night (L44)"""
    # L44 (J4 on qas 69ece67): with ID 1 refused the boiler heats only on the wall thermostat's
    # own call, which its night program does not make — decision 4 then hands back. Held calling,
    # as D1 and D2 (L34), and back on its program after.
    await wall_calling(r)
    try:
        await r.sim("refuse_id1", enabled=True)
        t = time.time()
        await r.switch(True)
        seen = set()
        for _ in range(78):
            await r.ha.wait(10)
            v = await r.s("sensor.otgw_sim_boiler_control_setpoint")
            with contextlib.suppress(TypeError, ValueError):
                seen.add(float(v))
        sent = {float(v) for k, v in r.cmds(t, "setpoint")}
        # The gateway's acknowledgement lasts less than one simulator step, so a real Home
        # Assistant may never show it in the read-back's state (in-process the test steps both
        # together).
        r.note(
            f"a send shown confirmed: sent {sorted(sent)}, seen {sorted(seen)} (the acknowledgement may last less than a step)"
        )
        r.check(not await r.override(), "dropped")
        r.check(await r.s("alarm_write_ignored") == "on", "write ignored alarm")
        st = await r.st("control_state")
        r.check(
            await r.s("alarm_outside_change") == "off"
            and st["state"] != "handed_back"
            and st["attributes"].get("latched_by") == [],
            f"not another controller: {st['state']}",
        )
        n = len(r.cmds(t, "setpoint"))
        await r.ha.wait(600)
        r.check(len(r.cmds(t, "setpoint")) == n, "not sent again this session")
    finally:
        await wall_program(r)


async def D8(r: Run):
    """a hot-water draw under control: no outside change, "boiler gives no heat" on for hot water
    and off after it, nothing of SmartPI called, DHW bit untouched; the Boiler page sees the
    draw running, then ended (I14.20)"""
    await r.switch(True)
    await r.ha.wait(900)
    # A room calls — its valve open — so heating is wanted when the draw starts (I12.9).
    await r.sim("set_room_temperature", zone="zone_bedroom", temperature=17.0)
    await r.ha.wait(60)
    r.note(f"bedroom valve before the draw: {await r.s('switch.boiler_sim_zone_bedroom_valve')}")
    t = time.time()
    await r.sim("start_dhw", minutes=10)
    await r.ha.wait(60)
    r.check(await r.s("binary_sensor.boiler_sim_dhw_active") == "on", "the draw runs")
    shown = await r.st("no_heat")
    r.check(
        shown["state"] == "on" and shown["attributes"].get("reason") == "hot_water",
        f"gives no heat for hot water: {shown['state']} {shown['attributes'].get('reason')}",
    )
    # I14.20: the page's hot-water charges, from "hot water active" — the draw running.
    charges = await r.ha.ws_cmd({"type": "vtherm_smart_boiler/hot_water"})
    running = charges.get("ongoing") or {}  # its time is Home Assistant's clock: only its shape
    r.check(
        isinstance(running.get("start"), (int, float)) and running.get("end") is None,
        f"the page sees the draw running: {charges.get('ongoing')}",
    )
    await r.ha.wait(540 + 1800)
    r.check(await r.s("no_heat") == "off", f"heat again: {await r.s('no_heat')}")
    charges = await r.ha.ws_cmd({"type": "vtherm_smart_boiler/hot_water"})
    last = charges.get("last") or {}
    r.check(
        charges.get("ongoing") is None and abs(float(last.get("seconds") or 0) - 600) < 120,
        f"the page sees the draw ended, about 10 min: {last}",
    )
    smartpi = [c for c in r.ha.calls if c[0] >= t and c[1] == "vtherm_smartpi"]
    r.check(smartpi == [], f"nothing of SmartPI called: {smartpi}")
    r.check(
        [
            a
            for a in await r.alarms_on()
            if a in ("alarm_outside_change", "alarm_write_ignored", "alarm_write_failed")
        ]
        == [],
        f"alarms {await r.alarms_on()}",
    )
    st = await r.st("control_state")
    r.check(
        st["state"] in ("heating", "idle") and st["attributes"].get("latched_by") == [],
        f"state {st['state']}",
    )
    r.check(
        r.cmds(t, "hot_water") == []
        and (await r.attr("sensor.boiler_sim_persistent_writes", "dhw_enable_writes")) == 0,
        "DHW-enable bit never written",
    )


async def D8b(r: Run):
    """#110, #112: the gateway drops the plugin's writes through a hot-water draw — its override
    lapsing, the read-back falling back to the thermostat's — and takes them again 2 min after
    the draw: never another controller, the setpoint shown not confirmed meanwhile, confirmed
    again after"""
    await r.switch(True)
    await r.ha.wait(300)  # the start phase over: the setpoint confirmed
    before = await r.attr("control_setpoint", "confirmation")
    r.check(before in ("confirmed", "confirmed_by_gateway"), f"confirmed first: {before}")
    seen: set[object] = set()
    try:
        await r.sim("start_dhw", minutes=5)
        await r.sim("ignore_writes", enabled=True, at="gateway")
        end = time.time() + 5 * 60 + 120  # the draw, then 2 min more
        while time.time() < end:
            seen.add(await r.attr("control_setpoint", "confirmation"))
            await r.ha.wait(10)
    finally:
        await r.sim("ignore_writes", enabled=False, at="gateway")
    r.check(
        bool(seen & {"waiting", "not_confirmed"}),
        f"not confirmed while the writes are dropped: {sorted(map(str, seen))}",
    )
    back = await r.ha.until(
        lambda: _confirmation_in(r, ("confirmed", "confirmed_by_gateway")), 300, 5
    )
    r.check(back is not None, f"confirmed again ({back and round(back)} s after)")
    alarms = await r.alarms_on()
    r.check("alarm_outside_change" not in alarms, f"never another controller: {alarms}")
    st = await r.st("control_state")
    r.check(
        st["state"] != "handed_back" and st["attributes"].get("latched_by") == [],
        f"not handed back, nothing latched: {st['state']}",
    )


async def _confirmation_in(r: Run, values: tuple[str, ...]) -> bool:
    return await r.attr("control_setpoint", "confirmation") in values


async def F1(r: Run, fault="low_pressure_fault"):
    """the boiler's own fault: "off" after 5 min, no hand-back, no latch, repair issue; back when it clears"""
    # The rooms call, so heating is on when the fault comes (the reset leaves them at target).
    for zone, target in ZONES:
        await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
    t0 = time.time()
    await r.switch(True)
    await r.ha.until(lambda: _heating_on(r, t0), 400, 2)
    await r.ha.wait(TRACE)
    t = time.time()
    await r.sim("set_fault", fault=fault)
    await r.ha.wait(240)
    r.check(("ch", False) not in r.cmds(t), f"four minutes: nothing yet ({r.cmds(t)})")
    await r.ha.wait(90)
    c = r.cmds(t)
    r.check(("ch", False) in c and ("setpoint", 0) not in c, f"CH=0, no hand-back: {c}")
    r.check(await r.override(), "the plugin keeps the boiler")
    st = await r.st("control_state")
    r.check(
        st["state"] == "boiler_fault" and st["attributes"].get("latched_by") == [],
        f"state {st['state']}",
    )
    issues = [i["issue_id"] for i in await r.ha.issues()]
    r.check(any("boiler_fault" in i for i in issues), f"repair issue: {issues}")
    shown = await r.st("no_heat")
    r.check(
        shown["state"] == "on" and shown["attributes"].get("reason") == "boiler_fault",
        f"gives no heat for the fault, the rooms calling: {shown['state']} {shown['attributes'].get('reason')}",
    )
    t = time.time()
    await r.sim("set_fault", fault=fault, on=False)
    await r.ha.wait(40)
    r.check(
        ("ch", True) in r.cmds(t) or await r.s("control_state") in ("heating", "idle"),
        f"back: {r.cmds(t)}, {await r.s('control_state')}",
    )


async def _heating_on(r: Run, since: float) -> bool:
    ch = r.cmds(since, "ch")
    return bool(ch) and ch[-1][1] is True


async def F2(r: Run):
    """the boiler's lockout: as F1"""
    await F1(r, "boiler_lockout")


async def _refused(r: Run, label: str, d: dict) -> None:
    """Control refused for these options: by the form, or — saved — by the switch."""
    if d.get("errors"):
        r.check(True, f"{label}: refused where it is entered: {d['errors']}")
        return
    t0 = time.time()
    res = await r.switch(True, refusal_ok=True)
    await r.ha.wait(60)
    r.check(
        await r.s("control") == "off" and r.cmds(t0) == [],
        f"{label}: saved, then the switch refused, nothing written; answer {res}, blockers {await r.attr('control', 'blockers')}",
    )


async def G1(r: Run):
    """control refused without a confirmed-setpoint source (a boiler signal since I8)"""
    await _refused(
        r,
        "no confirmed setpoint",
        await r.options(control={"ch_setpoint": None}, strict=False),
    )
    await r.options()


async def control_mode(r: Run, mode: str, strict: bool = True) -> dict:
    """The control mode — full control, on/off or monitoring only — in its own menu item."""
    entry = await r.ha.entry("vtherm_smart_boiler")
    d = await save_options(
        r.ha.rest,
        entry["entry_id"],
        {"control_mode": mode},
        ("mode",),
        required=["control_mode"],
        strict=strict,
        note=r.note,
    )
    if not d.get("errors"):
        await r.ha.wait(15)  # the entry reloads
    return d


async def cutoff_shown(r: Run) -> dict[str, object]:
    """The outdoor cut-off's fields "Control mode" shows now, with their values (W33)."""
    entry = await r.ha.entry("vtherm_smart_boiler")
    form = await options_shown(r.ha.rest, entry["entry_id"], "mode") or {}
    return {key: form[key] for key in CUTOFF_FIELDS if key in form}


async def G2(r: Run):
    """control refused in "monitoring only" (the control mode; a topology before I8); the outdoor
    cut-off's three fields hidden in monitoring only and shown again with their values once full
    control is back (W33: the second showing of "Control mode"; L62)"""
    before = await cutoff_shown(r)
    r.check(
        set(before) == set(CUTOFF_FIELDS), f"full control: the cut-off's fields shown: {before}"
    )
    d = await control_mode(r, "monitor", strict=False)
    await _refused(r, "monitoring only", d)
    if not d.get("errors"):
        hidden = await cutoff_shown(r)
        r.check(not hidden, f'monitoring only: no cut-off field in "Control mode": {hidden}')
    await control_mode(r, "full")
    after = await cutoff_shown(r)
    r.check(
        after == before,
        f"full control again: the cut-off's fields shown, their values kept: {before} → {after}",
    )
    await r.options()


async def G3(r: Run):
    """an on/off contact or "I don't know" on the terminals: refused, nothing written, the thermostat heats"""
    for kind in ("on_off", "unknown"):
        await _refused(r, kind, await r.options(control={"thermostat_kind": kind}, strict=False))
        chen = await r.s("binary_sensor.otgw_sim_boiler_master_ch_enabled")
        r.note(f"{kind}: CH enabled on the boiler (the thermostat's): {chen}")
    await r.options()


async def H1(r: Run):
    """every VT zone unavailable: control follows VT's central boiler while the zones are in
    their grace — VT turns its helper off as its thermostats go (I12) — then the hand-back to
    the thermostat and the alarm once no zone is known"""
    await r.switch(True)
    await r.ha.wait(60)
    entries = [await r.ha.entry("versatile_thermostat", z) for z, _ in ZONES]
    t = time.time()
    for e in entries:
        await r.ha.ws_cmd(
            {"type": "config_entries/disable", "entry_id": e["entry_id"], "disabled_by": "user"}
        )
    await r.ha.wait(540)
    st = await r.st("control_state")
    reasons = st["attributes"].get("reasons") or []
    helper = (await r.ha.state(VT_HELPER) or {}).get("state")
    r.check(
        "zones_unknown" not in reasons and st["state"] != "handed_back",
        f"zones in their grace: {st['state']} {reasons}, unknown {st['attributes'].get('unknown_zones')}",
    )
    # J4 on qas 01ef0a6: the zones go one by one, so no recognition period need start; VT's
    # helper goes off with its thermostats, and control follows it (the recognition period,
    # where it starts, holds the command instead).
    r.check(
        helper != "off" or "no_demand" in reasons or "zones_recognition" in reasons,
        f"control follows VT's helper ({helper}): {st['state']} {reasons}",
    )
    r.check(await r.s("alarm_no_zone_known") == "off", "no alarm yet")
    await r.ha.wait(90)
    st = await r.st("control_state")
    r.check(
        "zones_unknown" in (st["attributes"].get("reasons") or [])
        and await r.s("alarm_no_zone_known") == "on",
        f"then: {st['state']} {st['attributes'].get('reasons')}",
    )
    sp = r.cmds(t, "setpoint")
    r.check(
        st["state"] == "handed_back" and sp and sp[-1][1] == 0,
        f"handed back to the thermostat: {r.cmds(t)}",
    )
    r.note(f"issues {[i['issue_id'] for i in await r.ha.issues()]}")
    for e in entries:
        await r.ha.ws_cmd(
            {"type": "config_entries/disable", "entry_id": e["entry_id"], "disabled_by": None}
        )
    await r.ha.wait(45)
    await r.zones()
    await r.ha.wait(30)
    r.check(
        await r.s("control_state") in ("heating", "idle")
        and await r.s("alarm_no_zone_known") == "off",
        f"back: {await r.s('control_state')}",
    )


async def E1(r: Run):
    """the circuit's highest water temperature (the curve's hard maximum before I8) in hard
    frost"""
    d = await r.options(curve={"max_flow": 48.0, "slope": 0.8})  # 49.5 °C at −15 °C, capped
    r.note(f"options {d.get('type')} {d.get('errors')}")
    await r.sim("set_outdoor", temperature=-25)
    t = time.time()
    await r.switch(True)
    await r.ha.wait(1800)
    sp = [v for k, v in r.cmds(t, "setpoint")]
    r.check(sp and max(sp) <= 48.0, f"max setpoint {max(sp) if sp else None}")
    r.check(
        "limit_circuit_max" in (await r.attr("control_state", "reasons") or []),
        f"reasons {await r.attr('control_state', 'reasons')}",
    )
    await r.switch(False)
    await r.ha.wait(10)
    await r.options()


# The living room's VT options as E2 saves them, with or without VT's central mode. "Used by
# central boiler" stays ticked: VT's central boiler decides whether the boiler heats (I12.8),
# and the plugin's rooms are the thermostats it counts (I12.11) — unticked, the living room would
# be no room and never call.
E2_LIVING = {
    "name": "zone_living",
    "temperature_sensor_entity_id": "sensor.boiler_sim_zone_living_temperature",
    "cycle_min": 5,
    "device_power": 1,
    "power_unit": "w",
    "use_main_central_config": True,
    "used_by_controls_central_boiler": True,
}


async def _living_central_mode(r: Run, entry_id: str, on: bool) -> str | None:
    """The living room under VT's central mode, or outside it, through its VT options."""
    flow = "/api/config/config_entries/options/flow"
    _s, d = await r.ha.rest("POST", flow, {"handler": entry_id, "show_advanced_options": True})
    fid = d["flow_id"]
    await r.ha.rest("POST", f"{flow}/{fid}", {"next_step_id": "main"})
    await r.ha.rest("POST", f"{flow}/{fid}", {**E2_LIVING, "use_central_mode": on})
    _s, d = await r.ha.rest("POST", f"{flow}/{fid}", {"next_step_id": "finalize"})
    await r.ha.wait(20)
    return d.get("type")


async def E2(r: Run):
    """a zone outside the central mode keeps heating under "Stopped" """
    entry = await r.ha.entry("versatile_thermostat", "zone_living")
    try:
        r.note(f"VT options: {await _living_central_mode(r, entry['entry_id'], False)}")
        await r.zones()
        await r.switch(True)
        await r.ha.wait(60)
        t = time.time()
        await r.ha.call(
            "select",
            "select_option",
            entity_id="select.central_configuration_central_mode",
            option="Stopped",
        )
        got = await r.ha.until(lambda: _demand(r), 420, 5)
        r.note(f"zones: {[(z, await r.s('climate.' + z)) for z, _ in ZONES]}")
        r.check(
            got is not None,
            f"the living room keeps asking and the plugin heats for it (after {got and round(got)} s)",
        )
        r.check(0 not in [v for k, v in r.cmds(t, "setpoint")], "no hand-back")
    finally:
        # Put back even after a failure: the next scenarios assume every zone under VT's
        # central mode (J4 of 2026-11-18: an aborted E2 left it out).
        await r.ha.call(
            "select",
            "select_option",
            entity_id="select.central_configuration_central_mode",
            option="Auto",
        )
        await _living_central_mode(r, entry["entry_id"], True)


async def _demand(r: Run) -> bool:
    return (
        "demand" in (await r.attr("control_state", "reasons") or [])
        and await r.s("binary_sensor.otgw_sim_boiler_master_ch_enabled") == "on"
    )


async def E3(r: Run):
    """VT's activation delay of 120 s holds a start"""
    raise NotRun(_NO_PLUGIN_DELAY)
    try:
        d = await r.options(behaviour={"activation_delay_s": 120})
        r.note(f"options {d.get('type')} {d.get('errors')}")
        # Every valve closed for longer than the delay before each call: a start left pending by
        # an earlier pulse runs on through a drop (VT's rule) and would shorten the wait measured
        # here — the clean-up leaves the rooms at their targets, VT's TPI pulsing (L7, J4 of
        # 2026-10-14; as R18).
        await _rooms_satisfied(r)
        r.check(await _valves_closed_for(r, 150, 900), "every valve closed for 150 s first")
        await r.switch(True)
        starts = []
        for cycle in range(2):
            if cycle:
                await _rooms_satisfied(r)
                got = await r.ha.until(lambda: _ch_is(r, False), 420, 5)
                r.check(
                    got is not None,
                    f"heating off once the rooms are satisfied (after {got and round(got)} s)",
                )
                r.check(
                    await _valves_closed_for(r, 150, 900),
                    "every valve closed for 150 s before the call",
                )
            # A long call: rooms 3 K below their setpoints keep a valve open well past the
            # delay; a pulse shorter than the delay would never start the boiler (VT's rule,
            # said in the option's description).
            for zone, target in ZONES:
                await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
            await r.zones()
            opened = await r.ha.until(lambda: _any_valve_open(r), 420, 1)
            t_call = time.time()
            on = await r.ha.until(lambda: _ch_is(r, True), 300, 1)
            waited = None if on is None else round(time.time() - t_call)
            starts.append(waited)
            r.note(
                f"a valve opened {opened and round(opened)} s after the call; heating on "
                f"{waited} s after it"
            )
        r.check(
            all(s is not None and s >= 115 for s in starts),
            f"each start waited at least 120 s: {starts}",
        )
    finally:
        # Restored whatever failed above, so the next scenario finds the base (L7).
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        await r.options()


async def _rooms_satisfied(r: Run) -> None:
    """Every room above its setpoint: VT closes the valves at its next cycle."""
    for zone, _target in ZONES:
        await r.ha.call("climate", "set_temperature", entity_id=f"climate.{zone}", temperature=15.0)


async def _valves_closed_for(r: Run, seconds: float, limit: float) -> bool:
    """Every valve closed for ``seconds`` running, within ``limit`` seconds."""
    start, since = time.time(), None
    while time.time() - start < limit:
        if await _any_valve_open(r):
            since = None
        elif since is None:
            since = time.time()
        elif time.time() - since >= seconds:
            return True
        await r.ha.wait(5)
    return False


async def _any_valve_open(r: Run) -> bool:
    return any([await r.s(f"switch.boiler_sim_{zone}_valve") == "on" for zone, _target in ZONES])


async def _ch_is(r: Run, on: bool) -> bool:
    return (await r.s("binary_sensor.otgw_sim_boiler_master_ch_enabled")) == ("on" if on else "off")


SCENARIOS = {
    f.__name__: f
    for f in (
        B1,
        B2,
        B4,
        B5,
        B7,
        C1,
        C2,
        C3,
        C4,
        C5,
        C8,
        D1,
        D2,
        D3,
        D5,
        D6,
        D7,
        D8,
        D8b,
        F1,
        F2,
        G1,
        G2,
        G3,
        H1,
        E1,
        E2,
        E3,
    )
}


# --- the instance's base state, and the evidence of a failure ---------------------------------

# What every scenario of a path expects to find, as each instance is set up (docs/en/testing/test-environment.md):
# keys of the plugin's stored control options ("curve.x" inside the curve; "circuit.x" in the
# first circuit, which holds the highest water temperature since I8). A key the entry does not
# store takes the plugin's default, which is what the base means — so a key expected empty
# (None) must not be stored, and any other is compared only where stored. I28: "mixing.x" in the
# first circuit behind a mixing valve the plugin runs — on the stand-alone and entity instances
# (setup_instance.MIXING_ROLES), its curve as set up, which MV7 changes and puts back; an entry
# without one stores none of these keys.
MIXING_BASE: dict[str, object] = {
    "mixing.mixing_target": "curve",
    "mixing.mixing_slope": 0.5,
    "mixing.mixing_shift": 0.0,
    "mixing.max_flow": 45.0,
    "mixing.floor_limiter": True,
}
BASE_EXPECT: dict[str, dict[str, object]] = {
    "opentherm_gw": {
        # The starts criterion's instances store the boiler's own curve (shift 5 K): a gateway
        # scenario on one of them is not run (J4 of 2026-11-18).
        "curve.shift": 1.3,
        "circuit.max_flow": None,
        "restart_entity": None,  # W29: C8 picks one and takes it off
        "vt_boiler_helper": "input_boolean.j4_vt_central_boiler",  # I12.8
        "comfort_correction": False,
        "curve.slope": 0.97,
        **MIXING_BASE,
    },
    "entity": {
        **MIXING_BASE,
        # T9: N9 and N10 set the entry up as EMS-ESP and ESPHome, and put "another entity" back.
        "boiler.connection": "other_entity",
        "write_type": "held",
        "ch_write_type": "held",
        "hand_back": "value",
        "hand_back_value": 0.0,
        "own_room_controller": False,
        "vt_boiler_helper": "input_boolean.j4_vt_central_boiler",  # I12.8
        "comfort_correction": False,
    },
    "relay": {
        "relay_off_timer": "none",
        "relay_power_on_state": "off",
        "relay_rest_state": "off",
        "relay_is_separate_contact": True,
        "own_room_controller": False,
        "vt_boiler_helper": "input_boolean.j4_vt_central_boiler",  # I12.8
    },
}


def stored_control() -> dict[str, object]:
    """The plugin entry's stored control options, flattened, with its first circuit's and the
    boiler's connection — read from the instance's own .storage (read only)."""
    raw = json.loads(ssh(f"docker exec {CONTAINER} cat /config/.storage/core.config_entries"))
    entry = next(e for e in raw["data"]["entries"] if e["domain"] == "vtherm_smart_boiler")
    return flat_options(entry["options"])


def flat_options(options: dict) -> dict[str, object]:
    """The entry's options as ``BASE_EXPECT`` names them: its control options flattened, its
    first circuit's, its first mixing circuit's (I28) and the boiler's connection."""
    flat: dict[str, object] = {}
    for key, value in options.get("control", {}).items():
        if isinstance(value, dict):
            flat |= {f"{key}.{k}": v for k, v in value.items()}
        else:
            flat[key] = value
    circuits = options.get("circuits") or [{}]
    flat |= {f"circuit.{k}": v for k, v in circuits[0].items() if v is not None}
    mixing = next((c for c in circuits if c.get("control") == "mixing_valve"), {})
    flat |= {f"mixing.{k}": v for k, v in mixing.items() if v is not None}
    connection = (options.get("boiler") or {}).get("connection")
    if connection is not None:
        flat["boiler.connection"] = connection
    flat["circuits"] = len(circuits)
    return flat


def base_drift(control: dict[str, object]) -> list[str]:
    expected = BASE_EXPECT.get(str(control.get("write_path")), {})
    return [
        f"{key}: {control[key]!r}, the base {value!r}"
        for key, value in expected.items()
        if key in control and control[key] != value
    ]


# Home Assistant writes its config entries to disk a few seconds after a change: a base just
# saved (base.py, a scenario's restore) is read again before a scenario is refused (J4 of
# 2026-11-18: B1 and C1 NOT RUN right after base.py, then passed).
BASE_READ_TRIES = 3
BASE_READ_WAIT_S = 10.0
# The gateway topology each scenario needs: the stand-alone gateway's own, the rest the
# gateway with a wall thermostat — a scenario on an instance of another role is not run (J4 of
# 2026-11-18: no scenario's role was checked).
# The stand-alone instance's simulator holds the hot-water tank: the hot-water request (I22) and
# the ignition counts run there too (tank.py, Z1 to Z8).
STANDALONE = frozenset({"S1", "S2", "S3", "S4", "Z1", "Z2", "Z3", "Z4", "Z5", "Z6", "Z7", "Z8"})
# The configuration's role (devenv/config/*.yaml, input_text.j4_role): a scenario runs only on
# an instance of its role — the gateway's scenarios not on a relay, an entity path, a stand-alone
# gateway or a starts instance, and the other way round (the test session's review of
# 2026-11-22: the base and topology alone let a starts instance pass after base.py gateway).
# A scenario whose module adds it here runs on an instance of any role: what it checks is the same
# on every configuration (DB1, the plugin in the VTherm Dashboard installed on the instance; the
# deploy sends no dashboard).
ANY_ROLE: set[str] = set()
# A scenario whose module adds it here only looks: it runs on the instance as it is — no clean
# state before it, no reset after, control never switched (DB1: on 2026-12-10 its switch-off cost
# a running starts measurement its window).
LOOKS_ONLY: set[str] = set()
# A scenario whose module names its roles here runs on an instance of one of them (I28: MV1 to
# MV7, mixing.py, on the two instances whose simulator has a mixing valve).
SCENARIO_ROLES: dict[str, frozenset[str]] = {}


def scenario_roles(sid: str | None) -> set[str]:
    """The roles an instance may have for the scenario ``sid``; any for none."""
    if sid is None or sid in ANY_ROLE:
        return {"gateway", "relay", "entity", "standalone", "starts"}
    if sid in SCENARIO_ROLES:
        return set(SCENARIO_ROLES[sid])
    if sid in STANDALONE:
        return {"standalone"}
    if sid[:1] == "R" and sid[1:].isdigit():
        return {"relay"}
    if sid[:1] in ("N", "U") and sid[1:].isdigit():
        return {"entity"}
    if sid == "L1" and os.environ.get("J4_WRITE_PATH") == "entity":
        return {"entity"}
    return {"gateway"}


def floor_drift(control: dict[str, object], role: str | None) -> list[str]:
    """The floor's circuit behind its mixing valve, which every role of ``MIXING_ROLES`` holds as
    set up: ``base_drift`` compares the ``mixing.x`` keys only where stored, so an entry left
    without it — S3 takes it off for its run and puts it back — would pass unseen (L57's review,
    J4 on qas 67dc3dee)."""
    from setup_instance import MIXING_ROLES

    if role in MIXING_ROLES and control.get("mixing.control") != "mixing_valve":
        return [
            "the floor's circuit behind its mixing valve is missing: put it back with "
            "setup_instance.ensure_mixing_circuit, then its curve with enter_mixing_curve, as "
            "S3's floor_back does"
        ]
    return []


def water_drift(control: dict[str, object], role: str | None) -> list[str]:
    """The gateway instance's one circuit, all of it on the main curve: a W32 scenario that broke
    off (WC2 to WC7) may leave a second one, or a water of its own, stored."""
    if role != "gateway":
        return []
    found = [] if control.get("circuits", 1) == 1 else [f"circuits: {control['circuits']}, not 1"]
    return found + [
        f"circuit.{key}: {control[f'circuit.{key}']!r}, the base has the main curve's water"
        for key in ("water_choice", "floor_choice")
        if control.get(f"circuit.{key}") not in (None, "main_curve")
    ]


def topology_drift(
    control: dict[str, object], sid: str | None, role: str | None = None
) -> list[str]:
    """The gateway topology the scenario ``sid`` needs, against the stored one: the stand-alone
    gateway's for its own scenarios and for any run on the stand-alone instance (``role``; I28's
    MV1 to MV7 run there and on the entity instance)."""
    if sid is None or control.get("write_path") != "opentherm_gw":
        return []
    standalone = sid in STANDALONE or role == "standalone"
    needed = "gateway_standalone" if standalone else "gateway_with_thermostat"
    found = control.get("topology")
    return [] if found == needed else [f"topology: {found!r}, the scenario's {needed!r}"]


async def base_problem(r: Run, sid: str | None = None) -> str | None:
    """``None`` with the instance in its base state, of the role the scenario ``sid`` needs;
    else why a scenario must not run on it — its base changed, its role is another, or it could
    not be read: a scenario never runs unchecked (J4 of 2026-10-14). A drift is read again
    before it counts: the last save may not be on disk yet. A scenario of any role (``ANY_ROLE``)
    takes each role's base as it is: its base is only read and noted."""
    role = (await r.ha.state(ROLE_ENTITY) or {}).get("state")
    if role is None:
        return (
            f"no role marker ({ROLE_ENTITY}): deploy the instance with this commit's "
            "configuration first"
        )
    if role not in scenario_roles(sid):
        return f"the instance's role is {role!r}, the scenario's {sorted(scenario_roles(sid))}"
    for attempt in range(BASE_READ_TRIES):
        try:
            control = await asyncio.to_thread(stored_control)
        except Exception as err:
            return f"the base could not be read ({err}): check the instance, then run again"
        drift = (
            []
            if sid in ANY_ROLE
            else base_drift(control)
            + topology_drift(control, sid, role)
            + floor_drift(control, role)
            + water_drift(control, role)
        )
        if not drift or attempt == BASE_READ_TRIES - 1:
            break
        await asyncio.sleep(BASE_READ_WAIT_S)
    r.note(f"base: {base_line(control)}")
    if drift:
        # The floor's circuit has a tool of its own (J4 on qas 284af33): base.py mixing.
        mixing = any(item.startswith("mixing.") for item in drift)
        return (
            "the instance is not in its base state (an earlier scenario left it changed; "
            + (
                "restore it first, the floor's circuit with base.py mixing): "
                if mixing
                else "restore it first): "
            )
            + "; ".join(drift)
        )
    return None


def base_line(control: dict[str, object]) -> str:
    keys = ["write_path", "topology", *BASE_EXPECT.get(str(control.get("write_path")), {})]
    return ", ".join(f"{k} {control[k]!r}" for k in dict.fromkeys(keys) if k in control)


# L29: the plugin's own log lines a failed scenario's diagnosis keeps besides its warnings and
# errors, by scenario — an extended regular expression for ``grep -E``; a scenario's module adds
# its own (tank.py: the hot-water request's lines, which say when the plugin turned it on and
# off, and the return the removed built-in "heat now" still owed, to the millisecond).
DIAGNOSIS_LINES: dict[str, str] = {}
DIAGNOSIS_TAIL = 12  # the last lines kept: of the warnings and errors alone
DIAGNOSIS_TAIL_KEPT = 40  # with a scenario's own lines


def diagnosis_log(since: dt.datetime, container: str, keep: str | None = None) -> str:
    """The command reading the plugin's warnings and errors in the instance's log since
    ``since`` — and, with ``keep``, its lines matching it."""
    wanted, tail = ("WARNING|ERROR", DIAGNOSIS_TAIL)
    if keep:
        wanted, tail = (f"{wanted}|{keep}", DIAGNOSIS_TAIL_KEPT)
    return (
        f"docker logs --since {since:%Y-%m-%dT%H:%M:%SZ} {container} 2>&1"
        f" | grep -a vtherm_smart_boiler | grep -a -E '{wanted}' | cut -c1-240 | tail -{tail}"
    )


async def diagnosis(r: Run, since: dt.datetime, sid: str | None = None) -> list[str]:
    """The evidence of a failed scenario: the plugin's warnings and errors since it began — and
    the scenario's own lines (``DIAGNOSIS_LINES``) —, the control state, the alarms on and the
    repair issues."""
    out: list[str] = []
    try:
        logs = await asyncio.to_thread(
            ssh, diagnosis_log(since, CONTAINER, DIAGNOSIS_LINES.get(sid or ""))
        )
        out += [f"log: {line.strip()}" for line in logs.splitlines() if line.strip()]
    except Exception as err:
        out.append(f"log: not read ({err})")
    try:
        st = await r.st("control_state")
        a = st["attributes"]
        out.append(
            f"control state: {st['state']}, reasons {a.get('reasons')}, latched "
            f"{a.get('latched_by')}, hand-back pending {a.get('hand_back_pending')}, "
            f"confirmation {a.get('hand_back_confirmation')}"
        )
        out.append(f"alarms on: {await r.alarms_on()}")
        out.append(f"issues: {[i['issue_id'] for i in await r.ha.issues()]}")
    except Exception as err:
        out.append(f"state: not read ({err})")
    return out


def in_order(kinds: list[str], wanted: list[str]) -> bool:
    """``wanted`` appear in ``kinds`` in this order, others between them allowed."""
    found = iter(kinds)
    return all(kind in found for kind in wanted)


# The gateway path's setpoint as written: OpenTherm's steps of 1/256 K, the gateway's display of
# 0.1 K — a written value within this of the decided one is it (F14's 0.05 K and the display's).
EXACT_SHOWN_K = 0.1


async def check_written_exactly(r: Run, since: float) -> None:
    """L12 (#184): the comfort correction at its limit is written exactly — the last setpoint
    the gateway got is the control state's target, not 0.47 K under it (the test session's
    review of 2026-11-22: no scenario read the value)."""
    target = await r.attr("control_state", "target")
    written = [v for _k, v in r.cmds(since, "setpoint")]
    last = written[-1] if written else None
    r.check(
        isinstance(target, (int, float))
        and last is not None
        and abs(float(last) - float(target)) <= EXACT_SHOWN_K,
        f"the limit written exactly (L12): written {last}, target {target}",
    )


class NotRun(Exception):
    """A scenario whose precondition does not hold on the instance: not run, its reason said
    (J4 of 2026-11-18: Q5 ran with SmartPI still learning from scratch)."""


class NotSettled(NotRun):
    """L43: the clean state a scenario starts from did not settle within its bound — no later
    scenario of the batch is run on that instance."""


def needs_correction() -> None:
    """I22: a scenario that switches the comfort correction on is not run while the correction
    is not offered (``options.CORRECTION_OFFERED``) — before it changes anything."""
    if not CORRECTION_OFFERED:
        raise NotRun(CORRECTION_NOT_OFFERED)


# I12.8: the plugin's own activation delay is gone — VT's central boiler waits its own, set in
# VT; the scenarios that set the plugin's are to be redone at I12.15.
_NO_PLUGIN_DELAY = "the plugin has no activation delay of its own since I12.8: VT's is set in VT"
# I12.9: the water interface is gone — nothing of the plugin's is shown on VT's thermostats.
_NO_WATER_INTERFACE = "the plugin shows no water data on VT's thermostats since I12.9"


async def main(ids: list[str]) -> None:
    async with HA() as ha:
        await run_batch(ha, ids)


async def run_batch(ha: HA, ids: list[str]) -> None:
    """The scenarios ``ids`` one after another on one instance, each checked against its base,
    from the clean state and back to it, its result printed and appended. L43 (review): at the
    first start that does not settle the batch stops — no clean state after it, and every
    scenario left reads NOT RUN at once with what was left, rather than waiting the clean
    state's bound twice for each."""
    unsettled: str | None = None
    for sid in ids:
        fn = SCENARIOS[sid]
        start = dt.datetime.now(dt.UTC)
        print(f"--- {sid} {start:%H:%M:%S} {fn.__doc__.strip()}", flush=True)
        if unsettled is not None:
            r = Run(ha, {})
            r.ok = False
            r.notes.append(f"NOT RUN — {unsettled}")
            verdict = "NOT RUN"
        else:
            r = Run(ha, await ha.entities())
            # The instance as the scenario finds it: a scenario never runs on an instance an
            # earlier one left changed — its result would be another configuration's.
            problem = await base_problem(r, sid)
            if problem is not None:
                r.ok = False
                r.notes.append(f"NOT RUN — {problem}")
                verdict = "NOT RUN"
            else:
                not_run = False
                looks = sid in LOOKS_ONLY  # run on the instance as it is (DB1)
                try:
                    if not looks:
                        await r.start_clean()
                    await fn(r)
                except NotSettled as reason:
                    not_run = True
                    unsettled = f"{reason} — at {sid}'s start; the batch stopped there"
                    r.notes.append(f"NOT RUN — {reason}")
                except NotRun as reason:
                    not_run = True
                    r.notes.append(f"NOT RUN — {reason}")
                except Exception:
                    r.ok = False
                    last = traceback.format_exc().strip().splitlines()[-1]
                    r.notes.append(f"FAIL exception: {last}")
                    traceback.print_exc()
                finally:
                    # Nothing ran on an instance that did not settle; one that only looked is
                    # left as it was.
                    if unsettled is None and not looks:
                        try:
                            await r.zones_enabled()
                            await r.reset()
                        except Exception:
                            traceback.print_exc()
                verdict = "NOT RUN" if not_run else "PASS" if r.ok else "FAIL"
                if verdict == "FAIL":
                    r.notes += [f"diagnosis — {line}" for line in await diagnosis(r, start, sid)]
        text = (
            f"\n### {sid} — {verdict} ({start:%H:%M}–{dt.datetime.now(dt.UTC):%H:%M} UTC, "
            f"code {CODE})\n{fn.__doc__.strip()}\n" + "\n".join(f"- {n}" for n in r.notes) + "\n"
        )
        await asyncio.to_thread(append_result, text)
        print(text, flush=True)


# --- long scenarios -------------------------------------------------------------------------


async def D4(r: Run):
    """another controller: stepped aside, and control stays aside once it is quiet — nothing brings
    it back by itself; the repair issue's "Restore control" does, whatever the wall thermostat's
    program asks for then. The controller still writing makes it step aside again, with the
    issue back and nothing fought: the day's one rewrite is spent"""
    try:
        d = await r.options()
        r.note(f"options {d.get('type')}")
        await r.switch(True)
        await r.ha.wait(TRACE)
        await r.sim("force_setpoint", value=62)
        got = await r.ha.until(lambda: _handed_back(r), 300, 10)
        st = await r.st("control_state")
        r.check(
            got is not None and st["attributes"].get("latched_by") == ["outside_change"],
            f"stepped aside after {got and round(got)} s: {st['attributes'].get('latched_by')}",
        )
        r.check(r.cmds(0)[-3:] == SAFE, f"last three: {r.cmds(0)[-3:]}")
        await r.sim("force_setpoint")
        t = time.time()
        await r.ha.wait(4200)
        r.check(
            r.cmds(t) == [] and not await r.override() and await _handed_back(r),
            f"quiet for 70 min: no return by itself ({r.cmds(t)})",
        )
        issue = await _latch_issue(r)
        r.check(issue is not None and issue["is_fixable"], f"a repair with its button: {issue}")
        answer = await _restore_control(r, issue)
        r.check(answer == "create_entry", f"control restored from the repair: {answer}")
        got = await r.ha.until(r.override, 120, 10)
        st = await r.st("control_state")
        r.check(
            got is not None
            and st["state"] in ("heating", "idle")
            and st["attributes"].get("latched_by") == [],
            f"a new session: {st['state']}, override after {got and round(got)} s",
        )
        r.check(await _latch_issue(r) is None, "the repair is gone")
        spent = await _setpoint_rewrite(r)
        await r.ha.wait(TRACE)
        await r.sim("force_setpoint", value=62)
        got = await r.ha.until(lambda: _handed_back(r), 300, 10)
        r.check(
            got is not None, f"the controller still writing: aside after {got and round(got)} s"
        )
        r.check(r.cmds(0)[-3:] == SAFE, f"last three: {r.cmds(0)[-3:]}")
        r.check(await _latch_issue(r) is not None, "the repair is back")
        after = await _setpoint_rewrite(r)
        r.check(
            spent is not None and after == spent, f"no second rewrite that day: {spent}, {after}"
        )
    finally:
        await r.sim("force_setpoint")
        await r.switch(False)
        await r.ha.wait(10)
        await r.options()


async def _latch_issue(r: Run) -> dict | None:
    """The repair issue of a control that stepped aside and stays so, or None."""
    found = await r.ha.issues()
    return next((i for i in found if i["issue_id"].startswith("control_latched_")), None)


async def _setpoint_rewrite(r: Run) -> str | None:
    """When the setpoint's one rewrite of the day was made, as the diagnostics tell it."""
    entry = await r.ha.entry("vtherm_smart_boiler")
    path = f"/api/diagnostics/config_entry/{entry['entry_id']}"
    status, found = await r.ha.rest("GET", path)
    if status != 200:
        return None
    return (found["data"]["control"]["rewrites"].get("setpoint") or {}).get("used_at")


async def _restore_control(r: Run, issue: dict | None) -> str:
    """The repair's dialog opened and confirmed, as a person does it; how it ended."""
    if issue is None:
        return "no repair to confirm"
    fix = "/api/repairs/issues/fix"
    body = {"handler": "vtherm_smart_boiler", "issue_id": issue["issue_id"]}
    status, form = await r.ha.rest("POST", fix, body)
    if status != 200 or form.get("type") != "form":
        return f"no dialog: {status} {form}"
    status, done = await r.ha.rest("POST", f"{fix}/{form['flow_id']}", {})
    if status != 200:
        return f"{status} {done}"
    return done["type"] if done["type"] != "abort" else f"abort {done.get('reason')}"


async def _handed_back(r: Run) -> bool:
    return await r.s("control_state") == "handed_back"


# The correction reaches its 3 K in about 2 h of heat flow, and tells at its edge after 3 h
# there (J4 of 2026-11-18: E4's 3 h ended before the notice could come). In the house of 22 h it
# rose after about 65 min, reached 3 K after about 2 h 20 min and told after 5.5 h (J4 of
# 2026-11-23, L19): 8 h at most, done as soon as it tells.
E4_LOOKS = 96


async def E4(r: Run):
    """the comfort correction raises the water by 3 K at most — written exactly at its limit
    (L12) — and says so at its edge. Not run while the correction is not offered (I22)"""
    needs_correction()
    try:
        d = await r.options(curve={"comfort_correction": True})
        r.note(f"options {d.get('type')}")
        r.ent.update(await r.ha.entities())
        await r.ha.call(
            "climate", "set_temperature", entity_id="climate.zone_bath", temperature=26.0
        )
        # More load, so the burner keeps running: the correction rises only while heat flows.
        for zone, target in ZONES:
            await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
        t = time.time()
        await r.switch(True)
        await r.ha.wait(120)
        base = max(v for k, v in r.cmds(t, "setpoint"))
        r.note(f"curve's setpoint at the start {base}")
        seen = []
        for _ in range(E4_LOOKS):
            await r.ha.wait(300)
            sp = [v for k, v in r.cmds(t, "setpoint")]
            seen.append(max(sp))
            if await r.s("alarm_correction_at_limit") == "on":
                break
        r.note(f"highest setpoint every 5 min: {seen}")
        r.check(max(seen) > base + 1.0, "the correction worked")
        r.check(max(seen) <= base + 3.1, "and stayed within 3 K")
        at_edge = await r.s("alarm_correction_at_limit") == "on"
        r.check(at_edge, "told at the edge")
        if at_edge:
            await check_written_exactly(r, t)
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await r.options()


async def C6(r: Run):
    """no outdoor reading at all: the last value held 1 h (the owner's decision of 2026-11-30;
    3 h before), with a repair issue after 15 min naming it; then the last day's mean of the
    recorded readings — the cold-day value where under 6 h were recorded (I14.11, the owner's
    answer) — never zero heat; a reading back ends both. After the cold day the water falls back
    to the curve's at the ramp's rate, 1 K a minute, not at once: the ramp works both ways (the
    owner's decision of 2026-11-30)"""
    await r.switch(True)
    await r.ha.wait(60)
    for sig in ("outdoor", "weather"):
        await r.sim("fail_signal", signal=sig)
    t = time.time()
    await r.ha.wait(1200)
    st = await r.st("control_state")
    r.check(
        "outdoor_held" in (st["attributes"].get("reasons") or [])
        and st["attributes"].get("outdoor_source") == "held",
        f"held: {st['attributes'].get('outdoor_source')} {st['attributes'].get('reasons')}",
    )
    issues = [i["issue_id"] for i in await r.ha.issues()]
    r.check(
        any(i.startswith("outdoor_lost_") for i in issues), f"repair issue after 15 min: {issues}"
    )
    # Past the hour's hold, counted from the last reading before the failure: 20 + 50 min.
    await r.ha.wait(3000)
    st = await r.st("control_state")
    reasons = st["attributes"].get("reasons") or []
    source = st["attributes"].get("outdoor_source")
    r.note(f"outdoor source {source}, reasons {reasons}")
    # An instance that has run for 6 h or more has the day's mean; a fresh one the cold day.
    r.check(
        (source, "outdoor_average" in reasons) == ("average_24h", True)
        or (source, "outdoor_unknown" in reasons) == ("cold_day", True),
        f"then the stand-in named: {source} {reasons}",
    )
    sp = r.cmds(t, "setpoint")
    ch = r.cmds(t, "ch")
    r.check(
        sp and sp[-1][1] >= 20.0 and (not ch or ch[-1][1] is True) and await r.override(),
        f"heating on the stand-in: last setpoint {sp[-1] if sp else None}, last CH {ch[-1] if ch else None}",
    )
    for sig in ("outdoor", "weather"):
        await r.sim("fail_signal", signal=sig, failed=False)
    await r.ha.wait(120)
    issues = [i["issue_id"] for i in await r.ha.issues()]
    r.check(not any(i.startswith("outdoor_lost_") for i in issues), f"issue gone: {issues}")
    back = (await r.st("control_state"))["attributes"].get("outdoor_source")
    r.check(back in ("sensor", "weather"), f"a reading back: {back}")
    if source != "cold_day":
        r.note("no fall to see: the day's mean stood in, the water near the curve's already")
        return
    # The cold day's water (the curve at −15 °C) falls to the curve's from the next decision (5 min
    # at most) at the ramp's 1 K a minute: a minute after the target fell by more than 5 K, the
    # water written is still over 2 K above it, the ramp named (S-23, kept on 2026-11-30).
    high = sp[-1][1] if sp else None
    fell = await r.ha.until(lambda: _target_below(r, None if high is None else high - 5.0), 420, 15)
    t_fell = time.time()
    await r.ha.wait(60)
    st = await r.st("control_state")
    target = st["attributes"].get("target")
    written = [v for _k, v in r.cmds(t_fell, "setpoint")]
    r.check(
        fell is not None
        and isinstance(target, (int, float))
        and bool(written)
        and written[-1] > target + 2.0
        and "ramp" in (st["attributes"].get("reasons") or []),
        f"the fall from the cold day ramped: from {high} to target {target}, "
        f"written {written[-3:]}, reasons {st['attributes'].get('reasons')}",
    )


async def _target_below(r: Run, value: float | None) -> bool:
    target = await r.attr("control_state", "target")
    return value is not None and isinstance(target, (int, float)) and target < value


SCENARIOS.update({f.__name__: f for f in (D4, E4, C6)})


# --- scenarios through the test-only fault injector (j4_faults) and set_room_temperature ----

MAIN_022 = {"monitoring_since": 0.0, "control": {}, "control_store": 1}


async def _first_after(r: Run, t: float, wait: float = 40):
    await r.ha.wait(wait)
    return r.cmds(t)


async def M1(r: Run):
    """the plugin's own monitor fails: after 5 min the safe hand-back, a blocker; works again: back by itself"""
    await r.switch(True)
    await r.ha.wait(60)
    t = time.time()
    await r.ha.call("j4_faults", "monitor", failing=True)
    await r.ha.wait(240)
    r.check(
        ("setpoint", 0) not in r.cmds(t) and await r.override(), "four minutes: control goes on"
    )
    await r.ha.wait(90)
    r.check(r.cmds(t)[-3:] == SAFE, f"then the safe hand-back: {r.cmds(t)[-3:]}")
    st = await r.st("control_state")
    r.check(
        st["state"] == "not_allowed" and st["attributes"].get("latched_by") == [],
        f"a blocker, not a latch: {st['state']}",
    )
    r.check(
        "monitor_failed" in (await r.attr("control", "blockers") or []), "blocker monitor_failed"
    )
    r.note(f"issues {[i['issue_id'] for i in await r.ha.issues()]}")
    t2 = time.time()
    await r.ha.wait(120)
    r.check(r.cmds(t2) == [], "nothing written while it fails")
    await r.ha.call("j4_faults", "monitor", failing=False)
    await r.ha.wait(30)
    r.check(not await r.override(), "not yet after 30 s (it must work for a minute)")
    await r.ha.wait(150)
    r.check(await r.override() and await r.s("control") == "on", "resumed by itself")
    r.note(f"issues {[(i['issue_id'], i.get('translation_key')) for i in await r.ha.issues()]}")


async def C7(r: Run):
    """the boiler link lost twice within an hour (I13.2): control takes the boiler again a
    minute after the first loss ends, ten minutes after the second — a link that keeps dropping
    does not hand the boiler back and take it again every few minutes"""

    async def handed_back() -> bool:
        return await r.s("control_state") == "handed_back"

    async def taken() -> bool:
        return await r.s("control_state") in ("heating", "idle")

    await r.switch(True)
    await r.ha.wait(60)
    back: list[float | None] = []
    for loss in (1, 2):
        await r.sim("fail_signal", signal="flow")
        lost = await r.ha.until(handed_back, 480, 5)  # stale for 5 min: lost
        r.check(lost is not None, f"loss {loss}: handed back after {lost and round(lost)} s")
        await r.sim("fail_signal", signal="flow", failed=False)
        back.append(await r.ha.until(taken, 900, 5))
        r.note(f"loss {loss}: taken again after {back[-1] and round(back[-1])} s of fresh data")
    first, second = back
    r.check(
        first is not None and first < 180,
        f"first loss: back within 3 min ({first and round(first)} s)",
    )
    r.check(
        second is not None and 540 <= second <= 780,
        f"second loss within the hour: back after about 10 min ({second and round(second)} s)",
    )


async def K1(r: Run):
    """a crashed run's stores (held, never given back): the full hand-back first, control off"""
    t = time.time()
    await r.ha.call(
        "j4_faults",
        "restart_with_stores",
        main=MAIN_022,
        control={
            "controlling": True,
            "last_command": {"heating": True, "setpoint": 55.0, "at": t - 600},
        },
    )
    c = await _first_after(r, t)
    r.ent.update(await r.ha.entities())
    r.check(c[:3] == SAFE, f"first: {c[:3]}")
    r.check(await r.s("control") == "off", f"switch {await r.s('control')}")
    n = len(r.ha.since(t))
    await r.ha.wait(180)
    r.check(len(r.ha.since(t)) == n, "nothing more")


async def K2(r: Run):
    """an entry store of another version and no control store: the full hand-back first"""
    t = time.time()
    await r.ha.call(
        "j4_faults",
        "restart_with_stores",
        main={"control": {"controlling": False}},
        main_version=99,
        control_removed=True,
    )
    c = await _first_after(r, t)
    r.check(c[:3] == SAFE, f"first: {c[:3]}")
    r.check(await r.s("control") == "off", f"switch {await r.s('control')}")


async def K3(r: Run):
    """a stored latch with a hand-back owed: the hand-back first; the latch holds until off and on"""
    t = time.time()
    await r.ha.call(
        "j4_faults",
        "restart_with_stores",
        main=MAIN_022,
        control={
            "controlling": True,
            "latched": True,
            "latched_by": ["outside_change"],
            "hand_back_pending": True,
            "last_command": {"heating": True, "setpoint": 55.0, "at": t - 600},
        },
    )
    c = await _first_after(r, t)
    r.check(c[:3] == SAFE, f"first: {c[:3]}")
    t2 = time.time()
    await r.switch(True)
    await r.ha.wait(120)
    st = await r.st("control_state")
    r.check(
        r.cmds(t2) == []
        and st["state"] == "handed_back"
        and st["attributes"].get("latched_by") == ["outside_change"],
        f"latched: {st['state']} {st['attributes'].get('latched_by')}, {r.cmds(t2)}",
    )
    await r.switch(False)
    await r.ha.wait(5)
    await r.switch(True)
    await r.ha.wait(25)
    r.check(await r.override(), "the user's off and on cleared it")


async def K4(r: Run):
    """the entry store says a control store was kept, but it is gone: the full hand-back first, control off"""
    t = time.time()
    await r.ha.call("j4_faults", "restart_with_stores", main=MAIN_022, control_removed=True)
    c = await _first_after(r, t)
    r.check(c[:3] == SAFE, f"first: {c[:3]}")
    r.check(await r.s("control") == "off", f"switch {await r.s('control')}")
    r.note(f"issues {[i['issue_id'] for i in await r.ha.issues()]}")


async def K5(r: Run):
    """a gateway entry without the answer on its thermostat terminals (made before 0.2.2): control stays stopped"""
    t = time.time()
    await r.ha.call("j4_faults", "remove_options", section="control", keys=["thermostat_kind"])
    await r.ha.wait(20)
    r.ent.update(await r.ha.entities())
    res = await r.switch(True, refusal_ok=True)
    await r.ha.wait(600)
    r.check(r.cmds(t) == [], f"nothing written: {r.cmds(t)}")
    r.check(
        "thermostat_kind_unknown" in (await r.attr("control", "blockers") or []),
        f"blockers {await r.attr('control', 'blockers')}",
    )
    r.check(
        any("thermostat_kind_missing" in i["issue_id"] for i in await r.ha.issues()),
        f"issue: {[i['issue_id'] for i in await r.ha.issues()]}",
    )
    r.note(
        f"the thermostat's CH on the boiler: {await r.s('binary_sensor.otgw_sim_boiler_master_ch_enabled')}; switch answer {res}"
    )
    await r.switch(False)
    await r.ha.wait(5)
    await r.options()  # the answer given again
    r.check(
        not any("thermostat_kind_missing" in i["issue_id"] for i in await r.ha.issues()),
        "the issue goes with the answer",
    )


# I26.1 (the owner's decision of 2026-12-09): where the flame is known, the hold of VT's "off"
# never lights the burner — it only lets a burn that is running go on. The simulator's flame and
# hot water, as the plugin reads them on every role (setup_instance.py SIGNALS).
FLAME = "binary_sensor.boiler_sim_flame"
DHW_ACTIVE = "binary_sensor.boiler_sim_dhw_active"


def _off_throughout(before: dict[str, dict], now: dict[str, dict], entity_id: str) -> bool:
    """``entity_id`` off at both looks at the states and unchanged between them — the same
    ``last_changed``, so not on for a moment in between. Not shown at either: not known."""
    was, is_ = before.get(entity_id) or {}, now.get(entity_id) or {}
    changed = is_.get("last_changed")
    return (
        was.get("state") == is_.get("state") == "off"
        and changed is not None
        and was.get("last_changed") == changed
    )


def lit_in_hold(before: dict[str, dict], now: dict[str, dict], heating_on: bool) -> bool:
    """I26.1: whether the burner lit between two looks at the states (``before``, ``now``, by
    entity ID) while only the plugin's hold of VT's "off" kept heating on: the flame off, then on;
    VT's helper and hot water off throughout; the plugin's last heating command still on
    (``heating_on``). A call of VT's between the looks — the helper changed, however briefly —, a
    hot-water run, heating off, or a state not shown is not that."""
    flame_was = (before.get(FLAME) or {}).get("state")
    flame_is = (now.get(FLAME) or {}).get("state")
    return (
        heating_on
        and (flame_was, flame_is) == ("off", "on")
        and _off_throughout(before, now, VT_HELPER)
        and _off_throughout(before, now, DHW_ACTIVE)
    )


async def heat_flows(r: Run) -> bool | None:
    """I26.1: whether heat flows now, as the plugin reads it — the simulator's flame on without
    hot water: ``True``; ``False`` with the flame off or hot water on; ``None`` where the flame is
    not shown (then the plugin's holds work by time, as before)."""
    flame = await r.s(FLAME)
    if flame not in ("on", "off"):
        return None
    return flame == "on" and await r.s(DHW_ACTIVE) != "on"


async def _flows_or_not_shown(r: Run) -> bool:
    return await heat_flows(r) is not False


# VT's "Stopped" ends heating at once (the owner's decision of 2026-12-07, after J4 on qas e31cbda
# asked; it replaces L45's of the same day, where "Stopped" waited ``VT_OFF_HOLD_S`` like any
# "off"): VT holds every room off by its central mode, so the plugin skips the hold meant for its
# cycles' boundaries (``core.controller.stopped_by_central_mode``). E5 allows a control step, VT's
# own reaction and the runner's poll — well inside the 2-min hold.
E5_STOP_S = 45.0
# I26.1, I26.2: "at once" is told from the hold of VT's "off" only while that hold would run its
# whole length — heat flowing at "Stopped" and until the gateway's CH enable went off — and only
# within the hold in force, which a held "off" waits from VT's "off", after "Stopped". So E5 waits
# for the burner burning before "Stopped" (E5_FLAME_S: the water cooling to the burner's start and
# the boiler's restart lockout), judges within the hold in force less E5_HOLD_MARGIN_S (the
# runner's poll and VT's own reaction) where that is shorter than E5_STOP_S, and fails a run where
# heat stopped flowing before the CH enable went off: any hold would have ended then too, so the run
# proves nothing about "Stopped" (as L49). A flame not shown is judged by time, as before.
E5_FLAME_S = 600.0
E5_HOLD_MARGIN_S = 5.0
# A hold so short that less than this is left — VT's reaction, a control step and the poll (L50:
# 7.2 s) — tells nothing from "Stopped": with 0 s (I26.2, the source ``none``) any "off" applies
# at once, so E5 judges within E5_STOP_S and says so.
E5_TOLD_MIN_S = 15.0
E5_FROST_S = 30.0  # the room at 4 °C watched this long, heating still off
# L49 (J4 on qas 26fea48): E5 passed while the boiler had not heated before "Stopped", so it proved
# nothing. The living room is put 2 K under its target, and heating must be on for it — VT's
# demand and the boiler's CH enabled (``_demand``) — within this bound before "Stopped".
E5_HEAT_S = 300.0
# L50 (J4 on qas d501a71): E5 pressed "Stopped" 20 ms after heating started and judged "off" by
# control's own state and CH commands; only the recorder showed the gateway's CH enable going off,
# 7.2 s after "Stopped". Now heating runs E5_RUN_S first — two of the plugin's 10-s control steps,
# so at least one whole step after the start decides "on" again: a burn under way, not a start
# still being written — with the gateway's CH enable read back on at every read; then "off" is
# that read-back going off within E5_STOP_S, control idle with its CH command off the second
# witness. The gateway's read-back is read every E5_POLL_S throughout.
E5_RUN_S = 20.0
E5_POLL_S = 2.0
E5_CH_READ_BACK = "binary_sensor.otgw_sim_boiler_master_ch_enabled"


async def _no_heat_since(r: Run, since: float) -> bool:
    """Control idle with heating off: its last heating command since ``since`` off, or none."""
    ch = r.cmds(since, "ch")
    return await r.s("control_state") == "idle" and (not ch or ch[-1][1] is False)


async def _gateway_ch_reads(r: Run, seconds: float) -> list[object]:
    """The gateway's CH enable as read back — what the boiler gets — every E5_POLL_S for
    ``seconds``: at once, then after each wait (L50)."""
    reads = [await r.s(E5_CH_READ_BACK)]
    for _ in range(round(seconds / E5_POLL_S)):
        await r.ha.wait(E5_POLL_S)
        reads.append(await r.s(E5_CH_READ_BACK))
    return reads


def e5_told(hold: float) -> bool:
    """Whether the hold in force leaves time to tell "Stopped" from it (``E5_TOLD_MIN_S``)."""
    return hold - E5_HOLD_MARGIN_S >= E5_TOLD_MIN_S


def e5_bound(hold: float) -> float:
    """How long after "Stopped" E5 waits for heating off (I26.2): ``E5_STOP_S``, or less than the
    hold in force by ``E5_HOLD_MARGIN_S`` where that is shorter — an "off" seen sooner was not
    held. A hold too short to tell "Stopped" from (``e5_told``; 0 s: none) leaves E5_STOP_S."""
    return min(E5_STOP_S, hold - E5_HOLD_MARGIN_S) if e5_told(hold) else E5_STOP_S


async def _off_after_stopped(r: Run, since: float, bound: float = E5_STOP_S) -> dict[str, float]:
    """The witnesses of heating off after "Stopped" (``since``), read every E5_POLL_S within
    ``bound``, each with the seconds to its first read off: ``gateway``, the gateway's CH enable
    read back off — the judge (L50) —, and ``control``, control idle with its last CH command
    since ``since`` off — the second witness. One not seen off within the bound is absent.
    ``flow_ended``: heat no longer flowing (``heat_flows``) at a read before the gateway's CH
    enable was seen off (I26.1)."""
    first: dict[str, float] = {}

    async def both() -> bool:
        if await _ch_is(r, False):
            first.setdefault("gateway", time.time() - since)
        elif await heat_flows(r) is False:
            first.setdefault("flow_ended", time.time() - since)
        if await _no_heat_since(r, since):
            first.setdefault("control", time.time() - since)
        return {"gateway", "control"} <= first.keys()

    await r.ha.until(both, bound, E5_POLL_S)
    return first


def _seen(off: dict[str, float], witness: str) -> str:
    return f"{off[witness]:.1f} s after" if witness in off else "not within it"


async def E5(r: Run):
    """VT "Stopped": heating off at once — the gateway's CH enable read back off within
    E5_STOP_S, not after the plugin's hold on VT's "off" in force (2 min by default; I26.2), and
    control idle with its CH command off, as every room is off by VT's central mode (the owner's
    decision of 2026-12-07) —; then a room at 4 °C behind the valve VT keeps closed gets no heat,
    no hand-back, no repair issue — "Stopped" means nobody heats, and frost protection is VT's
    (I12.10). Heating must be on before "Stopped" (L49), run E5_RUN_S at the gateway (L50), and
    the burner burn at "Stopped" and until the CH enable goes off (I26.1)"""
    await r.switch(True)
    living = dict(ZONES)["zone_living"]
    await r.sim("set_room_temperature", zone="zone_living", temperature=living - 2.0)
    heats = await r.ha.until(lambda: _demand(r), E5_HEAT_S, 5)
    r.check(
        heats is not None,
        f"heating on before Stopped, the living room calling (L49): "
        f"{await r.s('control_state')}, {await r.attr('control_state', 'reasons')}",
    )
    if heats is None:
        return
    # I26.1: a hold lets only a running burn go on — the burner burning first.
    burns = await r.ha.until(lambda: _flows_or_not_shown(r), E5_FLAME_S, 5)
    r.check(
        burns is not None,
        f"the burner burning before Stopped, no hot water (I26.1): flame {await r.s(FLAME)}, "
        f"hot water {await r.s(DHW_ACTIVE)}",
    )
    if burns is None:
        return
    reads = await _gateway_ch_reads(r, E5_RUN_S)
    flows = await heat_flows(r)
    runs = all(read == "on" for read in reads) and await _demand(r) and flows is not False
    r.check(
        runs,
        f"heating ran {E5_RUN_S:g} s before Stopped, the gateway's CH enable on at every read, "
        f"control's demand and heat flowing at its end (L50, I26.1): {reads}, "
        f"{await r.attr('control_state', 'reasons')}, heat flowing {flows}",
    )
    if not runs:
        return
    hold = await r.vt_off_hold()
    bound = e5_bound(hold)
    if not e5_told(hold):
        r.note(
            f"the hold in force, {hold:g} s, is too short to tell Stopped from VT's other 'off' "
            f"(I26.2): any 'off' applies at once; judged within {bound:g} s"
        )
    t = time.time()
    await r.ha.call(
        "select",
        "select_option",
        entity_id="select.central_configuration_central_mode",
        option="Stopped",
    )
    off = await _off_after_stopped(r, t, bound)
    st = await r.st("control_state")
    ch = r.cmds(t, "ch")
    r.check(
        "gateway" in off,
        f"the gateway's CH enable off at once after Stopped, within {bound:g} s, not after "
        f"the {hold:g}-s hold on VT's off (L50, I26.2): {_seen(off, 'gateway')}, "
        f"read back {await r.s(E5_CH_READ_BACK)}",
    )
    r.check(
        "control" in off,
        f"control idle with its CH command off within {bound:g} s, the second witness: "
        f"{st['state']}, {ch[-1:] if ch else []}, {_seen(off, 'control')}",
    )
    r.check(
        "flow_ended" not in off or not e5_told(hold),
        f"heat flowing until the gateway's CH enable went off, so the 'off' is Stopped's own, "
        f"not a hold ended by the flame (I26.1): heat stopped {_seen(off, 'flow_ended')}",
    )
    if {"gateway", "control"} <= off.keys():
        await r.sim("set_room_temperature", zone="zone_living", temperature=4.0)
        reads = await _gateway_ch_reads(r, E5_FROST_S)
        r.check(
            all(read == "off" for read in reads),
            f"no heat for a room at 4 °C behind the valve VT keeps closed: the gateway's CH "
            f"enable off at every read for {E5_FROST_S:g} s: {reads}",
        )
        r.check(await _no_heat_since(r, t), "control still idle, its CH command off")
    r.check(0 not in [v for k, v in r.cmds(t, "setpoint")], "no hand-back")
    issues = await r.ha.issues()
    frost = [i["issue_id"] for i in issues if i["issue_id"].startswith("frost_zone_closed")]
    r.check(not frost, f"no frost issue of the plugin's (I12.10): {frost}")


async def E6(r: Run):
    """an oversized boiler in mild weather starting often on its own: heating follows VT's
    central boiler and is never switched off while VT's helper is on"""
    valves = [f"switch.boiler_sim_{zone}_valve" for zone, _t in ZONES]
    try:
        await r.sim("set_boiler", profile="short_cycling")
        await r.sim("set_outdoor", temperature=10.0)
        await r.switch(True)
        t = time.time()
        seen: list[tuple[float, bool]] = []  # when, and whether a zone called
        starts, flame = 0, await r.s("binary_sensor.boiler_sim_flame") == "on"
        while time.time() - t < 3600:
            st = await r.ha.states()
            seen.append((time.time(), any(st.get(v, {}).get("state") == "on" for v in valves)))
            now_flame = st.get("binary_sensor.boiler_sim_flame", {}).get("state") == "on"
            starts += now_flame and not flame
            flame = now_flame
            await r.ha.wait(5)
        ch = [(at, v) for at, k, v in r.ha.since(t, "ch")]
        # J4 on qas 01ef0a6: the plugin follows VT's helper at once, 4 ms after the last valve
        # closes, so a valve sample seconds before still shows a call. The helper's changes as
        # the recorder kept them judge each switch-off: wrong only if the helper was on all
        # through the 10 s before it and the 2 s after (the runner's and the instance's clocks).
        helper = await history(r, VT_HELPER, t)
        wrong = [
            round(at - t) for at, on in ch if on is False and on_throughout(helper, at - 10, at + 2)
        ]
        # L36 (J4 on qas 9924a54): 5 with the profile's 3-K band; with 2 K, 11 in the model's
        # hour (tests/sim/test_control_loop.py, ``e6_starts``).
        r.check(starts >= 6, f"the boiler cycled: {starts} starts in the hour")
        r.check(any(calling for _w, calling in seen), "a zone called")
        r.check(
            not wrong,
            f"heating off only with no zone calling: {len(ch)} switchings, wrong at {wrong} s",
        )
        r.note(f"heating switchings {[(round(at - t), v) for at, v in ch][:20]}")
    finally:
        # The gateway role's own boiler (devenv/config/configuration.yaml): the role check keeps
        # E6 off a starts instance's condensing_large (J4 of 2026-11-18).
        await r.sim("set_boiler", profile="condensing_small")
        await r.sim("set_outdoor", temperature=3.0)


def period_path(entity_id: str, start: float, end: float) -> str:
    """The recorder's states of one entity from ``start`` to ``end`` (Unix times), its first the
    state at ``start``. Home Assistant answers a period with no end time for one day from its
    start: Z8's read of the week found nothing (L31, J4 on qas 9924a54), so the end is always
    given — quoted, as a ``+`` in a query reads as a space."""
    since = dt.datetime.fromtimestamp(start, dt.UTC).isoformat()
    until = quote(dt.datetime.fromtimestamp(end, dt.UTC).isoformat(), safe="")
    return (
        f"/api/history/period/{since}?filter_entity_id={entity_id}&end_time={until}"
        "&minimal_response&no_attributes"
    )


async def history(r: Run, entity_id: str, since: float) -> list[tuple[float, str]]:
    """An entity's states since a minute before ``since`` until now, as the recorder kept them:
    (when, on the instance's clock; state). The end a minute after now, for the instance's
    clock ahead of the runner's."""
    _s, h = await r.ha.rest("GET", period_path(entity_id, since - 60, time.time() + 60))
    return [
        (dt.datetime.fromisoformat(x["last_changed"]).timestamp(), x["state"])
        for x in (h[0] if h else [])
        if x.get("last_changed")
    ]


def on_throughout(states: list[tuple[float, str]], start: float, end: float) -> bool:
    """Whether the entity was "on" from ``start`` to ``end`` without a break."""
    before = [state for when, state in states if when <= start]
    within = [state for when, state in states if start < when <= end]
    return bool(before) and before[-1] == "on" and all(state == "on" for state in within)


GUARD_ALARMS = ("write_failed", "write_ignored", "outside_change", "commands_lost")


# L40 (J4 on qas 5ae24ee and 69ece67): the long burn's two causes for rooms short, held to the
# rooms the sensor names with them at the same read — one short room of the three is that room's
# own, ``room_not_warming``; more are the water's, ``water_too_cool`` (``core/long_run.py``,
# ``_classify``). L1 kept the first report only and took either cause, whatever the rooms.
LONG_BURN_CAUSES = ("water_too_cool", "room_not_warming")


def long_burn_report(burn: dict) -> tuple[str, tuple[str, ...]] | None:
    """The long-burn sensor's cause and the rooms it names (its ``zones``), from one read of its
    state; ``None`` while it tells no room short."""
    attributes = burn.get("attributes") or {}
    reason = attributes.get("reason")
    if burn.get("state") != "on" or reason not in LONG_BURN_CAUSES:
        return None
    return reason, tuple(sorted(attributes.get("zones") or ()))


def cause_mismatches(
    reports: list[tuple[int, str, tuple[str, ...]]],
) -> list[tuple[int, str, tuple[str, ...]]]:
    """L40: the reports (minute, cause, rooms) whose cause does not match the rooms named with
    it — one room for ``room_not_warming``, more for ``water_too_cool``."""
    return [
        (minute, reason, rooms)
        for minute, reason, rooms in reports
        if not (
            (reason == "room_not_warming" and len(rooms) == 1)
            or (reason == "water_too_cool" and len(rooms) > 1)
        )
    ]


async def L1(r: Run):
    """hours of control (J4_HOURS, 12) at a steady outdoor temperature (J4_OUTDOOR, -2 °C) on
    the gateway, or on the entities with J4_WRITE_PATH=entity, VT's TPI zones pulsing: the
    setpoint within its limits and kept alive (a held device needs no keep-alive), heating
    following VT's demand, no guard alarm, nothing latched, hot water never touched; a room left
    over 1 K short — the default curve too low, the comfort correction off (F11) — told by the
    long-burn sensor: water too cool where more than one room is short, that room not warming
    where it is alone in an otherwise satisfied house (I16.1) — each cause held to the rooms it
    names at the same read (L40); heating behind VT's "off" by no more than the plugin's hold in
    force (I26.2), and never a burner start while it held VT's "off" (I26.1)"""
    hours = float(os.environ.get("J4_HOURS", "12"))
    outdoor = float(os.environ.get("J4_OUTDOOR", "-2"))
    zones = [f"climate.{zone}" for zone, _t in ZONES]
    entity = os.environ.get("J4_WRITE_PATH") == "entity"  # the entity path (instance 7)

    def writes(since: float, kind: str) -> list[tuple[float, str, object]]:
        if not entity:
            return r.ha.since(since, kind)
        target = {
            "setpoint": "number.boiler_sim_flow_setpoint",
            "ch": "switch.boiler_sim_ch_enable",
        }[kind]
        out: list[tuple[float, str, object]] = []
        for at, domain, service, data in r.ha.calls:
            ids = data.get("entity_id") or []
            if at < since or target not in ([ids] if isinstance(ids, str) else ids):
                continue
            if domain == "number" and service == "set_value":
                out.append((at, kind, data.get("value")))
            elif domain == "switch" and service in ("turn_on", "turn_off"):
                out.append((at, kind, service == "turn_on"))
        return out

    await r.sim("set_outdoor", temperature=outdoor)
    await r.switch(True)
    t = time.time()
    samples: list[tuple[float, bool]] = []  # when, and whether a zone's device heated
    behind_since: float | None = None
    # Minutes into the run where heating stayed off VT's demand over 90 s; over 90 s past the
    # plugin's hold in force where it stayed on after VT's "off" (I12.23, I17.1, I26.2).
    behind: list[int] = []
    holds: set[float] = set()  # I26.2: each hold in force read — a learned one moves once a day
    lit: list[int] = []  # I26.1: minutes where the burner lit while VT's "off" was held
    before_look: dict[str, dict] | None = None
    raised: set[str] = set()
    latched: set[str] = set()
    states: set[str] = set()
    told: float | None = None  # when the long-burn sensor first told a room short
    told_as: str | None = None  # what it said: water too cool, or one room not warming (I16.1)
    # L40: each change of what it told — the minute, the cause and the rooms named with it.
    reports: list[tuple[int, str, tuple[str, ...]]] = []
    while time.time() - t < hours * 3600:
        st = await r.ha.states()
        now = time.time()
        calling = any(
            st.get(z, {}).get("attributes", {}).get("hvac_action") == "heating" for z in zones
        )
        samples.append((now, calling))
        cs = st.get(r.ent["control_state"], {})
        hold = hold_in_force((cs.get("attributes") or {}).get(VT_OFF_HOLD_ATTRIBUTE))
        holds.add(hold)
        ch = writes(t, "ch")
        if before_look is not None and lit_in_hold(before_look, st, bool(ch and ch[-1][2])):
            lit.append(round((now - t) / 60))
        before_look = st
        if ch and bool(ch[-1][2]) is not calling:
            behind_since = behind_since or now
            late = 90 + (hold if ch[-1][2] else 0.0)
            if now - behind_since > late and (
                not behind or behind[-1] != round((behind_since - t) / 60)
            ):
                behind.append(round((behind_since - t) / 60))
        else:
            behind_since = None
        raised |= {
            a for a in GUARD_ALARMS if st.get(r.ent.get(f"alarm_{a}", ""), {}).get("state") == "on"
        }
        latched |= set(cs.get("attributes", {}).get("latched_by") or [])
        states.add(cs.get("state"))
        report = long_burn_report(st.get(r.ent.get("long_burn", ""), {}))
        if report is not None:
            if told is None:
                told, told_as = now, report[0]
            if not reports or reports[-1][1:] != report:
                reports.append((round((now - t) / 60), *report))
        await r.ha.wait(10)
    sp = writes(t, "setpoint")
    values = [float(v) for _t, _k, v in sp]
    gaps = [b[0] - a[0] for a, b in pairwise(sp)]
    ch = writes(t, "ch")
    toggles = sum(1 for a, b in pairwise(ch) if bool(a[2]) != bool(b[2]))
    # A heating write matches VT's demand as sampled from 40 s before it plus the plugin's hold on
    # VT's "off" (I12.23, I17.1: 2 min; 70 s in all with the 30 s before I17.1) — its step and
    # the gateway's 30-s repeat — to 15 s after it: the runner samples every 10 s, so a change
    # the plugin followed within seconds may be sampled only after the write. VT's drops shorter
    # than the hold at its cycles' boundaries make no write. I26.2: the longest hold in force
    # read during the run; I26.1: an "off" written sooner, as the burner went out, matches too.
    r.note(f"the hold of VT's 'off' in force: {sorted(holds)} s")
    before = 40 + max(holds, default=VT_OFF_HOLD_S)
    mismatched = [
        round((at - t) / 60)
        for at, _k, v in ch
        if bool(v) not in {c for when, c in samples if at - before <= when <= at + 15}
        and any(at - before <= when <= at + 15 for when, _c in samples)
    ]
    rooms = {}
    for zone, target in ZONES:
        with contextlib.suppress(TypeError, ValueError):
            rooms[zone] = round(
                float(await r.s(f"sensor.boiler_sim_{zone}_temperature")) - target, 2
            )
    r.check(
        bool(values) and all(20.0 <= v <= 70.0 for v in values),
        f"setpoints {min(values, default=None)}–{max(values, default=None)} °C",
    )
    r.check(
        bool(gaps) and max(gaps) <= 45.0,
        f"kept alive: the longest gap {gaps and round(max(gaps))} s",
    )
    # Heating follows VT: every write as its demand, never behind it (below). How often that
    # switches is VT's: with the rooms short its zones stay open (J4 of 2026-11-18: 20 toggles
    # in 12 h, every one right) — a count, not a check.
    changes = sum(1 for a, b in pairwise(samples) if a[1] != b[1])
    r.note(f"heating toggles {toggles}, VT's demand changed {changes} times as sampled")
    r.check(
        not mismatched, f"every heating write as VT's demand: wrong at minutes {mismatched[:10]}"
    )
    r.check(
        not behind,
        f"never behind VT's demand over 90 s (past the hold on its off): at minutes {behind[:10]}",
    )
    r.check(
        not lit,
        f"no burner start while VT's 'off' was held — VT's helper and hot water off throughout, "
        f"the plugin's heating still on (I26.1): at minutes {lit[:10]}",
    )
    r.check(not raised, f"no guard alarm: {sorted(raised)}")
    r.check(not latched, f"nothing latched: {sorted(latched)}")
    r.check(states <= {"heating", "idle"}, f"states seen: {sorted(states)}")
    r.check(r.ha.since(t, "hot_water") == [], "hot water never touched")
    # The rooms: how warm the default curve keeps them is the installation's (F11, the comfort
    # correction off by default since K4); the plugin's part is to say so — a room left over
    # 1 K short is told by the long-burn sensor (J4 of 2026-11-18: it came at 3.0 h): the water
    # too cool where the shortness is spread, one room not warming where it is alone (I16.1).
    # Too warm is never right.
    short = [zone for zone, d in rooms.items() if d < -1.0]
    r.check(all(d < 1.5 for d in rooms.values()), f"no room too warm (K): {rooms}")
    r.check(
        not short or told is not None,
        f"rooms short {short} told as {told_as}: "
        f"{'after ' + str(round((told - t) / 3600, 1)) + ' h' if told else 'never'}",
    )
    r.note(f"what the long burn told (minute, cause, rooms): {reports[:12]}")
    wrong = cause_mismatches(reports)
    r.check(
        not wrong,
        "each cause as the rooms named with it (L40) — one room not warming, more the water too "
        f"cool: {wrong[:6] or 'all match'}",
    )
    t2 = time.time()
    await r.switch(False)
    await r.ha.wait(20)
    r.note(f"at the hand-back: {r.cmds(t2)}, state {await r.s('control_state')}")


async def W1(r: Run):
    """the OpenTherm wall thermostat's own program after a hand-back, at its 06:00 UTC switch
    from 17 to 21 °C in real time: shown on the control switch while the plugin holds the
    boiler; handed back, the thermostat does not call at night with its room at 19 °C, and
    calls within minutes once its program raises the room"""
    now = dt.datetime.now(dt.UTC)
    switch_at = now.replace(hour=6, minute=0, second=0, microsecond=0)
    if not 300 < (switch_at - now).total_seconds() < 2400:
        raise RuntimeError("W1 runs between 05:20 and 05:55 UTC")
    cs = "sensor.otgw_sim_boiler_control_setpoint"
    await r.sim("set_room_temperature", zone="zone_living", temperature=19.0)
    await r.switch(True)
    await r.ha.wait(120)
    r.check(
        await r.attr("control", "wall_thermostat_setpoint") == 17.0,
        f"the switch shows its night setting: {await r.attr('control', 'wall_thermostat_setpoint')}",
    )
    t = time.time()
    await r.switch(False)
    await r.ha.wait(90)
    r.note(f"handed back: {r.cmds(t)}")
    r.check(
        float(await r.s(cs)) <= 10.0,
        f"at night, its room at 19 °C, it does not call: the boiler gets {await r.s(cs)} °C",
    )
    await r.ha.wait(max(0.0, switch_at.timestamp() - 60 - time.time()))
    await r.sim("set_room_temperature", zone="zone_living", temperature=19.0)
    await r.ha.wait(max(0.0, switch_at.timestamp() + 20 - time.time()))
    r.check(
        await r.s("sensor.otgw_sim_thermostat_room_setpoint") == "21.0",
        f"its program at 06:00: {await r.s('sensor.otgw_sim_thermostat_room_setpoint')} °C",
    )
    called = await r.ha.until(lambda: _above(r, cs, 10.0), 300, 5)
    r.check(
        called is not None,
        f"it calls {called and round(called)} s after 06:00: {await r.s(cs)} °C to the boiler",
    )
    heats = await r.ha.until(lambda: _is_on(r, "binary_sensor.boiler_sim_ch_active"), 300, 5)
    r.check(heats is not None, f"the boiler heats on its call ({heats and round(heats)} s)")
    r.check(
        r.cmds(t + 60) == [],
        f"the plugin writes nothing after its hand-back: {r.cmds(t + 60)}",
    )


async def _above(r: Run, entity_id: str, value: float) -> bool:
    try:
        return float(await r.s(entity_id)) > value
    except TypeError, ValueError:
        return False


async def _is_on(r: Run, entity_id: str) -> bool:
    return await r.s(entity_id) == "on"


async def _vt_central_temps(r: Run, tmin: float, tmax: float) -> dict:
    """VT's central configuration given new temperature limits — in the unit Home Assistant
    shows: VT takes its limits as numbers in that unit."""
    ha = r.ha
    central = await ha.entry("versatile_thermostat", "Central configuration")
    _s, d = await ha.rest(
        "POST",
        "/api/config/config_entries/options/flow",
        {"handler": central["entry_id"], "show_advanced_options": True},
    )
    path = f"/api/config/config_entries/options/flow/{d['flow_id']}"
    _s, d = await ha.rest("POST", path, {"next_step_id": "main"})
    body = {}
    for field in d.get("data_schema") or []:
        value = (field.get("description") or {}).get("suggested_value", field.get("default"))
        if value is not None:
            body[field["name"]] = value
    body |= {"temp_min": tmin, "temp_max": tmax}
    _s, d = await ha.rest("POST", path, body)
    if d.get("type") == "menu":
        _s, d = await ha.rest("POST", path, {"next_step_id": "finalize"})
    await ha.wait(20)
    return d


# F29 (J4 on qas 9924a54, I17.2): after T1, E7's options save changed what the history is read
# from, so the plugin read the recorder in full, and the half hour recorded in °F came back as °C:
# the outdoor sensor was taken for far off the weather for about 36 minutes and control skipped
# it. T1 makes that read itself — the entry started again with its history's copy removed — and
# watches this long, control on, for any outdoor suspicion.
OUTDOOR_WATCH_S = 600


async def _back_in_celsius(r: Run) -> None:
    await r.ha.ws_cmd({"type": "config/core/update", "unit_system": "metric"})
    await r.ha.wait(10)
    await _vt_central_temps(r, 7.0, 35.0)
    await r.zones()


async def _own_temperatures(r: Run) -> dict[str, tuple[str, str | None]]:
    """The plugin's own temperature sensors by key, with their state and unit now (L66)."""
    return fahrenheit.temperatures(await r.ha.states(), r.ent)


async def _registry_options(r: Run) -> dict[str, dict]:
    """The plugin's own entities' registry options by entity ID — where Home Assistant keeps a
    user's own unit and the unit it pinned (L67)."""
    entries = await r.ha.ws_cmd({"type": "config/entity_registry/list"})
    return {
        entry["entity_id"]: entry.get("options") or {}
        for entry in entries or []
        if entry.get("platform") == "vtherm_smart_boiler" and entry.get("entity_id")
    }


async def _journal_once_running(r: Run, since: float) -> list[dict]:
    """The journal's entries from ``since``, once the entry runs again: while a save reloads it
    the plugin answers ``not_running``, and the read is tried again (``walk.PAGE_TRIES``)."""
    for attempt in range(PAGE_TRIES):
        try:
            found = await r.ha.ws_cmd({"type": "vtherm_smart_boiler/journal", "since": since})
        except RuntimeError as err:
            if "not_running" not in str(err) or attempt == PAGE_TRIES - 1:
                raise
            await r.ha.wait(PAGE_WAIT_S)
            continue
        return list((found or {}).get("entries") or [])
    return []  # PAGE_TRIES of 0


async def _cutoff_saved_in_fahrenheit(r: Run, entered_f: float, stored_c: float) -> None:
    """L66: the cut-off's threshold entered in °F through "Control mode", the entry's reload
    waited, and the save as the journal keeps it: in °C, the band shown unchanged kept."""
    entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
    t = time.time()
    d = await save_options(
        r.ha.rest,
        entry_id,
        {fahrenheit.THRESHOLD: entered_f},
        ("mode",),
        required=[fahrenheit.THRESHOLD],
        strict=False,
        note=r.note,
    )
    await r.ha.wait(15)  # the entry reloads
    r.check(not d.get("errors"), f"{entered_f:g} °F saved: {d.get('errors') or d.get('type')}")
    problems = fahrenheit.save_problems(await _journal_once_running(r, t - 5), stored_c)
    r.check(not problems, f"{entered_f:g} °F journaled as {stored_c:g} °C: {problems}")


async def T1(r: Run):
    """Home Assistant in US customary units: the boiler's signals and the weather in °F, VT's
    zones set in °F; the plugin's own temperature sensors in °F at their next write — or in the
    unit an earlier reload pinned, with their value in it (L67) —, "Control mode"'s cut-off texts
    in °F, a threshold entered in °F stored and journaled in °C with the band
    shown unchanged kept (L66); the boiler still gets what the plugin means in °C, no alarm
    from a reading taken in the wrong unit, and the hand-back arrives; back in °C, the recorder
    read in full (F29): no outdoor sensor suspicion, the sensor used"""
    targets_f = {zone: round(target * 9 / 5 + 32, 1) for zone, target in ZONES}
    metric = False
    # cutoff imports run, so its helper is imported here, not at the top.
    from cutoff import defaults_back

    try:
        # The cut-off as the saves in °F below expect it — on, at 20 °C with 1 K —, set in °C,
        # where "Control mode" shows what is stored; saved only where it differs.
        await defaults_back(r)
        before = await _own_temperatures(r)
        switched = time.time()
        await r.ha.ws_cmd({"type": "config/core/update", "unit_system": "us_customary"})
        await r.ha.wait(10)

        # L66, L67: read before T1's own saves reload the entry; each sensor in the unit Home
        # Assistant shows it in — °F, or the unit an earlier reload pinned (the module's
        # docstring) —, once written since the switch.
        expected = fahrenheit.expected_units(
            r.ent, await _registry_options(r), fahrenheit.FAHRENHEIT
        )

        async def all_as_expected() -> bool:
            found = await _own_temperatures(r)
            return bool(found) and all(
                unit == expected.get(key, fahrenheit.FAHRENHEIT)
                for key, (_state, unit) in found.items()
            )

        waited = await r.ha.until(all_as_expected, fahrenheit.WRITTEN_WITHIN_S, poll=10.0)
        keys = sorted(await _own_temperatures(r))
        held = fahrenheit.pinned(expected, keys, fahrenheit.FAHRENHEIT)
        same = fahrenheit.unchanged(before, expected, keys, fahrenheit.FAHRENHEIT)
        # A sensor whose unit does not change — pinned, or the user's own — shows that unit at
        # once and its old state until it writes; a write that changes nothing shows nowhere
        # (Home Assistant's state JSON keeps its old `last_reported`), so the whole write
        # interval is waited out before it is judged.
        rest = fahrenheit.WRITTEN_WITHIN_S - (time.time() - switched)
        if same and rest > 0:
            await r.ha.wait(rest)
        after = await _own_temperatures(r)
        by_unit = fahrenheit.judged_by_unit(before, after)
        r.note(
            f"the plugin's temperature sensors after {waited} s: {after}; pinned: {held}; "
            f"unit unchanged: {same}; judged by unit only: {by_unit}"
        )
        problems = fahrenheit.sensor_problems(before, after, expected)
        r.check(not problems, f"the plugin's temperature sensors in °F: {problems}")
        entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
        texts = await options_texts(r.ha.rest, entry_id, "mode")
        problems = fahrenheit.cutoff_text_problems(texts)
        r.check(not problems, f"'Control mode''s cut-off texts in °F: {problems}")
        await _cutoff_saved_in_fahrenheit(r, fahrenheit.ENTERED_F, fahrenheit.ENTERED_C)
        await _cutoff_saved_in_fahrenheit(r, fahrenheit.DEFAULT_F, fahrenheit.DEFAULT_C)
        d = await _vt_central_temps(r, 45.0, 95.0)
        r.note(f"VT limits 45–95 °F: {d.get('type')} {d.get('errors')}")
        flow = await r.st("sensor.boiler_sim_flow")
        r.check(
            flow["attributes"].get("unit_of_measurement") == "°F",
            f"the flow in {flow['attributes'].get('unit_of_measurement')}: {flow['state']}",
        )
        for zone, target in ZONES:
            await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
            await r.ha.call(
                "climate",
                "set_temperature",
                entity_id=f"climate.{zone}",
                temperature=targets_f[zone],
            )
        await r.switch(True)
        t = time.time()
        await r.ha.wait(1800)
        values = [float(v) for _k, v in r.cmds(t, "setpoint")]
        r.check(
            bool(values) and all(20.0 <= v <= 70.0 for v in values),
            f"°C at the boiler: {min(values, default=None)}–{max(values, default=None)}",
        )
        r.check(
            await r.s("control_state") in ("heating", "idle"), f"state {await r.s('control_state')}"
        )
        # F29 fixed (I17.2): no outdoor suspicion tolerated any more.
        on = await r.alarms_on()
        r.check(not on, f"alarms {on}")
        r.check(
            await r.attr("control_state", "boiler_heats") in (None, "heats"),
            f"heats: {await r.attr('control_state', 'boiler_heats')}",
        )
        t2 = time.time()
        await r.switch(False)
        await r.ha.wait(20)
        r.check(bool(r.cmds(t2)), f"the hand-back: {r.cmds(t2)}")
        await _back_in_celsius(r)
        metric = True
        await r.ha.call("j4_faults", "restart_with_stores", history_removed=True)
        await r.ha.wait(30)
        r.ent.update(await r.ha.entities())
        await r.switch(True)
        seen: set[str] = set()
        watched = time.time()
        while time.time() - watched < OUTDOOR_WATCH_S:
            await r.ha.wait(10)
            for key in ("alarm_outdoor_sensor_suspect", "outdoor_sensor_problem"):
                if await r.s(key) == "on":
                    seen.add(key)
        r.check(not seen, f"back in °C, read in full: no outdoor sensor suspicion: {sorted(seen)}")
        source = await r.attr("curve_outdoor", "source")
        r.check(source == "sensor", f"the curve uses the outdoor sensor: {source}")
        r.note(f"the outdoor check: {(await r.st('outdoor_sensor_problem'))['attributes']}")
    finally:
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        if not metric:
            await _back_in_celsius(r)
        # The cut-off back at its defaults, in °C, whatever failed after its saves in °F.
        await defaults_back(r)


async def _circuit_options(r: Run, changes: dict, item: str) -> None:
    """Instance 1's circuits changed through one menu item, and the entry's reload waited."""
    entry = await r.ha.entry("vtherm_smart_boiler")
    await save_options(
        r.ha.rest, entry["entry_id"], changes, (item,), required=list(changes), note=r.note
    )
    await asyncio.sleep(15)  # the entry reloads


async def E7(r: Run):
    """a circuit run by other automation (I8.8a), added for the scenario, asks through its entity:
    with no zone calling, heating goes on for it alone and the water rises at the ramp's rate to
    its need exactly — nothing added (2026-10-14); its entity off, heating goes off again"""
    asks = CIRCUIT_ASKS_ENTITY
    if (await r.st(asks))["state"] is None:
        r.check(False, f"{asks} missing: deploy devenv/config/configuration.yaml first")
        return
    await r.ha.call("input_boolean", "turn_off", entity_id=asks)
    await _circuit_options(r, CIRCUIT_ASKS, "add_circuit")
    try:
        for zone, _target in ZONES:  # every room above its target: no zone calls
            await r.ha.call(
                "climate", "set_temperature", entity_id=f"climate.{zone}", temperature=15.0
            )
        await r.switch(True)
        # VT's valves close, then the hold on its "off" in force (I26.2)
        await r.ha.wait(120 + await r.vt_off_hold())
        st = await r.st("control_state")
        r.check(
            st["state"] == "idle",
            f"no zone calls, the circuit not asking: {st['state']} {st['attributes'].get('reasons')}",
        )
        t = time.time()
        await r.ha.call("input_boolean", "turn_on", entity_id=asks)
        await r.ha.wait(60)
        st = await r.st("control_state")
        reasons = st["attributes"].get("reasons") or []
        r.check(
            st["state"] == "heating" and "circuit_asks" in reasons,
            f"heating for the circuit alone: {st['state']} {reasons}",
        )
        r.check(
            ("ch", True) in r.cmds(t, "ch") or await _ch_is(r, True),
            f"heating enabled: {r.cmds(t)}",
        )
        # Control was idle before the ask: the water rises from there at the ramp's rate (S-23:
        # only a session's first setpoint is the target itself) — its end awaited (L11).
        deadline = time.time() + RAMP_WAIT
        while "ramp" in (st["attributes"].get("reasons") or []) and time.time() < deadline:
            await r.ha.wait(30)
            st = await r.st("control_state")
        reasons = st["attributes"].get("reasons") or []
        need = CIRCUIT_ASKS_NEED
        setpoints = [v for _k, v in r.cmds(t, "setpoint")]
        r.check(
            "ramp" not in reasons and bool(setpoints) and abs(setpoints[-1] - need) < 0.05,
            f"the water at its need, {need:.0f} °C, once the ramp ends: "
            f"{setpoints[:2]} … {setpoints[-2:]} {reasons}",
        )
        t = time.time()
        await r.ha.call("input_boolean", "turn_off", entity_id=asks)
        await r.ha.wait(60)
        st = await r.st("control_state")
        r.check(st["state"] == "idle", f"idle once it no longer asks: {st['state']}")
        r.check(
            ("ch", False) in r.cmds(t, "ch") or await _ch_is(r, False),
            f"heating off: {r.cmds(t)}",
        )
    finally:
        await r.ha.call("input_boolean", "turn_off", entity_id=asks)
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        await _circuit_options(r, REMOVE_CIRCUIT, "circuit_2")  # raises where it is not saved


# E7: from the idle setpoint to the circuit's need at the ramp's 1 K/min, with room to spare.
RAMP_WAIT = 25 * 60


async def V1(r: Run):
    """I9: every VT zone showed the plugin's water data (attribute smart_boiler) — gone with
    I12.9: the plugin publishes nothing on VT's thermostats; its "gives no heat" sensor is
    checked in D8"""
    raise NotRun(_NO_WATER_INTERFACE)


# --- I11: control switched in the settings and by automations (plan-i11-control-switch.md) -----------


async def _control_is(r: Run, state: str) -> bool:
    return await r.s("control") == state


async def I1(r: Run):
    """I11.1: "Control on" ticked together with another change in the same save (the hot-water
    priority, "Hot water"'s since I15.4 — the technology, "condensing" before, would block
    control for a lowest water not entered for it since 2026-11-30): the entry reloads and the
    reload's new run takes the boiler — the old one, its options being replaced, never takes
    it, so nothing is handed back at its stop"""
    entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
    seen = await save_options(r.ha.rest, entry_id, {}, ("hot_water",))
    priority = seen["seen"].get("hot_water", {}).get("dhw_priority")
    if not isinstance(priority, bool):
        raise NotRun('"Hot water" shows no hot-water priority on this instance')
    await r.ha.wait(30)
    t = time.time()
    try:
        await save_options(
            r.ha.rest,
            entry_id,
            {CONTROL_ON: True, "dhw_priority": not priority},
            ("hot_water", "mode"),
            required=[CONTROL_ON, "dhw_priority"],
        )
        await r.ha.wait(60)
        r.ent.update(await r.ha.entities())
        kinds = await r.journal(t)
        r.check(
            in_order(kinds, ["stopped", "started", "took_over"]) and "handed_back" not in kinds,
            f"reloaded, the new run took the boiler, the old one never did: {kinds}",
        )
        r.check(
            await r.s("control") == "on" and await r.override(),
            f"control on after the reload: {await r.s('control')}",
        )
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await save_options(r.ha.rest, entry_id, {"dhw_priority": priority}, ("hot_water",))
        await r.ha.wait(30)


# The test configuration's switch for the automation that calls the action (configuration.yaml).
SET_CONTROL_SWITCH = "input_boolean.j4_set_control"


async def I2(r: Run):
    """I11.2: an automation switches control with vtherm_smart_boiler.set_control — on, then off
    with the safe hand-back; the same action called with the runner's token, a person's, is
    refused (control_in_settings)"""
    if await r.ha.state(SET_CONTROL_SWITCH) is None:
        raise NotRun(
            f"no {SET_CONTROL_SWITCH}: deploy the instance with this commit's configuration"
        )
    refused = await r.ha.call("vtherm_smart_boiler", "set_control", enabled=True)
    await r.ha.wait(5)
    r.check(
        "control_in_settings" in str((refused or {}).get("error"))
        and await r.s("control") == "off",
        f"a person's call refused: {refused}",
    )
    try:
        await r.ha.call("input_boolean", "turn_on", entity_id=SET_CONTROL_SWITCH)
        on = await r.ha.until(lambda: _control_is(r, "on"), 60, 2)
        r.check(on is not None, f"the automation switched control on ({on and round(on)} s)")
        await r.ha.wait(60)
        r.check(await r.override(), "control holds the boiler")
        t = time.time()
        await r.ha.call("input_boolean", "turn_off", entity_id=SET_CONTROL_SWITCH)
        off = await r.ha.until(lambda: _control_is(r, "off"), 60, 2)
        await r.ha.wait(20)
        r.check(
            off is not None and r.cmds(t)[-3:] == SAFE,
            f"the automation switched control off, the safe hand-back: {r.cmds(t)[-3:]}",
        )
    finally:
        await r.ha.call("input_boolean", "turn_off", entity_id=SET_CONTROL_SWITCH)


# --- the Boiler page's commands ---------------------------------------------------------------


# L46 (J4 on qas 69ece67): P2's windows of the Burner tab (I18). Today shorter than this — just
# past midnight — is waited out: the page asks nothing for an empty window. A refused window: one
# that ends before it starts, and one in the future (``history_window``).
TODAY_AT_LEAST_S = 60.0
REFUSED_WINDOWS = {"window_reversed": (-3600.0, -7200.0), "window_outside": (3600.0, 7200.0)}


async def _burn_windows(r: Run, ask) -> None:
    """L46: the burns asked for the Burner tab's windows in Home Assistant's time zone, each as
    the page needs it; today, yesterday and the days before adding up to the 7 days, as by hand
    on qas 69ece67; a reversed and a future window refused with their codes."""

    def told(what: str, problems: list[str]) -> None:
        r.check(not problems, f"{what}: {problems or 'as the page needs it'}")

    zone = (await r.ha.ws_cmd({"type": "get_config"}) or {}).get("time_zone") or "UTC"
    now = time.time()
    windows = burn_windows(now, zone)
    if now - windows["today"][0] < TODAY_AT_LEAST_S:
        await r.ha.wait(TODAY_AT_LEAST_S)
        now = time.time()
        windows = burn_windows(now, zone)
    asked = time.time()
    answers = {}
    for name in WINDOWS:
        start, end = windows[name]
        answers[name] = await ask("burns", start=start, end=end)
        told(f"the burns of {name} ({zone})", window_problems(answers[name], windows[name]))
    slack = time.time() - asked + 1.0
    told(
        "today, yesterday and the days before as the 7 days",
        sum_problems(
            [answers[k] for k in ("today", "yesterday", "earlier")], answers["days_7"], slack
        ),
    )
    r.note(
        "heating starts and burning time: "
        + ", ".join(
            f"{name} {(answers[name].get('heating') or {}).get('starts')}, "
            f"{(answers[name].get('heating') or {}).get('burn_s')} s"
            for name in WINDOWS
        )
    )
    for code, (start, end) in REFUSED_WINDOWS.items():
        try:
            await ask("burns", start=now + start, end=now + end)
            refused = None
        except RuntimeError as err:
            refused = str(err)
        told(f"a window refused ({code})", refusal_problems(refused, code))


async def P2(r: Run):
    """what the Boiler page reads on a real Home Assistant: the installation, the curve and a
    draft of it that saves nothing, the days, the burns — the last 24 h, and the Burner tab's
    windows in Home Assistant's time zone, today, yesterday and the days before adding up to
    the 7 days, a reversed and a future window refused (I18, L46) —, the hot-water charges, the
    hot-water request (I22, read, never pressed), the condensing return of the boiler's heat source
    (I22.9) and the diagnosis's method, its cause of "provisional", the days read back and each
    reason's spans (I22.10, I22.12, I22.14) (J4 of 2026-11-18: the pack read only the journal;
    the checks are in page_checks.py)"""

    async def ask(command: str, **fields) -> dict:
        return await r.ha.ws_cmd({"type": f"vtherm_smart_boiler/{command}", **fields})

    def told(what: str, problems: list[str]) -> None:
        r.check(not problems, f"{what}: {problems or 'as the page needs it'}")

    before = await ask("installation")
    told("the installation", installation_problems(before, [f"climate.{z}" for z, _t in ZONES]))
    saved = await ask("curve")
    told("the curve", curve_problems(saved))
    settings = before.get("curve") or {}
    if "slope" in settings:
        draft = await ask("curve", slope=settings["slope"] + 0.1)
        told("a draft of the curve", draft_problems(saved, draft))
        after = await ask("installation")
        r.check(after.get("curve") == settings, "the draft saved nothing")
    told("the days", days_problems(await ask("days")))
    told("the burns of the last 24 h", burns_problems(await ask("burns")))
    await _burn_windows(r, ask)
    told("the hot-water charges", hot_water_problems(await ask("hot_water")))  # I14.20
    told("the hot-water request", request_problems(await ask("hot_water_request")))  # I22
    # I22.10, I22.12, I22.14: the boiler diagnosis's attributes the page reads.
    verdict = r.ent.get("verdict")
    shown = None if verdict is None else await r.ha.state(verdict)
    told(
        "the diagnosis",
        ["no diagnosis sensor"] if shown is None else diagnosis_problems(shown["attributes"]),
    )


SCENARIOS.update(
    {f.__name__: f for f in (M1, K1, K2, K3, K4, K5, C7, E5, E6, L1, W1, T1, V1, E7, I1, I2, P2)}
)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
