# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 30 November 2026, on the `qas` branch (commits 478f7da and 65d4f8d)**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- sections 4.13 and 4.14 for these runs;
- the findings F26 to F28 and L27 to L29 in section 7.

The report of the tests before it is [`2026-11-29-test-report.md`](2026-11-29-test-report.md).

## In short

- **We tested what had changed, as you asked.** There were two code versions:
  - 478f7da: the second and third betas — beta.2 had been released without a run on the test
    Home Assistants. They brought the setup in two parts, the underfloor question, the curve by
    slope and shift, the outdoor stand-in, hot water from the boiler's own entities with a
    built-in "heat now", Home Assistant's own units, a lighter start, and the sidebar settings;
  - 65d4f8d: the fixes after the first run, the values and advice taken from published sources,
    and the test scenarios the first run asked for.
- **The update from an earlier beta works.** We updated test installations in place from beta.1
  and from beta.2, as a user would:
  - control waits until each circuit answers the underfloor question, and a repair says so;
  - the old curve is converted;
  - beta.2's hot-water entity is left behind without harm;
  - at the start the plugin writes to the boiler only what the earlier version still owed it: a
    hand-back, or the release of a modulation cap.
- **The lighter start works.** The first start after the update reads the history once (about 40
  seconds on the test data). Every later restart or reload takes the plugin's own copy in a
  fraction of a second, and the Boiler page shows the same figures.
- **"Heat now" put the hot-water setpoint back in every case we tried** (each once or twice):
  - after a normal run;
  - after Home Assistant was restarted, or crashed, in the middle of a run.

  When the boiler does not confirm the return, the plugin tries three times, three minutes apart,
  then gives up and raises a repair naming the value to set by hand. The 30-minute pause and the
  limit of 5 runs a day hold.
- **The first version, 478f7da, had two faults, both fixed and shown fixed in 65d4f8d:**
  - for a straight curve, the converted curve gave up to 1.7 °C cooler water on the coldest days
    (−20 to −25 °C) than before; it is now never cooler there;
  - with a boiler controlled through an entity that takes back its own value, handing it back
    logged an error and raised a false "another controller holds the boiler" repair; it is now
    quiet.
- **Also checked and fine:**
  - a zone left outside the boiler on purpose;
  - the sidebar settings applied without a reload;
  - the warning when the wall thermostat is set below 18 °C (now the WHO's lowest indoor
    temperature);
  - the outdoor sensor's loss (the last reading held one hour, then the day's mean);
  - the boiler's ignition counters.
- **Things in the test pack to fix, not in the plugin:**
  - two new scenarios compare names the plugin's diagnostics hide on purpose. So a VT thermostat
    over two other thermostats in one room was seen only through the count of rooms, which was
    right;
  - one check before a simulated crash failed twice and is still to be explained; the crash itself
    was handled right;
  - the test of the comfort correction lowering the water did not show its full step in either
    version. In the first, the simulated rooms did not stay warm enough; we stopped it after 5 hours.
    In the second, the rooms held near their setting most of the time, but the very hot water made
    the burner start about 12 times an hour, and the plugin deliberately waits while the boiler
    starts more often — likely what held it. The correction began (−0.19 °C), came back when a
    room got cool, and stayed within its limit;
  - the test of the week's ignition warning read the wrong part of the history and did not run. We
    made its steps by hand the next day, and the warning came as it should.
- **One cosmetic difference:** after a reload, a burn on the Boiler page can move by less than a
  second, because the copy keeps whole seconds.

## What we tested

| Area | Result |
|---|---|
| Updating from beta.1 and beta.2 | works |
| The curve converted at the update | fixed: never cooler on cold days |
| The first setup in two parts, the boiler's questions, VT's thresholds | works (finishing the setup later was not tried) |
| A lighter start: the plugin's own copy of its history | works (a burn may move by under a second, cosmetic) |
| "Heat now" with its limits, restarts and crashes | works (one test check before a crash to explain) |
| The outdoor sensor lost | works |
| Hot water on the Boiler page | works |
| Home Assistant in °F | works |
| A zone outside the boiler, a VT thermostat over two others | works as far as seen (three test checks to fix in the pack) |
| The sidebar settings | works |
| The wall thermostat's warning below 18 °C | works |
| The ignition counters | works (the week's warning checked by hand on 1 December) |
| The hand-back through an entity that takes back its own value | fixed: no false error |
| The comfort correction trimming the water below the curve | begins and comes back as designed; its full step not shown (the test's setup) |

## What needs a decision

- The 1-second difference in the history copy (F28): round the copy's times, or let the test
  compare within a second. Cosmetic either way.
- These tests found nothing in the plugin that should hold a release. Still open: the comfort
  correction's full step (a new test setup is on `dev`) and the test check before a crash (to
  explain).
