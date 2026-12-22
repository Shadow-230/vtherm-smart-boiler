# Plan W52 — The tests outside core in six parts in place of four

Status: where this item stands is on [the board](../plan.md).

Plainly: GitHub runs the tests that need Home Assistant in four parts side by side, for each of
the two Home Assistant versions. The slowest of the eight parts sets how long a pull request
waits. Dealt into six parts, each part holds a third fewer tests, and the wait falls by about two
minutes, from about 10½ to about 8. No test is dropped, nothing a user installs changes, and the
rule that nothing reaches `qas` or `main` untested stays as it is. The number of parts is also
made to come from one place and to be checked while the run goes on, so that a wrong number can
never leave tests unrun with a green result.

## Start here

The owner answered W52-Q1 to W52-Q3 on 2026-12-22 (✅, below): (a), (a), (a) — six parts, the
early warnings on the same parts, a look at each regular release's bookkeeping. W52.0 is
answered too (✅). It is built second (the order the owner agreed to: W48, W52, W51, W49; W50 is
closed unbuilt). W52.1 to W52.4 are built (✅). Next: W52.5 with the pull request, whose own
run is the first with six parts, then W52.6 after ten green runs.

## Where this comes from

- The owner, 2026-12-22 (translated from Polish), after asking how the tests on GitHub ran since
  W37: do all five options, each with its own analysis and plan ("analysis and a plan are needed
  for every variant that changes the approach"). This is one of the five (W48 to W52).
- W37 (`plan-w37-ci-stages.md`): its trial of four workers (W37.1, −11.5 %, not kept) and its
  "possible later steps, not planned" (l.1465-1470), which name "parts dealt by duration".
- The measured runs: the main session's lists from GitHub's API in `.tmp/ci-usage/` (`runs.tsv`,
  `jobs/<run id>.jsonl`, the part logs in `logs/`), 2026-12-20T18:00Z to 2026-12-22T20:21Z. Every
  figure below was read from those files for this plan; none is taken from an earlier draft.
- A critic's review of the first version (2026-12-22): the number in the command was not checked
  at run time (now W52.1), the measure, the rule for later, facts and tests put right.

## Why

A pull request into `qas` runs the full set once (W37). Its wait has grown in two days (green
first-attempt runs on pull requests into `qas`):

| Day | Runs | Wait (median) | Mean part | Slowest part (median) |
|---|---|---|---|---|
| 2026-12-20 | 10 | 451 s | ~310 s | ~365 s |
| 2026-12-21 | 16 | 594 s | ~400 s | ~500 s |
| 2026-12-22 | 7 | 624 s | 445 s | 544 s |

The step came with W39's tests (#564). The tests outside `tests/core` grew from 10 966 to 13 898
(+27 %); the time pytest spends on them, four parts of one version summed, from 908 s to 1669 s
(+84 %). The minutes cost nothing (the repository is public). What costs is the wait: each pull
request waits for its slowest part, and a failed run (4 of 36 pull requests failed their first
run) waits that time again.

## Facts

Verified (file and line, run id, or page with the date read):

1. **How the parts are dealt.** `tests/parts.py` l.27-35: `--part K/N` keeps every N-th test of
   the collection from the K-th; N comes from the command line, nothing in `tests/parts.py` or
   `tests/conftest.py` (l.36-44) names four. The tests left out are reported as deselected; the
   final line of a part's log does not show how many (run 51153550316, part logs).
2. **Where "four" is written by hand.** `.github/workflows/tests.yml`: the parts' matrix
   `part: [core, "1", "2", "3", "4"]` (l.195), the job's and the step's names
   `format('part {0} of 4', …)` (l.186, l.252), the command `--part "$PART/4"` (l.267); the same
   matrix, names and command in the two early warnings that run every test: newest `vtherm_api`
   (l.653, l.663, l.676, l.687) and newest VT and SmartPI (l.729, l.739, l.786, l.799); comments
   that count four or five parts or ten Python jobs (l.30-38, l.397, l.438, l.529-530).
   `scripts/ci_select.py`: `PARTS = ("core", "1", "2", "3", "4")` (l.39), read by
   `confirmed_ok` (l.485-505), `gather` (l.520-560), `build_marker` (l.606-680) and the
   `compare --part` choices (l.1198); texts that count: "all five parts tested" (l.552), "the five
   parts installed different packages" (l.658), docstrings l.492, l.619. The kinds of a part's
   files: `_KINDS = ("coverage.", "installed.", "confirmed.")` (l.76). `pyproject.toml` l.38-40
   (the workers' comment) names no number of parts.
3. **The tests that hold the number.** `tests/test_ci_select.py`: `PART_NAMES` (l.82) checked
   against `PARTS` (l.296-300), part "4" written out (l.1392, l.1582, l.1620, l.1769, l.2803),
   part "5" as the file beyond the count (l.1390, "sixth-file"), `--part 9` and `--part ""` as
   unknown parts (l.2712). `tests/test_release.py`: the matrix written out (l.311), the count
   tied to the command and the name (l.327-329), the early warning's `--part "$PART/4"` (l.424),
   `CI_PARTS` (l.2516) used across the jobs' tests (l.3528, l.3634, l.3957-4144), `CI_PARTS[:4]`
   meaning "one part missing" (l.4057-4083, l.4441), `--part {part}/4` (l.3803), "five" in test
   names (l.3957, l.3966, l.3977, l.4007, l.4144, l.4608), the early warnings' matrix equal to
   the parts' (l.4608-4613). It copies `scripts/ci_select.py` into a box (l.2762) and loads a
   script by `importlib` (`_release_script`, l.513-520); it does not import `ci_select.py`.
   `tests/test_parts.py`: counts 1, 2, 3, 4, 7 (l.12), the spread over four (l.25-37), `K/4`
   cases (l.40-47).
4. **No ruleset names a part.** The one required check is "Tests – full set"
   (`.github/rulesets/qas.json` l.50, `main.json` l.53); `release-tags.json` has none.
5. **The marker is bound to the exact tree.** Its artifact is `full-set-<tree>` (`tests.yml`
   l.140, l.582), the tree is `git rev-parse 'HEAD^{tree}'` of the code checked out (l.106,
   l.547), and `accept_marker` refuses a marker whose `tree` differs or whose `version` is not 1
   (`ci_select.py` l.336-338). The tree holds `tests.yml` and `ci_select.py`, so a tree with four
   parts and a tree with six are never the same tree. The marker's content holds no part count
   (l.666-676). GitHub: "Each workflow run will use the version of the workflow that is present
   in the associated commit SHA or Git ref of the event"; for `pull_request` that is the merge
   commit `refs/pull/N/merge` (docs.github.com, "Workflows" and "Events that trigger workflows",
   read 2026-12-22). So the workflow and the tree a run tests always belong together.
6. **What fails closed today, and what does not.** `gather` fails where a part of `PARTS` has
   neither a coverage nor a confirmed file, or a file names a part outside `PARTS` (l.536-550);
   `confirmed_ok` wants the confirmed files of exactly `PARTS` (l.500-505); `build_marker` writes
   no marker unless the installed list of every part of both versions is there (l.637-658). So a
   matrix that differs from `PARTS` fails the run. **But the N in `--part "$PART/N"` is checked
   by nothing at run time.** With the matrix and `PARTS` at four and a command at `/6` (a half
   done change, or a revert of one of the two), parts 1–4 of 6 run, a third of the tests never
   run, and the floors, the verdict and the marker all pass. The other way (matrix and `PARTS`
   at six, a command at `/4`) is safe: `parse_part` refuses `5/4`. The only guard today is
   `tests/test_release.py` l.327-329, itself a test in one of the parts. This gap exists with
   four parts already; W52.1 closes it.
7. **A part's fixed cost** (run 51153550316, part 1 of the supported version, its log and its
   steps): job set-up 1 s, checkout 2 s, Python, packages and VT 16 s; pytest's start, its two
   workers and the collection of every test before the first result 27 s (19:49:51.7 →
   19:50:18.6); upload and closing 4 s. Over 70 part and core jobs of seven runs: checkout 1–3 s,
   the environment 11–17 s (one 24 s). Over the four parts of that run's supported version, job
   time less the span from the first result to the last: 55–61 s. Each worker collects every
   test and then keeps its part (fact 1), so this cost does not shrink with more parts.
8. **The time outside the parts** ("What to run" before; the two floors jobs, "Tests – full set"
   and "Full set passed" after): wait less slowest part, median 92 s over the seven green runs of
   2026-12-22.
9. **The spread between parts.** Over the 34 green first-attempt pull-request runs, the slowest
   part is 1.12–1.42 times the mean part (median about 1.22), the same on each day although the
   mean grew from about 300 s to 450 s. Two causes, both seen:
   - *The runner's speed.* In run 51153550316 (green) part 1 took 342 s on one version and 549 s
     on the other, with the two versions' four parts summing to nearly the same (1 813 s and
     1 823 s). The core job takes 71–113 s from run to run (71 s in run 51135887092).
   - *Where the heavy tests land.* Over the seven runs of 2026-12-22 (14 values per part), part 4
     averaged 485 s and part 3 377 s against a mean of 435 s. The heaviest single test,
     `test_acceptance.py::test_tpi_zones_under_control_with_the_heating_read_back[8.0]`, takes
     41–87 s (41 s in run 50666094043, 53–54 s on 2026-12-21, 84–87 s on 2026-12-22). Each test's
     part is set by its position, so a test added earlier in the collection moves every later one
     to the next part.
10. **Jobs at once.** A full run on a pull request starts 12 test jobs at once (10 Python jobs,
    the page, the browser), beside Validate's 2. The most jobs seen running at once in the 167
    runs: 27, at 2026-12-22T15:52:28Z (pull request run 51100863506 beside the run by hand
    51101290152 with its early warnings). No job of the 167 runs waited more than 24 s to start.
11. **GitHub's limit** (docs.github.com, "Actions limits", "Job concurrency limits for
    GitHub-hosted runners", read 2026-12-22): 20 jobs at once on the Free plan, 40 on Pro, 60 on
    Team, 500 on Enterprise; GitHub Support can raise them. The page gives no separate figure for
    public repositories, does not say whether the limit is per account, and does not say what
    happens to a job over it; its general rule is "Unless otherwise stated, the expected behavior
    when a limit is reached is that the workflow/job will get cancelled." Fact 10's 27 is above
    the Free plan's 20: the account's limit is higher (the plan is not known here).
12. **A confirming push** (run 51064328931): each Python job installs its packages, compares them
    with the marker and stops: 19–25 s each; the push run took 113 s.
13. **The browser job** takes 215–306 s (215 s in run 50908714184): it is the next longest job
    once the parts are short enough.
14. **The J4 runner reads nothing of this.** No file under `devenv/` reads `tests.yml`,
    `ci_select.py`, `tests/parts.py` or `--part`; `scripts/deploy_test.sh` names `ci_select.py` in
    a comment only (l.444).

Assumed (not settled):

- A1. The account's limit of jobs at once: above 20 (fact 11), not known exactly. W52.0 asks.
- A2. What GitHub does with a job over the limit: in practice it waits in the queue; the limits
  page does not say so, and its general rule says "cancelled". Either way the run is never less
  tested: a part that does not succeed fails "Tests – full set". A cancel would cost a new run.
- A3. `PYTEST_XDIST_WORKER` names each pytest-xdist worker (`gw0`, `gw1`, …) and the hook of fact
  1 runs in each worker; the coder checks both in the installed pytest-xdist 3.8.0 before W52.1's
  record is written by one worker only.
- A4. The model below: each part takes its fixed cost (fact 7) plus its share of the tests,
  widened by the spread. It is fitted to one day's seven runs; the spread is noisy (fact 9).

## Analysis

### How the wait is made

Wait = time outside the parts (fact 8, ~90 s) + the slowest part. A part = its fixed cost (fact
7, ~55 s) + its share of the tests. On 2026-12-22 the tests' share over four parts of one version
was about 4 × (445 − 55) ≈ 1 570 s; the slowest part was 544 s against a mean of 445 s.

How the spread changes with more parts is not certain, so the table gives two bounds:

- *If slow runners are the main cause*, every part is late by the same share of its length, so
  the lateness shrinks as the parts shrink; with more jobs there are a few more chances to draw a
  slow runner.
- *If heavy tests landing by chance are the main cause*, the lateness shrinks more slowly than the
  parts do, as a heavy test is just as long in a short part.

| Parts | Python jobs at once | Slowest part | Wait | Saved against today |
|---|---|---|---|---|
| 4 (today) | 10 | ~545 s | ~10.4 min (measured 624 s) | — |
| 5 | 12 | 452–463 s | ~9.0–9.2 min | ~1.2–1.4 min |
| 6 | 14 | 390–407 s | ~8.0–8.3 min | ~2.1–2.4 min |
| 8 | 18 | 310–336 s | ~6.7–7.1 min | ~3.3–3.7 min |

How sure: the model's four-part wait is 90 + 544 = 634 s, 10 s above the measured 624 s; the
savings are taken from the measured figure, so they may be about 10 s too large. The other rows
are estimates to about ±½ minute. Each extra part adds its fixed cost twice (both versions):
about 4 job-minutes a run for six parts, free on a public repository. The savings shrink with
each part (5→6 about 1 min, 6→8 about 1¼ min for two more), and at eight the browser job (fact
13) is close to setting the wait itself.

### The variants

**(1) Six parts.** Changes the matrix, the names and the command in `tests.yml` (three jobs),
`PARTS` and its texts in `ci_select.py`, and the tests that hold the number (fact 3); with it,
the number checked at run time (below). Saves about 2 minutes on every pull request and on every
repeat after a failure. What could go wrong: a test that passes only after another test in the
same process now has other neighbours and fails — already possible today, as the workers steal
tests in a different order on each run; the pull request's own full run shows it. More jobs at
once (16 test jobs, 18 with Validate): within what was seen (fact 10).

**(2a) Five parts.** The same change; saves about 1¼ minutes; 12 test jobs at once. Half the
gain of six for nearly the same work.

**(2b) Eight parts.** Saves about 3½ minutes, but 20 test jobs at once (22 with Validate; up to
about 40 for a minute when a push's confirmation overlaps the next pull request's start), above
the Free plan's 20 and near Pro's 40 (fact 11); the browser job then nearly sets the wait, so a
ninth part would gain nothing. More than needed now.

**(3) Four parts dealt by measured duration** (W37's possible later step). Needs a list of every
test's duration, kept up to date (a stale entry deals a new test blind), per Home Assistant
version, and either a new package (`pytest-split`, the owner's consent first) or our own code
reading the list. It removes only the share of the spread that comes from where heavy tests land
(fact 9), not the runner's speed: between nothing and about a minute saved, with a list to keep
for ever. Not worth it beside more parts.

**(4) Do nothing.** No work. The wait stays about 10½ minutes and grows with every new test;
each failed first run costs that time again. The unchecked number (fact 6) stays a gap.

### The number checked at run time

Whatever the count, the number in the command must never be able to differ from `PARTS` without
the run failing (fact 6). So:

- **One source.** The tests step asks `scripts/ci_select.py` for its part's `K/N`, N = the number
  of parts in `PARTS` (a new `split --part=K` command); no workflow command writes N by hand. The
  matrix stays the only other place, and a matrix that differs from `PARTS` already fails
  (fact 6).
- **A record of what each part ran.** Given `--part-record=<file>`, the hook of fact 1 writes, from
  one worker, the part's `K/N`, the number of tests collected and the number kept. The tests step
  hands it on with the coverage (`record.<group>-<part>.json`, a new kind beside fact 2's three).
- **Checked where the result is judged.** `gather` and `build_marker` refuse — the version fails,
  no marker is written — where a part that tested has no record, a record that does not parse,
  K other than its part, N other than the count in `PARTS`, a `collected` that differs between
  the version's parts, or `kept` figures that do not add up to `collected`. A record beside a
  confirmed file, or for the core part, fails as a stray file. The last check also proves, in
  every run, that every test ran once.
- **The early warnings** take `K/N` from the same command and check their own record in a step
  after the tests (`check-record`): a wrong K or N, or no test kept, fails that job. They have no
  gathering job, so the sum is not checked there; they gate nothing.

**The forms, pinned for the two writers** (the main session, 2026-12-22; the coder and the test
writer work side by side and must meet here):

- `python scripts/ci_select.py split --part=K` prints `K/N` and a line end on standard output and
  exits 0, N being the number of parts in `PARTS` beside `core`. For `core`, an empty value or a
  part `PARTS` does not hold it prints nothing on standard output and exits with another code.
- The record is one JSON object in UTF-8, `{"part": "K/N", "collected": <int>, "kept": <int>}`:
  `collected` the tests the run collected before they were dealt, `kept` those this part runs.
  pytest writes it to the path given as `--part-record=<file>`, whole or not at all (written
  beside and moved into place). The tests step names that path `.tmp/record.<group>-<part>.json`,
  and `gather` and `build_marker` read it under that name in their folder.
- `python scripts/ci_select.py check-record --part=K --record=<file>` exits 0 where the record is
  good for part K of `PARTS` and keeps at least one test; else it says why on standard error and
  exits 1.

### Jobs side by side

With six parts: a pull request starts 16 test jobs at once and Validate 2: 18, under even the Free
plan's 20. A confirming push starts the same 16 (seven per version, the core included) for about
20 s each (fact 12). For short moments more run at once: a push's confirmation overlapping the
next pull request's start, up to about 36 for under a minute; the weekly schedule, or a run by
hand with both test early warnings at six parts, about 33 for some minutes. Today's 27 ran with
no wait over 24 s (fact 10), so the account's limit is above 20; with Pro's 40 six parts fit,
with eight parts those moments reach about 40. Where a limit is met (A2), the run is slower or
cancelled and must be run again — never less tested. W52.0 settles the limit before the switch,
and the measure after reads every job's wait.

### The marker across the change

- *A four-part marker read by a six-part run*: impossible. The marker names its tree, and the
  workflow comes from that tree (fact 5); a six-part tree differs from every four-part tree. The
  first run on the six-part tree finds no marker and tests everything.
- *A revert*: the reverted tree is the old tree byte for byte only where nothing else changed;
  then its old marker (under 7 days) is read by the old workflow and `PARTS`, which agree with it.
  Any other tree finds no marker and tests.
- *A mismatch inside one tree*: the matrix against `PARTS` fails already (fact 6); the command's
  N against `PARTS` fails with the record (above).
- *Coverage*: each part uploads its coverage file; the floors job combines whatever its pattern
  finds (`tests.yml` l.431-472) and `gather` checks that every part of `PARTS` is there. Every
  test runs once (fact 1, and now the record), so the combined coverage is the same.

### What the number should follow from now on

See W52-Q3. Whatever the rule, a change of the number keeps the flow of `CLAUDE.md` ("Building a
step with subagents"): a short addition to this plan with the new number and its figures, the
plan critic, the owner's approval, then W52.0 to W52.5 with the new number.

## Decided without a question, and why

- **The number is checked at run time** (above): the cautious choice; without it a slip in one
  line leaves tests unrun with a green result.
- **The marker keeps its form** (`version` 1, no part count): the tree already binds it (fact 5).
- **The texts stop counting**: "all parts tested", "the parts installed different packages", the
  comments "every N-th test", so that a later change touches only `PARTS` and the matrices (and
  the jobs' names, which GitHub cannot take from `PARTS`).
- **The workers stay at two** (W37.1 decided it); `pyproject.toml` does not change.

## For the owner

### ✅ W52-Q1 How many parts

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: six parts.

- (a) **Six.** About 2 minutes less on every pull request (10½ → about 8); 16 test jobs at once.
- (b) Five. About 1¼ minutes less; 12 jobs at once.
- (c) Eight. About 3½ minutes less; 20 jobs at once, above the Free plan's limit and near Pro's;
  the browser job then nearly sets the wait.
- (d) Four, dealt by each test's measured duration. Between nothing and about a minute less, and
  a list of durations to keep (perhaps a new package).
- (e) As today (the run-time check of the number can still be built alone).

Recommended: **(a)**. It takes most of the gain within the number of jobs already seen at once.

### ✅ W52-Q2 The early warnings' parts

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: the early warnings use the same parts
as the full set.

The two early warnings that run every test (newest `vtherm_api`; newest VT and SmartPI) run the
same parts as the full set today, and a test says so.

- (a) **The same parts as the full set.** A push run with the VT and SmartPI early warning takes
  about 7½ minutes in place of 9½; four more jobs at once while it runs.
- (b) They stay at four parts. Fewer jobs at once on the weekly schedule; that test changes, and
  their matrix keeps a number of its own (checked by their record).

Recommended: **(a)**: one number in one place, and a shorter wait where an early warning runs. If
W50 is built, they run less often and the difference is smaller.

### ✅ W52-Q3 A rule for later

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: a look at each regular release's
bookkeeping.

- (a) **A look at each regular release's bookkeeping** (`CLAUDE.md`, "How a release is made",
  step 7, which already recurs): the main session reads the last ten green full runs on pull
  requests into `qas`. Where the median wait is over 9 minutes and a part is the slowest job in
  most of them, it proposes one part more; where the median slowest part is under 4 minutes, one
  fewer. A proposal goes through the flow (a short addition to this plan, the critic, the
  owner's approval), with W52.0 repeated for the new count. One line in `CLAUDE.md`'s step 7 and
  the rule in `CONTRIBUTING.md`.
- (b) As (a), and also at a session's start when the last look is over 7 days old, beside the
  early warnings' look: earlier notice, a standing task for every session.
- (c) **No rule** — the minimal option: nothing is added to `CLAUDE.md`; each change of the
  number is a new item, found when someone notices the wait.

Recommended: **(a)**: it rides on a task that already recurs and adds no new standing work; (c)
is the choice if the owner wants nothing beyond this item.

## Steps

- **W52.0** ✅ (the owner, 2026-12-22: the account is on GitHub Pro — 40 jobs at once by
  fact 11's page; six parts need 18 with Validate and about 36 in short overlaps, under it;
  eight parts would reach about 40 in those overlaps) (main session, before any code) — the
  account's limit of jobs at once (A1): the
  owner is asked which plan the account has, or whether GitHub raised its limit (the limits page,
  fact 11, gives the figure per plan). Where it is under what the count needs (six parts: 18 for a
  pull request with Validate, about 36 for the short overlaps), the owner is told before W52.3
  what that costs (A2). Repeated for every later change of the count.
- **W52.1** ✅ (`sb-coder`) — `scripts/ci_select.py`: `PARTS` with the parts of W52-Q1; `split`
  (prints `K/N` for a part, refuses core and unknown parts); `check-record` (one record against
  `PARTS`, for the early warnings); `record.` among the kinds; the record's checks in `gather`
  and `build_marker` as "The number checked at run time"; the texts and docstrings of l.492,
  l.552, l.619, l.658 without a count. The coder first checks A3.
- **W52.2** ✅ (`sb-test-writer`, beside W52.1, from this plan) — `tests/conftest.py`: the
  `--part-record` option and its record, written by one worker (A3) or by the only process; and
  `tests/test_ci_select.py`, `tests/test_release.py`, `tests/test_parts.py`, as "The tests" below.
- **W52.3** ✅ (main session) — `.github/workflows/tests.yml`: the three matrices (by W52-Q2),
  the names `part {0} of N`, the three commands taking `K/N` from `split` and passing
  `--part-record`, the record moved and uploaded with the coverage, the early warnings'
  `check-record` step, the comments of fact 2 without a count where they can. Its push needs the
  owner's `workflow` scope, granted for that one push and taken back at once (`CLAUDE.md`); it is
  the last push of the branch. A fix after a failed first run that touches `tests.yml` needs the
  owner's grant again, for that push.
- **W52.4** ✅ (`sb-docs-writer`) — the documents below; by W52-Q3, the rule into
  `CONTRIBUTING.md`; `CLAUDE.md`'s line by the main session.
- **W52.5** (main session) — the local set once, when all of W52.1 to W52.4 is in (`CLAUDE.md`,
  "Local tests"): `ruff check .`, `ruff format --check .`, `mypy` and
  `mypy --python-version 3.12 scripts/ci_select.py`; the core tests without Home Assistant (asked
  for on any Python change); `tests/test_ci_select.py`, `tests/test_release.py`,
  `tests/test_parts.py`, and the drift guard (`-k drift_guard`) as a test now loads
  `ci_select.py`. Then one pull request into `qas`; its full run is the first six-part run.
- **W52.6** (main session, after ten green pull-request runs) — the measure below, written into
  `research/` (dated) and reported to the owner, with the question on W51 it was held for
  (`plan-w51-tests-without-home-assistant.md`, "Start here").

Undo of each step: its commit reverted; W52.3's revert needs the workflow scope again.

## The tests

Each asserts the outcome at the required check's level: "Tests – full set" never passes, and no
marker is written, unless every part of every version tested or confirmed, and every test ran
once.

`tests/test_parts.py` and the hook (`tests/conftest.py`):
- Positive: counts 5, 6 and 8 hold every test once (l.12's list); with six parts a file spreads
  over all six in order, the parts' sizes differing by at most one; with `--part-record` the
  record names `K/N`, the collected and the kept counts, and the six records' kept counts add up
  to the collected count.
- Negative: `0/6`, `7/6`, `6/0`, `6`, `1/6/2`, `a/6` refused before any test runs; a record path
  in a missing folder fails the run, never a silent skip; without `--part` no record is written.

`tests/test_ci_select.py`:
- `PART_NAMES` follows W52-Q1; `test_constants` checks it; l.1390's file beyond the count becomes
  part "7"; the "4" of l.1392, l.1582, l.1620, l.1769, l.2803 becomes the last part.
- `split`: each part gives `K/N` with N the count; core, `0`, `7`, `""` and `9` refused.
- `gather`: all parts tested with good records → `tested`; all confirmed, naming the marker →
  `confirmed`. Negative: the last part missing; the files of a four-part run only (core, 1–4)
  under six-part `PARTS`, never `confirmed`; a file or record for part 7; one part with both
  files; a record beside a confirmed file; a record for core; some tested, some confirmed →
  `mixed`. And the record (the critic's case): every part's records saying N = 4 under six-part
  `PARTS` (N too small), or N = 8 (N too large), K other than the part, a missing or unreadable
  record, `collected` differing between parts, `kept` adding up to less or more than
  `collected` → `failed`.
- `confirmed_ok`: the confirmed files of every part → true; one fewer, or one more (part 7), or
  part 6 naming another run or digest → false.
- `build_marker`: every part's installed list and record good → a marker; part 6's list or record
  missing, its digest differing, N too small or too large, the kept counts not adding up, or a
  confirmed file among them → no marker, with its reason.
- `check-record`: a good record → exit 0; N too small, N too large, K wrong, no test kept, a
  missing or unreadable record → the job fails.
- `compare`: `--part 6` accepted; `--part 7` and `--part 0` refused, nothing confirmed (beside
  l.2712's `9` and `""`).
- The texts: no message of `ci_select.py` names a number of parts.

`tests/test_release.py`:
- The parts' matrix equals `["core", "1", … "N"]` and equals `PARTS`, read by loading
  `scripts/ci_select.py` with `importlib` as `_release_script` (l.513-520) does; the names say
  `of N`; no command in the parts or in either early warning writes a number after `$PART/`, each
  takes `split`'s output and passes `--part-record`; the early warnings' matrix by W52-Q2 and
  their `check-record` step.
- `CI_PARTS` follows; "one part missing" uses `CI_PARTS[:-1]` (l.4057-4083, l.4441) so it stays
  one; the box run of the tests step passes `--part 6/6` and a record for part 6 and no `--part`
  for core (l.3803); the box run with the record missing or naming `6/4` fails the gathering;
  the test names and docstrings drop "four" and "five" (l.3957, l.3966, l.3977, l.4007, l.4144,
  l.4608).
- Negative: a matrix and `PARTS` that differ fail the tie test; a command with a written number
  fails it; an early warning with another matrix fails l.4608's test (or, by W52-Q2 (b), its new
  form).

## Risks

- **A hidden order between tests**: a test that leans on an earlier one fails with new
  neighbours. Seen in the pull request's own run; the test is put right, the count stays.
- **The jobs' limit** (A1, A2): a slower run, or a cancelled one to run again; never a less
  tested one. W52.0 checks first; the measure reads each job's wait.
- **The record itself is wrong** (written by no worker, or twice): the checks fail the run, so the
  cost is a red run, found in the pull request's own run, not tests silently left out.
- **The estimate is off**: the gain may be 1½ rather than 2½ minutes. The measure shows it.
- **A slow tail at the end of a part**: with shorter parts, a heavy test that starts late keeps
  one worker busy while the other is idle. Small at six parts (a part is about 260 s of tests);
  larger at eight.

## How it is measured after

Over the first ten green first-attempt runs on pull requests into `qas` after the merge, against
the seven of 2026-12-22, read from GitHub's API as `.tmp/ci-usage/` did (each job's
`created_at`, `started_at`, `completed_at`, and the parts' logs). The tests keep growing, so the
raw wait alone can hide or fake the gain; each run is judged against its own volume of tests:

- the volume: pytest's time over the parts of the supported version, summed (the "in … s" of each
  part's last line; 1669 s over four parts on 2026-12-22);
- the slowest part against what that volume predicts: 55 s + 1.25 × volume ÷ N, N = the count.
  The gain is the difference between that prediction for four parts and the measured slowest
  part. Expected: about 2 minutes;
- beside it, the raw wait (median; first job created to last job completed) and the slowest part
  (median), against 624 s and 544 s;
- each job's wait to start (started less created): a part over 60 s means the jobs' limit was met;
- every test once: the records' check passed in every run (now part of the run itself);
- the confirming push run: about two minutes as before.

Kept where the gain against the volume is at least 1 minute and no job waited over 60 s; else
the owner is told, with the figures, and decides between a revert and another count.

## How it is taken back

Revert the pull request (one push, with the workflow scope for it). Nothing is stored elsewhere:
no ruleset, marker form or setting changes. The reverted tree finds no marker unless it is an
earlier tree byte for byte, and tests everything. Where only the count goes back and the
run-time check stays, that is a change of the count (W52-Q3's flow).

## Beside the other four

- **W51** (tests with neither Home Assistant nor the plugin in a part of their own, run once)
  edits the same lines: `PARTS`, the matrices, the command's `case`, and the same tests. It also
  makes these parts smaller: the main session timed those files at 623 s of the tests' own time
  on a 6-CPU machine (assumed here, not timed on GitHub). Its own part needs no `K/N` record, but
  the gathering must know it (one more kind of part in `PARTS`). If both are approved in the same
  round: one branch, W51's steps first, one push of `tests.yml` with one scope grant, one full
  run; the count stays W52-Q1's. If W51 comes later, it edits these lines again (small).
- **W50** (an early warning once per upstream release) changes when the early warnings run, their
  `if:` and the upstream job; W52 their matrices, commands and the `check-record` step: other
  lines of the same jobs. Either order; in the same round one push of `tests.yml`. With W50
  built, W52-Q2 matters less.
- **W49** (a lane for documents alone) changes the selection, not the parts: no shared line
  beyond the tests' files, in other tests.
- **W48** (quick guard tests in the local set) is a rule in `CLAUDE.md`'s "Local tests"; W52-Q3's
  line goes into "How a release is made".
- Standing alone, W52 needs none of the four.

## What does not change

What the plugin does; which tests run (all, once per version); the floors (95 % with branches,
`config_flow.py` 100 %); the marker, its 7 days and the confirmation; the required check and the
rulesets; Validate; the page's and the browser's jobs; the workers (two); the local rule; the
early warnings' triggers.

## Docs to change

- `CONTRIBUTING.md` (English only; it has no Polish twin): l.70-76 ("five parts", "four equal
  parts", "every fourth test", `--part 1/4 … 4/4`), l.114 ("the same five parts"), l.117 ("part 2
  of 4"); one sentence on the record that proves every test ran once; by W52-Q3, the rule.
- `docs/en/technical/technical.md` l.1287-1288 ("four equal parts", `--part K/4`) and its twin
  `docs/pl/technical/technical.md` l.1339-1340 ("jednej z czterech równych części", `--part K/4`):
  the number without being tied to it ("dealt into equal parts, each taking every N-th test").
- `CLAUDE.md` (main session), by W52-Q3 only: one line in "How a release is made", step 7.
- The board (`docs/en/development/plan.md` and its Polish twin): W52's row, by the pull request
  that opens or finishes it.
- Not changed: test reports (history; `unreleased.md`'s "in four parts" reports a past run), the
  plans. No changelog entry: no user sees a change.

## J4 impact

None. The J4 runner reads none of the files this changes (fact 14), and nothing of the plugin
changes; the automatic tests on the pull request cover it.

## Out of scope

- Four workers per part (W37.1, not kept); larger, paid runners; a cached environment; marks for
  slow tests; making the slowest tests faster (each is its own item).
- Dealing by measured duration, unless W52-Q1 (d) is chosen; then this plan is rewritten for it.
- Moving tests out of these parts (W51), the documents' lane (W49), the early warnings' triggers
  (W50), the local guards (W48).
