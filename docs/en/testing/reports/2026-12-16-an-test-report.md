# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 16 December 2026 (evening), on the `qas` branch at commit 46eb16c2 (code an), on Home Assistant 2026.12.1, Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.2. The report of the tests before it, the same day, is
[`2026-12-16-test-report.md`](2026-12-16-test-report.md).

## In short

- **The plugin did not change.** This version changes the tests, fixing the three things the
  afternoon's run found in them, and the documents and the README's pictures.
- **All seven tests passed**, in about 16 minutes:
  - The stand-alone save test now runs without the floor circuit, and control is kept through the
    save, as it should be.
  - A new test shows the other side: with the floor's mixing valve held, a save still hands the
    boiler back, and the plugin says why.
  - The relay test of Versatile Thermostat's start delay now really runs: the relay stays off while
    VT waits, and goes on when VT's delay ends.
  - Two tests now say where they saw VT's delay being held.
- **Two small things for the coding session, both in the tests:** the change's list of tests to
  run left out one test whose steps were rewritten (we ran it too, and it passed); and the
  stand-alone save test puts the floor circuit back with one stored value fewer than before, with
  no effect seen.

## What we tested

| Area | Result |
|---|---|
| A settings save keeps control on the stand-alone gateway without the floor | works |
| A settings save with the floor's valve held hands back, with its reason | works |
| VT's start delay on the relay | works |
| VT's start delay on the gateway (its steps rewritten) | works |
| VT's delay while the boiler heats, on the gateway and on the relay | works, now says where it held |
| The entity installation passes the new check of its floor circuit | works |

## What is left

- Nothing in the plugin.
- For the coding session: name every test a change touches in its list of tests to run; and the
  stand-alone save test puts the floor circuit back with one stored value fewer than before (no
  effect seen).
