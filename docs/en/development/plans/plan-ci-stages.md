# Plan W37 — From a work branch to a release, each test run once

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

Planned 2026-12-19; rewritten 2026-12-20 after the owner dropped `dev` (O7–O11); approved by the
owner 2026-12-20 (O12, O13) and revised twice more the same day after reviews of D8, D10 and D11
(W37-Q9, W37-Q10); built 2026-12-20 through the flow of `CLAUDE.md` ("Building a step with
subagents"), each step its own pull request. Nothing here touches control: no code of the plugin
changes, only the branches and when its tests run.

What W37 gives, plainly: three branches instead of four — a work branch per change, `qas`,
`main`. A finished change runs the whole test set once, in its pull request into `qas`, about 6–7
minutes as today. After that the same code is not tested again where nothing it depends on has
changed: on the way to `main` every job starts as today, installs its packages, and confirms, in
about a minute and a half, that this very code passed and that it installed the same packages as
the run that tested it; a job whose packages differ tests again. A newer release of VT,
SmartPI, `vtherm_api` or the dashboard runs its early warning and does not make the full set run
again (W37-Q9 (a)). The
owner no longer approves each step into `qas`; the owner's word still starts every test on the
test Home Assistant, and `main` and the tag stay the owner's.

## Where this comes from

- The owner's words below.
- The analysis: `research/2026-12-19-ci-analysis/README.md` (nine passes; a later pass corrects
  an earlier one), with `inventory.tsv`, `qas-promotions.txt`, `installed/installed.tsv` and
  `installed/within-run.txt` (what the jobs installed, eighth and ninth passes) and
  `workers-trial/README.md` (W37.1) beside it. The first version of this plan (a light test set on
  `dev`) is in git, commit f9bc3e48.

## The owner's words (translated from Polish)

2026-12-19:

- **O1** "The test set on GitHub needs analysing: there are rather many of them and they take
  long."
- **O2** "Local tests should be separated from GitHub's, so the same thing is not tested twice."
  / "The problem with tests I have mainly on GitHub." / "The local ones are to be done too, but
  after GitHub."
- **O3** "Propose how to arrange the tests optimally so that already DEV gives some idea of the
  code's state."
- **O4** "I don't know whether extensive dev tests make sense, since QAS in fact becomes the fully
  tested version (qas is the source of the version for the Home Assistant used for tests)."
- **O5** "Propose a better scope of dev tests: I would say the test of code coverage should rather
  happen on dev, not on qas."
- **O6** "Check all the tests, to arrange them properly." / "Prepare the plan of changes."

2026-12-20, after reading the first version:

- **O7** "Before I answer — maybe I should change my approach to how I do release management?"
- **O8** "Then maybe I should get rid of dev? And do development on a dedicated branch — I open a
  dedicated branch for a function or a bugfix, make the changes there, merge into qas and the code
  is ready, it passes the basic tests and the tests on Home Assistant, and then fuller tests come
  at the push to master?"
- **O9** "I assume that rather finished changes will go to qas. By the way, master without a
  release is not really production."
- **O10** On the arrangement the main session then proposed (work branch / `qas` — "only finished
  changes; the source for the test Home Assistant; the full set once, before the merge, about 7
  minutes as today; merged by Claude once the tests pass" / test Home Assistant — "any state of
  `qas`, on the owner's word" / release / `main`): "Work branch (function, fix) — I assume this
  means tests started by hand, not automatically. qas — ok. Test Home Assistant — ok. Then comes
  main, not the tag — here the verification that the code has not changed since the tests and that
  we have the same version; and only then we release."
- **O11** "We do not split main; master is always to hold code that could be released."

2026-12-20, approving the plan:

- **O12** Q1: "a". Q2: "only if the dependencies did not get an update". Q3: "a". Q4: "a". Q5:
  "a". Q6: "what goes in is what we define as the next version". Q7: "b". Q8: "b".
- **O13** On Q6: "It is I who define what goes in; we make no hard blocks."

2026-12-20, at the stop before W37.4 (the main session had asked for three things: the answer to
W37-Q9, the answer to W37-Q10, and the name `Tests – full set` confirmed):

- **O14** "9: a. 10: a. 3: ok. The permission is granted."

2026-12-20, after W37.4 was merged; the main session had named W37.5, the measure of at least
five days, as the next step, and the rulesets as unchanged until the switch:

- **O15** "Let us switch at once."

2026-12-20, after the switch was made and `qas` merged into `main` (#556); the main session had
listed what was left — the week's measure, W37.7, the stop before W37.8, W37.9 — as "no hurry":

- **O16** "Let us do everything without waiting." Then: "I have added the permission."

2026-12-20, the same evening; the main session had put the three options of the local rule
(W37-Q8) before the owner — only what the change touches, as today, or only the linters and the
core tests:

- **O17** "Only the touched modules."

## The owner's decisions

- **D1** `dev` goes. Work is done on a dedicated branch per function or fix (as `claude/<topic>`
  today) and merged into `qas` (O8, O10).
- **D2** On a work branch no test starts by itself; tests there are started by hand (O10).
- **D3** `qas` takes finished changes only; a pull request into `qas` runs the full set once,
  before the merge; Claude merges it once the tests pass (O9; O10's "ok" to the row quoted
  above). `qas` is what the test Home Assistant takes, on the owner's word (O10).
- **D4** Then `main`: a verification that the code has not changed since the tests and that it is
  the same version — not the tests again (O10). What "the tests" covers and how the check is made
  is W37-Q5. The main session had told the owner why the full set comes before the tests on Home
  Assistant and not at `main`: it is cheap, the tests on Home Assistant cost hours and the owner's
  attention, and a fix after a late failure would put those in question; O10 accepts that order.
- **D5** Only then the release: the owner's tag on `main`, as today; the release flow of W36 does
  not change (`.github/workflows/release.yml` l.33-37 refuses a tag not on `main`).
- **D6** `main` always holds code ready for a release (O11): everything in it passed the full set,
  came through `qas` with D4's check and has the owner's approval. A release is a separate
  decision — the owner's tag, whenever the owner chooses — so `main` may be ahead of the newest
  release. `main` is otherwise treated as today.
- **D7** No lighter test set now (W37-Q1 (a)).
- **D8** The same code is not tested again only where its dependencies had no update since the
  full run (W37-Q2, O12; as the main session reads it: each job installed the same packages as
  the run that tested this code). A release of VT, SmartPI, `vtherm_api` or the dashboard other
  than the pins does not count as such an update: it runs the early warnings that differ, and the
  full set runs again only where the code or the list of installed packages changed (W37-Q9 (a),
  O14).
- **D9** The early warnings only where upstream differs (W37-Q3 (a)); documents turned round
  (W37-Q4 (a)); D4's check covers both kinds of test, and "the same version" means the same commit
  and tree (W37-Q5 (a)).
- **D10** `qas` is the next version in the making; the owner defines what goes into it, with no
  hard block (W37-Q6, O12, O13).
- **D11** `dev` deleted at once at the switch (W37-Q7 (b)); the required checks renamed (W37-Q8
  (b)) to one, `Tests – full set`, the name confirmed (O14). The local rule waits for its later
  stop.
- **D12** Changes that ship nothing a user installs — CI, tests, documents, plans — go into `qas`
  when finished, as into `dev` today (W37-Q10 (a), O14).

O3 and O5 were said while `dev` existed. What became of them: the full set, with its coverage
floors, now runs once, at the first automatic gate (the pull request into `qas`), and is not
repeated at `qas` or `main` while nothing it depends on changed; the "idea of the code's state"
before that is the run started by hand (D2, D7).

## Facts

Verified (2026-12-20; file:line on 41cc3aae unless a URL or a research file):

1. **What runs today** (`.github/workflows/tests.yml`): on a push to `qas` or `main`, every pull
   request, Mondays and by hand (l.34-40); no trigger or condition names `dev`. A pull request of
   documents only (`^(docs/.*|LICENSE|[^/]*\.md|[^.][^/]*/.*\.md)$`, nothing under `.github/`)
   runs no test, whatever its base (l.52-81); everything else runs the full set — per Home
   Assistant version a core job and four parts with coverage, the page, the page in a browser, then
   the two required jobs with every module at its floor on both versions (l.86-332). The early
   warnings run on the schedule, by hand and on pull requests into `qas` and `main` (l.337-414).
   The header says the schedule cannot run (l.13-15) and calls the pushes "the last word"
   (l.16-18). `validate.yml` (l.6-12): every pull request, pushes to `qas` and `main`; not required.
2. **The rulesets** (`.github/rulesets/`; default branch `main`): `dev.json` — no deletion, no
   force push, a pull request with 0 approvals, the two required checks "up to date" (strict).
   `qas.json`, `main.json` — the same plus an `update` rule, 1 approval, code-owner review and
   last-push approval, not strict. Each lets the admin role bypass "for pull requests only".
   `CODEOWNERS`: `* @Shadow-230`. A ruleset is changed by the owner on GitHub; the files record it.
3. **The `update` rule** (docs.github.com, REST "Repository rules"): "Only allow users with bypass
   permission to update matching refs"; `bypass_mode: pull_request` "means that an actor can only
   bypass rules on pull requests". The bot account's role is `write`, not admin (read 2026-12-20,
   `gh api repos/Shadow-230/vtherm-smart-boiler/collaborators/Shadow-230-bot/permission`): it has
   no bypass, so it cannot pass `main`'s approval, and **for D3 `qas`'s ruleset must lose its
   `update` rule**, its approval, code-owner review and last-push approval — not only the count.
4. **Why `qas` is not strict today** (`CONTRIBUTING.md` l.85-89): each merge leaves a merge commit
   `dev` would have to take back. After D1 the source is a short-lived work branch that takes `qas`
   in anyway (one pull request open at a time, `CLAUDE.md` l.199-202), so `qas` can be strict.
5. **How the stages were used** (sixth pass, `qas-promotions.txt`): 74 promotions into `qas` since
   2026-10-07 carried 430 `dev` pull requests, median 2; in the 8 days from 2026-12-12, 23
   promotions into `qas`, 10 into `main`, 7 tags. At 15 of the last 16 promotions into `main`,
   `dev` held nothing beyond the promoted code (once, 2026-12-06, 19 pull requests ahead); that
   code sat on `qas` 2 to 57 minutes (last 12). Every merge carried exactly the merged branch's tree.
6. **The numbers** (research, first pass): a pull request into `dev` runs 11 test jobs + 2
   Validate jobs, about 6–7 min. The week to 2026-12-19: 5836 job-minutes — pull requests into
   `dev` 1709 (62 runs), `dev`→`qas` 1976 (952 early warnings), push `qas` 898, `qas`→`main` 745
   (334), push `main` 298. The repeats found flaky tests and upstream changes, no regression of the
   plugin. Since 2026-12-16 the pins are the newest releases, so the early warnings repeat the
   pinned run (633 job-minutes in 17 runs).
7. **The schedule runs on `main`'s code** (runs of 2026-11-30, 12-07, 12-14, `runs-all.tsv`),
   against `CLAUDE.md` l.230-233, which says it does not run.
8. **GitHub** (docs.github.com, "Events that trigger workflows", REST "Artifacts", "Workflow
   runs"): a pull request run tests GitHub's merge (`refs/pull/N/merge`); a push run the pushed
   commit; a schedule the default branch's newest commit; a fork's pull request gets a read-only
   token. "List artifacts for a repository" takes a `name` filter and returns `expired`,
   `created_at` and `workflow_run` (`id`, `repository_id`, `head_repository_id`); a run its `path`.
9. **Workers** (pytest-xdist 3.8.0, `xdist/plugin.py` l.15-53, l.304-316): `-n auto` asks the hook
   `pytest_xdist_auto_num_workers`, else counts physical cores; GitHub's runner has 4 CPUs, every
   part's log says 2 workers; `pyproject.toml` l.38-39's "on 4 workers" is wrong today.
10. **Tests that read documents**: the user guide (`tests/test_settings_texts.py` l.89;
    `tests/integration/test_guide_hot_water.py` l.40-41, `test_guide_hot_water_routes.py`
    l.48-49), `CHANGELOG.md` (`tests/test_release.py` l.2014), `LICENSE` (l.241-243),
    `docs/*/specification/device-connections.md` (`tests/test_device_templates.py` l.1525) and
    `device-template.yaml` (`tests/test_device_template_example.py` l.26); none reads
    `docs/*/development`, `docs/*/testing`, `docs/*/technical`, `docs/images`, the READMEs,
    `CLAUDE.md`, `CONTRIBUTING.md` (fifth pass). Today a change to them alone runs no test.
11. **Tests of the workflows** (`tests/test_release.py` l.295-500, l.2112-2114, l.2394) pin the
    jobs, parts, required names, coverage, the early warnings' triggers (l.390-419), concurrency
    and pinned actions, and that `scripts/release.py` parses as Python 3.12. **No test pins the
    branch `dev`**; tests name `qas` only in J4 history ("J4 on qas 9924a54").
12. **Who may write what** (`.claude/agents/hooks/sb_guard.py` l.26-37, outside git): the coder
    `custom_components/`, `sim/`, `frontend/src/`, `tools/`, `scripts/release.py`, `hacs.json`;
    the test writer `tests/`; the docs writer `docs/`, the READMEs, `CONTRIBUTING.md`; `.github/`,
    `pyproject.toml`, `CLAUDE.md` the main session. A push that changes `.github/workflows/` needs
    the owner's `workflow` scope; `.github/rulesets/` does not.
13. **What names the branch `dev`** (changed at W37.6):
    - `CLAUDE.md`: the Git rule (l.196-208), the early warnings' hand run (l.230-235), release
      step 2 (l.255-257) and step 7's bookkeeping "into `dev`" (l.288); "Always the newest"
      (l.173-180) names no branch.
    - `CONTRIBUTING.md` l.8-22, l.44, l.53, l.85-89.
    - `README.md` l.5, l.198-200 ("`main` holds the released code …; the code under development
      lives on the [`dev`][dev] branch"), l.232, l.255, l.262, l.282; `README.pl.md` l.5, l.205,
      l.236, l.259, l.266, l.286.
    - `docs/en/development/plan.md` l.98, l.258 and `docs/pl/development/plan.md` l.99, l.262;
      `docs/en/testing/reports/README.md` l.10 and its Polish twin l.10 (the bookkeeping "in `dev`").
    - `.github/rulesets/dev.json` (removed); `qas.json`, whose `name` (l.2, "pull requests from dev
      only") changes with W37.6's step 1. `tests.yml` l.14-16's comment goes earlier, with W37.4's
      header.
    - Nothing in `scripts/` or `devenv/`. Frozen history (plans, reviews, dated and versioned
      reports, `unreleased.md`'s past rows) keeps `dev`.
14. **What the test Home Assistant ran**: `scripts/deploy_test.sh` names no branch; it packs the
    checkout it runs from as the working tree stands (l.32, `pack` l.112-120) and records neither
    the commit, the tree nor uncommitted changes. The test reports name the tested state by hand:
    `docs/en/testing/reports/unreleased.md` l.17 ("the commits tested are `qas` 634eb54a … and
    bcea18fc") and its section 1, one row per code with its `qas` commit (l.25-26). The
    repository's manifest says `0.0.0` until a tag (W36), so before a release there is no version
    number to compare.
15. **How the tests' packages are installed** (`.github/actions/test-env/action.yml`): `setup-uv`
    with its cache keyed on `pyproject.toml` and the group (l.27-31); then `uv pip install --system
    --group "$GROUP"`, which brings the pinned Home Assistant, and a second `uv pip install --system
    --group test --group "$GROUP" -c <Home Assistant's package_constraints.txt>`, the constraints
    read from the installed `homeassistant` package (l.32-42). Only part of it is pinned, so the
    same tree can install other versions on another day. uv's own version is not pinned: every
    job's log says "Falling back to latest" (eighth pass; 0.13.13 → 0.14.0 from 2026-12-05 to
    2026-12-19), and Python's patch moved 3.14.10 → 3.14.11 on 2026-12-18 (`installed.tsv`).
    `uv pip freeze` lists the environment's packages "in a `requirements.txt` format"
    (docs.astral.sh/uv/pip/inspection).
16. **Where the owner's word on the next version is recorded**: `plan-0.3.md` "Releases after
    0.2.5" (l.60 on, the owner, 2026-12-15) names each coming release with its items; `CLAUDE.md`
    ("Where to continue") points to it ("which item goes where"). A pull request names no release
    (`CLAUDE.md`, the Git rule).
17. **What the jobs really install** (eighth and ninth passes: the logs of 25 successful runs, the
    first and the last of each day, 2026-12-05 … 2026-12-19; `installed/installed.tsv`, one list
    per job beside it, read from uv's "+ name==version" lines). Within a run: nine runs from
    2026-12-08 to 2026-12-20, all ten Python jobs each, have one digest per Home Assistant version
    over its five jobs in every run (18 of 18), on Python 3.14.10 and 3.14.11
    (`installed/within-run.txt`). Not seen: a run whose jobs landed on two runner images. Runs
    hours and days apart install the same list while nothing was released, across uv 0.13.15 →
    0.13.17 → 0.14.0 and Python 3.14.10 → 3.14.11 (one digest from 2026-12-16 to 2026-12-18). The
    list changes often by itself: in 15 days the supported version's list changed 8 times with no
    change of the repository's pins (`regex` four times, `idna`, `btsocket`, `urllib3`, `josepy`
    with `multidict`; the oldest version's also `nab-*` twice; a ninth change was ours,
    `vtherm-api` 0.9.0 → 0.14.1 on 2026-12-07) — about 0.55 changes a day. So a confirmation
    within the hour finds the same packages about 97 times in 100, after two days about 3 in 10
    (the main session's estimate from that rate). `pip` is not in these lists: it comes with the
    runner's Python, and uv does not install it.
18. **Job outputs** (docs.github.com, "Workflow syntax", `jobs.<job_id>.outputs`): "a maximum of 1
    MB per job", 50 MB per run; in a matrix "the last matrix job that runs and sets the output will
    override the output value". So the ten parts cannot hand their digests on as outputs; one job
    (the selection) can hand on a few kilobytes.
19. **Another run's artifact** (`actions/download-artifact`'s README, read 2026-12-20):
    `github-token` "is required when downloading artifacts from a different repository or from a
    different workflow run"; `run-id` names that run; its example uses `name` with `run-id` and a
    "token with actions:read permissions on target repo". `tests.yml` pins it today by its commit
    (l.271, v8.0.2).
20. **The dashboard's pins**: the SDK `@vtherm/dashboard-sdk` 0.3.1 (`frontend/package.json` l.22,
    `frontend/package-lock.json` l.12, l.881-883) and the dashboard's release zip 0.3.1
    (`scripts/bootstrap_dashboard.sh` l.13-15, its SHA-256 beside it), while the SDK 0.4.0 is out
    (research, second pass: the SDK's early warning tested 0.4.0). "Always the newest"
    (`CLAUDE.md` l.173-180) covers VT, SmartPI and `vtherm_api` only. The early warnings pick the
    newest as GitHub's `releases/latest` for VT and SmartPI (`tests.yml` l.434), npm's `latest`
    for the SDK (l.397) and `uv pip install -U` for `vtherm-api` (l.354).
21. **The required check's name** (`.github/rulesets/main.json`, `qas.json`, `dev.json`): each
    `context` carries an en dash (U+2013, bytes `e2 80 93`) — "Tests – supported Home Assistant
    version" — and `integration_id` 15368. The name is the matrix job's `name:
    ${{ matrix.label }}` (`tests.yml` l.227-240). The per-version floors are checked in those two
    jobs (l.312-332), over the artifacts `coverage-*-${{ matrix.group }}` (l.276, the fix of
    2026-12-07). Each part uploads only `path: .tmp/coverage.*` with `if-no-files-found: error`
    and `overwrite: true` (l.142-150): artifacts stay with a run across its attempts, and a re-run
    replaces them only where it uploads. The gathering checks that each part's file exists and
    that no other `coverage.*` file came in (l.279-311), and `coverage combine` reads every
    `.tmp/coverage.*` (`pyproject.toml` l.95, `data_file`); `merge-multiple: true` (l.277) lets a file
    overwrite another of the same name. It does not read the parts' own result.

Assumed:

- **A1** A `tests/conftest.py` hook for the worker count is loaded before xdist asks it; 4 workers
  on 2 physical cores make a part 25–35 % faster (expected from SMT, not measured). Measured in
  W37.1: 11.5 % faster — the expectation was wrong.
- **A2** A job with `actions: read` may list artifacts and read runs (with their `run_attempt`)
  through the runner's `gh api`, and download another run's artifact with
  `actions/download-artifact`, `run-id` and `github-token` (fact 19), a fork's token included. Its
  README says so; it is seen working in W37.5.
- **A3** The 7 days are the guard for what the digest does not see: Python's patch release with
  the `pip` it brings (left out of the digest, A5), the runner's image, uv's own version,
  Chromium's system libraries (apt) and Playwright's browser for the browser job. The data (fact
  17) shows the list did not move with uv's or Python's version; the rest is not measured. Each
  part's artifact records its Python version and the runner's image, for information only.
- **A4** A repository variable reaches every run, and one that cannot read it behaves as if unset;
  `actions/upload-artifact` with `overwrite: true` replaces a first attempt's artifact on a re-run.
- **A5** `uv pip freeze --system` lists every package the two install steps put into the runner's
  Python — the list fact 17 read from the logs — plus `pip`, which comes with that Python (fact
  17) and which `fingerprint` leaves out (in the script, not by a command-line flag), so the
  digest is the measured list. The `--system` flag is not on the inspection page (fact 15); W37.4
  runs it before relying on it, and W37.5 compares once the freeze list with the log's list.
- **A6** For `vtherm-api`, "newest" — the highest release on PyPI that is neither a pre-release nor
  yanked — is what `uv pip install -U vtherm-api` picks. uv's documentation says it prefers stable
  releases (docs.astral.sh/uv/concepts/resolution); that it skips yanked ones is assumed from PEP
  592. Where the test environment's constraints hold the newest back, the warning runs and
  installs an older one: a needless warning, never a missed one.

Literature: none applies. W37 sets no value and no rule of control and adds no option a user
sees; scope §3, principles 11–14 (`docs/en/specification/scope.md` l.75-174) are not touched.

## The new arrangement

| Stage | What | Tests | Who |
|---|---|---|---|
| work branch (`claude/<topic>`, `feature/…`) | one function or fix | none by itself; by hand: the touched area's checks locally, the full set on GitHub (`gh workflow run tests.yml --ref <branch>`) | Claude |
| pull request into `qas` | finished changes for the next version, as the owner defines it (D10) | the full set once, on the tree merged (strict); documents no test reads: none | Claude merges once the whole run has finished, `Full set passed` included |
| `qas` | the next version in the making; the source of the test Home Assistant | its push confirms | the owner's word starts a test |
| pull request `qas`→`main` | D4: the very code that passed | confirms in about a minute and a half; names the `qas` state the test Home Assistant ran | the owner approves, merges |
| `main` | code ready for a release (D6) | its push confirms; weekly the full set and every early warning | — |
| tag on `main` | the release (D5) | `release.yml`, unchanged | the owner |

"Confirms" means, here and below: every job starts as today; where a marker for this exact tree
exists (next section), each Python job installs its packages and skips its tests only where it
installed the same packages as the run that wrote the marker, and the page's two jobs skip theirs
(D8). A Python job whose packages differ tests, as if no marker existed; no marker → every job
tests. An upstream release other than the pins stops no confirmation (W37-Q9 (a)).

### What each event runs

| Event | Runs | The required check(s) report |
|---|---|---|
| pull request, base not `main`, only documents no test reads (W37-Q4) | nothing | "documents only" |
| pull request into `main` whose head is not this repository's `qas` | nothing | fail: "`main` takes pull requests from `qas` only" (D6) |
| any other pull request | every job; each confirms where the marker and, for a Python job, its packages allow, else tests; where all ten Python jobs tested and passed, its marker | "passed in full by run <link>, <date>", or the result (some jobs may have tested, some confirmed) |
| push to `qas` | with a marker, as above; else, where only such documents changed since `before`, nothing; else every job tests | as above, or "documents only" |
| push to `main` | as for any other pull request | as above |
| by hand | the full set and its marker; early warnings `if-newer` (default) or `always` | the result |
| schedule (on `main`, fact 7) | the full set; every early warning | the result |

Wherever upstream has a release other than the pins, a run that found a marker runs the early
warnings that differ, and tests nothing else again for it (W37-Q9 (a)). Until the switch a pull
request into `dev` is "any other pull request": its tree is new, so it runs the full set as today,
and `dev`→`qas` confirms. After
it, a pull request into `qas` behaves the same way: W37.4's header and conditions name no branch
but `qas` and `main`, so the switch changes no workflow file. Each push that changes the workflow
needs its own grant of the `workflow` scope. **Two pushes by design** (W37-Q8 (b)): W37.4, and
W37.8, which renames the two old required jobs once the rulesets require the new one; each reviewed
locally first, and every other fix to the workflow needs a further grant. A pull request into
`main` is never "documents only" (D4), and it comes from `qas` only: one whose head is a work
branch, or a fork's `qas`, fails (`CONTRIBUTING.md` l.17-18 already says such pull requests are
closed).

### The required check (W37-Q8 (b))

As the main session proposed and the owner confirmed at the stop before W37.4 (O14): **one**
required check, `Tests – full set`, in place of the two. It reports the full set's result on both Home
Assistant versions with their floors, the page and the browser; or "passed in full by run …"; or
"documents only"; or the refusal. The two jobs per version stay, and keep their work: each
gathers its version's five parts and checks every module's floor over that version's own coverage
(fact 21). `Tests – full set` needs both and fails unless each is `success`. Three steps, so no
merge is ever blocked: (i) W37.4 adds it beside the two old ones, all three reporting on every run;
(ii) at the switch (W37.6) the owner, who edits `qas`'s ruleset anyway, requires the new name in
`qas`'s and `main`'s rulesets instead of the old two; (iii) W37.8, a second workflow push, gives
the two per-version jobs names of their own that no ruleset requires — proposed: `Parts and floors
– supported Home Assistant version` and `Parts and floors – oldest supported Home Assistant
version` — their floors unchanged. Below, "the required check" means all three until (iii).

The name must match byte for byte. Today's names carry an en dash (U+2013) and the rulesets name
the check with `integration_id` 15368, GitHub Actions (fact 21); a hyphen typed in its place would
name a check no run reports and block every merge. So at (ii) the owner picks the name from the
list GitHub's ruleset page suggests (source: GitHub Actions) rather than typing it — that the page
lists checks that have reported in the repository is assumed, and W37.4's runs make the new name
report; before the stop at W37.8 the main session reads both
rulesets (`gh api repos/Shadow-230/vtherm-smart-boiler/rulesets/<id>`) and compares each
`context` byte for byte with the job's name in `tests.yml`, and its `integration_id` with 15368.

### How a later run knows this exact code passed

Kept from the first version, as reviewed, with what it holds and when it is written changed. A job
`Full set passed` writes a marker only where, in this run:

- all ten Python jobs tested and passed — `needs.parts.result == 'success'` (a matrix job's result
  is `success` only where every leg is) and ten `installed.*` files, no `confirmed.*` file;
- each Home Assistant version's five digests agree (fact 17);
- the page's and the browser's jobs are `success`, having tested in this run or confirmed on the
  accepted marker, and both per-version jobs and `Tests – full set` are `success`;
- the run is not documents only.

A run in which any Python job confirmed writes none; otherwise it writes none either where a
condition fails, and its summary says why. The early warnings and Validate are not part of it.
It uploads `full-set-<tree>` (`git rev-parse HEAD^{tree}`: tree, commit, run, `run_attempt`,
event, the date of the run; per Home Assistant version the digest of the installed packages and
their list, below; no constraints file; and the **evidence date**), kept 7 days, `overwrite: true`
(A4). The evidence date is the oldest test evidence the marker stands on: this run's date where
every job tested; the accepted marker's evidence date where the page's jobs confirmed on it. So
the 7 days never renew for what was only confirmed: a chain of such markers ends 7 days after the
first test. The parts hand it their digests and lists in their artifacts (fact 18; the files under
"What the tests were installed with"). A later run looks the name up (`GET
/repos/{owner}/{repo}/actions/artifacts?name=full-set-<tree>`) and, of several markers for one
tree, takes the newest valid one by its artifact's `created_at`. It accepts a marker only where
`expired` is false, `created_at` is not in the future and not before the marker's evidence date,
the evidence date is under 7 days old and not in the future,
`workflow_run.repository_id` and `head_repository_id` are both this repository's (a fork's run
fails it), the run is this workflow (`path` = `.github/workflows/tests.yml`), and the marker's
`run_attempt` equals the run's current one, read with the run (A2) — so a later "re-run all jobs"
that fails, or any later attempt that wrote no marker, refuses it: the full set. The tree holds
the workflow, the pins and every test, so an old marker never vouches for a new arrangement. Every
checkout keeps GitHub's default ref (in a pull request, the merge).

### "The dependencies had no update" (D8, as the main session reads O12)

Two checks were considered, beside the marker. The first is built; the second is not made
(W37-Q9 (a)). No dry
resolution is made: what a job would install is not guessed beforehand, it is read after the job
has installed it (fact 17).

- **What the tests were installed with** (the main session's design). Every job starts as today.
  The selection job (`What to run`) does not decide "confirmed" by itself; with `run` it hands on
  whether it accepted a marker for this tree (`marker_ok`), the run that wrote it, and the marker's
  digest and package list per Home Assistant version (empty where none).
  - **Each of the ten Python jobs** (`parts`) installs its environment with the same action as
    today. One step then lists what is installed (`uv pip freeze --system`, A5), has
    `scripts/ci_select.py` turn it into a digest — the SHA-256 of the sorted, normalised
    `name==version` lines, `pip` left out — and compares it with the marker's digest for its
    version. Equal, with `marker_ok`: the step says `same=true`; the job skips Ruff, formatting,
    types and the tests. Anything else: the steps run as today. Any error in that step — the
    script crashing, the freeze failing — ends as `same=false`: the tests run, the job does not
    fail there. A step skips only where the output is `true`; the script prints lower case only,
    and a missing or empty output runs the tests (GitHub compares strings without regard to case,
    its expressions documentation, so `True` would skip too — hence lower case only, pinned by a
    test). The check that the oldest version is the one `hacs.json` declares runs either way (a
    second).
  - **The files each part uploads**, one name per part, none matching `.tmp/coverage.*` (which
    `coverage combine` reads, fact 21), all in its usual artifact `coverage-<part>-<group>`, whose
    upload's `path` takes the three patterns: a tested part — `.tmp/coverage.<group>-<part>` as
    today and `.tmp/installed.<group>-<part>.txt` (its list and digest); a confirming part —
    `.tmp/confirmed.<group>-<part>` (the accepted marker's run and digest). Both kinds also record
    the job's Python version and runner image, for information only. The per-version jobs download
    `coverage-*-<group>` (today's pattern, the fix of 2026-12-07); `Full set passed` downloads
    `coverage-*` for both versions. The check "Coverage not from this version's parts" also
    rejects an `installed.*` or `confirmed.*` file of another version or part.
  - **The page's job and the browser's job** have no Python packages: their npm packages come
    from the lock file with its checksums, part of the tree. They skip their steps on `marker_ok`
    alone. What that does not see — Chromium's system libraries from apt, Playwright's browser
    download, the runner's image — only the 7 days bound (A3).
  - **The two per-version jobs** (today's required jobs, fact 21), per version, fail first unless
    `needs.parts.result == 'success'` and the page's and the browser's jobs are `success`:
    artifacts stay with the run across its attempts (fact 21), so after "re-run all jobs" a part
    that failed before its upload leaves its first attempt's file in place, and the files alone
    could pass with the parts red. Then: all five parts tested → every part passed and every module
    at its floor, as today; all five confirmed → pass only where the selection's `marker_ok` is
    `true` and each `confirmed.*` file names the accepted marker's run and this version's digest —
    the floors having been checked by the run that wrote the marker, named in the summary; mixed
    (a package released in the seconds while the jobs were starting) → fail, with the message
    "packages changed during the run: re-run all jobs" (a re-run of the failed jobs alone would
    find the same mix).
  - **No job is skipped as a whole** except, as today, for documents only, and for `refused`.
    Today the required jobs read the page's and the browser's results but only the parts' files
    (`tests.yml` l.279-311); from W37.4 the per-version jobs, `Tests – full set` and `Full set
    passed` also read `needs.parts.result`, so every job must be `success` and GitHub's "a skipped
    required job counts as passed" gains no new path; every required job keeps `if: always()`
    (below).
  - **Where a marker exists but a Python job's packages differ**, the Python jobs whose packages
    differ test (in practice a version's five together, fact 17), the page's jobs confirm. Where
    all ten Python jobs tested and passed, `Full set passed` writes a new marker, its evidence date
    the accepted marker's (above); where only some tested, none is written. Three cases, in "The
    numbers".
  - **Transparency.** A job that tests although a marker exists prints which packages differ, the
    marker's list against its own. A confirming job's summary names the run that tested.
  - **How the marker's lists travel**: as outputs of the selection job, one line each, its
    `name==version` entries separated by spaces. Each list is a few kilobytes, far below the 1 MB a
    job may hand on (fact 18); outputs need no second download in ten jobs and no `actions: read`
    there, and the selection job checks every entry before it hands the list on. The parts read
    the outputs through their step's environment, never written into the step's script.
  - **Fail safe.** A list that cannot be read, a line that is not `name==version`, one name twice
    with two versions, an empty list, a marker without a digest for that version, an error in the
    compare step → the tests run. The selection job's errors reading GitHub's API → `marker_ok`
    false → everything runs; only the selection job itself failing fails the required check, as
    the documentation gate does today (`tests.yml` l.248-251).
- **The watched dependencies** (not made: W37-Q9 (a), O14). As first written: where VT, SmartPI, `vtherm_api`
  or the dashboard SDK has a release other than the pin, nothing is confirmed. As things stand it
  would never confirm: the SDK is pinned at 0.3.1 while 0.4.0 is out, and "always the newest" does
  not cover it (fact 20). Nor does it add information: the full set installs the pins, so running
  it again because upstream moved repeats the same test; the early warning is the test that uses
  the newer release, in part (W37-Q9 says what it leaves out). So W37.3's shape stays: the
  selection takes no upstream input, and the early warnings' comparison (`differs`, `pins_from`)
  decides only which early warnings run.
  Under (b) or (c), not chosen, W37.4 would have added one condition: `upstream_differs` →
  `marker_ok` false, in `select`.

The 7 days stay as the guard for what the list does not see (A3); with the packages compared, they
rarely decide anything now. The pushes to `qas` and `main` confirm under the same conditions; a
push to `qas` after a merge of only documents no test reads runs nothing.

A marker vouches only for its exact tree; there is no look-back across documents. So:

- Strict `qas` makes the tree a pull request tested the tree merged: the push to `qas` finds its
  marker. Claude merges only once the whole run has finished, `Full set passed` included: the
  required checks turn green before the marker is uploaded, and a merge in between makes the push
  to `qas` run the full set again (a cost only, never less tested).
- The pull request `qas`→`main` tests GitHub's merge, whose tree is `qas`'s while `main` holds
  nothing `qas` lacks (first pass, `git merge-tree`): it finds the same marker, and so does the
  push to `main`.
- Where a documents-only merge was the last into `qas`, its tree has no marker: its push runs
  nothing, and the release's pull request runs the full set itself — once on that tree.
  So that the owner does not wait, Claude starts a full run on `qas` by hand before asking for a
  release; its marker serves the pull request.
- A marker whose evidence date is older than 7 days (`qas` held long by a test on Home Assistant)
  is refused: the full set.

**Fail safe.** Any doubt runs the full set: no marker, an API error or an answer it cannot read, a
git error, no `before` commit, a marker from a fork, another workflow, expired or too old (by its
evidence date), a marker's list, digest or evidence date missing, malformed or not matching, a
job's own list unreadable or different, the compare step failing. The selection job has `actions:
read` and `contents: read` only; the workflow keeps `contents: read`, never `pull_request_target`
or `workflow_run`. A confirming job's summary names
the run that tested; a job that tests although a marker exists prints the packages that differ.

**The owner's switch.** A repository variable `CI_FULL_SET_EVERYWHERE`, set by the owner to `true`,
makes every run the full set with no marker check — today's behaviour, back without a workflow
push. Unset, empty or `false` (in any case, spaces around it ignored): the normal selection; any
other value counts as `true` (A4).

### The early warnings

A small job compares the newest releases with the pins: `vtherm-api` on PyPI against
`pyproject.toml`; VT's and SmartPI's newest release commits against
`.github/actions/test-env/action.yml`; the dashboard SDK on npm against
`frontend/package-lock.json`. Each runs where its newest **differs** from the pin (a release
withdrawn upstream too) or the comparison fails — on pull requests into `main`, on any run that
accepted a marker (W37-Q2's answer), and by hand (W37-Q3 (a)); every one on the schedule and by
hand with `always`. It blocks nothing and never counts for the marker. Claude's
run by hand at a session's start, where the last is over 7 days old, moves from `dev` to `qas`.

"Newest" means what each early warning installs (fact 20): for `vtherm-api`, the highest release on
PyPI that is neither a pre-release nor yanked, what `uv pip install -U` picks (A6); for VT and
SmartPI, GitHub's `releases/latest` (no pre-release, no draft), its tag's commit; for the SDK,
npm's `dist-tags.latest`. The comparison job's steps fetch these (`curl` of PyPI's JSON, `gh api`,
`npm view`) into files; the script only compares. Proposed: the dashboard's release zip
(`scripts/bootstrap_dashboard.sh`) is watched with the SDK — GitHub's `releases/latest` of the
dashboard against the script's version; a difference runs the SDK's early warning and is named in
its summary. No early warning renders the page in a newer dashboard today; that is not added here.

### Where the choice lives

`scripts/ci_select.py`, beside `scripts/release.py`; pure functions with unit tests in
`tests/test_ci_select.py`. Their exact shapes are in "The script's interface (W37.3)", below; in
short:

- `documents_only(files)` — the one list of documents no test reads; `files` is `None` where the
  diff could not be read;
- `select(event, files, marker_ok, switch)` → three outputs, exactly one `true`:
  `documents_only`, `refused` (a pull request into `main` whose head is not this repository's
  `qas`, read from `event`), `run`; with `run`, `marker_ok` passed on (always false under the
  switch, by hand and on the schedule), and false with the other two;
- `pick_marker(artifacts, runs, tree, repository_id, now)` → of the markers found for the tree,
  the newest whose artifact and run pass, by its artifact's `created_at`; then `accept_marker(
  candidate, marker, tree, now)` checks that one's content → its run, its evidence date and, per
  Home Assistant version, its digest and list — or nothing (a content that fails is not replaced
  by an older candidate). Besides the rules above (aged by the evidence date; `created_at`
  neither in the future nor before it), it refuses a marker whose evidence date is missing, not a
  date or in the future, whose digest is not 64 hexadecimal characters, whose list has a line
  that is not `name==version`, or whose digest is not `fingerprint` of its own list;
- `evidence_date(run_date, page_confirmed, accepted_evidence)` → the new marker's evidence date:
  the run's date where every job tested, the accepted marker's evidence date where the page's
  jobs confirmed; `None` (no marker) where they confirmed with no accepted marker;
- `fingerprint(listing)` — the SHA-256 of the sorted `name==version` lines of a freeze listing,
  names normalised (lower case; runs of `-`, `_`, `.` as one `-`); blank lines, comments and `pip`
  left out; `None` where a line is anything else (an editable install, `name @ url`), where one
  name comes twice with two versions, or where nothing is left;
- `same(marker_ok, marker_digest, digest)` → `true` only where `marker_ok` and both digests are
  there and equal;
- `confirmed_ok(group, marker_ok, marker_run, marker_digest, files)` → the per-version jobs' "all
  five confirmed" only where `marker_ok` and each `confirmed.*` file names that run and digest;
- `gate`, `gather`, `verdict`, `build_marker` → the per-version jobs', `Tests – full set`'s and
  `Full set passed`'s decisions; `early_warnings` → which early warnings run;
- `package_changes(marker_list, installed)` → the packages added, removed or at another version,
  with both sides, printed by a job that tests although a marker exists;
- `differs(pins, newest)` and `pins_from(pyproject, action, lock, dashboard_script)` → one output
  per early warning; the manual run's `early_warnings` input, any value but `if-newer`, counts as
  `always`; `newest_pypi(document)` picks from PyPI's JSON the newest as A6 defines it;
- a drift guard in its tests: `tests/`, `frontend/src`, `frontend/e2e`, `scripts/`, `sim/` and
  `devenv/j4` scanned for a path into the "no test reads" list (also built from parts). Heuristic,
  not what safety rests on: a wrong list only delays a finding.

A thin `main` does the git calls, reads the files the workflow's steps fetched, and prints each
output as `true` or `false`, lower case only (the digests and lists as they are). **No network
code in the script**: the selection job's steps fetch from GitHub — the artifact's lookup and the
run with the
runner's `gh api`, the marker's content with `actions/download-artifact`, pinned by its commit,
with `run-id` and `github-token` (fact 19, A2) — and an error there leaves a file missing, so
`marker_ok` is false. The token is in those steps' environment only, never in the script's; with
no HTTP call in it, no token can be forwarded on a redirect. The script runs on the runner's
Python before `setup-python` in the selection job and on the job's Python in the parts: the
standard library only; the lint step runs `mypy --python-version 3.12 scripts/ci_select.py`, as
`ast.parse` checks syntax only. No path table, no second set of jobs: today's jobs, each with a
job-level `if` on `run`; inside, the steps skip on `same` (the Python jobs) or `marker_ok` (the
page's two). Every required job — `Tests – full set`, and the two per-version jobs (required until
W37.8, gathering after it) — keeps `if: always()` (today's, `tests.yml` l.227-231), because GitHub
counts a skipped required job as passed. The per-version jobs: `run` → `needs.parts.result`, the
page's and the browser's results each `success`, then the three cases above; `documents_only` →
pass, "documents only"; `refused` → fail with its message. `Tests – full set`: `run` →
`needs.parts.result`, both per-version jobs, the page's job and the browser's job each `success`;
`documents_only` → pass; `refused` → fail. Both fail where the selection job is not `success` or
its outputs are not exactly one `true`, as the documentation gate does today (`tests.yml`
l.248-251).

### The script's interface (W37.3)

Fixed here so that `scripts/ci_select.py` and `tests/test_ci_select.py`, written apart, meet. Where
this section and the text above differ, this section holds.

**The module.** The standard library only (`tomllib` included); runs on Python 3.12 and 3.14;
`from __future__ import annotations`; every function typed, clean under `mypy --python-version
3.12 scripts/ci_select.py`; no network module imported (`urllib`, `http`, `socket`, `ssl`); no
`uv` or `gh` called. Constants: `GROUPS = ("ha", "ha-minimum")` (the groups of `pyproject.toml`
l.29-30), `PARTS = ("core", "1", "2", "3", "4")`, `WORKFLOW_PATH = ".github/workflows/tests.yml"`,
`MAX_AGE = datetime.timedelta(days=7)`, `NO_TEST_READS` (below). The tests load it as
`tests/test_release.py` l.502-515 loads `release.py`: `importlib.util.spec_from_file_location`
under the name `vtherm_smart_boiler_ci_select_script`, put into `sys.modules` before
`exec_module` (its dataclasses look their module up there). `main(argv: Sequence[str] | None =
None) -> int`; `if __name__ == "__main__": sys.exit(main())`.

**Types.** Times are `datetime.datetime` aware in UTC; a naive `now` is a programming error
(`ValueError`), the only exception a pure function raises. On the wire a time is
`YYYY-MM-DDTHH:MM:SSZ` (GitHub's form); anything else does not parse. A digest is 64 lower-case
hexadecimal characters; a tree or commit 40 or 64. A package list is `dict[str, str]`, normalised
name → version. An `int` field never takes a `bool`. Dataclasses, all `frozen=True`:

| Dataclass | Fields |
|---|---|
| `Event` | `name: str` (`github.event_name`); `base: str \| None` (a pull request's `github.base_ref`, a push's `github.ref_name`, else `None`); `head_branch: str \| None` (a pull request's `github.head_ref`); `head_repository_id: int \| None` (`github.event.pull_request.head.repo.id`); `repository_id: int` (`github.repository_id`) |
| `Selection` | `documents_only: bool`; `refused: bool`; `run: bool`; `marker_ok: bool`; `reason: str` |
| `Candidate` | `artifact_id: int`; `run_id: int`; `created_at: datetime`; `run_attempt: int` (the run's current attempt) |
| `Marker` | `run_id: int`; `evidence_date: datetime`; `digests: dict[str, str]` and `packages: dict[str, dict[str, str]]`, each keyed by both groups |

**Pure functions.** Each returns the value shown for bad input, never raises (but for a naive
`now`).

| Function | Returns | Bad, missing or mixed-up input |
|---|---|---|
| `documents_only(files: Sequence[str] \| None) -> bool` | `True` only where every path full-matches one of `NO_TEST_READS` | `None`, empty → `False`; one path matching none (`./README.md`, `README.MD`, a trailing space, `.github/…`, an unknown path) → `False` |
| `select(event: Event, files: Sequence[str] \| None, marker_ok: bool, switch: str \| None) -> Selection` | the rules below | never two of the three `True` |
| `switch_on(raw: str \| None) -> bool` | `False` for `None`, empty, or `false` in any case after stripping; `True` for anything else | — |
| `pick_marker(artifacts: object, runs: Mapping[int, object], tree: str, repository_id: int, now: datetime) -> Candidate \| None` | of the entries of `artifacts["artifacts"]` that pass, the newest by `created_at` (equal: the larger `id`) | not a dict or no list → `None`; an entry failing any check is skipped |
| `accept_marker(candidate: Candidate \| None, marker: object, tree: str, now: datetime) -> Marker \| None` | the marker where every check passes | any check failing → `None` (never an older candidate instead: less confirmed, never less tested) |
| `evidence_date(run_date: datetime, page_confirmed: bool, accepted_evidence: datetime \| None) -> datetime \| None` | `run_date` where not `page_confirmed`; `accepted_evidence` where it is | `page_confirmed` with `accepted_evidence` `None` → `None` (no marker) |
| `packages(listing: str \| None) -> dict[str, str] \| None` | the parsed list: lines stripped; blank lines and lines starting `#` skipped; the rest full-match `([A-Za-z0-9][A-Za-z0-9._-]*)==([A-Za-z0-9][A-Za-z0-9.+!_-]*)`, the name lower-cased with each run of `-`, `_`, `.` made one `-`; `pip` dropped; a name twice with one version kept once | `None`, nothing left, any other line (`-e …`, `name @ url`, `name>=1`), a name twice with two versions → `None` |
| `fingerprint(listing: str \| None) -> str \| None` | SHA-256 of `"".join(f"{n}=={v}\n" for n, v in sorted(packages(listing).items()))`, UTF-8 | `packages` `None` → `None` |
| `encode(pkgs: Mapping[str, str]) -> str` | the list on one line: sorted `name==version`, one space between | — |
| `same(marker_ok: bool, marker_digest: str \| None, digest: str \| None) -> bool` | `True` only where `marker_ok` and both are valid digests and equal | anything else → `False` |
| `confirmed_ok(group: str, marker_ok: bool, marker_run: int \| None, marker_digest: str \| None, files: Mapping[str, str \| None]) -> bool` | `True` only where `marker_ok`, `files` has exactly the five parts, and each content is a valid confirmed file of this group and part naming `marker_run` and `marker_digest` | anything else → `False` |
| `gate(selection_result: str, outputs: Mapping[str, str]) -> str` | `"documents_only"`, `"refused"` or `"run"` | selection not `success`, or not exactly one of the three outputs `true` → `"broken"` |
| `gather(group: str, results: Mapping[str, str], marker_ok: bool, marker_run: int \| None, marker_digest: str \| None, files: Mapping[str, str \| None]) -> tuple[str, str]` | (`"tested"` \| `"confirmed"` \| `"mixed"` \| `"failed"`, message) | below |
| `verdict(selection_result: str, outputs: Mapping[str, str], results: Mapping[str, str]) -> tuple[bool, str]` | `Tests – full set`: `gate` `documents_only` → pass; `run` → pass only where `results` holds `parts`, `page`, `browser`, `ha`, `ha-minimum` each `success` | `refused`, `broken`, a key missing or another value → fail |
| `build_marker(*, tree: str, commit: str, run_id: int, run_attempt: int, event: str, run_date: datetime, marker_ok: bool, accepted_evidence: datetime \| None, results: Mapping[str, str], files: Mapping[str, str \| None]) -> tuple[dict[str, object] \| None, str]` | the marker's JSON (below), `created` = `run_date`, or `None` and why | below |
| `package_changes(marker: Mapping[str, str], installed: Mapping[str, str]) -> list[tuple[str, str \| None, str \| None]]` | (name, marker's version, installed version) for each name that differs, sorted by name; `None` for a side without it | — |
| `pins_from(pyproject: str, action: str, lock: str, dashboard_script: str) -> dict[str, str \| None]` | keys `vtherm-api`, `versatile_thermostat`, `vtherm_smartpi`, `dashboard-sdk`, `dashboard` | each key `None` where its pin is not found or malformed |
| `newest_pypi(document: object) -> str \| None` | the highest version in `document["releases"]` that is a final or post release (`^\d+(\.\d+)*(\.post\d+)?$`), has at least one file and not every file `yanked` | malformed, none left → `None` |
| `differs(pins: Mapping[str, str \| None], newest: Mapping[str, str \| None]) -> dict[str, bool]` | per key of `pins`: `True` where either side is `None` or empty, or they differ after a leading `v` is dropped | — |
| `early_warnings(differ: Mapping[str, bool], event: Event, marker_ok: bool, mode: str \| None) -> dict[str, bool]` | keys `vtherm_api`, `vt_smartpi` (VT or SmartPI), `dashboard_sdk` (SDK or zip): schedule → all `True`; `workflow_dispatch` → `differ` where `mode == "if-newer"`, else all `True`; a pull request into `main` or `marker_ok` → `differ`; else all `False` | a key missing in `differ` counts as `True` |

`NO_TEST_READS`, full-match regular expressions: `docs/[^/]+/(development|testing|technical)/.+`,
`docs/images/.+`, `docs/[^/]+/README\.md`, `README\.md`, `README\.pl\.md`, `CLAUDE\.md`,
`CONTRIBUTING\.md`, `devenv/README\.md`.

`select`: the switch on → `run`, `marker_ok` false. `pull_request`: base `main` → `refused` unless
`head_branch == "qas"` and `head_repository_id == repository_id`, else `run`; another base →
`documents_only` where `documents_only(files)`, else `run`. `push` to `qas`: `marker_ok` → `run`;
else `documents_only(files)` → `documents_only`; else `run`. `push` to `main` and any other push →
`run`. `workflow_dispatch`, `schedule` and an unknown event → `run`. `marker_ok` passes through
only with `run` on `pull_request` and `push`; else `false`.

`pick_marker` checks, per entry: a dict; `name == f"full-set-{tree}"`; `expired is False`;
`created_at` parses and is not after `now`; `workflow_run` a dict with `id`,
`repository_id == repository_id` and `head_repository_id == repository_id`; `runs[id]` a dict
with the same `id`, `path == WORKFLOW_PATH`, `run_attempt` an `int` ≥ 1. It reads these fields
only (GitHub's REST reference, "List artifacts for a repository" and "Get a workflow run": the
artifact's `id`, `name`, `expired`, `created_at`, `workflow_run.id`, `.repository_id`,
`.head_repository_id`; the run's `id`, `path`, `run_attempt`).

`accept_marker` checks: the marker a dict with `version == 1`; `tree` equal to `tree`; `run_id ==
candidate.run_id`; `run_attempt == candidate.run_attempt`; `evidence_date` parses, is not after
`now`, `now - evidence_date < MAX_AGE`, and `candidate.created_at >= evidence_date`; `groups` with
exactly the two groups, each a `digest` and a `packages` list whose `packages` parse and whose
`fingerprint` equals `digest`.

`gather`, in order: `results["parts"]`, `["page"]`, `["browser"]` not all `success` → `failed`.
`files` maps file names under the downloaded folder to their content (`None` where unreadable);
a `coverage.*`, `installed.*` or `confirmed.*` name not of this group's five parts → `failed`. Per
part: `coverage.<group>-<part>` without `confirmed.<group>-<part>` → tested; the confirmed file
without the coverage file → confirmed; both or neither → `failed`. All five tested → `tested`;
all five confirmed → `confirmed` where `confirmed_ok`, else `failed`; some of each → `mixed`
("packages changed during the run: re-run all jobs").

`build_marker` gives `None` where `marker_ok` is true and `accepted_evidence` is `None`; where any of
`results["parts"]`, `["page"]`, `["browser"]`, `["ha"]`, `["ha-minimum"]`, `["verdict"]` is not
`success`; where a `confirmed.*` file is present; where an `installed.<group>-<part>.txt` is
missing, unreadable, or its digest is not the `fingerprint` of its own list; or where a group's
five digests differ. Its evidence date is `evidence_date(run_date, marker_ok,
accepted_evidence)`; `files` holds both groups' downloaded files by name.

**The files** (UTF-8, `\n` line ends).

- `.tmp/installed.<group>-<part>.txt`: header lines `# group: <group>`, `# part: <part>`, `#
  digest: <digest>`, `# python: <version>`, `# image: <ImageOS> <ImageVersion>` (or `unknown`),
  then the normalised, sorted `name==version` lines, `pip` left out. Its own `fingerprint` (the
  comments skipped) equals its `# digest`.
- `.tmp/confirmed.<group>-<part>`: one JSON object `{"group": str, "part": str, "marker_run":
  int, "digest": str, "python": str, "image": str}`.
- The marker, `marker.json` in the artifact `full-set-<tree>`: `{"version": 1, "tree": str,
  "commit": str, "run_id": int, "run_attempt": int, "event": str, "created": str, "evidence_date":
  str, "groups": {"ha": {"digest": str, "packages": [str, …]}, "ha-minimum": {…}}}`, times as
  above, `packages` the sorted `name==version` entries.

**The command line.** Arguments only; it never reads a token, opens no connection, and reads no
environment variable but those named. The workflow's steps pass every value as `--name=value`, so
that an empty value or one that begins with a dash is still a value; a dash-led value passed as a
separate argument is a wrong command line (exit 2). Outputs go to standard output as `name=value` lines for
`$GITHUB_OUTPUT`, booleans `true` or `false` in lower case, a list as `encode` gives it, an empty
value as `name=`; messages go to standard error and, where `GITHUB_STEP_SUMMARY` names a file, to
that file. Exit 2 is `argparse`'s for a wrong command line; an unexpected crash exits non-zero.

| Sub-command (step) | Arguments | Prints | Exit |
|---|---|---|---|
| `select` (the selection, after the lookup and the download) | `--event`, `--base`, `--head-branch`, `--head-repository-id`, `--repository-id`, `--tree`, `--base-sha`, `--before`, `--switch` (the variable's raw value, empty when unset), `--artifacts FILE`, `--runs DIR` (`run-<id>.json`), `--marker FILE` | `documents_only`, `refused`, `run`, `marker_ok`, `marker_run`, `marker_evidence_date`, `digest_ha`, `digest_ha_minimum`, `packages_ha`, `packages_ha_minimum`, `started` (now) | 0 whenever it prints; a missing or unreadable file, a git error, an all-zero or unknown `--before` → `marker_ok` false or `files` `None`, still 0 |
| `pick` (between the lookup and the download) | `--artifacts`, `--runs`, `--repository-id`, `--tree` | `marker_run` (empty where none) | 0 |
| `compare` (a part, after the install) | `--group`, `--part`, `--freeze FILE`, `--out-dir DIR`; env `MARKER_OK`, `MARKER_RUN`, `MARKER_DIGEST_HA`, `MARKER_DIGEST_HA_MINIMUM`, `MARKER_PACKAGES_HA`, `MARKER_PACKAGES_HA_MINIMUM`, `ImageOS`, `ImageVersion` | `same`; writes the confirmed file (where `same`) or the installed file (where the freeze parses); the package changes to the summary | 0; the step wraps it so that a non-zero exit or no output gives `same=false` |
| `gate` (the per-version jobs and `Tests – full set`, first) | `--selection-result`, `--documents-only`, `--refused`, `--run` | `outcome` | 0 for `documents_only` and `run`; 1 for `refused` and `broken` |
| `gather` (a per-version job) | `--group`, `--dir`, `--parts-result`, `--page-result`, `--browser-result`; env `MARKER_OK`, `MARKER_RUN`, `MARKER_DIGEST_HA`, `MARKER_DIGEST_HA_MINIMUM` | `case` | 0 for `tested` (the floors follow) and `confirmed`; 1 for `mixed` and `failed` |
| `verdict` (`Tests – full set`) | `--selection-result`, the three outputs, `--parts-result`, `--page-result`, `--browser-result`, `--ha-result`, `--ha-minimum-result` | — | 0 pass, 1 fail |
| `write-marker` (`Full set passed`) | `--dir`, `--tree`, `--commit`, `--run-id`, `--run-attempt`, `--event`, `--run-date` (the selection's `started`), `--out FILE`, the five results and `--verdict-result`; env `MARKER_OK`, `MARKER_RUN`, `MARKER_EVIDENCE_DATE` | `written`; why not, to the summary | 0 always: no marker is a cost, not a failure |
| `compare-upstream` (the early warnings' job) | `--pyproject`, `--action`, `--lock`, `--dashboard-script`, `--pypi FILE`, `--newest FILE` (`{"versatile_thermostat": commit, "vtherm_smartpi": commit, "dashboard-sdk": version, "dashboard": tag}`, written by the step), `--event`, `--base`, `--marker-ok`, `--mode` | `vtherm_api`, `vt_smartpi`, `dashboard_sdk` | 0; an unreadable file → that comparison failed → its warning runs |

The selection job's order: the lookup (`gh api` into `--artifacts` and `--runs`, errors ignored),
`pick`, `actions/download-artifact` where `marker_run` is not empty (errors ignored), `select`
(which calls `pick_marker` again on the same files and `accept_marker` on the download).
`write-marker` takes `accepted_evidence` from the selection's `marker_evidence_date` (empty →
`None`). Seen on GitHub on 2026-12-20 (the main session, `gh api`, run 50613347820): a run's
`path` reads exactly `.github/workflows/tests.yml` and carries `run_attempt`; an artifact entry
carries `id`, `name`, `expired`, `created_at` and `workflow_run` with `id`, `repository_id`,
`head_repository_id`; the list by `name` returns the artifacts of every run, the newest first; and
after six attempts that run listed only its last attempt's artifacts, the one uploaded without
`overwrite` too — so whether a job that uploads nothing in a later attempt still finds an earlier
attempt's file is not known, and the parts' own result is checked either way. Assumed: the runner
sets `ImageOS` and `ImageVersion` (information only; missing → `unknown`).

## Steps

Each small enough for one agent; each leaves the required check(s) reporting; each says its
measure and its undo. The cheapest and safest first; the mechanism measured in today's three
branches; only then the switch. The main session reads the measures with `gh`.

- ✅ **W37.1** The 4-worker trial (test writer): a hook in `tests/conftest.py`,
  `@pytest.hookimpl(optionalhook=True)` (pytest refuses an unknown hook without xdist), answers
  `pytest_xdist_auto_num_workers` with `os.process_cpu_count()` where `GITHUB_ACTIONS` is `true`
  (fact 9, A1); if kept, W37.4 writes `-n logical` into the commands and the hook goes. Measure:
  at least 6 runs with 4 workers (the pull request's and 5 re-runs, about 270 job-minutes once)
  against the 2-worker runs of the same week; kept where the parts' median test-step time falls
  15 % or more, with no new failure and no test near its 300 s limit; unclear → not kept. Undo:
  revert. **Done 2026-12-20, not kept** (`research/2026-12-19-ci-analysis/workers-trial/README.md`,
  measured by the main session): six runs with 4 workers (pull request #549, run 50613347820)
  against five 2-worker runs of the same code — the parts' median test step 248 s → 220 s, −11.5 %
  (mean −12.8 %; the slowest part of a run 347 s → 299 s; the core step 40 s → 50 s; no failure;
  the slowest single test about twice as long, 74–89 s). Under the 15 % set beforehand: #549
  closed unmerged. Nothing of it goes into W37.4.
- ✅ **W37.2** The coder's guard (main session, as W36.0 did for `scripts/release.py`; done
  2026-12-20): `scripts/ci_select.py` added to the coder's paths in
  `.claude/agents/hooks/sb_guard.py`, its checks in `test_sb_guard.py` (355 of 355 pass),
  `CLAUDE.local.md`'s table brought up to date. It names `scripts/ci_select.py` only. Undo: the
  line removed.
- ✅ **W37.3** `scripts/ci_select.py` (coder, on Opus — it decides what is tested before code
  reaches a house) and `tests/test_ci_select.py` (test writer, from this plan); unused by CI yet.
  Its functions as "Where the choice lives" lists them, in the shape of W37-Q9 (a): `select` takes
  no upstream input; `differs`, `pins_from` and `newest_pypi` are built either way. The standard
  library only, no network code. Undo: revert. Done 2026-12-20: the script and its tests were
  written apart from "The script's interface" and met at the first run but for small faults,
  mostly the tests' own; the code critic found no input for which the script runs less than it
  should, and its findings — tests for changes to the script that would have gone unseen, full
  option names only, over-long numbers that may not crash — are in.
- ✅ 🔒 **Stop**: the owner confirms the new check's name (W37-Q8 (b)), answers W37-Q9 — under (b) the
  work item that moves the dashboard SDK and the dashboard's zip to the newest and adds them to
  "Always the newest" comes first; under (b) or (c) W37.4 adds the condition `upstream_differs` →
  `marker_ok` false in `select`, with its tests — and grants the `workflow` scope for W37.4's push,
  taking it back at once. Passed 2026-12-20 (O14): the name confirmed, W37-Q9 (a) — so W37.4
  carries no script change for it —, W37-Q10 (a) answered early, the scope granted.
- ✅ **W37.4** The first workflow push, reviewed locally first (main session; the workflow tests by
  the test writer, same pull request): the job `What to run` in the place of `Documentation only?`,
  with its outputs (`documents_only`, `refused`, `run`; `marker_ok`, the marker's run, its digest
  and list per version), its marker lookup through `gh api` and `actions/download-artifact`; in
  each of the ten parts, after the install, the step that lists what is installed (`uv pip freeze
  --system`, run first to see A5), computes the digest and says `same` (`false` on any error),
  every later step but the upload and the `hacs.json` check skipping only where `same` is `true`,
  the upload carrying `.tmp/coverage.<group>-<part>` and `.tmp/installed.<group>-<part>.txt`, or
  `.tmp/confirmed.<group>-<part>`; the page's and the browser's steps skipping on `marker_ok`; the
  two per-version jobs reading `needs.parts.result` first, with their three cases, their floors and
  the artifact pattern `coverage-*-${{ matrix.group }}` kept; `Full set passed` writing the marker
  with the digests, lists and evidence date where all ten Python jobs tested and passed and the
  digests of each version agree; the required check `Tests – full set` beside the two old ones,
  needing `parts` and both per-version jobs; the
  early warnings' comparison and events, the `workflow_dispatch` input, the switch, the 3.12 mypy
  step, a new header naming no branch but `qas` and `main` (no "last word"; the schedule as it
  runs).
  `validate.yml`, `release.yml`, the rulesets unchanged. Beside it: `pyproject.toml` l.38-39;
  `CLAUDE.md`'s early warnings and release step 3; `CONTRIBUTING.md` "Checks". Its own run is the
  full set (`.github/` changed). Undo: the owner sets the switch; a revert under a new grant.
  The wiring the code's review asks for (2026-12-20), each pinned by a workflow test: the
  selection job's checkout keeps the whole history (`fetch-depth: 0`, as today's `Documentation
  only?` job), else the base and `before` commits are missing and "documents only" never fires;
  every value reaches the script as `--name=value`; the per-version jobs and `Full set passed`
  download into a folder used for nothing else; `write-marker`'s `MARKER_OK` is the very output
  the page's two jobs skip on; and the script is formatted with care — the project's formatter,
  set for Python 3.14, rewrites `except (A, B):` into a form Python 3.12 cannot read, which the
  script's own test catches.
  Done 2026-12-20. The job ids: `select` (`What to run`), `parts`, `page`, `browser`, `tests` (the
  two per-version jobs), `full-set` (`Tests – full set`), `marker` (`Full set passed`), `upstream`
  (`Newer releases upstream?`) and the three early warnings. Before the push every `run:` text was
  taken out of the file and executed locally with made-up data, a first run and then a second on
  the same tree (research, eleventh pass); the two steps that use `jq`, the actions and the
  conditions are first seen on GitHub. The code critic found no state in which a required check
  passes for code that was not tested; what its review added, each pinned by a workflow test:
  `Tests – full set` says in its summary which run tested, and when, where a marker was accepted;
  **a pull request that changes `scripts/ci_select.py` runs the full set whatever its own copy
  would decide** — the step that calls `select` passes `--switch=true` where `git diff` lists the
  script, a rule kept in the workflow's own shell because the script cannot be its own judge; the
  comparison job runs on the schedule and by hand whatever became of the selection, the early
  warnings also where the comparison was cut short, and no fetch waits longer than a minute; the
  selection's checkout keeps no token for git (`persist-credentials: false`). `CLAUDE.md` also
  says: Claude merges only once the whole run has finished; before a pull request into `qas`
  whose code has no marker Claude starts a run on `dev` by hand; a failed early warning is tried
  again with a new run, never a new attempt of the same one. The workflow's tests were then
  tried against 61 deliberate faults put into the file, one at a time (research, "The workflow
  tests tried with deliberate faults"): 55 were caught at once; five more after three rules were
  added — a step that decides has no condition (the verdict skipped on an accepted marker had
  passed every test), every argument is the run's own value or a fixed path, the floors read the
  folder the parts were downloaded into; the last, `pipefail` in a step with no pipe, needs none.
  First seen on GitHub in the step's own pull request, #552, three runs on one tree (research,
  "The first runs on GitHub"). The first, the pull request's, tested everything and left the
  marker: 7 min 34 s from its start to its last job. The second, by hand, tested again, as a run
  by hand always does — the lookup found the first run's marker and the download took it from
  that run with the job's own token, and the selection set it aside — and left a second marker;
  its comparison with upstream ran one early warning, the dashboard SDK's (0.4.0 against the
  pinned 0.3.1). The third, the pull request reopened, confirmed on the newer marker: all ten
  Python jobs installed the marked run's packages (133 per version) and skipped their lint, types
  and tests, the page's two jobs ran nothing, the three checks passed naming the run that tested,
  the comparison ran the same one early warning, and no new marker was written — 2 min from its
  start to `Tests – full set`, 2 min 24 s to its last job (the estimate was a minute and a half;
  the jobs wait for a runner at each of the four stages). `head.repo.id` comes as plain digits.
  Not yet seen, left to W37.5: a matrix job's result where one leg fails, a job cut by its time
  limit, a later attempt of a run, a run from a fork, a job whose packages differ.
- ✅ **W37.5** (not waited for: the owner had the switch made at once, O15 — its note below)
  Measure in today's layout, at least 5 days with at least two promotions into `qas` and
  one into `main`: the way to a release's job-minutes (3917 a week today, fact 6), the owner's wait
  at `dev`→`qas`, every confirmation checked by hand against `git rev-parse <ref>^{tree}`, how
  often a job's packages differed from the marker's (and which), how often a run ended "mixed"
  and why, per run all ten digests with each job's runner image and Python version, once the
  freeze list against the log's list (A5), and whether the marker's download from another run
  works with the job's token (A2). On every
  run, `Tests – full set`'s verdict is compared with the two old checks'; any difference is
  reported before the stop at W37.6. Reported to the owner; nothing changes.
  Not waited for (O15, 2026-12-20). What was seen before the switch, on five runs (research,
  "The first runs on GitHub" and "The trial with one failing job"): on each, `Tests – full set`
  and the two old checks agreed; a confirmation checked by hand against `git rev-parse
  <ref>^{tree}`; the marker's download from another run with the job's token (A2); and, on a
  throwaway branch with a test that fails on the oldest supported Home Assistant only, one
  failing job of the ten — the matrix job's result was `failure`, both old checks and `Tests –
  full set` failed, `Full set passed` was skipped and no marker was written. Left to the week
  after the switch, with W37.6's own measure: the job-minutes, the owner's wait, how often a
  job's packages differ from the marker's and a run ends "mixed", all ten digests per run, the
  freeze list against the log's list (A5), a job cut by its time limit, a later attempt of a
  run, a run from a fork.
- ✅ 🔒 **Stop**: the owner says the switch may go ahead, and when (W37-Q10 is answered, (a): its
  working rule goes into `CLAUDE.md` at step 3). The go-ahead covers explicitly Claude's merge of step 3's
  pull request — the one that rewrites the rule allowing that merge. Passed: O15, at once.
- ✅ **W37.6** The switch, at a moment when `dev` and `qas` hold the same tree (right after a
  promotion, no pull request open):
  1. The owner changes `qas`'s ruleset to what `dev`'s is today, its `name` too: no `update` rule; a
     pull request with 0 approvals, no code-owner review, no last-push approval; the required
     check, strict; no deletion, no force push (facts 2–4). In `qas`'s and `main`'s rulesets the
     owner requires `Tests – full set` instead of the two old names (W37-Q8 (b), step (ii)),
     picked from GitHub's list, not typed ("The required check").
  2. The owner deletes `dev` with its ruleset (W37-Q7 (b)); Claude never deletes it.
  3. The first pull request into `qas` (main session for `CLAUDE.md` and `.github/rulesets/`, docs
     writer for the rest): `qas.json` and `main.json` as set, `dev.json` removed, and every place of
     fact 13. Its run is the full set (no workflow file: no scope); its merge by Claude proves step
     1 (fact 3).
  4. The main session moves its work: branches and worktrees cut from `dev` hold `qas`'s tree, so
     they take `qas` in and their pull requests go to `qas`; the main checkout follows `qas` (the
     deploy takes the checkout it runs from, fact 14); its local files are its own.
  Measure: a week as W37.5, and a change's time from pull request to merge. Undo: the owner sets
  `qas`'s and `main`'s rulesets back and makes `dev` again from `qas` with its ruleset (the owner's
  action; it then holds what was merged into `qas` since the switch); step 3 reverted. The
  workflow needs no change either way.
  Done 2026-12-20, at once (O15). The promotion it begins with was pull request #553, `dev` →
  `qas`, carrying #550–#552 and nothing else (`qas` and `main` held one tree before it). Its own
  run was the full set, not a confirmation — the workflow's rule for a pull request that changes
  `scripts/ci_select.py`, new against `qas` — and the push after its merge confirmed on that
  run's marker in 1 min 40 s, the first confirmation on a push. Step 1: the owner changed `qas`'s
  ruleset (no `update` rule; 0 approvals, no code-owner review, no last-push approval; strict;
  `Tests – full set` in place of the two) and `main`'s (`Tests – full set` in place of the two,
  the rest as it was). The main session read both through the API and compared them with the
  files rule by rule: each `context` is the job's name byte for byte, with `integration_id`
  15368 — so the reading the stop before W37.8 asks for is made. At the first reading `qas`'s
  check had no source ("any source": any program with write access could have reported it); the
  owner then set GitHub Actions, and gave `qas`'s ruleset the name that says what it does now,
  "qas: pull requests only, after the checks" (it was "qas: pull requests from dev only, the
  owner approves and merges"); the file records it. The bypass list is not shown to the bot's
  account, so the files keep what was recorded. Step 2: the owner deleted `dev`'s ruleset, and
  then the branch, once the main session had checked that nothing is lost with it: no commit of
  `dev`'s missing from `qas`, the same tree, no open pull request to or from it, no rule,
  release or setting naming it. GitHub now lists `main`, `qas` and this step's work branch.
  Step 3: this step's pull request, the first into `qas` — `CLAUDE.md`, the rulesets' files, and
  the documents of fact 13 by the docs writer, reviewed by the docs critic (three small
  findings, applied). No test needed a change: none pins `dev`, and the rulesets' test holds for
  any ruleset. Step 4 follows its merge; the main checkout, from which the test bench is
  deployed, moves to `qas` on the owner's word.
  The measure, read the same day on the runs since the switch instead of after a week (O16;
  research, "The measure after the switch"): twelve runs in an hour and a half. A full run took
  44 to 49 minutes of job time and 7 to 8 minutes of waiting; a confirmation about 5 minutes of
  job time, in 19 jobs of under half a minute each, and 1 min 36 s to 1 min 48 s of waiting. A
  change that passes at once costs one full run and one confirmation. All five pushes — four
  on `qas`, one on `main` — were confirmed, each on the run of the pull request whose tree it
  was; in each, all ten parts named that run's packages: no job's packages differed and no run
  ended "mixed". From opening to merge a pull request took 8 to 21 minutes, the longer ones
  with a second full run after a second commit or a failed first run; the owner's wait was
  none at `qas` and under 5 minutes at `main`. The pull request into `main` ran the full set,
  not a confirmation: it took in a change of `scripts/ci_select.py` against its base. On each
  run with a marker the comparison found the VTherm Dashboard SDK and the dashboard's zip
  newer upstream than their pins, and the SDK's early warning ran and passed. Not seen, as
  nothing brought them about: a job cut by its time limit, a later attempt of a run, a run
  from a fork. The week's job-minutes cannot be read in a day; the cost per run is above.
- ✅ **W37.7** Under W37-Q5 (a), the deploy records what it put on the test Home Assistant (main
  session: the coder's guard refuses `scripts/deploy_test.sh`, and that stays, as the script
  reaches the test Home Assistant; its tests by the test writer; the code critic reviews it as any
  code): the commit, its tree, and whether the deployed paths had uncommitted changes, printed and
  kept beside the instance (fact 14). Its dry run shows the record. Undo: revert.
  Done 2026-12-20 (O16: not waited for). The script asks git about its own checkout only and
  prints one line — the commit, its tree and the number of files in the deployed paths that are
  not as the commit has them, each file counted, ignored ones too, without what the stream
  leaves out —, lists those files on standard error, and a real deploy keeps the record beside
  the instance as `deployed.txt`. No answer from git is recorded as `unknown`, never as a
  commit, and the deploy goes on. The earlier record goes as the first file is replaced and the
  new one is written once all are in place, so a deploy broken off in between leaves none.
  The tests, written from the specification, and the reviews found four faults in the first
  code, each fixed before the pull request: an ignored folder counted once, whatever it held; a
  folder whose name only ends in `__pycache__` left out of the count; a staged rename to a
  left-out name recorded as no change, though a committed file was gone from the stream; and —
  there before this step — a failed making of the fresh `.incoming` directory not stopping the
  deploy, which would have put an earlier deploy's left-over files in place. The first record
  is written by the next deploy the owner starts.
- ✅ 🔒 **Stop**: once both rulesets require `Tests – full set` — read by the main session with `gh
  api` and compared byte for byte with the job's name, `integration_id` 15368 ("The required
  check") — the owner grants the `workflow` scope for W37.8's push, taking it back at once.
  Passed 2026-12-20 (O16): the rulesets as read at W37.6, the scope granted.
- ✅ **W37.8** The second workflow push (main session; the workflow tests by the test writer): the two
  per-version jobs renamed to names no ruleset requires (proposed `Parts and floors – supported
  Home Assistant version` and `Parts and floors – oldest supported Home Assistant version`), their
  floors, their artifact pattern and their three cases unchanged, `Tests – full set` still needing
  both (W37-Q8 (b), step (iii)); the old names gone from `CONTRIBUTING.md`. Its own run is the full
  set. Undo: a revert under a new grant; `Tests – full set` keeps reporting, so the rulesets need
  no change.
  Done 2026-12-20, ahead of W37.7 (O16: the grant came at once, so this push went first). The
  two jobs carry the proposed names, through their matrix labels; nothing else of the workflow
  changes but the comments that said the rulesets "are to" require the one check. The code
  critic read the change before the push: no finding on the workflow. The workflow tests pin
  the new names byte for byte and the old ones' absence from every workflow file, say that the
  rulesets require the full set alone and no per-version job (a test of this was missing: the
  old one passed for any job that always runs); tried by the test writer against wrong states
  of the workflow and the rulesets, each caught. A test that read `CONTRIBUTING.md` for the
  names was taken out again: the selection's drift guard refused it in the pull request's first
  full run, as that document is one no test reads (W37-Q4) — its names are checked as a
  document's, by reading.
- ✅ 🔒 **Stop** (O2: the local tests after GitHub): after a week of W37.6, the owner picks the local
  rule (W37-Q8, still open).
  Passed 2026-12-20 (O16, O17): the week was not waited for, and the owner picked (a).
- ✅ **W37.9** The local rule as picked (main session for `CLAUDE.md`, docs writer for
  `CONTRIBUTING.md`).
  Done 2026-12-20. `CLAUDE.md`'s "Local tests: only what the change touches" replaces "Tests
  sized to the change" and the line that ran the whole Python suite before a commit: the
  linters and the types, the core tests, the test files the change touches and those that
  import a changed module, and each changed module read against its floor — never the whole
  suite, which the pull request runs once. Its three commands were tried here (the core tests
  with the measure in 28 s). `CONTRIBUTING.md`'s "Before a pull request" says the same to a
  contributor. One line came from W37.8's own slip: code made to read a new file of the
  repository runs the selection's drift guard too. The docs critic read both statements; its
  findings — how the floor's report is read, the page's build, the two statements differing —
  are taken in. Its second reading found the old rule left in the technical guide's "Running
  the checks", in English and Polish, which still ran the whole suite: brought in line; and
  "documents only: no test" now excepts a document a test reads.

## For the owner

The owner answered W37-Q1 … W37-Q8 on 2026-12-20 (O12, O13); the options stay as they were
offered. The third review raised two more, W37-Q9 and W37-Q10 (at the end), answered at the stop
before W37.4 (O14).

### W37-Q1 ✅ A lighter set for manual runs on a work branch

- (a) **No, not now.** By hand: the touched area's checks locally (today's "Tests sized to the
  change"); on GitHub the full set, about 6–7 min.
- (b) Build the first version's `dev` set: 94 % of the tests in 55 % of the time, about 4 min,
  with its floor, path table, the missing `config_flow` test and a collection guard (fourth pass).

Nothing gates on (b) any more, and it is the largest part to build and keep. **Recommended and
decided: (a)** (the owner, 2026-12-20); (b) stays under "Possible later steps".

### W37-Q2 ✅ The confirmation: its age, and the pushes

- Age: **7 days** (A3, the cautious one) or 14 (saves a full run where a test on Home Assistant
  holds `qas` over a week).
- (a) **The pushes to `qas` and `main` only confirm**; a push to `qas` with no marker and only
  documents no test reads since `before` runs nothing — the release's pull request then checks.
- (b) As (a), but a push to `qas` with no marker always runs the full set: each documents-only merge
  costs a full run, about 20 a week, roughly 800 job-minutes (estimate: about a third of last
  week's pull requests into `dev` ran no test).
- (c) The pushes always run the full set, "the last word" (today).

Under all three nothing reaches `main` without the full set on its exact tree; today's repeats
found no regression of the plugin (fact 6). Recommended: (a) with 7 days. **Decided** (the owner,
2026-12-20): "only if the dependencies did not get an update" — beyond the options. As the main
session reads it (D8): (a) with 7 days, and a job confirms only where it installed the same
packages as the run that tested this code; else it tests ("The dependencies had no update",
above). A watched dependency's release other than its pin does not count (W37-Q9 (a)).

### W37-Q3 ✅ The early warnings

- (a) **Where upstream differs from the pin**: on pull requests into `main` and by hand; every one
  weekly.
- (b) As (a), and on every pull request into `qas` where upstream differs: earlier notice, but
  until the new release is pinned every change shows a red (not required) check.
- (c) As today: every pull request into `qas` and `main`, whatever upstream did.

With the pins at the newest, (c) repeats the pinned run (fact 6). **Recommended and decided: (a)**
(the owner, 2026-12-20); with W37-Q2's answer, a run that accepted a marker runs them too where
upstream differs.

### W37-Q4 ✅ Documents that tests read

- (a) **The list turned round**: only documents no test reads run no test — `docs/*/development/**`,
  `docs/*/testing/**`, `docs/*/technical/**`, `docs/images/**`, `docs/*/README.md`, the READMEs,
  `CLAUDE.md`, `CONTRIBUTING.md`, `devenv/README.md` (fact 10); every other document —
  `CHANGELOG.md`, `LICENSE`, the user guides, the specification, any new one — runs the full set,
  so its break shows in its own pull request. It changes W36-Q3 (b): the bookkeeping after a
  release waits for the full set, about 7 minutes.
- (b) As today: no document runs a test; such a break shows at the release's pull request.

Under both nothing reaches `main` untested. **Recommended and decided: (a)** (the owner,
2026-12-20), with its change to W36-Q3 (b) for the changelog.

### W37-Q5 ✅ What D4's check covers, and how it is made

O10 asks at `main` that "the code has not changed since the tests and that we have the same
version". "The same version" is read here as the same commit and tree: the manifest says `0.0.0`
until a tag (fact 14), so before the release there is no version number to compare — the owner
confirms or corrects that reading.

- (a) **Both kinds of test.** The workflow confirms the automatic tests (the marker). For the
  tests on Home Assistant, the pull request's description names the `qas` commit the test Home
  Assistant ran, and Claude compares its tree with the tree going to `main` — the same, or the
  list of what came after. So that this rests on a record, not on memory, the deploy records what
  it put there — commit, tree, uncommitted changes — as today it records nothing (fact 14): W37.7,
  one small step after the switch.
- (b) The description only, from the test report, as today (`unreleased.md` l.17, l.25-26).

**Recommended and decided: (a)** (the owner, 2026-12-20): a deploy from a working tree with
uncommitted changes is otherwise invisible. The owner accepts the reading "the same version" = the
same commit and tree; W37.7 stays.

### W37-Q6 ✅ Between a test on Home Assistant and the release

Under each option the pull request into `main` lists what was merged into `qas` after the state the
test Home Assistant ran, and what it needs repeated there (today's "J4 impact" rule).

- (a) **A candidate rule**: from the owner's word that starts a test on a `qas` state until that
  state's merge into `main` (or the owner drops the candidate), only fixes for that candidate merge
  into `qas`. The list is then the candidate's own fixes. It holds `qas` — and so all other finished
  work — for that whole time, not only while a test runs. Claude's reports say `qas` is held.
- (b) No rule — today's practice, with other finished work let in as well; the owner decides from
  the list.
- (c) As (b), and where `qas` moved on, a temporary release branch cut at the tested commit goes to
  `main` instead, the rest following.

What the research says (sixth pass): the code that went to `main` had entered `qas` 2–57 minutes
before (last 12), so in most releases it came after the state the test Home Assistant had run;
which, and what was repeated, was not measured. Recommended: (a), the cautious one.

**Decided** (the owner, 2026-12-20): "what goes in is what we define as the next version" and "It
is I who define what goes in; we make no hard blocks" — beyond the options. As the main session
reads it (D10): `qas` is the next version in the making, and the owner defines what goes into it.
There is no hard block: no check in CI, no ruleset, no list that is enforced, no hold on `qas`.
What stays is a working rule, no more: Claude merges a finished change into `qas` when it belongs
to what the owner has said goes into the next version — by default the work the owner asked for
now; work the owner has put off to a later version waits on its branch; where Claude does not
know, it asks the owner rather than guess. The owner's word is recorded where it is today,
`plan-0.3.md` "Releases after 0.2.5" (fact 16) — a record, not a gate; a pull request still names
no release. The pull request into `main` still lists what was merged after the state the test Home
Assistant ran and what it needs repeated there (W37-Q5 (a)).

### W37-Q7 ✅ Retiring `dev`

- (a) Locked for two weeks, then deleted: its ruleset with the `update` rule and no bypass actor,
  so nobody can move it (fact 3's text) — the way back stays open.
- (b) **Deleted at once**: simpler; going back means making it again from `qas`.

Recommended: (a). **Decided: (b)** (the owner, 2026-12-20): the owner deletes `dev` with its
ruleset at the switch (W37.6); going back means the owner making it again from `qas`. The weekly
schedule is unaffected: it runs on `main`.

### W37-Q8 ✅ The required checks' names; the local rule

- Names: (a) keep both — on a confirmed run both name the run that tested the code; nothing for
  the owner to change; (b) **rename them** — three steps so no merge is blocked, a second workflow
  push and grant. Recommended: (a). **Decided: (b)** (the owner, 2026-12-20): one check,
  `Tests – full set`, as proposed in "The required check" — the name confirmed by the owner at
  the stop before W37.4 (O14: "3: ok").
- The local rule (after its stop, O2): (a) **ruff, format, mypy, the core
  tests, the changed test files and those importing a changed module, with those modules'
  coverage against their floors** (a subset's coverage is never above the whole run's: reaching
  the floor is enough; falling short means running more); never the full suite locally; (b) as today; (c) only ruff, format, mypy and
  the core tests. (b) repeats GitHub; (c) sends every slip there (16 of 28 failed pull requests
  failed on the floor, the oldest version or the committed page). **Recommended: (a).**
  **Decided: (a)** (the owner, 2026-12-20, O17).

### W37-Q9 ✅ A newer release upstream: does the full set run again?

D8's first check — the packages each job installs — is built. Its second, as first written ("a
release of VT, SmartPI, `vtherm_api` or the dashboard SDK other than the pin → nothing is
confirmed"), would never confirm today: the SDK is pinned at 0.3.1 while 0.4.0 is out, and "Always
the newest" covers VT, SmartPI and `vtherm_api` only (fact 20). Running the full set again because
upstream moved does not test the newer release: the full set installs the pins, so it repeats the
same test.

What tests the newer release is its early warning, and that is less than the full set
(`tests.yml` l.334-481): the newest `vtherm_api` (l.336-371) and the newest VT and SmartPI
(l.410-481) run types and the tests in five parts on the supported Home Assistant version only —
no Ruff, no coverage, no floors, not the oldest version; the newest SDK (l.376-404) runs the
page's tests and build only, without the browser tests and without comparing the committed page.
The newer release is tested in full only in the pull request that moves its pin, which "Always the
newest" asks for VT, SmartPI and `vtherm_api` — and nothing asks for the SDK and the zip.

- (a) **A newer release upstream runs the early warnings that differ** — they test it, in part —
  and does not make the pinned tests run again. The full set runs again only where what it
  installs changed: the code, or the list of packages (D8's first check).
- (b) As first written, after the dashboard SDK and the dashboard's zip are moved to the newest and
  added to "Always the newest" (a work item of its own, before W37.4). Between an upstream release
  and the pins' move, every event on the way to `main` runs the full set — about 45 job-minutes
  and 7 minutes of waiting each — plus the early warnings, about 37 job-minutes each (estimate
  from fact 6).
- (c) As (b), but for VT, SmartPI and `vtherm_api` only — the three "Always the newest" covers —
  with no work on the dashboard SDK first. The SDK's and the zip's releases then run their early
  warning only, as under (a).

Under (b) and (c), `upstream_differs` would live in `select`: the comparison then runs in the
selection job, before the parts, and W37.4 carries a script change and its tests.

**Recommended: (a).** The rerun that (b) and (c) add installs the pins, so it tests nothing new:
it costs runner time and the owner's wait and makes the lag behind upstream visible, while the
early warnings test the newer release in part and only the pins' move tests it in full. Under (a)
the SDK and the zip keep lagging until someone moves them; (b) is the only option that changes
that, through its work item, which could also be done on its own. Until answered, W37.3 builds
(a)'s shape; (b) and (c) add one condition to W37.4 (`upstream_differs` → `marker_ok` false), and
(b) the pins' move before it.

**Decided: (a)** (the owner, 2026-12-20, O14).

### W37-Q10 ✅ Changes that ship nothing a user installs

D10 says `qas` takes what the owner defines as the next version, recorded in `plan-0.3.md` (fact
16). Changes that ship nothing a user installs — CI, tests, documents, plans; W37's own steps
among them — are not in that list.

- (a) **They go into `qas` when finished**, as they go into `dev` today.
- (b) Claude asks the owner for each.

**Recommended: (a):** they change nothing in a release's zip, and every one still passes the full
set or is a document no test reads. Either way, as the working
rule's wording and not a new decision: where Claude asks, the change waits on its branch and other
work goes on — no 🔒 stop. Refusing a pull request into `main` from anything but `qas` is D6's rule
about the route, not a gate on what a version holds.

**Decided: (a)** (the owner, 2026-12-20, O14; D12).

## The tests

None reaches control: W37 changes no code of the plugin. CI's equivalent of a control outcome,
asserted by every negative test: doubt never makes less run, and a required check never passes for
a job that did not pass.

`tests/test_ci_select.py` (W37.3, from this plan; the script imported by path, as
`tests/test_release.py` does with `release.py`):

Positive:
- A pull request into `qas` (or `dev`, or another branch) with code: no marker → `run`,
  `marker_ok` false; a marker for its tree → `run`, `marker_ok` true; only documents no test reads
  → documents only.
- A pull request into `main` from this repository's `qas`, documents no test reads included →
  `run`, with or without the marker, never documents only.
- A push to `qas`: a marker → `run`, `marker_ok` true; none and only such documents since `before`
  → documents only; none and code → `run`, `marker_ok` false. A push to `main` → `run`.
- By hand → `run`, `marker_ok` false, early warnings as the input says; the schedule → `run`,
  `marker_ok` false, and every early warning.
- `CHANGELOG.md`, `LICENSE`, `docs/pl/specification/device-template.yaml`, a new `notes.md` → not
  documents only (W37-Q4 (a)).
- Every output exactly `true` or `false`, lower case only (never `True` or `TRUE`, as GitHub
  compares strings without regard to case), exactly one of `documents_only`, `refused`, `run`
  `true` in every case of this list and the next, and `marker_ok` `true` only with `run`;
  `pick_marker` and `accept_marker` together take a marker of this repository and workflow,
  unexpired, its evidence date under 7 days old, its `run_attempt` the run's current one, each
  version's digest 64 hexadecimal characters and the `fingerprint` of its own list; of several
  passing markers for one tree `pick_marker` takes the newest by `created_at`; `evidence_date`:
  every job tested → the run's date, the page's jobs confirmed → the accepted marker's evidence
  date, so a chain of two such markers is refused 7
  days after the first one's evidence date, not the second's; `confirmed_ok` → `true` where
  `marker_ok` and the five files name the accepted marker's run and digest; `fingerprint` gives
  the same value for the same packages in another order, with blank lines and comments, with or
  without a `pip` line, and with names in another case or spelt with `_`, `-` or `.` (the same
  package); `same` → `true` only where `marker_ok` and the digests are equal; `package_changes`
  names an added, a removed and a changed package with both versions; `differs`: equal → no
  warning, newer or older → the warning; `newest_pypi` skips a pre-release and a yanked release;
  the pins found in their files, the dashboard's zip with the SDK; the script parses as Python
  3.12, imports only the standard library; the drift guard finds nothing on the real repository.

Negative (each → the full set, the warning run or a refusal; never less):
- Files: `None`; an empty list; an unknown path (`.gitignore`, `foo/bar.py`); `./` or a trailing
  space; `README.MD`; a rename from a document to code (both names count); a deleted file;
  `hacs.json`; `scripts/ci_select.py`; `.github/` in a mixture; a document no test reads beside the
  user guide.
- Event and base: an unknown event; a missing base; a push to `qas` whose `before` is missing, all
  zeros or unknown to git; base `main` with head a work branch, and with head a fork's `qas` →
  refused.
- The switch: `true`, `TRUE`, `1`, `yes` → `run`, `marker_ok` false, no marker check; unset,
  empty, `false` → the normal selection.
- The marker (each → `marker_ok` false): none; `expired`; its evidence date older than 7 days (also
  where `created_at` is recent: the second marker of a chain), in the future, missing, or of the
  wrong type (a number, a list, `null`, text that is not a date); `created_at` in the future,
  missing, or before the evidence date; a fork's `head_repository_id`; another `repository_id`;
  no `workflow_run`; another workflow's `path`; one bad and one good → only the good; its
  `run_attempt` older than the run's current one (a later re-run that failed or wrote none);
  malformed JSON; the lookup's or the download's file missing or empty (the step's API error, rate
  limit or missing token); no digest for one version; a digest of the wrong type (a number, a
  list, `null`) or not 64 hexadecimal characters; a digest that is not the `fingerprint` of its
  own list; a list with a line that is not `name==version`.
- The marker's two versions' digests swapped → each version's jobs find their digest different and
  test (the outcome: no `same=true`).
- The freeze listing (each → `fingerprint` `None`, so `same` false and the tests run): empty;
  blank lines and comments only; a line that is not `name==version` (an editable install `-e …`,
  `name @ https://…`, `name>=1`); one name twice with two versions (also as `Foo_Bar` and
  `foo-bar`); unreadable bytes.
- Several markers for one tree (`pick_marker`): a newer one whose artifact or run fails and an
  older one that passes → the older; two that pass → the newer by `created_at`, never the older;
  the newer passing `pick_marker` but its content failing `accept_marker` → no marker, never the
  older.
- The switch (`switch_on`): `FALSE`, ` false ` → off.
- `same`: `marker_ok` false with equal digests; `marker_ok` true with a digest missing on either
  side, empty, or different → `false`. The compare step's script crashing (an exception, a
  freeze that fails or prints nothing) → the step ends with `same=false` and the job tests; it
  does not fail there.
- `confirmed_ok` (each → `false`, so the per-version job fails rather than passing): `marker_ok`
  false with five good files; a file naming another run, or another version's digest; four files
  and one missing; a file empty or unreadable.
- `evidence_date`: the page's jobs confirmed with no accepted marker → no marker written.
- An upstream release other than a pin, with a good marker → that early warning runs; under (a)
  `marker_ok` stays as the marker says (W37-Q9); the comparison failed → every early warning runs.
- The early warnings: a pin not found or malformed; the newest empty, unreadable or not a version;
  PyPI's JSON with only pre-releases or only yanked releases above the pin → no newer release
  found; an unknown value of the manual run's `early_warnings` input → `always`.
- The script holds no network call: no `urllib`, `http.client` or `socket` import, no
  `uv pip compile`.
- The drift guard: a test reading `docs/en/development/x.md`, or that path built from parts.

`tests/conftest.py` (W37.1): the hook answered only where `GITHUB_ACTIONS` was `true`, and a run
without xdist (`-p no:xdist`) started without a hook error; not kept, so no such test stays. The
deploy's record (W37.7): its dry run shows the commit and tree; a tree with uncommitted changes in
the deployed paths is reported so; no git answer → the record says unknown, never a commit.

`tests/test_release.py`, the workflow tests (W37.4, W37.8):
- `Tests – full set` pinned from W37.4; the two old names present until W37.8, absent after, and
  the proposed per-version names after it. Every required job, and both per-version jobs before
  and after W37.8, carries `if: always()` (today's has it, l.227-231, but only an upload step's is
  pinned, `tests/test_release.py` l.376), as GitHub counts a skipped required job as passed; the
  selection job failed → the required job still runs and fails; it fails where the outputs are not
  exactly one `true` or `refused` is; `Tests – full set` needs `parts`, both per-version jobs, the
  page's and the browser's, and with `run` fails unless each is `success` (so it fails where
  either version's job fails); each of the ten parts, the page's and the browser's jobs has a
  job-level `if` on `run` alone; no checkout sets `ref:`.
- `needs.parts.result == 'success'` read in each of the two per-version jobs, `Tests – full set`
  and `Full set passed` (each lists `parts` in its `needs`); negative, by the per-version jobs'
  script: all five artifacts present (five `confirmed.*` files, or five coverage files) with the
  parts' result `failure` → fail.
- The floors on both versions, and the artifact pattern `coverage-*-${{ matrix.group }}` with the
  upload's name `coverage-${{ matrix.part }}-${{ matrix.group }}` (the fix of 2026-12-07), before
  and after W37.8.
- The uploaded files: the upload's `path` holds exactly `.tmp/coverage.*`,
  `.tmp/installed.*.txt` and `.tmp/confirmed.*` with `if-no-files-found: error`; the compare step
  writes `.tmp/installed.<group>-<part>.txt` or `.tmp/confirmed.<group>-<part>`, neither matching
  `.tmp/coverage.*`; the per-version jobs download `coverage-*-${{ matrix.group }}` and `Full set
  passed` downloads `coverage-*`; the check "Coverage not from this version's parts" rejects an
  `installed.*` or `confirmed.*` file of another version or part.
- The parts: after the test environment's action, one step runs `uv pip freeze --system` and
  `scripts/ci_select.py`, ending with `same=false` on any error, and every later step but the
  upload and the `hacs.json` check carries `if:` with `steps.<id>.outputs.same != 'true'`
  (combined with today's `matrix.part == 'core'` where it has one), so a step skips only where the
  output is `true` and a missing or empty output runs it; the page's and the browser's steps, but
  the one that writes the summary, likewise on `needs.<selection>.outputs.marker_ok != 'true'`; no
  test, lint, type, build or browser step of the three job kinds without it. The marker's digests
  and lists reach the step through `env:`, never written into its `run:`.
- The per-version jobs' cases, by their script: the parts', page's or browser's result not
  `success` → fail in every case; all five parts tested → the floors; all five confirmed → pass
  only with `marker_ok` and each file naming the accepted marker's run and digest, naming the run;
  mixed → fail with "re-run all jobs".
- `Full set passed` only where all ten Python jobs tested and passed (`needs.parts.result ==
  'success'`, ten `installed.*` files, no `confirmed.*` file), every other job it needs succeeded
  and each version's five digests agree, waiting for neither the early warnings nor Validate; none
  where any `confirmed.*` file came in; `full-set-<tree>`, 7 days, `overwrite: true`; the marker
  carries each version's digest and list, the evidence date, and no constraints file.
- No `uv pip compile` anywhere in the workflow; the token (`GH_TOKEN`, `github-token`) only in the
  steps that call `gh api` or `actions/download-artifact`, never in a step that runs
  `scripts/ci_select.py`; `actions/download-artifact` pinned by its commit.
- The rulesets: every `context` in `.github/rulesets/*.json` is the name of a job in `tests.yml`
  (a matrix job's names read from its `include` labels) that has `if: always()`, with
  `integration_id` 15368, compared as exact strings (the en dash included).
- The selection job has `actions: read`, `contents: read` only; no `pull_request_target` or
  `workflow_run`; no trigger or condition names a branch but `qas` and `main` (so the switch needs
  no workflow change); the early warnings on the comparison and W37-Q3's events, every one on the
  schedule (replacing l.390-419's checks); the 3.12 mypy step; `validate.yml` unchanged.

## J4

None. W37 changes no code of the plugin and no file of the runner (`devenv/j4/`); the test Home
Assistant takes `qas` before and after. What covers it instead: the tests above, each pull
request's run, W37.5's hand check of every confirmation, and Claude's first merge into `qas`
(W37.6). Each pull request's "J4 impact" says so.

## The numbers, honestly

Estimates from the research, measured at W37.5 and after W37.6:

- A finished change waits for the full set as today, about 6–7 minutes (the worker trial did not
  pay, W37.1); no promise of 4 minutes (W37-Q1).
- The owner's wait at a release falls from two rounds of about 10–15 minutes (`dev`→`qas` and
  `qas`→`main` with their early warnings; the main session's figure, not measured here) to about
  1–1.5 minutes where a marker under 7 days exists and each job installed the same packages —
  otherwise those Python jobs test, about 7 minutes. A confirmation costs about 9 job-minutes —
  twelve short jobs, each installing its environment, instead of today's one small job — against
  about 45 for the full set (estimates).
- How often it falls back (fact 17): a confirmation within the hour finds the same packages about
  97 times in 100, after two days about 3 in 10. Three cases on the way from `qas` to `main`:
  - **Packages unchanged**: the push to `qas`, the pull request into `main` and the push to `main`
    each confirm — twelve short jobs, about 9 job-minutes, and the owner waits about 1–1.5
    minutes at the pull request into `main`.
  - **Packages changed before the pull request into `main`** (e.g. `qas` held two days for a test
    on Home Assistant): that pull request's Python jobs test (about 7 minutes of waiting, most of
    the full set's 45 job-minutes), its page's jobs confirm, and `Full set passed` writes a new
    marker with the old evidence date; the push to `main` confirms on it, unless the 7 days from
    the first test have run out.
  - **Packages changed between two jobs of one run** (a release in the seconds while they start):
    a version's parts end "mixed", its per-version job fails and asks for all jobs to run again;
    the re-run tests them (about 7 minutes more) and writes a marker as in the case before.
  The 7 days rarely decide anything now; they stay as the guard for what the list does not see
  (A3), counted from the first test, never renewed by a confirmation.
- A week uses at best about 30 % of today's runner time: the pull requests into `dev` (1709 of 5836
  job-minutes) moved to `qas`, plus about 9 job-minutes per confirmation and the early warnings
  where upstream changed. It leaves out the weekly full run on `main`, manual full runs, the full
  runs W37-Q4 (a) adds for the changelog and the guides, the Python jobs that test again where the
  packages moved, under W37-Q9 (b) or (c) the full runs while an upstream release is not yet
  pinned, and
  W37.1's one-off 270 job-minutes.
- About 20 fewer pull requests and approvals a week for the owner (fact 5).

## Risks

- **What the owner gives up**: GitHub no longer asks the owner's approval before code reaches
  `qas`. The owner's word still starts every test on the test Home Assistant; `main` and the tag
  stay the owner's (D4–D6); no code reaches a house before the owner's tag.
- **`qas` no longer a still copy**, and **what goes into it is the owner's word** (W37-Q6): nothing
  mechanical stops a mistaken merge into `qas`. The pull request into `main` still lists what came
  after the state the test Home Assistant ran (W37-Q5 (a)), and the owner approves it. Work for a
  later version lives longer on its branch and must take `qas` in before its own pull request.
- **The transition**: a wrong order (the ruleset changed before the trees match, a pull request
  still open into `dev`) could strand code in `dev`; W37.6 runs only at its moment. With `dev`
  deleted at once (W37-Q7 (b)), going back means the owner making it again from `qas`.
  **Claude cannot merge into `qas`** if the `update` rule stays (fact 3): the first merge shows
  it; nothing is merged around it. The rename's three steps keep a required name reporting at every
  moment; a ruleset that names a check no run reports would block every merge — so W37.8 waits for
  both rulesets, read and compared byte for byte (the en dash, `integration_id` 15368). A rename
  that dropped the floors would let a module fall below its floor unseen: W37.8 keeps the
  per-version jobs under new names, and `Tests – full set` needs both.
- **The dependency check**: it compares what each job really installed, so it misses only what the
  list does not hold (A3: Python's patch with its `pip`, the runner's image, uv, the browser's
  system libraries), bounded by the 7 days. A list that changes for no real reason costs a test
  run, never less testing. A package released in the seconds while the jobs start can leave a
  version's parts mixed: its per-version job fails and asks for all jobs to run again — a red run,
  never a pass. Not yet seen: a run whose jobs landed on two runner images (fact 17); W37.5 records
  each job's image.
- **The page's jobs confirm on the marker alone**: their npm packages are pinned with checksums in
  the tree, but Chromium's system libraries and the runner's image are not; a break there shows at
  the next full run, within 7 days, or at the weekly run.
- **`main` is not strict**: the rule "into `main` from `qas` only" is what keeps the tree the
  `qas`→`main` pull request confirmed the tree merged. The push to `main` still checks, and before
  the owner's tag Claude checks that push's run is green (release step 4).
- **A tag on an older commit of `main`**: `release.yml` l.33-37 checks only that the tag's commit
  is an ancestor of `main`, so it would pass. The owner's command tags `main`'s head, and that
  stays the guard (D5: the release flow unchanged); a check for the head is a possible later item.
- **A marker vouching for the wrong code**: named by the tree; this repository's runs only; 7 days;
  written only by a run in which all ten Python jobs tested and passed (`needs.parts.result`, not
  only their files, as artifacts outlive an attempt), its age counted from its oldest test
  evidence; any doubt runs the full set. A wrong
  "no test reads" list delays a finding to the release's pull request, never past it.
- **4 workers on 2 cores**: timing-sensitive tests may slow or flake; measured first (W37.1), and
  not kept (−11.5 %, under the 15 % set beforehand).
- **The script judges the run it is part of** (the code review of W37.4): a pull request runs its
  own copy of `scripts/ci_select.py`, which the coder may change without the owner's grant
  (W37.2), where the old "documents only" rule lived in the workflow. A pull request that changes
  the script therefore always runs the full set — its own tests among them — by a rule in the
  workflow's shell. That covers a mistake in what the script decides; it does not cover a copy
  broken on purpose to print a pass, no more than the workflow guards against a pull request that
  rewrites the workflow or a test: there the review, the main session's own run of
  `tests/test_ci_select.py` before the pull request, and a look at every job of the run before
  the merge — not only at the required checks — are the guard. Using the base branch's copy to
  judge a pull request was considered and left out: a change to the script's command line
  together with the workflow could then never pass.
- **A new attempt of a run makes its marker void** (by design: a later attempt that fails must
  not leave a pass behind). So "Re-run failed jobs" to try a failed early warning again costs
  the next stage a full run; it is tried again with a new run by hand (`CLAUDE.md`).
- **HACS offers the default branch** (`CONTRIBUTING.md` l.50-52), and `main` may be ahead of the
  newest release (D6), as before a release already (`docs/en/development/plan.md` l.122); each of
  its states passed the full set and the owner's approval.

## Docs to change

- `CLAUDE.md` (main session): "Where to continue" names this plan, holding nothing up. W37.4: the
  early warnings (l.230-235: the schedule runs on `main`, on the code ready for a release; where
  upstream differs; the hand run) and release step 3 (the workflow confirms; no hand comparison of
  trees). W37.6: the Git rule (l.196-208: work branch → `qas` → `main`, branches from `qas`, Claude
  merges into `qas` only once the whole run has finished, `Full set passed` included, pushes to
  neither `qas` nor `main`); the release steps — step 2 "`dev` → `qas`" goes, step 3 becomes D4's
  check as W37-Q5 says, step 7's bookkeeping into `qas`; W37-Q6's working rule (the next version
  as the owner defines it, recorded in `plan-0.3.md`; ask where unsure, the change waiting on its
  branch while other work goes on) with W37-Q10's answer; "Tests sized to the
  change" (l.370-377) says where the full set runs. W37.9: the local rule.
- `CONTRIBUTING.md` (English only, docs writer): "Checks" (l.55-89) at W37.4 (the new check beside
  the old two; each job's packages compared with the marker's) and W37.8 (the old two renamed, no
  longer required); "Branches" (l.6-22, l.44,
  l.53) and l.85-89 at W37.6 (strict `qas`, Claude's merges, contributors into `qas`, `main` from
  `qas` only); "Before a pull request" (l.91-101) at W37.9.
- `README.md`, `README.pl.md` (W37.6): the badge and links to `qas`; "`main` holds the code ready
  for a release; the code under development is on `qas`" (D6); pull requests against `qas`.
- `docs/en/development/plan.md`, `docs/pl/development/plan.md`: the bookkeeping in `qas` (l.98 /
  l.99, l.258 / l.262); "Test environment", a paragraph on the stages; "Release plans", this plan's
  line. `docs/en/testing/reports/README.md` and its Polish twin: l.10, and under "Automated tests"
  a report names the full set's run its code passed.
- `docs/en/testing/test-environment.md` and its Polish twin (W37.7, under W37-Q5 (a)): the deploy's
  record. `.github/rulesets/qas.json`, `main.json` (the required name) and `dev.json` (removed), all
  at W37.6; the comments of `tests.yml`,
  `.github/actions/test-env/action.yml` and `pyproject.toml` l.38-39 (W37.4).
- `CHANGELOG.md`: nothing — W37 changes nothing a user installs or sees. The memory,
  `CLAUDE.local.md`, the agents' definitions and the J4 prompt: the main session's.

## Out of scope

- **Pre-release tags made on `qas`** (the main session's idea; the owner chose `main` first, then
  the release — D5) and **`main` moving only together with a release** (the main session's idea;
  O11 rules it out — D6).
- **A hotfix branch from `main`**; **any change to what the plugin does**, to `release.yml` or to
  Validate.
- **Possible later steps, not planned**: the lighter set for work branches (fourth pass: the `dev`
  set, its floor, the missing test of `config_flow.py` l.3603-3607 that only `test_acceptance.py`
  l.1596 reaches, the collection guard); a look-back across documents (a wrong list could then let
  a change reach `main` untested; without it, none can); asyncio debug mode off and parts dealt by
  duration (second pass); the device files' parse kept between tests, a cached environment, marks
  for the slow ordinary tests.
