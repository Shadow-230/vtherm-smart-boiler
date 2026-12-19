# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 18 December 2026 (evening) and 19 December 2026 (morning), on the `qas` branch at commit 634eb54a (code ao), on Home Assistant 2026.12.1, Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.1. The report of the tests before it is
[`2026-12-16-an-test-report.md`](2026-12-16-an-test-report.md).

## In short

- **The new feature works.** When it is warm outdoors (above 20 °C by default), the plugin no
  longer heats the house, even when Versatile Thermostat (VT) asks for heat. Heating comes back once
  it is 1 °C cooler than the limit. The pages, the boiler drawing, the status card and the event log
  all say why the boiler is not heating.
- **All 21 tests passed** on 18 December, on five test installations, in about 50 minutes. They
  covered the new feature on the gateway, an upgrade from older versions, the settings form, lost
  outdoor readings, and one heating test on each other kind of installation.
- **Checked by hand, also working:** the feature on the relay installation and on the stand-alone
  installation with the floor heating; the pages while heating is held back; the new settings are
  kept through other settings saves; after the update, every updated installation shows a one-time
  notice about the new feature.
- **On 19 December, asked by the owner: a value of its own, values out of range, and °F.** All
  three work, on one test installation, in about 20 minutes:
  - Set to 22 °C with a band of 2 °C, the boiler heats at 21.5 °C, stops at 23 °C, stays stopped at
    21 °C and heats again at 19.5 °C.
  - Values out of range are refused, both in Home Assistant's settings and on the Boiler page, and
    nothing is saved. The limits themselves are taken.
  - In °F the settings show 68 °F and a band of 2 °F. 75 °F with 3 °F is stored as 23.89 °C, and the
    boiler stops at 77 °F and heats again at 71.6 °F. The pages show °F.
  - The test installation is back in °C, as before.
- **A fix in the tests works:** the stand-alone save test again puts the floor circuit back with
  all its settings.
- **No problem in the new feature. One problem in the plugin, older than it:** in °F two figures
  are wrong — the building's heating threshold (15 °C shown as 15 °F; on our test installation,
  switched to °F while running, as −9.4 °C) and the suggested lowest water temperature for mild
  weather (it had no value in the test; the code shows the same fault). They do not change how the
  boiler is run.
- **Small things for the coding session:** four in the tests, one sentence on the boiler drawing
  page, and two texts in °F — the band's help text says 1.8 °F while its box shows 2 °F, and the
  event log lists settings changes in °C.

## What we tested

| Area | Result |
|---|---|
| No heat above the outdoor limit, heat again below it, on the gateway | works |
| The same on the relay and on the stand-alone installation with the floor | works (by hand) |
| Lost outdoor readings while heating is held back | works, stays held back |
| The cut-off at a value of its own, 22 °C with 2 °C | works (by hand) |
| Values out of range refused, in the settings and on the Boiler page | works |
| The limits themselves taken (10–30 °C, band 0.5–3 °C, back by 9 °C) | works |
| Upgrade from older versions, with the one-time notice | works |
| The new settings kept through other saves | works (by hand) |
| Settings in °F, stored in °C | works (by hand) |
| The cut-off in °F: stops, band, heats again | works (by hand) |
| The pages and the VTherm Dashboard while heating is held back | works |
| The pages in °F | works, but for two things (below) |
| Heating on every kind of installation, at 3 °C outdoors | works, as before |
| The stand-alone save test puts the floor circuit back whole | works again (a fix in the test) |
| The boiler drawing without a pump signal | drawn with no error; its new rule not seen on the bench, and one sentence to fix (below) |
| The building's heating threshold in °F | wrong (older than the new feature) |

## What is left

- For the coding session:
  - The plugin: the two temperature figures wrong in °F.
  - Texts: the band's help text in °F; the event log's settings changes in °C; and the note under
    the boiler drawing, which says water is drawn moving while the burner burns — not so when the
    plugin does not know whether the burner heats the house or the hot water.
  - The tests:
    - Two tests are said to check the new settings in the form, but they do not look at them (we
      checked by hand, and they are kept).
    - The new tests run only on the gateway installation: the relay, the entity installation and a
      floor valve that should close while heating is held back have no test of their own (the
      relay and the stand-alone installation we checked by hand; the stand-alone one's valve works
      another way, so it cannot show the closing).
    - The tests take any call for heat from VT as the living room's call, so whether they see a
      call at every reading depends on VT's timing (seen again on 19 December; waiting for the
      living room's own call fixed it there).
    - No test installation shows the boiler drawing's new rule for installations without a pump
      signal.
