# Plan W39 — The test Home Assistant gets its code from GitHub, never from a local copy

Status: planned 2026-12-20, after the owner's word O1. Where it stands: [the board](../plan.md).

What W39 gives, plainly: today the deploy to the test Home Assistant packs the files of whatever
folder it is run from — an old checkout, a local branch, a file changed and never committed — and
J4 runs whatever runner code that folder holds. After W39 the deploy asks GitHub for `qas`, takes
exactly that commit into a fresh folder, and sends only its files. J4 runs from the same commit's
copy, and refuses an instance that holds another one. The record beside each instance says so:
where the code came from, which commit, which tree. Nothing of the plugin changes; nothing here
touches a real boiler.

## Where this comes from

- The owner's words below.
- W37.7 (`plan-ci-stages.md`, its "Done" note): the deploy records the local commit, its tree and
  the files that differ from it. It shows a local deploy; it does not stop one.
- The raw findings: `research/2026-12-20-w39-deploy-from-github-facts.md`.

## The owner's words (translated from Polish)

2026-12-20, after W37 was finished. The main session had reported that the main checkout, from
which the deploy is made, stands on an old commit far behind `qas`, and asked whether to move it
to the current `qas`.

- **O1** "Tests should always go from the current code on GitHub, never from a local copy."

O1 is a decision: this plan lays out how, not whether. Earlier words that stay in force
(`CLAUDE.md`): tests on the test Home Assistant start only on the owner's word, in the session the
owner picks; `qas` is the source of the test Home Assistant (W37, O10); a test starts from a `qas`
commit the test report names; no one connects to any Home Assistant but the test one, and only
after the owner has said to start; `vendor/` is shared and its links move only on the owner's word.

## Facts

Verified 2026-12-20 on 9705c637 (file:line), unless a URL or marked **assumed**.

1. **The stream comes from the working tree.** `scripts/deploy_test.sh` l.119-127 packs with
   `tar --dereference` from `$ROOT/devenv`, `$ROOT`, `$ROOT/vendor` and `$ROOT/sim`: untracked and
   ignored files go too (only `__pycache__` and `*.pyc` are left out). `--config NAME` is checked
   against the local file (l.82-85).
2. **The record (W37.7)** asks the local git only (l.129-185): `COMMIT`, `TREE`, `CHANGES`; a real
   deploy writes `DEPLOYED_AT`, `COMMIT`, `TREE`, `CHANGES` into `deployed.txt` (l.343) after
   removing the earlier one as the first file is replaced (l.332). Exit codes: 1 and 2 locally,
   3 (no marker), 4 (Home Assistant version unknown), 5 (no own VT) on the host.
3. **The dry run** reads no `devenv/local.env` and connects nowhere (l.202-218).
4. **VT and SmartPI** come from links in `vendor/custom_components/` (l.95-103, l.116):
   `versatile_thermostat` → `../versatile_thermostat-12.1.1/…`, `vtherm_smartpi` →
   `../vtherm_smartpi-1.1.3/…`. VT's manifest says `12.1.1` (l.25); SmartPI's says `0.0.0`
   (l.28): its version is only in the folder's name. `vendor/` is git-ignored (`.gitignore` l.16).
5. **The runner reads its checkout.** `devenv/j4/lib.py` l.22 takes `ROOT` as two folders above
   itself and reads `devenv/local.env` there at import (l.23-28), the SSH key from
   `ROOT/devenv/ssh/` (l.183-209). `run.py` writes results into `ROOT/research/` (l.76-79) and
   names the code it tested by the checkout's own `HEAD`, "+changes" where tracked files differ
   (l.95-114, used l.1723). It never reads `deployed.txt`: today a result names the runner's
   checkout, not what the instance runs. `vt_dashboard.py` uses `vt_dashboard.mjs` beside it and
   Playwright from `ROOT/frontend/node_modules` (l.110-111).
6. **The runner sends no file of the checkout to the host.** Its remote commands (`restart.py`,
   `tank.py`, `run.py` l.1405, `device_files.py`) only read logs, kill or start the container, or
   copy the instance's own `otgw.yaml` there (`device_files.py` l.11-15, l.45-49). No J4 module
   imports plugin code; every script that connects imports `lib` (directly, through `run`, or
   inside its `main`: `setup_instance.py` l.691, l.707). The folder is flat, all files mode 644.
7. **The tests** of the deploy (`tests/test_deploy.py`) run the script against stand-ins and real
   local git repositories in a temporary folder (l.605-675), some from a copy of the script in a
   temporary root (l.66-90). J4's tests replace `lib` with a stand-in module
   (`tests/test_j4_scenarios.py` l.30-46).
8. **The tracked deployed paths are complete.** No `.gitattributes` in the repository, so
   `git archive` leaves nothing out by attribute. Every tracked file in the deployed paths is a
   plain file (mode 100644, no links); the page's bundles are tracked. Nothing untracked or
   ignored sits there in this worktree: a stream from the commit carries what the working tree
   carries today, without local extras. Sizes: the plugin 4.3 MiB, the simulator 0.2 MiB,
   `devenv/` 0.6 MiB; the whole tree 20.8 MiB; this repository's packs 36 MiB.
9. **The project's address** is in `scripts/release.py` l.48:
   `https://github.com/Shadow-230/vtherm-smart-boiler`. The repository is public (`CLAUDE.md`).
10. **git** here is 2.39.5. A fetch may name a commit by its full hash (git-fetch(1), "<refspec>");
    a server may accept wants that it did not advertise (protocol-v2). `GIT_CONFIG_GLOBAL=/dev/null`
    and `GIT_CONFIG_NOSYSTEM=1` keep the user's and the system's settings out — among them a
    `url.<base>.insteadOf` that could send github.com to a local folder; `GIT_SSL_NO_VERIFY` turns
    off the certificate check (git(1), "Environment variables").
    <https://git-scm.com/docs/git-fetch>, <https://git-scm.com/docs/protocol-v2>,
    <https://git-scm.com/docs/git>
11. **A hash GitHub serves is not a commit of `qas`.** A commit of any repository in a fork network
    stays reachable by its hash through the upstream repository, even after the fork is deleted
    (GitHub's docs on forks; Truffle Security, "cross fork object reference"). Reachability from
    `qas`'s head must be checked in the fetched history.
    <https://docs.github.com/en/enterprise-server@3.17/pull-requests/reference/forks>,
    <https://trufflesecurity.com/blog/anyone-can-access-deleted-and-private-repo-data-github>
12. **Who may write what** (the guards' table in `CLAUDE.local.md`, as loaded): the coder writes
    neither `scripts/deploy_test.sh` nor `devenv/`; the docs writer not `devenv/README.md`. These
    are the main session's, as W37.7 was; the tests are the test writer's.

**Assumed:** an anonymous HTTPS clone of the public repository works from this machine; the
version that brought `GIT_CONFIG_GLOBAL` is older than 2.39 (W39.2 checks both before use).

## The design

### What the deploy takes

1. It reads its arguments and checks the local things it needs as today (`vendor/` links unless
   `--own-vt`; for a real deploy, `devenv/local.env` and the key) — before any network.
2. In a new, empty folder `.tmp/deploy-<N>-<time>/` it clones from one fixed address, written in
   the script and nowhere else: the project's repository on GitHub over HTTPS, branch `qas` only,
   no tags (`git clone --bare --single-branch --branch qas --no-tags`). git runs with the user's and
   the system's settings off, no `GIT_*` variable of the caller (the list `git_here` unsets today,
   plus `GIT_SSL_NO_VERIFY`), HTTPS as the only protocol (`GIT_ALLOW_PROTOCOL=https`), and no
   prompt (`GIT_TERMINAL_PROMPT=0`). The folder holds only what GitHub sent: no alternates, no
   local object. The checkout's own git is not asked and not changed — no fetch into it, no ref,
   no `FETCH_HEAD`.
3. The commit: `qas`'s head as the clone has it — the same answer, in one step, so `qas` cannot
   move between asking and taking — or the commit named by `--commit <hash>` (W39-Q2). Each answer
   must be a full 40-digit hash; a named commit must be `qas`'s head or an ancestor of it in the
   clone (`git merge-base --is-ancestor`), else it is refused (fact 11).
4. It exports that commit's tree into `export/` beside the clone with `git archive` and `tar -x`,
   and checks there that every deployed path exists (the two compose files, the chosen
   `devenv/config/<NAME>.yaml`, the plugin, the simulator's three integrations, `devenv/j4/`).
   `--config NAME` is checked against the commit, not the working tree.
5. `pack()` stays as it is, with `export/` in place of `$ROOT` for every path but `vendor/`. The
   host step does not change (marker, version, `.incoming`, the order of replacing).
6. After a deploy the host confirmed, `export/` becomes `.tmp/deployed/<N>/`, replacing the
   earlier one, its files made read-only, with the record beside them as `SOURCE.txt`. The clone
   is removed. Any failure before the host step removes the new folder and leaves the earlier
   export and the instance as they were.

Anything odd — GitHub not reached, a clone cut off half-way, an answer that is not a hash, a
commit not on `qas`, a path missing in the commit — refuses with a message naming the cause, new
exit code 6, before the host is contacted: nothing replaced, the earlier record as it was.

### The record

`deployed.txt` and the printed line (`Record: …`) carry:

| Field | Value |
|---|---|
| `DEPLOYED_AT` | UTC time, or `unknown` (as today) |
| `SOURCE` | `github` |
| `REPOSITORY` | the fixed address |
| `BRANCH` | `qas` |
| `BRANCH_HEAD` | `qas`'s head on GitHub at the deploy |
| `COMMIT`, `TREE` | the commit sent and its tree, from the clone; never `unknown` (no answer refuses) |
| `VT`, `SMARTPI` | the `vendor/` folder the link points to (`versatile_thermostat-12.1.1`), checked against `^(versatile_thermostat\|vtherm_smartpi)-[0-9][0-9A-Za-z.+-]*$`, else `unknown`; `own` with `--own-vt` |

`CHANGES` goes: the stream holds the commit's files and nothing else, which a test proves; a count
that is always 0 would only suggest that it could be otherwise. A report and the pull request into
`main` name `COMMIT` from this record, as W37-Q5 (a) asks. `TREE` is what the pull request into
`main` compares.

### The dry run

It clones and exports as a real deploy does — GitHub is the only place it reaches — prints the
record and the list, and removes its folder. It still reads no `devenv/local.env` and keeps
nothing. Lost: a dry run without network.

### The runner

Under W39-Q4 (a) J4 runs from `.tmp/deployed/<N>/devenv/j4/` (`scripts/env.sh python
.tmp/deployed/<N>/devenv/j4/run.py ID…`). `lib.py`, which every connecting script imports
(fact 6), checks before anything connects to Home Assistant:

- it runs from an export the deploy made: its folder is `.tmp/deployed/<N>/devenv/j4/`, with
  `SOURCE.txt` in `.tmp/deployed/<N>/`, and `<N>` equal to `HA_INSTANCE`;
- the project's root — for `devenv/local.env`, `devenv/ssh/`, `frontend/node_modules` and
  `research/` — is the folder that holds `.tmp/deployed/<N>`, never the export itself;
- the instance's own `deployed.txt`, read over SSH as the runner already reads logs, says
  `SOURCE=github` and the same `COMMIT` as `SOURCE.txt`.

Otherwise it stops with one line that says why and how to deploy, before any scenario. `CODE`
becomes that commit (short), so each result names what the instance runs. The in-process tests are
not touched: they replace `lib` (fact 7).

### What is not from GitHub, and stays so

- **VT and SmartPI** from `vendor/`: not in the repository, pinned by their release commits, moved
  only on the owner's word. The record names their folders. CI fetches the same releases by their
  commits; a check of `vendor/` against those pins is out of scope.
- **`devenv/local.env` and `devenv/ssh/`**: the access data, never in git, read as today.
- **The tools**: `scripts/env.sh`, `.venv/`, `frontend/node_modules`. They run the code; they are
  not the code under test.
- **The deploy script itself** runs from the session's checkout. Under W39-Q6 (a) it compares
  itself with `scripts/deploy_test.sh` at `qas`'s head in the clone and refuses where they differ.

## For the owner

Each question has the cautious option first. None of them holds up anything outside W39.

### 🔒 W39-Q1 Which branch

- (a) **`qas` only.** `qas` is the test Home Assistant's source (O10); `main` only ever gets a
  tree `qas` had, and the pull request into `main` compares trees (W37-Q5).
- (b) `qas`, and `main` by `--branch main`, for a check of a release's tree.
- (c) also a work branch by `--branch claude/<topic>`, marked `BRANCH=` in the record. A work
  branch is deleted at its merge, and its test is not a test of a `qas` commit.

**Recommended: (a).** Lost: a test of a change before its merge; that change is merged first and
tested on `qas`, as W37 arranged.

### 🔒 W39-Q2 A named commit

- (a) Only `qas`'s head at the moment of the deploy.
- (b) Also `--commit <full hash>`, accepted only where it is `qas`'s head or an ancestor of it on
  GitHub; a short hash, a tag, a commit on another branch or one GitHub holds only through a fork
  is refused.

**Recommended: (b).** Several instances deployed one after another — the starts criterion runs on
four — then hold the very same commit even if `qas` moved in between, and a commit a report named
can be put back. The record still shows `BRANCH_HEAD` beside `COMMIT`.

### 🔒 W39-Q3 How the code is taken

- (a) **A fresh clone of `qas` for each deploy**, in `.tmp/`, removed after; nothing from any
  earlier run is used. About 36 MiB or less per deploy (fact 8: this repository's packs, every
  branch included).
- (b) A clone kept in `.tmp/` and updated at each deploy: faster; what it held before is still
  checked by hash, but it is a local store that lives on.
- (c) GitHub's tarball of the commit (through `gh`): no git, but no tree to record or compare, and
  it needs the bot's login.

**Recommended: (a).** "Nothing local slips in" then holds by construction; deploys are a few a test
day.

### 🔒 W39-Q4 Where J4's own code comes from

- (a) **From the export of the deployed commit**, as above; the run refuses where the instance's
  record names another commit, or no GitHub source.
- (b) From the session's checkout, refused unless the files of `devenv/j4/` are byte for byte the
  deployed commit's. The session must then stand on that code.
- (c) As today. It does not meet O1.

**Recommended: (a).** Any session can run any deployed commit, and a result names what the instance
runs, not what the session holds.

### 🔒 W39-Q5 A deploy of a local working tree

- (a) **None.** The option does not exist.
- (b) `--local-working-tree`, the record `SOURCE=local`, `COMMIT=none`; the runner refuses such an
  instance.

**Recommended: (a)**, as O1's "never" says. Lost: a quick trial of an unmerged change on the
bench; the in-process tests and a pull request into `qas` cover that.

### 🔒 W39-Q6 The deploy script itself

- (a) **Refused unless it equals the script at `qas`'s head** on GitHub.
- (b) Allowed, the record saying `SCRIPT=differs`.

**Recommended: (a).** An older script — such as the main checkout's, which stands far behind `qas`
(the main session's report; not read here) — would pack its
working tree without saying so. Cost: a session whose checkout is behind on this one file must
update first.

### 🔒 W39-Q7 The full set's marker

- (a) The deploy refuses a commit whose tree has no marker of a passed full run (W37.4).
- (b) **Not required**; the record names the commit, and the full run is read on GitHub if needed.

**Recommended: (b).** Every `qas` commit came in by a pull request that ran the full set once on its
tree (`CLAUDE.md`, the Git rule). (a) would need the bot's login and the workflow's artifacts at
deploy time, and they expire.

### 🔒 W39-Q8 The main checkout

- (a) **Moved once to `qas`'s head after W39 is merged**, on the owner's word, so that the script
  there is W39's (`vendor/` is git-ignored and does not move with it).
- (b) Left as it is. Its script, older than W39 (**assumed** also older than W37.7: the checkout
  was not read), still packs its working tree if anyone runs it.

**Recommended: (a).** With W39 the place of the main checkout no longer decides what is tested;
only its old script is a trap.

## Steps

One pull request into `qas` (the deploy and the runner depend on each other). Each step is undone
by reverting its commit; until the merge, the old deploy is untouched on `qas`.

- 🔒 **W39.0** The owner answers W39-Q1 to W39-Q8 and approves the plan, after the plan critic.
- **W39.1** Test writer, from this plan: the deploy's tests in `tests/test_deploy.py` (below), red
  first. GitHub is stood in by a local bare repository: the test runs a copy of the script with
  the address and the allowed protocol replaced (`file`), as fact 7's copies do; one more test
  pins the real script's address, protocol and branch byte for byte.
- **W39.2** Main session: `scripts/deploy_test.sh` as designed (the coder's guard refuses it,
  fact 12). It first checks, by hand, the two assumptions (an anonymous clone; `GIT_CONFIG_GLOBAL`)
  with `git ls-remote` only, and says the result in the step's note. Its header comment is
  rewritten.
- **W39.3** Test writer: the runner's tests in a new `tests/test_j4_source.py` — `lib.py` loaded
  from a copy laid out as `.tmp/deployed/<N>/devenv/j4/` in a temporary root, with a harmless
  `local.env` and a stand-in `ssh` on `PATH` that answers a given `deployed.txt`.
- **W39.4** Main session: `devenv/j4/lib.py` and `run.py` (`code_under_test`), as designed.
- **W39.5** Code critic on W39.1 to W39.4. Fixes go to a new subagent of the owning role (the main
  session for the script and `devenv/`).
- **W39.6** Docs writer: the documents below, English and Polish, and the board's row. Main
  session: `CLAUDE.md` and `devenv/README.md`.
- **W39.7** Docs critic.
- **W39.8** Pull request into `qas`, "J4 impact" as below; merged once its full run has finished and passed.
- 🔒 **W39.9** After the merge, on the owner's word: the main checkout (W39-Q8), and the first
  deploy, in a session the owner starts. This holds nothing else up.

## The tests

Every negative test asserts the outcome on the stand-in host: the stand-in `ssh` never called (or,
for the runner, no Home Assistant call made), the stand-in instance's `deployed.txt` and files as
they were, the earlier `.tmp/deployed/<N>/` as it was, no clone or export left in `.tmp/`, a
non-zero exit, and one line on standard error naming the cause.

**The deploy — positive**

- P1 The checkout stands on an older commit, with a changed, a staged, an untracked and an ignored
  file in the deployed paths: the stream holds exactly the files of GitHub's `qas` head in those
  paths (names and contents compared), the record `SOURCE=github`, `BRANCH=qas`, `COMMIT` and
  `TREE` of that head, `BRANCH_HEAD` equal to `COMMIT`.
- P2 `--commit` of an ancestor of `qas`'s head: that commit's files; `BRANCH_HEAD` the head.
- P3 `--config starts`: the commit's `starts.yaml` sent as `configuration.yaml`; a name present
  only locally is refused, one present only in the commit is taken.
- P4 The dry run: the record line and the list; no `ssh`, no `local.env` read (a poisoned one, as
  today), nothing left in `.tmp/`.
- P5 After a deploy: `.tmp/deployed/<N>/` holds `devenv/j4/` and `SOURCE.txt` equal to the record,
  its files not writable; a second deploy to the same instance replaces it; another instance's is
  untouched.
- P6 `VT` and `SMARTPI` from the links' folders; `own` with `--own-vt`; a folder name outside the
  pattern gives `unknown`.
- P7 The real script: the project's address (fact 9) over HTTPS, `https` the only protocol, the
  branch `qas`, each pinned byte for byte.

**The deploy — negative** (each with the common outcome above)

- N1 GitHub unreachable: an address with no repository behind it; a stand-in `git` that fails the
  clone.
- N2 An answer that is no hash: a stand-in `git` that prints a short hash, a 64-digit one, a word,
  or nothing for the head.
- N3 A commit GitHub does not hold: `--commit` of a commit that exists only in the checkout.
- N4 A local commit ahead of GitHub: the checkout one commit ahead of `qas` — the stream is
  GitHub's `qas`, not the local commit (a positive check with a negative input).
- N5 A dirty working tree: covered by P1; plus a local file named as a deployed one, under
  `sim/custom_components/`, that the commit does not have — not sent.
- N6 `--branch` or `--commit` with odd values: empty, `-x`, `qas;true`, `../qas`, `qas..main`,
  spaces, `claude/x` (under W39-Q1 (a)); a hash in capitals, of 39 or 41 digits.
- N7 A tag, and a commit that only a tag reaches.
- N8 A commit GitHub holds that is not on `qas`: on another branch of the stand-in, and one
  reachable only through a second repository's objects (the fork case, fact 11).
- N9 The clone cut off half-way: a stand-in `git` that writes part of the folder and exits non-zero;
  and the `git archive` step failing.
- N10 A `vendor/` link missing, or pointing nowhere, without `--own-vt`: refused before GitHub is
  asked.
- N11 The caller's environment points elsewhere: `GIT_DIR`, `GIT_ALTERNATE_OBJECT_DIRECTORIES` to
  the checkout's objects, a `HOME` whose `.gitconfig` sends github.com to a local repository by
  `insteadOf`, `GIT_SSL_NO_VERIFY=1` — the clone still comes from the fixed address with the check
  on (with `file` stood in: from the stand-in, not the redirect).
- N12 The script differs from the one at `qas`'s head (W39-Q6 (a)).
- N13 `.tmp/` not writable, or `.tmp/deployed/<N>` a file: refused before the host.
- N14 The commit lacks a deployed path (a commit from before `j4_faults` existed, under W39-Q2 (b)).
- The host-side tests of today (marker, version, `.incoming`, the record's order) stay, run on the
  stream from the export.

**The runner** (`tests/test_j4_source.py`)

- R1 From an export of commit A, the instance's record `SOURCE=github`, `COMMIT=A`: `lib` loads,
  `CODE` is A's short hash, results go to the root's `research/`, the key and `local.env` are read
  from the root, never from the export.
- R2 The instance's record names commit B: refused before any Home Assistant call; the message
  names A and B.
- R3 No `deployed.txt`, `COMMIT=unknown`, a `SOURCE` other than `github`, a record that cannot be
  read (the stand-in `ssh` fails or times out), a record with a duplicated or garbled `COMMIT`:
  refused.
- R4 `lib.py` run from the checkout, not an export: refused, with the command that deploys.
- R5 The export of instance 2 used with `HA_INSTANCE=3`; `SOURCE.txt` missing or garbled in the
  export: refused.

## J4

No scenario can show this change: it is about how the bench is loaded, not about anything the
plugin does, and no `devenv/j4/*.py` scenario deploys. The pull request's "J4 impact" says so and
names `tests/test_deploy.py` and `tests/test_j4_source.py` instead. Every scenario's start goes
through the changed `lib.py`; the first run after the merge shows that path.

The first real deploy after the merge (W39.9, on the owner's word) is read for: `SOURCE=github`,
`BRANCH=qas`, `COMMIT` equal to `qas`'s head as `gh api repos/Shadow-230/vtherm-smart-boiler/commits/qas`
gives it at that moment, `TREE` equal to that commit's tree, `VT` and `SMARTPI` as the `vendor/`
links; the same in the instance's `deployed.txt`; then the first scenario the owner starts names
that commit in its result line.

## Documents to change

English and Polish alike, in the same pull request:

- `docs/en/testing/test-environment.md` §3 (the deploy takes `qas` from GitHub; the record's new
  fields; `CHANGES` gone; the dry run needs the network; "So deploy from a checkout of the `qas`
  commit…" replaced), §5 and §6 where they show how a run or a deploy is started — and
  `docs/pl/testing/test-environment.md`.
- `docs/en/testing/reports/README.md` "How the J4 part is made" (deployed from GitHub; the runner
  started from `.tmp/deployed/<N>/`; the result names the instance's commit) — and
  `docs/pl/testing/reports/README.md`.
- `docs/en/technical/technical.md` l.125 (the script's one-line description) — and
  `docs/pl/technical/technical.md`.
- `devenv/README.md` l.28 ("Deploy it with this commit") and its run commands (English only; it has
  no Polish twin).
- `docs/en/development/plan.md` and `docs/pl/development/plan.md`: row W39 under "In work" when its
  pull request opens, moved to "Done" with it ("nothing of it is installed by a user").
- No changelog entry: nothing a user installs changes.
- `CLAUDE.md`, proposed wording (main session):
  - A new rule beside "Tests on the test Home Assistant instances are started by the user": "**The
    test Home Assistant takes its code from GitHub** (the owner, 2026-12-20: "Tests should always go
    from the current code on GitHub, never from a local copy."; `plan-deploy-from-github.md`): every
    deploy takes `qas` as GitHub holds it at that moment, or a commit of it named by its full hash,
    into a fresh folder, and sends only that commit's files — never a working tree or a local
    commit. J4 runs from that commit's copy the deploy leaves in `.tmp/deployed/<N>/` and refuses an
    instance whose record names another commit. Only VT and SmartPI come from `vendor/`, and the
    record names their releases."
  - The Git rule's "`qas` is … the source of the test Home Assistant": add "as GitHub holds it
    (W39)".
  - Release step 2: the sentence on the record becomes "…as the deploy's record has it:
    `scripts/deploy_test.sh` takes it from GitHub and keeps beside the instance, as `deployed.txt`,
    the source, the branch, the commit, its tree and VT's and SmartPI's releases (W37.7, W39). A
    record that does not say `SOURCE=github` is not a tested commit, and the report says so."
  - "`vendor/` is shared with the main checkout, from which the test bench is deployed" becomes
    "`vendor/` is shared by every checkout, and the deploy sends VT and SmartPI from it".

## Risks

- **GitHub down or slow**: no deploy. Accepted: the cautious answer, and a test day waits.
- **The repository made private** one day: the anonymous clone fails and the deploy refuses; the
  bot's login would then be needed (out of scope).
- **A contributor's own bench**: the address is the project's, so their deploy takes the project's
  `qas`, not their fork's; they change the address in their fork. The documents say so.
- **An edited export**: `.tmp/deployed/<N>/` is a local folder. Its files are read-only and its
  record is checked against the instance's, but a deliberate edit is not caught. Accepted: the
  rule forbids it, and the next deploy replaces the folder.
- **A worktree removed** takes its `.tmp/deployed/` with it: J4 there refuses until the instance is
  deployed again from another session.
- **Four instances in parallel**: four clones; under W39-Q2 (b) each takes the same `--commit`.
- **Old scripts** in other checkouts (W39-Q6, W39-Q8).

## Out of scope

- How the owner starts a test, and who connects: unchanged.
- `vendor/` checked against CI's pins; moving `vendor/` to a new release.
- The test LXC itself, its marker, the host step of the deploy.
- The plugin, the simulator and the scenarios' checks: no change.
