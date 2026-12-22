# Plan W49 — A lane for changes to documents alone

Status: where this item stands is on [the board](../plan.md).

Plainly: a pull request into `qas` that changes documents alone runs one small job on GitHub —
the tests that read documents — instead of the whole test set. We call that small job "the lane".
It takes about 2 minutes, not 10 to 11. The push after its merge does the same. Nothing reaches
`main` without the whole set. A run that passed every test leaves a "marker": a stamp that says
"this exact code passed every test". The lane leaves none, so the pull request from `qas` into
`main` tests the whole set itself where the last change into `qas` was documents. Nothing of the
plugin changes.

This plan **proposes to reverse the owner's DC-D10 (a)** of 2026-12-20
([`plan-dc-docs-corrections.md`](plan-dc-docs-corrections.md), DC-D10). There the owner chose "a
change to documents alone runs the whole set, about 7 minutes" over "(b) a small job of its own".
Only the owner can reverse it: until W49-Q1 is answered, DC-D10 (a) stands. The numbers changed
since: 10 to 11 minutes measured, not 7, and about every fourth pull request.

## Start here

The owner answered W49-Q1 to W49-Q4 on 2026-12-22 (✅, below): (a), (a), (b), (a). It is built
third: the owner agreed to the order W48, W52, W51, W49 (W50 is closed unbuilt) and then held
W51 until W52 is measured, so W49's pull request opens once W52's is merged. W49.1 to W49.5
are built (✅). Next: W49.6 — the checks, the pull request, and the measure of the first lane
run, which is the next pull request that changes documents alone.

## Why

The owner asked on 2026-12-22 how GitHub's tests ran since W37 and what could still be better,
then: "analysis and a plan are needed for every variant that changes the approach". This is one
of five such plans (W48 to W52).

Measured from GitHub's API, 2026-12-20 18:00Z to 2026-12-22 20:21Z (the main session's lists in
`.tmp/ci-usage/`; each number below checked against `runs.tsv` and `prfiles/<n>.tsv`):

- Of the 19 pull requests merged into `qas` after DC5 (#572 to #590), five changed documents
  alone (#576, #577, #578, #585, #587). Two more changed documents, `CHANGELOG.md` and
  `tests/test_docs.py` (#574, #575). Each of the seven ran the whole set: 578 to 658 s of waiting
  (9.6 to 11.0 min), 3569 to 4228 s of job time.
- Before DC5, three pull requests of documents no test read (#565, #569, #570) ran nothing: 46 to
  63 s of waiting, four jobs of about 30 s in all.
- The repository is public: minutes cost nothing. What costs is the wait. One pull request is
  open at a time (`CLAUDE.md`, the Git rule), so each documents' pull request holds the next one
  for 10 minutes.

## Facts

Verified on `qas` 08f3334a (file:line) unless a run id, a pull request or a page is named.

1. **What a run does is decided in one place**: `scripts/ci_select.py` `select()` l.223-260. Today
   a pull request into **any base but `main`**, and a push to `qas` with no marker, are "documents
   only" where `documents_only(files)` holds (l.247-248, l.256-257); everything else runs the whole
   set or confirms it. A pull request into `main` is never "documents only" (l.238-246); a push to
   `main` neither (l.259). The owner's switch `CI_FULL_SET_EVERYWHERE` comes first (l.228-229).
2. **"Documents only" today is pictures alone, and it runs nothing**: `NO_TEST_READS` l.42-49 (one
   pattern, `docs/images/…` with six picture types); `documents_only()` l.192-205 refuses an empty
   or malformed list, odd segments (`""`, `.`, `..`) and any path outside the list.
3. **Deleted, renamed and retyped files run the whole set**: `_changed_files()` l.896-933
   (`--no-renames`; any path not added or modified, or any git error, gives no list). It reads
   names only: an **added** symbolic link (mode 120000) or gitlink (mode 160000) counts as a plain
   addition.
4. **A pull request that changes `scripts/ci_select.py` runs the whole set**, never judged by its
   own copy: `.github/workflows/tests.yml` l.161-169.
5. **The required check reports "documents only" as a pass with no test**: `verdict()`
   l.563-577; job `full-set` l.494-527; its name `Tests – full set` is the one the rulesets
   require (`.github/rulesets/qas.json` l.50, `main.json` l.53). `qas` is strict: a pull request
   must hold `qas`'s newest commit to merge (`qas.json` l.47).
6. **A base change runs no test.** The workflow listens to `pull_request` with no `types`
   (`tests.yml` l.47-53). "By default, a workflow only runs when a `pull_request` event's activity
   type is `opened`, `synchronize`, or `reopened`" (docs.github.com, "Events that trigger
   workflows", read 2026-12-22); a base change is the `edited` action ("…or the base branch of a
   pull request was changed", docs.github.com, "Webhook events and payloads", read 2026-12-22).
   **Assumed, not seen**: that the green check on the head commit still counts for the new base.
   So a stacked pull request X→Y (Y holding code not yet in `qas`, X documents only) could pass
   the "documents only" path today, have its base changed to `qas`, and bring Y's code in with no
   test run. The hole exists today for pictures; a lane open to every base would widen it.
7. **Only a run that tested everything writes a marker**: job `marker` l.535-540
   (`run == 'true'`, every job success); `build_marker()` l.606-677. The early warnings — runs
   against the newest VT, SmartPI, `vtherm_api` and dashboard SDK, to hear early of a change
   upstream — start only where `run` is true and a marker was found, or into `main`, or by hand,
   or on the schedule (job `upstream` l.595-602).
8. **A marker vouches for its exact tree only.** W37 left "a look-back across documents" out on
   purpose: "a wrong list could then let a change reach `main` untested; without it, none can"
   (`plan-w37-ci-stages.md` l.1467-1468; the rule l.494-506; notes
   `research/2026-12-19-ci-analysis/README.md` l.271-272). So where documents were merged into
   `qas` last, its tree has no marker and the pull request into `main` runs the whole set itself
   (`CLAUDE.md`, the Git rule).
9. **The tests that read documents** (searched in `tests/`, `frontend/src`, `frontend/e2e`,
   `scripts`, `sim`, `devenv/j4` for document names and paths; docstrings and comments left out):
   - `tests/test_docs.py`: every tracked Markdown file (links, anchors, the maps, the boards, the
     twins' headings, the guide's names — and the translations, l.45, check 4), and that a linked
     picture exists (l.1-25, l.135-191);
   - `tests/test_settings_texts.py` l.85-94: the user guide's "Options and risks" anchor;
   - `tests/test_device_templates.py` l.1522-1548: the cards in `device-connections.md` must be
     the device files;
   - `tests/integration/test_guide_hot_water.py` l.40-41 and
     `tests/integration/test_guide_hot_water_routes.py` l.48-49: the user guide's hot-water YAML
     run as written against the real plugin (a wrong example could raise the hot water step by
     step, l.1-7);
   - `tests/test_release.py` l.2080-2100, the one test
     `test_the_changelog_is_ready_for_the_next_release`: the real `CHANGELOG.md` (the file's other
     changelog tests write their own in a temporary repository);
   - `tests/test_device_template_example.py` l.26: `docs/<language>/specification/
     device-template.yaml`, through the plugin's loader — a YAML file, not Markdown.
   Named but not read: `tests/integration/test_config_flow.py` l.1374, l.8053 (an expected
   address); `tests/test_deploy.py` l.3259 and `tests/test_release.py` l.616, l.4743-4769
   (files of a temporary repository); `devenv/j4/run.py` l.77 (the name of the results file it
   writes into `research/`). The page's sources and its browser tests read no document. Outside
   the tests, `scripts/release.py` reads `CHANGELOG.md` (l.52, l.333) at a tag.
10. **Tests also read the tests' own sources**: `tests/test_deploy.py` l.3893-3901 (N8: no test
    runs the real deploy script) scans every `tests/**/*.py`; the drift guard in
    `tests/test_ci_select.py` (l.4797-4948) scans `tests`, `frontend/src`, `frontend/e2e`,
    `scripts`, `sim` and `devenv/j4`. The drift guard is a test that fails where code reads a file
    the selection says no test reads; it finds such reads by their path strings, heuristically.
11. **The documents' test is not light under the shared set-up.** `tests/test_docs.py` imports
    only the standard library and `pytest` (l.27-40), but `tests/conftest.py` l.20 imports
    `custom_components` and its autouse fixture `_device_files_read` (l.76-88) runs for every test
    outside `tests/core`: it imports `control_config` and reads the shipped device files through
    `device_template_loader.load_templates()` (l.387), which uses `probatio` (l.53) and Home
    Assistant's YAML loader (l.422). `pyproject.toml` l.43 puts `--dist worksteal` (pytest-xdist)
    in every run. So any job that runs it installs the test environment with Home Assistant.
12. **Installing that environment is quick**: `.github/actions/test-env/action.yml` (Python 3.14,
    uv with its cache, the `ha` group under Home Assistant's constraints, VT and SmartPI by their
    release commits) took 13 to 16 s in runs 51100863506 and 51049736780.
13. **What ships**: the release zips `custom_components/vtherm_smart_boiler/` alone
    (`scripts/release.py` l.54; `hacs.json` `zip_release`). No document is in it. The plugin's
    menus link the user guide on GitHub (`config_flow.py` l.2017), which
    `tests/test_settings_texts.py` checks (fact 9).
14. **Tracked documents** (`git ls-files`): under `docs/`, Markdown, 13 PNG pictures and the two
    `device-template.yaml`; outside it, `CHANGELOG.md`, `CLAUDE.md`, `CONTRIBUTING.md`,
    `README.md`, `README.pl.md`, `devenv/README.md`. No other Markdown file is tracked.
15. **The owner's earlier decisions this touches**: DC-D10 (`plan-dc-docs-corrections.md`
    l.254-277): (a) decided, "about 7 minutes"; (b) "a small job of its own"; (c) the test run
    locally only. DC5.4 (l.671-675) built (a): the list became the pictures alone. W37-Q4 (a)
    (`plan-w37-ci-stages.md` l.1036-1047) put `CHANGELOG.md` in the whole set on purpose, and with
    it changed W36-Q3 (b): the bookkeeping after a release waits for the whole set.
16. **The local rule** already runs the documents' tests before such a pull request (`CLAUDE.md`,
    "Local tests", "Documents only"; `CONTRIBUTING.md` l.164-166).

Assumed, to be measured in W49.6: the lane's tests take under a minute on GitHub's two workers
(`tests/test_docs.py` and `tests/test_settings_texts.py` are part of 727 guard tests timed at 14 s
on this machine; the device-card, guide and changelog tests were not timed); the lane's whole
run waits about 2 minutes (the runs that ran nothing waited 46 to 63 s; the lane adds one job).

## What "documents alone" is

Only for a pull request whose base is `qas`, and for a push to `qas` with no marker. Every path
changed must match one line below, in full, as an added or modified regular file. One path outside
it; a deleted, renamed or retyped path; an added link or gitlink; or any doubt — runs the whole
set (facts 2, 3).

| Path | Runs | Why |
|---|---|---|
| `docs/images/…/<name>.png` (and `.svg`, `.jpg`, `.jpeg`, `.gif`, `.webp`), alone | nothing, as today | a test only checks that a linked picture exists, which an added or changed picture cannot break |
| `docs/<two-letter language>/…/<name>.md` | the lane | read only by tests (fact 9); ships nothing (fact 13) |
| `README.md`, `README.pl.md`, `CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md` | the lane | no code reads them; `tests/test_docs.py` checks their links |
| `CHANGELOG.md` | W49-Q2 | read by `scripts/release.py` at a tag, and by one test |
| `tests/test_docs.py` | W49-Q3 | a test, and other tests read the tests' sources (fact 10) |
| `docs/<language>/specification/device-template.yaml` | the whole set | read through the plugin's loader; users copy it as a device file |
| `LICENSE` | the whole set | rare; W37-Q4 (a) left it there |
| translations (`translations/*.json`, `frontend/translations/*.json`) | the whole set | code reads them at run time |
| `hacs.json`, `manifest.json`, device files, `pyproject.toml`, `.github/**` | the whole set | shipped, or read by code or CI |
| any other `.md` (under `custom_components/`, `frontend/`, `tests/`, `sim/`, `.github/`, `devenv/j4/`) | the whole set | in a code folder; `custom_components/` ships in the zip |

Pictures together with Markdown run the lane.

## Analysis

Four variants, the measured week's numbers (19 pull requests since DC5).

**(1) The lane** (DC-D10 (b)). A documents-only pull request into `qas` runs a job "Documents'
tests" with the tests of fact 9, on the supported Home Assistant version, and the required check
passes only where that job did. No marker, no early warning.
- Saves: about 8 to 9 minutes of waiting on each such pull request — 5 of 19 (#574 and #575 stay
  in the whole set under W49-Q3 (b)): about 40 minutes of waiting over the two days measured.
- Costs: a pull request from `qas` into `main` opened right after a documents merge tests the
  whole set itself, about 10 minutes instead of 2 (fact 8; W49-Q4). A broken document still
  shows in its own pull request.
- Could go wrong: (i) code taken for a document reaches `qas` — the test Home Assistant's source —
  with only the documents' tests run. Prevented by the base rule (only into `qas`), the strict list
  above, whole-path matches, the refusals of facts 2 and 3 and of links, "any doubt runs the whole
  set", the rule that a change to the list's own script runs the whole set (fact 4), and tests at
  every boundary (W49.2). Even then it could not reach `main`: the lane writes no marker, so `main`
  only takes a tree a whole run passed. (ii) A test that reads a document is missing from the
  lane's list: the break shows at the next whole run, on another change. A cost, not a risk to
  `main`; a guard test keeps the list true (W49.2).

**(2) Back to the list before DC5**, the documents' test run locally only (DC-D10 (c)). The
development, testing and technical documents, the maps, the READMEs, `CLAUDE.md`,
`CONTRIBUTING.md` and `devenv/README.md` run nothing on GitHub; the guide, the specification and
the changelog run the whole set (W37-Q4 (a)).
- Saves: the whole 10 minutes, but only where no specification or guide changed: 2 of the 7
  (#585, #587). #576 to #578 changed `references.md` under the specification.
- Costs: the list says "no test reads" while `tests/test_docs.py` reads them all — the drift
  guard must be told to look away from it. A broken link or board row merges unseen and fails the
  next whole run, someone else's change, or the release's.
- No workflow change.

**(3) The lane, plus a marker carried over documents.** As (1); in addition, a run on a tree that
differs from a marked tree only by lane documents, whose lane passed, confirms instead of testing.
- Saves: on top of (1), about 8 minutes at a release whose last merge was documents.
- Could go wrong: the lane's list becomes a safety matter: one path wrongly taken for a document
  lets that change reach `main` untested — what W37 ruled out on purpose (fact 8). It needs the
  most delicate new code: finding the earlier tree, proving the difference, combining two runs'
  evidence. Releases are rare; the saving is small.

**(4) Do nothing** (DC-D10 (a), as today). Every documents' pull request waits 10 to 11 minutes,
about every fourth pull request, and holds the next one for as long. Nothing to build, nothing new
to go wrong — but the hole of fact 6 stays open for pictures (W49.1's base rule can be built alone
if the owner wants it closed anyway).

| | (1) lane | (2) list before DC5 | (3) lane + carried marker | (4) as today |
|---|---|---|---|---|
| Wait, documents-only pull request | about 2 min | 1 min for 2 of 7, 10 min for 5 | about 2 min | 10–11 min |
| `qas`→`main` after a documents merge | whole set, about 10 min | whole set | confirms, about 2 min | confirms |
| A broken document is seen | in its own pull request | at a later change, for most | in its own pull request | in its own |
| A wrong list costs | a later round | a later round | code in `main` untested | — |
| To build | script, tests, workflow (one grant) | script, tests | as (1) and the look-back | nothing |

**Recommended: (1).** It takes almost all the waiting away and keeps W37's promise that nothing
reaches `main` untested.

## Decided without a question, and why

- **"Documents only" holds for a pull request into `qas` alone** (fact 6). Any other base runs
  the whole set, pictures included. A pull request between work branches is rare; this closes the
  base-change hole, whether or not GitHub keeps the old check.
- **Pictures alone keep running nothing** (fact 2, DC5.4): the lane would gain nothing for them.
- **Deleted, renamed and retyped files still run the whole set** (fact 3), and so does an added
  link (mode 120000) or gitlink (160000), read from `git diff --raw`: a test outside the lane may
  read the old name, and a link is not a document.
- **One Home Assistant version in the lane**, the supported one: the documents' tests do not
  depend on the version, and the whole set runs on both before `main`.
- **The lane writes no marker and starts no early warning** (fact 7): the jobs `marker` and
  `upstream` keep their conditions. A newer VT or SmartPI is then first tested at the next push
  with a marker, by hand, or on Monday's schedule. (The push after #587, run 51103503373, ran the
  VT and SmartPI early warning, 545 s; nobody waited for it, as the next pull request can open
  during a push's run.)
- **The list lives in `scripts/ci_select.py`**, not in the workflow: a change to it runs the whole
  set (fact 4) and needs no `workflow` scope.
- **Today's drift guard is replaced**, not kept beside the new guard: once Markdown is in the
  lane's list, a guard that fails on any read of a listed path would fail on
  `tests/test_settings_texts.py`, `tests/test_device_templates.py` and the others. The new guard
  (W49.2) asks the opposite: every code that names a document is in the lane's tests, or excused.
  For pictures it keeps today's promise: no code but the link check reads one.

## Decisions for the owner

### ✅ W49-Q1 Which variant

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: the lane. DC-D10 (a) is reversed.

- (a) **The lane** — variant (1). It reverses DC-D10 (a).
- (b) Back to the list before DC5, the documents' test locally only — variant (2).
- (c) The lane plus a carried marker — variant (3). It reverses W37's "no look-back".
- (d) Nothing changes — variant (4); this plan is closed unbuilt.

**Recommended: (a).** About 8 minutes back on every fourth pull request, nothing in `main`
untested. (b) saves on 2 of 7 only and hides breaks; (c) puts `main` at the mercy of a list.

### ✅ W49-Q2 The changelog

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: `CHANGELOG.md` in the lane with its
one test. W37-Q4 (a) is reversed for the changelog.

- (a) **`CHANGELOG.md` in the lane**, with the one test that reads the real file. This reverses
  W37-Q4 (a) for the changelog (fact 15), and gives back what W37-Q4 took from W36-Q3 (b): a
  release's bookkeeping — documents and the changelog — no longer waits for the whole set, about
  2 minutes, not 10.
- (b) A change to `CHANGELOG.md` runs the whole set, as W37-Q4 (a) decided.

**Recommended: (a).** The changelog ships nothing (fact 13); `scripts/release.py` reads it only at
a tag on `main`, and `main` gets only trees a whole run passed.

### ✅ W49-Q3 The documents' own test file

**Decided** (the owner, 2026-12-22): **(b)**, as recommended: any change to a test runs the whole
set.

- (a) `tests/test_docs.py` changed with documents (or alone) goes through the lane, which then
  also runs Ruff and the two guards that read the tests' sources (fact 10).
- (b) **Any change to a test runs the whole set**: a test is not a document.

**Recommended: (b).** Other tests read the tests' own sources as their input (fact 10): under (a)
the lane must run them too, or a changed test file reaches `qas` without them — and the next
local "documents only" run would execute it on a machine that holds the test bench's access data.
A test file changes far less often than a document (2 of 19 pull requests), so (b) costs little.

### ✅ W49-Q4 A release right after a documents merge

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: the pull request from `qas` into
`main` runs the whole set itself.

- (a) **The pull request `qas`→`main` runs the whole set itself**, about 10 minutes, as
  `CLAUDE.md` says today for that case.
- (b) Claude starts a whole run on `qas` by hand before asking for a release, so the pull request
  confirms (W37's note, `plan-w37-ci-stages.md` l.505-506; not in `CLAUDE.md`).

**Recommended: (a).** No new step to forget; it happens only at a release, and the same run writes
the marker the push to `main` confirms by. (b) also starts the early warnings by hand.

Each answer holds nothing else up: under (d) of W49-Q1 the other four plans stand alone.

## Steps

All in one pull request into `qas`, sent when all of it is done (the owner, 2026-12-21). It
changes `scripts/ci_select.py`, so its own run is the whole set (fact 4).

- **W49.1** ✅ `scripts/ci_select.py` — the coder.
  - `select()`: "documents only" and the lane only for a pull request whose base is `qas`, and a
    push to `qas` with no marker; any other base runs the whole set.
  - `NO_TEST_READS` stays (pictures alone: nothing). A new `DOCUMENTS`: full-match patterns for the
    table's "the lane" rows, and `CHANGELOG.md` under W49-Q2 (a). The language folder is two
    lower-case letters. A new `lane_only(files)` with the refusals of `documents_only()` (fact 2):
    every path in `NO_TEST_READS` or `DOCUMENTS`, at least one in `DOCUMENTS`.
  - `_changed_files()` also reads `git diff --raw` and gives no list where any path's new mode is
    120000 or 160000.
  - The selection's outputs become four, exactly one true: `documents_only` (nothing),
    `documents` (the lane), `refused`, `run`; `gate` reads four.
  - `DOCUMENT_TESTS`, each entry a path relative to the repository: `tests/test_docs.py`,
    `tests/test_settings_texts.py`, `tests/test_device_templates.py`,
    `tests/integration/test_guide_hot_water.py`, `tests/integration/test_guide_hot_water_routes.py`
    — each run whole —, and under W49-Q2 (a) the node id
    `tests/test_release.py::test_the_changelog_is_ready_for_the_next_release`.
  - A command `document-tests`: prints the list, one per line; exits 1, printing nothing, where
    the list is empty, holds a duplicate or an odd segment, names a file the checkout lacks (for a
    node id, the part before `::`), or names a test the file does not define (a top-level
    `def test_…` of that name, read with `ast`, never imported).
  - `verdict()`: `documents` passes only where the job `documents` reports `success`
    (`--documents-result`); any other value fails, its message naming the documents' tests.
    `documents_only` passes as today. With `run`, the documents' result is not read. `select()`'s
    and `gate`'s messages say "the documents' tests, not the full set".
  - The module's docstring and comments.
- **W49.2** ✅ `tests/test_ci_select.py` — the test writer, from this plan (list under "The
  tests"); the drift guard replaced by the lane's guard.
- **W49.3** ✅ `tests/test_release.py`, the wiring of `tests.yml` — the test writer.
- **W49.4** ✅ `.github/workflows/tests.yml` — the main session; one push with the owner's
  `workflow` scope, granted for it and taken back at once.
  - `select`'s outputs gain `documents`.
  - A job `documents`, named "Documents' tests – not the full set": `needs: select`,
    `if: needs.select.outputs.documents == 'true'`, `timeout-minutes: 10`; checkout;
    `./.github/actions/test-env` with `group: ha`; then
    `python scripts/ci_select.py document-tests > .tmp/document-tests.txt` (its failure fails the
    step), the list into the step's summary, and `python -m pytest -q -n auto` on it. No coverage,
    no artifact.
  - The per-version jobs and `full-set` pass `documents` to `gate` and `verdict`; `full-set`'s
    `needs` gains `documents`, and `verdict` gets `--documents-result`.
  - The header's "What a run does" paragraph.
- **W49.5** ✅ The documents (below) — the docs writer; `CLAUDE.md` by the main session.
- **W49.6** The main session: the local checks once — `tests/test_ci_select.py`,
  `tests/test_release.py`, `tests/test_docs.py` (W49.5 changes documents it reads), Ruff,
  `mypy --python-version 3.12 scripts/ci_select.py`, and the lane's own list timed here; the pull
  request; its whole run; the merge. Its own run is the whole set (fact 4), so the job `documents`
  first runs on the next documents-only pull request. A broken lane fails closed — the required
  check goes red: it costs a run and lets nothing through. That first lane run is measured
  (below).

**The forms, pinned for the writers** (the main session, 2026-12-22; the coder, the two test
writers and the workflow's author work side by side and must meet here):

- `Selection` gains the field `documents` (the lane), read by its name: exactly one of
  `documents_only` (pictures alone: nothing runs), `documents`, `refused` and `run` is true.
  `select(event, files, marker_ok, switch)` keeps its arguments. The lane's reason holds the
  words "the documents' tests, not the full set"; pictures alone keep the reason "documents only".
- `DOCUMENTS` and `DOCUMENT_TESTS` are tuples of text beside `NO_TEST_READS`;
  `lane_only(files)` answers true or false as `documents_only(files)` does.
- `document_tests(root, entries=DOCUMENT_TESTS)` gives the checked list, or `None` where it is
  bad; `root` is the checkout's folder. The command `python scripts/ci_select.py document-tests`
  takes no option, reads the current folder as the checkout and the module's `DOCUMENT_TESTS` as
  it is when called, prints one entry per line and exits 0; on a bad list it prints nothing on
  standard output, says why on standard error and exits 1.
- The command `select` prints a line `documents=true` or `documents=false` beside the other three.
- `gate(selection_result, outputs)` answers `documents_only`, `documents`, `refused`, `run` or
  `broken`; `outputs` holds the four names `documents_only`, `documents`, `refused`, `run`, and a
  missing one is `broken`. The command `gate` takes `--documents=` beside `--documents-only=`,
  `--refused=` and `--run=`, prints `outcome=<answer>` and exits 0 for `documents_only`,
  `documents` and `run`, 1 for `refused` and `broken`.
- `verdict(selection_result, outputs, results)` reads the job's result as `results["documents"]`;
  the command `verdict` takes it as `--documents-result=` and the fourth output as `--documents=`.
  Where the lane passed its message is "documents only: the documents' tests passed — the full set
  did not run"; where it did not, the message names "the documents' tests".
- In `tests.yml`: `select`'s outputs gain `documents: ${{ steps.select.outputs.documents }}`. The
  job's id is `documents`, its name `Documents' tests – not the full set`, with `needs: select`,
  `if: needs.select.outputs.documents == 'true'` and `timeout-minutes: 10`. Its steps: the
  checkout; `uses: ./.github/actions/test-env` with `group: ha`; one step that runs
  `python scripts/ci_select.py document-tests > .tmp/document-tests.txt`, writes that list into
  the step's summary, reads it with `mapfile -t tests < .tmp/document-tests.txt` and runs
  `python -m pytest -q -n auto "${tests[@]}"`. The step named "What the run was to do" (both
  versions) and the step "The full set's verdict" pass `--documents="$DOCUMENTS"`, with
  `DOCUMENTS: ${{ needs.select.outputs.documents }}` in their `env`; the verdict's step also
  passes `--documents-result="$DOCUMENTS_RESULT"`, with
  `DOCUMENTS_RESULT: ${{ needs.documents.result }}`, and `full-set`'s `needs` holds `documents`.
- The lane's guard lives in `tests/test_ci_select.py`, as the drift guard does. Every one of its
  tests has `lane_guard` in its name, and the one on the real repository is
  `test_lane_guard_finds_nothing_in_the_real_repository`: the local guard list of `CLAUDE.md`
  and `CONTRIBUTING.md` (W48) names it in place of the drift guard's test (W49.5).

## The tests

Each asserts the outcome at the selection's level: which jobs run, and whether the required check
passes. A wrong answer here means code in `qas` with only the documents' tests run, or none.

**The changed files** (`documents_only`, `lane_only`, `select`):
- Positive: each "the lane" row alone, and many together, with or without pictures, in a pull
  request into `qas` and a push to `qas` with no marker; the same path twice; pictures alone
  still nothing.
- Negative, the base: the same lists in a pull request into a work branch, into `dev`, with an
  empty or missing base — the whole set, pictures alone included.
- Negative, wrong form: no list, an empty one, a string, bytes, a number, a nested list, `None`
  inside; a path with a space before or after, a line break, `./`, `//`, `..`, a leading `/`, a
  backslash; `.MD`, `Docs/`, `docs/EN/`, `docs/eng/`, `docs/x.md` (no language), `docs/en/.md`, a
  trailing `/`, `.md.py`, `.mdx`; `readme.md`, `README.pl.md.bak`.
- Negative, not a document: `device-template.yaml` under `docs/`, `LICENSE`, every translation
  file, `hacs.json`, `manifest.json`, a device file, `pyproject.toml`, `.github/workflows/tests.yml`,
  `scripts/ci_select.py`; a Markdown file under `custom_components/`, `frontend/`, `tests/`,
  `sim/`, `.github/` and `devenv/j4/`; `tests/test_docs.py`, `tests/test_docs_more.py`,
  `tests/core/test_docs.py`; under W49-Q2 (b) `CHANGELOG.md`.
- Negative, mixed: a document with one code path, in either order; a document with an empty path.
- Negative, the change itself (a temporary git repository, as the existing tests do): a deleted
  document, a renamed one, one turned into a link; a link added at a document's path (mode
  120000); a gitlink added there (mode 160000); an unknown or all-zero `before`, no base, a git
  error — the whole set.
- Negative, the event: documents into `main` (from `qas`: the whole set or a confirmation; from
  elsewhere: refused); a push to `main`; a push to `qas` with a marker (it confirms); the
  schedule; by hand; an unknown event; the switch on — never the lane.

**The outputs and the verdict**:
- Positive: `documents` and the job `documents` `success` — passes, saying the full set did not
  run; `documents_only` passes as today.
- Negative: `documents` with `failure`, `cancelled`, `skipped`, empty, missing or `Success` —
  fails; the selection failed, no output true, or two true (each pair of the four) — fails; `run`
  with every job but one successful and `documents` `success` — fails; `run` all successful with
  `documents` `skipped` — passes; refused with `documents` `success` — fails.

**The command `document-tests`**: positive — the real list, each entry's file present and each
node id's test defined, exit 0. Negative — an empty list, a duplicate, an odd segment, a missing
file, a node id whose file exists but defines no such test, a node id with an empty name after
`::`: exit 1, nothing printed.

**The lane's guard**, in place of today's drift guard. Fact 9 was found by search, and today's
guard would not find all of it: it matches whole path strings, and
`ROOT / "docs" / language / "user-guide/user-guide.md"` leaves only `user-guide/user-guide.md`
(read from `tests/test_ci_select.py` l.4839-4875, not run). The new guard is broader on purpose:
any code string — a constant, a piece of an f-string, a joined path — that ends in `.md` or a
picture type, has `docs` as a path segment, or is one of the top-level documents' names.
- Positive, the real repository: each test file with such a string is in `DOCUMENT_TESTS` or in a
  short list of files that name a document without reading it, each with its reason (fact 9's
  "named but not read", `devenv/j4/run.py` among them; `tests/test_device_template_example.py`,
  as its YAML is not in the lane); outside the tests, `scripts/release.py` names one, with its
  test in the lane (W49-Q2 (a)) or excused (W49-Q2 (b)); no code but the link check reads a
  picture.
- Negative, made-up trees: an unlisted test that reads `ROOT / "docs" / lang / "x.md"`,
  `f"docs/{lang}/x.md"`, `ROOT / "README.md"`, or `CONTRIBUTING.md` joined to the root; a page
  test that reads `docs/en/x.md`; a script that reads `CLAUDE.md`; a test that reads a picture's
  bytes — each found. A mention in a docstring or a comment, and a listed file — not found. An
  excused file with no reason, a listed test that no longer names a document, a listed file that
  is gone — each found.
- What it does not see, and what that costs: a shell script or a workflow that starts to read a
  document (it scans `.py`, `.ts`, `.tsx`, `.js`, `.mjs` only), and a path held in a constant
  imported from another module (as `test_docs.BOARD`). Either makes one documents-only change run
  too few tests; the break shows at the next whole run, and nothing reaches `main` untested.
  As built (the code's critic, 2026-12-22), two more: a node id in the list counts its whole
  file as listed, so another test of `tests/test_release.py` that came to read a real document
  would not be flagged; and the guard scans `tests/`, `frontend/src/`, `frontend/e2e/`,
  `scripts/`, `sim/` and `devenv/j4/`, not `frontend/scripts/`, `frontend/preview/`,
  `frontend/vite.config.ts`, `.github/actions/` or `custom_components/` (none reads a document
  today). The cost is the same.

**The wiring** (`tests/test_release.py`):
- Positive: the job `documents` exists with its name, `needs: select` and exactly its `if`; it uses
  the test environment with the `ha` group, runs the list from `document-tests` and fails on an
  empty one; `full-set` needs it and passes its result; the required check's name is unchanged.
- Negative: `documents` uploads nothing and writes no marker; `marker`, `upstream`, `parts`,
  `page` and `browser` keep `run == 'true'`, so a lane run starts none of them.

## Risks

- **Code taken for a document** — the one that matters. Answered by the base rule, the strict
  list, whole-path matches, the refusals of facts 2 and 3 and of links, fact 4, and the negative
  tests above. And `main` only takes a tree a whole run passed (fact 7).
- **A test that reads a document left out of the lane**: the break shows at the next whole run, on
  another change, which then fails for a reason not its own. The guard keeps the list; the
  measure below counts such cases.
- **The required check is named "full set" but did not run it**: its summary says "documents
  only: the documents' tests passed — the full set did not run", and the job's name says so.
- **A release waits 10 minutes** after a documents merge (W49-Q4).
- **An early warning comes later** after a documents merge.
- **A failure only on the oldest Home Assistant version**: seen at the next whole run, never in
  `main`.
- **A pull request re-pointed at `main`** (the code's critic, 2026-12-22; fact 6 the other way
  round): a documents-only pull request into `qas` passes the lane, and its base is then changed
  to `main`. No run starts, `main`'s check is not strict
  (`.github/rulesets/main.json`), and the refusal "main takes pull requests from qas only"
  never runs, so the lane's green check would stand for a tree no whole run passed (assumed, not
  seen: that the old check still counts). The hole exists today for a whole run into `qas` and
  for pictures; the lane widens it to every document. Not closed here: only the owner merges
  into `main`, and `CLAUDE.md` now says a pull request is never re-pointed at `main`. Closing
  it in the workflow (`pull_request` with the `edited` activity, read only for a base change)
  is an item of its own, with the owner's `workflow` scope.

## How it is measured after

For one week, or the first 20 pull requests into `qas`, from GitHub's API as in `.tmp/ci-usage/`:
- the lane's runs: count, median wait (expected about 2 minutes), and that each ran only `select`,
  `documents`, the two per-version jobs and `Tests – full set`;
- the pushes after a lane merge: their wait, and that none wrote a marker;
- whole runs that fail within a day of a lane merge on a test that reads a document: expected none
  (one means the list missed a test);
- pull requests `qas`→`main` that tested in full because documents were merged last: count, wait.

## How it is taken back

- At once, with no push: the owner sets the repository variable `CI_FULL_SET_EVERYWHERE` to `true`
  (fact 1): every run is the whole set again.
- For good: a pull request that empties `DOCUMENTS` (the script only; its own run is the whole
  set), or that puts `tests.yml` back (the owner's scope for that push).

## Beside the other four

- **W48** (quick guard tests in the local set) and W49 both change `CLAUDE.md` "Local tests" and
  `CONTRIBUTING.md`'s list of checks. The later one rewrites its bullet over the earlier's. W48's
  local set and W49's `DOCUMENT_TESTS` overlap (`tests/test_docs.py`,
  `tests/test_settings_texts.py`) but stay two lists: one local, one GitHub's.
- **W50** (an early warning once per upstream release) changes the job `upstream` and
  `compare-upstream`; W49 leaves both alone, and its lane starts no early warning. Both change
  `tests.yml` and `scripts/ci_select.py`, in different places.
- **W51** (the tests without Home Assistant or the plugin in a part of their own): fact 11 bears on
  it — under the shared `tests/conftest.py`, `tests/test_docs.py` and the other such files load the
  plugin's device files with Home Assistant's YAML loader. W51 changes the parts and `PARTS`; W49
  does not.
- **W52** (six parts): the parts' matrix and `PARTS`; no overlap but the header comment and
  `full-set`'s `needs`.
- Each is its own pull request with its own `workflow` grant; none needs another. Order:
  W48 first (no workflow), then any; the later one re-reads `full-set`'s `needs`, `gate`'s and
  `verdict`'s outputs, the header comment and `CLAUDE.md` "Local tests" before it edits them.

## What does not change

The plugin, its zip and its tests of control; the whole set on every other pull request into
`qas` and its cost; pictures alone into `qas` running nothing; the marker, its 7 days and the
package check; the pull request into `main` (never the lane); the early warnings' rules; Validate;
the rulesets and the required check's name; the deploy and J4. The frozen plans
`plan-dc-docs-corrections.md` and `plan-w37-ci-stages.md` keep their text; this plan records what
the owner's answers reverse.

## Docs to change

- `CLAUDE.md` (the main session): "Local tests", the "Documents only" bullet (the lane; the local
  command `scripts/env.sh python -m pytest -q` on `scripts/env.sh python scripts/ci_select.py
  document-tests`) and the drift-guard bullet (the lane's guard); the Git rule's sentence on a
  `qas` with no marker ("pictures alone were merged into it last") gains documents.
- `CONTRIBUTING.md` (English only): "A run does not always test", case 1 (only into `qas`; the
  lane); the local checks' "Documents only".
- `docs/en/technical/technical.md` and `docs/pl/technical/technical.md`: one sentence on the lane
  beside the CI paragraph (l.1284-1293 in English).
- `docs/en/development/plan.md` and `docs/pl/development/plan.md`: W49's row; one sentence in
  "Test environment".
- No changelog entry: no user sees a change.

## J4 impact

None. J4's runner reads `devenv/j4/`, the three `frontend/e2e/` modules DB1 loads and the
instance's `deployed.txt` (`CLAUDE.md`, the test Home Assistant's code); W49 changes none of
them, and `scripts/deploy_test.sh` names `ci_select.py` only in a comment (l.444). The change is
covered by its tests (W49.2, W49.3) and by the measure above.

## Out of scope

- A marker carried over documents, unless W49-Q1 is answered (c).
- Deletes and renames in the lane; the oldest Home Assistant version in the lane; a lighter
  install for the lane (it waits for W51, if built).
- Noticed, for its own item: the release notes link the guide's `#2-installation`
  (`scripts/release.py` l.49), and no test checks that anchor against the guide
  (`tests/test_release.py` l.977 checks the text only).
- W48, W50, W51, W52.
