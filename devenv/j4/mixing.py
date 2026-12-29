"""J4's scenarios for a circuit behind a mixing valve the plugin runs (I28.6,
docs/en/development/plans/plan-i28-mixing-control.md), on the two instances whose simulator heats the living
room's floor behind a mixing valve (``zones: shared_loop``, ``mixing:``) and whose plugin entry runs
it as a second circuit, "Floor" (``setup_instance.MIXING_ROLES``): the stand-alone gateway's, where
the valve's own controller takes a target (drive A, ``number.boiler_sim_mixing_target``), and the
entity path's, where the valve takes a position (drive B, ``number.boiler_sim_mixing_valve``). The
bedroom and the bath stay on radiators fed straight from the boiler. Each scenario reads which
drive the instance has from Control state's ``mixing_circuits`` and brings its situation about with
that drive's fault.

- MV1: both circuits calling — the boiler's water at the radiators' curve, the floor's mixed water
  at its own curve's target.
- MV2: only the floor calling — the boiler's water at the floor's target plus the 5-K excess
  (``mixing_only``), below the radiators' curve; the mixed water at its target.
- MV3: the hold — a radiator room calling briefly raises the water to the radiators' curve at
  once, and the water stays there for the hold's 15 minutes after its last call (W32), then falls
  back to the floor's need. B (W58): the room calls only once the mixed water is at its target and
  the boiler's flow cool enough; the setpoint is near the curve at once, the valve closes to the
  position for the new water in the same step and stands there for two minutes, and the mixed
  water is near its target after.
- MV4: the mixed water too hot — the controller's target ignored at its highest (A) or the valve
  stuck open (B), the boiler's water hot (the outdoor temperature at −15 °C): the valve closed
  about 60 s after the water passes the maximum by 2 K, with its alarm and journal entry; still
  hot 180 s later, the second stage — the boiler's water capped at the circuit's maximum, with its
  alarm; the fault ended, both alarms end. B (W60): the 0 % counts only once the water is too hot,
  and comes again about every minute while it is. Before all this a sound valve, B only: only the
  bedroom and the bath calling, the valve already written closed and then opened once by hand — it
  is told to close again, closes and the mixed water is back under the maximum, with no second
  stage. B (W58): from the mixed water 3 K over its target until the alarm the plugin's own writes
  only fall; 100 % is the runner's.
- MV5: the mixed water's sensor lost — the valve closed at once, its alarm and journal entry; the
  sensor back, regulating again.
- MV6: the hand-back — A: the target found before control put back, capped at the circuit's
  maximum (found above it, then below it); B: the valve left closed.
- MV7: the fixed target — the circuit's water fixed at 35 °C through its form, the mixed water
  there, the boiler's water at least 40 °C; the curve put back.
- MV9 (W58, B only): hot water made for 35 minutes while the floor heats. In the simulator the
  boiler's water shows 70 °C a minute later, though none reaches the floor: the valve, wider than
  that water allows, closes to its limit in one write, nothing opens for 22 minutes, then it opens
  again, 5 % a step and 1.5 times the limit at most; after the hot water the mixed water comes to
  its target, with no mixing alarm, and Control state's ``rule`` tells it all. It cannot show the
  hot water left in the pipes meeting the valve: the simulator's does not warm the heating's.

Every scenario puts back what it changed: the faults, the outdoor temperature, the controller's
target, the circuit's form, the hot water.

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/mixing.py MV1... (N: the stand-alone or the
entity instance)
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import math
import sys
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from run import (
    DHW_ACTIVE,
    SCENARIO_ROLES,
    SCENARIOS,
    ZONES,
    NotRun,
    Run,
    forget_control_memory,
    heat_flows,
    main,
)
from setup_instance import MIXED_WATER, MIXING_ENTITIES, MIXING_MAX, MIXING_ROLES, MIXING_ZONE
from walk import page_view, save_options

PLUGIN = "vtherm_smart_boiler"
VALVE_POSITION = "sensor.boiler_sim_mixing_valve_position"
DRIVE_ENTITY = {drive: entity for drive, (_key, entity) in MIXING_ENTITIES.items()}
BOILER_SETPOINT = "number.boiler_sim_flow_setpoint"  # the entity path's write
BOILER_FLOW = "sensor.boiler_sim_flow"  # the boiler's measured water, as the plugin reads it
CURVE_NOW = "curve_water_now"  # the radiators' curve at the outdoor temperature control uses
ALARM_TOO_HOT = "alarm_mixed_water_too_hot"
ALARM_LOST = "alarm_mixed_sensor_lost"
ALARM_NOT_CLOSING = "alarm_mixing_valve_not_closing"
# The circuit's menu item: the second circuit, after the radiators'.
CIRCUIT_ITEM = "circuit_2"
# The plugin's numbers (``core.mixing``, ``core.water``; the in-process test,
# tests/integration/test_j4_mixing.py, holds them equal): the first value of the excess above a
# mixed circuit's target, the too-hot trip and its time, the second stage after the close, the
# hold after a group's last call (one cycle of VT where that is longer; the instances' are shorter).
EXCESS_K = 5.0
OVERHEAT_K = 2.0
OVERHEAT_S = 60.0
STUCK_S = 180.0
CLOSE_REPEAT_S = 60.0  # W60, B: a safety close is written again this often while it lasts
HOLD_S = 900.0
# How the scenarios judge: a control step and the entity's report, at most; the shown values'
# rounding (0.1 K); the mixed water at its target within this, held this long; a write on the
# entity's step (0.5 K) or the gateway's display.
STEP_S = 60.0
ROUNDING_K = 0.15
AT_TARGET_K = 1.5
HELD_K = 2.0
HELD_S = 300.0
WRITTEN_K = 0.6
# W55 (``core.controller.JOIN_BELOW_K``): a warmer circuit's water is reached this far at once, the
# rest by the ramp.
JOIN_BELOW_K = 2.0
# W58 (``core.mixing``): the rise a valve that takes a position is closed for at once, to X; what X
# is worked out with — the assumed return this far below the circuit's target, no water counted
# below the target by less than this, the boiler's flow counted at most this far above the setpoint
# before the step.
X_MIN_RISE_K = 3.0
X_RETURN_BELOW_K = 5.0
X_WATER_ABOVE_K = 1.0
X_FLOW_RISE_K = 3.0
# The step is given only while the boiler's flow is this far below the new setpoint, and at most
# this far below the mixed water; X then stands for so much heating.
X_FLOW_MARGIN_K = 1.0
X_HOLD_S = 120.0
# MV3 on B: the bedroom calls once the mixed water has been this near its target for a minute, the
# boiler's flow below ``STEP_FLOW_C`` — about 1 K less than the plugin asks for (the new setpoint
# − 1 K), as the simulator lets the flow swing up to 5 K above its setpoint —, within this wait: in
# the simulator the floor's slow loop needs some 28 minutes, the flow then steady at about 34.5 °C.
STEP_NEAR_K = 1.0
STEP_FLOW_C = 36.0
STEP_STEADY_S = 60.0
STEP_READY_S = 45 * 60.0
# The valve's write belongs to the setpoint's step when it comes within this (a control step is
# 10 s); the position found against the one worked out from the readings just before it.
SAME_STEP_S = 8.0
# The valve stands at X from then until this long after the step: a control step less than the
# plugin's time, which counts only while the boiler is commanded to heat and so never ends sooner.
STILL_S = X_HOLD_S - 10.0
X_TOLERANCE_PCT = 3.0
SETTLE_S = 30 * 60.0  # control on to the ramp's end and the valve regulating
REACH_S = 30 * 60.0  # the mixed water to its target, the floor's slow loop
SATISFIED = 15.0  # a room's setpoint that makes it stop calling
# L52 (J4 on qas bdc1a78, 2026-12-10): VT applies a room's new duty only at its next cycle's start;
# the cycle running keeps its old on-part — about 54 s of 5 min for a room that was at its
# setpoint —, then turns its helper off, and control lets the boiler go. Control goes on only once
# VT runs every calling room at full duty through a cycle start: its duty at least this, its valve
# on this long in a row (longer than such an on-part), within this wait (VT's cycle, 15 min at
# most here, and the valve's run).
FULL_DUTY = 0.99
VALVE_ON_S = 70.0
FULL_DUTY_WAIT_S = 20 * 60.0
# L52, L54: a hold window judged only while the boiler heats and its burner burns; at least this
# share of its looks.
HEATED_SHARE = 0.8
# L54: the burner's own pauses are left out of the judging, so at least this many looks remain.
BURNING_LOOKS = 3
# MV4: the outdoor temperature that makes the radiators' curve hot enough (about 55 °C with the
# base's curve) to push the mixed water past the floor's 45 °C + 2 K; the controller's target
# written at its highest (A), the valve opened by hand to at least this (B).
COLD = -15.0
HOT_ENOUGH = MIXING_MAX + OVERHEAT_K + 4.0
OPENED_PCT = 90.0
FORCE_S = 160.0  # B: the valve held open by hand this long: its full stroke and more
# B (W58): the plugin's own valve this wide before it is forced open, so that its loop has
# something to close as the water gets too hot: in the simulator some 7 minutes after control began.
FORCED_FROM_PCT = 25.0
# MV4 on B (W60). The close belongs to the alarm: written at most ``SAME_STEP_S`` before the look
# that found it on — looks come every 5 s —, so a 0 % of the step before, the loop's own, never
# counts. Its repeats are this near ``CLOSE_REPEAT_S`` apart (a control step and a report).
REPEAT_SLACK_S = 20.0
# MV4 on B (W58, ``core.mixing``): from this far over its target the mixed water closes the valve
# in proportion. What the runner writes itself to hold the valve open.
CLOSE_IN_PROPORTION_K = 3.0
FORCED_PCT = 100.0
VALVE_RUN_S = 120.0  # the simulated valve's full stroke
# The sound valve: opened by hand to at least this before it closes; in the simulator the water is
# too hot some 80 s after the valve was opened, the alarm comes a minute later, and the valve is
# shut again 4 to 5 minutes after it was opened: watched for this long at most.
SOUND_OPENED_PCT = 50.0
SOUND_S = 600.0
# MV6: a target found before control above the circuit's maximum, put back at the maximum.
FOUND_ABOVE = 50.0
# MV9 (W58, ``core.mixing``): the power a valve's position goes with; hot water's limit holds once
# the boiler's water is this far above the setpoint; hot water is believed for so long and its
# tail, and the valve may stand so many times wider after; its largest opening a step, and the
# least change it writes; the quicker reopening after hot water, while the mixed water is so short.
WATER_SHARE_POWER = 0.6
HOT_WATER_RISE_K = 5.0
HOT_WATER_BELIEVED_S = 1200.0
HOT_WATER_TAIL_S = 120.0
HOT_WATER_WIDER = 1.5
VALVE_OPEN_STEP_PCT = 5.0
VALVE_MIN_CHANGE_PCT = 1.0
REOPEN_S = 600.0
REOPEN_SHORT_K = 1.0
# The simulator's flow in hot water, which it shows a minute after it began (``plant.py``: the
# diverter's change-over). Hot water begins as the floor warms up, its valve this much wider than
# that water allows: the loop still opens it then, so a plugin that opens it in hot water shows it
# before the limit holds the valve. In the simulator the valve is there after some 13 minutes.
DRAW_MIN = 35.0
DRAW_FLOW_C = 70.0
DRAW_WIDER_PCT = 10.0
DRAW_READY_S = 45 * 60.0
DRAW_LOOK_S = 10.0
# How MV9 judges: the plugin knows of the hot water this long after the look that found it on (a
# control step and a report); a position against its limit; shown positions' rounding; the readings
# that make the quicker reopening due, past its own bounds by this much, at two looks in a row.
DRAW_KNOWN_S = 15.0
LIMIT_TOLERANCE_PCT = 1.0
ROUNDING_PCT = 0.1
DUE_K = 0.2
IN_HOT_WATER = frozenset({"hot_water", "hot_water_limit"})
# MV7: the fixed target, its boiler water at least this plus the margin.
FIXED = 35.0
# Back to its curve: the slope and shift stored stay through the fixed target (I28.9: the page's).
CURVE_BACK = {"mixing_target": "curve"}


# --- what the scenarios read ------------------------------------------------------------------


def _number(value: Any) -> float | None:
    """A finite number shown — a state's text or an attribute —, else ``None``: unknown,
    unavailable, a truth value, NaN."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except TypeError, ValueError:
        return None
    return number if math.isfinite(number) else None


async def circuit(r: Run) -> dict[str, Any]:
    """The mixing circuit as Control state shows it (``mixing_circuits``); empty without one."""
    shown = await r.attr("control_state", "mixing_circuits") or []
    return dict(shown[0]) if shown else {}


async def need_circuit(r: Run) -> str:
    """The instance's drive (``target``: A, ``position``: B); not run without a mixing circuit."""
    found = await circuit(r)
    drive = found.get("drive")
    if drive not in DRIVE_ENTITY or await r.ha.state(MIXED_WATER) is None:
        raise NotRun(
            "no mixing circuit on this instance (Control state's mixing_circuits, "
            f"{MIXED_WATER}): deploy the stand-alone or entity configuration of this commit and "
            "set the instance up again (setup_instance.py)"
        )
    if await r.ha.state(DRIVE_ENTITY[str(drive)]) is None:
        raise NotRun(f"the simulator has no {DRIVE_ENTITY[str(drive)]} for drive {drive}")
    r.note(f"drive {drive} on {DRIVE_ENTITY[str(drive)]}")
    return str(drive)


async def mixed(r: Run) -> float | None:
    return _number(await r.s(MIXED_WATER))


async def water(r: Run) -> tuple[float | None, list[str]]:
    """The boiler's water control decided, and its reasons."""
    st = await r.st("control_state")
    return _number(st["attributes"].get("target")), list(st["attributes"].get("reasons") or [])


async def curve_now(r: Run) -> float | None:
    return _number(await r.s(CURVE_NOW))


def _targets(data: dict[str, Any]) -> list[str]:
    target = data.get("entity_id") or []
    return [target] if isinstance(target, str) else list(target)


def writes(r: Run, since: float, entity_id: str) -> list[float]:
    """Every value written to ``entity_id`` since ``since`` (``number.set_value``)."""
    return [value for _t, value in timed_writes(r, since, entity_id)]


def timed_writes(r: Run, since: float, entity_id: str) -> list[tuple[float, float]]:
    """``writes`` with when each came."""
    return [
        (t, float(data["value"]))
        for t, domain, service, data in r.ha.calls
        if t >= since and (domain, service) == ("number", "set_value")
        if entity_id in _targets(data) and _number(data.get("value")) is not None
    ]


def boiler_setpoints(r: Run, since: float) -> list[float]:
    """The boiler's setpoints written since ``since``: the gateway's, or the entity path's."""
    sent = [float(v) for _k, v in r.cmds(since, "setpoint") if _number(v) is not None]
    return sent or writes(r, since, BOILER_SETPOINT)


async def lowest(r: Run, drive: str) -> float:
    """What a safety close writes: A, the controller's own lowest (its ``min``); B, 0 %."""
    if drive != "target":
        return 0.0
    shown = _number(await r.attr(DRIVE_ENTITY[drive], "min"))
    return 10.0 if shown is None else shown


async def closed_causes(r: Run, since: float) -> list[str]:
    """The causes of the valve's safety closes the plugin's journal told since ``since``."""
    d = await r.ha.ws_cmd({"type": f"{PLUGIN}/journal", "since": since - 5})
    return [
        str(entry.get("cause"))
        for entry in (d or {}).get("entries", [])
        if entry.get("kind") == "mixing_closed"
    ]


async def rooms(r: Run, calling: Iterable[str]) -> None:
    """The rooms in ``calling`` calling (3 K below their setpoints); the others satisfied."""
    wanted = set(calling)
    for zone, target in ZONES:
        entity_id = f"climate.{zone}"
        if zone in wanted:
            await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
            await r.ha.call("climate", "set_temperature", entity_id=entity_id, temperature=target)
        else:
            await r.ha.call(
                "climate", "set_temperature", entity_id=entity_id, temperature=SATISFIED
            )


ALL = [zone for zone, _t in ZONES]
FLOOR_ONLY = [MIXING_ZONE]


async def calling(r: Run) -> list[str]:
    return list(await r.attr("demand_count", "calling_zones") or [])


async def until(
    r: Run, predicate: Callable[[], Awaitable[bool]], within: float, poll: float = 10.0
) -> float | None:
    return await r.ha.until(predicate, within, poll)


async def regulating(r: Run) -> bool:
    """Control heats, its water past the ramp, and the valve's drive regulates."""
    st = await r.st("control_state")
    reasons = st["attributes"].get("reasons") or []
    return (
        st["state"] == "heating"
        and "ramp" not in reasons
        and (await circuit(r)).get("state") == "regulating"
    )


def _is_calling(zone: str, listed: Iterable[str]) -> bool:
    return any(item in (zone, f"climate.{zone}") for item in listed)


async def duties(r: Run, zones: Iterable[str]) -> dict[str, tuple[float | None, str | None]]:
    """Each room's duty as VT's climate shows it (``on_percent``, 0–1; ``None`` where it shows
    none) and its valve's state."""
    shown: dict[str, tuple[float | None, str | None]] = {}
    for zone in zones:
        attributes = (await r.ha.state(f"climate.{zone}") or {}).get("attributes") or {}
        shown[zone] = (
            _number(attributes.get("on_percent")),
            await r.s(f"switch.boiler_sim_{zone}_valve"),
        )
    return shown


async def full_duty(r: Run, zones: Iterable[str]) -> float | None:
    """L52: the seconds until VT runs every room in ``zones`` at full duty through a cycle start —
    its duty at least ``FULL_DUTY`` (where its climate shows one) and its valve on for
    ``VALVE_ON_S`` in a row —; ``None`` if it does not within ``FULL_DUTY_WAIT_S``."""
    wanted = list(zones)
    on_since: dict[str, float] = {}

    async def ready() -> bool:
        now = time.time()
        for zone, (duty, valve) in (await duties(r, wanted)).items():
            if valve == "on" and (duty is None or duty >= FULL_DUTY):
                on_since.setdefault(zone, now)
            else:
                on_since.pop(zone, None)
        return all(now - on_since.get(zone, now) >= VALVE_ON_S for zone in wanted)

    return await until(r, ready, FULL_DUTY_WAIT_S, 5.0)


async def control_on(r: Run, zones: Iterable[str]) -> None:
    """``zones`` calling, then control on. It goes on only once no other room calls: a room calling
    at its first step would claim the boiler's water for the radiators' curve for the hold's 15
    minutes."""
    wanted = list(zones)
    await rooms(r, wanted)
    others = [zone for zone, _t in ZONES if zone not in wanted]

    async def others_quiet() -> bool:
        listed = await calling(r)
        return not any(_is_calling(zone, listed) for zone in others)

    if await until(r, others_quiet, 600, 10.0) is None:
        raise AssertionError(f"the other rooms kept calling: {await calling(r)}")
    took_vt = await full_duty(r, wanted)
    if took_vt is None:
        raise AssertionError(
            f"VT never ran the calling rooms at full duty: {await duties(r, wanted)}"
        )
    r.note(f"VT at full duty, the valves on {VALVE_ON_S:g} s, after {round(took_vt)} s")
    await r.switch(True)


async def start_heating(r: Run, zones: Iterable[str]) -> float:
    """``zones`` calling, control on (``control_on``), until it heats past the ramp with the valve
    regulating."""
    await control_on(r, zones)
    took = await until(r, lambda: regulating(r), SETTLE_S, 30.0)
    st = await r.st("control_state")
    if took is None:
        raise AssertionError(
            f"control never heated with the valve regulating: {st['state']} "
            f"{st['attributes'].get('reasons')} {await circuit(r)}"
        )
    r.note(f"heating, the valve regulating after {round(took)} s")
    return took


async def mixed_at_target(r: Run, what: str) -> None:
    """The mixed water reaches the circuit's target within ``AT_TARGET_K`` and stays within
    ``HELD_K`` of it for ``HELD_S``."""

    async def near() -> bool:
        target, now = _number((await circuit(r)).get("target")), await mixed(r)
        return target is not None and now is not None and abs(now - target) <= AT_TARGET_K

    reached = await until(r, near, REACH_S, 30.0)
    target = _number((await circuit(r)).get("target"))
    r.check(
        reached is not None,
        f"{what}: the mixed water at its target {target} within {AT_TARGET_K} K "
        f"({reached and round(reached)} s): {await mixed(r)}",
    )
    if reached is None:
        return
    # L52: judged only while the boiler heats — between VT's cycles it lets go, and the mixed
    # water then stands or cools; the boiler must heat through most of the window. L54 (J4 on
    # qas f2aec5b): and only while heat flows — in a pause of the burner's own (its switching
    # difference) the boiler's water falls, and a controller fed it (drive A) mixes less.
    seen: list[float] = []
    heated = 0
    looks = int(HELD_S // 30)
    for _ in range(looks):
        await r.ha.wait(30)
        now = await mixed(r)
        if await r.s("control_state") != "heating":
            continue
        heated += 1
        if now is not None and await heat_flows(r) is not False:
            seen.append(now)
    target = _number((await circuit(r)).get("target"))
    r.check(
        heated >= HEATED_SHARE * looks,
        f"{what}: the boiler heated through the window: {heated} of {looks} looks",
    )
    r.check(
        len(seen) >= BURNING_LOOKS,
        f"{what}: the burner burning at {len(seen)} of the {heated} looks while heating, at least "
        f"{BURNING_LOOKS}",
    )
    r.check(
        len(seen) >= BURNING_LOOKS
        and target is not None
        and all(abs(v - target) <= HELD_K for v in seen),
        f"{what}: held within {HELD_K} K of {target} for {HELD_S:g} s: "
        f"{min(seen, default=None)}–{max(seen, default=None)}",
    )


async def check_drive(r: Run, drive: str) -> None:
    """What the drive shows while it regulates: A, the controller's target the circuit's (on its
    step); B, the valve neither shut nor fully open."""
    found = await circuit(r)
    target = _number(found.get("target"))
    if drive == "target":
        shown = _number(await r.s(DRIVE_ENTITY[drive]))
        r.check(
            shown is not None and target is not None and abs(shown - target) <= WRITTEN_K,
            f"the controller's target {shown}, the circuit's {target}",
        )
    else:
        position = _number(await r.s(VALVE_POSITION))
        r.check(
            position is not None and 0.0 < position < 100.0,
            f"the valve between shut and fully open: {position} %",
        )


async def no_mixing_alarm(r: Run) -> None:
    on = [a for a in await r.alarms_on() if a in (ALARM_TOO_HOT, ALARM_LOST, ALARM_NOT_CLOSING)]
    r.check(on == [], f"no mixing alarm: {on}")


async def switch_off(r: Run) -> None:
    if await r.s("control") == "on":
        await r.switch(False)
        await r.ha.wait(10)


# --- the scenarios ----------------------------------------------------------------------------


async def MV1(r: Run):
    """I28.6: both circuits calling — the boiler's water at the radiators' curve (the highest
    claim), the floor's mixed water at its own curve's target, the drive regulating, no alarm"""
    drive = await need_circuit(r)
    try:
        await start_heating(r, ALL)
        target, reasons = await water(r)
        curve = await curve_now(r)
        floor = _number((await circuit(r)).get("target"))
        r.check(
            target is not None and curve is not None and abs(target - curve) <= ROUNDING_K,
            f"the boiler's water at the radiators' curve: {target}, the curve {curve} {reasons}",
        )
        r.check(
            "mixing_only" not in reasons
            and floor is not None
            and target is not None
            and floor + EXCESS_K < target,
            f"above the floor's need: the floor's target {floor} + {EXCESS_K:g} K",
        )
        await mixed_at_target(r, "the floor")
        await check_drive(r, drive)
        await no_mixing_alarm(r)
    finally:
        await switch_off(r)


async def MV2(r: Run):
    """I28.6: only the floor calling — the boiler's water at the floor's target plus the 5-K
    excess (reason mixing_only), cooler than the radiators' curve, written so; the mixed water at
    its target"""
    await need_circuit(r)
    try:
        t = time.time()
        await start_heating(r, FLOOR_ONLY)
        await floor_only_water(r, t)
        await mixed_at_target(r, "the floor alone")
        await no_mixing_alarm(r)
    finally:
        await switch_off(r)


async def floor_only_water(r: Run, since: float) -> None:
    target, reasons = await water(r)
    floor = _number((await circuit(r)).get("target"))
    curve = await curve_now(r)
    need = None if floor is None else floor + EXCESS_K
    r.check(
        "mixing_only" in reasons
        and target is not None
        and need is not None
        and abs(target - need) <= ROUNDING_K,
        f"the boiler's water at the floor's need: {target}, the floor's target {floor} + "
        f"{EXCESS_K:g} K {reasons}",
    )
    r.check(
        target is not None and curve is not None and target < curve,
        f"cooler than the radiators' curve: {target} < {curve}",
    )
    sent = boiler_setpoints(r, since)
    r.check(
        bool(sent) and target is not None and abs(sent[-1] - target) <= WRITTEN_K,
        f"written so: the last setpoint {sent[-1:]}",
    )


def x_position(
    position: float, flow: float, *, target: float, previous: float, new: float
) -> float:
    """W58: where the plugin closes a valve standing at ``position`` as the boiler's setpoint steps
    up from ``previous`` to ``new``, %: by how far the boiler's measured ``flow`` and the new
    setpoint lie above the circuit's assumed return; never wider than it stands."""
    return_ = target - X_RETURN_BELOW_K
    least = target + X_WATER_ABOVE_K
    counted = max(min(flow, previous + X_FLOW_RISE_K), least)
    return min(position, position * (counted - return_) / (max(new, least) - return_))


@dataclass(frozen=True, slots=True)
class Look:
    """What the plugin reads of the circuit, as the runner saw it: the valve's position (%), the
    boiler's flow and the mixed water (°C); ``at``: once all were read, so a look before a write
    holds nothing of it."""

    at: float
    position: float | None
    flow: float | None
    mixed: float | None


async def look(r: Run) -> Look:
    position = _number(await r.s(DRIVE_ENTITY["position"]))
    flow, mixed_water = _number(await r.s(BOILER_FLOW)), await mixed(r)
    return Look(time.time(), position, flow, mixed_water)


async def step_ahead(r: Run) -> tuple[float, float]:
    """The setpoint now and the one a radiator room's call steps to; not run where that is no rise
    the plugin closes the valve for."""
    now, curve = (await water(r))[0], await curve_now(r)
    new = None if curve is None else curve - JOIN_BELOW_K
    if now is None or new is None or new - now < X_MIN_RISE_K:
        raise NotRun(
            f"the bedroom's call would step the water from {now} to {new}, less than the "
            f"{X_MIN_RISE_K:g} K the valve is closed for: check the outdoor temperature control "
            "uses (+3 °C) and both curves"
        )
    return now, new


async def ready_for_step(r: Run) -> None:
    """W58: the floor alone heats, its mixed water at its target for ``STEP_STEADY_S`` and the
    boiler's flow below ``STEP_FLOW_C``, warmer than the mixed water: only then does the valve's
    position tell anything, and has the plugin something to close it for."""
    steady: float | None = None

    async def ready() -> bool:
        nonlocal steady
        seen, target = await look(r), _number((await circuit(r)).get("target"))
        near = (
            await regulating(r)
            and target is not None
            and seen.mixed is not None
            and abs(seen.mixed - target) <= STEP_NEAR_K
        )
        if not near:
            steady = None
            return False
        steady = seen.at if steady is None else steady
        return (
            seen.at - steady >= STEP_STEADY_S
            and seen.flow is not None
            and seen.mixed <= seen.flow < STEP_FLOW_C
        )

    took = await until(r, ready, STEP_READY_S, 10.0)
    seen, shown = await look(r), await circuit(r)
    said = (
        f"the mixed water {seen.mixed}, its target {shown.get('target')}; the boiler's flow "
        f"{seen.flow}; the valve {seen.position} %, {shown.get('state')}"
    )
    if took is None:
        raise AssertionError(
            f"the bedroom never called: within {STEP_READY_S / 60:g} min the mixed water was not "
            f"within {STEP_NEAR_K} K of its target for {STEP_STEADY_S:g} s with the boiler's flow "
            f"below {STEP_FLOW_C:g} °C: {said}"
        )
    r.note(f"ready for the bedroom's call after {round(took)} s: {said}")


def takes_no_step(seen: Look, new: float) -> bool:
    """Whether the plugin rightly follows the ramp to ``new`` with these readings: the boiler's
    flow too near it, or cooler than the mixed water it should feed."""
    if seen.flow is None:
        return False
    cooler = seen.mixed is not None and seen.flow < seen.mixed - X_FLOW_MARGIN_K
    return seen.flow >= new - X_FLOW_MARGIN_K or cooler


async def steps_up(r: Run, called: float, previous: float, new: float) -> None:
    """W58: the bedroom calls beside the floor, whose valve takes a position: the setpoint written
    is near the curve within two steps of the call, as WC3 checks it, and in that very step the
    valve is closed to X, worked out from the readings just before it, and stands there for its
    two minutes. Not run where the boiler's flow left its place before the call reached control."""
    target = _number((await circuit(r)).get("target"))
    looks: list[Look] = [await look(r)]

    async def joined() -> bool:
        looks.append(await look(r))
        return "mixing_only" not in (await water(r))[1]

    async def risen() -> bool:
        looks.append(await look(r))
        sent = boiler_setpoints(r, called)
        return bool(sent) and sent[-1] >= new - WRITTEN_K

    if await until(r, joined, SETTLE_S, 2.0) is None:
        raise AssertionError(f"the radiators' water was never asked for: {await water(r)}")
    asked = list(looks)  # up to the control step that took the call, or a moment after it
    took = await until(r, risen, 2 * STEP_S, 2.0)
    sent = timed_writes(r, called, BOILER_SETPOINT)
    at = next((t for t, value in sent if value > previous + WRITTEN_K), None)
    # Only what was seen before the step: the boiler's flow leaps with its new setpoint at once.
    before = [s for s in asked if at is None or s.at < at]
    # Without a step the readings on both sides of the decision count: nothing leapt.
    unfit = [s for s in before[-1 if took is not None else -2 :] if takes_no_step(s, new)]
    if unfit:
        raise NotRun(
            f"the boiler's flow left its place before the call reached control: {unfit[-1]}, the "
            f"new setpoint {new:.1f}: the plugin steps only with the flow more than "
            f"{X_FLOW_MARGIN_K:g} K below it and at most {X_FLOW_MARGIN_K:g} K below the mixed "
            f"water; written {[value for _t, value in sent]}"
        )
    r.check(
        took is not None,
        f"the setpoint rises at once: written {boiler_setpoints(r, called)}, the curve "
        f"{await curve_now(r)} ({took and round(took)} s after the call reached control)",
    )
    moves = timed_writes(r, called, DRIVE_ENTITY["position"])
    written = [v for t, v in moves if at is not None and 0.0 <= t - at <= SAME_STEP_S]
    seen = before[-1] if before else None
    stood, flow = (None, None) if seen is None else (seen.position, seen.flow)
    if at is None or stood is None or flow is None or target is None:
        r.check(False, f"the valve closed in the setpoint's step: no step seen: {sent}, {seen}")
        return
    wanted = x_position(stood, flow, target=target, previous=previous, new=new)
    closed = r.check(
        bool(written) and written[-1] < stood and abs(written[-1] - wanted) <= X_TOLERANCE_PCT,
        f"the valve closed in the setpoint's step: written {written}, from {stood} % to "
        f"{wanted:.1f} % ± {X_TOLERANCE_PCT:g} by the boiler's flow {flow}, the step {previous} → "
        f"{new:.1f} and the circuit's target {target}",
    )
    if not closed:
        return  # no place to stand at
    await r.ha.wait(max(0.0, at + STILL_S + 1.0 - time.time()))
    moved = [
        (round(t - at), v)
        for t, v in timed_writes(r, at, DRIVE_ENTITY["position"])
        if SAME_STEP_S < t - at <= STILL_S
    ]
    r.check(moved == [], f"the valve stands there for its two minutes: written after {moved}")


async def MV3(r: Run):
    """W32: the hold — the floor alone calling (mixing_only), a radiator room calls briefly:
    the water rises to the radiators' curve at once and stays there, never mixing_only, for 10 of
    the hold's 15 minutes after the room's last call; then it falls back to the floor's need,
    not before the 15 minutes. W58, a valve that takes a position: the room calls once the mixed
    water is at its target and the boiler's flow under 36 °C; the setpoint is near the curve
    within two minutes of the call, the valve closed in that step to the position for the new
    water and left there for two minutes, and the mixed water at its target after, with no
    alarm"""
    drive = await need_circuit(r)
    bedroom = "zone_bedroom"
    target = dict(ZONES)[bedroom]
    try:
        await start_heating(r, FLOOR_ONLY)

        async def floor_only() -> bool:
            return "mixing_only" in (await water(r))[1]

        if await until(r, floor_only, 600, 30.0) is None:
            raise AssertionError(f"the floor alone never set the water: {await water(r)}")
        by_position = drive == "position"
        if by_position:
            await step_ahead(r)
            await ready_for_step(r)
            previous, new = await step_ahead(r)
        called = time.time()
        await r.sim("set_room_temperature", zone=bedroom, temperature=target - 3.0)
        await r.ha.call(
            "climate", "set_temperature", entity_id=f"climate.{bedroom}", temperature=target
        )
        if by_position:
            await steps_up(r, called, previous, new)

        async def at_curve() -> bool:
            shown, reasons = await water(r)
            curve = await curve_now(r)
            return (
                "mixing_only" not in reasons
                and "ramp" not in reasons
                and shown is not None
                and curve is not None
                and shown >= curve - ROUNDING_K
            )

        rose = await until(r, at_curve, 900, 15.0)
        r.check(
            rose is not None,
            f"the bedroom's call raises the water to the radiators' curve "
            f"({rose and round(rose)} s): {await water(r)}, the curve {await curve_now(r)}",
        )
        if by_position:
            await mixed_at_target(r, "the floor beside the bedroom")
            await no_mixing_alarm(r)
        await r.ha.call(
            "climate", "set_temperature", entity_id=f"climate.{bedroom}", temperature=SATISFIED
        )

        async def bedroom_quiet() -> bool:
            return not _is_calling(bedroom, await calling(r))

        if await until(r, bedroom_quiet, 600, 10.0) is None:
            raise AssertionError(f"the bedroom kept calling: {await calling(r)}")
        ended = time.time()
        r.note(f"the bedroom's last call ended; calling {await calling(r)}")
        dropped: list[str] = []
        while time.time() - ended < HOLD_S - 300:
            await r.ha.wait(60)
            if not await at_curve():
                dropped.append(f"{round(time.time() - ended)} s: {await water(r)}")
        r.check(
            dropped == [],
            f"held at the radiators' curve for {(HOLD_S - 300) / 60:g} min: {dropped[:3]}",
        )
        fell = await until(r, floor_only, 1200 + 600, 30.0)
        after = time.time() - ended
        r.check(
            fell is not None and after >= HOLD_S - STEP_S,
            f"back to the floor's need once the hold ended: {round(after)} s after the "
            f"bedroom's last call (the hold {HOLD_S:g} s): {await water(r)}",
        )
    finally:
        await switch_off(r)


async def _hot(r: Run) -> bool:
    now = await mixed(r)
    return now is not None and now > MIXING_MAX + OVERHEAT_K


class Watch:
    """MV4's look every few seconds: when the mixed water's last unbroken stretch above the
    circuit's maximum + 2 K began (L52), when each alarm first came on, when the too-hot one first
    went off again, the drive as the first close found it, and the boiler's water after the second
    stage. W58: when the mixed water was first seen ``CLOSE_IN_PROPORTION_K`` over its target
    before the alarm, and the rules the drive showed from then until it."""

    def __init__(self, r: Run) -> None:
        self.r = r
        self.hot_at: float | None = None
        self.over_at: float | None = None
        self.rules: list[str] = []
        self.on: dict[str, float] = {}
        self.cooled_at: float | None = None
        self.at_close: dict[str, Any] = {}
        self.after_cap: list[float | None] = []

    async def look(self) -> None:
        r, now = self.r, time.time()
        # L52: the trip is timed from the start of the last unbroken stretch above the limit
        # before the close — a stretch broken by VT's off part starts again — not the first pass.
        if ALARM_TOO_HOT not in self.on:
            if await _hot(r):
                if self.hot_at is None:
                    self.hot_at = now
            else:
                self.hot_at = None
        for key in (ALARM_TOO_HOT, ALARM_NOT_CLOSING):
            if key not in self.on and await r.s(key) == "on":
                self.on[key] = now
        if ALARM_TOO_HOT not in self.on:
            await self._look_over(now)
        too_hot_was_on = ALARM_TOO_HOT in self.on and self.cooled_at is None
        if too_hot_was_on and await r.s(ALARM_TOO_HOT) == "off":
            self.cooled_at = now
        if ALARM_TOO_HOT in self.on and not self.at_close:
            self.at_close = await circuit(r)
        if ALARM_NOT_CLOSING in self.on:
            self.after_cap.append((await water(r))[0])

    async def _look_over(self, now: float) -> None:
        shown, mixed_water = await circuit(self.r), await mixed(self.r)
        target = _number(shown.get("target"))
        far = None if target is None else min(target, MIXING_MAX) + CLOSE_IN_PROPORTION_K
        if self.over_at is None and None not in (far, mixed_water) and mixed_water > far:
            self.over_at = now
        if self.over_at is not None and shown.get("rule") not in (None, *self.rules[-1:]):
            self.rules.append(str(shown.get("rule")))

    def capped_long_enough(self) -> bool:
        since = self.on.get(ALARM_NOT_CLOSING)
        return since is not None and time.time() - since > 2 * STEP_S


async def _opened_by_the_loop(r: Run) -> None:
    """W58, B: the plugin's own loop has opened the valve ``FORCED_FROM_PCT`` or more: only then do
    its writes tell anything once the valve is forced open."""

    async def opened() -> bool:
        return (_number((await circuit(r)).get("command")) or 0.0) >= FORCED_FROM_PCT

    took = await until(r, opened, REACH_S, 15.0)
    if took is None:
        raise AssertionError(
            f"the plugin never opened its valve to {FORCED_FROM_PCT:g} %: {await circuit(r)}"
        )
    r.note(f"the plugin's own valve opened to {FORCED_FROM_PCT:g} % after {round(took)} s more")


async def _force_open(r: Run, drive: str, watch: Watch) -> float:
    """The valve opened against the plugin: A, the controller's target written at its highest
    and its targets ignored from then on; B, the valve written fully open by hand for its full
    stroke — the plugin's own writes overtaken, ``watch`` looking meanwhile —, then stuck. When
    the fault began."""
    entity = DRIVE_ENTITY[drive]
    t = time.time()
    if drive == "target":
        highest = _number(await r.attr(entity, "max")) or 55.0
        await r.ha.call("number", "set_value", entity_id=entity, value=highest)
        await r.sim("ignore_mixing_target", enabled=True)
        kept = await r.attr(entity, "target_in_force")
        r.note(f"the controller's target {highest} °C, ignored from now on (in force: {kept})")
        return t
    while time.time() - t < FORCE_S:
        await r.ha.call("number", "set_value", entity_id=entity, value=FORCED_PCT)
        await r.ha.wait(5)
        await watch.look()
    await r.sim("stick_mixing_valve", stuck=True)
    position = _number(await r.s(VALVE_POSITION))
    r.check(
        position is not None and position >= OPENED_PCT,
        f"the valve opened by hand and stuck at {position} %",
    )
    return t


async def _release(r: Run, drive: str) -> None:
    if drive == "target":
        await r.sim("ignore_mixing_target", enabled=False)
    await r.sim("stick_mixing_valve", stuck=False)


def _within(delay: float | None, expected: float, slack: float) -> bool:
    """A delay as the plugin's: not shorter than ``expected`` by more than a look and a report,
    nor longer by more than ``slack``."""
    return delay is not None and expected - 15.0 <= delay <= expected + slack


def closes_after(r: Run, watch: Watch) -> list[float]:
    """W60, B: when 0 % was written once the mixed water was too hot — from the control step the
    too-hot alarm came on in until it first went off."""
    alarm = watch.on.get(ALARM_TOO_HOT)
    if alarm is None:
        return []
    ended = math.inf if watch.cooled_at is None else watch.cooled_at
    return [
        t
        for t, value in timed_writes(r, alarm - SAME_STEP_S, DRIVE_ENTITY["position"])
        if value == 0.0 and t <= ended
    ]


def repeat_gaps(closes: list[float], end: float) -> list[float]:
    """The times between the closes, s, and from the last to ``end`` where that is over a repeat's
    time: one that never came. None where there was no close."""
    if not closes:
        return []
    gaps = [b - a for a, b in itertools.pairwise(closes)]
    rest = end - closes[-1]
    return [*gaps, rest] if rest > CLOSE_REPEAT_S + REPEAT_SLACK_S else gaps


def own_writes_over(r: Run, watch: Watch) -> list[float]:
    """W58, B: what the plugin wrote from the first look at the mixed water far over its target
    until the too-hot alarm, after what it had written last before. The runner's own
    ``FORCED_PCT``, written to the same entity, is left out. None without that look."""
    if watch.over_at is None:
        return []
    end = watch.on.get(ALARM_TOO_HOT, math.inf)
    own = [
        (t, value)
        for t, value in timed_writes(r, 0.0, DRIVE_ENTITY["position"])
        if value != FORCED_PCT and t <= end
    ]
    before = [value for t, value in own if t < watch.over_at]
    return before[-1:] + [value for t, value in own if t >= watch.over_at]


def _boiler_hot(r: Run) -> Callable[[], Awaitable[bool]]:
    async def hot() -> bool:
        target, reasons = await water(r)
        return target is not None and target >= HOT_ENOUGH and "ramp" not in reasons

    return hot


def _calm(r: Run) -> Callable[[], Awaitable[bool]]:
    async def calm() -> bool:
        now = await mixed(r)
        return (
            now is not None
            and now <= MIXING_MAX
            and await r.s(ALARM_TOO_HOT) == "off"
            and await r.s(ALARM_NOT_CLOSING) == "off"
        )

    return calm


async def _sound_valve(r: Run) -> None:
    """MV4's first part, B (W60): a sound valve whose last written position is 0 % — its circuit
    calls for nothing, the bedroom and the bath heat with hot water — is opened once by hand. The
    simulator's floor pump turns with the boiler's, so the mixed water runs too hot all the same:
    closed for safety, and it closes. The valve put back closed whatever happened."""
    entity = DRIVE_ENTITY["position"]
    await control_on(r, [zone for zone in ALL if zone != MIXING_ZONE])
    boiler_hot = _boiler_hot(r)

    async def closed_and_hot() -> bool:
        found, flow = await circuit(r), _number(await r.s(BOILER_FLOW))
        return (
            found.get("state") == "idle"
            and _number(found.get("command")) == 0.0
            and await _valve_at(r, 0.0)
            and flow is not None
            and flow >= HOT_ENOUGH
            and await boiler_hot()
        )

    if await until(r, closed_and_hot, SETTLE_S, 30.0) is None:
        raise AssertionError(
            f"never the floor's valve closed beside hot water: {await circuit(r)}, the valve at "
            f"{await r.s(VALVE_POSITION)} %, the water {await water(r)}, {await r.s(BOILER_FLOW)}"
        )
    watch, calm = Watch(r), _calm(r)
    widest, shut_at = 0.0, None
    waters: list[float] = []
    try:
        began = time.time()
        await r.ha.call("number", "set_value", entity_id=entity, value=FORCED_PCT)
        r.note("the floor's valve, written closed before, opened once by hand")
        while time.time() - began < SOUND_S:
            await r.ha.wait(5)
            await watch.look()
            position = _number(await r.s(VALVE_POSITION))
            widest = max(widest, position or 0.0)
            if ALARM_TOO_HOT not in watch.on:
                continue
            target = (await water(r))[0]
            waters += [] if target is None else [target]
            if shut_at is None and position is not None and position <= 0.5:
                shut_at = time.time()
            if shut_at is not None and await calm():
                break
        hot_at, alarm = watch.hot_at, watch.on.get(ALARM_TOO_HOT)
        r.check(
            hot_at is not None and widest >= SOUND_OPENED_PCT,
            f"a sound valve opened by hand to {widest} %, the mixed water past "
            f"{MIXING_MAX + OVERHEAT_K:g} °C",
        )
        trip = None if hot_at is None or alarm is None else alarm - hot_at
        r.check(
            _within(trip, OVERHEAT_S, STEP_S),
            f"a sound valve's alarm about {OVERHEAT_S:g} s after the limit: "
            f"{trip and round(trip)} s",
        )
        closes = closes_after(r, watch)
        r.check(
            bool(closes),
            f"a sound valve told to close once the water was too hot: 0 % written {len(closes)} "
            f"times, all writes {writes(r, began, entity)[-4:]}",
        )
        shut = None if shut_at is None or alarm is None else shut_at - alarm
        r.check(
            shut is not None and shut <= VALVE_RUN_S + STEP_S,
            f"a sound valve shut within its run: {shut and round(shut)} s after the alarm, at "
            f"{await r.s(VALVE_POSITION)} %",
        )
        r.check(
            await calm(),
            f"the mixed water back under {MIXING_MAX:g} °C, no alarm: {await mixed(r)} after "
            f"{round(time.time() - began)} s",
        )
        r.check(
            ALARM_NOT_CLOSING not in watch.on
            and bool(waters)
            and min(waters) > MIXING_MAX + ROUNDING_K,
            f"no second stage for a valve that closes: the boiler's water at least "
            f"{min(waters, default=None)}",
        )
    finally:
        if not await _valve_at(r, 0.0):
            await r.ha.call("number", "set_value", entity_id=entity, value=0.0)
            await until(r, calm, 900, 15.0)


async def MV4(r: Run):
    """I28.4: the mixed water too hot, at −15 °C outdoors. B first (W60), a sound valve: the
    bedroom and the bath calling, the floor's valve already written closed, then opened once by
    hand — the alarm about 60 s after the water passes the limit, 0 % written then, the valve shut,
    the water back under the maximum, no second stage. Then both drives: both circuits calling, the
    controller's target held at its highest (A) or the valve stuck open (B): about 60 s after the
    mixed water passes the circuit's maximum + 2 K the valve is closed (A: the controller's
    lowest written; B: 0 %, written once the water is too hot and again about every minute while
    it is; W58: from the mixed water 3 K over its target until then the plugin's own writes only
    fall), alarm_mixed_water_too_hot on, journaled; still hot 180 s after the close,
    alarm_mixing_valve_not_closing on and the boiler's water capped at the circuit's maximum; the
    fault ended, the mixed water back and both alarms off"""
    drive = await need_circuit(r)
    try:
        await r.sim("set_outdoor", temperature=COLD)
        if drive == "position":
            await _sound_valve(r)
        await start_heating(r, ALL)
        if await until(r, _boiler_hot(r), SETTLE_S, 30.0) is None:
            raise AssertionError(f"the boiler's water never hot enough: {await water(r)}")
        if drive == "position":
            await _opened_by_the_loop(r)
        watch = Watch(r)
        began = await _force_open(r, drive, watch)
        deadline = time.time() + 900
        while time.time() < deadline and not watch.capped_long_enough():
            await watch.look()
            await r.ha.wait(5)
        ended = watch.cooled_at or time.time()
        hot_at, on = watch.hot_at, watch.on
        r.check(hot_at is not None, f"the mixed water past {MIXING_MAX + OVERHEAT_K:g} °C")
        trip = None if hot_at is None or ALARM_TOO_HOT not in on else on[ALARM_TOO_HOT] - hot_at
        r.check(
            _within(trip, OVERHEAT_S, STEP_S),
            f"closed about {OVERHEAT_S:g} s after it passed the limit: the alarm after "
            f"{trip and round(trip)} s",
        )
        found = watch.at_close
        r.check(
            found.get("state") == "safety" and found.get("safety") == "too_hot",
            f"the drive closed for safety: {found.get('state')} {found.get('safety')}",
        )
        if drive == "position":
            own = own_writes_over(r, watch)
            r.check(
                len(own) > 1
                and own[-1] < own[0]
                and all(b <= a for a, b in itertools.pairwise(own))
                and "proportion" in watch.rules,
                f"the plugin's own writes only fall from {CLOSE_IN_PROPORTION_K:g} K over the "
                f"target until the alarm: {[round(v, 1) for v in own]} %, its rule {watch.rules}",
            )
            closes = closes_after(r, watch)
            r.check(bool(closes), f"0 % written once the water was too hot: {len(closes)} times")
            gaps = repeat_gaps(closes, ended)
            r.check(
                bool(gaps) and all(abs(g - CLOSE_REPEAT_S) <= REPEAT_SLACK_S for g in gaps),
                f"0 % written again about every {CLOSE_REPEAT_S:g} s while it was too hot: "
                f"{[round(g) for g in gaps]} s apart",
            )
        else:
            lowest_value = await lowest(r, drive)
            sent = writes(r, began, DRIVE_ENTITY[drive])
            r.check(lowest_value in sent, f"the close written ({lowest_value}): {sent[-4:]}")
        causes = await closed_causes(r, began)
        r.check("too_hot" in causes, f"journaled: {causes}")
        stuck = (
            None
            if ALARM_TOO_HOT not in on or ALARM_NOT_CLOSING not in on
            else on[ALARM_NOT_CLOSING] - on[ALARM_TOO_HOT]
        )
        r.check(
            _within(stuck, STUCK_S, STEP_S),
            f"the valve not closing {stuck and round(stuck)} s after the close",
        )
        capped = [t for t in watch.after_cap if t is not None]
        r.check(
            bool(capped) and min(capped) <= MIXING_MAX + 0.05,
            f"the boiler's water capped at the circuit's maximum {MIXING_MAX:g}: "
            f"{min(capped, default=None)}",
        )
        await _release(r, drive)
        back = await until(r, _calm(r), 900, 15.0)
        r.check(
            back is not None,
            f"the fault ended: the mixed water {await mixed(r)} and both alarms off "
            f"({back and round(back)} s)",
        )
    finally:
        with contextlib.suppress(Exception):
            await _release(r, drive)
        await switch_off(r)
        await r.sim("set_outdoor", temperature=3.0)
        # The curve's outdoor mean, which the cold half hour lowered, starts again at +3 °C.
        await forget_control_memory(r)


async def MV5(r: Run):
    """I28.4: the mixed water's sensor lost (fail_signal mixed_water) — the valve closed at once
    (A: the controller's lowest; B: 0 %; written after the loss, W60), alarm_mixed_sensor_lost on,
    journaled, the radiators still heated; the sensor back, the alarm off and the drive regulating
    again"""
    drive = await need_circuit(r)
    try:
        await start_heating(r, ALL)
        t = time.time()
        await r.sim("fail_signal", signal="mixed_water", failed=True)

        async def lost() -> bool:
            return await r.s(ALARM_LOST) == "on"

        took = await until(r, lost, STEP_S, 2.0)
        r.check(took is not None, f"the alarm at once: after {took and round(took)} s")
        found = await circuit(r)
        r.check(
            found.get("state") == "safety" and found.get("safety") == "sensor_lost",
            f"the drive closed for safety: {found.get('state')} {found.get('safety')}",
        )
        lowest_value = await lowest(r, drive)
        command = _number(found.get("command"))
        r.check(command == lowest_value, f"closed: its command {command}, {lowest_value} asked")
        sent = writes(r, t, DRIVE_ENTITY[drive])
        r.check(lowest_value in sent, f"the close written after the loss: {sent}")
        if drive == "position":
            shut = await until(r, lambda: _valve_at(r, 0.0), 150, 5.0)
            r.check(shut is not None, f"the valve shut: {await r.s(VALVE_POSITION)} %")
        r.check(
            "sensor_lost" in await closed_causes(r, t), f"journaled: {await closed_causes(r, t)}"
        )
        r.check(
            await r.s("control_state") == "heating",
            f"the radiators still heated: {await r.s('control_state')}",
        )
        await r.sim("fail_signal", signal="mixed_water", failed=False)

        async def back() -> bool:
            return (
                await r.s(ALARM_LOST) == "off" and (await circuit(r)).get("state") == "regulating"
            )

        again = await until(r, back, 3 * STEP_S, 5.0)
        r.check(
            again is not None, f"the sensor back: regulating, the alarm off: {await circuit(r)}"
        )
    finally:
        await r.sim("fail_signal", signal="mixed_water", failed=False)
        await switch_off(r)


async def _valve_at(r: Run, position: float) -> bool:
    now = _number(await r.s(VALVE_POSITION))
    return now is not None and abs(now - position) <= 0.5


async def MV6(r: Run):
    """I28.4: the hand-back — A: the controller's target found before control put back, capped
    at the circuit's maximum (found at 50 °C: 45 °C back; found at its base: the base back); B:
    the valve left closed, 0 % written and the valve shut"""
    drive = await need_circuit(r)
    entity = DRIVE_ENTITY[drive]
    base = _number(await r.s(entity))
    try:
        if drive == "target":
            for found in (FOUND_ABOVE, base):
                await r.ha.call("number", "set_value", entity_id=entity, value=found)
                await r.ha.wait(5)
                await _handed_back(r, drive, None if found is None else min(found, MIXING_MAX))
        else:
            await _handed_back(r, drive, 0.0)
    finally:
        await switch_off(r)
        if drive == "target" and base is not None and _number(await r.s(entity)) != base:
            await r.ha.call("number", "set_value", entity_id=entity, value=base)


async def _handed_back(r: Run, drive: str, expected: float | None) -> None:
    entity = DRIVE_ENTITY[drive]
    await start_heating(r, ALL)
    if drive == "position":

        async def opened() -> bool:
            return (_number((await circuit(r)).get("command")) or 0.0) > 0.0

        r.check(await until(r, opened, 600, 15.0) is not None, "the valve opened under control")
    t = time.time()
    await r.switch(False)
    await r.ha.wait(30)
    sent = writes(r, t, entity)
    r.check(
        expected is not None and sent[-1:] == [expected],
        f"the hand-back wrote {expected}: {sent}",
    )
    r.check(
        (await circuit(r)).get("state") == "off",
        f"the drive let go: {(await circuit(r)).get('state')}",
    )
    if drive == "position":
        shut = await until(r, lambda: _valve_at(r, 0.0), 150, 5.0)
        r.check(shut is not None, f"the valve left shut: {await r.s(VALVE_POSITION)} %")


async def _circuit_form(r: Run, changes: dict[str, Any]) -> dict[str, Any]:
    entry = await r.ha.entry(PLUGIN)
    d = await save_options(
        r.ha.rest, entry["entry_id"], changes, (CIRCUIT_ITEM,), required=list(changes), note=r.note
    )
    await asyncio.sleep(15)  # the entry reloads
    r.ent.update(await r.ha.entities())
    return d


async def MV7(r: Run):
    """I28.1: the fixed target — the circuit's water fixed at 35 °C through its form: the
    circuit's target 35 °C, the mixed water there, the boiler's water the higher of the
    radiators' curve and 35 + 5 °C; the curve put back through the form"""
    drive = await need_circuit(r)
    try:
        await _circuit_form(r, {"mixing_target": "fixed", "mixing_temperature": FIXED})
        await start_heating(r, ALL)
        floor = _number((await circuit(r)).get("target"))
        r.check(floor == FIXED, f"the circuit's target fixed: {floor}")
        target, reasons = await water(r)
        curve = await curve_now(r)
        need = None if curve is None else max(curve, FIXED + EXCESS_K)
        r.check(
            target is not None and need is not None and abs(target - need) <= ROUNDING_K,
            f"the boiler's water the higher of the curve {curve} and {FIXED + EXCESS_K:g}: "
            f"{target} {reasons}",
        )
        await mixed_at_target(r, "the fixed target")
        await check_drive(r, drive)
    finally:
        await switch_off(r)
        await _circuit_form(r, CURVE_BACK)


# MV8 (J4 on qas 284af33, 2026-12-11: checked there by hand only): the floor's own curve saved as
# the Boiler page saves it (I28.9) — the plugin's own command, as the page sends it. A slope or a
# shift outside the circuit form's bounds (0.2–4; ±15 K) is refused; these are saved, then the
# curve put back; control's circuit target follows each within PAGE_FOLLOW_S.
PAGE_CURVE = {"mixing_slope": 1.2, "mixing_shift": 3.0}
PAGE_REFUSED = (
    {"mixing_slope": 4.5},
    {"mixing_slope": 0.1},
    {"mixing_shift": 20.0},
    {"mixing_shift": -16.0},
)
PAGE_FOLLOW_S = 300.0
RELOAD_S = 15.0  # the entry reloads after a save


async def floor_on_page(r: Run) -> dict[str, Any]:
    """The mixing circuit as the Boiler page reads it (its ID, its curve's slope and shift)."""
    view = await page_view(r.ha.ws_cmd)
    found = next((c for c in view.get("circuits", []) if c.get("control") == "mixing_valve"), None)
    if found is None:
        raise NotRun("the Boiler page shows no mixing circuit")
    return dict(found)


async def save_circuit(r: Run, circuit_id: str, values: dict[str, Any]) -> dict[str, Any]:
    """The circuit's curve saved as the page saves it; a refusal as the plugin answers it — its
    errors, or the command's own error."""
    try:
        answer = await r.ha.ws_cmd(
            {"type": f"{PLUGIN}/curve/save", "circuits": {circuit_id: values}}
        )
    except RuntimeError as err:
        return {"saved": False, "errors": {"base": str(err)}}
    return dict(answer or {})


def _curve_of(found: dict[str, Any]) -> dict[str, Any]:
    return {key: found.get(key) for key in PAGE_CURVE}


async def _reloaded(r: Run) -> None:
    await asyncio.sleep(RELOAD_S)
    r.ent.update(await r.ha.entities())


async def MV8(r: Run):
    """I28.9: the floor's own curve saved as the Boiler page saves it (the plugin's curve/save,
    by the circuit's ID): a slope of 4.5 or 0.1, a shift of +20 or −16 K refused, nothing stored;
    1.2 and +3 K saved — the page shows them, and control's circuit target rises with them, never
    above the circuit's maximum; the curve put back — the target back where it was. Control off
    throughout: the target is worked out all the same"""
    await need_circuit(r)
    floor = await floor_on_page(r)
    if floor.get("mixing_target") != "curve":
        raise NotRun(f"the floor does not follow its own curve: {floor.get('mixing_target')}")
    base = _curve_of(floor)
    before = _number((await circuit(r)).get("target"))
    r.note(f"the floor's curve {base}, its target {before}")
    try:
        for bad in PAGE_REFUSED:
            answer = await save_circuit(r, floor["id"], bad)
            r.check(not answer.get("saved"), f"refused {bad}: {answer.get('errors')}")
        shown = _curve_of(await floor_on_page(r))
        r.check(shown == base, f"nothing stored by a refusal: {shown}")
        answer = await save_circuit(r, floor["id"], PAGE_CURVE)
        r.check(bool(answer.get("saved")), f"saved {PAGE_CURVE}: {answer.get('errors')}")
        await _reloaded(r)
        shown = _curve_of(await floor_on_page(r))
        r.check(shown == PAGE_CURVE, f"the page shows what was saved: {shown}")

        async def risen() -> bool:
            now = _number((await circuit(r)).get("target"))
            return now is not None and before is not None and now > before + ROUNDING_K

        rose = await until(r, risen, PAGE_FOLLOW_S, 15.0)
        now = _number((await circuit(r)).get("target"))
        r.check(
            rose is not None and now is not None and now <= MIXING_MAX + 0.05,
            f"control's circuit target follows the curve saved: {before} → {now}, never above "
            f"{MIXING_MAX:g}",
        )
    finally:
        with contextlib.suppress(Exception):
            await save_circuit(r, floor["id"], base)
            await _reloaded(r)

    async def back() -> bool:
        now = _number((await circuit(r)).get("target"))
        return now is not None and before is not None and abs(now - before) <= ROUNDING_K

    shown = _curve_of(await floor_on_page(r))
    r.check(shown == base, f"the curve put back: {shown}")
    returned = await until(r, back, PAGE_FOLLOW_S, 15.0)
    r.check(
        returned is not None,
        f"the target back where it was: {(await circuit(r)).get('target')}, before {before}",
    )


# --- MV9: hot water while the floor heats (W58) --------------------------------------------------


def wide_open(target: float, flow: float) -> float:
    """W58: the position, %, at which boiler water of ``flow`` gives what a wide-open valve gives
    with water ``X_WATER_ABOVE_K`` above ``target``: the limit in hot water."""
    least = X_RETURN_BELOW_K + X_WATER_ABOVE_K
    above = max(flow, target + X_WATER_ABOVE_K) - target + X_RETURN_BELOW_K
    return 100.0 * (least / above) ** WATER_SHARE_POWER


@dataclass(frozen=True, slots=True)
class DrawLook:
    """MV9's look: whether hot water runs (``drawn``), the boiler's flow and the setpoint it is
    told, the circuit's target and mixed water (°C), its drive's state and ``rule``. ``at``: once
    all were read; ``None``: a reading that was no number."""

    at: float
    drawn: bool
    flow: float | None
    setpoint: float | None
    target: float | None
    mixed: float | None
    state: str | None
    rule: str | None


async def draw_look(r: Run) -> DrawLook:
    drawn, flow = await r.s(DHW_ACTIVE) == "on", _number(await r.s(BOILER_FLOW))
    setpoint, shown, now = (await water(r))[0], await circuit(r), await mixed(r)
    target = _number(shown.get("target"))
    return DrawLook(
        time.time(), drawn, flow, setpoint, target, now, shown.get("state"), shown.get("rule")
    )


def widest_in(seen: DrawLook, began: float) -> float:
    """The widest the plugin may open the valve with this look's readings, %, hot water running
    since ``began``: the limit for that water where it is well above the setpoint; after hot
    water's 22 minutes at any water, ``HOT_WATER_WIDER`` times it. 100 where nothing limits it."""
    if not seen.drawn or seen.flow is None or seen.target is None:
        return 100.0
    if seen.at - began >= HOT_WATER_BELIEVED_S + HOT_WATER_TAIL_S:
        return min(100.0, HOT_WATER_WIDER * wide_open(seen.target, seen.flow))
    if seen.setpoint is None or seen.flow <= seen.setpoint + HOT_WATER_RISE_K:
        return 100.0
    return wide_open(seen.target, seen.flow)


def widest_at(looks: list[DrawLook], t: float, began: float) -> float:
    """``widest_in`` for a write at ``t``: by the look before it and the one after, whichever
    allows more, for the plugin read its water between the two."""
    before = [seen for seen in looks if seen.at < t][-1:]
    after = [seen for seen in looks if seen.at >= t][:1]
    return max((widest_in(seen, began) for seen in before + after), default=100.0)


def reopening_due(looks: list[DrawLook], ended: float) -> list[DrawLook]:
    """The looks after hot water at which the plugin must reopen more quickly: its time not over,
    the mixed water well short of its target and the boiler's water there — ``DUE_K`` past the
    plugin's own bounds, and at the look before too, for it read them a little earlier."""

    def due(seen: DrawLook) -> bool:
        return (
            STEP_S <= seen.at - ended - HOT_WATER_TAIL_S < REOPEN_S - STEP_S
            and seen.state == "regulating"
            and None not in (seen.flow, seen.setpoint, seen.target, seen.mixed)
            and seen.flow >= seen.setpoint - X_FLOW_MARGIN_K + DUE_K
            and seen.target - seen.mixed > REOPEN_SHORT_K + DUE_K
        )

    return [seen for last, seen in itertools.pairwise(looks) if due(last) and due(seen)]


def judge_draw(
    r: Run, looks: list[DrawLook], sent: list[tuple[float, float]], stood: float, began: float
) -> None:
    """MV9's checks: hot water asked for at ``began`` with the valve at ``stood`` %, ``looks``
    since then, ``sent`` every position written since then and when."""

    def said(items: Iterable[tuple[float, float]]) -> list[tuple[int, float]]:
        return [(round(t - began), round(value, 1)) for t, value in items]

    reopens = began + HOT_WATER_BELIEVED_S + HOT_WATER_TAIL_S
    on = next((seen.at for seen in looks if seen.drawn), None)
    hot = next((n for n, seen in enumerate(looks) if widest_in(seen, began) < 100.0), None)
    ended = next((b.at for a, b in itertools.pairwise(looks) if a.drawn and not b.drawn), None)
    if on is None or hot is None or ended is None or not looks[hot].at < reopens < ended:
        r.check(
            False,
            f"hot water made for {DRAW_MIN:g} min, the boiler's water shown hot: "
            f"{looks[hot] if hot is not None else looks[-1:]}, ended {ended and ended - began}",
        )
        return
    # Each write with the position it left behind.
    before = [stood, *(value for _t, value in sent)]
    moves = [(t, last, value) for (t, value), last in zip(sent, before, strict=False)]
    opened = [
        (t, value)
        for t, last, value in moves
        if on + DRAW_KNOWN_S <= t and value > last + ROUNDING_PCT
    ]
    minutes = (HOT_WATER_BELIEVED_S + HOT_WATER_TAIL_S) / 60
    early = [(t, value) for t, value in opened if t < reopens]
    r.check(
        early == [],
        f"nothing opens for {minutes:g} min of hot water: from {stood} %, {said(early)}",
    )
    first, limit = looks[hot], widest_in(looks[hot], began)
    since = looks[hot - 1].at if hot else began
    closed = [(t, value) for t, value in sent if since < t < reopens]
    r.check(
        len(closed) == 1
        and closed[0][0] <= first.at + STEP_S
        and abs(closed[0][1] - limit) <= LIMIT_TOLERANCE_PCT,
        f"closed in one write to the limit for that water: {said(closed)}, the limit {limit:.1f} % "
        f"by the boiler's {first.flow} and the circuit's target {first.target}",
    )
    late = [(t, value) for t, value in opened if reopens <= t < ended]
    r.check(late != [], f"it opens again after {minutes:g} min, hot water still on: {said(late)}")
    wide = [
        (t, value)
        for t, value in sent
        if t <= ended and value > widest_at(looks, t, began) + LIMIT_TOLERANCE_PCT
    ]
    r.check(
        wide == [],
        f"never wider than that water allows, {HOT_WATER_WIDER:g} times as wide after "
        f"{minutes:g} min: {said(wide)}",
    )
    # A step may add to one before that was too small to be written.
    leaps = [
        (t, value)
        for t, last, value in moves
        if value - last > VALVE_OPEN_STEP_PCT + VALVE_MIN_CHANGE_PCT
    ]
    r.check(leaps == [], f"opened by {VALVE_OPEN_STEP_PCT:g} % a step at most: {said(leaps)}")
    told = {
        str(seen.rule)
        for seen in looks
        if on + STEP_S <= seen.at < reopens and seen.state == "regulating"
    }
    r.check(
        bool(told) and told <= IN_HOT_WATER,
        f"the rule shown in hot water's first {minutes:g} min: {sorted(told)}",
    )
    after = [seen for seen in looks if seen.at >= ended + HOT_WATER_TAIL_S + STEP_S]
    kept = [round(seen.at - began) for seen in after if seen.rule in IN_HOT_WATER]
    r.check(bool(after) and kept == [], f"no rule of hot water's left after it: {kept[:3]}")
    due = reopening_due(looks, ended)
    if due:
        rules = sorted({str(seen.rule) for seen in due})
        r.check("reopening" in rules, f"opened more quickly after hot water: the rule {rules}")
    else:
        r.note(
            "the rule reopening not checked: never the mixed water well short with the boiler's "
            "water back"
        )


async def ready_for_hot_water(r: Run) -> float:
    """W58: the floor alone heats and its valve stands ``DRAW_WIDER_PCT`` wider than hot water's
    limit, or more. Where it stands, %."""

    async def wider() -> bool:
        target = _number((await circuit(r)).get("target"))
        position = _number(await r.s(DRIVE_ENTITY["position"]))
        return (
            await regulating(r)
            and target is not None
            and position is not None
            and position >= wide_open(target, DRAW_FLOW_C) + DRAW_WIDER_PCT
        )

    took = await until(r, wider, DRAW_READY_S, DRAW_LOOK_S)
    seen, shown = await look(r), await circuit(r)
    said = f"the valve {seen.position} %, the mixed water {seen.mixed}, {shown}"
    if took is None or seen.position is None:
        raise AssertionError(
            f"no hot water made: within {DRAW_READY_S / 60:g} min the valve did not stand "
            f"{DRAW_WIDER_PCT:g} % wider than hot water's limit: {said}"
        )
    r.note(f"ready for hot water after {round(took)} s: {said}")
    return seen.position


async def MV9(r: Run):
    """W58, a valve that takes a position: hot water made for 35 minutes while the floor alone
    calls and its valve stands wider than the boiler's water then allows (70 °C a minute later):
    closed in one write to the limit for that water, within 1 %; nothing opens for 22 minutes; then
    it opens again, hot water still on, no wider than 1.5 times the limit, 5 % a step at most;
    Control state's rule hot_water or hot_water_limit meanwhile, reopening once the boiler's water
    is back; the mixed water at its target after, no mixing alarm and nothing closed for safety"""
    drive = await need_circuit(r)
    if drive != "position":
        raise NotRun("MV9 needs a mixing valve run by its position: the entity instance")
    entity = DRIVE_ENTITY[drive]
    try:
        await start_heating(r, FLOOR_ONLY)
        stood = await ready_for_hot_water(r)
        looks: list[DrawLook] = []
        began = time.time()
        await r.sim("start_dhw", minutes=DRAW_MIN)
        while time.time() - began < DRAW_MIN * 60 + HOT_WATER_TAIL_S + REOPEN_S:
            await r.ha.wait(DRAW_LOOK_S)
            looks.append(await draw_look(r))
        judge_draw(r, looks, timed_writes(r, began, entity), stood, began)
        await mixed_at_target(r, "the floor after hot water")
        await no_mixing_alarm(r)
        causes = await closed_causes(r, began)
        r.check(causes == [], f"never closed for safety: {causes}")
    finally:
        with contextlib.suppress(Exception):
            await r.sim("start_dhw", minutes=0)  # none left for the next scenario
        await switch_off(r)


def _register() -> None:
    new = {f.__name__: f for f in (MV1, MV2, MV3, MV4, MV5, MV6, MV7, MV8, MV9)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)
    SCENARIO_ROLES.update(dict.fromkeys(new, frozenset(MIXING_ROLES)))
    by_position = {role for role, drive in MIXING_ROLES.items() if drive == "position"}
    SCENARIO_ROLES["MV9"] = frozenset(by_position)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
