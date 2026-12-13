# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 13 December 2026, on the `qas` branch at commit f42f953, on Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.24. The report of the tests before it is [`2026-12-12-test-report.md`](2026-12-12-test-report.md).

## In short

- **How the plugin drives the boiler did not change.** This version changes what the monitor says,
  and the drawing.
- **The two early warnings now say what they are waiting for.** Before they can judge, the alarms
  for falling water pressure and for a drifting heating hysteresis say which days lack how many
  readings. You see this on the Status tab, in the dashboard's alarms widget, in the AI assistants'
  tool, and on the alarm's own entity.
- **An alarm that does not apply to your installation is shown apart,** folded away on the Status
  tab. The small thing found last time is fixed: "no flow" is no longer called "unknown" where it
  is switched off.
- **The drawing of the installation is shown at full size,** on the page and in the dashboard. On a
  narrower screen the boiler's values go under it; on a wide one, beside it.
- **Everything checked passed,** in Polish and English, on a computer and a phone-sized screen, with
  no error. No new problem was found.
- **A picture for the README was replaced:** the Polish Burner tab, which still showed the old
  wording ("1 krótkich").

## What we tested

| Area | Result |
|---|---|
| The early warnings say what they lack | works |
| An alarm that does not apply, shown apart | works |
| "No flow" no longer "unknown" where it is off | fixed |
| The drawing at full size, values under or beside it | works |
| The pages and the dashboard in Polish and English, at several widths | no error |
| The AI assistants' tools | work |

## What is left

- Nothing in the plugin.
