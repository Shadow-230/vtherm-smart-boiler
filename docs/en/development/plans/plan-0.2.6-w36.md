# Plan 0.2.6, W36 — A release made from `main` with no file changed (the SmartPI model)

Status: planned 2026-12-17, approved by the owner the same day with W36-Q1 … W36-Q5 answered;
built the same day (W36.0 … W36.7 ✅). Built only at the owner's word, through the flow of
`CLAUDE.md` ("Building a step with subagents"), on its own branch with one pull request to `dev`.
The owner's answers (2026-12-17): Q1 (a), Q2 (a), Q3 (b), Q4 (a), as recommended; Q5 (b), not
hidden, as SmartPI. Nothing here
touches control: no value written to a boiler changes, no control code changes. Revised the same
day after an independent critique (the guards on published releases, not on tags; the zip from
the tag's tree; the bookkeeping item by item; Q3's recommendation; Q5). History once built: only
the ✅ of a finished step is added.

What W36 saves, plainly: per release, the preparation pull request and its full test run, and
the version written into 18 files. The runs of `dev` → `qas` → `main` stay as they are.

## Where this comes from

- Today a release needs a pull request of its own before the tag: the version in `manifest.json`
  and `RELEASE` in `tests/test_release.py`, the changelog's `[X.Y.Z]` section, the version in the
  README pair and the user guide (EN, PL), the test report renamed, the plans' notes (`CLAUDE.md`,
  "How a release is made", step 1; 0.2.6's preparation, commit 1224b2f8, changed 18 files). That
  pull request then rides `dev` → `qas` → `main` before the owner can tag.
- SmartPI releases from `main` with no file changed: the repository's manifest holds `0.0.0`, the
  workflow writes the tag's version into the zip's manifest, drafts the release with the zip, and
  the author publishes. The owner asked for the same (2026-12-16/17).
- Earlier analysis: `research/2026-11-29-smartpi-release-flow.md` (why `zip_release` was left out
  in November: with only a pre-release, the first install took `main`, which has no zip). That
  reason is gone: regular releases exist since 0.2.4.

## The owner's decisions (2026-12-16/17)

- **D1 The SmartPI model.** The owner pushes the tag on `main`; the workflow writes the tag's
  version into `manifest.json` inside the zip and drafts the release with the zip; the owner
  publishes the draft. No pull request before the tag names the version; no file is changed for a
  release.
- **D2** The repository's `manifest.json` holds `"0.0.0"`, as SmartPI's.
- **D3** `hacs.json` gets `"zip_release": true` and `"filename": "vtherm_smart_boiler.zip"`, so HACS
  and the Marketplace install the release's zip.
- **D4** The release notes come from the changelog's `[Unreleased]`, in the owner's format
  (`CLAUDE.md`, "How a release is made": **Changed**, **Fixed**, **Diagnostics**). After a release,
  Claude files the bookkeeping in `dev` as documents only, riding with the next changes:
  `[Unreleased]` moved under `[X.Y.Z] — <date>`; the test report `unreleased.md` → `X.Y.Z.md`, EN
  and PL; the plans' notes.
- **D5** README and the user guide (EN, PL) name no version ("install the newest release"). Update
  notes go into the changelog's items.
- **D6** Releases are mutable (the owner changed the setting). `CLAUDE.md` still says they are
  immutable: corrected here.

## Facts

Verified (2026-12-16/17; file:line on `dev` 2ffbb0e8 unless a URL):

1. **SmartPI** (`KipK/vtherm_smartpi`, master, `.github/workflows/release.yml`, read 2026-12-17):
   on a tag `X.Y.Z` or `X.Y.Z-rc.N`, `yq -i` writes the tag into the manifest's `version` in the
   runner's checkout, `cd custom_components/vtherm_smartpi && zip -r ../../vtherm_smartpi.zip .` (the
   files at the zip's top), `softprops/action-gh-release` makes a **draft** (`prerelease` for
   `-rc.`) with the zip. `hacs.json`: `zip_release: true`, `filename: vtherm_smartpi.zip`; its
   `manifest.json` reads `0.0.0`, the 1.1.3 zip's reads 1.1.3. Its tags have no `v`; ours keep it.
2. **The Marketplace** (home-assistant/core 2026.11.3, `homeassistant/components/marketplace/
   repositories/base.py`, read 2026-12-17):
   - with `zip_release` and a `filename`, `_async_download_version` downloads
     `releases/download/<ref>/<filename>` (`should_try_releases` requires the `.zip` suffix) and
     extracts it with `extractall` into the integration's folder: the files are expected at the
     zip's top, as `package()` writes them today (`scripts/release.py:174-185`);
   - `async_get_repository_manifest` reads `hacs.json` at `version_to_install()` — the newest
     regular release, or a pre-release with the repository's Pre-release switch on. So each
     release is installed as its own tag's `hacs.json` says: up to 0.2.6 the tag's files, from the
     first tag after W36 the zip;
   - before it replaces the old content, it checks the written manifest
     (`integration.py` `async_check_written_content` → `_check_loadable_manifest`), and on any
     failure restores the old content (`base.py` `_async_write_content`, `_restore_backups`). A
     missing zip or a bad manifest leaves the installed version; only a zip with a good manifest
     but broken code is installed (checked by the main session, 2026-12-17);
   - `hide_default_branch` is only passed to the page (`websocket/repository.py`,
     `marketplace_repository_info`); `repositories/base.py` does not read it.

   **HACS** (hacs/integration, main, `custom_components/hacs/repositories/base.py`, read
   2026-12-17): `async_get_hacs_json` reads `hacs.json` at `version_to_download()`;
   `should_try_releases` takes the release's zip only off the default branch — the default branch
   installs its own files. A backup is restored when the download's checks fail on an installed
   repository. `hide_default_branch`, per HACS's documentation (hacs.xyz, "Publish": "Tells HACS to
   not offer downloading the default branch"), is read by the page only (`websocket/repository.py`).
3. **Our releases** (`gh api …/releases`, 2026-12-17): `v0.2.4`, `v0.2.5`, `v0.2.6`, all regular,
   all `immutable: false`, each carrying `vtherm_smart_boiler.zip`; the only tags are these three.
   A reader that applied `main`'s `hacs.json` to an older release would still find its zip.
4. **Our workflow** `.github/workflows/release.yml`: on a pushed tag `v<X.Y.Z>`, `-beta.N` or
   `-rc.N`; checks the tag is on `main` (l.32-37); runs `scripts/release.py <tag> --notes --package
   --output` (l.39-45); drafts with `--draft --verify-tag` (`--prerelease` for a pre-release) or,
   where a release exists, `gh release upload --clobber` (l.47-63). Its header comment (l.9-10) says
   HACS and the Marketplace install the tag's files: changing it needs the `workflow` scope for
   one push.
5. **`scripts/release.py`**: `version_of` (l.53), `previous_tag` (l.82, any kind),
   `changelog_section` (l.116, refuses a missing or empty `[X.Y.Z]`), `prepare` (l.129, refuses a
   manifest version other than the tag's, l.134-138), `package` (l.174, zips the **working
   folder**, untracked and rebuilt files included), `main` (l.188, no `root` parameter, the tags
   from `git_tags()`, l.156-171, which returns `[]` on any git error, so a guard resting on it
   would pass silently). It runs on the runner's Python 3.12. `TAG` (l.27) accepts leading zeros
   (`v0.02.7`).
6. **The tests that hold the version today** (`tests/test_release.py`): `RELEASE` (l.30),
   `test_manifest_version_is_this_release` (l.92), `test_a_pre_release_version_is_one_home_assistant_accepts`
   (l.98, uses `RELEASE`), `test_a_release_tag_is_checked_against_the_manifest_and_the_changelog`
   (l.525), `test_release_notes_join_the_changelogs_wrapped_lines` (l.563, reads `[RELEASE]`),
   `test_release_notes_compare_with_the_version_before` (l.617), `test_this_release_can_be_tagged`
   (l.638), `test_the_release_package_holds_the_integration_folder` (l.647),
   `test_release_script_writes_the_outputs` (l.668), `test_the_release_workflow_drafts_from_a_tag_on_main`
   (l.685), `test_hacs_installs_the_tag_not_a_zip` (l.716), `test_hacs_manifest` (l.255, already
   allows `zip_release` and `filename`).
7. **The version at runtime**: `coordinator._plugin_version` (`coordinator.py:4418`) goes to the
   diagnostics (l.1784), the MCP data (`llm.py:1194`) and the journal (`journal.py:191`), whose
   start cause is "update" where a kept version differs (`core/journal.py:438`). The page's and the
   dashboard's module addresses carry a file digest, not the version (`dashboard.py:64-71`).
   `tests/integration/test_llm.py:1039` asserts only that the version is non-empty; `0.0.0` is.
8. **J4 and the deploy**: no file in `devenv/j4/` reads the plugin's version, a release or the
   journal's start cause (grep 2026-12-17); `scripts/deploy_test.sh:233` only checks that the
   plugin's `manifest.json` exists. The deploy copies the folder: on the test Home Assistant the
   plugin reports `0.0.0`.
9. **The tests' filter "Documentation only"** (`.github/workflows/tests.yml:65-81`): it skips the
   suites when every changed file matches `docs/…`, `LICENSE` or `*.md`, and neither `CLAUDE.md`
   nor `.github/` is among them. No test reads `CLAUDE.md` (it is named only in two docstrings:
   `tests/test_frontend.py:4`, `tests/integration/test_dashboard.py:295`). `CHANGELOG.md` counts as a
   document, yet `tests/test_release.py:608` reads it. `CONTRIBUTING.md:64` describes the filter.
10. **Who may write what** (`CLAUDE.local.md`): the coder's guard writes `custom_components/`,
    `sim/`, `frontend/src/`, `tools/`; not `scripts/`, `hacs.json`, `.github/` or `CLAUDE.md`. The
    docs writer writes `docs/`, the READMEs, `CHANGELOG.md`, `CONTRIBUTING.md`; not `CLAUDE.md`.
11. **Installations on Home Assistant 2026.10 and earlier** (HACS) see nothing newer than 0.2.4
    (`hacs.json` `homeassistant: 2026.11.0`), and 0.2.4's zip exists (fact 3).

Assumed:

- **A1** The HACS action in `validate.yml` accepts `zip_release`, `filename` and
  `hide_default_branch` (its `hacsjson` check). The pull request's run shows it.
- **A2** The Marketplace's and HACS's pages leave the default branch out of the versions offered
  where `hide_default_branch` is true (HACS's documentation says so; the pages' code not read).

Literature: none applies. W36 sets no value and no rule of control.

## The new release flow

What the owner and Claude do once W36 is in `main`. Nothing else changes: `dev` → `qas` → `main`
on the owner's word; the owner tags and publishes; Claude never makes a tag or a release.

1. **Before the tag** (Claude, no pull request): `main`'s `[Unreleased]` holds the release's notes
   in the owner's format. Claude shows the owner the notes the workflow will draft:
   `scripts/env.sh python scripts/release.py v0.2.7 --ref <main's commit> --published <file>
   --notes .tmp/notes.md --package .tmp/vtherm_smart_boiler.zip`, the published releases read with
   `gh api` as the workflow reads them (it refuses as the workflow would).
2. **The tag** (the owner, Windows `cmd`, as today):
   `for /f %i in ('gh api repos/Shadow-230/vtherm-smart-boiler/commits/main --jq .sha') do gh api repos/Shadow-230/vtherm-smart-boiler/git/refs -f ref=refs/tags/v0.2.7 -f sha=%i`
3. **The workflow** reads the published releases (`gh api …/releases`, drafts left out; a failed
   read stops the run), checks the tag (W36.1's guards), writes the notes from `[Unreleased]`,
   builds the zip from the tag's tree with `version` set to `0.2.7` inside it, checks the zip, and
   drafts the release with it. A refusal drafts nothing: the run's error says why. A tag refused,
   or a draft never published, blocks no later tag: the guards look at published releases only
   (the owner deletes the stray draft).
4. **The owner checks and publishes**:
   `gh run list -R Shadow-230/vtherm-smart-boiler --workflow release.yml --limit 1`, then
   `gh release view v0.2.7 -R Shadow-230/vtherm-smart-boiler` (the zip listed under assets), then
   `gh release edit v0.2.7 -R Shadow-230/vtherm-smart-boiler --draft=false`. Publish only a draft
   that lists `vtherm_smart_boiler.zip`.
5. **Claude checks** the tag's commit, the run, the release and its zip, as today.
6. **The bookkeeping** (Claude, documents only, the first commit of the next pull request into
   `dev`): `scripts/release.py --file v0.2.7 --date <publication date>` moves the items
   `[Unreleased]` held at the tag under `## [0.2.7] — <date>` (W36.2); `docs/en/testing/reports/
   unreleased.md` → `0.2.7.md` and a fresh `unreleased.md`, EN and PL; the docs maps' rows
   (`docs/en/README.md`, `docs/pl/README.md`); the README roadmap's "(released)"; the plans'
   notes. Under W36-Q4 (a), a beta or a release candidate gets no bookkeeping. These files carry
   the version; the pull request's title and description never do (`CLAUDE.md`: "a pull request
   names no release").
7. **A mistake after publication** (releases are mutable, D6) — **the owner's** to fix, never
   Claude's: the notes with `gh release edit v0.2.7 -R … --notes-file <file>`; a missing or wrong
   zip with `gh release upload v0.2.7 <zip> --clobber -R …`, the zip Claude builds with
   `scripts/release.py v0.2.7 --ref v0.2.7 …` from the tag's own tree, not the working folder. A
   wrong tag is never moved: the next patch version is released instead.
8. **From a phone, without `gh`**: as today — "Draft a new release" with the new tag and the notes
   Claude gives, the zip Claude builds from `main`'s commit (`--ref`) attached **before**
   "Publish release". The workflow then only replaces the zip (`--clobber`).

## Steps

Each small enough for one agent. The writer of each is named where the guards limit it (fact 10).

- **W36.0** ✅ The coder's guard widened to `scripts/` and `hacs.json`: a local change to
  `.claude/agents/hooks/sb_guard.py` by the main session, run against `test_sb_guard.py`, the
  owner told. No general subagent without a guard writes these files.
- **W36.1** ✅ `scripts/release.py`, `prepare`, `package` and `main` (coder, on Opus: it decides what
  every user installs). Holds on W36-Q4.
  - The notes are `[Unreleased]`'s text, unwrapped as now; the title stays "Smart Boiler
    v<version>"; a pre-release keeps its opening sentence.
  - The manifest's version is no longer compared with the tag.
  - `--published <file>`: the published releases, one per line, tag and whether a pre-release
    (drafts left out; the tag's own release left out, as the phone path publishes it before the
    run). The order and "release before" guards and the "Full Changelog" link rest on it, never
    on `git tag`; `git_tags()` goes.
  - `--ref <tag or commit>` (default: the tag): the files come from that commit's tree
    (`git ls-tree -r` / `git show <ref>:<path>` under `custom_components/vtherm_smart_boiler/`),
    never from the working folder; the changelog and the manifest likewise. A ref git cannot
    read refuses.
  - The guards below; each raises `ReleaseError` with the message shown, and `main` prints it as
    `::error::` and writes neither notes nor zip (as now).
  - `package(root, ref, target, version)` writes the tree's files, and `manifest.json` as the
    tree's JSON with only `version` replaced (key order kept, two-space indent, final newline). It
    writes nothing in the working folder.
  - `verify_package(root, ref, target, version)` reopens the zip: the manifest equals the tree's
    but for `version`, which is the tag's; every other name and byte equals the tree's (no
    `__pycache__`, no `.pyc`); no name more, none less. `main` runs it after `package`; a mismatch
    deletes the zip and refuses.
  - `main(argv, root=ROOT)` so the tests run it on a git repository of their own.
- **W36.2** ✅ `scripts/release.py --file <tag> --date <YYYY-MM-DD>` (same writer): reads
  `git show <tag>:CHANGELOG.md` and its `[Unreleased]` items, each under its `###` heading. It
  moves them one by one: each is removed from the current `[Unreleased]` (a heading left empty
  goes too) and set under the same heading in a new `## [<version>] — <date>` below
  `[Unreleased]`. Items added since, under the same headings, stay. It refuses — and changes
  nothing — where an item at the tag is missing from the current `[Unreleased]` (filed by hand
  then), the section exists, the tag is missing locally, its `[Unreleased]` is empty, the date is
  missing or not `YYYY-MM-DD`, or, under W36-Q4 (a), the tag is a beta or a release candidate.
- **W36.3** ✅ `custom_components/vtherm_smart_boiler/manifest.json` `"version": "0.0.0"`;
  `hacs.json` `"zip_release": true`, `"filename": "vtherm_smart_boiler.zip"`, no
  `hide_default_branch` (W36-Q5) (coder, after W36.0).
- **W36.4** ✅ `.github/workflows/release.yml`: a step before the check reads the published releases
  (`gh api repos/$GITHUB_REPOSITORY/releases --paginate`, drafts left out) into a file, under
  `set -e`; the check passes it as `--published`; the header comment says the workflow writes the
  tag's version into the zip and that HACS and the Marketplace install the zip.
  `.github/workflows/tests.yml`: the filter, per W36-Q3. Main session; one push with the
  `workflow` scope the owner grants for it and takes back at once (`CLAUDE.md`).
- **W36.5** ✅ The tests (test writer, from this plan): below.
- **W36.6** ✅ The docs (docs writer; `CLAUDE.md` by the main session): below. Holds on W36-Q2.
- **W36.7** ✅ The changelog's `[Unreleased]`, **Changed**, one item in the owner's format:
  "Installation: Home Assistant now installs each release's zip, its version written in it. Before,
  it installed the release tag's files. Nothing to do: the update comes as before." (docs writer).

## The guards in `release.py`

| Input | Refused when | Message (gist) |
|---|---|---|
| Tag | not `v<MAJOR.MINOR.PATCH>` with optional `-beta.N` / `-rc.N`; a leading zero (`v0.02.7`, `-beta.01`) | "a release tag is v<MAJOR.MINOR.PATCH>, with -beta.N or -rc.N …" |
| Published releases | `--published` missing, unreadable, malformed (a line that is no version tag) or empty — the repository has releases since 0.2.4 | "the published releases could not be read: nothing checked, nothing drafted" |
| Tag order | not newer than every **published** release (`v0.2.5` after `v0.2.6`; `v0.2.7-rc.1` after `v0.2.7`); drafts and refused tags do not count | "v0.2.5 is not newer than v0.2.6, the newest published release" |
| Ref | the tag or commit cannot be read by git | "v0.2.7: git cannot read it here" |
| Changelog | two `## [Unreleased]` headings; `[Unreleased]` not the first `## [` section | "CHANGELOG.md: [Unreleased] must be one, and first" |
| `[Unreleased]` | no such heading; nothing in it but blank lines and `###` headings | "CHANGELOG.md: [Unreleased] is empty: nothing to release" |
| The version's section | `## [<version>]` already in the changelog | "CHANGELOG.md already has [0.2.7]: filed before" |
| The release before | the newest **published regular** release has no non-empty `## [<its version>]` | "CHANGELOG.md has no section [0.2.6]: file 0.2.6's bookkeeping first, or its notes repeat" |
| Manifest | missing, not JSON, not an object, no `version`, `version` not a string | "manifest.json: no version for the zip" |
| Zip | `verify_package` finds a difference | "the zip's manifest says …, the tag …" / "the zip differs from v0.2.7's tree: <names>" |

The "Full Changelog" link compares with the newest **published regular** release (under W36-Q4
(a) the notes cover everything since it). So `v0.2.7` refused and the fix released as `v0.2.8`:
its release before is `v0.2.6`, its link `v0.2.6...v0.2.8`.

## For the owner

### W36-Q1 ✅ A first check of an update through the Marketplace

The first release after W36 is the first whose update every user downloads as a zip (fact 2). A
missing zip or a zip with a bad manifest is refused by the Marketplace, which keeps the installed
version (fact 2). Only a zip with a good manifest but broken code is installed: then the plugin
fails to start after the restart, the old version having handed the boiler back at its stop, and
the boiler runs on its own control until it is fixed. `verify_package` makes that case unlikely:
the zip's files are the tag's, byte for byte, the same files CI tested.

- (a) **The first release after W36 is a release candidate** (`-rc.1`, a pre-release: only an
  installation with the Pre-release switch on sees it). The owner starts a check on the test Home
  Assistant: Marketplace → the repository, Pre-release switch on, update, restart; the plugin
  reports the tag's version (Settings → Devices & services). Then the regular tag. Cost: one more
  tag, and the test Home Assistant's install comes from the Marketplace until the next deploy.
- (b) The owner updates the owner's own installation first, at once after publishing, and
  watches it, before testers are told.
- (c) No check beyond the automated tests and the workflow's `verify_package`.

**Recommended and decided: (a)** (the owner, 2026-12-17) — the more cautious; the zip reaches no real boiler before a Home Assistant
has installed it. (b) is acceptable while there are no testers: a failed download keeps the old
version.

### W36-Q2 ✅ What replaces the README's releases table

The table (`README.md`, "Status"; one row per release) needs a row per release.

- (a) **One line:** "Every release, with what it changes: the [releases page] and
  [CHANGELOG.md]"; the row "On a real boiler" stays as a sentence. Nothing to file per release.
- (b) Keep it, a row added by the bookkeeping.

**Recommended and decided: (a)** (the owner, 2026-12-17; D5: no version named in the README).

### W36-Q3 ✅ The tests' filter and the changelog

- (a) `CLAUDE.md` counts as a document (no test reads it, fact 9), and `CHANGELOG.md` no longer
  does: a pull request that changes only the changelog runs every test.
- (b) **Only `CLAUDE.md` counts as a document; `CHANGELOG.md` stays one.**
- (c) Nothing changes.

**Recommended and decided: (b)** (the owner, 2026-12-17). The pushes to `qas` and `main` run every test anyway, and the release
workflow refuses a bad changelog at the tag, so (a) buys no safety and costs runs. The line changes
in the same `workflow`-scope push as W36.4.

### W36-Q4 ✅ Betas and release candidates

- (a) **Their notes come from `[Unreleased]` too, and they get no bookkeeping**: `[Unreleased]`
  grows through the betas, and the regular release takes it whole and is then filed as
  `[X.Y.Z]`. The changelog keeps no beta sections from now on. The "release before" guard looks at
  the newest regular release. A tester sees the items of the beta before again in the next one.
- (b) Each pre-release is filed like a release (`[X.Y.Z-beta.N]`); the regular release needs its
  own text written into `[Unreleased]` after the last pre-release, as before W36.

**Recommended and decided: (a)** (the owner, 2026-12-17) — no file changed per pre-release (D1), and the users of the regular release
read one list since the last regular release. It also makes W36-Q1 (a) work: the release
candidate and the release after it share the same notes.

### W36-Q5 ✅ The default branch stays offered (the owner, 2026-12-17: "not hidden", as SmartPI)

From W36 on, `main`'s manifest says `0.0.0`. A user who picks the default branch to install gets
it: HACS installs the branch's own files (fact 2, HACS), and the plugin then reports `0.0.0` in
its diagnostics, the MCP data and the journal. In the Marketplace the same pick asks for a zip on
a release named `main`, which does not exist, and is refused.

- (a) **`hacs.json` `"hide_default_branch": true`**: HACS's documentation: "Tells HACS to not
  offer downloading the default branch" (A2: the pages' code not read). Releases only.
- (b) As today (VT keeps it false).

Recommended was (a). **Decided: (b)**, as SmartPI, whose `hacs.json` has no `hide_default_branch`
(the owner, 2026-12-17).

## The tests (`tests/test_release.py`)

Positive:

- The repository's manifest says `0.0.0`, a version Home Assistant accepts (replaces
  `test_manifest_version_is_this_release`; `RELEASE` goes).
- `hacs.json`: `zip_release` is true, `filename` equals `release.PACKAGE`, and per W36-Q5
  no `hide_default_branch` (replaces `test_hacs_installs_the_tag_not_a_zip`);
  `test_hacs_manifest` unchanged.
- A tag in a git repository of the test's own (`git init`, a commit, a tag; skipped where git is
  missing, as `test_the_release_holds_only_the_plugin`): the notes are `[Unreleased]`'s text,
  unwrapped; a beta's and a release candidate's begin with the pre-release sentence; titles as
  now; the link compares with the newest published regular release.
- The deadlock case: published `v0.2.6`; tag `v0.2.7` pushed and refused (or left a draft), so
  not in `--published`; `v0.2.8` passes, its release before `v0.2.6`, its link `v0.2.6...v0.2.8`.
- The phone path: the tag's own release already published is left out of the order check.
- The zip holds the tag's tree at its top; its manifest's `version` is the tag's and every other
  key equals the tree's; the working folder's `manifest.json` still says `0.0.0` after the run.
- `main` writes the outputs, the notes and the zip; `--file` moves each item held at the tag under
  its heading in `[X.Y.Z] — date`, and leaves under `[Unreleased]` an item added after the tag
  under the same heading.
- The real changelog: `[Unreleased]` is its first section, every section heading appears once, and
  where `[Unreleased]` holds items they unwrap with no line left over and the changelog's guards
  (pure functions on its text, no git) pass for the next patch tag after the newest section, that
  section's tag given as the newest published release. It never fails because `[Unreleased]` is empty (right
  after a bookkeeping it is).
- The workflow: triggers, permissions, the tag-on-`main` check, `release.py`, draft and
  `--prerelease` as now (`test_the_release_workflow_drafts_from_a_tag_on_main` kept), plus the
  step reading the published releases and `--published` passed to the check; the script still
  parses as Python 3.12.

Negative (each asserts: `ReleaseError` with its message, and from `main` exit 1, `::error::`, no
notes file, no zip):

- Tag: no `v`; `v0.2.7b1`; `-alpha.1`; `-beta` with no number; trailing text (`-beta.1x`); a
  leading zero (`v0.02.7`, `v0.2.7-beta.01`); an empty string.
- Published releases: `--published` missing, unreadable, empty, or with a line that is no version
  tag; in the workflow, a failing `gh api` stops the run before the check.
- Order: older than the newest published release; the same version at a lower stage (`-rc.1`
  after the release).
- Ref: the tag missing locally; a commit git does not know.
- Changelog: two `## [Unreleased]` headings; `[Unreleased]` after a released section.
- `[Unreleased]`: missing; empty; only blank lines; only `### Changed` with nothing under it.
- `[X.Y.Z]` already present.
- The release before: its section missing; present but empty; under Q4 (a) a published beta
  before it with no section is not required.
- Manifest: missing; not JSON; a list; no `version`; `version` a number.
- The working folder: an untracked file and a changed tracked file in
  `custom_components/vtherm_smart_boiler/` are not in the zip, which equals the tag's tree.
- Zip: `verify_package` on a crafted zip with a wrong `version`, a missing file, an extra file, a
  file whose bytes differ, a `.pyc` — each named in the message.
- `--file`, each leaving the changelog unchanged: an item at the tag missing from the current
  `[Unreleased]`; the section already present; a beta or a release-candidate tag (Q4 (a)); the
  tag missing locally; the tag's `[Unreleased]` empty; `--date` missing, `2026-13-01`, `17.12.2026`.

None reaches control: W36 changes no control code. The control-level outcome a refusal must
guarantee is that nothing is published that Home Assistant cannot install.

## J4

None. The runner deploys with `scripts/deploy_test.sh` and never reads the plugin's version, a
release or the journal's start cause (fact 8). What covers the change instead: `tests/test_release.py`,
hassfest and the HACS action on the pull request (`validate.yml`), the release workflow's own run at
the first tag, and W36-Q1. The pull request's "J4 impact" says so.

On the test Home Assistant the plugin reports `0.0.0` from W36 on; at the first deploy after it the
journal records one start as "update" (0.2.6 kept, 0.0.0 now). Harmless; noted for whoever reads
the bench's journal.

## Risks

- **A release published without its zip.** The newest release then fails to install for every
  Marketplace user, who keeps the old version (fact 2). The owner fixes it at once now that
  releases are mutable (flow, 7). Guard: publish only a draft listing the zip; on the phone path
  the zip is attached before publishing.
- **The first release changes how every user's update is downloaded** (the tag's files → the zip).
  Guards: the zip built from the tag's tree and checked by `verify_package`, its layout as
  SmartPI's and as the Marketplace extracts it (fact 2), and W36-Q1.
- **`[Unreleased]` in `dev` mixing two releases** before the bookkeeping: W36.2 moves exactly the
  items held at the tag. A forgotten bookkeeping makes the next tag refuse ("the release before"):
  it fails safe, nothing drafted.
- **A refused tag or an unpublished draft** blocks nothing: the guards read published releases.
- **An install of `main`** (not a release) reports `0.0.0` in the diagnostics and the MCP data;
  W36-Q5 leaves it offered, as SmartPI does. The user guide's manual install names the release's
  zip only.

## Docs to change (EN and PL alike)

- `README.md`, `README.pl.md`: the install line ("Install the newest release"), "Home Assistant
  offers the newest release", the releases table per W36-Q2; the roadmap's "(released)" stays,
  filled by the bookkeeping.
- `docs/en/user-guide/user-guide.md`, `docs/pl/user-guide/user-guide.md`, §2: no version in "The
  newest release is" and "it offers"; the manual install downloads the zip "from the newest
  release"; the "Updating from 0.2.5" and "Updating from 0.2.4" notes give way to one line: what to
  do after an update is in each release's notes (D5; 0.2.4 → 0.2.5's Home Assistant 2026.11 note is
  already a changelog item, and stays in §1 "Prerequisites"). The HACS line "it offers `v0.2.4`" stays:
  it is a fixed fact, not the newest release.
- `docs/en/testing/reports/README.md`, `docs/pl/testing/reports/README.md`: the report is renamed by
  the bookkeeping in `dev` after the release, not before it.
- `CONTRIBUTING.md` (English only): the version rule (the tag no longer "matches `version` in
  `manifest.json`": the repository holds `0.0.0`, the zip the tag's version), "How a release is
  made", the HACS paragraph (the zip, `zip_release`), "each release carries the report"; and
  `CONTRIBUTING.md:64`, the filter's description, per W36-Q3 (`CLAUDE.md` a document).
- `CLAUDE.md` (main session): "How a release is made" rewritten as "The new release flow" above,
  with the fixes after publication the owner's; the immutable sentence corrected (D6); the working
  rule "only the release's preparation gives entries a version" → "the bookkeeping after a
  release"; and the exception to "a pull request names no release": the bookkeeping's files carry
  the version, its pull request's title and description never do.
- `CHANGELOG.md`: W36.7's item; its intro unchanged.
- `docs/en/development/plan.md`, `docs/pl/development/plan.md`: nothing per W36 itself; the
  bookkeeping adds each release's line as before.

## Out of scope

- Tags without a `v` (SmartPI's): ours keep the `v`; the three published tags have it.
- Generated notes (`generate_release_notes`): the notes stay the changelog's.
- Moving or deleting a published tag; editing the three published releases.
- Signing or checksums for the zip.
- A Marketplace or HACS install on any Home Assistant by Claude: W36-Q1 is the owner's to start.
