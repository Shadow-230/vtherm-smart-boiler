# Contributing

This integration controls a home's heating: a bug means a cold house or a boiler that starts
every minute. Changes are therefore small, tested and reviewed before they reach a boiler.

## Branches

| Branch | Holds | How changes arrive |
|---|---|---|
| your own branch (`feature/…`, `fix/…`, `docs/…`: the name says what it changes; the maintainer's automation names its branches so too) | one change | your commits |
| `qas` | the next version in the making; the source of the test Home Assistant | pull requests from working branches, merged once `Tests – full set` is green and the branch is up to date |
| `main` (default) | the code ready for a release, and the documentation; it may be ahead of the newest release | pull requests from `qas` only, approved and merged by the repository owner |

- Nobody pushes to `qas` or `main` directly: every change starts on its own branch, cut from
  `qas`, and moves `branch → qas → main` through pull requests. There is no `dev` branch.
- Open every pull request against `qas` (not the default branch `main`). Pull requests against
  `main` from other branches are refused. The ruleset of `qas` asks for no approval, but open
  review threads must be resolved before a merge. The maintainer reviews and merges a
  contributor's pull request into `qas`; the maintainer's automation merges only its own.
- Releases (tags `v*` and GitHub releases) are made by the repository owner only, from `main`.
  Each release carries the report of the tests its version passed, `docs/en/testing/reports/<version>.md`,
  filed in `qas` after the release (`docs/en/testing/reports/README.md`).
- Versions are `MAJOR.MINOR.PATCH`, with `-beta.N` for a beta and `-rc.N` for a release candidate
  (RC): `0.2.3-beta.1`, `0.2.3-rc.1`, `0.2.3`. The tag is the version with a `v` in front
  (`v0.2.3-beta.1`). The repository's `manifest.json` holds `0.0.0`; the release's zip holds the
  tag's version. Betas and release candidates are GitHub pre-releases.
- How a release is made: what is to be released is on `main`, with its items under `[Unreleased]`
  in `CHANGELOG.md`. The owner makes the tag on `main` — with a clone, `git tag v0.2.3-beta.1
  origin/main`, then `git push origin v0.2.3-beta.1`; without one, through the API:
  `gh api repos/Shadow-230/vtherm-smart-boiler/git/refs -f ref=refs/tags/v0.2.3-beta.1 -f sha=<main's commit>`.
  The workflow **Release** (`.github/workflows/release.yml`) checks that the tag is on `main` and
  that `[Unreleased]` holds items (`scripts/release.py`). It also refuses a tag that is not newer
  than every published release (drafts left out), a changelog where `[Unreleased]` is not one
  section and the first, and one that already has a section for the tag's version. It refuses too
  while the newest published regular release is not yet filed in the changelog (its non-empty
  `## [X.Y.Z]` section): the next tag waits until the bookkeeping after the release before is
  merged. A refused tag drafts nothing and blocks no later tag. Otherwise the workflow writes the
  tag's version into the zip's manifest, then drafts the GitHub release, titled
  `Smart Boiler vX.Y.Z`: a pre-release for a beta or a release candidate, `[Unreleased]` as its
  notes (its wrapped lines joined, as GitHub shows every line break) with a link comparing it with
  the release before, and `vtherm_smart_boiler.zip`. The owner edits the notes and publishes. A release made
  with GitHub's form gets the zip added, unless it is published with the zip already: then the zip
  is left as it is. After a regular release, the
  maintainer files the bookkeeping in `qas`, documents only: `[Unreleased]` moved under the
  version, the test report renamed, the maps and plans updated. A beta or a release candidate takes
  its notes from `[Unreleased]` too and gets no bookkeeping.
- A mistake found after publication is the owner's to fix: the notes with `gh release edit`, the
  zip with `gh release upload --clobber`. A wrong tag is never moved; the next patch version is
  released instead.
- HACS and the Marketplace install the release's zip: `hacs.json` sets `zip_release` with the file
  name `vtherm_smart_boiler.zip`, so the version Home Assistant shows is the one written in the
  zip. The default branch stays offered as well.
- History is never rewritten on `qas` or `main` (no force pushes, no deletions).

## Checks

Every pull request runs these checks on GitHub Actions:

| Check | Runs on | Blocks a merge |
|---|---|---|
| Parts and floors – supported Home Assistant version | every pull request; pushes to `qas` and `main`; weekly; when started by hand | no; the full set needs it |
| Parts and floors – oldest supported Home Assistant version | same | no; the full set needs it |
| Tests – full set | same | yes, in `qas` and `main` |
| Documents' tests – not the full set | a pull request into `qas` that changes documents alone, and the push to `qas` after its merge | no; the full set reads it |
| Home Assistant integration check (hassfest) | same | no |
| HACS repository check | same | no |
| Early warning – newest vtherm_api | weekly, on demand, and where something newer exists upstream (see below) | no |
| Early warning – newest Versatile Thermostat and SmartPI | same | no |
| Early warning – newest VTherm Dashboard SDK | same | no |

- Each of the two "Parts and floors" checks gathers the parts of its Home Assistant version,
  which run side by side. One part holds lint (`ruff`), formatting, types (`mypy`) and the core
  tests without Home Assistant. The other tests are dealt into equal parts, each part taking
  every N-th test (six parts today; the number is `PARTS` in `scripts/ci_select.py`, each part
  asks the script for its `K/N`, and `tests/parts.py` does the dealing). The check passes only
  when all the parts did. Then it checks the coverage floor over all the parts: every module at
  least 95 % with branches, the config and options flows 100 %. The Home Assistant version tested
  is in each part's summary, its slowest tests in its log.
- The parts and the documents' tests run on GitHub's free ARM machines (`ubuntu-24.04-arm`): four
  tests run side by side there and two on the x64 machines, so the slowest part takes about half
  the time (measured over five runs). The page, the browser tests, the early warnings and the small
  jobs stay on x64 (`ubuntu-latest`); the page and the browser gain nothing on ARM.
- Each part hands on what it collected and what it kept. The run passes only where those records
  are of the right number of parts and add up to every test, once. So a slip in the number cannot
  leave tests unrun behind a green result.
- The number of parts is looked at at each regular release's bookkeeping, from the last ten green
  full runs on pull requests into `qas`. Where the median wait is over 9 minutes and a part is
  the slowest job in most of them, one part more is proposed. Where the median slowest part is
  under 4 minutes, one part fewer. The number changes only with the owner's approval; the
  decision is kept in
  [`plan-w52-six-parts.md`](docs/en/development/plans/plan-w52-six-parts.md).
- "Tests – full set" reports the whole: both Home Assistant versions with their floors, the page
  and the page in a browser (two jobs). It is the one check the rulesets of `qas` and `main`
  require. It needs the two checks above, which still run and report. For a change to documents
  alone it passes where "Documents' tests – not the full set" passed, and its summary says the
  full set did not run.
- The Boiler page has its own job, "The Boiler page": its tests, its types, and its built files
  checked against its source. "The Boiler page in a browser" is two jobs side by side, one for
  each suite (`npm run e2e -- dashboard` and `npm run e2e -- page`): the plugin in the VTherm
  Dashboard, and the page's views, in a headless browser. The test checks pass only when the page's
  job and both browser jobs did.
- A run does not always test. There are three cases:
  1. A pull request into `qas` that changes documents alone, and the push to `qas` after its
     merge, run little or nothing. This holds for a pull request into `qas` and for the push to
     `qas` after its merge; into any other branch the full set runs. A pull request from `qas`
     into `main` always runs or confirms, whatever it changes.
     - Pictures alone (under `docs/images/`: `.png`, `.svg`, `.jpg`, `.jpeg`, `.gif`, `.webp`),
       added or changed, run no test. The test checks still report, green at once, and the
       hassfest and HACS checks still run.
     - Documents alone run the documents' tests only, in about two minutes (an estimate, until
       measured), in the job "Documents' tests – not the full set", on one Home Assistant
       version. They are Markdown under `docs/<language>/`, `README.md`, `README.pl.md`,
       `CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md` and `CHANGELOG.md`, added or changed,
       with or without pictures. The documents' tests are the lines
       `python scripts/ci_select.py document-tests` prints:
       `tests/test_docs.py`, which reads every Markdown document (links, anchors, the maps, the
       board, the Polish twins' headings, the names the user guide must hold), the tests of the
       settings' texts, the device templates and the guide's hot-water examples, and the
       changelog's one test. The run leaves no marker and starts no early warning. So the pull
       request from `qas` into `main` right after a documents merge has no marker to confirm,
       and runs the full set itself. A pull request's checks belong to the base it was opened
       against, and GitHub starts no new run when only the base is changed. So a pull request is
       never re-pointed at `main`: one into `main` is always opened new, from `qas`.
     - Anything else in the change runs the full set: a test file too (also
       `tests/test_docs.py`), a translation, the device template under `docs/`, a Markdown
       file in a code folder, or a document deleted, renamed or turned into a symbolic link.
  2. Code that a full run already passed is confirmed, not tested again. A run in which every job
     tested and passed leaves a marker for that exact code, kept 7 days. A run that only
     confirmed leaves no new marker, so the 7 days count from the run that tested. A later run on
     the very same code — the push after a merge, or the pull request that takes the same code one
     branch further — starts every job. Each job that tests Python installs its packages as
     always, and skips its lint, types and tests only where it installed exactly the packages the
     earlier run tested with; if any package differs, that job tests again. The page's job
     and the two browser jobs skip their steps on the marker. The run's summary names the run that
     tested. Any doubt runs the tests.
  3. Everything else runs the full set.
- A pull request into `main` must come from `qas`. From any other branch the test checks fail
  with "main takes pull requests from qas only".
- An early warning tests this integration against the newest releases of the projects it works
  with: `vtherm_api`, Versatile Thermostat with SmartPI, and the VTherm Dashboard SDK. Its failure
  is not a fault of the pull request: it says that something upstream changed and needs a look. A
  small job, "Newer releases upstream?", compares the newest releases with the versions this
  repository pins. An early warning runs only where its own differs. This is checked on a pull
  request from `qas` into `main` (from any other branch the run is refused and nothing runs), on a
  run that confirms (it found a marker), and when started by hand. Every one of them runs on the
  weekly schedule, and when started by hand with the input `early_warnings` set to `always`. Where
  the comparison itself fails or is cut short, every early warning runs. The two that run every
  test run them in the same parts as the two "Parts and floors" checks, each part a check of
  its own. No job gathers those parts, so each part checks its own record right after its tests:
  that it is a part of the split and kept at least one test.
- The early warnings stay on the x64 machines, where the parts no longer run. So once a week every
  test also passes on x64, but on the supported Home Assistant version only; the oldest version is
  not run there. A red early warning may come from a newer release upstream or from the x64
  machine. Look at the versions its log prints. Where they are the pinned ones and the parts
  passed on ARM for the same commit, it is the machine or a test that fails now and then. Where
  they are newer, look upstream first.
- Besides the two "Parts and floors" checks and "Tests – full set", a pull request shows each part
  as a check of its own (for example "Supported Home Assistant – part 2 of 6", "Oldest supported
  Home Assistant – core"), "The Boiler page", "The Boiler page in a browser – dashboard" and
  "The Boiler page in a browser – page", and three small ones: "What to run" (decides which of
  the three cases applies), "Full set passed" (leaves the marker) and, where it applies, "Newer
  releases upstream?". Only "Tests – full set" must be green to merge.
- A newer commit on a pull request cancels the runs the commit before it started; pushes, the
  weekly runs and runs started by hand are never cancelled.
- Merging into `qas` needs `Tests – full set` green and the branch up to date with `qas`; it
  needs no approval. Merging into `main` needs the same check green and the repository owner's
  approval, and only the owner merges. `main` takes pull requests from `qas` only.

## Before a pull request

- Python 3.14; `core/` holds pure logic with no Home Assistant imports.
- Start a change with a test that shows the problem; every new mechanism also gets a test with an
  unknown, missing or `None` input.
- Always, whatever changed (a change to documents alone too): the repository's guard tests. These
  tests read files all over the repository — the plugin's modules, the documents, the
  translations — so a change in any file can break them, even a file they never import or name.
  They take about 12 seconds:
  `python -m pytest -q -n auto tests/test_vt_boundary.py tests/test_vtherm_names.py tests/test_translations.py tests/test_settings_texts.py tests/test_docs.py tests/test_journal_units.py "tests/test_ci_select.py::test_lane_guard_finds_nothing_in_the_real_repository" "tests/test_release.py::test_imported_integrations_are_declared" "tests/test_deploy.py::test_the_fault_injector_is_never_part_of_the_release" "tests/test_deploy.py::test_no_test_runs_the_real_script_itself"`.
  Where Python changed, add them to the line that runs the test files your change touches, under
  the same coverage measure. A new test that reads the whole tree is added to this list by hand,
  here and in `CLAUDE.md`: nothing checks the list.
- Run only what else your change touches. You need not run the whole test suite on your machine: the
  pull request runs every test once, on both Home Assistant versions, on the tree to be merged.
  Running it twice only costs time. For a change to Python:
  - `ruff check .`, `ruff format --check .` and `mypy`;
  - the core tests without Home Assistant, measuring coverage:
    `python -m pytest -q -n auto -p no:homeassistant --disable-socket --allow-unix-socket --cov --cov-report= --cov-fail-under=0 tests/core`
  - the test files your change touches, and the ones that name a module you changed (find them
    with `grep -rl "<module>" tests/`), added to the same measure:
    `python -m pytest -q -n auto --cov --cov-append --cov-report= --cov-fail-under=0 <those files>`
  - each module you changed, against its floor:
    `python -m coverage report --include="*/vtherm_smart_boiler/<path>.py"`. The floor is 95 %
    with branches, and 100 % for `config_flow.py`. Read the percentage, not the exit code: the
    exit code uses 95 % for every file. A fully covered module is not listed; "skipped due to
    complete coverage" means it is at its floor. "No data to report" means none of the tests you
    ran touched it. Part of the tests never covers more than the whole set, so a module at its
    floor here is at its floor in the full run on the Home Assistant version you test with.
    GitHub also checks the oldest supported version, where it can differ. A module below its
    floor needs more of its tests run, or new tests.
- A change to the Boiler page (`frontend/`): `npm test` and `npm run build` there, commit the
  built files under `custom_components/vtherm_smart_boiler/frontend/`, and run
  `tests/test_frontend.py` for the built page. If you changed a view or the drawing, also run the
  page's browser tests: `npm run e2e` in `frontend/`.
- A translation: `tests/test_translations.py`, `tests/test_settings_texts.py` and
  `tests/integration/test_e2e_fixtures.py`.
- A workflow, a ruleset or `scripts/ci_select.py`: `tests/test_release.py` and
  `tests/test_ci_select.py`. The deploy script: `tests/test_deploy.py`.
- A change that makes a test, a script, the simulator, the J4 runner or the page's sources name a
  document or a picture of the repository they did not name before: the lane guard's test on
  the real repository is among the guard tests above, so it runs in any case. It refuses code
  that names a document unless its test file is among the documents' tests (`DOCUMENT_TESTS` in
  `scripts/ci_select.py`) or the guard's own list excuses it, with its reason; and any code but
  the link check that reads a picture under `docs/images/`. A test that reads a document and is
  left out of that list would not run for a change to documents alone. The guard's other tests
  run with `tests/test_ci_select.py`, where the guard itself changes
  (`python -m pytest -q tests/test_ci_select.py -k lane_guard`).
- Documents only: the documents' tests, the very list GitHub runs for such a change. Give the
  lines `python scripts/ci_select.py document-tests` prints to `python -m pytest -q -n auto`
  (both through `scripts/env.sh`); it takes about 20 seconds on a developer's machine. Also run any
  other test that names the document: check with `grep -rl "<the file's name>" tests/`. A change
  that touches several of these: each that applies.
- Every user-visible text goes through `translations/en.json`, with the same keys in every other
  language.
- No installation-specific data (entity IDs, device names, one house's values) in code, defaults,
  tests or docs: every input is picked by the user in the configuration form.
- Do not copy, adapt or translate code from other applications; describe what you need and
  write it anew.

By contributing you agree that your contribution is licensed under the GNU Affero General Public
License v3.0 only (AGPL-3.0-only), the project's license.
