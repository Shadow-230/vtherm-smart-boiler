"""J4's scenarios for VT's central boiler deciding whether the boiler heats (I12.8, I12.27,
docs/en/development/plans/plan-i12-vtherm-api.md), on the gateway instance.

VT's central boiler switches the helper ``input_boolean.j4_vt_central_boiler`` once enough rooms
call — its device threshold, a number entity of VT's central configuration found by its unique
ID — and the plugin follows the helper. "Gives no heat" (binary sensor ``no_heat``) is on while a
room calls and the boiler gives none, with its ``reason``, and off while no room calls (I13.1).
VT's settings are changed through VT's own options flow, as a user changes them (``walk.py``
``set_vt_fields``), and put back after each scenario. The blockers ``no_vt_boiler_helper`` and
``vt_boiler_helper_missing`` cannot be brought about here — the plugin's form takes only a helper
that exists — nor ``vt_central_boiler_not_set``, which VT's form saves only with its commands:
they stay checks by hand, as an entry from before I12 does.

I23 (docs/en/development/plans/plan-i23-activation-delay.md): VT's activation delay while the plugin heats is
held through (V6; ``delay_hold``, which ``paths.py`` R19 runs on the relay path); while it does not
heat, VT's delay holds the start as before (V3; ``delay_start``, which ``paths.py`` R18 runs on
the relay path). A restart while heating is not among them: when
VT, starting, waits its delay against the plugin's recognition period is VT's own timing, which
the runner cannot bring about; the in-process tests cover it.

I26 (docs/en/development/plans/plan-i26-off-hold.md): both holds run only while heat flows — the flame
burning without hot water — and end at the plugin's step where the flame goes out; the hold's
length is the one Control state shows (``Run.vt_off_hold``). ``delay_hold`` waits for the burner
burning before VT's "off" and judges a hold the flame ended by that end; V7 brings about VT's call
that ends before the burner lights, and checks that no ignition follows.

W46: the hold of VT's "off" has a reason of its own, ``vt_off_held``: V8 and V9 check it at their
look of the hold; V11 brings about "Boiler now"'s three states — VT calling, the hold with no room
calling, nothing calling — and checks what the drawing and the Overview's status read in each
(``page_checks.now_problems``).

VT 12.1.0 cancels its activation delay where its central boiler no longer calls, and begins a
fresh one, announced anew, once it calls again (its pull request #2332): V10 brings both about by
VT's threshold, the plugin not heating, and wants nothing heated on the wait VT gave up.

W47 (L69, J4 on qas efc68e8c; docs/en/development/plans/plan-w47-delay-hold-call-end.md): a valve
closing inside VT's delay ends VT's call there, and VT then waits a fresh delay once a valve opens
again. ``delay_hold`` awaits VT's "on" through such fresh delays, by the end the plugin announces
on Control state (``activation_at``), up to ``ON_WAIT_MAX_S``; a fresh delay announced at or past
the plugin's bound of the one before is not judged. The plugin does not change.

W64 (docs/en/development/plans/plan-w64-boiler-pause.md): V13 brings about the boiler's own pause —
control heats, the rooms call, the burner waits its restart lockout and the pump stands — by the
simulator's ``set_lockout`` with ``pump_stands``, and wants "Gives no heat" on for it with the
switch "Count the boiler's own pauses" on, never with it off.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/vt_boiler.py ID...
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import math
import sys
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from itertools import groupby, pairwise
from typing import Any, NamedTuple

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from options import VT_HELPER
from page_checks import now_problems
from run import (
    DHW_ACTIVE,
    E5_CH_READ_BACK,
    FLAME,
    SCENARIOS,
    TRACE,
    ZONES,
    NotRun,
    Run,
    _flows_or_not_shown,
    _handed_back,
    _latch_issue,
    _no_heat_since,
    _restore_control,
    forget_control_memory,
    heat_flows,
    main,
)
from walk import options_shown, save_options, set_vt_fields

THRESHOLD_ID = "boiler_activation_threshold"  # VT 10.6.5 ``number.py``: its device threshold
ABOVE_ANY_COUNT = 9  # VT's highest device threshold: three rooms never reach it
DELAY = "central_boiler_activation_delay_sec"  # VT 10.6.5 ``const.py``, its "central_boiler" form
DELAY_S = 120
# I23: heating held through VT's activation delay — the control state's reason and the journal's
# entry; VT's "off" lasts this long before the rooms call again, well inside the plugin's 2-minute
# hold of it (``options.VT_OFF_HOLD_S``), so the two holds meet. I26.2: inside the hold in force,
# by GAP_MARGIN_S where it can be — the plugin's shortest hold above none, 30 s, keeps the 20 s.
# A hold of 0 s (the source ``none``: VT's "off" applied at once, the owner's decision of
# 2026-12-09) holds nothing to meet: heating goes off at VT's "off", and VT's wait then finds the
# plugin not heating, which holds nothing through it either (``judge_unheld``).
HELD = "activation_delay_held"
# W46: heating held on for the hold of VT's "off" — Control state's reason while it runs.
OFF_HELD = "vt_off_held"
# R18 (L58): the path's "on" to the boiler awaited this long once heating is shown — the
# call's event reaches the runner apart from the state it set.
ON_SEEN_S = 30
HOLD_ENTRY = "delay_hold"
GAP_S = 20
GAP_MARGIN_S = 10.0
# I26.1: the holds let only a running burn go on. ``delay_hold`` waits this long at most for the
# burner burning on VT's call before VT's "off" — the water cooling to the burner's start, and the
# boiler's restart lockout (3 min) —, looks every LOOK_S, and wants heating off within HOLD_END_S
# of the first look that saw heat stop flowing, or VT's helper off under a 0-s hold: a control
# step (10 s), the look and the write.
BURN_S = 600.0
LOOK_S = 5.0
HOLD_END_S = 30.0
# The simulator's burner stops by itself only too hot — its flow more than its stop hysteresis
# over the setpoint it works to (``plant.py``; 5 K on condensing_small, the boiler of the gateway's
# and the relay's configurations) —, for a fault, or for hot water. A flame that went out with the
# flow under the setpoint plus SELF_STOP_K at the last look that saw it burning went out because
# heating ended: the hold ended while heat still flowed.
SELF_STOP_K = 4.0
# W47-D2: VT 12.1 and later cancel their delay without a word where the call ends, and wait a fresh
# one, announced anew, once it is back. ``delay_hold`` awaits VT's "on" ON_WAIT_S past the newest
# end the plugin shows (``activation_at``), never sooner than today's window (VT's delay and
# ON_WAIT_S) and never later than ON_WAIT_MAX_S after VT's threshold is put back: a fresh delay
# starts only once a valve opens again, at most once per room in VT's 5-minute cycle (assumed),
# so the cap leaves room for two fresh delays beyond the first (efc68e8c had one) and keeps the
# scenario's time bounded. An end outside the window around the put-back, SKEW_S wide for the two
# clocks, is no delay of this run (year 9999, a clock jump); a later end by FRESH_S or less is the
# same end (rounding).
ON_WAIT_S = 120.0
ON_WAIT_MAX_S = 3 * (DELAY_S + ON_WAIT_S)
SKEW_S = 60.0
FRESH_S = 1.0
# W47-D3: the plugin holds through VT's wait VT's delay and 30 s from its newest announcement,
# looked at each control step (10 s) and at once on an announcement: a fresh delay announced before
# the end of the one before and 30 s finds the hold going on for certain; from then on it may have
# ended by its rule, where heating off is right. Announced FRESH_LATE_S or more after that end
# (30 s less 1 s for the moments' timing), it is not judged.
FRESH_LATE_S = 29.0
FLOW = "sensor.boiler_sim_flow"
WORKING_SETPOINT = "sensor.boiler_sim_ch_setpoint"  # the setpoint the boiler works to
ON_COMMAND = "central_boiler_activation_service"
USED_BY = "used_by_controls_central_boiler"  # a thermostat's "main" form
ELSEWHERE = "input_boolean.j4_not_the_helper/input_boolean.turn_on"  # an entity that is not there


async def vt_threshold(r: Run) -> str:
    """The entity of VT's device threshold, from the entity registry."""
    registry = await r.ha.ws_cmd({"type": "config/entity_registry/list"})
    found = [
        e["entity_id"]
        for e in registry
        if e.get("platform") == "versatile_thermostat" and e.get("unique_id") == THRESHOLD_ID
    ]
    if not found:
        raise NotRun("VT's central boiler shows no device threshold (test-environment.md §4)")
    return found[0]


async def rooms(r: Run, calling: bool) -> None:
    """Every room calling (3 K below its setpoint) or satisfied (its setpoint at 15 °C)."""
    for zone, target in ZONES:
        if calling:
            await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
        await r.ha.call(
            "climate",
            "set_temperature",
            entity_id=f"climate.{zone}",
            temperature=target if calling else 15.0,
        )


async def V2(r: Run):
    """ "Gives no heat" and VT's threshold (I13.1, I12.8): off with every room satisfied; on with
    ``vt_not_calling`` while the rooms call below VT's threshold, VT's helper off; off again once
    the threshold is back and VT calls"""
    threshold = await vt_threshold(r)
    before = (await r.ha.state(threshold) or {}).get("state")
    r.note(f"VT's threshold {threshold}: {before}")

    async def no_heat(reason: str | None) -> bool:
        shown = await r.st("no_heat")
        if reason is None:
            return shown["state"] == "off"
        return shown["state"] == "on" and shown["attributes"].get("reason") == reason

    try:
        await rooms(r, calling=False)
        await r.switch(True)
        off = await r.ha.until(lambda: no_heat(None), 420, 10)  # VT's cycle ends the pulses
        r.check(off is not None, f"no room calls: gives no heat off ({await r.s('no_heat')})")
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        await rooms(r, calling=True)
        on = await r.ha.until(lambda: no_heat("vt_not_calling"), 420, 10)
        shown = await r.st("no_heat")
        r.check(
            on is not None,
            f"the rooms call below VT's threshold: {shown['state']} {shown['attributes'].get('reason')}",
        )
        helper = (await r.ha.state(VT_HELPER) or {}).get("state")
        r.check(helper == "off", f"VT's helper off: {helper}")
        await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        back = await r.ha.until(lambda: no_heat(None), 600, 10)
        r.check(back is not None, f"VT calls again: gives no heat off ({await r.s('no_heat')})")
    finally:
        with contextlib.suppress(Exception):
            await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        await r.switch(False)
        await r.zones()


async def vt_entries(r: Run) -> tuple[dict, list[dict]]:
    """VT's central configuration and its three zones' entries, by their titles."""
    _s, entries = await r.ha.rest("GET", "/api/config/config_entries/entry")
    titles = {zone for zone, _t in ZONES}
    vt = [e for e in entries if e["domain"] == "versatile_thermostat"]
    zones = [e for e in vt if e["title"] in titles]
    central = [e for e in vt if e["title"] not in titles]
    if len(central) != 1 or len(zones) != len(titles):
        raise NotRun(f"VT's entries are not one central configuration and the three zones: {vt}")
    return central[0], zones


async def helper_is(r: Run, state: str) -> bool:
    return (await r.ha.state(VT_HELPER) or {}).get("state") == state


async def delay_start(r: Run, turned_on: Callable[[float], list[float]] | None = None) -> None:
    """VT's own activation delay (I12.8) on any path, set at 120 s in VT's central configuration,
    the plugin not heating (I23: the valves open first): the rooms calling wait it — the control
    state's reason says ``activation_delay``, VT's helper off, "Gives no heat" off, the delay being
    part of every start (I21.3) — then the boiler heats; put back to 0. ``turned_on``, where given
    (R18 on the relay path), the times on the runner's clock of the path's "on" commands to the
    boiler since a moment: from the rooms' call on, none may come before the last look that saw
    VT's helper off — the start waits VT's delay — and one must come after it. Each look takes its time before it reads
    the helper, so an "on" sent once VT's helper is on always comes after it (L58, J4 on qas
    67dc3dee: R18 ran the plugin's own delay, gone since I12.8, and never ran)."""
    central, _zones = await vt_entries(r)

    async def reasons() -> list[str]:
        return list(await r.attr("control_state", "reasons") or [])

    async def waiting() -> bool:
        return "activation_delay" in await reasons()

    async def heating() -> bool:
        return await r.s("control_state") == "heating"

    async def not_heating() -> bool:
        return not await heating()

    helper_off_at: list[float] = []  # each look that saw VT's helper off, from the delay shown

    async def heating_looked() -> bool:
        at = time.time()
        if await helper_is(r, "off"):
            helper_off_at.append(at)
        return await heating()

    try:
        await rooms(r, calling=False)
        await r.switch(True)
        await r.ha.until(lambda: helper_is(r, "off"), 420, 10)
        if not await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {DELAY: DELAY_S}
        ):
            raise NotRun("VT's central configuration offers no central boiler form")
        await r.ha.wait(90)  # VT reloads every thermostat
        # I23: heating held on from before — the hold of VT's "off" in force (I26.2), or the
        # command VT's reload kept — would be held through VT's delay too (V6): the plugin idle
        # first.
        idle = await r.ha.until(not_heating, await r.vt_off_hold() + 180, 10)
        r.check(idle is not None, f"the plugin not heating first: {await r.s('control_state')}")
        called = time.time()  # R18: an "on" from the call on is judged, the delay not shown yet
        await rooms(r, calling=True)  # a full call: the valves stay open, VT's delay runs through
        got = await r.ha.until(waiting, 420, 5)
        shown = await r.st("no_heat")
        r.check(got is not None, f"VT's delay shown: {await reasons()}")
        r.check(  # I21.3: no cut, so SmartPI 1.0 keeps its calibration hours free
            shown["state"] == "off",
            f"no 'gives no heat' for VT's delay: {shown['state']} {shown['attributes'].get('reason')}",
        )
        r.check(await helper_is(r, "off"), "VT's helper off while its delay runs")
        r.check(HELD not in await reasons(), f"nothing held through VT's delay: {await reasons()}")
        t = time.time()
        heats = await r.ha.until(heating_looked, DELAY_S + 180, 5)
        r.check(heats is not None, f"then the boiler heats ({heats and round(heats)} s after)")
        r.note(f"waited {round(time.time() - t)} s after the delay was first shown")
        if turned_on is not None:
            last_off = helper_off_at[-1] if helper_off_at else t

            async def on_after() -> bool:  # the call's event may follow the state it set
                return any(at > last_off for at in turned_on(called))

            await r.ha.until(on_after, ON_SEEN_S, 1)
            judge_start(r, turned_on(called), helper_off_at, t)
    finally:
        with contextlib.suppress(Exception):
            await set_vt_fields(r.ha.rest, central["entry_id"], "central_boiler", {DELAY: 0})
        await r.ha.wait(60)
        await r.switch(False)
        await r.zones()


def judge_start(r: Run, ons: list[float], helper_off_at: list[float], since: float) -> None:
    """``delay_start``'s verdict on the path's "on" commands since the rooms' call (``ons``;
    ``since``: the delay first shown, VT's helper off from the call until then): none up to the
    last look that saw VT's helper off, one after it."""
    last_off = helper_off_at[-1] if helper_off_at else since
    early = [round(at - since) for at in ons if at <= last_off]
    later = [round(at - since) for at in ons if at > last_off]
    r.check(
        bool(helper_off_at) and not early,
        f"no 'on' to the boiler while VT waits: VT's helper off at {len(helper_off_at)} looks, up "
        f"to {last_off - since:.0f} s after the delay was first shown; 'on' at {early} s",
    )
    r.check(bool(later), f"an 'on' to the boiler once VT's helper is on: at {later} s")


async def V3(r: Run):
    """VT's own activation delay (I12.8) on the gateway, as ``delay_start`` says; R18 runs it on
    the relay path"""
    await delay_start(r)


async def heats_on_vts_call(r: Run) -> bool:
    return await helper_is(r, "on") and await r.s("control_state") == "heating"


class Look(NamedTuple):
    """One look while VT's "off" and then its wait are held (``delay_hold``)."""

    at: float  # the runner's clock
    helper: object  # VT's helper
    state: object  # Control state
    reasons: list[str]
    called: object  # "Heat call"
    flows: bool | None  # heat flowing (``run.heat_flows``): None where the flame is not shown
    flow: float | None = None  # the boiler's flow temperature
    setpoint: float | None = None  # the setpoint the boiler works to
    # W47: the end of VT's delay the plugin announces (Control state's ``activation_at``), as a
    # moment; only ``delay_look`` reads it
    activation_at: float | None = None


def counted(values: list[object]) -> str:
    """Values read one after another, each run of the same one counted: "on 60 times, off 16
    times"."""
    return ", ".join(f"{value} {len(list(run))} times" for value, run in groupby(values)) or "none"


def _number(state: object) -> float | None:
    try:
        value = float(state)  # type: ignore[arg-type]
    except TypeError, ValueError:
        return None
    return value if math.isfinite(value) else None


async def look(r: Run) -> Look:
    return await _look(r, await r.st("control_state"))


async def delay_look(r: Run) -> Look:
    """``look`` with the end of VT's delay the plugin announces (W47), from the same read of
    Control state."""
    shown = await r.st("control_state")
    seen = await _look(r, shown)
    return seen._replace(activation_at=moment(shown["attributes"].get("activation_at")))


async def _look(r: Run, shown: Mapping[str, Any]) -> Look:
    return Look(
        time.time(),
        (await r.ha.state(VT_HELPER) or {}).get("state"),
        shown["state"],
        list(shown["attributes"].get("reasons") or []),
        await r.s("boiler_called"),
        await heat_flows(r),
        _number(await r.s(FLOW)),
        _number(await r.s(WORKING_SETPOINT)),
    )


def moment(value: object) -> float | None:
    """A moment Control state shows (W47): a string ``datetime.fromisoformat`` reads with its time
    zone — its timestamp; anything else — a string it cannot read, one without a time zone,
    ``None``, a number, a truth value — no moment."""
    if not isinstance(value, str):
        return None
    try:
        at = dt.datetime.fromisoformat(value)
        if at.utcoffset() is None:
            return None
        t = at.timestamp()
    except ValueError, OverflowError:
        return None
    return t if math.isfinite(t) else None


def fresh_ends(looks: Sequence[Look], back_at: float) -> list[float]:
    """The ends of VT's delay the looks saw (W47), in order: each kept where it lies from
    ``back_at`` (VT's threshold put back) less VT's delay and ``SKEW_S`` to ``back_at`` and
    ``ON_WAIT_MAX_S`` and VT's delay, and only where it is later than the one kept before by more
    than ``FRESH_S``. The first is VT's wait after the put-back, every later one a fresh
    announcement; an earlier one (a clock set back) is dropped."""
    low, high = back_at - DELAY_S - SKEW_S, back_at + ON_WAIT_MAX_S + DELAY_S
    ends: list[float] = []
    for seen in looks:
        at = seen.activation_at
        if at is not None and low <= at <= high and (not ends or at > ends[-1] + FRESH_S):
            ends.append(at)
    return ends


def on_deadline(back_at: float, ends: Sequence[float]) -> float:
    """Until when VT's "on" is awaited (W47-D2): the later of today's window — VT's delay and
    ``ON_WAIT_S`` from ``back_at`` — and the last end seen and ``ON_WAIT_S``, at most
    ``ON_WAIT_MAX_S`` from ``back_at``. With no end seen, today's window."""
    today = back_at + DELAY_S + ON_WAIT_S
    if not ends:
        return today
    return min(max(today, ends[-1] + ON_WAIT_S), back_at + ON_WAIT_MAX_S)


def late_fresh(ends: Sequence[float]) -> tuple[float, float] | None:
    """The first two ends one after the other where the later one was announced (its end less
    VT's delay) ``FRESH_LATE_S`` or more after the earlier one (W47-D3): there the plugin's hold
    may have ended by its rule. ``None`` where no pair is."""
    for end, fresh in pairwise(ends):
        if fresh - DELAY_S - end >= FRESH_LATE_S - 1e-6:
            return end, fresh
    return None


async def vts_on_through_fresh_delays(
    r: Run, looks: list[Look], back_at: float
) -> tuple[bool, float]:
    """W47: VT's "on" awaited from ``back_at``, when VT's threshold is put back, through its fresh
    delays — at each turn a look (``delay_look``), VT's helper on ends the wait, else the deadline
    (``on_deadline``) is worked out again with that look, and a clock past it ends the wait, else
    one more ``LOOK_S``. A fresh end first seen at the look that crosses today's window so still
    extends it. Whether VT's "on" came, and the seconds since ``back_at``. The clock is the
    runner's, and never behind the waits the loop made."""
    waited = 0.0
    while True:
        looks.append(await delay_look(r))
        now = max(time.time(), back_at + waited)
        if looks[-1].helper == "on":
            return True, now - back_at
        if now >= on_deadline(back_at, fresh_ends(looks, back_at)):
            return False, now - back_at
        await r.ha.wait(LOOK_S)
        waited += LOOK_S


async def heats_and_burns(r: Run) -> bool:
    """Heating on VT's call with heat flowing, or the flame not shown (I26.1)."""
    return await heats_on_vts_call(r) and await _flows_or_not_shown(r)


def stopped_by_itself(seen: Look) -> bool:
    """The burner too hot at this look to burn on: its flow at least the setpoint it works to and
    ``SELF_STOP_K`` (``plant.py``'s only stop of its own without a fault or hot water)."""
    return (
        seen.flow is not None
        and seen.setpoint is not None
        and seen.flow >= seen.setpoint + SELF_STOP_K
    )


def held_where(looks: list[Look], since: float) -> str:
    """Where the reason ``HELD`` was among ``looks``: at how many, and from when to when after
    VT's "off" (``since``); at none, the reasons the looks saw, each run counted (L59, J4 on qas
    67dc3dee: the first three looks were printed, not those that held it)."""
    at = [seen.at - since for seen in looks if HELD in seen.reasons]
    if not at:
        seen_reasons = counted([", ".join(seen.reasons) or "none" for seen in looks])
        return f"at none of {len(looks)} looks; the reasons seen: {seen_reasons}"
    return f"at {len(at)} of {len(looks)} looks, {at[0]:.0f} to {at[-1]:.0f} s after VT's 'off'"


def judge_unheld(
    r: Run, looks: list[Look], sent_off: Callable[[float], list[object]], since: float
) -> None:
    """``delay_hold``'s verdict where the hold in force is 0 s (I26.2, the source ``none``): VT's
    "off" applies at once — an "off" to the boiler since VT's "off" (``since``), heating off at
    every look from HOLD_END_S after the first that saw VT's helper off until VT's "on", and
    nothing held through VT's wait, as the plugin no longer heats when it begins."""
    off_at = next((seen.at for seen in looks if seen.helper == "off"), None)
    r.note("the hold in force is 0 s: VT's 'off' applies at once, nothing is held through its wait")
    r.check(bool(sent_off(since)), f"an 'off' to the boiler at VT's 'off': {sent_off(since)}")
    after = [
        seen
        for seen in looks
        if off_at is not None and seen.at >= off_at + HOLD_END_S and seen.helper != "on"
    ]
    r.check(
        bool(after) and all(seen.state != "heating" for seen in after),
        f"heating off from {HOLD_END_S:g} s after VT's 'off' until its 'on': "
        f"{counted([seen.state for seen in after])}",
    )
    r.check(
        not any(HELD in seen.reasons for seen in looks),
        f"nothing held through VT's wait: {HELD} {held_where(looks, since)}",
    )


def judge_held(
    r: Run,
    looks: list[Look],
    sent_off: Callable[[float], list[object]],
    since: float,
    kinds: list[str],
) -> None:
    """``delay_hold``'s verdict on its looks since VT's "off" (``since``) until VT's "on" (I23,
    I26.1), the hold in force above 0 s. Heat flowing at every look, or the flame not shown:
    heating held through both — ``heating`` and "Heat call" on at every look, the reason ``HELD``
    while VT waits, no "off" to the boiler (``sent_off``), the journal's hold and no heat call off.
    Heat stopped flowing at a look: the holds end there, and the run shows it only where the
    burner burned on at a look after VT's helper went off — the hold of VT's "off" kept — and went
    out by itself (``stopped_by_itself``) at the last look that saw it burning: up to that look,
    heating and "Heat call" on, no "off" sent; once VT's "on" is more than HOLD_END_S away, an
    "off" sent since, and heating off at every look from HOLD_END_S after the first that saw heat
    stop until VT's "on". A flame that went out while the burner was not too hot went out because
    heating ended: the hold ended while heat still flowed."""
    ended = next((i for i, seen in enumerate(looks) if seen.flows is False), None)
    if ended is None:
        states = [seen.state for seen in looks]
        r.check(
            bool(looks) and set(states) == {"heating"}, f"heating at every look: {counted(states)}"
        )
        r.check(
            any(HELD in seen.reasons for seen in looks),
            f"the reason {HELD} while VT waits: {held_where(looks, since)}",
        )
        called = [seen.called for seen in looks]
        r.check(set(called) == {"on"}, f"Heat call on at every look: {counted(called)}")
        r.check(not sent_off(since), f"no 'off' to the boiler since VT's 'off': {sent_off(since)}")
        r.check(HOLD_ENTRY in kinds and "call_off" not in kinds, f"the journal: {kinds}")
        return
    stop = looks[ended].at
    held = looks[:ended]
    r.note(
        f"heat stopped flowing {stop - since:.0f} s after VT's 'off' (I26.1): the holds end there; "
        f"the hold through VT's wait is not shown to its end in this run; the journal: {kinds}"
    )
    kept = [seen for seen in held if seen.helper == "off" and seen.flows is True]
    seen_off = counted([(seen.helper, seen.flows) for seen in looks[: ended + 1]])
    if not r.check(
        bool(kept),
        f"VT's 'off' held while the burner burned: heat flowing at a look with VT's helper off "
        f"(VT's helper and heat flowing: {seen_off})",
    ):
        return
    last = held[-1]
    r.check(
        stopped_by_itself(last),
        f"the burner went out by itself, too hot (flow at least the setpoint and "
        f"{SELF_STOP_K:g} K), not because heating ended while heat flowed: flow {last.flow}, "
        f"setpoint {last.setpoint}",
    )
    r.check(
        all(seen.state == "heating" and seen.called == "on" for seen in held),
        f"heating and Heat call on while heat flowed: "
        f"{counted([(seen.state, seen.called) for seen in held])}",
    )
    early = len(sent_off(since)) - len(sent_off(last.at))
    r.check(
        early == 0,
        f"no 'off' to the boiler while heat still flowed: {early} before the last look that saw "
        f"it, of {sent_off(since)}",
    )
    vt_on = looks[-1].at if looks[-1].helper == "on" else None
    if vt_on is not None and vt_on - stop <= HOLD_END_S:
        r.note(f"VT's 'on' {vt_on - stop:.0f} s after heat stopped: the hold's end not judged")
        return
    after = [seen for seen in looks if seen.at >= stop + HOLD_END_S and seen.helper != "on"]
    r.check(
        bool(sent_off(last.at)),
        f"the hold ended once heat stopped: an 'off' to the boiler since: {sent_off(last.at)}",
    )
    r.check(
        bool(after) and all(seen.state != "heating" for seen in after),
        f"heating off from {HOLD_END_S:g} s after heat stopped until VT's 'on', not held on "
        f"without heat (I26.1): {counted([seen.state for seen in after])}",
    )


async def delay_hold(r: Run, sent_off: Callable[[float], list[object]]) -> None:
    """I23 (the owner's decision of 2026-12-08), on any path. VT's activation delay of 120 s set
    in VT, the plugin heating on VT's call — its first start waits VT's delay, the valves first —
    and the burner burning (I26.1: the holds only let a running burn go on). VT's threshold raised
    above any count: VT's "off" at once, as at a cycle's boundary; put back ``GAP_S`` later (inside
    the hold in force), with the rooms still calling: VT waits its delay, its helper off. While heat
    flows, heating stays on through both — the control state ``heating`` at every look, its reason
    ``activation_delay_held`` while VT waits, "Heat call" on — and no "off" reaches the boiler
    (``sent_off``: the path's "off" commands since a moment) until VT's "on"; the journal has the
    hold and no heat call off. Where heat stops flowing first, the holds end there (I26.1,
    ``judge_held``); where the hold in force is 0 s, VT's "off" applies at once and nothing is held
    (I26.2, ``judge_unheld``). VT's "on" is awaited through VT's fresh delays (VT 12.1 and later:
    a valve closing inside the delay ends VT's call, and VT waits anew once one opens), up to
    ``ON_WAIT_MAX_S`` after its threshold is put back (W47-D2); a fresh delay announced at or past
    the plugin's bound of the one before, under a hold above 0 s, is not judged while nothing has
    failed, and a note otherwise (W47-D3). Put back: VT's threshold as it was, its delay 0."""
    central, _zones = await vt_entries(r)
    threshold = await vt_threshold(r)
    before = (await r.ha.state(threshold) or {}).get("state")
    try:
        if not await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {DELAY: DELAY_S}
        ):
            raise NotRun("VT's central configuration offers no central boiler form")
        await r.ha.wait(90)  # VT reloads every thermostat
        await rooms(r, calling=True)
        await r.switch(True)
        # VT's next cycle opens the valves (up to 5 min), then VT waits its delay: 120 s.
        heats = await r.ha.until(lambda: heats_on_vts_call(r), DELAY_S + 600, 10)
        if not r.check(heats is not None, f"heating on VT's call: {await r.s('control_state')}"):
            return
        burns = await r.ha.until(lambda: heats_and_burns(r), BURN_S, LOOK_S)
        if not r.check(
            burns is not None,
            f"the burner burning on VT's call, no hot water (I26.1): flame {await r.s(FLAME)}, "
            f"hot water {await r.s(DHW_ACTIVE)}, {await r.s('control_state')}",
        ):
            return
        hold = await r.vt_off_hold()
        gap = max(0.0, min(GAP_S, hold - GAP_MARGIN_S))
        looks: list[Look] = []

        async def helper_off() -> bool:
            looks.append(await look(r))
            return looks[-1].helper == "off"

        t = time.time()
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        off = await r.ha.until(helper_off, 60, 2)
        r.check(off is not None, "VT's helper off at once: VT's 'off'")
        waited = 0.0
        while waited < gap:  # VT's "off" lasts the gap, looked at every LOOK_S
            looks.append(await look(r))
            step = min(LOOK_S, gap - waited)
            await r.ha.wait(step)
            waited += step
        await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        back_at = time.time()
        on, after = await vts_on_through_fresh_delays(r, looks, back_at)
        ends = fresh_ends(looks, back_at)
        seen_ends = ", ".join(f"{end - back_at:+.0f} s" for end in ends) or "none shown"
        r.check(
            on,
            f"VT's 'on' after its delay ({round(after)} s after its threshold put back; its delay "
            f"announced to end at: {seen_ends})"
            if on
            else f"VT's 'on' not seen within {round(after)} s of its threshold put back (cap "
            f"{ON_WAIT_MAX_S:g} s); VT's delay announced to end at: {seen_ends}",
        )
        late = late_fresh(ends) if hold > 0 else None  # nothing held: heating off is judged
        if late is not None:
            end, fresh = late
            why = (
                f"VT's fresh delay was announced {fresh - DELAY_S - end:.0f} s after the end of "
                f"the one before, at or past the plugin's bound (its end and 30 s): the hold may "
                f"have ended by its rule; not judged"
            )
            if r.ok:
                raise NotRun(why)
            r.note(why)
        if hold > 0:
            judge_held(r, looks, sent_off, t, await r.journal(t))
        else:
            judge_unheld(r, looks, sent_off, t)
    finally:
        with contextlib.suppress(Exception):
            await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
            await set_vt_fields(r.ha.rest, central["entry_id"], "central_boiler", {DELAY: 0})
        await r.ha.wait(60)
        await r.switch(False)
        await r.zones()


async def V6(r: Run):
    """VT's activation delay while the plugin heats (I23): VT's "off" at a cycle's boundary, then
    its wait of 120 s once the rooms call again — with the burner burning, heating held through
    both, no CH off between, the reason ``activation_delay_held``, "Heat call" on, the journal's
    hold; where the flame goes out first, held until then and off after (I26.1); then VT's "on",
    awaited through VT's fresh delays up to the cap (W47). Put back: VT's threshold as it was, its
    delay 0"""
    await delay_hold(r, lambda t: [c for c in r.cmds(t, "ch") if c[1] is False])


# I26.3: VT's call of a few seconds that ends before the burner lights, after which the 2-min hold
# kept heating on until the burner lit (plan-i26-off-hold.md, "Where this comes from"). Here the burner
# is held off through the call by its restart lockout, counted from a hot-water run shorter than
# the boiler's diverter switch-over (60 s, ``plant.py``), so no flame lights for that run either;
# once VT's "off" is seen the lockout is lifted: heating held on then would light the burner as
# soon as the water calls for it.
SHORT_LOCKOUT_S = 900.0  # the restart lockout through the call: far past it
SHORT_DHW_MIN = 0.5  # 30 s of hot water, under the 60-s switch-over: no flame
SHORT_CALL_S = 5  # VT's call goes on this many seconds once the gateway's CH enable reads on
SHORT_OFF_S = 20.0  # the CH enable read back off after VT's "off": a step, the write, the read
SHORT_WATCH_S = 30.0  # watched past the hold in force: no flame, no CH enable
SHORT_POLL_S = 2.0
SHORT_HOLD_MARGIN_S = 5.0  # an "off" sooner than the hold in force by this much was not held
# A hold that leaves less than this before it — a control step, the write and the read — tells
# nothing from VT's "off" applied at once: with 0 s (I26.2, the source ``none``) every "off" is,
# so V7 judges within SHORT_OFF_S and says so; no ignition stays its judge.
SHORT_TOLD_MIN_S = 10.0
# condensing_small's restart lockout (``sim/custom_components/boiler_sim/profiles.py``), the
# boiler of configuration.yaml and relay.yaml (``tests/test_j4_config.py``): put back after V7,
# and by ``paths.relay_defaults``.
PROFILE_LOCKOUT_S = 180.0


def short_told(hold: float) -> bool:
    """Whether the hold in force leaves time to tell an "off" applied at once from it."""
    return hold - SHORT_HOLD_MARGIN_S >= SHORT_TOLD_MIN_S


def short_bound(hold: float) -> float:
    """How long after VT's "off" V7 waits for heating off: ``SHORT_OFF_S``, or less than the hold
    in force by ``SHORT_HOLD_MARGIN_S`` where that is shorter; ``SHORT_OFF_S`` where the hold is
    too short to tell (``short_told``; 0 s: none)."""
    return min(SHORT_OFF_S, hold - SHORT_HOLD_MARGIN_S) if short_told(hold) else SHORT_OFF_S


async def quiet(r: Run) -> bool:
    """VT's helper off, the plugin idle with the gateway's CH enable read back off, no flame and
    no hot water."""
    return (
        await helper_is(r, "off")
        and await r.s("control_state") == "idle"
        and await r.s(E5_CH_READ_BACK) == "off"
        and await r.s(FLAME) == "off"
        and await r.s(DHW_ACTIVE) == "off"
    )


async def dhw_is(r: Run, state: str) -> bool:
    return await r.s(DHW_ACTIVE) == state


async def V7(r: Run):
    """VT's call that ends before the burner lights (I26.1): the rooms calling under VT's
    threshold raised above any count, the plugin idle; the burner held off by its restart lockout;
    VT's threshold put back for a call of a few seconds — VT's helper on, the plugin heating, the
    gateway's CH enable read back on, no flame —, then raised again: VT's "off" applies at once as
    the flame is off — the gateway's CH enable read back off within SHORT_OFF_S, sooner than the
    hold in force, control idle with its CH command off — and, the lockout lifted, no ignition and
    the CH enable off for the hold in force and SHORT_WATCH_S more. Put back: the boiler's own
    lockout, control off, VT's threshold as it was"""
    threshold = await vt_threshold(r)
    before = (await r.ha.state(threshold) or {}).get("state")
    try:
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        await rooms(r, calling=True)
        await r.switch(True)
        hold = await r.vt_off_hold()
        got = await r.ha.until(lambda: quiet(r), hold + 300, 5)
        if not r.check(
            got is not None,
            f"VT not calling, the plugin idle, the gateway's CH enable off, no flame, no hot "
            f"water: helper {(await r.ha.state(VT_HELPER) or {}).get('state')}, "
            f"{await r.s('control_state')}, CH {await r.s(E5_CH_READ_BACK)}, "
            f"flame {await r.s(FLAME)}, hot water {await r.s(DHW_ACTIVE)}",
        ):
            return
        # The burner's restart lockout, counted from a hot-water run too short to light it.
        await r.sim("set_lockout", seconds=SHORT_LOCKOUT_S)
        await r.sim("start_dhw", minutes=SHORT_DHW_MIN)
        ran = await r.ha.until(lambda: dhw_is(r, "on"), 30, 1)
        done = await r.ha.until(lambda: dhw_is(r, "off"), SHORT_DHW_MIN * 60 + 30, 2)
        if not r.check(
            ran is not None and done is not None and await r.s(FLAME) == "off",
            f"a hot-water run of {SHORT_DHW_MIN * 60:g} s, over without a flame: ran "
            f"{ran is not None}, over {done is not None}, flame {await r.s(FLAME)}",
        ):
            return
        flames: list[object] = []

        async def calling() -> bool:
            flames.append(await r.s(FLAME))
            return (
                await helper_is(r, "on")
                and await r.s("control_state") == "heating"
                and await r.s(E5_CH_READ_BACK) == "on"
            )

        t_call = time.time()
        await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        on = await r.ha.until(calling, 60, 1)
        if not r.check(
            on is not None,
            f"VT's call: its helper on, the plugin heating, the gateway's CH enable read back on "
            f"({on and round(on)} s): helper {(await r.ha.state(VT_HELPER) or {}).get('state')}, "
            f"{await r.s('control_state')}, CH {await r.s(E5_CH_READ_BACK)}",
        ):
            return
        for _ in range(SHORT_CALL_S):
            flames.append(await r.s(FLAME))
            await r.ha.wait(1)
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        off = await r.ha.until(lambda: helper_is(r, "off"), 30, 1)
        flames.append(await r.s(FLAME))
        r.check(off is not None, "VT's helper off at once: VT's 'off'")
        r.note(f"VT's call lasted {time.time() - t_call:.0f} s")
        r.check(
            set(flames) == {"off"},
            f"the call ended before the burner lit, held off by its lockout — else this run "
            f"proves nothing: flame {counted(flames)}",
        )
        await r.sim("set_lockout", seconds=0)  # the burner free to light from now on
        bound = short_bound(hold)
        if not short_told(hold):
            r.note(
                f"the hold in force, {hold:g} s, is too short to tell from an 'off' applied at "
                f"once (I26.2): judged within {bound:g} s, no ignition the judge"
            )
        span = hold + SHORT_WATCH_S
        first: dict[str, float] = {}
        ch_reads: list[object] = []
        flame_reads: list[object] = []
        waited = 0.0
        while True:
            ch_reads.append(await r.s(E5_CH_READ_BACK))
            flame_reads.append(await r.s(FLAME))
            if ch_reads[-1] == "off":
                first.setdefault("gateway", waited)
            if await _no_heat_since(r, t_call):
                first.setdefault("control", waited)
            if waited >= span:
                break
            await r.ha.wait(SHORT_POLL_S)
            waited += SHORT_POLL_S

        def seen(witness: str) -> str:
            return f"{first[witness]:g} s after" if witness in first else "never"

        r.check(
            first.get("gateway", span) <= bound,
            f"the gateway's CH enable off at once after VT's 'off', the flame off — within "
            f"{bound:g} s, not after the {hold:g}-s hold (I26.1): {seen('gateway')}",
        )
        r.check(
            first.get("control", span) <= bound,
            f"control idle with its CH command off within {bound:g} s, the second witness: "
            f"{seen('control')}, {await r.s('control_state')}",
        )
        after = ch_reads[ch_reads.index("off") :] if "off" in ch_reads else []
        r.check(
            bool(after) and set(after) == {"off"},
            f"the gateway's CH enable off from then on, the lockout lifted, for {span:g} s: "
            f"{counted(ch_reads)}",
        )
        r.check(
            set(flame_reads) == {"off"},
            f"no ignition after VT's 'off', the lockout lifted, for {span:g} s (I26.1): "
            f"flame {counted(flame_reads)}",
        )
        r.note(f"the journal since the call: {await r.journal(t_call)}")
    finally:
        await r.sim("set_lockout", seconds=PROFILE_LOCKOUT_S)
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        with contextlib.suppress(Exception):
            await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        await r.zones()


async def V4(r: Run):
    """VT's settings the plugin tells about (I12.11, I12.8): the bath not counted by VT's central
    boiler — the information issue ``vt_thermostats_not_counted`` naming it; VT's "on" command on
    another entity — the blocker ``vt_command_not_helper``; each gone once VT's setting is put
    back"""
    central, zones = await vt_entries(r)
    bath = next(zone for zone in zones if zone["title"] == "zone_bath")

    async def not_counted(present: bool) -> bool:
        issues = [i["issue_id"] for i in await r.ha.issues()]
        return any(i.startswith("vt_thermostats_not_counted") for i in issues) is present

    async def blockers() -> list[str]:
        return list(await r.attr("control", "blockers") or [])

    async def blocked(present: bool) -> bool:
        return ("vt_command_not_helper" in await blockers()) is present

    on_command = f"{VT_HELPER}/input_boolean.turn_on"
    try:
        await r.switch(True)
        await set_vt_fields(r.ha.rest, bath["entry_id"], "main", {USED_BY: False})
        got = await r.ha.until(lambda: not_counted(True), 300, 10)
        r.check(got is not None, f"the bath not counted: the issue ({got and round(got)} s)")
        await set_vt_fields(r.ha.rest, bath["entry_id"], "main", {USED_BY: True})
        gone = await r.ha.until(lambda: not_counted(False), 300, 10)
        r.check(gone is not None, f"counted again: the issue gone ({gone and round(gone)} s)")
        await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {ON_COMMAND: ELSEWHERE}
        )
        got = await r.ha.until(lambda: blocked(True), 300, 10)
        r.check(got is not None, f"VT's command elsewhere: {await blockers()}")
        await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {ON_COMMAND: on_command}
        )
        gone = await r.ha.until(lambda: blocked(False), 300, 10)
        r.check(gone is not None, f"VT's command on the helper again: {await blockers()}")
    finally:
        with contextlib.suppress(Exception):
            await set_vt_fields(r.ha.rest, bath["entry_id"], "main", {USED_BY: True})
            await set_vt_fields(
                r.ha.rest, central["entry_id"], "central_boiler", {ON_COMMAND: on_command}
            )
        await r.ha.wait(60)
        await r.switch(False)
        await r.zones()


async def V12(r: Run):
    """the repair's "Restore control" refused while something else keeps control from the boiler:
    after a step aside, VT's "on" command on another entity (the blocker V4 brings about) — the
    dialog says so, the latch and the repair stay, nothing is written; VT's command put back, the
    same button restores control"""
    central, _zones = await vt_entries(r)
    on_command = f"{VT_HELPER}/input_boolean.turn_on"

    async def blocked(present: bool) -> bool:
        found = await r.attr("control", "blockers") or []
        return ("vt_command_not_helper" in found) is present

    await forget_control_memory(r)
    try:
        await r.switch(True)
        await r.ha.wait(TRACE)
        await r.sim("force_setpoint", value=62)
        got = await r.ha.until(lambda: _handed_back(r), 300, 10)
        r.check(got is not None, f"stepped aside after {got and round(got)} s")
        await r.sim("force_setpoint")
        await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {ON_COMMAND: ELSEWHERE}
        )
        got = await r.ha.until(lambda: blocked(True), 300, 10)
        r.check(got is not None, f"VT's command elsewhere: {await r.attr('control', 'blockers')}")
        t = time.time()
        answer = await _restore_control(r, await _latch_issue(r))
        r.check(answer == "abort blocked", f"the button refused: {answer}")
        await r.ha.wait(60)
        st = await r.st("control_state")
        r.check(
            st["state"] == "handed_back"
            and st["attributes"].get("latched_by") == ["outside_change"],
            f"still aside: {st['state']} {st['attributes'].get('latched_by')}",
        )
        r.check(await _latch_issue(r) is not None, "the repair stays")
        r.check(r.cmds(t) == [], f"nothing written: {r.cmds(t)}")
        await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {ON_COMMAND: on_command}
        )
        gone = await r.ha.until(lambda: blocked(False), 300, 10)
        r.check(gone is not None, "VT's command on the helper again: nothing blocks")
        answer = await _restore_control(r, await _latch_issue(r))
        r.check(answer == "create_entry", f"the same button restores control: {answer}")
        got = await r.ha.until(r.override, 120, 10)
        st = await r.st("control_state")
        r.check(
            got is not None and st["attributes"].get("latched_by") == [],
            f"a new session: {st['state']}, override after {got and round(got)} s",
        )
        r.check(await _latch_issue(r) is None, "the repair is gone")
    finally:
        await r.sim("force_setpoint")
        with contextlib.suppress(Exception):
            await set_vt_fields(
                r.ha.rest, central["entry_id"], "central_boiler", {ON_COMMAND: on_command}
            )
        await r.ha.wait(60)
        await r.switch(False)


async def V5(r: Run):
    """VT's decision unknown (I12, decision 3): VT's helper made unavailable in Home Assistant's
    state machine with the rooms known — the reason ``vt_decision_unknown``, the boiler handed
    back to the wall thermostat at once; the helper back, control takes the boiler again"""
    before = (await r.ha.state(VT_HELPER) or {}).get("state")

    async def handed_back() -> bool:
        st = await r.st("control_state")
        return st["state"] == "handed_back" and "vt_decision_unknown" in (
            st["attributes"].get("reasons") or []
        )

    async def taken() -> bool:
        return await r.s("control_state") in ("heating", "idle")

    try:
        await r.zones()
        await r.switch(True)
        await r.ha.wait(60)
        await r.ha.rest("POST", f"/api/states/{VT_HELPER}", {"state": "unavailable"})
        got = await r.ha.until(handed_back, 120, 5)
        st = await r.st("control_state")
        r.check(
            got is not None,
            f"VT's decision unknown: {st['state']} {st['attributes'].get('reasons')}",
        )
        r.check("zones_unknown" not in (st["attributes"].get("reasons") or []), "the rooms known")
    finally:
        await r.ha.rest("POST", f"/api/states/{VT_HELPER}", {"state": before or "off"})
    back = await r.ha.until(taken, 300, 5)
    r.check(
        back is not None, f"the helper back: control takes the boiler ({back and round(back)} s)"
    )
    await r.switch(False)


# I26.1's other end (J4 on qas bdc1a78, 2026-12-10): "the flame going out, or hot water starting,
# during a hold ends it at that step" was never shown on the bench — in V6 and R19 the burner
# burned through the hold, and E6's "offs" all came with the flame already off. V8 starts hot water
# while VT's "off" is held: the burner then heats water, not the house, and the hold ends at the
# plugin's step. Hot water starts DHW_AFTER_OFF_S into the hold, and the hold in force must leave
# HOLD_END_S and DHW_MARGIN_S after it, so that its end by hot water is told from its own.
DHW_AFTER_OFF_S = 10.0
DHW_MARGIN_S = 15.0
DHW_HOLD_RUN_MIN = 3.0  # past the hold in force; the boiler's water for the tank meanwhile


async def heating_ended(r: Run) -> bool:
    return await r.s("control_state") != "heating"


async def V8(r: Run):
    """I26.1: hot water starting while VT's "off" is held ends the hold at that step — the rooms
    calling, the plugin heating on VT's call with the burner burning; VT's threshold raised above
    any count: VT's "off", held (heating on, no "off" to the boiler) DHW_AFTER_OFF_S into it;
    then a hot-water run: heating off within HOLD_END_S of the run's start, an "off" to the boiler
    since, sooner than the hold in force would have let go — not held on through hot water. Not
    run where the hold in force is too short to tell (a learned 30 s, or 0 s). Put back: VT's
    threshold as it was, the run over, control off"""
    threshold = await vt_threshold(r)
    before = (await r.ha.state(threshold) or {}).get("state")

    def sent_off(t: float) -> list[object]:
        return [c for c in r.cmds(t, "ch") if c[1] is False]

    try:
        await rooms(r, calling=True)
        await r.switch(True)
        heats = await r.ha.until(lambda: heats_on_vts_call(r), 600, 10)
        if not r.check(heats is not None, f"heating on VT's call: {await r.s('control_state')}"):
            return
        burns = await r.ha.until(lambda: heats_and_burns(r), BURN_S, LOOK_S)
        if not r.check(
            burns is not None,
            f"the burner burning on VT's call, no hot water (I26.1): flame {await r.s(FLAME)}, "
            f"hot water {await r.s(DHW_ACTIVE)}, {await r.s('control_state')}",
        ):
            return
        hold = await r.vt_off_hold()
        if hold < DHW_AFTER_OFF_S + HOLD_END_S + DHW_MARGIN_S:
            raise NotRun(
                f"the hold in force is {hold:g} s: too short to tell its end by hot water from "
                f"its own (at least {DHW_AFTER_OFF_S + HOLD_END_S + DHW_MARGIN_S:g} s)"
            )
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        off = await r.ha.until(lambda: helper_is(r, "off"), 60, 2)
        if not r.check(off is not None, "VT's helper off at once: VT's 'off'"):
            return
        off_at = time.time()
        await r.ha.wait(DHW_AFTER_OFF_S)
        held = await look(r)
        if not r.check(
            held.state == "heating" and held.flows is not False and not sent_off(off_at),
            f"VT's 'off' held while the burner burns, {DHW_AFTER_OFF_S:g} s into it: "
            f"{held.state}, heat flowing {held.flows}, 'off' sent {sent_off(off_at)}",
        ):
            return
        # W46: the hold of VT's "off" has a reason of its own, not VT's call.
        r.check(
            OFF_HELD in held.reasons and "demand" not in held.reasons,
            f"the reason {OFF_HELD} at that look, not demand: {held.reasons}",
        )
        started = time.time()
        await r.sim("start_dhw", minutes=DHW_HOLD_RUN_MIN)
        ran = await r.ha.until(lambda: dhw_is(r, "on"), 30, 1)
        if not r.check(ran is not None, f"hot water started: {await r.s(DHW_ACTIVE)}"):
            return
        ended = await r.ha.until(lambda: heating_ended(r), HOLD_END_S, 2)
        r.check(
            ended is not None,
            f"heating off within {HOLD_END_S:g} s of hot water starting, not held through it "
            f"(I26.1): {await r.s('control_state')}",
        )
        r.check(bool(sent_off(started)), f"an 'off' to the boiler since: {sent_off(started)}")
        if ended is not None:
            gone = time.time() - off_at
            r.check(
                gone < hold - DHW_MARGIN_S,
                f"let go {gone:.0f} s after VT's 'off', sooner than the hold in force ({hold:g} s)",
            )
    finally:
        with contextlib.suppress(Exception):
            await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        await r.ha.until(lambda: dhw_is(r, "off"), DHW_HOLD_RUN_MIN * 60 + 60, 5)
        await r.switch(False)
        await r.zones()


# V9 (I26.1; J4 on qas bdc1a78, and the testing session's list of 2026-12-12: the burner going out
# by itself during the hold was never shown — V6's and R19's burned through it): the boiler behind
# the gateway works to a setpoint clipped this low while the gateway still shows control's, so its
# water is too hot and its burner stops by itself, its heating still enabled — the burner's own
# stop, not hot water, not a fault (``plant.py``: too hot past its stop hysteresis at its lowest
# power). Its flame is seen out within FLAME_OUT_S: a step of the simulator, its report, the look.
CLIP_C = 20.0
FLAME_OUT_S = 30.0


async def flame_is(r: Run, state: str) -> bool:
    return await r.s(FLAME) == state


async def V9(r: Run):
    """I26.1: the burner going out by itself while VT's "off" is held ends the hold at that step —
    the rooms calling, the plugin heating on VT's call with the burner burning; VT's threshold
    raised above any count: VT's "off", held (heating on, no "off" to the boiler) DHW_AFTER_OFF_S
    into it; then the boiler's setpoint clipped behind the gateway to CLIP_C: too hot, its flame
    out, its heating still enabled; heating off within HOLD_END_S of the flame going out, an "off"
    to the boiler since, sooner than the hold in force would have let go — not held on with no
    flame. Not run where the hold in force is too short to tell. Put back: the clip lifted, VT's
    threshold as it was, control off"""
    threshold = await vt_threshold(r)
    before = (await r.ha.state(threshold) or {}).get("state")
    least = DHW_AFTER_OFF_S + FLAME_OUT_S + HOLD_END_S + DHW_MARGIN_S

    def sent_off(t: float) -> list[object]:
        return [c for c in r.cmds(t, "ch") if c[1] is False]

    try:
        await rooms(r, calling=True)
        await r.switch(True)
        heats = await r.ha.until(lambda: heats_on_vts_call(r), 600, 10)
        if not r.check(heats is not None, f"heating on VT's call: {await r.s('control_state')}"):
            return
        burns = await r.ha.until(lambda: heats_and_burns(r), BURN_S, LOOK_S)
        if not r.check(
            burns is not None,
            f"the burner burning on VT's call, no hot water (I26.1): flame {await r.s(FLAME)}, "
            f"hot water {await r.s(DHW_ACTIVE)}, {await r.s('control_state')}",
        ):
            return
        hold = await r.vt_off_hold()
        if hold < least:
            raise NotRun(
                f"the hold in force is {hold:g} s: too short to tell its end by the flame from its "
                f"own (at least {least:g} s)"
            )
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        off = await r.ha.until(lambda: helper_is(r, "off"), 60, 2)
        if not r.check(off is not None, "VT's helper off at once: VT's 'off'"):
            return
        off_at = time.time()
        await r.ha.wait(DHW_AFTER_OFF_S)
        held = await look(r)
        if not r.check(
            held.state == "heating" and held.flows is not False and not sent_off(off_at),
            f"VT's 'off' held while the burner burns, {DHW_AFTER_OFF_S:g} s into it: "
            f"{held.state}, heat flowing {held.flows}, 'off' sent {sent_off(off_at)}",
        ):
            return
        # W46: the hold of VT's "off" has a reason of its own, not VT's call.
        r.check(
            OFF_HELD in held.reasons and "demand" not in held.reasons,
            f"the reason {OFF_HELD} at that look, not demand: {held.reasons}",
        )
        clipped_at = time.time()
        await r.sim("clip_setpoint", at="boiler", value=CLIP_C)
        out = await r.ha.until(lambda: flame_is(r, "off"), FLAME_OUT_S, 1)
        if not r.check(
            out is not None,
            f"the burner out by itself, too hot for the boiler's setpoint clipped to {CLIP_C:g} °C "
            f"behind the gateway: flame {await r.s(FLAME)}, hot water {await r.s(DHW_ACTIVE)}",
        ):
            return
        ended = await r.ha.until(lambda: heating_ended(r), HOLD_END_S, 2)
        r.check(
            ended is not None,
            f"heating off within {HOLD_END_S:g} s of the flame going out, not held on without it "
            f"(I26.1): {await r.s('control_state')}",
        )
        r.check(bool(sent_off(clipped_at)), f"an 'off' to the boiler since: {sent_off(clipped_at)}")
        if ended is not None:
            gone = time.time() - off_at
            r.check(
                gone < hold - DHW_MARGIN_S,
                f"let go {gone:.0f} s after VT's 'off', sooner than the hold in force ({hold:g} s)",
            )
    finally:
        with contextlib.suppress(Exception):
            await r.sim("clip_setpoint", at="boiler")
        with contextlib.suppress(Exception):
            await r.ha.call("number", "set_value", entity_id=threshold, value=float(before or 1))
        await r.switch(False)
        await r.zones()


# V10 (VT 12.1.0, its pull request #2332; the owner's choice of 2026-12-15): VT's central boiler no
# longer calling during its activation delay cancels the delay, with no event; calling again
# begins a fresh, full delay, announced anew. Up to 12.0.0 the first delay ran on, and VT switched
# its helper on at its first end where the call was back by then. VT's call ends RAISE_AT_S into
# its delay and comes back AGAIN_AT_S into it; up to PAST_S past the first delay's end — half a
# minute before the fresh one's — VT's helper stays off and the plugin, not heating before (I23:
# the valves open first), heats on no wait VT gave up. VT's helper then goes on no sooner than the
# fresh delay's length after the call came back, less EARLY_S for the runner's own calls and looks.
RAISE_AT_S = 30.0
AGAIN_AT_S = 60.0
PAST_S = 30.0
EARLY_S = 5.0


async def V10(r: Run):
    """VT's activation delay cancelled and begun anew (VT 12.1.0), the plugin not heating: VT's
    delay set at 120 s; the rooms calling under VT's threshold raised above any count ("Gives no
    heat" says ``vt_not_calling``); the threshold put back — VT calls, its delay begins, the
    control state's reason ``activation_delay``, VT's helper off; RAISE_AT_S into it the
    threshold raised — VT cancels its delay —, AGAIN_AT_S into it put back — a fresh delay. Up to
    PAST_S past the first delay's end, VT's helper off and the plugin not heating; VT's helper on
    no sooner than 120 s after the call came back, then the boiler heats. Put back: VT's
    threshold as it was, its delay 0"""
    central, _zones = await vt_entries(r)
    threshold = await vt_threshold(r)
    before = (await r.ha.state(threshold) or {}).get("state")
    calls = float(before or 1)
    r.note(f"VT's threshold {threshold}: {before}")

    async def reasons() -> list[str]:
        return list(await r.attr("control_state", "reasons") or [])

    async def waiting() -> bool:
        return "activation_delay" in await reasons()

    async def heating() -> bool:
        return await r.s("control_state") == "heating"

    async def not_heating() -> bool:
        return not await heating()

    async def vt_not_calling() -> bool:
        shown = await r.st("no_heat")
        return shown["state"] == "on" and shown["attributes"].get("reason") == "vt_not_calling"

    async def at(moment: float) -> None:
        await r.ha.wait(max(0.0, moment - time.time()))

    try:
        await r.switch(True)
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        if not await set_vt_fields(
            r.ha.rest, central["entry_id"], "central_boiler", {DELAY: DELAY_S}
        ):
            raise NotRun("VT's central configuration offers no central boiler form")
        await r.ha.wait(90)  # VT reloads every thermostat
        idle = await r.ha.until(not_heating, await r.vt_off_hold() + 180, 10)
        r.check(idle is not None, f"the plugin not heating first: {await r.s('control_state')}")
        await rooms(r, calling=True)  # a full call: the valves stay open
        called = await r.ha.until(vt_not_calling, 420, 10)
        shown = await r.st("no_heat")
        if not r.check(
            called is not None,
            f"the rooms call under VT's threshold: {shown['state']} "
            f"{shown['attributes'].get('reason')}",
        ):
            return
        await r.ha.call("number", "set_value", entity_id=threshold, value=calls)
        first = time.time()
        got = await r.ha.until(waiting, 30, 2)
        r.check(got is not None, f"VT calls: its delay shown ({await reasons()})")
        r.check(await helper_is(r, "off"), "VT's helper off while its delay runs")
        await at(first + RAISE_AT_S)
        await r.ha.call("number", "set_value", entity_id=threshold, value=ABOVE_ANY_COUNT)
        await at(first + AGAIN_AT_S)
        await r.ha.call("number", "set_value", entity_id=threshold, value=calls)
        fresh = time.time()
        early: list[str] = []
        while time.time() < first + DELAY_S + PAST_S and not early:
            if await helper_is(r, "on"):
                early.append(f"VT's helper on {time.time() - first:.0f} s into the first delay")
            elif await heating():
                early.append(f"the plugin heating {time.time() - first:.0f} s into it")
            else:
                await r.ha.wait(5)
        r.check(
            not early,
            f"past the first delay's end ({DELAY_S + PAST_S:g} s), VT's helper off and the plugin "
            f"not heating — VT cancelled that delay: {early or 'so'}",
        )
        on = await r.ha.until(lambda: helper_is(r, "on"), DELAY_S + 120, 5)
        took = time.time() - fresh
        r.check(
            on is not None and took >= DELAY_S - EARLY_S,
            f"VT's helper on after its fresh delay: {took:.0f} s after the call came back "
            f"({'on' if on is not None else 'not on'})",
        )
        heats = await r.ha.until(heating, 120, 5)
        r.check(heats is not None, f"then the boiler heats ({heats and round(heats)} s after)")
    finally:
        with contextlib.suppress(Exception):
            await r.ha.call("number", "set_value", entity_id=threshold, value=calls)
        with contextlib.suppress(Exception):
            await set_vt_fields(r.ha.rest, central["entry_id"], "central_boiler", {DELAY: 0})
        await r.ha.wait(60)
        await r.switch(False)
        await r.zones()


# W46 (J4's notes on qas 4d5c1657): "Boiler now"'s three states — VT calling, the hold of its
# "off" with no room calling, nothing calling — and the Overview's status beside them, by the
# readings both read (``page_checks.now_problems``). A look within SETTLE_S of VT's helper's
# change, as the looks saw it, is not judged: the control step that follows the change comes at
# once and every 10 s, and its reasons may not be written yet. Measured by the runner's own looks,
# not Home Assistant's ``last_changed``: the runner's clock and Home Assistant's may differ. A hold
# in force under NOW_HOLD_LEAST_S leaves no look of it to judge; NOW_AFTER_S is VT's cycle ending
# its pulses once every room is satisfied (V2).
SETTLE_S = 15.0
NOW_HOLD_LEAST_S = 20.0
NOW_AFTER_S = 420.0


class NowLook(NamedTuple):
    """One look of V11: the runner's clock, ``now_problems``' readings (``now_shown``; besides
    them the boiler's ``flow`` and working ``setpoint``, for the words), heat flowing."""

    at: float
    shown: Mapping[str, Any]
    flows: bool | None


async def now_shown(r: Run) -> dict[str, Any]:
    """The readings ``now_problems`` judges — Control state, the Heat call, Calling for heat and
    VT's helper —, and the boiler's flow and working setpoint."""
    control = await r.st("control_state")
    attributes = control.get("attributes") or {}
    calling = await r.st("demand_count")
    lists = calling.get("attributes") or {}
    return {
        "helper": (await r.ha.state(VT_HELPER) or {}).get("state"),
        "state": control.get("state"),
        "reasons": attributes.get("reasons"),
        "unknown_zones": attributes.get("unknown_zones"),
        "call_reason": attributes.get("call_reason"),
        "called": await r.s("boiler_called"),
        "count": calling.get("state"),
        "calling_zones": lists.get("calling_zones"),
        "calling_circuits": lists.get("calling_circuits"),
        "flow": _number(await r.s(FLOW)),
        "setpoint": _number(await r.s(WORKING_SETPOINT)),
    }


async def now_look(r: Run) -> NowLook:
    return NowLook(time.time(), await now_shown(r), await heat_flows(r))


def _codes(seen: NowLook) -> list[str]:
    reasons = seen.shown.get("reasons")
    return [str(code) for code in reasons] if isinstance(reasons, list) else []


def _settled(looks: Sequence[NowLook]) -> list[bool]:
    """Whether each look is judged: not within SETTLE_S of VT's helper's change as the looks saw
    it, counted from the first look of the present run of looks showing its state; the first run,
    from the first look, counts as settled."""
    settled: list[bool] = []
    changed: float | None = None
    for i, seen in enumerate(looks):
        if i and seen.shown.get("helper") != looks[i - 1].shown.get("helper"):
            changed = seen.at
        settled.append(changed is None or seen.at - changed >= SETTLE_S)
    return settled


def _of_hold(seen: NowLook) -> bool:
    """A look of the hold of VT's "off": VT's helper not on, heating, not through VT's delay."""
    return (
        seen.shown.get("helper") != "on"
        and seen.shown.get("state") == "heating"
        and HELD not in _codes(seen)
    )


def now_verdict(looks: Sequence[NowLook]) -> list[str]:
    """V11's verdict on its looks — the first while VT calls, the others once every room is
    satisfied: what is wrong, in words. Each judged look (``_settled``) by what it shows — VT's
    helper on: no ``vt_off_held``; the hold of VT's "off" (``_of_hold``): ``vt_off_held`` and no
    ``demand``; idle: neither —; the first look VT calling in full (``now_problems``); at least
    one look of the hold with heat flowing in full, the last one's words where none is; the last
    look, judged, nothing calling in full. ``NotRun`` where no look of the hold with heat flowing
    was judged and nothing else is wrong: VT's helper never off, or heat stopped flowing first
    (I26.1 ends the hold)."""
    if not looks:
        raise NotRun("no look taken")
    start = looks[0].at
    settled = _settled(looks)
    problems: list[str] = []

    def at(seen: NowLook) -> str:
        return f"at {seen.at - start:.0f} s"

    held: list[NowLook] = []
    for seen, judged in zip(looks, settled, strict=True):
        if not judged:
            continue
        codes = _codes(seen)
        if seen.shown.get("helper") == "on" and OFF_HELD in codes:
            problems.append(f"{at(seen)}: VT's helper on, the reasons {codes} with {OFF_HELD}")
        if _of_hold(seen):
            if OFF_HELD not in codes or "demand" in codes:
                problems.append(
                    f"{at(seen)}: VT's 'off' held, the reasons {codes} — {OFF_HELD} wanted, "
                    "demand not"
                )
            if seen.flows is not False:
                held.append(seen)
        if seen.shown.get("state") == "idle" and (OFF_HELD in codes or "demand" in codes):
            problems.append(f"{at(seen)}: idle, the reasons {codes}")
    first = looks[0]
    problems += [f"{at(first)}, VT calling: {p}" for p in now_problems("calls", first.shown)]
    if not held:
        if problems:
            return problems
        last = looks[-1]
        if all(seen.shown.get("helper") == "on" for seen in looks):
            raise NotRun(f"VT's helper never off in {last.at - start:.0f} s of looks")
        raise NotRun(
            "heat stopped flowing before a look could judge the hold of VT's 'off' (I26.1): "
            f"the last look's flow {last.shown.get('flow')}, setpoint {last.shown.get('setpoint')}"
        )
    if all(now_problems("held", seen.shown) for seen in held):
        last_held = held[-1]
        problems += [
            f"{at(last_held)}, VT's 'off' held: {p}" for p in now_problems("held", last_held.shown)
        ]
    last = looks[-1]
    if not settled[-1]:
        problems.append(f"{at(last)}: the last look within {SETTLE_S:g} s of VT's helper's change")
    else:
        problems += [f"{at(last)}, nothing calling: {p}" for p in now_problems("none", last.shown)]
    return problems


async def V11(r: Run):
    """W46 (J4's notes on qas 4d5c1657): "Boiler now"'s three states and the Overview's status
    beside them — the rooms calling, the plugin heating on VT's call with the burner burning: VT
    calling, the reason ``demand``; then every room satisfied: VT's "off" held with no room
    calling, the reason ``vt_off_held`` (the drawing's "burning · no room calls"); then idle for
    ``no_demand``, the Heat call off — a look every LOOK_S until idle for SETTLE_S, or the hold in
    force, NOW_AFTER_S and SETTLE_S passed (``now_verdict``). Not run where the hold in force is
    under NOW_HOLD_LEAST_S (a hold on its way to none, which moves at most 30 s a day, or none:
    0 s), or where heat stops flowing before a look of the hold (I26.1). Put back: control off,
    the rooms as before"""
    try:
        await rooms(r, calling=True)
        await r.switch(True)
        heats = await r.ha.until(lambda: heats_on_vts_call(r), 600, 10)
        if not r.check(heats is not None, f"heating on VT's call: {await r.s('control_state')}"):
            return
        burns = await r.ha.until(lambda: heats_and_burns(r), BURN_S, LOOK_S)
        if not r.check(
            burns is not None,
            f"the burner burning on VT's call, no hot water (I26.1): flame {await r.s(FLAME)}, "
            f"hot water {await r.s(DHW_ACTIVE)}, {await r.s('control_state')}",
        ):
            return
        hold = await r.vt_off_hold()
        if hold < NOW_HOLD_LEAST_S:
            raise NotRun(
                f"the hold in force is {hold:g} s: no look of it to judge (at least "
                f"{NOW_HOLD_LEAST_S:g} s)"
            )
        looks = [await now_look(r)]
        await rooms(r, calling=False)
        deadline = time.time() + hold + NOW_AFTER_S + SETTLE_S
        idle_since: float | None = None
        while time.time() < deadline:
            await r.ha.wait(LOOK_S)
            seen = await now_look(r)
            looks.append(seen)
            if seen.shown.get("state") != "idle":
                idle_since = None
            elif idle_since is None:
                idle_since = seen.at
            elif seen.at - idle_since >= SETTLE_S:
                break
        problems = now_verdict(looks)
        for problem in problems:
            r.check(False, problem)
        if not problems:
            judged = sum(
                judged and _of_hold(seen)
                for seen, judged in zip(looks, _settled(looks), strict=True)
            )
            r.check(True, f"Boiler now's three states as shown: {judged} looks of the hold judged")
    finally:
        with contextlib.suppress(Exception):
            await r.switch(False)
        await r.zones()


# V13 (W64): the boiler's own pause. The simulator's burner waits PAUSE_LOCKOUT_S after a stop, past
# every step of the scenario; its pump runs its overrun of PUMP_OVERRUN_S (condensing_small,
# ``profiles.py``) after the stop and then stands. The plugin tells the pause 60 s after it saw both
# off (``core/boiler_pause.py``, PAUSE_WAIT_S), at a control step: from the runner's first look at
# the pump off, a step sooner to two steps, the simulator's report and a look later.
COUNT_PAUSES = "count_pauses"
PUMP = "binary_sensor.boiler_sim_pump_running"
PUMP_OVERRUN_S = 300.0
PAUSE_LOCKOUT_S = 1800.0
PAUSE_DRAW_MIN = 3.0
PAUSE_LOOK_S = 2.0
PAUSE_TOLD_S = (50.0, 95.0)
PAUSE_SETTLE_S = 20.0  # a change seen by the simulator, the plugin's step and the look
WAITING, COUNTED = "waiting_for_pump", "counted"


class PauseLook(NamedTuple):
    """One look at "Gives no heat" and the boiler."""

    state: object
    reason: object
    pauses: object  # its attribute ``boiler_pauses``; ``None`` where it is not there
    pump: object
    flame: object


async def pause_look(r: Run) -> PauseLook:
    shown = await r.st("no_heat")
    given = shown["attributes"]
    return PauseLook(
        shown["state"],
        given.get("reason"),
        given.get("boiler_pauses"),
        await r.s(PUMP),
        await r.s(FLAME),
    )


async def pause_looks(
    r: Run, done: Callable[[PauseLook], bool], within: float
) -> tuple[list[PauseLook], float | None]:
    """A look every PAUSE_LOOK_S until one is ``done``: the looks and the seconds it took;
    ``None`` where none was within ``within``."""
    since = time.time()
    looks: list[PauseLook] = []
    while True:
        looks.append(await pause_look(r))
        took = time.time() - since
        if done(looks[-1]):
            return looks, took
        if took >= within:
            return looks, None
        await r.ha.wait(PAUSE_LOOK_S)


def told(looks: Sequence[PauseLook]) -> str:
    """ "Gives no heat" over the looks, each run counted, for a check's text."""
    return counted([f"{seen.state} {seen.reason}" for seen in looks])


async def put_back(*steps: Callable[[], Awaitable[object]]) -> None:
    """Every step run, also after one that failed; then the failures raised together, so that a
    scenario leaves behind as little as it can, and says what."""
    failed: list[Exception] = []
    for step in steps:
        try:
            await step()
        except Exception as err:
            failed.append(err)
    if failed:
        raise ExceptionGroup("not everything was put back", failed)


async def V13(r: Run):
    """W64: the boiler's own pause, its pump standing. With "Count the boiler's own pauses" on: the
    burner burning on VT's call; VT's threshold raised above any count — the burner out, the pump
    seen running on, so its signal believed (``boiler_pauses`` "counted") —, then the pump standing;
    the threshold put back inside the boiler's restart wait: "Gives no heat" from
    ``vt_not_calling`` to ``boiler_pause`` with no "off" between; a hot-water draw: ``hot_water``,
    off while the pump runs on after it, ``boiler_pause`` again 60 s after it stops, off once the
    burner lights; heating commanded all through. With the switch off: the same burn, overrun and
    standing pump with VT calling again, and the sensor off.
    Not run where the pump never stood. Put back: the switch, the boiler's lockout, control off,
    VT's threshold and the rooms as they were"""
    threshold = await vt_threshold(r)
    shown = (await r.ha.state(threshold) or {}).get("state")
    try:
        before = float(shown)
    except TypeError, ValueError:
        raise NotRun(f"VT's threshold is not known, so it could not be put back: {shown}") from None
    entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
    switched = (await options_shown(r.ha.rest, entry_id, "heating") or {}).get(COUNT_PAUSES)
    if not isinstance(switched, bool):
        raise NotRun('"Heating" does not ask "Count the boiler\'s own pauses" on this instance')

    async def count(on: bool) -> None:
        """The switch saved; the plugin reloads and forgets what the pump's signal showed."""
        await save_options(
            r.ha.rest, entry_id, {COUNT_PAUSES: on}, ("heating",), required=[COUNT_PAUSES]
        )
        await r.ha.wait(30)
        r.ent.update(await r.ha.entities())

    async def lockout(seconds: float, **pump: bool) -> None:
        """The simulator's restart wait; a refusal told, as the next scenario would run on it."""
        answer = await r.sim("set_lockout", seconds=seconds, **pump)
        if isinstance(answer, dict) and "error" in answer:
            raise RuntimeError(f"the simulator's lockout was not set to {seconds:g} s: {answer}")

    async def count_needed(rooms_calling: float) -> None:
        """VT's threshold set; a refusal told, as with the lockout."""
        answer = await r.ha.call("number", "set_value", entity_id=threshold, value=rooms_calling)
        if isinstance(answer, dict) and "error" in answer:
            raise RuntimeError(f"VT's threshold was not set to {rooms_calling:g}: {answer}")

    async def pump_stands() -> list[PauseLook]:
        """The looks until the pump stands, the burner out."""
        looks, took = await pause_looks(
            r, lambda seen: seen.pump == "off" and seen.flame == "off", PUMP_OVERRUN_S + 60
        )
        if took is None:
            raise NotRun(
                f"the pump never stood in the boiler's wait: pump {looks[-1].pump}, "
                f"flame {looks[-1].flame}"
            )
        return looks

    async def stopped_by_vt() -> bool:
        """VT's threshold above any count in a burn: the burner out, the pump seen running on — so
        its signal may be believed —, then standing in the boiler's wait."""
        await lockout(PAUSE_LOCKOUT_S, pump_stands=True)
        hold = await r.vt_off_hold()
        await count_needed(ABOVE_ANY_COUNT)
        out = await r.ha.until(lambda: flame_is(r, "off"), hold + 60, LOOK_S)
        if not r.check(out is not None, f"VT's 'off': the burner out ({await r.s(FLAME)})"):
            return False
        ran_on = await pause_look(r)
        await pump_stands()
        if ran_on.pump != "on":
            raise NotRun("the pump was not seen running on after the burner went out")
        return True

    try:
        await count(True)
        await rooms(r, calling=True)
        await r.switch(True)
        # Before any burn has ended: belief takes one and the pump's 30 s after it.
        looks, _took = await pause_looks(r, lambda seen: seen.pauses is not None, 60)
        r.check(
            looks[-1].pauses == WAITING,
            f"after the reload the pump's signal is not believed yet: boiler_pauses "
            f"{looks[-1].pauses}",
        )
        heats = await r.ha.until(lambda: heats_on_vts_call(r), 600, 10)
        if not r.check(heats is not None, f"heating on VT's call: {await r.s('control_state')}"):
            return
        burns = await r.ha.until(lambda: heats_and_burns(r), BURN_S, LOOK_S)
        if not r.check(
            burns is not None,
            f"the burner burning on VT's call, no hot water: flame {await r.s(FLAME)}, "
            f"hot water {await r.s(DHW_ACTIVE)}, {await r.s('control_state')}",
        ):
            return
        seen = await pause_look(r)
        r.check(
            seen.state == "off" and seen.pauses in (WAITING, COUNTED),
            f"the burner burns: gives no heat {seen.state}, its boiler_pauses {seen.pauses}",
        )

        # The overrun after VT's stop: the pump's signal earns belief, then the pump stands.
        if not await stopped_by_vt():
            return
        seen = await pause_look(r)
        r.check(
            seen.pauses == COUNTED,
            f"the pump seen running on after the burn: its signal believed ({seen.pauses})",
        )
        r.check(
            (seen.state, seen.reason) == ("on", "vt_not_calling"),
            f"the rooms call below VT's threshold: gives no heat {seen.state} {seen.reason}",
        )

        # One gap told as one: VT calls again inside the boiler's wait, the pump standing.
        called = time.time()
        await count_needed(before)
        looks, took = await pause_looks(r, lambda seen: seen.reason == "boiler_pause", 90)
        more, _took = await pause_looks(r, lambda seen: seen.state != "on", 30)
        looks += more
        r.check(
            took is not None and {seen.state for seen in looks} == {"on"},
            f"VT calls inside the boiler's wait: from vt_not_calling to boiler_pause with no "
            f"'off' between: {told(looks)}",
        )
        r.check(
            {seen.pump for seen in looks} == {seen.flame for seen in looks} == {"off"},
            f"the pump and the burner off meanwhile: pump {counted([s.pump for s in looks])}, "
            f"flame {counted([s.flame for s in looks])}",
        )
        r.check(
            await heats_on_vts_call(r), f"control heats all along: {await r.s('control_state')}"
        )

        # A draw, whose end starts the boiler's wait anew.
        await r.sim("start_dhw", minutes=PAUSE_DRAW_MIN)
        looks, took = await pause_looks(r, lambda seen: seen.reason == "hot_water", 60)
        r.check(took is not None, f"a hot-water draw: gives no heat for hot_water: {told(looks)}")
        over = await r.ha.until(lambda: dhw_is(r, "off"), PAUSE_DRAW_MIN * 60 + 60, LOOK_S)
        if not r.check(over is not None, f"the draw is over: {await r.s(DHW_ACTIVE)}"):
            return
        await r.ha.wait(PAUSE_SETTLE_S)
        looks = await pump_stands()
        r.check(
            {seen.state for seen in looks[:-1]} == {"off"},
            f"the pump runs on after the draw: gives no heat off: {told(looks[:-1])}",
        )
        looks, took = await pause_looks(
            r, lambda seen: seen.reason == "boiler_pause", PAUSE_TOLD_S[1] + 30
        )
        r.check(
            took is not None and PAUSE_TOLD_S[0] <= took <= PAUSE_TOLD_S[1],
            f"the pump stands: boiler_pause {took and round(took)} s after it stopped "
            f"({PAUSE_TOLD_S[0]:g} to {PAUSE_TOLD_S[1]:g} s): {told(looks)}",
        )

        await lockout(0)  # the burner free to light
        looks, took = await pause_looks(r, lambda seen: seen.pump == "on" or seen.flame == "on", 90)
        r.check(took is not None, "the wait over: the pump or the burner is back")
        looks, took = await pause_looks(r, lambda seen: seen.state == "off", PAUSE_SETTLE_S)
        r.check(took is not None, f"then gives no heat off: {told(looks)}")
        # From VT's call on: until its helper is on the "off" before it may be repeated once more.
        sent = r.cmds(called, "ch")
        sent = sent[sent.index(("ch", True)) :] if ("ch", True) in sent else []
        r.check(
            bool(sent) and ("ch", False) not in sent,
            f"heating commanded all through the pauses, no 'off' sent: {counted(sent)}",
        )
        r.check(bool(r.cmds(called, "setpoint")), "the setpoint repeated as before")

        # The switch off: the same burn, overrun and standing pump, and nothing told.
        await count(False)
        burns = await r.ha.until(lambda: heats_and_burns(r), BURN_S, LOOK_S)
        if not r.check(burns is not None, f"the burner burning again: {await r.s(FLAME)}"):
            return
        if not await stopped_by_vt():
            return
        await count_needed(before)
        heats = await r.ha.until(lambda: heats_on_vts_call(r), 90, LOOK_S)
        if not r.check(heats is not None, f"VT calls again: {await r.s('control_state')}"):
            return
        await r.ha.wait(PAUSE_SETTLE_S)
        looks, _took = await pause_looks(r, lambda _seen: False, PAUSE_TOLD_S[1] + 30)
        r.check(
            {(seen.state, seen.pauses, seen.pump) for seen in looks} == {("off", None, "off")},
            f"the switch off, the pump standing: gives no heat off, no boiler_pauses: "
            f"{told(looks)}, boiler_pauses {counted([seen.pauses for seen in looks])}",
        )
    finally:

        async def control_off() -> None:
            if await r.s("control") == "on":
                await r.switch(False)
                await r.ha.wait(10)

        # Each run whatever the one before it did: other scenarios rely on the switch being off.
        await put_back(
            lambda: lockout(PROFILE_LOCKOUT_S),
            lambda: count_needed(before),
            control_off,
            r.zones,
            lambda: count(switched),  # raises where it is not saved
        )


SCENARIOS.update({f.__name__: f for f in (V2, V3, V4, V5, V6, V7, V8, V9, V10, V11, V12, V13)})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
