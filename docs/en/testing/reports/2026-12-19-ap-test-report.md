# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 19 December 2026 (late morning), on the `qas` branch at commit bcea18fc (code ap), on Home Assistant 2026.12.1, Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.2. The report of the tests before it is
[`2026-12-18-ao-test-report.md`](2026-12-18-ao-test-report.md).

## In short

- **The fixes work.** This version fixes six of the eight things the tests of 18 and 19 December
  found; the other two are gaps in the tests, still open. We checked each fix:
  - In °F, the building's heating threshold now reads 59 °F (15 °C). Before, it read 15 °F, or
    −9.4 °C on our test installation.
  - In °F, the outdoor cut-off's help texts give the same numbers as its boxes: 68 °F, and a band of
    2 °F.
  - The event log lists settings changes in the units Home Assistant uses: in °F, "68 °F → 75 °F";
    in °C, a band as "1 °C", no longer "1 K".
  - The note under the boiler drawing now says when the water is drawn moving without a pump signal.
  - The tests check the outdoor cut-off's settings in the form, and wait for the living room's own
    call for heat.
- **All 8 tests passed**, on two test installations, in about 30 minutes. They covered the outdoor
  cut-off and the settings form. The checks in °F and of the texts were done by hand, on two
  installations, in about 15 minutes. Home Assistant's log stayed clean.
- **One thing to know about °F:** when you switch Home Assistant to °F, it shows the plugin's
  temperatures in °F at once. But if the plugin restarts while in °F (saving its settings does
  that) and you did not let Home Assistant update the sensors' units when you switched, Home
  Assistant keeps them in °C from then on — now with the right figure. This is Home Assistant's
  own rule, for every integration; VT's sensors did the same.
- **Two small things for the coding session:**
  - On a relay installation that reads nothing else from the boiler, the note under the drawing
    sends you to the "Pump running" setting, but that installation does not show that setting.
  - No automatic test reads the plugin's temperatures in °F.

## What we tested

| Area | Result |
|---|---|
| The building's heating threshold in °F | works (59 °F; 15 °C where Home Assistant keeps °C, see above) |
| The outdoor cut-off's help texts in °F | works |
| Settings changes in the event log, in °F and in °C | works |
| The note about the pump signal under the boiler drawing, and the "Pump running" help | works; one sentence to fix on the relay (below) |
| The outdoor cut-off on the gateway: no heat when warm, lost readings, frost, restart, settings refused, the hour without readings, the weather standing in | works, as before |
| The cut-off's settings shown, hidden and kept in the form | works (now checked by the tests) |
| The plugin in the VTherm Dashboard | works |

## What is left

- For the coding session:
  - The note under the boiler drawing: on a relay that reads nothing else, "Pump running" cannot be
    picked, so the note should not send the user there.
  - The tests: one step that reads the plugin's temperatures with Home Assistant in °F.
