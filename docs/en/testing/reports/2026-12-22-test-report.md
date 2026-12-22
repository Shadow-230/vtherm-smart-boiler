# Smart Boiler for Versatile Thermostat — test report

Status: history — in English only; added to with each test run until this version is released, then kept as it is. The current documents: [the documentation map](../../README.md).

**Tests of the version after 0.2.7, in real Home Assistant installations with a simulated boiler, gateway and house, 22 December 2026, on the `qas` branch at commits 4d5c1657, efc68e8c and 08f3334a, on Home Assistant 2026.12.1. The first two ran on Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0; the last on Versatile Thermostat 13.0.0, SmartPI 1.2.0 and the VTherm Dashboard 0.5.2**

This is the plain-language report of the version now in work. There is one for the whole version:
each new test run is added here until the release. The detailed technical report is
[`unreleased.md`](unreleased.md). The report of the tests before it is
[`2026-12-19-ap-test-report.md`](2026-12-19-ap-test-report.md).

## In short

- **Every test we completed has passed, one of them only at the second try.** That one, the wait before Versatile Thermostat (VT) starts the
  boiler, failed the first time because a room's valve closed at an unlucky moment
  and the test did not wait long enough. The plugin kept heating both times, as it is meant to.
- **The plugin works on Versatile Thermostat 13, SmartPI 1.2 and the VTherm Dashboard 0.5.2** in
  everything we ran there. That was a sample, not the whole set of tests. A test of hot water was
  stopped before its end, as the plugin's hot-water code had not changed, and has no result.
- **We found no fault in how the plugin controls the boiler.** Some of the new safeguards cannot be
  brought about on the test installations (see below).
- **One wrong sentence on the page was found and is fixed.** After the last room stops calling, the
  plugin keeps heating for up to three minutes in case a room calls again. The page said that VT's
  central boiler asks for heat. It now says that VT stopped asking and that heating goes on for a
  while.
- **The new way of installing works.** The test installations get the plugin straight from GitHub.
  All eight run 08f3334a, and the update to VT 13 went through without an error.

## What we tested

| Area | Result |
|---|---|
| An outdoor sensor found stuck stays out of the heating curve after the plugin restarts, until its reading moves | works |
| No outdoor reading at all: the last value for an hour, then the last day's average, then back to the sensor | works |
| The outdoor cut-off with readings lost, and with the weather standing in | works |
| Home Assistant in °F | works |
| The mixing valve, driven by a target and by a position: normal work, water too hot, the sensor lost, the valve handed back | works as before, on both; the new safeguards are listed below |
| The boiler drawing: a room calls; no room calls while the burner burns; the burner out while the pump runs | works |
| The page's sentence just after the rooms stop calling, in Polish and in English | works, fixed in efc68e8c |
| Hot water, or the burner stopping by itself, ends the extra heating within seconds | works |
| Heating goes on while VT waits its start delay, with a gateway and with a relay | works; the gateway's test passed at the second try |
| A boiler switched by a relay follows the rooms | works |
| The boiler waits for VT's start delay before it lights, with a gateway and with a relay | works |
| The plugin in the VTherm Dashboard | works, in 0.4.0 and in 0.5.2 |
| The new chart of the burner's modulation under the dashboard's last 24 hours | shown correctly on a wide screen; left out where no modulation signal is set |

Not every area was run on every version. Run on VT 13 (08f3334a): the lost outdoor reading, the
mixing valve in normal work, heating that goes on through VT's start delay, the relay following the
rooms, the dashboard, and, only there, the boiler waiting for VT's start delay and the new chart.
The others were tested on VT 12.1.1 only: the stuck sensor, the outdoor cut-off, °F, the
mixing valve's faults, the drawing, the page's sentence, and hot water ending the extra heating.

## What these tests could not show

The project's automatic tests cover these; the test installations cannot bring them about today:

- a mixing valve's controller that cannot go below the circuit's maximum;
- the notice about a valve that could not be handed back;
- the plugin itself finding a sensor stuck, which takes hours. We started from a stored finding.

We also did not look at:

- the rest of the tests on VT 13, which the project advises after such a change;
- hot water while the plugin controls the boiler, on VT 13 and SmartPI 1.2, and what is new in
  SmartPI 1.2 itself;
- the new chart on a phone, or while an earlier moment is picked or played;
- VT's power threshold with a decimal value, such as 1.5 kW, which the plugin now reads in full for
  its advice: no test on the installations sets one;
- a sensor found reading too warm;
- the page's new reasons for a boiler that stands while rooms call, and the drawing with several
  circuits;
- the short bar on a narrow screen and the corrected Polish label.

## What is left

- The test of VT's start delay was changed to wait longer when VT starts its delay again. It passed
  on both installations, but the unlucky moment did not come back, so the change itself is not yet
  proven there.
- For the coding session: a test that sets VT's power threshold with a decimal value.
