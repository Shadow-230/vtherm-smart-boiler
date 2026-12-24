"""W32 (R6.3): the circuit the boiler mixes itself — what is written to it, when it is switched, and
when it alone is given back.

Whether the boiler heats is decided elsewhere; the rooms only choose whether this circuit is
enabled beside it (``core.controller.SecondNeed``). Its water is written first, then its switch.
Over ESPHome (``SecondDevice.ESPHOME``) the switch is the boiler's own enable of the second
circuit, sent right after the water. On EMS-ESP it is the mixing module's pump, switched on only
once the module reports the plugin's water: an MM10's pump command carries the water reported last.
Switched off for want of a call, the water goes on being repeated. The repeats, a 0 read back for a
moment (R6.4) and another controller are the first circuit's guards (``core.guards.plan_write``);
there is no probe: neither read-back shows what the boiler can do.

A water not read back ``CONFIRM_TIMEOUT_S`` after it was written is written once more, and after
the same time again the circuit is given back. A module that shows 0 while its pump is off, whose
pump command carries no water, has its pump tried once before that. Over ESPHome a circuit that is
switched on and not active in that time is given back too. A hot-water draw, and an entity out of
reach, judge nothing.

Given back (``SecondFault``), this circuit alone: the first one goes on. Over ESPHome the lowest
water goes out, the switch on, then the value the first circuit is released with. On EMS-ESP
nothing takes the circuit over: the lowest water goes out until the module reports it, its pump
stays on, and until then the boiler's water stays at or below the circuit's highest
(``SecondStep.cap``), as the module may still hold a warmer one. The fault stays until control is
switched on again or the settings are saved. Pure logic; water in °C, times in seconds."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from .guards import (
    CONFIRM_TIMEOUT_S,
    MIN_WRITE_INTERVAL_S,
    TOLERANCE_K,
    ZERO_K,
    GuardConfig,
    GuardContext,
    GuardState,
    ReadKind,
    after_hand_back,
    plan_write,
    write_failed,
)
from .installation import SecondDevice
from .limits import Grid
from .water import module_water

ON, OFF = 1.0, 0.0


class SecondPhase(StrEnum):
    """What the circuit does now, as Control state shows it."""

    NOT_HELD = "not_held"  # control does not hold it: switched off, blocked or handed back
    WAITING = "waiting"  # to heat: its water not read back yet, or its switch not on
    HEATING = "heating"
    IDLE = "idle"  # the boiler does not heat, or nobody calls for this circuit: switched off
    OUT_OF_REACH = "out_of_reach"  # its entity is not available: nothing is written or judged
    GIVING_BACK = "giving_back"
    GIVEN_BACK = "given_back"


class SecondFault(StrEnum):
    """Why the circuit alone was given back."""

    NOT_SHOWN = "not_shown"  # its water never read back as the plugin's
    ANOTHER_CONTROLLER = "another_controller"  # something else writes its water or its switch
    SWITCH_NOT_TAKEN = "switch_not_taken"
    NOT_ACTIVE = "not_active"  # ESPHome: switched on, and the boiler does not run it
    NOT_PRESENT = "not_present"  # ESPHome: the boiler says it has no second circuit
    NO_VALUE = "no_value"  # the entity takes no water at or below the circuit's highest
    INTERNAL_ERROR = "internal_error"  # the plugin's own step for this circuit failed


@dataclass(frozen=True, slots=True)
class SecondConfig:
    """``lowest``: the water it is given back with; ``maximum``: its highest water; ``release``:
    what the first circuit is released with, where that is a value (ESPHome). ``setpoint_guard``:
    the first circuit's, without its probe."""

    device: SecondDevice
    lowest: float
    setpoint_guard: GuardConfig
    switch_guard: GuardConfig
    maximum: float | None = None
    pump_with_setpoint: bool = True
    release: float | None = None


@dataclass(frozen=True, slots=True)
class SecondInputs:
    """One step's facts; ``None``: not known. ``claims``: whether a room calls for this circuit, or
    called within the hold — ``None`` where nobody claims any water: the circuits enabled last stay.
    ``target``: its water now, before its highest. ``boiler_max``: the most the boiler gives any
    circuit. ``available``: its setpoint's entity can be written. ``grid``: the values that entity
    takes. ``reported_at``: when the read-back last changed."""

    now: float
    boiler_wanted: bool
    claims: bool | None
    target: float | None
    read_back: float | None = None
    switch_on: bool | None = None
    present: bool | None = None
    active: bool | None = None
    dhw: bool | None = None
    boiler_max: float | None = None
    available: bool = True
    grid: Grid | None = None
    reported_at: float | None = None


@dataclass(frozen=True, slots=True)
class SecondState:
    """What is remembered from step to step; a new one starts with every session of control."""

    setpoint: GuardState = field(default_factory=GuardState)
    switch: GuardState = field(default_factory=GuardState)
    enabled: bool = True  # among the circuits enabled last; after a start both are
    heats: bool = False  # it is to heat now: enabled, and the boiler wanted
    target: float | None = None  # the water decided last
    last_command: float | None = None  # the last run's water: never the value from before control
    outage_at: float | None = None  # its entity last out of reach
    away: bool = False  # ... and at the last step
    judge_from: float | None = None  # nothing before it is judged: a draw, an outage
    unshown_since: float | None = None  # its water written and not read back, counted since
    resent: bool = False  # ... and written once more for it
    pump_tried: bool = False
    on_since: float | None = None  # its switch on, the boiler not seen running it yet
    seen_active: bool = False
    absent_since: float | None = None  # the boiler says it has no second circuit
    fault: SecondFault | None = None
    given: int = 0  # the give-back's writes that went out
    given_at: float | None = None
    lowest_shown: bool = False  # EMS-ESP: the module reports the lowest water
    pump_left_on: bool = False


@dataclass(frozen=True, slots=True)
class SecondStep:
    """What to do now: the water to write, then the switch — ``None``: leave it —, what is told,
    and the highest the boiler's water may be, whoever calls (``cap``; ``None``: no such limit)."""

    setpoint: float | None = None
    switch: bool | None = None
    phase: SecondPhase = SecondPhase.NOT_HELD
    fault: SecondFault | None = None
    cap: float | None = None


def _cap(config: SecondConfig, boiler_max: float | None = None) -> float | None:
    known = [v for v in (config.maximum, boiler_max) if v is not None and math.isfinite(v)]
    return min(known, default=None)


def value_taken(
    water: float, config: SecondConfig, grid: Grid | None, boiler_max: float | None = None
) -> float | None:
    """The water as its entity takes it: never above the circuit's highest nor the boiler's; in
    whole degrees on EMS-ESP; on the entity's steps and inside its range. ``None``: it takes no
    such value."""
    cap = _cap(config, boiler_max)
    value = water if cap is None else min(water, cap)
    if config.device is SecondDevice.EMS_ESP:
        whole = module_water(value)
        value = whole if cap is None or whole <= cap else math.floor(cap)
    return value if grid is None else grid.put(value, None, cap)


def _level(on: bool | None) -> float | None:
    return None if on is None else ON if on else OFF


def _near(a: float | None, b: float | None) -> bool:
    return a is not None and b is not None and abs(a - b) <= TOLERANCE_K


def follow_second(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    """One step while control holds the boiler: the state after it, and what to write. A write
    that does not go through is told back (``second_write_failed``)."""
    now = inputs.now
    state = _follow_need(_clock(state, now), inputs)
    if state.fault is not None:
        return _give_back(state, inputs, config)
    if not inputs.available:
        # What was sent and what it shows are not known: judged afresh once it is back.
        gone = replace(state, outage_at=now, away=True, judge_from=now, unshown_since=None)
        return gone, SecondStep(phase=SecondPhase.OUT_OF_REACH)
    if inputs.dhw is True:
        state = replace(state, judge_from=now, unshown_since=None)
    if state.target is None:
        return state, SecondStep(phase=SecondPhase.WAITING)  # no water known: nothing to write
    value = value_taken(state.target, config, inputs.grid, inputs.boiler_max)
    if value is None:
        return _fails(state, SecondFault.NO_VALUE, inputs, config)

    silent = _silent_module(inputs, config)
    read_back = None if silent else inputs.read_back
    context = GuardContext(
        outage_at=state.outage_at,
        dhw=inputs.dhw,
        returned=state.away,
        last_command=state.last_command,
        reported_at=inputs.reported_at,
        exact=_near(value, _cap(config, inputs.boiler_max)),
    )
    water = plan_write(state.setpoint, value, read_back, now, config.setpoint_guard, context)
    state = replace(state, setpoint=water.state)
    state, fault = _judge_water(state, inputs, read_back, silent, water.action is not None)
    sent = None if water.action is None else water.action.value

    wanted = _switch_wanted(state, read_back, config)
    at_switch = replace(context, last_command=None, exact=False, reported_at=None)
    # A module's pump may run on for a while after "off": its "off" is sent, never judged.
    runs_on = wanted is False and config.device is SecondDevice.EMS_ESP
    reported = None if runs_on else _level(inputs.switch_on)
    switch = plan_write(state.switch, _level(wanted), reported, now, config.switch_guard, at_switch)
    state = replace(state, switch=switch.state, away=False)
    state, fault = _judge_run(state, inputs, config, fault)
    if fault is not None:
        return _fails(state, fault, inputs, config)
    turned = None if switch.action is None else switch.action.value == ON
    return state, SecondStep(sent, turned, _phase(state))


def _clock(state: SecondState, now: float) -> SecondState:
    """A wait begun later than now — the clock set back — begins again now."""
    names = (
        "outage_at", "judge_from", "unshown_since", "on_since", "absent_since", "given_at",
    )  # fmt: skip
    late: dict[str, Any] = {
        name: now for name in names if (at := getattr(state, name)) is not None and at > now
    }
    return replace(state, **late) if late else state


def _follow_need(state: SecondState, inputs: SecondInputs) -> SecondState:
    """Whether the circuit is to heat, and with what water: enabled by whoever claims it while the
    boiler is wanted; nobody claiming anything, as it was last; the boiler not wanted, off."""
    enabled = state.enabled
    if inputs.boiler_wanted and inputs.claims is not None:
        enabled = inputs.claims
    target = inputs.target
    if target is None or not math.isfinite(target):
        target = state.target
    return replace(state, enabled=enabled, heats=inputs.boiler_wanted and enabled, target=target)


def _silent_module(inputs: SecondInputs, config: SecondConfig) -> bool:
    """A module that shows no water while its pump is off, where the pump command carries none
    (IPM, MMPLUS): its 0 says nothing of what it was given."""
    return (
        config.device is SecondDevice.EMS_ESP
        and not config.pump_with_setpoint
        and inputs.switch_on is not True
        and inputs.read_back is not None
        and abs(inputs.read_back) <= ZERO_K
    )


def _judge_water(
    state: SecondState,
    inputs: SecondInputs,
    read_back: float | None,
    silent: bool,
    sends: bool,
) -> tuple[SecondState, SecondFault | None]:
    """Whether the water written is read back: once more after ``CONFIRM_TIMEOUT_S``, then the
    pump tried where its module is ``silent``, then the fault. A read-back that is gone after it
    once showed the plugin's is an outage's trace, never judged; one that never showed anything
    is."""
    guard = state.setpoint
    if guard.blocked is not None or guard.ignored:
        # The first circuit's rules found it: another controller, or never taken.
        never = guard.ignored or not guard.ever_confirmed
        return state, SecondFault.NOT_SHOWN if never else SecondFault.ANOTHER_CONTROLLER
    if read_back is not None and guard.written is not None and guard.last_kind is ReadKind.OURS:
        return replace(state, unshown_since=None, resent=False, pump_tried=False), None
    if silent:
        judged = state.heats  # switched off, it shows 0 as it should
    elif read_back is None:
        judged = not guard.ever_confirmed
    else:
        judged = guard.last_kind is not ReadKind.ZERO  # a 0 of a moment (R6.4)
    if not judged or guard.written is None or inputs.dhw is True:
        return replace(state, unshown_since=None), None
    now = inputs.now
    since = state.unshown_since
    if since is None:
        since = now if guard.unconfirmed_since is None else guard.unconfirmed_since
        since = max(since, state.judge_from or since)
        state = replace(state, unshown_since=since)
    if now - since < CONFIRM_TIMEOUT_S:
        return state, None
    if not state.resent and not state.pump_tried:
        again = guard if sends else write_failed(guard)  # written at the next step
        return replace(state, setpoint=again, resent=True, unshown_since=now), None
    if silent and not state.pump_tried:
        return replace(state, pump_tried=True, unshown_since=now), None
    return state, SecondFault.NOT_SHOWN


def _switch_wanted(
    state: SecondState, read_back: float | None, config: SecondConfig
) -> bool | None:
    """The switch now: off unless the circuit is to heat; on once its water went out — on EMS-ESP
    once the module reports it, or for the one try. ``None``: on EMS-ESP while it waits for that,
    left as it is."""
    if not state.heats:
        return False
    if state.setpoint.written is None:
        return None
    if config.device is SecondDevice.ESPHOME or state.pump_tried or state.switch.written == ON:
        return True
    return True if _near(read_back, state.setpoint.written) else None


def _judge_run(
    state: SecondState,
    inputs: SecondInputs,
    config: SecondConfig,
    fault: SecondFault | None,
) -> tuple[SecondState, SecondFault | None]:
    """Whether the switch is taken, and over ESPHome whether the boiler has the circuit and runs it:
    seen once after each switching on."""
    now, switch = inputs.now, state.switch
    if fault is None and (switch.blocked is not None or switch.ignored):
        never = switch.ignored or not switch.ever_confirmed
        fault = SecondFault.SWITCH_NOT_TAKEN if never else SecondFault.ANOTHER_CONTROLLER
    if config.device is not SecondDevice.ESPHOME:
        return state, fault
    absent = None
    if inputs.present is False:
        absent = now if state.absent_since is None else state.absent_since
    on = switch.written == ON
    seen = on and (state.seen_active or inputs.active is True)
    since = None
    if on and not seen:
        since = now if state.on_since is None else state.on_since
        since = since if state.judge_from is None else max(since, state.judge_from)
    state = replace(state, absent_since=absent, seen_active=seen, on_since=since)
    if fault is None and absent is not None and now - absent >= CONFIRM_TIMEOUT_S:
        fault = SecondFault.NOT_PRESENT
    if fault is None and since is not None and now - since >= CONFIRM_TIMEOUT_S:
        fault = SecondFault.NOT_ACTIVE
    return state, fault


def _phase(state: SecondState) -> SecondPhase:
    if not state.heats:
        return SecondPhase.IDLE
    shown = state.unshown_since is None and state.setpoint.confirmed_at is not None
    return SecondPhase.HEATING if shown and state.switch.written == ON else SecondPhase.WAITING


# --- given back -------------------------------------------------------------------------------


def _fails(
    state: SecondState, fault: SecondFault, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    """The circuit alone is given back from now on; what this step had planned is not written."""
    return _give_back(
        replace(state, fault=fault, given=0, given_at=None, lowest_shown=False), inputs, config
    )


def _too_warm(reported: float | None, config: SecondConfig) -> bool:
    """The module reports more than the circuit's highest water."""
    highest = config.maximum
    return reported is not None and highest is not None and reported > highest + TOLERANCE_K


def lowest_taken(config: SecondConfig, grid: Grid | None) -> float | None:
    """The water the circuit is given back with, as its entity takes it."""
    return value_taken(config.lowest, config, grid)


def _give_back(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    now = inputs.now
    if config.device is SecondDevice.EMS_ESP:
        return _give_module_back(state, inputs, config)
    writes = hand_back_writes(config, inputs)
    done = state.given >= len(writes)
    early = state.given_at is not None and now - state.given_at < MIN_WRITE_INTERVAL_S
    phase = SecondPhase.GIVEN_BACK if done else SecondPhase.GIVING_BACK
    if done or early or not inputs.available:
        return state, SecondStep(phase=phase, fault=state.fault)
    step = writes[state.given]
    state = replace(state, given=state.given + 1, given_at=now)
    return state, replace(step, phase=phase, fault=state.fault)


def _give_module_back(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    """EMS-ESP: the lowest water, sent again until the module reports it — and again where it
    later reports more than the circuit's highest; the boiler's water capped meanwhile. The pump
    stays on; one that was off is switched on only once the lowest water is reported."""
    now, read_back = inputs.now, inputs.read_back
    lowest = lowest_taken(config, inputs.grid)
    if _near(read_back, lowest):
        state = replace(state, lowest_shown=True)
    elif _too_warm(read_back, config):
        state = replace(state, lowest_shown=False)
    due = state.given_at is None or now - state.given_at >= CONFIRM_TIMEOUT_S
    sends = lowest is not None and not state.lowest_shown and due and inputs.available
    pump = (
        state.lowest_shown
        and inputs.available
        and inputs.switch_on is False
        and not state.pump_left_on
    )
    if sends:
        state = replace(state, given=state.given + 1, given_at=now)
    if pump:
        state = replace(state, pump_left_on=True)
    return state, SecondStep(
        lowest if sends else None,
        True if pump else None,
        SecondPhase.GIVEN_BACK if state.lowest_shown else SecondPhase.GIVING_BACK,
        state.fault,
        None if state.lowest_shown else config.maximum,
    )


def hand_back_writes(config: SecondConfig, inputs: SecondInputs) -> tuple[SecondStep, ...]:
    """What hands the circuit back, one after another: the lowest water, then its switch on, and
    over ESPHome the value the first circuit is released with, never above this one's highest. On
    EMS-ESP the pump is switched on only where the module reports a water the circuit may have:
    its command may carry it."""
    lowest = lowest_taken(config, inputs.grid)
    if config.device is SecondDevice.EMS_ESP:
        reported = inputs.read_back
        safe = reported is not None and reported > ZERO_K and not _too_warm(reported, config)
        on = True if safe and inputs.switch_on is not True else None
        return (SecondStep(lowest, on),)
    release = None if config.release is None else value_taken(config.release, config, inputs.grid)
    first = SecondStep(lowest, None if lowest is None else True)
    return (first,) if release is None else (first, SecondStep(release))


def second_write_failed(
    state: SecondState, *, setpoint: bool = False, switch: bool = False
) -> SecondState:
    """A step's write did not go through: it is made again at the next one."""
    if state.fault is not None:
        if setpoint or (switch and state.given and not state.pump_left_on):
            return replace(state, given=max(0, state.given - 1), given_at=None)
        return replace(state, pump_left_on=False) if switch else state
    if setpoint:
        state = replace(state, setpoint=write_failed(state.setpoint))
    if switch:
        state = replace(state, switch=write_failed(state.switch))
    return state


def released_second(state: SecondState) -> SecondState:
    """Handed back with the whole boiler inside a session of control: the guards keep their memory,
    as the first circuit's do, and a fault stays."""
    return SecondState(
        setpoint=after_hand_back(state.setpoint),
        switch=after_hand_back(state.switch),
        last_command=state.target,
        fault=state.fault,
    )


def restored_second(*, target: float | None, heats: bool, fault: SecondFault | None) -> SecondState:
    """What the last run held, as a new run goes on from it: its water is sent again as it was, and
    a circuit given back stays so. Whether the module holds the lowest water is seen anew."""
    return SecondState(target=target, last_command=target, enabled=True, heats=heats, fault=fault)
