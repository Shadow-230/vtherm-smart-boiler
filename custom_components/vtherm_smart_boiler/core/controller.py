"""The controller: a state machine that turns what the plugin knows into a boiler command.

Order of precedence, checked on every tick:

1. Control switched off → no command; hand back once if we were controlling. It does not clear
   a latch.
2. A latch, or an alarm set to hand back → hand back, latched — with the alarms that caused it —
   until a new session: the user switching control off and on again (the control unit starts
   it). An alarm latches whatever blockers show at the same step (P-48); the status still lists
   them.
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
   nothing new: a command held goes on as "off", none is written.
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
   boiler turns the helper on — but the outdoor cut-off (point 7) holds them off too. Decision 3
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
7. The outdoor cut-off (W33, the owner's decisions of 2026-12-16 and 2026-12-18;
   ``core.outdoor_cutoff``, ``ControlConfig.outdoor_cutoff`` — off in ``core`` unless given):
   after the boiler's fault, the recognition period and decision 3, before VT's call. Its state is
   followed at every step, control on or off, on the outdoor value the curve uses; while it holds,
   VT's call is held off, VT's frost calls included — heating off as at VT's "off", the water
   decided as there, nothing handed back. VT's off-hold and the hold through its activation delay
   end at once, as at "Stopped"; when it ends, VT's "on" applies at the same step. Its reason,
   ``outdoor_cutoff``, shows only where VT's helper is on (VT calls); with VT's helper off the
   reasons are as without it, ``activation_delay`` included. A circuit run by other automation
   asking still heats on top of it, as on top of VT (it may feed a tank). The circuits' claims on
   the boiler's water are cleared as at "Stopped", and the comfort correction is frozen while it
   holds.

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

I28 (the owner's decisions of 2026-12-09): circuits behind a mixing valve the plugin runs
(``config.mixing``, ``core.mixing``). Each has its own target — a fixed temperature, or a curve of
its own on the house's one effective outdoor temperature (I28.2: ``state.outdoor``, the same value
every curve reads; its time constant the house's, ``core.curve.outdoor_time_constant``). The
boiler's water is the highest need among the circuits that claim it: the straight circuit's curve
(with its correction), each mixed circuit's target plus ``core.mixing.MIXING_MARGIN_K``, a circuit
run by other automation's need as before; capped as before — and at the maximum of a mixed circuit
whose valve does not close (``ControlInputs.mixing_capped``). A circuit claims the water while one
of its
rooms calls and for ``CLAIM_HOLD_S`` after its last call (I28.3, the owner's decision of
2026-12-09): radiators' TPI opens and closes the valves often, and the water must not swing between
the radiators' curve and the floor's target with every cycle — it rises at once when a circuit with
a higher need calls, and falls only once that circuit has not called for that long. The curve's
claim is its rooms' — every room on no mixed circuit, or not known now (the warmer side); with no
mixed circuit claiming, the curve applies as before. "Stopped", the boiler's fault, control
switched off and a hand-back clear the claims. A mixed circuit its valve closed for safety
(``ControlInputs.mixing_closed``) claims nothing. Only the boiler's water is held so: each valve
follows its own target. Whose water the boiler gives is told with each such decision
(``ControlDecision.water_source``, W32, R8); nothing reads it back.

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
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum

from .circuit_requests import CircuitsAsking, OtherAutomation, circuits_asking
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
from .limits import FlowLimits, LimitCode, install_cap, limit_flow
from .mixing import MixingCircuit, boiler_need
from .off_hold import DEFAULT_HOLD_S as OFF_HOLD_DEFAULT_S
from .off_hold import VT_DELAY_MAX_S, hold_in_force
from .outdoor_cutoff import CutoffConfig, CutoffState, follow_cutoff
from .readings import READING_TOLERANCE_K, ZONE_OPEN, ZoneState
from .water_source import MAIN_GROUP, WaterBasis, WaterSource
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
# I28.3 (the owner's decisions of 2026-12-09, with the literature): a circuit that called keeps
# its claim on the boiler's water this long after its last call — and at least ``CLAIM_CYCLES`` of
# its slowest room's cycle (VT's TPI cycle, from what VT hands over) where that is longer. Makers'
# circuits ask for heat continuously; the plugin takes a circuit's call from VT's TPI rooms, whose
# valves open for part of each cycle, so the hold must outlast a cycle's off part (ASHRAE
# Guideline 36, Addendum y, §5.21.2 and §5.21.4.1: an off-delay before a request is dropped, and
# trim-and-respond). 30 minutes spans two common 10–15-minute cycles.
CLAIM_HOLD_S = 1800.0
CLAIM_CYCLES = 2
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
    # I28.3: only circuits behind a mixing valve claim the boiler's water: the highest of their
    # targets plus the mixing margin, not the curve.
    MIXING_ONLY = "mixing_only"
    # W33: VT calls (its helper on) and the outdoor cut-off holds heating off. Never with VT's
    # helper off: there the reasons are as without the cut-off.
    OUTDOOR_CUTOFF = "outdoor_cutoff"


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
    # asking hold the water at their need at least; and the zones of the circuit the curve serves
    # (the one fed straight from the boiler), which its comfort correction, room and short
    # rooms read — ``None``: every zone.
    other_automation: tuple[OtherAutomation, ...] = ()
    curve_zones: frozenset[str] | None = None
    ramp_k_per_min: float | None = 1.0  # None: no ramp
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
    # I28: the circuits behind a mixing valve the plugin runs, and the rooms listed on any other
    # circuit — a room there calls for the curve too (``_mixing_only``).
    mixing: tuple[MixingCircuit, ...] = ()
    elsewhere_zones: frozenset[str] = frozenset()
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

    def __post_init__(self) -> None:
        if self.decision_interval_s <= 0:
            raise ValueError("the decision interval must be positive")
        if self.ramp_k_per_min is not None and self.ramp_k_per_min <= 0:
            raise ValueError("the ramp must be positive")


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
    target_ready: bool = True
    # Boiler protection (Y1): the boiler has reported its own fault that stops it for five
    # minutes — the control unit holds it on its clock; an unknown fault counts as none.
    boiler_fault: bool = False
    # I8 (decision F3): each circuit run by other automation's request (``None``: unreadable)
    # and need as their entities read now (``None``: unreadable, the value entered then).
    circuit_requests: Mapping[str, bool | None] = field(default_factory=dict)
    circuit_needs: Mapping[str, float | None] = field(default_factory=dict)
    # I28.4: the mixed circuits whose valve is closed for safety now — the mixed water too hot,
    # or its sensor lost (``core.mixing.Safety``): they claim nothing of the boiler's water. And
    # those whose valve does not close (``Safety.stuck``), with their maximum: the boiler's water
    # is capped at it — at once, unramped — until their mixed water is back at or below it.
    mixing_closed: frozenset[str] = frozenset()
    mixing_capped: Mapping[str, float] = field(default_factory=dict)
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


@dataclass(frozen=True, slots=True)
class BoilerCommand:
    ch_enable: bool
    setpoint: float | None  # None: on/off control through a relay sets no water temperature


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
    # I28.3: when the curve's rooms and each mixed circuit last called — the claims on the
    # boiler's water (``CLAIM_HOLD_S``); and which claims the last water decision followed: the
    # curve's, and the mixed circuits', a change of which is decided at once.
    curve_called_at: float | None = None
    mixing_called_at: Mapping[str, float] = field(default_factory=dict)
    water_basis: tuple[bool, tuple[str, ...], tuple[tuple[str, float], ...]] = (True, (), ())
    # W32 (R8), told to the user only: the rooms that called when each claim was last renewed —
    # read only while that claim holds —, and the water the curve (``MAIN_GROUP``, its correction
    # in it) and each mixed circuit needed at the last water decision, claiming it or not. In
    # memory only.
    curve_called_by: tuple[str, ...] = ()
    mixing_called_by: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    water_needs: Mapping[str, float] = field(default_factory=dict)
    # W33: the outdoor cut-off, followed at every step — control on or off — and never stored:
    # after a restart it starts "not holding" (W33-D7).
    cutoff: CutoffState = field(default_factory=CutoffState)


@dataclass(frozen=True, slots=True)
class MixingNeed:
    """I28: a mixed circuit at this step — its target (°C, never above its maximum), whether one
    of its rooms calls, whether it claims the boiler's water (calling, or within ``CLAIM_HOLD_S``
    of its last call), the water it needs of the boiler while it claims it and its valve is not
    closed for safety (its target plus the margin; ``None`` otherwise), and the effective outdoor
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
    # W32 (R8): whose water the boiler gives now, told to the user only. ``None`` without a mixing
    # valve the plugin runs, with on/off control, and while control decides no water.
    water_source: WaterSource | None = None
    # W33: the outdoor cut-off at this step, at every step — "would hold" while control is off,
    # handed back or latched.
    cutoff: CutoffState = field(default_factory=CutoffState)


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
        # I28.3: control switched off or handed back clears the claims on the boiler's water.
        curve_called_at=None,
        mixing_called_at={},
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
    """One tick of the controller. The boiler link, the zones and the outdoor cut-off (W33, after
    the outdoor update, on the value the curve uses) are followed first, at every step — switched
    off, latched or blocked alike — and every decision says whether the link is lost (X2),
    whether every zone or VT's decision is unknown (decision 3) and the cut-off's state."""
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
    state = _follow_claims(state, inputs, config)
    recognition = in_recognition(watch)
    # I23: the "heat" the start's recognition period kept counts, as it ends, as VT's "on"
    # applied: VT's "off" then is held from now.
    vt_from = replace(state, vt_heat_applied=True, vt_off_since=None) if kept_heat_ends else state
    # "Stopped", and the outdoor cut-off holding (W33), end VT's holds at once.
    vt = follow_vt(vt_from, inputs, stopped_by_central_mode(inputs.zones) or cutoff.holding)
    state = replace(
        state,
        vt_heat_applied=vt.heat,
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
    state, decision = _decide(state, inputs, config, demand)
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
    )


def _decide(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, demand: Demand
) -> tuple[ControlState, ControlDecision]:
    """Whether control may decide at all — switched off, a latch, the blockers, the boiler
    link, the read-back, in that order — then a boiler fault, the recognition period and
    decision 3's end state, then the heating decision (the table in
    ``tests/core/test_controller.py`` pins the order, P-115)."""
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
            return _keep(state, now, off, fault=True)
        return _heating_decision(state, inputs, config, demand, fault=True)
    nothing_new = _nothing_new(state, inputs, config, demand, recognition)
    if nothing_new is not None:
        return nothing_new
    return _heating_decision(state, inputs, config, demand)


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
    demand: Demand,
    recognition: bool,
) -> tuple[ControlState, ControlDecision] | None:
    """The recognition period keeps what is held and decides nothing new; a restored command
    still waiting for its write target when it ends gives way this step; and nothing that can ask
    for heat hands the boiler to a working thermostat (decision 3). ``None``: the heating
    decision follows."""
    now = inputs.now
    if recognition:
        return _keep(state, now, _held(state, inputs))
    if inputs.restored_command is not None and not state.controlling and not inputs.target_ready:
        # The recognition period ended while the restored command still waited for its write
        # target: nothing new this step — the owed hand-back goes first; the next step
        # decides. (Everything there, control simply decides anew.)
        return _keep(state, now, None)
    if demand.wanted is None and config.working_thermostat:
        # Nothing can ask for heat: the working thermostat takes the boiler — no latch.
        return _release(state, ControlMode.HANDED_BACK, _unknown(demand))
    return None


def _keep(
    state: ControlState, now: float, held: BoilerCommand | None, *, fault: bool = False
) -> tuple[ControlState, ControlDecision]:
    """The recognition period: nothing new is decided. The command held before goes on, with
    its keep-alives; without one nothing is written. ``fault``: the boiler reports its own
    fault — the command held goes on as "off" (Y1)."""
    reasons: tuple[Reason, ...] = (Reason.ZONES_RECOGNITION,)
    if fault:
        reasons = (*reasons, Reason.BOILER_FAULT)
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
    demand: Demand,
    *,
    fault: bool = False,
) -> tuple[ControlState, ControlDecision]:
    """Heating on or off at every step, and the water temperature every decision interval.
    ``fault``: the boiler reports its own fault that stops it — heating off, the water decided as
    usual (Y1)."""
    if config.on_off:
        return _on_off_decision(state, inputs, config, demand, fault=fault)
    cutoff = state.cutoff.holding
    if fault or stopped_by_central_mode(inputs.zones) or cutoff:
        # I28.3: "Stopped" and the boiler's own fault clear the claims on the boiler's water; so
        # does the outdoor cut-off holding (W33): a mixed circuit's valve closes as at "Stopped".
        state = replace(state, curve_called_at=None, mixing_called_at={})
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
    want_heat, heat_reason = _want_heat(
        demand, fault, bool(asks.asking), state.vt_delay_held, state.vt_off_held, cutoff=cutoff
    )
    waiting = _vt_waits(inputs, want_heat)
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
    # I28.3: which circuits claim the boiler's water now — the curve's rooms, the mixed circuits.
    curve_applies, claiming, mixed_need = _claims(state, inputs, config)
    capped = tuple(sorted(inputs.mixing_capped.items()))
    basis = (curve_applies, claiming, capped)
    # I28.4's second stage: a valve that does not close caps the boiler's water at its maximum.
    circuit_max = _lowest(config.circuit_max, *(maximum for _cid, maximum in capped))
    # A circuit's need changing — one starting or ending to ask — is decided at once (I8, F3);
    # so is a claim on the boiler's water starting or ending (I28.3).
    need_changed = asks.floor != state.circuit_need or basis != state.water_basis
    lowest_now = nobody_asks and outdoor.effective is None
    if need_changed or _water_due(state, now, config, lowest_now):
        water: list[Reason] = [_OUTDOOR_REASON[outdoor.source]]
        if outdoor.effective is not None:
            curve_value = config.curve.flow(outdoor.effective)
        elif nobody_asks:
            curve_value = config.limits.hard_min  # the fallback serves only with zones known
        else:
            curve_value = fallback_setpoint(config)
        upper = limit_flow(1e6, config.limits, circuit_max, config.boiler_max).value
        state = replace(state, circuit_need=asks.floor, water_basis=basis)
        # I28.3: the circuits' needs together — those run by other automation and asking, the
        # mixed circuits claiming the water.
        floor = _highest(asks.floor, mixed_need)
        # An upper cap — the hard maximum, the circuit's, the boiler's — or a clip holds the
        # setpoint: a rise could not show, so it is not learned (S-25). With only mixed circuits
        # claiming the water, the curve sets nothing: the correction neither rises nor trims.
        held = (
            inputs.clipped
            or curve_value + state.correction >= upper - _EPSILON
            or not curve_applies
        )
        # I13.3: a lower limit — the lowest water temperature, a circuit's need — already holds
        # the setpoint: a deeper trim could not show either.
        lower = config.limits.hard_min
        if floor is not None:
            lower = max(lower, floor)
        floored = curve_value + state.correction <= lower + _EPSILON or not curve_applies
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
            correction_limit_s=_limit_time(state, top, held),
            correction_at_top=top,
        )
        requested = curve_value + correction
        state = replace(state, water_needs=_water_needs(state, config, requested))
        if not curve_applies:
            assert mixed_need is not None  # a mixed circuit claims it, or the curve applies
            water.append(Reason.MIXING_ONLY)
            requested = mixed_need  # I28.3: their target plus the margin, no correction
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
    cap = install_cap(config.limits, circuit_max, config.boiler_max)
    # A step counts a minute at most here too: a clock jumping forward is no hour of ramp (PB-28).
    setpoint, ramping = _ramp(previous, target, cap, counted_s, config.ramp_k_per_min)

    mode = _heating_mode(fault, want_heat, outdoor.effective is None)
    reasons = (*water_reasons[:1], heat_reason, *water_reasons[1:])
    if asks.unknown:
        reasons = (*reasons, Reason.CIRCUIT_REQUEST_UNKNOWN)
    if waiting:
        reasons = (*reasons, Reason.ACTIVATION_DELAY)
    if ramping:
        reasons = (*reasons, Reason.RAMP)
    command = BoilerCommand(want_heat, setpoint)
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
        water_source=_water_source(state, inputs, config, asks),
    )


def _on_off_decision(
    state: ControlState,
    inputs: ControlInputs,
    config: ControlConfig,
    demand: Demand,
    *,
    fault: bool = False,
) -> tuple[ControlState, ControlDecision]:
    """On/off control through a relay (class 3, X8, R5): heating on or off at every step, from
    VT's decision — the same rules as the water-temperature path, without a water temperature:
    the boiler sets its own.
    Modes HEATING and IDLE, and BOILER_FAULT with the relay off while the boiler reports its own
    fault (Y1); never FALLBACK, as no outdoor temperature is needed."""
    now = inputs.now
    cutoff = state.cutoff.holding
    if cutoff:
        # W33: the outdoor cut-off clears the claims on the boiler's water, as on the water path.
        state = replace(state, curve_called_at=None, mixing_called_at={})
    asks = _circuits(inputs, config)
    want_heat, heat_reason = _want_heat(
        demand, fault, bool(asks.asking), state.vt_delay_held, state.vt_off_held, cutoff=cutoff
    )
    waiting = _vt_waits(inputs, want_heat)
    reasons: tuple[Reason, ...] = (
        (heat_reason, Reason.ACTIVATION_DELAY) if waiting else (heat_reason,)
    )
    if asks.unknown:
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
      outdoor cut-off holds (W33): its holds end, and none starts, as at "Stopped".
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


def _vt_waits(inputs: ControlInputs, want_heat: bool) -> bool:
    """VT's central boiler waits its activation delay while heating is off for it: the reason
    ``activation_delay`` beside "off" (I12). Heating on — a circuit asking, or held through the
    wait (I23) — shows no wait."""
    return inputs.vt_delay and inputs.vt_heat is False and not want_heat


def _want_heat(
    demand: Demand,
    fault: bool = False,
    asking: bool = False,
    held: bool = False,
    off_held: bool = False,
    *,
    cutoff: bool = False,
) -> tuple[bool, Reason]:
    """Whether to heat now and why: never while the boiler reports its own fault that stops it
    (Y1); then the outdoor cut-off (``cutoff``, W33): while it holds, VT's call — its frost calls
    included — is held off, with the reason ``outdoor_cutoff`` only where VT calls (its helper
    on); with VT's helper off or unknown, the reasons are as without it. Then VT's decision (I12)
    — VT's central mode and its frost protection act on the zones themselves; ``held``: VT's "on"
    is the hold through its activation delay (I23), which says so; ``off_held``: it is the hold of
    VT's "off" (I12.23), which says so too (W46: ``vt_off_held``, never beside
    ``activation_delay_held``) — else a circuit run by other automation asking (``asking``, I8,
    decision F3: by itself, on top of VT's decision and of the cut-off — it may feed a tank). VT's
    decision unknown and nothing asking asks for nothing (decision 3): heating off, or the working
    thermostat's, before this."""
    if fault:
        return False, Reason.BOILER_FAULT
    if cutoff and demand.wanted:
        if asking:
            return True, Reason.CIRCUIT_ASKS
        return False, Reason.OUTDOOR_CUTOFF
    if demand.wanted:
        if held:
            return True, Reason.ACTIVATION_DELAY_HELD
        return True, Reason.VT_OFF_HELD if off_held else Reason.DEMAND
    if asking:
        return True, Reason.CIRCUIT_ASKS
    if demand.wanted is None:
        return False, _unknown(demand)
    return False, Reason.NO_DEMAND


def _unknown(demand: Demand) -> Reason:
    """Why nothing can ask for heat: no zone known, or the zones known and VT's decision not."""
    return Reason.VT_DECISION_UNKNOWN if demand.fresh_zones > 0 else Reason.ZONES_UNKNOWN


def _circuits(inputs: ControlInputs, config: ControlConfig) -> CircuitsAsking:
    """The circuits run by other automation that ask now (I8, decision F3): their entity on,
    or one of their known zones wanting heat. A zone split between circuits by its devices asks
    through each of them (I8.8b): ``vtherm_api`` does not tell which of its devices VT has on
    (I12.7), so the warmer side stands."""
    now = inputs.now
    wanting = {
        z.zone_id
        for z in inputs.zones
        if z.is_known(now, config.zone_max_age_s) and zone_wants_heat(z)
    }
    return circuits_asking(
        config.other_automation, inputs.circuit_requests, inputs.circuit_needs, wanting
    )


def _lowest(*values: float | None) -> float | None:
    """The lowest of the values known; ``None`` without one."""
    known = [value for value in values if value is not None]
    return min(known) if known else None


def _highest(*values: float | None) -> float | None:
    """The highest of the values known; ``None`` without one."""
    known = [value for value in values if value is not None]
    return max(known) if known else None


def _mixing_only(zone_id: str, config: ControlConfig) -> bool:
    """I28.3: a room fed only through mixing valves the plugin runs — on a mixed circuit and on
    no other circuit. Any other room calls for the curve: on the straight circuit, on a circuit
    run by other automation or a fixed valve, or on none (the warmer side)."""
    on_mixed = any(c.every_room or zone_id in c.zones for c in config.mixing)
    return on_mixed and zone_id not in config.elsewhere_zones


def _wanting(inputs: ControlInputs, config: ControlConfig) -> set[str]:
    """The known rooms that call now (VT's decision per room)."""
    now = inputs.now
    return {
        z.zone_id
        for z in inputs.zones
        if z.is_known(now, config.zone_max_age_s) and zone_wants_heat(z)
    }


def _follow_claims(
    state: ControlState, inputs: ControlInputs, config: ControlConfig
) -> ControlState:
    """I28.3: when the curve's rooms and each mixed circuit last called, after this step. The
    curve's claim is renewed by a room on no mixed circuit that calls or is not known now — the
    warmer side; a mixed circuit's by one of its rooms calling. Nothing without mixed circuits:
    the curve then always applies. With each, the rooms that called then (W32, R8)."""
    if not config.mixing:
        return state
    now = inputs.now
    wanting = _wanting(inputs, config)
    curve_calls = _curve_calls(inputs, config, wanting)
    called = dict(state.mixing_called_at)
    called_by = dict(state.mixing_called_by)
    for circuit in config.mixing:
        if circuit.calls(wanting):
            called[circuit.circuit_id] = now
            called_by[circuit.circuit_id] = _callers_of(circuit, wanting)
    known = {circuit.circuit_id for circuit in config.mixing}
    return replace(
        state,
        curve_called_at=now if curve_calls else state.curve_called_at,
        curve_called_by=_curve_callers(config, wanting) if curve_calls else state.curve_called_by,
        mixing_called_at={key: at for key, at in called.items() if key in known},
        mixing_called_by={key: rooms for key, rooms in called_by.items() if key in known},
    )


def _curve_calls(inputs: ControlInputs, config: ControlConfig, wanting: set[str]) -> bool:
    """A room on no mixed circuit calls, or is not known now (the warmer side)."""
    return any(
        not _mixing_only(z.zone_id, config)
        and (z.zone_id in wanting or not z.is_known(inputs.now, config.zone_max_age_s))
        for z in inputs.zones
    )


def _curve_callers(config: ControlConfig, wanting: set[str]) -> tuple[str, ...]:
    """Of the rooms that call, those that call for the curve; a room not known is none."""
    return tuple(sorted(zone for zone in wanting if not _mixing_only(zone, config)))


def _callers_of(circuit: MixingCircuit | OtherAutomation, wanting: set[str]) -> tuple[str, ...]:
    """Of the rooms that call, those of the circuit."""
    return tuple(sorted(wanting if circuit.every_room else wanting & circuit.zones))


def claim_hold_s(cycles: Iterable[float | None]) -> float:
    """I28.3: how long a circuit's claim holds after its last call — ``CLAIM_HOLD_S``, or
    ``CLAIM_CYCLES`` of its slowest room's cycle (seconds; ``None`` where VT tells none) where that
    is longer. A cycle that is no positive finite number counts for nothing."""
    known = [c for c in cycles if c is not None and math.isfinite(c) and c > 0]
    return max([CLAIM_HOLD_S, *(CLAIM_CYCLES * c for c in known)])


def _claim_holds(called_at: float | None, now: float, hold_s: float) -> bool:
    """A claim called within ``hold_s``; one called "later than now" — the clock set back —
    still holds (the warmer side)."""
    return called_at is not None and now - called_at < hold_s


def _curve_hold_s(inputs: ControlInputs, config: ControlConfig) -> float:
    """How long the curve's claim holds: by the cycles of its rooms — those on no mixed circuit."""
    return claim_hold_s(z.cycle_s for z in inputs.zones if not _mixing_only(z.zone_id, config))


def _mixing_hold_s(inputs: ControlInputs, circuit: MixingCircuit) -> float:
    """How long a mixed circuit's claim holds: by the cycles of its rooms."""
    return claim_hold_s(z.cycle_s for z in inputs.zones if circuit.calls({z.zone_id}))


def _mixing_target(state: ControlState, circuit: MixingCircuit) -> tuple[float, float | None]:
    """A mixed circuit's target now and the effective outdoor temperature its curve reads."""
    if circuit.target_mode is MixingTarget.FIXED:
        return circuit.target(None), None
    outdoor = state.outdoor.effective  # I28.2: the house's one, for every curve
    return circuit.target(outdoor), outdoor


def _mixing_needs(
    state: ControlState, inputs: ControlInputs, config: ControlConfig
) -> tuple[MixingNeed, ...]:
    """I28: each mixed circuit at this step — its target, its call and claim, its need."""
    now = inputs.now
    wanting = _wanting(inputs, config) if config.mixing else set()
    needs: list[MixingNeed] = []
    for circuit in config.mixing:
        target, outdoor = _mixing_target(state, circuit)
        called_at = state.mixing_called_at.get(circuit.circuit_id)
        claims = _claim_holds(called_at, now, _mixing_hold_s(inputs, circuit))
        valve_open = circuit.circuit_id not in inputs.mixing_closed
        need = boiler_need(target) if claims and valve_open else None
        needs.append(
            MixingNeed(circuit.circuit_id, target, circuit.calls(wanting), claims, need, outdoor)
        )
    return tuple(needs)


def _claims(
    state: ControlState, inputs: ControlInputs, config: ControlConfig
) -> tuple[bool, tuple[str, ...], float | None]:
    """I28.3: whether the curve applies — its claim holds, or no mixed circuit claims the water —,
    the mixed circuits that claim it (their valve not closed for safety), and the highest need
    among them."""
    if not config.mixing:
        return True, (), None
    needs = {
        m.circuit_id: m.need for m in _mixing_needs(state, inputs, config) if m.need is not None
    }
    claiming = tuple(sorted(needs))
    curve = (
        _claim_holds(state.curve_called_at, inputs.now, _curve_hold_s(inputs, config))
        or not claiming
    )
    return curve, claiming, max(needs.values(), default=None)


def _water_needs(state: ControlState, config: ControlConfig, curve_need: float) -> dict[str, float]:
    """W32 (R8): the water the curve and each mixed circuit need at a water decision, claiming it
    or not — what ``_water_source`` compares until the next one."""
    if not config.mixing:
        return {}
    needs = {c.circuit_id: boiler_need(_mixing_target(state, c)[0]) for c in config.mixing}
    return {MAIN_GROUP: curve_need, **needs}


@dataclass(frozen=True, slots=True)
class _Claim:
    """W32 (R8): a group that claims the boiler's water now: its need, whether it calls now, and
    its rooms that call — else those of its last call."""

    group_id: str
    need: float
    calling: bool
    rooms: tuple[str, ...]


def _water_source(
    state: ControlState, inputs: ControlInputs, config: ControlConfig, asks: CircuitsAsking
) -> WaterSource | None:
    """W32 (R8): whose water the boiler gives, by the claims the water decision followed
    (``_claims``) and the needs it found; it decides nothing. A circuit run by other automation
    that asks holds the water where its need is the highest; one that states no need, only where
    nothing else claims the water. ``None`` without a mixing valve the plugin runs."""
    if not config.mixing:
        return None
    now = inputs.now
    wanting = _wanting(inputs, config)
    needs = state.water_needs  # a group missing in it is still told where it claims alone
    claims: list[_Claim] = []
    if _claim_holds(state.curve_called_at, now, _curve_hold_s(inputs, config)):
        calling = _curve_calls(inputs, config, wanting)
        rooms = _curve_callers(config, wanting) if calling else state.curve_called_by
        claims.append(_Claim(MAIN_GROUP, needs.get(MAIN_GROUP, -math.inf), calling, rooms))
    circuits = {circuit.circuit_id: circuit for circuit in config.mixing}
    for mixed in _mixing_needs(state, inputs, config):
        if mixed.need is None:
            continue  # it claims nothing, or its valve is closed for safety
        key = mixed.circuit_id
        rooms = (
            _callers_of(circuits[key], wanting)
            if mixed.calling
            else state.mixing_called_by.get(key, ())
        )
        claims.append(_Claim(key, needs.get(key, mixed.need), mixed.calling, rooms))
    for other in config.other_automation:
        if other.circuit_id not in asks.asking:
            continue
        need = inputs.circuit_needs.get(other.circuit_id)
        if need is None:
            need = other.needed
        rooms = _callers_of(other, wanting)
        claims.append(_Claim(other.circuit_id, -math.inf if need is None else need, True, rooms))
    highest = max((claim.need for claim in claims), default=0.0)
    first = [claim for claim in claims if claim.need >= highest - _EPSILON]
    calling = any(claim.calling for claim in first)
    named = {room for claim in first if claim.calling == calling for room in claim.rooms}
    basis = WaterBasis.CALLING if calling else WaterBasis.HELD if first else WaterBasis.NOBODY
    return WaterSource(
        basis,
        groups=tuple(claim.group_id for claim in first),
        rooms=tuple(z.zone_id for z in inputs.zones if z.zone_id in named),
        unknown_rooms=tuple(
            z.zone_id for z in inputs.zones if not z.is_known(now, config.zone_max_age_s)
        ),
    )


SATISFIED = 0.7  # every zone below this opening is clearly satisfied
SHORT_K = 0.3  # a deficit this large counts as short of the setpoint
_EPSILON = 1e-9


def _saturated(zone: ZoneState) -> bool:
    return zone.fully_open  # one meaning, shared with the critical zone


def _counted(inputs: ControlInputs, config: ControlConfig) -> list[ZoneState]:
    """The zones the correction judges: heating enabled, and known. A window is VT's to act on
    (I8.1b): a zone it holds off or lowers for one no longer asks, nor looks short."""
    now = inputs.now
    curve = config.curve_zones  # the curve's circuit's zones (I8, F6); None: every zone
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
    (W33); no move away from 0 while the weather is extreme or unknown (rule 5), while every step
    back towards 0 passes — the rooms satisfied or too warm, a room short or 70 % open below the
    curve, rule 3's step back —, the cautious side (M1 of the part-2 check); moving away from 0
    only while the starts are known and do not rise, stepping back while they do (rule 3). From 0
    the rise comes first; with no rise, the trim (I13.3)."""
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
    known = _counted(inputs, config)
    judged = _judged(inputs, config)  # a room's temperature only where it is trusted
    found = _Found(
        known,
        judged,
        short=any(is_short(z) for z in judged),
        rose=starts is not None and baseline is not None and starts_rose(baseline, starts, now),
        may_move=not extreme and starts is not None and may_rise(baseline, starts, now),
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


def _ramp(
    previous: float | None, target: float, cap: float, step_s: float, rate: float | None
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
