# Plan W39 — The test Home Assistant gets its code from GitHub, never from a local copy

Status: where this item stands is on [the board](../plan.md).

Plainly: today the deploy packs whatever folder it runs from, and J4 runs that folder's runner.
After W39 the deploy sends only the files of `qas` as GitHub holds it, the record says so, and J4
runs only where the instance holds such a commit and the runner's files are that commit's.

## Where this comes from

- **W39-O1**, the owner, 2026-12-20 (translated from Polish), after the main session reported that
  the main checkout, from which the deploy is made, stands far behind `qas`: "Tests should always
  go from the current code on GitHub, never from a local copy." A decision: this plan says how.
- W37.7 (`plan-ci-stages.md` l.931-940) records the local commit, tree and uncommitted files: it
  shows a local deploy, but does not stop it. W39-O1 replaces W37-Q5 (a)'s "uncommitted changes"
  (l.1056-1066): none can go any more. Notes: `research/2026-12-20-w39-deploy-from-github-facts.md`.

## Facts

Verified 2026-12-20 on 9705c637 (file:line) unless a URL is given or marked **assumed**.

1. **The stream is the working tree**: `scripts/deploy_test.sh` l.119-127 (`tar --dereference`
   from `$ROOT`, `devenv`, `sim`, `vendor`); `--config` checked locally (l.82-85); the deployed
   paths (l.135-137) leave out `devenv/j4/`. The record asks the local git (l.129-185); a real
   deploy removes the old `deployed.txt` (l.332) and writes `DEPLOYED_AT`, `COMMIT`, `TREE`,
   `CHANGES` (l.343). Exits 1-2 here, 3-5 on the host; the dry run connects nowhere (l.202-218).
2. **Three tests run the real script**: `tests/test_deploy.py` l.35, l.322, l.937. Others run a
   copy (l.66-90) or stand-in repositories (l.605-737) with a stand-in host (l.1788-1835).
3. **The runner reads its own checkout**: `devenv/j4/lib.py` l.22 (`ROOT`), l.23-28 (`local.env`
   at import), l.39 (`DIR`), l.183-209 (`ssh()`); `run.py` l.95-114 names the code by the
   checkout's `HEAD` in each result (l.1723). Nothing reads `deployed.txt`.
4. **The runner's code files**: each script puts its folder first on `sys.path` (`run.py` l.20);
   every script that connects imports `lib`. DB1 loads `vt_dashboard.mjs` (`vt_dashboard.py`
   l.110), which loads `../../frontend/e2e/browser.mjs` (l.20, l.196); that imports `./checks.mjs`,
   `./server.mjs` and the bare name `playwright` (l.6-8); `server.mjs` l.28-31 and `browser.mjs`
   l.10 find `.tools/` two folders up. Node looks a bare name up from the importing file upwards,
   never by `NODE_PATH` (<https://nodejs.org/api/esm.html>, "Resolution algorithm").
5. **Eight test files stand in for `lib`** (`types.ModuleType("lib")`, e.g.
   `tests/test_j4_scenarios.py` l.30-46): a check inside the real `lib.py` does not run there.
6. **The address** is `scripts/release.py` l.48; the repository is public. The deployed paths'
   tracked files are plain (mode 100644); there is no `.gitattributes`.
7. **git and GitHub** (the main session, 2026-12-20, git 2.39.5, `git ls-remote` only): with
   every local setting off (`env -i`, step 3's list) GitHub answers `qas`'s head anonymously; for a
   missing repository it asks for a login, so a caller's askpass or credential helper could hand a
   token over. `http.followRedirects` defaults to `initial` (<https://git-scm.com/docs/git-config>).
   **Assumed** (seen at W39.2): a shallow anonymous clone works here as `ls-remote` does.
8. **VT and SmartPI**: the bench's come from `vendor/` links (`deploy_test.sh` l.95-103, l.116),
   outside git; CI's are release commits (`.github/actions/test-env/action.yml` l.55-57).

## The design

**The deploy** (`scripts/deploy_test.sh`):

1. Arguments and local checks as today (`vendor/` links unless `--own-vt`; for a real deploy
   `local.env` and the key) — before any network.
2. `mktemp -d .tmp/deploy.XXXXXX`, removed on exit, error, `INT`, `TERM`, `HUP`. A `deploy.*`
   folder already there (another deploy, or one killed) is left alone and named in one line.
3. Under W39-Q1 (a): `git clone --bare --depth 1 --single-branch --branch qas --no-tags` from the
   one fixed address into it, git under `env -i` with only `PATH`, `HOME=/nonexistent`,
   `LC_ALL=C`, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`,
   `GIT_ALLOW_PROTOCOL=https`, `GIT_NO_REPLACE_OBJECTS=1`, and `-c credential.helper= -c
   core.askPass= -c http.followRedirects=false` (a renamed repository is refused). The checkout's
   own git is neither asked nor changed.
4. `qas`'s head and its tree from the clone, each a full 40-digit hash. Refused where a deployed
   path is missing, where any file under them is not a plain file (`git ls-tree -r`: a link would
   let `tar --dereference` send a local file), or where `--config NAME` is not in the commit.
5. Refused unless the running script equals that commit's `scripts/deploy_test.sh`, byte for byte.
6. The deployed paths extracted (`git archive` | `tar -x`) into the folder; `pack()` reads there
   instead of `$ROOT`; `vendor/` as W39-Q4 says. The host step is unchanged but for the record.
7. A refusal in 2-6: one line naming the cause, exit 6, the host not contacted. The dry run does
   1-6, prints the record and the list, and removes its folder: it now needs the network.

**The record** (`deployed.txt`, and the printed `Record:` line): `DEPLOYED_AT` (as today),
`SOURCE=github`, `COMMIT`, `TREE`. `CHANGES` goes.

**The runner** (W39-Q3 (b)): `lib.py`, at import and before anything connects to Home Assistant,
reads the instance's `deployed.txt` over its `ssh()` and refuses unless it holds exactly one
`SOURCE=github` and one `COMMIT` of 40 hex digits, that commit is in the checkout's objects, and
every runner file — `devenv/j4/*` and `frontend/e2e/browser.mjs`, `checks.mjs`, `server.mjs`
(fact 4) — is a plain file whose `git hash-object --no-filters` is the blob that commit names, with
no other file in `devenv/j4/` but `__pycache__/` (git as in step 3, on the local repository). It
also refuses where `PYTHONPATH` or `NODE_OPTIONS` is set: either adds code before the files
checked. Where bytes differ, the message names `core.autocrlf` as one cause.
`run.py`'s `CODE` becomes that commit. A refusal says what differs and "deploy again, or stand on
that commit".

## Decided without a question, and why

- **Branch `qas` only** (W37's O10: `qas` is the bench's source); **no deploy of a local working
  tree** (W39-O1: "never"); **no full-set marker required**: every `qas` commit came by a pull
  request that ran the full set on its tree (`CLAUDE.md`, the Git rule).
- **The script must equal `qas`'s**: it is part of what must not be a local copy. Cost: a checkout
  behind on that file updates first.
- **The main checkout is left where it is**: its place no longer decides what is tested; an
  instance an old script deploys has no `SOURCE=github`, and the runner refuses it.

## For the owner

Cautious option first; none holds up anything outside W39.

### 🔒 W39-Q1 Consent: a copy of `qas` from GitHub at each deploy

- (a) **A fresh copy of `qas`'s newest state into `.tmp/` at each deploy and dry run, removed when
  it ends.** Nothing of an earlier deploy is used.
- (b) One copy kept in `.tmp/` and updated each time: faster, but a local store that lives on.
- (c) GitHub's packed archive of the head's hash (no login): no tree hash to record, and no check
  of the content by git's own hashes.

**Recommended: (a)**, written into `CLAUDE.md` among the consents (W39-Q3 (a) would add a kept copy).

### 🔒 W39-Q2 Only the newest `qas`, or also an older commit of it

- (a) **Only the newest** — "current code" in W39-O1. Where instances are deployed one after
  another and `qas` moved in between, the records show it; the earlier ones are deployed again.
- (b) Also `--commit <full hash>`, on `qas`'s history only: the whole history, a check that the
  commit is on `qas` (GitHub serves a fork's commits by hash through the upstream, see the notes),
  more tests; a commit from before W39 holds the old runner, which W39-Q3's check refuses anyway.

**Recommended: (a).**

### 🔒 W39-Q3 Where J4's own code runs from

- (a) From a copy of the deployed commit kept per instance in `.tmp/deployed/<N>/`. Literal, but
  DB1 breaks there (fact 4: no Playwright, no `.tools/`), so `frontend/e2e/`, shared with the
  page's browser tests, must change; `lib.py` must find the project above the copy; the copy stays
  on disk; a removed worktree loses it, and another session must deploy again, restarting Home
  Assistant; an edit of the copy is not caught.
- (b) **From the session's checkout, refused unless every runner file is byte for byte the
  deployed commit's** (the design above). No path changes; DB1 as today; any session holding that
  code runs without a second deploy.

**Recommended: (b).** A file whose content is the blob of the commit GitHub served *is* that code.
Lost: the session must hold that commit (fetch `qas`). In both, a runner older than W39 has no
check: only the rule, and its result naming another commit than the record, catch it.

### 🔒 W39-Q4 VT and SmartPI

- (a) **From `vendor/`, as today**, written down as the one exception: not this project's code,
  moved only on the owner's word. First because it changes nothing, not because it is the
  strictest. The record does not name them: the test report takes their versions from the
  `vendor/` folders the links point to (fact 8), as today.
- (b) Fetched at each deploy from their GitHub by CI's pinned release commits (fact 8) into `.tmp/`,
  removed after: the bench follows `qas`'s pins; two more downloads, with their own consent.
- (c) `vendor/` compared with those release commits: the same downloads, still a local copy sent.

**Recommended: (a)** here; (b) can be an item of its own.

## Steps

One pull request into `qas`; until its merge the old deploy stays. The coder's guard refuses
`scripts/deploy_test.sh` and `devenv/`: they are the main session's, as W37.7 was.

- 🔒 **W39.0** The owner answers W39-Q1 to W39-Q4 and approves the plan, after the plan critic.
- **W39.1** Test writer: `tests/test_deploy.py`, red first. **W39.2** Main session:
  `scripts/deploy_test.sh`, its header comment too. Once W39-Q1 is consented, it first runs step
  3's exact clone once by hand into `.tmp/`, removes it, and writes the result into the step's
  note: a clone that fails here stops the build, not the bench after the merge.
- **W39.3** Test writer: `tests/test_j4_source.py`; the eight stand-in `lib`s (fact 5) get the
  name `run.py` reads. **W39.4** Main session: `devenv/j4/lib.py`, `run.py`.
- **W39.5** Code critic; fixes to a new subagent of the owning role. **W39.6** Docs writer: the
  documents below; main session: `CLAUDE.md`, `devenv/README.md`. **W39.7** Docs critic.
  **W39.8** The pull request, merged once its full run has passed.
- 🔒 **W39.9** After the merge, on the owner's word, in a session the owner starts: each instance
  deployed again — until then every J4 run is refused, as no record says `SOURCE=github`.

## The tests

**GitHub stood in**: every run is of a copy of the script whose address is a `file://` bare
repository built from this checkout's `HEAD` (so the listing tests still see the real files; its
`scripts/deploy_test.sh` is the copy), with `GIT_ALLOW_PROTOCOL=file`; a stand-in `git` first on
`PATH` passes to the real one, records its environment and arguments, and leaves a mark on any
`https` or `github.com` argument. **A refusal's outcome**: the stand-in `ssh` never called, the
stand-in instance's files and `deployed.txt` as they were, nothing of the run left in `.tmp/`, a
non-zero exit (6 for steps 2-6), one line on standard error naming the cause.

Deploy, positive:
- P1 The checkout on an older commit plus one local commit, with a changed, staged, untracked and
  ignored file in the deployed paths: the stream is exactly the stand-in head's files there; the
  record `SOURCE=github` with its `COMMIT` and `TREE`, the same in the dry run.
- P2 `--config starts`: the commit's file goes as `configuration.yaml`, also where only it has it.
- P3 The dry run: record and list, no `ssh`, a poisoned `local.env` unread, `.tmp/` clean. The
  tests of fact 2 that ran the real script run the copy.
- P4 The real script, read as text: fact 6's address, `https` only, `qas`, the clone's options,
  the three `-c` settings, the `env -i` list.
- P5 The fate of every block of `tests/test_deploy.py` from l.834 (the helpers above, l.574-831,
  follow what they serve; l.24-560 stay, l.35 and l.322 running the copy):
  - **Stay**, with the four fields, run on the copy against the stand-in: l.880-927 (the record
    kept, dry run and deploy alike, UTC time), l.945-998 (a root with a space or a quote, reached
    through a link, any working directory; `--own-vt`), l.1255-1357 (each deploy and each
    instance, a stop before anything changes, the dry run writes nothing), l.1777-2094 (the earlier
    record's place, a deploy broken off, `.incoming`), l.2212-2280 (the time).
  - **Rewritten for the clone's git**: l.834-871 (the dry run names the stand-in head's commit and
    tree, and the new head after a commit there), l.1573-1645 and l.2095-2173 (the caller's git
    variables: N5), l.2377-2425 (one git answer not a hash: N2), l.2534-end (a replaced commit is
    not followed, in the clone and in the runner's repository).
  - **Go**: l.872-879 (the checkout's detached head), l.928-944 (the real checkout: P3, P4),
    l.999-1254, l.1646-1776, l.2281-2376 (counting, renames), l.1358-1572 (says unknown),
    l.2174-2211 and l.2508-2533 (quoting settings), l.2426-2507 (a status or filter that fails).

Deploy, negative (each with a refusal's outcome, but N5 and N6's leftover and two deploys):
- N1 No repository at the address; the stand-in `git` failing the clone, exiting 0 with half a
  folder, or printing a login prompt.
- N2 Head or tree not a hash: short, 64 digits, capitals, a word, empty, two lines.
- N3 A deployed path missing; a link or non-plain file under them; `--config` only local.
- N4 The running script one byte off the commit's.
- N5 The caller's `GIT_DIR`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_ASKPASS`, `SSH_ASKPASS`,
  `GIT_EXEC_PATH`, `GIT_SSL_NO_VERIFY`, `GIT_SSL_CAINFO`, `GIT_TRACE_CURL`, `GIT_TEMPLATE_DIR`,
  `GIT_CONFIG_PARAMETERS`, a proxy, a `HOME` whose `.gitconfig` has `insteadOf`: `git` sees only
  the allowed list and settings, and the files are the stand-in's.
- N6 `.tmp` unwritable, a file or a link: refused before GitHub. `TERM` or `INT` during the clone:
  its folder removed, the host not contacted. A `deploy.*` leftover: untouched, named, the deploy
  goes on; two deploys at once to two stand-in instances: each its own folder and record.
- N7 A `vendor/` link missing without `--own-vt`: refused before `git` runs.
- N8 No test reaches the real address: the mark absent after every run, and a scan of `tests/`
  finds no run of `scripts/deploy_test.sh` itself.

Runner, under W39-Q3 (b) (`tests/test_j4_source.py`: `lib.py` loaded from a temporary git
repository whose commit A holds the runner files, a harmless `local.env`, a stand-in `ssh` that
answers a given `deployed.txt` and logs each call):
- R1 `SOURCE=github`, `COMMIT=A`, files equal: loads, `run.CODE` is A — also where `HEAD` is
  another commit with the same runner files.
- R2 The record names B, whose `lib.py` differs: refused, naming B and the file.
- R3 `deployed.txt` missing or empty; `SOURCE` absent or other; `COMMIT` short, in capitals,
  `unknown` or twice; `ssh` failing or timing out; `DIR` empty: refused, `ssh` only read the record.
- R4 One byte changed in `run.py` or `browser.mjs`; a file missing; an extra file in `devenv/j4/`;
  a link in a file's place; `COMMIT` not in the objects; the caller's `GIT_DIR` pointing to
  another repository; `PYTHONPATH` or `NODE_OPTIONS` set: refused. Files checked out with
  `core.autocrlf=true`: refused, the message naming it. A `__pycache__/`: passes.
- R5 Drift guard: lib's list of DB1's files equals the relative imports read from
  `vt_dashboard.mjs` and the `frontend/e2e/` modules it reaches.

Under W39-Q2 (b) the commit's cases come on top (not on `qas`, a fork's, a tag); under W39-Q4 (b),
VT's and SmartPI's fetch gets its own N1-N3.

## J4

"J4 impact" names every scenario: each imports `lib.py` and `run.py`, whose start and result line
change; the changed situation is any scenario's first run after W39.9 (the check passes, the result
names the recorded commit). No scenario can bring a refusal about: `tests/test_j4_source.py` covers
them. W39.9 is read for the four fields in each `deployed.txt`, `COMMIT` being `qas`'s head as
`gh api repos/Shadow-230/vtherm-smart-boiler/commits/qas` gives it then.

## Documents to change

English and Polish alike, in the same pull request (docs writer):
- `docs/en/testing/test-environment.md` §3 (the deploy from GitHub, the record, the dry run's
  network, the J4 check), §5 and §6 where a deploy or run starts.
- `docs/en/testing/reports/README.md` "How the J4 part is made"; `docs/en/technical/technical.md`
  l.125 (the script's line).
- `docs/en/specification/references.md`: rows `W39`, `W39-O1`, `W39-Q1` to `W39-Q4`.
- `docs/en/development/plan.md`: row W39, "In work" when the pull request opens, "Done" with it.
- No changelog entry: nothing a user installs changes.

Main session: `devenv/README.md` l.28 (English only); `CLAUDE.md` — a rule after "Tests on the test
Home Assistant instances are started by the user" (W39-O1, the design in two sentences), W39-Q1's
consent, release step 2's record sentence, the `vendor/` sentence ("…the test bench is deployed").

## Risks

- **GitHub down, or the repository private or renamed**: no deploy; a test day waits. **A
  contributor's bench** takes the project's `qas`; they change the address in their fork. **A
  deliberate edit of the check** in `lib.py` is not caught by itself; the rule forbids it.
- **`device_files.py`** rewrites the deployed `otgw.yaml` and puts it back; a crashed X1 leaves an
  instance that differs from its record. It exists today; the next deploy repairs it.
- **Two deploys at once to the same instance** share the host's `.incoming` (`deploy_test.sh`
  l.329-341). It exists today; W39 does not change it.

## Out of scope

How a test is started and who connects; the test LXC and the deploy's host step; `vendor/` against
CI's pins (unless W39-Q4 (b) or (c)); the plugin, the simulator and the scenarios' checks.
