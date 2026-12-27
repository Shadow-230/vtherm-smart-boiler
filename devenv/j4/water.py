"""J4's scenarios for W32 on the gateway instance (docs/en/development/plans/plan-w32-water-by-callers.md):
the boiler's water follows the circuits that call. The instance has three rooms on radiators and one
circuit; each scenario fits the circuits it needs in place — in the simulator
(``boiler_sim.set_circuits``), and in the plugin's own stored options, started again through the
test-only ``j4_faults.restart_with_stores`` — and puts both back.

WC1 and WC2: the update from 0.2.8, with one circuit and with two; WC3 and WC4: two circuits fed
straight from the boiler, each with its own water, and their highest water; WC5: a floor room on the
radiators' circuit; WC6: a circuit behind a fixed thermostatic valve; WC7: the fall after a warmer
circuit at a pace of its own ("Floor curve ramp", W55).

A scenario reads what it expects from the plugin's settings, its curve and Control state.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/water.py WC1...
"""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Awaitable, Callable, Iterable
from itertools import pairwise
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import upgrade_stores as stores
from mixing import (
    ALL,
    AT_TARGET_K,
    COLD,
    FULL_DUTY_WAIT_S,
    HOLD_S,
    JOIN_BELOW_K,
    REACH_S,
    ROUNDING_K,
    SETTLE_S,
    STEP_S,
    WRITTEN_K,
    _is_calling,
    _number,
    calling,
    curve_now,
    duties,
    full_duty,
    rooms,
    until,
    water,
)
from run import (
    SCENARIO_ROLES,
    SCENARIOS,
    ZONES,
    NotRun,
    Run,
    forget_control_memory,
    main,
)
from upgrade import _blockers, _restore, _started_as, stored_entry
from walk import FLOW, MAX_SHOWINGS, OptionsNotSaved, fields, page_view, shown

PLUGIN = "vtherm_smart_boiler"
FIX = "/api/repairs/issues/fix"
LIVING, BEDROOM, BATH = "zone_living", "zone_bedroom", "zone_bath"
DOWNSTAIRS = [LIVING, BATH]
# The blocker of a house with several straight circuits not answered for, and its repair.
WATER_BLOCKER = "circuits_water_not_answered"
WATER_ISSUE = "circuit_water_needed_"
# Whose water it is, as Control state's ``water_groups`` names them: the main curve's rooms, the
# second circuit, the floor rooms of the first.
MAIN, SECOND, FLOOR = "main", "circuit_2", "main:floor"
FIXED = 30.0  # the second circuit's (WC2, WC3) and the floor's (WC5) fixed water, °C
TOO_HOT = 500.0  # no water at all: the form must refuse it
QUIET_S = 120.0  # WC2: nothing is written this long
OUTDOOR = 3.0  # the simulator's outdoor temperature as every scenario finds it
# WC4: the circuits' highest water; the boiler's is watched against the lower this long.
HIGHEST, LOWER_HIGHEST = 60.0, 45.0
WATCH_S = 600.0
CAPPED = "limit_circuit_max"
# WC5: a highest water that leaves the radiators their curve; above 55 °C a floor's is confirmed.
FLOOR_HIGHEST = 60.0
FLOOR_WARNINGS = [{"floor_choice": "floor_own_water", "max_flow": "max_flow_hot_floor"}]
# WC6: the valve's setting, its rooms' curve and the excess before it: 10 K is the form's first
# value, 8 K the user's own; at +3 °C outdoors both together stay below the radiators' curve.
VALVE = 35.0
VALVE_CURVE = {"water_slope": 0.5, "water_shift": 0.0}
EXCESS = 8.0
# WC7: the setpoint's fall after a warmer circuit beside the ramp, K a minute; the fall written
# judged within this share of its pace — far from the ramp's —, and by at least so many values.
FALL_RATE, RAMP = 3.0, 1.0
PACE_WITHIN = 0.25
FALL_VALUES = 5


# --- the house a scenario needs ---------------------------------------------------------------


def straight(circuit_id: str, zones: Iterable[str], **own: Any) -> dict[str, Any]:
    """A radiators' circuit fed straight from the boiler, as the plugin stores it."""
    return {
        "id": circuit_id,
        "control": "unmixed_shared",
        "unmixed_underfloor": "no",
        "zones": [f"climate.{zone}" for zone in zones],
        **own,
    }


def pumped(circuit_id: str, zones: list[str]) -> dict[str, Any]:
    """The same circuit in the simulator: a pump of its own, no mixer."""
    return {"kind": "straight", "id": circuit_id, "zones": zones}


TWO_PUMPS = [pumped("downstairs", DOWNSTAIRS), pumped("upstairs", [BEDROOM])]


async def fit(r: Run, circuits: list[dict[str, Any]]) -> None:
    """The simulator's circuits replaced; not run where it cannot."""
    answer = await r.sim("set_circuits", circuits=circuits)
    if answer and answer.get("error"):
        raise NotRun(f"the simulator fits no circuits: deploy this commit's ({answer['error']})")


async def start_with(
    r: Run, circuits: list[dict[str, Any]] | None = None, control: dict[str, Any] | None = None
) -> None:
    """The plugin started on the instance's own options with ``circuits`` in place of its own and
    ``control`` over its control settings, its control memory empty: no hold, and the outdoor mean
    from now."""
    options = dict((await stored_entry(r)).get("options") or {})
    if circuits is not None:
        options["circuits"] = circuits
    if control is not None:
        options["control"] = {**(options.get("control") or {}), **control}
    await _started_as(r, options, stores.CURRENT_MINOR, control={})


async def put_back(r: Run) -> None:
    """The simulator's own circuits and outdoor temperature, then the plugin's own entry."""
    try:
        await r.sim("set_circuits")
        await r.sim("set_outdoor", temperature=OUTDOOR)
    finally:
        await _restore(r)


# --- what the scenarios read ------------------------------------------------------------------


async def whose(r: Run) -> tuple[str | None, list[str]]:
    """Why the boiler's water is what it is (calling, held, nobody), and whose."""
    shown = (await r.st("control_state"))["attributes"]
    return shown.get("water_basis"), list(shown.get("water_groups") or [])


async def curve_points(r: Run, **values: float) -> dict[float, float]:
    """The plugin's own curve by the outdoor temperature, in steps of 0.1 K, for the settings in use
    or for ``values`` (slope, shift)."""
    d = await r.ha.ws_cmd({"type": f"{PLUGIN}/curve", "step": 0.1, **values})
    return {round(outdoor, 1): value for outdoor, value in (d or {}).get("points") or []}


async def at_outdoor(r: Run, points: dict[float, float]) -> float | None:
    """The water ``points`` give at the outdoor temperature control uses now."""
    outdoor = _number(await r.attr("curve_water_now", "outdoor"))
    return None if outdoor is None else points.get(round(outdoor, 1))


async def water_issue(r: Run) -> str | None:
    found = (i["issue_id"] for i in await r.ha.issues())
    return next((i for i in found if i.startswith(WATER_ISSUE)), None)


def near(value: float | None, expected: float | None, within: float = ROUNDING_K) -> bool:
    return value is not None and expected is not None and abs(value - expected) <= within


Water = Callable[[], Awaitable[float | None]]


async def given(r: Run, group: str, expected: Water, what: str) -> None:
    """``group``'s water becomes the boiler's: named by Control state, at ``expected`` with the ramp
    over, written so, and reached by the boiler's real water."""

    async def decided() -> bool:
        value, reasons = await water(r)
        basis, groups = await whose(r)
        mine = (basis, groups) == ("calling", [group])
        return mine and "ramp" not in reasons and near(value, await expected())

    took = await until(r, decided, SETTLE_S, 15.0)
    value, reasons = await water(r)
    r.check(
        took is not None,
        f"{what}: the boiler's water {value}, expected {await expected()}, whose "
        f"{await whose(r)} {reasons} ({took and round(took)} s)",
    )
    if took is None:
        return

    # A change below the plugin's 0.5 K is not written; one above it by the next step.
    async def written() -> bool:
        sent = r.cmds(0.0, "setpoint")
        return bool(sent) and near(_number(sent[-1][1]), value, WRITTEN_K)

    sent = await until(r, written, STEP_S, 5.0) is not None
    r.check(sent, f"{what}: written so: {r.cmds(0.0, 'setpoint')[-1:]}")

    async def reached() -> bool:
        return near(_number(await r.s("sensor.boiler_sim_flow")), value, AT_TARGET_K)

    real = await until(r, reached, REACH_S, 10.0)
    r.check(
        real is not None,
        f"{what}: the boiler's real water within {AT_TARGET_K} K of it ({real and round(real)} s)",
    )


async def fixed_water() -> float:
    return FIXED


async def only(r: Run, zones: Iterable[str]) -> None:
    """Every room of ``zones`` calls and no other. Both are waited for: just after a start the
    plugin lists no room at all."""
    wanted = set(zones)

    async def alone() -> bool:
        now = await calling(r)
        return all(_is_calling(zone, now) is (zone in wanted) for zone in ALL)

    if await until(r, alone, FULL_DUTY_WAIT_S, 10.0) is None:
        raise AssertionError(f"not {sorted(wanted)} alone called: {await calling(r)}")


async def heat(r: Run, zones: list[str]) -> None:
    """``zones`` alone calling, VT at full duty, then control on: another room calling at its first
    step would claim the water for the hold."""
    await rooms(r, zones)
    if await full_duty(r, zones) is None:  # VT's or SmartPI's own doing (a calibration)
        raise NotRun(f"VT never ran the rooms at full duty: {await duties(r, zones)}")
    await only(r, zones)
    await r.switch(True)


async def runs_by_itself(r: Run) -> None:
    """Control, never switched since, takes the boiler and heats."""

    async def heating() -> bool:
        return await r.s("control_state") == "heating" and await r.override()

    took = await until(r, heating, SETTLE_S, 10.0)
    st = await r.st("control_state")
    r.check(
        took is not None and await r.s("control") == "on",
        f"control runs by itself: {st['state']} {st['attributes'].get('reasons')} "
        f"({took and round(took)} s)",
    )


# --- the scenarios ----------------------------------------------------------------------------


async def WC1(r: Run):
    """W32: the update from 0.2.8 (options minor 35), one circuit, control on: migrated to the
    current minor, control runs on by itself at the main curve, and no repair is new — none asks
    which water the circuit gets"""
    try:
        options = (await stored_entry(r)).get("options") or {}
        await heat(r, ALL)
        before = {i["issue_id"] for i in await r.ha.issues()}
        t = await _started_as(r, stores.release_028_options(options), stores.RELEASE_028_MINOR)
        await _migrated(r)
        await runs_by_itself(r)
        new = {i["issue_id"] for i in await r.ha.issues()} - before
        r.check(not new, f"no new repair: {sorted(new)}")
        r.check(await water_issue(r) is None, f"no question of its water: {await water_issue(r)}")
        r.check(await _blockers(r) == [], f"no blocker: {await _blockers(r)}")

        async def at_curve() -> bool:
            return near((await water(r))[0], await curve_now(r))

        r.check(
            await until(r, at_curve, SETTLE_S, 15.0) is not None and bool(r.cmds(t, "setpoint")),
            f"the water at the main curve: {await water(r)}, the curve {await curve_now(r)}",
        )
    finally:
        await put_back(r)


async def _migrated(r: Run) -> None:
    stored = await stored_entry(r)
    minor = stored.get("minor_version")
    r.check(minor == stores.CURRENT_MINOR, f"migrated to minor {stores.CURRENT_MINOR}: {minor}")
    left = set((stored.get("options") or {}).get("control") or {}) & set(stores.RETURN_REMOVED)
    r.check(not left, f"the options of the return by itself gone: {sorted(left)}")


async def WC2(r: Run):
    """W32: the update from 0.2.8, two circuits fed straight from the boiler, control on: control
    stands (circuits_water_not_answered) with its repair, and writes nothing for 2 minutes while
    rooms call; a fixed water of 500 °C is refused by the form; one circuit answered: still
    blocked; both: control runs by itself and the repair is gone"""
    two = [straight(MAIN, DOWNSTAIRS), straight(SECOND, [BEDROOM], name="Upstairs")]
    try:
        await fit(r, TWO_PUMPS)
        await heat(r, ALL)
        options = {**((await stored_entry(r)).get("options") or {}), "circuits": two}
        await _started_as(r, stores.release_028_options(options), stores.RELEASE_028_MINOR)
        await _migrated(r)
        await _stands(r, "after the update")
        await rooms(r, ALL)
        t = time.time()
        await r.ha.wait(QUIET_S)
        r.check(bool(await calling(r)), f"rooms call: {await calling(r)}")
        sent = [call for call in r.ha.calls if call[0] >= t and call[1] == "opentherm_gw"]
        r.check(sent == [], f"nothing written in {QUIET_S:g} s: {sent}")

        fixed = {"water_choice": "fixed"}
        status, reply = await _answer(r, [fixed, {**fixed, "water_temperature": TOO_HOT}])
        r.check(status == 400, f"{TOO_HOT:g} °C refused by the form: {status} {reply}")
        await _stands(r, f"after {TOO_HOT:g} °C", unanswered=2)

        status, reply = await _answer(r, [{"water_choice": "main_curve"}])
        r.check(
            status == 200 and reply.get("type") == "form" and not reply.get("errors"),
            f"the first circuit answered, the next one asked: {status} {reply.get('errors')}",
        )
        await _stands(r, "one circuit answered", unanswered=1)

        status, reply = await _answer(r, [fixed, {**fixed, "water_temperature": FIXED}])
        r.check(
            status == 200 and reply.get("type") == "create_entry",
            f"both answered: {status} {reply.get('type')} {reply.get('errors')}",
        )
        await runs_by_itself(r)
        r.check(await water_issue(r) is None, f"the repair gone: {await water_issue(r)}")
        r.check(await _blockers(r) == [], f"no blocker: {await _blockers(r)}")
    finally:
        await put_back(r)


async def _stands(r: Run, when: str, unanswered: int = 2) -> None:
    """Control is switched on but stands for the circuits' water, its repair is there, and
    ``unanswered`` circuits are stored without an answer."""
    state, blockers = await r.s("control_state"), await _blockers(r)
    r.check(
        state == "not_allowed" and WATER_BLOCKER in blockers,
        f"{when}: {state}, blocked: {blockers}",
    )
    issue = await water_issue(r)
    r.check(issue is not None, f"{when}: its repair: {issue}")
    circuits = ((await stored_entry(r)).get("options") or {}).get("circuits") or []
    left = [c.get("id") for c in circuits if c.get("water_choice") is None]
    r.check(len(left) == unanswered, f"{when}: stored without an answer: {left}")


async def _answer(r: Run, answers: list[dict[str, Any]]) -> tuple[int, dict[str, Any]]:
    """The repair opened as a person does, its form given ``answers`` one after another; the last
    reply. A dialog still open is closed, and the entry's reload waited for."""
    body = {"handler": PLUGIN, "issue_id": await water_issue(r)}
    status, reply = await r.ha.rest("POST", FIX, body)
    if status != 200 or reply.get("type") != "form":
        return status, reply
    path = f"{FIX}/{reply['flow_id']}"
    try:
        for answer in answers:
            status, reply = await r.ha.rest("POST", path, answer)
            if status != 200 or reply.get("type") != "form":
                break
    finally:
        if reply.get("type") != "create_entry":
            await r.ha.rest("DELETE", path)
    await r.ha.wait(30)
    r.ent.update(await r.ha.entities())
    return status, reply if isinstance(reply, dict) else {"reply": reply}


async def WC3(r: Run):
    """W32: two circuits fed straight, the bedroom's with a fixed 30 °C, the others on the main
    curve: the bedroom alone calls: 30 °C; all: the warmer, the curve's, to 2 K below it at once
    (W55); the others stop: the curve's water held for 15 minutes after their last call, then the
    fall to 30 °C; nobody calls: idle, water_basis nobody, the water waiting at the curve"""
    circuits = [
        straight(MAIN, DOWNSTAIRS, water_choice="main_curve"),
        straight(SECOND, [BEDROOM], water_choice="fixed", water_temperature=FIXED),
    ]
    try:
        await fit(r, TWO_PUMPS)
        await start_with(r, circuits)
        await heat(r, [BEDROOM])
        await given(r, SECOND, fixed_water, "only the bedroom")
        called = time.time()
        await rooms(r, ALL)
        await _rises_at_once(r, called)
        await given(r, MAIN, lambda: curve_now(r), "all the rooms")

        await rooms(r, [BEDROOM])
        await _held_then_falls(r)
        await given(r, SECOND, fixed_water, "after the hold")

        await rooms(r, [])
        await only(r, [])

        async def nobody() -> bool:
            return await whose(r) == ("nobody", []) and await r.s("control_state") == "idle"

        rests = await until(r, nobody, HOLD_S + 2 * STEP_S, 10.0)
        value, reasons = await water(r)
        r.check(
            rests is not None and near(value, await curve_now(r)),
            f"nobody calls: {await r.s('control_state')} {await whose(r)}, the water {value} at the "
            f"curve {await curve_now(r)} {reasons} ({rests and round(rests)} s)",
        )
    finally:
        await put_back(r)


async def _rises_at_once(r: Run, called: float) -> None:
    """W55: the warmer rooms begin to call beside the bedroom: the setpoint written is at most 2 K
    below the curve's water within two steps, where the ramp would take a kelvin a minute. The
    control state's water is the target, there at once either way: only what is written tells."""

    async def joined() -> bool:
        return await whose(r) == ("calling", [MAIN])

    async def risen() -> bool:
        written, curve = r.cmds(called, "setpoint"), await curve_now(r)
        return (
            bool(written)
            and curve is not None
            and written[-1][1] >= curve - JOIN_BELOW_K - ROUNDING_K
        )

    if await until(r, joined, SETTLE_S, 2.0) is None:
        raise AssertionError(f"the main curve's water was never asked for: {await whose(r)}")
    took = await until(r, risen, 2 * STEP_S, 5.0)
    r.check(
        took is not None,
        f"the setpoint rises at once: written {r.cmds(called, 'setpoint')}, the curve "
        f"{await curve_now(r)} ({took and round(took)} s)",
    )


async def _held_then_falls(r: Run) -> None:
    """The others stop calling: the main curve's water stays for the hold, and no longer. The
    bedroom is kept cold, so that it calls throughout."""

    async def quiet() -> bool:
        listed = await calling(r)
        return not any(_is_calling(zone, listed) for zone in DOWNSTAIRS)

    if await until(r, quiet, FULL_DUTY_WAIT_S, 5.0) is None:
        raise AssertionError(f"the others kept calling: {await calling(r)}")
    ended, cold = time.time(), dict(ZONES)[BEDROOM] - 3.0
    low: list[float | None] = []
    while time.time() - ended < HOLD_S + 2 * STEP_S:
        value = (await water(r))[0]
        basis, groups = await whose(r)
        if groups != [MAIN]:
            break
        if basis != "held" or not near(value, await curve_now(r)):
            low.append(value)
        await r.sim("set_room_temperature", zone=BEDROOM, temperature=cold)
        await r.ha.wait(10)
    after = time.time() - ended
    r.check(low == [], f"held at the curve throughout: {low[:3]}")
    r.check(
        abs(after - HOLD_S) <= STEP_S and (await whose(r))[1] == [SECOND],
        f"the hold of {HOLD_S:g} s over after {round(after)} s: {await whose(r)}",
    )


async def WC4(r: Run):
    """W32: two circuits on the main curve, their highest water 60 and 45 °C, at −15 °C outdoors:
    though only the circuit of 60 °C calls, the boiler's water is 45 °C and never above, with
    limit_circuit_max, while the curve asks for more"""
    circuits = [
        straight(MAIN, DOWNSTAIRS, water_choice="main_curve", max_flow=HIGHEST),
        straight(SECOND, [BEDROOM], water_choice="main_curve", max_flow=LOWER_HIGHEST),
    ]
    try:
        # The curve before the circuits' highest water caps it, as the plugin then shows it.
        uncapped = await curve_points(r)
        await fit(r, TWO_PUMPS)
        await r.sim("set_outdoor", temperature=COLD)
        await r.ha.wait(30)
        await start_with(r, circuits)
        t = time.time()
        await heat(r, DOWNSTAIRS)

        async def capped() -> bool:
            value, reasons = await water(r)
            return CAPPED in reasons and near(value, LOWER_HIGHEST)

        took = await until(r, capped, SETTLE_S, 15.0)
        r.check(
            took is not None,
            f"the boiler's water at the lower limit, {LOWER_HIGHEST:g}: {await water(r)} "
            f"({took and round(took)} s)",
        )
        values, curves, flows, upstairs = [], [], [], False
        until_s = time.time() + WATCH_S
        while time.time() < until_s:
            values.append((await water(r))[0])
            curves.append(await at_outdoor(r, uncapped))
            flows.append(_number(await r.s("sensor.boiler_sim_flow")))
            upstairs |= _is_calling(BEDROOM, await calling(r))
            # At −15 °C it would cool down to its target, and call, within the longest waits.
            await r.sim("set_room_temperature", zone=BEDROOM, temperature=dict(ZONES)[BEDROOM])
            await r.ha.wait(30)
        asked = [c for c in curves if c is not None]
        r.check(
            len(asked) == len(curves) and min(asked, default=0.0) > LOWER_HIGHEST + 1.0,
            f"the curve asks for more throughout: {min(asked, default=None)}",
        )
        r.check(
            all(near(v, LOWER_HIGHEST) for v in values), f"decided so for {WATCH_S:g} s: {values}"
        )
        r.check(not upstairs, "the circuit of the lower limit never called")
        sent = [float(v) for _k, v in r.cmds(t, "setpoint")]
        r.check(
            bool(sent) and max(sent) <= LOWER_HIGHEST + 0.05,
            f"never written above it: {max(sent, default=None)}",
        )
        r.check(
            any(near(f, LOWER_HIGHEST, AT_TARGET_K) for f in flows),
            f"the boiler's real water there: {flows}",
        )
    finally:
        await put_back(r)
        # The curve's outdoor mean, which the cold lowered, starts again at +3 °C.
        await forget_control_memory(r)


async def WC5(r: Run):
    """W32: the living room marked underfloor on the radiators' circuit and given a fixed 30 °C of
    its own, a highest water of 60 °C: the form warns once, of the floor's protection and of
    the hot floor together, then saves, and warns no more of the same; only the floor calls: 30 °C; a
    radiator room too: the main curve's water"""
    changes = {
        "underfloor": [f"climate.{LIVING}"],
        "floor_choice": "fixed",
        "floor_temperature": FIXED,
        "max_flow": FLOOR_HIGHEST,
    }
    try:
        await start_with(r)  # the instance's own options, which ``put_back`` puts back
        told = await _circuit_saved(r, changes)
        r.check(told == FLOOR_WARNINGS, f"both warnings at once, then saved: {told}")
        again = await _circuit_saved(r, changes)
        r.check(again == [], f"saved again without a warning: {again}")
        await heat(r, [LIVING])
        await given(r, FLOOR, fixed_water, "only the floor")
        await rooms(r, [LIVING, BATH])
        await given(r, MAIN, lambda: curve_now(r), "a radiator room too")
    finally:
        await put_back(r)


async def _circuit_saved(r: Run, changes: dict[str, Any]) -> list[dict[str, str]]:
    """The first circuit's form answered with ``changes`` and saved as a person does who submits
    the same again after a warning; what each showing told. Refused for good, it raises."""
    entry = await r.ha.entry(PLUGIN)
    body = {"handler": entry["entry_id"], "show_advanced_options": True}
    _status, d = await r.ha.rest("POST", FLOW, body)
    path = f"{FLOW}/{d['flow_id']}"
    told: list[dict[str, str]] = []
    asked: set[str] = set()
    _status, d = await r.ha.rest("POST", path, {"next_step_id": "circuit_1"})
    for _showing in range(2 * MAX_SHOWINGS):
        if d.get("type") != "form":
            break
        if d.get("errors"):
            told.append(dict(d["errors"]))
        here = {key: value for key, value in changes.items() if key in fields(d)}
        asked |= here.keys()
        _status, d = await r.ha.rest("POST", path, shown(d) | here)
    if d.get("type") == "menu" and asked == set(changes):
        _status, d = await r.ha.rest("POST", path, {"next_step_id": "save"})
    if d.get("type") != "create_entry":
        await r.ha.rest("DELETE", path)
        raise OptionsNotSaved(f"circuit_1: told {told}, asked {sorted(asked)}: {str(d)[:200]}", d)
    await r.ha.wait(30)  # the entry reloads
    r.ent.update(await r.ha.entities())
    return told


async def WC6(r: Run):
    """W32: the living room behind a fixed thermostatic valve set to 35 °C, with a curve of its own
    and an excess of 8 K: only it calls: the boiler's water at its curve + 8 K, enough for the
    valve's setting; the radiators too: the warmer, the main curve's. No entity shows the water
    after the valve: not checked here, only in-process"""
    circuits = [
        straight(MAIN, [BEDROOM, BATH]),
        {
            "id": SECOND,
            "name": "Floor",
            "control": "passive_fixed",
            "fixed_temperature": VALVE,
            "zones": [f"climate.{LIVING}"],
            "underfloor": [f"climate.{LIVING}"],
            "water_choice": "own_curve",
            "water_excess": EXCESS,
            **VALVE_CURVE,
        },
    ]
    valve = {"kind": "fixed_valve", "id": "floor", "zones": [LIVING], "setting": VALVE}
    try:
        await fit(r, [valve])
        await start_with(r, circuits)
        slope, shift = VALVE_CURVE["water_slope"], VALVE_CURVE["water_shift"]
        points = await curve_points(r, slope=slope, shift=shift)

        async def need() -> float | None:
            own = await at_outdoor(r, points)
            return None if own is None else min(own, VALVE) + EXCESS

        await heat(r, [LIVING])
        await given(r, SECOND, need, "only the valve's circuit")
        asked, curve = await need(), await curve_now(r)
        r.check(
            asked is not None and curve is not None and VALVE < asked < curve - 1.0,
            f"warmer than the valve's setting, cooler than the main curve: {asked}, {curve}",
        )
        await rooms(r, ALL)
        await given(r, MAIN, lambda: curve_now(r), "the radiators too")
    finally:
        await put_back(r)


def fall_of(sent: list[tuple[float, float]]) -> tuple[float | None, list[float]]:
    """The fall in the setpoints written (``sent``: when, °C; a value sent again changes nothing):
    its pace, K a minute, from the first lower value to the lowest, and its values from the one it
    left. ``None`` where it is one write — at once — or none."""
    falling = [(t, value) for (_t, before), (t, value) in pairwise(sent) if value < before]
    left = next((before for (_t, before), (_, value) in pairwise(sent) if value < before), None)
    values = [value for _t, value in falling]
    told = values if left is None else [left, *values]
    if len(falling) < 2:
        return None, told
    (began, first), (ended, last) = falling[0], falling[-1]
    return (first - last) / (ended - began) * 60.0, told


async def WC7(r: Run):
    """W55: "Floor curve ramp" at 3 K a minute beside a setpoint ramp of 1: the bedroom on a fixed
    30 °C, the others on the main curve; all call, then the others stop: nothing lower than the
    curve's water is written for the hold's 15 minutes, then the setpoints written fall to 30 °C at
    3 K a minute — neither at the ramp's 1 nor at once —, never below 30 °C"""
    circuits = [
        straight(MAIN, DOWNSTAIRS, water_choice="main_curve"),
        straight(SECOND, [BEDROOM], water_choice="fixed", water_temperature=FIXED),
    ]
    try:
        await fit(r, TWO_PUMPS)
        await start_with(r, circuits, {"ramp_k_per_min": RAMP, "fall_k_per_min": FALL_RATE})
        curve = (await page_view(r.ha.ws_cmd)).get("curve") or {}
        paces = (curve.get("ramp_k_per_min"), curve.get("fall_k_per_min"))
        r.check(paces == (RAMP, FALL_RATE), f"the paces in force, K a minute: {paces}")
        await heat(r, ALL)
        await given(r, MAIN, lambda: curve_now(r), "all the rooms")

        stopped = time.time()
        held = _number(r.cmds(0.0, "setpoint")[-1][1])
        await rooms(r, [BEDROOM])
        await _held_then_falls(r)
        over = time.time()
        await given(r, SECOND, fixed_water, "after the fall")
        _judge_fall(r, stopped, over, held)
    finally:
        await put_back(r)


def _judge_fall(r: Run, stopped: float, over: float, held: float | None) -> None:
    """WC7: the setpoints written since the others were told to stop (``stopped``), ``held`` the
    one before; the hold seen over at ``over``."""
    since = [(t, float(v)) for t, _k, v in r.ha.since(stopped, "setpoint")]
    early = [v for t, v in since if t < over - STEP_S and not near(v, held, WRITTEN_K)]
    r.check(early == [], f"nothing else written during the hold than {held}: {early[:3]}")
    pace, values = fall_of([(stopped, held or 0.0), *since])
    r.check(
        pace is not None
        and len(values) >= FALL_VALUES
        and abs(pace - FALL_RATE) <= PACE_WITHIN * FALL_RATE,
        f"the setpoints written fall at {FALL_RATE:g} K a minute, not at {RAMP:g} nor at once: "
        f"{pace and round(pace, 2)}, {values}",
    )
    sent = [v for _t, v in since]
    r.check(
        bool(sent) and min(sent) >= FIXED - 0.05,
        f"never written below {FIXED:g}: {min(sent, default=None)}",
    )


def _register() -> None:
    new = {f.__name__: f for f in (WC1, WC2, WC3, WC4, WC5, WC6, WC7)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)
    SCENARIO_ROLES.update(dict.fromkeys(new, frozenset({"gateway"})))


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
