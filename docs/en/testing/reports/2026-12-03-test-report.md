# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 1 to 3 December 2026, on the `qas` branch (commit 9924a54)**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- section 4.15 for this run, and section 5 for the starts;
- the findings F29, O1, O2 and L32 to L37 in section 7.

The report of the tests before it is [`2026-11-30-test-report.md`](2026-11-30-test-report.md).

## In short

- **This time we ran everything, as you asked.**
  - All eight test installations were set up from scratch, with this version's simulator.
  - Then all 102 test scenarios were run or tried, plus a day's count of the burner's starts.
    Five could not run, as said below.
  - The version brought the regrouped settings, the boiler diagnosis, the explanation of why the
    boiler did something, a Boiler page drawing one pump per circuit, and fixes to the tests
    themselves.
- **94 of the 102 passed**, five of them on a second try.
  - Four were not run on purpose: they test features that no longer exist.
  - One more (the weekly warning about failed ignitions) could not run because of a fault in the
    test itself. We made its steps by hand, and the warning came as it should.
- **The three that failed did not fail on what they test:**
  - one test starts looking a moment too late. The first time it ran it also met the small
    fault below;
  - in one, the simulated boiler no longer starts often enough for the test's condition;
  - in one, the test does not allow for a fix we asked for earlier: the outdoor average now
    survives a restart.
- **The comfort correction lowering the water below the curve worked for the first time** in a
  test. The test's new setup keeps every room just under its setting with the valves well under
  70 % open, and the correction came down by about half a degree.
- **One small new fault in the plugin:** after Home Assistant was switched to Fahrenheit and back,
  the plugin judged the outdoor sensor suspect for about half an hour and used the weather
  forecast instead. It then cleared by itself. Seen once; low weight.
- **Two cases did not come back on a second try**, so the coding session should look at them:
  - once, control switched on just after a setting that should block it, and ran the boiler for
    15 seconds before stopping;
  - once, the plugin gave up the boiler one dropped command too early.
- **The burner's starts stay within the rule's absolute limit** (at most 6 an hour, burns of at
  least 10 minutes). Its other test, at most 1.1 times the boiler's own regulation, is not met.
  - Under the plugin the burner started 2.8 times an hour, burning about 12 minutes each time,
    against 1.7 for the boiler's own regulation (1.6 times). The rooms were 0.1 °C warmer.
  - The difference is larger than last time, probably because of the test's setup: the test's
    heating curve is now 1.4 °C hotter than the boiler's own. This is not measured.
  - At the end of most of the room thermostats' 15-minute cycles, no room asked for heat for 18
    seconds to 2 minutes. The plugin waits 30 seconds before following such a pause, so 67 of
    the longer pauses stopped the burner.

## What we tested

| Area | Result |
|---|---|
| Setting up from scratch, every kind of boiler connection | works |
| The settings regrouped, the update from the betas | works |
| Control: safety, the boiler's faults, a lost link, other controllers, restarts | works (four first-try failures passed on a second try; one test's timing to fix) |
| The heating curve, the comfort correction and its trim below the curve | works (the trim shown for the first time) |
| The long burn and "water too cool", and the why | works |
| Rooms, windows, VT's safety mode, thermostats outside the boiler, a VT thermostat over two others | works |
| The relay and the writable-entity connections | works |
| Hot water, "heat now" and its limits | works |
| The ignition counters and the week's warning | works (the week's warning checked by hand) |
| Home Assistant in Fahrenheit | works, but the outdoor sensor is flagged for a while after switching back |
| The burner's starts | within the absolute limit; not within 1.1 times the boiler's own |

## What needs a decision

- **The 30-second wait before following VT's "off".** A wait of 2 minutes would have covered
  the pauses behind 59 of the 67 burner stops in the starts test. Whether the burner would then
  have kept burning was not measured. The cost: the boiler would keep heating up to 2 minutes
  after the rooms stop asking. Your call. The current rule follows VT after 30 seconds.
- **These tests found no fault in the plugin that should hold a release.** Still to look at:
  the small outdoor-sensor fault after Fahrenheit, and two first-try cases that did not come
  back:
  - control switched on just after a setting that blocks it, and ran 15 seconds;
  - the plugin gave up the boiler one dropped command early.
