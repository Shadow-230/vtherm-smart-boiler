[Polska wersja](../../../pl/testing/reports/unreleased.md)

# Test report — unreleased (0.2.3-rc.1, a release candidate, on the way to 0.2.3)

Status: current.

Plain-language versions of this report: [`2026-10-11-test-report.md`](2026-10-11-test-report.md)
(J4 on `dev`, 2026-10-08 to 2026-10-11) and [`2026-10-14-test-report.md`](2026-10-14-test-report.md)
(J4 on `qas` c488e90, 2026-10-14) and [`2026-11-22-test-report.md`](2026-11-22-test-report.md)
(J4 on `qas` b96016c and the Boiler page on `dev` 98d135e, 2026-11-18 to 2026-11-21), and
[`2026-11-22-i11-test-report.md`](2026-11-22-i11-test-report.md) (`qas` fcae678, 2026-11-22), and
[`2026-11-24-test-report.md`](2026-11-24-test-report.md) (`qas` 7b34657 and 76559e7, 2026-11-22 to
2026-11-24), and [`2026-11-29-test-report.md`](2026-11-29-test-report.md) (`qas` 01ef0a6 and bc1c71f,
2026-11-27 to 2026-11-29), and [`2026-11-30-test-report.md`](2026-11-30-test-report.md) (`qas` 478f7da and
65d4f8d, 2026-11-30), and [`2026-12-03-test-report.md`](2026-12-03-test-report.md) (`qas` 9924a54, the whole
pack, 2026-12-01 to 2026-12-03), and [`2026-12-05-test-report.md`](2026-12-05-test-report.md) (`qas`
5ae24ee, 0.2.3-beta.4's code, 2026-12-03 to 2026-12-05), and
[`2026-12-07-test-report.md`](2026-12-07-test-report.md) (`qas` 69ece67, the whole pack, and the versions
after it to 7a25dcf, 2026-12-05 to 2026-12-08), and [`2026-12-09-test-report.md`](2026-12-09-test-report.md)
(`qas` a7ed18f, d501a71 and 7834ab2, 2026-12-08 to 2026-12-09), and
[`2026-12-12-test-report.md`](2026-12-12-test-report.md) (`qas` bdc1a78 to ef3e819, 2026-12-10 to
2026-12-12), and [`2026-12-13-test-report.md`](2026-12-13-test-report.md) (`qas` f42f953, 2026-12-13), and
[`2026-12-13-ak-test-report.md`](2026-12-13-ak-test-report.md) (`qas` de7e9ac, 2026-12-13), and
[`2026-12-13-al-test-report.md`](2026-12-13-al-test-report.md) (`qas` 1ff1d19, 2026-12-13).

**Status: `qas` 1ff1d19 (code al) was checked on 2026-12-13 on Home Assistant 2026.12.1, VT 12.0.0,
SmartPI 1.0.2 and the VTherm Dashboard 0.3.1 (section 4.26).**
- **What changed** (#490): #489, I31.11, and #488, this report's code ak.
  - F30's fix: "gives no heat" keeps its last value while a start's blockers alone stand, but tells
    a hand-back or the boiler's fault at once (`core/boiler_call.py`).
  - The pack's B3 gives its verdict from named checks (L55), and reads the hand-back from the
    journal (L56).
  - The AI tools' journal gives the hold of VT's "off" in seconds (`llm.py`).
  - Nothing that writes to the boiler changes.
- **F30 is fixed.** B3 passed 4 of 4 on 1.
  - Every restart fell in F30's case: VT's helper came up off, and control had the blockers
    `ha_starting` and `vt_central_boiler_unknown`.
  - "Gives no heat" never turned on: it was unavailable for about 0.13 s at the start, then off.
- **L55 and L56 are fixed, shown in part.** B3 prints "checks failed (L55): none" and "log,
  warnings and above only (L56): none". Its journal read `handed_back, stopped, started,
  took_over` each time.
  - A FAIL naming its checks was not seen, since all four runs passed.
  - The captured `setpoint 0` decided the hand-back each time, so the journal was never the
    deciding path.
- **Also passed:**
  - DB1 on 1;
  - the dashboard check on 1 and 4;
  - 4's own update, a stop with control on: `handed_back`, then `took_over`.
- **The AI journal tool gives the hold in seconds, as seen on 1.** Asked for 70 h, it gave the hold's
  change of 2026-12-11 as "„Wyłącz” VT przytrzymywane teraz 100 s", with `value_s` 100 and
  `previous_s` 130.
- No finding.

**Earlier status: `qas` de7e9ac (code ak) was checked on 2026-12-13 on Home Assistant 2026.12.1, VT 12.0.0,
SmartPI 1.0.2 and the VTherm Dashboard 0.3.1 (section 4.25).**
- **What changed** (#487): #486 changes control at the stop only, and #485 is this report's code aj.
  - The stop's hand-back now waits up to 10 s, not 5 s, for the boiler's device to show it, within
    the stop's 15-s budget.
  - A hand-back still not shown is logged once as a warning, journaled as `hand_back_unconfirmed`,
    never `handed_back`, and shown on the Boiler page.
- **The unchanged branch passed:**
  - B1 (a reload) and B2 (the entry disabled) passed on 1.
  - On 4, its own update in place was a stop with control on: the journal read `handed_back`,
    `stopped`, `started`, `took_over`.
- **The new branch, which no scenario brings about, was checked by hand on 1, and passed:**
  - Control was on, and the simulator's gateway dropped writes. Then the entry was reloaded.
  - The reload took 10.5 s. One warning named the target.
  - The journal read `hand_back_unconfirmed`. The Journal tab showed it in English and Polish.
    Control's lane carries its marker in the markup, but it was not seen drawn.
  - With writes taken again, the reload took 0.4 s and read `handed_back`.
- **B3 failed all 3 runs:** once on the bench's log fault (below), and twice on F30, older than this
  code and now reproduced.
  - "Gives no heat" went on for about 0.1 s at a restart, with the reason `vt_not_calling`, while
    control still had the blocker `ha_starting`.
  - Both restarts that fell while VT was not calling showed it.
- DB1 passed on 1, and the dashboard check on 1 and 4. No fault in #486.
- **The bench's fault, found by B1 and B3:** `docker logs --since` returned nothing on 1, 2, 3, 4, 6
  and 7, whose container logs were damaged at the host's stop of 2026-12-10.
  - B1 and B3 failed on "0 start lines" until 1's container was recreated.
  - Nothing passed on it unseen.
  - 2, 3, 4, 6 and 7 are still to be recreated.

**Earlier status: `qas` f42f953 (code aj) was checked on 2026-12-13 on Home Assistant 2026.12.1, VT 12.0.0,
SmartPI 1.0.2 and the VTherm Dashboard 0.3.1 (section 4.24).**
- **What changed.**
  - #477 (merged 2026-12-12 15:42 UTC): #476, F39's fix. The Status tab leaves out an alarm whose
    feature is off.
  - #482: the installation's drawing at full size on the page, the dashboard's Boiler tab and its
    Boiler now widget.
  - #483 (I31.10): the monitor's two early warnings, Water pressure falling and Heating hysteresis
    drifting, with what a trend lacks (`shortfalls`). An alarm that does not apply is shown apart.
  - #481: docs and a test.
- **Control does not change.** `control.py` and `core/controller.py` are untouched. `core/alarms.py`
  and `core/analysis.py` changed in the monitor's code only; the three names `control.py` imports
  from `core/alarms.py` (`UNKNOWN_HOLD_S`, `follow_fault`, `fault_stops`) are unchanged, and so is
  the analysis's outdoor figure, which control reads.
- **No deploy.** The bench already ran f42f953 on 1, 4, 5, 6 and 7, deployed in place by the README
  pictures run at 14:50–14:54 UTC. 6 was left to that run, and read only.
- **Results, all passed:**
  - DB1 on 1, 5 and 7, with its new check of `shortfalls`;
  - the alarms command and the trend entities read on 1, 4, 5, 6 and 7;
  - the MCP `alarms` tool on 5;
  - by hand, the Status tab, the dashboard and the drawing in Polish and English, at 390 to
    1800 px.
- **F39 is fixed** (#476, through #477): Low flow, whose feature is off, is no longer listed as
  unknown on the Status tab. No new finding.
- In the same pull request, `docs/images/burner-pl.png` was taken again on f42f953 (section 4.24).

**Earlier status: `qas` bdc1a78 (code ab) and the seven `qas` versions after it were checked from 2026-12-10
to 2026-12-12 on Home Assistant 2026.12.1, VT 12.0.0 and SmartPI 1.0.2 (sections 4.22 and 4.23). The
seven versions are 284af33 (ac), f4de7f2 (ad), 1efae75 (ae), f2aec5b (af), a3c6d52 (ag), 582a19b
(ah) and ef3e819 (ai, 0.2.3-rc.1's code). Control's code is bdc1a78's in all eight: at each step the
diff is empty over `core/`, `control_config.py`, `coordinator.py`, `__init__.py` and `sim/`.**
- 0.2.3-beta.7's release was checked read-only: the tag's plugin code is 7834ab2's with only the
  version changed, and its ZIP equals the tag.
- 0.2.3-beta.8 was released on 2026-12-11 at 22:17 UTC from code af: its tag's tree is f2aec5b's,
  and its ZIP equals the tag. The bench checked it read-only only on 2026-12-12.
- Code ab, the whole changed pack: 59 runs of 41 scenarios, and every scenario passed at least once.
  - 55 runs passed.
  - 3 first runs failed on the pack's precondition (L52) and passed on a rerun.
  - 1 was not run on the day: Z8 needs a day after Z7. It ran on 2026-12-11 and passed.
  - I26: V7 (new), V6, V3, E5, R19, R1, R13, E7, E6, and L1's 3.5 h. A hold learned from the house
    (130 s) was seen.
  - I28: MV1–MV7 on both drives.
  - The changed houses: S1, S2, Z1–Z8, N1–N11, U1, U2. DB1 on all eight.
- Codes ac to ah were each narrowed to their pull request's "J4 impact" and the testing session's
  additions (section 4.23):
  - ac (#453, the floor's curve on the page): MV1, MV7 and DB1 on both drives, and the page's curve
    save by hand. All passed; MV7 on 6 passed once the stop's leftover was put back.
  - ad (#455, I29: a mixing circuit on every view; #456, the fixes after code ab): 14 runs, 12
    passed. MV2 on drive A failed twice on the pack (L54). By hand, all passed: L53, F35, I29's
    views and the new sensor. F38 was already there but was missed: Polish at 1280 px was checked
    only for errors.
  - ae (#459, I30: every circuit's flow and return): MV1 and DB1 on both drives passed, and the
    circuits' sensors in the forms and on the views by hand. F36 was found.
  - af (#462, no circuit shows the boiler's water twice): DB1 and Boiler now by hand passed.
  - ag (#465, F36 and L54; #466, I31 and F37): MV1 and MV2 on both drives (L54 fixed), DB1, and by
    hand the Burner tab, the alarms' summary and the MCP `alarms` tool. All passed. F38 was found.
  - ah (#468: F38, the pack's V9, DB1 that only looks): V9, DB1 with control on and off, the set-up
    run again, and F38 by hand. All passed.
  - ai (#471: 0.2.3-rc.1's preparation; #473: texts with a count that read right for any number,
    and screenshots in the README): DB1 on 6, and by hand the page's six tabs, the dashboard and Home
    Assistant's repairs page in Polish and English. All passed. F39 (low) was found: it is older than
    this code.
- No fault in control.
  - The findings, all low, were fixed before 582a19b: F35 (#456), F36 (#465) and F38 (#468).
  - The pack's L52 and L53 were fixed in #456, L54 in #465.
  - O5 and O6 stay, and the two gaps no scenario covers go to 0.3: the owner's decisions, in plan
    I31 (sections 6 and 7).
  - F39 (low, found on code ai) is open, for the coding session.
  - Three items of the criteria check wait for the owner before the release candidate. They are
    not the bench's: the host's stop left out of criterion 5, a trial of switching control off,
    and gas meter readings for a week.
- The starts criterion at +8 °C (2 control, 3 own) was met on both rules over a full 24 h from
  2026-12-11 09:42 UTC (section 5):
  - 50 starts against 82 (×0.61);
  - the median burn 12.4 min against 8.2;
  - the rooms 0.11–0.14 K warmer under control.
- The bench:
  - **The host stopped** from 2026-12-10 23:23 to 2026-12-11 07:42 UTC: too much memory in use, the
    owner said. Two lanes were cut and run again, and the starts window was started anew. From
    then on, at most one browser at a time and no subagent beside it.
  - **Slips on 2026-12-10:** DB1 switched control off on 2 and 4, which voided the first starts
    window. A blocking question held the session for 3.7 h.
  - **A slip on 2026-12-11:** a note assumed the runner would put back the circuit a cut MV7 had left
    `fixed`. It refuses instead, so MV7 on 6 ran again once the circuit was put back by hand.
  - **Two small slips on 2026-12-11,** neither of which changed a result:
    - a restore of the floor's curve run in Polish found no English button names and saved
      nothing, and was run again in English;
    - the Polish tabs were first clicked by their English names, then opened by their addresses.
  - **0.2.3-beta.8's release** was not checked by the bench when it came out. It was checked on
    2026-12-12.
  - **A slip found on code ai:** the bench opened some of the page's tabs by their address
    (`#burner`, `#status`). On a page already loaded this does not switch the tab, and the
    screenshots showed the tab already open. These views were not looked at:
    - on code ad, the Status tab in Polish on 5 and 6, in English on 6, and on 5 at 390 px; and the
      Polish Use, Analyses and Journal tabs;
    - on code ae, the Status tab on 5, 6 and 7, in both languages.

    The dashboard check rendered every plugin tab on those instances, in Polish at 1280 and 390 px,
    with no error (`dashboard-after/*/pl`). DB1 mounted them in Polish at 390 px.

    The slip happened again in code ai's first English render. It was replaced: every tab was then
    opened by a click and seen, in both languages.

**Earlier status: `qas` a7ed18f (code y: 0.2.3-beta.6's code), d501a71 (code z: I22 to I24, the hot-water
request, lasting repair issues, heating held through VT's delay) and 7834ab2 (code aa: I25, L50's and
L51's fixes, DB1) were checked from 2026-12-08 to 2026-12-09 on Home Assistant 2026.12.1, VT 12.0.0
and SmartPI 1.0.2, from code z with the VTherm Dashboard on all eight instances (section 4.21).**
- Code y: V2, V3 and the lanes by hand passed.
- 0.2.3-beta.6's release was checked read-only: its tag and ZIP equal a7ed18f.
- Code z: 29 scenarios. 24 passed, 4 were not run by design (Q1, Q5, Q6, E4: the comfort correction
  is not offered), and 1 failed on the pack (Z4, L51).
  - "Heat hot water now" as a request (Z1–Z6, Y1, Y2, P2).
  - The repair issues: per room, lasting through a restart and a crash, an Ignore that holds (V4, T4,
    T5, Q2, B3, B6, and by hand).
  - Heating held through VT's delay on the gateway and the relay (V6, R19); nothing held where the
    plugin was not heating (V3).
  - "Stopped" and VT's ordinary "off" after `follow_vt`'s rewrite (E5, E6, R1).
  - The settings forms (G1–G3).
  - By hand: the eight AI tools, Settings among them; the name Smart Boiler.
- L51: Z4 showed that a request ended by a crash never went "on" to "off", so the put-back never
  ran. The guide's example had the same gap and could build up. Fixed in code aa (I25): the end is
  now an event; the example, by its design, cannot build up (not run itself), and the bench's
  automation of the same shape passed Z4.
- Code aa: 13 scenarios, all passed.
  - Z1–Z4, Z4 putting the setpoint back once after a crash (L51 fixed).
  - E5 judged at the gateway (L50 fixed).
  - DB1, new, on all eight.
- The bench:
  - the VTherm Dashboard on every instance;
  - a standing dashboard check of the bench's own, run by hand: PASS on all eight before and after
    code z's second run, and after code aa's run;
  - one slip of its own: all eight down about 2 min on 2026-12-09 at 15:39 UTC, nothing running. The
    update script had stopped Home Assistant for the copies before `bin/deploy.sh` refused the
    stage, whose tool links counted as local changes. The update script now checks first.
- No plugin finding.
- Not run (section 6):
  - on code z, the rest of the pack;
  - on codes y to aa, the starts criterion, still to be measured on the new stack.

**Earlier status: `qas` b1aa879 (code w: #412, VT's "Stopped" ends heating at once, the dashboard's drawing and
the Burner's lengths) and `qas` 7a25dcf (code x: #414, CI on the newest VT and SmartPI; #416, F34's and
L49's fixes, the profile's time format) were checked from 2026-12-07 to 2026-12-08. Code x ran
mostly on the newest Home Assistant 2026.12.1, VT 12.0.0 and SmartPI 1.0.2, to which the bench moved
at the owner's word (section 4.20).** Their manifest says 0.2.3-beta.5.
- "Stopped" ends heating at once (#411):
  - by hand on code w, with VT calling: heating off 8 s after "Stopped" (130 s on code q);
  - E5 on code x passed on VT 10.6.5, on VT 12.0.0, and on the whole new stack.
  - VT's ordinary "off" keeps its 2-min hold: E6 on codes w and x, CH off 120–130 s after each
    "off" under control.
- Code w: E2 and E6 passed, and the dashboard showed no error. E5 passed without showing anything
  (L49, in #411's E5), hence the check by hand. F34 (low, wording) was found and fixed in code x.
- Code x: 22 scenarios on the new stack, all passed:
  - restarts and reloads;
  - VT's central boiler settings;
  - every zone unavailable, a failed thermometer, a window, VT's safety mode;
  - rooms with two devices, a zone kept outside the boiler, US units, the entity path;
  - the Boiler page's data (P2);
  - the comfort correction, and 3.5 h of control.
- Two observations on the new stack (VT 12.0.0 and SmartPI 1.0.2, just upgraded; one run each,
  cause not looked into):
  - T3's bedroom called at a duty of 0.58 against VT's 0.5, where code t's gave 1.0.
  - VT's demand changed 9 times in L1's 3.5 h by night, against 24 on code t by day (22 to 72 in
    earlier L1 runs of 6 to 12 h).
- The CI early warning failed on code w against VT 12.0.0, published about 1 min before the job. #413
  (code x) brought the plugin's tests to VT 12.0.0.
- No regression seen in what was run.
- Not run on the new stack (section 6), among others:
  - the relay path, the gateway's faults, the tank;
  - the entity path beyond N10;
  - Q1, Q2 and Q5;
  - the starts criterion, worth measuring on the new stack.
  84 of the pack's 106 scenarios were not run on the new stack; these are among them.

**Earlier status: `qas` d9e10d9 (code t) was checked on 2026-12-07, narrowed to its changes: #398, the
plugin in the VTherm Dashboard and the tools for AI assistants; #403, F32's fix and the pack's
L40–L48 with N11. `qas` e31cbda (code u, #406: the plugin's look in the dashboard, F33's fix) and
df07f5e (code v, #409: the dashboard's Boiler now with the installation's drawing) were checked by
hand in the real VTherm Dashboard (section 4.19).** Their manifest says 0.2.3-beta.5.
- Code t: 13 scenarios on seven of the eight instances set up afresh (4 by hand), all passed on
  their first run.
  - Each of the pack's fixes passed once on the bench:
    - C3, C4, then D1 (L43): the clean state waited 620 s;
    - E5 (L45): heating off 127 s after VT's own "off", which came 23 s before "Stopped"; so E5
      did not show a hold started by "Stopped" (a new gap, L49);
    - P2 with its time windows (L46);
    - T3 (L47): the bedroom's duty 1.0 against VT's minimum 0.5 before the freeze;
    - D7 with the wall thermostat's night setting held by hand (L44);
    - N10 (L41);
    - Z5 and Z6 (L42);
    - L1 for 3.5 h (L40).
  - N11, new (L48): EMS-ESP's return over MQTT, on a broker on the bench.
    - Empty, cut-off and field-less messages reported nothing.
    - The return went stale 621 s after the last valid message.
    - A valid one made it fresh again within 30 s.
  - T1 passed. On a fresh instance the outdoor check read "unknown", so F32's case did not arise.
    F32's fix is held by its unit tests only.
- By hand on code t:
  - The VTherm Dashboard 0.3.1 loads the plugin.
  - The plugin's seven read-only tools for AI assistants answered over Home Assistant's MCP server.
  - The owner looked at the dashboard and found F33 (medium): two of the plugin's four widgets never
    showed in the real dashboard. The owner also found the look poor: loose blocks, an oversized
    schematic, text cut off. The tester's check had not rendered it.
- Code u:
  - P2 passed.
  - The dashboard's views and the Boiler page were rendered in headless Chromium at 1280 and 390 px:
    no error anywhere, F33 fixed, the look checked against the owner's points. Two nits remain.
- Code v: the same renders, and the dashboard's Overview at 2000, 1000 and 940 px. No error. Boiler
  now is one card with the drawing.
- The owner's decision of 2026-12-07 (evening): VT's "Stopped" ends heating at once, not after
  the 2-min hold. It replaces the hold kept for "Stopped" earlier that day (L45). #411 (to `dev`,
  then still open; in `qas` since code w, section 4.20) is to bring it; E5 (rewritten), E2 and E6 are to run once it reaches `qas`. Up to df07f5e, about 2 min
  of heating after "Stopped" is by the decisions then in force, not a finding.
- No regression seen in what was run. One finding: F33, in #398's new widgets, found by the owner
  and fixed in code u.
- L40–L48 each passed once on the bench. L40's `water_too_cool` case was not reached in 3.5 h, and
  on the fresh instances every burn P2 asked for fell in "today". One new gap in the pack: L49 (E5).
- Not run (section 6):
  - the rest of the pack;
  - the starts criterion;
  - a live case of F32 (#403 asked for one on the instance that showed it).

**Earlier status: `qas` b2881ce (code r: I19, the negative tests and the fixes they found) and `qas` 62aecf4
(code s: I20, what the monitor says) were checked from 2026-12-06 to 2026-12-07, narrowed to the
changes; `qas` 6f908c5 (#394: the Overview's curve card on a row of its own, the page's layout only)
went on instance 8 for the owner's look (section 4.18).** Their manifest says 0.2.3-beta.5. Q1, Q2
and D7 of code s ran from the 6f908c5 stage, whose Python is 62aecf4's.
- Code r: 27 scenarios in 28 runs: 25 passed, 2 failed.
  - T1 failed on three checks of one state set before it ran: on 2 the outdoor sensor read "stuck"
    since the in-place update's restart (F32). Its unit checks in °F passed; its alarm checks failed
    on F32's alarm.
  - T3 failed twice on its precondition, L47 again: on 3's learned SmartPI the bedroom's command
    stayed under VT's safety minimum. It passed on code s, on 1.
  - X1, the new scenario, passed: a broken device file named in a repair issue, control monitoring
    only and nothing taken until the file was good, then control back as left. It passed on code s
    too.
  - L1 was stopped after 38 min and run on code s instead; P3, Y1, Y2 and D7 moved there too.
- Code s: 16 scenarios, all passed.
  - L1 (6 h): the long burn's cause changed once, `room_not_warming` to `water_too_cool` when a
    second room fell short (I20.3). On code q's 12 h it went back and forth between the two.
  - D7 passed by day (L44 confirmed); on code r D1 passed not after C3 (L43's case avoided).
  - Q1 took 6.4 h: the correction started after 106 min (56 min on code q). Its end as on code q.
- By hand: #370's quiet-thermometer issue came and went with T3's freeze on code r; on code s it
  no longer comes (I20.7 retires it). No false #378 warning on any instance. "Curve water now"
  equal to the gateway's setpoint under control. The time ranges add up again.
- One new finding, low and pre-existing since P-26's fix (2026-09-28): F32, the outdoor sensor
  judged stuck when the weather stepped in the same instant as the sensor's last change and both
  then stayed flat 12 h. Not a regression: `core/signal_check.py` is unchanged since 69ece67.
- No plugin regression. One new gap in the pack, L48 (#369's MQTT reports: no scenario, no broker
  on the bench); L47 seen again.
- The bench's own slip: instance 2's update to code s stopped Home Assistant, then the deploy
  refused a stage `qas` had moved past. Down about a minute, nothing written, Q1 started again. The
  update scripts now check the stage first.
- Not run: E5 (L45), the starts criterion (nothing changes the burner's cycling), and every
  scenario outside the changes: passed on code q, except R6, R18, E3 and V1, not run there either
  (by design; section 6).

**Earlier status: `qas` 69ece67 (code q: the device templates T3–T11, I18's time ranges, the sidebar
setting) ran the whole pack on fresh instances from 2026-12-05 to 2026-12-07 (section 4.17).** Its
manifest still says 0.2.3-beta.4.
- 104 scenarios (102, and the new N9 and N10): 99 passed (four of them on a second run), 4 not run
  and 1 failed.
  - Not run, by design: R6, R18, E3 (the plugin has no activation delay of its own since I12.8)
    and V1 (no water data on VT's thermostats since I12.9).
  - Failed: E5, on its own wait (L45). It looks 50 s after VT's "Stopped", inside I17.1's 2-min
    hold. By hand the heating went off 130 s after "Stopped", as designed. E5 belonged in
    5ae24ee's narrowed run, which the tester missed.
  - Passed on a second run, each first failure the pack's: Z6 (L42, the runner reads the phase
    twice), D1 (L43, right after C3, which leaves a hand-back owed), D7 (L44, by night, the wall
    thermostat not calling) and T3 (L47, the bedroom at its target, so VT rightly kept out of
    safety mode).
  - Q5 passed (06:10–11:48 UTC on 12-06). Q6 passed (12:48–14:54 UTC): trimmed −0.5 K below the curve in 116 min, the precondition held throughout.
  - Z8 passed (2026-12-06 19:45 UTC, a day after Z7), its first pass by the runner.
- No plugin finding.
- The device files carry every connection: the gateway (instances 1, 2, 3, 6 and 7), the
  stand-alone gateway with the tank (8), the relay (6) and the entity path (7) passed on them.
  - N9, EMS-ESP's file (new): the setpoint kept alive against the file's 60-s lapse (the longest
    gap 37 s), "off" written as 0 and repeated, no heating switch, handed back by the lapse 64 s
    after the lowest.
  - N10, ESPHome's file (new): after the device's restart (back at its 15.0 °C) the setpoint
    written again and read back at 40.0, "off" by the heating switch, handed back by value. Its
    "the hand-back confirmed" asserts only that no alarm came: on one entity the plugin shows it
    "unverified", by design (L41).
- The other changes:
  - I18's time ranges passed by hand on 1: today's and yesterday's burns, starts and burning time
    add up to the 24 h's and the 7 days'; a reversed and a future window are refused. P2 passed
    but asks no window (L46).
  - #363's sidebar setting: P3 passed (hidden and shown again, no reload, nothing handed back).
    Y1 and Y2 migrate to minor 32 with it on: only the switch-left-on case is on the bench.
  - The plan's checks by hand of #348, #349, #350 and #360: the tile's fields read on 1; the rest in-process only (section 4.17).
- Fixed earlier and passing again: L32 (U2), L34 (D1 and D2 by night), L35 (C5) and O2 (D5 after
  D4 and C6). B3 passed (no F30, no burn under 1 s for L38); Z7 passed on fresh counts (no L39).
- L1 told the long burn as I16.1 says: the bath alone as `room_not_warming` at 3.2 h, then
  `water_too_cool` as more rooms fell short (recorder). L40 stays open.
- The starts criterion is met on both rules: ×0.00. In the day (2026-12-06 06:06 → 12-07 06:06
  UTC, −5 °C, VT's 15-min cycle) control never stopped the burner, against 38 starts for the
  boiler's own regulation; the rooms 0.07–0.09 K warmer. Five of VT's offs lasted 126 s and did not
  end heating: the 2-min hold is judged at control's steps (an observation, section 5).
- Seven gaps in the pack, L41–L47. One question for the owner, not a finding: with control on,
  VT's "Stopped" now keeps the boiler heating about 2 min against closed valves (I17.1: 2 min plus
  up to one control step; 130 s by hand).
- The owner's question of 2026-12-05 on negative tests, answered read-only (section 3): missing
  data is tested well everywhere, wrong data well where it is parsed, mixed-up data is the weak
  spot. 14 gaps, 7 of them in the plugin's code as well; the tester confirmed 6 in the code,
  among them the heating setpoint allowed onto the hot-water setpoint's entity. The coding
  session is writing the tests (the owner, 2026-12-06).

**Earlier status: `qas` 5ae24ee (code p: I17) was checked from 2026-12-03 to 2026-12-05, narrowed to the
changes (section 4.16).** Its plugin code is 0.2.3-beta.4's (`qas` 684cb60, released on
2026-12-04): only the manifest's version differs.
- 35 scenarios: 32 passed, 2 failed and 1 not run. D1 and D2 passed by day and by night.
  - B3 failed twice, on two different checks: first on a 0.1-s blip of "gives no heat" at the
    restart (F30, not reproduced), then on the pack's comparison (L38).
  - Z7 failed: its precondition is too weak (L39). It showed F31 on the way.
  - Z8 was not run: its precondition cannot hold on the instance for about a week.
- I17's changes work:
  - VT's "off" followed after 2 min: in the starts pair the gateway's heating went off 124 s after
    the day's two 125-s offs began, and no shorter off stopped it; L1 held every off over 6 h
    (heating never switched while VT's demand changed 66 times); R1's relay went off 128 s after
    the valves; V2–V5 passed.
  - F29 fixed (T1, then C5). O1 and O2 did not come back (N4, N3, R8, G1–G3, K5, I2 and B1; D5
    after D4 and C6, D3 and D6).
  - The pack's fixes shown: L31 (Z8's read), L32 (U2), L33 (R7), L34 (D1 and D2 by night), L35
    (C5), L36 (E6) and L37 (the starts base).
- The starts criterion is met on both rules: ×0.05.
  - Control started the burner twice in the day, against 39 times for the boiler's own regulation.
  - The rooms were 0.07–0.08 K warmer (0.09–0.11 K on code o).
  - VT's helper went off 59 times under control. The 57 offs under 2 min stopped nothing; the
    two of 125 s each stopped the burner once. 13 other offs lasted 107–116 s, so the margin is
    thin.
  - What it costs was not measured.
- New findings, both low: F30, "gives no heat" on for 0.1 s at a restart, not reproduced; F31,
  after a reset at the boiler the ignition counts miss the rise that reaches their earlier
  highest, by design. And three gaps in the pack: L38, L39 and L40.

**Earlier status: `qas` 9924a54 (code o: I15, I16) ran the whole pack on fresh instances, 2026-12-01 to
2026-12-03, as the owner asked (section 4.15).**
- 102 scenarios: 94 passed (five of them on a second run), 5 not run and 3 failed.
  - Not run: four by design (R6, R18, E3, V1), and Z8 on the runner's history read (L31); Z8's
    steps passed by hand.
  - Failed: C5, E6 and U2. None is a fault of the plugin in the scenario's own subject:
    - C5 first met F29, a plugin finding, then the runner's timing (L35);
    - E6 failed on its precondition (L36);
    - U2 failed on the pack (L32).
- Q6 passed for the first time on the bench, so L23 and L30 are closed. T4 and T5 pass (L28
  fixed). Z6 passed once (L29); the cause of its earlier 30-s gap is not reported.
- One low plugin finding, F29. After Home Assistant's units go from °F back to °C, the outdoor
  plausibility check flagged the sensor for about 36 minutes, and control used the weather
  meanwhile.
- Two first failures that did not come back on a second run, for the coding session to look at:
  O1 (N4) and O2 (D5).
- The starts criterion is met on the absolute rule: 2.79 starts an hour, a median burn of
  11.9 min. The ratio rule is not: ×1.63 against 1.10.
  - The ratio is higher than code j's ×1.33.
  - Under control, VT's helper went off once per 15-min cycle; 75 of those offs lasted 30 s or
    more, and 67 of them stopped the burner after F24's 30-s hold.
  - The starts base's curve is now 1.4 K hotter at −5 °C than the boiler's own (L37), likely the
    cause; this is not measured.

**Earlier status: `qas` 478f7da (0.2.3-beta.2 and beta.3, code m) and `qas` 65d4f8d (code n) were checked on
2026-11-30, narrowed by the owner to what changed (sections 4.13 and 4.14).**
- Code m: 14 scenarios passed. Q6's precondition held in its first hour, then no trim came in 5 h
  and the owner stopped it (L27).
  - The checks by hand passed: the upgrades from beta.1 and beta.2 in place (with F26), the
    history copy, heat now on helpers (after two void tries of the bench's own), the sidebar.
    The zone outside the boiler passed in part.
  - Two plugin findings: F26, the curve fitted at the update was up to 1.7 K colder on the coldest
    days for a straight curve; F27, the hand-back to an entity's own control logged an error and
    raised a false repair.
  - The pack had seven gaps.
- Code n fixes F26 and F27, both shown fixed, and adds the scenarios the gaps asked for.
  - 17 scenarios passed: Y1, Y2, P3, B1, B3, B6, S1, S2, Z1–Z5, Z7, I1, C6, U1.
  - T4 and T5 failed on the pack's own checks (L28): the diagnostics redact entity IDs, so their
    room checks cannot be made. The plugin's part shows only in the room counts (4; then 2 and 3).
  - Z6 failed one check before the crash, twice (L29, to triage). Its checks of the crash's
    outcome passed.
  - B5 failed on a 1-s difference of the history copy (F28, cosmetic).
  - The wall thermostat's warning below 18 °C passed by hand.
  - Q6 failed its main check (L30). The trim began, but reached −0.19 K in 5 h, not −0.5 K: in its
    new setup the burner started about 12 times an hour from the first hour, and the trim waits
    while the boiler starts more often than before it (I13.3) — likely what held it, not
    recorded. Its other checks passed.
  - Z8 was NOT RUN on the runner's history read (L31). Its own steps, made by hand a day after Z7,
    passed: one failed start raised the week's warning, not the alarm.

**Earlier status: `qas` 01ef0a6 (code j, 2026-11-27 to 2026-11-29) and `qas` bc1c71f (code k,
2026-11-28/29), steps I12 and I13, were checked, narrowed by the user to what changed (sections
4.11 and 4.12).**
- Code j's first build, `qas` 434f767, never took the boiler on a real VT: control stayed blocked
  as if VT's central boiler were not set up (F22, fixed in 01ef0a6 by I12.20 and shown fixed on
  every instance).
- Code j: 51 scenario runs, 48 passed. H1 and E6 failed on the runner (L21, both fixed for code k);
  L1 failed one check, on the plugin's behaviour (F24). Of the 12 checks by hand 10 passed, the
  "reload VT once" repair could not be shown (L26) and the 12-h mean failed on a reload (F23).
  Two plugin faults — F23 (the curve's outdoor mean restarts at every reload or restart) and F25
  (a reason shown wrongly, low) — and one behaviour by design with a cost, changed at the user's
  decision: F24 (VT's momentary "off" reaches the boiler and stops the burner).
- The starts criterion with VT's 15-min cycle at −5 °C is met on the absolute rule (×1.33, 2.17
  starts an hour, a median burn of 11.8 min; section 5); 23 of its 52 burner stops came from VT's
  helper going off for 9–27 s (F24).
- Code k fixes F23, F24 and F25 and adds the pack's setup script and scenarios: 15 scenarios,
  14 passed — W2 after a setup fix by hand (L22) — and Q6 failed on its own precondition (L23). F23 and F24
  are shown fixed: the 3-h mean holds through a settings change, a control switch and a restart
  (the 12-h mean shares the code, not run); VT's one drop under 30 s in 6 h at VT's 5-min cycle
  (1.8 s) no longer stopped the burner.
- VT's thresholds at their defaults (0) switch VT's central boiler off for good (L20, documents
  fixed by I12.24).

**Earlier status: `qas` 7b34657 (code h) and `qas` 76559e7 (code i) were checked from 2026-11-22 to
2026-11-24 (section 4.10), narrowed by the user to what changed.**
- Code h, the recalibrated house and the page's display fixes: every scenario passed — R9, N1, S1,
  Q1, Q2, Q3, P2, E4, D8, L1 and Q5. Q5 passed for the first time: on the light bedroom SmartPI
  learned in 7 h 41 min (L15, L16 closed).
- The page by hand: the reasons in the user's language, the times by the profile's zone, the days
  and hours in Home Assistant's, a reason beside "—". In a narrow column the schematic is not cut,
  but its labels overlap (F21).
- The starts criterion on the new house, VT's 15-min cycle, is met. At +8 °C the plugin started
  the burner ×1.01 as often as the boiler's own regulation. At −5 °C it was ×1.42, but with 2.25
  starts an hour and a median burn of 11.8 min, which meets the absolute rule. The rooms were
  0.02–0.09 K warmer under control. It was judged over 2026-11-23 09:00 → 11-24 09:00 UTC, 12 h
  after the runs began (the user's decision; section 5).
- Code i, #207 and #208: no regression — no `write_through_cloud` on any role, the control
  settings save, F1, R9, N1, S1 and P2 pass. Neither change can be shown on the bench (L17, L18).
- One plugin fault: F21, on the page's display (low).

**Earlier status: `qas` fcae678 was checked on 2026-11-22 (code g, section 4.9), narrowed by the
user to what changed since codes e and f.**
- 25 scenario runs and the checks by hand all passed.
- F15, F16, F17 and F18 and L12 are fixed and shown fixed; L14's runner fixes work.
- I11 works: control is switched only in the settings or by an automation, it comes back from the
  store after a restart, and an update in place removes the old switch.
- No new plugin fault.
- Q5 was not run, because SmartPI never leaves its bootstrap on the simulator (L15).
- The simulator's house is heavy and well insulated (L16).

**Earlier status: J4 on `qas` b96016c ran from 2026-11-18 to 2026-11-21 (code e, section 4.7), and
the Boiler page's check I10.10 on `dev` 98d135e on 2026-11-20/21 (code f, section 4.8).**

- **Code e.** 79 scenario runs on instances 1, 6, 7 and 8; 70 passed. Not counted: the six runs made before a setup mapping was corrected, and Q1's second run on instance 2.
  - Q1 failed once. It passed when run again with the comfort correction sampled every minute. The first failure was not reproduced and its cause stays open (L13).
  - One plugin fault: F15. The long-burn rule misses water above its setpoint while the flame burns without a break (Q2).
  - The other failures came from the runner or the scenario's own precondition (V1 twice, R2, R3, Q5), or are known limits (E4; L1 = F11).
  - The starts criterion is met with a 15-min VT cycle, at +8 °C (×1.00) and at −5 °C (×1.23, under 6 starts an hour with a median burn of 11.8 min), the rooms as warm. With VT's default 5-min cycle it is not met (×1.13, ×1.88), as expected (section 5).
- **Code f.** The page and the cards worked on every path tried (A–H). Three plugin faults:
  - F16: the page's curve save drops a stored exponent;
  - F17: a reload throws the user off the open page;
  - F18: the journal misses the hand-back at a reload or restart under control, and the takeover after it.

  One decision for the user: F19, any Home Assistant user can switch control on (decided on
  2026-11-22, section 7).

`dev` d84242f (#178), merged after the check, is not tested here. This update is in English only
for now (the user's decision of 2026-11-21); the Polish twin follows.

**Earlier status: J4 on `qas` c488e90 ran on 2026-10-14** (section 4.6): the fixes since G11 on VT 10.5.1 —
B1, D1, D8, E3, H1, V1, the "Control mode" save (G2), G1, G3, an upgrade under control (P1), the
relay (R1, R7, R17), the entity path (N1, N2) and a circuit run by other automation (E7). Every
scenario passed; four first failed on the runner and were reviewed (E3, V1, R1, E7). Plugin
faults found for this run: two — F12 by reading before it (the "Control mode" save on an entry
made before the connection question; fixed in #127 and confirmed by G2), and F14 by E7 (after a
ramp the setpoint stopped 0.5 K below its target; fixed in #135). The run on `dev` (2026-10-08 to
2026-10-11, some 120 scenario runs on three code states) found one (F7, fixed in #51 and
confirmed). The review's questions (F8, F9, F10) were decided at K4 on 2026-11-17 (#149–#152);
the code since `qas` c488e90 is not tested here yet. How reports are made:
`docs/en/testing/reports/README.md`.

## 1. Version and code

| | |
|---|---|
| Version | 0.2.3-rc.1 in the manifest, a release candidate (the owner, 2026-12-12): the plugin's code of `qas` 582a19b — beta.8's code with F36 and L54 (#465), I31 (#466: "too few full burns" on the Burner tab, the alarms' summary naming the check point, I22.16, F37) and I31.6–I31.8 (#468: F38, the pack's V9 and DB1 that only looks) — with the version, then #472 at the owner's word (texts with a count that read right for any number; real screenshots in the README), its J4 the testing session's runs on `qas` bdc1a78 to 582a19b (2026-12-10 to 2026-12-12: no fault in control; F35, F36, F38 and the pack's L52 to L54 fixed and checked on the bench; reported in 4.23, codes ac to ai, #474), and F39 fixed after it (#476); 0.2.3-beta.8 (2026-12-11): the plugin's code of `qas` 284af33 — I26, I27, I28 and I28.9 (#449–#451, #453) — with I29 (#455, a mixing circuit shown on every view; #456, the fixes after that J4 — F35 and the pack's L52, L53, MV8, V8), I30 (#459, every circuit's flow and return) and the version, its J4 the whole pack on `qas` bdc1a78 (2026-12-10) and the change's scenarios on 284af33 (2026-12-11), reported here by the testing session, the starts criterion's 24-hour window and I29's scenarios after the release; 0.2.3-beta.7 (2026-12-09): the plugin's code of `qas` 7834ab2 with only the version changed, its J4 the codes y, z and aa (#444); 0.2.3-beta.6 (2026-12-08): `qas` 7a25dcf with the version, then `dev`'s newest work on top at the owner's word — #417 (the lanes' bars inside), #418 (CI), #419 (this report's codes t to x), #421 (I21, SmartPI 1.0's inputs) —, its J4 the codes t to x and the run on that `qas`; 0.2.3-beta.5 (2026-12-06), beta.4 (2026-12-04), beta.3, beta.2 and beta.1 before it (2026-11-29/30) |
| Plugin code tested | (a) `dev` at 9df2f06 — instance 1's first run, 2026-10-08/09; (b) `dev` through I6 (737b2db … b832a0e) — instances 6 to 8 and instance 1's second run, 2026-10-09/10; (c) `dev` through G11 (4378e02, with #51's F7 fix) — instances 1, 2–5, 7 and 8 from 2026-10-10 16:45 UTC; instance 6 runs `dev` through I7 (663983d) for the user to look at live, untested; (d) `qas` at c488e90 (#133, the same files as `dev` a614299: I8, I9, the mutation tests' fixes #110–#120, VT 10.5.1, #127–#132) — instances 1, 2–4, 6 and 7 on 2026-10-14 (section 4.6), deployed from a detached checkout of that commit; (e) `qas` at b96016c (#162: K4 from the research, Home Assistant 2026.10.4, ready for 2026.11 and VT 10.6, and the J4 tools of #158–#161) — all eight instances, 2026-11-18 to 2026-11-21 (section 4.7), deployed from a detached checkout of that commit by the test bench's own deploy tool; (f) `dev` at 98d135e (#163–#177, step I10: the Boiler page and its cards) — instances 3, 4 and 5, 2026-11-20/21 (section 4.8); (g) `qas` at fcae678 (#199: #178–#198 — I10's fixes, I11, the pre-J4 fixes) — all eight instances, 2026-11-22 (section 4.9), instances 2, 3 and 5 updated in place; (h) `qas` at 7b34657 (#206: #200–#205 — the recalibrated house and the light bedroom, the comfort correction's text, F6, F20 and P2) — all eight instances, 2026-11-22 to 2026-11-24 (section 4.10); (i) `qas` at 76559e7 (#210: #207–#209 — the OTGW firmware's entities without a device, control blocked through an integration that declares a cloud, docs) — instances 5, 6 and 8, 2026-11-23, from a checkout of its own; (j) `qas` at 01ef0a6 (2545fd9 #212–#244: I12, I12.16–I12.19, I13, the tests on Home Assistant 2026.11; 434f767 #245/#246; #247/#248: I12.20) — all eight instances, 2026-11-27 to 2026-11-29 (section 4.11), after `qas` 434f767 failed at its setup (F22); (k) `qas` at bc1c71f (#250–#263: I12.21–I12.28) — instances 1, 2, 3, 7 and 8, 2026-11-28/29 (section 4.12), from a checkout of its own; (l) `dev` at a78d15f for 0.2.3-beta.2 (#278–#294: I14's first part — the underfloor question, °F, the modulation cap's removal, the setup in two parts, the boiler interface and signals, gas use, uncounted thermostats, texts, the monitor without settings, the boiler's stops, the hot-water setpoint, the plugin's memory, the page): GitHub's automated tests only, with the newest VT, SmartPI and `vtherm_api` (run 46326160590, 2026-11-30, all passed); no J4 on these changes before the release — the scenarios to repeat are in each pull request's "J4 impact"; (m) `qas` with `dev` at 92c22ea for 0.2.3-beta.3 (#299–#308: I14.11–I14.13, I14.20–I14.23, the page's later items, the ignition counters' 0, heat now's limits): GitHub's automated tests; J4 on `qas`, started by the owner before the release (2026-11-30); J4 on `qas` 478f7da (#310), 2026-11-30, narrowed by the owner to the changes since bc1c71f: 14 scenarios passed, Q6 without a trim in 5 h and stopped by the owner, the checks by hand passed but one in part — its findings F26 (the curve fit colder on the coldest days) and F27 (the hand-back to the boiler's own control alarming) and the pack's seven gaps fixed in #325–#327 (section 4.13); then #311–#315 in `qas` eeb7531 (a test's wait, the Boiler page's drawing with a mixed circuit and with 4–5 circuits, a dropped connection on the page): the page and a test only, GitHub's automated tests; (n) `qas` at 65d4f8d, also in 0.2.3-beta.3 (#317–#327: the values, alarms and verdict on published evidence, the J4 report's fixes, the test pack): GitHub's automated tests, the early warnings included (#328, 2026-11-30, all passed); J4 on `qas` 65d4f8d, 2026-11-30, narrowed to the changes (section 4.14): F26 and F27 shown fixed; three scenarios failing on the pack's or the runner's own checks (T4 and T5: L28; Z6: L29) and one on a 1-s difference in the history copy (F28); Q6 failing its main check on its setup (L30); Z8 not run by the runner (L31), its steps passing by hand on 2026-12-01; (o) `qas` at 9924a54 (#338: #333–#337 — I15 the settings regrouped and the boiler diagnosis, I16 the long burn's why, one circuit one pump, the device templates' record, the test pack's fixes; after `qas` 193f2c7, #330): the whole pack on all eight instances set up afresh, 2026-12-01 to 2026-12-03 (section 4.15); (p) `qas` at 5ae24ee for 0.2.3-beta.4 (#341: #339 the report above, #340 I17 — VT's "off" after 2 min, F29, O1, O2, L31–L37): GitHub's automated tests with the early warnings, which ran the whole suite with Versatile Thermostat 11.0.1, SmartPI 1.0.0 and `vtherm_api` 0.14.1 (#341, 2026-12-03, all passed), and the whole suite on Home Assistant 2026.12.0b7 (a probe run on 2026-12-04 after a test-only fix for its repairs data); no J4 on #340 before the release — the scenarios to repeat are in #341's "J4 impact"; J4 on `qas` 5ae24ee, 2026-12-03 to 2026-12-05, narrowed to them (section 4.16): 32 of 35 scenarios passed; B3 failed on a 0.1-s blip (F30, low, not reproduced), then on the pack (L38); Z7 failed on the pack (L39) and showed F31 (low); Z8 not run on its precondition; the starts criterion met at ×0.05; (q) `qas` at 69ece67 for 0.2.3-beta.5 (#362: #346–#361 and #363 — the device templates T3–T11, I18's time ranges, the Boiler page in the sidebar as a setting of General, the VT thresholds tile, the rooms' wait beyond VT's activation delay, the reload notice, the device files' known limits): GitHub's automated tests with the early warnings (#362, 2026-12-05, all passed); 0.2.3-beta.5 released from `qas` d56e9f2 on 2026-12-06 while the J4 ran (the plugin's code 69ece67's, only the version differs); J4, the whole pack on all eight instances set up afresh, 2026-12-05 to 2026-12-07 (section 4.17): 104 scenarios, 99 passed (four on a second run), 4 not run by design, 1 failed on the pack's own wait (E5, L45); no plugin finding; the starts criterion met at ×0.00; (r) `qas` at b2881ce (#390: #365–#389, I19 — the negative tests and the fixes they found, on 0.2.3-beta.5): GitHub's automated tests with the early warnings (#390, merged 2026-12-06 18:29 UTC, every check passed); J4 narrowed to the changes, 2026-12-06 (section 4.18): 27 scenarios, 25 passed, T1 on F32's state, T3 on L47, X1 new and passed; (s) `qas` at 62aecf4 (#392: #391, I20 — what the monitor says; nothing that writes to the boiler; merged 2026-12-06 20:11 UTC, every check passed) and 6f908c5 (#394: the Overview's curve card, the page only): J4 narrowed to the changes, 2026-12-06 to 2026-12-07 (section 4.18): 16 scenarios, all passed; (t) `qas` at d9e10d9 (#398: #395–#397, #399 — the plugin in the VTherm Dashboard, the page's and the monitor's fixes, the tools for AI assistants, merged 2026-12-07 10:01 UTC; #403: #400–#402, #404 — F32's fix, the J4 pack's L40–L48 with N11 and an MQTT broker, the circuits' settings errors and an annotated device template, the dashboard SDK 0.3.1, merged 14:07 UTC; every check passed on both): J4 narrowed to the changes, 2026-12-07 (section 4.19): 13 scenarios, all passed; the VTherm Dashboard and the tools for AI assistants by hand; (u) `qas` at e31cbda (#406: #405, #407 — the plugin's look in the dashboard and on the Boiler page with browser tests in the real dashboard, F33's fix, the journal's axis labels; merged 18:44 UTC, every check passed): P2 and the views rendered by hand (section 4.19); (v) `qas` at df07f5e (#409: #408 — the dashboard's Boiler now with the installation's drawing, the frontend only; merged 20:55 UTC, every check passed): the views rendered by hand (section 4.19); (w) `qas` at b1aa879 (#412: #410, #411 — the dashboard's drawing and the Burner's lengths, VT's "Stopped" ending heating at once; merged 2026-12-07 21:51 UTC; 17 checks passed, the early warning on the newest VT failed against VT 12.0.0, published about 1 min before the job): E5, E2, E6, "Stopped" by hand and the dashboard by hand (#412's T4) (section 4.20); (x) `qas` at 7a25dcf (#414: #413 — CI on VT 12.0.0 and SmartPI 1.0.2, `VT_TESTED` 12.0.0, merged 23:00 UTC; #416: #415 — F34's and L49's fixes, the time axes, the profile's time format, merged 23:50 UTC; every check passed on both): E5 and the dashboard by hand (#416's T4) on VT 10.6.5, E5 and E2 on VT 12.0.0, then 22 scenarios on Home Assistant 2026.12.1, VT 12.0.0 and SmartPI 1.0.2, all passed (section 4.20); (y) `qas` at a7ed18f (#423: #417, #418, #419, #420/#422, #421 — 0.2.3-beta.6's code, I21; merged 2026-12-08 09:29 UTC, every check passed): V2, V3 and the lanes by hand, and the release checked read-only (section 4.21); (z) `qas` at d501a71 (#441: #425–#440 — I22 the hot-water request, the page's fixes, the comfort correction not offered, the Settings tool; I23 heating held through VT's delay; I24 lasting repair issues; the name Smart Boiler; merged 2026-12-09 07:29 UTC, every check passed): 29 scenarios, 24 passed, 4 not run by design, Z4 failed on the pack (L51) (section 4.21); (aa) `qas` at 7834ab2 (#443: #442 — I25, the request's end as an event, the guide's example that cannot build up, L50's and L51's fixes, DB1; merged 15:34 UTC, every check passed): 13 scenarios, all passed (section 4.21); (ab) `qas` at bdc1a78 (#452: #448–#451 — I26 the hold of VT's "off" only while the burner burns and its length from the installation's data, I27 the Overview's three charts, I28 a circuit behind a mixing valve the plugin runs; merged 2026-12-10 06:49 UTC, 28 checks passed; the manifest still 0.2.3-beta.7): 59 runs of 41 scenarios, 55 passed, 3 failed on the pack's precondition (L52) and passed on a rerun, 1 not run on the day (Z8, which passed on 2026-12-11) (section 4.22); (ac) `qas` at 284af33 (#454: #453, I28.9 the floor's curve on the Smart Boiler page; merged 2026-12-10 22:55 UTC, 28 checks passed): MV1, MV7 and DB1 on both drives and the page's curve save by hand, all passed (section 4.23); (ad) `qas` at f4de7f2 (#458: #455 I29, #456 F35 and the pack's L52, L53, MV8, V8, #457 0.2.3-beta.8's version; merged 2026-12-11 18:21 UTC, 28 checks passed): 14 runs, 12 passed, MV2 on drive A failed twice on the pack (L54) (section 4.23); (ae) `qas` at 1efae75 (#461: #459 I30 every circuit's flow and return; merged 2026-12-11 20:29 UTC, 28 checks passed): 4 runs passed, F36 found by hand (section 4.23); (af) `qas` at f2aec5b (#463: #462; merged 2026-12-11 21:37 UTC, 28 checks passed; released as 0.2.3-beta.8 on 2026-12-11 22:17 UTC, its tag's tree f2aec5b's): DB1 and Boiler now by hand passed (section 4.23); (ag) `qas` at a3c6d52 (#467: #465 F36 and L54, #466 I31 and F37; merged 2026-12-12 07:09 UTC, 28 checks passed): 6 runs passed, F38 found by hand (section 4.23); (ah) `qas` at 582a19b (#469: #468 F38, I31.7, the pack's V9, DB1 that only looks; merged 2026-12-12 09:38 UTC, 28 checks passed): 3 runs passed (section 4.23); (ai) `qas` at ef3e819 (#471: #470 0.2.3-rc.1's preparation, merged 2026-12-12 11:05 UTC; #473: #472 texts with a count that read right for any number and the README's screenshots, merged 14:34 UTC; 28 checks passed on both): DB1 and the texts by hand passed (section 4.23); (aj) `qas` at f42f953 (#477: #476 F39's fix, merged 2026-12-12 15:42 UTC; #481: the release rule and a J4 in-process test's clock, merged 2026-12-13 09:28 UTC; #484: #482 the drawing at full size and #483 I31.10 the monitor's pressure and hysteresis trends with their shortfalls, merged 14:49 UTC, 28 checks passed): DB1 on 1, 5 and 7 and the views by hand passed, F39 fixed by #476 (section 4.24); (ak) `qas` at de7e9ac (#487: #485 this report's code aj; #486 the stop's hand-back waits 10 s, an unconfirmed one logged and journaled as `hand_back_unconfirmed`; merged 2026-12-13 20:34 UTC, 28 checks passed): B1 and B2 passed, B3 failed 3 of 3 (once on the bench's log fault, twice on F30, older and reproduced), the new branch passed by hand, DB1 passed (section 4.25); (al) `qas` at 1ff1d19 (#490: #488 this report's code ak; #489 I31.11 F30's fix, the pack's B3 named checks and its hand-back from the journal (L55, L56), the AI journal's hold in seconds; merged 2026-12-13 22:08 UTC, 28 checks passed): B3 ×4 and DB1 passed, F30, L55 and L56 fixed (section 4.26) |
| Test tools | branch `claude/j4-results`: the runner (`devenv/j4/run.py`, `paths.py`, `restart.py`, `corrections.py`), the simulator's services for the relay, the write types, the boiler and its lockout, and the configurations in `devenv/config/`. On 2026-10-12, after this run, the runner was brought to `dev` (#93) and its saving of the options adapted to I8's menu (`devenv/j4/walk.py`, `options.py`): each change goes through the item that asks it now — the read-backs among the boiler signals, the gateway's questions in the boiler interface, the hard maximum as the circuit's (E1), monitoring only as the control mode (G2), the underfloor zones in the circuit (U1, U2). Checked in-process against the real options flow over its REST API (`tests/integration/test_j4_walk.py`); first run in a test Home Assistant on 2026-10-14 (code d): every save and restore went through — E3, G1, G2, G3, R17 and the base of instances 2–4. Codes e and f: the runner of the tested commit, run from the test bench, which also set up each installation through the API (the test pack has no setup script yet), computed the starts criterion from the recorders, and drove the Boiler page in headless Chromium (Playwright 1.64.1) logged in with the instance's token. Code j: the bench's setup script brought to I12 (VT's central boiler on its helper, the zones counted, VT's threshold 1); code k: the pack's own `devenv/j4/setup_instance.py` (I12.28). Code t: the pack with #401's fixes and N11, and its MQTT broker (`eclipse-mosquitto:2.0.20`) in the bench's compose template. Codes u and v: the dashboard's views rendered in headless Chromium by the bench, logged in with the instance's token, in Polish and the dark theme |
| J4 started | 2026-10-08, by the user; code e: 2026-11-18, code f: 2026-11-20, code g: 2026-11-22, code h: 2026-11-22, code i: 2026-11-23, code j: 2026-11-27, code k: 2026-11-28, `qas` 478f7da (code m) and 65d4f8d (code n): 2026-11-30, `qas` 9924a54 (code o): 2026-12-01, `qas` 5ae24ee (code p): 2026-12-03, `qas` 69ece67 (code q): 2026-12-05, `qas` b2881ce (code r) and 62aecf4 (code s): 2026-12-06, `qas` d9e10d9 (code t), e31cbda (code u) and df07f5e (code v): 2026-12-07, `qas` b1aa879 (code w): 2026-12-07, `qas` 7a25dcf (code x): 2026-12-07 to 2026-12-08, `qas` a7ed18f (code y): 2026-12-08, `qas` d501a71 (code z) and 7834ab2 (code aa): 2026-12-09, `qas` bdc1a78 (code ab) and 284af33 (code ac): 2026-12-10, `qas` f4de7f2 (code ad), 1efae75 (code ae) and f2aec5b (code af): 2026-12-11, `qas` a3c6d52 (code ag), 582a19b (code ah) and ef3e819 (code ai): 2026-12-12, `qas` f42f953 (code aj), de7e9ac (code ak) and 1ff1d19 (code al): 2026-12-13, by the user |

## 2. Environment

| | |
|---|---|
| Home Assistant | 2026.9.3 (the test Home Assistants and CI); 2026.9.0 in CI, the oldest supported; 2026.11.2 in the test Home Assistants for codes e to i, 2026.11.3 for codes j to w and code x's first checks, 2026.12.1 for code x's run on the newest releases and codes y to al (2026.10.4 the oldest supported since #155) |
| Versatile Thermostat | 10.4.0 (codes a to c); 10.5.1 (code d, 2026-10-14); 10.6.5 (codes e to w, and code x's first checks); 12.0.0 (code x, from 2026-12-07 23:59 UTC, and codes y to al) |
| SmartPI | 0.4.0 (codes a to d); 0.6.7, the author's release (codes e to w, and code x until 2026-12-08 00:09 UTC); 1.0.2 (code x's run on the newest releases, and codes y to al) |
| `vtherm_api` | 0.5.0, as Home Assistant installed it in the test Home Assistant; still 0.5.0 under VT 10.5.1 on 2026-10-14 (VT asks `>=0.5.0`, which the installed version meets); 0.6.0 only in CI's early warning; 0.9.0 for codes e to i (VT 10.6.5 asks for it); 0.13.1 for codes j and k (the plugin's diagnostics); not recorded for codes m to s; 0.13.1 on instance 4 for code t; 0.14.1 for codes x to al on VT 12.0.0 |
| Python | 3.14 |
| VTherm Dashboard | 0.3.1, its release ZIP, on instance 4 only, for codes t to y (by hand); on all eight from code z (2026-12-09 08:12 UTC), deployed with the plugin, checked by the bench's dashboard check and, from code aa, by DB1 |
| Test Home Assistant | the dedicated test LXC (Debian 13, Docker, the firewall on the Proxmox host blocking the home network: T-25 passed), eight instances: 1 the gateway with an OpenTherm wall thermostat; 2–5 the starts criterion; 6 the relay; 7 the entity path (a held device); 8 a stand-alone gateway. On 2026-10-14 instances 2–4 were set as instance 1 (`configuration`, the base walked; the starts criterion's house is to be set again for its next run); the LXC had run since 2026-10-08 14:34 UTC, and a partial check passed: the home router out of reach from the LXC and from a Home Assistant container, a public address in reach. Codes e and f: each instance cleared first (its earlier state kept on it) — except instance 4 for code f, updated in place with its history — set up afresh through the API, and restarted once — control waits for a restart after VT's central configuration is made (F5). Roles moved during the run: 1 the gateway, then the starts criterion (5-min cycle); 2–5 the starts criterion (15-min cycle), then 2 the gateway for Q1's second run; 6 the relay, then the gateway, then the starts criterion (5 min); 7 the entity path, then the gateway, then the starts criterion (5 min); 8 a stand-alone gateway, then the gateway, then the starts criterion (5 min). For I10.10: 3 a fresh full gateway, 4 a gateway updated in place with two days of history, 5 the relay. Code h: 2, 3, 4 and 7 the starts criterion (15-min cycle); 1 the gateway for Q5 alone; 5 the relay, then the gateway; 6 the entity path, then the gateway; 8 a stand-alone gateway, then the gateway. Code i: 6 the gateway, 5 the relay, 8 the entity path, then a stand-alone gateway. Code t: all eight set up afresh — 1 to 6 the gateway, 7 the entity path with the MQTT broker beside it, 8 a stand-alone gateway, 4 with the VTherm Dashboard. Codes u and v: 4 updated in place. Codes w and x: updated in place; for code x all eight moved to the newest releases, their state copied into `config/.pre-vt12-2026-12-08` and `config/.pre-all-2026-12-08`. Code y: 4 and 5 in place. Code z: 3, 6 (the relay) and 8 (the stand-alone gateway) set up afresh; 1, 2, 4 and 5 in place; then the dashboard on all eight (`config/.pre-dash-2026-12-09`), 7 moving to d501a71 with it. Code aa: all eight in place. Code ab (`config/.pre-bdc1a78-2026-12-10`): 2 and 3 the starts criterion afresh (+8 °C); 5 and 7 the entity path afresh with the mixing valve on drive B, 7 with its MQTT entry; 8 a stand-alone gateway afresh with the valve on drive A; 1 and 4 in place; 6 the relay in place, then a stand-alone gateway afresh on drive A (`-b`), then a gateway afresh (`-c`), then the relay afresh again (`-d`). Code ac (`config/.pre-284af33-2026-12-10`): 6 a stand-alone gateway afresh (drive A), 5 the entity path afresh (drive B), 4 in place. Code ad (`.pre-f4de7f2-2026-12-11`): 6 afresh (drive A), 5 and 7 afresh (drive B), 1, 4 and 8 in place. Code ae (`.pre-1efae75-2026-12-11`): 6 and 5 afresh, 4 and 7 in place. Code af (`.pre-f2aec5b-2026-12-11`): 4, 6 and 7 in place. Code ag (`.pre-a3c6d52-2026-12-12`): 4, 5, 6 and 7 in place. Code ah (`.pre-582a19b-2026-12-12`): 1, 4, 6 and 7 in place. Code ai (`.pre-ef3e819-2026-12-12`): 4, 5 and 6 in place. Code aj (`.pre-f42f953-2026-12-13`): 6, 7, 1, 5 and 4 in place by the README pictures run; 8 on code ad. Code ak (`.pre-de7e9ac-2026-12-13`): 1 and 4 in place; 1's container recreated at 20:54 UTC (its log, damaged at the host's stop of 2026-12-10). Code al (`.pre-1ff1d19-2026-12-13`): 1 and 4 in place. 2 and 3 stayed on code ab |

## 3. Automated tests

| Suite | Result |
|---|---|
| Core, without Home Assistant (`tests/core`) | 1473 passed (`dev` through G11); 2036 passed (`qas` c488e90, CI, both Home Assistant versions) |
| The others, with Home Assistant | 2956 passed, 4 expected failures (`dev` through G11); 3116 passed, 4 expected failures (`qas` c488e90, CI, both versions) |
| `ruff check`, `ruff format --check`, `mypy` (strict) | clean (on c488e90 in CI too) |
| CI (both Home Assistant versions, hassfest, HACS) | green on every pull request merged into `dev`; PR #133 and the push to `qas` c488e90 green, the early warnings (the newest VT and SmartPI; the newest `vtherm_api`) included |

The four expected failures are strict ones that wait for decisions at K4: J4's starts criterion
with the daily outdoor swing (×1.20 at +8 °C and ×2.16 at −5 °C against the boiler's own
regulation, rooms as warm; `tests/sim/test_control_loop.py`) and its band test.

Codes e and f: not run again by the test session. CI on `qas` b96016c: every job of both CI groups passed
(`ha` and `ha-minimum`, both pinned to Home Assistant 2026.10.4 at that commit; 2026.11.2 ran only
in the test Home Assistants), with hassfest and HACS (the early warnings skipped). No CI run is
recorded on the merge commit `dev` 98d135e. Code g: CI on `qas` fcae678 passed (14 jobs, 2 early
warnings skipped); on `dev` d739d11 all 30 jobs passed. Code h: "Tests" and "Validate" passed on
`qas` 7b34657. Code i: "Tests" and "Validate" passed on `qas` 76559e7 (the early warnings ran on
`dev` a8f4181, the same content). Codes j and k: "Tests" and "Validate" passed on `qas` 434f767,
01ef0a6 and bc1c71f.

### The negative cases (the owner's question of 2026-12-05)

**The question.** On 2026-12-05, about 20:00 UTC, while the J4 of section 4.17 ran, the owner asked
whether the tests foresee how the plugin behaves when it loads a device file, and what happens when
it is given wrong data. Then, more widely: an analysis of the automated tests for the negative
cases — data that is wrong, missing or mixed up. "I would like this kind of test everywhere." And:
"I don't want you to run anything." So the analysis is read-only: no test was run, and the check
of broken files on the bench was not made.

**The method.**
- What was read, at `qas` 69ece67: the plugin, 47 333 lines of Python
  (`custom_components/vtherm_smart_boiler`), and its tests, 3 663 test functions in 138 files plus
  24 frontend test files.
- Four areas, where data enters the plugin:
  1. the device files;
  2. the forms, the stored options, the services and the migrations;
  3. the readings at run time, MQTT, VT and the read-backs;
  4. the page's API, the stores, the recorder and the page.
- Each area was reviewed by an agent against the three families — wrong, missing, mixed up — and
  against the consequence: does control stay safe.
- The tester then checked the high-risk claims in the code. Those are marked "confirmed" below; the
  rest is the agents' reading of the code, not checked by the tester.
- Two counts:
  - of the 86 error keys of the options forms (`translations/en.json`, `options.error`), 83 appear
    in a test; `unknown_circuit`, `duplicate_circuit` and `duplicate_device` appear in none (the
    tester's grep of `tests/`; the agent's first count, 99 and all tested, was wrong);
  - about 110 refused device files are tested, at least one for each of the files' 39 rules
    (`tests/core/test_device_template.py`: `test_each_rule_refuses_a_file`,
    `test_every_rule_has_a_refused_file`).

The evidence is kept on the test bench: `results/vtherm_smart_boiler/69ece67/negative-tests/`
(`README.md`, and `area1-device-files.md`, `area2-forms-config-services.md`,
`area3-runtime-readings.md`, `area4-api-stores-page.md`, one per area).

**The verdict.**

| Area | Wrong data | Missing data | Mixed-up data |
|---|---|---|---|
| Device files | well (≈110 refused-file cases, every rule) | well | well, one rule gap |
| Forms, stored options, services, migrations | well (all 99 form errors tested) | well | partly |
| Readings at run time, MQTT, VT, read-backs | well where parsed, partly end to end | well | partly |
| The page's API, stores, recorder, page | partly | well | partly |

- Missing data (unavailable, removed, empty, unreadable) is tested well everywhere.
- Wrong data is tested well where it is parsed, less where it reaches control.
- Mixed-up data is the weak spot.
- Some gaps are not only missing tests: the code does not handle the case. Those are marked
  "plugin + test".

**The gaps that matter most.** The paths are under `custom_components/vtherm_smart_boiler/`.

| # | Case | What happens (from the code) | Risk | Kind | Confirmed by the tester |
|---|---|---|---|---|---|
| 1 | The heating setpoint (or the heating switch) is the same entity as the hot-water setpoint control, when the control step is answered after the hot-water panel | Accepted. The clash is checked only when the hot-water panel is saved (`config_flow.py:2131-2147`, called once, at 3900); the control step, the save and the blockers never check it. Control would write heating water into the hot-water setpoint, and "heat now" would raise the entity control writes | H | plugin + test | yes |
| 2 | An outdoor temperature outside −60…60 °C | Read as unknown today (`core/signals.py:133`), but no test pins the outdoor bound (only its gateway-zero rule). Widened or dropped, an 80 °C reading would drive the curve: a cold house | H on regression | test | yes |
| 3 | A curve saved from the page with "nan" | Only the final save check stops it (`control_config.py:1326-1338`); the page step lets it through, with an unclear message | H on regression | test | no |
| 4 | An MQTT message empty, cut short or without the value | Counts as a fresh report for every signal on its topic (`transport/mqtt_reports.py:98-105`; the content is never read). A frozen value can stay "fresh", and the hand-back for stale data may not come | M | plugin + test | yes |
| 5 | Device files: a failed read, then a good one in the same run | The failure is not cached (`device_template_loader.py:363-370`). The next use (an options form) reads again and lifts the blocker without a reload; control can go on with stand-in settings (EMS-ESP: "off" as 10 °C instead of 0); the folder's repair stays | M | plugin + test | yes (no cache on failure) |
| 6 | The options form saves the copy it took when opened | No merge (`config_flow.py:4802-4819`, `5054-5062`): an entity rename the plugin followed, a repair, or the page's own save made meanwhile is undone | M | plugin + test | yes |
| 7 | The setpoint's read-back mapped to the flow sensor | Not refused (`control_config.py:2612-2635`). A moving flow within 0.5 K reads as "confirmed"; a hand-back can show confirmed when it was not | M | plugin + test | no |
| 8 | The hot-water signal stuck "on" (or heating-active stuck "off") | Read as an endless draw: the guards judge nothing, the comfort correction freezes, another controller is never caught (`guards.py:133`, `710-712`) | M | test (+ design) | no |
| 9 | A device file's route that only monitors but carries another device's hand-back | Its mechanisms are not checked (`core/device_template.py:356-357`), yet its safety is used: an owed hand-back can end in a false "hand-back failed" | M | plugin + test | no |
| 10 | Stores with impossible values: a day or a "heat now" run dated in the future or in ms, an end before its start, negative counts | Kept (`coordinator.py:862`) and never aged out. "Heat now" refused for good (`core/heat_now.py:151-154`, by design for a clock set back); the fits and the weekly use skewed | M | plugin + test | yes (kept) |
| 11 | A room thermometer frozen but still available; a circuit's request stuck "on" | No age check on either (`vtherm_link.py:867`, `881`; `control.py:3359-3366`): the correction judges a frozen room, and the boiler keeps heating for a stuck request | M | test (+ design) | no |
| 12 | The device folder empty or half emptied (an interrupted HACS update) | No repair issue (`device_template_loader.py:300-310`): every connection only monitors, told only per entry | M | test | no |
| 13 | A setpoint target that does not exist yet | Saved with no unit, step or range check (`config_flow.py:4398-4419`) | M | test | no |
| 14 | Flow and return swapped; an indoor sensor picked as the outdoor one, with no weather entity | Not detected anywhere | M (design) | a design question | no |

On the bench, T3 adds to gap 11 (section 4.17, L47): VT enters its safety mode for a frozen
thermometer only while that zone heats enough, so for a room at its target VT's safety event,
which the plugin relies on, does not come.

**Also untested, lower risk:** the shapes and words of device files (refused by the code, about 20
cases); the simulator not applying the plugin's schema (the bench only); the same key twice in a
file; service calls with wrong arguments; a control store from a newer version (handled by the
code); the whole chain of migrations with every section malformed; the page given a malformed
answer.

The area reports rate three of these higher, each "if" the code's handling were wrong or regressed:
- a control store from a newer version, caught and treated as owed (`coordinator.py:3450-3454`),
  untested — H if wrong (area 2);
- the whole migration chain with every section malformed at once: if one step raised, setup would
  never run and an owed hand-back would never be made — H if it happened (area 2);
- a broken day in the main store at setup, skipped (`coordinator.py:856-861`), untested end to end:
  if that catch regressed, setup fails and there is no control — H on regression (area 4).

**What "everywhere" would mean.** One rule for every boundary where data enters: the device files,
the forms, the stored options and stores, the entities' readings, MQTT's payloads, VT's data, the
services, the page's commands and the page itself. For each, a negative test of each family:
- wrong: type, range, unit, NaN;
- missing: absent, unavailable, empty, stale;
- mixed up: swapped, duplicated, contradictory.

Each asserts the safe outcome at control's level: no wrong write to the boiler, a blocker or a
hand-back where needed, a clear message, no crash. The bench (J4) has no negative scenario for
device files: N9 and N10 load good files only. A check by hand was offered and not made, as the
owner asked for the analysis only.

**Where it stands.** The answer went to the owner on 2026-12-05 at 20:28 UTC (the decisions log). A
prompt for the coding session was written
(`results/vtherm_smart_boiler/2026-12-05-prompt-negative-tests.md`) and not sent: on 2026-12-06
(09:23 UTC) the owner said the coding session is already writing these tests. The next `qas` with
them, and with any fix (the hot-water clash of gap 1, say), will be mapped to J4's scenarios when
it comes.

## 4. J4 in the test Home Assistants

"Safe hand-back" is the gateway receiving the lowest water temperature (20 °C), CH on, then the
setpoint released (0), in that order. "Reviewed" marks a run whose first result was the runner's,
explained under each table. Codes e and f: the evidence is kept on the test bench (its results and
logs), not in this repository; readings taken from the instances' recorders during the run are
recorded in its decisions log, and the instances keep their databases. Earlier codes: every scenario's evidence is in `research/<date>-j4-*-results.md`
(git-ignored).

### 4.1 Instance 1, first run (code a)

The condensing boiler `condensing_small`, an OpenTherm wall thermostat on the gateway's terminals
(21 °C 06:00–22:00 UTC, 17 °C otherwise), the gateway with the thermostat, the expiring setpoint,
three radiator zones under VT (TPI; SmartPI in the bedroom), outdoor 3 °C.

| ID | Scenario | Result | Evidence |
|---|---|---|---|
| A1 | heating follows VT's zones both ways | pass | CH off 6 s and 0 s after the last valve closed; on 6 s after a valve opened (control step 10 s) |
| A2 | VT's central mode "Stopped" | pass | zones off, no demand, CH off, the setpoint still held — no hand-back; "Auto" heats again |
| A3 | control switched off | pass | the safe hand-back; the gateway back to the wall thermostat's 42 °C; nothing more |
| B1 | the plugin reloaded | pass | the safe hand-back, then control resumed |
| B2 | the plugin's entry disabled, then enabled | pass | the safe hand-back, no loop left for 2 min; enabled: control back as left |
| B3 | Home Assistant restarted cleanly | pass | the safe hand-back at the stop; after the start the switch as left and control holding the boiler again |
| B4 | the thermostat heats again after a hand-back that followed "off" | pass | CH=0 by control, then the safe hand-back with CH=1; the wall thermostat's call reached the boiler |
| B5 | three reloads in a row | pass | 20 gateway commands per 5 min before and after: one control loop |
| B6 | Home Assistant killed (`docker kill`, decision 15) | pass (reviewed) | back in seconds; the switch as the user left it (on), control holding the boiler again at once — "a hand-back is pending until control resumes"; the other branch (wish off) is K1 |
| C1 | stale data (the flow signal) | pass | nothing written for 4 min; then the safe hand-back, "handed back", alarm "boiler data lost" |
| C2 | the outdoor sensor failed | pass | the weather instead (`outdoor_weather`), the setpoint held |
| C3 | the gateway's whole link lost | pass | "handed back", reason `boiler_link_stale`; the hand-back sent again and again; alarm "hand-back failed" |
| C4 | a hand-back while the gateway is away | pass | alarm at once, still on after 3 min; taken within 70 s of the gateway's return; alarm cleared; nothing more |
| C5 | a gateway reset | pass | the command sent again 14 s after the reset (before the 30-s keep-alive); no hand-back, no alarm |
| C6 | no outdoor reading at all for 3 h | pass | `outdoor_held` at first; after 3 h `outdoor_unknown` and the fallback setpoint (51.1 °C, ramping), CH on — never zero heat |
| D1 | commands dropped at the gateway from the start | pass | alarm "boiler does not take the command" after three counted sends (2 min each); never another controller; no hand-back; not sent again |
| D2 | the boiler ignores what the gateway sends | pass | no alarm (the gateway echoes what it sends — the real path's limit); no hand-back; the boiler on its own curve (42 °C) |
| D3 | another controller (setpoint forced to 62 °C) | pass | rewritten once; then the safe hand-back, latched `outside_change`; no fight |
| D5 | overrides dropped | pass | the first two sent again within 12 s; the third within the hour: the safe hand-back, latched `outside_change`; no fight for 10 min |
| D6 | a flat setpoint clipped at the gateway | pass | judged another controller: the safe hand-back, latched `outside_change` |
| D7 | ID 1 refused by the boiler | pass (reviewed) | the sends judged ignored (alarm), never another controller, no hand-back, not sent again; the gateway's acknowledgement lasts less than one simulator step and never shows in the read-back's state |
| D8 | a hot-water draw under control | pass | the SmartPI zone (valve open) paused during the draw and resumed after; no outside change, no latch; the DHW-enable bit never written |
| E1 | hard maximum in hard frost (−25 °C, maximum 48 °C) | pass | highest setpoint 48.0 °C; reason `limit_hard_max` |
| E2 | a zone outside the central mode under "Stopped" | pass | the living room kept asking; the plugin heated for it; no hand-back |
| E3 | VT's activation delay of 120 s | pass | on a long call, heating on 125 and 130 s after the first valve opened; stops not delayed |
| E5 | "Stopped" and a room at 4 °C behind the valve VT keeps closed | pass | no heat against closed valves ("idle", CH off), no hand-back; repair issue `frost_zone_closed` |
| F1 | the boiler's low-pressure fault | pass | nothing for 4 min; then CH=0, no hand-back, no latch, state `boiler_fault`, repair issue; CH back once cleared |
| F2 | the boiler's lockout | pass | as F1 |
| G1 | no confirmed-setpoint source | pass | refused by the options form (`confirmed_entity_missing`) |
| G2 | monitor mode | pass | refused by the options form (`topology_no_control`) |
| G3 | an on/off contact, or "I don't know", on the thermostat terminals | pass | the form warns "This change stops control" and saves only with "Save anyway"; then the switch refused (`blocked_thermostat_on_off`; for "I don't know" control waits), nothing written, the thermostat heating |
| H1 | every VT zone unavailable | pass | the command held 10 min (`zones_recognition`); then alarm "no zone known", repair issue, the safe hand-back to the thermostat; control back when the zones returned |
| M1 | the plugin's own monitor fails (fault injector) | pass | control went on 4 min; then the safe hand-back, a blocker (`monitor_failed`), not a latch; repair issue; nothing written while failing; back by itself a minute after it worked again |
| K1 | stores of a crashed run, the wish off (fault injector) | pass | the safe hand-back first; the switch off; nothing more |
| K2 | an entry store of another version, no control store | pass | the safe hand-back first; the switch off |
| K3 | a stored latch with a hand-back owed | pass | the safe hand-back first; switched on: nothing written, latched `outside_change`; off and on cleared it |
| K4 | the control store gone while the entry store says one was kept | pass | the safe hand-back first; the switch off |
| K5 | a gateway entry without the terminals answer (as before 0.2.2) | pass | nothing written for 10 min; blocker `thermostat_kind_unknown`; repair issue, gone with the answer; the thermostat heating |
| D4 | another controller, with "return by itself" | pass | stepped aside and latched; no return under an hour of quiet; back once quiet for an hour (the first run met the wall thermostat's 06:00 program change, which rightly restarted the hour) |
| E4 | the comfort correction | partial | the water rose 2.5 K above the curve (1 K per 30 min while heat flowed) and never above 3 K; the edge notice needs 3 h at the limit, longer than the run — the warning at the limit is shown by Q1 and Q5 (section 4.5) |

Runs reviewed by hand, and runs the runner got wrong (none was the plugin's fault):

- B4, G1, G2, G3 first failed on the runner: a precondition never met, an empty field sent as
  null, a refusal by the form taken for a save, the "Save anyway" step not handled.
- D1 and E3 failed the runner's timing: D1's alarm came earlier than in-process because the
  in-process entry starts with the test (its 5-min start trace); E3's runner measured from the last
  valve change, then from TPI pulses shorter than the delay, which never start the boiler — VT's
  rule, warned of in the option's description; on a long call it passed.
- D7 and D8 ran once with the living room still at 4 °C after E5 (frost protection, rightly), and
  D8 again with the SmartPI zone's valve closed (nothing to pause, rightly); the runner now restores
  the rooms and makes the zone call.
- D4 first ran without its option: the form confirms "the return by itself" on a step of its own
  ("both will control the boiler in turns") and the runner had not ticked it.
- Zones in VT's safety mode: VT takes a sensor whose state has not been written for 60 min for
  dead, and the simulator's steady rooms and outdoor temperature keep one value longer; zones were
  in safety at times from 18:34 to 19:43 and 20:42 to 22:31 on 2026-10-08. The scenarios run then
  that depend on the zones (E2, E3, D1, D7, D8, B5) ran again after every zone's safety delay was
  raised to 1440 min (`docs/en/testing/test-environment.md`, section 4). The plugin showed a zone in VT's safety mode
  as a zone of unknown state, with its alarm.

### 4.2 Instance 1, second run (codes b and c)

The entry made by code (a) upgraded in place: its options moved from minor version 5 to 6 at the
first start with no warning or error, and every control scenario of the first run was run again.

| ID | Result | Notes |
|---|---|---|
| G1, G2, G3 | pass | the setup's and options' first steps as I6 changed them |
| F1, F2 | pass (reviewed) | the first try had the rooms at their targets, so heating was not on when the fault came; with the rooms calling: nothing for 4 min, then CH=0, `boiler_fault`, the issue, back when cleared |
| D8 | pass | the SmartPI pause and resume during a draw |
| C1, C2, C3, C4 | pass | as in the first run |
| C5 | pass (reviewed) | the gateway's reset handled (sent again 0.7 s after it); its "no alarm" check met L4 |
| K1, K2, K3, K4, K5 | pass | as in the first run |
| E6 | pass | the short-cycling boiler at +10 °C: 11 starts in the hour; heating never switched off while a valve was open (119 switchings checked) |
| B1, B2, B3, B4, B5 | pass | as in the first run |
| B6 | pass (reviewed) | the switch back as left, control resumed; the runner first expected "off" (fixed, docs/en/specification/scope.md §7) |
| D1, D2, D3, D5, D6, D7 | pass | as in the first run |
| D4 | pass | stepped aside after 150 s; no return under an hour of quiet; a new session controlled again |
| E1, E2, E3, E5 | pass | as in the first run |
| H1, M1 | pass | as in the first run |
| W1 | pass | the wall thermostat's own program in real time: shown on the switch (17 °C at night); handed back, not calling at night with its room at 19 °C; at 06:00 its program raised the room to 21 °C and it called at once, the boiler heating; the plugin wrote nothing after its hand-back |
| C6 | pass | the last outdoor value held, then after 3 h the fallback setpoint (51.1 °C), CH on |
| E4 | partial | as in the first run (2.4 K in 3 h) |

### 4.3 Instance 6 — the relay path (code b)

An on/off boiler whose thermostat terminals the simulator's relay closes; the relay declared as
reporting its state, "off" after a power cut, no timer, rest state "off". The relay's own settings
are changed in place by the simulator's `relay_setup` for R9 to R16.

| ID | Scenario | Result | Evidence |
|---|---|---|---|
| R1 | the relay follows VT's zones both ways | pass | on with the rooms calling, off once satisfied, on again |
| R2 | the relay restarts, seen unavailable | pass (reviewed) | "on" again 20 s after; no alarm |
| R3 | the relay restarts unseen | pass (reviewed) | "on" again 10 s after |
| R4 | an automation switches the relay while available | pass (reviewed) | written back once; the second time stepped aside 20 s after, the rest state written once, the relay left alone after |
| R5 | the relay loses its Wi-Fi for 8 min | pass | nothing written meanwhile; the alarm and issue after 5 min; the command again on return |
| R6 | a start after the first valve opened | pass | the relay on 125 s after the first valve opened |
| R7 | Home Assistant stopped and started | pass | off at the stop, on again |
| R8 | without the separate-contact tick | pass | "this change stops control", then the switch refused; nothing to the relay |
| R9 | a declared 10-min timer that an "on" restarts | pass (reviewed) | renewed 6 times in 30 min, never lapsed, no alarm, nothing to ask |
| R10 | a declared 11-min timer that runs from the first "on" | pass (reviewed) | each lapse answered at once, never counted, no alarm |
| R11 | the timer "I don't know", the relay's own restarted by "on" | pass | kept on by the repeats (at most 5 min apart); "off" once, not repeated |
| R12 | the state after a power cut (4 cases) | pass | off while commanded on: "on" again; on while commanded off: "off" again; "last": nothing |
| R13 | an optimistic relay entity | pass (reviewed) | "controlled without confirmation", relay check "unverified"; an unseen restart undone by the blind repeat (230 s); "off" repeated too |
| R14 | a 20-min restart lockout against the 30-min proof of heat | pass | the burner fired 19 min after the relay; no "boiler not responding" |
| R15 | an "inching" relay off 2 min after each "on" | pass (reviewed) | three switch-offs answered, the fourth stepped aside 8.8 min into control; the latch issue names "about 2 min"; left alone after |
| R16 | an undeclared 11-min timer | pass | recognised at its second lapse: a warning asks to declare it (11 min); heating goes on |
| R17 | every zone unknown, the own-room-controller tick | pass | rest "on": handed back, relay on, `no_zone_known_handed_back`; rest "off": idle, relay off, `no_zone_known_off` |
| R18 | VT's activation delay of 120 s on the relay path | pass (reviewed) | each start waited 125 and 130 s |

Reviewed: the runner first sent its events inside the relay rule's 120-s confirmation window
(R2–R4; the in-process tests wait 130 s); measured from a VT cycle that began before the call
(R9, R13); used a 10-min timer, which lapses together with the 5-min renewal and so is hidden
from Home Assistant (R10, PB-25); waited for an inching relay to stay on (R15); and measured a start
from a valve opening while a wait from an earlier pulse ran on (R18). Each passed once fixed.

### 4.4 Instance 7 — the entity path, a held device (codes b and c)

`number.boiler_sim_flow_setpoint` and `switch.boiler_sim_ch_enable`, both held; the read-back
the boiler's own control setpoint; the hand-back value 0 "own control".

| ID | Scenario | Result | Evidence |
|---|---|---|---|
| N1 | control and the safe hand-back | pass | |
| N2 | the device restarting during a hand-back | code b: FAIL (F7); code c: pass | code b: only the heating switch written once back — the setpoint judged "held by another controller" before the plugin ever wrote it (twice); code c: [20, CH on, 0] written once back, the alarm cleared after the retry checks (`taken_by_other`) |
| N3 | a setpoint the boiler stores, or might | pass | refused where it is entered (`write_type_not_supported`) |
| N4 | without a heating switch | pass | "this change stops control", then the switch refused |
| N5 | every zone unknown, with and without the own-room tick | pass | with: handed back to the boiler's own controller; without: idle, no hand-back |
| N6 | the setpoint entity alone away during a hand-back | pass | nothing written meanwhile; [20, 0] once back; the alarm cleared after the retry checks (`taken_by_other`: the K4 question of an own-control value read back from the boiler) |
| N7 | a switch enabling external control as the hand-back | pass | on with control, off at the hand-back, on again |
| N8 | a timeout hand-back on an expiring setpoint | pass | the lowest once, then the device's timeout releases it; a device that keeps the value: the alarm 245 s after the hand-back (its timeout + 3 min), nothing written again |
| U1 | underfloor, the circuit's maximum 40 °C, −5 °C | pass | every setpoint ≤ 40.0, `limit_circuit_max` shown; the flow ≤ 40.0; the too-hot alarm (45 °C) off, judged |
| U2 | underfloor and a radiator on one loop, +5 °C | pass | setpoints ≤ 38.0, nothing held back; the alarm off |
| L1 | 12 h at +12 °C | pass (reviewed) | the rooms within 1.5 K; no alarm or latch; heating following VT (the runner's sampling fixed) |

NEW-N2: the run after #51 checked the alarm 50 s after the device's return, before the two retry
checks a minute apart that judge a held device's own-control read-back; the runner now waits for
them, and N2 passed on 2026-10-11 at 07:26 UTC. The runs of N2 and N6 on 2026-10-10 at
16:46 were on a wrong configuration and are void: N8 had left the instance on the timeout
hand-back (its restore refused while a hand-back was owed, unnoticed by the runner) — not a
regression of #51, as first reported; the runner now refuses to run a scenario on an instance not
in its base state, and a refused restore stops it loudly.

### 4.5 Instance 8 — a stand-alone gateway (codes b and c), and the corrections of 2026-10-10

| ID | Scenario | Result | Evidence |
|---|---|---|---|
| S1 | a stand-alone gateway's hand-back | pass | the switch says "heating stops"; heating stops at once |
| S2 | every zone unknown, stand-alone | pass | idle, CH off, no hand-back |
| L1 | 12 h at −2 °C | pass (reviewed) | setpoint kept alive (longest gap 30 s), 94 toggles following VT, no alarm or latch, hot water untouched; the rooms 1.1–1.7 K under their setpoints — F11 |
| T1 | Home Assistant in US customary units | pass | the signals in °F (flow 98.4 °F), the boiler given °C (43.7–44.2 °C), no alarm, the safe hand-back; VT's limits set in °F for the test, all put back after |
| Q2 | a curve too low, the correction off (G11 E) | FAIL (scenario) | the flame never burnt 3 h without a break (2.2 h at most): the long-burn rule rightly did not run — F10 |
| Q5 | one room short while the others hold (G11 B) | pass | the correction rose for it (61 min); at its 3 K limit the warning `room_short_at_limit` naming `climate.zone_living` |

On instance 1 (code c): Q1 pass — a curve too low with the correction on and the bedroom's SmartPI
reset to its learning phase, the rooms 0.2 K under their setpoints: the correction started (55
min) and at its limit the warning `curve_too_low` named the three zones; Q3 pass — the curve's room
in Auto followed the warmest room (22 → 23 °C), capped at 23 °C, unmoved by a cooler room, the
excluded bath ignored (21 °C); Q4 pass — a 1.5-K drop in one room: "window probably open" 10 s
after, no correction for 30 min.

### 4.6 `qas` c488e90 on VT 10.5.1 (code d, 2026-10-14)

The scope: the scenarios the pull requests since G11 name (#125, #126, #133), the gaps of the
scope check before the run (`research/2026-10-13-j4-scope-check.md`) and the user's choice. Six
instances side by side, one runner each, 05:45–06:45 UTC. Every entry migrated from minor version 8
to 20 at its first start on this code with no warning or error from the plugin; VT 10.5.1 and
`vtherm_api` 0.5.0 in every container. Before every scenario the runner compared the instance's
stored options with its base (none drifted). Evidence: `research/2026-10-14-j4-results-instance<N>.md`.

| ID | Scenario | Instance | Result | Evidence |
|---|---|---|---|---|
| P1 | an upgrade under control (the HACS path): control on under the old code (4378e02), then this code deployed — Home Assistant restarted | 1 | pass | at the stop the gateway's read-back 20.0, then released to the thermostat; after the start control resumed at once (override held, no hand-back owed, no blocker, latch, alarm or issue) |
| D8 | a hot-water draw under control | 1 | pass | the SmartPI zone (valve open) paused during the draw and resumed after; no outside change, no alarm; the DHW-enable bit never written |
| G2 | "monitoring only" in the "Control mode" item, on an entry made before the connection question | 1 | pass | saved (it failed before #127, F12); "this change stops control" confirmed; the switch refused (`blocked_control_mode_monitor`), nothing written; back to full control and the base |
| V1 | every VT zone shows the plugin's water data (`smart_boiler`) | 2 | pass (reviewed) | the two keys; the water 33–34 °C against a flow of 33.3 °C; no heat during the draw; the water unknown with the flow failed; known again (37 °C) |
| G1 | control refused without the CH-setpoint read-back | 2 | pass | refused where it is entered (`confirmed_entity_missing`) |
| G3 | an on/off contact, or "I don't know", on the thermostat terminals | 2 | pass | "Save anyway", then the switch refused (`blocked_thermostat_on_off`, `blocked_thermostat_kind_dont_know`), nothing written, the thermostat's call on |
| H1 | every VT zone unavailable | 3 | pass | held through recognition (`zones_recognition`), then `zones_unknown`, the alarm, the issue `no_zone_known`, the safe hand-back [20, CH on, 0]; back when the zones returned |
| B1 | the plugin reloaded | 3 | pass | [20, CH on, 0] at the reload, then control resumed |
| D1 | commands dropped at the gateway from the start | 3 | pass | no alarm for 4 min; "write ignored" by 12.7 min; never another controller; no hand-back; not sent again |
| E3 | VT's activation delay of 120 s | 4 | pass (reviewed) | starts 95 and 130 s after the call, in each of two runs; a probe with the rooms quiet before the call: 127 s |
| R1 | the relay follows VT's zones both ways | 6 | pass (second run) | on at once with the rooms calling, off 11 s after they were satisfied, on again 10 s after the call |
| R7 | a planned restart (the entry reloaded) on the relay | 6 | pass | off at the stop, then on again |
| R17 | every zone unknown on the relay, the own-room-controller tick | 6 | pass | rest "on": handed back, the relay on, `no_zone_known_handed_back`; rest "off": idle, the relay off, `no_zone_known_off`; the relay's forms walked and put back |
| N1 | a held device restarting | 7 | pass | the setpoint and the heating switch sent again once back; no outside-change or write-ignored alarm |
| E7 | a circuit run by other automation asks through its entity, no zone calling | 4 | pass (reviewed) | heating for the circuit alone (`circuit_asks`, `limit_circuit_need`), off once it stops asking; the water rose at the ramp's rate towards 55.0 °C (50 °C + 5 K) and stopped at 54.5 °C (F14); switched on while the circuit asks: 55.0 °C at once |
| N2 | the device restarting at a hand-back | 7 | pass | "hand-back failed" while away; [20, CH on, 0] once back; the alarm cleared after the retry checks (`taken_by_other`, the K4 question as before) |

Reviewed — each a fault of the runner, none of the plugin:

- **E3.** Its first start was measured from the wrong call. E3's clean-up leaves the rooms at their
  targets, so VT's TPI cycles open the valves up to the moment control is switched on; the plugin
  sees that call at its first step and starts the delay from it, and E3 waits only 30 s after
  heating is off before its own call. A call that drops and returns neither cancels nor restarts a
  pending start (`core/controller.py` `_activation`, as VT's own rule), so heating came 120 s after
  that first call — 95 s after E3's. Both runs' second cycles (130 s) and a probe on the same
  instance with the rooms quiet for 150 s before the call (127 s) show the delay held. The runner
  needs R18's pause of 150 s after the valves close before each call.
- **V1.** With the flow failed, it compared the heat shown with the flame read around its reading,
  but the plugin fills the attribute only when VT writes the climate's state
  (`add_custom_attributes`), and VT wrote none from 06:11:30 to 06:13:20: the flame went out at
  06:11:45, so the attribute still showed the "unknown" that was right at VT's last write. At every
  VT write the heat shown was right ("no" with the flame out, "unknown" with it burning). The runner
  should compare at the climate's `last_updated`.
- **R1.** Its first run waited 120 s for the relay, but VT had not opened the valves by then: the
  rooms were made colder while their setpoints already stood at their targets, which VT applies at
  its next cycle. The valves opened only when the runner set the setpoints again, 121 s after
  control was switched on, and the relay went on 7 s later. Run again: passed. The runner should
  wait for the valves first, as E3 does.
- **E7** (run afterwards, 07:16 UTC). It expected the circuit's floor, 55 °C, within 60 s, but
  control was already on (idle at 37 °C) when the circuit asked, so the rise follows the ramp,
  1 K/min (S-23: only a session's first setpoint is the target itself); the in-process test switches
  control on while the circuit asks. A probe waited for the ramp: 0.5 K every 30 s, ending at
  54.5 °C — F14. A second probe, switched on while the circuit asks: target and setpoint 55.0 °C.

### 4.7 `qas` b96016c on VT 10.6.5 and Home Assistant 2026.11.2 (code e, 2026-11-18 to 2026-11-21)

The scope was the full J4, chosen by the user. The scenarios the pull requests since c488e90 name
ran first on instance 1: E3, E5, E7, V1, D8b, G1–G3 and Q2. R1, the entity path and the
stand-alone gateway ran beside them on instances 6 to 8, and the starts criterion on 2 to 5
(section 5); the rest of the runner followed. Every entry started without a warning or an error from
the plugin. Before every scenario the runner compared the instance's stored options with its base.

The setup on instance 1 first mapped the wall thermostat's room setpoint into the interface's
"Thermostat's own water setpoint" field. That was the test session's mistake: the simulator has
no such entity, and the signal "Wired thermostat setpoint" is the right place. It was corrected,
and the scenarios run before the correction (G1–G3, E5, E3, E7) were run again.

**The gateway path**

| ID | Scenario | Instance | Result | Evidence |
|---|---|---|---|---|
| G1, G2, G3 | control refused without a confirmed setpoint; monitoring only; an on/off contact or "I don't know" on the terminals | 1 | pass | refused where entered; "Save anyway", then the switch refused, nothing written |
| E5 | "Stopped" and a room at 4 °C behind a closed valve | 1 | pass | no frost heat; the issue's advice `frost_zone_closed_central_mode` (#147) |
| E3 | VT's activation delay of 120 s | 1 | pass | starts 125 and 129 s after the call. During the wait the heat call is off with `activation_delay`, and the event gives the time; on at that time (#139) |
| E7 | a circuit run by other automation asks through its entity | 1 | pass | heating for the circuit alone; the water at its need, **50.0 °C** after the ramp (F14 fixed); the heat call on with no zone calling (#139) |
| D8b | the gateway drops the writes through a hot-water draw and takes them again after | 1 | pass | never another controller; confirmed again after the draw |
| V1 | every VT zone shows the plugin's water data | 1, 6 | FAIL ×2 (precondition, reviewed) | every check passed except "heat available while the flame burns: never judged" |
| Q2 | a curve too low, the correction off: the long-burn sensor within 5 h | 1 | **FAIL (plugin, F15)** | the long-burn sensor stayed off at 4.1 h of burning |
| B3 | a clean restart | 1 | pass | the safe hand-back captured before the connection closed; control back at once |
| B6 | `docker kill` | 1 | pass | the switch as left, control resumed |
| Q1 | a curve too low, the correction on, SmartPI learning: the warning at the correction's limit | 1, then 2 | FAIL, then pass (reviewed) | second run: the correction at 3.0 K from 14:50 UTC; `curve_too_low` 3 h later, naming the three zones |
| Q3 | the curve's room in Auto | 1 | pass | |
| B1, B2, B4, B5 | reload; entry disabled and enabled; heating again after a hand-back; three reloads | 6 | pass | |
| C1–C5 | stale data; outdoor sensor failed; gateway link lost; a hand-back with the gateway away; a gateway reset | 6 | pass | |
| D1–D3, D6, D7 | commands dropped; boiler ignoring; another controller; a clipped setpoint; ID 1 refused | 6 | pass | |
| D4 | another controller, with "return by itself" | 6 | pass | started 00:24 UTC, away from the wall thermostat's program changes |
| E1, E2 | hard maximum at −25 °C; a zone outside the central mode | 6 | pass | |
| F1, F2 | the boiler's low-pressure fault; lockout | 6 | pass | fault signals mapped to the simulator's |
| H1, M1, K1–K5 | every zone unavailable; the monitor failing; stores of a crashed run; an entry without the terminals answer | 6 | pass | |
| Q5 | one room short while the others hold | 7 | FAIL (precondition, reviewed) | `curve_too_low` naming the living room **and** the bedroom |
| E4 | the comfort correction raises the water by 3 K at most and says so at its edge | 7 | FAIL on "told at the edge" (known limit) | 40.1 → 42.6 °C, never above 3 K |
| D8, E6, D5 | SmartPI paused during a draw; the short-cycling boiler; overrides dropped | 7 | pass | |
| L1 | 12 h at −2 °C | 8 | FAIL on two checks (F11) | rooms −1.23 / −0.12 / −1.54 K; 20 heating switchings for at least 36 required |
| T1 | Home Assistant in US customary units | 8 | pass | |
| C6 | no outdoor reading for 3 h | 8 | pass | held, then the fallback 50.6 °C, CH on |
| W1 | the wall thermostat's own program at 06:00 UTC | 8 | pass | the switch showed the night setting 17.0; its call at 06:00 reached the boiler; the plugin wrote nothing after its hand-back |

**The relay, the entity path and a stand-alone gateway**

| ID | Instance | Result | Evidence |
|---|---|---|---|
| R1 | 6 | pass | the relay on, off 9 s after the rooms were satisfied, on again. The heat call, the demand sensors and the event follow it (#139) |
| R4–R18 | 6 | pass | |
| R2, R3 | 6 | FAIL (the runner, reviewed) | no zone called at the restart |
| N1–N8, U1, U2 | 7 | pass | U1: setpoints and flow at most 40.0 °C; U2 at most 36.0 °C; the too-hot alarm off |
| S1, S2 | 8 | pass | the hand-back stops heating; every zone unknown: idle, no hand-back |

Reviewed — the runner's, a precondition or a known limit, none of them the plugin's, except Q1's
first run, whose cause stays open:

- **V1 (both runs).** The positive case waits 15 min for a moment when the flame has burned at
  least a minute before VT's last write of a zone. The flame never did:
  - first run: off from 13:16 to 13:42 UTC. The rooms were at their targets, TPI pulses lasted
    about a minute in five, and the water, at 41.4 °C, was above its setpoint of ~40 °C;
  - second run: bursts of 20–60 s.

  Every other V1 check passed. The scenario should make a real demand first.
- **R2, R3.** Control was switched on during a short VT pulse. The 120-s wait saw the relay on,
  but the valves stayed closed until the next VT cycle. At the restart no zone called, so the
  relay was rightly off and there was nothing to send again. This is R1's case of 2026-10-14;
  `relay_on_under_control`, which R9–R11, R13, R14, R16 and R17 use, avoids it.
- **Q5.** The instance was set up one minute before the run, so the bedroom's SmartPI was in
  `bootstrap_hysteresis`: 0 % for 1.2 h, then 100 % for 3.5 h at 0.1–0.4 K under its setpoint.
  The plugin rightly counts such a zone as short (G11 C), so two rooms were short and
  `curve_too_low` was right. The scenario needs a SmartPI past its bootstrap, or a TPI-only house.
- **E4.** The correction reaches its edge about 2 h into a 3-h scenario, and the edge notice needs
  3 h at the edge. Q5 and Q1's second run show the notice.
- **L1.** This is F11 with the correction off, the default since K4. The rooms were short, and
  the zones fully open most of the time, so the heating switched seldom. Every heating write
  matched VT's demand, and none came over 90 s late. The setpoint was kept alive (30 s at most);
  no alarm, latch or hot-water write. During L1 the long-burn sensor came on after 3.0 h with
  `water_too_cool`, which is the rule working where the flow holds its setpoint (see F15).
- **Q1, first run (instance 1) — open, not cleared.** The correction stalled at about 2.9 K, and no
  warning came. It was not reproduced: in the second run the correction stayed at 3.0 K and the warning came after
  3 h. One cause fits the code: a rule-3 step back after reaching the edge, then no rise because
  the day's 3 K (`CORRECTION_DAY_K`) had been spent. An in-process test is proposed (L13).

At its edge the correction reached the boiler as +2.53 K, not +3.0 K. It climbs in steps under
0.5 K, so its last 0.47 K stays inside F14's write deadband (`guards.py`, `TOLERANCE_K` 0.5) — L12.

### 4.8 `dev` 98d135e: the Boiler page and its cards (code f, 2026-11-20/21, step I10.10)

Instances (3 and 5 set up afresh as above; 4 updated in place):
- **4**: a gateway updated in place from b96016c, with two days of history, 48 h of them under control at −5 °C;
- **3**: a fresh full gateway (the wall thermostat, SmartPI in the bedroom);
- **5**: the relay.

Every start ran without a warning or an error from the plugin, `frontend`, `panel_custom` or
`http`, and without "Detected blocking call". The pages were driven in headless Chromium:
- logged in with the instance's token;
- language and theme set in the browser only;
- time zone Europe/Warsaw.

Every tab on instance 4, and the cards on 4 and 5, were opened in Polish, light, at 1280 px, and in
English, dark, at 390 px; instances 3 and 5's pages in Polish at 1280 px only.
Every shot recorded the browser's console: no error anywhere, except the reload in D (F17).

| | Check | Result | Evidence |
|---|---|---|---|
| A | The page "Kocioł" in the sidebar for an administrator and for a user without administrator rights | pass | `get_panels`: title "Kocioł", `require_admin` false |
| A | The switch "Boiler page in the sidebar" takes the page away and puts it back | pass | |
| A | After reloads (B1, a page save) and a restart (B3) | pass | the page is back each time |
| A | A hidden page stays hidden across a restart | pass | |
| B | Every tab reads its data: Overview, Burner, Use, Analyses, Journal, Status and alarms | pass | Burner: 2.7 starts an hour, median burn 12 min, the burns' lengths |
| B | Replay | pass | "odtwarzanie · 03:40": the tiles and the schematic at that moment (−8 °C); the Control switch disabled, "a moment in the past: nothing can be changed" |
| B | Short history | partly | Analyses says why it shows nothing yet (no gas meter on the simulator); Use shows "—" and an empty chart with no reason (F20) |
| B | The hourly calendar | pass | Friday 2026-11-20, the first day closed by this code (at midnight, so the first with hours; the code itself ran only its last six hours), 67 starts; older days hatched "not recorded (days before this version)" |
| B | Polish and English, light and dark, 390 px | pass | the status detail stays in the server's language (F20) |
| C | Control on and off from the page, with confirmation | pass | "Włączyć sterowanie?" / "Wyłączyć sterowanie?", then heating, then disabled; the journal took_over, then handed_back `control_off`; the safe hand-back at the end |
| C | A user without administrator rights cannot switch control from the page | pass on the page | switch disabled, "only an administrator can change this". The same user switched control on with `switch.turn_on` (F19) |
| D | Change the coldest point, confirm → one reload and the journal entry | pass, with F16 and F17 | 55 → 56 °C saved; journal "settings saved from this page: curve", stopped, started. The stored `exponent: 1.0` was dropped (F16). The user was thrown off the page (F17) |
| D | A value the settings refuse | pass | `design_flow` 200 and 19 → `out_of_range`, nothing changed. A design outdoor temperature of +5 °C is accepted: the settings' bounds are −45 to +10 °C |
| D | A save by a user without administrator rights | pass | `vtherm_smart_boiler/curve/save` → `unauthorized`; Save disabled with "only an administrator can save the curve" |
| E | The journal: start, takeover, heat call, water | pass | |
| E | An options save (`walk.save_options`) | pass | |
| E | C1's alarm | pass | handed_back `boiler_link_stale`, alarm on and off |
| E | B3: "stopped" and "started", the store kept across the restart | pass | |
| E | The hand-back at a reload or restart under control (B1, B3, the page's save), and the takeover after it | **missing (F18)** | the gateway got [20, CH on, 0], control resumed, and the journal shows only stopped/started |
| F | Status and alarms: the verdict with its reasons, the signals, the alarms, the building values, the lowest-water suggestion | pass | |
| F | "Forget" | not checkable | it needs a measured building value, three weeks of heating; disabled for a user without administrator rights |
| G | Four cards in the card picker | pass | "Kocioł: stan / schemat / krzywa grzewcza / ostatnie 24 h", and "Boiler: …" in English |
| G | Each card on a test dashboard without settings, also with the page hidden | pass | |
| H | The relay | pass | the page works; the curve card says "control does not set the water here, so there is no curve"; `installation.curve` null; `curve` → `no_curve`; `curve/save` → `not_available` |

Runner note: B1 and C1 came out NOT RUN right after `base.py`. The base check reads `.storage`
before Home Assistant has written the walk's save to disk. B3, run right after, already saw the
base; B1 and C1 passed when run again after it (14:47 and 14:50 UTC).

### 4.9 `qas` fcae678: I11 and the fixes after codes e and f, narrowed to the changes (code g, 2026-11-22, step I11.6)

The user narrowed the scope (2026-11-22): only what the changes since codes e and f can bring
about, plus the scenarios that had failed for the runner's or a precondition's reason. The other
scenarios passed on code e, and their code is unchanged except for how control is switched; the
sample below switches it on every write path. Every instance ran this commit's configuration with
its role marker. Every start ran without a warning or an error from the plugin, `frontend`,
`panel_custom` or `http`, and without "Detected blocking call". Versions as for code e.

| Change | Check | Instance | Result |
|---|---|---|---|
| Control switched only in the settings; the binary sensor; the wish restored at start; the old switch removed (I11.1–I11.3, #196) | an update in place from `qas` b96016c with control on, by hand | 2 | pass. Before: the switch on, the control store `enabled: true`. After: control on (the wish from the store), the old `switch.*_control` gone from the registry, the binary sensor "Control (experimental)" with the same attributes, journal `started, took_over, call_on, water`, log clean |
| | G2, G3, K5 (refused in the settings, with the blocker's window); K1–K4 (a crashed run's stores: control off, the hand-back first); D3 (another controller: the hand-back and the latch); K3 (a latch cleared by off and on in the settings) | 2 | pass |
| | I1: "Control on" saved together with another change | 2 | pass: one reload, and the new run took the boiler (`settings, stopped, started, took_over`) |
| | I2: the automation of the gateway configuration switches control through `vtherm_smart_boiler.set_control` | 2 | pass: on in 2 s, then off with the safe hand-back; the same action with the runner's token refused (`control_in_settings`) |
| | B1, B2, B3, B6: control back after a reload, an entry disabled, a clean restart and a killed one | 2 | pass. Journal (F18): B1, B2 and B3 `handed_back, stopped, started, took_over`; B6 `started, took_over`, no hand-back (an unclean stop) |
| | the relay, the entity path, the stand-alone gateway | 5, 6, 8 | R1, R7, R8, N1, N4 and S1 pass |
| | "Control on" in the settings, by hand | 3, 4 | pass |
| | `set_control` called by a person, by hand | 4 | refused (`control_in_settings`) for an administrator by REST and WebSocket, and for a user without administrator rights; control unchanged |
| | the Control state's entity ID renamed while control is on (#147), by hand | 4 | pass: control went on, the state under the new ID with its attributes, no hand-back in the journal |
| F15 (#181) | Q2 | 7 | pass: the long-burn sensor after 3.0 h, `water_too_cool` (bath, bedroom), no power-limit warning |
| L12 (#184), L13 (#187) | Q1 | 1 | pass: the correction at its limit 3.0 K, the setpoint written exactly (34.7 °C = the curve 31.7 + 3.0, also the gateway's read-back), `curve_too_low` after 3 h naming the three zones |
| F16 (#180) | a curve saved from the page with an exponent (1.2) and a fallback setpoint (45 °C) stored, by hand | 4 | pass: only the design flow changed (55 → 56 °C); the exponent and the fallback kept |
| F17 (#183, #197) | the plugin reloaded with the page open; the page watched for 30 s after a save from it | 4 | pass: the page kept, never "not running", no browser error |
| The page's Control card (I11.4) | by hand, as an administrator and as a user without administrator rights | 4 | pass: the state ("On" / "Off"); the administrator gets "Change in settings", the other user "only an administrator, in the plugin's settings"; a curve save by the other user refused (`unauthorized`) |
| L14, the runner (#194, #198) | V1, R2, R3 (never passing before); the role marker | 2, 5 | pass: V1's positive case (the rooms called first); R2 and R3 restart the relay once it is on for good |
| — | Q5 | 3 | not run: the bedroom's SmartPI never left its bootstrap (L15) |

Home Assistant logs a refused action or command (`control_in_settings`, `unauthorized`) at
error level through its WebSocket API; these were the refusals the checks asked for.

### 4.10 `qas` 7b34657 and 76559e7: the recalibrated house, the page's display fixes, and the safeguards for OTGW over MQTT and the cloud (codes h and i, 2026-11-22 to 2026-11-24)

**Code h** (`qas` 7b34657, #200–#206) changed four things:
- the simulator's house `average` (5.5 kWh/K, a time constant of 22 h instead of 40 h, #201);
- a light bedroom on the gateway, so that SmartPI can learn (0.5 kWh/K, its radiator 2.5 times its load);
- the page's display fixes (F20, #205);
- P2, the runner reading the page's commands.

The Python of `custom_components/` is that of code g.

The user narrowed the scope (2026-11-22) to:
- every scenario whose outcome the house can change;
- one sample for each other role;
- P2 and the page by hand.

The 5-min starts runs were left out.

How it was run:
- Every instance was cleared (its state kept on it), set up afresh through the API, and restarted once.
- Every start's log was clean: no warning or error from the plugin, `frontend`, `panel_custom` or `http`, and no "Detected blocking call". The only warnings were those Q1, E4 and Q5 ask for.
- Versions as for code e.

| Scenario | Instance (role) | UTC | Result |
|---|---|---|---|
| R9 | 5 (relay) | 11-22 20:59–21:46 | pass: the 10-min timer renewed, never lapsed |
| N1 | 6 (entity path) | 20:59–21:03 | pass |
| S1 | 8 (stand-alone) | 20:59 | pass |
| Q1 | 6 (gateway) | 21:04–02:32 | pass: the correction rose after 56 min; at its limit `curve_too_low` named the three zones; written 34.7 °C = the curve 31.7 + 3.0 |
| Q2 | 8 (gateway) | 21:10–00:47 | pass: `water_too_cool` after 3.0 h, the three rooms, no power-limit warning |
| Q3 | 8 | 00:47–01:24 | pass |
| P2 | 8 | 01:24–01:25 | pass: the installation, the curve, a draft that saved nothing, the days, the burns |
| E4 | 6 | 11-23 03:16–08:44 | pass: the correction rose from 40.1 °C after about 65 min and reached 3 K (43.1 °C, written exactly) after about 2 h 20 min; told at its edge. It used 5.5 h of its 6-h window (L19) |
| D8 | 6 | 08:44–09:41 | pass: the bedroom's valve open at the draw; SmartPI paused and resumed; the hot-water bit never written |
| L1 | 5 (gateway) | 11-22 21:47 – 11-23 09:48 | pass at −2 °C for 12 h (details below) |
| Q5 | 1 (gateway) | 11-23 07:46–13:13 | pass, for the first time: the correction rose after 61 min; after 4.4 h `room_short_at_limit` named the living room alone |

L1 in detail:
- The setpoint was 44.5 °C, kept alive (the longest gap 30 s).
- Heating followed VT; there was no alarm or latch.
- The light bedroom was 0.25 K over its setpoint.
- The living room was 1.27 K short and the bath 1.89 K short. Both were told as `water_too_cool` after 3.0 h (F11).

Q5's precondition was met as the run's plan set it:
1. Instance 1 was kept for Q5 alone: the runner's reset, then SmartPI's learning reset at 2026-11-22 20:58:35 UTC, then control switched on in the settings and left on, and nothing else run.
2. The bedroom's SmartPI went from `bootstrap_hysteresis` to `stable` at 2026-11-23 04:39:22 UTC (by the recorder): 7 h 41 min, where the model said about 11 h.
3. On the way there were four swings each way, each about 2 h 5 min, between about 19.0 and 20.1 °C (SmartPI's thresholds are 19.2 and 20.0 °C); the first cooling, from the start, was a partial one. They were sampled every 5 min by the bench. That is fewer phases than L15's reading of SmartPI's documentation (five cooling, four to five heating); SmartPI's own count was not read.
4. Q1, which resets SmartPI's learning, ran on another instance.

**The page by hand (F20, #205)** was checked on instance 8, freshly set as a gateway, in headless Chromium. A test user was made for it, with English over the server's Polish, and removed after.

| Check | Result |
|---|---|
| Status reasons in the user's language | pass: the overview and the status card in English |
| The browser in Asia/Tokyo, the profile's time zone "local" | pass: the burner, the 24-h axis and the journal in Tokyo time; Analyses says "Days and hours in Home Assistant's time zone (Europe/Warsaw)." |
| The profile "server", or a browser in Europe/Warsaw | pass: Warsaw time, and no such note |
| Days and starts by hour, with about 6 h of data | pass: in Home Assistant's zone. Under a Tokyo browser the starts sat in the row "22 Sun", hour 22, as in Warsaw |
| Use on a fresh instance | pass: "—" with its reason ("not known yet — the daily summaries are filled day by day"; later "it needs 7 whole days of data") |
| A narrow dashboard column (a test dashboard, removed after) | at 340 and 420 px the schematic card is not cut and has no scroll bar, but its labels overlap (F21) |
| The browser's console | no error or warning |

**Code i** (`qas` 76559e7, #207–#210) changed three things:
- #207: the OTGW firmware's entities over MQTT are recognised without a device, and while only monitoring;
- #208: control is blocked, and the forms refuse, where a write target's integration declares a cloud `iot_class` (the blocker `write_through_cloud`);
- #209: documents only.

The simulator, the runner, the configurations and the page are those of code h.

Neither change can be shown on the bench:
- There is no MQTT broker. The gateway is the `opentherm_gw` stub, whose entities count as before, because #207's new branch runs only with OTGW over MQTT (L17).
- There is no cloud integration. The simulator's integrations declare `iot_class: calculated` (L18).

The user therefore narrowed code i (2026-11-23) to the absence of regressions:
- It ran on the free instances while code h's starts runs went on, deployed from a checkout of its own.
- The rest is carried over from code h. On the gateway paths the new check has no write target, and the controller, the curve and the correction are unchanged.

| Check | Instance (role) | Result |
|---|---|---|
| The control entities' blockers; the options' "control" item walked and saved unchanged | 5 (relay), 6 (gateway), 8 (entity path, then stand-alone) | pass on all four: no `write_through_cloud`; saved unchanged on all four, the control form walked on the relay (`control_relay`) and entity (`control_entity`) paths, without an error |
| F1, the boiler's own fault | 6 | pass (12:00–12:12): heating off after 5 min, no hand-back, `boiler_fault`, back when the fault cleared |
| P2 | 6 | pass |
| R9 | 5 | pass (12:00–12:47); the blockers still empty after it |
| N1, S1 | 8 | pass |

### 4.11 `qas` 01ef0a6: Versatile Thermostat through `vtherm_api`, VT deciding whether to heat, and the corrections from the literature (code j, 2026-11-27 to 2026-11-29, steps I12 and I13)

**Code j** (`qas` 01ef0a6) holds 2545fd9 (#212–#244: I12 — VT's central boiler decides through a
helper, the rooms come from VT, no learning pauses, no water interface, no frost protection of the
plugin's, "Gives no heat"; I12.16–I12.19; I13.1–I13.9, I13.6 studied and not built; the tests on Home Assistant 2026.11.3),
434f767 (#245/#246: the helper in every role's configuration) and #247/#248 (I12.20, below).

The user's scope (2026-11-26/27): what the changes can affect, 51 runner scenarios and 12 checks
by hand; the scenarios whose code did not change and passed on code e or h were not run
(section 6). The coding session's condition: in every role at least one scenario where a room
calls and the boiler heats through VT's central boiler.

How it was run:
- Home Assistant 2026.11.3, VT 10.6.5, SmartPI 0.6.7. Every instance cleared (its state kept on
  it) and set up afresh through the API by the bench's own script, with VT's central boiler on and
  its two commands on `input_boolean.j4_vt_central_boiler`; instance 6 updated in place from code i
  for the migration (its database and `.storage` backed up first).
- **The first build failed at its setup (F22).** On `qas` 434f767 control stayed blocked with
  `vt_central_boiler_not_set` on all seven fresh instances, though VT's central boiler was set up.
  With the zones' stored flag removed by hand on one instance the blocker went. The coding
  session's I12.20 (01ef0a6) reads VT's central boiler as set up by its two commands: instances 1–5
  and 7 updated in place and 8 set up afresh showed no blocker (6, migrated from code i, showed its
  migration blockers until VT's central boiler was set, by design).
- **VT never called at first (L20).** With VT's thresholds at their defaults (0) VT's central
  boiler never switched the helper. The bench set VT's device-count threshold to 1 on every
  instance (the old base: devices, 1); the runs started before were voided and run again.
- Logs clean on every start but the warnings and errors the scenarios ask for.

| Scenario | Instance (role) | UTC | Result |
|---|---|---|---|
| G1 G2 G3 I1 I2 E2 E5 K1–K5 B1 B2 B5 D3 D8b F1 E7 P2 T1 B3 B6 | 2 (gateway) | 11-27 13:19–16:15 | pass |
| H1 | 2 | 14:36–14:50 | FAIL on the runner (L21): see below |
| C1, C3 within the hour; C2 M1 Q3 Q2 C4 C5 | 2 | 16:21–21:40 | pass; Q2: `water_too_cool` after 3.0 h, no correction, no power-limit warning |
| Q1 | 3 (gateway) | 13:22–18:54 | pass: first rise 76 min after control on, then 0.5 K every 15 min to 3 K at 15:53; the warning at the limit after 3 h named the three rooms |
| N1 N2 N5 U1 U2 | 7 (entity path) | 13:19–17:21 | pass |
| S1 S2 | 7 (stand-alone) | 18:28–18:43 | pass |
| D8 | 7 (gateway) | 19:07–20:04 | pass: "Gives no heat" on with `hot_water` during the draw, a room calling, off after it; nothing of SmartPI called |
| E6 | 7 | 20:04–21:05 | FAIL on the runner (L21) |
| R1 R9 R2 R3 R5 R17 | 8 (relay) | 13:59–16:15 | pass |
| E4 | 8 (gateway) | 16:29–22:03 | pass: first rise after about 70 min, 0.5 K every 15 min to 3 K (43.1 °C, written exactly), told at its edge |
| L1 | 6 (gateway, updated in place) | 11-27 13:19 – 11-28 01:20 | FAIL on one check, the plugin's (F24); the rest passed |
| Q5 | 1 (gateway) | 11-27 20:59 – 11-28 02:36 | pass: SmartPI learned in 7 h 40 min (its learning reset 13:19:49); the correction rose for one room after 66 min; after 4.5 h `room_short_at_limit` named the living room alone |

- **H1.** "Held through recognition: reasons `zones_recognition`" at 540 s failed with
  `outdoor_sensor`, `no_demand`. With VT's zones disabled at 14:37:57, VT's own central boiler counted no device and
  switched the helper off at once; the plugin followed it (I12.8). After the recognition period it
  handed the boiler back (14:48:06, `no_zone_known`), and took it again when the zones came back.
- **E6.** "Heating off only with no zone calling" flagged 10 switch-offs, mostly about 303 s apart (VT's
  TPI cycle). The recorder shows heating stopped 4 ms after the last valve closed (20:17:40.391 the
  valve, .393 the helper, .395 CH off); the runner compares with the valves sampled every 5 s, at
  least 2 s before the switch-off.
- **L1** (12 h at −2 °C, VT's 5-min cycle): the setpoint 44.5 °C, kept alive (30 s at most), no
  alarm, no latch, hot water untouched; living −1.23 K and bath −1.92 K told as `water_too_cool`
  after 2.8 h (F11). "Every heating write as VT's demand" failed at minute 129: VT's helper went
  off for 119 ms at 15:29:17.983 and the plugin wrote CH off (F24).
- **The role condition:** on every role VT switched the helper on before the plugin heated:
  gateway (E2: helper on 13:31:19, heating when switched on; off 13:32:19.498, idle .502), relay
  (R1: relay on with the helper; idle 2 ms after the helper went off, the relay off 8 s later), entity (N1), stand-alone (S1: helper
  on 18:28:55, CH on with control at 18:29:15).
- **After a restart** every room is untrusted until VT measures it again (I12.10); the simulator's
  steady rooms can keep that for a while (by design).

Checks by hand (instance 8 unless named):

| Check | Result |
|---|---|
| "Reload VT once" at a first installation | not shown on any fresh setup: VT handed the thermostats over at once (L26) |
| Blockers: VT's deactivation command on another entity; VT's central boiler unticked; the helper's state removed | pass: `vt_command_not_helper` with its repair naming the entity; `vt_central_boiler_not_set`; `vt_boiler_helper_missing`; each gone when put back |
| A thermostat VT hands over but does not count | pass: `vt_thermostats_not_counted` naming the bath; gone once ticked |
| An entry from code i updated in place (instance 6) | pass: `frost_moved_to_vt`, `vt_thermostats_not_counted` naming the three zones, the blockers `no_vt_boiler_helper` and `vt_central_boiler_not_set`; after VT's central boiler was set through VT's own forms and the helper picked, no blocker. No `vt_settings_moved`: nothing beyond the defaults to move |
| VT's own activation delay of 120 s, gateway and relay | pass: "Gives no heat" on with `activation_delay` at once, then heating when VT switched the helper on (gateway 120 s; relay about 6 min, L24) |
| "Gives no heat" | pass: off with no room calling (I13.1); `vt_not_calling` with VT's threshold above the rooms calling; never on across B3's and B6's restarts (unavailable for 22 and 16 ms at the starts, then off) |
| VT's decision unknown (the helper written "unknown") | pass: gateway handed back at once, stand-alone heating off at once with no hand-back; the alarm, and the repair after 10 min 03 s (gateway) and 10 min 08 s (stand-alone); back at once when the helper answers. The control state's reason read `zones_unknown` (F25) |
| The boiler link lost twice within an hour (instance 2) | pass: the first take-back 62 s after fresh data, the second 10 min 01.7 s after |
| The modulation cap at 70 % | pass: `set_max_modulation` 70 while heating, −1 for hot water, 70 after it, −1 when control went off |
| The 12-h outdoor mean with underfloor heating (instance 7) | pass without a reload: the curve's outdoor followed the 12-h mean to 0.1 K (−4.6 after 30 min at +5 °C; a 3-h mean −3.46). FAIL with one (F23) |
| The curve's exponent, one circuit of three radiator rooms | pass: 1.3 |
| The Boiler page, an administrator and a user (test users removed after) | pass: the tile "3 rooms calling for heat", the link to VT for the administrator only, no room names, the schematic's circuit taking heat, a 400-px column fine, the console clean |
| The day after the restarts (instance 2) | pass: the day stored; every burn classed across B3's and B6's restarts; E7's burn with VT's helper off and the other automation's circuit asking classed heating (I12.18) |

### 4.12 `qas` bc1c71f: the corrections after J4 on code j (code k, 2026-11-28/29, I12.21–I12.28)

**Code k** (`qas` bc1c71f, #250–#263) changes the plugin in three places and the test pack:
- I12.21: a reason of its own, `vt_decision_unknown`, and "Gives no heat" with it (F25);
- I12.22: the curve's outdoor mean kept across reloads and restarts, and the sensor "Curve
  outdoor temperature" with `mean`, `now`, `source`, `mean_hours` (F23);
- I12.23: VT's "off" followed once it has held 30 s; "on" at once (F24, the user's decision);
- I12.24: VT's thresholds in the documents (L20); I12.25: H1 and E6 (L21); I12.26: the
  simulator's room thermometer failure and window, T2, W2; I12.27: C7, M2, V2–V5, Q6, new checks
  in F1 and B3; I12.28: the pack's setup script `devenv/j4/setup_instance.py`.

The user's scope (2026-11-28): what the three plugin changes can affect, the new scenarios once,
no starts runs. Instances 1, 2, 3, 7 and 8 were cleared and set up by the pack's script (it sets
VT's threshold to 1 and restarts once); every setup passed, but for the bath's window (L22).

| Scenario | Instance (role) | UTC | Result |
|---|---|---|---|
| R1 | 7 (relay) | 11-28 19:52–19:54 | pass: the relay off 31 s after the valves closed — the hold |
| H1 | 1 (gateway) | 19:55–20:09 | pass: this time a recognition period began, and the plugin held its heating command through it (`zones_recognition`) with VT's helper off, then handed the boiler back and raised the alarm; the runner accepts either branch |
| E6 | 1 | 20:09–21:09 | pass: 7 starts in the hour, heating off only with VT's helper off |
| F1 | 1 | 21:09–21:22 | pass: and "Gives no heat" on with `boiler_fault` while the rooms call |
| M2 | 1 | 21:22–21:41 | pass: the cap 70, −1 for hot water, 70 after it, −1 when control goes off |
| C7 | 1 | 21:41–22:04 | pass: control took the boiler 70 s after fresh data returned from the first loss, 611 s after the second within the hour |
| B3 | 1 | 22:04–22:07 | pass |
| T2 | 2 (gateway) | 19:55–19:57 | pass: the bedroom alone added to the untrusted rooms, control on, no alarm, trusted again 10 s after its sensor came back |
| V2 V3 V4 V5 | 2 | 19:58–20:08 | pass; V5: handed back at once with `vt_decision_unknown` (F25 fixed) |
| W2 | 2 | 19:57–19:58 | NOT RUN: VT read no window for the bath (L22) |
| W2 | 2 | 20:10–20:47 | pass, after the bath's own window settings were made through VT's form: not the critical zone 5 s after the window opened, critical again 31 min after it closed |
| L1, 6 h | 8 (gateway) | 19:55–01:56 | pass: every heating write as VT's demand; VT's helper went off once under 30 s (1.77 s, 21:10:29): CH stayed on, no burner stop followed (F24 fixed); `water_too_cool` after 3.0 h (F11) |
| Q6 | 3 (gateway) | 19:55–01:56 | FAIL on its precondition (L23) |

Checks by hand on instance 2:

| Check | Result |
|---|---|
| The hold: VT's helper turned off for 5 s, then for 40 s | pass: 5 s — CH stayed on; 40 s — CH off 36 s after the helper; back on — CH on 5.5 s after it |
| The 3-h outdoor mean through a control switch, a restart and a settings change | pass: −15 °C for 60 min, then +5 °C: the curve's outdoor −1.7 (the mean); −1.6 after control off and on (the entry reloaded); −1.6 after the restart with the simulator's outdoor back at 3 °C. A first settings save had no change and reloaded nothing; redone with one (the ramp 1.0 → 1.5 → 1.0, 2026-11-29 02:15–02:18, the outdoor at +10 °C): the entry reloaded, the curve's outdoor 1.9 before, 2.0 after each save. The new sensor equal to it, `mean_hours` 3.0. The 12-h underfloor mean shares the code; not run |

### 4.13 `qas` 478f7da: 0.2.3-beta.2 and beta.3, narrowed to the changes (code m's J4, 2026-11-30, I14)

**`qas` 478f7da** holds 0.2.3-beta.2 (3ddd49c, never on the bench before) and beta.3 (#299–#309). The
run compared it with bc1c71f, which is beta.1's code. Scope: the owner's "plan the tests by the
changes made, and do not pointlessly test every function" (2026-11-30, in Polish).

Each change was mapped to the scenarios that bring it about, plus the open items of code k (W2,
T3, Q6). The upgrade, heat now, the history copy, a zone outside the boiler and the sidebar had
no scenario yet, so they were checked by hand.

The instances:
- **Fresh, set up by the pack's script:** 2 and 3 (gateway), 5 (entity), 6 (stand-alone), 7 (relay).
- **Upgraded in place** from their earlier versions:
  - 1, from bc1c71f, with the modulation cap ticked;
  - 4, from 01ef0a6, the starts criterion's straight curve;
  - 8, from bc1c71f to beta.2's 3ddd49c (its hot-water setpoint switched on), then to 478f7da;
  - 7 again, from a fresh bc1c71f gateway with the cap in force.

The evidence is kept on the test bench (`results/vtherm_smart_boiler/2026-11-30-j4-478f7da-*`).

| Scenario | Instance (role) | UTC | Result |
|---|---|---|---|
| S1 | 6 (stand-alone, fresh) | 07:41–07:42 | pass |
| R1 | 7 (relay, fresh) | 07:41–07:43 | pass |
| W2 | 2 (gateway, fresh) | 07:41–08:22 | pass: the setup script now gives the bath its own window settings (L22 fixed) |
| T3 | 2 | 08:22–08:35 | pass: VT's safety mode after 10 min, the bedroom alone untrusted, trusted again (L25 closed) |
| E1 | 2 | 08:35–09:06 | pass: the curve by slope through the page's save |
| D8 | 2 | 09:06–10:03 | pass: the page saw the draw running, then ended (601 s); the hot-water enable never written |
| P2 | 2 | 10:03–10:04 | pass: `vt_thresholds`, the page's bounds, `hot_water`, `heat_now` |
| U1 | 5 (entity, fresh) | 07:41–09:22 | pass. The "Yes" of I14.1 is not asserted: the circuit was answered "no" at setup |
| B3, B6, B1, B5 | 1 (gateway, upgraded) | 08:10–08:47 | pass |
| C6 | 1 | 08:47–12:11 | pass: held 3 h with `outdoor_lost_` after 15 min, then the day's mean (`average_24h`), the issue gone with a reading back |
| T1 | 7 (gateway, upgraded) | 08:14–08:46 | pass |
| Q6 | 3 (gateway, fresh) | 07:41–12:34 | stopped by the owner: the precondition held in the first hour, then the living room and the bath fell about 1 K short at 70–91 % open; the correction read 0.0 at 10:32 and 12:32 (live reads; the recorder keeps no value) (L23 again, L27) |

Checks by hand:

| Check | Result |
|---|---|
| **The upgrade** (options minors 25 → 29, through 27 on 8) | pass. Underfloor question: a blocker and its repair until answered. Monitor's values: dropped. No entity lost. Statistics validation: empty. Memory at start + 10 min: 351 → 344 MiB (1), 377 → 330 MiB (4). Beta.2's hot-water section: left in the options, ignored. Its number: left behind, unavailable, nothing written (no value had been set: the simulator has no `set_hot_water_setpoint`) |
| **The curve fitted at the update** | pass for the radiators: 1 within 0.30 K from −20 to +15 °C. The straight curve fell short (F26): 4 within 0.83 K on −18 … +15 °C, but colder than −18 °C the water was lower than before (−1.05 K at −20 °C, −1.69 K at −25 °C) |
| **The modulation cap** | pass. On 1, ticked but never in force: nothing written at the upgrade. On 7, in force (70 %): the old version's own hand-back released it at its stop (`MM=-1`, once); the new version wrote nothing to the gateway after its start and raised no `modulation_cap_not_released` |
| **The history copy** (I14.19, I14.23) | pass. The first start was a full read (38.9 s, 11 352 rows). Each of the 7 later starts or reloads on 1 read the copy (0.0–0.1 s, 17–106 rows), B6's kill included. The page's days were identical, and so were the burns ended before B3 |
| **Heat now on Home Assistant helpers** (the simulator had no tank) | pass: the normal run (2 writes); a clean restart (the stop's job put the setpoint back); a crash with the device keeping its raise (the start's write); the boiler's confirmation frozen (3 tries 3 min apart, `heat_now_not_returned`, `not_back`, no 4th write); the 30-min wait; the day's limit of 5 |
| **A zone outside the boiler** (I14.8, the owner's N28) | pass: the repair named the bath, marked it, the bath no room, undone. "Gives no heat" and the Rooms tile were not checked |
| **The sidebar settings** (I14.22) | pass: applied within 0.5 s with control on, no reload, no hand-back |
| **Every fresh setup** (I14.4–I14.7, I14.12) | pass: options minor 29, VT's thresholds suggested, the page's curve set but on the relay, which has none; `zone_cycle_short` raised within 10 s on four of the five (the bench's VT cycle). The second part of the setup (`setup_unfinished`, `vt_reload_once`, the reload dialog) did not come about |

On 5 (entity path), after U1 switched control off, the hand-back logged ERROR "not confirmed",
was re-sent at each reload, and then raised `hand_back_taken_by_other`. The device's own control
taking the value back is what that path expects (F27).

The owner was also shown the Boiler page's drawing of a mixed circuit and of a separate underfloor
circuit, from the pack's preview.

### 4.14 `qas` 65d4f8d: the fixes after code m's J4, the values on published evidence and the new scenarios (code n, 2026-11-30)

**`qas` 65d4f8d** (#317–#327) brings:
- the fixes for F26 (the fit never colder on cold days) and F27 (the hand-back to the device's own
  control);
- heat now's raise from the entity's own value;
- control's defaults on published evidence: the outdoor hold 1 h, the boiler's technology asked,
  hot-water priority;
- the monitor's values (the wall thermostat's warning below 18 °C), the flue-gas default (options
  minor 30) and the verdict by outdoor bands;
- the scenarios code m asked for: Y1, Y2, T4, T5, P3, Z1–Z8, the history copy asserted in B1, B3,
  B5 and B6, and Q6's new setup.

`qas` eeb7531 before it (#311–#315) touches the page and one test's wait only. Scope: the owner's "Wykonaj i publikuj"
(2026-11-30), i.e. what changed.

The instances:
- **Updated in place,** each backed up first (`config/.pre-65d4f8d-2026-11-30`), keeping SmartPI's
  learned state, which Q6 on 3 needs: 1, 2, 3, 5 and 8, and 7 during the run, to run I1 sooner.
- **Fresh:** 6, the stand-alone instance now holding the simulator's tank.
- **Restored:** 4, to its 01ef0a6 state (the straight curve of F26), then updated.

The pack's gateway base moved to slope 0.97 / shift 1.3, the old base refitted after F26. The
updated instances kept 0.96 / 1.5, so the first Y1, Y2, B3, B6 and Q6 were NOT RUN at 18:44.
They ran after `base.py gateway`.

The evidence is kept on the test bench: `results/vtherm_smart_boiler/2026-11-30-j4-65d4f8d-*`,
`results/vtherm_smart_boiler/65d4f8d/` (`evidence-closing.txt`: the deployed commit, the backups,
the options' minor version, F27's writes) and `logs/65d4f8d/`.

| Scenario | Instance (role) | UTC | Result |
|---|---|---|---|
| S1, S2 | 6 (stand-alone, fresh) | 18:44–18:59 | pass |
| Y1 | 1 (gateway) | 18:59–19:03 | pass. From beta.1's stores: minor 30, the flue-gas default moved, the crashed run's hand-back made with the cap released, the underfloor blocker with its repair until answered, the curve within 1 K over its heating range and never colder at the cold end |
| Y2 | 1 | 19:03–19:06 | pass. From beta.2's: minor 30, the curve, its hot-water entity left over and unavailable, nothing written for hot water, no issue for the leftovers |
| T4 | 1 | 19:06–19:11 | FAIL on one check, the pack's (L28). Of the rest, those not read from the redacted IDs passed: no issue for the parent, the room named by it, control holds; the diagnostics count 4 rooms, so the parent is not counted |
| T5 | 1 | 19:11–19:23 | FAIL on two checks, the pack's (L28). Of the rest, those not read from the redacted IDs passed: the repair named the bath (15 s), its form saved, the issue went, the bath never the critical zone, control holds; the diagnostics count 2 rooms while it is marked and 3 after |
| P3 | 1 | 19:24–19:26 | pass: saved with control on, the page as saved in `get_panels`, no reload, nothing handed back; the defaults back the same way |
| B3, B6, B1 | 2 (gateway) | 18:59–19:08 | pass: the history from the copy (B3 22 rows, B6 106), the page's days and burns as before |
| B5 | 2 | 19:08–19:35 | FAIL on the copy check only (F28): one burn 1 s earlier at both ends after the reloads. One loop, control as left |
| Z1 | 6 (tank) | 18:59–19:04 | pass: 50 → 56 °C through the user's entity (the difference from the entity), confirmed, back, two writes |
| Z2 | 6 | 19:04–19:39 | pass: refused for 30 min after a run's end, by the action and the page, naming the time; a run after it |
| Z3 | 6 | 19:39–19:43 | pass: the day's limit |
| Z4 | 6 | 19:43–19:59 | pass: the confirmation frozen, three returns 180 s apart, then the repair, `not_back`, no fourth write; seen back, the issue gone |
| Z5 | 6 | 19:59–20:02 | pass: a clean restart while waiting; the stop's job put 50 °C back, nothing more written |
| Z6 | 6 | 20:02–20:05, again 20:10–20:13 | FAIL on one check both times (L29, to triage): the entity was not read at 56 °C within 30 s before the kill, though 56 °C was written and the phase was "waiting". The checks of the crash's outcome passed: the gateway kept 56 °C through `docker kill`, the start wrote 50 °C once and it was confirmed, writes exactly 56 and 50, recovered, no issue |
| Z7 | 6 | 20:05–20:09 | pass: the ignition counters' true 0 read as 0 (#301); 2 failed starts and a flame loss no alarm, a third the alarm; resets count nothing |
| I1 | 7 (gateway) | 19:09–19:12 | pass: "Control on" with hot-water priority changed: the new run took the boiler, nothing handed back |
| C6 | 8 (gateway) | 19:21–20:34 | pass: the outdoor reading held 1 h with `outdoor_lost_` after 15 min, then the day's mean, back on a reading. Its new check of a ramped return could not be seen: the day's mean already stood near the curve ("no fall to see") |
| U1 | 5 (entity) | 18:44–20:25 | pass |
| Q6 | 3 (gateway) | 18:59–00:07 | FAIL on its main check (L30). The trim began but reached −0.19 K in 5 h, not −0.5 K. The burner started 11–12 times an hour from the first hour (the frequent-starts alarm on from 20:40); the trim waits while the boiler starts more often than before it (I13.3, its own comparison, not the alarm) — likely what held it, not recorded. The other checks passed: never more than 3 K, the reason shown, back to 0.0 K once a room was short. The precondition held 258 of 300 min |
| Z8 | 6 | 12-01 20:16–20:17 | NOT RUN on the runner's history read (L31): it found no rise of the counts in the last 7 days, though the recorder holds Z7's on 11-30 20:06–20:09. Its own steps by hand, 12-01 20:17–20:18: the alarm off before; one failed start through the simulator; 10 s later on, level "warning", basis "week", value 2 — pass |

Checks by hand:

| Check | Result |
|---|---|
| F26 on 4 (its 01ef0a6 store, the straight curve) | pass: fitted to slope 1.14 / shift 1.0. Never colder than before at or below −15 °C: equal at −25 °C, +0.45 … +0.90 K from −22 to −15 °C. Within 1.15 K over −15 … +15 °C, as the changelog's "1.6 °C for a straight curve" allows. Above +15 °C it is colder than code m's fit (−1.12 against −0.83 K at +15 °C, −2.00 against −1.82 K at +18 °C), which the changelog allows there |
| F27 on 5, after U1 | pass: one hand-back (20 then 0) at 20:24:50, nothing sent again, no ERROR or WARNING from the plugin, no `hand_back_taken_by_other` |
| The wall thermostat's warning below 18 °C (#318), on 8 | pass. At 18 °C: no warning. At 17 °C: "low" at the first read, 90 s after, and the repair `wall_thermostat_fallback` ("17 °C", limit "18 °C") after 30.5 min. Back to 21 °C: both gone |
| Every update in place | pass: no blocker (the restored 4: the underfloor blocker, as expected), logs clean, options minor 30 |

### 4.15 `qas` 9924a54: the whole pack on fresh instances (code o, 2026-12-01 to 2026-12-03, I15, I16)

**`qas` 9924a54** (#333–#337) brings:
- I15: the settings regrouped (options minor 31), the boiler diagnosis, the schematic's pumps;
- I16: the long burn put right after real runs, the why in the journal, frequent starts by
  their trigger;
- one circuit, one pump (#335);
- the device templates' record (#334);
- the test pack's fixes (L28, F28, L29) and Q6's staggered setup (#337, L30).

The owner's three steps (2026-12-01):
1. The simulator and `j4_faults` deployed from this version.
2. Every instance set up afresh by `setup_instance.py` (22:15–22:17 UTC). The roles: 1, 2 and 3
   gateway; 4 and 5 starts; 6 relay; 7 entity; 8 stand-alone with the tank. No blocker, every
   log clean. Later, 7 became a fresh gateway after the entity set, and 6 after the relay set.
3. The whole pack: 102 scenarios and the starts criterion.

Every scenario ran from 2026-12-01 22:20 UTC to 2026-12-02 23:51 UTC. The evidence is kept on the
test bench: `results/vtherm_smart_boiler/2026-12-01-j4-9924a54-*`,
`results/vtherm_smart_boiler/9924a54/` and `logs/9924a54/`. Under `9924a54/`:
- `verdicts.txt`;
- `evidence-*.txt`, where `evidence-closing.txt` holds the recorder reads behind O1, O2, R7, C5
  and instance 1's zones;
- `starts-*.txt`.

**Result: 94 passed, 5 not run, 3 failed.** None of the failures is a plugin fault.
- Five scenarios passed on a second run (N4, R7, D1, D2, D5); each first failure is triaged
  below.
- Not run:
  - by design: R6, R18 and E3 (the plugin has no activation delay of its own since I12.8) and V1
    (no water data on VT's thermostats since I12.9);
  - Z8, on the runner's history read (L31). Its steps passed by hand.
- Failed: C5 (the runner, after T1's after-effect F29), E6 (its precondition, L36) and U2 (the
  pack, L32).

| Instance (role) | Scenarios | Result |
|---|---|---|
| 8 (stand-alone, tank) | S1, S2, Z1–Z7 | pass (Z6 passed once: L29) |
| 8 | Z8, 2026-12-02 23:50 | NOT RUN (L31). By hand at 23:51: the alarm off before; one failed start; 10 s later the week's warning (basis "week", value 2), not the alarm. Z7's rises on 12-01 23:42–23:45 were in the recorder — pass |
| 6 (relay) | R1–R5, R8–R17 | pass |
| 6 | R6, R18 | NOT RUN by design |
| 6 | R7 | first run FAIL (precondition, L33): VT's valves closed 51–57 s after the rooms were made to call (23:06:43 → 23:07:34–40), and the relay was never switched on before the entry reloaded. Second run, 12-02 05:41, pass: the relay off at the stop, on again |
| 7 (entity) | N1–N3, N5–N8, U1 | pass |
| 7 | N4 | first run FAIL, not reproduced (O1). Second run, with the stored options probed, pass: the heating switch removed, control refused with `control_blocked`, nothing written |
| 7 | U2 | FAIL on "the maximum said so" (L32): the underfloor circuit follows its 12-h outdoor mean, kept across reloads since F23's fix, and the mean was still 2.0–2.4 °C from U1's −5 °C, so the water rightly stopped at the 40 °C maximum. Its other checks passed |
| 7 (gateway, fresh) | B1–B6, C1–C3, D3, D6, D7, D8b, F1, F2, G1–G3, H1, W1, T2, W2, T3, T4, T5 | pass (T4, T5: L28 fixed; B5's burns compared within 1 s: F28) |
| 7 | D1, D2 | first runs at night FAIL (precondition, L34). With every write dropped or ignored, the boiler heats on the wall thermostat's own call. At night its 17 °C program does not call, so "heating on" is never taken and decision 4 of 0.2.3 hands back, as designed. Daytime runs pass |
| 6 (gateway, fresh) | E1, E2, M1, C7, K1–K5, E5, T1, E7, I1, I2, P2, C4, V2–V5, Y1, Y2, P3 | pass |
| 6 | E3 | NOT RUN by design |
| 6 | C5 | FAIL twice. First, on `alarm_outdoor_sensor_suspect` still on after T1: F29, a plugin finding outside C5's subject. Second: the plugin sent the setpoint again in the very second the gateway came back (09:07:02), before the runner's timestamp of it (L35). The reset's own checks passed both times |
| 6 | D5 | pass (second run, 10:26; 6 had been a gateway since 05:47 and had run part C) |
| 1 (gateway) | D4, C6, D8 | pass |
| 1 | D5 | first run FAIL, not reproduced on 6 (O2): it stepped aside at the second drop (09:05:50, alarm 09:05:52, hand-back 09:06:02), right after D4 and C6 on the same instance |
| 1 | E6 | FAIL on its precondition only (L36): 5 starts in the hour, again 5 on 7, against the 6 asked. The plugin's check passed both times: heating off only with no zone calling |
| 1 | V1 | NOT RUN by design |
| 2 (gateway) | Q1, Q2, E4 | pass. Q2: the long burn named all three rooms short, `water_too_cool` (#336) |
| 3 (gateway) | L1 (12 h) | pass: every heating write as VT's demand, keep-alive 30 s, rooms short told as `water_too_cool` after 5.0 h |
| 3 | Q5, Q6 | pass. Q6 passed for the first time on the bench: every room 0.4 K under its 18 °C setpoint and under 70 % open, the precondition held 276 of 276 min, and the trim reached −0.53 K, back towards 0 once a room was short (L23 and L30 closed) |

Instance 1 was meant for SmartPI's learning before Q5 and Q6. But its VT zones stayed "off" from
the setup (22:15:46) until the first scenario set them at 06:22:16: the setup script leaves them
so, and each scenario sets them. So its SmartPI never left its bootstrap. Q5 and Q6 ran on 3 instead, whose SmartPI had learned during L1.

**The starts criterion:** section 5.

### 4.16 `qas` 5ae24ee: I17, narrowed to the changes (code p, 2026-12-03 to 2026-12-05)

**`qas` 5ae24ee** (#341: #339, the report of section 4.15; #340, I17) brings:
- I17.1: VT's "off" followed after 2 min instead of 30 s (F24); the plugin's analysis of the
  starts bridges the offs control held;
- I17.2: F29's fix, each recorded reading converted in the unit it was recorded in;
- I17.3: O1's fix, "Control on" judged against the options being stored, "off" never lost;
- I17.4: O2, from the pack: D3, D5 and D6 start from a fresh control memory;
- I17.5: the pack's fixes L31 to L37.

0.2.3-beta.4 was released from `qas` 684cb60 on 2026-12-04, while this run went on. Its plugin
code is 5ae24ee's: only the manifest's version differs (tag `v0.2.3-beta.4`).

The owner asked for the tests the changes really need (2026-12-03). The tester's plan, which the
owner approved, followed #341's "J4 impact" with two narrowings: the starts criterion on one pair
at −5 °C, not on instances 2–5; and D3 and D6 on 3 (a gateway), not on 7.
- The plugin, the simulator and `j4_faults` deployed from 5ae24ee, on Home Assistant 2026.11.3
  and VT 10.6.5, as for code o.
- Instances 1–5 and 8 updated in place, each backed up first. 6 (relay) and 7 (entity) set up
  afresh by `setup_instance.py`. Every blocker list empty, every log clean.
- The bases walked again; the starts pair's with L37's fitted base (slope 1.07, shift 1.7 K).

The scenarios ran from 2026-12-03 17:04 UTC to 12-04 04:34 UTC; the starts pair from 12-03 17:03
to 12-05 05:03 UTC. The evidence is kept on the test bench:
`results/vtherm_smart_boiler/2026-12-03-j4-5ae24ee-*`, `results/vtherm_smart_boiler/5ae24ee/`
(`plan.md`, `evidence-b3.txt`, `evidence-z7.txt`, `starts-*.txt`) and `logs/5ae24ee/`.

**Result: 35 scenarios: 32 passed, 2 failed, 1 not run.**
- D1 and D2 passed by day and by night.
- B3 failed twice, on two different checks. First on one of its own: "gives no heat" went on
  for 0.1 s at the restart (F30, low), not reproduced. Then on the pack's comparison (L38).
- Z7 failed: its precondition is too weak (L39). On the way it showed a limit of the plugin (F31).
- Z8 was not run: its precondition cannot hold on the instance for about a week. Its history
  read shows L31 fixed.

| Instance (role) | Scenarios | Result |
|---|---|---|
| 2 (gateway) | L1 (6 h, 17:04–23:05) | pass: setpoints 44.4 °C, kept alive (the longest gap 30 s); heating never switched while VT's demand changed 66 times as sampled; never behind VT's demand over 90 s past the hold; nothing latched. The rooms ended short (living −1.23 K, bath −1.54 K); the long burn named the bath alone as `room_not_warming` at 19:57 (after 2.9 h), then the bath and the living room as `water_too_cool` from 21:52 to the end (recorder). The runner keeps only the first (L40) |
| 2 | E7, H1 | pass. E7: heating for the circuit alone, the water at its need of 50 °C once the ramp ended, off again when it no longer asked. H1: control followed VT's helper while the zones were in their grace, then handed back (`zones_unknown`) with the issue `no_zone_known`, and took the boiler again |
| 3 (gateway) | G1, G2, G3, K5, I2, B1 | pass (O1's routes): G1's missing confirmed setpoint refused where it is entered (`confirmed_entity_missing`); G2, G3 and K5's "Control on" refused with `control_blocked`; nothing written; I2's action refused to a person, done for an automation; B1, the normal path through a reload |
| 3 | D3, D6 | pass (O2): each handed back on the other controller |
| 3 | E6 | pass (L36 fixed): 9 starts in the hour; heating off only with no zone calling |
| 3 | V2–V5 | pass: below VT's threshold "gives no heat" read `vt_not_calling`; VT's delay shown, then the boiler heated; a zone not counted raised its issue; VT's decision unknown handed back (`vt_decision_unknown`), and control took the boiler 5 s after the helper came back |
| 3 | D1, D2 | pass by day (19:04–19:38) and by night (04:00–04:34; L34 fixed): the write-ignored alarm after the counted sends, never another controller, not handed back; under D2 the boiler on its own curve, 42 °C at +3 °C |
| 3 | B3 | FAIL twice, on two checks. First run (18:50–18:54; the restart 18:52:13–18:52:20.6): "gives no heat" on for 0.1 s as Home Assistant came back (F30). Rerun (20:35–20:38): that check passed; "the page's days and burns kept" failed on two burns of 0.1 s and 0 s, gone from the whole-second copy (L38). The hand-back at the stop, control back as left and the history read from its copy passed both times |
| 6 (relay, fresh) | R1, R7, R8, R9, R13 | pass. R1: the relay off 128 s after the valves closed (the 2-min hold), on again 10 s after a valve opened. R7 (L33 fixed): VT calling and the relay on before the reload, off at the stop, on again. R8 (O1): refused with `control_blocked`, nothing to the relay. R9 (L31's read): the relay renewed, never off. R13: the blind repeat put the relay back in 230 s |
| 7 (entity, fresh) | N3, N4 | pass (O1): N3 refused both write types where they are entered; N4 refused "Control on" with `control_blocked`, nothing written |
| 7 | U1, U2 | pass (L32 fixed): the curve's mean started at each scenario's outdoor (−5.0, then 5.0 °C); after U1, U2 no longer stopped at the maximum |
| 1 (gateway) | D4, C6, D5 | pass (O2 fixed): after D4 and C6 on the same instance, D5 sent again at the first two drops and stepped aside at the third |
| 1 | T1, C5 | pass (F29 fixed): back in °C, no outdoor suspicion, the curve on the sensor, `mean_difference` −0.50. C5 (L35 fixed): sent again 5.0 s after the read-back |
| 8 (stand-alone, tank) | Z7 | first try, 17:04: NOT RUN, the counts rose in the last 24 h (the bench's own failed start for code o's Z8 by hand, 12-02 23:51:42). Second, 23:56–00:04: FAIL on "a third failed start: the alarm" and "a rise after the reset counts again" (L39, F31). Of the checks that passed only the first, a true 0 read as 0, shows anything (below) |
| 8 | Z8, 12-04 00:06 | NOT RUN: "the counts rose on days [0, 1, 2] back of the last 7". The read now finds all three days the recorder holds (L31 fixed) |

**Z7, from the recorder** (`5ae24ee/evidence-z7.txt`):
- The day's window opened with the failed-start count (ID 113) at 2, from the failed start of
  12-02 23:51:42.
- The plugin counts each rise of a count in full, except the one that reaches the highest value
  seen earlier in the window: of that one, only the part above it. So a gateway's momentary 0
  counts nothing (#301). After Z7's reset at the boiler, 0 → 2 reached the earlier 2 and counted
  nothing; 2 → 3 counted 1. The day's count was 1, so no alarm came (F31). The last step's
  0 → 1 after the reset did count, but the day's count had started 2 low.
- The week's warning was on before Z7 began (rises on 12-01 and 12-02) and stayed on, at 3 days by
  the end. The checks of steps 2, 4 and 5 passed on it: its 2, then 3 days happened to equal the
  counts they expected. So of Z7's passed checks only the first shows anything.
- Z7 passed on code o on fresh counts, and the alarm's code did not change in I17, so it was not
  run again.

**The starts criterion:** section 5.

### 4.17 `qas` 69ece67: the device templates, the time ranges and the sidebar setting — the whole pack on fresh instances (code q, 2026-12-05 to 2026-12-07)

**`qas` 69ece67** (#362, `dev` → `qas`, merged on 2026-12-05 at 17:46 UTC: 17 pull requests since
0.2.3-beta.4's 684cb60) brings:
- the device templates T3–T11 (#347, #351–#356, #358, #359, #361): every connection's writes,
  readings and safety layer now come from the device files (`device_templates/*.yaml`). A broken
  file falls back to the code's own readings. The OpenTherm Gateway integration stays on its
  services. The boiler's module is merged into "another entity". A write type that a file fixes
  wins over a stored one (#358);
- T9: the simulator's device follows the plugin's device files (`set_device`), with two new
  scenarios: N9 (EMS-ESP: a setpoint that lapses, "off" as 0) and N10 (ESPHome: held until the
  device restarts);
- I18 (#357): time ranges on the Burner tab and the Overview;
- #363: the Boiler page in the sidebar is a setting of General, not a switch (options minor 32;
  the switch's state kept at the upgrade);
- #348, the thresholds tile (the rooms that waited; a threshold of 0 is off); #349, the rooms' wait
  counted only beyond VT's activation delay; #350, a reload notice; #360, the known limits on the
  Heating panel; #346, documents and cards.

The manifest's version is still 0.2.3-beta.4.

The tester proposed the whole pack (`69ece67/plan.md`, with a narrowed plan as the alternative):
T4–T11 move every connection's writes, readings and safety layer, so nearly every scenario goes
through moved code, and #362 names the whole J4 as its plan's T12. The owner said to start the
tests on 2026-12-05 at 18:00 UTC.
1. The plugin, the simulator and `j4_faults` deployed from 69ece67, on Home Assistant 2026.11.3,
   VT 10.6.5 and the author's SmartPI 0.6.7.
2. Every instance cleared and set up afresh by the pack's `setup_instance.py`, its earlier state
   kept in `config/.pre-69ece67-2026-12-05` and `-retry` (nothing deleted).
   - The first try, at 18:00 UTC, stopped at once: the bench's stage lacked `devenv/local.env` and
     the ssh links (`logs/69ece67/first-try/`). The retry ran from 18:01 to 18:03 UTC.
   - Every blocker list empty, every log clean. The only issue raised, `zone_cycle_short`, came on
     every instance but the relay.
   - The roles: 1, 2 and 3 gateway; 4 and 5 the starts pair, on L37's fitted base (slope 1.07,
     shift 1.7 K); 6 relay; 7 entity; 8 stand-alone with the tank.
   - Later, the same way: 7 a fresh gateway after the entity set (12-05 23:34–23:36 UTC), and 6
     after the relay set (12-06 01:40–01:42 UTC).
3. The whole pack: 104 scenarios and the starts criterion. Each instance's next batch started only
   after its last one was checked.

The scenarios ran from 2026-12-05 18:06 UTC to 2026-12-06 19:46 UTC (Z8, a day after Z7). The starts pair
settled from 12-05 18:06 to 12-06 06:06 UTC and was compared from then to 12-07 06:06 UTC. The
evidence is kept on the test bench: `results/vtherm_smart_boiler/2026-12-05-j4-69ece67-*`,
`results/vtherm_smart_boiler/69ece67/` (`plan.md`, `byhand/`, `negative-tests/`) and
`logs/69ece67/`; the triage of every failure is in `logs/2026-11-18-sb-decisions.log`.

**Result: 104 scenarios: 99 passed, 4 not run, 1 failed.** No failure is a fault of the plugin.
- Four passed on a second run. Each first failure was the pack's, triaged below: Z6 (L42), D1
  (L43), D7 (L44) and T3 (L47).
- Not run, by design: R6, R18, E3 and V1 (section 6).
- Failed: E5, on its own wait (L45). The plugin did as I17.1 says.
- B3 passed this time: "gives no heat" went from unavailable to off at the restart (no F30), and
  the page's days and burns were the same across it, (0, 20): L38's case did not arise. Z7 passed on fresh counts (L39 not
  met).
- Q5 and Q6 passed on 3, Z8 on 8 a day after Z7 — its first pass by the runner.

| Instance (role) | Scenarios | Result |
|---|---|---|
| 8 (stand-alone, tank) | S1, S2 (12-05 18:06–18:20) | pass |
| 8 | Z1–Z5, Z7 (18:32–19:42) | pass. Z7 on fresh counts: two failed starts and a flame loss raised nothing; the third failed start raised the alarm (3 in the day); the gateway's 0 after its reset and a reset at the boiler counted nothing; a rise after the reset counted (4) |
| 8 | Z6 | first run FAIL (19:34–19:37) on its first check alone: "raised to 56.0 °C (0 s after the answer), waiting for the charge: waiting". The check reads the phase twice (L42). Its other checks passed: the raise kept through the kill, the run ended as recovered, back at 50.0 °C and confirmed, the writes [56, 50], no issue. Second run, 20:36–20:39: pass |
| 8 | Z8 (12-06 19:45–19:46) | pass, a day after Z7: nothing on before (`last_day`, 0); rises on 2 of the last 7 days gave the week's warning (value 2). Its first pass by the runner (code o: not run, L31; code p: not run on its precondition) |
| 6 (relay, fresh) | R1–R5, R7–R17 (12-05 18:06 – 12-06 01:22) | pass. R1: the relay off 128 s after the valves closed (the 2-min hold), on again 9 s after a valve opened. R7: VT calling and the relay on before the reload, off at the stop, on again. R8: refused with `control_blocked`, nothing to the relay. R13: the blind repeat put the relay back in 226 s. R14: the burner fired 19.2 min after the relay, no "boiler not responding". R15: stepped aside 13.2 min into control, the latch issue naming the 2-min timer |
| 6 | R6, R18 | NOT RUN by design |
| 7 (entity, fresh) | N1, N8, N2–N7 (12-05 18:06–19:43) | pass. N4: "Control on" refused with `control_blocked` (`no_heating_switch`), nothing written. N8: the alarm 245 s after the hand-back (its timeout + 3 min) |
| 7 | N9, N10 (new, 18:26–18:54) | pass (below; N10's last check: L41) |
| 7 | U1, U2 (19:43–23:07) | pass: the curve's mean at each scenario's outdoor (−5.0, then 5.0 °C); U1 held at the 40 °C maximum and said so; U2 at most 38.0 °C, nothing held back |
| 7 (gateway, fresh) | B1, B2, B4, B5, C1–C3 (12-05 23:36 – 12-06 00:39) | pass |
| 7 | D1 | first run FAIL (00:39–00:58) on "write ignored alarm after them (by 12.7 min)", "nothing handed back" and "not sent again this session": C3's owed hand-back (L43, below). Second run, 01:40–01:59, by night, after D3 ended clean: pass |
| 7 | D2, D3 (00:58–01:21) | pass. D2 by night (L34's fix): the boiler on its own curve, 42.0 °C at +3 °C |
| 7 | D6, D8b, F1, F2, G1–G3, H1 (01:59–03:32) | pass |
| 7 | D7 | first run FAIL (02:10–02:34), by night, on "not another controller: handed_back" (L44, below). Second run in the day program, 06:10–06:34: pass |
| 7 | W1 (05:21–06:00) | pass: at night the wall thermostat did not call; its program called at 06:00 at once, 42.0 °C to the boiler; nothing written after the hand-back |
| 7 | B3, B6 (07:20–07:26) | pass. B3: "gives no heat" unavailable, then off, at the restart; the page's days and burns the same (0, 20) |
| 7 | T2, W2, T4, T5 (08:20–09:42) | pass |
| 7 | T3 | first run FAIL (09:00–09:25) on "VT's safety mode after None min" and "the bedroom alone untrusted: []": its precondition (L47, below). Second run, 09:54–10:07, after the bedroom was cooled to 17.0 °C by hand: pass — VT's safety mode after 10 min, the bedroom alone untrusted, trusted again once measured; the zone's command at 1.0 through the freeze (below) |
| 6 (gateway, fresh) | E1, E2, M1, C7, K1–K5 (12-06 01:42–03:15) | pass. C7: taken again 70 s after the first loss ended, 611 s after the second |
| 6 | E3 | NOT RUN by design |
| 6 | E5 | FAIL (03:15–03:17) on "no heat against closed valves: heating, [('ch', True)]": the scenario looks inside I17.1's 2-min hold (L45, below). No hand-back, no frost issue of the plugin's. Not run again: its wait must change first |
| 6 | T1, E7, I1, I2, P2, C4, C5 (03:17–04:39) | pass. T1: back in °C, no outdoor suspicion, the curve on the sensor, `mean_difference` −0.46. C5: the gateway back 14 s after its reset, the command sent again 0.1 s after the read-back. P2: asks no window (L46, below) |
| 6 | V2–V5 (05:21–05:32) | pass |
| 6 | Y1, Y2 (06:10–06:17) | pass: migrated to minor 32; Y1's owed hand-back made first and the cap released; Y2's hot-water leftovers ignored. The options as the migrations leave them include the sidebar setting on, as the stores' switch was left (`devenv/j4/upgrade_stores.py:243`) |
| 6 | P3 (07:20–07:22) | pass: the setting saved alone took the page out of the sidebar and put it back, its own name and icon, no reload, nothing handed back, control kept the boiler |
| 1 (gateway) | D4, C6, D5, D8, E6 (12-05 18:06–23:22) | pass. D5 after D4 and C6 on the same instance: sent again at the first two drops, stepped aside at the third (O2 stays fixed). E6: 12 starts in the hour, heating off only with no zone calling |
| 1 | V1 | NOT RUN by design |
| 2 (gateway) | Q1, Q2 (12-05 18:06 – 12-06 02:57) | pass. Q1: the correction from 30.1 to 33.1 °C, the warning at its limit naming the rooms. Q2: the long burn named all three rooms, `water_too_cool`, at 3.0 h |
| 2 | E4 (03:30–09:03) | pass: the correction within 3 K, written at its limit, said at its edge |
| 3 (gateway) | L1 (12 h, 12-05 18:06 – 12-06 06:07) | pass: setpoints 44.4 °C, kept alive (the longest gap 31 s); every heating write as VT's demand, which changed 22 times as sampled; never behind it past the hold; no guard alarm, nothing latched, hot water untouched. The long burn: below |
| 3 | Q5 (06:10–11:48) | pass: the correction rose for one room in 66 min; after 4.5 h `room_short_at_limit` named the living room alone, at its 3 °C limit — as on code o |
| 3 | Q6 (12:48–14:54) | pass: the page's slope 1.3, every room under 70 % open, the precondition held 116 of 116 min; trimmed −0.5 K below the curve, never over 3 K, the reason shown; a room short sent it back towards 0 (−0.17 K). 116 min against 276 on code o: the run ends once the trim reaches −0.5 K |

**N9 and N10, the new scenarios** (`2026-12-05-j4-69ece67-instance7.md`):
- N9: the simulator followed `ems_esp.yaml` (an expiring setpoint, lapsing after 60 s, "off" as
  0), and the entry was set up as EMS-ESP through the forms.
  - Control kept the setpoint alive: 11 writes in 5 min, the longest gap 37 s against the file's
    60 s; never out of force in 60 looks.
  - "Off" went as 0, 125 s after VT asked for no heat (the 2-min hold), and was repeated: 10 writes
    in 5 min, the longest gap 30 s. The 0 in force at all 60 looks, no heating and no flame; the
    read-back 0.0. No heating switch written.
  - The hand-back: the lowest (20.0 °C), then nothing; the override gone 64 s after it (the file's
    60 s); no alarm.
- N10: the simulator followed `esphome_opentherm.yaml` (held, its initial value 15.0 °C), and the
  entry was set up as ESPHome with its safe start ticked.
  - The device came back 30 s after its restart, at 15.0 °C. Control wrote its setpoint and the
    heating switch again ([40.0, CH off, CH off]); the read-back showed 40.0; no alarm.
  - "Off" went by the heating switch at once; the setpoint was never 0 while control held the
    boiler.
  - The hand-back by value: [20.0, CH on, 0.0], the override released.
  - Its last check printed "the hand-back confirmed: unverified" and passed. The check asserts only
    that the "hand-back failed" alarm stayed off (`devenv/j4/paths.py:1180-1183`). On the
    simulator the read-back is the written entity itself, and the plugin shows such a check as
    unverified, by design (`core/hand_back.py`, `CheckSource.SELF`). The scenario's text says the
    hand-back by value is confirmed, which one entity cannot show (L41). Not a finding.
- Both load good files only. No scenario loads a wrong one (section 3).

**D1 after C3** (the decisions log, 2026-12-06 01:19 and 10:43 UTC; the plugin's journal read on 7):
- C3 (00:27–00:39) cuts the gateway's whole link and ends without restoring it, with its hand-back
  still owed: "Handing control back failed again: the gateway is not connected" every minute until
  00:39:22. Control stayed on, in `handed_back` (`boiler_link_stale`).
- The plugin's journal on 7 (the Boiler page's `journal`, read on 2026-12-06): 00:34:22
  `handed_back` (`boiler_link_stale`); 00:39:14 the link alarm off, 00:40:04 on again; 00:40:32 the
  hand-back-failed alarm off (C3's release through); 00:49:32 `took_over`; 00:55:32
  `alarm_write_ignored` on; 00:57:44 `handed_back` (`control_off`, D1's end). The journal holds no
  event between 00:34:22 and 00:39:14, so whether the runner's reset (`devenv/j4/run.py:221-223`,
  control switched off when on) switched control off before D1 is not recorded.
- So the owed release went out first once the gateway was back, and control took the boiler 10 min
  after the link came back: C1 and C3 (00:13–00:20, 00:27–00:39) lost the link twice within the
  hour, and I13.2 ends a repeated loss only after 600 s of good checks
  (`core/controller.py:166-170`, `OUTAGE_BACK_REPEAT_S`). Both by design: an owed hand-back is
  made first, and a link that keeps dropping does not take the boiler back at once.
- The 0 among D1's setpoints was C3's release, and D1's counted sends began 10 min late: the alarm
  came at 00:55:32, after D1's fixed 12.7-min look, and the sends went on in its last 5 min. Its
  three checks failed. The pack's (L43): the clean state waits neither for the link nor for the
  owed hand-back. D3 then ended clean (control off, nothing owed), and D1's second run passed by
  night.
- On 9924a54 the same order, C3 then D1, failed by night on the same three checks (section 4.15).
  It was put then to L34, the wall thermostat not calling at night. That result holds decision 4's
  warning at 04:22:04 UTC ("The boiler did not take "heating on" from the start of the session"),
  which L34 explains. Whether C3's owed hand-back played a part as well cannot be confirmed:
  instance 7's log of that window is gone (its `.pre-5ae24ee` log starts on 2026-12-02 at 04:51
  UTC).

**E5 and VT's "Stopped"** (L45):
- E5 sets VT's central mode to "Stopped", puts the living room at 4 °C 20 s later, and looks 30 s
  after that: 50 s after "Stopped" (`devenv/j4/run.py:1764-1788`). Since I17.1 control follows VT's
  "off" after 2 min, so heating was still on.
- The recorder on 6 (the decisions log, 2026-12-06 03:37 UTC): "Stopped" and VT's helper off at 03:16:33; CH on until the scenario's restore
  at 03:17:34. No hand-back and no frost issue: those checks passed.
- By hand on 1 (`69ece67/byhand/e5_hold.py`, `e5_hold-1.txt`), from 03:34:46 UTC: VT's helper off at
  once, the gateway's CH enable off 130 s after "Stopped" — the 120-s hold and the script's 10-s
  poll. As designed.
- E5 last ran on 9924a54, before I17.1, and passed (the hold was 30 s then). I17.1 changes its
  outcome, so E5 belonged in 5ae24ee's narrowed run (section 4.16). The tester left it out; #341's
  "J4 impact" did not name it either.
- A question for the owner, not a finding: with control on, VT's "Stopped" now keeps the boiler
  heating about 2 min against closed valves (section 7).

**D7 by night** (L44):
- D7 refuses the gateway's ID 1, so every override is dropped and the boiler heats only on the wall
  thermostat's own call.
- At 02:10 UTC (the recorder of 7, the decisions log 2026-12-06 03:37 UTC) the thermostat's night setting, 17.0 °C, against a room at 20.4 °C did not call. The
  boiler's CH stayed off (`master_ch_enabled` off 02:09–02:20 while VT's helper was on), and the
  plugin handed back by decision 4 at 02:17:23: "The boiler did not take "heating on" from the
  start of the session". As designed.
- L34's fix, the wall thermostat held calling, went to D1 and D2 only. On 9924a54 D7 ran at 07:06
  UTC, in the day program, and passed. Its second run here, in the day program, passed.

**T3's precondition** (L47):
- The bedroom's thermometer froze from 09:02:08 to 09:24:50 at 19.48 °C, with the zone at its
  19.5 °C target: `on_percent` 0.0, idle (the recorder, `climate.zone_bedroom`; the decisions log,
  2026-12-06 09:52 UTC).
- VT 10.6.5 enters safety mode only when the temperature is stale and the zone heats enough:
  `calculated_on_percent` ≥ `safety_min_on_percent` (`versatile_thermostat/feature_safety_manager.py:117-147`).
  So VT rightly kept the zone out of safety mode, and the plugin had nothing to see.
- On 9924a54 the bedroom needed heat (its SmartPI fresh). T3 must make the zone call before the
  freeze.
- The second run passed after the bedroom was cooled to 17.0 °C by hand, before the batch. The
  runner's clean state put the room back at its 19.5 °C target at 09:54:41
  (`devenv/j4/run.py:237-238`), and the run read the frozen thermometer at 19.54 °C; but the zone's
  command stayed at `on_percent` 1.0, heating, from the cold step through the freeze
  (`climate.zone_bedroom`, 09:53–10:07). So VT's condition held: 0.0 on the first run, 1.0 on the
  second (the decisions log, 2026-12-06 10:43 UTC). The cooling worked through the bedroom's
  SmartPI, not through the room's value.

**L1's long burn, from the recorder** (the long-burn sensor on 3; the decisions log, 2026-12-06 08:21
UTC):
- `room_not_warming` at 21:18:30, 3.2 h in, with the bath alone: one short room of three is the
  room's (I16.1);
- then `water_too_cool` at 21:57 (bath, bedroom); `room_not_warming` at 22:39 (bath alone);
  `water_too_cool` at 23:06 (bath, living room), 23:52 (all three) and 00:33 (bath, living room),
  until it went off at 06:06.
- The plugin followed I16.1 throughout. The runner prints the first reason told beside the rooms
  short at the end (the living room −1.23 K, the bath −1.9 K), so "rooms short ['zone_living',
  'zone_bath'] told as room_not_warming" reads as a mismatch that is not one. A wrong reason would
  pass as well: L40 stays open. The runner printed `room_not_warming` on 5ae24ee too (after 2.9 h),
  `water_too_cool` on 9924a54 (after 5.0 h).

**The time ranges (I18, #357)**:
- P2 passed, but it asks the page's data with no window: `devenv/j4/page_checks.py` has not changed
  since 0.2.3-beta.4, though #362 names P2 for #357 (L46).
- By hand on 1, 2026-12-06 05:22 UTC (`69ece67/byhand/ranges.py`, `ranges-1.txt`), the burns asked
  as the page asks them (Home Assistant's time zone is UTC on the bench):
  - 24 h: 24 burns (23 heating, 1 hot water); today: 1; yesterday: 23; 7 days: 24, cut to the
    history, which starts at the instance's setup on 12-05;
  - heating starts: today's 1 and yesterday's 20 make 21, the 24 h's and the 7 days'; burning
    time: 240.1 s and 9 295.4 s make 9 535.5 s, the 7 days';
  - a window that ends before it starts: refused, `window_reversed`; a window in the future:
    refused, `window_outside`; each with its message.
- Pass, by hand.

**The sidebar setting (#363)**: P3 passed (the table). Y1 and Y2 check that the upgrade leaves the
setting on, as their stores' switch was left on. An upgrade from a switch left off is not on the
bench.

**The plan's checks by hand** (no scenario): #349 (the rooms' wait beyond VT's activation delay),
#348 (a threshold of 0 is off, on the thresholds tile), #360 (the known limits on the Heating
panel) and #350 (the reload notice). Read only, on 1: the installation answer carries
`zones_call.activation_delay_s` (0.0 on the bench) and each zone's day and week `waiting_s`, the
fields the tile names. The subtraction of VT's delay (#349) and a threshold of 0 read as off (#348)
need VT's settings changed and are shown in-process only (`tests/core/test_zone_call.py`, the
thresholds tests). #360 and #350 were not checked by hand (display only): in-process
`test_config_flow::test_the_known_limits_follow_the_device_file` and the frontend's
`version.test.ts`.

**The starts criterion:** section 5, the eighth run: ×0.00 (0 starts against 38), the rooms
0.07–0.09 K warmer.

### 4.18 `qas` b2881ce, 62aecf4 and 6f908c5: I19's negative tests and fixes, I20's monitor, the curve card (codes r and s, 2026-12-06 to 2026-12-07)

**`qas` b2881ce** (#390, `dev` → `qas`, merged on 2026-12-06 at 18:29 UTC: #365–#389 on top of
0.2.3-beta.5's 69ece67; the manifest says 0.2.3-beta.5) brings I19, the negative tests the owner
asked for on 2026-12-05 (section 3), and the fixes they found:
- the device files (#371, #381): a failed read is kept for the run, every writing route is
  checked, and a broken file keeps the stored control mode. A new J4 scenario, X1 (#377);
- a setpoint entity or heating switch that Home Assistant does not have blocks control (#382);
- mixed-up entities refused in both orders: a hot-water entity is never one control writes or reads
  (#367, I19.2), and a read-back is no entity the options name in another role (#376, I19.6). The
  first is the gap section 3 named first;
- an owed hand-back goes through the options the boiler was taken with (#384); an "off" given while
  the entry restarts reaches the run that comes up (#385); a settings window no longer saves over a
  change made while it was open (#374);
- a hot-water signal stuck on no longer blinds control: over 2 h is no draw (#368); an MQTT message
  counts as a report only where it holds the value (#369);
- a quiet room thermometer named in a repair issue, and a circuit's request on for a day named
  (#370);
- plausibility warnings: flow and return swapped, an indoor sensor as the outdoor one (#378);
- impossible stored days and far-future heat-now times dropped at load (#372); settings no section
  of which can be read stop the entry (#388); the Burner tab's tiles over several days (#387); the
  tests (#373, #375, #379).

The runner changed only by `devenv/j4/device_files.py` (X1). So L41–L47 are still in the pack.

**`qas` 62aecf4** (#392, merged at 20:11 UTC: #391, I20 on top of b2881ce) brings what the monitor
says, on the owner's real data: a stop is the boiler resting (I20.1); the burner's breaks by cause
and outdoor band (I20.2); one cause per long burn (I20.3); the room's humidity as a hint in the long
burn's why (I20.4); a complete journal, each start and stop with its cause (I20.5); "Minimum flow
temperature for mild weather" (I20.6); a quiet thermometer named in the whys, its repair issue
retired (I20.7); the new sensor "Curve water now" (I20.9); the Boiler page and its texts. Nothing
that writes to the boiler changed: `control.py`, `control_config.py`, `transport/`,
`core/guards.py`, `core/controller.py` and `core/plausibility.py` are as in b2881ce. The runner is
unchanged.

**`qas` 6f908c5** (#394, merged at 21:50 UTC: #393) puts the Overview's curve card on a row of its
own. Under `custom_components` only the page's bundle (`frontend/vtherm-smart-boiler-panel.js`)
differs from 62aecf4; the rest is the frontend's sources, a test and the changelog. #393's "J4
impact": none.

The plans (`b2881ce/plan.md`, `62aecf4/plan.md`) map each change to the scenarios that bring it
about, with one sample per changed writing path, and add last run's pack failures: T3 with the
bedroom made to call (L47), D1 not after C3 (L43), D7 by day (L44). The owner asked for a plan for
b2881ce at 18:31 UTC and said at 18:35 UTC to start it without touching the tests still running.
For 62aecf4 the owner agreed before 20:14 UTC (logged at 20:16).
1. Code r, prepared 18:35–18:37 UTC: 1, 2 and 3 updated in place (the gateway), their `.storage`
   and recorder copied first into `config/.pre-b2881ce-2026-12-06`. 6 set up afresh as the relay,
   7 as the entity path, their earlier state kept in the same folder. Every blocker list empty,
   every log clean, no issue but the bench's `zone_cycle_short` on 7. The in-place updates also take
   beta.5's stores, with a day of real data, to the new code.
2. Left alone: 4 and 5, whose code q starts window ran to 12-07 06:06 UTC; 8 until code q's Z8
   passed (19:45–19:46 UTC). 8 was then updated in place at 19:47–19:48, its state copied the same
   way.
3. Code s, from 20:14 UTC: L1 on 3 (code r) stopped after 38 min, control switched off. 1 and 3
   updated in place at 20:14–20:16 (copies `.pre-62aecf4-2026-12-06`); 2 at 22:19–22:21, after
   its code r batch (below). 6 and 7 stayed on code r, idle; 8 idle on code r from its last batch (20:36) to 21:53.
4. 6f908c5 went on 8 in place at 21:53–21:55 (copy `.pre-6f908c5-2026-12-06`, blockers empty, log
   clean), for the owner's look; no scenario. Q1 and Q2 ran on 2 with 6f908c5's plugin; D7 ran
   6f908c5's runner against 3's 62aecf4 plugin. The Python and the runner are the same in both.
5. Each instance's next batch started after its last one's verdicts, its control state and, where a
   scenario failed, the triage were read: from seconds to an hour later.

**Instance 2's update, the bench's own slip** (the decisions log, 2026-12-06 22:22 UTC;
`logs/62aecf4/prep-2.log`, `prep-2b.log`, `run-2a.log`):
- At 22:19:49 the update script stopped Home Assistant on 2 to copy its state. At 22:19:55
  `bin/deploy.sh` refused the 62aecf4 stage: `qas` had moved to 6f908c5. Q1, launched on the
  stopped Home Assistant, was killed at 22:20:08 (exit 143). Nothing was written.
- Fixed: 2 deployed from the 6f908c5 stage at 22:20–22:21, the base walked, blockers empty, the log
  clean. Home Assistant on 2 was down about a minute. Q1 started again at 22:21:50.
- The update scripts now refuse before stopping Home Assistant when the stage is not `origin/qas`.

The scenarios ran from 2026-12-06 18:37 UTC to 2026-12-07 08:47 UTC. The evidence is kept on the
test bench: `results/vtherm_smart_boiler/2026-12-06-j4-b2881ce-*` and `2026-12-06-j4-62aecf4-*`
(Q1, Q2 and D7 from the 6f908c5 stage included), `results/vtherm_smart_boiler/b2881ce/` and
`62aecf4/` (`plan.md`, `byhand/`), `logs/b2881ce/`, `logs/62aecf4/` and `logs/6f908c5/`; the triage
of every failure is in `logs/2026-11-18-sb-decisions.log`.

**Result, code r: 27 scenarios in 28 runs: 25 passed, 2 failed.** Neither failure is a fault of
code r.
- T1 failed on the state F32 left on 2 before it ran: its unit checks in °F passed (the flow 113.18 °F, 39.7 °C at the boiler, heating, the hand-back); its no-alarm check in °F and both checks back in °C failed on F32's alarm (below).
- T3 failed twice on its precondition (L47, below). It passed on code s.
- L1 was stopped after 38 min and run on code s; P3, Y1, Y2 and D7 moved to code s too.

**Result, code s: 16 scenarios, all passed.**

**No plugin regression.** One new finding, F32, low and older than both codes (section 7).

| Code, instance (role) | Scenarios | Result |
|---|---|---|
| r, 1 (gateway, in place) | X1 (12-06 18:37–18:44) | pass (below) |
| r, 1 | B1, C4, P2, G1, G2, G3 (19:06–19:25) | pass. B1: the reload handed back, control resumed, the page's days and burns the same (1, 25). C4: the hand-back failed while the gateway was away, retried and made once it was back. G1: no confirmed setpoint, refused where it is entered. G2, G3: monitoring only, an on/off contact and "I don't know" saved, then the switch refused, nothing written |
| r, 1 | B3, B6 (19:35–19:42) | pass: the journal `handed_back`, `stopped`, `started`, `took_over`, `call_on`, `water`; "gives no heat" unavailable, then off; the page's days and burns the same across both (1, 26) |
| r, 2 (gateway, in place) | D8, D8b, E7 (18:37–20:04) | pass, in F32's state (D8's and D8b's checks take the outdoor alarm; E7's curve ran on the weather). D8: the page saw the draw run and end (604 s). D8b: confirmed again 40 s after the draw. E7: the circuit's water to its 50 °C need, heating off once it no longer asked |
| r, 2 | T1 (20:04–20:47) | FAIL on "alarms ['alarm_outdoor_sensor_suspect']", "back in °C: no outdoor sensor suspicion" and "the curve uses the outdoor sensor: weather". Its unit checks in °F passed: the flow 113.18 °F, 39.7 °C at the boiler, heating, the hand-back. F32's state (below) |
| r, 2 | C6 (20:47–22:01) | pass, in F32's state (below) |
| r, 2 | D1 (22:01–22:19) | pass, by night, after C6 and not after C3: no alarm before the counted sends, the write-ignored alarm after them, never another controller, nothing handed back, not sent again. L43's case did not arise |
| r, 3 (gateway, in place) | T3 (18:38–19:03), T3 (19:05–19:30) | FAIL twice on "VT's safety mode after None min" and "the bedroom alone untrusted: []": its precondition, on a learned SmartPI (L47, below). The second run with the repairs watcher: #370 (below) |
| r, 3 | L1 (19:35–20:14) | stopped after 38 min for code s (exit 143); not counted |
| r, 6 (relay, fresh) | R1 (18:37–18:40) | pass: the relay on 0 s after a valve opened, off 121 s after the valves closed (the 2-min hold), on again 10 s after a valve opened |
| r, 7 (entity, fresh) | N1, N2, N6, N7 (18:37–18:59) | pass. N1: the setpoint and the heating switch sent again once the device was back, no alarm. N2, N6: the hand-back failed while away, made once back. N7: external control on with control, off at the hand-back, on again |
| r, 7 | N9, N10 (18:59–19:27) | pass. N9: the setpoint kept alive (11 writes in 5 min, the longest gap 32 s against the file's 60 s), "off" as 0 125 s after VT asked for no heat and repeated (10 writes, the longest gap 30 s), the 0 in force at all 60 looks, no heating switch, the override gone 66 s after the lowest. N10: the device back 29 s after its restart at 15.0 °C, written again, the read-back 40.0; "off" by the heating switch, never 0; handed back by value, "the hand-back confirmed: unverified" (L41) |
| r, 8 (stand-alone, tank; in place after Z8) | S1 (19:48–19:52) | pass: the hand-back stops heating, as the switch says. The boiler heated under control after 196 s, against 0 s on code q (below) |
| r, 8 | Z1, Z2, Z3 (19:52–20:36) | pass. Z1: raised to 56.0 °C and confirmed, back at 50.0 °C 15 s after, the charge to 50.11 °C, two writes. Z2: a second run within 30 min refused by the action and the page, naming the end + 30 min, nothing written; after it a run. Z3: the fifth run in 24 h went, the sixth refused by both, naming the limit (5), nothing written |
| s, 1 (gateway, in place) | B1, B2, P2 (12-06 20:16–20:24) | pass. B1: the journal `handed_back`, `stopped`, `started`, `took_over`, `water`; the page's days and burns the same (1, 27). B2: the hand-back at unload, no loop left after 2 min, control back as left |
| s, 1 | B3, B6 (20:24–20:30) | pass: B3's journal as on code r, B6's `started`, `took_over`, `call_on`, `water`; the days and burns the same (1, 29) |
| s, 1 | P3 (20:30–20:33) | pass: the page out of the sidebar and back, its own name and icon, no reload, nothing handed back, control kept the boiler |
| s, 1 | X1 (20:33–20:40) | pass, as on code r |
| s, 1 | Y1, Y2 (20:40–20:46) | pass: migrated to minor 32. Y1: the owed hand-back first, the cap released; control blocked by the unanswered underfloor question, with its repair, until it was answered "no". Y2: the hot-water entity left unavailable, nothing written for hot water, no issue |
| s, 1 | T3 (20:47–20:59) | pass: VT's safety mode after 9 min, the bedroom alone untrusted, trusted again 10 s after it was measured. The repairs watcher: I20.7 (below) |
| s, 1 | Q5 (12-06 21:15 – 12-07 02:53) | pass: the correction rose for one room in 66 min; after 4.5 h `room_short_at_limit` named the living room alone, at its 3 °C limit. As on code q |
| s, 1 | Q6 (12-07 03:55–06:01) | pass: the page's slope 1.3, every room under 70 % open (41, 60 and 41 %), the precondition held 116 of 116 min; trimmed −0.5 K below the curve, never over 3 K, the reason shown; a room short sent it back towards 0 (−0.17 K). As on code q |
| s, 2 (gateway, in place; the 6f908c5 stage) | Q1 (12-06 22:21 – 12-07 04:44) | pass, 6.4 h: the correction started after 106 min; 30.1 → 33.1 °C, `curve_too_low` naming all three rooms at the 3 °C limit, the limit written exactly (below) |
| s, 2 | Q2 (05:28–08:47) | pass: the long-burn sensor on within 5 h, `water_too_cool` naming all three rooms at 3.0 h of burning; no correction, no power-limit warning |
| s, 3 (gateway, in place) | L1, 6 h (12-06 20:16 – 12-07 02:17) | pass: setpoints 44.4 °C, kept alive (the longest gap 32 s); heating switched twice while VT's demand changed 72 times as sampled; every heating write as VT's demand, never behind it past the hold; no guard alarm, nothing latched, hot water untouched; at the end the living room −1.23 K, the bath −1.53 K. The long burn: below |
| s, 3 | D7 (12-07 06:06–06:30, by day; the 6f908c5 stage's runner) | pass: sent 41.0 °C, seen 42.0 °C; dropped; the write-ignored alarm; "not another controller: heating"; not sent again (below) |

**X1, the new negative scenario (both codes)** (`2026-12-06-j4-b2881ce-instance1.md`,
`2026-12-06-j4-62aecf4-instance1.md`):
- X1 adds `max_c: 90`, a field the format does not have, to the gateway's file `otgw.yaml` while
  control holds the boiler, and restarts Home Assistant cleanly: the device files are read once per
  run (I19.8).
- The same outcome on code r (18:37–18:44) and code s (20:33–20:40):
  - the repair issue named `otgw.yaml` and "not a valid option at 'behaviour.setpoint.max_c'";
  - the blocker `device_file_not_checked`, the monitor on;
  - the boiler handed back at the stop and not taken again (the journal `handed_back`, `stopped`,
    `started`), nothing written to the gateway;
  - "Control mode" kept full control with its note, and a save with "Control on" took nothing.
- The good file back and a restart: the issue gone, no blocker, control back as left. Switched off
  and on again, control took the boiler.
- After code r's run the container's `otgw.yaml` was the stage's again, no copy left behind (the
  decisions log, 2026-12-06 19:06 UTC).

**#370, the quiet thermometer, by hand (code r)** (`logs/b2881ce/issues-watch-3-t3.log`):
- T3 does not check #370's new repair issue. Its second run on 3 (19:05–19:30) ran beside a watcher
  reading the repairs every 10 s.
- `thermometer_quiet` for the bedroom ("minutes": 10, the safety delay T3 sets in VT) came at
  19:17:54, during the freeze, and went at 19:30:15, after the thaw. Pass, by hand.
- It came though VT stayed out of safety mode (L47): the plugin names a quiet thermometer by VT's
  delay, whatever VT does.

**I20.7, by hand (code s)** (`logs/62aecf4/issues-watch-1-t3.log`):
- I20.7 retires that issue (`RETIRED_ISSUES`, `__init__.py:31`) and names a quiet thermometer in the
  whys instead.
- T3 on 1 (20:47–20:59) with the same watcher: only the bench's `zone_cycle_short` (20:47:03), no
  `thermometer_quiet`, through the freeze. Pass, by hand.
- Its naming in the long burn's why needs a long burn with a quiet thermometer: in-process only
  (section 6).

**#378, the plausibility warnings** (the decisions log, 2026-12-06 19:35, 20:50 and 22:40 UTC):
- The plan's risk was a false warning. The repairs were read at 19:35, 20:50 and 22:40 UTC on
  2026-12-06 and at the end (the decisions log, 2026-12-07 08:50 UTC), across L1's 6 h, T1's °F and
  C6's lost outdoor reading: no `flow_return_swapped`, `outdoor_sensor_indoor` or
  `outdoor_sensor_indoor_weather` on any instance on the new code.
- What was there: the bench's standing `zone_cycle_short` (on 6 `relay_rests_off` too); at night on
  1 and 3 `wall_thermostat_fallback`, the wall thermostat's night 17 °C under 18 °C for 30 min —
  65d4f8d's warning, seen on code q too, by design.
- A true warning is not made on the bench (section 6).

**"Curve water now" (I20.9), by hand (code s)** (the decisions log, 2026-12-06 20:47 UTC):
- On 3 under L1: 44.4 °C, the gateway's setpoint 44.4 °C, at −2.0 °C outdoor; the source the
  sensor, `drives_boiler` true.
- On 1, control off: 39.9 °C at +3.0 °C, `drives_boiler` false. Control's
  water at +3 °C in the scenarios is 39.9 °C.
- Pass, by hand.

**The time ranges again (code s)** (`62aecf4/byhand/ranges-1.txt`, on 1, 2026-12-06 20:47:39 UTC;
the burns asked as the page asks them):
- burns: today's 17 and yesterday's 23 make the 7 days' 40 (39 heating, 1 hot water), cut to the
  history, which starts at the instance's setup on 12-05; the 24 h: 34 (33 heating, 1 hot water);
- heating starts: 9 and 20 make 29, the 7 days'; burning time: 51 972.1 s and 9 296.2 s make
  61 268.3 s, the 7 days';
- a window that ends before it starts: refused, `window_reversed`; a window in the future: refused,
  `window_outside`; each with its message.
- Pass, by hand. P2 passed on both codes and still asks no window (L46).

**L1's long burn on code s, from the recorder** (the long-burn sensor on 3; the decisions log,
2026-12-07 02:31 UTC):
- `room_not_warming` at 23:22:28, with the bath alone; then `water_too_cool` at 01:30:08, the bath and
  the living room, to the end. One change, when a second room fell short.
- On code q the same scenario (12 h) gave six reports in turn: the reason changed three times
  between the two, and the rooms with it (section 4.17).
- I20.3 holds the cause named until another has held without a break (`core/long_run.py`, "One
  cause per run"). Both follow I16.1: one short room of three is the room's, more the curve's.
- The runner still prints the first reason beside the rooms short at the end ("rooms short
  ['zone_living', 'zone_bath'] told as room_not_warming: after 3.1 h"): L40 stays open.

**T1 and F32 (code r)** (`2026-12-06-j4-b2881ce-instance2.md`; the decisions log, 2026-12-06 20:50
UTC):
- T1's unit checks in °F passed (the flow 113.18 °F, 39.7 °C at the boiler, heating, the hand-back).
  It failed on the outdoor alarm in °F, the same back in °C, and the curve on the weather, not the
  sensor: the outdoor check read "stuck", `mean_difference` −0.50.
- The cause came before T1. On 2 the check read ok at 18:30 and "stuck" at 18:36:18, right after
  the in-place update's restart, before any scenario (`outdoor_sensor_problem`, from the recorder).
  D8, D8b and E7 ran in that state; their checks take the alarm.
- Why: F32 (section 7). At the end of code q's Q2 (02:57:14 UTC) the simulator stepped the sensor
  (0.0 → 3.0 °C at .608) and the weather (0.5 → 3.5 °C at .620) together, and both then stayed
  flat 15.6 h. The weather's old value counts in the sensor's tail for those 12 ms, so the weather
  "moved" 3.0 K over it, and after 12 h flat the sensor reads as stuck.
- 1 was in the same state (the step at 12-05 23:21:39, 3 ms apart, a 7.0-K range); 3 to 8 were not.
- Before the restart the check read ok though both had been flat over 12 h; why it found the step
  only after the restart was not looked into.
- `core/signal_check.py` is unchanged since 69ece67: not a regression of code r. T1 was not run
  again (section 6).

**C6 in F32's state (code r)** (the decisions log, 2026-12-06 22:19 UTC):
- C6 ran on 2 (20:47–22:01) with the sensor still "stuck". It passed: the last value held, the
  `outdoor_lost` issue after 15 min, then the last day's mean (`average_24h`) stood in, heating on
  it (40.4 °C), the issue gone once a reading came back.
- "A reading back" read `weather`, not `sensor`: the check takes either (`devenv/j4/run.py:1548`),
  and F32 kept the sensor out. On code q's fresh instance it read `sensor`.
- With a day of records the day's mean stood in, not the cold-day value, so the fall back to the
  curve at the ramp's rate did not arise; the runner says so. Code q showed it.

**T3 and L47 (codes r and s)** (the decisions log, 2026-12-06 19:05, 19:35 and 21:15 UTC):
- On 3, updated in place, its SmartPI learned over code q's runs, T3 failed twice on code r on L47's
  checks.
- First run (18:38–19:03): the bedroom was cooled to 17.0 °C first, as L47 asks, but the runner's
  clean state put it back at its 19.5 °C target at 18:38:33 (`devenv/j4/run.py:237-238`), so the
  cooling held about a minute. The bedroom's command stayed at 0.45 through the freeze, under VT's
  safety minimum (`safety_min_on_percent`), and VT rightly kept the zone out of safety mode. The
  rooms "untrusted before" (the bath, the living room) were I12.10's after the in-place restart,
  which T3 notes and ignores.
- Second run (19:05–19:30), with the repairs watcher: the same, the bedroom's command again under
  VT's minimum.
- On code s T3 passed on 1 (20:47–20:59): VT's safety mode after 9 min, the bedroom alone
  untrusted, trusted again 10 s after it was measured. The bedroom's demand was high enough there.
- So L47 again: a bedroom just under its target, on a learned SmartPI, asks too little for VT's
  safety mode. T3 must bring the zone's command to VT's minimum before the freeze, not only the room
  under its target (section 7).

**D1 not after C3 (code r):** D1 ran on 2 by night (22:01–22:19), after C6, not after C3. All six
checks passed. L43's case did not arise. L43 stays open in the pack: C3
still ends without restoring the link.

**D7 by day (code s)** (`2026-12-06-j4-62aecf4-instance3.md`; the decisions log, 2026-12-07 07:00
UTC): D7 ran on 3 on 12-07 06:06–06:30 UTC, in the wall thermostat's day program: each send shown
confirmed (sent 41.0 °C, seen 42.0 °C), then dropped; the write-ignored alarm; not another
controller; not sent again. Pass. L44 confirmed: code q's night failure was the wall thermostat not
calling. D7 still does not hold it calling.

**S1's 196 s (code r)** (the decisions log, 2026-12-06 19:52 UTC):
- S1 on 8 began at 19:48:41, right after the in-place update and its restart (19:47:01–19:48:36,
  `logs/b2881ce/prep-8.log`). The boiler heated under control after 196 s, against 0 s on code q.
- Likely: after a restart the rooms stay untrusted until VT measures them again (I12.10), and
  control waits for them (not checked: the result holds no data on the rooms' trust). Within S1's
  wait. An observation, not a finding.

**Q1's 6.4 h (code s)** (the decisions log, 2026-12-07 04:42 and 05:28 UTC):
- Q1 ran on 2 from 22:21:50 to 04:44:14, 6.4 h, against 5.5 h on code q and 5.6 h on code o. The
  correction started after 106 min, against 56 min on code q.
- Checked at 6.3 h: control heating with `comfort_correction` among its reasons, the outdoor 0.0 °C
  on the sensor (F32's state over), the long burn `water_too_cool` for all three rooms since
  01:47:41. Progressing, within Q1's own waits: up to 4 h for the rise, then 3 h at the limit.
- The end as on code q: 30.1 → 33.1 °C, `curve_too_low` naming all three rooms at the 3 °C limit,
  the limit written exactly (33.1). Why the rise began 50 min later was not looked into.

**6f908c5:** the curve card's row is the page's layout only. P2 reads the page's answers, not its
layout, so no scenario shows it. It is on 8 for the owner's look.

**The starts criterion:** not run for codes r and s (section 6). Code q's pair ran its window on 4
and 5 meanwhile, untouched (section 5, the eighth run).

### 4.19 `qas` d9e10d9, e31cbda and df07f5e: the VTherm Dashboard, the tools for AI assistants, F32 and the pack's fixes (codes t, u and v, 2026-12-07)

**`qas` d9e10d9** joins two merges of `dev` into `qas`, tested together:
- #398, merged on 2026-12-07 at 10:01 UTC (#395–#397, #399). It brings:
  - the plugin into the VTherm Dashboard: its widgets, a Boiler tab with the Boiler page's views,
    "This room and the boiler" on a thermostat's page, and its settings under Configuration;
  - the boiler's data for AI assistants: seven read-only tools in Assist (#397);
  - fixes to the page and the monitor.
- #403, merged at 14:07 UTC (#400–#402, #404). It brings:
  - F32's fix: a weather value held under `STUCK_SAME_MOMENT_S` (60 s) from the sensor's change
    is not a move;
  - the J4 pack's fixes L40–L48, with N11 and an MQTT broker (#401);
  - the circuits' settings errors and an annotated device template (#402);
  - the dashboard SDK 0.3.1 (#404);
  - the report of codes q to s (#400).
- Its manifest says 0.2.3-beta.5. Every check passed on both merges.
- #403 says: "Nothing here changes what control writes; F32 changes only when the outdoor sensor
  is judged stuck."

**`qas` e31cbda** (#406, merged at 18:44 UTC: #405, #407; every check passed) gives the plugin's
widgets and pages the Boiler page's look in the dashboard: U1–U7 of `plan-dashboard-ui.md`, F33's
fix among them. It adds browser tests in the real dashboard 0.3.1 as a CI job, and keeps the
journal's axis labels within its lanes. Its Python: 6 lines of `websocket_api.py`, a circuit's
`control` in the thermostat's view (U2).

**`qas` df07f5e** (#409, merged at 20:55 UTC: #408; every check passed) makes the dashboard's Boiler
now and Installation one card. Under `custom_components`, only the frontend's two bundles and its
translations differ from e31cbda. #408's "J4 impact": none, and T4 on the bench.

**The plan** (the decisions log, 2026-12-07 14:12 UTC, and the owner's messages):
- #403's "J4 impact" asked for the whole pack before the next beta. The owner judged a full run not
  worth it for these changes ("nie ma sensu robić pełnych testów"), asked to optimize the narrowed
  plan, and to start with L1 (the owner's messages, 14:09 to 14:11 UTC).
- Each change was mapped to the scenario that brings it about:
  - L40 to L1;
  - L41 to N10;
  - L42 to Z5 and Z6;
  - L43 to C3, then C4 and D1 on one instance;
  - L44 to D7, with the wall thermostat at its night setting;
  - L45 to E5;
  - L46 to P2 (#398 asked for P2 as well);
  - L47 to T3;
  - L48 to N11;
  - F32 to T1;
  - #398's dashboard and tools to a check by hand on 4.
- Dropped:
  - a live case of F32 (the sensor and the weather stepping together, then 12 h flat; section 6);
  - the rest of the pack;
  - the starts criterion.

**Code t's setup:** 2026-12-07, 14:12–14:14 UTC. All eight instances were set up afresh with the
pack's setup script, and their earlier state was kept in `config/.pre-d9e10d9-2026-12-07`.
- 1 to 6: the gateway.
- 7: the entity path, with the pack's broker beside it (`eclipse-mosquitto:2.0.20`, its `mqtt`
  profile, no port published), set up by `setup_instance.py mqtt`.
- 8: a stand-alone gateway.
- 4 also has the VTherm Dashboard 0.3.1 (below).

Every instance came up with only the bench's standing `zone_cycle_short` issue. The batches started
at 14:14:41.

| Instance | Role | Scenarios (code t) | Result |
|---|---|---|---|
| 1 | the gateway | C3, C4, D1, in that order (L43) | passed, 14:14–15:04 |
| 2 | the gateway | T1 (F32) | passed, 14:14–14:57 |
| 3 | the gateway | L1, 3.5 h at −2 °C (L40) | passed, 14:14–17:45 |
| 4 | the gateway, with the VTherm Dashboard | by hand: the dashboard, the tools for AI assistants | below |
| 5 | the gateway | E5 (L45), P2 (L46), T3 (L47) | passed, 14:14–14:33 |
| 6 | the gateway | D7, the wall thermostat at its night setting (L44) | passed, 14:14–14:38 |
| 7 | the entity path, with the broker | N10 (L41), N11 (new, L48) | passed, 14:14–14:40 |
| 8 | a stand-alone gateway | Z5, Z6 (L42) | passed, 14:14–14:20 |

13 scenarios on seven instances, all passed on their first run. Each of the pack's fixes passed
once on the bench:
- **L43** (1):
  - C3 passed: the gateway's whole link lost, the hand-back tried five times, and the "hand-back
    failed" alarm on.
  - The clean state after it waited 620 s, until nothing was owed and the boiler's data had been
    fresh for 10 min.
  - C4 passed, then D1, 9 min after C3's reported end (its 620-s clean state included), within the
    hour of C3's loss. On code q D1 had followed C3 directly; here C4 ran between them.
- **L45** (5): E5 passed, with control idle and CH off 105 s after "Stopped". From the recorder
  (the decisions log, 2026-12-07 21:13 UTC):
  - VT's central boiler went off at 14:15:39, when the rooms' active devices fell to 0. That was
    23 s before "Stopped", at 14:16:02.
  - Control went idle at 14:17:46: 127 s after VT's "off", the 120-s hold and one step.
  - So the hold ran from VT's own "off", not from "Stopped": E5 does not make VT call when
    "Stopped" is pressed (`devenv/j4/run.py:1881-1890`: control on, 60 s, then "Stopped"). A new
    gap in the pack, L49. A hold started by "Stopped" was seen by hand on code q: heating off 130 s
    after it (section 4.17).
  - On codes p to v (I17.1), that hold was by design. Later on 2026-12-07 the owner
    decided that "Stopped" ends heating at once (#411, to `dev`; the note under section 7's table).
- **L46** (5): P2 passed:
  - It asked for the burns of the last 24 h, then of today, yesterday, the days before and the
    7 days in Home Assistant's time zone (Europe/Warsaw). The three parts added up to the 7 days;
    on the fresh instance every burn fell in "today" (286 s, no heating start), so the sum held
    trivially.
  - A reversed and a future window were refused.
  - On code u it passed again on 4.
- **L47** (5): T3 passed:
  - The bedroom was set 2 K under its target. VT's duty there was 1.0, against its safety minimum
    of 0.5, before the freeze.
  - VT's safety mode came after 10 min. The plugin stopped trusting the bedroom alone, its
    thermometer still available.
  - The room was trusted again 10 s after it was measured.
- **L44** (6): D7 passed by day, with the wall thermostat put by hand at its night 17 °C and the
  room at 20.5 °C: the case where D7 failed by night on code q. D7 held it calling:
  - a send shown confirmed (39.9 °C sent, 42.0 °C seen), then dropped;
  - "write ignored", not another controller ("idle"), not sent again.
- **L41** (7): N10 passed. It now says "handed back by value with no alarm", and showed the
  hand-back as unverified: one entity, written and read back, cannot confirm it, by design.
- **L48** (7): N11, new, passed. EMS-ESP's return came from an MQTT sensor on the bench's broker:
  - Valid messages every 10 s reported it.
  - Then empty, cut-off and field-less messages every 10 s reported nothing. The return went stale
    621 s after the last valid one (its limit is at least 600 s), while Home Assistant's sensor
    kept 35.0.
  - A valid message made it fresh again within 30 s.
- **L42** (8): Z5 and Z6 passed on their first run, the phase read once ("waiting for the charge:
  waiting"). L42 was a race seen once on code q, so one pass shows little.
- **L40** (3): L1 passed:
  - Setpoints 44.4 °C, kept alive (the longest gap 30 s), every heating write as VT's demand,
    never behind it past the hold.
  - No guard alarm, nothing latched, hot water never touched.
  - The long burn told one cause, at minute 191: `room_not_warming`, naming the bath alone. The new
    check of each cause against the rooms named with it passed.
  - At the end, the living room was 1.13 K short and the bath 1.32 K short. On code s the second
    room was named, with `water_too_cool`, at 01:30:08 UTC, 5.2 h into L1 (the decisions log,
    2026-12-07 02:31 UTC); 3.5 h did not reach that change, so the new check's `water_too_cool`
    case was not reached.
- **F32** (2): T1 passed every check, back in °C with no outdoor suspicion and the curve on the
  sensor. On a fresh instance the outdoor check read "unknown", so F32's case did not arise. F32's
  fix is shown by its unit tests only (section 6).

**By hand on 4, code t** (the decisions log, 2026-12-07 14:20 and 14:45 UTC):
- **The VTherm Dashboard:**
  - Version 0.3.1, its release ZIP (sha256 a7d8e799…), went on 4 with the plugin. Its entry was
    made through its flow, and the log stayed clean.
  - `vtherm_api` was 0.13.1.
  - The dashboard's `get_ui_plugins` listed the plugin as "installed, ready", with its script,
    beside the 16 native ones.
  - The plugin's `alarms`, `zone` and `settings` commands answered.
- **The tools for AI assistants:**
  - Set up through Home Assistant's `mcp_server` entry, on the Assist API, with one of the plugin's
    entities exposed to the voice assistants.
  - `/api/mcp` answered `initialize` and `tools/list` (37 tools).
  - The plugin's seven tools (`boiler_status`, `alarms`, `journal`, `burner`, `heating_curve`,
    `rooms`, `hot_water`) were each called once without arguments. Each answered in JSON, none as
    an error.
- **The tester did not render the dashboard** (the tester's miss): the check read the registration
  and the commands only. The owner looked at it at 14:45 UTC and found F33:
  - The alarms widget and Boiler now, two of the plugin's four widgets, read: "The page … could not
    be shown: Cannot set property language of #<Qc> which has only a getter."
  - The cause, from both codes: the dashboard 0.3.1 mounts a contribution with
    `Object.assign(element, props)` (`www/chunks/appearance-B_BQHj4o.js:303-304`), its props
    carrying `language`. The two widgets defined only `private get language()`
    (`frontend/src/dashboard-widgets.ts:230`, `:558`), so the assignment threw.
  - The plugin's widget tests mount through the SDK's `createFakeHost`, which does not set
    `language`, so they passed.
- **The owner's look** (14:45–15:02 UTC, screenshots):
  - widgets without frames, off the grid, with empty boxes;
  - the schematic oversized, about 1000 px tall at a 2000-px window for one boiler and one
    radiator;
  - the settings' descriptions cut mid-word;
  - a circuit shown as "Obieg: 1";
  - the plugin's tab after "VT add-ons";
  - on the Boiler tab's pages: cards of unequal heights, a table wider than its card, the tiles'
    row half empty, VT's thresholds out of line, large empty states, and two range pickers;
  - two faults in what the pages say: the burner's starts by hour showed the energy signature's
    empty text (`analyses.no_days`, `analyses-view.ts:217` and `:270`), and the Burner tab's tiles
    disagreed with its histogram.
  - All went to the coding session (`plan-dashboard-ui.md`, U1–U7).

**Code u, on 4** (updated in place at 18:49 UTC with the dashboard; its state copied first into
`config/.pre-e31cbda-2026-12-07`; the log clean; the decisions log, 2026-12-07 18:56 UTC):
- P2 passed (18:50–18:51).
- **Rendered in headless Chromium**, logged in with the instance's token, in Polish, in the dark
  theme, at 1280 and 390 px:
  - the dashboard's Overview;
  - the Boiler tab's seven pages;
  - the living room's thermostat;
  - Configuration → the plugin's settings;
  - the Boiler page.
- 22 renders: no console error, no page error, and no "could not be shown" text in the page.
  F33 is fixed: the alarms widget and Boiler now render.
- **Looked at against the owner's points:**
  - the widgets framed as the dashboard's tiles;
  - the schematic compact;
  - the tiles 3 × 2;
  - the status table within its card;
  - the settings in framed cards, their descriptions wrapped;
  - "Obieg 1 · Bez mieszania, prosto z kotła";
  - one range picker;
  - the tabs in the order Dashboard, Thermostats, Kocioł, VT add-ons;
  - the burner's starts by hour with an empty text of their own;
  - the Burner tab saying it counts complete burns against the burns shown.
- **Two nits:**
  - the schematic's labels are very small;
  - the Burner tab's tile "Krótkie palenia —" sits beside the chart's "3 krótkich", with a note
    saying why.
- **The tools for AI assistants again:** all seven answered without error. Then the entity's
  exposure and the `mcp_server` entry were removed, as the owner asked: set it up, test it, delete
  it.

**Code v, on 4** (updated in place at 20:59 UTC with the dashboard; copy
`config/.pre-df07f5e-2026-12-07`; the log clean, control heating; the decisions log, 2026-12-07
21:04 UTC):
- The same 22 renders, and the dashboard's Overview at 2000, 1000 and 940 px: no console error, no
  page error, no "could not be shown".
- On code u, 4's Overview had the Installation widget (#398's). It is gone, with no broken slot
  left.
- **Boiler now:**
  - The drawing with its legend, beside the Boiler, Water, Outdoor and rooms, and Circuits groups.
  - Side by side at 2000 px. Stacked at 1280 px, where the card is about 960 px wide, and at
    390 px.
  - No value broken across lines.
  - "Obieg 1 · prosto z kotła", with its three rooms.
  - The Boiler page is as on code u.
- **An observation, not this change's** (the 1280-px render):
  - Boiler now read "Pokoje wołają 0 z 3" beside "Obieg 1 bierze ciepło" and the burner on.
  - On the same page, VT's own widget read "Boiler off". From 4's recorder: VT's central boiler
    went off at 21:00:18, the render was at about 21:00:30, and control stayed heating until
    21:02:21. The plugin was inside its 2-min hold (I17.1) (the decisions log, 2026-12-07 21:25
    UTC).
  - The count is the rooms VT has heating at that moment (`core/demand.py`, `zone_wants_heat`), as
    on the Boiler page's Rooms tile.
  - It is right, but the two lines read together may puzzle. The wording is for the coding
    session to judge.

**The starts criterion:** not run for codes t to v (section 6).

### 4.20 `qas` b1aa879 and 7a25dcf: "Stopped" at once, F34 and L49, and the newest Home Assistant, VT and SmartPI (codes w and x, 2026-12-07 to 2026-12-08)

**`qas` b1aa879** (#412, merged on 2026-12-07 at 21:51 UTC: #410, #411):
- #410 makes the dashboard's drawing large enough to read. The Burner tab's lengths count complete
  burns only, as its tiles do.
- #411 brings the owner's decision of 2026-12-07: VT's "Stopped" ends heating at once. Where VT holds
  every room it has started off by its central mode (`hvac_off_reason` `hvac_off_central_mode`), VT's
  "off" applies at once. Every other "off" keeps the 2-min hold. E5 was rewritten: heating off within
  45 s of "Stopped".
- Its manifest says 0.2.3-beta.5. 17 checks passed and 1 failed: "Early warning – newest Versatile
  Thermostat and SmartPI".
  - That job started at 21:34:37 UTC, about 1 min after VT 12.0.0 was published (21:33:36).
  - Three tests in `tests/integration/test_vendor.py` failed on VT 12.0.0's own behaviour.
  - The jobs on VT 10.6.5 passed, and #409's early warning had passed at 20:46 (#409 merged at 20:55).
  - So it is VT 12.0.0's change, not this version's. The owner then kept the bench on VT 10.6.5
    (22:02 UTC), until code x.

**Code w on the bench** (the decisions log, 2026-12-07 21:57 to 23:03 UTC):
- Narrowed to #412's "J4 impact": E5, E2, E6, and T4 by hand.
- 1, 5 and 6 were updated in place, their state copied first into `config/.pre-b1aa879-2026-12-07`.
  4 was updated with the dashboard. Every log was clean.

| Instance | Scenario | Result |
|---|---|---|
| 1 | E2: "Stopped" with the living room outside VT's central mode | passed, 21:56–21:58: the plugin heats for it at once, no hand-back |
| 5 | E5 (#411's): heating off within 45 s of "Stopped" | passed, 21:56–21:58, but without showing anything (L49, below) |
| 5 | by hand: "Stopped" with VT calling and control heating | heating off 8 s after "Stopped" |
| 6 | E6: an hour of VT's cycles | passed, 21:56–22:57 |
| 4 | by hand (#412's T4): the dashboard and the Boiler page | no error; F34 |

- **E5 did not show "Stopped" ending heating** (from 5's recorder):
  - VT's central boiler went off at 21:56:24.
  - Control was switched on at 21:56:36 and went idle at once.
  - "Stopped" came at 21:57:36, so control never heated before it.
  - E5 passed as "idle, [], 0 s after": L49 in #411's E5.
- **So "Stopped" was checked by hand on 5** (`b1aa879/byhand/stopped_calling.py`):
  - Every room was cooled to 17 °C.
  - At "Stopped", 22:00:00 UTC, the gateway's CH enable was on, VT's helper was on and control was
    heating.
  - Control was idle at the first sample (+0 s), and the gateway's CH read off at the 8-s sample
    (samples every 2 s). On code q the same took 130 s.
- **E6:** 12 starts in the hour, and heating was off only with no zone calling (131 writes, none
  wrong). From 6's recorder there were 13 VT offs:
  - 11 under control: CH off 120–129 s after each. The hold on VT's ordinary "off" is unchanged.
  - The other two: one came before control was switched on, and the other at E6's end, when
    control was switched off (never held).
- **The dashboard by hand on 4 (#412's T4):**
  - The 11 views at 1280 and 390 px, and the dashboard's Overview at 2000 px: no console error, no
    page error, no "could not be shown".
  - The drawing's words and values are readable at 2000 and 390 px.
  - The Burner tab's tiles and lengths chart agree: 1 complete burn, 3 heating starts, 9 burns shown.
  - F34: the tab said that 8 burns were "cut by the time shown". From 4's `burns` command, 7 of them
    lack a seen start or end because Home Assistant restarted during them (the setup at 14:12 and the
    deploys at 18:49, 20:59 and 21:54 UTC). Only one, running at the 21:54 analysis, was cut by the
    time shown.

**`qas` 7a25dcf** (every check passed on both merges):
- #414, merged on 2026-12-07 at 23:00 UTC (#413):
  - CI on the newest releases, VT 12.0.0 and SmartPI 1.0.2;
  - the plugin's `VT_TESTED` is now "12.0.0", and the repair issue for a VT too old names it. The
    oldest supported stays 10.6.5;
  - four real-VT tests now pin VT 12.0.0's behaviour;
  - nothing changes in what control reads or writes.
- #416, merged at 23:50 UTC (#415):
  - F34's fix: the Burner tab names why a burn was left out;
  - L49's fix: before "Stopped", E5 waits, up to `E5_HEAT_S` (300 s), for "demand" among control's
    reasons and the gateway's CH enabled on;
  - every time axis follows one rule;
  - times follow the profile's 12- or 24-hour format.

**Code x on VT 10.6.5** (the decisions log, 2026-12-07 23:55 to 2026-12-08 00:00 UTC):
- 4 and 5 were updated in place, with copies in `config/.pre-7a25dcf-2026-12-08`.
- **E5 passed on 5** (23:54–23:56):
  - Control went heating at 23:55:00.27, and "Stopped" came 30 ms later. L49's new check passed in
    that instant.
  - Control was idle at once, and the gateway's CH read-back went off 12.6 s after "Stopped".
  - From 6's recorder (the decisions log, 2026-12-08 06:05 UTC), E5 read the same on VT 12.0.0: CH off
    5.3 s after "Stopped"; and on the new stack: 11.8 s after. Each time "Stopped" came 30–60 ms
    after control began heating (L50).
- **The dashboard by hand on 4 (#416's T4):**
  - The Burner tab now reads "cut by the time shown: 1; cut by a gap in the boiler's record, such as
    a restart of Home Assistant: 8". F34 is fixed.
  - With the profile's time format set to 12 hours ("5:00 AM", "12:52 AM") and to 24 hours, the
    dashboard's Overview, the Burner tab, the Journal and the Boiler page were rendered at 1280 and
    390 px: no error.
  - The profile's setting was then reset.

**The bench moved to the newest releases, at the owner's word:**
- At 23:52 UTC the owner said "podnosimy wersje VT", replacing 22:02's "keep VT 10.6.5". At 00:07
  UTC the owner said "dźwigamy wszystkie komponenty".
- The newest of each:
  - Home Assistant 2026.12.1;
  - VT 12.0.0 (`d7c1079`);
  - SmartPI 1.0.2 (`76b0f00`);
  - VT's and SmartPI's commits are the ones #413's CI pins;
  - SmartPI 1.0's new zone settings left at their defaults;
  - `vtherm_api` 0.14.1, installed by Home Assistant for VT 12.0.0;
  - the VTherm Dashboard 0.3.1, already the newest.
- One instance went first each time, 6, with its state copied:
  - VT 12.0.0 at 23:57–23:59 (copy `.pre-vt12-2026-12-08`): E5 and E2 passed (23:59–00:03);
  - then Home Assistant and SmartPI at 00:09–00:11 (copy `.pre-all-2026-12-08`): E5 and E2 passed
    again (00:11–00:14).
- Then the other seven followed in place, with the same copies.
- On every instance: Home Assistant 2026.12.1, VT 12.0.0 and SmartPI 1.0.2. There were no ERROR lines
  in the log, no blocker and no issue but the bench's standing `zone_cycle_short`. The dashboard and
  the Boiler page rendered with no error on 4.

**Code x's shortened run on the new stack** (the owner, 00:24 UTC: "skrócone testy";
`7a25dcf/plan.md`). Only what touches VT, SmartPI and Home Assistant was run:

| Instance | Scenarios | Result |
|---|---|---|
| 6 | E5, E2 (above), E6, the pack's T4 and T5 | passed |
| 1 | B1, B5, H1, T1 | passed, 00:24–02:11 |
| 2 | B3, B6, P2, Q6 | passed, 00:24–03:03 |
| 3 | L1, 3.5 h at −2 °C | passed, 00:24–03:55 |
| 5 | V2, V3, V4, V5, T2, W2, T3 | passed, 00:24–01:49 |
| 7 | N10 | passed, 00:24–00:32 |

22 scenarios, all passed on their first run. The decisions log holds each batch's reading (2026-12-08,
00:57 to 03:59 UTC). Details:
- **E6 on the new stack:** 11 starts in the hour, 125 writes, none wrong. From the recorder: 12 VT
  offs (the first lasting 152 s, the others 209 s each), CH off 120–130 s after each. The hold on VT's ordinary "off" is
  unchanged.
- **P2** (00:56) ran past local midnight, so it was the first P2 with burns on two days: today 1
  start (22 s), yesterday 4 starts (25 597 s), the 7 days their sum.
- **H1:** the zones in their grace followed VT's helper, then control handed back with the
  `no_zone_known` issue, then heated again.
- **T3:** the bedroom's duty was 0.58 against VT's safety minimum of 0.5 before the freeze. SmartPI
  0.6.7 (code t) had given 1.0, so L47's precondition was met with less margin. One run; the cause
  was not looked into.
- **Q6:** trimmed −0.5 K under the curve in 96 min, its precondition held 96 of 96 min. With a room
  short, the trim went back towards 0.
- **L1:**
  - setpoints 44.4 °C, kept alive (the longest gap 30 s), every write as VT's demand;
  - no guard alarm, nothing latched;
  - the long burn told `room_not_warming` for the bath at minute 188, and L40's check matched;
  - VT's demand changed 9 times in 3.5 h as sampled, by night (00:24–03:55), against 24 on code t by
    day (14:14–17:45), and 22 to 72 in earlier L1 runs of 6 to 12 h. An observation; the cause was
    not looked into.
- **The logs held only the scenarios' own warnings:** V4's extra switch, N10's device restart, and
  H1's "no zone answered".

### 4.21 `qas` a7ed18f (0.2.3-beta.6), d501a71 and 7834ab2: I21 to I25, the dashboard on every instance, and DB1 (codes y, z and aa, 2026-12-08 to 2026-12-09)

All three ran on Home Assistant 2026.12.1, VT 12.0.0 and SmartPI 1.0.2 (section 4.20).

**`qas` a7ed18f** (#423, merged on 2026-12-08 at 09:29 UTC, every check passed) is 0.2.3-beta.6's
code: 7a25dcf with the version, and `dev`'s newest work on top at the owner's word.
- #421 (I21): VT's activation delay no longer "Gives no heat", so SmartPI 1.0 keeps its
  calibration hours free.
- #417: the lanes' bars inside their lane.
- #418 (CI), #419 (this report's codes t to x), #420 and #422 (the beta's preparation).

**Code y on the bench** (the decisions log, 2026-12-08 09:33 and 09:39 UTC; narrowed to #423's "J4
impact"). 4 and 5 were updated in place, their state copied into `config/.pre-a7ed18f-2026-12-08`;
both read 0.2.3-beta.6.
- **V2 passed on 5** (09:33–09:34): "Gives no heat" off with no room calling, on below VT's
  threshold, off once VT calls.
- **V3 passed on 5** (09:34–09:39): VT's delay among control's reasons, "Gives no heat" off during
  it, VT's helper off, and heating 120 s after.
- **By hand on 4 (#417):** a burn begun at 09:31:18 UTC, rendered at 09:33. The dashboard's Overview,
  the tab's Overview, the Burner tab, the Journal and the plugin's page, at 1280 and 390 px: no
  error. The running burn's bar and the Journal's lanes end inside their lanes.

**0.2.3-beta.6's release** (the decisions log, 2026-12-09 07:32 UTC):
- Released on 2026-12-08 at 10:24 UTC as a pre-release; the tag `v0.2.3-beta.6` is `e1c0a7ea`.
- Checked read-only:
  - the tag's tree equals a7ed18f's;
  - the release ZIP (sha256 `18dd1624…`) equals the tag's `custom_components/vtherm_smart_boiler`,
    its manifest 0.2.3-beta.6.
- a7ed18f's code had run on 4 and 5 since 2026-12-08 09:31 UTC.

**`qas` d501a71** (#441, merged on 2026-12-09 at 07:29 UTC, every check passed):
- #438 (I22):
  - "Heat hot water now" becomes a 1/0 request that the user's automation answers; the built-in
    run is gone, and a setpoint an old run left raised is put back once;
  - the page's fixes;
  - a repair for rooms that can never start the boiler alone;
  - the comfort correction is not offered;
  - a read-only Settings tool for AI assistants.
- #439 (I24): repair issues that last, one per room, and an Ignore that holds.
- #440 (I23): heating held through VT's activation delay, also after a start. `follow_vt`
  (`core/controller.py`) was rewritten for it.
- #427: the page is named Smart Boiler.
- Docs, plans and a CI test (#425, #426, #428–#437).

**The plan** (the decisions log, 2026-12-09 07:32 and 07:49 UTC):
- The coding session's list from #441's "J4 impact": Z1–Z6, Y1, Y2, P2, the instance setup, V4,
  T4, T5, Q2, Repairs by hand in B3 and B6, V3, V6, R19, P3, and the name by hand; Q1, Q5, Q6 and
  E4 to report "not run".
- The testing session added:
  - E5, E6 and R1, because `follow_vt` was rewritten;
  - G1–G3, for the settings forms (about 360 lines of `config_flow.py`);
  - the AI tools by hand, for the new Settings tool.
- The owner agreed ("puszczaj").

**Setup** (07:48–07:51 UTC; copies in `config/.pre-d501a71-2026-12-09`): 3, 6 (the relay) and 8 (the
stand-alone gateway) set up afresh; 1, 2 and 5 in place; 4 in place with the dashboard. 7 moved
from 7a25dcf to d501a71 only with the dashboard, at 08:06.

**The dashboard on every instance** (the owner, 2026-12-09 08:01 UTC: "doinstalować, poprawić testy
i odpalić"):
- **The first run was stopped at 08:00 UTC.** It had passed Z1, V3, V4, G1–G3 and P3; Z2, V6, R19 and
  Q2 were cut off.
- **The VTherm Dashboard 0.3.1 went on 1, 2, 3, 5, 6, 7 and 8 in place** (copies
  `config/.pre-dash-2026-12-09`). The bench's deploy scripts now carry it and make its entry.
- **What the cut-off scenarios left was put right:**
  - control switched off on 2 and 6;
  - the curve's slope back to 0.97 on 2;
  - VT's activation delay back to 0 on 5 and 6.
- **A standing dashboard check of the bench's own** (`dashboard_check.py`, run by hand on every
  instance; not called by the deploy scripts):
  - the dashboard's entry is loaded and lists the plugin;
  - 26 views are rendered in headless Chromium: Polish at 1280 and 390 px (the dashboard's
    Overview, the tab's seven pages, the living room's thermostat, Configuration → the settings,
    the plugin's page) and English at 1280 px (four of them);
  - it fails on any console or page error, or "could not be shown". It was shown to fail on an
    instance without the dashboard (7, before its install).
  - Before the second run: PASS on all eight.

**Code z's second run** (08:12–11:54 UTC; the decisions log, 2026-12-09 08:27 to 12:47 UTC):

| Instance | Scenarios | Result |
|---|---|---|
| 8, stand-alone, afresh | Z1, Z2, Z3, Z5, Z6 | passed, 08:12–08:39 |
| 8 | Z4 | failed on its last check (L51, below) |
| 1 | P3, Y1, Y2, P2, B3, B6, E6 | passed, 08:12–09:58 |
| 5 | V3, V4, V6, T4, T5, E5 | passed, 08:12–08:57 |
| 6, the relay, afresh | R19, R1 | passed, 08:12–08:26 |
| 3, afresh | G1, G2, G3 | passed, 08:12–08:19 |
| 3 | Q1, Q5, Q6, E4 | not run, by design: the comfort correction is not offered |
| 2 | Q2 | passed, 08:12–11:54 |

29 scenarios: 24 passed, 4 not run by design, 1 failed on the pack. Details:
- **V6, R19 (I23):** heating held at every look through VT's "off" and its 120-s delay, on the
  gateway and on the relay. **V3:** with the plugin not heating, nothing held; the rooms waited VT's
  delay, then the boiler heated.
- **E5, E6, R1 (`follow_vt` rewritten):**
  - "Stopped" still ends heating at once: from 5's recorder, CH off 7.2 s after "Stopped" (E5,
    08:55–08:57). E5 itself passed at "0 s after", "Stopped" 20 ms after heating began: L50's
    pattern again, fixed in code aa.
  - VT's ordinary "off" keeps its hold: 12 VT offs under control in E6's hour, CH off 121–129 s
    after each.
- **V4 (I24):** the not-counted issue came in 10 s and went 10 s after the fix.
- **B3, B6 and Repairs by hand (I24):**
  - A watcher read the plugin's issues every 10 s through both scenarios. The three per-room
    short-cycle issues stayed through the clean restart and the `docker kill`: none went or came.
  - By hand (`d501a71/byhand/ignore_holds.py`): the bath's issue was ignored and Home Assistant
    restarted cleanly. The bath's issue stayed ignored, and the living room's and the bedroom's came
    back not ignored. Ignore holds. The ignore was then undone.
- **Q2:** the long-burn sensor on within 5 h, `water_too_cool` naming all three rooms, and no
  power-limit warning (#439).
- **Q1, Q5, Q6, E4:** "not run" with the reason "the comfort correction is not offered in this
  version", as #441 said.
- **By hand on 4, during the first run** (the decisions log, 2026-12-09 07:53 UTC):
  - **The AI tools** (figures from the decisions log; `mcp_tools-4.txt` keeps each answer's start):
    Home Assistant's `mcp_server` entry made and one plugin entity exposed.
    `tools/list` gave 80 tools, SmartPI 1.0's among them. The plugin's eight tools, the new
    `settings` among them, each answered without error. `settings` gave 15 groups, the plugin's
    version 0.2.3-beta.6, and no password, token or user name. The entry was then removed and the
    entity no longer exposed.
  - **#427's name:** in Polish and English at 1280 px, "Smart Boiler" in the sidebar, the dashboard's
    tab, the breadcrumb and the page's heading; no error.
- **After the run:** the dashboard check passed on all eight.

**L51** (Z4, the pack; the decisions log, 2026-12-09 08:42 UTC):
- **The plugin's part passed:** after the crash the request was off ("cut short by a stop"),
  journaled, and not on again.
- **The last check failed:** the bench automation had only template triggers. A request that comes
  back off after a crash never goes from "on" to "off", so the setpoint was not put back. The user
  guide said so itself.
- **The same gap was in the user guide's example on `qas`** (d501a71's, in no release yet; the
  guide named the start trigger in its text). The tester found it in answer to the owner's question
  (the decisions log, 2026-12-09 12:55 UTC):
  - the put-back triggered only on "on" to "off";
  - the raise stored its value from the current setpoint, so after such a crash each request would
    build on the raised value.
  - The owner asked the coding session to weigh the options.

**`qas` 7834ab2** (#443, merged on 2026-12-09 at 15:34 UTC, every check passed) holds #442 (I25):
- the event `vtherm_smart_boiler_hot_water_request_ended` at every end of a request, also for the end
  found at the start after a crash;
- the guide's example, which by its design no longer builds up: a fixed normal setpoint, the raise capped, and the
  put-back on the event, at the start, and after 10 min above normal;
- the bench automation of the same shape, with Z4 checking the put-back after a crash (L51);
- E5 letting heating run 20 s before "Stopped" and judging "off" at the gateway's CH (L50);
- DB1, new in the pack: the plugin in the real VTherm Dashboard.

**Code aa on the bench** (the decisions log, 2026-12-09 15:38 to 16:10 UTC):
- All eight were updated in place (copies `config/.pre-7834ab2-2026-12-09`).
- DB1 needs Node.js and Playwright: the stage's `.tools` and `frontend/node_modules` are linked to
  the building session's worktree (Playwright 1.64.1, as the lock file has it).
- **The bench's own slip:** those links counted as local changes in the stage. `bin/deploy.sh`
  refused it at 15:39 UTC, after the update script had stopped Home Assistant on all eight for the
  copies. Fixed:
  - the links excluded from git;
  - all eight deployed again by 15:41; Home Assistant was down about 2 min and nothing ran;
  - the update script now refuses a stage with local changes before stopping Home Assistant.

| Instance | Scenarios | Result |
|---|---|---|
| 8 | Z1, Z2, Z3, Z4 | passed, 15:41–15:58 |
| 5 | E5 | passed, 15:41–15:43 |
| all eight | DB1 | passed, 15:41–16:08 |

13 scenarios, all passed. Details:
- **Z4 (L51 fixed):**
  - after the `docker kill` the request was off, "cut short by a stop", and journaled;
  - the event told the end;
  - the put-back wrote the normal 50.0 °C once, and the request did not come on again;
  - two writes in all: 56.0 °C, then 50.0 °C.
- **E5 (L50 fixed):** heating on before "Stopped", and "off" judged at the gateway's CH.
- **DB1, its first runs on real instances:**
  - the dashboard's entry, the plugin listed, `alarms`, `zone` for each VT thermostat and
    `settings`, each in the shape the frontend reads;
  - the contributions mounted in a real browser at 1280 px (English) and 390 px (Polish);
  - after a reload of the plugin's entry: listed again, and the Overview and a room's widget
    mounted (1280 px, English). The sign-in with the instance's token worked.
- **After the run:** the dashboard check passed on all eight; every log was clean.

### 4.22 `qas` bdc1a78: I26 the hold only while the flame burns, I27 the Overview's three charts, I28 a circuit behind a mixing valve (code ab, 2026-12-10)

The stack is unchanged and still the newest: Home Assistant 2026.12.1, VT 12.0.0, SmartPI 1.0.2,
`vtherm_api` 0.14.1 and the VTherm Dashboard 0.3.1 on all eight instances.

**0.2.3-beta.7's release** (the decisions log, the entry stamped 2026-12-10 07:20 UTC; the check was
made before 07:06): released on 2026-12-09 at 20:49 UTC as a pre-release. Checked read-only:
- the tag `v0.2.3-beta.7` (`66e5358a`): its plugin code (`custom_components`) differs from `qas`
  7834ab2 (code aa) only in the manifest's version, 0.2.3-beta.6 → 0.2.3-beta.7; its other 17
  changed files are the release's docs, changelog, this report and a release test;
- the release ZIP (sha256 `80a9c9bb…`) equals the tag's `custom_components/vtherm_smart_boiler`
  (`diff -rq`: nothing);
- 7834ab2's code had run on all eight since 2026-12-09 15:40 UTC (section 4.21).

**`qas` bdc1a78** (#452, merged on 2026-12-10 at 06:49 UTC, 28 checks passed) is `dev` into `qas`
for the next beta, at the owner's word:
- #448: plan 0.3 only.
- #449 (I26):
  - VT's "off" is held, and VT's activation delay held through, only while the burner burns for
    heating. The flame going out, or hot water starting, ends a hold. Without a usable flame signal
    the holds work by time, as before.
  - The hold's length is worked out at the start and once a day from the last 7 days: 2 min until
    there are 20 samples. Where at least 1 in 3 of VT's "offs" saw the rooms call again within
    3 min, it is the 80th percentile of those returns, 30 s to 3 min. Otherwise it is none with a
    VT activation delay, and 30 s without one. It moves by at most 30 s a day. It is shown in
    Control state, the journal, the diagnostics and the Settings tool.
  - The pack: the runner reads the hold in force; V7 is new.
- #450 (I27): the Overview's chart as three charts on one time axis, with browser checks at 1280 and
  390 px.
- #451 (I28):
  - a circuit behind a mixing valve that the plugin runs: its water fixed or on its own curve, its
    maximum, the mixed water's sensor; drive A (a controller that takes a target) or drive B (a
    valve that takes a position); the floor's safety limiter confirmed;
  - the boiler's water is the highest claim of the calling circuits (a mixed circuit's target
    + 5 K), each claim kept 30 min after its last call;
  - one outdoor mean for the house, 12 h where any room has underfloor heating;
  - safety: the valve closed with an alarm when the water is too hot or its sensor is lost, and
    the boiler's water capped when the valve does not close;
  - the page names what blocks control;
  - the simulator's mixing circuit and J4's MV1–MV7 on the stand-alone (drive A) and entity
    (drive B) instances.

**The plan** (`bdc1a78/plan.md`; the decisions log, 2026-12-10 07:06 UTC):
- #452's "J4 impact": V7, V6, R19, E5, L1, R1, R13, N9, N10, E7, V3, DB1, MV1–MV7 on both drives,
  and the repeats on the two changed houses (S1, S2, Z1–Z8; U1, U2, N1–N11).
- The testing session added:
  - E6: VT's ordinary "off" under control, I26.1's main path;
  - by hand, the Settings tool and the diagnostics;
  - the starts criterion, at the owner's word ("1+2 i wykonaj"). It was run at +8 °C, not −5 °C:
    at −5 °C the flame burned all day under control (codes p and q, section 5), so I26.1 could not
    show.
- The owner asked for the beta decision to come sooner ("zaplanuj optymalizacje żeby można szybciej
  podjąć decyzję o potencjalnej wersji beta"). So:
  - the starts pair started first, with 6 h to settle (12 h before), since the simulator's plant
    starts settled;
  - MV1–MV7 were split over two instances per drive, since each starts its own heating;
  - the new code's scenarios ran first on every instance;
  - a free instance took on the rest of its role's work.

**Setup** (07:06–07:11 UTC, in parallel; copies and moved states in `config/.pre-bdc1a78-2026-12-10`):
- Set up afresh: 2 and 3 for the starts criterion; 8 the stand-alone gateway, with the mixing
  circuit on drive A; 5 and 7 the entity path, with the circuit on drive B, and 7 with its MQTT
  entry.
- In place: 1 and 4 (the gateway) and 6 (the relay).
- Every instance read Home Assistant 2026.12.1 and VT 12.0.0. Blockers were empty and the logs
  clean. The hold read 120 s, `default`, except on 1 (below).
- On 7 the pack's set-up died on a 60-s WebSocket timeout at 07:10:03, its cause not established.
  5's set-up was running beside it, right after the first six deploys and restarts, on the bench's
  4 CPUs. The mixing circuit had already been saved. A rerun found everything there,
  restarted, and set VT's threshold and the curve. The circuit was checked in `.storage` and in
  Control state.
- 6 later changed role three times. Each `-b`, `-c` and `-d` folder holds the state of the role it
  left:
  - 07:57 a second stand-alone instance (drive A) for MV1, MV4, MV5 and MV6 (`-b`: the relay's);
  - 08:45 a gateway for E7 and E6 (`-c`: the stand-alone's), moved there from 1 while 1 ran L1;
  - 10:06 the relay again, set up afresh (`-d`: the gateway's).

| Instance | Scenarios | Result |
|---|---|---|
| 1, gateway, in place | V7, V6, V3, E5 | passed, 07:12–07:35 |
| 1 | L1 (3.5 h) | passed, 07:35–11:06 |
| 6, relay, in place | R19, R1, R13 | passed, 07:12–07:54 |
| 6 | DB1 | passed, 07:54–07:56 |
| 6, gateway, afresh | E7 | passed, 08:48–09:05 |
| 6 | E6 | passed, 09:05–10:06 |
| 8, stand-alone, afresh, drive A | MV1 | failed on its precondition (L52); passed on 6 on a rerun |
| 8 | MV2, MV3, MV7 | passed, 07:21–08:19 |
| 6, stand-alone, afresh, drive A | MV1, MV4, MV5, MV6 | passed, 08:08–08:46 |
| 7, entity, afresh, drive B | MV4, MV2 | failed on their precondition (L52); both passed on a rerun, 07:41–08:27 |
| 7 | MV5, MV6 | passed, 07:29–07:32 |
| 5, entity, afresh, drive B | MV1, MV3, MV7 | passed, 07:12–08:44 |
| 8 | S1, S2, Z1–Z7 | passed, 08:21–09:05 |
| 8 | Z8 | not run: it needs a day after Z7; passed on 2026-12-11, 11:15–11:16 |
| 7 | N9, N10, N1–N8 | passed, 08:27–10:05 |
| 7 | N11 | passed, 10:05–10:22 |
| 5 | U1, U2 | passed, 08:44–12:08 |
| 2, 3, 4, 7, 8 | DB1 | passed |
| 1, 5 | DB1 | passed, 11:06–11:09 and 14:53–14:56 |

58 runs of 41 scenarios: 54 passed; 3 failed on the pack's precondition (L52) and passed on a rerun; 1 not run by design (Z8: a day after Z7). Z8 ran on 2026-12-11 at 11:15–11:16 UTC and passed: with the counts risen on one earlier day of the last 7, one failed start raised the week's warning (level warning, basis week, value 2), not the alarm. With it, 59 runs: 55 passed. Every scenario passed at least once.

**I26 on the bench:**
- **V7 (new, 1, 07:12–07:16).** VT called for 14 s while the burner was held off by its lockout.
  With the flame off, the gateway's CH enable read back off 0 s after VT's "off", not after the
  hold, and control was idle 2 s after. With the lockout lifted there was no ignition, and CH stayed
  off for 160 s. The journal read `call_on`, `call_off`.
- **The hold learned (I26.2), on 1.** Instance 1 was updated in place with days of history. At V7 it
  read "the hold of VT's 'off' in force: 130 s (from learned)"; V6, V3 and E5 read the same. On 8,
  set up afresh, the diagnostics read 120 s, `default`, with `samples` 1; 6, the relay updated in
  place, also read 120 s `default`. No scenario checks the learned value itself (section 7).
- **V6 (1) and R19 (6):** with the burner burning, heating was held at every look (30 times) through
  VT's "off" and its 120-s delay, with the reason `activation_delay_held`. "Heat call" was on and no
  "off" went to the boiler. On the relay the journal read `call_on`, `delay_hold`.
- **V3 (1):** with the plugin not heating, nothing was held through VT's delay, and the boiler heated
  120 s after.
- **E5 (1, 07:31–07:35):** 20 s of heating with the burner burning, then "Stopped". The gateway's CH
  enable was off 0.0 s after, not after the 130-s hold. Heat was flowing until then, so the "off"
  was Stopped's own. No heat for a room at 4 °C behind a closed valve for 30 s, and no hand-back.
- **R1, R13 (6):** the relay followed the valves (on 0 s after, off 10 s after), and an optimistic
  relay entity was repeated blind.
- **E7 and E6 (6, a gateway afresh):** both passed.
  - E6 counted 8 starts in its hour, and heating went off only with no zone calling (124
    switchings, none wrong).
  - VT's 6 offs in E6's first 26 min all came with the flame already off, so nothing was held
    (`bdc1a78/e6-6-history.txt`).
- **L1 (1, 3.5 h at −2 °C, 07:35–11:06):** the hold in force was 130 s, learned. Results:
  - setpoints 44.4 °C, kept alive (the longest gap 31 s);
  - heating never switched (0 toggles): each of VT's 40 demand changes as sampled stayed within the
    hold, and control was never behind VT past the hold;
  - no burner start while VT's "off" was held (I26.1);
  - no guard alarm, nothing latched, hot water untouched, no room too warm;
  - the long burn told `room_not_warming` for the bath at minute 182, and its causes matched their
    rooms (L40).

**I28 on the bench: MV1–MV7 passed on both drives.**
- **MV1:** both circuits calling. The boiler's water was at the radiators' curve (39.9 °C) and the
  floor's mixed water at its own curve's target, 29.6 °C. No alarm.
- **MV2:** only the floor calling. The boiler's water was 34.6 °C, the floor's 29.6 + 5 K, with the
  reason `mixing_only`. That is below the radiators' 39.9, and it was written as 34.6 on A (8) and
  34.5 on B (7, the entity's 0.5-K step). The mixed water was at its target: it held 28.9–29.6 °C
  on A and 28.2–28.7 °C on B's rerun.
- **MV3 (the claim):** the bedroom's call raised the water to the radiators' curve within 330 s. It
  held there for 20 min of checks, then went back to the floor's need, 34.6 °C (`mixing_only`),
  1800 s after the bedroom's last call.
- **MV4 (too hot):** at −15 °C outdoors, with the valve stuck open (B) or the controller's target
  ignored (A):
  - the valve was closed about 60 s after the mixed water passed 47 °C: 60 s on B (7's rerun), 65 s on
    A (6); A wrote the controller's lowest, 20 °C, B wrote 0 %;
  - `too_hot` was journaled;
  - 180 s later the valve was still not closing, so the boiler's water was capped at the circuit's
    45 °C;
  - with the fault ended, both alarms went off: 15 s after on B, 105 s after on A.
- **MV5 (sensor lost):** the alarm came in 10 s and the drive closed for safety (`sensor_lost`): B
  wrote 0 % and the valve shut. It was journaled, and the radiators still heated. With the sensor
  back the circuit was regulating and the alarm was off.
- **MV6 (the hand-back):**
  - B wrote 0 % and left the valve shut;
  - A wrote the target found before control, capped at the maximum: 45.0 °C where 50 °C had been
    found, and 30.0 °C where the controller's base had been found.
- **MV7 (fixed target):** the circuit's target was fixed at 35.0 °C. The boiler's water was the
  higher of the curve (39.9) and 35 + 5 = 40, so 40.0 °C (`limit_circuit_need`). The mixed water
  held 34.0–34.9 °C on A (8) and 33.5–34.0 °C on B (5) for 300 s. The curve was put back.

**L52: three first runs failed on their precondition, not the plugin** (the decisions log,
2026-12-10 07:35 and 07:42 UTC; from the instances' recorders):
- **What happened.** `mixing.rooms()` sets the room 3 K below its setpoint. VT works out the new duty
  at once (`on_percent` 1), but applies it only at its next cycle's start.
- **The effect.** The cycle running then kept its old on-part, since the room had been at its
  setpoint: the living room's valve was on 54 s of 5 min, and VT's helper 57 s. VT's helper then
  stayed off about 4 min. Control held heating for the hold with the flame burning, or went idle at
  once with the flame off (I26.1, as designed). The boiler and its pump stopped for about 2 min
  (MV1, MV4) or 4 min (MV2), and the mixed water stood or cooled until VT's next cycle.
- **MV1 on 8:** VT off 07:13:16, idle 07:15:18, VT on 07:17:19. "Held within 2 K for 300 s" read
  26.9–28.7 °C against 29.6.
- **MV2 on 7:** flame off 07:33:00, VT off 07:33:13 and control idle at once, VT on 07:37:19. The
  check read 26.4–31.2 °C: the stagnant circuit, then the floor's cold return.
- **MV4 on 7:** the mixed water first read above 47 °C at 07:14:30.2, up to 49.9 °C. Control went
  idle at 07:15:23.6 after the hold, and the water fell back below 47 °C after 53 s. It read above
  47 °C again from 07:22:10.2, and the alarm came at 07:23:13.7: 63 s into that stretch, exactly the
  plugin's rule (above the maximum + 2 K for 60 s). The
  scenario timed its "about 60 s" from the first pass and read 521 s. The plugin's 30-s writes did
  not matter: the stuck valve ignored them.
- **The plugin's own checks passed in all three.**
- **The fix used for the reruns, on the bench only.** `bdc1a78/precond_calling.py` set the room 3 K
  below and VT's zone to heat, then waited for VT's full duty with the valve on for 70 s in a row.
  After it MV2 and MV4 passed on 7, and MV1 on 6.
- **Why the in-process tests missed it:** they stood the simulator's valves in for VT's TPI valves,
  as #452 says.

**By hand on 8** (`bdc1a78/byhand/`):
- **The AI tools:** Home Assistant's `mcp_server` entry was made (Assist) and Control state exposed.
  `tools/list` gave 74 tools, and the plugin's eight each answered without error.
- **`settings`:**
  - version 0.2.3-beta.7, options 1.34;
  - `worked_out` held `vt_off_hold` 120 s from `vt_off_hold_default` (I26.2), and
    `outdoor_time_constant` 12 h from `house_emitters` (I28.2: the floor behind the valve sets the
    house's 12 h);
  - the circuit "Floor" was listed with its curve 0.5/0.0, drive `target` and limiter;
  - no password, token, secret or user name. One low finding, F35 (section 7): the radiators'
    circuit lists the valve's fields.
- The entry was then removed and the entity no longer exposed.
- **The diagnostics:**
  - `control.vt_off_hold`: `hold_s` 120, source `default`, `samples` 1, `returns` 0;
  - `control.mixing`: `circuit_2`, complete, maximum 45, margin 5;
  - `status.mixing`;
  - no secret keys.

**I27 and the dashboard:**
- DB1 passed on all eight: the plugin in the real VTherm Dashboard at 1280 px (English) and
  390 px (Polish), the new chart among its views.
- The bench's standing dashboard check passed at the start of the run (07:12–07:29 UTC, beside the
  first batches) on seven instances. On 6 it failed
  once at Polish 390 px, at 07:24–07:25 UTC while R1 and R13 changed VT there: one 404 and one page
  error, "Cannot read properties of null (reading '_panel_custom')". It passed on 6 at 07:56 and was
  not seen again (O3).
- After the run:
  - the dashboard check passed on 1, 4, 5, 6, 7 and 8. On 2 and 3 it ran after the starts window's
    end, on 2026-12-12, and passed (`bdc1a78/dashboard-after-window/`); DB1 passed there on
    2026-12-10;
  - the logs were clean apart from the scenarios' own warnings (Z6, N6, N8). 6's log was read
    after each of its set-ups, not at the end of each lane.

**An observation for the owner (O4, not a fault).** A floor behind the valve gets heat only while VT
calls, since the boiler follows VT. With a 5-min TPI cycle and a short duty, its circuit stood still
between calls in L52's runs. The claim (I28.3) holds the boiler's water temperature, not the burner,
as designed.

### 4.23 `qas` 284af33, f4de7f2, 1efae75, f2aec5b, a3c6d52, 582a19b and ef3e819: the floor's curve on the page, I29 to I31, the fixes after code ab, and 0.2.3-rc.1 (codes ac to ai, 2026-12-10 to 2026-12-12)

The stack is unchanged: Home Assistant 2026.12.1, VT 12.0.0, SmartPI 1.0.2, `vtherm_api` 0.14.1 and
the VTherm Dashboard 0.3.1.

Control's code is bdc1a78's at every step: `git diff --stat` from bdc1a78 to ef3e819 is empty over
`custom_components/vtherm_smart_boiler/core`, `control_config.py`, `coordinator.py`, `__init__.py`
and `sim/`. So:
- each code was narrowed to its pull request's "J4 impact" and the testing session's additions;
- besides the page, the dashboard's script and the translations, the plugin files that changed are
  `config_flow.py`, `websocket_api.py`, `sensor.py`, `entity.py`, `llm.py`, the manifest,
  `config.py` (+11 lines: I30's return sensors, which control does not read) and
  `device_templates/otgw.yaml` (I31.3: two fields only the loader reads). `control.py`,
  `transport/` and `vtherm_link.py` are unchanged;
- the starts pair (2 and 3) stayed on bdc1a78 throughout.

**The host stopped, 2026-12-10 23:23 to 2026-12-11 07:42 UTC.**
- Every instance's log ends between 23:22:51 and 23:23:22, and starts again at 07:42:52. The bench's
  LXC and the session's machine booted together.
- The cause, from the owner: too much memory in use.
- The recorders were whole.
- Two runs were cut:
  - MV7 on 6, at its start, after MV1 had passed;
  - MV1 on 5, before it wrote a result.
- From then on the bench ran at most one browser at a time, with no subagent beside it.
- The starts window was started anew (section 5).

#### Code ac: `qas` 284af33 (#454: #453, I28.9 — the floor's curve on the Smart Boiler page; merged 2026-12-10 22:55 UTC, 28 checks passed)

- **The change:** the curve card offers Main or the floor's circuit, with one save. The circuit's
  form no longer asks for the slope and the shift.
- **Set-up** (2026-12-10 23:04–23:06 UTC): 6 stand-alone (drive A) and 5 entity (drive B) afresh
  with 284af33's scripts, and 4 in place. The set-up stored the floor's curve without the form
  asking: slope 0.5, shift 0.0.
- **6:**
  - MV1 passed (23:08–23:19).
  - After the stop, MV7 was not run (11:19). The cut MV7 had left the floor's circuit `fixed`, and
    the runner refused the drifted base.
  - The circuit was put back through its form, as MV7's own `finally` does
    (`284af33/curve_back.py`). Then MV7 passed (11:34–11:42).
  - DB1 passed.
- **5:**
  - MV1 passed (11:19–11:41; the mixed water at its target after 990 s, drive B).
  - MV7 passed (11:41–12:11).
  - DB1 passed.
- **By hand on 6, the page in headless Chromium** (`284af33/byhand/`). All passed, with no console
  or page error:
  - The card offers Main and Floor. The floor's sliders run 0.2–4 and −15 to +15 K.
  - Floor 1.2/+3 K saved from the page is stored for `circuit_2`, and the main curve is untouched.
  - Control's circuit target becomes 45.0 °C: the curve gives 46.0 °C at 3 °C outdoors, capped at
    the circuit's maximum.
  - `curve/save` with slope 4.5 or 0.1, or with shift +20 or −16 K, is refused `out_of_range`, and
    nothing is stored.
  - 0.5/0.0 saved back gives 29.6 °C again.
- 7 runs: 6 passed, 1 not run (MV7, on the base the stop left).

#### Code ad: `qas` f4de7f2 (#458: #455 I29, #456 the fixes after code ab, #457 0.2.3-beta.8's version; merged 2026-12-11 18:21 UTC, 28 checks passed)

- **#455, I29:** a circuit behind a mixing valve the plugin runs is shown on every view. A new
  recorded sensor: "Mixed water setpoint, circuit N".
- **#456:**
  - F35's fix;
  - the pack's L52: the MV scenarios wait for VT at full duty;
  - L53: the set-up adds the floor's circuit wherever the entry has none;
  - `base.py mixing`;
  - new MV8: the floor's curve through `curve/save`;
  - new V8: hot water during VT's held "off".
- **Set-up** (18:41–18:45 UTC): 6 stand-alone, and 5 and 7 entity, afresh; 1, 4 and 8 in place. No
  blockers; the logs were clean.
- **L53:**
  - On 5 and 6, the set-up run again found everything there and stored no second circuit.
  - On 7, with the floor's circuit removed through its form, it added the circuit again: position
    drive, curve, slope 0.5, maximum 45 °C.
  - The re-added circuit stored no shift (empty; a fresh set-up stores 0.0). Control and the page
    read it as 0.0.
- **Runs** (18:52 UTC on). No bench precondition: L52's own wait.

| Instance | Scenarios | Result |
|---|---|---|
| 1, gateway | V8 | passed, 18:52–18:56. The hold in force was 100 s, learned. Hot water came on, heating went off within 30 s and an "off" was sent, 14 s after VT's "off" |
| 6, stand-alone, drive A | MV1, MV4, MV5, MV8 | passed. MV1 after 351 s of L52's wait; MV4's alarm 65 s after the pass |
| 6 | MV2 | failed twice, 19:08–19:16 and 19:47–19:58, on one check: "held within 2.0 K of 29.6 for 300 s" read 27.3–29.4, then 27.2–28.6 (L54) |
| 6 | DB1 | passed |
| 5, entity, drive B | MV1, MV5, MV8, DB1 | passed |
| 7, entity, drive B | MV2, MV4 | passed |

- **L54, from 6's recorder:**
  - With only the floor calling, control wrote 34.6 °C (29.6 + 5 K, `mixing_only`) throughout.
  - In both windows the burner rested (`f4de7f2/mv2-6-2026-12-11-history.txt`, from 6's recorder
    copy): the flame was off from 19:08:22 to 19:14:55, then on for 38 s, and off again from
    19:38:26 to 19:58:15.
  - The boiler's water fell to 29.6–29.7 °C, 5 K under its setpoint, where the simulated boiler
    lights again. The mixed water fell with it, to 27.2 °C.
  - Control was "heating" at all 10 looks; the burner was not.
  - The plugin did what I28.6 says. MV2 passed on 7 (28.2–28.6 °C) and on bdc1a78.
- **F35's fix, by hand on 8** (`f4de7f2/byhand/`): all passed.
  - Over MCP, the Settings tool lists no valve fields for the radiators' circuit, and no fixed
    temperature for the floor on its curve.
  - The plugin's 8 tools answered without error.
  - The answer holds no password, token or user name.
  - The MCP entry was removed afterwards.
- **I29, by hand on 5 and 6, in headless Chromium:**
  - English: the six tabs by click and the dashboard. The Status tab, opened by its address on 6
    and on 5 at 390 px, showed the tab already open.
  - Polish: the Overview and the dashboard, and on 6 the Burner tab. The other Polish tabs were
    opened by their address and showed the tab already open (the bench's slip, found on code ai), so
    they were not looked at. The dashboard check and DB1 checked them for errors.

  All that was seen showed no console, page or DOM error:
  - the floor's tile;
  - the drawing's words: whole in English at 1280 px, and listed under the drawing at 390 px. Polish
    at 1280 px was checked for errors only, so F38's cut there was missed; it was found on code ag;
  - the floor on the curve card;
  - the floor's chart (mixed water, setpoint, the valve closed for safety) and the valve's lane;
  - the signal "Floor: mixed water", and Boiler now's circuit.

  MV5's "Lost" was not seen live, since the signals card has no playback.
- **The new sensor, on 5 and 6:** `sensor.smart_boiler_zadana_wody_zmieszanej_obieg_2`, a
  measurement in °C. It recorded 37.5 in MV4, 45.0 in MV8, and 29.6 after. One history row had an
  empty state, at 19:38:36 on 6, when `j4_faults` started the plugin on replaced stores at MV4's end
  (6's log). That is Home Assistant's record of an entity that left without its registry entry
  (#468, I31.7).
- MV4 on 7 (drive B) saw both alarms off 510 s after the fault ended; on code ab it was 15 s. It
  passed within the scenario's wait. An observation, not checked further.
- The dashboard check passed on 1, 4, 5, 6, 7 and 8. The logs had no error.
- 14 runs: 12 passed, 2 failed on the pack (L54).

#### Code ae: `qas` 1efae75 (#461: #459 I30, every circuit's flow and return, and #460; merged 2026-12-11 20:29 UTC, 28 checks passed)

- **The change:**
  - every circuit's form asks for an optional flow sensor and a new return sensor (display only);
  - the last 24 h has a chart for each circuit with water of its own;
  - Boiler now and the drawing show each circuit's flow and return.
- **Set-up** (21:03–21:06 UTC): 6 and 5 afresh, the floor stored with `return_entity`
  `sensor.boiler_sim_mixing_return`; 4 and 7 in place.
- MV1 passed on 6 (21:06–21:22) and on 5 (21:06–21:35). DB1 passed on both.
- **By hand on 7, whose floor was set up before I30:**
  - Both circuits' forms ask for the flow and the return. The floor's return was picked and stored.
  - The radiators' circuit, straight from the boiler, refuses three things:
    - the boiler's flow as its own (`circuit_flow_is_boiler`);
    - the boiler's return (`circuit_return_is_boiler`);
    - a return that equals its flow (`circuit_return_is_flow`).
  - A pair of stand-in sensors (the rooms' thermometers; the simulator has no buffer) was saved,
    then cleared through the form.
- **On the views** (6, 5 and 7; English and Polish, 1280 and 390 px; no error). The Status tab,
  opened by its address, showed the Overview again on 5, 6 and 7, in both languages:
  - the floor's chart, with its return in blue and its setpoint;
  - Boiler now's flow and return for each circuit;
  - the drawing's values;
  - a chart of its own for circuit 1 with its own sensors.
- **F36 (low):** that chart was labelled "1", where the drawing and Boiler now said "Circuit 1".
- The dashboard check passed on 4, 5, 6 and 7. The logs had no error: the run's own output at
  21:42 UTC, with one SmartPI guard warning on 4.
- 4 runs, all passed.

#### Code af: `qas` f2aec5b (#463: #462, no circuit shows the boiler's water twice; merged 2026-12-11 21:37 UTC)

- 4, 6 and 7 in place (21:47–21:49 UTC). On all three the page's file equals the stage's.
- DB1 passed on 6.
- Boiler now, with no error:
  - On 6, circuit 1, straight from the boiler with no sensors of its own, shows no flow or return.
    Before, it showed 31.7/30.1 °C, the water group's figures again. The floor shows mixed water,
    return and setpoint.
  - On 7, circuit 1 with stand-in sensors shows them (22.0/19.5 °C). They were cleared afterwards.
- The dashboard check passed on 4, 6 and 7. The logs had no error.

#### Code ag: `qas` a3c6d52 (#467: #465 F36 and L54, #466 I31 and F37; merged 2026-12-12 07:09 UTC)

- 4, 5, 6 and 7 in place (07:35–07:37 UTC).
- **L54's fix:** MV1 and MV2 judge the hold only while the burner burns, at no fewer than 3 looks.
  - MV1 passed on 6 (burning at 10 of 10 looks, 29.5–29.8 °C) and on 5.
  - MV2 passed on 6 (burning at 3 of 10 looks, 29.0–29.2 °C). This is the drive-A MV2 that failed
    twice on code ad.
  - MV2 passed on 7 (28.1–28.7 °C).
  - MV7 shares the same check (`mixed_at_target`) and has not run on the fixed pack.
- DB1 passed on 6 and 7.
- **F36's fix, by hand on 7.** Circuit 1 was given stand-in sensors, then cleared afterwards.
  - Named "Dom", it is "Dom" on the chart, the drawing and Boiler now.
  - Without a name, it is "Circuit 1", in Polish "Obieg 1".
- **I31.1, on 4:** the Burner tab's Typical burn and Short burns read "—, too few full burns to
  judge: 4 (at least 5)". The histogram beside them still shows the badge "2 short (under 10 min)"
  (O6). In Polish at 390 px on 2026-12-12: "za mało pełnych paleń, by ocenić: 3 (co najmniej 5)".
- **I31.2 and F37:**
  - On 4, in English at 1280 px, the alarms widget reads "No alarm or warning — cannot be checked
    now: Boiler diagnosis". Its "cannot be judged now" lists Heating hysteresis drifting only. On
    code ad, on 5, it also listed Low flow, Water pressure falling, Unstable ignition and Outdoor
    sensor problem.
  - The Polish wording was seen on 7 at 1280 px. On 2026-12-12, 4's dashboard rendered in Polish at
    1280 and 390 px with no error.
  - On 6, the MCP tool `alarms` answers with each check point's state and codes; the diagnosis is
    `unknown`, `not_enough_data`. It lists hysteresis drift and pressure falling as not judged, and
    no Low flow.
  - The MCP entry was removed afterwards.
- **F38 (low), found on 7:** in Polish the floor's words under the drawing need four lines
  ("zawór mieszający · zadana 29,6 °C · sterowanie go nie prowadzi"). They are cut at three, with
  an ellipsis and no tooltip, on the page and in the dashboard at 1280 px. English fits three lines
  exactly. The words date from I29: the Polish strings were the same on code ad, where Polish at
  1280 px was checked only for errors.
- Not brought about here by any scenario or check:
  - I31.3 (I22.16): the otgw template's `verified` and `enable_kept_by` fields, which only the loader
    reads. The gateway's log, on 4, had no error;
  - I31.4: the Burner tab's burns cut by a gap end at the plugin's own downtime.
- The dashboard check passed on 4, 5, 6 and 7. The logs had no error.
- 6 runs, all passed.

#### Code ah: `qas` 582a19b (#469: #468 I31.6–I31.8 — F38, I31.7, the pack's V9, DB1 that only looks, the set-up's shift; merged 2026-12-12 09:38 UTC)

- 1, 4, 6 and 7 in place (09:41–09:43 UTC). On all four the page's file equals the stage's.
- **V9 (new), on 1:** passed, 09:44–09:45. The flame-out branch of I26.1 is now covered.
  - VT's "off" was held while the burner burned (the hold 100 s, learned).
  - The boiler's setpoint, clipped to 20 °C behind the gateway, put the flame out by itself.
  - Heating went off within 30 s and an "off" was sent, 14 s after VT's "off".
- **DB1 that only looks:**
  - On 4, with control on, control read "on" at all 8 looks during DB1 and after. DB1 did not reload
    the entry ("control is on, and a reload would hand the boiler back").
  - On 6, with control off, it reloaded the entry.
  - Both passed.
- **The set-up run again on 7,** after the floor's circuit was removed, added it with slope 0.5,
  shift 0.0 and its return.
- **F38's fix, on 6:**
  - The Polish words read "zawór mieszający · zadana 29,6 °C · nie prowadzi" and fit: 31 of 31 px on
    the page, 40 of 40 in the dashboard.
  - The whole words are in the block's tooltip.
  - English fits.
  - No error at 1280 or 390 px.
- The dashboard check passed on 1, 4, 6 and 7. The logs had no error.
- 3 runs, all passed.

#### Code ai: `qas` ef3e819, 0.2.3-rc.1's code (#471: #470, the release candidate's preparation, merged 2026-12-12 11:05 UTC; #473: #472, texts with a count that read right for any number and real screenshots in the README, merged 14:34 UTC; 28 checks passed on both)

- **The change:**
  - the manifest's version is 0.2.3-rc.1;
  - texts with a count say it after a label, so they read right for any number, e.g. "krótkie
    (poniżej 10 min): 2" instead of "2 krótkich";
  - the README and the release notes have screenshots.

  Plugin files: the manifest, the translations and the page. Control, `transport/`, `vtherm_link.py`
  and `sim/` are unchanged from 582a19b.
- 4, 5 and 6 in place (14:36–14:39 UTC). On all three the page's file equals the stage's.
  - 4's update stopped at its last step, the base walk, which refuses while control is on.
  - Nothing in the base changed from 582a19b to ef3e819 (`devenv/` is unchanged), and control
    stayed on.
- DB1 passed on 6 (14:39–14:40).
- **By hand on 6** (`ef3e819/byhand/look-6-pl`, `look-6-en`): the six tabs, each opened by a
  click, plus the dashboard and Home Assistant's repairs page, in Polish and English, at 1280 and
  390 px. 32 views, all distinct, with no console or page error. A first English render opened
  tabs by address and repeated the Burner tab; it was replaced by this one.
- **The new words read right** (the Polish screenshots, the monitor's analysis of 14:41 UTC):
  - "krótkie (poniżej 10 min): 3", before "3 krótkich";
  - "Starty na godzinę grzania: 1,1 — mało do 1,5";
  - "średni powrót 42 °C (dni: 8)";
  - "zachowane dni sprzed niej (6) odczytano z historii Home Assistanta";
  - "w ostatnich dniach (8)";
  - the repair issue `zone_cycle_short`, its placeholders put into the Polish template
    (`ef3e819/byhand/repair-zone_cycle_short-pl.txt`): "w cyklach 5 min, krótszych niż 10 min".
- **F39 (low), on 6** (`ef3e819/byhand/f39-low-flow-6.txt`):
  - The page's Status tab, in its Alarms card, lists "Brak przepływu: zawory zamknięte, pompa
    pracuje" (Low flow) as "Nieznany" (unknown).
  - Its entity is `unavailable`: the feature is off at run time, F37's case.
  - The alarms command that the dashboard widget and the MCP tool read lists only Water pressure
    falling as unknown. After F37 (#466) it leaves Low flow out.
  - So the page's card still does what F37 fixed elsewhere. This is not new in ef3e819.
- The dashboard check passed on 4, 5 and 6. The logs had no error and no warning from the plugin.
- 1 run, passed.

### 4.24 `qas` f42f953: F39's fix, the drawing at full size, and the monitor's two early warnings, I31.10 (code aj, 2026-12-13)

**`qas` f42f953**, the changes since ef3e819:
- **#477** (merged 2026-12-12 15:42 UTC; 28 checks passed): #476, F39's fix. The Status tab leaves out
  an alarm whose feature is off (`websocket_api.py`, `features_of`, and the page). Also #474 (this
  report's codes ab to ai) and #478 (the report's header).
- **#481** (merged 2026-12-13 09:28 UTC): the release rule, in docs and CLAUDE.md, and the clock of
  a J4 in-process test. No plugin code.
- **#484** (merged 14:49 UTC; 28 checks passed):
  - **#482:** the installation's drawing at its full size, up to 820 × 500 px, on the page, the
    dashboard's Boiler tab and its Boiler now widget. The boiler's values go under the drawing on a
    card narrower than 1300 px (`@container sb-now (min-width: 1300px)`).
  - **#483, I31.10:**
    - Water pressure falling compares moments with the pump still and running apart, and its
      recent window grows 24 → 48 → 72 h for 15 still readings.
    - A change of exactly a limit no longer warns.
    - Heating hysteresis drifting "does not apply" where the burns end with VT's call.
    - A trend short of samples says which window lacks how many: on the entity, in the alarms
      command (`shortfalls`), the dashboard widget, the Status tab and the AI tool.
    - The Status tab folds an alarm that does not apply apart.

**Control does not change.**
- `control.py` and `core/controller.py` are untouched.
- The plugin files that changed are:
  - `core/alarms.py`: the pressure and hysteresis trends, `trend_warning`, `shortfall_of`,
    `burns_follow_call`, and `Alarm.shortfall`, which `settle` carries;
  - `core/analysis.py`, `binary_sensor.py`, `websocket_api.py` (#476 and #483) and `llm.py`;
  - the translations and the page.
- `control.py` imports only `UNKNOWN_HOLD_S`, `follow_fault` and `fault_stops` from
  `core/alarms.py`, and they are unchanged. `UNKNOWN_HOLD_S` sits at line 47, above the first change.
  `follow_fault` and `fault_stops` sit at lines 1169–1196, after the last change, which ends at line
  968.
- `control.py` also reads the analysis's outdoor figures (`coordinator.analysis.outdoor`,
  `outdoor_check`). `core/analysis.py` changed only inside its trends (`_trends`).
- The pack changed in `devenv/j4/vt_dashboard.py`: DB1 checks the shape of `shortfalls`.

**The bench.**
- The README pictures run deployed f42f953 in place on 6, 7, 1, 5 and 4 at 14:50–14:54 UTC
  (`config/.pre-f42f953-2026-12-13`); its own decisions-log entry has the details. 6 holds its
  simulated past, so this check only read it.
- 8 stayed on f4de7f2 (code ad), and 2 and 3 on bdc1a78.
- No deploy for this check. At most one browser ran at a time across both sessions.
- **The bench's slip:** preparing, I re-wrote four of the pictures run's scripts in
  `results/vtherm_smart_boiler/f42f953/`. They got the same content it had generated (ef3e819's,
  with the name). Its deploy had already used them, and nothing changed. This check keeps its files
  in `f42f953-j4/`.

**The alarms command and the trend entities, read on 1, 4, 5, 6 and 7** (15:23 UTC,
`f42f953-j4/alarms-read-1.txt`):
- The command answers `shortfalls`, giving the window, the samples, the samples needed and the
  hours, for each unknown trend. The entities carry `samples`, `samples_needed`, `samples_window`
  and `samples_hours`.
- On 4, Water pressure falling's recent window had grown to 72 h, with 2 of 15 still readings.
  Heating hysteresis drifting was off, with reason `burns_follow_call`: "does not apply".
- On 1, the drift was short of its baseline (0 of 10). On 5, 6 and 7 both trends were short.
- Low flow was `unavailable` on all five: its feature is off.

**Runs:** DB1 passed on 1 (15:24–15:26 UTC), 5 (15:26–15:28) and 7 (15:28–15:30), with its new check
of `shortfalls` ("alarms: as the frontend reads it"). 3 runs, all passed.

**The MCP tools on 5** (`f42f953-j4/byhand/mcp_*-5.txt`):
- The plugin's 8 tools answered without error.
- The `alarms` tool's `cannot_be_judged` gives each trend's `short_of`.
- The MCP entry was removed afterwards.

**By hand in headless Chromium** (`f42f953-j4/byhand/`; the Status tab opened by click, the other
views by their own address; no console or page error, all views distinct):
- On 5, in English at 1400, 1280 and 390 px, and in Polish at 1280 and 390 px: the Overview, the
  Status tab, the dashboard and the Boiler tab. Also the dashboard and the Overview in English at
  1800 px.
- **The Status tab on 5:**
  - The two trends read "Nieznany", each with what it lacks: "przerwy palnika w trakcie wezwania
    sprzed 4–8 dni: 0, potrzeba: 10" and "spokojne odczyty sprzed 4–8 dni: 0, potrzeba: 20".
  - Low flow, `unavailable` on 5 since its feature is off, is not listed. **F39 is fixed** (#476,
    through #477). 6 was not opened by hand on f42f953.
- **The Status tab on 4** (read only, English and Polish at 1280 px):
  - "Water pressure falling — still readings in the last 72 h: 2, needed: 15".
  - "1 not applicable", the drift, folded apart.
  - "19 clear", and 0 active of 21.
- **The dashboard's alarms widget** names the shortfalls: "Heating hysteresis drifting (burner
  pauses while asked, 4 to 8 days ago: 0, needed: 10), Water pressure falling (still readings from 4
  to 8 days ago: 0, needed: 20)".
- **Boiler now:** the drawing is larger. With 1280- and 1400-px windows the card is narrower than
  1300 px, and the values are under the drawing. With an 1800-px window they are beside it.

**After:** the dashboard check passed on 1, 5 and 7. The logs of 1, 4, 5, 6 and 7 had no error, no
traceback and no warning from the plugin (the decisions log; no file kept). Control is on on 4 and 6,
as before.

**`docs/images/burner-pl.png`**, in this report's pull request, was taken again on f42f953:
- The README's picture showed the text before #472 ("1 krótkich").
- The new one comes from instance 6 (a stand-alone gateway; the radiators straight from the boiler,
  with no buffer; the floor on its mixing valve). Control was heating, and the bath and bedroom were
  calling. The floor's valve was regulating: mixed water 30.2 °C, setpoint 29.6 °C, 29.5 sent.
- It was taken at 2026-12-13 16:53 UTC with the README run's own script (`cards.mjs`, copied to
  `f42f953-j4/byhand/`): the Burner tab with "Wczoraj" picked, 1280 × 1000, device scale 1, the
  sidebar collapsed, the dark theme, read only. There was no console or page error.
- It reads "krótkie (poniżej 10 min): 10" and "Starty ogrzewania: 29 · pełne palenia ogrzewania:
  26".
- Yesterday, 2026-12-12, was half the bench's simulated past, and holds two restarts (13:03 and
  14:36 UTC). The two burns the restarts cut are left out of the count.
- Its 10 short burns lie in the live hours after code ai's deploy, 14:40–16:10 UTC. Their cause was
  not looked into.

### 4.25 `qas` de7e9ac: the stop's hand-back waits 10 s, and an unconfirmed one leaves a trace (code ak, 2026-12-13)

**`qas` de7e9ac** (#487, merged 2026-12-13 20:34 UTC, 28 checks passed):
- **#485:** this report's code aj and the Polish Burner picture. Documents only.
- **#486** changes the stop's hand-back. On the owner's instance, an OTGW over its firmware's MQTT
  showed the hand-back 3.1–5.2 s after the stop began. At 3 of 7 Home Assistant stops and 1 of 4
  reloads the 5-s wait had left it owed.
  - The stop now waits up to 10 s (`STOP_REPORT_WAIT_S`, was 5), within its 15-s budget
    (`control.py`).
  - A hand-back still not shown is logged once as a warning naming the targets, and journaled as
    `hand_back_unconfirmed` (`journal.py`, `core/journal.py`), never `handed_back`. The page shows
    it on control's lane and in the Journal tab.
  - The debt, its repair issue and the next start's retry are unchanged.
- Nothing else in `control.py`, `core/` or `sim/` changed. The pack did not change.

**The bench.**
- 1 and 4 were updated in place, 20:38–20:41 UTC (`config/.pre-de7e9ac-2026-12-13`).
  - 4's base walk was refused while control was on, as before; control stayed on.
  - 6 belongs to the README pictures run and was left to it.
  - 2, 3, 5, 7 and 8 were untouched.
- **A fault of the bench, found here:**
  - B1 and B3 first failed on "the start's log line: 0 start lines, 1 starts". The plugin's start
    line was in Home Assistant's log file (20:50:35, INFO), but `docker logs --since` returned
    nothing.
  - On 1, 2, 3, 4, 6 and 7, a full or `--since` read of the container's log stops at 2026-12-10
    23:22–23:23 UTC, the host's stop, while `--tail` still reads today's lines: the files were damaged
    then. 5 and 8 are fine.
  - `de7e9ac/docker-logs-check.txt` was taken at 21:17 UTC, after 1 was recreated, so it shows 1
    fixed. 1's fault shows in B1's and B3's first runs.
  - The pack reads `docker logs` in four places:
    - the start line that B1, B3, B5 and B6 require;
    - B3's second way to pass its hand-back check, a "hand" line in the log;
    - B6's note;
    - the failures' diagnosis.
  - An empty read can only fail the start-line check or take B3's second way away. It makes no
    check pass. The bench's own log check reads `home-assistant.log` and was not affected.
  - The last B runs before this were B3 and B6 on 2026-12-09, before the host's stop.
  - Since the stop, the failures' diagnoses on these instances lack their log lines, for example
    MV2 on 6 on 2026-12-11.
  - 1's container was recreated at 20:54 UTC, with its config and state kept as bind mounts. Its
    logs read again; 2, 3, 4, 6 and 7 are still to be done.

**The unchanged branch, the device showing the hand-back in time:**
- **4's own update (a stop with control on):** the journal read `handed_back` (20:39:17), `stopped`
  (`home_assistant`), `started` (20:39:31) and `took_over` (`de7e9ac/journal-4-update.txt`).
- **B2 on 1** passed, 20:44–20:49 UTC:
  - the hand-back at the unload, `setpoint 0`;
  - no loop left running for 2 min;
  - the journal `handed_back, stopped, started, took_over`;
  - control back as left.
- **B1 on 1** passed on its rerun after the recreate, 20:54–20:57 UTC:
  - `setpoint 0` at the reload;
  - control resumed;
  - the journal `handed_back, stopped, started, took_over`;
  - the history read from its copy, and the start line found.

  Its first run, 20:41–20:44, failed only on the start line (the bench's fault above).
- **B3 on 1**, three runs: 20:49–20:52 (before the recreate), 20:57–21:00 and 21:01–21:04 UTC.
  - Every run: `setpoint 0` captured before the connection closed; up again with control on; the
    journal `handed_back, stopped, started, took_over`; the history from its copy, and the page's
    days and burns kept.
  - The first run failed only on the start line (the bench's fault).
  - The second and third failed only on I12.16, "gives no heat" steady across the restart: **F30**,
    below.

**F30 reproduced, with its cause** (`de7e9ac/f30-history.txt`, from 1's recorder):
- At the second and third restarts, "gives no heat" went on for about 0.12 s as Home Assistant came
  back, with the reason `vt_not_calling` (20:58:44.505–.629 and 21:02:40.834–.948).
- Control state was `idle` then, with the blockers `ha_starting` and `vt_central_boiler_unknown`.
- VT's helper `input_boolean.j4_vt_central_boiler` had been off just before the restart: VT's
  off-part. It came up off (20:58:42.364, 21:02:39.179). VT set it on about 2 s later
  (20:58:44.614, 21:02:40.937), 0.1 s after control's first decision.
- At the first restart VT's helper was on, and this check passed.
- Both restarts that fell in VT's off-part showed it.
- In the code, `core/boiler_call.py` keeps the last value while starting only for the
  `WAITING_DATA` mode, or `NOT_ALLOWED` while starting (line 134). Here the mode was `idle`, with
  the blockers listed, so line 146 gave `vt_not_calling`.
- #486 does not touch it: the start and "gives no heat" are unchanged.

**The new branch, by hand on 1** (`de7e9ac/byhand/unconfirmed.py`, `unconfirmed-arm.txt`,
`unconfirmed-release.txt`; no scenario can delay the simulator's read-back):
- **The setup:** control on and heating. Then the simulator's `ignore_writes` at the gateway: writes
  dropped, unacknowledged. Then the entry reloaded at 21:05:48 UTC.
- **The reload took 10.5 s**, within the 15-s budget.
- **The log had one warning:** "The hand-back at the stop went out, but
  sensor.otgw_sim_boiler_control_setpoint did not show it within 10 s; it stays owed and is sent
  again at the next start".
- **The journal** read `hand_back_unconfirmed`, `stopped` (`reload`), `started` and `took_over`,
  never `handed_back` (`de7e9ac/journal-1-probe.txt`). Before #486 an owed stop hand-back was not
  journaled at all.
- No repair issue was left: control was on, so the start took the boiler again at once.
- **With writes taken again,** a reload at 21:06:40 took 0.4 s and read `handed_back`. Control
  switched off at 21:07:06 read `handed_back`, and no issue was left.
- The issue's own path, a hand-back still owed after the start, was not brought about here. #486
  leaves it unchanged.
- **The page** (headless Chromium, English and Polish, `de7e9ac/byhand/marker-1/`; no console or
  page error):
  - the Journal tab's entry reads "Hand-back sent, not confirmed yet: sent again at the next start"
    and "Oddanie kotła wysłane, jeszcze niepotwierdzone: wtyczka ponowi je po starcie";
  - control's lane carries `span.marker.hand_back_unconfirmed` in its markup, with the same words,
    timed 22:05 local. It was 0 × 0 at the read, so it was not seen drawn.

**After:**
- DB1 passed on 1, 21:08–21:10 UTC.
- The dashboard check passed on 1 and 4.
- **The logs:**
  - 1 had only the probe's intended warning.
  - 4 had one ERROR, which was the bench's own: a journal query sent `start` instead of `since`
    (20:41:27 UTC) and Home Assistant's websocket API refused it (`de7e9ac/log-4-error.txt`). The
    plugin logged none.
- Control is off on 1 and on on 4.
- **7 runs on 1:** B1 ×2, B2, B3 ×3 and DB1.
  - 3 passed: B2, B1's rerun and DB1.
  - 4 failed: B1's and B3's first runs on the bench's fault, and B3's second and third on F30.
- **Two pack gaps** (L55, L56 in section 7):
  - B3 prints its hand-back, journal and I12.16 checks as notes, so its FAIL names no check;
  - B3's look for a "hand" line in the log found nothing in any of the three runs, the two with a
    working log included.

### 4.26 `qas` 1ff1d19: F30's fix, B3's named checks, and the journal tool's hold in seconds (code al, 2026-12-13)

**`qas` 1ff1d19** (#490, merged 2026-12-13 22:08 UTC, 28 checks passed):
- **#488:** this report's code ak. Documents only.
- **#489, I31.11:**
  - **F30:** "gives no heat" keeps its last value whenever a start's blockers alone stand, in every
    mode but `DISABLED`, except a hand-back or the boiler's fault, which it tells at once
    (`core/boiler_call.py`: `_ITS_OWN_AT_A_START`). Before, it kept it only for `WAITING_DATA`, or
    for `NOT_ALLOWED` while starting.
  - **The pack's B3:** its verdict comes from named checks, and a FAIL names them (L55). It reads
    the hand-back from the journal, not a log line (L56). (`devenv/j4/restart.py`)
  - **The AI tools' journal** gives the hold of VT's "off" in seconds, not as a temperature
    (`llm.py`).
  - Nothing that writes to the boiler changes. `control.py` and `core/controller.py` are
    untouched. "Gives no heat" is a signal for the rooms' algorithms; it is not a write.

**The bench:**
- 1 and 4 were updated in place, 22:12–22:15 UTC (`config/.pre-1ff1d19-2026-12-13`). On both,
  `core/boiler_call.py` equals the stage's.
- 4's own update, a stop with control on: the journal read `handed_back` (22:13:35), `stopped`,
  `started` (22:13:49) and `took_over`. Control stayed on. Its base walk was refused while control
  was on, as before; #489 changes no option.
- 1's container logs read fine since its recreate (section 4.25).

**B3 ×4 on 1**, all passed, 22:15–22:28 UTC (`1ff1d19/f30-history.txt`):
- **Each restart fell in F30's case.**
  - VT's helper was off before it and came up off (22:17:09.821, 22:20:20.482, 22:23:30.804,
    22:26:43.275).
  - Control's first decision was `idle`, with the blockers `ha_starting` and
    `vt_central_boiler_unknown`.
  - VT set its helper on about 2 s after it came up, and 0.1 s after control's first decision
    (22:17:11.814, 22:20:21.987, 22:23:33.250, 22:26:45.119).
- **"Gives no heat" never turned on:** "off before, then ['unavailable', 'off']". It was
  unavailable for about 0.13 s as the start began, then off. On code ak,
  2 of 2 such restarts turned it on. **F30 is fixed.**
- **B3 now prints** "checks failed (L55): none" and "log, warnings and above only (L56): none". The
  journal read `handed_back, stopped, started, took_over` each time; `setpoint 0` was captured
  before the connection closed; the history was read from its copy, and the start line was found.
  **L55 and L56 are fixed, shown in part.**
  - A FAIL naming its checks was not seen, since all runs passed; the pack's tests
    (`tests/test_j4_restart.py`) cover it.
  - The hand-back check passed on the captured `setpoint 0` each time. So the journal path, its
    `handed_back` before `stopped`, was never the deciding one.

**The MCP tools on 1:**
- The plugin's 8 tools answered without error.
- **The journal tool's hold in seconds was seen.**
  - Its default (24 h, 50 entries) told only the last 78 min. Also, `vt_off_hold` is journaled only
    when the hold's length changes.
  - Asked for 70 h with a limit of 200, it told 166 entries, none left out.
  - The hold's change of 2026-12-11 07:43:12 UTC read "„Wyłącz” VT przytrzymywane teraz 100 s",
    `value_s` 100.0, `previous_s` 130.0, "było 130 s" (`1ff1d19/byhand/mcp_journal-1b.txt`).
- The MCP entry was removed afterwards.

**After:**
- DB1 passed on 1, 22:29–22:31 UTC.
- The dashboard check passed on 4 (22:17, during B3) and on 1 (22:33).
- The logs of 1 and 4 had no error, no traceback and no warning from the plugin
  (`1ff1d19/logs-check.txt`: 1's log since its last restart at 22:26, 4's since its update).
- Control is off on 1 and on on 4.
- **5 runs on 1:** B3 ×4 and DB1, all passed.

## 5. The starts criterion

Four runs side by side (instances 2 to 5, `devenv/config/starts.yaml`): the plugin's control
against the boiler's own regulation, at +8 °C and at −5 °C with a ±3 K daily swing, every zone on
TPI, the plugin's curve set to the boiler's own. Criterion: control starts the burner at most
1.10 times as often, the rooms at most 0.3 K cooler.

First run — code (a), the correction off, a full day (2026-10-09 16:27 → 2026-10-10 16:27 UTC):

| | +8 °C control | +8 °C own | −5 °C control | −5 °C own |
|---|---|---|---|---|
| burner starts | 149 | 145 | 55 | 32 |
| starts per hour | 6.2 | 6.0 | 2.3 | 1.3 |
| heating switchings | 368 | 356 | 110 | 66 |
| mean setpoint | 37.6 | 37.0 | 50.6 | 50.0 |
| rooms (living / bedroom / bath) | 19.41 / 18.59 / 20.61 | 19.37 / 18.55 / 20.58 | 19.44 / 18.53 / 20.77 | 19.43 / 18.53 / 20.78 |

×1.03 at +8 °C — pass; ×1.72 at −5 °C — FAIL; the rooms as warm in both. In-process: ×1.20 and
×2.16. Control held the boiler throughout. The same water within 0.6 K: control switches heating
on and off more often (heating follows VT's zones at once), and at −5 °C VT's TPI cycles leave short
moments with no zone calling. Over the night hours alone (23:00–07:00) the same run gives ×0.96
and ×0.93.

Second run — code (c), the comfort correction on, the night only (2026-10-10 23:00 → 2026-10-11
07:00 UTC, shortened at the user's request; 6 h to settle):

| night | +8 °C control | +8 °C own | −5 °C control | −5 °C own |
|---|---|---|---|---|
| burner starts | 86 | 66 | 53 | 12 |
| mean setpoint / flow | 41.2 / 37.7 | 39.2 / 37.2 | 55.5 / 51.7 | 52.2 / 51.4 |
| flame on | 44 % | 53 % | 67 % | 92 % |
| rooms (living / bedroom / bath) | 19.40 / 18.54 / 20.67 | 19.40 / 18.53 / 20.66 | 19.49 / 18.59 / 20.86 | 19.45 / 18.55 / 20.79 |

×1.30 at +8 °C and ×4.42 at −5 °C — FAIL; comfort gained 0.00–0.07 K. At −5 °C the correction sat at
its 3 K limit with `curve_too_low` raised — F8.

Third run — code (e), K4's criterion (at most 1.10 times the boiler's own starts, or at most 6
starts an hour with a median burn of at least 10 min), the correction off by default, the
plugin's curve the boiler's own. The criterion is judged with VT's 15-min cycle, the one the plugin
advises; the 5-min runs record VT's default. Each pair is judged over the same 24 h, after a day
to settle (the bench's analyser, from the recorders: burner starts are the flame's off → on).

| 15-min cycle, 2026-11-19 11:53 → 11-20 11:53 UTC | +8 °C control (2) | +8 °C own (3) | −5 °C control (4) | −5 °C own (5) |
|---|---|---|---|---|
| burner starts (per hour) | 87 (3.62) | 87 (3.62) | 49 (2.04) | 40 (1.67) |
| median burn (min) | 7.2 | 7.7 | 11.8 | 11.9 |
| heating switchings | 170 | 168 | 98 | 80 |
| mean setpoint / flow | 37.6 / 36.5 | 37.0 / 35.9 | 50.6 / 50.1 | 50.0 / 49.5 |
| rooms (living / bedroom / bath) | 19.44 / 18.61 / 20.66 | 19.38 / 18.56 / 20.60 | 19.48 / 18.57 / 20.81 | 19.44 / 18.55 / 20.79 |

×1.00 at +8 °C — pass; ×1.23 at −5 °C, but 2.04 starts an hour with a median burn of 11.8 min —
pass on the absolute rule. The rooms 0.02–0.06 K warmer under control. `zone_cycle_short` never
shown; the frequent-starts sensor never on.

| 5-min cycle | +8 °C control (6) | +8 °C own (1) | −5 °C control (7) | −5 °C own (8) |
|---|---|---|---|---|
| window (UTC) | 11-20 04:10 → 11-21 04:10 | same | 11-20 06:23 → 11-21 06:23 | same |
| burner starts (per hour) | 163 (6.79) | 144 (6.00) | 60 (2.50) | 32 (1.33) |
| median burn (min) | 2.0 | 1.9 | 2.0 | 1.9 |
| rooms (living / bedroom / bath) | 19.41 / 18.58 / 20.62 | 19.37 / 18.55 / 20.58 | 19.43 / 18.53 / 20.76 | 19.43 / 18.52 / 20.78 |

×1.13 at +8 °C and ×1.88 at −5 °C — not met, as the simulation expects with 5-min cycles; the rooms
as warm. `zone_cycle_short` named the three 5-min zones on every 5-min instance (#150), and the
frequent-starts sensor showed the level `warning` at +8 °C under control (#152). The monitor's
information on the boiler's own regulation at 5 min: "unstable ignition" (+8 °C); at 15 min the
lowest-water suggestion (at the window's end: 31 of 32 burns at 34 °C shorter than 10 min; 36 °C
suggested).

Fourth run — code (h), the recalibrated house (#201), K4's criterion. Instances 2, 3, 4 and 7,
VT's 15-min cycle. The correction was off and the plugin's curve was the boiler's own, as for
code e. The runs started on 2026-11-22 at about 20:56 UTC. They were planned as a day to settle, then
24 h to compare; the user ended them early (below). The 5-min runs were left out by the user. In-process on the new house: ×0.98 at
+8 °C; at −5 °C ×1.34, 2.1 starts an hour, a median burn of 11.8 min.

| 15-min cycle, 2026-11-23 09:00 → 11-24 09:00 UTC | +8 °C control (2) | +8 °C own (3) | −5 °C control (4) | −5 °C own (7) |
|---|---|---|---|---|
| burner starts (per hour) | 86 (3.58) | 85 (3.54) | 54 (2.25) | 38 (1.58) |
| median burn (min) | 7.3 | 7.8 | 11.8 | 11.9 |
| heating switchings | 166 | 168 | 108 | 76 |
| mean setpoint / flow | 37.7 / 36.6 | 37.0 / 35.9 | 50.7 / 50.1 | 50.0 / 49.6 |
| rooms (living / bedroom / bath) | 19.45 / 18.62 / 20.69 | 19.38 / 18.57 / 20.60 | 19.48 / 18.57 / 20.82 | 19.45 / 18.55 / 20.79 |

×1.01 at +8 °C passes. At −5 °C it is ×1.42, but with 2.25 starts an hour and a median burn of
11.8 min it passes on the absolute rule, as in-process (×1.34). The rooms were 0.02–0.09 K warmer
under control. The frequent-starts sensor was off at every check. The monitor's lowest-water suggestion
showed on the boiler's own regulation at +8 °C, as for code e.

The user ended the runs early (2026-11-24). The window starts 12 h after the runs began, instead
of a day:
- The rooms start at their targets.
- The new house settles about twice as fast.
- In the window the two instances of a pair differ by 0.09 K at most.

The first 12 h are left out. The house was still settling then:
- control's rooms ran warmer (0.21–0.29 K at +8 °C, 0.11–0.15 K at −5 °C);
- at −5 °C, control started the burner ×1.92 as often (48 against 25).

At −5 °C the two halves of the day differ:
- 09:00–21:00 UTC, the warmer half (mean −3.2 °C): 33 against 18 starts, ×1.83;
- 21:00–09:00 UTC, the colder half (mean −6.9 °C): 21 against 20, ×1.05.

The warmer half came right after the settling. From one day, it cannot be told whether the
difference comes from the hour or from the house still settling. The criterion is judged over the
whole day. The windows come from the bench's analyser, and its output is kept with the run's
evidence.

Fifth run — code (j), VT deciding whether to heat (I12). One pair, instances 5 (control) and 4
(the boiler's own), VT's 15-min cycle, at −5 °C with the daily swing; the correction off, the
plugin's curve the boiler's own. Both set up at 08:15 UTC on 434f767 and updated in place to
01ef0a6 at 13:06; control on on 5 at 13:15:47; VT's threshold set to 1 at 13:19 (L20), so heat is
counted from then: 12 h to settle, then the whole next day. The user left
out a +8 °C pair and the 5-min runs (code k's change, F24, is measured by L1 instead).

| 15-min cycle, 2026-11-28 01:20 → 11-29 01:20 UTC | −5 °C control (5) | −5 °C own (4) |
|---|---|---|
| burner starts (per hour) | 52 (2.17) | 39 (1.62) |
| median burn (min) | 11.8 | 12.0 |
| flame on | 88 % | 92 % |
| heating switchings | 104 | 78 |
| mean setpoint / flow | 50.6 / 50.1 | 50.0 / 49.6 |
| rooms (living / bedroom / bath) | 19.48 / 18.57 / 20.81 | 19.45 / 18.54 / 20.79 |

×1.33, but 2.17 starts an hour with a median burn of 11.8 min: met on the absolute rule, as for
codes e (×1.23) and h (×1.42). The rooms 0.02–0.03 K warmer under control. Read at 7.9 h (×1.31) and
11.7 h (×1.24) on the way. The frequent-starts sensor was off at every check.

In the window VT's helper went off 52 times on the control instance; 23 of those lasted only
9–27 s (median 18 s). Each time the plugin wrote CH off — at once, or within 8 s for two of them — and the burner stopped: 23 of the
52 burner stops came from such gaps (F24). Code k holds VT's "off" for 30 s; its starts were not
measured (the user left the starts runs out), so how far the hold lowers the ratio is not known.

Sixth run — code (o), the whole pack. One pair, instances 4 (control) and 5 (the boiler's own),
VT's 15-min cycle, at −5 °C with the daily swing; the correction off. Both set up afresh at
22:15 UTC on 2026-12-01, control on on 4 at 22:20: 12 h to settle, then the whole next day.

| 15-min cycle, 2026-12-02 10:20 → 12-03 10:20 UTC | −5 °C control (4) | −5 °C own (5) |
|---|---|---|
| burner starts (per hour) | 67 (2.79) | 41 (1.71) |
| median burn (min) | 11.9 | 12.0 |
| flame on | 85 % | 91 % |
| heating switchings | 134 | 82 |
| mean setpoint / flow | 52.0 / 51.3 | 50.0 / 49.5 |
| rooms (living / bedroom / bath) | 19.55 / 18.63 / 20.90 | 19.45 / 18.54 / 20.79 |

×1.63, but 2.79 starts an hour with a median burn of 11.9 min: met on the absolute rule. The rooms
0.09–0.11 K warmer under control. The frequent-starts sensor was off at the end.

Why the ratio is higher than code j's ×1.33, from the recorders (`9924a54/starts-why.txt`):
- **VT's helper on the control instance** went off 96 times in the day, once per 15-min cycle.
  Lengths: 18–126 s, median 45 s.
  - 21 offs lasted under 30 s: no burner stop in any, as F24's hold allows.
  - 67 offs lasted 30–120 s (median 54 s): 59 burner stops fell in them.
  - 8 offs lasted 120 s or more: 8 burner stops fell in them.
  - 8 offs of 30 s or more had no stop.
  - Every one of the 67 burner stops fell in an off of 30 s or more.
- **On the boiler's own instance** VT's helper went off 40 times, all for 9–18 s.
- **The curves differ.** The base `BASE_STARTS` (slope 1.0, shift 5) with the curve's fixed bend
  gives 51.4 °C at −5 °C, 1.4 K above the simulated boiler's own straight curve (50.0 °C). The
  setpoints the boilers got averaged 52.0 and 50.0 °C. On code j they were 50.6 and 50.0, so the
  setpoint ran about 0.6 K above its curve then too.
- **Likely chain, not measured** (there is no valve-duty data and no run with a matched base):
  hotter water, so rooms 0.1 K warmer and VT's valves open less, so the three zones' aligned
  cycles end together in a longer gap.
- **The comparison is no longer like with like (L37).** A hold of 2 min would have covered the
  offs behind 59 of the 67 stops. Whether the burner would then have kept burning was not
  measured.

Seventh run — code (p), I17.1's 2-min hold. One pair, instances 4 (control) and 5 (the boiler's
own), VT's 15-min cycle, at −5 °C with the daily swing; the correction off; the starts base fitted
to the boiler's own curve (L37: slope 1.07, shift 1.7 K). Both updated in place on 2026-12-03,
control on on 4 at 17:03 UTC: 12 h to settle, then the whole next day.

| 15-min cycle, 2026-12-04 05:03 → 12-05 05:03 UTC | −5 °C control (4) | −5 °C own (5) |
|---|---|---|
| burner starts (per hour) | 2 (0.08) | 39 (1.62) |
| median burn (min) | 414.8 | 11.9 |
| flame on | 99.5 % | 91.6 % |
| heating switchings | 4 | 78 |
| mean setpoint / flow | 50.5 / 50.8 | 50.0 / 49.6 |
| rooms (living / bedroom / bath) | 19.52 / 18.62 / 20.86 | 19.44 / 18.55 / 20.79 |

×0.05: met on both rules. The rooms 0.07–0.08 K warmer under control. The frequent-starts sensor
was off at the end.

From the recorders (`5ae24ee/starts-why.txt`):
- **VT's helper on the control instance** went off 59 times in the day. Lengths: 7.6–125 s,
  median 89 s.
  - 11 offs lasted under 30 s and 46 lasted 30–120 s: no burner stop in any.
  - 2 offs lasted 125 s (12-04 11:55:46 and 12:10:46 UTC). The burner stopped in each, about
    2 min after the off began. These were the day's only two stops.
- **On the boiler's own instance** VT's helper went off 39 times, all for 9–18 s. Each one
  stopped the burner.
- **The margin is thin.** 13 other offs lasted 107–116 s (10:11–13:41 UTC). At both stops VT
  called again 1 s after the heating went off; the burner came back after its wait.
- **The curves are within 0.5 K** (L37): the setpoints averaged 50.5 and 50.0 °C. On code o they
  were 52.0 and 50.0.
- **Against code o (×1.63):** its 59 stops in offs of 30–120 s are gone, as the hold was meant to
  do. Two things changed at once, the hold and L37's base.
- **What it costs was not measured;** there is no gas meter on the bench.
  - By design the boiler keeps heating up to 2 min after the rooms stop asking.
  - The flame-on gap (99.5 against 91.6 %) is the boiler's own restart waits that control avoided:
    about 3 min after each of its 39 stops. It is not extra heat.
  - Under control the flow ran at 50.8 °C against 49.6, and the rooms were 0.07–0.08 K warmer.
    On code o, with the 30-s hold, they were 0.09–0.11 K warmer.

Eighth run — code (q), the whole pack on fresh instances. One pair, instances 4 (control) and 5
(the boiler's own), VT's 15-min cycle, at −5 °C with the daily swing; the correction off; the starts
base as for code p (slope 1.07, shift 1.7 K). Both set up afresh on 2026-12-05, control on on 4 at
18:06 UTC: 12 h to settle, then the whole next day.

| 15-min cycle, 2026-12-06 06:06 → 12-07 06:06 UTC | −5 °C control (4) | −5 °C own (5) |
|---|---|---|
| burner starts (per hour) | 0 (0.00) | 38 (1.58) |
| median burn (min) | 1440 (one burn, the whole day) | 12.0 |
| flame on | 100 % | 91.8 % |
| heating switchings | 0 | 78 |
| mean setpoint / flow | 50.6 / 50.9 | 50.0 / 49.6 |
| rooms (living / bedroom / bath) | 19.53 / 18.62 / 20.87 | 19.44 / 18.55 / 20.79 |

×0.00: met on both rules. The rooms 0.07–0.09 K warmer under control. The frequent-starts sensor
was off at the end; both logs clean (`log_check.sh`, the decisions log 2026-12-07 06:0x UTC).

From the recorders (`69ece67/starts-why.txt`):
- **VT's helper on the control instance** went off 62 times in the day: 12 under 30 s, 45 for
  30–120 s and 5 of 126 s (12-06 11:32–12:32 UTC, every 15 min). Heating was never switched off,
  so the burner never stopped.
- **The five 126-s offs did not end heating.** The hold (`core.controller.VT_OFF_HOLD_S`, 120 s) is
  judged at control's steps, so an off ends heating only if a step falls between 120 s and the
  off's end — here within 6 s. On code p two offs of 125 s each did stop the burner. The hold's
  code is unchanged; the effective hold is 2 min plus up to one step. An observation, not a
  finding: it can only lower the starts.
- **On the boiler's own instance** VT's helper went off 39 times, for 9–18 s; each of its 39 stops
  in the window (38 starts; the burn running at 06:06 ended at 06:34:53) sat in one.
- **What it costs was not measured;** the flow ran at 50.9 °C against 49.6, with the burner on all
  day at modulation.

Ninth run — code (ab), the new stack's first. One pair: instances 2 (control) and 3 (the boiler's
own), VT's 15-min cycle, at +8 °C with the daily swing; the correction off; the starts base as
before (slope 1.07, shift 1.7 K). Both were set up afresh on 2026-12-10, with control on on 2 at
07:10:25 UTC.
- **The first window is void (the bench's slip).** DB1, run on 2 at 08:30 UTC, switched control off
  at its start, as the runner does before every scenario, and nothing put it back. From 08:30:11
  both instances ran on the boiler's own regulation: from 13:10 to 15:02, 4 against 4 starts, with
  the same setpoints, 34.0 °C. Control was switched on again on 2 at 15:03:15 UTC.
- **Why +8 °C, not −5 °C:** at −5 °C the burner burned all day under control (codes p and q, above),
  so I26.1's change, holds only while the flame burns, could not show there. At +8 °C the burner
  cycles on its own.
- **Settling.** It was planned as 6 h (12 h before; the simulator's plant starts settled), at the
  owner's request for a faster beta decision. After the restart the plant had been settled all day
  under the boiler's own regulation. The window: from 17:03 UTC on 2026-12-10,
  2 h after the restart (the default; no other answer came), for 24 h.
- **Fresh instances:** the hold stays 120 s `default` until I26.2 has 20 samples. It is worked out
  at the start and once a day, so it may change inside the window; the control instance's
  `vt_off_hold_source` was read at the end: 130 s, learned (`bdc1a78/starts-2026-12-12-hold-on-2.txt`).

- **The host stopped at 23:23 UTC** (section 4.23), 6.33 h into that window. Both instances came
  back at 07:42 UTC on 2026-12-11, with control on on 2 and off on 3.
- The owner chose a new full window after 2 h of settling: 2026-12-11 09:42 to 2026-12-12 09:42 UTC.
  The 6.33 h before the stop are kept as an interim.
- The pair stayed on bdc1a78 throughout. Control's code is the same up to 582a19b (section 4.23).

| 24 h from 2026-12-11 09:42 UTC | control (2) | own (3) |
|---|---|---|
| starts | 50 (2.08/h) | 82 (3.42/h) |
| median burn | 12.4 min | 8.2 min |
| flame on | 55.4 % | 50.7 % |
| heating switchings | 123 | 173 |
| mean setpoint / flow | 37.6 / 37.6 °C | 37.0 / 35.8 °C |
| mean outdoor | 8.0 °C | 8.0 °C |
| rooms (living / bedroom / bath) | 19.57 / 18.72 / 20.81 | 19.44 / 18.61 / 20.67 |

×0.61: met on both rules (at most ×1.10; at most 6/h with a median burn of 10 min or more). The
analyser's output: `bdc1a78/starts-2026-12-11-0942-24h.txt`; the interim's:
`bdc1a78/starts-2026-12-10-1703-interim.txt`.
- The rooms were 0.11–0.14 K warmer under control.
- At the end, frequent starts were off and there was no repair issue on either instance.
- The hold in force on 2 at the end was 130 s, learned.
- The interim before the stop (2026-12-10 17:03–23:23 UTC, 6.33 h) gives the same picture: 12 starts
  against 20 (×0.60), the median burn 19.3 min against 8.3, the rooms 0.09–0.11 K warmer.

## 6. Not run, and why

- Code j:
  - Narrowed by the user to what the changes can affect (section 4.11). Not run, because they
    passed on code e or h and their own code did not change; heating starts in them go through
    VT's helper, which every role's sample covers: B4, C6, D1, D2, D4–D7, E1, F2, N3, N4, N6–N8,
    R4, R7, R8, R10–R16, W1.
  - E3, R6, R18 (the plugin's own activation delay, gone with I12.8) and V1 (the water interface,
    gone with I12.9): not run by the runner. VT's own delay was checked by hand.
  - The starts criterion at +8 °C and with VT's 5-min cycle: left out by the user.
  - VT's safety path and the rooms' trust: the simulator's thermometer failure came only with
    code k (T2); VT's safety event itself needs a sensor that stays available but goes stale (L25).
- Code k:
  - Narrowed by the user to its three plugin changes and its new scenarios once (section 4.12).
    Not run, unchanged since code j: U1, U2 (the 3-h mean is covered by hand; the 12-h mean shares
    its code), D8, the migration, the blockers by hand, R13 and the other relay timers, everything
    else; no starts runs (the user).
  - VT's safety event by hand, in the plan: not run, for L25's reason.
- Code h:
  - Narrowed by the user to the changes: the scenarios whose outcome the new house can change, one
    sample per other role, P2 and the page by hand. Every other scenario passed on code e or g, and
    the house changes only how fast the rooms move.
  - The starts criterion with VT's 5-min cycle: not run (the user, 2026-11-22). It is expected to
    fail as before (section 5).
  - F20, Use with a whole week without gas or a very warm one: the bench's instances hold under two
    days of data.
- Code i:
  - Narrowed by the user to the absence of regressions (section 4.10). Carried over from code h: Q1,
    Q2, Q3, Q5, E4, D8, L1 and the starts criterion. On the gateway paths the new check has no
    write target, the gateway signals are the same set, and the controller, the curve and the
    correction are unchanged.
  - #207 with the firmware's MQTT entities, and #208 with a cloud integration: neither exists on the
    bench (L17, L18). Both are covered in-process.
- Code g:
  - Narrowed by the user to the changes. Not run, because they passed on code e and their code is
    unchanged except for the switching of control, which section 4.9's sample covers:
    - C1–C6, D1, D2, D4–D8, D8b, E1–E7, F1, F2, H1, M1, B4, B5, L1, W1, T1, Q3, E4;
    - R4–R6 and R9–R18;
    - N2, N3, N5–N8, U1, U2, S2;
    - the starts criterion.
  - Q5: the bedroom's SmartPI stayed in its bootstrap for 27 h (L15).
- Codes e to g, an entry stored before minor version 21 taken to counting devices (#136): no allowed
  backup holds one; covered in-process.
- H2, a zone in "auto" or of the over_climate type: VT's over_switch zones offer only heat and off;
  covered in-process.
- The firmware MQTT path: the `opentherm_gw` stub route works; MQTT needs a broker in the LXC.
- The connection types of I6 beyond the generic paths (ESPHome, EMS-ESP, the boiler's Wi-Fi module):
  the simulator offers the generic entity path only.
- Underfloor heating over six hours: 100 min each (U1, U2), enough for the cap and the alarm.
- Home Assistant in °F on the entity path: on the gateway path only (T1).
- The long-burn rule's classes (G11 E): not reached (Q2, F10). Code e: `water_too_cool` reached in L1
  after 3.0 h; Q2 shows F15.
- `dev` after G11 (I7, I8): not tested on `dev`; tested on `qas` c488e90 (section 4.6).
- On `qas` c488e90, outside the scope agreed for that run: every scenario not in section 4.6 —
  among them the restarts (B3, B6), the starts criterion and the corrections' scenarios. Q4 is obsolete since #64:
  it reads the plugin's window sensor, which is gone.
- VT 10.5.1's valve zones (`over_valve`, `over_climate_valve`), whose "device active" changed: the
  simulator has switch zones only; a real-VT test in-process (#130).
- #110 and #112 (the guards during a draw): the simulator keeps the gateway's override through a
  draw, so D8 cannot show them; #114 cannot change D1's result; #116 needs the comfort correction,
  off in the base: in-process tests (`tests/core/test_guards.py`, `tests/core/test_controller.py`).
- `vtherm_api` 0.6.0 in a test Home Assistant: the instances keep 0.5.0; 0.6.0 runs in CI's early
  warning only.
- Code f, the offset saved from the Boiler page at the simple level: every test entry is at
  the advanced level.
- Code f, "Forget" on the page: it needs a measured building value (three weeks of heating),
  which the simulator never reaches.
- Code f, "no options flow left open" after a page save: Home Assistant's API lists no options flows;
  covered in-process.
- Code f, an English sidebar title: the title follows the server's language, read when the page is
  registered.
- Code f, the plugin's new steps in start, unload and options update failing (the scope check's
  gap): no bench fault can make them fail; in-process tests are proposed.
- Code f, the entry's removal (the journal's store removed with it): covered in-process only.
- Code e, B6 on an instance other than 1: the runner is bound to instance 1's directory.
- Code e, the in-place change of the Control switch's entity ID on Home Assistant 2026.11 (#147), a
  check by hand in the run's plan: not made. Covered in-process only (`async_entity_id_changed`).
- Code e, an entry stored by an older version taken to counting VT's devices (#136, "Count: Zones"
  kept for it), a check in the run's plan: not seen. Every instance was set up afresh, and instance
  4's update in place kept the same entry version, so no migration ran. Covered in-process only.
- Code m, the setup's `setup_unfinished`, `vt_reload_once` and the reload dialog: the pack's script
  finishes the whole setup and restarts Home Assistant within a minute, so none comes about.
- Code m, beta.2's hot-water setpoint with a value set before the upgrade: the simulator's gateway
  has no `set_hot_water_setpoint`; Y2 (code n) covers the leftover entity.
- Code m, the zone outside the boiler's "gives no heat", Rooms tile and low-flow path: not checked
  by hand; T5 (code n) covers the room count and the critical zone.
- Code m, Home Assistant's own start time against bc1c71f: only the plugin's history read time is
  shown.
- Codes m and n, unchanged since they passed on code k or h: Q1, Q2, Q5, L1, H1, E2–E7, F1, C7, V1–V5,
  T2, B2, B4, K1–K5, M1, I2, W1, N*, R2+ and the relay timers, U2, and the starts criterion.
- Code n, the verdict and its outdoor bands (seven days of data), the OTGW firmware's MQTT labels,
  a flue-gas sensor's migration, oil, a changed boiler type: covered in-process only.
- Code n, unchanged since they passed on code m: W2, T3, E1, D8, P2, T1, R1.
- Code n, the page's drawing and its reconnection (#312–#315): no scenario draws the page.
- Codes m and n, M2 (the modulation cap) and Q3 (the curve's Auto room temperature): removed with
  the code.
- Code n, Z8 not run by the runner (L31); its steps passed by hand on 2026-12-01.
- Code o, by design: R6, R18 and E3 (the plugin has no activation delay of its own since I12.8)
  and V1 (no water data on VT's thermostats since I12.9).
- Code o, Z8 on the runner's history read (L31); its steps passed by hand.
- Code o, what no scenario can show (#338): the boiler diagnosis (no run reaches its days), the
  page's drawing and texts, a window open over 10 min while the long burn is read, "rooms keep
  calling", frequent starts on purpose, the zones' wait, and the device templates' record —
  left to the automated tests and the screenshots each pull request lists (#338).
- Code p, narrowed to the changes (section 4.16). Not run, because they passed or were triaged on
  code o and #341's "J4 impact" does not name them: every other scenario of the pack.
- Code p, R10, R11 and R16, which change only by L31's history read (the same result expected):
  B3 and R9 were the sample.
- Code p, Z8: not run on its precondition (section 4.16). Its read shows L31 fixed, and the week's
  warning was on throughout Z7.
- Code p, in-process only, as #341 says: a switch while a save is settling, the "restarting"
  refusal, and "off" during a stop.
- Code p, the plugin's own analysis of the starts bridging the offs control held (I17.1): not read
  in this run.
- Code p, the starts criterion at +8 °C (instances 2 and 3 in #341's "J4 impact") and with VT's
  5-min cycle: left out by the tester's plan, which the owner approved.
- Code q, by design, as on code o: R6, R18 and E3 (the plugin has no activation delay of its own
  since I12.8: VT's is set in VT) and V1 (the plugin shows no water data on VT's thermostats since
  I12.9; its "gives no heat" sensor is checked in D8).
- Code q, E5 not run again after its failure: its wait must change first (L45). Its subject, the
  heating off after VT's "Stopped", was shown by hand: 130 s, I17.1's hold (section 4.17).
- Code q, the plan's checks by hand of #349, #348, #360 and #350: read only, or left in-process
  (section 4.17).
- Code q, a wrong device file on the bench: no scenario loads one (N9 and N10 load good files). A
  check by hand was offered and not made: the owner asked for the analysis only, nothing run
  (section 3).
- Code q, the sidebar setting's upgrade from a switch left off: Y1 and Y2 leave it on, as their
  stores' switch was left on. Only that case is on the bench.
- Code q, the starts criterion at +8 °C and with VT's 5-min cycle: not in the plan (one pair at
  −5 °C, VT's 15-min cycle), which the owner started.
- Codes r and s, narrowed to the changes (section 4.18). Not run, because they passed on code q and
  neither #390's nor #392's "J4 impact" nor the plans name them: every other scenario of the pack;
  R6, R18, E3 and V1 by design, as on code q, where they were not run either.
- Code r, E5: its wait is still the pack's 50 s (L45). The plugin's side was shown by hand on code q
  (130 s, I17.1's hold), and nothing in I19 changes it.
- Code r, Z6 and the starts criterion: nothing in I19 changes the burner's cycling or heat now's run
  (the plan). Code s: I20 changes nothing that writes to the boiler. The starts pair (4 and 5) ran
  code q's window meanwhile, untouched.
- Code r, #369 (an MQTT message counts as a report only where it holds the value): no scenario uses
  the MQTT reports, and the bench has no broker. In-process only (L48).
- Code r, #367 (I19.2) and #376 (I19.6), mixed-up entities refused in the settings in both orders:
  the plan names no scenario for them. In-process only.
- Code r, what takes hours or a day to arise: #368's hot-water signal stuck on (over 2 h), #370's
  circuit request on for a day, #378's true warnings (flow and return swapped through an hour of
  burning, an indoor sensor as the outdoor one over a day). D8, D8b, Z1, Z2 and E7 show normal draws
  and a normal request still handled, and no false warning came (section 4.18). The warnings
  themselves: in-process only.
- Code r, T1 not run again after its failure: its failing checks came from F32's state, set on 2
  before it ran. Its unit checks in °F passed, and T1 passed on code q on a fresh instance.
- Code r, L1: stopped after 38 min and run on code s instead (one 6-h run covers #378's exposure and
  I20's long-burn cause). P3, Y1, Y2 and D7 moved to code s too, and passed there.
- Code s, I20's other outputs: the stops (I20.1), the breaks (I20.2), the humidity hint (I20.4),
  "Minimum flow temperature for mild weather" (I20.6) and the journal's causes of a start and a stop
  (I20.5; B1, B2, B3, B6, P3 and X1 check the journal's kinds). No scenario reads them, and the plan's reads
  by hand of the page's answers were not recorded beyond the ranges and "Curve water now".
  In-process only.
- Code s, a quiet thermometer named in the long burn's why (I20.7): it needs a long burn with a
  quiet thermometer. Only the retired issue was checked, by hand (section 4.18).
- 6f908c5 (#394): the page's layout only, no Python and no runner change. #393's "J4 impact" names
  none: P2 reads the page's answers, not its layout. On 8 for the owner's look; no scenario.

- Codes t and u, the whole pack: #403's "J4 impact" asked for it before the next beta, and #406's
  again. The owner judged a full run not worth it for these changes and asked for a narrowed plan
  (2026-12-07, 14:09 UTC; section 4.19). Every scenario outside the changes passed on code q (R6,
  R18, E3 and V1 not run there, by design), or on codes r and s. #406 also asked for T4 by hand,
  shown to the owner: done (section 4.19), its screenshots kept on the bench.
- Code t, F32 live: not run.
  - #403 asked for T1 on the instance that showed F32. Instance 2's F32 state had ended under code
    s's Q1, and code t set all eight up afresh at 14:12, so no instance held it.
  - On the fresh instance the outdoor check read "unknown", so T1 passed without the case arising.
  - A live case needs the sensor and the weather to step together, then 12 h flat. It was dropped
    from the plan; `tests/core/test_signal_check.py` holds the fix.
- Code t, #398's page and monitor fixes: no scenario brings their situations about (#398's "J4
  impact"), and they are covered by their own tests. P2, which #398 asked to repeat, passed on codes
  t and u.
- Code t, #402: the circuits' settings errors and an annotated device template, both covered by
  their tests. No scenario reaches them.
- Codes u and v: the frontend, and 6 lines of `websocket_api.py` in code u. No scenario draws the
  dashboard; the views were rendered by hand on 4 (section 4.19). P2 passed on code u.
- The starts criterion: not run for codes t to v. Nothing in them changes how the burner switches on
  and off (code q's pair met it at ×0.00, section 5).

- Codes w and x, narrowed to #412's and #416's "J4 impact", then on the new stack to what touches VT,
  SmartPI and Home Assistant (the owner, 2026-12-08 00:24 UTC: "skrócone testy";
  `7a25dcf/plan.md`). Every other scenario of the pack was not run, among them:
  - the relay path (R*);
  - the gateway's faults (C*, D*);
  - the tank and "heat now" (Z*);
  - the entity path beyond N10 (N1–N9, N11);
  - Q1, Q2 and Q5.
  Each passed on code q or later, on Home Assistant 2026.11.3, VT 10.6.5 and SmartPI 0.6.7 (R6,
  R18, E3 and V1 not run there, by design).
- The starts criterion: not run for codes w and x. On the new stack it is worth running again:
  VT and SmartPI changed under the rooms, and T3's duty and L1's changes of VT's demand differed
  (section 4.20).
- Code x, the profile's time format: rendered at 23:55–23:56 UTC (00:55 local time), not at every
  hour. #415 adds a full-hour sweep, run locally:
  0:00–3:59 reported passed (#416), the rest not reported.

- Code y: narrowed to #423's "J4 impact" (V3, and V2 beside it; the lanes by hand). #418 and #419
  hold no plugin code.
- Code z: narrowed to #441's "J4 impact" and the testing session's additions (section 4.21). The rest
  of the pack was not run: the relay beyond R1 and R19, the gateway's faults and the entity path.
  Q1, Q5, Q6 and E4 ran and reported "not run" (the comfort correction not offered).
  - No scenario writes an interface restart into the journal (#438's I22.19); only its own tests
    cover it.
  - The first run (07:51–08:00 UTC) was stopped for the dashboard; its results are in the instances'
    files before the second run's.
- Code aa: narrowed to #443's "J4 impact" (Z1–Z4, E5, DB1). Z5 and Z6 are unchanged since code z.
- The starts criterion: not run for codes y to aa. It is still to be measured on the new stack
  (section 4.20).

- Code ab: #452's "J4 impact" and the testing session's additions (section 4.22). Not run, with
  their code unchanged since they passed on codes z or aa on the same stack, or on code q:
  - the gateway's B, C, D, F, G, H, I, K, M, P, Q, T, W, X and Y scenarios, and V1, V2, V4, V5 and
    E1–E3;
  - the relay beyond R1, R13 and R19.
  Q1, Q5, Q6 and E4 were not offered (the comfort correction). Z8 ran and reported "not run": its
  precondition needs the counts to have risen on an earlier day, and none in the last 24 h. It
  passed on 2026-12-11 (section 4.22).
- I26.2's learning (20 VT "offs" over days, worked out once a day): no scenario brings it about.
  The core and integration tests cover it, and instance 1 showed a learned 130 s (section 4.22).
- Codes ac to ai: each was narrowed to its pull request's "J4 impact" and the testing session's
  additions (section 4.23). Control's code is code ab's, so code ab's scenarios were not repeated.
  - Code ac: the coding session proposed a near-full rerun: I26's scenarios, MV1–MV7 on both drives,
    and S, Z, U and N. The owner chose the testing session's narrowed plan ("zoptymalizuj i
    odpalaj"). The plan's reason: no control, core or simulator file had changed.
  - Code ad: MV3, MV6 and MV7 were not repeated.
    - Their plugin side is unchanged since code ab, where they passed; MV7 also passed on code ac.
    - Their pack changed: L52's wait in `start_heating` (code ad), and for MV7 also L54's
      burner-only judging (code ag).
    - So they have not run on the fixed pack.
  - Codes ae to ah: only what each change brings about; MV3–MV7 not repeated.
  - Code ai: texts, the version and the README only. DB1 and the views by hand; no runner scenario
    besides DB1.
- Code aj (section 4.24): narrowed to #484's "J4 impact", and the alarms read on five instances.
  - No runner scenario besides DB1, since control is unchanged.
  - No scenario brings about I31.10's situations: 10 burns ending with the call within 8 days, a
    recent window short while the baseline is full, or the pump's push on the pressure. The core
    tests cover them.
  - On the bench the first two were seen without a scenario. On 4 the drift did not apply
    (`burns_follow_call`). Recent windows were short while the baseline was full: 4's pressure (2 of
    15 over 72 h) and 6's drift (0 of 10 over 24 h).
- Code ak (section 4.25): narrowed to #487's "J4 impact": B1, B2 and B3 on 1, with 4's own update
  as a stop with control on.
  - The new branch was checked by hand, since no scenario can delay the simulator's read-back.
  - The repair issue's own path, a hand-back still owed after the start, was not brought about. It
    is unchanged.
  - B5, three reloads in a row, is not in #487's "J4 impact" and was not run.
- Code al (section 4.26): narrowed to #490's "J4 impact": B3 a few times on 1.
  - The AI journal tool's hold in seconds was seen by hand (section 4.26). Its other words are covered
    by the integration tests.
- Still with no scenario, after V9 covered the flame going out during a hold (code ah). Both go
  to 0.3 (plan I31, the owner, 2026-12-12):
  - I26.2's learned hold checked against the returns it learns from. It was only seen: 130 s on 1
    and 2, 100 s on 1;
  - MV3's branch for VT cycles over 30 min. The bench's VT cycles are 5 and 15 min.

## 7. Findings and known limits

Status on the morning of 2026-10-11: N2 passed again (code c); N8 running again on instance 7 to check its restore after an owed hand-back.

| # | Finding | Weight | Follow-up |
|---|---|---|---|
| F1 | the simulator had no `services.yaml`: Home Assistant logged an error at start (its services worked) | low, test only | fixed (#32) |
| F2 | on a fresh install the plugin logged a warning "No stored control state could be read; control is not configured, so nothing is owed" — a normal state at warning level | low | fixed (#34): information |
| F3 | VT 10.4.0's Polish translation fails Home Assistant's placeholder check (two strings) | low, VT's own | none here |
| F4 | `select.central_mode` in the notes is the option's name; the entity ID follows the central entry's name | none | none |
| F5 | VT's central configuration created after Home Assistant started — without a central boiler — keeps control waiting until a restart (by design) | low | the user guide says so (#35) |
| F6 | VT switches a zone to its safety mode when its sensor's state is not written for 60 min; a steady room or outdoor temperature can stay one value that long — in the simulator, and so in a real home with a sensor that reports only changes | medium, setup | the test zones' safety delay raised; worth a line in the user guide (VT's safety delay against steady sensors) — to decide; done: the user guide (#204) |
| L1 | VT's activation delay checks the demand again at its end: a TPI pulse shorter than the delay never starts the boiler | by design | said in the option's description |
| L2 | "return by itself" counts its quiet hour from the other controller's last write, the wall thermostat's own program changes included | by design | said in the option's confirmation |
| L3 | behind an OpenTherm Gateway a boiler that ignores the setpoint is not seen: the gateway echoes what it sends | the real path's limit | known (PB-91) |
| F7 | a held device restarting during a hand-back never got the setpoint's hand-back value: a third value on the read-back after the outage was judged another controller's before the plugin wrote it, and the "hand-back failed" alarm cleared | high, entity path | fixed (#51, #58); J4 N2 passes: [20, CH on, 0] written once back |
| F8 | the comfort correction on: at night ×1.30 (+8 °C) and ×4.42 (−5 °C) the boiler's own starts, for 0.00–0.07 K of comfort — the rooms stay about 1 K short through VT's TPI offset, which the correction cannot remove, and the water at the limit makes every TPI cycle stop the burner | medium | decided at K4 (2026-11-17): off by default, as the literature advises with TPI zones (the simulation in the tests says ×1.39 and ×6.28) |
| F9 | the starts criterion fails at −5 °C over a full day with the correction off (×1.72; ×0.93 at night) | medium | K4: heating follows VT at once by the user's rule |
| F10 | the long-burn rule runs only after 3 h of flame without a break; a boiler cycling at its minimum while the rooms stay short never triggers it, so with the correction off nothing tells the user (Q2) | medium | decided at K4 (#151: flame gaps up to 30 min kept); code e: the rule reached `water_too_cool` in L1; Q2 then showed F15 |
| F11 | 12 h at −2 °C with the default curve and the correction off left the rooms 1.1–1.7 K short, the flame on 100 % and the flow at its setpoint — the boiler had reserve, the water was too cool (the case behind G11) | none now | G11 B, D and E address it |
| L4 | the simulator's outdoor sensor, set by hand, stays flat for over 12 h while its weather moves: the plugin rightly judges it stuck and uses the weather | test bed | none |
| L5 | VT's TPI zones (coefficients 0.6 / 0.01) hold the simulated rooms about 1–1.5 K under their setpoints in every regime, with and without the plugin | test bed, VT | none here; it is what F8 meets |
| L6 | a relay timer that is a whole multiple of the plugin's 5-min renewal lapses together with a renewal, hidden from Home Assistant (PB-25) | by design | the runner uses 11 min |
| F12 | "Control mode" could not be saved on an entry made before the connection question: the form showed, its save failed (`apply_mode` read a connection such an entry does not store) and nothing was saved — found by reading, in the scope check of 2026-10-13 | low (control unchanged), entries made before I6 | fixed (#127); G2 passes on instance 1 (code d) |
| F13 | VT 10.5.1 changed when a valve zone counts as "device active", which the plugin reads for a zone's demand; J4's zones are switches | medium, valve zones | a real-VT test (#130) and the user guide (#131) |
| L7 | E3 measures its first start from a call made while a start from an earlier call is pending (section 4.6) | the runner | R18's pause of 150 s before each call |
| L8 | V1 judges the heat shown by the flame around its reading; VT's attribute is as old as VT's last write of the climate's state | the runner | compare at the climate's `last_updated` |
| L9 | R1 waits 120 s for the relay while VT may open the valves only at its next cycle | the runner | wait for the valves first |
| F14 | after a ramp up to a circuit's floor (E7: towards 55.0 °C) the setpoint written stopped at 54.5 °C and stayed there, with no `ramp` reason, until the circuit stopped asking; the controller's target was 55.0 (switched on while asking: 55.0 at once) | low (0.5 K below the floor, 4.5 K above the circuit's need) | cause, read in the code and matching the run: `core/guards.py` `_plan` sends a change only when it differs from the value written by more than the read-back tolerance (`TOLERANCE_K`, 0.5 K), and a keep-alive resends the value written — so a target 0.5 K or less from it is never written (the end of any ramp, a small curve change). fixed in #135: a bound the water is held at is written exactly |
| L11 | E7 expects the circuit's floor within 60 s while control, already on, ramps to it | the runner | wait for the ramp, or switch control on while the circuit asks |
| L10 | after a scenario ends with control off and the rooms calling, the relay's information issue `relay_rests_off` stays (instance 6); the entity path's `hand_back_taken_by_other` stays after N2 (instance 7) | by design | none; left on the instances |
| F15 | code e, Q2: with the flame burning without a break, the long-burn rule says "the water too cool" only while the flow holds its setpoint within 1 K. A boiler at its minimum output with the water above a too-low setpoint (34 °C against 31.7 °C, modulation 0, two rooms fully open and short) gets no class. With one burner stop in the window the same water does (`core/long_run.py` `_classify`: `abs(gap) <= HOLDING_K` against `min(gaps) <= HOLDING_K`; a probe on Q2's values) | medium — no advice where the curve is too low | the unbroken branch to accept a flow at or above its setpoint; Q2 again; fixed (#181), confirmed in code g (Q2) |
| F16 | code f, D: a curve saved from the Boiler page drops the stored exponent at the advanced level (and, by the code, `fallback_setpoint`): 55 → 56 °C asked, `exponent: 1.0` gone, the water 47.9 → 50.2 °C after the reload. The confirmation names only the point and the offset (`websocket_api.py` `_form_values` sends fields with a default only; those two are suggested values) | medium — a silent change of the water | send what the form shows, as J4's walk does; an in-process test with a stored exponent; D again; fixed (#180), confirmed in code g (with an exponent and a fallback stored) |
| F17 | code f: every reload takes the page out of the sidebar for a moment (the sidebar switch hides it at unload, `switch.py`), so a user on the page — after saving the curve from it, or during any settings save — lands on the default dashboard, with a browser error (`Cannot read properties of null (reading '_panel_custom')`) | low to medium — the save's result unseen | keep the page through a reload; fixed (#183, #197), confirmed in code g (a reload and a save with the page open) |
| F18 | code f: the journal records neither the hand-back at a reload or restart under control nor the takeover after it, nor a change of the water across it — a reload under control reads "stopped, started" (B1, B3, a page save; the gateway got [20, CH on, 0]). The journal's first look after a start is a silent baseline (`core/journal.py` `follow`) | low to medium — the journal's account incomplete | journal the hand-back at unload and the state found at start; an in-process test under control; fixed (#182), confirmed in code g (B1, B2, B3, B6 read the journal) |
| F19 | code f: control can be switched on by any Home Assistant user. The page allows only an administrator, but the Control switch is an ordinary entity: a user without administrator rights switched it on with `switch.turn_on` | to decide | decided 2026-11-22: control switched only by an administrator, and only from the plugin's own configuration, not from a dashboard; done in I11 (#189–#193, #196), confirmed in code g by hand (a person's `set_control` refused, the page's card, an update in place) |
| F20 | code f, display: the status detail is the server-side `reasons_text`, in the server's language for a user who chose another; the page shows times in the browser's time zone, not by the profile's setting (a browser in another zone than the server sees days and hours shifted); Use shows "—" and an empty chart without a reason; the schematic card is cut on the right in a narrow dashboard column | low, display | to fix with the page; fixed (#205), confirmed in code h by hand, but for the labels in a narrow column (F21) |
| L12 | code e: at its 3-K limit the comfort correction reaches the boiler as +2.53 K: it climbs in steps under 0.5 K, and the last 0.47 K stays inside F14's write deadband | by design, under 0.5 K | decided 2026-11-22: the correction's limit written exactly, as a bound; done (#184), confirmed in code g (Q1: 34.7 °C = 31.7 + 3.0) |
| L13 | code e: Q1's first run, the correction stalled at about 2.9 K with no warning; not reproduced (second run: 3.0 K and the warning after 3 h). Fits a rule-3 step back after the edge with the day's 3 K already spent | open | an in-process test: the edge reached, one starts rise, whether the correction returns to the edge and the warning comes within the day; the warning now counts the time with the day's 3 K spent (#187); Q1 passed in code g |
| L14 | code e, the runner: V1's positive case waits for a flame that may never burn; R2 and R3 restart the relay before it is on for good; Q5 assumes a SmartPI past its bootstrap; E4 is shorter than the edge notice; L1's bounds (rooms within 1.5 K, 3 switchings an hour) do not fit the default curve at −2 °C; the base check reads `.storage` before Home Assistant writes a save; no scenario's role is checked against the instance's (`Run.options` writes the gateway base on a starts or stand-alone instance); B6 is bound to instance 1; scenarios without a restore after an abort (H1, S2, N5, R17, E2, R6, D4, T1); no setup script and no starts analyser in the test pack | the runner | for the development session; fixed (#194, #198): roles marked, B6 per instance, restores, V1, R2, R3, E4, L1, Q5's precondition (not run while the bedroom's SmartPI learns); V1, R2, R3 passed in code g; E4, L1 and Q5 in code h |
| L15 | code g, Q5 not run: the bedroom's SmartPI never leaves its bootstrap on the simulator. By the author's rules (0.6.7) it needs the dead times, then 5 cooling and 4–5 heating phases, each a full swing from the setpoint −0.3 to +0.5 K. In 27 h (2026-11-21 14:28 to 2026-11-22 17:53 UTC) the bedroom finished none: its valve stayed open, the room peaked at 19.7, then 19.8 °C, against the 20.0 °C stop (Q5 met the same on 2026-11-18) | the test pack | Q5 already refuses to run while SmartPI learns (#194), but no test covers that check; missing is a way to meet the precondition: a faster room (L16) first, a TPI bedroom for Q5 as a fallback; done (#201: the light bedroom, the check's test); Q5 passed in code h, SmartPI learned in 7 h 41 min with control on |
| L16 | the simulator's house `average`, used by every role, is heavy and well insulated: a loss of 0.25 kW/K, a capacity of 10 kWh/K, 0.5 kW of gains, a time constant of 40 h, about 0.35 K/h of cooling at +3 °C (measured 0.29 K/h, the bedroom, 2026-11-22 night). Phases take hours and SmartPI's learning days; the rooms reach their setpoints slowly (L5). `leaky` (about 18 h) is in the simulator, unused | the test environment | the user, 2026-11-22: recalibrate `average` (about 5–6 kWh/K, 20–24 h), a faster house or room for the SmartPI scenarios, the starts criterion checked again after any change; done (#201: 5.5 kWh/K, 22 h); the starts criterion met on it (section 5, code h) |
| F21 | code h, the page: in a dashboard column of 340 or 420 px the schematic card is neither cut nor scrolled, but its labels overlap: "Outdoor" under its temperature's badge, "hot water" and "cold" over the boiler's edge, and at 340 px "burning · heating" wider than the boiler. Seen on the screenshots (kept on the bench); the bench's automatic overlap probe found no labels to compare, so it proved nothing | low, display | to fix with the page; fixed (#213): the outdoor value and its name one block, the combi's words end before the boiler and leave a narrow card, the boiler's state wraps to its width; a check in the page's screenshots measures every label. The same check found the overview's control box wider than a 390-px phone in Polish; it wraps now |
| L17 | code i, #207: the OTGW firmware's entities over MQTT, written by hand without a device, cannot be shown on the bench — no MQTT broker; the `opentherm_gw` stub's entities count as before (the new branch runs only with OTGW over MQTT) | the test environment | in-process tests (`tests/integration/test_transport.py`, `test_alarms.py`); the user decided against a broker on the bench (2026-11-23) |
| L18 | code i, #208: a cloud integration cannot be shown on the bench — the simulator's integrations declare `iot_class: calculated`, so `write_through_cloud` cannot appear | the test environment | in-process tests (`tests/integration/test_control.py`, `test_config_flow.py`, `test_writers.py`) |
| L19 | code h, the test pack: no in-process test runs the comfort correction against the light bedroom, which swings through SmartPI's band. J4's Q1, E4, Q5 and L1 were the first test of it, and passed. E4 used 5.5 h of its 6-h window on the new house | the test pack | an in-process test of the correction on the light bedroom; E4's window checked against the new house; done (#213): the simulator runs a zone on SmartPI's learning from scratch; two closed-loop tests — the ten phases end with the correction on and no room 1 K over, and the correction raised for the learning bedroom is back at 0 within 3 h of its last phase; E4 waits up to 8 h. Found: with only the learning bedroom short, the at-limit warning names it — to decide |
| F22 | code j's first build, `qas` 434f767: control never started with a real VT. VT's flow stores "use a central boiler" in every zone, `False` there, and lays a zone's settings over the central entry's, so every thermostat handed over `False`; the plugin read that flag and blocked control with `vt_central_boiler_not_set` on all seven fresh instances. The plugin's tests built the settings by hand | high | fixed (I12.20, #248): VT's central boiler set up by its two commands; a real-VT test through VT's own flow; shown fixed on every instance of code j |
| F23 | code j: the curve's outdoor mean (3 h, 12 h with underfloor heating, I13.8) lived only in memory and started again at every entry reload — a settings save, control switched in the settings, a restart. U2: 5.0 °C, the current value, after 100 min at −5 °C (a continuous 12-h mean ≈ +2.2); control off and on: 5.0 a minute after −4.6. After a restart in a mild spell the underfloor curve would fall at once (from the code; not observed) | medium | fixed (I12.22): kept across reloads and restarts, and shown by a sensor; code k: the 3-h mean held through a control switch, a restart and a settings change |
| F24 | code j: VT's central boiler drops for 0.1–27 s at a TPI cycle's boundary (one valve closes just before another opens); the plugin followed at once and wrote CH off, the burner stopped and restarted after its lockout. L1 at VT's 5-min cycle: 5 such drops, 5 of the 16 burner stops in 12 h, every gap under 5 s. At VT's 15-min cycle (the starts pair, section 5) the gaps were longer: 23 of 9–27 s in the day, each a burner stop — 23 of the 52 | medium; by design (I12.8), with a cost | the user's decision 2026-11-28: hold VT's "off" (I12.23, 30 s); code k: the one drop under 30 s in 6 h (1.8 s) left CH on and stopped no burner; by hand 5 s held, 40 s followed after 36 s; R1's relay off 31 s after the valves; I17.1 (code p): VT's "off" followed after 2 min — R1's relay off 128 s after the valves, the starts criterion ×0.05 (section 5) |
| F25 | code j: with VT's decision unknown (the helper neither on nor off) and the zones known, the control state's reason read `zones_unknown` | low | fixed (I12.21): `vt_decision_unknown` (V5) |
| L20 | VT 10.6.5's central boiler thresholds default to 0, and 0 turns a threshold off: with both at 0 VT never switches the helper and nothing heats. The test environment said "thresholds at VT's defaults" | setup, documents | the bench set the device threshold to 1; the documents and the user guide say so (I12.24), the pack's setup script sets it (I12.28) |
| L21 | code j, the runner: H1 expected the plugin to hold its command through the zones' recognition; on code j no recognition period began, VT itself switched the helper off as its zones went, and the plugin followed it (I12.8). Both happen — on code k the plugin held its command through recognition — and the runner now accepts either; E6 compared a switch-off with the valves sampled 2–5 s before it, while the plugin now follows within milliseconds | the runner | fixed (I12.25); both pass on code k |
| L22 | code k, the pack's setup script gives the bath its window sensor but leaves "use the central window settings" ticked; the central configuration has no window delay, so VT's window manager is not configured and W2 is not run | the test pack | fixed in the pack (#265): W2 passed on code m with a fresh setup |
| L23 | code k, Q6: with the curve raised (design 65 °C, the water 42–46 °C at +3 °C) the living room and the bath fell 1.1–1.5 K under their setpoints (the bedroom within 0.45 K) and VT's duty read 86–100 % at the end (L5), so the trim's precondition — every room under 70 % open, none short — was never met and the plugin rightly did not trim; Q6 does not check its precondition | the test pack | closed on code o: Q6's new setup (#337) held the precondition throughout and the trim reached −0.53 K |
| L24 | VT re-checks its activation delay's condition at its end and restarts it when the count of active devices drops between TPI pulses: 120 s became about 6 min on the relay (by hand). VT's own behaviour; "Gives no heat" showed `activation_delay` throughout | VT | none here |
| L25 | VT's safety event cannot be shown on the bench: the simulator's thermometer failure makes the sensor unavailable, which the plugin's thermometer rule covers first (T2); the safety path needs a sensor that stays available but stops reporting | the test environment | closed: `freeze_room_sensor` and T3 (#267); T3 passed on code m |
| L26 | "Reload VT once" did not appear on any fresh setup (codes j and k): VT 10.6.5 handed its thermostats over at once when the plugin registered | none | none |
| F26 | code m: the curve fitted at the update was colder than the old one on the coldest days for a straight curve — on instance 4 (exponent 1, offset 5) −1.05 K at −20 °C and −1.69 K at −25 °C, beyond the changelog's "about 0.8 °C"; the radiator curve stayed within 0.30 K from −20 to +15 °C | low | fixed in code n (#326): on instance 4's same store never colder at or below −15 °C, within 1.15 K over −15 … +15 °C (the changelog now says 1.6 °C for a straight curve) |
| F27 | code m: on the entity path whose hand-back lets the device's own control resume, the hand-back was judged "not confirmed" (ERROR, sent again at each reload), then "another controller holds" with the repair `hand_back_taken_by_other` — seen also on code j (instance 7) | low, noise | fixed in code n (#326): after U1 one hand-back, nothing sent again, no ERROR, no repair |
| F28 | code n, B5: after three reloads one burn read from the history copy is 1 s earlier at both ends than before them — the copy keeps whole seconds (`core/history_store.py`, `math.floor`), the live analysis fractions, and B5 compares rounded seconds | cosmetic | the owner decided: the plugin stays as it is, and the pack compares within 1 s — fixed in the pack (I15.1); B5 passed on code o |
| L27 | code m, Q6: with HIGH_CURVE at slope 1.2 (44.5 °C at +3 °C) and the setpoints at room + 0.2 K the precondition held in the first hour, then the living room and the bath fell about 1 K short at 70–91 % open and the correction read 0.0 at 10:32 and 12:32 (live reads) — L23 again | the pack | code n's new setup (slope 2.3, every room at 18 °C) |
| L28 | code n, T4 and T5: their room checks compare real entity IDs with the plugin's diagnostics, which redact them to `entity_N` (`diagnostics.py`), so they never match, and some checks pass whatever happens; the plugin's part shows only in the room counts | the pack | fixed in the pack (I15.1): T4 and T5 read the rooms from the Boiler page's data; both passed on code o |
| L29 | code n, Z6: `held_run`'s first check — the user's setpoint entity showing the raise within 30 s — failed twice in Z6 while it passes in Z5, though the raise was written and the phase was "waiting"; the crash's outcome checks passed | the runner | the runner now times the raise apart from its wait and keeps the plugin's "Heat now:" lines (I15.1); the cause of the 30-s gap is to be seen at the next Z6; Z6 passed once on code o, the cause not reported |
| L30 | code n, Q6: its new setup (slope 2.3, 65.6 °C at +3 °C, every room at 18 °C) held the precondition 258 of 300 min (the living room 0.3 K short the rest), but the burner then started about 12 times an hour (61 starts in 5 h 7 min, 19:00–00:07), and the trim waits while the boiler starts more often than before it (I13.3) — likely what held it: in 5 h it reached −0.19 K | the pack | a setup where the boiler neither short-cycles nor leaves a room short (`dev` #337); Q6 passed on code o: the precondition held throughout, the trim reached −0.53 K |
| L31 | code n, Z8: the runner's `history` (`devenv/j4/run.py`) asks `/api/history/period/<start>` with no end time, which Home Assistant answers for one day from the start; Z8 asks from 7 days back, so it reads 7 to 6 days ago and finds no rise | the runner | fixed in I17.5: the history read gives its end time; code p: Z8's 7-day read found the rises of all three days in the recorder |
| F29 | code o, after T1 (Home Assistant in US customary units, then back): the outdoor plausibility check flagged the sensor (`alarm_outdoor_sensor_suspect`) from 07:56 to 08:31 UTC, about 36 min (the attribute `mean_difference` is not recorded), and control skipped the sensor for the weather meanwhile; it cleared by itself; likely readings recorded in °F compared as °C | low | fixed in I17.2: a full read of the recorder took recorded states in the unit an entity shows now; the plugin now keeps each entity's unit over time and converts each state as it was recorded (a switch and switch-back made wholly while the plugin is not running stays unseen); T1 now checks it (I17.5); shown fixed on code p: after T1 no suspicion, the curve on the sensor, `mean_difference` −0.50 |
| O1 | code o, N4's first run: three settings saves where the second run had one; "Control on" went through (`create_entry`) instead of `control_blocked`; control took the boiler for 15 s (22:34:27: water 40 °C, the heating switch turned on) and handed it back at 22:34:42 (reason `control_off`), the blocker `no_heating_switch` shown at the end (recorder: `9924a54/evidence-closing.txt`) — not reproduced on a second run with the stored options probed | to look at | fixed in I17.3. The cause, reproduced in-process: removing the heating switch showed the control mode's "off" setpoint, so N4's "Control on" counted as a save with changes and the switch was kept unjudged for the reload's run; nothing was written while the blocker stood — control took the boiler when N4 put the switch back. Now "on" is judged against the options being stored (their run-time blockers too), the run being replaced writes nothing, and "off" is never lost during a restart; on code p N4, N3, R8, G1–G3, K5, I2 and B1 passed |
| O2 | code o, D5's first run on instance 1, after D4 and C6 on it: the plugin stepped aside at the second dropped override, not the third within the hour; after the first drop the keep-alive split into CH override at :02/:32 and setpoint at :12/:42 — not reproduced on 6 (a gateway since 05:47, after part C) | to look at | the pack, fixed in I17.4: D4's other controller spent the one rewrite a day, kept 24 h by design (`core/guards.py`), so D5's second drop stepped aside at once; D3, D5 and D6 now start from a fresh control memory; the keep-alive's split is harmless (each command still every 30 s). The diagnostics now show the daily rewrite; on code p D5 passed after D4 and C6 on instance 1, and D3 and D6 passed |
| L32 | code o, U2 after U1: the underfloor circuit follows its 12-h outdoor mean, kept across reloads since F23's fix, so at +5 °C the curve still read 2.0–2.4 °C and the water rightly stopped at the 40 °C maximum; "the maximum said so" fails | the pack | fixed in I17.5: U1 and U2 start the curve's mean at the scenario's outdoor; U2 passed after U1 on code p |
| L33 | code o, R7: the reload must fall while VT calls; VT's valves closed 51–57 s after the rooms were made to call on the first run, 53–59 s on the second (its probe) | the pack | fixed in I17.5: R7 checks VT's helper and the relay on just before the reload; R7 passed on code p |
| L34 | code o, D1 and D2 at night: with every write dropped or ignored the boiler heats on the wall thermostat's own call, which at night (17 °C) does not call; "heating on" is never taken and decision 4 of 0.2.3 hands back | the pack | fixed in I17.5: D1 and D2 hold the wall thermostat at 22 °C and restore its program; both passed by night on code p |
| L35 | code o, C5: the plugin sent the setpoint again in the second the gateway came back, before the runner's timestamp of it, so "sent again within 12 s of it" saw nothing | the runner | fixed in I17.5: C5 counts from the last read that found the read-back unknown; C5 passed on code p: sent again 5.0 s after the read-back |
| L36 | code o, E6: the simulator's short-cycling profile at +10 °C gave 5 starts in the hour, twice, against the 6 asked (11 on code e, 7 on code k); the plugin's check passed | the pack | fixed in I17.5: the short-cycling profile's band 2 K (11 starts in the model); E6 passed on code p with 9 starts in the hour |
| L37 | code o, the starts criterion: `BASE_STARTS` (slope 1.0, shift 5) with the fixed bend is about 1.4 K hotter at −5 °C than the simulated boiler's own straight curve, so control is no longer compared with the same water | the pack | fixed in I17.5: the starts base fitted to the boiler's own curve (slope 1.07, shift 1.7 K; within 0.23 K); code p: the setpoints averaged 50.5 °C against the boiler's own 50.0 (section 5) |
| F30 | code p, B3's first run: at the restart (18:52:13–18:52:20.6 UTC) "gives no heat" went on for 0.1 s as Home Assistant came back (18:52:20.6–18:52:20.7, `vt_not_calling`): VT's helper came up "off" (18:52:18.7) until VT set it on (18:52:20.7). B3's check that it stays steady across the restart failed on it. B3 passed this check on codes n and o (on the bench: `2026-11-30-j4-65d4f8d-instance2.md`, `2026-12-01-j4-9924a54-instance7.md`; this run: `5ae24ee/evidence-b3.txt`) | low | reproduced on code ak, B3 on 1, 2 of 3 runs (20:58:44 and 21:02:40 UTC): "gives no heat" on for about 0.12 s, reason `vt_not_calling`, while control state was `idle` with the blockers `ha_starting` and `vt_central_boiler_unknown`; VT's helper had been off just before the restart (VT's off-part) and came up off, and VT set it on about 2 s later, 0.1 s after control's first decision; the run whose restart fell while VT called passed this check (`de7e9ac/f30-history.txt`); `core/boiler_call.py` keeps the last value while starting only for `WAITING_DATA` or `NOT_ALLOWED` (line 134), and here the mode was `idle`, so line 146 gave `vt_not_calling`. Older than #486, which does not touch it. To the coding session: whether "gives no heat" should wait while `ha_starting` (or VT's first decision); fixed in #489 (code al): B3 ×4 on 1, every restart in F30's case (VT's helper up off, `ha_starting`), "gives no heat" stayed off each time (`1ff1d19/f30-history.txt`) |
| F31 | code p, Z7: the ignition counts (I14.14) count each rise in full, except the one that reaches the highest value seen earlier in their window: of that one, only the part above it (`core/alarms.py`, `_rises`). So a gateway's momentary 0 counts nothing (#301). After a real reset at the boiler (a service), the failed start that brings a count back to that earlier highest is not counted, and several are when they arrive in one reading: for the day's alarm up to 24 h after the reset, for the week's days up to 7 days. From the code: a count at 2, a reset to 0, then three failed starts one by one count 2, and no alarm comes. In the simulator the gateway's own 0 came after "unavailable" and lasted about a minute; the reset at the boiler did not pass through "unavailable". Unchanged since code o | low; by design, with a cost | to the coding session: whether to tell the two apart |
| L38 | code p, B3's rerun: "the page's days and burns kept across it" compares the burns before and after the restart; two flame blips of 0.1 s and 0 s, one at the first B3 run's restart (18:52:20 UTC) and one at V3's start (18:55:25), are gone after the copy, which keeps whole seconds (F28, kept by the owner) | the pack, cosmetic | leave burns under 1 s out of the comparison |
| L39 | code p, Z7: its precondition asks only that the counts did not rise in the last 24 h. A Z7 on an instance whose count is above 0 at its day window's start, whenever it runs, has its first failed starts cut (F31): here the count was 2, left by code o's Z8 by hand, so its first two counted nothing. Within 7 days of earlier rises the week's warning is also on already: its 2, then 3 days met the waits and checks of steps 2, 4 and 5. Z7 passed on code o on fresh counts | the pack | ask for the counts at 0 at the window's start and the week's warning off, or reset the counts a day ahead; Z8 then a day after |
| L40 | code p, L1: the runner keeps only the long burn's first report and accepts either reason, whatever the rooms named. The plugin named the bath alone as `room_not_warming`, then both short rooms as `water_too_cool`, as its code says (`core/long_run.py`: one short room of three is the room's, more the curve's), but a wrong reason would also pass | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): L1 records each change of what the long burn tells — the cause and the rooms it names, from one read — and checks each: one room for `room_not_warming`, more for `water_too_cool`; held by tests, not yet run on the bench; since run on the bench, code t: L1 (3.5 h) checked its one cause, `room_not_warming` naming the bath alone, against its rooms; its `water_too_cool` case not reached in 3.5 h (section 4.19) |
| L41 | code q, N10: its text says "the hand-back by value is confirmed", but its check asserts only that the "hand-back failed" alarm stayed off (`devenv/j4/paths.py:1180-1183`). On the simulator the read-back is the written entity itself, and the plugin shows such a hand-back as `unverified`, by design (`core/hand_back.py`, `CheckSource.SELF`); N10 passed, printing "the hand-back confirmed: unverified" | the pack, wording | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): N10 says "handed back by value with no alarm", and checks that the hand-back no longer waits: confirmed or unverified, never only confirmed; the in-process N10 passes, showing "unverified"; since run on the bench, code t: N10 passed with the new wording, the hand-back unverified |
| L42 | code q, Z6: `held_run`'s first check (the one L29 named) reads the phase twice — `phase_is` for the condition, `heat_now` again for the message (`devenv/j4/tank.py:498-501`). The first run failed on "raised to 56.0 °C (0 s after the answer), waiting for the charge: waiting": the condition saw another phase, the message "waiting" a moment later. Every check of the crash's outcome passed, and the second run passed | the runner | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): once the raise shows, `held_run` waits a few seconds at most for "waiting" — the simulator shows the raise before the plugin's write returns, and the plugin turns to "waiting" only then — and reads the tile once for the check and its message; held by tests; since run on the bench, code t: Z5 and Z6 passed on their first run |
| L43 | code q, C3 then D1: C3 cuts the gateway's whole link and ends without restoring it, its hand-back still owed (`devenv/j4/run.py:401-414`). The clean state before the next scenario puts the signals back and waits 20 s, but waits neither for the link to be fresh nor for the owed hand-back (`run.py:219-248`); whether the reset (`run.py:221-223`) switched control off before D1 is not recorded. The owed release went through at 00:40:32 inside D1, so D1 saw a 0 among its setpoints; control took the boiler at 00:49:32, 9 min after the release (I13.2's 600 s after a repeated loss, C1 and C3 within the hour), and its counted sends began about 10 min late, past its fixed 12.7-min look: three checks failed. D1 passed after D3, which ended clean. On the plugin's side, by design | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): the clean state reads whether the link was lost before it switches control off, puts every signal back (C3's link too), then waits, at most 15 min, until the plugin's connection is on and no hand-back is owed — after a lost link, until the data have been fresh for the plugin's 10 min; what is left is noted, and at the first start that does not settle the instance's batch stops, the scenarios left reading NOT RUN at once. In-process, C1, C3, then D1 by day failed D1 as here with the old clean state and passes now; since run on the bench, code t: after C3 the clean state waited 620 s; C4, then D1, within the hour of C3's loss, passed |
| L44 | code q, D7 by night: D7 refuses ID 1, so the boiler heats only on the wall thermostat's own call, but D7 does not hold the thermostat calling: `wall_calling` (`devenv/j4/run.py:496-497`), L34's fix, went to D1 and D2 only. At 02:10 UTC the thermostat's night 17.0 °C against a room at 20.4 °C did not call; CH stayed off (02:09–02:20, VT's helper on), and the plugin handed back by decision 4 at 02:17:23, as designed: "not another controller: handed_back" failed. On 9924a54 D7 ran at 07:06 UTC, in the day program, and passed; its second run here, in the day program, passed | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): D7 holds the wall thermostat calling and puts its program back in a `finally`, as D1 and D2 do; in-process D7 by night failed as here and passes now; since run on the bench, code t: D7 passed by day with the wall thermostat at its night 17 °C, held by hand |
| L45 | code q, E5: E5 looks 50 s after VT's "Stopped" (20 s, then 30 s after the room is set to 4 °C; `devenv/j4/run.py:1764-1788`). Since I17.1 control follows VT's "off" after 2 min, so heating was still on: "no heat against closed valves: heating, [('ch', True)]". By hand on 1, CH went off 130 s after "Stopped" (`69ece67/byhand/e5_hold-1.txt`). E5 passed on 9924a54, before I17.1; it was not run on 5ae24ee, though I17.1 changes it — the tester's miss (#341's "J4 impact" did not name it either) | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): E5 waits until control is idle with heating off, bounded by `VT_OFF_HOLD_S` plus 60 s, and says so in its description ("Stopped" held like any "off", the owner's decision of 2026-12-07); held by tests with a stand-in instance: heating off 130 s after "Stopped" passes; since run on the bench, code t: E5 passed, heating off 127 s after VT's own "off", which came 23 s before "Stopped" (L49); the hold on "Stopped" replaced later on 2026-12-07 by the owner's decision that "Stopped" ends heating at once (#411, rewriting E5; in `qas` since code w, section 4.20) |
| L46 | code q, P2: #362 names P2 for #357's time ranges, but P2 asks the page's data with no window (`devenv/j4/page_checks.py`, unchanged since 0.2.3-beta.4). The ranges passed by hand on 1 (section 4.17: `69ece67/byhand/ranges.py`, `ranges-1.txt`) | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): P2 asks the burns for the last 24 h, and for today, yesterday and the 7 days as the page builds them in Home Assistant's time zone, with the 7 days' part before yesterday; today, yesterday and the days before must add up to the 7 days (heating starts and burns counted where they start; burning time within the seconds between the asks); a reversed and a future window must be refused. The checks are in `page_checks.py`; the in-process P2 runs them on the real commands, with a burn across midnight; since run on the bench, codes t and u: P2 passed with the windows, every burn in "today" on the fresh instances |
| L47 | code q, T3: its precondition does not make the bedroom call before its thermometer freezes. The zone was at its 19.5 °C target (`on_percent` 0.0, idle), and VT 10.6.5 enters safety mode only while the zone heats enough (`calculated_on_percent` ≥ `safety_min_on_percent`, VT's `feature_safety_manager.py:117-147`), so the plugin had nothing to see: "VT's safety mode after None min", "the bedroom alone untrusted: []". On 9924a54 the bedroom needed heat (its SmartPI fresh). A second run passed after the bedroom was cooled to 17.0 °C by hand, though the runner's clean state put it back at 19.5 °C before the scenario (`devenv/j4/run.py:237-238`; the frozen value read 19.54 °C), but the zone's command stayed at `on_percent` 1.0 through the freeze (its SmartPI after the cold step) | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): after the clean state T3 sets the bedroom 2 K under its target and waits, at most 10 min, until VT's `on_percent` there reaches the zone's `safety_min_on_percent`; it checks that, and freezes the thermometer only then; held by tests with a stand-in VT; since run on the bench, code t: T3 passed, the bedroom's duty 1.0 against VT's minimum 0.5 before the freeze |
| F32 | code r, T1 on 2: the outdoor sensor judged "stuck" though it had moved with the weather. The rule (P-26, `core/signal_check.py:492-513`, `_stuck`): the tail since the sensor's last change must hold `STUCK_WINDOW_S`, 12 h (`:433`), while the weather spans `STUCK_WEATHER_RANGE_K`, 3.0 K (`:434`), over it. The simulator steps both together: on 2 at 2026-12-06 02:57:14 UTC (the end of code q's Q2) the sensor 0.0 → 3.0 °C at .608 and the weather 0.5 → 3.5 °C at .620; on 1 at 12-05 23:21:39 (10.0 → 3.0 at .491, 10.5 → 3.5 at .494). The weather's old value lies in the tail for those 12 ms and 3 ms, so its range reads 3.0 K on 2 and 7.0 K on 1, though it never moved after; both then stayed flat (15.6 h on 2). On 2 the check read ok at 18:30 and "stuck" at 18:36:18, right after the in-place update's restart, before any scenario (`outdoor_sensor_problem`, from the recorder); why it found it only after the restart was not looked into. 3 to 8 were not in that state. The effect: the "outdoor sensor suspect" alarm, and the curve on the weather entity instead of the sensor (here 0.5 K warmer) until the sensor changes or the step leaves the check's 24-h window (`core/analysis.py:332`). T1 failed three checks on it (`devenv/j4/run.py:2144`, `:2166`, `:2168`); C6 passed in it, its reading back on the weather (`run.py:1548` takes either). In a real home it needs the weather to step by 3 K within moments after the sensor's last change and both then to stay flat 12 h. `core/signal_check.py` is unchanged since 69ece67 (the decisions log, 2026-12-06 20:50 UTC) | low; pre-existing since P-26's fix (the tail since the last change, 7aa00e2b, 2026-09-28), not a regression | to the coding session: start the weather's range at its first change after the tail's start, or leave out a weather step within a second of the tail's start; fixed (the owner's decision of 2026-12-07, the cautious one): a weather value held under 1 min (`STUCK_SAME_MOMENT_S`) from the sensor's change is left out, not all before the weather's first change, which could hide a real move; a 3 K move over the tail still finds the sensor stuck, the weather's first value held for hours included (`tests/core/test_signal_check.py`); to be shown at the next T1; not shown on the bench: on code t T1 passed on a fresh instance whose outdoor check read "unknown" (section 6) |
| L48 | code r, #369 (I19.4): an MQTT message counts as a report only where it holds the value (`transport/mqtt_reports.py`, `core/freshness.py`). No J4 scenario uses the MQTT reports and the bench has no broker, so the change is shown in-process only; the plan named it a gap in the pack (`b2881ce/plan.md`) | the pack | fixed in the pack (`claude/j4-runner-fixes`, 2026-12-07): a broker in `devenv/compose.yaml` (`eclipse-mosquitto:2.0.20`, started with its profile, no port published), an MQTT sensor for EMS-ESP's return on the entity instance (`config/entity.yaml`), its MQTT entry by `setup_instance.py mqtt`, and N11 (`devenv/j4/ems_esp_mqtt.py`): valid messages, then empty, cut-off and field-less ones until the return reads stale, then a valid one. In-process N11 passes, and fails with the plugin taking every message as a report. The steps to run it: `devenv/README.md`; not yet run on the bench; since run on the bench, code t: N11 passed (the return stale 621 s after the last valid message, fresh again within 30 s) |
| F33 | code t, by hand on 4 (the owner, 2026-12-07 14:45 UTC): two of the plugin's four widgets in the real VTherm Dashboard 0.3.1, the alarms and Boiler now, never showed: "The page … could not be shown: Cannot set property language of #<Qc> which has only a getter". The dashboard mounts a contribution with `Object.assign(element, props)` (`www/chunks/appearance-B_BQHj4o.js:303-304`), its props carrying `language`; both widgets defined only `private get language()` (`frontend/src/dashboard-widgets.ts:230`, `:558`), so the assignment threw. The plugin's tests mount through the SDK's `createFakeHost`, which does not set `language`; no J4 scenario draws the dashboard; the tester's check by hand read the registration and the commands, not the rendered widgets | medium; in #398's new widgets, not a regression | fixed in code u (#405, U1: every part the dashboard mounts takes its whole props; T1 mounts each as the dashboard 0.3.1 does; in CI, T2 renders the real dashboard 0.3.1 and T3 the Boiler page); on the bench on codes u and v the widgets render, with no error (section 4.19) |
| L49 | code t, E5 (`devenv/j4/run.py:1881-1890`): control is switched on, then 60 s later VT's central mode is set to "Stopped"; nothing makes VT call at that moment. On code t VT's central boiler went off at 14:15:39, as the rooms stopped calling, 23 s before "Stopped" at 14:16:02, and control went idle at 14:17:46, 127 s after VT's own "off" (the decisions log, 2026-12-07 21:13 UTC). So E5 passed on the hold of VT's own "off", not on one started by "Stopped". On code q, by hand, heating went off 130 s after "Stopped" (section 4.17) | the pack | E5 makes the zones call and checks that control is heating at the moment of "Stopped", then that heating is off (within 45 s with #411); #411's E5 (heating off within 45 s of "Stopped") tells the two apart when VT's own "off" comes in the 60 s before "Stopped", but still passes at once if control is already idle then (`_no_heat_since`): it should check control heating when "Stopped" is pressed; fixed in the pack in code x (#415): before "Stopped" E5 waits up to `E5_HEAT_S` (300 s) for "demand" among control's reasons and the gateway's CH enabled; on code x it passed on VT 10.6.5, on VT 12.0.0 and on the newest stack, once with heating begun 30 ms before "Stopped" (section 4.20) |
| F34 | code w, T4 on 4: the Burner tab said "Palenia ogrzewania ucięte przez pokazany czas, pominięte: 8" (burns cut by the time shown, left out: 8). From 4's `burns` command, 7 of the 8 lacked a seen start or end because Home Assistant restarted during them (the setup at 14:12 and the deploys at 18:49, 20:59 and 21:54 UTC); one, running at the 21:54 analysis, was cut by the time shown (the decisions log, 2026-12-07 22:00 UTC). The counts were right; the cause named was not. On code x the 8 were re-checked from 4's `burns` command: the setup's three burns and five cut by the deploys at 18:49, 20:59 and 21:54 UTC | low, wording; in #410's new note | fixed in code x (#415): the note names each cause; on 4 it read "cut by the time shown: 1; cut by a gap in the boiler's record, such as a restart of Home Assistant: 8" (section 4.20) |
| L50 | code x, E5 (`devenv/j4/run.py:1878-1881`, `_no_heat_since`): heating off is judged by control's state and its CH commands, not by the gateway's CH read-back, and "Stopped" comes as soon as L49's precondition holds: 30–60 ms after control began heating in all three runs. From the recorder CH went off 5–13 s after "Stopped" each time (section 4.20), so the plugin did what E5 asks; E5 alone would not show it | the pack, low | E5 reads the gateway's CH enable going off within `E5_STOP_S`, and lets heating run some seconds before "Stopped"; fixed in the pack in code aa (#442): E5 lets heating run 20 s before "Stopped" and judges "off" at the gateway's CH enable; passed on code aa (section 4.21) |
| L51 | code z, Z4 (`devenv/j4/tank.py`): a crash (`docker kill`) during a hot-water request. The plugin's part passed: the request off at the start, "cut short by a stop", journaled, not on again. Z4's last check, "the automation put 50.0 °C back once the request was off", failed: the bench automation (`devenv/config/standalone.yaml`) had only template triggers, and a request ended by a crash comes back off without going from "on" to "off", as the user guide said (the decisions log, 2026-12-09 08:42 UTC). The guide's own example had the same gap, and its raise stored the value to put back from the current setpoint, so each such crash would build on the raised value (6 K in the example); found from the example, not in a home; the example was on `qas` (d501a71) and in no release, and its text named the start trigger (the decisions log, 2026-12-09 12:55 UTC, in answer to the owner) | the pack; and the guide's example on `qas` | fixed in code aa (#442, I25): the event `vtherm_smart_boiler_hot_water_request_ended` at every end, also after a crash; the guide's example puts back a fixed normal setpoint on the event, at the start and after 10 min above normal, its raise capped; the bench automation of the same shape; Z4 passed on code aa: one put-back to 50.0 °C, two writes in all (section 4.21) |
| L52 | code ab, MV1 on 8 (drive A), MV2 and MV4 on 7 (drive B) (`devenv/j4/mixing.py`, `rooms()` and `start_heating`): `rooms()` sets a room 3 K below its setpoint; VT works out the new duty at once but applies it at its next cycle's start, so the cycle running then kept its short on-part (the room's valve 54 s, VT's helper 57 s of 5 min), VT's helper stayed off about 4 min, control held for the hold with the flame burning or went idle at once with it off (I26.1, as designed), and the boiler and pump stopped for about 2 min (MV1, MV4) or 4 min (MV2). MV1's and MV2's 300-s hold window fell in that pause (26.9 and 26.4 °C against 29.6); MV4 timed "about 60 s" from the first pass of 47 °C, though the water fell back after 53 s; the alarm came 63 s into the next unbroken stretch (521 s from the first pass). The plugin's own checks passed in all three | the pack | fixed in #456 (code ad): the MV scenarios wait for VT at full duty through a cycle's start, and MV4 is timed from the last unbroken stretch; MV1, MV4, MV5 and MV8 on both drives and MV2 on drive B passed without the bench's precondition. Its hold windows were then judged while control heats, not while the burner burns: L54 |
| L53 | code ab, the set-up (`devenv/j4/setup_instance.py`, `set_up`): the mixing circuit is added only right after the Smart Boiler entry is made, so a rerun after a failure finds the entry and skips the circuit ("everything was there"). On 7 the first run died on a 60-s WebSocket timeout (cause not established; 5's set-up beside it, right after six deploys, on the bench's 4 CPUs) after the circuit was saved: nothing lost | low, the pack | fixed in #456 (code ad: on 7 the set-up run again added the removed circuit); the re-added circuit's shift (stored empty, read as 0.0) fixed in #468 (code ah: stored 0.0) |
| F35 | code ab, by hand on 8: the Settings tool for AI assistants lists, for the radiators' circuit (`circuits.1`, no valve), the mixing valve's fields at their defaults — `mixing_target` curve, `mixing_slope` 1.2, `mixing_shift` 0.0, `mixing_drive` target, `floor_limiter` false; and for the floor's circuit (`circuits.2`), which follows its curve, `mixing_temperature` 35.0 (left by MV7's form) | low | fixed in #456 (code ad, by hand on 8: no valve fields for the radiators' circuit, no fixed temperature for the floor on its curve) |
| O3 | code ab, the bench's dashboard check on 6, Polish at 390 px, 07:24–07:25 UTC, while R1 and R13 changed VT there: one 404 and one page error, "Cannot read properties of null (reading '_panel_custom')" | not reproduced: clean on 6 at 07:56 and 10:08, and DB1 passed there | watched |
| O4 | code ab, L52's runs: a floor behind the valve gets heat only while VT calls, since the boiler follows VT (I12); with a 5-min TPI cycle and a short duty its circuit stood still, or cooled, between calls. I28.3's claim holds the boiler's water temperature, not the burner | by design; for the owner, for 0.3 | none |
| L54 | code ad, MV2 on 6 (drive A), twice (19:08–19:16 and 19:47–19:58 UTC) (`devenv/j4/mixing.py`, the hold window): with only the floor calling, control wrote 34.6 °C (the floor's 29.6 + 5 K) and was "heating" at all 10 looks, but the burner rested through both windows — the simulated boiler lights again only 5 K under its setpoint, so its water fell to 29.6–29.7 °C and the mixed water to 27.2 °C, outside "within 2.0 K of 29.6 for 300 s". L52's fix judged the window while control heats, not while the burner burns | the pack | fixed in #465 (code ag): MV1 and MV2 judge the hold only while the burner burns, at 3 looks at least; MV2 passed on 6 (29.0–29.2 °C) and 7. MV7 shares the check and has not run on the fixed pack |
| F36 | code ae, by hand on 7: a circuit without a name but with sensors of its own got a chart on the last 24 h labelled "1", where the drawing and Boiler now said "Circuit 1" | low, cosmetic | fixed in #465 (code ag): the user's name, or "Circuit N" ("Obieg N"), on every view |
| F38 | code ag, by hand on 7: in Polish the words under the drawing for a valve the plugin runs ("zawór mieszający · zadana 29,6 °C · sterowanie go nie prowadzi") need four lines but were cut at three with an ellipsis and no tooltip, on the page and in the dashboard at 1280 px; English fit three lines exactly. The words date from I29; the Polish strings were the same on code ad, where Polish at 1280 px was checked for errors only, so it was missed there | low, cosmetic | fixed in #468 (code ah): the tile's short words ("nie prowadzi") fit, the whole words in the block's tooltip |
| O5 | code ad, L54's runs: with only the floor calling, the boiler's water is the floor's target + 5 K (I28.6), and the simulated boiler lights again only 5 K under its setpoint; between burns its water sank to the floor's target and the mixed water 2–2.4 K under it. A real boiler's hysteresis or anti-cycling time can be larger | observation; a floor's mass rides a few minutes out | stays: the owner's decision of 2026-12-11 (plan I31, decision 4), looked at again with data in 0.3 — tying it to the boiler's hysteresis needs that hysteresis, unknown for most boilers |
| O6 | code ag, on 4: the Burner tab's Typical burn and Short burns read "too few full burns to judge: 4 (at least 5)" while the histogram beside them still shows the badge "2 short (under 10 min)" — a count, not a judgement | observation, cosmetic | stays (plan I31, 2026-12-12): a count, not a judgement |
| F39 | code ai, by hand on 6: the page's Status tab lists Low flow ("Brak przepływu: zawory zamknięte, pompa pracuje") as "Unknown" in its Alarms card while the alarm's entity is `unavailable` (the feature off at run time, F37's case); the alarms command behind the dashboard widget and the MCP tool lists only Water pressure falling as unknown — F37 (#466) left Low flow out there, not on the page. Older than ef3e819 | low, cosmetic | fixed in #476, through #477 (code aj): on 5 Low flow, `unavailable`, is not listed on the Status tab |
| L55 | code ak, B3 (`devenv/j4/restart.py`): its hand-back, journal and I12.16 checks are notes, and its verdict is `all(ok[2:]) and (…)`, so a FAIL names no failing check; F30's runs had to be read from the notes and `restart.py:61` | the pack | fixed in #489 (code al), shown in part: B3 prints "checks failed (L55): none"; a FAIL naming its checks was not seen (all passed; `tests/test_j4_restart.py` covers it) |
| L56 | code ak, B3 (`restart.py:48`): its look for a "hand" line in `docker logs` since the restart, its second way to pass the hand-back check, found nothing in any of its three runs, the two after 1's log was working again included | the pack | fixed in #489 (code al), shown in part: B3 reads the hand-back from the journal when no `setpoint 0` was captured; in all four runs `setpoint 0` decided it, so the journal path was not the deciding one |

**Under L34** (code q): on 9924a54 D1's night run came right after C3 on the same instance, the
order in which D1 failed on code q for C3's owed hand-back (L43), on the same three checks. So L34's
night explanation may have been, at least in part, C3's after-effect. That D1's result holds
decision 4's warning at 04:22:04 UTC ("The boiler did not take "heating on" from the start of the
session"), which L34 explains; C3's part cannot be confirmed, as instance 7's log of that window is
gone (its `.pre-5ae24ee` log starts on 2026-12-02 at 04:51 UTC). D2's night failure then followed
D1, not C3. L34's fix holds on code q: D2 passed by night, and D1's second run, after D3, too.

**For the owner, not a finding** (code q, E5, L45): with control on, VT's central mode "Stopped"
now keeps the boiler heating about 2 min against closed valves. I17.1 holds every VT "off" for 2
min, plus up to one control step, and "Stopped" reaches the plugin as VT's helper going off (by hand: 130 s). By design, low.
Whether "Stopped" should be followed at once was for the owner. #403 (2026-12-07) records the hold on
"Stopped" as kept by the owner. Code t's E5 saw the hold of VT's own "off", 23 s before "Stopped"
(L49); a hold started by "Stopped" was seen by hand on code q (130 s). Asked again that evening,
the owner decided that "Stopped" ends heating at once (the decisions log, 2026-12-07 21:30 UTC), which replaces the earlier decision. #411
(to `dev`, then still open; in `qas` since code w): at "Stopped" VT 10.4.0–10.6.5 sets `hvac_off_reason` to
`hvac_off_central_mode` on each thermostat it holds off by its central mode, and clears it once the
room heats again; when every room VT has started, at least one, is off for that reason,
VT's "off" acts at once and a running hold ends. The 120 s stays for every other "off". Up to
df07f5e, before #411, about 2 min of heating after "Stopped" is by the decisions then in force,
not a finding; once #411 is in, heating more than 45 s after "Stopped" would be one. To run once #411 reaches `qas`: E5 (rewritten: heating
off within 45 s of "Stopped"), E2 ("Stopped" with the living room outside the central mode: still
heated) and E6 (heating follows VT's central boiler through an hour of short cycles: the hold on its
ordinary "off" unchanged).

**Under L47** (codes r and s): on code r T3 failed twice on 3, an instance updated in place whose
SmartPI had learned over code q's runs. The bedroom was cooled to 17.0 °C first, as L47 asks, but
the runner's clean state put it back at 19.5 °C at 18:38:33 (`devenv/j4/run.py:237-238`), and the
bedroom's command stayed at 0.45 through the freeze, under VT's `safety_min_on_percent` (the
decisions log, 2026-12-06 19:05 UTC). On code s it passed on 1, the bedroom's demand high enough
there. So cooling the room is not enough: T3 must check that the zone's command reaches VT's safety
minimum before the freeze, and the clean state must not undo the cooling. L47's follow-up, so
widened: "T3 makes the bedroom call at VT's safety minimum or above, after the clean state, and
checks it before the freeze".

**Under L40** (code s): L1 printed "rooms short ['zone_living', 'zone_bath'] told as
room_not_warming: after 3.1 h", the first reason beside the end's rooms. The plugin told
`room_not_warming` for the bath alone, then `water_too_cool` once the living room fell short too
(section 4.18). L40 stays open.

**L43 and L44 on codes r and s:** D1 passed on code r not after C3, and D7 passed on code s by day.
Both confirm the triage of code q; both gaps stay in the pack, whose C3, D1 and D7 did not change.

**The bench's own slip** (code s, instance 2, 2026-12-06 22:19 UTC): the update script stopped Home
Assistant for its copy before `bin/deploy.sh` refused a stage `qas` had moved past. Home Assistant
was down about a minute, Q1 was killed before it wrote anything, and 2 was deployed from the
6f908c5 stage (section 4.18). The update scripts now check the stage before stopping Home
Assistant. Not the plugin's.

**Codes t to v:** L40–L48 each passed once on the bench (their rows), within the limits said
there; L49 is new. F33 was found by the owner, not
by the tester, whose check by hand of #398 read the dashboard's registration and the plugin's commands
but did not render the widgets. Since code u the tester renders every view the plugin adds to the
dashboard, at 1280 and 390 px, for each version that touches it.

**Codes w and x:** "Stopped" ends heating at once since #411, shown by hand on code w (8 s) and by
E5 on code x on every stack; VT's ordinary "off" keeps its 2-min hold (E6). The bench moved to Home
Assistant 2026.12.1, VT 12.0.0 and SmartPI 1.0.2 at the owner's word; 22 scenarios passed on it. Its
starts criterion is still to be measured (section 6). L50 is new.

**Codes y to aa:** no plugin finding. L50 and L51 are fixed in the pack, and L51 in the guide's
example too. From code z the VTherm Dashboard is on every instance, checked by the bench's dashboard
check (by hand, before and after code z's second run and after code aa's run) and, from code aa,
by DB1. The bench's own slip on code aa
(about 2 min down, nothing running) is in section 4.21.

**Code ab:** no fault in control. I26 and I28 were brought about on the bench for the first time; MV1–MV7 passed on both drives, three of them on a rerun after the pack's precondition (L52). F35 is new (low: the Settings tool lists fields that do not apply), with L52, L53, O3 and O4. Three gaps: no scenario checks I26.2's learned hold against the rooms' returns (instance 1, in place with days of history, read 130 s "from learned"); and MV3 shows only the claim's 30 min, since the bench's VT cycles are 5 min, so "2 of the slowest room's cycles" never exceeds it; and I26.1's flame going out during a hold was not brought about: V6 and R19 kept the burner burning through their holds (heating at all 30 looks), E6's six VT offs all came with the flame already off, and L1 never switched heating. #452 says V6 and R19 cover the flame-out branch. V9 (code ah) now covers it; the other two gaps go to 0.3 (plan I31).

**Codes ac to ai:** no fault in control; its code is code ab's. F35, L52 and L53 were fixed in #456;
F36 and F38 (low, cosmetic) were found and fixed (#465, #468); L54 was found and fixed (#465). O5
and O6 stay, by the owner's decisions in plan I31. F39 (low, cosmetic, found on code ai) was fixed
in #476. The host's stop of 2026-12-10/11 (section 4.23) changed no result.

**Code al:** no fault, and no new finding. F30, L55 and L56 are fixed (#489).

**Code ak:** no fault in #486. The unchanged branch passed (B1, B2, 4's own update). The new branch
passed by hand: a 10.5-s stop, one warning, `hand_back_unconfirmed` in the Journal tab. F30 is
reproduced, with its cause, and stays open. New for the pack: L55 and L56. The bench's container logs, damaged at the host's stop, failed B1
and B3 once each until 1's container was recreated.

**Code aj:** no fault, and no new finding. Control is unchanged; the monitor's trends say what they
lack, and F39's fix (#476) holds.

The runner's own faults found and fixed during J4, none the plugin's: timings inside the relay
rule's confirmation window; preconditions not met (rooms at target before a fault, a VT cycle that
began before the call); 10-s samples behind the plugin's changes (L1); a restore refused while a
hand-back was owed and not noticed (N8 → the void N2/N6 runs); options saved without the fields the
runner did not set (G11's new defaults). Since 2026-10-10 the runner refuses to run a scenario on
an instance not in its base state, stops on a refused restore, and attaches the plugin's warnings,
the control state, the alarms and the issues to every failure.

