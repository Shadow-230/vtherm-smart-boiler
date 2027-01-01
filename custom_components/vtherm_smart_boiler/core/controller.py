"""The controller: a state machine that turns what the plugin knows into a boiler command.

Order of precedence, checked on every tick:

1. Control switched off → no command; hand back once if we were controlling. It does not clear
   a latch.
2. A latch, or an alarm set to hand back → hand back, latched — with the alarms that caused it —
   until a new session: the user restoring control in the latch's repair issue, or switching it
   off and on again (the control unit starts it). An alarm latches whatever blockers show at the
   same step (P-48); the status still lists them.
3. A precondition missing (a blocker) → no command; hand back once if we were controlling. Home
   Assistant starting (``HA_STARTING``) does not stop a command kept or restored in the
   recognition period (point 5), but nothing new is decided before it runs.
4. The boiler link lost, or the boiler's signals not fresh at this step → no command (nothing
   is written without fresh data). The link is judged over a window, at every step and before
   anything above (X2): lost once stale steps cover five minutes within ten — a link fresh one
   step in five is still lost — and back once fresh for a minute without a break. Lost while
   controlling, control hands back once; it resumes by itself once the link is back. A stale
   step short of a loss only writes nothing; the next fresh step writes at once. Before control
   takes the boiler, the read-back that would show its hand-back must hold a value (P-21):
   until then nothing is written either.
5. The boiler reports its own fault that stops it — its low-water-pressure fault, or another
   fault the user mapped as stopping it — held five minutes on the control clock (Y1, boiler
   protection; ``ControlInputs.boiler_fault``): the usual "off" — heating off, the water as
   decided; the relay off — with no hand-back and no latch, as the boiler cannot heat. It ends
   in the step the fault reads off, unknown or unavailable. In the recognition period it takes
   nothing new: a command held goes on as "off", none is written. So it is there where the guard
   of open valves (point 7) has become a hold.
6. Otherwise heating on or off, decided at every step from VT's decision — VT's central boiler,
   with its own thresholds and activation delay, switches a helper the plugin follows (I12,
   ``ControlInputs.vt_heat``); VT's "off" is followed once it has held the hold in force
   (``ControlInputs.vt_off_hold_s``, ``VT_OFF_HOLD_S`` by default; I12.23: VT drops for a moment
   at its cycles' boundaries; I26.2: its length from the installation's data,
   ``core.off_hold``; heating goes on meanwhile with the reason ``vt_off_held``, W46), or, where
   VT waits its activation delay meanwhile, once that wait is over (I23, below) — only while heat
   flows (I26.1, below); at once where VT holds every room off by its central mode, "Stopped"
   (``stopped_by_central_mode``) —, and nothing else counted or timed here holds heating against
   it; and
   the water temperature, decided every decision interval (and at once after any of the above
   ends): the curve on the effective outdoor temperature, limits and ramp. Without an outdoor
   temperature the last one holds an hour (``core.curve.DEFAULT_HOLD_S``); then the last day's
   mean of the recorded readings stands in, held until a reading returns; with too little
   recorded, the fallback setpoint — the curve at −15 °C — applies (the owner's answer of
   I14.11), with zones known; FALLBACK is shown only while heating is wanted. Frost protection
   is VT's (I12, decision 4): its frost preset and central mode make the rooms call, and its central
   boiler turns the helper on — but the guard of open valves (point 7) and the outdoor cut-off
   (point 8) hold them off too. Decision 3
   (``core.zone_watch``) decides what missing zone data means:
   - in the recognition period (after a start, or when every zone went away at once: VT
     reloading) nothing new is decided: the command held before — this session's, or the last
     one V3 stored, given again at once after a restart where the control unit found every
     condition for it — is kept with its keep-alives; without one nothing is written;
   - a zone that went away keeps its last answer for ten minutes (its grace);
   - with every zone unknown after that, or VT's decision unknown (its helper neither on nor
     off), nothing can ask for heat: a working thermostat — a gateway with an OpenTherm thermostat,
     or the boiler's own room controller where the user ticked it — is handed the boiler at
     once, without a latch; otherwise heating is off, with the water at the lowest temperature
     where no outdoor temperature is known — never the design flow. Either way control resumes
     by itself the step a zone answers again.
7. The guard of open valves (W61, ``core.valve_guard``, ``ControlConfig.valve_guard`` — off unless
   given): the boiler starts only with the rooms' valves open enough together, and stops when they
   are nearly shut. Followed at every step, control on or off. Before it comes only a circuit run
   by other automation that asks by its entity and has its own way for the water (R8, a tank): it
   heats through the guard and the cut-off. While the guard holds (``GuardState.holding``) nothing
   else asks: heating is off for VT's call and for every other circuit, the circuit the boiler
   mixes itself included, and only such a circuit still sets the water. VT's "on" counts as never
   applied, so no hold of VT's "off" follows. Too closed or locked ends the claims on the water
   and VT's holds at once, as at "Stopped"; a relay still opening leaves the claims, but beside such
   a circuit: that is an ordinary start, as VT's activation delay is. While the guard holds the
   comfort correction only steps back towards 0. In the recognition period a "heat" kept goes on
   until the guard is too closed or locked; then it is "off" to the period's end, but for a circuit
   that passes, or may once its entities are read. A hold by the rooms marked as too small to heat
   alone (W66, ``core.small_rooms``) is as "too closed" in all of this, with a reason of its own.
   A room near freezing that asks (W67, ``core.near_freezing``) lifts the limit and the marks: the
   guard then holds nothing, or waits only for a relay still opening, and everything else here
   stands — VT must call, and the cut-off, the least pause and the boiler's fault keep their say.
8. The outdoor cut-off (W33, the owner's decisions of 2026-12-16 and 2026-12-18;
   ``core.outdoor_cutoff``, ``ControlConfig.outdoor_cutoff`` — off in ``core`` unless given):
   after the boiler's fault, the recognition period and decision 3, before VT's call. Its state is
   followed at every step, control on or off, on the outdoor value the curve uses; while it holds,
   VT's call is held off, VT's frost calls included — heating off as at VT's "off", the water
   decided as there, nothing handed back. VT's off-hold and the hold through its activation delay
   end at once, as at "Stopped"; when it ends, VT's "on" applies at the same step. A circuit run by
   other automation asking still heats on top of it, as on top of VT (it may feed a tank). The
   circuits' holds on the boiler's water end as at "Stopped", and the comfort correction is frozen
   while it holds.
9. The least pause after heating (W4, ``core.least_times``, ``ControlConfig.least_pause`` — off
   unless given), before points 7 and 8 and after the boiler's fault: once the plugin turned
   heating off, nothing starts before the pause is over, no frost call and no circuit that passes
   the guard either. It counts from the step that turned all heating off, the second circuit's too,
   for whatever reason but a hand-back (``_heat_asked``), is followed at every step, control on or
   off, and never stops a burn: a "heat" kept in the recognition period goes on. It is part of an
   ordinary start, as VT's activation delay is: the claims on the water stay, so no mixing valve
   closes and opens for it, and VT's "on" in it counts as never applied. Told (R13): ``held`` ends
   one of VT's activation delays before the pause, so that VT waits its delay within it;
   ``may_start`` stays false to its end, and heat still waits.
10. Held valves alone (W9, R40): while the plugin holds the last valves open for the boiler's pump
   (``ZoneState.valve_held``) and every other room is known and none calls, VT's call is for those
   valves only and counts as its "off" (``_without_held``): VT's off-hold runs from there, and the
   hold through its activation delay does not. It hangs on the rooms, not on VT's helper, which goes
   off by the answer VT is given. Below points 7 to 9, and none in the recognition period; a circuit
   run by other automation that asks heats all the same. Nobody waits for heat then.

Points 7 to 10 are the plugin's own holds (W61, "Who wins"; ``_want_heat`` is the one place of that
order, for both paths). Of two that hold, the upper one's reason is shown, and only where VT would
call (R18: ``_calls``) or, in the pause and at the guard, a circuit it holds asks; else VT's own
reason, as without them, ``activation_delay`` included — but in the pause, where VT waiting its
delay is a call kept back too. The guard's lock is always named. Beside that each decision
says what holds the rooms' heat back, whoever calls (``ControlDecision.held``), whether VT's call
would heat now (``may_start``) and whether anyone wants heat such a hold would keep back
(``heat_wanted``). Where a burn for the rooms ends at the step, the guard goes out as judged without
it, as a new one takes the higher sum: the command and its reasons are those decided before.

VT's activation delay is VT's own (I12): while VT's central boiler waits it out — its event said
so and the helper is still off (``ControlInputs.vt_delay``) — "off" carries the reason
``activation_delay``. I23 (the owner's decision of 2026-12-08): where the last step heated — the
heating decision's "on", VT's "off" held, or the command the recognition period keeps after a
start —, VT's wait does not stop the burner: heating goes on through it, with the reason
``activation_delay_held``, until VT turns its helper on — at most VT's delay as configured
(``ControlInputs.vt_delay_s``, no more than VT's own 600 s) and ``VT_DELAY_MARGIN_S`` from VT's
announcement of the wait (``ControlInputs.vt_delay_at``; else the first step that saw it). The
hold of VT's "off" ends only into this one, never into an "off" while VT already waits, so a gap
at a cycle's boundary — VT's "off" with no room calling, then its wait once the rooms call again —
has no step where the burner could stop. VT's delay is for slow valves to open before the boiler
starts; while the boiler already heats, waiting gains nothing. Nothing is held against "Stopped",
the boiler's own fault, control switched off, a hand-back, VT's decision unknown, or VT's delay
while the plugin was not heating (the valves open first, as before); VT's delay unknown, 0 or no
finite number holds nothing either. Once the wait's hold is over, VT's "off" applies with its usual
hold, counted from when the "off" began, with the reason ``vt_off_held`` (W46). At the end of the
recognition period after a start, the "heat" it kept counts as VT's "on" applied (the owner's
decision of 2026-12-08): VT's "off" then is held the hold in force from the period's end, and ends
into the hold through VT's delay if VT announces its wait meanwhile — so VT's own start adds no
burner start, whenever it waits. Not at the end of a period VT's reload began
(``ZoneWatch.at_start``), nor where nothing, "off" or "off" for the boiler's fault was kept.

I26.1 (the owner's decision of 2026-12-09): where the flame is known, the holds never light the
burner — they only let a burn that is running go on. Both, VT's "off" and VT's delay held
through, apply only while heat flows (S-24, as below: the flame burning without hot water). The
flame off, or hot water on, at
VT's "off" or at the step VT's wait is seen: nothing is held, VT's decision applies at once; the
flame going out, or hot water starting, during a hold ends it at that step, and it does not start
again — the last step no longer heated. The flame not known — no signal picked, unavailable, stale
past its age limit — leaves the holds to time, as before I26; the recognition period's kept command
after a start is held alike.

W32 (the owner's decisions of 2026-12-24; ``core.water``): where anyone has water other than the
main curve's, the boiler's water follows the groups that heat (``water_groups``): the rooms of the
main curve, with its correction; each circuit behind a mixing valve the plugin runs (I28:
``config.mixing``, ``core.mixing``); and those the user gave water of their own
(``config.own_water``): a circuit fed straight from the boiler, the floor rooms on one they share, a
circuit behind a fixed valve or of other automation. Their water is a fixed temperature, or a curve
of their own on the house's one effective outdoor temperature (I28.2), plus the excess where there
is a mixer. Without any of them the main curve applies alone.

- A group heats while one of its rooms calls (``core.water.water_callers``) and for a hold after its
  last call, so the water does not swing with every TPI cycle. The highest need wins: it rises at
  once, and falls once the hold is over. A room not known now holds nothing. While nobody calls the
  water waits at the main curve, or — nobody taking it — at the highest of their own waters.
- W55 (the owner's decision of 2026-12-26, ``plan-w55-water-rise.md``): when a group begins to call
  for the water, the setpoint goes at once to ``JOIN_BELOW_K`` below its need, never past the target
  — so within every cap — and never down; the ramp does the rest, and every other change. It does so
  once per claim: a group is remembered (``ControlState.water_joined``) until it neither calls nor
  is held, also behind a valve closed for safety. The first number a circuit's need entity gives
  after the circuit began to ask is stepped to likewise (``ControlState.water_unread``). A circuit
  of other automation without a group follows the ramp.
- W58: in a house with another circuit behind a mixing valve the plugin runs, whether that circuit
  calls, is held or neither, a joining group does so only where every such valve can follow at that
  step (``ControlInputs.mixing_ready``) and the boiler's measured water is still more than
  ``core.mixing.X_FLOW_MARGIN_K`` below the setpoint it would go to. Else it follows the ramp; it is
  remembered all the same. Only such a step is told to the valves (``ControlDecision.step``).
- W55, "The fall's own rate" (``ControlConfig.fall_k_per_min``; ``None``: the ramp's): once a group
  whose need was above the target neither calls nor is held, the setpoint falls at this rate to the
  target of the moment, whatever moves it (``_falls``). Every other fall is the ramp's.
- A circuit run by other automation that asks (``core.circuit_requests``): once the user said what
  its water is, a group like the others, its entity's need exact; before, it keeps the water at its
  need at least, and where it alone asks, the main curve applies too. Whether the boiler heats for
  it is decided as ever (``_want_heat``).
- The highest water of whoever gets the boiler's water unmixed caps it at every moment (R4.1).
- "Stopped", the boiler's fault, the outdoor cut-off, control switched off and a hand-back end every
  hold; at "Stopped" and the cut-off a circuit of other automation that asks keeps its water, as the
  boiler goes on heating for it. A mixed circuit its valve closed for safety
  (``ControlInputs.mixing_closed``) sets no water; one whose valve does not close caps it at its
  maximum (``ControlInputs.mixing_capped``).
- The first setpoint after a pause — no group called or was held, and no circuit of other automation
  without a group asked — starts at the target, without the ramp (R5.3). Only the boiler's water is
  held so: each valve follows its own target.
- Whose water it is, is told with each decision (``ControlDecision.water_source``, R8).

Zone signals only correct the curve (weather is counted once). A room's temperature judges it only
while trusted (I12, decision 8; ``core.zones.room_trusted``): not in VT's safety mode, its
thermometer available, and measured since the plugin started. The comfort correction follows the
rules of bounded learning (principle 13), each mapped:

1. Band: −3 to +3 K — the rise up to the user's limit, the trim below the curve (I13.3) to 3 K and
   never more than that limit.
2. Rate: the rise 1 K per ``RISE_CYCLES`` cycles of the slowest room judged, of heat flow, never
   faster than 1 K per 30 min, and at most 3 K within 24 h; the trim at most half the rise's rate
   — 1 K per 2 h of heat flow at the fastest — and at most 3 K within 24 h (I13.3,
   ``core.comfort_rules``; provisional, K4).
3. Other criteria: the rise only for a room that has been fully open and short of its setpoint
   for two of its cycles and an hour without a break (comfort, I13.3), and none while a room warms
   back after its setpoint was raised (the window rule's test); none while another zone taking
   heat — an opening above 5 % or its device on — is more than 1 K too warm (S-08); the trim only
   while every room judged — each trusted, each with its opening known — is under 70 % open and
   none is short, and back towards 0 at the fall's rate as soon as one is short or 70 % open;
   cycling not rising: the correction moves away from 0 only while the boiler's heating starts
   since it left 0 are no more than in the same hours before, stepping back towards 0 while they
   are more, no move with the starts unknown (``core.comfort_rules``, decision 11 of 0.2.3);
   every limit kept: no rise while an upper cap (the hard maximum, the circuit's, the boiler's)
   or a clip holds the setpoint, the "at limit" timer paused meanwhile (S-25, T-48), no deeper
   trim while a cap holds it or a lower limit (the lowest water temperature, a circuit's need)
   already does — those limits apply to every setpoint; stepping back: the fall, and the trim's
   return.
4. Good enough: the rise stops once no zone is 0.3 K short; the trim stops at a room 70 % open.
5. Freezes: hot water — no move either way; data gaps — held while the link is stale or no zone
   is known, and no deeper trim while a room's temperature or opening is not known; hand-back —
   reset; extreme weather — the outdoor reading below the design outdoor temperature or changing
   faster than 2 K per hour, or unknown: no rise and no deeper trim (``core.comfort_rules``,
   decision 11 of 0.2.3).
6. At the edge: "at limit" after 3 h at its limit (the rise only).
7. Visible and resettable: published with each decision, with its sign (the control state,
   diagnostics); reset at hand-back, at a session's end and by the user (``reset_correction``,
   the "Reset comfort correction" button, answer J).

On/off control through a relay (class 3, X8; ``ControlConfig.on_off``) decides heating on or off
by the same rules — VT's decision, the recognition and grace periods and decision 3 — without a
water temperature: the boiler sets its own, so the curve, limits, ramp and comfort correction do
not apply, no outdoor temperature is needed, and FALLBACK never shows. Its link is the relay
itself: the control unit keeps ``boiler_link`` true and ``stale_hand_back_s`` unset there, and the
relay rule (``core.relay``) judges its reach.

"Heat flows" (S-24) is the flame burning without hot water; with the flame unknown, heating
commanded without hot water. The rise and the fall count the steps' time, each step a minute at
most and never a negative one (P-46): a clock set back moves nothing. The fall is 1 K per 15 min,
once the zones with an opening are clearly satisfied or a zone taking heat is too warm; a zone
without an opening never blocks the fall, but it holds the trim. The trim's return towards 0 goes
at the fall's rate. A clip is never learned as a limit.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum

from .circuit_requests import (
    CircuitsAsking,
    CircuitsPassing,
    OtherAutomation,
    circuits_asking,
    circuits_awaited,
    circuits_passing,
)
from .comfort_rules import (
    TRIM_DAY_K,
    TRIM_MAX_K,
    Readings,
    RoomPace,
    StartsBaseline,
    counted_for,
    extreme_weather,
    follow_baseline,
    follow_outdoor,
    follow_room,
    held_short,
    may_rise,
    rise_seconds,
    starts_rose,
    trim_seconds,
)
from .curve import (
    DEFAULT_HOLD_S,
    DEFAULT_TIME_CONSTANT_S,
    HeatingCurve,
    OutdoorSource,
    OutdoorState,
    update_outdoor,
)
from .demand import Demand, boiler_demand, zone_wants_heat
from .installation import MixingTarget
from .least_times import PauseConfig, PauseState, PauseStatus, follow_pause
from .limits import FlowLimits, LimitCode, install_cap, limit_flow
from .mixing import X_FLOW_MARGIN_K, MixingCircuit, WaterStep, usable
from .near_freezing import FrostWatch, follow_near_freezing, lifting_rooms
from .off_hold import DEFAULT_HOLD_S as OFF_HOLD_DEFAULT_S
from .off_hold import VT_DELAY_MAX_S, hold_in_force
from .outdoor_cutoff import CutoffConfig, CutoffState, follow_cutoff
from .readings import READING_TOLERANCE_K, ZONE_OPEN, ZoneState
from .small_rooms import follow_small_rooms
from .valve_guard import (
    READ_ALL_S,
    GuardConfig,
    GuardRoom,
    GuardState,
    GuardStatus,
    RoomWay,
    follow_guard,
    opening_time_s,
    room_asks,
)
from .water import (
    GroupNeed,
    Mixer,
    WaterChoice,
    WaterDecision,
    WaterGroup,
    WaterState,
    choose,
    direct_cap,
    follow,
    group_rooms,
    held_groups,
    started,
    water_callers,
)
from .water_source import (
    DEVICE_WATER,
    MAIN_GROUP,
    ONE_WATER,
    HouseWaters,
    WaterBasis,
    WaterSource,
)
from .zone_watch import (
    ZoneWatch,
    follow_zones,
    graced,
    in_recognition,
    start_period_ends,
    unjudged_since,
)

HOUR = 3600.0
DAY = 24 * HOUR
CORRECTION_MAX_K = 3.0  # the correction's limit by default; the user's, 0.5 to 10 K (G11)
# The fastest rise: seconds of heat flow per kelvin (I13.3: slower with slow rooms,
# ``comfort_rules.rise_seconds``); the fall, and the trim's return, twice as fast as this.
CORRECTION_RISE_S = 30 * 60.0
CORRECTION_LIMIT_S = 3 * HOUR  # at the band's edge this long: tell the user
CORRECTION_DAY_K = 3.0  # at most this much rise within 24 h (principle 13 (2); provisional, K4)
# The most time a single step counts — heat flow, the correction's fall — so a clock jumping
# forward counts a minute at most.
MAX_STEP_S = 60.0
OVERHEAT_K = 1.0  # a zone this far over its setpoint stops the rise
# A lasting outage — the plugin's own monitor failing (V6), the boiler link gone stale (X2) — is
# judged over a window: each check counts until the next one, at most ``MAX_STEP_S``; failed
# checks covering ``OUTAGE_LOST_S`` within the last ``OUTAGE_WINDOW_S`` are a loss, which ends
# once the checks have been good for ``OUTAGE_BACK_S`` without a break.
OUTAGE_LOST_S = 300.0  # decided: five minutes (the user's answer I; decision 7)
OUTAGE_WINDOW_S = 600.0  # provisional, K4
OUTAGE_BACK_S = 60.0  # provisional, K4
# I13.2: a loss beginning within ``OUTAGE_REPEAT_S`` of the one before ends only after
# ``OUTAGE_BACK_REPEAT_S`` good — a link that keeps dropping does not hand the boiler back and take
# it again every few minutes (Adnan 2013: a longer confirmation after a repeat; provisional, K4).
OUTAGE_REPEAT_S = 3600.0
OUTAGE_BACK_REPEAT_S = 600.0
# I12.23, I17.1 (the owner's decision of 2026-12-03: "agreed to 2 min"; provisional, K4): VT's
# central boiler drops at a TPI cycle's boundary, as one room's valve closes just before another's
# opens. Its "off" is followed once it has held the hold in force (``ControlInputs.vt_off_hold_s``)
# — this long by default; its "on" at once. I26 (the owner's decisions of 2026-12-09): held only
# while heat flows, and its length worked out from the installation's data (``core.off_hold``:
# none, or 30 to 180 s; this until there are enough samples).
# - J4 on qas 01ef0a6 (F24): drops under 5 s caused 5 of 16 burner stops in 12 h at VT's 5-min
#   cycle, and drops of 9–27 s 23 of 52 in a day at its 15-min cycle — the 30 s of I12.23.
# - J4 on qas 9924a54 (VT's 15-min cycle): VT's helper went off 96 times a day; 75 offs lasted 30 s
#   or more and 67 of them stopped the burner after the 30-s hold. 2 minutes would have bridged
#   59 of those 67 stops (how many would then have burned on was not measured).
# - The cost: up to 2 minutes of heating after the rooms stop calling, while the rooms' thermal
#   valve actuators take 2–4 minutes to close anyway (the owner's reasoning); still below a
#   boiler's anti-cycle wait (3 min with most makers, ``core.alarms``).
# - Where VT's activation delay is as long as the hold, VT never comes back within it; and a hold
#   could light the burner, VT calling only seconds before the burner lit (I26).
# A boiler fault, a lost link, control switched off and VT's decision unknown are never held.
VT_OFF_HOLD_S = OFF_HOLD_DEFAULT_S
# I23 (the owner's decision of 2026-12-08): heating the last step applied goes on while VT waits
# its activation delay, at most the delay as configured and this margin from VT's announcement of
# the wait (provisional, K4). VT's timer and then its command to the helper run in Home
# Assistant's event loop, which lags under load — most at a start, when VT's own start waits its
# delay — and the plugin sees the helper's change at its next step. 30 s covers such a lag; it is
# a quarter of a usual 120-s delay, and the most heating the hold adds where VT does not heat at
# the delay's end — its rooms no longer calling: VT up to 12.0.0 decided so at the delay's end,
# 12.1.0 cancels the delay as the call ends, and neither tells the plugin; demand back, 12.1.0
# begins a fresh delay, announced anew, which the hold counts from —; half the minute the control
# unit keeps showing a wait past its announced end (``control.VT_DELAY_SLACK_S``).
VT_DELAY_MARGIN_S = 30.0
# W32: a circuit's group in ``core.water`` is named by its id — but the settings name the first
# circuit "main" too, the main curve's group. Behind a mixing valve, or run by other automation,
# such a circuit is a group of its own, named so: never the main curve's.
CIRCUIT_NAMED_MAIN = f"circuit:{MAIN_GROUP}"
# The blocker "Home Assistant is starting": it does not stop a command kept or restored in the
# recognition period, which it keeps from ending (decision 3).
HA_STARTING = "ha_starting"
# The blocker "VT's central boiler settings not known yet" (I12): no thermostat handed over yet,
# as at every start until VT starts its thermostats. Like Home Assistant starting, it does not stop
# a command kept or restored in the recognition period, but it does not keep that period going.
VT_SETTINGS_UNKNOWN = "vt_central_boiler_unknown"
KEPT_IN_RECOGNITION = frozenset({HA_STARTING, VT_SETTINGS_UNKNOWN})


class ControlMode(StrEnum):
    DISABLED = "disabled"
    NOT_ALLOWED = "not_allowed"
    HANDED_BACK = "handed_back"
    WAITING_DATA = "waiting_data"
    HEATING = "heating"
    IDLE = "idle"
    FALLBACK = "fallback"
    BOILER_FAULT = "boiler_fault"  # the boiler reports its own fault: heating off (Y1)


class Reason(StrEnum):
    CONTROL_OFF = "control_off"
    PRECONDITION = "precondition"
    ALARM_HAND_BACK = "alarm_hand_back"
    BOILER_LINK_STALE = "boiler_link_stale"
    READ_BACK_UNKNOWN = "read_back_unknown"  # nothing could show a hand-back got through
    OUTDOOR_SENSOR = "outdoor_sensor"
    OUTDOOR_WEATHER = "outdoor_weather"
    # Both lost: the last value held for an hour (``DEFAULT_HOLD_S``); then the last day's mean of
    # the recorded readings (the owner's answer, I14.11); with too little recorded, the curve's
    # value at −15 °C (the fallback).
    OUTDOOR_HELD = "outdoor_held"
    OUTDOOR_AVERAGE = "outdoor_average"
    OUTDOOR_UNKNOWN = "outdoor_unknown"
    DEMAND = "demand"
    NO_DEMAND = "no_demand"
    ZONES_UNKNOWN = "zones_unknown"  # no zone known: nothing can ask for heat
    # The zones known, and VT's decision neither on nor off (its helper unknown or unavailable):
    # decision 3's end state as for ``ZONES_UNKNOWN`` (J4 on qas 01ef0a6, A3).
    VT_DECISION_UNKNOWN = "vt_decision_unknown"
    ZONES_RECOGNITION = "zones_recognition"  # the zones are still reporting: nothing new decided
    RAMP = "ramp"
    LIMIT_HARD_MIN = "limit_hard_min"
    LIMIT_HARD_MAX = "limit_hard_max"
    LIMIT_CIRCUIT_MAX = "limit_circuit_max"
    LIMIT_BOILER_MAX = "limit_boiler_max"
    COMFORT_CORRECTION = "comfort_correction"
    ACTIVATION_DELAY = "activation_delay"  # VT's central boiler waits its activation delay
    # I23: heating held on through VT's activation delay — the plugin heated when VT began to wait.
    ACTIVATION_DELAY_HELD = "activation_delay_held"
    # I12.23, I26, W46: heating held on through VT's "off" — the hold in force, while heat flows.
    VT_OFF_HELD = "vt_off_held"
    BOILER_FAULT = "boiler_fault"  # the boiler reports its own fault that stops it (Y1)
    # I8 (decision F3): a circuit run by other automation asks for heat; one cannot say
    # (its entity unreadable: it does not ask, the user's answer of 2026-10-12); its need
    # holds the water.
    CIRCUIT_ASKS = "circuit_asks"
    CIRCUIT_REQUEST_UNKNOWN = "circuit_request_unknown"
    LIMIT_CIRCUIT_NEED = "limit_circuit_need"
    # Only circuits with water of their own set the boiler's: the highest of it, each with the
    # excess before its mixer, not the main curve (I28.3, W32). The code is from when only
    # circuits behind a mixing valve had any.
    MIXING_ONLY = "mixing_only"
    # W61: the guard of open valves holds heating off: too few valves open, an opening or a
    # circuit's way that cannot be read (the lock), a relay's actuator still opening; W66: only
    # rooms marked as too small to heat alone keep it from a start.
    VALVES_TOO_CLOSED = "valves_too_closed"
    SMALL_ROOMS_WAIT = "small_rooms_wait"
    VALVES_NOT_KNOWN = "valves_not_known"
    VALVES_OPENING = "valves_opening"
    # W33: the outdoor cut-off holds heating off. This and the guard's: only where VT would call
    # (R18), but for the lock; never beside ``ACTIVATION_DELAY``.
    OUTDOOR_CUTOFF = "outdoor_cutoff"
    # W4: the least pause after heating keeps heat back that VT or a circuit asks for; likewise.
    LEAST_PAUSE = "least_pause"
    # W9 (R40): VT would call, but only for the valves the plugin holds open for the pump; likewise.
    ONLY_HELD_VALVES = "only_held_valves"


class HeldReason(StrEnum):
    """Which of the plugin's own holds keeps the rooms' heat back (``ControlDecision.held``)."""

    LEAST_PAUSE = "least_pause"
    VALVES_TOO_CLOSED = "valves_too_closed"
    SMALL_ROOMS_WAIT = "small_rooms_wait"
    VALVES_NOT_KNOWN = "valves_not_known"
    OUTDOOR_CUTOFF = "outdoor_cutoff"
    ONLY_HELD_VALVES = "only_held_valves"


_OUTDOOR_REASON = {
    OutdoorSource.SENSOR: Reason.OUTDOOR_SENSOR,
    OutdoorSource.WEATHER: Reason.OUTDOOR_WEATHER,
    OutdoorSource.HELD: Reason.OUTDOOR_HELD,
    OutdoorSource.AVERAGE: Reason.OUTDOOR_AVERAGE,
    OutdoorSource.COLD_DAY: Reason.OUTDOOR_UNKNOWN,
}
_LIMIT_REASON = {
    LimitCode.HARD_MIN: Reason.LIMIT_HARD_MIN,
    LimitCode.HARD_MAX: Reason.LIMIT_HARD_MAX,
    LimitCode.CIRCUIT_MAX: Reason.LIMIT_CIRCUIT_MAX,
    LimitCode.BOILER_MAX: Reason.LIMIT_BOILER_MAX,
    LimitCode.CIRCUIT_NEED: Reason.LIMIT_CIRCUIT_NEED,
}
_GUARD_REASON = {
    GuardStatus.HELD: Reason.VALVES_TOO_CLOSED,
    GuardStatus.SMALL_ROOMS: Reason.SMALL_ROOMS_WAIT,
    GuardStatus.LOCKED: Reason.VALVES_NOT_KNOWN,
    GuardStatus.OPENING: Reason.VALVES_OPENING,
}
# The plugin's own holds: their reasons stand instead of VT's own, its activation delay's too.
_HOLD_REASONS = frozenset(
    {
        *_GUARD_REASON.values(),
        Reason.OUTDOOR_CUTOFF,
        Reason.LEAST_PAUSE,
        Reason.ONLY_HELD_VALVES,
    }
)
# W61: too closed or locked, or held by the marks of small rooms (W66) — what ends VT's holds and
# the rooms' claims on the water, and turns a "heat" kept in the recognition period off. A relay
# still opening is no such hold (R12).
GUARD_STOPS = frozenset({GuardStatus.HELD, GuardStatus.LOCKED, GuardStatus.SMALL_ROOMS})
# ... and the guard not at work: no option, switched off, or a stored value it cannot use.
_GUARD_OFF = frozenset({GuardStatus.OFF, GuardStatus.INVALID})
# The modes in which the plugin does not set the boiler's heating: nothing of its holds applies.
_NOT_SETTING = frozenset(
    {
        ControlMode.DISABLED,
        ControlMode.NOT_ALLOWED,
        ControlMode.HANDED_BACK,
        ControlMode.WAITING_DATA,
    }
)


@dataclass(frozen=True, slots=True)
class OutageWindow:
    """The checks of something that may fail or go stale, judged over a window: the plugin's own
    monitor (a refresh that failed; V6), the boiler link (a step without fresh data; X2)."""

    checks: tuple[tuple[float, bool], ...] = ()  # (time, bad) of each check that still counts
    lost: bool = False  # bad for five minutes within ten; stays until good for a minute
    lost_from: float | None = None  # the first bad moment in the window when the loss began
    good_since: float | None = None  # the first check of the current run of good ones
    losses: tuple[float, ...] = ()  # when the losses of the last hour began (I13.2)


@dataclass(frozen=True, slots=True)
class ControlConfig:
    curve: HeatingCurve
    limits: FlowLimits = field(default_factory=FlowLimits)
    circuit_max: float | None = None
    boiler_max: float | None = None
    # I8 (decisions F3, F6): circuits run by other automation — they ask for heat, and while
    # asking hold the water at their need at least; and the zones of the circuits the curve serves
    # (those fed straight from the boiler that take it), which its comfort correction, room and
    # short rooms read — ``None``: every zone; with ``own_water`` the main curve's group's.
    other_automation: tuple[OtherAutomation, ...] = ()
    curve_zones: frozenset[str] | None = None
    ramp_k_per_min: float | None = 1.0  # None: no ramp
    # W55: the setpoint's fall after a group that needed warmer water. None: the ramp's rate.
    fall_k_per_min: float | None = None
    decision_interval_s: float = 300.0
    # One freshness rule (O1): a steady reading is not a stale one. VT reports when its room
    # sensor last changed, which a steady room does not do for hours; a zone is unknown by its
    # state (unavailable, not started), and a room sensor gone quiet is VT's own safety mode's.
    zone_max_age_s: float | None = None
    # Off by default (K4, the user's decision of 2026-11-17, reversing G11 B); the option's
    # default lives in the options, the core's own serves tests and the bare config.
    comfort_correction: bool = False
    correction_max_k: float = CORRECTION_MAX_K  # its limit, the user's (G11 B)
    # The boiler link is lost once its stale steps cover this long within the last
    # ``OUTAGE_WINDOW_S`` (X2): control then hands back. ``None``: never lost (tests, simulator).
    stale_hand_back_s: float | None = OUTAGE_LOST_S
    # The house's outdoor mean's time constant, one for every curve (I28.2): 3 h, 12 h where a room
    # anywhere has underfloor heating (I13.8, ``core.curve.outdoor_time_constant``, which the
    # options apply). The hold of
    # the last value is its own (``DEFAULT_HOLD_S``).
    outdoor_time_constant_s: float = DEFAULT_TIME_CONSTANT_S
    outdoor_hold_s: float = DEFAULT_HOLD_S
    # W32: the circuits, or the floor rooms on one, whose water the user chose — and the circuits
    # of other automation he answered for, also where they take the main curve.
    own_water: tuple[WaterGroup, ...] = ()
    # I28: the circuits behind a mixing valve the plugin runs, and the rooms listed on any circuit
    # that takes the main curve — a room there calls for it too (``water_groups``).
    mixing: tuple[MixingCircuit, ...] = ()
    elsewhere_zones: frozenset[str] = frozenset()
    # W32 (R1): the rooms marked outside the boiler on purpose, which VT may count all the same:
    # they never call for a group's water, nor are they told as silent. Whether the boiler heats
    # takes no notice of the mark.
    outside_zones: frozenset[str] = frozenset()
    # Decision 3: with every zone unknown, a working thermostat is handed the boiler — a gateway
    # with an OpenTherm thermostat, or the boiler's own room controller where the user ticked
    # it (answers F, M); without one, the usual "off".
    working_thermostat: bool = False
    # On/off control through a relay (class 3, X8): heating on or off only — no water
    # temperature, so the curve, the limits, the ramp and the comfort correction do not apply,
    # the outdoor temperature is not needed, and FALLBACK never shows.
    on_off: bool = False
    # W33: the outdoor cut-off — ``None``: off. Off in ``core`` unless given, so a bare config
    # heats as before W33; "on at 20 °C with 1 K" is the settings' default, applied where the
    # stored options are read (``control_config``).
    outdoor_cutoff: CutoffConfig | None = None
    # W61: the guard of open valves — ``None``: off, as in the settings at first.
    valve_guard: GuardConfig | None = None
    # A bypass or a low-loss header: the water always has a way, so shut valves end no burn before
    # the guard's own wait (``core.valve_guard``, rule 6b).
    bypass: bool = False
    # W4: the least pause after heating — ``None``: off, as in the settings at first.
    least_pause: PauseConfig | None = None
    # W9: the last valves held open until the boiler's pump stops. Here it only has the rooms'
    # valves told with each decision (``ControlDecision.rooms``); what is held says each zone.
    hold_last_valves: bool = False

    def __post_init__(self) -> None:
        if self.decision_interval_s <= 0:
            raise ValueError("the decision interval must be positive")
        if self.ramp_k_per_min is not None and self.ramp_k_per_min <= 0:
            raise ValueError("the ramp must be positive")
        if self.fall_k_per_min is not None and self.fall_k_per_min <= 0:
            raise ValueError("the fall's rate must be positive")


@dataclass(frozen=True, slots=True)
class ControlInputs:
    """What the plugin knows at ``now``; readings are ``None`` when missing or stale."""

    now: float
    enabled: bool
    blockers: tuple[str, ...] = ()  # preconditions not met
    hand_back_alarms: tuple[str, ...] = ()  # active alarms whose reaction is hand-back
    boiler_link: bool = True  # the boiler's own signals are fresh
    # X3's restore waits, within the recognition period, for a boiler link that has not reported
    # since the start: that silence declares no loss yet (X2) — a link not yet reported never
    # turns a restore into a hand-back.
    link_unreported: bool = False
    # The read-back that shows a hand-back got through holds a value: control takes the boiler
    # only with it (P-21, the gateway paths); once controlling, its loss decides nothing here.
    read_back_known: bool = True
    flame: bool | None = None
    dhw: bool | None = None
    outdoor_sensor: float | None = None
    outdoor_weather: float | None = None
    # Both missing, the hold over: the last day's mean of the recorded readings up to the last
    # good one (``core.curve.day_mean``), where they cover enough of it; held once taken.
    outdoor_day_mean: float | None = None
    zones: Sequence[ZoneState] = ()  # every configured zone
    # VT's decision (I12): its central boiler's helper on (heat), off (not), or neither — not
    # known, which counts as nothing asking (decision 3). And whether VT's central boiler waits
    # its activation delay now: its event said so and the helper is still off.
    vt_heat: bool | None = None
    vt_delay: bool = False
    # I23: when VT's event announced the wait running now (``None``: not known — the first step
    # that saw it stands), and VT's activation delay as configured, in seconds (``None``: not
    # known). Heating the last step applied goes on through the wait at most that delay and
    # ``VT_DELAY_MARGIN_S`` from its announcement.
    vt_delay_at: float | None = None
    vt_delay_s: float | None = None
    # W61 (R2): the same as VT last told it, for the guard's opening time alone: it stands while VT
    # reloads, when ``vt_delay_s`` is not known.
    vt_delay_told_s: float | None = None
    # I26.2: the hold of VT's "off" in force, in seconds (``core.off_hold``), held within 0 — no
    # hold, VT's "off" followed at once — and 180 s; no finite number holds ``VT_OFF_HOLD_S``.
    vt_off_hold_s: float = VT_OFF_HOLD_S
    clipped: bool = False  # the boiler holds the water lower than asked: its own limit
    # The boiler's heating starts within ``comfort_rules.STARTS_WINDOW_S`` up to ``now``
    # (``comfort_rules.heating_starts``), for the comfort correction's rule 3. ``None``: not
    # known — the correction does not rise.
    starts: tuple[float, ...] | None = None
    # Decision 3: the last command V3 stored, given again at once after a restart where the
    # control unit found every condition for it; kept with its keep-alives while the
    # recognition period runs. ``target_ready``: the write target can take it — until it can,
    # nothing is written.
    restored_command: BoilerCommand | None = None
    # W61 (R6): whether the rooms were heated under it; ``None``: not known, its heating decides.
    restored_rooms: bool | None = None
    # W4: when the plugin last turned heating off, as stored before the restart — also where the
    # command stored with it is not given again. Used at the first step only.
    restored_stop: float | None = None
    target_ready: bool = True
    # Boiler protection (Y1): the boiler has reported its own fault that stops it for five
    # minutes — the control unit holds it on its clock; an unknown fault counts as none.
    boiler_fault: bool = False
    # I8 (decision F3): each circuit run by other automation's request (``None``: unreadable)
    # and need as their entities read now (``None``: unreadable, the value entered then).
    circuit_requests: Mapping[str, bool | None] = field(default_factory=dict)
    circuit_needs: Mapping[str, float | None] = field(default_factory=dict)
    # I28.4: the mixed circuits whose valve is closed for safety now — the mixed water too hot,
    # or its sensor lost (``core.mixing.Safety``): they set none of the boiler's water. And
    # those whose valve does not close (``Safety.stuck``), with their maximum: the boiler's water
    # is capped at it — at once, unramped — until their mixed water is back at or below it.
    mixing_closed: frozenset[str] = frozenset()
    mixing_capped: Mapping[str, float] = field(default_factory=dict)
    # W58: the mixed circuits whose valve can follow the setpoint going up at once at this step
    # (``core.mixing.can_take``), and the boiler's measured water, fresh, °C (``None``: not known).
    mixing_ready: frozenset[str] = frozenset()
    flow: float | None = None
    # W33, W40: the outdoor sensor is left out (stuck, or reading too warm), with or without a
    # reading of its own — it arrives as ``outdoor_sensor`` ``None``, like one without a reading,
    # and the cut-off compares the weather entity at once (``core.outdoor_cutoff``, rule 3). And
    # when the live source the curve takes last reported (``core.readings.Reading.reported_at``;
    # ``None``: not known — the cut-off's frozen-reading rule then does not act, so a caller that
    # does not give it changes nothing).
    outdoor_sensor_rejected: bool = False
    outdoor_reported_at: float | None = None
    # W40: the fresh reading of a sensor left out as reading too warm, while the weather entity has
    # none: the curve takes it where it is colder than the value standing in
    # (``core.curve.update_outdoor``). ``None`` in every other case, a stuck sensor's too.
    outdoor_warm_sensor: float | None = None
    # W61: the rooms' valves and relays as they read now, those of rooms outside the boiler too,
    # each with its circuit; whether it asks, its way and whether VT has started it the controller
    # fills in. And whether the way of each circuit with its own is open, as its entity reads
    # (R8; ``None``: unreadable).
    openings: tuple[GuardRoom, ...] = ()
    circuit_ways: Mapping[str, bool | None] = field(default_factory=dict)
    # R18: whether VT would call were the plugin not holding heat back: what its own thresholds
    # say. ``None``: not known — VT's helper on stands for it; with ``rooms_decide`` a room that
    # calls does too: VT asks a decider, so its helper may be off for the hold alone, and the
    # plugin does not know its answer. Without, VT asks nobody: its helper tells by itself.
    vt_would_call: bool | None = None
    rooms_decide: bool = False


@dataclass(frozen=True, slots=True)
class BoilerCommand:
    ch_enable: bool
    setpoint: float | None  # None: on/off control through a relay sets no water temperature


type WaterFollowed = tuple[tuple[str, ...], tuple[str, ...], tuple[tuple[str, float], ...]]


@dataclass(frozen=True, slots=True)
class ControlState:
    mode: ControlMode = ControlMode.DISABLED
    controlling: bool = False  # commands were given and control has not been handed back
    latched: bool = False  # an alarm handed back; stays for the session
    latched_by: tuple[str, ...] = ()  # the alarms that set the latch
    outdoor: OutdoorState = field(default_factory=OutdoorState)
    command: BoilerCommand | None = None
    target: float | None = None
    reasons: tuple[Reason, ...] = ()
    water_reasons: tuple[Reason, ...] = ()  # why the water temperature is what it is
    decided_at: float | None = None  # when the water temperature was last decided
    # K added to the curve: above 0 for a room that cannot reach its setpoint, below 0 — the trim
    # (I13.3) — while every room is clearly satisfied.
    correction: float = 0.0
    heat_s: float = 0.0  # seconds heat has flowed since the last water decision
    water_s: float = 0.0  # seconds counted since the last water decision (P-46)
    last_step_at: float | None = None
    upper: float | None = None  # the highest setpoint the limits allow, at the last decision
    circuit_need: float | None = None  # the circuits' need held then (I8, F3): its change decides
    correction_limit_s: float = 0.0  # seconds at the band's edge, a cap's time left out
    # The last water decision found the correction as high as it may go: at its limit, or a
    # room short with the day's rise spent (L13).
    correction_at_top: bool = False
    # The correction's rises within the last day, (time, K): at most ``CORRECTION_DAY_K``. Kept
    # through a hand-back (the day's rate is not reset by one); a new session starts afresh.
    rises: tuple[tuple[float, float], ...] = ()
    # The trim's moves within the last day, (time, K): at most ``TRIM_DAY_K`` (I13.3); kept as
    # the rises are.
    trims: tuple[tuple[float, float], ...] = ()
    # Rule 3 (decision 11 of 0.2.3): when the correction left 0 and the starts before it; kept
    # through a hand-back, a reset and a new session until it has stayed at 0 for the window.
    starts_baseline: StartsBaseline | None = None
    # I13.3: each room's pace — how long it has been fully open and short, whether it warms back
    # after a raised setpoint, its recent readings —, followed at every step. A fact about the
    # rooms, kept through a hand-back but for the run of short, which begins again with control.
    rooms: Mapping[str, RoomPace] = field(default_factory=dict)
    # Rule 5: the outdoor readings of the last hour, at every step — a fact about the weather,
    # kept through a hand-back and a new session; empty after a restart.
    outdoor_seen: Readings = ()
    # The boiler link over a window (X2): a sample at every step — stale or fresh — whether it is
    # lost, and since when it has been fresh. Kept through a hand-back and a new session (a fact
    # about the link, not the session); empty after a restart.
    link: OutageWindow = field(default_factory=OutageWindow)
    link_unreported: bool = False  # the last step's restore waited for a link not yet reported
    # The zones' recognition period and graces (decision 3): a fact about the zones, kept
    # through a hand-back and a new session; empty after a restart.
    zones: ZoneWatch = field(default_factory=ZoneWatch)
    # I12.23: VT's decision as the last step applied it, and since when VT has said "off" while
    # that was "on" — the hold; a new session starts without.
    vt_heat_applied: bool | None = None
    vt_off_since: float | None = None
    # I23: since when VT's wait running now began (``None``: VT does not wait), and whether this
    # step's "on" is the hold through it.
    vt_wait_since: float | None = None
    vt_delay_held: bool = False
    # W46: whether this step's "on" is the hold of VT's "off" (I12.23) — for its reason; never
    # stored: after a restart no hold runs.
    vt_off_held: bool = False
    # W32: when each group that shares a water last called, and its hold (``core.water``); followed
    # only where the main curve is not the only water, and in memory only: a restart is a pause
    # (R7).
    water: WaterState = field(default_factory=WaterState)
    # What the last water decision followed — the groups that claimed the water, those that set it,
    # and the caps of valves that do not close: a change is decided at once.
    water_followed: WaterFollowed = ((), (), ())
    # W55: the groups whose claim the setpoint has already met — each from the first step that
    # commands a setpoint while it calls until it neither calls nor is held, its valve closed for
    # safety or not; and those of them, circuits of other automation, whose need entity has given
    # no number since. In memory only, and gone with a hand-back: a new session starts without.
    water_joined: frozenset[str] = frozenset()
    water_unread: frozenset[str] = frozenset()
    # W55, the fall's own rate: what each group that called or was held needed of the boiler's water
    # at the last step that commanded a setpoint, its valve closed for safety or not; and whether
    # the fall after such a group runs. In memory only, gone with a fault and a hand-back.
    water_needs: Mapping[str, float] = field(default_factory=dict)
    water_falling: bool = False
    # W33: the outdoor cut-off, followed at every step — control on or off — and never stored:
    # after a restart it starts "not holding" (W33-D7).
    cutoff: CutoffState = field(default_factory=CutoffState)
    # W32 (R6.3): beside a second circuit whose water is a value of its own, whether the first one
    # is among those enabled last: it stays so while the boiler is wanted and no known room calls.
    # In memory only; after a start, or a hand-back, both are.
    first_enabled: bool = True
    # W61: the guard of open valves, followed at every step — control on or off — and never stored;
    # whether the last step heated for any cause but a circuit that passes the guard (R8), a second
    # circuit heating alone included; and when each room was last told to ask for heat or not, which
    # stands while VT reloads it (R6).
    guard: GuardState = field(default_factory=GuardState)
    heats_rooms: bool = False
    asked: Mapping[str, tuple[float, bool]] = field(default_factory=dict)
    # W67 (F1): whether each room is near freezing, followed with the guard. In memory only.
    near_freezing: Mapping[str, FrostWatch] = field(default_factory=dict)
    # W61 (R8): the "heat" the recognition period keeps was, before the restart, for a circuit that
    # passes the guard alone, and one passes or may once it is read; and whether one has passed.
    kept_for_circuit: bool = False
    circuit_passed: bool = False
    # W4: the least pause, followed at every step — control on or off — and kept through a
    # hand-back and a new session: control switched on again inside a pause waits for its rest.
    pause: PauseState = field(default_factory=PauseState)


@dataclass(frozen=True, slots=True)
class SecondNeed:
    """W32 (R6.3): the circuit the boiler mixes itself at this step — its water (°C, before its
    highest is met on the entity's own steps), whether one of its rooms calls, whether it is to
    heat (``None``: nothing claims any water, so the circuits enabled last stay), whether the
    boiler heats now, and the most its water may be where the boiler has a limit of its own."""

    water: float
    calling: bool
    claims: bool | None
    boiler: bool
    boiler_max: float | None = None


@dataclass(frozen=True, slots=True)
class MixingNeed:
    """I28: a mixed circuit at this step — its target (°C, never above its maximum), whether one
    of its rooms calls, whether it counts as heating (calling, or held after its last call,
    ``core.water``), the water it needs of the boiler while it does and its valve is not closed for
    safety (its target plus its excess; ``None`` otherwise), and the effective outdoor
    temperature its curve reads — the house's one (``None`` for a fixed target, or none known)."""

    circuit_id: str
    target: float
    calling: bool
    claims: bool
    need: float | None
    outdoor: float | None


@dataclass(frozen=True, slots=True)
class VtFollowed:
    """VT's decision as a step applies it (``follow_vt``): ``heat``, since when its "off" is held
    (``off_since``, I12.23), since when VT's wait running now began (``wait_since``, I23),
    whether ``heat`` is the hold through that wait (``through_delay``) and whether it is the hold
    of VT's "off" (``off_held``, W46). The two never stand together."""

    heat: bool | None
    off_since: float | None = None
    wait_since: float | None = None
    through_delay: bool = False
    off_held: bool = False


@dataclass(frozen=True, slots=True)
class WithoutPause:
    """W4: a step in the least pause as it would be told without one, for the history: whether the
    pause ``began`` at it (the step turned heating off), whether the guard or the cut-off
    ``held`` at it, and whether heat was ``wanted`` that they kept back. ``circuit``: a circuit of
    other automation asks that would be heated, on top of the cut-off too, which then holds not."""

    began: bool
    held: bool
    wanted: bool
    circuit: bool = False


@dataclass(frozen=True, slots=True)
class ControlDecision:
    mode: ControlMode
    command: BoilerCommand | None  # what the boiler should do now; None: write nothing
    hand_back: bool = False  # give control back now
    reasons: tuple[Reason, ...] = ()
    target: float | None = None  # setpoint before the ramp
    effective_outdoor: float | None = None
    correction_at_limit: bool = False  # the correction at its band's edge for hours: tell the user
    # The rooms fully open and short now — the ones the correction rises for, named by the
    # "curve too low" warning at its limit (G11 B).
    short_zones: tuple[str, ...] = ()
    # More than half of the rooms judged are short: the curve first among the warning's causes;
    # fewer, the room's radiator and its heat loss first (G11, addition 3).
    most_short: bool = False
    link_lost: bool = False  # the boiler link is lost (X2): stale for five minutes within ten
    # Decision 3: every configured zone unknown after the recognition period and the graces;
    # the zones known but VT's decision unknown (PB-03, I12) — both outside the recognition
    # period.
    zones_unknown: bool = False
    vt_unknown: bool = False
    correction: float = 0.0  # the comfort correction, with its sign (I13.3)
    # Decision 2 of 0.2.3 (SB-01): VT asks for heat — at every step; "no sign the boiler heats"
    # counts only then.
    calling: bool = False
    # The demand at this step: VT's decision and the zones that call.
    demand: Demand | None = None
    # I28: each mixed circuit at this step, at every step.
    mixing: tuple[MixingNeed, ...] = ()
    # W32 (R6.3): the circuit the boiler mixes itself; ``None`` without one, and at every step that
    # decides nothing new.
    second: SecondNeed | None = None
    # W32 (R8): whose water the boiler gives now, told to the user only. ``None`` where the main
    # curve is the only water, with on/off control, and while control decides no water.
    water_source: WaterSource | None = None
    # W33: the outdoor cut-off at this step, at every step — "would hold" while control is off,
    # handed back or latched.
    cutoff: CutoffState = field(default_factory=CutoffState)
    # W58: the setpoint going up at once at this step, a group joining beside mixing valves the
    # plugin runs that can all follow, for those valves. ``None`` at every other step, also where a
    # group with no other such valve in the house joins and lifts the setpoint at once (W55).
    step: WaterStep | None = None
    # W61: the guard of open valves at this step, at every step, and the circuits whose "its way is
    # open" cannot be read while it is on (R8).
    guard: GuardState = field(default_factory=GuardState)
    unread_ways: tuple[str, ...] = ()
    # W4: the least pause at this step, at every step; a stop at this step begins it here.
    pause: PauseState = field(default_factory=PauseState)
    # W61: which of the plugin's holds keeps the rooms' heat back now, whether or not VT calls
    # (``None``: none; a relay still opening is none), and whether VT's call would heat the rooms
    # now. Both ``None`` while the plugin does not set the boiler's heating.
    held: HeldReason | None = None
    may_start: bool | None = None
    # W61: whether anyone wants heat that a hold of the plugin's keeps back, or would, at every
    # step and whatever the reason shown (``_heat_wanted``): for the history, never for control.
    heat_wanted: bool = False
    # W4: while the least pause runs, the step as without it; ``None`` else. For the history alone:
    # what ended the burn, and the cut-off's hours, are told by it.
    without_pause: WithoutPause | None = None
    # W9: for the valves held open: the rooms' valves and relays at this step, each with its way,
    # told while the guard of open valves or that option is on; whether a circuit of other
    # automation passes the guard (R8); and whether another one asks for heat.
    rooms: tuple[GuardRoom, ...] = ()
    passing: bool = False
    circuits_ask: bool = False


def clock_start(since: float | None, now: float) -> float:
    """When a wait began. A start later than now means the wall clock was set back: the wait
    starts again now, rather than lasting until the clock has caught up (C9)."""
    return now if since is None or since > now else since


def clock_due(at: float, now: float, longest_s: float) -> float:
    """When a moment planned at most ``longest_s`` ahead is due. One further ahead means the wall
    clock was set back: it is due now, rather than once the clock has caught up (C9)."""
    return now if at - now > longest_s else at


def _spans(checks: Sequence[tuple[float, bool]], at: float) -> Iterator[tuple[float, float, bool]]:
    """Each check from its time until the next check — the last one until ``at`` — and at most
    ``MAX_STEP_S``: a source that goes quiet is not judged on its last check for ever."""
    for i, (t, bad) in enumerate(checks):
        end = checks[i + 1][0] if i + 1 < len(checks) else at
        yield t, min(end, t + MAX_STEP_S), bad


def bad_time(
    checks: Sequence[tuple[float, bool]], now: float, window_s: float = OUTAGE_WINDOW_S
) -> float:
    """The seconds within the last ``window_s`` that bad checks cover; none without checks."""
    start = now - window_s
    return sum(max(0.0, end - max(t, start)) for t, end, bad in _spans(checks, now) if bad)


def follow_outage(
    window: OutageWindow, now: float, bad: bool | None = None, lost_s: float = OUTAGE_LOST_S
) -> OutageWindow:
    """The window at ``now``, with a check made now (``bad``) or none (``None``: time passing).

    A loss begins once bad checks cover ``lost_s`` (``OUTAGE_LOST_S``) within the last
    ``OUTAGE_WINDOW_S`` — a source that keeps dropping out counts, not only one gone for good —
    and ends once the checks have been good for ``OUTAGE_BACK_S`` without a break —
    ``OUTAGE_BACK_REPEAT_S`` where it began within ``OUTAGE_REPEAT_S`` of the loss before (I13.2);
    its checks are then cleared, so a single failure afterwards is no loss. No check yet counts as
    nothing bad.
    A check earlier than the last one means the wall clock was set back: the later ones go (C9);
    a moment taken just before the last check is judged at that check.
    """
    checks = window.checks
    good_since = window.good_since
    if bad is not None:
        checks = (*(check for check in checks if check[0] <= now), (now, bad))
        if bad:
            good_since = None
        elif good_since is None or good_since > now:
            good_since = now
    at = max(now, checks[-1][0]) if checks else now
    start = at - OUTAGE_WINDOW_S
    checks = tuple(check for check in checks if check[0] > start - MAX_STEP_S)
    # A loss later than now means the clock was set back: it goes, as the later checks did (C9).
    losses = tuple(t for t in window.losses if at - OUTAGE_REPEAT_S < t <= at)
    if window.lost:
        back_s = OUTAGE_BACK_REPEAT_S if len(losses) > 1 else OUTAGE_BACK_S
        if good_since is not None and at - good_since >= back_s:
            return OutageWindow(good_since=good_since, losses=losses)
        return replace(window, checks=checks, good_since=good_since, losses=losses)
    if bad_time(checks, at) >= lost_s:
        spans = _spans(checks, at)
        first = min(max(t, start) for t, end, failed in spans if failed and end > start)
        return OutageWindow(checks, True, first, good_since, (*losses, first))
    return OutageWindow(checks, False, None, good_since, losses)


def fallback_setpoint(config: ControlConfig) -> float:
    """Without any outdoor temperature (the weather entity's as well), the hold over and too
    little recorded for the last day's mean: the curve at its design point — never too little
    heat; the valves keep rooms from overheating, and the limits cap it, the circuit's maximum
    among them. No field since I14.11 (the owner's note 17): the value is the curve's own."""
    return config.curve.flow(config.curve.design_outdoor)


def _release(
    state: ControlState, mode: ControlMode, reason: Reason
) -> tuple[ControlState, ControlDecision]:
    """No command; hand back once if we were controlling. A latch stays as it is; what the
    session learned (the comfort correction) goes, and so does each room's run of short (I13.3):
    a room short under another controller's water says nothing of the curve. The day's rises and
    trims stay: a hand-back does not reset the correction's daily rate."""
    new_state = replace(
        state,
        mode=mode,
        controlling=False,
        command=None,
        reasons=(reason,),
        decided_at=None,
        correction=0.0,
        heat_s=0.0,
        water_s=0.0,
        last_step_at=None,
        correction_limit_s=0.0,
        correction_at_top=False,
        rooms={zone_id: replace(pace, short_since=None) for zone_id, pace in state.rooms.items()},
        water=WaterState(),  # W32: control switched off or handed back ends every group's hold
        water_joined=frozenset(),
        water_unread=frozenset(),
        water_needs={},
        water_falling=False,
        first_enabled=True,
        heats_rooms=False,
    )
    return new_state, ControlDecision(mode, None, hand_back=state.controlling, reasons=(reason,))


def reset_correction(state: ControlState) -> ControlState:
    """The user resets the comfort correction (answer J): 0 at once, its "at limit" timer and
    the heat flow counted towards a rise cleared, and the water decided anew at the next step.
    Nothing is handed back and nothing else changes; the rise may start again under its rules
    — the day's rises still count (principle 13's daily rate)."""
    return replace(
        state,
        correction=0.0,
        heat_s=0.0,
        water_s=0.0,
        correction_limit_s=0.0,
        correction_at_top=False,
        decided_at=None,
        last_step_at=None,
    )


def follow_link(state: ControlState, inputs: ControlInputs, config: ControlConfig) -> OutageWindow:
    """The boiler link's window after this step (X2): the step is a sample, stale where the
    boiler's signals are not fresh. The link is lost once stale samples cover
    ``stale_hand_back_s`` within the last ``OUTAGE_WINDOW_S``, and back once fresh for
    ``OUTAGE_BACK_S`` without a break (``follow_outage``).

    While X3's restore waits for a link not yet reported since the start, no loss is declared.
    Once the link reports, that silence is forgotten — it was no staleness; still silent when
    the wait ends, the samples since the start count as stale, so it is lost at once where they
    cover the limit.
    """
    stale = not inputs.boiler_link
    window = state.link
    if state.link_unreported and not inputs.link_unreported and not stale:
        window = OutageWindow()  # it has reported: the wait's silence was no staleness
    limit = config.stale_hand_back_s
    if limit is None or inputs.link_unreported:
        limit = math.inf
    return follow_outage(window, inputs.now, stale, lost_s=limit)


def decide(
    state: ControlState, inputs: ControlInputs, config: ControlConfig
) -> tuple[ControlState, ControlDecision]:
    """One tick of the controller. The boiler link, the zones, the outdoor cut-off (W33, after
    the outdoor update, on the value the curve uses), the guard of open valves (W61) and the least
    pause after heating (W4) are followed first, at every step — switched off, latched or blocked
    alike — and every decision says whether the link is lost (X2), whether every zone or VT's
    decision is unknown (decision 3), and the state of those three."""
    now = inputs.now
    outdoor = update_outdoor(
        state.outdoor,
        inputs.outdoor_sensor,
        inputs.outdoor_weather,
        now,
        config.outdoor_time_constant_s,
        config.outdoor_hold_s,
        inputs.outdoor_day_mean,
        warm_sensor=inputs.outdoor_warm_sensor,
    )
    cutoff = follow_cutoff(
        state.cutoff,
        config.outdoor_cutoff,
        outdoor,
        inputs.outdoor_sensor_rejected,
        inputs.outdoor_reported_at,
        now,
        hold_s=config.outdoor_hold_s,  # the curve's hour, above: one source for both
    )
    seen = follow_outdoor(state.outdoor_seen, _outdoor_reading(inputs), now)
    link = follow_link(state, inputs, config)
    rooms = _follow_rooms(state, inputs, config)
    watch = follow_zones(
        state.zones,
        inputs.zones,
        now,
        config.zone_max_age_s,
        starting=HA_STARTING in inputs.blockers,
        outside=config.outside_zones,
    )
    kept_heat_ends = start_period_ends(state.zones, watch) and _kept_heat(state)
    state = replace(
        state,
        outdoor=outdoor,
        cutoff=cutoff,
        outdoor_seen=seen,
        link=link,
        link_unreported=inputs.link_unreported,
        zones=watch,
        rooms=rooms,
    )
    ways = _passing_now(inputs, config)
    guard_before, heated = state.guard, _heated_rooms(state, inputs, config)
    valves, asked = _rooms_valves(state, inputs, config, heating=heated)
    near_freezing = follow_near_freezing(
        state.near_freezing, config.valve_guard, inputs.zones, now, max_age_s=config.zone_max_age_s
    )
    may_lift = lifting_rooms(near_freezing, config.valve_guard, valves)
    valves = _judge_marks(state, inputs, config, valves, ways.unread)
    guard = _follow_guard(
        state, inputs, config, valves, ways.unread, heating=heated, may_lift=may_lift
    )
    if guard.status in _GUARD_OFF:
        ways = CircuitsPassing()  # no guard at work: no circuit is told apart
    asked_heat = _heat_asked(state, inputs, config)
    pause = _follow_pause(state, inputs, config, heating=asked_heat)
    recognition = in_recognition(watch)
    only_held = not recognition and _only_held(inputs, config, graced(watch))
    if only_held:
        inputs = _without_held(inputs)
    # R8: a request lost again after it passed is waited for too, but not once the guard let the
    # rooms have the heat as well: it is no longer the circuit's alone.
    passed = state.circuit_passed or bool(ways.passing)
    alone = not (passed and guard.status is GuardStatus.FREE)
    kept = recognition and alone and _kept_for_circuit(state, inputs)
    kept = kept and (bool(ways.passing) or _circuit_awaited(guard, inputs, config))
    awaited = kept and not ways.passing
    state = replace(
        state,
        guard=guard,
        asked=asked,
        near_freezing=near_freezing,
        kept_for_circuit=kept,
        circuit_passed=kept and passed,
        pause=pause,
    )
    every_circuit = config
    if guard.holding:
        # R7, R8: only the circuits that pass are there to ask, for heat, for water and by name.
        through = tuple(o for o in config.other_automation if o.circuit_id in ways.passing)
        config = replace(config, other_automation=through)
    stopped = stopped_by_central_mode(inputs.zones) or cutoff.holding or guard.status in GUARD_STOPS
    # Beside a circuit that passes, a relay still opening ends the rooms' claims too: its heat would
    # else open the mixing valves the plugin runs, which open for any heat of the boiler's.
    beside = guard.holding and (bool(ways.passing) or awaited) and not state.heats_rooms
    state = _follow_water(state, inputs, config, stopped=stopped or beside)
    # I23: the "heat" the start's recognition period kept counts, as it ends, as VT's "on"
    # applied: VT's "off" then is held from now.
    vt_from = replace(state, vt_heat_applied=True, vt_off_since=None) if kept_heat_ends else state
    # "Stopped", the outdoor cut-off holding (W33) and the guard (W61) end VT's holds at once; a
    # relay still opening too, where it follows a burn: heating is off then, nothing to hold.
    vt = follow_vt(vt_from, inputs, stopped or guard.holding)
    state = replace(
        state,
        # VT's "on" under the guard, or in a pause (W4), is not applied: no later "off" of VT's is
        # held for it, also where a circuit that passes heated meanwhile.
        vt_heat_applied=False if vt.heat and (guard.holding or pause.pausing) else vt.heat,
        vt_off_since=vt.off_since,
        vt_wait_since=vt.wait_since,
        vt_delay_held=vt.through_delay,
        vt_off_held=vt.off_held,
    )
    demand = boiler_demand(inputs.zones, now, config.zone_max_age_s, vt.heat, memory=graced(watch))
    # PB-03, I12: the zones known, and VT's decision unknown — decision 3's end state too, and
    # since when, for its repair issue; held through a recognition period.
    unjudged = not recognition and demand.wanted is None and demand.fresh_zones > 0
    if not recognition:
        watch = replace(watch, unjudged_since=unjudged_since(watch.unjudged_since, unjudged, now))
        state = replace(state, zones=watch)
    calls = _calls(state, inputs, every_circuit, demand, ways.passing)
    calls = replace(calls, awaited=awaited, only_held=only_held)
    state, decision = _decide(state, inputs, config, calls)
    ended = heated and not state.heats_rooms and decision.mode not in _NOT_SETTING
    if ended and guard.status is GuardStatus.FREE:
        # The burn ended at this step, and a new one takes X: the guard is told so at once, not a
        # step late. Judged anew from the guard before the step, so no time counts twice; what the
        # step decided stands. A guard that held already stays: it is what ended the burn.
        before = replace(state, guard=guard_before)
        valves, _asked = _rooms_valves(before, inputs, config, heating=False)
        # W67: the same moment, so the same rooms may lift the limits: followed once in a step.
        valves = _judge_marks(before, inputs, config, valves, ways.unread)
        guard = _follow_guard(
            before, inputs, config, valves, ways.unread, heating=False, may_lift=may_lift
        )
        state, calls = replace(state, guard=guard), replace(calls, guard=guard.status)
    if asked_heat and state.controlling and not _heat_asked(state, inputs, config):
        # W4: this step turned heating off, by a command of its own — a hand-back leaves nothing
        # controlled. The pause begins here and is told so at once; what the step decided stands.
        pause = follow_pause(pause, config.least_pause, now, heating=False, stopped_at=now)
        state = replace(state, pause=pause)
        calls = replace(calls, pausing=pause.pausing, pause_told=_pause_told(pause, inputs))
    held, may_start = _told_of_holds(state, decision, calls, recognition)
    without_pause = None
    if pause.pausing:
        plain = replace(calls, pausing=False, pause_told=False)
        else_held, _may_start = _told_of_holds(state, decision, plain, recognition)
        began = asked_heat  # a pause never runs while heat is asked for, so it began here
        limited = calls.guard in GUARD_STOPS
        if began and limited:
            held = else_held  # told for this one step: a history read back knows what ended it
        circuit = calls.passing or (calls.circuits and calls.guard not in _GUARD_REASON)
        holds = else_held is not None and (limited or not circuit)
        without_pause = WithoutPause(began, holds, _kept_waiting(plain), circuit)
    return state, replace(
        decision,
        link_lost=link.lost,
        zones_unknown=not recognition and bool(inputs.zones) and demand.fresh_zones == 0,
        vt_unknown=unjudged,
        correction=state.correction,
        calling=demand.wanted is True,
        demand=demand,
        mixing=_mixing_needs(state, inputs, config),
        cutoff=cutoff,
        guard=guard,
        unread_ways=ways.unread,
        pause=pause,
        held=held,
        may_start=may_start,
        heat_wanted=_kept_waiting(calls),
        without_pause=without_pause,
        rooms=valves,
        passing=calls.passing,
        circuits_ask=calls.circuits,
    )


# --- W9: the last valves held open until the boiler's pump stops --------------------------------


def _only_held(
    inputs: ControlInputs, config: ControlConfig, memory: Mapping[str, ZoneState]
) -> bool:
    """R40: a valve is held, and no room calls but held ones. A room not known may call, so heating
    then follows VT; one in its grace period stands by its last answer (``memory``)."""
    if not any(zone.valve_held for zone in inputs.zones):
        return False
    demand = boiler_demand(inputs.zones, inputs.now, config.zone_max_age_s, None, memory=memory)
    return not demand.unknown and demand.zones_calling == 0 and demand.zones_wanting == 0


def _without_held(inputs: ControlInputs) -> ControlInputs:
    """R40: the step's inputs with VT's call for held valves alone taken as its "off", its
    activation delay for them too. What VT would do (R18) is kept as it says, or as it showed."""
    if inputs.vt_heat is None:
        return inputs  # not known: decision 3, as ever
    would_call = inputs.vt_would_call
    if would_call is None:
        would_call = inputs.vt_heat or inputs.vt_delay
    return replace(inputs, vt_heat=False, vt_delay=False, vt_would_call=would_call)


# --- W4: the least pause after heating ----------------------------------------------------------


def _heat_asked(state: ControlState, inputs: ControlInputs, config: ControlConfig) -> bool:
    """R15: whether the plugin asks the boiler for any heat: for the rooms, for a circuit of other
    automation, or for the second circuit alone with the boiler's own heating off. As the last
    command stands — a stale step writes nothing, so it changes nothing —, or, before control has
    the boiler, as a restart gives it again."""
    command = state.command if state.controlling else inputs.restored_command
    return (command is not None and command.ch_enable) or _heated_rooms(state, inputs, config)


def _follow_pause(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, *, heating: bool
) -> PauseState:
    """The pause as the step begins (``core.least_times.follow_pause``): from the last stop known,
    at the first step the one stored before a restart."""
    first = state.pause.status is PauseStatus.OFF  # with the option on no later step is "off"
    stopped_at = inputs.restored_stop if first else state.pause.stopped_at
    return follow_pause(
        state.pause, config.least_pause, inputs.now, heating=heating, stopped_at=stopped_at
    )


def _pause_told(pause: PauseState, inputs: ControlInputs) -> bool:
    """R13: whether the pause still counts as a hold: until one of VT's activation delays before
    its end, as VT's settings give that delay now, so that VT waits it within the pause and both
    end together. To the end where the delay is not known or 0; never where it is longer."""
    if pause.until is None:
        return False
    delay = inputs.vt_delay_s
    early = delay if delay is not None and math.isfinite(delay) and delay > 0.0 else 0.0
    return inputs.now < pause.until - early


# --- W61: the guard of open valves, and who asks beside VT --------------------------------------


@dataclass(frozen=True, slots=True)
class _Calls:
    """Who calls for heat at this step and what holds it back: all ``_want_heat`` goes by.

    ``demand``: VT's decision as applied, and the rooms; ``vt_would_call`` (R18): whether VT would
    call were the plugin not holding heat back; ``delay_held``, ``off_held``: VT's "on" is the hold
    through its delay (I23), or that of its "off" (I26); ``passing``: a circuit of other automation
    asks by its entity and passes the guard (R8); ``awaited``: none does now, and the "heat" kept
    for one since a restart may go on, but nothing starts (``_circuit_awaited``); ``circuits``: one
    asks that does not pass, or through its rooms; ``unknown``: the entity of one cannot be read;
    ``guard``, ``cutoff``, ``pausing``: the plugin's own holds; ``pause_told``: the pause is told
    as one still (R13); ``only_held``: VT would call for valves the plugin holds open alone (R40),
    ``demand`` then counts that as its "off"; ``vt_waits``: VT waits its activation delay, its
    helper still off."""

    demand: Demand
    vt_would_call: bool = False
    vt_waits: bool = False
    delay_held: bool = False
    off_held: bool = False
    passing: bool = False
    awaited: bool = False
    circuits: bool = False
    unknown: bool = False
    guard: GuardStatus = GuardStatus.OFF
    cutoff: bool = False
    pausing: bool = False
    pause_told: bool = False
    only_held: bool = False


def _calls(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    demand: Demand,
    passing: Collection[str],
) -> _Calls:
    """The calls at this step, once VT's decision, the guard and the cut-off were followed.
    ``config``: with every circuit, those the guard holds included. A circuit that passes and whose
    rooms want heat as well asks through them too, as any other.

    R18: VT would call as its own thresholds say, where that is known; else with its helper on, or,
    where the rooms decide (``ControlInputs.rooms_decide``), with a room that calls. Not where its
    decision is not known, or no zone is: decision 3 keeps heating off there by itself."""
    quiet = dict.fromkeys(passing, False)
    others = circuits_asking(
        config.other_automation,
        {**inputs.circuit_requests, **quiet},
        inputs.circuit_needs,
        _wanting(inputs, config),
    )
    would_call = inputs.vt_would_call
    if demand.wanted is None:
        would_call = False
    elif would_call is None:
        would_call = demand.wanted or (inputs.rooms_decide and demand.zones_calling > 0)
    return _Calls(
        demand,
        vt_would_call=would_call,
        vt_waits=demand.wanted is not None and _vt_delays(inputs),
        delay_held=state.vt_delay_held,
        off_held=state.vt_off_held,
        passing=bool(passing),
        circuits=bool(others.asking),
        unknown=bool(others.unknown),
        guard=state.guard.status,
        cutoff=state.cutoff.holding,
        pausing=state.pause.pausing,
        pause_told=_pause_told(state.pause, inputs),
    )


def _passing_now(inputs: ControlInputs, config: ControlConfig) -> CircuitsPassing:
    """R8: the circuits that pass the guard now; none without a guard."""
    if config.valve_guard is None:
        return CircuitsPassing()
    return circuits_passing(config.other_automation, inputs.circuit_requests, inputs.circuit_ways)


def _kept_for_circuit(state: ControlState, inputs: ControlInputs) -> bool:
    """R8: whether the "heat" kept since a restart was for a circuit that passes the guard alone:
    the store says the rooms were not heated. Once turned off it is never kept again."""
    if state.controlling:
        command = state.command
        return state.kept_for_circuit and command is not None and command.ch_enable
    restored = inputs.restored_command
    return restored is not None and restored.ch_enable and inputs.restored_rooms is False


def _circuit_awaited(guard: GuardState, inputs: ControlInputs, config: ControlConfig) -> bool:
    """R8: whether such a "heat" goes on with no circuit read to pass now: for ``READ_ALL_S`` from
    the guard's first step at most, while one may still turn out to (``circuits_awaited``)."""
    if guard.started_at is None or inputs.now - guard.started_at >= READ_ALL_S - _EPSILON:
        return False
    return circuits_awaited(config.other_automation, inputs.circuit_requests, inputs.circuit_ways)


def _heated_rooms(state: ControlState, inputs: ControlInputs, config: ControlConfig) -> bool:
    """Whether a burn for the rooms runs as the step begins: the last step heated them, or a restart
    gives that burn again, so that it goes on between the two sums (R6). What was stored with the
    command says whether it was for the rooms: a second circuit the boiler mixes itself may heat
    alone with the boiler's own heating off — with no such circuit the store contradicts itself, and
    "off" is no burn —, and a circuit that passes the guard heats no room (R8)."""
    if state.controlling:
        return state.heats_rooms
    restored = inputs.restored_command
    if restored is None:
        return False
    if inputs.restored_rooms and not restored.ch_enable:
        return any(group.mixer is Mixer.BOILER for group in config.own_water)
    return restored.ch_enable if inputs.restored_rooms is None else inputs.restored_rooms


def _follow_guard(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    rooms: Sequence[GuardRoom],
    unread_ways: Sequence[str],
    *,
    heating: bool,
    may_lift: Sequence[str],
) -> GuardState:
    """The guard after this step (``core.valve_guard.follow_guard``), by the rooms' valves
    (``_rooms_valves``). ``heating``: a burn for the rooms runs (``_heated_rooms``); ``may_lift``:
    the rooms near freezing that may lift the limits (W67)."""
    option, now = config.valve_guard, inputs.now
    if option is None or not option.on:
        return follow_guard(state.guard, option, (), now, heating=False, opening_s=0.0)
    vt_delay_s = inputs.vt_delay_told_s if inputs.vt_delay_s is None else inputs.vt_delay_s
    return follow_guard(
        state.guard,
        option,
        rooms,
        now,
        heating=heating,
        opening_s=opening_time_s(vt_delay_s, option.opening_min),
        unread_ways=unread_ways,
        bypass=config.bypass,
        may_lift=may_lift,
    )


def _settled(state: ControlState, now: float) -> bool:
    """Whether ``READ_ALL_S`` has passed since the guard's first step: VT starts a room later only
    where one of its devices is dead, or the room is disabled."""
    followed_from = state.guard.started_at
    return followed_from is not None and now - min(followed_from, now) >= READ_ALL_S - _EPSILON


def _judge_marks(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    rooms: tuple[GuardRoom, ...],
    unread_ways: Sequence[str],
) -> tuple[GuardRoom, ...]:
    """W66: the rooms (``_rooms_valves``) with the marks that count now
    (``core.small_rooms.follow_small_rooms``). ``state``: with the guard as it was before the
    step."""
    return follow_small_rooms(
        config.valve_guard,
        rooms,
        unread_ways=unread_ways,
        settled=_settled(state, inputs.now),
    )


def _rooms_valves(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, *, heating: bool
) -> tuple[tuple[GuardRoom, ...], dict[str, tuple[float, bool]]]:
    """The rooms' valves and relays (``ControlInputs.openings``), each with whether it asks, the way
    to it and whether VT has started it, for the guard and for the valves held open (W9); and when
    each room was last told to ask or not. Nothing with both options off."""
    option, now = config.valve_guard, inputs.now
    if not config.hold_last_valves and (option is None or not option.on):
        return (), {}
    settled = _settled(state, now)
    zones = {zone.zone_id: zone for zone in inputs.zones}
    ways = _mixed_ways(state, inputs, config, heating)
    asked: dict[str, tuple[float, bool]] = {}
    rooms: list[GuardRoom] = []
    for room in inputs.openings:
        way = RoomWay.OPEN if room.circuit is None else ways.get(room.circuit, RoomWay.OPEN)
        outside = room.room_id in config.outside_zones
        zone = None if outside else zones.get(room.room_id)
        asks, started = False, True  # outside the boiler: its valve counts, and it never asks
        if zone is not None:
            last = state.asked.get(room.room_id)
            if zone.started:
                last = (now, room_asks(zone))
            elif last is not None:
                last = (min(last[0], now), last[1])
                if now - last[0] > READ_ALL_S + _EPSILON:
                    # No reload any more: only a thermostat still there, set to heat, asks.
                    last = (last[0], zone.heating_enabled is True and not zone.central_off)
                    started = False
            if last is not None:  # told in this run, now or while VT reloads the room
                asks = last[1]
                asked[room.room_id] = last
            else:
                asks, started = room_asks(zone, settled=settled), False
        rooms.append(replace(room, asks=asks, way=way, started=started, outside=outside))
    return tuple(rooms), asked


def _mixed_ways(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, heating: bool
) -> dict[str, RoomWay]:
    """How the water gets to the rooms of each circuit whose mixing valve the plugin runs, by the
    water of the last step. Closed for safety; or closed as the circuit neither called nor was
    held: that valve opens once the boiler heats, but only where one of its rooms calls for the
    water now. With none, nothing would open it, and a start counted on it would only be stopped
    again. While VT has started none of its rooms — after a restart — nothing tells who calls: a
    burn for the rooms that goes on (``heating``) then counts it as open (R6), until ``READ_ALL_S``
    after VT last told one of them, or after the guard's first step: a room with a dead device is
    never started."""
    if not config.mixing:
        return {}
    now = inputs.now
    groups = water_groups(config)
    by_id = {group.group_id: group for group in groups}
    rooms = _water_rooms(inputs, config)
    callers = water_callers(rooms, now, config.zone_max_age_s)
    held = held_groups(state.water, now)
    ways: dict[str, RoomWay] = {}
    for circuit in config.mixing:
        key = circuit_group(circuit.circuit_id)
        way = RoomWay.SHUT_SAFETY
        if circuit.circuit_id not in inputs.mixing_closed:
            own = group_rooms(by_id[key], groups, rooms)
            not_told = bool(own) and not any(zone.started for zone in own)
            told_at = [state.asked[zone.zone_id][0] for zone in own if zone.zone_id in state.asked]
            since = max(told_at, default=state.guard.started_at)
            waits = since is None or now - min(since, now) <= READ_ALL_S + _EPSILON
            if key in held or (heating and not_told and waits):
                way = RoomWay.OPEN
            elif any(zone.zone_id in callers for zone in own):
                way = RoomWay.SHUT_IDLE
        ways[circuit.circuit_id] = way
    return ways


def _told_of_holds(
    state: ControlState, decision: ControlDecision, calls: _Calls, recognition: bool
) -> tuple[HeldReason | None, bool | None]:
    """What holds the rooms' heat back (``ControlDecision.held``) and whether VT's call would heat
    them now (``may_start``), after the step (``state``, ``decision``). In the recognition period
    the cut-off holds nothing that goes on, and nothing starts: what is kept decides. The pause
    (W4) comes before the others; in its last moments (R13) ``held`` is what they say, and
    ``may_start`` stays false. Held valves alone (W9, R40) come last, told from their first step,
    also while the hold of VT's "off" still heats."""
    if decision.mode in _NOT_SETTING:
        return None, None
    if decision.mode is ControlMode.BOILER_FAULT:
        return None, False
    guard_stops = calls.guard in GUARD_STOPS
    command = decision.command
    kept = recognition and ((command is not None and command.ch_enable) or state.heats_rooms)
    held = None
    if calls.pause_told:
        held = HeldReason.LEAST_PAUSE
    elif guard_stops:
        held = HeldReason(_GUARD_REASON[calls.guard].value)
    elif calls.cutoff and not kept:
        held = HeldReason.OUTDOOR_CUTOFF
    elif calls.only_held:
        held = HeldReason.ONLY_HELD_VALVES
    if recognition:
        return held, kept and not guard_stops
    if calls.only_held:
        return held, False
    # No room known: nothing can ask, whatever VT's helper shows (decision 3).
    vt_on = replace(calls.demand, wanted=True if calls.demand.fresh_zones > 0 else None)
    may_start, _reason = _want_heat(replace(calls, demand=vt_on, passing=False, circuits=False))
    return held, may_start


def _decide(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, calls: _Calls
) -> tuple[ControlState, ControlDecision]:
    """Whether control may decide at all — switched off, a latch, the blockers, the boiler
    link, the read-back, in that order — then a boiler fault, the recognition period and
    decision 3's end state, then the heating decision (the table in
    ``tests/core/test_controller.py`` pins the order, P-115). ``config``: while the guard of open
    valves holds, with the circuits that pass it alone."""
    stopped = _stopped(state, inputs)
    if stopped is not None:
        return stopped
    waiting = _waiting_for_data(state, inputs)
    if waiting is not None:
        return waiting
    now = inputs.now
    recognition = in_recognition(state.zones)
    if inputs.boiler_fault:
        # Boiler protection (Y1): the usual "off" while the boiler reports its own fault; no
        # hand-back, no latch.
        if recognition:
            held = _held(state, inputs)
            off = None if held is None else replace(held, ch_enable=False)
            return _keep(state, now, off, because=Reason.BOILER_FAULT)
        return _heating_decision(state, inputs, config, calls, fault=True)
    nothing_new = _nothing_new(state, inputs, config, calls, recognition)
    if nothing_new is not None:
        return nothing_new
    return _heating_decision(state, inputs, config, calls)


def _stopped(
    state: ControlState, inputs: ControlInputs
) -> tuple[ControlState, ControlDecision] | None:
    """Switched off; a latch, or an alarm set to hand back — before the blockers (P-48); the
    blockers, but for Home Assistant starting or VT's settings not known yet alone while a command
    is kept or restored. ``None`` where none of them stops control."""
    if not inputs.enabled:
        return _release(state, ControlMode.DISABLED, Reason.CONTROL_OFF)
    if state.latched or inputs.hand_back_alarms:
        # An alarm set to hand back latches whatever the blockers show.
        latched_by = state.latched_by if state.latched else tuple(inputs.hand_back_alarms)
        state = replace(state, latched=True, latched_by=latched_by)
        return _release(state, ControlMode.HANDED_BACK, Reason.ALARM_HAND_BACK)
    # Home Assistant starting, or VT's settings not known yet, alone does not stop a command
    # kept or restored meanwhile.
    held = state.command if state.controlling else inputs.restored_command
    keeps = in_recognition(state.zones) and held is not None
    if inputs.blockers and not (keeps and set(inputs.blockers) <= KEPT_IN_RECOGNITION):
        return _release(state, ControlMode.NOT_ALLOWED, Reason.PRECONDITION)
    return None


def _waiting_for_data(
    state: ControlState, inputs: ControlInputs
) -> tuple[ControlState, ControlDecision] | None:
    """The boiler link lost while controlling hands back; a stale link, or a read-back unknown
    before the take, writes nothing yet. ``None`` with fresh data."""
    if state.link.lost and state.controlling:
        # Stale for five minutes within ten, a flapping link included (P-08): hand back once;
        # control resumes by itself once the link has been fresh for a minute.
        return _release(state, ControlMode.HANDED_BACK, Reason.BOILER_LINK_STALE)
    if state.link.lost or not inputs.boiler_link:
        # Nothing is written without fresh data. A stale step short of a loss keeps control: the
        # next fresh step writes at once.
        reasons = (Reason.BOILER_LINK_STALE,)
        # Once handed back for a lost link, that stays what is shown until the link is back; a
        # link lost when control is switched on shows it at once (decision 7, Y1): control does
        # not start writing until the link has been fresh for a minute.
        handed_back = state.link.lost or state.mode is ControlMode.HANDED_BACK
        mode = (
            ControlMode.HANDED_BACK
            if not state.controlling and handed_back
            else ControlMode.WAITING_DATA
        )
        waiting = replace(state, mode=mode, reasons=reasons, decided_at=None)
        return waiting, ControlDecision(mode, None, reasons=reasons)
    if not state.controlling and not inputs.read_back_known:
        # A boiler taken now could never be seen handed back: nothing is written yet (P-21).
        reasons = (Reason.READ_BACK_UNKNOWN,)
        waiting = replace(state, mode=ControlMode.WAITING_DATA, reasons=reasons, decided_at=None)
        return waiting, ControlDecision(ControlMode.WAITING_DATA, None, reasons=reasons)
    return None


def _held(state: ControlState, inputs: ControlInputs) -> BoilerCommand | None:
    """The command held: this session's, else the one restored — which waits for its write
    target."""
    if state.controlling:
        return state.command
    return inputs.restored_command if inputs.target_ready else None


def _nothing_new(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    calls: _Calls,
    recognition: bool,
) -> tuple[ControlState, ControlDecision] | None:
    """The recognition period keeps what is held and decides nothing new, but for the guard of
    open valves (``_keep_under_guard``); a restored command
    still waiting for its write target when it ends gives way this step; and nothing that can ask
    for heat hands the boiler to a working thermostat (decision 3). ``None``: the heating
    decision follows."""
    now, demand = inputs.now, calls.demand
    if recognition:
        heated = _heated_rooms(state, inputs, config)
        return _keep_under_guard(state, now, _held(state, inputs), calls, heated)
    if inputs.restored_command is not None and not state.controlling and not inputs.target_ready:
        # The recognition period ended while the restored command still waited for its write
        # target: nothing new this step — the owed hand-back goes first; the next step
        # decides. (Everything there, control simply decides anew.)
        return _keep(state, now, None)
    if demand.wanted is None and config.working_thermostat:
        # Nothing can ask for heat: the working thermostat takes the boiler — no latch.
        return _release(state, ControlMode.HANDED_BACK, _unknown(demand))
    return None


def _keep_under_guard(
    state: ControlState,
    now: float,
    held: BoilerCommand | None,
    calls: _Calls,
    heated: bool,
) -> tuple[ControlState, ControlDecision]:
    """The recognition period with the guard of open valves (W61): a "heat" kept goes on until the
    valves are too closed or locked — one that was for a circuit that passes alone, until the guard
    holds at all —, and beyond only for a circuit that passes, while it asks, or after a restart
    until that can be read (``_circuit_awaited``). Then it is "off", as for a fault, and stays off
    to the period's end. The guard is named where it turned a "heat" off, and else as in the heating
    decision (``_heat_wanted``). ``heated``: what is kept heated the rooms (``_heated_rooms``).

    In a pause (W4) what is kept is an "off", which starts nothing; the pause is named, before the
    guard, where heat is asked for or a hold was named before — but for a lock nobody else calls
    beside, which names itself (R17)."""
    if held is not None and calls.pausing:
        named_before = not _HOLD_REASONS.isdisjoint(state.reasons)
        if _heat_called(calls) or (named_before and calls.guard is not GuardStatus.LOCKED):
            return _keep(state, now, held, because=Reason.LEAST_PAUSE)
    passing_only = held is not None and held.ch_enable and not heated
    stops = calls.guard in GUARD_STOPS or (passing_only and calls.guard is GuardStatus.OPENING)
    if held is None or not stops:
        return _keep(state, now, held, heated=heated)
    if held.ch_enable and calls.passing:
        return _keep(state, now, held, because=Reason.CIRCUIT_ASKS)
    if held.ch_enable and calls.awaited:
        unread = Reason.CIRCUIT_REQUEST_UNKNOWN if calls.unknown else Reason.CIRCUIT_ASKS
        return _keep(state, now, held, because=unread)
    because = _GUARD_REASON[calls.guard]
    turned_off = (
        held.ch_enable
        or heated
        or not _HOLD_REASONS.isdisjoint(state.reasons)
        or _heat_wanted(calls)
    )
    return _keep(
        state, now, replace(held, ch_enable=False), because=because if turned_off else None
    )


def _keep(
    state: ControlState,
    now: float,
    held: BoilerCommand | None,
    *,
    heated: bool = False,
    because: Reason | None = None,
) -> tuple[ControlState, ControlDecision]:
    """The recognition period: nothing new is decided. The command held before goes on, with
    its keep-alives; without one nothing is written. ``heated``: it heated the rooms.
    ``because``: what comes before that, the rooms' heat ended by it — the boiler's own fault (Y1)
    and the guard of open valves (W61), the command given as "off", or a circuit that passes the
    guard, for which alone "heat" goes on."""
    fault = because is Reason.BOILER_FAULT
    reasons: tuple[Reason, ...] = (Reason.ZONES_RECOGNITION,)
    if because is not None:
        reasons = (*reasons, because)
    if held is None:
        waiting = replace(state, mode=ControlMode.WAITING_DATA, reasons=reasons, decided_at=None)
        return waiting, ControlDecision(ControlMode.WAITING_DATA, None, reasons=reasons)
    mode = ControlMode.HEATING if held.ch_enable else ControlMode.IDLE
    if fault:
        mode = ControlMode.BOILER_FAULT
    target = state.target if state.controlling else held.setpoint
    kept = replace(
        state,
        mode=mode,
        controlling=True,
        command=held,
        target=target,
        reasons=reasons,
        last_step_at=now,
        heats_rooms=because is None and heated,
    )
    return kept, ControlDecision(mode, held, reasons=reasons, target=target)


def _water_due(state: ControlState, now: float, config: ControlConfig, lowest_now: bool) -> bool:
    """Whether the water temperature is decided anew this step: nothing decided yet, the
    decision interval passed — or the wall clock set back (C9) — or (``lowest_now``) nothing
    asking for heat without an outdoor temperature, which takes the lowest water temperature at
    once, never a fallback decided before (decision 3)."""
    decided_at = state.decided_at
    return (
        decided_at is None
        or state.command is None
        or state.target is None
        or state.upper is None
        or decided_at > now
        or now - decided_at >= config.decision_interval_s
        or lowest_now
    )


def _heating_mode(fault: bool, want_heat: bool, outdoor_unknown: bool) -> ControlMode:
    """A boiler fault before heating; FALLBACK only while heating is wanted without an outdoor
    temperature (P-47)."""
    if fault:
        return ControlMode.BOILER_FAULT
    if want_heat:
        return ControlMode.FALLBACK if outdoor_unknown else ControlMode.HEATING
    return ControlMode.IDLE


def _heating_decision(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    calls: _Calls,
    *,
    fault: bool = False,
) -> tuple[ControlState, ControlDecision]:
    """Heating on or off at every step, and the water temperature every decision interval.
    ``fault``: the boiler reports its own fault that stops it — heating off, the water decided as
    usual (Y1)."""
    if config.on_off:
        return _on_off_decision(state, inputs, config, calls, fault=fault)
    demand = calls.demand
    now = inputs.now
    outdoor = state.outdoor
    # Only time under a command of the plugin's counts.
    step_s = (
        0.0
        if state.last_step_at is None or state.command is None
        else max(0.0, now - state.last_step_at)
    )
    # A step counts a minute at most: a wall clock jumping forward must not count an hour of
    # heat flow or of fall, which would move the comfort correction past its rate at once.
    counted_s = min(MAX_STEP_S, step_s)
    asks = _circuits(inputs, config)
    for_water = _circuits_for_water(inputs, config)  # but for the rooms marked outside (R1)
    want_heat, heat_reason = _want_heat(calls, fault)
    waiting = _vt_waits(inputs, want_heat, heat_reason)
    # Decision 3's "off": every zone unknown, or VT's decision unknown, and no working thermostat
    # to hand the boiler to — nothing asks for heat.
    nobody_asks = demand.wanted is None and not asks.asking
    dhw = inputs.dhw is True
    # "Heat flows" (S-24): the flame burning without hot water; the flame unknown, heating
    # commanded without hot water.
    flows = (inputs.flame if inputs.flame is not None else want_heat) and not dhw
    state = replace(
        state,
        heat_s=state.heat_s + (counted_s if flows else 0.0),
        water_s=state.water_s + counted_s,
        last_step_at=now,
    )

    prior_target, prior_upper = state.target, state.upper
    lowest_now = nobody_asks and outdoor.effective is None
    if outdoor.effective is not None:
        curve_value = config.curve.flow(outdoor.effective)
    elif nobody_asks:
        curve_value = config.limits.hard_min  # the fallback serves only with zones known
    else:
        curve_value = fallback_setpoint(config)
    # W32: whose water it is now — the main curve's rooms, the groups with their own.
    chosen = _choose_water(
        state, inputs, config, for_water, curve_value + state.correction, waits_at_main=lowest_now
    )
    capped = tuple(sorted(inputs.mixing_capped.items()))
    followed = (chosen.claiming, chosen.groups, capped)
    # I28.4's second stage: a valve that does not close caps the boiler's water at its maximum. R4.1
    # and R4.5 of W32: so does the highest water of whoever gets the boiler's water unmixed,
    # whoever calls — the settings' own cap holds it already, and here again for a floor's sake.
    circuit_max = _lowest(
        config.circuit_max,
        direct_cap(config.own_water),
        *(maximum for _cid, maximum in capped),
    )
    # A circuit's need changing — one starting or ending to ask — is decided at once (I8, F3);
    # so is a group starting or ending to claim the water, or another one setting it, and the
    # start after a pause (W32); and a group joining, also one whose hold ran already (W55) — but
    # beside a mixing valve that one, whose need the target holds already, changes nothing here:
    # it may yet be left to the ramp (W58).
    circuit_need = _highest(for_water.floor, chosen.exact)
    changed = (
        circuit_need != state.circuit_need
        or followed != state.water_followed
        or chosen.joining is not None
    )
    if changed or chosen.after_pause or _water_due(state, now, config, lowest_now):
        water: list[Reason] = [_OUTDOOR_REASON[outdoor.source]]
        upper = limit_flow(1e6, config.limits, circuit_max, config.boiler_max).value
        # The circuits' needs together — those run by other automation and asking, the groups with
        # water of their own that claim it.
        floor = _highest(for_water.floor, chosen.need)
        # An upper cap — the hard maximum, the circuit's, the boiler's — or a clip holds the
        # setpoint: a rise could not show, so it is not learned (S-25). With only such groups
        # setting the water, the curve sets nothing: the correction neither rises nor trims.
        held = (
            inputs.clipped or curve_value + state.correction >= upper - _EPSILON or not chosen.main
        )
        # I13.3: a lower limit — the lowest water temperature, a circuit's need — already holds
        # the setpoint: a deeper trim could not show either.
        lower = config.limits.hard_min
        if floor is not None:
            lower = max(lower, floor)
        floored = curve_value + state.correction <= lower + _EPSILON or not chosen.main
        correction, rises, trims, baseline = _correction(state, inputs, config, held, floored)
        top = correction >= config.correction_max_k or (
            config.comfort_correction and _day_spent(rises) and bool(_short_zones(inputs, config))
        )
        state = replace(
            state,
            heat_s=0.0,
            water_s=0.0,
            rises=rises,
            trims=trims,
            starts_baseline=baseline,
            # W32: "the curve is too low" counts the hours of the main curve's water alone.
            correction_limit_s=_limit_time(state, top, held or not _main_gave(state, config)),
            correction_at_top=top,
        )
        requested = curve_value + correction
        # Told, and followed until the next decision, with the correction as it is now.
        chosen = _choose_water(
            state, inputs, config, for_water, requested, waits_at_main=lowest_now
        )
        followed = (chosen.claiming, chosen.groups, capped)
        state = replace(state, circuit_need=circuit_need, water_followed=followed)
        if not chosen.main:
            assert chosen.need is not None  # the groups' own, where the main curve is out
            water.append(Reason.MIXING_ONLY)
            requested = chosen.need  # their water plus their excess, no correction
        elif correction != 0.0:
            water.append(Reason.COMFORT_CORRECTION)
        limited = limit_flow(requested, config.limits, circuit_max, config.boiler_max, floor)
        water.extend(_LIMIT_REASON[code] for code in limited.applied)
        target: float = limited.value
        water_reasons, decided_at = tuple(water), now
    else:
        assert prior_target is not None
        assert prior_upper is not None
        assert state.decided_at is not None
        target, upper, correction = prior_target, prior_upper, state.correction
        water_reasons, decided_at = state.water_reasons, state.decided_at
    previous = state.command.setpoint if state.command is not None else None
    if chosen.after_pause:
        previous = None  # R5.3: the first setpoint after a pause starts at the target
    if chosen.calling and not fault:
        # Only where a group that claims the water calls now, or the boiler heats for a circuit
        # run by other automation without a group: with neither the house still pauses, and beside
        # a mere hold — of a call in the recognition period, when nothing was decided — the start
        # is still to come: the next call is it.
        state = replace(state, water=started(state.water))
    state = _remember_joined(state, inputs, config, chosen.called)
    cap = install_cap(config.limits, circuit_max, config.boiler_max)
    falling = _falls(state, chosen.held, previous, target)
    own_rate = falling and config.fall_k_per_min is not None
    rate = config.fall_k_per_min if own_rate else config.ramp_k_per_min
    # A step counts a minute at most here too: a clock jumping forward is no hour of ramp (PB-28).
    setpoint, ramping = _ramp(previous, target, cap, counted_s, rate)
    step: WaterStep | None = None
    if rate is not None:
        at_once, step = _step_up(previous, target, cap, chosen, inputs.flow)
        if at_once is not None:
            setpoint, ramping = at_once, True
    state = replace(state, water_needs=chosen.held, water_falling=falling and setpoint > target)

    mode = _heating_mode(fault, want_heat, outdoor.effective is None)
    reasons = (*water_reasons[:1], heat_reason, *water_reasons[1:])
    if calls.unknown:
        reasons = (*reasons, Reason.CIRCUIT_REQUEST_UNKNOWN)
    if waiting:
        reasons = (*reasons, Reason.ACTIVATION_DELAY)
    if ramping:
        reasons = (*reasons, Reason.RAMP)
    state, first_heats, second = _second_circuit(state, config, chosen, asks, want_heat)
    command = BoilerCommand(first_heats, setpoint)
    new_state = replace(
        state,
        mode=mode,
        controlling=True,
        command=command,
        target=target,
        upper=upper,
        reasons=reasons,
        water_reasons=water_reasons,
        decided_at=decided_at,
        correction=correction,
        heats_rooms=_heats_rooms(calls, fault),
    )
    return new_state, ControlDecision(
        mode,
        command,
        reasons=reasons,
        target=target,
        effective_outdoor=outdoor.effective,
        correction_at_limit=new_state.correction_limit_s >= CORRECTION_LIMIT_S,
        short_zones=_short_zones(inputs, config),
        most_short=_most_short(inputs, config),
        water_source=chosen.source,
        second=second,
        step=step,
    )


def _on_off_decision(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    calls: _Calls,
    *,
    fault: bool = False,
) -> tuple[ControlState, ControlDecision]:
    """On/off control through a relay (class 3, X8, R5): heating on or off at every step, from
    VT's decision — the same rules as the water-temperature path, without a water temperature:
    the boiler sets its own.
    Modes HEATING and IDLE, and BOILER_FAULT with the relay off while the boiler reports its own
    fault (Y1); never FALLBACK, as no outdoor temperature is needed."""
    now = inputs.now
    want_heat, heat_reason = _want_heat(calls, fault)
    waiting = _vt_waits(inputs, want_heat, heat_reason)
    reasons: tuple[Reason, ...] = (
        (heat_reason, Reason.ACTIVATION_DELAY) if waiting else (heat_reason,)
    )
    if calls.unknown:
        reasons = (*reasons, Reason.CIRCUIT_REQUEST_UNKNOWN)
    mode = ControlMode.HEATING if want_heat else ControlMode.IDLE
    if fault:
        mode = ControlMode.BOILER_FAULT
    command = BoilerCommand(want_heat, None)
    new_state = replace(
        state,
        mode=mode,
        controlling=True,
        command=command,
        target=None,
        upper=None,
        reasons=reasons,
        water_reasons=(),
        decided_at=now,
        correction=0.0,
        last_step_at=now,
        heats_rooms=_heats_rooms(calls, fault),
    )
    return new_state, ControlDecision(
        mode,
        command,
        reasons=reasons,
        effective_outdoor=state.outdoor.effective,
    )


def stopped_by_central_mode(zones: Sequence[ZoneState]) -> bool:
    """Whether VT holds every room it has started off by its central mode — "Stopped" —, at
    least one: off, and for that reason (``ZoneState.central_off``). A room still let heat, off
    for another reason or not started does not count; with one room still heating, VT's "off"
    may be a TPI cycle's boundary."""
    started = [z for z in zones if z.started]
    return bool(started) and all(z.central_off and z.heating_enabled is False for z in started)


def follow_vt(state: ControlState, inputs: ControlInputs, stopped: bool = False) -> VtFollowed:
    """VT's decision as this step applies it (I12.23, I23).

    - "On" and "not known" apply at once and end every hold; nothing is held where the last step
      did not heat — control off, handed back, idle, the boiler's fault —, nor where VT holds
      every room off by its central mode (``stopped``, ``stopped_by_central_mode``): VT's
      "Stopped" is no TPI cycle's boundary, so its "off" applies at once, a hold running ended
      (the owner's decision of 2026-12-07, after J4 asked). ``stopped`` is also given while the
      outdoor cut-off (W33) or the guard of open valves (W61) holds: its holds end, and none
      starts, as at "Stopped". With the guard on, a step that heated only for a circuit that passes
      it did not heat here: heat for a tank is no burn of the rooms' to go on.
    - **Through VT's activation delay** (I23): an "off" while VT says it waits its delay
      (``ControlInputs.vt_delay``) stands as "on" where the last step heated — the heating
      decision's "on", a hold, or the recognition period's kept command — until the wait has
      lasted VT's delay as configured (at most ``VT_DELAY_MAX_S``) and ``VT_DELAY_MARGIN_S``,
      from VT's announcement, else from the first step that saw it. This comes first: the hold
      of "off" below ends only into it, never into an "off" while VT already waits.
    - **VT's "off"** (I12.23): an "off" while the last step applied "on" and heated stands as
      "on" until it has held the hold in force (``ControlInputs.vt_off_hold_s``, I26.2) from its
      start — kept through the wait's hold, so once that is over the "off" applies with its usual
      hold. Its "on" says so (``off_held``): the reason ``vt_off_held`` (W46).
    - **Only while heat flows** (I26.1): both holds need the flame burning without hot water at
      this step (``_flows``); the flame off or hot water on ends them here, and the last step no
      longer heated, so none starts again. The flame not known leaves them to time.

    A start later than the step (the clock set back, C9) counts from that step."""
    vt_heat, now = inputs.vt_heat, inputs.now
    waits = inputs.vt_delay and vt_heat is False
    wait_since = _wait_since(state, inputs) if waits else None
    heated = state.mode in (ControlMode.HEATING, ControlMode.FALLBACK)
    if state.guard.status not in _GUARD_OFF:
        heated = heated and state.heats_rooms
    if vt_heat is not False or not heated or stopped or not _flows(inputs):
        return VtFollowed(vt_heat, wait_since=wait_since)
    off_since = clock_start(state.vt_off_since, now)
    bound = _delay_bound(inputs.vt_delay_s)
    if wait_since is not None and bound is not None and now - wait_since < bound:
        return VtFollowed(True, off_since, wait_since, through_delay=True)
    if state.vt_heat_applied is True and now - off_since < hold_in_force(inputs.vt_off_hold_s):
        return VtFollowed(True, off_since, wait_since, off_held=True)
    return VtFollowed(False, wait_since=wait_since)


def _flows(inputs: ControlInputs) -> bool:
    """I26.1: heat flows for the holds of ``follow_vt`` — "heat flows" (S-24) as the step reads
    it, the last step having heated: the flame burning without hot water; the flame not known,
    no hot water. Hot water not known counts as none, as for the step."""
    flame = inputs.flame if inputs.flame is not None else True
    return flame is True and inputs.dhw is not True


def _kept_heat(state: ControlState) -> bool:
    """The last step was the recognition period keeping a heating command (``_keep``): not one
    kept as "off" for the boiler's fault, nor "off" kept, nor nothing held."""
    return state.mode is ControlMode.HEATING and state.reasons == (Reason.ZONES_RECOGNITION,)


def _wait_since(state: ControlState, inputs: ControlInputs) -> float:
    """Since when VT's wait running now began (I23): VT's announcement, else the first step that
    saw it. An announcement later than now — the clock set back (C9) — or no finite moment
    counts as none; a start later than now counts from now, so the clock set back never holds
    longer than the bound from the step that found it."""
    at = inputs.vt_delay_at
    if at is None or not math.isfinite(at) or at > inputs.now:
        at = state.vt_wait_since
    return clock_start(at, inputs.now)


def _delay_bound(delay_s: float | None) -> float | None:
    """How long the hold through VT's wait lasts at most (I23): VT's delay as configured, at most
    ``VT_DELAY_MAX_S``, and ``VT_DELAY_MARGIN_S``; ``None`` — nothing held — where the delay is
    not known, 0 or no finite positive number."""
    if delay_s is None or not math.isfinite(delay_s) or delay_s <= 0:
        return None
    return min(delay_s, VT_DELAY_MAX_S) + VT_DELAY_MARGIN_S


def _vt_delays(inputs: ControlInputs) -> bool:
    """VT's central boiler waits its activation delay now, its helper still off."""
    return inputs.vt_delay and inputs.vt_heat is False


def _vt_waits(inputs: ControlInputs, want_heat: bool, reason: Reason) -> bool:
    """VT's central boiler waits its activation delay while heating is off for it: the reason
    ``activation_delay`` beside "off" (I12). Heating on — a circuit asking, or held through the
    wait (I23) — shows no wait; nor does a hold of the plugin's own, named by ``reason``: no heat
    would come once the wait is over (R18)."""
    return _vt_delays(inputs) and not want_heat and reason not in _HOLD_REASONS


def _want_heat(calls: _Calls, fault: bool = False) -> tuple[bool, Reason]:
    """Whether to heat now and why, for both paths: the one place of the order of the plan's "Who
    wins" (``docs/en/development/plans/plan-w61-enough-flow.md``), its rows by number.

    - 3: never while the boiler reports its own fault that stops it (Y1).
    - 6: nor before the least pause after heating is over, whoever asks (W4).
    - 7: a circuit run by other automation that passes the guard (R8), through 8 and 9.
    - 8: the guard of open valves holds everything else off (W61).
    - 9: the outdoor cut-off holds VT's call off, its frost calls included (W33); a circuit that
      asks heats on top of it, as it may feed a tank.
    - 10 to 14: VT's decision (I12) — VT's central mode and its frost protection act on the zones
      themselves —, which says where its "on" is the hold through its activation delay (I23) or
      that of its "off" (I12.23, W46); else a circuit that asks (I8, decision F3); else nothing asks
      (decision 3). VT's call for valves the plugin holds open alone is no call: it ends here, with
      a reason of its own (R40).

    R18: a hold shows its own reason only where it holds a call back; else the reason is the one
    without it. The guard's lock is always named."""
    demand = calls.demand
    if fault:  # 3
        return False, Reason.BOILER_FAULT
    if calls.pausing:  # 6
        if _heat_called(calls):
            return False, Reason.LEAST_PAUSE
        locked = calls.guard is GuardStatus.LOCKED
        return False, Reason.VALVES_NOT_KNOWN if locked else _nobody_calls(demand)
    if calls.passing:  # 7
        return True, Reason.CIRCUIT_ASKS
    guard_reason = _GUARD_REASON.get(calls.guard)
    if guard_reason is not None:  # 8
        return False, guard_reason if _heat_wanted(calls) else _nobody_calls(demand)
    if calls.cutoff and not calls.circuits:  # 9
        return False, Reason.OUTDOOR_CUTOFF if calls.vt_would_call else _nobody_calls(demand)
    if demand.wanted and not calls.cutoff:  # 10 to 12
        if calls.delay_held:
            return True, Reason.ACTIVATION_DELAY_HELD
        return True, Reason.VT_OFF_HELD if calls.off_held else Reason.DEMAND
    if calls.circuits:  # 13
        return True, Reason.CIRCUIT_ASKS
    if calls.only_held and calls.vt_would_call:  # 14
        return False, Reason.ONLY_HELD_VALVES
    return False, _nobody_calls(demand)


def _heats_rooms(calls: _Calls, fault: bool) -> bool:
    """Whether this step heats, but for a circuit that passes the guard (R8): its heat is no burn of
    the rooms', which the guard would let go on below the sum it takes to start one (R6)."""
    heats, _reason = _want_heat(replace(calls, passing=False), fault)
    return heats


def _heat_called(calls: _Calls) -> bool:
    """Whether anyone calls for heat that the least pause keeps back (W4): VT would, or waits its
    activation delay, so its own threshold is reached; or a circuit asks, one with its own way or
    one that heats on top of the cut-off too."""
    return calls.vt_would_call or calls.vt_waits or calls.passing or calls.circuits


def _heat_wanted(calls: _Calls) -> bool:
    """R18: whether anyone wants heat that a hold of the plugin's keeps back, or would: always
    where the guard is locked, else VT's call or a circuit that asks; in the least pause whoever
    it keeps waiting (``_heat_called``). The guard's reason is shown only then. A circuit beside
    the outdoor cut-off alone does not count: it heats on top of it."""
    if calls.pausing and _heat_called(calls):
        return True
    on_top = calls.cutoff and calls.guard not in _GUARD_REASON
    return (
        calls.guard is GuardStatus.LOCKED or calls.vt_would_call or (calls.circuits and not on_top)
    )


def _kept_waiting(calls: _Calls) -> bool:
    """``ControlDecision.heat_wanted``: as ``_heat_wanted``, but VT's call for valves the plugin
    holds open alone is nobody's wish for heat (R40)."""
    return _heat_wanted(replace(calls, vt_would_call=False) if calls.only_held else calls)


def _nobody_calls(demand: Demand) -> Reason:
    """VT's own reason for no heat: its decision or every room unknown, else nobody calls."""
    return _unknown(demand) if demand.wanted is None else Reason.NO_DEMAND


def _unknown(demand: Demand) -> Reason:
    """Why nothing can ask for heat: no zone known, or the zones known and VT's decision not."""
    return Reason.VT_DECISION_UNKNOWN if demand.fresh_zones > 0 else Reason.ZONES_UNKNOWN


def _circuits(inputs: ControlInputs, config: ControlConfig) -> CircuitsAsking:
    """The circuits run by other automation that ask now (I8, decision F3): their entity on,
    or one of their known zones wanting heat. A zone split between circuits by its devices asks
    through each of them (I8.8b): ``vtherm_api`` does not tell which of its devices VT has on
    (I12.7), so the warmer side stands."""
    return circuits_asking(
        config.other_automation,
        inputs.circuit_requests,
        inputs.circuit_needs,
        _wanting(inputs, config),
    )


def _circuits_for_water(inputs: ControlInputs, config: ControlConfig) -> CircuitsAsking:
    """R1: those of them whose need the boiler's water counts now. One asking only through a room
    marked outside the boiler on purpose is not among them: the boiler heats (``_circuits``), with
    the water the others get."""
    return circuits_asking(
        config.other_automation,
        inputs.circuit_requests,
        inputs.circuit_needs,
        _wanting(inputs, config) - config.outside_zones,
    )


def _lowest(*values: float | None) -> float | None:
    """The lowest of the values known; ``None`` without one."""
    known = [value for value in values if value is not None]
    return min(known) if known else None


def _highest(*values: float | None) -> float | None:
    """The highest of the values known; ``None`` without one."""
    known = [value for value in values if value is not None]
    return max(known) if known else None


def _wanting(inputs: ControlInputs, config: ControlConfig) -> set[str]:
    """The known rooms that call now (VT's decision per room)."""
    now = inputs.now
    return {
        z.zone_id
        for z in inputs.zones
        if z.is_known(now, config.zone_max_age_s) and zone_wants_heat(z)
    }


# --- W32: whose water the boiler gives, where anyone has water of their own --------------------


def circuit_group(circuit_id: str) -> str:
    """The group of a circuit with water of its own, or run by other automation: its id, but for
    one the settings named as the main curve's group (``CIRCUIT_NAMED_MAIN``)."""
    return CIRCUIT_NAMED_MAIN if circuit_id == MAIN_GROUP else circuit_id


def water_groups(config: ControlConfig) -> tuple[WaterGroup, ...]:
    """Those who share a water: the main curve's rooms — on any circuit without a group of its own,
    or on none —, then each mixed circuit, whose highest water is its maximum, then those the
    settings give water of their own (``ControlConfig.own_water``). A house whose only circuit is
    a group — every room its — has no main curve's group, but for its floor rooms the user left on
    the main curve: those alone are it."""
    mixed = tuple(
        WaterGroup(
            circuit_group(circuit.circuit_id),
            circuit.zones,
            WaterChoice.FIXED if circuit.target_mode is MixingTarget.FIXED else WaterChoice.CURVE,
            circuit.fixed,
            circuit.curve,
            Mixer.MOTOR,
            circuit.excess,
            circuit.maximum,
            rest=circuit.every_room,
        )
        for circuit in config.mixing
    )
    own = (*mixed, *config.own_water)
    rest = not any(group.rest for group in own)
    if not rest and not config.elsewhere_zones:
        return own
    return (WaterGroup(MAIN_GROUP, config.elsewhere_zones, rest=rest), *own)


def house_waters(config: ControlConfig) -> HouseWaters:
    """Whose water the house has, for what is judged from the past (``core.water_source``): its
    groups, or one water where no group has its own — on/off control sets no water at all."""
    if config.on_off or not _grouped(config):
        return ONE_WATER
    groups = water_groups(config)
    return HouseWaters(
        tuple(group.group_id for group in groups),
        tuple(group.zones for group in groups),
        next((group.group_id for group in groups if group.rest), None),
    )


def water_given(mode: ControlMode, source: WaterSource | None) -> tuple[str, ...] | None:
    """Whose water it is now, as the history keeps it (``History.water``): the groups that set it,
    the device's own while control does not hold the boiler, ``None`` where control does not say."""
    if mode in (ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK):
        return (DEVICE_WATER,)
    return None if source is None else source.groups


def _main_gave(state: ControlState, config: ControlConfig) -> bool:
    """Whether the water since the last decision was the main curve's; always in a house with one
    water."""
    return not house_waters(config).several or MAIN_GROUP in state.water_followed[1]


def _grouped(config: ControlConfig) -> bool:
    """Whether anyone has water other than the main curve's: only then do the groups choose."""
    return bool(config.mixing or config.own_water)


def _water_rooms(inputs: ControlInputs, config: ControlConfig) -> list[ZoneState]:
    """R1: the rooms the choice of the water looks at. One marked outside the boiler on purpose
    gets the water the others get and changes nothing of it, also where VT counts it."""
    return [zone for zone in inputs.zones if zone.zone_id not in config.outside_zones]


def _asking_groups(inputs: ControlInputs, config: ControlConfig) -> frozenset[str]:
    """The groups of the circuits run by other automation that ask for water now
    (``_circuits_for_water``): the boiler heats for them, so their water counts."""
    asking = _circuits_for_water(inputs, config).asking
    return frozenset(
        circuit_group(other.circuit_id)
        for other in config.other_automation
        if other.grouped and other.circuit_id in asking
    )


def _exact_needs(inputs: ControlInputs, config: ControlConfig) -> dict[str, float]:
    """The water each such circuit's own entity asks the boiler for, by group: exact, and only
    where it reads a number."""
    found: dict[str, float] = {}
    for other in config.other_automation:
        read = inputs.circuit_needs.get(other.circuit_id) if other.grouped else None
        if read is not None and math.isfinite(read):
            found[circuit_group(other.circuit_id)] = read
    return found


def _follow_water(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    *,
    stopped: bool,
) -> ControlState:
    """When each group last called, after this step. The boiler's fault ends every hold, whoever
    calls. "Stopped", the outdoor cut-off and the guard of open valves once too closed or locked
    (``stopped``) end those of VT's rooms; a circuit run by
    other automation that asks then goes on having its water, as the boiler goes on heating for it
    (``_want_heat``), but holds nothing once it stops asking. A group that neither calls nor is held
    is no longer remembered as having joined (W55); its last need stays until the next setpoint
    (``_falls``), but for a fault. Nothing where the main curve is the only water."""
    if not _grouped(config):
        return state
    if inputs.boiler_fault:
        return replace(
            state,
            water=WaterState(),
            water_joined=frozenset(),
            water_unread=frozenset(),
            water_needs={},
            water_falling=False,
        )
    before = state.water
    rooms = _water_rooms(inputs, config)
    callers = water_callers(rooms, inputs.now, config.zone_max_age_s)
    if stopped:
        before = WaterState(start_pending=before.start_pending)
        callers = frozenset()
    water = follow(
        before,
        water_groups(config),
        rooms,
        callers,
        inputs.now,
        asking=_asking_groups(inputs, config),
        closed={circuit_group(circuit_id) for circuit_id in inputs.mixing_closed},
    )
    still = held_groups(water, inputs.now)
    return replace(
        state,
        water=water,
        water_joined=state.water_joined & still,
        water_unread=state.water_unread & still,
    )


def _joins(state: ControlState, need: GroupNeed, read: Collection[str]) -> bool:
    """W55: the group claims the water and calls now, and the setpoint has not met this claim yet —
    or only without the need its circuit's entity gives now for the first time (``read``: the groups
    whose need reads a number)."""
    if not (need.claims and need.calling) or need.own_setpoint:
        return False
    key = need.group_id
    return key not in state.water_joined or (key in state.water_unread and key in read)


def _remember_joined(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, called: Collection[str]
) -> ControlState:
    """W55: the memory after a step that commands a setpoint. ``called``: the groups that call now,
    a valve closed for safety or not — a group only held is not added: its next call joins. The
    number a need entity gives counts only while its circuit asks: one that came during the hold is
    stepped to at the next call."""
    if not called:
        return state
    now = frozenset(called)
    others = {circuit_group(o.circuit_id) for o in config.other_automation if o.grouped}
    begun = (now - state.water_joined) & others
    read = now & _exact_needs(inputs, config).keys()
    return replace(
        state,
        water_joined=state.water_joined | now,
        water_unread=(state.water_unread | begun) - read,
    )


def _choose(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    main_water: float,
    closed: Collection[str],
) -> WaterDecision:
    """The groups' water now (``core.water.choose``). ``main_water``: the main curve's, with its
    correction; ``closed``: the mixed circuits whose valve is closed for safety."""
    rooms = _water_rooms(inputs, config)
    return choose(
        state.water,
        water_groups(config),
        rooms,
        water_callers(rooms, inputs.now, config.zone_max_age_s),
        main_water=main_water,
        outdoor=state.outdoor.effective,  # I28.2: the house's one, for every curve
        now=inputs.now,
        max_age=config.zone_max_age_s,
        needs=_exact_needs(inputs, config),
        asking=_asking_groups(inputs, config),
        closed={circuit_group(circuit_id) for circuit_id in closed},
    )


@dataclass(frozen=True, slots=True)
class _Chosen:
    """Whose water it is at this step. ``main``: the main curve is part of it — always where it is
    the only water; ``need``: the water the groups with their own need of the boiler, ``None``
    where they set none; ``exact``: the highest a claiming circuit's entity asks for, whose change
    is decided at once; ``claiming``: the groups that call or are held; ``calling``: one of them
    calls now, or a circuit run by other automation without a group asks; ``groups``: those told to
    set the water; ``after_pause``: the setpoint starts at its target (R5.3); ``second``: the
    circuit the boiler mixes itself — among ``claiming`` only where it needs of this water;
    ``called``: the groups that call, a valve closed for safety or not; ``held``: what those that
    call or are held need of the boiler's water, likewise; ``joining``: the highest need among the
    groups that join at this step (W55, ``_joins``) with no other circuit's mixing valve the plugin
    runs in the house, ``None`` without one; ``joining_valves``: the same among those beside such
    valves that can all follow (W58), the boiler's water still to be held against it
    (``_step_up``)."""

    main: bool = True
    need: float | None = None
    exact: float | None = None
    claiming: tuple[str, ...] = ()
    calling: bool = False
    after_pause: bool = False
    source: WaterSource | None = None
    second: GroupNeed | None = None
    called: tuple[str, ...] = ()
    held: Mapping[str, float] = field(default_factory=dict)
    joining: float | None = None
    joining_valves: float | None = None

    @property
    def groups(self) -> tuple[str, ...]:
        return () if self.source is None else self.source.groups


def _choose_water(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    asks: CircuitsAsking,
    main_water: float,
    *,
    waits_at_main: bool,
) -> _Chosen:
    """Whose water the boiler gives now, and what the groups with their own need of it; no limit
    applied. A circuit that chose the main curve takes it as the main curve's rooms do; what its
    entity asks for beyond it is a need. While no group claims the water, the main curve applies
    also where a circuit run by other automation without a group asks, as it did before W32, and
    where ``waits_at_main``: nothing can ask for heat and no outdoor temperature is known, so
    ``main_water`` is the lowest water, never a circuit's design point (decision 3). While such a
    circuit without a group asks, the house does not pause: its own need changes the water by the
    ramp, and a group that begins to call beside it joins as beside any other group (W55)."""
    if not _grouped(config):
        return _Chosen()
    decided = _choose(state, inputs, config, main_water, inputs.mixing_closed)
    claiming = {
        need.group_id: need.boiler
        for need in decided.needs
        if need.claims and not need.own_setpoint
    }
    mixed = {g.group_id for g in config.own_water if g.mixer is Mixer.BOILER}
    second = next((need for need in decided.needs if need.group_id in mixed), None)
    source = _with_other_circuits(decided, inputs, config, asks, main_water)
    read = _exact_needs(inputs, config)
    exact = max((v for k, v in read.items() if k in claiming), default=None)
    others = any(o.circuit_id in asks.asking for o in config.other_automation if not o.grouped)
    if claiming:
        on_main = {g.group_id for g in water_groups(config) if g.choice is WaterChoice.MAIN}
        main = not on_main.isdisjoint(claiming)
        own = (
            boiler
            for key, boiler in claiming.items()
            if key not in on_main or boiler > main_water + _EPSILON
        )
        need = max(own, default=None)
    else:
        main = waits_at_main or others or decided.value == main_water
        need = None if main else decided.value
    calling = others or any(
        group.claims and group.calling and not group.own_setpoint for group in decided.needs
    )
    after_pause = decided.after_pause and not others
    called = tuple(group.group_id for group in decided.needs if group.holds and group.calling)
    held = {n.group_id: n.boiler for n in decided.needs if n.holds and not n.own_setpoint}
    # W55, rule 8: in a house with another circuit whose mixing valve the plugin runs, a leap would
    # keep its mixed water too hot too long, where the valve does not follow in the same step (W58).
    # Whether that circuit calls, is held or neither: after its hold a valve run through its
    # controller's target stays open, and one run by position takes up to ``mixing.VALVE_RUN_S`` to
    # close.
    valves = {circuit_group(circuit.circuit_id) for circuit in config.mixing}
    ready = {circuit_group(circuit_id) for circuit_id in inputs.mixing_ready}
    joins = [n for n in decided.needs if _joins(state, n, read)]
    joining = max((n.boiler for n in joins if not valves - {n.group_id}), default=None)
    beside = (n.boiler for n in joins if valves - {n.group_id} and valves - {n.group_id} <= ready)
    joining_valves = max(beside, default=None)
    return _Chosen(
        main,
        need,
        exact,
        tuple(claiming),
        calling,
        after_pause,
        source,
        second,
        called=called,
        held=held,
        joining=joining,
        joining_valves=joining_valves,
    )


def _second_circuit(
    state: ControlState,
    config: ControlConfig,
    chosen: _Chosen,
    asks: CircuitsAsking,
    want_heat: bool,
) -> tuple[ControlState, bool, SecondNeed | None]:
    """R6.3: whether the first circuit heats, and what the second one — the one the boiler mixes
    itself — is to do. Whether the boiler heats is decided as ever (``want_heat``); the rooms only
    choose which circuit is enabled: whoever claims the water, and while nobody does the circuits
    enabled last. Where the second one's water is made of the first one's (EMS-ESP), the first
    always heats with the boiler. While the guard of open valves holds, a boiler that heats does so
    for a circuit that passes it alone: none of this one's rooms calls then (W61)."""
    need = chosen.second
    if need is None:
        return state, want_heat, None
    if want_heat and state.guard.holding:
        need = replace(need, calling=False, claims=False)
    first = bool(chosen.claiming or asks.asking)
    known = first or need.claims
    if want_heat and known and need.own_setpoint:
        state = replace(state, first_enabled=first)
    claims = need.claims if known else None
    second = SecondNeed(need.water, need.calling, claims, want_heat, config.boiler_max)
    return state, want_heat and (state.first_enabled or not need.own_setpoint), second


def _with_other_circuits(
    decided: WaterDecision,
    inputs: ControlInputs,
    config: ControlConfig,
    asks: CircuitsAsking,
    main_water: float,
) -> WaterSource:
    """R8: whose water it is with the circuits run by other automation that ask and are no group of
    ``core.water`` (I8; the user has not answered what their water is): one is named where its
    need is the highest, or where nothing else claims the water. Then the main curve applies too
    (``_choose_water``): where no need of theirs is above ``main_water``, or none is known, the
    water is the main curve's and its group is named with them. Only told: their need holds the
    water as before (``CircuitsAsking.floor``)."""
    source = decided.source
    needs: dict[OtherAutomation, float] = {}
    for other in config.other_automation:
        if other.circuit_id in asks.asking and not other.grouped:
            read = inputs.circuit_needs.get(other.circuit_id)
            need = other.needed if read is None else read
            needs[other] = -math.inf if need is None else need
    highest = max(needs.values(), default=-math.inf)
    nobody = source.basis is WaterBasis.NOBODY
    if not needs or (not nobody and highest < decided.value - _EPSILON):
        return source
    first = [other for other, need in needs.items() if need >= highest - _EPSILON]
    groups = tuple(circuit_group(other.circuit_id) for other in first)
    wanting = _wanting(inputs, config) - config.outside_zones  # never named (R1)
    rooms = {z for other in first for z in wanting if other.every_room or z in other.zones}
    if nobody:
        if highest <= main_water + _EPSILON:
            groups = (MAIN_GROUP, *groups)
    elif highest <= decided.value + _EPSILON:  # the same need: both are named
        groups = (*source.groups, *groups)
        if source.basis is WaterBasis.CALLING:
            rooms |= set(source.rooms)
    return WaterSource(
        WaterBasis.CALLING,
        groups,
        tuple(z.zone_id for z in inputs.zones if z.zone_id in rooms),
        source.unknown_rooms,
    )


def _mixing_needs(
    state: ControlState, inputs: ControlInputs, config: ControlConfig
) -> tuple[MixingNeed, ...]:
    """I28: each mixed circuit at this step — its target, whether it calls and counts as heating,
    its need. One closed for safety is told as heating too, its need left out."""
    if not config.mixing:
        return ()
    # The main curve's water plays no part in what the mixed circuits need.
    decided = _choose(state, inputs, config, main_water=0.0, closed=())
    found = {need.group_id: need for need in decided.needs}
    needs: list[MixingNeed] = []
    for circuit in config.mixing:
        own = found[circuit_group(circuit.circuit_id)]
        follows_outdoor = circuit.target_mode is MixingTarget.CURVE
        outdoor = state.outdoor.effective if follows_outdoor else None
        sets_water = own.claims and circuit.circuit_id not in inputs.mixing_closed
        needs.append(
            MixingNeed(
                circuit.circuit_id,
                circuit.target(outdoor),
                own.calling,
                own.claims,
                own.boiler if sets_water else None,
                outdoor,
            )
        )
    return tuple(needs)


SATISFIED = 0.7  # every zone below this opening is clearly satisfied
SHORT_K = 0.3  # a deficit this large counts as short of the setpoint
_EPSILON = 1e-9


def _saturated(zone: ZoneState) -> bool:
    return zone.fully_open  # one meaning, shared with the critical zone


def _on_main_curve(inputs: ControlInputs, config: ControlConfig) -> frozenset[str] | None:
    """The rooms that judge the main curve: those on the circuits it serves
    (``ControlConfig.curve_zones``, I8, F6; ``None``: every room) and, where the settings give
    anyone water of their own (W32), of them only the main curve's group's."""
    if not config.own_water:
        return config.curve_zones
    groups = water_groups(config)
    main = next((group for group in groups if group.group_id == MAIN_GROUP), None)
    if main is None:
        return frozenset()
    rooms = frozenset(zone.zone_id for zone in group_rooms(main, groups, inputs.zones))
    return rooms if config.curve_zones is None else rooms & config.curve_zones


def _counted(inputs: ControlInputs, config: ControlConfig) -> list[ZoneState]:
    """The zones the correction judges: heating enabled, and known. A window is VT's to act on
    (I8.1b): a zone it holds off or lowers for one no longer asks, nor looks short."""
    now = inputs.now
    curve = _on_main_curve(inputs, config)
    return [
        z
        for z in inputs.zones
        if z.heating_enabled is True
        and z.is_known(now, config.zone_max_age_s)
        and (curve is None or z.zone_id in curve)
    ]


def _judged(inputs: ControlInputs, config: ControlConfig) -> list[ZoneState]:
    """The counted zones whose room temperature may judge the curve (I12, decision 8): not one
    in VT's safety mode, with its thermometer unavailable, or without a measurement since the
    plugin started (``ZoneState.room_sensor_lost``, ``core.zones.room_trusted``). Such a room
    still counts for whether it calls and for the curve's room temperature, which reads
    setpoints."""
    return [z for z in _counted(inputs, config) if not z.room_sensor_lost]


def is_short(zone: ZoneState) -> bool:
    """Fully open and short of VT's setpoint by at least ``SHORT_K``, as read: a deficit of 0.3
    in readings of a tenth counts, whatever the rounding (``READING_TOLERANCE_K``, I16.1)."""
    deficit = zone.deficit
    return _saturated(zone) and deficit is not None and deficit >= SHORT_K - READING_TOLERANCE_K


def _short_zones(inputs: ControlInputs, config: ControlConfig) -> tuple[str, ...]:
    """The rooms fully open and short now (G11 B), of those whose temperature is trusted."""
    return tuple(z.zone_id for z in _judged(inputs, config) if is_short(z))


def _most_short(inputs: ControlInputs, config: ControlConfig) -> bool:
    """More than half of the rooms judged are short (G11, addition 3)."""
    judged = _judged(inputs, config)
    return 2 * sum(1 for z in judged if is_short(z)) > len(judged)


def _taking_heat(zone: ZoneState) -> bool:
    """The zone takes heat now: an opening above ``ZONE_OPEN`` or its device on (S-08) — one
    VT lowered (eco, away, frost) with its valve closed does not."""
    opening = zone.demand
    return zone.device_active is True or (opening is not None and opening > ZONE_OPEN)


def _outdoor_reading(inputs: ControlInputs) -> float | None:
    """The outdoor reading the curve takes now: the sensor's, else the weather entity's."""
    return inputs.outdoor_sensor if inputs.outdoor_sensor is not None else inputs.outdoor_weather


type Moves = tuple[tuple[float, float], ...]  # the correction's rises or trims: (time, K)


def trim_limit(correction_max_k: float) -> float:
    """How far below the curve the correction may trim (I13.3): ``TRIM_MAX_K``, and never more
    than the user's limit above it."""
    return min(TRIM_MAX_K, correction_max_k)


def _within_day(moves: Moves, now: float) -> Moves:
    """The moves within the last day — a clock set back keeps those a day ahead at most."""
    return tuple((t, k) for t, k in moves if abs(now - t) < DAY)


def _follow_rooms(
    state: ControlState, inputs: ControlInputs, config: ControlConfig
) -> dict[str, RoomPace]:
    """Each room's pace after this step (I13.3): short now — a room the correction judges, its
    temperature trusted, fully open and short — or not; its readings and setpoint."""
    judged = {z.zone_id for z in _judged(inputs, config)}
    return {
        z.zone_id: follow_room(
            state.rooms.get(z.zone_id, RoomPace()),
            inputs.now,
            z.zone_id in judged and is_short(z),
            z.temperature,
            z.target,
        )
        for z in inputs.zones
    }


@dataclass(frozen=True, slots=True)
class _Found:
    """What a water decision finds for the comfort correction."""

    known: list[ZoneState]  # the rooms it judges: heating enabled, known, of the curve's circuit
    judged: list[ZoneState]  # those whose temperature is trusted
    short: bool  # a room fully open and short now
    rose: bool  # rule 3: the starts rose since the correction left 0
    may_move: bool  # rules 3 and 5 let it move away from 0
    rise_s: float  # heat flow per kelvin of rise (I13.3)


def _correction(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, held: bool, floored: bool
) -> tuple[float, Moves, Moves, StartsBaseline | None]:
    """The comfort correction for this water decision, within its firm band (bounded learning),
    the rises and the trims within the last day, and rule 3's baseline. ``held``: a cap or a
    clip holds the setpoint — no rise and no deeper trim; ``floored``: a lower limit does — no
    deeper trim. Frozen — no move either way — while hot water runs or the outdoor cut-off holds
    (W33); no move away from 0 while the weather is extreme or unknown (rule 5) or the guard of open
    valves holds (W61), while every step back towards 0 passes — the rooms satisfied or too warm, a
    room short or 70 % open below the curve, rule 3's step back —, the cautious side (M1 of the
    part-2 check); moving away from 0 only while the starts are known and do not rise, stepping
    back while they do (rule 3). From 0 the rise comes first; with no rise, the trim (I13.3)."""
    now = inputs.now
    rises, trims = _within_day(state.rises, now), _within_day(state.trims, now)
    if not config.comfort_correction:
        return 0.0, rises, trims, None
    baseline = state.starts_baseline
    if inputs.dhw is True or state.cutoff.holding:
        # Frozen while hot water runs, and while the outdoor cut-off holds heating off (W33):
        # rooms short then say nothing of the curve.
        return state.correction, rises, trims, baseline
    extreme = extreme_weather(
        state.outdoor_seen, _outdoor_reading(inputs), now, config.curve.design_outdoor
    )
    baseline = follow_baseline(baseline, state.correction, now)
    starts = inputs.starts
    steady = not extreme and not state.guard.holding  # rule 5, and the plugin's own hold (W61)
    known = _counted(inputs, config)
    judged = _judged(inputs, config)  # a room's temperature only where it is trusted
    found = _Found(
        known,
        judged,
        short=any(is_short(z) for z in judged),
        rose=starts is not None and baseline is not None and starts_rose(baseline, starts, now),
        may_move=steady and starts is not None and may_rise(baseline, starts, now),
        rise_s=rise_seconds((z.cycle_s for z in known), CORRECTION_RISE_S),
    )
    began = state.correction
    correction = began
    if began >= 0.0:
        correction, rises, baseline = _above(state, inputs, config, found, held, rises, baseline)
    if began < 0.0 or (began == 0.0 and correction == 0.0):
        correction, trims, baseline = _below(
            state, inputs, config, found, held or floored, trims, baseline
        )
    return correction, rises, trims, baseline


def _first_move(baseline: StartsBaseline | None, inputs: ControlInputs) -> StartsBaseline:
    """Rule 3's baseline: the correction's first move from 0 keeps the starts before it (a move
    needs the starts known)."""
    if baseline is not None:
        return baseline
    now = inputs.now
    return StartsBaseline(now, tuple(t for t in inputs.starts or () if t < now))


def _above(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    found: _Found,
    held: bool,
    rises: Moves,
    baseline: StartsBaseline | None,
) -> tuple[float, Moves, StartsBaseline | None]:
    """The correction at or above 0: the fall, or the rise — for a room held short (I13.3), while
    no room warms back after a raised setpoint, at the pace of the slowest room, never past the
    user's limit nor ``CORRECTION_DAY_K`` a day. Never below 0."""
    now = inputs.now
    correction = state.correction
    too_warm = any(
        _taking_heat(z) and z.deficit is not None and z.deficit < -OVERHEAT_K - READING_TOLERANCE_K
        for z in found.judged
    )
    opened = [z for z in found.known if z.demand is not None]  # no opening: never blocks the fall
    satisfied = bool(opened) and all(z.demand is not None and z.demand < SATISFIED for z in opened)
    if too_warm or (satisfied and not found.short) or found.rose:
        return max(0.0, correction - 2.0 * state.water_s / CORRECTION_RISE_S), rises, baseline
    paces = [(z, state.rooms.get(z.zone_id, RoomPace())) for z in found.judged]
    counted = any(held_short(pace, now, z.cycle_s) for z, pace in paces)
    warming_back = any(pace.raised_at is not None for _z, pace in paces)
    if counted and not warming_back and not held and found.may_move:
        # Only while heat flows — since a room counted as short; never while a cap or the
        # boiler holds the water; at most ``CORRECTION_DAY_K`` within a day; the first rise
        # keeps the starts before it.
        heat_s = min(state.heat_s, max(counted_for(pace, now, z.cycle_s) for z, pace in paces))
        rise = min(
            heat_s / found.rise_s,
            CORRECTION_DAY_K - sum(k for _t, k in rises),
            config.correction_max_k - correction,
        )
        if rise > _EPSILON:
            baseline = _first_move(baseline, inputs)
            correction += rise
            rises = (*rises, (now, rise))
    limit = config.correction_max_k
    if correction > limit - _EPSILON:
        correction = limit  # the band's edge, not a rounding error below it
    return correction, rises, baseline


def _below(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    found: _Found,
    held: bool,
    trims: Moves,
    baseline: StartsBaseline | None,
) -> tuple[float, Moves, StartsBaseline | None]:
    """The correction at or below 0 (I13.3): back towards 0 at the fall's rate as soon as a room
    is short or ``SATISFIED`` open, or the starts rose (rule 3); deeper — the trim — only while
    every room judged is trusted, with its opening known and under ``SATISFIED``, never while a
    limit holds the setpoint (``held``), at half the rise's rate at most, never past
    ``trim_limit`` nor ``TRIM_DAY_K`` a day. Never above 0."""
    now = inputs.now
    correction = state.correction
    opened = any(z.demand is not None and z.demand >= SATISFIED for z in found.known)
    if found.short or opened or found.rose:
        return min(0.0, correction + 2.0 * state.water_s / CORRECTION_RISE_S), trims, baseline
    limit = trim_limit(config.correction_max_k)
    clear = (
        bool(found.known)
        and len(found.judged) == len(found.known)
        and all(z.demand is not None for z in found.known)
    )
    if clear and not held and found.may_move:
        depth = min(
            state.heat_s / trim_seconds(found.rise_s),
            TRIM_DAY_K - sum(k for _t, k in trims),
            limit + correction,
        )
        if depth > _EPSILON:
            baseline = _first_move(baseline, inputs)
            correction -= depth
            trims = (*trims, (now, depth))
    if correction < _EPSILON - limit:
        correction = -limit  # the band's edge, not a rounding error above it
    return correction, trims, baseline


def _day_spent(rises: tuple[tuple[float, float], ...]) -> bool:
    """The day's rise spent: the correction cannot rise until a day has passed since its first
    rises (principle 13 (2))."""
    return sum(k for _t, k in rises) >= CORRECTION_DAY_K - _EPSILON


def _limit_time(state: ControlState, top: bool, held: bool) -> float:
    """The time the correction has been as high as it may go (``top``) — at its band's edge,
    the user's limit, or, with a room short, the day's rise spent, so that one step back after
    the edge does not hide the warning for a day (J4's L13, the user's decision of 2026-11-22) —
    counted from the decision that found it there; paused while a cap or a clip holds the
    setpoint (S-25, T-48)."""
    if not top:
        return 0.0
    if not state.correction_at_top or held:
        return state.correction_limit_s
    return state.correction_limit_s + state.water_s


def _falls(
    state: ControlState, held: Mapping[str, float], previous: float | None, target: float
) -> bool:
    """W55: whether the setpoint falls after a group that needed warmer water, so at the fall's own
    rate: from the step such a group neither calls nor is held any more (``held``: those that do
    now) with its last need above the target, until the target is reached or no longer below the
    setpoint, whatever moves it meanwhile. ``previous`` ``None``: the setpoint starts at its
    target."""
    if previous is None or previous <= target + _EPSILON:
        return False
    return state.water_falling or any(
        need > target + _EPSILON for key, need in state.water_needs.items() if key not in held
    )


# W55: the step up at once ends this far below the joining group's need. The ramp then sends the
# boiler a second value at least ``guards.CLIP_SPREAD_K`` from the first, by which the guard tells
# the boiler's own limit from another controller.
JOIN_BELOW_K = 2.0


def _step_up(
    previous: float | None, target: float, cap: float, chosen: _Chosen, flow: float | None
) -> tuple[float | None, WaterStep | None]:
    """W55: the setpoint going up at once at this step, in place of the ramp's: to
    ``JOIN_BELOW_K`` below the need of a group that joins, or below the target where that is lower,
    however short the step; the ramp goes on from the next one. ``None`` where nobody joins, the
    setpoint is there already, or it starts at the target or falls to a cap (``_ramp``). W58: beside
    a mixing valve the plugin runs only where the boiler's measured water (``flow``) is known and
    more than ``X_FLOW_MARGIN_K`` below that setpoint: else the valve could not tell how much warmer
    its water will be. That claim is then left out; another that needs no valve still counts. With
    it the step as the valves are told it (``ControlDecision.step``): with the setpoint commanded,
    and only where a claim beside them goes up — the others were asked of no valve."""
    if previous is None or previous > cap:
        return None, None
    alone = beside = previous
    if chosen.joining is not None:
        alone = min(chosen.joining, target) - JOIN_BELOW_K
    if chosen.joining_valves is not None:
        start = min(chosen.joining_valves, target) - JOIN_BELOW_K
        water = usable(flow)
        if water is not None and water < start - X_FLOW_MARGIN_K - _EPSILON:
            beside = start
    setpoint = max(alone, beside)
    if setpoint <= previous + _EPSILON:
        return None, None
    told = beside > previous + _EPSILON
    return setpoint, WaterStep(previous, setpoint) if told else None


def _ramp(
    previous: float | None,
    target: float,
    cap: float,
    step_s: float,
    rate: float | None,
) -> tuple[float, bool]:
    """The setpoint for this step: towards ``target`` at ``rate`` K per minute, at every step.
    The first setpoint of a session is the target itself; an installation cap (``cap``: the
    hard maximum, the circuit's, the boiler's) that fell below the last setpoint applies at
    once, while a falling curve is followed at the ramp's rate (S-23). Whether the ramp held the
    setpoint back."""
    if previous is None or previous > cap or rate is None:
        return target, False
    delta = target - previous
    allowed = rate * step_s / 60.0
    if abs(delta) <= allowed:
        return target, False
    return previous + (allowed if delta > 0 else -allowed), True
