# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 13 December 2026 (evening), on the `qas` branch at commit de7e9ac, on Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.25. The report of the tests before it is [`2026-12-13-test-report.md`](2026-12-13-test-report.md).

## In short

- **What changed:** when Home Assistant stops or the plugin reloads, the plugin hands the boiler back,
  as before. It now waits up to 10 seconds, not 5, for the boiler to confirm. Your OpenTherm
  Gateway took up to about 5 seconds to confirm, so after some restarts the plugin showed "The
  boiler could not be handed back yet" for about a minute.
- **When the boiler does confirm,** the stop, the reload and the restart work as before, and the
  plugin's record says "handed back".
- **When it does not confirm** (we made the test gateway ignore orders):
  - the stop still ends within its time limit: about 10.5 seconds;
  - the log says once which reading did not confirm it;
  - the plugin's record and the Journal tab now say "Hand-back sent, not confirmed yet: sent again
    at the next start", in English and Polish. Before, they said nothing at all.

  With the gateway working again, the next reload confirmed at once.
- **No fault in the new code.**
- **An old small thing came back (F30):** right after a restart, the "gives no heat" signal can show
  "on" for about a tenth of a second. It happens when the thermostats were between calls at that
  moment: both times it showed, the restart fell between calls. It is not caused by this version.
- **A fault of our own test machine:** since the machine stopped on 10 December, six of the eight
  test installations had a damaged container log. Two tests failed because of it until we repaired
  instance 1. No earlier test was wrongly passed because of it. The other five are still to be
  repaired.
- **Our own slip:** one wrong query of ours left an error line in the log of the installation you
  look at. It is not the plugin's.

## What we tested

| Area | Result |
|---|---|
| Hand-back at a reload, a disable and a restart, confirmed in time | works |
| Hand-back not confirmed: the warning, the record, the Journal tab, the time limit | works |
| The pages and the dashboard | no error |
| "Gives no heat" steady across a restart (F30) | flickers for 0.1 s when a restart falls between VT's calls |

## What is left

- For the coding session: F30, whether "gives no heat" should wait while Home Assistant is
  starting; and two small fixes to the restart test (L55, L56).
- For the test bench: repair the container logs of installations 2, 3, 4, 6 and 7.
