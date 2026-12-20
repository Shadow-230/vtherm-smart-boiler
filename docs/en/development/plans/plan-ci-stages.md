# Plan W37 — From a work branch to a release, each test run once

Status: planned 2026-12-19; rewritten 2026-12-20 after the owner dropped `dev` (O7–O11);
approved by the owner 2026-12-20, the answers to W37-Q1 … W37-Q8 recorded (O12, O13). What may
start now: W37.1, W37.2 and W37.3 (the owner's go-ahead covered them); every 🔒 stop still holds.
Built through the flow of `CLAUDE.md` ("Building a step with subagents"), each step its own pull
request. It holds nothing up. Nothing here touches control: no code of the plugin changes, only
the branches and when its tests run. History once built: only the ✅ of a finished step is added.

What W37 gives, plainly: three branches instead of four — a work branch per change, `qas`,
`main`. A finished change runs the whole test set once, in its pull request into `qas`, about 6–7
minutes as today. After that the same code is not tested again where nothing it depends on has
changed: the way to `main` only confirms, in about a minute, that this very code passed, its
packages resolve as they did, and VT, SmartPI, `vtherm_api` and the dashboard SDK have no release
other than the pins; otherwise the full set runs again. The owner no longer approves each step
into `qas`; the owner's word still starts every test on the test Home Assistant, and `main` and
the tag stay the owner's.

## Where this comes from

- The owner's words below.
- The analysis: `research/2026-12-19-ci-analysis/README.md` (six passes; a later pass corrects an
  earlier one), with `inventory.tsv` and `qas-promotions.txt` beside it. The first version of this
  plan (a light test set on `dev`) is in git, commit f9bc3e48.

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
  full run (W37-Q2, O12; as the main session reads it: the same resolved packages, and no release
  of VT, SmartPI, `vtherm_api` or the dashboard SDK other than the pins).
- **D9** The early warnings only where upstream differs (W37-Q3 (a)); documents turned round
  (W37-Q4 (a)); D4's check covers both kinds of test, and "the same version" means the same commit
  and tree (W37-Q5 (a)).
- **D10** `qas` is the next version in the making; the owner defines what goes into it, with no
  hard block (W37-Q6, O12, O13).
- **D11** `dev` deleted at once at the switch (W37-Q7 (b)); the required checks renamed (W37-Q8
  (b)). The local rule waits for its later stop.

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
    same tree can install other versions on another day. uv (docs.astral.sh, CLI reference):
    `uv pip compile` resolves without installing and writes the resolved list; it takes `--group`,
    `-c`, `--python-version` and `--python-platform`; `uv pip install --dry-run` "resolve[s] the
    dependencies and print[s] the resulting plan" without installing.
16. **Where the owner's word on the next version is recorded**: `plan-0.3.md` "Releases after
    0.2.5" (l.60 on, the owner, 2026-12-15) names each coming release with its items; `CLAUDE.md`
    ("Where to continue") points to it ("which item goes where"). A pull request names no release
    (`CLAUDE.md`, the Git rule).

Assumed:

- **A1** A `tests/conftest.py` hook for the worker count is loaded before xdist asks it; 4 workers
  on 2 physical cores make a part 25–35 % faster (expected from SMT, not measured).
- **A2** A job with `actions: read` may list artifacts, read runs (with their `run_attempt`) and
  download an artifact's content, a fork's token included.
- **A3** The 7 days are a further guard for what the fingerprint does not see: the runner's image,
  uv's own version, packages fetched outside the resolution.
- **A4** A repository variable reaches every run, and one that cannot read it behaves as if unset;
  `actions/upload-artifact` with `overwrite: true` replaces a first attempt's artifact on a re-run.
- **A5** A dry resolution moves whenever the install would: both use uv's resolver on the same
  groups and constraints, the first step of the install aside (fact 15); and uv resolves for
  Python 3.14 from the selection job without installing that Python. Where they part, the
  fingerprint may miss a change; the 7 days bound it.
- **A6** Home Assistant's `package_constraints.txt` is fixed for a pinned Home Assistant version
  (it ships inside the released package, which PyPI does not let change).

Literature: none applies. W37 sets no value and no rule of control and adds no option a user
sees; scope §3, principles 11–14 (`docs/en/specification/scope.md` l.75-174) are not touched.

## The new arrangement

| Stage | What | Tests | Who |
|---|---|---|---|
| work branch (`claude/<topic>`, `feature/…`) | one function or fix | none by itself; by hand: the touched area's checks locally, the full set on GitHub (`gh workflow run tests.yml --ref <branch>`) | Claude |
| pull request into `qas` | finished changes for the next version, as the owner defines it (D10) | the full set once, on the tree merged (strict); documents no test reads: none | Claude merges once the whole run has finished, `Full set passed` included |
| `qas` | the next version in the making; the source of the test Home Assistant | its push confirms | the owner's word starts a test |
| pull request `qas`→`main` | D4: the very code that passed | confirms in about a minute; names the `qas` state the test Home Assistant ran | the owner approves, merges |
| `main` | code ready for a release (D6) | its push confirms; weekly the full set and every early warning | — |
| tag on `main` | the release (D5) | `release.yml`, unchanged | the owner |

"Confirms" means, here and below: a marker for this exact tree (next section), packages that
resolve as they did then, and no release of VT, SmartPI, `vtherm_api` or the dashboard SDK other
than the pins (D8). Any of the three missing → the full set, as if no marker existed.

### What each event runs

| Event | Runs | The required check(s) report |
|---|---|---|
| pull request, base not `main`, only documents no test reads (W37-Q4) | nothing | "documents only" |
| pull request into `main` whose head is not this repository's `qas` | nothing | fail: "`main` takes pull requests from `qas` only" (D6) |
| any other pull request | confirms; else the full set, then its marker | "passed in full by run <link>, <date>", or the result |
| push to `qas` | confirms; else, where only such documents changed since `before`, nothing; else the full set | as above, or "documents only" |
| push to `main` | confirms; else the full set | as above |
| by hand | the full set and its marker; early warnings `if-newer` (default) or `always` | the result |
| schedule (on `main`, fact 7) | the full set; every early warning | the result |

Wherever upstream has a release other than the pins, a run that would have confirmed runs the full
set and the early warnings that differ. Until the switch a pull request into `dev` is "any other
pull request": its tree is new, so it runs the full set as today, and `dev`→`qas` confirms. After
it, a pull request into `qas` behaves the same way: W37.4's header and conditions name no branch
but `qas` and `main`, so the switch changes no workflow file. Each push that changes the workflow
needs its own grant of the `workflow` scope. **Two pushes by design** (W37-Q8 (b)): W37.4, and
W37.8, which removes the two old check names once the rulesets require the new one; each reviewed
locally first, and every other fix to the workflow needs a further grant. A pull request into
`main` is never "documents only" (D4), and it comes from `qas` only: one whose head is a work
branch, or a fork's `qas`, fails (`CONTRIBUTING.md` l.17-18 already says such pull requests are
closed).

### The required check (W37-Q8 (b))

As the main session proposes, for the owner to confirm at the stop before W37.4: **one** required
check, `Tests – full set`, in place of the two. It reports the full set's result on both Home
Assistant versions with their floors, the page and the browser; or "passed in full by run …"; or
"documents only"; or the refusal. The jobs per version stay visible as jobs. Three steps, so no
merge is ever blocked: (i) W37.4 adds it beside the two old ones, all three reporting on every run;
(ii) at the switch (W37.6) the owner, who edits `qas`'s ruleset anyway, requires the new name in
`qas`'s and `main`'s rulesets instead of the old two; (iii) W37.8, a second workflow push, removes
the old two. Below, "the required check" means all three until (iii).

### How a later run knows this exact code passed

Kept from the first version, as reviewed. A job `Full set passed` runs only in a run that itself
ran the full set — never in one a marker confirmed (else the 7 days would renew themselves), never
in a documents-only run — and only where the required checks succeeded; the early warnings and
Validate are not part of it. It uploads `full-set-<tree>` (`git rev-parse HEAD^{tree}`: tree,
commit, run, `run_attempt`, event, date; per Home Assistant version the packages' fingerprint and
the constraints file it was made with, below), kept 7 days, `overwrite: true` (A4). A later run looks
the name up (`GET /repos/{owner}/{repo}/actions/artifacts?name=full-set-<tree>`) and accepts a
marker only where `expired` is false, `created_at` is under 7 days old and not in the future,
`workflow_run.repository_id` and `head_repository_id` are both this repository's (a fork's run
fails it), the run is this workflow (`path` = `.github/workflows/tests.yml`), and the marker's
`run_attempt` equals the run's current one, read with the run (A2) — so a later "re-run all jobs"
that fails, or any later attempt that wrote no marker, refuses it: the full set. The tree holds
the workflow, the pins and every test, so an old marker never vouches for a new arrangement. Every
checkout keeps GitHub's default ref (in a pull request, the merge).

### "The dependencies had no update" (D8, as the main session reads O12)

Two checks, beside the marker; either failing means the full set, never a confirmation:

- **What the tests were installed with.** Per Home Assistant version, the full set's run writes a
  fingerprint into its marker: the SHA-256 of the sorted `name==version` lines that `uv pip compile
  --group test --group <group> -c <constraints> --python-version 3.14 --python-platform
  x86_64-unknown-linux-gnu --no-header --no-annotate` prints — the same groups and constraints the
  install uses (fact 15) — with the constraints file itself, read from the installed Home
  Assistant. A confirming run downloads the marker, runs the same command with that constraints
  file (fixed for the pinned Home Assistant, A6; the tree pins its version), nothing installed,
  and accepts only an equal fingerprint (A5). A resolution that fails, prints nothing readable, or
  a marker without a fingerprint → the full set. Cost, an estimate: `setup-uv` with its cache and
  two resolutions, about 10–20 s warm and up to a minute cold, on top of the confirmation's minute.
  This replaces the 7 days' old reason (packages below the pins drifting).
- **The watched dependencies.** Where VT, SmartPI, `vtherm_api` or the dashboard SDK has a release
  other than the pin (the early warnings' comparison), nothing is confirmed: the full set runs, and
  the early warnings that differ with it (D9). What it costs: between an upstream release and the
  pull request that moves the pins ("always the newest", `CLAUDE.md`), every event on the way to
  `main` runs the full set — about 45 job-minutes each and 7 minutes of waiting — plus the early
  warnings, about 37 job-minutes each (estimate from fact 6).

The 7 days stay as a further guard (A3). The pushes to `qas` and `main` confirm under the same
conditions; a push to `qas` after a merge of only documents no test reads runs nothing.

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
- A marker older than 7 days (`qas` held long by a test on Home Assistant) is refused: the full set.

**Fail safe.** Any doubt runs the full set: no marker, an API error or an answer it cannot read, a
git error, no `before` commit, a marker from a fork, another workflow, expired or too old, a
fingerprint missing or different, a resolution or an upstream comparison that failed. The
selection job has `actions: read` and `contents: read` only; the workflow keeps `contents: read`,
never `pull_request_target` or `workflow_run`. A confirmed run's summary names the run that tested.

**The owner's switch.** A repository variable `CI_FULL_SET_EVERYWHERE`, set by the owner to `true`,
makes every run the full set with no marker check — today's behaviour, back without a workflow
push. Unset, empty or `false`: the normal selection; any other value counts as `true` (A4).

### The early warnings

A small job compares the newest releases with the pins: `vtherm-api` on PyPI against
`pyproject.toml`; VT's and SmartPI's newest release commits against
`.github/actions/test-env/action.yml`; the dashboard SDK on npm against
`frontend/package-lock.json`. Each runs where its newest **differs** from the pin (a release
withdrawn upstream too) or the comparison fails — on pull requests into `main`, on any run that
would otherwise have confirmed (D8), and by hand (W37-Q3 (a)); every one on the schedule and by
hand with `always`. It blocks nothing and never counts for the marker. Claude's
run by hand at a session's start, where the last is over 7 days old, moves from `dev` to `qas`.

### Where the choice lives

`scripts/ci_select.py`, beside `scripts/release.py`; pure functions with unit tests in
`tests/test_ci_select.py`:

- `documents_only(files)` — the one list of documents no test reads; `files` is `None` where the
  diff could not be read;
- `select(event, base, head, files, marker_ok, upstream_differs, switch)` → four outputs, exactly
  one `true`: `documents_only`, `confirmed`, `full_set`, `refused` (a pull request into `main`
  whose `head` is not this repository's `qas`); `confirmed` only where `marker_ok` and not
  `upstream_differs`;
- `accept_marker(artifact, run, repository_id, now, fingerprints)` — `fingerprints` the fresh
  resolution's per version, `None` where it failed;
- `fingerprint(compiled)` — the sorted, normalised `name==version` lines' SHA-256;
- `differs(pins, newest)` and `pins_from(pyproject, action, lock)` → one output per early warning;
  the manual run's `early_warnings` input, any value but `if-newer`, counts as `always`;
- a drift guard in its tests: `tests/`, `frontend/src`, `frontend/e2e`, `scripts/`, `sim/` and
  `devenv/j4` scanned for a path into the "no test reads" list (also built from parts). Heuristic,
  not what safety rests on: a wrong list only delays a finding.

A thin `main` does the git and HTTP calls and prints each output as exactly `true` or `false`. It
runs on the runner's Python before `setup-python`: the standard library only; the lint step runs
`mypy --python-version 3.12 scripts/ci_select.py`, as `ast.parse` checks syntax only. The two
resolutions run in the selection job as a step of their own (`setup-uv`, `uv pip compile`), their
output handed to the script. No path table, no second set of jobs: today's full-set jobs, each
with a job-level `if` on `full_set`. Every required job — `Tests – full set`, and the two old
ones until W37.8 — keeps `if: always()` (today's, l.227-231), because GitHub counts a skipped
required job as passed; it checks its jobs: `full_set` → each `success`; `confirmed` or
`documents_only` → each `skipped`; `refused` → it fails with its message; the selection job not
`success`, or its outputs not exactly one `true` → it fails, as the documentation gate does today
(l.248-251).

## Steps

Each small enough for one agent; each leaves the required check(s) reporting; each says its
measure and its undo. The cheapest and safest first; the mechanism measured in today's three
branches; only then the switch. The main session reads the measures with `gh`.

- **W37.1** The 4-worker trial (test writer): a hook in `tests/conftest.py`,
  `@pytest.hookimpl(optionalhook=True)` (pytest refuses an unknown hook without xdist), answers
  `pytest_xdist_auto_num_workers` with `os.process_cpu_count()` where `GITHUB_ACTIONS` is `true`
  (fact 9, A1); if kept, W37.4 writes `-n logical` into the commands and the hook goes. Measure:
  at least 6 runs with 4 workers (the pull request's and 5 re-runs, about 270 job-minutes once)
  against the 2-worker runs of the same week; kept where the parts' median test-step time falls
  15 % or more, with no new failure and no test near its 300 s limit; unclear → not kept. Undo:
  revert.
- ✅ **W37.2** The coder's guard (main session, as W36.0 did for `scripts/release.py`; done
  2026-12-20): `scripts/ci_select.py` added to the coder's paths in
  `.claude/agents/hooks/sb_guard.py`, its checks in `test_sb_guard.py` (355 of 355 pass),
  `CLAUDE.local.md`'s table brought up to date. It names `scripts/ci_select.py` only. Undo: the
  line removed.
- **W37.3** `scripts/ci_select.py` (coder, on Opus — it decides what is tested before code reaches
  a house) and `tests/test_ci_select.py` (test writer, from this plan); unused by CI yet. Undo:
  revert.
- 🔒 **Stop**: the owner confirms the new check's name (W37-Q8 (b)) and grants the `workflow` scope
  for W37.4's push, taking it back at once.
- **W37.4** The first workflow push, reviewed locally first (main session; the workflow tests by
  the test writer, same pull request): the job `What to run` with its two resolutions, the marker
  with its fingerprints, `Full set passed`, the required check `Tests – full set` beside the two
  old ones, the early warnings' comparison and events, the `workflow_dispatch` input, the switch,
  the 3.12 mypy step, `-n logical` if W37.1 kept it, a new header naming no branch but `qas` and
  `main` (no "last word"; the schedule as it runs).
  `validate.yml`, `release.yml`, the rulesets unchanged. Beside it: `pyproject.toml` l.38-39;
  `CLAUDE.md`'s early warnings and release step 3; `CONTRIBUTING.md` "Checks". Its own run is the
  full set (`.github/` changed). Undo: the owner sets the switch; a revert under a new grant.
- **W37.5** Measure in today's layout, at least 5 days with at least two promotions into `qas` and
  one into `main`: the way to a release's job-minutes (3917 a week today, fact 6), the owner's wait
  at `dev`→`qas`, every confirmation checked by hand against `git rev-parse <ref>^{tree}`, the
  resolutions' seconds, and how often a fingerprint or an upstream release forced the full set.
  Reported to the owner; nothing changes.
- 🔒 **Stop**: the owner says the switch may go ahead, and when. The go-ahead covers explicitly
  Claude's merge of step 3's pull request — the one that rewrites the rule allowing that merge.
- **W37.6** The switch, at a moment when `dev` and `qas` hold the same tree (right after a
  promotion, no pull request open):
  1. The owner changes `qas`'s ruleset to what `dev`'s is today, its `name` too: no `update` rule; a
     pull request with 0 approvals, no code-owner review, no last-push approval; the required
     check, strict; no deletion, no force push (facts 2–4). In `qas`'s and `main`'s rulesets the
     owner requires `Tests – full set` instead of the two old names (W37-Q8 (b), step (ii)).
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
- **W37.7** Under W37-Q5 (a), the deploy records what it put on the test Home Assistant (main
  session: the coder's guard refuses `scripts/deploy_test.sh`, and that stays, as the script
  reaches the test Home Assistant; its tests by the test writer; the code critic reviews it as any
  code): the commit, its tree, and whether the deployed paths had uncommitted changes, printed and
  kept beside the instance (fact 14). Its dry run shows the record. Undo: revert.
- 🔒 **Stop**: once both rulesets require `Tests – full set`, the owner grants the `workflow` scope
  for W37.8's push, taking it back at once.
- **W37.8** The second workflow push (main session; the workflow tests by the test writer): the two
  old required jobs removed (W37-Q8 (b), step (iii)), and their names from `CONTRIBUTING.md`. Its
  own run is the full set. Undo: a revert under a new grant, after the owner has required the old
  names again.
- 🔒 **Stop** (O2: the local tests after GitHub): after a week of W37.6, the owner picks the local
  rule (W37-Q8, still open).
- **W37.9** The local rule as picked (main session for `CLAUDE.md`, docs writer for
  `CONTRIBUTING.md`).

## For the owner

The owner answered every question on 2026-12-20 (O12, O13); the options stay as they were offered.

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
session reads it (D8): (a) with 7 days, and a confirmation only where the packages resolve as they
did (the fingerprint) and no watched dependency has a release other than its pin; either failing →
the full set ("The dependencies had no update", above).

### W37-Q3 ✅ The early warnings

- (a) **Where upstream differs from the pin**: on pull requests into `main` and by hand; every one
  weekly.
- (b) As (a), and on every pull request into `qas` where upstream differs: earlier notice, but
  until the new release is pinned every change shows a red (not required) check.
- (c) As today: every pull request into `qas` and `main`, whatever upstream did.

With the pins at the newest, (c) repeats the pinned run (fact 6). **Recommended and decided: (a)**
(the owner, 2026-12-20); with W37-Q2's answer, a run that would have confirmed runs them too
where upstream differs.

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

### W37-Q8 ✅ The required checks' names; the local rule (open, later)

- Names: (a) keep both — on a confirmed run both name the run that tested the code; nothing for
  the owner to change; (b) **rename them** — three steps so no merge is blocked, a second workflow
  push and grant. Recommended: (a). **Decided: (b)** (the owner, 2026-12-20): one check,
  `Tests – full set`, as proposed in "The required check" — the name for the owner to confirm at
  the stop before W37.4.
- The local rule (after its stop, O2; not answered yet, 🔒): (a) **ruff, format, mypy, the core
  tests, the changed test files and those importing a changed module, with those modules'
  coverage against their floors** (a subset's coverage is never above the whole run's: reaching
  the floor is enough; falling short means running more); never the full suite locally; (b) as today; (c) only ruff, format, mypy and
  the core tests. (b) repeats GitHub; (c) sends every slip there (16 of 28 failed pull requests
  failed on the floor, the oldest version or the committed page). **Recommended: (a).**

## The tests

None reaches control: W37 changes no code of the plugin. CI's equivalent of a control outcome,
asserted by every negative test: doubt never makes less run, and a required check never passes for
a job that did not pass.

`tests/test_ci_select.py` (W37.3, from this plan; the script imported by path, as
`tests/test_release.py` does with `release.py`):

Positive:
- A pull request into `qas` (or `dev`, or another branch) with code: no marker → the full set; a
  marker for its tree → confirmed; only documents no test reads → documents only.
- A pull request into `main` from this repository's `qas`, documents no test reads included → the
  marker or the full set, never documents only.
- A push to `qas`: a marker → confirmed; none and only such documents since `before` → documents
  only; none and code → the full set. A push to `main` → the marker or the full set.
- By hand → the full set, early warnings as the input says; the schedule → the full set and every
  early warning.
- `CHANGELOG.md`, `LICENSE`, `docs/pl/specification/device-template.yaml`, a new `notes.md` → not
  documents only (W37-Q4 (a)).
- Every output exactly `true` or `false`, exactly one of the four `true`; `accept_marker` takes a
  marker of this repository and workflow, unexpired, under 7 days, its `run_attempt` the run's
  current one, its fingerprint per version equal to the fresh one; `fingerprint` gives the same
  value for the same packages in another order or case; `differs`: equal → no warning, newer or
  older → the warning; the pins found in their files; the script parses as Python 3.12, imports
  only the standard library; the drift guard finds nothing on the real repository.

Negative (each → the full set, the warning run or a refusal; never less):
- Files: `None`; an empty list; an unknown path (`.gitignore`, `foo/bar.py`); `./` or a trailing
  space; `README.MD`; a rename from a document to code (both names count); a deleted file;
  `hacs.json`; `scripts/ci_select.py`; `.github/` in a mixture; a document no test reads beside the
  user guide.
- Event and base: an unknown event; a missing base; a push to `qas` whose `before` is missing, all
  zeros or unknown to git; base `main` with head a work branch, and with head a fork's `qas` →
  refused.
- The switch: `true`, `TRUE`, `1`, `yes` → the full set, no marker check; unset, empty, `false` →
  the normal selection.
- The marker: none; `expired`; older than 7 days; `created_at` in the future or missing; a fork's
  `head_repository_id`; another `repository_id`; no `workflow_run`; another workflow's `path`; one
  bad and one good → only the good; its `run_attempt` older than the run's current one (a later
  re-run that failed or wrote none); malformed JSON; an HTTP error or rate limit; no token.
- The dependencies: a fingerprint different for either version, missing in the marker, or the
  resolution failed (`None`, empty, unreadable) → the full set; an upstream release other than a
  pin, with a good marker → the full set and that early warning; the comparison failed → the same.
- The early warnings: a pin not found or malformed; the newest empty, unreadable or not a version;
  an unknown value of the manual run's `early_warnings` input → `always`.
- The drift guard: a test reading `docs/en/development/x.md`, or that path built from parts.

`tests/conftest.py` (W37.1): the hook answers only where `GITHUB_ACTIONS` is `true`; a run without
xdist (`-p no:xdist`) starts without a hook error. The deploy's record (W37.7): its dry run shows
the commit and tree; a tree with uncommitted changes in the deployed paths is reported so; no git
answer → the record says unknown, never a commit.

`tests/test_release.py`, the workflow tests (W37.4, W37.8):
- `Tests – full set` pinned from W37.4; the two old names present until W37.8, absent after. Every
  required job carries `if: always()` (today's has it, l.227-231, but only an upload step's is
  pinned, `tests/test_release.py` l.376), as GitHub counts a skipped required job as passed; the
  selection job failed → the required job still runs and fails; it fails where the outputs are not
  exactly one `true` or `refused` is; `full_set` → its jobs `success`, else `skipped`; the floors on
  both versions; each full-set job has a job-level `if`; no checkout sets `ref:`.
- The selection job resolves both groups with `uv pip compile` and installs nothing; the full set's
  marker carries both fingerprints and the constraints files.
- `Full set passed` only where this run ran the full set and the required checks succeeded, waiting
  for neither the early warnings nor Validate; `full-set-<tree>`, 7 days, `overwrite: true`.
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

- A finished change waits for the full set as today, about 6–7 minutes (less if the worker trial
  pays); no promise of 4 minutes (W37-Q1).
- The owner's wait at a release falls from two rounds of about 10–15 minutes (`dev`→`qas` and
  `qas`→`main` with their early warnings; the main session's figure, not measured here) to about a
  minute (plus the resolutions' 10–60 s, estimate) only where a marker under 7 days exists, the
  packages resolve as they did and upstream has no release other than the pins — otherwise the full
  set, about 7 minutes.
- A week uses at best about 30 % of today's runner time: the pull requests into `dev` (1709 of 5836
  job-minutes) moved to `qas`, plus a minute or two per confirmation and the early warnings where
  upstream changed. It leaves out the weekly full run on `main`, manual full runs, the full runs
  W37-Q4 (a) adds for the changelog and the guides, the full runs D8 adds while a package or an
  upstream release has moved, and W37.1's one-off 270 job-minutes.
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
  both rulesets.
- **The dependency check**: a fingerprint that misses a change (A5) is bounded by the 7 days; one
  that changes for no real reason costs a full run, never less testing.
- **`main` is not strict**: the rule "into `main` from `qas` only" is what keeps the tree the
  `qas`→`main` pull request confirmed the tree merged. The push to `main` still checks, and before
  the owner's tag Claude checks that push's run is green (release step 4).
- **A tag on an older commit of `main`**: `release.yml` l.33-37 checks only that the tag's commit
  is an ancestor of `main`, so it would pass. The owner's command tags `main`'s head, and that
  stays the guard (D5: the release flow unchanged); a check for the head is a possible later item.
- **A marker vouching for the wrong code**: named by the tree; this repository's runs only; 7 days;
  written only by a run that ran the full set itself; any doubt runs the full set. A wrong "no test
  reads" list delays a finding to the release's pull request, never past it.
- **4 workers on 2 cores**: timing-sensitive tests may slow or flake; measured first (W37.1).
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
  as the owner defines it, recorded in `plan-0.3.md`; ask where unsure); "Tests sized to the
  change" (l.370-377) says where the full set runs. W37.9: the local rule.
- `CONTRIBUTING.md` (English only, docs writer): "Checks" (l.55-89) at W37.4 (the new check beside
  the old two; the dependency condition) and W37.8 (the old two gone); "Branches" (l.6-22, l.44,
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
