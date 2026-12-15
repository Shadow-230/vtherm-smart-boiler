# Plan 0.3 — Fewer starts, the boiler's data, and the thermostat-like mode

Status: scope gathered on 2026-12-09 at the owner's request, from every item the repository put
into 0.3 or deferred to it, and from the evidence of control's first days on the owner's real
boiler. Nothing here is started. Each work item is planned in detail in a step plan of its own
(`plan-0.3-<item>.md`) and built only at the owner's word. History once built: only the ✅ of a
finished item is added. Reshaped on 2026-12-14/15 by the owner's decisions (below): the heat call
went to a separate plugin, anti-cycling stays here, and more of the boiler's data came in.

## Start here

For a session that picks 0.3 up:

1. 0.3 starts after 0.2.3 is released (`docs/en/development/plan.md`, "The way to 0.2.3"). Until
   then only reading, the literature and the simulator work of the order below may go ahead.
2. Read this plan whole, then scope §3 (principles 11–14) in `docs/en/specification/scope.md`:
   most of 0.3 acts against principle 12, "heating follows VT at once", or reverses I12's "VT
   decides whether to heat" (`plan-0.2-i12.md`). Those are the owner's decisions, listed under
   "Open decisions" below. The heat call (W1, W3) no longer does: it left for a separate plugin
   that decides through VT ("The owner's decisions of 2026-12-14/15").
3. The evidence is summarised under "What the owner's boiler showed". The raw notes are in
   `research/` on the owner's machine only (git-ignored; named there); a session elsewhere works
   from the summary.
4. Work in the order proposed below. Every item first gets a step plan, with the owner's answers to
   its open decisions, its tests and its J4 scenarios; then the build.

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
  sees the rooms, not the boiler's starts and burns): W2 and W4–W8 below, with the water
  temperature (C).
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

## Where 0.3 comes from

- **The releases table** (`docs/en/development/plan.md`, the 0.3 row: "Anti-cycling and the
  thermostat-like mode", aim "fewer starts, same comfort") and its section "Before 0.3".
- **The owner's decisions of 2026-12-06 to 2026-12-09**, after control's first run on a real boiler
  (from 2026-12-08): the minimum burn, "Gives no heat" held, the heat call, the valves through the
  pump's overrun, the flow diagnostics, the hold's cost (`plan-0.2-i25.md`, `plan-0.2-i26.md`).
- **The owner's decisions of 2026-12-14/15** (above).
- **Older decisions** that named 0.3: decision 13 (duty cycling, the user, 2026-09-27;
  `plan-0.2.2.md`), the thermostat-like mode (`plan-0.2-i8.md` G, 2026-10-10), the wall thermostat
  as a fallback (`plan-0.2-i8.md` I1), the "apply" mode of the lowest water temperature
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
- **W3 → VTherm Fine-Grained Demand (2026-12-14). Hysteresis on the heat call** (K4, 2026-11-17;
  ASHRAE Guideline 36): part of W1.
- **W4 The restart pause** of 3–5 min after a heating stop (K4, 2026-11-17). Tried on the
  simulator at I13.6 (2026-11-26) and not built: it cut no start; the plugin's advice is a longer
  VT cycle (10–15 min). Recommendation: dropped from 0.3 unless W1's design brings new evidence.
  Still open in scope §11: whether a boiler's own timer acts after an OpenTherm "heating off", and
  rooms with fan convectors.
- **W5 Duty cycling and a starts budget** (decision 13, the user, 2026-09-27): decided with W2 and
  W4.
- **W6 "Gives no heat" held a few minutes after heat comes,** so a zone algorithm learns on real
  heating periods only (the owner, 2026-12-09, after SmartPI's author's view).
- **W7 The hold's cost in the burner statistics:** the burner minutes spent in holds and the starts
  they saved (`plan-0.2-i26.md`, "For 0.3").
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
  - Built as a timer from the flame going out after heating only — not after hot water, not while
    the pump runs on in frost —, ended by a new call; its length from a setting, or measured where
    the user picks the boiler's power (W10).
  - Through `vtherm_api` 0.14.1's valve write hook (`async_before_valve_write`, for thermostats with
    valve regulation; not for switches or `over_valve`); whether VT 12 calls it is checked first.
  - Opt-in, off by default; never against an open window, VT off or "Stopped", the boiler heating
    for other rooms, or a room above its setpoint; its effect on a zone algorithm's learning
    measured (SmartPI 1.0's "disturbance" input may hold it).
  - Never offered as a replacement for a bypass the boiler's maker asks for: on any failure the
    valves follow VT.
- **W10 The flow diagnostics** count the pump's overrun and its running on in frost; the boiler's
  power from a smart plug may be picked as the pump's signal (about 20 W for the pump there).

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
  (`plan-0.2-i28.md`, the owner, 2026-12-09); what I28 leaves out — the three-point actuator on
  two switches, the circuit's pump — stays here.

### D. The thermostat-like mode

- **W15 IDs 24 and 16** (`plan-0.2-i8.md` G): the boiler gets the room temperature and setpoint, or
  their difference, of the zone asking for heat that lacks most, and sets its own water — through
  the OTGW's `RT`/`BS` (with `AA` where there is no thermostat) or entities the user picks. Off by
  default, only for a boiler shown to react to IDs 16/24; hidden in the options until it works
  (I8.4a). Checks first (scope §11): an OTGW with and without a thermostat, the firmware that added
  `RT`/`BS`, what ESPHome OpenTherm and EMS-ESP take. No published evidence was found that real
  boilers use IDs 16/24.
- **W16 A boiler's own thermostat entity** (the owner, 2026-12-06; VT issue #2154): a `climate`
  entity the user picks gets as its setpoint its own room temperature plus the zone's shortfall;
  heat and off stay VT's. Off by default, only where the boiler sets its water from that setpoint.
  To decide in its step plan, then write into scope §5: the zone and its shortfall; the setpoint
  within the entity's limits and step; sent on a change only and not too often; what the hand-back
  puts back (first idea: the setpoint from before control); how the user sees whether the boiler
  acts on it.
- **W17 The wall thermostat as a fallback for Home Assistant failing** (`plan-0.2-i8.md` I1; "0.3
  at the earliest"): one way, VT to the thermostat, off by default; rounded to its step; never
  stored in its permanent memory; nothing sent in the recognition period.

### E. Housekeeping and consistency

- **W18 The legacy modulation-cap release code** (about 350 lines) goes, after a beta in which no
  entry still owes a release (`plan-device-templates-2.md`).
- **W19 The documents brought in line:**
  - forecast planning (FC2) is parked (no evidence found), but scope §7 ("Features by stage" and
    its forecast roadmap) and the README's roadmap still list it for 0.3; the README's 0.3 row also
    lacks this plan's items;
  - the warning for zones the boiler does not feed was struck (scope, 2026-10-10) but scope §11
    still says it "comes in 0.3";
  - "two circuits at once (0.3)" (scope §11, `plan-0.2-i6.md`) is in no 0.3 list, while a second
    circuit through the boiler (CH2) is "later" (scope, "Boilers — any boiler that talks to HA"):
    the owner decides (below);
  - `technical.md` says a request to VT's author asks for VT's two thresholds, while I14 says the
    draft was deleted and never sent.
- **W20 For consideration from I23** (the owner decides before anything is built):
  - I23.5, a settings save without a hand-back where the write path lapses by itself — it changes
    the safe hand-back's "every exit";
  - I23.6, the analyses' figures kept for a year in the daily summaries (VT's call gaps and the
    starts they caused; per room, the hours fully open and short) — shaped after W11's analysis.
- **W21 Ideas that need other authors first:** a warning before VT's safety mode (VT's freshness
  clocks, `vtherm_api` 0.12.0); one signal for every zone algorithm, "this zone gets heat now"
  (SmartPI's author, 2026-11-22) — talked over with VT's and SmartPI's authors before any pull
  request.
- **W22 ✅ Release naming, ready and held for 0.3** (the owner, 2026-12-14: "these corrections are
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
  2026-12-15).
- **W30 The heating curve drawn with the usual axes** (the owner, 2026-12-15): the outdoor
  temperature rising from left to right and the water upwards, so the curve falls to the right —
  reversing I10's "as boiler manuals draw it, warmer on the left" (`plan-0.2-i10.md`). One function
  sets the direction (`frontend/src/curve.ts`, `place()`); the card, a mixing circuit's curve and the
  VTherm Dashboard's tab use it. To decide in its step: the axis's hint ("warmer to the right"); the
  "lowest" label's place, which the curve's warm end would cover; marks above +20 °C outdoors (the
  boiler's mark with control off in summer), which would fall past the right edge — the drawn axis
  stretched to the warmest mark; and the README's curve pictures, real screenshots retaken in a
  session the owner starts. A draft step plan and its critique: `research/2026-12-15-curve-axis/`
  (git-ignored).
- **W31 "Boiler now" drawn as the boiler really is** (the owner, 2026-12-15, after a case: VT's
  power threshold met at 290 W against 200 W with no room device open, the boiler called and its
  burner off for minutes, while the drawing showed heating — `research/2026-12-15-case-vt-calls-no-room.md`):
  - **a call is not heating:** heating is drawn only while the burner burns for heating (the
    flame, hot water apart); called with the burner off, the boiler is drawn called and waiting,
    its water not as being heated — reaching VT's threshold does not mean the boiler started;
  - **water flows where it really goes:** it is drawn moving only while a pump runs (the pump
    signal, or the boiler's heating active where that means its pump), and into a room's
    radiators or floor only while a room device of that kind in that circuit is open; with none
    open, the circuit says it circulates with no room taking heat, not "takes heat";
  - **the words and icons say the same as the drawing** (the owner, same day: "that is not true
    either"): with the burner off, the boiler's status shows no lit flame and does not read as
    heating — "Control: Heating" names the command passed on, not the boiler at work, and says
    so, or gives way to "called — the burner waits"; a circuit reads "takes heat" only while the
    burner burns for heating and a room device in it is open, otherwise "circulates, no room
    takes heat" or "takes no heat";
  - it replaces two rules of `frontend/src/schematic.ts` — the call as heating (`modeOf`) and the
    only circuit taking the boiler's water whenever the boiler heats (N22) — and the status and
    circuit texts built on them, on the Boiler page, its cards and the VTherm Dashboard's
    "Boiler now".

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
- **W27 The boiler's maximum heating setpoint (ID 57):** the plugin's highest water checked against
  the boiler's own limit.
- **W28 The maker's fault and diagnostic codes** (ID 5's low byte, ID 115) shown as numbers. The
  fault code is read only while the fault bit is on (a value such as 255 with the bit off means
  nothing); a code's meaning comes only from the maker's published table, e.g. in a device template.
- **W29 The gateway's health** (OTGW: firmware and PIC versions, uptime, restarts, dropped
  publications), for the interface-restart detection and the OTGW device template.

## Before 0.3, and beside it

- **The decision gate:** after 2–4 weeks of heating data from 0.2 — full scope, a slimmer one, or
  stop after 0.2 (`docs/en/development/plan.md`, "Before 0.3").
- **Device templates** (`plan-device-templates-2.md`): T1, the testers' survey, waits until there
  are testers; T12, the whole J4, is open.
- **MCP's M4** (`plan-mcp.md`) waits for the first stable release: a proposal to VT's author about
  its assistant.
- **The VTherm Dashboard's move into VT** (its author, 2026-12-07): when it moves, check which
  versions plugins are checked against and widen `DASHBOARD_VERSIONS`.
- **Later, not 0.3:** 0.4's learning on the water side, 0.5's forecast, and the "Later" row
  (`docs/en/development/plan.md`); the power-limit issue's "Ignore" across burns (`plan-0.2-i24.md`);
  room relations as a separate plugin (`plan-0.2-i16.md`); the S-60 items that K4 named no release
  for (scope); the issue to SmartPI's author about °F (deferred, 2026-12-08); I12.14, the issue to
  VT's author on the safety state (the owner decides when).

## Open decisions for the owner

1. **Principle 12 and I12** — answered (2026-12-14/15): the heat call went to a separate plugin
   that decides through VT; Smart Boiler keeps following VT.
2. **The restart pause (W4):** dropped from 0.3, as I13.6 found it cut no start?
3. **Duty cycling (W5):** kept as an item, or covered by W2 and W4?
4. **Two circuits at once** — answered (2026-12-14): any layout, the owner's second priority,
   later.
5. **The comfort correction (W11):** after its analysis.
6. **The thermostat-like mode:** which of W15, W16 and W17 in 0.3; W15 needs boilers shown to react.
7. **The order below.**
8. **Group F:** which items, and in what order.

## Proposed order

1. The decision gate, on the weeks of 0.2.3's data.
2. E (W18, W19): small, no risk to control.
3. The literature (done 2026-12-09 for W1–W3, W9 and the water): the heat call, hysteresis and
   minimum burns (W1–W3), and the pump's overrun (W9); kept in `research/literature/`
   (git-ignored), referenced in
   `docs/en/specification/literature.md`.
4. A (W2, W4–W8): designed in the simulator, the owner's decisions, then built as one or two
   steps.
5. B (W9, W10).
6. C (W11–W14): W11 after its analysis.
7. D (W15–W17): after the checks on real gateways and boilers.
8. F (W24–W29): small and read-only; any time, at the owner's word.

## J4

Each step plan names its scenarios from the runner's code (`devenv/j4/*.py`). Expected new ones: a
minimum burn against "Stopped" and a fault, the valves held through a simulated overrun, the
thermostat-like mode on the simulated gateway, and the boiler's optional data (F) on the simulated
gateway.
