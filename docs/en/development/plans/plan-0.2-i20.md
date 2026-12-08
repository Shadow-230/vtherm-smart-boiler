# Plan 0.2, step I20 — What the monitor says, after the owner's real data

Status: planned 2026-12-06; the owner's decisions of the same day, settled by the published sources
(the owner's rule); built on one local branch, one pull request at the end (the owner). History once built: only the ✅
of a finished step is added.

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

The owner's installation runs 0.2.3-beta.5 in monitoring mode. On 2026-12-06 a session with access
to it checked its real data, read-only, against the warnings built in I19 and against what the
monitor shows, with the owner's remarks on what he finds misleading or missing. The coding session
checked that report in the code, then nine agents checked it again (five readers, four skeptics).
Nothing of that house goes into the code, the defaults, the tests or the docs: its numbers only
weighed the rules.

- The report: `research/2026-12-06-production-monitor-checks-report.md`.
- The checks: `research/2026-12-06-production-report-verification.md` and
  `research/2026-12-06-production-report-multiagent/`.

**What it found.** I19's warnings would raise no false alarm there. The monitor has real faults:

- "Since the boiler last stopped" counts only a flame-off of 30 min or more, whatever its cause, so
  the boiler resting because the rooms are warm is not counted. The long-burn rule learned the
  difference in I16 (`core/long_run.py` `asks_for_heat`); `core/stops.py` never did. The 30 min
  has no source and was never reviewed as a stop.
- The verdict "mild days" judges the load over the season kept, not the last days, so a frosty
  week reads as an autumn one; beside it, the mean burn covers another span.
- The long burn's cause switches between "water too cool" and "room not warming" as rooms recover
  in turn: nothing holds it.
- The journal: an alarm's start has a description only for some alarms, its end never; the plugin's
  stop closes nothing; "started" and "stopped" give no cause; the journal's chart drops an alarm on
  across a restart (`frontend/src/journal.ts`).
- The "suggested lowest water temperature" does not say what it is.
- The quiet-thermometer issue (I19.5) is not about the boiler, and it warns even where VT itself
  never checks (a thermostat without a safety delay).

**The owner's decisions (2026-12-06).**

1. A stop is the boiler resting because nothing asks for heat — but the length matters: a blink of
   seconds, or a pause the rooms' own cycle explains, is no stop. A pause is a stop once it lasts
   longer than the longest of: the rooms' VT cycle, the boiler's anti-cycling time where given, and
   10 minutes.
2. The breaks are grouped by the outdoor temperature, since the plugin has it.
3. One cause per long burn.
4. A quick rise in a room's humidity is named in the alarm, in general words: kitchens and
   bathrooms have their own reasons.
5. A complete journal.
6. The suggested lowest water renamed for what it is, and its card says why it proposes nothing.
7. No repair issue for a quiet thermometer; its age is named where the plugin judges that room.
8. `CLAUDE.md` stays as it is; the OTGW facts stay in the notes.
9. (Added the same day.) In monitoring mode "Control flow setpoint" stays unknown — it shows only
   what the device confirmed — and Control state's `target` is never filled with a preview,
   since automations read it. To set the plugin's curve beside the one that drives the boiler
   today, on one chart and without reading the entry's stored options, a new sensor shows the
   curve's water now; `control_setpoint` does not change.

Then, for every open value, the owner's rule: **as the scientific publications say** — where none
gives a value, the plugin takes the user's own setting or does not judge, never a number of its own.
The analysis, with the quotes checked in the documents: `research/2026-12-06-i20-literature/`.

## What the publications say

- **Cycling** is the boiler switching on and off because the load is below its minimum output
  (DESNZ, HEM-VAL-05, 2023, p.4); the boiler's own functions end a burn "before the heating demand
  has been satisfied", the flow reaching its maximum (Bennett, Elwell, Oreszczyn, 2019, p.15). So a
  flame-off while heat is still asked for is the boiler cycling — never a stop.
- **Room-control cycling** (TPI) varies the on and off times "within a constant cycle period"
  (BRE, 2017, p.15); gas boilers run 6 cycles an hour, a 10-min period (BRE, 2017, p.34; Honeywell
  DT90 datasheet, p.6). While any room asks for some heat, a gap in the call is shorter than one
  period; a gap longer than one period means no room asked for a whole period: a rest. No source
  defines a stop or a time for it — this is derived from the TPI period.
- **Anti-cycling**: boilers lock the burner after each heating switch-off (Bennett et al., p.4);
  Vaillant's default is 20 min (2–60), shortened at warmer flow: 16.5 min at 30 °C, 9.5 min at
  50 °C (ecoTEC plus manual, §10.1).
- **Outdoor grouping**: the "balance point temperature", above which the boiler at its minimum
  input covers the load and cycles (ASHRAE 103, in NISTIR 6913, p.19) — the plugin's crossover;
  burner on-time and cycles per hour by outdoor bins (Landry et al., CEE, 2016, Table 4).
- **Holding a diagnosis**: a fault must persist 30 min before it is reported, by default, to
  suppress false alarms (ASHRAE Guideline 36, addendum y, §5.21.11); an off-delay turns a
  chattering alarm into one (Siemens, ISA-18.2 white paper, 2021, p.8).
- **The alarm record**: activation and return to normal are distinct, and time in alarm is
  counted (ISA-18.2 through its public summaries; Siemens, 2021, p.14); none describes a restart.
- **Humidity**: one drying load gives 2–2.5 l of water (Menon and Porteous, MEARU, 2012, p.11); no
  source gives a threshold for a quick rise.
- **The name**: makers call the controller's floor "minimum flow temperature" (Vaillant).
- **A quiet thermometer**: no published time.

## Steps

Every step is the monitor, the journal or a text: none changes what control writes. Each is one
pull request to `dev`, starts with a test that fails on the code before it, and names its "J4
impact" from the runner's code.

| Step | What | Proof |
|---|---|---|
| **I20.1** ✅ | **A stop is the boiler resting.** A flame-off is a stop once nothing has asked for heat (`asks_for_heat` false: VT's call off, or the CH setpoint asking for none) for longer than one room-control period — the longest of: the longest `cycle_min` among VT's thermostats (from their `entry_infos`), 10 min (one TPI period at 6 an hour), and the boiler's anti-cycling time where the user gives it. A flame-off while the call stands is the boiler cycling, never a stop; with the call unknown the plugin does not judge (the figure unknown) — the 30 min of today has no source and goes. (A count of "heat not drawn" — flame-offs under a standing call longer than the anti-cycling time — was built here and removed the same day, the owner's decision: with water far too cold the boiler waits for its water to cool before it relights, so such pauses are long while heat is still drawn; duration alone cannot tell, and no publication gives a way.) "Since the boiler last stopped", "rooms keep calling" and the journal's run start and length follow it. "Rooms keep calling" now means a room calling 6 h without the boiler resting: its texts and `docs/en/specification/scope.md`'s row (EN, PL) say so. The 10 min and the cycle rule are the owner's choice; the anti-cycling times boilers ship with are checked in published manuals at the step | a call ending with the flame off 15 min: a stop; a blink of 15 s, a pause of one VT cycle, a pause shorter than the anti-cycling time: none; any pause under a standing call: none; the call unknown: not judged; the journal's run start after a rest |
| **I20.2** ✅ | **Breaks by cause, by outdoor temperature.** Each burner break of the history kept (8 days) is classed: rest (I20.1), the boiler out under a standing call (its own limit: water warmer than the rooms take), hot water, a restart or unknown — and counted in the outdoor bands the plugin already uses for the season (`core/season.py`). The diagnosis card shows them as a short table; the load reason says it covers the season; "mild days" is said only where the bands above the crossover hold most breaks. The mean burn beside it says its own span | a frosty week: no "mild days", the rests in the cold bands; an autumn week: "mild days"; the boiler going out under a call counted apart |
| **I20.3** ✅ | **One cause per long burn.** The class named holds for the run until another has held for 30 min without a break (ASHRAE Guideline 36's persistence, as an off-delay); a change updates the alarm's why and its journal entry once, never flapping | rooms recovering in turn: one class; the other cause held 30 min: one change |
| **I20.4** ✅ | **Humidity as a hint.** Where VT gives a room's humidity (`current_humidity` through `vtherm_api` where it declares it, else the humidity sensor VT names in `entry_infos`), a rise in a room on the long-burn alarm goes into its why, in general words: "humidity rose quickly: cooking, a bath, drying or airing may be at play". Nothing is paused. No source gives a threshold: the rise must exceed twice the published accuracy of common room sensors (their datasheets, found at the step) within an hour; without such a source, the step is dropped | a room with the rise named; none without VT's humidity |
| **I20.5** ✅ | **A complete journal.** Every alarm's start with its description (the alarm's own text where it has no finding), every end with what ended, how long it lasted and why (cleared, the plugin stopped, the settings changed); the alarms still on closed with "the plugin stopped" at a stop, and opened again after the start where still on; "started" and "stopped" with their cause (Home Assistant started or stopped, a reload, settings saved, an update); the journal's chart draws an alarm on across a restart. Older entries stay as they are | each entry kind; a stop with two alarms on; the chart across a restart |
| **I20.6** ✅ | **Minimum flow temperature for mild weather**: the sensor "Suggested lowest water temperature" renamed in the makers' term (EN "Minimum flow temperature for mild weather", PL "Minimalna temperatura zasilania na łagodne dni"), its description saying what it is — the water below which the radiators cannot take the boiler's minimum — and the card saying why it proposes nothing now (no complete burns counted, signals missing, good enough). Existing entity IDs stay | the texts (EN, PL); the card in each state |
| **I20.7** ✅ | **The quiet thermometer named where it matters.** I19.5's repair issue goes (an open one is deleted at the start); where the plugin judges a room — the long burn, rooms keep calling — the why names a thermometer whose last measurement is older than its thermostat's safety delay (VT's default where it has none), with its age | the issue gone; the why with a quiet room named; none for a fresh one |
| **I20.8** ✅ | The user guide (EN, PL), `docs/en/specification/literature.md` (EN, PL) for the sources above, and the changelog under `[Unreleased]`, along the way | — |
| **I20.9** ✅ | **Curve water now** (the owner's request and decision of 2026-12-06, decision 9): a new sensor (EN "Curve water now", PL "Woda z krzywej teraz") shows the water the plugin's curve gives at the outdoor temperature control uses now (Control state's `curve_outdoor_now`, I15.2), held between the lowest and the highest water by the function the Boiler page's curve takes its points from (`core/curve_view.py` `curve_water`) — no second curve. Where no lowest water is entered, nothing holds it up and its attribute is empty, never the 20 °C stand-in. Attributes: the slope, the shift, the bend, the lowest and highest water, the outdoor temperature used and its source, `drives_boiler` (false while control is off: a preview only) and the comfort correction beside the value, never in it; the ramp and a circuit's need are not in it either. Temperatures in Home Assistant's unit. It feeds nothing: not control, not `target`, no write. `control_setpoint` does not change; not with a relay | the value at the outdoor temperature used, control off; held at both limits; no lower clamp without a lowest water; °F; `drives_boiler` off and on with control; the outdoor temperature unknown or not a number, a curve that cannot be read, the correction not known: unknown or empty, never a crash; `control_setpoint` still unknown with control off |

## Order

I20.1, I20.5 and I20.7 first (a wrong figure, missing entries, an issue to remove), then I20.3,
I20.4, I20.2 (on I20.1's stops) and I20.6; I20.9, added the same day, last. All on one local
branch, each step committed after the full checks; one pull request to `dev` at the end (the
owner, 2026-12-06).
