# Plan 0.2, step I22 — "Heat now" as a request, and the page's fixes after the production check

Status: planned 2026-12-08 with the owner's decisions of the same day; built the same day at
the owner's word by agents A–E side by side, then F, and the main session, in one pull request
to `dev`, I22.21 added the same day. I22.16 waits until 2026-12-15 and the owner's word. History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-09).** 0.2.3-beta.7 is the plugin's code of `qas` 7834ab2 with only the version changed: I22 (without I22.16, which waits), I23, I24 and I25; its J4 the testing session's codes y, z and aa (#444).

## Before building

- **I22.0 ✅ The tools** (the owner's decision of 2026-12-08). Parts 1, 2 and 4 rebuild the page.
  `frontend/package.json` (`engines`), `scripts/bootstrap_node.sh` and `.github/workflows/tests.yml` pin Node 24.22.3. The main
  checkout's `.tools/node` held 24.21.0 on 2026-12-08, so `npm ci` refuses there; a worktree
  had its own 24.22.3.
  - The building session sets up Node 24.22.3 and the Python environment in its own worktree
    (`scripts/bootstrap_node.sh` and the project's other bootstrap steps, consented 2026-09-24
    and 2026-11-18). The shared `.tools/` in the main checkout stays as it is: other sessions
    use it.
  - Each pull request built so says it in a section for the testing session: the tools it was
    built with; that the main checkout's `.tools/node` is older, so `npm ci` refuses there; that
    a deploy takes the page's bundle from the repository and needs no Node.
  - Pass `npm_config_logs_dir` inside the project (`.tmp/`): an `npm` that fails early writes
    its log to `~/.npm/_logs`, outside it.
  - Build the page only where `frontend/node_modules` is a real folder: a linked one breaks CI's
    bundle check.
- **How it is built** (the owner, 2026-12-08: several agents at once; started only at the owner's
  word). One agent per area of files, each in its own worktree on its own branch, as `CLAUDE.md`
  says; the main session reviews each, merges the branches, rebuilds the page and runs the full
  checks before one pull request.
  - First, the main session writes down the shapes the parts share: what the page receives about
    the hot-water request and its outcome, and what the "Settings" tool answers. The page and the
    backend are then built side by side.
  - A: the hot-water request on the backend (I22.1, I22.2, I22.4), and alone `__init__.py`; the
    others send it what they need there.
  - B: the page (I22.3, and part 2's page texts: I22.8, I22.9, I22.10, I22.12, I22.14).
  - C1: the analyses (I22.9's backend value, I22.10, I22.11, I22.12, I22.13, I22.14).
  - C2: a restart of the boiler's interface (I22.19's restart part).
  - D: the settings and the journal (I22.18, I22.19, I22.20), and alone `config_flow.py` and
    `llm.py`, including part 1's changes there.
  - E: the repair for rooms that cannot call (I22.17).
  - F, once the code is merged: the documentation and J4 (I22.6, I22.7, I22.15).
  - Each agent adds only its own translation keys; the main session merges the files key by key.
  - Only the main session builds the page; the agents link its tools for their tests.

## Shared shapes (written before the agents start)

What one agent builds and another reads. Each agent builds its side to these; the main session
checks both sides when it merges.

**The hot-water request** (A builds; B and D read).
- `core/hot_water_request.py` holds the rule (pure). The runner is `coordinator.hot_water_request`
  with `view(now) -> dict` and `async_request() -> str | None` (the refusal's code, or `None`
  once a request is on).
- The view: `available` (the boiler type heats hot water), `on`, `asked_at`, `until` (Unix
  seconds or `null`), `limit_s` (300), `refusal` (why a press would be refused now: `null`,
  `no_hot_water`, `already_on`, `charging`), `last` (`null`, or `asked_at`, `ended_at`,
  `outcome` — `charge_started`, `no_charge`, `unknown`, `cut_by_stop` — and `charge_at`).
- WebSocket: `vtherm_smart_boiler/hot_water_request` answers the view;
  `vtherm_smart_boiler/hot_water_request/start` (an administrator) answers `refused` (a code or
  `null`) with the view. The `heat_now` commands go. Without a running entry, both answer
  `not_running` as the other commands do.
- Entities: the binary sensor `hot_water_request` and the button `heat_hot_water_now` (their
  translation keys), only where the boiler type heats hot water.
- The action `heat_hot_water_now` takes no field; a refusal is a `ServiceValidationError` with
  the translation key `hot_water_request_<code>`; a person needs an administrator.
- Journal: `hot_water_request` at the press; `hot_water_request_end` with `cause` the outcome,
  `since` the press and `duration` the seconds to the charge's start (`null` without one).

**The diagnosis's method and spans** (C1 builds; B reads), on the diagnosis sensor's attributes.
- `starts_method`: `plain` or `season`.
- `provisional_cause`: `null`, `days_without_bands`, `season_not_seen` or `too_few_days`.
- `days_read_back`: the kept days before `monitoring_since`.
- In the reasons: `mean_return_days` beside `mean_return`, and `triggers_days` beside
  `triggers`. `window_days`, `season_days` and the breaks' `span_h` stay.
- The installation answer adds `boiler.condensing_return` (°C, the heat source's).

**A restart of the boiler's interface** (C2 builds; B renders).
- Journal kind `interface_restart`: `at` when the restart indicator rose; `duration` the seconds
  until control sent its commands again (`null` while not controlling).
- The breaks' bands and the starts by trigger get the cause `interface_restart`, apart from
  Home Assistant's `restart`.

**What a settings save changed** (D builds; B renders).
- The `settings` journal entry adds `changes`: a list of `field` (`<section>.<key>`), `before`,
  `after`, `unit` and `redacted`.
  - Entities appear as their IDs.
  - The MQTT top topic and node have `redacted: true`, with `before` and `after` `null`.
- The same in the store, the page's answer and the diagnostics. The **Journal** tool names an
  entity only where it is exposed to the assistant asking.

**The "Settings" tool** (D alone), `vtherm_smart_boiler__settings`: its shape is D's. **The
repair for rooms that cannot call** (E alone): the issue `rooms_cannot_call`, with `rooms`,
`waited`, `threshold` and `power` in its text.

**Who owns which files.**
- A: `core/hot_water_request.py`, `hot_water_request.py` (new); `core/heat_now.py`,
  `heat_now.py` (removed); `__init__.py`; the heat-now and request commands in
  `websocket_api.py`; `binary_sensor.py`; `button.py`; `services.yaml`.
- B: `frontend/src/`, `frontend/e2e/`, the page's translations. Never the built bundle: the main
  session builds it.
- C1: `core/daily.py`, `core/season.py`, `core/metrics.py`, `core/diagnosis.py`,
  `core/report.py`; the diagnosis's attributes in `sensor.py`; `installation_view` in
  `websocket_api.py`.
- C2: `control.py` (the restart indicator), `core/breaks.py`, `core/starts.py`.
- D: `config_flow.py`, `llm.py`, `core/journal.py`, `journal.py`, `diagnostics.py`.
- E: `core/zone_call.py`, `repairs.py`.
- F: the documentation, `CHANGELOG.md`, `devenv/`, `sim/`.

**Shared files.** `coordinator.py`, `const.py`, `translations/*.json`, and A's and C2's journal
kinds in `core/journal.py`. Each agent only adds, in a block of its own, and removes nothing
another may use (`DHW_HEAT_NOW` stays in `const.py` until the merge). Each agent lists the
shared lines it touched; the main session merges them.

## Where this comes from

- **Part 1.** On 2026-12-08 the owner set up the Boiler page's **Hot water** tile on a real
  installation. "Heat hot water now" ran the owner's own script and showed nothing after the press.
  The plugin's built-in run (I14.21) raises the setpoint by the switch-on difference + 1 K and puts
  it back. That fits a boiler that charges when the tank falls below its setpoint, through an
  entity that holds a setpoint. Each interface does this its own way, and a gateway keeps every
  write in memory that wears. The owner asked for one universal way: a 1 or 0 from the plugin,
  the logic in the user's automations.
- **Part 2.** A session with read access to the owner's Home Assistant recounted the Burner tab
  and the diagnosis from the plugin's stores and raw series
  (`research/2026-12-08-production-values-check.md`, git-ignored). Every Burner tab figure matched.
  It found texts that say less, or other, than the figures they stand beside, and one constant that
  is wrong for some fuels. The owner asked for them to be fixed at the owner's word.

## The owner's decisions (2026-12-08)

1. **The plugin clears the request**: once the boiler starts charging, or once a time limit has
   passed without a charge. An automation never has to turn it off, and it never stays on.
2. **The built-in "heat now" goes** (option b): one way only, and nothing written by the plugin to
   hot water.
3. **The field "Your 'heat hot water now' script or button" goes too**: the versions are betas, so
   the cleanup is done at once. A script picked there is started from an automation on the request
   instead; the upgrade note says how.

## Part 1 — "Heat now" as a request

The rule: a press asks; the user's automation acts; the plugin watches what the boiler does and
says so.

- **I22.1 ✅ The request's rule** (`core/`, a pure function, test first). States: off; on, with the
  moment it was asked; and the outcome of the last request — the charge started (when), no charge
  within the limit, or cut short by a stop. A press is refused, with its reason, where:
  - the boiler type heats no hot water;
  - a request is already on;
  - the boiler already charges (**Hot water (DHW) active** on, within its 2-hour rule).

  The request goes off when **Hot water (DHW) active** turns on, or after the limit: 5 minutes
  (the owner, 2026-12-08). Without a hot-water signal it goes off at the limit with the outcome unknown. It
  never comes back on after a restart: it comes back off, the outcome "cut short by a stop". It
  writes nothing to the boiler.
- **I22.2 ✅ The entities and the action.**
  - A binary sensor **Hot water: heat-now request**, on while a request is on, with attributes for
    the moment it was asked and the last outcome. Automations trigger on it.
  - A button **Heat hot water now** of the plugin's device.
  - The action `vtherm_smart_boiler.heat_hot_water_now` makes a request, with the same refusals.

  As today, a person needs an administrator for the action and for the button. All of these exist
  only where the boiler type heats hot water. The journal notes each request and its outcome.
- **I22.3 ✅ The tile.** "Heat hot water now" makes a request. The tile shows it:
  - "asked at 14:35";
  - "charging since 14:36";
  - "no charge within 5 minutes";
  - or the refusal's reason.

  The button is disabled while a request is on. Where the setpoint form is not shown, the tile
  says why: no entity picked to change the setpoint, the entity unavailable, or giving no range.
  The tile no longer stays silent where other actions are shown.
- **I22.4 ✅ What goes.** The built-in run: `heat_now.py` and `core/heat_now.py`, the websocket
  commands `heat_now` and `heat_now/start`, their part of the AI assistants' **Hot water** tool (it
  tells the request instead), the option `dhw_heat_now`, the repair "heat now not returned", their
  translations and tests.

  The options migration drops `dhw_heat_now`. The first start of the new version finishes what the
  old store still owes before the store is deleted, so a raised setpoint is never left behind:
  - where the setpoint entity still shows the raised value, the stored one is written back once
    and checked against the confirmed setpoint;
  - if that fails, a repair names the value to set by hand.
- **I22.5 ✅ Negative tests** at every boundary the change touches (`plan-0.2-i19.md`):
  - the action with arguments, or called by a non-administrator;
  - a press with the hot-water signal unavailable, stale or stuck on;
  - a second press while a request is on;
  - a restart and a reload during a request;
  - an old store that is malformed, from a newer version, or owing a return whose entity is away;
  - the clock moving back during a request.

  Each asserts that nothing is written to the boiler and that a clear reason is given.
- **I22.6 ✅ The documentation** (EN, PL):
  - the user guide's §4.8 rewritten;
  - §13 with automation examples on the request: raising and restoring a setpoint through the
    user's own entity, and an interface's own one-time charge where it has one. Each is checked
    against that interface's documentation when it is written; none names an installation;
  - `scope.md`, `technical.md`, `test-environment.md`;
  - `CHANGELOG.md` [Unreleased], with the upgrade note: move the script into an automation on
    the request; the option and the built-in run are gone.
- **I22.7 ✅ J4's runner.** `devenv/j4/tank.py`: Z1–Z5 test the built-in run and are replaced. The new
  scenarios cover:
  - a request answered by an automation of the bench, then the charge, then the request off;
  - no charge, so the request off at the limit;
  - a restart during a request;
  - an upgrade with a return owed.

  They run only when the owner starts J4.

## Part 2 — The page's fixes after the production check

Each is checked in the code before it is fixed; the report's figures are evidence, not values for
the code. Where a value is wrong by the plugin's own rules, it is a bug: a test first, then the
fix. The texts and their translations change in EN and PL (`frontend/translations/`, and the
plugin's `translations/` where a sensor's attribute says the same), with the user guide (EN, PL)
and `CHANGELOG.md` [Unreleased].

Before the check, the different values were read as weighting: the diagnosis weighted to a season
against the tab's own window. The check showed that no weighting applies yet; the difference is
the window. The texts must say which method applies, never "weighted" as a given.

- **I22.8 ✅ "Burns shown".** The Burner tab's sentence begins "Heating burns only", while its count
  holds hot-water burns and burns begun before the range (`frontend/src/burner-view.ts`, the
  translations' `burner.counted`). The text and the count must say the same.
- **I22.9 ✅ The condensing return on the page.** The tile and the Overview use a fixed 55 °C
  (`frontend/src/burner-view.ts` `tiles()`, `frontend/src/live.ts` `CONDENSING_BELOW`). The
  backend's value for the heat source (`condensing_return_for`) is the one to use. The fixed value
  is wrong for LPG and oil.
- **I22.10 ✅ The diagnosis says which method applies.** The starts are weighted by season only where
  every day of the window kept its bands. A window that still holds days read back before bands
  were kept gives the plain figure. The method then changes without a word on the day those days
  leave the window. The page says which applies, for example "… starts an hour of heating over the
  last 29 days; in the last 24 h: …", both values shown. "Provisional" says its cause: a season
  not yet seen, or too few days.
- **I22.11 ✅ The load share's rounding.** The days keep seconds per whole °C. Readings from 3.5 °C
  then count above a crossover at 3.95 °C, which can raise the share by about 10 points. To be
  checked in `core/`, test first; fixed by the crossover's own band or by sharing the band's
  hours.
- **I22.12 ✅ Each figure names its time.** On the diagnosis card, the starts, short burns, start
  loss and condensing cover the diagnosis's window, while other figures cover other spans:
  - the mean return covers the days that kept it;
  - the starts by trigger cover the days that kept the split;
  - the breaks cover the history's 8 days.

  Each names its span.
- **I22.13 ✅ Small ones.** "Typical burn" takes the lower middle burn of an even count: the page says
  "median", so take the mean of the two middle ones, or say "about". A day's band hours count only
  the burns that started that day.
- **I22.14 ✅ "Monitoring since" beside "days kept".** The diagnosis's header shows the day
  monitoring began beside more days kept, because the days before it were read back from the
  recorder. The header says so.

## Part 3 — After control's first run on a real boiler

From the report of the session with access to the owner's Home Assistant, on the day control was
switched on there (`research/2026-12-08-ha-switch-report.md`, git-ignored). The installation
stays out of the repository; the steps are general.

- **I22.15 ✅ A stand-alone gateway keeps "heating off" after the plugin** (the owner's yes,
  2026-12-08). The safe hand-back turns heating back on only where the boiler returns to a
  thermostat or its own control (`core/hand_back.py`). On a stand-alone gateway it does not, on
  purpose: without a controller the boiler could heat on its own dial with no room asking.
  The gateway keeps `CH=0` through `CS=0` and the override's lapse, until `CH=1` or a reset.
  - So after a hand-back, control switched off or the plugin removed, while heating was off, a
    controller that sends only a setpoint gets no heat.
  - The user guide (EN, PL) says so: §5.2 (what hand-back means), §5.3 (stand-alone), §16
    (removal). The next controller sends "heating on" (`CH=1`; over MQTT `chenable` 1) first,
    or the gateway is restarted; the plugin's "Heating on/off the boiler received" shows which.
  - `CHANGELOG.md` [Unreleased].
- **I22.16 ✅ The OTGW's MQTT route checked on a real boiler** — not before 2026-12-15 (the owner,
  2026-12-08). The route `otgw_mqtt` of the device template `otgw` says `verified: documents`.
  - It becomes `real_device` only once a week under control has passed on a real boiler, with
    the hand-back test and one gateway restart, at the owner's word.
  - `docs/en/specification/device-connections.md` and its Polish twin say the same.
  - With it, a fact the gateway's restart on 2026-12-08 corrected. A stand-alone gateway kept hot
    water allowed (`HW=1`) through its own restart, PIC reset included. The template's
    `dhw.enable_kept_by` for `gateway_standalone` becomes `device`, and `device-connections.md`
    (EN, PL) no longer says "Without a thermostat the gateway does not keep hot water allowed".
    The field drives no code: only the loader validates it.
- **I22.17 ✅ Rooms that can never start the boiler alone** (the owner, 2026-12-08: the repair
  issue).
  - On the owner's installation, underfloor rooms whose power in VT stays below VT's power
    threshold can never make VT's central boiler call on their own. They get heat only while
    another room calls, and their wait added up to hours in a week. The same held before the
    switch: it is VT's configuration, not the plugin's control.
  - The plugin already works it out (the diagnostics' `zones_call`: a room's answer "never",
    its `waiting_s`) and the page names such rooms (the user guide §4.3, "Rooms that cannot
    start the boiler alone").
  - Decided: a repair issue naming the rooms, the time they waited and VT's threshold against
    their power, raised once a room has waited long enough (a value to set when built,
    provisional), gone once they can call. Weighed and not chosen: nothing beyond the page; a
    suggested threshold or power for VT.
  - Negative tests: VT's thresholds unknown or 0; a room's power unknown; a room handed over
    late; both thresholds set.
  - The plugin changes nothing in VT: VT decides whether to heat (I12).
- **I22.18 ✅ The form for an unmixed floor** (the owner's yes, 2026-12-08). A circuit fed straight
  from the boiler that feeds underfloor loops without their own mixer needs its highest water
  temperature. The form only demands a number, so a typical radiator value can end up there.
  - The field's text says what to enter: the floor's limit from its installer or manual, with
    the user guide's §4.10 evidence (EN 1264's surface limits, a typical floor passing 29 °C
    above a supply of about 54 °C).
  - A value above 55 °C (the owner, 2026-12-08) asks for a confirmation that names the risk. Confirmed, it
    is kept: the floor is the user's to judge, and the plugin's limit cuts nothing.
  - Negative tests: the field empty, out of range or not a number; the confirmation not given;
    an older entry holding a high value saved again.

## Part 4 — The settings visible to the analyses

From the session with access to the owner's Home Assistant, 2026-12-08. It could not read the
plugin's settings: they are only in `core.config_entries`, which it must not read, and in the
diagnostics, downloaded by hand. Two fields had to be shown on screenshots. A settings save at
16:52:57 could not be told from Home Assistant: the journal names only the sections that changed
(`core/journal.py` `settings_saved`), not the values. The owner's decisions of 2026-12-08:
entities named only where exposed (1a); the MQTT top topic and node never shown (2a).

- **I22.19 ✅ The journal says what changed** (first: small, and it serves a rollback).
  - A settings save, from the settings or the Boiler page, lists each changed field as "before →
    after", with its unit.
  - The same goes into the diagnostics and the AI assistants' **Journal** tool.
  - An entity is named in the tool only where it is exposed to the assistant asking. Otherwise
    it is "an entity, not exposed", as the **Rooms** tool does.
  - The MQTT top topic and node say only "changed", never their values, as the diagnostics
    redact them.
  - Test first (`core/journal.py`). Negative tests: a save that changes nothing; a field added or
    removed by a migration; a value of the wrong type in the stored options; an entity renamed
    between the two.
  - **A restart of the boiler's interface leaves a trace** (the owner, 2026-12-08, after the
    gateway's restart that day).
    - The restart indicator rising gets a journal entry: the interface restarted, and the
      commands were sent again, with when.
    - The breaks and the starts by cause count the stop it made and the start after it as that
      restart, no longer as another cause. Today the restart cause covers Home Assistant's own
      restarts only.
    - Not chosen: sending the commands at once on the indicator's rise. A gateway restarts
      seldom, and the 26–28 s it took is accepted.
    - Negative tests: the indicator unavailable, going back, jumping by more than one, or rising
      with no change in the read-back.
- **I22.20 ✅ A read-only "Settings" tool for AI assistants.** The settings in force, grouped as
  the settings' menu and the Boiler page:
  - the connection and boiler type;
  - the interface (gateway connection, restart indicator);
  - the signals, role → entity with the signal's state;
  - hot water, faults and safety;
  - the circuits;
  - the control mode and "Control on";
  - the control device and hand-back;
  - return by itself, and the alarm reactions;
  - the curve, the lowest and highest water, the ramp, the decision interval and the comfort
    correction;
  - the link with VT;
  - the building's values.

  Each value comes with its unit, its default and whether it differs from it. Its source is
  "yours", "default" or "measured" (the building's values): a value carried over by a migration is
  not tracked, so it is not told apart. The tool adds the plugin's version and the stored options'
  version.

  Values the plugin reads or works out, not settings, are told with where they come from:
  - VT's thresholds and activation delay, as VT has them;
  - the outdoor time constant, from the circuit's emitters;
  - the curve's bend, a constant;
  - the setpoint used without an outdoor reading;
  - the rooms not counted by VT's central boiler.
  - **Entities:** named only where exposed to the assistant asking (1a); else "set, not exposed".
    The boiler's sensors are read only, so exposing them gives an assistant no control.
  - **The MQTT top topic and node:** only "set" or "empty", and whether the mapped signals'
    entities use the same topics (2a), never the values.
  - It reads only: no tool writes. It follows the other tools' rules (offered while one of the
    plugin's entities is exposed, the answer in the user's language and unit). Negative tests on
    its arguments and on stored options of the wrong shape.
  - The user guide's §4.15 (EN, PL), `technical.md` (EN, PL), `CHANGELOG.md` [Unreleased].

## Part 5 — The comfort correction not offered (the owner, 2026-12-08)

- **I22.21 ✅ The comfort correction cannot be switched on** (the owner's decision of 2026-12-08: it
  does not work as it should). It was off by default since K4 (2026-11-17); now it is not
  offered at all, until the analysis requested that day decides what becomes of it
  (`research/2026-12-08-prompt-comfort-correction-analysis.md`, git-ignored). Re-enabling it is
  the owner's decision after that analysis.
  - One switch, `COMFORT_CORRECTION_OFFERED` in `control_config.py`, read through
    `comfort_correction_offered()`. While it is off, the parsed control has the correction off
    whatever is stored: no rise above the curve, no trim below it.
  - The forms no longer ask for it or its limit, and the step's description says why.
  - The "Reset comfort correction" button and the "correction at its limit" alarm are not created;
    their old registry entries are removed.
  - The page, the AI assistants' tools and the diagnostics tell it as not offered.
  - The migration to minor version 34 turns a stored "on" off and keeps the limit; it does nothing
    once the correction is offered again.
  - The code stays: its tests switch it on through one fixture.
  - J4's Q1, Q5, Q6 and E4 report "not run" while it is not offered.
  - **Gone from every description** (the owner, the same day: it does not meet its aims and may be
    removed or replaced by something else). The user guide, the forms (the step is now "Lowest
    water temperature"), the page and the AI assistants' tools no longer mention it; `scope.md` and
    `technical.md` (EN, PL) keep one note for developers that it is not offered and its code inert;
    `CHANGELOG.md` [Unreleased] says that an entry with it on has it off and that it is no longer
    offered. The diagnostics still tell it, for analyses.

## Release

The next beta comes only at the owner's word. It holds what `dev` has after 0.2.3-beta.6:

- #425: I21.5, the water sensor by circuit;
- #426: I21.4, the real-VT test;
- #427: the page named **Smart Boiler**;
- #428: K4 closed;
- #429 and the pull requests after it: this plan and its notes (documentation only).

The owner decides when; ideally after I22, to close the version's scope (the owner,
2026-12-08). J4 to repeat once deployed:

- for #427, **P3** (`devenv/j4/sidebar.py`, which checks the title), and **by hand (T4)** the
  page's heading and the VTherm Dashboard's tab and Configuration entry, in English and Polish;
- I22's scenarios, once built.

The steps are `CLAUDE.md`'s "How a release is made".

## J4

Part 1: the tank's scenarios (I22.7). Part 2 changes the page and the diagnosis's texts: the page
checks (P2) and the Burner tab's checks, once deployed. A pull request's "J4 impact" names only
what the runner's code shows it can bring about.
