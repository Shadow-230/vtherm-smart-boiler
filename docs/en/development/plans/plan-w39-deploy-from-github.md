# Plan W39 — The test Home Assistant gets its code from GitHub, never from a local copy

Status: where this item stands is on [the board](../plan.md).

Plainly: the deploy sends only the files of `qas` as GitHub holds it, with VT and SmartPI the
tests' releases and the newest (or as the owner decided); the record says so; J4 runs only where
the instance holds such a commit and the runner's files are that commit's.

## Where this comes from

- **W39-O1**, the owner, 2026-12-20 (translated from Polish), after the main session reported that
  the main checkout, from which the deploy is made, stands far behind `qas`: "Tests should always
  go from the current code on GitHub, never from a local copy." A decision: this plan says how.
- The owner's answers to W39-Q1 to W39-Q4, 2026-12-20 (below), and a rule of its own: "New versions
  of VT or SmartPI: a check, and a question to me whether we change; never on your own." It goes
  into `CLAUDE.md`'s "Always the newest" by its own pull request (#563); this plan applies it.
- W37.7 (`plan-w37-ci-stages.md` l.931-940) records the local commit, tree and uncommitted files: it
  shows a local deploy, but does not stop it. W39-O1 replaces W37-Q5 (a)'s "uncommitted changes"
  (l.1056-1066): none can go any more. Notes: `research/2026-12-20-w39-deploy-from-github-facts.md`.

## Facts

Verified 2026-12-20 on 9705c637 and ecc11468 (file:line) unless a URL or a check by hand is named.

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
   The main session, 2026-12-20, read-only, nothing kept: step 3's exact clone works anonymously
   from this machine (6.8 MB, a few seconds); `rev-parse`, `ls-tree -r` and `git archive | tar -x`
   work on it; all 185 files in the deployed paths are mode 100644.
8. **VT and SmartPI**: the bench's come from the `vendor/custom_components/` links
   (`deploy_test.sh` l.95-103, l.116), outside git. The tests' are pinned in
   `.github/actions/test-env/action.yml` l.55-61: per component `fetch <owner>/<repo> <commit>
   <name>-<version>` (VT's line split by a `\`) and `ln -s ../<name>-<version>/custom_components/…`;
   `scripts/ci_select.py` reads the same lines (`_FETCH` l.71, `_action_pins` l.707-714). The
   bench's links have exactly CI's form, `../<name>-<version>/custom_components/<name>` (the main
   session, 2026-12-20, `ls -la`).
9. **CI's "newest"** (`.github/workflows/tests.yml` l.609-628): `gh api repos/<repo>/releases/latest`
   for the tag, `commits/tags/<tag>` for its commit, compared with the pin by `ci_select.py`
   `differs` (l.772-783). GitHub's latest release is "the most recent non-prerelease, non-draft
   release, sorted by the created_at attribute"; reads without a login: 60 an hour per address,
   then 403 or 429 (GitHub's REST docs, "Get the latest release" and "Rate limits"; URLs in the
   notes). `gh` sends the bot's token, so the deploy does not use it. This machine has no `jq`.
   The main session, 2026-12-20: step 7's `curl` under `env -i` answers without a login for both
   repositories (neither draft nor pre-release; the headers give a limit of 60 an hour); `git
   ls-remote` gives one line for each tag (both lightweight), its commit equal to the pin's.

## The design

**The deploy** (`scripts/deploy_test.sh`):

1. Arguments and local checks as today (`vendor/` links unless `--own-vt`; for a real deploy
   `local.env` and the key) — before any network. `--owner-declined` (step 7) is checked for form.
2. `mktemp -d .tmp/deploy.XXXXXX`, removed on exit, error, `INT`, `TERM`, `HUP`. A `deploy.*`
   folder already there (another deploy, or one killed) is left alone and named in one line.
3. `git clone --bare --depth 1 --single-branch --branch qas --no-tags` from the one fixed address
   into it, git under `env -i` with only `PATH`, `HOME=/nonexistent`, `LC_ALL=C`,
   `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`,
   `GIT_ALLOW_PROTOCOL=https`, `GIT_NO_REPLACE_OBJECTS=1`, and `-c credential.helper= -c
   core.askPass= -c http.followRedirects=false` (a renamed repository is refused). The checkout's
   own git is neither asked nor changed.
4. `qas`'s head and its tree from the clone, each a full 40-digit hash. Refused where a deployed
   path is missing, where any file under them is not a plain file (`git ls-tree -r`: a link would
   let `tar --dereference` send a local file), or where `--config NAME` is not in the commit.
5. Refused unless the running script equals that commit's `scripts/deploy_test.sh`, byte for byte.
6. **The releases are the tests'** (W39-Q4's condition; not with `--own-vt`). From the commit's own
   `action.yml` (`git show`, never the checkout's), per `versatile_thermostat` and `vtherm_smartpi`:
   exactly one `fetch` line (a `\` joins the next line) whose repository's name and folder's
   prefix are the component's, a 40-digit commit, a folder `<name>-<version>` (`<version>`:
   `[0-9][0-9A-Za-z.+-]*`); the owner part, which goes into two addresses, of letters, digits,
   `-`, `_`, `.`, never `.` or `..`. Refused where a pin is missing, doubled or malformed, or the
   link's `readlink` is not exactly `../<that folder>/custom_components/<name>`, as CI makes it.
   This proves the bench holds the tests' release's folder; not the files inside it (Risks).
7. **The newest release, the owner's decision** (not with `--own-vt`). Per component, CI's source
   and meaning (fact 9), without `gh`: one read of the API's `repos/<owner>/<repo>/releases/latest`
   by `curl -q --proto =https --max-time 60 -o <body file> -w '%{http_code}'` (no `--fail`, `-L`,
   `-n` or header) under `env -i` (`PATH`, `HOME=/nonexistent`, `LC_ALL=C`): the status apart from
   the body. Only 200 goes on; `python3 -I` reads the body from standard input: one JSON object,
   `draft` and `prerelease` false, `tag_name` matching `v?[0-9][0-9A-Za-z.+-]*`. The tag's commit by
   `git ls-remote` of `refs/tags/<tag>` and `refs/tags/<tag>^{}` (git as in step 3): only a line
   whose ref is exactly one of the two counts (git matches the pattern against a ref's tail), the
   `^{}` line's commit preferred. As `differs` does, that commit is compared with the pin's:
   - equal: goes on, the line saying "the newest release";
   - a newer release: stops, naming both, with "the owner decides: update the pins first, or
     deploy with `--owner-declined <name>=<tag>` on the owner's word";
   - the newest older than the pin (a release withdrawn): stops, saying the pin is ahead of the
     newest release;
   - `--owner-declined`, once per component at most, lets it go on only where `<tag>` is the newest
     just read and differs from the pin: a later release stops the deploy again.
   As built: the pin's version standing on another commit (a tag moved) stops like a newer
   release; `--owner-declined` where the newest is the pin is refused ("nothing to decline").
   Not read (no answer, a status other than 200, an answer that is no version): refused, naming the
   status; 403 or 429 say "probably GitHub's hourly limit for reads without a login: wait". Two
   reads of the API per deploy or dry run: four instances with a dry run use 16 of 60 (the two
   `git ls-remote` calls are not counted by that limit).
8. The deployed paths extracted (`git archive` | `tar -x`) into the folder; `pack()` reads there
   instead of `$ROOT`; `vendor/` as today. The host step is unchanged but for the record.
9. A refusal in 2-8: one line naming the cause, exit 6, the host not contacted, nothing replaced.
   The dry run does 1-8 with the same refusals, prints the record and the list, and removes its
   folder: it shows what a deploy would do, and needs the network.

**The record** (`deployed.txt`, and the printed `Record:` line): `DEPLOYED_AT` (as today),
`SOURCE=github`, `COMMIT`, `TREE`, `VT` and `SMARTPI` (the pins' versions, step 6), `VT_NEWEST` and
`SMARTPI_NEWEST` (the tags of step 7); those four `own` with `--own-vt`. `CHANGES` goes. Each new
field is checked against its pattern again just before the host's command is built.

**The runner** (W39-Q3 (b)): `lib.py`, at import and before anything connects to Home Assistant,
reads the instance's `deployed.txt` over its `ssh()` and refuses unless it holds exactly one
`SOURCE=github` and one `COMMIT` of 40 hex digits, that commit is in the checkout's objects, and
every runner file — `devenv/j4/*` and `frontend/e2e/browser.mjs`, `checks.mjs`, `server.mjs`
(fact 4) — is a plain file whose `git hash-object --no-filters` is the blob that commit names, with
no other file in `devenv/j4/` but `__pycache__/` (git as in step 3, on the local repository). It
refuses where `PYTHONPATH` or `NODE_OPTIONS` is set (either adds code before the files checked);
where bytes differ, the message names `core.autocrlf` as one cause and says "deploy again, or stand
on that commit". `run.py`'s `CODE` becomes that commit. As built (W39.5's findings): it also
refuses where `lib.py` itself is a link (its checkout would then not be the scripts' beside it) and
where `TEST_HA_SSH_USER` is missing or no user's name; `PYTHONPATH`, `NODE_OPTIONS`,
`PYTHONPYCACHEPREFIX` and the link are refused first, before `devenv/local.env` is read. What is
read after the start is compared as it is read: a runner module Python imports later (some are
imported inside functions, minutes into a run) is compiled from its file only where the bytes are
still the commit's, never from a cached `.pyc`, and fails the scenario otherwise; and
`lib.runner_changed()` compares the files again, with no read of the host, just before DB1 starts
Node. The deploy packs its stream into the folder before the host is contacted: a file `tar`
cannot read is a refusal, not a record of a deploy that lacks it.

## Decided without a question, and why

- **Branch `qas` only** (W37's O10: `qas` is the bench's source); **no deploy of a local working
  tree** (W39-O1: "never"); **no full-set marker required**: every `qas` commit came by a pull
  request that ran the full set on its tree (`CLAUDE.md`, the Git rule).
- **The script must equal `qas`'s**: it is part of what must not be a local copy. Cost: a checkout
  behind on that file updates first.
- **The main checkout is left where it is**: its place no longer decides what is tested; an
  instance an old script deploys has no `SOURCE=github`, and the runner refuses it.
- **W39-Q4's "before each one" is read as before each deploy**; the owner's decision reaches it as
  `--owner-declined` naming the newest seen (step 7), never a standing setting.
- **`--own-vt` stays outside W39-Q4's condition**: it sends no VT and no SmartPI, the instance runs
  the ones installed in it, and it is used only on the owner's word for that deploy (the owner,
  2026-11-17: versions change only on the user's word, `scripts/deploy_test.sh` l.21-25). The
  record says `own`; a test report then says where it read the instance's versions. The main
  session tells the owner this reading.

## For the owner

Cautious option first. All four are answered.

### 🔒 W39-Q1 Consent: a copy of `qas` from GitHub at each deploy

- (a) **A fresh copy of `qas`'s newest state into `.tmp/` at each deploy and dry run, removed when
  it ends.** Nothing of an earlier deploy is used.
- (b) One copy kept in `.tmp/` and updated each time. (c) GitHub's packed archive of the head.

**Decided (the owner, 2026-12-20): (a).** It is also the consent: a fresh copy of `qas` from
GitHub into `.tmp/` at each deploy and dry run, removed when it ends; written into `CLAUDE.md`.

### 🔒 W39-Q2 Only the newest `qas`, or also an older commit of it

- (a) **Only the newest** — "current code" in W39-O1. Where instances are deployed one after
  another and `qas` moved in between, the records show it; the earlier ones are deployed again.
- (b) Also `--commit <full hash>` on `qas`'s history.

**Decided (the owner, 2026-12-20): (a).**

### 🔒 W39-Q3 Where J4's own code runs from

- (a) From a copy of the deployed commit kept per instance in `.tmp/deployed/<N>/`.
- (b) **From the session's checkout, refused unless every runner file is byte for byte the
  deployed commit's** (the design above). Lost: the session must hold that commit (fetch `qas`).

**Decided (the owner, 2026-12-20): (b).**

### 🔒 W39-Q4 VT and SmartPI

- (a) **From `vendor/`, as today**, written down as the one exception: not this project's code,
  moved only on the owner's word. First because it changes nothing, not because it is the strictest.
- (b) Fetched at each deploy by CI's pinned release commits. (c) `vendor/` compared with them.

**Decided (the owner, 2026-12-20):** "(a), if the releases are the same as in the tests, and before
each one the newest version is verified and the decision on an update is taken by me." Built as
steps 6 and 7 of the deploy; the record names both releases again.

## Steps

One pull request into `qas`; until its merge the old deploy stays. The coder's guard refuses
`scripts/deploy_test.sh` and `devenv/`: they are the main session's, as W37.7 was.

- ✅ 🔒 **W39.0** The owner answered W39-Q1 to W39-Q4 (2026-12-20); the plan carries the answers.
- ✅ **W39.1** Test writer: `tests/test_deploy.py`, red first; the releases' checks (P6-P8, N9-N12)
  in `tests/test_deploy_releases.py`. ✅ **W39.2** Main session: `scripts/deploy_test.sh`, its
  header comment too. Its note records the hand checks of 2026-12-20 (facts 7-9: the clone, the
  two reads, the tags' commits, the links' form): a clone or read that failed there would have
  stopped the build, not the bench after the merge.
  As built: step 6 runs for both components before step 7's first read of GitHub; the commit's
  files are read with `git cat-file blob`; `TAR_OPTIONS` and `CDPATH` are unset at the start;
  a refused clone quotes git's own `fatal:` line, made plain and cut at 200 characters. Hand
  checks, 2026-12-20/21: on a stand-in of GitHub on disk, a dry run, a deploy to a stand-in host
  and every refusal; against the real GitHub, read-only, a dry run of a scratch copy cloned
  `qas` and stopped at step 5, as it must while `qas` holds the old script, and steps 6 and 7 on
  the real `action.yml` and the real `vendor/` found the links the tests' releases and VT 12.1.1
  and SmartPI 1.1.3 the newest, at the pins' commits. Faults the tests found, fixed: two
  deploys started at the same moment both made `.tmp`, one refusing; bytes that are no text in
  git's words left the refusal without them.
- ✅ **W39.3** Test writer: `tests/test_j4_source.py`; the eight stand-in `lib`s (fact 5) get the
  name `run.py` reads. ✅ **W39.4** Main session: `devenv/j4/lib.py`, `run.py`; after W39.5 also
  `vt_dashboard.py` (the second check before Node starts).
- ✅ **W39.5** Code critic, two rounds (the second in two parts: the runner and the script; the
  deploy's tests); fixes to a new subagent of the owning role, the script's and the runner's by
  the main session. No blocker in either round; what was taken is in "The design" and in W39.2
  above, what was left open in "Risks". ✅ **W39.6** Docs writer: the
  documents below; main session: `CLAUDE.md`, `devenv/README.md`. ✅ **W39.7** Docs critic.
  ✅ **W39.8** The pull request, merged once its full run has passed.
- 🔒 **W39.9** After the merge, on the owner's word, in a session the owner starts: each instance
  deployed again — until then every J4 run is refused, as no record says `SOURCE=github`.

## The tests

**GitHub stood in**: every run is of a copy of the script. The copy replaces the project's address
by a `file://` bare repository built from this checkout's `HEAD` (so the listing tests still see
the real files; its `scripts/deploy_test.sh` is the copy, its `action.yml` written per test), the
upstreams' `https://github.com/` by `file://` stand-in repositories with light and annotated tags,
and `GIT_ALLOW_PROTOCOL=https` by `file`; it keeps the API's `https://api.github.com/…` address.
A stand-in `git` and a stand-in `curl` first on `PATH` record their environment and arguments.
The stand-in `git` passes `file://` addresses to the real one and never a real one; the stand-in
`curl` never runs the real one and answers from a file the test gives (status, body, exit code,
delay). **The mark** means a real `git` or `curl` would have been handed a real address
(`github.com` or `api.github.com`): the stand-in `git` leaves it on any such address, the stand-in
`curl` where it is called with no answer file given.
**A refusal's outcome**: the stand-in `ssh` never called, the stand-in instance's files and
`deployed.txt` as they were, nothing of the run left in `.tmp/`, a non-zero exit (6 for steps
2-8), one line on standard error naming the cause.

Deploy, positive:
- P1 The checkout on an older commit plus one local commit, with a changed, staged, untracked and
  ignored file in the deployed paths: the stream is exactly the stand-in head's files there; the
  record `SOURCE=github` with its `COMMIT` and `TREE`, the same in the dry run.
- P2 `--config starts`: the commit's file goes as `configuration.yaml`, also where only it has it.
- P3 The dry run: record and list, no `ssh`, a poisoned `local.env` unread, `.tmp/` clean. The
  tests of fact 2 that ran the real script run the copy.
- P4 The real script, read as text: fact 6's address, `https` only, `qas`, the clone's options,
  the three `-c` settings, the `env -i` lists; the API's address, `curl`'s options (`-q`, `--proto
  =https`, `--max-time 60`, `-w '%{http_code}'`, the body in a file; no `--fail`, `-L`, `-n` or
  header); `git` and `curl` called by name, never by path, so the stand-ins catch every call.
- P5 The fate of every block of `tests/test_deploy.py` from l.834 (the helpers above, l.574-831,
  follow what they serve; l.24-560 stay, l.35 and l.322 running the copy):
  - **Stay**, with the record's fields, run on the copy against the stand-in: l.880-927 (the record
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
- P6 Links equal the pins and the newest equals them (a light and an annotated tag): goes on;
  `VT`, `SMARTPI` the pins' versions, `*_NEWEST` the tags, the line saying "the newest". With
  `--own-vt`: no comparison, no read (`curl` never called), the four fields `own`.
- P7 A newer VT, SmartPI or both, with `--owner-declined` naming each newest: goes on; the record
  shows the release deployed and the newest seen.
- P8 Drift guard, on the real `action.yml` only: the deploy's pins are `_action_pins`'s commits,
  and their folders are those of the `ln -s` lines (on a doubled pin the deploy stays stricter).

Deploy, negative (each with a refusal's outcome, but N5 and N6's leftover and two deploys):
- N1 No repository at the address; the stand-in `git` failing the clone, exiting 0 with half a
  folder, or printing a login prompt.
- N2 Head or tree not a hash: short, 64 digits, capitals, a word, empty, two lines.
- N3 A deployed path missing; a link or non-plain file under them; `--config` only local.
- N4 The running script one byte off the commit's.
- N5 The caller's `GIT_DIR`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_ASKPASS`, `SSH_ASKPASS`,
  `GIT_EXEC_PATH`, `GIT_SSL_NO_VERIFY`, `GIT_SSL_CAINFO`, `GIT_TRACE_CURL`, `GIT_TEMPLATE_DIR`,
  `GIT_CONFIG_PARAMETERS`, `GH_TOKEN`, `GITHUB_TOKEN`, `CURL_HOME`, a proxy, a `HOME` with a
  `.gitconfig` (`insteadOf`) and a `.curlrc` (a header): `git` and `curl` see only their lists and
  settings, no token or header goes out, the files are the stand-in's.
- N6 `.tmp` unwritable, a file or a link: refused before GitHub. `TERM` or `INT` during the clone:
  its folder removed, the host not contacted. A `deploy.*` leftover: untouched, named, the deploy
  goes on; two deploys at once to two stand-in instances: each its own folder and record.
- N7 A `vendor/` link missing without `--own-vt`: refused before `git` runs.
- N8 No test reaches a real address: no run left the mark, and a scan of `tests/` finds no run of
  `scripts/deploy_test.sh` itself.
- N9 The pins: a link to another release's folder, an absolute or otherwise spelled link; a pin
  line missing, doubled (even the same), with a short commit, a folder without a version, a
  repository not the component's, an owner `.`, `..` or with a `/`; the two pins swapped (VT's
  line naming SmartPI's folder); a pin's version carrying a quote or `$`.
- N10 The newest differs from the pin without `--owner-declined`: newer — stops, naming both tags
  and the two ways on; older — stops, saying the pin is ahead of the newest release.
- N11 An answer that will not do: empty, not JSON, an array, two objects, no `tag_name`, a tag that
  is no version or carries a quote or `$`, `draft` or `prerelease` true; status 301 with its body
  (no `tag_name`); the tag missing upstream, only a ref that merely ends in `/refs/tags/<tag>`, two
  different commits, no hash. A read that fails: `curl` exiting non-zero, a timeout, 404, 403 and
  429 (the "probably GitHub's hourly limit" message, the status named).
- N12 `--owner-declined`: naming another tag than the newest (the bench's own one included), given
  where nothing newer is out, an unknown component, twice for one, a malformed value, with
  `--own-vt` (the last four before any network).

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

## J4

"J4 impact" names every scenario: each imports `lib.py` and `run.py`, whose start and result line
change; the changed situation is any scenario's first run after W39.9 (the check passes, the result
names the recorded commit). No scenario can bring a refusal about: `tests/test_j4_source.py` covers
them. W39.9 is read for the record's fields in each `deployed.txt`, `COMMIT` being `qas`'s head as
`gh api repos/Shadow-230/vtherm-smart-boiler/commits/qas` gives it then, `VT` and `SMARTPI` the pins.

## Documents to change

English and Polish alike, in the same pull request (docs writer):
- `docs/en/testing/test-environment.md` §3 (the deploy from GitHub; the two checks of VT and
  SmartPI, the stop where a newer release is out and `--owner-declined`; the record; the dry run's
  network; the J4 check), §5 and §6 where a deploy or run starts.
- `docs/en/testing/reports/README.md` "How the J4 part is made" (VT's and SmartPI's versions from
  the record); `docs/en/technical/technical.md` l.125 (the script's line).
- `docs/en/specification/references.md`: rows `W39`, `W39-O1`, `W39-Q1` to `W39-Q4`.
- `docs/en/development/plan.md`: row W39, "In work" when the pull request opens, "Done" with it.
- No changelog entry: nothing a user installs changes.

Main session: `devenv/README.md` l.28 (English only); `CLAUDE.md` — a rule after "Tests on the test
Home Assistant instances are started by the user" (W39-O1, the design in two sentences, and: before
each deploy the bench's VT and SmartPI are checked against the tests' pins and the newest releases,
the owner deciding on an update); W39-Q1's consent in the owner's words among the consents; release
step 2's record sentence; the `vendor/` sentence ("…the test bench is deployed").

## Risks

- **GitHub down, or the repository private or renamed**: no deploy; a test day waits. **A
  contributor's bench** takes the project's `qas`; they change the address in their fork. **A
  deliberate edit of the check** in `lib.py` is not caught by itself; the rule forbids it. **A
  runner older than W39** has no check: only the rule, and its result naming another commit.
- **`--owner-declined` names a tag, not its commit**: a declined tag moved upstream to another
  commit passes under the same word. The bench runs the tests' pin either way, whose commit step 6
  and step 7 do check; the word is only "this release is known and left out".
- **`--own-vt` is guarded by the rule alone**: the instance then runs whatever VT and SmartPI it
  holds, and the record says `own`.
- **Between `runner_changed()` and Node's own read** of the browser script a file can still change:
  an instant, not closed.
- **A cached `.pyc`** is what Python runs where its source's time and size match, whatever the
  bytes. Modules imported after `lib.py` never come from one; the started script itself never
  does; `lib.py` and a module imported before it could, where files were restored with their
  times kept (git never keeps them). Not closed.
- **A caller's exported shell functions or `BASH_ENV`** can replace the tools the deploy calls by
  name (`tar` among them); git and curl run under `env -i`. That is a deliberate act, which the
  rule forbids; the script does not guard against it.
- **`devenv/local.env` is read in two ways**: the deploy sources it, the runner reads plain
  `KEY=value` lines. A quoted value works in the first and not in the second; the runner's
  refusals say so where they can.
- **`vendor/`'s files are not compared** with the release's: step 6 proves the folder, not its
  content. Comparing the files with the release commit's list on GitHub would need a read at each
  deploy and its own consent: out of scope.
- **`device_files.py`** rewrites the deployed `otgw.yaml` and puts it back; a crashed X1 leaves an
  instance that differs from its record. It exists today; the next deploy repairs it.
- **Two deploys at once to the same instance** share the host's `.incoming` (`deploy_test.sh`
  l.329-341). It exists today; W39 does not change it.

## Out of scope

How a test is started and who connects; the test LXC and the deploy's host step; `vendor/`'s files
against the releases' content, and moving `vendor/` or the pins (the owner's word, by its own pull
request); the plugin, the simulator and the scenarios' checks.
