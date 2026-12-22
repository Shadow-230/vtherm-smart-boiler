# Test report — unreleased (after 0.2.7)

Status: current.

The runs since the release 0.2.7. Its report, with the runs between 0.2.6 and
it, is [`0.2.7.md`](0.2.7.md); 0.2.6's is [`0.2.6.md`](0.2.6.md); 0.2.5's, with the runs between
0.2.4 and it, is [`0.2.5.md`](0.2.5.md); 0.2.4 holds 0.2.3's code, whose report, with every run
before it — J4 on the test Home Assistant from 2026-10-08 to the codes aj, ak and al of
2026-12-13, the automated tests and the findings —, is [`0.2.3.md`](0.2.3.md), and 0.2.4's own is
[`0.2.4.md`](0.2.4.md). The plain-language report of the run below is
[`2026-12-22-as-test-report.md`](2026-12-22-as-test-report.md) (code as, 22 December).

## 1. Version and code

| Code | Commit | What it is | Tested |
|---|---|---|---|
| as | `qas` 4d5c1657 | 0.2.7's code (848eb58a) + the merges up to #584 (2026-12-22 08:44:56 UTC): #564 the deploy from GitHub and the runner's check of it (W39), #579 an outdoor sensor left out (W40), #580 and #583 the mixing valve's cap and its hand-back's notice (W41, W42), #581 "Boiler now" once the rooms stop calling (W45), #582 comments and the Polish label of the use comparison (W43, W44), #584 a short bar near a lane's end; the rest documents, tests and CI | 2026-12-22, 09:04–10:42 UTC |

## 2. Environment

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

## 3. Automated tests

The full set passed on #584's pull request, whose tree is 4d5c1657's (workflow run 51011840537).
On the supported and on the oldest supported Home Assistant alike: the core tests 4457 passed; the
others, in four parts, 13384 passed and 2 skipped. The page's unit tests: 1860 passed; its browser
tests passed. The early warnings on newer releases were skipped. Lint, types and the expected
failures were not collected here.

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

## 5. Not covered here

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

No fault seen in what the runs reach; section 5 names the new parts they do not.

| # | Item | Weight | Follow-up |
|---|---|---|---|
| O11 | After the last room stops calling, the page's header still says "Kocioł centralny VT prosi o ciepło" ("VT's central boiler asks for heat"), above a drawing that says "żaden pokój nie woła". 2, 10:25 UTC: VT's helper off, count 0, **Control state** `heating` with the reasons `outdoor_sensor`, `demand`. The heating itself is by design: the hold of VT's "off", 3 min at most. Only the hold has no reason of its own and shows `demand`; the hold through VT's activation delay has one (`activation_delay_held`). By the recorder it lasted 85 to 148 s each of the four times VT stopped calling between 10:25 and 10:41. #579 to #584 do not change it; W45's new words make it visible | low, the page's text | for the coding session |
| L68 | No scenario reads W45's words or its drawing; DB1 checks only that it mounts | low, the runner | for the coding session |
