"""J4's negative scenario for the device files (I19.12, ``plan-i19-wrong-input.md``), on the gateway
instance: X1 puts a broken copy of the gateway's device file in place while control holds the
boiler, restarts Home Assistant and checks that the plugin refuses the file and gives the boiler
back; then it puts the good file back, restarts again and checks that control works again.

Why a restart: the plugin reads its device files once per run and keeps that read, a failed one
too, until Home Assistant restarts (I19.8) — a reload of the entry reads nothing again. X1
restarts cleanly, through Home Assistant's own restart action, as B3 and Z3 do and as a user does
after an update (``tank.restart_clean``).

What it changes on the test machine, over SSH as the deploy does (``lib.ssh``), only in the
instance's directory (TEST_HA_DIR[_N] in devenv/local.env) and only where the deploy's marker
file is: it copies ``custom_components/vtherm_smart_boiler/device_templates/otgw.yaml`` to
``custom_components/vtherm_smart_boiler/.j4-otgw.yaml.good`` — outside the device files' folder,
so the plugin never reads it — and writes the file again with one more line, ``max_c: 90`` under
the setpoint's ``min_c: 8``: a water limit the format does not have, which the check refuses. At
the end, also when the scenario stops half-way, the good copy goes back, and Home Assistant
restarts on it where it ran on the broken one. A good copy an earlier run left goes back first; a
deploy removes it with the plugin's folder.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/device_files.py X1
"""

from __future__ import annotations

import asyncio
import shlex
import sys
import time
from typing import NamedTuple

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import lib
from options import CUTOFF_FIELDS
from run import CONTROL_ON, SCENARIOS, NotRun, Run, in_order, main
from tank import restart_clean
from walk import FLOW, save_options, shown

CONTROL_MODE = "control_mode"
FULL, MONITOR = "full", "monitor"
WAITS = "waits"  # "Control mode"'s note that control waits for the device file
PLUGIN_DIR = "custom_components/vtherm_smart_boiler"
FILE = "otgw.yaml"
DEVICE_FILE = f"{PLUGIN_DIR}/device_templates/{FILE}"
GOOD_COPY = f"{PLUGIN_DIR}/.j4-{FILE}.good"
BROKEN_COPY = f"{PLUGIN_DIR}/.j4-{FILE}.broken"
MARKER = ".vtherm-smart-boiler-test-ha"  # scripts/deploy_test.sh's: the test LXC's directory
KEPT_LINE = "min_c: 8"  # the setpoint's lowest lapsing value, in the shipped file once
ADDED_LINE = "max_c: 90"  # a water limit the format does not have
ADDED_FIELD = ADDED_LINE.split(":", 1)[0]
BROKEN, GOOD = "broken", "good"  # what the commands print once done
ISSUE = "device_template_invalid_otgw"  # the plugin's repair issue for the file
ISSUE_PREFIX = "device_template_invalid_"
BLOCKER = "device_file_not_checked"
ISSUE_WITHIN_S = 120.0  # the repair issue after the start
SETTLE_S = 90.0  # a take-over would show by then: the setpoint repeated every 30 s
HELD_S = 60.0


def _in_instance(directory: str, body: str) -> str:
    """``body`` in the instance's directory, only where the deploy's marker file is."""
    return (
        f"set -eu; cd {shlex.quote(directory)}; "
        f"if [ ! -f {MARKER} ]; then echo 'no {MARKER} here: not the test LXC, nothing changed';"
        " exit 3; fi; " + body
    )


def break_command(directory: str) -> str:
    """The gateway's file aside as its good copy, and the copy with ``ADDED_LINE`` in its place;
    prints ``BROKEN``. A good copy an earlier run left goes back first, so it is never
    overwritten with a broken file. A file without ``KEPT_LINE`` once is left as it was."""
    return _in_instance(
        directory,
        f"if [ -f {GOOD_COPY} ]; then mv -f {GOOD_COPY} {DEVICE_FILE}; fi; "
        f"cp -p {DEVICE_FILE} {GOOD_COPY}; "
        f"awk '{{print}} /^ *{KEPT_LINE}$/ {{sub(/{KEPT_LINE}$/, \"{ADDED_LINE}\"); print}}' "
        f"{GOOD_COPY} > {BROKEN_COPY}; "
        f"if [ \"$(grep -c '^ *{ADDED_LINE}$' {BROKEN_COPY})\" != 1 ]; then "
        f"rm -f {BROKEN_COPY} {GOOD_COPY}; "
        f"echo 'no single \"{KEPT_LINE}\" in {FILE}: nothing changed'; exit 4; fi; "
        f"mv -f {BROKEN_COPY} {DEVICE_FILE}; echo {BROKEN}",
    )


def restore_command(directory: str) -> str:
    """The good copy back where there is one; prints ``GOOD`` once the file holds no
    ``ADDED_LINE``. Run again, it changes nothing."""
    return _in_instance(
        directory,
        f"if [ -f {GOOD_COPY} ]; then mv -f {GOOD_COPY} {DEVICE_FILE}; fi; "
        f"rm -f {BROKEN_COPY}; "
        f"if grep -q '^ *{ADDED_LINE}$' {DEVICE_FILE}; then "
        "echo 'still broken, and no good copy'; exit 5; fi; "
        f"echo {GOOD}",
    )


async def on_host(command: str) -> str:
    """A command on the test machine, as the deploy reaches it; what it printed."""
    return str(await asyncio.to_thread(lib.ssh, command)).strip()


async def _issue(r: Run) -> dict | None:
    return next((i for i in await r.ha.issues() if i["issue_id"] == ISSUE), None)


async def _file_issues(r: Run) -> list[str]:
    return [i["issue_id"] for i in await r.ha.issues() if i["issue_id"].startswith(ISSUE_PREFIX)]


async def _blockers(r: Run) -> list[str]:
    return list(await r.attr("control", "blockers") or [])


def _after_last_start(kinds: list[str]) -> list[str]:
    if "started" not in kinds:
        return kinds
    return kinds[len(kinds) - kinds[::-1].index("started") :]


async def _broken_read(r: Run, t: float, back: float) -> None:
    """After the restart on the broken file: the issue, monitoring only, the boiler given back
    at the stop and not taken again; "Control mode" keeps full control, waiting for the file,
    and a save keeps it while nothing is taken."""

    async def told() -> bool:
        return await _issue(r) is not None

    await r.ha.until(told, ISSUE_WITHIN_S, 5)
    await r.ha.wait(SETTLE_S)
    issue = await _issue(r)
    named = (issue or {}).get("translation_placeholders") or {}
    r.check(
        issue is not None
        and named.get("file") == FILE
        and ADDED_FIELD in str(named.get("problem")),
        f"the repair issue names the file and its problem: {named or None}",
    )
    blockers = await _blockers(r)
    r.check(BLOCKER in blockers, f"the connection monitors only: blockers {blockers}")
    r.check(await r.s("connection") == "on", f"the monitor runs: {await r.s('connection')}")
    kinds = await r.journal(t)
    r.check(
        in_order(kinds, ["handed_back", "stopped", "started"])
        and "took_over" not in _after_last_start(kinds),
        f"the boiler handed back at the stop and not taken again: journal {kinds}",
    )
    r.check(not await r.override(), "the simulator's gateway shows no override")
    written = r.cmds(back)
    r.check(not written, f"nothing written to the gateway since the start: {written}")
    r.note(f"control {await r.s('control')}, control state {await r.s('control_state')}")
    # "Control mode" as a user finds it, then saved with "Control on" and full control: the
    # stored mode waits for the file — shown beside monitoring only, with the note that control
    # waits for the device file —, so the save keeps it; the blocker keeps control off.
    form = await mode_shown(r)
    entry = await r.ha.entry("vtherm_smart_boiler")
    d = await save_options(
        r.ha.rest,
        entry["entry_id"],
        {CONTROL_ON: True, CONTROL_MODE: FULL},
        ("mode",),
        required=[CONTROL_ON, CONTROL_MODE],
        strict=False,
    )
    errors = d.get("errors") or {}
    r.check(
        form is not None
        and form.modes == [FULL, MONITOR]
        and form.shows == FULL
        and bool(form.note)
        and not errors,
        f'"Control mode" keeps full control, waiting for the file: {_seen(form)}; saved with'
        f' "Control on": {errors or "yes"}',
    )
    # W33 (L62): the stored full control waits, so the cut-off's fields are shown, and the save
    # keeps their values.
    again = await mode_shown(r)
    r.check(
        form is not None
        and set(form.cutoff) == set(CUTOFF_FIELDS)
        and again is not None
        and again.cutoff == form.cutoff,
        f"the cut-off's fields shown while the file blocks, kept by the save: "
        f"{form and form.cutoff} → {again and again.cutoff}",
    )
    t_on = time.time()
    await r.ha.wait(HELD_S)
    r.check(
        not await r.override() and not r.cmds(t_on),
        f"nothing taken after the save: {r.cmds(t_on)}",
    )


async def _good_read(r: Run) -> None:
    """After the restart on the good file: the issue gone, control back as it was left — on,
    with the full control the broken run's save kept —, and switched off and on again, taken."""

    async def gone() -> bool:
        return not await _file_issues(r)

    async def held() -> bool:
        return await r.override()

    await r.ha.until(gone, ISSUE_WITHIN_S, 5)
    found = await _file_issues(r)
    r.check(not found, f"the issue gone: {found or 'yes'}")
    blockers = await _blockers(r)
    r.check(BLOCKER not in blockers, f"no device-file blocker: {blockers}")
    await r.ha.until(held, ISSUE_WITHIN_S, 5)
    r.check(await r.override(), "control back as it was left: the boiler held")
    form = await mode_shown(r)
    r.check(
        form is not None and FULL in form.modes and form.shows == FULL and not form.note,
        f'"Control mode" offers and shows full control, without the note: {_seen(form)}',
    )
    await r.switch(False)
    await r.ha.wait(10)
    d = await r.switch(True, refusal_ok=True)
    r.check(not d.get("errors"), f'"Control on" taken: {d.get("errors") or "yes"}')
    await r.ha.wait(HELD_S)
    r.check(await r.override(), "control holds the boiler again")


class ModeForm(NamedTuple):
    """What "Control mode" shows a user: the modes it offers, the one it shows, the note that
    control waits for the device file (empty where it has none), and the outdoor cut-off's
    fields with their values (W33; none where they are hidden)."""

    modes: list[str]
    shows: str | None
    note: str
    cutoff: dict[str, object]


async def mode_shown(r: Run) -> ModeForm | None:
    """What "Control mode" shows as a user opens it: the options opened, the item's form read,
    the flow closed — nothing saved. ``None`` where it shows no such form."""
    entry = await r.ha.entry("vtherm_smart_boiler")
    _status, d = await r.ha.rest(
        "POST", FLOW, {"handler": entry["entry_id"], "show_advanced_options": True}
    )
    path = f"{FLOW}/{d['flow_id']}"
    try:
        if d.get("type") == "menu" and "mode" in (d.get("menu_options") or []):
            _status, d = await r.ha.rest("POST", path, {"next_step_id": "mode"})
        if d.get("type") != "form" or d.get("step_id") != "mode":
            return None
        field = next((f for f in d.get("data_schema") or [] if f.get("name") == CONTROL_MODE), {})
        options = ((field.get("selector") or {}).get("select") or {}).get("options")
        if not isinstance(options, list):
            return None
        modes = [str(o.get("value")) if isinstance(o, dict) else str(o) for o in options]
        values = shown(d)
        shows = values.get(CONTROL_MODE)
        note = str((d.get("description_placeholders") or {}).get(WAITS) or "").strip()
        cutoff = {key: values[key] for key in CUTOFF_FIELDS if key in values}
        return ModeForm(modes, None if shows is None else str(shows), note, cutoff)
    finally:
        await r.ha.rest("DELETE", path, None)


def _seen(form: ModeForm | None) -> str:
    if form is None:
        return "no such form"
    return f"offers {form.modes}, shows {form.shows}, the note {'shown' if form.note else 'none'}"


async def X1(r: Run):
    """a broken device file: the gateway's file given a water limit its format does not have
    while control holds the boiler, and Home Assistant restarted cleanly — the device files are
    read once per run (I19.8). The repair issue names the file; the connection monitors only
    (the blocker device_file_not_checked); the boiler handed back at the stop and not taken
    again; "Control mode" keeps full control, waiting for the file — shown beside monitoring
    only, with its note —, and a save keeps it while nothing is taken; the outdoor cut-off's
    fields shown meanwhile, their values kept by that save (W33, L62). The good file back and
    Home Assistant restarted again: the issue gone, control back as left, and switched off and
    on again it takes the boiler. The good file always back at the end, and a restart on it
    where the broken one was read"""
    if not lib.DIR:
        raise NotRun("TEST_HA_DIR for this instance is not in devenv/local.env: no file to replace")
    read_broken = False
    try:
        await r.switch(True)
        await r.ha.wait(HELD_S)
        r.check(await r.override(), "control holds the boiler before")
        out = await on_host(break_command(lib.DIR))
        if not r.check(out == BROKEN, f"the gateway's file broken, {ADDED_LINE!r} added: {out}"):
            return
        t = time.time()
        read_broken = True
        await restart_clean(r)
        await _broken_read(r, t, time.time())
        out = await on_host(restore_command(lib.DIR))
        if not r.check(out == GOOD, f"the good file back: {out}"):
            return
        await restart_clean(r)
        read_broken = False
        await _good_read(r)
    finally:
        out = await on_host(restore_command(lib.DIR))
        r.check(out == GOOD, f"the good file in place at the end: {out}")
        if read_broken:
            await restart_clean(r)
            r.note("Home Assistant restarted on the good file")


def _register() -> None:
    new = {f.__name__: f for f in (X1,)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
