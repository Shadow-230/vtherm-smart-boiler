# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 13 December 2026 (late evening), on the `qas` branch at commit 1ff1d19, on Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.26. The report of the tests before it is [`2026-12-13-ak-test-report.md`](2026-12-13-ak-test-report.md).

## In short

- **The small thing found last time is fixed (F30).** Right after a restart, the "gives no heat"
  signal no longer shows "on" for a tenth of a second when the thermostats were between calls. We
  restarted four times, each time in exactly that situation, and it stayed "off" every time.
- **The restart test is easier to read.** When it fails, it now says which check failed, and it
  reads the hand-back from the plugin's own record instead of a log line.
- **The AI assistants' record tool** now gives the thermostat's waiting time in seconds. There was
  no such wait in the last 24 hours on our test installation, so we could not see it. The
  automated tests cover it.
- **Everything else checked passed:** the dashboard, and the update of the installation you look
  at, with the boiler handed back and taken again. No new problem was found.

## What we tested

| Area | Result |
|---|---|
| "Gives no heat" steady across a restart between VT's calls (F30) | fixed: 4 of 4 |
| The restart test names its checks and reads the record | works |
| The AI tools' record of the wait, in seconds | not seen (no wait in the window) |
| The dashboard and the pages | no error |

## What is left

- Nothing in the plugin.
- For the test bench: repair the container logs of installations 2, 3, 4, 6 and 7.
