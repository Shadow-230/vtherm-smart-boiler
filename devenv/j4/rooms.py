"""J4's scenarios for a room's own devices (I12.26, docs/en/development/plans/plan-i12-vtherm-api.md), on
the gateway instance: a room's thermometer failing and a room's window opening, through the
simulator's ``fail_room_sensor`` and ``set_window``.

The plugin trusts a room only on sound readings (I12.10): a room whose thermometer is unavailable
is listed in the control state's ``room_sensor_lost_zones`` and judges nothing of the curve. A
room VT holds off for a window, or whose window sensor VT reads is on, is left out of the
circuit's critical zone while open, and after it closes while it is still warming back (the
critical zone's window rule). W2 needs VT's bath zone to read its window sensor
(``docs/en/testing/test-environment.md`` §4 item 2); without it, it is not run. T3 brings VT's own
safety mode about: the bedroom's thermometer frozen — still available — with that zone's safety
delay shortened through VT's own form for the scenario, and the outdoor sensor kept moving, which
VT's safety rule watches too. T6 (W21) loses the outdoor sensor instead: the plugin warns before
VT cuts the bedroom's heat, and goes on until the sensor gives a new value.

The thermostats VT's central boiler does not count (I14.8; J4 on qas 478f7da did the second by
hand): T4 makes a room with two devices under a VT parent — a thermostat for the living room's
second device (``input_boolean.j4_living_heater``) and a parent over it and the room's valve
thermostat, through VT's own flow (``setup_instance.vt_device``, ``vt_parent``) — and removes
both after; T5 leaves the bath outside the boiler on purpose through the plugin's repair, and
undoes it in VT and in the circuit's form. Both read the rooms by their real entity IDs from the
Boiler page's installation command, and the circuit's mark from its own form — the plugin's
diagnostics redact entity IDs (L28, J4 on qas 65d4f8d) —, and hold the diagnostics' counts to
them.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/rooms.py ID...
"""

from __future__ import annotations

import asyncio
import contextlib
import sys
from collections.abc import Awaitable, Callable

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from run import SCENARIOS, ZONES, NotRun, Run, main
from setup_instance import VT, run_flow, vt_device, vt_parent
from walk import options_shown, page_view, save_options, set_vt_fields

BEDROOM = "zone_bedroom"
BATH = "zone_bath"
BATH_WINDOW = f"binary_sensor.boiler_sim_{BATH}_window"
BATH_SHORT = 24.0  # the bath's setpoint while W2 runs: 2 K above its base, so it is the shortest
SAFETY_MIN = 10  # the bedroom's own safety delay while T3 runs; the bench's zones keep 1440
OUTDOOR = 3.0  # the simulator's outdoor temperature, nudged by 0.1 K a minute while T3 runs
# L47 (J4 on qas 69ece67, codes r and s): VT enters its safety mode only while the zone heats at
# its safety minimum or above (VT 10.6.5 ``feature_safety_manager.py``: the algorithm's
# ``calculated_on_percent`` against ``safety_min_on_percent``). A bedroom at its target, or a
# learned SmartPI at 0.45 against 0.5, gave VT nothing to do. T3 sets the bedroom this far under
# its target after the clean state, and waits up to CALLING_WITHIN_S for VT's duty to reach the
# minimum before it freezes the thermometer.
COLD_K = 2.0
OUTDOOR_ISSUE = "vt_outdoor_silent"  # W21: the plugin's repair issue, with its entry's ID after
CALLING_WITHIN_S = 600.0


async def lost_rooms(r: Run) -> set[str]:
    return set(await r.attr("control_state", "room_sensor_lost_zones") or [])


async def T2(r: Run):
    """a room's thermometer fails (I12.10): that room alone is no longer trusted while control
    goes on; trusted again once its sensor reports"""
    bedroom = f"climate.{BEDROOM}"
    await r.zones()
    await r.switch(True)
    await r.ha.wait(60)
    # After a restart a room stays untrusted until VT measures it again (I12.10): the rooms
    # already untrusted are noted, and only the bedroom's change is judged.
    before = await lost_rooms(r)
    r.note(f"untrusted before: {sorted(before)}")
    try:
        await r.sim("fail_room_sensor", zone=BEDROOM)

        async def lost() -> bool:
            return bedroom in await lost_rooms(r)

        got = await r.ha.until(lost, 120, 5)
        now = await lost_rooms(r)
        r.check(
            got is not None and now - before == {bedroom},
            f"the bedroom alone untrusted after {got and round(got)} s: {sorted(now)}",
        )
        state = await r.s("control_state")
        r.check(state in ("heating", "idle"), f"control goes on: {state}")
        r.check(await r.s("alarm_no_zone_known") == "off", "no alarm for the other rooms")
    finally:
        await r.sim("fail_room_sensor", zone=BEDROOM, failed=False)

    async def trusted() -> bool:
        return bedroom not in await lost_rooms(r)

    back = await r.ha.until(trusted, 600, 10)
    r.check(back is not None, f"the bedroom trusted again ({back and round(back)} s)")


async def vt_window(r: Run) -> dict:
    """VT's window state of the bath zone, as its climate shows it (VT 10.6.5
    ``feature_window_manager.py``): empty where VT reads no window for it."""
    attributes = (await r.ha.state(f"climate.{BATH}") or {}).get("attributes") or {}
    return attributes.get("window_manager") or {}


async def W2(r: Run):
    """a window opens in the critical room (I12.10): VT sees it, and the room is no longer the
    circuit's critical zone while it is open; closed again, it is the critical zone again once it
    warms back"""
    bath = f"climate.{BATH}"
    if (await vt_window(r)).get("window_sensor_entity_id") != BATH_WINDOW:
        raise NotRun(
            f"VT's bath zone reads no window sensor {BATH_WINDOW} (test-environment.md §4 item 2)"
        )

    async def critical() -> str | None:
        return await r.attr("critical_zone", "zone")

    async def bath_critical() -> bool:
        return await critical() == bath

    async def bath_not_critical() -> bool:
        return await critical() != bath

    async def vt_sees_it() -> bool:
        return (await vt_window(r)).get("window_state") == "on"

    await r.zones()
    try:  # the bath's setpoint put back whatever happens
        await r.ha.call("climate", "set_temperature", entity_id=bath, temperature=BATH_SHORT)
        await r.switch(True)
        got = await r.ha.until(bath_critical, 900, 15)
        r.check(got is not None, f"the bath, set {BATH_SHORT} °C, critical: {await critical()}")
        try:
            await r.sim("set_window", zone=BATH)
            moved = await r.ha.until(bath_not_critical, 120, 5)
            r.check(
                moved is not None,
                f"window open: the bath not critical after {moved and round(moved)} s ({await critical()})",
            )
            seen = await r.ha.until(vt_sees_it, 120, 5)  # VT's window delay, 30 s by default
            r.check(seen is not None, f"VT sees the window: {await vt_window(r)}")
            await r.ha.wait(300)
            r.check(await bath_not_critical(), f"still not critical while open: {await critical()}")
        finally:
            await r.sim("set_window", zone=BATH, open=False)
        back = await r.ha.until(bath_critical, 3600, 30)
        r.check(
            back is not None,
            f"closed: the bath critical again once it warms back ({back and round(back / 60)} min)",
        )
    finally:
        await r.zones()


async def vt_safety(r: Run, zone: str) -> str | None:
    """VT's safety state of a zone, as its climate shows it (VT 10.6.5
    ``feature_safety_manager.py``): "on" in safety mode."""
    attributes = (await r.ha.state(f"climate.{zone}") or {}).get("attributes") or {}
    return (attributes.get("safety_manager") or {}).get("safety_state")


async def zone_duty(r: Run, zone: str) -> tuple[float | None, float | None]:
    """A VT zone's duty and its safety minimum (0–1), as its climate shows them (VT 10.6.5:
    ``on_percent``, and ``safety_manager.safety_min_on_percent`` where safety is configured)."""
    attributes = (await r.ha.state(f"climate.{zone}") or {}).get("attributes") or {}

    def number(value: object) -> float | None:
        return float(value) if isinstance(value, (int, float)) else None

    minimum = (attributes.get("safety_manager") or {}).get("safety_min_on_percent")
    return number(attributes.get("on_percent")), number(minimum)


async def calls_at_safety_minimum(r: Run, zone: str) -> bool:
    """L47: the zone's duty at VT's safety minimum or above — VT can then enter safety mode."""
    duty, minimum = await zone_duty(r, zone)
    return duty is not None and minimum is not None and duty >= minimum


async def nudge_outdoor(r: Run) -> None:
    """The outdoor temperature moved by 0.1 K every minute: VT's safety rule takes a steady
    outdoor sensor for a dead one too, and T3's delay is short."""
    step = 0
    while True:
        step += 1
        await r.sim("set_outdoor", temperature=OUTDOOR + 0.1 * (step % 2))
        await asyncio.sleep(60)


async def put_safety_back(r: Run, entry_id: str) -> None:
    """What T3 and T6 change of VT's safety rule put back, each step whatever became of the one
    before: the outdoor sensor, the bedroom's thermometer, its safety delay from VT's central
    settings again, the outdoor temperature. A step that fails is a failed check: the bench's
    base check reads none of VT's settings, and a bedroom left at 10 minutes would go into VT's
    safety mode in the scenarios after."""
    central = {"use_advanced_central_config": True}

    async def delay_back() -> None:
        if not await set_vt_fields(r.ha.rest, entry_id, "advanced", central):
            raise RuntimeError("VT's form took no answer")

    steps: tuple[tuple[str, Callable[[], Awaitable[object]]], ...] = (
        ("the outdoor sensor", lambda: r.sim("fail_signal", signal="outdoor", failed=False)),
        (
            "the bedroom's thermometer",
            lambda: r.sim("freeze_room_sensor", zone=BEDROOM, frozen=False),
        ),
        ("the bedroom's safety delay", delay_back),
        ("the outdoor temperature", lambda: r.sim("set_outdoor", temperature=OUTDOOR)),
    )
    for what, step in steps:
        try:
            await step()
        except Exception as err:
            r.check(False, f"{what} NOT put back, do it by hand before the next run: {err!r}")


async def T3(r: Run):
    """VT's safety mode (I12.10, L25): the bedroom 2 K under its target until VT's duty there
    reaches its safety minimum (L47), then its thermometer frozen — still available, no longer
    updated — with that zone's safety delay at 10 min through VT's own form: VT puts the zone in
    safety mode, and the plugin stops trusting that room alone, its thermometer still available;
    thawed and moved, VT leaves safety mode and the room is trusted again; the zone's settings
    put back"""
    bedroom = f"climate.{BEDROOM}"
    sensor = f"sensor.boiler_sim_{BEDROOM}_temperature"
    entry = await r.ha.entry("versatile_thermostat", BEDROOM)
    own = {"use_advanced_central_config": False, "safety_delay_min": SAFETY_MIN}
    nudger: asyncio.Task | None = None

    async def in_safety() -> bool:
        return await vt_safety(r, BEDROOM) == "on"

    async def out_of_safety() -> bool:
        return await vt_safety(r, BEDROOM) == "off"

    try:
        if not await set_vt_fields(r.ha.rest, entry["entry_id"], "advanced", own):
            raise NotRun("VT's bedroom offers no safety delay of its own in its advanced form")
        nudger = asyncio.ensure_future(nudge_outdoor(r))
        await r.ha.wait(60)  # VT reloads the zone
        await r.zones()
        await r.switch(True)
        await r.ha.wait(60)
        r.check(
            await vt_safety(r, BEDROOM) == "off",
            f"no safety mode first: {await vt_safety(r, BEDROOM)}",
        )
        before = await lost_rooms(r)
        # L47: VT's safety needs the zone heating at its safety minimum; checked before the
        # freeze, after the clean state, which puts every room back at its target.
        cold = dict(ZONES)[BEDROOM] - COLD_K
        await r.sim("set_room_temperature", zone=BEDROOM, temperature=cold)
        calling = await r.ha.until(
            lambda: calls_at_safety_minimum(r, BEDROOM), CALLING_WITHIN_S, 15
        )
        duty, minimum = await zone_duty(r, BEDROOM)
        if not r.check(
            calling is not None,
            f"the bedroom calls at VT's safety minimum or above before the freeze, at "
            f"{cold:g} °C: duty {duty}, minimum {minimum} "
            f"({'not within ' + str(round(CALLING_WITHIN_S)) if calling is None else round(calling)} s)",
        ):
            return
        await r.sim("freeze_room_sensor", zone=BEDROOM)
        got = await r.ha.until(in_safety, (SAFETY_MIN + 10) * 60, 15)
        r.check(got is not None, f"VT's safety mode after {got and round(got / 60)} min")
        shown = (await r.ha.state(sensor) or {}).get("state")
        r.check(
            shown not in (None, "unknown", "unavailable"), f"the thermometer available: {shown}"
        )

        async def untrusted() -> bool:
            return bedroom in await lost_rooms(r)

        lost = await r.ha.until(untrusted, 120, 5)
        now = await lost_rooms(r)
        r.check(
            lost is not None and now - before == {bedroom},
            f"the bedroom alone untrusted: {sorted(now)} (before {sorted(before)})",
        )
        await r.sim("freeze_room_sensor", zone=BEDROOM, frozen=False)
        moved = float(shown) + 0.1 if shown not in (None, "unknown", "unavailable") else 19.6
        await r.sim("set_room_temperature", zone=BEDROOM, temperature=moved)
        left = await r.ha.until(out_of_safety, 900, 15)
        r.check(left is not None, "VT leaves safety mode once the room is measured again")

        async def trusted() -> bool:
            return bedroom not in await lost_rooms(r)

        back = await r.ha.until(trusted, 600, 10)
        r.check(back is not None, f"the bedroom trusted again ({back and round(back)} s)")
    finally:
        if nudger is not None:
            nudger.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await nudger
        await put_safety_back(r, entry["entry_id"])
        await r.switch(False)
        await r.zones()


async def outdoor_issue(r: Run) -> bool:
    """Whether Home Assistant shows the plugin's repair issue about VT's silent outdoor sensor."""
    return any(
        str(issue.get("issue_id", "")).startswith(OUTDOOR_ISSUE) for issue in await r.ha.issues()
    )


async def T6(r: Run):
    """the outdoor sensor VT watches is lost (W21): with the bedroom's safety delay at 10 min and
    the room 2 K under its target, the plugin's warning and its repair issue come about halfway
    to the delay, before VT cuts the room's heat; once VT has cut it, the room is named and the
    warning goes on; the sensor back, both go"""
    alarm = "alarm_outdoor_silent"
    entry = await r.ha.entry("versatile_thermostat", BEDROOM)
    own = {"use_advanced_central_config": False, "safety_delay_min": SAFETY_MIN}
    nudger: asyncio.Task | None = None

    async def stop_nudging() -> None:
        nonlocal nudger
        if nudger is not None:
            nudger.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await nudger
            nudger = None

    async def warned() -> bool:
        return await r.s(alarm) == "on" and await outdoor_issue(r)

    async def quiet() -> bool:
        return await r.s(alarm) == "off" and not await outdoor_issue(r)

    async def held() -> bool:
        return bool(await r.attr(alarm, "rooms_held"))

    try:
        # The bench's outdoor value stands still, so its clock may be old as VT reloads the room:
        # it moves from before the save.
        nudger = asyncio.ensure_future(nudge_outdoor(r))
        if not await set_vt_fields(r.ha.rest, entry["entry_id"], "advanced", own):
            raise NotRun("VT's bedroom offers no safety delay of its own in its advanced form")
        await r.ha.wait(60)  # VT reloads the zone
        await r.zones()
        cold = dict(ZONES)[BEDROOM] - COLD_K
        await r.sim("set_room_temperature", zone=BEDROOM, temperature=cold)
        calling = await r.ha.until(
            lambda: calls_at_safety_minimum(r, BEDROOM), CALLING_WITHIN_S, 15
        )
        if not r.check(calling is not None, f"the bedroom calls at VT's safety minimum: {calling}"):
            return
        r.check(await quiet(), f"no warning first: {await r.s(alarm)}")
        await r.sim("set_room_temperature", zone=BEDROOM, temperature=cold + 0.1)
        await stop_nudging()
        await r.sim("fail_signal", signal="outdoor")
        await r.sim("freeze_room_sensor", zone=BEDROOM)
        got = await r.ha.until(warned, SAFETY_MIN * 60, 5)
        state = await vt_safety(r, BEDROOM)
        r.check(
            got is not None and got >= SAFETY_MIN * 30 - 60 and state == "off",
            f"warned after {got and round(got / 60, 1)} min, VT's safety mode {state}",
        )
        r.check(not await held(), f"no room cut yet: {await r.attr(alarm, 'rooms_held')}")
        cut = await r.ha.until(held, (SAFETY_MIN + 10) * 60, 15)
        r.check(
            cut is not None and await vt_safety(r, BEDROOM) == "on",
            f"VT cut the bedroom, which the warning names: {await r.attr(alarm, 'rooms_held')}",
        )
        await r.ha.wait(600)
        r.check(await warned() and await held(), "10 min on, the warning and its issue still there")
        await r.sim("fail_signal", signal="outdoor", failed=False)
        nudger = asyncio.ensure_future(nudge_outdoor(r))
        await r.sim("freeze_room_sensor", zone=BEDROOM, frozen=False)
        gone = await r.ha.until(quiet, 300, 5)
        r.check(gone is not None, f"the sensor back: both gone after {gone and round(gone)} s")
    finally:
        await stop_nudging()
        await put_safety_back(r, entry["entry_id"])
        await r.zones()


SCENARIOS.update({f.__name__: f for f in (T2, T3, T6, W2)})


# --- I14.8: thermostats VT's central boiler does not count (T4, T5) ---------------------------

PLUGIN = "vtherm_smart_boiler"
LIVING = "zone_living"
LIVING_THERMOMETER = f"sensor.boiler_sim_{LIVING}_temperature"
# T4: a second device in the living room (devenv/config/configuration.yaml), its thermostat, and
# a parent over it and the room's valve thermostat — made for the scenario, removed after.
LIVING_HEATER = "input_boolean.j4_living_heater"
HEATER = "zone_living_heater"
PARENT = "zone_living_room"
PARENT_SETPOINT = 24.0  # above every other room's: the living room is the critical one
NOT_COUNTED = "vt_thermostats_not_counted_"
# T5: VT's tick "Used by central boiler", in a thermostat's main form (VT 10.6.5).
UNTICKED = {"used_by_controls_central_boiler": False}
TICKED = {"used_by_controls_central_boiler": True}
OUTSIDE = "outside_boiler"  # the circuit's list of zones outside the boiler on purpose
NOT_OUTSIDE: dict[str, list[str]] = {OUTSIDE: []}  # emptied in the circuit's form
CIRCUIT = "circuit_1"  # the bench's one circuit, its item in the options' menu
REPAIR = "/api/repairs/issues/fix"
DIAGNOSTICS = "/api/diagnostics/config_entry/{entry_id}"


def heater_steps() -> list:
    return vt_device(HEATER, LIVING_HEATER, LIVING_THERMOMETER)


def parent_steps() -> list:
    return vt_parent(PARENT, [f"climate.{LIVING}", f"climate.{HEATER}"], LIVING_THERMOMETER)


async def outside_boiler(rest, issue_id: str, zones: list[str]) -> dict:
    """The repair "thermostats VT's central boiler does not count" walked as a user walks it:
    ``zones`` marked outside the boiler on purpose. The flow's last answer; a flow that did not
    end is closed."""
    _status, d = await rest("POST", REPAIR, {"handler": PLUGIN, "issue_id": issue_id})
    if d.get("type") == "form" and d.get("step_id") == "choose":
        _status, d = await rest("POST", f"{REPAIR}/{d['flow_id']}", {OUTSIDE: zones})
    if d.get("type") == "form" and d.get("flow_id"):
        await rest("DELETE", f"{REPAIR}/{d['flow_id']}", None)
    return d


async def not_counted_issue(r: Run, entity: str | None = None) -> dict | None:
    """An issue "not counted" — one per thermostat: the one naming ``entity`` where given, else
    the first."""
    return next(
        (
            i
            for i in await r.ha.issues()
            if i["issue_id"].startswith(NOT_COUNTED)
            and (
                entity is None or (i.get("translation_placeholders") or {}).get("entity") == entity
            )
        ),
        None,
    )


async def diagnostics(r: Run) -> dict:
    """The plugin's diagnostics. Redacted: every entity ID in them is ``entity_N`` (L28), so
    only their counts are compared."""
    entry = await r.ha.entry(PLUGIN)
    _status, found = await r.ha.rest("GET", DIAGNOSTICS.format(entry_id=entry["entry_id"]))
    data = found.get("data") if isinstance(found, dict) else None
    return data if isinstance(data, dict) else {}


async def page_rooms(r: Run) -> list[str]:
    """The plugin's rooms by their real entity IDs, as the Boiler page reads them — its
    installation command names each room (``room_names``, ``coordinator.link.rooms()``); the
    diagnostics redact them (L28). Read once the entry runs."""
    view = await page_view(r.ha.ws_cmd)
    return sorted(view.get("room_names") or {})


async def counts(r: Run) -> tuple[int, int]:
    """The diagnostics' counts: the rooms, and the thermostats VT hands over that its central
    boiler does not count, parents and those marked outside the boiler left out."""
    found = await diagnostics(r)
    return len(found.get("rooms") or []), len(found.get("thermostats_not_counted") or [])


async def marked_outside(r: Run, entry_id: str) -> list[str] | None:
    """The zones the circuit marks outside the boiler on purpose, as its own form shows them —
    read from the stored options through the options flow, closed without a save; ``None``
    where the menu offers no circuit. A form that asks nothing of it marks none."""
    form = await options_shown(r.ha.rest, entry_id, CIRCUIT)
    return None if form is None else sorted(form.get(OUTSIDE) or [])


async def named_not_counted(r: Run) -> str:
    """The thermostats the issues "not counted" name — one issue each — by their names, as the
    user reads them; empty without any."""
    names = [
        (i.get("translation_placeholders") or {}).get("zone") or ""
        for i in await r.ha.issues()
        if i["issue_id"].startswith(NOT_COUNTED)
    ]
    return ", ".join(sorted(name for name in names if name))


async def check_parent(r: Run, before: list[str], not_counted_before: int) -> None:
    """T4's rooms once the parent and its second child are made (L28: each check can fail):
    the two children rooms, the parent not — the rooms before and the second child, by the
    page's real entity IDs —; the diagnostics count as many rooms, and no more thermostats not
    counted than before; the issue "not counted" names no parent."""
    living, heater, parent = (f"climate.{z}" for z in (LIVING, HEATER, PARENT))
    rooms = await page_rooms(r)
    r.check(
        living in rooms and parent not in rooms and set(rooms) == {*before, heater},
        f"the children are rooms, the parent is not: {rooms} (before {before})",
    )
    counted, not_counted = await counts(r)
    r.check(
        counted == len(rooms) and not_counted == not_counted_before,
        f"the parent is no forgotten tick: the diagnostics count {counted} rooms ({len(rooms)} "
        f"on the page), {not_counted} thermostats not counted ({not_counted_before} before)",
    )
    named = await named_not_counted(r)
    r.check(PARENT not in named, f"no issue for the parent: {named or None}")


async def check_outside(r: Run, entry_id: str, before: list[str]) -> None:
    """T5's rooms once the repair marked the bath outside the boiler (L28: each check can
    fail): the circuit's form shows it marked; the bath is no room, every other room still is;
    the diagnostics count as many rooms as the page."""
    bath = f"climate.{BATH}"
    marked = await marked_outside(r, entry_id)
    r.check(marked == [bath], f"marked outside the boiler on its circuit: {marked}")
    rooms = await page_rooms(r)
    counted, _not_counted = await counts(r)
    r.check(
        bath not in rooms and set(rooms) == set(before) - {bath} and counted == len(rooms),
        f"no room: {rooms} (before {before}; the diagnostics count {counted})",
    )


async def check_undone(r: Run, entry_id: str, before: list[str]) -> None:
    """T5's end, its tick put back in VT and the mark emptied (L28: each check can fail): the
    circuit marks no zone, the rooms are those before — the bath a room again —, the
    diagnostics count as many."""
    bath = f"climate.{BATH}"
    marked = await marked_outside(r, entry_id)
    r.check(marked == [], f"no zone marked outside the boiler: {marked}")
    rooms = await page_rooms(r)
    counted, _not_counted = await counts(r)
    r.check(
        bath in rooms and rooms == before and counted == len(rooms),
        f"the bath a room again: {rooms} (before {before}; the diagnostics count {counted})",
    )


async def _remove_vt(r: Run, titles: tuple[str, ...]) -> list[str]:
    """VT's entries of these titles removed, the parent first; their titles."""
    _status, entries = await r.ha.rest("GET", "/api/config/config_entries/entry")
    removed: list[str] = []
    for title in titles:
        for e in entries:
            if e["domain"] == VT and e.get("title") == title:
                await r.ha.rest("DELETE", f"/api/config/config_entries/entry/{e['entry_id']}")
                removed.append(title)
    return removed


async def T4(r: Run):
    """I14.8: a room with two devices under a VT parent — the living room's valve thermostat and
    a second device's (an over_switch on input_boolean.j4_living_heater, counted by VT's central
    boiler), the parent an over_climate over both, not counted: the plugin counts the two
    children as rooms, not the parent, raises no issue for it, names the room by the parent (the
    critical zone, the living room at 24 °C on the parent) and controls on; both thermostats made
    for the scenario through VT's own flow and removed after"""
    if await r.ha.state(LIVING_HEATER) is None:
        raise NotRun(f"no {LIVING_HEATER}: deploy the instance with this commit's configuration")
    living, heater, parent = (f"climate.{z}" for z in (LIVING, HEATER, PARENT))
    left = await _remove_vt(r, (PARENT, HEATER))  # a run that stopped half-way
    if left:
        r.note(f"removed first, left by an earlier run: {left}")
        await r.ha.wait(30)
    before = await page_rooms(r)
    _counted, not_counted_before = await counts(r)
    try:
        await run_flow(r.ha.rest, VT, heater_steps())
        await r.ha.wait(30)  # VT starts the thermostat and hands it over
        await run_flow(r.ha.rest, VT, parent_steps())
        await r.ha.wait(60)
        await r.zones()
        await r.ha.call("climate", "set_hvac_mode", entity_id=parent, hvac_mode="heat")
        await r.ha.call("climate", "set_temperature", entity_id=parent, temperature=PARENT_SETPOINT)
        await r.switch(True)
        await r.ha.wait(120)
        await check_parent(r, before, not_counted_before)

        async def living_critical() -> bool:
            return await r.attr("critical_zone", "zone") in (living, heater)

        got = await r.ha.until(living_critical, 900, 15)
        r.check(
            got is not None and await r.s("critical_zone") == PARENT,
            f"the living room critical, named by its parent: {await r.s('critical_zone')} "
            f"({await r.attr('critical_zone', 'zone')})",
        )
        r.check(await r.override(), "control holds the boiler")
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        removed = await _remove_vt(r, (PARENT, HEATER))
        r.note(f"removed: {removed}")
        await r.ha.wait(30)
        await r.ha.call("input_boolean", "turn_off", entity_id=LIVING_HEATER)
        await r.zones()


async def T5(r: Run):
    """I14.8: a zone left outside the boiler on purpose (a radiator kept open as the circuit's
    bypass, say) through the repair — the bath unticked in VT's own form: the repair "not
    counted" names it; its form marks it outside the boiler on the circuit; the issue goes, the
    bath is no room — not the critical zone though it is set 2 K higher than its base — and
    control goes on; at the end the tick put back in VT and the mark emptied in the circuit's
    form, the bath a room again"""
    bath = f"climate.{BATH}"
    vt_bath = await r.ha.entry(VT, BATH)
    entry_id = (await r.ha.entry(PLUGIN))["entry_id"]
    before = await page_rooms(r)
    if bath not in before:
        raise NotRun(f"the bath is no room before T5: {before}")
    try:
        if not await set_vt_fields(r.ha.rest, vt_bath["entry_id"], "main", UNTICKED):
            raise NotRun('VT\'s bath form asks no "Used by central boiler"')

        async def named() -> bool:
            return BATH in await named_not_counted(r)

        got = await r.ha.until(named, 600, 15)
        r.check(got is not None, f"the repair names the bath ({got and round(got)} s)")
        issue = await not_counted_issue(r, bath)
        if issue is None:
            return
        done = await outside_boiler(r.ha.rest, issue["issue_id"], [bath])
        r.check(done.get("type") == "create_entry", f"the repair saved: {done.get('type')}")
        await r.ha.wait(30)  # the entry reloads with its circuit
        r.ent.update(await r.ha.entities())

        async def gone() -> bool:
            return await not_counted_issue(r, bath) is None

        r.check(await r.ha.until(gone, 300, 15) is not None, "the issue goes")
        await check_outside(r, entry_id, before)
        await r.zones()
        await r.ha.call("climate", "set_temperature", entity_id=bath, temperature=BATH_SHORT)
        await r.switch(True)
        await r.ha.wait(600)
        critical = await r.attr("critical_zone", "zone")
        r.check(critical not in (None, bath), f"the bath is never the critical zone: {critical}")
        r.check(await r.override(), "control holds the boiler")
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        with contextlib.suppress(Exception):
            await set_vt_fields(r.ha.rest, vt_bath["entry_id"], "main", TICKED)
        await r.ha.wait(30)
        await save_options(r.ha.rest, entry_id, NOT_OUTSIDE, (CIRCUIT,))
        await r.ha.wait(30)
        r.ent.update(await r.ha.entities())
        await check_undone(r, entry_id, before)
        await r.zones()


def _register() -> None:
    new = {f.__name__: f for f in (T4, T5)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
