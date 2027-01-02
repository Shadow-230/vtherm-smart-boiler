# Smart Boiler for Versatile Thermostat

Working rules, code conventions and verified facts for Claude. The documentation lives in
`docs/<language>/` (English the default, Polish beside it for every current document); the plans
are in [`docs/en/development/plans/`](docs/en/development/plans/).

**Where to continue:** the first open row of the board,
[`docs/en/development/plan.md`](docs/en/development/plan.md) — "In work" first, then "To do" in its
order. The board is the one place that says what is done, what is being built and what is left to
do; each row links its plan, and "Done" says which release each built item went out in. Inside a
plan, work goes on at its "Start here" where it has one, else at its first step without ✅ (optional
ones aside); a plan's ✅ marks are the fine print of its row. The pull request that finishes or
opens an item changes its row, in English and in Polish (the owner's decisions of 2026-12-20,
`plan-dc-docs-corrections.md`, DC-D13).

- A 🔒 step whose plan says it holds nothing up is noted in the report and passed; work goes on
  with the next step.
- The first published version was a beta, 0.2.3-beta.1, a GitHub pre-release; later betas are
  `-beta.N`, release candidates `-rc.N` (the user, 2026-11-29; `plan-0.2.2.md`, decision 16).

Where things are:

- **Documentation map** (every document, current or history):
  [`docs/en/README.md`](docs/en/README.md); what each reference code (`P-12`, `PB-25`, `Z4R-01` …)
  points to: [`docs/en/specification/references.md`](docs/en/specification/references.md)
- **Scope** (general, any installation):
  [`docs/en/specification/scope.md`](docs/en/specification/scope.md)
- **Development plan — the board:** [`docs/en/development/plan.md`](docs/en/development/plan.md);
  the plans in [`docs/en/development/plans/`](docs/en/development/plans/), each with one row on the
  board; the closed history to 0.2.7 in
  [`docs/en/development/history-to-0.2.7.md`](docs/en/development/history-to-0.2.7.md); the reviews
  in [`docs/en/development/reviews/`](docs/en/development/reviews/), listed in its `README.md`
- **Research** (network reads, and the notes and raw results of every analysis and check, dated):
  `research/`
- **Author's own assessment**, private — never a source of values for code, defaults, tests or
  docs: [`home-assessment.md`](home-assessment.md)

Each topic lives only in its file; do not copy it here.

## Working rules

- The user converses in Polish; everything written into the repository is in English, except
  translation files for other languages (e.g. `translations/pl.json`) and the Polish versions of
  the documentation (`README.pl.md`, `docs/pl/`). The documentation lives in `docs/<language>/`,
  English the default, every folder and file named in English. Every current document has its
  Polish twin at the same place under `docs/pl/`, with the same headings, and a change to one is
  made in the other in the same pull request; history — the plans, the reviews, a dated test
  report, a released version's report — stays in English only, frozen (the user's rules,
  2026-10-14). Every test report is English only, the one in work too (the owner, 2026-12-20);
  the Polish reports of 0.2.4 to 0.2.7 stay as they were. A plan's status line holds no state and
  points to the board (`docs/en/development/plan.md`); a frozen plan is changed only in its ✅
  marks, and in a link when a file is renamed (the owner, 2026-12-20).
  Replies to the user are in plain, less technical Polish: what was done, what it means for the
  house and the boiler, and what needs the user's answer (the user's rule, 2026-09-26/27).
- Documentation is written in plain, accessible language: short sentences and common words, no
  needlessly sophisticated ones (the user's rule, 2026-10-14).
- **We build a universal plugin, not a custom project for the author's HA.** Never write
  installation-specific data — entity IDs, device names, the author's boiler, house or zone
  values — into code, defaults, tests or docs. Every input comes from a config-flow field where
  the user picks the entity, as in VT; the author's installation is configured like any other.
  Entities that expose the plugin's data are created by the plugin; entities the plugin needs —
  inputs and write targets — are picked by the user.
- **This will control a home's heating.** A bug means a cold house or a boiler cycling every
  minute, not a red test. When in doubt, choose the more cautious option.
- Verify facts in the code or docs of VT, `vtherm_api` and SmartPI before relying on them; mark
  what is assumed.
- Stay inside the working directory. Reading or writing anything outside it — including the
  production HA directory and Claude's memory directory — requires the user's explicit consent
  for that specific access.
- External sources (VT, `vtherm_api`, SmartPI, HA, anything else) are read over the network
  only: no clones, downloads or copies on disk, temporary directories included. Exceptions,
  consented 2026-09-24: `uv` from PyPI into `.tools/bootstrap/` (`docs/en/development/plans/plan-0.1.md` A1); Python
  3.14 through `uv` into `.tools/python/` (A2); packages from PyPI into `.venv/` (A3); VT 10.4.0
  and SmartPI 0.4.0 sources in `vendor/` (A5; VT 10.5.1 there since 2026-10-13, put in by the
  user; VT 10.6.5 fetched by Claude, the user's consent of 2026-11-25, `plan-i12-vtherm-api.md` I12.6;
  VT 12.0.0 and SmartPI 1.0.2 fetched by Claude by their release commits, the owner's consent of
  2026-12-07 with the rule "always the newest", below; VT 12.1.1 and SmartPI 1.1.3 likewise, the
  owner's word of 2026-12-15; VT 13.0.0 and SmartPI 1.2.0 likewise, the owner's word of
  2026-12-22; VT 13.0.1 likewise, the owner's word of 2026-12-24; VT 13.0.2 likewise, the owner's
  word of 2026-12-25; SmartPI 1.2.1 likewise, the owner's word of 2026-12-30).
  Consented 2026-11-18 for the Boiler page (`plan-i10-boiler-page.md`): Node.js (LTS) from
  nodejs.org into `.tools/node/`, checked against its published SHA-256, and the npm packages
  `lit`, `typescript`, `vite`, `vitest` with what they depend on into `frontend/node_modules/`;
  for the page's screenshots, `playwright` likewise, its Chromium into `.tools/ms-playwright/`,
  and the system libraries Chromium needs as Debian packages fetched with `apt-get download`
  (no root) and unpacked into `.tools/chromium-libs/` (`scripts/bootstrap_browser.sh`); any
  other package needs the user's consent first. Consented 2026-12-06 for the VTherm Dashboard
  (`plan-vd-vtherm-dashboard.md`, decision 5): the npm packages `@vtherm/dashboard-sdk` and
  `happy-dom` with what they depend on into `frontend/node_modules/`. Consented 2026-12-07 for the
  dashboard's look (`plan-u-dashboard-ui.md`, decision 4): the VTherm Dashboard's release zip (0.3.1,
  Apache-2.0) from its GitHub release into `.tools/vtherm_dashboard/<version>/`, checked against its
  published SHA-256 (`scripts/bootstrap_dashboard.sh`), to render the plugin in it locally and in
  CI; its newest regular release likewise, into a folder of its own, since the owner's word of
  2026-12-20 ("we test the newest": 0.4.0 then, 0.5.2 since 2026-12-22, below). Consented 2026-12-20 for the test
  bench's deploy (`plan-w39-deploy-from-github.md`, W39-Q1, the owner's "(a)"): a fresh copy of
  `qas`'s newest state from GitHub into `.tmp/` at each deploy and dry run of
  `scripts/deploy_test.sh`, removed when it ends; nothing of an earlier deploy is used.
  Consented 2026-11-26: useful literature
  is kept only in the git-ignored `research/literature/`, each file listed with its source and
  licence in its `INDEX.md` — never in the repository, whatever its licence; the repository holds only the
  references, in `docs/en/specification/literature.md` (the user, 2026-11-26); the SmartPI
  project's documents at `/home/ai/projects/vtherm_smartpi/` may be read. Sources and documents of typical DIY boiler
  interfaces (OTGW, ESPHome, EMS-ESP, DIYLess and the like) are downloaded on purpose into the
  git-ignored `research/diy/` — one folder per solution, every file listed with its source, date
  and license in `research/diy/INDEX.md` — rather than left by a tool outside the project; read
  for interface facts only (the user's decision, 2026-09-24). The official license text only
  with the user's consent at that step (`docs/en/development/plans/plan-0.2.md` K1). CI on GitHub's servers fetches VT
  13.0.2 (13.0.1 until 2026-12-25, 13.0.0 until 2026-12-24, 12.1.1 until 2026-12-22, 12.0.0 until 2026-12-15, 10.6.5 until 2026-12-07, 10.5.1 until 2026-11-25, 10.4.0 until
  2026-10-13) for the real-VT tests and SmartPI 1.2.1 (1.2.0 until 2026-12-30, 1.1.3 until 2026-12-22, 1.0.2 until
  2026-12-15, 0.4.0 until 2026-12-07) only for the test bench's deploy, both by their release commits (`docs/en/development/plans/plan-0.2.2.md`, decision 14; `plan-i12-vtherm-api.md`
  I12.6, I12.9).
- **Always the newest** (the owner's rule, 2026-12-07): the tests, CI and the test Home Assistant
  run the newest released VT, SmartPI and `vtherm_api`. A new release of VT or SmartPI — and of
  `vtherm_api`, which goes with VT — is never taken on Claude's own (the owner, 2026-12-20: "a
  check, and a question to me whether we change; never on your own"): where one is out, or an
  early warning fails on it, Claude checks what it changes for the plugin, reports it and asks.
  Only on the owner's yes a pull request moves the pins to it — CI's by the release commit,
  `vendor/` fetched by that commit into a folder of its own, `vtherm_api` from PyPI into
  `.venv/` — with the tests the new release changes and the facts below brought up to date. The
  VTherm Dashboard and its SDK follow their newest regular release without that question (the
  owner, 2026-12-20: "we test the newest"): the page is built with the newest regular release of
  `@vtherm/dashboard-sdk` and the browser tests run the plugin in the newest regular release of
  the dashboard — never a pre-release —, and a pull request moves their pins as soon as a newer
  one is out, also where the early warning passes on it: `frontend/package.json` with its lock
  file, the version and the published SHA-256 in `scripts/bootstrap_dashboard.sh`, the version in
  `frontend/e2e/server.mjs`, the page built again and the browser tests run on it; what the
  plugin must change for it is reported first. `vendor/` is
  shared with the main checkout, and every deploy of the test bench takes VT and SmartPI from
  it: its links move only to a release `qas` pins. That move needs no question (the owner,
  2026-12-26): the yes that let the pin into `qas` covers this machine too. Claude runs
  `scripts/env.sh python scripts/vendor_pins.py --apply` at a session's start and before the
  local tests; it sets `vendor/` and `.venv/`'s `vtherm_api` to what `qas` on GitHub pins, fetches a
  release that is missing by its pinned commit, and changes nothing while tests run in the
  project. A release `qas` does not pin still needs the owner's yes. The deploy refuses links that are not the releases the tests pin (the rule
  on the test Home Assistant's code, below).
- Nothing is created without the user's consent: no files or directories (temporary ones
  included), repositories, installs, environments, issues or pull requests.
  Exceptions: files and directories in the agreed layout (the "Layout" sections of
  `docs/en/development/plans/plan-0.1.md` and `docs/en/development/plans/plan-0.2.md`) are created without asking; results of network
  reads, and every finding and result of an analysis or check, are kept in `research/` in the
  working directory (git-ignored) — the user's rule, 2026-09-27: all findings and results are
  saved there.
- These rules bind subagents too: every delegated task includes, in full, every rule of this
  file and every restriction the user has given — not a summary.
- Tools, Python, package caches and temporary files live inside the project (`.tools/`, `.venv/`,
  `.tmp/`, git-ignored); every command runs as `scripts/env.sh <command>`, which sets the
  variables and runs the command. No `sudo`; no changes to the home directory, shell profile or
  global git config.
- Git: commit after every completed step with a descriptive message. The repository is public on
  GitHub, `Shadow-230/vtherm-smart-boiler` (since 2026-10-07); Claude works there as the
  collaborator account `Shadow-230-bot`. Flow: a working branch → `qas` → `main` (release); the
  branch `dev` is gone (W37.6, the owner's decisions of 2026-12-20, `plan-w37-ci-stages.md`).
  Claude pushes only to its own working branches, from `qas`, whose names say in English what
  they change — `feature/dashboard-cards`, `fix/…`, `docs/…` —, never a name given by itself
  (`claude/project-thread-…`), which is renamed before the first push, subagents' branches
  likewise (the owner, 2026-12-26; `claude/<topic>` before); it opens a pull
  request from it to `qas` and merges it itself once the checks pass, deleting the working branch
  on GitHub and locally as it merges (`gh pr merge --delete-branch`; the user's rule,
  2026-10-08). On a working branch no test starts by itself; the pull request into `qas` runs the
  full set once, on the tree to be merged. It merges only once the whole run has finished: its
  last job, `Full set passed`, leaves the marker by which the next stage confirms this very code
  instead of testing it again (W37.4); a merge before it costs a second full run, nothing else.
  A pull request into `qas` that changes documents alone runs the documents' tests only —
  about two minutes, by estimate —, and so does the push after its merge (W49, the owner,
  2026-12-22; "Local tests", below): it merges once `Tests – full set` is green, and leaves no
  marker.
  `qas` is the next version in the making and the source of the test Home Assistant; the owner
  defines what goes into it, with no hard block. Claude merges a finished change into `qas` when
  it belongs to what the owner has said goes into the next version — by default the work the
  owner asked for now; the record is `plan-0.3.md`, "Releases after 0.2.5" — and whatever ships
  nothing a user installs (CI, tests, documents, plans) when it is finished; work the owner has
  put off to a later version waits on its branch; where Claude does not know, it asks, and the
  change waits on its branch while other work goes on (W37-Q6, W37-Q10). One pull request open
  at a time: the next is opened only once the one before is
  merged — `qas` must be current to merge, so one opened beside another runs its checks again
  after that one's merge (the user's rule, 2026-11-22); meanwhile the next change waits on its
  branch, locally. A change is tested and sent when it is potentially finished, never piece by
  piece (the owner, 2026-12-21): its pieces are gathered on the working branch and committed
  with no test run; once everything asked for in the change is done, the small tests run once
  — the local set below — and only when they pass is the pull request into `qas` opened, where
  the rest of the tests run. Small fixes that belong together — the same file, or the same fault
  in several places — go into one pull request, not one each: every pull request into `qas` costs
  a full run (the owner, 2026-12-21). So before asking the owner about one, Claude looks for the
  fault's other places and asks once. Finished changes of different work items
  that are related go into one pull request too, each with its own plan and row on the board (the
  owner, 2026-12-26). What waits for a separate decision of the owner stays apart. The full run itself is not cut to save time: it
  is what keeps a broken change out of `qas` (the owner, 2026-12-21). Auto-merge is off in the
  repository: Claude merges by hand once the checks
  pass. It never pushes to
  `qas` or `main` directly (the one exception: their first creation on 2026-10-07, before the
  rulesets), never force-pushes or deletes them, never makes a tag or a GitHub release (the
  workflow Release drafts one from the owner's tag; the owner publishes it), and never
  merges anyone else's pull request. The owner is never put on a pull request,
  neither as reviewer nor as assignee (the owner, 2026-12-26): Claude adds nobody, and
  the repository has no `CODEOWNERS` file, by which GitHub asked for the review by itself. A pull request from `qas` to `main` is
  opened only when the user says so; the user approves and merges it and makes releases
  (`CONTRIBUTING.md`; the rulesets in `.github/rulesets/`). An issue or a
  comment on GitHub is published only with the user's consent.
  Every pull request's description ends with a section "J4 impact": the J4 scenarios to repeat
  once the change is deployed, or "none" (the user's rule, 2026-10-13). A scenario is named only
  once its code (`devenv/j4/*.py`) shows it can bring the changed situation about in the
  simulator; where none can, the section says so and names what covers the change instead (the
  user's rule, 2026-10-14, after J4 found seven sections naming scenarios that could not).
  It names every scenario whose code the change touches, also where its checks stay the same —
  a step moved into a shared function changes how the scenario runs, and for a change to the
  runner that run is the changed situation (L60, J4 on `qas` 46eb16c2: #520 left out V3, whose
  steps #519 had moved).
  A pull request names no release — no "beta", no version in its title or description: the
  release decides what goes into which version. A change's changelog entry goes under
  `[Unreleased]`; only the bookkeeping after a release gives entries a version (the owner,
  2026-11-30; W36, 2026-12-17): its files carry the version, its pull request's title and
  description never do.
  The bot's token has no `workflow` scope: a push that changes `.github/workflows/` waits until
  the user grants it for that one push (`gh auth refresh -h github.com -s workflow`) and takes it
  back at once (`gh auth refresh -h github.com --remove-scopes workflow`); Claude checks
  `gh auth status` after, and never keeps or asks for the scope otherwise.
  The early warnings (the newest VT, SmartPI and `vtherm_api`; the newest VTherm Dashboard SDK)
  run every week by their schedule, every one of them, on `main` — GitHub runs a schedule only
  from the default branch —, so on the code ready for a release, not on the newest. Everywhere
  else a small job compares the newest releases with the pins, and an early warning runs only
  where its own differs (W37.4, `plan-w37-ci-stages.md`): on a pull request into `main`, on a run
  that accepted a marker for its code, and by hand.
  Claude starts them by hand on `qas` (`gh workflow run tests.yml --ref qas`; with
  `-f early_warnings=always` every one runs, whatever upstream holds) at a session's start when
  the last such run on `qas` is over 7 days old; their result goes into the report (the user's
  decision, 2026-10-13). None is started by hand before a pull request into `main`, which
  compares for itself (the user, 2026-11-30); where `qas`'s code has no marker then —
  documents or pictures alone were merged into it last, or its full run is over 7 days old —
  that pull request runs the full set itself (W49-Q4: no full run is started by hand on `qas`
  for it). An early warning that failed is tried again with a new run by hand, never with
  "Re-run failed jobs": a new attempt of a run makes the marker it wrote void, and the next stage
  would test everything again.
- **How a release is made** (from W36, the owner's decisions of 2026-12-17,
  `plan-w36-release-from-main.md`, as SmartPI does it; before W36 a preparation pull request wrote the version
  into 18 files). No file changes for a release: the repository's `manifest.json` says `0.0.0`,
  the workflow writes the tag's version into the zip's, and HACS and the Marketplace install the
  zip (`hacs.json`: `zip_release`, `filename`). The owner works from a computer without the
  project's folder, through `gh` and GitHub's pages; Claude never makes a tag or a release.
  1. **The notes** are the changelog's `[Unreleased]`, each change's item written as it is made.
     A regular release after 0.2.4 takes the owner's format (2026-12-13, after SmartPI 1.1.1's
     notes): **Changed**, **Fixed** and **Diagnostics** — only those that apply —, each item
     "Topic: what it does now, with its numbers and conditions. Before, how it was and what went
     wrong. What keeps its rules.", what the user must do after the update inside the item, no
     pull request numbers or step codes, the diagnostics' attributes and values in backticks, and
     a closing line on a companion's version where it matters. Every release's title is `Smart
     Boiler vX.Y.Z` (`Smart Boiler vX.Y.Z-rc.N` for a pre-release), and its notes begin with their
     sections, no heading repeating the version (the owner, 2026-12-14); the workflow ends them
     with a "Full Changelog" link from the newest published regular release. Betas and release
     candidates take their notes from `[Unreleased]` too, the workflow putting a sentence before
     them that says it is a pre-release: `[Unreleased]` grows through them, and the regular
     release takes it whole.
  2. **`qas`** holds the next version in the making: every change came in by its own pull
     request, which ran the full set once (the Git rule above; for documents alone, the
     documents' tests). Nothing is promoted into `qas` any more.
     A test on the test Home Assistant starts on the owner's word, from a `qas` commit
     the test report names, as the deploy's record has it: `scripts/deploy_test.sh` sends the
     newest `qas` as GitHub holds it and prints its commit and tree with the VT and SmartPI
     releases sent and the newest ones seen, and keeps them beside the instance as
     `deployed.txt` (W37.7, W39). A record without `SOURCE=github` is an earlier script's: J4
     does not run there until the instance is deployed again.
  3. **`qas` → `main`**, opened on the owner's word, after nothing else is merged into `qas`
     until it is merged; the owner approves and merges it. Its description lists the pull
     requests since the last one into `main`, the checks and the J4 impact; it names the `qas`
     commit the test Home Assistant ran and says whether that commit's tree is the tree going to
     `main` — or lists what was merged after it and what that needs repeated there (W37-Q5,
     W37-Q6). For the automatic tests no tree is compared by hand: the workflow itself checks that
     the tree to merge is the very tree a full run passed on (the marker, `plan-w37-ci-stages.md`)
     and that each job installs the very same packages, and then confirms instead of testing
     again, in about two minutes (its summary names the run that tested); where there is no such
     run, or a job installs other packages, the tests run. It runs the early warnings whose
     upstream differs from the pins. The owner merges once the checks are green; a pull request
     into `main` from anything but `qas` is refused. That refusal and the run belong to the base
     a pull request was opened against: GitHub starts no run when only the base is changed, and
     `main`'s check is not strict, so a pull request re-pointed at `main` would show the checks
     of its old base — for documents alone, the documents' tests only. A pull request is never
     re-pointed at `main`: the one into `main` is always opened as a new one, from `qas` (a
     known hole, W49's critic, 2026-12-22; that the old check still counts is assumed, not
     seen). The runs left after a merge are cancelled
     only on the owner's word.
  4. **Before the tag**, Claude shows the owner the notes the workflow will draft from `main`'s
     commit, with no pull request: the published releases read as the workflow reads them
     (`gh api repos/Shadow-230/vtherm-smart-boiler/releases --paginate --jq '.[] | select(.draft | not) | "\(.tag_name) \(.prerelease)"' > .tmp/published.txt`),
     then `scripts/env.sh python scripts/release.py vX.Y.Z --ref <main's commit> --published
     .tmp/published.txt --notes .tmp/notes.md --package .tmp/vtherm_smart_boiler.zip`; it refuses
     as the workflow would.
  5. **The tag**, the owner's, on `main`. From Windows `cmd`, without the project's folder:
     `for /f %i in ('gh api repos/Shadow-230/vtherm-smart-boiler/commits/main --jq .sha') do gh api repos/Shadow-230/vtherm-smart-boiler/git/refs -f ref=refs/tags/vX.Y.Z -f sha=%i`
     (PowerShell: `$sha = gh api repos/Shadow-230/vtherm-smart-boiler/commits/main --jq .sha`,
     then the same `gh api …/git/refs` with `sha=$sha`). Only so, never by GitHub's "Draft a new
     release" with a new tag: a tag made on the page is made at publication, before the workflow
     runs, so that release is published without its zip (0.2.3-rc.1, 2026-12-12) and no
     Marketplace user can install it.
  6. **The workflow Release** reads the published releases (drafts left out), checks the tag —
     its form, newer than every published release, `[Unreleased]` one, first and not empty, no
     `[X.Y.Z]` section yet, the newest published regular release filed —, builds the zip from the
     tag's own tree with the tag's version in its manifest, checks it against that tree, and
     drafts the release with it (a pre-release for `-beta.N` and `-rc.N`). A refusal drafts
     nothing, its error saying why; a refused tag or a draft never published blocks no later tag
     (the owner deletes a stray draft). The owner checks it (`gh run list -R
     Shadow-230/vtherm-smart-boiler --workflow release.yml --limit 1`, `gh release view vX.Y.Z -R
     Shadow-230/vtherm-smart-boiler`) and publishes only a draft that lists
     `vtherm_smart_boiler.zip` (`gh release edit vX.Y.Z -R Shadow-230/vtherm-smart-boiler
     --draft=false`); a pre-release keeps its mark. Claude then checks the tag's commit, the run,
     the release and its zip.
  7. **The bookkeeping**, a regular release's only, Claude's: the first commit of its next pull
     request into `qas`, documents only. `scripts/env.sh python scripts/release.py --file vX.Y.Z
     --date <publication date>` moves the items `[Unreleased]` held at the tag under
     `## [X.Y.Z] — <date>`; the test report `docs/en/testing/reports/unreleased.md` becomes
     `X.Y.Z.md`, its status line saying history, beside a fresh `unreleased.md` (English only: the
     owner, 2026-12-20); the board's rows (`docs/en/development/plan.md`, with its Polish twin),
     the docs maps' rows, the README roadmap, from which the released version's row is taken out
     (the owner, 2027-01-01: it shows only what is ahead), and the plans' notes. The next tag is
     refused until it is done.
     With it Claude looks at how long the full set makes a pull request wait (W52, the owner,
     2026-12-22): over the last ten green full runs on pull requests into `qas`, where the median
     wait is over 9 minutes and a part of the tests is the slowest job in most of them, it
     proposes one part more to the owner; where the median slowest part is under 4 minutes, one
     fewer. The number of parts changes only by a short addition to `plan-w52-six-parts.md`, its
     critic and the owner's approval, with the account's limit of jobs at once checked for the
     new number.
  8. **A mistake after publication** is the owner's to fix, never Claude's: the releases are
     mutable (the owner's setting; checked 2026-12-17). The notes: `gh release edit vX.Y.Z -R
     Shadow-230/vtherm-smart-boiler --notes-file <file>`; a missing or wrong zip: `gh release
     upload vX.Y.Z <zip> --clobber -R Shadow-230/vtherm-smart-boiler`, the zip Claude builds from
     the tag's own tree (`scripts/release.py vX.Y.Z --ref vX.Y.Z …`). A wrong tag is never moved:
     the next patch version is released instead.
  9. **From a phone**, without `gh`: "Draft a new release" with the new tag, the notes Claude
     gives, and the zip Claude builds from `main`'s commit (`--ref`) attached before "Publish
     release"; the workflow then leaves the published release's zip as it is, and Claude checks
     it against the tag's tree.
  The first release after W36 is a release candidate (`-rc.1`): the owner updates the test Home
  Assistant from the Marketplace, its pre-release switch on, and the plugin must report the tag's
  version, before the regular tag (W36-Q1).
- Autonomous work: phases run in order without waiting; work stops at every 🔒 step; the user
  reviews before anything reaches a real boiler (`docs/en/development/plans/plan-0.2.md`, K4); each finished step
  is marked ✅ in its plan and committed, so the next session knows where to continue; a step
  found unnecessary is marked ✅ with the reason.
  Subagents may be used and are bound by these rules; a multi-agent workflow only when the user
  asks for one.
- Small pieces (the user's rule, 2026-10-05/06): work is cut into small pieces — a subagent gets a
  few problems at a time, told to read only what it needs and to keep its report short. The
  subagents' tokens are no longer reported at each stop (the owner, 2026-12-15).
- **Building a step with subagents** (the owner, 2026-12-15). A work item is built by seven
  subagents, each with its own role, model and guard (defined on this machine; `CLAUDE.local.md`
  lists them): `sb-planner` writes the step plan; `sb-plan-critic` challenges it; the owner
  approves the plan (🔒); `sb-coder` writes the code and `sb-test-writer` the tests — positive,
  and negative at every input boundary — side by side from the same plan, each in its own
  worktree; `sb-code-critic` challenges the code and the tests; `sb-docs-writer` brings the docs
  in line (English and Polish); `sb-docs-critic` challenges them. A critic gets the work, the
  rules and the sources, never its author's reasoning; the test writer works from the plan, not
  from the new code. A finding's fix goes to a new subagent of the role that owns the files (a
  small one to the same). One exception (the owner, 2026-12-21): a small fix of tests alone — an
  existing test or its helper put right, while the code it tests does not change — the main
  session writes itself, with no subagent; tests for new or changed code stay the test
  writer's, from the plan. A writer runs only what it is writing — the test writer its own test
  file — and no set of checks: the small tests run once, when the change is potentially
  finished (the owner, 2026-12-21). The main session checks every finding before it reaches the
  owner, merges the branches, then runs the checks the change can reach (below) once and opens
  one pull request.
  Up to five subagents run at once, at most two of them on heavy work (the full test suite, the
  page's build, the tests in a browser).
- Parallel agents (the owner, 2026-12-07): where the owner asks for agents, independent work runs
  side by side — one agent per area of files, each in its own git worktree under
  `.claude/worktrees/` on its own branch, its files named in its task as its own and the others'
  named as not to touch. Work is never queued, item after item, on one agent: a finding that comes
  up while agents work goes to a new agent for its files, and to the agent that owns them only
  when it is small and inside its area. While the machine has room, a part that can be split by
  files is split. The main session reviews each agent's work, merges the branches, rebuilds what
  is built, and runs the checks the change can reach (below) before one pull request.
- Consent (the user's rule, 2026-10-07): a message that asks a question or reports a state is not
  consent to change anything. Before acting, say what will change; act only on the user's
  explicit go-ahead.
- **Never touch the production Home Assistant instance** (location in Claude's memory): no
  deploys, no writes. The plugin reaches it only as a HACS release.
- **Neither Claude nor subagents connect to any Home Assistant instance** — by any means (REST,
  WebSocket, MQTT, SSH, UI, add-ons). Sole exception: the dedicated test HA in its own Proxmox
  LXC. Its address and access data live only in the git-ignored `devenv/local.env`; never
  connect to an address that is not listed there, and connect only after the user has said to
  start (`docs/en/development/plans/plan-0.2.md`, J4). J4 may provoke an unclean restart (`docker kill` over SSH) and a
  lost link in the test HA's own container only, after that start (`docs/en/development/plans/plan-0.2.2.md`,
  decision 15).
- **Tests on the test Home Assistant instances are started by the user** (the user's rule,
  2026-11-27): a J4 run, or any other test there, begins only when the user starts it, in the
  session the user picks for it. No session starts one on its own, as part of other work or as
  a step of a plan. Asked what to check, Claude lists the checks and why — from the pull
  requests' "J4 impact" sections, checked against the runner's code (`devenv/j4/*.py`) — and
  does not connect. The automated tests on GitHub are Claude's to start without asking.
- **The test Home Assistant gets its code from GitHub, never from a local copy** (the owner,
  2026-12-20: "tests should always go from the current code on GitHub, never from a local copy";
  `plan-w39-deploy-from-github.md`, W39). `scripts/deploy_test.sh` sends only the files of the
  newest `qas` as GitHub holds it — a fresh copy at each deploy, and the script itself must be
  `qas`'s —, so nothing that is not merged can reach an instance; it writes `SOURCE=github`
  and that commit into the instance's `deployed.txt`. One exception (the owner, 2026-12-25, L75):
  `--owner-branch <name>` sends another branch of this repository as GitHub holds it, its newest
  commit or, with `--commit <hash>`, an earlier one of its history — only on the owner's word for
  that branch, never Claude's own choice; the script must then be that commit's, and the record
  names the branch. J4's runner reads that record as it
  starts and refuses to run unless the instance was deployed so and the runner's own files
  (`devenv/j4/`, and the three `frontend/e2e/` modules DB1 loads) are that commit's, byte for
  byte: the session stands on the deployed commit (`git fetch origin qas` first) and stays on
  it, its runner files untouched, while a run goes on — what the runner reads later is compared
  as it is read, and a changed file fails the scenario. VT and
  SmartPI still come from `vendor/` (W39-Q4), on the owner's condition: before each deploy the
  script checks that the `vendor/` links are the releases the tests pin, and reads the newest
  release of each from GitHub. Where a newer one is out it stops, and the owner decides: the
  pins are updated first ("Always the newest", above), or that deploy goes on with
  `--owner-declined <name>=<tag>` — the owner's word for that one release, never Claude's own
  choice. A refusal of the deploy or of the runner is never worked round: not by a changed
  script or runner, a branch the owner has not named, or a record written by hand.
- Use the Explore subagent for repository searches.
- Read large files in parts (offset and limit, `sed -n`): the harness saves oversized tool
  output outside the project.
- **Negative tests at every input boundary** (the owner, 2026-12-05/06, `plan-i19-wrong-input.md`): every
  place data enters the plugin — device files, the forms, stored options and stores, entity
  readings and MQTT payloads, VT's data, the services, the page's commands and the page — has tests
  for wrong (type, range, unit, NaN), missing (absent, unavailable, empty, stale) and mixed-up
  (swapped, duplicated, contradictory) input. Where control is involved, each asserts the outcome
  at control's level: nothing wrong written to the boiler, a blocker or a hand-back where needed, a
  clear message, no crash. New code adds them with its change.
- Once code exists: start changes in `core/` with a test.
- **Local tests: only what the change touches** (the owner, 2026-12-16, after a fix to the page's
  drawing ran the whole Python suite; and 2026-12-20, W37.9: "only the touched modules", so that
  the same thing is not tested twice). The whole Python suite is never run locally: the pull
  request into `qas` runs every test once, on both Home Assistant versions, on the tree to be
  merged, so nothing is skipped. The local set runs once, when the change is potentially
  finished and before its pull request — not after each piece, not before each commit (the
  owner, 2026-12-21): run through `scripts/env.sh` what the changed files can reach
  (`git diff --name-only origin/qas...HEAD`, and what is not committed yet) — each of these
  that applies, once `scripts/vendor_pins.py --apply` has run ("Always the newest", above):
  - Always, whatever changed, documents alone too — the repository's guards (W48, the owner,
    2026-12-22, who widened "only the touched modules" for this one list): tests that read the
    whole tree, so a change in a file they neither import nor name can fail them. About 12
    seconds: `python -m pytest -q -n auto tests/test_vt_boundary.py tests/test_vtherm_names.py
    tests/test_translations.py tests/test_settings_texts.py tests/test_docs.py
    tests/test_journal_units.py
    "tests/test_ci_select.py::test_lane_guard_finds_nothing_in_the_real_repository"
    "tests/test_release.py::test_imported_integrations_are_declared"
    "tests/test_deploy.py::test_the_fault_injector_is_never_part_of_the_release"
    "tests/test_deploy.py::test_no_test_runs_the_real_script_itself"
    "tests/test_valve_writer_link.py::test_only_the_writer_sets_a_rooms_valve"
    "tests/test_valve_writer_link.py::test_only_the_writer_learns_which_valves_and_closings_a_room_has"
    tests/test_failed_reads_places.py
    "tests/integration/test_failed_reads.py::test_every_unexpected_error_the_plugin_logs_with_its_trace_is_counted"`;
    where Python changed, they
    go into the line that runs the touched files, under the same coverage measure. Nothing
    checks this list: a new test that reads the whole tree is added here by hand. The list
    stays under 30 seconds on this machine: a pull request that changes it gives its time in
    its description, and above 30 seconds the three single tests leave it first.
  - Python — `ruff check .`, `ruff format --check .` and `mypy`; the core tests without Home
    Assistant (`python -m pytest -q -n auto -p no:homeassistant --disable-socket
    --allow-unix-socket --cov --cov-report= --cov-fail-under=0 tests/core`); then the test files
    the change touches and those that name a changed module (`grep -rl "<module>" tests/`),
    added to the same measure (`python -m pytest -q -n auto --cov --cov-append --cov-report=
    --cov-fail-under=0 <those files>`); then each changed module of the plugin against its floor
    (`python -m coverage report --include="*/vtherm_smart_boiler/<path>.py"`): 95 % with
    branches, `config_flow.py` 100 %, as GitHub checks them. The report leaves a fully covered
    module out ("skipped due to complete coverage": at its floor), says "No data to report" where
    no test run touched it, and its exit code uses 95 % for every file: the percentage is read,
    not the exit code. A part of the tests never covers more than the whole set: a module at its
    floor here is at its floor in the full run on the same Home Assistant version (GitHub checks
    the oldest supported one too, where it can differ); one below it needs more of its tests run,
    or new tests.
  - The page — `tsc`, the page's tests (`npm test` in `frontend/`), its browser tests where a
    view or the drawing changed, the page built (`npm run build`) with its built files committed,
    and `tests/test_frontend.py` for the built page.
  - A translation — `tests/test_translations.py`, `tests/test_settings_texts.py` and
    `tests/integration/test_e2e_fixtures.py` (the browser tests' settings answers;
    `UPDATE_E2E_FIXTURES=1` writes them anew).
  - A workflow, a ruleset or `scripts/ci_select.py` — `tests/test_release.py` and
    `tests/test_ci_select.py`; the deploy script — `tests/test_deploy.py` and
    `tests/test_deploy_releases.py`; `scripts/vendor_pins.py` —
    `tests/test_vendor_pins.py`; the J4 runner's `lib.py` or `run.py` —
    `tests/test_j4_source.py`.
  - A test, a script, the simulator, the J4 runner or the page's sources made to name a
    document or a picture of the repository it did not name before — the lane guard's test
    on the real repository is among the guards above, so it runs in any case (W49; before it
    the drift guard, on which W37.8's pull request failed its first full run). It refuses code
    that names a document unless its test file is among the documents' tests (`DOCUMENT_TESTS`
    in `scripts/ci_select.py`) or the guard's own list excuses it, with its reason; and any
    code but the link check that reads a picture under `docs/images/`. A test that reads a
    document and is left out of that list would not run for a change to documents alone. The
    guard's other tests run with `tests/test_ci_select.py`, where the guard itself changes
    (`python -m pytest -q tests/test_ci_select.py -k lane_guard`).
  - Documents only — the documents' tests, the very list GitHub runs for such a change: the
    lines `python scripts/ci_select.py document-tests` prints, given to `python -m pytest -q -n
    auto` (`tests/test_docs.py` — every link and anchor, the maps, the board's rows, the twins'
    headings, the names the guide must hold —, the tests of the settings' texts, the device
    templates and the guide's hot-water examples, and the changelog's one test), and any other
    test that names the document (`grep -rl "<its name>" tests/`). On GitHub a pull request
    into `qas` that changes documents alone — Markdown under `docs/<language>/`, the READMEs,
    `CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md`, `CHANGELOG.md`, added or changed —
    runs those tests only, in the job "Documents' tests – not the full set", on the supported
    Home Assistant version, and leaves no marker (W49, the owner, 2026-12-22, who reversed
    DC-D10 (a) of 2026-12-20 and, for the changelog, W37-Q4 (a)). With anything else in it — a
    test file too, a translation, the device template under `docs/` —, into any other branch,
    or with a document deleted, renamed or turned into a symbolic link, it runs the full set.
    Pictures alone into `qas`, added or changed, run none — a deleted or renamed one runs the
    full set, as a document may still link it.

  On a working branch GitHub starts no test by itself — the full set runs there only by hand
  (`gh workflow run tests.yml --ref <branch>`), where it is wanted before the pull request.

## Code conventions (for when code starts)

- Reference: [KipK/vtherm_hysteresis](https://github.com/KipK/vtherm_hysteresis) shows how a VT
  plugin registers — read, not copied. It registers a proportional algorithm; we register a
  feature manager (`register_feature_manager`).
- **Never use code from another application** — VT and SAT in particular: nothing copied,
  adapted or translated. Code is written from descriptions of functionality. Another project's
  code may be read only to verify facts about its interfaces (names, attributes, services,
  behaviour); SAT's code is not read at all.
- Python 3.14 (HA requires ≥ 3.14.2 since 2026.3), `from __future__ import annotations`, types
  everywhere.
- `core/` is pure logic with zero Home Assistant imports, enforced by a test that parses its
  imports; control and learning laws are pure functions with unit tests.
- Zone data only through one module (`vtherm_link.py`); no `hass.states.get(...)` by entity name
  elsewhere.
- VT integration goes only through `vtherm_api`, with no fallback for what the API has (the
  user's rule, 2026-11-24/25). Read from Home Assistant, as none of VT's data: VT's version and
  whether it is loaded, the user's own devices VT names through `entry_infos` (the room
  thermometer, the window sensor; the rooms' valves and relays, for the low-flow alarm, W62, and
  for the limit of open valves, a choice of "alarm only", at first, or "hold heating and alarm", which
  holds the boiler's heating, the owner's word of 2026-12-31 and 2027-01-01, W61 — read, never written, but for one thing: the closing VT asked for
  and the plugin put off until the boiler's pump stops, W9, off by default, the owner's word of
  2027-01-01; `valve_writer.py` is the only module that writes a room's valve, never wider than it
  stands; the outdoor sensor, for the warning that
  it has gone silent only, never for control, the owner, 2026-12-28, W21), the helper VT's central
  boiler commands, and Home
  Assistant's registries (an entity's area, a relay's platform); and VT's two central-boiler thresholds from
  the number entities the user picks (I14.12), for the analyses and the advice only, never for
  control (the owner's exception of 2026-12-01, `plan-i16-long-burn.md`); and another plugin's entity,
  Zone Boiler Demand's heat call, found by its unique ID, shown on the page and told by the assistants'
  tools and the diagnostics only, never for control (the owner, 2027-01-01). What the API lacks is asked of VT's author,
  not worked round (`docs/en/development/plans/plan-i12-vtherm-api.md`, second part). Nothing is kept
  that nothing uses.
- Detect capabilities (`hasattr`, import in `try`); VT, `vtherm_api` and SmartPI change fast and
  older versions must work.
- `translations/en.json` is the source; every user-visible string via translation keys; a test
  checks key parity across languages. The language is the Home Assistant instance's: the plugin
  has no language setting of its own (the user's rule, 2026-09-24).
- Every user option has a cautious default and a translated description of what it does and what
  it risks (`docs/en/specification/scope.md` §3, principle 11). Two exceptions are on by default,
  and principle 11 says why: the outdoor cut-off (W33, the owner's decision of 2026-12-18), and each
  room's switch "Ignore the limits below 7 °C" (W67, 2027-01-01, told to the owner), which works only
  where the user has switched the limit of open valves on.
- Test layers: `docs/en/development/plan.md`, section "Test environment".

## Verified facts

- **`vtherm_api`**: class `VThermAPI`, `VThermAPI.get_vtherm_api(hass)`; `register_feature_manager`,
  `get_feature_manager_factories`, `list_feature_managers`, `register_prop_algorithm`,
  `PluginClimate`. The plugin follows VT's central boiler through a helper it commands (I12, the
  user's decision of 2026-11-25). Since 0.15.0 one plugin may answer VT before it switches its
  boiler (`register_central_boiler_decider`; VT 13.0.2 refuses it, the facts on VT 14 below):
  `boiler_decider.py`, the one module that registers, answers only `False` or `None`, from what
  control knows already, never `True` (W61). 0.12.0 and 0.13.1 were released on
  2026-11-23. The thermostat VT hands a feature manager declares `entity_id`, `name`, `unique_id`
  and `entry_infos` (its settings merged over VT's central entry's); VT calls the manager's
  `refresh_state` first once the thermostat is ready, `add_custom_attributes` before each state
  write, and the power hook at each cycle; VT 10.6.5 keeps its API while a plugin is registered;
  its `on_percent` getter calls the algorithm's `update_realized_power` when safety or the duty
  cap clamps it; built-in managers are named after the thermostat, so
  `get_feature_manager("safety")` finds nothing (`docs/en/development/plans/plan-i12-vtherm-api.md`,
  second part, Facts).
  A feature manager can add attributes to the VT climate (`add_custom_attributes`); its
  `refresh_state()` runs after the algorithm (one-cycle lag). The thermostat method
  `get_feature_manager(name)` exists from VT 10.5.0.beta1, not in 10.4.0. `get_vtherm_api`
  creates a bare API when VT has none yet — call it only once VT's instance exists. A factory is
  picked up when a thermostat starts; before VT 12.0.0 a running one sees it only after VT's
  reload, while 12.0.0 attaches a factory registered later to the thermostats already running
  (`register_feature_manager` → `async_start_new_external_managers`), so the plugin's "reload VT
  once" notice does not come up there; 12.0.0 calls an external manager's `refresh_state` at every
  control cycle and its power hook (`async_on_underlying_power`) only while it `is_configured`,
  and `get_feature_manager` also finds a core manager by its `stable_name`. VT loads
  external feature managers from 10.2.0 (with `vtherm_api` 0.4.0's factory registry); VT 10.0 and
  10.1 depend on `vtherm_api` for control algorithms only, so there a registration succeeds and no
  manager is ever created (Q3.1, `research/2026-09-27-q3-1-vt-feature-manager-version.md`).
- **VT central configuration**: `select.central_mode` (Auto, Stopped, Heat only, Cool only, Frost
  protection); VT applies it only to thermostats that follow the central mode
  (`is_controlled_by_central_mode`, VT 10.4.0 `base_thermostat.py`), so the plugin sees it
  through the zones' demand. Central boiler: binary sensor on device count or total power
  thresholds, calls on/off actions; it counts as configured only with a command (VT's flow sets
  `use_central_boiler_feature` from both commands in every entry, so a zone stores `False` and
  its `entry_infos` carry that over the central `True`: the plugin reads the two commands, J4
  2026-11-27), and
  `CENTRAL_BOILER_EVENT` follows each change its command made — the plugin follows it through a
  helper (I12). VT starts its thermostats at
  `EVENT_HOMEASSISTANT_STARTED` (at the end of an entry's setup once Home Assistant runs), while
  `hass.is_running` is already true during start-up; each VT climate has `is_ready`. Reloading the
  central entry makes the central-boiler binary sensor unavailable, then `off` until VT's boiler
  state next changes (before 10.6.6, which sets it from the manager at once); `select.central_mode` restores its last value (L3,
  `research/2026-09-25-l3-device-facts.md`). VT's central boiler manager
  (`feature_central_boiler_manager.py`) is the same from 10.6.5 to 12.0.0; since 11.0.0 its device
  count follows each thermostat's `specific_states.nb_device_actives`, not its underlyings' state.
  12.1.0 (its #2332) cancels a pending activation delay as the call ends — with no event, as up to
  12.0.0 at the delay's end — and begins a fresh, full delay, announced anew
  (`delayed_activation_sec`), once the call is back; up to 12.0.0 the first delay ran on and VT
  switched its helper on at its end where the call was back by then. 12.1.0 also keeps the
  periods its boiler was on, for Auto-TPI. VT 12.1.1 needs Home Assistant 2026.11.0 (its
  `hacs.json`; `vtherm_api` 0.14.1 still); 12.1.0 changes a VT entity's ID in place
  (`async_entity_id_changed`: no removal and adding again, its central boiler following the new
  ID) — up to 12.0.0 a VT thermostat renamed left the plugin's rooms until VT's reload (seen
  in-process, 2026-12-15) —, and serves its temperatures through Home Assistant's `native_*`
  properties while keeping `current_temperature` and `target_temperature` for plugins; 12.1.0's
  device-model lookup failed on a foreign climate in VT's start-up, central-mode and
  power-shedding loops, fixed in 12.1.1 (`research/2026-12-15-vt-12.1.1-impact.md`).
  VT 13.0.0 (released 2026-12-21) needs the same `vtherm_api` 0.14.1 and Home Assistant
  2026.11.0; its feature managers' hand-over (`external_manager.py`, `vtherm_central_api.py`,
  `thermostat_prop.py`) is 12.1.1's byte for byte, and its central boiler's delay — the silent
  cancel, the fresh delay announced anew — is 12.1.1's; it reads the central boiler's power
  threshold with its fraction (`float()`, where 12.1.1 took `int()`), the device threshold still
  `int()`, and the plugin reads them so by VT's version; it removes auto-start/stop, heating
  failure detection and auto-fan from its core and moves its entries to configuration 2.6
  (`research/2026-12-22-vt-13-impact.md`).
  VT 13.0.1 (released 2026-12-23) only removes its own orphaned follow-underlying switch from the
  entity registry; it still asks for `vtherm_api` 0.14.1 or later. `vtherm_api` 0.15.0 (released
  2026-12-23) only adds the central boiler decider (`register_central_boiler_decider`); VT 13.0.1
  does not support it — registering raises `CentralBoilerDeciderNotSupportedError` — until VT's
  pull request 2358 is released (`research/2026-12-24-vt-13.0.1-vtherm-api-0.15.0-impact.md`).
  VT 13.0.2 (released 2026-12-25) fixes a loop between power shedding and the auto-start/stop
  plugin on over_climate thermostats: `update_states()` gathers refresh requests made inside the
  same task, and a room whose start was refused by shedding shows the `power` preset at once and
  is started again when shedding ends. Its central boiler and the hand-over to feature managers
  are 13.0.1's, as is its `vtherm_api` 0.14.1 or later; the plugin reads none of what changed
  (`research/2026-12-25-vt-13.0.2-impact.md`).
  VT 13.1.0, 13.1.1 and 14.0.0-beta1 (released 2026-12-26, 2026-12-29 and 2026-12-30, all three
  pre-releases; read over the network on 2026-12-31, not run) need `vtherm_api` 0.15.0 and ask the
  registered decider, one plugin at a time. VT asks it on a change of its thresholds, count or
  power, at its start, at the end of the activation delay and where a plugin asks for a new
  decision (`request_central_boiler_decision`), never periodically. On `False` VT's "off" goes out
  at once and a pending activation is cancelled without an event; the next yes waits the whole
  activation delay again. `True` is obeyed even with the central mode "Stopped". `None`, an error
  or a wrong answer leaves it to the thresholds. Neither VT's event nor its binary sensor says that
  a plugin decided. Auto-TPI skips a cycle only where VT's boiler was on at no moment of the
  room's heating phase. In 14.0.0-beta1 a room whose valve VT regulates calls for the boiler only
  with the mode heat or cool, its head not off, the valve really open and a share above 0; up to 13.1.1
  every active device counted. VT asks a feature manager before each write of
  such a valve (`async_before_valve_write`) and tells it after (`async_after_valve_command`), 13.0.2
  already: W9 is built on it. Answered "the plugin writes it", VT 14.0.0-beta1 leaves the valve as it
  stands, remembers it as closed, counts the room as not calling and asks no more until it wants the
  valve open; 13.0.2 goes on counting the open valve, so there W9 is not offered. A room switched off
  writes nothing and asks nothing; a thermostat just started asks with the cause "startup" first; the
  question is cancelled after 10 s (run on 14.0.0-beta1's own code, W9.1, 2027-01-01:
  `tests/integration/test_vendor_valve_hook.py`; `research/2026-12-31-plan-w61/vt14-facts.md`).
  VT 12.0.0 needs `vtherm_api` 0.14.1 (released 2026-12-02) and Home Assistant 2026.10.4, removed
  the over_climate's "Follow underlying temp change" from its core (a plugin now), and announces
  that the core features already moved to plugins leave the core in early 2027 (auto-start/stop,
  heating failure detection, following the underlyings; not the central boiler). VT 10.4.0's central boiler (`vendor/`,
  `config_schema.py`, `const.py`, `feature_central_boiler_manager.py`): activation delay 0–600 s
  in steps of 10, default 0 (the same in 12.1.1 and 13.0.0) — up to 12.0.0 a drop during the wait does not
  cancel it, and demand is checked again at its end (12.1.0 cancels it, above); repeat interval
  `keep_alive_boiler_delay_sec` 0–3600 s, default 0; its
  commands are free-form actions; its power criterion uses each zone's `mean_cycle_power`
  (`sensor.py`); it counts heating devices, not zones. Unticking it deletes its two commands
  (`config_flow.py`); that its keep-alive keeps resending the old command until Home Assistant
  restarts is inferred from the code, not seen. VT 10.4.0's window detection, per zone: a sensor,
  or automatic by the temperature's slope (the author's office values 3 °C/h to detect, 0 °C/h to
  end); its action turns the zone off, fan only, frost or eco; the climate shows `window_manager`
  (`window_state`, `window_auto_state`: "on" or "off") and, when turned off, `hvac_off_reason`
  `hvac_off_window_detection` (`feature_window_manager.py`; `docs/en/development/plans/plan-g11-comfort.md`, Facts).
- **VT** uses current outdoor temperature only; forecast is on its "future improvements" list.
  Auto-TPI learns in sessions (≥ 50 cycles). `set_auto_tpi_mode` is not a pure pause: the
  `reinitialise` default is true (wipes the learning), the allow-flags are overwritten on every
  call, configured coefficients return after a restart while learning is off, and enabling may
  rewrite and reload the VT entry — the plugin does not call it (0.2). Auto-TPI skips learning
  while power shedding is active or VT's central boiler is off; without a central boiler it
  never learns in zones flagged `is_used_by_central_boiler`. VT 10.4.0 publishes
  `auto_tpi_state` and `auto_tpi_continuous_kext` ("on"/"off") for every TPI zone; only "on"
  means Auto-TPI learns.
- **Zones are modelled alone**: no VT, SmartPI or TPI model uses another zone's data; the only
  house-wide signals are power shedding and central boiler off, used only to skip learning.
- **SmartPI** (0.x; 1.0 below): 1R1C room model, no water/boiler input. Services `set_smartpi_learning`
  (`learning_enabled`), `force_smartpi_calibration`, `reset_smartpi_learning`,
  `reset_smartpi_integral` (per thermostat). Publishes `on_percent`, `u_pi`, `u_ff`, `u_ff1`,
  `u_ff2`, `u_ff_final`, `bootstrap_state`, drift states, `deadtime_heat_s`. `u_ff1` contains
  outdoor temperature. Reads no external input (no entity option, no plugin lookup, no boiler
  concept); power shedding freezes its learning. `set_smartpi_learning` pauses without losing
  the model. SmartPI 0.4.0's learning phase ("Hysteresis") runs on/off: off at setpoint + 0.5 °C,
  on at setpoint − 0.3 °C (`smartpi/const.py` `HYST_UPPER_C`, `HYST_LOWER_C`); its diagnostic
  sensor's state is "bootstrap_hysteresis" then, and the VT climate names that sensor in
  `specific_states.regulation_diagnostics` (`docs/en/development/plans/plan-g11-comfort.md`, Facts).
  SmartPI 1.0 (1.0.0 released 2026-12-03; checked in 1.0.2, `plan-i21-smartpi-inputs.md`, Facts) takes per
  thermostat a "heating unavailable" and a "disturbance" entity (`binary_sensor` or
  `input_boolean`, only `on` counts, read at each calculation): each holds every learning;
  "heating unavailable" also holds the integral, then for the effective dead time, puts a
  calibration off instead of cancelling it, and goes into a log — no calibration pulse starts at
  hours that held a cut on either of the two days before. In 1.0 a pause by
  `set_smartpi_learning` cancels a calibration in progress and refuses new ones. Its option
  "Hot-water heating" with a water sensor works in power at a reference water temperature (75 °C
  radiators, 45 °C floor) and sends VT the power divided by the radiator's share at the measured
  water; without a sensor its outdoor feed-forward is off. It calibrates by itself after an
  upgrade or a learning stage that kept nothing. SmartPI 1.1 (1.1.0 released 2026-12-11; checked
  in 1.1.3's documentation, `documentation/en/vtherm_smartpi.md` "Pausing the learning"): the
  "heating unavailable" entity no longer holds the learning — it counts no power delivered while
  on, a learning window spans at least one whole on/off cycle of the entity and is skipped where
  heat was missing most of it; measurement and calibration pulses go on, a calibration's pulses
  still waiting where a cut was logged at that hour on either of the two days before; the
  integral is held while it is on and for the effective dead time after. The disturbance entity
  still holds every learning; `set_smartpi_learning` is deprecated (it still works). 1.1.1 starts
  an automatic calibration on a quiet night while a mode's response is not confirmed; 1.1.3's
  screens in the VTherm Dashboard need its 0.4 (its release notes). SmartPI 1.2 (1.2.0 released
  2026-12-22, the same `vtherm_api` 0.14.1 and Home Assistant 2026.11.0): a calibration pulse
  waits for an expected cut only where heat was unavailable in the same hours of one of the two
  days before for more than 30 minutes in a row or more than a quarter of the time, so brief
  recurring cuts no longer hold it back; its documentation asks the entity to be on only while no
  heat at all reaches the emitter (a burner lockout with the pump still running is not
  unavailable); a new option, fine valve modulation, is off by default
  (`research/2026-12-22-smartpi-1.2.0-impact.md`). SmartPI 1.2.1 (released 2026-12-30, the same
  requirements): with hot-water heating, its water sensor and the "heating unavailable" entity, it
  divides the command by the share of the time with heat over the pauses under 30 minutes (floor
  0.25, so at most four times the command) and no longer holds the integral in the first 30
  minutes of a pause nor after a shorter one; a longer pause is a cut, as before; its author wants
  the entity on while the boiler's pump stands, off while it still pushes warm water; tested by its
  author in simulation only (`research/2026-12-30-smartpi-1.2.1-impact.md`). The plugin no longer pauses
  SmartPI nor reads it (I12); the user guide recommends hot-water heating with the circuit's flow
  (I21).
- **HA forecasts**: only through `weather.get_forecasts`, not in entity state — the recorder
  does not keep them. HACS inclusion has no license requirement.
- **Home Assistant 2026.9.3**: shutdown jobs (`hass.async_add_shutdown_job`) run before
  `EVENT_HOMEASSISTANT_STOP` — the plugin hands back in one, and a job must not remove itself
  while they run (Home Assistant would skip the next one). All shutdown jobs run side by side
  under one shared 20 s limit; at 20 s Home Assistant cancels those still running and goes on
  (`core.py`). At the stop event MQTT stops reconnecting but keeps its connection until the
  process ends (Q3.3, `research/2026-09-27-q3-3-hand-back-vs-ha-stop.md`). MQTT
  entities write their state only when a value changes (unless `force_update`), so a steady MQTT
  source keeps an old `last_reported`; `opentherm_gw` rewrites every entity on each report.
  ESPHome entities likewise drop an unchanged state, except a sensor with ESPHome's
  `force_update` (none found for binary sensors); the OTGW firmware 1.7.5 publishes on change
  with a 60 s heartbeat its discovery does not force; EMS-ESP publishes its boiler data every
  10 s by default (0: on change), under the base topic `ems-esp` by default
  (`research/2026-10-08-i6-reporting-behaviour.md`, `research/2026-10-09-i6-7-ems-esp-facts.md`).
- **VTherm Dashboard** (`bontiv/vtherm_dashboard`, Apache-2.0; its SDK is `@vtherm/dashboard-sdk`
  on npm). 0.4.0 (released 2026-12-10) leaves the SDK's interface as in 0.3.1 — only comments
  differ, and the page's two modules come out of the build byte for byte the same — and gives a
  widget's `size.rows` a new meaning: rows of the dashboard's grid, 120 px each, where 0.3.1 had
  a least height in units of 140 px (`rows: 2` is 256 px, was at least 296 px); a widget without
  rows takes one row, at least 120 px; a card still grows with what it holds, and small cards
  stack beside a taller one. Its notes say no plugin needs to change. It asks for `vtherm_api`
  0.13.1 or later and edits the settings of VT 10.6.6 to before 13.0. 0.5.2 (released
  2026-12-22) works only with VT 13 or later: it edits the settings of VT 13 (`>=13.0,<14.0`,
  configuration 2.6) and shows those of VT 10 to 12 read-only, its notes telling their users to
  keep 0.4; it drops the dashboard's own plugins `core_auto_start_stop` and `core_heating_failure`,
  on neither of which this plugin anchors; its SDK only adds (`PlacementEngine.widgetLineage`),
  the page's two modules come out of the build the same, and it still asks for `vtherm_api` 0.13.1
  or later (`research/2026-12-20-dashboard-0.4.0-impact.md`,
  `research/2026-12-22-dashboard-0.5.2-impact.md`).
- **Related plugins (no overlap)**: `vtherm_heating_failure_detection` (rooms),
  `vtherm_heating_optimizer` (chooses pellet/AC/electric source), `vtherm_adaptive_tpi`.
  `vtherm_pellet_stove` (MIT) drives a central heat source — a reference. No license, ideas
  only: `Virtual-VTherm-Simulator`, both `heating-simulator` repos (caiusseverus, Juans77).
  OTGW-firmware v1.7.5 is MIT (its LICENSE file and headers; earlier notes said GPL-3.0); the
  OTGW PIC firmware source is under Schelte Bron's own license (no redistribution without
  permission, Q3.8); the OTGW equipment matrix (tclcode.com) has no license.
- **OTGW** (firmware reference, otgw.tclcode.com): `CS` / `C2` must be repeated at least once a
  minute or the gateway falls back to the thermostat's value — the plugin repeats every 30 s.
  `RT=` (ID 24) and `BS=` (ID 16) set room temperature and setpoint; without a thermostat they
  also need `AA=24` / `AA=16`. Its author: boilers do not need room temperature and setpoint.
  No writable entity for the flow setpoint or the modulation cap: `opentherm_gw` (HA 2026.9.3)
  has no `number` (2026.11 added `control_setpoint_override`; the plugin keeps to the services) —
  services `set_control_setpoint`, `set_max_modulation`,
  `send_transparent_command`; firmware 1.7.4 over MQTT neither — commands on
  `<top>/set/<node>/<command>` (`ctrlsetpt`, `maxmodulation`, `chenable`, `command`). Reported
  from the author's installation, to confirm: `SW` does not expire; values outside the gateway's
  regular polling (e.g. ID 48 bounds) read 0 after a gateway reset.
  `research/2026-09-24-otgw-write-paths.md`. Firmware MQTT: commands resent after 5 s, up to 5
  times; `TSet` echoes what the gateway sends, not the boiler's acceptance; `CS`, `MM` and `CH`
  are lost at a PIC reset (`research/2026-09-24-write-paths-f1-f6.md`). PIC 6.6 source (L3,
  `research/2026-09-24-otgw-topologies-f3-f7.md`): `CH=0` sets a flag kept through `CS=0` and the
  override's lapse until `CH=1` or a reset — it masks CH enable under any later `CS` and an
  on/off thermostat's demand, while an OpenTherm thermostat's own CH bit passes again after
  `CS=0`; `TSet` carries `CS` whatever `CH`; a Data-Invalid or Unknown-DataID reply to ID 1
  clears the `CS` override without a message; stand-alone the PIC polls ID 18 itself, and a reset
  zeroes its stored values, so `opentherm_gw` shows water pressure 0.0 until a real reading.
  `opentherm_gw` (HA 2026.9.3, `binary_sensor.py`, `sensor.py`, `__init__.py`): the boiler device
  has "Low water pressure", "Gas fault", "Air pressure fault" and "Water overtemperature" problem
  sensors and two "Central heating 1" entities (CH active, running; CH enabled); the thermostat
  device has its own "Control setpoint 1"; it sends `CS=0` in its cleanup when it unloads.
  pyotgw 2.2.3 passes on only ACK and DATA frames, so Data-Invalid and Unknown-DataID replies
  are skipped (`research/diy/pyotgw/2.2.3/messageprocessor.py`). The OTGW firmware resets the PIC
  when its ESP boots (`research/diy/otgw-firmware/v1.7.5/OTGW-firmware.ino`).
- **DIY masters** (L3, `research/2026-09-25-l3-device-facts.md`): ESPHome `opentherm` sends CH
  enable only with `t_set` > 0 and its `ch_enable` switch on — a low setpoint leaves CH enabled,
  and its docs require the switch to turn heating off; the ESP resends its values itself (held)
  and by default reboots after 15 min without a Home Assistant API client, coming back with
  `t_set` at its initial value. DIYLess stock firmware idles at 10 °C with CH enabled; users
  report the pump running. EMS-ESP's documented "Force Heating Off": `selflowtemp` 0 repeated
  every minute keeps heating off (`forceheatingoff` repeats it itself), and the boiler takes a bus
  setpoint only below its own panel setting (`research/2026-10-09-i6-7-ems-esp-facts.md`).
  ESPHome's API `reboot_timeout` defaults to 15 min, `0s` disables it; its OpenTherm number takes
  `initial_value` and `restore_value` (`research/2026-10-08-i6-esphome-docs-check.md`).
  EMS-ESP `selflowtemp` and `selburnpow` expire within about a minute
  and EMS-ESP never resends them; it holds `heatingoff` itself; `heatingactivated`, `heatingtemp`
  and the other parameter telegrams stay in the boiler — whether in EEPROM is not documented. No
  report found of a boiler showing CH off with the flame on, or of flame flicker.
- **User needs** (VT and SAT issues, 2026-09-24, details in `research/`): short-cycling is the
  top complaint in both; boilers silently ignore some commands; a gateway acting as master lost
  the DHW-enable bit (Immergas); a reload left old loops toggling the boiler; a failed outdoor
  sensor stopped all heating. SAT never sends ID 24 / 16. VT users feed external OpenTherm
  controllers a reference room (spec: VT discussion #2068). VT's author sends new features to
  plugins (VT's `CONTRIBUTING.md`); VT's central boiler is still maintained (command templates in
  10.6.1).
- **SAT** sources consulted for ideas: `pwm.py`, `minimum_setpoint.py`, `heating_curve.py`,
  `overshoot_protection.py`, `mqtt/opentherm.py`; SAT sends the setpoint only when its loop runs
  (no watchdog). What we take: `docs/en/specification/scope.md` §8.
- **Nest** sources: Google Nest Help pages on OpenTherm, True Radiant and Seasonal Savings. What we
  take: `docs/en/specification/scope.md` §8.
- **Licenses**: VT, `vtherm_api` MIT; `vtherm_hysteresis`, SmartPI Apache-2.0; SAT GPL-3.0.
  This plugin: AGPL-3.0-only (the owner, 2026-12-14: free only for open-source projects; no
  commercial offer for now). Nothing written — documents, changelog, pull requests, commits, release
  notes — says anything of the plugin's license but this one (the owner, 2026-12-26).
