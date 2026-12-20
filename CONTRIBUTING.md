# Contributing

This integration controls a home's heating: a bug means a cold house or a boiler that starts
every minute. Changes are therefore small, tested and reviewed before they reach a boiler.

## Branches

| Branch | Holds | How changes arrive |
|---|---|---|
| your own branch (`feature/…`, `fix/…`; the maintainer's automation uses `claude/…`) | one change | your commits |
| `dev` | integrated work | pull requests from working branches, merged once the checks pass |
| `qas` | the state under test on a test Home Assistant | pull requests from `dev` only, approved and merged by the repository owner |
| `main` (default) | the released code and its documentation: every release is tagged here | pull requests from `qas` only, approved and merged by the repository owner |

- Nobody pushes to `dev`, `qas` or `main` directly: every change starts on its own branch and
  moves `branch → dev → qas → main` through pull requests.
- Open every pull request against `dev` (not the default branch `main`). Pull requests against
  `qas` or `main` from other branches are closed. A contributor's pull request into `dev` is
  reviewed and merged by the repository owner; the maintainer's automation merges only its own.
- Releases (tags `v*` and GitHub releases) are made by the repository owner only, from `main`.
  Each release carries the report of the tests its version passed, `docs/en/testing/reports/<version>.md`,
  filed in `dev` after the release (`docs/en/testing/reports/README.md`).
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
  maintainer files the bookkeeping in `dev`, documents only: `[Unreleased]` moved under the
  version, the test report renamed, the maps and plans updated. A beta or a release candidate takes
  its notes from `[Unreleased]` too and gets no bookkeeping.
- A mistake found after publication is the owner's to fix: the notes with `gh release edit`, the
  zip with `gh release upload --clobber`. A wrong tag is never moved; the next patch version is
  released instead.
- HACS and the Marketplace install the release's zip: `hacs.json` sets `zip_release` with the file
  name `vtherm_smart_boiler.zip`, so the version Home Assistant shows is the one written in the
  zip. The default branch stays offered as well.
- History is never rewritten on `dev`, `qas` or `main` (no force pushes, no deletions).

## Checks

Every pull request runs these checks on GitHub Actions:

| Check | Runs on | Blocks a merge |
|---|---|---|
| Tests – supported Home Assistant version | every pull request; pushes to `qas` and `main`; weekly; when started by hand | yes |
| Tests – oldest supported Home Assistant version | same | yes |
| Tests – full set | same | not yet |
| Home Assistant integration check (hassfest) | same | no |
| HACS repository check | same | no |
| Early warning – newest vtherm_api | weekly, on demand, and where something newer exists upstream (see below) | no |
| Early warning – newest Versatile Thermostat and SmartPI | same | no |
| Early warning – newest VTherm Dashboard SDK | same | no |

- The two test checks gather five parts run side by side for their Home Assistant version — lint
  (`ruff`), formatting, types (`mypy`) and the core tests without Home Assistant; then the other
  tests in four equal parts, each taking every fourth test (`--part 1/4` … `--part 4/4`, in
  `tests/parts.py`) — and pass only when all five did. Then they check the coverage floor over
  the five: every module at least 95 % with branches, the config and options flows 100 %. The
  Home Assistant version tested is in each part's summary, its slowest tests in its log.
- "Tests – full set" reports the whole: both Home Assistant versions with their floors, the page
  and the page in a browser. It will become the one required check, in place of the two above; for
  now the rulesets still ask for those two.
- The Boiler page has its own job, "The Boiler page": its tests, its types, and its built files
  checked against its source. "The Boiler page in a browser" is a job of its own too: the page's
  views and the plugin in the VTherm Dashboard, in a headless browser. The test checks pass only
  when both did.
- A run does not always test. There are three cases:
  1. A pull request into `dev` or `qas` that changes only documents no test reads tests nothing.
     The test checks still report, green at once, and the hassfest and HACS checks still run. A
     pull request from `qas` into `main` always runs or confirms, whatever it changes. Those
     documents are the files under `docs/<language>/development/`, `docs/<language>/testing/` and
     `docs/<language>/technical/`, `docs/images/`, `docs/<language>/README.md`, `README.md`,
     `README.pl.md`, `CLAUDE.md`, `CONTRIBUTING.md` and `devenv/README.md`. Any other file runs
     the tests, as a test reads it — `CHANGELOG.md`, `LICENSE`, the user guide and the
     specification among them.
  2. Code that a full run already passed is confirmed, not tested again. A run in which every job
     tested and passed leaves a marker for that exact code, kept 7 days. A run that only
     confirmed leaves no new marker, so the 7 days count from the run that tested. A later run on
     the very same code — the push after a merge, or the pull request that takes the same code one
     branch further — starts every job. Each job that tests Python installs its packages as
     always, and skips its lint, types and tests only where it installed exactly the packages the
     earlier run tested with; if any package differs, that job tests again. The page's two jobs
     skip their steps on the marker. The run's summary names the run that tested. Any doubt runs
     the tests.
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
  test run them in the same five parts as the test checks, each part a check of its own.
- Besides the three "Tests – …" checks, a pull request shows each part as a check of its own (for
  example "Supported Home Assistant – part 2 of 4", "Oldest supported Home Assistant – core"),
  "The Boiler page" and "The Boiler page in a browser", and three small ones: "What to run"
  (decides which of the three cases applies), "Full set passed" (leaves the marker) and, where it
  applies, "Newer releases upstream?". Today only the two "Tests – … Home Assistant version"
  checks must be green to merge.
- A newer commit on a pull request cancels the runs the commit before it started; pushes, the
  weekly runs and runs started by hand are never cancelled.
- Merging into `dev` needs both test checks green and the branch up to date with `dev`; merging
  into `qas` or `main` needs both test checks green and the repository owner's approval, and only
  the owner merges. Neither asks for the branch to be up to date: `qas` takes pull requests from
  `dev` only and `main` from `qas` only, and each merge leaves an empty merge commit the source
  branch would otherwise have to take back first (the owner's change, 2026-10-12).

## Before a pull request

- Python 3.14; `core/` holds pure logic with no Home Assistant imports.
- Start a change with a test that shows the problem; every new mechanism also gets a test with an
  unknown, missing or `None` input.
- Run, as CI does: `ruff check .`, `ruff format --check .`, `mypy`, the core tests
  (`python -m pytest -q -p no:homeassistant --disable-socket --allow-unix-socket tests/core`)
  and the others (`python -m pytest -q --ignore=tests/core`); add `-n auto` to run them on every
  CPU (pytest-xdist), as CI does. A change to the Boiler page (`frontend/`): `npm test` and
  `npm run build` there, and commit the built files under
  `custom_components/vtherm_smart_boiler/frontend/`.
- Every user-visible text goes through `translations/en.json`, with the same keys in every other
  language.
- No installation-specific data (entity IDs, device names, one house's values) in code, defaults,
  tests or docs: every input is picked by the user in the configuration form.
- Do not copy, adapt or translate code from other applications; describe what you need and
  write it anew.

By contributing you agree that your contribution is licensed under the GNU Affero General Public
License v3.0 only (AGPL-3.0-only), the project's license from the version after 0.2.3.
