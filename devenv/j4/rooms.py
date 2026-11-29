"""J4's scenarios for a room's own devices (I12.26, docs/en/development/plans/plan-0.2-i12.md), on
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
VT's safety rule watches too.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/rooms.py ID...
"""

from __future__ import annotations

import asyncio
import contextlib
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from run import SCENARIOS, NotRun, Run, main
from walk import set_vt_fields

BEDROOM = "zone_bedroom"
BATH = "zone_bath"
BATH_WINDOW = f"binary_sensor.boiler_sim_{BATH}_window"
BATH_SHORT = 24.0  # the bath's setpoint while W2 runs: 2 K above its base, so it is the shortest
SAFETY_MIN = 10  # the bedroom's own safety delay while T3 runs; the bench's zones keep 1440
OUTDOOR = 3.0  # the simulator's outdoor temperature, nudged by 0.1 K a minute while T3 runs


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


async def nudge_outdoor(r: Run) -> None:
    """The outdoor temperature moved by 0.1 K every minute: VT's safety rule takes a steady
    outdoor sensor for a dead one too, and T3's delay is short."""
    step = 0
    while True:
        step += 1
        await r.sim("set_outdoor", temperature=OUTDOOR + 0.1 * (step % 2))
        await asyncio.sleep(60)


async def T3(r: Run):
    """VT's safety mode (I12.10, L25): the bedroom's thermometer frozen — still available, no
    longer updated — with that zone's safety delay at 10 min through VT's own form: VT puts the
    zone in safety mode, and the plugin stops trusting that room alone, its thermometer still
    available; thawed and moved, VT leaves safety mode and the room is trusted again; the
    zone's settings put back"""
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
        await r.sim("freeze_room_sensor", zone=BEDROOM, frozen=False)
        with contextlib.suppress(Exception):
            await set_vt_fields(
                r.ha.rest, entry["entry_id"], "advanced", {"use_advanced_central_config": True}
            )
        await r.sim("set_outdoor", temperature=OUTDOOR)
        await r.switch(False)
        await r.zones()


SCENARIOS.update({f.__name__: f for f in (T2, T3, W2)})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
