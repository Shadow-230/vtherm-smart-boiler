# Plan W51 — The tests that use neither Home Assistant nor the plugin run once

Status: where this item stands is on [the board](../plan.md).

Plainly: some test files check only the repository's own tools — the deploy script, the J4
runner, the selection script of the tests' workflow, the documents. They import neither Home
Assistant nor the plugin, yet today they run twice in every full run, once on each Home Assistant
version. After this change each of them runs once. No test is dropped: each still runs on every
pull request into `qas`. Nothing of the plugin changes; nothing a user installs changes; no
boiler sees any of it.

## Start here

**Held** (the owner, 2026-12-22, later the same day): nothing of W51 is built until W52 is
measured (`plan-w52-six-parts.md`, W52.6: ten green pull-request runs); the owner then decides
again, on the measured numbers — build it, or close it unbuilt. Why: once W52's code existed,
the planner's addition and its critic put W51's gain after six parts at about half a minute to
a minute of a wait of about eight — inside one run's spread — for a move of 14 files, two new
commands, a new kind of record, a check between the two versions, one more `workflow` grant
and a changed rule ("every test on both Home Assistant versions"). W49 is built before it.

The owner answered W51-Q1 to W51-Q5 on 2026-12-22 ("Decisions for the owner", ✅): (b), (a),
(a), falls away, (a). Where it is built after all, it is built on W52's run-time record, so that
the two halves are checked in every run and not by a test of the workflow's shape alone. Before
W51.1 this plan gets a short addition that says what that changes in the steps, written by the
planner and challenged by the plan critic (a first draft and its critique exist, on no branch
of GitHub's; the critique's points go into it). Then the steps in order, from W51.1. The pull
request into `qas` opens in W51.5 and is merged only after W51.6.

## Where this comes from

- The owner, 2026-12-22 (translated from Polish), after the main session reported how the tests on
  GitHub ran since W37: do all five options, "analysis and a plan are needed for every variant
  that changes the approach". This is one of the five (W48 to W52, "Beside the other four").
- The measured runs: the main session's lists from GitHub's API, 2026-12-20T18:00Z to
  2026-12-22T20:21Z, in `.tmp/ci-usage/` (`runs.tsv`, `jobs/`, `logs/`, `prfiles/`), and the
  per-test times of seven test files timed on this machine (`.tmp/ci-usage/new-files.xml`).
- W37's "possible later steps, not planned" (`plan-w37-ci-stages.md`, "Out of scope"): parts dealt
  by duration, a cached environment, marks for slow tests. This plan is none of those.

## Why

- **The wait is what costs.** The repository is public, so GitHub's minutes cost nothing; what
  costs is the time until a pull request can be merged, and the round a failed run adds.
- **The full run grows fast.** The median wait of a pull request into `qas` was 449 s on
  2026-12-20 (11 runs), 594 s on 12-21 (16), 624 s on 12-22 (7) — the main session's measurement
  over the period's green pull-request runs. The slowest of the eight parts outside core took
  366 → 502 → 544 s. The test time of the four parts of one version, summed, went 909 → 1669 s
  (+84 %) while their tests grew 10 966 → 13 898 (+27 %).
- **A large share of the growth is tool tests that run twice.** The step came with #564 (W39):
  the full run's job time rose from 2944 s (#563) to 3399 s (#564). Five files that import
  neither Home Assistant nor the plugin take 623 s of test time on this machine (fact 9). Each
  job runs two tests side by side ("workers"); a "worker-second" is one second of one of them. The
  five files cost about 1250 worker-seconds per full run, and half of that repeats the other
  half.
- Running them once frees that half. Where it goes — into a job of its own, or into the two short
  core jobs — decides how much of it shortens the wait (W51-Q1).

## Facts

Verified 2026-12-22 on `qas` 08f3334a (file:line) or in the measured lists (run id). What could
not be checked is marked **assumed**.

1. **Each version runs five parts.** `.github/workflows/tests.yml` l.193-200: matrix `group: [ha,
   ha-minimum]` × `part: [core, "1", "2", "3", "4"]`; the job's name is built as `format('part
   {0} of 4', matrix.part)` (l.186, l.252). Core runs `-p no:homeassistant --disable-socket
   --allow-unix-socket … tests/core` (l.262-264); the four others run `--ignore=tests/core --part
   "$PART/4"` with Home Assistant's pytest plugin loaded (l.266-267), which keeps sockets closed
   (the comment at l.180, P-120). Each part has 2 workers (`-n auto` on GitHub's runner,
   `pyproject.toml` l.38-40).
2. **The test environment.** `.github/actions/test-env/action.yml`: Python 3.14, the group's
   packages under Home Assistant's constraints, VT and SmartPI fetched into `vendor/` by their
   release commits. Its step took 16 s in "Supported Home Assistant – part 4 of 4" of run
   51153550316 (`.tmp/ci-usage/jobs/`). The two versions differ in Home Assistant (2026.11.3
   against 2026.11.0, `pyproject.toml` `ha` and `ha-minimum`), its test harness, and every package
   whose version Home Assistant's constraints set — pytest, pytest-asyncio, aiohttp and PyYAML
   among them (**assumed** that their versions differ; the jobs' installed lists show it). Python,
   the runner's image, VT and SmartPI are the same.
3. **The root conftest imports the plugin for every test outside `tests/core`.**
   `tests/conftest.py` l.19 imports the bare namespace `custom_components`; its autouse fixture
   `_device_files_read` (l.77-88) imports `custom_components.vtherm_smart_boiler.control_config`
   and runs `device_template_loader.load_templates()` unless the test lies under `tests/core`
   (l.84). So today every top-level test runs a few lines of the plugin, whatever it imports
   itself. The same lines run for every other test outside core.
4. **The plugin package imports Home Assistant only inside functions**
   (`custom_components/vtherm_smart_boiler/__init__.py` l.3-4, l.25-27); `device_template_loader.py`
   l.53 imports `probatio`, a package that comes with Home Assistant.
5. **What the selection script checks.** `scripts/ci_select.py`: `GROUPS`, `PARTS` (l.38-39);
   `compare` takes `--part` only from `PARTS` (l.1198); `gather` expects for a version exactly the
   coverage, installed and confirmed files of its five parts and fails any other such file ("not
   from this version's parts", l.520-560); `confirmed_ok` wants five confirmed files (l.485-505);
   `build_marker` writes the marker only where all ten Python jobs tested, each version's five
   parts installed the same packages, and refuses any file of a part it does not know (l.606-680);
   the marker carries `"version": 1` (l.667) and `accept_marker` refuses any other (l.336).
   (The marker is the small file a passing run leaves for its exact code; a later run on the same
   code "confirms" by it instead of testing again — W37.)
6. **The jobs that read those files.** The per-version floor job downloads `coverage-*-<group>`
   (tests.yml l.433) and runs `gather` (l.452); the marker job downloads `coverage-*` (l.550) and
   runs `write-marker` (l.573). The required check "Tests – full set" needs `select`, `parts`,
   `page`, `browser` and the floor jobs (l.496) and reads `needs.parts.result`, which covers every
   job of the `parts` matrix (l.518-527).
7. **The early warnings run every test in the same five parts.** vtherm_api: tests.yml l.662-687;
   VT and SmartPI: l.738-799 — `--ignore=tests/core --part "$PART/4"`, on the supported version's
   environment with the newest upstream.
8. **A marker belongs to one tree.** It is looked up by `full-set-<tree>` (tests.yml l.115,
   l.140) and checked against the tree (`accept_marker`, l.338). The tree holds the workflow and
   `scripts/ci_select.py`, and every job runs the tree's own copy (l.170). So a marker is always
   written and read by the same code. A pull request that changes `scripts/ci_select.py` accepts
   no marker (l.162-169), but it still writes one where every job tested and passed
   (`build_marker`); the push after its merge runs the new code.
9. **Times of the files, on this machine** (6 CPUs, `-n auto`; the tests' own times summed;
   `.tmp/ci-usage/new-files.xml`): `test_deploy_releases.py` 584 tests / 288 s,
   `test_deploy.py` 362 / 177 s, `test_j4_source.py` 310 / 124 s, `test_ci_select.py` 2417 / 26 s,
   `test_docs.py` 314 / 8 s — 623 s. Also timed: `test_release.py` 767 / 59 s,
   `test_j4_scenarios.py` 462 / 8 s. The main session's separate local run of 2026-12-22 of eight
   guard tests (`test_vt_boundary`, `test_vtherm_names`, `test_journal_units`, `test_translations`,
   `test_defaults`, `test_fixed_values`, `test_settings_texts`, `test_docs`): 727 passed in 14.3 s.
   The J4 stand-in tests (`test_j4_carry`, `test_j4_dashboard`, `test_j4_q5`, `test_j4_restart`,
   `test_j4_rooms`) were not timed: **assumed** small (a few seconds).
10. **Times on GitHub.** Run 51153550316 (2026-12-22, about 650 s from start to end), supported
   version: the four parts' test time 306, 434, 436 and 492 s (their logs' last line) with equal
   numbers of tests — 186 s between the fastest and the slowest —, 1668 s together, so about
   3 336 worker-seconds; the slowest part's job took 544 s; the two core jobs 84–88 s each, lint and
   types included. The same tests on both machines: deploy tests that run the script take 1.7–2.5
   times longer on GitHub (`test_a_configuration_only_the_commit_has_goes_too` 1.47 s here, 3.09
   and 3.68 s there); tests that wait or read files take the same
   (`test_drift_guard_finds_nothing_in_the_real_repository` 4.51 s here, 4.33–4.65 s there). Those
   are the slowest tests, so the comparison leans high. The jump at #564 (+455 s of job time for
   the 894 tests it added, 412 s here) says the files run at about the same speed on both, within
   about a third.
11. **The folder `tests/tools/` is taken** (the tests of `tools/`). Its `test_import_history.py`
   imports the plugin's core; `test_recorder_db.py` imports only `tools.recorder_db`, which uses
   the standard library alone.
12. **The J4 runner's modules import no plugin and no Home Assistant**: `devenv/j4/*.py` import the
   standard library, each other, `lib` and, in `lib.py` alone, `aiohttp` (by `grep`). The J4
   stand-in tests load them with a stand-in `lib` (`tests/test_j4_carry.py` l.51-66,
   `tests/test_j4_q5.py` l.45-51). `tests/test_j4_source.py` runs the real `lib` in a separate
   Python with sockets blocked (l.81-124; l.122 imports a module whose name comes from the test at
   run time), so it needs `aiohttp` installed.
13. **What the files need from the machine**: `git` (`test_docs.py` l.145-146, `test_ci_select.py`
   l.65, `test_deploy.py` l.52), `bash` and `tar` (`test_deploy.py`), Python subprocesses
   (`test_j4_source.py`), `node` where present (`test_j4_dashboard.py` l.419-421, skipped without
   it), PyYAML (`test_j4_rooms.py` l.131). None reads the real `vendor/`: the deploy tests build
   their own roots (`test_deploy.py` l.875-970); `test_deploy_releases.py` l.510 reads
   `.github/actions/test-env/action.yml` as text.
14. **Moved files must find the repository again.** Twelve find its root by
   `Path(__file__).resolve().parents[1]`: `test_deploy.py` l.50, `test_j4_source.py` l.45,
   `test_docs.py` l.42, `test_ci_select.py` l.33, `test_journal_units.py` l.15,
   `test_vt_boundary.py` l.37, `test_vtherm_names.py` l.12, `test_j4_dashboard.py` l.30, and
   `test_j4_carry.py` l.28, `test_j4_q5.py` l.21, `test_j4_restart.py` l.17, `test_j4_rooms.py`
   l.19 (`J4 = …parents[1] / "devenv" / "j4"`, then `ROOT=J4.parents[1]`). Cross-imports:
   `test_deploy_releases.py` l.33 from `tests.test_deploy`; `test_j4_q6.py` l.61 and
   `tests/integration/test_j4_page.py` l.27 from `tests.test_j4_q5`. The drift guard leaves its own
   file out by its path: `SELF = "tests/test_ci_select.py"` (`tests/test_ci_select.py` l.4807, used
   at l.4902 and l.5124).
15. **The workflow's shape is checked in `tests/test_release.py`**: l.315-334 wants the core
   command to end in `tests/core` and refuses any `--ignore=` but `tests/core` in the parts'
   command; l.424 wants the exact text `--ignore=tests/core --part "$PART/4"` in the early
   warnings; the box tests at l.3780-3803 run the parts' test step and expect only
   `coverage.<group>-<part>` in `.tmp` after a pass, nothing after a failure.
16. **No Markdown link points at any of these files** (`git grep` of `](…tests/test_….py)`), so the
   documents' link check (`tests/test_docs.py`, check 1) is not broken by a move. Their paths are
   named in text in `CLAUDE.md` ("Local tests"), `CONTRIBUTING.md` l.90, l.158, l.161 and l.164,
   `.github/actions/test-env/action.yml` l.9, `docs/en/technical/technical.md` l.63,
   `docs/en/testing/test-environment.md` l.679-680 (with their Polish twins), and in two comments of
   the J4 runner (`devenv/j4/lib.py` l.96, `devenv/j4/vt_dashboard.py` l.67).
17. **The rule this changes.** `CLAUDE.md`, "Local tests": the pull request into `qas` "runs every
   test once, on both Home Assistant versions"; `CONTRIBUTING.md` l.133-134 says the same.
18. **Jobs at once.** In the period's 167 runs the most jobs running at once was 27, at
   2026-12-22T15:52:28Z (pull request run 51100863506 beside the run by hand 51101290152 with its
   early warnings), and no job waited more than 24 s to start — the main session's measurement,
   recomputable from `.tmp/ci-usage/jobs/`. GitHub's page ("Actions limits", "Job concurrency
   limits for GitHub-hosted runners", read by the main session 2026-12-22) gives 20 jobs at once
   on the Free plan, 40 on Pro, 60 on Team, 500 on Enterprise, no separate figure for public
   repositories. 27 is above 20, so this account's limit is higher; what it is, is **assumed**
   unknown here (W52's step W52.0 asks the owner). A full run today runs 12 at once once its
   selection has finished (ten parts, the page, the browser).
19. **Assumed, not checked**: whether Home Assistant's pytest plugin (`pytest-homeassistant`) loads
   any `custom_components.*` module as it starts. It decides whether W51.1's run-time check can
   hold with that plugin loaded (W51-Q4 (a)); W51.5's run of the folder alone shows it before any
   push.

### Which files qualify

Every top-level `tests/test_*.py` (36 files), by its imports — at the top and inside functions,
read by Python's parser — and by the helpers it imports. A file qualifies when every import it
makes is on the new folder's list (W51.1): the standard library, `pytest`, PyYAML, `tests.parts`,
the folder's own modules, the J4 runner's modules, and `scripts/ci_select.py` loaded by path. One
import off that list keeps it outside.

**In — 14 files.** `test_ci_select.py` (the script by path, l.41-49), `test_deploy.py`,
`test_deploy_releases.py` (from `test_deploy`), `test_docs.py`, `test_j4_source.py`,
`test_parts.py` (`tests.parts`, which imports only `pytest`), `test_vt_boundary.py`,
`test_vtherm_names.py` and `test_journal_units.py` (they read the plugin's source as text, never
import it), `test_j4_carry.py`, `test_j4_dashboard.py`, `test_j4_q5.py`, `test_j4_restart.py`,
`test_j4_rooms.py` (the J4 runner's modules with a stand-in `lib`). The first five are the slow
ones (fact 9).

**Out — 22 files.** `test_release.py` imports `homeassistant` (`homeassistant.const`,
`homeassistant.helpers`, l.31-32), `voluptuous`, `awesomeversion` and the plugin's `const`;
`test_j4_scenarios.py` the plugin's `device_template_loader` and `const` (l.26-27);
`test_j4_config.py` and `test_j4_q6.py` the plugin and the simulator; and `test_carry_rules`,
`test_changed_defaults`, `test_config`, `test_config_drive_fields`, `test_const`,
`test_control_config`, `test_control_config_mixing`, `test_defaults`,
`test_device_template_example`, `test_device_templates`, `test_fixed_values`, `test_frontend`,
`test_j4_fahrenheit`, `test_outdoor_cutoff_config`, `test_settings_texts`, `test_translations`,
`test_units`, `test_vtherm_attributes` each import `custom_components.vtherm_smart_boiler`.

**Sub-folders stay as they are.** The rule covers top-level files only. `tests/core/` imports the
plugin's core and its coverage counts toward the floors; the files of `tests/integration/` and
`tests/sim/` import Home Assistant, the plugin, the simulator or the integration tests' harness
(by `grep`). In `tests/tools/`, `test_recorder_db.py` would qualify (fact 11); it stays for now
("Out of scope").

## Analysis

The numbers use the five slow files, 623 worker-seconds here; the nine small ones add a few
seconds. On GitHub the five take, by fact 10, about 500 to 850 worker-seconds per version — about
one fifth of a version's four parts (15–26 %); "X" below. The first run after the change measures
it exactly ("How it is measured after"). The run waits for its slowest job, so a gain counts only
where the slowest job gets shorter. The gains below are smaller than the 186 s by which the parts
of one run already differ (fact 10): one run alone cannot show them; ten runs can.

What every variant loses, by fact 17: each of these files no longer runs on both versions. They
import nothing of Home Assistant, so only the other packages of the two environments could make a
test pass on one and fail on the other (fact 2) — pytest, its plugins, PyYAML, aiohttp. Such a
difference would be a fault of the test or of a package, not of the plugin, and it would still
show on the version the test runs on.

### Variant 1 — a job of its own, run once

- **What changes.** The 14 files move into `tests/standalone/`. One new job runs the folder once,
  on the supported version's environment. The four parts of each version, and the early warnings,
  leave the folder out. The selection script counts the new job as a sixth part of the supported
  version, and the marker's format gets a new version.
- **What it saves.** Each part of each version sheds about X/8, 62–106 s; the slowest part, 544 s
  in run 51153550316, comes to about 438–482 s. The new job takes X/2 on its 2 workers plus about
  45 s of set-up and collection: 295–470 s. At the high end it is longer than the shortened
  slowest part and sets the wait. The wait falls by about 62–79 s, 1.0–1.3 min of the run's 650 s
  (10–12 %). Job time falls by X/2, 4–7 min per full run.
- **What could go wrong.** More code in the confirmation: `gather`, `build_marker` and the marker
  change, and a wrong confirmation is the one fault here that could let a change through
  untested (prevented by W51.2's negative tests and fact 8). The new job can become the slowest
  as the files grow (then split it in two). One more job at once (fact 18).

### Variant 2 — inside the two core jobs, half on each version

- **What changes.** The same folder. Each core job runs, after `tests/core`, one half of the
  folder: the supported version `--part 1/2`, the oldest `--part 2/2`, as core runs
  (`-p no:homeassistant --disable-socket --allow-unix-socket`), without coverage. The four parts
  and the early warnings leave the folder out. No new job; the selection script, the marker and
  its format stay as they are.
- **What it saves.** Each part sheds X/8, 62–106 s, and the core jobs, 84–88 s today, grow by
  X/4, to about 210–300 s, still far shorter than any part. The wait falls by the full 1.0–1.8
  min (10–16 %). Job time falls by X/2, as in variant 1.
- **What could go wrong.** The halves are written by hand in two places: both `1/2`, or one
  missing, and half the folder runs nowhere — a silent loss. Prevented by a test of the workflow's
  shape (one core job `1/2`, the other `2/2`, nothing else) and by W51.6's count of tests. These
  tests then run without Home Assistant's pytest plugin and with sockets closed by pytest-socket:
  they lose Home Assistant's clean-up checks after each test, and a test that needs a network
  socket would fail (none found: fact 13; `test_j4_carry.py` refuses connections itself). Each
  test runs on one version only, picked by its place in the folder, not by choice. The core job's
  lint and types run before, as today.

### Variant 3 — keep them in the parts, skip them on the oldest version

- **What changes.** Only the oldest version's four parts leave the folder out.
- **What it saves.** The same job time; the wait hardly moves — the supported version's parts keep
  these tests, and the run waits for the slowest part of either version.

### Variant 4 — make the slow files faster instead

- **What changes.** The three W39 files start a script, `git` or a Python per test. A root built
  once and copied per test, and one Python kept open per worker, would cut part of that.
- **What it saves (an estimate, not a design).** A deploy root costs about 0.05 s
  (`test_a_deploy_root_is_what_the_interface_says_it_needs_locally`, 0.049 s); about 900 deploy
  tests build one: about 45 s of the two deploy files' 465 s. The script run itself, 0.3–0.5 s,
  stays. `test_j4_source.py`'s fastest tests take 0.27 s, mostly a Python starting and importing
  the runner (**assumed**); one Python per worker could save up to about 60–80 s. Together about
  100 s of about 3 300 per version — about 3 %, some 13 s off each part. More needs fewer script
  runs per test, which changes what each test keeps apart.
- **What could go wrong.** Tests that share a root can leak state into each other. It adds to any
  other variant and can come later.

### Variant 5 — do nothing

The wait stays about 10 min and grows with the tests (+27 % tests, +84 % time in two days).

### Side by side

| Variant | Wait of a full run | Job time per full run | Selection script and marker |
|---|---|---|---|
| 1 — own job | −1.0 to −1.3 min (of ~11) | −4 to −7 min | change |
| 2 — in the core jobs | −1.0 to −1.8 min | −4 to −7 min | unchanged |
| 3 — skip on oldest | about 0 | −4 to −7 min | unchanged |
| 4 — faster tests | about −0.2 min | about −1.5 min | unchanged |
| 5 — nothing | 0, growing | 0 | unchanged |

## Decisions for the owner

### W51-Q1 ✅ Which way

**Decided** (the owner, 2026-12-22): **(b)**, as recommended: inside the two core jobs, half on each
Home Assistant version. These files no longer run on both versions. Built after W52, on its run-time
record (the owner agreed to the order W48, W52, W51, W49).

The question: these files run on both Home Assistant versions today, as the rules say (fact 17).
Each would run once from now on.

- (a) Variant 1: a job of their own on the supported version.
- (b) **Variant 2: inside the two core jobs, half on each version.**
- (c) Variant 3: skipped on the oldest version.
- (d) Variant 4: the slow files made faster, everything else as today.
- (e) Nothing.

(a) and (b) both stop running each of these files on both versions; that is safe because they
import nothing of Home Assistant (Analysis, "What every variant loses"), and the rule's wording
changes with it ("Docs to change"). (b) gains as much or more than (a), with no new job and no
change to the code that confirms a run: the place where a mistake could let a change through
untested stays as it is. Its one new weak point — two halves written by hand — is held by a test.
**Recommended: (b)**; (d) may follow later.

### W51-Q2 ✅ Which files go

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: all 14 files that qualify.

- (a) **All 14 that qualify**, and one rule the guard keeps: a top-level test file whose imports
  are all on the folder's list lives in the folder; any other lives outside it.
- (b) Only the five slow ones; the guard checks only the folder.

(a) is one rule with no judgement per file. **Recommended: (a).**

### W51-Q3 ✅ How a file's lane is marked

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: the folder `tests/standalone/`.

- (a) **A folder, `tests/standalone/`** (`tests/tools/` is taken, fact 11). The lane is where the
  file lies; the workflow selects by path; the guard reads the folder. Moving costs path fixes in
  the moved files and in a few documents.
- (b) A pytest marker in each file (`pytestmark`), selected by `-m`. No move; but the marker's
  deselection and the parts' dealing are two steps of pytest's collection whose order must hold,
  and a file is in a lane only by a line inside it.
- (c) A list of files in the script or the workflow. Two places to keep in step.

Under all three a guard parses imports. A file that qualifies today and imports the plugin
tomorrow fails the guard on its pull request, which says to move it back or drop the import; the
run-time check fails too. **Recommended: (a).**

### W51-Q4 ✅ How the folder's tests run (only under W51-Q1 (a); under (b) they run as core)

**Decided** (the owner, 2026-12-22): falls away under W51-Q1 (b): the folder's tests run as core
runs.

- (a) As the parts run today: Home Assistant's pytest plugin loaded, no coverage. Nothing changes
  in how a test runs. The run-time check can watch the plugin's files only (fact 19).
- (b) As core runs: `-p no:homeassistant --disable-socket --allow-unix-socket`; the run-time check
  also refuses Home Assistant's files. Stronger; loses Home Assistant's clean-up checks.
- (c) A small environment of its own without Home Assistant: its own package list and pins, and
  its own list in the marker.

**Recommended under W51-Q1 (a): (a)** — the tests run as they ran.

### W51-Q5 ✅ The early warnings

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: the early warnings leave the folder
out.

- (a) **They leave the folder out.** None of its tests reads VT, SmartPI, `vtherm_api` or the
  dashboard (facts 12, 13); the full run tests them on every pull request. The early warnings that
  run every test get 1–1.8 min shorter.
- (b) They keep running it, as today.

**Recommended: (a).**

## Steps

Each step names its files and its writer. The pieces are gathered on one work branch and nothing
is tested piece by piece (`CLAUDE.md`); the local set runs once, in W51.5. Written for the
recommended answers; where W51-Q1 (a) differs, it says so.

### W51.1 The folder and its guards (test writer)

- `git mv` the 14 files into `tests/standalone/`, with an `__init__.py`. A shared helper there
  finds the repository's root as the folder that holds `pyproject.toml`, failing where none is
  found; all twelve files of fact 14 use it in place of `parents[1]` (the four J4 stand-in tests
  for their `J4` folder too). Imports follow the move: `tests.standalone.test_deploy` in
  `test_deploy_releases.py`, `tests.standalone.test_j4_q5` in `tests/test_j4_q6.py` and
  `tests/integration/test_j4_page.py`. The drift guard's `SELF` becomes
  `tests/standalone/test_ci_select.py`, or it would scan its own examples and fail.
- `tests/conftest.py`: `_device_files_read` also leaves out `tests/standalone/`, as it leaves out
  `tests/core/`.
- `tests/standalone/conftest.py`, the run-time check: after each test, where every test the run
  collected lies in `tests/standalone/`, the test fails if any loaded module's file lies under a
  `custom_components/` folder (the repository's or `vendor/`'s), whatever the module's name — the
  bare namespace the root conftest imports has no file and passes. Under W51-Q1 (b), and under
  W51-Q4 (b), a loaded file of the `homeassistant` package fails it too. In a run that collects
  other tests as well, as the local set does, it stays off. Its logic is a plain function, tested
  as such.
- `tests/standalone/test_lanes.py`, the guard. It reads with Python's parser every file of the
  folder (tests, helpers, conftest), every import in it at any depth, and the J4 runner's modules
  the folder loads. Allowed: the standard library, `pytest`, `yaml`, `tests.parts`,
  `tests.standalone.*`, the J4 runner's own modules, `aiohttp` in `devenv/j4/lib.py` only.
  `importlib.import_module` and `__import__` only with a literal name on that list;
  `importlib.util.spec_from_file_location` only in `test_ci_select.py`, only with a path whose
  last part is the literal `"scripts/ci_select.py"`; `sys.path.insert` and `syspath_prepend` only
  with the J4 runner's folder. Anything else fails, with the file, the line and what to do — also
  a new package, until it is added to the list on purpose. For every top-level `tests/test_*.py`
  it applies the same list: all on it — "move it to tests/standalone/"; one off it — it stays.
- **What stays unguarded**: code a test runs in another Python (`test_j4_source.py` l.81-124, its
  module names come at run time). Neither check sees inside it. The cost is small: no coverage is
  measured where these files run, so such code can count toward no floor; at worst a test would
  depend on the plugin without saying so, and run on one version only.
- **Tests, positive**: the real folder passes; each of the 14 files passes alone; every top-level
  file left in `tests/` has an import off the list; the root helper finds the real root; the
  run-time check passes a clean folder-only run and stays off in a mixed one.
- **Tests, negative** (made-up files in `tmp_path`): `import homeassistant.core`; `from
  custom_components.vtherm_smart_boiler.const import X` inside a function;
  `importlib.import_module("custom_components.vtherm_smart_boiler.config")`;
  `__import__("homeassistant")`; `import_module(name)` with a name that is not a literal;
  `spec_from_file_location` on a plugin file, on a path that is not a literal, or in another file;
  `sys.path.insert` of another folder followed by a bare import; `from tests.test_config import x`
  and `from tests.integration.harness import y`; `import sim.simulator`; a relative import that
  climbs out of the folder; `voluptuous` or another package off the list; a runner module that
  imports the plugin; a top-level file outside the folder whose imports are all on the list
  (refused: "move it"); a top-level file that imports only `sim`, `tools`, `voluptuous` or
  `vtherm_api` (stays outside, passes); a file in the folder with a syntax error (refused, not
  skipped); an empty folder (refused). The run-time check: a loaded plugin module, a loaded VT
  module, a loaded `custom_components/boiler_sim` module, and a plugin file loaded under another
  module name — each fails; the bare namespace passes. The root helper: a tree without
  `pyproject.toml` fails.

### W51.2 The workflow's shape tests (test writer)

`tests/test_release.py` (fact 15), for the recommended W51-Q1 (b):

- l.315-334: the core case runs `tests/core`, then the folder with `--part 1/2` on the supported
  version and `--part 2/2` on the oldest, as core runs, and no `--cov` for the folder; the parts'
  command allows exactly `--ignore=tests/core` and `--ignore=tests/standalone`.
- l.424: the early warnings carry `--ignore=tests/core --ignore=tests/standalone --part
  "$PART/4"`.
- The box tests (l.3780-3803): a passing core step leaves only `coverage.<group>-core` (the
  folder's run adds no file); a failing folder run fails the step and leaves nothing; the
  recorded calls show `tests/core`, then `tests/standalone` with the version's half.
- Negative: a made-up workflow with both core halves `1/2`, with one missing, with `--cov` on the
  folder, or without the ignore in a part or an early warning — each fails.

Under W51-Q1 (a) instead: the box tests run the new job's step — a pass leaves
`passed.ha-standalone` and no coverage file, a failed run leaves no `passed.` file — and the
matrix check refuses `ha-minimum` with the new part.

### W51.3 The selection script — only under W51-Q1 (a) (coder; its tests by the test writer)

Under (b) `scripts/ci_select.py` does not change: the core job keeps its name and files.

Under (a): the supported version has six parts (`core`, `1` … `4`, `standalone`), the oldest
five; `compare --group=ha-minimum --part=standalone` is refused. The new part measures no
coverage; where it tested, its evidence is its installed list and a `passed.ha-standalone` record
(group, part, Python, image) written after its tests passed; where it confirmed, its
`confirmed.ha-standalone`. `gather`, `confirmed_ok` and `build_marker` want six parts for the
supported version, eleven Python jobs in all, the six installing the same packages; the marker's
`version` becomes 2 and `accept_marker` takes only 2. Tests, positive: six tested → `tested`; six
confirmed → `confirmed`; the oldest version's five as today; a version-2 marker. Negative: the new
part missing; it tested while the others confirmed, or the reverse (`mixed`); both `passed.` and
`confirmed.`; `passed.` without its installed list; another digest than the other five; a
confirmed file naming another run; `passed.ha-minimum-standalone`, `coverage.ha-standalone`; a
marker of version 1, `"2"` as text, 3, none; a `passed.` record that is not JSON or names another
part.

### W51.4 The workflow (the main session; the owner's `workflow` scope for its one push)

`.github/workflows/tests.yml`, under (b): the core case runs, after `tests/core`, `python -m pytest
-q -n auto -p no:homeassistant --disable-socket --allow-unix-socket --durations=20
tests/standalone --part "<half>/2"`, the half `1` on `ha` and `2` on `ha-minimum`, with no
coverage; the four parts and both early warnings' parts add `--ignore=tests/standalone`; the
header and the jobs' comments say what changed. Under (a): a matrix entry `{group: ha, part:
standalone}` with a label of its own ("Tests without Home Assistant or the plugin" — the shared
`format('part {0} of 4', …)` would read "part standalone of 4"), its command, its `passed.`
record, and `.tmp/passed.*` in the upload. Both: `.github/actions/test-env/action.yml` l.9, the
moved path. "Tests – full set" needs no change (fact 6). `pyproject.toml` needs none:
`testpaths = ["tests"]` collects the folder.

**The push that needs the scope**: the work branch's single push, once W51.1 to W51.4 and W51.6's
documents are on it and W51.5's local set has passed — everything together, so the scope is asked
for once. A fix of the workflow found by the pull request's run needs the scope again; W51.2's
shape tests, run in the local set, are there to make that unlikely.

### W51.5 The local set, then the pull request (the main session)

Once everything is on the branch, as `CLAUDE.md` "Local tests" says, once: ruff, formatting,
mypy; the core tests; the folder alone, once, as CI will run it (`python -m pytest -q -n auto -p
no:homeassistant --disable-socket --allow-unix-socket tests/standalone`), so that the run-time
check acts before GitHub; `tests/test_release.py` (a workflow change); `tests/test_j4_q6.py` and
`tests/integration/test_j4_page.py` (their import path changed), with `scripts/ci_select.py`'s
coverage under (a); the drift guard (`-k drift_guard`, its file moved). Then the scoped push and
the pull request into `qas`, with "J4 impact: none". Its full run is W51.6's proof.

### W51.6 The docs, and before the merge the proof (docs writer; the main session)

The docs: "Docs to change". The proof, read from the pull request's own run against the newest
full run on `qas` (the same plugin code) — no extra run:

- **The floors**: each version's floor job prints every module below 100 %. The plugin's code is
  the same, so each line must be the same in both runs; a difference is explained (a branch known
  to vary between runs, checked against two earlier `qas` runs) or the change waits.
- **The number of tests**: for each version, its parts plus its half of the folder (under (a):
  the supported version's parts plus the new job) equal the old parts' sum, less the other half
  (under (a): less all 14 files on the oldest), plus the tests this change adds; the halves'
  sizes from a local `--collect-only -q`. A smaller number means tests were lost.
- **The run-time check** ran and passed.

Only then the merge. Under (a), the first push to `qas` after it is the first confirmation on the
new marker: all eleven Python jobs confirm in about 2 min, none tests again; if one tests, that is
a cost to explain, not a failure.

## Risks

- **Coverage counted by luck** — no: the folder runs without coverage, a module it never loads
  runs no line, and the run-time check fails a test that loads one. Each version's floor is
  checked over its own parts as today.
- **Half the folder running nowhere** (variant 2): W51.2's shape test and W51.6's count.
- **A test that passed only because another ran before it** in the same worker: the move changes
  which tests share a worker; it shows as a failure in the pull request's run, never as a pass.
- **A moved file that checks nothing** because it looks in the wrong place: the root helper fails
  loudly; W51.6 counts the tests.
- **A test that needs Home Assistant's pytest plugin or a socket** (variant 2): none found; it
  would fail in W51.5's local run of the folder, before any push.
- **A wrong confirmation** (variant 1 only): W51.3's negative tests; the marker's version; any
  doubt runs the tests.
- **Jobs at once**: variant 2 adds none; variant 1 adds one, 13 in place of 12, well inside the 27
  that already ran at once without a job waiting more than 24 s (fact 18).
- **Lost: each file's run on the other version** (fact 17). Accepted under W51-Q1 (a) or (b) by
  the reasons in "Analysis".

## How it is measured after

From GitHub's API, as the main session's lists of 2026-12-22 were made, over the first ten pull
requests into `qas` after the merge, against the ten before:

- the wait of each full run (median), and within each run the slowest part, the mean part and the
  core jobs (under (a): the new job) — read inside the same run, as the tests keep growing and the
  parts already differ by more than the gain;
- under (b), each core job against the fastest part; under (a), the new job against the slowest
  part — within 60 s of it, it is split in two;
- the number of tests per run (W51.6);
- every push to `qas` after a merge: confirmed in about 2 min, none tested again, none "mixed";
- the early warnings' parts' times on the next upstream release.

## How it is taken back

The owner's switch `CI_FULL_SET_EVERYWHERE` does **not** take this back: it makes every run test
in full and accept no marker, but each file still runs once. The way back is one pull request
reverting this change, with the owner's `workflow` scope for its push. Under (a) a marker of the
new version is then refused by the old code, so the first runs after the revert test in full: a
cost, never a wrong confirmation. Under (b) no marker changes.

## Beside the other four

Each of the five plans stands alone. What W51 shares:

- **W48 (quick guard tests in the local set)** names files W51 moves (`test_vt_boundary.py`,
  `test_vtherm_names.py`, `test_journal_units.py`, `test_docs.py`), in the same section of
  `CLAUDE.md` ("Local tests"). Whichever comes second writes the paths after the move.
- **W49 (a lane for documents alone)** can reuse the folder, but not as its whole set: some tests
  that read documents import the plugin (`tests/test_settings_texts.py` imports `config_flow`). Its
  job is the folder plus its own list; built after W51, W49 is smaller.
- **W50 (an early warning once per upstream release)** changes when the early warnings run;
  W51-Q5 changes their test lines. Built one after the other, never side by side.
- **W52 (six parts in place of four)** changes the same lines: the matrices, the `--part K/4`
  lines, `PARTS`, `test_release.py`'s shape tests (fact 15) and the same docs. If both are
  approved: **W51 first**, then measure, then size W52 on the new numbers (fewer parts may do).
  Under W51-Q1 (b) W52's count of jobs is unchanged and its parts share the time the folder left;
  under (a) the new job is one more job beside W52's, and W52's `PARTS`, `gather` and marker work
  start from six parts of the supported version.
- Order that edits no line twice: W51, then W52; W50 and W48 at any point, each after the one
  before is merged; W49 last.

## What does not change

- No test is dropped; every pull request into `qas` still runs every test once; nothing reaches
  `main` untested (W37); the full run is not cut.
- Core's own tests, the floors (95 % with branches, `config_flow.py` 100 %), each version's floor
  job, the page's two jobs, "Tests – full set" as the one required check, the rulesets, the 7-day
  marker, the documents-only rule, the early warnings' triggers.
- Nothing of the plugin, the simulator, the page, `devenv/` or the deploy script.

## Docs to change

- `CLAUDE.md` ("Local tests"; the main session): "runs every test once, on both Home Assistant
  versions" becomes "runs every test once; the tests that import Home Assistant or the plugin on
  both versions" (fact 17); the moved paths — `tests/standalone/test_ci_select.py`,
  `…/test_deploy.py`, `…/test_deploy_releases.py`, `…/test_j4_source.py`, `…/test_docs.py` in the
  "Documents only" line, the drift guard's command —; and one sentence: the tests in
  `tests/standalone/` import neither Home Assistant nor the plugin, run once on GitHub, and a new
  file whose imports are all on its guard's list goes there.
- `CONTRIBUTING.md` (English only): l.70-76 the parts (under (b) the core checks run half of the
  folder each; under (a) the new check's name); l.90 and l.164 the path of `test_docs.py`;
  l.110-119 the early warnings leave the folder out; l.133-134 the same wording as `CLAUDE.md`;
  l.158 and l.161 the moved paths.
- `docs/en/technical/technical.md` l.63 (the path of `test_vt_boundary.py`) and l.1287-1288 (the
  parts), and their Polish twin `docs/pl/technical/technical.md` (the same places, l.1340 for the
  parts).
- `docs/en/testing/test-environment.md` l.679-680 (the path of `tests/test_j4_dashboard.py`) and
  its Polish twin.
- The board's row (`docs/en/development/plan.md` and its Polish twin; the main session).
- No changelog entry: no user sees a change.

## J4 impact

None. The change touches tests, the workflow, under (a) the selection script, and documents. The
deploy sends none of them, and J4's runner reads only `devenv/j4/` and three `frontend/e2e/`
modules (`CLAUDE.md`, the rule on the test Home Assistant's code), none of which changes. The two
runner comments that name a moved test file stay as they are (below), so no scenario runs
differently.

## Out of scope

- The two comments in the J4 runner that name a moved path (`devenv/j4/lib.py` l.96,
  `devenv/j4/vt_dashboard.py` l.67): put right with the runner's next change, so that this one
  touches no runner file.
- `tests/tools/test_recorder_db.py`, which would qualify: the rule covers top-level files; it can
  join the folder later.
- Variant 4 (faster deploy and J4 source tests), a small environment without Home Assistant,
  parts dealt by duration, splitting the new job (variant 1) before it is measured.
