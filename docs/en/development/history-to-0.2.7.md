# Development plan — history to 0.2.7

This file holds the closed parts of the development plan, moved here unchanged on 2026-12-20: it
is history, kept as it was written, in English only. What is done, in work and to do is on the
board, the development plan itself ([`plan.md`](plan.md)).

## Releases

0.1 is published with 0.2 — the first release, a beta: 0.2.3-beta.1, a GitHub pre-release (the
user, 2026-11-29; `docs/en/development/plans/plan-0.2.2.md` decision 16), with control, tested as
a whole; 0.2.1, 0.2.2 and
0.2.3 correct 0.2 after its reviews (`docs/en/development/plans/plan-0.2.1.md`,
`docs/en/development/plans/plan-0.2.2.md`,
`docs/en/development/plans/plan-0.2.3.md`).

| Release | Content | Done when | Target |
|---|---|---|---|
| Step 0 | Python 3.14 and tools inside the project (`.tools/`, `.venv/`, `.tmp/`, `scripts/env.sh`), repo layout; local git (since 2026-09-24) | — | now |
| 0.1 Monitor (read-only) — done 2026-09-24, published with 0.2 | core: common format, circuit model, parameter model, building load estimate, burn-cycle and DHW detection, metrics; config flow (simple / advanced) with entity fields — the user picks which entity provides each signal, as in VT; read-only; capabilities follow from the filled fields; zone data through VT; entities: metrics, connection, per-zone hot water available and emitter power factor, critical zone, reference room (`docs/en/specification/scope.md` §5), verdict; signal check; foreign heat (the reference room, the per-zone entities and foreign heat removed in I8); alarms, early warning, report explaining changes; FC0; HA diagnostics download; EN + PL translations; minimal simulator, history importer, integration tests | all tests and `ruff` pass ✅ | September |
| 0.2 Control base — the first release (0.2.3-beta.1, a beta; the user, 2026-11-29) | the 0.1 monitor plus control: opt-in, available from the first day — no monitoring period holds it (the user's decision, 2026-10-08), the verdict after 7 days of data; every option with a cautious default and its risks described; heating on and off as VT's central boiler decides, through a helper the plugin follows at once, nothing counted or timed holding heating against VT (I12); fixed curve (entered; one for the written circuit, per circuit with CH2); the lowest and highest water temperature; the recognition and grace periods (principle 12's stated exceptions); frost protection left to VT (I12); comfort correction within firm bounds (on by default in full control since G11); writes through every path: a user-picked entity, built-in OTGW through `opentherm_gw` or its firmware over MQTT, or a relay for an on/off boiler (class 3, 0.2.2); control only with a known hand-back; setpoint repeated every 30 s where the override expires (built-in OTGW, a picked entity declared expiring); one the device holds (declared held) sent on a change, after the device returns and every 5 min; nothing written to the boiler's persistent memory (a target declared persistent, or of unknown write type, keeps control off); no writes without fresh data; read-back of every write; the safe hand-back on every exit, retried until confirmed; clean reload; safe fallback setpoint on outdoor-sensor failure; DHW-enable bit kept as it was; write guards (a write-rate guard against a runaway loop; changes seen in the read-back judged by four classes — lost command, ignored from the start, clipped, another controller; hand-back never held back); alarm reactions as decision 7; the missing-data rule; in flow-setpoint mode control only with a confirmed-setpoint source; one circuit fed straight from the boiler, with circuits behind a fixed valve or run by other automation beside it (CH2 later); low-flow warning; summer and winter from VT; ramp of the water temperature; a "gives no heat" sensor for zone algorithms (I12); gateway topology (mode, and what is wired to the thermostat terminals) decides whether control is allowed and what hand-back leads to; the "own room controller" tick; control in flow-setpoint mode (the thermostat-like mode in 0.3); VT feature manager as the channel VT hands its thermostats through (I12); the comfort correction on by default in full control, within the user's limit, with a warning when the curve is too low for a room; the curve's room temperature Auto (the warmest zone's setpoint) or Manual; a long burn without warming told to the user (step G11, `docs/en/development/plans/plan-g11-comfort.md`); circuits as the boiler sees them — each with its zones, its highest water temperature and its own curve and correction, a circuit run by other automation asking for heat and setting a water floor, the boiler's water serving the most demanding circuit asking; the options as single forms with no sub-menus, each field shown only where it can work, texts short and plain (step I8, `docs/en/development/plans/plan-i8-boiler-forms.md`, which also removes what belongs to rooms and zones: the reference room, window handling, foreign heat, the per-zone entities); the Smart Boiler page in the sidebar and the same parts as cards — status, tiles, the hydraulic schematic with the circuits taking water, the curve with its preview and saving by an administrator, the last 24 h, the burner, use, analyses, the journal of decisions, status and alarms (step I10, `docs/en/development/plans/plan-i10-boiler-page.md`; the user's decisions of 2026-11-18); release files (`LICENSE`, README, `hacs.json`, HACS action, Hassfest); **test environment**: test HA in its LXC, own physics simulator, acceptance scenarios (first in-process, then in the test HA) | every acceptance scenario passes in the test HA; the author's installation monitors for 7 days, then runs control without errors; the user has reviewed 0.1 and 0.2; published | second half of November |
| 0.2.5 The fixes before 0.3 | "Boiler now" drawn as the boiler really is (a call is not heating; water moving only where a pump signal says so); the heating curve with the usual axes; "experimental" removed from the texts and documents; a settings save without a hand-back where the write path lapses by itself (I23.5); the modulation cap's legacy release code removed; the documents brought in line; example automations "heat hot water now" per route; the tests on VT 12.1.1 and SmartPI 1.1.3, Home Assistant 2026.11.0 or later, the release naming — in [`plan-0.2.5.md`](plans/plan-0.2.5.md) (the owner, 2026-12-15) | the drawing and the texts say what the boiler does; no extra start at a settings save | December–January |
| 0.2.6 "Boiler now" — released 2026-12-16 | the water drawn moving while the burner burns where no pump signal is picked (W35, in [`plan-0.2.6.md`](plans/plan-0.2.6.md); the owner, 2026-12-16) | the drawing shows the water moving on most installations | December |
| Releases from `main` with no file changed — built 2026-12-17, first in 0.2.7 | the repository's `manifest.json` says `0.0.0`; the release workflow writes the tag's version into the zip, which HACS and the Marketplace install; the notes come from the changelog's `[Unreleased]`, and the bookkeeping follows in `dev` after a regular release (W36, in [`plan-w36-release-from-main.md`](plans/plan-w36-release-from-main.md); the owner, 2026-12-17) | a release is a tag on `main` and its draft published, no pull request before it; the first update from the zip checked on the test Home Assistant (W36-Q1) | December |
| 0.2.7 Central heating off above an outdoor temperature — released 2026-12-19 | a function in Smart Boiler itself: central heating switched off above an outdoor temperature the user sets; only the central heating — domestic hot water works as before; it reverses the earlier rule that summer and winter come only from VT (the owner's strike of 2026-10-10, the summer threshold removed in 0.2.1), and its plan says how — in [`plan-0.2.6.md`](plans/plan-0.2.6.md); built as W33, step by step in [`plan-w33-outdoor-cutoff.md`](plans/plan-w33-outdoor-cutoff.md): on by default at 20 °C with a band of 1 K, in "Control mode" (the owner, 2026-12-16 and 2026-12-18); released with W36 as 0.2.7 | the central heating stays off above the set temperature and hot water works as before; the rule's change is written down | December |
| 0.3 The boiler's data | read and shown only, as optional signals: the boiler's electrical power and current, its own counters, the flame's ionisation current, its maximum heating setpoint as a suggestion, the maker's codes, the gateway's health; proposed: a warning before VT's safety mode, the demand now against VT's thresholds, the burner's modulation chart in the VTherm Dashboard after the last 24 h (W38, the owner, 2026-12-19); on an OpenTherm gateway the plugin asking itself for the failed-ignition and flame-loss counts (IDs 113, 114) last — in [`plan-0.3.md`](plans/plan-0.3.md), "Releases after 0.2.5" (the owner, 2026-12-15) | every signal the boiler gives shown and judged; the plugin's start count agreeing with the boiler's own | January |
| 0.4 Where the starts come from | observes only: every start and burner minute with its cause — the pump's overrun and its running on in frost, the hold's cost —, and what anti-cycling would have saved counted (a minimum burn, duty cycling, the zones' pulses known ahead); before it, the simulator learns VT's power criterion, a bypass and a floor on a long cycle | each start explained; anti-cycling's gain measured before anything acts | January–February |
| Later | the order set when planned (`plan-0.3.md`, "Releases after 0.2.5"): a second circuit through the boiler and the water following the emitters that call in any layout; more mixing valves and pumps, the rooms' valves held through the pump's overrun; the water temperature; the thermostat-like mode; the boiler known better (its own settings read, the gas from its power); the advisor; water-side learning — the curve's shift first, its slope once outdoor temperatures vary; the forecast for slow circuits; no monitoring mode for the whole plugin; after VTherm Fine-Grained Demand's release: Smart Boiler brought in line with it, and fewer starts — anti-cycling that acts, opt-in, once the owner decides; parked: hot-water charging, built-in support for more devices, relay commands beyond a switch if asked | lower return, less gas per degree-day; fewer starts, same comfort | 2027 |

## Before 0.2

Checks before control code: `docs/en/development/plans/plan-0.2.md`, phase F (done 2026-09-24;
answers in `docs/en/specification/scope.md` §11).

## Before the first release — open for the review (K4)

Added on 2026-11-16, after a check against the newest Home Assistant and VT and a review of
published research (the notes `research/2026-11-16-*`, not in the repository). Each point waits
for the user's decision at K4.

**How the plugin is published.** From Home Assistant 2026.11, HACS is part of Home Assistant,
named the Marketplace. A repository that is not on its list can still be added from its link.

- The code went to `main` (from `qas`) before the release, on 2026-11-29: the Marketplace may
  install from it.
- The first release is a beta, `0.2.3-beta.1`, tagged `v0.2.3-beta.1`, a GitHub pre-release (the
  user, 2026-11-29). Later betas are `-beta.N`, release candidates `-rc.N`, then the release
  `0.2.3`. A pre-release is hidden until the user switches pre-releases on for this repository,
  and while there is no regular release, the Marketplace may install the default branch instead.
  The test report stays `unreleased.md` through the betas and release candidates; the regular
  release renames it. The owner's tag drafts the release (the workflow **Release**, the user's
  go-ahead of 2026-11-29; `CONTRIBUTING.md`).
- After installing, Home Assistant is restarted or VT reloaded: VT finds the plugin only when its
  thermostats start.
- The user guide (§2) and the README describe both ways to install: HACS up to Home Assistant
  2026.10, the Marketplace from 2026.11 (done for the beta). HACS on 2026.10 only for 0.2.4 and
  earlier: the minimum follows VT 12.1.1 to 2026.11.0 (the owner, 2026-12-15).
- The Marketplace's default list (`hacs/default`) needs a release, passing checks and an
  open-source licence (AGPL-3.0 passes, as Apache-2.0 did); its queue takes months. VT's list of
  plugins is a form on VT's website.

**Versions.** The tests move to the newest versions; the plugin's code must work with them (the
user's decision, 2026-11-16). VT 10.6.5 and `vtherm_api` 0.9.0 came with I12.6; SmartPI left the
tests with I12.9, as the plugin reads nothing of it. Home Assistant 2026.11.3 is the version tested
since 2026-11-26, with the new harness `pytest-homeassistant`. The oldest Home Assistant supported
follows the newest VT (the user, 2026-11-17; `hacs.json`, CI's two harness pins): 2026.11.0, as VT
12.1.1 needs (the owner, 2026-12-15); 2026.10.4 before, as VT 12.0.0 and 10.6.5 needed.

**Home Assistant 2027.11** removes five old interfaces. The plugin used one — the old way an
entity's ID is renamed — and is ready for the new one (#147, 2026-11-16). VT 10.6.5 still uses the
old temperature properties of thermostats, which stop working in 2027.11; the plugin's zones depend
on VT changing them. Watched at each early-warning run; not raised with VT (the user's decision,
2026-11-16).

**From the research.** Proposals; each changes a default or a rule. **Decided by the user on
2026-11-17** (`research/2026-11-17-k4-literature-proposals.md`): 1 to 6 and the verdict's text
built — 1 in #149, 2 in #150 (the warning on VT's cycle; J4's criterion: at most ×1.10 the
boiler's own starts, or at most 6 an hour with a median burn of 10 min), 3 in #151, 4 in #152,
5 and 6 with the oversizing text in #153 (gas per degree-day was already over 7 days); 7 to 10
in their releases (below, "Releases" and "Before 0.3"); the restart pause of 7 is decided
when it is planned. Kept as built where the research agrees, and the provisional values it says
nothing on (ignition and flue-gas limits, frost, the ramp, the timings).

1. The comfort correction off by default, at least where the zones run VT's TPI, and offered by
   the advisor instead. In the research it is a shift of the curve from one reference room
   without a radiator valve, in proportion to the room's shortfall — not a correction that
   climbs to its limit over rooms VT throttles. J4's ×1.30 to ×4.42 starts (F8) agree. This
   reverses the decision of 2026-10-10 (G11).
2. Advise a TPI cycle of at least 10 minutes for zones that call a boiler (VT's default is 5).
   The extra starts at −5 °C (F9) come from the gaps between VT's pulses, at a load where a
   modulating boiler would seldom stop. UK practice for gas boilers is 6 cycles an hour.
3. Frequent starts in two steps: information above about 6 an hour for some hours, the alarm
   above 12 (today 12 only).
4. The building's heat loss counted as known only after about 3 weeks of heating, and shown with
   a range.
5. Gas per degree-day over 7 days; the change against the day before with a band for noise.
6. The verdict's text names an oversized boiler as the main cause of short burns.
7. Later: a short pause before the burner starts again (3 to 5 minutes), cut short by a large
   shortfall or hot water, and never delaying a stop. It goes against
   principle 12 (heating follows VT at once), so it is the user's to decide. With it, the
   correction in proportion to the shortfall: only from rooms at full demand for whole cycles,
   past a dead band, from at least two rooms, 1 to 2 K at most.
8. Later: learn the curve's shift first and its slope only once outdoor temperatures vary;
   "suggest" as the default; stop lowering the water when starts rise or burns get shorter; show
   the measured effect of each change.
9. Later: anticipation kept simple — a limited look-ahead outdoor temperature for slow circuits
   only; the sun only lowers the water, and only a little. The research finds little gain from
   forecasts where rooms already have their own control.
10. Later: the mean return temperature, or the share below about 45 °C, beside the share below
    55 °C.

The research agrees with what is built: the curve's shape, the circuit's highest water
temperature, the most demanding circuit setting the water, short burns counted under
10 minutes, hot water told from the boiler's own signals. It has nothing on: forecast-based
anti-cycling (FC2), ignition and flue-gas limits, the tuning band's 3 / 8 / 15 %, and whether real
boilers use OpenTherm IDs 16 and 24 (the thermostat-like mode).

**K4 closed on 2026-12-08** (the owner), before control's first run on a real boiler: every
provisional decision and value stays as built, and each is checked again on that boiler's data;
the blocks stay; a hand-back that stops heating, as on a stand-alone gateway, is accepted as
designed (`docs/en/specification/scope.md` §11).

**Control's first run on a real boiler**, the owner's installation, from 2026-12-08. A session
with access to that Home Assistant reports to `research/`: the conflicts it found, the
diagnostics, a hand-back and a gateway restart. Each finding is checked in the code before it
becomes a step. The first ones are in `docs/en/development/plans/plan-i22-heat-now.md`.

**The way to 0.2.3** (the owner, 2026-12-09):

1. I26 (`docs/en/development/plans/plan-i26-off-hold.md`) and I27
   (`docs/en/development/plans/plan-i27-overview-chart.md`: the Overview's chart readable on a phone, from the
   owner's screenshot and approved mock-up), released together as the next beta (the owner: built at
   once, so in one beta) and installed on the owner's boiler at once, for the hold's fix. Then I28
   (`docs/en/development/plans/plan-i28-mixing-control.md`: a circuit behind a mixing valve, controlled by
   the plugin), released as the beta after it (the owner, 2026-12-09). I28 was built and through
   J4 before that beta went out, so all three went out together as 0.2.3-beta.8, with I29 (a mixing
   circuit shown on every view) at the owner's word (the owner, 2026-12-11).
2. The beta with I28 controls the owner's boiler for 3 to 7 quiet days, with no settings changed:
   I28 rewrites how the boiler's water is worked out, so the week counts from it (the owner,
   2026-12-09). Not waited for: the owner's installation did not change (the owner, 2026-12-11;
   `docs/en/development/plans/plan-i31-before-rc.md`).
3. After those days, one read-only check by the session with access to the owner's Home Assistant
   gives step 4's figures — run in a session of the owner's own, its prompt given on 2026-12-11
   —, the gas among them by the breakdown's method (gas per degree-day against
   the earlier logic at the same weather); the full breakdown of the burner and the gas is run again
   only where the gas or the starts fail (the owner, 2026-12-09).
4. The owner's boiler counts as running "without errors" (the 0.2 row) when, over a week on the
   version to be released: no control alarm without an explained cause, the setpoint always
   confirmed, no unplanned hand-back; at most 6 starts an hour with a median burn of at least
   10 min (J4's criterion); no room more than 0.5 °C below its setpoint for over an hour; one
   deliberate hand-back (control switched off); and no clearly more gas than the owner's earlier
   logic at the same weather.
5. I22.16 after a week of control, at the owner's word. Done on 2026-12-11 at the owner's word,
   after three days: the owner's boiler already runs on that route (I31.3).
6. A full J4 on the newest Home Assistant, VT, SmartPI and VTherm Dashboard — the relay beyond R1
   and R19, the gateway's faults, the entity path and the starts criterion among it — on `qas`
   with the next beta's code, run while that beta has its quiet days on the owner's boiler (the owner,
   2026-12-09: side by side, not after). Not run again: the full pack on `qas` bdc1a78 and the
   changes' scenarios since are enough (the owner, 2026-12-11). Then a release candidate,
   `0.2.3-rc.1`: that code with I22.16, I31 and the version, its J4 only what they change.
   Released as 0.2.3-rc.1 from `qas` 582a19b with the version and #472 (the owner, 2026-12-12:
   "we push and publish the RC"); the week of step 4 runs on it, with the deliberate hand-back
   and the gas meter's readings (the read-only check of 2026-12-12, `plan-i31-before-rc.md`).
7. The release (K7): the version, the test report complete and renamed, no open plugin finding,
   the "Beta" notice in the README and the user guide reworded, a regular release. 0.2.3 is the
   plugin's first release, not one more step after the betas: its changelog section — the
   release's notes — describes the whole plugin (what it is and does, the requirements,
   installing, upgrading from a beta, what was tested and its limits), as rc.1's does already (the owner,
   2026-12-12). Prepared on 2026-12-13 from `qas` 1ff1d19 — the release candidate's code with
   #482, #483, #486 and #489 (F39's fix, #476, was already in it) —, its J4 the codes aj, ak and
   al: no open plugin finding. The criteria checked on the owner's boiler (`plan-i31-before-rc.md`): 1–3, 5, 8 and 9 passed; 4 and 7 as
   they are, the burns shared with SmartPI's own logic (the owner, 2026-12-13); 6 shown by the
   host's outage, the hand-backs at every stop and the bench (the owner, 2026-12-13). From the
   next release on, the notes take the format of Changed / Fixed / Diagnostics the owner gave
   (CLAUDE.md, "How a release is made"). Released as 0.2.3 on 2026-12-13. Then 0.2.4, 0.2.3's code
   under the AGPL-3.0, free only for open-source projects (the owner, 2026-12-14); 0.2.3 and the
   pre-releases before it, under the Apache License 2.0, removed from the releases page by the
   owner. Then 0.2.5, prepared on 2026-12-16 from `qas` 46eb16c2, its J4 codes am and an.
   Then 0.2.6, prepared on 2026-12-16 from `main` ee92986d: "Boiler now" alone, no J4 (the owner,
   2026-12-16). From W36 on (2026-12-17), a release is made from `main` with no file changed:
   the owner's tag, the workflow's draft, and the bookkeeping in `dev` after a regular release
   (CLAUDE.md, "How a release is made"). Then 0.2.7, the first regular release made so, tagged
   on `main` 2d51c2ba on 2026-12-19 after the release candidate 0.2.7-rc.1: the outdoor cut-off
   (W33) and W36, its J4 codes ao and ap.

**Deferred by the owner (2026-12-08):** an issue to SmartPI's author. SmartPI 1.0 reads its water
sensor as a plain number with its constants in °C (`smartpi/water_curve.py`, `water_value`), so a
Home Assistant in °F gets a wrong factor (`research/2026-12-08-smartpi-1-0-2-options.md`,
section 6).

## Before 0.3

- At that gate (K4, 2026-11-17): a restart pause of 3–5 min after a heating stop — cut short by
  a large shortfall or hot water, never delaying a stop (Siemens LMS14,
  Vaillant's anti-cycle time; about 0.04 K at −5 °C) — and hysteresis on the heat call
  (ASHRAE Guideline 36). Both go against principle 12 (heating follows VT at once): the user's
  decision. The restart pause was tried on the simulator at I13.6 (2026-11-26) and not built: it
  cut no start (scope §11).
- **Device templates** (the user's decisions of 2026-11-22, the owner's of 2026-11-30): what
  differs between boiler connections moves into one YAML file per device, in three layers:
  protocol, behaviour and the routes to the device. After the current changes that rest the
  plugin's values on published evidence, before the work on 0.3:
  [`plan-t-device-templates-2.md`](plans/plan-t-device-templates-2.md), which replaces the first plan;
  the testers' survey waits until there are testers. The fields and today's cards are in
  [`device-connections.md`](../specification/device-connections.md).
- **MCP for the plugin** (the owner, 2026-12-06): planned and built on 2026-12-07 —
  [`plan-m-mcp.md`](plans/plan-m-mcp.md).
