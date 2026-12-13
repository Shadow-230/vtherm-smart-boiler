"""J4 restarts on test instance 1: B3 a clean Home Assistant restart, B6 docker kill (decision 15)."""

from __future__ import annotations

import asyncio
import datetime as dt
import shlex
import sys
import time
import traceback

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import history_copy
from lib import CONTAINER, DIR, HA, ssh
from run import CODE, Run, append_result, base_problem, history, in_order, start_log


async def wait_running(limit: float = 300) -> float | None:
    start = time.time()
    while time.time() - start < limit:
        try:
            async with HA() as ha:
                _s, c = await ha.rest("GET", "/api/config")
                if isinstance(c, dict) and c.get("state") == "RUNNING":
                    return time.time() - start
        except Exception:
            pass
        await asyncio.sleep(5)
    return None


def named_verdict(checks: dict[str, bool]) -> tuple[bool, list[str]]:
    """L55 (J4, code ak): a scenario's verdict from its named checks, with the names of those that
    failed — a FAIL says which check, not only the notes."""
    failed = [name for name, passed in checks.items() if not passed]
    return not failed, failed


def handed_back_at_the_stop(captured: list, kinds: list[str]) -> bool:
    """B3's hand-back at the stop: a setpoint 0 seen before the connection closed, or the
    journal's own ``handed_back`` — confirmed — before ``stopped``. L56 (J4, code ak): the look for
    a "hand" line in ``docker logs`` found none in any run, as Home Assistant logs warnings and
    above by default and a confirmed hand-back logs none; an unconfirmed one is journaled as
    ``hand_back_unconfirmed`` (#486), which is no pass."""
    if ("setpoint", 0) in captured:
        return True
    return "handed_back" in kinds and (
        "stopped" not in kinds or kinds.index("handed_back") < kinds.index("stopped")
    )


async def B3(notes):
    async with HA() as ha:
        r = Run(ha, await ha.entities())
        await r.reset()
        await r.switch(True)
        await ha.wait(60)
        held = await r.override()
        no_heat_before = await r.s("no_heat")
        entry_id = (await ha.entry("vtherm_smart_boiler"))["entry_id"]
        before = await history_copy.page_record(ha.ws_cmd)  # I14.23
        t = time.time()
        await ha.call("homeassistant", "restart")
        await asyncio.sleep(20)
        captured = r.cmds(t)
    since = dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%dT%H:%M:%S")
    up = await wait_running()
    log = ssh(
        f"docker logs --since {since} {CONTAINER} 2>&1 | grep -i -E 'vtherm_smart_boiler' | grep -i -E 'hand|stop|shut' | head -8"
    )
    async with HA() as ha:
        r = Run(ha, await ha.entities())
        await ha.wait(60)
        kinds = await r.journal(t)
        # F18 (#182): the stop's own hand-back before "stopped", the boiler taken again after
        # "started".
        journaled = in_order(kinds, ["handed_back", "stopped", "started", "took_over"])
        # I12.16: "Gives no heat" keeps its last value while Home Assistant starts; off before,
        # it never turns on in the start (unavailable while it has no value is allowed).
        no_heat = [state for when, state in await history(r, r.ent["no_heat"], t) if when > t]
        steady = no_heat_before != "off" or "on" not in no_heat
        # I14.23: the start read the history from the copy the stop wrote; the page's days and
        # burns as before.
        await history_copy.check_kept(r, entry_id, before, t, log=lambda: start_log(t))
        passed, failed = named_verdict(
            {
                "the hand-back at the stop (a setpoint 0 sent, or journaled handed_back)": (
                    handed_back_at_the_stop(captured, kinds)
                ),
                "control on after the start": await r.s("control") == "on",
                "the boiler taken again": await r.override(),
                "the journal in order (F18)": journaled,
                "gives no heat steady across the restart (I12.16)": steady,
                "the run's own checks (the history kept, I14.23)": r.ok,
            }
        )
        notes += [
            f"checks failed (L55): {'; '.join(failed) or 'none'}",
            f"override held before: {held}",
            f"captured before the connection closed: {captured}",
            f"log, warnings and above only (L56): {log.strip()[:600] or 'none'}",
            f"up again in {up and round(up)} s; control {await r.s('control')}, state {await r.s('control_state')}, override {await r.override()}",
            f"journal (F18): {kinds}",
            f"gives no heat (I12.16): {no_heat_before} before, then {no_heat}",
            *(note.strip() for note in r.notes),
        ]
        await r.reset()
    return passed


async def B6(notes):
    if not DIR:
        notes.append("NOT RUN — TEST_HA_DIR for this instance is not in devenv/local.env")
        return None
    async with HA() as ha:
        r = Run(ha, await ha.entities())
        await r.reset()
        await r.switch(True)
        await ha.wait(60)
        held = await r.override()
        entry_id = (await ha.entry("vtherm_smart_boiler"))["entry_id"]
        before = await history_copy.page_record(ha.ws_cmd)  # I14.23
    t = time.time()
    since = dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%dT%H:%M:%S")
    out = ssh(
        f"docker kill {CONTAINER}; sleep 5; cd {shlex.quote(DIR)} "
        "&& docker compose start homeassistant 2>&1 | tail -1"
    )
    up = await wait_running()
    async with HA() as ha:
        r = Run(ha, await ha.entities())
        await ha.wait(45)
        p = (await r.st("sensor.boiler_sim_persistent_writes"))["attributes"]
        log = ssh(
            f"docker logs --since {since} {CONTAINER} 2>&1 | grep -i 'vtherm_smart_boiler' | grep -i -E 'hand|owed|controll|crash|clean' | head -8"
        )
        sw, state, ovr = await r.s("control"), await r.s("control_state"), await r.override()
        # F18 (#182): killed, no stop is journaled, nor its hand-back; the start takes the
        # boiler again.
        kinds = await r.journal(t)
        journaled = in_order(kinds, ["started", "took_over"]) and "handed_back" not in kinds
        notes += [
            f"override held before the kill: {held}; kill/start: {out.strip()}",
            f"up again in {up and round(up)} s",
            f"after start: switch {sw}, state {state}, override {ovr}, simulator's gateway commands since its start {p.get('gateway_commands')}, CH writes {p.get('ch_writes')}",
            f"log: {log.strip()[:800]}",
        ]
        # docs/en/specification/scope.md §7: after a restart without a clean stop a hand-back is pending until
        # control resumes, and the control switch comes back as the user left it — on.
        notes.append(f"journal (F18): {kinds}")
        # I14.23: killed, no copy is written at the stop: the start reads the last one — the
        # hourly copy, or the one the last stop or unload wrote — then the recorder since.
        await history_copy.check_kept(r, entry_id, before, t, log=lambda: start_log(t))
        notes.extend(note.strip() for note in r.notes)
        ok = held and sw == "on" and ovr and state in ("heating", "idle") and journaled and r.ok
        await r.reset()
    return ok


async def main(ids):
    for sid in ids:
        notes: list[str] = []
        start = dt.datetime.now(dt.UTC)
        doc = {
            "B3": "a clean Home Assistant restart: hand-back at the stop, control back as left; "
            "the history read from its copy, the page's days and burns as before (I14.23)",
            "B6": "Home Assistant killed (docker kill, decision 15): the switch back as left, "
            "control resumed; the history read from its last copy, the page's days and burns as "
            "before (I14.23)",
        }[sid]
        print(f"--- {sid} {start:%H:%M:%S} {doc}", flush=True)
        # The instance's base first, as every runner scenario (J4 of 2026-10-14).
        async with HA() as ha:
            r = Run(ha, await ha.entities())
            problem = await base_problem(r, sid)
        notes += [n.strip() for n in r.notes]
        if problem is not None:
            ok = None
            notes.append(f"NOT RUN — {problem}")
        else:
            try:
                ok = await {"B3": B3, "B6": B6}[sid](notes)
            except Exception:
                ok = False
                notes.append("exception: " + traceback.format_exc().strip().splitlines()[-1])
                traceback.print_exc()
        verdict = "NOT RUN" if ok is None else "PASS" if ok else "FAIL"
        text = (
            f"\n### {sid} — {verdict} ({start:%H:%M}–{dt.datetime.now(dt.UTC):%H:%M} UTC, "
            f"code {CODE})\n{doc}\n" + "\n".join(f"- {n}" for n in notes) + "\n"
        )
        await asyncio.to_thread(append_result, text)
        print(text, flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
