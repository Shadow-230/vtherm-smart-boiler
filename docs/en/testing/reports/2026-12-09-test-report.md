# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 8 and 9 December 2026, on the `qas` branch (commits a7ed18f — 0.2.3-beta.6's code —, d501a71 and 7834ab2), on the newest Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- section 4.21 for these versions;
- L50 and L51 in section 7.

The report of the tests before it is [`2026-12-07-test-report.md`](2026-12-07-test-report.md).

## In short

- **Beta 6 is what we tested.** Its code is a7ed18f. The three checks on that version passed, and the
  released files are exactly that code.
- **The big version d501a71: 29 tests. 24 passed, 4 were not run on purpose, and 1 failed because
  of the test itself.**
  - **"Heat hot water now" is now a request** that your own automation answers. It works, including
    a restart and an update from the old built-in version.
  - **The warnings in Repairs** now come one per room and stay through a restart or a crash. When
    you press "Ignore", it stays ignored after a restart; we checked that by hand.
  - **While VT waits its start delay, the heating is kept on**, with the gateway and with a relay;
    and nothing is kept on when the plugin was not heating.
  - **"Stopped" still ends the heating at once** (after 7 seconds), and VT's ordinary "off" still
    waits 2 minutes.
  - **The settings forms work.**
  - **The comfort correction can no longer be switched on**, so its four tests were not run.
  - **By hand:** the eight tools for AI assistants answered, the new "Settings" among them, and the
    Settings tool gives away no password. The name "Smart Boiler" shows in the sidebar, the
    dashboard's tab, the page's heading and the breadcrumb, in Polish and English.
- **The failed test showed a real gap, now fixed.**
  - If Home Assistant crashes while a hot-water request is on, the request comes back off, but an
    automation that waits for it to end never sees it. The tank then stays at the raised
    temperature.
  - The example automation in the new guide (not yet released) had the same gap; its text named the
    fix, but the example did not have it. It also took the next "before" value from the raised one,
    so on paper each such crash would push the tank about 6 °C higher. We found this by reading the
    example, not in a home.
  - In 7834ab2 the plugin now announces every end of a request, also after a crash. The guide's
    example puts back a fixed normal temperature and, by its design, cannot creep up; our test
    automation built the same way passed.
- **The last version, 7834ab2: all 13 tests passed.**
  - After a crash the tank went back to 50 °C exactly once.
  - The "Stopped" test now checks the boiler itself.
  - A new test checks the plugin inside the VTherm Dashboard in a real browser; it passed on all
    eight installations.
- **The VTherm Dashboard is now on every test installation,** at your request. We check its main
  pages on each installation before and after a test run. No error so far.
- **Our own slip:** on 9 December at 16:39 our time, all eight test installations were down for
  about 2 minutes during an update, with no test running. The update script now checks first.
- **Not tested here:** the rest of the full set, and the burner's starts on the new versions.

## What we tested

| Area | Result |
|---|---|
| a7ed18f (beta 6): "Gives no heat" during VT's delay, the time lanes | works |
| The released beta 6: the same as the tested code | yes |
| d501a71: "Heat hot water now" as a request | works; one test failed on its own automation (fixed next) |
| d501a71: warnings in Repairs, per room, "Ignore" | works |
| d501a71: the heating kept on through VT's delay; "Stopped"; VT's "off" | works |
| d501a71: settings forms, the AI tools, the name Smart Boiler | works |
| 7834ab2: the tank back to normal after a crash, the "Stopped" test, the dashboard test | works |
| The VTherm Dashboard on all eight installations | no error |

## What needs a decision

- **Nothing in the plugin.** No fault was found in what it does with the boiler.
- **Worth doing next:** the burner's starts on the new versions, and a full set before the next
  release candidate.
