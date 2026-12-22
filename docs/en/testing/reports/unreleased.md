# Test report — unreleased (after 0.2.7)

Status: current.

The runs since the release 0.2.7. Its report, with the runs between 0.2.6 and
it, is [`0.2.7.md`](0.2.7.md); 0.2.6's is [`0.2.6.md`](0.2.6.md); 0.2.5's, with the runs between
0.2.4 and it, is [`0.2.5.md`](0.2.5.md); 0.2.4 holds 0.2.3's code, whose report, with every run
before it — J4 on the test Home Assistant from 2026-10-08 to the codes aj, ak and al of
2026-12-13, the automated tests and the findings —, is [`0.2.3.md`](0.2.3.md), and 0.2.4's own is
[`0.2.4.md`](0.2.4.md). The plain-language report of all the runs below
is [`2026-12-22-test-report.md`](2026-12-22-test-report.md).

## 1. Version and code

| Code | Commit | What it is | Tested |
|---|---|---|---|
| as | `qas` 4d5c1657 | 0.2.7's code (848eb58a) + the merges up to #584 (2026-12-22 08:44:56 UTC): #564 the deploy from GitHub and the runner's check of it (W39), #579 an outdoor sensor left out (W40), #580 and #583 the mixing valve's cap and its hand-back's notice (W41, W42), #581 "Boiler now" once the rooms stop calling (W45), #582 comments and the Polish label of the use comparison (W43, W44), #584 a short bar near a lane's end; the rest documents, tests and CI | 2026-12-22, 09:04–10:42 UTC |
| at | `qas` efc68e8c | 4d5c1657 (code as) + #585 (code as's report, documents only) and #586, merged 2026-12-22 13:02:55 UTC: the reason `vt_off_held` while VT's "off" is held (W46, O11), the scenario V11 and the reason read by V8 and V9 (L68) | 2026-12-22, 13:08–13:49 UTC |
| au | `qas` 08f3334a | efc68e8c (code at) + #587 (the README's badge), #588 the tests on VT 13.0.0 and the VTherm Dashboard 0.5.2, VT's power threshold read with its fraction on VT 13, #589 V6 and R19 await VT's fresh delays (W47, L69), #590 the burner's modulation under the dashboard's last 24 h (W38), #591 the tests on SmartPI 1.2.0, merged 2026-12-22 20:33:49 UTC | 2026-12-22, 20:37–23:25 UTC |

## 2. Environment

The table is codes as and at; code au's versions are at the end of this section.

| Part | Version |
|---|---|
| Home Assistant | 2026.12.1 (the plugin's oldest supported: 2026.11.0) |
| Versatile Thermostat | 12.1.1, the newest release that day (`deployed.txt`) |
| SmartPI | 1.1.3, the newest release that day (`deployed.txt`) |
| VTherm Dashboard | 0.4.0 |
| `vtherm_api` | 0.14.1 |
| Python | 3.14.10 (Home Assistant's image) |

The first deploy by W39's script (W39.9), on the owner's word, on four instances updated in place,
09:02–09:10 UTC, their storage and recorder copied before (`config/.pre-4d5c165-2026-12-22`):
1 (gateway), 2 (gateway), 7 (entity) and 8 (stand-alone). Each `deployed.txt` says `SOURCE=github`,
`COMMIT=4d5c1657d188dd50104e80d7ce2e2a55188c56ce`, `VT=12.1.1`, `SMARTPI=1.1.3`, both the newest.
The script mounts each integration apart and sends no dashboard, so the VTherm Dashboard was copied
into each instance's own `config/custom_components` before the deploy. 3, 4, 5 and 6 were
updated the same way after the runs, 11:28–11:35 UTC, on the owner's word; no scenario ran there.

After all the runs (10:45 UTC) control is off on all four and the plugin's log is clean on 2, 7
and 8; on 1 it holds C6's own two warnings that no outdoor reading is there.

Code at, the same stack: efc68e8c deployed by the same script on all eight instances, updated in
place, 13:04–13:19 UTC, their storage and recorder copied before
(`config/.pre-efc68e8-2026-12-22`). 1 and 3 came first; the other six were deployed on the same
host while V11, V8 and R1 ran. Every `deployed.txt` names
efc68e8c1fcea23132c985ed786d5ef2ff1fe364, VT 12.1.1 and SmartPI 1.1.3, both the newest. After the
runs (13:50 UTC) the plugin's log is clean on all eight; control is on on 4 and 6, as before the
update, and off on the others.

Code au moves the stack, on the owner's word: Versatile Thermostat 13.0.0, SmartPI 1.2.0 (both the
newest releases and the tests' pins that day) and the VTherm Dashboard 0.5.2, its release archive
checked against the SHA-256 in `scripts/bootstrap_dashboard.sh`; Home Assistant 2026.12.1 as
before. 08f3334a was deployed by the same script on all eight instances, updated in place,
20:35–20:50 UTC, their storage, recorder and dashboard 0.4.0 copied before
(`config/.pre-08f3334-2026-12-22`). 1 came first; the others were updated while V6, V3 and the start of C6 ran on it.
Every `deployed.txt` names 08f3334ab7eac86d77f34a09bd949b5d7000c13c, and the four integrations'
files are the same on all eight. VT moved its four entries to configuration 2.6 on every instance
with no error. After the runs (23:25 UTC) no log holds an error; the plugin's own warnings are C6's
two on 1. VT's warning that power management is not fully configured is on every instance; on 2 it
was there with VT 12.1.1 too. Control is on on 4 and 6, as before, and off on the others.

## 3. Automated tests

Code as:

The full set passed on #584's pull request, whose tree is 4d5c1657's (workflow run 51011840537).
On the supported and on the oldest supported Home Assistant alike: the core tests 4457 passed; the
others, in four parts, 13384 passed and 2 skipped. The page's unit tests: 1860 passed; its browser
tests passed. The early warnings on newer releases were skipped. Lint, types and the expected
failures were not collected here.

Code at: the full set passed on #586's pull request, whose tree is efc68e8c's (workflow run
51061827009). On both versions of Home Assistant alike: the core tests 4556 passed; the others, in
four parts, 13622 passed and 2 skipped. The page's unit tests: 1889 passed; its browser tests
passed. The early warnings were skipped.

Code au: the full set passed on #591's pull request, whose tree is 08f3334a's (workflow run
51160418904). On both versions of Home Assistant alike: the core tests 4556 passed; the others, in
four parts, 13898 passed and 2 skipped. The page's unit tests: 2007 passed; its browser tests found
no problem. The early warnings were skipped.

## 4. J4 in the test Home Assistant

### 4.1 `qas` 4d5c1657: the outdoor sensor left out, the mixing valve, "Boiler now" (code as, 2026-12-22)

Narrowed to the scenarios the pull requests' "J4 impact" sections name, but #582's E5 and E6, where
only the runner's comments changed. 14 runs, all passed; every result names 4d5c1657, read from the
instance's record. OC4 and OC6 restart the plugin on a prepared store, not Home Assistant.

| ID | Instance | UTC | Result | Evidence |
|---|---|---|---|---|
| C6 | 1 | 09:09–10:23 | pass | both outdoor readings lost: `outdoor_held`, the repair issue `outdoor_lost`, then `average_24h` with 39.9 °C and CH on written; a reading back: the issue gone, the source `sensor`. The fall from a cold day's water was not seen: the day's mean stood in |
| OC4 | 2 | 09:04–09:12 | pass | the stored reading past the hour: heat, `no_live_reading` on `average_24h`; the signals back at 25 °C: held off after 10 s, no heat at 13 of 13 reads |
| OC5 | 2 | 09:12–09:16 | pass | the weather entity at 17.5 °C standing in: still held, `weather` shown; the sensor back at 17 °C: heat after 10 s |
| OC6 (new) | 2 | 09:16–09:20 | pass | the plugin restarted with the sensor stored as stuck at 25 °C and the weather lost: heat, the curve only on `average_24h`, the cut-off `no_live_reading`, the alarm "outdoor sensor left out" on; the weather back at 25.5 °C: the curve on `weather`; the sensor moved to 3 °C: the curve on `sensor`, the alarm off |
| T1 | 2 | 09:20–10:03 | pass | in °F: the heating threshold 59.0 °F and the curve's water 103.82 °F, the other three sensors `unknown` and judged by their unit only; none pinned; 70 and 68 °F saved and journaled as 21.11 and 20 °C, 39.9 °C at the boiler; back in °C, no outdoor suspicion, the curve on the sensor |
| DB1 | 2 | 10:04–10:05 | pass | every part mounted at 1280 and 390 px with no error; after a reload the Overview and one room's widget at 1280 px |
| MV1 | 7 (drive B, a position) | 09:09–09:36 | pass | the boiler's water at the curve's 39.9 °C; the floor within 2 K of 29.6 °C for 300 s (28.1–28.8), the valve at 34.7 %. It took 1051 s to come within 1.5 K of it, as in earlier runs on this drive |
| MV4 | 7 | 09:36–09:53 | pass | the valve stuck at 100 %: the alarm after 60 s, 0 % written; still hot 180 s later: the boiler's water capped at 45.0 °C; the fault ended, both alarms off |
| MV5 | 7 | 09:53–09:55 | pass | the mixed water's sensor lost: the alarm after 10 s, the valve at 0 %, the radiators still heated; the sensor back: regulating |
| MV6 | 7 | 09:55–09:58 | pass | the hand-back wrote 0 %, the valve shut |
| MV1 | 8 (drive A, a target) | 09:09–09:22 | pass | as on 7; the floor at 28.4–29.3 °C, the controller's target 29.5 °C |
| MV4 | 8 | 09:22–09:45 | pass | the target ignored at 55 °C: the alarm after 65 s, 20.0 °C written; the boiler's water capped at 45.0 °C; the fault ended, both alarms off after 315 s |
| MV5 | 8 | 09:45–09:47 | pass | as on 7, 20.0 °C written |
| MV6 | 8 | 09:47–09:51 | pass | found at 50 °C: 45.0 °C back; found at 30 °C: 30.0 °C back |

By hand, W45 on 2, the Boiler page at 1280 px (10:24–10:41 UTC; the states read just before
each look):

| State | Read | The page |
|---|---|---|
| a room calls | flame on, the helper on, count 1, the pump on | "pali · ogrzewanie"; dashes through the headers and the circuit |
| no room calls, the burn goes on | flame on, the helper off, count 0, the pump on | "pali · żaden pokój nie woła", "burning · no room calls"; the headers coloured, no dashes, the circuit grey, the pump green; see O11 |
| the flame out | flame off, the helper off, count 0, the pump on | "stoi · pompa pracuje" |

A first try of this look waited on the wrong entity (the test's own script) and was stopped and
repeated.

### 4.2 `qas` efc68e8c: the reason while VT's "off" is held (code at, 2026-12-22)

Narrowed to #586's "J4 impact". Six scenarios, seven runs: five passed the first time, V6 failed
once and passed when repeated. No fault seen in the plugin.

| ID | Instance | UTC | Result | Evidence |
|---|---|---|---|---|
| V11 (new) | 1 (gateway) | 13:08–13:12 | pass | the hold in force 130 s (`learned`); the three states of "Boiler now" as they must be, 23 looks of the hold judged |
| V8 | 1 | 13:12–13:19 | pass | 10 s into the hold the reasons `outdoor_sensor`, `vt_off_held`, no `demand`; hot water ends the hold: heating off, 18 s after VT's "off" |
| V9 | 1 | 13:19–13:22 | pass | the same reasons; the burner out by itself ends the hold: heating off, 20 s after VT's "off" |
| V6 | 1 | 13:22–13:31 | **fail** | VT's "on" not seen within the 240 s the scenario waits; its other checks passed: heating at 53 of 53 looks, the reason `activation_delay_held`, no "off" to the boiler while the scenario watched. VT's timing in the scenario, not the plugin: L69 |
| V6, repeated | 1 | 13:38–13:49 | pass | VT's "on" after 120 s; heating at 30 of 30 looks, `activation_delay_held` at 24, no "off" |
| R1 | 3 (relay) | 13:08–13:15 | pass | the relay off 130 s after the valves closed (the hold 120 s, `default`), on again with a valve open |
| R19 | 3 | 13:15–13:26 | pass | VT's "on" after 120 s; heating at 30 of 30 looks, the relay never off between |

By hand on 1, the Boiler page at 1280 px (13:32–13:37 UTC). With rooms calling the header says
"Kocioł centralny VT prosi o ciepło". In the hold (VT's helper off, count 0, the flame on, the
reason `vt_off_held` before and after the looks) it says "Kocioł centralny VT przestał prosić o
ciepło: grzanie trwa jeszcze przez przytrzymanie „wyłącz” z VT", in English "VT's central boiler
stopped asking for heat: heating goes on for the hold of its "off"". The drawing beside it says
"pali · żaden pokój nie woła", "burning · no room calls". O11 is fixed.

### 4.3 `qas` 08f3334a: VT 13.0.0, SmartPI 1.2.0, the VTherm Dashboard 0.5.2 (code au, 2026-12-22)

A sample, on the owner's go, not the whole pack #588 asks for: what #589 to #591 name, with R1, C6
and MV1 for VT 13. 10 runs, all passed. D8, named by #591, was left out on the owner's word, the
plugin's hot-water code being unchanged: it was stopped twice, once by the bench's own time limit,
and has no result.

| ID | Instance | UTC | Result | Evidence |
|---|---|---|---|---|
| V6 | 1 (gateway) | 20:37–20:43 | pass | VT's "on" after 120 s, at the end first announced; heating at 30 of 30 looks, `activation_delay_held` at 24, no "off" to the boiler |
| V3 | 1 | 20:43–20:48 | pass | the plugin idle: `activation_delay` shown, no "gives no heat", heat 120 s after |
| C6 | 1 | 20:48–22:02 | pass | both outdoor readings lost: `outdoor_held`, the repair issue, then `average_24h` with 39.9 °C and CH on written; a reading back: the issue gone, the source `sensor`. The fall from a cold day's water was not seen, as with code as |
| DB1 | 1 | 23:23–23:25 | pass | every part mounted in the dashboard 0.5.2 at 1280 and 390 px with no error; after a reload the Overview and one room's widget at 1280 px; with a modulation signal |
| R19 | 3 (relay) | 20:50–21:01 | pass | as V6; the relay never off between |
| R18 | 3 | 21:01–21:06 | pass | no "on" to the relay while VT waits, "on" at 120 s |
| R1 | 3 | 21:06–21:07 | pass | the relay on with a valve open, off 13 s after the valves closed, on again. The hold in force was 120 s; by the recorder the flame was off throughout, and a burner that is out ends the hold (I26.1) |
| DB1 | 3 | 21:08–21:09 | pass | as on 1, without a modulation signal |
| MV1 | 7 (drive B, a position) | 20:50–21:19 | pass | the boiler's water at the curve's 39.9 °C; the floor at 28.3–28.7 °C for 300 s, its target 29.6 °C, the valve at 34.3 %; 1081 s to come within 1.5 K |
| MV1 | 8 (drive A, a target) | 20:50–21:06 | pass | as on 7; the floor at 30.0–30.8 °C, the controller's target 29.5 °C, 450 s |

By hand, W38 on the dashboard's Overview at 1280 px, in Polish (21:20 UTC). On 1 the burner's
modulation stands at the bottom of "Ostatnie 24 h": "Palnik nie pali", the highest 100 %, the mean
while burning 5 %, the day on a 0–100 % scale. On 3, with no modulation signal, the widget ends with
the day's charts. No error in the browser's console on either.

## 5. Not covered here

Code au:

- The rest of the pack on VT 13, and any scenario on 2, 4, 5 and 6: they were started and their
  logs read. MV4 to MV6, OC4 to OC6, T1, V8, V9 and V11 passed the same day, on VT 12.1.1.
- D8: that nothing of SmartPI 1.2.0 is called and that "gives no heat" comes on for hot water.
- The hold of VT's "off" running to its own end on VT 13. V6 and R19 show the hold itself there, on
  the gateway and on the relay: VT's "off" with the burner burning, and heating held for the 20 s
  until VT's threshold was put back, then through VT's delay. R1's burner was out, and V8, V9 and
  V11 were not run: #587 to #591 do not change how the plugin holds.
- VT's power threshold with a fraction: no scenario sets one (L70).
- What #589 changes in V6 and R19: VT did not start its delay again in either run, so the wait
  through a fresh delay was not brought about.
- The modulation chart following a moment picked or played, and on a narrow screen: not looked at.
  DB1 only mounts it there.
- SmartPI 1.2.0's own changes, its calibration among them.

Code at: the reason `vt_off_held` was read on the gateway only; on the relay R1 brings the hold
about and judges the relay alone. "Boiler now" in the VTherm Dashboard was not looked at with this
code.

Code as, and still so with code at but for the relay path (R1 and R19, 4.2):

- W41's wrong range (a controller's lowest value above the circuit's maximum) and W42's failed
  hand-back with its notice: no scenario can bring them about; the in-process tests cover them.
- #580's hold that goes on when the mixed water's sensor is lost after too hot water, and a position
  valve whose close is not sent for 3 minutes with the sensor lost: MV4 and MV5 bring the two faults
  about apart. The MV runs show that what worked before still works.
- The check itself finding a sensor stuck or too warm (it takes hours): OC6 starts from a stored
  verdict of "stuck". The verdict "too warm" was not seen.
- W45's reasons for a boiler that stands while rooms call, and an installation of several circuits:
  not looked at. #584's bar on a narrow screen and W44's Polish label: DB1 draws the page, it does
  not judge them.
- The relay path: 3 got this code only after the runs. The starts criterion was not run.

## 6. Findings

Code as: no fault seen in what the runs reach; section 5 names the new parts they do not. Code at: #586's fixes of O11 and L68 hold; one new, L69, in
the runner. Code au: no fault seen; one gap in the pack, L70.

| # | Item | Weight | Follow-up |
|---|---|---|---|
| O11 | After the last room stops calling, the page's header still says "Kocioł centralny VT prosi o ciepło" ("VT's central boiler asks for heat"), above a drawing that says "żaden pokój nie woła". 2, 10:25 UTC: VT's helper off, count 0, **Control state** `heating` with the reasons `outdoor_sensor`, `demand`. The heating itself is by design: the hold of VT's "off", 3 min at most. Only the hold has no reason of its own and shows `demand`; the hold through VT's activation delay has one (`activation_delay_held`). By the recorder it lasted 85 to 148 s each of the four times VT stopped calling between 10:25 and 10:41. #579 to #584 do not change it; W45's new words make it visible | low, the page's text | fixed by #586 (4.2) |
| L68 | No scenario reads W45's words or its drawing; DB1 checks only that it mounts | low, the runner | partly closed by #586: V11 checks the readings; the words and the drawing are checked by the browser tests on GitHub, and were looked at by hand (4.2) |
| L69 | `delay_hold` (V6, R19) starts VT's delay while a room may still close its valve. On 1 the living room's and the bath's valves closed at 13:23:54 and 13:23:57, VT's 120 s began at 13:25:40 with the bedroom's valve alone open, and that one closed at 13:27:31, about 9 s before the end. No room called until 13:28:00, so VT began a new wait (by its code: a delay is cancelled when the demand ends) and came on at 13:30:00; the scenario had stopped waiting at about 13:29:40. The plugin heated on meanwhile, about 4.5 min with VT's helper off, by design: each wait of VT's has its own limit, the delay and 30 s (`follow_vt`). It went idle at 13:29:48, once the scenario's clean-up had set VT's delay to 0. In the passing repeat all three valves were open. It is VT's cycle timing again, as in L52 and L64 | low, the runner | changed by #589: both scenarios await VT's fresh delays. V6 and R19 passed with it (4.3), but VT began none, so the fix itself was not brought about |
| L70 | No scenario sets VT's power threshold with a fraction (1.5 kW), so none checks that the advice reads it as VT 13 does (#588 says so too) | low, the pack | for the coding session |
