# Plan W50 — An early warning that passed is not run again at every merge

Status: where this item stands is on [the board](../plan.md).

Plainly: when VT, SmartPI, `vtherm_api` or the dashboard SDK puts out a release newer than the one
our tests pin, its early warning tests our code against it. Today that happens again after every
merge into `qas`, as long as the pin waits for the owner. This plan asks whether that should
change, and how. It changes no code of the plugin and nothing a user installs.

**What it is worth, first:** no rule makes anyone wait for the run that follows a merge, so the
saving is GitHub's runner time only — not the owner's wait, and not money (the repository is
public). It could save waiting only where the runners are full, and in the period they never were
(fact 9).

Words used below, once each: an **early warning** is a set of test jobs run against the newest
upstream release instead of the pinned one; a **job-minute** is one job running for one minute;
a **marker** is the small file a full test run leaves so that a later run of the same code knows
it passed; an **artifact** is a file a run leaves on GitHub for later runs to find, kept for a set
number of days; a **fingerprint** is a short code computed from a list of values, which changes
whenever any one of them changes.

## Start here

Closed unbuilt: the owner decided W50-Q1 (d) on 2026-12-22 — nothing changes, and W50-Q2 and
W50-Q3 fall away. There is no next step. The question comes back, recommending (b), only where
a job of a pull request into `qas` waits more than 60 s for a runner while a push's early
warnings run (W50-Q1, below); the account is on GitHub Pro, 40 jobs at once (the owner,
2026-12-22).

## Where this comes from

- The owner, 2026-12-22 (translated from Polish), after the main session's account of how GitHub's
  tests ran since W37: do all five options, each with its own analysis and plan ("analysis and a
  plan are needed for every variant that changes the approach"). This is one of the five; the
  others are W48, W49, W51 and W52 (codes as the main session gave them; it may renumber).
- **Whose word it is that a push runs an early warning.** The owner decided W37-Q3 (a)
  (`plan-w37-ci-stages.md` l.1024-1034): "where upstream differs from the pin: on pull requests
  into `main` and by hand; every one weekly". The sentence after it — "with W37-Q2's answer, a run
  that accepted a marker runs them too where upstream differs" — is the main session's addition;
  W37-Q2's decision (l.1006-1022) speaks of the marker, not of the early warnings. `CLAUDE.md`'s
  Git rule now carries the addition ("on a run that accepted a marker for its code", l.205-207),
  and the workflow does it (fact 1). So the early warnings on a push are not the owner's own
  choice: variant 2 below restores W37-Q3 (a) as the owner worded it.
- W37-Q9 (a) (l.1123-1163): a newer release upstream does not make the pinned tests run again.
- The measured runs: `.tmp/ci-usage/` (the main session's lists from GitHub's API, 2026-12-22):
  `runs.tsv`, `jobs/<run id>.jsonl`.

## The owner's standing decisions this plan keeps

- The full run on a pull request into `qas` is not cut (2026-12-21). Nothing reaches `main`
  untested (W37). A change is tested and sent when it is potentially finished (2026-12-21).
- A push that changes `.github/workflows/` needs the owner's `workflow` scope, granted for that one
  push and taken back at once; Claude never asks to keep it (`CLAUDE.md`, Git rule). Step W50.5
  says where those pushes come.
- A new release of VT, SmartPI or `vtherm_api` is never taken on Claude's own: Claude checks what
  it changes, reports and asks (`CLAUDE.md` l.111-117). W50 changes when the check runs, not who
  decides.
- One pull request open at a time.

## Why

An early warning that runs every test (VT with SmartPI, or `vtherm_api`) takes five jobs: the core
part, about 90 s, and four parts of about 6–8 minutes each (the jobs of the runs below). On a push
to `qas` after a merge, the rest of the run only confirms the marker, in 91–140 s (every push run
of the period that confirmed and ran no early warning; the slowest, 50695468515 and 50996092886).
With an early warning, the push run takes 9–10 minutes and about 30 more job-minutes.

On 2026-12-22 this happened on four pushes to `qas` within four hours, each green:

| Run | Time (UTC) | What ran | Early warnings' job time | Run's length |
|---|---|---|---|---|
| 51103503373 | 16:01 | VT and SmartPI; SDK | 1932 s | 545 s |
| 51135684850 | 18:25 | VT and SmartPI | 1819 s | 572 s |
| 51138123108 | 18:36 | VT and SmartPI | 1639 s | 594 s |
| 51155864442 | 20:00 | VT and SmartPI | 1969 s | 568 s |

On 2026-12-20 the dashboard SDK's early warning ran on eight more pushes (six to `qas`, two to
`main`), 25–30 s each, 226 s in all; and in three pull requests from `qas` into `main`.

What this costs, honestly:

- **Waiting: none measured.** Nobody waits for a push run: the next pull request is opened as soon
  as the merge is done, and its run does not wait for the push run. On 2026-12-22 the pull request
  #589's run started at 18:26:31, beside the push run of 18:25 and its five early-warning jobs; its
  jobs waited at most 23 s for a runner (run 51135887092, `jobs/51135887092.jsonl`).
- **Runner time: about 127 job-minutes** in the period — 123 for the four pushes above, 4 for the
  SDK's eight pushes — 4 % of its 2888. Free of charge.
- **Room for other jobs: no shortage seen.** A full run uses 12 test jobs side by side. One early
  warning on a push adds 5 (17 in all); where `vtherm_api` and VT with SmartPI both differ, a push
  starts 11 (23 in all). In the period, up to 27 jobs ran at once, and no job of the 167 runs
  waited more than 24 s to start (fact 9). GitHub's page names 20 for the free plan, so this
  account's limit is higher, and not known here.

## Facts

Each verified where it says, unless marked "assumed".

1. **Where the early warnings run.** The job `upstream` ("Newer releases upstream?") runs on the
   schedule, by hand, on a pull request into `main`, and on any run that accepted a marker
   (`tests.yml` l.595-602). `early_warnings` (`scripts/ci_select.py` l.784-810) then picks: every
   one on the schedule; by hand, those that differ (`if-newer`) or all (`always`); those that differ
   on a pull request into `main` or with a marker; none otherwise.
2. **What each tests.** `latest-vtherm-api` (l.652-688): the newest `vtherm_api` (`uv pip install
   -U`, l.671), types and every test in five parts on the supported Home Assistant.
   `latest-vt-smartpi` (l.728-800): VT's and SmartPI's newest releases, found again by the job
   itself (`releases/latest` and `git ls-remote`, l.753-756), the newest `vtherm_api`, then VT's
   and SmartPI's requirements under Home Assistant's constraints (l.774-781) — so the `vtherm_api`
   it ends with may be another than the newest —, types and every test in five parts.
   `latest-dashboard-sdk` (l.693-722): the SDK's `@latest` (l.715), the page's tests and build.
3. **The comparison and the job may see different releases.** The comparison reads VT's newest
   release commit with `gh api …/commits/tags/<tag>` (l.620-627); the job looks again with its own
   calls (l.753-756). A release that comes out between the two is tested without the comparison
   knowing it.
4. **An unreadable value runs the early warning.** A missing or empty newest or pin counts as
   differing (`differs`, `ci_select.py` l.771-781, which also drops a leading `v`); a comparison
   that failed runs every one (l.1130-1138, and the jobs' `if` on `needs.upstream.result`,
   `tests.yml` l.655-657, l.696-698, l.731-733). The dashboard's value is a release tag such as
   `v0.4.0` (l.630-631).
5. **Nothing waits for an early warning.** The required check "Tests – full set" needs `select`,
   the parts, the page, the browser and the floors only (l.494-496); the marker job says "Nothing
   here waits for the early warnings" (l.534). A failed early warning makes the run red but blocks
   no merge.
6. **The marker is the model.** An artifact named `full-set-<tree>`, kept 7 days (l.579-587),
   looked up by its exact name with `actions: read` (l.81-83, l.107-124), and accepted only where
   its run is of this repository, not from a fork, of `tests.yml`, at the attempt the marker names,
   and young enough (`ci_select.py` l.292-357).
7. **Permissions.** The workflow holds `contents: read` (l.61-62); only `select` adds `actions:
   read`, and `tests/test_release.py` l.3002-3013
   (`test_the_selection_job_has_actions_read_and_contents_read_only`) allows it to no other job.
   Writing an artifact needs no token permission: the marker job uploads with `contents: read`
   (l.579-587). `actions/upload-artifact`: `retention-days` "Minimum 1 day" (its README, read
   2026-12-22).
8. **GitHub's lists.** An artifact's `workflow_run` holds `id`, `repository_id`,
   `head_repository_id`, `head_branch`, `head_sha`, and can be null; `per_page` is at most 100
   ("List artifacts for a repository"). Whether its `name` filter is exact is not said; the marker
   checks the name again (`ci_select.py` l.303), and W50 does the same. A run's own record has
   `run_started_at`, `run_attempt`, `event`, `head_branch`, `head_sha` (`.tmp/ci-usage/runs.jsonl`,
   from the API). "List jobs for a workflow run" takes `filter=latest` (the default) or `all` (every
   attempt); a job's `conclusion` is one of `success`, `failure`, `neutral`, `cancelled`,
   `skipped`, `timed_out`, `action_required` or null; at most 100 a page (GitHub REST docs, read
   2026-12-22).
9. **Jobs at once.** GitHub's page ("Actions limits", "Job concurrency limits for GitHub-hosted
   runners", read 2026-12-22) names 20 jobs at once on the Free plan, 40 on Pro, 60 on Team, 500 on
   Enterprise; no separate figure for public repositories; it does not say whether the limit is per
   account, nor what happens to a job over it (its general rule: "Unless otherwise stated, the
   expected behavior when a limit is reached is that the workflow/job will get cancelled").
   Measured by the main session for W52 in the same 167 runs (`.tmp/ci-usage/jobs/`; not
   recomputed here): at most 27 jobs at once, at 2026-12-22T15:52:28Z (pull request run
   51100863506 beside the run by hand 51101290152 with its early warnings), and no job waited more
   than 24 s to start. So this account's limit is above 20 and not known here (assumed; W52.0 asks
   the owner).
10. **SmartPI 1.2.0 was out by 18:26 UTC on 2026-12-22**: the push run of 18:25 ran the VT and
    SmartPI early warning after #588 had pinned VT 13.0.0 (`.github/actions/test-env/action.yml`
    l.55-57 today; SmartPI's pin moved later, commit 3376184c at 20:20 UTC). Whether it was out at
    15:51: not verified.
11. **W50's own pull request does not run the new steps.** A pull request that changes
    `scripts/ci_select.py` runs the full set with no marker (`tests.yml` l.161-169), and a pull
    request into `qas` with no marker does not run `upstream` (l.598-602). The new steps first run
    on a run by hand, or on the push after the merge.
12. **Tests read the early-warning jobs.** `tests/test_release.py` l.400-427 checks the jobs'
    parts and that the VT job's steps hold `releases/latest` (l.425-426); l.2560-2600 finds each job
    by its role and refuses two of one role; l.3002-3013 (fact 7).
13. **What reaches a user.** A release is built from `main`, and `main` takes only a pull request
    from `qas`, which runs the early warnings whose upstream differs (fact 1). Every variant keeps
    that pull request complete, so no release goes out without its code having met the newest
    releases.
14. **Our own pins shape the result too.** The tests install Home Assistant and their packages
    from `pyproject.toml`'s groups under Home Assistant's own constraints
    (`.github/actions/test-env/action.yml` l.32-41); the SDK's job starts from
    `frontend/package-lock.json` (`tests.yml` l.711-712).

## Analysis

**In short:** the saving is runner time only, about 30 job-minutes per push while a release is
ahead of its pin; nobody waits for those runs. Against it stands one thing: an early warning's
result depends on the upstream releases and on our code. A merge of ours can work with the pinned
VT and break with the newest, while the pin waits for the owner. Every variant that skips finds
such a break later.

Who would notice such a break, and when, under any variant that skips:

- the next push after the remembered pass stops counting (variants 1 and 3);
- the pull request from `qas` into `main`, which stays complete (fact 13) — before any release;
- the weekly run on `main` — on `main`'s code, so only after that pull request;
- Claude's run by hand at a session's start, where the last is over 7 days old;
- the pull request that moves the pin, which runs the full set on the new release.

So a skip can only make a break be found later inside `qas`, never let it reach a user. Found
later, its cause is harder to find among several merges.

### Variant 1: remember a pass per set of releases, for a set time

- **What changes.** Where an early warning passes, the run leaves an artifact whose name holds a
  fingerprint of what it tested: the upstream values, and our own pin files (fact 14). On a later
  push, the comparison looks for that name. Where a pass of the very same values is younger than
  W50-Q2's limit, and GitHub's own job list shows no run of that early warning ending other than
  in success since, the early warning is not run, and the run's summary says which run tested and
  when.
- **Saves**, on the measured runs: three or four of the four VT-and-SmartPI pushes (fact 10), about
  90–123 job-minutes; seven of the SDK's eight pushes, about 3 job-minutes. No waiting today.
- **What could go wrong, and how it is prevented.**
  - A pass that does not match what is out now, or our pins now: any other value gives another
    fingerprint, so another name, and the early warning runs.
  - A pass of other releases than the comparison saw (fact 3): the early-warning jobs install
    exactly the values the comparison read. The VT job prints the `vtherm_api` it ended with; where
    that is not the fingerprint's, no pass is written (fact 2).
  - A remembered pass hiding a failure: a failure is not read from a record that could be missing
    — not written at a later attempt, after a cancel or a timeout, or lost in an upload — but from
    GitHub's own list of jobs: any job of that early warning, at any attempt of any run of this
    repository's `tests.yml`, that ended in anything but `success` or `skipped`, or has not ended,
    after the pass's run started, runs it again.
  - A pass from code that never was `qas`'s or `main`'s, from a fork, from another workflow, from a
    second attempt of a run, or whose artifact and run disagree: not counted (W50-Q3).
  - Anything that cannot be read, or a full page of 100 that may hide more: the early warning runs.
  - The schedule, the run by hand and the pull request into `main` never use a remembered pass.
- **Cost.** The most code of the four: about the marker's lookup, plus the job list. A new place
  where a mistake could skip a test, guarded by tests at every input and by the three complete
  runs above.

### Variant 2: no early warning on a push (W37-Q3 (a) as the owner worded it)

- **What changes.** The early warnings run only on the schedule, by hand and on a pull request
  into `main`, as W37-Q3 (a) says. The comparison job still runs on a push, alone, about 10 s,
  and names in its summary every release newer than its pin, so a new release is still seen at
  the next merge. Where it names one, Claude does what "Always the newest" asks — checks, reports,
  asks — and starts the early warnings by hand on `qas` once, where that check needs them.
- **Saves**: every early-warning job on a push, about 127 job-minutes in the period; and a push
  never takes more runners than its confirming jobs.
- **What it loses.** The test of a new release comes with a run by hand, a pull request into
  `main`, or the weekly run — no longer with the next merge. Our later merges are not tested
  against it at all until one of those. Starting the run by hand rests on Claude, not on the
  workflow.
- **Cost.** Small: one condition in `early_warnings`, the summary, their tests; no artifact.

### Variant 3: at most once a day on pushes

- **What changes.** As variant 1, but the fingerprint holds only the early warning's name: a pass
  on a push in the last 24 hours skips it, whatever came out since.
- **Saves**: three of the four VT-and-SmartPI pushes (16:01 runs, the rest skip), about 90
  job-minutes; seven of the SDK's eight pushes.
- **What could go wrong.** A release that comes out in the day is not tested on pushes until the
  next day. It needs the same lookup as variant 1, so it costs as much and checks less: worse
  than variant 1 in every way.

### Variant 4: do nothing

- **Saves**: nothing. Costs about 30 job-minutes per push while a release is ahead of its pin, and
  push runs of 9–10 minutes that nobody waits for.
- **What could go wrong.** Nothing new. Every merge is tested against the newest releases, so a
  break of ours shows at the merge that made it. Two early warnings on one push beside a pull
  request's full run make 23 jobs at once; the period ran up to 27 with no job waiting over 24 s,
  so no wait is expected at this account's limit (fact 9).

### Compared

| | Our merges tested against the newest releases | A new release tested | Saves (measured) | Waiting saved today | New code |
|---|---|---|---|---|---|
| 1 | once per 24 h (W50-Q2) | at its first push | 93–126 job-min | none | the most |
| 2 | by hand, into `main`, weekly | by hand (seen at the next merge) | 127 job-min | none | small |
| 3 | once per 24 h | up to a day late | 93 job-min | none | as 1 |
| 4 | at every merge | at its first push | nothing | — | none |

## Decisions for the owner

### ✅ W50-Q1 Which variant

**Decided** (the owner, 2026-12-22): **(d)**, as recommended: nothing changes; this plan is closed
unbuilt. The question comes back, recommending (b), only where the measure below shows a wait.

- (a) Variant 1: a pass is remembered per set of releases and pins, for W50-Q2's time.
- (b) Variant 2: no early warning on a push, W37-Q3 (a) as worded; the push's comparison still
  names a newer release, and Claude starts the early warnings by hand once.
- (c) Variant 3: at most once a day on pushes.
- (d) **Variant 4: do nothing.**

**Recommended: (d).** It tests every merge against the newest releases, and what the others save
is runner time that costs nothing and that nobody waits for; with up to 27 jobs at once and no
wait over 24 s in the period (fact 9), even the room for other jobs is no reason to act now.
Where a measure shows a cost — a job of a pull request into `qas` waiting more than 60 s for a
runner while a push's early warnings run (`queue` as `.tmp/ci-usage/analyse.py` counts it; the most
measured beside a push's early warnings is 23 s), whatever the account's limit — the main session
brings this question back with that run, and then recommends (b): it frees the runners on every
push, is the owner's own W37-Q3 wording, and needs little code, while (a) still fills them at the
first push after each release.

### ✅ W50-Q2 How long a pass counts (under (a))

**Decided** (the owner, 2026-12-22): falls away under W50-Q1 (d).

- (a) **24 hours**, counted from the start of the run that tested. A day's merges at most go
  untested against the newest releases; the pull request into `main` tests them in any case.
- (b) 12 hours: about half the saving.
- (c) 7 days, as the marker: a week of merges goes untested against the newest releases.

**Recommended: (a).** It saved three or four of the four measured pushes, while a break of ours
shows within a day.

### ✅ W50-Q3 Whose passes count (under (a))

**Decided** (the owner, 2026-12-22): falls away under W50-Q1 (d).

- (a) **Only runs whose code is `qas`'s or `main`'s**: a push to either, the schedule, a run by
  hand on either, a pull request from `qas` into `main`; of this repository (not a fork), of
  `tests.yml`, at its first attempt. A pass from a work branch does not count, nor one that needed
  "Re-run failed jobs". A failure counts from any run of this repository, any branch, any attempt:
  it can only make the early warning run.
- (b) Any run of this repository, work branches too: more skips, but a work branch's code may
  never reach `qas`.

**Recommended: (a).**

A failed early warning is never remembered as a reason to skip (no question: the other way would
let a stale failure hide a fix). It runs again at every push while its release is ahead, as today,
and Claude tells the owner once, at the first one (`CLAUDE.md` l.111-117).

## The design (under W50-Q1 (a) with the recommended answers)

- **The fingerprint.** For each early warning, the script lists its values as `name=value` lines
  in a fixed order and takes their SHA-256. VT and SmartPI: `versatile_thermostat` and
  `vtherm_smartpi` (40-character lower-case commits), `vtherm-api` (a version). `vtherm_api`:
  `vtherm-api`. The SDK: `dashboard-sdk` and `dashboard` (versions; one leading `v` dropped, as
  `differs` does, so `v0.4.0` and `0.4.0` are one release). Each kind adds the SHA-256 of our pin
  files as they are in this run's tree: `pyproject.toml` and `.github/actions/test-env/action.yml`
  for the first two, `frontend/package-lock.json` for the SDK. A value missing or not of its form
  gives no fingerprint: the early warning runs, and nothing is written.
- **The name.** `early-warning-<kind>-passed-<fingerprint>`, `<kind>` one of `vtherm-api`,
  `vt-smartpi`, `dashboard-sdk`; kept 1 day (fact 7).
- **What the early-warning jobs install.** The values the comparison read, after the script has
  checked their form, given through the environment, never written into a script by `${{ }}`:
  `vtherm-api==<version>`, VT and SmartPI by their commits, `@vtherm/dashboard-sdk@<version>`.
  Where a value is empty, the job does as today (the newest), and no pass is written for it. The
  VT job prints the `vtherm_api` it ended with and gives it as an output.
- **Writing.** A new job, "Early warnings: pass kept", after the three early warnings, only at the
  run's first attempt and where the comparison succeeded. For each early warning whose result is
  `success`, whose fingerprint is known, and — for VT and SmartPI — whose installed `vtherm_api`
  is the fingerprint's: the pass's artifact, holding a small file naming the values, the run, its
  event, branch and commit. Nothing else is written. A failed upload loses only a pass: a cost.
  A skip writes nothing, so 24 hours never begin anew for what was only remembered.
- **Reading.** The job `upstream` gets `actions: read`. After the fetch, the script prints the
  three names; a step lists, for each, the artifacts of that name and their runs
  (`gh api …/actions/artifacts?name=…&per_page=100`, `…/actions/runs/<id>`), then this
  repository's `tests.yml` runs created since the newest such pass's run started, and each one's
  jobs at every attempt (`…/runs/<id>/jobs?filter=all&per_page=100`), into files. The comparison
  then skips an early warning that differs only where all of these hold:
  - the event is a push to `qas` or `main` with an accepted marker;
  - the newest pass: the exact name, not expired, created no later than now; its `workflow_run` of
    this repository and not a fork, `head_branch` `qas` or `main`; the run's own record agreeing
    with it (id, `head_branch`, `head_sha`), of `tests.yml`, at attempt 1, started less than 24
    hours ago and no later than the artifact;
  - in the runs since, no job of that early warning (by its name, any part) whose conclusion is
    anything but `success` or `skipped`, or which has not ended;
  - every list read whole (fewer than 100 entries a page) and every file readable.
  Anything else: it runs.
- **What the run shows.** The summary of "Newer releases upstream?" says, for each early warning:
  the pinned and newest values (as today); then either "runs", with why where a pass was found but
  not used, or "passed with these releases in run N (linked), a push to `qas` at `<commit>`, started
  `<time>` UTC: not run again here until `<time + 24 h>`". On a run by hand, the schedule and a
  pull request into `main`, a pass found is named and "not used here: this run tests in full".

## Steps

One pull request into `qas`. Under W50-Q1 (a) as below; under (c) the same with the early
warning's name as its fingerprint; under (b) W50.1 to W50.5 without artifacts, job list or the
writing job; under (d) none, and the board row says so.

- 🔒 **W50.0** The owner answers W50-Q1 (and W50-Q2, W50-Q3 under (a)); the plan carries the
  answers.
- **W50.1** Test writer: `tests/test_ci_select.py` (the fingerprint, the name, the reading, the
  decision, the command line) and `tests/test_release.py` (the workflow's shape), from this plan.
  Runs only those two files.
- **W50.2** Coder: `scripts/ci_select.py` — the fingerprint and names (a new command
  `record-names`, which also prints the checked values for the jobs), the reading of the artifacts,
  runs and jobs, `early_warnings` given what was remembered, `compare-upstream`'s new inputs
  (`--records`, `--runs`, `--jobs`, `--repository-id`, the pin files) and its messages. Standard
  library only (`ci_select.py` l.12-16). Runs no tests.
- **W50.3** Main session (the coder's guard does not write `.github/`): `.github/workflows/tests.yml`
  — `upstream`'s permission, the name and lookup steps; the three early warnings install the
  values handed to them, the VT job prints its `vtherm_api`; the writing job; the header comment
  (l.23-27).
- **W50.4** Docs writer: `CONTRIBUTING.md` (l.66-68, l.105-115) and the board's row, English and
  Polish. Main session: `CLAUDE.md`'s rule on the early warnings (l.202-216).
- **W50.5** Main session, in this order:
  1. the local set `CLAUDE.md` names for a workflow and `scripts/ci_select.py` (`ruff`, `mypy`,
     `tests/test_ci_select.py`, `tests/test_release.py`), once;
  2. the owner grants the `workflow` scope for one push; the branch is pushed; the owner takes the
     scope back at once, and Claude checks `gh auth status`;
  3. one run by hand on the branch (`gh workflow run tests.yml --ref <branch>`), about 10 minutes
     and some 90 job-minutes, because the pull request's own run does not reach the new steps
     (fact 11): it must show the lookup, name any pass found as "not used here", and leave a pass
     that a later push refuses as a work branch's;
  4. the pull request into `qas`, which runs the full set (fact 11).
  A fix after a failed run by hand that touches `.github/workflows/` again is a second push and
  needs the owner's grant again; a fix only in the script or the tests does not.
- **W50.6** Main session, after the merge: the first two pushes that meet a newer release are read
  as "How it is measured after" says; the result goes into the board's row.

## The tests

At control's level here means at the workflow's level: the early warning runs or not, and the
summary says why. Every negative case ends with "it runs".

`tests/test_ci_select.py`:

- **The fingerprint.** Positive: the same values and pin files give the same name; `v0.4.0` and
  `0.4.0` for `dashboard` give the same. Negative: a value missing, empty, of the wrong type; a
  commit of 39 or 41 characters or with an upper-case letter; a version with a space, a newline, a
  slash or `..`, over 18 digits in a part, or two leading `v` → no name, and nothing handed to the
  jobs. Mixed-up: VT's and SmartPI's commits swapped, or `vtherm-api` given to the SDK's kind →
  another name. The same upstream releases with one byte changed in `pyproject.toml`, in
  `action.yml` or in `package-lock.json` → another name, so no skip.
- **The reading, positive.** A pass on a push to `qas`, at attempt 1, 2 hours old, no other run
  since → skipped; the same from a push to `main`, the schedule, a run by hand on `qas`, a pull
  request from `qas` into `main`. A run since whose job of that early warning was `success` or
  `skipped` → skipped. Two passes → the newer counts. 23 h 59 min 59 s old → skipped.
- **The reading, negative.** Each alone, each → it runs: no list, an unreadable or empty file, not
  JSON, `artifacts` not a list, an entry not an object; another name (another kind, another
  fingerprint); `expired` true or missing; `created_at` missing, unreadable, in the future;
  `workflow_run` null, without an id, another `repository_id`, another `head_repository_id` (a
  fork), `head_branch` a work branch, `QAS`, empty or missing; the run's record missing, or
  disagreeing with `workflow_run` (another id, `head_branch` or `head_sha`), its path another
  workflow, `run_attempt` 2, 0, not a number or too long; `run_started_at` missing, unreadable,
  after the artifact; exactly 24 h old, or older. In a run since: a job of that early warning
  `failure`, `cancelled`, `timed_out`, `neutral`, `action_required`, null (not ended) — at the
  run's first attempt or only at a later one (`filter=all`), on any branch; the runs' or jobs' list
  unreadable or of 100 entries.
- **The decision.** The schedule, a run by hand (`if-newer` and `always`), a pull request into
  `main`, each with a pass that would count → runs as today; the summary names the pass as not
  used. A push with no accepted marker → none runs, as today. A pull request into `qas` with a
  marker → as today, no pass used. An early warning that does not differ → does not run,
  whatever was remembered. The comparison failed → every one runs. One early warning remembered
  and another not → only the other runs.
- **The command line.** `record-names` and `compare-upstream` print every output also where an
  input file is missing or broken (the existing tests `test_cli_compare_upstream_…`, l.3998-4787,
  extended); the summary holds the run's link, the start and the end of the 24 hours.

`tests/test_release.py`:

- The writing job: after the three early warnings and `upstream`; not at an attempt other than 1,
  nor where `upstream` did not succeed; per early warning, a pass only where its result is
  `success`, its name not empty and, for VT and SmartPI, the installed `vtherm_api` equal to the
  handed one; nothing where it failed, was cancelled, timed out or was skipped (asked of the
  workflow's own conditions with the file's expression reader, l.2622 and after);
  `retention-days: 1`.
- `test_the_selection_job_has_actions_read_and_contents_read_only` (l.3002-3013) gets a new rule:
  `select` and `upstream` hold exactly `contents: read` and `actions: read`; every other job
  `contents: read` or nothing; no job and not the workflow holds any `write`.
- No `run:` of the early warnings holds `${{ needs.upstream`; the three install from the
  environment, with today's newest only where the value is empty; the check of `releases/latest`
  (l.425-426) moves to that fall-back.
- The roles' check (l.2560-2600) finds the new job as no other role.

## Risks

- **A break of ours under a newer release found up to a day later.** Bounded by W50-Q2; the pull
  request into `main` is complete, so it is found before any release (fact 13).
- **A mistake in the reading that skips wrongly.** The tests above, at every input; the three
  complete runs; and the summary, which names the run a skip relies on.
- **A mistake that never skips.** Only the saving is lost: the same as today.
- **An artifact or a job just written and not yet listed.** A pass not yet listed: it runs, a cost.
  A failure not yet listed: GitHub lists a job as it starts (assumed), and a job not ended counts
  as a doubt.
- **The pull request does not run its own new steps** (fact 11). Step W50.5's run by hand reaches
  them before the merge; the first push after the merge is read at once (W50.6).
- **GitHub changes its lists.** A field missing or of another form → it runs.

## How it is measured after

For two weeks after the merge, from GitHub's list of runs and their jobs, as `.tmp/ci-usage/` was
gathered:

- per push with an upstream release ahead of its pin: whether each early warning ran or was
  skipped, the run's length, and the run named in the summary;
- job-minutes of early warnings on pushes, against the 127 measured above;
- the most a job of a pull request waited for a runner while a push's early warnings ran, against
  23 s (also the measure W50-Q1's recommendation names, under (d));
- must be zero: a skip on the schedule, a run by hand or a pull request into `main`; a skip after a
  run whose job of that early warning did not succeed; a skip on a pass older than 24 hours.

## How it is taken back

Revert its pull request: `tests.yml`, `scripts/ci_select.py` and the two test files go back
together, with the owner's `workflow` scope for that push. The artifacts expire within a day;
nothing else keeps state. The repository variable `CI_FULL_SET_EVERYWHERE` is not a way back: set
to true, it makes every push run the full set with no marker, and so no early warning on a push at
all (`ci_select.py` l.228-229, `tests.yml` l.598-602).

## Beside the other four

- **W52 (six parts)** changes the same early-warning jobs' parts (`tests.yml` l.663, l.687, l.739,
  l.799; `tests/test_release.py` l.411-424) and `CONTRIBUTING.md`'s "the same five parts"
  (l.113-115). W50 changes their install steps (l.669-672, l.746-782), `upstream`, and a new job.
  More parts make more jobs per early warning, so W52 brings the account's limit (fact 9, not known here) nearer. **Order:
  W52 first, then W50**, each its own pull request and its own push with the `workflow` scope.
- **W51 (tests without Home Assistant in a part of their own)** may change the same jobs' `pytest`
  lines (l.684-687, l.796-799). W50 leaves those lines alone; if both are approved, W51 first.
- **W49 (documents alone)** changes `select` in `scripts/ci_select.py` and `tests.yml`; W50 changes
  `upstream` and the early warnings. Different lines; both pull requests run the full set, as each
  changes `scripts/ci_select.py` (fact 11).
- **W48 (guard tests in the local set)** changes `CLAUDE.md`'s "Local tests"; W50 its Git rule on
  the early warnings (l.202-216). No shared lines.
- W50 stands alone: none of the four is needed to build it.

## What does not change

- No code of the plugin, nothing a user installs or sees; no changelog entry.
- The full set, the marker, the required check and their rules (W37).
- Where an early warning runs at all: only where its upstream differs from the pin (W37-Q3 (a)),
  and a newer release does not make the pinned tests run again (W37-Q9 (a)).
- The schedule on `main`, the run by hand (`if-newer` and `always`), and the pull request from
  `qas` into `main`: always complete.
- Claude's run by hand at a session's start, where the last is over 7 days old; a failed early
  warning tried again with a new run, never "Re-run failed jobs"; a new release taken only on the
  owner's yes.
- `.github/actions/test-env/action.yml` and the pins; the deploy, which reads those pins
  (`scripts/deploy_test.sh` l.444).

## Docs to change

- `CONTRIBUTING.md` l.66-68 (the table's "When") and l.105-115: under (a), on a push an early
  warning is not run again where the same releases and pins passed in the last 24 hours on `qas` or
  `main` and nothing of it failed since, the summary naming that run; under (b), no early warning on
  a push, the comparison naming a newer release. English only: it has no Polish twin.
- `CLAUDE.md` l.202-216, the main session's: the same, in one sentence; under (a), that a
  remembered skip is not "such a run" for the session's 7-day rule; under (b), that Claude starts
  the early warnings by hand once where a push names a newer release.
- `tests.yml`'s header comment, l.23-27 (W50.3).
- The board's row, `docs/en/development/plan.md` and `docs/pl/development/plan.md`.
- `CHANGELOG.md`: nothing.

## J4 impact

None. The change touches only GitHub's workflow, `scripts/ci_select.py` and their tests. J4's
runner (`devenv/j4/`) reads neither; the deploy reads the pins in `action.yml`
(`scripts/deploy_test.sh` l.444, l.475), which do not change. No scenario can bring the changed
situation about; the tests in `tests/test_ci_select.py` and `tests/test_release.py`, the run by
hand of W50.5 and the reading of W50.6 cover it.

## Out of scope

- Changing which early warnings exist or what they test (the browser in a newer dashboard, the
  oldest Home Assistant, coverage).
- Moving any pin, or adding the SDK to "Always the newest".
- Making an early warning required.
- A cache in place of an artifact, or a record outside GitHub.
