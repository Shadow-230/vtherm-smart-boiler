[Polska wersja](../../pl/specification/references.md)

# Reference codes

Status: current.

Code comments, tests, plans and the scope use short codes such as `P-12` or `PB-25`. Each code
points to the place where a problem, a decision or a test finding was first written down, so the
reason for a piece of code can be traced back. This page says where each kind of code is
explained.

Almost all of these places are history documents: they stay in English and are not rewritten
(see [the documentation map](../README.md)). Two codes that look alike can come from different
documents, so the table below gives the exact form of each.

## Problems found in code reviews

Each review numbers its own problems. The form of the code tells which review it is from.

| Code | Example | What it is | Where it is explained |
|---|---|---|---|
| `P01`…`P66` (two digits, no dash) | `P02` | a problem in the code | [review of 2026-09-24](../development/reviews/review-2026-09-24.md), §3 |
| `S01`…`S20` (two digits, no dash) | `S04` | a problem in the specification | review of 2026-09-24, §4 |
| `P-n` | `P-60` | a problem in the code | [review of 2026-09-26](../development/reviews/review-2026-09-26.md), §3 |
| `S-n` | `S-34` | a problem in the specification | review of 2026-09-26, §4 |
| `T-n` | `T-01` | a missing test | review of 2026-09-26, §6 |
| `PB-n` | `PB-25` | a problem in the code | [review of 2026-10-04](../development/reviews/review-2026-10-04.md), §3 |
| `SB-n` | `SB-02` | a problem in the specification | review of 2026-10-04, §4 |
| `TB-n` | `TB-03` | a missing test | review of 2026-10-04, §6 |
| `SC1-n`, `SC2-n`, `PL-n`, `P21-n`, `P22-n`, `VT-n`, `HA-n` | `SC2-140` | one requirement in the table of requirements and tests | §5 of the review of 2026-09-26 or of 2026-10-04 (each review numbers its rows on its own) |

What was done with each problem is listed at the end of the plan that fixed it: "Index: review
problem → step" in [plan 0.2.2](../development/plans/plan-0.2.2.md) and
[plan 0.2.3](../development/plans/plan-0.2.3.md). [The comparison of 2026-09-26](../development/reviews/review-2026-09-26-vs-0.2.md)
says what happened to every problem of the first review.

## Findings of the independent checks of 0.2.2

| Code | What it is | Where it is explained |
|---|---|---|
| `Z4-n` | a finding of the independent check of release 0.2.2 (step Z4) | [plan 0.2.2](../development/plans/plan-0.2.2.md), "Open after 0.2.2" |
| `Z4R-n`, `Z4R2-n`, `Z4R3-n` | a finding of the first, second and third repeat of that check | the same place |
| `KD-n`, `KDF-n` | the heating switch's stuck test and the relay timer, decided on 2026-10-03 | plan 0.2.2, "Open after 0.2.2", items 35 to 37 |

The full reports of these checks stay in the `research/` folder of the author's computer; it is
not part of the repository. What was decided is in the plan.

## Decisions of the user

| Code | Example | Where it is explained |
|---|---|---|
| "decision n" (1 to 16) | "decision 6" | plan 0.2.2, "Decisions 1–16" |
| "answer A" to "answer O" | "answer H" | plan 0.2.2, "Decisions of 2026-09-26/27", the user's answers of 2026-09-27; details in [plan 0.2.2 details](../development/plans/plan-0.2.2-details.md) |
| a numbered decision of 2026-10-05 | "decision 4 of 0.2.3" | [plan 0.2.3](../development/plans/plan-0.2.3.md), "Decisions of 2026-10-05" |
| a letter and a number in step I8 | "F3", "A4" | [plan of step I8](../development/plans/plan-i8-boiler-forms.md), "Decisions of 2026-10-10": group A (scope) to I (plans) |
| "decision n of I6" | "decision 4 of I6" | [plan of step I6](../development/plans/plan-i6-connection-setup.md), "Decisions of 2026-10-08 and 2026-10-09" |
| "review question n" | "review question 4" | the review's appendix E, "Open questions for the user" |
| a numbered decision of step I12 | "I12, decision 4" | [plan of step I12](../development/plans/plan-i12-vtherm-api.md), second part, "Decisions" (the user's decisions of 2026-11-24 and 2026-11-25) |
| "gap n" in step I12 | "gap 19" | one gap between what the plugin read of VT and what `vtherm_api` offers, which the user went through one at a time; the notes stay in `research/`, and plan I12's decision 8 sums them up |

## Steps of the plans

A step is a letter and a number. Each letter belongs to one plan:

| Letters | Plan |
|---|---|
| A, B, C, D | [plan 0.1](../development/plans/plan-0.1.md) |
| F, G, H, I, J, K, S | [plan 0.2](../development/plans/plan-0.2.md); steps I6 to I31 and G11 have plans of their own in the same folder (`I12.n` is one sub-step of step I12) |
| L, M, N, O, R, U, W | [plan 0.2.1](../development/plans/plan-0.2.1.md) |
| Q, V, X, Y, Z | [plan 0.2.2](../development/plans/plan-0.2.2.md); `Q3.n` is one question of the research step Q3 |

Plan 0.2.3 is split into parts 1 to 4 and uses the review codes above as its steps.

### Steps I13 to I31 of plan 0.2

Each step has a plan of its own in the plans' folder. A code such as `I28.9` is one sub-step of
step I28. Steps I6 to I12 and G11 are in the table above.

| Step | What it is | Plan |
|---|---|---|
| I13 | corrections from the literature | [plan-i13-literature.md](../development/plans/plan-i13-literature.md) |
| I14 | corrections after the owner's first configuration of the beta | [plan-i14-first-configuration.md](../development/plans/plan-i14-first-configuration.md) |
| I15 | the settings and the page after the owner's look at the beta | [plan-i15-settings-and-page.md](../development/plans/plan-i15-settings-and-page.md) |
| I16 | why the boiler did it: the long burn, its evidence, the starts, the zones that cannot call | [plan-i16-long-burn.md](../development/plans/plan-i16-long-burn.md) |
| I17 | the fixes after a full J4 run | [plan-i17-after-j4.md](../development/plans/plan-i17-after-j4.md) |
| I18 | time ranges on the Burner tab and the Overview | [plan-i18-time-ranges.md](../development/plans/plan-i18-time-ranges.md) |
| I19 | wrong, missing and mixed-up input, everywhere | [plan-i19-wrong-input.md](../development/plans/plan-i19-wrong-input.md) |
| I20 | what the monitor says, after the owner's real data | [plan-i20-monitor.md](../development/plans/plan-i20-monitor.md) |
| I21 | SmartPI 1.0's new inputs and the plugin | [plan-i21-smartpi-inputs.md](../development/plans/plan-i21-smartpi-inputs.md) |
| I22 | "Heat now" as a request; the page's fixes after the production check | [plan-i22-heat-now.md](../development/plans/plan-i22-heat-now.md) |
| I23 | VT's activation delay while the plugin heats; `I23.5` has [its own plan](../development/plans/plan-i23-5-settings-save.md) | [plan-i23-activation-delay.md](../development/plans/plan-i23-activation-delay.md) |
| I24 | repair issues that last, and an "Ignore" that holds | [plan-i24-repair-issues.md](../development/plans/plan-i24-repair-issues.md) |
| I25 | a hot-water setpoint put back that cannot creep; J4's E5 | [plan-i25-hot-water-setpoint.md](../development/plans/plan-i25-hot-water-setpoint.md) |
| I26 | the hold of VT's "off": never a start, its length from the installation's data | [plan-i26-off-hold.md](../development/plans/plan-i26-off-hold.md) |
| I27 | the Overview's chart, readable on a phone | [plan-i27-overview-chart.md](../development/plans/plan-i27-overview-chart.md) |
| I28 | a circuit behind a mixing valve, controlled by the plugin | [plan-i28-mixing-control.md](../development/plans/plan-i28-mixing-control.md) |
| I29 | a mixing circuit shown on every view | [plan-i29-mixing-views.md](../development/plans/plan-i29-mixing-views.md) |
| I30 | every circuit's supply and return | [plan-i30-supply-return.md](../development/plans/plan-i30-supply-return.md) |
| I31 | the work before the release candidate | [plan-i31-before-rc.md](../development/plans/plan-i31-before-rc.md) |

## Work items and the plans after 0.2

The plans after 0.2 use codes of their own. Where one code has more than one meaning, see "Codes
that mean more than one thing" below.

| Code | What it is | Where it is defined |
|---|---|---|
| `W1` to `W66` (work items) | one item of the list of work after 0.2.4: anti-cycling, hydraulics, the water temperature, the boiler's data and more; an item that was built has a plan of its release | [plan-0.3.md](../development/plans/plan-0.3.md), "Work items"; built in [plan-0.2.5.md](../development/plans/plan-0.2.5.md) (W18, W30 and W31 have step plans [plan-w18-modulation-cap.md](../development/plans/plan-w18-modulation-cap.md), [plan-w30-curve-axes.md](../development/plans/plan-w30-curve-axes.md), [plan-w31-boiler-now.md](../development/plans/plan-w31-boiler-now.md)) and [plan-0.2.6.md](../development/plans/plan-0.2.6.md) (W33: [plan-w33-outdoor-cutoff.md](../development/plans/plan-w33-outdoor-cutoff.md); W35; W36: [plan-w36-release-from-main.md](../development/plans/plan-w36-release-from-main.md)); W32 (the water by the callers, built on its own branch) has a step plan [plan-w32-water-by-callers.md](../development/plans/plan-w32-water-by-callers.md); W34 and W53 (the measured building values, the minimum flow temperature) have one: [plan-w34-measured-values.md](../development/plans/plan-w34-measured-values.md); W54 (the burns that minimum flow temperature cannot judge): [plan-w54-undecided-burns.md](../development/plans/plan-w54-undecided-burns.md); W55 and W58 (the boiler's water rising at once, also beside a mixing valve the plugin runs) have one: [plan-w55-water-rise.md](../development/plans/plan-w55-water-rise.md); W57 (the heating curve on the dashboard's Overview): [plan-w57-dashboard-curve.md](../development/plans/plan-w57-dashboard-curve.md); W63 (the Analyses tab rebuilt): [plan-w63-analyses-tab.md](../development/plans/plan-w63-analyses-tab.md); W61 with W9 and W4 (enough open valves, valves held open for the pump, a least pause; `R1` to `R41` are its rules, `Rn` in the code's comments, `W9.6` a step of the plan) have one: [plan-w61-enough-flow.md](../development/plans/plan-w61-enough-flow.md); W66 (rooms too small to heat alone; `S1` to `S6` are its rules): [plan-w66-small-rooms.md](../development/plans/plan-w66-small-rooms.md) |
| `W37`, `W37.n` | the tests on GitHub, from a work branch to a release; `W37.n` is one step | [plan-w37-ci-stages.md](../development/plans/plan-w37-ci-stages.md) |
| `O1` to `O17` | the owner's requests that plan W37 answers | plan-w37-ci-stages.md |
| `W37-Q1` to `W37-Q10`, `W36-Q1` to `W36-Q5`, `W39-Q1` to `W39-Q4` | a question to the owner; `Wn-Qm` is question m of work item n | plan-w37-ci-stages.md; plan-w36-release-from-main.md; plan-w39-deploy-from-github.md |
| `W39`, `W39.n` | the test Home Assistant deployed, and J4 run, from the code on GitHub, never from a local copy; `W39.n` is one step | [plan-w39-deploy-from-github.md](../development/plans/plan-w39-deploy-from-github.md) |
| `W39-O1` | the owner's request that plan W39 answers | plan-w39-deploy-from-github.md |
| `W40`, `W40.n` | a rejected outdoor sensor must not come back into the heating curve; `W40.n` is one step | [plan-w40-outdoor-day-mean.md](../development/plans/plan-w40-outdoor-day-mean.md) |
| `W40-D1` to `W40-D4` | a decision in plan W40, settled from the literature | plan-w40-outdoor-day-mean.md |
| `W41`, `W41.n` | a mixing valve that cannot be told to close: its controller's lowest value is above the circuit's maximum; `W41.n` is one step | [plan-w41-mixing-range.md](../development/plans/plan-w41-mixing-range.md) |
| `W41-D1`, `W41-D2` | a decision in plan W41, settled from the literature | plan-w41-mixing-range.md |
| `W42`, `W42.n` | a mixing valve left as the plugin set it, after a hand-back that failed or a renamed entity; `W42.n` is one step | [plan-w42-mixing-hand-back.md](../development/plans/plan-w42-mixing-hand-back.md) |
| `W42-D1` | the owner's decision in plan W42 | plan-w42-mixing-hand-back.md |
| `W43`, `W44`, `W43.n`, `W44.n` | two small faults the documents' check of 2026-12-21 found: the code's stale comments, the Polish label of the page's day-to-day comparison; `.n` is one step, `W43-D1` a decision settled from the literature | [plan-0.3.md](../development/plans/plan-0.3.md), "Work items", group G |
| `W45`, `W45.n` | "Boiler now" once the rooms stop calling: no moving water drawn into a dead end, the boiler's words for a flame still lit and for the pump running on, and why the boiler stands while rooms call; `W45.n` is one step | [plan-w45-boiler-now-no-call.md](../development/plans/plan-w45-boiler-now-no-call.md) |
| `W45-D1` | a decision in plan W45, settled from published guidance | plan-w45-boiler-now-no-call.md |
| `VD1` to `VD8` | the steps of the plugin in the VTherm Dashboard | [plan-vd-vtherm-dashboard.md](../development/plans/plan-vd-vtherm-dashboard.md) |
| `U1` to `U8` (look) | the steps of the plugin's look in the VTherm Dashboard and on the Boiler page | [plan-u-dashboard-ui.md](../development/plans/plan-u-dashboard-ui.md) |
| `T1` to `T4` (dashboard) | the tests of that look: mount as the host does, the real dashboard, our own page, the bench | plan-u-dashboard-ui.md, the table of tests |
| `M1` to `M4` (AI assistants) | the steps of the boiler's data for AI assistants | [plan-m-mcp.md](../development/plans/plan-m-mcp.md) |
| `T1` to `T12` (device templates) | the steps of the device templates | [plan-t-device-templates-2.md](../development/plans/plan-t-device-templates-2.md), "4. Steps"; the first plan, kept as history: [plan-t-device-templates.md](../development/plans/plan-t-device-templates.md) |
| `B0` to `B7` | the steps of the bench that compares versions of the plugin's control; `B0` is the owner's decisions | [plan-b0-bench.md](../development/plans/plan-b0-bench.md) |
| `DC0` to `DC6` | the parts of the documentation's corrections; `DC3.4` is one step | [plan-dc-docs-corrections.md](../development/plans/plan-dc-docs-corrections.md) |
| `DC-D1` to `DC-D13` | the owner's decisions in that plan | plan-dc-docs-corrections.md |
| `DR.1` to `DR.28` | the steps of the documentation's second correction | [plan-dr-docs-second-correction.md](../development/plans/plan-dr-docs-second-correction.md) |
| `DR-D1` to `DR-D11` | the owner's decisions in that plan | plan-dr-docs-second-correction.md |

## Codes that mean more than one thing

Some codes were used again by later plans. The code alone does not say which is meant: look at
where it stands, the date, and the plan or report named beside it.

| Code | The meanings | How to tell them apart |
|---|---|---|
| `W1` to `W7` | (1) a step of the monitor phase of plan 0.2.1; (2) a work item of the list after 0.2.4 (the heat call, a minimum burn, hysteresis, a restart pause, a starts budget, "gives no heat" held); (3) a J4 scenario (`W1`, `W2`); (4) when a write happens, in plan 0.2.2's table of situations (`W0` to `W7`: `W3` during a hand-back, `W6` during a hot-water draw) | (1) is from September and October 2026, [plan-0.2.1.md](../development/plans/plan-0.2.1.md), "Phase W — monitor"; (2) is from December 2026, [plan-0.3.md](../development/plans/plan-0.3.md), "Work items"; (3) is in the test reports and `devenv/j4/`; (4) stands beside a situation `M8` to `M17` or the words "hand-back" or "write", [plan-0.2.2-details.md](../development/plans/plan-0.2.2-details.md), "When". `W7` is (2) or (4); `W8` and above are always (2) |
| `M0` to `M7` | (1) a step of the hand-back phase of plan 0.2.1; (2) a row of the table of situations in the details of plan 0.2.2 (`M1` to `M17`); (3) a step of the AI assistants' plan (`M1` to `M4`) | (1) plan 0.2.1, "Phase M"; (2) [plan-0.2.2-details.md](../development/plans/plan-0.2.2-details.md), the table of situations; (3) [plan-m-mcp.md](../development/plans/plan-m-mcp.md), and the code of `llm.py`. `M8` and above are always (2) |
| `T-n` | a missing test found by a review | the reviews (see above); the dash tells it |
| `T1` to `T12` | (1) a step of the device templates; (2) a test of the plugin's look in the VTherm Dashboard (`T1` to `T4`); (3) a J4 scenario (`T1` to `T5`) | (1) [plan-t-device-templates-2.md](../development/plans/plan-t-device-templates-2.md); (2) [plan-u-dashboard-ui.md](../development/plans/plan-u-dashboard-ui.md); (3) `devenv/j4/` and the test reports. Only (1) goes above `T5` |
| `U1` and the like | (1) a step of the Home Assistant integration phase of plan 0.2.1; (2) a step of the dashboard's look; (3) a J4 scenario | the plan named beside the code; J4 scenarios are in the test reports |
| `B1` to `B7` | (1) a J4 scenario; (2) a step of the bench plan | (2) [plan-b0-bench.md](../development/plans/plan-b0-bench.md); (1) the test reports |
| `R1` to `R41` | (1) a rule of plan W61 (the limit of open valves, and what goes with it); (2) a J4 scenario (`R1`, `R4`, `R14`, `R18`, `R19`, `R20` and more); (3) a rule of plan W32 (`R1`, written "W32, R1") | (1) [plan-w61-enough-flow.md](../development/plans/plan-w61-enough-flow.md), "The rules", named in the code's comments as `R8` and the like; (2) the test reports and `devenv/j4/`; (3) [plan-w32-water-by-callers.md](../development/plans/plan-w32-water-by-callers.md) |

## Codes whose subject is gone

Step I12 removed parts of the plugin that older codes point to. The codes stay valid, so old
references still resolve; what they describe is no longer in the plugin.

| Code | What it was | Removed at |
|---|---|---|
| decision 4 | the plugin's own frost protection, heating only zones that can take heat | I12.10: frost protection is VT's (the simulator's closed valves, S-05, stay) |
| decision 5 | VT's activation delay carried over into the plugin | I12.8: the delay is VT's own |
| S-04 | control needs at least one VT zone picked in the plugin | I12.11: the rooms come from VT |
| S-35 | the alarm on a zone unknown, or without its room sensor, for too long | I12.10: such a room is left out of the curve's judgement instead |
| S-36; decisions 7 and 9 of 0.2.3 | moving over from VT's central boiler: its values pre-filled, the wait for VT's restart | I12.8: VT's central boiler stays |
| PB-23; decision 3 of 0.2.3, its demand-criterion part | the alarm "a demand criterion has no data" | I12.8: VT decides; decision 3's unknown zones stay |
| P-105 | the grace of the "VT central boiler unknown" blocker during a VT reload | I12.8 |
| F5 (step I8) | the zones' question "valves close when off" | I12.11, with the frost protection it served |
| G11 C | a SmartPI room judged against SmartPI's own setpoint | I12.9: every room against VT's setpoint |
| S-41, P-89 | the plugin pausing SmartPI's learning (hot water, water swings) | I12.9: the "gives no heat" sensor instead |
| step I9 | the water data for zone algorithms (the `smart_boiler` attribute) | I12.9; its public API in `hass.data` at I12.2 |

## Tests in the test Home Assistant (J4)

| Code | Example | What it is | Where it is explained |
|---|---|---|---|
| a scenario | `C5`, `N2`, `L1` | one test the J4 runner plays out: a letter and a number | the runner `devenv/j4/run.py` and the scripts beside it; results in [the test report of 0.2.3](../testing/reports/0.2.3.md), §4, then in the reports of [0.2.5](../testing/reports/0.2.5.md), [0.2.7](../testing/reports/0.2.7.md), [0.2.8](../testing/reports/0.2.8.md) and [0.3.0](../testing/reports/0.3.0.md), §4, and of [0.3.1](../testing/reports/0.3.1.md), [0.3.2](../testing/reports/0.3.2.md) and [0.3.3](../testing/reports/0.3.3.md) |
| `MV1` to `MV8` | `MV3` | the scenarios of a circuit behind a mixing valve | [plan-i28-mixing-control.md](../development/plans/plan-i28-mixing-control.md), [plan-i29-mixing-views.md](../development/plans/plan-i29-mixing-views.md); `devenv/j4/mixing.py` |
| `OC1` to `OC6` | `OC2` | the scenarios of the central heating held off above an outdoor temperature; `OC6`, of an outdoor sensor left out across a restart | [plan-w33-outdoor-cutoff.md](../development/plans/plan-w33-outdoor-cutoff.md); `devenv/j4/cutoff.py` |
| `VG1` to `VG6`, `LT1` | `VG3` | the planned scenarios of the limit of open valves, and of the least pause after heating (`LT1`); not written yet (they wait for VT 14 and two things the bench lacks, V14.1 and V14.2) | [plan-w61-enough-flow.md](../development/plans/plan-w61-enough-flow.md), "J4"; [the unreleased report](../testing/reports/unreleased.md) |
| `HV1` to `HV4` | `HV1` | the planned scenarios of the last valves held open for the boiler's pump; not written yet (they wait for VT 14 and a bench with valves in percent, step W9.6) | [plan-w61-enough-flow.md](../development/plans/plan-w61-enough-flow.md), "J4" |
| `DB1` | `DB1` | the scenario that mounts the plugin in the real VTherm Dashboard and checks that it draws | [plan-i25-hot-water-setpoint.md](../development/plans/plan-i25-hot-water-setpoint.md), I25.5; `devenv/j4/vt_dashboard.py` |
| `code a` to `code bg` | `code ad` | one J4 session: one version of the code, deployed and tested; the codes run in order, `a`, `b` … `z`, `aa` … `ap`, then `as` to `az` (no `aq`, no `ar`) and `ba` to `bg` | see the list below |
| `F-n` in a report's findings | `F7` | a finding of a J4 run | the test report, §7 |
| `L-n` in a report's findings | `L6` | a known limit found in a J4 run | the test report, §7 |

A scenario and a finding can share a code (scenario `F1` is the boiler's low-pressure fault,
finding `F1` a missing file in the simulator); the table it appears in tells which. A scenario
code is also a plan step's letter and number (`I1`, `W1`, `T1`, `U1` and more): the scenario's
code stands in the test reports and `devenv/j4/`, the step's in the plans.

Where each session's code is listed, by its letter:

| Codes | Report |
|---|---|
| `a` to `al` | [the test report of 0.2.3](../testing/reports/0.2.3.md), §4 (sections 4.1 to 4.26, one or more codes each; `ac` to `ai` in 4.23) |
| `am`, `an` | [the test report of 0.2.5](../testing/reports/0.2.5.md), §4 |
| `ao`, `ap` | [the test report of 0.2.7](../testing/reports/0.2.7.md), §4 |
| `as` to `au` | [the test report of 0.2.8](../testing/reports/0.2.8.md), §4 |
| `av` to `bf` | [the test report of 0.3.0](../testing/reports/0.3.0.md), §4 |
| `bg` | [the test report of 0.3.1](../testing/reports/0.3.1.md) |

Beside them, in the same folder, are the plain reports, `<date>-test-report.md`: one for each run
up to 0.2.7, some with the code in their name (`2026-12-18-ao-test-report.md`), and one for the
whole version since 0.2.8. The map of the reports is
[the reports' guide](../testing/reports/README.md).

Findings and limits are numbered through all the reports, they do not restart: `F1` to `F39` and
`L1` to `L56` are in §7 of the report of 0.2.3, `L57` to `L61` in the report of 0.2.5, `F40` and
`L62` to `L66` in the report of 0.2.7, `L68` to `L70` in §6 of the report of 0.2.8, `L71` to `L79` in §6 of the report of 0.3.0. `F14`, from the runs of 2026-10-14, is in the report of
0.2.3, §7.
