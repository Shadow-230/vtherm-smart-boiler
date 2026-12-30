# Plan W65 — The full set of tests on GitHub in about 6 minutes in place of 10½

Status: where this item stands is on [the board](../plan.md).

Plainly: every pull request into `qas` waits about 10½ minutes for the tests. Three small changes
bring that to about 6. The tests move to GitHub's free ARM machines, which run four tests side by
side where today's run two. The browser test, which would then be the slowest job, is split into
two. And a fault in how the tests freeze the clock, which burns processor time for nothing, is put
right. No test disappears, the number of parts stays six, and nothing a user installs changes.

**Start here:** the owner approved the plan on 2026-12-30 and answered W65-Q1 (a) and W65-Q2 (a)
(✅, below). The steps go in order, on one branch and with one pull request into `qas`.

## Where this comes from, and why

The owner, 2026-12-30 (translated from Polish): "Make an analysis of the optimisation, maybe
something more can be done than raising the number of parts"; then "yes" to a trial on ARM, and "b"
of three choices: the tests on ARM, the browser test in two, the clock fix. The measurements are in
`research/2026-12-30-ci-faster-than-parts.md` (git-ignored); the trial is the branch
`feature/ci-arm-trial` (f96eb481), five full runs by hand, all green, never merged.

| Median | Today, x64 (13 runs) | ARM trial (5 runs) |
|---|---|---|
| The slowest part | 533 s | 287 s |
| The browser | 374 s | 405 s |
| The whole wait | 630 s | 493 s, held up by the browser alone |

Expected (estimates): 21 s before the parts + 287 s + 64 s after them = about 6.2 minutes; with
the clock fix about 6. Without the browser's split about 7.7. Its longer half takes about 260 s,
just under the slowest part: making the parts shorter still would gain little more.

## Facts

Verified 2026-12-30 on `qas` 9fc51a3e, by file and line, run or page.

1. **The machines.** Every job of `tests.yml` says `ubuntu-latest`. `parts` (l.198) holds the core
   tests, lint and types beside the six parts, for both Home Assistant versions.
   `tests/test_release.py` l.4943 wants `documents` (l.416) on the same machine as `parts`.
2. **ARM.** `ubuntu-24.04-arm` is a standard machine, free for public repositories; there is no
   "latest" name for ARM (docs.github.com, "GitHub-hosted runners reference", read 2026-12-30).
3. **The trial left two things out.** The job `documents` was skipped, as in every run by hand; its
   tests ran on ARM inside the parts. And all five runs wrote a marker, but none accepted one.
4. **What a marker is compared by.** Only the fingerprint of the installed packages (`same`,
   `scripts/ci_select.py` l.524-531), never the machine. It belongs to one exact tree, which holds
   `tests.yml`: code tested on x64 is never confirmed by an ARM run, nor the other way round.
5. **A matrix's result** is `success` only where every leg passed: in our run 52415091211 four of
   the 14 jobs of `parts` failed and "Tests – full set" read `PARTS: failure`.
6. **The browser's runner takes a suite's name** (`frontend/e2e/run.mjs` l.21-28): none runs both,
   an unknown or empty one ends with code 2. A third suite added to its `SUITES` and not to the
   matrix would never run, with a green result: a test closes that hole (W65.2).
7. **The browser job's name** is looked up by `tests/test_release.py`, exactly (l.2821), and a name
   that holds an expression is not seen (`_job_names`, l.2795-2801); l.622 wants the exact command.
   No ruleset names it. Two legs cannot upload one artifact name.
8. **The early warnings** that run every test (l.711, l.796) run the same six parts on the
   supported Home Assistant version, with the newest upstream, not the pins, and print the versions
   they installed. On `main` they run every week.
9. **The clock fault.** asyncio runs a timer due before `time() + _clock_resolution` (Python 3.14,
   `asyncio/base_events.py` l.2025-2030). The frozen clock is the date in seconds (freezegun
   1.5.5, `api.py` l.218-224), so large that adding the resolution, 1e-9 s, changes nothing. A
   timer due exactly now never runs, and the loop polls with no wait: one worker made 470 684 such
   empty turns, all for the delayed writes of Home Assistant's `Store`. Only the tests have it.
10. **Jobs at once.** The account has 40 (`plan-w52-six-parts.md`, W52.0). A pull request starts 19
    in place of 18; beside a push's confirmation about 38 for a short moment.

Assumed: ARM machines stay as quick to get as in the trial (21 s at most); the clock fix breaks no
test (tried on two samples, a fortieth of the tests each; the pull request's run shows the rest).

## The changes

**A. ARM.** `parts` and `documents` say `ubuntu-24.04-arm`. All others stay on `ubuntu-latest`: the
page (no gain, and the committed page is checked where it is today), the browser (slower on ARM),
the small jobs (they use that machine's own Python 3.12), and the early warnings (they keep the
tests on x64, W65-Q1). The core job goes with the parts, though it is not the slowest: the marker
wants one package list for all jobs of a version, and two kinds of machine could install two.

**B. The browser in two.** One job `browser`, now a matrix, so `ci_select.py`, the verdict and the
marker need no change (fact 5). The forms, fixed for the two writers; all else stays in both legs:

```yaml
    name: The Boiler page in a browser – ${{ matrix.suite }}
    strategy:
      fail-fast: false
      matrix:
        suite: [dashboard, page]
    # the step that runs the tests, its "if" unchanged
        env:
          SUITE: ${{ matrix.suite }}
        run: E2E_REQUIRED=1 npm run e2e -- "$SUITE"
    # the upload
          name: screenshots-${{ matrix.suite }}
```

**C. The clock.** In `tests/integration/conftest.py`: the constant `LOOP_CLOCK_RESOLUTION_S = 1e-5`
and one automatic async fixture that sets the running loop's `_clock_resolution` to it: about 40
times the frozen clock's smallest step, far under any delay the plugin sets. The core run never
loads that file. Three files in `tests/sim` also use `hass` (`test_layouts.py`,
`test_mixing_component.py`, `test_second_circuit.py`) and stay as they are, no slower than today.

## For the owner

### ✅ W65-Q1 How often the tests still run on x64

After W65 a pull request runs no Python test on x64 at GitHub; only the page and the browser stay
there. What remains on x64 at every change is the local set before the pull request: the core tests
and the touched files' tests. The plugin is pure Python (its one requirement is `vtherm_api`), and
five ARM runs of every test found no difference: a fault on x64 alone is very unlikely, not
impossible.

- (a) **By the early warnings only** (recommended; the owner's answer, 2026-12-30): every week on
  `main`, and on `qas` when Claude starts them at a session's start after 7 days. What this leaves
  open: a release can reach users with no full Python run on x64 of its code, as `main`'s weekly run
  tests code already released; and the oldest Home Assistant version is tested in full on ARM alone.
  A red early warning can mean upstream or x64: where the versions its log prints are the pins and
  the same commit's ARM run is green, it is x64 (or a flaky test); where they are newer, upstream is
  looked at first. No extra wait.
- (b) As (a), and also by hand on `qas` before each pull request into `main`: every release's code
  has a full run on x64. A run by hand accepts no marker, so it repeats the full ARM set too: about
  32 jobs, 10 minutes in the background. `CLAUDE.md`'s rule against such a run then changes.
- (c) At every pull request, one version on x64: the wait stays about 10 minutes.

### ✅ W65-Q2 What becomes of W51 (the tests without Home Assistant run once, not twice)

W51 is held until W52's measured runs. On x64 its gain was about 0.7 minute; on ARM it is about 20
to 25 seconds (an estimate), and the browser is close behind the parts. It moves 14 files, and
those tests would run on one version only.

- (a) **Close it unbuilt** (recommended; the owner's answer, 2026-12-30). Its plan stays as
  history; the board says why.
- (b) Keep it held, and decide after W65's measure.
- (c) Build it after W65.

## Steps

- **W65.1** ✅ (main session) — `tests.yml`: A and B, a commit each, with the comments that no longer
  hold: the header (l.24, l.32-53), those above `browser`, `documents` and the early warnings (which
  jobs run on ARM, why the others stay), l.607. `pyproject.toml` l.39-40: the two workers.
- **W65.2** ✅ (`sb-test-writer`, beside W65.1, from this plan) — three commits: A's tests, B's
  tests, C with its own.
- **W65.3** ✅ (`sb-code-critic`), **W65.4** ✅ (`sb-docs-writer`, then `sb-docs-critic`).
- **W65.5** ✅ (main session) — the local set once: the repository's guards, `ruff`, `mypy`, the core
  tests, `tests/test_release.py`, `tests/test_ci_select.py`, the documents' tests and, in
  `tests/integration/`, `test_loop_clock.py`, `test_control_clock.py`, `test_history_copy.py` and
  `test_setup.py` (C touches every integration test; these lean on timers). The owner grants the
  `workflow` scope for the push and takes it back; a later fix to `tests.yml` needs it again.
- **W65.6** (main session) — reads the push's run after the merge, the first pull request of
  documents alone and the first one into `main`; after ten green runs, the measure. Deletes the
  trial's branch.

**The first runs.** The pull request finds no marker for its tree, tests everything and leaves one.
The push after its merge is the first to accept a marker written on ARM: expected, confirmed in
about two minutes, and the first pull request into `main` likewise, within 7 days. If the packages
differ or the comparison fails, that job runs its tests; where some jobs of a version confirmed and
others tested, the check is red and all are run again. Never is code let through untested.

## The tests

`tests/test_release.py`:
- A: `parts` and `documents` say exactly `ubuntu-24.04-arm`, every other job of the three workflows
  exactly `ubuntu-latest`. Negative, on changed copies: `documents` on another machine than `parts`;
  an early warning on ARM.
- B: the matrix `suite` holds exactly the names of `SUITES`, read from `run.mjs`, with no `include`
  or `exclude`; `fail-fast` is off; the command takes the suite from `SUITE`; the artifact's name
  holds it. Negative: a suite in `run.mjs` only, in the matrix only, or named twice; a command with
  no suite or a fixed one; a fixed artifact name; a `SUITES` line the test cannot read.
- `_ids` finds the browser's job by the start of its name. The tests that a failed, cancelled or
  skipped browser makes the check red and leaves no marker (l.4865, l.5162, l.5579) stay.

`tests/integration/test_loop_clock.py` (new; a counted number of loop turns, never a wait):
- `hass.loop` holds the constant; a timer due exactly at the frozen time runs within ten turns.
- The fault itself: with 1e-9 put back, that timer has not run after 1000 turns. If this ever fails,
  Python or freezegun has cured it and the fix can go.
- Negative: a timer due 1 ms after the frozen time has not run after 1000 turns.

## What can go wrong, and how it is measured

- **ARM machines are slow to come, or a test fails only there**: A's two commits, the workflow's and
  its tests', are reverted together (the `workflow` scope again). B goes back the same way, by its
  two; C by its one. Each stays useful without the others.
- **A test leaned on a timer that never ran**, or flakes with four side by side: the test is put
  right; a real fault of the plugin goes to the owner first.

The measure: the first ten green, first-attempt full runs on pull requests into `qas` — the wait,
the slowest part, both browser legs, each job's wait for its machine, the number of tests.
**Success** is a median wait of 7 minutes or less and no failure on ARM alone. **Going back** is
proposed to the owner where the median is over 8½ minutes because of the machines, or two runs were
red because of ARM alone. The report says whether W52-Q3's limits (9 and 4 minutes) still fit.

## Documents to change

English with its Polish twin; no changelog entry, as nothing a user installs changes.

- `docs/en/development/plan.md`: the row W65; W51's row by W65-Q2. `docs/en/technical/technical.md`:
  l.1632-1643 (the parts, the early warnings), l.1663-1674 (the browser tests).
- `CONTRIBUTING.md`: l.70-78 (the parts' machine), l.94-96 ("only when both did"), l.128 ("The
  page's two jobs"), l.148, the early warnings (x64, and why). `CLAUDE.md`: only by W65-Q1 (b).

## J4 impact and out of scope

J4: none. Only the workflow, the tests' set-up and documents change; no code of the plugin, the J4
runner or the deploy, and none of the three `frontend/e2e/` modules J4 loads. Out of scope: joining
the closing jobs, asyncio's debug mode off, another number of parts, larger machines.
