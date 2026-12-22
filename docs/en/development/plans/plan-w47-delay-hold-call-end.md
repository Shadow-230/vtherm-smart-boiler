# Plan W47 — The hold through VT's activation delay once no room has heat

Status: where this item stands is on [the board](../plan.md).

Plainly: when the burner already burns and VT's central boiler starts to wait its activation
delay, the plugin keeps heating through the wait, so the burner does not stop and start again
(I23). Today it keeps heating to the end of VT's delay and 30 s, even where every room has
stopped calling meanwhile: up to 630 s of burning with no valve open. With VT 12.1 and later each
new call starts a fresh delay, and the hold starts again with it. From now on, a moment in VT's
wait where every room is known and **no room has any heat this cycle** — no device on, no valve
open, no duty above 0, no heating action: a night setback, the rooms switched off or satisfied,
windows open — ends that hold. Heating then goes on only for the hold of VT's "off" in force (I26:
0 to 180 s, learned from the house), counted from that moment. If a room has heat again within
it, the hold through VT's delay goes on as today; if not, heating stops. Short pulses of rooms
whose duty stays above 0 are held as today. The J4 scenarios V6 and R19 learn that a fresh VT
delay is VT's normal behaviour, and a new scenario, V12, switches every room off during VT's
delay and checks the new rule.

## Start here

The plan is written and challenged; the critique's points, checked in the code by the main
session, are in it. Every decision is settled: W47-D1 by the owner on 2026-12-22 (b), W47-D2 to
W47-D6 from published sources or the house rules (the owner may overrule each). It waits for the
owner's approval (🔒, the house flow); nothing is built before it.

## Where this comes from

- J4 on `qas` efc68e8c (2026-12-22): V6 failed once. The last open valve closed 9 s before the
  end of VT's 120-s delay; VT cancelled its delay, counted anew once a valve opened again, and
  switched on about 20 s after the runner had stopped waiting. The plugin heated throughout. The
  J4 report's data are on its own branch, not on this machine: the timeline is the main session's
  summary of it (assumed as reported).
- The main session's analysis of the same day, `research/2026-12-22-delay-hold-after-call-ends.md`
  (git-ignored): its facts, options (a) to (c), the case left as it is, and "For J4 (L69)".
- [`plan-i23-activation-delay.md`](plan-i23-activation-delay.md) (the hold through VT's delay, the
  owner's decision of 2026-12-08, written before VT 12.1.0),
  [`plan-i26-off-hold.md`](plan-i26-off-hold.md) (the hold of VT's "off", its length; only while
  heat flows) and [`plan-w46-vt-off-hold-reason.md`](plan-w46-vt-off-hold-reason.md) (the reason
  `vt_off_held`).
- Raw notes: `research/2026-12-22-w47-delay-hold-call-end-notes.md` (git-ignored).

## The owner's decisions (2026-12-22)

"Zgoda" to the analysis's option (c) — the end into the hold of VT's "off"; the analysis's
lettering, not W47-D1's (c) below —, then (b) for W47-D1:

- While the plugin holds heating through VT's activation delay (I23), a moment where every zone is
  known and no zone has any heat this cycle (W47-D1 (b): not the plugin's "a zone wants heat"
  alone, which was the first wording) ends that hold. It ends into the hold of VT's "off"
  (I12.23, I26: its length in force, learned, 0–180 s, only while heat flows), counted from that
  moment.
- A call back while VT waits is held through the delay again, as today: VT 12.1 and later
  announce a fresh delay; up to 12.0.0 VT's delay runs on.
- Zones not all known: as today.
- Nothing VT's thresholds say is used (the owner's rule: VT's thresholds never for control).
- J4's note L69: V6 and R19 (the shared `delay_hold`) take VT's fresh delay as VT's normal
  behaviour, and judge the new rule where their runs bring it about.

## Facts

Verified by reading the code on `qas` efc68e8c and VT 12.1.1 under `vendor/`; nothing was run.
Plugin files are under `custom_components/vtherm_smart_boiler/`, VT's under
`vendor/versatile_thermostat-12.1.1/custom_components/versatile_thermostat/`.

### The hold today

1. **`follow_vt`** (`core/controller.py:1265-1301`). `wait_since` is worked out first, whenever VT
   waits (`inputs.vt_delay` and VT's helper off; `_wait_since`, `:1318-1326`). Nothing is held
   where VT's helper is on or not known, the last step did not heat (control off, handed back,
   idle, the boiler's fault), `stopped` ("Stopped", or the outdoor cut-off holding, `:847`), or
   heat does not flow (`_flows`, `:1304-1309`: the flame off, or hot water on; the flame not known
   counts as burning). Then the **hold through VT's delay** — while `now - wait_since` is under
   `_delay_bound` (VT's delay as configured, at most 600 s, and `VT_DELAY_MARGIN_S` 30 s;
   `None` for a delay unknown, 0 or not a finite positive number, `:1329-1335`) — comes before
   the **hold of VT's "off"** (`now - off_since` under `hold_in_force(inputs.vt_off_hold_s)`,
   `off_since` kept through the wait). Whether a room still calls is not looked at.
2. **The state** (`:567-576`): `vt_heat_applied`, `vt_off_since`, `vt_wait_since`,
   `vt_delay_held`, `vt_off_held`. `ControlState` is not stored: after a restart no hold runs.
   `VtFollowed` (`:605-616`) carries the same, `through_delay` and `off_held` never both.
3. **The order in `decide`** (`:793-870`): the zones' watch (recognition period, graces) first;
   at the start period's end with kept heat, `vt_from` counts it as VT's "on" applied
   (`:843-845`, I23); then `follow_vt` (`:847`); then `boiler_demand(..., vt.heat, ...)`
   (`:856`). The zones' count does not depend on `vt.heat` (`core/demand.py:57-82`).
4. **The reasons** (`_want_heat`, `:1345-1382`): `activation_delay_held` for the hold through the
   delay, `vt_off_held` for the hold of "off" (W46, `:1374`), before `circuit_asks`. With heating
   off and VT waiting, `activation_delay` (`_vt_waits`, `:1338-1342`). Both heating paths call it
   the same way: water `:1078-1081`, relay `:1222-1225`.
5. **The length in force** (`core/off_hold.py:145-151`): 0 to 180 s; 120 s for anything that is
   not a finite number, a truth value included. Learned from how soon the rooms called again after
   VT's "off" (`:9-27`); none (0 s) where VT has an activation delay and returns are rare — "a
   short hold only burns gas" (the owner, 2026-12-09, `:62-65`).

### What the plugin knows of VT's wait

6. **VT's announcement** (`control.py:2499-2509`): each `delayed_activation_sec` event sets
   `_vt_delay` (when, how long); VT's helper on, or an event that the boiler switched, clears it.
   `_vt_delay_end` (`:2532-2544`) also clears it `VT_DELAY_SLACK_S` (60 s, `:496-499`) after the
   announced end. The core gets `vt_delay`, `vt_delay_at` and `vt_delay_s` (`:4423-4452`).
7. **VT 12.1.1 cancels without a word** (`feature_central_boiler_manager.py:241-246`): where the
   call ends, a pending delay is cancelled, with no event. Where the call comes back, a fresh full
   delay starts, announced anew (`:258-270`). Up to 12.0.0 the delay ran on and the demand was
   checked again at its end (`CLAUDE.md`, VT facts; `:196-201` keeps that check at the end).
8. **When control steps.** Every 10 s (`const.py:131`), and at once on VT's helper change and on
   VT's event (`control.py:2489-2509`). A zone's own change requests no step (searched): the
   plugin sees a room stop calling within 10 s.

### What "a zone calls" is

9. **`zone_wants_heat`** (`core/demand.py:35-46`): no mode that may heat — not calling; "auto" or
   heat_cool — its action, else its valve or duty; else VT's `is_device_active` where VT gives it
   (`vtherm_attributes.py:72-74`); else a valve open above 0, or a duty above 0; else its action.
10. **Known** (`core/readings.py:170-178`): mode known, data fresh, VT has started it; a started
    zone in "off" is known without demand (S-34). A zone in its grace keeps its last answer and
    counts as known (`boiler_demand`, `:68-82`; `core/zone_watch.py`, grace 600 s). With no zone
    known, `wanted` is `None` (decision 3). Control state's `unknown_zones`, though, lists every
    zone that is not `is_known` now, a zone in its grace included (`control.py:3746-3751`), while
    **Calling for heat** (`demand_count`) is `demand.zones_wanting`, graced zones counted by their
    memory (`control.py:5885`). Only with no zone in its grace do the two agree with
    `boiler_demand`.
11. **The rooms are VT's counted thermostats** (`vtherm_link.py:1-19`, I12.11): the thermostats VT
    hands over whose settings say VT's central boiler counts them; a thermostat VT has not handed
    over yet is no room.
12. **VT's count criterion** counts devices active (VT's `sensor.py:867-920`,
    `base_thermostat.py:1206-1220`): for a switch, its observed state (`underlyings.py:491-496`),
    so a TPI room counts only during the on part of its cycle. Every zone known with none calling
    means VT's count is 0 — VT 12.1 has cancelled its delay, and VT up to 12.0.0 will not switch on
    at its end unless a room calls by then — **except** for a thermostat VT counts but has not
    handed over: before VT 12.0.0, one VT started before the plugin registered is no room until
    VT's reload (`vtherm_link.py:1-19`; `CLAUDE.md`, `vtherm_api` facts). The plugin may then see
    "quiet" while VT's count is 1 or more: the same mixed-up direction as fact 14.
    Under VT 12.1's cancel, VT alone switches on only for a call that lasts its whole delay: with
    TPI rooms, a pulse longer than the delay, or pulses of several rooms that run on without a
    gap.
13. **The recognition period** ends once every zone has reported, or after 600 s
    (`core/zone_watch.py:120-142`); nothing new is decided during it (decision 3).
14. **VT's power criterion is not the same signal.** VT's total power is the sum of each
    thermostat's `mean_cycle_power` (VT's `sensor.py:1066-1090`), which for a proportional algorithm is
    its device power times its duty, for the whole cycle (`feature_power_manager.py:389-403`). With
    a power threshold set, VT keeps calling — and waiting — through a TPI room's off part, while
    that room shows no device active. VT switches on where either criterion is met
    (`feature_central_boiler_manager.py:241`, `:534-561`). The plugin may not tell which one the
    user set: reading VT's thresholds for control is against the owner's rule. Not named in the
    analysis; weighed in W47-D1.
14a. **VTherm Fine-Grained Demand (FGD), planned, not released**
    (`research/2026-12-14-0.3-priorities/HANDOVER-fine-grained-demand.md` §4.1, §6): VT asks it at
    each central-boiler decision; per room a request with hysteresis on its demand (the valve
    opening or the duty: on at 95 %, off below 10 %), and a house power criterion
    Σ(power × demand) with P_on and P_off; VT keeps its delay, its commands and its cancel. Like
    VT's power criterion, it may keep the house's call through a room's off part.
14b. **The only signal sure under all three** — VT's count, VT's power, FGD — is "no room has any
    heat this cycle": no device active (the count is 0), no duty and no valve opening above 0
    (the power sum is 0, and FGD's demand is 0 everywhere). Then VT, or FGD through VT, cannot
    switch on until a room has heat again.
14c. **The case left as it is.** Where rooms have heat but VT's own limit is not reached — a
    device threshold above the rooms calling, or a power below its threshold —, VT cancels its
    delay in silence and will not switch on (`feature_central_boiler_manager.py:241-249`). The
    plugin, seeing a room with heat, holds as today, to the delay's bound (at most 630 s), and
    then stops; the heat goes to the calling room's open valve. It is bounded: VT announces no
    fresh delay until its limit is met again, so nothing chains on it. VT 12.1.1 and 13.0.0 send
    no event at that cancel (13.0.0 `:245-250`, read in `vendor/`); the exact fix is an event
    from VT there (W47-D1 (c), out of scope).

### Who sees the hold

15. **Control state** shows `reasons`, `reasons_text`, `unknown_zones` (`sensor.py:940-952`),
    `demand_count` and `activation_at` — VT's announced end, while the plugin counts the wait as
    running (`entity.py:216-224`, `sensor.py:971`). The **Heat call** is on in HEATING and
    FALLBACK whatever the reasons; off with `call_reason` `activation_delay` where that reason
    stands (`core/boiler_call.py:56-80`). **Gives no heat** is off where no room calls.
16. **The journal** (`core/journal.py:373-374`, `:398-399`): a `delay_hold` entry where
    `activation_delay_held` appears and the look before lacked it; `call_off` where the call ends.
    The hold of VT's "off" has no entry of its own (W46, out of scope there).
17. **The diagnostics download** holds `control.status` — `ControlStatus`, not `ControlState`
    (`diagnostics.py:113`): a new state field does not reach it; the reasons do.

### Tests that exist

18. Every I23 and W46 test that holds through VT's wait has its rooms calling: the helpers'
    zone is `valve_open=0.6` below its setpoint (`tests/core/test_controller.py:81-86`, `:1234-1240`;
    `tests/core/test_controller_vt_off_held.py:61-66`, `:89-90`). The table row "VT's activation delay
    running" (`test_controller.py:2815-2819`) has a quiet zone, but the plugin is not heating. The
    real-VT test of the cancelled delay (`tests/integration/test_vendor.py:1157-1222`) raises VT's
    threshold while the room still calls: not quiet. So no existing test changes its outcome
    (searched 2026-12-22); one found to do so changes, naming W47.

### J4

19. **`delay_hold`** (`devenv/j4/vt_boiler.py:458-535`, run by V6, `:538-544`, and R19,
    `paths.py:712-718`): VT's delay 120 s; the rooms 3 K below their setpoints; VT's threshold
    raised for `GAP_S` and put back; then `until(vt_on, DELAY_S + 120, LOOK_S)` (`:521`) — a fresh
    delay later than that fails the scenario (the J4 failure). `judge_held` (`:385-455`) wants
    heating at every look, `activation_delay_held` at one, no "off" sent and no `call_off`
    unless heat stopped flowing (I26.1).
20. **`look()`** (`:319-330`) is used by `delay_hold` and by V8 (`:864`) and V9 (`:957`):
    changing it touches V8 and V9.
21. **Every room off.** `Run.zones("off")` sets every room's mode off, `Run.zones()` puts them back
    (`run.py:219-227`). VT 12.1.1 turns a TPI room's devices off as its mode goes off
    (`prop_handler_tpi.py:284-293`). A setpoint lowered may leave a running on part to its end
    (`cycle_scheduler.py:372-386`); V2 allows 420 s for VT's cycle to end the pulses
    (`vt_boiler.py:152`).
22. **The simulator** has no bypass and no power criterion (the board's 0.4 row): with every valve
    closed its flow rises at the burner's minimum and the burner stops by itself
    `hysteresis_off_k` above its setpoint (`sim/custom_components/boiler_sim/plant.py:16-22`).
23. **The in-process stand-ins**: the bench of `tests/integration/test_j4_hold.py` (VT's delay
    cancelled or run on, `vt_cancels_delay`, `:149-166`; the plugin's holds, `:168-195`; a room's
    mode change does nothing, `:307-308`); the fakes `DelayHA` of `tests/test_j4_scenarios.py`
    (`:750-860`), which show no `demand_count`, `unknown_zones` or `activation_at`.

### The literature (in `docs/en/specification/literature.md`)

24. GASTEC at CRE (2009), *In-situ monitoring*, p. 79 (read in the local copy): "Theoretically the
    room thermostat switches off the boiler when the property is at the desired temperature,
    thereby saving pump electricity and stopping the boiler cycling upon its boiler thermostat";
    and, of what goes wrong, "Very rapid boiler cycling due to low loads/low water pumping rates
    due to TRVs". Heating left on with every valve closed costs starts on the boiler's own
    thermostat, not only gas.
25. The cost of a start: GASTEC (2009) Table 3 and Appendix B, about 3.2 s of full input per
    start; DESNZ (2026), unburnt methane at each start; the makers' restart locks (Vaillant ecoTEC
    plus d.02, 20 min; Wolf HG09, 7 min; Bosch/Buderus code 202, under 10 min). HEM-VAL-05 (2023)
    p. 4: below its minimum output the boiler cycles. (The analysis cites HEM-VAL-05 p. 15 for
    "the flow reaching its maximum"; that is Bennett, Elwell, Oreszczyn (2019) p. 15 in
    `literature.md`. HEM-VAL-05 has 13 pages.)

### Assumed (not verified)

- The J4 timeline of efc68e8c, as the main session summarised it.
- How often a call ends during VT's delay in real houses: VT's delay must be set (its default is
  0) and the pulses short. No data from a real installation was read.
- That the simulator's burner keeps burning, with every room off, long enough into the hold of
  "off" for V12 to judge it (fact 22). W46 assumed the same for V11; V11's result on efc68e8c is in
  the J4 report, not on this machine. The main session reads it before building V12 (W47-D5).
- That VT runs a thermostat's control at once on a mode change, so its devices go off within
  seconds (fact 21 shows the turn-off inside the control; its call on a mode change was not
  traced).
- How soon a room's duty shows 0 after a night setback or a satisfied room: the plugin reads the
  duty VT applied at its last cycle start, valve update or stop (`core/readings.py:93-96`); a TPI
  room's on part is not cut short by an update that is not forced (fact 21), so its duty may stay
  above 0 until its next cycle start. Within a short VT delay the quiet moment may then come
  after the bound: nothing changes then. A room switched off goes quiet at once by its mode.
- FGD's design (fact 14a) is a plan, not released code.
- That V6's and R19's rooms, 3 K below their setpoints, keep a duty above 0 through every cycle
  in the simulator (VT's TPI coefficients there were not read), so that they never go quiet.
- That VT's climate attribute `on_percent`, which the J4 runner reads, tells the same as the duty
  VT applied, which the plugin reads (W47.4a): not traced; the runner fails on it only where
  every reading shows heat.

## The rule

- **R1. No heat this cycle.** At a step outside the recognition period, the rooms are **quiet**
  where at least one zone is known, none is unknown, **none is in its grace** (`graced(watch)`
  empty: its live state is not known — the cautious side, and the owner's "zones not all known:
  as today"), and **every known zone has no heat this cycle** (W47-D1 (b)), from the `ZoneState`
  fields `zone_wants_heat` reads (`core/demand.py:35-55`):
  - a zone whose mode may not heat (`heating_enabled` not `True`) has none: "off", and VT's
    thermostat turned off for a window (its window action "off") or by its central mode
    ("Stopped") — VT then sets the thermostat's mode "off" with its `hvac_off_reason`
    (`vtherm_attributes.py:62-68`, `:81-86`; `ZoneState.central_off`, `core/readings.py:113-116`);
  - a zone in a mode that may heat — "auto" and heat_cool included — has heat where **any** of
    these holds: `device_active` `True`, `valve_open` above 0, `on_percent` above 0, `calling`
    `True` (its action heating). It has none where none holds **and** at least one of the four
    is known; a zone that tells none of them is not quiet (the cautious side).
  A value above 0 means any value above 0 (as `_open`, `:49-55`), not `ZONE_OPEN`. The link
  passes only a finite duty from 0 to 1 (`vtherm_link.py:669-685`); the core function still
  takes a duty or opening that is not a finite number from 0 to 1, or a truth value, as not
  known — never as 0 (the cautious side, a negative test). The
  four are read together, not in `zone_wants_heat`'s order: a device off with its valve at 0.6,
  or a duty of 0 with its action heating, is heat. In "auto" or heat_cool a duty above 0 counts
  even where the action is not heating (it may be cooling): heat, so held as today — the
  cautious side. A zone that wants heat (`zone_wants_heat`) always has heat; one that does not
  may still have it (a duty above 0 in its off part): quiet is stricter than **Calling for
  heat** 0 with `unknown_zones` empty (fact 10), which it implies. A VT window action "frost" or
  "eco" leaves a mode that may heat: such a room is quiet only once its duty, valve and devices
  show none.
- **R2. Since when.** `quiet_since` is the first step of the present run of quiet steps while VT
  waits (`vt_delay`, VT's helper off). It is kept while both hold, whether the plugin heats or
  not, and cleared at the first step a room has heat, a zone is not known or in its grace, VT's
  helper is on or not known, VT no longer waits, or the recognition period runs. A start later than the step (the
  clock set back) counts from that step (`clock_start`).
- **R3. The hold through VT's delay, with the rooms quiet.** Where the hold through VT's delay
  would apply (fact 1), and the rooms are quiet, it does not: heating goes on as the hold of VT's
  "off" — the reason `vt_off_held` — while `now - quiet_since` is under the hold in force, and
  stops at the first step it is not. The hold from `quiet_since` never runs past the delay's own
  bound (I23): after the bound the rules of today apply, unchanged — the hold of VT's "off" from
  `off_since` included, where it still runs (W47-D2). A hold in force of 0 s ends the hold at the
  first quiet step (W47-D6).
- **R4. Heat back.** A room with heat again while VT still waits brings back the hold through the
  delay, as today, where the last step heated: counted from VT's fresh announcement (VT 12.1 and
  later) or from the old one (up to 12.0.0), within its bound. Where heating has stopped, nothing
  is held: VT's wait then opens the valves first, as for any start.
- **R5. Unchanged:** everything that ends or prevents a hold (VT's "on" or not known, "Stopped",
  the outdoor cut-off, the boiler's fault, control off, a hand-back, a stale link, the flame off,
  hot water, no step that heated); the hold of VT's "off" outside VT's wait; the zones not all
  known; VT's delay unknown or 0; the recognition period and its kept command; what is written
  while heating (the setpoint, the circuits' claims, I28); the reasons' order (W46-D3).
- **R6. No new reason, no new entity.** `vt_off_held` says the hold; after it, "off" with
  `no_demand` and, while the plugin still counts VT's wait (fact 6), `activation_delay`.
- **R7. Never longer than today.** At every step, W47 heats only where the rules without it would
  heat too. It ends a hold sooner; it never starts or lengthens one.
- **R8. Left as it is** (fact 14c): rooms with heat while VT's own limit is not reached — VT has
  cancelled in silence and will not switch on — are held to the delay's bound, as today.

What a step shows, the water path (the relay the same without the water's reasons):

| Case | VT's helper | VT waits | Rooms | Heating | Heat reason |
|---|---|---|---|---|---|
| VT waits, the plugin heated, a room has heat (a pulse, or a duty above 0 in its off part) | off | yes | heat | on | `activation_delay_held` |
| the same, no room has heat (quiet), within the hold in force | off | yes | quiet | on | **`vt_off_held`** (was `activation_delay_held`) |
| the same, past the hold in force | off | yes | quiet | **off** | `no_demand`, `activation_delay` |
| a room has heat again within it (fresh or old announcement) | off | yes | heat | on | `activation_delay_held` |
| a room has heat again after heating stopped | off | yes | heat | off | `no_demand`, `activation_delay` |
| rooms have heat, VT's own limit not reached (fact 14c) | off | yes, to the bound | heat | on to the bound | `activation_delay_held` (as today) |
| a zone not known, or one in its grace, the others quiet | off | yes | not all known | on | `activation_delay_held` (as today) |
| the hold in force 0 s, the rooms quiet | off | yes | quiet | off at once | `no_demand`, `activation_delay` |
| the delay's bound passed | off | yes | any | as today | as today |
| VT's "on" | on | — | any | on | `demand` |
| VT's helper not known | unknown | — | any | off | `vt_decision_unknown` |
| "Stopped", the cut-off, the fault, control off, the flame off, hot water | any | any | any | as today | as today |
| the recognition period | off | yes | any | kept | `zones_recognition` |

## Decisions

### W47-D1 What "the rooms are quiet" means

**Settled: (b), no room has any heat this cycle — the owner, 2026-12-22.** The owner's reasons:
VT decides by its count or by its power (fact 14); the planned FGD keeps the house's call through
a room's off part (fact 14a); only "no room has any heat this cycle" is sure under all three —
the count 0, the power sum 0, FGD's demand 0 (fact 14b). So (b) never stops the burner while VT,
or FGD through VT, may still switch on, and it adds no start. GASTEC (2009) p. 79 (fact 24)
holds where it acts: the boiler goes off once the rooms are satisfied or off.

**Option (a), not taken: a zone's own call** (`zone_wants_heat`, VT's `is_device_active`), the
first wording. It is VT's own signal only under VT's count criterion, and only for the
thermostats VT has handed over (fact 12). Under VT's power criterion, or FGD, VT keeps calling
through a TPI room's off part: (a) would stop the burner there while VT still waits, and VT would
switch on at its delay's end — a stop and a start more per VT activation, the very cost the hold
is for (fact 25). Its analysis, kept short below, is why it was not taken.

**Option (c), not built in W47: an event from VT at its cancel.** VT 12.1.1 and 13.0.0 cancel a
pending delay with no event (`feature_central_boiler_manager.py:241-249`; 13.0.0 `:245-250`).
One event there would let the plugin end the hold exactly when VT stops calling, whatever decides
— the count, the power or FGD —, and would also end the case left as it is (fact 14c). It is a
request to VT's author; see "Out of scope".

**What today does under VT 12.1's cancel** (fact 1; `tests/core/test_controller.py:4047-4053`),
the analysis behind (a)'s rejection:
the hold's bound counts from VT's announcement, which comes as a call begins. Once the burner
burns, today's chain goes on wherever each new call begins within VT's delay and 30 s of the last
one's start; the burner burns through the gaps between.

**A worked example**: VT's count criterion, threshold 1, VT 12.1, its delay 180 s (bound 210 s),
TPI rooms on a 300-s cycle; a room's pulse is its duty × 300 s.

- **One room.** VT alone switches on only for a pulse over 180 s: a duty above 60 %. Today the
  next pulse comes 300 s after the last one's start, past the 210-s bound, so the hold ends at
  210 s and the boiler then stays off: today too, below 60 % the room gets only the first pulse.
  (a) would end it sooner. The difference is gas, not comfort (the bound counts from the
  announcement).
- **Three rooms**, their cycles 100 s apart, a duty below 33 %: gaps between calls, no call lasts
  180 s, so VT alone never switches on; today, once the burner burns, each call begins within the
  bound of the last and the chain holds. Under (a) it would break at the first gap longer than the
  hold in force (0 s possible, W47-D6). Under (b) every room keeps its duty above 0 for its whole
  cycle, so the chain stays as today: nothing changes in comfort or starts.

Under (b), W47 acts only where every room has no heat for the cycle — switched off, satisfied
(its duty 0), held off for a window or by VT's central mode, or a night setback that takes every
duty to 0 at once. The J4 case of efc68e8c (rooms 3 K below, short gaps between valves) and the
short pulses are held as today, to the bound.

### W47-D2 The hold from the call's end, against the delay's bound

**Settled**: the hold counted from the call's end never runs past the bound I23 set (VT's delay
and 30 s from the announcement). After the bound, today's rules apply unchanged — the hold of
VT's "off" from `off_since` included, where it still runs then (as in
`tests/core/test_controller_vt_off_held.py:329-353`). So where the call ends less than the hold in
force before the bound, heating goes on exactly as today after the bound. Source: the owner's
bound of 2026-12-08 (I23) and GASTEC (2009) p. 79; the house rule "when in doubt, the more
cautious option" — W47 only shortens a burn with no room having heat (R7).

### W47-D3 The journal

**Settled: one `delay_hold` entry per held run.** The rate first: with the rule as it is, a chain
broken by quiet moments writes a `delay_hold` at each call back — up to one per room's TPI cycle:
about 12 an hour per room at VT's 5-minute cycle (4 at 15 minutes), some 288 a day for one room on
a mild day of chains (a worst case: under W47-D1 (b) a quiet moment needs every room's duty at 0,
so it is rare between pulses). `JOURNAL_MAX` is 2000 over `JOURNAL_DAYS` 14 (`core/journal.py:67-68`),
about 143 a day: such a day would push out more than a day of other entries. W46 refused an entry
for the hold of VT's "off" at 96 a day for that reason (the house's own rule), so this rate is not
acceptable. The rule: a `delay_hold` entry where `activation_delay_held` appears and none was
written since the last look that showed neither hold reason (`activation_delay_held`,
`vt_off_held`). Today's cases keep their entries — a gap at a cycle's boundary, after VT's "on"
(`demand`), writes its own —; only the links of one chain are folded into its first entry. The
hold of VT's "off" still gets no entry of its own; the step where heating stops writes `call_off`
with its reason, as today.

### W47-D4 The changelog's section

**Settled** by the house format (`CLAUDE.md`, "How a release is made", 1): **Fixed**. What the
plugin writes to the boiler changes, and the item says how it was and what went wrong: burning
with no room having any heat, up to VT's delay and 30 s.

### W47-D5 A J4 scenario of its own

**Settled: V12**, on the gateway, from H. Vocke, *The Practical Test Pyramid* (2018, already in
`literature.md`): "Make sure that the higher-level test focuses on the part that the lower-level
tests couldn't cover." The core and Home Assistant tests cover the rule; the real-VT test covers
VT 12.1.1's silent cancel in-process. Only J4 runs the whole stack on real timing, with the
simulator's burner through the hold, and under W47-D1 (b) V6 and R19 never meet the case (their
rooms keep heat). Condition: the main session first reads V11's result on efc68e8c (assumed
above); where V11 could not judge its hold because the burner stopped by itself at once with every
valve closed, V12 cannot either, and is not built — the core, Home Assistant and real-VT tests
then cover the rule, and the pull request's "J4 impact" says so.

### W47-D6 No floor under the hold in force

**Settled: no floor**, by the owner's rule for the hold of VT's "off" (I26, 2026-12-09,
`core/off_hold.py:62-65`); the owner may overrule it. With a hold in force of 0 s, a single quiet
step (10 s, fact 8) ends the hold through VT's delay. The critique offered a floor of `MIN_HOLD_S`
(30 s) inside VT's wait. But the hold in force is learned from how soon the rooms call again, and
it is none where VT has an activation delay and returns are rare — "a short hold only burns gas".
A floor would override that learning for this one case.

## Steps

The coder works on the control path: Opus, not Sonnet. Nothing is built before the owner
approves the plan (🔒). W47.1, W47.2 and W47.3 go side by side from this plan; W47.4a and W47.5a
likewise, then W47.4b and W47.5b.

- **W47.0 — the board row with the plan** (main session or docs writer): W47's row in "In work",
  English and Polish (`docs/en/development/plan.md`, `docs/pl/development/plan.md`), and in
  `plan-0.3.md` a line in "The next release" (W47 stands with it as W46 does: the owner asked for
  it and named no release) and a group of its own, J, "J4's notes on `qas` efc68e8c (the owner,
  2026-12-22)"; committed with this plan (`tests/test_docs.py` asks one board row for every plan).
- **W47.1 — core** (coder; test first):
  - `core/demand.py`: a pure `no_heat_this_cycle(zone: ZoneState) -> bool`, R1's per-zone rule:
    `True` only where the zone's mode may not heat, or none of `device_active`, `valve_open`,
    `on_percent`, `calling` shows heat and at least one of them is known; a duty or opening that
    is not a finite number from 0 to 1, or a truth value, is not known. Its docstring says "no heat this
    cycle" — no device on, no valve open, no duty, no heating action — and why it is stricter than
    `zone_wants_heat` (VT's power criterion, FGD: fact 14b), naming W47; it never says "no call".
    `zone_wants_heat` and `boiler_demand` do not change. A pure `rooms_without_heat(zones, now,
    max_age) -> bool` beside it: `True` where at least one zone is given, every zone
    `is_known(now, max_age)` and every one `no_heat_this_cycle` (the grace and the recognition
    period are `decide`'s, below).
  - `core/controller.py`: `ControlState.vt_quiet_since: float | None = None` beside
    `vt_wait_since` (not stored); `VtFollowed.quiet_since: float | None = None`; `follow_vt(state,
    inputs, stopped=False, quiet=False)`: `quiet_since` worked out beside `wait_since` (R2); inside
    the branch of the hold through VT's delay, R3 — the hold of "off" from `quiet_since`
    (`off_held=True`) while under `hold_in_force(inputs.vt_off_hold_s)`, else "off"; nothing else
    in `follow_vt` changes (R4, R5, R7).
  - `decide`: the zones' quiet worked out before `follow_vt` by `rooms_without_heat` from the same
    zones and age limit as `boiler_demand` (`:856`), on their live state, not the graced memory —
    `False` during the recognition period and wherever a zone is in its grace (`graced(watch)` not
    empty, R1); passed as `quiet`; `vt_quiet_since=vt.quiet_since` kept
    in the state with the other VT fields (`:848-855`). `demand` as today.
  - `core/journal.py` (W47-D3): `JournalState` keeps whether a `delay_hold` entry was written
    since the last look that showed neither `activation_delay_held` nor `vt_off_held`; while it
    was, `activation_delay_held` appearing again writes none. A stored state without the field
    reads as "not written" (nothing migrated); `_start` writes as today. The module docstring
    says so.
  - Docstrings: the module's I23 paragraph (`:71-90`), `follow_vt`'s, and the comment of
    `VT_DELAY_MARGIN_S` (`:265-274`) name W47's end of the hold.
- **W47.2 — the Home Assistant layer** (coder): no code. `control.py`'s docstring that names the
  hold through VT's delay (`:103-105`) and the comment of `VT_DELAY_SLACK_S` (`:493-498`) say that
  a moment in VT's wait where no room has any heat this cycle ends that hold (W47). No translation, sensor, page or diagnostics
  change (facts 15-17).
- **W47.3 — the tests** (test writer), below: core, Home Assistant layer, real VT.
- **W47.4a — J4's runner: `delay_hold` and `judge_held`** (main session: `devenv/j4/` is no
  writing role's):
  - `devenv/j4/vt_boiler.py`: `Look` gains, with defaults, `count` (Control state's
    `demand_count`), `unknown` (its `unknown_zones`), `activation_at` (its `activation_at`, a
    moment on the runner's clock) and `rooms` (per room of `ZONES`, `run.py:91`: its climate's
    state, `on_percent`, `hvac_action`, `is_device_active`, and its valve switch's state, read as
    `mixing.duties` reads them, `mixing.py:254-264`); a new `delay_look(r)` fills them, in the same
    look. `look()` stays as it is, so V8 and V9 do not change (fact 20).
  - `activation_at` reaches the runner as an ISO string (`entity.py:216-228`, `_moment`):
    `delay_look` parses it to a timestamp; a string that cannot be parsed, one without a time zone,
    `None` or anything not a string is no moment — the wait then runs as today.
  - Two pure functions of a look, each `False` on anything missing, `unknown`, `unavailable`,
    `None`, not a number or not a list (the look then judged as today):
    - `room_heat(room) -> bool | None`: `True` where the room's climate is in a mode that may heat
      and shows a duty above 0, its valve switch `on`, its action `heating` or a device active;
      `False` where its climate is `off`, or it shows a duty of a finite 0, its valve `off`, its
      action not `heating` and no device active; `None` otherwise (not known).
    - `quiet(seen: Look) -> bool`: VT's helper `off`, `count` a finite number equal to 0 (a string
      as Home Assistant gives it; not a truth value), `unknown` an empty list (a zone in its grace
      is listed there, fact 10, so this agrees with R1), and `room_heat` `False` for every room.
    The runner reads the rooms within the same look but not at the plugin's step, and VT's
    climate shows its own `on_percent`, not necessarily the duty applied the plugin reads
    (assumed, not traced). So a look's `quiet` only says where a quiet run may be judged; the
    one failure it feeds is "no early end", below, at rooms 3 K below their setpoints, where
    every reading shows heat whatever its moment.
  - `delay_hold` uses `delay_look`, and waits for VT's "on" through fresh delays: the wait ends at
    the later of `DELAY_S + 120` s after VT's threshold is put back and the newest `activation_at`
    seen plus 120 s, at most `ON_WAIT_MAX_S` (5 × (`DELAY_S` + 120) s); where VT's "on" does not
    come by then, the check fails as today, naming the fresh delays seen.
  - **What `judge_held` judges under W47-D1 (b).** V6 and R19 keep every room 3 K below its
    setpoint: each room keeps a duty above 0 through its cycle (its off part included), so the
    plugin's rooms are never quiet there and W47 must not act — the J4 case of efc68e8c is held as
    today, to the bound. So `judge_held` keeps today's checks unchanged (heating and Heat call on
    at every look, `activation_delay_held` at one, no "off" sent, the journal's hold and no
    `call_off`; its flame branch as it is), on the looks to VT's "on" through the fresh delays,
    and adds one:
    - **No early end** (the negative): at no look while VT waits does Control state show
      `vt_off_held` with a room whose `room_heat` is `True`, and the checks of today that want
      heating at every look still hold there — W47 ending a hold while a room has heat is a
      failure.
    - Where a look is `quiet` (unexpected at 3 K below: every room's duty at 0), the looks from
      it are not judged by today's checks, and a note says why and names the rooms' duties: V12
      judges that case. A `vt_off_held` with a room whose `room_heat` is `None`: a note.
  - The quiet-run rules, a pure `quiet_run_verdict(looks, hold) -> list[str]` used by V12: the
    **quiet run** is the consecutive quiet looks from the first look that showed VT's wait
    (`activation_at` or `activation_delay_held`) until VT's "on". With `q` its first look's time,
    `hold` the hold in force and `bound` the `activation_at` in force at `q` plus 30 s, the
    expected end `E = min(q + hold, bound)`.
    - A run that ends (a room with heat, or VT's "on") before `E - LOOK_S - QUIET_LAG_S`
      (`QUIET_LAG_S` 10 s, a control step): heating and Heat call on at every look of it; from
      `q + SETTLE_S` the reason `vt_off_held`, not `activation_delay_held`; from `SETTLE_S` after
      the run ends, `activation_delay_held` again while VT waits.
    - A run that lasts past `E + HOLD_END_S`: heating and Heat call on, and no "off" sent, at
      every look before `E - LOOK_S - QUIET_LAG_S`; an "off" sent after it; heating off at every
      look from `E + HOLD_END_S` until VT's "on" or the run's end; the journal's `call_off`.
    - A run that ends between the two: not judged; a note says why.
    `SETTLE_S` is V11's 15 s (`vt_boiler.py:1117`), reused; `QUIET_LAG_S` and `ON_WAIT_MAX_S` are
    new.
  - `paths.py`: R19's docstring says it awaits VT's fresh delays (VT 12.1 and later) and that
    its rooms keep heat, so the plugin holds as today.
- **W47.4b — J4's runner: V12** (main session), only once V11's result on efc68e8c meets
  W47-D5's condition:
  - **V12** (new, gateway): "every room switched off during VT's delay" (I23, W47). Every room's
    mode "off" is the one quiet J4 brings about for sure under W47-D1 (b): no room may heat,
    whatever its duty showed last (R1).
    1. VT's delay set to 600 s (VT's longest: a new constant, `DELAY_LONG_S`), as `delay_hold`
       sets it; rooms
       calling; control on; heating on VT's call (up to 600 + 600 s) with the burner burning
       (`heats_and_burns`, `BURN_S`). The hold in force read (`Run.vt_off_hold`): under 30 s —
       `NotRun`, said why (with no hold, VT's "off" stops heating before the wait).
    2. VT's threshold raised (VT's "off"), put back after `min(GAP_S, hold - GAP_MARGIN_S)`: VT
       waits its fresh 600-s delay; looks every `LOOK_S` until `activation_delay_held` and
       `activation_at` are shown (60 s at most, else a failure).
    3. Every room off (`r.zones("off")`); looks every `LOOK_S` until Control state has been `idle`
       for `SETTLE_S` (V11's, reused), or `hold + 120` s pass.
    4. Its verdict, a pure `call_end_verdict(looks, hold) -> list[str]`, raising `NotRun` where it
       cannot judge: no quiet look before `bound - hold - HOLD_END_S - LOOK_S` (the bound would
       end the hold first: no difference from today); heat stopped flowing before `E` (I26.1 ended
       it first). Else `quiet_run_verdict` for a long run, and heating off before the bound
       — the difference from before W47. VT's helper still off at the last look is noted (VT 12.1
       cancelled; up to 12.0.0 VT would not switch on at the end either).
    5. Put back: every room `heat` at its setpoint (`r.zones()`), VT's threshold as it was, its
       delay 0, control off. Registered with the others (`:1302`).
- **W47.5a — J4's tests of W47.4a** (test writer), below.
- **W47.5b — J4's tests of V12** (test writer), below, once W47.4b is built.
- **W47.6 — the critique** (code critic), its fixes.
- **W47.7 — the documents** (docs writer, docs critic), below.
- **W47.8 — the small local tests once, then one pull request into `qas`** (main session):
  `ruff check .`, `ruff format --check .`, `mypy`; `tests/core`; the touched tests and those that
  import `core.controller` or `core.demand`; `tests/integration/test_control.py`,
  `tests/integration/test_vendor.py`; `tests/test_vt_boundary.py` and the other source-guard
  tests (a plugin module changed); `tests/test_j4_scenarios.py`,
  `tests/integration/test_j4_hold.py`, `tests/test_j4_config.py`; `controller.py` and
  `demand.py` at their floor (95 % with branches); `tests/test_docs.py`. No translation, page or
  workflow changes; the runner reads no new file (no drift guard run); `lib.py` and `run.py` do
  not change (no `tests/test_j4_source.py`).

## Tests

Each asserts the outcome at control's level: the command written (heating on or off, the
setpoint), the mode, the Heat call, and the reasons. "As today" means the same commands as the
same steps give without W47.

### Core (`tests/core/`, a file of its own, `test_controller_delay_call_end.py`, beside W46's)

**Positive:**

- The gap at a cycle's boundary (VT's "off", then its wait of 120 s), the rooms quiet 30 s into
  the wait (every room: device off, valve 0, duty 0, action idle), the hold in force 60 s:
  `activation_delay_held` up to the quiet step, `vt_off_held` from it, heating on with the same
  setpoint until 60 s after it, "off" written at the first step past it, then `IDLE` with
  `no_demand` and `activation_delay`. Before the bound.
- **A night setback**: VT waits, the plugin heats, the rooms with heat; at one step every room's
  duty and valve go to 0 at once, their devices off and their actions idle — the hold through the
  delay ends into the hold of "off" from that step, then off, as above.
- **Every room switched off** during VT's wait (each mode "off", whatever its last duty, valve or
  device showed): quiet from that step — the same outcome; the same with each room held off by
  VT for a window or by its central mode (its mode "off").
- The same with a room with heat again 20 s into the quiet run:
  - VT 12.1 (`vt_delay_at` moved to the call back): `activation_delay_held` again at once,
    counted from the fresh announcement — held to VT's "on" at its end, no step off, the command
    unchanged;
  - up to 12.0.0 (the announcement unchanged): held to the old bound, VT's "on" within it goes on.
- A chain of three short quiet runs, each under the hold in force: heating on all along; the
  reasons alternate, never both at one step.
- The relay path: the same three cases; the relay's command `BoilerCommand(True, None)` until the
  hold ends, then off.
- Fallback mode (no outdoor temperature): `FALLBACK` with `vt_off_held`, then off.
- The start's kept command: the recognition period ends at 40 s with VT waiting and the rooms
  quiet — the hold of "off" from 40 s, not from VT's "off" during the period; with the rooms
  calling — as today (held through the delay).
- A circuit run by other automation asking during the quiet hold: `vt_off_held`, heating on; past
  the hold, `circuit_asks`, heating still on, and no `vt_off_held` coming back at the next steps
  (`quiet_since` kept, R2).
- `no_heat_this_cycle`: a mode that may not heat, whatever else it shows; a mode that may heat
  with device off, valve 0, duty 0, action idle; with only one of the four known and showing none
  — each `True`. `rooms_without_heat`: every zone known and with no heat; a zone in "off" (known,
  S-34) — `True`.
- **Short TPI pulses under VT 12.1's cancel** (W47-D1 (b)): three rooms on a 300-s cycle, 100 s
  apart, each with a pulse of 40 s (duty 0.13); VT's count of 1, its delay 180 s, VT's helper off
  all along (no call lasts 180 s), a fresh announcement at each pulse's start; the burner burning;
  the hold in force 0, 30 and 120 s. In the gaps every device is off but every duty stays above 0:
  heating on all along, the reason `activation_delay_held` at every step, never `vt_off_held` —
  the same commands as without W47, at each hold in force.
- **One room's off part** under VT's power criterion (fact 14): its device off, its duty 0.4, VT
  still waiting: held through the delay as today.

**Negative, at every input of the rule:**

- **The zones** — not quiet, the hold through the delay as today: one zone unknown (stale, not
  started, away past its grace); a zone in its grace, whatever its last answer (R1); one of two
  zones with heat; no zone configured (decision 3's "off", as today); the recognition period
  running with every zone quiet.
- **A zone's heat** (`no_heat_this_cycle` `False`, the hold through the delay as today), each in
  a mode that may heat:
  - `device_active` `False` with a valve at 0.6 — not quiet (heat; `zone_wants_heat` says no call);
  - `device_active` `False`, duty 0, valve still open at 0.01 — not quiet;
  - duty 0, valve 0, device off, action `heating` — not quiet;
  - `device_active` `None` with a duty of 0.01 — not quiet;
  - "auto" or heat_cool with its action not heating and a duty of 0.4 — not quiet (the cautious
    side, R1);
  - none of the four known (`None` each) — not quiet;
  - a duty or opening NaN, infinite, negative, above 1, a truth value, a string — not known: not
    quiet where nothing else is known, and never read as 0;
  - mixed-up: duty 0 with valve 0.5, or device active with duty 0 — not quiet; the same zone id
    twice, one with heat — not quiet.
  And the other side: a mode that may not heat with `device_active` `True` and a duty of 0.8 —
  quiet; "auto" with its action `None`, its valve 0 and its duty 0 — quiet.
- **The case left as it is** (fact 14c, R8): the plugin heats, VT's helper off, VT's wait
  announced and not cancelled in the plugin's view (no fresh announcement), one room with heat
  (VT's threshold not reached): held with `activation_delay_held` to the delay's bound, then
  "off" at the first step past it — exactly as without W47; never `vt_off_held` there.
- **VT's wait**: not announced (`vt_delay` false) with the rooms quiet — the hold of "off" from
  `off_since`, as today; VT's delay `None`, 0, negative, NaN, infinite, a truth value — nothing
  held through it, W47 does not apply; the plugin's wait lapsing (`vt_delay` false) during the
  quiet hold — the hold of "off" from `off_since`, as today; an announcement later than now — from
  that step.
- **The hold in force**: 0 — off at the quiet step; exactly its end (`now - quiet_since ==
  hold`) — off; 180 — held to 179 s; above 180 — 180 s; NaN, infinity, a truth value, a string —
  120 s; negative — 0.
- **The bound** (W47-D2): the rooms quiet 10 s before the bound with a hold of 120 s, and
  `off_since` set so that the hold of "off" from it is over by then — off at the bound; the same
  with `off_since` set so that the hold of "off" from it still runs past the bound — held to its
  end, exactly as without W47; quiet exactly at the bound — as today.
- **The clock set back** during a quiet run: counted from that step; never longer than the hold
  in force after it.
- **What ends a hold**, each during a quiet hold with no `vt_off_held` and no heating "on"
  written: VT's helper `None` (`vt_decision_unknown`); "Stopped"; the outdoor cut-off holding; the
  boiler's fault; control off; a stale link; the flame going out; hot water starting. VT's "on" —
  `demand` at once. The flame not known — held by time.
- **Never longer than today** (R7), a seeded sweep as W46's (`test_controller_vt_off_held.py:
  715-790`), at two levels:
  - `follow_vt`, from the same state and inputs: VT's helper on, off, unknown; its wait
    announced, moved, lapsing; any `vt_quiet_since`, `vt_off_since`, `vt_wait_since`; the flame,
    hot water, any hold in force; `stopped`. With `quiet=True`, `heat` is `True` only where it is
    with `quiet=False`; `through_delay` is never `True` with `quiet=True`. ("Every zone calling"
    is no baseline at `decide`'s level: calling zones change the count, the I28 claims and the
    curve.)
  - `decide`, with quiet zones, zones with heat (calling, or a duty above 0 in the off part),
    unknown and graced zones mixed in: heating on with VT's helper
    off and the rooms quiet during a wait only while `now - quiet_since` is under the hold in
    force and the bound, or where the hold of "off" from `off_since` still runs after the bound;
    `activation_delay_held` never with the rooms quiet; `vt_off_held` never in `IDLE`.
- **A restart during a quiet hold**: a new `ControlState` — no hold, as today.
- `tests/core/test_journal.py` (W47-D3): a chain `activation_delay_held` → `vt_off_held` →
  `activation_delay_held` gives one `delay_hold` entry; `activation_delay_held` after a look with
  `demand` gives a new one (today's gap at a cycle's boundary); after a look with neither reason
  (heating off) a new one; a stored journal state without the new field reads as "not written";
  a quiet hold that ends gives one `call_off` with `no_demand`; no entry of a new kind.
- Existing tests: none changes its outcome (fact 18); one that does changes, naming W47.

### The Home Assistant layer (`tests/integration/test_control.py`, beside `:1437-1477`)

Water and relay, the stand-in VT's delay 120 s, the burner burning:

- The plugin heats, VT's "off", VT waits; the stand-in room is switched off, or its device off
  with its applied duty and valve 0 (VT's power hook with 0): within a step Control
  state `heating` with `vt_off_held`, the Heat call on, **Calling for heat** 0; after the hold in
  force, "off" written once (the gateway's CH, the relay), Control state `idle` with `no_demand`
  and `activation_delay`, the Heat call off with `call_reason` `activation_delay`, **Gives no
  heat** off; the journal one `delay_hold`, one `call_off`.
- The room with heat again within the hold, with VT's fresh event: no "off" written, the journal
  one `delay_hold` (W47-D3).
- Negative: the room's device off while its applied duty stays 0.4 (the off part of its cycle)
  — held through the delay as today, `activation_delay_held`, no "off" written, though
  **Calling for heat** shows 0; the room `unavailable` during the wait, and within its grace
  after — held as today (R1); the room's state switching between heat and none at every step
  (mixed-up) — never an "off" written before a quiet run has lasted the hold in force; VT's
  helper becoming `unavailable` during the quiet hold — off at once with `vt_decision_unknown`.
- The diagnostics download: `control.status.reasons` holds `vt_off_held` during the quiet hold.

### Real VT (`tests/integration/test_vendor.py`, VT 12.1.1 in-process, beside `:1157-1222`)

- The plugin heats on VT's call, the burner burning; VT's "off" held; VT calls again and
  announces its delay; 10 s later the room is switched off (`climate.set_hvac_mode` off): VT
  cancels with no event; the plugin stops heating at the hold in force after the room's end — well
  before the bound (the plugin's hold set short enough for the difference to show, for example
  30 s) — and stays off while VT does not call. The room on again: VT's fresh delay, announced;
  the plugin, no longer heating, holds nothing; VT's "on" after its full delay; heating on.
- The case left as it is (fact 14c): the same start, then VT's device threshold raised above the
  one room while it keeps calling: VT cancels with no event; the plugin, the room with heat,
  holds with `activation_delay_held` to the bound and then stops — as before W47 (beside the
  existing test of the cancelled delay, `:1157-1222`, which it may extend).

### J4's runner

W47.5a (`delay_hold`, `judge_held`, the wait) and W47.5b (V12) are split as W47.4a and W47.4b.

- `tests/test_j4_scenarios.py` (pure functions and fakes):
  - `room_heat`: a room `off` — `False` whatever its duty; `heat` with duty `0`, valve `off`,
    action `idle`, no device active — `False`; with a duty `0.01`, its valve `on`, its action
    `heating` or a device active — `True`; a duty `None`, `"x"`, NaN, `True`, a climate
    `unavailable` or missing — `None`.
  - `quiet`: count `0`, `"0"`, `0.0` with an empty `unknown`, VT's helper off and every room's
    `room_heat` `False` — quiet; count `1`, `"unknown"`, `"unavailable"`, `"x"`, `None`, `True`,
    NaN; `unknown` `None`, a string, a list with a room; VT's helper `on` or `unavailable`; one
    room's `room_heat` `True` or `None` (the count 0 with a duty above 0: the efc68e8c case) —
    not quiet.
  - `delay_look`'s `activation_at`: an ISO string with its time zone — that moment; one without a
    time zone, one that cannot be parsed, `None`, a number — none, and the wait runs as today.
  - `judge_held` under (b): rooms with heat at every look and `activation_delay_held` — passes as
    today; a look with `vt_off_held` while VT waits and a room's `room_heat` `True` — fails ("the
    hold ended while a room had heat"); the same with `room_heat` `None` — a note; a quiet look —
    the looks from it not judged, a note naming the duties; heating off at a look with every room
    with heat — fails, as today.
  - `quiet_run_verdict`, rule by rule: a short run held with `vt_off_held` passes; a short run
    with `activation_delay_held` after `SETTLE_S` fails; a long run ended in time passes; a long
    run held to the bound fails ("heating on after every room was off"); an "off" sent before
    `E - LOOK_S - QUIET_LAG_S` fails; a run ending between the two is not judged and says so; a
    run beginning before VT's wait is not a quiet run; a run with `E` at the bound uses the bound.
    The boundaries: a run ending exactly at `E - LOOK_S - QUIET_LAG_S`, and lasting exactly
    `E + HOLD_END_S`.
  - `delay_hold`'s wait: a fresh `activation_at` 20 s past `DELAY_S + 120` — awaited, a pass (the
    J4 failure of efc68e8c); fresh delays past `ON_WAIT_MAX_S` — fails, naming them; `activation_at`
    not shown (an older plugin, the fakes as today) — the wait as today.
  - `call_end_verdict` (W47.5b): each `NotRun` (no quiet look in time; heat stopped first; the
    hold under 30 s) and each failure; an empty list of looks is `NotRun`.
  - `DelayHA` shows `demand_count`, `unknown_zones`, `activation_at` and the rooms' climates
    (`on_percent`, `hvac_action`, `is_device_active`) and valves; the existing V6 and R19 tests
    pass with and without them.
  - `tests/test_j4_config.py` (W47.5b): `run.SCENARIOS["V12"] is vt_boiler.V12`, its role the
    gateway.
- `tests/integration/test_j4_hold.py` (the bench):
  - The bench's plugin learns W47 (`ends_on_quiet`, on by default; off: the plugin before W47),
    a room's mode `off` stops its call and its heat, a room's duty can stay above 0 with its
    device off (the off part), and Control state shows `demand_count`, `unknown_zones` and
    `activation_at`; a room's heat can end and come back at given times during VT's wait.
  - V6 and R19 pass: with the rooms keeping heat, a valve closed in its off part 9 s before VT's
    delay ends and VT's fresh delay (VT 12.1, `vt_cancels_delay`) — VT's "on" after the fresh
    delay awaited, held as today (the efc68e8c case); the same with VT's delay running on (up to
    12.0.0). They fail on a plugin that ends the hold where a device goes off while its duty
    stays above 0 (option (a)) — "no early end" —, and on one that stops heating through the
    delay.
  - V12 (W47.5b) passes on the bench since W47; fails on the plugin before W47 (held to the
    bound) and on one that ignores the hold; `NotRun` with a hold under 30 s, where the flame goes
    out at once, and where the rooms never go quiet; never a pass where the burner never burns; VT's delay,
    threshold and rooms put back after a failure.
  - V7, V8, V9, V11 still pass (their code does not change).

## J4

- **V6 and R19** (gateway, relay) run `delay_hold`, whose code changes. Their rooms stay 3 K below
  their setpoints, so under W47-D1 (b) they never bring the new rule about: they learn that VT's
  fresh delay is VT's normal behaviour (L69) and check that the plugin holds as today, with no
  early end (`judge_held`, W47.4a). Named to repeat.
- **V12** (new, gateway) switches every room off during VT's delay — the one quiet J4 brings
  about for sure under (b) — and checks the new rule (W47-D5; built only on the condition there).
  A night setback (every duty to 0 at once) has no scenario: VT's duty in the simulator does not
  drop to 0 on cue (fact 21); the core and Home Assistant tests cover it.
- **V3 and R18** (`delay_start`) hold nothing through VT's delay — the plugin is not heating when
  it begins — and their code does not change: not named. V8, V9 and V11 neither: `look()` and their
  code stay (fact 20). DB1 brings no state about.
- The relay's quiet case has no scenario of its own: the rule is the same function on both paths
  (fact 4); R19 checks the relay holds as today with its rooms keeping heat.
- The case left as it is (fact 14c: VT's threshold above the rooms calling, or its power
  threshold not reached — the plugin holds to the bound, as today) changes nothing: no scenario.
  The power-criterion case (fact 14) cannot be brought about: the simulator has no power
  criterion (fact 22).
- The pull request's "J4 impact": V6, R19 and V12 (or, without V12, V6 and R19, saying that V12
  was not built and why).

## The documents (English and Polish alike)

Written for W47-D1 (b), the owner's choice. What only option (a) needed falls away: the power
criterion's extra start (under (b) there is none), the advice to keep VT's delay shorter than the
rooms' shortest on-time (under (b) the plugin holds through the gaps of short pulses as before;
VT's own rule that a call shorter than its delay never starts a cold boiler since 12.1 is VT's,
not W47's, and the guide does not need it here), and the caveat that `vt_off_held`'s text,
"VT's central boiler stopped asking for heat" (`translations/en.json:1727`), is not literally
true: under (b) no room has any heat, so VT's count and power are 0 and its text is true.

- **User guide**, 4.6 "VT's activation delay" (`docs/en/user-guide/user-guide.md:931-960`),
  under **If the burner is already burning**, two new points:
  - **Once no room has any heat** during VT's wait — every room known, and none with a device
    on, a valve open, a duty above 0 or a heating action: a night setback, the rooms switched off
    or satisfied, windows open (VT turning them off) —, the hold through the delay ends. Heating
    goes on only for the hold of VT's "off" (4.3), shown as `vt_off_held`, and stops if no room
    has heat again. If a room has heat again within it, VT starts a fresh delay (VT 12.1 and
    later) and the hold through it goes on. A room in the off part of its cycle, with a duty
    above 0, still counts as having heat: short pulses are held as before.
  - **The case left as it is**: where rooms have heat but VT's own limit is not reached — its
    device threshold above the rooms calling, or its power threshold not met —, VT cancels its
    wait without a word and will not switch on. The plugin cannot see that: it holds to the
    end of VT's delay and 30 seconds (at most 630 seconds), then stops. Meanwhile the heat goes to
    the calling room's open valve. It does not repeat: VT starts no fresh delay until its limit
    is met again.
  - 4.3 **The hold** (`:467-486`): the sentence on the rooms calling again within the hold links
    4.6's new point. 4.7 **VT's delay at a restart** (`:971-976`): the same end applies once the
    recognition period is over.
- **Scope** §3, principle 12 (`scope.md:112-125`, and its Polish twin, `docs/pl/specification/
  scope.md:114`): "where the plugin heats as VT starts to wait its activation delay, once that wait
  is over" gains "or once no room has had any heat this cycle meanwhile, after the hold of VT's
  'off' (W47)".
- **Scope** §7 (`scope.md:986-1000`): the I23 paragraph gains W47's end of the hold, with the
  owner's decision of 2026-12-22.
- **Technical description**, the controller (`technical.md:407-425`): a step with no room having
  any heat this cycle (R1, `no_heat_this_cycle`, and why it is stricter than a zone's call: VT's
  power criterion, FGD) ends the hold through VT's delay into the hold of "off"; never longer
  than without it; the case left as it is (fact 14c).
- **Test environment** (`test-environment.md` §5): the paragraph on V6 and R19 (`:764-772`) — fresh
  delays awaited, their rooms keeping heat, held as today, no early end; V12's paragraph after
  V11's (`:820-835`); V12 in the list of scenarios that read the hold in force (`:759-760`).
- **`literature.md`**: GASTEC (2009) p. 79's row (under "Stops, breaks and the journal") adds the
  sentence of fact 24 for W47-D1 and W47-D2; Vocke (2018)'s row (`:422`) adds W47-D5.
- The scope's and the guide's Polish twins (`docs/pl/…`) change with them, same headings.
- **Diagnostics**: no document changes (fact 17).
- **The board** and **`plan-0.3.md`**: W47.0; on to "Done — Next release" once built.
- **The changelog**, `[Unreleased]`, **Fixed** (W47-D4):

  > **VT's activation delay, once no room has heat**: where the burner already burns and VT waits
  > its activation delay, the plugin still keeps heating through the wait, but no longer once no
  > room has any heat this cycle — no device on, no valve open, no duty above 0: a night
  > setback, the rooms switched off or satisfied, windows open. It then keeps heating only for
  > the hold after VT's "off" (0 to 180 s, as worked out from your installation, `vt_off_held`),
  > and stops if no room has heat again. A room with heat again within it keeps the burner on
  > through VT's fresh delay, as before, and short pulses are held as before. Before, the plugin
  > heated to the end of VT's delay and 30 s even with every room off — up to 630 s with VT's
  > longest delay. Left as it is: where rooms have heat but VT's own threshold is not reached, VT
  > stops waiting without a word, and the plugin still holds to the end of VT's delay and 30 s,
  > the heat going to the calling room. Nothing to do after the update.

## Out of scope

- What VT does: its silent cancel, its fresh delay, its thresholds.
- **Option (c), the follow-up: an event from VT at its cancel** (W47-D1). VT 12.1.1 and 13.0.0
  cancel a pending delay with no event (`feature_central_boiler_manager.py:241-249`; 13.0.0
  `:245-250`). With one event there — the same kind VT sends as it announces its delay —, the
  plugin would end the hold through VT's delay exactly when VT stops calling, whatever decides
  (VT's count, its power, or FGD), into the hold of VT's "off" counted from that event; the case
  left as it is (fact 14c) would end with it. It is a request to VT's author (the house rule:
  what the API lacks is asked of VT's author, not worked round). How it is made is the owner's:
  in his session on FGD and VT's extension points, or as an issue on VT, only with his consent.
  Nothing is asked here.
- `activation_delay` shown after the hold ends while VT 12.1 has already cancelled (fact 6): the
  plugin cannot tell a cancel from a running delay (VT up to 12.0.0, or its power criterion), so
  it keeps saying what VT announced.
- The case left as it is (fact 14c, R8): rooms with heat while VT's own limit is not reached —
  not quiet, held to the bound, heating the room that calls; bounded, never chained. Its exact
  fix is option (c), above.
- The hold of VT's "off" outside VT's wait, its length and its learning (I26.2): unchanged. Its
  samples are VT's helper going off; a quiet moment during a wait is none.
- A journal entry of its own for the quiet moment (W47-D3), a new reason (R6: under (b)
  `vt_off_held`'s text is true — no room has heat, so VT has stopped asking), a new attribute.
- Reading VT's thresholds to tell its count from its power criterion: against the owner's rule
  (VT's thresholds never for control).
- The burner statistics' cost of the holds (W7, 0.4).
- Old journal entries and history.
