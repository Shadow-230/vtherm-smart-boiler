"""J4's upgrade scenarios, on the gateway instance (J4 on qas 478f7da: no scenario started from an
earlier version's storage). The plugin's entry is started as beta.1 or beta.2 stored it
(``upgrade_stores.py``) through the test-only ``j4_faults.restart_with_stores`` — its options and
options minor version, its stores, the entities it left — so Home Assistant runs the plugin's
migrations as at an upgrade; the instance's own entry is put back after
(``j4_faults.restore_entry``).

- Y1, from beta.1 (minor 25): the migrations to the current minor, the curve against the old one,
  the flue-gas warning's default moved, the hand-back a crashed run owed made — the cap it left in
  force no longer released (W18: no ``MM=`` at all), a one-time warning in Repairs instead —, the
  outdoor cut-off's one-time notice (W33), and the underfloor question blocking control until its
  circuit answers it.
- Y2, from beta.2 (minor 27): the migrations, the curve, the outdoor cut-off's one-time notice
  (W33), its hot-water section and entity left over and ignored — nothing written for hot water —
  and control as before.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/upgrade.py Y1 Y2
"""

from __future__ import annotations

import asyncio
import sys
import time
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import upgrade_stores as stores
from run import SAFE, SCENARIOS, NotRun, Run, main
from walk import save_options

PLUGIN = "vtherm_smart_boiler"
FAULTS = "j4_faults"
UNDERFLOOR_BLOCKER = "underfloor_not_answered"
UNDERFLOOR_ISSUE = "installation_underfloor_not_answered_"
CAP_ISSUE = "modulation_cap_not_released_"  # W18-D2 (b): the one-time warning, per entry
CAP_KEY = "modulation_cap_not_released"  # its text on a gateway (Y1 runs on opentherm_gw)
CUTOFF_ISSUE = "outdoor_cutoff_on_"  # W33: the upgrade's one-time notice, per entry
START_S = 180.0  # the entry runs again within this after the restart
HELPER = stores.VT_HELPER  # the helper VT's central boiler switches (options.VT_HELPER)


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


async def _started_as(r: Run, options: dict, minor: int, **data: Any) -> float:
    """The entry stopped, stored as a beta stored it, its flue-gas sensor's state written, and
    started again — the migrations run at its start; when it was asked."""
    try:
        await stored_entry(r)
    except RuntimeError as err:
        raise NotRun(f"j4_faults offers no stored_entry: deploy this commit's ({err})") from err
    status, _body = await r.ha.rest("POST", f"/api/states/{stores.FLUE_GAS}", stores.FLUE_GAS_STATE)
    r.check(status in (200, 201), f"the flue-gas sensor's state written: {status}")
    t = time.time()
    await r.ha.call(FAULTS, "restart_with_stores", options=options, minor_version=minor, **data)

    async def running() -> bool:
        return "started" in await r.journal(t)

    up = await r.ha.until(running, START_S, 5)
    r.check(up is not None, f"the entry runs again ({up and round(up)} s)")
    r.ent.update(await r.ha.entities())
    return t


async def _migrated(r: Run, beta: int) -> None:
    stored = await stored_entry(r)
    minor = stored.get("minor_version")
    r.check(minor == stores.CURRENT_MINOR, f"migrated to minor {stores.CURRENT_MINOR}: {minor}")
    options = stored.get("options") or {}
    found = stores.migrated_problems(options, beta=beta)
    r.check(not found, f"the options as the migrations leave them: {found or 'yes'}")
    r.note(
        f"curve {options.get('control', {}).get('curve')}, monitor {options.get('monitor')}, "
        f"reviews {options.get('reviews')}"
    )


async def _curve(r: Run) -> None:
    """The curve as the Boiler page draws it, against the old one (``upgrade_stores``)."""
    points = (await r.ha.ws_cmd({"type": f"{PLUGIN}/curve"}) or {}).get("points") or []
    found = stores.curve_problems(points)
    gap = stores.largest_gap(points)
    r.check(
        not found,
        "the curve within 1 K of the old one over its heating range, never colder at the cold "
        f"end: {found or 'yes'}; the largest difference over −25 … +20 °C "
        f"{gap and f'{gap[0]:+.2f} K at {gap[1]:g} °C'}",
    )


async def _restore(r: Run) -> None:
    """The instance's own entry back, the flue-gas sensor's state gone."""
    try:
        await r.switch(False)
        await r.ha.wait(10)
    finally:
        await r.ha.call(FAULTS, "restore_entry")
        await r.ha.rest("DELETE", f"/api/states/{stores.FLUE_GAS}")
        await r.ha.wait(30)
        r.ent.update(await r.ha.entities())


async def _blockers(r: Run) -> list[str]:
    return list(await r.attr("control", "blockers") or [])


async def _underfloor_issue(r: Run) -> dict | None:
    return next(
        (i for i in await r.ha.issues() if i["issue_id"].startswith(UNDERFLOOR_ISSUE)), None
    )


async def Y1(r: Run):
    """an upgrade from beta.1's storage (options minor 25), a run that held the boiler with a
    modulation cap in force stopped without a clean stop: the migrations to the current minor —
    the curve as its slope and shift, within 1 K of the old one and never colder at the cold
    end, the monitor's lost values, the cap's tick, the flue-gas warning's old default (minor 30)
    gone —; the hand-back owed made, and no modulation command at all (W18: the cap is no longer
    released) but the one-time warning that a cap may still limit the boiler, with the gateway's
    text; the one-time notice that the outdoor cut-off is on (W33); control blocked by the unanswered underfloor question with its repair until the circuit
    answers "no", then control takes the boiler"""
    entry_id = (await r.ha.entry(PLUGIN))["entry_id"]
    # A warning left by an earlier, interrupted run would pass the check below for this one.
    left = await _cap_issue(r, entry_id, ignored_too=True)
    r.check(left is None, f"no cap warning left from an earlier run before the start: {left}")
    try:
        t = await _started_as(
            r, stores.beta1_options(HELPER), 25, **stores.beta1_stores(time.time(), HELPER)
        )
        await _migrated(r, beta=1)
        await r.ha.wait(60)
        c = r.cmds(t)
        r.note(f"commands since the start: {c}")
        r.check(c[:3] == SAFE, f"the hand-back the crashed run owed, first: {c[:3]}")
        modulation = [x for x in c if x[0] == "max_modulation"]
        r.check(not modulation, f"no modulation command since the start (W18): {modulation}")
        cap = await _cap_issue(r, entry_id)
        r.check(
            cap is not None and cap.get("translation_key") == CAP_KEY,
            f"the one-time cap warning, the gateway's text: {cap and cap.get('translation_key')}",
        )
        await _cutoff_notice(r, entry_id)
        r.check(
            UNDERFLOOR_BLOCKER in await _blockers(r),
            f"control blocked by the underfloor question: {await _blockers(r)}",
        )
        issue = await _underfloor_issue(r)
        r.check(
            issue is not None,
            f"its repair: {issue and (issue['issue_id'], issue.get('translation_placeholders'))}",
        )
        await _curve(r)
        await save_options(
            r.ha.rest,
            entry_id,
            {"unmixed_underfloor": "no"},
            ("circuit_1",),
            required=["unmixed_underfloor"],
        )
        await r.ha.wait(30)  # the entry reloads with its circuit
        r.ent.update(await r.ha.entities())

        async def answered() -> bool:
            return await _underfloor_issue(r) is None

        gone = await r.ha.until(answered, 120, 10)
        r.check(gone is not None, 'answered "no": the repair goes')
        r.check(UNDERFLOOR_BLOCKER not in await _blockers(r), f"{await _blockers(r)}")
        await r.switch(True)
        await r.ha.wait(60)
        r.check(await r.override(), "control takes the boiler")
    finally:
        await _restore(r)


async def _cutoff_notice(r: Run, entry_id: str) -> None:
    """W33: the migration to minor 35 raises the one-time notice that the outdoor cut-off is on
    at its defaults, where a write path is stored — beta.1 and beta.2 stored one. The notice the
    deploy's own migration raised was deleted by ``j4_faults.restart_with_stores``, so only this
    migration can have raised it."""
    issue = next((i for i in await r.ha.issues() if i["issue_id"] == CUTOFF_ISSUE + entry_id), None)
    r.check(
        issue is not None
        and issue.get("translation_placeholders", {}).get("threshold") is not None,
        f"the outdoor cut-off's notice after the upgrade: "
        f"{issue and (issue['issue_id'], issue.get('translation_placeholders'))}",
    )


async def _cap_issue(r: Run, entry_id: str, *, ignored_too: bool = False) -> dict | None:
    """W18-D2 (b): the warning that a cap an earlier version left may still limit the boiler —
    as Repairs shows it, or with ``ignored_too`` also where it was ignored (``r.ha.issues()``
    leaves those out, and an ignored warning stays ignored when it is raised again)."""
    if ignored_too:
        found = (await r.ha.ws_cmd({"type": "repairs/list_issues"}))["issues"]
        issues = [i for i in found if i.get("domain") == PLUGIN]
    else:
        issues = await r.ha.issues()
    return next((i for i in issues if i["issue_id"] == CAP_ISSUE + entry_id), None)


async def Y2(r: Run):
    """an upgrade from beta.2's storage (options minor 27), its hot-water setpoint switched on
    and one value written: the migrations to the current minor — the curve as its slope and
    shift, within 1 K of the old one and never colder at the cold end —; the one-time notice that
    the outdoor cut-off is on (W33); the hot-water section
    left as it was, ignored, its number entity left in the registry and not provided, nothing
    written for hot water; no blocker, no warning of a modulation cap, shown or ignored (beta.2
    stored none), and control takes the boiler"""
    entry_id = (await r.ha.entry(PLUGIN))["entry_id"]
    try:
        t = await _started_as(
            r,
            stores.beta2_options(HELPER),
            27,
            leftovers=stores.LEFTOVERS,
            **stores.beta2_stores(time.time()),
        )
        await _migrated(r, beta=2)
        await _cutoff_notice(r, entry_id)
        registry = await r.ha.ws_cmd({"type": "config/entity_registry/list"})
        leftover = next(
            (
                e
                for e in registry
                if e.get("platform") == PLUGIN
                and str(e.get("unique_id", "")).endswith("_hot_water_setpoint")
            ),
            None,
        )
        shown = None if leftover is None else await r.ha.state(leftover["entity_id"])
        r.check(
            leftover is not None and (shown is None or shown.get("state") == "unavailable"),
            f"the hot-water entity left over, not provided: {leftover and leftover['entity_id']}"
            f" {shown and shown.get('state')}",
        )
        r.check(
            UNDERFLOOR_BLOCKER not in await _blockers(r) and await _underfloor_issue(r) is None,
            f"the underfloor question answered: {await _blockers(r)}",
        )
        await _curve(r)
        await r.switch(True)
        await r.ha.wait(60)
        r.check(await r.override(), "control takes the boiler")
        written = [c for c in r.ha.calls if c[0] >= t and c[2] == "set_hot_water_setpoint"]
        r.check(not written, f"nothing written for hot water: {written}")
        issues = [i["issue_id"] for i in await r.ha.issues() if "hot_water" in i["issue_id"]]
        r.check(not issues, f"no issue for the leftovers: {issues}")
        cap = await _cap_issue(r, entry_id, ignored_too=True)
        r.check(cap is None, f"no modulation-cap warning, nor an ignored one: {cap}")
    finally:
        await _restore(r)


def _register() -> None:
    new = {f.__name__: f for f in (Y1, Y2)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
