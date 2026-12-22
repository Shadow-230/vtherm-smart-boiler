# Plan W47 — The hold through VT's activation delay once the rooms stop calling

Status: where this item stands is on [the board](../plan.md).

Plainly: when the burner already burns and VT's central boiler starts to wait its activation
delay, the plugin keeps heating through the wait, so the burner does not stop and start again
(I23). Today it keeps heating to the end of VT's delay and 30 s, even where every room has
stopped calling meanwhile: up to 630 s of burning with no valve open. With VT 12.1 and later each
new call starts a fresh delay, and the hold starts again with it. From now on, a moment in VT's
wait where every room is known and none calls ends that hold. Heating then goes on only for the
hold of VT's "off" in force (I26: 0 to 180 s, learned from the house), counted from that moment.
If a room calls again within it, the hold through VT's delay goes on as today; if not, heating
stops. The J4 scenarios V6 and R19 learn that a fresh VT delay is VT's normal behaviour, and a new
scenario, V12, brings the rooms' call to an end during VT's delay and checks the new rule.

## Start here

The plan is written; it waits for its critique and then the owner's approval (🔒, the house flow).
W47-D1 to W47-D5 are settled below from published sources or the house rules; the owner may
overrule each. W47-D1 rests on a fact the analysis did not name (fact 14, VT's power criterion):
the main session puts it to the owner with the plan.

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

## The owner's decisions (2026-12-22, "zgoda" to option (c))

- While the plugin holds heating through VT's activation delay (I23), a moment where every zone is
  known and none calls — the plugin's own "a zone wants heat" (`core/demand.py`), which is VT's
  "device active" where VT gives it — ends that hold. It ends into the hold of VT's "off"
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
    known, `wanted` is `None` (decision 3).
11. **The rooms are VT's counted thermostats** (`vtherm_link.py:1-19`, I12.11): the thermostats VT
    hands over whose settings say VT's central boiler counts them; a thermostat VT has not handed
    over yet is no room.
12. **VT's count criterion** counts devices active (VT's `sensor.py:867-920`,
    `base_thermostat.py:1206-1220`): for a switch, its observed state (`underlyings.py:491-496`),
    so a TPI room counts only during the on part of its cycle. Every zone known with none calling
    means VT's count is 0: VT 12.1 has cancelled its delay, and VT up to 12.0.0 will not switch on
    at its end unless a room calls by then.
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

## The rule

- **R1. The call's end.** At a step outside the recognition period, the rooms are **quiet** where
  at least one zone is known, none is unknown, and no known zone calls (`zone_wants_heat`; a zone
  in its grace by its last answer) — the same zones and the same test as **Calling for heat** 0
  with `unknown_zones` empty.
- **R2. Since when.** `quiet_since` is the first step of the present run of quiet steps while VT
  waits (`vt_delay`, VT's helper off). It is kept while both hold, whether the plugin heats or
  not, and cleared at the first step a room calls, a zone is not known, VT's helper is on or not
  known, VT no longer waits, or the recognition period runs. A start later than the step (the
  clock set back) counts from that step (`clock_start`).
- **R3. The hold through VT's delay, with the rooms quiet.** Where the hold through VT's delay
  would apply (fact 1), and the rooms are quiet, it does not: heating goes on as the hold of VT's
  "off" — the reason `vt_off_held` — while `now - quiet_since` is under the hold in force, and
  stops at the first step it is not. It never runs past the delay's own bound (I23): after the
  bound the rules of today apply, unchanged (W47-D2).
- **R4. A call back.** A room calling again while VT still waits brings back the hold through the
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

What a step shows, the water path (the relay the same without the water's reasons):

| Case | VT's helper | VT waits | Rooms | Heating | Heat reason |
|---|---|---|---|---|---|
| VT waits, the plugin heated, a room calls | off | yes | calling | on | `activation_delay_held` |
| the same, every room quiet, within the hold in force | off | yes | quiet | on | **`vt_off_held`** (was `activation_delay_held`) |
| the same, past the hold in force | off | yes | quiet | **off** | `no_demand`, `activation_delay` |
| a room calls again within it (fresh or old announcement) | off | yes | calling | on | `activation_delay_held` |
| a room calls again after heating stopped | off | yes | calling | off | `no_demand`, `activation_delay` |
| a zone not known, the others quiet | off | yes | not all known | on | `activation_delay_held` (as today) |
| the hold in force 0 s, the rooms quiet | off | yes | quiet | off at once | `no_demand`, `activation_delay` |
| the delay's bound passed | off | yes | any | as today | as today |
| VT's "on" | on | — | any | on | `demand` |
| VT's helper not known | unknown | — | any | off | `vt_decision_unknown` |
| "Stopped", the cut-off, the fault, control off, the flame off, hot water | any | any | any | as today | as today |
| the recognition period | off | yes | any | kept | `zones_recognition` |

## Decisions

### W47-D1 What "no room calls" means, given VT's power criterion

**Settled: (a)**, the owner's wording, on 2026-12-22 from published sources; the owner may
overrule it. GASTEC (2009) p. 79 (fact 24): the boiler is to be switched off once the rooms are
satisfied, and heat asked with the valves closed brings rapid cycling on the boiler's own
thermostat. The owner's rule for the hold of VT's "off" (fact 5) already weighs a start against a
burn with no call, and its length is learned from how soon the rooms call again — the same
quantity here.

- **(a) A zone's own call, as the plugin counts it** (`zone_wants_heat`). Under VT's count
  criterion it is VT's own signal (fact 12). Under VT's power criterion (fact 14), a TPI room in
  the off part of its cycle counts as quiet while VT still waits; the plugin then stops after the
  hold in force, and VT switches the boiler on again at its delay's end: one start more than today
  where the rest of VT's delay is longer than the hold in force. The user guide says so.
- **(b) Also no duty above 0**: quiet only where no zone shows a device active, a valve open or a
  duty above 0 this cycle. It never ends a hold while VT's power criterion may still call; but a
  TPI room keeps its duty for the whole cycle, so in the case this item is for — a pulse that ends
  during the delay, in mild weather — it holds as today, to the bound. The change would then act
  only where every room is satisfied for the cycle or switched off.

### W47-D2 The hold from the call's end, against the delay's bound

**Settled**: it never runs past the bound I23 set (VT's delay and 30 s from the announcement).
Where the call ends less than the hold in force before the bound, heating stops at the bound, as
today. Source: the owner's bound of 2026-12-08 (I23) and GASTEC (2009) p. 79; the house rule
"when in doubt, the more cautious option" — W47 only shortens a burn with no room calling (R7).

### W47-D3 The journal

**Settled**: its rule stays. A `delay_hold` entry is written each time the hold through VT's delay
begins (I10.6, I23.2), so a chain broken by a quiet moment and a call back writes one per link,
where before W47 one VT 12.1 chain wrote one. The hold of VT's "off" gets no entry of its own, as
W46 decided (it would crowd the journal); the step where heating stops writes `call_off` with its
reason, as today. Bounded: each new entry needs a quiet moment and a call back within the hold in
force, at most 180 s.

### W47-D4 The changelog's section

**Settled** by the house format (`CLAUDE.md`, "How a release is made", 1): **Fixed**. What the
plugin writes to the boiler changes, and the item says how it was and what went wrong: burning
with no room calling, up to VT's delay and 30 s, chained with VT 12.1.

### W47-D5 A J4 scenario of its own

**Settled: V12**, on the gateway, from H. Vocke, *The Practical Test Pyramid* (2018, already in
`literature.md`): "Make sure that the higher-level test focuses on the part that the lower-level
tests couldn't cover." The core and Home Assistant tests cover the rule; the real-VT test covers
VT 12.1.1's silent cancel in-process. Only J4 runs the whole stack on real timing, with the
simulator's burner through the hold, and V6 met the case only by chance. Condition: the main
session first reads V11's result on efc68e8c (assumed above); where V11 could not judge its hold
because the burner stopped by itself at once with every valve closed, V12 cannot either, and is
not built — V6 and R19 still judge the rule where they meet it, and the pull request's "J4
impact" says so.

## Steps

The coder works on the control path: Opus, not Sonnet. W47.1, W47.2 and W47.3 go side by side
from this plan; W47.4 and W47.5 likewise.

- **W47.0 — the board row with the plan** (main session or docs writer): W47's row in "In work",
  English and Polish (`docs/en/development/plan.md`, `docs/pl/development/plan.md`), and in
  `plan-0.3.md` a line in "The next release" (W47 stands with it as W46 does: the owner asked for
  it and named no release) and a group of its own, J, "J4's notes on `qas` efc68e8c (the owner,
  2026-12-22)"; committed with this plan (`tests/test_docs.py` asks one board row for every plan).
- **W47.1 — core** (coder; test first):
  - `core/demand.py`: a pure `rooms_quiet(demand: Demand) -> bool` — `fresh_zones > 0`, no
    `unknown`, `zones_wanting == 0` (R1). Its docstring names W47.
  - `core/controller.py`: `ControlState.vt_quiet_since: float | None = None` beside
    `vt_wait_since` (not stored); `VtFollowed.quiet_since: float | None = None`; `follow_vt(state,
    inputs, stopped=False, quiet=False)`: `quiet_since` worked out beside `wait_since` (R2); inside
    the branch of the hold through VT's delay, R3 — the hold of "off" from `quiet_since`
    (`off_held=True`) while under `hold_in_force(inputs.vt_off_hold_s)`, else "off"; nothing else
    in `follow_vt` changes (R4, R5, R7).
  - `decide`: the zones' quiet worked out before `follow_vt` from the same zones, age limit and
    grace memory as `boiler_demand` (`:856`), and `False` during the recognition period; passed as
    `quiet`; `vt_quiet_since=vt.quiet_since` kept in the state with the other VT fields
    (`:848-855`). `demand` as today.
  - Docstrings: the module's I23 paragraph (`:71-90`), `follow_vt`'s, and the comment of
    `VT_DELAY_MARGIN_S` (`:265-274`) name W47's end of the hold.
- **W47.2 — the Home Assistant layer** (coder): no code. `control.py`'s docstring that names the
  hold through VT's delay (`:103-105`) and the comment of `VT_DELAY_SLACK_S` (`:493-498`) say that
  a quiet moment in VT's wait ends that hold (W47). No translation, sensor, page or diagnostics
  change (facts 15-17).
- **W47.3 — the tests** (test writer), below: core, Home Assistant layer, real VT.
- **W47.4 — J4's runner** (main session: `devenv/j4/` is no writing role's):
  - `devenv/j4/vt_boiler.py`: `Look` gains, with defaults, `count` (Control state's
    `demand_count`), `unknown` (its `unknown_zones`) and `activation_at` (its `activation_at`); a
    new `delay_look(r)` fills them, from the same read of Control state. `look()` stays as it is,
    so V8 and V9 do not change (fact 20).
  - A pure `quiet(seen: Look) -> bool`: VT's helper `off`, `count` a finite number equal to 0 (a
    string as Home Assistant gives it; not a truth value), `unknown` an empty list. Anything else —
    missing, `unavailable`, `None`, not a list — is not quiet: the look is judged as today.
  - `delay_hold` uses `delay_look`, and waits for VT's "on" through fresh delays: the wait ends at
    the later of `DELAY_S + 120` s after VT's threshold is put back and the newest `activation_at`
    seen plus 120 s, at most `ON_WAIT_MAX_S` (5 × (`DELAY_S` + 120) s); where VT's "on" does not
    come by then, the check fails as today, naming the fresh delays seen.
  - `judge_held`, after its flame branch (unchanged): the **quiet runs** — consecutive quiet looks
    from the first look that showed VT's wait (`activation_at` or `activation_delay_held`) until
    VT's "on". For each, with `q` its first look's time, `hold` the hold in force and `bound` the
    `activation_at` in force at `q` plus 30 s: the expected end `E = min(q + hold, bound)`.
    - A run that ends (a room calls, or VT's "on") before `E - LOOK_S - QUIET_LAG_S`
      (`QUIET_LAG_S` 10 s, a control step): heating and Heat call on at every look of it; from
      `q + SETTLE_S` the reason `vt_off_held`, not `activation_delay_held`; from `SETTLE_S` after
      the run ends, `activation_delay_held` again while VT waits.
    - A run that lasts past `E + HOLD_END_S`: heating and Heat call on, and no "off" sent, at
      every look before `E - LOOK_S - QUIET_LAG_S`; an "off" sent after it; heating off at every
      look from `E + HOLD_END_S` until VT's "on"; the journal's `call_off`. The checks of today
      that want heating at every look and no `call_off` apply only up to that run.
    - A run that ends between the two: not judged; a note says why.
    - No quiet run: today's checks, unchanged.
  - **V12** (new, gateway): "the rooms' call ends during VT's delay" (I23, W47).
    1. VT's delay set to 600 s (VT's longest, `DELAY_LONG_S`), as `delay_hold` sets it; rooms
       calling; control on; heating on VT's call (up to 600 + 600 s) with the burner burning
       (`heats_and_burns`, `BURN_S`). The hold in force read (`Run.vt_off_hold`): under 30 s —
       `NotRun`, said why (with no hold, VT's "off" stops heating before the wait).
    2. VT's threshold raised (VT's "off"), put back after `min(GAP_S, hold - GAP_MARGIN_S)`: VT
       waits its fresh 600-s delay; looks every `LOOK_S` until `activation_delay_held` and
       `activation_at` are shown (60 s at most, else a failure).
    3. Every room off (`r.zones("off")`); looks every `LOOK_S` until Control state has been `idle`
       for `SETTLE_S`, or `hold + 120` s pass.
    4. Its verdict, a pure `call_end_verdict(looks, hold) -> list[str]`, raising `NotRun` where it
       cannot judge: no quiet look before `bound - hold - HOLD_END_S - LOOK_S` (the bound would
       end the hold first: no difference from today); heat stopped flowing before `E` (I26.1 ended
       it first). Else the quiet-run rules above for a long run, and heating off before the bound
       — the difference from before W47. VT's helper still off at the last look is noted (VT 12.1
       cancelled; up to 12.0.0 VT would not switch on at the end either).
    5. Put back: every room `heat` at its setpoint (`r.zones()`), VT's threshold as it was, its
       delay 0, control off. Registered with the others (`:1302`).
  - `paths.py`: R19's docstring says it awaits fresh delays and judges quiet runs.
- **W47.5 — J4's tests** (test writer), below.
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
  the wait, the hold in force 60 s: `activation_delay_held` up to the quiet step, `vt_off_held`
  from it, heating on with the same setpoint until 60 s after it, "off" written at the first step
  past it, then `IDLE` with `no_demand` and `activation_delay`. Before the bound.
- The same with a room calling again 20 s into the quiet run:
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
- `rooms_quiet`: every zone known and none calling; a zone in "off" (known, S-34); a zone in its
  grace whose last answer did not call — quiet.

**Negative, at every input of the rule:**

- **The zones** — not quiet, the hold through the delay as today: one zone unknown (stale, not
  started, away past its grace); a zone in its grace whose last answer called; one of two zones
  calling; no zone configured (decision 3's "off", as today); the recognition period running with
  every zone quiet.
- **A zone's call**, each read by `zone_wants_heat` as today: `device_active` `False` with a valve
  at 0.6 — quiet (W47-D1 (a), the power-criterion case, written down); `device_active` `None` with
  a duty of 0.01 — calling; a mode that may not heat with `device_active` `True` — quiet; "auto"
  with its action `None` and its valve 0 — quiet.
- **VT's wait**: not announced (`vt_delay` false) with the rooms quiet — the hold of "off" from
  `off_since`, as today; VT's delay `None`, 0, negative, NaN, infinite, a truth value — nothing
  held through it, W47 does not apply; the plugin's wait lapsing (`vt_delay` false) during the
  quiet hold — the hold of "off" from `off_since`, as today; an announcement later than now — from
  that step.
- **The hold in force**: 0 — off at the quiet step; exactly its end (`now - quiet_since ==
  hold`) — off; 180 — held to 179 s; above 180 — 180 s; NaN, infinity, a truth value, a string —
  120 s; negative — 0.
- **The bound** (W47-D2): the rooms quiet 10 s before the bound with a hold of 120 s — off at the
  bound, not later; quiet exactly at the bound — as today.
- **The clock set back** during a quiet run: counted from that step; never longer than the hold
  in force after it.
- **What ends a hold**, each during a quiet hold with no `vt_off_held` and no heating "on"
  written: VT's helper `None` (`vt_decision_unknown`); "Stopped"; the outdoor cut-off holding; the
  boiler's fault; control off; a stale link; the flame going out; hot water starting. VT's "on" —
  `demand` at once. The flame not known — held by time.
- **Never longer than today** (R7), a seeded sweep as W46's (`test_controller_vt_off_held.py:
  715-790`) with quiet zones added: VT's helper on, off, unknown; its wait announced, moved,
  lapsing; the rooms calling, quiet, unknown, in their grace; the flame, hot water, any hold in
  force; control off, a fault, "Stopped". At each step: heating on with VT's helper off and the
  rooms quiet during a wait only while `now - quiet_since` is under the hold in force and the
  bound; `activation_delay_held` never with the rooms quiet; `vt_off_held` never in `IDLE`; and,
  running the same steps with every zone calling, a step that heats with quiet zones heats with
  calling zones too.
- **A restart during a quiet hold**: a new `ControlState` — no hold, as today.
- `tests/core/test_journal.py`: a chain `activation_delay_held` → `vt_off_held` →
  `activation_delay_held` gives two `delay_hold` entries; a quiet hold that ends gives one
  `call_off` with `no_demand`; no entry of a new kind.
- Existing tests: none changes its outcome (fact 18); one that does changes, naming W47.

### The Home Assistant layer (`tests/integration/test_control.py`, beside `:1437-1477`)

Water and relay, the stand-in VT's delay 120 s, the burner burning:

- The plugin heats, VT's "off", VT waits; the stand-in room stops calling: within a step Control
  state `heating` with `vt_off_held`, the Heat call on, **Calling for heat** 0; after the hold in
  force, "off" written once (the gateway's CH, the relay), Control state `idle` with `no_demand`
  and `activation_delay`, the Heat call off with `call_reason` `activation_delay`, **Gives no
  heat** off; the journal one `delay_hold`, one `call_off`.
- The room calling again within the hold, with VT's fresh event: no "off" written, the journal two
  `delay_hold`.
- Negative: the room `unavailable` during the wait — held as today; the room's state switching
  between calling and quiet at every step (mixed-up) — never an "off" written before a quiet run
  has lasted the hold in force; VT's helper becoming `unavailable` during the quiet hold — off at
  once with `vt_decision_unknown`.
- The diagnostics download: `control.status.reasons` holds `vt_off_held` during the quiet hold.

### Real VT (`tests/integration/test_vendor.py`, VT 12.1.1 in-process, beside `:1157-1222`)

- The plugin heats on VT's call, the burner burning; VT's "off" held; VT calls again and
  announces its delay; 10 s later the room is switched off (`climate.set_hvac_mode` off): VT
  cancels with no event; the plugin stops heating at the hold in force after the room's end — well
  before the bound (the plugin's hold set short enough for the difference to show, for example
  30 s) — and stays off while VT does not call. The room on again: VT's fresh delay, announced;
  the plugin, no longer heating, holds nothing; VT's "on" after its full delay; heating on.

### J4's runner

- `tests/test_j4_scenarios.py` (pure functions and fakes):
  - `quiet`: count `0`, `"0"`, `0.0` with an empty `unknown` and VT's helper off — quiet; count
    `1`, `"unavailable"`, `None`, `True`, NaN; `unknown` `None`, a string, a list with a room; VT's
    helper `on` or `unavailable` — not quiet.
  - `judge_held` with quiet runs, rule by rule: a short run held with `vt_off_held` passes; a short
    run with `activation_delay_held` after `SETTLE_S` fails; a long run ended in time passes; a
    long run held to the bound fails ("heating off after the rooms' call ended"); an "off" sent
    before `E - LOOK_S - QUIET_LAG_S` fails; a run ending between the two is not judged and says
    so; a run beginning before VT's wait is not a quiet run; a run with `E` at the bound uses the
    bound. The boundaries: a run ending exactly at `E - LOOK_S - QUIET_LAG_S`, and lasting exactly
    `E + HOLD_END_S`.
  - `delay_hold`'s wait: a fresh `activation_at` 20 s past `DELAY_S + 120` — awaited, a pass (the
    J4 failure of efc68e8c); fresh delays past `ON_WAIT_MAX_S` — fails, naming them; `activation_at`
    not shown (an older plugin, the fakes as today) — the wait as today.
  - `call_end_verdict`: each `NotRun` (no quiet look in time; heat stopped first; the hold under
    30 s) and each failure; an empty list of looks is `NotRun`.
  - `DelayHA` shows `demand_count`, `unknown_zones` and `activation_at`; the existing V6 and R19
    tests pass with and without them.
  - `tests/test_j4_config.py`: `run.SCENARIOS["V12"] is vt_boiler.V12`, its role the gateway.
- `tests/integration/test_j4_hold.py` (the bench):
  - The bench's plugin learns W47 (`ends_on_quiet`, on by default; off: the plugin before W47),
    a room's mode `off` stops its call, and Control state shows `demand_count`, `unknown_zones`
    and `activation_at`; a room's call can end and come back at given times during VT's wait.
  - V6 and R19 pass: with no quiet run; with a quiet run under the hold and VT's fresh delay (VT
    12.1, `vt_cancels_delay`) — VT's "on" after the fresh delay awaited; the same with VT's delay
    running on (up to 12.0.0); with a quiet run past the hold — heating ends in time. They fail on
    the plugin before W47 where a quiet run outlasts the hold, and on a plugin that stops at the
    quiet moment itself.
  - V12 passes on the bench since W47; fails on the plugin before W47 (held to the bound) and on
    one that ignores the hold; `NotRun` with a hold under 30 s, where the flame goes out at once,
    and where the rooms never go quiet; never a pass where the burner never burns; VT's delay,
    threshold and rooms put back after a failure.
  - V7, V8, V9, V11 still pass (their code does not change).

## J4

- **V6 and R19** (gateway, relay) run `delay_hold`, whose code changes: they now await VT's fresh
  delays and judge quiet runs where the rooms' pulses bring them about. Named to repeat.
- **V12** (new, gateway) brings the call's end during VT's delay about, with every room off,
  and checks the new rule (W47-D5; built only on the condition there).
- **V3 and R18** (`delay_start`) hold nothing through VT's delay — the plugin is not heating when
  it begins — and their code does not change: not named. V8, V9 and V11 neither: `look()` and their
  code stay (fact 20). DB1 brings no state about.
- The relay's quiet case has no scenario of its own: the rule is the same function on both paths
  (fact 4), and R19 judges it where it meets it.
- The case left as it is (VT's threshold above one device, or its power threshold, and one room
  still calling — the plugin holds to the bound, as today) changes nothing: no scenario. The
  power-criterion case (fact 14) cannot be brought about: the simulator has no power criterion
  (fact 22).
- The pull request's "J4 impact": V6, R19 and V12 (or, without V12, V6 and R19, saying that V12
  was not built and why).

## The documents (English and Polish alike)

- **User guide**, 4.6 "VT's activation delay" (`user-guide.md:931-960`), under **If the burner is
  already burning**: once every room stops calling during VT's wait, the hold through the delay
  ends; heating goes on only for the hold of VT's "off" (4.3), shown as `vt_off_held`, and stops
  if no room calls again. If a room calls again within it, VT starts a fresh delay (VT 12.1 and
  later) and the hold through it goes on. With VT's power threshold set, a TPI room counts as not
  calling in the off part of its cycle: the plugin may then stop the burner while VT still waits,
  and VT starts it again at its delay's end. 4.3 **The hold** (`:467-486`): the sentence on the
  rooms calling again within the hold links 4.6's new point. 4.7 **VT's delay at a restart**
  (`:971-976`): the same end applies once the recognition period is over.
- **Scope** §7 (`scope.md:986-1000`): the I23 paragraph gains W47's end of the hold, with the
  owner's decision of 2026-12-22.
- **Technical description**, the controller (`technical.md:407-425`): the quiet moment ends the
  hold through VT's delay into the hold of "off"; never longer than without it.
- **Test environment** (`test-environment.md` §5): the paragraph on V6 and R19 (`:764-772`) — fresh
  delays awaited, quiet runs judged; V12's paragraph after V11's (`:820-835`); V12 in the list of
  scenarios that read the hold in force (`:759-760`).
- **`literature.md`**: GASTEC (2009) p. 79's row (under "Stops, breaks and the journal") adds the
  sentence of fact 24 for W47-D1 and W47-D2; Vocke (2018)'s row (`:422`) adds W47-D5.
- **Diagnostics**: no document changes (fact 17).
- **The board** and **`plan-0.3.md`**: W47.0; on to "Done — Next release" once built.
- **The changelog**, `[Unreleased]`, **Fixed** (W47-D4):

  > **VT's activation delay, once the rooms stop calling**: where the burner already burns and VT
  > waits its activation delay, the plugin still keeps heating through the wait, but no longer
  > once every room has stopped calling: it then keeps heating only for the hold after VT's
  > "off" (0 to 180 s, as worked out from your installation, `vt_off_held`), and stops if no room
  > calls again. A room calling again within it keeps the burner on through VT's fresh delay, as
  > before. Before, the plugin heated to the end of VT's delay and 30 s even with no room calling
  > — up to 630 s with VT's longest delay —, and with VT 12.1 and later each new call started that
  > again. With VT's power threshold, a room in the off part of its cycle counts as not calling.
  > Nothing to do after the update.

## Out of scope

- What VT does: its silent cancel, its fresh delay, its thresholds. A word from VT when it cancels
  a delay is VT's to give (the house rule: what the API lacks is asked of VT's author); not asked
  here.
- `activation_delay` shown after the hold ends while VT 12.1 has already cancelled (fact 6): the
  plugin cannot tell a cancel from a running delay (VT up to 12.0.0, or its power criterion), so
  it keeps saying what VT announced.
- The case left as it is: VT's device threshold above one, or its power threshold, and one room
  still calling — not quiet, held to the bound, heating the room that calls (the analysis's
  residual case).
- The hold of VT's "off" outside VT's wait, its length and its learning (I26.2): unchanged. Its
  samples are VT's helper going off; a quiet moment during a wait is none.
- A journal entry of its own for the quiet moment (W47-D3), a new reason, a new attribute.
- The burner statistics' cost of the holds (W7, 0.4).
- Old journal entries and history.
