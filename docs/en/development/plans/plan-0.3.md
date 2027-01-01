# Plan 0.3 and after — the boiler's data, where the starts come from, and what follows

Status: scope gathered on 2026-12-09 at the owner's request, from every item the repository put into
0.3 or deferred to it, and from the evidence of control's first days on the owner's real boiler.
Where each item stands is on [the board](../plan.md), not in this file, which says what each item
is. Each work item is planned in detail in a step plan of its own (`plan-0.3-<item>.md`) and built
only at the owner's word. History once built: only the ✅ of a finished item is added. Reshaped on
2026-12-14/15 by the owner's decisions (below): the heat call went to a separate plugin,
anti-cycling stays here, and more of the boiler's data came in. Reshaped again on 2026-12-15 into
small releases ("Releases after 0.2.5", below): the fixes went to 0.2.5
([`plan-0.2.5.md`](plan-0.2.5.md)); 0.3 is the boiler's data, 0.4 where the starts come from; the
order after that is set when those releases are planned.

**The numbers moved on 2026-12-27.** The version 0.3.0 went out that day with W32, W34, W53 to W55,
W57, W60 and W58's first part: the water by the circuits that call, and what goes with it. So what
this plan calls 0.3, the boiler's own data, is aimed at 0.4 on the board, and what it calls 0.4,
where the starts come from, at 0.5. The text below keeps the numbers it was written with.

**Moved again on 2026-12-28, by the owner.** 0.4 on the board is now W61 with W9, and W2 with W4: enough
water flow, and a least burn and a least pause (the least burn, W2, was dropped on 2027-01-01). The boiler's own data goes to 0.5 and where the starts
come from to 0.6, W5 counted there. W62, the low-flow warning put right,
is 0.3.1 and W58's rest 0.3.2 (the owner, the same day). 0.3.2 also takes three small things from the
boiler's data: W21's first part, W29, and the guide's recipe for IDs 113 and 114 (W21-Q1 (b), W29-Q1 (a)).
Everything else is under "Later".

**Added on 2026-12-30, by the owner:** W64, "Gives no heat" for the boiler's own pauses, into 0.3.3.

## Start here

For a session that picks 0.3 up:

1. 0.3 starts after 0.2.5, 0.2.6 and W33's release are out ([`plan-0.2.5.md`](plan-0.2.5.md),
   [`plan-0.2.6.md`](plan-0.2.6.md), the owner's decision of 2026-12-16; 0.2.6 holds W35 alone, W33
   a release of its own after it — 0.2.7, beside W36, the owner, 2026-12-18). All three are out
   since 2026-12-19, when 0.2.7 was released, and so is 0.2.8, the faults found since (2026-12-23).
   Until then only reading, the literature and the simulator work of "Releases after 0.2.5" could go
   ahead.
2. Read "Releases after 0.2.5" first: it says which item goes where. Then this plan whole, then
   scope §3 (principles 11–14) in `docs/en/specification/scope.md`: anti-cycling that acts (W2,
   W5, W8) goes against principle 12, "heating follows VT at once", or reverses I12's "VT decides
   whether to heat" (`plan-i12-vtherm-api.md`). The owner decides that later, ideally after VTherm
   Fine-Grained Demand's release (2026-12-15); 0.3 and 0.4 only read and count. The heat call (W1,
   W3) left for that separate plugin, which decides through VT ("The owner's decisions of
   2026-12-14/15").
3. The evidence is summarised under "What the owner's boiler showed". The raw notes are in
   `research/` on the owner's machine only (git-ignored; named there); a session elsewhere works
   from the summary.
4. Work in the order of "Releases after 0.2.5". Every item first gets a step plan, with the owner's
   answers to its open decisions, its tests and its J4 scenarios; then the build.

## The owner's decisions of 2026-12-14/15

- **The heat call is a separate plugin, VTherm Fine-Grained Demand**
  (`Shadow-230/vtherm-fine-grained-demand`, the owner, 2026-12-14). It decides when the house needs
  heat — which rooms count, their weights, each room's request with hysteresis, the bounded wait of
  a small room, the house's limits — and gives VT's central boiler its decision through a new
  extension point in `vtherm_api` that VT asks at each decision (VT issue #2352; pull requests to VT
  and `vtherm_api`). VT's central boiler stays the base: without that plugin it decides by its
  thresholds as today; with it, VT still sends the commands. So W1 and W3 leave this plan. Smart
  Boiler keeps following the helper VT's central boiler commands (I12, principle 12) and needs no
  change for that plugin to work.
- **Anti-cycling is boiler control and stays in Smart Boiler** (the owner, 2026-12-15: that plugin
  sees the rooms, not the boiler's starts and burns): W2, W5, W7 and W8 below (W4 and W6 dropped on
  2026-12-15), with the water temperature (C).
- **The warning that a room never calls the boiler alone moves to that plugin** (I16.3: the "rooms
  cannot call" repair, the waits at full demand, the list under the VT thresholds tile). Smart
  Boiler drops its own version when it is updated after that plugin's release.
- **Smart Boiler is updated after that plugin's release** (the owner, 2026-12-15), not before, and
  its current features are no requirement for the plugin: then the texts and analyses built on VT's
  thresholds — the call reason "rooms call, VT's central boiler does not", the start causes "VT
  calls / VT setup", the VT thresholds tile and W23 — are brought in line.
- **Any circuit layout at once** — a circuit the boiler mixes (OpenTherm CH2, EMS-ESP HC2–HC4), two
  circuits fed straight from the boiler, more mixing valves, a three-point actuator on two switches,
  a circuit's pump (W14's rest) — is the owner's second priority, scheduled later (2026-12-14).
- **More of the boiler's data** as optional signals (the owner, 2026-12-15): group F below.

## Releases after 0.2.5 (the owner, 2026-12-15)

Small releases, each with one theme and one aim, one or two sessions each. Read-only first (0.3,
0.4): they bring the evidence and touch no control. 0.3 and 0.4 are set; the order after them is
set when those releases are planned (proposal: the circuits first, the owner's second priority;
the water temperature after them).

- **0.2.5 — the fixes:** [`plan-0.2.5.md`](plan-0.2.5.md) (W18, W19, W30, W31, "experimental"
  removed, I23.5, the hot-water example automations).
- **0.2.6 — "Boiler now" (released 2026-12-16):** W35 alone, the water drawn moving again
  while the burner burns ([`plan-0.2.6.md`](plan-0.2.6.md)).
- **0.2.7 — the central heating switched off above an outdoor temperature (released
  2026-12-19, with W36):**
  [`plan-0.2.6.md`](plan-0.2.6.md) (W33; the owner's decision of 2026-12-16: Smart Boiler gets
  the function, only central heating, hot water as before, a release of its own). It reverses principle 12's "nothing holds heating against VT" for this one switch, and
  the strike of 2026-10-10 on summer/winter switching; its step plan comes first.
- **0.2.8 — the faults the documents' check found (the owner, 2026-12-21; released 2026-12-23):**
  W40, W41, W42, W43 and W44 (group G), and beside them W45 (group H): what "Boiler now" draws and
  says once the rooms stop calling, a fault the owner saw on the page on 2026-12-21. The owner asked
  for W45 and named no release: it went out with the others. So did W46 (group I, 2026-12-22): the
  reason Control state gives while VT's "off" is held, found by J4; W47 (group J) and W38, by the
  table below; and the move of the tests to VT 13.0.0 and the VTherm Dashboard 0.5.2, with the power
  threshold read as the running VT reads it (the owner's "tak" of 2026-12-22; no plan of its own,
  its row on the board). The rule of 0.3 and 0.4, "read and count only, nothing changes what is
  written to a boiler", holds for their own items, not for these fixes. The plans are ready (the
  owner asked for them on 2026-12-21). Their open decisions were settled from published sources on
  the same day, by the owner's rule: the literature first, the owner where it is silent. The one
  left to the owner, W42-D1, was decided on 2026-12-21: (a), the notice. The owner gave the word to
  build the whole plan on the same day, with several agents side by side. The order of work, one
  pull request open at a time:

  | Pull request | Items | Plan | Decisions |
  |---|---|---|---|
  | 1 | W40, a rejected outdoor sensor coming back into the heating curve | [`plan-w40-outdoor-day-mean.md`](plan-w40-outdoor-day-mean.md) | W40-D1 to W40-D4, settled |
  | 2 | W41, a mixing valve that cannot be told to close, and W42, one left as the plugin set it: the same files, W41 first | [`plan-w41-mixing-range.md`](plan-w41-mixing-range.md), [`plan-w42-mixing-hand-back.md`](plan-w42-mixing-hand-back.md) | W41-D1, W41-D2, W42-D1, settled |
  | 3 | W45, "Boiler now" once the rooms stop calling: the page only, so it may be built beside the first two | [`plan-w45-boiler-now-no-call.md`](plan-w45-boiler-now-no-call.md) | W45-D1, settled |
  | 4 | W43, the code's stale comments, and W44, the Polish label of the page's day-to-day comparison: last, as W43's comments stand in files the others change | group G below | W43-D1, settled |
  | 5 | W46, the reason shown while VT's "off" is held, with J4's check of it | [`plan-w46-vt-off-hold-reason.md`](plan-w46-vt-off-hold-reason.md) | W46-D1 to W46-D4, settled |
  | 6 | W47, J4's V6 and R19 through VT's fresh activation delay, and the guide on how the hold through VT's delay counts: nothing a user installs changes, so it goes into `qas` once finished | [`plan-w47-delay-hold-call-end.md`](plan-w47-delay-hold-call-end.md) | W47-D1 (the owner, 2026-12-22: nothing in the plugin), W47-D2, W47-D3, settled |
  | 7 | W38, the burner's modulation at the bottom of the dashboard's last 24 h (the owner, 2026-12-22: now, not in 0.3) | [`plan-w38-dashboard-modulation.md`](plan-w38-dashboard-modulation.md) | W38-D1 to W38-D6, settled; the plan approved by the owner on 2026-12-22 |
- **0.3 — the boiler's own data** (reads and shows only; aim: every signal the boiler gives shown
  and judged, the plugin's start count agreeing with the boiler's own): W24, W26, W25, W27, W28,
  W29 (group F); proposed: W21's first part (the warning before VT's safety mode), W23 (the demand
  now against VT's thresholds, after its open decision); the OTGW asking itself for IDs 113 and
  114 last, once the gateway's priority-message command is checked in its documentation.
  Planned on 2026-12-23, each step plan challenged by a critic of its own and all five against each
  other; nothing is built before the owner approves (🔒). One pull request each, in this order:

  | Order | What | Plan | Open for the owner (🔒) |
  |---|---|---|---|
  | 1 | W26, the boiler's own counters, with what the others stand on: the settings panel and the card "The boiler's own data", and the rule that keeps a signal that is only shown out of control | [`plan-w26-boiler-counters.md`](plan-w26-boiler-counters.md) | W26-Q1, the pumps' counters |
  | 2 | W25, W27 and W28: the flame's current, the highest heating water, the maker's codes and the last faults | [`plan-w28-boiler-readings.md`](plan-w28-boiler-readings.md) | W28-Q1, how much of the flame current's history |
  | 3 | W24, the boiler's electricity | [`plan-w24-boiler-electricity.md`](plan-w24-boiler-electricity.md) | W24-Q1, the current |
  | 4 | W29, the gateway's restarts, and IDs 113 and 114 | [`plan-w29-gateway-health.md`](plan-w29-gateway-health.md) | W29-Q1, who asks the boiler |
  | 5 | W21's first part, the warning about a silent outdoor sensor | [`plan-w21-vt-safety-warning.md`](plan-w21-vt-safety-warning.md) | W21-Q1, when to warn; W21-Q2, whether W23 goes into 0.3 |
- **0.4 — where the starts come from** (observes only; aim: every start and burner minute of a day
  with its cause, and what anti-cycling would have saved counted): W10, W7, and the "would have"
  counts of W2, W5 and W8 — W5's from the starts where the burner lit again while VT kept calling
  (`core/starts.py`). Before it, beside 0.3, the simulator learns VT's power criterion with planned
  duty, demand below a valve's opening, a bypass, a floor zone on a long relay cycle and the hook's
  timing.
- **Later, the order set when planned:**
  - a second circuit through the boiler — OpenTherm CH2, EMS-ESP HC2–HC4, two circuits fed straight
    from the boiler —, with W32 (the water following the emitters that call, in any layout);
  - more mixing valves and pumps (W14's rest);
  - the water temperature: W11's successor after its analysis, W12, W13;
  - the thermostat-like mode: W15 with W16, then W17;
  - the boiler known better: scope's S-60 read-only items (MemberID and supported messages, the
    condensing indicator, the installer settings read), the gas estimated from the boiler's power
    where no gas rate is given;
  - the advisor (suggestions with their measured effect, the heating threshold by regression,
    heat-up time after a setback), with I23.6;
  - water-side learning (the curve's shift, then its slope), then the forecast for slow circuits
    (`docs/en/development/plan.md`, the "Later" row);
  - **no monitoring mode for the whole plugin** (the owner, 2026-12-15: Smart Boiler controls; an
    off or suggest-only choice only per automatic feature, e.g. automatic curve changes). When it
    is built: an installation on "Monitoring only" gets a notice after the upgrade and writes
    nothing to the boiler until a control mode is chosen; "Control on" stays, as the stop that hands
    the boiler back at once, on by default after the setup; the forced cases (a write path through
    a cloud service, no checked device file) stay blockers.
- **After the release of VTherm Fine-Grained Demand (FGD):** Smart Boiler brought in line (its "rooms cannot
  call" warning removed, the texts and analyses on VT's thresholds, W23). The owner's decision of
  2026-12-26: this is made after 0.3.0, together with FGD's release. While FGD controls, the
  section "VT thresholds" stays, with a note that Fine-Grained Demand decides about the boiler
  and those thresholds act only where it does not work. "Rooms that cannot start the boiler
  alone" and its repair notice go, as they are worked out from VT's thresholds. Smart Boiler
  does not repeat what FGD's tiles show: who calls, why, and the sum. Where FGD is absent, waits or
  does not work, the section stays as it is, told by FGD's entity, not by its installation.
  To check before coding (FGD as its project told it on 2026-12-26): domain
  `vtherm_fine_grained_demand`; the main `binary_sensor` with unique id `<entry_id>_heat_call`,
  found by domain and unique id, never by name; it decides only where its attribute `control` is
  `active` and its state is on or off (else waiting, unsupported, taken or not_configured; state
  unknown: VT's thresholds decide); it removes the dashboard tile
  `core_central_boiler.widget.boiler_power`, by which Smart Boiler's tile is placed, and replaces
  `...widget.boiler` and `...widget.thermostat`, so the dashboard is viewed with both plugins;
  Smart Boiler does not register in VT as a decider nor use FGD's WebSocket command; FGD needs a
  VT with its change 2358, not in VT up to 13.0.2.
  **Changed by the owner on 2026-12-27**, before 0.3.0: FGD is now Zone Boiler Demand (domain
  `vtherm_zone_boiler_demand`), and where it is set up and not disabled Smart Boiler does not check at
  all whether a room can call alone: no list, no repair, no advice to raise VT's thresholds, told by
  its config entry, whatever it decides now. No note is added to the "VT thresholds" section.
- **After FGD's release too: fewer starts** — W5,
  W2 and W8 acting, opt-in and off by default — only once the owner has decided whether Smart
  Boiler may hold the burner against VT's call (principle 12; the owner, 2026-12-15: later,
  ideally after that plugin), on 0.4's counts and the simulator; W21's second part, with VT's
  author.
- **W60, a safety close always goes out** (the test bench found it at MV4; the owner's yes, 2026-12-26: before
  the next release candidate). A mixing valve run by position was told to close only where the last position
  written was above 0 %, so one opened by hand, by another automation or by its controller's restart
  after that was not closed when its water ran too hot, nor when its sensor was lost; the alarm came, and with a
  reading the boiler's water was capped some 3 minutes later. In every release since 0.2.3. Now 0 % is
  sent at every safety close and repeated each minute while it lasts, and with the sensor lost the boiler's
  water is held at the circuit's highest where the valve's last reported position is above 5 % after 3 minutes.
  A close that failed is sent once the valve is back, also where its circuit calls for nothing by then.
  A valve opened by somebody while its circuit calls for nothing and the water is not too hot stays as it is.
- **W59, a room calls when VT says it heats** (the owner, 2026-12-26: on the list for later, not for the
  release in the making): one rule for every house, whatever the thermostat's type and the circuit.
  W32 brought it to the rooms shown as calling and to the choice of the water (`zone_calls`), for
  VT's direct valve control; VT's older "device active" (`zone_wants_heat`) still decides for a
  circuit run by other automation, which asks for the boiler through its rooms, and for the notice
  that the boiler does not heat because its relay stays off while control is off.
  The risk: with a circuit run by other automation and heads whose valve VT sets itself, the boiler
  could start more often for a room nearly warm. To check before it is built: the number of starts,
  and whether VT's minimum opening and flow are enough or Smart Boiler needs a guard of its own.
  To be tried on different houses: every type of thermostat VT has, with other automation and
  without, small boilers and large.
- **Without a number:** other switches (a valve entity as the heating's switch, relay commands
  beyond a switch), if a user asks; the control bench, [`plan-b0-bench.md`](plan-b0-bench.md), a
  repository of its own, holding nothing up.
- **Parked:** hot-water charging and control (the owner, 2026-12-15: nothing gained for the boiler
  over the user's automation; back if testers ask; the example automations are in 0.2.5); MCP's M4
  (deferred entirely, 2026-12-15); the issues to SmartPI's author (°F) and VT's author (the safety
  state); more devices built in; device templates T1 (testers) and T12 (the owner starts it);
  `DASHBOARD_VERSIONS` (when the dashboard moves into VT).
- **Dropped (2026-12-15):** W6 (it says why); W4 and W15 too, until 2026-12-28 (back with W2 and W16). **Done:** the Marketplace's default list
  and VT's plugin list (the owner).

## Where 0.3 comes from

- **The releases table** (`docs/en/development/plan.md`, the 0.3 row: "Anti-cycling and the
  thermostat-like mode", aim "fewer starts, same comfort") and its section "Before 0.3".
- **The owner's decisions of 2026-12-06 to 2026-12-09**, after control's first run on a real boiler
  (from 2026-12-08): the minimum burn, "Gives no heat" held, the heat call, the valves through the
  pump's overrun, the flow diagnostics, the hold's cost (`plan-i25-hot-water-setpoint.md`, `plan-i26-off-hold.md`).
- **The owner's decisions of 2026-12-14/15** (above).
- **Older decisions** that named 0.3: decision 13 (duty cycling, the user, 2026-09-27;
  `plan-0.2.2.md`), the thermostat-like mode (`plan-i8-boiler-forms.md` G, 2026-10-10), the wall thermostat
  as a fallback (`plan-i8-boiler-forms.md` I1), the "apply" mode of the lowest water temperature
  (`plan-0.2.2.md` decision 2), circuits behind a mixing valve (S-42), K4's proposals of
  2026-11-17 (`docs/en/development/plan.md`, "Before the first release").

## What the owner's boiler showed (2026-12-08/09)

Read-only analyses by the session with access to the owner's Home Assistant, on 0.2.3-beta.6 and
beta.7 against two weeks of the owner's earlier logic. One installation: an OpenTherm Gateway over
MQTT, stand-alone, radiators and underfloor on one circuit, VT 12 with SmartPI 1.0 in every room,
VT's central boiler on a power threshold with an activation delay of 120 s.

- **Starts are not the problem there.** About 1.7 starts an hour with a median burn of 17 min, well
  inside J4's criterion (6 an hour with a median of 10 min).
- **Gas:** no proof that the plugin burns more; the first night's "+25 %" rested on a wrong
  baseline (the earlier logic burned 94–97 % of VT's call time, not 76 %).
- **The hold of VT's "off"** (120 s) bridged 1 of 36 offs, as VT's activation delay is as long as
  the hold, and burned about 2 min 19 s after every off; it also lit the burner after VT calls of
  4–23 s. I26 (the next beta) holds only while the flame burns and learns the hold's length; there
  it stops the burner at once.
- **VT's thresholds:** VT compares the sum of each room's power times its duty with one fixed
  threshold. A small room (0.3 kW against 0.8 kW) never calls; a large room at a 5–25 % opening
  gives VT 85–425 W and waits; the sum crosses the threshold back and forth. Short calls that lit
  the burner for 1–3 min appeared mostly after a change of SmartPI's options that morning — check
  their cause again on quiet days before W2 is designed.
- **The boiler pump's overrun** (measured from the boiler's smart plug): 244 s after heating (a
  fixed timer, 233–247 s), about 35 s after hot water, none of heating's overrun when VT stops during
  a hot-water charge; at about −10 °C and below the pump ran between calls without a break (most
  likely frost protection). Most valves were already closed before the flame went out; the pump
  pushed about 750 kg/h, most of it through the bypass; the heat the rooms would gain by valves held
  open was under 0.4 % there. Temperature alone finds the overrun's end only roughly (a median error
  of 23 s, up to 150 s); a timer from the flame going out is within 11 s.

## Work items

### A. Anti-cycling (the heat call left for a separate plugin)

All of these change when the burner runs, against principle 12 or I12. They are designed together,
in the simulator first, with the owner's decisions at the start. W1 and W3 went to VTherm
Fine-Grained Demand on 2026-12-14 and are kept here as the record.

- **W1 → VTherm Fine-Grained Demand (2026-12-14). The heat call: the plugin's own approach to VT's
  thresholds** (the owner, 2026-12-09:
  "better than VT's"). To weigh:
  - a room calling by its own need after a bounded wait — its shortfall and how long it waited,
    whatever its power;
  - the total with two thresholds and least on and off times (W3);
  - the heat owed counted over time against what one minimum burn delivers (W2).
  Hard limits: VT's "Stopped", its central mode, a boiler fault, control off. To decide: whether
  the plugin's call replaces VT's helper (which reverses I12) or adds to it — the coding session's
  recommendation of 2026-12-09: add to it first (VT's "on" always obeyed, the plugin also calling
  for a room that waited too long, and not starting for a very short call), replace only if beta
  data show that is not enough —; and a request to VT's author. The rooms that often wait at part
  of their demand have no repair yet; only the page's VT thresholds tile shows them.
- **W2 A minimum burn** once the burner lit for VT's call, about 6–10 min, never against VT's
  "Stopped", a fault or control off (the owner, 2026-12-09). It reverses the user's removal of the
  anti-cycling timers on 2026-09-25 (`plan-0.2.1.md`) and SAT's 3-min minimum burn listed as "not
  taken" (scope §8): the owner's later decision stands; scope §8 and §11 follow it.
  **Moved by the owner on 2026-12-28** to 0.4 on the board, where W61 is, after VT's discussion #2309, whose point 2 asks for a least time on and a least time off; "for
  now as a fixed value" (the owner, the same day).
  - **Settled by the owner** (2026-12-28): a least burn and a least pause, both off by default, each a fixed
    number the user sets, nothing worked out by itself. W4 comes back with it.
  - **Put to the owner the same day, with no objection:** the plugin acts, it does not only count; and the
    safeguards go before the least burn: the boiler stops when the valves close (W61's too small sum of
    openings) or the water gets too hot. Proposed beside them: a boiler fault, VT's "Stopped", control off.
  - **To settle in its step plan:** a least burn keeps the burner on after VT stopped calling, when the
    valves may already be closing, and a least pause keeps a cold room waiting: scope §3, principle 12,
    rules out both today and changes with the code. How Versatile Thermostat is told of the pause, so that
    Auto-TPI does not learn from it, as in W61.
  - **Dropped by the owner on 2027-01-01** (`plan-w61-enough-flow.md`): a sure least burn would need the heating, the call and the
    valves forced, and the boiler's own thermostat still ends most short burns. W4, the least pause, stays.
- **W3 → VTherm Fine-Grained Demand (2026-12-14). Hysteresis on the heat call** (K4, 2026-11-17;
  ASHRAE Guideline 36): part of W1.
- **W4 Back with W2 (the owner, 2026-12-28), dropped on 2026-12-15. The restart pause** of 3–5 min after a heating stop (K4,
  2026-11-17). Tried on the simulator at I13.6 (2026-11-26) and not built: it cut no start; the
  plugin's advice is a longer VT cycle (10–15 min). It comes back as a fixed
  number, off by default (W2, above), for the houses that need it.
  Still open in scope §11: whether a boiler's own timer acts after an OpenTherm "heating off", and
  rooms with fan convectors.
- **W5 Duty cycling and a starts budget** (decision 13, the user, 2026-09-27): decided with W2 (W4
  dropped). It serves a boiler too strong for the load that lights and stops by itself while VT
  keeps calling (the 32-second burns of 2026-12-15), which a minimum burn of the call does not
  cover; 0.4 counts those starts first (`core/starts.py`, "the burner lit again while VT kept
  calling"). It stays a count, in 0.6 on
  the board (2026-12-28).
- **W6 ✅ Dropped (the owner, 2026-12-15). "Gives no heat" held a few minutes after heat comes,** so
  a zone algorithm learns on real heating periods only (the owner, 2026-12-09, after SmartPI's
  author's view). SmartPI 1.1 does it itself: it holds its integral for its dead time after
  "heating unavailable" ends, and no longer pauses its learning on that entity — it counts zero
  power.
- **W7 The hold's cost in the burner statistics:** the burner minutes spent in holds and the starts
  they saved (`plan-i26-off-hold.md`, "For 0.3").
- **W8 The zones' pulses known ahead** (an idea of 2026-11-22): VT tells a feature manager when
  each zone's cycle starts and how long it heats (`async_on_underlying_power`), so a short gap
  between two zones could be told from a real end of demand. Its gain is measured in the simulator
  first; it may serve the hold of VT's "off" (I26) and W2 — anti-cycling, so Smart Boiler's
  (2026-12-15).

### B. Hydraulics and the pump

- **W9 Valves kept open through the boiler pump's overrun** after a heating burn (the owner,
  2026-12-09): the pump does not push against closing valves (less wear), an installation leans
  less on its bypass, and the boiler's last heat reaches the rooms; the gain differs from house to
  house. Before it is designed, the literature and the makers' publications on a pump's overrun,
  bypasses and pumps against closed valves are read, as for I13.
  - **Which valve, and from when** (the owner, 2026-12-28, after VT's issue #2367): where VT would
    close the last open valve on the boiler's water while the burner still burns for heating, that
    valve is held open already then, until the pump stops; while another valve stands open, nothing
    is held. With W61's guard on, as many valves as its least sum needs (the owner, 2026-12-28). In place of a hold from the flame going out: most valves were closed before it where
    this was measured, and the hook below is asked only when VT writes a valve, so a valve already
    closed would stay closed.
  - **Until when:** with a signal of the pump running picked, until the pump stops, with a longest
    time beside it; without one, a set time from the flame going out, or from the relay's "off"
    where the flame is not known; with none of the three, no hold. "Heating active" (`ch_active`)
    does not count as the pump's signal here: it may go off before the pump stops. A new call ends
    the hold. Heating only — not after hot water, not while the pump runs on in frost. The set time
    is a setting, or measured where the user picks the boiler's power (W10).
  - The plugin reads the pump from the entity the user picks, as today. Nothing about the pump goes
    to VT: neither `vtherm_api` 0.15.0 nor VT 13.0.2 has a place for it, and none is needed.
  - Through `vtherm_api`'s valve write hook (`async_before_valve_write`, since 0.14.1), only for an
    `over_climate` whose valve VT regulates directly; not for switches or `over_valve`. VT 13.0.2
    calls it (read in its code, 2026-12-28).
  - **To settle in its step plan:** how a held valve is let go at the hold's end, when VT has
    nothing to write; what counts as open for a valve that lets no water through at a small opening;
    and the condition below on a room above its setpoint, as the last valve closes mostly because
    its room is warm — how far above it the hold may go on.
  - Opt-in, off by default; never against an open window, VT off or "Stopped", the boiler heating
    for other rooms, or a room above its setpoint; its effect on a zone algorithm's learning
    measured (SmartPI 1.0's "disturbance" input may hold it).
  - Never offered as a replacement for a bypass the boiler's maker asks for: on any failure the
    valves follow VT.
  - Kept by the owner on 2026-12-15, with a narrow exception in scope §9 (written by 0.2.5's W19):
    its aim is the pump (less wear) and the bypass, not gas. With W61, in 0.4 on the board, since
    2026-12-28; W10's count of how often the pump runs on against closed valves comes after it.
- **W61 The boiler starts only with enough valves open: a least sum of openings** (the owner's idea,
  2026-12-28, after VT's discussion #2369; written down only, nothing built). An installation with no
  bypass has little water flow while one or two valves are barely open. Today the plugin only warns, and
  only once every valve is at 5 % or less for 5 minutes (`low_flow`; 15 until 2026-12-28, 5 by the
  owner's decision of that day, for now: W61 is what follows it, and its behaviour is put right here).
  - **Settled by the owner** (2026-12-28):
    - Two settings: the boiler may start above X % and stops below Y %. The two may not be equal; read
      so: Y must be lower than X, and the form refuses anything else.
    - The plugin holds the boiler off by itself, in every house, with Zone Boiler Demand or without it.
      Scope §3, principle 12, rules that out today; the exception is written there with the code. W2, W5
      and W8 stay open.
    - The limit always holds, with no way round it. What follows: a room that calls alone and does not
      reach X gets no heat until other valves open, and may stay cold, in frost too. The form says so
      where the guard is switched on.
    - The pump's overrun: with the guard on, as many open valves are held as the least sum needs, until
      the pump stops; with it off, the last open valve alone, as W9 has it.
    - The plugin gives out, for other plugins, the limit from which it lets the boiler start, with
      whether the boiler may start now, the reason and the sum now.
    - Offered only from the VT release that asks a decider, 13.1.0, so that Auto-TPI does not learn from
      cycles the guard left without heat. With an older VT the guard is not there. VT 13.1.0 was still a
      pre-release on 2026-12-28: W61 cannot go out before it is released, and moving the plugin and its
      tests to it needs the owner's yes of its own.
    - It goes out in 0.4 on the board, before the boiler's own data, and W9 with it.
  - **The owner's question: can Versatile Thermostat be told "no heat, though you call"?** Read in the
    code on 2026-12-28, not run:
    - **VT 13.0.2: no.** Auto-TPI skips a cycle only where VT's own central boiler was off all through
      the zone's heating phase (`_central_boiler_ran`, `was_on_between`), and VT counts its boiler as on
      from its own command, not from the boiler. `vtherm_api` has no place for "the boiler gives no
      heat". Auto-TPI also skips a cycle at a detected heating failure or at power shedding, but those
      belong to another plugin and to VT; taking their place would report a fault that is not there.
    - **VT 13.1.0** (a pre-release on 2026-12-28; `vtherm_api` 0.15.0): **yes, through the decision
      itself.** A plugin registered as the central boiler's decider answers "do not heat" (`False`) while
      the valves are too little open, and "decide by your thresholds" (`None`) otherwise. VT then turns
      its boiler off itself, and Auto-TPI skips the cycles without any heat; a cycle in which VT's boiler
      was on for a part still counts, as today. No change in VT is needed, and it works without Zone
      Boiler Demand. VT's activation delay begins anew at each return.
    - **With Zone Boiler Demand:** VT takes one decider, and that plugin is it. It has to read Smart
      Boiler's result and answer "do not heat" itself: a change on its side. Until it does, Smart Boiler
      holding the boiler alone leaves Auto-TPI learning from cycles without heat.
    - **SmartPI: works today,** where the user picks the plugin's sensor "Gives no heat" as its "Heating
      unavailable entity": SmartPI counts no power delivered and holds its integral. The guard needs
      a reason of its own there.
    - The outdoor cut-off (W33) holds the boiler while VT calls already today, so Auto-TPI may learn
      wrongly there too; the same answer to VT would cure it.
  - **Proposed, not decided:**
    - Off by default, for any house and boiler.
    - Outside the overrun the plugin never forces a valve open, to warm other zones or for the sum.
    - Smart Boiler works out the sum; Zone Boiler Demand only reads the result, answers VT by it and
      shows the reason. There it is planned after its 0.1, for now as an action of that plugin. The two
      projects agree on its form.
  - **To settle in its step plan:**
    - **the time to react and the two limits, on real values** (the owner, 2026-12-28): the makers' least
      flow and pump overrun, and how often each time would act in the simulator, in houses on relays, on
      valves and mixed; apart while the burner burns, where no flow is the worse, and in the overrun.
      The warning's 15 minutes came from one boiler seen running its pump on for so long
      (`core/alarms.py`, 2026-09-25): an ATAG Q25S, status "pump overrun" for about 15 minutes after
      heating was switched off, one user's report (GitHub, `diyless/opentherm-thermostat`, issue 74).
      The 5 minutes are a choice for now. Known so far: overruns differ widely, about 3 minutes in VT's
      issue #2367 and about 15 on that ATAG, so one fixed time misses the first and warns on the second
      wherever every valve closes; the simulator's 5 minutes are an assumption;
    - the plugin as VT's decider: until now it was not to register as one ("After the
      release of VTherm Fine-Grained Demand", above); how it gives way to Zone Boiler Demand, and what holds while neither
      answers;
    - the sum falling below Y while the boiler heats: stop at once or after a wait, so that the guard
      itself does not make the boiler start more often; the plugin's hold of VT's "off" must not keep
      the burner on then;
    - the hold's limits, as in W9: VT's hook is asked only when VT writes a valve, so it can keep a valve
      open but not open a closed one, and only for an `over_climate` whose valve VT regulates directly;
    - how the user learns that a room waits for the limit;
    - zones that give no opening in percent: relays, and thermostats VT does not regulate the valve of;
    - an opening not known or out of date;
    - small openings that let no water through (in #2369 water flows only from 11–22 %): whether they
      count, and from what opening.
  - Never offered as a replacement for a bypass the boiler's maker asks for: the sum of openings only
    stands in for the flow, which depends on the valves, the pipes and the pump.
- **W64 "Gives no heat" also in the boiler's own pauses** (the owner, 2026-12-30), built, for the next release:
  [`plan-w64-boiler-pause.md`](plan-w64-boiler-pause.md). SmartPI 1.2.1 makes up for pauses of the boiler shorter than 30 minutes that this sensor shows.
  The sensor does not show the ones the boiler makes by itself: VT calls, the burner is off and the
  pump stands. Whether a room then goes above its setpoint is SmartPI's to handle, not the plugin's
  (the owner, the same day). It uses the pump's signal the plugin has today and waits for nothing of W9.
  It is built behind one switch for the whole boiler, off by default ("Count the boiler's own
  pauses"), and the pump's signal counts only once it was seen running on after a burn.
  W61, W2 and W4 will hold the boiler off themselves: each gives the sensor a reason of its own, and
  each counts with SmartPI opening the valves further after short pauses.
- **W10 The flow diagnostics** count the pump's overrun and its running on in frost; the boiler's
  power from a smart plug may be picked as the pump's signal (about 20 W for the pump there).
- **W62 The low-flow warning reads the valves as they stand** (the owner's yes, 2026-12-28: a fix of its
  own, before W61). The warning (`low_flow`) only informs; control does not change, nor do its limit of
  5 %. Its wait was 15 minutes; after W62 was built the owner made it 5 (2026-12-28), fixed, with no setting:
  15 is too long. A pump that runs on longer than 5 minutes after the burner with every way closed now raises
  it too; W61 looks at the warning's behaviour again.
  - **The fault, in 0.3.0** (checked on 2026-12-28 with VT 13.0.2 itself, for an `over_climate` whose valve
    VT regulates and for an `over_valve`): the plugin takes for a valve's opening the share VT's power
    hook tells (`applied_on_percent`). VT turns that share into the opening it writes by the valve's own
    settings, after the hook's value is fixed:

    | VT's setting | VT's share | The valve | The plugin saw | So |
    |---|---|---|---|---|
    | maximum closing 90 % | 0 % | 10 % | 0 % | a false warning |
    | minimum opening 15 % | 2 % | 17 % | 2 % | a false warning |
    | opening threshold 10 % | 8 % | 0 % | 8 % | no warning where one is due |

    And one room that gives no opening — a relay, or one off since Home Assistant started — turned the
    whole warning off.
  - **What is built:**
    1. **A way for the water of its own** in a zone's state (`ZoneState.water_path`, 0 to 1, `None` not known),
       read in `vtherm_link.py` for the warning only. `valve_open` keeps its meaning, VT's share: control,
       the choice of the water, the rooms' history and the analyses read it as before.
    2. **A valve:** the state of the valve's own entity, over its `max` attribute (100 where it gives none) —
       the number VT writes, named in the thermostat's `entry_infos`: `underlying_entity_ids` for an
       `over_valve`, `opening_degree_entity_ids` for an `over_climate` with `auto_regulation_mode`
       `auto_regulation_valve`. A reading that is unavailable, no number, below 0 or above its `max` is not
       known. Of several valves the widest counts; with one of them not known, only an opening above 5 % on
       another one is told, else the room is not known.
       Why the entity and not `vtherm_api`'s `async_after_valve_command`: that hook tells the opening sent for
       a regulated valve only, never for an `over_valve`, and nothing for a room VT writes nothing to; and with
       an `over_valve` and a maximum closing of 90 % VT held 10 % for its command while the valve, closed since
       the start, stood at 0 %: VT sends nothing while its own command does not change. `valve_diagnostics`
       says only whether a valve is active, with no percent.
       The entity is the user's own device, read from Home Assistant as the room thermometer, the window sensor
       and the humidity sensor are.
    3. **A relay** (`over_switch`): open (1) while VT says a device is active (`is_device_active`, which knows an
       inverted relay); closed (0) while VT has started the thermostat, says none is active, and every relay it
       drives reads its own "off" (`inverse_switch_command` in `entry_infos` turns it round); else not known.
       VT says "none active" also of a relay it cannot read, so its word alone is not enough. A device that is
       no `switch` or `input_boolean` tells nothing.
    4. **Which zones can tell at all** (`ZoneState.water_path_told`): by the thermostat's type and the entities its
       settings name, never by the reading of the moment. A thermostat head with no opening — a plain
       `over_climate` — cannot, and leaves the warning inactive, as before. A valve or relay lost for a while no
       longer makes it inactive: the warning holds its state for an hour, then is unknown (`settle`).
    5. **An open way settles it:** one room known to stand above 5 % clears the warning, whatever the others
       give; only without one does a room that is not known leave it not judged. Until now a lost valve kept
       its last share, so without this a warning would stay on for an hour with a valve wide open. A valve
       that drops out for a moment starts the wait again, as every gap in what is judged does. A pump
       known to stand still settles it too, whatever cannot be read: as in 0.3.0, a lost valve does not keep a
       warning on once the pump has stopped.
    6. The rules are pure, in `core/water_path.py`: `valve_reading(state, maximum)`, `widest_valve(openings)` and
       `relay_path(active, started, states, inverted)`, each 0 to 1 or `None`; the link only reads.
    7. The texts say it in both languages: "Every zone's valve opening or relay state", "A zone whose valve
       or relay cannot be read now", and the help text of **Bypass or low-loss header**, which names a
       radiator outside VT too.
  - **What it changes for a house with relays:** the warning works there for the first time. Where water has a
    way the plugin does not see — a radiator outside VT, an automatic bypass — it warns falsely until
    **Bypass or low-loss header** is ticked, or the open radiator is marked as outside the boiler on purpose.
    The documents and the changelog say so.
  - **Tests.** Core: the warning by `water_path`, a zone's share beside it ignored; relays; one not known, alone
    and beside an open one, with the warning on before. The link, each input wrong, missing and mixed up: text,
    NaN, infinity, below 0, above `max`, a `max` that is no number or 0, unavailable, missing; no list, an empty
    one, one of several lost beside a closed and beside an open one; a relay unavailable, on while VT says no
    device is active (not known), inverted; VT not started. Integration: the warning raised and cleared with relays
    and valves together, held while a valve is lost; a boiler under control gets the very same writes whatever
    `water_path` reads. **With VT itself:** the three rows above and a plain valve, for both kinds of valve, the
    valve opened first, then the demand gone; an `over_valve` never written to; a relay off, on and unavailable;
    the warning itself on and off by them.
  - **The guards' record:** the new reads in `tests/test_vt_boundary.py`, with whose entities they are; the
    rooms' valves and relays beside the thermometer and the window sensor in `CLAUDE.md`.
  - **Documents:** the changelog; the user guide (the alarm, **Bypass or low-loss header**, a zone outside the
    boiler on purpose), the scope, the technical document, with their Polish twins; the board.
  - **J4:** no scenario raises this warning. The test instances' rooms are switches with the pump's signal, so
    it is active there for the first time: the scenarios that require no alarm at all now cover it too.
  - **Proposed, not decided, and not changed here:**
    - a plain thermostat head still leaves the warning inactive for the whole house;
    - an overrun shorter than the 5 minutes never raises it;
    - one valve at 6 % keeps the warning off, though many valves let no water through there; so does a relay
      on for seconds in each cycle, though a floor's actuator hardly opens then;
    - a J4 scenario that raises and clears the warning;
    - the rooms' history and the analyses still take VT's share for the opening;
    - W61's sum needs this reading (`water_path`), not VT's share;
    - a valve entity whose own `min` is above 5 % never reads closed, so the warning stays off there: its lowest
      may really let water through.

### C. The water temperature

- **W11 What replaces the comfort correction, if anything** (I22.21; not offered since
  2026-12-08, it did not meet its aims). A separate analysis decides: the prompt for it is
  `research/2026-12-08-prompt-comfort-correction-analysis.md` (git-ignored; its first look beside
  it). K4's proposal 7 sketches a successor: only from rooms at full demand for whole cycles, past
  a dead band, from at least two rooms, 1–2 K at most. Re-enabling it is the owner's decision.
- **W12 A slower fall of the water near its floor,** tested in the simulator.
- **W13 The "apply" mode of the lowest water temperature** (decision 2, the user, 2026-09-27):
  learns within the band, each step checked to cut short burns, a step back where it did not —
  once the simulator shows it helps.
- **W14 Radiators and underfloor behind a mixing valve:** moved into 0.2.3 as I28
  (`plan-i28-mixing-control.md`, the owner, 2026-12-09); what I28 leaves out — the three-point actuator on
  two switches, the circuit's pump — stays here.
- **W32 The water follows the emitters that call** (the owner, 2026-12-16): in any layout where
  high- and low-temperature emitters share the boiler's water — radiators and underfloor heating,
  low-temperature radiators, fan convectors, a towel rail —, the boiler gives the water the
  lowest-temperature group needs while only that group calls, and raises it to the water of the
  highest-temperature group calling as soon as one of its rooms calls. I28 does this already for a
  floor behind a mixing valve the plugin runs: the boiler's water is the highest need among the
  circuits that claim it, held for a while after a circuit's last call so it does not swing at each
  TPI cycle (`core/controller.py`, I28.3). W32 makes it the rule for every layout, with mixing
  valves and without (the owner, 2026-12-16): circuits fed straight from the boiler, emitters of
  both kinds in one circuit, circuits behind a fixed valve or one run by other automation, circuits
  the boiler mixes. To
  decide in its step: how the plugin knows each room's water need (a circuit per emitter group, or
  a room's own emitter type and curve); the hold between two waters; a low-temperature emitter fed
  at the higher water only behind its own protection (a fixed thermostatic valve, a limiter), as
  scope already says of an unmixed floor (EN 1264; the confirmation above 55 °C, I22.18).

### D. The thermostat-like mode

- **The second way of working: the boiler gets the rooms' temperature (W15 with W16; the owner,
  2026-12-28).** Beside control from end to end as today, the user may choose that the plugin gives the
  boiler, or its own controller, a room's temperature and setpoint, and that controller sets the water.
  One way at a time. The description is scope §5, "The thermostat-like mode"; no version is set yet.
  - **Settled (the owner, 2026-12-28):** heating on and off stay VT's (or Zone Boiler Demand's, through
    VT); the room that counts is the one with the largest shortfall to its setpoint, not the coldest
    one; the values do not jump all the time: the choice of the room is held.
  - **What others do** (VT discussions #450, #2068 and #2100, VT issue #2154, the Zoned Heating
    integration, Netica's blueprint): all take the room with the largest shortfall, setpoint less
    temperature; none takes the lowest temperature; the blueprint offers an average too, VTherm Demand
    Manager a choice of ways. #2068 asks to keep the room on nearly equal shortfalls and to choose again
    at once when it no longer counts. No source gives a time or a difference.
  - **How the room is held, proposed; the numbers are the plugin's own and provisional:**
    1. Rooms that count: calling for heat, a trusted temperature, no open window.
    2. The one with the largest shortfall is taken; both values are that room's, never mixed.
    3. It is held for at least 15 minutes. After that another takes its place only with a shortfall
       larger by 0.3 K or more (the margin of `core/critical_zone.py`).
    4. The hold ends at once when the room is switched off, its window opens, its temperature is no
       longer known or trusted, or VT no longer has it. A pause between two pulses of its cycle does not
       end it: only no call for 15 minutes, or one of its cycles where longer (W32's rule for a claim).
    5. The held room's own values go on being sent: to 0.1 K, on a change only, at most every 5 minutes; a
       new setpoint or another room at once.
    6. With no room that counts, nothing is made up: the values are withdrawn, and heating goes off when
       VT says so. While a room calls, the shortfall sent is never below a small least one (scope §5).
  - **W61, W2 and W4 beside it:** they act through heating on and off, so they need a heating switch. A
    least burn cannot be kept: the boiler's own controller may end a burn.
  - **W15 The values through an OpenTherm gateway (IDs 24 and 16).** Dropped on 2026-12-15 for want of
    evidence that boilers use them; back on 2026-12-28 by the owner, who knows that it depends on the
    boiler. Facts (the gateway's documentation, changelog and source 6.8, read on 2026-12-28):
    - `BS` (the setpoint) came with firmware 6.5 and `RT` (the temperature) with 6.7, both for the
      PIC16F1847 only: the older PIC16F88 (5.8) has neither. `RT` was made for a heat pump (Weheat);
      6.8 corrects its start value, so 6.8 is the least version.
    - With no thermostat the gateway sends them only once `AA=24` and `AA=16` are in its stored list.
      The user adds them by hand, as in W29-Q1 (a); a boiler that never answers blocks that list
      ([`plan-w29-gateway-health.md`](plan-w29-gateway-health.md), fact 10).
    - With no thermostat and no `CS` the gateway keeps heating off and asks for no warm water. **So the
      plugin goes on sending `CS` and `CH` every 30 s, as today, and adds the room's values.** The water in
      `CS` is the curve's, inside its limits: a boiler that ignores the room's values heats as today. The
      gateway's own watch stays whole: with Home Assistant gone `CS` lapses within about two minutes and
      heating stops, or a wired thermostat takes over. `CS` below 8 is never used for this: it does not lapse.
    - **`RT` and `BS` never lapse.** With Home Assistant gone the last values stay until the gateway
      restarts. So the shortfall sent has a cap, and both are cleared (`RT=0`, `BS=0`) when no room calls
      and at the hand-back. A boiler that ignores `CS` and heating on/off as well could go on heating
      by the last values: refused, once a test shows it.
    - Off by default; offered only after a test on that boiler shows that it reacts to the values and
      still stops when told. How the test is made is for the step plan.
  - **W16 The values to a controller that has its own room input** (the owner, 2026-12-06; VT issue
    #2154), three ways by the device:
    - *a sensor of the plugin's* with the room's temperature, and the setpoint written to the
      controller's `climate`: an ESPHome thermostat that sets its water itself reads such a sensor
      (ESPHome's OpenTherm documentation, "Basic PID thermostat");
    - *EMS-ESP's remote thermostat* (`remotetemp`): where the boiler's main thermostat allows one and
      has room influence on; -1 ends it. What it does when the values stop was not found;
    - *a boiler's own thermostat entity:* a `climate` the user picks gets as its setpoint its own room
      temperature plus the shortfall. Off by default, only where the boiler sets its water from it.
    To decide in the step plan, then write into scope §5: the setpoint within the entity's limits and
    step; what the hand-back puts back (first idea: the setpoint from before control); how the user sees
    whether the boiler acts on it.
  - **Open for the owner:** the version.
- **W17 The wall thermostat as a fallback for Home Assistant failing** (`plan-i8-boiler-forms.md` I1; "0.3
  at the earliest"): one way, VT to the thermostat, off by default; rounded to its step; never
  stored in its permanent memory; nothing sent in the recognition period.

### E. Housekeeping and consistency

- **W18 → 0.2.5** ([`plan-0.2.5.md`](plan-0.2.5.md), item 5). The legacy modulation-cap release
  code goes.
- **W19 → 0.2.5** ([`plan-0.2.5.md`](plan-0.2.5.md), item 6). The documents brought in line.
- **W20 From I23** (the owner, 2026-12-15): I23.5, a settings save without a hand-back where the
  write path lapses by itself, → 0.2.5 ([`plan-0.2.5.md`](plan-0.2.5.md), item 4); I23.6, the
  analyses' figures kept for a year in the daily summaries (VT's call gaps and the starts they
  caused; per room, the hours fully open and short), with the advisor, shaped after W11's analysis.
- **W21 Two ideas from `vtherm_api`:**
  - *A warning before VT's safety mode* — proposed for 0.3. `vtherm_api` 0.12.0 and later (0.14.1
    checked) carry VT's freshness clocks (`InterfaceTemperatureTimestampRuntime`:
    `last_temperature_measure`, `last_ext_temperature_measure`). VT 12.1.1's thermostat fills them,
    and its safety rule compares them with `safety_delay_min` from `entry_infos`, the outdoor
    sensor's too where it is checked (`feature_safety_manager.py`): a silent outdoor sensor sends
    every room into safety at once. It likely needs no other author; to confirm in its step.
  - *One signal for every zone algorithm, "this zone gets heat now"* (SmartPI's author,
    2026-11-22): after VTherm Fine-Grained Demand, talked over with VT's and SmartPI's authors
    before any pull request. When Smart Boiler holds the burner against a call (fewer starts,
    later), its "Gives no heat" must say so, or the rooms' algorithms learn wrong: today it goes off
    as soon as control's mode is heating, the command, not the flame (`core/boiler_call.py`).
- **W22 ✅ Release naming, ready and held for 0.3, now shipping with 0.2.5** (the owner, 2026-12-14: "these corrections are
  small and can go in later; keep them for 0.3"). Built on the branch `claude/release-naming`
  (pull request #498, kept open and not merged until 0.3):
  - `scripts/release.py` titles every release "Smart Boiler v<version>", a beta's and a release
    candidate's too, and the notes begin with their sections, no heading repeating the version (the
    owner, 2026-12-14; the newest release's "0.2.4 - Smart Boiler 0.2.4" broke the convention);
  - `CHANGELOG.md`: 0.2.4's section the whole plugin's description, as its release's notes on
    GitHub now are; the older sections' pictures, linked through the removed tags v0.2.3 and
    v0.2.3-rc.1, taken from v0.2.4;
  - CLAUDE.md's release rule (the title, the notes' start, the owner's Changed / Fixed /
    Diagnostics format from the release after 0.2.4 on), the I31 plan's note, the release test.
  Merged into `dev` on 2026-12-14 at the owner's word, as the work on 0.3 began. Until a release
  takes it to `main`, a release drafted from `main` gets the old title — correct it by hand to
  "Smart Boiler v<version>" and drop the notes' first heading before publishing.
- **W23 The demand now against VT's thresholds on the Overview** (the owner, 2026-12-14: the
  Overview does not show how many watts call against the watt threshold). The VT thresholds tile
  shows VT's two thresholds and the rooms that cannot start the boiler alone (I14.12, I16.3), not
  the count or the power calling now. VT 12 has both: its sensors `nb_device_active_boiler` and
  `total_power_active_boiler`, and the central boiler's attributes
  (`feature_central_boiler_manager.py`, `sensor.py`); its power is each zone's `mean_cycle_power`
  summed. To decide in its step: read VT's own figures from entities the user picks — beyond the
  owner's exception for the thresholds (CLAUDE.md, "Code conventions") — or work them out from the
  zones' data the plugin has through `vtherm_api`. Information only, nothing for control.
  Reconsidered when Smart Boiler is updated after VTherm Fine-Grained Demand's release (the owner,
  2026-12-15). Proposed for 0.3 (2026-12-15): small, information only; its open decision first.
- **W30 → 0.2.5** ([`plan-0.2.5.md`](plan-0.2.5.md), item 2). The heating curve drawn with the
  usual axes.
- **W31 → 0.2.5** ([`plan-0.2.5.md`](plan-0.2.5.md), item 1). "Boiler now" drawn as the boiler
  really is.
- **W34 Resetting a measured building value** (the owner, 2026-12-16, after both resets were
  pressed on the owner's installation on 2026-12-15 and the values did not come back). Today
  (`button.py` `ResetMeasuredButton`, `coordinator.py` `async_reset_measured`, `core/building.py`):
  a reset sets `fit_since` to now and forgets the measured value. The day summaries stay (up to
  `KEEP_DAYS`, 365), but the fit takes only the days after the reset. It needs `MIN_FIT_DAYS`
  (7) heating days on each side of the threshold to show a value, `MIN_KNOWN_DAYS` (21) for it to
  count, and a spread of `MIN_OUTDOOR_SPREAD_K` (8 K) in the days' outdoor means. Until then the
  monitor runs on the defaults (the diagnosis, the lowest-water advice, the degree-days at
  15 °C); control never reads these values. The page asks before a reset (admin only), but its
  text does not say how long the value stays away. The two button entities reset at one press,
  for any user, and the reset is logged at INFO only. To build:
  - **Undo:** "Restore the measured value" while a reset is in force. It drops that value's
    `fit_since`, and the next analysis fits it again from every kept day at once.
  - **The confirmation says what a reset costs:** the value comes back only after at least
    7 heating days, counts after about 3 weeks with a wide enough outdoor spread, and the reset
    can be undone.
  - **The reset goes into the plugin's journal**, with when and who.
  - 🔒 **The button entities:** admin only, as "Heat hot water now", or left as they are.
  - 🔒 **To consider (the owner):** a value after 24 hours, shown with a low confidence and never
    used. One day gives no regression: it would be that day's heat over the gap to the
    threshold in use, the default 15 °C after a reset. It would be shown under
    `CLAMPED_CONFIDENCE` (0.3) and widen as days come; the step plan says how it is shown so that
    it is not taken for a measurement.

  Monitor only, nothing for control. Proposed with 0.2.6 or right after it; its step plan first.
  Its step plan, with W53 beside it: [`plan-w34-measured-values.md`](plan-w34-measured-values.md).
- **W38 The burner's modulation in the VTherm Dashboard** (the owner, 2026-12-19: the dashboard's
  main page shows the burner's modulation chart too, between the plugin's last 24 h and the outdoor
  temperature). Today the plugin puts three widgets on the dashboard's Overview
  (`frontend/src/dashboard/widgets.ts`): the alarms first, **Boiler now** after VT's central-boiler
  power, and the last 24 h after it, each the whole width. The dashboard's own outdoor-temperature
  tile (`core.widget.outdoor`, two columns by two rows) follows its summary (VTherm Dashboard
  0.3.1, `www/plugins/core.js`); on the owner's dashboard it comes right after the last 24 h. The
  Smart Boiler page already has the chart: the burner-modulation card (I14,
  `frontend/src/modulation-card.ts`) — the value now or "off", the highest and the mean while
  burning, and the range on a 0–100 % chart. To build:
  - **A fourth widget**, the whole width, placed right after the last 24 h, so it comes before
    what followed it — the outdoor tile on the owner's dashboard. It shows the last 24 h, live, as
    the last-24-h widget does, mounting the page's overview with its modulation part only (as
    `DashboardDay` mounts the timeline).
  - It shows only while the plugin runs, as the other three (decision 8 of
    `plan-vd-vtherm-dashboard.md`).
  - Its texts are the card's own (EN, PL). The user guide's VTherm Dashboard part (EN, PL) and the
    changelog name it.
  - 🔒 **Without a modulation signal** (a relay, or a boiler read through nothing that gives it),
    the page's card says no signal is picked. The dashboard decides whether a widget shows from
    Home Assistant's states only, not from the plugin's settings. (a) Hidden there, as the
    dashboard hides its own outdoor tile without an outdoor reading: the plugin then tells the
    browser whether a modulation signal is picked, and the step plan says how. (b) The card's own
    line, as on the page. Recommended: (a), so the main page shows only what has data.
  - The two widgets are separate: the moment picked on the last 24 h is not marked on the
    modulation chart, as it is on the page. The step plan says whether to link them.

  Shows only, nothing for control. Tests: the widgets' order and visibility and the card in the
  widget (`frontend/src/dashboard-widgets.test.ts`, `frontend/src/dashboard/widgets.test.ts`), and
  the browser tests' dashboard view. J4: DB1 (`devenv/j4/vt_dashboard.py`) mounts the plugin in the
  real dashboard; its list of contributions gains the widget. Proposed for 0.3, whose aim is the
  boiler's data shown; its step plan first.

  **The owner's decisions of 2026-12-22:** built now, for the next release, not in 0.3. Not a
  fourth widget: the modulation card goes at the bottom of the last-24-h widget, in the same box,
  under the day's charts and their scrubber, so it comes before the outdoor tile, follows the
  moment picked or played, and the recorder is still read once. Where no modulation signal is
  picked the widget stays as it is, so the 🔒 above and the question of linking two widgets fall
  away. Its step plan: [`plan-w38-dashboard-modulation.md`](plan-w38-dashboard-modulation.md),
  approved by the owner on 2026-12-22.

### F. More of the boiler's data — optional signals (the owner, 2026-12-15)

Each is an entity the user picks: optional, shown and judged only where mapped, with no
installation's values in code, defaults, tests or docs. Gathered from a read-only list of what one
OpenTherm Gateway installation exposes in Home Assistant (2026-12-15).

- **W24 The boiler's electrical power and current,** from a smart plug, or from the boiler or its
  interface where it reports them. Today the boiler's power (`boiler_power`) only proves that a
  relay's boiler heats (X8). Here, for every connection: the power and the current shown, standby
  told from a burn, the pump's running and overrun (W10), an ignition's draw, and the electricity
  the boiler uses.
- **W25 The flame's ionisation current (OpenTherm ID 36)** as an optional signal where an entity has
  it: a trend of the flame's quality beside the failed ignitions and flame losses (IDs 113, 114;
  I14.14). The "Later" row's request to the gateway stays only for gateways that do not report it.
- **W26 The boiler's own counters:** the burner's starts and hours, for heating and hot water (IDs
  116, 119, 120, 123), to check the plugin's own count of starts; the pumps' starts and hours (IDs
  117, 118, 121, 122), the pump's running time for W10 without a smart plug.
- **W27 The boiler's maximum heating setpoint (ID 57),** read from the boiler. The water is already
  capped at the boiler's maximum heating setpoint, a boiler parameter the user enters or confirms
  (`core/parameters.py`, `MAX_CH_SETPOINT`; `core/controller.py`, `limit_flow`): W27 reads ID 57 as
  a suggestion for it and a finding where the two differ — no new cap (the owner, 2026-12-15).
- **W28 The maker's fault and diagnostic codes** (ID 5's low byte, ID 115) shown as numbers. The
  fault code is read only while the fault bit is on (a value such as 255 with the bit off means
  nothing); a code's meaning comes only from the maker's published table, e.g. in a device template.
- **W29 The gateway's health** (OTGW: firmware and PIC versions, uptime, restarts, dropped
  publications), for the interface-restart detection and the OTGW device template.

### G. Faults found by the documents' check (the owner, 2026-12-21)

These come from the documents' second correction, whose last section lists the code's matters it
found and did not build:
[`plan-dr-docs-second-correction.md`](plan-dr-docs-second-correction.md), "What this plan does not
build: the code's matters". There the file and line references are. The owner's word of
2026-12-21: they go into the plan for the next release; the session that corrected the documents
builds none of them. Each one on the control path (W40, W41, W42) gets a step plan first, with the
owner's decisions, Opus for the coder and negative tests at its input boundaries. Order of work:
"The next release" above.

- **W40 A rejected outdoor sensor comes back into the heating curve (serious).** The plugin leaves
  an outdoor sensor out of the curve when it finds it stuck, or reading too warm. Where the
  weather entity then has no fresh reading either, for over an hour, the curve follows the last
  day's mean, and that mean is made of the same rejected sensor's readings. The check's verdict
  can also lapse after hours without the weather, or after a restart, and hand the sensor back.
  In a house: the curve follows a warm value on a colder day, for as long as the weather is lost —
  a cold house, unattended; a sensor stuck warm could also hold heating off through the outdoor
  cut-off. Known from reading the code; not reproduced by a test. Plan:
  [`plan-w40-outdoor-day-mean.md`](plan-w40-outdoor-day-mean.md), its decisions W40-D1 to W40-D4
  settled. Until its fix is merged, the scope and the user guide carry an
  interim "known fault" clause; the plan's last step takes it out.
- **W41 A mixing controller whose lowest value is above the circuit's maximum.** When the mixed
  water is too hot, the valve must close, and the drive goes to the controller's lowest value. If
  that value is above the circuit's maximum, there is nothing to write. The form refuses such an
  entity; nothing catches one whose range changes later. Then only the boiler's cap protects, 3
  minutes later. In a house: an underfloor loop may get too-hot water for three minutes more. To
  trace first: what the drive does when there is nothing to write, and where the entity's range is
  read again while running. Traced since; plan: [`plan-w41-mixing-range.md`](plan-w41-mixing-range.md), its
  decisions W41-D1 and W41-D2 settled.
- **W42 A held mixing drive of a unit that only hands back.** Such a unit is built with no mixing
  drives, so a drive stored as held and left out of the options at the next start may be neither
  restored nor handed back. Whether "a restart hands back what the last run took" covers it is not
  settled. To trace in the code first: the control store's record of a drive's hold, the start of
  a unit that only hands back with such a record, and the removal of a circuit while its valve is
  held. A fix only if the fault is confirmed. Traced on 2026-12-21, confirmed in part: the
  ordinary ends of control are sound; the valve is left where a hand-back fails while the settings
  stop naming it, and where its entity is renamed. Plan: [`plan-w42-mixing-hand-back.md`](plan-w42-mixing-hand-back.md),
  its decision W42-D1 made: (a), the notice.
- **W43 The code's stale comments.** Comments that say what is no longer so, and comments that
  carry the author's own house, against the rule on installation data. No value and no behaviour
  changes. Checked on `qas` 6d564213; plan DR's list had the first places, the rest were found on
  2026-12-21. Steps:
  - ✅ **W43.1 The source's hours.** "20–70 h, Kull et al. 2017" becomes "1.9 to 94 h", as the scope
    and the literature say, and the underfloor circuit's slower outdoor mean rests on Kull et al.
    2020 and Siemens: `core/curve.py:221`, `core/long_run.py:97`; in the tests
    `tests/core/test_curve.py:399`, `tests/sim/test_control_loop.py:694`.
  - ✅ **W43.2 K4 is closed** (2026-12-08; its values and blocks stay). Said to wait for it still:
    `core/relay.py:99`, `core/lowest_water.py:38`, `control_config.py:10`, `:20`, `:1397`, `:3252`,
    `config_flow.py:3743`. The short mark "(provisional, K4)" beside a value stays everywhere: it
    names the plugin's own choices, as the scope explains.
  - ✅ **W43.3 The holds and the burner.** "The holds never light the burner" gets its condition,
    "where the flame is known": `core/controller.py:92`, `core/off_hold.py:7`,
    `devenv/j4/run.py:2065`; the section titles at `tests/core/test_controller.py:4149` and
    `tests/integration/test_control.py:1559`.
  - ✅ **W43.4 The bench sends no dashboard** (J-6): `devenv/j4/vt_dashboard.py:4` and `:12-13`,
    `devenv/j4/run.py:1436`. The runner's files change by their comments only.
  - ✅ **W43.5 The author's house out of the code and the scope.** The numbers go, the reasons stay;
    in the tests only the words go ("the owner's case"), the figures stay as test data:
    `core/long_run.py:12`, `:97`, `:117`; `core/off_hold.py:62`; `core/controller.py:259`; the
    scope's row on the room left out after a window closes, in English and Polish; in the tests
    `tests/core/test_long_run.py:84` and `:620`, `tests/core/test_zone_call.py:43` and `:150`,
    `tests/core/test_rooms_cannot_call.py:59`, `tests/integration/test_rooms_cannot_call.py:55`,
    `tests/integration/test_features.py:646`, `tests/core/test_controller.py:4153`.
  - **W43-D1** The longest wait after a window closes in an underfloor room is 6 h
    (`UNDERFLOOR_WINDOW_HOLD_S`), and its only stated basis is the author's floor. It serves the
    long-burn diagnosis, not control. **Settled on 2026-12-21 from published sources: the value
    stays, with a public reason.** Klemke, Saeb Gilani, Kriegel (2016), CLIMA 2016, vol. 9, paper
    228, Fig. 4: a cooled room over a conventional screed floor is back at 22 °C after about 4.6 h
    with water of 35 °C, about 2 h with 55 °C. Ning, Schiavon, Bauman (2017), *Energy and
    Buildings*: floors with embedded pipes reach 95 % of their response in 1 to 9 h (an extract, the
    paper not read). 6 h covers the slowest case measured, with a margin; the plugin's own choice
    within that range. Both go into `literature.md` with this step, in English and Polish.
  - Who: the coder for the plugin, the main session for the tests' and the runner's comments, the
    docs writer for the scope's row. Checks: `ruff`, `mypy`, the core tests, the test files
    touched, `tests/test_docs.py`. J4 impact: none by behaviour; the runner's files change, so the
    test instance is deployed again before J4 runs there. No changelog item.
- **W44 The Polish label of the page's day-to-day comparison.** It says "Wczoraj wobec
  przedwczoraj" (yesterday against the day before), while the code compares the last 24 hours with
  the 24 hours before (`core/analysis.py`, `_report`). The English, "Use against yesterday", and
  the Polish name of the plugin's own sensor for the same figure, "Zużycie wobec wczoraj", are
  right. Steps:
  - ✅ **W44.1** `custom_components/vtherm_smart_boiler/frontend/translations/pl.json`, key `change`:
    "Zużycie wobec wczoraj", as the sensor says; the page built again (only its panel module holds
    the label).
  - ✅ **W44.2** The Polish guide's two places (`docs/pl/user-guide/user-guide.md:1656`, `:1668`):
    "zmiana wobec wczoraj według przyczyn". The English guide is right as it is.
  - Checks: `tests/test_translations.py`, `tests/test_frontend.py`, `npm test`,
    `tests/test_docs.py`. No picture in the docs shows the label. J4 impact: none. Changelog, under
    **Fixed**: "**Page's use comparison in Polish**: the label says "Zużycie wobec wczoraj", as the
    sensor does. Before, it said yesterday against the day before; the figures were right."

### H. "Boiler now" once the rooms stop calling (the owner, 2026-12-21)

- **W45 The drawing and the boiler's words once the rooms stop calling.** The owner watched
  "Boiler now" on a real installation while every room stopped calling, and then one called again.
  Control did what it should; the page showed it badly at three moments:
  1. **The rooms have stopped calling and the flame is still lit** — for the hold of VT's "off"
     (`plan-i26-off-hold.md`), or while the boiler itself goes out. The boiler's words are
     "burning · heating", the supply and return are drawn heated and moving, and every circuit is
     still: the moving water ends above the circuits and starts again from nowhere. Nothing says
     that no room calls.
  2. **The flame is out and the pump still runs.** The same dead end, in the still colour, and the
     boiler's words are only "idle".
  3. **A room calls again while the boiler stands** — VT's central boiler below its threshold, or
     waiting its activation delay. The drawing is right: water moves into the open branch, not
     heated. But "Boiler now" does not say why the boiler stands. The reason is only in the Heat
     call's `call_reason` and in the journal; the page shows it only for the outdoor cut-off (W33).

  What is built — the simplest version, the owner's choice: nothing remembered from the last call,
  no time limit, nothing new from the plugin:
  - **No moving water into a dead end.** On the heating side the dashes run only as far as the
    last circuit the water moves into. Where it moves into none, no dashes are drawn there, and
    the pump's green mark alone says that it runs. The circuit's own words stay ("circulates, no
    room the plugin sees takes heat"). The tank's loop is drawn as it is now. This changes the
    rows of `plan-w31-boiler-now.md`, R4, that say "the headers move" with every circuit still,
    and how W35-D1's rule is drawn.
  - **The boiler's words.** The flame lit for heating while the rooms are known and none calls:
    "burning · no room calls". The burner idle while the pump runs: "idle · the pump runs". The
    owner's own wording for the second was "pump overrun"; the step plan settles it, since a pump
    may run for another reason and the page says only what it sees.
  - **Why the boiler stands while rooms call.** "Boiler now" says the Heat call's reason, as it
    does for the outdoor cut-off: the rooms call and VT's central boiler does not, VT waits its
    activation delay, the boiler reports a fault.

  The known cost, accepted by the owner: for the minutes a room's valve takes to close after its
  call ends, the drawing does not show the water that still moves through that room.

  The page only: nothing changes in control or in what is written to a boiler. The same drawing is
  shown in the VTherm Dashboard, so it changes there too. With it go the texts in English and
  Polish, the page's tests and its browser tests, and the guide's section on "Boiler now" with its
  pictures. Its short step plan:
  [`plan-w45-boiler-now-no-call.md`](plan-w45-boiler-now-no-call.md), its decision
  W45-D1 settled.

### I. J4's notes on `qas` 4d5c1657 (the owner, 2026-12-22)

- **W46 The reason shown while VT's "off" is held.** After VT's central boiler stops asking for
  heat, the plugin keeps heating for a short hold on purpose (30 to 180 s, I12.23, I26). During
  that hold Control state's reason said "VT's central boiler asks for heat", beside the drawing's
  **burning · no room calls**. The hold gets a reason of its own, `vt_off_held`, in English and
  Polish, as the hold through VT's activation delay has `activation_delay_held`. Nothing changes
  in what is written to a boiler. A new J4 scenario, V11, checks the reason and the readings the
  drawing uses in three states: VT calls, the plugin holds after VT's "off", nothing calls; V8 and
  V9 also check the reason. The board's W42 line is put right in the same pull request. Its step
  plan: [`plan-w46-vt-off-hold-reason.md`](plan-w46-vt-off-hold-reason.md), its decisions W46-D1
  to W46-D4 settled.

### J. J4's notes on `qas` efc68e8c (the owner, 2026-12-22)

- **W47 VT's fresh activation delay in J4, and the hold through it as it is.** V6 failed once: a
  valve closing inside VT's delay ended VT's call, VT cancelled its delay without a word and
  waited a fresh one once a valve opened again, past the runner's wait. The plugin heated
  throughout, as I23 has it. The owner decided that the plugin does not change: the hold is
  bounded, the gain of ending it sooner small and rare, and the exact fix needs a signal of VT's
  own (VTherm Fine-Grained Demand's, or an event at VT's cancel), which comes later. J4's V6 and
  R19 await VT's fresh delays, and the user guide says how the hold counts and how long to set
  VT's delay. Its step plan: [`plan-w47-delay-hold-call-end.md`](plan-w47-delay-hold-call-end.md),
  approved by the owner on 2026-12-22.

## Before 0.3, and beside it

- **The decision gate:** after 2–4 weeks of heating data from 0.2 — full scope, a slimmer one, or
  stop after 0.2 (`docs/en/development/plan.md`, "Before 0.3"). Whether Smart Boiler may hold the
  burner against VT's call waits until after VTherm Fine-Grained Demand (the owner, 2026-12-15).
- **Device templates** (`plan-t-device-templates-2.md`): T1, the testers' survey, waits until there
  are testers; T12, the whole J4, is open.
- **MCP's M4** (`plan-m-mcp.md`): deferred entirely (the owner, 2026-12-15).
- **The VTherm Dashboard's move into VT** (its author, 2026-12-07): when it moves, check which
  versions plugins are checked against and widen `DASHBOARD_VERSIONS`.
- **Later, not 0.3:** "Releases after 0.2.5"; the power-limit issue's "Ignore" across burns
  (`plan-i24-repair-issues.md`), proposed with 0.4; room relations as a separate plugin (`plan-i16-long-burn.md`).

## Open decisions for the owner

1. **Principle 12 and I12** — answered (2026-12-14/15): the heat call went to a separate plugin
   that decides through VT; Smart Boiler keeps following VT.
2. **The restart pause (W4)** — answered (2026-12-15): dropped; back with W2 since
   2026-12-28.
3. **Duty cycling (W5)** — kept as its own item (proposed, 2026-12-15); whether Smart Boiler may
   hold the burner against VT's call is decided later, ideally after VTherm Fine-Grained Demand.
4. **Two circuits at once** — answered (2026-12-14): any layout, the owner's second priority,
   later.
5. **The comfort correction (W11):** after its analysis.
6. **The thermostat-like mode** — answered (2026-12-15): W15 dropped; W16, then W17, in their
   release. W15 is back since 2026-12-28, with W16.
7. **The order** — 0.3 and 0.4 set (2026-12-15); after them, the circuits or the water temperature
   first: when they are planned.
8. **Group F** — answered (2026-12-15): all in 0.3; W27 without a new cap. What the step plans of
   2026-12-23 leave open is in the table under "Releases after 0.2.5", 0.3.
9. **0.3's proposals:** W21's first part and W23 in 0.3; W23's way of reading VT's figures: W21-Q1
   (answered (b), 2026-12-28) and W21-Q2 in [`plan-w21-vt-safety-warning.md`](plan-w21-vt-safety-warning.md).
10. **W38** — answered (2026-12-22): the next release; the card at the bottom of the last 24 h,
    left out without a modulation signal.

## Proposed order

As "Releases after 0.2.5" says (2026-12-15). The literature for W1–W3, W9 and the water was read on
2026-12-09: kept in `research/literature/` (git-ignored), referenced in
`docs/en/specification/literature.md`.

## J4

Each step plan names its scenarios from the runner's code (`devenv/j4/*.py`). Expected new ones: a
minimum burn against "Stopped" and a fault, the valves held through a simulated overrun, the
thermostat-like mode on the simulated gateway, and the boiler's optional data (F) on the simulated
gateway.
