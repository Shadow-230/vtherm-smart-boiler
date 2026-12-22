# Plan 0.2, step I17 — After the full J4 on `qas` 9924a54

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

**Release (the owner, 2026-12-04).** 0.2.3-beta.4 holds I15, I16 and I17, with the device templates' record (T2) and the test pack's fixes — `qas` 5ae24ee: J4 on `qas` 9924a54 for I15 and I16; I17 on GitHub's automated tests, the early warnings with VT 11.0.1, SmartPI 1.0.0 and `vtherm_api` 0.14.1, and a run on Home Assistant 2026.12.0b7.

## Where this comes from

The whole J4 pack ran on `qas` 9924a54, which holds I15 and I16 (the testing session's report: `docs/en/testing/reports/unreleased.md` §4.15 and `2026-12-03-test-report.md`, PR #339).
- **Scenarios:** 94 of 102 passed.
- **Q6** passed for the first time.
- **The plugin's own findings:** one, F29; and two first failures that did not come back, O1 and O2.
- **The test pack's:** L31–L37.
- **The starts criterion:** met on its absolute rule. Its ratio rule was not (×1.63), with VT's offs of 30 s or more stopping the burner 67 times.

## The owner's decision (2026-12-03)

**VT's "off" is followed after 2 minutes, not 30 s** ("zgoda na 2 min").
- **Why:** of VT's offs, 75 lasted 30 s or more and 67 stopped the burner after the 30-s hold of I12.23; 2 min would have bridged 59 of them.
- **The cost:** up to 2 min of heating after the rooms stop calling. The rooms' thermal valve actuators take 2–4 min to close anyway.
- **Unchanged:** "on" at once; a boiler fault, a lost link, control switched off and VT's decision unknown are never held.

## Steps

| Step | What | Proof |
|---|---|---|
| **I17.1** ✅ | `VT_OFF_HOLD_S` 120 s, with its reasons; the scope's fixed values; the J4 scenarios that check the hold | core and integration tests at 30 s, 119 s and 121 s |
| **I17.2** ✅ | F29: after Home Assistant in US customary units and back, the outdoor plausibility check flagged the sensor for about 36 min and control used the weather — the cause found and fixed | an in-process switch of units and back |
| **I17.3** ✅ | O1 (safety): "Control on" saved through instead of `control_blocked`, control took the boiler for 15 s with a blocker (`no_heating_switch`) the new options bring — found and closed: the switch judged against the options being saved, and control taking nothing before the blockers of a reload are judged | a save that brings a blocker, then "Control on" at once, in-process |
| **I17.4** ✅ | O2: D5 stepped aside at the second dropped override within the hour, not the third, after D4 and C6; the keep-alive split in time after the first drop — what carried into the count, found and fixed (plugin or pack) | D4, C6 and D5 in sequence, in-process |
| **I17.5** ✅ | The pack: L31 (Z8's history read with an end time), L32 (U2 after U1: the 12-h mean), L33 (R7: the rooms calling through the reload), L34 (D1, D2 at night: the wall thermostat's setpoint), L35 (C5: counted from the reset), L36 (E6: a profile that cycles enough), L37 (the starts base on the boiler's own curve) | the in-process J4 tests |
| **I17.6** ✅ | The documents (EN, PL) and the changelog under `[Unreleased]`; the report's rows F29, O1, O2, L31–L37 marked with their fix | — |

One pull request to `dev`. Its "J4 impact" is named from the runner's code.
