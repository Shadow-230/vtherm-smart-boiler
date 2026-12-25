"""J4's scenarios for a setpoint read back other than asked (W32, Q2 and R6.4; L74): the probe that
tells a boiler's own lowest water from another controller, and a setpoint read back as 0 for a
moment.

- WE1, on the entity instance, whose read-back is the boiler's own report
  (``sensor.boiler_sim_ch_setpoint``): a boiler that goes no lower than 45 °C — one probe, then the
  plugin's own value again and control goes on; the lowest water moved by 1.5 °C accepted, moved
  further probed again.
- WE2, there too: another controller holds 50 °C — the probe not followed, control given back,
  nothing fought.
- WE3, on the stand-alone gateway: its setpoint reads 0 for a moment, heating on/off as sent —
  three times within the hour not judged, the fourth judged as another controller's: written over
  by the day's one rewrite, the next gives control back. The simulator's clip at 0 makes them;
  its lost override would show heating off too, which is judged by a rule of its own.

A gateway and ESPHome are never probed: their read-back repeats the plugin's value.

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/lowest_water.py WE1 WE2 (N: the entity
instance), or WE3 (N: the stand-alone gateway's)
"""

from __future__ import annotations

import asyncio
import sys
import time
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from mixing import SETTLE_S, STEP_S, WRITTEN_K, _number, curve_now, water
from paths import READ_BACK, RELEASED_S, TRACE, entity_cmds, rooms_call, setpoint_writes
from run import (
    SAFE,
    SCENARIO_ROLES,
    SCENARIOS,
    NotRun,
    Run,
    _handed_back,
    _latch_issue,
    forget_control_memory,
    main,
)
from upgrade import stored_entry

OWN_LOWEST = 45.0  # WE1's boiler goes no lower
OTHERS = 50.0  # WE2's other controller holds this
PROBE_K = 2.0  # a probe asks for this much more than the boiler shows (``core.probe``)
SMALL_MOVE_K = 1.5  # within the 2 °C an accepted lowest water may rise by in an hour
LARGE_MOVE_K = 4.5  # more than that
# Three sends of two minutes at most before a probe takes the reaction's place, two minutes for
# the probe and two for the return, each at most five; and a step or two for each.
PROBED_WITHIN_S = 20 * 60.0
QUIET_S = 600.0  # longer than a reaction takes to begin
ISSUE = "boiler_lowest_water"
LOWEST_FOUND, NOT_FOLLOWED = "lowest_water_found", "probe_not_followed"  # the journal's kinds
GATEWAY_READ_BACK = "sensor.otgw_sim_boiler_control_setpoint"
ZEROS = 4  # within an hour: this one is judged as it begins, and takes the day's one rewrite
APART_S = 300.0  # between two zeros
EXPLAINED_S = 150.0  # past what a changed setpoint explains, 120 s, and a step or two


def probes(r: Run, since: float, above: float) -> list[float]:
    """Each probe since ``since``: the value written warmer than ``above``, once for all its
    repeats in a row."""
    found: list[float] = []
    before = above
    for _t, value in setpoint_writes(r, since):
        if value > above and value != before:
            found.append(value)
        before = value
    return found


async def need_a_report(r: Run) -> None:
    """Not run where the read-back is not the boiler's own report: nothing is probed there."""
    try:
        options = (await stored_entry(r)).get("options") or {}
    except RuntimeError as err:
        raise NotRun(f"j4_faults offers no stored_entry: deploy this commit's ({err})") from err
    read_back = (options.get("signals") or {}).get("ch_setpoint")
    if read_back != READ_BACK:
        raise NotRun(f"the heating setpoint is read back from {read_back}, not {READ_BACK}")


async def set_lowest(r: Run, value: float | None) -> None:
    answer: Any = await r.sim(
        "set_lowest_water", **({} if value is None else {"temperature": value})
    )
    if isinstance(answer, dict) and "error" in answer:
        raise NotRun(f"the simulator's boiler takes no lowest water of its own: {answer}")


async def heats_past_the_ramp(r: Run) -> None:
    async def there() -> bool:
        return await r.s("control_state") == "heating" and "ramp" not in (await water(r))[1]

    if await r.ha.until(there, SETTLE_S, 10) is None:
        raise AssertionError(f"control never heated past the ramp: {await water(r)}")


async def lowest_issue(r: Run) -> str | None:
    """The value its repair names, or ``None`` where there is none."""
    issue = next((i for i in await r.ha.issues() if i["issue_id"].startswith(ISSUE)), None)
    return None if issue is None else str(issue.get("translation_placeholders"))


async def known(r: Run, value: float) -> bool:
    return _number(await r.attr("control_state", ISSUE)) == value


async def goes_on(r: Run, what: str) -> None:
    """Control heats with its own request, and nothing takes the boiler for ignoring it."""
    target, _reasons = await water(r)
    sent = [value for _t, value in setpoint_writes(r, 0)][-1:]
    wrong = {"alarm_outside_change", "alarm_write_ignored", "alarm_confirmation_missing"}
    alarms = sorted(wrong & set(await r.alarms_on()))
    r.check(
        await r.s("control_state") == "heating"
        and target is not None
        and bool(sent)
        and abs(sent[0] - target) <= WRITTEN_K
        and not alarms,
        f"{what}: control goes on with its own value: {await r.s('control_state')}, target "
        f"{target}, written {sent}, alarms {alarms}",
    )


async def WE1(r: Run):
    """a boiler with a lowest water of its own, 45 °C, above what the plugin asks for: one test at
    2 °C more, then the plugin's own value again; control goes on, 45 °C known as the boiler's
    lowest water, with its repair and nothing taken for another controller; that lowest water
    moved by 1.5 °C is accepted with no test, moved further is tested once more; the boiler
    without it, the repair goes"""
    await need_a_report(r)
    await forget_control_memory(r)
    try:
        await set_lowest(r, OWN_LOWEST)
        await rooms_call(r, True)
        await r.ha.wait(TRACE)  # the plugin's own start is a trace: no send in it counts
        curve = await curve_now(r)
        if curve is None or curve > OWN_LOWEST - PROBE_K:
            raise NotRun(f"the curve asks for {curve}, not cooler than {OWN_LOWEST:g} °C")
        t = time.time()
        await r.switch(True)
        took = await r.ha.until(lambda: known(r, OWN_LOWEST), PROBED_WITHIN_S, 10)
        r.check(
            took is not None and probes(r, t, OWN_LOWEST) == [OWN_LOWEST + PROBE_K],
            f"known as its lowest water after {took and round(took)} s, by one test at "
            f"{probes(r, t, OWN_LOWEST)}: {await r.attr('control_state', ISSUE)}",
        )
        journal = await r.journal(t)
        r.check(
            journal.count(LOWEST_FOUND) == 1 and NOT_FOLLOWED not in journal,
            f"the journal tells it once: {[k for k in journal if k in (LOWEST_FOUND, NOT_FOLLOWED)]}",
        )
        r.check(await lowest_issue(r) is not None, f"its repair: {await lowest_issue(r)}")
        await r.ha.wait(QUIET_S)
        await goes_on(r, "the lowest water accepted")

        near = OWN_LOWEST + SMALL_MOVE_K
        t = time.time()
        await set_lowest(r, near)
        await r.ha.wait(QUIET_S)
        r.check(
            await known(r, near) and probes(r, t, near) == [],
            f"moved to {near:g} °C: accepted, no test {probes(r, t, near)}: "
            f"{await r.attr('control_state', ISSUE)}",
        )
        await goes_on(r, f"moved to {near:g} °C")

        far = OWN_LOWEST + LARGE_MOVE_K
        t = time.time()
        await set_lowest(r, far)
        took = await r.ha.until(lambda: known(r, far), PROBED_WITHIN_S, 10)
        r.check(
            took is not None and probes(r, t, far) == [far + PROBE_K],
            f"moved to {far:g} °C: tested once, at {probes(r, t, far)}, and accepted after "
            f"{took and round(took)} s",
        )
        await r.ha.wait(STEP_S)
        await goes_on(r, f"moved to {far:g} °C")

        await set_lowest(r, None)

        async def gone() -> bool:
            return await lowest_issue(r) is None

        took = await r.ha.until(gone, 2 * STEP_S, 5)
        r.check(
            took is not None, f"the boiler without it: the repair gone: {await lowest_issue(r)}"
        )
    finally:
        await set_lowest(r, None)


async def WE2(r: Run):
    """another controller holds 50 °C, warmer than asked, where the read-back is the boiler's own
    report: one test at 2 °C more, not followed — control given back, its repair naming the test,
    50 °C never taken for the boiler's own lowest water, and nothing written after"""
    await need_a_report(r)
    await forget_control_memory(r)
    try:
        await rooms_call(r, True)
        t = time.time()
        await r.switch(True)
        await heats_past_the_ramp(r)
        await r.ha.wait(max(0.0, TRACE - (time.time() - t)))
        t = time.time()
        await r.sim("force_setpoint", value=OTHERS)
        took = await r.ha.until(lambda: _handed_back(r), PROBED_WITHIN_S, 10)
        latched = await r.attr("control_state", "latched_by")
        r.check(
            took is not None and latched == ["outside_change"],
            f"stepped aside after {took and round(took)} s: {latched}",
        )
        r.check(
            probes(r, t, OTHERS) == [OTHERS + PROBE_K], f"after one test: {probes(r, t, OTHERS)}"
        )
        r.check(entity_cmds(r, t)[-3:] == SAFE, f"the hand-back last: {entity_cmds(r, t)[-4:]}")
        journal = await r.journal(t)
        r.check(
            NOT_FOLLOWED in journal and LOWEST_FOUND not in journal,
            f"the journal: {[k for k in journal if k in (LOWEST_FOUND, NOT_FOLLOWED)]}",
        )
        issue = await _latch_issue(r)
        key = issue and issue.get("translation_key")
        r.check(key == "control_latched_probe", f"its repair names the test: {key}")
        r.check(await lowest_issue(r) is None, "no lowest water told")
        await r.ha.wait(RELEASED_S)
        t = time.time()
        await r.ha.wait(QUIET_S)
        r.check(entity_cmds(r, t) == [], f"no fight: {entity_cmds(r, t)}")
    finally:
        await r.sim("force_setpoint")


async def short_zero(r: Run) -> float:
    """The gateway's setpoint reads 0 from the plugin's next send to the one after; when it was
    seen."""
    await r.sim("clip_setpoint", value=0, at="gateway")

    async def zero() -> bool:
        return _number(await r.s(GATEWAY_READ_BACK)) == 0

    if await r.ha.until(zero, 90, 1) is None:
        raise AssertionError(f"the setpoint never read 0: {await r.s(GATEWAY_READ_BACK)}")
    seen = time.time()
    await r.sim("clip_setpoint")
    return seen


async def _sent_again(r: Run, since: float) -> bool:
    return any(value for _k, value in r.cmds(since, "setpoint"))


async def WE3(r: Run):
    """a stand-alone gateway whose setpoint reads 0 for a moment, heating on/off as sent: three
    times within the hour the water is written again and control goes on, nothing told; the fourth
    is judged however short, as another controller's — written over once —, so the next within the
    day gives control back, and nothing is written after"""
    await forget_control_memory(r)
    await r.sim("set_tank", temperature=50)  # no charge meanwhile: hot water judges nothing
    await rooms_call(r, True)
    t = time.time()
    await r.switch(True)
    await heats_past_the_ramp(r)
    await r.ha.wait(max(EXPLAINED_S, TRACE - (time.time() - t)))
    first = time.time()
    try:
        for n in range(1, ZEROS + 1):
            seen = await short_zero(r)
            took = await r.ha.until(lambda since=seen + 1: _sent_again(r, since), 60, 2)
            await r.ha.wait(2 * STEP_S)
            state = await r.s("control_state")
            alarm = await r.s("alarm_outside_change")
            shown = _number(await r.s(GATEWAY_READ_BACK))
            r.check(
                took is not None and bool(shown) and state == "heating" and alarm == "off",
                f"0 number {n}: the water written again after {took and round(took)} s, read back "
                f"{shown}, control {state}, the alarm of another controller {alarm}",
            )
            await r.ha.wait(APART_S)
        t = await short_zero(r)
        took = await r.ha.until(lambda: _handed_back(r), 60, 2)
    finally:
        await r.sim("clip_setpoint")
    latched = await r.attr("control_state", "latched_by")
    r.check(
        took is not None and latched == ["outside_change"],
        f"0 number {ZEROS + 1}, {round(t - first)} s after the first: control given back after "
        f"{took and round(took)} s: {latched}",
    )
    r.check(r.cmds(t)[-3:] == SAFE, f"the hand-back last: {r.cmds(t)[-4:]}")
    r.check(await _latch_issue(r) is not None, "its repair is there")
    await r.ha.wait(RELEASED_S)
    t = time.time()
    await r.ha.wait(QUIET_S)
    r.check(r.cmds(t) == [], f"nothing written after: {r.cmds(t)}")


def _register() -> None:
    new = {f.__name__: f for f in (WE1, WE2, WE3)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)
    SCENARIO_ROLES.update(
        WE1=frozenset({"entity"}), WE2=frozenset({"entity"}), WE3=frozenset({"standalone"})
    )


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
