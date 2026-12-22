# Smart Boiler for Versatile Thermostat — test report

Status: history — in English only; added to with each test run until this version is released, then kept as it is. The current documents: [the documentation map](../../README.md).

**Tests of the version after 0.2.7, in real Home Assistant installations with a simulated boiler, gateway and house, 22 December 2026, on the `qas` branch at commits 4d5c1657 and efc68e8c, on Home Assistant 2026.12.1, Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0**

This is the plain-language report of the version now in work. There is one for the whole version:
each new test run is added here until the release. The detailed technical report is
[`unreleased.md`](unreleased.md). The report of the tests before it is
[`2026-12-19-ap-test-report.md`](2026-12-19-ap-test-report.md).

## In short

- **Every test has passed.** One of them, the wait before Versatile Thermostat (VT) starts the
  boiler, needed a second try. The first failed because a room's valve closed at an unlucky moment
  and the test did not wait long enough. The plugin kept heating both times, as it is meant to.
- **We found no fault in how the plugin controls the boiler.** Some of the new safeguards cannot be
  brought about on the test installations (see below).
- **One wrong sentence on the page was found and is fixed.** After the last room stops calling, the
  plugin keeps heating for up to three minutes in case a room calls again. The page said that VT's
  central boiler asks for heat. It now says that VT stopped asking and that heating goes on for a
  while.
- **The new way of installing works.** The test installations get the plugin straight from GitHub.
  All eight run efc68e8c.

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
| The plugin in the VTherm Dashboard | works (tested on 4d5c1657) |

The first five areas and the drawing were tested on 4d5c1657. The change after it touches only the
sentence and the tests, so they were not run again.

## What these tests could not show

The project's automatic tests cover these; the test installations cannot bring them about today:

- a mixing valve's controller that cannot go below the circuit's maximum;
- the notice about a valve that could not be handed back;
- the plugin itself finding a sensor stuck, which takes hours. We started from a stored finding.

We also did not look at:

- a sensor found reading too warm;
- the page's new reasons for a boiler that stands while rooms call, and the drawing with several
  circuits;
- the short bar on a narrow screen and the corrected Polish label.

## What is left

For the coding session: the test of VT's start delay should wait until a room calls steadily before
it begins, so that it does not fail by chance.
