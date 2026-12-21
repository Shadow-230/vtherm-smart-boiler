"""J4's scenarios for the outdoor cut-off (W33, docs/en/development/plans/plan-w33-outdoor-cutoff.md,
"J4"), on the gateway instance: above the threshold — 20 °C with a band of 1 K by default —
control holds central heating off whatever VT calls.

The simulator brings each situation about: ``boiler_sim.set_outdoor`` (the weather entity reads
it + 0.5 K), ``fail_signal`` with ``outdoor`` and ``weather``, ``set_room_temperature``, VT's
central mode, and ``j4_faults.restart_with_stores``. The cut-off compares the lower of the
reading and the curve's 3-h mean, so a scenario starts the mean at 25 °C with
``forget_control_memory``, as U1 does.

"No heat" is read where the boiler gets it: for a minute, every 5 s, VT's helper on, the
gateway's CH enable off and no flame; control idle with its last CH command off and the reason
``outdoor_cutoff``. "Heat" is control's demand with the gateway's CH enable on. Each scenario
puts the instance back: the outdoor signals, VT's central mode, the living room, the outdoor
temperature (3 °C, the curve's mean started again there), the option at its defaults, control
off.

- OC1, steps 1 and 2: at 25 °C, a room calling: no heat, the reason and the binary sensor
  shown, the journal's start; 19.5 °C, inside the band: still no heat, no end; 18.5 °C: heat at
  that step, the journal's end.
- OC2, steps 3 to 5: holding at 25 °C, both outdoor signals lost for 3 min: still no heat, the
  source ``held``; back: still no heat, no start or end in the journal. VT's "Frost protection"
  and a room at 4 °C: VT's frost call held off. The plugin restarted at 25 °C: no heat once its
  recognition period has ended.
- OC3, step 6: a threshold of 10 °C with a band of 1.5 K refused, nothing saved.
- OC4, step 7: the release after the hour, without waiting it — the plugin started with both
  outdoor signals lost and a stored last reading two hours old: heat where VT calls, the status
  ``no_live_reading``; the signals back at 25 °C: no heat again at once.
- OC5, step 8: the weather entity standing in for the lost sensor (W33-D16): holding at 25 °C,
  the sensor lost and the weather entity at 17.5 °C: still no heat within the hour, the source
  ``weather`` and its value shown; the sensor back at 17 °C: heat at that step.
- OC6 (W40, docs/en/development/plans/plan-w40-outdoor-day-mean.md, W40-D4): a sensor the plugin
  had found stuck stays out of the curve and the cut-off across a restart without the weather
  entity, until its reading moves.

Not here, covered by the tests (the plan): the weather entity deciding once the hour has run —
the cut-off's memory of the sensor is not stored, so a restart cannot stand in for the hour —
and a frozen reading (6 h, and no simulator service keeps a value available while it stops
reporting).

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/cutoff.py OC1 OC2 OC3 OC4 OC5 OC6
"""

from __future__ import annotations

import asyncio
import sys
import time
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from options import VT_HELPER
from run import (
    E5_CH_READ_BACK,
    FLAME,
    SCENARIOS,
    ZONES,
    NotRun,
    Run,
    _demand,
    _no_heat_since,
    forget_control_memory,
    main,
)
from walk import options_shown, save_options

PLUGIN = "vtherm_smart_boiler"
FAULTS = "j4_faults"
HELPER = VT_HELPER  # VT's central boiler: on while VT calls
CH_ENABLED = E5_CH_READ_BACK  # the gateway's CH enable, read back: what the boiler gets
CENTRAL_MODE = "select.central_configuration_central_mode"
AUTO = "Auto"
FROST = "Frost protection"
OUTDOOR_SIGNALS = ("outdoor", "weather")
# The two entities the instance's plugin reads them from (setup_instance.py SIGNALS).
OUTDOOR_SENSOR = "sensor.boiler_sim_outdoor"
WEATHER_ENTITY = "weather.boiler_sim_weather"

LEFT_OUT_ALARM = "alarm_outdoor_sensor_suspect"  # "outdoor sensor left out" (W40)

# The option in "Control mode" (the plugin's ``control_config``) and its defaults.
SWITCH = "outdoor_cutoff"  # also the binary sensor's key
THRESHOLD = "outdoor_cutoff_temperature"
BAND = "outdoor_cutoff_band"
DEFAULTS: dict[str, object] = {SWITCH: True, THRESHOLD: 20.0, BAND: 1.0}
REFUSED: dict[str, object] = {SWITCH: True, THRESHOLD: 10.0, BAND: 1.5}  # returns at 8.5 °C
FLOOR_ERROR = "outdoor_cutoff_below_floor"  # on the band's field

# Outdoor temperatures, °C.
WARM = 25.0  # above the threshold
IN_BAND = 19.5  # above threshold − band: a hold goes on
BELOW_BAND = 18.5  # at or below threshold − band: a hold ends
STAND_IN = 17.0  # step 8: the sensor's value; the weather entity reads it + WEATHER_BIAS
WEATHER_BIAS = 0.5  # the simulator's weather entity (boiler_sim/weather.py)
BASE_OUTDOOR = 3.0  # the simulator's own, as the runner's reset puts it
SHOWN_K = 0.15  # a value shown to 0.1 K

# The room VT calls for: this far under its target, VT calls at full duty.
LIVING = "zone_living"
LIVING_VALVE = f"switch.boiler_sim_{LIVING}_valve"  # its underlying heater in the simulator
CALLING_K = 3.0
FROST_ROOM = 4.0
FULL_DUTY = 0.99  # VT's duty (``on_percent``) for a room at its full call, as mixing.py reads it
FULL_CALL_S = 70.0  # that call held this long in a row: longer than an on-part at the room's old
# duty, which VT still runs after it shows the new one (L52; mixing.py's VALVE_ON_S)

# Times, s.
VT_CALLS_S = 420.0  # VT reacts to a room within its cycle (5 min)
STARTED_S = 720.0  # the recognition period after a start (10 min at most), and a few steps
STEP_S = 60.0  # a new reading acts within this: control steps every 10 s
WATCH_S = 60.0  # "no heat" watched this long
POLL_S = 5.0
DROPOUT_S = 180.0  # step 3: both outdoor signals lost this long, well inside the curve's hour
HOURS_BACK_S = 2 * 3600.0  # step 7: the stored last reading this old, past the curve's hour
RELOAD_S = 30.0  # the entry runs again after a reload or a restart


# --- what the scenarios read -----------------------------------------------------------------


async def vt_calls(r: Run) -> bool:
    return (await r.ha.state(HELPER) or {}).get("state") == "on"


async def vt_quiet(r: Run) -> bool:
    return (await r.ha.state(HELPER) or {}).get("state") == "off"


def near(value: object, expected: float) -> bool:
    """A value shown, to 0.1 K, is ``expected``."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return abs(value - expected) <= SHOWN_K


async def shown(r: Run) -> dict[str, Any]:
    """What the cut-off shows: Control state's status, threshold, band, the value read and its
    source, the reasons; the binary sensor and its attributes; the Heat call's reason and
    "boiler gives no heat"."""
    control = (await r.st("control_state"))["attributes"]
    sensor = await r.st(SWITCH)
    no_heat = await r.st("no_heat")
    return {
        "status": control.get("outdoor_cutoff"),
        "threshold": control.get("outdoor_cutoff_threshold"),
        "band": control.get("outdoor_cutoff_band"),
        "outdoor": control.get("curve_outdoor_now"),
        "source": control.get("outdoor_source"),
        "reasons": control.get("reasons") or [],
        "sensor": sensor["state"],
        "sensor_status": sensor["attributes"].get("status"),
        "sensor_outdoor": sensor["attributes"].get("outdoor"),
        "sensor_source": sensor["attributes"].get("source"),
        "call_reason": await r.attr("boiler_called", "call_reason"),
        "no_heat": (no_heat["state"], no_heat["attributes"].get("reason")),
    }


async def reads(r: Run, value: float, source: str) -> bool:
    """The curve reads ``value`` from ``source`` now (Control state)."""
    control = (await r.st("control_state"))["attributes"]
    return near(control.get("curve_outdoor_now"), value) and control.get("outdoor_source") == source


async def holds(r: Run) -> bool:
    """The cut-off holds heating off now: its reason on Control state — shown only while VT
    calls —, the gateway's CH enable off and no flame."""
    reasons = await r.attr("control_state", "reasons") or []
    return (
        "outdoor_cutoff" in reasons
        and "zones_recognition" not in reasons
        and await r.s(CH_ENABLED) == "off"
        and await r.s(FLAME) != "on"
    )


async def no_heat(r: Run, what: str, since: float, seconds: float = WATCH_S) -> bool:
    """No heat while VT calls, read every POLL_S for ``seconds``: VT's helper on, the gateway's
    CH enable off and no flame at every read; then control idle with its last CH command since
    ``since`` off, and the reason ``outdoor_cutoff``."""
    seen: list[tuple[bool, object, object]] = []
    for i in range(round(seconds / POLL_S) + 1):
        if i:
            await r.ha.wait(POLL_S)
        seen.append((await vt_calls(r), await r.s(CH_ENABLED), await r.s(FLAME)))
    calling = sum(1 for vt, _ch, _flame in seen if vt)
    off = all(ch == "off" and flame != "on" for _vt, ch, flame in seen)
    state = await r.st("control_state")
    reasons = state["attributes"].get("reasons") or []
    idle = await _no_heat_since(r, since)
    # Without VT's call, no heat proves nothing.
    r.check(calling == len(seen), f"{what}: VT calls at every read ({calling} of {len(seen)})")
    return r.check(
        off and idle and "outdoor_cutoff" in reasons,
        f"{what}: no heat for {seconds:g} s — the gateway's CH enable "
        f"{sorted({str(ch) for _vt, ch, _f in seen})} and the flame "
        f"{sorted({str(f) for _vt, _ch, f in seen})} at {len(seen)} reads; control "
        f"{state['state']}, its last CH command {r.cmds(since, 'ch')[-1:]}, reasons {reasons}",
    )


async def heats(r: Run, what: str) -> bool:
    """Heat within STEP_S: control's demand with the gateway's CH enable on."""
    took = await r.ha.until(lambda: _demand(r), STEP_S, 2)
    return r.check(
        took is not None,
        f"{what}: heat within {STEP_S:g} s, control's demand with the gateway's CH enable on "
        f"(after {took and round(took)} s): {await r.s('control_state')}, "
        f"{await r.attr('control_state', 'reasons')}, CH enable {await r.s(CH_ENABLED)}",
    )


# --- what the scenarios do -------------------------------------------------------------------


def living_target() -> float:
    return dict(ZONES)[LIVING]


async def living_calls(r: Run) -> bool:
    """The living room calling at this read: its duty full (where its climate shows one), its
    valve on, and VT's helper on. VT's helper alone proves nothing: another room's short pulse
    turns it on (a bedroom's SmartPI at 0.009), while VT applies the living room's new duty only
    at its next cycle (L52), so a step taken at the helper's first "on" saw it go off again (L64,
    J4 on qas 634eb54). One read can still fall in the old duty's on-part: ``room_calls`` wants it
    FULL_CALL_S in a row."""
    attributes = (await r.ha.state(f"climate.{LIVING}") or {}).get("attributes") or {}
    duty = attributes.get("on_percent")
    full = duty is None or (
        isinstance(duty, int | float) and not isinstance(duty, bool) and duty >= FULL_DUTY
    )
    return full and await r.s(LIVING_VALVE) == "on" and await vt_calls(r)


async def room_calls(r: Run, temperature: float | None = None) -> bool:
    """The living room put under its target — CALLING_K under it, or at ``temperature`` — and
    its own call (``living_calls``) held FULL_CALL_S in a row within VT_CALLS_S of its start,
    checked."""
    room = living_target() - CALLING_K if temperature is None else temperature
    await r.sim("set_room_temperature", zone=LIVING, temperature=room)
    since: list[float] = []

    async def held() -> bool:
        # One read can catch the old cycle's on-part: VT shows the new duty at once and applies
        # it only at its next cycle (L52), so the call must hold FULL_CALL_S in a row.
        if not await living_calls(r):
            since.clear()
            return False
        if not since:
            since.append(time.time())
        return time.time() - since[0] >= FULL_CALL_S

    took = await r.ha.until(held, VT_CALLS_S + FULL_CALL_S, 5)
    living = (await r.ha.state(f"climate.{LIVING}") or {}).get("attributes") or {}
    return r.check(
        took is not None,
        f"VT calls for the living room at {room:g} °C, its own duty full and its valve on for "
        f"{FULL_CALL_S:g} s in a row ({took and round(took)} s): duty "
        f"{living.get('on_percent')}, valve {await r.s(LIVING_VALVE)}, VT's helper "
        f"{await r.s(HELPER)}",
    )


async def central_mode(r: Run, option: str) -> None:
    answer = await r.ha.call("select", "select_option", entity_id=CENTRAL_MODE, option=option)
    if isinstance(answer, dict) and answer.get("error"):
        r.note(f"VT's central mode not set to {option}: {answer['error']}")


async def hold_at_warm(r: Run) -> float | None:
    """The outdoor reading at WARM, the curve's mean started there (as U1), the living room
    calling, control switched on, and the cut-off holding heating off once control has started —
    checked. When control was switched on; ``None`` where VT did not call or nothing held."""
    await r.sim("set_outdoor", temperature=WARM)
    await forget_control_memory(r)
    if not await room_calls(r):
        return None
    t = time.time()
    await r.switch(True)
    took = await r.ha.until(lambda: holds(r), STARTED_S, 5)
    r.check(
        took is not None,
        f"at {WARM:g} °C the cut-off holds heating off once control has started "
        f"({took and round(took)} s): {await shown(r)}",
    )
    return None if took is None else t


async def defaults_back(r: Run) -> None:
    """The option at its defaults, as "Control mode" shows it; saved only where it differs."""
    entry_id = (await r.ha.entry(PLUGIN))["entry_id"]
    form = await options_shown(r.ha.rest, entry_id, "mode") or {}
    found = {key: form.get(key) for key in DEFAULTS}
    if found == DEFAULTS:
        return
    r.note(f"the cut-off put back to its defaults from {found}")
    await save_options(r.ha.rest, entry_id, DEFAULTS, ("mode",), required=list(DEFAULTS))
    await r.ha.wait(15)  # the entry reloads


async def back_to_base(r: Run, forget: bool = True) -> None:
    """The instance as the scenario found it: the outdoor signals back, VT's central mode
    "Auto", the living room at its target, the outdoor temperature 3 °C, the option at its
    defaults; with ``forget``, the control memory forgotten so the curve's mean starts again at
    3 °C (control off), else control switched off."""
    for signal in OUTDOOR_SIGNALS:
        await r.sim("fail_signal", signal=signal, failed=False)
    await central_mode(r, AUTO)
    await r.sim("set_room_temperature", zone=LIVING, temperature=living_target())
    await r.sim("set_outdoor", temperature=BASE_OUTDOOR)
    await defaults_back(r)
    if forget:
        await forget_control_memory(r)
    elif await r.s("control") == "on":
        await r.switch(False)
        await r.ha.wait(10)


# --- the scenarios ---------------------------------------------------------------------------


async def OC1(r: Run):
    """the outdoor cut-off at its defaults, 20 °C with 1 K (W33 steps 1 and 2): at 25 °C — the
    curve's mean started there — and a room calling, no heat: the gateway's CH enable off and no
    flame while VT calls; the reason outdoor_cutoff on Control state, the Heat call and "boiler
    gives no heat", the binary sensor "Outdoor cut-off" on, the journal's start. At 19.5 °C,
    inside the band: still no heat, no end in the journal; at 18.5 °C: heat at that step, the
    binary sensor off, the journal's end"""
    try:
        t = await hold_at_warm(r)
        if t is None:
            return
        await no_heat(r, f"at {WARM:g} °C", t)
        s = await shown(r)
        r.check(
            s["status"] == "holding"
            and near(s["threshold"], 20.0)
            and near(s["band"], 1.0)
            and s["source"] == "sensor"
            and near(s["outdoor"], WARM),
            f"Control state: holding at 20 °C with 1 K, the sensor's {WARM:g} °C: {s}",
        )
        r.check(
            s["call_reason"] == "outdoor_cutoff" and s["no_heat"] == ("on", "outdoor_cutoff"),
            f"the Heat call's reason and 'boiler gives no heat': {s['call_reason']}, {s['no_heat']}",
        )
        r.check(
            s["sensor"] == "on"
            and s["sensor_status"] == "holding"
            and s["sensor_source"] == "sensor"
            and near(s["sensor_outdoor"], WARM),
            f"the binary sensor 'Outdoor cut-off' on: {s['sensor']}, {s['sensor_status']}, "
            f"{s['sensor_outdoor']} from {s['sensor_source']}",
        )
        kinds = await r.journal(t)
        r.check("cutoff_start" in kinds, f"the journal's start: {kinds}")
        # Step 2: the band.
        if not await room_calls(r):
            return
        t2 = time.time()
        await r.sim("set_outdoor", temperature=IN_BAND)
        read = await r.ha.until(lambda: reads(r, IN_BAND, "sensor"), STEP_S, 2)
        r.check(read is not None, f"the sensor's {IN_BAND:g} °C read: {await shown(r)}")
        await no_heat(r, f"at {IN_BAND:g} °C, inside the band", t2)
        s = await shown(r)
        r.check(
            s["status"] == "holding" and s["sensor"] == "on",
            f"still holding inside the band: {s['status']}, the binary sensor {s['sensor']}",
        )
        kinds = await r.journal(t2)
        r.check("cutoff_end" not in kinds, f"no end in the journal inside the band: {kinds}")
        t3 = time.time()
        await r.sim("set_outdoor", temperature=BELOW_BAND)
        if await heats(r, f"at {BELOW_BAND:g} °C, at or below the threshold less the band"):
            s = await shown(r)
            r.check(
                s["status"] == "below" and s["sensor"] == "off" and near(s["outdoor"], BELOW_BAND),
                f"released: {s['status']} at {s['outdoor']}, the binary sensor {s['sensor']}",
            )
        kinds = await r.journal(t3)
        r.check("cutoff_end" in kinds, f"the journal's end: {kinds}")
    finally:
        await back_to_base(r)


async def OC2(r: Run):
    """the outdoor cut-off holding at 25 °C (W33 steps 3 to 5): both outdoor signals lost for
    3 min — still no heat, the curve's last value held and its source held shown; back — still no
    heat, no start or end in the journal. VT's "Frost protection" with the living room at 4 °C —
    VT's frost call held off, no heat (the owner's decision: nothing releases the cut-off for a
    cold room). The plugin restarted (its entry reloaded) at 25 °C — no heat once its
    recognition period has ended"""
    try:
        t = await hold_at_warm(r)
        if t is None:
            return
        # A minute of no heat first: the journal's start lies well before the dropout's reads.
        await no_heat(r, f"at {WARM:g} °C", t)
        # Step 3: both outdoor signals lost, well inside the curve's hour.
        t3 = time.time()
        for signal in OUTDOOR_SIGNALS:
            await r.sim("fail_signal", signal=signal)
        lost = await r.ha.until(lambda: reads(r, WARM, "held"), STEP_S, 2)
        r.check(lost is not None, f"both signals lost: the value held, shown: {await shown(r)}")
        await no_heat(r, "both outdoor signals lost", t3, DROPOUT_S)
        s = await shown(r)
        r.check(
            s["status"] == "holding" and s["source"] == "held" and s["sensor"] == "on",
            f"still holding on the held value after {round(time.time() - t3)} s: {s}",
        )
        for signal in OUTDOOR_SIGNALS:
            await r.sim("fail_signal", signal=signal, failed=False)
        back = await r.ha.until(lambda: reads(r, WARM, "sensor"), STEP_S, 2)
        r.check(back is not None, f"the sensor's {WARM:g} °C read again: {await shown(r)}")
        await no_heat(r, "the outdoor signals back", t3)
        kinds = await r.journal(t3)
        r.check(
            "cutoff_start" not in kinds and "cutoff_end" not in kinds,
            f"no start or end in the journal through the dropout: {kinds}",
        )
        # Step 4: VT's frost call. First VT stops calling for the living room under its frost
        # preset, so the call that follows is the frost call.
        t4 = time.time()
        await central_mode(r, FROST)
        r.check(await r.s(CENTRAL_MODE) == FROST, f"VT's central mode: {await r.s(CENTRAL_MODE)}")
        quiet = await r.ha.until(lambda: vt_quiet(r), VT_CALLS_S, 5)
        r.check(
            quiet is not None,
            f"VT stops calling for the living room at {living_target() - CALLING_K:g} °C under "
            f"{FROST} ({quiet and round(quiet)} s)",
        )
        if not await room_calls(r, FROST_ROOM):
            return
        living = (await r.st(f"climate.{LIVING}"))["attributes"]
        r.note(f"the living room's VT: {living.get('preset_mode')}, {living.get('temperature')} °C")
        took = await r.ha.until(lambda: holds(r), STEP_S, 2)
        r.check(took is not None, f"VT's frost call held off: {await shown(r)}")
        await no_heat(r, f"VT's frost call for a room at {FROST_ROOM:g} °C", t4)
        await central_mode(r, AUTO)
        # Step 5: the plugin restarted at 25 °C, VT calling.
        if not await room_calls(r):
            return
        entry = await r.ha.entry(PLUGIN)
        t5 = time.time()
        await r.ha.rest("POST", f"/api/config/config_entries/entry/{entry['entry_id']}/reload")
        await r.ha.wait(RELOAD_S)
        r.ent.update(await r.ha.entities())
        took = await r.ha.until(lambda: holds(r), STARTED_S, 5)
        r.check(
            took is not None,
            f"after the restart the cut-off holds heating off once the recognition period has "
            f"ended ({took and round(took + RELOAD_S)} s): {await shown(r)}",
        )
        r.note(f"commands since the restart: {r.cmds(t5)[:12]}")
        if took is not None:
            await no_heat(r, "after the restart", time.time())
        r.check(await r.s("control") == "on", "control resumed after the restart")
    finally:
        await back_to_base(r)


async def OC3(r: Run):
    """the outdoor cut-off's settings (W33 step 6): "Control mode" refuses a threshold of 10 °C
    with a band of 1.5 K — heating would return at 8.5 °C, below the 9 °C floor — on the band's
    field, and saves nothing: the cut-off still at 20 °C with 1 K"""
    try:
        entry_id = (await r.ha.entry(PLUGIN))["entry_id"]
        d = await save_options(
            r.ha.rest,
            entry_id,
            REFUSED,
            ("mode",),
            required=list(REFUSED),
            strict=False,
            note=r.note,
        )
        r.check(
            d.get("errors") == {BAND: FLOOR_ERROR},
            f"10 °C with 1.5 K refused on the band's field: {d.get('errors')}",
        )
        form = await options_shown(r.ha.rest, entry_id, "mode") or {}
        found = {key: form.get(key) for key in DEFAULTS}
        r.check(found == DEFAULTS, f"nothing saved: 'Control mode' shows {found}")
        s = await shown(r)
        r.check(
            near(s["threshold"], 20.0) and near(s["band"], 1.0),
            f"Control state's threshold and band: {s['threshold']}, {s['band']}",
        )
    finally:
        await back_to_base(r, forget=False)


async def OC4(r: Run):
    """the outdoor cut-off's release after the hour, without waiting it (W33 step 7): both
    outdoor signals lost, the plugin started on a control store whose last reading — 25 °C from
    the sensor — came two hours ago, past the curve's hour: once the recognition period has
    ended, heat where VT calls, the status no_live_reading on the day's mean or the cold-day
    value, the binary sensor off; the signals back at 25 °C: no heat again at once, holding, the
    journal's start"""
    try:
        await r.sim("set_outdoor", temperature=WARM)  # what the signals read once back
        if not await room_calls(r):
            return
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        for signal in OUTDOOR_SIGNALS:
            await r.sim("fail_signal", signal=signal)
        # The control store as a run that last read 25 °C from the sensor two hours ago left it
        # (the plugin's ``control._stored_outdoor``); the rest of it empty, as
        # ``forget_control_memory`` leaves it.
        last = time.time() - HOURS_BACK_S
        outdoor = {"average": WARM, "effective": WARM, "source": "sensor", "updated_at": last}
        answer = await r.ha.call(FAULTS, "restart_with_stores", control={"outdoor": outdoor})
        if isinstance(answer, dict) and answer.get("error"):
            raise NotRun(f"j4_faults could not restart the plugin: {answer['error']}")
        await r.ha.wait(RELOAD_S)
        r.ent.update(await r.ha.entities())
        await r.switch(True)
        took = await r.ha.until(lambda: _demand(r), STARTED_S, 5)
        s = await shown(r)
        r.check(
            took is not None
            and s["status"] == "no_live_reading"
            and s["source"] in ("average_24h", "cold_day")
            and s["sensor"] == "off",
            f"the stored reading past the hour: heat where VT calls once the recognition period "
            f"has ended ({took and round(took)} s), released — {s['status']} on "
            f"{s['source']}, the binary sensor {s['sensor']}; {s['reasons']}",
        )
        if took is None:
            return
        t2 = time.time()
        for signal in OUTDOOR_SIGNALS:
            await r.sim("fail_signal", signal=signal, failed=False)
        got = await r.ha.until(lambda: holds(r), STEP_S, 2)
        r.check(
            got is not None,
            f"the signals back at {WARM:g} °C: heating held off again at once "
            f"({got and round(got)} s): {await shown(r)}",
        )
        if got is not None:
            await no_heat(r, f"the signals back at {WARM:g} °C", t2)
        s = await shown(r)
        r.check(
            s["status"] == "holding" and s["source"] == "sensor" and s["sensor"] == "on",
            f"holding on the sensor again: {s['status']}, {s['source']}, the binary sensor "
            f"{s['sensor']}",
        )
        kinds = await r.journal(t2)
        r.check("cutoff_start" in kinds, f"the journal's start: {kinds}")
    finally:
        await back_to_base(r)


async def OC5(r: Run):
    """the weather entity standing in for the outdoor sensor (W33 step 8, W33-D16): holding at
    25 °C on the sensor, the sensor lost and the outdoor temperature 17 °C — the weather entity
    reads 17.5 °C —: still no heat within the hour after the sensor's last reading, the source
    weather and its 17.5 °C shown, the binary sensor on, no end in the journal; the sensor back at
    17 °C: heat at that step, the binary sensor off, the journal's end"""
    try:
        if await hold_at_warm(r) is None:
            return
        t1 = time.time()
        await r.sim("fail_signal", signal="outdoor")
        await r.sim("set_outdoor", temperature=STAND_IN)
        weather = STAND_IN + WEATHER_BIAS
        read = await r.ha.until(lambda: reads(r, weather, "weather"), STEP_S, 2)
        r.check(read is not None, f"the weather entity's {weather:g} °C read: {await shown(r)}")
        await no_heat(r, f"the weather entity standing in at {weather:g} °C", t1)
        s = await shown(r)
        r.check(
            s["status"] == "holding"
            and s["sensor"] == "on"
            and s["sensor_source"] == "weather"
            and near(s["sensor_outdoor"], weather),
            f"still holding, the weather entity's value shown: {s['status']}, the binary sensor "
            f"{s['sensor']} with {s['sensor_outdoor']} from {s['sensor_source']}",
        )
        kinds = await r.journal(t1)
        r.check("cutoff_end" not in kinds, f"no end in the journal: {kinds}")
        r.check(time.time() - t1 < 3600, "all within the hour after the sensor's last reading")
        t2 = time.time()
        await r.sim("fail_signal", signal="outdoor", failed=False)
        if await heats(r, f"the sensor back at {STAND_IN:g} °C"):
            s = await shown(r)
            r.check(
                s["status"] == "below"
                and s["source"] == "sensor"
                and near(s["outdoor"], STAND_IN)
                and s["sensor"] == "off",
                f"released on the sensor: {s['status']} at {s['outdoor']} from {s['source']}, "
                f"the binary sensor {s['sensor']}",
            )
        kinds = await r.journal(t2)
        r.check("cutoff_end" in kinds, f"the journal's end: {kinds}")
    finally:
        await back_to_base(r)


async def OC6(r: Run):
    """a sensor found stuck, across a restart without the weather entity (W40): the plugin started
    on a control store that keeps the outdoor sensor as stuck at the 25 °C it still reads, the
    weather entity lost and the last reading two hours old: the curve never on the sensor — the
    day's mean or the cold-day value —, the cut-off on no_live_reading and heat where VT calls, the
    alarm "outdoor sensor left out" on; the weather entity back: the curve on it, the sensor still
    out; the outdoor temperature 3 °C, so the sensor's reading moves: the curve on the sensor, the
    alarm off"""
    try:
        await r.sim("set_outdoor", temperature=WARM)
        if not await room_calls(r):
            return
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        stuck_at = float(await r.s(OUTDOOR_SENSOR))  # the value it still reads
        await r.sim("fail_signal", signal="weather")
        # The control store as a run left it that had found the sensor stuck and lost the weather
        # entity two hours ago (the plugin's ``control``, "outdoor_rejection" and "outdoor").
        # Its outdoor value is what the weather entity read then and reads again once back: the
        # curve takes the lower of the reading and the running average.
        last = time.time() - HOURS_BACK_S
        weather = WARM + WEATHER_BIAS
        control = {
            "outdoor": {
                "average": weather,
                "effective": weather,
                "source": "weather",
                "updated_at": last,
            },
            "outdoor_rejection": {
                "sensor": OUTDOOR_SENSOR,
                "weather": WEATHER_ENTITY,
                "stuck_value": stuck_at,
                "stuck_since": last - HOURS_BACK_S,
            },
        }
        answer = await r.ha.call(FAULTS, "restart_with_stores", control=control)
        if isinstance(answer, dict) and answer.get("error"):
            raise NotRun(f"j4_faults could not restart the plugin: {answer['error']}")
        await r.ha.wait(RELOAD_S)
        r.ent.update(await r.ha.entities())
        await r.switch(True)
        sources: set[object] = set()

        async def heating() -> bool:
            sources.add((await shown(r))["source"])
            return bool(await _demand(r))

        took = await r.ha.until(heating, STARTED_S, 5)
        for _ in range(round(WATCH_S / POLL_S)):  # past the first analysis too
            await r.ha.wait(POLL_S)
            sources.add((await shown(r))["source"])
        s = await shown(r)
        r.check(
            took is not None and s["status"] == "no_live_reading" and s["sensor"] == "off",
            f"the sensor still at {stuck_at:g} °C, left out: heat where VT calls once the "
            f"recognition period has ended ({took and round(took)} s), the cut-off {s['status']}, "
            f"its binary sensor {s['sensor']}; {s['reasons']}",
        )
        r.check(
            "sensor" not in sources and s["source"] in ("average_24h", "cold_day"),
            f"the curve never on the sensor: {sorted(str(found) for found in sources)}",
        )
        alarm = await r.s(LEFT_OUT_ALARM)
        r.check(alarm == "on", f'the alarm "outdoor sensor left out": {alarm}')
        await r.sim("fail_signal", signal="weather", failed=False)
        read = await r.ha.until(lambda: reads(r, weather, "weather"), STEP_S, 2)
        r.check(
            read is not None,
            f"the weather entity back at {weather:g} °C: the curve on it, the sensor still left "
            f"out: {await shown(r)}",
        )
        await r.sim("set_outdoor", temperature=BASE_OUTDOOR)
        read = await r.ha.until(lambda: reads(r, BASE_OUTDOOR, "sensor"), STEP_S, 2)
        r.check(
            read is not None,
            f"the sensor's reading moved to {BASE_OUTDOOR:g} °C: the curve on it again: "
            f"{await shown(r)}",
        )
        alarm = await r.s(LEFT_OUT_ALARM)
        r.check(alarm == "off", f'the alarm "outdoor sensor left out": {alarm}')
    finally:
        await back_to_base(r)


def _register() -> None:
    new = {f.__name__: f for f in (OC1, OC2, OC3, OC4, OC5, OC6)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
