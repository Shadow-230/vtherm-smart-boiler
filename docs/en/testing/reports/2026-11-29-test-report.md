# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in a real Home Assistant, 27 to 29 November 2026, on the `qas` branch (commits 01ef0a6 and bc1c71f)**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- sections 4.11 and 4.12 for these runs, and section 5 for the starts;
- the findings F22 to F25 and L20 to L26 in section 7.

The report of the tests before it is [`2026-11-24-test-report.md`](2026-11-24-test-report.md).

## In short

- **We tested what had changed, as you asked.** There were two code versions:
  - 01ef0a6: Versatile Thermostat (VT, which runs the rooms) now decides when the boiler heats, through a helper switch the plugin follows; the plugin takes its rooms from VT, no longer pauses SmartPI's learning, no longer protects against frost itself, and has a new sensor "Gives no heat"; and the corrections from the literature (the comfort correction's pace, a slower outdoor mean for underfloor heating, an optional modulation cap, the boiler link that no longer chatters, the monitor's figures);
  - bc1c71f: the fixes after the first version's tests, and new test scenarios.
- **The first build did not work at all.** On a real VT the plugin always said VT's central boiler was not set up, so control never started. It was fixed the same day and shown fixed.
- **The first version, 01ef0a6:** 48 of 51 scenarios passed; of the 12 checks by hand 10 passed, one could not be shown and one failed. It had two faults and one costly behaviour:
  - the outdoor temperature the heating curve uses (an average over 3 or 12 hours) started again from the current value at every restart or settings change, so after a restart on a mild day underfloor heating would get cooler water at once;
  - when VT switched its helper off for a moment — a fraction of a second to half a minute, between its own cycles — the plugin stopped the burner at once. In the starts test 23 of the 52 burner stops came from that;
  - a reason was shown wrongly (small).
- **The second version, bc1c71f, fixes all three.** The average now survives a settings change, switching control and a restart (shown for the 3-hour average; the 12-hour one uses the same code). A short "off" from VT no longer stops the burner: the plugin waits 30 seconds before following it. The reason is right.
- **The boiler's starts stay within the rule** (first version, VT's 15-minute cycle, −5 °C): 2.2 starts an hour against 1.6 for the boiler's own regulation (×1.33), but with burns of about 12 minutes, which the rule allows. 23 of the 52 burner stops came from short "off"s from VT; whether the second version, which ignores them, starts the boiler less was not measured.
- **Two things in the test setup were wrong, not in the plugin:** VT's thresholds left at their defaults switch VT's central boiler off for good (now in the documents), and the new setup script does not set the bathroom window up fully (fixed by hand for the test).
- **One new test could not show what it should:** the comfort correction lowering the water below the curve needs every room comfortably warm, and the simulated rooms never were.

## What we tested

| Area | Result |
|---|---|
| VT deciding when to heat: heating follows VT's helper in every setup (gateway, relay, the boiler's own entities, a stand-alone gateway) | works |
| What blocks control: no helper, VT's commands on something else, VT's central boiler not set; a room VT does not count | works: each shown, most with a repair message |
| An older installation updated: the messages about frost protection and the rooms, then working once VT is set | works |
| "Gives no heat": off when no room calls, on with the reason when VT does not call, during VT's delay, for hot water, for a boiler fault; not on during a restart | works |
| VT's own start delay | works (VT itself sometimes waits longer than set) |
| VT's decision unknown (the helper neither on nor off) | works: handed back to the wall thermostat, or heating off without one; the message after 10 minutes |
| The boiler link lost twice within an hour: the second time the plugin waits 10 minutes | works |
| The comfort correction raising the water when rooms stay cold, its limit and warning; one room that cannot get warm | works |
| The average outdoor temperature for the curve (3 hours; 12 hours with underfloor heating) | works; since the second version it also survives restarts and settings changes (shown for the 3-hour one) |
| A short "off" from VT | handled since the second version (before, it stopped the burner) |
| The modulation cap | works: set while heating, released for hot water and when control goes off |
| A room's thermometer failing; a window opening | works (second version) |
| The Boiler page: the number of rooms calling, the link to VT for an administrator only, no room names | works |
| 12 hours (first version) and 6 hours (second version) of control at −2 °C | works on the second version; on the first, 5 short "off"s from VT stopped the burner. Two rooms too cool with the default curve (known) |
| The starts against the boiler's own regulation, VT's 15-minute cycle, −5 °C | met on the rule's second part (about 2 starts an hour, 12-minute burns) |

## Not tested, and why

- **Scenarios whose code did not change** since they last passed.
- **The starts at +8 °C, with VT's 5-minute cycle, and on the second version.** You left them out.
- **The comfort correction lowering the water below the curve:** the test could not set up the warm rooms it needs.
- **VT's safety mode:** the simulator cannot make a sensor stop reporting while staying available.

## What needs deciding

- Whether to measure the starts once more on the second version: the 30-second wait could lower the extra starts a lot, and only a starts test shows by how much.
- The fixes for the test pack (the bathroom window in the setup script, the lowering test's setup) go to the coding session.
