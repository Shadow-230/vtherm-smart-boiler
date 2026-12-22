# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 22 December 2026, on the `qas` branch at commit 4d5c1657 (code as), on Home Assistant 2026.12.1, Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md).
The report of the tests before it is [`2026-12-19-ap-test-report.md`](2026-12-19-ap-test-report.md).

## In short

- **All 14 test runs passed**, on four test installations. We found no fault in what
  they reach. Some of the new safeguards cannot be brought about there (see below).
- **The new way of installing works.** The test installations now get the plugin straight from
  GitHub, and the tests check that before they start.
- **One small thing on the page, not new:** after the last room stops calling, the plugin keeps
  heating for up to three minutes in case a room calls again. That is by design. But the header
  still says "VT's central boiler asks for heat", while the drawing below it correctly says that no
  room calls.

## What we tested

| Area | Result |
|---|---|
| An outdoor sensor found stuck stays out of the heating curve after the plugin restarts, until its reading moves | works |
| No outdoor reading at all: the last value for an hour, then the last day's average, then back to the sensor | works |
| The outdoor cut-off with readings lost, and with the weather standing in | works |
| Home Assistant in °F | works |
| The mixing valve, driven by a target and by a position: normal work, water too hot, the sensor lost, the valve handed back | works as before, on both; the new safeguards are listed below |
| The boiler drawing: a room calls; no room calls while the burner burns; the burner out while the pump runs | works |
| The plugin in the VTherm Dashboard | works |

## What these tests could not show

The project's automatic tests cover these; the test installations cannot bring them about today:

- a mixing valve's controller that cannot go below the circuit's maximum;
- the notice about a valve that could not be handed back;
- the plugin itself finding a sensor stuck, which takes hours. We started from a stored finding.

We also did not look at:

- a sensor found reading too warm;
- the page's new reasons for a boiler that stands while rooms call, and the drawing with several
  circuits;
- the short bar on a narrow screen and the corrected Polish label;
- a boiler switched by a relay. The other four test installations, the relay one among them, got
  this version only after the tests; no test ran there.

## What is left

For the coding session: the header's sentence above, and a test that reads the new words on the
boiler drawing.
