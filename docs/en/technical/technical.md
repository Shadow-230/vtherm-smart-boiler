[Polska wersja](../../pl/technical/technical.md)

# Smart Boiler for Versatile Thermostat — technical documentation

Status: current.

This document describes how the integration is built: its parts, one control step, its
lifecycle, what it stores and how it is tested. What it does for the user is in the
[user guide](../user-guide/user-guide.md); every rule and decision is in [`docs/en/specification/scope.md`](../specification/scope.md).
Abbreviations: Home Assistant (HA), Versatile Thermostat (VT), OpenTherm Gateway (OTGW), Message
Queuing Telemetry Transport (MQTT).

## Contents

1. [Overview](#1-overview)
2. [Repository structure](#2-repository-structure)
3. [Component responsibilities](#3-component-responsibilities)
4. [One control step](#4-one-control-step)
5. [Lifecycle](#5-lifecycle)
6. [Persistent state](#6-persistent-state)
7. [Testing](#7-testing)

## 1. Overview

The integration (domain `vtherm_smart_boiler`) is a plugin of VT. VT's central boiler decides
when the boiler heats, through a helper the plugin follows; the plugin decides how warm the water
is, writes that to the boiler and hands the boiler back on every exit, except a settings save
where the setpoint lapses by itself and control stays on. Three things hold heating back against VT's
call: the outdoor cut-off, the limit of open valves and the least pause after heating (the user
switches the last two on). With the option that holds the last valves open for the pump (W9), a call
from those valves alone gives no heat either. Where VT asks plugins about its boiler (VT 14), the plugin tells VT "no heat" while it holds heating back,
so that VT does not learn from cycles that cannot heat (section 3, "The limit of open valves").

- **Pure logic in `core/`.** Every control and learning law, the monitor's analysis and the
  boiler diagnosis are pure Python with no HA imports — a test parses the imports of `core/` to enforce
  it. The same core runs in the unit tests, in the simulator and in HA.
- **The HA side** around it gathers inputs from the entities the user picked, runs the core on
  timers and state changes, carries out its writes, and publishes sensors, binary sensors,
  switches, buttons and repair issues.
- **`vtherm_link.py` is the only door to zone data.** It reads each zone only through
  `vtherm_api` (the user's rule, 2026-11-24/25; I12.7). The rooms are the thermostats VT hands
  to the plugin's feature manager whose `entry_infos` say VT's central boiler counts them
  (`used_by_controls_central_boiler`; I12.11); the plugin keeps no list of its own. One handed
  over and not counted is no room, and an information repair issue of its own names it. While
  VT holds no thermostat for a room the plugin knew — VT reloading it, or not started yet after
  a restart (the rooms its own store kept) — the room stays, not known, so decision 3's
  recognition period and grace still apply; it goes once VT hands it over not counted, or once
  Home Assistant's registry no longer lists its entity. A zone is matched by its declared
  `entity_id` and named by its declared `name`, the last one while VT holds no thermostat for it
  (kept for this run of Home Assistant). From the thermostat: the room
  temperature and when VT measured it, the target, the mode, whether the zone heats and its
  device is on, and why VT keeps it off (the window only). From its `entry_infos`: its type,
  cycle and devices, whether VT's central boiler counts it, the room's thermometer and window
  sensor, its safety delay (`safety_delay_min`; a measurement older than that names the room,
  with its age, in the long burn's why — no repair issue — and never leaves the room out — a flat
  reading may be a saturated room; I19.5, I20.7, `core/quiet_thermometer.py`), and VT's central
  boiler settings. From
  VT's calls on the manager: the zone counts as
  started from VT's first `refresh_state`, and its duty and valve opening are what VT's power
  hook last said VT applied. A zone whose thermostat VT has not handed over is not known; nothing
  of VT's climate entity stands in for it. The rooms' history is what it read, kept by the
  plugin itself (see [Persistent state](#6-persistent-state)); nothing of VT's climates goes into
  it. Nothing of VT's climate entities is read, nor VT's central mode. What it takes from Home
  Assistant about VT is Home Assistant's information, not VT's data: whether VT is loaded and its
  version (its integrations and config entries), and its entity registry — whether VT has
  climate entities (the reload repair below) and an entity's area (a circuit's area shortcut).
  It reads nothing of SmartPI. No other module looks up a zone's state by entity name, and a
  test (`tests/test_vt_boundary.py`) lists every place in the integration that reads a state, a
  state's history or a config entry, with whose entity it is: none is VT's, with the one exception below.
- **What the analyses read beyond that** (I16, the owner's decisions of 2026-12-01). From each
  thermostat's `entry_infos`, for the analyses and the advice only: the device power and its unit
  (`device_power`, `power_unit`), the entities it drives (`underlying_entity_ids`), its type
  (`thermostat_type`), its auto regulation mode (`auto_regulation_mode`), its minimal activation
  delay (`minimal_activation_delay`) and, from the central entry's part of it, the central
  boiler's activation delay (`central_boiler_activation_delay_sec`). They give each room's load
  and its place in VT's rule (`ZoneLoad`, `core/zone_call.py`) and the wait VT adds before a
  call (`core/starts.py`). The activation delay also counts in control: it bounds how long
  heating the plugin applied goes on while VT waits that delay (I23, `core/controller.py`), and
  it is taken off each return in the samples of the hold of VT's "off" — not known, the hold
  keeps its default (I26.2). The window of a room is read from VT holding the zone off
  (`hvac_off_reason`), from VT's automatic window detection (its event) and from the window sensor
  its `entry_infos` names — the user's own device, whose state is read from Home Assistant, as
  its last change tells since when it is open. **The exception:** VT's two central-boiler
  thresholds (devices, power) are read from the `number` entities the user picks in **Link with
  Versatile Thermostat** (I14.12), because `vtherm_api` 0.13.1 carries neither them nor a window
  state. They feed the analyses and the advice only (`core/zone_call.py`, `core/starts.py`),
  never control. `read_vt_thresholds` reads each as the running VT judges it: the device count
  as VT's `int()` of the value; the power threshold in watts from the value in its unit, with its
  fractional part from VT 13 (and where VT's version is not known), and as VT's `int()` of it
  before — so 1.5 kW is 1500 W on VT 13 and 1000 W on VT 12, and 0.8 kW is 800 W and 0 (off).
  A request to VT's author for both in the API was drafted and never sent; if VT's API ever
  carries them, the exception goes.
- **Zone Boiler Demand's heat call, for showing only.** Where its plugin has a config entry that
  is not disabled, `vtherm_link.read_zone_boiler_demand` reads the state and attributes of its
  heat call entity, found in the entity registry by platform and unique id, and
  `core/zone_boiler_demand.demand_now` sorts them into three cases: it decides (its attribute
  `control` is `active` and the state is on or off), it does not decide now (`control` is another
  known code, or `active` with the state unknown), or its answer cannot be read (no entity, a
  state or `control` that is not known, or an `answer` that contradicts the state). The page, the
  assistants' status tool (`control.zone_boiler_demand`, no zone named) and the diagnostics
  download show it. Control never reads it, and the plugin writes nothing to Zone Boiler Demand.
- **The outdoor sensor's silence, for the warning only** (W21, `core/vt_safety.py`; never control).
  The plugin reads, apart from the rooms' `ZoneState` and `RUNTIME_MEMBERS`, which hold none of it:
  from each thermostat's `entry_infos`, the outdoor sensor VT names
  (`external_temperature_sensor_entity_id`), its safety delay (`safety_delay_min`, with no default
  made up for a missing one) and its safety minimum (`safety_min_on_percent`, VT's 0.5 where it is
  missing); from the thermostat, through `runtime_readings`, VT's outdoor clock
  (`last_ext_temperature_measure`), its mode and action, and its off reason
  `hvac_off_safety_detection`; and the sensor's state, from Home Assistant (the user's own
  device). The rule, pure, judges only rooms over switches or valves (never over climates, a
  valve-regulated one included): a room counts once VT has cut it, by VT's safety event `start`
  (`VThermLink._on_safety_start`, a second listener beside the rooms' trust) or by its off reason,
  and its outdoor clock is past the delay (past 1.5 times it where the sensor still reads; a
  cut room counts at once, whatever its duty now, once the sensor has been gone for half the
  delay, also before its clock passes the delay); or,
  with the sensor gone for half the delay, while it asks for at least the safety minimum, before VT
  cuts it. The finding (`OutdoorSilence`) is followed at each refresh inside a `try` that logs
  once per run of failures. The watch it keeps (VT's last `start` by room, since when each sensor
  has been gone) stays in `hass.data` across the plugin's reloads. A sensor that keeps its last
  value is told only after VT's cut; a delay shortened by VT's `set_safety` is not seen.
- **The restart indicator's sensor, at the form** (W29.3, `config_flow.restart_indicator_error`).
  Where the user picks another sensor than the stored one and it has a value, the form refuses
  it (`restart_entity_no_restart`) unless its device class is a time or a duration, or it is a
  number in a unit of time, or a number with no unit and no state class `measurement`. A stored one
  is not judged.
- **The way for the water, for the low-flow alarm only.** `ZoneState.water_path` (0 to 1, `None`
  where not known) says how open a room's way for the water is; `ZoneState.water_path_told` says
  whether the room can tell at all, by its thermostat's type and the entities its settings name,
  never by the reading of the moment. A valve is read from its own entity (state over its `max`
  attribute, 100 where it has none) named in `entry_infos`: `underlying_entity_ids` for an
  `over_valve`, `opening_degree_entity_ids` for an `over_climate` with a regulated valve. A relay
  is open while VT says a device is active, and closed once VT has started the thermostat, says
  none is active and every relay it drives reads off (`inverse_switch_command`: a relay that
  works the other way round). The entity is the user's own device,
  read from Home Assistant as the window sensor is, and not `vtherm_api`'s valve hook: that hook
  tells nothing for an `over_valve` or a relay, and the opening VT writes differs from the share
  it tells (minimum opening, maximum closing, opening threshold). The rules are pure, in
  `core/water_path.py`. `valve_open` stays VT's share: control, the rooms' history and the
  analyses read it as before.
- **The rooms' openings, for the limit of open valves** (W61, `VThermLink.openings`, which gives a
  `RoomOpenings` for each room; control reads it only while the limit or the option W9, section 3, is
  on). A valve held open carries `Opening.held`, its room `ZoneState.valve_held`. Each device the
  thermostat names as a way for the water (the same list as above: the valves of an `over_valve`
  or a regulated `over_climate`, the relays of an `over_switch`) is one `Opening`
  (`core/valve_guard.py`): a valve by its own entity, in percent of its maximum
  (`core.water_path.valve_reading`); a relay by its own state, "inverted" respected, with the time
  of its last change; `None` where the entity cannot be read. From `entry_infos` also VT's closed
  position (`max_closing_degree`: a valve at or below 100 minus it counts 0), the largest opening
  of each valve (`max_opening_degrees`, for the form's notes only: a text that cannot be read
  counts as 100 and is named), the cycle and whether VT regulates the valves. The devices a room
  last named stay in `hass.data` while VT holds no thermostat for it, and go on being read by
  their own state; they are forgotten once the room is no longer one of the plugin's rooms. A
  parent over other thermostats is left out, as `zone_loads` leaves it, so no device counts twice.
  `vt_delay_last_told` keeps the last delay VT told while VT holds no thermostat (`vt_activation_delay`
  itself tells none then): the limit's opening time uses that one, nothing else does. The entities are the user's own devices, read
  from Home Assistant as the window sensor is; `tests/test_vt_boundary.py` lists each read.
- **A feature manager registered with VT** (`feature_manager.py`, through `vtherm_api`'s
  `register_feature_manager`) is the channel VT hands each thermostat through. It keeps what VT
  tells it — its `refresh_state` and its power hook `async_on_underlying_power`. It passes VT's
  question before it writes a valve it regulates (`async_before_valve_write`, VT 14) and its report
  after (`async_after_valve_command`) on to `valve_writer.py` (W9, section 3); without an answer VT
  writes as ever. It publishes nothing on VT's thermostats: the water data it showed until I12.9 went, as nothing read it
  (the user's decision of 2026-11-25). It is registered only once VT is loaded; a thermostat
  already running is handed over only after VT's next reload, which the plugin never triggers
  itself. At a first installation while VT runs, none comes: a fixable repair issue, "Reload
  Versatile Thermostat once", is raised once VT is loaded, Home Assistant's registry lists VT
  climates and none has been handed over in this run 60 seconds after the registration where Home
  Assistant already ran (a first installation), or 15 minutes after it where Home Assistant was
  still starting; it goes
  as soon as one is handed over, and its fix flow (`repairs.ReloadVtFlow`) checks again. The
  setup's last step says the same where it applies.
- **"Gives no heat"** (`binary_sensor`, key `no_heat`; `core/boiler_call.py`): one house-wide
  signal, on while a room VT counts calls for heat and the boiler gives none (off while no room
  calls, I13.1; a regulated-valve room counts by `core.demand.zone_calls`, as for the water, other
  rooms by `zone_wants_heat`; both need a share above 0 from a valve-regulated room that is not on
  "auto", VT 14's own rule), with its reason — VT's central boiler not calling, hot water, a boiler
  fault, the outdoor cut-off, the limit of open valves (`valves_too_closed`, `small_rooms_wait`,
  `valves_not_known`), the least pause after heating (`least_pause`), or the plugin unable to vouch for heat; off during VT's activation delay (I21.3), except the
  delay that follows a hold of the plugin's own: there it stays on (`NoHeat.gap`), also through
  at most 60 s of "VT does not call" between the two. Mapped from control's decision at each step; unavailable while control is off; its last
  value kept while a start's blockers alone stand, whatever control decides, but for a hand-back
  or the boiler's fault (I12.16, F30). The user picks it in SmartPI 1.0's "heating unavailable"
  setting, or uses it in an automation: the plugin pauses no zone's learning itself (I12.9).
  With the boiler's setting `count_pauses` on (W64; `Boiler.count_pauses`, off where missing) it
  is on with the reason `boiler_pause` while the boiler pauses by itself and its pump stands
  (`core/boiler_pause.py`, below), at the place in `no_heat` after the boiler's fault and hot
  water, before "off"; a gap stays one: where the sensor was on, it stays on and only the reason
  changes. Nothing in control reads it, and nothing is written because of it.

Details: [`docs/en/specification/scope.md`, §2](../specification/scope.md#2-why-a-plugin) and
[§5](../specification/scope.md#5-hardware-circuits-and-zone-algorithms).

## 2. Repository structure

```text
custom_components/vtherm_smart_boiler/   the integration (HA side)
├── core/                                 pure logic, no HA imports
├── transport/                            reading the boiler's entities, and the writers
├── translations/                         en.json (the source) and other languages
└── frontend/                             built page, cards, dashboard module, licenses, texts
frontend/                                 their source (TypeScript, Lit, Vite)
tests/                                    tests: core/, integration/, sim/, tools/, and the rest
sim/                                      the physics simulator and its test-only HA components
tools/                                    recorder history importer for offline analysis
devenv/                                   the test HA (Docker compose) for acceptance scenarios
scripts/                                  helper scripts
├── env.sh                                runs a command with its tools and caches inside the project
├── deploy_test.sh                        deploys the newest `qas` (or a branch the owner names) from GitHub, with the vendored VT and SmartPI, to the test HA
├── bootstrap_node.sh                     puts Node.js into .tools/ to build the page
├── bootstrap_browser.sh                  puts a headless Chromium into .tools/ for the page's screenshots
├── bootstrap_dashboard.sh                puts the VTherm Dashboard's released frontend into .tools/
├── ci_select.py                          decides what the test workflow runs
├── release.py                            checks a release tag and prepares its GitHub release
└── vendor_pins.py                        brings this machine's VT, SmartPI and vtherm_api to the releases `qas` pins
.github/                                  the repository's settings on GitHub
├── workflows/                            tests.yml, validate.yml, release.yml
├── actions/test-env/                     the test environment every test job starts from
├── rulesets/                             the branch and tag rules: qas, main, release tags (JSON)
└── FUNDING.yml                           the "Sponsor" button on the repository's page
docs/                                     the documentation, one folder per language
├── en/                                   English, the default
│   ├── specification/                    what the plugin does (scope) and its interfaces
│   ├── user-guide/                       how to use it
│   ├── technical/                        how it is built (this document)
│   ├── development/                      the development plan; the plans and reviews (history)
│   └── testing/                          the test environment and the test reports
├── pl/                                   Polish: every current document, the same layout
└── images/                               pictures shared by every language
```

- `sim/custom_components/` holds `boiler_sim` (the simulated boiler, rooms and weather), a
  stand-in `opentherm_gw` and `j4_faults` (a fault injector: it makes the plugin's failures,
  restarts and older stores happen in a real test Home Assistant), all for tests only.
- `tools/import_history.py` turns a copy of an HA recorder database into the core's history,
  so the monitor's analysis can be checked on recorded data: the boiler's signals, the weather
  and the helper VT's central boiler switches — never VT's climates.
- The Smart Boiler page and its cards: `frontend/` is their source, and the built files sit in
  `custom_components/vtherm_smart_boiler/frontend/`. How they are built and registered, the rules by
  which the page draws and the commands it reads are in section 3: [files and
  registration](#the-page-files-and-registration), [drawing rules](#the-page-drawing-rules) and
  [WebSocket commands](#the-page-websocket-commands).
- **The VTherm Dashboard**
  ([`plan-vd-vtherm-dashboard.md`](../development/plans/plan-vd-vtherm-dashboard.md)): VT's own
  dashboard, where VT is set up since VT 11.0.0, takes other integrations' widgets, pages and
  settings. `dashboard.py` declares the plugin at the end of the entry's setup through
  `vtherm_api`'s `register_ui_plugin` (0.11.0 on): under its domain, with the dashboard module's
  address on the plugin's static path and the dashboard versions it was built for,
  `>=0.3.0-0,<1.0` (the 0.x line from 0.3.0, its pre-releases included) — only where
  `vtherm_dashboard` is among Home Assistant's loaded components, VT's API exists and has the
  method, and Home Assistant's frontend runs. A dashboard set up while the entry runs gets it as
  it loads (`EVENT_COMPONENT_LOADED`); the unload withdraws it from the API it was made to
  (`unregister_ui_plugin`, where the API has it). A refusal — the same identifier declared
  otherwise, a `ValueError` — or any error of the API is logged once in the run, never raised, and
  the entry keeps running; without the dashboard nothing happens and nothing is logged. The
  dashboard is an after-dependency only (`after_dependencies`), never required;
  `vtherm_api>=0.9.0` stays the requirement. Its module (`frontend/src/dashboard.ts` →
  `vtherm-smart-boiler-dashboard.js`) bundles the dashboard's SDK (`@vtherm/dashboard-sdk`) and
  the plugin's definition (`frontend/src/dashboard/`), but no Lit and nothing of the page: it
  imports the page's module by the address the cards load, so each element is defined once, then
  calls the SDK's `registerUiPlugin`. Its contributions: four widgets on the dashboard's Overview
  (`global_widget`: alarms and warnings, Boiler now with the installation's drawing, the heating
  curve (the page's curve card, view only, shown only where the plugin's sensor of the curve's
  water exists), the last
  24 h with the burner's modulation at its bottom where a modulation signal is picked, each shown
  while one of the plugin's entities has a state other than `unavailable`), the
  tab "Smart Boiler" (`top_tab`) with the page's views and the settings as its pages (`tab_page`;
  the Analyses sub-tabs are pages under the menu's headings by subject), a
  widget on each VT thermostat (`thermostat_widget`) and the settings as one entry of the dashboard's
  Configuration (`general_config`). Each element is the page's own (`dashboard-views.ts`,
  `dashboard-widgets.ts`, `dashboard-room.ts`, `settings-view.ts`), with no card of its own; their
  names come from the `dashboard` section of the page's texts, English and Polish. Two commands,
  for an administrator only, give the dashboard the plugin's settings (`settings_ws.py`); the
  options flow stays the only source of their fields, checks and save:
  `vtherm_smart_boiler/settings` reads, for each item the options menu offers, the form it opens —
  its fields as Home Assistant serializes a flow's form, the values it shows, the options flow's
  texts in the language asked — at the level of detail asked, with each item's state (`ok`;
  `missing`: left since the setup, stored in another shape, or where the settings' last check
  sends the user; `off`: control's mode while control is off), each in a window closed at once, so
  nothing is stored; `vtherm_smart_boiler/settings/save` drives one options flow with the
  dashboard's answers, item by item in the menu's order, then the flow's own "Save and finish",
  with its one reload. It stops — nothing saved, the window closed — at the first form that needs
  the user: a refusal with its errors, a form or fields not yet shown, a confirmation or a
  warning, answered only as the user answered that very form (its token), never for them; a save
  that meets settings changed meanwhile aborts as any options window does (I19.7). Without the
  plugin's entry both answer `not_configured`.
- **AI assistants (MCP)** ([`plan-m-mcp.md`](../development/plans/plan-m-mcp.md)): `llm.py` is Home
  Assistant's LLM tools platform. Home Assistant's `llm` integration gathers
  `async_get_tools(hass, llm_context, api_id)` from every loaded integration, lazily, each time it
  puts a set of AI tools together — for its MCP server (`mcp_server`) and for a conversation agent
  that uses a language model —, so the manifest needs no dependency for it. The plugin answers
  only for the Assist set (`LLM_API_ASSIST`), and only while one of its own entities — enabled,
  of its entry, found in the entity registry — is exposed to the assistant the context names
  (`llm_context.assistant`), as Home Assistant decides it
  (`exposed_entities.async_should_expose`). It returns `LLMTools`: nine `Tool`s named
  `vtherm_smart_boiler__…` (`boiler_status`, `alarms`, `journal`, `burner`, `analyses`, `heating_curve`,
  `rooms`, `hot_water`, `settings`), each with `integration` set and annotated read-only,
  idempotent, not destructive, not open-world, and a short English prompt saying what the plugin
  is and that its tools only read. The journal takes arguments (`probatio`): `hours`, 1 to 168,
  default 24, and `limit`, 1 to 200, default 50; the settings take `group`, one group of the
  answer by its code. The status tool's `control` tells what keeps control from running, as Control
  state does (`blockers`, `latched_by`, each with its texts), and the alarms tool's
  `cannot_be_judged` each alarm's reason where its entity gives one (`reason`, `reason_text`). The
  status tool's `control` also tells whether "Gives no heat" is on (`no_heat`, `no_heat_reason`
  with `no_heat_reason_text`) and `boiler_pauses` with `boiler_pauses_text`, each empty while it
  cannot be told. The settings tool (I22.20) tells the settings in force grouped as the
  settings' menu (`config_flow.SETTING_GROUPS`), each value with its unit, its default, whether it
  differs and its source (`yours`, `default`, or `measured` for the building's values), and under
  `worked_out` what the plugin reads or works out, with where from (VT's thresholds and activation
  delay, the hold of VT's "off", the outdoor time constant, the curve's bend, the setpoint without
  an outdoor reading, the rooms VT's central boiler leaves out; the outdoor time constant's source
  is `house_emitters` since I28.2). The journal tool tells a settings save's changes
  (I22.19). Since I28.5 the status tool's `control.mixing_circuits` tells each circuit behind a
  mixing valve the plugin runs as Control state does (`circuit`, `drive`, `target`,
  `mixed_water`, `command` with its `command_unit` — Home Assistant's temperature unit for drive
  A, `%` for B —, `state`, `rule`, `safety_closed`, `valve_not_closing`), and the curve tool's
  `mixing_circuits` each one's water (`follows`, `fixed_water`, `slope`, `shift`,
  `highest_water`, `water_now`, `excess`). The analyses tool tells the tab Analyses' figures: the
  starts of the last 28 days, their means and those of each clock hour by the page's own rules
  (`core/day_starts.py`, as `frontend/src/analyses.ts` has them), and the energy signature of the
  page's command (`websocket_api.signature_in_use`), each line told by its two ends. Under the
  warning about VT's outdoor sensor the alarms tool adds `outdoor`: `sensors`, `silent_since`,
  `rooms_cut` and, where there are any, `rooms_not_exposed`, a number. The mixing circuits' answers
  name an entity only where it is exposed to the assistant asking, else "set, not exposed"; the
  MQTT top topic and node never by their values — the journal says `redacted`, the settings only
  set or empty. A call finds the running entry each time; it answers
  `ToolResult(data=…)` from the builders the page's commands use — `websocket_api.py`'s
  `alarms_view`, `journal_view`, `thermostat_view` and `hot_water_view`, `sensor.py`'s
  `burner_metrics`, `verdict_attributes`, `curve_water_attributes` and `curve_water_now`, the
  monitor sensors' own functions (`BOILER_SENSORS`), the boiler's signals as the coordinator read
  them, by their age limits —, with each code's text in Home Assistant's language (the entities'
  texts, and the page's texts read by `panel.page_texts`) and temperatures in Home Assistant's
  unit. The rooms' tool reads only the VT thermostats (`VThermLink.thermostats`) whose climate is
  exposed to the assistant; an event's evidence names only those rooms, and counts the others.
  Wrong arguments, the plugin not running (`not_running`) or a failure (logged) give
  `ToolResult(error=True)`, never an exception. Capability detection: without
  `homeassistant.components.llm`, `ToolAnnotations` or `ToolResult`, the exposure check, or
  Home Assistant's exposed entities set up, there are no tools and no error.

## 3. Component responsibilities

**Setup (`__init__.py`).** Reads the entry's options into an `EntryConfig`, builds the
coordinator and the control unit, attaches the coordinator to the feature manager, and on
unload stops the control unit first (it hands back) and the coordinator last. HA is imported
inside functions only.

Also in the setup:

- `const.py` — the constants every module shares: the domain, the events the plugin fires (the
  boiler's call, the end of a hot-water request, the lock of the limit of open valves,
  `vtherm_smart_boiler_valve_lock`) and the keys of its stores.
- `units.py` — converts readings to the units the core uses (°C, bar, kW; W for a boiler's electric
  power) and back to Home Assistant's temperature unit for what the user sees and enters. It has
  no Home Assistant imports.
- `diagnostics.py` — the diagnostics download, redacted: entity IDs become stable placeholders and
  the gateway's identifiers are hidden, while service names and versions stay readable. An entry
  whose setup failed still gives its options, its state and the control state read from its store.
  It ends with `read_failures` (`failed_reads.failures_told`), also while the entry does not run.
- `failed_reads.py` and `core/failed_reads.py` (W68, `plan-w68-failed-reads.md`) — the failed reads
  of one Home Assistant run: which place failed, with what kind of error, where in the plugin, how
  often, and when first and last. `core/failed_reads.py` (`FailedReads`) counts, with no Home
  Assistant import: at most 50 rows, a place past them still counts as failing, and it keeps no text
  of any error, as that may hold a name or an entity ID. `failed_reads.py` keeps one such list in
  `hass.data`, across the plugin's reloads, and gives `count_failed` (called where an error is
  caught, for a place with a log rule of its own), `read_failed` (counts, and logs with the trace as
  an error the first time since a read there worked, else for debugging), `read_worked` and
  `failures_told`. Nothing in it raises, and control reads nothing of it. **The rule:** every error
  the plugin catches without expecting it, and logs with its trace, is counted where it is caught; a
  test reads the code for it. Not counted are a write to a device that failed, which has its own
  alarm, and an answer of another shape from another version of VT, which is "not known". The places
  and their codes are the plan's table ([the places](../development/plans/plan-w68-failed-reads.md#the-places)).
  The list reaches users in two ways: the diagnostics file's `read_failures`, and the key
  `incomplete` of every assistants' tool answer (`ReadTool`: the places' codes, sorted, that failed
  while the answer was made; absent where none did; a tool that fails as a whole answers an error,
  as before). The status tool names `control_step` and `held_valves` too while control's last step,
  or its following of the held valves, failed (`ReadTool.read_before`).
- `button.py` — the buttons: reset the comfort correction, reset the building model's measured heat
  loss or heating threshold, undo each of those two resets (`restore_loss_coefficient`,
  `restore_heating_threshold`, unavailable while there is nothing to undo), and "Heat hot water
  now", which makes a hot-water request (the user's automation acts on it; nothing is written to
  the boiler). The two resets and the two undos are pressed by an administrator or an automation
  only, as "Heat hot water now" is (`pressed_by`): any other user is refused.

**Coordinator (`coordinator.py`, `SmartBoilerCoordinator`).** Follows the mapped entities,
keeps a rolling history and computes what the entities publish. A quick path runs on state
changes and every 30 seconds (readings, signal check, hot water, current alarms); the analysis
(`core/analysis.py`) runs every few minutes on a copy of the history, off the event loop. It
also owns the stores (see [Persistent state](#6-persistent-state)).

The history (`core/history.py`, `History`) has three sources. The boiler's signals, the weather,
the plugin's control state and the helper VT's central boiler switches come live from their
states and, after a start, from the history's copy and the recorder: the last 8 days
(`HISTORY_DAYS`) — the copy, then the recorder only since it was written, or the recorder in full
where the copy cannot be used (see [Lifecycle](#5-lifecycle)) — and older days, up to a year, only
to build day summaries. The recorder is read one entity at a time, without attributes but the
weather's, and a signal's number is kept only past its band (`core.signals.HISTORY_BAND`,
I14.19). A recorded state is read in the unit its entity stated at that moment, as the plugin saw
it on the live states (`core.history.UnitsSeen`, kept in the main store; I17.2, F29: Home
Assistant switched to US customary units and back): before anything was seen, the first unit
seen; where the unit changed while the plugin did not run, unknown from the last moment it saw
the old one to its start. A day is read again only without a summary, or within
`RESUMMARISE_DAYS` after a change of settings. Where the recorder's data ends is kept with the
settings key it was found under, so the days before it are not asked for again. The circuits'
flow and need entities are followed but not read from the recorder: control and the alarms read
them live, and the history keeps nothing of them. The rooms come from the plugin's own reads through
`vtherm_api`, at every refresh (30 s) and every control step (10 s), changes only
(`ZoneSeries.record`), and from the rooms' store after a start — never from the recorder's
records of VT's climates (I12.7b). "Was the boiler called for heat" (`History.zone_demand`,
`zone_calling`) is the helper's state wherever it is known — VT's own decision, with its
thresholds — and the rooms only where it is not, or where no helper is set (monitoring only);
a circuit run by other automation asking through its request entity (`History.circuits_asking`,
the user's entity, from the recorder and live) counts as a call whatever VT's (I12.18).
It tells heating burns from hot water (every day summary, the diagnosis, the building fit), the
pauses the hysteresis drift may judge — and whether the burns end with the call, where the drift
does not apply (`burns_follow_call`, I31.10) —, the short burns unstable ignition counts and the
burns the lowest water temperature's evidence takes. The rooms' own details — the mean target of the
report, the valve openings of that evidence — come from the rooms' store alone, so they start
from the installation.

Also in what the coordinator reads:

- `core/series.py` — the step-wise time series every source is turned into: samples of time and
  value, each value holding until the next, `None` for unknown.
- `core/signals.py` — the boiler's signals the user maps to entities, each with its kind, plausible
  range and freshness.
- `core/readings.py` — the current values of the boiler's signals, VT's zones and the weather, each
  with when its source last reported it.
- `core/signal_check.py` — the signal check: which signals are mapped, present and fresh, what that
  enables, and whether the boiler's outdoor sensor agrees with the weather entity.
- `core/freshness.py` — automatic freshness limits: a source gets a limit only once it has been
  seen repeating an unchanged value often enough, and the limit follows the median gap between
  those repeats.
- `core/zones.py` — which VT zones count when the plugin picks one: those that take part in heating
  and have valid readings; a room whose temperature is not trusted is not picked.
- `transport/mqtt_reports.py` — read only: listens to the boiler interface's own MQTT topics and
  takes the time of the last message that holds a signal's value as its report time, for the
  signals whose entity is an MQTT entity.
- `vtherm_attributes.py` — what VT's thermostats tell the plugin: live reads go through the
  thermostat VT hands to the feature manager (`live_zone`); the rooms' history is kept in the
  plugin's own store, with nothing of VT's climate entities in it.

**Monitor and analysis (`core/monitor.py`, `core/analysis.py`, `core/diagnosis.py`).** From the
history to burns, metrics, trend warnings, a report and the boiler diagnosis — fine, worth a
look or not enough data, always with its reasons and the figures their texts need; beside
them, the boiler's lowest and highest output against the house's design load (`Sizing`, the
diagnosis sensor's `sizing`). The diagnosis replaced the control verdict in I15.3: it keeps
the verdict's sensor (key `verdict`, its unique ID and history), says nothing on control and
is read by no control code; it covers every day, with or without control, and counts the days
under control (`days_under_control`); the page puts each reason into words
(`frontend/src/status.ts`, `reasonSentence`). `core/alarms.py` holds the monitor's alarms, with
hysteresis so they do not flap. `core/vt_safety.py` (W21) is the pure rule of the alarm
`outdoor_silent`, "VT gets nothing new from the outdoor sensor" (a warning; attributes `sensors`,
`silent_since`, `rooms_held`): per room, by VT's outdoor clock, the room is cut or about to be cut
for the outdoor sensor's silence. Its shares are the plugin's own: half the safety delay for the
early case, 1.5 times it where the sensor still reads. Where no room's clock can be read, or the
look fails, the alarm is held, then unknown, never off. `core/building.py` fits the house's heat loss to the kept days:
the heating days are those below the change point the days show once a week of them lies on
each side of the threshold in use, else below that threshold; the loss carries its 95 % range
(`range_share`, kept with the measured value in the main store), from the fit's slope error
widened by the lag-1 autocorrelation of the residuals in time order (`core/regression.py`:
effective sample size, Student's t), held within ±15 % and ±100 %; above ±50 % the loss is
shown, never used. The fit is checked on `sim/house_days.py`, a house by the day with a known
loss and correlated errors (`tests/sim/test_building_range.py`).

**The early building values.** `early_building` (`core/building.py`), a pure function, gives the
heat loss and the heating threshold a first value from the third heating day, while the fit does
not count. It tries every threshold from 5 to 22 °C (0.25 K apart), each with the loss that fits
the days best through it, and weighs each by how likely it is beforehand (a normal curve of
15 °C with 2.5 K, or 2 K around a threshold that counts) and by how well the days fit it. The
scatter of a day's heat starts as 4 imagined days of 15 % and gives way to the real ones; days
that follow each other count for less (a correlation of 0.5 until 10 days can tell it, then
measured, 0.3 to 0.8). The value is the middle of what is left, its range the 2.5–97.5 % part,
never narrower than ±15 %; none is given under 3 days or where the loss's range is ±100 % or
wider. The fit's rule that a merely assumed threshold is never fitted through is kept for the
value that counts; here that error is in the range. The early values travel apart
(`Analysis.early`, `MonitorData.early`), never in `ParameterSet`, so nothing that asks for a
parameter can get one: only the coordinator, the sensors and the assistants' tool read them.
Control reads neither building value, and the early one decides nothing in the monitor either
(the diagnosis, the degree-days, the estimate from power and the outdoor cut-off's hint ask for
a value that counts). They are not stored; the first analysis after a start works them out from
the kept days. `async_reset_measured` keeps, beside `fit_since`, the earlier reset's moment (the
store's `fit_undo`, a year at most); `async_restore_measured` puts it back and starts an analysis.
A record whose moment is not `fit_since`'s own is ignored, and an earlier version drops it at its
next save. The journal has the kinds `building_reset` and `building_restored`, with the user's ID
(none for an automation); the page's command gives the user's name to an administrator only, and
the assistants' tools and the diagnostics download get no ID.

Beside the early values, each day summary
also keeps its burns under 3 minutes (`very_short_burns`), the gas of its hot-water burns (`dhw_gas`) and the
median of its hysteresis samples (`hysteresis_median`, from 5 pauses), its heating burn time
at the boiler's full rate (`full_rate_s`, from the modulation and both outputs) and the return's
time integral over its condensing basis (`return_degree_s`); days kept before have none and
still read. The diagnosis (`diagnosis_over_days`) judges the fuel lost to starts from them
(`CycleStats.start_loss`, the EST/GASTEC model), shows the mean return beside the condensing
share, takes the load share from every kept day's outdoor temperatures, and is provisional on
fewer than 21 days with heating in its window (`FIRM_HEATING_DAYS`). Each day also keeps its
heating per 5 K outdoor band (`bands`, `core/season.py`'s `BandFigures`); where every day of the
window has them, the diagnosis weighs each band to a reference season (`reference_weights`: the
Ecodesign average season, or the house's own year once the kept days reach back 52 weeks;
`weigh`, `banded_load_share`) and is provisional below 60 % of it seen (`FIRM_SEASON_SEEN`).
The result says which method the starts were judged by (`starts_method`: `season` where every day
of the window kept its bands, else `plain`) and why it is provisional (`provisional_cause`:
`too_few_days`, `days_without_bands` or `season_not_seen`, the first that applies); the mean
return and the starts by trigger name the days they cover (`mean_return_days`, `triggers_days`);
and it keeps each kept day's end, so the days read back before monitoring began are told
(`days_read_back`) (I22.10, I22.12, I22.14). The load share counts only a degree's part on each
side of the heating threshold and of the crossover (I22.11); a burn carried over midnight counts
in the next day's bands for its part there (I22.13); the median burn of an even count is the mean
of the two middle ones. A restart of the boiler's interface (`core/interface_restart.py`, I22.19)
is shown by control's restart indicator, by control's own rule (changes within 10 minutes are one
restart); it is journaled with the seconds until control's commands went out again, and a flame
that went out from 5 minutes before to 1 minute after it is the restart's in the breaks
(`core/breaks.py`), the start after it the restart's in the starts by trigger (`core/starts.py`)
unless VT's call came after the stop. Its moments are kept with the plugin's downtimes, 200 at
most. Control sends nothing because of it. A count of its own, for the user, sits beside the
journal's (W29, `RestartCount` in the same module): every change that shows a restart is looked at,
and one counts once 10 minutes or more have passed since the last one counted, where the journal's
quiet slides with every change. The counted moments are kept 8 days, 200 at most, with the latest
change and since when the indicator is followed; another indicator begins the count anew, a new
name of the same keeps it. `gateway_health.py` puts the group together once, in the form of the
boiler's own data (state, readings, facts, lists, notes), for the page's card, the command
`vtherm_smart_boiler/gateway`, the assistants' status tool and the diagnostics (key
`gateway_health`). An error in the count goes through `failed_reads` (below): it is counted, logged
with its trace once per run of failures and leaves control, the journal and the breaks as they
are. Information only: no alarm, no limit. Beside it stands the group of the
boiler's own ignition counts (`ignition_view` in the same module, key `ignition_health`): each
mapped count's state and value, and its rises over 24 hours and 7 days, counted as the alarm
"unstable ignition" counts them (`core/alarms.py`, `counter_rises`). There a gateway's reset is no
rise: the count that stood before the window is known in it, so one that comes back after a moment
of 0 adds only what lies above it. Nor is the first count of a gateway just added, where the 0 before
it is all that is known and shorter than an hour (`OPENING_ZERO_S`). One case cannot be told apart:
a count cleared at the boiler that then jumps to its old value in one report adds nothing. Until the
recorder's history is read after a start, the rises are `null`.
`core/dhw_check.py` fits the kept days' hot-water gas against their mean outdoor temperature
and raises the information issue `dhw_split_suspect` while the slope is clear (28 days, an 8 K
spread, at least 3 widened standard errors and 3 % of the mean per K).
`core/plausibility.py` (I19.11) judges the analysis' last day for two warnings, control
unchanged: `flow_return_swapped` — in the day's heating burns, past their first 10 min and not
during hot water or 2 min after it, the return more than 5 K above the flow (two boiler sensors of
±2 °C) for over 1 h, without the flow more than 5 K above the return in between; kept until it is
— and `outdoor_sensor_indoor` (`_weather`) — the outdoor sensor within 3 K of the rooms' mean
and at or above 15.5 °C for 95 % of a day known for 90 % of it, while the house called for heat
6 h, or, with the weather entity known as long, its mean more than 6 K away; kept while the day
cannot tell (no heat called).
The hysteresis warning is either check's (`either_drift`): the last day against days 4–8
before, or the last week's daily medians against those of days 21–42 before
(`slow_hysteresis_drift`); its attribute `basis` says which.

Also in the monitor:

- `core/cycles.py` — the burner's cycles: burns and pauses from the flame signal, and whether a
  burn heated hot water — from its own signal when mapped, else from a central-heating signal,
  else inferred, with a confidence.
- `core/metrics.py` — the boiler's metrics: starts, burn times, condensing, degree-days and gas,
  each with the data it rests on, so a gap is never mistaken for a quiet boiler.
- `core/report.py` — explains a change: why one period used more or less than the one before,
  split into weather, hot water, settings and what is left; the parts add up to the change.
- `core/long_run.py` — information and a warning for a long burn that does not reach the rooms;
  never control.
- `core/lowest_water.py` — what the monitor shows about the lowest water temperature and about the
  wall thermostat on a gateway: evidence and a suggestion; it changes no setting and writes nothing.
  The evidence is counted by water band (`core/water_bands.py`): each complete heating burn goes
  into a 2 K band (10 to 90 °C) of its setpoint at its start, and each day keeps per band the
  burns counted (long, short and undecided together), those short and those undecided
  (`DaySummary.water_bands`, with the number of the counting rule), in two lists: the main curve's
  burns and those of the hours another device held the boiler. A burn of 10 minutes or more is
  long, a shorter one is short only where every condition holds, and any other burn looked at is
  undecided. Each band has the least share (short / all) and the most ((short + undecided) / all).
  The judgement takes the last 28 days, and up to 180 where the plugin sets the water and a band
  is short of its 20 burns: the coldest band with 20 burns, the most at most half, is good enough.
  After the lowest water setting changes, only the days begun since the change count
  (`SuggestionContext.lowest_since`), in every band. The least above half with a warmer band that
  is good gives one 2 K step (never above 50 °C, never closer than 2 K below the lowest cap);
  every band mostly short gives `short_everywhere`; any other case, `undecided`, with no value, and
  drops a repair issue shown before. The settings key is unchanged (a new one would take the kept days from the heat
  loss); bands that cannot be true are read as none and the day is kept; days stored without the
  current rule are counted again from the 8-day history where it reaches.
  The estimate from power is the curve's own water at the outdoor
  temperature where the house needs the boiler's lowest power
  (`curve.flow(model.outdoor_at_load(lowest power))`, the diagnosis's own model, so both building
  values must count); it assumes the curve just keeps the rooms warm with the valves open, so it
  is never a suggestion.
- `core/heat.py` — whether the boiler's heat is reaching a zone's emitters now, shown in the
  diagnostics.
- `core/heat_sign.py` — the information alarm "no sign the boiler heats": heating is commanded
  while a zone calls, yet the flame is known to be off (or the flow does not rise) for a set time;
  never a hand-back.
- `core/boiler_pause.py` — the boiler's own pause (W64), pure: one step takes whether control
  heats, the flame, the pump and hot water (each known or not) and gives the new state — whether
  the pause holds, whether it has held for `PAUSE_WAIT_S` (60 s), and whether the pump's signal is
  believed. The belief is earned by the pump seen on for `OVERRUN_PROOF_S` (30 s) with the flame
  known off after a burn for heating, lost when it reads off for `BELIEF_LOST_S` (60 s) in such a
  burn, and not judged during hot water, for `DRAW_QUIET_S` after it and until the signal was once
  seen off. A clock set back counts anew. In memory only. `boiler_call.no_heat` takes the result
  (`pause`, `pause_waited`); `ControlStatus.boiler_pauses` (`waiting_for_pump`, `counted`, `None`
  with the switch off or control off) is the sensor's attribute. Nothing in control reads it.

**Control unit (`control.py`, `ControlUnit`).** The HA side of control: a control step every
few seconds, its writes through the writer, the hand-back on every exit (except a carried
settings save, below), and the status the entities show — "gives no heat" among them. It turns
guard events and failures into alarms. The writer exists only while control is switched on. An internal error hands back and
latches control.

**Control step (`core/loop.py`, `loop_step`).** One step: the controller's decision through the
write guards to what is written now. The same step drives the simulator and HA. A relay has a
step of its own (`core/relay.py`).

**Controller (`core/controller.py`, `decide`).** A state machine that turns what the plugin
knows into a boiler command, in a fixed order of precedence: control switched off; a latch or
an alarm set to hand back; a missing precondition (a blocker); the boiler link lost or stale; the
boiler's own fault; a circuit of other automation that passes the limit of open valves; the
limit of open valves (below); the outdoor cut-off (below); otherwise heating on or off from VT's decision
(the helper), and the water temperature from the curve (`core/curve.py`), limits and ramp. VT's
"off" is followed once it has lasted the hold, and heating goes on through VT's activation delay
(I23); both holds only while heat flows — the flame burning without hot water —, by time while the
flame is not known, so on a relay a hold may light the burner again (I26.1). The hold's length
comes from the installation's data (I26.2): a pure function over the history the monitor keeps of
VT's helper, the flame and hot water — 120 s by default (VT's delay not known, or under 20
samples), else from how soon the rooms called again after VT's "off" over the last 7 days, 30–180 s;
or, where the rooms seldom call again within it, no hold at all where VT has an activation
delay and 30 s where it has none —, worked out at the start and once a day, moving at most 30 s a
day; the control unit hands the length in force to the controller. Control state shows it
(`vt_off_hold_s`, `vt_off_hold_source`), the diagnostics its samples, returns and their share.
Each hold gives the heating its own reason (`_want_heat`): `activation_delay_held` through VT's
activation delay, `vt_off_held` while VT's "off" is held; `demand` is VT's plain call — VT's
helper on, with no reason before it in the order (the boiler's fault, the limit of open valves, the
outdoor cut-off and others come first). The two holds never stand together. The reason names the hold; it does not decide the command
(heating on or off, the setpoint), which is the same whichever reason stands.
**Whose water the boiler gives (`core/water.py`, W32).** In a house where anyone has water other
than the main curve's — beside a mixing valve the plugin runs, or a circuit, or its floor rooms,
with water of their own — the rules that choose the water are pure functions in `core/water.py`.
The rooms that share one water are a `WaterGroup`: its choice (`WaterChoice`: main curve, a curve
of its own, a fixed temperature), its mixer (`Mixer`) and its excess. Each step runs, in order:

- `water_callers` — which rooms call (a room VT gives nothing for never does);
- `follow` — each group's hold (`WaterState`, `hold_s`: `HOLD_S` 15 min, or `HOLD_CYCLES` (1) of
  its slowest room's VT cycle where longer) — a group counts as heating while it calls and for
  the hold after;
- `group_water` and `excess_now` — a group's water (the main curve's, its own curve on the
  house's effective outdoor temperature, or its fixed value) plus its excess before a mixer;
- `choose` (`WaterDecision`, `GroupNeed`) — the highest water among the groups that heat is the
  request; with none, the water waits at the main curve, or at the highest own water plus the
  excess where no group takes the main curve (`ControlState.water_basis`: `calling`, `held`,
  `nobody`); the request is a lower bound (`limit_flow`), the correction neither rises nor trims
  when only groups with water of their own claim (reason `mixing_only`);
- `direct_cap` — the lowest highest water among the groups without a mixer caps the boiler's
  water for the whole house, lowered at once, unramped, as every installation cap, and again to
  the maximum of a mixed circuit whose valve does not close (`ControlInputs.mixing_capped`);
- `started` — a new heating start puts the calling group's own water out with no ramp.

`GroupNeed` also says whether a group's hold runs, its valve closed for safety or not. Then
`_heating_decision` in `core/controller.py` sets the setpoint, in this order of work:

- **The rise.** `ControlState` remembers, in memory only, the need of every group that calls or is
  held, at every step that commands a setpoint. A group that calls and is not remembered is new:
  the setpoint starts the step from the higher of the last setpoint and 2 K under its need (the
  excess included; the target where that is lower), and the ramp does the rest. Never down; every
  cap is in the target first. A circuit of other automation with a need entity is remembered only
  once the entity has given a number since the circuit began to ask. Beside another
  circuit behind a mixing valve the plugin runs, whether it calls or not (its valve may still be
  open after its hold), a joining group goes up at once only where every such valve can follow and
  the boiler's measured water leaves it something to do (`_step_up`, W58, below); else it rises by
  the ramp. So does a
  valve that opens again after a safety close, beside another claim. A fault, a hand-back, a
  settings save and a new session forget every group. `core/guards.py` lets the step's last value
  stand for 0.05 K off an exact one (`EXACT_K`), so the boiler's own limit is not taken for
  another controller.
- **The fall.** Where `fall_k_per_min` is set (`ControlConfig`, read only where
  `water_fall_applies` in `control_config.py` says a group beside the main curve has water of its
  own; else `None`), a fall begins at a step where a remembered group no longer calls and is not
  held, its last need was above the target, and the setpoint is above the target. It runs at that
  rate towards the target of the moment, and ends when the target is reached or is no longer below
  the setpoint, at a pause's start, a cap that applies at once, a fault, a hand-back or a new
  session. Every other fall goes by the ramp, as does the last 2 K of a rise.

"Stopped", the boiler's fault, the outdoor cut-off, the limit of open valves while it holds the
rooms too closed or locked, control switched off and a hand-back put in a new `WaterState()`:
every hold ends. The decision carries each mixed circuit
(`ControlDecision.mixing`) to the drives. `core/water_source.py` tells the user whose water the
boiler gives (`WaterBasis`, `MAIN_GROUP`, `DEVICE_WATER`, `HouseWaters` for the history); it
decides nothing.

Also in control:

- `core/critical_zone.py` — the critical zone of a circuit: the zone whose own controller works
  hardest. One that is fully open and still too cold is saturated. A room with its window open, or
  still warming back after it closes, is neither.
- `core/comfort_rules.py` — the rules for the comfort correction: it rises only while the boiler's
  starts do not rise, and not in extreme weather.
- `core/off_hold.py` — how long control holds VT's "off": worked out from the installation's own
  history of VT's central boiler dropping and calling again, with a default where there are too
  few samples.
- `core/reload_carry.py` — a settings save without a hand-back where the boiler's device lets go of
  the plugin's setpoint by itself within a known lapse: the reload may carry control instead, and
  the module names why it refuses ([Lifecycle](#5-lifecycle)).

**Demand (`core/demand.py`, `boiler_demand`).** VT's decision — the helper on, off or not
known — and the rooms counted: how many call (shown), which are unknown, and whether anything
can ask at all (decision 3). A room calls while VT says one of its devices is active; where VT
gives no device state, by VT's own rule — a valve open at all, else a duty cycle above 0.

**Circuits run by other automation (`core/circuit_requests.py`, `circuits_asking`).** A circuit
whose mixer or pump something else drives asks for heat through its own entity or its zones; an
entity that cannot be read asks nothing and is named. While it asks, its need — an entity's
reading first, else the value entered — is a lower bound of the water, nothing added
(`core/limits.py`, `limit_flow`). A fixed valve sets none: the boiler follows its curve, the
valve standing open while the water is at or below its setting. A request entity read on for
over 24 h without a break (`core/stuck_request.py`, `STUCK_REQUEST_S`; an unknown stretch is no
break, a reading off ends it, its start from the history) gives a warning naming the circuit and
its entity (`circuit_request_stuck`) until it reads off once; control does not change.

**Mixing valves the plugin runs (`core/mixing.py`, `mixing_drive.py`; I28).** A circuit of the
kind `mixing_valve` (`CircuitControl.MIXING_VALVE`) has its own target (`MixingCircuit.target`):
a fixed temperature, or a curve of its own (`curve_of` with its slope and shift) on the house's
one effective outdoor temperature (`ControlState.outdoor`), never above its maximum; without an
outdoor temperature, its curve at the design point. The pure laws are in `core/mixing.py`: the
excess (`boiler_need`: the target + the circuit's excess, `MixingCircuit.excess`, first value
`EXCESS_FIRST_K` by the circuit's kind, bounds `EXCESS_BOUNDS_K` 0 to 20 K); the safety
(`follow_safety`, a `Safety`: too hot once above the maximum + `OVERHEAT_K` for `OVERHEAT_S`,
`stuck` once still that hot `STUCK_S` after the close, `lost` at once without a usable reading;
both end at or below the maximum); the hold of the boiler's water where the valve cannot be closed
(`WaterHold`; `follow_target_hold` for A, `follow_valve_hold` for B: A where `cannot_close` — the
entity's lowest known and above the maximum — held at once on too hot water, or on a lost sensor
while the target shown is above the maximum or never shown, and on through a lost sensor after
too hot water — a hold a lost sensor began ends at a target at or below the maximum; B, with the
sensor lost, where for `STUCK_S` a safety close has not gone out or the valve counts as open: its
last reported position above `VALVE_OPEN_READ_PCT` (5 %), kept in `WaterHold.seen_open` while it
reports none; a failed repeat of a close that did go out starts nothing); drive A (`target_wanted`, `drive_target`,
`hand_back_target` — the value within the circuit's maximum and the entity's limits and step, a
change of `TARGET_STEP_K` at most every `TARGET_INTERVAL_S`, the held value again every
`TARGET_REFRESH_S`, an urgent write at once, the target found put back capped at the maximum and
moved into the entity's range; where `cannot_close`, the lowest only while the target shown is
above it, so a close never opens the valve);
drive B (`drive_valve`, `hand_back_valve` — an incremental PI every `VALVE_INTERVAL_S`, its moves
bounded by `VALVE_OPEN_STEP_PCT` and `VALVE_CLOSE_STEP_PCT`, the position within 0–100 %, a move
under `VALVE_MIN_CHANGE_PCT` kept; closed at once on safety or once the claim has expired, held
while the boiler is commanded off, left closed at the hand-back; a safety close writes 0 % whatever
was written last and again every `CLOSE_REPEAT_S`, 60 s, while it lasts; the close of an expired
claim is written once, and once more, `owed`, where the last write failed and the valve is there
again, W60). `mixing_drive.py`'s
`MixingDrives` is their Home Assistant side, one per control unit: it reads each circuit's mixed
water as every water sensor (`read_temperature`, judged by the boiler flow's age limit), its
entity's limits, step and unit (`target_limits`; a `climate`'s in Home Assistant's own unit), and
writes through `number.set_value` / `input_number.set_value` (`value`) or
`climate.set_temperature` (`temperature`) for A, `valve.set_valve_position` (`position`, a whole
number) or `number.set_value` (%) for B — services the control unit allows from the options alone
(`drive_services`). A write is capped at the write timeout; a failure is logged once, shown
(`drive_failed`) and tried again at the next step, and never stops the boiler's control. Its
status (`MixingDrives.status`) gives Control state's `mixing_circuits` (not recorded; absent
without such a circuit: `circuit`, `drive`, `target`, `mixed_water`, `command`, `read_back`,
`state`, `rule` (W58: `ValveRule`; `None` for drive A), `safety`, `valve_not_closing`, `drive_failed`) and, since I29.1, the recorded sensor
`mixing_setpoint_<circuit>` per such circuit (`MixingSetpointSensor`: the setpoint in °C, unknown
without one; `drive_state` and `safety` as attributes), whose history and the mixed water's sensor's
the page draws — the installation the page reads names both per circuit (`mixing_sensor`,
`mixing_setpoint`, I29.2); its safety the alarms
`mixed_water_too_hot`, `mixed_sensor_lost` and `mixing_valve_not_closing`, which exist only
where the options have such a circuit (`control_alarms_for`) and are raised only while control
holds the boiler; its closed and capped circuits go to the controller
(`ControlInputs.mixing_closed`, `mixing_capped`; the capped ones follow `Safety.stuck` or the
hold). `MixingDrives.cannot_close` gives the circuits whose controller cannot close, with its
lowest, for the repair issue `mixing_controller_range_<entry>_<circuit>` (a warning, not
fixable, raised once the range has been wrong for `MIXING_RANGE_S`, 60 s, while control is on;
gone with it or at control off). `core/supply.py` reads a mixed circuit's water
from its own sensor only: the boiler's flow says nothing of it. The diagnostics hold, under
`control`, `mixing` — each such circuit as control reads it: `circuit`, `drive`, `sensor`,
`entity`, `complete`, `limiter_missing`, `maximum`, `target_mode`, `fixed`, `slope`, `shift`,
`excess_k` —, the status's `mixing` as Control state shows it, and the store's `mixing`
([Persistent state](#6-persistent-state)).

**A valve as the setpoint goes up at once (W58; drive B only).** A leap of the boiler's water is
given beside mixing valves only where each can follow it in the same step.

- **When the step is given.** `MixingDrives.ready` names the circuits whose valve can follow
  (`ControlInputs.mixing_ready`): driven by position, its entity there, its last write good, not
  closed for safety, no hot water now or within `HOT_WATER_TAIL_S` (120 s), whatever its priority;
  unknown counts as none. `can_take` adds: control holds the valve, and it stands at no X. Where its
  circuit claims water, the mixed water and the boiler's fresh reading are known, the boiler's at
  most `X_FLOW_MARGIN_K` (1 K) the cooler. Where it claims none, the valve has been written closed
  for `IDLE_CLOSED_S` (240 s) in this session. `_step_up` in `core/controller.py` then needs every
  such circuit ready and the reading (`ControlInputs.flow`) more than `X_FLOW_MARGIN_K` below the
  new setpoint. Else that claim follows the ramp. `ControlDecision.step` (`WaterStep`: the setpoint
  before and the new one) tells the step to the valves.
- **The position, X** (`position_for`): X = position × (flow − g) / (new setpoint − g), where g is
  the circuit's target − `X_RETURN_BELOW_K` (5 K), an assumed return. The flow counts as at most
  `X_FLOW_RISE_K` (3 K) above the setpoint before, so a reading stuck high still partly
  closes the valve.
  Neither water counts as less than the target + `X_WATER_ABOVE_K` (1 K). X is never wider than the
  valve stands. Only a rise of `X_MIN_RISE_K` (3 K) or more takes a valve to X, and only a valve that
  already regulates; else the loop runs on.
- **For `X_HOLD_S`** (120 s) the loop moves nothing. The time counts only while the boiler is
  commanded to heat, 60 s a step at most; a clock set back ends it. X is written at once, without
  the loop's 30 s, also with the boiler commanded off. A failed write is tried again at each step
  while X stands (`unwritten_valve`), then dropped. The safety, the claim's end and a hand-back end
  X at once.
- **After X** the loop reopens more quickly. For `REOPEN_S` (10 min) its integral time is
  `REOPEN_TI_S` (48 s, not 240 s) while the mixed water is more than `REOPEN_SHORT_K` (1 K) under
  its target and the fresh flow is at least the new setpoint − 1 K; 5 % a step stays the most. A
  safety close, the claim's end, a hand-back, a restart and a clock set back to before its start
  end it; an X that never went out starts none. Hot water has rules of its own, below.

**A valve while hot water heats, and water far too warm (W58; drive B only).** `drive_valve` takes
`setpoint` (the one this step commands) and `hot_water_believed`, and keeps its meaning for a call
without them. While X stands, none of these rules moves the valve; they begin with the first loop
step after it. At a loop step, commanded to heat, in this order: the loop's move; R1; R5; the
bounds (−20 to +5 %, 0 to 100 %); last, R2's limit.

- **Hot water for the valves** (`Control._valves_draw`): "Hot water has priority" (`dhw_priority`)
  and hot water now or within `HOT_WATER_TAIL_S` (`_hot_water_lately`), for `HOT_WATER_MOST_S`
  (2 h) of one run at most. The run's start is the mark `_dhw_run_since`, one for the house, set
  where `_dhw_seen_at` is set (`_note_draw`): a gap of up to 120 s is no break, whatever told the
  hot water. It is **believed** for `HOT_WATER_BELIEVED_S` (20 min) and the tail, and is **told**
  then. `core/stuck_draw.py` cannot say how long hot water has lasted for a valve, so it is not
  used. A restart or a reload begins the run anew; a clock set back by more than 120 s does too.
- **R1:** while told, the move is `min(0, move)` where the mixed water is more than 0.5 K over the
  target, else 0. The same where hot water lasts and the boiler's water is unknown.
- **R2, the limit** (`wide_open`): `100 × (6 / (max(flow, T + 1) − T + 5)) ^ WATER_SHARE_POWER`
  (0.6) per cent, where 6 is `X_RETURN_BELOW_K` + `X_WATER_ABOVE_K` and 5 is `X_RETURN_BELOW_K`.
  `position = min(position, limit)` while told and the flow is more than `HOT_WATER_RISE_K` (5 K)
  above the setpoint; `min(position, HOT_WATER_WIDER × limit)` (1.5) once hot water is no longer
  believed. It closes at once and whole, also by more than 20 %, and never opens the valve. It
  remembers nothing: it is worked out anew at each step from that step's target and flow, so a
  changed target, a second draw, a restart or a failed write need no rule of their own.
- **R3, the quicker reopening:** at every step with hot water, commanded to heat, with X not
  standing and the setpoint a finite number, `x_over_at` is set to now, so the 48 s of the
  reopening hold from the 22nd minute of a long hot water and for `REOPEN_S` (10 min) after the
  last step with hot water. While told, R1 lets nothing open.
- **R5, closing in proportion** (`_in_proportion`): where `over` (the mixed water − T) is more than
  `min(CLOSE_IN_PROPORTION_K (3), max(0, highest − T) + VALVE_DEADBAND_K)`: the place is
  `position × (5 / (5 + over)) ^ WATER_SHARE_POWER`, and the move is `min(move, max(place −
  position, −CLOSE_IN_PROPORTION_STEP_PCT))` (10 points). With or without hot water, never less
  closing than the loop.
- **`ValveRule`** (a `StrEnum`) tells which rule holds the valve, worked out at every step at which
  the drive is decided, the first that is true: `step` (X stands), `hot_water_limit` (a limit of
  R2 applies and the position is no lower than it − 1 %), `hot_water` (only closing), `proportion`
  (R5 applies), `reopening` (the integral time is 48 s), `loop`. It is `ValveDrive.rule`, which
  does not count where two drives are compared, and is `None` where the valve is closed, held,
  handed back or on a controller's target.
- Without the boiler's measured water a step commands nothing (`_boiler_link`): the valve stands
  where it is, the safety apart, and after five such minutes within ten control hands back and the
  valve closes. R1's case of an unknown water is a guard for it. A safety close, a hand-back and
  "Hot water has priority" off (then R1 to R4 do nothing; R5 holds) keep their place in the order of
  precedence.

**The circuit the boiler mixes (`core/second_circuit.py`, `second_drive.py`; W32).** A circuit of
the kind `through_boiler` (`CircuitControl.THROUGH_BOILER`, at most one) has its own water written
beside the first circuit's: over ESPHome the second circuit's setpoint number and its enable
switch (the sensors `ch2_present` and `ch2_active` read back), on EMS-ESP without a control unit
the mixing module's set flow temperature, read back as the module reports it, and its pump
(`pumpstatus`), switched on only once the module shows the plugin's water (`SecondDevice`). The
pure rules (`core/second_circuit.py`) decide what is written and when the circuit alone is given
back (`SecondFault`; `CONFIRM_TIMEOUT_S`, `GIVE_BACK_WRITES`); `SecondStep.cap` holds the boiler's
water at the circuit's highest while a module may still hold a warmer value. `second_drive.py`
reads the entities and writes. A write that fails is told and made again, the circuit's fault
never stops the first circuit, and the boiler's request counts the excess the boiler adds itself
(ESPHome) or the plugin adds (EMS-ESP). Other connections are refused by blockers
(`second_circuit_*`); `one_direct_circuit_only` now says only that no heating circuit is set up.

**The probe (`core/probe.py`, the setpoint's guard in `core/guards.py`; W32, Q2).** Where the
read-back is the boiler's own report (EMS-ESP; a picked entity), a read-back above the request
starts a probe (`Probe`, `ProbePhase`: `raised`, `returning`; `ProbeVerdict`): the request plus
2 °C once, never above the highest water allowed, judged from 2 to 5 minutes on the reported
setpoint (`follow_raised`); then the plugin's own request again (`follow_return`). The earlier
value that shows is the boiler's lowest water (`ControlState.boiler_lowest_water`; an accepted
value may move by at most 2 °C an hour, `may_move_to`, `move_to`; at most three probes in 24
hours), the request that shows is another controller. A probe that cannot be written ends at the
next step with no verdict. A read-back of 0 is judged only after 2 minutes, with the setpoint
sent again at the second step, and the fourth separate 0 within an hour counts as the guard's
second change (R6.4). Over ESPHome and on the OTGW no probe is made: their read-back repeats the
plugin's own value.

Control state's attributes of W32, none of them recorded: `water_basis`, `water_groups`,
`water_rooms`, `water_unknown_rooms` (`core/water_source.py`, `sensor.water_source_attributes`),
`setpoint_probe` (`raised` or `returning`) with `setpoint_probe_value`, `boiler_lowest_water`,
and `second_circuit` (phase, target, read-back, fault). The binary sensor
`alarm_second_circuit_lost` rises while the circuit the boiler mixes is given back.

**Outdoor cut-off (`core/outdoor_cutoff.py`, `follow_cutoff`).** Central heating held off above
an outdoor temperature. A pure function, followed at every control step, control on or off, on
the outdoor value the curve uses (`core.curve.OutdoorState`: the lower of the current reading
and its mean, and its source). The option's keys are in the control section of the entry's
options: `outdoor_cutoff` (on by default), `outdoor_cutoff_temperature` (default 20 °C, 10–30 °C
in steps of 0.5 in the form) and `outdoor_cutoff_band` (default 1 K, 0.5–3 K); the point where
heating returns, threshold less band, never lies below `RETURN_FLOOR_C` (9 °C). In `core` the
option is off unless given (`ControlConfig.outdoor_cutoff`); the defaults live in
`control_config.py` (`CUTOFF_DEFAULTS`) and are not written into the stored options until the
user changes them. A stored value that cannot be used (`parse_outdoor_cutoff`,
`CutoffProblem`) keeps the cut-off off with the status `invalid`, control runs, and the repair
issue `outdoor_cutoff_invalid` names the stored values. The state (`CutoffState`) has the
statuses `off`, `holding`, `below`, `no_live_reading` and `invalid`. Rules: holding starts
strictly above the threshold and ends at or below threshold less band; a lost reading keeps the
curve's last value for its hour (`DEFAULT_HOLD_S`), then the weather entity decides where there
is one (at once where the monitor's check rejected the sensor); a live source that has not
reported for `FROZEN_S` (6 h) is let go; no live reading means no hold, and the day's mean is
never compared. Nothing is stored: after a restart the cut-off starts "not holding". In the
controller (`_want_heat`) it sits after the boiler's fault and the limit of open valves, which
wins over it, and before VT's call: while it holds, heating is off, and the reason `outdoor_cutoff`
shows where VT would call (else VT's own "nobody calls"), as at VT's "off"
(CH off on OpenTherm, `selflowtemp` 0 on EMS-ESP, the heating switch or the relay off);
hot water is not written, and a circuit run by other automation that asks still heats. VT's
holds end at once, the mixed circuits' claims are cleared as at "Stopped", and the comfort
correction is frozen. It shows in `ControlStatus.cutoff` and, as attributes of Control state,
`outdoor_cutoff`, `outdoor_cutoff_since`, `outdoor_cutoff_threshold` and `outdoor_cutoff_band`
(`entity.py`); the binary sensor "Outdoor cut-off" (`binary_sensor.py`, unique id
`<entry>_outdoor_cutoff`) exists only with control and the option on and is on while control
holds heating off by it; the history keeps it as the series `outdoor_cutoff` (`core/history.py`),
where VT's call is no longer counted as heat asked of the boiler while it holds, so the analyses
of stops, starts and breaks (`core/stops.py`, `core/starts.py`, `core/breaks.py`) leave out its
spans; `core/daily.py` marks a day it held while VT called, and `core/building.py` leaves out
such whole days. The journal has the kinds
`cutoff_start` and `cutoff_end` (`core/journal.py`), with the value, the threshold and the
source, and none inside the band or while control is off. The entry's migration to minor
version 35 writes nothing into the options; where control is set up it raises the one-time
repair issue `outdoor_cutoff_on` (Home Assistant's confirm flow), removed once the stored
cut-off differs from its defaults, or the entry is monitoring only.

**The limit of open valves (W61; `core/valve_guard.py`, `core/valve_watch.py`,
`boiler_decider.py`).** Heating starts only once the rooms' valves are open enough together, and
stops once they stay too shut; off by default (the setting's answer "No, alarm only"). The rules, the numbers and what the user sees are
in [the scope](../specification/scope.md#7-features-by-stage) and the user guide; this part says
how it is built.

- **The modules.** `core/valve_guard.py` is pure: `follow_guard` takes the rooms as `GuardRoom`s —
  each with its `Opening`s as `VThermLink.openings` reads them (section 1), whether the room asks
  (`room_asks`), its `way` behind a mixing valve the plugin runs, and whether VT has started it —
  adds the openings up in percent points and gives a `GuardState`: `off`, `invalid` (a stored value
  cannot be used: it holds nothing), `free`, `opening` (only a relay's opening time is waited for),
  `held` (valves too shut), `small_rooms` (below) or `locked` (a room that asks has an opening that cannot be read, or
  never tells one). In a burn two clocks run: `below_since` against the set wait, and `shut_since`
  against `SHUT_HOLD_S` (3 minutes), which runs only while every device is read, every room names one
  and tells it, all are shut and no bypass is ticked; the first to end holds. Both are kept through
  the step that ends the burn. Beside it: `guard_problem` (the bounds, one check for the form and for the reader
  of stored values), `opening_time_s` (the opening time of a relay: the longer of the plugin's own
  field and VT's activation delay, up to 5 minutes of it) and `shown_sum` (the sum rounded down, the one figure
  every place that shows it uses). `core/valve_watch.py` is pure too: the lock's alarm
  (`follow_lock`), a valve or relay lost for 10 minutes (`follow_lost`) and rooms held for an hour
  (`follow_long_hold`, `long_held`), to which `control.py` gives no marked room (W66, F6 of W67), never. `boiler_decider.py` is the decider, below. There is no module of its own
  for the openings: they are read in `vtherm_link.py`.
- **Rooms too small to heat alone** (W66; `core/small_rooms.py`, pure). `follow_small_rooms` judges at
  each step which of the marks of `GuardConfig.small_rooms` count, and sets `GuardRoom.small`. None
  counts where no unmarked room names a device and tells its opening (one VT has not started, also
  one disabled in VT, counts as there only for `READ_ALL_S`, 10 minutes, after the guard's first step), or where the lock's own cause stands in the rest of the house: an
  unmarked room that locks (`locks_heating`), or a circuit's way that cannot be read. Near freezing it
  judges nothing: while a room lifts the limits (below) the guard counts no mark at all.
  `_judge_marks` in `core/controller.py` calls it after each reading of the rooms, before the
  guard. `follow_guard` then caps the sum (`_capped`): `min` of the marked devices' sum and the unmarked
  ones', added to the latter; 0 while a marked device is open and no unmarked one is; a device that
  both name is unmarked; rooms outside the boiler on purpose (`GuardRoom.outside`) add theirs and lift no
  cap. The status `small_rooms` stands between `opening` and `locked`: with every
  relay that is on in full, the sum with no mark would reach the start and the capped one would not. For that question alone a relay of a marked room that asks counts
  in full also while it is off (`_as_called`), as VT may call on through its off part. `sum_pct` is the
  capped sum, `all_pct` the one with no mark (`None` where no mark counts), and `small_rooms` names the
  rooms whose mark counts. Control acts on `sum_pct`; what a user is shown is `told_pct`: `all_pct`
  while the status is `held` or `locked`, else `sum_pct`. The 3 minutes of `shut_since`, the relays' times and W9's `open_sum` do not
  know the marks.
- **Near freezing** (W67; `core/near_freezing.py`, pure). `follow_near_freezing` keeps a `FrostWatch`
  (`near`, `read_at`) for every room, those that keep the limits too, from the step before and the rooms
  as they read now. A room is near from a reading below `FROST_BELOW` (7 °C) until one of `FROST_RELEASE`
  (9 °C) or more; equal is equal. Only a real reading says either: fresh, from −30 to 45 °C and trusted, or
  measured by VT less than an hour ago (`ZoneState.temperature_at`). With none, what was known stays for
  `UNKNOWN_HOLD_S` (an hour) from the last one; then the room is not near. A thermometer that hangs with
  an old value stays believed as long as VT believes it. A measurement VT dates later than now (a clock
  set back) tells nothing, and the tools say "not known" (`None`) where no real reading is under an hour
  old. The watches stand in
  `ControlState.near_freezing`, in memory only, and a new session keeps them (`core/loop.py`).
  `lifting_rooms` names those near freezing that ask, are not outside the boiler on purpose and are not in
  `GuardConfig.frost_kept`; `follow_guard(..., may_lift=…)` then sets `GuardState.lifted_by` to those whose
  own way is not surely shut (rule 13: their water passes, and an opening counts above `SHUT_PCT`, or
  cannot be read, or a relay is on and opening). Where it is not empty no mark counts
  (`small_rooms` empty, `all_pct` `None`), nothing locks, and in a burn a way ends both waits; a way that is only opening does not, so a relay on for
  less than its opening time at each cycle cannot keep a burn going for ever: a way that is only
  opening puts the hold off by one opening time at most, also where several rooms' relays take
  turns, and it is over as soon as one of them has opened. Before a
  start the state is `free` (a room with a way, or the sum at the start) or `opening`. The step runs the
  rooms' valves, the watches, the marks and the guard, in that order. `ControlUnit.limits_lifted_by` and
  `near_freezing` give them to the sensor, the page, the diagnostics and the tools (`limits_lifted_by`
  is empty while control does not set the boiler's heating, and `None`, not known, before the first
  step, after a failed one and while control waits for data); a debug line tells when
  the limits are lifted and when they count again.
- **Where it stands in a step.** `ControlUnit._inputs` reads the openings only while the limit, or the
  option that holds valves open (W9), is on (else nothing more is read than without it) and, for each circuit run by other automation that
  has its own way for the water, the entity that says whether that way is open (`read_way_open`).
  In `decide` (`core/controller.py`) the guard is followed at every step, control on or off, after
  the outdoor cut-off and before `stopped`. "Heating" for it is `ControlState.heats_rooms` — heat
  commanded for any cause but a circuit that passes the guard — while the plugin controls, else a
  kept "heat" restored at a restart. Each of the four holds (`held`, `small_rooms`, `locked`, `opening`)
  ends the holds through VT's delay (I23) and VT's "off" (I26). All but `opening` also end the rooms' claims
  on the water, as the cut-off does; `opening`, an ordinary start, ends them only beside a circuit
  that passes the limit.
- **Who wins** (`_want_heat`, one function for both paths). The first row that applies decides:
  control off, handed back, latched or blocked (nothing is written); the boiler's link lost; the
  boiler's own fault (off); the least pause (off, for every asker; below); a circuit of other
  automation that asks by its entity and passes the guard (on); the guard holding (off, every circuit, also the second circuit the boiler mixes
  itself, also in the recognition period); the outdoor cut-off (off; a circuit that asks still
  heats); VT's call, in its delay or the hold of its "off" (on); a circuit that asks through its
  rooms (on); else off, with the reason `only_held_valves` where VT would call for held valves alone
  (W9, below). While the guard holds, only circuits that pass it ask, for heat, for the
  water and by name. Hot water stays the boiler's own: the guard turns heating off and leaves it.
  The reason shown for a hold is the guard's only where VT would call or a circuit asks, and the
  lock is always named; otherwise VT's own ("nobody calls"). Whether VT would call comes from the
  decider's last question where there is one, else from VT's helper; the rooms stand for VT's call
  where VT asks a decider and the plugin does not know its answer: it has not been asked yet, or
  Zone Boiler Demand or another plugin holds the place, also lastingly
  (`ControlInputs.rooms_decide`).
- **What it gives out.** `ControlDecision.held` (`HeldReason`: `valves_too_closed`,
  `small_rooms_wait`, `valves_not_known`, `least_pause`, `outdoor_cutoff`, `only_held_valves`), `may_start` and `heat_wanted`; in `ControlStatus` also
  `guard`, `held_known` (false before the first step and after a failed one) and `lock`. The binary
  sensor `heating_held` ("Heating held"; `binary_sensor.py`) is on while `held` is set, off while
  nothing is held, and unavailable while `held_known` is false; only `reason` is recorded beside it,
  the attributes `may_start`, `start_above`, `stop_below`, `openings_sum`, `openings_not_known` and
  `limits_lifted_by` (W67: the thermostats that lift the limits, a list, `None` where the guard is not
  known) are not. It exists wherever control is set up, off where no hold is switched on. The codes of
  `HeldReason`, `CallReason` and `NoHeatReason` and the unique IDs `<entry>_heating_held`,
  `<entry>_boiler_called` and `<entry>_no_heat` are an interface other plugins read: none is renamed;
  a new one goes into the guide's table (4.16), which `tests/test_docs.py` holds to the code. The
  control alarm
  `VALVES_NOT_KNOWN` (`alarm_valves_not_known`, attributes `rooms`, `valves`, `circuits`; no
  reaction, no latch) is the lock's, and comes with one repair, `valves_not_known_<entry>`
  (fixable: its button stores `valve_guard: False`, "No, alarm only", in the options, which reloads
  the entry), whose
  text is one of four: `valves_not_known`, `valves_never_told` (only rooms that never tell an
  opening are named), each also with `_frost` where a room is near freezing and does not lift the limits; the lock and its
  alarm end where a room lifts them; and the event `vtherm_smart_boiler_valve_lock`. The repair's button changes
  nothing and says `not_running` while control does not set the boiler's heating (`ControlUnit.sets_heating`), and
  `lock_over` once the lock is over. The warnings `valve_opening_lost` and
  `rooms_held_long` are repairs that cannot be fixed; the second never names a room marked as too small to
  heat alone. The Heat call's and Control state's reasons
  add `valves_too_closed`, `small_rooms_wait`, `valves_not_known` and `valves_opening`. The low-flow alarm
  (`core/alarms.low_flow`) has clocks of its own, apart from the limit's: 3 minutes of the flame on
  without a break (`LOW_FLOW_BURNING_S`), 5 from its going out or with it never known
  (`LOW_FLOW_HOLD_S`), 8 of the whole stretch whatever the flame does (`LOW_FLOW_LONGEST_S`). The
  phase and its start are kept in the alarm (`burning`, `phase_since`); a flame not known leaves the
  phase as it was. It is not judged, with the reason `circuit_own_way`, while a circuit of other
  automation ticked as having its own way asks and its way is not read shut. Nothing in control
  reads it.
- **The decider** (`boiler_decider.py`, `BoilerDecider`; `DeciderState`: `off`, `smart_boiler`,
  `zone_boiler_demand`, `other`, `not_supported`, `waiting`). VT 14 asks it before its boiler's
  command (`decide_central_boiler`), and it answers from memory, never by reading or asking
  anything: `False` ("no heat") while `heating_held` is on, else `None`, and VT's own thresholds
  decide. Never `True`: VT would obey it even in "Stopped", and the plugin has no use for it.
  `None` also before the first step, with control off, blocked or handed back, and at a failed
  step. It keeps the `threshold_decision` of each question, which is what VT's thresholds say, for
  "would VT call". It registers last in the setup, after everything that can fail, where control is
  set up and the limit, the cut-off or the least pause is on or a valve may be held open
  (`may_hold_valves`: not beside a bypass), and leaves with the entry's unload. At the registration VT decides anew by itself; after that the plugin asks it
  (`request_central_boiler_decision`) whenever its own answer changes, never inside an answer;
  "not configured" and "not supported" are caught. With Zone Boiler
  Demand set up it never registers: that plugin reads the sensor and tells VT. It leaves the place at
  Home Assistant's announcement of a Zone Boiler Demand entry added or enabled, before that plugin's
  setup, and registers at its removal; at its disabling, or where another plugin holds the place,
  it tries again at each step until the place is free. After VT's reload it looks at each step
  whether it is still the registered one, and registers again only where VT made a new API object.
  A VT that asks no decider (before VT 14) leaves it `not_supported`, and the
  plugin holds the boiler all the same: nothing that protects the boiler rests on the answer.
  Diagnostics show its state.
- **The three stores it adds to.** The last command in the control store keeps `rooms`, whether the
  rooms were heated (`core/loop.LastCommand`; a store without it, or with anything but a flag, reads
  as not known): after a restart a burn kept for the rooms is judged by the limit, one kept for a
  circuit with its own way is not; beside it `stopped_at`, the last stop (below). The history keeps a
  series `held` (`core/history.py`, `HoldKind`: `none`, `idle`, `held`, `small`, `opening`, `pause`, `shown`, `shown_pause`, `shown_small`)
  beside the cut-off's, which stays as it is; the control
  unit records it at each step, and read back from the recorder it is `shown` (`shown_pause` where
  the sensor's `reason` was the least pause, `shown_small` where it was `small_rooms_wait`) or `none`. The copy of
  the history (`core/history_store.py`) keeps it as a text series, named only where it holds
  something; an older copy without it reads as before. The journal has the kinds `valves_held`
  and `valves_held_end`.
- **Who reads the holds.** VT's helper off by the plugin's own "no" does not mean "VT does not
  call", so the history says which it was: `heat_asked` is false where a hold stood, and the analyses leave
  held time out or mark it — `core/stops.py` (a hold is neither a rest nor a call with heat),
  `core/starts.py` (a start that follows a hold has the trigger `hold`, and the cause `holds`; one
  that waited in the least pause alone has `pause` and `pauses`; one after the wait of rooms too small to
  heat alone, `small` with no `held` in it, is told as with no hold),
  `core/breaks.py`, `core/daily.py`, `core/water_bands.py` and `core/alarms.py` (a burn a hold
  ended is no sample, and counts for no unstable ignition), `core/zone_call.py`, `core/off_hold.py`
  (no sample for I26's length), `core/long_run.py` and `core/building.py` (a day held over 6 hours
  is left out). With the limit, the cut-off and the pause off, and no hold kept from before, the
  series is empty and every result is as without it.
- **The page and the tools.** The page reads the sensor's attributes and the Heat call's reasons
  (`frontend/src/valves.ts`); for a past moment it tells the recorded reason in words and no figure
  (the sensor is not in the timeline, so today's figures would be false). It adds the card "Open valves" to the checks, the alarm to the alarms, the two
  journal kinds and the split's `hold`. The assistants' status tool gives `control.valve_guard`
  (`on`, `held`, `heat_wanted`, `reason`, `may_start`, `openings_sum`, `start_above`, `stop_below`,
  `not_known`, `locked_rooms`, `locked_circuits`, `small_rooms` and `small_rooms_count`, both `null`
  while the limit is off, `status`, `problem`, `limits_lifted_by` and `limits_lifted_by_count`,
  `alarm_cannot_come_because`); with `small_rooms_wait` the page and the journal give no figures; the flat readings and the journal's kinds have
  the new names. Diagnostics hold a section `valve_guard`, with `sum` (`sum_pct`), `all_pct`, `small_rooms` (whose mark
  counts now), `limits_lifted_by` (the rooms that lift the limits now) and `near_freezing` (all the
  rooms near freezing, whether or not they may lift the limits).

**The least pause after heating (W4; `core/least_times.py`).** Once the plugin has turned heating
off, nothing starts before the pause is over; off by default. The rules and what the user sees are
in [the scope](../specification/scope.md#7-features-by-stage); this part says how it is built.

- **The module.** `core/least_times.py` is pure. `PauseConfig` (`on`, `minutes`: 3 to 10, 5 when
  switched on), `pause_problem` (the bounds only, one check for the form and for the reader of
  stored values) and `follow_pause`, which never raises and takes the last stop, whether the plugin
  heats now and the clock, and gives a `PauseState`: `status` (`off`, `invalid`, `free`, `pausing`),
  `stopped_at` and `until` (its end, only while it runs). It is followed at every step, control on
  or off. It never holds a burn (`free` while heating), takes the minutes as they are now (a change
  in a pause acts at once), and a stop later than now — the clock set back, a stored moment from the
  future — counts from the step that found it.
- **Where it stands.** `decide` reads `heating` from the step that turned all heating off, the second
  circuit's too, for any cause but a hand-back (`_heat_asked`); the stop is `LastCommand.stopped_at`
  (`core/loop.py`), stored with the command at once, and `ControlInputs.restored_stop` gives it back
  at the first step after a restart, also where the command itself is not taken; missing or not a
  number reads as none. In `_want_heat` it is the row after the boiler's fault and before a circuit
  that passes the limit: off for every asker, frost calls and ticked circuits included. In the
  recognition period a kept "heat" goes on. VT's "on" in a pause counts as never applied: no hold of
  VT's "off" (I26) and none through its delay (I23) follows from it. The claims on the water stay.
  `ControlConfig.least_pause`, `ControlState.pause`, `ControlDecision.pause` and
  `ControlStatus.pause_until` carry it.
- **What it gives out.** `HeldReason.LEAST_PAUSE`, `Reason.LEAST_PAUSE`, `CallReason.LEAST_PAUSE` and
  `NoHeatReason.LEAST_PAUSE`, all `least_pause`, above the limit's and the cut-off's; shown as the
  reason only where the hold keeps a call back. `held` ends one of VT's activation delays (`vt_delay_s`,
  where known and above 0) before the pause does; from then `held` is what the limit or the cut-off
  says and `may_start` stays false to the pause's end. Not known or 0: held to the end; a delay longer
  than the pause: never held. "Gives no heat" is on through the pause while a room calls or asks, and
  through VT's delay right after it. `core/valve_watch.py` counts time without heat in a pause as in
  VT's delay after a hold; its warning stays the limit's.
- **The history and the analyses.** `HoldKind.PAUSE` is wanted heat kept back by the pause, in the
  kinds that keep heat back, and kept also in its last moments, when `held` is over but heat still
  waits; read back from the recorder it is `shown_pause`, by the sensor's `reason`, or by the
  settings where no reason was kept. The step that ended the burn is recorded as without the pause
  (`ControlDecision.without_pause`), so a pause never ends a burn in the analyses, and the limit that
  did stays named, in the sensor's `reason` at that one step too. Time in which the limit keeps
  wanted heat back as well is `held`; read back from the recorder it stays `shown_pause`. A break is classed as without the pause, heat wanted in it is a call
  (`core/stops.py`), and a call that comes back after a step with nobody calling is a return at once
  (`History.wanted_held_again`), but never the request of a circuit of other automation
  (`_called_in_pause`). `Trigger.PAUSE` and `Cause.PAUSES` in `core/starts.py`, with the
  split's `pause` count and an advice; `Trigger.HOLD` where the limit ended the burn before or held on after. The journal
  tells no pause: there may be dozens a day; a hold of the limit that goes on after it is told from there.
- **The settings and the tools.** The keys `least_pause` and `least_pause_min` in the control section
  (`control_config.parse_least_pause`, in the manner of `parse_valve_guard`: off or missing gives
  none; a value `pause_problem` refuses keeps it on and invalid, so it holds nothing; the repair issue
  `least_pause_invalid_<entry>`, a warning that cannot be fixed, is raised or deleted at each setup).
  The form shows them at the advanced level after the limit's fields, where VT asks a decider or one is
  stored, and refuses a length outside 3 to 10 on its field (`least_pause_out_of_range`). The
  sensor and the decider exist and register also where only the pause is on. The assistants'
  status tool gives `control.least_pause` (`on`, `problem`, `minutes`, `waits`, `ends_at`) and the
  flat reading `least_pause_ends_at`; the diagnostics a section `least_pause` (`settings`, `problem`,
  `waits`, `ends_at`). `waits` is none while not known.

**The last valves held open until the pump stops (W9; `core/valve_hold.py`, `valve_writer.py`).**
The closing of the last open valves is put off until the boiler's pump has stopped, and the plugin
then writes it; off by default. The rules, the risk and what the user sees are in
[the scope](../specification/scope.md#7-features-by-stage); this part says how it is built.

- **The modules.** `core/valve_hold.py` is pure: `follow_run` follows the burn and the pump after it
  (`WaterRun`), `never` names what forbids a hold, `may_begin` judges a closing VT asks for, `ended`
  says why a hold ends (`Cause`), `announced_s` how long VT is told to wait, and `judge`,
  `write_due`, `written`, `read_back_due` and `stuck` follow the closing. `valve_writer.py`
  (`ValveWriter`, one for each entry) is **the only module that writes a room's valve**. It writes the
  closed value VT asked for to the opening entity, and 100 minus it to the closing entity where there
  is one: never an opening, never wider than the valve stands. It writes only a valve VT regulates
  (`regulates_valve`). Where the thermostat was changed meanwhile, the note goes and the repair
  `held_valve_left` tells it, unless another thermostat names the valve now.
- **VT's question.** VT 14 asks a feature manager before it writes a valve it regulates and waits 10
  seconds. `VThermLink.hold_room` gives the room as the rule sees it (`HoldTold`), `valve_entity` the
  entity's position, range and step, and `thermostats_naming` which thermostats name it. Where
  `may_begin` allows it, a note (`HoldNote`) is stored first, and only once it is on the disk, within
  2 s (`STORE_S`), is VT answered: the plugin writes this valve, with the closed value and the time
  (`settle_sec`). From then on VT takes the valve as closed. Any failure or doubt gives no answer, and
  VT writes as ever.
- **Races.** VT's word is the last one a valve gets. A question or a report that opens a valve takes
  its note away at once; each writing looks for the note first, and a question waits for the writing in
  flight (one lock for each valve, 8 s at most, `WRITE_S`). Of two questions about one valve the newer
  rules. A writing that took longer may still arrive: until the valve is read or takes a later writing
  in time, an opening by VT is watched, and where the valve then reads closed, `shut_by_us` names it.
- **The clock.** The writer has a step of its own every 10 s (`TICK`), apart from control's. Control
  tells it after each step what it saw (`HouseSeen`), and `None` after a step that failed. Control
  silent for 60 s (`SILENT_S`) counts as knowing nothing, and every hold ends. The sum of the other
  valves comes from `open_sum` in `core/valve_guard.py`, the guard's own.
- **In control.** `core/controller.py` takes VT's call, and its activation delay, as VT's "off" where a
  valve is held, every room is known and none calls but held ones (`_only_held`, `_without_held`),
  outside the recognition period. `held` is then `only_held_valves`, below the cut-off in the order,
  and the decider answers VT "no". The hold of VT's "off" (I26) runs from there. `core/demand.py`
  leaves a room with `valve_held` out of the calls and of the claims on the water. That is a room with
  a valve held, or closing for less than 10 minutes (`held_rooms`); one whose valve is stuck is the
  alarm's, and its room counts as any other. The guard's sum counts a valve with a note as 0 points
  (`Opening.held`), but not as shut in the rule of 3 minutes. Without the limit no hold begins beside
  a room that is not known; with it one may. The history records this time as
  `idle`, since no wanted heat is kept back.
- **Start, stop and a crash.** The notes are in a store of their own ([6](#6-persistent-state)). At a
  start they are loaded; the repair of a valve left open stays until its note is dropped, as the valve
  reads closed or was moved. Each is worked off, with the option
  off too: written closed unless VT wants the valve open, by the share VT applied or by what it last
  asked (`last_asked`); with neither told, closed after `SHARE_WAIT_S` or the room's cycle and a minute,
  whichever is longer. At an unload and at Home Assistant's stop every held valve is written once more
  within 5 s (`STOP_S`), and the notes stay, so the next start reads each valve back.
- **What it gives out.** The binary sensor `valve_held` ("Valve held open"; attributes `rooms`,
  `valves`, `zones`, `since`, of which `zones` is not recorded), there where the option is on and VT
  lets a valve be held, or a note is left. It is on for a valve held or closing in time
  (`HeldShown.for_pump`), not for one that is stuck. Then the control alarm `VALVE_NOT_CLOSED`
  (`alarm_valve_not_closed`, attributes `rooms`, `valves`; no reaction, no latch), judged with control
  off too; the repairs `valve_not_closed`, `valve_shut_late` and `held_valve_left` (section 6); the
  journal's kinds `valve_hold` and `valve_hold_end`, the second with its cause, one pair for each room
  from its first valve held to the last let go. The page names the room "held open for the pump". The
  assistants' status tool gives `control.hold_last_valves` (`on`, `can_act`, `cannot_act_because`,
  `held_count`, `held`, and `not_held`, `not_held_count`), the rooms tool `held_open` for each room
  (none while not known), the diagnostics a section `valve_hold` (`on`, `vt_lets`, `valves`,
  `shut_by_us`, `not_held`). **Why a valve was not held (W68):** for each valve VT closed itself
  while the option is on, `ValveWriter` keeps the last cause (`NotHeld`: room, valve, the `Cause`
  `may_begin` or `never` gave, when), dropped once the valve is held, its room goes or the option is
  off (`not_held`); the page's texts `journal.valve_not_held_<code>` and `journal.valve_hold_end_<code>`
  give the words. A room's thermometer that has not reported since the plugin's start is not trusted
  (`room_trusted`), so the cause is `not_trusted` until it does. Nothing of it changes what is
  written to a valve.
- **The setting.** `hold_last_valves` in the control section, a flag; anything but `true` reads as off.
  The form shows it only where VT lets a valve be held (`vt_holds_valves`, from VT 14; `hold_shown`).
  Stored on, it is then shown at both levels, whatever else holds, so that it can be switched off. Else
  it is shown at the advanced level, where no bypass is ticked and a room has a fitting valve
  (`holding_rooms` in `control.py` by the circuits) or VT has handed over no room. `hold_notes` says why
  it does nothing (`hold_note_bypass`, `hold_note_no_flame`, `hold_note_no_room`) or seldom acts, and
  which rooms it leaves out. What is stored stays while hidden. Switching it on while VT has handed over
  no room, at a first setup or as VT reloads, is refused (`hold_last_valves_no_rooms_yet`).

**Zone watch (`core/zone_watch.py`, `follow_zones`).** The recognition period after a start
(at most 10 minutes), each zone's grace period, and the case where every zone is unknown. Since
W32 it also notes since when each room VT gives nothing of has been so while another room is
known (Q1): the repair `rooms_silent` names them after 10 minutes, for information only.

**Guards (`core/guards.py`, `plan_write`, `classify`).** What may actually be written, whatever
the controller asks for: nothing to the boiler's persistent memory, a write-rate guard, repeats
where a value expires. They judge the read-back and sort a change the plugin did not make into a
lost command, a value ignored from the start, a clipped value or another controller.

**Hot water for control (`core/stuck_draw.py`, `judge_draw`).** While hot water runs, the guards,
the hand-back's watch and "no sign the boiler heats" judge nothing. Control reads hot water through `draw_now`: as the monitor's `dhw_now` — "hot water
active", else the flame on while "heating active" is off —, but a run read on for over 2 h without
a break (`STUCK_DRAW_S`; an unknown stretch is no break, a reading off ends it), its start from the
history, is no draw. A warning names the signal (`hot_water_signal_stuck`,
`heating_signal_stuck_off`) until it does the other thing once. A mixing valve the plugin runs
judges hot water by a mark of its own (`_dhw_run_since`, 20 minutes believed, 2 hours at most; see
"A valve while hot water heats" above), not by this module.

**Relay (`core/relay.py`).** An on/off boiler switched by a relay: what is written to it, what
its reported state means, and whether the boiler shows that it heats.

**Hand-back (`core/hand_back.py`).** The evidence of a hand-back: what shows a release, when a
steady third value means another controller holds a target, and when a two-valued target's
change is a lost command. The control unit writes the three parts and retries until confirmed.

**Writers (`transport/writers.py`).** The only code that writes the boiler's own commands: a
writable entity, the OTGW through HA's `opentherm_gw`, the OTGW firmware over MQTT, or a relay. Two
other modules write entities of their own: `mixing_drive.py` (the mixing valves) and
`heat_now_return.py` (a value the removed "heat now" still owes). Each writer knows the services it
may call (a test checks the list); a failed write raises `WriteError` and is never assumed applied.
Reading the boiler is in `transport/entities.py`, which writes nothing.

**Configuration (`config_flow.py`, `config.py`, `control_config.py`).** The setup and options
forms, and the control options as core objects with the blockers that keep control from
starting. Both flows are one menu of sections; control is four of its items, each one form —
the control device, the boiler water temperature (it also holds the fall's rate, `fall_k_per_min`, where `config_flow.fall_applies` says so), the link with
Versatile Thermostat, the settings for a boiler that does not listen (`CONTROL_ITEMS`) —, each shown where it applies and opened with the write path's
own checks (`_control_path`). A form shows itself again with the fields an answer reveals
(`entity_form_fields`, `relay_form_fields`); a value whose field is hidden is kept. Control reads its section with the connection's MQTT topics and the signals'
read-backs put in (`with_boiler_inputs`): each value is stored once. The rooms are VT's
(I12.11): the options keep only how they map to the circuits. With one circuit every room is
its, and it stores only which rooms have underfloor heating and convectors. With several, each
circuit lists the rooms it feeds and, of them, those with underfloor and with convectors, and,
of a room it feeds only in part, its devices (`devices`, by room — the form resolves each
device to its room through `vtherm_link.room_devices`); a room may be in two circuits only so.
`config._zones` reads the mapping, and `Installation.with_rooms` puts it together with the
rooms VT hands over at each refresh and control step. The outdoor mean's time constant is read
from every room of the house (`control_config.house_emitters`, I28.2), one value for every
curve. A circuit behind a mixing valve the plugin runs (I28.1) stores `mixing_target` (`fixed`
or `curve`, `curve` by default), `mixing_temperature` (20–70 °C), `mixing_slope` (0.2–4.0; stored at
the circuit's save from its rooms, 0.5 where all are underfloor, else 1.2) and `mixing_shift` (−15
to 15 K, 0 where none is stored) — both changed on the page, not in the circuit's form (I28.9) —,
`mixing_drive` (`target` or
`position`, `target` by default), `mixing_target_entity` or `mixing_valve_entity`, and
`floor_limiter`; its `max_flow` and its `flow_entity` — the mixed water's sensor — are required.
No migration: entries stored before keep their circuits as they were. The form refuses what is
missing or mixed up (`config_flow.circuit_mixing_error`: the sensor the boiler's own flow, an
entity in another role, a target entity that takes no temperature or nothing at or below the
maximum, a valve that takes no position from 0 to 100 %); `control_config.mixing_blockers`
blocks control on the same for options that reach the plugin without the form
(`mixing_incomplete`, `mixing_entity_in_two_roles`, `mixing_floor_limiter_not_confirmed`), and
`mixing_on_relay` on the relay path. `control_config.mixing_margin_short` finds a mixed
circuit whose maximum plus its excess is above the cap of the boiler's water; the control unit
raises the warning `mixing_margin_short_<entry>_<circuit>` at its start and deletes it at its
stop. `repairs.py` holds the repair flows (for example confirming a hand-back done by hand),
and the issue `room_cannot_call` (I22.17, `core/zone_call.rooms_cannot_call`; I24.3: one per
room): a room VT's central boiler can never call for alone on both of its thresholds, once it
waited 3 hours at full demand over the last week, VT's activation delay left out
(`CANNOT_CALL_WAIT_S`, provisional), with its wait, VT's thresholds and its power and devices;
left as it is while either threshold is not known, or while VT has not handed the room over,
and gone once it can call, is unticked or removed. The plugin changes nothing in VT. Where Zone
Boiler Demand has a config entry that is not disabled (`vtherm_link.zone_boiler_demand_set_up`,
also under its first name `vtherm_fine_grained_demand`), no room is judged, the issues go, and the
cause `vt_setup` of frequent starts reads as `vt_calls` (`core/starts.without_thresholds`). A room
marked as too small to heat alone is not judged, and its issue goes, while the limit of open valves is set to hold
heating (`ControlUnit.small_rooms`); the evidence of frequent starts gives it the answer `marked`.

Also in the configuration:

- `core/installation.py` — the installation: one boiler, its circuits and the rooms on each
  circuit. The options keep only the mapping of rooms to circuits, and `Installation.with_rooms`
  joins it with the rooms VT hands over now.
- `core/parameters.py` — the physical parameters, each with a source and a confidence: the user's
  entry always wins, else the most refined confident estimate (learned, then measured, then the
  class default). A value read from the boiler's integration is only a suggestion until the user
  confirms it.
- `device_template_loader.py` — reads the device files the plugin ships once per run and checks
  them; a file that fails is not used, and a repair issue names it.
- `core/device_template.py` — the rules a device's file must meet, and the checked file as a
  read-only object: its protocol, its behaviour and the routes to it.
- `settings_state.py` — the line that opens a settings screen: what the plugin sees now, built from
  what the running plugin already holds; there is none where the plugin does not run.
- `changed_defaults.py` — defaults the evidence changed: at an entry's migration a stored value
  equal to the old default is dropped so the new default applies; any other value stays, and a
  repair issue asks the user to review it.
- The limit of open valves (W61): the keys `valve_guard`, `valve_guard_start`, `valve_guard_stop`,
  `valve_guard_opening_min` and `valve_guard_wait_min` in the control section, and `own_way` and
  `own_way_entity` in a circuit run by other automation (a tick "Has its own way for the water" and
  an entity that says whether that way is open; the entity counts only with the tick, and is
  followed when renamed and named when removed). `control_config.parse_valve_guard` reads them
  without raising: off or missing gives no guard; a missing number takes its default; a value that
  `guard_problem` refuses keeps the guard on and invalid, so it holds nothing, and the repair issue
  `valve_guard_invalid` (a warning) names it until it can be used. All are off or empty by default,
  so no migration and no notice. In the form `valve_guard` is a list of two answers, `alarm_only` and
  `hold_and_alarm` (`GUARD_CHOICES`), stored as off and on. It is shown where the outdoor cut-off is and the running
  VT asks a decider (`boiler_decider.vt_asks_decider`, by `vtherm_api`'s public interface), or a
  guard is stored as on; what is stored stays while it is hidden. The form refuses, each on its
  field, what `guard_problem` names, and the answer `hold_and_alarm` itself where no room can tell its opening (with
  a text of its own before VT has handed over any room); it names, without refusing, the rooms that
  cannot reach the start sum, rooms that never tell an opening, a VT cycle not longer than the
  opening time, which opening time counts, circuits that ask by an entity and are not ticked, and
  a wait too short for the opening time (`advised_wait_min`: that time and 7 minutes, 10 to 15). It
  also says where the low-flow alarm cannot come: no signal of the pump or of active heating, rooms
  that never tell an opening, hot water without a signal; and where neither is needed: a bypass.
- The rooms too small to heat alone (W66): `valve_guard_small_rooms`, a list of climate entities, and
  the rooms that keep the limits near freezing (W67): `valve_guard_frost_kept`, a list too, none at first,
  in the control section. They never make the guard unusable: an entry that is no entity ID as Home
  Assistant accepts it is left out and only logged (`unusable_small_rooms`, for both lists). They are
  set in the menu item `room_limits` ("Rooms and limits"), right after "Control mode", in both flows,
  shown only where control is offered and the hold is stored (`control_item_shown`); hidden, what is
  stored stays. Its two fields are lists of ticks (`SelectSelector`, `multiple`, list mode, sorted by the
  rooms' names): `valve_guard_small_rooms`, and `valve_guard_frost_rooms`, in which all rooms the form
  offered are ticked but the stored exceptions; what is stored is the second list's opposite, so a room
  VT hands over later lifts the limits. The flow remembers what it offered: a room VT hands over between
  the form and its answer never becomes an exception, and a stored exception that is not offered stays.
  The page's save sends the choices it showed (`offered`). The form refuses a list of small rooms that
  leaves no other room of the boiler that tells its opening (`valve_guard_small_rooms_never`), unless
  nothing was changed. With no room to offer the form says so and changes nothing. While the hold is on,
  a listed room is followed when renamed; a removed one is named in a repair only for the small rooms'
  list. No migration.

**The comfort correction is not offered** (the owner's decision of 2026-12-08): principle 13's
bounded learning above the curve, with its trim below it. Its code is inert behind
`COMFORT_CORRECTION_OFFERED` in `control_config.py`, read through `comfort_correction_offered()`;
its tests switch it on through the `comfort_correction_offered` fixture (`tests/conftest.py`),
and the entry migration to minor version 34 stores an "on" as off. It does not meet its aims and
may be removed or replaced; a separate analysis decides.

### The page: files and registration

The Smart Boiler page ([`plan-i10-boiler-page.md`](../development/plans/plan-i10-boiler-page.md)):
`frontend/` is its source; `npm run build` there writes the module the plugin serves into
`custom_components/vtherm_smart_boiler/frontend/` — and, beside it, the VTherm Dashboard's module
(section 2) —, with the licenses of the packages bundled into either. Those files are committed, so
HACS installs them; CI builds them again and fails where they differ. The page's texts live there
too (`frontend/translations/`, English the source): the page reads them, and `panel.py` names the
page in the sidebar **Smart Boiler** (`SIDEBAR_TITLE`), the same in every language — Home
Assistant's frontend shows a custom page's title as given, so a translated one could not follow each
user's profile (the owner, 2026-12-08). What the plugin's entities already say — the alarms' and the
signals' names, the diagnosis's reasons, where a building value comes from — the page takes from the
plugin's own translations (`translations/`), which Home Assistant hands it in the user's language
(`hass.loadBackendTranslation("entity", …)`), so each is written once. `panel.py` serves the files
and puts the page in the sidebar through Home Assistant's `panel_custom`; the setting "Smart Boiler
page in the sidebar" (`sidebar_page` in the options' General, on by default; a switch on the
plugin's device until 2026-12-05, its choice kept by the migration to minor version 32) takes it
away and puts it back — saved alone, at once, with no reload (`NOT_RELOADED`).

The page stays through a reload — taken away, it would throw a user on it off with an error; the
start registers it again in one step — and goes with the entry disabled or removed (J4's F17). Its
name and icon are fixed (I15.4): no setting, the order and hiding are Home Assistant's own.
Overrides stored through Home Assistant's `frontend/update_panel` win over them, key by key.

While the entry runs, `panel.py` also has Home Assistant load the same module on every page
(`frontend.add_extra_js_url`, taken back at unload, an older address replaced after an update), so
the overview's parts are in the card picker as five cards — status and tiles, the schematic, the
curve, the last 24 h, the burner's modulation — each the page's own part (`frontend/src/cards.ts`),
with no settings: each finds the running entry through `vtherm_smart_boiler/installation`. Without
Home Assistant's frontend running nothing is registered.

### The page: drawing rules

The page reads nothing of VT and shows no rooms
([`plan-i12-vtherm-api.md`](../development/plans/plan-i12-vtherm-api.md), decision 6): the tile of
the rooms shows the plugin's own count, **Calling for heat** (`demand_count`, by `core.demand.zone_calls`), with a link to VT's
page in the settings for an administrator; the schematic, the status with its flame and the
circuits' words all take one pure function, `boiler-now.ts`, which reads the states once.

It reads each signal the user picked (flame, hot water, central heating, pump) as on, off, not known
or not picked; a signal that is missing, in no state of on or off, shared by two signals, or — now
only — called stale or unavailable by **Signal problems** is not known, never on or off. On a past
moment **Signal problems** is not read, as it is always today's.

The burner is heating only where the flame and the boiler's own modes say so: **Heat call**
(`boiler_called`) alone never makes it heating, and with the flame off it is drawn called and
waiting. Water is drawn heated only while the burner heats, and moving while the burner burns (to
the heating side while it heats, to the tank while it heats hot water); with a pump signal picked,
as the signal says (off or not known: nothing moves).

Water goes into a circuit by the circuits that sensor's attribute `calling_circuits` names — the
circuits of the rooms calling, recorded, unlike the rooms themselves (`calling_zones`), so the last
24 h replay them — and, for which kind of emitter in it took water, by its attribute
`calling_emitters`, also recorded: a map of circuit to the kinds `floor`, `radiator` or `unknown` (a
room on more than one circuit, or fed by some of its devices only). Where `calling_emitters` is
absent (history from before it was recorded) or malformed, the page reads `calling_zones` where it
has them, else leaves the branch not known; a name `calling_circuits` does not hold never opens a
circuit.

The last 24 h read the recorder's history of the boiler's signals, the plugin's own entities and the
weather only.

Node.js comes from `scripts/bootstrap_node.sh` into `.tools/node/`.

### The page: WebSocket commands

`websocket_api.py` holds what the page, the cards and the VTherm Dashboard read, ten read-only
WebSocket commands for any signed-in user, each answering from the running entry (else the error
`not_running`):

- `vtherm_smart_boiler/installation` — the boiler, the circuits with their rooms and emitters (the
  page draws the emitters; the rooms' IDs serve J4's check), the boiler's condensing return for its
  heat source (`boiler.condensing_return`, I22.9: the tile and the Overview draw it), the picked
  entity of every signal, the user's own hot-water controls (I14.20), the plugin's entities by key
  with, for each that belongs to a feature, that feature (`features_of`, F39: the Status tab leaves
  out an alarm whose feature the Features sensor shows `inactive` now, as the alarms command does),
  and the curve's settings;
- `vtherm_smart_boiler/curve` — the curve's points for the settings in use or for draft values,
  nothing saved, from `core/curve_view.py` (the curve at the room temperature in use, then the
  limits, as control decides it before a circuit's need and the ramp), with the settings' own checks
  by their translation keys;
- `vtherm_smart_boiler/days` — the daily summaries in their stored form, with the last 12 weeks' gas
  per degree-day reckoned by `core/weekly.py` (a week whose gas is not known for every day has none,
  the monitor's rule; none under 14 degree-days; each with its 95 % band, `low` and `high`, from the
  scatter of the signature's watched line, else its controlled one, the week's spread taking the
  days' correlation), the energy signature fitted by `core/signature.py` — each day's heating gas
  per 24 h against its mean outdoor temperature, the days only watched and the days under control
  apart, each group's line through its heating days (colder than the heating threshold in use, with
  heating gas) by the building fit's rules (`core/building.py`: days, outdoor spread, more gas on
  colder days, R²), or why there is none, and the two compared in the middle of the temperatures
  both cover, each with its 95 % range widened for correlated days (`core/regression.py`), the
  change with its range and whether the ranges part (`shown`; where they overlap the page says no
  difference is shown) — and the gas meter's unit (none without a meter: the gas is then estimated
  in the unit of the boiler's gas figures); each day kept since I10.7 holds its heating starts hour
  by hour from its start (`hourly_starts`, 23 or 25 hours at a clock change), which the page places
  at their clock hours; days kept before have none and still read.
  The signature is fitted over the days of the gas source in use only; the weeks' band keeps every
  day, as it always did, from a signature of its own. The answer also holds:
  `gas_source`, where the days' gas comes from — `meter`, `modulation` (an estimate from the
  modulation and both gas rates), `none` (gas use is on and nothing feeds it), `off` (gas use is
  switched off) or `not_offered` (an oil boiler: the settings have no gas fields); the unit's text
  of the page goes by it, so a meter whose unit is not known now is not called an estimate;
  `gas_rates_offered`, whether the settings can offer the gas rates at all (not for an electric or
  an oil boiler, nor for a relay that reads nothing else; a fuel that is not said keeps them
  offered); in `signature`, `left_out`, the days that would be shown but for their gas source,
  and, for each group (`observing`, `control`), `days` and `spread_k`, its heating days and the
  kelvins their outdoor temperatures spread over (`null` without a day), which the page uses to
  say why a group has no line; and, for each day, `unseen_hours` (the hours of the day in which
  the flame was known for less than 90 %, so the page tells an hour with no starts from an hour
  with no data; `null` on a day kept before) and `gas_key`;
- `vtherm_smart_boiler/burns` — the burns of the monitor's last analysis as it classified them
  (heating, hot water, unknown), so the page draws the monitor's own; with `start` and `end`
  (I18.1), those of the page's time range instead, within the plugin's 8 days of history and never
  past now, worked out off the event loop by the same rules (`core/daily.py` `summarize_window`),
  with the window used, its heating burns counted as a day's summary counts them and the Burner
  tab's tiles, each by its sensor's own function; a window reversed, longer than the history or
  outside it is refused with its own code, which the page tells in its own words. Over several days
  the Burner tab reads the day summaries (`vtherm_smart_boiler/days` with `since`) and today's burns
  so far (I18.4);
- `vtherm_smart_boiler/journal` — the journal (see [Persistent state](#6-persistent-state)), from a
  moment on where one is given;
- `vtherm_smart_boiler/hot_water` (I14.20) — the boiler's hot-water charges as `core/hot_water.py`
  reads them from the history of "hot water active" and the hot-water temperature: the last one
  ended, the one running, those since the page's midnight with their time, and for a tank the start
  difference of the last 10 charges seen to start (their median, from 3 on);
- `vtherm_smart_boiler/hot_water_request` (I22) — the hot-water request as `hot_water_request.py`
  tells it: whether the boiler type has it (`available`), whether it is on, when it was asked and
  until when (`asked_at`, `until`, `limit_s`), why a press would be refused now (`refusal`:
  `no_hot_water`, `already_on`, `charging`) and how the last one ended (`last`: `asked_at`,
  `ended_at`, `outcome` — `charge_started`, `no_charge`, `unknown`, `cut_by_stop` — and
  `charge_at`);
- `vtherm_smart_boiler/alarms` (the VTherm Dashboard's Overview, section 2) — the alarms on now as
  the journal sees them (`journal.observed`), alarms above warnings, each with its entity, why it is
  held or what it found, its limit in Home Assistant's unit, when it came on and its evidence; the
  alarms that cannot be judged now — not one whose feature is inactive, by the settings or by the
  rooms as they report now (F37) —, and for a trend among them short of samples what it lacks
  (`shortfalls`, by key: `window` — `recent` or `baseline` —, `samples`, `needed` and the recent
  window's `hours`; I31.10; the alarm's entity shows the same as `samples`, `samples_needed`,
  `samples_window` and `samples_hours`); and six check points — the boiler link, the signals, the
  boiler's own fault, the water pressure, control's state, the boiler diagnosis —, each `ok`,
  `problem`, `off`, `not_set_up` or `unknown`, never `ok` where an input is not known; the
  diagnosis's codes are its verdict, then, worth a look, the codes of the problems it found (I31.2);
  control's are its mode, then its blockers while it is `not_allowed`, or the alarms that latched it
  while it is `handed_back` — both a `problem`, as is any alarm of control's own, but for Home
  Assistant's own start alone, `unknown`; `off` while it is switched off with no alarm of its own:
  nothing is judged there that the plugin does not judge already;
- `vtherm_smart_boiler/zone` (the dashboard's thermostat widget) — one of VT's thermostats by its
  config entry (`vt_entry_id`, the `thermostatId` the dashboard gives), its climate entity found in
  Home Assistant's entity registry (`vtherm_link.thermostat_of_entry`): its role to the plugin
  (`room`, `outside`, `parent`, `unknown`); for a room, from the plugin's last look, whether it
  calls for heat, its circuits with whether it is the critical zone there, its shortfall in kelvin
  (none while its temperature is not trusted) and its window (`open`, `closed`, or `warming_back`
  while the window rule still holds it); in a house where anyone has water of their own, also
  `room_waters` (one item per group the room is of: `group`, `choice`, `own_setpoint`) and
  `water_source` (Control state's `water_basis`, `water_groups`, `water_rooms` and
  `water_unknown_rooms`, `None` where control does not say), none of them for a room left outside
  on purpose (W32, `websocket_api.room_water_view`); for one VT's central boiler does not count,
  whether the user left it out on purpose (I14.8); for a parent, the thermostats it drives;
- `vtherm_smart_boiler/gateway` (W29) — how often the boiler's interface restarted: `at` and
  `gateway`, the group "The boiler's interface" in the form of the boiler's own data (`state`,
  `readings`, `facts`, `lists`, `notes`; `gateway_health.py`), or `null` where the unit that runs
  control follows no restart indicator. The facts: `restarts_24h`, `restarts_7d` (`null` while the
  indicator cannot be read), `more`, `last_restart` and `since`. Beside it `ignition`, the boiler's
  own counts in the same form, or `null` where neither unsuccessful burner starts nor a flame signal
  too low is mapped: a reading for each mapped count (`signal`, `state`, `value`, `reported_at`), the
  facts `failed_ignitions_24h`, `failed_ignitions_7d`, `flame_losses_24h` and `flame_losses_7d`
  (`null` while not known, never 0 for it), and the notes `counted_since` and `zero`, each with its
  `signal`. The card "The boiler and its interface" in the part "Diagnostics" of the tab Analyses
  asks it every 60 seconds while it is open;

and two writes, for an administrator only:

- `vtherm_smart_boiler/hot_water_request/start` makes a hot-water request
  ([Lifecycle](#5-lifecycle)) — it answers `refused` (a code, or `null` once the request is on) with
  the view, and writes nothing to the boiler —,
- and `vtherm_smart_boiler/curve/save` saves the curve's slope and shift, each mixing circuit's on a
  curve of its own (`circuits`: by the circuit's ID, `mixing_slope` and `mixing_shift`; the form's
  fields `mixing_slope.<id>`, I28.9) and, at the advanced level, the ramp and the decision interval
  (I14.12) **through the plugin's own options flow** — started with the page's data, it opens the
  page's own form, which no menu shows, filled with the stored values and the changes, then "Save
  and finish" — so every check and the save with its reload are the settings' own; a value the form
  does not take now is `not_available`, a refusal comes back by its field and translation key, and a
  save the settings would stop for (a confirmation, another section) is not made.

Any options window's "Save and finish" saves nothing where the stored options differ from those it
opened with — a rename the plugin followed, a repair, the page's save or another window's, stored
meanwhile, is never undone (I19.7): the window aborts with `changed_meanwhile`, and the page's save
answers that key.

Control switched off in that window is still switched off (off is never refused nor lost, I11.1),
and so is a switch the save made before the change landed: the abort is then
`changed_meanwhile_switched`; on is not switched from a window that saves nothing.

The installation view names what the page may change, with the form's bounds, and VT's two threshold
entities for the page's tile.

The curve always has a slope: a save that leaves a control section setting the water without one —
the setup's "Create", the options' "Save and finish" — stores the default
(`config.with_default_curve`: 0.5 where every room the curve serves is underfloor, by the rooms VT
hands over then, else 1.2), and so does the entry migration to minor version 29; it is never
computed again, so a change of the rooms never moves the water (I14.12, the owner's decision of
2026-11-30).

Their schemas use `probatio`, as Home Assistant's own commands do since 2026.10.

The tab "Status and alarms" forgets a measured building value with the plugin's own buttons
(`button.press`), offered to an administrator only, after confirming.

The hot-water tile (I14.20) calls Home Assistant's own actions on the user's own entities, for an
administrator only: `number.set_value`, `input_number.set_value`, `water_heater.set_temperature` or
`climate.set_temperature` within the entity's bounds (never an entity of VT's: the settings refuse
it by the registry); `switch`/`input_boolean.turn_on`/`turn_off` or `select.select_option`.

Where the setpoint's form is not shown, the tile says why: no entity picked, the entity unavailable,
or no range from it.

The plugin's backend writes nothing to hot water; the one write left is the first start's return of
a setpoint the removed built-in "heat now" left raised (I22.4, [Lifecycle](#5-lifecycle)).

## 4. One control step

A timer runs the control unit's step (`ControlUnit._async_step` in `control.py`). The pure part
is `loop_step` in `core/loop.py`, which calls `decide` in `core/controller.py` and then the
guards in `core/guards.py`.

```mermaid
flowchart TD
    A[Timer: control step] --> B{Stores read and zones followed?}
    B -- no --> Z[No decision this step]
    B -- yes --> C[Read inputs: boiler snapshot and freshness, zones via vtherm_link, hot water]
    C --> D[Blockers and latches]
    D --> E[VT's decision, circuits asking and the zones: boiler_demand, circuits_asking, follow_zones]
    E --> F{Controller decides: decide}
    F -- hand back --> H[Hand-back writes: lowest water, heating on where taken over, release]
    F -- heat or idle --> G[Guards judge the read-back: plan_write, classify]
    G -- another controller --> S[Step aside: hand back and latch]
    S --> H
    G -- allowed --> W[Writer writes setpoint and heating on or off]
    G -- nothing due --> K[Hold: nothing written]
    W --> F2[Follow-up: owed hand-back, relay, control store, status and gives no heat]
    K --> F2
    H --> F2
```

- **Freshness:** nothing is written without fresh boiler data — on a relay, the relay's own state;
  the user's age limits belong to mapped signals and go with them. The link is judged over a window
  (lost once stale steps cover 5 minutes within 10; back after 60 seconds fresh, or 10 minutes where
  the loss began within an hour of the one before).
- **Blockers and latches** come before demand: a latch, or an alarm set to hand back, hands
  back whatever the zones ask.
- **Decide:** heating on or off is decided at every step — VT's decision (the helper), or a
  circuit run by other automation asking; the water temperature every decision interval (5 minutes by
  default), and at once after a blocker or fault ends or when a circuit's need or a claim
  changes. In order: the holds followed (`core.water.follow`); the curve on the house's effective
  outdoor temperature; the highest water among the groups that heat — the main curve, a curve of
  a group's own, a fixed temperature, an asking circuit's need, a mixed circuit's target + its
  excess — as the water, never below a need; the lowest water temperature; the caps of the
  circuits fed straight from the boiler and without a mixer, of the boiler, and of a mixed circuit
  whose valve does not close; then the ramp, which a new start after a pause skips for the calling
  group's own water. The main curve reads the rooms of no circuit with water of its own.
- **The least pause** (W4) is followed at every step, after the boiler's fault and before everything
  else that holds or starts; its stop is stored with the last command (section 3).
- **The limit of open valves** (W61) is followed right after the outdoor cut-off and wins over it
  and over VT's holds: it follows the openings at every step, and while it holds, heating is off whatever
  VT, a hold of the plugin's or a room says, but for a circuit that passes it. The order and the
  reasons are under "The limit of open valves" in section 3. After the step the unit tells the
  decider whether heating is held (`decider.follow`), and the step that failed tells it "not
  known".
- **The last valves held open** (W9): before VT's call is read, one for held valves alone is taken as
  VT's "off"; after the step the unit tells the valve writer what it saw (`_tell_valve_writer`). The
  writer holds and closes by its own clock (section 3).
- **Mixing valves** (I28.4) follow the boiler's command in the same step
  (`ControlUnit._async_follow_mixing`, after the boiler's writes): each mixed water read and its
  safety followed; while control holds the boiler, each drive writes what its law decides —
  nothing new in the recognition period or a step without a command, a safety close at once
  whenever the drive holds its entity —; once control lets go, each drive is handed back once.
  A drive taking its entity saves the control state at once.
- **Guards** see the read-back of every write; a hand-back is never held back by a guard.
- **Follow-up:** an owed hand-back is retried every minute until confirmed; the control state is
  saved at once when it moves (see [Persistent state](#6-persistent-state)).

Details: [`docs/en/specification/scope.md`, §7](../specification/scope.md#7-features-by-stage).

## 5. Lifecycle

**Setup.** `async_setup_entry` reads the options; a control section that cannot be used leaves
control out, not the whole entry, so the monitor keeps running and a hand-back still owed goes
out. The coordinator reads its stores; the control unit reads the control state cautiously (see
below) and, before anything else can fail, makes one attempt at a hand-back the last run left
owed (a failure stays owed and is retried by the clock). Then the coordinator and the control
unit start, the control unit registers its shutdown job, and the coordinator is attached to the
feature manager.

**The route an owed hand-back takes.** A hand-back the last run left owed — after a crash, one
not yet confirmed, one carried over a reload — goes out through the options the boiler was taken
with (`taken_with`, stored with the control state): their write path and targets, with the
safety and writing of the connection's device file where that file's route writes through the
path, else the path's own (`PATH_SAFETY`, `PATH_WRITING`; `options_taken_with`). Where that
route is not the one the options give now — the connection, the write path or its targets
changed since — the control unit builds a unit that only hands back through it (as one built
when control left the options), steps it with its own clock and stops it with its own stop.
Meanwhile control writes nothing through the new route: the blocker
`hand_back_on_earlier_route` holds, and switching control on waits for it. Once that hand-back is
confirmed, or the user confirms in its repair issue that the boiler runs on its own, control may
take the boiler through the options now: a new session. Where the stored options cannot be read,
the hand-back goes through the options now, as before, and the owed hand-back's repair issue is
raised at once and stays — after the hand-back too, and over a restart — until the user
confirms.

**History at a start.** Once HA has started (at once on a reload), the coordinator reads the
history's copy and then the recorder only since the copy's end (`_async_restore_history`). Where
the copy cannot be used, it reads the recorder in full, gently (`_async_backfill`): the newest day
first, every entity, put in place at once; then the whole 8 days again, an entity-day at a time,
with a pause of 0.25 s after each read (`const.HISTORY_READ_PAUSE_S`). Every read runs in the
recorder's executor; control and the live samples never wait. Either way the result is merged
with what was recorded live since setup exactly as one read gives it (`_merge_older`: the live
states are replayed after the read). Until the full read is done the older days are unknown, as
without data: the trends need their days 4 to 8 back, no day summary is kept, and no lowest
water temperature is suggested. One information line in the log, and `history_start` in the
diagnostics, tell what the start read: the copy used or why not, the recorder's rows per entity,
the samples kept per series, and the time it took.

**Recognition period.** After HA starts or VT reloads, the zones report one by one. The
controller takes no new decision until every zone has reported, for at most 10 minutes. A
command held before the restart is kept or restored at once if nothing forbids it; otherwise the
boiler is handed back first. A changed control section forbids it: the one the boiler was taken with
(`taken_with`) and the one in the options are compared, both read as this version's migrations leave
a section (`section_as_migrated`), so an answer that no form stores any more is no change. VT may show a thermostat it has not started as "off"; that is never
read as "no demand".

**Reload.** Saving the options reloads the integration: while control holds the boiler, it is handed
back and taken again (a relay goes to its rest state and back) — except in one case, a carry
(`core/reload_carry.py`, `carry_refusal`). The save's reload is then not a hand-back: the unloading
control unit writes a last keep-alive and lets go without handing back, and the next run takes
control up within the route's lapse less one control step (50 s for a 60 s lapse). That window is
counted from the last setpoint write before the save. It needs every one of these: control is on and
heats, the wish for the next run is not "off", nothing is owed, latched or failed, the last setpoint
write went through and is younger than the window, its read-back shows it, the control store writes,
no mixing drive holds its entity, the saved options read without a blocker, and the write path and
the connection are the same (`carry_route`). The setpoint must lapse by itself (`lapses_by_itself`):
an OpenTherm Gateway whose setpoint is written as expiring and whose release is the hand-back,
stand-alone with nothing on the thermostat terminals or with an OpenTherm thermostat; or a writable
entity (EMS-ESP's, a picked one) with its setpoint declared expiring, the timeout hand-back, the
device's timeout stored as 1 minute (or nothing stored where the connection's file declares a 60 s
timeout), and either no heating switch or one declared expiring. Never a held or unknown setpoint, a
value or switch hand-back, or the relay. The age of the last write is the older of the monotonic and
the wall clock, so a wall clock set back cannot make it look younger, and one set back past the
write refuses the carry. On a picked entity with an expiring heating switch, the final keep-alive
also writes the switch "on"; if that fails, the save hands back. Its value is put on the entity's
step within the saved limits; where none fits, the save hands back. If no new run takes the carry
within its window (the entry is disabled right after the unload, say), the carry is dropped, the
persistent "hand-back owed" repair issue is raised and nothing is written to the boiler. The
gateway's `CH=` never lapses. Any one missing, the stop hands back as above — as for a reload from
Home Assistant's integrations page, a disable, a removal and Home Assistant's own stop. The
journal's kind `kept_at_save` records the carry, then `took_over` follows from the new run. The
unload writes the history's copy, so the setup that follows reads the recorder only for the seconds
between. A save of only the level, or only the sidebar-page setting, reloads nothing
(`NOT_RELOADED`), and the history is not read again at all.

**The hot-water request** (I22, `hot_water_request.py`, its rules in
`core/hot_water_request.py`). Where the boiler type heats hot water, a press — the page's
`hot_water_request/start`, the button `heat_hot_water_now` or the admin action
`vtherm_smart_boiler.heat_hot_water_now`, which takes no field (Home Assistant's default schema for
an admin action refuses any) and raises a translated `ServiceValidationError`
(`hot_water_request_<code>`) when refused — turns the request on; a person needs an administrator.
A press is refused where the boiler type heats no hot water, a request is on, or "hot water
active" is on within its 2-hour rule (`signal_now`). The binary sensor `hot_water_request` writes
its state at each change, so the user's automation triggers on the press itself. The request goes
off when "hot water active" turns on (a state-change listener, and the monitor's refresh for a
reading that turns fresh), or after `LIMIT_S` (300 s, `async_call_later` on Home Assistant's
monotonic clock): `no_charge` where the signal reads off, `unknown` where it is not picked or not
known. The request and the last outcome are kept in their own store; the stop — a shutdown job,
the unload — ends a request on as `cut_by_stop`, journaled before the journal's own stop, and a
start that finds one left on (Home Assistant cut off) ends it so, at the limit at the latest,
journaled after the start's own entry. Every end fires `vtherm_smart_boiler_hot_water_request_ended`
once (I25.1, `ended`: only a change from on to off is an end), after the sensor has written its
state: `outcome`, and `asked_at`, `ended_at`, `charge_at` in ISO 8601, UTC, as the heat call's
event gives its time (`charge_at` null without a charge). The stop's end fires in the shutdown
job, while automations still run. The end a start finds is fired once Home Assistant has started
(`async_at_started`), as automations arm their triggers only then, or at the stop of an entry that
unloads before; a setup that fails before the request starts stores nothing, so the next start
finds and tells it. Nothing is written to the boiler.

**What the removed "heat now" still owes** (I22.4, `heat_now_return.py`, its rules in
`core/heat_now_return.py`). The built-in run of I14.21 is gone. At the first start of this
version, its store is read once: where the user's entity still shows the raised value — or shows
the original while the boiler's confirmed setpoint still holds the raise — the stored value is
written back once through Home Assistant's own action for the entity's domain and checked against
the confirmed setpoint within 2 minutes; a value set since is left. The count is stored before the
write, so nothing is written twice, and an old record whose 3 tries were spent gets no write. If
the write fails or is not confirmed, or the entity stays away 5 minutes, the repair issue
`heat_now_return_owed` names the entity and the value in its unit; it goes once the value is seen
back. The store goes once nothing is owed, or at once where it owes nothing or cannot be read. A
removal tries once where a write is left, else raises `heat_now_return_owed_after_removal`, which
outlives the entry; an earlier version's `heat_now_not_returned` issues are replaced by these.
The options migration to minor version 33 drops the field `dhw_heat_now`. The migration to minor
version 35 puts the outdoor cut-off on by default after an update: it writes nothing into the
options, and says so once in a repair issue where control is set up (`outdoor_cutoff_on`).

**HA stop.** The hand-back runs in a shutdown job (`hass.async_add_shutdown_job`), which HA runs
before its stop event. All shutdown jobs share one 20-second limit, after which HA cancels those
still running; the hand-back is built to end within it: its writes, then up to 10 s
(`STOP_REPORT_WAIT_S`) for a device that reports late, all within 15 s. A hand-back not confirmed
by then stays owed in the control store and is retried at the next start; the stop logs it once
as a warning, naming the targets that did not show it, and the journal notes it as not confirmed
yet (`hand_back_unconfirmed`), never as made. The coordinator's own shutdown job
writes the last-run record, the rooms' history and the history's copy, side by side with it and
with the hot-water request's end; the copy's text and JSON are built off the event loop, and its write is
cut off at 5 s (`STOP_COPY_TIMEOUT_S`), so it never reaches the limit — cut off, the copy left is
still valid and the next start reads the recorder from its end. The rooms' valves held open (W9) are
closed in a shutdown job of their own, within 5 s, so neither waits for the hand-back.

**Unload.** `async_unload_entry` stops the control unit first (it hands back), then closes the rooms'
valves held open (W9) while VT's questions are still heard, detaches the
feature manager, unloads the platforms and stops the coordinator last. The coordinator's stop
deletes the issues of the live state it raised and keeps the advice issues, writing their store
(I24.1; [6](#6-persistent-state)). Where the entry is disabled, or its setup failed for good, each
valve held open that does not read closed is told by the repair `held_valve_left`
(`valve_writer.async_tell_left`), as nobody closes it any more. The valve is read again 2 minutes later
(`LOOK_AGAIN_S`), and the repair goes where it reads closed by then.

**Removal.** If a hand-back is still owed when the entry is removed, it can no longer be retried:
a repair issue that outlives the entry tells the user to hand back by hand. Every advice issue of
the entry goes, whatever its store says, with the store (`advice.delete_entry_advice`). A valve held
open (W9) is told by the same `held_valve_left`, before its store goes.

## 6. Persistent state

Control has a store of its own (`ControlStore` in `coordinator.py`), apart from the entry's main
store, which holds the monitor's small data and day summaries.

- **What it holds:** whether control is enabled, the last command (with whether the rooms were
  heated, `rooms`, for the limit of open valves; W61) and whether the plugin is
  controlling, latches and their causes, a hand-back owed and its release evidence, the
  baselines the guards compare against, the relay's observations, and the active
  control alarms. Since I28.4 also `mixing`, only while a mixing valve's drive holds its entity:
  per circuit, the `entity` and the `drive` it holds, A's target `found` before control took it,
  and what it last `written` (°C for A, % for B); `found` is stored capped at the circuit's
  maximum. At the next start a drive held through the same circuit, entity and drive is held
  again — driven on, or handed back at the first step control does not hold the boiler. Any
  other record (`split_stored`) is told, once: the circuit, the entity or the drive changed in
  the settings, control or the circuit gone, a relay chosen — except an entity another circuit
  drives now with control on, which is only logged, its notice going. Of a circuit's two drive
  fields only the one its drive uses names an entity (`_mixing_drive` in `config.py`). A repair issue `mixing_left_<entity>`
  (a warning, fixable, persistent; the texts `mixing_left_target` with the temperature found,
  `mixing_left_target_unknown`, `mixing_left_valve` for a position valve) says what to set by
  hand. The record carries `maximum`, the circuit's maximum that `found` was capped at; the
  temperature told is `found` capped at it (`core.mixing.told_temperature`, both finite and the
  maximum within 20 to 90 °C), else not known. The record stays in both stores until its notice
  goes: a listener on `repairs_issue_registry_updated` (action `remove`, the plugin's domain,
  `mixing_left_<entity>`) drops every record of the confirmed entity and saves both stores.
  Each setup tells the left records again (`_tell_left_valves`), so a notice lost before Home
  Assistant's delayed save returns, an ignored one stays ignored. There a hold whose circuit
  takes it back stays in the state for the unit, and its notice is cleared
  (`_forget_left_valve`). A hold whose entity control now drives otherwise (another circuit or
  another drive kind) leaves the state, is only logged (`_log_taken_valve`), and has its notice
  cleared. So is a hold whose entity a record kept by its own circuit also names (a damaged
  store with two records of one valve): only logged, never told. All are saved at once
  (`_async_save_told_valves`). The listener is registered after that, so it acts only on the user's
  confirmation. A running unit's own copy is changed through
  `ControlUnit.forget_left_valve` → `MixingDrives.forget_left`; a hold a drive holds now keeps
  its record. The same where the settings cannot be read: the record
  stays, so the valve is told again at each start until they can be read. The same when the
  entry is removed, or disabled, or its setup fails for good (not one Home Assistant retries by
  itself) while a valve is held (`_tell_held_valves`; the issue outlives the entry, the record
  stays, and a later setup takes it back and the issue goes). A renamed entity is
  followed (`MixingDrives.rename_entity`), so its hand-back goes to the new name; the circuit's
  controller or valve entity is followed in the settings too, as every other entity they name
  (`_circuit_entities` in `config.py`). The issue names an entity removed from Home Assistant as
  it names the others. A record without an entity's name is dropped with a log line.
- **W32's data.** `second_circuit` — only while the circuit the boiler mixes is held: its
  entities, the pump's command, the value it is handed back with and what it owes
  (`second_drive.py`); at the next start a hold its settings no longer name is handed back
  through those entities, and one whose entities are gone is dropped. In the setpoint's guard
  state: `probes` and `probes_ended` (the times of the day's probes of a warmer value, and of the
  ones that ended, for the limit of three in 24 hours) and `probe_held` (the value of a probe
  that may still be in the boiler, so that a reload carries no stale request;
  `core/reload_carry.py`, `PROBE_HELD`).
- **Written at once:** every change that a crash must not lose — the controlling marker, a
  latch, an owed hand-back — is saved immediately and atomically. The outcome of each write is
  noted; a write that failed raises a repair issue (full disk or read-only storage).
- **Read cautiously** (`async_read_control_state`): when the store cannot be read (missing,
  damaged or of another shape) and the options hold a control section, a hand-back counts as
  owed and the boiler as held, so the plugin hands back to be safe.

**The day summaries** in the main store are read one by one: a day that cannot be read is
skipped, and a day that cannot be true is dropped (I19.9, `core.daily.impossible`) — its start
or end not a number, ending before it starts, not 22 to 26 hours long, ending more than a day
after now (up to a day ahead is a clock set back, and kept), or holding a negative or endless
count, time or amount. One warning names the days dropped and why; the others are kept.

**Two stored fields of a day (W63).** `unseen_hours` is a list of different whole numbers from 0 to
25, read back only so; anything else reads as none and never drops the day. A day kept before has
none, and it is not filled in later. `gas_key` is a text, the key of the gas source the day was
measured with: for the meter, its registry source and whether the boiler heats hot water; for the
modulation, both gas rates, its registry source and scale and the hot water. A stored value that is
no text reads as empty and never drops the day. Each day the plugin adds takes the key in force.
At loading, every day without a key takes the key in force, whatever its settings, where there is
one, and a save is scheduled. Two limits follow:

- A gas source changed while the days had no key stays unseen: before that first load, while no
  source was in force, or under an older plugin version, which drops the field. Between keyed
  days every change is told apart.
- A meter that is not in Home Assistant's entity registry is known by its entity ID, so renaming it
  counts as another meter, as does a meter that gets a registry entry later. A meter that keeps its entity and changes its unit is not noticed.

**The journal** (`journal.py`, its rules in `core/journal.py`) has a store of its own too,
`<domain>.<entry_id>.journal`, so the entry's main store and its version stay as they are. It
keeps what the plugin decided and why, for the Smart Boiler page: the plugin's starts and stops,
control taking the boiler and handing it back (or, at a settings save, keeping it:
`kept_at_save`), the heat call on and off, the water setpoint written — its first value, then each change of at least 1 K from the value last journaled — a
circuit's need holding the water, the hold of VT's "off" when its length changes (`vt_off_hold`, I26.2), the
limit of open valves keeping wanted heat back (`valves_held`, with its cause, the sum and the sum needed,
told once the hold has stood 2 minutes, or 30 with the cause `small_rooms`, `SMALL_ROOMS_TOLD_S`, and
then with no sums; a change of cause is one more `valves_held`; `valves_held_end`, once,
with how long), a room's valves held open for the pump (W9: `valve_hold`, `valve_hold_end` with its cause;
at most `VALVES_PAIRS_PER_DAY`, 24, such pairs a day, counted apart from the limit's), a
circuit behind a mixing valve the plugin runs (I28.5: `mixing_target`, its target while control
drives it — the circuit as `subject`, `value` and `previous` in °C — from its first value, then
each change of at least 1 K, `MIXING_STEP_K`; `mixing_closed`, a safety close of its valve asked for, the
`cause` `too_hot` or `sensor_lost`), an
alarm raised (or its level raised) and cleared, each settings save, from the page or from the
settings, with each field it changed (I22.19: `changes`, each `field` as `<section>.<key>`, `before`, `after`, `unit` and `redacted` — the
MQTT top topic and node only as changed, their values `null`; entities as their IDs), a
hot-water request (`hot_water_request`) and its end (`hot_water_request_end`, its outcome as
`cause`, the press as `since`, the seconds to the charge's start as `duration`), and a restart of
the boiler's interface (`interface_restart`, I22.19: when control's restart indicator showed it,
and the seconds until control sent its commands again, none while it did not hold the boiler);
each with the reasons control gave. An entry for a long burn, "rooms keep calling" or frequent starts also keeps the
evidence of its moment (`core/why.py`: the facts the rule saw and one row per room or start,
all bounded — 20 facts, 24 rows, 24 starts, 8 facts a row, texts of 64 characters), on the newest 100
entries; it is taken at the event only, never at a look. It only watches — it listens to control's
state and the monitor's updates and changes nothing; a failure in it is logged once. The first
look after a start journals control taking the boiler again — a restart's or a reload's
takeover, with the heat call, the water and a circuit's need — and the stop journals the stop's
own hand-back, made by control just before, unless it is still owed (J4's F18); the alarms
already raised are the start's baseline; an alarm that cannot be judged stays as it was. Kept 14 days and 2,000 entries at most, the oldest dropped
first (provisional, K4); written a minute after a change, at once when the entry unloads, and by
Home Assistant at its stop; a store that cannot be read starts an empty journal. It goes with
the entry's other stores when the entry is removed.

**The hot-water request's store** (`request_store` in `hot_water_request.py`),
`<domain>.<entry_id>.hot_water_request`, version 1, holds the request on (`asked_at`, none while
off) and the last one's end (`last`: `asked_at`, `ended_at`, `outcome`, `charge_at`). What cannot
be read is nothing: never a request on from a damaged store, never an outcome no version names; a
charge time beside another outcome is dropped. It goes with the entry's other stores when the
entry is removed.

**The valves held open** (`HeldValvesStore` in `valve_writer.py`, W9),
`<domain>.<entry_id>.held_valves`, version 1, holds one note for each valve held or still being closed:
the room, the valve and its closing entity, the closed value VT asked for, and where the valve stood.
It is written at once and atomically, before VT is answered, and what did reach the disk is checked
(`on_disk`). A note goes once the valve reads closed, VT or somebody else opens it, VT no longer
regulates it, or it has been gone from Home Assistant for 10 minutes; in the last two cases the repair
`held_valve_left` tells it where the valve does not read closed. A note that cannot be read is left out; a store that
cannot be read is logged, and VT moves those valves at its next need. It goes with the entry's other
stores when the entry is removed.

**The old "heat now" store**, `<domain>.<entry_id>.heat_now`, is only read: once, at the first
start of a version without the built-in run, for the setpoint it still owes (its `pending`
record: the entity, the original and the raise in its unit and in °C, the old run's `tries`, and
this version's `written`, saved before its one write). It goes once nothing is owed.

**The rooms' history** (`rooms_store` in `coordinator.py`, its format in `core/history.py`) has
a store of its own too, `<domain>.<entry_id>.rooms`: each room's temperature, target, mode,
call, duty and valve opening as the plugin read them through `vtherm_api` over the last 8 days.
Each series is one line of text — moments in whole seconds, each after the first as the seconds
since the one before; values to three decimals — as Home Assistant writes its stores indented.
It keeps the newest 10,000 samples of a series at most, so a value that flaps cannot grow the
file without end. Written half an hour after a change (about 48 writes a day at most) and at a
clean stop; read back at the start, every room it kept, unknown from its last write until the
rooms are read again — a crash loses what came since. The rooms it kept are the rooms the plugin
expects until VT hands their thermostats over (I12.11, decision 3). A series that cannot be read is
left out; a store without the moment of its write is ignored. Nothing is written to it before
it was read. It goes with the entry's other stores when the entry is removed.

**The history's copy** (`history_store` in `coordinator.py`, its format and checks in
`core/history_store.py`) is a cache of what the recorder holds: the rolling history's recorded
series — the signals, the weather, VT's helper, the circuits' requests, the setpoint read-back,
the control state and, named only where one is kept, the outdoor cut-off's hold and the
limit's hold (`held`) — as the plugin held them, in `<domain>.<entry_id>.history` (version 1,
format 2). Each series is one line of text: moments in whole milliseconds, numbers exactly as
kept, a text by its code. A moment is cut down to the millisecond, never rounded up, so a burn of
a tenth of a second is kept and no sample reaches the copy's cut (the recorder's read skips a row
on the gap's start). A copy of format 1 (whole seconds) is not used. A fingerprint says what
each series is read from (its registry entry, unit, kind, band and gateway reading), with the
plugin's version and the unit taken for a unitless temperature. The copy is not used, and the
recorder is read in full, on any doubt: another format, store or plugin version, other entities,
another unit or reading rule, a cut before the window or after now, a series that does not parse,
a gap the recorder's purge has passed (its oldest state is after the gap's start), or a gap that
cannot be read. A downtime across the cut moves the gap's start to the downtime's beginning; the
gap's rows carry each series' band and the gateway's zero rule on from the copy. Written only
once the history is whole: after a full read, every hour (about 1.3 MB for 90,000 samples), at an
unload and at HA's stop; never over 400,000 samples (told once in the log). It goes with the
entry's other stores when the entry is removed.

**The last-run record** (the `alive` store, `<domain>.<entry_id>.alive`, version 1) holds when the
plugin was last known to run (`alive_at`), its downtimes within the rolling history (`down`), the
restarts of the boiler's interface (`interface_restarts`), the count of those restarts for the
user (`interface_watch`: the indicator's entity ID, since when it is followed, the counted moments
and the last restart; with a copy in the entry's store, read from the other where one is missing
or damaged) and a token of Home Assistant's run (`run`). It has a store of its own, so the entry's store is not written often. Written every 10
minutes (provisional, K4) and at a clean stop, never before the stores were read; after a crash the
downtime starts at its last write. A write that fails is logged. It goes with the entry's other
stores when the entry is removed.

**The forecast files** (`forecasts.py`, its rules in `core/forecast.py`) hold the weather entity's
forecast snapshots (`weather.get_forecasts`), one storage file a week,
`<domain>.<entry_id>.forecast_<week>`. A save writes only its own week, a minute after a change; the
changed weeks are written at an unload. Weeks older than the 90 days kept are removed, also those
a restart no longer loads; a week that cannot be read costs that week only. They go with the
entry's other stores when the entry is removed.

**The advice issues** (I24, the owner's decisions of 2026-12-08; `advice.py`, the store's checks
in `core/advice.py`). Each repair issue is one of two kinds, written beside its name in the code
(table below). **Advice** — from an analysis or a check of the settings — lasts: it is created
persistent, so Home Assistant shows it from its start, and linked to its entry where Home
Assistant can (`config_entry_id`: hidden while the entry is disabled). It is listed in
`<domain>.<entry_id>.advice` (version 1) with its translation key, its placeholders and what its
rule needs to go on (`state`: a room's figures, the thermostat or the sensor named); the
coordinator reads that list in `async_load`, before any analysis runs, and creates each issue
again — but one whose input is no longer picked (`_advice_applies`: VT's two thresholds for a
room's issue, control for the short cycles, the signals each analysis reads, the weather entity,
the ESPHome sensor still mapped; the room, thermostat or sensor named still in Home Assistant's
registry, enabled), which goes, and a fixable one Home Assistant no longer holds (its fix flow
ended it). An advice issue of the entry
that is persistent and not listed — the store lost — goes; an earlier version's issue that is not
persistent is left, inactive, and keeps its "Ignore" when its rule raises it again under the same
ID — and is deleted, as one this run raised, once its rule judges the cause gone. Nothing is
deleted at an unload, a reload, a settings save or Home Assistant's stop; an issue goes when its
rule judges its cause gone, when its input is unpicked, or with the entry. Home Assistant keeps
the user's "Ignore" (`dismissed_version`) for an issue created again under the same ID — a new
wording included, changed in place — and drops it with a delete, so an issue whose cause came
back is shown again. An input unavailable for a while changes nothing: each rule keeps its issue
while it cannot tell, and calls for a delete only on its judgement that the cause is gone. A store
that is missing, cannot be read, is of a newer version, or holds records of a kind not known, a
text not of its kind or a placeholder that is not text gives none of them: the analyses decide
again. The list is written at once when what an issue shows changes, within 10 minutes for a
rule's state alone, and at the stop. Where an issue would name several rooms, thermostats,
sensors or circuits it is one for each (`room_cannot_call`, `zone_cycle_short`,
`vt_thermostats_not_counted`, `esphome_no_repeats`, `installation_empty_circuit`), its ID ending
in the subject's key — an entity's registry entry, which stays when the entity is renamed
(`advice.room_key`), or a circuit's internal ID — so "Ignore" holds for each, and one added later
gets an issue of its own, shown; the one issue for all an earlier version raised
(`rooms_cannot_call_<entry>`, and `<kind>_<entry>` of each of these kinds) is deleted at the
start. A room or thermostat the plugin does not know now — VT has not handed it over again —
keeps its issue as it is; one VT holds without counting it, or one the registry no longer lists
or lists disabled, loses it. The uncounted thermostat's fix flow reads the entry and the
thermostat's key from the issue's data and offers that thermostat only. **The live state** of
control or of a signal keeps its own rule, as before.

| Issue (start of its ID) | Kind | Why |
|---|---|---|
| `room_cannot_call` (one per room) | advice | the look at each room's wait against VT's thresholds (I22.17) |
| `zone_cycle_short` (one per room) | advice | a check of VT's settings for each room (K4) |
| `vt_thermostats_not_counted` (one per thermostat) | advice | a check of VT's settings; fixable: its fix flow marks that thermostat outside the boiler on purpose |
| `lowest_water_suggestion` (one issue; texts `lowest_water_suggestion`, `…_boiler`) | advice | the week's analysis (X6): its wording follows who sets the water — control set up and switched on, not whether it holds the boiler this moment — and changes in place; left as it is while nothing can be judged (a stand-alone gateway with control off, the control's own read-back away while control is off); dropped once enough burns are not mostly short, too few are left, every band is mostly short (`short_everywhere`), no raise fits under the caps, or a signal it reads is unmapped; its reference reads as the judged band |
| `boiler_power_limit` | advice | the long-burn analysis; goes when the flame is known off, as one found in the run; an unknown flame changes nothing (G11 E) |
| `dhw_split_suspect` | advice | the kept days' analysis (I13.5) |
| `flow_return_swapped`, `outdoor_sensor_indoor`, `…_weather` | advice | the last day's plausibility analysis (I19.11) |
| `esphome_no_repeats` (one per sensor) | advice | a check of the ESP's set-up in a run's first hours (I6) |
| `installation_empty_circuit` (one per circuit) | advice | a check of the settings, raised from the options at every setup |
| `setup_unfinished`, `changed_default_…` | advice | a check of the settings, raised from the options at every setup |
| `installation_underfloor_…` (two) | live state | control's blockers while the settings hold them |
| `thermostat_kind_missing`, `boiler_technology_missing`, `control_options_invalid` | live state | control's blockers |
| `no_zone_known_…`, `vt_decision_unknown_…` | live state | what control does while no room, or VT's decision, is known now |
| `wall_thermostat_fallback`, `…_unknown` | live state | the wall thermostat's setpoint signal now |
| `hot_water_signal_stuck`, `heating_signal_stuck_off` | live state | a signal stuck now; control does not take it for a draw meanwhile |
| `circuit_request_stuck` | live state | a signal stuck now; gone the moment it reads off, judged again from the kept history after a restart |
| `add_water`, `pressure_high`, `flue_gas_high`, `pressure_falling`, `boiler_fault` | live state | the boiler's signals now; kept through a reload, as before (Y1) |
| `control_state_unreadable`, `hand_back_owed`, `hand_back_owed_after_removal`, `hand_back_taken_by_other`, `hand_back_…`, `control_latched…` | live state | a hand-back owed, or a latch (fixable: its button restores control) |
| `control_stopped_heating`, `control_state_not_saved`, `monitor_failed`, `read_back_waiting`, `outdoor_lost_…`, `write_ignored_no_heat`, `setpoint_not_shown`, `no_sign_boiler_heats`, `relay_…`, `vt_command_not_helper` | live state | what control does or sees in this session; told again by the next run |
| `curve_too_low`, `room_short_at_limit` | live state | control's correction held at its limit now; goes with control switched off |
| `mixing_margin_short_…` (one per mixed circuit) | live state | a check of the settings at the control unit's start (I28): a mixed circuit's maximum plus its excess above the cap of the boiler's water; deleted at the stop |
| `circuit_water_needed` | persistent, fixable | circuits that have not said which water they get (W32): two or more fed straight from the boiler, or one run by other automation; gone once each is answered or removed |
| `floor_water_choice` | persistent, fixable | a floor that shares a straight circuit with radiators and whose water was never chosen; judged at each refresh, kept as it is until VT's rooms are known, gone with any answer |
| `floor_limit_high` | persistent, fixable | a floor's highest water above 55 °C never confirmed, where neither question above is open, which would ask it too; judged and kept as `floor_water_choice`, gone once it is confirmed or lowered |
| `vt_outdoor_silent_<entry_id>` | live state | VT gets nothing new from its outdoor sensor, or is about to cut rooms for it (W21): the alarm's own issue, deleted at the stop and once no room counts |
| `rooms_silent` | live state | rooms VT gives nothing of while another room is known, 10 minutes (W32, Q1, `core/zone_watch.py`); for information |
| `boiler_lowest_water`, `lowest_water_suggestion_main_curve` | live state; advice | the boiler's own lowest water found by the probe (W32, Q2); the suggestion of a lowest water judged from the hours of the main curve |
| `control_latched_probe` | live state | control ended because the boiler did not follow the probe and keeps its own curve while "off" (W32) |
| `second_circuit_lost`, `second_circuit_lost_module`, `second_circuit_lost_module_zero`, `hand_back_owed_second` | live state | the circuit the boiler mixes given back alone, and a hand-back of it still owed (W32, `core/second_circuit.py`) |
| `vt_feature_manager_unsupported`, `vt_reload_once` | live state | VT as it runs now |
| `entity_removed_…` | live state | an input gone now; persistent already, gone once it is back or no longer named |
| `device_template_invalid_…`, `device_templates_missing` | live state | the device files as read in this run |
| `heat_now_return_owed`, `…_after_removal`, `setup_failed_not_heated` | live state | a setpoint still owed; a setup that failed |
| `outdoor_cutoff_on` | update notice | told once at an update where control was set up (minor version 35); fixable (Home Assistant's confirm flow); goes once acknowledged, once the stored cut-off differs from its defaults, or where the entry only monitors |
| `outdoor_cutoff_invalid` | live state | the stored outdoor cut-off cannot be used, so it is off and control runs; raised or deleted at each setup from the stored value |
| `least_pause_invalid_<entry>` | live state | the stored least pause after heating cannot be used, so it holds nothing and control runs; raised or deleted at each setup from the stored values (a warning, not fixable) |
| `valve_guard_invalid` | live state | the stored limit of open valves cannot be used, so it holds nothing and control runs; raised or deleted at each setup from the stored values |
| `valves_not_known_<entry>` | live state | heating locked as an opening cannot be read (W61); one issue, its text one of four (`valves_not_known`, `valves_never_told`, each also `_frost` near freezing); fixable: its button sets the choice back to the alarm only; goes with the lock's alarm |
| `valve_not_closed_<entry>` | live state | a valve held open for the pump (W9) not read closed 10 minutes after the plugin first wrote it closed; a warning, not fixable; goes once it closes or VT moves it |
| `valve_shut_late_<entry>` | live state | a writing of the plugin's that came late may have shut a valve VT had opened (W9); a warning, not fixable; goes once the valve moves |
| `held_valve_left_<valve>` | persistent | the plugin held this valve open and cannot make sure of it any more, and it did not read closed (W9): the entry disabled, removed or not set up for good; the valve gone from Home Assistant for 10 minutes; VT no longer regulating it; or control silent, so that no alarm can be raised. One for each valve, a warning; fixable, but its confirm only dismisses it (`ConfirmRepairFlow`). Outlives the entry; goes where the valve reads closed 2 minutes later, or as the valve's note is dropped |
| `valve_opening_lost`, `rooms_held_long` | live state | a valve or relay not readable for 10 minutes; rooms held for an hour by the limit, never one too small to heat alone, while they asked and stayed 1 K or more below their setpoint; not fixable, gone when over and at the unload |
| `reactions_removed`, `vt_settings_moved`, `frost_moved_to_vt` | update notice | told once at an update, persistent already, kept until the entry goes; neither rule changes them |

## 7. Testing

Three layers ([`docs/en/development/plan.md`, "Test environment"](../development/plan.md#test-environment)):

1. **Core tests** (`tests/core/`) — plain pytest, no HA, no network.
2. **Integration tests** — `pytest-homeassistant` 2026.11.3 (Home Assistant 2026.11.3) and, on the
   oldest version supported, `pytest-homeassistant` 2026.11.0 (Home Assistant 2026.11.0; up to
   2026-12-15 its predecessor `pytest-homeassistant-custom-component` 0.13.375, Home Assistant
   2026.10.4). HA runs inside the test process; no instance, no network. Continuous integration
   (CI) also fetches the newest VT, 13.0.2, by its release commit, so the tests with a real VT run
   on every change. It fetches the newest SmartPI, 1.2.1, too, only for the test HA's deploy: the
   plugin reads nothing of SmartPI. The tests' clock is frozen, and at such a large number a
   timer due exactly at the frozen time would never run. So the integration tests' event loop
   looks 0.00001 s ahead (`tests/integration/conftest.py`, `LOOP_CLOCK_RESOLUTION_S`, an
   automatic fixture). An author of an integration test need not do anything, but should know
   that a timer due exactly at the frozen time runs at once, without moving the clock.
3. **Test HA** — a dedicated container (`devenv/`) running the plugin, VT, SmartPI and the
   simulator, where the acceptance scenarios run before anything reaches a real boiler.

**The simulator** (`sim/simulator.py`, with `sim/custom_components/boiler_sim`) models the
boiler, rooms and weather. A scenario sets the plant, the weather, hot-water draws and the zone
valves, and can call a controller every control period; commands reach the simulated boiler as
through a gateway. Control is tested only against the simulator.

**Running the checks**: locally, run only what the change touches. The pull request runs every
test once, on both Home Assistant versions. For a change to Python, each through
`scripts/env.sh`:

```sh
scripts/env.sh ruff check .
scripts/env.sh ruff format --check .
scripts/env.sh mypy
scripts/env.sh python -m pytest -q -n auto -p no:homeassistant --disable-socket \
    --allow-unix-socket tests/core
scripts/env.sh python -m pytest -q -n auto <those files>
```

[`CONTRIBUTING.md`](../../../CONTRIBUTING.md), "Before a pull request", says which test files to
pick and how to check a module's coverage floor, and what to run for the page, a translation or
a workflow.

In CI (`.github/workflows/tests.yml`) the tests run split into parts: for each Home Assistant
version, the lint, types and core tests, and every other test dealt into equal parts side by side
(each part takes every N-th test, `--part K/N`, `tests/parts.py`; six today). Each part records what
it collected and kept, and the run passes only where the records add up to every test, once.
Coverage counts branches, and every module keeps its own floor: 95 %, and 100 % for `config_flow.py`
(`pyproject.toml` sets 95 % for the whole). The parts and the documents' tests run on GitHub's free
ARM machines (`ubuntu-24.04-arm`): four tests run side by side there and two on x64, so the slowest
part takes about half the time (measured over five runs). The page and the browser tests gain
nothing on ARM and stay on x64 (`ubuntu-latest`), with the early warnings and the small jobs. The
early warnings run the tests against the newest `vtherm_api`, the newest Versatile Thermostat and
SmartPI, and the newest VTherm Dashboard SDK. Each runs where its release differs from the pin: on a
pull request into `main`, on a run that found a marker (`scripts/ci_select.py`), by hand, and every
week on a schedule GitHub runs from `main`. Because they stay on x64, every test also runs on x64
once a week, but only on the supported Home Assistant version; the oldest version is not run there.
The two that run every test do so in the same parts. No job gathers their parts, so each part checks
its own record right after its tests (`scripts/ci_select.py check-record`): that it is a part of the
split and kept at least one test.

A pull request into `qas` that changes documents alone (Markdown under `docs/<language>/`, the
READMEs, `CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md`, `CHANGELOG.md`) does not run the full
set. The job "Documents' tests – not the full set" runs only the tests that read documents
(`DOCUMENT_TESTS` in `scripts/ci_select.py`; the list `python scripts/ci_select.py document-tests`
prints), on one Home Assistant version and on an ARM machine, in about two minutes. The push after
its merge does the same. The run leaves no marker and starts no early warning, so a pull request
from `qas` into `main` right after such a merge runs the full set itself. Any other file in the
change, another base branch, or a document deleted, renamed or made a link runs the full set.

The Smart Boiler page, in `frontend/`: `../scripts/env.sh npm test` and `../scripts/env.sh npm run build`
(types checked first); commit the built files. `../scripts/env.sh npm run screenshots` draws the
built page on sample data (`frontend/preview/index.html`) in a headless Chromium — light and
dark, a desktop and a phone, an administrator and a user who is not — into `.tmp/screenshots/`,
and fails on any error in the page; `scripts/bootstrap_browser.sh` puts that Chromium, and the
system libraries it needs, into `.tools/`.

The browser tests, in `frontend/` after the build, check the layout in that Chromium at 1280 and
390 px: nothing reaches past its card, no text is cut without an ellipsis, no word is broken across
two lines, cards side by side are equally tall, the schematic stays within its height. They check
the checks first, on a page of defects made on purpose. `../scripts/env.sh npm run e2e:page` (T3)
runs them on the Smart Boiler page's views, on the same sample data. `../scripts/env.sh npm run
e2e:dashboard` (T2) runs them in the real VTherm Dashboard: its released frontend (0.5.2) on the
same sample, with a stand-in for Home Assistant (`frontend/e2e/harness/`); it also fails on a part
the dashboard could not show and on any error in the page. `scripts/env.sh
scripts/bootstrap_dashboard.sh` puts that release into `.tools/vtherm_dashboard/0.5.2/`, checked
against its published SHA-256. `npm run e2e` runs both, and `npm run e2e -- <suite>` (`dashboard`
or `page`) runs one: CI runs the two suites in two jobs side by side, each `npm run e2e --
<suite>`. Screenshots go to `.tmp/screenshots/page/` and `.tmp/screenshots/dashboard/`. Without
Chromium or the dashboard a test says so and is skipped; with `E2E_REQUIRED=1`, as in CI, it
fails instead. The stand-in cannot draw Home Assistant's own
elements (`ha-card`, `ha-selector`): there the dashboard and the plugin show their simpler look,
which is what these tests check.

