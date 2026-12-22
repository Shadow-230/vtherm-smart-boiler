# Plan W48 — The repository's guard tests in every local set

Status: where this item stands is on [the board](../plan.md).

Plainly: some tests check the whole repository by reading its files — every module of the plugin,
every document, the translations. Before a pull request, the local rule picks tests by the files a
change touches and by the modules it changes. So it can miss these tests, and then the fault shows
only on GitHub: a failed full run, and a second one after the fix. W48 makes a short, fixed list
of such tests run in every local set. Nothing that runs on GitHub changes, and nothing of the
plugin changes.

The honest size of the problem: since the local rule took its present form, one pull request
failed this way, and the rule's own search would have found the test it missed. The case for W48
rests on gaps no failure has hit yet, and on taking one judgement out of the rule.

## Start here

The owner answered W48-Q1 to W48-Q4 on 2026-12-22 (✅, below): (d), (a), (a), (b). So W48.1 is
not built; the work is W48.2 (the main session) and W48.3 (the docs writer), one pull request
into `qas`. It is the first of the four items built (the order the owner agreed to: W48, W52,
W51, W49; W50 is closed unbuilt).

## Where this comes from

- The owner, 2026-12-22 (translated from Polish), after the main session's report on how GitHub's
  tests ran since W37: do all five options, "analysis and a plan are needed for every variant that
  changes the approach". This is one of the five (W48–W52); it stands alone.
- The local rule: `CLAUDE.md`, "Local tests" (W37-Q8 (a); the owner, 2026-12-20, O17: "Only the
  touched modules"; W37.9).

## Why

Between 2026-12-20 18:00Z and 2026-12-22 20:21Z, 36 pull requests went into `qas`. Four failed
their first full run on GitHub. Two of those failed on a test that reads files of the repository:

| Pull request | Failed test | What changed | Would today's rule have caught it? |
|---|---|---|---|
| #557 | the drift guard, in `tests/test_ci_select.py` | a test started to read `CONTRIBUTING.md`, which no test was meant to read | yes: the pull request changed a workflow, and the rule now runs all of `tests/test_ci_select.py` for that. The rule came three minutes after this run began |
| #580 | `tests/test_vt_boundary.py`, two tests | a read moved inside the module `mixing_drive.py`; the guard's list of allowed places still named the old one | yes, by the letter: the rule's search for the module's name finds this test. It was missed because the rule's words say "import", and this test imports nothing |

So since the rule took its present form there was one such miss in about 33 pull requests, and a
one-word fix to the rule would have prevented it. No failure has yet fallen in the other gaps
(Facts 5 and 6): a new module, a name of VT's in a third module, a translation that breaks the
guide's names, a change to the page's units.

The repository is public, so GitHub's minutes cost nothing. A failed first run costs the wait —
the failed run took 431–636 s, and the run after the fix as long again — and a round of reading
the log, fixing and pushing.

## Facts

Verified unless marked "assumed".

1. **The local rule's wording.** `CLAUDE.md` line 398: "the test files the change touches and
   those that import a changed module (`grep -rl "<module>" tests/`)". The words say "import"; the
   command finds any test that *names* the module. `CONTRIBUTING.md` lines 139–140 say the same.
2. **#580.** The pull request changed `custom_components/vtherm_smart_boiler/mixing_drive.py`
   (`.tmp/ci-usage/prfiles/580.tsv`). Its failed run 50908714184 shows
   `FAILED tests/test_vt_boundary.py::test_no_module_reads_vt_data_outside_the_api` and
   `::test_every_listed_read_is_still_there` in four parts (`.tmp/ci-usage/logs/50908714184-*.log`;
   wait 636 s, 73 job-minutes, `.tmp/ci-usage/runs.tsv`). The fix, 7852e807, changed one line of
   `tests/test_vt_boundary.py`. Before it, that file named `"mixing_drive.py"` eight times
   (`git show 7852e807^:tests/test_vt_boundary.py`: lines 63 and 228–234). So
   `grep -rl "mixing_drive" tests/` finds it; reading the rule as "import" does not — the guard
   imports nothing of the plugin (lines 31–35).
3. **#557.** It changed `.github/workflows/tests.yml` among others
   (`.tmp/ci-usage/prfiles/557.tsv`). Its run 50670286271 began 2026-12-20 19:34Z (431 s,
   58 job-minutes). The rule's line "A workflow, a ruleset or `scripts/ci_select.py` —
   `tests/test_release.py` and `tests/test_ci_select.py`" came at 19:37Z (33885f70); the
   drift-guard line at 19:48Z (497c05f5; now `CLAUDE.md` lines 419–423). The fix, b535056a,
   removed a test of `tests/test_release.py` that read `CONTRIBUTING.md`. The run's log is not
   among the saved ones: that the drift guard failed is from the fix's message and the failed
   jobs' names.
4. **The drift guard has less to find now.** The selection's "no test reads" list holds only
   pictures under `docs/images/` (`scripts/ci_select.py` line 49, since DC5). The guard checks
   whether a test, script, simulator or J4 file reads such a picture (`tests/test_ci_select.py`
   lines 4797–4941). Its check of the real repository is one test,
   `test_drift_guard_finds_nothing_in_the_real_repository` (line 4943).
5. **A new module is never named by a test.** `tests/test_vt_boundary.py` lines 18–19: "A read
   anywhere else fails: whoever adds one adds it here". A new module with a read fails this guard,
   and no search for the new module's name finds the guard. `tests/test_vtherm_names.py` names
   only its two allowed modules (line 13), so no search for another module finds it either.
6. **Gaps in the rule's named lines.** `tests/test_docs.py` checks that every entity name of the
   translations stands in the user guide (lines 16, 45); the translation line of the rule
   (`CLAUDE.md` lines 412–414) does not name it. `tests/test_journal_units.py` reads
   `frontend/src/journal.ts` (line 17); the page's line (lines 409–411) does not name it.
7. **Readers of the repository today** (`grep -rl "__file__" tests`, 2026-12-22): 61 files use
   `__file__` — 58 test modules (56 of them as `Path(__file__)`), two `conftest.py` and the helper
   `tests/integration/j4_inprocess.py`, which builds the path of J4's runner from it (line 32) and
   which 14 modules under `tests/integration/` import. `tests/test_deploy_releases.py` takes
   `ROOT`, `COMPONENT_NAMES` and other names from `tests/test_deploy.py` (lines 33–38). Most
   readers read their own fixtures or the files of one area that the rule already names.
8. **pytest reads arguments from a file.** pytest 9.0.3 in `.venv` sets
   `fromfile_prefix_chars="@"` (`_pytest/config/argparsing.py` line 463) and does not change how a
   line becomes an argument, so `pytest @<file>` takes each line as one argument (Python's
   `argparse`). It drops a path given twice unless `--keep-duplicates` (`_pytest/main.py`
   line 184). `testpaths = ["tests"]` (`pyproject.toml` line 33): with no path given, pytest runs
   every test. Assumed, not checked: that the file's arguments reach xdist's workers as given (the
   workers are told the tests to run by the main process), and that a test named both alone and
   by its file runs once or twice at worst, which is harmless.
9. **Markers.** `pyproject.toml` (lines 32–46) registers no marker and does not set
   `--strict-markers`. `tests/conftest.py` could register one itself (`pytest_configure`).
10. **Who writes what** (`CLAUDE.md`, "Building a step with subagents" and "Working rules"): the
    test writer writes the tests, the coder the code, the docs writer the documents; `CLAUDE.md`
    and `pyproject.toml` are the main session's. A new script under `scripts/` is outside every
    writer's files today, so the owner would name who writes it (the main session's task for this
    plan, 2026-12-22).
11. **Times** (the main session, 2026-12-22, on the project's machine, 6 CPUs, `-n auto`; not
    measured again for this plan, so assumed here): `test_vt_boundary`, `test_vtherm_names`,
    `test_journal_units`, `test_translations`, `test_defaults`, `test_fixed_values`,
    `test_settings_texts` and `test_docs` together: 727 tests in 14 s; `test_docs.py` 314 tests.
    Not measured at all: the drift guard's one test alone, and the three single tests of
    W48-Q4 (b).
12. **No `CONTRIBUTING.md` twin.** It is a current document (`tests/test_docs.py` line 69) with no
    Polish file; `CLAUDE.md` is English only.
13. **A name taken.** `tests/core/test_guards.py` tests the plugin's write guards
    (`core/guards.py`): the new files are named `local_guards`, not `guards`.
14. **O17.** The owner's local rule is "Only the touched modules"
    (`plan-w37-ci-stages.md` line 93): what runs locally follows what the change touches.

## The guard tests today

A *guard* here: a test that reads files of the repository by their place in the tree, so that a
change in a file it neither imports nor names can make it fail.

| Test | What it reads | Tests | Run locally today |
|---|---|---|---|
| `tests/test_vt_boundary.py` | every `.py` of the plugin: where it reads states, entries, events | 3 functions | only where a search finds the changed module's name in it; for a new module never |
| `tests/test_vtherm_names.py` | every `.py` of the plugin: VT's names in two modules only | 1 | never by the search |
| `tests/test_translations.py` | both translation folders, `services.yaml`, every `.py` for the keys it uses | 55 functions | on a translation change; not on a code change that drops a key's use |
| `tests/test_settings_texts.py` | the translations, the user guide | 7 | on a translation change; not on a guide change |
| `tests/test_docs.py` | every tracked Markdown file; the translations against the guide | 314 (assumed, Fact 11) | on a document change; not on a translation change |
| `tests/test_journal_units.py` | `units.py` and `frontend/src/journal.ts` | 4 | where a search finds `units`; not on a page change |
| `tests/test_ci_select.py::test_drift_guard_finds_nothing_in_the_real_repository` | `tests/`, `frontend/src`, `frontend/e2e`, `scripts`, `sim`, `devenv/j4` | 1 | by judgement ("made to read a file it did not read before"), and with a workflow change |
| `tests/test_release.py::test_imported_integrations_are_declared` | every `.py` of the plugin: its Home Assistant imports against the manifest | 1 | with a workflow change only |
| `tests/test_deploy.py::test_the_fault_injector_is_never_part_of_the_release` | every `.py` of the plugin, J4's configuration | 1 | with a deploy change only |
| `tests/test_deploy.py::test_no_test_runs_the_real_script_itself` | every `.py` under `tests/` | 1 | with a deploy change only |
| `tests/core/test_core_isolation.py`, one test of `tests/core/test_freshness.py` | the core's sources; every `.py` of the plugin | 4 + 1 | with every Python change, as the core tests |

Readers left out, and why: the rest of `test_release.py` (767 tests, 59 s), `test_deploy.py`
(362, 177 s), `test_deploy_releases.py` (584, 288 s) and `test_j4_source.py` (310, 124 s) are slow
and read the files of one area, which the rule names (workflows, the deploy, J4's runner);
`test_frontend.py` is the page's; `test_device_templates.py` and
`test_device_template_example.py` import the device loader, so the search finds them; the J4 tests
load J4's modules by name; the integration tests that read a translation or a fixture are heavy
and run on GitHub. `test_defaults.py` and `test_fixed_values.py` read no file: they import what
they check, so the search finds them.

## Analysis

Five ways. Each saves one failed run and its round, 7–11 minutes of waiting, per fault it catches
before the pull request. The baseline is one such fault since the rule's present form (#580), which
the one-word fix of way (4) catches as well.

**(1) A named list in `CLAUDE.md`, "Local tests".** One new line: "always, these tests". Daily
work: one more command to copy. Cost: about 14 s per local set. What goes wrong: nothing checks
the list, so a guard written next month is left off it — then things are as today, no worse. Who
keeps it true: whoever writes a guard and remembers. Closes the gaps of Facts 5 and 6 for the
guards known today.

**(2) A label on each guard test, and one command that runs every labelled test.** A test fails
where a test file reads the repository and carries neither the label nor a reason. Daily work: one
more command, of its own: the label works as a filter on every test the command is given, so it
cannot share a line with the touched files. What goes wrong: to find the labelled tests, pytest
must load every test file, Home Assistant's test harness too — time not measured (assumed: tens of
seconds). Who keeps it true: the checking test.

**(3) One script for the whole local set.** It reads what changed and prints, or runs, every check
of the rule: style, types, the core tests, the touched and naming test files, the guards, the
floors. Daily work: one command instead of reading a long rule; it also ends the "import" or
"name" question and the gaps of Fact 6. What goes wrong: the rule then lives twice, in `CLAUDE.md`
and in code, and the two drift apart unless `CLAUDE.md` shrinks to "run the script". A script that
wrongly says "nothing to run" is worse than a rule read by hand. It is the largest piece, with its
own tests for every kind of change (renamed, deleted, not yet committed files). No writer may write
a new script today (Fact 10). Who keeps it true: its tests, and whoever changes the rule.

**(4) Nothing, or only the word.** "Import" becomes "name" in the rule (W48-Q3). Cost: none. It
would have caught the one miss since the rule. What stays open: the gaps of Facts 5 and 6, none
hit yet, and the judgement the drift-guard line asks for ("made to read a file it did not read
before").

**(5) A list file in `tests/`, kept true by a test.** `tests/local_guards.txt` names the guards;
the rule runs them with one fixed command (Fact 8). A test, itself on the list, fails where a test
file reads the repository and is neither on the list nor left out with a reason. Daily work: the
same command every time; a new reader needs one line, on the list or with its reason. Cost: about
14 s. What goes wrong: the check looks at whole files; once a file is on the list or left out, a
whole-tree test added to it later is not seen (W48.1 says why it stays so). And it can miss a
reader that finds the repository in a way it does not look for. Then things are as today, no
worse. Who keeps it true: the checking test.

**Compared, on the honest baseline.** In every way GitHub's full run stays, so the worst case is
today's. The one miss seen is caught by (4)'s one word. What (1), (2) and (5) add is cover for gaps
no failure has hit yet, and a fixed command in place of a judgement, for about 14 s per local set.
(5) adds a checking test that itself needs looking after: about 50 files left out with a reason,
and one more line for every new test file that reads the repository. With no such failure seen,
that upkeep is not yet earned. (1) gives the same cover for today's guards with no upkeep; if its
list goes stale, nothing is lost against today. (3) is the most work and a second copy of the rule.

## Decisions for the owner

### ✅ W48-Q1 How the guards come into the local set

**Decided** (the owner, 2026-12-22): **(d)**, as recommended: a named list in `CLAUDE.md`, with the
one word of W48-Q3. W48.1 is not built.

- (a) A list file in `tests/`, kept true by a test — way (5).
- (b) A label on each guard test — way (2).
- (c) One script for the whole local set — way (3); the owner names who writes it.
- (d) **A named list in `CLAUDE.md`, with the one word of W48-Q3** — way (1).
- (e) Only the word of W48-Q3 — way (4).

**Recommended: (d).** Plainly: the one fault seen since the rule is caught by the word alone; the
list adds cover for gaps not yet hit for about 14 s, with nothing new to look after. (a) is ready
in this plan for the day a guard left off the list fails a first run on GitHub. If the owner
weighs the judgement taken out of the rule above the upkeep, (a) is the choice.

### ✅ W48-Q2 When the guards run

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: always, in every local set; O17 is
widened for this one list.

- (a) **Always**, in every local set, a change to documents alone too.
- (b) Only where the plugin's code, a translation or the page changed.

(a) widens the owner's rule "Only the touched modules" (O17, Fact 14) for this one list: these
tests would run even where the change touches nothing they read. (b) keeps to O17, but asks the
session to judge again. **Recommended: (a)**, knowing it widens O17: about 14 s, no judgement, and
the documents' own guard is on the list.

### ✅ W48-Q3 "import" or "name" in the rule

**Decided** (the owner, 2026-12-22): **(a)**, as recommended: "name" in place of "import".

- (a) **Write "name"**: "the test files the change touches and those that name a changed module
  (`grep -rl "<module>" tests/`)", in `CLAUDE.md` and `CONTRIBUTING.md`.
- (b) Leave it.

**Recommended: (a).** The command already searches for the name; the word made #580 easy to miss.

### ✅ W48-Q4 What the list holds

**Decided** (the owner, 2026-12-22): **(b)**, as recommended: the six files, the drift guard's test
and the three single whole-tree tests, while the list takes no more than 30 s.

Under W48-Q1 (a) or (b), the checking test of W48.1 is on the list in every option below.

- (a) The six files and the drift guard's test, in the table above.
- (b) **(a) and the three single whole-tree tests of `test_release.py` and `test_deploy.py`**,
  while the list takes no more than 30 s as the main session times it (W48.2); else (a).
- (c) (b) and `test_defaults.py`, `test_fixed_values.py`.

**Recommended: (b).** The three close real gaps — a new Home Assistant import, a J4 file in the
plugin, a test running the real deploy script — for the time it takes to load two test files.
(c) adds nothing the search does not find already.

## Steps

### W48.1 ✅ The list and the test that keeps it — test writer (only under W48-Q1 (a))

Not built: the owner decided W48-Q1 (d) on 2026-12-22. It stays here, ready for the day a
guard left off the list fails a first run on GitHub.

Files: `tests/local_guards.txt` (new), `tests/test_local_guards.py` (new). Nothing else. (Under
W48-Q1 (b), the same checks look for the label instead of the list.)

- `tests/local_guards.txt`: one pytest argument per line, as W48-Q4 decides, and
  `tests/test_local_guards.py` itself. A line is a test file's path from the repository's root
  (`tests/…/test_*.py`), or that path and `::<test function>`. Nothing else is allowed (below).
- `tests/test_local_guards.py`, with no Home Assistant and no plugin import. Each check is a
  function over a root folder that returns findings, so it runs on the real repository and on
  made-up trees (as `tests/test_docs.py` does).
  - **Who reads the repository.** Every `.py` under `tests/` is parsed with `ast`, helpers and
    `conftest.py` too. A module is a *reader* where its code (not a docstring or comment) uses
    `__file__`, or where it imports anything — by an absolute (`tests.…`) or a relative import —
    from a module under `tests/` that is a reader, followed through as many steps as there are.
    This catches the 14 importers of `j4_inprocess.py` and `test_deploy_releases.py`'s names from
    `test_deploy.py`, whatever the names are.
  - **Only test files need a line.** A reader named `test_*.py` must be on the list or in
    `LEFT_OUT`, a mapping of path to reason in the test file. A helper or `conftest.py` needs no
    line of its own; its importers do.
  - **What a line with `::` means.** A file named by a whole-file line is on the list whole; it
    may not also be in `LEFT_OUT`. A file named only by `path::test` lines is on the list in part:
    the rest of it must be in `LEFT_OUT`, with the reason the rest stays out.
  - **The check works by file, not by test function: a stated limit.** Once a file is on the list
    or in `LEFT_OUT`, a whole-tree test added to it later is not flagged —
    `test_imported_integrations_are_declared` in `test_release.py` is such a case today, found by
    hand. A second check by function (calls that walk a folder, from a path built on `__file__`)
    was weighed and left out: it is a second guess with its own misses and false findings, for a
    gap no failure has hit. The rule's line (W48.2) says so.
- Tests, positive:
  - the real repository: no findings; every line exists (the file, and the test function where a
    line names one); the list holds `tests/test_local_guards.py`, `test_vt_boundary.py`,
    `test_vtherm_names.py` and the drift guard's test, so neither the list nor its keeper can be
    dropped unseen.
  - a made-up tree whose readers are all listed or left out with a reason: no findings; a file
    named by `path::test` lines with its rest in `LEFT_OUT`: no finding.
- Tests, negative — the list file, each a finding: the file missing; an empty list (with no path,
  pytest would run the whole suite, which the rule forbids); a line starting with `-` (an option
  such as `--co` or `-k x`, which would run less or nothing); a folder (`tests/`, which would run
  far more); a path outside `tests/`; a file not named `test_*.py`; a path that does not exist; a
  `::` test that does not exist in its file; an empty line; leading or trailing spaces; a `#`
  comment line; the same line twice; a path with `..` or an absolute path; a whole-file line for a
  file also in `LEFT_OUT`; a file named only by `::` lines whose rest is not in `LEFT_OUT`; a list
  without `tests/test_local_guards.py`.
- Tests, negative — the scanned sources: a new reader on neither list (found); a reader that takes
  `ROOT` from another test module (found); one that takes another name (`COMPONENT`, `J4`) from a
  reader (found); one that imports a reading helper by a relative import (found); one that
  imports a helper that imports a reading helper (found); a module that imports a helper that does
  not read (not found); `__file__` only in a docstring or a comment (not found); a reader in a
  nested folder (found); a module with a syntax error (a finding, never skipped); a reader left
  out with an empty reason (found); a `LEFT_OUT` entry that no longer reads, or no longer exists
  (found: a stale entry).
- No test bound to one machine: no timing, no absolute path, no folder outside the repository
  (#564 failed its first run on three such tests).

### W48.2 ✅ The rule — main session (under W48-Q1 (a), (b) or (d))

Done under (d), 2026-12-22: the ten tests named one by one, timed at 430 tests in about 12 s
on the project's machine.

File: `CLAUDE.md`, "Local tests" (lines 386–429).

- Under (a): a new first item: "Always, whatever changed — the repository's guards:
  `python -m pytest -q -n auto @tests/local_guards.txt`; where Python changed, the list goes into
  the line that runs the touched files, under the same coverage measure. A new test file that reads
  the repository goes on that list or into `tests/test_local_guards.py`'s left-out files, with its
  reason. The check works by file: a whole-tree test added to a file already listed or left out
  goes on the list by hand." Under (b), the same with the label's command. Under (d), the item
  names the tests of W48-Q4 one by one, with "a new guard test is added here".
- Line 398: "import" becomes "name" (W48-Q3 (a)); also under (e).
- The drift-guard item (lines 419–423) says its real-repository test is now on the list; its other
  tests run with `tests/test_ci_select.py` when the guard itself changes.
- The test writer does not run `tests/test_local_guards.py` when it writes another test file (a
  writer runs only its own file): the main session's local set runs it, as it is on the list, and
  so catches a reader left without a line.
- When the change is potentially finished, the main session runs the new list once with the rest
  of the local set, on the project's machine, and writes its time in the pull request; above
  30 s there, W48-Q4 falls back to (a). Later numbers are read the same way, so like is compared
  with like.

### W48.3 ✅ The contributors' guide — docs writer

File: `CONTRIBUTING.md`, lines 135–167: the same changes in plain words. English only (Fact 12).

### Flow

One pull request into `qas` with the steps the answers call for. Under (a) it changes `tests/`;
under (d) or (e) it changes documents only; either way the full set runs once on GitHub. No
workflow changes, so no `workflow` scope is needed. The code critic reads W48.1, the docs critic
W48.3. The board's row (English and Polish) moves with that pull request.

## Risks

- **The list goes stale.** Under (a), the checking test fails on any new reader file it can see;
  a whole-tree test added to a file already counted, or a reader it cannot see, is not caught.
  Under (d), nothing checks. Either way such a miss costs a GitHub round, as today.
- **The list grows slow.** Each line costs seconds. W48.2 writes the time down; above 30 s on the
  project's machine the owner is told and the list is cut back.
- **The checking test blocks work by mistake.** It reads only test sources and the list, with no
  Home Assistant; a false finding is put right by a line in `LEFT_OUT`, with its reason.
- **A session skips the list.** It is one fixed command with no condition; the main session checks
  it before every pull request, as it checks the rest.
- **The house.** No file of the plugin changes; nothing reaches a boiler.

## How it is measured after

- Over the next 30 pull requests into `qas`: how many first full runs failed on a test that is on
  the list (from each failed run's `FAILED` lines). Before: one since the rule's present form
  (#580). Target: none.
- The list's local time, as each pull request writes it down (W48.2): no more than 30 s on the
  project's machine.
- Under (a): how many files `LEFT_OUT` holds against the list. A list that stops growing while
  readers are added is a sign the check misses them.

## How it is taken back

One pull request: delete `tests/local_guards.txt` and `tests/test_local_guards.py` where built,
and take the lines of W48.2 and W48.3 back out. Nothing on GitHub, in the plugin or in any store
depends on them.

## Beside the other four

- **W49** (a lane for documents alone) needs to know which tests read documents. The table above,
  and under (a) `LEFT_OUT`, hold that; W49 can read them, but W48 does not need W49. Both edit the
  "Documents only" item of the rule and of `CONTRIBUTING.md`. Suggested order, the owner's to set:
  W48 first, as its edit is smaller, then W49 words its lane on top.
- **W51** (the tests without Home Assistant in a part of their own) also keeps a list of test
  files by looking through `tests/`. Under W48-Q1 (a), whichever comes first writes that look; the
  second takes it, so there is one way to read a test file's imports and reads, not two. W48
  touches neither `tests/parts.py`, `tests/conftest.py` nor the workflow.
- **W50** (early warnings) and **W52** (six parts) change the workflow and
  `scripts/ci_select.py`; W48 changes neither, nor `tests/test_ci_select.py`. No shared lines.
- One pull request is open at a time, so no two of them edit `CLAUDE.md` at once.

## What does not change

- GitHub's runs: the full set on a pull request into `qas`, the markers, the early warnings, the
  parts — as W37 left them.
- The rest of the local rule: style, types, core, touched files, floors, the named lines.
- The plugin, the page, the simulator, J4's runner, `pyproject.toml`, the agents' definitions.
- No user sees a change: no changelog entry.

## Docs to change

- `CLAUDE.md`, "Local tests" (W48.2; English only).
- `CONTRIBUTING.md`, the local checks (W48.3; English only, no Polish twin).
- The board, `docs/en/development/plan.md` and `docs/pl/development/plan.md`: W48's row, with the
  pull request.

## J4 impact

None. W48 changes no file of `devenv/j4/`, of the three `frontend/e2e/` modules J4's runner loads,
of the plugin or of the simulator; the runner reads none of the new files.

## Out of scope

- Way (3), the script, unless the owner picks it in W48-Q1.
- Running any of this on GitHub, or changing what runs there.
- Making the guards themselves faster.
- A check by test function (W48.1 says why), and the named lines' gaps beyond Fact 6.
- Tests bound to one machine (#564's kind).
