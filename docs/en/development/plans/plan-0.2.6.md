# Plan 0.2.6 — "Boiler now", releases from `main`, and the central heating switched off above an outdoor temperature

Status: gathered on 2026-12-16 from the owner's decisions of that day; brought up to date on
2026-12-18. W35 ("Boiler now") is released as 0.2.6 (2026-12-16). W36, a release made from `main`
with no file changed, was planned, approved and built on 2026-12-17
([`plan-0.2.6-w36.md`](plan-0.2.6-w36.md)) and is in `main`. W33 has a step plan of its own
([`plan-0.2.6-w33.md`](plan-0.2.6-w33.md)), which answered the questions below with the owner (🔒),
approved and built on 2026-12-18; it goes into 0.2.7 beside W36's change to how a release
installs (the owner, 2026-12-18: 0.2.7 is not released for the release change alone). It is built only at the owner's word,
through the flow of `CLAUDE.md`, "Building a step with subagents". History once built: only the ✅
of a finished item is added. What comes after it is in [`plan-0.3.md`](plan-0.3.md), "Releases
after 0.2.5".

Released: 0.2.6 holds W35 alone, prepared on 2026-12-16 from `main` ee92986d (the owner,
2026-12-16: "make the release"). W33 stays planned here, for a release of its own after 0.2.6,
before 0.3.

Released: 0.2.7 holds W33 and W36, tagged by the owner on `main` 2d51c2ba on 2026-12-19 (the
owner, 2026-12-19: "make the release"), after the release candidate 0.2.7-rc.1 of 2026-12-17.

## Start here

1. 0.2.5 and 0.2.6 are released (2026-12-16), and W36 is in `main` (2026-12-17): a release is
   now a tag on `main` and its draft published, its notes the changelog's `[Unreleased]` (CLAUDE.md,
   "How a release is made"). W33 is next, in a release of its own before 0.3.
2. W33 is on the control path and goes against principle 12 as it stands ("What this reverses").
   Write its step plan first, with the owner's answers to W33-D1 … W33-D10, its critique and its
   negative tests.
3. The raw notes, with every file and line checked on 2026-12-16, are in `research/` on the
   owner's machine only (git-ignored): `2026-12-16-0.2.6-outdoor-cutoff.md`.

## The owner's decisions of 2026-12-16

1. **Smart Boiler gets the function**, not a user automation and not the VTherm Fine-Grained
   Demand plugin. The owner's words: "VT seems to have no such setting, everything rests on the
   user's automations; I think it belongs in Smart Boiler."
2. **Only the central heating** is switched off above the threshold: "only central heating;
   domestic hot water should work normally."
3. **A release of its own right after 0.2.5** (0.2.6), before 0.3. 0.2.5 itself is unchanged.

## What this reverses

Each of these is brought in line by W33's step plan and its docs, in English and Polish:

- **Principle 12** (`docs/en/specification/scope.md` §3): "VT decides whether to heat … Beyond
  these holds, nothing the plugin counts or times holds heating off, or on, against VT." The
  cut-off holds central heating off against VT's call above the threshold. It becomes a new,
  named exception of principle 12, with its reason, beside the five there.
- **Scope §7, "How control decides":** "Summer and winter come from VT: the plugin has no summer
  switch of its own." The same sentence is in the user guide (EN "There is no summer switch in the
  plugin", PL "Wtyczka nie ma przełącznika lato/zima").
- **The owner's strike of 2026-10-10**, "summer/winter switching of any kind"
  (`plan-0.2-i8.md` B, item 8; scope §9, "Struck by the user on 2026-10-10"). The owner's
  decision of 2026-12-16 lifts it for this switch only. FC1, the switch from a multi-day forecast,
  stays struck (out of scope, below).
- **0.2.1's removal of the option `summer_threshold`** (`plan-0.2.1.md`, N2;
  `const.py` `REMOVED_CONTROL_OPTIONS`). How the tuple is used: only in `async_migrate_entry`
  (`__init__.py`), for an entry below minor version 2, whose `control` section loses those keys.
  The entry is now at minor version 34, and a test pins the stripping
  (`tests/integration/test_setup.py`, "drops the options that are gone"). The new option gets a
  key of its own. `summer_threshold` stays in `REMOVED_CONTROL_OPTIONS`, so an old stored value
  is never read as the new threshold. Such a value was stored in 0.2.0 and earlier, never
  published, so the user never chose this cut-off with it.
- **Smaller places:** the controller's docstring ("summer or winter act on the zones
  themselves", `core/controller.py` `_want_heat`); scope §11's list of the decisions of
  2026-09-25 ("summer and winter come from VT"), which gets a note, not a rewrite.

## Facts

Verified on 2026-12-16 (file and line in the research note):

- **VT 12.1.1 has no outdoor cut-off.** There is no "summer" in its code or English docs
  (`vendor/versatile_thermostat-12.1.1`). Its central mode (Auto, Stopped, Heat only, Cool only,
  Frost protection) is a select that the user or an automation sets
  (`documentation/en/feature-central-mode.md`). Its auto-start/stop is deprecated in favour of the
  plugin `vtherm_auto_start_stop`. It serves `over_climate` only and works from the room's
  temperature and its slope (`documentation/en/feature-auto-start-stop.md`, lines 4, 12, 31).
- **VT's names:** `PRESET_FROST_PROTECTION = "frost"` (`vtherm_preset.py`);
  `CENTRAL_MODE_FROST_PROTECTION = "Frost protection"`, `CENTRAL_MODE_STOPPED = "Stopped"`,
  `HVAC_OFF_REASON_CENTRAL_MODE = "hvac_off_central_mode"` (`const.py`).
- **The plugin follows VT's "Stopped" at once.** Scope §7; `core/controller.py`
  `stopped_by_central_mode`, `follow_vt`. No hold applies to it, and the circuits' claims on the
  water are cleared (I28.3). The cut-off can act the same way.
- **"Off" on each path is already defined** in the device files
  (`custom_components/vtherm_smart_boiler/device_templates/`):
  - OTGW, through `opentherm_gw` or its firmware over MQTT: `CH=0`, the gateway's flag;
  - EMS-ESP: `selflowtemp` 0, repeated (EMS-ESP's "Force Heating Off");
  - ESPHome OpenTherm, a boiler module or another picked entity: its heating switch off;
  - relay: the relay off.
  Every file declares `dhw.write: none`, and the writers never touch the DHW-enable override
  (`transport/writers.py`).
- **Zone data today:** the plugin reads no room's preset (`core/readings.py` `ZoneState`). It
  reads `central_off` from VT's `hvac_off_reason`. A VT frost call cannot be told apart yet.
- **The outdoor temperature:** the effective value is the lower of the current reading and its
  moving mean (3 h; 12 h with an underfloor room), kept across a restart (`core/curve.py`). Its
  sources are `sensor`, `weather`, `held` (1 h), `average_24h` and `cold_day`. A sensor found
  stuck, one deviating from the weather entity, and an indoor sensor picked as outdoor each have
  a check (scope §7; `core/plausibility.py`).
- **The monitor's heating threshold** (`core/parameters.py`): 5–22 °C, default 15 °C, measured
  by regression. It counts degree-days and is never used for control.
- **"Boiler gives no heat"** (I12.9, `core/boiler_call.py` `NoHeatReason`): one house-wide
  signal that the user picks in SmartPI's "heating unavailable" input.
- **No switch entities:** I11 moved control into the plugin's settings (`plan-0.2-i11.md`). The
  plugin's platforms are sensor, binary_sensor and button; `switch` is retired (`__init__.py`).
  Automations use the admin-only `set_control` action.
- **A failed outdoor sensor stopping all heating** is a known user complaint (CLAUDE.md, "User
  needs").
- **The literature on summer switches** (local, `research/literature/`; references to add to
  `literature.md` when built):
  - EN 12098-1:2022, §3.14, defines a "summer/winter switch function": the heating switched on
    or off "depending on a function of the outside air temperature". Its clauses 6.6.2 and 7.9 are
    not in the free preview.
  - Danfoss ECL Comfort A231/A331, "Summer, cut-out" 1x179: off above the set value. Back on once
    the actual and the filtered outdoor temperature are both below it. Factory value 20 °C, range
    OFF or 1–50 °C.
  - Honeywell SDC, §4.2.3.4: off on the averaged and current temperature. Back on 1 K beyond the
    value. The cut-off is undone on an outdoor-sensor defect and while frost protection is
    active. Factory value 20 °C.
  - Vaillant VRC 720, "AT-Abschaltgrenze": 21 °C with a boiler, 16 °C with a heat pump. Its own
    frost protection starts below 4 °C outdoors held for 4 h.
  - Remeha Tzerra Ace, AP073: 10–30 °C, default 22 °C. AP074: "central heating off, hot water
    stays on".
  - Siemens RVL470 (read online): ECO limits with a 1 K switching difference, on the actual,
    composite or attenuated outdoor temperature.

Assumed, for the step plan to check:

- VT's thermostat object, as `vtherm_api` hands it, gives the room's preset (`preset_mode`).
  This has not been checked against `vtherm_api` 0.14.1 or VT 12.1.1.
- Hot water is unaffected on EMS-ESP by `selflowtemp` 0, and on a relay at the thermostat
  terminals. EMS-ESP's documents say only that "the heating remains off". Some boilers on a relay
  may tie hot water to the contact. Either way it is the same "off" VT's own "off" gets today.
- VT's Auto-TPI may learn from cycles that got no heat. VT's central boiler stays "on" while the
  cut-off holds it, and Auto-TPI skips learning only while that boiler is off (CLAUDE.md). This is
  inferred, not seen.

## W33 The central heating held off above an outdoor temperature

What it does, in one sentence: above a threshold the user sets, the plugin holds central heating
off whatever VT calls. Hot water works as before, and VT's frost protection still heats.

Each question below is the owner's (🔒) in the step plan. The recommendation comes first. The
cautious default is the one that fails towards heat.

### W33-D1 🔒 How heating is held off on each path

- **(a) Recommended: as VT's "off" today.** The plugin sends the same command the path's device
  file defines, with its keep-alives, so the cut-off adds no new kind of write. Nothing is held:
  the cut-off ends the "off" hold and the hold through VT's activation delay at once, as "Stopped"
  does (I12.23, I23). Through a gateway with an OpenTherm thermostat, `CH=0` also masks the
  thermostat's call, as VT's "off" does now.
- (b) A hand-back. Rejected: with a thermostat, the boiler would go back to it and heat.
- (c) The boiler's own summer mode. Rejected: it is a write to the boiler's persistent memory,
  and not every path has it.
- **Monitoring only, or control off:** nothing is written. Recommended: the option may still be
  set. The form says it acts only while control runs. The Control state shows "would hold
  heating off" with the reason. No Repairs notice. Once handed back to a thermostat or to the
  boiler's own control, the cut-off does not act.

### W33-D2 🔒 The threshold, its hysteresis and the reading

- **Off by default** (principle 11, opt-in). Once switched on, it is pre-filled at **20 °C**,
  Danfoss's and Honeywell's factory value; Vaillant uses 21 °C and Remeha 22 °C. Range
  10–30 °C, as Remeha's. It is stored in °C and shown in °F where Home Assistant uses °F, as the
  other temperature fields are. Its own key, for example `outdoor_cutoff` (the name is set in the
  step plan), in the control section. The monitor's measured heating threshold is shown beside
  it as a hint, never applied (principles 8 and 13).
- **The reading. Recommended (a): the plugin's effective outdoor temperature.** It is the lower
  of the current reading and its mean, so "above the threshold" needs both to be above:
  Honeywell's slow-rise rule, and Danfoss's filter. A sunny hour alone cuts nothing. The cut-off
  starts when the effective value is above the threshold. It ends when the value falls to the
  threshold − 1 K or below. Since that value is the lower of the two, heating comes back as soon
  as either the reading or its mean falls, sooner than Danfoss or Siemens, on the side of heat.
  The hysteresis is fixed at 1 K, as Siemens and Honeywell use; it is not an option.
- (b) A separate 24-hour mean, as Honeywell's "averaged". It switches off later and adds a
  second mean to the plugin.
- (c) The current reading alone. Rejected: a warm afternoon would cut off.

### W33-D3 🔒 A wrong or missing outdoor reading

- **Recommended: the cut-off acts only on a live reading**, from the `sensor` or `weather`
  source. While the source is `held`, `average_24h` or `cold_day`, it is released at once:
  heating follows VT, as Honeywell undoes its cut-off on a sensor defect. A missing, stale,
  unavailable or out-of-range reading counts as missing, by the plugin's existing freshness and
  plausibility rules. A reading in the wrong unit is converted, or refused where the unit is not
  stated (I14.2).
- **It is also released while a check doubts the sensor:** stuck, deviating from the weather
  entity, or an indoor sensor picked as outdoor. Such a sensor reads warm while the house is
  cold, and the cut-off would leave every room cold.
- The message: the Control state names why the cut-off is released. The journal records it. The
  existing outdoor repair (after 15 min without a reading) stays as it is.

### W33-D4 🔒 Frost protection

- **Recommended (a): a frost call passes through.** Frost protection is VT's (I12, decision 4).
  A call passes where it comes from a room at VT's frost preset (`frost`), or under VT's central
  mode "Frost protection". Honeywell undoes its cut-off while frost protection is active. This
  needs the room's preset read through `vtherm_api` (assumed above), and the step plan checks it.
- **(b) Recommended too: a room guard.** The cut-off is released while a trusted room (I12,
  decision 8) reads below an absolute floor. This covers a warm-reading sensor that no check
  caught, with no weather entity. The floor's value comes from the literature in the step plan
  (provisional, K4). It is a floor of temperature, not a gap to the room's setpoint: a morning
  setback would release a gap every day.
- Cautious default: both on, with no option to turn either off.

### W33-D5 🔒 Hot water on each path

- **Recommended: unaffected, because the write is the one VT's "off" already gets.** Checked per
  path in the step plan:
  - OTGW: `CH=0` is the CH-enable bit, apart from DHW enable, which the plugin never touches.
  - EMS-ESP: `selflowtemp` 0 sets the heating's flow (assumed above).
  - ESPHome: its `ch_enable` switch, apart from its hot-water switch.
  - A relay at the thermostat terminals: boiler-dependent (assumed above).
- The user guide says that hot water works as it does when VT says "off". It names the relay case.

### W33-D6 🔒 What the user sees

- **Control state:** mode idle, with a new reason (for example `outdoor_cutoff`), the threshold,
  the reading used and since when. A new value of "boiler gives no heat" says it too, so SmartPI's
  "heating unavailable" counts no power while VT calls.
- **The Overview and "Boiler now":** "called — held off above X °C", not "the burner waits"
  (W31).
- **The journal:** one entry where the cut-off starts and one where it ends, with the reading.
  A release because of a doubted reading or a frost call gets its own entry.
- **No switch entity.** I11 put control into the settings, and an entity any user can flip is
  what I11 removed. Recommended: the setting, an admin-only action for automations (as
  `set_control`), and a binary sensor "Outdoor cut-off active".
- **Diagnostics and the AI assistants' Settings tool:** the option, the state and the reading.
- **The VTherm Dashboard:** the same reason and text as the page.
- **The monitor's analyses** treat the cut-off's hours as no heat asked of the boiler. They must
  not show as rooms calling without a rest (principle 14), a start's cause, "no sign the boiler
  heats", or a gap in the measured heating threshold's fit.

### W33-D7 🔒 Interactions

- **VT's holds and activation delay:** ended at once by the cut-off, never started under it. At
  its end, VT's "on" applies at once: VT's delay was waited when its helper went on.
- **The lowest water temperature, and the water's target:** as at VT's "off" today.
- **Mixing valves and their pumps:** the circuits' claims are cleared, as at "Stopped" (I28.3).
  The step plan says what each valve's drive does then.
- **The boiler pump's overrun:** the boiler's own, after heating goes off. W9 stays later.
- **A circuit run by other automation asking (I8, F3):** recommended, held too, since it is
  central heating. The alternative is to let it pass.
- **A restart, or a settings save under I23.5's carry:** the cut-off is worked out anew at each
  step from the reading. Its mean is kept across a restart (I12.22). There is no stored latch.
  Inside the 1 K band after a restart, the cut-off starts released (towards heat). The option is
  not among the values a carry compares: a changed threshold does not force a hand-back. The
  recognition period keeps its last command as today.
- **VT's Auto-TPI** may learn from cycles that got no heat (assumed above). The user guide warns
  Auto-TPI users, and the step plan asks whether more is needed.

### W33-D8 The negative tests (at every input boundary, at control's level)

- **The outdoor entity:**
  - unavailable, unknown, stale, not a number, NaN;
  - in °F, without a unit, out of range;
  - the sensor and the weather entity swapped or contradicting;
  - an indoor sensor picked as outdoor.
  Each releases the cut-off: heating follows VT, and the reason is shown.
- **The option:**
  - out of range, NaN, a string;
  - missing (the cut-off stays off);
  - an old `summer_threshold` stored at minor version 1 (stripped, the cut-off off);
  - a stray `summer_threshold` at the current version (never read).
- **Crossing the threshold:**
  - up, down, and back and forth inside the 1 K band: no toggling at each step;
  - a cold dip while cut off: heating back at once.
- **Restarts and saves:**
  - a restart above the threshold;
  - a restart inside the band;
  - a save that changes the threshold while control heats.
- **VT and the rooms:**
  - VT's frost preset, or its central mode "Frost protection", calling above the threshold:
    heating;
  - "Stopped" and the cut-off together;
  - the room guard's floor crossed.
- **Every path** (OTGW service and MQTT, EMS-ESP, ESPHome, entity, relay): the "off" written is
  the path's usual one, nothing is written to hot water, and there is no write in monitoring.

### W33-D9 J4

- **No scenario today** exercises a cut-off, so none is named.
- **The simulator can bring each situation about.** Its outdoor temperature is set by
  `boiler_sim.set_outdoor` (−40 to 40 °C; the weather entity reads it + 0.5 K). The outdoor and
  weather signals fail through `fail_signal`. A room calls through `set_room_temperature`. VT's
  central mode is a select in `devenv/j4/run.py`, and a preset is set through `r.ha.call`.
  `forget_control_memory` restarts the outdoor mean at the current reading, so the cut-off can
  start without waiting hours.
- **To add (the main session writes `devenv/j4/`):** one scenario file with these steps:
  1. above the threshold with a room calling: no heat, and the reason shown;
  2. below threshold − 1 K: heat at once;
  3. both outdoor signals failed: heat;
  4. "Frost protection" with a cold room: heat;
  5. a restart above the threshold.
- Nothing is missing from `sim/` for these.

### W33-D10 The docs to change when built (EN and PL alike)

- **Scope:** principle 11's list of the user's choices; principle 12's new exception; §7's
  summer bullet and the missing-data rule; §9's strike of 2026-10-10; §11's note.
- **The user guide:** the summer sentence, the option and its risks, hot water per path,
  Auto-TPI, and what the page shows.
- **The rest:** `technical.md`; the README pair; `literature.md` (the six references above);
  the changelog under `[Unreleased]`. A docs writer also updates `docs/en/development/plan.md`
  and its Polish twin.

## W35 ✅ "Boiler now": the water drawn moving again

The owner, 2026-12-16, after 0.2.5 on the owner's installation: "we must restore the
visualisation (the valve changes colour, the white lines run)". 0.2.5's W31 draws water moving
only while a pump signal the user picked says a pump runs (`frontend/src/boiler-now.ts`:
`heatingMoving`, `tankMoving` and each circuit's `moving` need `pump_running` "on"). Without that
signal, nothing moves: no white dashes, no green port on the three-way valve, no green pump. The
legend says to pick one. Most installations have no such signal; the owner's OpenTherm Gateway
gives none (W31: neither OpenTherm's CH mode nor EMS-ESP's `heatingactive` says the pump runs).

### W35-D1 ✅ When the water is drawn moving (the owner's decision, 2026-12-16)

The owner: "the drawing may show the flow while the boiler heats, from the heads that call; where
there is a pump entity, it is used as well to tell whether the water flows, not instead."

- **No pump signal picked** (`pump_running` "none"): the boiler's water is drawn moving while
  the burner burns: to the heating side while it burns for heating (burner "heating"), to the
  tank while it heats hot water (burner "hot_water"). The three-way valve's port on that side
  and the boiler's pump turn green, and the white dashes run.
- **Into a circuit, and into each branch of one feeding both,** the water still goes only where a
  room device there is open, as the plugin counts the rooms (W31, unchanged). The boiler's own
  pipes move while the burner burns for heating even where no room device the plugin sees is
  open: the water goes through the boiler, its way beyond not known.
- **A pump signal picked** is used as well, as in 0.2.5: on, the water moves as the signal says,
  also with the flame out (a pump running on after a burn, "flows" and "bypass"); off, nothing
  is drawn moving, the flame burning or not; not known (unreadable, stale, shared), nothing is
  drawn moving.
- **Nothing else changes:** the colours (heated only while the burner burns for heating, W31),
  the states and their words, the call not drawn as heating, and every value written to the
  boiler. The page only reads.
- **The legend** no longer says that no water is drawn moving. Without a pump signal it says that
  the water is drawn moving while the burner burns, and that a pump signal also shows the water
  moving after a burn. The **Pump running** signal's description says the same.
- **After a burn** (the owner, 2026-12-16: "with no pump, we draw only while the boiler
  burns; with a pump, no problem"): with no pump signal, the drawing stops as the flame goes out,
  though the boiler's pump may still run on. A set overrun time is not drawn; it waits for W9.
  With a pump signal, its overrun is drawn as the signal says.
- Rejected: moving whenever the plugin's "Heat call" is on (before 0.2.5). VT can call with the
  burner off for minutes (W31's case, 290 W against 200 W with no room open).

### W35-D2 Tests and J4

- vitest:
  - no pump signal, with the flame on for heating, on for hot water, off, unknown and stale;
  - a pump signal on, off, unknown;
  - the three-way valve's ports;
  - a branch open, closed or unknown;
  - a past moment from the history.
- Playwright: the page and the VTherm Dashboard's "Boiler now" draw the dashes and the green
  ports while the burner burns.
- J4: DB1 mounts "Boiler now" in a real browser. It checks that it draws, not what it shows.

### W35-D3 The docs to change when built (EN and PL alike)

- The user guide's "Boiler now" and the **Pump running** signal's text.
- The changelog's `[Unreleased]`.
- The README pictures, retaken by the testing session.

## W36 A release made from `main` with no file changed (the SmartPI model) ✅

The owner's decisions of 2026-12-16/17: the owner pushes the tag on `main`; the workflow writes the
tag's version into the zip's `manifest.json` and drafts the release with the zip; the owner
publishes. The repository's manifest holds `0.0.0`; `hacs.json` installs the release's zip; the
notes come from the changelog's `[Unreleased]`, and the bookkeeping is filed in `dev` after the
release; the README and the user guide name no version; releases are mutable. Not on the control
path. Its step plan, approved by the owner on 2026-12-17 with its five questions answered, is
[`plan-0.2.6-w36.md`](plan-0.2.6-w36.md). It ships in no release of its own: the first tag after it
uses the new flow.

## Out of scope

- A switch from the forecast (FC1, still struck), and learning or applying the threshold by
  itself (the advisor, later).
- A threshold per circuit (with any circuit layout, later).
- Any write to the boiler's own summer mode or to hot water.
- Exercising the pumps and valves during a long cut-off, as Honeywell does. That is the boiler's
  own, and W9's.
