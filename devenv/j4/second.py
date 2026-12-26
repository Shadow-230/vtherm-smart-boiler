"""J4's scenarios for the circuit the boiler, or its mixer module, mixes itself (W32, R6.3; L74), on
the entity instance, whose simulator holds the entities of such a circuit
(``devenv/config/entity.yaml``, ``second_circuit``). A scenario fits it in the simulator
(``boiler_sim.set_circuits``: the living room's floor on it, the bedroom and the bath on radiators
fed straight from the boiler) and starts the plugin on a copy of the instance's own options with
that circuit and connection (``j4_faults.restart_with_stores``); both are put back at its end.

- WD1, over ESPHome: both circuits call, then the floor alone, then the radiators alone, then
  control off — the water before the switch, each circuit off once its hold ends, both given back.
- WD2, over ESPHome: circuit 2 keeps an old value — it alone is given back; taken again by control
  switched off and on.
- WD3, over ESPHome: the boiler says it has no second circuit, then that it has; then has it and
  never runs it.
- WD4, EMS-ESP's module: as WD1 — the setpoint before the pump, the boiler at the floor's water
  and its excess while the floor alone calls.
- WD5, EMS-ESP's module keeps an old value: circuit 2 alone is given back, and circuit 1 is
  written nothing above the floor's highest from then on.
- WD6, over ESPHome: circuit 2's entities out of reach — told, circuit 1 heats on —, then back.

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/second.py WD1... (N: the entity instance)
"""

from __future__ import annotations

import asyncio
import copy
import sys
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable
from contextlib import asynccontextmanager
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import mixing
from mixing import (
    ALL,
    AT_TARGET_K,
    BURNING_LOOKS,
    COLD,
    FLOOR_ONLY,
    HELD_K,
    HELD_S,
    HOLD_S,
    REACH_S,
    ROUNDING_K,
    SETTLE_S,
    STEP_S,
    WRITTEN_K,
    calling,
    curve_now,
    rooms,
    switch_off,
    water,
)
from paths import (
    CH_SWITCH,
    EMS_ESP_FILE,
    ESPHOME_FILE,
    SETPOINT,
    _device_file,
    _handed,
    _targets,
)
from run import (
    LOWEST,
    SCENARIO_ROLES,
    SCENARIOS,
    NotRun,
    Run,
    forget_control_memory,
    heat_flows,
    main,
)
from setup_instance import MIXING_MAX, MIXING_ZONE
from upgrade import FAULTS, START_S, stored_entry

WATER2 = "number.boiler_sim_second_setpoint"
SWITCH2 = "switch.boiler_sim_second_heating"
PRESENT = "binary_sensor.boiler_sim_second_present"
ACTIVE = "binary_sensor.boiler_sim_second_active"
READ_BACK2 = "sensor.boiler_sim_second_read_back"
MIXED2 = "sensor.boiler_sim_second_water"
ESPHOME, EMS_ESP = "esphome", "ems_esp"
RADIATORS = [zone for zone in ALL if zone != MIXING_ZONE]
FLOOR_WATER = 32.0  # the floor's fixed water
FLOOR_MAX = MIXING_MAX  # its highest
EXCESS_K = 5.0  # EMS-ESP: the boiler's water above the module's, the form's first value
OLD_WATER = 40.0  # what a device that takes no new value keeps (WD2, WD5)
ALARM = "alarm_second_circuit_lost"
LOST = "second_circuit_lost"  # the start of its repair's ID and of its texts' keys
OUT_OF_REACH = "second_circuit_out_of_reach"  # the same repair's text for one never taken
# The plugin's times: a value not read back is written again after two minutes, and after two more
# the circuit is given back; a word of the boiler's is judged after the same two minutes.
CONFIRM_S = 120.0
FAULT_WITHIN_S = 2 * CONFIRM_S + 2 * STEP_S
CAP_WITHIN_S = 15.0  # a control step: circuit 1's cap after the module is given back
OWED_S = 180.0  # a circuit out of reach is told after so long
QUIET_S = 300.0  # watched this long for writes that must not come


# --- the circuit fitted, and the plugin started on it -------------------------------------------


def with_second(options: dict[str, Any], connection: str) -> dict[str, Any]:
    """The instance's options with the circuit the boiler mixes in place of the one behind its
    mixing valve, over ``connection``: what the forms store for it."""
    changed = copy.deepcopy(options)
    floor: dict[str, Any] = {
        "id": "second",
        "name": "Floor",
        "control": "through_boiler",
        "zones": [f"climate.{MIXING_ZONE}"],
        "underfloor": [f"climate.{MIXING_ZONE}"],
        "max_flow": FLOOR_MAX,
        "water_choice": "fixed",
        "water_temperature": FLOOR_WATER,
        "second_setpoint": WATER2,
        "second_switch": SWITCH2,
    }
    control = dict(changed["control"])
    if connection == ESPHOME:
        floor |= {
            "second_present": PRESENT,
            "second_active": ACTIVE,
            "second_read_back": READ_BACK2,
        }
        control["esphome_safe_start"] = True
    else:
        floor["boiler_controls_circuit"] = "no"
        # Its setpoint lapses, "off" is its setpoint 0, and it is handed back by the lapse.
        for key in ("ch_entity", "ch_write_type", "hand_back_value", "hand_back_value_effect"):
            control.pop(key, None)
        control |= {"write_type": "expiring", "hand_back": "timeout"}
    changed["control"] = control
    changed["boiler"] = {**changed["boiler"], "connection": connection}
    others = [c for c in changed["circuits"] if c.get("control") != "mixing_valve"]
    changed["circuits"] = [*others, floor]
    return changed


async def _started_on(r: Run, options: dict[str, Any]) -> None:
    """The plugin's entry started on ``options``, with an empty control memory."""
    t = time.time()
    await r.ha.call(FAULTS, "restart_with_stores", options=options, control={})

    async def running() -> bool:
        return "started" in await r.journal(t)

    if await r.ha.until(running, START_S, 5) is None:
        raise AssertionError("the entry never ran on the changed options")
    r.ent.update(await r.ha.entities())
    await r.ha.wait(30)
    blockers = await r.attr("control", "blockers")
    r.check(not blockers, f"nothing blocks control with the circuit set up: {blockers}")


@asynccontextmanager
async def second_circuit(r: Run, connection: str) -> AsyncIterator[None]:
    """The circuit fitted and the plugin started on it; everything put back after, also where a
    check or a wait failed."""
    try:
        options = dict((await stored_entry(r)).get("options") or {})
    except RuntimeError as err:
        raise NotRun(f"j4_faults offers no stored_entry: deploy this commit's ({err})") from err
    fitted = {
        "kind": "boiler_mixed",
        "id": "second",
        "zones": [MIXING_ZONE],
        "device": "boiler" if connection == ESPHOME else "module",
    }
    answer = await r.sim("set_circuits", circuits=[fitted])
    if (isinstance(answer, dict) and "error" in answer) or await r.ha.state(WATER2) is None:
        raise NotRun(
            f"the simulator fits no circuit the boiler mixes ({answer}): deploy this commit's "
            "entity configuration"
        )
    try:
        await _device_file(r, ESPHOME_FILE if connection == ESPHOME else EMS_ESP_FILE)
        await _started_on(r, with_second(options, connection))
        yield
    finally:
        await _put_back(r)


async def _put_back(r: Run) -> None:
    """The faults ended, control off and its hand-back given its time; then the instance's own
    entry, the simulator's circuits and its device — each also where one before it failed."""
    try:
        await r.sim(
            "set_second_circuit", present=True, runs=True, ignores_writes=False, available=True
        )
        await switch_off(r)
        await r.ha.wait(STEP_S)
    finally:
        try:
            await r.ha.call(FAULTS, "restore_entry")
            await r.ha.wait(30)
            r.ent.update(await r.ha.entities())
            await forget_control_memory(r)  # no hold of the circuit left behind
        finally:
            await r.sim("set_circuits")
            await r.sim("set_device")


# --- what the scenarios read ---------------------------------------------------------------------


async def second(r: Run) -> dict[str, Any]:
    """The circuit as Control state shows it (``second_circuit``)."""
    return dict(await r.attr("control_state", "second_circuit") or {})


async def phase_is(r: Run, phase: str) -> bool:
    return (await second(r)).get("phase") == phase


def written(r: Run, since: float, *entities: str) -> list[tuple[float, str, float | bool]]:
    """Every write to ``entities`` since ``since``, in order: its time, the entity, the value — a
    temperature, or on and off."""
    found: list[tuple[float, str, float | bool]] = []
    for t, _domain, service, data in r.ha.calls:
        for entity in set(_targets(data)) & set(entities) if t >= since else ():
            if service == "set_value":
                found.append((t, entity, float(data["value"])))
            elif service in ("turn_on", "turn_off"):
                found.append((t, entity, service == "turn_on"))
    return found


def values(r: Run, since: float, *entities: str) -> list[float | bool]:
    return [value for _t, _entity, value in written(r, since, *entities)]


async def lost_issue(r: Run) -> str | None:
    """The text of the circuit's own repair, or ``None`` where there is none."""
    issue = next((i for i in await r.ha.issues() if i["issue_id"].startswith(f"{LOST}_")), None)
    return None if issue is None else str(issue.get("translation_key"))


async def told(r: Run) -> tuple[bool, str | None]:
    """Whether its alarm is on, and its repair's text."""
    return await r.s(ALARM) == "on", await lost_issue(r)


# --- the steps they share ------------------------------------------------------------------------


async def start(r: Run, zones: Iterable[str]) -> float:
    """``zones`` calling at full duty and no other room, then control on; when that was."""
    wanted = list(zones)
    await rooms(r, wanted)
    await quiet(r, [zone for zone in ALL if zone not in wanted])
    if await mixing.full_duty(r, wanted) is None:
        raise AssertionError(f"VT never ran {wanted} at full duty")
    t = time.time()
    await r.switch(True)
    return t


async def quiet(r: Run, zones: Iterable[str]) -> float:
    """Waits until none of ``zones`` calls; when the last call was seen gone."""
    names = {name for zone in zones for name in (zone, f"climate.{zone}")}

    async def none() -> bool:
        return not names & set(await calling(r))

    if await r.ha.until(none, 600, 5) is None:
        raise AssertionError(f"{sorted(zones)} kept calling: {await calling(r)}")
    return time.time()


async def reached(r: Run, what: str, look: Callable[[], Awaitable[bool]], within: float) -> bool:
    took = await r.ha.until(look, within, 10)
    return r.check(took is not None, f"{what} ({took and round(took)} s): {await second(r)}")


async def runs(r: Run, what: str) -> bool:
    """Circuit 2 heats with the plugin's water."""
    return await reached(r, f"{what}: circuit 2 heats", lambda: phase_is(r, "heating"), SETTLE_S)


async def at_curve(r: Run, what: str) -> None:
    """Circuit 1 at the main curve, past the ramp, and written so."""

    async def there() -> bool:
        target, reasons = await water(r)
        curve = await curve_now(r)
        return (
            await r.s("control_state") == "heating"
            and "ramp" not in reasons
            and target is not None
            and curve is not None
            and abs(target - curve) <= ROUNDING_K
        )

    took = await r.ha.until(there, SETTLE_S, 10)
    target, reasons = await water(r)
    sent = values(r, 0, SETPOINT)[-1:]
    r.check(
        took is not None
        and target is not None
        and bool(sent)
        and abs(sent[0] - target) <= WRITTEN_K,
        f"{what}: circuit 1 at the main curve: {target}, the curve {await curve_now(r)}, "
        f"written {sent} {reasons}",
    )


async def floor_water(r: Run, what: str) -> None:
    """Circuit 2's mixed water reaches the floor's within ``AT_TARGET_K`` and stays within
    ``HELD_K`` of it, judged while the burner burns; its rooms get it."""

    async def mixed() -> float:
        shown = mixing._number(await r.s(MIXED2))
        return -1.0 if shown is None else shown

    async def near() -> bool:
        return abs(await mixed() - FLOOR_WATER) <= AT_TARGET_K

    took = await r.ha.until(near, REACH_S, 10)
    seen: list[float] = []
    for _look in range(int(HELD_S // 30)):
        await r.ha.wait(30)
        if await heat_flows(r) is not False:
            seen.append(await mixed())
    r.check(
        took is not None
        and len(seen) >= BURNING_LOOKS
        and all(abs(value - FLOOR_WATER) <= HELD_K for value in seen),
        f"{what}: circuit 2's water at {FLOOR_WATER:g} °C within {AT_TARGET_K:g} K "
        f"({took and round(took)} s), then within {HELD_K:g} K: {seen}",
    )
    flowing = await r.attr(MIXED2, "flowing")
    r.check(flowing is True, f"{what}: its water flows to the floor: {flowing}")


def after_the_hold(r: Run, what: str, ended: float, at: float | None) -> None:
    """``at``, no sooner than the hold after the last call and no more than two steps later."""
    after = None if at is None else at - ended
    r.check(
        after is not None and HOLD_S - STEP_S <= after <= HOLD_S + 2 * STEP_S,
        f"{what} {after and round(after)} s after the last call (the hold {HOLD_S:g} s)",
    )


async def switched_off_after_the_hold(r: Run, entity: str, ended: float, what: str) -> None:
    async def off() -> bool:
        return False in values(r, ended, entity)

    await r.ha.until(off, HOLD_S + 600, 10)
    at = next((t for t, _entity, on in written(r, ended, entity) if on is False), None)
    after_the_hold(r, what, ended, at)


def water_first(r: Run, since: float) -> None:
    """Circuit 2's water written before its switch goes on."""
    sent = written(r, since, WATER2, SWITCH2)
    on = next((n for n, (_t, e, value) in enumerate(sent) if e == SWITCH2 and value is True), None)
    before = [value for _t, entity, value in sent[:on] if entity == WATER2]
    r.check(
        on is not None and before[-1:] == [FLOOR_WATER],
        f"circuit 2's water {FLOOR_WATER:g} °C written before its switch: "
        f"{[(entity, value) for _t, entity, value in sent[:4]]}",
    )


async def only_the_radiators(r: Run) -> None:
    """The radiators call again and the floor no more: circuit 2 off once its hold ends."""
    await rooms(r, ALL)
    if await mixing.full_duty(r, RADIATORS) is None:
        raise AssertionError("VT never ran the radiators' rooms at full duty")
    await rooms(r, RADIATORS)
    ended = await quiet(r, FLOOR_ONLY)
    await switched_off_after_the_hold(r, SWITCH2, ended, "the radiators alone: circuit 2 off")
    r.check(await phase_is(r, "idle"), f"circuit 2 idle: {await second(r)}")
    await at_curve(r, "the radiators alone")


async def nothing_told(r: Run) -> None:
    r.check(await told(r) == (False, None), f"nothing told of circuit 2: {await told(r)}")


async def given_back_alone(r: Run, since: float, fault: str) -> float:
    """Circuit 2 is given back for ``fault``, told by its alarm and its repair; when it was
    seen."""

    async def gone() -> bool:
        return (await second(r)).get("fault") is not None

    await r.ha.until(gone, FAULT_WITHIN_S, 5)
    at = time.time()
    found = (await second(r)).get("fault")
    r.check(found == fault, f"circuit 2 given back after {round(at - since)} s for: {found}")
    await r.ha.wait(STEP_S)
    alarm, text = await told(r)
    r.check(
        alarm and text is not None and text.startswith(LOST),
        f"told: the alarm {alarm}, the repair {text}",
    )
    return at


async def esphome_release(r: Run, since: float) -> list[float | bool]:
    """What gives circuit 2 back over ESPHome: the lowest water, its switch on, then the value the
    first circuit is released with, 0, as circuit 2's entity takes it."""
    least = mixing._number(await r.attr(WATER2, "min")) or 0.0
    release: list[float | bool] = [LOWEST, True, least]
    sent = values(r, since, WATER2, SWITCH2)
    r.check(sent[-3:] == release, f"circuit 2 given back as {release}: {sent[-4:]}")
    return release


# --- the scenarios ------------------------------------------------------------------------------


async def WD1(r: Run):
    """over ESPHome, the circuit the boiler mixes itself: both circuits call — its water written
    before its switch, the floor's water at its target, circuit 1 at the main curve; the floor
    alone — circuit 1 off once the hold of 15 minutes ends, circuit 2 goes on; the radiators
    alone — circuit 2 off once its hold ends; control switched off — both given back"""
    async with second_circuit(r, ESPHOME):
        t = await start(r, ALL)
        await runs(r, "both call")
        water_first(r, t)
        await at_curve(r, "both call")
        await floor_water(r, "both call")
        await rooms(r, FLOOR_ONLY)
        ended = await quiet(r, RADIATORS)
        await switched_off_after_the_hold(r, CH_SWITCH, ended, "the floor alone: circuit 1 off")
        await floor_water(r, "the floor alone")
        r.check(
            False not in values(r, t, SWITCH2) and await phase_is(r, "heating"),
            f"the floor alone: circuit 2 never switched off: {await second(r)}",
        )
        await only_the_radiators(r)
        await nothing_told(r)
        t = time.time()
        await r.switch(False)
        await r.ha.wait(STEP_S)
        await esphome_release(r, t)
        r.check(
            await _handed(r, t) and not await r.override(),
            f"circuit 1 handed back: {written(r, t, SETPOINT, CH_SWITCH)[-3:]}",
        )


async def WD2(r: Run):
    """over ESPHome, circuit 2 keeps an old value whatever is written: written again after two
    minutes, given back after two more — it alone, with its alarm and repair, and nothing more
    written to it —, while circuit 1 heats on; the device taking values again, control switched
    off and on takes circuit 2 again"""
    async with second_circuit(r, ESPHOME):
        await r.ha.call("number", "set_value", entity_id=WATER2, value=OLD_WATER)
        await r.sim("set_second_circuit", ignores_writes=True)
        t = await start(r, ALL)
        at = await given_back_alone(r, t, "not_shown")
        r.check(at - t >= 2 * CONFIRM_S - STEP_S, f"not before its two times: {round(at - t)} s")
        await esphome_release(r, t)
        await at_curve(r, "circuit 2 given back")
        since = time.time()
        await r.ha.wait(QUIET_S)
        r.check(
            values(r, since, WATER2, SWITCH2) == [],
            f"nothing more written to circuit 2: {values(r, since, WATER2, SWITCH2)}",
        )
        r.check(
            False not in values(r, t, CH_SWITCH) and await r.s("control_state") == "heating",
            f"circuit 1 heats on: {await r.s('control_state')}, {values(r, t, CH_SWITCH)}",
        )
        await r.sim("set_second_circuit", ignores_writes=False)
        await r.switch(False)
        await r.ha.wait(30)
        await start(r, ALL)
        await runs(r, "control off and on")
        await nothing_told(r)
        await floor_water(r, "taken again")


async def WD3(r: Run):
    """over ESPHome, the boiler says it has no second circuit: nothing written to it, told, while
    circuit 1 heats; says yes: taken by itself, the repair gone; has it and never runs it: this
    circuit alone given back, circuit 1 heats on"""
    async with second_circuit(r, ESPHOME):
        await r.sim("set_second_circuit", present=False)
        t = await start(r, ALL)

        async def said() -> bool:
            return (await told(r))[1] is not None

        await r.ha.until(said, FAULT_WITHIN_S, 5)
        await r.ha.wait(QUIET_S)
        alarm, text = await told(r)
        r.check(
            alarm and text == OUT_OF_REACH and (await second(r)).get("fault") == "not_present",
            f"told that the boiler has none: {alarm} {text}, {await second(r)}",
        )
        r.check(
            values(r, t, WATER2, SWITCH2) == [],
            f"nothing written to circuit 2: {values(r, t, WATER2, SWITCH2)}",
        )
        await at_curve(r, "the boiler has no second circuit")
        t = time.time()
        await r.sim("set_second_circuit", present=True)
        await reached(
            r, "the boiler says yes: taken by itself", lambda: phase_is(r, "heating"), 2 * STEP_S
        )
        water_first(r, t)
        await nothing_told(r)
        # Seen running once after each switching on: the fault begins with a new one.
        await r.switch(False)
        await r.ha.wait(30)
        await r.sim("set_second_circuit", runs=False)
        t = await start(r, ALL)
        await given_back_alone(r, t, "not_active")
        await esphome_release(r, t)
        await at_curve(r, "circuit 2 not run")
        r.check(False not in values(r, t, CH_SWITCH), "circuit 1 never switched off")


async def WD4(r: Run):
    """EMS-ESP's mixer module: both circuits call — its setpoint written before its pump goes on,
    the floor's water at its target, the boiler at the main curve; the floor alone — the boiler at
    the floor's water plus 5 °C once the hold ends; the radiators alone — the pump off once its
    hold ends; control switched off — the module at the lowest water with its pump on"""
    async with second_circuit(r, EMS_ESP):
        t = await start(r, ALL)
        await runs(r, "both call")
        water_first(r, t)
        await at_curve(r, "both call")
        await floor_water(r, "both call")
        curve, need = await curve_now(r), FLOOR_WATER + EXCESS_K
        if curve is None or curve <= need + 2 * ROUNDING_K:
            raise NotRun(f"the main curve {curve} is no warmer than the floor's need {need:g}")
        await rooms(r, FLOOR_ONLY)
        ended = await quiet(r, RADIATORS)

        async def at_need() -> bool:
            target, _reasons = await water(r)
            return target is not None and abs(target - need) <= ROUNDING_K

        took = await r.ha.until(at_need, HOLD_S + 600, 10)
        after_the_hold(
            r,
            f"the floor alone: the boiler at {need:g} °C ({await water(r)})",
            ended,
            None if took is None else time.time(),
        )
        ramped = await r.ha.until(lambda: _last_written(r, need), REACH_S, 10)  # down the ramp
        r.check(ramped is not None, f"written so: {values(r, ended, SETPOINT)[-3:]}")
        await floor_water(r, "the floor alone")
        r.check(False not in values(r, t, SWITCH2), "the pump never switched off")
        await only_the_radiators(r)
        await nothing_told(r)
        t = time.time()
        await r.switch(False)
        await r.ha.wait(2 * STEP_S)
        r.check(
            values(r, t, WATER2)[-1:] == [LOWEST] and await r.s(SWITCH2) == "on",
            f"the module left at the lowest water, its pump on: {values(r, t, WATER2, SWITCH2)}",
        )


async def WD5(r: Run):
    """EMS-ESP's mixer module keeps an old value, in weather whose main curve is above the floor's
    highest: circuit 2 alone is given back — the lowest water written three times at most, told by
    its alarm and repair —, and as the module may hold too warm a water, every setpoint written to
    the boiler from then on is at most the floor's highest, circuit 1 heating on"""
    async with second_circuit(r, EMS_ESP):
        await r.ha.call("number", "set_value", entity_id=WATER2, value=OLD_WATER)
        await r.sim("set_second_circuit", ignores_writes=True)
        # EMS-ESP has one entity for the module's setpoint, and it shows the module's own report.
        await r.ha.call("number", "set_value", entity_id=WATER2, value=FLOOR_WATER)
        shown = mixing._number(await r.s(WATER2))
        if shown != OLD_WATER:
            raise NotRun(
                f"the simulator's module keeps {OLD_WATER:g} °C while its setpoint entity shows "
                f"{shown}: the plugin reads that entity as the module's report, so it cannot see "
                "the old value"
            )
        try:
            await r.sim("set_outdoor", temperature=COLD)
            t = await start(r, ALL)
            at = await given_back_alone(r, t, "not_shown") + CAP_WITHIN_S
            watched = await r.ha.until(lambda: _capped(r, at), SETTLE_S, 10)
            await r.ha.wait(QUIET_S)
            sent = values(r, at, SETPOINT)
            curve = await curve_now(r)
            r.check(
                watched is not None and curve is not None and curve > FLOOR_MAX + HELD_K,
                f"the boiler's water rose to the floor's highest, {FLOOR_MAX:g}, the curve {curve}",
            )
            r.check(
                bool(sent) and max(sent) <= FLOOR_MAX,
                f"never above it since: {sorted(set(sent))[-3:]}",
            )
            lowest = [v for v in values(r, t, WATER2) if v == LOWEST]
            r.check(1 <= len(lowest) <= 3, f"the lowest water written {len(lowest)} times")
            r.check(
                await r.s("control_state") == "heating" and await r.override(),
                f"circuit 1 heats on: {await r.s('control_state')}",
            )
        finally:
            await r.sim("set_outdoor", temperature=3.0)


async def WD6(r: Run):
    """over ESPHome, circuit 2's entities out of reach while both heat: told after three minutes
    by its alarm and repair, circuit 1 heats on; in reach again: taken by itself with its water,
    and nothing told any more"""
    async with second_circuit(r, ESPHOME):
        t = await start(r, ALL)
        await runs(r, "both call")
        await at_curve(r, "both call")
        lost = time.time()
        await r.sim("set_second_circuit", available=False)

        async def said() -> bool:
            return (await told(r))[1] is not None

        await r.ha.until(said, OWED_S + 2 * STEP_S, 5)
        after = time.time() - lost
        await r.ha.wait(STEP_S)
        alarm, text = await told(r)
        r.check(
            alarm and text == OUT_OF_REACH and after >= OWED_S - STEP_S,
            f"told after {round(after)} s that it is out of reach: the alarm {alarm}, {text}",
        )
        await at_curve(r, "circuit 2 out of reach")
        r.check(
            False not in values(r, t, CH_SWITCH), f"circuit 1 never off: {values(r, t, CH_SWITCH)}"
        )
        t = time.time()
        await r.sim("set_second_circuit", available=True)
        await runs(r, "in reach again")
        r.check(
            values(r, t, WATER2)[-1:] == [FLOOR_WATER],
            f"its water written again: {values(r, t, WATER2, SWITCH2)}",
        )
        await r.ha.wait(STEP_S)
        await nothing_told(r)
        await floor_water(r, "in reach again")


async def _last_written(r: Run, value: float) -> bool:
    return values(r, 0, SETPOINT)[-1:] == [value]


async def _capped(r: Run, since: float) -> bool:
    return any(abs(value - FLOOR_MAX) <= WRITTEN_K for value in values(r, since, SETPOINT))


def _register() -> None:
    new = {f.__name__: f for f in (WD1, WD2, WD3, WD4, WD5, WD6)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)
    SCENARIO_ROLES.update(dict.fromkeys(new, frozenset({"entity"})))


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
