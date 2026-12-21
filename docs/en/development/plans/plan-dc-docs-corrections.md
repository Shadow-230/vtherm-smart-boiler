# Plan — The documentation brought in line with the code and with itself

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

Planned 2026-12-20 at the owner's request, after the analysis of the documentation of the same
day; revised the same day after the plan's critique (fifteen findings, each checked in the files
and taken in); every decision answered by the owner the same day (DC-D1 to DC-D13 and the points
asked back); approved by the owner on 2026-12-20 ("execute the plan"; many agents allowed). Built
through the flow of `CLAUDE.md`, "Building a step with subagents", in three pull requests into
`qas`: DC0 to DC4 as one, gathered on the work branch at the owner's word; DC5 after W37 was
finished; the rename, DC3.7, alone and last.

Documents only, in English and Polish alike, plus one part of tests (DC5). No code of the plugin
changes: nothing in control, nothing written to a boiler. The line numbers below are those of
`main` 2d51c2ba (`v0.2.7`); each step finds its place again by the quoted words.

## Start here

1. Every decision is answered (below), and the plan is approved.
2. The bookkeeping after 0.2.7 is the first commit of this plan's first pull request, taken from
   the branch it waited on (made 2026-12-19, never pushed), with its second commit; that one's
   new work item is W38 here, W37 being the tests on GitHub since.
3. DC5 touches what W37 builds (below, "Beside W37"): it is built after W37.9.
4. Then DC0, and the parts in order: DC1 (wrong statements), DC2 (history out of the current
   documents), DC3 (finding one's way), DC4 (the documents' build), DC5 (the guards). DC6 lists
   what is left for later plans.

## Where this comes from

The analysis of 2026-12-20 (`research/2026-12-20-docs-analysis.md`, not in the repository) looked
at `main` 2d51c2ba, the tree of `v0.2.7`.

- **Checked by script:** 893 internal links and their anchors (all resolve); the headings and the
  numbers of every English document against its Polish twin; every entity, repair issue, option
  and action of the plugin against the guide; the device cards against the device files (the
  same, line for line).
- **Checked statement by statement** by ten read-only critics, each finding then checked by the
  main session: the whole user guide, the README and the whole technical document — about 1,600
  statements, about 1,500 the same as the code. No number that decides what is written to a
  boiler was found wrong.
- **Not checked statement by statement:** the scope, the test environment, the literature, the
  changelog (DC6).

**Beside W37.** While this plan was written, `dev` moved on (to 94453fa0) with W37, the tests on
GitHub in stages (`plan-w37-ci-stages.md`), built by another session. Two things meet:

- W37 retired `dev` on 2026-12-20; this plan's pull requests go into `qas`.
- W37's script lists the "documents no test reads" (`scripts/ci_select.py`, `NO_TEST_READS`:
  `docs/<language>/development/`, `testing/`, `technical/`, the pictures, the maps, the README
  pair, `CLAUDE.md`, `CONTRIBUTING.md`, `devenv/README.md`); a change to those alone is to run no
  tests. A test that reads every document (DC5) makes that list untrue. DC-D10 says how the two
  can fit; nothing of W37 is changed by this plan without the owner's word.

What was found, in four kinds:

| Kind | How many | Where |
|---|---|---|
| A statement that differs from the code | 14 in the guide, 4 in the technical document, 3 small ones elsewhere | DC1 |
| Something the code does that no document says | 9 groups | DC1 |
| History standing in a current document as if it were today | 6 groups | DC2 |
| A reader cannot find or trust the place | 9 groups | DC3, DC4 |

Why it drifted (the analyst's reading): each step added to paragraphs and cells that were already
there, and nothing was taken out; a plan's status line is frozen on the day it was planned;
documents marked "current" hold history, and each such line needs a Polish twin; the code
families grew after the reference page was written.

## The owner's decisions 🔒

Each is the owner's to make. All were answered on 2026-12-20; each answer is written under its
decision, in the owner's words where they add to the option.

**DC-D1 ✅ — A built plan's status line.** Ten plans say something untrue of themselves, though they
are built and released: "nothing built yet" (`plan-i13-literature.md:3`, `plan-i14-first-configuration.md:3`), "Nothing
here is started" (`plan-0.2.5.md:4`), "not started" (its five step plans: `-experimental`,
`-i23-5`, `-w18`, `-w30`, `-w31`), a pull request "not merged yet" (`plan-u-dashboard-ui.md:5`), a
step "next" (`plan-t-device-templates-2.md:5`). Two name a step as still waiting that DC3 checks
(`plan-i23-activation-delay.md:4`, "I23.5 and I23.6 are for consideration" — I23.5 has its own plan;
`plan-m-mcp.md:3`, "M4 waits for the first stable release"). Four more say only "planned `<date>`"
(`plan-i15-settings-and-page.md` to `-i18.md`). The rule "history: only the ✅ of a finished step is added" keeps
them so.

**Decided: (a), as an exception** (the owner, 2026-12-20: "we are cleaning up, so it is an
exception"). The status lines are put right in this clean-up, as an exception to "history is
frozen". On later plans the owner, the same day: the one plan file — the board, DC-D13 — shows the
history and what is to come and may be changed; other files to be explained.

*A plan's own status line — decided* (the owner, 2026-12-20: "this must be cleaned up, as
recommended"). The question was about the 52 plan files, each with a "Status:" line at its top, not
about the board. Now that the board holds the state, a plan's status line holds none. In this
clean-up every built plan's line becomes the same sentence — history, kept as it was written, and
where it stands is on the board (a link). A new plan's line says when it was planned and approved
and points to the board the same way. Then no line can grow untrue, and no exception is needed
again.

- (a) *Recommended.* The rule gets one more allowed change: when a plan is built, its status line
  is replaced once by "Status: history — built `<date>`, released in `<version>`; kept as it was
  written", after the fifteen oldest plans, which open with "Status: history — kept as it was
  written". The sixteen are closed so in DC3; every other built plan is checked there too.
- (b) The lines stay; only the new index (DC-D2) says what is built.

**DC-D2 ✅ — Finding a plan.** Fifty plans and four reviews have no list. One plan is in no list at
all (`plan-0.2.5-w31.md`); two more are only in `CLAUDE.md`'s long sentence, not in the development
plan's list (`plan-0.2-i9.md`, `plan-0.2.3.md`). File names follow three schemes, and some name a
release the work did not go out in (W33 and W36 under 0.2.6, released in 0.2.7).

**Decided: (b), and the index** (the owner, 2026-12-20: "2b + the index"). The files are renamed to
one scheme, every link and every mention changed, and the index of (a) is made too. Which scheme is
DC-D12. What the rename touches is in DC3.7.

- (a) *Recommended.* No file is renamed: 893 links and the codes in the code's comments point at
  these names. An index is added, `plans/README.md` and `reviews/README.md`: one row per file —
  what it is, its state (open, built, replaced), the release it went out in. The list "Release
  plans" in the development plan and the long sentence "Where to continue" in `CLAUDE.md` shrink
  to what is open, with a link to the index.
- (b) The files are renamed to one scheme, with every link and comment changed.

**DC-D3 ✅ — A released version's test report.** The map calls the reports of 0.2.3 to 0.2.6
"current", though a released report is never changed again. The Polish report of 0.2.3 has 398
lines against 4,100, stops at October and says of later sections "not in this file yet".

**Decided: (b)** (the owner, 2026-12-20).

*The Polish `unreleased.md` — decided* (the owner, 2026-12-20: "why describe what is not
released?", then "yes" to the proposal). The report in work is needed: each run is written down
when it is made, and at the release it is the proof of what the code passed before it reaches a
boiler. Its Polish twin is not: 324 lines of commits, pull requests and run codes, translated
through every cycle and, under (b), thrown away at the release. So every test report is English
only, the one in work too, as the plans, the reviews and the dated reports already are. In Polish
stays the page that says what a report holds (`testing/reports/README.md`). The Polish reports of
0.2.4 to 0.2.7 stay as they are, as history; the Polish `unreleased.md` goes, and the Polish map
and the Polish reports' page link the English one.

- (a) *Recommended.* A report becomes history at the bookkeeping: its status line and the map say
  so, in both languages, and it is not changed after. The twin rule stays for new reports. The
  Polish report of 0.2.3 is replaced by a short Polish page: what the report holds, and that the
  full text is the English one. This changes two rules of `CLAUDE.md`, both named in DC3.3:
  "history stays in English only" gets its exception (a released report keeps the Polish twin it
  had), and the bookkeeping's step 7 gains the status line's change.
- (b) As (a), and released reports are English only from now on; the Polish ones of 0.2.4 to
  0.2.7 stay as they are.
- (c) The Polish report of 0.2.3 is translated in full.

**DC-D4 ✅ — The development plan.** It is marked current and has a Polish twin, but a third of it
is closed history ("Before the first release — open for the review (K4)", "The way to 0.2.3"), its
Releases table has a cell of about 580 words, and "Before 0.3" mixes built items with open ones.

**Decided: (a)** (the owner, 2026-12-20).

- (a) *Recommended.* The plan keeps what is current: the approach, the tracks, the test
  environment, a Releases table with short rows (one per release, 0.2.3 to today among them), and
  what is open before 0.3. The closed sections move, unchanged, to a history file beside it,
  `development/history-to-0.2.7.md`, English only. The list of plans moves to the index (DC-D2).
- (b) It stays as it is; only wrong facts are corrected.

**DC-D5 ✅ — The betas' history in the user guide.** Section 2 holds about 100 lines "Updating from
0.2.3-beta.N / rc.1", out of order, and nothing for 0.2.4 to 0.2.7, whose update notes are in the
release notes. Those releases are gone from GitHub: the releases page and the tags hold 0.2.4,
0.2.5, 0.2.6, 0.2.7-rc.1 and 0.2.7, each with its zip — no beta, no 0.2.3-rc.1, and no 0.2.3 (read
with `gh` on 2026-12-20). Someone who installed one of them may still update from it. Section 4.13,
"The modulation cap (removed)", tells of a removed function; it also holds what a user still needs:
how to undo a cap by hand when the repair "A modulation cap may still limit the boiler" comes up.

**Decided: (a)** (the owner, 2026-12-20), but for one thing: the route "install 0.2.4 first"
named in (a) goes after all (the owner's answer under DC-D7).

- (a) *Recommended.* The update notes of the betas and the release candidate go; the sentence
  already there stays: what to do after an update is in each release's notes. Nothing a user may
  still meet goes with them: each repair and each change the notes name that today's code still
  makes on an update — the underfloor question per circuit, "Control waits: is the boiler
  low-temperature or standard?", "Check your flue-gas warning: its default changed", the curve
  converted to a slope and a shift with how far the water may differ, the history read in full
  once — keeps or gets its place in section 7 or section 4. Section 4.13 keeps its place and
  number, under a title that says what it is for ("A modulation cap left by an earlier
  version"), with the repair, the steps to undo the cap, and the cautious route "install 0.2.4
  first" for as long as 0.2.4 can be downloaded. Nothing is renumbered, so no link to 4.14 or
  4.15 breaks.
- (b) As (a), but the steps move to section 14 (Troubleshooting), section 4.13 goes, and 4.14
  and 4.15 are renumbered with every link to them. Links from outside the repository to those
  two sections would break.
- (c) The notes move to an appendix at the guide's end.

**DC-D6 ✅ — "Provisional", "K4", "before the first release".** K4 closed on 2026-12-08
(`development/plan.md:196`) and the first release, 0.2.3, is dated 2026-12-14 (`CHANGELOG.md`). The
guide still says values "may change before the first release" (`:21`, `:1847`, `:2992`, `:3400`)
and calls itself "A beta" (`:3378`). The scope uses "provisional" about 136 times and "K4" about
153 times, and its opening defines the mark as "confirmed or changed at the review before anything
reaches a real boiler". Some marks were added after K4 (`scope.md:882`, `:1026`, both 2026-12-09),
and a few uses of the word mean something else: a diagnosis on too few days (`scope.md:1579`,
`:1875`, `:1892`).

**Decided: (a)** (the owner, 2026-12-20).

- (a) *Recommended.* The guide's sentences go. In the scope the mark stays where it is, as one
  word, "provisional", with a new meaning stated once in the opening, without a date: the
  plugin's own choice, not taken from a published source or the boiler's own data, and checked
  again on real boilers' data. ", K4" is taken off the marks. The diagnosis's "provisional" is a
  different thing and is not touched.
- (b) Every mark is removed from the scope.
- (c) The scope is left as it is.

**DC-D7 ✅ — Home Assistant 2026.10 and release 0.2.4.** The README's requirements table
(`README.md:148`) and the guide's section 1 (`:46`) still say "0.2.4 still runs on 2026.10.4", and
the guide gives HACS's steps to install 0.2.4 twice (`:107-112`, `:1721-1724`).

**Decided: (b), removed** (the owner, 2026-12-20). The sentence "0.2.4 still runs on 2026.10.4"
goes from the README pair's requirements (`README.md:148`) and from the guide's section 1 (`:46`).

*Two more places that name 0.2.4 — decided* (the owner, 2026-12-20: "clean up the references"; both
as proposed). **The older Home Assistant's way in.** The README's installation step says "or as a
custom repository in HACS (2026.10 and earlier; it offers 0.2.4 only)" (`README.md:165-166`), and
the guide's section 2 has the steps under "Home Assistant 2026.10 and earlier (HACS; 0.2.4 and
earlier)" (`:92-97`). Both go, and section 2 keeps one sentence that names no version — on a Home
Assistant older than 2026.11, update Home Assistant first: the current release does not install
there. Without any word a user there would add the repository in HACS, get the old release unasked,
and read a guide that describes what it does not have. **The first beta's modulation cap.** Section
4.13 says: with 0.2.3-beta.1 and the cap on, install 0.2.4 first, since 0.2.4 still removes the cap
by itself and later versions do not (`:1721-1724`; the changelog's entry in 0.2.5). The route goes,
which changes what DC-D5 (a) said of it. Nobody is left alone by that: where a cap may be in force,
the repair "A modulation cap may still limit the boiler" comes up by itself, and 4.13 keeps the
steps to undo it by hand; the notes of 0.2.5 keep the route for whoever looks there. And the route
would turn false, with nothing to remind anyone, the day 0.2.4 leaves the releases page as 0.2.3
and the betas did.

- (a) *Recommended.* Kept while 0.2.4 is on the releases page, each thing once: the sentence on
  Home Assistant 2026.10 as a short note in the guide's section 2, and the steps to install
  0.2.4 in section 4.13 only, beside the cap they are for (DC-D5). The requirements say what
  today's release needs.
- (b) Removed.

**DC-D8 ✅ — The VTherm Dashboard's version.** The README says "checked with 0.4.0"
(`README.md:152`); the automated tests render the plugin in 0.3.1
(`scripts/bootstrap_dashboard.sh:13`, `technical.md:1081`), and the test Home Assistants ran 0.4.0
(`testing/reports/0.2.5.md:39`). Both are true; the README tells only one.

**Decided: (a)** (the owner, 2026-12-20).

- (a) *Recommended.* The README pair says both: seen in 0.4.0 on the test Home Assistant, tested
  automatically in 0.3.1. Whether the tests' version moves to the newest is W37's question
  (W37-Q9), not this plan's.
- (b) The README stays as it is.

**DC-D9 ✅ — Long paragraphs.** The rule is short sentences. The guide has 47 paragraphs or bullets
over 150 words (the longest 1,667), the technical document one of 2,170 words.

**Decided: (a)** (the owner, 2026-12-20).

- (a) *Recommended.* This plan splits only the worst places it touches anyway (DC4). A pass over
  the whole guide for plain language is a plan of its own (DC6).
- (b) The whole guide is rewritten here.

**DC-D10 ✅ — Guards against the next drift.** Today tests read a few documents for single things:
the guide's section 12 must keep its anchor (`tests/test_settings_texts.py:85-93`), the device
cards must be the device files (`tests/test_device_templates.py:1522-1545`), the changelog's form
(`tests/test_release.py`). Nothing checks links, the twins' headings, the map, or whether the guide
names every entity and repair. W37's rule is decided (W37-Q4 (a)): a change to a document a test
reads runs the whole test set on GitHub; only documents no test reads run none.

**Decided: (a)** (the owner, 2026-12-20).

- (a) *Recommended.* A test file for the documents (DC5), without Home Assistant, a few seconds
  long. By W37's own rule every document is then one a test reads: W37's list of "documents no
  test reads" is cut down to match, and a change to documents alone runs the whole set on GitHub,
  about 7 minutes. Simple, and a broken link shows in its own pull request. The list is in a
  script, not in the workflow: no `workflow` scope is needed.
- (b) As (a), but with a small job of its own on GitHub that runs only this file for a change to
  documents alone, so such a change still costs seconds. It changes the workflow (the owner's
  scope for that push) and W37's script, after W37's switch.
- (c) The test file is run locally only, whenever a document changes. W37's list stays, and a
  break shows on GitHub first at the next pull request that runs the tests.
- (d) No test; the documents' critic checks by hand at each step.

Under (a) and (b) the step is built after W37.9, where the local rule "tests sized to the
change" is rewritten anyway (W37-Q8, open): this plan adds its line there, not before.

**DC-D12 ✅ — The plans' file names: which scheme.** **Decided: (b)** (the owner, 2026-12-20). Today
there are three: a release's gathered scope (`plan-0.2.5.md`, `plan-0.3.md` — 9 files, the details
of 0.2.2 among them); a step under a release's number (`plan-0.2-i13.md`, `plan-0.2.5-w31.md`,
`plan-0.2.6-w33.md` — 34 files); a topic (`plan-mcp.md`, `plan-dashboard-ui.md`,
`plan-ci-stages.md` — 9 files). The second is the one that misleads: the number is the release the
step was planned under, not the one it went out in (I13 to I31 stand under "0.2" and went out in
0.2.3; W33 and W36 under "0.2.6", out in 0.2.7), and by the rule of `CLAUDE.md` a change does not
know its release when it is planned.

How VT and SmartPI name theirs (their repositories read on GitHub, 2026-12-20, at the owner's
question). VT: the user's documentation by topic, the same name in each of five languages
(`documentation/en/feature-advanced.md`); the technical notes by topic
(`documentation/tech-docs/central-boiler.md`); three plans by topic
(`plans/heating-failure-detection-plugin.md`); a finished change's papers in a folder named by date
and topic (`openspec/changes/archive/2026-12-19-timed-preset-restore-requested-preset/`). A plan in
work is not in the repository at all (its template: "local, never versioned"). SmartPI keeps no
plan in its repository; its four documents per language are named by topic. Neither puts a
release's number in a file's name, and neither has step codes.
- (a) One rule: a release's scope is `plan-<version>.md`; every other plan is `plan-<its step code
  or its topic>.md`, never with a release in its name. Only the 34 step plans are renamed, by
  dropping the release: `plan-0.2-i13.md` → `plan-i13.md`, `plan-0.2.5-w31.md` → `plan-w31.md`,
  `plan-0.2.6-w33.md` → `plan-w33.md`, `plan-0.2.5-i23-5.md` → `plan-i23-5.md`,
  `plan-0.2.5-experimental.md` → `plan-experimental.md`. The release plans and the topic plans keep
  their names. The index says which release each went out in. The smallest change; a name such as
  `plan-i13.md` still says nothing without the index.
- (b) *Recommended* (changed from (a) after the look at VT). As (a), and a step's file also carries
  a word or two for its subject, as VT's files do: `plan-i13-literature.md`,
  `plan-w33-outdoor-cutoff.md`; each topic plan that has a code gets it in front
  (`plan-w37-ci-stages.md`). The code stays because the code's comments, the tests and the
  changelog's history point at steps by it. 43 of the 52 files are renamed instead of 34 — one
  script does either — and 34 subject words are chosen once, each from its plan's own title, listed
  for the owner before the rename.
- (c) By the release a plan went out in (`plan-0.2.3-i13.md`, `plan-0.2.7-w33.md`). True for what
  is released; a plan not yet released has no name until then.

**DC-D13 ✅ — One file that says what is done and what is left.** **Decided: (a)** (the owner,
2026-12-20: "the development plan is the board and the index at once"). The owner, 2026-12-20:
"ideally I would also have one file with the plan, so there is one reference for what is ready and
what is still to do". Today that is told in five places, none complete: the development plan (490
lines, history and open items mixed), `plan-0.3.md` (the work items W1 to W38 and "Releases after
0.2.5"), each plan's own ✅ marks, `CLAUDE.md`'s "Where to continue" (one sentence of about 730
words), and the README's roadmap. DC-D2's index and DC-D4's shorter development plan would still be
two lists. - (a) *Recommended.* The development plan (`docs/en/development/plan.md`, with its
Polish twin) becomes that one file, a board of three short tables. **In work**: each item being
built, its state, what it waits for (the owner's decision, another item). **To do**: each open work
item by the release it is aimed at (0.3, 0.4, later), one line each. **Done**: each finished item
by the release it went out in. Every row names its item's code, says in a few words what it is, and
links its plan — so the board is also DC-D2's index of the plans, and no second list is made (the
reviews keep a small index of their own). Everything else stops keeping state and points here:
`CLAUDE.md`'s "Where to continue" becomes "the first open row of the board", the README's roadmap
stays the user's short view by release, `plan-0.3.md` keeps what each item is but not where it
stands. A plan's own ✅ marks stay, as the fine print of one item. What the development plan holds
today besides state — the approach, the tracks, the test environment — stays below the board,
short; its closed history moves out as DC-D4 (a) says. The rule that keeps it true: the pull
request that finishes or opens an item changes its row, and DC5's test fails where a plan's file
has no row or two. - (b) A new file for the board alone (`docs/en/development/status.md`); the
development plan stays a describing document. One more file, and the question "which of the two"
comes back. - (c) As answered so far: the shorter development plan (DC-D4) and a separate index of
the plans (DC-D2).

**DC-D11 ✅ — The README's order. Decided: (a)** (the owner, 2026-12-20: "opcja a"). The README pair
(286 lines) runs: the introduction (about 310 words: what the plugin is, what it is not, the
warning box), "What it does" (685 words), "How it looks" (six pictures), "Use cases", then
"Requirements" at line 144 and "Installation" at line 161 — 1,687 words in. The owner asked whether
installation should come earlier, with a basic description before it (2026-12-20).

How others do it (20 READMEs read on GitHub, 2026-12-20: the two VT plugins SmartPI and
`vtherm_hysteresis`, Solar Optimizer, Better Thermostat, Adaptive Lighting, Frigate's
integration, Mushroom, Sonoff LAN, Tuya Local, Meross LAN, LocalTuya, the scheduler, Thermal
Comfort, Octopus Energy and others): none puts installation first. Of the 17 with an
installation section, each opens with what the thing is — most add a short list of features and
one picture — and installation follows after about 200 words (the middle value; most between 60
and 330). The long parts — every feature, the settings, examples — come after it. Only two keep
more text before installation than this README does.

- (a) *Recommended and decided.* The introduction stays first, as the basic description: it already
  is as long as most projects' whole opening. The overview picture moves up, right under it. Then
  "Requirements" and "Installation" together, then "What it does", the other pictures, "Use cases"
  and the rest in today's order. No text is written twice, so nothing new can drift. The headings
  keep their words, so the links to them hold.
- (b) As (a), with a short list "In short" (five or six lines) between the introduction and the
  requirements, as many projects have. It repeats "What it does" in small: two places to keep
  the same.
- (c) The order stays; one line of links is added under the title: Installation · Requirements ·
  User guide · Quick start.
- (d) As it is.

## DC0 — The plan listed

- ✅ **DC0.1** This plan in the development plan's list of plans (English and Polish; from DC3.1
  on, its row on the board) and in
  `CLAUDE.md`'s "Where to continue". In the first pull request after the bookkeeping is merged.

## DC1 — Statements that differ from the code

No decision needed, except where marked. English and Polish in the same pull request: every
difference below was found the same in the Polish twin wherever it was opened.

**DC1.1 ✅ — The user guide: wrong or incomplete statements.**

| Where | It says | The code |
|---|---|---|
| `user-guide.md:297`, `README.md:45` | the diagnosis needs 7 days of data | also 20 complete heating burns; 6.3 days are enough (`core/diagnosis.py:71`, `:206`, `:429`) |
| `:224` (quick start) | control needs at least the flame and the flow | not on a relay (`control_config.py:3029-3039`); sections 1 and 5.4 say it right |
| `:962` (4.7) | the tick "The boiler has its own room controller" counts on an entity path | only on the entity path with the virtual topology, and on a relay (`control_config.py:2523-2531`) |
| `:1371-1379` (4.11), `:573-579` (4.3) | four reasons of **Gives no heat**; the off reasons of **Heat call** | a fifth, `outdoor_cutoff` (`core/boiler_call.py:83-92`) |
| `:1664`, `:1681` (the dashboard) | "the tab Boiler"; settings "as Boiler (Smart Boiler)" | the tab and the settings are named "Smart Boiler" (`custom_components/vtherm_smart_boiler/frontend/translations/en.json:943`, `:1023`). "Five groups" (`:1686`) is right and stays: a sixth, "Other settings", shows only for an item of a later version (`frontend/src/settings.ts:87-97`) |
| `:1785-1792` (4.15) | five of the eight AI tools by a shorter name ("Alarms", "Journal", "Burner", "Rooms", "Settings") | "Boiler alarms", "Boiler journal", "Boiler burner", "Rooms and the boiler", "Boiler settings" (`llm.py:641`, `:735`, `:925`, `:1081`, `:1226`) |
| `:2554-2592` (section 8) | "Waiting covers every blocker"; the boiler's own fault "stays in Controlling" | a blocker gives the state "Not allowed" — and still hands the boiler back once where control was running, which the correction keeps (`core/controller.py:715-721`, `:908-910`); the diagram and its notes do not name three of the eight states of **Control state**: "Not allowed", "Fallback setpoint", "Boiler fault: heating off" (`core/controller.py:294-302`, `translations/en.json`) |
| `:2373` (7.1) | low flow: all valves closed while the pump runs | only after 15 minutes (`core/alarms.py:992`) |
| `:2499` (7.4) | outdoor sensor problem: stuck, or far from the weather entity | a third cause: it shows the weather entity's own value (section 9 names it) |
| `:2628`, `:2633` (section 9) | no *hidden* mark | **Outdoor sensor problem** and the three early warnings are hidden by default (`binary_sensor.py:38-40`, `:368`) |
| `:2980` (12.14), `:2839` (12.6) | no level given | "Return by itself after another controller" and "Circuit: too hot above / for" are asked at the advanced level only (`config_flow.py:3363`, `:1608`) |
| `:2670` (section 10) | a signal's age limit is "settable per signal" | there is no form (section 6.8 and the code); Polish the same (`pl:2774`) |
| `:243`, `:333`, `:654`, `:1640`, `:2620` against `:1802` | the sensor **Boiler diagnosis**, and once **Diagnosis** | its name is "Diagnosis" (`translations/en.json:1361`): one name throughout |
| `:502`, `:1847` | the step codes "I13.6" and "K4" in a user's text | codes belong to the plans: taken out |

**DC1.2 ✅ — The user guide: what it does not say.**

- The outdoor cut-off on the Smart Boiler page and in the VTherm Dashboard (sections 4.12 to
  4.15 have no word of it): the status line, the drawing, the card on **Status and alarms**, the
  two journal entries, the two AI tools that tell it.
- A circuit behind a mixing valve on the Overview: its tile and its chart; "three charts" put
  right. The same circuit in section 4.2's list of what control can run (`:479-481`).
- Twelve fields of the settings whose label, as the form shows it, is nowhere in the guide
  (checked 2026-12-20 against `translations/en.json`): "Maximum power", "Bypass or low-loss
  header", "Heating switch write type", "What the hand-back value does", "External control
  switch write type", "Wired thermostat room temperature", "Flue gas temperature", "Add an
  area's rooms", "Fixed water temperature", "Timer length (min)", "State after a power cut",
  "External control switch". Some are told in other words (a mixing circuit's "A fixed
  temperature", `:1209`; the write types; the flue gas sensor): for each, the writer first finds
  whether section 12 or section 5 tells it. Where it is told, the form's label is added so a
  user can find it; where it is not ("Bypass or low-loss header" for one), it is described: what
  it does, its default, what it risks.
- Section 15, three limits a user can hit, each with a link to where it is described: one
  circuit straight from the boiler, boiler classes that are monitor only, a relay confirmed as a
  separate contact.
- Smaller: the event `vtherm_smart_boiler_boiler_call` also carries `entry_id`; "No sign the
  boiler heats" is not judged during a hot-water draw and 120 s after it; the menu item
  "Connection and boiler type" in the quick start's list of screens.

**DC1.3 ✅ — Two repair issues: settled, nothing to write.** "The heating curve looks too low
for …" (`curve_too_low`) and "… stays below its setpoint" (`room_short_at_limit`) are in the
translations and in `control.py:470-471`, and nowhere in the guide. Read in the code on
2026-12-20: both come up only with the comfort correction at its limit for three hours
(`control.py:3702-3711`), the correction is not offered in this version
(`control_config.py:172-179`, the owner's decision of 2026-12-08, I22), and a stored "on" is read
as off (`control_config.py:1652-1663`). So neither can come up, and the guide is right to leave
them out, as it leaves out the correction's two entities. They are no dead code: the correction's
code is kept on purpose for its analysis. DC5's test lists the two titles among the ones left
out, with this reason; they get their rows when the correction is offered again.

**DC1.4 ✅ — The technical document.**

| Where | It says | The code |
|---|---|---|
| `technical.md:7` | "In development, not released. The integration has not yet run on a real boiler." | released: the box goes, with nothing in its place |
| `:93-95` | the repair "Reload Versatile Thermostat once" 15 minutes after the registration | 60 s where Home Assistant already ran, the case described; 15 minutes otherwise (`feature_manager.py:58-62`) |
| `:135-136` | the simulator's folder holds two test components | three: `j4_faults` too |
| `:717`, `:809`, `:796`, `:638` | four shortened statements | the 10 minutes after a repeated loss; the sidebar page also saved without a reload; what lapses by itself, as `lapses_by_itself` has it; the two other modules that write entities |
| section 5 | migrations named to minor version 34 | 35, the outdoor cut-off on by default (`__init__.py:522-545`) |
| section 6 | the stores and the table of repair issues | the `alive` store and the forecast files added; the two repairs of the outdoor cut-off |
| section 7 | the test layers and pins | CI's early warnings, the coverage floors, the tests' split into parts |

**DC1.5 ✅ — Small ones elsewhere.**

- `CONTRIBUTING.md:38`: a release "titled with the version alone" — the title is "Smart Boiler
  vX.Y.Z" (`scripts/release.py:47`, `:412`). `:13`: `main` "from the first release on" reworded.
- `development/plan.md:466`: "seven read-only tools" — eight.
- `README.md:152`: the dashboard's version, as DC-D8 says.

**DC1.6 ✅ — The README pair's links, where the README is shown outside GitHub.** On GitHub every link
of both READMEs resolves (59 each, read as GitHub renders them, 2026-12-20). HACS shows the README
too, and changes its text first (HACS's page code, `hacs/frontend`, `src/tools/markdown.ts`, read
2026-12-20): it completes a relative link only where the link is written in one piece,
`[words](path)`; and it turns every `name/name#number` into a link to an issue. Each README writes
its links to the documents the other way — the words in the text, the address in a list at the
file's end — so there:

- 19 addresses, used 22 times, stay relative and lead nowhere: the user guide, the whole table
  "Documentation", the development plan, the documents' map, the license, `CONTRIBUTING.md`;
- 13 of them, the links to the guide's numbered sections (`user-guide.md#2-installation` …), are
  cut in two by the issue rule, so the link is not a link at all and its address shows as text;
- the logo, an HTML `<img>` with a relative address, does not show.

The pictures and "Polska wersja", written in one piece, work. How Home Assistant's Marketplace
(2026.11) shows the README is not known: assumed the same until seen on the test Home Assistant.

The correction, both READMEs: every link to a file of the repository is a full address
(`https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/…`), the logo likewise; and no
address ends in `#` and a digit after a path. For the guide's sections that means one of two,
the planner's to pick with the critic: the table "Documentation" links the guide itself and
names the section in words, or the guide's top sections get a named anchor each (`<a
id="installation">`) beside their number, in both languages. DC5's test then holds the README
pair to three rules of our own: no relative address in the list at the end, no relative `<img>`,
no `#` and a digit after a path.

Also here: the table's link words are bare numbers ("4", "1–3", "10, 11" — the last leads to 10
only): each row's link becomes the row's own words.

**DC1.7 ✅ — The README pair's order (DC-D11 (a)).** Both READMEs, the same way: the introduction
and its warning box; the overview picture, moved up from "How it looks"; "Requirements";
"Installation"; then "What it does", "How it looks" with the other five pictures, "Use cases" and
the rest as today. Sections are moved whole: no sentence is rewritten or added, the headings keep
their words, and the shields' links at the top (`#status`, `#installation`) still land.

**Checks for DC1.** The documents' critic goes through each changed place against the code named
above, and through the Polish twin. The main session runs the link and twin checks.

## DC2 — History out of the current documents

Needs DC-D5, DC-D6, DC-D7.

- ✅ **DC2.1** The user guide, section 2: the update notes of the betas and the release candidate,
  as DC-D5 says. Section 4.13 and the two links to it (`:112`, `:2537`). Whatever DC-D5's answer,
  the numbered top sections keep their numbers and titles in both languages: the README pair
  links thirteen of them, and the plugin's settings forms link section 12 by its anchor, also in
  the versions already released (`config_flow.py:2017-2018`).
- ✅ **DC2.2** The user guide: the sentences on a beta, on values that may change before the first
  release, and "This guide is a summary" (`:19`) reworded — it is the user's full manual, and the
  scope is the reference for developers. Section 15's first and last lines.
- ✅ **DC2.3** The scope: the opening's meaning of "provisional" and the marks, as DC-D6 says.
  Section 12 "Release" rewritten in a few lines to what is true today: how the plugin is
  published and what it needs; the plan of "0.2.2b1" goes.
- ✅ **DC2.4** No word of 0.2.4 or Home Assistant 2026.10 is left in the README pair or the guide
  (DC-D7 (b) and its two points): the sentence in the requirements and in the guide's section 1;
  the README's installation step, which keeps the Marketplace alone; the guide's steps for HACS on
  an older Home Assistant, in whose place section 2 gets the one sentence without a version; the
  route "install 0.2.4 first" in section 4.13, which keeps the repair and the steps to undo a cap
  by hand.

**Checks for DC2.** No link broken by a removed or renumbered section; the twins' headings the
same; a search of the current documents for "beta", "before the first release", "before release"
finds only the places meant to stay (the changelog's history, the release rules). For every
removed note: each repair and each effect of an update it names is still told in section 4 or 7,
checked by the critic line by line against the removed text.

## DC3 — Finding one's way

Needs DC-D1, DC-D2, DC-D3.

- ✅ **DC3.1** The board (DC-D13 (a), with DC-D2's index in it): the development plan opens with three
  tables — in work, to do, done — one row per work item: its code, a few words, its state or its
  release, its plan. Built from each plan's own text, `plan-0.3.md`'s work items and the changelog;
  every plan file has exactly one row, and an item without a plan of its own has a row too. Below
  the board, short: the approach, the tracks, the test environment. The reviews get a small index
  of their own (`reviews/README.md`). The map links the board. Done together with DC4.1, in one
  pull request: both rebuild the same file, in English and Polish.
- ✅ **DC3.2** The plans' status lines (DC-D1 and its point): every built plan's line becomes the one
  sentence that points to the board; the plans still open get the new form too. The rule goes into
  `CLAUDE.md` (the main session) and into the map's note on history: a plan's status line holds no
  state; a frozen plan is changed only in its ✅ marks, and in a link when a file is renamed.
  Left as it was: `plan-w37-ci-stages.md`'s line, in work in another session; that session gives it
  the new form.
- ✅ **DC3.3** The reports (DC-D3 (b) and its point): every test report is English only. A released
  report's status line and the map say "history", the map's rows in the releases' order; the Polish
  report of 0.2.3 becomes the short page; the Polish reports of 0.2.4 to 0.2.7 stay as they are;
  the Polish `unreleased.md` is removed, and the Polish map and the Polish
  `testing/reports/README.md` link the English report in work. `CLAUDE.md`'s rules that change with
  it, the main session's: the twin rule and the history rule (test reports are English only), and
  the bookkeeping's step 7 (one file renamed, not two). Before it is built, the tests and
  `scripts/release.py` are read for anything that expects a Polish report (`scripts/ci_select.py`
  and its tests name the Polish `unreleased.md` as an example path).
- ✅ **DC3.4** The reference codes page, to today's code families:
  - the steps I13 to I31, each to its plan; "I6 to I12" put right;
  - `W`: W1–W6 of plan 0.2.1 told apart from W1–W38 of the plans after 0.2.4, by where each is
    used; `M` likewise (plan 0.2.1 against the AI assistants' M1–M4);
  - `T`: a missing test (`T-n`), a device-template step (`Tn`), a dashboard test (T1–T4), and the
    J4 scenarios named T;
  - VD1–VD8, B0, OC1–OC5, DB1, the codes of this plan;
  - the J4 session codes (`code a` … `code ap`) and where each report lists them; findings `F-n`
    and limits `L-n` by the report that holds them; the note on `F14` brought up to date.
- ✅ **DC3.5** `testing/reports/README.md` and the test environment: the runner's scripts as they
  are today (25 files in `devenv/j4/`, where the reports' guide names four; `fahrenheit.py` and
  `lib.py` are in no current document), and where a run's results are written now.
- ✅ **DC3.6** `CLAUDE.md`: "Where to continue" becomes "the first open row of the board"; the
  README pair's roadmap keeps the releases and links the board; `plan-0.3.md` keeps what each
  item is and no longer where it stands (one sentence at its top says so).
  On this machine only, with the owner's word at that step: `CLAUDE.local.md`'s old path
  `docs/test-reports/unreleased.md` (not done: it waits for that word).

- ✅ **DC3.7** The plans renamed (DC-D2 (b), by DC-D12's scheme). A pull request of its own, opened
  when no other branch is in work: every later change would meet it. What it touches (counted
  2026-12-20 on `dev` 94453fa0): 1,488 mentions of a plan's file name in 255 files — 771 in the
  plans and reviews themselves, 90 in `CLAUDE.md`, the current documents in both languages, and 300
  in code as comments: the plugin (49 in 23 files), the page's sources (129 in 90), the tests (82
  in 60), `devenv/`, `scripts/`, `sim/`, `pyproject.toml`, `.gitignore`, and 10 in `.github/`, 7 of
  them in two workflow files. So: it is done by the main session with one script (`git mv`, then
  each old name replaced by its new one in every tracked file), not by a writer whose guard stops
  at its own folders; the frozen plans and reviews are changed in their links only, under DC-D1's
  exception; the push needs the owner's `workflow` scope for that one push; the built page is
  checked against its sources and built anew only if they differ; the pull request's tests run in
  full. Links from outside the repository to an old name — older pull requests, issues, anything
  posted elsewhere — stop working: GitHub keeps no trace of a file's old name.

  Built 2026-12-21 on `qas` d1597e0e with DC5: 44 files renamed (W39's plan with them), their
  883 mentions replaced in 228 files by one script; in the code only comments and docstrings
  changed, the built page not at all. This plan keeps the old names where it records the
  decisions on them (DC-D2, DC-D12) and in the list below. `.github/workflows/tests.yml` was left
  as it was, at the owner's word of 2026-12-21: no `workflow` scope is given for comments alone.
  Its comments still name six plans by their old file names; they follow with the next change to
  the workflow.

  The names, listed for the owner and approved on 2026-12-20 ("zgoda na plany"): the nine
  release plans keep theirs; the 34 step plans lose the release and gain their subject; the nine
  topic plans get their code in front, and so does W39's plan, written since
  (`plan-deploy-from-github.md` → `plan-w39-deploy-from-github.md`).
  `plan-0.2-g11.md` → `plan-g11-comfort.md`; `plan-0.2-i6.md` → `plan-i6-connection-setup.md`;
  `plan-0.2-i7.md` → `plan-i7-settings-menu.md`; `plan-0.2-i8.md` → `plan-i8-boiler-forms.md`;
  `plan-0.2-i9.md` → `plan-i9-water-data.md`; `plan-0.2-i10.md` → `plan-i10-boiler-page.md`;
  `plan-0.2-i11.md` → `plan-i11-control-switch.md`; `plan-0.2-i12.md` → `plan-i12-vtherm-api.md`;
  `plan-0.2-i13.md` → `plan-i13-literature.md`; `plan-0.2-i14.md` →
  `plan-i14-first-configuration.md`; `plan-0.2-i15.md` → `plan-i15-settings-and-page.md`;
  `plan-0.2-i16.md` → `plan-i16-long-burn.md`; `plan-0.2-i17.md` → `plan-i17-after-j4.md`;
  `plan-0.2-i18.md` → `plan-i18-time-ranges.md`; `plan-0.2-i19.md` → `plan-i19-wrong-input.md`;
  `plan-0.2-i20.md` → `plan-i20-monitor.md`; `plan-0.2-i21.md` → `plan-i21-smartpi-inputs.md`;
  `plan-0.2-i22.md` → `plan-i22-heat-now.md`; `plan-0.2-i23.md` → `plan-i23-activation-delay.md`;
  `plan-0.2-i24.md` → `plan-i24-repair-issues.md`; `plan-0.2-i25.md` →
  `plan-i25-hot-water-setpoint.md`; `plan-0.2-i26.md` → `plan-i26-off-hold.md`; `plan-0.2-i27.md`
  → `plan-i27-overview-chart.md`; `plan-0.2-i28.md` → `plan-i28-mixing-control.md`;
  `plan-0.2-i29.md` → `plan-i29-mixing-views.md`; `plan-0.2-i30.md` → `plan-i30-supply-return.md`;
  `plan-0.2-i31.md` → `plan-i31-before-rc.md`; `plan-0.2.5-experimental.md` →
  `plan-x-experimental.md`; `plan-0.2.5-i23-5.md` → `plan-i23-5-settings-save.md`;
  `plan-0.2.5-w18.md` → `plan-w18-modulation-cap.md`; `plan-0.2.5-w30.md` →
  `plan-w30-curve-axes.md`; `plan-0.2.5-w31.md` → `plan-w31-boiler-now.md`; `plan-0.2.6-w33.md` →
  `plan-w33-outdoor-cutoff.md`; `plan-0.2.6-w36.md` → `plan-w36-release-from-main.md`;
  `plan-ci-stages.md` → `plan-w37-ci-stages.md`; `plan-docs-corrections.md` →
  `plan-dc-docs-corrections.md`; `plan-vtherm-dashboard.md` → `plan-vd-vtherm-dashboard.md`;
  `plan-dashboard-ui.md` → `plan-u-dashboard-ui.md`; `plan-dashboard-boiler-now.md` →
  `plan-b-dashboard-boiler-now.md`; `plan-bench.md` → `plan-b0-bench.md`; `plan-mcp.md` →
  `plan-m-mcp.md`; `plan-device-templates.md` → `plan-t-device-templates.md`;
  `plan-device-templates-2.md` → `plan-t-device-templates-2.md`.

**Checks for DC3.** After DC3.7: no old name is left in any tracked file (a search for each), every
link resolves, the tests and the linters pass as before. Every plan and review file has exactly one
row in its index; every document under `docs/` is in the map; every code family found in the code's
comments has a row on the reference page.

## DC4 — How the documents are built

Needs DC-D4, DC-D9.

- ✅ **DC4.1** The development plan, as DC-D4 says. The moved sections are moved whole, not
  rewritten.
- ✅ **DC4.2** The technical document: section 2 is the tree and a short note per folder; its one
  bullet of about 2,170 words on the page, its commands and the drawing's rules moves into
  section 3 under headings of its own. The tree gains `.github/`, `scripts/release.py` and the
  bootstrap scripts. The modules the document never names (30 of 100, among them
  `core/off_hold.py`, `core/freshness.py`, `core/signals.py`, `core/reload_carry.py` in sections
  1 to 3, `units.py`, `diagnostics.py`, `device_template_loader.py`, `transport/mqtt_reports.py`)
  each get a line in section 3.
- ✅ **DC4.3** The scope, section 7: one sentence and a small table under "Features by stage" that
  says which release holds which stage today (0.3 the boiler's data, 0.4 where the starts come
  from), so the stages and the roadmap can be read together. Nothing else in the scope moves.
- ✅ **DC4.4** The user guide's worst cells and paragraphs, only these: the Overview's cell
  (`:1525`), the Burner's (`:1526`), the two longest paragraphs of section 4. Each becomes a
  short list; no statement is added or dropped.
- ✅ **DC4.5** Pictures in the user guide (the analysis's S9): the pictures the README already
  shows, placed in section 4.12 beside the view each shows. No new picture is made here.

**Checks for DC4.** The critic compares each moved or split text with what it was: nothing lost,
nothing new. Links and twins as before.

## DC5 — The guards

Needs DC-D10. Tests only (`tests/`), written by the test writer from this plan; no code of the
plugin.

- ✅ **DC5.1** `tests/test_docs.py`, without Home Assistant:
  - every internal link and anchor of every tracked Markdown file resolves, anchors with Polish
    letters among them. A broken link in a frozen plan or report is put right there: a link is
    not the plan's content, and the history rule says so from DC3.2 on;
  - which documents are current is read from the map's status column, never guessed from a
    folder: every current document has its Polish twin, with the same headings by count, level
    and number;
  - the map lists every document under `docs/`; the indexes list every plan and review;
  - every entity name and repair title of `translations/en.json` is named in the English guide,
    and of `pl.json` in the Polish one. A name must stand as the guide marks names (in bold, or
    as a table's first cell), not anywhere in a sentence — "Diagnosis" inside "Boiler diagnosis"
    does not count. A title's placeholders (`{circuit}` and the like) match any words. Where
    Polish bends a name, the guide's table of entities and the alarm tables hold it unbent, and
    only those are searched. A short list holds the ones left out on purpose (the comfort
    correction's), each with its reason;
  - no current document says "before the first release" or "not released", nor the Polish for
    each; `CLAUDE.md`, the changelog and history are not searched.
  The device cards are not checked here: `tests/test_device_templates.py` does it already.
- ✅ **DC5.2** Negative tests, as the rule asks: each check is run on a made-up document with the
  fault it looks for — a link to no file, an anchor to no heading, a current document with no
  twin, a twin with a heading missing, a plan not in the index, an entity named only inside
  another name, a repair title with a placeholder, a forbidden sentence in each language — and
  must fail there with a message that names the file and the line.
- ✅ **DC5.3** `CLAUDE.md`, "Tests sized to the change": documents only — this one file. Written
  into the rule as W37.9 leaves it, by the main session.
- ✅ **DC5.4** As DC-D10 is answered: under (a), W37's list `NO_TEST_READS` cut down
  (`scripts/ci_select.py`, the coder's; its tests the test writer's); under (b), the small job,
  with its own step plan and the owner's scope for the workflow's push.
  Built under (a): the list is the pictures alone (`docs/images/.+`) — of a picture the test
  checks only that a link to it finds the file —, so every Markdown document runs the tests.

**Checks for DC5.** The file passes on `qas` after DC1 to DC4; each negative case fails as it
should; `ruff` and `mypy` clean.

## DC6 — Left for later plans

Not built here; each is the owner's to start.

- The scope checked against the code statement by statement, as the guide was — above all its
  table of values in section 7, which the guide names as the reference.
- The test environment, the literature and the changelog checked the same way.
- A pass over the whole user guide for plain language (DC-D9).

## Who builds it

Each part: `sb-docs-writer` writes English and Polish; `sb-docs-critic` challenges them against
the code and each other; the main session checks every finding, runs the checks and opens one
pull request. DC5: `sb-test-writer`, then `sb-code-critic`; a coder only for DC5.4. Every change
to `CLAUDE.md` (DC0.1, DC3.2, DC3.3, DC3.6, DC5.3) is the main session's: the docs writer's
guard does not let it write there.

The parts are cut to a docs writer's size, each its own pull request: DC1 in two (the user guide
with the README pair — DC1.1 to DC1.3, DC1.6 and DC1.7; the technical document and
the small ones — DC1.4, DC1.5); DC3 in three (the indexes, the status lines and the reports — DC3.1
to DC3.3; the reference codes, the reports' guide and `CLAUDE.md` — DC3.4 to DC3.6; the rename,
DC3.7, alone and last). Before any
part, `sb-plan-critic` challenges this plan, at the owner's word.

## Changelog

One item under `[Unreleased]`, **Changed**, written with DC1: the documentation — what the guide
now says that it did not, and that it no longer carries the betas' update notes. No item for the
internal documents.

## J4 impact

None: no code the test bench runs changes. DC5 adds tests that read documents only.
