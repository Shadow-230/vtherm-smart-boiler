# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 13 December 2026 (late evening), on the `qas` branch at commit 1ff1d19, on Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.26. The report of the tests before it is [`2026-12-13-ak-test-report.md`](2026-12-13-ak-test-report.md).

## In short

- **The small thing found last time is fixed (F30).** Right after a restart, the "gives no heat"
  signal no longer shows "on" for a tenth of a second when the thermostats were between calls. We
  restarted four times, each time in exactly that situation, and it never turned on.
- **The restart test is easier to read.** When it fails, it can now say which check failed. It
  passed every time here, so we did not see that message. It can also read the hand-back from the
  plugin's own record instead of a log line.
- **The AI assistants' record tool** now gives in seconds how long the plugin waits before it
  follows the thermostat's "off". We checked it on an entry from 11 December: "now 100 s, was
  130 s".
- **Everything else checked passed:** the dashboard, and the update of the installation you look
  at, with the boiler handed back and taken again. No new problem was found.

## What we tested

| Area | Result |
|---|---|
| "Gives no heat" steady across a restart between VT's calls (F30) | fixed: 4 of 4 |
| The restart test names its checks and reads the record | works |
| The AI tools' record of the wait, in seconds | works |
| The dashboard and the pages | no error |

## What is left

- Nothing in the plugin.
- For the test bench: repair the container logs of installations 2, 3, 4, 6 and 7.
