# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 5 to 8 December 2026, on the `qas` branch (commit 69ece67, then the versions after it: b2881ce, 62aecf4, 6f908c5, d9e10d9, e31cbda, df07f5e, b1aa879 and 7a25dcf)**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- section 4.17 for this run, and section 5 for the starts;
- section 3 for the tests with wrong data that you asked about;
- the gaps in the tests, L41 to L47, in section 7;
- section 4.18 for the three versions after it, and F32 and L48 in section 7;
- section 4.19 for d9e10d9, e31cbda and df07f5e, and F33 in section 7;
- section 4.20 for b1aa879 and 7a25dcf and the newest Home Assistant, VT and SmartPI, and F34 in
  section 7.

The report of the tests before it is [`2026-12-05-test-report.md`](2026-12-05-test-report.md).

## In short

- **We ran everything again, because this version changes how the plugin talks to every kind of
  boiler connection.**
  - What the plugin writes to the boiler, what it reads from it, and its safety rules for each
    connection now come from device files, one per kind of device.
  - The version also brings time ranges on the Burner tab and the Overview, the Boiler page in the
    sidebar as a setting instead of a switch, and smaller changes to the page.
  - All eight test installations were set up from scratch. Two new tests try the device files
    for EMS-ESP and for ESPHome.
- **Of the 104 tests, 99 passed, four of them on a second try.**
  - Four were not run on purpose: they test features that no longer exist.
  - One failed (E5), because the test looks too early; see below.
  - The last two tests of the comfort correction passed (Q5 and Q6), and so did the weekly warning
    about failed ignitions (Z8), a day after the test before it — the first time the test pack ran
    it to the end.
- **No fault found in the plugin.**
- **Every kind of connection works from its device file:** the gateway with a wall thermostat, the
  gateway alone with a hot-water tank, the relay, and the boiler's own entities.
  - EMS-ESP: its setpoint lapses after a minute if nobody writes it. The plugin kept it alive,
    sent "off" as 0, and at the hand-back let it lapse, as the device file says.
  - ESPHome: after the device restarted and forgot the setpoint, the plugin wrote it again.
    "Off" went by the heating switch, never as a setpoint of 0.
  - One check in the ESPHome test is worded too strongly: it says the hand-back is confirmed,
    but on a single entity the plugin can only show it "unverified". This is by design; the
    test's wording should change.
- **The four tests that passed on a second try failed the first time because of the tests:**
  - one reads the same value twice and saw it change in between;
  - one ran right after a test that leaves the gateway disconnected, with the boiler's hand-back
    still pending. The same order failed once before, on 2 December, and was put down to the
    night then; the night may not have been the only cause;
  - one ran at night, when the wall thermostat does not ask for heat, and the test does not make
    it ask. The plugin then rightly gave the boiler back;
  - one froze a room's thermometer while the room was warm enough. Versatile Thermostat then
    rightly does not go into its safety mode, so there was nothing to see.
- **The one that failed (E5) shows a choice for you.** When Versatile Thermostat is set to
  "Stopped", the plugin keeps the boiler heating for about 2 minutes, because since the last
  version it waits 2 minutes before following the thermostats' "off". Checked by hand: 130
  seconds. The test looks after 50 seconds. This test should have been run on the last version
  too; we missed it.
- **The time ranges work**, checked by hand: today's and yesterday's burns add up to the last 24
  hours and to the 7 days, and a range that ends before it starts, or lies in the future, is
  refused. The test of the page does not ask for ranges yet.
- **The sidebar setting works:** the page was hidden and shown again without reloading the plugin and without
  the plugin letting go of the boiler. After an update from the betas, the page stays in the
  sidebar. We could only try a sidebar that was on before the update.
- **The long burn is explained correctly:** with one room alone short the plugin names that room;
  once more rooms are short it says the water is too cool.
- **The burner's starts:** in a day at −5 °C (6 to 7 December) the burner never stopped under the
  plugin, against 38 starts under the boiler's own regulation. Both parts of the rule are met, and
  the rooms were 0.07–0.09 °C warmer. Five pauses of Versatile Thermostat lasted 126 seconds and did
  not stop the heating: the plugin checks its 2-minute wait at its own steps, so a pause just over
  2 minutes may or may not end the heating. This can only lower the starts. What it costs in gas
  was not measured: there is no gas meter on the test bench.
- **Your question about tests with wrong data.** We read the automated tests and ran nothing, as
  you asked.
  - Missing data (a sensor gone, a value unavailable, an empty file) is tested well everywhere.
  - Wrong data is tested well where it is first read, less where it reaches the control of the
    boiler.
  - Mixed-up data (two settings pointing at the same thing, values swapped) is the weak spot.
  - We found 14 gaps. In 7 of them the plugin itself should change, not only its tests. The most
    important: if the settings are filled in a certain order, the heating setpoint can be set to
    the same entity as the hot-water setpoint, and the plugin would then write heating water
    temperatures into the hot-water setting.
  - You told us the coding session is already writing these tests.

## What we tested

| Area | Result |
|---|---|
| Setting up from scratch, every kind of boiler connection | works |
| Writes, readings and safety from the device files, on every connection | works |
| EMS-ESP and ESPHome (new tests) | works; one test's wording to fix |
| Control: safety, the boiler's faults, a lost link, other controllers, restarts | works (three first-try failures were the tests' own) |
| "Stopped" in Versatile Thermostat | the boiler stops after 2 minutes, as designed; the test to fix; a choice for you |
| Time ranges on the Burner tab and the Overview | works (by hand) |
| The Boiler page in the sidebar as a setting | works |
| Updates from the betas | works |
| The heating curve, the comfort correction, the long burn | works |
| Hot water's "heat now" and the ignition counts | works |
| The burner's starts | within both parts of the rule: 0 starts in a day against 38 |

## What needs a decision

- **These tests found no fault in the plugin.**
- For you, low: should "Stopped" in Versatile Thermostat stop the boiler at once, rather than after
  the 2 minutes the plugin waits for any "off"?
- For the coding session: the tests with wrong, missing and mixed-up data (being written), and the
  seven gaps where the plugin itself should change — first the heating and hot-water setpoints on
  one entity.
- For the test pack: seven fixes (L41 to L47) — the ESPHome test's wording, a value read twice, a
  test that must restore the gateway, the night test that must make the wall thermostat ask, the
  "Stopped" test's wait, ranges in the page's test, and a room that must ask for heat before its
  thermometer is frozen.

## The three versions after it (6 and 7 December: b2881ce, 62aecf4 and 6f908c5)

### In short

- **Three more versions came while the run above was finishing. We tested what each one changed,
  not everything again.**
  - b2881ce brings the tests with wrong, missing and mixed-up data you asked about, and the fixes
    they found. The heating setpoint can no longer be set to the hot-water setpoint's entity. A
    broken device file is reported, and the plugin only watches the boiler until the file is good
    again. New warnings tell you when the flow and return sensors look swapped, or when the outdoor
    sensor looks like it is indoors.
  - 62aecf4 changes what the monitor tells you. The long burn keeps one explanation instead of
    switching back and forth. A new sensor, "Curve water now", shows the water the heating curve
    asks for right now. The journal says why the plugin started and stopped. It changes nothing in
    what the plugin sends to the boiler.
  - 6f908c5 only gives the heating curve card on the Overview a row of its own. We put it on test
    installation 8 for you to look at; there is nothing for the tests to check.
- **b2881ce: of 27 tests, 25 passed and 2 failed. Neither failure is a fault of this version.**
  - The new test of a broken device file passed. The plugin named the file and the problem, gave the
    boiler back, took nothing until the file was good again, and then carried on as before.
  - The test of a room thermometer that stops updating failed twice, on the same test fault as last
    time: the room did not ask for enough heat, so Versatile Thermostat rightly did not react. It
    passed on the next version, on another installation.
  - The test with US units (°F) failed because of an old fault we found (below). Its °F readings
    worked; its alarm checks failed on that fault (F32).
- **62aecf4: all 16 tests passed.**
  - In a 6-hour test the long burn's explanation changed once, when a second room fell short. On
    69ece67, it went back and forth between its two explanations.
  - One test of the comfort correction took 6.4 hours instead of 5.5, because the correction started
    later. It ended as before.
  - The night test that failed last time passed in the morning, as we expected: at night the wall
    thermostat does not ask for heat.
- **Checked by hand:**
  - the warning about a room thermometer that stopped updating came and went with the test on
    b2881ce; on 62aecf4 that warning no longer appears, as planned (the plugin now names such a room in its
    explanations; that part is shown only by the automated tests);
  - the new warnings for swapped sensors and an indoor outdoor sensor never came falsely, on any
    installation;
  - "Curve water now" showed the same water the plugin sent to the boiler;
  - the time ranges still add up.
- **One small fault found. It is old, not from these versions (F32).** If the outdoor sensor and
  the weather forecast change at the very same moment and then both stay still for 12 hours, the
  plugin wrongly decides that the outdoor sensor is stuck. It warns you and heats by the forecast
  instead. In a real home that is rare; in our simulator both change together. It has been like
  this since September. A simple fix is proposed to the coding session.
- **Our own slip.** Updating one test installation, our script stopped Home Assistant before
  checking that it had the newest version, and the update was refused because a newer version had
  just arrived. Home Assistant was down for about a minute, nothing was sent to the boiler, and the
  test started again. The script now checks first.
- **Not tested on the bench:** one fix makes the plugin count a gateway's MQTT message only when it
  holds a value. The test bench has no MQTT broker, so only the automated tests cover it; a gap in
  the test pack (L48).
- **The burner's starts were not measured again:** nothing in these versions changes how the burner
  switches on and off.

### What we tested

| Area | Result |
|---|---|
| b2881ce: a broken device file (new test) | works |
| b2881ce: restarts, reloads, a lost gateway, refusals, hot water, "heat now" | works |
| b2881ce: the relay, the boiler's own entities, EMS-ESP, ESPHome, the gateway alone with a tank | works |
| b2881ce: US units | the °F readings work; the alarm checks failed on an old fault (F32) |
| b2881ce: a room thermometer that stops updating | the test's own fault again; the plugin's warning came and went (by hand) |
| 62aecf4: the journal, updates from the betas, the sidebar setting, the device-file test | works |
| 62aecf4: the comfort correction, the long burn and its one explanation | works |
| 62aecf4: "Curve water now", the time ranges, the retired thermometer warning | works (by hand) |
| 6f908c5: the curve card on a row of its own | on installation 8 for your look |

### What needs a decision

- **These versions brought no new fault.** F32 is old and low.
- For the coding session: F32's fix, so that a forecast change at the very moment the outdoor
  sensor last changed no longer counts.
- For the test pack: the frozen-thermometer test again (the room must ask for enough heat, not only
  be cooler), and a test for MQTT messages, which needs a broker on the bench (L48).

## The three versions of 7 December afternoon and evening: d9e10d9, e31cbda and df07f5e

### In short

- **What these versions brought:**
  - d9e10d9 brings the plugin into the VTherm Dashboard: widgets, a Boiler tab and the settings.
  - It also gives AI assistants seven read-only tools with the boiler's data, and fixes the old
    fault F32.
  - Its test pack gains the nine changes we asked for: eight fixes to its tests and the missing
    test for MQTT messages.
  - e31cbda is the dashboard's new look, after your remarks.
  - df07f5e joins the dashboard's "Boiler now" and "Installation" into one card.
  - At your word we tested what each changed, not everything again.
- **d9e10d9: all 13 tests passed on their first run.**
  - Each of the nine changes passed once. The tests that failed for their own reasons last time
    now pass. The night case of the refused setpoint was set up by hand by day.
  - "Stopped" in VT: the heating ended 2 minutes after VT stopped calling. This time VT had stopped
    calling 23 seconds before "Stopped" was pressed, so the test did not show "Stopped" itself
    starting the wait. On an earlier version, by hand, the heating ended 2 minutes after "Stopped".
    The test must make VT call at that moment; that goes to the test pack (L49).
  - You have since decided that "Stopped" ends the heating at once. The change is written and
    waiting to be merged; we test it once it reaches `qas`. Until then the 2 minutes after "Stopped" are as decided before, not a fault.
  - The new MQTT test passed. A message without the value no longer counts as a fresh reading. After
    10 minutes of such messages the plugin says the value is too old, and one good message makes it
    fresh again.
  - The outdoor-sensor test passed. The situation of F32 did not arise on a fresh installation, so
    F32's fix is shown only by the automated tests.
- **The dashboard and the AI tools, by hand:**
  - The dashboard loads the plugin.
  - The seven AI tools answered, each with data and no error. We set them up on one test
    installation, tested them and removed them, as you asked.
  - The dashboard itself we did not look at in time. You did, and found two of the plugin's widgets
    broken (F33) and the look poor. Both went to the coding session.
- **e31cbda:** we looked at every view of the plugin in the real dashboard, on a wide screen and at
  phone width.
  - Both widgets now show (F33 is fixed).
  - Nowhere is there an error.
  - We checked the look against your remarks: framed cards, a smaller drawing, descriptions that wrap, "Obieg 1"
    with what it is, one choice of time range, the plugin's tab before "VT add-ons".
  - Two small things are left: the drawing's labels are tiny, and one tile of the Burner tab can show
    "—" beside a chart with three short burns, with a note explaining why.
- **df07f5e:** "Boiler now" is one card with the drawing.
  - Side by side on a wide screen, one under the other on a phone. No error.
  - The old "Installation" widget is gone without leaving an empty space.
  - One thing may puzzle: "Pokoje wołają 0 z 3" can stand beside "Obieg 1 bierze ciepło" with the
    burner on. We checked it: it happens in the 2 minutes after VT stops calling. It is right, but
    may confuse; we pass it to the coding session.
- **One fault found, F33: found by you, not by us, and already fixed.** From now on we look at the
  dashboard in a browser for every version that changes it.
- **Not tested:**
  - the rest of the test pack (no change there);
  - the burner's starts (nothing changes how the burner switches);
  - F32's case live, which takes 12 hours of a still outdoor temperature.

### What we tested

| Area | Result |
|---|---|
| d9e10d9: the eight test fixes (a lost gateway, a refused setpoint by night, "Stopped", the frozen thermometer, the page's time ranges, "heat now" after a crash, ESPHome, the long burn's cause) | works, each passed once; the "Stopped" test shows a new gap (L49) |
| d9e10d9: MQTT messages without the value (new test) | works |
| d9e10d9: US units and the outdoor sensor (F32) | works; F32's case did not arise |
| d9e10d9: the VTherm Dashboard and the AI tools, by hand | the tools work; two widgets broken (F33) |
| e31cbda: every dashboard view, wide and phone width | works; F33 fixed; two small things |
| df07f5e: "Boiler now" with the drawing | works |

### What needs a decision

- **These versions brought one fault, F33, already fixed.**
- **Decided by you:** "Stopped" in VT ends the heating at once. The change is written and waiting
  to be merged; once it reaches `qas` we repeat the three "Stopped" and VT-off tests.
- **For the coding session:** the wording of "Pokoje wołają 0 z 3" beside "bierze ciepło" during
  VT's 2-minute wait, and the drawing's tiny labels.
- **For the test pack:** the "Stopped" test, the new one included, must check that VT calls and
  the heating is on when "Stopped" is pressed (L49).
  F32's live case can come in the next full run.

## The night of 7 to 8 December: b1aa879 and 7a25dcf, and the newest Home Assistant, VT and SmartPI

### In short

- **"Stopped" in VT now ends the heating at once, as you decided.**
  - We tested it by hand with the heating on: the heating ended after 8 seconds. Before, it took about 2 minutes.
  - VT's ordinary "off" still waits 2 minutes, as it should.
- **The automatic "Stopped" test first passed without proving anything,** because the boiler was not
  heating when "Stopped" was pressed. The next version fixed the test: it now makes the boiler heat first, and it passed on every version.
  It still judges "off" by the plugin's own state; we read the boiler's switch going off from the
  records (5 to 13 seconds). A small gap in the test (L50).
- **One small fault (F34) was found and fixed:** the Burner tab said that 8 burns were cut by the time
  shown, when 7 were cut by restarts of Home Assistant. It now names each cause.
- **The test installations now run the newest versions,** as you asked: Home Assistant 2026.12.1, VT
  12.0.0 and SmartPI 1.0.2. Each change was tried on one installation first; every installation kept
  a copy of its state.
- **On the new versions, 22 tests ran, chosen for what touches VT, SmartPI and Home Assistant. All
  passed:**
  - restarts;
  - VT's settings and "Stopped";
  - rooms that disappear, a broken thermometer, an open window, VT's safety mode;
  - US units;
  - the comfort correction;
  - 3.5 hours of control.
  - The dashboard and the Boiler page show no error.
- **Two things to note on the new versions (one run each, cause not looked into):**
  - The rooms asked for heat differently: VT changed its decision 9 times in 3.5 hours, against 24
    in the last run before.
  - In the safety-mode test the bedroom asked for 58 % where it asked for 100 % before. Still
    enough for the test.
- **Not tested on the new versions (84 of the 106 tests), among them:**
  - the relay;
  - the gateway's faults;
  - the hot-water tank;
  - three corrections;
  - the burner's starts; worth measuring on the new versions.

### What we tested

| Area | Result |
|---|---|
| b1aa879: "Stopped" at once, by hand with the burner on | works: off after 8 s |
| b1aa879: the "Stopped" test, a room outside VT's central mode, VT's ordinary "off" | works; the "Stopped" test proved nothing (fixed next) |
| b1aa879: the dashboard's drawing and the Burner tab | works; one wording fault (F34) |
| 7a25dcf: the "Stopped" test fixed, F34 fixed, 12- and 24-hour times | works |
| The newest Home Assistant, VT and SmartPI on every installation | works |
| 7a25dcf on the new versions: 22 tests | all passed |

### What needs a decision

- **No fault was seen in what the plugin does with the boiler, in what was run** (22 of the 106
  tests on the new versions). F34 was a wording fault, already fixed.
- **For the test pack:** the "Stopped" test should read the boiler's own heating switch going off
  (L50).
- **Worth doing next:** the burner's starts on the new versions, and the tests not run here.
