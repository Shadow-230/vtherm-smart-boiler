"""Control on the Home Assistant side: a control step every few seconds, its writes, hand-back on
every exit, and the status the entities show.

The step itself is pure (``core.loop``); this module only gathers its inputs, carries out its
writes through the writer, and turns guard events and failures into alarms. The writer exists
only while control is switched on. An internal error hands back and blocks control until the user
switches it off and on again; unloading the entry and stopping Home Assistant hand back too. A
hand-back is the safe hand-back — the lowest water temperature, heating on where the boiler
returns to a thermostat or its own control, then the release — and is retried until every target
shows it (``core.hand_back``: a held target alarms at once when it does not, a timeout is never
written again, a target another controller takes counts as done with no retry), and a failed one
says so, with the repair issue that lets the user settle it by hand (PB-12). Before each attempt
the debt is marked and stored at once, so nothing that cuts an attempt short can lose it; after
an internal error too, an owed hand-back is sent at most once a minute and judged by what its
targets show, and one the failed step had decided but not marked yet is made at once (PB-04,
PB-05). A session that takes the boiler folds an owed hand-back in at its first write attempt:
its own hand-back is whole, and its own writes are not judged another controller's (PB-13).
Control does not take the boiler while the control store cannot be written — a crash would
forget it — and a hand-back already owed is still made (PB-16). Control takes the boiler through
a gateway only once its read-back holds a value, so its hand-back can be seen (P-21).

What the read-back shows is judged by decision 6's classes (``core.guards``, ``core.loop``): a
lost command is sent again and counted — three a day raise "commands lost", never a hold; a
command ignored from the start is not sent again this session ("write ignored", per target); a
clip is shown; another controller is written over once, then the plugin steps aside. Each guard
is told the trace of an outage around its target — the target, its read-back or another entity
of the same device unavailable, unknown or missing within five minutes, or the optional restart
indicator showing a restart — the OpenTherm thermostat's own request where it is mapped, hot
water, and a target back from unavailable. The external-control switch is watched while control
holds the boiler: off after an outage of its device, it is switched on again; off with no trace,
the plugin steps aside at once without a fight.

Which alarms may hand back is decision 7's allow-list (``control_config``): an internal error,
the lost boiler link, another controller, the monitor failing and heating off ignored from the
start always; a write the boiler ignores only where the user chose it and a thermostat or the
boiler's own control takes over; every other alarm only informs. Every latch raises the entry's
one latch issue, naming its cause — for another controller also the target and the value seen —
and every hand-back without a latch its own issue (the lost link, an internal error), at alarm
level where the hand-back stops heating; the monitor failing has V6's.

Boiler protection (Y1): while the boiler reports its own fault that stops it for five minutes —
measured on the control clock, from the fault signals the user mapped — control sends its usual
"off", with no hand-back and no latch, and heats again in the step the fault reads off, unknown or
unavailable.

How control resumes after it stopped (``docs/en/specification/scope.md`` §7):
- another controller — an outside change always makes the plugin step aside, whatever reaction
  an earlier version stored: the whole safe hand-back, the target the other controller holds
  included (the user's answer H) — or an ignored write set to hand back: a latch, shown with its
  cause, until the user restores control in its repair issue (``async_resume``) or switches it
  off and on; it survives a restart and never expires on its own, however long nothing else
  writes. Every latch raises the entry's one latch issue, again at each start while it holds;
- heating off ignored from the start of a session (answer O): a latch and a blocker naming it,
  until the user restores control the same way;
- an internal error: at any change of the control switch;
- a lost boiler link — stale for five minutes within ten, a flapping one included: on its own,
  once the data has been fresh for a minute without a break (X2); switched on while the link is
  lost, control shows it handed back at once and names the alarm (``blocked_by``) — and its
  repair issue, raised again after a restart while the link stays lost (PB-14);
- the boiler's own fault: on its own, in the step the fault reads off, unknown or unavailable;
- the plugin's own monitor failing for five minutes: on its own, once it has worked for a minute
  without a failure, with an information note (the user's answer I);
- the control store that cannot be written: on its own, once it has written for
  ``STORE_HOLD_S`` without a failure, tried every minute (PB-16);
- a blocker: on its own, once it is gone — the configuration's own (``config_blockers``) and those
  found at every step: the gateway's or MQTT's integration removed or disabled, a zone that is
  no VT climate, a zone VT builds on the boiler's own thermostat (X5). Where a hand-back stops
  heating, a blocker that ended a session holding the boiler and still holds a minute later
  raises a repair issue (S-10) — a session a clean restart carried over included: one whose
  restore a blocker stopped;
- every zone unknown (decision 3): on its own, the step a zone answers again.

Decision 3 at a start: where control held the boiler before — a clean restart that handed it
back included — its last command is given again at once, with its keep-alives, instead of the
owed hand-back first, when every condition holds: V3 stored a last command, the stored wish is
"control on" and the control switch entity is not disabled, no latch or internal error holds, the
control options are those the boiler was taken with, the store could be read, and no blocker
holds but Home Assistant starting or VT's central boiler settings not known yet — VT hands its
thermostats over only once it starts them (I12).
Until the write target and the boiler link are there nothing is written and the restore waits,
within the recognition period; a link not yet reported declares no loss meanwhile (X2). A
restore still waiting when the recognition period ends, or whose conditions fail meanwhile,
gives way to the owed hand-back. With every zone unknown, the alarm "no zone known" and a repair
issue (the monitor's too) tell the user; VT's decision unknown — its central boiler's helper
neither on nor off — has its own alarm and repair issue.

Control never stops heating silently: where a hand-back stops heating, the control switch says
that frost protection rests on the boiler's own, and a room near freezing while control does
not hold the boiler raises an alarm, which never starts heating itself (S-57). Frost protection
itself is VT's (I12.10, decision 4): its frost preset and central mode make the rooms call, and
its central boiler turns the helper on, while control holds the boiler.

The comfort correction is shown on the control state and in diagnostics, and the "Reset comfort
correction" button sets it to 0 in the running session — nothing saved, reloaded or handed back
(answer J).

VT's central boiler decides whether the boiler heats (I12): its command switches a helper the user
picked, whose state is read at every step — a change of it, and VT's central boiler event, bring a
step at once. VT's activation delay, which that event announces, shows as the reason
``activation_delay`` and when heating will start, until the helper turns on, the event says the
boiler's state, or the delay has passed. I23: where the plugin heated when VT began to wait, the
core holds heating on through it (``activation_delay_held``), given when VT announced it and VT's
delay as its settings give it now (``vtherm_link.vt_activation_delay``); likewise through the hold
of VT's "off" (I12.23), with the reason ``vt_off_held`` (W46). Control is blocked
without the helper, while VT's central boiler is not set, and while its commands switch anything
but the helper (two controllers) — a repair issue then names the entity they switch.

The control switch and control's entities stay available whatever the monitor does (P-02).

On/off control through a relay (class 3, X8) runs the same unit through the relay rule
(``core.relay``): the link is the relay — flame and flow never gate it, and it is never handed back
for a lost link; out of reach for five minutes it raises "relay unreachable" and a repair issue,
and gets the command again when it returns. A listener on the relay notes every change, with
whether it carried one of the plugin's own write contexts, and every pass through unavailable or
unknown, so a relay that reports no state gets its command at once on its return (PB-44). Its
"off" ignored from the start blocks control like the heating switch's (answer O), and so does its
"off" no longer taken after the start phase — three checks without its command raise an
error-level issue, for "on" too (decision 6 of 0.2.3); stepping aside from another controller —
the relay switched twice within a day while it stayed available, or a fourth unreported restart,
a command put back a second after every send included (answers C, N; PB-01) — sets it once to
its rest state and leaves it alone (answers H, L). A hand-back owed when the session commands the
relay again is folded into the session, never off-then-on; a
planned restart restores the last command at once, before the control switch restores (R11).
While control does not hold a relay resting "off" and a room asks for heat or is near freezing,
a repair issue says the boiler does not heat. Optional proof that the boiler heats is information
only.

A settings save without a hand-back (I23.5, ``core.reload_carry``): where the write path lapses by
itself and the saved options keep control allowed with the same route, the stop of the reload a
settings save asks for — and only that stop — sends the last setpoint once more instead of handing
back, keeps the boiler, and hands the next run the carry in memory; the next run takes the
session up within the route's lapse less one control step, else as after a restart, and makes the
hand-back the old run skipped whole wherever its restore does not happen or gives way.
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import (
    CALLBACK_TYPE,
    CoreState,
    Event,
    EventStateChangedData,
    HassJob,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util
from homeassistant.util.async_ import create_eager_task
from homeassistant.util.unit_conversion import TemperatureConverter

from .config import EntryConfig
from .const import (
    BOILER_CALL_EVENT,
    CAP_NOT_RELEASED_DEVICE,
    CAP_NOT_RELEASED_ISSUE,
    CONTROL_RESTARTING,
    CONTROL_TICK_SECONDS,
    DOMAIN,
    LATCHED_ISSUE,
    MQTT_DOMAIN,
    OPENTHERM_GW_DOMAIN,
    ROOMS_HELD_LONG_ISSUE,
    VALVE_LOCK_EVENT,
    VALVE_NOT_CLOSED_ISSUE,
    VALVE_OPENING_LOST_ISSUE,
    VALVE_SHUT_LATE_ISSUE,
    VALVES_NOT_KNOWN_FROST,
    VALVES_NOT_KNOWN_ISSUE,
    reloaded_options,
    stored_flag,
)
from .control_config import (
    KEEPALIVE_S,
    OTGW_PATHS,
    AlarmReaction,
    ControlOptions,
    HandBack,
    Topology,
    WritePath,
    carry_route,
    config_blockers,
    exponent_before,
    frost_protection_by,
    gateway_read_back_confirms,
    gateway_release_hands_back,
    hand_back_route,
    hand_back_stops_heating,
    highest_water_temperature,
    lapses_by_itself,
    map_control_entities,
    mixing_margin_short,
    options_taken_with,
    rename_in_control,
    route_lapse_s,
    section_as_migrated,
    vt_helper_valid,
    with_rooms_curve,
    working_thermostat,
)
from .core.alarms import UNKNOWN_HOLD_S, fault_stops, follow_fault
from .core.boiler_call import NO_HEAT_UNKNOWN, CallReason, NoHeat, boiler_call, no_heat
from .core.boiler_pause import PauseSeen, PauseState, follow_boiler_pause, pauses_shown
from .core.controller import (
    CORRECTION_DAY_K,
    GUARD_STOPS,
    HA_STARTING,
    KEPT_IN_RECOGNITION,
    VT_SETTINGS_UNKNOWN,
    BoilerCommand,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    HeldReason,
    Reason,
    WithoutPause,
    clock_due,
    clock_start,
    reset_correction,
    stopped_by_central_mode,
)
from .core.curve import (
    CURVE_REFERENCE_OUTDOOR_C,
    OutdoorSource,
    OutdoorState,
    day_mean,
    day_mean_readings,
    last_known_at,
)
from .core.demand import zone_calls, zone_wants_heat
from .core.guards import (
    PREVIOUS_EXEMPT_S,
    Confirmation,
    GuardConfig,
    GuardContext,
    GuardEvent,
    GuardState,
    ReadKind,
    WriteAction,
    WriteKind,
    WriteType,
    add_loss,
    after_hand_back,
    confirmation,
    trace_seen,
    write_failed,
)
from .core.hand_back import (
    DHW_QUIET_S,
    HELD_UNCONFIRMED_S,
    UNAVAILABLE_STATES,
    CheckKind,
    CheckSource,
    ForeignWatch,
    HandBackConfirmation,
    SwitchVerdict,
    TargetView,
    judge_switch,
    outage_seen,
    released,
    restart_seen,
    shown,
    third_value,
    third_value_judged,
    timeout_lapsed,
    timeout_late,
    watch_foreign,
)
from .core.heat_sign import HeatSignSeen, HeatSignState, follow_heat_sign
from .core.installation import CircuitControl, EmitterType, Installation, SecondDevice
from .core.interface_restart import (  # I22.19
    Restarted,
    RestartWatch,
    commands_sent,
    let_go,
    waiting_for_commands,
)
from .core.interface_restart import shown as restart_shown  # I22.19
from .core.limits import (
    Grid,
    handed_back_in_frost,
    within_write_bounds,
    write_bounds,
)
from .core.loop import (
    HEATING,
    HEATING_OFF_IGNORED,
    HEATING_ON_IGNORED,
    OFF,
    ON,
    RELAY,
    RELAY_OFF_NOT_TAKEN,
    SETPOINT,
    LastCommand,
    LoopOutput,
    LoopState,
    after_hand_back_loop,
    loop_step,
    new_session,
    parse_last_command,
    remember_command,
)
from .core.mixing import (
    HOT_WATER_BELIEVED_S,
    HOT_WATER_MOST_S,
    HOT_WATER_TAIL_S,
    SafetyCause,
)
from .core.near_freezing import told_near
from .core.off_hold import DAY, OffHold, due, evidence, follow, hold_in_force
from .core.outdoor_cutoff import CutoffState
from .core.probe import day_of
from .core.readings import BoilerSnapshot, ZoneState
from .core.relay import (
    PROOF_WINDOW_S,
    RELAY_NOT_TAKEN_CHECKS,
    TIMER_RECOGNISED_S,
    ProofSeen,
    ProofState,
    RelaySeen,
    RelayState,
    RelayTimer,
    follow_proof,
    relay_check,
    relay_write_failed,
)
from .core.reload_carry import (
    CarryFacts,
    Refusal,
    ReloadCarry,
    carry_fresh,
    carry_refusal,
    carry_taken,
    carry_window_s,
)
from .core.second_circuit import SecondFault
from .core.signal_check import (
    NOT_REJECTED,
    OutdoorCheck,
    OutdoorRejection,
    curve_sensor,
    follow_rejection,
    rejection_from_stored,
    rejection_to_stored,
)
from .core.signals import Signal
from .core.valve_guard import GuardRoom, GuardStatus, opening_time_s, shown_sum
from .core.valve_guard import GuardState as ValveGuardState
from .core.valve_hold import HoldHouse, RunSeen
from .core.valve_watch import (
    LONG_HOLD_K,
    LockCause,
    LockWatch,
    LongHold,
    WaitingRoom,
    follow_lock,
    follow_long_hold,
    follow_lost,
    long_held,
    lost_openings,
)
from .core.water_source import WaterSource
from .core.zone_watch import (
    in_recognition,
    no_zone_issue_due,
    silent_rooms,
    vt_unknown_issue_due,
)
from .failed_reads import count_failed, read_worked
from .mixing_drive import VALVE_NOT_CLOSING, MixingDrives, drive_services
from .second_drive import SECOND_OWED_S, SecondDrive, second_services, settings_key
from .transport.entities import (
    read_bounds,
    read_grid,
    read_on_off,
    read_temperature,
    read_way_open,
    read_weather_temperature,
    relay_hvac_modes,
    reported_at,
    restart_reading,
    temperature_from_state,
    temperature_unit_of,
    through_cloud,
    unitless,
)
from .transport.writers import (
    HandBackCheck,
    HandBackFailed,
    RelayWriter,
    WriteError,
    Writer,
    make_writer,
    writer_entities,
    writer_services,
)
from .units import (
    format_difference,
    format_temperature,
    parse_binary,
    system_unit,
)
from .valve_writer import HeldShown, HouseSeen
from .vtherm_link import (
    RoomOpenings,
    VtBoilerCheck,
    central_boiler_event,
    read_central_boiler_event,
    vt_central_boiler,
    vt_holds_valves,
)

if TYPE_CHECKING:
    from .coordinator import SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)
MINUTE_S = 60.0
# An owed hand-back is sent again this long after an attempt; a gateway's not released by then
# counts as failed — its override's own lapse time (provisional, K4).
HAND_BACK_RETRY_S = 60.0
RELEASE_TOLERANCE_K = 0.5  # a target within this of what it was given shows it
# For this long after a unit starts, the hand-back the last run left owed raises no alarm and
# logs at DEBUG only: a device may report again only once it has reconnected (P-50; provisional,
# K4; Q3.5, ESPHome). A target still away meanwhile is tried again at every step.
START_GRACE_S = 60.0
# I19.10: a write target of the entity path — the setpoint entity, the heating switch control
# writes — that Home Assistant has no state for (never there, removed, disabled) blocks control
# with this reason once Home Assistant runs. While control holds the boiler, only once it has been
# missing for ``TARGET_MISSING_S``: an integration reloading, or one still setting up after the
# start, brings it back within it — the same minute a device is given to report again after its
# own restart (``START_GRACE_S``). Where the boiler holds nothing of control's, at once — after
# that first minute of Home Assistant running, so nothing is blocked early at a start; switching
# control on is refused at once whenever it is missing.
TARGET_MISSING = "control_target_missing"
TARGET_MISSING_S = START_GRACE_S
# The stop's hand-back — its writes and a short wait for a device that reports late — ends
# within this: Home Assistant cancels every shutdown job at 20 s (provisional, K4;
# Q3.3). Each write at a stop is capped at 3 s (pyotgw gives each command 3 s itself), and the
# wait is 10 s at most, within what is left of the budget. A real OTGW over its firmware's MQTT
# showed the hand-back 3.1-5.2 s after the stop began (2026-12-13): the 5 s waited before left
# it owed at 3 of 7 Home Assistant stops and 1 of 4 reloads, each with its repair issue up until
# control took the boiler again after the start.
STOP_BUDGET_S = 15.0
STOP_WRITE_TIMEOUT_S = 3.0
STOP_REPORT_WAIT_S = 10.0
# I24.2: every repair issue of control is live state — a hand-back owed, a latch, a blocker,
# what control does or sees now — each kept by its own rule below, as before.
OWED_ISSUE = "hand_back_owed"  # a repair issue, fixable by saying the boiler was returned
TAKEN_ISSUE = "hand_back_taken_by_other"  # after the hand-back another controller holds a target
# Held value targets whose steady third value is watched at the retry checks: one held at the
# hand-back value (another controller's), one handed to its own control (its own, F27).
_WATCHED_KINDS = frozenset({CheckKind.VALUE, CheckKind.LEAVES_VALUE})
_SWITCHED = "switched"  # the step aside was seen on a switch whose state is not known (PB-76)
# Decision 7 (Y1): a hand-back an allowed alarm causes without a latch raises its own issue — the
# lost boiler link, an internal error — deleted when control resumes or the user switches control
# off; the monitor failing has V6's issue alone. Error where the hand-back stops heating, else a
# warning.
HAND_BACK_ISSUE = "hand_back"
HAND_BACK_LINK = "boiler_link_lost"
HAND_BACK_ERROR = "control_error"
# The latch issue's cause for a latch no current alarm sets: one an earlier version stored.
_OTHER_LATCH = "other"
# A blocker ended a session that held the boiler where a hand-back stops heating: a repair issue
# once the blocker has held this long — longer than a VT reload, short enough to warn (S-10;
# provisional, K4).
STOPPED_HEATING_ISSUE = "control_stopped_heating"
STOPPED_HEATING_S = 60.0
# PB-16: a write of the control store failed — a full disk, a storage turned read-only; Home
# Assistant's store only logs it. A crash would then forget that the boiler holds a value of
# ours, so control does not take the boiler (a blocker of this name, which hands back what a
# session holds; a hand-back already owed is still made) and an error-level repair issue of
# this name says why. Both hold from a write that fails until the store has written for
# ``STORE_HOLD_S`` without a failure — each failure starts that again — so a store that fails
# now and then does not make control take the boiler and hand it back at every other write (M1
# of the part-1 check); the store is written again every ``STORE_RETRY_S`` meanwhile, never
# more often. A hand-back is never held back by it (provisional, K4).
STORE_NOT_SAVED = "control_state_not_saved"
# I28: a mixed circuit's highest water plus its excess above the cap of the boiler's water.
MIXING_MARGIN_ISSUE = "mixing_margin_short"
# W41: a mixed circuit's controller whose lowest temperature is above the circuit's maximum: it
# cannot be told to close its valve. One warning per circuit, once the range has been so for
# ``MIXING_RANGE_S`` while control is on (a device may tell another range for a moment as it
# starts); gone once the range is right, or at control off. Control goes on: handing the boiler
# back could give the floor hotter water, and stop the heating of a house without a thermostat.
MIXING_RANGE_ISSUE = "mixing_controller_range"
MIXING_RANGE_S = 60.0
# W32 (R6.3): the circuit the boiler mixes itself among the writes that fail (``_Session.failing``).
SECOND_CIRCUIT = "second_circuit"
# Its repair issue once it is given back alone, by its device; the reason's texts are its alarm's.
SECOND_LOST_ISSUE = "second_circuit_lost"
SECOND_LOST_MODULE_ISSUE = "second_circuit_lost_module"
# The same, where the module never showed its water and reported 0: its text also says to answer
# "No" to the question of the pump command.
SECOND_LOST_ZERO_ISSUE = "second_circuit_lost_module_zero"
# Either while the module does not report both the lowest water and its pump on.
SECOND_UNCONFIRMED = {
    SECOND_LOST_MODULE_ISSUE: "second_circuit_lost_module_unconfirmed",
    SECOND_LOST_ZERO_ISSUE: "second_circuit_lost_module_zero_unconfirmed",
}
# The text of the same issue where it was never taken: the boiler has not said that it has it.
SECOND_OUT_OF_REACH_ISSUE = "second_circuit_out_of_reach"
# The text of ``OWED_ISSUE`` where only the circuit the boiler mixes itself is owed. A write that
# failed is told at once; one that only takes its time — a module confirms in two minutes and a
# step — once it has been owed for ``SECOND_OWED_S``.
OWED_SECOND_ISSUE = "hand_back_owed_second"
SECOND_FAULT_TEXTS = (
    f"component.{DOMAIN}.entity.binary_sensor.alarm_second_circuit_lost"
    ".state_attributes.status.state"
)
STORE_RETRY_S = 60.0
STORE_HOLD_S = 300.0
# The last run left a hand-back owed through another route than the options give now — the
# connection, the write path or its targets changed since the boiler was taken: it is made
# through the options the boiler was taken with, and control does not take the boiler through
# the new route until it is confirmed or the user settles it by hand (a blocker of this name;
# the owed hand-back's repair issue tells of it).
EARLIER_ROUTE = "hand_back_on_earlier_route"
# Blockers that raise no such issue: Home Assistant starting (the minute starts once it runs),
# an internal error (its own alarm), the monitor failing (V6's own issue), heating off or on
# ignored from the start or a relay's "off" no longer taken (the latch issue says so), and the
# control store that cannot be written (its own issue).
_QUIET_BLOCKERS = frozenset(
    {
        "ha_starting",
        "control_error",
        "monitor_failed",
        HEATING_OFF_IGNORED,
        HEATING_ON_IGNORED,
        RELAY_OFF_NOT_TAKEN,
        STORE_NOT_SAVED,
        EARLIER_ROUTE,  # the owed hand-back's own issue tells of it
    }
)
# The latches of a heating switch or relay that does not take a command: the plugin can no
# longer switch heating off — "off" ignored from the start (answer O), or a relay's "off" no
# longer taken in the session (decision 6 of 0.2.3) — or cannot make the boiler heat — "on"
# ignored from the start (decision 4 of 0.2.3): blocked until the user restores control in the
# latch's repair issue, or switches it off and on.
_NOT_TAKEN = (HEATING_OFF_IGNORED, HEATING_ON_IGNORED, RELAY_OFF_NOT_TAKEN)
# The monitor failing handed the boiler back: a repair issue, which becomes an information note
# under the same id once control has resumed (the user's answer I).
MONITOR_ISSUE = "monitor_failed"
MONITOR_NOTE = "monitor_recovered"
# G11 B: the comfort correction at its limit for 3 h with rooms still short. One issue, its text
# by how many rooms are short (additions 2 and 3): most — the curve first among the causes; fewer
# — the room's radiator and its heat loss first, then the curve.
CURVE_TOO_LOW_ISSUE = "curve_too_low"
ROOM_SHORT_KEY = "room_short_at_limit"
# PB-40: a write that failed is logged as working again only after this long without a failure,
# so a flapping target (a Wi-Fi device dropping out every minute) is one warning, not one a
# minute (provisional, K4).
WRITE_RECOVERED_S = 5 * 60.0
# I12: VT's central boiler commands switch anything but the helper — two controllers: a repair
# issue names the entity, with the way out for a relay VT switches today.
VT_COMMAND_ISSUE = "vt_command_not_helper"
# VT sends no event when it cancels its activation delay (``vtherm_link.central_boiler_event``) —
# at its end, the call gone, up to 12.0.0; as the call ends from 12.1.0, which begins a fresh delay,
# announced anew, once it is back —, so the wait shown ends at the latest this long after its end.
VT_DELAY_SLACK_S = 60.0
# W61 (R11): between a hold of the guard of open valves and VT's activation delay after it a few
# steps may say "VT does not call"; a room's hour held, and one gap of "Gives no heat" (R20), go on
# over that much (provisional, K4).
HOLD_BRIDGE_S = 60.0
# W61 (R11): the lock's repair (``VALVES_NOT_KNOWN_ISSUE``) has words of its own where it is only
# about rooms that never tell an opening; also with a room near freezing.
VALVES_NEVER_TOLD = "valves_never_told"
VALVES_NEVER_TOLD_FROST = "valves_never_told_frost"
# R20: what goes on with such a gap by itself: a hold, a relay still opening, VT's delay.
_GAP_GOES_ON = frozenset(
    {
        Reason.LEAST_PAUSE,
        Reason.VALVES_TOO_CLOSED,
        Reason.SMALL_ROOMS_WAIT,
        Reason.VALVES_NOT_KNOWN,
        Reason.VALVES_OPENING,
        Reason.OUTDOOR_CUTOFF,
        Reason.ACTIVATION_DELAY,
    }
)
# Control switched on but waiting this long for the gateway's setpoint read-back to hold a value
# — it does not take the boiler until then (P-21) — raises a repair issue saying so and what to
# check: an error where a hand-back stops heating, as nothing heats meanwhile (Z4-10;
# provisional, K4).
READ_BACK_WAIT_ISSUE = "read_back_waiting"
READ_BACK_WAIT_S = 300.0
# I14.11: while control runs without any outdoor reading — on the last value held, then the last
# day's mean, or the curve's value at −15 °C with too little recorded — a repair issue (warning)
# says what the water follows, ``<this>_<source>`` its text (``…_left_out`` while the sensor is
# left out, W40), once both have been missing this long (a short dropout tells nothing); it goes
# once a reading returns. 15 min lies inside the
# 5–60 min after which bus devices declare a value lost (Theben EU 1 KNX, p. 32); a wired
# sensor's fault is shown at once (research/2026-11-30-deep-control-values.md, 1c).
OUTDOOR_LOST_ISSUE = "outdoor_lost"
OUTDOOR_LOST_ISSUE_S = 900.0
_OUTDOOR_STAND_INS = frozenset({OutdoorSource.HELD, OutdoorSource.AVERAGE, OutdoorSource.COLD_DAY})
# Where a hand-back stops heating, the boiler not taking the water temperature from the start of
# the session leaves the house unheated: decision 6's information alarm, and a repair issue at
# error level (Z4-11). No hand-back, no block. "Heating on" not taken is a latch of its own
# (``HEATING_ON_IGNORED``, decision 4 of 0.2.3).
WRITE_IGNORED_ISSUE = "write_ignored_no_heat"
# Z4R2-03: the setpoint's read-back known and showing another value than the plugin's for
# 5 minutes — "confirmation missing", and a repair issue: a warning, an error where a hand-back
# stops heating. Never a step aside by itself.
NOT_SHOWN_ISSUE = "setpoint_not_shown"
# W32 (Q2): the boiler holds a lowest water of its own above the request. Information, never a
# step aside: raised while the read-back shows it, told again once it moved by
# ``LOWEST_WATER_MOVED_K``, gone once the read-back shows the request.
LOWEST_WATER_ISSUE = "boiler_lowest_water"
LOWEST_WATER_MOVED_K = 0.5
# W32 (Q2, point 9): integrations whose reading of the setpoint is what the gateway sends, not
# the boiler's own report. A read-back of theirs is never probed, whatever connection was chosen.
_NOT_THE_BOILERS_REPORT = frozenset({"esphome", OPENTHERM_GW_DOMAIN})
# Without the wish restored by then, control counts as off — the setup gives it back at once
# since I11.3, so this only guards a step that runs before it.
RESTORE_WAIT_S = 60.0
# X8's repair issues: the relay out of reach for five minutes (one text per declared state after
# a power cut), the relay never taking the command this session, and a relay resting "off" while
# control does not hold it and a room asks for heat or is near freezing.
RELAY_UNREACHABLE_ISSUE = "relay_unreachable"
RELAY_IGNORED_ISSUE = "relay_ignored"
RELAY_RESTS_OFF_ISSUE = "relay_rests_off"
# Decision 6 of 0.2.3 (SB-06): a relay that took commands and then stopped taking them in the
# session — an error-level issue, one text for "on" and one for "off".
RELAY_NOT_TAKING_ISSUE = "relay_not_taking"
# Z4R-02: with the timer "I don't know", the relay seen switching itself off twice the same time
# into an on-period — its own timer: a warning repair issue asks to declare it.
RELAY_TIMER_ISSUE = "relay_timer_seen"
# Decision 2 of 0.2.3 (SB-01): on the water paths, "no sign the boiler heats" — a warning repair
# issue beside the information alarm; never a hand-back.
NO_HEAT_SIGN_ISSUE = "no_sign_boiler_heats"
# Blockers found while running, besides those of the configuration (translation keys).
RUNTIME_BLOCKERS = (
    "ha_starting",
    # I12: the helper picked does not exist; VT's central boiler not set, or its commands switch
    # anything but the helper; its settings not known yet (no thermostat handed over: transient).
    "vt_boiler_helper_missing",
    "vt_central_boiler_not_set",
    "vt_command_not_helper",
    VT_SETTINGS_UNKNOWN,
    "setpoint_outside_entity_range",
    "setpoint_unit_not_supported",
    "setpoint_step_too_coarse",
    TARGET_MISSING,  # I19.10: a setpoint entity or heating switch Home Assistant does not have
    "control_error",
    "monitor_failed",
    STORE_NOT_SAVED,  # PB-16: the control store cannot be written
    EARLIER_ROUTE,  # a hand-back owed through the route the boiler was taken with comes first
    HEATING_OFF_IGNORED,
    HEATING_ON_IGNORED,  # decision 4 of 0.2.3: "heating on" ignored from the start
    RELAY_OFF_NOT_TAKEN,  # decision 6 of 0.2.3: a relay's "off" no longer taken in the session
    # X5: the gateway's or MQTT's integration gone or disabled (X5.5); a room VT built on the
    # boiler's own thermostat (X5.19). The rooms are VT's own (I12.11): none of another kind.
    "gateway_not_set_up",
    "mqtt_not_set_up",
    # A write target of an integration that works through a cloud service: monitoring only.
    "write_through_cloud",
    "zone_on_boiler_thermostat",
    # I12.6: VT older than the oldest the plugin supports (``vtherm_link.VT_OLDEST``).
    "vt_too_old",
    # X8 (R2): a relay a VT zone drives, one of the boiler's gateway integration or of VT, and a
    # boiler thermostat entity that cannot be set to both heat and off — read at every step, as
    # they can change without the options changing.
    "relay_used_by_zone",
    "relay_of_boiler_interface",
    "relay_climate_modes",
    # PB-54: on the entity path, a write target a VT zone drives — VT's toggles would read as
    # another controller's.
    "entity_used_by_zone",
)
CONFIRMED_BY_GATEWAY = "confirmed_by_gateway"
_SHOWN_CONFIRMED = frozenset({Confirmation.CONFIRMED.value, CONFIRMED_BY_GATEWAY})


def _flag(raw: Any) -> bool:
    """A stored flag; anything that is not a clear "no" counts as set (the cautious side)."""
    return stored_flag(raw)


def cap_left_key(options: ControlOptions) -> str | None:
    """W18 (W18-D2 b): the warning's text where these options' route may still hold a modulation
    cap 0.2.3-beta.1 set. An OpenTherm Gateway (``MM=`` never lapses): the gateway's text. An
    entity whose values lapse (write type ``expiring``, EMS-ESP's ``selburnpow``): ``None`` — a
    cap there went by itself within about a minute. Anything else, a route not set up included:
    any device's text."""
    if options.write_path in OTGW_PATHS:
        return CAP_NOT_RELEASED_ISSUE
    if options.write_path is WritePath.ENTITY and options.write_type is WriteType.EXPIRING:
        return None
    return CAP_NOT_RELEASED_DEVICE


def warn_cap_left(hass: HomeAssistant, entry_id: str, key: str | None) -> None:
    """W18 (W18-D2 b): the persistent warning ``modulation_cap_not_released_<entry>`` with the
    text ``key`` (``cap_left_key``); ``None``: nothing to tell — a cap there lapsed by itself.
    Nothing is written to the boiler."""
    if key is None:
        _LOGGER.info(
            "An earlier version's modulation cap may have been in force; on this route its "
            "value lapses by itself, so nothing is left to remove"
        )
        return
    _LOGGER.warning(
        "An earlier version (0.2.3-beta.1) may have left a modulation cap on the boiler, and "
        "this version no longer removes it: see the repair issue"
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{CAP_NOT_RELEASED_ISSUE}_{entry_id}",
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=key,
    )


def _setpoint(raw: Any) -> float:
    """A stored setpoint: a finite number; anything else raises ``ValueError``."""
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        raise ValueError(f"not a finite number: {raw!r}")
    return float(raw)


def _written_at(started: float) -> float:
    """When an attempt's writes ended: now, never before the attempt began (a clock set back).
    A target's return from unknown that its own write brings, reported during the attempt, comes
    before it — no trace of an outage after the write (F7)."""
    return max(started, dt_util.utcnow().timestamp())


def _cancelled_from_outside() -> bool:
    """Whether the running task is itself being cancelled — a stop, Home Assistant's own cut —
    rather than a ``CancelledError`` raised inside a call it made."""
    task = asyncio.current_task()
    return task is not None and task.cancelling() > 0


def _local_minute(t: float) -> str:
    """A moment as a note shows it: Home Assistant's local time, to the minute."""
    return dt_util.as_local(dt_util.utc_from_timestamp(t)).strftime("%Y-%m-%d %H:%M")


def _level(raw: Any) -> float:
    """A stored heating on/off baseline: 0 or 1; anything else raises ``ValueError``."""
    value = _setpoint(raw)
    if value not in (OFF, ON):
        raise ValueError(f"not heating on/off: {raw!r}")
    return value


def _last(times: Sequence[float]) -> float | None:
    return max(times) if times else None


def _must_exist(options: ControlOptions) -> tuple[str, ...]:
    """I19.10: the entity path's write targets control needs Home Assistant to have — the
    setpoint entity, and the heating switch where control writes it."""
    if options.write_path is not WritePath.ENTITY:
        return ()
    found = [options.setpoint_entity] if options.setpoint_entity else []
    if options.ch_entity and options.loop.ch_writes:
        found.append(options.ch_entity)
    return tuple(found)


def _entity_ids(raw: Any) -> set[str]:
    """A stored list of entity ids; anything else raises ``ValueError``."""
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ValueError(f"not a list of entity ids: {raw!r}")
    return set(raw)


def _kept_alarms(raw: Any) -> set[ControlAlarm]:
    kept = set()
    for value in raw:
        try:
            alarm = ControlAlarm(value)
        except ValueError:
            continue  # an alarm this version no longer has
        if alarm in _KEPT_ALARMS:
            kept.add(alarm)
    return kept


def _rooms_calling(
    decision: ControlDecision, control: ControlState, held: Collection[str]
) -> bool | None:
    """I13.1: whether any room calls for heat now, as the count shows them (``zone_calls``: an open
    valve VT regulates counts whatever its head reports); ``None`` where no room is known. W61
    (R19): while the guard of open valves holds heating back, a room that asks in its sense counts
    too — one whose valve cannot be read does not call in VT —, and so in the least pause after
    heating (W4), which keeps its heat back as well. Never a room whose valve the plugin only holds
    open (``held``; W9, R40). With the guard off only the count tells: W9 follows who asks too."""
    guard = decision.guard
    holds = guard.holding or decision.pause.pausing
    asked = {} if guard.status is GuardStatus.OFF else control.asked
    asking = (asks and room not in held for room, (_, asks) in asked.items())
    if holds and (guard.lock_rooms or any(asking)):
        return True
    demand = decision.demand
    if demand is None or demand.fresh_zones == 0:
        return None
    return demand.zones_calling > 0


# W64 (R1): the modes in which control heats, so the boiler's own pause may take the rooms' heat.
_PAUSES_IN = frozenset({ControlMode.HEATING, ControlMode.FALLBACK})
# W33: the modes of control's heating decision — where the outdoor cut-off acts (R3).
_CUTOFF_ACTS_IN = frozenset({ControlMode.HEATING, ControlMode.IDLE, ControlMode.FALLBACK})
# W33: what decides before the cut-off, or on top of it, in those modes: the recognition period,
# decision 3's "off" (R3), and a circuit run by other automation asking.
_BEFORE_CUTOFF = frozenset(
    {
        Reason.ZONES_RECOGNITION,
        Reason.ZONES_UNKNOWN,
        Reason.VT_DECISION_UNKNOWN,
        Reason.CIRCUIT_ASKS,
    }
)


def _holds_by_cutoff(out: LoopOutput) -> bool:
    """W33: whether the outdoor cut-off is what holds central heating off at this step — it
    holds, control's heating decision applies it (R3, R4), and the command keeps heating off.
    Not while control is off, handed back, latched or waiting for data, nor while another
    controller has the boiler (nothing written), the recognition period keeps the command held,
    or the boiler's own fault stops it. Not while a circuit run by other automation asks
    (``circuit_asks``: it heats on top of the cut-off; in the least pause it waits for that alone,
    W4), nor at decision 3's "off" (VT's decision or every zone unknown, nothing asking), which
    comes before the cut-off. In all those the cut-off only "would hold"."""
    decision = out.decision
    command = decision.command
    without_pause = decision.without_pause
    return (
        decision.cutoff.holding
        and not (without_pause is not None and without_pause.circuit)
        and not out.hand_back
        and not out.blocked
        and decision.mode in _CUTOFF_ACTS_IN
        and command is not None
        and not command.ch_enable
        and _BEFORE_CUTOFF.isdisjoint(decision.reasons)
    )


def guard_rooms(installation: Installation, rooms: Sequence[RoomOpenings]) -> tuple[GuardRoom, ...]:
    """W61: the rooms' valves and relays as the guard of open valves takes them, each room with its
    circuit: the only one; else each that lists the room, or names it outside the boiler on purpose;
    none where no circuit does. A room on several circuits by its devices comes once for each, with
    the devices that circuit lists; a device none of them lists goes into each, so the circuit that
    gives less way counts for it."""
    found: list[GuardRoom] = []
    for room in rooms:
        listed: dict[str | None, frozenset[str]] = {}
        if installation.every_room:
            listed[installation.circuits[0].circuit_id] = frozenset()
        else:
            for circuit in installation.circuits:
                if room.room_id in circuit.outside_zones:
                    listed[circuit.circuit_id] = frozenset()
            for zone in installation.zones:
                if zone.zone_id == room.room_id:
                    listed[zone.circuit_id] = zone.devices
        if len(listed) < 2:
            circuit_id = next(iter(listed), None)
            found.append(GuardRoom(room.room_id, room.openings, room.tells, circuit=circuit_id))
            continue
        by_id = frozenset[str]().union(*listed.values())
        for circuit_id, devices in listed.items():
            openings = tuple(
                opening
                for opening in room.openings
                if not devices or opening.device_id in devices or opening.device_id not in by_id
            )
            if openings or not room.openings:
                found.append(GuardRoom(room.room_id, openings, room.tells, circuit=circuit_id))
    return tuple(found)


def holding_rooms(installation: Installation, rooms: Sequence[str]) -> frozenset[str]:
    """W9 (R32): the rooms whose valves may be held open for the boiler's pump, by their circuits:
    on one or more fed straight from the boiler or behind a fixed valve, and on no other — neither
    behind a mixing valve the plugin runs, nor on a circuit the boiler mixes itself or one of other
    automation — nor outside the boiler on purpose."""
    fitting = {
        circuit.circuit_id
        for circuit in installation.circuits
        if circuit.control in (CircuitControl.UNMIXED_SHARED, CircuitControl.PASSIVE_FIXED)
    }
    listed: dict[str, set[str]] = {}
    for zone in installation.with_rooms(rooms).zones:
        listed.setdefault(zone.zone_id, set()).add(zone.circuit_id)
    on_fitting = frozenset(room for room, circuits in listed.items() if circuits <= fitting)
    return on_fitting - installation.outside_zones


def _calling_emitters(
    installation: Installation, circuits: Sequence[str], wanting: set[str]
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """W31.2 (D2 b): per circuit named, in that order, the kinds of what the calling rooms on it
    heat — "floor" (underfloor), "radiator" (a radiator or a convector), or "unknown" for a room
    on more than one circuit, or fed here only by some of its devices: which of them takes water
    the plugin cannot tell. Sorted, each once; for the Boiler page only."""
    on_circuits: dict[str, set[str]] = {}
    for zone in installation.zones:
        on_circuits.setdefault(zone.zone_id, set()).add(zone.circuit_id)
    shown: list[tuple[str, tuple[str, ...]]] = []
    for circuit_id in circuits:
        kinds: set[str] = set()
        for zone in installation.zones_in(circuit_id):
            if zone.zone_id not in wanting:
                continue
            if zone.devices or len(on_circuits[zone.zone_id]) > 1:
                kinds.add("unknown")
            elif zone.emitter is EmitterType.UNDERFLOOR:
                kinds.add("floor")
            else:
                kinds.add("radiator")
        shown.append((circuit_id, tuple(sorted(kinds))))
    return tuple(shown)


def _memory_moved(before: LoopState, after: LoopState) -> bool:
    """Whether a value stored at once changed: a guard's baseline or its last fall-back without
    a trace; the relay's one rewrite, its restarts answered (answers C, N), the switch-offs
    compared and its own timer recognised (Z4R2-02); the day's probes of the setpoint, and a
    probe's value the boiler no longer holds (W32)."""
    old, new = before.setpoint, after.setpoint
    if (
        old.probes != new.probes
        or old.probes_ended != new.probes_ended
        or (old.probe_held is not None and new.probe_held is None)
    ):
        return True
    old_relay, new_relay = before.relay, after.relay
    relay = (
        old_relay.rewritten_at != new_relay.rewritten_at
        or old_relay.restarts != new_relay.restarts
        or old_relay.lapses != new_relay.lapses
        or old_relay.timer_seen_s != new_relay.timer_seen_s
    )
    return relay or any(
        old.baseline != new.baseline or _last(old.fallbacks) != _last(new.fallbacks)
        for old, new in ((before.setpoint, after.setpoint), (before.switch, after.switch))
    )


def _stored_outdoor(outdoor: OutdoorState) -> dict[str, Any]:
    """I12.22: the curve's outdoor mean as stored, with the value the curve used and when its
    last reading came; nothing while no reading has come. Where a sensor that reads too warm is
    the colder one (W40), the value standing in is stored, never the sensor's: a restart goes on
    from it."""
    if outdoor.average is None or outdoor.updated_at is None:
        return {}
    return {
        "outdoor": {
            "average": outdoor.average,
            "effective": outdoor.standing,
            "source": outdoor.source.value,
            "updated_at": outdoor.updated_at,
        }
    }


def _outdoor(raw: Any) -> OutdoorState:
    """A stored outdoor mean (I12.22); anything else raises ``ValueError``. The next reading ages
    it by the time since ``updated_at``; without one, the stand-in the curve used holds, as
    before the reload — the last day's mean, or the cold-day value until a mean comes."""
    if not isinstance(raw, Mapping):
        raise ValueError(f"not an outdoor mean: {raw!r}")
    effective = raw.get("effective")
    source = str(raw.get("source"))
    if source in _OUTDOOR_SOURCES_BEFORE:
        # Stored before I14.11 (no usable value): the cold-day value until a mean comes.
        source, effective = OutdoorSource.COLD_DAY.value, None
    return OutdoorState(
        average=_setpoint(raw.get("average")),
        effective=None if effective is None else _setpoint(effective),
        source=OutdoorSource(source),
        updated_at=_setpoint(raw.get("updated_at")),
    )


# The outdoor sources a store from before I14.11 may hold.
_OUTDOOR_SOURCES_BEFORE = frozenset({"none"})


def _outdoor_rejection(
    raw: Any, now: float, sensor: str | None, weather: str | None
) -> OutdoorRejection:
    """W40: the outdoor sensor's rejection the last run kept, for the ``sensor`` and ``weather``
    entities the options name now; anything else raises ``ValueError``. Dropped where the outdoor
    sensor is another entity, or no weather entity is left to check one with. With another weather
    entity only the stuck kind stays: it ends by the sensor's own change, while reading too warm
    was judged against the old one (W40-D2, a1)."""
    rejection = rejection_from_stored(raw, now)
    judged, against = raw.get("sensor"), raw.get("weather")
    if not isinstance(judged, str) or not isinstance(against, str):
        raise ValueError(f"not an outdoor rejection: {raw!r}")
    if judged != sensor or not weather:
        return NOT_REJECTED
    return rejection if against == weather else replace(rejection, warm_since=None)


def _left_out_kind(rejection: OutdoorRejection) -> str | None:
    """Why the outdoor sensor is left out, as its text's code: "stuck" before "warm"."""
    if rejection.stuck:
        return "stuck"
    return "warm" if rejection.warm else None


def _left_out_since(rejection: OutdoorRejection) -> float | None:
    """Since when the kind ``_left_out_kind`` names is kept: a stuck sensor from where its reading
    stood still, one reading too warm from when it was found so."""
    return rejection.stuck_since if rejection.stuck else rejection.warm_since


def _times(raw: Any) -> tuple[float, ...]:
    """A stored list of moments; anything else raises ``ValueError``."""
    if not isinstance(raw, list):
        raise ValueError(f"not a list of moments: {raw!r}")
    return tuple(_setpoint(item) for item in raw)


def _length(raw: Any) -> float:
    """A stored length of time: a finite number above 0; anything else raises ``ValueError``."""
    value = _setpoint(raw)
    if value <= 0:
        raise ValueError(f"not a length of time: {raw!r}")
    return value


def _lapses(raw: Any) -> tuple[tuple[float, float], ...]:
    """Stored switch-offs of a relay: [moment, how long into its on-period] pairs; anything else
    raises ``ValueError``."""
    if not isinstance(raw, list):
        raise ValueError(f"not a list of switch-offs: {raw!r}")
    found = []
    for item in raw:
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError(f"not a switch-off: {item!r}")
        found.append((_setpoint(item[0]), _length(item[1])))
    return tuple(found)


def _shown(check: Confirmation | None, gateway: bool, self_echo: bool) -> str | None:
    """How a write's standing is shown. An OTGW read-back is confirmed by the gateway: it shows
    what the gateway sends, not what the boiler accepted. A read-back taken from the written
    entity itself confirms nothing."""
    if check is Confirmation.CONFIRMED:
        if self_echo:
            return Confirmation.UNVERIFIED.value
        if gateway:
            return CONFIRMED_BY_GATEWAY
    return None if check is None else check.value


def _reported_after(state: State | None, check: HandBackCheck) -> bool:
    """Whether the read-back reported after the hand-back's command: a new state, or the same
    one reported again since (``last_reported``, PB-30)."""
    if state is None:
        return False
    if state is not check.before:
        return True
    return check.before_at is not None and reported_at(state) > check.before_at


def report_owed_hand_back(
    hass: HomeAssistant,
    entry_id: str,
    persistent: bool = False,
    *,
    second: Collection[str] | None = None,
) -> None:
    """The repair issue of a hand-back still owed; fixable by saying the boiler was returned.
    ``second``: the boiler has its own control back, the circuit it mixes itself does not (W32) —
    set through these setpoints' entities, which a confirmation settles and no others."""
    data: dict[str, str | int | float | None] = {"entry_id": entry_id}
    if second is not None:
        data["second"] = ",".join(second)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{OWED_ISSUE}_{entry_id}",
        is_fixable=True,
        is_persistent=persistent,
        severity=ir.IssueSeverity.ERROR,
        translation_key=OWED_ISSUE if second is None else OWED_SECOND_ISSUE,
        data=data,
    )


class ControlAlarm(StrEnum):
    WRITE_FAILED = "write_failed"
    WRITE_IGNORED = "write_ignored"
    OUTSIDE_CHANGE = "outside_change"
    HAND_BACK_FAILED = "hand_back_failed"
    CONTROL_ERROR = "control_error"
    BOILER_LINK_LOST = "boiler_link_lost"  # the boiler's data lost while control is on (X2)
    CORRECTION_AT_LIMIT = "correction_at_limit"  # the comfort correction at 3 K for hours
    OUTDOOR_SENSOR_SUSPECT = "outdoor_sensor_suspect"  # kept as stuck, or as reading too warm (W40)
    MONITOR_FAILED = "monitor_failed"  # the plugin's own monitor fails for five minutes
    # Control does not hold the boiler where a hand-back stops heating, and a room is near
    # freezing: frost protection rests on the boiler's own (S-57). Information only.
    HANDED_BACK_IN_FROST = "handed_back_in_frost"
    COMMANDS_LOST = "commands_lost"  # three lost commands within a day: information only
    CONFIRMATION_MISSING = "confirmation_missing"  # the read-back unknown for five minutes
    # Decision 3: every zone unknown after the recognition period and the graces, or VT's
    # decision unknown (I12) — nothing can ask for heat. Neither has a reaction.
    NO_ZONE_KNOWN = "no_zone_known"
    VT_DECISION_UNKNOWN = "vt_decision_unknown"
    # X8, the relay path only: the relay out of reach for five minutes (never a hand-back, R6).
    # Every path: no sign the boiler heats for 30 minutes — of the relay on (information, R12);
    # on the water paths, of heating commanded while a zone calls (decision 2 of 0.2.3).
    RELAY_UNREACHABLE = "relay_unreachable"
    BOILER_NOT_RESPONDING = "boiler_not_responding"
    # I28.4: a mixing valve the plugin runs closed for safety — its mixed water above the
    # circuit's maximum by 2 K for a minute, or its sensor lost (unknown, unavailable, stale).
    # Information: the valve closes; the boiler's control goes on.
    MIXED_WATER_TOO_HOT = "mixed_water_too_hot"
    MIXED_SENSOR_LOST = "mixed_sensor_lost"
    # The second stage: the mixed water still too hot one valve run time and a minute after the
    # close — the valve does not close —, or the close cannot be made (W41), or a valve run by
    # position still counts as open so long after it, its mixed water's sensor lost (W60; both
    # ``core.mixing.WaterHold``); the boiler's water is capped at the circuit's maximum.
    MIXING_VALVE_NOT_CLOSING = "mixing_valve_not_closing"
    # W32 (R6.3): the circuit the boiler mixes itself was given back alone
    # (``core.second_circuit.SecondFault``); the rest of control goes on.
    SECOND_CIRCUIT_LOST = "second_circuit_lost"
    # W61 (R11): the guard of open valves keeps heating locked, as a valve, a relay or a circuit's
    # way cannot be read (``core.valve_watch``). Information: the guard itself holds the heating.
    VALVES_NOT_KNOWN = "valves_not_known"
    # W9 (R39, R38a): a valve the plugin held open for the boiler's pump did not close in time, or a
    # late command of the plugin's shut one VT had opened. Information, control on or off.
    VALVE_NOT_CLOSED = "valve_not_closed"


# Alarms that exist on one path only (R15): the relay's on the relay path; the boiler link's and
# the missing confirmation elsewhere — a relay out of reach is "relay unreachable".
RELAY_ONLY_ALARMS = frozenset({ControlAlarm.RELAY_UNREACHABLE})
NOT_FOR_RELAY_ALARMS = frozenset({ControlAlarm.BOILER_LINK_LOST, ControlAlarm.CONFIRMATION_MISSING})
# I28.4: a mixing valve's alarms, only where the options have a mixing valve the plugin runs.
MIXING_ALARMS = frozenset(
    {
        ControlAlarm.MIXED_WATER_TOO_HOT,
        ControlAlarm.MIXED_SENSOR_LOST,
        ControlAlarm.MIXING_VALVE_NOT_CLOSING,
    }
)
_SAFETY_ALARM = {
    SafetyCause.TOO_HOT.value: ControlAlarm.MIXED_WATER_TOO_HOT,
    SafetyCause.SENSOR_LOST.value: ControlAlarm.MIXED_SENSOR_LOST,
    VALVE_NOT_CLOSING: ControlAlarm.MIXING_VALVE_NOT_CLOSING,
}


def control_alarms_for(
    options: ControlOptions, *, holds_valves: bool = False
) -> tuple[ControlAlarm, ...]:
    """The control alarms an installation's path has (R15), a mixing valve's where it has one
    (I28.4), that of a circuit the boiler mixes itself likewise (W32), the lock's where the
    guard of open valves is on (W61), and that of a valve held open where one may be, or one of an
    earlier run is still to close (``holds_valves``, W9)."""
    relay = options.write_path is WritePath.RELAY
    left_out = NOT_FOR_RELAY_ALARMS if relay else RELAY_ONLY_ALARMS
    if not options.loop.control.mixing:
        left_out = left_out | MIXING_ALARMS
    if options.second is None:
        left_out = left_out | {ControlAlarm.SECOND_CIRCUIT_LOST}
    guard = options.loop.control.valve_guard
    if guard is None or not guard.on:
        left_out = left_out | {ControlAlarm.VALVES_NOT_KNOWN}
    if not holds_valves:
        left_out = left_out | {ControlAlarm.VALVE_NOT_CLOSED}
    return tuple(alarm for alarm in ControlAlarm if alarm not in left_out)


# ``None``: the event raises no alarm — the boiler's own lowest water is information (W32, Q2).
_EVENT_ALARM: Mapping[GuardEvent, ControlAlarm | None] = {
    GuardEvent.IGNORED: ControlAlarm.WRITE_IGNORED,
    GuardEvent.OUTSIDE_CHANGE: ControlAlarm.OUTSIDE_CHANGE,
    GuardEvent.LOWEST_WATER_FOUND: None,
    GuardEvent.PROBE_NOT_FOLLOWED: ControlAlarm.OUTSIDE_CHANGE,
}
# Decision 7: the alarms that latch control — another controller (the plugin steps aside), and a
# write the boiler ignores where the user chose to hand back for it and a thermostat or the
# boiler's own control takes over (``ControlOptions.reaction`` decides). The other allow-listed
# alarms hand back without a latch: an internal error and the monitor failing as blockers, the
# lost link through its own rule; heating off ignored from the start latches in the loop. Every
# other alarm informs.
_LATCHING = (ControlAlarm.OUTSIDE_CHANGE, ControlAlarm.WRITE_IGNORED)
# Alarms kept across a restart: they explain a latch that survives it.
_KEPT_ALARMS = frozenset({ControlAlarm.OUTSIDE_CHANGE, ControlAlarm.CONTROL_ERROR})
# What a hand-back owed through the route the boiler was taken with stores in place of the
# unit's own (``ControlUnit._earlier``): the hold, the options it goes through, the debt and
# what its release is judged against.
_EARLIER_DEBT = (
    "controlling",
    "taken_with",
    "hand_back_pending",
    "release_from",
    "release_baseline",
    "probe_held",
    "taken_by_other",
)


# Blockers that pass on their own; control switched on waits for them instead of refusing — the
# control store that cannot be written (PB-16) too, once it has written for a while again, and a
# hand-back owed through the route the boiler was taken with, once it is confirmed.
TRANSIENT_BLOCKERS = frozenset(
    {
        "ha_starting",
        "vt_central_boiler_unknown",
        "monitor_failed",
        "control_state_not_saved",
        EARLIER_ROUTE,
    }
)
# Blockers the change of the user's wish itself clears.
CLEARED_BY_SWITCHING = frozenset({"control_error"})
# Latches that switching control off and on clears (answer O; decisions 4 and 6 of 0.2.3):
# switching on is refused, with their text, only while control is on — with control off, on is
# the second half of "off and on", and the next off and on clears the latch as for any other.
CLEARED_BY_OFF_AND_ON = frozenset(
    {"heating_off_ignored", "heating_on_ignored", "relay_off_not_taken"}
)


def entry_config_of(options: Mapping[str, Any]) -> EntryConfig | None:
    """O1 (I17.3): the configuration these entry options give, as the run they start would read
    it; ``None`` where they cannot be read."""
    try:
        return EntryConfig.from_options(options)
    except AttributeError, KeyError, TypeError, ValueError:
        return None


@dataclass(frozen=True, slots=True)
class ControlStatus:
    """What the entities show about control."""

    configured: bool
    enabled: bool = False
    blockers: tuple[str, ...] = ()
    mode: ControlMode = ControlMode.DISABLED
    reasons: tuple[str, ...] = ()
    requested: float | None = None  # the setpoint last written
    target: float | None = None  # the decided setpoint before the ramp
    heating_on: bool | None = None  # heating on/off last commanded
    read_back: float | None = None  # what the device reports back for the setpoint
    setpoint_check: str | None = None  # a Confirmation value, or "confirmed_by_gateway"
    heating_check: str | None = None  # the same for heating on/off
    last_change_at: float | None = None  # last write of a new value (keep-alives aside)
    hand_back_at: float | None = None
    alarms: frozenset[ControlAlarm] = frozenset()
    latched_by: tuple[str, ...] = ()  # the alarms that latched control, while it stays latched
    unknown_zones: tuple[str, ...] = ()  # zones whose state is not known now
    # The rooms whose temperature judges nothing of the curve now (I12, decision 8): VT's safety
    # mode, their thermometer unavailable, or no measurement since the plugin started.
    room_sensor_lost_zones: tuple[str, ...] = ()
    writes_stopped: bool = False  # another controller has the boiler: nothing is written
    hand_back_check: str | None = None  # where the last hand-back stands (HandBackConfirmation)
    monitor_failed_since: float | None = None  # the monitor's current run of failed refreshes
    frost_protection_by: str | None = None  # who keeps frost protection now (FrostProtection)
    ignored_targets: tuple[str, ...] = ()  # targets ignored from the start ("write ignored")
    unconfirmed_targets: tuple[str, ...] = ()  # targets whose confirmation is missing
    correction: float = 0.0  # the comfort correction now, K (P-38)
    # The outdoor temperature the water was decided with, as the curve reads it (I10.3c), °C.
    curve_outdoor: float | None = None
    # I12.22: the outdoor mean behind it, the last reading, where that came from, and the mean's
    # time constant in hours (3, or 12 with underfloor heating, I13.8).
    outdoor_mean: float | None = None
    outdoor_now: float | None = None
    outdoor_source: str | None = None
    outdoor_mean_hours: float | None = None
    # I15.2: the outdoor temperature the curve would use now, whether control decides or not —
    # followed at every step, control off too — for the Boiler page's "where we are" while
    # control does not set the water, °C.
    outdoor_effective: float | None = None
    # W40: why the outdoor sensor is left out ("stuck", "warm"; ``None``: it is not) and since
    # when, for its alarm's attributes.
    outdoor_left_out: str | None = None
    outdoor_left_out_since: float | None = None
    activation_at: float | None = None  # when VT's central boiler's activation delay ends
    # X8, the relay path (R15): the relay as seen ("on", "off", "other", "unreachable"), where
    # the command stands with it (``core.relay.RelayCheck``), whether the boiler shows it heats
    # (``core.relay.HeatEvidence``), and what control cannot confirm: "controlled without
    # confirmation" (a relay that reports no state), "without heat confirmation" (no proof).
    relay_state: str | None = None
    relay_check: str | None = None
    boiler_heats: str | None = None
    confirmation: str | None = None
    # Decision 7 (Y1): an allow-listed alarm active while control is switched on keeps it from
    # writing — after the allow-list only the lost boiler link can; and the alarms that cannot
    # be judged now, their hold over (S-16): shown unknown.
    blocked_by: tuple[str, ...] = ()
    unknown_alarms: frozenset[ControlAlarm] = frozenset()
    # Whether the boiler is called for heat and why not (the user's decisions of 2026-10-14;
    # ``core.boiler_call``), and the rooms that call — ``None`` with no zone known — and the
    # circuits they are on (I12.12).
    boiler_called: bool | None = None
    call_reason: str | None = CallReason.NOT_CONTROLLING.value
    demand_count: int | None = None
    calling_zones: tuple[str, ...] = ()
    calling_circuits: tuple[str, ...] = ()
    # W31.2 (D2 b): per circuit of ``calling_circuits``, in its order, the kinds of what the
    # calling rooms on it heat, sorted, each once — "floor", "radiator", or "unknown" for a room
    # on more than one circuit. Shown only: nothing in control reads it.
    calling_emitters: tuple[tuple[str, tuple[str, ...]], ...] = ()
    # I12.9: whether the boiler gives the rooms no heat now, and why (``core.boiler_call``).
    no_heat: NoHeat = NO_HEAT_UNKNOWN
    # W64 (R8): whether the boiler's own pauses count in it yet (``core.boiler_pause``); ``None``
    # while the user has not switched that on, and while control is off. Shown only: nothing in
    # control reads it.
    boiler_pauses: str | None = None
    # I28.5: each circuit behind a mixing valve the plugin runs (``MixingDrives.status``).
    mixing: tuple[Mapping[str, Any], ...] = ()
    # W32 (R6.3): the circuit the boiler mixes itself (``SecondDrive.status``); ``None`` without.
    second_circuit: Mapping[str, Any] | None = None
    # W32 (R8): whose water the boiler gives now (``ControlDecision.water_source``); ``None`` too
    # while another controller has the boiler: nothing is written, so the water is not control's.
    # Shown only: nothing in control reads it.
    water_source: WaterSource | None = None
    # W32 (Q2): a probe of the setpoint runs — its phase (``core.probe.ProbePhase``) and the
    # warmer value it asked for, °C —, and the boiler's own lowest water while the read-back
    # shows it, °C. ``None``: none now, or another controller has the boiler.
    setpoint_probe: str | None = None
    setpoint_probe_value: float | None = None
    boiler_lowest_water: float | None = None
    # W33: the outdoor cut-off as the last step followed it (``core.outdoor_cutoff``) — its
    # status, since when, the threshold and band acted on, the value read, its source and when
    # that source last reported; followed control on or off, so while control is off, handed
    # back or latched it says what it would hold. ``None`` before the first step. Never stored
    # (W33-D7).
    cutoff: CutoffState | None = None
    # W33: control holds central heating off by the cut-off now — it holds, and control decides
    # the boiler's heating this step: not off, handed back, latched or blocked, not stepped
    # aside for another controller, not in the recognition period, not stopped by the boiler's
    # own fault. The binary sensor "Outdoor cut-off" and the history's ``outdoor_cutoff``
    # series (W33-D14) read it.
    cutoff_holds: bool = False
    # W61: the guard of open valves as the last step followed it (``core.valve_guard``), control on
    # or off; ``None`` before the first step and after a failed one. Then what the binary sensor
    # "Heating held" shows: which of the plugin's holds keeps the rooms' heat back (``None``: none,
    # or control does not set the heating), whether that is known — not before the first step,
    # after a failed one, nor while control waits for data —, and whether VT's call would heat the
    # rooms now.
    guard: ValveGuardState | None = None
    held: HeldReason | None = None
    held_known: bool = False
    may_start: bool | None = None
    # W61: whether anyone wanted heat a hold would keep back (``ControlDecision.heat_wanted``), for
    # the history's ``held`` series; ``None`` while ``held_known`` is false.
    heat_wanted: bool | None = None
    # W61 (R11): what the lock's alarm names, while it is on.
    lock: LockCause | None = None
    # W4: when the least pause after heating ends, while it runs and control sets the heating;
    # ``None``: no pause. Nothing starts until then, though ``held`` ends one of VT's activation
    # delays earlier (R13). And the step as without the pause, for the history's ``held`` series.
    pause_until: float | None = None
    without_pause: WithoutPause | None = None
    # W9: the valves held open for the boiler's pump and those being closed, as the valve writer
    # has them (``ValveWriter.shown``), control on or off.
    held_valves: HeldShown = field(default_factory=HeldShown)

    @property
    def confirmed_setpoint(self) -> float | None:
        """The setpoint as the device confirms it; unknown otherwise, never the requested one."""
        return self.read_back if self.setpoint_check in _SHOWN_CONFIRMED else None


@dataclass
class _Target:
    """One target of an owed hand-back, and what its read-back has shown so far."""

    check: HandBackCheck
    # When its parts were last written: a held target alarms a step later; a timeout target,
    # never written again for the same debt, is judged from the device's timeout after it.
    sent_at: float
    released: bool = False  # it shows the hand-back (a value target: seen once counts)
    taken: bool = False  # another controller holds it: done, and not written again
    seen: bool = False  # a two-valued target read back in its hand-back state once
    lost: bool = False  # it left that state with a trace of an outage: written again at once
    third: bool = False  # a held target shows a third value: its retry write is held back
    watch: ForeignWatch | None = None  # that value at the retry checks
    # When this debt's hand-back write to it last got through (``None`` before): a held value
    # target's third value is judged only after it (F7).
    delivered_at: float | None = None

    @property
    def done(self) -> bool:
        return self.released or self.taken


@dataclass(frozen=True, slots=True)
class LockTold:
    """W61 (R11): the lock's alarm in words, for its issue, its event and its sensor: the names of
    the rooms, the valves and relays, and the circuits; the sum of the openings and the one a start
    needs, whole percent; whether a room is near freezing; and whether it is only about rooms that
    never tell an opening, so nothing of theirs is broken (``_never_told``)."""

    rooms: tuple[str, ...] = ()
    valves: tuple[str, ...] = ()
    circuits: tuple[str, ...] = ()
    sum_pct: int | None = None
    limit_pct: int | None = None
    frost: bool = False
    never_told: bool = False

    @property
    def issue_key(self) -> str:
        """The text of its repair."""
        if self.never_told:
            return VALVES_NEVER_TOLD_FROST if self.frost else VALVES_NEVER_TOLD
        return VALVES_NOT_KNOWN_FROST if self.frost else VALVES_NOT_KNOWN_ISSUE


def not_closed(shown: HeldShown) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """W9 (R39, R38a): the valves that did not close in time, and those a late command of the
    plugin's shut after VT had opened them; each after its room."""
    return [(v.room_id, v.valve) for v in shown.valves if v.stuck], list(shown.shut_by_us)


def _never_told(
    cause: LockCause, openings: Sequence[GuardRoom], zones: Sequence[ZoneState], *, before: bool
) -> bool:
    """W61 (R11): the lock names only rooms that VT gives no valve or relay of: no device and no
    circuit that cannot be read. A room VT has not started may have one that is dead, so it does
    not count; once told so (``before``), VT's reload, its rooms not started for a while, changes
    nothing."""
    if cause.devices or cause.circuits or not cause.rooms:
        return False
    telling = {room.room_id for room in openings if room.tells}
    started = {zone.zone_id for zone in zones if zone.started}
    return all(room not in telling and (before or room in started) for room in cause.rooms)


def _whole(value: float | None) -> int | None:
    """The limit a start needs as it is told, whole percent; none for no finite number. The sum
    beside it goes by ``core.valve_guard.shown_sum``."""
    return None if value is None or not math.isfinite(value) else round(value)


@dataclass
class _Session:
    """One control session: from switching control on to switching it off."""

    loop: LoopState = field(default_factory=LoopState)
    alarms: set[ControlAlarm] = field(default_factory=set)
    failed: bool = False
    failing: set[str] = field(default_factory=set)  # writes whose last attempt failed


type WriterFactory = Callable[[HomeAssistant, ControlOptions], Writer]


class ControlUnit:
    """Control for one installation; writes nothing until configured, allowed and switched on.

    ``raw``: the control options as stored; kept with the state while the boiler may hold a value
    of ours, so a later start can hand back through what took the boiler even if the options
    changed. ``hand_back_only``: built from such stored options after control left the options;
    it never controls, only makes the owed hand-back, shown as a repair issue. A unit that
    controls builds such a unit itself where the last run left a hand-back owed through another
    route than its options give (``_earlier``): it makes that hand-back, and the unit takes the
    boiler only once it is done.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: SmartBoilerCoordinator,
        options: ControlOptions,
        writer_factory: WriterFactory = make_writer,
        raw: Mapping[str, Any] | None = None,
        hand_back_only: bool = False,
    ) -> None:
        self._hass = hass
        self._coordinator = coordinator
        self.options = options
        # I28.4: the mixing valves the plugin runs — none for a unit that only hands back.
        self._mixing = MixingDrives(
            hass,
            () if hand_back_only else options.mixing,
            options.loop.control.mixing,
            lambda: coordinator.max_age(Signal.FLOW),
        )
        # W32 (R6.3): the circuit the boiler mixes itself — none for a unit that only hands back,
        # which hands back what the last run held of it through the entities stored with it.
        self._second = SecondDrive(
            hass,
            options,
            settings_key(coordinator.options),
            lambda now: coordinator.draw_now(coordinator.transport.snapshot(now)),
            active=not hand_back_only,
        )
        self._second_stored: dict[str, Any] = {}  # what the last save had of it
        # Whether its hand-back is told as owed; ``None`` while what the last run left of it is
        # not judged yet, and the issue of that run's stop stays as it was.
        self._second_owed: bool | None = False
        self._second_owed_since: float | None = None
        self._second_debts: tuple[str, ...] = ()  # ... and what the notice speaks of
        self._raw = dict(raw or {})
        self.hand_back_only = hand_back_only
        self._writer_factory = writer_factory
        # A hand-back the last run left owed through another route than these options give —
        # the connection, the write path or its targets changed since the boiler was taken —
        # made by a unit built from the options it was taken with, which this unit runs: its
        # steps, its stop, its stored debt. ``_for_another``: this unit is such a one.
        self._earlier: ControlUnit | None = None
        self._for_another = False
        # The options the boiler was taken with could not be read while a hand-back was owed:
        # it went through these options, and the owed hand-back's issue stays until the user
        # confirms the boiler runs on its own — it may be held where it was taken. Stored.
        self._route_unknown = False
        self._writer: Writer | None = None
        self.enabled = False
        self._session = _Session()
        self._status = ControlStatus(
            options.configured, frost_protection_by=self._frost_protection_shown()
        )
        self._published: ControlStatus | None = None
        self._last_change_at: float | None = None
        self._hand_back_at: float | None = None
        # A hand-back is owed: it failed, or it has not been confirmed yet. Retried until it is.
        self._hand_back_pending = False
        self._hand_back_failed = False  # shown as an alarm: an attempt failed or went unconfirmed
        # Hand-back attempts that did not get through, counted so the switch can tell the user
        # when switching off could not hand back (PB-39).
        self._attempts_failed = 0
        # The targets of the owed hand-back, each with what its read-back has shown (V5).
        self._targets: dict[str, _Target] = {}
        # What a release is judged against, kept and stored while its hand-back is owed — the
        # session and its last command may be gone: the setpoint the plugin last wrote, and the
        # read-back from before the session (a timeout releases back to it).
        self._release_from: float | None = None
        self._follow_after_decision = False  # PB-31: the owed hand-back's follow waits
        # PB-30: a setpoint written in this run — a polled read-back may lag behind it, so a
        # value away from ours shows a release only once reported after the hand-back's command.
        # None written in this run (an owed hand-back carried over a restart): the read-back,
        # reported since, cannot lag behind a write, and its steady value counts (R7).
        self._wrote_setpoint = False
        self._release_baseline: float | None = None
        self._baseline: float | None = None  # this session's, noted before a step may reset it
        # W32 (Q2): a probe's value the boiler may still hold, which a release must leave too —
        # the owed hand-back's, stored with it, and the one the step before a hand-back had.
        self._release_probe: float | None = None
        self._probe_noted: float | None = None
        self._lowest_water_issue: float | None = None  # the value its repair issue shows
        self._outdoor_hours: float | None = None  # the curve's outdoor mean, in hours (I12.22)
        # Targets another controller holds after the hand-back: done, never written again.
        self._taken_targets: set[str] = set()
        self._taken_issue = False  # its repair issue is up
        self._attempt_whole = False  # the last attempt's every write went out
        self._hand_back_shown: str | None = None  # where the last hand-back stands, as shown
        self._outages: dict[str, float] = {}  # when each entity was last seen unavailable
        # I19.10: when a step first saw each write target without a state, Home Assistant
        # running; and when this unit first saw Home Assistant running.
        self._missing_since: dict[str, float] = {}
        self._running_seen: float | None = None
        self._dhw_seen_at: float | None = None  # when hot water last ran
        self._dhw_run_since: float | None = None  # W58: since when, short gaps bridged
        self._checks_unsub: CALLBACK_TYPE | None = None
        self._checks_seen: asyncio.Event | None = None  # a stop waits on it for a late report
        # The start grace: the debt the last run left, and when this unit was built.
        self._carried_debt = False
        self._grace_from = dt_util.utcnow().timestamp()
        # The boiler may hold a value of ours: set before every write attempt and stored at once,
        # cleared only by a confirmed hand-back. After a crash it makes the next start hand back.
        self._holding = False
        self._hand_back_retry_at = 0.0
        self._hand_back_tried_at: float | None = None  # the step of the last attempt (L1)
        self._restored = False  # the user's wish is known: restored by the switch, or timed out
        # The wish as the last run stored it: ``None`` when none was stored (the first start of
        # 0.2.2). Stored as it is until the switch restores it.
        self._stored_enabled: bool | None = None
        # The user's wish for the next run, from the settings saved with other changes: the
        # reload's run takes it, this one does not act on it (I11.1).
        self._next_wish: bool | None = None
        # The last command given to the boiler, and the one last stored at once (V3).
        self._last_command: LastCommand | None = None
        self._command_stored: LastCommand | None = None
        self._started_at = dt_util.utcnow().timestamp()
        self._lock = asyncio.Lock()
        self._tick_waiting = False
        self._listeners: list[Callable[[], None]] = []
        self._listeners_failing: set[Callable[[], None]] = set()
        # PB-40: each kind of write warned of as failing — since when it has worked again
        # (``None``: still failing); dropped once it has worked for ``WRITE_RECOVERED_S``.
        self._write_warned: dict[str, float | None] = {}
        self._unsubs: list[CALLBACK_TYPE] = []
        self._stop_unsub: CALLBACK_TYPE | None = None
        self._stopped = False
        self._stopping = False
        self._step_task: asyncio.Task[None] | None = None  # the step running now, if any
        self._hand_back_logged = False
        self._step_failing = False  # the control step failed: logged once, its end once
        # The monitor's issue is up for a hand-back it caused: when its failures began. It
        # becomes the information note once control holds the boiler again (answer I).
        self._monitor_issue_since: float | None = None
        # S-10: a blocker ended a session that held the boiler where a hand-back stops heating.
        # Kept, and stored, until control controls again or the user switches it off; its
        # repair issue follows once a blocker has held for ``STOPPED_HEATING_S``.
        self._stopped_by_blocker = False
        self._blocked_since: float | None = None  # the current run of blockers that count
        self._stopped_heating_issue = False  # the issue is up
        # S-57: the alarm "handed back in frost"; kept across sessions for its hysteresis.
        # ``None``: it cannot be judged, its hour's hold over (S-16, Y1).
        self._frost_alarm: bool | None = False
        # X1: the restart indicator's last restart seen (a trace of an outage), which targets
        # were unavailable at the last step, and the external-control switch's watch.
        self._restart_at: float | None = None
        self._restart_value: float | None = None
        # I22.19: the interface's restarts the indicator showed — the last one, and those
        # waiting for control's commands to go out again, for the journal.
        self._restarts = RestartWatch()
        self._restart_count_failing = False  # W29: the count failed: logged once, its end once
        self._targets_down: dict[str, bool] = {}
        self._external_seen_on = False
        self._external_renew = False
        self._external_returned = False
        # Decision 3: the last command given again at once after a restart, pending until a
        # write of it goes through or the owed hand-back takes its place; the options the boiler
        # was taken with, as the last run stored them; and whether the boiler link has reported
        # since the start (a restore waits for it without declaring a loss, X2).
        self._restore_command: BoilerCommand | None = None
        self._restore_rooms: bool | None = None  # W61: whether it heated the rooms
        # W4: when the last run turned heating off, where its store says so: the rest of the least
        # pause is waited for, whether or not its command is given again.
        self._restore_stop: float | None = None
        self._restore_pending = False
        self._taken_with: object = None
        self._taken_as_now = False  # those options are this unit's, both read as migrated
        self._link_seen = False
        # I12: VT's activation delay as its event announced it — when, and how long — until the
        # helper turns on, the event says the boiler's state, or it has passed; the entity VT's
        # commands switch instead of the helper, named by the repair issue while it is up.
        self._vt_delay: tuple[float, float] | None = None
        self._vt_command_issue: str | None = None
        # Z4-10: since when control, switched on, has waited for the gateway's read-back, and
        # whether its repair issue is up.
        self._read_back_wait_since: float | None = None
        self._read_back_issue = False
        # W40: the outdoor sensor's rejection kept, stored with the control state; the sensor and
        # the weather entity it is judged by; and the last analysis whose verdict it took — each
        # is taken once, at the first step that sees it.
        self._outdoor_rejection = NOT_REJECTED
        self._outdoor_judged_by: tuple[str | None, str | None] = (
            coordinator.config.signals.get(Signal.OUTDOOR),
            coordinator.config.weather,
        )
        self._outdoor_analysis: object = None
        # I14.11: since when both outdoor readings are missing, and the stand-in (with the hold's
        # end, and why the sensor is left out where it is) the outdoor-lost repair issue tells
        # of, while it is up.
        self._outdoor_missing_since: float | None = None
        self._outdoor_lost_issue: tuple[OutdoorSource | None, str | None, str | None] = (
            None,
            None,
            None,
        )
        # Z4-11: whether the issue of a command ignored from the start, with nothing else heating
        # the house, is up.
        self._ignored_issue = False
        # Z4R2-03: whether the issue of a setpoint the boiler does not show is up; and since when
        # the external-control switch, turned on, has not been seen on.
        self._not_shown_issue = False
        self._external_unseen_since: float | None = None
        # The rooms the "curve too low" issue names, and its text's key.
        self._curve_issue_shown: tuple[tuple[str, ...], str] = ((), "")
        # X8, the relay: whether its last change carried one of the plugin's own write contexts,
        # and whether it has shown a state since the unit started (its first report after a
        # start finds a lost command, answer C); the proof that the boiler heats (R12); and the
        # relay's repair issues up now.
        self._relay_ours = False
        self._relay_reported = False
        # Z4R2-01: when the relay last switched between on and off itself or by a command, as
        # Home Assistant showed it — a return from unavailable or unknown is not such a switch.
        self._relay_flipped_at: float | None = None
        # PB-44: the relay's changes through unavailable, unknown or missing, counted, and the
        # count the last step saw — a return within reach since then is passed on, so a relay
        # that reports no state gets its command at once.
        self._relay_outages = 0
        self._relay_outages_seen = 0
        self._restore_gave_way = False  # R11: this step's restore gave way, the relay not there
        self._proof = ProofState()
        # Decision 2 of 0.2.3 (SB-01): "no sign the boiler heats" on the water paths — its count,
        # and whether its repair issue is up.
        self._heat_sign = HeatSignState()
        self._heat_sign_issue = False
        self._boiler_pause = PauseState()  # W64: the boiler's own pause, on every path
        self._relay_unreachable_issue: tuple[str, str] | None = None
        self._relay_ignored_issue: tuple[str, str] | None = None
        self._relay_not_taking_issue: tuple[str, str] | None = None
        self._rests_off_issue: tuple[str, str] | None = None
        # PB-15: whether this run's control has held the relay; the rest-state notice only
        # follows a hand-back of control's own, not a relay control never took.
        self._relay_held = False
        self._relay_timer_issue: tuple[str, str] | None = None
        # Y1, boiler protection: since when each mapped fault signal has counted, on the control
        # clock; the stop follows once one has counted for five minutes.
        self._fault_since: dict[Signal, float | None] = {}
        self._fault_stopped = False  # the fault stop holds (SB-31)
        # I26.2: the hold of VT's "off" in force, stored with the control state; and whether this
        # run has worked it out yet (at the start, then once a day).
        self._off_hold = OffHold()
        self._off_hold_seen = False
        # I28.4: the circuits whose mixing drive held its entity at the last step.
        self._mixing_held: frozenset[str] = frozenset()
        # W41: by circuit, since when its controller cannot close, and the lowest its issue shows.
        self._mixing_range_since: dict[str, float] = {}
        self._mixing_range_shown: dict[str, float] = {}
        # W32: the reason its issue names, and its text.
        self._second_lost_shown: tuple[SecondFault, str] | None = None
        self._off_hold_failed_at: float | None = None  # a working-out that failed: tried a day on
        # Y1 (S-16): when the alarm "handed back in frost" was last judged — it holds its state
        # for an hour without a watched room known, then shows unknown.
        self._frost_known_at: float | None = None
        # Y1, decision 7: the hand-back issues up now (``HAND_BACK_LINK``, ``HAND_BACK_ERROR``),
        # and what another controller showed when the plugin stepped aside — the target and the
        # value seen, stored with the latch and named in its issue.
        self._hand_back_issues: set[str] = set()
        self._step_aside_seen: dict[str, str] | None = None
        # PB-14: the last run stored that the lost link's issue was up: raised again at the
        # start while the wish is on (Home Assistant brings it back inactive after a restart).
        self._link_issue_stored = False
        # PB-16: while control is held off for the control store, when the store is written
        # again, and whether the repair issue saying so is up; the hold — the failures seen so
        # far, and since when the store has written without one.
        self._store_retry_at: float | None = None
        self._store_issue = False
        self._store_held = False
        self._store_failures_seen = 0
        self._store_working_since: float | None = None
        # I23.5: the last setpoint write that went through — (the step's wall time, the
        # monotonic clock just before the write was sent, the value) —, the guards'
        # ``written_at`` counting failed attempts too; Home Assistant's shutdown job has begun
        # for this unit (an unload's stop after it never carries); and what this unit's stop
        # carried through a settings save, for the next run (``None``: it handed back, or it did
        # not stop yet).
        self._setpoint_through: tuple[float, float, float] | None = None
        self._shutdown_begun = False
        self.carried: ReloadCarry | None = None
        # I23.5 (R3.2, R3.3): the carry this unit's restore was taken up by, (``t0``, window) on
        # the monotonic clock, while the restore is pending; past its window today's rules after
        # a restart apply.
        self._restore_carry: tuple[float, float] | None = None
        # I23.5 (R3.5): the hand-back the last run skipped at a settings save, made whole on
        # every path while the carry is fresh — the lowest included —, with its (``t0``, window).
        self._carried_whole = False
        self._carry_clock: tuple[float, float] | None = None
        # W61 (R11): what is told of the guard of open valves, nothing of it stored: the lock's
        # alarm, its words while it is on; since when each valve or relay cannot be read; the
        # rooms' hours held, and when the guard, or VT's delay after it, last held; and what the
        # warnings' issues name while they are up.
        self._lock_watch = LockWatch()
        self._lock_told: LockTold | None = None
        self._openings_lost: dict[str, float] = {}
        self._lifted = False  # W67: whether rooms near freezing lifted the limits at the last step
        self._long_hold = LongHold()
        self._hold_seen_at: float | None = None
        # R20: when the gap of "Gives no heat" last went on by itself (``_follow_gap``).
        self._gap_seen_at: float | None = None
        self._guard_issues: dict[str, tuple[str, dict[str, str]]] = {}
        # The rooms' valves and relays, and whether VT would call (R18), as the last step read them.
        self._openings: tuple[GuardRoom, ...] = ()
        self._vt_would_call: bool | None = None
        # W9: the same with each room's way, as the last step followed them, by room and circuit
        # (``None``: no step yet, the last one failed, or nothing to hold or close); whether the
        # pump's signal is believed (``_house_seen``); what the valve writer then held, as last
        # read; and whether it could not be told.
        self._valves_followed: dict[tuple[str, str | None], GuardRoom] | None = None
        self._pump_seen = PauseState()
        self._valves_held = HeldShown()
        self._valves_untold = False

    # --- status, listeners, storage -----------------------------------------------------

    @property
    def _system(self) -> str:
        """Home Assistant's temperature unit, °C or °F, for the messages (I14.13)."""
        return system_unit(self._hass.config.units.temperature_unit)

    @property
    def hand_back_owed(self) -> bool:
        """A hand-back has not got through, or has not been confirmed, yet — this unit's, or
        the one owed through the route the boiler was taken with."""
        earlier = self._earlier
        return self._hand_back_pending or (earlier is not None and earlier.hand_back_owed)

    @property
    def holding(self) -> bool:
        """The boiler may hold a value control wrote: its hand-back is still to come."""
        earlier = self._earlier
        return self._holding or (earlier is not None and earlier.holding)

    def _earlier_owes(self) -> bool:
        """A hand-back is owed through the route the boiler was taken with: control waits."""
        earlier = self._earlier
        return earlier is not None and (earlier._holding or earlier._hand_back_pending)

    @property
    def controlling(self) -> bool:
        """The session holds the boiler: the plugin sets the water now."""
        return self._session.loop.control.controlling

    @property
    def sets_heating(self) -> bool:
        """Control sets the boiler's heating since the last step: not switched off, handed back,
        stopped by an alarm or by a step that failed, nor beside another controller."""
        status = self._status
        return (
            not self.hand_back_only
            and self.controlling
            and not status.writes_stopped
            and status.mode
            not in (ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK)
        )

    @property
    def stopping(self) -> bool:
        """The unit is stopping or stopped (unload, reload, Home Assistant stopping): its
        entities are unavailable from then on, and only then (P-02)."""
        return self._stopping or self._stopped

    @property
    def carried_through_save(self) -> bool:
        """I23.5: this unit's stop carried control through a settings save instead of handing
        back — the journal says so in place of the hand-back."""
        return self.carried is not None

    @property
    def shutdown_begun(self) -> bool:
        """I23.5: Home Assistant's shutdown job has begun for this unit — Home Assistant stops,
        though its state still reads "running" while its shutdown jobs run."""
        return self._shutdown_begun

    @property
    def status(self) -> ControlStatus:
        return self._status

    @property
    def allowed_services(self) -> frozenset[tuple[str, str]]:
        """Every service control may call, derived from the configuration alone — the mixing
        valves' drives among them (I28.4), and the circuit the boiler mixes itself (W32)."""
        return frozenset(
            writer_services(self.options)
            | drive_services(self.options.mixing)
            | second_services(self.options.second)
        )

    @property
    def stored_wish(self) -> bool | None:
        """The user's on/off wish as the last run stored it; ``None`` when none was stored."""
        return self._stored_enabled

    def named_entities(self) -> dict[str, tuple[str, ...]]:
        """The entities the options this unit runs with name — for a unit that only hands back,
        the options the boiler was taken with — each with its fields (P-19)."""
        found: dict[str, list[str]] = {}

        def note(key: str, entity: str) -> str:
            found.setdefault(entity, []).append(f"control.{key}")
            return entity

        map_control_entities(self._raw, note)
        named = {entity: tuple(fields) for entity, fields in found.items()}
        if self._earlier is not None:
            # The options the boiler was taken with, while their hand-back is to be made.
            for entity, fields in self._earlier.named_entities().items():
                named.setdefault(entity, fields)
        # W32: those an earlier hold of the circuit the boiler mixes itself is handed back through.
        for entity, fields in self._second.named_entities().items():
            named.setdefault(entity, fields)
        return named

    def rename_entity(self, old: str, new: str) -> bool:
        """P-19: Home Assistant renamed an entity: what this unit keeps for it follows — the
        options the boiler was taken with (stored with the control state), a target another
        controller holds, a mixing valve's drive, so that the save's own hand-back goes to the
        new name (W42), and the two entities a kept outdoor rejection was judged by (W40: the
        same sensor under another name stays left out). Whether anything changed; the options
        themselves are saved by the caller, which reloads."""
        raw = rename_in_control(self._raw, old, new)
        taken = {new if target == old else target for target in self._taken_targets}
        changed = raw != self._raw or taken != self._taken_targets
        changed = self._mixing.rename_entity(old, new) or changed
        changed = self._second.rename_entity(old, new) or changed
        sensor, weather = self._outdoor_judged_by
        if old in (sensor, weather):
            self._outdoor_judged_by = (
                new if sensor == old else sensor,
                new if weather == old else weather,
            )
            changed = changed or self._outdoor_rejection.kept
        self._raw = raw
        self._taken_targets = taken
        if isinstance(self._taken_with, Mapping):
            self._taken_with = rename_in_control(self._taken_with, old, new)
        if self._earlier is not None:
            changed = self._earlier.rename_entity(old, new) or changed
        return changed

    def forget_left_valve(self, entity: str) -> bool:
        """W42: the user confirmed the notice of a mixing valve left held: its stored holds leave
        this unit's state, so no later save brings them back. Whether one did; the caller saves."""
        return self._mixing.forget_left(entity)

    def async_add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(update)

        def remove() -> None:
            if update in self._listeners:
                self._listeners.remove(update)

        return remove

    def _notify(self) -> None:
        if self._status == self._published:
            return
        before, self._published = self._published, self._status
        self._fire_boiler_call(before, self._status)
        for update in list(self._listeners):
            # PB-38: one entity failing to write its state does not stop the others, nor the
            # history recorder; logged once until it works again.
            try:
                update()
            except Exception:
                count_failed(self._hass, "control_listeners")
                if update in self._listeners_failing:
                    _LOGGER.debug("A control listener failed again")
                else:
                    self._listeners_failing.add(update)
                    _LOGGER.exception("A control listener failed; the others still update")
            else:
                self._listeners_failing.discard(update)

    def stored(self) -> dict[str, Any]:
        """What must survive a restart: whether the boiler may hold a value of ours, latches, a
        hand-back still to be done, the user's wish, the last command, and a blocker that stopped
        heating (S-10)."""
        session = self._session
        owed = self._holding or self._hand_back_pending
        if self.hand_back_only:
            enabled: bool | None = False  # control is not in the options: it is off
        elif self._next_wish is not None:
            enabled = self._next_wish  # for the run after the reload (I11.1)
        elif self._restored:
            enabled = self.enabled
        else:
            enabled = self._stored_enabled  # kept until the switch restores it
        # Control not in the options has no command to give again.
        command = None if self.hand_back_only else self._last_command
        # The options the boiler was taken with: for the owed hand-back, and for a last command
        # to be given again only through the same options (decision 3).
        kept = owed or command is not None or self._second.unsettled
        state: dict[str, Any] = {
            "enabled": enabled,
            "last_command": None if command is None else command.as_dict(),
            "controlling": self._holding,
            "taken_with": dict(self._raw) if kept and self._raw else None,
            "latched": session.loop.control.latched,
            "latched_by": list(session.loop.control.latched_by),
            # What another controller showed when the plugin stepped aside: its latch issue
            # names it again after a restart (Y1).
            "step_aside_seen": (
                dict(self._step_aside_seen)
                if self._step_aside_seen is not None and session.loop.control.latched
                else None
            ),
            # The one rewrite after an outside change: within a day of it, no more are made.
            "rewritten_at": session.loop.setpoint.rewritten_at,
            "heating_rewritten_at": session.loop.switch.rewritten_at,
            # W32 (Q2): the day's probes of the setpoint, with a verdict and without — one running
            # counts among the second, as a restart ends it —, and a probe's value the boiler may
            # still hold: never a command to give again, and never the value from before.
            "probes": list(session.loop.setpoint.probes),
            "probes_ended": list(after_hand_back(session.loop.setpoint).probes_ended),
            "probe_held": self._probe_held(),
            # Decision 6: the values from before the plugin, and the last fall-back without a
            # trace of each guard — a second within the hour is another controller's.
            "baseline": session.loop.setpoint.baseline,
            "heating_baseline": session.loop.switch.baseline,
            "fallback_at": _last(session.loop.setpoint.fallbacks),
            "heating_fallback_at": _last(session.loop.switch.fallbacks),
            # The relay's one rewrite, and the untraced restarts it answered, each for its day
            # (answers C, N): a restart does not give it three more answers.
            "relay_rewritten_at": session.loop.relay.rewritten_at,
            "relay_restarts": list(session.loop.relay.restarts),
            # The relay's own timer recognised while undeclared, and the switch-offs compared
            # with it, for their day, with the relay they belong to (Z4R2-02): a restart or an
            # options save forgets neither, so a switch-off at that age is never counted again.
            "relay_timer_entity": self.options.relay.entity,
            "relay_timer_seen_s": session.loop.relay.timer_seen_s,
            "relay_lapses": [list(lapse) for lapse in session.loop.relay.lapses],
            "failed": session.failed,
            "alarms": sorted(alarm.value for alarm in session.alarms & _KEPT_ALARMS),
            "hand_back_pending": self._hand_back_pending,
            "release_from": self._release_from,
            "release_baseline": self._release_baseline,
            "taken_by_other": sorted(self._taken_targets),
            # A blocker ended a session where a hand-back stops heating: the next run tells the
            # user again while it holds (S-10).
            "stopped_heating": self._stopped_by_blocker and not self.hand_back_only,
            # The lost link's hand-back issue is up: the next run raises it again at once while
            # the wish is on — Home Assistant brings it back inactive after a restart (PB-14).
            "link_lost_issue": HAND_BACK_LINK in self._hand_back_issues and not self.hand_back_only,
            # I12.22: the curve's outdoor mean, kept through a reload and a restart.
            **_stored_outdoor(session.loop.control.outdoor),
            # W40: the outdoor sensor kept left out, with the entities it was judged by.
            **self._stored_outdoor_rejection(),
            # I28.4: each mixing valve's drive that holds its entity, A's target found with it.
            **({"mixing": mixing} if (mixing := self._mixing.stored()) else {}),
            # W32 (R6.3): the hold of the circuit the boiler mixes itself, or its fault.
            **({"second_circuit": second} if (second := self._second.stored()) else {}),
            # I26.2: the hold of VT's "off" in force and when it last moved — it moves at most
            # 30 s a day, a restart included.
            "vt_off_hold": self._off_hold.to_stored(),
            # The options that took the boiler could not be read: the owed hand-back's issue
            # stays until the user confirms the boiler runs on its own.
            **({"route_unknown": True} if self._route_unknown else {}),
        }
        earlier = self._earlier
        if earlier is not None and self._earlier_owes():
            # A hand-back owed through the route the boiler was taken with: its debt, and the
            # options it goes through, until it is made — a crash meanwhile makes it again.
            theirs = earlier.stored()
            state |= {key: theirs[key] for key in _EARLIER_DEBT}
        return state

    def _stored_outdoor_rejection(self) -> dict[str, Any]:
        """W40: the kept rejection of the outdoor sensor as stored — absent where none is kept —
        with the sensor and the weather entity it was judged by, so a changed setting drops it."""
        if not self._outdoor_rejection.kept:
            return {}
        sensor, weather = self._outdoor_judged_by
        kept = rejection_to_stored(self._outdoor_rejection)
        return {"outdoor_rejection": {"sensor": sensor, "weather": weather, **kept}}

    def restore(self, data: Mapping[str, Any], carry: ReloadCarry | None = None) -> None:
        """What the last run stored, field by field: a broken field is skipped and logged, the
        rest restored. Whether the boiler may hold a value of ours, a hand-back owed and a latch
        read cautiously: what cannot be read counts as set. ``carry`` (I23.5): what the last
        run's stop carried through a settings save, taken by the setup — the session taken up
        where it holds (R3.2), and the hand-back it skipped made whole while it is fresh (R3.5)."""

        def field[T](key: str, parse: Callable[[Any], T], default: T) -> T:
            raw = data.get(key)
            if raw is None:
                return default
            try:
                return parse(raw)
            except TypeError, ValueError, AttributeError:
                _LOGGER.warning("Ignoring unreadable stored control data: %s", key)
                return default

        alarms: set[ControlAlarm] = field("alarms", _kept_alarms, set())
        latched_by: tuple[str, ...] = field(
            "latched_by", lambda raw: tuple(str(a) for a in raw), ()
        )
        rewritten_at: float | None = field("rewritten_at", _setpoint, None)
        heating_rewritten_at: float | None = field("heating_rewritten_at", _setpoint, None)
        now = dt_util.utcnow().timestamp()
        probes: tuple[float, ...] = field("probes", _times, ())
        probes_ended: tuple[float, ...] = field("probes_ended", _times, ())
        probe_held: float | None = field("probe_held", _setpoint, None)
        baseline: float | None = field("baseline", _setpoint, None)
        heating_baseline: float | None = field("heating_baseline", _level, None)
        fallback_at: float | None = field("fallback_at", _setpoint, None)
        heating_fallback_at: float | None = field("heating_fallback_at", _setpoint, None)
        relay_rewritten_at: float | None = field("relay_rewritten_at", _setpoint, None)
        relay_restarts: tuple[float, ...] = field("relay_restarts", _times, ())
        relay_timer_seen: float | None = field("relay_timer_seen_s", _length, None)
        relay_lapses: tuple[tuple[float, float], ...] = field("relay_lapses", _lapses, ())
        outdoor: OutdoorState = field("outdoor", _outdoor, OutdoorState())
        # W40: unreadable, none is kept: the first analysis judges the sensor again.
        self._outdoor_rejection = field(
            "outdoor_rejection",
            lambda raw: _outdoor_rejection(
                raw, dt_util.utcnow().timestamp(), *self._outdoor_judged_by
            ),
            NOT_REJECTED,
        )
        relay = self.options.relay
        if data.get("relay_timer_entity") != relay.entity or relay.timer is not RelayTimer.UNKNOWN:
            # Another relay's, or its timer declared since: nothing to recognise any more.
            relay_timer_seen, relay_lapses = None, ()
        if relay_timer_seen is not None and relay_timer_seen < TIMER_RECOGNISED_S:
            # An earlier build could take a short one for the relay's own: never now (K4.2;
            # 10 min less a minute's tolerance, KD-02).
            _LOGGER.warning(
                "Ignoring a stored relay timer shorter than 9 min: its switch-offs count again"
            )
            relay_timer_seen = None
        latched = _flag(data.get("latched"))
        seen = data.get("step_aside_seen")
        if latched and isinstance(seen, Mapping):
            self._step_aside_seen = {
                key: str(seen[key])
                for key in ("target", "value", "minutes", "probe")
                if isinstance(seen.get(key), str)
            } or None
        self._session = _Session(
            loop=LoopState(
                control=ControlState(
                    latched=latched, latched_by=latched_by if latched else (), outdoor=outdoor
                ),
                setpoint=GuardState(
                    rewritten_at=rewritten_at,
                    baseline=baseline,
                    fallbacks=() if fallback_at is None else (fallback_at,),
                    # Until the read-back shows another value: owed or not, and whichever unit
                    # owes it, never this session's value from before the plugin (W32).
                    probed=None if probe_held is None else (now, probe_held),
                    probes=day_of(probes, now),
                    probes_ended=day_of(probes_ended, now),
                ),
                switch=GuardState(
                    rewritten_at=heating_rewritten_at,
                    baseline=heating_baseline,
                    fallbacks=() if heating_fallback_at is None else (heating_fallback_at,),
                ),
                relay=RelayState(
                    rewritten_at=relay_rewritten_at,
                    restarts=relay_restarts,
                    lapses=relay_lapses,
                    timer_seen_s=relay_timer_seen,
                ),
            ),
            alarms=alarms,
            failed=_flag(data.get("failed")),
        )
        self._holding = _flag(data.get("controlling"))
        # The last run held the boiler and never confirmed a hand-back (a crash, a power cut):
        # handed back in full at the first step; control may take the boiler again afterwards.
        self._hand_back_pending = _flag(data.get("hand_back_pending")) or self._holding
        self._carried_debt = self._hand_back_pending
        self._release_from = field("release_from", _setpoint, None)
        self._release_baseline = field("release_baseline", _setpoint, None)
        self._release_probe = probe_held if self._hand_back_pending else None
        # Only an owed hand-back has targets another controller holds; unreadable, none counts
        # as taken — every target is handed back again.
        taken: set[str] = field("taken_by_other", _entity_ids, set())
        self._taken_targets = taken if self._hand_back_pending else set()
        # The wish: only a clear "on" is on; one that cannot be read is off, not the restored
        # switch (P-11).
        wish = data.get("enabled")
        if wish is not None and not isinstance(wish, bool):
            _LOGGER.warning("Ignoring unreadable stored control data: enabled; control is off")
            wish = False
        self._stored_enabled = wish
        self._last_command = field("last_command", parse_last_command, None)
        self._command_stored = self._last_command
        last = self._last_command
        self._restore_stop = None if last is None else last.stopped_at  # W4
        # Stored before this version's entry migration, it is read as the migration leaves a
        # section: compared with the options as they are now (G11 B), the curve's exponent from
        # the stored circuits as the migration took it (I14.11).
        installation = self._coordinator.config.installation
        exponent = exponent_before(installation.circuits, installation.zones)
        self._taken_with = section_as_migrated(data.get("taken_with"), exponent)
        # This unit's options through the same: a migration's "off" for the comfort correction,
        # which no form stores since I22, made every entry set up since then look changed.
        self._taken_as_now = self._taken_with == section_as_migrated(self._raw, exponent)
        # Read cautiously too: the issue follows only while a blocker holds (S-10).
        self._stopped_by_blocker = _flag(data.get("stopped_heating")) and not self.hand_back_only
        # Read cautiously too: raised at the start only while the wish is on, and gone once
        # control holds the boiler again or is switched off (PB-14).
        self._link_issue_stored = _flag(data.get("link_lost_issue")) and not self.hand_back_only
        # W18 (W18-D2 b): a modulation cap 0.2.3-beta.1 may have left, which this version no
        # longer removes — read cautiously too: what cannot be read counts as set. Never stored
        # again: a warning tells the user once, below.
        cap_left = _flag(data.get("modulation_cap_in_force"))
        # Read cautiously too: the issue stays until the user confirms.
        self._route_unknown = _flag(data.get("route_unknown")) and not self.hand_back_only
        # I26.2: a hold that cannot be read starts again from the default (``OffHold.from_stored``).
        self._off_hold = OffHold.from_stored(data.get("vt_off_hold"))
        # I28.4: a mixing valve the last run held is held again, to be handed back or driven on.
        # Held from the start, so a hand-back at the very first step is saved too (W42).
        self._mixing.restore(data.get("mixing"))
        self._mixing_held = self._mixing.held
        if not self._for_another:  # the unit that runs it hands this circuit back (W32)
            self._second.restore(data.get("second_circuit"))
            self._second_stored = self._second.stored()
            self._second_owed = None if self._second.unsettled else False
        self._carry_debt(data, carry)
        if carry is not None and carry.fresh(self._hass.loop.time()) and self._hand_back_pending:
            # R3.5: the unit that owes the hand-back the last run skipped makes it whole while
            # the carry is fresh, on every path — whether or not the session is taken up.
            self._carried_whole = True
            self._carry_clock = (carry.t0, carry.window_s)
        self._plan_restore(dt_util.utcnow().timestamp(), carry)
        if cap_left and not self._for_another:
            # The unit built for the route the boiler was taken with reads the same store: the
            # unit that runs it raises the warning, by that route (``_warn_cap_left``).
            self._warn_cap_left()
        # From now on the stores get this unit's state: a save made before its start must not
        # write the state loaded earlier over a hand-back made since.
        self._coordinator.provide_stored_control(self.stored)

    def _warn_cap_left(self) -> None:
        """W18 (W18-D2 b): the store says 0.2.3-beta.1's modulation cap may still be in force,
        and this version no longer removes it — a persistent warning, raised where the cap could
        still be there; nothing is written to the boiler. Its text by the write path of the
        options that may hold the cap: those the boiler was taken with where another route left
        a unit for them (``_earlier``), else this unit's own (``cap_left_key``); where the
        options that took the boiler could not be read, any device's (the cautious side)."""
        options = self.options if self._earlier is None else self._earlier.options
        key = CAP_NOT_RELEASED_DEVICE if self._route_unknown else cap_left_key(options)
        warn_cap_left(self._hass, self._coordinator.config_entry.entry_id, key)

    def _carry_debt(self, data: Mapping[str, Any], carry: ReloadCarry | None = None) -> None:
        """A hand-back the last run left owed goes through the options the boiler was taken with
        (``taken_with``): their write path and targets, with the device file's safety and writing
        for that path where the connection's file writes through it, else the path's own
        (``options_taken_with``). Where their route is not this unit's — the connection, the
        write path or its targets changed since — a unit built from them makes it
        (``_earlier``), with what its release is judged against; this unit's last command, given
        through other options, is not given again, and control waits for that hand-back
        (``EARLIER_ROUTE``). Where they cannot be read, the
        hand-back goes through this unit's options, as before, and its issue says so at once
        and stays until the user confirms the boiler runs on its own. None stored — an earlier
        version's store, or one that could not be read, which has its own notice — leaves it to
        this unit's options."""
        if self.hand_back_only or not self._hand_back_pending:
            return
        stored = data.get("taken_with")
        if stored is None:
            return
        installation = self._coordinator.config.installation
        taken = options_taken_with(stored, installation, self._coordinator.options)
        if taken is None:
            _LOGGER.error(
                "A hand-back is owed, but the options that took the boiler cannot be read: it "
                "goes through the options as they are now — check that the boiler runs on its "
                "own, and confirm it in the repair issue"
            )
            self._route_unknown = True
            return
        if hand_back_route(taken) == hand_back_route(self.options):
            return
        _LOGGER.warning(
            "The boiler was taken through another route than the options give now: it is "
            "handed back through that route first, and control takes it only once that is done"
        )
        earlier = ControlUnit(
            self._hass,
            self._coordinator,
            taken,
            self._writer_factory,
            raw=stored,
            hand_back_only=True,
        )
        earlier._for_another = True
        earlier.restore(data, carry)  # I23.5 (R3.5): the debtor makes the skipped one whole
        self._earlier = earlier
        # The debt is the earlier unit's: this unit holds nothing, owes nothing, and gives no
        # command again — the last one went through other options.
        self._holding = False
        self._hand_back_pending = False
        self._carried_debt = False
        self._release_from = None
        self._release_baseline = None
        self._release_probe = None
        self._taken_targets = set()
        self._last_command = None
        self._command_stored = None

    def _plan_restore(self, now: float, carry: ReloadCarry | None = None) -> None:
        """Decision 3 at the start: the last command is given again at once — instead of the
        owed hand-back first — where every condition holds (the module's docstring). A store
        that could not be read makes the plugin assume it held the boiler: the hand-back first
        (answer K). A blocker stopping it, where a hand-back stops heating, raises S-10's issue
        as for a session a blocker ended (V7).
        I23.5 (R3.2): a ``carry`` the new run takes up (``carry_taken``) lifts the condition
        that the control section is the one the boiler was taken with — for this case only;
        every other condition stays, and the age is checked again before the first write."""
        command = self._last_command
        if self.hand_back_only or command is None:
            return
        if command.setpoint is None and not self._relay_path:
            return  # a water path's command without its setpoint is not given again
        control = self._session.loop.control
        lapse = route_lapse_s(self.options)
        carried = carry is not None and carry_taken(
            carry.t0,
            self._hass.loop.time(),
            carry.window_s,
            carry.route,
            carry_route(self.options),
            lapses_by_itself(self.options, lapse),
            self._holding,
            command.heating,
        )
        refused = (
            not self._coordinator.control_readable
            or self._stored_enabled is not True
            or control.latched
            or self._session.failed
            or not (self._taken_as_now or carried)
        )
        if refused:
            _LOGGER.debug("The last command is not given again after the restart")
            return
        blockers = [b for b in self.blockers(now) if b not in KEPT_IN_RECOGNITION]
        if blockers:
            _LOGGER.info(
                "The last command is not given again after the restart: %s", ", ".join(blockers)
            )
            if any(b not in _QUIET_BLOCKERS for b in blockers) and self._stops_heating():
                self._stopped_by_blocker = True  # the session carried over, ended by a blocker
            return
        self._restore_command = BoilerCommand(command.heating, self._within_limits(command))
        self._restore_rooms = command.rooms
        self._restore_pending = True
        if carry is not None and carried:
            self._restore_carry = (carry.t0, carry.window_s)
            _LOGGER.info(
                "Control carried through the settings save is taken up: the last command goes "
                "out again at the first step"
            )

    def _within_limits(self, command: LastCommand) -> float | None:
        """A restored setpoint within the limits as the options give them now (PB-11): a
        maximum lowered since the run that wrote it — a circuit's or the boiler's, outside the
        control section the restore compares — holds for it too; the gateways have no entity
        grid to put it there. "Off" as a low setpoint is not this value: the loop writes it from
        its own option."""
        setpoint = command.setpoint
        if setpoint is None or self._relay_path:
            return setpoint
        if not (command.heating or self.options.loop.ch_writes):
            return setpoint
        control = self.options.loop.control
        return within_write_bounds(
            setpoint, control.limits, control.circuit_max, control.boiler_max
        )

    @property
    def _relay_path(self) -> bool:
        return self.options.write_path is WritePath.RELAY

    def _enabled_now(self) -> bool:
        """Control is on — or, on the relay path, the switch has not restored the wish yet while
        the store says "on" and the last command is to be given again: it goes out at the first
        step, before the switch's restore wait (R11; V3 knows the wish from the store)."""
        if self.enabled:
            return True
        return (
            self._relay_path
            and not self._restored
            and self._restore_pending
            and self._stored_enabled is True
        )

    # --- lifecycle ------------------------------------------------------------------------

    async def async_hand_back_owed(self, now: float) -> None:
        """At setup, before anything else can fail: one full attempt at a hand-back the last
        run left owed. A failure stays owed and is retried by the clock — shown once the start
        grace is over — or reported for good if setup gives up. One owed through the route the
        boiler was taken with is made by the unit built for it (``_carry_debt``). Never raises."""
        if not self.options.configured:
            return
        if self._earlier is not None:
            await self._earlier.async_hand_back_owed(now)
        async with self._lock:
            if self._second.owes and not (self._stopped or self._stopping or self._restore_pending):
                # W32: the circuit the boiler mixes itself goes back with it, or on its own.
                await self._second.async_hand_back(now=now)
                self._coordinator.schedule_control_save()
            if self._stopped or self._stopping or not self._hand_back_pending:
                return
            if self._restore_pending:
                # Decision 3: the last command is given again instead; the owed hand-back is
                # folded into it, or made once the restore gives way.
                return
            try:
                await self._async_try_hand_back(now)
            except Exception:
                count_failed(self._hass, "hand_back")
                _LOGGER.exception("Handing back what the last run left owed failed")
                self._hand_back_pending = True
                self._hand_back_failed = True
                self._hand_back_retry_at = now + HAND_BACK_RETRY_S
                self._report_owed()
            self._coordinator.schedule_control_save()

    async def async_start(self) -> None:
        """Start the control clock and hand back when Home Assistant stops — the clock steps a
        unit that hands back through the route the boiler was taken with too, and the stop stops
        it."""
        if not self.options.configured:
            return
        if self._earlier is not None:
            # What its hand-back's targets report is followed from now on (X1, V5).
            self._earlier._track_outages(dt_util.utcnow().timestamp())
        self._report_owed()
        self._report_latched(anew=False)  # a stored latch holds: its issue again (V7)
        self._resume_hand_back_issues()  # Y1: what the last run left of them
        self._started_at = dt_util.utcnow().timestamp()
        self._monitor_issue_since = self._monitor_issue_left()
        self._track_outages(self._started_at)
        self._count_restarts(self._started_at)  # W29: the indicator followed from here
        self._unsubs.append(
            async_track_time_interval(
                self._hass, self._async_timer, timedelta(seconds=CONTROL_TICK_SECONDS)
            )
        )
        self._follow_vt_boiler()
        self._show_mixing_margin(start=True)  # I28: a settings check, told once per start
        # Hand back before Home Assistant stops its integrations: its shutdown jobs run before
        # the stop event (every supported version has them).
        self._stop_unsub = self._hass.async_add_shutdown_job(
            HassJob(self._async_shutdown, "vtherm_smart_boiler hand-back")
        )

    async def async_restore_enabled(self, on: bool) -> None:
        """The setup gives the user's wish back after a restart — the stored wish, off when none
        was stored (I11.3; the control switch did it when added): control steps may run. Unlike
        a change made by the user, it does not clear an internal error (C10)."""
        async with self._lock:
            if self._restored or self._stopped or self._stopping:
                return
            self._restored = True
            self._stored_enabled = on
            changed = on != self.enabled
            self.enabled = on
            # Stored before anything else, as the switch shows it: a crash before control's
            # first write — control blocked, latched, waiting for its target or the boiler link
            # — brings control back as the user left it, and decision 3's restore with it
            # (PB-02).
            await self._coordinator.async_save_control_now()
            if changed:
                await self._async_run_step(dt_util.utcnow().timestamp())
        self._notify()

    async def _async_shutdown(self) -> None:
        # Home Assistant is going through its list of shutdown jobs: removing this one from it
        # now would make it skip the next job, so it stays.
        self._stop_unsub = None
        # I23.5: marked before it waits for the lock — Home Assistant is still "running" while
        # its shutdown jobs run — so an unload's stop that comes after it never carries.
        self._shutdown_begun = True
        await self.async_stop()

    async def async_stop(self, carry: bool = False) -> None:
        """Stop the clock and hand back — the writes and a short wait for a device that reports
        late, all within ``STOP_BUDGET_S`` — and write nothing afterwards.
        Never raises; Home Assistant's own cancellation passes, the debt stored before the first
        write (R1), and the next start makes the hand-back.
        ``carry`` (I23.5): the stop of the reload a settings save asked for, in its own task —
        only the unload passes it. Where every rule of the carry holds, judged again here under
        the lock, the last setpoint goes out once more instead of the hand-back, the boiler stays
        held, and ``carried`` tells the next run; where one fails, or the carry's writes or store
        fail, the hand-back as before, within the same deadline."""
        deadline = self._hass.loop.time() + STOP_BUDGET_S
        while self._unsubs:
            self._unsubs.pop()()
        # PB-36: the shutdown job stays until this stop's hand-back is over, so a Home Assistant
        # stop beginning meanwhile waits for it (the job waits for the lock), rather than
        # finding nothing to wait for.
        self._stopping = True
        step = self._step_task
        step_cancelled = step is not None and not step.done()
        if step is not None and step_cancelled:
            step.cancel()  # a slow step (a hanging service) must not hold up the hand-back
        if self._earlier is not None:
            # Its own hand-back first, within its own budget: control holds nothing while it is
            # owed, so the two never both take long. Never raises.
            await self._earlier.async_stop()
            deadline = self._hass.loop.time() + STOP_BUDGET_S
        try:
            async with asyncio.timeout_at(deadline), self._lock:
                if self._stopped:
                    return
                self._stopped = True
                now = dt_util.utcnow().timestamp()
                if not (carry and await self._async_carry(now, deadline, step_cancelled)):
                    await self._async_stop_hand_back(now, deadline)
        except TimeoutError:
            _LOGGER.error(
                "The hand-back at the stop ran out of time (%.0f s); it stays owed and is made "
                "at the next start",
                STOP_BUDGET_S,
            )
            if self._holding or self._session.loop.control.controlling:
                self._hand_back_pending = True
        except Exception:
            count_failed(self._hass, "hand_back")
            _LOGGER.exception("Handing control back on stop failed")
        finally:
            self._stopped = True
            self._writer = None
            if self._checks_unsub is not None:
                self._checks_unsub()
                self._checks_unsub = None
            # I22.19: a restart still waiting for control's commands gets none now.
            self._restarts, done = let_go(self._restarts)
            self._journal_restarts(done)
        try:
            self._stop_issues()
        except Exception:  # the issue registry failing must not stop the unload (TB-02)
            count_failed(self._hass, "repairs_raised")
            _LOGGER.exception("Could not update the repair issues at the stop")
        # W61: after the hand-back VT is never left with a "no".
        self._tell_decider(None, dt_util.utcnow().timestamp())
        self._coordinator.schedule_control_save()
        if self._stop_unsub is not None:  # not from the shutdown job itself, which keeps it
            self._stop_unsub()
            self._stop_unsub = None

    def _let_go_of_listeners(self) -> None:
        """A unit that handed back through the route the boiler was taken with, its work done:
        what it followed is let go, and it acts no more."""
        self._stopped = True
        while self._unsubs:
            self._unsubs.pop()()
        if self._checks_unsub is not None:
            self._checks_unsub()
            self._checks_unsub = None

    def _stop_issues(self) -> None:
        """The repair issues at the stop."""
        if self._hand_back_pending or self._second.unsettled:
            # The entry unloads — disabled, reloaded, Home Assistant stopping — with the
            # hand-back still owed, or that of the circuit the boiler mixes itself (W32): the
            # issue outlives it, until a later run gets it through or the user settles it by hand.
            self._report_owed(persistent=True)
        elif self._second_owed is not False:
            self._second_owed = False  # the stop handed it back
            if self._second_issue_shown():
                self._report_owed()
        # The issue of a blocker that stopped heating goes with the unit; the stored flag makes
        # the next run raise it again while a blocker holds (S-10).
        self._delete_stopped_heating_issue()
        self._show_curve_too_low(())  # the next run tells again, after its own 3 hours
        self._show_store_issue(False)  # the next run tells again at its first write that fails
        self._show_vt_command_issue(None)  # the next run tells again at its first step
        self._delete_relay_issues()  # not during a planned stop; the next run tells again
        self._delete_read_back_issue()  # the next run tells again, once its wait has lasted
        self._show_outdoor_lost(None)  # the next run tells again, once both have been missing
        self._delete_ignored_issue()  # the next session tries the command again
        self._delete_not_shown_issue()  # the next run tells again, after its 5 minutes
        self._delete_lowest_water_issue()  # the next run probes the boiler again (W32)
        self._end_heat_sign()  # the next run counts afresh
        self._boiler_pause = PauseState()  # W64: and believes the pump only once it is seen again
        self._show_mixing_margin(start=False)  # the next run checks the settings again
        self._show_mixing_range({})  # the next run tells again, after its minute (W41)
        self._show_second_lost(None)  # the next run tells again, with the settings unchanged (W32)
        self._end_guard_told()  # the next run tells again, after its own times (W61)
        for issue in (VALVE_NOT_CLOSED_ISSUE, VALVE_SHUT_LATE_ISSUE):
            self._show_guard_issue(issue, None)  # the next run tells again, after its time (W9)

    async def _async_stop_hand_back(self, now: float, deadline: float) -> None:
        """The stop's own hand-back, each write capped at ``STOP_WRITE_TIMEOUT_S``. One its
        targets do not show yet gets ``STOP_REPORT_WAIT_S`` more, within the budget, for a device
        that reports late (ESPHome, MQTT); still unconfirmed, it stays owed (R6). The mixing
        valves first (I28.4): A's target found put back, B's valve left closed. The circuit the
        boiler mixes itself after the boiler's own writes (W32): it never costs them their time."""
        await self._mixing.async_hand_back(STOP_WRITE_TIMEOUT_S)
        await self._async_hand_back_now(now)
        await self._second.async_hand_back(STOP_WRITE_TIMEOUT_S, now=now, last=True)
        if self._hand_back_pending and self._targets and self._attempt_whole:
            # Only where every write went out: a late report cannot mend one that did not.
            until = min(self._hass.loop.time() + STOP_REPORT_WAIT_S, deadline)
            await self._async_wait_for_checks(until)

    # --- a settings save without a hand-back (I23.5) ------------------------------------------

    def carry_refusal_for(self, options: Mapping[str, Any]) -> Refusal | None:
        """R1.6 and R1.7, judged by the options listener before the reload: why a settings save
        that stores ``options`` cannot carry control — the saved options unreadable or without
        control, their route not lapsing by itself, a blocker for them (as O1 judges a save), or
        their route not this run's; ``None`` where none holds. The stop judges the rest."""
        config = entry_config_of(options)
        if config is None or not config.control.configured:
            return Refusal.SAVED_UNREADABLE
        saved = config.control
        lapse = route_lapse_s(saved)
        if not lapses_by_itself(saved, lapse):
            return Refusal.NOT_LAPSING
        if carry_window_s(lapse, CONTROL_TICK_SECONDS) is None:
            return Refusal.NO_WINDOW
        if self._blockers_with(saved, config, dt_util.utcnow().timestamp()):
            return Refusal.SAVED_BLOCKED
        if carry_route(saved) != carry_route(self.options):
            return Refusal.ROUTE_CHANGED
        return None

    def _saved_control(self) -> ControlOptions | None:
        """The control options the entry stores now — those of the save being reloaded for —;
        ``None`` where they cannot be read or control nothing."""
        config = entry_config_of(self._coordinator.config_entry.options)
        if config is None or not config.control.configured:
            return None
        return config.control

    def _carry_read_back(self) -> float | None:
        """The route's setpoint read-back as reported; ``None`` where there is none, it holds no
        value, or it shows only what it was given (``assumed_state``)."""
        entity = self.options.confirmed_entity
        if not entity or self._assumed(entity):
            return None
        return self._confirmed()

    def _carry_age(self, now: float, loop_now: float) -> float | None:
        """The age at the stop of the last setpoint write that went through, the older of its
        two clocks: the monotonic one, which a wall clock set back cannot make younger, and the
        wall one, as cautious as before where the wall clock moved forward. Either negative or
        not finite gives that one, which the carry refuses (a clock moved); ``None``: no write
        went through in this session."""
        through = self._setpoint_through
        if through is None:
            return None
        ages = (now - through[0], loop_now - through[1])
        if any(not math.isfinite(age) or age < 0 for age in ages):
            return min(ages)
        return max(ages)

    def _carry_facts(
        self, now: float, loop_now: float, step_cancelled: bool, saved: ControlOptions | None
    ) -> CarryFacts:
        """What the stop knows for the carry (R1), under the lock."""
        session = self._session
        control = session.loop.control
        through = self._setpoint_through
        lapse = route_lapse_s(self.options)
        command = self._last_command
        entry = self._coordinator.config_entry
        return CarryFacts(
            controlling=control.controlling,
            enabled=self.enabled,
            next_wish_off=self._next_wish is False,
            hand_back_only=self.hand_back_only,
            earlier_route=self._earlier is not None,
            heats=None if command is None else command.heating,
            owed=self._hand_back_pending,
            latched=control.latched,
            failed=session.failed or ControlAlarm.CONTROL_ERROR in session.alarms,
            restore_pending=self._restore_pending,
            fault_stop=self._fault_stopped,
            probe_held=self._probe_held() is not None,
            last_write_failed=through is None or bool(session.failing),
            window_s=carry_window_s(lapse, CONTROL_TICK_SECONDS),
            last_write_age_s=self._carry_age(now, loop_now),
            read_back=self._carry_read_back(),
            last_written=None if through is None else through[2],
            tolerance_k=RELEASE_TOLERANCE_K,
            store_failing=self._coordinator.control_store_failing,
            # W32: a circuit the boiler mixes itself does not lapse either: handed back, taken anew.
            mixing_holding=self._mixing.holding or self._second.owes,
            lapses=lapses_by_itself(self.options, lapse),
            saved_readable=saved is not None,
            # Judged by the listener, which asks for the carry only without one.
            saved_blocked=False,
            route_same=saved is not None and carry_route(saved) == carry_route(self.options),
            requested=True,  # only the settings save's own unload, in its task, asks
            same_task=True,
            disabled=entry.disabled_by is not None,
            running=self._hass.state is CoreState.running,
            shutdown_begun=self._shutdown_begun,
            step_cancelled=step_cancelled,
        )

    async def _async_carry(self, now: float, deadline: float, step_cancelled: bool) -> bool:
        """I23.5 (R1, R2): carry control through the settings save instead of the hand-back,
        lock held. Every rule judged again; then the final keep-alive — the last setpoint
        written, within the saved options' limits and on the setpoint entity's grid, and heating
        on where the route writes it (``CH=1`` on a gateway, a heating switch declared expiring
        on an entity), each capped at ``STOP_WRITE_TIMEOUT_S`` — and the control state stored at
        once: the boiler held, the last command kept, nothing owed. Whether it carried;
        ``False`` — a rule refused, a write or the store failed or ran out of time, no value on
        the grid within the limits — leaves the hand-back as before to the caller, within the
        same deadline. Never raises but a real cancellation."""
        loop_now = self._hass.loop.time()
        try:
            saved = self._saved_control()
            refused = carry_refusal(self._carry_facts(now, loop_now, step_cancelled, saved))
            age = self._carry_age(now, loop_now)
        except Exception:  # whatever cannot be judged: the hand-back
            count_failed(self._hass, "carry")
            _LOGGER.exception("Could not judge the carry at the settings save; handing back")
            return False
        through = self._setpoint_through
        writer = self._writer
        if refused is not None:
            _LOGGER.info("The settings save hands the boiler back (%s)", refused)
            return False
        if writer is None or through is None or saved is None or age is None:
            # The rules hold: never reached.
            _LOGGER.warning("Nothing to carry control with at the settings save; handing back")
            return False
        try:
            keep = self._carry_keep(through[2], saved)
        except Exception:  # whatever cannot be placed: the hand-back
            count_failed(self._hass, "carry")
            _LOGGER.exception("Could not place the final keep-alive's setpoint; handing back")
            return False
        if keep is None:
            _LOGGER.warning(
                "The last setpoint has no value on the setpoint entity's step within the saved "
                "limits; the boiler is handed back"
            )
            return False
        try:
            async with asyncio.timeout(self._carry_cap(deadline)):
                await writer.write_setpoint(keep)
            if self._carry_writes_heating():
                async with asyncio.timeout(self._carry_cap(deadline)):
                    await writer.write_heating(True)
        except Exception as err:  # a write that failed or ran out of time: the hand-back
            _LOGGER.warning(
                "The final keep-alive at the settings save failed; the boiler is handed back: %s",
                err or type(err).__name__,
            )
            return False
        try:
            async with asyncio.timeout(self._carry_cap(deadline, STOP_BUDGET_S)):
                stored = await self._coordinator.async_save_control_now()
        except Exception as err:  # a store that failed or ran out of time: the hand-back
            _LOGGER.warning(
                "The control state could not be stored at the settings save; the boiler is "
                "handed back: %s",
                err or type(err).__name__,
            )
            return False
        if stored is False:
            _LOGGER.warning(
                "The control state could not be stored at the settings save; the boiler is "
                "handed back"
            )
            return False
        window = carry_window_s(route_lapse_s(self.options), CONTROL_TICK_SECONDS)
        if window is None:  # judged above: never reached
            return False
        # The carry's time on the monotonic clock: the last write that went through, as old as
        # the older of its two clocks says (``_carry_age``) — never younger than the monotonic
        # clock's own, whatever the wall clock did.
        self.carried = ReloadCarry(loop_now - age, window, carry_route(saved))
        _LOGGER.info(
            "Control carried through the settings save; the boiler's setpoint lapses by itself "
            "within a minute if the plugin does not come back"
        )
        return True

    def _carry_keep(self, value: float, saved: ControlOptions) -> float | None:
        """The final keep-alive's setpoint: ``value`` within the saved options' limits and, on
        the entity path, on the setpoint entity's grid inside them, as the control loop puts it
        (``Grid.put`` within ``write_bounds``); ``None`` where the grid has no value there."""
        limits = saved.loop.control
        keep = within_write_bounds(value, limits.limits, limits.circuit_max, limits.boiler_max)
        grid = self._grid(saved)
        if grid is None:
            return keep
        low, high = write_bounds(limits.limits, limits.circuit_max, limits.boiler_max)
        return grid.put(keep, low, high)

    def _carry_writes_heating(self) -> bool:
        """The final keep-alive turns heating on too: ``CH=1`` on a gateway; on an entity path,
        a heating switch control writes and declared expiring — it lapses as the setpoint does,
        and its last write may be older than the setpoint's."""
        options = self.options
        if options.write_path in OTGW_PATHS:
            return True
        return (
            options.write_path is WritePath.ENTITY
            and options.loop.ch_writes
            and bool(options.ch_entity)
            and options.ch_write_type is WriteType.EXPIRING
        )

    def _carry_cap(self, deadline: float, cap: float = STOP_WRITE_TIMEOUT_S) -> float:
        """A carry's write or store capped at ``cap``, within what is left of the stop's budget."""
        return max(0.0, min(cap, deadline - self._hass.loop.time()))

    async def _async_timer(self, _now: datetime) -> None:
        # At most one step waits while another runs: a long step delays the next one instead
        # of dropping it, so a due keep-alive follows at once.
        if self._tick_waiting:
            return
        self._tick_waiting = True
        try:
            async with self._lock:
                self._tick_waiting = False  # running now: the next timer call may wait
                if self._stopped or self._stopping:
                    return  # a step queued behind a slow one does not go before the stop
                await self._async_run_step(dt_util.utcnow().timestamp())
        finally:
            self._tick_waiting = False
        self._notify()

    async def _async_run_step(self, now: float) -> None:
        """One step (lock held) as a task that a stop can cancel. None once the unit stops: a
        switch change still waiting in a slow store write when the stop gave up on the lock
        must not take the boiler, or hand it back again, after it (TB-05, TB-06)."""
        if self._stopped or self._stopping:
            return
        # Started eagerly: a step that never waits runs to its end at once, as a plain call would.
        task = create_eager_task(self._async_tick_locked(now), name="vtherm_smart_boiler step")
        self._step_task = task
        try:
            await task
        except asyncio.CancelledError:
            current = asyncio.current_task()
            if current is not None and current.cancelling():
                task.cancel()
                raise
            # Cancelled by a stop, which hands back next.
        finally:
            self._step_task = None

    # --- switching ------------------------------------------------------------------------

    def blockers(self, now: float) -> tuple[str, ...]:
        """Why control may not run now (translation keys); empty when it may."""
        return self._blockers_with(self.options, self._coordinator.config, now)

    def _blockers_with(
        self, options: ControlOptions, config: EntryConfig, now: float
    ) -> tuple[str, ...]:
        """Why control may not run with these options, in the entry configuration they come
        with — this run's own, or those a save stores (O1, I17.3): the configuration's blockers,
        what Home Assistant, VT and the devices say of them now, then this run's own."""
        found = config_blockers(
            options,
            config.installation,
            config.shared_signals,
            signals=config.signals,
            others=config.watched_entities,
            hot_water=config.hot_water_controls_in_use,
            named=config.entities_beside_control,
            returns=config.circuit_return_entities.values(),
        )
        if (missing := self._integration_missing(options)) is not None:
            found.append(missing)
        found += self._relay_blockers(options)
        second = options.second
        written = () if second is None else (second.setpoint, second.switch)
        if any(through_cloud(self._hass, e) for e in (*writer_entities(options), *written)):
            found.append("write_through_cloud")
        if self._targets_used_by_zone(options):
            found.append("entity_used_by_zone")
        found += self._vt_blockers(options, config)
        found += self._setpoint_entity_blockers(options)
        if self._target_missing(options, now):
            found.append(TARGET_MISSING)
        found += self._run_blockers(now)
        return tuple(found)

    def _vt_blockers(self, options: ControlOptions, config: EntryConfig) -> list[str]:
        """What VT and Home Assistant say now: VT too old, rooms that sit on the boiler's
        thermostat, Home Assistant starting, VT's central boiler and its helper (I12). The rooms
        are VT's own (I12.11), so none can be of another kind. The monitoring period holds
        nothing back: control may be switched on from the first day (the user's decision of
        2026-10-08); the boiler diagnosis is not read here (I15.3)."""
        found: list[str] = []
        link = self._coordinator.link
        if link.vt_too_old():
            found.append("vt_too_old")  # I12.6: update VT
        if link.zones_on_boiler_thermostat([*config.signals.values(), *options.entities]):
            # X5.19: it would ask for heat whenever the flame burns; VT's entries are read at
            # every step, as VT can be reconfigured without the options changing.
            found.append("zone_on_boiler_thermostat")
        if self._hass.state is not CoreState.running:
            # VT starts its thermostats only once Home Assistant has started; `is_running` is
            # already true while it starts.
            found.append("ha_starting")
        return found + self._vt_boiler_blockers(options)

    def _vt_boiler_blockers(self, options: ControlOptions) -> list[str]:
        """I12: the helper picked exists — whether it is an ``input_boolean`` is the
        configuration's own blocker; while Home Assistant starts, its helpers may not be set up
        yet, which "Home Assistant is starting" covers; VT's central boiler is set, its commands
        switching the helper alone (two controllers otherwise); its settings known — VT hands
        them over with its thermostats, only once it starts them (transient)."""
        helper = options.vt_boiler_helper
        found: list[str] = []
        running = self._hass.state is CoreState.running
        if helper and running and self._hass.states.get(helper) is None:
            found.append("vt_boiler_helper_missing")
        settings = vt_central_boiler(self._hass)
        if settings is None:
            found.append(VT_SETTINGS_UNKNOWN)
            return found
        problem, _target = settings.check(helper)
        # Without a helper picked, the configuration's own blocker says so; VT's commands are
        # judged against one only once it is.
        if problem is VtBoilerCheck.NOT_SET or (problem is not None and vt_helper_valid(helper)):
            found.append(problem.value)
        return found

    def _follow_vt_boiler(self) -> None:
        """I12: a step at once when the helper changes state, or VT's central boiler event
        arrives — heating follows VT's decision without waiting for the next tick."""
        if self.hand_back_only:
            return
        helper = self.options.vt_boiler_helper
        if helper:
            self._unsubs.append(
                async_track_state_change_event(self._hass, [helper], self._helper_changed)
            )
        self._unsubs.append(
            self._hass.bus.async_listen(central_boiler_event(), self._vt_boiler_event)
        )

    @callback
    def _helper_changed(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if (old.state if old is not None else None) == (new.state if new is not None else None):
            return  # its attributes only
        if new is not None and new.state == STATE_ON:
            self._vt_delay = None  # VT's central boiler switched it on: its wait is over
        self._request_step()

    @callback
    def _vt_boiler_event(self, event: Event) -> None:
        """VT's central boiler event: its command went out (``central_boiler``), or its
        activation delay starts (``delayed_activation_sec``), noted with when it came."""
        said = read_central_boiler_event(event.data)
        if said is None:
            return  # nothing this version reads
        if said.switched or said.delay_s is None:
            self._vt_delay = None
        else:
            self._vt_delay = (dt_util.utcnow().timestamp(), said.delay_s)
        self._request_step()

    @callback
    def _request_step(self) -> None:
        """A step now, besides the clock's — in the event loop's next turn, not inside the state
        change that asked for it; one waits while another runs (``_async_timer``)."""
        if self._stopped or self._stopping:
            return
        self._coordinator.config_entry.async_create_background_task(
            self._hass,
            self._async_timer(dt_util.utcnow()),
            "vtherm_smart_boiler step on VT",
            eager_start=False,
        )

    def _vt_heat(self) -> bool | None:
        """VT's decision: its central boiler's helper on, off, or neither — not known."""
        helper = self.options.vt_boiler_helper
        state = self._hass.states.get(helper) if helper else None
        if state is None:
            return None
        return {STATE_ON: True, STATE_OFF: False}.get(state.state)

    def _vt_delay_end(self, now: float) -> float | None:
        """When VT's activation delay ends, while it runs: announced by VT's event, the helper
        not on yet, and not passed — VT sends no event when it cancels a delay, so the wait
        shown ends ``VT_DELAY_SLACK_S`` after its end at the latest (a clock set back ends it)."""
        delay = self._vt_delay
        if delay is None or self._vt_heat() is True:
            return None
        at, seconds = delay
        end = at + seconds
        if now < at or now > end + VT_DELAY_SLACK_S:
            self._vt_delay = None
            return None
        return end

    def _vt_wait_since(self, now: float) -> float | None:
        """I23: when VT's event announced the activation delay running now (``_vt_delay_end``);
        ``None`` while none runs. The core holds heating through it, bounded by VT's delay as
        configured, which it is given beside this."""
        if self._vt_delay_end(now) is None or self._vt_delay is None:
            return None
        return self._vt_delay[0]

    def _follow_vt_command_issue(self) -> None:
        """I12: while VT's central boiler commands switch anything but the helper, a repair issue
        names what they switch — for a relay VT switches today, the way out."""
        settings = vt_central_boiler(self._hass)
        helper = self.options.vt_boiler_helper
        problem, target = (None, None)
        if settings is not None and vt_helper_valid(helper):
            problem, target = settings.check(helper)
        self._show_vt_command_issue(target if problem is VtBoilerCheck.NOT_HELPER else None)

    def _show_vt_command_issue(self, target: str | None) -> None:
        if target == self._vt_command_issue:
            return
        issue_id = f"{VT_COMMAND_ISSUE}_{self._coordinator.config_entry.entry_id}"
        ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        self._vt_command_issue = target
        if target is None:
            return
        helper = self.options.vt_boiler_helper or "-"
        _LOGGER.warning(
            "Versatile Thermostat's central boiler commands switch %s, not only the helper %s: "
            "control waits, so two controllers never drive the boiler",
            target,
            helper,
        )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=VT_COMMAND_ISSUE,
            translation_placeholders={"entity": target, "helper": helper},
        )

    def _setpoint_entity_blockers(self, options: ControlOptions) -> list[str]:
        """The setpoint entity's unit, grid and range (P-15)."""
        found: list[str] = []
        if self._unit_not_supported(options):
            found.append("setpoint_unit_not_supported")  # its range cannot be checked either
        else:
            grid = self._grid(options)
            if grid is not None and grid.too_coarse:
                # A value on so coarse a grid could read back beyond the tolerance (P-15).
                found.append("setpoint_step_too_coarse")
            if self._outside_entity_range(options, grid):
                found.append("setpoint_outside_entity_range")
        return found

    def _target_missing(
        self, options: ControlOptions, now: float, *, switching: bool = False
    ) -> bool:
        """I19.10: on the entity path, the setpoint entity or the heating switch control writes
        has no state in Home Assistant — ``TARGET_MISSING``'s rule. Each target's absence counts
        from the first check that saw it with Home Assistant running; one with a state again is
        forgotten. While Home Assistant starts, nothing: "Home Assistant is starting" waits."""
        if self._hass.state is not CoreState.running:
            return False
        self._running_seen = clock_start(self._running_seen, now)  # a clock set back (C9)
        gone: list[float] = []
        for entity in _must_exist(options):
            if self._hass.states.get(entity) is not None:
                self._missing_since.pop(entity, None)
                continue
            since = clock_start(self._missing_since.get(entity), now)
            self._missing_since[entity] = since
            gone.append(since)
        if not gone:
            return False
        started = now - self._running_seen >= TARGET_MISSING_S
        return switching or now - min(gone) >= TARGET_MISSING_S or (started and not self._holding)

    def _run_blockers(self, now: float) -> list[str]:
        """What this run has found: a control error, the monitor lost, the control store not
        saved, a latch."""
        found: list[str] = []
        if self._session.failed:
            found.append("control_error")
        if self._coordinator.monitor_lost(now):
            # A hand-back; control resumes on its own once the monitor works again (answer I).
            found.append("monitor_failed")
        if self._store_hold(now):
            # PB-16: a crash would forget that the boiler holds a value of ours — a hand-back;
            # control resumes on its own once the control store has written for
            # ``STORE_HOLD_S`` without a failure.
            found.append(STORE_NOT_SAVED)
        if self._earlier_owes():
            # The boiler is handed back through the route it was taken with first: nothing goes
            # through this route until that is done.
            found.append(EARLIER_ROUTE)
        control = self._session.loop.control
        for cause in _NOT_TAKEN:
            if control.latched and cause in control.latched_by:
                # The boiler did not take "heating off" (answer O) or "heating on" (decision 4 of
                # 0.2.3) from the start of the session, or the relay stopped taking "off" in it
                # (decision 6 of 0.2.3): blocked until the user, after fixing it, restores control
                # in the latch's repair issue or switches it off and on (X5.21).
                found.append(cause)
        return found

    def _targets_used_by_zone(self, options: ControlOptions) -> bool:
        """PB-54: on the entity path, a setpoint entity, heating switch or external-control
        switch that a VT thermostat drives for a room (read at every step, as VT can be
        reconfigured without the options changing)."""
        if options.write_path is not WritePath.ENTITY:
            return False
        targets = [options.setpoint_entity, options.ch_entity, options.hand_back_entity]
        if options.second is not None:  # W32: so do the second circuit's
            targets += [options.second.setpoint, options.second.switch]
        link = self._coordinator.link
        return any(target and link.relay_used_by_zone(target) for target in targets)

    def _relay_blockers(self, options: ControlOptions) -> list[str]:
        """R2 at run time: a relay a VT zone drives (VT can be reconfigured without the options
        changing), one of the boiler's gateway integration or of VT, and a boiler thermostat
        entity that cannot be set to both heat and off (where its modes are known)."""
        relay = options.relay.entity
        if options.write_path is not WritePath.RELAY or not relay:
            return []
        found: list[str] = []
        if self._coordinator.link.relay_used_by_zone(relay):
            found.append("relay_used_by_zone")
        if self._coordinator.link.relay_of_boiler_interface(relay):
            found.append("relay_of_boiler_interface")
        if relay.startswith("climate."):
            modes = relay_hvac_modes(self._hass.states.get(relay))
            if modes is not None and not {"heat", "off"} <= modes:
                found.append("relay_climate_modes")
        return found

    def _integration_missing(self, options: ControlOptions) -> str | None:
        """X5.5 (P-69): the integration a gateway path writes through is gone or disabled — the
        ``opentherm_gw`` entry of the gateway picked, or every MQTT entry. One merely not loaded
        yet at a start is Home Assistant starting; one offline later fails its writes."""
        path = options.write_path
        entries = self._hass.config_entries.async_entries
        if path is WritePath.OPENTHERM_GW and options.gateway_id:
            gateway = options.gateway_id
            if not any(
                entry.disabled_by is None
                for entry in entries(OPENTHERM_GW_DOMAIN, include_ignore=False)
                if str(entry.data.get("id")) == gateway
            ):
                return "gateway_not_set_up"
        elif path is WritePath.OTGW_MQTT and not any(
            entry.disabled_by is None for entry in entries(MQTT_DOMAIN, include_ignore=False)
        ):
            return "mqtt_not_set_up"
        return None

    def _grid(self, options: ControlOptions | None = None) -> Grid | None:
        """The setpoint entity's grid (P-15), on the entity path; ``None`` elsewhere or without
        a step. ``options``: this run's by default."""
        options = self.options if options is None else options
        if options.write_path is not WritePath.ENTITY or not options.setpoint_entity:
            return None
        return read_grid(self._hass, options.setpoint_entity)

    def _unit_not_supported(self, options: ControlOptions) -> bool:
        """A setpoint entity in a unit that is not a temperature: a value written would mean
        something else to it."""
        if options.write_path is not WritePath.ENTITY or not options.setpoint_entity:
            return False
        return temperature_unit_of(self._hass, options.setpoint_entity) is False

    def _outside_entity_range(self, options: ControlOptions, grid: Grid | None) -> bool:
        """A setpoint entity that would reject a value control may write (a limit, the low "off"
        value or the hand-back value), or has no value on its grid for it inside the limits
        (P-15): every write of it would fail."""
        if options.write_path is not WritePath.ENTITY or not options.setpoint_entity:
            return False
        low, high = read_bounds(self._hass, options.setpoint_entity)
        control = options.loop.control
        lowest, highest = write_bounds(control.limits, control.circuit_max, control.boiler_max)
        # Each value with the bounds its grid value must keep.
        values: list[tuple[float, float | None, float | None]] = [
            (control.limits.hard_min, control.limits.hard_min, highest),
            (highest_water_temperature(control), lowest, highest),
        ]
        if not options.loop.ch_writes:
            values.append((options.loop.off_setpoint, None, options.loop.off_setpoint))
        if options.hand_back is HandBack.VALUE and options.hand_back_value is not None:
            values.append((options.hand_back_value, None, highest))
        if any(
            (low is not None and value < low) or (high is not None and value > high)
            for value, _low, _high in values
        ):
            return True
        return grid is not None and any(
            grid.put(value, below, above) is None for value, below, above in values
        )

    def blockers_for_on(self, now: float) -> list[str]:
        """The blockers that refuse switching control on — in the settings, by an automation,
        by the switch: those that pass on their own are waited for instead, the change itself
        clears an internal error, and with control off, on is the second half of "off and on"."""
        return self._refusing(self._on_now(self.blockers(now), self.options, now))

    def _on_now(
        self, blockers: tuple[str, ...], options: ControlOptions, now: float
    ) -> tuple[str, ...]:
        """These blockers, judged for switching control on with these options: a write target
        Home Assistant does not have now refuses it at once, before its grace is over (I19.10)."""
        if TARGET_MISSING in blockers or not self._target_missing(options, now, switching=True):
            return blockers
        return (*blockers, TARGET_MISSING)

    def _refusing(self, blockers: Sequence[str]) -> list[str]:
        """Of these blockers, those that refuse switching on (``blockers_for_on``)."""
        passing = TRANSIENT_BLOCKERS | CLEARED_BY_SWITCHING
        if not self.enabled:
            passing |= CLEARED_BY_OFF_AND_ON
        return [blocker for blocker in blockers if blocker not in passing]

    async def async_switch_on(self, options: Mapping[str, Any]) -> list[str]:
        """Control switched on — in the settings or by an automation — judged against
        ``options``, the entry's options as they will be stored (O1, I17.3). Where this run runs
        with them, and they are the ones stored, its own blockers judge and control is on at
        once. Otherwise — the save changes them, or a save still settling has not reloaded the
        entry yet — this run, its options being replaced, takes nothing: the same blockers
        judge, for those options — their configuration's, and what Home Assistant, VT and the
        devices say of them now — and the wish is kept for the reload's run, which judges again
        before it takes the boiler, as after a restart. A run that is ending switches nothing.
        The blockers that refuse it, the first shown; none where control was switched on or the
        wish kept."""
        if self.stopping:
            return [CONTROL_RESTARTING]
        now = dt_util.utcnow().timestamp()
        running = reloaded_options(self._coordinator.options)
        stored = reloaded_options(self._coordinator.config_entry.options)
        if reloaded_options(options) == running == stored:
            refused = self.blockers_for_on(now)
            if not refused:
                await self.async_set_enabled(True, now)
                if not self.enabled:
                    return [CONTROL_RESTARTING]  # its stop began while it waited
            return refused
        config = entry_config_of(options)
        if config is None:
            return ["no_write_path"]  # options that cannot be read control nothing
        blockers = self._blockers_with(config.control, config, now)
        refused = self._refusing(self._on_now(blockers, config.control, now))
        if refused:
            return refused
        if not await self.async_keep_wish(True):
            return [CONTROL_RESTARTING]
        return []

    async def async_keep_wish(self, enabled: bool) -> bool:
        """The settings saved with other changes switch control: the reload that follows starts
        a new run, which takes the wish from the store and waits for its blockers as after a
        restart; this run, on the options being replaced, does not act on it (I11.1). ``False``
        where this run is ending: the wish could not be kept."""
        async with self._lock:
            if self._stopped or self._stopping:
                return False
            self._next_wish = enabled
            await self._coordinator.async_save_control_now()
            return True

    def take_handed_wish(self, wish: bool) -> None:
        """O1 (I17.3): a wish handed over while the setup ran, after the store was read: the
        wish the setup gives back, as if the last run had stored it."""
        self._stored_enabled = wish

    @property
    def wish(self) -> bool:
        """The user's wish as it stands: one kept for the reload's run (I11.1), else whether
        control is on."""
        return self.enabled if self._next_wish is None else self._next_wish

    async def _async_keep_off(self) -> None:
        """O1 (I17.3): control switched off while this run is ending — a reload or a stop under
        way, whose stop hands back what control held. The next run starts off: the wish is
        handed to it in memory — the control store's last write may land after the next run
        has read it — and written to the store while it still takes writes. Where the entry's
        next run already runs — this "off" waited for the lock while the stop gave up on it and
        the reload ended — that run takes it, as it takes any "off": never the run after it."""
        self._next_wish = False
        running = getattr(self._coordinator.config_entry, "runtime_data", None)
        later = None if running is self._coordinator else getattr(running, "control", None)
        if later is None:
            self._coordinator.hand_over_wish(False)
        await self._coordinator.async_save_control_now()
        if later is not None:
            await later.async_set_enabled(False)

    async def async_set_enabled(self, enabled: bool, now: float | None = None) -> bool:
        """Switch control on or off; switching off hands back at once. ``False`` where switching
        off made a hand-back attempt that did not get through (PB-39): it stays owed and is
        retried every minute; ``True`` otherwise. Off while this run is ending is kept for the
        next run, never lost; the latest wish wins over one kept for the reload's run."""
        failed_before = self._attempts_failed
        if not enabled and self.stopping:
            await self._async_keep_off()  # without waiting for the stop's hand-back
            return True
        async with self._lock:
            self._restored = True
            if self._stopped or self._stopping:
                if not enabled:
                    await self._async_keep_off()  # the stop began while this waited
                return True
            kept, self._next_wish = self._next_wish, None
            if enabled == self.enabled:
                if kept is not None and kept != enabled:
                    await self._coordinator.async_save_control_now()  # the kept wish taken back
                return True
            now = dt_util.utcnow().timestamp() if now is None else now
            self.enabled = enabled
            # Any change of the switch by the user clears an internal error (a latch needs off,
            # then on, or the button of its repair issue).
            self._clear_error()
            if not enabled:
                self._settle_seen()
            # The wish is stored before anything else can fail (P-11).
            await self._coordinator.async_save_control_now()
            await self._async_run_step(now)
            if not enabled:
                self._end_settled_session()
        self._notify()
        return enabled or self._attempts_failed == failed_before or not self._hand_back_pending

    async def async_resume(self) -> str | None:
        """The user restores control in the latch's repair issue (the owner, 2026-12-25): what
        switching control off and then on does, in one go, the wish "off" never stored in between.
        The latch goes with its session and what switching off settles; each guard's one rewrite
        and the day's probes stay for their day, so control steps aside again at the first change
        judged another controller's; an owed hand-back stays owed, folded into the first write or
        followed on. Then one step, judged as ever: it heats only where control may and VT asks.
        Returns why it was refused, with nothing changed — the repair dialog's abort reason:
        ``"entry_busy"`` while this run is ending or a settings save has not reloaded the entry
        yet; ``"blocked"`` while anything off and on would not clear keeps control from the
        boiler, one that passes on its own too: the latch and its issue stay, so the house is
        never left unheated without a word. ``None`` where done, or with nothing to do: control
        switched off meanwhile, or no latch any more — another window's confirmation, or off and
        on. A dialog left open restores control from the latch that holds when it is confirmed,
        also a newer one than it was opened for."""
        asked = self._session
        async with self._lock:
            if self._stopped or self._stopping or self._options_replaced():
                return "entry_busy"
            if (
                self.hand_back_only
                or not self.enabled
                or self._next_wish is False  # switched off by a save, for the run it starts
                or self._session is not asked
                or not asked.loop.control.latched
            ):
                return None
            now = dt_util.utcnow().timestamp()
            cleared = CLEARED_BY_OFF_AND_ON | CLEARED_BY_SWITCHING
            keeping = [
                blocker
                for blocker in self._on_now(self.blockers(now), self.options, now)
                if blocker not in cleared
            ]
            if keeping:
                _LOGGER.info(
                    "Control is not restored yet: something else keeps it from the boiler (%s)",
                    ", ".join(keeping),
                )
                return "blocked"
            _LOGGER.info(
                "The user restores control after it stepped aside or stopped (%s)",
                ", ".join(asked.loop.control.latched_by) or "-",
            )
            self._clear_error()
            self._settle_seen()
            self._end_settled_session()
            # Stored before anything else can fail, as the wish is (P-11): the latch is gone.
            await self._coordinator.async_save_control_now()
            await self._async_run_step(now)
        self._notify()
        return None

    def tell_latch_again(self) -> None:
        """The latch's repair issue was confirmed, and Home Assistant removed it: a latch set again
        by the step that followed is told."""
        if not (self._stopped or self._stopping):
            self._report_latched(anew=False)

    def _options_replaced(self) -> bool:
        """A settings save has stored other options than this run runs with: the reload that
        follows starts a new run with them."""
        stored = reloaded_options(self._coordinator.config_entry.options)
        return stored != reloaded_options(self._coordinator.options)

    def _clear_error(self) -> None:
        """The user has seen to an internal error: its issue goes with it (Y1)."""
        self._session.failed = False
        self._session.alarms.discard(ControlAlarm.CONTROL_ERROR)
        self._delete_hand_back_issue(HAND_BACK_ERROR)

    def _settle_seen(self) -> None:
        """What the user has seen to by ending the session — switching control off, or restoring it
        in the latch's repair issue —, but what goes with the session itself."""
        self._clear_stopped_heating()  # S-10
        self._delete_hand_back_issue(HAND_BACK_LINK)  # a lost link's (Y1)
        self._read_back_wait_since = None  # nothing waits (Z4-10)
        self._delete_read_back_issue()
        self._delete_ignored_issue()  # it goes with the session (Z4-11)
        self._delete_not_shown_issue()  # and so does this one (Z4R2-03)
        self._end_heat_sign()  # and "no sign the boiler heats" (decision 2 of 0.2.3)
        # And what the pump's signal showed (W64, R5; W9).
        self._boiler_pause = self._pump_seen = PauseState()

    def _end_settled_session(self) -> None:
        """The session ends by the user's hand: the monitor's issue, or its note, goes with it
        (answer I)."""
        self._end_session()
        self._delete_monitor_issue()

    def _end_session(self) -> None:
        """A new session starts fresh (a pending hand-back and its alarm belong to the unit, not
        the session), but for each guard's one rewrite, kept for its day (provisional, K4). A
        latch goes with the session, and its repair issue with it; so does a target ignored from
        the start, which the new session tries again. The setpoint another controller showed at
        that latch goes to the new session alone: still held, control steps aside again (W32)."""
        now = dt_util.utcnow().timestamp()
        outside = self._outside_setpoint()
        self._session = _Session(loop=new_session(self._session.loop, now, after_outside=outside))
        self._second.new_session()  # W32: a circuit given back alone is tried again
        self._probe_noted = None
        self._delete_lowest_water_issue()  # what the last session found went with it (W32)
        self._writer = None
        self._setpoint_through = None  # I23.5: a carry rests on this session's writes only
        self._baseline = None
        self._external_seen_on = False
        self._external_renew = False
        self._external_unseen_since = None
        self._forget_last_command()
        self._report_latched(anew=False)
        self._coordinator.schedule_control_save()

    def _outside_setpoint(self) -> float | None:
        """The setpoint, in °C, another controller showed when control stepped aside from it, as
        the latch keeps it (``_note_step_aside``). ``None`` without such a latch, for one found on
        another target — heating on/off, the relay, the external-control switch —, and where the
        value kept is no temperature."""
        control = self._session.loop.control
        if not control.latched or ControlAlarm.OUTSIDE_CHANGE.value not in control.latched_by:
            return None
        seen = self._step_aside_seen or {}
        entity = self.options.confirmed_entity
        if not entity or seen.get("target") != entity:
            return None
        number, _, unit = seen.get("value", "").partition(" ")
        if unit not in TemperatureConverter.VALID_UNITS:
            return None
        try:
            value = float(number)
        except ValueError:
            return None
        return TemperatureConverter.convert(value, unit, "°C") if math.isfinite(value) else None

    def _forget_last_command(self) -> bool:
        """A session ended for a reason other than a stop's own hand-back: its last command is
        not to be given again. Whether there was one; the caller stores it."""
        if self._stopping or self._last_command is None:
            return False
        self._last_command = None
        self._command_stored = None
        return True

    # --- the step -------------------------------------------------------------------------

    async def _async_tick_locked(self, now: float) -> None:
        if not self.options.configured:
            return
        try:
            if not self._for_another:  # the unit that runs it follows the store (PB-16)
                await self._async_follow_store(now)
            await self._async_step(now)
        except Exception:
            count_failed(self._hass, "control_step")
            # A lasting error is logged once with its trace, then at DEBUG (P-24).
            first = not self._step_failing
            self._step_failing = True
            if first:
                _LOGGER.exception("The control step failed; handing control back")
            else:
                _LOGGER.debug("The control step failed again", exc_info=True)
            newly = not self._session.failed or ControlAlarm.CONTROL_ERROR not in (
                self._session.alarms
            )
            self._session.failed = True
            self._session.alarms.add(ControlAlarm.CONTROL_ERROR)
            if newly:
                # Stored before the hand-back is tried: the error outlives a crash (C10), and
                # keeps a last command still stored from being given again (decision 3).
                await self._coordinator.async_save_control_now()
            try:
                await self._async_hand_back_now(now, after_error=True)
            except Exception:
                count_failed(self._hass, "hand_back")
                if first:
                    _LOGGER.exception("Handing control back after an error failed")
                else:
                    _LOGGER.debug("Handing control back after an error failed again", exc_info=True)
                if self._holding or self._hand_back_pending:
                    # The hand-back itself failed: still owed, stored below, and tried again a
                    # minute after this step's attempt — never at every step (TB-02). A step
                    # that made none — its minute not yet over, something after it raising —
                    # must not put the retry off (L1).
                    self._hand_back_pending = True
                    if self._hand_back_tried_at == now:
                        self._hand_back_retry_at = now + HAND_BACK_RETRY_S
            # I28.4: the mixing valves handed back too, and the circuit the boiler mixes itself
            # (W32) — neither raises.
            await self._mixing.async_hand_back()
            await self._second.async_hand_back(now=now)
            try:
                self._tell_second_owed(now, held=False)
            except Exception:
                count_failed(self._hass, "repairs_raised")
                _LOGGER.debug("Could not tell of the mixed circuit's hand-back", exc_info=True)
            if self._forget_last_command():
                # Only now: the hand-back judges its release against it (PB-04).
                await self._coordinator.async_save_control_now()
            try:
                # Decision 7 (Y1): the hand-back an internal error causes raises its issue.
                self._report_hand_back_issue(HAND_BACK_ERROR)
            except Exception:
                count_failed(self._hass, "repairs_raised")
                _LOGGER.debug("Could not raise the internal error's repair issue", exc_info=True)
            self._coordinator.schedule_control_save()
            # W64: control stopped, and what a failed step saw is not known: nothing counts on.
            self._boiler_pause = self._pump_seen = PauseState()
            try:
                self._end_guard_told()  # W61: handed back, the guard holds nothing
            except Exception:
                count_failed(self._hass, "repairs_raised")
                _LOGGER.debug("Could not end what the open valves' limit tells", exc_info=True)
            self._tell_valve_writer(None)  # W9: nothing known, so no valve is held on
            self._status = replace(
                self._status,
                blockers=tuple(dict.fromkeys((*self._status.blockers, "control_error"))),
                mode=ControlMode.NOT_ALLOWED,
                alarms=frozenset(self._alarms()),
                hand_back_check=self._hand_back_check(),
                frost_protection_by=self._frost_protection_shown(),
                no_heat=no_heat(ControlMode.NOT_ALLOWED, (), self._status.no_heat),
                boiler_pauses=self._boiler_pauses_shown(),
                cutoff_holds=False,  # W33: handed back, control holds nothing off
                second_circuit=self._second.status(),
                water_source=None,  # W32: and gives no water
                setpoint_probe=None,  # nor probes the boiler
                setpoint_probe_value=None,
                boiler_lowest_water=None,
                guard=None,  # W61: nor is known what it would hold
                held=None,
                held_known=False,
                may_start=None,
                heat_wanted=None,
                boiler_called=None,  # handed back: no longer the plugin's call, whatever it was
                call_reason=CallReason.NOT_CONTROLLING.value,
                lock=None,
                pause_until=None,
                without_pause=None,
                held_valves=self._valves_held,
            )
        else:
            read_worked(self._hass, "control_step")
            if self._step_failing:
                self._step_failing = False
                if self._session.failed:
                    _LOGGER.info(
                        "The control step works again; control stays stopped until the control "
                        "switch is switched off and on"
                    )
                else:
                    _LOGGER.info("The control step works again")
        # I22.19: a restart waiting while control no longer holds the boiler — after a step, a
        # failed one and its hand-back included — gets no duration.
        self._follow_interface_restarts()
        status = self._status
        self._tell_decider(None if not status.held_known else status.held is not None, now)

    async def _async_step(self, now: float) -> None:
        """One control step, in this order (the table in ``tests/integration/test_control.py``
        pins it, P-115): what the last run left owed and what may stop the step before any
        decision; then the decision and its writes — a hand-back's alone, or the command's —
        the restore, the relay; then the issues and alarms that follow, and the status."""
        if not await self._async_ready_to_decide(now):
            self._tell_valve_writer(None)
            return
        blockers = self.blockers(now)
        monitor_failed = "monitor_failed" in blockers
        # Home Assistant starting, or VT's settings not known yet, alone does not stop a command
        # kept or restored (decision 3).
        if self._enabled_now() and set(blockers) <= KEPT_IN_RECOGNITION and self._writer is None:
            self._writer = self._writer_factory(self._hass, self.options)
        zones = self._coordinator.link.zones()
        self._coordinator.record_rooms(zones, now)  # the rooms' history (I12.7b)
        snapshot = self._coordinator.transport.snapshot(now)
        # I19.3: hot water as control judges a draw — a run too long to be one is none.
        dhw = self._coordinator.draw_now(snapshot)
        self._note_draw(now, dhw)  # a draw keeps a third value from being judged (W6)
        self._watch_external(now)  # another controller switching it off steps aside at once
        self._follow_off_hold(now, blockers)  # I26.2: the hold of VT's "off" this step applies
        session = self._session
        before = session.loop
        out, blockers, confirmed = self._decide(now, snapshot, zones, blockers, dhw)
        takes = not out.hand_back and (out.setpoint is not None or out.heating is not None)
        if self._follow_after_decision and not takes:
            await self._async_follow_hand_back(now)
        if out.hand_back:
            self._note_blocker_release(out, blockers)  # stored with the hand-back, at once
            await self._async_hand_back_writes(now)
        else:
            await self._async_writes(out, now)
        await self._async_follow_mixing(now, out, self._flow(snapshot))
        await self._async_follow_second(now, out, dhw)
        self._show_second_lost(self._second.lost if self.enabled else None)
        await self._follow_restore(now, blockers, out.hand_back)
        if self._relay_path:
            await self._async_follow_relay(now, out)
        self._follow_step_issues(now, out, monitor_failed)
        self._follow_stopped_heating(now, blockers)
        self._follow_vt_command_issue()
        self._follow_frost(now, zones)
        self._follow_curve_too_low(out.decision)
        unknown = self._unknown_zones(now, zones)
        self._follow_no_zone_known(now, out.decision)
        self._coordinator.report_silent_rooms(silent_rooms(session.loop.control.zones, now))
        self._follow_read_back_wait(now, out.decision.reasons)
        self._follow_outdoor_lost(now)
        self._follow_decision_alarms(now, out, monitor_failed)
        self._follow_heat_sign(now, snapshot, out, dhw)
        self._follow_boiler_pause(now, snapshot, out, dhw)
        self._follow_link_issue()
        ignored = self._follow_target_alarms(out)
        self._follow_ignored_no_heat()
        self._follow_not_shown(out)
        self._follow_lowest_water()
        self._journal_probe(now, out, before, confirmed)
        if out.events or _memory_moved(before, session.loop):
            # The alarm behind a latch; the values from before the plugin and the fall-backs
            # without a trace a later judgement rests on.
            await self._coordinator.async_save_control_now()
        setpoint_check, heating_check = self._checks()
        relay_state, relay_shown, heats, confirmation = self._relay_status(now, snapshot)
        self._follow_relay_issues(now, zones, out)
        gives_no_heat = no_heat(
            out.decision.mode,
            out.decision.reasons,
            self._status.no_heat,
            # Hot water only where it takes the rooms' heat (I6, decision 8).
            hot_water=self._coordinator.dhw_takes_heat(snapshot),
            writes_stopped=out.blocked,
            starting=bool(blockers) and set(blockers) <= KEPT_IN_RECOGNITION,
            rooms_calling=_rooms_calling(
                out.decision, session.loop.control, {z.zone_id for z in zones if z.valve_held}
            ),
            pause=self._boiler_pause.holds,
            pause_waited=self._boiler_pause.waited,
            gap_over=self._gap_over(now),
        )
        self._follow_gap(now, out.decision, gives_no_heat)
        self._follow_valve_guard(now, zones, out, gives_no_heat)
        # W9: last before the status, which shows what the writer then holds.
        self._valves_followed = {(r.room_id, r.circuit): r for r in out.decision.rooms}
        self._tell_valve_writer(lambda: self._house_seen(now, snapshot, zones, out, dhw))
        self._status = ControlStatus(
            configured=True,
            enabled=self.enabled,
            blockers=blockers,
            mode=out.decision.mode,
            reasons=tuple(r.value for r in out.decision.reasons),
            requested=session.loop.setpoint.written,
            target=out.decision.target,
            heating_on=out.heating_on,
            read_back=confirmed,
            setpoint_check=setpoint_check,
            heating_check=heating_check,
            last_change_at=self._last_change_at,
            hand_back_at=self._hand_back_at,
            alarms=frozenset(self._alarms()),
            latched_by=session.loop.control.latched_by if session.loop.control.latched else (),
            unknown_zones=unknown,
            room_sensor_lost_zones=tuple(z.zone_id for z in zones if z.room_sensor_lost),
            writes_stopped=out.blocked,
            hand_back_check=self._hand_back_check(),
            monitor_failed_since=self._coordinator.monitor_failed_since,
            frost_protection_by=self._frost_protection_shown(),
            ignored_targets=ignored,
            unconfirmed_targets=out.unconfirmed,
            correction=out.decision.correction,
            curve_outdoor=out.decision.effective_outdoor,
            outdoor_mean=session.loop.control.outdoor.average,
            outdoor_now=session.loop.control.outdoor.current,
            outdoor_source=session.loop.control.outdoor.source.value,
            outdoor_mean_hours=self._outdoor_hours,
            outdoor_effective=session.loop.control.outdoor.effective,
            outdoor_left_out=_left_out_kind(self._outdoor_rejection),
            outdoor_left_out_since=_left_out_since(self._outdoor_rejection),
            activation_at=self._vt_delay_end(now),
            relay_state=relay_state,
            relay_check=relay_shown,
            boiler_heats=heats,
            confirmation=confirmation,
            blocked_by=self._blocked_by(),
            unknown_alarms=self._unknown_alarms(),
            **self._call_shown(now, zones, out.decision),
            no_heat=gives_no_heat,
            boiler_pauses=self._boiler_pauses_shown(),
            mixing=self._mixing.status(),
            second_circuit=self._second.status(),
            water_source=None if out.blocked else out.decision.water_source,
            **self._probe_shown(out),
            cutoff=out.decision.cutoff,
            cutoff_holds=_holds_by_cutoff(out),
            **self._held_shown(out),
            held_valves=self._valves_held,
        )

    async def _async_follow_mixing(self, now: float, out: LoopOutput, flow: float | None) -> None:
        """I28.4: the mixing valves after the boiler's command — driven while control holds the
        boiler, nothing new in the recognition period or a step without a command, handed back
        once control lets go; a drive taking its entity stores A's target found at once. W58:
        ``flow``, the boiler's measured water; hot water counts for the valves only where it takes
        the heat from the rooms ("Hot water has priority"), and not for ever (``_valves_draw``)."""
        if not self._mixing.configured:
            return
        decision = out.decision
        hot_water, believed = self._valves_draw(now)
        controlling = self._session.loop.control.controlling and not out.hand_back
        command = decision.command
        await self._mixing.async_step(
            now,
            decision.mixing,
            controlling=controlling,
            deciding=command is not None,
            recognition=Reason.ZONES_RECOGNITION in decision.reasons,
            heating=command is not None and command.ch_enable,
            flow=flow,
            step=decision.step,
            hot_water=hot_water,
            setpoint=None if command is None else command.setpoint,
            hot_water_believed=believed,
        )
        alarms = self._session.alarms
        raised = self._mixing.safety_alarms() if controlling else set()
        for cause, alarm in _SAFETY_ALARM.items():
            if cause in raised:
                alarms.add(alarm)
            else:
                alarms.discard(alarm)
        self._follow_mixing_range(now)
        if self._mixing.took:
            await self._coordinator.async_save_control_now()
        elif self._mixing.held != self._mixing_held:
            self._coordinator.schedule_control_save()
        self._mixing_held = self._mixing.held

    async def _async_follow_second(self, now: float, out: LoopOutput, dhw: bool | None) -> None:
        """W32 (R6.3): the circuit the boiler mixes itself, after the boiler's own command — set
        while control holds the boiler, nothing new in the recognition period or a step that
        decides nothing, handed back once control lets go. It starts only once a write of the
        boiler's own was made and stored: a crash then hands both back. Taking its entities, and a
        fault, are stored at once; a hand-back that failed, or is owed for long, is told."""
        second = self._second
        if not second.configured and not second.unsettled and self._second_owed is False:
            return
        held = self._session.loop.control.controlling and not out.hand_back
        if held and (out.blocked or not (self._holding or second.holding)):
            self._tell_second_owed(now, held=held)
            return  # another controller has the boiler, or it is not taken yet
        fault = second.fault
        await second.async_step(
            now,
            out.decision.second,
            controlling=held,
            recognition=Reason.ZONES_RECOGNITION in out.decision.reasons,
            dhw=dhw,
            boiler_fault=Reason.BOILER_FAULT in out.decision.reasons,
            guard_off=out.decision.guard.status in GUARD_STOPS,
        )
        failing, alarms = self._session.failing, self._session.alarms
        if second.write_failed and (held or second.owes):
            failing.add(SECOND_CIRCUIT)
            alarms.add(ControlAlarm.WRITE_FAILED)
        elif SECOND_CIRCUIT in failing:
            failing.discard(SECOND_CIRCUIT)
            if not failing:
                alarms.discard(ControlAlarm.WRITE_FAILED)
        stored = second.stored()
        if second.took or second.fault is not fault:
            self._second_stored = stored
            await self._coordinator.async_save_control_now()
        elif stored != self._second_stored:
            self._second_stored = stored
            self._coordinator.schedule_control_save()
        self._tell_second_owed(now, held=held)

    def _tell_second_owed(self, now: float, *, held: bool) -> None:
        """W32: the hand-back of the circuit the boiler mixes itself, told as the boiler's own is
        — the alarm and the fixable issue — until it is done: given up, at once; owed for
        ``SECOND_OWED_S`` — while control holds the boiler (``held``), only one owed through
        entities of its own, beside those control sets now; and, while it does not, once a write of
        it failed. A write that fails right after the start is not told for ``START_GRACE_S``: its
        device may still be connecting (P-50)."""
        second = self._second
        if not (second.gave_up or second.left_owed or (second.owes and not held)):
            told: bool | None = False
            self._second_owed_since = None
        else:
            since = self._second_owed_since = clock_start(self._second_owed_since, now)
            failed = not held and (second.write_failed or second.left_failed)
            failed = failed and now - self._started_at >= START_GRACE_S
            due = second.gave_up or failed or now - since >= SECOND_OWED_S
            told = True if due else self._second_owed
        debts = second.debts(controlling=held) if told else ()
        if told is not self._second_owed or debts != self._second_debts:
            self._second_owed, self._second_debts = told, debts
            self._report_owed()

    def _follow_mixing_range(self, now: float) -> None:
        """W41: the circuits whose controller cannot close, each told once that has lasted
        ``MIXING_RANGE_S`` while control is on."""
        wrong = self._mixing.cannot_close() if self.enabled else {}
        since = {cid: clock_start(self._mixing_range_since.get(cid), now) for cid in wrong}
        self._mixing_range_since = since
        self._show_mixing_range(
            {cid: low for cid, low in wrong.items() if now - since[cid] >= MIXING_RANGE_S}
        )

    async def _async_ready_to_decide(self, now: float) -> bool:
        """Before any decision: a hand-back the last run left owed is followed first — unless
        decision 3's restore comes first, or a relay's waits for the step's command (R9); a unit
        left only to hand back does nothing more; and until the switch restores the user's
        choice, nothing is decided (answer K). A hand-back owed through the route the boiler was
        taken with is followed first, by the unit built for it, and goes once it is done.
        Whether the step goes on to decide."""
        self._follow_after_decision = False
        if await self._async_carry_lapsed(now):
            return False  # the restore gave way: its hand-back went first, the next step decides
        await self._async_follow_earlier(now)
        if (
            self._hand_back_pending
            and not self._session.loop.control.controlling
            and self.options.configured
            and not self._restore_pending  # decision 3: the restore comes first
            # R9: a relay's owed hand-back waits for the step's command, which folds it.
            and not (self._relay_path and not self.hand_back_only)
        ):
            if self._enabled_now() and not self.hand_back_only:
                # PB-31: control is on — the step's decision may take the boiler, and its first
                # write folds the debt; followed after the decision only where it does not, so a
                # retry and a retake never go out in one step.
                self._follow_after_decision = True
            else:
                await self._async_follow_hand_back(now)
        if self.hand_back_only:
            if self._second.unsettled:  # W32: what the last run held of the circuit it mixes
                await self._second.async_hand_back(now=now)
                if (stored := self._second.stored()) != self._second_stored:
                    self._second_stored = stored
                    self._coordinator.schedule_control_save()
            self._tell_second_owed(now, held=False)
            self._report_owed()
            return False
        if not self._restored and not self._enabled_now():
            if now - self._started_at < RESTORE_WAIT_S:
                return False  # the switch has not restored the user's choice yet: decide nothing
            # The switch never came (disabled in Home Assistant): control counts as off, and
            # so does the wish from now on (answer K).
            _LOGGER.info("The control switch did not restore its state: control is off")
            self._restored = True
            self._coordinator.schedule_control_save()
        return True

    async def _async_carry_lapsed(self, now: float) -> bool:
        """I23.5 (R3.3): before anything is written, a restore taken up by a carry checks the
        carry's age. Past its window the boiler's device may have let go by itself: the carry's
        exception goes, and today's rules after a restart apply — with the control section
        unchanged decision 3's restore goes on; changed, the restore gives way, and the owed
        hand-back is made now (R3.5: whole while it may still be). Whether it gave way."""
        carry = self._restore_carry
        if carry is None:
            return False
        if not self._restore_pending:
            self._restore_carry = None  # done, or given way: nothing left to check
            return False
        if carry_fresh(carry[0], self._hass.loop.time(), carry[1]):
            return False
        self._restore_carry = None
        if self._taken_as_now:
            _LOGGER.info(
                "The settings save's carry lapsed before the first write; the last command is "
                "given again as after a restart"
            )
            return False
        _LOGGER.info(
            "The settings save's carry lapsed before the first write; the owed hand-back goes "
            "first, then control decides afresh"
        )
        self._restore_pending = False
        self._restore_command = None
        if self._hand_back_pending and not self._session.loop.control.controlling:
            await self._async_try_hand_back(now)
        self._coordinator.schedule_control_save()
        return True

    async def _async_follow_earlier(self, now: float) -> None:
        """One step of the unit that hands back through the route the boiler was taken with, as
        its own clock would run it; once nothing is owed there, it is let go — what it stored
        with this unit's state goes with it, and control may take the boiler at this very
        step."""
        earlier = self._earlier
        if earlier is None:
            return
        async with earlier._lock:
            if not (earlier._stopped or earlier._stopping):
                await earlier._async_tick_locked(now)
        if self._earlier_owes():
            return
        _LOGGER.info("The hand-back through the route the boiler was taken with is done")
        earlier._let_go_of_listeners()
        self._earlier = None
        if self._second_owed:
            self._report_owed()  # the boiler's own told until now: the circuit it mixes next
        await self._coordinator.async_save_control_now()

    def _decide(
        self,
        now: float,
        snapshot: BoilerSnapshot,
        zones: Sequence[ZoneState],
        blockers: tuple[str, ...],
        dhw: bool | None,
    ) -> tuple[LoopOutput, tuple[str, ...], float | None]:
        """The step's decision through the write guards, noting a step aside and a new latch —
        which may name a blocker of its own (answer O). The output, the blockers as they stand
        after it, and the read-back it saw."""
        session = self._session
        inputs = self._inputs(now, snapshot, zones, blockers)
        confirmed = self._confirmed()
        if session.loop.setpoint.baseline is not None:
            # Noted before the step: a timeout hand-back is released back to this value.
            self._baseline = session.loop.setpoint.baseline
        guard = session.loop.setpoint
        if self._hand_back_pending and self._release_probe is not None and guard.probe_held is None:
            # W32: the owed hand-back has not seen a probe's value leave the boiler yet, though a
            # reading showed another: where this step takes the boiler again, that value is the
            # plugin's own — never the one from before the plugin, nor another controller's.
            owed = replace(guard, probed=(now, self._release_probe))
            session.loop = replace(session.loop, setpoint=owed)
        was_latched = session.loop.control.latched
        before = session.loop
        setpoint_context, heating_context = self._contexts(now, dhw)
        installation = self._coordinator.config.installation.with_rooms([z.zone_id for z in zones])
        # The curve's outdoor mean (I13.8) from the rooms VT hands over.
        loop_config = with_rooms_curve(self.options, installation).loop
        self._outdoor_hours = loop_config.control.outdoor_time_constant_s / 3600.0
        session.loop, out = loop_step(
            session.loop,
            inputs,
            confirmed,
            loop_config,
            self._confirmed_heating(),
            setpoint_context=setpoint_context,
            heating_context=heating_context,
            grid=self._grid(),
            relay_seen=self._relay_seen(now) if self._relay_path else None,
        )
        # W32: what a hand-back of this step must see left; the decision to make it drops the probe.
        held = session.loop.setpoint.probe_held
        self._probe_noted = before.setpoint.probe_held if held is None and out.hand_back else held
        if GuardEvent.OUTSIDE_CHANGE in out.events:
            # Named by the latch issue.
            probed = GuardEvent.PROBE_NOT_FOLLOWED in out.events
            self._note_step_aside(before, session.loop, confirmed, probed)
        if session.loop.control.latched and not was_latched:
            self._latched_now()
            blockers = self.blockers(now)  # a latch may name a blocker of its own (answer O)
        return out, blockers, confirmed

    def _follow_step_issues(self, now: float, out: LoopOutput, monitor_failed: bool) -> None:
        """The issues a step's hand-back raises or control resuming clears: the monitor's own
        (V6), the lost link's (decision 7, Y1), and every hand-back issue once control holds the
        boiler again."""
        controlling = self._session.loop.control.controlling
        if out.hand_back and monitor_failed:
            self._report_monitor_failed(now)  # the session held the boiler
        elif self._monitor_issue_since is not None and controlling and not monitor_failed:
            self._note_monitor_recovered(now)  # control holds the boiler again
        if out.hand_back and Reason.BOILER_LINK_STALE in out.decision.reasons:
            self._report_hand_back_issue(HAND_BACK_LINK)  # decision 7 (Y1): the lost link's
        if controlling:
            for cause in tuple(self._hand_back_issues):
                self._delete_hand_back_issue(cause)  # control resumed

    def _follow_link_issue(self) -> None:
        """PB-14: the lost link's hand-back issue follows ``blocked_by`` — up whenever control is
        switched on, does not hold the boiler and the boiler link is lost: after a restart too,
        where Home Assistant brings it back inactive, and when control was switched on with the
        link already lost; it goes with control switched off, or counting as off, and once
        control holds the boiler again (``_follow_step_issues``)."""
        if self._blocked_by():
            if HAND_BACK_LINK not in self._hand_back_issues:
                self._report_hand_back_issue(HAND_BACK_LINK)
        elif not self.enabled:
            self._delete_hand_back_issue(HAND_BACK_LINK)

    def _follow_decision_alarms(self, now: float, out: LoopOutput, monitor_failed: bool) -> None:
        """The alarms the decision sets or clears, and those its guard events raise."""
        session = self._session
        decision = out.decision
        for flagged, alarm in (
            # Decision 3: nothing can ask for heat — every zone unknown after the recognition
            # period and the graces, or the zones known and VT's decision unknown (PB-03, I12).
            (self.enabled and decision.zones_unknown, ControlAlarm.NO_ZONE_KNOWN),
            # Not while a blocker keeps control from deciding: the blocker says why.
            (
                self.enabled
                and decision.vt_unknown
                and Reason.PRECONDITION not in decision.reasons,
                ControlAlarm.VT_DECISION_UNKNOWN,
            ),
            # Every topology, whenever the switch is on and the link is lost — whatever a
            # blocker, a latch or a restart shows (P-08): control hands back if it held the
            # boiler; stand-alone that stops heating, so the user is told.
            (self.enabled and out.decision.link_lost, ControlAlarm.BOILER_LINK_LOST),
            # The relay out of reach for five minutes while the switch is on (R6): no hand-back.
            (self.enabled and out.relay_unreachable, ControlAlarm.RELAY_UNREACHABLE),
            (out.decision.correction_at_limit, ControlAlarm.CORRECTION_AT_LIMIT),  # information
            (self._outdoor_suspect(), ControlAlarm.OUTDOOR_SENSOR_SUSPECT),  # left out
            (monitor_failed, ControlAlarm.MONITOR_FAILED),  # a blocker: control is handed back
        ):
            if flagged:
                session.alarms.add(alarm)
            else:
                session.alarms.discard(alarm)
        for event in out.events:
            raised = _EVENT_ALARM[event]
            if raised is not None:
                session.alarms.add(raised)

    def _follow_target_alarms(self, out: LoopOutput) -> tuple[str, ...]:
        """The alarms of each write target (P-09): ignored from the start — and while the latch
        for heating off or on ignored from the start, or a relay's "off" no longer taken, holds,
        a restart included — commands lost, and a confirmation missing. The targets shown as
        ignored."""
        session = self._session
        ignored = out.ignored
        latch = session.loop.control
        target = RELAY if self._relay_path else HEATING
        not_taken = any(cause in latch.latched_by for cause in _NOT_TAKEN)
        if latch.latched and not_taken and target not in ignored:
            ignored = (*ignored, target)
        # PB-32: a write-ignored latch, a restart included, keeps its alarm as its issue.
        kept = latch.latched and ControlAlarm.WRITE_IGNORED.value in latch.latched_by
        for flagged, alarm in (
            (bool(ignored) or kept, ControlAlarm.WRITE_IGNORED),
            (out.commands_lost, ControlAlarm.COMMANDS_LOST),  # information: sent again
            (bool(out.unconfirmed), ControlAlarm.CONFIRMATION_MISSING),  # information only
        ):
            if flagged:
                session.alarms.add(alarm)
            else:
                session.alarms.discard(alarm)
        return ignored

    async def async_reset_correction(self) -> None:
        """The "Reset comfort correction" button (answer J): the running session's correction to
        0 at once, with its "at limit" timer; the water is decided anew at the next step. No
        option is saved, nothing is reloaded or handed back; the rise may start again under its
        rules. While control does not hold the boiler the correction is already 0: nothing to
        do, and no error."""
        async with self._lock:
            if self._stopped or self._stopping:
                return
            loop = self._session.loop
            if not loop.control.controlling:
                return
            was = loop.control.correction
            self._session.loop = replace(loop, control=reset_correction(loop.control))
            self._status = replace(self._status, correction=0.0)
            self._session.alarms.discard(ControlAlarm.CORRECTION_AT_LIMIT)
            self._status = replace(self._status, alarms=frozenset(self._alarms()))
            _LOGGER.info("The comfort correction was reset by the user (it was %.1f K)", was)
        self._notify()

    async def _follow_restore(self, now: float, blockers: Sequence[str], handed_back: bool) -> None:
        """Decision 3: a restore still pending once the recognition period is over, or whose
        conditions failed — control switched off, a latch, an internal error, a blocker other
        than Home Assistant starting — gives way: the owed hand-back goes first (the core wrote
        nothing new in that step), and the next step decides. A blocker that stops it, where a
        hand-back stops heating, raises S-10's issue as for a session a blocker ended."""
        if not self._restore_pending:
            return
        control = self._session.loop.control
        blocked = [blocker for blocker in blockers if blocker not in KEPT_IN_RECOGNITION]
        failed = not self._enabled_now() or control.latched or self._session.failed or bool(blocked)
        if control.controlling and not failed:
            return  # the core holds it: the first write that goes through completes it
        if not failed and in_recognition(control.zones):
            return  # it waits for its write target or the boiler link
        self._restore_pending = False
        if self._relay_path and not failed:
            # R11: a relay not yet reported, or out of reach, never turns the restore into a
            # hand-back — control decides anew, and the relay gets its command when it returns.
            self._restore_gave_way = True
            _LOGGER.info(
                "The relay could not take the last command again within the recognition "
                "period; control decides anew and writes it once the relay is back"
            )
            self._coordinator.schedule_control_save()
            return
        _LOGGER.info(
            "The last command could not be given again after the restart; the owed hand-back "
            "goes first"
        )
        counting = [blocker for blocker in blocked if blocker not in _QUIET_BLOCKERS]
        if self.enabled and counting and self._stops_heating():
            self._stopped_by_blocker = True  # the session a restart carried over, ended (S-10)
        if self._hand_back_pending and not handed_back and not control.controlling:
            await self._async_try_hand_back(now)
        self._coordinator.schedule_control_save()

    def _follow_no_zone_known(self, now: float, decision: ControlDecision) -> None:
        """Decision 3's repair issue once every configured zone has been unknown for ten
        minutes — whatever control does: what it says follows what control does then — the
        usual "off", the hand-back to a working thermostat, or only the monitor — or, the zones
        known, once VT's decision has been unknown for as long while control acts on it (PB-03,
        I12: with control blocked, its blockers say why). It goes the step a zone or the helper
        answers again; a recognition period (VT reloading) decides nothing new, so it leaves the
        issue as it is."""
        watch = self._session.loop.control.zones
        if in_recognition(watch) and not no_zone_issue_due(watch, now):
            return
        kind: str | None = None
        acting = (
            Reason.ZONES_UNKNOWN in decision.reasons
            or Reason.VT_DECISION_UNKNOWN in decision.reasons
        )
        effect = "handed_back" if working_thermostat(self.options) else "off"
        if no_zone_issue_due(watch, now):
            kind = effect if acting else "monitor"
        elif vt_unknown_issue_due(watch, now) and acting:
            kind = f"vt_{effect}"
        self._coordinator.report_no_zone_known(kind)

    def _follow_read_back_wait(self, now: float, reasons: Sequence[Reason]) -> None:
        """Z4-10 (P-21): control switched on does not take the boiler until the gateway's setpoint
        read-back holds a value — a hand-back could never be seen to get through. Once that wait
        has lasted ``READ_BACK_WAIT_S`` with the read-back the reason control waits, a repair
        issue says so and what to check: an error where a hand-back stops heating, as nothing
        heats meanwhile, else a warning. It goes once the read-back has a value, control holds
        the boiler, or control is switched off; the unit stopping takes it too, and the next run
        raises it again while the wait lasts."""
        waiting = (
            self.enabled
            and gateway_read_back_confirms(self.options)
            and not self._session.loop.control.controlling
            and self._confirmed() is None
        )
        if not waiting:
            self._read_back_wait_since = None
            self._delete_read_back_issue()
            return
        since = clock_start(self._read_back_wait_since, now)  # a clock set back (C9)
        self._read_back_wait_since = since
        if (
            self._read_back_issue
            or Reason.READ_BACK_UNKNOWN not in reasons
            or now - since < READ_BACK_WAIT_S
        ):
            return
        stops = self._stops_heating()
        _LOGGER.warning(
            "Control is switched on but waits for the gateway's setpoint read-back, which has "
            "no value: the plugin does not take the boiler%s",
            "; with this installation nothing heats meanwhile" if stops else "",
        )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._read_back_issue_id(),
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if stops else ir.IssueSeverity.WARNING,
            translation_key=READ_BACK_WAIT_ISSUE,
        )
        self._read_back_issue = True

    def _read_back_issue_id(self) -> str:
        return f"{READ_BACK_WAIT_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _follow_outdoor_lost(self, now: float) -> None:
        """I14.11: while control holds the boiler and both outdoor readings — the sensor's and
        the weather entity's — have been missing for ``OUTDOOR_LOST_ISSUE_S``, a repair issue
        (warning) says what the water follows: the last reading, held until a given time; the
        last day's mean of the recorded readings; or the curve's value at −15 °C with too little
        recorded — its text following the source. While the outdoor sensor is left out (W40-D3 a),
        a text of its own says so and why, and names the mean as the weather entity's: the sensor
        may well read. It goes once a reading returns, and with control off."""
        control = self._session.loop.control
        outdoor = control.outdoor
        if outdoor.source not in _OUTDOOR_STAND_INS:
            self._outdoor_missing_since = None
            self._show_outdoor_lost(None)
            return
        since = clock_start(self._outdoor_missing_since, now)  # a clock set back (C9)
        self._outdoor_missing_since = since
        lost = self.enabled and control.controlling and now - since >= OUTDOOR_LOST_ISSUE_S
        self._show_outdoor_lost(outdoor if lost else None)

    def _show_outdoor_lost(self, outdoor: OutdoorState | None) -> None:
        source = None if outdoor is None else outdoor.source
        until = None
        if outdoor is not None and source is OutdoorSource.HELD and outdoor.updated_at is not None:
            hold = self.options.loop.control.outdoor_hold_s
            until = _local_minute(outdoor.updated_at + hold)
        left_out = None if source is None else _left_out_kind(self._outdoor_rejection)
        if (source, until, left_out) == self._outdoor_lost_issue:
            return
        issue_id = f"{OUTDOOR_LOST_ISSUE}_{self._coordinator.config_entry.entry_id}"
        if source is None:
            if self._outdoor_lost_issue != (None, None, None):
                ir.async_delete_issue(self._hass, DOMAIN, issue_id)
                _LOGGER.info("An outdoor temperature is read again: the curve follows it")
            self._outdoor_lost_issue = (None, None, None)
            return
        _LOGGER.warning(
            "No outdoor temperature from the %s: the water follows %s",
            "sensor or the weather entity"
            if left_out is None
            else "weather entity, and the outdoor sensor is left out",
            {
                OutdoorSource.HELD: f"the last reading until {until}",
                OutdoorSource.AVERAGE: "the last day's mean",
            }.get(source, "the cold-day value"),
        )
        self._outdoor_lost_issue = (source, until, left_out)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=f"{OUTDOOR_LOST_ISSUE}_{source.value}"
            + ("" if left_out is None else "_left_out"),
            translation_placeholders={
                **({"until": until} if until is not None else {}),
                **({"reason": self._left_out_text(left_out)} if left_out is not None else {}),
                # I14.13: the cold day's outdoor temperature in Home Assistant's unit; the makers'
                # usual stand-in (0 °C) is in the user guide (I15.5).
                "cold_day_outdoor": format_temperature(CURVE_REFERENCE_OUTDOOR_C, self._system),
            },
        )

    def _left_out_text(self, kind: str) -> str:
        """Why the outdoor sensor is left out (``_left_out_kind``), in Home Assistant's language —
        a coded text as the entities' attributes take theirs (P-39), kept with the alarm "outdoor
        sensor left out": only the outdoor-lost issue shows it."""
        from .entity import code_text  # imports this module itself

        alarm = f"alarm_{ControlAlarm.OUTDOOR_SENSOR_SUSPECT.value}"
        return code_text(self._coordinator, "binary_sensor", alarm, "reason", kind)

    def _delete_read_back_issue(self) -> None:
        if self._read_back_issue:
            self._read_back_issue = False
            ir.async_delete_issue(self._hass, DOMAIN, self._read_back_issue_id())

    def _follow_ignored_no_heat(self) -> None:
        """Z4-11: where a hand-back stops heating, nothing else heats the house while the boiler
        does not take the plugin's water temperature from the start of the session. Decision 6
        stays — control goes on with the information alarm, no hand-back, no block — and a
        repair issue at error level says the house is not heated and what to check. The relay
        has its own issue (``RELAY_IGNORED_ISSUE``); "heating off" or "heating on" not taken has
        the latch's (answer O; decision 4 of 0.2.3), whatever the hand-back's effect. It goes
        once the target takes the value after all, with the session, and with the unit."""
        loop = self._session.loop
        shown = (
            not self._relay_path
            and self.enabled
            and loop.control.controlling
            and loop.setpoint.ignored
            and self._stops_heating()
        )
        if not shown:
            self._delete_ignored_issue()
            return
        if self._ignored_issue:
            return
        _LOGGER.warning(
            "The boiler does not take a command of the plugin's, and with this installation "
            "nothing else heats the house: check the boiler's settings and the options"
        )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._ignored_issue_id(),
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=WRITE_IGNORED_ISSUE,
        )
        self._ignored_issue = True

    def _ignored_issue_id(self) -> str:
        return f"{WRITE_IGNORED_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _delete_ignored_issue(self) -> None:
        if self._ignored_issue:
            self._ignored_issue = False
            ir.async_delete_issue(self._hass, DOMAIN, self._ignored_issue_id())

    def _follow_not_shown(self, out: LoopOutput) -> None:
        """Z4R2-03: the setpoint's read-back has shown another value than the plugin's for five
        minutes — the device keeps its own, or the read-back is not the boiler's setpoint. Never
        judged by itself (a boiler's own limit stays clipped): the information alarm "confirmation
        missing" says it, and a repair issue — a warning, an error where a hand-back stops
        heating — says what to check. It goes once the value is read back, or control is switched
        off; the unit stopping takes it too."""
        if not (self.enabled and SETPOINT in out.not_shown):
            self._delete_not_shown_issue()
            return
        if self._not_shown_issue:
            return
        stops = self._stops_heating()
        _LOGGER.warning(
            "The boiler's setpoint read-back has not shown the plugin's value for 5 minutes; "
            "control goes on%s",
            "; with this installation the house may not get the heat it needs" if stops else "",
        )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._not_shown_issue_id(),
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if stops else ir.IssueSeverity.WARNING,
            translation_key=NOT_SHOWN_ISSUE,
        )
        self._not_shown_issue = True

    def _not_shown_issue_id(self) -> str:
        return f"{NOT_SHOWN_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _delete_not_shown_issue(self) -> None:
        if self._not_shown_issue:
            self._not_shown_issue = False
            ir.async_delete_issue(self._hass, DOMAIN, self._not_shown_issue_id())

    def _lowest_water_shown(self) -> float | None:
        """W32 (Q2): the boiler's own lowest water, °C, while its read-back shows it above the
        request."""
        guard = self._session.loop.setpoint
        shown = guard.last_kind is ReadKind.LOWEST_WATER and guard.blocked is None
        return guard.lowest_water if shown else None

    def _follow_lowest_water(self) -> None:
        """W32 (Q2, point 5): the boiler holds a lowest water of its own, above the request. A
        repair issue, information only, says its value and what may be set; it goes once the
        read-back shows the request, or control is switched off, steps aside or stops. A
        read-back that shows neither — hot water, a probe, none at all — leaves it as it is."""
        guard = self._session.loop.setpoint
        gone = (
            not self.enabled
            or guard.lowest_water is None
            or guard.blocked is not None
            or guard.last_kind is ReadKind.OURS
        )
        if gone:
            self._delete_lowest_water_issue()
            return
        lowest = self._lowest_water_shown()
        told = self._lowest_water_issue
        if lowest is None or (told is not None and abs(lowest - told) < LOWEST_WATER_MOVED_K):
            return
        if told is None:
            _LOGGER.info(
                "The boiler does not go below its own lowest water temperature, %.1f °C; control "
                "goes on",
                lowest,
            )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._lowest_water_issue_id(),
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=LOWEST_WATER_ISSUE,
            translation_placeholders={"value": format_temperature(lowest, self._system)},
        )
        self._lowest_water_issue = lowest

    def _lowest_water_issue_id(self) -> str:
        return f"{LOWEST_WATER_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _delete_lowest_water_issue(self) -> None:
        if self._lowest_water_issue is not None:
            self._lowest_water_issue = None
            ir.async_delete_issue(self._hass, DOMAIN, self._lowest_water_issue_id())

    def _journal_probe(
        self, now: float, out: LoopOutput, before: LoopState, read_back: float | None
    ) -> None:
        """W32: what a probe found, in the journal: the boiler's own lowest water beside the
        request, or a boiler that did not follow, what it showed beside what was asked for."""
        guard = self._session.loop.setpoint
        if GuardEvent.LOWEST_WATER_FOUND in out.events:
            self._coordinator.journal_lowest_water(now, guard.lowest_water, guard.written)
        if GuardEvent.PROBE_NOT_FOLLOWED in out.events:
            probe = before.setpoint.probe
            asked = None if probe is None else probe.value
            self._coordinator.journal_probe_not_followed(now, read_back, asked)

    def _probe_shown(self, out: LoopOutput) -> dict[str, Any]:
        """``ControlStatus``' fields of a probe running and of the boiler's own lowest water;
        none while another controller has the boiler."""
        probe = None if out.blocked else self._session.loop.setpoint.probe
        return {
            "setpoint_probe": None if probe is None else probe.phase.value,
            "setpoint_probe_value": None if probe is None else probe.value,
            "boiler_lowest_water": None if out.blocked else self._lowest_water_shown(),
        }

    def _follow_heat_sign(
        self, now: float, snapshot: BoilerSnapshot, out: LoopOutput, dhw: bool | None
    ) -> None:
        """Decision 2 of 0.2.3 (SB-01), the water paths: heating commanded — control holds the
        boiler with heating on, writing — while a zone calls, and for 30 minutes no sign of heat
        (``core/heat_sign.py``): the information alarm "no sign the boiler heats" and a warning
        repair issue, until a sign of heat or control is switched off. Never a hand-back. The
        relay path has its own proof (R12)."""
        if self._relay_path:
            return
        control = self._session.loop.control
        command = control.command
        if not self.enabled:
            self._heat_sign = HeatSignState()
        else:
            commanded = (
                control.controlling
                and command is not None
                # W32: over ESPHome the second circuit alone may be the one that heats.
                and (command.ch_enable or self._second.heating is not None)
                and not out.blocked
            )
            freshness = self._coordinator.freshness_limits()
            seen = HeatSignSeen(
                commanded=commanded,
                calling=out.decision.calling,
                flame=snapshot.flag(Signal.FLAME, freshness.get(Signal.FLAME)),
                flow=snapshot.number(Signal.FLOW, freshness.get(Signal.FLOW)),
                setpoint=self._heat_sign_setpoint(),
                dhw=dhw,
            )
            self._heat_sign = follow_heat_sign(self._heat_sign, seen, now)
        if not self._heat_sign.alarm:
            self._session.alarms.discard(ControlAlarm.BOILER_NOT_RESPONDING)
            self._delete_heat_sign_issue()
            return
        self._session.alarms.add(ControlAlarm.BOILER_NOT_RESPONDING)
        if self._heat_sign_issue:
            return
        _LOGGER.warning(
            "Heating has been on for %d minutes while a room asks for heat, and the boiler shows "
            "no sign of heating; control goes on",
            round(PROOF_WINDOW_S / MINUTE_S),
        )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._heat_sign_issue_id(),
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=NO_HEAT_SIGN_ISSUE,
            translation_placeholders={"minutes": f"{PROOF_WINDOW_S / MINUTE_S:.0f}"},
        )
        self._heat_sign_issue = True

    def _heat_sign_setpoint(self) -> float | None:
        """The flow setpoint the plugin last wrote (on the entity's grid where it has one), else
        the one it commands; the second circuit's water while that circuit alone heats (W32)."""
        loop = self._session.loop
        command = loop.control.command
        second = self._second.heating
        if command is not None and not command.ch_enable and second is not None:
            return second
        if loop.setpoint.written is not None:
            return loop.setpoint.written
        return None if command is None else command.setpoint

    def _heat_sign_issue_id(self) -> str:
        return f"{NO_HEAT_SIGN_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _end_heat_sign(self) -> None:
        """Control switched off, or the unit stopping: "no sign the boiler heats" counts afresh
        and its issue goes (its alarm goes with the session)."""
        self._heat_sign = HeatSignState()
        self._delete_heat_sign_issue()

    def _delete_heat_sign_issue(self) -> None:
        if self._heat_sign_issue:
            self._heat_sign_issue = False
            ir.async_delete_issue(self._hass, DOMAIN, self._heat_sign_issue_id())

    def _counts_pauses(self) -> bool:
        """W64: "Count the boiler's own pauses" is on; a change of it starts a new run."""
        return self._coordinator.config.installation.boiler.count_pauses

    def _follow_boiler_pause(
        self, now: float, snapshot: BoilerSnapshot, out: LoopOutput, dhw: bool | None
    ) -> None:
        """W64: the boiler's own pause, its pump standing (``core/boiler_pause.py``), on every
        write path, only with the user's switch on and control on. For "Gives no heat" alone:
        no decision, write, alarm or save reads it."""
        if not (self.enabled and self._counts_pauses()):
            self._boiler_pause = PauseState()
            return
        self._boiler_pause = follow_boiler_pause(
            self._boiler_pause, self._pause_seen(snapshot, out, dhw), now
        )

    def _pause_seen(self, snapshot: BoilerSnapshot, out: LoopOutput, dhw: bool | None) -> PauseSeen:
        """What tells of the boiler's own pause at this step."""
        freshness = self._coordinator.freshness_limits()
        return PauseSeen(
            heating=out.decision.mode in _PAUSES_IN and not out.blocked,
            flame=snapshot.flag(Signal.FLAME, freshness.get(Signal.FLAME)),
            pump=snapshot.flag(Signal.PUMP_RUNNING, freshness.get(Signal.PUMP_RUNNING)),
            dhw=dhw,
        )

    def _boiler_pauses_shown(self) -> str | None:
        """W64 (R8): whether the boiler's own pauses count yet; ``None`` with the switch off, and
        while control is off: "Gives no heat" is unavailable then."""
        if not (self.enabled and self._counts_pauses()):
            return None
        return pauses_shown(self._boiler_pause).value

    def _target_ready(self) -> bool:
        """The write target can take a command: on the entity path each entity written to is
        there with a value (a gateway's read-back tells for the gateway paths, P-21); on the
        relay path the relay shows a state (R11: a relay not yet reported waits)."""
        options = self.options
        if self._relay_path:
            relay = options.relay.entity
            state = self._hass.states.get(relay) if relay else None
            return state is not None and state.state not in UNAVAILABLE_STATES
        if options.write_path is not WritePath.ENTITY:
            return True
        targets = [options.setpoint_entity]
        if options.loop.ch_writes:
            targets.append(options.ch_entity)
        if options.hand_back is HandBack.SWITCH:
            targets.append(options.hand_back_entity)
        for entity in filter(None, targets):
            state = self._hass.states.get(entity)
            if state is None or state.state in UNAVAILABLE_STATES:
                return False
        return True

    def _unknown_zones(self, now: float, zones: Sequence[ZoneState]) -> tuple[str, ...]:
        """Zones whose state is not known: the known ones decide meanwhile (decision 3). A room
        whose temperature is not trusted is left out of the curve's judgement, with no alarm of
        its own (I12.10: the "blind room" alarm went)."""
        max_age = self.options.loop.control.zone_max_age_s
        return tuple(z.zone_id for z in zones if not z.is_known(now, max_age))

    def _alarms(self) -> set[ControlAlarm]:
        alarms = set(self._session.alarms)
        earlier = self._earlier
        if self._hand_back_failed or (earlier is not None and earlier._hand_back_failed):
            alarms.add(ControlAlarm.HAND_BACK_FAILED)
        if self._second_owed is True:
            alarms.add(ControlAlarm.HAND_BACK_FAILED)  # W32: of the circuit the boiler mixes
        if self._frost_alarm is True:
            alarms.add(ControlAlarm.HANDED_BACK_IN_FROST)
        if self.enabled and self._second.lost is not None:
            alarms.add(ControlAlarm.SECOND_CIRCUIT_LOST)  # W32: until off and on, or a save
        if self._lock_watch.on:
            alarms.add(ControlAlarm.VALVES_NOT_KNOWN)  # W61: never a session's, so no reaction
        if any(not_closed(self._valves_held)):
            alarms.add(ControlAlarm.VALVE_NOT_CLOSED)  # W9: nor is this one
        return alarms

    def _hand_back_check(self) -> str | None:
        """Where the last hand-back stands, as shown: the one owed through the route the boiler
        was taken with while it is."""
        earlier = self._earlier
        return earlier._hand_back_shown if earlier is not None else self._hand_back_shown

    def _unknown_alarms(self) -> frozenset[ControlAlarm]:
        """The alarms that cannot be judged now, their hour's hold over: shown unknown (S-16)."""
        if self._frost_alarm is None:
            return frozenset({ControlAlarm.HANDED_BACK_IN_FROST})
        return frozenset()

    def _blocked_by(self) -> tuple[str, ...]:
        """Decision 7 (Y1): an allow-listed alarm active while control is switched on and does not
        hold the boiler keeps it from writing — after the allow-list only the lost boiler link
        can (a latch and an internal error are cleared by switching off and on, a latch also in
        its repair issue; the monitor failing is a blocker). Control resumes by itself once the
        link has been fresh for a minute."""
        if (
            self.enabled
            and not self._session.loop.control.controlling
            and ControlAlarm.BOILER_LINK_LOST in self._session.alarms
        ):
            return (ControlAlarm.BOILER_LINK_LOST.value,)
        return ()

    # --- stopping with an alarm (V7: S-10, S-57, S-11) ------------------------------------

    def _frost_protection_shown(self) -> str | None:
        """Who keeps frost protection now, as the control switch shows it (S-57)."""
        shown = frost_protection_by(self.options, self._session.loop.control.controlling)
        return None if shown is None else shown.value

    def _stops_heating(self) -> bool:
        """A hand-back stops heating: nothing heats the house once control lets go — a relay
        resting "off" included, unless a thermostat in parallel heats (X8)."""
        return hand_back_stops_heating(self.options) is True

    def _follow_frost(self, now: float, zones: Sequence[ZoneState]) -> None:
        """S-57: while control does not hold the boiler where a hand-back stops heating, a room
        near freezing raises the alarm "handed back in frost" at the step that sees it, and it
        goes once every room with a known temperature is back at the release, or once control
        holds the boiler again. With no room known it cannot be judged: its last state holds for
        an hour, then it shows unknown — at once where nothing was known before (S-16, Y1).
        Information only: it never starts heating."""
        control = self.options.loop.control
        was = self._frost_alarm
        judged = handed_back_in_frost(
            zones,
            now,
            control.zone_max_age_s,
            heating_stops=self._stops_heating(),
            controlling=self._session.loop.control.controlling,
            active=was is True,
        )
        raised: bool | None = judged
        if self._frost_known_at is not None:  # a clock set back (C9, PB-28)
            self._frost_known_at = clock_start(self._frost_known_at, now)
        if judged is not None:
            self._frost_known_at = now
        elif (
            was is not None
            and self._frost_known_at is not None
            and now - self._frost_known_at < UNKNOWN_HOLD_S
        ):
            raised = was  # held (S-16)
        if raised is True and was is not True:
            _LOGGER.warning(
                "A room is near freezing while control does not hold the boiler, and with this "
                "installation nothing heats then: frost protection rests on the boiler's own"
            )
        elif was is True and raised is False:
            _LOGGER.info("No room is near freezing any more, or control holds the boiler again")
        elif was is not None and raised is None and self._frost_known_at is not None:
            _LOGGER.info(
                "No room has been known for an hour: the alarm 'handed back in frost' shows unknown"
            )
        self._frost_alarm = raised

    def _follow_curve_too_low(self, decision: ControlDecision) -> None:
        """G11 B: the comfort correction at its limit for 3 h with rooms still short — the
        information alarm, and a warning repair issue naming those rooms and the possible
        causes: the heating curve too low, the room's radiator too small for it, the room losing
        heat. With most rooms short the curve comes first; with fewer, the radiator and the heat
        loss (additions 2 and 3). The correction holds at its limit. The issue goes once the
        correction falls below its limit, no room is short, or control is switched off."""
        at_limit = self.enabled and self.options.configured and decision.correction_at_limit
        key = CURVE_TOO_LOW_ISSUE if decision.most_short else ROOM_SHORT_KEY
        self._show_curve_too_low(decision.short_zones if at_limit else (), key)

    def _show_curve_too_low(self, rooms: Sequence[str], key: str = CURVE_TOO_LOW_ISSUE) -> None:
        shown = (tuple(rooms), key if rooms else "")
        if shown == self._curve_issue_shown:
            return
        issue_id = f"{CURVE_TOO_LOW_ISSUE}_{self._coordinator.config_entry.entry_id}"
        self._curve_issue_shown = shown
        if not rooms:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            return
        names = ", ".join(self._coordinator.link.zone_names(rooms))
        limit = self.options.loop.control.correction_max_k
        _LOGGER.warning(
            "The comfort correction has been at its limit of %g K for three hours and %s is "
            "still short: the heating curve too low, the radiator too small, or the room "
            "losing heat",
            limit,
            names,
        )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            # ``entities``: the zones' entity IDs, for automations and checks; the text names
            # them by ``zones``.
            # I14.13: the limit and the day's rise in Home Assistant's unit.
            translation_placeholders={
                "zones": names,
                "entities": ", ".join(rooms),
                "limit": format_difference(limit, self._system),
                "correction_day": format_difference(CORRECTION_DAY_K, self._system),
            },
        )

    # --- the guard of open valves, told (W61) ---------------------------------------------

    @property
    def _guard_on(self) -> bool:
        """W61: the guard of open valves is switched on, its stored values usable or not."""
        guard = self.options.loop.control.valve_guard
        return guard is not None and guard.on

    @property
    def lock_told(self) -> LockTold | None:
        """R11: the lock's alarm in words, while it is on."""
        return self._lock_told

    @property
    def small_rooms(self) -> frozenset[str]:
        """W66: the rooms the user marked as too small to heat alone — the list, whichever marks
        count now —, while the limit of open valves holds heating: on, its stored values usable.
        None for a unit that only hands back."""
        guard = self.options.loop.control.valve_guard
        unusable = self.options.valve_guard_problem is not None
        if self.hand_back_only or guard is None or not guard.on or unusable:
            return frozenset()
        return frozenset(guard.small_rooms)

    @property
    def near_freezing(self) -> tuple[str, ...]:
        """W67: the rooms near freezing now, those that keep the limits too, sorted; none with the
        limit of open valves off."""
        watches = self._session.loop.control.near_freezing
        return tuple(sorted(room for room, watch in watches.items() if watch.near))

    def near_freezing_told(self, now: float) -> dict[str, bool | None]:
        """W67: each room followed: near freezing or not by a real reading of the last hour;
        ``None``, not known, without one. Empty with the limit of open valves off."""
        return told_near(self._session.loop.control.near_freezing, now)

    @property
    def limits_lifted_by(self) -> tuple[str, ...] | None:
        """W67: the rooms near freezing that lift the limits now (``GuardState.lifted_by``), sorted;
        none while the limits count, and while control does not set the boiler's heating: the limits
        hold nothing then, so nothing is lifted. ``None``, not known: before the first step, after
        a failed one, and while control waits for data, its last command standing meanwhile."""
        status = self.status
        if status.guard is None or not status.held_known:
            return None
        if status.may_start is None:
            return ()
        return status.guard.lifted_by

    def _held_shown(self, out: LoopOutput) -> dict[str, Any]:
        """``ControlStatus``' fields of what the plugin holds back: nothing while control hands
        back or another controller has the boiler; not known while control waits for data, its last
        command standing meanwhile."""
        decision = out.decision
        sets = not out.hand_back and not out.blocked
        known = decision.mode is not ControlMode.WAITING_DATA
        # W4: the pause only where a call would heat otherwise: control on, not waiting for data.
        pauses = sets and decision.may_start is not None
        return {
            "guard": decision.guard,
            "held": decision.held if sets else None,
            "held_known": known,
            "may_start": decision.may_start if sets else None,
            "heat_wanted": decision.heat_wanted if known else None,
            "lock": self._lock_watch.cause if self._lock_watch.on else None,
            "pause_until": decision.pause.until if pauses else None,
            "without_pause": decision.without_pause if pauses else None,
        }

    def _tell_decider(self, held: bool | None, now: float) -> None:
        """R24: what VT's question is answered from now on: whether the plugin holds heating back;
        ``None``, it does not know. A unit that only hands back holds nothing."""
        decider = self._coordinator.boiler_decider
        if decider is not None and not (self.hand_back_only or self._for_another):
            decider.follow(held, now)

    def _follow_valve_guard(
        self, now: float, zones: Sequence[ZoneState], out: LoopOutput, gives_no_heat: NoHeat
    ) -> None:
        """R11: the lock's alarm, its issue and its event, a valve or relay lost, and the rooms
        held for an hour — told only while control sets the boiler's heating: switched off, handed
        back or beside another controller the guard holds nothing, so all of it ends. Information:
        the guard holds the heating by itself."""
        if not self._guard_on:
            return
        guard = out.decision.guard
        control = self._session.loop.control
        self._openings_lost = follow_lost(self._openings_lost, guard.not_known, now)
        if not control.controlling or out.hand_back or out.blocked:
            self._lifted = False  # nothing holds, so nothing is lifted
            self._end_guard_told()
            return
        self._note_lifted(guard.lifted_by)
        self._lock_watch = follow_lock(
            self._lock_watch, guard, self._openings, out.decision.unread_ways, now
        )
        if self._lock_watch.on:
            self._tell_lock(now, guard, zones)
        else:
            self._tell_lock_over()
        told = self._lock_watch.cause.devices if self._lock_watch.on else ()
        self._show_opening_lost(lost_openings(self._openings_lost, now, told))
        # W66, W67 (F6): a room the user marked as too small to heat alone waits as the mark says,
        # so its wait is never a warning (the owner, 2027-01-01). By the user's list, not the
        # marks that count at this step: those may stop for a moment.
        marked = self.small_rooms
        waiting = []
        for zone in zones:
            if zone.zone_id in marked:
                continue
            _, asks = control.asked.get(zone.zone_id, (now, False))
            waiting.append(
                WaitingRoom(
                    zone.zone_id,
                    asks=asks or zone.zone_id in guard.lock_rooms,
                    short_k=zone.deficit,
                    trusted=zone.temperature is not None and not zone.room_sensor_lost,
                    cycle_s=zone.cycle_s,
                )
            )
        self._long_hold = follow_long_hold(
            self._long_hold,
            waiting,
            now,
            holds=self._guard_gap(now, out.decision, gives_no_heat),
            heating=control.heats_rooms,
            would_call=self._vt_would_call,
        )
        self._show_held_long(long_held(self._long_hold, now), guard)

    def _note_lifted(self, rooms: tuple[str, ...]) -> None:
        """W67: a debug line as rooms near freezing lift the limits, and as the limits are back: a
        relay in VT's cycle does both every few minutes."""
        if rooms and not self._lifted:
            _LOGGER.debug("The limits on heating are ignored near freezing: %s", ", ".join(rooms))
        elif self._lifted and not rooms:
            _LOGGER.debug("The limits on heating count again: no room near freezing lifts them")
        self._lifted = bool(rooms)

    def _gap_over(self, now: float) -> bool:
        """R20: "VT does not call" has lasted over ``HOLD_BRIDGE_S`` since the gap's hold, or VT's
        delay in it, ended: what comes next is no part of it."""
        return self._gap_seen_at is not None and now - self._gap_seen_at > HOLD_BRIDGE_S

    def _follow_gap(self, now: float, decision: ControlDecision, gives_no_heat: NoHeat) -> None:
        """When the gap of "Gives no heat" last went on by itself, after this step; a moment later
        than now — the clock set back — counts from now."""
        if not gives_no_heat.gap:
            self._gap_seen_at = None
        elif self._gap_seen_at is None or not _GAP_GOES_ON.isdisjoint(decision.reasons):
            self._gap_seen_at = now
        else:
            self._gap_seen_at = min(self._gap_seen_at, now)

    def _guard_gap(self, now: float, decision: ControlDecision, gives_no_heat: NoHeat) -> bool:
        """R11: the guard holds, or VT waits its activation delay after such a hold in the same
        gap of heat (``NoHeat.gap``); the few steps between the two, ``HOLD_BRIDGE_S`` at most,
        belong to it, and so does the least pause after heating (W4) where it goes on after such a
        hold — alone it begins no hour. Not while the outdoor cut-off or the boiler's own fault
        keeps heating off too: a lower limit would bring the rooms no heat then."""
        if decision.cutoff.holding or decision.mode is ControlMode.BOILER_FAULT:
            self._hold_seen_at = None
            return False
        if decision.guard.holding:
            self._hold_seen_at = now
            return True
        seen = self._hold_seen_at
        if seen is None or not gives_no_heat.gap:
            self._hold_seen_at = None
            return False
        goes_on = decision.pause.pausing or Reason.ACTIVATION_DELAY in decision.reasons
        seen = now if goes_on else min(seen, now)
        within = now - seen <= HOLD_BRIDGE_S
        self._hold_seen_at = seen if within else None
        return within

    def _tell_lock(self, now: float, guard: ValveGuardState, zones: Sequence[ZoneState]) -> None:
        """R11: the lock's alarm while it is on: its words followed, its issue with them, and its
        event and log line once, at its start. The sum is the one of the lock: it stays as it was
        while the lock is away for a few minutes."""
        before, cause = self._lock_told, self._lock_watch.cause
        link, names = self._coordinator.link, self._coordinator.config.circuit_names
        # A room near freezing, by the bounds of "handed back in frost"; not judged: as before.
        frost = handed_back_in_frost(
            zones,
            now,
            self.options.loop.control.zone_max_age_s,
            heating_stops=True,
            controlling=False,
            active=before is not None and before.frost,
        )
        if before is None or guard.status is GuardStatus.LOCKED:
            total, limit = shown_sum(guard.told_pct), _whole(guard.start)
        else:
            total, limit = before.sum_pct, before.limit_pct
        told = LockTold(
            rooms=tuple(link.zone_names(cause.rooms)),
            valves=tuple(self._device_name(device) for device in cause.devices),
            circuits=tuple(names.get(circuit, circuit) for circuit in cause.circuits),
            sum_pct=total,
            limit_pct=limit,
            frost=(before is not None and before.frost) if frost is None else frost,
            never_told=_never_told(
                cause, self._openings, zones, before=before is not None and before.never_told
            ),
        )
        self._lock_told = told
        if before is None:
            _LOGGER.warning(
                "The limit of open valves keeps heating off: an opening is never told or cannot be "
                "read (rooms: %s; valves and relays: %s; circuits: %s)",
                ", ".join(told.rooms) or "-",
                ", ".join(told.valves) or "-",
                ", ".join(told.circuits) or "-",
            )
            self._fire_lock("start", told)
        self._show_guard_issue(
            VALVES_NOT_KNOWN_ISSUE,
            {
                "rooms": ", ".join(told.rooms) or "—",
                "valves": ", ".join(told.valves) or "—",
                "circuits": ", ".join(told.circuits) or "—",
                "sum": "—" if total is None else str(total),
                "limit": "—" if limit is None else str(limit),
            },
            key=told.issue_key,
            fixable=True,
        )

    def _tell_lock_over(self) -> None:
        """R11: the lock's alarm is over, or was never on: its event once, its issue gone."""
        told, self._lock_told = self._lock_told, None
        if told is None:
            return
        _LOGGER.info("The limit of open valves no longer locks heating for an opening not read")
        self._fire_lock("end", told)
        self._show_guard_issue(VALVES_NOT_KNOWN_ISSUE, None)

    def _fire_lock(self, kind: str, told: LockTold) -> None:
        """R11: the lock alarm's event, at its "start" and its "end", with what it named."""
        self._hass.bus.async_fire(
            VALVE_LOCK_EVENT,
            {
                "entry_id": self._coordinator.config_entry.entry_id,
                "type": kind,
                "rooms": list(told.rooms),
                "valves": list(told.valves),
                "circuits": list(told.circuits),
                "sum": told.sum_pct,
                "limit": told.limit_pct,
            },
        )

    def _show_opening_lost(self, devices: Sequence[str]) -> None:
        """R11: the warning of valves and relays not readable for ten minutes, each with its room;
        gone once all can be read."""
        rooms: dict[str, str] = {}
        for room in self._openings:
            for opening in room.openings:
                rooms.setdefault(opening.device_id, room.room_id)
        link = self._coordinator.link
        names = [
            f"{self._device_name(device)} ({link.zone_name(rooms[device])})"
            if device in rooms
            else self._device_name(device)
            for device in devices
        ]
        shown = {"valves": ", ".join(names)} if names else None
        if shown is not None and VALVE_OPENING_LOST_ISSUE not in self._guard_issues:
            _LOGGER.warning(
                "Not readable for ten minutes, and counted as closed in the limit of open valves: "
                "%s",
                shown["valves"],
            )
        self._show_guard_issue(VALVE_OPENING_LOST_ISSUE, shown)

    def _show_held_long(self, rooms: Sequence[str], guard: ValveGuardState) -> None:
        """R11: the warning of rooms short of heat that the guard has held for an hour; gone once
        none is."""
        shown = None
        if rooms:
            limit = _whole(guard.start)
            shown = {
                "rooms": ", ".join(self._coordinator.link.zone_names(rooms)),
                "limit": "—" if limit is None else str(limit),
                "short": format_difference(LONG_HOLD_K, self._system),
            }
            if ROOMS_HELD_LONG_ISSUE not in self._guard_issues:
                _LOGGER.warning(
                    "The limit of open valves has kept heating off for an hour while still short "
                    "of their temperature: %s",
                    shown["rooms"],
                )
        self._show_guard_issue(ROOMS_HELD_LONG_ISSUE, shown)

    def _show_guard_issue(
        self,
        issue: str,
        placeholders: dict[str, str] | None,
        *,
        key: str | None = None,
        fixable: bool = False,
    ) -> None:
        """One of the guard's issues, or of those of the valves held open (W9): raised, updated when
        what it says changes, or deleted (``placeholders`` ``None``). Fixable, it is an error, else
        a warning."""
        issue_id = f"{issue}_{self._coordinator.config_entry.entry_id}"
        if placeholders is None:
            if self._guard_issues.pop(issue, None) is not None:
                ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            return
        text = key or issue
        if self._guard_issues.get(issue) == (text, placeholders):
            return
        self._guard_issues[issue] = (text, placeholders)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=fixable,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if fixable else ir.IssueSeverity.WARNING,
            translation_key=text,
            translation_placeholders=placeholders,
            data={"entry_id": self._coordinator.config_entry.entry_id} if fixable else None,
        )

    def _end_guard_told(self) -> None:
        """Nothing is told of the guard any more: control let go of the boiler, a step failed, or
        the unit stops. The alarm's event gets its end."""
        self._lock_watch = LockWatch()
        self._long_hold = LongHold()
        self._hold_seen_at = None
        self._tell_lock_over()
        for issue in (VALVES_NOT_KNOWN_ISSUE, VALVE_OPENING_LOST_ISSUE, ROOMS_HELD_LONG_ISSUE):
            self._show_guard_issue(issue, None)

    # --- the last valves held open until the boiler's pump stops (W9) ------------------------

    @property
    def holds_valves(self) -> bool:
        """R32: "Keep the last valves open" is on and the running VT lets a valve be held."""
        return self.options.loop.control.hold_last_valves and vt_holds_valves(self._hass)

    @property
    def may_hold_valves(self) -> bool:
        """... and the heating water has no way of its own: no bypass or low-loss header."""
        return self.holds_valves and not self._coordinator.config.installation.boiler.bypass

    def hold_rooms(self) -> tuple[GuardRoom, ...]:
        """The rooms' valves and relays as they read now, each with whether it asks and its way as
        the last step followed them; none before the first step, nor after a failed one."""
        followed = self._valves_followed
        if followed is None:
            return ()
        rooms = []
        for room in self._rooms_valves():
            last = followed.get((room.room_id, room.circuit))
            if last is not None:
                room = replace(room, asks=last.asks, way=last.way, started=last.started)
            rooms.append(room)
        return tuple(rooms)

    def _rooms_valves(self) -> tuple[GuardRoom, ...]:
        """The rooms' valves and relays now, those of rooms outside the boiler on purpose too."""
        installation = self._coordinator.config.installation
        link = self._coordinator.link
        outside = sorted(installation.outside_zones)
        return guard_rooms(installation, link.openings([*link.rooms(), *outside]))

    def _house_seen(
        self,
        now: float,
        snapshot: BoilerSnapshot,
        zones: Sequence[ZoneState],
        out: LoopOutput,
        dhw: bool | None,
    ) -> HouseSeen | None:
        """What the valve writer is told after this step; nothing where no valve may be held and
        none of an earlier run is still to close. The pump only while its signal is believed
        (``core.boiler_pause``), followed here whatever the switch for the boiler's own pauses says;
        the boiler's own relay on the relay path."""
        if not (self.may_hold_valves or self._coordinator.valve_writer.held_valves):
            return None
        self._pump_seen = follow_boiler_pause(
            self._pump_seen, self._pause_seen(snapshot, out, dhw), now
        )
        decision, control = out.decision, self._session.loop.control
        controls = (
            control.controlling
            and not out.hand_back
            and not out.blocked
            and not self._hand_back_pending
            and decision.mode is not ControlMode.WAITING_DATA
        )
        option, guard = self.options.loop.control.valve_guard, decision.guard
        guard_on = guard.stop is not None  # the limit on, and its values usable
        before_stop_s, opening_s = hold_in_force(self._off_hold.hold_s), 0.0
        if option is not None and guard_on:
            link = self._coordinator.link
            delay = link.activation_delay()
            before_stop_s = (option.wait_min or 0.0) * MINUTE_S
            opening_s = opening_time_s(
                link.delay_last_told() if delay is None else delay, option.opening_min
            )
        max_age = self._coordinator.freshness_limits()
        pump = snapshot.flag(Signal.PUMP_RUNNING, max_age.get(Signal.PUMP_RUNNING))
        return HouseSeen(
            house=HoldHouse(
                on=self.may_hold_valves,
                controls=controls,
                fault=decision.mode is ControlMode.BOILER_FAULT,
                stopped=stopped_by_central_mode(zones),
                hot_water=dhw is True,
                cutoff=decision.cutoff.holding,
                guard_stop=guard.stop,
                others_ask=decision.passing or (not guard_on and decision.circuits_ask),
            ),
            run=RunSeen(
                heating=control.heats_rooms,
                flame=snapshot.flag(Signal.FLAME, max_age.get(Signal.FLAME)),
                pump=pump if self._pump_seen.believed else None,
                relay=self._relay_seen_quietly().on if self._relay_path else None,
                hot_water=dhw is True,
            ),
            before_stop_s=before_stop_s,
            fitting=holding_rooms(
                self._coordinator.config.installation, [zone.zone_id for zone in zones]
            ),
            heating=control.heats_rooms,
            relays_on=guard.relays_on if guard_on else None,
            opening_s=opening_s,
            guard_now=now,
        )

    def _tell_valve_writer(self, look: Callable[[], HouseSeen | None] | None) -> None:
        """The valve writer told of this step (``look``), or that control knows nothing (``None``,
        or a look that failed); then what it has to tell. A failure here changes nothing in control,
        and is logged once until it works again. A unit that only hands back tells nothing."""
        if self.hand_back_only or self._for_another:
            return
        seen, failed = None, None
        if look is not None:
            try:
                seen = look()
            except Exception as err:
                count_failed(self._hass, "held_valves")
                failed = err
        if seen is None:
            self._valves_followed = None
        try:
            self._coordinator.valve_writer.follow(seen)
            self._valves_held = self._coordinator.valve_writer.shown
            self._tell_valves_not_closed()
        except Exception as err:
            count_failed(self._hass, "held_valves")
            failed = err
        if failed is None:
            read_worked(self._hass, "held_valves")
        elif not self._valves_untold:
            _LOGGER.error("The valves held open could not be followed", exc_info=failed)
        self._valves_untold = failed is not None

    def _tell_valves_not_closed(self) -> None:
        """R39, R38a: the two repairs, each gone once it has no valve to name."""
        stuck, shut_late = not_closed(self._valves_held)
        for issue, valves, what in (
            (VALVE_NOT_CLOSED_ISSUE, stuck, "has not closed"),
            (VALVE_SHUT_LATE_ISSUE, shut_late, "was shut late, after VT had opened it"),
        ):
            rooms, names = self.named(valves)
            told = {"rooms": ", ".join(rooms), "valves": ", ".join(names)} if valves else None
            if told is not None and issue not in self._guard_issues:
                _LOGGER.warning(
                    "A valve held open for the boiler's pump %s: %s (%s)",
                    what,
                    told["valves"],
                    told["rooms"],
                )
            self._show_guard_issue(issue, told)

    def named(self, valves: Sequence[tuple[str, str]]) -> tuple[list[str], list[str]]:
        """Rooms and their valves by name, each once."""
        rooms = self._coordinator.link.zone_names([room for room, _ in valves])
        return rooms, list(dict.fromkeys(self._device_name(valve) for _, valve in valves))

    def _device_name(self, entity_id: str) -> str:
        """A room's valve or relay as Home Assistant names it, else its entity ID."""
        state = self._hass.states.get(entity_id)
        return state.name if state is not None and state.name else entity_id

    def _note_blocker_release(self, out: LoopOutput, blockers: tuple[str, ...]) -> None:
        """S-10: a blocker ends the session that held the boiler, where a hand-back stops
        heating — any blocker but Home Assistant starting, an internal error or the monitor
        failing, which have their own. Noted before the hand-back, whose save stores it at
        once: a run that ends before the issue is raised leaves it to the next."""
        if (
            Reason.PRECONDITION in out.decision.reasons
            and any(blocker not in _QUIET_BLOCKERS for blocker in blockers)
            and self._stops_heating()
        ):
            self._stopped_by_blocker = True

    def _follow_stopped_heating(self, now: float, blockers: tuple[str, ...]) -> None:
        """S-10: once a blocker has ended a session that held the boiler where a hand-back
        stops heating, a repair issue follows when a blocker that counts has held for
        ``STOPPED_HEATING_S`` — with Home Assistant running. The issue goes when control
        controls again or the user switches control off; the unit stopping takes it too, and
        the next run raises it again while a blocker holds."""
        if self._session.loop.control.controlling:
            self._clear_stopped_heating()  # control holds the boiler again
            return
        counting = [blocker for blocker in blockers if blocker not in _QUIET_BLOCKERS]
        if not counting or "ha_starting" in blockers:
            self._blocked_since = None  # the minute counts once Home Assistant runs
            return
        self._blocked_since = clock_start(self._blocked_since, now)  # a clock set back (C9)
        if (
            self._stopped_by_blocker
            and self.enabled
            and self._stops_heating()
            and not self._stopped_heating_issue
            and now - self._blocked_since >= STOPPED_HEATING_S
        ):
            self._report_stopped_heating(counting)

    def _stopped_heating_issue_id(self) -> str:
        return f"{STOPPED_HEATING_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _report_stopped_heating(self, blockers: Sequence[str]) -> None:
        """The repair issue of a blocker that stopped heating: an error, as the hand-back stops
        heating; raised anew, so an earlier one the user dismissed does not hide it."""
        _LOGGER.warning(
            "Control stays stopped by %s, and with this installation a hand-back stops heating: "
            "the boiler does not heat until control resumes",
            ", ".join(blockers),
        )
        issue_id = self._stopped_heating_issue_id()
        ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=STOPPED_HEATING_ISSUE,
        )
        self._stopped_heating_issue = True

    def _clear_stopped_heating(self) -> None:
        """Control holds the boiler again, or the user switched it off: nothing of S-10 is left,
        and the store follows."""
        self._blocked_since = None
        if self._stopped_by_blocker:
            self._stopped_by_blocker = False
            self._coordinator.schedule_control_save()
        if self._stopped_heating_issue:
            self._delete_stopped_heating_issue()

    def _delete_stopped_heating_issue(self) -> None:
        self._stopped_heating_issue = False
        ir.async_delete_issue(self._hass, DOMAIN, self._stopped_heating_issue_id())

    async def _async_follow_store(self, now: float) -> None:
        """PB-16: while the control store is held off (``_store_hold``), control does not take
        the boiler (the blocker ``STORE_NOT_SAVED``) and an error-level repair issue says why;
        the state as it is now is written again every ``STORE_RETRY_S`` — never more often — so
        a store that still fails now and then keeps the hold, and one that works ends it once
        it has written for ``STORE_HOLD_S`` without a failure. Before each step, so the hold's
        end lets control resume in that very step."""
        held = self._store_hold(now)
        if held and self._store_retry_at is not None:
            due = clock_due(self._store_retry_at, now, STORE_RETRY_S)  # a clock set back (C9)
            if now >= due:
                self._store_retry_at = None
                await self._coordinator.async_save_control_now()
                held = self._store_hold(now)
        if held and self._store_retry_at is None:
            self._store_retry_at = now + STORE_RETRY_S
        elif not held:
            self._store_retry_at = None
        self._show_store_issue(held)

    def _store_hold(self, now: float) -> bool:
        """PB-16: whether control is held off for the control store — from a write of it that
        failed until it has written for ``STORE_HOLD_S`` without a failure; each failure, seen
        here by the coordinator's count, starts the hold again. Without it a store failing now
        and then would make control take the boiler at the first write that works and hand it
        back at the next failure: a burner cycle each time (M1 of the part-1 check)."""
        coordinator = self._coordinator
        failing = coordinator.control_store_failing
        failures = coordinator.control_store_failures
        if failing or failures != self._store_failures_seen:
            self._store_failures_seen = failures
            self._store_held = True
            self._store_working_since = None
        if not self._store_held:
            return False
        if failing:
            return True
        # Working since the first step that found it so; a clock set back starts it again (C9).
        since = clock_start(self._store_working_since, now)
        self._store_working_since = since
        if now - since < STORE_HOLD_S:
            return True
        self._store_held = False
        self._store_working_since = None
        return False

    def _show_mixing_margin(self, *, start: bool) -> None:
        """I28: a warning issue per mixed circuit whose highest water plus its excess is
        above the cap of the boiler's water (``mixing_margin_short``) — raised at the start,
        gone at the stop; a settings save reloads, and the next start checks again."""
        names = self._coordinator.config.circuit_names
        system = self._system
        for circuit in self.options.loop.control.mixing:
            issue_id = f"{MIXING_MARGIN_ISSUE}_{self._coordinator.config_entry.entry_id}"
            ir.async_delete_issue(self._hass, DOMAIN, f"{issue_id}_{circuit.circuit_id}")
        if not start:
            return
        for circuit_id, maximum, needed, highest in mixing_margin_short(self.options):
            ir.async_create_issue(
                self._hass,
                DOMAIN,
                f"{MIXING_MARGIN_ISSUE}_{self._coordinator.config_entry.entry_id}_{circuit_id}",
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=MIXING_MARGIN_ISSUE,
                translation_placeholders={
                    "circuit": names.get(circuit_id, circuit_id),
                    "maximum": format_temperature(maximum, system),
                    "needed": format_temperature(needed, system),
                    "highest": format_temperature(highest, system),
                },
            )

    def _show_mixing_range(self, wrong: Mapping[str, float]) -> None:
        """W41: a warning issue per mixed circuit whose controller cannot close (``wrong``, with
        its lowest, °C) — raised, brought up to date and gone with it."""
        if wrong == self._mixing_range_shown:
            return
        base = f"{MIXING_RANGE_ISSUE}_{self._coordinator.config_entry.entry_id}"
        for circuit_id in self._mixing_range_shown.keys() - wrong.keys():
            ir.async_delete_issue(self._hass, DOMAIN, f"{base}_{circuit_id}")
        names = self._coordinator.config.circuit_names
        maximums = {m.circuit_id: m.maximum for m in self.options.loop.control.mixing}
        entities = {m.circuit_id: m.entity for m in self.options.mixing}
        for circuit_id, lowest in wrong.items():
            ir.async_create_issue(
                self._hass,
                DOMAIN,
                f"{base}_{circuit_id}",
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=MIXING_RANGE_ISSUE,
                translation_placeholders={
                    "circuit": names.get(circuit_id, circuit_id),
                    "entity": entities[circuit_id] or "-",
                    "lowest": format_temperature(lowest, self._system),
                    "maximum": format_temperature(maximums[circuit_id], self._system),
                },
            )
        self._mixing_range_shown = dict(wrong)

    def _show_second_lost(self, fault: SecondFault | None) -> None:
        """W32 (R6.3): the repair issue of the circuit the boiler mixes itself, given back alone —
        by its name, with the reason in Home Assistant's language. On EMS-ESP nothing takes the
        circuit over, so its rooms are not heated: an error with a text of its own — which says how
        the module is left only once it reports so, and, where it reported 0, which answer in the
        settings may be the right one. A circuit never taken has a text that speaks of no
        give-back."""
        second, circuit = self._second, self._second.circuit_id
        shown = None
        module = second.device is SecondDevice.EMS_ESP
        if fault is not None and circuit is not None:
            key = SECOND_LOST_ISSUE
            if second.never_taken:
                key = SECOND_OUT_OF_REACH_ISSUE
            elif module:
                key = SECOND_LOST_ZERO_ISSUE if second.fault_at_zero else SECOND_LOST_MODULE_ISSUE
                if not second.confirmed_back:
                    key = SECOND_UNCONFIRMED[key]
            shown = (fault, key)
        before = self._second_lost_shown
        if shown == before:
            return
        issue_id = f"{SECOND_LOST_ISSUE}_{self._coordinator.config_entry.entry_id}"
        self._second_lost_shown = shown
        if before is None or shown is None or before[0] is not shown[0]:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        if shown is None or fault is None or circuit is None:
            return
        reason = self._coordinator.texts.get(f"{SECOND_FAULT_TEXTS}.{fault.value}", fault.value)
        name = self._coordinator.config.circuit_names.get(circuit, circuit)
        if before is None or before[0] is not fault:
            _LOGGER.warning(
                "The circuit %s, which the boiler mixes itself, %s (%s); the rest of control goes "
                "on",
                name,
                "cannot be set" if second.never_taken else "is given back alone",
                fault.value,
            )
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if module else ir.IssueSeverity.WARNING,
            translation_key=shown[1],
            translation_placeholders={"circuit": name, "reason": reason},
        )

    def _show_store_issue(self, failing: bool) -> None:
        """The repair issue of a control store that cannot be written (PB-16): an error,
        whatever takes over, as a crash would forget a boiler the plugin holds; not fixable."""
        if failing == self._store_issue:
            return
        self._store_issue = failing
        issue_id = f"{STORE_NOT_SAVED}_{self._coordinator.config_entry.entry_id}"
        if not failing:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=STORE_NOT_SAVED,
            translation_placeholders={"minutes": f"{STORE_HOLD_S / MINUTE_S:.0f}"},
        )

    def _latched_now(self) -> None:
        """The latch was set in this step: for another controller, the plugin steps aside — the
        whole safe hand-back follows at once, which no guard holds back and which skips no
        target (the user's answer H); for heating off ignored from the start, control is blocked
        and hands back (answer O), and so for a relay that stopped taking "off" in the session
        (decision 6 of 0.2.3). Its repair issue is raised anew."""
        latched_by = self._session.loop.control.latched_by
        probed = "probe" in (self._step_aside_seen or {})
        if ControlAlarm.OUTSIDE_CHANGE.value in latched_by and probed:
            _LOGGER.warning(
                "The boiler holds another water temperature than the plugin asks for and did not "
                "follow a warmer one asked for once: another controller, the boiler's own heating "
                "curve, or a boiler that takes no setpoint from outside; control steps aside with "
                "the safe hand-back and stays off until it is restored in its repair issue, or "
                "switched off and on"
            )
        elif ControlAlarm.OUTSIDE_CHANGE.value in latched_by:
            _LOGGER.warning(
                "Another controller writes to the boiler: control steps aside with the safe "
                "hand-back and stays off until it is restored in its repair issue, or switched "
                "off and on"
            )
        if HEATING_OFF_IGNORED in latched_by:
            _LOGGER.warning(
                'The boiler did not take "heating off" from the start of the session: control '
                "hands the boiler back and stays blocked until it is restored in its repair "
                "issue, or switched off and on"
            )
        if HEATING_ON_IGNORED in latched_by:
            _LOGGER.warning(
                'The boiler did not take "heating on" from the start of the session: control '
                "hands the boiler back and stays blocked until it is restored in its repair "
                "issue, or switched off and on"
            )
        if RELAY_OFF_NOT_TAKEN in latched_by:
            _LOGGER.warning(
                'The relay has stopped taking the plugin\'s commands and does not take "off": '
                "the boiler may keep heating; control hands the relay back and stays blocked "
                "until it is restored in its repair issue, or switched off and on"
            )
        if ControlAlarm.WRITE_IGNORED.value in latched_by:
            _LOGGER.warning(
                "The boiler ignores a value control writes, and its alarm is set to hand back: "
                "control hands the boiler back and stays off until it is restored in its repair "
                "issue, or switched off and on"
            )
        self._report_latched(anew=True)

    def _note_step_aside(
        self, before: LoopState, after: LoopState, read_back: float | None, probed: bool
    ) -> None:
        """Another controller made the plugin step aside at this step: what it showed — the
        target and the value seen, for a relay that switched itself off regularly too soon to be
        its own timer, how often (K4.2), and whether the boiler did not follow a probe
        (``probed``, W32), whose causes the issue names all — for the latch issue to name, stored
        with the latch (Q1's matrix, M8)."""
        entity: str | None
        value: str
        if after.setpoint.blocked is not None and before.setpoint.blocked is None:
            entity = self.options.confirmed_entity
            unit = str(self._hass.config.units.temperature_unit)
            value = (
                "-"
                if read_back is None
                else f"{TemperatureConverter.convert(read_back, '°C', unit):.1f} {unit}"
            )
        elif after.switch.blocked is not None and before.switch.blocked is None:
            entity = self.options.ch_confirmed_entity
            heating = self._confirmed_heating()
            value = _SWITCHED if heating is None else ("on" if heating else "off")
        elif self._relay_path:
            entity = self.options.relay.entity
            state = self._hass.states.get(entity) if entity else None
            value = "-" if state is None else state.state
            short = after.relay.short_off_s
            if short is not None:
                minutes = f"{max(1, round(short / 60.0))}"
                self._step_aside_seen = {
                    "target": entity or "-",
                    "value": value,
                    "minutes": minutes,
                }
                return
        else:
            return
        self._step_aside_seen = {"target": entity or "-", "value": value}
        if probed:
            self._step_aside_seen["probe"] = "not_followed"

    def _latch_cause(self) -> str | None:
        """The cause the entry's one latch issue names (decision 7, Y1): another controller,
        heating off ignored from the start or a relay's "off" no longer taken, an ignored write
        set to hand back — or, for a latch an earlier version stored, ``_OTHER_LATCH``; ``None``
        without a latch."""
        control = self._session.loop.control
        if self.hand_back_only or not control.latched:
            return None
        for cause in (
            ControlAlarm.OUTSIDE_CHANGE.value,
            *_NOT_TAKEN,
            ControlAlarm.WRITE_IGNORED.value,
        ):
            if cause in control.latched_by:
                return cause
        # A latch an earlier version stored for an alarm decision 7 no longer lets hand back, or
        # one whose cause could not be read: it holds all the same until off and on, and says so.
        return _OTHER_LATCH

    def _report_latched(self, anew: bool) -> None:
        """The entry's one latch issue while control stays latched, whatever the cause (V7;
        decision 7, Y1): stepping aside from another controller — naming the target and the
        value seen — blocked for heating off ignored from the start (answer O), or handed back
        for an ignored write the user set to hand back; its text naming the cause and what heats
        now; deleted otherwise. ``anew``: the latch was just set — raised anew, so an earlier one
        the user dismissed does not hide it; at a start the issue a stored latch keeps is raised
        as it was left. An error where the hand-back stops heating, else a warning. Fixable,
        whatever the cause: its button restores control (``repairs.ResumeControlFlow``), as
        switching control off and on does."""
        issue_id = f"{LATCHED_ISSUE}_{self._coordinator.config_entry.entry_id}"
        cause = self._latch_cause()
        if cause is None:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            if not self._session.loop.control.latched:
                self._step_aside_seen = None
            return
        if anew:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        key = f"{LATCHED_ISSUE}_{cause}"
        placeholders: dict[str, str] | None = None
        if cause == ControlAlarm.OUTSIDE_CHANGE.value:
            key = LATCHED_ISSUE
            seen = self._step_aside_seen or {}
            placeholders = {"target": seen.get("target", "-"), "value": seen.get("value", "-")}
            if placeholders["value"] in (_SWITCHED, "on", "off"):
                # PB-76: a switch has its own text; only a temperature fills ``{value}``.
                key = f"{LATCHED_ISSUE}_switch"
                placeholders = {"target": placeholders["target"]}
            elif "probe" in seen:
                # W32 (Q2, point 6): the boiler did not take the warmer value asked for once —
                # another controller is one of three causes.
                key = f"{LATCHED_ISSUE}_probe"
        elif cause == _OTHER_LATCH:
            latched_by = self._session.loop.control.latched_by
            placeholders = {"alarm": ", ".join(latched_by) or "-"}
        # "Heating on" not taken from the start (decision 4 of 0.2.3): the plugin cannot make
        # the boiler heat, whatever the hand-back's effect — an error.
        error = cause == HEATING_ON_IGNORED
        if self._relay_path and cause in (ControlAlarm.OUTSIDE_CHANGE.value, *_NOT_TAKEN):
            # A relay (X8): its own texts, naming it — the step aside by its rest state.
            placeholders = {"relay": self._relay_name()}
            if cause == ControlAlarm.OUTSIDE_CHANGE.value:
                rest = "on" if self.options.relay.rests_on else "off"
                key = f"{LATCHED_ISSUE}_relay_{rest}"
                minutes = (self._step_aside_seen or {}).get("minutes")
                if minutes is not None:
                    # It switched itself off every few minutes (K4.2): its timer, or an
                    # automation, stops heating whatever the rest state — an error.
                    key, error = f"{LATCHED_ISSUE}_relay_short_timer_{rest}", True
                    placeholders["minutes"] = minutes
            elif cause in (HEATING_OFF_IGNORED, HEATING_ON_IGNORED):
                key = f"{LATCHED_ISSUE}_relay_{cause}"
            else:
                # It stopped taking commands in the session, "off" among them (decision 6 of
                # 0.2.3): the boiler may keep heating, whatever the rest state — an error.
                error = True
        stops = self._stops_heating() or error
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            data={"entry_id": self._coordinator.config_entry.entry_id},
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if stops else ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=placeholders,
        )

    def _hand_back_issue_id(self, cause: str) -> str:
        return f"{HAND_BACK_ISSUE}_{cause}_{self._coordinator.config_entry.entry_id}"

    def _report_hand_back_issue(self, cause: str) -> None:
        """Decision 7 (Y1): a hand-back an allowed alarm causes without a latch — the lost
        boiler link (``HAND_BACK_LINK``), an internal error (``HAND_BACK_ERROR``) — raises its
        repair issue: why control stepped aside, what heats now, how it resumes. An error where
        the hand-back stops heating, else a warning; not fixable. A unit that only hands back,
        or control switched off, raises none."""
        if self.hand_back_only or not self.enabled:
            return
        self._create_hand_back_issue(cause)

    def _create_hand_back_issue(self, cause: str) -> None:
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._hand_back_issue_id(cause),
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if self._stops_heating() else ir.IssueSeverity.WARNING,
            translation_key=f"{HAND_BACK_ISSUE}_{cause}",
        )
        if cause not in self._hand_back_issues:
            self._hand_back_issues.add(cause)
            if cause == HAND_BACK_LINK:
                self._coordinator.schedule_control_save()  # the next run raises it again (PB-14)

    def _delete_hand_back_issue(self, cause: str) -> None:
        """The cause is gone: control resumed, or the user switched control off (or on and off,
        for an internal error)."""
        if cause in self._hand_back_issues:
            self._hand_back_issues.discard(cause)
            ir.async_delete_issue(self._hass, DOMAIN, self._hand_back_issue_id(cause))
            if cause == HAND_BACK_LINK:
                self._coordinator.schedule_control_save()

    def _resume_hand_back_issues(self) -> None:
        """At a start: an internal error the last run stored keeps control stopped — its issue
        is raised again; a lost link's the last run left goes on, to be deleted when control
        resumes or is switched off — kept up by a reload, raised again after a restart, which
        brings it back inactive, from what the last run stored (PB-14); with the wish off, it
        goes."""
        registry = ir.async_get(self._hass)
        wished = self._stored_enabled is True and not self.hand_back_only
        found = registry.async_get_issue(DOMAIN, self._hand_back_issue_id(HAND_BACK_LINK))
        if found is not None and found.active:
            self._hand_back_issues.add(HAND_BACK_LINK)
            if not wished:
                self._delete_hand_back_issue(HAND_BACK_LINK)  # control is off: nothing resumes
        if self._link_issue_stored and wished:
            self._create_hand_back_issue(HAND_BACK_LINK)
        if self._session.failed and wished:
            self._create_hand_back_issue(HAND_BACK_ERROR)

    @property
    def off_hold(self) -> OffHold:
        """I26.2: the hold of VT's "off" in force, where it comes from, and what the last
        working-out found."""
        return self._off_hold

    def _follow_off_hold(self, now: float, blockers: Sequence[str]) -> None:
        """I26.2: the hold of VT's "off" worked out from the history the monitor keeps — at the
        start, then once a day (``core.off_hold``): moved at most 30 s a day toward what the
        history gives, stored, and journaled where it moved. The start's waits for the history
        read from the recorder, Home Assistant running and VT's settings handed over, so a
        history still being read, or VT's delay not handed over yet, never moves it; VT's delay
        not known once VT has handed its settings over is the default's case. A working-out that
        fails changes nothing in control: the hold in force stays, the failure is logged, and it
        is tried again a day later."""
        coordinator = self._coordinator
        if self._off_hold_seen and not due(self._off_hold, now):
            return
        tried = self._off_hold_failed_at
        if tried is not None and 0.0 <= now - tried < DAY:
            return
        if not coordinator.history_back or {HA_STARTING, VT_SETTINGS_UNKNOWN} & set(blockers):
            return
        before = self._off_hold
        try:
            found = evidence(
                coordinator.history,
                coordinator.link.activation_delay(),
                now,
                has_dhw=coordinator.config.monitor.monitor.has_dhw,
            )
            self._off_hold = follow(before, found, now)
        except Exception:  # an analysis only: control goes on with the hold in force
            count_failed(self._hass, "off_hold")
            _LOGGER.exception("Could not work out the hold of VT's off; the one in force stays")
            self._off_hold_failed_at = now
            return
        self._off_hold_failed_at = None
        self._off_hold_seen = True
        # While the control store fails, its retry once a minute carries the hold (PB-16).
        moved = self._off_hold.to_stored() != before.to_stored()
        if moved and not coordinator.control_store_failing:
            coordinator.schedule_control_save()
        if self._off_hold.hold_s != before.hold_s:
            coordinator.journal_off_hold(now, self._off_hold, before.hold_s)

    def _boiler_fault(self, now: float, snapshot: BoilerSnapshot) -> bool:
        """Boiler protection (Y1): a fault the boiler reports has counted for five minutes,
        measured on the control clock — the coordinator reads the flags, the OpenTherm Gateway's
        only with the boiler's fault indication on (Q3.9). The stop holds while any mapped fault
        still counts (SB-31); an unknown or unavailable flag counts as none, and the stop ends in
        the step none counts."""
        flags = self._coordinator.fault_flags(snapshot)
        self._fault_since = {
            signal: follow_fault(self._fault_since.get(signal), on, now)
            for signal, on in flags.items()
        }
        self._fault_stopped = fault_stops(self._fault_stopped, self._fault_since.values(), now)
        return self._fault_stopped

    def _boiler_link(self, snapshot: BoilerSnapshot) -> bool:
        """The boiler's own signals are fresh at this step: flame and flow known, each within its
        own age limit where the user set one — the flame's included (P-41). The core judges the
        steps over a window (X2): lost after five stale minutes within ten. On the relay path the
        link is the relay (R6): flame and flow never gate it.

        Many sources (MQTT among them) report only on change, so a steady reading is not a stale
        one: without a limit only availability counts. The OTGW firmware over MQTT turns every
        entity unavailable within about 90 s of dropping off (its availability topic); a broken
        link between its ESP and its PIC is not seen through Home Assistant at all — its values
        only freeze (Q3.6).
        """
        if self._relay_path:
            return True
        freshness = self._coordinator.freshness_limits()
        flame = snapshot.flag(Signal.FLAME, freshness.get(Signal.FLAME))
        flow = snapshot.number(Signal.FLOW, freshness.get(Signal.FLOW))
        return flame is not None and flow is not None

    def _flow(self, snapshot: BoilerSnapshot) -> float | None:
        """The boiler's measured water, °C, by the one age limit it is judged by everywhere."""
        return snapshot.number(Signal.FLOW, self._coordinator.max_age(Signal.FLOW))

    def _hot_water_lately(self, now: float) -> bool:
        """W58: hot water made at this step — noted before the step decides — or within
        ``HOT_WATER_TAIL_S`` before: its heat still comes through the pipes. Unknown counts as
        none. A small step back of the clock hides none; a larger one ends the tail
        (``_note_draw``)."""
        seen = self._dhw_seen_at
        if seen is None or self._dhw_run_since is None:
            return False
        return abs(now - seen) <= HOT_WATER_TAIL_S

    def _note_draw(self, now: float, dhw: bool | None) -> None:
        """Whether hot water runs at this step (``None``: unknown), noted. W58: a new run where
        none ran lately — whatever told it, a gap of up to ``HOT_WATER_TAIL_S`` is no break, so a
        signal that chatters is one run; a clock put further forward or back begins a new one. Set
        back so far, the run is forgotten, else the clock would come upon it again later; that hot
        water ran is kept as of now, for the quiet after it that the hand-back's checks need."""
        seen = self._dhw_seen_at
        if seen is not None and seen - now > HOT_WATER_TAIL_S:
            self._dhw_seen_at, self._dhw_run_since = now, None
        if dhw:
            if not self._hot_water_lately(now):
                self._dhw_run_since = now
            self._dhw_seen_at = now

    def _valves_draw(self, now: float) -> tuple[bool, bool]:
        """W58: whether hot water takes the heat from the mixing valves, now or a moment ago —
        for ``HOT_WATER_MOST_S`` of a run at most —, and whether it is still believed: for
        ``HOT_WATER_BELIEVED_S`` and its tail."""
        since = self._dhw_run_since
        takes_heat = self._coordinator.config.panel.dhw_priority
        if since is None or not takes_heat or not self._hot_water_lately(now):
            return False, False
        lasted = now - since
        return lasted <= HOT_WATER_MOST_S, lasted <= HOT_WATER_BELIEVED_S + HOT_WATER_TAIL_S

    def _inputs(
        self,
        now: float,
        snapshot: BoilerSnapshot,
        zones: Sequence[ZoneState],
        blockers: tuple[str, ...],
    ) -> ControlInputs:
        coordinator = self._coordinator
        config = coordinator.config
        # One freshness rule: a steady reading is not a stale one, so its age counts only with a
        # limit — the user's, or the one its source earned by repeating unchanged values (I6) —
        # each by its own, the weather entity's apart from the outdoor sensor's (P-41). A sensor
        # the monitor found stuck leaves the curve to the weather entity, then the held value and
        # the stand-ins, until its reading changes; one far from the weather gives way where the
        # weather reads colder (more heat, which the valves throttle), and one found reading too
        # warm, without a weather reading, until a check with the weather finds it good (W40) —
        # used meanwhile only where it reads colder than the stand-in, as outside it is at least as
        # cold as it shows.
        outdoor_age = coordinator.max_age(Signal.OUTDOOR)
        weather = None
        weather_reported_at = None
        if config.weather:
            reading = read_weather_temperature(self._hass, config.weather)
            if reading.is_fresh(now, coordinator.weather_max_age()):
                weather = float(reading.value) if reading.value is not None else None
                weather_reported_at = reading.reported_at
        fresh_sensor = snapshot.number(Signal.OUTDOOR, outdoor_age)
        check = self._follow_outdoor_rejection(now, fresh_sensor, weather_fresh=weather is not None)
        rejection = self._outdoor_rejection
        sensor = curve_sensor(check, rejection, fresh_sensor, weather)
        day = self._outdoor_day_mean(now) if sensor is None and weather is None else None
        warm_alone = weather is None and rejection.warm and not rejection.stuck
        # W33 (R2 rules 3 and 4): the outdoor cut-off is told whether the sensor is left out —
        # kept as stuck or reading too warm, with or without a reading of its own (W40), or the
        # warmer of two that disagree: it reaches the controller as none, like a sensor without a
        # reading, and the weather entity decides at once — and when the live source the curve
        # takes (the sensor before the weather entity, as ``core.curve.update_outdoor`` takes
        # them) last reported, changed or not; none where the curve takes neither.
        sensor_rejected = sensor is None and (fresh_sensor is not None or rejection.kept)
        if sensor is not None:
            reported_at = snapshot.reading(Signal.OUTDOOR).reported_at
        elif weather is not None:
            reported_at = weather_reported_at
        else:
            reported_at = None
        link = self._boiler_link(snapshot)
        self._link_seen = self._link_seen or link
        restoring = self._restore_pending
        wait_since = self._vt_wait_since(now)
        flow = self._flow(snapshot)
        vt_heat = self._vt_heat()
        # W61: the rooms' valves and relays, and whether the way of each circuit with its own is
        # open — read only for the guard.
        openings: tuple[GuardRoom, ...] = ()
        circuit_ways: dict[str, bool | None] = {}
        if self._guard_on or self.may_hold_valves:  # W9: or for the valves held open
            openings = self._rooms_valves()
        if self._guard_on:
            circuit_ways = {
                circuit: read_way_open(self._hass, entity)
                for circuit, entity in config.circuit_way_entities.items()
            }
        # R18: what VT's thresholds say, as the decider knows it; VT's helper where there is none.
        decider = coordinator.boiler_decider
        would_call = vt_heat if decider is None else decider.would_call
        self._openings, self._vt_would_call = openings, would_call
        return ControlInputs(
            now=now,
            enabled=self._enabled_now(),
            blockers=blockers,
            hand_back_alarms=self._hand_back_alarms(),
            boiler_link=link,
            # Decision 3's restore waits, within the recognition period, for a link that has
            # not reported since the start: no loss is declared meanwhile (X2).
            link_unreported=restoring and not self._link_seen,
            restored_command=self._restore_command if restoring else None,
            restored_rooms=self._restore_rooms if restoring else None,
            restored_stop=self._restore_stop,  # W4: read at the run's first step alone
            target_ready=self._target_ready(),
            read_back_known=self._read_back_known(),
            flame=snapshot.flag(Signal.FLAME, coordinator.max_age(Signal.FLAME)),
            dhw=coordinator.draw_now(snapshot),  # I19.3
            outdoor_sensor=sensor,
            outdoor_weather=weather,
            outdoor_day_mean=day,
            outdoor_sensor_rejected=sensor_rejected,
            outdoor_reported_at=reported_at,
            outdoor_warm_sensor=fresh_sensor if warm_alone else None,
            zones=tuple(zones),
            # I12: VT's decision, and whether VT's central boiler waits its activation delay —
            # I23: since its announcement, and that delay as VT's settings give it now.
            vt_heat=vt_heat,
            vt_would_call=would_call,
            rooms_decide=decider is not None and decider.rooms_decide,
            vt_delay=wait_since is not None,
            vt_delay_at=wait_since,
            vt_delay_s=coordinator.link.activation_delay(),
            vt_delay_told_s=coordinator.link.delay_last_told() if self._guard_on else None,  # W61
            # I26.2: the hold of VT's "off" in force, from the installation's data.
            vt_off_hold_s=self._off_hold.hold_s,
            boiler_fault=self._boiler_fault(now, snapshot),
            starts=coordinator.heating_starts(now),
            # I8 (decision F3): circuits run by other automation — whether each asks (an
            # unreadable entity: ``None``, it does not ask) and the water it needs.
            circuit_requests={
                circuit: read_on_off(self._hass, entity)
                for circuit, entity in config.circuit_request_entities.items()
            },
            circuit_needs={
                circuit: read_temperature(self._hass, entity).value
                for circuit, entity in config.circuit_need_entities.items()
            },
            # I28.4: the mixing valves closed for safety claim nothing of the boiler's water.
            # W32: nor does a circuit of the boiler's own mixing module given back; until its module
            # reports the lowest water, the boiler's stays at or below that circuit's highest.
            mixing_closed=self._mixing.closed | self._second.closed,
            mixing_capped={**self._mixing.capped, **self._second.capped},
            # W58: the valves that can follow the setpoint going up at once at this step.
            mixing_ready=self._mixing.ready(now, flow=flow, hot_water=self._hot_water_lately(now)),
            flow=flow,
            openings=openings,
            circuit_ways=circuit_ways,
        )

    def _follow_outdoor_rejection(
        self, now: float, sensor: float | None, *, weather_fresh: bool
    ) -> OutdoorCheck | None:
        """W40: whether the outdoor sensor is kept left out, followed at every control step,
        control on or off, before the curve takes a reading — also with no analysis at all, as
        after a restart: a verdict that lapses never brings a bad sensor back. Each analysis'
        verdict is taken once, at the first step that sees it, with the weather entity's freshness
        of that step: an old one, made while the weather was lost, must not end the rejection
        merely because the weather reads again. An OpenTherm Gateway's 0 is handed over as no
        reading: it shows 0 after a reset, which near 0 °C passes its zero rule
        (``core.signals.GatewayOutdoor``), so it is no evidence that the sensor's value moved.
        A change is stored at once. The last analysis' check, not aged, for ``curve_sensor``."""
        coordinator = self._coordinator
        analysis = coordinator.analysis
        check: OutdoorCheck | None = getattr(analysis, "outdoor", None)
        verdict = check if analysis is not self._outdoor_analysis else None
        self._outdoor_analysis = analysis
        gateway_zero = sensor == 0.0 and coordinator.transport.gateway_outdoor
        evidence = None if gateway_zero else sensor
        before = self._outdoor_rejection
        after = follow_rejection(before, verdict, evidence, weather_fresh=weather_fresh, now=now)
        if after == before:
            return check
        self._outdoor_rejection = after
        if _left_out_kind(after) != _left_out_kind(before):
            if after.stuck_value is not None:
                _LOGGER.info(
                    "The outdoor sensor is left out of the heating curve: stuck at %.1f °C",
                    after.stuck_value,
                )
            elif after.warm:
                _LOGGER.info(
                    "The outdoor sensor is no longer trusted: it reads much warmer than the "
                    "weather entity, and is used only while it reads colder"
                )
            else:
                _LOGGER.info("The outdoor sensor is taken into the heating curve again")
        # While the control store fails, its retry once a minute carries the change (PB-16).
        if not coordinator.control_store_failing:
            coordinator.schedule_control_save()
        return check

    def _outdoor_day_mean(self, now: float) -> float | None:
        """The owner's answer (I14.11): without any outdoor reading and the hold over, the last
        day's mean of the plugin's recorded readings — the sensor's, the weather entity's where
        it had none; the weather entity's alone while the sensor is left out (W40-D1 a), with or
        without a reading of its own — over the 24 hours that end at the last good one; ``None``
        with too little recorded, while the last value still holds, and once taken (the controller
        holds it while the readings stay lost)."""
        outdoor = self._session.loop.control.outdoor
        if outdoor.source is OutdoorSource.AVERAGE:
            return None
        since = None if outdoor.updated_at is None else min(outdoor.updated_at, now)
        hold = self.options.loop.control.outdoor_hold_s
        held = outdoor.source is not OutdoorSource.COLD_DAY and outdoor.effective is not None
        if held and since is not None and now - since <= hold:
            return None  # the last value still holds (``DEFAULT_HOLD_S``)
        readings = day_mean_readings(
            self._coordinator.history, left_out=self._outdoor_rejection.kept
        )
        end = outdoor.updated_at if outdoor.updated_at is not None else last_known_at(readings, now)
        return None if end is None else day_mean(readings, min(end, now))

    def _read_back_known(self) -> bool:
        """On a gateway path its setpoint read-back holds a value: without one, a hand-back could
        never be seen to get through, so control does not take the boiler (P-21)."""
        return not gateway_read_back_confirms(self.options) or self._confirmed() is not None

    def _outdoor_suspect(self) -> bool:
        """W40 (W40-D3 a): control keeps the outdoor sensor as stuck or as reading too warm — on
        for as long as it is distrusted, also at a step where the warm one reads colder than the
        weather entity and is used. A sensor reading colder than the weather is no reason: the
        curve uses it."""
        return self._outdoor_rejection.kept

    def _hand_back_alarms(self) -> tuple[str, ...]:
        """The active alarms that latch control (decision 7's allow-list, S-30): another
        controller always, and an ignored write only where the user set it to hand back and a
        thermostat or the boiler's own control takes over (``ControlOptions.reaction``). The
        other allowed alarms hand back without a latch — an internal error and the monitor
        failing as blockers, the lost link through its own rule; heating off ignored from the
        start latches in the loop. No monitor alarm hands back: the monitor's alarms only
        inform, a stored reaction for one is neutralised, and an unknown value never counts."""
        return tuple(
            alarm.value
            for alarm in _LATCHING
            if alarm in self._session.alarms
            and self.options.reaction(alarm.value) is AlarmReaction.HAND_BACK
        )

    def _checks(self) -> tuple[str | None, str | None]:
        """Where the setpoint and heating on/off stand with the device, as shown; the relay path
        shows its own (``relay_check``)."""
        options = self.options
        if self._relay_path:
            return None, None
        loop = self._session.loop
        gateway = gateway_read_back_confirms(options)
        # S-09 (PB-34): an optimistic read-back (``assumed_state``) shows what it was given, as
        # the written entity itself does: it confirms nothing.
        read_back = options.confirmed_entity
        self_echo = bool(read_back) and (
            read_back == options.setpoint_entity or self._assumed(read_back or "")
        )
        setpoint = _shown(
            confirmation(loop.setpoint, options.loop.setpoint_guard), gateway, self_echo
        )
        if not options.loop.ch_writes:
            return setpoint, setpoint  # "off" goes as a low setpoint
        switch: GuardConfig = options.loop.switch_guard
        echo = options.ch_confirmed_entity
        self_echo = bool(echo) and echo == options.ch_entity
        heating = _shown(confirmation(loop.switch, switch), gateway, self_echo)
        if echo and self._assumed(echo) and heating is not None:
            # S-09 (PB-34): an optimistic echo is judged as none; it confirms nothing either.
            heating = Confirmation.UNVERIFIED.value
        return setpoint, heating

    def _assumed(self, entity: str) -> bool:
        """Whether an entity is optimistic (``assumed_state``): it shows what it was given."""
        state = self._hass.states.get(entity)
        return state is not None and state.attributes.get("assumed_state") is True

    def _confirmed_heating(self) -> bool | None:
        """Heating on/off as its echo reports it; ``None`` without one, or with an optimistic
        echo (``assumed_state``), which shows what it was given: judged as none (S-09, PB-34)."""
        entity = self.options.ch_confirmed_entity
        if not entity or self._assumed(entity):
            return None
        return read_on_off(self._hass, entity)

    def _confirmed(self) -> float | None:
        """The setpoint the boiler reports back; ``None`` when unknown. A read-back that reports
        only on change keeps its value, so its age does not make it unknown."""
        entity = self.options.confirmed_entity
        if not entity:
            return None
        reading = read_temperature(self._hass, entity)
        return None if reading.value is None else float(reading.value)

    # --- writes ---------------------------------------------------------------------------

    async def _async_writes(self, out: LoopOutput, now: float) -> None:
        writer = self._writer
        if writer is None:
            if out.heating is not None or out.setpoint is not None:
                _LOGGER.error("Control asked for a write without a writer; nothing written")
            return
        loop = self._session.loop
        # The setpoint first: a gateway applies heating on/off only while its setpoint override
        # is in force. A write that fails is sent again at the next step. Each write is made
        # only once it is due: a stop cancelling the step leaves none behind unawaited (P-52).
        setpoint_ok = heating_ok = False
        if out.setpoint is not None:
            value = out.setpoint.value
            probing = out.setpoint.kind is WriteKind.PROBE
            self._wrote_setpoint = True  # a failed write may reach the device too (PB-30)
            # I23.5: a carry is dated from this write on the monotonic clock too, read before it
            # is sent — never later than the device can have got it.
            sent_at = self._hass.loop.time()
            setpoint_ok = await self._async_write(
                "setpoint", lambda: writer.write_setpoint(value), now, out.setpoint
            )
            if not setpoint_ok:
                loop = replace(loop, setpoint=write_failed(loop.setpoint))
            elif not probing:  # W32: a carry repeats a request, never a probe's value
                self._setpoint_through = (now, sent_at, value)  # I23.5: a carry's date
        if out.heating is not None:
            on = out.heating.value == ON
            heating_ok = await self._async_write(
                "heating", lambda: writer.write_heating(on), now, out.heating
            )
            if not heating_ok:
                loop = replace(loop, switch=write_failed(loop.switch))
        if out.relay is not None:
            relay = out.relay
            action = WriteAction(ON if relay.on else OFF, relay.kind)
            heating_ok = await self._async_write(
                "relay", lambda: writer.write_heating(relay.on), now, action
            )
            if not heating_ok:
                loop = replace(loop, relay=relay_write_failed(loop.relay))
        self._session.loop = loop
        await self._async_remember_command(out, setpoint_ok, heating_ok, now)
        holds = out.decision.command is not None and not out.blocked
        if self._external_renew and holds:
            # Found off after an outage of its device (M15): turned on again at once.
            self._external_renew = False
            await self._async_write(
                "external", writer.renew_external, now, WriteAction(ON, WriteKind.RESEND)
            )
        elif self._keeps_external_alive() and holds:
            # Control holds the boiler: an external-control switch declared expiring is turned on
            # again every keep-alive (P-40), one declared held every five minutes and at once
            # when it came back from unavailable (X1), whatever else is written.
            returned, self._external_returned = self._external_returned, False
            await self._async_write(
                "external",
                lambda: writer.keep_alive(returned),
                now,
                WriteAction(ON, WriteKind.KEEPALIVE),
            )

    def _keeps_external_alive(self) -> bool:
        options = self.options
        return (
            options.hand_back is HandBack.SWITCH
            and options.hand_back_entity_write_type in (WriteType.EXPIRING, WriteType.HELD)
            and self._session.loop.control.controlling
        )

    async def _async_remember_command(
        self, out: LoopOutput, setpoint_ok: bool, heating_ok: bool, now: float
    ) -> None:
        """The last command after a write went through: heating on/off as commanded and the
        setpoint as written. What did not get through keeps its earlier value; a heating state
        never known is not stored. A probe's value is no command (W32): the request stands, as the
        guard keeps it. Stored at once when it matters (``remember_command``), and with no write
        where the rooms alone began or ceased to be heated (W61), or where the moment of the last
        stop changed (W4)."""
        previous = self._last_command
        stop = self._session.loop.control.pause.stopped_at
        if not (setpoint_ok or heating_ok):
            if previous is None:
                return
            rooms = self._rooms_heated(out, previous.heating)
            if not out.blocked and (rooms, stop) != (previous.rooms, previous.stopped_at):
                self._last_command = replace(previous, rooms=rooms, stopped_at=stop)
                self._command_stored = self._last_command
                await self._coordinator.async_save_control_now()
            return
        if setpoint_ok and out.setpoint is not None:
            probing = out.setpoint.kind is WriteKind.PROBE
            setpoint: float | None = (
                self._session.loop.setpoint.written if probing else out.setpoint.value
            )
        else:
            setpoint = None if previous is None else previous.setpoint
        if heating_ok and out.heating is not None:
            heating: bool | None = out.heating.value == ON
        elif out.heating is None:
            heating = out.heating_on  # not written now: as last written
        else:
            heating = None if previous is None else previous.heating  # its write failed
        if heating is None:
            return
        command, save_now = remember_command(
            self._command_stored, heating, setpoint, now, self._rooms_heated(out, heating), stop
        )
        self._last_command = command
        if save_now:
            self._command_stored = command
            await self._coordinator.async_save_control_now()

    def _rooms_heated(self, out: LoopOutput, heating: bool) -> bool | None:
        """W61 (R6): whether the rooms are heated by the command the boiler has (``heating``), as
        this step decided it; as last remembered where the step gave none, or one that did not get
        through."""
        command = out.decision.command
        if command is not None and command.ch_enable == heating:
            return self._session.loop.control.heats_rooms
        return None if self._last_command is None else self._last_command.rooms

    async def _async_write(
        self, kind: str, write: Callable[[], Awaitable[None]], now: float, action: WriteAction
    ) -> bool:
        session = self._session
        probe = session.loop.setpoint.probe
        probing = action.kind is WriteKind.PROBE
        first_probe = probing and probe is not None and probe.started_at == now
        if not self._holding or action.kind is WriteKind.REWRITE or first_probe:
            # Before the attempt: a write reported as failed may still reach the boiler, and
            # the one rewrite a day must be remembered even if Home Assistant crashes now — so
            # must a probe's value, which is not the last command (W32).
            held = self._holding
            self._holding = True
            if await self._coordinator.async_save_control_now() is False:
                # PB-16: not stored, so not written — a crash would forget the boiler holds a
                # value of ours; the blocker that follows hands back what the session holds.
                self._holding = held
                return False
        if self._hand_back_pending:
            # PB-13: the session takes the boiler — the earlier hand-back is folded into this
            # session's at its first write attempt, whatever its outcome: the session's own
            # hand-back gives back whatever the earlier one left (every hand-back is whole),
            # and the earlier one's targets are no longer judged, as the session's own writes
            # would look like another controller's.
            self._hand_back_done()
            self._hand_back_shown = None
        try:
            await write()  # made only now, after the save (P-52)
        except WriteError as err:
            # An expected failure: its message, no trace (PB-40).
            if kind in self._write_warned:
                _LOGGER.debug("The boiler %s write failed again: %s", kind, err)
            else:
                _LOGGER.warning(
                    "A boiler write failed; sent again at every step until it works: %s", err
                )
            self._write_warned[kind] = None
            session.failing.add(kind)
            session.alarms.add(ControlAlarm.WRITE_FAILED)
            return False
        if kind in self._write_warned:
            since = clock_start(self._write_warned[kind], now)  # a clock set back too (C9)
            if now - since >= WRITE_RECOVERED_S:
                _LOGGER.info("The boiler %s write works again", kind)
                del self._write_warned[kind]
            else:
                self._write_warned[kind] = since
        session.failing.discard(kind)
        if not session.failing:  # each kind of write clears only its own failure
            session.alarms.discard(ControlAlarm.WRITE_FAILED)
        # A restored command went through (decision 3): the restore is done — and so is what a
        # settings save's carry left to it (I23.5).
        self._restore_pending = False
        self._restore_carry = None
        self._carried_whole = False
        self._carry_clock = None
        self._hand_back_shown = None
        if self._taken_issue:
            # Control has the boiler again: what another controller held after the last
            # hand-back is past.
            entry_id = self._coordinator.config_entry.entry_id
            ir.async_delete_issue(self._hass, DOMAIN, f"{TAKEN_ISSUE}_{entry_id}")
            self._taken_issue = False
        if action.kind is not WriteKind.KEEPALIVE and (not probing or first_probe):
            # A repeat changes nothing, a probe's value sent again among them.
            self._last_change_at = now
        # I22.19: control's commands went out again after the interface's restart.
        self._restarts, done = commands_sent(self._restarts, dt_util.utcnow().timestamp())
        self._journal_restarts(done)
        return True

    # --- hand-back ------------------------------------------------------------------------

    async def _async_hand_back_writes(self, now: float) -> None:
        """The hand-back write, which no guard holds back. When the boiler holds nothing of ours
        there is nothing to give back."""
        if self._holding or self._hand_back_pending:
            await self._async_try_hand_back(now, new=True)
        self._hand_back_at = now
        self._last_change_at = now
        self._forget_last_command()  # the session ended; a stop's own hand-back keeps it
        await self._coordinator.async_save_control_now()  # a latch set with it must survive a crash

    async def _async_try_hand_back(
        self, now: float, new: bool = False, only: set[str] | None = None
    ) -> None:
        """One attempt at the safe hand-back; a failure is kept, shown and retried until it goes
        through. ``new``: the session's own hand-back, which writes every part — the setpoint a
        timeout releases through included; a later attempt at the same debt writes only what is
        still owed (``only``: just these targets — a lost command). The debt is marked and stored
        at once before anything is written, so whatever cuts the attempt short — any exception,
        a cancel inside a service, a crash — leaves it owed (P-42); a real cancellation passes,
        the debt kept. A target that does not show the hand-back yet stays owed until it does.
        I23.5 (R3.5): the hand-back a settings save's carry skipped is made whole — as ``new`` —
        on every path while the carry is fresh; past its window the device has let go by itself,
        and the attempt runs as after a restart."""
        if self._carried_whole:
            clock = self._carry_clock
            if clock is not None and carry_fresh(clock[0], self._hass.loop.time(), clock[1]):
                new = True
            else:
                self._carried_whole = False
                self._carry_clock = None
        self._release_from = self._value_to_leave()
        self._release_probe = self._probe_to_leave()
        if new:
            self._release_baseline = self._session_baseline()
        self._hand_back_pending = True
        self._hand_back_retry_at = now + HAND_BACK_RETRY_S
        self._hand_back_tried_at = now
        await self._async_store_owed()
        skip = self._skip(new, only)
        self._attempt_whole = False
        try:
            writer = self._writer or self._writer_factory(self._hass, self.options)
            checks = await writer.hand_back(
                release_from=self._release_from,
                baseline=self._release_baseline,
                write_timeout_s=STOP_WRITE_TIMEOUT_S if self._stopping else None,
                skip=skip,
                once=self._step_aside(),
            )
        except asyncio.CancelledError as err:
            if _cancelled_from_outside():
                raise  # a real cancellation: the debt stays marked and stored
            self._attempt_failed(now, err, expected=False)
            return
        except HandBackFailed as err:  # a part failed; what did go out is followed all the same
            self._follow_targets(err.checks, now, skip, new, _written_at(now))
            if not self._all_done():
                self._attempt_failed(now, err, expected=True)
                return
            _LOGGER.warning("Part of the hand-back failed, yet every target shows it: %s", err)
        except WriteError as err:
            self._attempt_failed(now, err, expected=True)
            return
        except Exception as err:  # a bug must not lose the debt either
            count_failed(self._hass, "hand_back")
            self._attempt_failed(now, err, expected=False)
            return
        else:
            self._attempt_whole = True
            self._carried_whole = False  # I23.5: it went out whole once; retries as after it
            self._follow_targets(checks, now, skip, new, _written_at(now))
        if not self._all_done():
            self._hand_back_pending = True
            self._coordinator.schedule_control_save()
            return
        await self._async_hand_back_confirmed()

    def _skip(self, new: bool, only: set[str] | None) -> set[str]:
        """Targets an attempt leaves alone: one another controller holds; after the session's
        own hand-back also one done, one showing a third value being judged, and the setpoint a
        timeout releases through — each write would arm its timer again; a gateway whose
        commands went through gets all but the lowest again."""
        skip = set(self._taken_targets)
        if new:
            return skip
        skip |= {key for key, target in self._targets.items() if target.done or target.third}
        if self.options.hand_back is HandBack.TIMEOUT and self.options.setpoint_entity:
            skip.add(self.options.setpoint_entity)
        gateway = self.options.confirmed_entity
        if gateway_release_hands_back(self.options) and gateway in self._targets:
            # Its commands went through once for this debt (a gateway's target is followed only
            # then): heating on and the release again, never the lowest over the thermostat
            # (PB-10).
            skip.add(gateway)
        if only is not None:
            skip |= {key for key in self._targets if key not in only}
        return skip

    async def _async_store_owed(self) -> None:
        """The debt in the store before a hand-back's first write. A store that cannot be written
        does not hold the hand-back up: the boiler gets its own control back all the same."""
        try:
            stored = await self._coordinator.async_save_control_now()
        except Exception:
            count_failed(self._hass, "hand_back")
            _LOGGER.exception("Could not store the owed hand-back before making it; made anyway")
            return
        if stored is False:  # PB-16: told once when the store began to fail, and why
            _LOGGER.debug("Could not store the owed hand-back before making it; made anyway")

    def _value_to_leave(self) -> float | None:
        """The setpoint the plugin last wrote, which a release must leave: this session's, else
        the last command stored, else the one an earlier attempt at the same debt had; ``None``
        when none is known."""
        written = self._session.loop.setpoint.written
        if written is not None:
            return written
        command = self._last_command
        if command is not None and command.setpoint is not None:
            return command.setpoint
        return self._release_from

    def _probe_held(self) -> float | None:
        """W32: a probe's value the boiler may still hold: the setpoint guard's, else the one the
        owed hand-back was made with."""
        held = self._session.loop.setpoint.probe_held
        return held if held is not None else self._release_probe

    def _probe_to_leave(self) -> float | None:
        """W32: the probe's value a release must leave beside ``_value_to_leave``: the guard's,
        else the one it had before the step that decided the hand-back, else an earlier
        attempt's at the same debt; ``None`` where no probe's value may be held."""
        held = self._session.loop.setpoint.probe_held
        for value in (held, self._probe_noted):
            if value is not None:
                return value
        return self._release_probe

    def _session_baseline(self) -> float | None:
        """The read-back from before the session's first write — what a timeout hand-back
        releases back to; ``None`` when not known."""
        baseline = self._session.loop.setpoint.baseline
        return baseline if baseline is not None else self._baseline

    def _attempt_failed(self, now: float, err: BaseException, expected: bool) -> None:
        """An attempt that did not get through: owed, shown, and sent again a minute later.
        Within the start grace a target not back yet (``expected``: a failed write) is only sent
        again at the next step, logged at DEBUG (P-50); anything else — a bug — shows at once."""
        self._hand_back_pending = True
        self._attempts_failed += 1
        if expected and self._in_start_grace(now):
            _LOGGER.debug("The hand-back the last run left owed did not get through yet: %s", err)
            self._hand_back_retry_at = now
        else:
            if self._hand_back_logged:
                _LOGGER.debug("Handing control back failed again: %s", err)
            else:
                _LOGGER.error(
                    "Handing control back failed; retrying every minute: %s", err, exc_info=err
                )
                self._hand_back_logged = True
            self._hand_back_failed = True
            self._hand_back_retry_at = now + HAND_BACK_RETRY_S
        self._hand_back_shown = self._shown_now()
        self._coordinator.schedule_control_save()
        self._report_owed()

    async def _async_hand_back_confirmed(self) -> None:
        """Every target shows the hand-back, or another controller holds it: the boiler has its
        own control back. Unless this is a stop's own hand-back, the last command is not to be
        given again."""
        self._hand_back_shown = self._shown_now()
        self._holding = False
        self._hand_back_done()
        self._coordinator.unreadable_handed_back()  # SB-39: its notice goes
        if self._forget_last_command():
            await self._coordinator.async_save_control_now()

    async def _async_follow_hand_back(self, now: float) -> None:
        """An owed hand-back, at every step: done once every target shows it or another
        controller holds it. A held target not shown a step after its release, and a timeout
        not released three minutes after the device's own timeout, show as failed — not within
        the start grace (P-50);
        a lost command is written again at once; every minute what is still owed is sent again
        (after a retry check of the third values a held target shows), and a target unconfirmed
        by then shows as failed. A timeout hand-back is never written again."""
        self._evaluate(now)
        if self._targets and self._all_done():
            await self._async_hand_back_confirmed()
            return
        self._alarm_if_unconfirmed(now)
        lost = {key for key, target in self._targets.items() if target.lost}
        if lost:
            await self._async_try_hand_back(now, only=lost)
            return
        # A retry further ahead than planned means the wall clock went back: due now (C9).
        self._hand_back_retry_at = clock_due(self._hand_back_retry_at, now, HAND_BACK_RETRY_S)
        if now < self._hand_back_retry_at:
            return
        self._judge_third_values(now)
        if self._targets and self._all_done():
            await self._async_hand_back_confirmed()
            return
        unconfirmed = [
            key
            for key, target in self._targets.items()
            if not target.done and target.check.kind is not CheckKind.BACK_TO_BASELINE
        ]
        try:
            if unconfirmed:
                self._unconfirmed(now, unconfirmed)
        finally:
            # An owed issue that cannot be raised — the issue registry failing — does not stop
            # the attempt (L1); its error is raised after it.
            await self._async_try_hand_back(now)

    def _alarm_if_unconfirmed(self, now: float) -> None:
        """A held target keeps what it was given: not released a step after its release, the
        boiler stays at the lowest water temperature — an alarm at once. A timeout hand-back
        writes nothing more: not released three minutes after the device's own timeout since
        its last write, an alarm (decision 5 of 0.2.3)."""
        timeout_s = self.options.hand_back_timeout_s
        for target in self._targets.values():
            target.sent_at = clock_start(target.sent_at, now)  # a clock set back (C9, PB-28)
        late = [
            key
            for key, target in self._targets.items()
            if not target.done
            and (
                (target.check.held and now - target.sent_at >= HELD_UNCONFIRMED_S)
                or (
                    target.check.kind is CheckKind.BACK_TO_BASELINE
                    and timeout_late(now - target.sent_at, timeout_s)
                )
            )
        ]
        if late and not self._hand_back_failed:
            self._unconfirmed(now, late)

    def _unconfirmed(self, now: float, targets: Sequence[str]) -> None:
        """Targets that do not show the hand-back in time: shown as failed, with the fixable
        owed issue — the only way to settle the debt by hand while the entry runs (S-45, PB-12)
        — and logged once; within the start grace only at DEBUG (P-50)."""
        shown = ", ".join(sorted(targets))
        if self._in_start_grace(now):
            _LOGGER.debug("The hand-back the last run left owed is not shown yet: %s", shown)
            return
        if not self._hand_back_logged:
            _LOGGER.error(
                "The hand-back was not confirmed by %s; sending it again every minute", shown
            )
            self._hand_back_logged = True
        self._hand_back_failed = True
        self._hand_back_shown = self._shown_now()
        self._report_owed()

    def _judge_third_values(self, now: float) -> None:
        """The retry check of held value targets (W3, W6): a third value held at consecutive
        checks — two a minute apart, three over two minutes with hot water unknown, none during
        a draw or two minutes after it — is another controller's. While one is shown, its retry
        write is held back. F7: judged only once the hand-back write to the target got through
        in this debt, and not while a trace of an outage of the target or its device, or a
        restart, seen since says the device lost it — a held master restarting during the
        hand-back comes back with its own start value; the target stays owed and is written
        again at the next retry. F27: a held target handed to its own control (judged as an
        expiring one) is watched alike, and a steady value not ours that was never reported
        again after the command is its own control's: released, not another controller's."""
        dhw = self._note_hot_water(now)
        recent = self._dhw_seen_at is not None and now - self._dhw_seen_at <= DHW_QUIET_S
        for target in self._targets.values():
            check = target.check
            if target.done or not check.held or check.kind not in _WATCHED_KINDS:
                continue
            outage_at = self._outage_at({check.entity_id, check.key})
            if not third_value_judged(target.delivered_at, outage_at, now):
                target.third = False
                target.watch = None
                continue
            value = read_temperature(self._hass, check.entity_id).value
            target.third = third_value(replace(check.rule, probe=self._release_probe), value)
            target.watch, steady = watch_foreign(target.watch, value, target.third, dhw, recent)
            if steady and check.kind is CheckKind.LEAVES_VALUE:
                target.released = True
                target.third = False
            elif steady:
                self._taken_by_other(target)

    def _note_hot_water(self, now: float) -> bool | None:
        """Hot water now as control judges a draw (``None``: unknown; I19.3), and when it last
        ran."""
        dhw = self._coordinator.draw_now(self._coordinator.transport.snapshot(now))
        self._note_draw(now, dhw)
        return dhw

    def _all_done(self) -> bool:
        return all(target.done for target in self._targets.values())

    def _follow_targets(
        self,
        checks: Sequence[HandBackCheck],
        now: float,
        skip: set[str],
        new: bool,
        written_at: float,
    ) -> None:
        """The targets an attempt stands for. One written now starts afresh — the one a stored
        debt had judged held by another controller stays so; one left alone keeps what its
        read-back showed. Each report of them is looked at as it comes: a release shown only for
        a moment still counts, and a stop waiting for them ends once all show the hand-back.
        ``written_at``: when the attempt's writes ended — what got through is delivered then."""
        if new:
            self._targets = {}
        for check in checks:
            key = check.key
            known = self._targets.get(key)
            if known is not None and key in skip:
                continue
            target = _Target(check, now)
            target.seen = known is not None and known.seen
            target.taken = key in self._taken_targets
            target.delivered_at = written_at if check.written else None
            self._targets[key] = target
        self._watch_targets()
        self._evaluate(now)

    def _watch_targets(self) -> None:
        if self._checks_unsub is not None:
            self._checks_unsub()
            self._checks_unsub = None
        entities = sorted({target.check.entity_id for target in self._targets.values()})
        if entities:
            self._checks_unsub = async_track_state_change_event(
                self._hass, entities, self._on_check_report
            )

    def _evaluate(self, now: float) -> None:
        """What each target's read-back shows now. A value target's release seen once counts
        from then on: pyotgw shows the accepted CS=0 only until the boiler's next report. An
        optimistic target is done once written. A two-valued target is judged at every report.
        A timeout target only once the device's own timeout has run since its last write: before
        it the device holds the lowest, whatever its read-back shows (decision 5 of 0.2.3). A
        gateway's release also shows as the OpenTherm thermostat's own request (PB-10)."""
        own = self._thermostat_value() if gateway_read_back_confirms(self.options) else None
        for target in self._targets.values():
            check = target.check
            if target.taken or (target.released and check.kind is not CheckKind.SWITCH):
                continue
            if check.source is CheckSource.ASSUMED:
                target.released = target.released or check.written
            elif check.kind is CheckKind.SWITCH:
                self._judge_two_valued(target, now)
            elif check.kind is not CheckKind.BACK_TO_BASELINE or timeout_lapsed(
                now - target.sent_at, self.options.hand_back_timeout_s
            ):
                state = self._hass.states.get(check.entity_id)
                value = temperature_from_state(state, unitless(self._hass)).value
                rule = replace(check.rule, own=own, probe=self._release_probe)
                # The plugin's last value unknown: a report after the command, as ever.
                carried = not self._wrote_setpoint and rule.release_from is not None
                reported = carried or _reported_after(state, check)
                if released(
                    rule,
                    value,
                    reported_after=reported,
                    own_value_counts=self._own_value_counts(target, now),
                ):
                    target.released = True
        self._hand_back_shown = self._shown_now()

    def _own_value_counts(self, target: _Target, now: float) -> bool:
        """Whether a value away from ours may be the device's own release. A held target handed
        to its own control (F27) is judged so only once the hand-back write got through in this
        debt and with no trace of an outage or a restart since: a device that lost the command
        comes back with its own start value, stays owed and is written again (F7)."""
        check = target.check
        if not check.held:
            return True
        outage_at = self._outage_at({check.entity_id, check.key})
        return third_value_judged(target.delivered_at, outage_at, now)

    def _judge_two_valued(self, target: _Target, now: float) -> None:
        check = target.check
        state = self._hass.states.get(check.entity_id)
        traced = outage_seen(self._outages, self._trace_entities(check.entity_id), now)
        verdict = judge_switch(
            None if state is None else state.state,
            str(check.expected),
            target.seen,
            traced or trace_seen(self._restart_at, now),  # X1's trace, the restart included
            check.known,
        )
        target.released = verdict is SwitchVerdict.RELEASED
        target.lost = verdict is SwitchVerdict.LOST
        if target.released:
            target.seen = True
        elif verdict is SwitchVerdict.TAKEN:
            self._taken_by_other(target)

    def _taken_by_other(self, target: _Target) -> None:
        """Another controller holds the target: the hand-back counts as done there and is not
        written again — told once in the log, and by a repair issue."""
        target.taken = True
        target.released = target.lost = target.third = False
        key = target.check.key
        if key in self._taken_targets:
            return
        self._taken_targets.add(key)
        _LOGGER.warning(
            "After the hand-back another controller holds %s: the hand-back counts as done there "
            "and is not sent again",
            key,
        )
        self._report_taken()
        self._coordinator.schedule_control_save()

    def _report_taken(self) -> None:
        """The repair issue of a target another controller holds after the hand-back: an error
        where the hand-back stops heating, else a warning. V7's issue for a control that stepped
        aside from another controller says so already."""
        entry_id = self._coordinator.config_entry.entry_id
        issues = ir.async_get(self._hass)
        if issues.async_get_issue(DOMAIN, f"{LATCHED_ISSUE}_{entry_id}") is not None:
            return
        stops = self._stops_heating()
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            f"{TAKEN_ISSUE}_{entry_id}",
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if stops else ir.IssueSeverity.WARNING,
            translation_key=TAKEN_ISSUE,
            translation_placeholders={"target": ", ".join(sorted(self._taken_targets))},
        )
        self._taken_issue = True

    # --- the monitor failing (V6, the user's answer I) ------------------------------------------

    def _monitor_issue_id(self) -> str:
        return f"{MONITOR_ISSUE}_{self._coordinator.config_entry.entry_id}"

    def _monitor_issue_left(self) -> float | None:
        """The monitor's issue an earlier run of this entry left up (a reload keeps it): when its
        failures began — the time it kept, else when the issue was raised — so the note follows
        once control holds the boiler again; ``None`` without one, or with only its note."""
        issue = ir.async_get(self._hass).async_get_issue(DOMAIN, self._monitor_issue_id())
        if issue is None or not issue.active or issue.translation_key != MONITOR_ISSUE:
            return None
        since = (issue.data or {}).get("since")
        if isinstance(since, bool) or not isinstance(since, int | float):
            return issue.created.timestamp()
        return float(since) if math.isfinite(since) else issue.created.timestamp()

    def _report_monitor_failed(self, now: float) -> None:
        """The monitor has failed for five minutes and control handed back the boiler it held: a
        repair issue — an error where the hand-back stops heating, else a warning. Raised anew,
        so an earlier one the user dismissed does not hide it."""
        since = self._coordinator.monitor_lost_from
        since = now if since is None else since
        stops = self._stops_heating()
        _LOGGER.warning(
            "The plugin's monitor has failed for five minutes: control hands the boiler back, "
            "and resumes on its own once the monitor works again"
        )
        issue_id = self._monitor_issue_id()
        ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR if stops else ir.IssueSeverity.WARNING,
            translation_key=MONITOR_ISSUE,
            data={"since": since},
        )
        self._monitor_issue_since = since

    def _note_monitor_recovered(self, now: float) -> None:
        """Control holds the boiler again after the monitor's hand-back: the issue becomes the
        information note — from the first failure to the first good refresh — under the same id,
        a warning, as Home Assistant has no information level."""
        since = self._monitor_issue_since
        self._monitor_issue_since = None
        until = self._coordinator.monitor_works_since
        until = now if until is None else until
        _LOGGER.info("The plugin's monitor works again: control has resumed")
        issue_id = self._monitor_issue_id()
        ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=MONITOR_NOTE,
            translation_placeholders={
                "since": _local_minute(now if since is None else since),
                "until": _local_minute(until),
            },
        )

    def _delete_monitor_issue(self) -> None:
        self._monitor_issue_since = None
        ir.async_delete_issue(self._hass, DOMAIN, self._monitor_issue_id())

    def _trace_entities(self, entity_id: str | set[str]) -> set[str]:
        """Where an outage of a target would show (X1's trace): the target, its read-back, the
        optional restart indicator, and every entity of the same device the plugin reads or
        writes."""
        found = {entity_id} if isinstance(entity_id, str) else set(entity_id)
        if self.options.ch_entity in found and self.options.ch_confirmed_entity:
            found.add(self.options.ch_confirmed_entity)
        if self.options.restart_entity:
            found.add(self.options.restart_entity)  # unavailable or unknown: a trace too
        registry = er.async_get(self._hass)
        devices = {
            entry.device_id
            for entry in (registry.async_get(entity) for entity in list(found))
            if entry is not None and entry.device_id is not None
        }
        if not devices:
            return found
        for other in self._outages:
            other_entry = registry.async_get(other)
            if other_entry is not None and other_entry.device_id in devices:
                found.add(other)
        return found

    def _outage_at(self, entities: set[str]) -> float | None:
        """When the last trace of an outage around these entities was seen: one of them, or
        another entity of the same device, unavailable, unknown or missing; or a restart the
        optional indicator showed (Q3.7)."""
        moments = [
            self._outages[entity]
            for entity in self._trace_entities(entities)
            if entity in self._outages
        ]
        if self._restart_at is not None:
            moments.append(self._restart_at)
        return max(moments) if moments else None

    def _returned(self, key: str, entity: str | None) -> bool:
        """Whether a target came back from unavailable or unknown since the last step."""
        if not entity:
            return False
        state = self._hass.states.get(entity)
        up = state is not None and state.state not in UNAVAILABLE_STATES
        was_down = self._targets_down.get(key, False)
        self._targets_down[key] = not up
        return up and was_down

    def _thermostat_value(self) -> float | None:
        """The OpenTherm thermostat's own requested water setpoint, where a gateway has one and
        the optional field is mapped; ``None`` otherwise, or while it is unavailable."""
        options = self.options
        entity = options.thermostat_setpoint_entity
        if not entity or options.topology is not Topology.GATEWAY_WITH_THERMOSTAT:
            return None
        return read_temperature(self._hass, entity).value

    def _contexts(self, now: float, dhw: bool | None) -> tuple[GuardContext, GuardContext]:
        """What each guard knows beside its read-back: the trace of an outage around its target,
        the thermostat's own request (the setpoint), hot water, the target back from unavailable
        or unknown, the last command stored (never a baseline), and when its read-back last
        changed — a report older than a send is never that send's read-back (Z4R3-01)."""
        options = self.options
        gateway = gateway_read_back_confirms(options)
        setpoint_target = options.confirmed_entity if gateway else options.setpoint_entity
        if gateway:
            heating_target = options.ch_confirmed_entity or options.confirmed_entity
        else:
            heating_target = options.ch_entity if options.loop.ch_writes else None
        setpoint_around = {e for e in (setpoint_target, options.confirmed_entity) if e}
        heating_around = {e for e in (heating_target, options.ch_confirmed_entity) if e}
        last = self._last_command
        return (
            GuardContext(
                outage_at=self._outage_at(setpoint_around),
                thermostat=self._thermostat_value(),
                dhw=dhw,
                returned=self._returned("setpoint", setpoint_target),
                last_command=None if last is None else last.setpoint,
                reported_at=self._changed_at(options.confirmed_entity),
                highest=self._probe_highest(),
            ),
            GuardContext(
                outage_at=self._outage_at(heating_around),
                dhw=dhw,
                returned=self._returned("heating", heating_target),
                last_command=None if last is None else (ON if last.heating else OFF),
                reported_at=self._changed_at(options.ch_confirmed_entity),
            ),
        )

    def _probe_highest(self) -> float | None:
        """W32 (Q2): the highest water a probe may ask for, °C: the cap in force — the floor's
        included —, which the loop lowers further to the circuits' of this step, and what the
        setpoint entity accepts. ``None``: no probe now, and one running ends with the request
        sent again — where the connection allows none (``control_config.probe_allowed``); the
        read-back only shows what it was given, by its optimistic state or as a gateway's own
        entity; or the control store fails, so a crash could forget the probe. The loop puts its
        value on the entity's grid."""
        options = self.options
        read_back = options.confirmed_entity
        if not options.loop.setpoint_guard.probe or not read_back or self._assumed(read_back):
            return None
        entry = er.async_get(self._hass).async_get(read_back)
        if entry is not None and entry.platform in _NOT_THE_BOILERS_REPORT:
            return None
        if self._coordinator.control_store_failing:
            return None
        control = options.loop.control
        highest = write_bounds(control.limits, control.circuit_max, control.boiler_max)[1]
        accepted = read_bounds(self._hass, options.setpoint_entity or "")[1]
        return highest if accepted is None else min(highest, accepted)

    def _changed_at(self, entity: str | None) -> float | None:
        """When a read-back last changed, as Home Assistant shows it; ``None`` without one."""
        state = self._hass.states.get(entity) if entity else None
        return None if state is None else state.last_changed.timestamp()

    def _watch_external(self, now: float) -> None:
        """M14, M15, M17: while control holds the boiler through the external-control switch it
        turned on, the switch is read at every step. Off after an outage of the switch or its
        device (unavailable, unknown or missing within five minutes, or a restart seen) — turned
        on again at once, counted as a lost command. Declared expiring and off after more than
        two keep-alives in which the plugin did not turn it on (the boiler link stale, say) —
        the plugin's own lapse: turned on again once control writes, not counted, not an outside
        change (Z4-09). Off with no trace otherwise — a person, an automation, its own button,
        while it stayed available — another controller: the plugin steps aside at once, with no
        rewrite (the whole safe hand-back; the switch, already off, counts as released). Not
        judged while unknown, nor before it was read back on — but that only for 5 minutes after
        the plugin turned it on (Z4R2-03, K4.3): one never seen on, stuck or put back within a
        step, is then judged as these rows say."""
        options = self.options
        entity = options.hand_back_entity
        returned = self._returned("external", entity)
        control = self._session.loop.control
        if (
            options.hand_back is not HandBack.SWITCH
            or not entity
            or self._writer is None
            or not control.controlling
            or control.latched
        ):
            self._external_seen_on = False
            self._external_returned = False
            self._external_unseen_since = None
            return
        self._external_returned = self._external_returned or returned
        state = self._hass.states.get(entity)
        on = None if state is None else parse_binary(state.state)
        if on is True:
            self._external_seen_on = True
            self._external_unseen_since = None
            return
        if on is None:
            return
        if not self._external_seen_on and not self._external_unseen_too_long(now):
            return  # not seen on since the plugin turned it on: within the timeout
        self._external_seen_on = False
        self._external_unseen_since = None
        traced = outage_seen(self._outages, self._trace_entities(entity), now) or trace_seen(
            self._restart_at, now
        )
        if traced:
            _LOGGER.info(
                "The external-control switch came back off after an outage of its device: "
                "switched on again"
            )
            self._external_renew = True
            loop = self._session.loop
            self._session.loop = replace(loop, losses=add_loss(loop.losses, now, "external"))
            return
        if self._external_lapsed(now):
            _LOGGER.info(
                "The external-control switch lapsed while the plugin was not renewing it: "
                "switched on again once control writes"
            )
            self._external_renew = True
            return
        _LOGGER.warning(
            "The external-control switch was switched off while it stayed available: control "
            "steps aside without a fight"
        )
        self._session.alarms.add(ControlAlarm.OUTSIDE_CHANGE)
        self._step_aside_seen = {"target": entity, "value": "off"}  # the latch issue names it

    def _external_unseen_too_long(self, now: float) -> bool:
        """Z4R2-03: the external-control switch not seen on since the plugin turned it on, for
        longer than ``PREVIOUS_EXEMPT_S`` (5 minutes, K4.3, as heating on/off's previous state) —
        no longer exempt. Not turned on yet: nothing to judge."""
        writer = self._writer
        on_at = None if writer is None else writer.external_on_at
        if on_at is None:
            return False
        if self._external_unseen_since is None:
            self._external_unseen_since = on_at  # the turn-on not seen since
        # A clock set back (C9, PB-28): the exemption counts from now, not until it catches up.
        self._external_unseen_since = clock_start(self._external_unseen_since, now)
        return now - self._external_unseen_since > PREVIOUS_EXEMPT_S

    def _external_lapsed(self, now: float) -> bool:
        """M17 for the external-control switch (Z4-09): declared expiring, and not turned on by
        the plugin for more than two keep-alives — as an expiring override, it lapses in the
        plugin's own silence. When it was last turned on not known: not taken for a lapse."""
        writer = self._writer
        if writer is None or self.options.hand_back_entity_write_type is not WriteType.EXPIRING:
            return False
        on_at = writer.external_on_at
        return on_at is not None and now - on_at > 2 * KEEPALIVE_S

    def _shown_now(self) -> str | None:
        """Where the hand-back stands, as ``hand_back_confirmation`` shows it."""
        views = [
            TargetView(target.released, target.taken, target.check.source)
            for target in self._targets.values()
        ]
        gateway = gateway_read_back_confirms(self.options)
        found = shown(views, gateway, self._hand_back_failed)
        if found is None and self._hand_back_pending:
            found = (
                HandBackConfirmation.NOT_CONFIRMED
                if self._hand_back_failed
                else HandBackConfirmation.WAITING
            )
        return None if found is None else found.value

    @callback
    def _on_check_report(self, event: Event[EventStateChangedData]) -> None:
        self._note_outage(event)
        self._evaluate(dt_util.utcnow().timestamp())
        if self._targets and self._all_done() and self._checks_seen is not None:
            self._checks_seen.set()

    async def _async_wait_for_checks(self, until: float) -> None:
        """At a stop: the hand-back's targets get until ``until`` (the loop's clock) to show it.
        One that does not is told once, with the targets and the time waited: the debt is
        stored, its repair issue raised, and the next start sends it again."""
        seen = asyncio.Event()
        self._checks_seen = seen
        waited = max(0.0, until - self._hass.loop.time())
        try:
            if not self._all_done():
                async with asyncio.timeout_at(until):
                    await seen.wait()
        except TimeoutError:
            unshown = ", ".join(sorted(key for key, t in self._targets.items() if not t.done))
            _LOGGER.warning(
                "The hand-back at the stop went out, but %s did not show it within %.0f s; it "
                "stays owed and is sent again at the next start",
                unshown,
                waited,
            )
            return
        finally:
            self._checks_seen = None
        await self._async_hand_back_confirmed()

    # --- the trace of an outage (X1's rule; V5 judges two-valued targets by it) ---------------

    def _track_outages(self, now: float) -> None:
        """When each entity the plugin reads or writes was last unavailable, unknown or missing.
        The unit's start counts as such a moment for all of them: nothing before it was seen."""
        entities = sorted({*self.options.entities, *self._coordinator.config.signals.values()})
        self._outages = dict.fromkeys(entities, now)
        if self.options.restart_entity:
            self._restart_value = restart_reading(
                self._hass.states.get(self.options.restart_entity)
            )[0]
        if entities:
            self._unsubs.append(
                async_track_state_change_event(self._hass, entities, self._note_outage)
            )

    @callback
    def _note_outage(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        old, new = event.data["old_state"], event.data["new_state"]
        now = dt_util.utcnow().timestamp()
        if entity_id in self._outages and any(
            state is None or state.state in UNAVAILABLE_STATES for state in (old, new)
        ):
            self._outages[entity_id] = now
            if entity_id == self.options.relay.entity:
                self._relay_outages += 1  # PB-44: its return is passed to the next step
        if entity_id == self.options.relay.entity and (
            old is None or new is None or old.state != new.state
        ):
            # R7: whether the relay's change carried one of the plugin's own write contexts.
            writer = self._writer
            self._relay_ours = (
                new is not None and isinstance(writer, RelayWriter) and writer.ours(new.context.id)
            )
            before, after = self._relay_on(entity_id, old), self._relay_on(entity_id, new)
            if new is not None and before is not None and after is not None and before != after:
                # Its own switch between on and off (Z4R2-01): an on-period counts from such an
                # "on", never from a return from unavailable or unknown.
                self._relay_flipped_at = new.last_changed.timestamp()
        if entity_id == self.options.restart_entity:
            # Q3.7: a restart the device's entities may never show as unavailable.
            value, kind = restart_reading(new)
            if value is not None:
                restarted = restart_seen(self._restart_value, value, kind)
                if restarted:
                    self._restart_at = now
                    self._interface_restarted(now)  # I22.19
                self._restart_value = value
                if restarted:
                    # W29: last, once the value is kept — an error in the count must never make a
                    # later reading of the same value a restart again, a false trace.
                    self._count_restarts(now, restarted=True)

    # --- I22.19: a restart of the boiler's interface ---------------------------------------

    def _interface_restarted(self, now: float) -> None:
        """The indicator showed the interface restarting (``core.interface_restart``): a new
        restart is kept for the breaks and the starts and journaled — at once while control does
        not hold the boiler, else once its commands went out again. Nothing is sent because of
        it (not chosen, 2026-12-08): the next write comes as it would have. Only the unit that
        runs control tells it: one handing back through an earlier route sees the same
        indicator."""
        if self._for_another or self.hand_back_only:
            return
        self._restarts, new = restart_shown(self._restarts, now)
        if not new:
            return  # the same restart: a jump, a value back, an indicator that keeps changing
        self._coordinator.note_interface_restart(now)
        if self._session.loop.control.controlling and not (self._stopped or self._stopping):
            self._restarts, over = waiting_for_commands(self._restarts, now)
            self._journal_restarts(over)
        else:
            self._journal_restarts((Restarted(now, None),))

    def _follow_interface_restarts(self) -> None:
        """After each step: a restart still waiting while control no longer holds the boiler —
        handed back, switched off, stopped by a blocker or an error — gets no duration."""
        if self._restarts.waiting and not self._session.loop.control.controlling:
            self._restarts, done = let_go(self._restarts)
            self._journal_restarts(done)

    def _journal_restarts(self, done: Sequence[Restarted]) -> None:
        for restarted in done:
            self._coordinator.journal_interface_restart(restarted.at, restarted.duration)

    # --- W29: how often the boiler's interface restarted ------------------------------------

    @property
    def restart_count_failing(self) -> bool:
        """The restarts could not be counted the last time: the count is not known, until one is
        counted again. Told to the user's view only; control reads neither."""
        return self._restart_count_failing

    def _count_restarts(self, now: float, *, restarted: bool = False) -> None:
        """How often the interface restarted, for the user (``core.interface_restart``,
        ``RestartCount``): at this unit's start, which indicator is followed from now — ``None``
        for none —; then every change that shows a restart. Only the unit that runs control
        counts. Control reads nothing of it, and an error here changes nothing else: it is
        logged once per run of failures. The count, short of a restart, is then dropped: it
        begins anew at the next good moment — the next restart shown, or the next start."""
        if self._for_another or self.hand_back_only:
            return
        try:
            if not restarted or self._restart_count_failing:
                self._coordinator.follow_restart_count(self.options.restart_entity, now)
            if restarted:
                self._coordinator.count_interface_restart(now)
        except Exception:  # the count never disturbs what it watches
            count_failed(self._hass, "interface_restarts")
            with suppress(Exception):  # its error is told below
                self._coordinator.drop_restart_count()
            if not self._restart_count_failing:
                self._restart_count_failing = True
                _LOGGER.exception(
                    "The restarts of the boiler's interface could not be counted; control goes on "
                    "as before"
                )
            return
        if self._restart_count_failing:
            self._restart_count_failing = False
            _LOGGER.info("The restarts of the boiler's interface are counted again")

    def _in_start_grace(self, now: float) -> bool:
        """Within a minute of this unit's start, while it still owes what the last run left: a
        device may not have reported since its own restart (P-50)."""
        self._grace_from = clock_start(self._grace_from, now)  # a clock set back (C9)
        return self._carried_debt and now - self._grace_from < START_GRACE_S

    def _hand_back_done(self) -> None:
        """No hand-back is owed any more: it was confirmed, or control has the boiler again."""
        changed = self._hand_back_pending or self._hand_back_failed
        if self._hand_back_logged:
            _LOGGER.info("The hand-back went through")
            self._hand_back_logged = False
        self._hand_back_pending = False
        self._hand_back_failed = False
        self._targets = {}
        self._watch_targets()
        self._release_from = None
        self._release_baseline = None
        self._release_probe = None
        self._taken_targets = set()
        self._carried_debt = False
        self._carried_whole = False  # I23.5 (R3.5): nothing skipped is owed any more
        self._carry_clock = None
        if changed:
            self._coordinator.schedule_control_save()
        self._report_owed()

    def _report_owed(self, persistent: bool = False) -> None:
        """A repair issue shows a hand-back still owed — without the control entities at once,
        with them once it has failed, and for good when the entry unloads with it — and lets the
        user say they returned the boiler by hand (its target gone for good, say), which nothing
        else could settle. Within the start grace the issue the last stop left stays as it was,
        neither deleted nor raised again (P-50). One owed through the route the boiler was taken
        with is told of by the unit that makes it, the same way. Where the options that took the
        boiler could not be read, the issue is up at once, and stays after the hand-back too,
        until the user confirms the boiler runs on its own. Last, the same issue with a text of
        its own tells of the circuit the boiler mixes itself (W32, ``_tell_second_owed``)."""
        earlier = self._earlier
        if earlier is not None and earlier._hand_back_pending and not self._hand_back_pending:
            earlier._report_owed(persistent)
            return
        entry_id = self._coordinator.config_entry.entry_id
        shown = persistent or self._hand_back_failed or self._route_unknown
        if (
            self._hand_back_pending
            and not shown
            and self._in_start_grace(dt_util.utcnow().timestamp())
        ):
            return
        if self._route_unknown or (self._hand_back_pending and (shown or self.hand_back_only)):
            report_owed_hand_back(self._hass, entry_id, persistent=persistent)
        elif persistent and self._second.unsettled:
            debts = self._second.debts(controlling=False)  # this run holds nothing any more
            report_owed_hand_back(self._hass, entry_id, persistent=True, second=debts)
        elif self._second_owed:
            report_owed_hand_back(
                self._hass, entry_id, persistent=persistent, second=self._second_debts
            )
        elif self._second_owed is None and self._second_issue_shown():
            return  # the last stop's, about this very circuit: not judged yet
        else:
            ir.async_delete_issue(self._hass, DOMAIN, f"{OWED_ISSUE}_{entry_id}")

    def _second_issue_shown(self) -> bool:
        """Whether the issue of an owed hand-back now speaks of the circuit the boiler mixes."""
        entry_id = self._coordinator.config_entry.entry_id
        issue = ir.async_get(self._hass).async_get_issue(DOMAIN, f"{OWED_ISSUE}_{entry_id}")
        return issue is not None and issue.translation_key == OWED_SECOND_ISSUE

    def tell_owed_again(self) -> None:
        """A notice of an owed hand-back was confirmed, and Home Assistant removed it: what is still
        owed beside what it spoke of is told."""
        if not (self._stopped or self._stopping):
            self._report_owed()

    async def async_release_owed_hand_back(self, second: Collection[str] | None = None) -> None:
        """The user returned the boiler to its own control by hand: nothing is owed any more, and
        retrying stops. An attempt on its way ends first — it would set the debt again (P-51).
        Control, if on, takes the boiler afresh at its next step. A session that has taken the
        boiler again since keeps what it holds — a confirmation given late must not make a
        crash forget it — and makes its own hand-back at the end (R6, C7). What is owed through
        the route the boiler was taken with is settled with it, and so is the issue kept where
        the options that took the boiler could not be read. ``second``: the notice confirmed spoke
        of the circuit the boiler mixes itself, set through these setpoints' entities (W32): that
        alone is settled, whatever else is owed by now — as the boiler's own is without it."""
        async with self._lock:
            controlling = self._session.loop.control.controlling
            if second is not None:
                _LOGGER.warning(
                    "The hand-back of the circuit the boiler mixes is settled by hand, as the user "
                    "confirmed"
                )
                self._second.settle(second, controlling=controlling)
                self._second_stored = self._second.stored()
                self._second_debts = self._second.debts(controlling=controlling)
                if not self._second_debts:
                    self._second_owed, self._second_owed_since = False, None
                self._report_owed()
                await self._coordinator.async_save_control_now()
                return
            if self._earlier is not None:
                await self._earlier.async_release_owed_hand_back()
            settled, self._route_unknown = self._route_unknown, False
            if not (self._hand_back_pending or (self._holding and not controlling)):
                if settled:
                    _LOGGER.warning("The boiler runs on its own, as the user confirmed")
                    self._report_owed()
                    await self._coordinator.async_save_control_now()
                return
            _LOGGER.warning("The owed hand-back is settled by hand, as the user confirmed")
            if not controlling:
                self._holding = False
            self._hand_back_done()
            self._hand_back_shown = None
            await self._coordinator.async_save_control_now()

    async def _async_hand_back_now(self, now: float, *, after_error: bool = False) -> None:
        """Hand back at once if control holds the boiler (unload, stop, error). The guards keep
        their memory — above all the one rewrite, stored after it (P-06). Otherwise the
        hand-back owed is made: at a stop one attempt at once; ``after_error`` — the control
        step failed — by its own rules, at most once a minute and judged by its confirmation, as
        at every step (PB-05). One the boiler may still need with nothing marked owed — a step
        that failed after deciding the hand-back, before its mark — is made whole now (PB-04).
        Nothing else is written: the boiler's maximum modulation is not touched (W18)."""
        await self._async_hand_back_owed_now(now, after_error=after_error)

    async def _async_hand_back_owed_now(self, now: float, *, after_error: bool) -> None:
        loop = self._session.loop
        if loop.control.controlling:
            try:
                await self._async_hand_back_writes(now)
            except Exception:
                # Let go all the same: what is owed follows its own rules from now on, never
                # a whole new hand-back at every step (TB-02).
                self._let_go()
                raise
            self._let_go()
            return
        if self._hand_back_pending:
            if after_error:
                await self._async_follow_hand_back(now)
            else:
                await self._async_try_hand_back(now)
        elif self._holding:
            await self._async_try_hand_back(now, new=True)

    def _let_go(self) -> None:
        """The session no longer holds the boiler: its hand-back is made, or owed."""
        loop = self._session.loop
        control = replace(loop.control, controlling=False, command=None, decided_at=None)
        self._session.loop = after_hand_back_loop(loop, control)

    # --- the relay (X8) --------------------------------------------------------------------

    def _relay_name(self) -> str:
        """The relay as the user sees it: its name, else its entity ID."""
        relay = self.options.relay.entity or "-"
        state = self._hass.states.get(relay)
        return state.name if state is not None and state.name else relay

    def _step_aside(self) -> bool:
        """The hand-back is a step aside: the relay's — another controller, its "off" or "on"
        ignored from the start, or its "off" no longer taken in the session: its rest state
        written once, then left alone (answers H, L, O; decisions 4 and 6 of 0.2.3); on the
        other paths, "heating on" ignored from the start (SB-03): the heating switch's "on" is
        written once and left out of the debt — sent again every minute, it would be the very
        command the boiler does not take, a write to it each time (finding 1 of the part-1
        check D). A gateway's hand-back is whole all the same: its check is the release."""
        control = self._session.loop.control
        if not control.latched:
            return False
        if not self._relay_path:
            return HEATING_ON_IGNORED in control.latched_by
        causes = (ControlAlarm.OUTSIDE_CHANGE.value, *_NOT_TAKEN)
        return any(cause in control.latched_by for cause in causes)

    def _relay_seen(self, now: float) -> RelaySeen:
        """The relay as Home Assistant shows it now (R6, R7): its state — a switch on or off, a
        boiler thermostat heat, off or another mode — whether it can take a write (there and not
        unavailable), whether its state confirms anything (not ``assumed_state``), the trace of
        an outage around it, whether its last change was the plugin's own, whether this is its
        first state since the unit started, and whether it came back within reach since the step
        before — out of reach at that step, or in between (PB-44)."""
        entity = self.options.relay.entity
        state = self._hass.states.get(entity) if entity else None
        known = state is not None and state.state not in UNAVAILABLE_STATES
        on = self._relay_on(entity, state) if known else None
        first = known and not self._relay_reported
        self._relay_reported = self._relay_reported or known
        traced = entity is not None and (
            outage_seen(self._outages, self._trace_entities(entity), now)
            or trace_seen(self._restart_at, now)
        )
        back = self._returned(RELAY, entity)  # out of reach at the step before, up now
        between = self._relay_outages != self._relay_outages_seen
        self._relay_outages_seen = self._relay_outages
        returned = back or (known and between)
        return RelaySeen(
            on=on,
            known=known,
            available=state is not None and state.state != "unavailable",
            reports=state is None or state.attributes.get("assumed_state") is not True,
            trace=traced,
            ours=self._relay_ours,
            first=first,
            # Its last switch between on and off (Z4R2-01), not Home Assistant's last change,
            # which a return from unavailable also sets: a link drop does not move the on-period.
            changed_at=self._relay_flipped_at,
            returned=returned,
        )

    async def _async_follow_relay(self, now: float, out: LoopOutput) -> None:
        """After the relay step (R9, R11): the session holds the relay once the relay rule has a
        command — written, or found shown and taken as it is — so the boiler may hold a state of
        ours, stored at once with the last command. A hand-back owed then is folded into the
        session, whose own hand-back comes at its end: never off-then-on. Otherwise an owed
        hand-back goes out as the rest state."""
        loop = self._session.loop
        written = loop.relay.written
        commands = out.decision.command is not None and not out.hand_back and not out.blocked
        gave_way, self._restore_gave_way = self._restore_gave_way, False
        holds = commands and written is not None
        if not holds:
            # The session commanding a relay nothing has reached yet (out of reach) keeps the
            # owed hand-back for when it returns, which folds it; nor does a restore that gave
            # way for such a relay turn into a hand-back (R6, R11). Otherwise it goes out.
            if (
                not commands
                and not gave_way
                and self._hand_back_pending
                and not loop.control.controlling
                and not self._restore_pending
                and not out.hand_back
            ):
                await self._async_follow_hand_back(now)
            return
        assert written is not None
        save = False
        if not self._holding:
            self._holding = True
            save = True
        last = self._last_command
        if last is None or last.heating != written:
            command, save_now = remember_command(
                self._command_stored,
                written,
                None,
                now,
                self._rooms_heated(out, written),
                loop.control.pause.stopped_at,
            )
            self._last_command = command
            if save_now:
                self._command_stored = command
                save = True
        self._restore_pending = False
        if self._hand_back_pending:
            _LOGGER.info("The owed hand-back of the relay is folded into the session holding it")
            self._hand_back_done()
            self._hand_back_shown = None
            save = True
        if save:
            await self._coordinator.async_save_control_now()

    def _call_shown(
        self, now: float, zones: Sequence[ZoneState], decision: ControlDecision
    ) -> dict[str, Any]:
        """Whether the boiler is called and why not, and the rooms that call: their count —
        ``None`` with no zone known — which they are, and the circuits they are on (I12.12: the
        Boiler page draws those taking water, and reads no room)."""
        demand = decision.demand
        max_age = self.options.loop.control.zone_max_age_s
        calling = [z for z in zones if z.is_known(now, max_age) and zone_calls(z)]
        call = boiler_call(decision.mode, decision.reasons, 0 if demand is None else len(calling))
        known = demand is not None and demand.fresh_zones > 0
        wanting = {z.zone_id for z in calling}
        installation = self._coordinator.config.installation.with_rooms([z.zone_id for z in zones])
        circuits = tuple(
            circuit.circuit_id
            for circuit in installation.circuits
            if any(z.zone_id in wanting for z in installation.zones_in(circuit.circuit_id))
        )
        return {
            "boiler_called": call.called,
            "call_reason": None if call.reason is None else call.reason.value,
            "demand_count": demand.zones_calling if demand is not None and known else None,
            "calling_zones": tuple(z.zone_id for z in calling),
            "calling_circuits": circuits,
            "calling_emitters": _calling_emitters(installation, circuits, wanting),
        }

    def _fire_boiler_call(self, before: ControlStatus | None, now: ControlStatus) -> None:
        """The plugin's own event (2026-10-14): when the boiler's call changes, and when VT's
        central boiler begins to wait its activation delay — with whether it is called, why not,
        and when the delay ends."""
        called = None if before is None else before.boiler_called
        waiting = CallReason.ACTIVATION_DELAY.value
        starts = now.call_reason == waiting and (before is None or before.call_reason != waiting)
        if called == now.boiler_called and not starts:
            return
        due = now.activation_at
        self._hass.bus.async_fire(
            BOILER_CALL_EVENT,
            {
                "entry_id": self._coordinator.config_entry.entry_id,
                "boiler_called": now.boiler_called,
                "call_reason": now.call_reason,
                "activation_at": None
                if due is None
                else dt_util.utc_from_timestamp(due).isoformat(),
            },
        )

    def _relay_status(
        self, now: float, snapshot: BoilerSnapshot
    ) -> tuple[str | None, str | None, str | None, str | None]:
        """What the relay path shows (R15): the relay's state, where the command stands with it,
        whether the boiler shows it heats — following the information alarm "no sign the boiler
        heats" (R12) — and what control cannot confirm. Nothing elsewhere."""
        if not self._relay_path:
            return None, None, None, None
        options = self.options
        seen = self._relay_seen_quietly()
        if not seen.known:
            state = "unreachable"
        else:
            state = "other" if seen.on is None else ("on" if seen.on else "off")
        relay = self._session.loop.relay
        config = options.relay.config
        reports = config.reports_state and seen.reports
        check = relay_check(relay, config, reports=seen.reports)
        on = (seen.on is True) if reports else (relay.written is True)
        controlling = self._session.loop.control.controlling
        proof = self._proof_seen(snapshot)
        self._proof, heats, alarm = follow_proof(self._proof, on and controlling, proof, now)
        if self.enabled and alarm:
            self._session.alarms.add(ControlAlarm.BOILER_NOT_RESPONDING)
        else:
            self._session.alarms.discard(ControlAlarm.BOILER_NOT_RESPONDING)
        if not reports:
            confirmation: str | None = "controlled_without_confirmation"
        elif not self._proof_mapped():
            confirmation = "without_heat_confirmation"
        else:
            confirmation = None
        return (
            state,
            None if check is None else check.value,
            None if heats is None else heats.value,
            confirmation,
        )

    @staticmethod
    def _relay_on(entity: str | None, state: State | None) -> bool | None:
        """The relay on (a switch on, a boiler thermostat heating) or off; ``None``: neither — not
        there, unavailable, unknown, or a boiler thermostat in another mode."""
        if state is None or state.state in UNAVAILABLE_STATES:
            return None
        if entity is not None and entity.startswith("climate."):
            return {"heat": True, "off": False}.get(state.state)
        return parse_binary(state.state)

    def _relay_seen_quietly(self) -> RelaySeen:
        """The relay's state and whether it reports, without touching what the step notes."""
        entity = self.options.relay.entity
        state = self._hass.states.get(entity) if entity else None
        known = state is not None and state.state not in UNAVAILABLE_STATES
        on = self._relay_on(entity, state) if known else None
        return RelaySeen(
            on=on,
            known=known,
            available=state is not None and state.state != "unavailable",
            reports=state is None or state.attributes.get("assumed_state") is not True,
        )

    def _proof_seen(self, snapshot: BoilerSnapshot) -> ProofSeen:
        """The proof inputs now (R12), each by its own age limit: the flame, the flow, the gas
        meter, and the boiler's electric power with the threshold the user gave it."""
        freshness = self._coordinator.freshness_limits()
        power = snapshot.number(Signal.BOILER_POWER, freshness.get(Signal.BOILER_POWER))
        return ProofSeen(
            flame=snapshot.flag(Signal.FLAME, freshness.get(Signal.FLAME)),
            flow=snapshot.number(Signal.FLOW, freshness.get(Signal.FLOW)),
            gas=snapshot.number(Signal.GAS_METER, freshness.get(Signal.GAS_METER)),
            power_w=power,
            heats_above_w=self.options.relay.heats_above_w,
        )

    def _proof_mapped(self) -> bool:
        """A proof input is mapped: the flame, the flow, the gas meter, or the boiler's power
        with its threshold."""
        signals = self._coordinator.config.signals
        if any(s in signals for s in (Signal.FLAME, Signal.FLOW, Signal.GAS_METER)):
            return True
        return Signal.BOILER_POWER in signals and self.options.relay.heats_above_w is not None

    def _follow_relay_issues(self, now: float, zones: Sequence[ZoneState], out: LoopOutput) -> None:
        """The relay's repair issues (R6, R7, R10): out of reach for five minutes while control is
        switched on; the command never taken this session (an error: nothing else controls the
        boiler; where it is "off" the boiler may keep heating); the command no longer taken in it
        (an error, decision 6 of 0.2.3); its own timer seen while the timer is declared "I don't
        know" (a warning asking to declare it, Z4R-02); and a relay
        resting "off" while control does not hold it, it reads off, its hand-back was not taken
        by another controller, and a room asks for heat or is near freezing."""
        if not self._relay_path:
            return
        entry_id = self._coordinator.config_entry.entry_id
        relay = self.options.relay
        # R6: one text per declared state after a power cut, the sentence built in.
        unreachable = self.enabled and out.relay_unreachable
        key = f"{RELAY_UNREACHABLE_ISSUE}_{relay.power_on.value}" if unreachable else None
        self._relay_unreachable_issue = self._show_relay_issue(
            f"{RELAY_UNREACHABLE_ISSUE}_{entry_id}",
            self._relay_unreachable_issue,
            key,
            ir.IssueSeverity.WARNING,
            {"relay": self._relay_name()},
        )
        state = self._session.loop.relay
        ignored = None
        if state.ignored:
            ignored = f"{RELAY_IGNORED_ISSUE}_off" if state.off_ignored else RELAY_IGNORED_ISSUE
        self._relay_ignored_issue = self._show_relay_issue(
            f"{RELAY_IGNORED_ISSUE}_{entry_id}",
            self._relay_ignored_issue,
            ignored,
            ir.IssueSeverity.ERROR,
            {"relay": self._relay_name()},
        )
        # Decision 6 of 0.2.3 (SB-06): a relay that took commands and then did not show one over
        # three checks — "on": the house is not heated, "on" still sent at every check, the
        # issue gone once the relay shows the command; "off": the boiler may keep heating,
        # control blocked and the relay handed back until the user restores control in the
        # latch's repair issue, or switches it off and on.
        not_taking = None
        if state.off_not_taken:
            not_taking = f"{RELAY_NOT_TAKING_ISSUE}_off"
        elif state.not_taken:
            not_taking = RELAY_NOT_TAKING_ISSUE
        was = self._relay_not_taking_issue
        self._relay_not_taking_issue = self._show_relay_issue(
            f"{RELAY_NOT_TAKING_ISSUE}_{entry_id}",
            was,
            not_taking,
            ir.IssueSeverity.ERROR,
            {"relay": self._relay_name()},
        )
        if not_taking is not None and was is None:
            _LOGGER.warning(
                "The relay has not shown the plugin's command for about %d minutes: it seems "
                "to have stopped taking commands (%s)",
                round(RELAY_NOT_TAKEN_CHECKS * relay.config.check_s / MINUTE_S),
                '"off" not taken: control stops' if state.off_not_taken else '"on" sent again',
            )
        # Z4R-02: the relay's own timer seen, its timer declared "I don't know": answered and no
        # longer counted — the user is asked to declare it.
        timer = state.timer_seen_s if relay.timer is RelayTimer.UNKNOWN else None
        self._relay_timer_issue = self._show_relay_issue(
            f"{RELAY_TIMER_ISSUE}_{entry_id}",
            self._relay_timer_issue,
            None if timer is None else RELAY_TIMER_ISSUE,
            ir.IssueSeverity.WARNING,
            {
                "relay": self._relay_name(),
                "minutes": "" if timer is None else f"{timer / MINUTE_S:.0f}",
            },
        )
        if self._holding:
            self._relay_held = True
        asking = self._rest_off_zones(now, zones, out) if self._relay_held else []
        rests_off = None if not asking else RELAY_RESTS_OFF_ISSUE
        self._rests_off_issue = self._show_relay_issue(
            f"{RELAY_RESTS_OFF_ISSUE}_{entry_id}",
            self._rests_off_issue,
            rests_off,
            ir.IssueSeverity.WARNING,
            {"zones": ", ".join(self._coordinator.link.zone_names(asking))},
        )

    def _rest_off_zones(self, now: float, zones: Sequence[ZoneState], out: LoopOutput) -> list[str]:
        """R10: the rooms that ask for heat — VT's frost preset making a cold room call included
        (frost protection is VT's, I12.10) — while a relay resting "off" is not held by control and
        reads off (or reports no state), within reach, its hand-back not taken by another
        controller. None otherwise."""
        options = self.options
        relay = options.relay.entity
        if (
            not relay
            or options.relay.rests_on
            or self._session.loop.control.controlling
            or relay in self._taken_targets
            or out.relay_unreachable
        ):
            return []
        seen = self._relay_seen_quietly()
        reports = options.relay.config.reports_state and seen.reports
        if not seen.known or (reports and seen.on is not False):
            return []
        max_age = options.loop.control.zone_max_age_s
        return [
            zone.zone_id for zone in zones if zone.is_known(now, max_age) and zone_wants_heat(zone)
        ]

    def _show_relay_issue(
        self,
        issue_id: str,
        shown: tuple[str, str] | None,
        key: str | None,
        severity: ir.IssueSeverity,
        placeholders: dict[str, str],
    ) -> tuple[str, str] | None:
        """A relay issue raised under ``key`` (``None``: deleted), raised again only when its
        text or what it names changes; returns what is shown."""
        if key is None:
            if shown is not None:
                ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            return None
        now_shown = (key, repr(sorted(placeholders.items())))
        if shown == now_shown:
            return shown
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=severity,
            translation_key=key,
            translation_placeholders=placeholders,
        )
        return now_shown

    def _delete_relay_issues(self) -> None:
        entry_id = self._coordinator.config_entry.entry_id
        for issue in (
            RELAY_UNREACHABLE_ISSUE,
            RELAY_IGNORED_ISSUE,
            RELAY_NOT_TAKING_ISSUE,
            RELAY_RESTS_OFF_ISSUE,
            RELAY_TIMER_ISSUE,
        ):
            ir.async_delete_issue(self._hass, DOMAIN, f"{issue}_{entry_id}")
        self._relay_unreachable_issue = None
        self._relay_ignored_issue = None
        self._relay_not_taking_issue = None
        self._rests_off_issue = None
        self._relay_timer_issue = None
