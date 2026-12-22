"""J4's scenarios for the corrections of 2026-10-10 (G11, docs/en/development/plans/plan-g11-comfort.md), on test instance
1: the gateway path, full control, VT's zones with SmartPI in the bedroom and TPI elsewhere.

The comfort correction with its limit and the warning at its edge (repair issue
``curve_too_low_<entry>``, key ``curve_too_low`` or ``room_short_at_limit``, the rooms' entity IDs
in its ``entities`` placeholder), "is the room short" against VT's setpoint (SmartPI's learning
band went with I12.9) and the long-burn rule (binary sensor ``long_burn``, its ``reason``). The guard for
an open window without a sensor went with #64 (VT's own window detection stops a zone calling), and
Q4 with it (J4 of 2026-10-14).

I22 (the owner's decision of 2026-12-08): the comfort correction is not offered in this version.
Q1, Q5 and Q6 switch it on: each reads NOT RUN with that reason, before it changes anything. Q2
runs with it off, as before.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/corrections.py ID...
"""

from __future__ import annotations

import asyncio
import contextlib
import sys
import time
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from run import SCENARIOS, ZONES, NotRun, Run, check_written_exactly, main, needs_correction

FLAME = "binary_sensor.boiler_sim_flame"
SMARTPI_ZONE = "climate.zone_bedroom"
LOW_CURVE = {"slope": 0.4}  # 35.5 °C at −15 °C: well below what the simulated house needs


async def correction_on(r: Run) -> bool:
    return "comfort_correction" in (await r.attr("control_state", "reasons") or [])


async def target(r: Run) -> float | None:
    value = await r.attr("control_state", "target")
    return float(value) if isinstance(value, (int, float)) else None


async def room(r: Run, zone: str) -> float | None:
    with contextlib.suppress(TypeError, ValueError):
        return float(await r.s(f"sensor.boiler_sim_{zone}_temperature"))
    return None


async def set_targets(r: Run, targets: dict[str, float]) -> None:
    for zone, value in targets.items():
        await r.ha.call(
            "climate", "set_temperature", entity_id=f"climate.{zone}", temperature=value
        )


CORRECTION_ON = {"comfort_correction": True}


async def correction(r: Run) -> float | None:
    """The comfort correction the session has learned, K: below 0 a trim (I13.3)."""
    value = await r.attr("control_state", "comfort_correction")
    return float(value) if isinstance(value, (int, float)) else None


async def curve_issue(r: Run) -> dict[str, Any] | None:
    """The warning at the correction's limit, if raised."""
    return next(
        (i for i in await r.ha.issues() if i["issue_id"].startswith("curve_too_low_")), None
    )


async def Q1(r: Run):
    """a curve too low with the correction on and the rooms short of their setpoints — 0.4 K
    under VT's setpoint, short by its own measure (I12.9: SmartPI's +0.5 K band no longer
    counts) — so the water rises; at the correction's limit for 3 h with a room still short,
    the warning naming it. Not run while the correction is not offered (I22)"""
    needs_correction()
    try:
        await r.options(curve=LOW_CURVE | CORRECTION_ON)
        r.ent.update(await r.ha.entities())
        await r.sim("set_outdoor", temperature=0.0)
        for zone, value in ZONES:
            await r.sim("set_room_temperature", zone=zone, temperature=value - 0.4)
        switched = time.time()
        await r.switch(True)
        await r.ha.wait(300)
        start = await target(r)
        # I13.3: the rise waits while a room still warms after its setpoint was raised, then for
        # an hour and two of its cycles fully open and short: four hours at most.
        rose = await r.ha.until(lambda: correction_on(r), 4 * 3600, 60)
        r.check(rose is not None, f"the correction started ({rose and round(rose / 60)} min)")
        issue = None
        t = time.time()
        while time.time() - t < 6 * 3600 and issue is None:
            await r.ha.wait(300)
            issue = await curve_issue(r)
        r.note(
            f"target {start} → {await target(r)}; bedroom {await room(r, 'zone_bedroom')} °C; issue {issue and (issue.get('translation_key'), issue.get('translation_placeholders'))}"
        )
        r.check(
            issue is not None and issue.get("severity") == "warning",
            "the warning at the limit with a room short",
        )
        if issue is not None and await r.s("alarm_correction_at_limit") == "on":
            await check_written_exactly(r, switched)
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await r.sim("set_outdoor", temperature=3.0)
        await r.options()


async def Q2(r: Run):
    """a curve too low with the correction off: the water stays on the curve; after 3 h of
    burning — the flame's gaps of up to 30 min kept, so a boiler cycling at its minimum counts
    (K4, F10) — with the rooms not warming, the long-burn sensor says the water is too cool —
    not the boiler's power limit (the flow holds or reaches its setpoint)"""
    try:
        await r.options(curve=LOW_CURVE)
        r.ent.update(await r.ha.entities())
        await r.sim("set_outdoor", temperature=0.0)
        await r.switch(True)
        told = await r.ha.until(lambda: _long_burn(r), 5 * 3600, 30)
        r.check(told is not None, "the long-burn sensor on within 5 h")
        st = await r.st("long_burn")
        r.note(f"long burn: {st['state']} {st['attributes']}")
        r.check(not await correction_on(r), "no correction: off")
        r.check(
            told is not None and st["attributes"].get("reason") == "water_too_cool",
            f"the water too cool: {st['attributes'].get('reason')}",
        )
        r.check(
            not any(i["issue_id"].startswith("boiler_power_limit") for i in await r.ha.issues()),
            "no power-limit warning",
        )
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await r.sim("set_outdoor", temperature=3.0)
        await r.options()


async def _long_burn(r: Run) -> bool:
    return await r.s("long_burn") == "on"


async def smartpi_bootstrap(r: Run) -> str | None:
    """The bedroom's SmartPI diagnostic state while it still learns from scratch ("bootstrap_…",
    SmartPI 0.4.0 onward; the VT climate names the sensor in ``specific_states``), else
    ``None`` — also where the sensor cannot be found."""
    states = await r.attr(SMARTPI_ZONE, "specific_states")
    sensor = states.get("regulation_diagnostics") if isinstance(states, dict) else None
    if not isinstance(sensor, str) or not sensor.startswith("sensor."):
        return None
    state = await r.s(sensor)
    return state if isinstance(state, str) and state.startswith("bootstrap") else None


async def Q5(r: Run):
    """one room short while the others hold (its setpoint out of reach): the curve must hold
    every room — the correction rises for it, and at its limit for 3 h the warning names that
    room, the radiator and the heat loss first. Not run while the correction is not offered
    (I22)"""
    needs_correction()
    # "The others hold" needs the bedroom's SmartPI past its bootstrap: learning from scratch it
    # runs on/off, its valve fully open down to 0.3 K under its setpoint, where its room touches
    # "short" (J4 of 2026-11-18, an instance set up a minute before: two rooms short, the curve
    # warning rightly instead). Read from SmartPI by the bench, never by the plugin (I12.9).
    learning = await smartpi_bootstrap(r)
    if learning is not None:
        raise NotRun(
            f"the bedroom's SmartPI still learns from scratch ({learning}): run Q5 once its "
            "bootstrap is over"
        )
    try:
        await r.options(curve=CORRECTION_ON)
        await set_targets(r, {"zone_living": 28.0})
        await r.switch(True)
        # I13.3: the rise waits while a room still warms after its setpoint was raised, then for
        # an hour and two of its cycles fully open and short: four hours at most.
        rose = await r.ha.until(lambda: correction_on(r), 4 * 3600, 60)
        r.check(
            rose is not None, f"the correction rises for one room ({rose and round(rose / 60)} min)"
        )
        issue = None
        t = time.time()
        while time.time() - t < 6 * 3600 and issue is None:
            await r.ha.wait(300)
            issue = await curve_issue(r)
        placeholders = (issue or {}).get("translation_placeholders") or {}
        r.note(
            f"after {round((time.time() - t) / 3600, 1)} h: {issue and (issue.get('translation_key'), placeholders)}"
        )
        r.check(
            issue is not None
            and issue.get("translation_key") == "room_short_at_limit"
            and "climate.zone_living" in placeholders.get("entities", ""),
            "the warning names the living room, one room short",
        )
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await r.options()
        await r.zones()


TRIM_OPEN = 0.7  # the trim acts only while every room is under 70 % open (I13.3)
# Q6's house. J4 on qas 478f7da (L23 again): with slope 1.2 and the setpoints just above the rooms,
# the living room and the bath fell about 1 K short at 70–91 % open and the trim never started.
# J4 on qas 65d4f8d (L30): with slope 2.3 — 65.6 °C at +3 °C — and every room at 18 °C, set at
# once, the precondition held, but the burner started about 12 times an hour and the trim reached
# −0.19 K in 5 h. VT starts a thermostat's cycle anew when its setpoint changes, so the three
# cycles ran together: each valve under 30 % open, all three shut for most of every 5-min cycle,
# VT's central boiler off for longer than the plugin's hold, then 30 s (``VT_OFF_HOLD_S``, 2 min
# since I17.1), heating off, and the burner started once a cycle. The trim moves only while the
# starts are no more than before it
# began (rule 3), so it barely moved. Now each room's setpoint is set a third of VT's cycle after
# the one before, so the valves open in turn, and the curve is lower, so each valve is open long
# enough — 30–50 % — that one always is: VT's boiler stays on and the burner burns without a
# break. Each room is put a little under its setpoint, about where VT's TPI holds it, so that its
# valve opens that long from the first cycle: put at its setpoint, it opens 15 % at first, and the
# first hour's starts would hold the trim back. In the simulator's model, with the plugin's own
# control (``tests/test_j4_q6.py``): no start, every room under 70 % open throughout, the trim at
# −0.5 K within an hour of its first move; the old set-up there starts 12 times an hour and the
# trim is stepped back to 0.
TRIM_CURVE = {"slope": 1.3}  # 46.2 °C at +3 °C: above what the house at 18 °C needs
TRIM_SETPOINT = 18.0  # every room's setpoint
ROOM_UNDER_K = 0.4  # where each room is put when Q6 starts: this far under its setpoint
TRIMMED_K = -0.5  # a correction this far below the curve is a trim
VT_CYCLE_S = 300.0  # VT's default cycle, where a zone shows none


async def zone_view(r: Run, zone: str) -> tuple[float | None, float | None, float | None]:
    """A VT zone's duty (0–1), temperature and setpoint, as its climate shows them."""
    attributes = (await r.ha.state(f"climate.{zone}") or {}).get("attributes") or {}

    def number(key: str) -> float | None:
        value = attributes.get(key)
        return float(value) if isinstance(value, (int, float)) else None

    return number("on_percent"), number("current_temperature"), number("temperature")


async def trim_blocked(r: Run) -> str | None:
    """Why the trim cannot act now — a room 70 % open or more, or not shown — or None (L30). The
    plugin counts a room short only fully open (``core/controller.py`` ``is_short``), 70 % open
    already: a room under its setpoint and under 70 % open does not stop the trim — VT's TPI
    holds a room under its setpoint in proportion to its duty."""
    for zone, _target in ZONES:
        duty, temperature, setpoint = await zone_view(r, zone)
        if duty is None or temperature is None or setpoint is None:
            return f"{zone} not shown (duty {duty}, {temperature} °C, setpoint {setpoint})"
        if duty >= TRIM_OPEN:
            return f"{zone} {round(duty * 100)} % open"
    return None


async def rooms_shown(r: Run) -> str:
    """Each VT zone's duty, temperature and setpoint, for the evidence."""
    shown = []
    for zone, _target in ZONES:
        duty, temperature, setpoint = await zone_view(r, zone)
        percent = None if duty is None else round(duty * 100)
        shown.append(f"{zone} {percent} % open, {temperature} °C against {setpoint}")
    return "; ".join(shown)


async def vt_cycle_s(r: Run) -> float:
    """The longest cycle VT's zones show (``configuration.cycle_min``), else VT's default."""
    cycles = []
    for zone, _target in ZONES:
        attributes = (await r.ha.state(f"climate.{zone}") or {}).get("attributes") or {}
        configuration = attributes.get("configuration")
        minutes = configuration.get("cycle_min") if isinstance(configuration, dict) else None
        if isinstance(minutes, (int, float)) and minutes > 0:
            cycles.append(60.0 * minutes)
    return max(cycles, default=VT_CYCLE_S)


async def set_house(r: Run) -> float:
    """Q6's house (L30): every room put ``ROOM_UNDER_K`` under ``TRIM_SETPOINT``, then each
    room's setpoint set there a third of VT's cycle after the one before, so that VT starts their
    cycles a third apart and their valves open in turn. The rooms first: a room above its new
    setpoint would take no heat in its first cycle, and VT starts such an idle cycle anew at its
    next change. The stagger, s."""
    for zone, _target in ZONES:
        await r.sim("set_room_temperature", zone=zone, temperature=TRIM_SETPOINT - ROOM_UNDER_K)
    stagger = await vt_cycle_s(r) / len(ZONES)
    for i, (zone, _target) in enumerate(ZONES):
        if i:
            await r.ha.wait(stagger)
        await set_targets(r, {zone: TRIM_SETPOINT})
    return stagger


async def wait_trim(r: Run, within: float) -> tuple[float | None, int, list[str]]:
    """Q6: seconds until the correction trims the water (``TRIMMED_K``), or ``None`` after
    ``within``; with the minutes the trim's precondition held meanwhile, and why it did not in
    the others — the evidence where the trim never comes (J4 on qas 478f7da: 5 h at 0.0 K)."""
    start = time.time()
    held = 0
    blocked: list[str] = []
    while time.time() - start < within:
        value = await correction(r)
        if value is not None and value <= TRIMMED_K:
            return time.time() - start, held, blocked
        reason = await trim_blocked(r)
        if reason is None:
            held += 1
        else:
            blocked.append(reason)
        await r.ha.wait(60)
    return None, held, blocked


async def Q6(r: Run):
    """a curve too high with the correction on and every room satisfied, its valve well under
    70 % open (I13.3): the correction trims the water below the curve — at most 1 K per 2 h of
    heat flow, never more than 3 K; a room made short stops the trim, and it goes back towards 0.
    The house is set so the precondition holds and the burner burns without a break (L23, L30):
    46.2 °C at +3 °C, every room put at 17.6 °C and its setpoint set to 18 °C a third of VT's
    cycle after the one before, so the valves open in turn and VT's boiler stays on — the trim
    waits while the boiler starts more often than before it. Not run while the bedroom's SmartPI
    still learns from scratch (fully open, then shut), nor where the precondition still does not
    hold after an hour; how long it held meanwhile is noted. Not run while the correction is not
    offered (I22)"""

    async def may_trim() -> bool:
        return await trim_blocked(r) is None

    needs_correction()
    learning = await smartpi_bootstrap(r)
    if learning is not None:
        raise NotRun(
            f"the bedroom's SmartPI still learns from scratch ({learning}), fully open at times: "
            "run Q6 once its bootstrap is over"
        )
    try:
        await r.options(curve=TRIM_CURVE | CORRECTION_ON)
        r.ent.update(await r.ha.entities())
        await r.sim("set_outdoor", temperature=3.0)
        await r.zones()
        stagger = await set_house(r)
        r.note(f"the setpoints set {round(stagger)} s apart")
        await r.switch(True)
        if await r.ha.until(may_trim, 3600, 60) is None:
            raise NotRun(f"the trim's precondition never held in an hour: {await trim_blocked(r)}")
        r.note(f"every room under 70 % open: {await rooms_shown(r)}")
        got, held, blocked = await wait_trim(r, 5 * 3600)
        value = await correction(r)
        r.note(f"the precondition held {held} of {held + len(blocked)} minutes: {blocked[-3:]}")
        r.check(
            got is not None, f"trimmed below the curve ({got and round(got / 60)} min): {value} K"
        )
        r.check(value is None or value >= -3.0, f"never more than 3 K: {value} K")
        r.check(await correction_on(r), "the reason comfort_correction shown")
        r.note(f"precondition now: {await trim_blocked(r) or 'holds'}; {await rooms_shown(r)}")
        living, _target = ZONES[0]
        _duty, _temperature, living_setpoint = await zone_view(r, living)
        short = (living_setpoint if living_setpoint is not None else TRIM_SETPOINT) - 1.5
        await r.sim("set_room_temperature", zone=living, temperature=short)

        async def going_back() -> bool:
            later = await correction(r)
            return later is not None and value is not None and later > value

        back = await r.ha.until(going_back, 3600, 60)
        r.check(
            back is not None,
            f"a room short: the trim goes back towards 0 ({await correction(r)} K)",
        )
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await r.options()
        await r.zones()


SCENARIOS.update({f.__name__: f for f in (Q1, Q2, Q5, Q6)})  # Q3 went with Auto (I14.11)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
