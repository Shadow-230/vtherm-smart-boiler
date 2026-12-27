# Test report — unreleased (after 0.2.8)

Status: current.

The runs since the release 0.2.8. Its report, with the runs between 0.2.7 and it, is
[`0.2.8.md`](0.2.8.md); 0.2.7's is [`0.2.7.md`](0.2.7.md); 0.2.6's is [`0.2.6.md`](0.2.6.md);
0.2.5's, with the runs between 0.2.4 and it, is [`0.2.5.md`](0.2.5.md); 0.2.4 holds 0.2.3's code,
whose report, with every run before it, is [`0.2.3.md`](0.2.3.md), and 0.2.4's own is
[`0.2.4.md`](0.2.4.md). The plain-language report of the runs below is
[`2026-12-24-test-report.md`](2026-12-24-test-report.md). The next J4 code is `bg`; findings go on
from O18 and L79.

| | |
|---|---|
| Version | not named yet. W32 (the water follows the rooms that call) on its own branch `claude/project-thread-97yo7l`, before it was merged into `qas`: commits 8fc8b3ee (code av), 33c0bf1a (aw), 31e4058c (ax), b245b78f (ay), 77b993d1 (az), 5f5e1cc2 (ba) and cf9de06c (bb); and 877895b9 (bc) on the branch `claude/project-thread-uxprmu`, which holds code bb and the measured building values (W34). Since then all is in `qas`: e756b8fa (bd), d4c4c246 (be) and 7052bb67 (bf) |
| Automated tests | the full set passed on all eleven commits (section 3) |
| J4 | the whole pack but 7 scenarios for parts the plugin no longer has or does not offer, and W32's own parts by hand (section 4). 145 of 145 scenarios started have passed, 216 of 221 runs; the five runs that failed were explained: all five scenarios passed when repeated. Three faults of the plugin found by hand: O12 and O13, fixed in code aw, and O17, fixed in code ay, all seen fixed; O14, found by B1, fixed in code bb and seen fixed. On codes bb and bc only what changed and all fifteen new scenarios for W32 were run, on the owner's word; on codes bd, be and bf only what changed, 35 runs, all passed. One more fault, O18, was found while reading MV4's passed run on code be; fixed in code bf, seen fixed |

## 1. Version and code

| Code | Commit | What it is | Tested |
|---|---|---|---|
| av | 8fc8b3ee | 0.2.8's code + W32 (`plan-w32-water-by-callers.md`), 235 commits ahead of `qas` and none behind: the water by the circuits that call, several circuits fed straight, a circuit's own water, the lowest limit, a circuit the boiler mixes (ESPHome, EMS-ESP's module), the excess of a thermostatic valve, the probe 2 °C warmer, short zeros, the page and the dashboard | 2026-12-24 17:36 – 2026-12-25 01:22 UTC |
| aw | 33c0bf1a | code av + the fixes of O12 (the page, the dashboard, the assistant's text) and O13 (`core/alarms.py`), Z7 and B7 of the pack (L71, L72). No file that decides what is written to the boiler changed | 2026-12-24 22:03 – 2026-12-25 06:00 UTC |
| ax | 31e4058c | code aw + the return by itself after a step aside removed; the repair issue of every latched control has the button "Restore control"; settings version 36; D4 rewritten; no question about alarm reactions in the set-up of a gateway without a thermostat | 2026-12-25 10:02 – 12:12 UTC |
| ay | b245b78f | code ax + the fix of O17: control restored while the other controller still holds its value steps aside again (`control.py`, `core/guards.py`, `core/loop.py`). The pack is code ax's | 2026-12-25 12:10 – 14:29 UTC; Z8 at 18:50 |
| az | 77b993d1 | the plugin of code ay, unchanged; four new scenarios, D9, D10, R20 and V12, and R4 from a fresh control memory (L76, L77) | 2026-12-25 14:51 – 16:03 UTC; Z7 at 18:58 |
| ba | 5f5e1cc2 | the plugin of code az with VT 13.0.2 as the tests' release: only the version it names changed (`vtherm_link.py`, translations) | 2026-12-25 19:33 – 19:53 UTC |
| bb | cf9de06c | code ba + the history copy keeps parts of a second (O14); a room whose valve VT regulates counts as calling while the valve is open (VT's issue 2322); the simulator's circuits and the scenarios WC1 to WC6, WD1 to WD6 and WE1 to WE3 (L74); `scripts/deploy_test.sh` takes a branch and a commit (L75) | 2026-12-25 21:28 – 21:59 and 22:21 – 2026-12-26 00:30 UTC |
| bc | 877895b9 | code bb + W34 and W53: the early value of the heat loss and of the heating threshold, the undo of their reset, the journal's entries for both, the lowest water by weather. `control.py`, `core/loop.py`, `core/guards.py`, `core/demand.py` and `core/water.py` are code bb's | 2026-12-25 21:43 – 21:46 and 22:21 – 2026-12-26 00:22 UTC |
| bd | e756b8fa | `qas`, with W32, W34 and W53 merged, and: the burns VT ends early in the lowest water's verdict (W54), the setpoint sent beside the curve's water, the heating curve in the VTherm Dashboard (W57), every page setting saved, the water at once to 2 K below a warmer circuit's when it joins and "Floor curve ramp" (W55) | 2026-12-26 11:06 – 12:33 UTC |
| be | d4c4c246 | code bd + the same rise at once beside a mixing valve that takes a position, the valve closed to match in the same step (W58); MV3 rewritten for it, WC7 new | 2026-12-26 18:46 – 20:19 UTC |
| bf | 7052bb67 | code be + the fix of O18 (W60): a position valve's safety close always sent and repeated every minute, the boiler's water held where the valve still reports open with its sensor lost; MV4 and MV5 check it (L78) | 2026-12-26 21:04 – 2026-12-27 00:05 UTC |

dd7acad0, one commit after code aw, changes D4 and its test only (L73). It was not deployed.

## 2. Environment

| Part | Version |
|---|---|
| Home Assistant | 2026.12.1 |
| Versatile Thermostat | 13.0.1 on codes av to az, the newest release and the tests' pin then; 13.0.2, released on 2026-12-25 at 18:00 UTC, on codes ba to bf (`deployed.txt`) |
| SmartPI | 1.2.0, the newest release and the tests' pin that day (`deployed.txt`) |
| VTherm Dashboard | 0.5.2 |
| `vtherm_api` | 0.15.0 |
| Python | 3.14.10 (Home Assistant's image) |

**The deploy.** `scripts/deploy_test.sh` sends `qas` only. On the owner's word a copy of it was
used, kept on the bench, with two changes: the branch's name, and the comparison of the script with
GitHub made for the original beside it. Everything else, the check of VT and SmartPI among them, is
the project's. From 23:56 UTC, once the branch had moved on, the copy also fetched 33c0bf1a by its
hash.

**Code av** was put on all eight instances in place over 08f3334a, whose plugin files are 0.2.8's:
a real update from 0.2.8, with the stored settings of a running installation. Storage and recorder
were copied before (`config/.pre-8fc8b3e-2026-12-24`). 6 was only updated: it holds the README's
pictures.

**Code ax** went onto 1, 2, 3 and 4 in place and onto 5 set up afresh as a gateway without a
thermostat. **Code ay** went onto 1, 2, 4, 7 and 8 in place and onto 5 set up afresh the same way.
The ignition counts of 7 and 8 showed no new rise after it. **Code az** went onto 1 to 4 in
place and onto 5 set up afresh once more. 6 stays on code av.
**Code ba** went onto 4 and 7 in place, for V2, V4, V5, S1 and S2 on VT 13.0.2, whose changes are
in power shedding with thermostats over a climate entity. Then 7 took its entity role back.
**Code bb** went onto 1, 2, 4, 5 and 7 in place with the project's own `scripts/deploy_test.sh`,
unchanged, told the branch and the commit. **Code bc** went onto 1 and 7 the same way. 8 went from code ay to code bb before WE3; 3 stays on
code az.

**Codes bd, be and bf** went on in place with `scripts/deploy_test.sh`, from `qas`: bd onto 1, 2, 4
and 7, be onto 1, 5 and 7, bf onto 2, 4, 5, 7 and 8. The deploy's record named the commit each time,
and storage and recorder were copied before. Smart Boiler wrote no warning or error to Home
Assistant's log in these runs, but C6's two about the outdoor temperature it takes away.

**Code aw** went onto 2, 4, 5, 8, 1 and 3 in place, each once its scenarios of code av were over,
and onto 7 set up afresh as the stand-alone role. 5 was the gateway role for Q2 and is the entity
role again. R2 to R19, U1, U2, N1 to N10, N12, K, G, H, L1, most of C and D, E1, E2, E7, F, MV1 to
MV3 and MV8 ran on code av only.

## 3. Automated tests

Code av: the full set passed (workflow run 51628332097). On the supported and on the oldest
supported Home Assistant alike: the core tests 6533 passed; the others, in six parts, 17685 passed
and 2 skipped. The page's unit tests: 2298 passed; its browser tests passed.

Code aw: the full set passed (workflow run 51662835481): the core tests 6553; the others 17709
passed and 2 skipped, on both versions alike; the page's unit tests 2324; its browser tests passed.
The early warnings on newer releases were skipped in both.

Codes ax, ay, az, ba, bb and bc: the full set passed (workflow runs 51765468300, 51781352688,
51800966474, 51835674933, 51844432498 and 51850522093).

Codes bd, be and bf: the workflow Tests passed on each commit in `qas` (runs 51937703708,
51990738472 and 52007297795).

## 4. J4 in the test Home Assistant

### 4.1 W32's own parts, by hand

The pack had no scenario for them then (L74). They ran with scripts on the runner's own functions, each
reading **Control state**, every write to the boiler and the simulator's real water and rooms. For
the circuit the boiler mixes, the simulator's valve with its own controller played circuit 2: the
plugin wrote its water, an automation answered for the boiler and the module.

| Part | Instance, code, UTC | Result | Evidence |
|---|---|---|---|
| The update from 0.2.8, one circuit | 1 and 4, av | pass | control on before the update runs after it, no new repair about the circuits' water |
| The update from 0.2.8, two circuits fed straight | 2, av, 17:38–17:42 | pass | control stands (`not_allowed`, `circuits_water_not_answered`), the repair is there, nothing written in 2 min with rooms calling; 500 °C refused; one circuit answered: still blocked; both answered: control runs by itself and the repair goes |
| Two circuits fed straight: the warmest need | 2, av, 18:06–18:18 | pass | only Upstairs calls: its fixed 30 °C; both: the main curve's 39.9 °C, reached after 530 s |
| The hold of 15 minutes | 2, av, 18:18–18:43 | pass | the curve held, then a fall 891 s after the last call as read every 10 s; Upstairs' 30 °C again |
| Nobody calls | 2, av, 18:43–19:00 | pass | idle, `water_basis` `nobody`, the target at the curve |
| The lowest limit of the circuits | 2, av, 19:00–19:21 | pass | limits 60 and 45 °C: the water at 45.0 °C with `limit_circuit_max`, never above, though only the circuit of 60 °C calls. The script said "fail" for reading an already capped value as the curve's |
| A VT cycle of 25 minutes | 2, av, 19:21–19:59 | pass | the hold as long as the cycle: a fall 1491 s after the last call |
| Floor rooms on the radiators' circuit, water of their own | 2, av, 21:05–21:20 | pass | warned once, then saved; only the floor calls: its 30 °C; a radiator room too: the curve's 43.2 °C. Two tries before it stopped in the script |
| ESPHome: both circuits call | 8, av, 18:38–19:14 | pass | circuit 2's 32 °C written before its switch; the floor's water within 1.4 K of it; its room warms; circuit 1 at the curve's 39.9 °C |
| ESPHome: only the floor calls | 8, av, 19:15–19:35 | pass | circuit 1 off 891 s after its last call, circuit 2 goes on |
| ESPHome: only the radiators call | 8, av, 19:35–19:51 | pass | circuit 2 off after 901 s, circuit 1 at its curve |
| ESPHome: circuit 2 keeps an old value | 8, av, 19:51–20:19 | pass | it alone given back, with the repair `second_circuit_lost`; circuit 1 heats on; taken again once control is switched off and on |
| ESPHome: the boiler has no second circuit; has it and does not run it | 8, av, 20:23–20:38 | pass | nothing written to it, told; taken by itself once the boiler says "yes"; not run: this circuit alone given back |
| ESPHome: control switched off | 8, av, 20:38–20:40 | pass | both circuits handed back |
| ESPHome: only the floor calls from the start, the page and the dashboard | 8, av, 20:19–20:23 | control pass, **the words wrong** | circuit 1 off, circuit 2 on and heating; "no call sets the boiler's water", the tile 40.0 °C: O12 |
| The same | 7, aw, 22:36–22:40 | pass | in Polish and English, on the page and in the dashboard: the boiler heats only the circuit it mixes, setpoint 32.0 °C; the tile 32.0 °C |
| EMS-ESP's module: both call; only the floor; only the radiators | 8, av, 20:40–21:55 | pass | the setpoint before the pump; the floor's water within 1.5 K of 32 °C; only the floor: the boiler at 32 + 5 °C; only the radiators: the pump off after 896 s |
| EMS-ESP's module keeps an old value | 8, av, 21:55–22:43 | pass | circuit 2 alone given back after about 260 s; from then every write to circuit 1 is at most the floor's 45 °C, as documented. The script said "fail" for the 51 °C written before it, while the module's value was still being judged |
| A thermostatic valve at 35 °C, the floor's own curve + 10 K | 8, av, 22:44–23:14 | pass | only the floor calls: 39.6 °C from the boiler, 35.2 °C to the floor; radiators too: the warmer, 39.9 °C |
| The probe: a boiler with its own lowest water, 45 °C | 5, av, 17:40–18:06 | pass | one test at 47 °C, then the plugin's own value again; 45 °C known as the lowest water, the repair `boiler_lowest_water`; a move by 1.5 °C accepted, by 4.5 °C tested again |
| The probe: another controller holds 50 °C | 5, av, 18:18–18:30 | pass | the test at 52 °C not followed: control given back, no fight |
| The probe over the highest water; over ESPHome | 5, av, 18:30–18:43 | pass | no test made in either |
| Short zeros on a gateway without a thermostat | 8, av, 23:14–23:43 | pass | three within the hour: the water written again, control goes on; the fourth: control given back |
| A 0 that lasts, the same gateway | 8, av, 23:43–00:01 | pass, as documented | 0 is this gateway's own resting value, so it reads as lost commands: sent every 30 s, and after about 10 min the alarm "write ignored" and its repair. Control is not given back. The plan names this as unchanged. The script had expected a hand-back |
| The ignition counts after two resets | 8, av, 18:33–18:38 | **fail** | the third failed start raised the alarm; then the gateway's reset counted 2 more, 3 shown as 5: O13 |
| The same | 7, aw, 22:28–22:35 | pass | the boiler's reset, a failed start, the gateway's reset, twice: each failed start counted once. A first try (22:07–22:18) had the count come back to its value before the reset: O16 |

**"Restore control" after a step aside (codes ax and ay).** The pack's D4 presses the button on a
gateway with a thermostat, once the other controller has stopped. The rest was done by hand. "Held"
means that the other controller keeps the gateway at 62 °C without a break, while the plugin asks
for 39.9 °C.

| Part | Instance, code, UTC | Result | Evidence |
|---|---|---|---|
| The stored option of the return by itself, on before the update | 4, ax, 10:05 | pass | `true` before, gone after; settings version 36 |
| Set-up from nothing, a gateway without a thermostat | 5, ax, 10:09; ay, 12:14 | pass | no step about alarm reactions; S1 to S4 passed on it (ax) |
| The button with a relay | 3, ax, 10:39–10:59 | pass | refused with its reason (`blocked`) while VT's helper was missing, nothing sent; then restored, the relay on with the rooms calling; the automation again: aside after 20 s, "off" written once. Two tries before it failed on the script: one began within 5 min of a restart, where a change of the relay reads as a lost command, as documented |
| Held, the button, no thermostat | 5, ax, 10:34 and 10:53 | **fail** | no step aside, 25 min watched the second time; control on "heating"; the alarm "write ignored" and its repair after 370 s; aside only once the other had stopped: O17 |
| Held, the button, with a thermostat | 2, ax, 11:27–12:12 | **fail** | the same for 25 min, and no step aside after the other stopped either: O17 |
| Held, control switched off and on, no thermostat | 5, ax, 11:27–11:58 | **fail** | as with the button: O17. The script had no check for it and said "pass" |
| Held, the button; held, off and on; with a thermostat | 2, ay, 12:40–13:30 | pass | aside again after 380 s in both, the repair back; the other stopped: restored, control still on 10 min later |
| The same, no thermostat, the rooms not calling | 5, ay, 12:38–13:30 | pass | aside again after 380 and 381 s. The script said "fail" for "idle" at the end: a fresh set-up leaves the rooms off |
| The same, no thermostat, the rooms calling | 5, ay, 13:40–14:29 | pass | aside again after 381 s in both, the repair back; the other stopped: restored, control still on 10 min later |
| A first start while 62 °C already stands | 2 and 5, ay, 12:14–12:40 | pass | told after 370 s, no step aside in 20 min |

**The reset of the measured heat loss undone (code bc).** No instance had a measured value: the
bench has no gas or heat reading. So 34 heating days were written into 7's own store with Home
Assistant stopped, for a house that loses 0.2 kW/°C; its store was put back afterwards.

| Part | Instance, code, UTC | Result | Evidence |
|---|---|---|---|
| The value from those days | 7, bc, 21:43 | pass | 0.201 kW/°C, measured; the undo button unavailable |
| Reset by an administrator | 7, bc, 21:43 | pass | the value gone, 34 earlier days told, the undo button available; the journal: the reset, of 0.201, by the user |
| Home Assistant restarted | 7, bc, 21:44–21:45 | pass | still reset, the undo still offered, the journal's entry kept |
| The reset undone | 7, bc, 21:45 | pass | 0.201 kW/°C again within 5 s; the button unavailable; both entries in the journal, by the user |

The page and the dashboard were also looked at, in Polish and English, with both circuits of the
boiler (8, 19:15), with two circuits fed straight (2, 20:01) and with the floor's own water (2,
21:20): whose water it is, the circuits' states and the calling rooms were those of **Control
state**, with no error in the browser's console.

### 4.2 The pack

Every run, also those that failed. The evidence is the first of the runner's own checks, not all of
them. "Not run" rows: the runner refused, nothing was tested.

| ID | Instance | Code | UTC | Result | Evidence |
|---|---|---|---|---|---|
| B1 | 4 (gateway) | av | 18:08–18:11 | **fail** | the history kept across the reload lost one burn of 0.1 s: O14 |
| B1 | 4 (gateway) | av | 20:14–20:16 | pass | override held before the reload; the reload handed back (setpoint 0 sent); control resumed after the reload; the journal (F18): ['handed_back', 'stopped', 'started', 'took_over', 'call_on', 'water'] |
| B1 | 4 (gateway) | bb | 21:42–21:45 | pass | override held before the reload; the reload handed back (setpoint 0 sent); control resumed after the reload; the journal (F18): ['handed_back', 'stopped', 'started', 'took_over', 'call_on', 'water'] |
| B2 | 4 (gateway) | av | 18:11–18:16 | pass | hand-back at unload: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; override released; no loop left running for 2 min; the journal (F18): ['handed_back', 'stopped', 'started', 'took_over', 'call_on', 'water'] |
| B3 | 1 (gateway) | aw | 02:10–02:13 | pass | the history at the start from its copy (I14.23): {'recorder_read_from': 1798164699.5, 'rows_total': 21}; the page's days and burns kept across it: the same (18, 13) |
| B4 | 4 (gateway) | av | 18:16–18:18 | pass | control switched heating off (CH=0) within 40 s; the full safe hand-back with CH=1: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; override released; the thermostat's call reaches the boiler |
| B5 | 4 (gateway) | av | 18:18–18:45 | pass | commands in 5 min: one loop 20, after three reloads 20; control resumed; the history at the start from its copy (I14.23): {'recorder_read_from': 1798137271.5, 'rows_total': 18} |
| B6 | 1 (gateway) | aw | 02:13–02:16 | pass | the history at the start from its copy (I14.23): {'recorder_read_from': 1798164699.5, 'rows_total': 107}; the page's days and burns kept across it: the same (18, 13) |
| B7 | 4 (gateway) | av | 18:45–18:48 | **fail** | VT ended a cycle and switched its boiler off 23 s before the save, so the save handed back, as it must: L72 |
| B7 | 4 (gateway) | av | 20:10–20:14 | pass | override held before the save; the override held at every poll through 90 s after the save (90 of 90 polls) |
| B7 | 2 (gateway) | aw | 22:06–22:13 | pass | control heats before the save: heating; override held before the save; the override held at every poll through 90 s after the save (90 of 90 polls) |
| C1 | 4 (gateway) | av | 18:48–19:06 | pass | nothing written for 4 min: []; handed back: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; state handed_back; alarm boiler link lost on |
| C2 | 4 (gateway) | av | 19:06–19:14 | pass | reasons ['outdoor_weather', 'demand']; override held |
| C3 | 4 (gateway) | av | 19:14–19:36 | pass | state handed_back; reasons ['boiler_link_stale']; hand-back attempted: [('setpoint', 20.0), ('ch', True), ('setpoint', 0), ('setpoint', 20.0), ('ch', True), ('setpoint', 0), ('setpoint', 20.0), ('ch', True), … |
| C4 | 4 (gateway) | av | 19:36–19:45 | pass | hand-back failed alarm on at once; still on after 3 min; retried and taken: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; alarm cleared; nothing more sent |
| C5 | 4 (gateway) | av | 19:45–19:52 | pass | the gateway back 11 s after the reset; sent again 6.4 s after it was read back (one control step: 10 s); override held again; no hand-back; state idle; alarms on: [] |
| C6 | 2 (gateway) | aw | 22:13–23:27 | pass | held: held ['outdoor_held', 'demand']; repair issue after 15 min: ['zone_cycle_short_…', …; then the stand-in named: average_24h ['outdoor_average', 'demand'] |
| C6 | 2 (gateway) | bd | 11:08–12:22 | pass | the last reading held, the repair issue after 15 min; then the last day's mean; a reading back ends both. No fall from the cold day to see: the day's mean stood in |
| C7 | 2 (gateway) | aw | 23:27–23:51 | pass | loss 1: handed back after 305 s; loss 2: handed back after 310 s; first loss: back within 3 min (70 s); second loss within the hour: back after about 10 min (611 s) |
| D1 | 4 (gateway) | av | 20:16–20:35 | pass | no alarm before the counted sends (4 min); write ignored alarm after them (by 12.7 min); never another controller; not handed back (heating); nothing handed back; not sent again this session |
| D2 | 4 (gateway) | av | 20:35–20:51 | pass | setpoints sent; no alarm; not handed back |
| D3 | 1 (gateway) | av | 17:36–17:44 | pass | outside change alarm on; state handed_back, latched ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; no fight |
| D3 | 2 (gateway) | ax | 10:51–10:58 | pass | outside change alarm on; state handed_back, latched ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; no fight |
| D3 | 4 (gateway) | ay | 12:12–12:19 | pass | outside change alarm on; state handed_back, latched ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; no fight |
| D4 | 4 (gateway) | av | 21:26–22:38 | **fail** | no return within the time: the wall thermostat's night program at 22:00 changed its request from 42 to 10 °C, which breaks the quiet hour: L73, O15 |
| D4 | 4 (gateway) | aw | 22:54–00:06 | pass | stepped aside after 20 s: ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; quiet under an hour: no return yet ([]); a new session: heating, override True |
| D4 | 1 (gateway) | ax | 10:02–11:26 | pass | stepped aside after 150 s: ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; quiet for 70 min: no return by itself ([]); a repair with its button: … |
| D4 | 1 (gateway) | ay | 12:10–13:33 | pass | stepped aside after 30 s: ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; quiet for 70 min: no return by itself ([]); a repair with its button: …; control restored from the repair: create_entry |
| D5 | 1 (gateway) | av | 18:06–18:54 | pass | resent within 12 s: [('ch', False), ('setpoint', 39.9), ('ch', False)]; state idle; no outside change yet; resent within 12 s: [('setpoint', 39.9), ('ch', True)]; state heating; no outside change yet |
| D5 | 2 (gateway) | ax | 10:04–10:51 | pass | resent within 12 s: [('setpoint', 39.9), ('ch', True)]; state heating; no outside change yet; resent within 12 s: [('setpoint', 39.9), ('ch', True)]; state heating; no outside change yet |
| D6 | 4 (gateway) | av | 20:51–21:02 | pass | handed_back ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)] |
| D6 | 4 (gateway) | ax | 10:05–10:17 | pass | handed_back ['outside_change']; last three: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)] |
| D7 | 4 (gateway) | av | 21:02–21:26 | pass | dropped; write ignored alarm; not another controller: heating; not sent again this session |
| D8 | 2 (gateway) | aw | 23:51–00:48 | pass | the draw runs; gives no heat for hot water: on hot_water; the page sees the draw running: …; heat again: off; the page sees the draw ended, about 10 min: …; nothing of SmartPI called: []; alarms []; state heating |
| D8b | 4 (gateway) | av | 22:38–22:52 | pass | confirmed first: confirmed_by_gateway; not confirmed while the writes are dropped: ['confirmed_by_gateway', 'not_confirmed']; confirmed again (35 s after); never another controller: []; not handed back, nothing latched: idle |
| D9 | 1 (gateway) | az | 14:53–15:37 | pass | stepped aside after 150 s; control restored from the repair: create_entry; the button: a new session; the button, the value still held: aside again after 380 s: handed_back ['outside_change'] |
| D9 | 5 (stand-alone) | az | 14:58–15:42 | pass | stepped aside after 150 s; control restored from the repair: create_entry; the button: a new session; the button, the value still held: aside again after 380 s: handed_back ['outside_change'] |
| D10 | 2 (gateway) | az | 14:54–15:15 | pass | told as ignored after 370 s; no step aside: heating []; not told as another controller; no repair to restore control; the setpoint not sent again: [('ch', True), ('ch', True), ('ch', True)] |
| D10 | 5 (stand-alone) | az | 15:42–16:03 | pass | told as ignored after 370 s; no step aside: heating []; not told as another controller; no repair to restore control; the setpoint not sent again: [('ch', True), ('ch', True), ('ch', True)] |
| DB1 | 1 (gateway) | av | 18:54–18:56 | pass | the dashboard's entry loaded: 'loaded'; the dashboard lists the plugin: as the frontend reads it; alarms: as the frontend reads it; VT's thermostats as the dashboard lists them: ['zone_bath', 'zone_bedroom', 'zone_living'] |
| DB1 | 3 (relay) | aw | 01:30–01:32 | pass | the dashboard's entry loaded: 'loaded'; the dashboard lists the plugin: as the frontend reads it; alarms: as the frontend reads it; VT's thermostats as the dashboard lists them: ['zone_bath', 'zone_bedroom', 'zone_living'] |
| DB1 | 7 (stand-alone) | aw | 22:42–22:44 | pass | the dashboard's entry loaded: 'loaded'; the dashboard lists the plugin: as the frontend reads it; alarms: as the frontend reads it; VT's thermostats as the dashboard lists them: ['zone_bath', 'zone_bedroom', 'zone_living'] |
| DB1 | 2 (gateway) | bd | 11:06–11:08 | pass | every contribution mounted at 1280 px in English and 390 px in Polish, no error, and again after a reload; the new curve widget is among them |
| E1 | 2 (gateway) | av | 20:03–20:34 | pass | max setpoint 48.0; reasons ['outdoor_sensor', 'demand', 'limit_circuit_max'] |
| E2 | 2 (gateway) | av | 20:34–20:41 | pass | the living room keeps asking and the plugin heats for it (after 225 s); no hand-back |
| E5 | 4 (gateway) | aw | 00:11–00:15 | pass | heating on before Stopped, the living room calling (L49): heating, ['outdoor_sensor', 'demand']; the burner burning before Stopped, no hot water (I26.1): flame on, hot water off |
| E6 | 2 (gateway) | aw | 01:16–02:17 | pass | the boiler cycled: 9 starts in the hour; a zone called; heating off only with no zone calling: 123 switchings, wrong at [] s |
| E7 | 1 (gateway) | av | 17:44–18:01 | pass | no zone calls, the circuit not asking: idle ['outdoor_sensor', 'no_demand']; heating for the circuit alone: heating ['outdoor_sensor', 'circuit_asks', 'limit_circuit_need', 'ramp'] |
| E7 | 4 (gateway) | bd | 11:29–11:47 | pass | heating for the circuit alone; the water by the ramp to its need exactly, 50.0 °C; idle once it no longer asks |
| F1 | 2 (gateway) | av | 20:41–20:53 | pass | four minutes: nothing yet ([('setpoint', 43.6), ('ch', True), ('setpoint', 43.6), ('ch', True), ('setpoint', 43.6), ('ch', True), ('setpoint', 43.6), ('ch', True), … |
| F2 | 2 (gateway) | av | 20:53–21:05 | pass | four minutes: nothing yet ([('setpoint', 43.4), ('ch', True), ('setpoint', 43.4), ('ch', True), ('setpoint', 43.4), ('ch', True), ('setpoint', 43.4), ('ch', True), … |
| G1 | 2 (gateway) | av | 21:21–21:22 | pass | no confirmed setpoint: refused where it is entered: {'base': 'confirmed_entity_missing'} |
| G2 | 2 (gateway) | av | 21:22–21:24 | pass | full control: the cut-off's fields shown: {'outdoor_cutoff': True, 'outdoor_cutoff_temperature': 20.0, 'outdoor_cutoff_band': 1.0} |
| G3 | 2 (gateway) | av | 21:24–21:28 | pass | on_off: saved, then the switch refused, nothing written; answer …, 'description_placeholders': …, 'last_step': None, 'preview': None, 'step_id': 'control_blocked'}, … |
| H1 | 2 (gateway) | av | 21:50–22:04 | pass | zones in their grace: heating ['zones_recognition'], unknown ['climate.zone_bath', 'climate.zone_bedroom', 'climate.zone_living']; control follows VT's helper (off): heating ['zones_recognition']; no alarm yet |
| I1 | 4 (gateway) | aw | 00:06–00:09 | pass | reloaded, the new run took the boiler, the old one never did: ['settings', 'stopped', 'started', 'took_over', 'call_on', 'water']; control on after the reload: on |
| I2 | 4 (gateway) | aw | 00:09–00:11 | pass | a person's call refused: …'}; the automation switched control on (2 s); control holds the boiler; the automation switched control off, the safe hand-back: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)] |
| K1 | 2 (gateway) | av | 21:28–21:32 | pass | first: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; switch off; nothing more |
| K2 | 2 (gateway) | av | 21:32–21:33 | pass | first: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; switch off |
| K3 | 2 (gateway) | av | 21:33–21:37 | pass | first: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; latched: handed_back ['outside_change'], []; the user's off and on cleared it |
| K4 | 2 (gateway) | av | 21:37–21:39 | pass | first: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; switch off |
| K5 | 2 (gateway) | av | 21:39–21:50 | pass | nothing written: []; blockers ['thermostat_kind_unknown']; issue: ['zone_cycle_short_…', …; the issue goes with the answer |
| L1 | 1 (gateway) | av | 18:56–00:57 | pass | setpoints 44.4–44.4 °C; kept alive: the longest gap 30 s; every heating write as VT's demand: wrong at minutes []; never behind VT's demand over 90 s (past the hold on its off): at minutes [] |
| M1 | 2 (gateway) | aw | 00:48–01:01 | pass | four minutes: control goes on; then the safe hand-back: [('setpoint', 20.0), ('ch', True), ('setpoint', 0)]; a blocker, not a latch: not_allowed; blocker monitor_failed; nothing written while it fails |
| MV1 | 7 (entity) | av | 17:38–18:03 | pass | the boiler's water at the radiators' curve: 39.9, the curve 39.9 ['outdoor_sensor', 'demand']; above the floor's need: the floor's target 29.6 + 5 K; the floor: the mixed water at its target 29.6 within 1.5 K (1050 s): 28.1 |
| MV1 | 8 (stand-alone) | av | 17:48–17:57 | pass | the boiler's water at the radiators' curve: 39.9, the curve 39.9 ['outdoor_sensor', 'demand']; above the floor's need: the floor's target 29.6 + 5 K; the floor: the mixed water at its target 29.6 within 1.5 K (30 s): 29.2 |
| MV1 | 5 (entity) | be | 18:46–19:15 | pass | the boiler at the curve, 39.9 °C; the floor's water 28.1–28.8 °C for 300 s, its target 29.6 |
| MV1 | 8 (stand-alone) | bf | 22:39–22:51 | pass | the boiler at the curve, 39.9 °C; the floor's water 30.8–31.3 °C for 300 s, its target 29.6 |
| MV1 | 5 (entity) | bf | 22:41–23:08 | pass | the boiler at the curve, 39.9 °C; the floor's water 28.1–28.6 °C for 300 s, its target 29.6 |
| MV2 | 7 (entity) | av | 18:08–18:42 | pass | the boiler's water at the floor's need: 34.6, the floor's target 29.6 + 5 K ['outdoor_sensor', 'demand', 'mixing_only']; cooler than the radiators' curve: 34.6 < 39.9; written so: the last setpoint [34.5] |
| MV2 | 8 (stand-alone) | av | 17:57–18:04 | pass | the boiler's water at the floor's need: 34.6, the floor's target 29.6 + 5 K ['outdoor_sensor', 'demand', 'mixing_only']; cooler than the radiators' curve: 34.6 < 39.9; written so: the last setpoint [34.6] |
| MV2 | 5 (entity) | be | 19:15–19:44 | pass | the boiler at the floor's 29.6 + 5 K, `mixing_only`; the floor's water 28.2–28.7 °C for 300 s |
| MV2 | 7 (entity) | bf | 22:39–23:13 | pass | the boiler at the floor's 29.6 + 5 K, `mixing_only`; the floor's water 28.2–28.6 °C for 300 s |
| MV2 | 8 (stand-alone) | bf | 22:51–22:58 | pass | the boiler at the floor's 29.6 + 5 K, `mixing_only`; the floor's water 29.3–29.6 °C for 300 s |
| MV3 | 7 (entity) | av | 18:42–19:04 | pass | the bedroom's call raises the water to the radiators' curve (330 s): (39.9, ['outdoor_sensor', 'demand']), the curve 39.9; held at the radiators' curve for 10 min: [] |
| MV3 | 8 (stand-alone) | av | 18:08–18:31 | pass | the bedroom's call raises the water to the radiators' curve (330 s): (39.9, ['outdoor_sensor', 'demand']), the curve 39.9; held at the radiators' curve for 10 min: [] |
| MV3 | 7 (entity) | bd | 12:05–12:32 | pass | the ramp to the curve in 330 s, as meant beside a valve on this code; held 10 of the 15 minutes; back 900 s after the last call |
| MV3 | 7 (entity) | be | 18:46–19:38 | pass | the setpoint 38.0 °C at once, the curve 39.9; the valve from 49.9 to 38.3 % in that step (37.9 worked out) and still for two minutes; the floor's water 28.7–29.3 °C, no alarm; the hold as before |
| MV3 | 8 (stand-alone) | bf | 21:04–21:29 | pass | a controller that takes a target: the ramp to the curve in 330 s, as meant; the hold as before |
| MV3 | 7 (entity) | bf | 23:13–00:05 | pass | the setpoint 38.0 °C at once, the curve 39.9; the valve from 50.4 to 38.7 % in that step (38.7 worked out) and still for two minutes; the floor's water 28.8–29.4 °C, no alarm; the hold as before |
| MV4 | 7 (entity) | av | 19:41–19:57 | pass | the valve opened by hand and stuck at 100.0 %; the mixed water past 47 °C; closed about 60 s after it passed the limit: the alarm after 65 s; the drive closed for safety: safety too_hot |
| MV4 | 7 (stand-alone) | aw | 23:33–23:51 | pass | the mixed water past 47 °C; closed about 60 s after it passed the limit: the alarm after 60 s; the drive closed for safety: safety too_hot; the close written (20.0): [55.0, 37.5, 37.5, 20.0]; journaled: ['too_hot'] |
| MV4 | 7 (entity) | be | 19:38–20:01 | pass | the alarm 65 s after the limit; the second stage 180 s later, the boiler capped at 45 °C; both alarms off after. **The pass hides O18**: no 0 % was written at the safety close (L78) |
| MV4 | 7 (entity) | bf | 21:04–21:24 | pass | a sound valve opened by hand after a written 0 %: 0 % written as the alarm came, shut 125 s later, the boiler not capped (55.2 °C at least); the valve stuck: 0 % written 6 times, 60 s apart, the boiler capped at 45 °C; both alarms off after |
| MV4 | 8 (stand-alone) | bf | 22:58–23:22 | pass | the alarm 65 s after the limit, the controller's lowest, 20 °C, written; the second stage 180 s later, the boiler capped at 45 °C; both alarms off after |
| MV5 | 7 (entity) | av | 19:57–19:59 | pass | the alarm at once: after 10 s; the drive closed for safety: safety sensor_lost; closed: its command 0.0, 0.0 asked; the valve shut: 0.0 %; journaled: ['sensor_lost']; the radiators still heated: heating |
| MV5 | 7 (stand-alone) | aw | 23:51–23:53 | pass | the alarm at once: after 10 s; the drive closed for safety: safety sensor_lost; closed: its command 20.0, 20.0 asked; journaled: ['sensor_lost']; the radiators still heated: heating; the sensor back: regulating, the alarm off: … |
| MV5 | 7 (entity) | be | 20:01–20:03 | pass | the alarm after 10 s, the valve shut, the radiators still heated; regulating once the sensor is back |
| MV5 | 7 (entity) | bf | 21:24–21:31 | pass | the alarm after 10 s, 0 % written after the loss, the valve shut, the radiators still heated; regulating once the sensor is back |
| MV5 | 8 (stand-alone) | bf | 21:29–21:36 | pass | the alarm after 6 s, 20 °C written after the loss, the radiators still heated; regulating once the sensor is back |
| MV6 | 7 (entity) | av | 19:59–20:06 | pass | the valve opened under control; the hand-back wrote 0.0: [0.0]; the drive let go: off; the valve left shut: 0.0 % |
| MV6 | 7 (stand-alone) | aw | 23:53–23:57 | pass | the hand-back wrote 45.0: [45.0]; the drive let go: off; the hand-back wrote 30.0: [30.0]; the drive let go: off |
| MV6 | 7 (entity) | be | 20:03–20:06 | pass | the hand-back wrote 0 %, the valve left shut |
| MV6 | 5 (entity) | bf | 23:08–23:10 | pass | the hand-back wrote 0 %, the valve left shut |
| MV6 | 8 (stand-alone) | bf | 23:22–23:31 | pass | found at 50 °C: 45 °C put back; found at 30 °C: 30 °C put back |
| MV7 | 7 (entity) | av | 19:04–19:40 | pass | the circuit's target fixed: 35.0; the boiler's water the higher of the curve 39.9 and 40: 40.0 ['outdoor_sensor', 'demand', 'limit_circuit_need']; the fixed target: the mixed water at its target 35.0 within 1.5 K (1441 s): 33.6 |
| MV7 | 7 (stand-alone) | aw | 23:57–00:05 | pass | the circuit's target fixed: 35.0; the boiler's water the higher of the curve 39.9 and 40: 40.0 ['outdoor_sensor', 'demand', 'limit_circuit_need']; the fixed target: the mixed water at its target 35.0 within 1.5 K (0 s): 34.5 |
| MV7 | 5 (entity) | be | 19:44–20:19 | pass | the target 35.0 °C, the boiler 40.0; the floor's water 33.6–34.0 °C for 300 s |
| MV7 | 5 (entity) | bf | 23:10–23:42 | pass | the target 35.0 °C, the boiler 40.0; the floor's water 33.6–34.2 °C for 300 s |
| MV7 | 8 (stand-alone) | bf | 23:31–23:38 | pass | the target 35.0 °C, the boiler 40.0; the floor's water 35.3–36.4 °C for 300 s |
| MV8 | 7 (entity) | av | 19:40–19:41 | pass | refused {'mixing_slope': 4.5}: {'mixing_slope.circuit_2': 'out_of_range'}; refused {'mixing_slope': 0.1}: {'mixing_slope.circuit_2': 'out_of_range'}; refused {'mixing_shift': 20.0}: {'mixing_shift.circuit_2': 'out_of_range'} |
| MV8 | 8 (stand-alone) | av | 18:31–18:32 | pass | refused {'mixing_slope': 4.5}: {'mixing_slope.circuit_2': 'out_of_range'}; refused {'mixing_slope': 0.1}: {'mixing_slope.circuit_2': 'out_of_range'}; refused {'mixing_shift': 20.0}: {'mixing_shift.circuit_2': 'out_of_range'} |
| MV8 | 7 (entity) | be | 20:06–20:07 | pass | a slope or a shift out of range refused, nothing stored; 1.2 and +3 K saved: the target 29.6 → 45.0 °C, never above; the curve put back |
| N1 | 5 (entity) | av | 19:13–19:16 | pass | setpoint and heating switch sent again: [('setpoint', 40.0), ('ch', False), ('setpoint', 40.0), ('ch', False)]; alarms ['alarm_frequent_starts']; state idle |
| N2 | 5 (entity) | av | 19:16–19:24 | pass | hand-back failed alarm while the device is away; the hand-back made once back: [('setpoint', 20.0), ('ch', True), ('setpoint', 0.0)]; alarm cleared after the retry checks |
| N3 | 5 (entity) | av | 19:24–19:25 | pass | persistent: refused where it is entered: {'write_type': 'write_type_not_supported'}; unknown: refused where it is entered: {'write_type': 'write_type_not_supported'} |
| N4 | 5 (entity) | av | 19:25–19:27 | pass | refused, nothing written; …, 'description_placeholders': …, 'last_step': None, 'preview': None, 'step_id': 'control_blocked'}, blockers ['no_heating_switch'] |
| N5 | 5 (entity) | av | 19:27–19:55 | pass | with the tick: handed back to the boiler's own controller; without it: no hand-back, heating off |
| N6 | 5 (entity) | av | 19:55–20:04 | pass | hand-back failed alarm while the entity is away; nothing written to it meanwhile; the hand-back made once back: [('setpoint', 20.0), ('setpoint', 0.0)]; alarm cleared |
| N7 | 5 (entity) | av | 20:04–20:06 | pass | external control on with control (0 s); off at the hand-back (0 s); the hand-back confirmed; on again with control (0 s) |
| N8 | 5 (entity) | av | 20:06–20:22 | pass | kept alive while controlling: [40.0, 34.5, 34.5, 35.5]; the lowest, then nothing: [20.0]; released by its timeout: no alarm; not let go: the alarm 245 s after the hand-back (its timeout + 3 min); nothing written again: [20.0] |
| N9 | 5 (entity) | av | 18:44–19:04 | pass | the setpoint taken (0 s); kept alive while control holds it: 10 writes in 5 min, the longest gap 30 s, the file's lapse 60 s; not in force at 0 of 60 looks; "off" written as 0 once VT asks for no heat (125 s) |
| N10 | 5 (entity) | av | 19:04–19:12 | pass | the setpoint taken (0 s); setpoint and heating switch written again once it is back: [('setpoint', 40.0), ('ch', False), ('ch', False)]; the plugin's 40.0 in force again, not the device's initial 15: the read-back 40.0 |
| N11 | 5 (entity) | av | 20:25–20:26 | not run | no MQTT entry on the instance |
| N11 | 7 (entity) | av | 21:48–21:49 | not run | no MQTT entry on the instance |
| N11 | 5 (entity) | aw | 22:10–22:28 | pass | Home Assistant hears the broker: sensor.ems_esp_return_temperature 35.0; valid messages: the return reported, ok |
| N12 | 5 (entity) | av | 20:22–20:25 | pass | the save handed back (setpoint 0 sent): [('setpoint', 20.0), ('ch', True), ('setpoint', 0.0), ('setpoint', 40.5), ('ch', True)] |
| OC1 | 1 (gateway) | aw | 01:23–01:33 | pass | VT calls for the living room at 17.5 °C, its own duty full and its valve on for 70 s in a row (245 s): duty 1, valve on, VT's helper on; at 25 °C the cut-off holds heating off once control has started (0 s): … |
| OC2 | 1 (gateway) | aw | 01:33–01:53 | pass | VT calls for the living room at 17.5 °C, its own duty full and its valve on for 70 s in a row (280 s): duty 1, valve on, VT's helper on; at 25 °C the cut-off holds heating off once control has started (0 s): … |
| OC3 | 1 (gateway) | aw | 01:53–01:54 | pass | 10 °C with 1.5 K refused on the band's field: {'outdoor_cutoff_band': 'outdoor_cutoff_below_floor'}; nothing saved: 'Control mode' shows {'outdoor_cutoff': True, 'outdoor_cutoff_temperature': 20.0, 'outdoor_cutoff_band': 1.0} |
| OC4 | 1 (gateway) | aw | 01:54–02:01 | pass | VT calls for the living room at 17.5 °C, its own duty full and its valve on for 70 s in a row (255 s): duty 1, valve on, VT's helper on |
| OC5 | 1 (gateway) | aw | 02:01–02:05 | pass | VT calls for the living room at 17.5 °C, its own duty full and its valve on for 70 s in a row (70 s): duty 1, valve on, VT's helper on; at 25 °C the cut-off holds heating off once control has started (0 s): … |
| OC6 | 1 (gateway) | aw | 02:05–02:10 | pass | VT calls for the living room at 17.5 °C, its own duty full and its valve on for 70 s in a row (70 s): duty 1, valve on, VT's helper on |
| P2 | 1 (gateway) | av | 18:01–18:01 | pass | the installation: as the page needs it; the curve: as the page needs it; a draft of the curve: as the page needs it; the draft saved nothing; the days: as the page needs it; the burns of the last 24 h: as the page needs it |
| P2 | 2 (gateway) | aw | 23:51–23:51 | pass | the installation: as the page needs it; the curve: as the page needs it; a draft of the curve: as the page needs it; the draft saved nothing; the days: as the page needs it; the burns of the last 24 h: as the page needs it |
| P2 | 7 (stand-alone) | aw | 22:42–22:42 | not run | for a gateway instance only |
| P2 | 1 (gateway) | bc | 21:43–21:44 | pass | the installation: as the page needs it; the curve: as the page needs it; a draft of the curve: as the page needs it; the draft saved nothing; the days: as the page needs it; the burns of the last 24 h: as the page needs it |
| P2 | 7 (entity) | bc | 21:41–21:41 | not run | for a gateway instance only |
| P3 | 2 (gateway) | aw | 01:01–01:03 | pass | the page is in the sidebar: ('Smart Boiler', 'mdi:water-boiler', False); named Smart Boiler, its own icon, for everyone: ('Smart Boiler', 'mdi:water-boiler', False); control holds the boiler |
| Q2 | 5 (gateway) | aw | 22:30–02:08 | pass | the long-burn sensor on within 5 h; no correction: off; the water too cool: water_too_cool; no power-limit warning |
| R1 | 3 (relay) | av | 17:43–17:46 | pass | relay on with a valve open (0 s after it; the valve 39 s after the call); relay off once the valves close (129 s after; the valves 0 s after the rooms were satisfied); relay on again with a valve open (10 s after it) |
| R1 | 3 (relay) | aw | 01:24–01:30 | pass | relay on with a valve open (0 s after it; the valve 201 s after the call); relay off once the valves close (130 s after; the valves 0 s after the rooms were satisfied); relay on again with a valve open (10 s after it) |
| R2 | 3 (relay) | av | 17:46–18:11 | pass | on again 20 s after the restart; sent again: [True]; alarms []; state heating |
| R3 | 3 (relay) | av | 18:11–18:25 | pass | on again 9 s after: [True]; state heating |
| R4 | 3 (relay) | av | 18:25–18:31 | pass | written back off 10 s after: [False]; stepped aside 20 s after the second; the rest state written once: [False]; the relay left alone after the step aside; the automation's value kept |
| R4 | 3 (relay) | ax | 10:30–10:36 | **fail** | the day's one rewrite was spent by the by-hand check just before, so the plugin stepped aside at the first change, as it must: L77 |
| R4 | 3 (relay) | az | 14:51–15:02 | pass | written back off 10 s after: [False]; stepped aside 20 s after the second; the rest state written once: [False]; the relay left alone after the step aside; the automation's value kept |
| R4 | 3 (relay) | az | 15:28–15:39 | pass | written back off 10 s after: [False]; stepped aside 20 s after the second; the rest state written once: [False]; the relay left alone after the step aside; the automation's value kept |
| R5 | 3 (relay) | av | 18:31–18:41 | pass | no alarm in 4 min: []; an alarm after 5 min: ['alarm_relay_unreachable']; not handed back: idle; back: the command (off) at once — [False] |
| R7 | 3 (relay) | av | 18:41–18:54 | pass | VT calling and the relay on before the reload: VT on, relay True; off at the stop, then on again: [False, True]; on |
| R8 | 3 (relay) | av | 18:54–18:56 | pass | refused, nothing to the relay; …, 'description_placeholders': …, 'last_step': None, 'preview': None, 'step_id': 'control_blocked'}, blockers … |
| R9 | 3 (relay) | av | 18:56–19:43 | pass | renewed, never off: [True, True, True, True, True, True]; its timer never lapsed (0 switch-offs); alarms []; state heating; declared: nothing to ask |
| R10 | 3 (relay) | av | 19:43–20:26 | pass | its timer lapsed 3 times in 30 min; on, each lapse answered; alarms []; state heating |
| R11 | 3 (relay) | av | 20:26–21:29 | pass | never lapsed (0 switch-offs); repeats [300, 300, 300, 300, 300] s apart; repeated at least every 5 min; off once, not repeated: [False] |
| R12 | 3 (relay) | av | 21:29–21:48 | pass | off, commanded on: sent [True], relay on; on, commanded off: sent [False], relay off; last, commanded on: sent [], relay on; last, commanded off: sent [], relay off |
| R13 | 3 (relay) | av | 21:48–22:21 | pass | shown: controlled_without_confirmation, relay check unverified; the blind repeat put it back (226 s): [True]; "off" repeated too: [False, False, False]; no outside change |
| R14 | 3 (relay) | av | 22:21–23:11 | pass | the burner fires under control (0 s); fired 19.2 min after the relay; no 'boiler not responding' within the 30 min; boiler heats: heats |
| R15 | 3 (relay) | av | 23:11–23:36 | pass | the relay on under control (0 s); stepped aside 13.2 min into control; the latch issue: ('control_latched_relay_short_timer_off', {'relay': 'Boiler sim relay', 'minutes': '2'}); left alone: [] |
| R16 | 3 (relay) | av | 23:36–00:16 | pass | recognised after 2 lapses: ('warning', {'relay': 'Boiler sim relay', 'minutes': '11'}); heating goes on: heating; no outside change |
| R17 | 3 (relay) | av | 00:32–01:22 | pass | rest on: handed_back, relay on, issue no_zone_known_handed_back; rest off: idle, relay off, issue no_zone_known_off |
| R18 | 3 (relay) | av | 00:16–00:21 | pass | the plugin not heating first: idle; VT's delay shown: ['no_demand', 'activation_delay']; no 'gives no heat' for VT's delay: off None; VT's helper off while its delay runs |
| R19 | 3 (relay) | av | 00:21–00:32 | pass | heating on VT's call: heating; the burner burning on VT's call, no hot water (I26.1): flame on, hot water off, heating; VT's helper off at once: VT's 'off' |
| R20 | 3 (relay) | az | 15:02–15:28 | pass | written back off 10 s after: [False]; stepped aside 20 s after the second; the rest state written once: [False]; the relay left alone after the step aside; the automation's value kept |
| S1 | 7 (stand-alone) | aw | 23:09–23:14 | pass | the switch says: heating_stops; the boiler heats under control (230 s); heating stops after the hand-back (0 s) |
| S1 | 5 (stand-alone) | ax | 10:09–10:10 | pass | the switch says: heating_stops; the boiler heats under control (0 s); heating stops after the hand-back (0 s) |
| S1 | 7 (stand-alone) | ba | 19:35–19:39 | pass | the switch says: heating_stops; the boiler heats under control (204 s); heating stops after the hand-back (0 s) |
| S2 | 7 (stand-alone) | aw | 23:14–23:28 | pass | heating off: idle, CH [('ch', False)]; no hand-back: [('setpoint', 39.9), ('setpoint', 39.9), ('setpoint', 39.9)] |
| S2 | 5 (stand-alone) | ax | 10:10–10:24 | pass | heating off: idle, CH [('ch', False)]; no hand-back: [('setpoint', 39.9), ('setpoint', 39.9), ('setpoint', 39.9)] |
| S2 | 7 (stand-alone) | ba | 19:39–19:53 | pass | heating off: idle, CH [('ch', False)]; no hand-back: [('setpoint', 39.9), ('setpoint', 39.9), ('setpoint', 39.9)] |
| S3 | 7 (stand-alone) | aw | 23:28–23:31 | pass | the boiler heats under control (0 s); the override held at every poll through 90 s after the save (90 of 90 polls) |
| S3 | 5 (stand-alone) | ax | 10:24–10:27 | pass | the boiler heats under control (0 s); the override held at every poll through 90 s after the save (90 of 90 polls) |
| S4 | 7 (stand-alone) | aw | 23:31–23:33 | pass | the boiler heats under control (0 s); the floor's valve held first: …; the save handed back (setpoint 0 sent): [('ch', True), ('setpoint', 0), ('setpoint', 40.3), ('ch', True), ('setpoint', 40.3), ('ch', True)] |
| S4 | 5 (stand-alone) | ax | 10:27–10:29 | pass | the boiler heats under control (0 s); the floor's valve held first: …; the save handed back (setpoint 0 sent): [('ch', True), ('setpoint', 0), ('setpoint', 40.3), ('ch', True), ('setpoint', 40.3), ('ch', True)] |
| T1 | 1 (gateway) | aw | 02:16–02:59 | pass | the plugin's temperature sensors in °F: []; 'Control mode''s cut-off texts in °F: []; 70 °F saved: create_entry; 70 °F journaled as 21.11 °C: []; 68 °F saved: create_entry; 68 °F journaled as 20 °C: []; the flow in °F: 93.2 |
| T2 | 4 (gateway) | aw | 00:57–00:59 | pass | the bedroom alone untrusted after 5 s: ['climate.zone_bedroom']; control goes on: heating; no alarm for the other rooms; the bedroom trusted again (10 s) |
| T3 | 4 (gateway) | aw | 00:59–01:12 | pass | no safety mode first: off; the bedroom calls at VT's safety minimum or above before the freeze, at 17.5 °C: duty 0.52, minimum 0.5 (0 s); VT's safety mode after 10 min; the thermometer available: 17.5 |
| T4 | 4 (gateway) | aw | 01:12–01:17 | pass | the children are rooms, the parent is not: ['climate.zone_bath', 'climate.zone_bedroom', 'climate.zone_living', 'climate.zone_living_heater'] (before … |
| T5 | 4 (gateway) | aw | 01:17–01:30 | pass | the repair names the bath (30 s); the repair saved: create_entry; the issue goes; marked outside the boiler on its circuit: ['climate.zone_bath'] |
| U1 | 7 (entity) | av | 20:06–21:48 | pass | the curve's outdoor mean at the scenario's -5.0 °C: -5.0; setpoints within the maximum: max 40.0; the maximum said so: True; measured flow at most 45: max 40.1; too-hot alarm off, judged: off, limit 45.0, reason None |
| U2 | 5 (entity) | av | 20:26–22:08 | pass | the curve's outdoor mean at the scenario's 5.0 °C: 5.0; setpoints within the maximum: max 38.0; the maximum said so: False; measured flow at most 45: max 38.0; too-hot alarm off, judged: off, limit 45.0, reason None |
| V2 | 4 (gateway) | aw | 00:15–00:16 | pass | no room calls: gives no heat off (off); the rooms call below VT's threshold: on vt_not_calling; VT's helper off: off; VT calls again: gives no heat off (off) |
| V2 | 4 (gateway) | ba | 19:33–19:34 | pass | no room calls: gives no heat off (off); the rooms call below VT's threshold: on vt_not_calling; VT's helper off: off; VT calls again: gives no heat off (off) |
| V3 | 4 (gateway) | aw | 00:16–00:21 | pass | the plugin not heating first: idle; VT's delay shown: ['outdoor_sensor', 'no_demand', 'activation_delay']; no 'gives no heat' for VT's delay: off None; VT's helper off while its delay runs |
| V4 | 4 (gateway) | aw | 00:21–00:23 | pass | the bath not counted: the issue (10 s); counted again: the issue gone (10 s); VT's command elsewhere: ['vt_command_not_helper']; VT's command on the helper again: [] |
| V4 | 4 (gateway) | ba | 19:34–19:37 | pass | the bath not counted: the issue (10 s); counted again: the issue gone (10 s); VT's command elsewhere: ['vt_command_not_helper']; VT's command on the helper again: [] |
| V5 | 4 (gateway) | aw | 00:23–00:25 | pass | VT's decision unknown: handed_back ['vt_decision_unknown']; the rooms known; the helper back: control takes the boiler (5 s) |
| V5 | 4 (gateway) | ba | 19:37–19:38 | pass | VT's decision unknown: handed_back ['vt_decision_unknown']; the rooms known; the helper back: control takes the boiler (5 s) |
| V6 | 4 (gateway) | aw | 00:25–00:34 | pass | heating on VT's call: heating; the burner burning on VT's call, no hot water (I26.1): flame on, hot water off, heating; VT's helper off at once: VT's 'off' |
| V7 | 4 (gateway) | aw | 00:34–00:38 | pass | VT not calling, the plugin idle, the gateway's CH enable off, no flame, no hot water: helper off, idle, CH off, flame off, hot water off; a hot-water run of 30 s, over without a flame: ran True, over True, flame off |
| V8 | 4 (gateway) | aw | 00:38–00:42 | pass | heating on VT's call: heating; the burner burning on VT's call, no hot water (I26.1): flame on, hot water off, heating; VT's helper off at once: VT's 'off' |
| V9 | 4 (gateway) | aw | 00:42–00:45 | pass | heating on VT's call: heating; the burner burning on VT's call, no hot water (I26.1): flame on, hot water off, heating; VT's helper off at once: VT's 'off' |
| V10 | 4 (gateway) | aw | 00:45–00:51 | pass | the plugin not heating first: idle; the rooms call under VT's threshold: on vt_not_calling; VT calls: its delay shown (['outdoor_sensor', 'no_demand', 'activation_delay']); VT's helper off while its delay runs |
| V11 | 4 (gateway) | aw | 00:51–00:57 | pass | heating on VT's call: heating; the burner burning on VT's call, no hot water (I26.1): flame on, hot water off, heating; Boiler now's three states as shown: 22 looks of the hold judged |
| V12 | 4 (gateway) | az | 14:56–15:07 | pass | stepped aside after 140 s; VT's command elsewhere: ['vt_command_not_helper']; the button refused: abort blocked; still aside: handed_back ['outside_change']; the repair stays; nothing written: [] |
| W1 | 4 (gateway) | aw | 01:30–01:30 | not run | refused: it starts only between 05:20 and 05:55 |
| W1 | 4 (gateway) | aw | 05:25–06:00 | pass | the switch shows its night setting: 17.0; at night, its room at 19 °C, it does not call: the boiler gets 10.0 °C; its program at 06:00: 21.0 °C; it calls 0 s after 06:00: 42.0 °C to the boiler; the boiler heats on its call (0 s) |
| W2 | 2 (gateway) | aw | 02:17–02:54 | pass | the bath, set 24.0 °C, critical: climate.zone_bath; window open: the bath not critical after 5 s (climate.zone_living); VT sees the window: …; still not critical while open: climate.zone_living |
| WC1 | 4 (gateway) | bb | 21:35–21:42 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); migrated to minor 36: 36; the options of the return by itself gone: []; control runs by itself: heating ['outdoor_sensor', 'demand'] (0 s); no new repair: [] |
| WC2 | 4 (gateway) | bb | 22:21–22:32 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); migrated to minor 36: 36; the options of the return by itself gone: []; after the update: not_allowed, blocked: ['circuits_water_not_answered'] |
| WC3 | 1 (gateway) | bc | 22:21–23:44 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); only the bedroom: the boiler's water 30.0, expected 30.0, whose ('calling', ['circuit_2']) ['outdoor_sensor', 'demand', 'mixing_only'] (0 s) |
| WC3 | 1 (gateway) | bd | 11:06–12:28 | pass | the setpoint 37.9 °C in the first write after the radiators' call, their curve 39.9; the curve held 15 minutes; then the fall to 30 °C in 10 minutes |
| WC3 | 2 (gateway) | bf | 21:04–22:33 | pass | as on code bd: 37.9 °C at once, the curve 39.9; held; the fall to 30 °C in 10 minutes |
| WC4 | 2 (gateway) | bb | 22:21–22:39 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); the boiler's water at the lower limit, 45: (45.0, ['outdoor_sensor', 'demand', 'limit_circuit_max']) (0 s); the curve asks for more throughout: 55.24 |
| WC4 | 4 (gateway) | bf | 21:04–21:18 | pass | the boiler's water at the lower limit, 45.0 °C, and never above for 600 s, while the curve asks for 55.2 °C |
| WC5 | 2 (gateway) | bb | 21:28–21:59 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); each warning once, then saved: [{'base': 'floor_own_water'}, {'max_flow': 'max_flow_hot_floor'}]; saved again without a warning: [] |
| WC5 | 4 (gateway) | bd | 11:06–11:29 | pass | both warnings at once, then saved; only the floor: 30.0 °C; a radiator room too: the curve's 39.9 °C |
| WC5 | 4 (gateway) | bf | 21:18–21:36 | pass | both warnings at once, then saved; only the floor: 30.0 °C; a radiator room too: the curve's 39.9 °C |
| WC6 | 4 (gateway) | bb | 22:32–22:41 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); only the valve's circuit: the boiler's water 37.6, expected 37.58, whose ('calling', ['circuit_2']) ['outdoor_sensor', 'demand', 'mixing_only'] (0 s) |
| WC6 | 4 (gateway) | bd | 11:47–11:58 | pass | only the valve's circuit: 37.6 °C, its curve + 8 K; the radiators too: 39.9 °C |
| WC6 | 4 (gateway) | bf | 21:36–21:42 | pass | only the valve's circuit: 37.6 °C, its curve + 8 K; the radiators too: 39.9 °C |
| WC7 | 1 (gateway) | be | 18:46–19:31 | pass | the paces in force 1 and 3 K a minute; nothing else written during the hold; the setpoints written fall at 3.0 K a minute, never below 30.4 °C |
| WD1 | 5 (entity) | bb | 22:21–23:16 | pass | nothing blocks control with the circuit set up: []; both call: circuit 2 heats (10 s): {'circuit': 'second', 'phase': 'heating', 'target': 32.0, 'read_back': 32.0, 'fault': None} |
| WD2 | 5 (entity) | bb | 23:16–23:45 | pass | nothing blocks control with the circuit set up: []; circuit 2 given back after 250 s for: not_shown; told: the alarm True, the repair second_circuit_lost; not before its two times: 250 s |
| WD3 | 5 (entity) | bb | 23:45–00:07 | pass | nothing blocks control with the circuit set up: []; told that the boiler has none: True second_circuit_out_of_reach, …; nothing written to circuit 2: [] |
| WD4 | 7 (entity) | bc | 22:21–23:21 | pass | nothing blocks control with the circuit set up: []; both call: circuit 2 heats (10 s): {'circuit': 'second', 'phase': 'heating', 'target': 32.0, 'read_back': 32.0, 'fault': None} |
| WD4 | 7 (entity) | bd | 11:06–12:05 | pass | circuit 2's 32 °C written before its switch; the floor alone: the boiler at 37 °C after the hold; the pump off 889 s after its last call |
| WD5 | 7 (entity) | bc | 23:21–23:40 | pass | nothing blocks control with the circuit set up: []; circuit 2 given back after 250 s for: not_shown; told: the alarm True, the repair second_circuit_lost_module_unconfirmed |
| WD6 | 5 (entity) | bb | 21:38–21:53 | pass | nothing blocks control with the circuit set up: []; both call: circuit 2 heats (10 s): {'circuit': 'second', 'phase': 'heating', 'target': 32.0, 'read_back': 32.0, 'fault': None} |
| WE1 | 7 (entity) | bc | 23:40–00:22 | pass | known as its lowest water after 610 s, by one test at [47.0]: 45.0; the journal tells it once: ['lowest_water_found']; its repair: {'value': '45 °C'} |
| WE2 | 5 (entity) | bb | 00:07–00:30 | pass | stepped aside after 270 s: ['outside_change']; after one test: [52.0]; the hand-back last: [('setpoint', 52.0), ('setpoint', 20.0), ('ch', True), ('setpoint', 0.0)]; the journal: ['probe_not_followed'] |
| WE3 | 8 (stand-alone) | bb | 22:23–23:18 | pass | 0 number 1: the water written again after 10 s, read back 39.9, control heating, the alarm of another controller off |
| X1 | 2 (gateway) | aw | 01:09–01:16 | pass | control holds the boiler before; the gateway's file broken, 'max_c: 90' added: broken; the repair issue names the file and its problem: {'file': 'otgw.yaml', 'problem': "not a valid option at 'behaviour.setpoint.max_c'"} |
| Y1 | 2 (gateway) | aw | 01:03–01:07 | pass | no cap warning left from an earlier run before the start: None; the flue-gas sensor's state written: 201; the entry runs again (0 s); migrated to minor 35: 35; the options as the migrations leave them: yes |
| Y1 | 4 (gateway) | ax | 10:17–10:21 | pass | no cap warning left from an earlier run before the start: None; the flue-gas sensor's state written: 201; the entry runs again (0 s); migrated to minor 36: 36; the options as the migrations leave them: yes |
| Y2 | 2 (gateway) | aw | 01:07–01:09 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); migrated to minor 35: 35; the options as the migrations leave them: yes |
| Y2 | 4 (gateway) | ax | 10:21–10:23 | pass | the flue-gas sensor's state written: 201; the entry runs again (0 s); migrated to minor 36: 36; the options as the migrations leave them: yes |
| Z1 | 7 (stand-alone) | aw | 22:44–22:48 | pass | no request at the start, a press taken: …; the button made the request at once: None, …, the sensor on; a second press refused: call_service: …; the automation raised the setpoint to 56.0 °C, the request still on |
| Z2 | 7 (stand-alone) | aw | 22:48–22:55 | pass | no request at the start, a press taken: …; an old automation's call with the entry's ID refused, nothing asked: call_service: …; the action made the request at once: None, …, the sensor on |
| Z3 | 7 (stand-alone) | aw | 22:55–22:57 | pass | no request at the start, a press taken: …; the button made the request at once: None, …, the sensor on; the automation raised the setpoint to 56.0 °C, the charge held, the request on |
| Z4 | 7 (stand-alone) | aw | 22:57–23:00 | pass | no request at the start, a press taken: …; the button made the request at once: None, …, the sensor on; the automation raised the setpoint to 56.0 °C, the charge held, the request on |
| Z5 | 7 (stand-alone) | aw | 23:00–23:03 | pass | the setpoint at the old run's raise, 56.0 °C, confirmed; the start put 50.0 °C back, confirmed; the old run's raise, then one write back and no more: [(1798153298.2, 56.0), (1798153298.2, 50.0)] |
| Z6 | 7 (stand-alone) | aw | 23:03–23:09 | pass | the setpoint at the old run's raise, 56.0 °C, confirmed; the start wrote 50.0 °C back; the repair names the value to set by hand: heat_now_return_owed_…, … |
| Z7 | 8 (stand-alone) | av | 17:38–17:48 | **fail** | the count stood at 2 from earlier days, so 0 to 2 read as a gateway's reset, as designed: L71 |
| Z7 | 7 (stand-alone) | aw | 22:03–22:07 | pass | a true 0 read as 0 from the gateway (#301): 0, 0, ok, ok; 2 failed starts and a flame loss: no alarm: {'state': 'off', 'level': None, 'basis': 'last_day', 'value': 2.0} |
| Z7 | 5 (stand-alone) | az | 18:58–19:02 | pass | a true 0 read as 0 from the gateway (#301): 0, 0, ok, ok; 2 failed starts and a flame loss: no alarm: {'state': 'off', 'level': None, 'basis': 'last_day', 'value': 2.0} |
| Z8 | 8 (stand-alone) | ay | 18:50–18:50 | pass | nothing on before: {'state': 'off', 'level': None, 'basis': 'last_day', 'value': 0.0}; rises on 2 of the last 7 days: the warning: {'state': 'on', 'level': 'warning', 'basis': 'week', 'value': 2.0} |

## 5. Not covered here

- **A real device.** Whether EMS-ESP's module or an ESPHome boiler takes the second circuit's
  setpoint, and how long it holds it, needs a boiler with one. Everything above is played.
- Q1, Q5, Q6 and E4: the comfort correction is not offered in this version. E3, V1 and R6: they
  tested parts the plugin no longer has; V3 and R18 test VT's delay today.
- The starts criterion over several days was left out on the owner's word: W32 changes the water's
  temperature, VT still decides when the boiler starts. E6 and L1 ran.
- 6 ran no scenario.
- The scenarios section 2 names ran on code av only. Code aw changes no file that decides what is
  written to the boiler. Codes ax and ay change what follows a step aside: D3 to D6, Y1 and Y2 ran
  again on ax, D3 and D4 on ay, the others did not.
- **Codes bb and bc: a choice, on the owner's word.** Run: B1, WC1 to WC6, WD1 to WD6 and WE1 to
  WE3, each on one of the two commits as 4.2 shows, P2 on bc and the undo of a reset on bc. The rest
  of the pack was not repeated on them. WC3, WD1 and WD4 were first stopped by hand on bb without a
  result, then run in full.
- **Codes bd, be and bf: a choice, on the owner's word.** 4.2 shows which scenarios ran on which.
  MV8 ran on be only; WD4, E7, C6 and DB1 on bd only.
- W60's second part: the boiler's water held after three minutes where the mixed water's sensor is
  lost and the valve still reports open. In MV5 the valve closes; no scenario brings this about
  (L79). Automated tests only, as for a safety close whose write failed and that goes out later.
- W58 where the valve cannot follow the rise (hot water being made, a failed write, the boiler's
  water already too warm): MV3 shows the rise at once only. Automated tests only.
- W55's reason, a burner that goes out half a minute after it lights: the simulated boiler has no
  fixed power at its start, so its water does not leap.
- W54 was not run here: automated tests only.
- VT's issue 2322, a room whose valve VT regulates: the simulator has no such room. Automated tests
  only.
- The undo of a reset ran on simulated days, for the heat loss only, not for the heating threshold.
- Documented limits, not tested: a boiler that itself holds warmer water after an earlier step
  aside reads as another controller; a restart between off and on forgets the step aside.

## 6. Findings

| # | Item | Weight | Follow-up |
|---|---|---|---|
| O12 | With only the boiler-mixed circuit calling and circuit 1 off, the page and the dashboard said that no call sets the boiler's water and that it waits, and showed the main curve's 40 °C, while the boiler heated that circuit at 32 °C. New in W32; the heating itself was right | medium, the words | fixed in 33c0bf1a, seen fixed (4.1) |
| O13 | Failed starts counted twice: after a reset of the boiler's count and then one of the gateway, the count read back was added again (3 shown as 5). It can raise the unstable-ignition alarm falsely; it takes both resets within a day. 0.2.8 has it too | medium, an alarm | fixed in 33c0bf1a, seen fixed (4.1) |
| O14 | The history copied at a reload keeps whole seconds, so a burn of 0.1 s is lost (B1's first run, 4). The simulator's restart made that burn. 0.2.8 has it too | low | fixed in cf9de06c, seen fixed: B1 passed on 4, the same days and burns after the reload |
| O15 | "Return by itself" can wait without end: with an OpenTherm wall thermostat on the gateway and "Thermostat's own water setpoint" not set, the quiet hour takes only 0 or the thermostat's request from before control. A program that changes that request, as at night, breaks the hour until the old request comes back. The option is off by default. 0.2.8 has the same code | medium, for those who use the option | the option is removed in 31e4058c |
| O16 | A failed start that brings the count exactly back to its value before the boiler's own reset (1, 0, 1) is not counted: it reads as the gateway's moment of 0. By design in `_rises` | low, a known limit | none asked |
| O17 | Control restored after a step aside, by the button or by off and on, while the other controller still holds its value: no step aside, against the guide's words. Control showed "heating" while the other's 62 °C stood; only "write ignored" told of it. 0.2.8 has the same rule for a value that stands at the start (not run there) | medium | fixed in b245b78f, seen fixed (4.1) |
| O18 | A mixing valve that takes a position could be left open though its water was too hot: the safety close, 0 %, was written only where the plugin's own last command was above 0 %, whatever the valve showed. MV4 on code be: 0 % written at 19:44:59, the valve then opened by the runner, the alarm "valve closed" at 19:47:09 and no write until control went off at 20:00:15. The second stage still capped the boiler after three minutes. 0.2.8 has the same rule | medium, a floor's protection | fixed in 7052bb67, seen fixed: MV4 with a sound valve and with a stuck one |
| L71 | Z7 failed where the count already stood at 2 | low, the runner | fixed in 33c0bf1a; passed on 7 from a count of 0; passed from a count of 2, which the fix is for, on 5 on code az. For that the simulator's count was raised to 2, then the recorder's database and the plugin's own stores were set aside, so no rise stood in the last day |
| L72 | B7 saved while VT's boiler was off between two cycles | low, the runner | fixed in 33c0bf1a, passed |
| L73 | D4 fails when its hour holds 06:00 or 22:00 UTC, the simulated thermostat's program | low, the runner | D4 rewritten in 31e4058c without that condition; passed on codes ax and ay, outside those hours |
| L74 | The pack has no scenario for: two circuits fed straight, the circuit the boiler mixes, a thermostatic valve with its excess, floor rooms' own water on a shared circuit, a boiler with its own lowest water, an update from 0.2.8, short zeros on a gateway without a thermostat. The simulator has these layouts in its code, but neither its settings nor a service switches them on | medium, the pack | scenarios WC1 to WC6, WD1 to WD6 and WE1 to WE3 in cf9de06c; all fifteen passed, each at its first full run |
| L75 | `scripts/deploy_test.sh` cannot be told another branch or commit than `qas`'s newest, so a branch under test needs a changed copy, and one that moves on during a run cannot be deployed again | low, the tools | fixed in cf9de06c; codes bb and bc were deployed with it |
| L76 | The pack has no scenario for: the button with a relay, the button refused while something else blocks, a value the other controller holds through the restore, a first start on such a value | medium, the pack | D9, D10, R20 and V12 in 77b993d1; all passed, D9 and D10 on both kinds of gateway |
| L77 | R4 needs the relay's one rewrite of the day unspent and does not say so: run twice within a day it fails | low, the runner | fixed in 77b993d1; passed twice on 3 within the hour |
| L78 | MV4 passed over O18: any 0 % written since it began to open the valve counted as the safety close, also one of the control loop's before the alarm | medium, the pack | fixed in 7052bb67: only a 0 % from the alarm on counts, and a sound valve is tried too; passed |
| L79 | The pack has no scenario for a lost mixed water sensor with a valve that goes on reporting open, where the boiler's water is held after three minutes (W60) | low, the pack | open |
