# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 3 to 5 December 2026, on the `qas` branch (commit 5ae24ee, the plugin code of 0.2.3-beta.4)**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- section 4.16 for this run, and section 5 for the starts;
- the findings F30, F31 and L38 to L40 in section 7.

The report of the tests before it is [`2026-12-03-test-report.md`](2026-12-03-test-report.md).

## In short

- **We tested what had changed, as you asked.** The version brought:
  - the 2-minute wait before following the room thermostats' "off";
  - the fix to the outdoor sensor after Fahrenheit;
  - the fixes for the two cases that had not come back on a second try;
  - fixes to the tests themselves.

  0.2.3-beta.4 was released while the tests ran. Its plugin code is the same as the code tested
  here; only the version number differs.
- **32 of the 35 tests passed.** Two failed and one could not run, as said below. None of them
  shows a fault that should hold the beta.
- **The 2-minute wait works, and it cuts the burner's starts.**
  - In a day at −5 °C the burner started twice under the plugin, against 39 times under the
    boiler's own regulation. The rooms were less than 0.1 °C warmer, about as in the last test.
  - Both starts came after the only two pauses longer than 2 minutes (125 seconds). Thirteen other
    pauses lasted 107 to 116 seconds, so the margin is thin.
  - What it costs was not measured: there is no gas meter on the test bench. By design the boiler
    keeps heating up to 2 minutes after the rooms stop asking.
  - So the starts now meet both parts of the rule, not only its absolute limit.
- **The fixes work:**
  - after switching Home Assistant to Fahrenheit and back, the outdoor sensor is no longer judged
    suspect;
  - control switching on just after a setting that blocks it did not come back, on every way
    of switching it we tried;
  - the test that saw the plugin give up the boiler one dropped command early now passes: it was
    the test's own setup;
  - the tests that failed last time because of the test pack now pass, except one that could
    not run (Z8).
- **The two tests that failed:**
  - a restart test (B3) failed twice, on different checks. The first time, "gives no heat" went on
    for a tenth of a second as Home Assistant came back (F30, below). The second time, the test did
    not allow for flame blips under a second, which the plugin's history copy drops (a fault of
    the test);
  - the test of the ignition counts (Z7) started from counts left by an earlier run, which it does
    not allow for. This part of the plugin has not changed since it passed last time.
- **Two small findings in the plugin, both low:**
  - once, "gives no heat" went on for a tenth of a second as Home Assistant came back, before the
    room thermostats had decided. It did not come back on a second try;
  - after a service resets the boiler's ignition counts, the plugin can miss one failed start (more
    if several arrive at once): the one that brings a count back up to its old value. This lasts a
    day for the alarm, and up to 7 days for the week's warning.
    This is on purpose, so that a gateway that shows 0 for a moment raises nothing. Whether to tell
    the two apart is for the coding session.

## What we tested

| Area | Result |
|---|---|
| Following the room thermostats' "off" after 2 minutes, on the gateway and on the relay | works |
| The burner's starts | within both parts of the rule: 2 starts in a day against 39 |
| Home Assistant in Fahrenheit and back | fixed: no false outdoor-sensor warning |
| "Control on" blocked by a setting, on every route tried | works |
| Another controller and dropped commands | works |
| Thermostats' decisions unknown or below VT's threshold | works |
| A restart: the hand-back, control back, the history copy | works; "gives no heat" on for 0.1 s once (not reproduced), and a test check to fix |
| The ignition counts | not shown again (the test's start); unchanged since they passed |
| The underfloor circuit's outdoor average | works |

## What needs a decision

- **These tests found no fault in the plugin that should hold the beta.**
- For the coding session, both low:
  - whether "gives no heat" should wait for the room thermostats' first decision after a start
    (F30);
  - whether the ignition counts should tell a service's reset from a gateway's momentary 0 (F31).
- For the test pack: leave flame blips under a second out of the restart tests (L38), start
  the ignition-count test from counts at zero (L39), and check the long burn's reason against the
  rooms it names (L40).
