# Plan DC2 — The documentation's second correction: the scope, the test environment, the literature, the changelog, and the user guide in plainer words

Status: where this item stands is on [the board](../plan.md).

Planned 2026-12-21 at the owner's word on DC6 of
[`plan-dc-docs-corrections.md`](plan-dc-docs-corrections.md) ("all three: yes"). The owner
approves this plan (🔒) before anything is built.

**The code.** `DC2` is the main session's proposal; the owner may give another. It meets the
first plan's part DC2 ("History out of the current documents", steps DC2.1 to DC2.4), so a code
such as `DC2.1` would mean two things. `DR` is used nowhere in the repository (searched
2026-12-21) and would avoid it. This plan writes `DC2` until the owner decides; the board row and
`docs/en/specification/references.md` take the code the owner gives.

Documents only, in English and Polish alike, and a few lines of tests (part E, and part F's
measure if the owner wants it). No code of the plugin changes: nothing in control, nothing written
to a boiler. What the checks found in the code is listed apart, as work items of its own for the
owner to start ("What this plan does not build"). Line numbers are those of `qas` f4e5e100; each
step quotes the words to change, so a writer finds the place again after other edits.

## Start here

1. DC2-D1 to DC2-D5 are decided (the owner, 2026-12-21). The owner confirms DC2-D6 and DC2-D7
   (the changelog) at approval, answers DC2-D8 to DC2-D10, and approves the plan.
2. The steps that wait for no decision may be written at once (each step says what it waits for);
   nothing is tested or sent piece by piece.
3. Parts A to E are one change: one pull request into `qas`, opened when every step of A to E is
   done and the local checks pass once (`CLAUDE.md`, "Local tests": documents only).
4. Part F, as DC2-D9 decides, follows in its own pull requests.
5. The code's matters (below) wait for the owner to start each as its own work item.

## Where this comes from

The checks of 2026-12-21 on `qas` f4e5e100 (`research/2026-12-21-dc6-checks.md`, git-ignored).
How they were made: read-only critics (`sb-docs-critic`), one per part, each told to find the code
behind every statement; first the values (numbers, names, defaults), then, for the scope, a second
pass (Opus) that traced the rules of control through the code paths. Every finding was then
checked by the main session in the files; only those are counted. The planner opened each place
again, in the document and in the code, before writing its step; what the planner found
different is said at the step and under "Findings put right".

**Checked:** the scope whole (values; the rules of control in sections 3, 5 and 7 up to line
1457), the test environment whole, the literature whole, the changelog from `[Unreleased]` to
`[0.2.4]` — some 1,400 statements; the user guide measured for plain language by a script.

**Found:** the scope 26 places (S5-1, S7-1 to S7-5, S11-1, S11-2, P-1 to P-3, R-1 to R-5, M-1,
M-2, V-1 to V-6, W-2 to W-4), nearly all the same in Polish; the test environment 17 (T-1 to
T-11, J-1 to J-6); the literature 7 (L-1 to L-7); the changelog 2 (C-1, C-2); in the code W-1
(serious), M-3, a held mixing drive not traced, and stale comments (L-4). No number that decides
what is written to a boiler was found wrong in a document.

**Not checked** (left for whoever opens these documents next; not steps of this plan):

- the scope's tables after line 1460 were compared by value only, not traced a second time; about
  100 of their rows are pinned by `tests/test_defaults.py` and `tests/test_fixed_values.py`;
- the scope's sections 9 to 12 against the workflows (`release.yml`, `scripts/release.py`, the
  pins of decision 14 against `tests.yml`), and its decisions' grace and alarm times one by one;
- the scope's statements about VT's issues and other plugins' dates (a network read);
- the scope's section 4 table (the wizard's order, the F/M/G answers, the ESPHome tick);
- whether exception 3's grace covers VT's helper too (a helper neither on nor off stops heating at
  once; the grace is the zones'); whether an answer-H step aside on the entity and gateway paths
  is "each part written once"; the write-rate guard's 5 s against a step that runs early; whether
  a save always stores a mixing circuit's slope; the grace at a VT reload against "drops out at
  once"; the restore's "options equal" across a settings save;
- the Polish twins were opened at the places found, and sampled elsewhere;
- the changelog's sections of 0.2.3 and its betas (history of versions long replaced);
- the test environment's sections 1 and 6 where they describe the owner's machine.

## Facts

Verified on `qas` f4e5e100 by the planner, file:line, unless marked.

1. **The learned hold of VT's "off"** (`core/off_hold.py`): band 0–180 s (`NO_HOLD_S`,
   `MAX_HOLD_S`, l.50-59), at most 30 s a day (`DAY_STEP_S`, l.73), from the default 120 s; the
   share 1 in 3 (`RETURNS_SHARE`, l.68: "the owner's decision of 2026-12-09, replacing the plan's
   10 %"); kept across restarts (`to_stored`, l.117; `control.py:1560`, `:1687`). Shown: Control
   state's attributes, the diagnostics (`diagnostics.py:129`), the journal (`journal.py:334`), the
   AI tool (`llm.py:1566-1571`). No reset: the buttons are the comfort correction's and the
   measured building values' only (`button.py:55-87`), the services are `set_control` and
   `heat_hot_water_now` (`services.yaml`). No switch, no freeze. A sample needs the flame known
   burning (`core/off_hold.py:250-251`), so without a flame signal the hold stays at 120 s.
2. **The holds by time** (`core/controller.py:1251-1293`): `_flows` takes a flame not known as
   burning, so both holds run by time; this was planned so (I26.1: "the flame not known — no
   signal picked, unavailable, stale past its age limit: the holds work by time, as before",
   `plan-i26-off-hold.md`). On the relay path flame and flow never gate the link
   (`control.py:4188-4201`), and `follow_vt` serves both paths (`core/controller.py:834`).
3. **A circuit run by other automation** (`core/controller.py:1323-1357`, `_want_heat`): it heats
   whatever VT says, VT's decision unknown and the cut-off included (`Reason.CIRCUIT_ASKS`; I8,
   decision F3: "it may feed a tank").
4. **Relay restarts with a trace** (`core/relay.py:436-437`, `:665-674`): a change with a trace of
   an outage is a lost command, sent again, and not added to the restarts that lead to the step
   aside; the module's note (l.97-99) calls this "this module's reading of N, to confirm at K4".
   The reading was put on the K4 list (`plan-0.2.2-details.md:829`, `:1077`;
   `reviews/review-2026-10-04.md:1473`). No decision on it alone was found. K4 closed on
   2026-12-08 with "every provisional decision and value stays as built"
   (`history-to-0.2.7.md:117-120`).
5. **The circuit-maximum alarm during hot water** (`core/alarms.py:1071-1116`, `settle`
   l.111-128): not judged while hot water with priority runs; `settle` keeps the last state with
   `since=None`, so after the hot water the wait starts again from zero.
6. **"Gives no heat"** (`core/boiler_call.py:83-92`, `:145-160`): five reasons — `vt_not_calling`,
   `hot_water`, `boiler_fault`, `outdoor_cutoff` (W33), `handed_back` — and off while no room
   calls (`rooms_calling is False`, l.154-155).
7. **The claims cleared** (`core/controller.py:1047-1051`): the boiler's fault, "Stopped" and the
   outdoor cut-off holding.
8. **The settings save without a hand-back** (`control_config.py:1069-1103`,
   `lapses_by_itself`): a gateway (either OTGW path) only with its setpoint written as expiring,
   its release as the hand-back, and stand-alone with nothing on the terminals or with an
   OpenTherm thermostat; an entity only with an expiring setpoint, the timeout hand-back, no
   heating switch or an expiring one, and a timeout of 1 min stored (or, with nothing stored, a
   device file that declares 60 s). Never a held or unknown setpoint, a value or switch
   hand-back, or a relay.
9. **The owed hand-back's repair issue** (`control.py:5452-5476`): up at once for a unit without
   the control entities, or where the options that took the boiler could not be read; with them,
   once the hand-back has failed; for good when the entry unloads owing it; within a minute of a
   start (`_in_start_grace`, l.5426) the issue the last stop left stays as it was.
10. **Blind repeats** (`core/relay.py:756-760`, `:768-770`): only a relay that reports no state
    gets its command, on or off, every repeat interval, and is shown "controlled without
    confirmation" (`control.py:5720-5721`); one that reports and may have a timer has "on"
    renewed, "off" never repeated.
11. **The lost link's recovery** (`core/controller.py:236-244`): 60 s of good checks; 10 min
    (`OUTAGE_BACK_REPEAT_S`) where the loss began within 1 h (`OUTAGE_REPEAT_S`) of the one
    before (I13.2). The user guide says so (`user-guide.md:2342-2344`).
12. **The ramp skipped** (`core/controller.py:1778-1792`, `_ramp`): with no setpoint before (the
    first of a session), an installation cap below the last setpoint, or no ramp set.
13. **A room in "auto"** (`core/demand.py:35-41`): its action where known, else its valve or duty.
14. **EMS-ESP's "off" ignored from the start** (`core/loop.py:270-278`): latched and handed back,
    as the heating switch's.
15. **A fall-back judged at once** (`core/guards.py:586-589`): a fall-back to the value from before
    the plugin goes to its own rows at its first step; **a hand-back's retries** (`core/hand_back.py:59-60`):
    2 checks, 3 with hot water not known.
16. **The rows of P-105 and X7 describe what went at I12.8.** P-105 is listed among the "codes
    whose subject is gone" (`references.md:150`); X7's setup-error issue was about VT's own central
    entry stuck in setup error with its central boiler on (`plan-0.2.2.md:529`), a case of the
    blocker "VT central boiler active", gone since VT's central boiler is required (I12.8). No
    10-minute timer on VT's entry is in the code (searched: `feature_manager.py:246-250` follows
    only `SETUP_IN_PROGRESS` and `LOADED`). The zones' grace is `GRACE_S` (`core/zone_watch.py:41`),
    already its own row (`scope.md:1661`).
17. **The outdoor temperature's hold** is 1 h (`core/curve.py:226-233`); the lowest water's default
    follows the technology (`core/limits.py:64-100`).
18. **The bench** (`devenv/j4/setup_instance.py`): roles `gateway`, `starts`, `relay`, `entity`,
    `standalone` (l.71), and the argument `mqtt` (l.74, l.636-642: Home Assistant's MQTT entry on
    the bench's broker); SmartPI in the bedroom only for `gateway` (l.606-613); no simulated gateway
    for `relay` (l.617); VT's safety delay in the central configuration (l.266); the signals with
    three fault signals (l.87-102); the gateway roles' read-backs (l.103-106); the entity role's
    `ch_setpoint` (l.577); the form asks connection, heat source, type and technology (l.355-374).
    The base curve: slope 0.97, shift 1.3, lowest water 20 °C (`devenv/j4/options.py:87-93`),
    saved on the Boiler page. The deploy sends `devenv/config/<NAME>.yaml` by `--config NAME`,
    `compose.yaml`, `compose.vendored.yaml` and `j4_faults` (`scripts/deploy_test.sh:37`,
    `:384-386`); `j4_faults` is declared in all five configurations but `starts.yaml`.
    `vtherm_api` is pinned at 0.14.1 (`pyproject.toml:11`). Nothing in the deploy or the compose
    files puts the VTherm Dashboard on an instance; DB1 reads NOT RUN without its entry
    (`devenv/j4/vt_dashboard.py:12-13`).
19. **The runner** reads the hold in force through `Run.vt_off_hold` (`devenv/j4/run.py:127`) in
    `delay_start` (`vt_boiler.py:226`, used by V3 and R18, `paths.py:704`), `delay_hold` (V6), V7,
    V8 (l.844), V9 (l.932), V10, E5 (`run.py:2244`), E7 (`run.py:2865`); and reaches the test
    machine by SSH (`devenv/j4/lib.py:108-126`). I1 changes the hot-water priority beside "Control
    on" (`run.py:2939-2952`). Q6 is not run while `CORRECTION_OFFERED` is false
    (`devenv/j4/options.py:50`).
20. **The literature's places**: the cut-off is on by default at 20 °C
    (`core/outdoor_cutoff.py:55-57`); the comfort correction is not offered
    (`control_config.py:179`); the condensing lines are 55 / 51 / 47 °C (`core/metrics.py:47-49`);
    the code cites Manfren et al. 2026 (`core/building.py:160`) and EN 15502-1 (`config.py:188`),
    neither in `literature.md`; the ramp's 1.27 is the case "−5 °C, correction on, daily swing,
    with I12.23's 30-s hold" of `tests/sim/test_control_loop.py:627-634`, and the 1.46 was measured
    with the ramp upward only (commit fc9c1459, 2026-11-30), then taken out of the test by
    28c28c20; both before I17.1's 2-min hold, since which that case gives 0.0 to 0.05.
21. **The heat-now return** (`heat_now_return.py`, `core/heat_now_return.py`): three commits of
    2026-12-21 (b8ab9126, a49a6f48, a5677d09) — the one write back only at the named write step
    with the entity there; "done" and "left" known only as the steps themselves; at a removal, a
    step not known raises the issue that names the value. The built-in "heat now" was removed in
    0.2.3-beta.7 (`CHANGELOG.md:773`).

**Assumed (not verified):** the full reference of Manfren et al. 2026 (not in the repository;
assumed in I13.4's notes in the main checkout's `research/`, not read here); the title of EN
15502-1 ("Gas-fired heating boilers — Part 1: General requirements and tests", from memory); how
the dashboard reaches the test instances (J-6: assumed put there by hand, outside the deploy); the
guide's measure (the main session's `.tmp/plain_measure.py`, read, not run, by the planner).

## Findings put right

- **S7-4 and S7-5** are not "wrong place": both rows describe what went at I12.8 (fact 16). They
  go; the grace stays in its row at line 1661.
- **L-7**: the 1.27 stands in the same context, not another; it is the 1.46 that the test file
  no longer holds (fact 20).
- **Other places of the same faults**, found by the planner: S5-1 also in
  `docs/en/technical/technical.md:97-100` (four reasons), and its Polish twin; S7-2 also in the
  scope's resume table (`scope.md:1451`: "once the data has been fresh for 60 s"); L-4 also in the
  scope's row at line 1645 (and Polish 1740): "I13.8's sources: 20–70 h, Kull et al. 2017".
- **J-6** is said the same in the runner's own docstring (`devenv/j4/vt_dashboard.py:4`,
  `:12-13`): a code comment, listed with the others below.
- **The two values' tests overclaim**: `tests/test_defaults.py:7-8` and
  `tests/test_fixed_values.py:4-5` say a value changed "in the table without the code fails
  here", but neither reads the scope (each pins the code against its own expected values). That
  is why S7-3 went unnoticed. DC2.15 puts the words right.

## The owner's decisions 🔒

DC2-D1 to DC2-D5 asked which side moves where the scope and the code differ: (a) the document says
what the code does; (b) the code is brought to the document, as a work item of its own. The owner
decided all five on 2026-12-21, relayed by the main session: "we update the descriptions to the
state of the code". So their steps are documents only, and no code work item comes from them. The
options stay below, short, for the record. DC2-D6 to DC2-D10 wait for the owner.

**DC2-D1 ✅ — The learned hold of VT's "off" against principle 13 (P-1).** Principle 13
(`scope.md:154-171`) says every value the plugin learns follows rules (1) to (7), and "the only
options are whether a learning feature runs (off / suggest / apply)"; the user levels' table says
"Learning | none under control in this version" (`scope.md:204`). The hold (fact 1) keeps (1) and
(2) only: no "moves only while every other criterion holds" (3), no freeze (5), no word at the
band's edge (6), no reset (7), no switch.

**Decided: (a)** (the owner, 2026-12-21). Principle 13 names the hold as a learned value with its
own, narrower rules: a band of 0–180 s, from the default 120 s; at most 30 s a day; worked out
anew each day from the last 7 days; shown with its source in Control state; no reset, no switch.
The table's row "Learning" follows: control uses this one learned value. *In a house:* the hold
runs as today, between 0 s (more starts) and 180 s (burning up to 3 min after the rooms stop),
and no one can reset it.

- (a) The scope says what is built.
- (b) The code is brought under the principle (a reset, perhaps a switch and a freeze).

**DC2-D2 ✅ — "The holds never light the burner" on a relay without a flame signal (P-2).**
Principle 12 (`scope.md:116`: "both holds only while the burner burns, so they never light it")
and §7 (`scope.md:897`: "A hold only lets a running burn go on"). With the flame not known the
holds run by time (fact 2) — I26.1 planned it so. On the water path an unknown flame stops every
write, so nothing follows; on the relay path the relay stays on for the hold after VT's "off"
(120 s, and always 120 s, as no sample can be told without the flame) and through VT's delay +
30 s.

**Decided: (a)** (the owner, 2026-12-21). The principle says: where the flame is known, the holds
run only while the burner burns; where it is not known — a relay boiler without a flame signal —
they run by time, so a boiler that had stopped on its own thermostat may light again within the
hold. Line 897 says the same. *In a house:* a relay boiler without a flame signal keeps the relay
on up to 2 min after VT's "off": fewer starts at VT's cycle boundaries, a little more gas.

- (a) The principle names the case.
- (b) No hold on the relay path while the flame is not known.

**DC2-D3 ✅ — A circuit run by other automation heats whatever VT decides (P-3, V-2).** Principle
12 (`scope.md:110-111`: "heating goes on and off as VT decides"; exception 3, l.126-127: "No
heating when every zone is unknown, or VT's decision is unknown") and §7 (`scope.md:968-977`:
"Without a working thermostat the plugin does not heat"). Fact 3.

**Decided: (a)** (the owner, 2026-12-21). I8's decision F3 stands: principle 12 lists such a
circuit as a stated exception, with its reason (it may feed a tank), and §7's paragraph says it
still heats while it asks. *In a house:* as today: a tank or another circuit that asks gets heat,
also when every room is unknown.

- (a) Principle 12 and §7 name the exception.
- (b) F3 reconsidered.

**DC2-D4 ✅ — Relay restarts after an outage never lead to stepping aside (R-1).** §5
(`scope.md:406-409`): a relay found in another state after a power or link loss "is sent the
command again (a restart); 3 such restarts within 24 h raise an information warning, and a fourth
within 24 h counts as another controller." §7's rows R2 and R2a (`scope.md:1430-1431`) and the
code (fact 4) count only restarts without a trace toward the fourth.

**What K4 and the reviews said on the code's note "to confirm at K4".** The reading ("only
restarts without a trace count toward N's fourth") was put on the K4 list in the details of plan
0.2.2 (`plan-0.2.2-details.md:829`, `:1077`, `:3382`) and named again by the review of
2026-10-04 (`reviews/review-2026-10-04.md:1473`: "a reading for K4"). No decision on it alone was
found in the plans, the reviews or the history. K4 closed on 2026-12-08 with "every provisional
decision and value stays as built" (`history-to-0.2.7.md:117-120`): the reading stands by that
closure, and the code's note is stale (the stale comments, below).

**Decided: (a)** (the owner, 2026-12-21). §5 follows the code and row R2: after a power or link
loss with a trace, the command again, a warning ("commands lost") at 3 within 24 h, and no
stepping aside; only a restart without a trace (R2a) counts toward the fourth. *In a house:* a
relay that keeps dropping off its network and coming back off is switched on again each time,
with a warning; heat goes on.

- (a) §5 follows R2 and the code.
- (b) The code counts restarts with a trace too.

**DC2-D5 ✅ — The circuit-maximum alarm's wait after hot water (V-5).** `scope.md:1086-1088`: the
alarm "does not count the time hot water with priority runs" (the user's decision, 2026-10-12).
The code starts the wait again from zero after it (fact 5): nine minutes too hot, two of hot
water, too hot again — the scope reads as one more minute, the code waits ten. The alarm is
information only, and the circuit's maximum still caps the setpoint.

**Decided: (a)** (the owner, 2026-12-21). The scope says the wait starts anew after a hot-water
run. *In a house:* with frequent short hot-water draws, a circuit that stays too hot is reported
late, or not at all; the setpoint stays capped at the circuit's maximum.

- (a) The scope says what the code does.
- (b) The wait pauses during hot water (a code item).

DC2-D6 and DC2-D7, the changelog, the owner confirms at approval; the main session recommends as
below.

**DC2-D6 — 0.2.7's missing Diagnostics section (C-1).** `[0.2.7]` (`CHANGELOG.md:23-51`) has no
**Diagnostics**, though the outdoor cut-off brought the attribute `outdoor_cutoff` of Control state
(with `outdoor_cutoff_since`, `outdoor_cutoff_threshold`, `outdoor_cutoff_band`), the binary sensor
**Outdoor cut-off**, the journal's entries and the reason `outdoor_cutoff`; the guide has them all.
Also small: its item says "acknowledge the notice in Repairs" without "where control is set up".

- (a) *Recommended.* Left as published: a released section is history, and the guide tells all of
  it. *In a house:* nothing.
- (b) The section is added to the file, and the owner edits the release's notes on GitHub himself
  (`gh release edit v0.2.7 … --notes-file …`), so the two stay the same.

**DC2-D7 — The heat-now return's three fixes since 0.2.7 (C-2).** Fact 21: defensive paths that
only a store left by a beta with the built-in "heat now" can reach. `[Unreleased]` has no item.

- (a) *Recommended.* One item under **Fixed**, in the owner's format, written in part D:

  > - **A hot-water setpoint left raised by the old "heat now"**: where a store from a beta with
  >   the built-in "heat now" still owes a raised hot-water setpoint, the plugin writes it back
  >   only when that store says so and your hot-water entity is there. In any other case it
  >   writes nothing, and at the entry's removal a repair issue names the value to set back by
  >   hand. Before, a damaged store could drop what was owed, or a removal could leave the
  >   setpoint raised without a word. Only installations that ran such a beta can meet it.

- (b) No item: nothing a user of a released version meets.

**DC2-D8 — The scope's section 11, "Open decisions" (S11-1, S11-2).** Its list (`scope.md:1915`
on) holds decisions, some later changed with a note ("removed at I12.10"), some with none:
decision 9's "holds 3 h" (now 1 h, fact 17), decision 2's "default 20 °C" (now by technology).
Candidates the writer checks too, not confirmed: decision 7 (decision 4 of 0.2.3 added "heating
on" ignored), decision 11 and answer K ("at K4": K4 kept the blocks), decision 14 (the pins, which
`CLAUDE.md` keeps; a copy here drifts), decision 16.

- (a) *Recommended.* Each superseded decision keeps its words and gains a note "(changed on
  `<date>`: `<what holds now>`, §`<n>`)", as items 4 and 5 already have; the whole list checked
  item by item. The decisions' history stays where the rules are. *In a house:* nothing.
- (b) The list is cut to what is still open; the decided items move, unchanged, to
  `development/history-to-0.2.7.md`. The scope is shorter, but the "why" of many rules leaves the
  reference document.

**DC2-D9 — The plain-language pass over the user guide (the first plan's DC-D9).** The measure
(main session, `.tmp/plain_measure.py`: blocks are paragraphs, list items and table cells; code
left out): English 43,943 words, 2,419 sentences (median 15 words), 355 over 30 words, 149 over
40, 30 over 60; 39 blocks over 150 words, 4 over 300. Section 4, "How it works", is half the
guide (22,209 words) and holds 208 of the 355 and 32 of the 39; section 7 next (6,759 words, 47
and 4). Polish: 38,422 words, 234 sentences over 30, 24 blocks over 150.

*How far:*

- (a) The whole guide, both languages: about 44,000 English words, about 16 steps, 4 or 5 pull
  requests.
- (b) *Recommended.* The worst first: section 4, then section 7 — about 29,000 English words, 11
  steps (part F), 2 pull requests. The other sections are already near the rule; they wait for
  a later look.
- (c) Only the outliers across the guide: the 39 blocks over 150 words and the 30 sentences over
  60 — 2 or 3 steps, 1 pull request.

*The measure and its guard:*

- (i) *Recommended.* In the sections passed: no sentence over 40 words, no block over 150 words,
  the median sentence no longer than before. `tests/test_docs.py` gains a ceiling per guide (English
  and Polish): the counts of sentences over 40 words and of blocks over 150 words, by the rules
  above, may not rise; each pass's pull request lowers them to what it reached. Built by
  `sb-test-writer` from this plan (DC2.16), with negative tests.
- (ii) The measure without a test: the docs critic measures each step.

*The Polish text:*

- (α) *Recommended.* Rewritten in the same step, from the new English, statement by statement,
  with its own measure: the twin rule asks both in the same pull request.
- (β) Translated anew after the English pass is finished.

*What must not change in any pass:* no statement, number, name, condition, default, link or
anchor; the headings' words (the README pair links thirteen sections, the forms link section 12:
`tests/test_settings_texts.py:85-93`); the names as the guide marks them (bold, or a table's first
cell: `tests/test_docs.py`, the guide names check); code blocks and YAML examples byte for byte
(`tests/integration/test_guide_hot_water.py` runs the hot-water example). A long sentence becomes
two or three, a long paragraph a short list. The docs critic compares before and after statement
by statement and lists every statement lost, added or changed.

**DC2-D10 — Guards for what the checks found unguarded.**

- (a) *Recommended* (cheap). `tests/test_fixed_values.py` pins the constants behind the rows this
  plan touches that no test pins yet: `RETURNS_SHARE` 1/3, `GRACE_S` and `NO_ZONE_ISSUE_S` 600 s,
  `OUTAGE_REPEAT_S` 3,600 s and `OUTAGE_BACK_REPEAT_S` 600 s, `RELAY_UNREACHABLE_S` 300 s,
  `FOREIGN_CHECKS` 2 and `FOREIGN_CHECKS_DHW_UNKNOWN` 3, `UNKNOWN_HOLD_S` 3,600 s, `RESTARTS_ANSWERED` 3
  (those already pinned are left; the test writer checks). A line each. It catches a change in the
  code, not in the text; the two tests' docstrings then say so (DC2.15).
- (b) As (a), and a test that reads §7's tables and finds each pinned value in its row's text:
  catches a change in the text too, but needs a hand-made link from about 150 rows to their
  words, and breaks on every rewording. Not now.
- (c) A test that every J4 scenario code the test environment names exists in the runner: the
  codes stand in prose among other codes (T-n, I13.2), so it would need its own marking. Not now.
- (d) No new guard.

## Part A — The scope (`docs/en/specification/scope.md`, `docs/pl/specification/scope.md`)

Each step: English and Polish alike; the Polish line where known. Check for each: the docs critic
reads every changed sentence against the code named, and the twin against the English.

**DC2.1 — Principles and user levels (P-1, P-2, P-3).** At once (DC2-D1 to D3 decided).

- P-1: principle 13 (`:154-171`, "every value the plugin adapts or learns by itself … follows
  fixed rules") gains the hold of VT's "off" as a learned value with its own, narrower rules, as
  DC2-D1 says (fact 1): 0–180 s from the default 120 s, at most 30 s a day, worked out anew each
  day from the last 7 days, shown with its source in Control state (`vt_off_hold_s`,
  `vt_off_hold_source`), no reset, no switch. The table row "Learning | none under control in
  this version" (`:204`) says control uses this one learned value.
- P-2: principle 12, "both holds only while the burner burns, so they never light it (I26.1)"
  (`:116`): where the flame is known, only while the burner burns; where it is not known (a relay
  boiler without a flame signal), by time (fact 2). §7's "A hold only lets a running burn go on"
  (`:897`) the same.
- P-3: principle 12's exceptions (`:121-142`) gain a seventh: a circuit run by other automation
  that asks heats whatever VT decides, VT's decision unknown included, as it may feed a tank (I8,
  decision F3; fact 3). Exception 3 points to it; exception 6's "a circuit run by other automation
  are not touched" stays.

**DC2.2 — §5, the relay and the hand-back (R-1 to R-5).** At once.

- R-1: "a relay found in another state after a power or link loss, or back in its declared
  power-cut state, is sent the command again (a restart); 3 such restarts within 24 h raise an
  information warning, and a fourth within 24 h counts as another controller" (`:406-409`; Polish
  426-429): as row R2 and the code (DC2-D4, fact 4) — after a loss with a trace, the command again
  and "commands lost" at 3 within 24 h, never a step aside; a relay back in its declared power-cut
  state without a trace (R2a) is the restart that counts, the fourth within 24 h another
  controller.
- R-2: "a relay that reports no state, or may have a switch-off timer, gets blind repeats every
  repeat interval and is shown as "controlled without confirmation"" (`:380-381`): blind repeats
  and that mark for a relay that reports no state only; one that may have a timer has "on" renewed
  and "off" never repeated (fact 10).
- R-3: "an OpenTherm Gateway, EMS-ESP, or a picked entity declared as expiring after one minute"
  (`:305-308`, and the same sentence in §7, `:1283-1286`): the conditions of fact 8.
- R-4: "its repair issue is offered while it is owed" (`:349-350`): when it comes up (fact 9).
- R-5, Polish only: `docs/pl/specification/scope.md:386-387` reads as the alarm "przekaźnik
  nieosiągalny" at once and the repair after 5 min; both come after 5 min (`core/relay.py:117`,
  `:378`). The English (`:373-374`) is made as clear: "after 5 min, the alarm … and a repair issue".

**DC2.3 — §5, circuits and "Gives no heat" (M-1, M-2, S5-1).** At once.

- M-1: ""Stopped", the boiler's own fault, control switched off and a hand-back clear the claims"
  (`:494-495`; Polish 521-522): the outdoor cut-off holding too (fact 7).
- S5-1 and M-2, one sentence: "**Gives no heat**, is on while the boiler gives the rooms no heat —
  VT's central boiler not calling, hot water with priority, a boiler fault, or the plugin unable
  to vouch for heat …" (`:644-648`; Polish 676): on while a room calls and the boiler gives none;
  off while no room calls, whatever the boiler does; the fifth reason, the outdoor cut-off holding
  while VT calls (fact 6). The user guide's wording (`user-guide.md:1324-1327`) is the model.

**DC2.4 — §7, the first part (S7-1, V-1 to V-6).** At once.

- S7-1: the stage table's Monitor row, "the flame on for 3 h with the rooms not rising" (`:768`):
  "(6 h for an underfloor room)", as the row at `:1645` says.
- V-1: "**VT's activation delay is VT's own** (I12.8): … the plugin holds and times nothing"
  (`:1023-1024`; Polish 1069-1070): since I23 heating stays on through VT's wait for VT's delay +
  30 s at most, reason `activation_delay_held` (`core/controller.py:1283`, `:1308-1315`), as
  `:912-927` already say; the sentence points there.
- V-2: "Without a working thermostat the plugin does not heat" (`:976`): but a circuit run by
  other automation that asks still heats, as principle 12's seventh exception says (DC2-D3).
- V-3: "on a relay the limits judge the monitor only" (`:746`): control on a relay also reads the
  flame for the holds and the outdoor temperature for the cut-off by their age limits
  (`control.py:4223`, `:4265`).
- V-4: "The ramp is skipped only for installation limits" (`:1028-1029`): also for the first
  setpoint of a session and where no ramp is set (fact 12).
- V-5: "it does not count the time hot water with priority runs" (`:1086-1087`): the alarm is not
  judged while hot water with priority runs, and its wait starts anew after it (DC2-D5, fact 5).
- V-6: "A room in "auto" or heat_cool calls only while its action says so" (`:945-946`): with its
  action not known, by its valve or duty (fact 13).

**DC2.5 — §7, the middle (S7-2, W-2 to W-4).** At once.

- S7-2: "It resumes once the link has been fresh for 60 s without a break (provisional)"
  (`:1219-1220`; Polish 1283), and the resume table's "on its own, once the data has been fresh
  for 60 s" (`:1451`): and after 10 min where the loss began within 1 h of the one before (fact
  11), as row `:1632` says.
- W-2: "no block, no latch" (`:1345-1348`) and row `:1414` "Refused from the start": the heating
  switch's "off" or "on", and "off" written as the setpoint itself (EMS-ESP's 0), are latched and
  handed back (fact 14).
- W-3: row `:1417` "A difference in one step only | … | not judged until it holds 2 steps": but a
  fall-back to the value from before the plugin, judged at its first step by the rows above (fact
  15).
- W-4: row `:1419` "its value held for 2 retries": 3 where hot water is not known (fact 15).

**DC2.6 — §7's tables (S7-3, S7-4, S7-5, and Kull).** At once.

- S7-3: row `:1634`, its "why" cell, "20 samples, 7 days, 180 s, 10 %, 30 s, …": the 10 % goes;
  1 in 3 is the owner's decision of 2026-12-09, not the plugin's choice (fact 1).
- S7-4 and S7-5: rows `:1695` "The P-105 grace 600 s | `control.py` (X3)" and `:1699` "VT's
  setup-error issue after 10 min | `control.py` (X7)" go (fact 16); the grace stays at `:1661`.
- L-4's place in the scope: row `:1645` (Polish 1740), "I13.8's sources: 20–70 h, Kull et al.
  2017": Kull et al. 2017 gives 1.9 to 94 h (`literature.md:41-46`).

**DC2.7 — §11 (S11-1, S11-2, and the list).** Waits for DC2-D8. Decision 2 (`:2025`, "default 20
°C"; Polish 2130) and decision 9 (`:2037`, "holds 3 h"; Polish 2142), with fact 17; then every
item of the list, as DC2-D8 says, each change against the plan or the code that changed it.

**DC2.8 — The technical document's "Gives no heat" (S5-1's other place).** At once.
`docs/en/technical/technical.md:97-100`, "with its reason — VT's central boiler not calling, hot
water, a boiler fault, or the plugin unable to vouch for heat", and its Polish twin: the fifth
reason, `outdoor_cutoff` (fact 6).

## Part B — The test environment (`docs/en/testing/test-environment.md`, Polish twin)

The document describes J4 and must match `devenv/j4/` and `scripts/deploy_test.sh` as they are.
Check: the docs critic reads each changed statement against the file named.

**DC2.9 — Sections 1 and 3 (T-1, T-10, T-11).** At once.

- T-1: "Home Assistant installs the newest `vtherm_api` at its first start, not the 0.5.0 the tests
  pin" (`:109`): not necessarily the one the tests pin (`pyproject.toml`); no version number, so
  the sentence cannot drift again.
- T-10: "`scripts/deploy_test.sh` sends the plugin, the simulator …, `configuration.yaml` and …
  the vendored VT and SmartPI" (`:240`): also `compose.yaml`, `compose.vendored.yaml`, the
  configuration named by `--config`, and the test-only `j4_faults` (fact 18).
- T-11: "and last the record in one line" (`:188`): a dry run prints the files after it.

**DC2.10 — Section 4, "The test installation", rewritten from the script (T-2 to T-9).** At once.
The section is rewritten from `devenv/j4/setup_instance.py` and `devenv/j4/options.py` (fact 18),
its heading and its subsections' order kept:

- T-8: the roles "(gateway, starts, relay, entity or standalone)" (`:262`) gain the argument
  `mqtt`; "it makes what is missing of items 1 to 5" — the relay role gets no simulated gateway.
- T-4: "In each zone's advanced settings, its own safety delay of 1440 min" (`:278-280`): in VT's
  central configuration, which the zones follow (item 1).
- T-5: "Use SmartPI in the bedroom" (`:277-278`): on the gateway role only; the others run TPI in
  every zone.
- T-7: the signals' list (`:286-293`) gains the three fault signals and the hot-water settings.
- T-6: item 3's `sensor.boiler_sim_ch_setpoint` and item 5's
  `sensor.otgw_sim_boiler_control_setpoint` (`:289-304`): which role gets which.
- T-9: "Boiler: class "Flow setpoint"" (`:294`): the form asks the connection, the heat source,
  the boiler's type and its technology.
- T-2: "**Heating curve** — design flow 55 °C" (`:306`): slope 0.97, shift 1.3, lowest water 20
  °C, saved on the Boiler page.
- T-3: "Other write paths: set `write_type: held` … in `configuration.yaml`" and "uncomment the
  relay block in `configuration.yaml` …, redeploy" (`:335-345`): each role has its configuration
  file in `devenv/config/`, sent with `--config NAME`; the deploy sends only `qas`'s files, so a
  local edit reaches no instance — a change goes through a pull request into `qas` (section 3).

**DC2.11 — Section 5, "What runs at J4" (J-1 to J-6).** At once, but J-6 as said.

- J-1: "I1 ticks "Control on" together with another change in "Control mode"" (`:559-560`): with
  the hot-water priority, an item of "Hot water" (fact 19).
- J-2: Q6 (`:544-554`): not run while the comfort correction is not offered, as E4, Q1 and Q5
  already say at `:325-326`.
- J-3: "`j4_faults` (on instance 1, by `configuration.yaml`)" (`:441`): declared in every
  configuration but `starts.yaml`.
- J-4: the scenarios that read the hold (`:712-714`): also R18, V8 and V9 (fact 19); the writer
  lists them from `devenv/j4/` (`vt_off_hold()`, `delay_start(`, `delay_hold(`).
- J-5: "The only addresses contacted are the instances' `TEST_HA_URL` and `TEST_HA_URL_N`"
  (`:583-584`): and the test machine by SSH (the deploy's record, X1, the Z scenarios).
- J-6: "The bench deploys the dashboard with its entry on every instance" (`:609-610`): the
  deploy sends no dashboard; DB1 needs its entry on the instance and reads NOT RUN without it.
  How the dashboard is put there is the owner's to state; the main session asks before the step
  is written, and writes nothing it cannot verify.

## Part C — The literature (`docs/en/specification/literature.md`, Polish twin)

**DC2.12 — L-1, L-2, L-3, L-5, L-6, L-7.** At once.

- L-1: "so no single default fits all; the plugin shows what the monitor measured and never sets
  the threshold itself" (`:638-639`): true of the building's own heating limit, which is shown and
  never applied; the cut-off itself is on by default at 20 °C (the owner's decision of 2026-12-18,
  fact 20).
- L-2: the entries that say what "the comfort correction" takes (`:12-30`) and line 60's "the
  comfort correction on": one note at the section's top that the correction is not offered in
  this version, as the scope has it; the entries stay.
- L-3: "Learning held only while the controller asks for an input it does not get: "Gives no
  heat"" (`:374-375`): the plugin publishes the signal; the user picks it in SmartPI, which holds
  its own learning.
- L-5: Manfren et al. 2026 (cited at `core/building.py:160`) and EN 15502-1 (`config.py:188`, the
  datasheet's 80/60 °C test water) get their entries. The main session gives the writer each full
  reference from the notes of I13.4 (`research/`); where none can be found, the entry is not
  written and the code's citation goes to the stale comments' item.
- L-6: Arena's dew points, "54.4 / 51.7 / 46.1 °C … the condensing lines" (`:292-294`): the
  plugin's 55 / 51 / 47 °C (`core/metrics.py:47-49`), rounded from them.
- L-7: "(1.27 times the boiler's own starts with the ramp both ways against 1.46 upward only, the
  comfort correction on, a daily swing at −5 °C; `tests/sim/test_control_loop.py`)" (`:57-60`):
  measured on 2026-11-30 with the 30-s hold on VT's "off", before I17.1 (as the scope's row
  `:1548` says), the 1.46 by commit fc9c1459 with the ramp upward only (fact 20).

## Part D — The changelog (`CHANGELOG.md`)

**DC2.13 — C-1 and C-2.** Waits for DC2-D6 and DC2-D7. C-2's item under `[Unreleased]`,
**Fixed**, as DC2-D7 (a) gives it, checked against the three commits. C-1 as DC2-D6 says. Check:
`tests/test_release.py` and `tests/test_docs.py`.

## Part E — Guards (as DC2-D10 decides)

- **DC2.14** (`sb-test-writer`): under (a), the rows added to `tests/test_fixed_values.py`, each
  naming its scope row; a value changed in the code fails.
- **DC2.15** (the main session: a small fix of tests alone): the docstrings of
  `tests/test_defaults.py:7-8` and `tests/test_fixed_values.py:4-5` say what the tests catch — a
  value changed in the code — and drop "the user reviews the provisional ones at K4".

## Part F — The user guide in plainer words (as DC2-D9 decides)

Under (b), one step per group, English and Polish (`docs/<language>/user-guide/user-guide.md`);
the English words in brackets. The docs critic compares before and after, statement by statement,
and measures each group.

| Step | Sections | Pull request |
|---|---|---|
| DC2.17 | 4.1 Monitoring and the boiler diagnosis (2,658) | F1 |
| DC2.18 | 4.2 Control is opt-in, 4.3 When heating goes on and off (about 2,600) | F1 |
| DC2.19 | 4.4 The water temperature (2,299) | F1 |
| DC2.20 | 4.5 Frost protection, 4.6 VT's activation delay, 4.7 After a restart (about 2,000) | F1 |
| DC2.21 | 4.8 Hot water, 4.9 Open windows (about 1,800) | F1 |
| DC2.22 | 4.10 Circuits and zones (2,446) | F1 |
| DC2.23 | 4.11 Beside VT's zone algorithms (1,564), 4.13 to 4.15 (about 1,300) | F1 |
| DC2.24 | 4.12 The Smart Boiler page and cards, its first half (about 3,000) | F1 |
| DC2.25 | 4.12, its second half (about 2,900) | F1 |
| DC2.26 | 7.1 Boiler and water, 7.2 Control (about 3,400) | F2 |
| DC2.27 | 7.3 to 7.5 (about 3,300) | F2 |

- **DC2.16** (`sb-test-writer`, at the end of F1, under DC2-D9 (i)): in `tests/test_docs.py`,
  the ceiling per guide, English and Polish, by the measure's rules (blocks: paragraphs, list
  items, table cells; fenced code left out; inline code one word; a link's address not counted;
  sentences split at ".", "!" or "?" before a capital, a quote or a bracket, the common
  abbreviations kept whole). The ceilings are the counts F1 reaches; F2 lowers them. Negative
  tests: a made-up guide with one sentence of 41 words more, and one block of 151 words more, each
  fails with its file and line; one of exactly 40 and 150 passes; code blocks and tables'
  separator lines are not counted.

Under (a) the other sections follow in F3 and F4; under (c) the outliers are three steps in one
pull request.

## Tests and checks

- **Parts A to D** (documents only): `tests/test_docs.py` (links, anchors, the twins' headings,
  the maps, the board's rows, the names in the guide) and the tests that read the documents:
  `tests/test_defaults.py` and `tests/test_fixed_values.py` (they name the scope),
  `tests/test_j4_config.py` (it names the test environment), `tests/test_release.py` (the
  changelog). Run once, when A to E are done.
- **Part E**: the two test files, and the coverage they reach.
- **Part F**: `tests/test_docs.py`, `tests/test_settings_texts.py`,
  `tests/integration/test_guide_hot_water.py` and `tests/integration/test_guide_hot_water_routes.py`
  (they run the guide's YAML), `tests/integration/test_config_flow.py` (the guide's anchors).
- **The critic's comparison**: for every step, the docs critic lists each statement the step
  changed, with the code behind it; for part F, every statement before and after, none lost,
  added or changed.
- **J4 impact: none.** No code the test bench runs changes. Part B describes J4: it must match
  `devenv/j4/` and the deploy script as they stand, which the critic checks.

## Who builds it

- Parts A to D and F: `sb-docs-writer` writes English and Polish; `sb-docs-critic` challenges
  them against the code and each other; the main session checks every finding.
- Part E and DC2.16: `sb-test-writer`, then `sb-code-critic`; DC2.15 the main session.
- `CLAUDE.md` changes in nothing. The board's row and `references.md`'s row for the code are the
  main session's (the board) and the docs writer's (`references.md`, with DC2.1).
- **Pull requests:** A to E as one, opened once every step of them is done and the local checks
  pass; F1 and F2 one each (under DC2-D9 (b)). The steps that wait for no decision are written
  first; the pull request waits for the rest. Before any part, `sb-plan-critic` challenges this
  plan.

## What this plan does not build: the code's matters

Each is its own work item for the owner to start, with its own plan, on the control path
(Opus for the coder), with negative tests at its input boundaries. No fix is designed here.

- **W-1 — A rejected outdoor sensor comes back through the 24-hour mean (serious).** Read by the
  planner, the same as the note: `curve_sensor` drops a sensor found stuck, or deviating warm
  (`core/signal_check.py:543-561`), so the weather entity carries the curve
  (`control.py:4231-4233`); where the weather entity then has no fresh reading either,
  `_outdoor_day_mean` (`control.py:4297-4313`) is asked once the 1-h hold is over; it takes
  `history.outdoor()` (`core/history.py:135-148`), which gives the sensor's recorded value wherever
  the sensor is known, and the history records the sensor's raw reading whatever the check found
  (`coordinator.py:2075-2078`); `day_mean` (`core/curve.py:245-258`) averages it. So the mean of
  the last day is the rejected sensor's own. The case: a sensor stuck at +10 °C for most of a day,
  rejected; the weather integration then lost for over an hour; the curve follows about +10 °C on
  a day that may be far colder, for as long as the weather stays lost. The same for a sensor
  rejected for reading warm in the sun. A double fault, rare, and its direction is a cold house.
  The outdoor cut-off does not use this mean (`core/outdoor_cutoff.py` has no `day_mean`). Not
  reproduced by a test.
- **M-3 — A mixing controller whose lowest value is above the circuit's maximum.** Too-hot mixed
  water closes drive A to the entity's lowest; where that lowest is above the circuit's maximum,
  `target_wanted(closed=True)` gives nothing to write (`core/mixing.py:257-266`). The form refuses
  such an entity (the note; not traced by the planner); nothing catches one whose range changes
  later, and then only the boiler's cap protects, 180 s later (`scope.md:504-508`). In a house:
  an underfloor loop may get too-hot water for three minutes more. To trace: what the drive does
  with nothing to write, and where the entity's range is read again at run time.
- **A held mixing drive of a unit that only hands back (not settled).** Such a unit is built with
  no mixing drives (`control.py:1140-1144`), so a drive stored as held and left out of the options
  at the next start may be neither restored nor handed back; whether "a restart hands back what
  the last run took" (`scope.md:529-530`) covers it depends on how the store carries the drives.
  To trace: the control store's record of a drive's hold, the start of a unit that only hands back
  with such a record, and the removal of a circuit while its valve is held.
- **The code's stale comments.** `core/curve.py:221` and `core/long_run.py:97` ("20–70 h, Kull et
  al. 2017"; the source gives 1.9 to 94 h, and the outdoor mean rests on Kull et al. 2020 since
  I28); `core/relay.py:97-99` ("to confirm at K4": K4 closed); `devenv/j4/vt_dashboard.py:4` and
  `:12-13` ("the bench deploys" the dashboard, as J-6); and, under DC2-D10, the citations L-5
  leaves without an entry. Comments only: no behaviour changes; a coder's small item.

DC2-D1 to DC2-D5 were answered with (a): no code item comes from them. W-1 is the one to start
first: the main session recommends the owner starts it soon.

## Changelog

- Parts A to C and E: no item. The scope, the test environment and the literature are documents
  for developers; the first plan's rule — the user-facing documentation yes, the internal
  documents no.
- Part D: C-2's item, as DC2-D7 decides.
- Part F: the guide is user-facing. One sentence in `[Unreleased]`'s **Documentation** item — the
  user guide's "How it works" and "Alarms and repair issues" in shorter sentences, saying the same
  — or, where a release has taken that item by then, an item of its own under **Changed**.

## The board

Written by the main session, in English and in Polish, when the owner approves the plan
("In work"), the row as it stands in `docs/en/development/plan.md`'s table "In work":

```markdown
| DC2 | The documentation's second correction: the scope, the test environment, the literature and the changelog brought in line with the code; the user guide in plainer words | Planned 2026-12-21; DC2-D1 to DC2-D5 decided | The owner's decisions DC2-D6 to DC2-D10 and approval (🔒) | [`plan-dc2-docs-second-correction.md`](plans/plan-dc2-docs-second-correction.md) |
```

The code's matters get rows under "To do" only when the owner starts them.
