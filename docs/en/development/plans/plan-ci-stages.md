# Plan W37 — The tests arranged by stage on GitHub

Status: planned 2026-12-19, revised 2026-12-20 after its review; waiting for the owner's
approval (🔒) and the answers to W37-Q1 … W37-Q9. Built only at the owner's word, through the flow
of `CLAUDE.md` ("Building a step with subagents"), each step its own pull request into `dev`. It
holds nothing up. Nothing here touches control: no code of the plugin changes, only where and when
its tests run. History once built: only the ✅ of a finished step is added.

What W37 saves, plainly (estimates from the research, measured at each step): a pull request into
`dev` waits about 4 minutes instead of 6–7 (about 3 if the 4-worker trial pays); one that touches
the page waits for the browser run, about 4 minutes too. The way from `dev` to a release runs the
whole test set once instead of four times — once more where a document changed after the full run
on `dev`. A week uses between a third and two fifths of today's runner time, depending on how
often the full set runs on `dev` (W37-Q5; more under its option (b)): a full set is about 45
job-minutes, a `dev`-set run about 18. What stays: nothing reaches the test Home Assistant (`qas`)
or a release (`main`) without every test passing on both Home Assistant versions. What changes:
a few failures show at the full run on `dev`, not in the pull request that caused them.

## Where this comes from

- The owner's words below.
- The analysis: `research/2026-12-19-ci-analysis/README.md` (four passes on the same day; a later
  pass corrects an earlier one) with `inventory.tsv` beside it — every test file with its group,
  its tests, its time and its purpose. This plan follows its fourth pass and corrects it where
  noted ("Facts", 11–13).

## The owner's words (2026-12-19, translated from Polish)

- **O1** "The test set on GitHub needs analysing: there are rather many of them and they take
  long."
- **O2** "Local tests should be separated from GitHub's, so the same thing is not tested twice."
  / "The problem with tests I have mainly on GitHub." / "The local ones are to be done too, but
  after GitHub."
- **O3** "Propose how to arrange the tests optimally so that already DEV gives some idea of the
  code's state."
- **O4** "I don't know whether extensive dev tests make sense, since QAS in fact becomes the fully
  tested version (qas is the source of the version for the Home Assistant used for tests)." — a
  doubt, not a decision.
- **O5** "Propose a better scope of dev tests: I would say the test of code coverage should rather
  happen on dev, not on qas." — a leaning; the plan follows it.
- **O6** "Check all the tests, to arrange them properly." (done: `inventory.tsv`) / "Prepare the
  plan of changes."

Everything else in this plan is a proposal; the decisions are the owner's answers to the questions
below.

## Facts

Verified (2026-12-19; file:line on `dev` 41cc3aae unless a URL or a research file):

1. **What runs today** (`.github/workflows/tests.yml`): triggers — a push to `qas` or `main`,
   every pull request, Mondays 04:00 UTC, by hand (l.34-40). A pull request whose files are all
   documents (`^(docs/.*|LICENSE|[^/]*\.md|[^.][^/]*/.*\.md)$`, nothing under `.github/`) runs no
   test (l.55-81). Otherwise, per Home Assistant version, a core job (ruff, format, mypy, the core
   tests; the oldest's checks its version against `hacs.json`, l.107-115) and four parts with
   coverage (l.86-150); the page and the page in a browser (l.154-222); then the two required jobs:
   every part passed, every module at its floor — 95 %, `config_flow.py` 100 % (l.227-332). The
   early warnings (newest `vtherm_api`; newest VT and SmartPI; newest dashboard SDK) run on the
   schedule, by hand, and on pull requests into `qas` and `main` (l.334-481). The header calls the
   pushes to `qas` and `main` "the last word" before a real Home Assistant and a release (l.16-18).
2. **Validate** (`.github/workflows/validate.yml`): hassfest and the HACS check on every pull
   request, the pushes to `qas` and `main`, Mondays 03:00 UTC and by hand; not required.
3. **The required checks** (`.github/rulesets/dev.json` l.44-60, `qas.json`, `main.json`): "Tests
   – supported Home Assistant version" and "Tests – oldest supported Home Assistant version"; `dev`
   requires the branch up to date. Changing a ruleset is the owner's action on GitHub.
4. **The parts** (`tests/conftest.py` l.29-45, `tests/parts.py` l.27-34): `--part K/N` keeps
   every N-th collected test from the K-th; `tests/test_parts.py` pins that they are disjoint and
   even.
5. **Workers** (pytest-xdist 3.8.0, `xdist/plugin.py` l.15-53, l.304-316, `newhooks.py` l.102):
   `-n auto` asks the hook `pytest_xdist_auto_num_workers`, else counts physical cores
   (`-n logical`: logical ones). GitHub's runner has 4 CPUs and 16 GB (docs.github.com); every
   part's log says 2 workers; `pyproject.toml` l.39's "on 4 workers" is wrong today.
6. **Settings that stay**: `--dist worksteal`, a 300 s limit per test (`pyproject.toml` l.42-43),
   each part listing its 20 slowest tests (`tests.yml` l.132).
7. **GitHub** (docs.github.com, "Events that trigger workflows", REST "Artifacts", "Workflow runs",
   "Actions limits"): a pull request run tests GitHub's merge into the base (`refs/pull/N/merge`);
   a push run the pushed commit; a schedule the default branch's newest commit; a fork's pull
   request gets a read-only token. "List artifacts for a repository" takes a `name` filter and
   returns `expired`, `created_at` and `workflow_run` (`id`, `repository_id`,
   `head_repository_id` …); a workflow run returns its `path`. Concurrent jobs: 20 on GitHub Free.
8. **The schedule runs on `main`'s code**: scheduled runs on 2026-11-30, 12-07 and 12-14
   (`research/2026-12-19-ci-analysis/runs-all.tsv`). `CLAUDE.md` l.230-233 says the early warnings
   do not run on their weekly schedule, GitHub running a schedule only from `main`. Since the first
   release `main` holds the workflow, so the schedule runs there — on `main`'s code, not `dev`'s.
   The run Claude starts by hand on `dev` keeps its purpose.
9. **The numbers** (research): a pull request into `dev` runs 11 test jobs + 2 Validate jobs,
   median 6.0 min in the week to 2026-12-19; 5836 job-minutes that week, 67 % on the way to a
   release (pull request `dev`→`qas` 1976, push `qas` 898, pull request `qas`→`main` 745, push
   `main` 298), 22 % early warnings. Every merge into `qas` (74) and `main` (24) since 2026-10-07
   carries exactly the merged branch's tree; the repeats found flaky tests and upstream changes, no
   regression of the plugin. Since 2026-12-16 the pins are the newest releases, so the early
   warnings repeat the pinned run (633 job-minutes in 17 runs).
10. **The groups** (`inventory.tsv`, 223 files, 12 378 tests): 1 core, 2 settings, texts and
    conventions, 3 tools, the deploy script, the parts and the J4 runner's pure checks, 4 the
    plugin in Home Assistant — together 94 % of the tests in 55 % of the time; 5 the J4 scenarios
    in-process (`tests/integration/test_j4_*.py`, 17 files, 19.8 % of the time), 6 the simulator
    (`tests/sim/`, 12 files, 6.1 %), 7 the acceptance scenarios (`test_acceptance.py`, 19.0 %).
    Groups 1–4 alone reach 99.11 % coverage, every module at its floor but `config_flow.py`
    (99.95 % against 100 %).
11. **The one line only groups 5–7 reach**: `config_flow.py` l.3603-3607, in `control_error`: a
    water write path picked on an entry made before the connection question, the interface's
    answers incomplete → `{"base": "connection_not_answered"}`. Only `test_acceptance.py` l.1596
    reaches it; `tests/integration/test_config_flow.py` calls `control_error` directly elsewhere
    (l.2602, l.4790-4795, l.6389).
12. **The simulator and `devenv/` are shared** (correction to the research's "`sim/` → group 6"):
    `test_acceptance.py` l.23-25 imports `boiler_sim` from `sim/`, and so do most `test_j4_*.py`,
    all of `tests/sim/` and group-4 files (`test_boiler_sim*.py`, `test_carry_*`, `test_harness.py`,
    `test_setup.py`, `test_stuck_draw.py`). `tests/sim/test_control_loop.py` l.725-742 loads
    `devenv/j4/options.py` and `devenv/config/configuration.yaml`; `tests/sim/test_tank.py` l.5
    names `devenv/j4/tank.py`; `test_acceptance.py` names no `devenv` path.
13. **Tests that read documents** (a correction the research did not make): the user guide
    (`tests/test_settings_texts.py` l.89; `tests/integration/test_guide_hot_water.py` l.40-41 and
    `test_guide_hot_water_routes.py` l.48-49 run its YAML automations in Home Assistant),
    `CHANGELOG.md` (`tests/test_release.py` l.2014), `LICENSE` (l.241-243, the integration's copy),
    `docs/*/specification/device-connections.md` (`tests/test_device_templates.py` l.1525) and
    `docs/*/specification/device-template.yaml` (`tests/test_device_template_example.py` l.26) —
    all in groups 2 and 4; today a change to them alone runs no test (fact 1). A grep of `tests/`,
    `frontend/`, `scripts/`, `devenv/j4/` and `sim/` finds no read of the path table's first row.
14. **Tests of the workflows** (`tests/test_release.py` l.295-500, l.2112-2114, l.2394) pin the
    jobs, parts, required names, coverage, early warnings, concurrency, pinned actions, and that
    `scripts/release.py` parses as Python 3.12 — the runner's own Python, before `setup-python`.
15. **Who may write what** (`.claude/agents/hooks/sb_guard.py` l.26-37, on this machine, outside
    git): the coder `custom_components/`, `sim/`, `frontend/src/`, `tools/`, and of the rest only
    `scripts/release.py` and `hacs.json` (W36.0, `plan-0.2.6-w36.md` l.182, whose "to `scripts/`"
    is broader than the guard); the test writer `tests/`; the docs writer `docs/`,
    `CONTRIBUTING.md`; `.github/`, `pyproject.toml`, `CLAUDE.md` the main session. A push that
    changes `.github/workflows/` needs the owner's `workflow` scope for that push.
16. **Imports across the sets**: full-only files import helpers from `dev`-set test files
    (`test_websocket`, `test_control`, `test_history_copy`, `test_dashboard`, `tests/test_j4_q5.py`;
    e.g. `test_j4_page.py` l.27-30, `test_j4_history.py` l.24-26, `test_acceptance.py` l.2547);
    `dev`-set files import `test_acceptance.py`'s rig (`test_stuck_draw.py` l.23-24,
    `test_carry_*`). mypy checks only the plugin's package (`pyproject.toml` l.79-81).

Assumed:

- **A1** A `tests/conftest.py` hook for `pytest_xdist_auto_num_workers` is loaded before xdist
  asks it, for both of CI's commands: `tests/conftest.py` is an initial conftest of both. W37.1's
  log line with the worker count shows it.
- **A2** 4 workers on the 2 physical cores make a part 25–35 % faster (research: expected from
  SMT, not measured); memory is no limit (16 GB).
- **A3** GitHub's merge of an up-to-date pull request into `dev` gives the tree its run tested
  (fact 9). **A4** A job with `actions: read` may list artifacts and read runs (first run shows).
- **A5** Unpinned packages below the pinned ones may resolve differently from week to week
  (`.github/actions/test-env/action.yml` l.32-42); so a "passed" older than a week says less.
- **A6** The repository's plan allows 20 concurrent jobs (GitHub Free); a full set of about 27
  jobs, plus 11 early-warning jobs, queues beyond 20.
- **A7** A repository variable (`vars.…`) set by the owner reaches every run of the workflow; a
  run that cannot read it (a fork's, perhaps) behaves as if it were unset.
- **A8** pytest's `--ignore` / `--ignore-glob` stop a file's collection, not its import, so the
  `dev`-set files that import `test_acceptance.py` (fact 16) still find it; none imports a test
  function from it, so none of its tests runs in the `dev` set.
- **A9** `actions/upload-artifact` with `overwrite: true` replaces the first attempt's artifact
  when all jobs of a run are re-run (not checked).

Literature: none applies. W37 sets no value and no rule of control, and adds no option a user
sees; scope §3, principles 11–14 (`docs/en/specification/scope.md` l.75-174) are not touched.

## The new arrangement

### The sets

- **The `dev` set**: ruff, format, mypy, the core tests, and every test file **not** matching one
  of three patterns — `tests/integration/test_j4_*.py`, `tests/sim/**`,
  `tests/integration/test_acceptance.py` — on the supported Home Assistant, in four parts with
  coverage: pytest's own `--ignore` / `--ignore-glob` of the three patterns, `--part K/N` dealing
  whatever was collected, as today. Its core job also collects, without running, the full-only
  tests (`--collect-only`), so a helper name they import and no longer find fails it (fact 16).
- **The floors** (P-35) are judged on the `dev` set's coverage wherever it runs. A full run holds
  the `dev` set too and judges the floors on it alone, with the same verdict whatever else ran
  beside it (O5).
- **The full-only tests**, two units, each run by its paths as arguments, in parts of its own,
  without coverage: **the scenarios** — `tests/integration/test_j4_*.py` and `tests/sim/**`
  (groups 5 and 6); **the acceptance scenarios** — `tests/integration/test_acceptance.py`.
- **The full set**: the `dev` set and both units on both Home Assistant versions (the oldest
  without coverage), the page and the page in a browser. The early warnings run beside it where
  upstream differs from the pins and never count for it. Validate (`validate.yml`) stays exactly as
  it is: two cheap jobs on every pull request, not required, not part of the full set.

### What a pull request into `dev` runs

Always (unless only documents no test reads): the `dev` set. Each changed path may add more:

| A changed path | Adds |
|---|---|
| documents no test reads: `docs/*/development/**`, `docs/*/testing/**`, `docs/*/technical/**`, `docs/images/**`, `docs/*/README.md`, `README.md`, `README.pl.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `devenv/README.md` (fact 13) | nothing; only such files → no test |
| every other document of today's filter (fact 1): `CHANGELOG.md`, `LICENSE`, `docs/*/user-guide/**`, `docs/*/specification/**`, any new one | — (the `dev` set; W37-Q8) |
| `custom_components/vtherm_smart_boiler/**` | — (the `dev` set); W37-Q1 (b) adds the acceptance scenarios for `core/**` and `control.py` |
| `frontend/**`, `custom_components/vtherm_smart_boiler/frontend/**` | the page, the page in a browser |
| `devenv/**` (but its README) | the scenarios (fact 12) |
| `sim/**` | both units — every test that runs the simulator (fact 12) |
| a scenario file (`tests/integration/test_j4_*.py`, `tests/sim/**`) | the scenarios |
| `tests/integration/test_acceptance.py` | both units (11 of the 17 `test_j4_*.py` import from it) |
| a test file of the `dev` set | nothing more (its limit: "Risks") |
| any other file under `tests/` (conftests, `parts.py`, helpers such as `harness.py`, `carry_run_support.py`, fixtures) | the full set |
| `.github/**`, `pyproject.toml`, `hacs.json` (fact 1), `scripts/ci_select.py` | the full set |
| `scripts/**` (others), `tools/**` | — (groups 2–3 test them) |
| any path no row names | the full set |

Never on a pull request into `dev` unless the full set is selected: the oldest Home Assistant
(W37-Q2), the acceptance scenarios (W37-Q1), the early warnings.

### Every event

| Event | Runs | "Tests – supported …" reports | "Tests – oldest …" reports |
|---|---|---|---|
| pull request into `dev`, only documents no test reads | nothing | passes: "documents only" (today) | the same |
| pull request into `dev` | the `dev` set + what its paths add | the `dev` set's result, the floors, every added job | passes: "the oldest version runs in the full set, before `qas`" (W37-Q6) |
| pull request into `dev`, full set selected | the full set, then its marker | its result | its result |
| pull request `dev`→`qas`, push `qas`, pull request `qas`→`main`, push `main` | the marker check, about a minute; where it finds none, the full set and its marker | "passed in full by run <link>, <date>", or the full set's result | the same |
| pull requests into `qas` and `main` also | the early warnings that differ from the pins | — (not required) | — |
| by hand (`workflow_dispatch`) | the full set; early warnings by an input: `if-newer` (default) or `always` | its result | its result |
| schedule (on `main`, fact 8) | the full set; every early warning | its result | its result |
| a pull request into any other branch | the full set | its result | its result |

### How a later run knows this exact code passed the full set

Today "the tree is one of `dev`'s" would prove it (research, second pass); with a lighter `dev`
gate it no longer does. Two ways compared:

- **(a) A marker artifact, recommended.** A job `Full set passed` runs only in a run that itself
  ran the full set — never in one confirmed by a marker (else the 7 days would renew themselves),
  never in a documents-only or `dev`-set run — and only where both required jobs succeeded there;
  the early warnings and Validate are not part of it. It uploads `full-set-<tree>`
  (`git rev-parse HEAD^{tree}`: the tree, the commit, the run, the event, the date), kept 7 days,
  with `overwrite: true` (A9). A later run looks the name up
  (`GET /repos/{owner}/{repo}/actions/artifacts?name=full-set-<tree>`) and accepts a marker only
  where `expired` is false, `created_at` is under 7 days old and not in the future,
  `workflow_run.repository_id` and `workflow_run.head_repository_id` are both this repository's id
  (a fork's run fails it), and the run it names is this workflow (`path` =
  `.github/workflows/tests.yml`). The tree includes the workflow, the pins and every test, so an
  old marker can never vouch for a new arrangement.
- (b) The Actions API alone: a successful run of this workflow on the commit. Runs are keyed by
  commit, not by tree, and a run's "success" says neither whether the full set ran nor whether a
  failed early warning failed it; it would need every job's name and result — brittle.

A marker vouches only for the exact tree it names. What that costs: a documents-only merge after a
full run changes `dev`'s tree, so the next `qas`-bound run finds no marker and does the full set
itself, as today. Every checkout keeps GitHub's default ref (in a pull request, the merge): the
marker's tree depends on it.

**Fail safe.** Any doubt runs the full set: no marker, an API error or an answer it cannot read, a
git error, a marker from a fork, from another workflow, expired or too old. The selection job needs
`actions: read` and `contents: read` only; the workflow keeps `contents: read`, never
`pull_request_target` or `workflow_run`. A confirmed run's summary names the run that tested it.

**The owner's switch.** A repository variable, `CI_FULL_SET_EVERYWHERE`, set by the owner on
GitHub to `true`, makes every run the full set and turns the marker check off — today's behaviour,
back without a workflow push. Unset, empty or `false` is the normal selection; any other value
counts as `true`. A run that cannot read the variable (A7) gets the normal selection — safe by its
own rules.

### The early warnings

A small job compares the newest releases with the pins: `vtherm-api` on PyPI against
`pyproject.toml`; VT's and SmartPI's newest release commits against
`.github/actions/test-env/action.yml`; the dashboard SDK on npm against
`frontend/package-lock.json`. Each early warning runs where its newest **differs** from the pin
(a release withdrawn upstream matters too), where the comparison fails, on the schedule, and by
hand with `always`. It blocks nothing, as today, and never counts for the marker.

### Workers

Each Python job runs 4 workers instead of 2 (W37.1, kept only if measured faster). The trial needs
no `workflow` scope: a hook in `tests/conftest.py`, declared `@pytest.hookimpl(optionalhook=True)`
(pytest refuses an unknown `pytest_` hook where xdist is not loaded), answers
`pytest_xdist_auto_num_workers` with `os.process_cpu_count()` where `GITHUB_ACTIONS` is `true`,
and nothing elsewhere (fact 5, A1). If kept, the first workflow push writes `-n logical` into the
commands and removes the hook: CI's settings live in the workflow.

### Where the choice lives

`scripts/ci_select.py` — beside `scripts/release.py`, in the layout's `scripts/` — a small script
whose decisions are pure functions with unit tests in `tests/test_ci_select.py`:

- the path table above (path → what it adds), its only list;
- `select(event, base, files, switch)` → plain yes/no outputs: the `dev` set, the scenarios, the
  acceptance scenarios, the oldest version, the page, confirmed-by-marker, documents-only, each
  early warning; `files` is `None` where the diff could not be read;
- `accept_marker(artifact, run, repository_id, now)`;
- `differs(pins, newest)` and `pins_from(pyproject, action, lock)` for the early warnings.

Its thin `main` does the git and HTTP calls and prints the outputs for `$GITHUB_OUTPUT`, each
exactly `true` or `false`. It runs on the runner's own Python before `setup-python`, so it uses the
standard library only. `ast.parse(feature_version=(3, 12))` (fact 14) checks the syntax only — a
call that exists only from 3.13 would pass it and fail on the runner — so the lint step also runs
`mypy --python-version 3.12 scripts/ci_select.py`. The selection job runs on every run.

Each group of jobs is fixed in the workflow with a job-level `if` on those outputs. Each required
job checks its groups — the supported one the `dev` set, the two units and the page; the oldest
one the oldest version's jobs — group by group: selected → its result must be `success`; not
selected → it must be `skipped`; the selection job not `success`, or an output that is not
exactly `true` or `false` → the check fails, as the documentation gate does today (l.248-251).

### Guards against drift (beside the two above)

- **No list of tests to keep**: the three patterns are the only list. The workflow tests check on
  the real repository that the `dev` set's ignored patterns are exactly the units' paths and the
  patterns of `scripts/ci_select.py`'s table, that each matches at least one file (a rename that
  empties one fails loudly), and that the two together are every test file, none twice.
- **No document read unnoticed**: a test scans `tests/` for a path into a place of the table's
  first row (also built from parts: `"docs"`, `"development"` …). Heuristic — a path built another
  way escapes it — and not what safety rests on: a marker vouches only for its exact tree, so a
  wrong list at worst lets a break wait for the full set before `qas`.

## Steps

Each small enough for one agent; each leaves the two required checks reporting on every run, and
says what is measured after it and how it is undone. The main session reads the measures with
`gh`: the median wall time of a pull request into `dev`, the week's job-minutes by kind (as
fact 9), and at which stage each failure showed.

- **W37.0** The missing test (test writer, before the floors move), in
  `tests/integration/test_config_flow.py` through the options flow where its fixtures allow, else
  by `control_error` directly: an entry made before the connection question, a water write path
  picked, the interface's answers incomplete → `connection_not_answered`, the entry's options
  unchanged. Negatives: the connection answered → `interface_not_answered`; the interface answered
  → no error from this rule; no options known → never `connection_not_answered`. Undo: none needed.
- **W37.1** The 4-worker trial (test writer: the hook in `tests/conftest.py`, declared
  `optionalhook`, with its tests). No workflow change. Measure: at least 6 runs with 4 workers —
  the pull request's run and 5 re-runs of it, about 270 job-minutes once — against the 2-worker
  runs of the same week; kept where the median of the parts' test-step times falls by 15 % or more
  with no new failure and no test near its 300 s limit; where the result is unclear, not kept.
  Undo: revert the pull request.
- **W37.2** The coder's guard (main session, as W36.0): `scripts/ci_select.py` added to the coder's
  paths in `.claude/agents/hooks/sb_guard.py` (on this machine, outside git), then
  `python3 .claude/agents/hooks/test_sb_guard.py`, and `CLAUDE.local.md`'s table brought up to
  date. Undo: the line removed.
- **W37.3** `scripts/ci_select.py` (coder; on Opus — it decides what is tested before code reaches
  a house) and `tests/test_ci_select.py` (test writer, from this plan): every function of "Where the
  choice lives" and the documents' drift guard; unused by CI yet. Undo: revert.
- 🔒 **Stop**: the owner grants the `workflow` scope for W37.4's push (and takes it back at once).
- **W37.4** First workflow push — the way to a release stops repeating; `dev` still runs
  everything (main session; test writer for the workflow tests in the same pull request):
  `tests.yml` gets a first job `What to run` (`scripts/ci_select.py`), on every run; the marker
  check on pull requests into `qas` and `main` and their pushes, else the full set; `Full set
  passed`; the required jobs' group-by-group check; the early-warning comparison and conditions;
  the `workflow_dispatch` input `early_warnings`; the switch; the 3.12 mypy step; `-n logical` if
  W37.1 kept it (the hook removed by the test writer); a new header. Pull requests into `dev` still
  run the full set; `validate.yml` and the rulesets unchanged. Beside it: `pyproject.toml`
  l.38-39's comment, `CLAUDE.md` and `CONTRIBUTING.md` (below). Measure, for a week: the way to a
  release's job-minutes (1976 + 898 + 745 + 298 today) and the time from opening `dev`→`qas` to its
  checks passing. Undo: the owner sets the switch; then a revert under a new grant.
- **W37.5** A week's measure, reported to the owner. Nothing changes.
- 🔒 **Stop**: the owner grants the `workflow` scope for W37.6's push.
- **W37.6** Second workflow push — the light `dev` gate (main session; test writer for the
  workflow tests): selection by paths; the oldest version only in the full set; the floors on the
  `dev` set alone; the `dev` set by `--ignore` / `--ignore-glob` with its collection of the
  full-only tests; the two units in parts of their own; the messages (W37-Q6). Its own run (it
  touches `.github/`: the full set) fails where a module is under its floor on the `dev` set
  alone — a test is added before it merges. `CLAUDE.md` and `CONTRIBUTING.md` beside it. Measure,
  for a week: a pull request into `dev`'s median wall time (6.0 min now) and job count (13 now),
  the failures first seen at a full run. Undo: as W37.4.
- **W37.7** The full set on `dev` as the owner answers W37-Q5 — under (a), started by Claude when a
  work item's pull request is merged: the rule in `CLAUDE.md`, its result in the report. No code.
- **W37.8** The docs (docs writer, EN and PL): below.
- 🔒 **Stop** (O2: the local tests after GitHub): after a week of W37.6, the owner decides the
  local rule (W37-Q7).
- **W37.9** The local rule (main session for `CLAUDE.md`; docs writer for `CONTRIBUTING.md`):
  locally ruff, format, mypy, the core tests, the changed test files and those that import a
  changed module, and those modules' coverage against their floors with only those files (a
  subset's coverage is never above the whole run's: reaching the floor there is enough; falling
  short means running more, not failing). Never the full suite locally. An option of
  `scripts/ci_select.py` may print that list (coder; its tests by the test writer).

W37.4 and W37.6 could be one push and one grant (W37-Q9).

## For the owner

### W37-Q1 🔒 What a pull request into `dev` runs

- (a) **As the table above**: the `dev` set always, more where the paths say. About 4 minutes
  (about 3 if the 4-worker trial pays; estimate).
- (b) As (a), plus the acceptance scenarios (`test_acceptance.py`) where `core/` or `control.py`
  changes — 44 % of the pull requests into `dev` in the last month; its longest test runs about
  100 s, so those pull requests wait 1–2 minutes longer (estimate).
- (c) Everything on the supported version (no oldest): about today's wait on the supported row.
- (d) As today — every pull request into `dev` runs everything on both versions; only the way to a
  release changes (W37-Q3).

For the house: the same in all four — nothing reaches the test Home Assistant or a release
without the full set. For the waiting: (a) the shortest, (d) the longest. `test_acceptance.py`
failed in no pull request into `dev` in the last month (research, fourth pass). **Recommended:
(a).** (b) is the cautious choice if the owner wants control changes seen in their own pull
request; (d) keeps `dev` as it is (O4's doubt).

### W37-Q2 🔒 The oldest Home Assistant

- (a) **In the full set only.**
- (b) Also its `dev` set on every pull request into `dev`: 5 more jobs side by side, so little more
  waiting but twice the jobs, nearer the 20-job limit (A6).

In a month the oldest version alone found 5 real differences, all in Home-Assistant-facing tests;
3 of them in `test_j4_setup.py`, a full-only file that (b) would not run either (research, third
pass). (b) would have caught 2 of 5 a little earlier. The house: the same.

What both lose: today both versions are held to the floors; with the floor on the `dev` set, the
oldest version runs without the coverage measure. The size of that loss: the plugin branches
nowhere on Home Assistant's version (grep for `HA_VERSION`, `__version__`, `MAJOR_VERSION`,
`AwesomeVersion`: only VT's version, `vtherm_link.py` l.507, and the entry's `MINOR_VERSION`); a
few `try: import` fallbacks (e.g. `llm.py` l.146-149, l.155-159) could take another branch there,
not checked. **Recommended: (a).**

### W37-Q3 🔒 Identical code not tested again on `qas` and `main`

- (a) **The marker check** on the pull requests into `qas` and `main` and on their pushes: about a
  minute where the full set passed on the same tree within 7 days, else the full set.
- (b) The pull requests check; the pushes to `qas` and `main` run the full set again, as "the last
  word" (today's rule).
- (c) Nothing changes on this way.

Today's repeats found flaky tests and upstream changes, never a regression of the plugin (fact 9);
the early warnings still catch upstream changes. The age limit: **7 days** (A5) or 14.
**Recommended: (a) with 7 days.** (b) costs a full run on code already tested before each update.

### W37-Q4 🔒 The early warnings only where upstream differs

- (a) **Where the newest release differs from the pin**, every one on the schedule, and by hand with
  `always`.
- (b) As today: on every pull request into `qas` and `main`, the schedule and by hand.

Since the pins are the newest (2026-12-16), they repeat the pinned run: 633 job-minutes in 17 runs
for nothing new, the dashboard SDK's 30 s job aside (fact 9). **Recommended: (a).**

### W37-Q5 🔒 Who starts the full set on `dev` (about 45 job-minutes each, estimate)

- (a) **Claude, by hand, when a work item's pull request is merged**, and at a session's start
  where `dev`'s code has no full run younger than 7 days; the `dev`→`qas` pull request runs it
  where none passed. About one full run a day.
- (b) Automatically after each merge into `dev`: about 60 full runs a week, fewer where a newer one
  cancels an older, competing for the 20 jobs with the next pull request (A6). The only option with
  no rule to remember, and its marker always matches `dev`'s newest commit.
- (c) Only the `dev`→`qas` pull request: one full run per batch for `qas`; about 1–2 failures a week
  would first show there, after the work items behind them are done.

**Recommended: (a)**, by a narrow margin: failures only the full set finds show the same day, at a
fraction of (b)'s runner time; but it rests on a rule Claude must keep, where (b) rests on none.

### W37-Q6 🔒 The required checks' names

- (a) **Keep both names.** On a pull request into `dev` the oldest-version check passes with "the
  oldest version runs in the full set, before `qas`", as the documentation gate passes both today;
  on a confirmed run both name the run that tested the code. Nothing for the owner to change.
- (b) Rename to what they check now, the owner changing the three rulesets: three steps so no
  merge is blocked (new check beside the old, rulesets changed, old removed), two more pushes.

**Recommended: (a)**; a rename can follow later if the names mislead.

### W37-Q7 🔒 The local rule (later, after its stop, O2)

- (a) **As W37.9**: ruff, format, mypy, the core tests, the touched area's tests and their modules'
  coverage; never the full suite.
- (b) As today: every test locally before a commit.
- (c) Only ruff, format, mypy and the core tests; the rest on GitHub.

(b) repeats GitHub and still misses what fails there (16 of 28 failed pull requests: the floor,
the oldest version, the committed page). (c) pushes every slip to GitHub. **Recommended: (a).**

### W37-Q8 🔒 Documents that tests read

- (a) **The list turned round**: only the documents no test reads (the table's first row) run no
  test; every other document of today's filter — `CHANGELOG.md`, `LICENSE`, the user guides, the
  specification, any new one — selects the `dev` set. A break in a document a test reads shows in
  its own pull request. It changes W36-Q3 (b) for the changelog: the bookkeeping after a release
  then waits for the `dev` set.
- (b) As today: every document runs no test; such a break shows at the full set before `qas`.

Under both, nothing reaches `qas` untested. **Recommended: (a).**

### W37-Q9 🔒 One workflow push or two

- (a) **Two** (W37.4, then W37.6 after a week): the way to a release changes first while `dev` still
  tests everything, and each change is measured alone. Two grants of the `workflow` scope.
- (b) One: both together, one grant; a problem is harder to place.

**Recommended: (a).**

## The tests

None reaches control: W37 changes no code of the plugin. The outcome every negative test asserts is
CI's equivalent: doubt never makes less run, and a required check never passes for a job that did
not pass.

`tests/test_ci_select.py` (W37.3, from this plan; the script imported by path, as
`tests/test_release.py` does with `release.py`):

Positive:
- Each row of the path table selects what it says; a mixture selects the union: a document no test
  reads and code → the code's set; `sim/` and `frontend/` → both units and the page;
  `devenv/j4/run.py` → the scenarios; `tests/integration/test_acceptance.py` → both units;
  `tests/integration/test_control.py` → the `dev` set alone; `CHANGELOG.md`, `LICENSE`,
  `docs/pl/specification/device-template.yaml`, a new `notes.md` → the `dev` set (W37-Q8 (a)).
- Only documents no test reads → documents-only; on `qas`/`main` events → the marker check, then
  the full set where none; by hand and on the schedule → the full set, with the early warnings
  `if-newer` and `always` as the event says.
- Every output printed, each exactly `true` or `false`; the oldest version only in the full set.
- `accept_marker` takes a marker of this repository and workflow, unexpired, under 7 days.
- `differs`: equal → no warning; newer or older → the warning; the pins are found in their files.
- The script parses as Python 3.12 and imports only the standard library; the documents' drift
  guard finds nothing on the real repository.

Negative (each → the full set, or the warning run, or a refusal; never less):
- Files: `None` (the diff could not be read); an empty list; an unknown path (`.gitignore`,
  `foo/bar.py`); a path with `./` or a trailing space; `README.MD` (case-sensitive, as today); a
  rename from a full-only file to a `dev` file and back (`--no-renames`: both names count); a
  deleted file; a file under `tests/` that is no test file (`tests/conftest.py`,
  `tests/integration/harness.py`); `hacs.json`; `scripts/ci_select.py` itself; `.github/` in a
  mixture; a document no test reads beside the user guide → the `dev` set, not documents-only.
- Event and base: an unknown event; a pull request into another branch; a missing base.
- The switch: `true`, `TRUE`, `1`, `yes` → the full set everywhere; unset, empty or `false` → the
  normal selection.
- The marker: none; `expired` true; older than 7 days; `created_at` in the future or missing;
  `head_repository_id` of a fork; `repository_id` another; no `workflow_run`; a run of another
  workflow path; two markers, one bad and one good → accepted only for the good; malformed JSON; an
  HTTP error or a rate limit; no token.
- The early warnings: a pin not found or malformed; the newest empty, unreadable or not a version
  → the warning runs.
- The drift guard: a test reading `docs/en/development/x.md`, or that path built from parts → found.

`tests/conftest.py` (W37.1): the hook answers only where `GITHUB_ACTIONS` is `true` (unset, `false`,
empty: xdist's own count); a run without xdist (`-p no:xdist`) starts without a hook error.

`tests/test_release.py`, the workflow tests (updated at W37.4 and W37.6):
- The two required names unchanged (W37-Q6 (a)); each needs the selection job, fails where it did
  not succeed or an output is not exactly `true` or `false` (a failed selection fails both), and
  checks its groups — selected → `success`, not selected → `skipped`; the floor combines only the
  supported version's `dev`-set parts.
- Each group of jobs has a job-level `if` on the selection's outputs; no job list is built from an
  output; no checkout sets a `ref:` override.
- `Full set passed` runs only where this run ran the full set — not where a marker confirmed it,
  not in a documents-only or `dev`-set run — and both required jobs succeeded; it does not wait for
  the early warnings or Validate; it uploads `full-set-<tree>`, 7-day retention, `overwrite: true`.
- The selection job has `actions: read` and `contents: read` only; the workflow keeps
  `contents: read`; no `pull_request_target`, no `workflow_run` trigger.
- The early warnings run on the comparison's outputs, every one on the schedule; the lint step runs
  `mypy --python-version 3.12 scripts/ci_select.py`.
- The `dev` set's parts carry the `--ignore` / `--ignore-glob` of the three patterns, its core job
  `--collect-only` of the full-only tests; the units' parts carry their paths and no coverage; the
  pattern guard of "Guards against drift".
- `validate.yml` unchanged; every action still pinned to a full commit.

## J4

None. W37 changes no code of the plugin and no file of the runner (`devenv/j4/`); it changes
only which in-process J4 tests run on a pull request into `dev`. What covers the change instead:
the tests above, and each pull request's own run on GitHub. Each pull request's "J4 impact" says so.

## Risks

- **A failure seen later.** The 1–2 a week only the full set finds show at the full run on `dev`
  (W37-Q5), not in the pull request that caused them. Nothing untested reaches `qas`.
- **A helper changed in a `dev`-set test file.** Full-only tests import such helpers (fact 16),
  mypy does not check `tests/`, and the change runs only the `dev` set. A name renamed or removed
  fails the collection of the full-only tests; a helper whose behaviour changes shows only at the
  full set.
- **A marker vouching for the wrong code.** Named by the tree, so only the very same files match;
  this repository's runs only; 7 days; written only by a run that ran the full set itself; any
  doubt runs the full set. A collaborator's pull request can change the workflow it runs, as today.
- **A rule that selects too little.** Unknown paths, test infrastructure, `.github/`, `hacs.json`
  and the selector itself select the full set; the full set still runs before `qas`; the owner's
  switch restores today's behaviour at once.
- **The floor on the `dev` set only.** Code covered only by full-only tests fails the floor: W37.0
  closes today's one line; W37.6's own run shows any new one. The oldest version runs without the
  coverage measure (W37-Q2).
- **4 workers on 2 cores.** Timing-sensitive tests may slow or flake; W37.1 is measured first.
- **The `workflow` scope.** Each workflow push, and each revert, needs the owner's grant; the
  switch makes a revert rarely urgent. **More than 20 jobs** (A6) queue, as `dev`→`qas` does today.

## Docs to change

- `CLAUDE.md` (main session):
  - Git, the early warnings (l.230-235): the sentence on the schedule brought up to date — it runs
    on `main`, on `main`'s code (fact 8); the run started by hand on `dev` keeps its purpose; the
    early warnings run where upstream differs, every one weekly; "a pull request to `qas` or `main`
    runs them itself, with all the other tests" goes (W37.4).
  - "How a release is made", steps 2–3 (l.257-261): the marker check confirms the full set passed
    on the code, else runs it; the tree comparison is the workflow's own now (W37.4).
  - The full set on `dev` as W37-Q5 says (W37.7).
  - "Tests sized to the change" (l.370-377): "the pull request's CI runs every test" → what a pull
    request into `dev` runs, and where the rest runs (W37.6); the local checks only at W37.9.
- `CLAUDE.local.md` (main session, W37.2): the coder's row names `scripts/ci_select.py`.
- `CONTRIBUTING.md` (English only): "Checks" (l.55-89) — the stages, the "Runs on" column, the
  documents no test reads, the early warnings, the confirmation on `qas` and `main`; "Before a pull
  request" (l.96-101) at W37.9.
- `docs/en/development/plan.md`, `docs/pl/development/plan.md`: "Test environment" — a paragraph on
  the stages (what a pull request into `dev` runs, the full set once before `qas`, nothing again on
  the same tree); "Release plans" — this plan's line.
- `docs/en/testing/reports/README.md`, `docs/pl/testing/reports/README.md`: "Automated tests" — a
  report names the full set's run its code passed.
- The comments of `tests.yml`, `.github/actions/test-env/action.yml` where they name the early
  warnings, and `pyproject.toml` l.38-39 (the workers), with the change they describe.
- `CHANGELOG.md`: nothing — W37 changes nothing a user installs or sees. `CLAUDE.md`'s "Where to
  continue" names this plan as waiting for the owner, holding nothing up.

## Out of scope

- **asyncio debug mode off** (twice as slow with 1–2 workers, cause not found) and **parts dealt by
  duration** (already even, 232–276 s; the runner's speed varies 2×): research, second pass.
- **Possible later steps, not planned**:
  - a look-back across documents — a marker accepted for an earlier commit where only documents no
    test reads changed since. Left out because with it a mistake in the list of documents could let
    a change reach `qas` untested; without it, none can;
  - a lower per-test time limit for the `dev` set, so a slow test cannot creep in unseen;
  - the device files' parse and `vtherm_api`'s version kept between tests (−4…−10 %); a cached
    environment with its bytecode (~20 s a job); marks for the 29 ordinary tests of 3 s or more, to
    move them out of the `dev` set (196 s, 13 % of group 4).
- **Any change to what the plugin does**; **Validate** and **the release workflow**: unchanged.
