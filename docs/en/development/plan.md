[Polska wersja](../../pl/development/plan.md)

# Development plan

This file is the project's one board of work: what is done, what is being built and what is left
to do, each row with its plan. A plan's own ✅ marks are the fine print of one row.

Status: current.

## In work

Nothing is in work at present.

## To do

Grouped by the release each item is aimed at. 0.5 and 0.6 only read and count; nothing in them
changes what is written to a boiler. 0.4 changes control, each part off by default. The order and the
numbers are the owner's of 2026-12-28.

| Aimed at | Code | What | Plan |
|---|---|---|---|
| 0.4 | 0.3 | The plan of 0.4 and after: enough water flow and fewer starts (0.4), the boiler's data (0.5), where the starts come from (0.6), and the releases after them; each item below gets a step plan first | [`plan-0.3.md`](plans/plan-0.3.md) |
| 0.4 | W61 | The rest of it, after part one (done, below): the bench's percent rooms and the scenarios VG1 to VG6 for the test Home Assistant (they wait for VT 14 and for a bench that asks a decider and can make a relay unreadable); the pins moved to VT 14 once it is a regular release, has been checked and the owner says yes | in W61's plan |
| 0.4 | W9 | The rest of it, after its code (done, below): the bench's rooms with valves in percent and the scenarios HV1 to HV4 for the test Home Assistant (they wait for VT 14 as a regular release); VT 14 read once more before the release | in W61's plan |
| 0.5 | W24 | The boiler's electricity: the power now, the last 24 hours, and what it draws with the burner on and off, from a smart plug; the current is an open question (🔒) | [`plan-w24-boiler-electricity.md`](plans/plan-w24-boiler-electricity.md) |
| 0.5 | W25 | The flame's ionisation current (OpenTherm ID 36), where an entity has it | in W28's plan |
| 0.5 | W26 | The boiler's own counters of starts and hours, to check the plugin's own count; first of 0.5, with the settings panel and the card the other readings use | [`plan-w26-boiler-counters.md`](plans/plan-w26-boiler-counters.md) |
| 0.5 | W27 | The boiler's maximum heating setpoint (ID 57), read as a suggestion; no new cap | in W28's plan |
| 0.5 | W28 | The maker's fault and diagnostic codes, shown as numbers, and the last faults kept; the plan holds W25 and W27 too | [`plan-w28-boiler-readings.md`](plans/plan-w28-boiler-readings.md) |
| 0.5 | W23 | The demand now against VT's thresholds, on the Overview; whether it goes into 0.5 is an open question (🔒) | in W21's plan |
| 0.6 | W10 | The flow diagnostics: the pump's overrun and its running on in frost | in `plan-0.3.md` |
| 0.6 | W7 | The hold's cost in the burner statistics | in `plan-0.3.md` |
| 0.6 | W5 | Duty cycling and a starts budget: counted in 0.6, acting only later, once the owner decides | in `plan-0.3.md` |
| 0.6 | W8 | The zones' pulses known ahead: counted in 0.6, acting only later, as W5 | in `plan-0.3.md` |
| 0.6 | — | Before 0.6, beside 0.5: the simulator learns VT's power criterion, a bypass and a floor zone on a long cycle | in `plan-0.3.md` |
| 0.6 | — | The power-limit issue's "Ignore" held across burns, not within one burn only (from `plan-i24-repair-issues.md`); proposed | in `plan-0.3.md` |
| Later | CH2 | What W32 leaves of a second circuit through the boiler: OpenTherm CH2 on the gateway (its firmware sends 8 °C), the boiler's own module or a picked entity, DIYLess, and more than one such circuit | in `plan-0.3.md` and `plan-w32-water-by-callers.md` |
| Later | W14 | The rest of a circuit behind a mixing valve: a three-point actuator on two switches, the circuit's pump (its main part went out as I28) | in `plan-0.3.md` |
| Later | W11 | What replaces the comfort correction, if anything; after its analysis | in `plan-0.3.md` |
| Later | W12 | A slower fall of the water near its floor, tried in the simulator | in `plan-0.3.md` |
| Later | W13 | The "apply" mode of the lowest water temperature | in `plan-0.3.md` |
| Later | W15, W16 | The second way of working: the boiler, or its own controller, gets a room's temperature and setpoint and sets the water itself; heating on and off stay VT's; through ESPHome, EMS-ESP, a boiler's own thermostat entity or, for a boiler shown to react, an OpenTherm gateway; no version yet (the owner, 2026-12-28) | in `plan-0.3.md` |
| Later | W17 | The wall thermostat as a fallback when Home Assistant fails | in `plan-0.3.md` |
| Later | — | The boiler known better (the scope's S-60 items): its own settings read; the gas worked out from its power where no gas rate is given | in `plan-0.3.md` |
| Later | W20 | I23.6: the analyses' figures kept a year in the daily summaries, with the advisor (its first part, I23.5, went out in 0.2.5) | in `plan-0.3.md` |
| Later | — | The advisor: suggestions with their measured effect, the heating threshold by regression, the heat-up time after a setback | in `plan-0.3.md` |
| Later | — | The burner's starts and the gas compared week by week over the year (from W63) | in W63's plan |
| Later | — | Water-side learning (the curve's shift first, then its slope), then the forecast for slow circuits | in `plan-0.3.md` |
| Later | W21 | One "this zone gets heat now" signal for every zone algorithm, talked over with VT's and SmartPI's authors first (its first part, the outdoor sensor's warning, is done) | in `plan-0.3.md` |
| Later | — | No monitoring mode for the whole plugin: an off or suggest-only choice per automatic feature | in `plan-0.3.md` |
| Later | B0 | A bench that compares versions of the control on the simulator, probably in a repository of its own; nothing built; waits for the owner's decisions (B0); holds nothing up | [`plan-b0-bench.md`](plans/plan-b0-bench.md) |
| Later | — | Other switches (a valve entity as the heating's switch, relay commands beyond a switch), if a user asks | in `plan-0.3.md` |
| Later | — | Room relations as a separate plugin, smaller than Smart Boiler (from `plan-i16-long-burn.md`) | in `plan-0.3.md` |
| Later, parked | T1, T12 | Device templates: the testers' survey (T1) waits until there are testers; the whole J4 (T12) waits for the owner to start it | in `plan-t-device-templates-2.md` |
| Later, parked | M4 | The AI assistants' last step; deferred entirely | in `plan-m-mcp.md` |
| Later, parked | — | Hot-water charging and control; back if testers ask | in `plan-0.3.md` |
| Later, parked | — | The issues to SmartPI's author (°F) and to VT's author (the safety state) | in `plan-0.3.md` |
| Later, parked | — | More devices built in | in `plan-0.3.md` |
| Later, parked | — | `DASHBOARD_VERSIONS` widened when the VTherm Dashboard moves into VT | in `plan-0.3.md` |

## Done

Newest release first; what is marked "Next release" is built and goes out with it. A pre-release's
items went out again in each release after it.

| Release | Code | What | Plan |
|---|---|---|---|
| Next release | — | Smart Boiler brought in line with Zone Boiler Demand: where it decides, the Overview's tile shows its answer, why and what its zones ask for, in place of VT's thresholds, and the line at the top of the Overview and "Boiler now" name it; the same in the AI assistants' status tool and the diagnostics; shown only, control never reads it | in `plan-0.3.md` |
| Next release | W61 | Part one: the boiler starts only with enough valves open — a least sum of openings, one limit to start and a lower one to stop; a lock where a valve cannot be read, with its alarm and its way out; the sensor "Heating held"; Smart Boiler as Versatile Thermostat's decider; a room calls by VT 14's rule (W59 for the rooms whose valves VT regulates); a circuit's own way for the water; the low-flow alarm after 3 minutes of burning, or 5 minutes after the flame went out while the pump still runs against shut valves; one setting, "alarm only" (at first) or "hold heating and alarm" (the owner, 2027-01-01); shown on the page, in the journal, in the assistants' tools and in the diagnostics; holding is off by default. Holding works only with Versatile Thermostat 14; with the tested version 13 it is not offered and the alarm works alone | [`plan-w61-enough-flow.md`](plans/plan-w61-enough-flow.md) |
| Next release | W66 | A room too small to heat alone: rooms marked in the settings count toward the limit of open valves at most as much as the other rooms do, so heat starts for them only together with others; near freezing the switch of W67 decides; shown on the page, in the journal, in the assistants' tools and in the diagnostics. No room is marked at first. Like the limit, offered only with Versatile Thermostat 14. With it the guide's advice on how Versatile Thermostat should call. On the test Home Assistant it is checked with W61's VG1 (to do, above) | [`plan-w66-small-rooms.md`](plans/plan-w66-small-rooms.md) |
| Next release | W67 | The limits near freezing: a switch for each room, on at first, in a tab of its own in the settings. While such a room asks for heat and is below 7 °C, until it is 9 °C, the limit of open valves and the mark "too small to heat alone" do not hold the boiler back; Versatile Thermostat must still call, and with every valve shut nothing starts. A room that is always cold, such as a garage, is unticked. No notice any more about a marked room's long wait. Like the limit, offered only with Versatile Thermostat 14 | [`plan-w67-limits-near-freezing.md`](plans/plan-w67-limits-near-freezing.md) |
| Next release | W68 | The plugin tells what it could not read: the diagnostics file lists the reads that failed since Home Assistant started, by place, with no name of the house; an answer of an assistants' tool says when a part of it could not be read (`incomplete`), so an empty field is no longer taken for "none". Also why a valve was not kept open for the boiler's pump, in the status tool and the diagnostics, and a list of rooms with the rooms' names beside. The findings of the first two test runs on Versatile Thermostat 14 put right with it, and a fault of the restart: on an installation set up since 0.2.3 the boiler was given back first instead of going on with the last command | [`plan-w68-failed-reads.md`](plans/plan-w68-failed-reads.md) |
| Next release | W9 | The last open valves held open until the boiler's pump stops: where Versatile Thermostat would shut the last valve while the burner or the pump still runs, Smart Boiler puts that closing off and closes the valve itself a minute after the pump stopped; an alarm and repairs where a valve did not close; the sensor "Valve held open"; shown on the page, in the journal, in the assistants' tools and in the diagnostics; opt-in, off by default, not offered beside a bypass. Written on the pre-release Versatile Thermostat 14.0.0-beta1 (the owner, 2027-01-01); with the tested version 13 it is not offered | in W61's plan |
| Next release | W4 | A least pause of the boiler after heating, 3 to 10 minutes, a fixed number the user sets, off by default (the owner, 2026-12-28); counted from the step that stops heating, never stopping a burn; offered where VT asks a decider (VT 14). The least burn (W2) was dropped (the owner, 2027-01-01) | in W61's plan |
| Next release | W59 | One rule for every house: a room calls when VT says it heats, whatever the thermostat's type and the circuit; made in most places with W32, in the rest with W61's part one | in `plan-0.3.md` |
| 0.3.3 | W64 | "Gives no heat" also while the boiler pauses by itself: Versatile Thermostat calls, the burner is off and the pump stands, so that SmartPI 1.2.1 can make up for it; one switch for the whole boiler, off by default, and only where the boiler's pump has a signal | [`plan-w64-boiler-pause.md`](plans/plan-w64-boiler-pause.md) |
| 0.3.3 | — | A floor behind a mixing valve the plugin runs starts its curve with slope 0.5, a slope already stored stays; the form warns of a floor on a curve of its own that is too steep; clearer texts of the circuit's settings | no plan of its own |
| 0.3.3 | — | What keeps control from running named to the AI assistants, with the reason an alarm cannot be judged, and shown as a problem on the VTherm Dashboard's Overview; tested on SmartPI 1.2.1 | no plan of its own |
| 0.3.2 | W21 | A warning about a silent outdoor sensor: an alarm and a repair issue once the sensor is gone for half of VT's safety delay, before VT cuts the heat of rooms that want much, or once VT has cut a room; the page and the VTherm Dashboard name the sensor and the rooms cut so far; information only | [`plan-w21-vt-safety-warning.md`](plans/plan-w21-vt-safety-warning.md) |
| 0.3.2 | W29 | The boiler's interface: one card in Analyses, Diagnostics, with its restarts, the failed ignitions and the flame losses of the last 24 hours and 7 days; a sensor that cannot show a restart refused by the form; no false alarm of unstable ignition after a gateway's restart; in the guide, how to have an OpenTherm gateway ask for failed ignitions, flame losses, the flame's current and the diagnostic code (the plugin sends nothing) | [`plan-w29-gateway-health.md`](plans/plan-w29-gateway-health.md) |
| 0.3.2 | W63 | The page's tab "Analyses" rebuilt: three sub-tabs (burner activity, energy, diagnostics); the burner's starts as bars for each day and each hour in place of the hour grid; the energy signature with its result first and an empty card that says what is missing; days of another gas source left out. It changes nothing in control | [`plan-w63-analyses-tab.md`](plans/plan-w63-analyses-tab.md) |
| 0.3.2 | W58 | The rest: a calmer mixing valve, where the plugin runs it by position. While hot water heats the valve only closes, to a position for the hotter water; after 22 minutes it may open again, up to a limit; after hot water it opens more quickly for 10 minutes; and water over 3 K too warm closes it in proportion. The ceiling for a boiler still too cold, the wait for the hot water, the return sensor's field and the learning were tried and left out | [`plan-w58-calm-valve.md`](plans/plan-w58-calm-valve.md) |
| 0.3.1 | W62 | The low-flow warning reads each valve's own opening and each relay's state, so it no longer warns with a valve held open or stays silent with one closed; a room on a relay, or a valve that cannot be read for a while, no longer turns it off; it comes after 5 minutes instead of 15 | in `plan-0.3.md` |
| 0.3.0 | — | Repairs ask about a floor's water in short windows, with a step to confirm it; an old limit above 55 °C is asked about once; every field can be saved from the settings page; Boiler now on the VTherm Dashboard shows the setpoint sent; no check of the rooms that cannot start the boiler alone where Zone Boiler Demand is set up; tested on VT 13.0.2 | no plan of its own |
| 0.3.0 | W32 | The water follows the emitters that call, in any layout: the boiler gives the water of the warmest circuit that calls; several circuits fed straight; the excess before a mixer; a circuit the boiler mixes; one test where the boiler keeps a lowest water of its own; "Restore control" | [`plan-w32-water-by-callers.md`](plans/plan-w32-water-by-callers.md) |
| 0.3.0 | W34 | The measured building values: the heat loss shown from 3 heating days with its accuracy and the progress, the threshold with where the days point, as early; a reset that can be undone, says what it costs and goes into the journal; shown only, nothing for control | [`plan-w34-measured-values.md`](plans/plan-w34-measured-values.md) |
| 0.3.0 | W53 | The minimum flow temperature for mild weather judged by bands of the boiler's real water temperature over weeks, where with control on it never had a value; its estimate from the boiler's power on the diagnosis's own crossover | in W34's plan |
| 0.3.0 | W54 | The burns the minimum flow temperature cannot judge: a burn of 10 minutes or more counts as long whatever ended it; the verdict holds whatever the undecided burns were; "Cannot tell" where it does not | [`plan-w54-undecided-burns.md`](plans/plan-w54-undecided-burns.md) |
| 0.3.0 | W55 | The boiler's water rises at once when a warmer circuit starts to call beside another one, to 2 K below its need, the rest by the ramp; a fall keeps the hold, then goes by the new setting "Floor curve ramp" (empty: as the ramp) | [`plan-w55-water-rise.md`](plans/plan-w55-water-rise.md) |
| 0.3.0 | W58 | First part: the boiler's water rises at once also beside a mixing valve the plugin runs by position; at a step of 3 K or more the valve closes in that step to a worked-out position for 2 minutes of heating, then reopens, and for an hour it only closes while hot water is made. Where the valve cannot follow, the ramp stays | in W55's plan |
| 0.3.0 | W60 | A safety close of a mixing valve run by position always goes out, whatever was written last, and again each minute while it lasts; with the sensor lost and the valve's last reported position open, the boiler's water is held at the circuit's highest after 3 minutes | in `plan-0.3.md` |
| 0.3.0 | W57 | The heating curve as a widget of its own on the VTherm Dashboard's Overview, after Boiler now: it only shows, and only where control sets the water; only the page changes | [`plan-w57-dashboard-curve.md`](plans/plan-w57-dashboard-curve.md) |
| 0.2.8 | — | Tested on VT 13.0.0 and SmartPI 1.2.0, the page built with the VTherm Dashboard's SDK 0.5.2 and tested in the dashboard 0.5.2; Home Assistant 2026.11.0 or later; VT's power threshold read in the advice and the analyses as the running VT reads it (a decimal kW value keeps its fraction from VT 13); the dashboard 0.5 is for VT 13 | no plan of its own |
| 0.2.8 | W38 | The burner's modulation chart at the bottom of the VTherm Dashboard's "The last 24 h", where a modulation signal is picked; it follows the moment picked or played; the page only | [`plan-w38-dashboard-modulation.md`](plans/plan-w38-dashboard-modulation.md) |
| 0.2.8 | W46 | While VT's "off" is held, Control state gives the hold a reason of its own, `vt_off_held`, in place of "VT's central boiler asks for heat"; what is written to the boiler does not change. A new J4 scenario, V11, checks the reason and the readings the drawing uses in three states | [`plan-w46-vt-off-hold-reason.md`](plans/plan-w46-vt-off-hold-reason.md) |
| 0.2.8 | W43 | The code's stale comments put right, and the author's own house out of the code and the scope; comments only. The longest wait after a window closes in an underfloor room stays 6 h, now with a public reason | in `plan-0.3.md` |
| 0.2.8 | W44 | The Polish label of the page's day-to-day comparison: "Zużycie wobec wczoraj", as the plugin's sensor says, and the Polish guide's two places that follow it | in `plan-0.3.md` |
| 0.2.8 | W45 | "Boiler now" once the rooms stop calling: moving water is drawn only as far as the last circuit it enters, the boiler says **burning · no room calls** or **idle · the pump runs**, and its status line says why it stands while rooms call; the page only. A fault the owner saw on the page | [`plan-w45-boiler-now-no-call.md`](plans/plan-w45-boiler-now-no-call.md) |
| 0.2.8 | W41 | A mixing valve's controller whose lowest value is above the circuit's maximum: the boiler's water is held at the circuit's maximum at once when the mixed water is too hot, or its sensor is lost while the controller asks for more, and a repair issue names the controller | [`plan-w41-mixing-range.md`](plans/plan-w41-mixing-range.md) |
| 0.2.8 | W42 | A mixing valve the plugin no longer drives after its hand-back failed: a repair issue names the entity and what to set by hand, stays until the user confirms it, and comes back after a restart only where it was lost; a renamed entity is followed in the settings | [`plan-w42-mixing-hand-back.md`](plans/plan-w42-mixing-hand-back.md) |
| 0.2.8 | W40 | An outdoor sensor found stuck, or reading too warm, stays out of the heating curve until there is evidence that it is good again, also after the weather entity is lost and across a restart; the last day's average that stands in is then the weather entity's alone | [`plan-w40-outdoor-day-mean.md`](plans/plan-w40-outdoor-day-mean.md) |
| — | W47 | J4's V6 and R19 await VT's fresh activation delays (L69), up to 12 minutes; the user guide says how the hold through VT's delay counts. The plugin does not change. Both scenarios passed on the test Home Assistant with VT 13.0.0 on 2026-12-22 | [`plan-w47-delay-hold-call-end.md`](plans/plan-w47-delay-hold-call-end.md) |
| — | W39 | The test Home Assistant is deployed, and J4 is run, from the code on GitHub, never from a local copy: the deploy takes `qas` from GitHub and checks VT and SmartPI first, and J4's runner checks the deployed commit. All eight test instances were deployed so on 2026-12-22. Nothing a user installs changes | [`plan-w39-deploy-from-github.md`](plans/plan-w39-deploy-from-github.md) |
| — | W65 | The full set of tests on GitHub waits about six minutes in place of ten and a half (an estimate, to be measured over the next ten runs): the Python tests run on GitHub's free ARM machines, four at once in place of two; the browser tests run in two jobs side by side; the integration tests' clock is put right, so a timer due exactly at the frozen time runs. The early warnings keep running every test on x64 once a week. Nothing a user installs changes | [`plan-w65-faster-tests.md`](plans/plan-w65-faster-tests.md) |
| — | W49 | A pull request into `qas` that changes documents alone (Markdown under `docs/<language>/`, the READMEs, `CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md` and `CHANGELOG.md`) runs the documents' tests only, in about two minutes, in place of the full set, and so does the push after its merge; it leaves no marker, so the pull request from `qas` into `main` right after such a merge runs the full set itself. Any other file in the change, another base branch, or a deleted or renamed document runs the full set. Nothing a user installs changes | [`plan-w49-documents-lane.md`](plans/plan-w49-documents-lane.md) |
| — | W52 | The full set's tests are dealt into six equal parts in place of four, for a wait of about eight minutes in place of ten; each part records what it collected and kept, and a run passes only where the records add up to every test, once; the early warnings run on the same parts; at each regular release's bookkeeping the number of parts is looked at again. Nothing a user installs changes | [`plan-w52-six-parts.md`](plans/plan-w52-six-parts.md) |
| — | W48 | The tests that guard the whole repository (every module, every document, the translations) run in every local set before a pull request, so what they catch shows before the full run on GitHub, not in it; the list is named in `CLAUDE.md` and `CONTRIBUTING.md`. Nothing on GitHub and nothing a user installs changes | [`plan-w48-local-guards.md`](plans/plan-w48-local-guards.md) |
| — | DR | The documentation's second correction: the scope, the technical document, the test environment and the literature brought in line with the code; the user guide's "How it works" and "Alarms and repair issues" in shorter sentences and paragraphs, with a test that keeps them so; nothing of it is installed by a user | [`plan-dr-docs-second-correction.md`](plans/plan-dr-docs-second-correction.md) |
| — | DC | The documentation brought in line with the code and with itself: the guide, the README pair, the technical document, the scope and the reference codes corrected; this board and the history to 0.2.7; the plans under their new names; tests that guard the documents (links, the twins' headings, the maps, the board's rows, the names in the guide). Nothing of it is installed by a user | [`plan-dc-docs-corrections.md`](plans/plan-dc-docs-corrections.md) |
| — | W37 | The tests on GitHub run once per change: a work branch per change, its pull request into `qas` runs the whole set once, and the same code is confirmed, not tested again, on the way to `main` and a release; the branch `dev` is gone; the deploy to the test Home Assistant records what it put there; locally only what a change touches is run. In use since 2026-12-20; nothing of it is installed by a user. The measure left to the week after the switch was read the same day: a full run takes about 7 to 8 minutes of waiting, a confirmation under 2 minutes | [`plan-w37-ci-stages.md`](plans/plan-w37-ci-stages.md) |
| 0.2.7 | W33 | Central heating held off above an outdoor temperature; on by default at 20 °C, with a band of 1 K | [`plan-w33-outdoor-cutoff.md`](plans/plan-w33-outdoor-cutoff.md) |
| 0.2.7 | W36 | A release made from `main` with no file changed: the workflow writes the tag's version into the zip; first out in 0.2.7-rc.1 | [`plan-w36-release-from-main.md`](plans/plan-w36-release-from-main.md) |
| 0.2.7 | — | Two temperature sensors (the building's heating threshold, the lowest water for mild weather) read in °F where Home Assistant uses °F | no plan of its own |
| 0.2.7 | — | The journal's settings changes shown in Home Assistant's unit | no plan of its own |
| 0.2.7 | — | The boiler drawing's notes where no pump signal is picked, and a relay boiler's note on **Pump running** | no plan of its own |
| 0.2.6 | 0.2.6 | The plan of 0.2.6 and 0.2.7: W35, W36 and W33 | [`plan-0.2.6.md`](plans/plan-0.2.6.md) |
| 0.2.6 | W35 | "Boiler now": the water drawn moving while the burner burns, where no pump signal is picked | in `plan-0.2.6.md` |
| 0.2.5 | 0.2.5 | The fixes before 0.3: the plan of its ten items | [`plan-0.2.5.md`](plans/plan-0.2.5.md) |
| 0.2.5 | W31 | "Boiler now" drawn as the boiler really is | [`plan-w31-boiler-now.md`](plans/plan-w31-boiler-now.md) |
| 0.2.5 | W30 | The heating curve drawn with the usual axes | [`plan-w30-curve-axes.md`](plans/plan-w30-curve-axes.md) |
| 0.2.5 | X | "Experimental" removed from the texts and the documents | [`plan-x-experimental.md`](plans/plan-x-experimental.md) |
| 0.2.5 | I23.5 | A settings save without a hand-back where the write path lapses by itself | [`plan-i23-5-settings-save.md`](plans/plan-i23-5-settings-save.md) |
| 0.2.5 | W18 | The legacy modulation-cap release code removed | [`plan-w18-modulation-cap.md`](plans/plan-w18-modulation-cap.md) |
| 0.2.5 | W19 | The documents brought in line | in `plan-0.2.5.md` |
| 0.2.5 | W22 | Every release titled "Smart Boiler v<version>" | in `plan-0.3.md` |
| 0.2.5 | — | Example automations "heat hot water now" in the user guide, for the OpenTherm Gateway, EMS-ESP and ESPHome OpenTherm | in `plan-0.2.5.md` |
| 0.2.5 | — | Tested on VT 12.1.1 and SmartPI 1.1.3; Home Assistant 2026.11.0 or later; the user guide on SmartPI 1.1 | in `plan-0.2.5.md` |
| 0.2.4 | — | 0.2.3's code, with no change in what the plugin does | no plan |
| 0.2.3 | K7 | The first regular release; its notes describe the whole plugin | in `plan-0.2.md` |
| 0.2.3-rc.1 | I31 | Before the release candidate: the Burner tab's fixes, the alarms' summary, I22.16 at the owner's word, F37, F38 | [`plan-i31-before-rc.md`](plans/plan-i31-before-rc.md) |
| 0.2.3-beta.8 | I26 | The hold of VT's "off": never a start, its length from the installation's own data | [`plan-i26-off-hold.md`](plans/plan-i26-off-hold.md) |
| 0.2.3-beta.8 | I27 | The Overview's chart, readable on a phone | [`plan-i27-overview-chart.md`](plans/plan-i27-overview-chart.md) |
| 0.2.3-beta.8 | I28 | A circuit behind a mixing valve, controlled by the plugin | [`plan-i28-mixing-control.md`](plans/plan-i28-mixing-control.md) |
| 0.2.3-beta.8 | I29 | A mixing circuit shown on every view | [`plan-i29-mixing-views.md`](plans/plan-i29-mixing-views.md) |
| 0.2.3-beta.8 | I30 | Every circuit's supply and return, shown | [`plan-i30-supply-return.md`](plans/plan-i30-supply-return.md) |
| 0.2.3-beta.7 | I22 | "Heat hot water now" as a request, and the page's fixes after the production check (I22.16 went out in 0.2.3-rc.1) | [`plan-i22-heat-now.md`](plans/plan-i22-heat-now.md) |
| 0.2.3-beta.7 | I23 | Heating held through VT's activation delay (I23.5 went out in 0.2.5; I23.6 is in W20) | [`plan-i23-activation-delay.md`](plans/plan-i23-activation-delay.md) |
| 0.2.3-beta.7 | I24 | Repair issues that last, and an "Ignore" that holds | [`plan-i24-repair-issues.md`](plans/plan-i24-repair-issues.md) |
| 0.2.3-beta.7 | I25 | A hot-water setpoint put back that cannot creep | [`plan-i25-hot-water-setpoint.md`](plans/plan-i25-hot-water-setpoint.md) |
| 0.2.3-beta.6 | I19 | Wrong, missing and mixed-up input, everywhere | [`plan-i19-wrong-input.md`](plans/plan-i19-wrong-input.md) |
| 0.2.3-beta.6 | I20 | What the monitor says, after the owner's real data | [`plan-i20-monitor.md`](plans/plan-i20-monitor.md) |
| 0.2.3-beta.6 | I21 | SmartPI 1.0's new inputs and the plugin | [`plan-i21-smartpi-inputs.md`](plans/plan-i21-smartpi-inputs.md) |
| 0.2.3-beta.6 | VD1–VD8 | The plugin in the VTherm Dashboard | [`plan-vd-vtherm-dashboard.md`](plans/plan-vd-vtherm-dashboard.md) |
| 0.2.3-beta.6 | U1–U8 | The plugin's look in the VTherm Dashboard and on the page, with automated tests | [`plan-u-dashboard-ui.md`](plans/plan-u-dashboard-ui.md) |
| 0.2.3-beta.6 | B1–B4 | Boiler now with the installation's drawing, in the VTherm Dashboard | [`plan-b-dashboard-boiler-now.md`](plans/plan-b-dashboard-boiler-now.md) |
| 0.2.3-beta.6 | M1–M3 | The boiler's data for AI assistants, read only (M4 parked) | [`plan-m-mcp.md`](plans/plan-m-mcp.md) |
| 0.2.3-beta.5 | I18 | Time ranges on the Burner tab and the Overview | [`plan-i18-time-ranges.md`](plans/plan-i18-time-ranges.md) |
| 0.2.3-beta.5 | T2–T11 | Device templates: one file per device (T2 went out in 0.2.3-beta.4; T1 and T12 parked) | [`plan-t-device-templates-2.md`](plans/plan-t-device-templates-2.md) |
| 0.2.3-beta.4 | I15 | The settings and the page after the owner's look at the beta | [`plan-i15-settings-and-page.md`](plans/plan-i15-settings-and-page.md) |
| 0.2.3-beta.4 | I16 | Why the boiler did it: the long burn put right, its evidence, the starts, the zones that cannot call | [`plan-i16-long-burn.md`](plans/plan-i16-long-burn.md) |
| 0.2.3-beta.4 | I17 | The fixes after the full J4 on `qas` 9924a54 | [`plan-i17-after-j4.md`](plans/plan-i17-after-j4.md) |
| 0.2.3-beta.3 | I14 | The corrections after the owner's first configuration (its first part went out in 0.2.3-beta.2) | [`plan-i14-first-configuration.md`](plans/plan-i14-first-configuration.md) |
| 0.2.3-beta.1 | I13 | The corrections from the literature | [`plan-i13-literature.md`](plans/plan-i13-literature.md) |
| 0.2.3-beta.1 | I12 | Data through `vtherm_api`; VT's central boiler decides whether to heat | [`plan-i12-vtherm-api.md`](plans/plan-i12-vtherm-api.md) |
| 0.2.3-beta.1 | I11 | Control switched on and off only in the plugin's settings | [`plan-i11-control-switch.md`](plans/plan-i11-control-switch.md) |
| 0.2.3-beta.1 | I10 | The Smart Boiler page in the sidebar, and its cards | [`plan-i10-boiler-page.md`](plans/plan-i10-boiler-page.md) |
| 0.2.3-beta.1 | I9 | The water data for zone algorithms; taken out again by I12 | [`plan-i9-water-data.md`](plans/plan-i9-water-data.md) |
| 0.2.3-beta.1 | I8 | A boiler plugin, one form per menu item | [`plan-i8-boiler-forms.md`](plans/plan-i8-boiler-forms.md) |
| 0.2.3-beta.1 | I7 | A menu of sections, saved once | [`plan-i7-settings-menu.md`](plans/plan-i7-settings-menu.md) |
| 0.2.3-beta.1 | G11 | Comfort, the curve's room, long runs and open windows | [`plan-g11-comfort.md`](plans/plan-g11-comfort.md) |
| 0.2.3-beta.1 | I6 | The setup starts with how the boiler is connected | [`plan-i6-connection-setup.md`](plans/plan-i6-connection-setup.md) |
| 0.2.3-beta.1 | 0.2.3 | The corrections after the review of 2026-10-04 (a plan's name, not the release 0.2.3) | [`plan-0.2.3.md`](plans/plan-0.2.3.md) |
| 0.2.3-beta.1 | 0.2.2 | The step details of plan 0.2.2 | [`plan-0.2.2-details.md`](plans/plan-0.2.2-details.md) |
| 0.2.3-beta.1 | 0.2.2 | The corrections after the review of 2026-09-26 | [`plan-0.2.2.md`](plans/plan-0.2.2.md) |
| 0.2.3-beta.1 | 0.2.1 | The corrections after the review of 2026-09-24, and the user's control model | [`plan-0.2.1.md`](plans/plan-0.2.1.md) |
| 0.2.3-beta.1 | 0.2 | The control base and the first release; its release steps K5 to K7 carry no ✅ in the plan, and 0.2.3, the first release they were for, is out | [`plan-0.2.md`](plans/plan-0.2.md) |
| 0.2.3-beta.1 | 0.1 | The monitor, read only; built 2026-09-24, published with 0.2 | [`plan-0.1.md`](plans/plan-0.1.md) |
| Not released | T | Device templates, the first plan; replaced by the plan of T2–T11 | [`plan-t-device-templates.md`](plans/plan-t-device-templates.md) |
| Not released | W1, W3 | The heat call and its hysteresis; moved to a separate plugin, VTherm Fine-Grained Demand | in `plan-0.3.md` |
| Not released | W6 | "Gives no heat" held a few minutes after heat comes; SmartPI 1.1 does it itself; dropped | in `plan-0.3.md` |
| Not released | W51 | The tests that use neither Home Assistant nor the plugin run once in the full set, not once on each Home Assistant version; planned and not built (the owner, 2026-12-30): on the faster machines of W65 it would save about 20 to 25 seconds (an estimate), it moves 14 test files, and those tests would then run on one Home Assistant version only | [`plan-w51-tests-without-home-assistant.md`](plans/plan-w51-tests-without-home-assistant.md) |
| Not released | W50 | An early warning that passed not run again at every merge while the same releases are out; analysed and not built (the owner, 2026-12-22): it would save only GitHub's machine time, which nobody waits for; it comes back if a pull request's job waits over 60 s for a machine | [`plan-w50-early-warning-once.md`](plans/plan-w50-early-warning-once.md) |

Scope: `docs/en/specification/scope.md`. The author's own assessment of their installation:
`home-assessment.md` (private) — never a source of values for code, defaults, tests or docs.

## Approach — one core, three data sources

Pure logic in `core/` works on one time-series format (flame, flow, return, modulation, DHW,
weather, forecast snapshots, circuits, zones). The same code is fed by:

1. exported history — replay in tests,
2. the simulator — testing control laws,
3. live HA — through the integration layer.

Assessment, monitor and control are one code base, not three projects. The circuit model
(boiler → circuits → zones) is part of the core from 0.1; in 0.2 one curve serves the one written
circuit, a circuit behind a mixing valve the plugin runs has its own target from I28, and
W32 gives circuits fed straight, and one circuit the boiler mixes (ESPHome, EMS-ESP), water of
their own; what W32 refuses stays in CH2 (`docs/en/specification/scope.md` §5).

## Tracks

| Track | Content | Runs on |
|---|---|---|
| A. Core | burn-cycle detection, metrics (starts, burns, condensing, gas, degree-days), DHW detection, circuit model, parameter model with source and confidence, building estimate, control and learning laws | Python 3.14 |
| B. Data | common format, history importer, forecast snapshot store, assessment verdict from live and exported data | Python 3.14 |
| C. Simulator | boiler (minimum power, hysteresis, water volume), house as one mass, one unmixed loop (`sim/custom_components/boiler_sim/profiles.py`), zones; generic profiles per boiler class; mixed and separately controlled circuits with 0.3 | Python 3.14 |
| D. HA integration | own scaffold (`vtherm_hysteresis` as a reference), config flow with simple/advanced levels, entities, translations, `vtherm_api` registration, entity-based transport (read; write from 0.2), built-in OTGW support | test environment |
| E. Release | docs, license, HACS (the Marketplace from Home Assistant 2026.11), VT plugin list submission | — |

## Test environment

Three layers:

1. `core/` tests — plain pytest, no Home Assistant.
2. Integration tests — `pytest-homeassistant` (Home Assistant 2026.11.3) and, on the oldest version
   supported, `pytest-homeassistant` 2026.11.0 (`pytest-homeassistant-custom-component`, 2026.10.4,
   until 2026-12-15): Home Assistant runs inside the test process; no instance, no network.
3. Test HA — a dedicated Proxmox LXC running the official Home Assistant container at a pinned
   version, set up by the user (`devenv/`). The plugin, VT and SmartPI come from this project;
   boiler, rooms and weather come from our own physics simulator, a test-only component
   (`sim/custom_components/boiler_sim`), with real VT thermostats driving its zone valves. The
   test LXC reaches no device on the home network — the production HA, its MQTT broker and the
   real gateway among them: a firewall on the Proxmox host, out of reach from inside the LXC,
   blocks it (2026-10-08). Claude connects only to this instance (`CLAUDE.md`).

Control is tested only against the simulator: acceptance scenarios run first in-process, then in
the test HA. Details: `docs/en/development/plans/plan-0.2.md`, phase J.

The tests run on the newest released versions of VT, SmartPI and `vtherm_api` (the owner's rule,
2026-12-07): today VT 13.0.2, SmartPI 1.2.1 and `vtherm_api` 0.15.0 (SmartPI 1.2.0 until 2026-12-30, VT 13.0.1 until 2026-12-25, 13.0.0 and
`vtherm_api` 0.14.1 until 2026-12-24, VT 12.1.1 and SmartPI 1.1.3 until
2026-12-22, VT 12.0.0 and SmartPI 1.0.2 until 2026-12-15). CI fetches VT and SmartPI on
GitHub's servers by the commits of their releases, so the real-VT tests run on every change
(`docs/en/development/plans/plan-0.2.2.md`, decision 14). The early warnings run the newest
releases out: when one fails on a new release, the pins move to it, with the tests that the new
release changes. The same versions go to the test HA: the deploy checks that VT and SmartPI are the
tests' pins and stops where a newer release is out, for the owner to decide
(`docs/en/testing/test-environment.md`, §3).

The tests run in stages. On a working branch no test starts before its pull request is opened;
until then the tests are run by hand, where the change can reach them. The pull request into
`qas` runs the full set once, on the tree to be merged. The pull request from `qas` into `main`
confirms that code instead of testing it again, where the code and its packages are the same.
A pull request into `qas` that changes documents alone runs only the documents' tests, in about
two minutes, and leaves no marker, so a pull request into `main` right after it runs the full set
itself (`CONTRIBUTING.md`, "Checks").
The test HA takes the newest `qas` from GitHub, never a local copy, on the owner's word. Another
branch only where the owner names it (`--owner-branch`).

Every place data enters the plugin has negative tests (the owner, 2026-12-05/06;
`docs/en/development/plans/plan-i19-wrong-input.md`). The places are the device files, the forms,
the stored options and stores, the entity readings and MQTT payloads, VT's data, the services, and
the page and its commands. Each gets tests for wrong input (type, range, unit, NaN), missing input
(absent, unavailable, empty, stale) and mixed-up input (swapped, duplicated, contradictory). Where
control is involved, the test checks the result at the boiler: nothing wrong is written, a blocker
or a hand-back comes where needed, the message is clear, nothing crashes.

The Smart Boiler page and the plugin's parts in the VTherm Dashboard have tests of their own, in
`frontend/` (`docs/en/development/plans/plan-u-dashboard-ui.md`, "The automated tests"):

- unit tests (`npm test`, vitest), among them each part the dashboard shows, mounted the way the
  dashboard 0.5.2 mounts it, with all it passes (T1);
- browser tests (`npm run e2e`, Playwright, headless Chromium): the Smart Boiler page's views (T3)
  and the plugin in the real VTherm Dashboard 0.5.2 — its released frontend, fetched by
  `scripts/bootstrap_dashboard.sh` and checked against its SHA-256 — with a stand-in Home
  Assistant whose data come from the plugin's own commands (T2). Each view at 1280 and 390 px:
  nothing the dashboard cannot show, no error, layout checks (cards of a row as tall as each other,
  nothing wider than its card, no text cut, the margins, the schematic's size), a screenshot;
- on the test HA, the same views in the real dashboard, shown to the owner (T4), for every
  version that touches the dashboard.

## Releases

One row per published version. 0.1 and 0.2 did not go out alone: they went out together as
0.2.3-beta.1. 0.2.3 and the pre-releases before it were later removed from GitHub's releases page;
their notes stay in [`CHANGELOG.md`](../../../CHANGELOG.md). Releases come early and in small
steps: every release collects data for the next one.

| Release | Date | What it brought |
|---|---|---|
| 0.2.3-beta.1 | 2026-11-29 | The first public version: the monitor (0.1) and the control base (0.2); control off until an administrator switches it on |
| 0.2.3-beta.2 | 2026-11-30 | The corrections after the first configuration: safety, the setup, the plugin's memory, the monitor, the page |
| 0.2.3-beta.3 | 2026-11-30 | The heating curve set as boiler makers set it, hot water as the boiler does it, values resting on published evidence |
| 0.2.3-beta.4 | 2026-12-04 | Plainer settings and page, a boiler diagnosis, why the boiler did it, the fixes after a full J4 |
| 0.2.3-beta.5 | 2026-12-06 | One device file per device; time ranges on the page; the page in the sidebar a setting |
| 0.2.3-beta.6 | 2026-12-08 | The plugin in the VTherm Dashboard, data for AI assistants, wrong input caught everywhere, SmartPI 1.0's inputs |
| 0.2.3-beta.7 | 2026-12-09 | "Heat hot water now" as a request, repairs that last, heating held through VT's activation delay |
| 0.2.3-beta.8 | 2026-12-11 | A circuit behind a mixing valve run by the plugin, every circuit's flow and return, the hold of VT's "off" put right |
| 0.2.3-rc.1 | 2026-12-12 | The release candidate: the code meant for 0.2.3, meant to run a week on a real boiler |
| 0.2.3 | 2026-12-14 | The plugin's first regular release |
| 0.2.4 | 2026-12-14 | 0.2.3's code, with no change in what the plugin does |
| 0.2.5 | 2026-12-16 | The fixes before 0.3: "Boiler now" as the boiler is, the curve's usual axes, no hand-back at a settings save, Home Assistant 2026.11.0 |
| 0.2.6 | 2026-12-16 | "Boiler now": the water drawn moving while the burner burns |
| 0.2.7-rc.1 | 2026-12-17 | A pre-release, the first made the new way: from `main` with no file changed, the zip carrying the version (W36) |
| 0.2.7 | 2026-12-19 | Central heating off above an outdoor temperature; each release's zip carries its own version |
| 0.2.8-rc.1 | 2026-12-23 | A pre-release of 0.2.8, on the same commit |
| 0.2.8 | 2026-12-23 | Faults put right: an outdoor sensor left out stays out, a mixing valve's cap and its failed hand-back's notice, "Boiler now" once the rooms stop calling; the burner's modulation in the VTherm Dashboard; tested on VT 13 and SmartPI 1.2 |
| 0.3.0-rc.1 to rc.4 | 2026-12-26 and 27 | Pre-releases of 0.3.0, each with everything of the one before |
| 0.3.0 | 2026-12-27 | The boiler's water follows the circuits that call, each circuit with water of its own; the heat loss and the heating threshold shown early; a mixing valve always told to close when its water is too hot; the heating curve in the VTherm Dashboard |
| 0.3.1 | 2026-12-28 | The low-flow warning reads the valves and relays as they stand, and comes after 5 minutes instead of 15 |
| 0.3.2-beta.1 | 2026-12-29 | The pre-release of 0.3.2, the very same code |
| 0.3.2 | 2026-12-30 | A warning about a silent outdoor sensor, before VT cuts the rooms' heat; the restarts of the boiler's interface, the failed ignitions and the flame losses counted; Analyses in three sub-tabs; a calmer mixing valve, where the plugin runs it by its position |
| 0.3.3-beta.1 | 2026-12-30 | The pre-release of 0.3.3, the same plugin code |
| 0.3.3 | 2027-01-01 | "Gives no heat" also in the pauses the boiler makes by itself (W64), with a switch, off by default; a gentler start of the curve for a floor behind a mixing valve; what keeps control from running told by the assistants and the Overview; tested on SmartPI 1.2.1 |
| 0.4 | aim: to be set; waits for VT 14's regular release | Enough water flow and fewer starts: a least sum of valve openings, a valve held until the pump stops, and a least pause; each off by default |
| 0.5 | aim: to be set | The boiler's data, read and shown only |
| 0.6 | aim: to be set | Where the starts come from, observed and counted only |
| Later | aim: 2027 | The order set when planned: more circuits, the water temperature, the thermostat-like mode, the boiler known better, the advisor, water-side learning, fewer starts once the owner decides |

Targets are aims, not commitments. The simulator stays minimal: enough to accept 0.2 before it
reaches a real boiler.
No release reaches a real boiler before it passes in the test environment. Automated tests run
in-process; Claude connects only to the test HA.

The closed history of this plan — the long Releases table, the open points of the review K4,
the way to 0.2.3 — is in [`history-to-0.2.7.md`](history-to-0.2.7.md),
in English only. The code reviews are listed in [`reviews/README.md`](reviews/README.md).

## Before 0.3

- Decision gate after 2–4 weeks of heating data from 0.2: full scope, slimmed scope, or
  stop after 0.2.

Everything else open before 0.3 is on the board, under "To do".

Where each item below stands is on the board above; these notes are kept here because no plan
holds them.

- **The thermostat-like mode through a boiler's thermostat entity** (the owner's decision of
  2026-12-06): the form asked of VT in
  [versatile_thermostat#2154](https://github.com/jmcollin78/versatile_thermostat/issues/2154),
  where two users report the same rule working with a heat pump and with a boiler
  (`research/2026-12-06-discussion-211-vtherm-dashboard.md`). Today the plugin only switches such
  an entity between heat and off, as a relay.
- **Ideas from `vtherm_api`** (read on 2026-11-22), none needed for the beta:
  - *The zones' pulses known ahead.* VT tells a feature manager when each zone's cycle starts and
    how long it heats (`async_on_underlying_power`, since `vtherm_api` 0.9.0). The plugin could tell
    a short gap between two zones from a real end of demand, the gap that stops the burner with
    VT's 5-minute cycle.
  - *One signal for every zone algorithm: "this zone gets heat now".* It would be a small optional
    contract in `vtherm_api`, talked over with VT's and SmartPI's authors first, with the working
    plugin as the evidence, and no pull request before they agree.
- **The VTherm Dashboard's move into VT** (its author, 2026-12-07, discussion #211): no 1.0 is
  planned; the dashboard may be built into Versatile Thermostat; its SDK and hooks stay the
  standard. When it moves, check which version plugins are checked against and widen
  `DASHBOARD_VERSIONS` (`dashboard.py`, today `>=0.3.0-0,<1.0`) before our parts disappear.
