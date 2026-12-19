[Polska wersja](../../../pl/testing/reports/unreleased.md)

# Test report — unreleased (after 0.2.6)

Status: current.

The runs after the release 0.2.6. Its report is [`0.2.6.md`](0.2.6.md); 0.2.5's, with the runs
between 0.2.4 and it, is [`0.2.5.md`](0.2.5.md); 0.2.4 holds 0.2.3's code, whose report, with every
run before it — J4 on the test Home Assistant from 2026-10-08 to the codes aj, ak and al of
2026-12-13, the automated tests and the findings —, is [`0.2.3.md`](0.2.3.md), and 0.2.4's own is
[`0.2.4.md`](0.2.4.md). The plain-language reports of these runs are
[`2026-12-18-ao-test-report.md`](2026-12-18-ao-test-report.md) (code ao, 18 and 19 December) and
[`2026-12-19-ap-test-report.md`](2026-12-19-ap-test-report.md) (code ap, 19 December).

| | |
|---|---|
| Version | the manifest reads 0.0.0 since #534 (the release writes the tag's version into its zip); the commits tested are `qas` 634eb54a (code ao) and bcea18fc (code ap) |
| Automated tests | the pull requests' checks (section 3) |
| J4 | code ao, section 4.1: 21 runs, all passed; by hand the outdoor cut-off on the relay and the stand-alone paths, the pages while it holds, its fields through the saves, and on 2026-12-19 at a value of its own, out of range and with Home Assistant in °F; no fault in the cut-off; F40 in the plugin from before this code (two temperature sensors wrong in °F); L62 to L65 for the runner, O7 and O9 on the page, O8 in the form. Code ap, section 4.2: #541's fixes of F40, O7, O8, O9, L62 and L64 hold — 8 runs passed, the °F items and the texts by hand; new: O10 (the no-pump note on a relay that reads nothing else) and L66 (no J4 step reads the plugin's sensors in °F) |

## 1. Version and code

| Code | Commit | What it is | Tested |
|---|---|---|---|
| ao | `qas` 634eb54a | 46eb16c2 (code an) + #523 (#521 S3 stores the floor's curve again, L60 and L61; #522 0.2.5's preparation), #526 (#525 0.2.5's notes), #529 (#527 plans; #528 "Boiler now" draws the water moving with no pump signal picked, W35), #532 (#531 0.2.6's preparation), #535 (#534 a release made from `main` with no file changed, W36: the manifest 0.0.0, `hacs.json` installs the release's zip), #539, merged 2026-12-18 22:24:28 UTC, 28 checks passed and 3 skipped (#537 plans; #538 the outdoor cut-off, W33: central heating held off above an outdoor temperature, the options' minor 35 and a one-time notice, the binary sensor, the journal, the page, the widgets, the diagnostics and the MCP tools; `sim/custom_components/j4_faults` deletes the new notice at its restores, 7 lines; new J4 scenarios OC1 to OC5) | 2026-12-18, 22:34–23:23 UTC |
| ap | `qas` bcea18fc | 634eb54a (code ao) + #542, merged 2026-12-19 09:52:01 UTC, 28 checks passed: #540 (code ao's report, documents only) and #541, merged into `dev` 09:43:46 UTC, 17 checks passed and 3 skipped — the fixes after code ao: F40 (`sensor.py`: a temperature sensor's native unit stays °C, Home Assistant converting it), O8 (`config_flow.cutoff_placeholders`: in °F the threshold's and the band's texts as their fields show them), O9 (`frontend/src/journal.ts`: a setting's change in Home Assistant's unit, a difference as °C or °F, never K; the page rebuilt), O7 (the no-pump note and the Pump running help name their condition), L62 (G2 and X1 check the cut-off's fields), L64 (`cutoff.room_calls` waits for the living room's own call, its duty full and its valve on, 70 s in a row), and their tests | 2026-12-19, 09:59–10:54 UTC |

0.2.6 (`main` ee92986d) holds the plugin of `qas` a9a94962, so its change #528 was looked at on the
bench here for the first time (4.1). #534's release flow was tried on 2026-12-17 with v0.2.7-rc.1
through Home Assistant's own Marketplace (W36-Q1, on instance 2): not run again.

## 2. Environment

| Part | Version |
|---|---|
| Home Assistant | 2026.12.1 (the plugin's oldest supported: 2026.11.0, `hacs.json`) |
| Versatile Thermostat | 12.1.1 (tag `12.1.1`, b81c03f) |
| SmartPI | 1.1.3 (tag `1.1.3`, 18ae93e) |
| VTherm Dashboard | 0.4.0 (its release ZIP, digest checked on 2026-12-16) |
| `vtherm_api` | 0.14.1 |
| Python | 3.14.10 (Home Assistant's image) |

The same as for code an. 634eb54a with the simulator's components went onto five instances, their
storage and recorder copied before (`config/.pre-634eb54-2026-12-18`), each container made anew:
1 (gateway with an OpenTherm thermostat), 3 (relay), 7 (entity) and 8 (stand-alone) updated in
place, 22:34–22:40 UTC; 2 set up anew as a gateway with the runner's own set-up
(`setup_instance.py`, which answers the "Control mode" form's second showing), 22:42–22:44 UTC.
2's first try stopped at the deploy's removal of the old plugin files: Home Assistant had written
files of its own into them during W36-Q1, when 2's `custom_components` was mounted writable; they
were removed as root and the set-up run again (the bench's matter, not the plugin's). 4, 5 and 6
were not touched (they still run 67dc3dee's plugin). The runner's base did not move since code am
(`devenv/j4/options.py`, `base.py` and the role files are the same), so no base was walked in
place. The manifest read 0.0.0 on all five (#534). After the runs the plugin's log was clean on 2,
3 and 8; on 1 it held only Y1's own cap warning, on 7 only N1's own "write failed" warnings while
its device was out of reach.

Code ap, the same stack: bcea18fc with the simulator's components updated in place on 1 (gateway),
2 (gateway) and 3 (relay), their storage and recorder copied before
(`config/.pre-bcea18f-2026-12-19`), each container made anew, 09:59–10:05 UTC. No base file moved
(`base.py`, `devenv/config/`, the simulator), so no base was walked. 4, 5 and 6 keep 67dc3dee's
plugin, 7 and 8 634eb54a's: no run touched them. After the runs the plugin's log was clean on all
three; control off; the bench's own `zone_cycle_short` issues as before, and on 3 code ao's
upgrade notice, never dismissed there.

## 3. Automated tests

On #539 (`dev` → `qas`): 28 checks passed and 3 skipped — the tests on the oldest supported and
the supported Home Assistant (core and four parts each), the early warnings against the newest
Versatile Thermostat and SmartPI, the newest `vtherm_api` and the newest VTherm Dashboard SDK, the
Boiler page and its tests in a browser, hassfest and the HACS check. #538's description gives its
local counts before the merge — the core tests 4113, the others 7901 and 1 skipped, vitest 1588
in 60 files, the browser tests with the new `now-outdoor-cutoff` case, `ruff` and `mypy` clean —;
not re-run here. #523 to #535: the checks of the pull requests they carry passed (17 passed and 3
skipped on each of #521, #522, #528, #531 and #534).

Code ap: on #542 (`dev` → `qas`) 28 checks passed, the early warnings among them; on #541 (into
`dev`) 17 passed and the 3 early warnings skipped. #541's description gives its local counts — the
core tests 4113, the others 7980 and 1 skipped, vitest 1601 in 60 files, `ruff` and `mypy` clean —;
its tests for the fixes: `test_cutoff_placeholders_units.py` and `test_temperature_sensors_units.py`
(new), `test_journal_units.py` (new) and `journal-entries.test.ts`, and the runner's own in
`test_j4_cutoff.py`, `test_j4_device_files.py` and `test_j4_scenarios.py`. Not re-run here.

## 4. J4 in the test Home Assistant

### 4.1 `qas` 634eb54a: the outdoor cut-off, "Boiler now" with no pump signal, S3's floor (code ao, 2026-12-18)

Narrowed to the changes: the scenarios #523's and #539's "J4 impact" name (OC1 to OC5, Y1, Y2, Z5,
C2, E5, G2, X1, S3, S4), one heating run on each other write path (R1 relay, N1 entity), DB1 on
every instance a scenario ran on (#528 and the cut-off change "Boiler now" and the widgets), and by
hand what no scenario reaches. The cut-off holds only above 20 °C outdoors; every other scenario
runs at 3 °C, where it never acts. Five instances side by side, 22:37–23:23 UTC.

| ID | Instance | Time (UTC) | Result | What it showed |
|---|---|---|---|---|
| OC1 | 1 (gateway) | 22:37–22:43 | pass | at 25 °C with the living room calling: no heat for 60 s — VT's helper on, the gateway's CH enable off and no flame at 13 of 13 reads —, control idle with the reason `outdoor_cutoff`, "Heat call" `outdoor_cutoff`, "boiler gives no heat" on with `outdoor_cutoff`, the binary sensor "Outdoor cut-off" on, the journal's `cutoff_start`; at 19.5 °C, inside the band, still none and no end; at 18.5 °C heat 10 s after, the binary sensor off, `cutoff_end` |
| OC2 | 1 | 22:43–22:53 | pass | holding at 25 °C: both outdoor signals lost for 180 s — still no heat at 37 of 37 reads, the value held, its source `held`; back — still none, no start or end in the journal; VT's "Frost protection" with the living room at 4 °C — VT's frost call held off, no heat; the entry reloaded at 25 °C — holding again once its recognition period ended, no heat for 60 s, control on. At the reload the plugin handed the boiler back to the wall thermostat for its down-time (`setpoint 20`, `CH on`, then `setpoint 0`), as every reload does; the flame stayed off from 22:43 to 22:54 |
| OC3 | 1 | 22:53–22:54 | pass | a threshold of 10 °C with a band of 1.5 K (heat back at 8.5 °C) refused on the band's field, `outdoor_cutoff_below_floor`; nothing saved, "Control mode" and Control state still 20 °C with 1 K |
| Y1 | 1 | 22:55–22:59 | pass | from beta.1's store: migrated to minor 35, the owed hand-back first, no modulation command, the cap warning; the one-time notice `outdoor_cutoff_on_<entry>` with the threshold 20 °C; control blocked by the underfloor question until it was answered "no", then it takes the boiler |
| Y2 | 1 | 22:59–23:01 | pass | from beta.2's store: minor 35, the curve within 1 K, the cut-off's notice, the hot-water leftovers left alone, nothing written for hot water, control takes the boiler |
| DB1 | 1 | 23:03–23:05 | pass | the plugin in the VTherm Dashboard 0.4.0 |
| G2 | 2 (gateway, set up anew) | 22:44–22:47 | pass | "monitoring only" saved and the switch refused, nothing written; full control saved again. Its checks do not reach the cut-off's fields (L62; by hand below) |
| C2 | 2 | 22:47–22:54 | pass | the outdoor sensor failed: the weather entity instead (`outdoor_weather`), the override held |
| E5 | 2 | 22:54–23:04 | pass | VT's "Stopped" with the burner burning: the gateway's CH enable off 0.0 s after, control idle 2.0 s after, off for the next 30 s, no hand-back, no frost issue |
| X1 | 2 | 23:05–23:12 | pass | the gateway's device file broken: control monitors only, the boiler handed back; "Control mode" keeps full control and a save takes "Control on"; the file back, control takes the boiler again. Its checks do not read the cut-off's fields (L62) |
| OC4 | 2 | 23:13–23:17 | pass | both signals lost and a stored reading two hours old: heat where VT calls once started, the status `no_live_reading` on `cold_day`, the binary sensor off; the signals back at 25 °C: held off again 10 s after, no heat for 60 s, `cutoff_start` |
| OC5 | 2 | 23:17–23:20 | pass | holding at 25 °C, the sensor lost: the weather entity's 17.5 °C shown with the source `weather`, still no heat for 60 s, no end, all within the hour; the sensor back at 17 °C: heat 10 s after, `cutoff_end` |
| DB1 | 2 | 23:21–23:23 | pass | |
| R1 | 3 (relay) | 22:42–22:46 | pass | the relay on with a valve open, off 130 s after the valves closed (the 120-s hold), on again |
| DB1 | 3 | 22:53–22:55 | pass | |
| N1 | 7 (entity) | 22:39–22:43 | pass | a held device out of reach 20 s: the setpoint and the heating switch sent again, no alarm, heating |
| DB1 | 7 | 22:44–22:46 | pass | |
| S3 | 8 (stand-alone) | 22:39–22:44 | pass | the floor's circuit taken off, a curve saved under control: the override held at 90 of 90 polls, no hand-back, journal `settings`, `kept_at_save`; the circuit put back with its curve — S4's base line holds `mixing.mixing_shift` 0.0 again (L61 fixed) |
| S4 | 8 | 22:44–22:45 | pass | the floor's drive regulating (command 29.5 read back), the save handed back with `mixing_holding` (the plugin's log at 22:44:23) |
| Z5 | 8 | 22:46–22:49 | pass | the old run's raise (56.0 °C) put back to 50.0 °C once; migrated to minor 35 without the script's field; no repair issue naming the hot-water value, no request. Its checks do not look at the cut-off's notice, which #539 says its restore now deletes: on 8 it was there at 22:44 and gone at 23:38 |
| DB1 | 8 | 22:59–23:01 | pass | |

**The upgrade's notice** (read right after the deploy, 22:37–22:44 UTC): on the four instances
updated in place the entry at minor 35, no cut-off key stored, and one cut-off warning in Repairs,
`outdoor_cutoff_on_<entry>` (beside the bench's own `zone_cycle_short` ones, on all five), fixable, its placeholders threshold "20 °C" and band "1 °C"; on 2, set
up anew, minor 35 and no notice. The binary sensor "Outdoor cut-off" off at 3 °C on all five, 20 °C
with 1 K.

**By hand: the cut-off on the paths OC1 to OC5 do not take** (OC1's own steps from
`devenv/j4/cutoff.py`, run on another instance with a sampler every 10 s):

- Relay, 3, 22:48–22:52: the on/off decision (`_on_off_decision`; a relay sets no water
  temperature). With the simulator's relay read in place of the gateway's CH enable: at 25 °C and
  at 19.5 °C the relay off at 13 of 13 reads each while VT called, the reason `outdoor_cutoff`, the
  binary sensor on, `cutoff_start`, no end inside the band; at 18.5 °C the relay on 10 s after,
  `cutoff_end`. Pass.
- Stand-alone with the floor behind a mixing valve, 8, 22:51–22:58: no heat at any read while it
  held (the CH enable off, no flame); the floor's target at 20.0 °C, the lowest of its curve at
  25 °C, and its valve from 81.8 % to 0 % in about 3.5 minutes, the circuit still `regulating`; at
  18.5 °C heat 10 s after (`demand`, `mixing_only`), `cutoff_end`. 8's valve is on drive A (a
  controller taking a target, `setup_instance.py` `MIXING_ROLES`): under the cut-off the plugin
  writes the curve's target to it as before, and the valve closed because the mixed water was above
  it; the cleared claims that close a valve "as at 'Stopped'" (#538, `core/controller.py`) act on
  drive B, the valve taking a position, which only 7 has (L63). Three of OC1's checks failed in
  this run: at 25 °C VT called at only 4 of 13 reads — VT's helper off from 22:52:29 to 22:56:32,
  the living room at 100 % from 22:52:11 but on only at VT's next cycle (Home Assistant's history
  of 8) —: VT's timing, not the plugin (L64). Inside the band VT called at 13 of 13 reads with no heat.

**By hand: the pages while the cut-off holds** (1, 23:07–23:12 UTC, the pack's own steps:
`hold_at_warm`, then `back_to_base`; headless Chromium, Polish, 1280 px; no console, page or drawn
error): while VT calls, the Overview's hero reads "Postój · VT woła — ogrzewanie wstrzymane powyżej
20,0 °C (na zewnątrz 25,0 °C)" (idle · VT calls — heating held off above 20.0 °C, 25.0 °C outdoors),
"Boiler now" says the same in the boiler, Status and alarms has an "Outdoor cut-off" card
(threshold, band, outdoor value, source, since), the journal its start and end; the VTherm
Dashboard's overview and our tab show the same text. While VT does not call (between its cycles)
the reason is not shown, by design; the binary sensor stays on. The diagnostics hold
`control.outdoor_cutoff` (holding, threshold, band, source, since).

**By hand: the cut-off's fields through the saves** (1, 23:20–23:21 UTC): 22 °C with 2 K saved in
"Control mode"; saved again with only the control mode given — still 22 with 2; "monitoring only"
(its form hides the three fields), then full control again — still 22 with 2 in the form and in
Control state; the defaults put back. Pass. This is what G2 and X1 do not check (L62).

**By hand: "Boiler now" with no pump signal picked** (3, 22:56–22:58 UTC, the relay heating, the
flame on): the boiler reads "pali · nie wiadomo, czy na ogrzewanie, czy na ciepłą wodę" (burning ·
not known whether for heating or hot water), the pipes grey and no water drawn moving — #528's rule
(`movesOn`) needs the burner's side, and the relay instance's combi boiler has no hot-water signal.
The note below the drawing says the water is drawn moving "while the burner burns" (O7). No
instance on the bench picks no pump signal with a known side (L65).

**By hand, 2026-12-19: the cut-off at a value of its own, out of range, and in °F** (2, the gateway
set up anew; its storage copied first; `devenv/j4/cutoff.py`'s steps; before each window the
living room's valve waited for on, and from 08:07 its full call in a cycle of its own — `on_percent`
1 and the valve switched on in that cycle —, after the first °F window failed on the valve alone
(L64); asked by the owner):

- A value of its own, 07:56–08:02 UTC: 22 °C with 2 K saved and stored. At 21.5 °C, control
  started: heat, the status `below` — at the default 20 °C it would hold. At 23 °C: held, no heat
  at 13 of 13 reads with VT calling, `outdoor_cutoff`, the binary sensor on, `cutoff_start`. At
  21 °C, inside the band: still held at 13 of 13, no end. At 19.5 °C: heat 10 s after,
  `cutoff_end`. The defaults put back. Pass.
- Out of range, 08:02–08:03 UTC, "Control mode" through Home Assistant's options flow, nothing
  saved: 9.5 and 30.5 °C, a band of 0.4 and 3.5 K refused by the fields' own bounds (HTTP 400, "Value
  9.5 is too small"); 11.5 °C with 3 K and 10 °C with 1.5 K refused on the band's field,
  `outdoor_cutoff_below_floor`; 10 with 1, 12 with 3, 30 with 3 and 10 with 0.5 taken (the edges).
  10 °C with 1 K — back at 9 °C, the floor — then saved: stored, Control state 10 with 1, no repair
  issue; the defaults put back. The Boiler page's own settings refuse a band of 3.5 K and 35 °C
  (`invalid_value`) and 11.5 with 3 (`outdoor_cutoff_below_floor`), saving nothing. Pass.
- Home Assistant in US customary units, 08:03–08:15 UTC (VT's limits and the zones set in °F, as
  T1 does): "Control mode" shows 68 °F and a band of 2 °F, its bounds 50–86 °F and 1–5 °F on a
  1 °F step, the same bounds and step on the Boiler page's settings; 49 and 87 °F and a band of
  6 °F refused by the bounds, 51 °F with 3 °F by the floor (48.2 °F); 52 with 3 taken. The page's
  settings refuse a band of 6 °F (`invalid_value`) and 51 with 3 (the floor).
  Saved as shown: the stored values kept. 75 °F with 3 °F saved: stored as 23.89 °C and 1.67 K,
  shown again as 75 and 3, on the form and on the page. At 25 °C outdoors (77 °F): held; Control state and the binary sensor say
  75.0 °F, 3.0 °F and 77.0 °F; no heat at 13 of 13 reads once the living room called in a cycle of
  its own (08:07–08:10; the first window, 08:05–08:06, failed two checks as L64: VT's helper went
  off with the living room's earlier duty of 0.32 at 08:05:23–08:05:29). At 73.4 °F, inside the
  band: still held, no end; at 71.6 °F, below 75 − 3: heat 10 s after, `cutoff_end`. Pass.
- The pages in °F, 08:10 UTC, while it held (headless Chromium, Polish, 1280 px; no console, page
  or drawn error): the hero "VT woła — ogrzewanie wstrzymane powyżej 75,0 °F (na zewnątrz
  77,0 °F)", "Boiler now", the Status card "próg 75,0 °F · pasmo 3,0 °F · na zewnątrz 77,0 °F",
  the journal's start and end ("na zewnątrz 77,0 °F, próg 75,0 °F"), the VTherm Dashboard's
  overview and our tab, all in °F. Two things are not: the journal's settings entries, "Próg
  odcięcia: 20 °C → 23,89 °C · Pasmo odcięcia: 1 K → 1,67 K" (O9); and the Status tab's Building
  card, "Próg grzania budynku — Domyślna (reguła kciuka) -9,4 °C", 15,0 °C on metric instance 1
  (F40). In the form, the band's help text gives 1.8 °F (O8). The VTherm Dashboard's own outdoor chart said
  "from 3 °F to 77 °F": its history before the switch, recorded in °C — the dashboard's, not the
  plugin's.
- Back in metric, 08:15–08:17 UTC: units, VT's limits (7–35 °C) and the zones' targets as before,
  the building threshold 15.0 °C again, the defaults stored, control off; nothing from the plugin in
  the log, only VT's own power-manager warnings and the recorder's on VT's slope sensors changing
  unit.

### 4.2 `qas` bcea18fc: the fixes after code ao (code ap, 2026-12-19)

Narrowed to #541's changes: the scenarios whose code changed (OC1 to OC5 for L64, G2 and X1 for
L62), DB1 for the rebuilt page, and by hand what no scenario reaches — F40, O8 and O9 with Home
Assistant in °F on 2, O7 on 3 and 2. Three instances side by side, 10:02–10:37 UTC.

| ID | Instance | Time (UTC) | Result | What it showed |
|---|---|---|---|---|
| OC1 | 1 (gateway) | 10:02–10:10 | pass | as in code ao. Each step now waited for the living room's own call — its duty 1, its valve on and VT's helper on, 70 s in a row (L64) —, seen 175 s and 70 s after the room was set |
| OC2 | 1 | 10:10–10:30 | pass | as in code ao; the own call seen after 280 s, 75 s (the frost call at 4 °C) and 70 s; it took 20 min (10 in code ao), mostly these waits (425 s in all). At the reload the same hand-back for the plugin's down-time (`setpoint 20`, `CH on`, `setpoint 0`), then control's own (`setpoint 21.3`, `CH off`); no heat at 13 of 13 reads after it |
| OC3 | 1 | 10:30–10:31 | pass | as in code ao |
| G2 | 2 (gateway) | 10:03–10:06 | pass | "monitoring only" refused the switch, nothing written. Its new checks (L62): with full control "Control mode" shows the cut-off's three fields (on, 20.0, 1.0); in monitoring only none of them; full control again shows them with the same values |
| X1 | 2 | 10:06–10:12 | pass | as in code ao; its new check (L62): while the device file blocks, "Control mode" shows the three fields, and a save keeps them (on, 20.0, 1.0 before and after) |
| OC4 | 2 | 10:12–10:19 | pass | as in code ao, but released on the day's mean — `no_live_reading` on `average_24h` (code ao: `cold_day`; the scenario takes either); the own call seen after 220 s |
| OC5 | 2 | 10:19–10:23 | pass | as in code ao; the own call seen after 70 s |
| DB1 | 2 | 10:27–10:29 | pass | the plugin in the VTherm Dashboard 0.4.0, the rebuilt page |

**By hand: Home Assistant in °F** (2, 10:29–10:36 UTC; `units_f.py` with the pack's steps — the
runner's clean start, VT's limits and the zones set in °F as T1 does —, then back):

- O8, "Control mode"'s texts (the options flow's placeholders): in metric "20 °C", "10 °C",
  "30 °C", the band "1 °C", "0.5 °C", "3 °C" and the floor "9 °C", as before; in °F "68 °F",
  "50 °F", "86 °F", the band "2 °F", "1 °F", "5 °F" — what the fields show —, and the floor
  "48.2 °F", its exact conversion. Pass.
- F40, the plugin's temperature sensors. Switched to °F as T1 switches (`config/core/update` with
  the unit system only), the building's heating threshold (one of F40's two) read "15.0 °C" — value
  and unit agree, but not in °F —: Home Assistant had pinned these sensors to °C
  (`sensor.private.suggested_unit_of_measurement` "°C" in the entity registry, read at 10:32 and
  logged in the bench's decisions log). It pins a sensor's old unit when the sensor is added again —
  its integration reloaded, as each save of the plugin's options does — with a unit other than the
  one it was registered in; here most likely from code ao's saves in °F (08:03–08:15 UTC), the
  registry kept by the in-place deploy. Switched with `update_units` (Home Assistant's settings ask
  the user; the initial units worked out again): the threshold "59.0 °F", the curve's water now (a
  control sensor #541 did not touch) "103.82 °F", the three sensors without a value — the other of
  F40's two, the minimum flow for mild weather, among them — in °F. Pass. The Status tab's Building
  card: "Próg grzania budynku — Domyślna (reguła kciuka) 59,0 °F" (headless Chromium, Polish, 1280
  px; no console, page or drawn error). Asked again by the report's review, 10:49–10:54 UTC, after
  `update_units` in metric had cleared the pins: a switch without `update_units` gave "59.0 °F" and
  "103.82 °F" at once, nothing pinned; the plugin's entry then reloaded in °F pinned all five to °C,
  reading "15.0 °C" and "39.9 °C" — the right figures, where code ao's pinned threshold read −9.44
  °C. VT's living-room sensor was already pinned to °C after the switch, most likely by the save of
  VT's limits in °F, which reloads VT. 2 back in metric with `update_units`, no pin left.
  `units_f.py` logged 8 FAIL lines in `f_on`: 2 its own fault (its expected texts lacked the empty
  `cutoff_hint` key it also read, the values all as expected), 6 its expectation of °F where Home
  Assistant held the pinned °C. No J4 step reads these sensors in °F (L66).
- O9, the journal's settings entries (the cut-off's; every other setting by #541's tests): 75 °F
  with 3 °F saved at 10:31:03 (stored 23.89 °C and 1.67 K); the journal reads "Sterowanie · Pasmo
  odcięcia: 1,8 °F → 3 °F · Sterowanie · Próg odcięcia: 68 °F → 75 °F", and the older entries in °F
  too — 22 °C with 2 K as "71,6 °F" and "3,6 °F". Back in metric: "Pasmo odcięcia: 1,67 °C → 1 °C ·
  Próg odcięcia: 23,89 °C → 20 °C", the band in °C, no longer K. Pass.
- Back in metric (with `update_units`), 10:34–10:36 UTC: the sensors in °C as before (15.0, 39.9),
  the texts as before, the defaults 20 with 1 stored, control off.

**By hand: the no-pump texts (O7).** The Pump running help, as the Boiler page's settings view
gets it (2, 10:29 UTC, at the advanced level): #541's text, in English and Polish. "Boiler now" on
3, the relay heating with no pump signal picked (10:10–10:11 UTC, the flame on; headless Chromium,
1280 px): the new note in Polish ("Brak sygnału pompy: woda płynie na rysunku, gdy palnik pali,
jeśli strona wie, co grzeje; …") and in English; the burner's side not known, no water drawn
moving — as the note now says. The note takes two lines at this width in both languages, whole.
Its last sentence sends the user to "Settings → Heating and circuits → Pump running (Advanced
settings)": 3's settings view offers no Pump running field, read at its stored level and at the
advanced one (O10).

## 5. The starts criterion

Not run: nothing in 634eb54a or bcea18fc changes when heating starts or stops below the cut-off's
threshold; the last 24-h run passed ([`0.2.3.md`](0.2.3.md), section 5).

## 6. Not run, and why

- L1, the starts, B, V, MV, T, Q, U and the other R, N, S and Z scenarios: the controller's change
  acts only while the cut-off holds, which never happens at the bench's 3 °C; each write path
  heated as before (C2 and E5 the gateway, R1 the relay, N1 the entity, S3 and Z5 the stand-alone).
- The cut-off on the entity path, and hot water or a circuit run by other automation heating
  through it: no scenario (L63).
- The weather deciding once the hour has run, and a frozen reading (6 h): covered by the tests, as
  `devenv/j4/cutoff.py` says.
- The MCP tools (#538 adds the cut-off to them): no scenario; the tests cover them.
- The minimum flow temperature for mild weather in °F (F40): it had no value on 2, so only the code
  shows it.
- The release flow (#534): W36-Q1 on 2026-12-17.
- 4, 5 and 6: nothing runs there; they keep 67dc3dee's plugin.
- Code ap: T1 (Home Assistant in °F, 43 min): it checks control in °F, not the plugin's sensors,
  the form's texts or the journal, which were read by hand (4.2). The minimum flow for mild weather
  had no value on 2 again: its unit seen in °F, its figure not. Every other scenario: none checks
  the changed behaviour — the °F texts and units, the journal's units, the runner's waits —, and in
  °C the changed code reads as before (the texts and the sensors on 2). 7 and 8 keep 634eb54a's plugin.

## 7. Findings and known limits

No finding in the cut-off. One in the plugin from before this code, F40, found with Home
Assistant in °F. Code ap: #541 fixes F40, L62, L64, O7, O8 and O9 (4.2); two new, O10 and L66.

| # | Item | Weight | Follow-up |
|---|---|---|---|
| F40 | Two of the plugin's temperature sensors are wrong in °F: "Building heating threshold" and "Minimum flow temperature for mild weather" (`sensor.py`, `BoilerSensor`, native unit °C). With Home Assistant in °F their native unit becomes °F (`native_unit_of_measurement` → `units.shown_unit`, °C → the system's unit) while the value stays in °C (`native_value` returns a °C value as it is, "a temperature Home Assistant converts itself"), so 15 °C is told as 15 °F: an installation set up in °F reads "15 °F". On 2, switched to °F at run time (as T1 does, its entities keeping °C), the threshold's state read −9.44 °C (Home Assistant's states, 2026-12-19 about 08:12 UTC) — 15 °F in °C —, and the Status tab's Building card "-9,4 °C" (08:10); on metric 1, 15,0 °C. The suggestion had no value there, so only the code shows it: its card reads the state through `entityCelsius` into the shown unit (`status-view.ts`), so a suggested 40 °C would read 40 °F. Both since I14.13 (ad11d349, 2026-11-30), not #538; control does not read them. No test covers these two in °F | medium, the plugin: a wrong figure shown and recorded in every °F installation, a suggested water temperature among them | fixed by #541 (bcea18fc): 59 °F in °F, 15.0 °C where Home Assistant has pinned °C (4.2) |
| L62 | #539's "J4 impact" says G2 shows the mode form a second time with the cut-off's fields, and X1 that the fields are shown and a save keeps them; neither scenario's code changed or reads them (`devenv/j4/run.py` G2, `device_files.py` X1). Both passed with the fields outside their checks | low, the runner | fixed by #541: G2 and X1 check the fields (4.2) |
| L63 | OC1 to OC5 run on the gateway only: the relay's on/off decision under the cut-off, a valve closing as at "Stopped" (drive B, a valve taking a position, which only the entity instance 7 has; 8's drive A keeps the curve's target), the entity path, and hot water or a circuit run by other automation heating through the cut-off have no scenario | low, the runner | the relay and the stand-alone's "no heat" shown by hand (4.1); the rest open |
| L64 | `cutoff.room_calls` takes VT's helper on as the living room's call. On 1 at 23:07:34 the helper came on from the bedroom's SmartPI pulse (`on_percent` 0.009) while the living room, at 100 %, waited for VT's next cycle (as L52: VT applies a new duty only then; its valve came on at 23:09:59); the helper went off 26 s later. On 8 the same (4.1): the helper on before OC1's step from the living room's earlier duty (`on_percent` 0.18), then off until VT's next cycle. An OC step's "VT calls at every read" then rests on VT's timing; OC1 to OC5 passed here, OC1's steps by hand on 8 failed three checks for it (Home Assistant's history of 1 and 8), and on 2 on 2026-12-19 two (the living room's earlier duty of 0.32 ending at 08:05:23); waiting for the living room's full call in a cycle of its own made the window pass | low, the runner | fixed by #541: `room_calls` waits for the living room's full duty and valve, 70 s in a row (4.2) |
| L65 | #529's "J4 impact" says the relay instance picks no pump signal, "so its drawing follows the new rule"; there the burner's side is not known (a combi with no hot-water signal), so `movesOn` never draws water moving: the bench shows #528's new branch nowhere (every instance but the relay picks a pump signal) | low, the runner | for the coding session: an instance, or a step, with no pump signal and a known side; the page's tests cover it |
| O7 | "Boiler now"'s note with no pump signal picked says the water is drawn moving "while the burner burns", and the pump signal's help in the settings says the same; with the burner's side not known it is not (3, 22:56 UTC) | low, the page's text | fixed by #541: the note and the help name the condition (4.2); see O10 |
| O8 | In °F the cut-off band's help in "Control mode" says "default 1.8 °F" (`config_flow.cutoff_placeholders`, the exact conversion) while the field shows 2 °F on its 1 °F step (`units.shown_value`). Its range error has "0.9 °F to 5.4 °F" too, but cannot show from the form: the field's own bounds, 1–5 °F, refuse first, and 1–5 °F is inside 0.5–3 K. The threshold's texts (68, 50, 86 °F) match its field | low, the form's text | fixed by #541 (4.2) |
| O9 | In °F the journal's settings entries keep the stored units: "Próg odcięcia: 20 °C → 23,89 °C · Pasmo odcięcia: 1 K → 1,67 K" (2, 08:10 UTC), every other entry on the page in °F. `journal.ts` `changeValue` prints each change with the unit the plugin stores (I22.19), for every temperature setting, not only the cut-off's | low, the page's text, from before this code | fixed by #541: the cut-off's entries seen (4.2), the rest by its tests |
| O10 | The no-pump note under "Boiler now" ends "Pick one in Settings → Heating and circuits → Pump running (Advanced settings)", and it shows on the relay instance, which picks no pump signal. A relay that reads the boiler through nothing else is not offered that field: `config_flow.signal_shown` hides every signal beyond the relay's own until "Do you also read the boiler through another integration?" is answered yes. 3's settings view had no Pump running field at its stored level or the advanced one (2026-12-19, 10:05 and 10:10 UTC), so the note sends that user to a field they cannot find | low, the page's text | for the coding session |
| L66 | No J4 step reads the plugin's temperature sensors in °F, where F40 was: T1 switches to °F and checks control. Home Assistant shows them in °F after a switch, and keeps °C once the plugin's entry is reloaded in °F (any save of its options) unless the switch carried `update_units` — both seen on 2 (4.2) —, so a step must read them before any reload, or after a switch with `update_units`. #541's tests cover the native unit | low, the runner | for the coding session: a T1 step that reads the plugin's temperature sensors in °F |
