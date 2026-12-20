[Polska wersja](../../pl/development/plan.md)

# Development plan

Status: current.

Scope: `docs/en/specification/scope.md`. The author's own assessment of their installation: `home-assessment.md`
(private) — never a source of values for code, defaults, tests or docs.

## Approach — one core, three data sources

Pure logic in `core/` works on one time-series format (flame, flow, return, modulation, DHW,
weather, forecast snapshots, circuits, zones). The same code is fed by:

1. exported history — replay in tests,
2. the simulator — testing control laws,
3. live HA — through the integration layer.

Assessment, monitor and control are one code base, not three projects. The circuit model
(boiler → circuits → zones) is part of the core from 0.1; in 0.2 one curve serves the one written
circuit, a circuit behind a mixing valve the plugin runs has its own target from I28, and
per-circuit curves through the boiler come with CH2 (`docs/en/specification/scope.md` §5).

## Tracks

| Track | Content | Runs on |
|---|---|---|
| A. Core | burn-cycle detection, metrics (starts, burns, condensing, gas, degree-days), DHW detection, circuit model, parameter model with source and confidence, building estimate, control and learning laws | Python 3.14 |
| B. Data | common format, history importer, forecast snapshot store, assessment verdict from live and exported data | Python 3.14 |
| C. Simulator | boiler (minimum power, hysteresis, water volume), house as one mass, one unmixed loop (`sim/custom_components/boiler_sim/profiles.py`), zones; generic profiles per boiler class; mixed and separately controlled circuits with 0.3 | Python 3.14 |
| D. HA integration | own scaffold (`vtherm_hysteresis` as a reference), config flow with simple/advanced levels, entities, translations, `vtherm_api` registration, entity-based transport (read; write from 0.2), built-in OTGW support | test environment |
| E. Release | docs, license, HACS (the Marketplace from Home Assistant 2026.11), VT plugin list submission | — |

## Test environment

Three layers:

1. `core/` tests — plain pytest, no Home Assistant.
2. Integration tests — `pytest-homeassistant` (Home Assistant 2026.11.3) and, on the oldest version
   supported, `pytest-homeassistant` 2026.11.0 (`pytest-homeassistant-custom-component`, 2026.10.4,
   until 2026-12-15): Home Assistant runs inside the test process; no instance, no network.
3. Test HA — a dedicated Proxmox LXC running the official Home Assistant container at a pinned
   version, set up by the user (`devenv/`). The plugin, VT and SmartPI come from this project;
   boiler, rooms and weather come from our own physics simulator, a test-only component
   (`sim/custom_components/boiler_sim`), with real VT thermostats driving its zone valves. The
   test LXC reaches no device on the home network — the production HA, its MQTT broker and the
   real gateway among them: a firewall on the Proxmox host, out of reach from inside the LXC,
   blocks it (2026-10-08). Claude connects only to this instance (`CLAUDE.md`).

Control is tested only against the simulator: acceptance scenarios run first in-process, then in
the test HA. Details: `docs/en/development/plans/plan-0.2.md`, phase J.

The tests run on the newest released versions of VT, SmartPI and `vtherm_api` (the owner's rule,
2026-12-07): today VT 12.1.1, SmartPI 1.1.3 and `vtherm_api` 0.14.1 (VT 12.0.0 and SmartPI 1.0.2
until 2026-12-15). CI fetches VT and SmartPI on
GitHub's servers by the commits of their releases, so the real-VT tests run on every change
(`docs/en/development/plans/plan-0.2.2.md`, decision 14). The early warnings run the newest
releases out: when one fails on a new release, the pins move to it, with the tests that the new
release changes. The same versions go to the test HA.

Every place data enters the plugin has negative tests (the owner, 2026-12-05/06;
`docs/en/development/plans/plan-0.2-i19.md`). The places are the device files, the forms, the
stored options and stores, the entity readings and MQTT payloads, VT's data, the services, and the
page and its commands. Each gets tests for wrong input (type, range, unit, NaN), missing input
(absent, unavailable, empty, stale) and mixed-up input (swapped, duplicated, contradictory). Where
control is involved, the test checks the result at the boiler: nothing wrong is written, a blocker
or a hand-back comes where needed, the message is clear, nothing crashes.

The Smart Boiler page and the plugin's parts in the VTherm Dashboard have tests of their own, in
`frontend/` (`docs/en/development/plans/plan-dashboard-ui.md`, "The automated tests"):

- unit tests (`npm test`, vitest), among them each part the dashboard shows, mounted the way the
  dashboard 0.3.1 mounts it, with all it passes (T1);
- browser tests (`npm run e2e`, Playwright, headless Chromium): the Smart Boiler page's views (T3) and
  the plugin in the real VTherm Dashboard 0.3.1 — its released frontend, fetched by
  `scripts/bootstrap_dashboard.sh` and checked against its SHA-256 — with a stand-in Home
  Assistant whose data come from the plugin's own commands (T2). Each view at 1280 and 390 px:
  nothing the dashboard cannot show, no error, layout checks (cards of a row as tall as each other,
  nothing wider than its card, no text cut, the margins, the schematic's size), a screenshot;
- on the test HA, the same views in the real dashboard, shown to the owner (T4), for every
  version that touches the dashboard.

## Releases

0.1 is published with 0.2 — the first release, a beta: 0.2.3-beta.1, a GitHub pre-release (the
user, 2026-11-29; `docs/en/development/plans/plan-0.2.2.md` decision 16), with control, tested as a whole; 0.2.1, 0.2.2 and
0.2.3 correct 0.2 after its reviews (`docs/en/development/plans/plan-0.2.1.md`, `docs/en/development/plans/plan-0.2.2.md`,
`docs/en/development/plans/plan-0.2.3.md`).
After that, release early and in small steps: every release collects data for the next one.

| Release | Content | Done when | Target |
|---|---|---|---|
| Step 0 | Python 3.14 and tools inside the project (`.tools/`, `.venv/`, `.tmp/`, `scripts/env.sh`), repo layout; local git (since 2026-09-24) | — | now |
| 0.1 Monitor (read-only) — done 2026-09-24, published with 0.2 | core: common format, circuit model, parameter model, building load estimate, burn-cycle and DHW detection, metrics; config flow (simple / advanced) with entity fields — the user picks which entity provides each signal, as in VT; read-only; capabilities follow from the filled fields; zone data through VT; entities: metrics, connection, per-zone hot water available and emitter power factor, critical zone, reference room (`docs/en/specification/scope.md` §5), verdict; signal check; foreign heat (the reference room, the per-zone entities and foreign heat removed in I8); alarms, early warning, report explaining changes; FC0; HA diagnostics download; EN + PL translations; minimal simulator, history importer, integration tests | all tests and `ruff` pass ✅ | September |
| 0.2 Control base — the first release (0.2.3-beta.1, a beta; the user, 2026-11-29) | the 0.1 monitor plus control: opt-in, available from the first day — no monitoring period holds it (the user's decision, 2026-10-08), the verdict after 7 days of data; every option with a cautious default and its risks described; heating on and off as VT's central boiler decides, through a helper the plugin follows at once, nothing counted or timed holding heating against VT (I12); fixed curve (entered; one for the written circuit, per circuit with CH2); the lowest and highest water temperature; the recognition and grace periods (principle 12's stated exceptions); frost protection left to VT (I12); comfort correction within firm bounds (on by default in full control since G11); writes through every path: a user-picked entity, built-in OTGW through `opentherm_gw` or its firmware over MQTT, or a relay for an on/off boiler (class 3, 0.2.2); control only with a known hand-back; setpoint repeated every 30 s where the override expires (built-in OTGW, a picked entity declared expiring); one the device holds (declared held) sent on a change, after the device returns and every 5 min; nothing written to the boiler's persistent memory (a target declared persistent, or of unknown write type, keeps control off); no writes without fresh data; read-back of every write; the safe hand-back on every exit, retried until confirmed; clean reload; safe fallback setpoint on outdoor-sensor failure; DHW-enable bit kept as it was; write guards (a write-rate guard against a runaway loop; changes seen in the read-back judged by four classes — lost command, ignored from the start, clipped, another controller; hand-back never held back); alarm reactions as decision 7; the missing-data rule; in flow-setpoint mode control only with a confirmed-setpoint source; one circuit fed straight from the boiler, with circuits behind a fixed valve or run by other automation beside it (CH2 later); low-flow warning; summer and winter from VT; ramp of the water temperature; a "gives no heat" sensor for zone algorithms (I12); gateway topology (mode, and what is wired to the thermostat terminals) decides whether control is allowed and what hand-back leads to; the "own room controller" tick; control in flow-setpoint mode (the thermostat-like mode in 0.3); VT feature manager as the channel VT hands its thermostats through (I12); the comfort correction on by default in full control, within the user's limit, with a warning when the curve is too low for a room; the curve's room temperature Auto (the warmest zone's setpoint) or Manual; a long burn without warming told to the user (step G11, `docs/en/development/plans/plan-0.2-g11.md`); circuits as the boiler sees them — each with its zones, its highest water temperature and its own curve and correction, a circuit run by other automation asking for heat and setting a water floor, the boiler's water serving the most demanding circuit asking; the options as single forms with no sub-menus, each field shown only where it can work, texts short and plain (step I8, `docs/en/development/plans/plan-0.2-i8.md`, which also removes what belongs to rooms and zones: the reference room, window handling, foreign heat, the per-zone entities); the Smart Boiler page in the sidebar and the same parts as cards — status, tiles, the hydraulic schematic with the circuits taking water, the curve with its preview and saving by an administrator, the last 24 h, the burner, use, analyses, the journal of decisions, status and alarms (step I10, `docs/en/development/plans/plan-0.2-i10.md`; the user's decisions of 2026-11-18); release files (`LICENSE`, README, `hacs.json`, HACS action, Hassfest); **test environment**: test HA in its LXC, own physics simulator, acceptance scenarios (first in-process, then in the test HA) | every acceptance scenario passes in the test HA; the author's installation monitors for 7 days, then runs control without errors; the user has reviewed 0.1 and 0.2; published | second half of November |
| 0.2.5 The fixes before 0.3 | "Boiler now" drawn as the boiler really is (a call is not heating; water moving only where a pump signal says so); the heating curve with the usual axes; "experimental" removed from the texts and documents; a settings save without a hand-back where the write path lapses by itself (I23.5); the modulation cap's legacy release code removed; the documents brought in line; example automations "heat hot water now" per route; the tests on VT 12.1.1 and SmartPI 1.1.3, Home Assistant 2026.11.0 or later, the release naming — in [`plan-0.2.5.md`](plans/plan-0.2.5.md) (the owner, 2026-12-15) | the drawing and the texts say what the boiler does; no extra start at a settings save | December–January |
| 0.2.6 "Boiler now" — released 2026-12-16 | the water drawn moving while the burner burns where no pump signal is picked (W35, in [`plan-0.2.6.md`](plans/plan-0.2.6.md); the owner, 2026-12-16) | the drawing shows the water moving on most installations | December |
| Releases from `main` with no file changed — built 2026-12-17, first in 0.2.7 | the repository's `manifest.json` says `0.0.0`; the release workflow writes the tag's version into the zip, which HACS and the Marketplace install; the notes come from the changelog's `[Unreleased]`, and the bookkeeping follows in `dev` after a regular release (W36, in [`plan-0.2.6-w36.md`](plans/plan-0.2.6-w36.md); the owner, 2026-12-17) | a release is a tag on `main` and its draft published, no pull request before it; the first update from the zip checked on the test Home Assistant (W36-Q1) | December |
| 0.2.7 Central heating off above an outdoor temperature — released 2026-12-19 | a function in Smart Boiler itself: central heating switched off above an outdoor temperature the user sets; only the central heating — domestic hot water works as before; it reverses the earlier rule that summer and winter come only from VT (the owner's strike of 2026-10-10, the summer threshold removed in 0.2.1), and its plan says how — in [`plan-0.2.6.md`](plans/plan-0.2.6.md); built as W33, step by step in [`plan-0.2.6-w33.md`](plans/plan-0.2.6-w33.md): on by default at 20 °C with a band of 1 K, in "Control mode" (the owner, 2026-12-16 and 2026-12-18); released with W36 as 0.2.7 | the central heating stays off above the set temperature and hot water works as before; the rule's change is written down | December |
| 0.3 The boiler's data | read and shown only, as optional signals: the boiler's electrical power and current, its own counters, the flame's ionisation current, its maximum heating setpoint as a suggestion, the maker's codes, the gateway's health; proposed: a warning before VT's safety mode, the demand now against VT's thresholds, the burner's modulation chart in the VTherm Dashboard after the last 24 h (W38, the owner, 2026-12-19); on an OpenTherm gateway the plugin asking itself for the failed-ignition and flame-loss counts (IDs 113, 114) last — in [`plan-0.3.md`](plans/plan-0.3.md), "Releases after 0.2.5" (the owner, 2026-12-15) | every signal the boiler gives shown and judged; the plugin's start count agreeing with the boiler's own | January |
| 0.4 Where the starts come from | observes only: every start and burner minute with its cause — the pump's overrun and its running on in frost, the hold's cost —, and what anti-cycling would have saved counted (a minimum burn, duty cycling, the zones' pulses known ahead); before it, the simulator learns VT's power criterion, a bypass and a floor on a long cycle | each start explained; anti-cycling's gain measured before anything acts | January–February |
| Later | the order set when planned (`plan-0.3.md`, "Releases after 0.2.5"): a second circuit through the boiler and the water following the emitters that call in any layout; more mixing valves and pumps, the rooms' valves held through the pump's overrun; the water temperature; the thermostat-like mode; the boiler known better (its own settings read, the gas from its power); the advisor; water-side learning — the curve's shift first, its slope once outdoor temperatures vary; the forecast for slow circuits; no monitoring mode for the whole plugin; after VTherm Fine-Grained Demand's release: Smart Boiler brought in line with it, and fewer starts — anti-cycling that acts, opt-in, once the owner decides; parked: hot-water charging, built-in support for more devices, relay commands beyond a switch if asked | lower return, less gas per degree-day; fewer starts, same comfort | 2027 |

Targets are aims, not commitments. The simulator stays minimal: enough to accept 0.2 before it
reaches a real boiler.
No release reaches a real boiler before it passes in the test environment. Automated tests run
in-process; Claude connects only to the test HA.

## Before 0.2

Checks before control code: `docs/en/development/plans/plan-0.2.md`, phase F (done 2026-09-24; answers in `docs/en/specification/scope.md` §11).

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
  open-source licence (AGPL-3.0 passes, as Apache-2.0 did); its queue takes months. VT's list of plugins is a
  form on VT's website.

**Versions.** The tests move to the newest versions; the plugin's code must work with them (the
user's decision, 2026-11-16). VT 10.6.5 and `vtherm_api` 0.9.0 came with I12.6; SmartPI left the
tests with I12.9, as the plugin reads nothing of it. Home Assistant 2026.11.3 is the version tested
since 2026-11-26, with the new harness `pytest-homeassistant`. The oldest Home Assistant supported
follows the newest VT (the user, 2026-11-17; `hacs.json`, CI's two harness pins): 2026.11.0, as VT
12.1.1 needs (the owner, 2026-12-15); 2026.10.4 before, as VT 12.0.0 and 10.6.5 needed.

**Home Assistant 2027.11** removes five old interfaces. The plugin used one — the old way an
entity's ID is renamed — and is ready for the new one (#147, 2026-11-16). VT 10.6.5 still uses the old
temperature properties of thermostats, which stop working in 2027.11; the plugin's zones depend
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
becomes a step. The first ones are in `docs/en/development/plans/plan-0.2-i22.md`.

**The way to 0.2.3** (the owner, 2026-12-09):

1. I26 (`docs/en/development/plans/plan-0.2-i26.md`) and I27
   (`docs/en/development/plans/plan-0.2-i27.md`: the Overview's chart readable on a phone, from the
   owner's screenshot and approved mock-up), released together as the next beta (the owner: built at
   once, so in one beta) and installed on the owner's boiler at once, for the hold's fix. Then I28
   (`docs/en/development/plans/plan-0.2-i28.md`: a circuit behind a mixing valve, controlled by
   the plugin), released as the beta after it (the owner, 2026-12-09). I28 was built and through
   J4 before that beta went out, so all three went out together as 0.2.3-beta.8, with I29 (a mixing
   circuit shown on every view) at the owner's word (the owner, 2026-12-11).
2. The beta with I28 controls the owner's boiler for 3 to 7 quiet days, with no settings changed:
   I28 rewrites how the boiler's water is worked out, so the week counts from it (the owner,
   2026-12-09). Not waited for: the owner's installation did not change (the owner, 2026-12-11;
   `docs/en/development/plans/plan-0.2-i31.md`).
3. After those days, one read-only check by the session with access to the owner's Home Assistant
   gives step 4's figures — run in a session of the owner's own, its prompt given on 2026-12-11 —, the gas among them by the breakdown's method (gas per degree-day against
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
   and R19, the gateway's faults, the entity path and the starts criterion among it — on `qas` with
   the next beta's code, run while that beta has its quiet days on the owner's boiler (the owner,
   2026-12-09: side by side, not after). Not run again: the full pack on `qas` bdc1a78 and the
   changes' scenarios since are enough (the owner, 2026-12-11). Then a release candidate,
   `0.2.3-rc.1`: that code with I22.16, I31 and the version, its J4 only what they change.
   Released as 0.2.3-rc.1 from `qas` 582a19b with the version and #472 (the owner, 2026-12-12:
   "we push and publish the RC"); the week of step 4 runs on it, with the deliberate hand-back and the gas meter's readings
   (the read-only check of 2026-12-12, `plan-0.2-i31.md`).
7. The release (K7): the version, the test report complete and renamed, no open plugin finding,
   the "Beta" notice in the README and the user guide reworded, a regular release. 0.2.3 is the
   plugin's first release, not one more step after the betas: its changelog section — the
   release's notes — describes the whole plugin (what it is and does, the requirements, installing,
   upgrading from a beta, what was tested and its limits), as rc.1's does already (the owner,
   2026-12-12). Prepared on 2026-12-13 from `qas` 1ff1d19 — the release candidate's code with
   #482, #483, #486 and #489 (F39's fix, #476, was already in it) —, its J4 the codes aj, ak and al: no open plugin finding. The
   criteria checked on the owner's boiler (`plan-0.2-i31.md`): 1–3, 5, 8 and 9 passed; 4 and 7 as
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

- Decision gate after 2–4 weeks of heating data from 0.2: full scope, slimmed scope, or
  stop after 0.2.
- At that gate (K4, 2026-11-17): a restart pause of 3–5 min after a heating stop — cut short by
  a large shortfall or hot water, never delaying a stop (Siemens LMS14,
  Vaillant's anti-cycle time; about 0.04 K at −5 °C) — and hysteresis on the heat call
  (ASHRAE Guideline 36). Both go against principle 12 (heating follows VT at once): the user's
  decision. The restart pause was tried on the simulator at I13.6 (2026-11-26) and not built: it
  cut no start (scope §11).
- **The thermostat-like mode through a boiler's thermostat entity** (the owner's decision of
  2026-12-06): the form asked of VT in
  [versatile_thermostat#2154](https://github.com/jmcollin78/versatile_thermostat/issues/2154),
  where two users report the same rule working with a heat pump and with a boiler
  (`research/2026-12-06-discussion-211-vtherm-dashboard.md`). Today the plugin only switches such
  an entity between heat and off, as a relay. To decide when the mode is planned in detail, then
  written into scope §5: the zone and its shortfall as for the other two kinds; the setpoint kept
  within the entity's own limits and step; sent on a change only and not too often; what the
  hand-back puts back (first idea: the setpoint the entity had before control); and how the user
  sees whether the boiler acts on it.
- **Device templates** (the user's decisions of 2026-11-22, the owner's of 2026-11-30): what
  differs between boiler connections moves into one YAML file per device, in three layers:
  protocol, behaviour and the routes to the device. After the current changes that rest the
  plugin's values on published evidence, before the work on 0.3:
  [`plan-device-templates-2.md`](plans/plan-device-templates-2.md), which replaces the first plan;
  the testers' survey waits until there are testers. The fields and today's cards are in
  [`device-connections.md`](../specification/device-connections.md).
- **Ideas from `vtherm_api`** (read on 2026-11-22), none needed for the beta:
  - *The zones' pulses known ahead.* VT tells a feature manager when each zone's cycle starts and
    how long it heats (`async_on_underlying_power`, since `vtherm_api` 0.9.0). The plugin could tell
    a short gap between two zones from a real end of demand, the gap that stops the burner with
    VT's 5-minute cycle. This goes against principle 12, so it is the user's decision, and its gain
    is measured in the simulator first.
  - *A warning before VT's safety mode.* VT's freshness clocks (`vtherm_api` 0.12.0, released
    2026-11-23; VT 12.1.1 fills them) let the plugin say a sensor has been quiet for most of VT's
    safety delay: proposed for 0.3 (`plans/plan-0.3.md`, W21).
  - *One signal for every zone algorithm: "this zone gets heat now".* SmartPI's author suggested
    an interface at this level on 2026-11-22. It would be a small optional contract in
    `vtherm_api`, talked over with VT's and SmartPI's authors first, with the working plugin as the
    evidence, and no pull request before they agree.
- **MCP for the plugin** (the owner, 2026-12-06): planned and built on 2026-12-07 —
  [`plan-mcp.md`](plans/plan-mcp.md).
- **A bench for the plugin's control** (the owner, 2026-12-10): versions of the control compared
  on the simulator over many boilers and houses, by rules written before the runs — the method of
  KipK's `vtherm_bench`, not its code — probably in a repository of its own. Planned in
  [`plan-bench.md`](plans/plan-bench.md); it waits for the owner's decisions (B0) and holds
  nothing up. Its first use: plan 0.3's part A.
- **The tests on GitHub, from a work branch to a release** (the owner, 2026-12-19/20): a change
  is made on a work branch of its own and merged into `qas` once the whole test set has passed on
  it; `main` takes the same code from `qas`, and its tests are not run a second time where the
  code and what it depends on are the same; `dev` is retired. Planned in
  [`plan-ci-stages.md`](plans/plan-ci-stages.md) (W37), approved by the owner on 2026-12-20; it
  stops for the owner before the workflow changes and before `dev` goes, and holds nothing up.
- **The documentation brought in line with the code and with itself** (the owner, 2026-12-20):
  after an analysis of every document — the user guide, the README and the technical document
  read statement by statement against the code —, the wrong and missing statements are put
  right, history leaves the current documents, this plan becomes one board of what is done and
  what is left, and a test guards the documents. Planned in
  [`plan-docs-corrections.md`](plans/plan-docs-corrections.md), approved by the owner on
  2026-12-20; documents only, part by part; it holds nothing up.
- **The VTherm Dashboard's move into VT** (its author, 2026-12-07, discussion #211): no 1.0 is
  planned; the dashboard may be built into Versatile Thermostat; its SDK and hooks stay the
  standard. When it moves, check which version plugins are checked against and widen
  `DASHBOARD_VERSIONS` (`dashboard.py`, today `>=0.3.0-0,<1.0`) before our parts disappear.

## Release plans

- 0.1 — `docs/en/development/plans/plan-0.1.md`
- 0.2 — `docs/en/development/plans/plan-0.2.md`
- 0.2.1 — `docs/en/development/plans/plan-0.2.1.md`: the corrections after the review of 2026-09-24 and the user's
  decisions of 2026-09-25, before the test HA
- 0.2.2 — `docs/en/development/plans/plan-0.2.2.md` (details: `docs/en/development/plans/plan-0.2.2-details.md`): the corrections after the
  review of 2026-09-26 and the user's decisions of 2026-09-26/27; the first version to be
  published (provisional)
- 0.2, step I6 — `docs/en/development/plans/plan-0.2-i6.md`: the setup opens with how the boiler is connected, the
  control mode, the heat source and the boiler type (the user's decisions of 2026-10-08 and
  2026-10-09)
- 0.2, step G11 — `docs/en/development/plans/plan-0.2-g11.md`: the comfort correction on by default, the curve's
  room temperature Auto or Manual, the long-run rule and the window guard (the user's decisions
  of 2026-10-10)
- 0.2, step I7 — `docs/en/development/plans/plan-0.2-i7.md`: the setup and the options move through a menu of
  sections, saved once at the end, as in Versatile Thermostat (the user's decisions of
  2026-10-10)
- 0.2, step I8 — `docs/en/development/plans/plan-0.2-i8.md`: a boiler plugin, one form per menu item — what belongs
  to rooms and zones goes, circuits and the control chain become menu items, texts short and
  plain (the user's decisions of 2026-10-10)
- 0.2, step I10 — `docs/en/development/plans/plan-0.2-i10.md`: the Smart Boiler page in the sidebar and
  the same parts as cards, changing the curve from the page with the settings' checks (the user's
  decisions of 2026-11-18)
- 0.2, step I11 — `docs/en/development/plans/plan-0.2-i11.md`: control switched on and off only
  by an administrator in the plugin's settings, and by automations; the Control switch becomes a
  state shown (the user's decisions of 2026-11-22, after J4's F19)
- 0.2, step I12 — `docs/en/development/plans/plan-0.2-i12.md`: VT integration only through
  `vtherm_api`; VT's central boiler decides whether to heat, through a helper the plugin follows;
  no learning pauses, water interface or frost protection of the plugin's; the rooms from VT; VT
  10.6.5 the oldest supported (the user's decisions of 2026-11-24 and 2026-11-25)
- 0.2, step I13 — `docs/en/development/plans/plan-0.2-i13.md`: the corrections from the
  literature — "Gives no heat" only while a room is withheld heat, the boiler link without
  chatter, the comfort correction's pace, the building's range and the verdict, the monitor's
  figures, a restart pause (tried, not built), the modulation cap (opt-in), a longer outdoor mean
  for heavy houses, the documents (the user's decision of 2026-11-26)
- 0.2, step I14 — `docs/en/development/plans/plan-0.2-i14.md`: the corrections after the owner's
  first configuration of the beta — underfloor heating without a mixer asked directly, °F read
  safely, the modulation cap gone for good; the setup in two parts and plainer forms; thermostats
  VT's central boiler leaves out on purpose; the curve by slope and shift, its numbers on the
  Smart Boiler page, Home Assistant's units; the monitor's judgements without settings, the boiler
  stopping once the rooms are warm, the boiler's states on the page; hot water as the boiler does
  it; the plugin's memory (the owner's decisions of 2026-11-29/30; its first part released as
  0.2.3-beta.2, the rest as 0.2.3-beta.3, before the device templates)
- 0.2, step I15 — `docs/en/development/plans/plan-0.2-i15.md`: the settings and the Smart Boiler page
  after the owner's look at the beta — the boiler's signals in panels, the Boiler section and the
  freshness limits gone, the level of detail first, every screen its state first, short texts, a
  diagnostic screen instead of the verdict, the schematic's pumps, the curve with control off, the
  test pack's fixes (the owner's decisions of 2026-11-30, before the device templates)
- 0.2, step I16 — `docs/en/development/plans/plan-0.2-i16.md`: why the boiler did it — the long
  burn's rule put right after the analysis of real runs, the evidence of an event in the journal,
  frequent starts by their trigger with VT's thresholds, the zones that cannot call the boiler by
  themselves (the owner's decisions of 2026-12-01)
- 0.2, step I17 — `docs/en/development/plans/plan-0.2-i17.md`: the fixes after the full J4 on
  `qas` 9924a54 — VT's "off" followed after 2 min, the outdoor check after a units switch, a
  "Control on" saved past a blocker, an early step-aside, the test pack (the owner's decision of
  2026-12-03); I15, I16 and I17 released as 0.2.3-beta.4
- 0.2, step I18 — `docs/en/development/plans/plan-0.2-i18.md`: time ranges on the Burner tab and
  the Overview — the last 24 h, today, yesterday, 7 days and a range of one's own within 8 days,
  bars day by day over several days (the owner's decisions of 2026-12-05); released as
  0.2.3-beta.5 with the device templates T3–T11
- 0.2, step I19 — `docs/en/development/plans/plan-0.2-i19.md`: wrong, missing and mixed-up input,
  everywhere — the rule for every input boundary, the plugin's fixes where it does not handle a case
  (a heating target that is the hot-water control, a stuck hot-water signal, MQTT payloads, a frozen
  room, the options saved over a change), the tests that pin the rest (the owner, 2026-12-05/06); released as 0.2.3-beta.6
- 0.2, step I20 — `docs/en/development/plans/plan-0.2-i20.md`: what the monitor says, after the
  owner's real data — a stop is the boiler resting, breaks by cause and outdoor temperature, one
  cause per long burn, humidity as a hint, a complete journal, the curve's lower limit renamed, the
  quiet thermometer named where it matters (the owner's decisions of 2026-12-06); released as
  0.2.3-beta.6
- 0.2, step I21 — `docs/en/development/plans/plan-0.2-i21.md`: SmartPI 1.0's new inputs — the
  guide recommends its hot-water heating with the circuit's flow as the water sensor, says what
  it does with "Gives no heat", warns off the 0.6.x automation, gives a template for monitoring
  only; VT's activation delay no longer "Gives no heat" (the owner's decisions of 2026-12-08);
  released as 0.2.3-beta.6
- 0.2, step I22 — `docs/en/development/plans/plan-0.2-i22.md`: "heat now" as a request — a 1 or 0
  from the plugin, the logic in the user's automations, the plugin clearing it once the charge
  starts or a limit passes; the built-in run and the script field removed (the owner's decisions
  of 2026-12-08); the page's fixes after the production check; what control's first run on a real
  boiler showed — a stand-alone gateway keeps "heating off" after the plugin, and the OTGW's MQTT
  route marked as checked on a real boiler after a week; the settings visible to the analyses — the
  journal's "before → after" and a read-only "Settings" tool for AI assistants; built at the
  owner's word; released as 0.2.3-beta.7, I22.16 waiting
- 0.2, step I23 — `docs/en/development/plans/plan-0.2-i23.md`: VT's activation delay while the
  plugin heats — heating goes on through it, after a restart too, so the burner does not stop for
  VT's wait (the owner's decision of 2026-12-08); after I22, at the owner's word; released as
  0.2.3-beta.7
- 0.2, step I24 — `docs/en/development/plans/plan-0.2-i24.md`: repair issues that last — advice
  kept through reloads and restarts with an "Ignore" that holds, one issue per room for the rooms
  that cannot start the boiler alone (the owner's decisions of 2026-12-08); released as
  0.2.3-beta.7
- 0.2, step I25 — `docs/en/development/plans/plan-0.2-i25.md`: a hot-water setpoint put back that
  cannot creep — the plugin tells every end of a request, the guide's example puts back a fixed
  normal value, also after a crash — J4's E5 judged by the gateway, and J4's DB1 for the VTherm
  Dashboard (the owner's decisions of 2026-12-09); released as 0.2.3-beta.7
- 0.2, step I26 — `docs/en/development/plans/plan-0.2-i26.md`: the hold of VT's "off" — never a
  start, only a running burn goes on, and its length picked from the installation's own data,
  with a default (the owner's decisions of 2026-12-09); before 0.2.3's release candidate; released
  as 0.2.3-beta.8
- 0.2, step I27 — `docs/en/development/plans/plan-0.2-i27.md`: the Overview's chart readable on a
  phone — three charts on one time axis (the boiler's water, hot water, the boiler's work), flow
  as a band, fitted axes, the plugin's request named setpoint (the owner's decisions of
  2026-12-09, with the mock-up approved); in the next beta, with I26; released as 0.2.3-beta.8
- 0.2, step I28 — `docs/en/development/plans/plan-0.2-i28.md`: a circuit behind a mixing valve,
  controlled by the plugin — a fixed water or a curve of its own, the boiler's water the highest
  need of the calling circuits, the valve driven through a controller's target or its position
  with the plugin's own loop (the owner's decisions of 2026-12-09); the beta after I26 and I27;
  released with them as 0.2.3-beta.8
- 0.2, step I29 — `docs/en/development/plans/plan-0.2-i29.md`: a mixing circuit shown on every
  view — its own chart and its valve's lane on the last 24 h, a tile, its water and curve in Boiler
  now, its sensor among the signals, its setpoint recorded and named setpoint (the owner's
  decisions of 2026-12-11), with the fixes after J4 on `qas` bdc1a78 (F35, L52, L53, the floor's
  base, MV8, V8); released with I26, I27 and I28 as 0.2.3-beta.8
- 0.2, step I30 — `docs/en/development/plans/plan-0.2-i30.md`: every circuit's supply and return —
  a straight circuit's the boiler's, any other's its own flow and a new return sensor, shown only
  (the owner's decisions of 2026-12-11); released with I26 to I29 as 0.2.3-beta.8
- 0.2, step I31 — `docs/en/development/plans/plan-0.2-i31.md`: before the release candidate — the
  Burner tab's "too few full burns", the alarms' summary naming the check point, I22.16 at the
  owner's word, the Burner tab's cut burns found no fault, F37 (the owner's decisions of
  2026-12-11); after J4 to a3c6d52, F38, the pack's V9, DB1 that only looks (2026-12-12);
  released as 0.2.3-rc.1
- 0.2.5 — `docs/en/development/plans/plan-0.2.5.md`: the fixes before 0.3 (the owner's decisions of
  2026-12-15; the heating curve's axes in `plan-0.2.5-w30.md`, "experimental" removed in
  `plan-0.2.5-experimental.md`, a settings save without a hand-back in `plan-0.2.5-i23-5.md`,
  the legacy modulation-cap release removed in `plan-0.2.5-w18.md`);
  after 0.2.4
- 0.2.6 — `docs/en/development/plans/plan-0.2.6.md`: "Boiler now" drawing the water moving again
  (W35), released as 0.2.6; a release made from `main` with no file changed (W36,
  `docs/en/development/plans/plan-0.2.6-w36.md`; the owner's decisions of 2026-12-17), built
  2026-12-17; and the central heating switched off above an outdoor temperature (W33), a function
  in Smart Boiler itself, domestic hot water as before (the owner's decisions of 2026-12-16),
  built 2026-12-18 (`docs/en/development/plans/plan-0.2.6-w33.md`), released with W36 as 0.2.7
  on 2026-12-19, before 0.3 (the owner, 2026-12-18)
- 0.3 and after — `docs/en/development/plans/plan-0.3.md`: the scope after 0.2.5 gathered — the
  boiler's data (0.3), where the starts come from (0.4), and the later releases —, with the owner's
  decisions, the evidence of the owner's boiler and the open questions (the owner, 2026-12-09,
  reshaped 2026-12-14/15); after 0.2.7
- Device templates, the first plan — `docs/en/development/plans/plan-device-templates.md`: one
  parameter file per boiler device, after the first release (the user's decisions of 2026-11-22);
  replaced by the plan below
- Device templates — `docs/en/development/plans/plan-device-templates-2.md`: the first plan
  brought up to the code — today's behaviour recorded first, then the files take over step by
  step, entities first for devices not known; the testers' survey waits until there are testers
  (the owner's decisions of 2026-11-30)
- The VTherm Dashboard — `docs/en/development/plans/plan-vtherm-dashboard.md`: the plugin in VT's
  dashboard where it is installed — alarms, the boiler now, the installation and the last 24 h on
  its overview, a tab of our own, a widget on each thermostat, the settings — nothing changed where
  it is not; built 2026-12-06/07 (the owner's decisions of 2026-12-06); released as 0.2.3-beta.6
- The boiler's data for AI assistants — `docs/en/development/plans/plan-mcp.md`: seven read-only
  tools in Home Assistant's "Assist" set, as VT does it, offered while one of the plugin's entities
  is exposed to voice assistants (the owner's decisions of 2026-12-07); released as 0.2.3-beta.6
- The look in the VTherm Dashboard and on the Smart Boiler page — `docs/en/development/plans/plan-dashboard-ui.md`:
  two widgets that never showed in the real dashboard (F33), the views' layout, one range picker,
  and the automated tests that render the plugin in the real dashboard 0.3.1 (the owner's
  decisions of 2026-12-07); released as 0.2.3-beta.6
- Boiler now with the installation's drawing — `docs/en/development/plans/plan-dashboard-boiler-now.md`:
  the dashboard's Boiler now and Installation as one card, the drawing beside the boiler's values
  and the circuits with their rooms, stacked on a phone (the owner's decision of 2026-12-07); released as 0.2.3-beta.6
- A bench for the plugin's control — `docs/en/development/plans/plan-bench.md`: versions of the
  control compared on the simulator over many boilers and houses, by rules written before the
  runs, probably in a repository of its own (the owner's request of 2026-12-10); waits for the
  owner's decisions (B0)
- The tests on GitHub, from a work branch to a release —
  `docs/en/development/plans/plan-ci-stages.md`: a work branch per change, `qas` and `main`; the
  whole test set once per change, and a confirmation instead of a second run on the way to `main`;
  `dev` retired (W37; the owner's decisions of 2026-12-19/20); being built, with stops for the
  owner
- The documentation brought in line with the code and with itself —
  `docs/en/development/plans/plan-docs-corrections.md`: wrong and missing statements, history out
  of the current documents, one board of what is done and what is left, the plans' file names, a
  test for the documents (the owner's decisions of 2026-12-20); being built, part by part
