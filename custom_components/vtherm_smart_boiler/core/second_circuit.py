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
pump command carries no water, has its pump tried once before that; once it has shown the plugin's
water its pump goes on at each later start with the water. A module's 0 that began with its pump
off is never the guards' to judge, and nobody's while the circuit is not to heat. Over ESPHome a
circuit that is switched on and not active in that time is given back too. A hot-water draw, and
an entity out of reach, judge nothing; the circuit's "off" still goes out while its setpoint alone
is out of reach.

Over ESPHome the circuit is taken only once the boiler says that it has it (OpenTherm ID 3). Until
then it is out of reach: nothing but its "off" is written, and it is taken by itself at the first
"yes" — also where the interface connects late. A "no" that lasts ``CONFIRM_TIMEOUT_S`` ends it
(``SecondFault.NOT_PRESENT``): given back alone where it was held; where it was not, not taken
unless the boiler says "yes" after all. Neither ever stops the first circuit.

Given back (``SecondFault``), this circuit alone: the first one goes on. Over ESPHome the lowest
water goes out, the switch on, then the value the first circuit is released with. On EMS-ESP
nothing takes the circuit over: the lowest water goes out, at most ``GIVE_BACK_WRITES`` times,
``CONFIRM_TIMEOUT_S`` apart, until the module reports it, and its pump stays on (``_module_back``);
until then the boiler's water stays at or below the circuit's highest (``SecondStep.cap``), as the
module may still hold a warmer one. The fault stays until control is switched on again or the
settings are saved. A module handed back with the whole boiler follows the same rule
(``hand_back_module``): it is done only once its pump is on with a water the circuit may have.
Either way the pump counts as on only by its own report: a pump not reported on
``CONFIRM_TIMEOUT_S`` after its command is told once more, never oftener (``PUMP_WRITES``).
Pure logic; water in °C, times in seconds."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType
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
# A module is written the lowest water at most this often as it is given or handed back,
# ``CONFIRM_TIMEOUT_S`` apart: one that never takes it is told to the user, not written for ever.
GIVE_BACK_WRITES = 3
# Its pump is switched on for it at most this often, ``CONFIRM_TIMEOUT_S`` apart.
PUMP_WRITES = 2


class BackOutcome(StrEnum):
    """How a module's hand-back with the whole boiler stands once a step's writes went out."""

    DONE = "done"
    OWED = "owed"  # its pump waits for a water the circuit may have, or for its report: tried again
    # The lowest water, or the pump's "on", written as often as allowed, and still not so.
    FAILED = "failed"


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
    """Why the circuit alone was given back — or, only told, why it cannot be set now
    (``OUT_OF_REACH``: never a state of these rules, which take it once it is there)."""

    NOT_SHOWN = "not_shown"  # its water never read back as the plugin's
    ANOTHER_CONTROLLER = "another_controller"  # something else writes its water or its switch
    SWITCH_NOT_TAKEN = "switch_not_taken"
    NOT_ACTIVE = "not_active"  # ESPHome: switched on, and the boiler does not run it
    NOT_PRESENT = "not_present"  # ESPHome: the boiler says it has no second circuit
    NO_VALUE = "no_value"  # the entity takes no water at or below the circuit's highest
    INTERNAL_ERROR = "internal_error"  # the plugin's own step for this circuit failed
    OUT_OF_REACH = "out_of_reach"  # not given back: its entities, or the boiler's word, missing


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
    circuit. ``available``: its setpoint's entity can be written; ``switch_available``: its
    switch's. ``grid``: the values the setpoint's entity takes. ``reported_at``: when the read-back
    last changed. ``present``: over ESPHome, whether the boiler says it has the circuit; ``held``:
    its entities may hold a value of the plugin's."""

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
    switch_available: bool = True
    grid: Grid | None = None
    reported_at: float | None = None
    held: bool = True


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
    # EMS-ESP, a pump command without the water: the module showed the plugin's water in this
    # session, so its pump goes on with the water from now on.
    pump_leads: bool = False
    zero_silent: bool = False  # EMS-ESP: the 0 shown now began with the pump off, or while idle
    on_since: float | None = None  # its switch on, the boiler not seen running it yet
    seen_active: bool = False
    said_present: bool = False  # ESPHome: the boiler said in this session that it has the circuit
    absent_since: float | None = None  # ... and since when it says that it has none
    fault: SecondFault | None = None
    # EMS-ESP: never shown while the module reported 0, its pump command said (or not known) to
    # carry the water: perhaps a module that shows none while its pump is off.
    fault_at_zero: bool = False
    # Given back alone, or handed back with the whole boiler: the lowest water's writes that went
    # out (over ESPHome, the steps), and the last one.
    given: int = 0
    given_at: float | None = None
    lowest_shown: bool = False  # EMS-ESP: the module reports the lowest water
    pump_left_on: bool = False  # EMS-ESP: its pump switched on for it: told so, not yet seen
    pump_sends: int = 0  # ... how often, and when last
    pump_at: float | None = None
    lowest_again: bool = False  # ... while another water was reported: the lowest once more
    pump_off: bool = False  # the plugin's last command to its pump, before this session: "off"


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


def _readable(inputs: SecondInputs) -> SecondInputs:
    """A read-back that is no finite number says nothing: it is unknown, everywhere here."""
    read_back = inputs.read_back
    if read_back is None or math.isfinite(read_back):
        return inputs
    return replace(inputs, read_back=None)


def follow_second(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    """One step while control holds the boiler: the state after it, and what to write. A write
    that does not go through is told back (``second_write_failed``)."""
    now, inputs = inputs.now, _readable(inputs)
    state = _follow_need(_clock(state, now), inputs)
    if (
        state.fault is SecondFault.NOT_PRESENT
        and inputs.present is True
        and _never_taken(state, inputs)
    ):
        state = replace(state, fault=None)  # it said so too early: the circuit is there
    if state.fault is not None:
        return _give_back(state, inputs, config)
    esphome = config.device is SecondDevice.ESPHOME
    if esphome:
        state = _follow_presence(state, inputs)
        if state.absent_since is not None and now - state.absent_since >= CONFIRM_TIMEOUT_S:
            return _fails(state, SecondFault.NOT_PRESENT, inputs, config)
    state = _taken_again(state)
    if not inputs.available or (esphome and not state.said_present):
        return _out_of_reach(state, inputs, config)
    if inputs.dhw is True:
        state = replace(state, judge_from=now, unshown_since=None)
    if state.target is None:
        return state, SecondStep(phase=SecondPhase.WAITING)  # no water known: nothing to write
    value = value_taken(state.target, config, inputs.grid, inputs.boiler_max)
    if value is None:
        return _fails(state, SecondFault.NO_VALUE, inputs, config)

    state = _follow_silence(state, inputs, config)
    silent = state.zero_silent and _shows_zero(inputs)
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
    sends = water.action is not None
    state, fault = _judge_water(state, inputs, config, read_back, silent=silent, sends=sends)
    sent = None if water.action is None else water.action.value

    wanted = _switch_wanted(state, read_back, config)
    at_switch = replace(context, last_command=None, exact=False, reported_at=None)
    state, turned = _plan_switch(state, wanted, inputs, config, at_switch)
    state = replace(state, away=False)
    state, fault = _judge_run(state, inputs, config, fault)
    if fault is not None:
        return _fails(state, fault, inputs, config)
    return state, SecondStep(sent, turned, _phase(state))


def _plan_switch(
    state: SecondState,
    wanted: bool | None,
    inputs: SecondInputs,
    config: SecondConfig,
    context: GuardContext,
) -> tuple[SecondState, bool | None]:
    """What the switch is told now, by its guard; ``None``: nothing."""
    # A module's pump may run on for a while after "off": its "off" is sent, never judged.
    runs_on = wanted is False and config.device is SecondDevice.EMS_ESP
    reported = None if runs_on else _level(inputs.switch_on)
    guard = config.switch_guard
    result = plan_write(state.switch, _level(wanted), reported, inputs.now, guard, context)
    turned = None if result.action is None else result.action.value == ON
    return replace(state, switch=result.state), turned


def _out_of_reach(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    """Its setpoint's entity cannot be written, or the boiler has not said that it has the circuit:
    what was sent and what it shows are not known, and are judged afresh once it is back. A circuit
    that is not to heat is still switched off, where its switch can be — but not one the boiler
    says it does not have, and that is not held; nothing is ever switched on, as the water did not
    go out."""
    now = inputs.now
    state = replace(state, outage_at=now, away=True, judge_from=now, unshown_since=None)
    turned = None
    nothing_there = inputs.present is False and not inputs.held
    if not state.heats and inputs.switch_available and not nothing_there:
        context = GuardContext(outage_at=now, dhw=inputs.dhw)
        state, turned = _plan_switch(state, False, inputs, config, context)
    return state, SecondStep(None, turned, SecondPhase.OUT_OF_REACH)


def _clock(state: SecondState, now: float) -> SecondState:
    """A wait begun later than now — the clock set back — begins again now."""
    names = (
        "outage_at", "judge_from", "unshown_since", "on_since",
        "absent_since", "given_at", "pump_at",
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


def _follow_presence(state: SecondState, inputs: SecondInputs) -> SecondState:
    """ESPHome: what the boiler says of the circuit. A word that is missing changes nothing of what
    was said before, and is no "no"."""
    absent = None
    if inputs.present is False:
        absent = inputs.now if state.absent_since is None else state.absent_since
    said = state.said_present or inputs.present is True
    return replace(state, absent_since=absent, said_present=said)


def _shows_zero(inputs: SecondInputs) -> bool:
    return inputs.read_back is not None and abs(inputs.read_back) <= ZERO_K


def _follow_silence(state: SecondState, inputs: SecondInputs, config: SecondConfig) -> SecondState:
    """EMS-ESP: whether the module's 0 says nothing of what it was given: it shows none while its
    pump is off, or it shows it while the circuit is not to heat — and so until it shows another
    value, as a module reports about once a minute after its pump goes on. While the circuit is
    not to heat such a 0 is judged by nobody; its time to show the water begins with the heat."""
    if inputs.read_back is None or config.device is not SecondDevice.EMS_ESP:
        return state
    zero = _shows_zero(inputs)
    silent = zero and (state.zero_silent or inputs.switch_on is not True or not state.heats)
    judge_from = inputs.now if silent and not state.heats else state.judge_from
    return replace(state, zero_silent=silent, judge_from=judge_from)


def _judge_water(
    state: SecondState,
    inputs: SecondInputs,
    config: SecondConfig,
    read_back: float | None,
    *,
    silent: bool,
    sends: bool,
) -> tuple[SecondState, SecondFault | None]:
    """Whether the water written is read back: once more after ``CONFIRM_TIMEOUT_S``, then the
    pump tried where its module is ``silent`` and its command carries no water, then the fault. A
    read-back that is gone after it once showed the plugin's is an outage's trace, never judged;
    one that never showed anything is."""
    guard = state.setpoint
    if guard.blocked is not None or guard.ignored:
        # The first circuit's rules found it: another controller, or never taken.
        never = guard.ignored or not guard.ever_confirmed
        return state, SecondFault.NOT_SHOWN if never else SecondFault.ANOTHER_CONTROLLER
    if read_back is not None and guard.written is not None and guard.last_kind is ReadKind.OURS:
        module = config.device is SecondDevice.EMS_ESP
        leads = module and not config.pump_with_setpoint
        shown = replace(state, unshown_since=None, resent=False, pump_tried=False)
        return replace(shown, pump_leads=state.pump_leads or leads), None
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
    if silent and not config.pump_with_setpoint and not state.pump_tried:
        return replace(state, pump_tried=True, unshown_since=now), None
    return state, SecondFault.NOT_SHOWN


def _switch_wanted(
    state: SecondState, read_back: float | None, config: SecondConfig
) -> bool | None:
    """The switch now: off unless the circuit is to heat; on once its water went out — on EMS-ESP
    once the module reports it, for the one try, or where the pump leads (``pump_leads``).
    ``None``: on EMS-ESP while it waits for that, left as it is."""
    if not state.heats:
        return False
    if state.setpoint.written is None:
        return None
    if config.device is SecondDevice.ESPHOME or state.switch.written == ON:
        return True
    if state.pump_tried or state.pump_leads:
        return True
    return True if _near(read_back, state.setpoint.written) else None


def _judge_run(
    state: SecondState,
    inputs: SecondInputs,
    config: SecondConfig,
    fault: SecondFault | None,
) -> tuple[SecondState, SecondFault | None]:
    """Whether the switch is taken, and over ESPHome whether the boiler runs the circuit: seen once
    after each switching on."""
    now, switch = inputs.now, state.switch
    if fault is None and (switch.blocked is not None or switch.ignored):
        never = switch.ignored or not switch.ever_confirmed
        fault = SecondFault.SWITCH_NOT_TAKEN if never else SecondFault.ANOTHER_CONTROLLER
    if config.device is not SecondDevice.ESPHOME:
        return state, fault
    on = switch.written == ON
    seen = on and (state.seen_active or inputs.active is True)
    since = None
    if on and not seen:
        since = now if state.on_since is None else state.on_since
        since = since if state.judge_from is None else max(since, state.judge_from)
    state = replace(state, seen_active=seen, on_since=since)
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
    at_zero = (
        fault is SecondFault.NOT_SHOWN
        and config.device is SecondDevice.EMS_ESP
        and config.pump_with_setpoint
        and _shows_zero(inputs)
    )
    state = replace(state, fault=fault, fault_at_zero=at_zero, **_NOT_GIVEN)
    return _give_back(state, inputs, config)


# Nothing of a give-back or a hand-back done yet (``SecondState``).
_NOT_GIVEN: Mapping[str, Any] = MappingProxyType(
    {
        "given": 0,
        "given_at": None,
        "lowest_shown": False,
        "pump_left_on": False,
        "pump_sends": 0,
        "pump_at": None,
        "lowest_again": False,
    }
)


def _told_off(state: SecondState) -> bool:
    """The plugin's last command to the module's pump was "off": it may run on for a while, and
    show as on, all the same."""
    if state.pump_left_on:
        return False
    written = state.switch.written
    return state.pump_off if written is None else written == OFF


def unfinished(state: SecondState) -> SecondState:
    """What outlives a session of control of a hand-back not done yet: how far it is, and since
    when it is judged."""
    kept = {name: getattr(state, name) for name in _NOT_GIVEN}
    return SecondState(pump_off=_told_off(state), judge_from=state.judge_from, **kept)


def _taken_again(state: SecondState) -> SecondState:
    """Control sets the circuit again before its hand-back was done: that one counts no longer,
    and what it wrote is followed as after a whole one."""
    if not (state.given or state.pump_left_on):
        return state
    return replace(
        state,
        setpoint=after_hand_back(state.setpoint),
        switch=after_hand_back(state.switch),
        last_command=state.target,
        pump_off=_told_off(state),
        **_NOT_GIVEN,
    )


def _too_warm(reported: float | None, config: SecondConfig) -> bool:
    """The module reports more than the circuit's highest water."""
    highest = config.maximum
    return reported is not None and highest is not None and reported > highest + TOLERANCE_K


def lowest_taken(config: SecondConfig, grid: Grid | None) -> float | None:
    """The water the circuit is given back with, as its entity takes it."""
    return value_taken(config.lowest, config, grid)


def _never_taken(state: SecondState, inputs: SecondInputs) -> bool:
    """Nothing of the plugin's is on the circuit, nor was anything given back since the fault."""
    return not inputs.held and not state.given


def _give_back(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep]:
    now = inputs.now
    if config.device is SecondDevice.EMS_ESP:
        return _give_module_back(state, inputs, config)
    if state.fault is SecondFault.NOT_PRESENT and _never_taken(state, inputs):
        # The boiler has no such circuit, and nothing of the plugin's is on it: never taken.
        return state, SecondStep(phase=SecondPhase.NOT_HELD, fault=state.fault)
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
    """EMS-ESP, this circuit alone (``_module_back``): given back once the module reports the
    lowest water with its pump on; the boiler's water capped until it reports it, and again where
    it later reports more than the circuit's highest."""
    state, step, pump_on = _module_back(state, inputs, config)
    # During a draw nothing new is judged: what was given back before it stays so.
    back = state.lowest_shown and (pump_on or (inputs.dhw is True and not inputs.held))
    return state, replace(
        step,
        phase=SecondPhase.GIVEN_BACK if back else SecondPhase.GIVING_BACK,
        fault=state.fault,
        cap=None if state.lowest_shown else config.maximum,
    )


def _module_back(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep, bool]:
    """EMS-ESP: the next writes that leave the module at the lowest water with its pump on, and
    whether, once they went out, its pump reports on with a water the circuit may have. The lowest
    water goes out ``GIVE_BACK_WRITES`` times at most, ``CONFIRM_TIMEOUT_S`` apart, until the
    module reports it — a report from before the first write shows nothing.

    The pump goes on with it where its command carries no water. Where it may, that command
    carries the water reported last: so only once the module reports one the circuit may have —
    also a 0 that long after the lowest was written: 0 is never too warm — and, where that is not
    the lowest, the lowest is written once more after the pump. Told, it is on once it reports so;
    until then it is told again as ``_pump_due`` allows.

    During a draw of hot water nothing the module reports is judged, for it nor against it: what
    was not written yet and needs no report still goes out, nothing is done or written again, and
    every wait begins again after it (``judge_from``)."""
    now, read_back, draw = inputs.now, inputs.read_back, inputs.dhw is True
    if draw:
        state, read_back = replace(state, judge_from=now), None
    lowest = lowest_taken(config, inputs.grid)
    at_lowest, too_warm = _near(read_back, lowest), _too_warm(read_back, config)
    if at_lowest and state.given:
        state = replace(state, lowest_shown=True)
    elif too_warm:
        state = replace(state, lowest_shown=False)
    on = inputs.switch_on is True and not _told_off(state)
    if lowest is None or not inputs.available:
        return state, SecondStep(), on and state.lowest_shown and not draw
    waited = _waited(state, state.given_at, now)
    may_run = read_back is not None and not too_warm and (waited or not _shows_zero(inputs))
    if not config.pump_with_setpoint:
        may_run = True  # its command carries nothing, whatever is reported
    pump = may_run and not on and _pump_due(state, now)
    due = state.lowest_again or state.given_at is None or (waited and not state.lowest_shown)
    left = state.given < GIVE_BACK_WRITES
    # Beside the pump only the first time: after it, the lowest goes out once more anyway.
    sends = due and left and not (pump and state.given)
    if sends:
        state = replace(state, given=state.given + 1, given_at=now, lowest_again=False)
    left_on = state.pump_left_on
    if pump:
        again = config.pump_with_setpoint and not at_lowest and state.given < GIVE_BACK_WRITES
        state = replace(_pump_told(state, now), lowest_again=again)
    runs = on and (may_run or (left_on and not too_warm))
    done = runs and state.given > 0 and not state.lowest_again and not draw
    return state, SecondStep(lowest if sends else None, True if pump else None), done


def _waited(
    state: SecondState, at: float | None, now: float, wait_s: float = CONFIRM_TIMEOUT_S
) -> bool:
    """Whether a module had ``wait_s`` to report what was written ``at``: counted afresh from the
    end of a draw (``judge_from``)."""
    return at is not None and now - max(at, state.judge_from or at) >= wait_s


def _pump_told(state: SecondState, now: float) -> SecondState:
    return replace(state, pump_left_on=True, pump_sends=state.pump_sends + 1, pump_at=now)


def _pump_due(state: SecondState, now: float) -> bool:
    """Whether a pump that does not report on may be told so now: ``PUMP_WRITES`` times at most,
    ``CONFIRM_TIMEOUT_S`` apart."""
    waited = state.pump_at is None or _waited(state, state.pump_at, now)
    return state.pump_sends < PUMP_WRITES and waited


def _pump_spent(state: SecondState, now: float) -> bool:
    """Whether a pump told to go on had its time to report it: after its last command, or for as
    long where that one could not follow, as the module's water was not known or too warm."""
    last = state.pump_sends >= PUMP_WRITES
    return _waited(state, state.pump_at, now, CONFIRM_TIMEOUT_S * (1 if last else 2))


def hand_back_module(
    state: SecondState, inputs: SecondInputs, config: SecondConfig
) -> tuple[SecondState, SecondStep, BackOutcome]:
    """EMS-ESP, a step of its hand-back with the whole boiler: the state after it, what to write,
    and how it stands once that went out. Until it is done it is owed, and made at the next steps
    from where it stood; the lowest water, or the pump's "on", written as often as allowed, or an
    entity that takes no such water, ends it failed: the user sets the module."""
    now, inputs = inputs.now, _readable(inputs)
    state, step, done = _module_back(_clock(state, now), inputs, config)
    if done:
        return state, step, BackOutcome.DONE
    if state.pump_left_on and inputs.switch_on is not True:
        spent = _pump_spent(state, now)  # the pump's own report is what is waited for
    else:
        spent = state.given >= GIVE_BACK_WRITES and _waited(state, state.given_at, now)
    ended = spent and step.setpoint is None and step.switch is None
    no_value = lowest_taken(config, inputs.grid) is None
    if inputs.available and (no_value or ended):
        return state, step, BackOutcome.FAILED
    return state, step, BackOutcome.OWED


def hand_back_pump(
    state: SecondState, inputs: SecondInputs
) -> tuple[SecondState, bool, BackOutcome]:
    """EMS-ESP, a pump whose command carries no water, its module's setpoint gone from Home
    Assistant: all that can still be done is to leave it on. Whether it is to be told now; done
    once it reports on — but for a draw, when it is judged by nobody (``_module_back``)."""
    now, draw = inputs.now, inputs.dhw is True
    state = _clock(state, now)
    if draw:
        state = replace(state, judge_from=now)
    if inputs.switch_on is True and not _told_off(state):
        return state, False, BackOutcome.OWED if draw else BackOutcome.DONE
    if _pump_due(state, now):
        return _pump_told(state, now), True, BackOutcome.OWED
    return state, False, BackOutcome.FAILED if _pump_spent(state, now) else BackOutcome.OWED


def module_set(inputs: SecondInputs, config: SecondConfig) -> bool:
    """EMS-ESP: the module shows itself as a hand-back leaves it — its pump on, with a water the
    circuit may have —, whoever set it so; not told during a draw."""
    inputs = _readable(inputs)
    known = inputs.read_back is not None and not _shows_zero(inputs) and inputs.dhw is not True
    return known and not _too_warm(inputs.read_back, config) and inputs.switch_on is True


def hand_back_writes(config: SecondConfig, inputs: SecondInputs) -> tuple[SecondStep, ...]:
    """What hands the circuit back over ESPHome, one after another: the lowest water, then its
    switch on, then the value the first circuit is released with, never above this one's highest.
    A module's: ``hand_back_module``."""
    lowest = lowest_taken(config, inputs.grid)
    release = None if config.release is None else value_taken(config.release, config, inputs.grid)
    first = SecondStep(lowest, None if lowest is None else True)
    return (first,) if release is None else (first, SecondStep(release))


def second_write_failed(
    state: SecondState, *, setpoint: bool = False, switch: bool = False
) -> SecondState:
    """A step's write did not go through: it is made again at the next one, and what it should have
    brought about is not judged — the water shown, the circuit run by the boiler: their time
    begins with a write that goes out."""
    if state.fault is not None:
        return back_write_failed(state, setpoint=setpoint, switch=switch)
    if setpoint:
        state = replace(state, setpoint=_unsent(state.setpoint), unshown_since=None)
    if switch:
        state = replace(state, switch=_unsent(state.switch), on_since=None)
    return state


def _unsent(guard: GuardState) -> GuardState:
    return replace(write_failed(guard), unconfirmed_since=None)


def back_write_failed(
    state: SecondState, *, setpoint: bool = False, switch: bool = False
) -> SecondState:
    """A give-back's or a hand-back's write did not go through: it does not count, and is made
    again."""
    if switch and state.pump_left_on:  # a module's pump: its water has a count of its own
        sends = max(0, state.pump_sends - 1)
        state = replace(
            state, pump_left_on=sends > 0, pump_sends=sends, pump_at=None, lowest_again=False
        )
        switch = False
    if setpoint or switch:
        given = max(0, state.given - 1)
        return replace(state, given=given, given_at=None, lowest_again=state.pump_left_on)
    return state


def released_second(state: SecondState) -> SecondState:
    """Handed back with the whole boiler inside a session of control: the guards keep their memory,
    as the first circuit's do, and a fault stays with what was given back for it."""
    after = SecondState() if state.fault is None else unfinished(state)
    return replace(
        after,
        setpoint=after_hand_back(state.setpoint),
        switch=after_hand_back(state.switch),
        last_command=state.target,
        fault=state.fault,
        fault_at_zero=state.fault_at_zero,
        pump_leads=state.pump_leads,
        said_present=state.said_present,
    )


def restored_second(
    *,
    target: float | None,
    heats: bool,
    fault: SecondFault | None,
    back: SecondState | None = None,
) -> SecondState:
    """What the last run held, as a new run goes on from it: its water is sent again as it was, and
    a circuit given back stays so. ``back``: how far its give-back or hand-back was
    (``unfinished``)."""
    return replace(
        SecondState() if back is None else back,
        target=target,
        last_command=target,
        enabled=True,
        heats=heats,
        fault=fault,
    )
