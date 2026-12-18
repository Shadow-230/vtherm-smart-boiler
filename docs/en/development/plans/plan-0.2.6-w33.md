# Plan 0.2.6, W33 — The central heating held off above an outdoor temperature

Status: planned 2026-12-18, not started. Built only at the owner's word, through the flow of
`CLAUDE.md`, "Building a step with subagents", after the owner's answers to the 🔒 questions below
and the plan's critique. On the control path: the coder runs on Opus. History once built: only the
✅ of a finished step is added.

Release: W33 ships in 0.2.7, together with W36's change to how the plugin is installed (the owner,
2026-12-18: 0.2.7 is not released for the release mechanics alone). As for every change, its pull
request names no release.

## Where this comes from

- [`plan-0.2.6.md`](plan-0.2.6.md), section "W33 The central heating held off above an outdoor
  temperature", with its open questions W33-D1 … W33-D10, "The owner's decisions of 2026-12-16"
  and "What this reverses". This plan keeps each question, with its options and the
  recommendation first, and adds the ones the checks below raised (W33-D11 … W33-D14).
- The raw notes: `research/2026-12-16-0.2.6-outdoor-cutoff.md` and
  `research/2026-12-18-w33-plan-notes.md` (git-ignored, on the owner's machine).

What it does, in one sentence: above a threshold the user sets, the plugin holds central heating
off whatever VT calls. Hot water works as before. A frost call and a cold room still heat.

## The owner's decisions

Of 2026-12-16 (`plan-0.2.6.md`):

1. **Smart Boiler gets the function**, not a user automation and not the VTherm Fine-Grained
   Demand plugin.
2. **Only central heating** is held off above the threshold. Hot water works normally.

Of 2026-12-18 (this session):

3. The owner consents to the option. It belongs to the plugin's general, house-wide settings:
   **one value for the whole house**.
4. W33 ships in 0.2.7 with W36's installation change.
5. Nothing reaches the owner's boiler before the owner's review.

## What this reverses

As listed in `plan-0.2.6.md`, "What this reverses": principle 12 (scope §3) gets a sixth stated
exception; scope §7's "the plugin has no summer switch of its own" and the user guide's sentence
change; the strike of 2026-10-10 (scope §9) is lifted for this switch only, FC1 stays struck;
`summer_threshold` stays in `REMOVED_CONTROL_OPTIONS`, and the new option has keys of its own.
The docs step (W33.9) brings each in line, English and Polish.

## Facts

Verified on `dev` 2dcc453c, VT 12.1.1 and 12.0.0 and 10.6.5 (`vendor/`), `vtherm_api` 0.14.1
(`.venv/`), unless marked. File and line in `research/2026-12-18-w33-plan-notes.md`.

### The settings

- **One config entry for the boiler.** Its options menu (`translations/en.json` l. 526-546;
  `config_flow.py` `SECTIONS` l. 3994-3997) has "General" (level of detail and the sidebar page:
  "The level changes only what you see, never what the plugin does", en.json l. 750-761),
  "Heating" (read signals: the outdoor sensor and the weather entity are picked there), "Control
  mode" (`mode`: "Control on", the control mode, the off setpoint), and the control items.
- **"Control mode" is always on the menu**, monitoring only too: `mode` is not among
  `CONTROL_ITEMS` (l. 3990), so `section_shown` returns true (l. 4045-4055). Its form
  (`mode_schema` l. 781-804) already reveals a field once another answer needs it (the off
  setpoint, the "A2" round in `async_step_mode` l. 4238-4256), and refuses with a field error
  (`_off_setpoint_errors` l. 4273-4293). `apply_mode` (l. 1134-1147) stores the mode in the
  `boiler` section and the off setpoint in the `control` section. The setup flow and the options
  flow share the form (`_Steps`).
- **The level:** `restore_advanced_defaults` (l. 3801-3814) drops every key of
  `CONTROL_ADVANCED_KEYS` when the user goes to "simple" with "restore". The outdoor sensor is a
  simple-level field (`SIGNAL_FIELDS["outdoor"]`, l. 283).
- **Monitoring only stores no write path**, so control is not configured: there is no Control
  state sensor, no Heat call, no "boiler gives no heat" (`sensor.py` l. 608-614,
  `binary_sensor.py` l. 79-89). A control section stored beside it is kept, unused and not shown
  (`control_offered`, l. 4029-4035, "A3").
- **The VTherm Dashboard's settings** show the options flow's forms as they are: "nothing here
  knows a field, a check or a save of its own"; a refusal stops its save (`settings_ws.py`
  l. 1-17). The page needs no form of its own.
- **A stored control number** that is not a finite number within its bounds raises
  (`control_config.py` `_checked` l. 1571-1584), which turns control off with the repair
  `control_options_invalid` (`__init__.py` l. 1490-1510). `_correction_limit_kept`
  (l. 1596-1603) is the pattern of a value that never stops control.
- **Migration:** the entry is at minor version 34 (`config_flow.py` l. 5179).
  `REMOVED_CONTROL_OPTIONS` (`const.py` l. 53-66) strips `summer_threshold` from entries below
  minor version 2 (`__init__.py` `async_migrate_entry`); `tests/integration/test_setup.py`
  l. 972-1004 pins it. A key that is absent needs no migration.
- **Services:** `set_control` and `heat_hot_water_now` only (`services.yaml`).

### Control

- `core/controller.py`: `decide` (l. 747-813) updates the outdoor state at every step, control
  on or off. `_decide` (l. 816-842) checks, in order: control off, latch, blockers, the link,
  the read-back; then the boiler's fault; then the recognition period and "decision 3" (no zone
  or VT's decision unknown: a working thermostat gets the boiler, else off); then the heating
  decision (`_heating_decision` l. 987-1135, `_on_off_decision` l. 1138-1182 for a relay).
- **VT's "Stopped"** (`stopped_by_central_mode` l. 1185-1191) ends every hold at once through
  `follow_vt(..., stopped)` (l. 1194-1229), and clears the circuits' claims on the boiler's
  water (l. 1001-1003, I28.3).
- `_want_heat` (l. 1273-1290): the boiler's fault first, then VT's call, then a circuit run by
  other automation asking (I8, F3, on top of VT). Its docstring says "summer or winter act on the
  zones themselves".
- **The comfort correction** rises only with heat flowing (`heat_s`, `_above` l. 1602-1644); the
  rooms' "held short" clocks (`_follow_rooms`) count from when a room became short. It is frozen
  while hot water runs (`_correction` l. 1548-1590).
- **Mixing valves (I28):** with the claim gone, drive B closes the valve at once
  (`core/mixing.py` `drive_valve`, `DriveState.IDLE`); drive A keeps its target written
  (`mixing_drive.py` l. 309-318): the valve's own controller runs it, and the boiler's water just
  cools.
- **The call and "no heat":** `core/boiler_call.py` `CallReason` (l. 25-33), `boiler_call`
  (l. 54-73), `NoHeatReason` (l. 76-82).
- **One test pins today's rule:** `tests/core/test_controller.py` l. 304-313
  `test_summer_and_winter_come_from_vt` (a zone calling at 25 °C outdoors heats). It stays true
  with the option off.

### The outdoor reading

- Sources (`core/curve.py` l. 200-206): `sensor`, `weather`, `held` (the last value, 1 h),
  `average_24h` (the last day's mean), `cold_day` (none: the curve at −15 °C). The effective
  value is the lower of the current reading and its moving mean, 3 h, or 12 h with an underfloor
  room (`update_outdoor` l. 290-333; `outdoor_time_constant`). The mean is kept across a restart
  (I12.22).
- A reading is used only fresh and in range: −60…60 °C (`core/signals.py` l. 144-146), the
  gateway's 0.0 after a reset read as unknown (l. 219-240), the user's age limits, the weather
  entity's own (`control.py` `_inputs` l. 4155-4225).
- **The checks on the sensor** (`core/signal_check.py` l. 421-541): stuck (one value for 12 h
  while the weather moved 3 K), deviating from the weather entity by more than 6 K on average,
  following the weather's own value. The curve never uses a stuck sensor, and one deviating warm
  gives way to the weather (`curve_sensor` l. 543-560). `control.py` `_outdoor_suspect`
  (l. 4250-4254) says "stuck or deviating" from a recent analysis (PB-18). The warning "an indoor
  sensor picked as outdoor" is kept in `coordinator.py` (`_warn_plausibility` l. 3736-3790,
  `core/plausibility.py`); it needs a day of data.

### VT and `vtherm_api`

- **No current preset in the API.** `vtherm_api` 0.14.1 declares no `preset_mode` in
  `InterfaceThermostatRuntime` (`interfaces.py` l. 134-310). The optional
  `InterfaceVariationRuntime` (l. 343-371) declares `requested_preset`: "the requested preset,
  before feature overrides", to be tested with `isinstance`. VT 12.0.0 and 12.1.1 have it
  (`base_thermostat.py` l. 1063 and l. 1078-1081); VT 10.6.5, the oldest the plugin supports,
  does not.
- **VT's central mode "Frost protection" sets the current preset**, not the requested one
  (VT 12.1.1 `state_manager.py` l. 177-183, 234-237). So `requested_preset` shows a room the user
  set to frost, never the central mode's frost.
- The plugin reads only the members the API declares (`vtherm_attributes.py` l. 31-45,
  `RUNTIME_MEMBERS`): the room's temperature, target, mode, action, device activity, last
  measure and `hvac_off_reason`.
- **This corrects an assumption of `plan-0.2.6.md`** (W33-D4 a): a frost call cannot be told
  apart through the API as planned. W33-D4 below is revised.

### Hot water on each path

- **OTGW** (`opentherm_gw` and the firmware over MQTT): "off" is `CH=0`, the gateway's CH-enable
  flag; the plugin never touches the DHW-enable override (`transport/writers.py` l. 25-33).
- **EMS-ESP:** "off" is `selflowtemp` 0, repeated (`device_templates/ems_esp.yaml` l. 18).
  EMS-ESP writes it as telegram 0x1A `UBASetPoints` (or 0x2E `UBASetPoints2`): flow setpoint,
  burner power, pump. Its "Force Heating Off" writes the same telegrams with zeros. No hot-water
  telegram is written (`research/diy/ems-esp/src/boiler.cpp` v3.8.6, l. 1249-1262, 2501-2524).
- **ESPHome OpenTherm:** "off" is its heating switch; the master sends CH enable (bit 0) and DHW
  enable (bit 1) separately (`research/diy/esphome-opentherm/hub.cpp` l. 73-84;
  `esphome_opentherm.yaml` l. 18).
- **Other entity, boiler module:** a heating switch the user picks (`other_entity.yaml` l. 18,
  `boiler_module.yaml` l. 23). **Relay:** the relay off (`relay.yaml` l. 15).
- Every device file declares `dhw.write: none`.

### VT's Auto-TPI

Confirmed by reading VT 12.1.1, not seen: Auto-TPI skips a cycle's learning only where VT's own
central boiler was off during the cycle's on-phase (`auto_tpi_manager.py` l. 342-351, 671-672,
1504; `prop_handler_tpi.py` l. 222-235). VT's boiler state is VT's own (`_set_is_on`,
`feature_central_boiler_manager.py` l. 304-319), not the real boiler's. Under the cut-off VT's
central boiler is on, so **Auto-TPI counts those cycles as heated** and may learn from them.

### The literature (all in `research/literature/INDEX.md`)

- EN 12098-1:2022, §3.14: the "summer/winter switch function" switches the heating "depending on
  a function of the outside air temperature".
- Danfoss ECL Comfort A231/A331, "Summer, cut-out" 1x179: off above the value; back on once the
  actual and the filtered outdoor temperature are both below it; factory 20 °C, OFF or 1–50 °C.
- Honeywell SDC §4.2.3.4: off on the averaged and current temperature; back 1 K beyond the value;
  undone on an outdoor-sensor defect and while frost protection is active; factory 20 °C.
- Vaillant VRC 720 "AT-Abschaltgrenze": 21 °C with a boiler.
- Remeha Tzerra Ace AP073: 10–30 °C, default 22 °C; AP074: central heating off, hot water stays.
- Siemens RVL470 §8.2.2 (read online): 1 K switching differential on the actual, composite or
  attenuated outdoor temperature.
- WHO Housing and health guidelines (2018), ch. 4: indoors at least 18 °C in the cold season.
  Already in `literature.md` and used for the wall-thermostat warning (`core/lowest_water.py`
  `WALL_THERMOSTAT_LOW`).

No new source was downloaded.

### Assumed

- **A relay at the thermostat terminals** switches space heating only. True of a combination
  boiler's room-thermostat contact as usually wired; a system boiler's cylinder wiring may tie
  hot water to it. Either way it is the same "off" VT's own "off" gets today.
- **EMS-ESP:** that the boiler still heats hot water with `UBASetPoints` at 0. The write is
  verified; the boiler's reaction is not documented.
- **A frost preset is set below 18 °C.** VT's frost temperature is the user's number
  (`documentation/en/reference.md` l. 59); the room guard (W33-D4) covers a frost call only
  where the room reads below the guard's floor.

## The rules (with the recommendations taken)

The recommended answers below are written in. Where the owner answers otherwise, the rule changes
with the answer.

### R1 — The option

- Two keys in the `control` section: `outdoor_cutoff` (on or off, default off) and
  `outdoor_cutoff_temperature` (°C, 10–30 in steps of 0.5, pre-filled 20). Stored in °C, shown in
  °F where Home Assistant uses °F, as the other temperatures (I14.13).
- In the "Control mode" form, at both levels of detail (W33-D11). The temperature is revealed
  once the switch is on (the form's "A2" round). Switched off, the stored temperature is kept,
  hidden.
- The form refuses the switch on where neither an outdoor sensor nor a weather entity is picked
  under "Heating". "Save and finish" refuses the same where "Heating" lost both sources since,
  and sends the user back to "Control mode" with the error.
- Not an advanced key: "restore defaults" never resets it. Not among the answers a save compares
  for a hand-back: a changed threshold never forces one (I23.5's carry).
- An unusable stored value (W33-D13): the cut-off off, control runs, a repair issue names it.

### R2 — The cut-off's state (pure, `core/outdoor_cutoff.py`)

Worked out at every control step, control on or off, from the previous state, the option, the
outdoor state, the doubt flag and the rooms. There is no stored state: after a restart or a
reload the previous state is "released".

1. **Option off or unusable:** never holds.
2. **No live reading:** the outdoor state's source is not `sensor` or `weather`, or its effective
   value is none or not finite → released at once, status `no_reading`.
3. **The reading doubted** (`outdoor_doubt`: the sensor stuck or deviating from the weather
   entity, or the "indoor sensor picked as outdoor" warning open) → released at once, status
   `doubted`.
4. **A cold room** (the room guard, W33-D4): a trusted room (I12, decision 8:
   `room_sensor_lost` false, its temperature known and finite) reads below 18 °C and below its
   own target → released, status `room_cold`. It stays released until every such room reads
   19 °C or more, or no longer below its target.
5. **Otherwise the threshold with its 1 K band:** holding starts once the effective value is
   **above** the threshold (strictly). It ends once the effective value is **at or below**
   threshold − 1 K. In between, the state stays as it was.
6. After a release (2–4) ends, rule 5 applies with "released" as the previous state: inside the
   band the cut-off stays released until the value rises above the threshold again.

The status shown: `off`, `holding`, `below` (no hold: under the threshold or in the band coming
from below), `no_reading`, `doubted`, `room_cold`, `invalid`; with `since` (when the status
began), the threshold and the effective value used.

### R3 — What control does while it holds

- **Heating off as VT's "off":** the command each path's device file defines for "off", with its
  keep-alives. No new kind of write. The water temperature is decided as at VT's "off" today.
- **Precedence:** control off, a latch, the blockers, the link, the read-back, the boiler's fault,
  the recognition period and "decision 3" all come first, as today. Then the cut-off, before VT's
  call and before a circuit run by other automation asking (W33-D7).
- **Holds end at once:** VT's off-hold and the hold through VT's activation delay end at the step
  the cut-off starts, as at "Stopped" (`follow_vt(..., stopped=True)`). When the cut-off ends,
  VT's "on" applies at the same step.
- **The circuits' claims** on the boiler's water are cleared, as at "Stopped" (I28.3): drive B
  closes its valve, drive A keeps its target.
- **The comfort correction** is frozen while the cut-off holds, and the rooms' "held short"
  clocks start again when it ends: hours without heat never raise it.
- **Reasons:** mode `idle` with the reason `outdoor_cutoff` only where something would heat
  otherwise (VT calls, or a circuit asks). With nothing calling, the reasons stay as today
  (`no_demand`), and the status says `holding`. No `activation_delay` reason under the cut-off.
- **The call:** `CallReason` gets `outdoor_cutoff`, checked after the boiler's fault and before
  VT's activation delay. `NoHeatReason` gets `outdoor_cutoff`: "boiler gives no heat" is on while
  a room calls and the cut-off holds, so SmartPI's "heating unavailable" counts no power.

### R4 — Where it does not act

- **Monitoring only:** the fields are not shown; a stored value is kept, unused (A3). Nothing is
  created for it.
- **Control configured but off, handed back or latched:** nothing is written. The Control state
  shows the status as "would hold" (the status `holding` while control does not control).
- **After a hand-back** to a thermostat or the boiler's own control, the cut-off does not act: the
  boiler is theirs. This holds for "decision 3"'s hand-back to a working thermostat too.

## For the owner (🔒)

Each question keeps its options; the recommendation is first. The cautious default is the one that
fails towards heat.

### W33-D1 🔒 How heating is held off on each path

- **(a) Recommended: as VT's "off" today** — the same command, with its keep-alives; nothing new
  is written. Through a gateway with an OpenTherm thermostat, `CH=0` also masks the thermostat's
  call, as VT's "off" does now.
- (b) A hand-back. Rejected: with a thermostat the boiler goes back to it and heats; stand-alone
  it is the same as (a) with more writes.
- (c) The boiler's own summer mode. Rejected: a write to the boiler's persistent memory, and not
  every path has it.

And without control (corrected by the facts: monitoring only has no Control state):

- **(i) Recommended:** monitoring only does not show the fields (R4). With control configured but
  off, the Control state shows "would hold". No Repairs notice.
- (ii) Show the fields in monitoring only too, with an entity of its own for "would hold".
  Rejected: an entity for something that controls nothing.

### W33-D2 🔒 The threshold, its band and the reading

- **Off by default.** Once on, pre-filled at **20 °C** (Danfoss's and Honeywell's factory value;
  Vaillant 21 °C, Remeha 22 °C). Range **10–30 °C** (Remeha's), steps of 0.5 °C.
- **The reading. Recommended (a): the plugin's effective outdoor temperature**, the lower of the
  current reading and its mean. "Above" needs both above, as Danfoss and Honeywell's slow-rise
  rule; a sunny hour alone cuts nothing. Back once either falls to threshold − 1 K: sooner than
  Danfoss or Siemens, on the side of heat.
- (b) A separate 24-hour mean, as Honeywell's "averaged". Switches off later and adds a second
  mean.
- (c) The current reading alone. Rejected: a warm afternoon would cut off.
- **The band is fixed at 1 K** (Siemens, Honeywell), not an option.
- The keys: `outdoor_cutoff` and `outdoor_cutoff_temperature`.
- The monitor's measured heating threshold is shown in the form's description as a hint when it
  is known, never applied (principles 8 and 13).

### W33-D3 🔒 A wrong or missing outdoor reading

- **Recommended: the cut-off acts only on a live reading** (`sensor` or `weather`). While the
  source is `held`, `average_24h` or `cold_day`, it is released at once: heating follows VT, as
  Honeywell undoes its cut-off on a sensor defect. A missing, stale, unavailable or out-of-range
  reading counts as missing, by the plugin's existing rules. A reading in the wrong unit is
  converted, or refused where the unit is not stated (I14.2).
- **Released too while a check doubts the sensor:** stuck, deviating from the weather entity, or
  an indoor sensor picked as outdoor. This is stricter than the curve, which takes the weather
  entity once the sensor is stuck: a doubted sensor may read warm while the house is cold.
  A sensor that shows the weather entity's own value ("follows the weather") is not doubted: it
  is the weather, which the cut-off accepts.
- The message: the Control state names the status (`no_reading`, `doubted`); the journal records
  the release. The existing outdoor repair (after 15 min without a reading) stays as it is.

### W33-D4 🔒 Frost protection and a cold room (revised)

The facts change this question: `vtherm_api` has no current preset, and the requested preset never
shows VT's central mode "Frost protection".

- **(a) Recommended: the room guard alone.** The cut-off is released while a trusted room reads
  below an absolute floor and below its own target, until every such room is 1 K above the floor
  or no longer below its target. A frost call comes from a room below its frost setpoint, so it
  is below the floor too (assumed: a frost setpoint under the floor). It also covers a sensor
  that reads warm with no check to catch it. Not a gap to the setpoint: a morning setback would
  release it every day.
- (b) The guard, and also a call from a room the user set to VT's frost preset, read through
  `requested_preset` where VT offers it (12.0.0 and later, `isinstance` check). It still cannot
  see the central mode's frost, and VT 10.6.5 lacks it. More code for little more.
- (c) Ask VT's author to declare the current preset in `vtherm_api`. Only with the owner's consent
  for the issue; not in W33, and it holds nothing up.
- **The floor. Recommended (i): 18 °C, back at 19 °C** — WHO's lowest indoor temperature for the
  cold season, the value the plugin already uses for the wall thermostat. Provisional, K4. A room
  kept cool on purpose and calling (a bedroom set to 17 °C) releases the cut-off: on the side of
  heat.
- (ii) 5 °C, back at 7 °C — the "handed back in frost" alarm's values (S-57). Covers frost only,
  and leaves a cold house cold above a warm-reading sensor no check caught.
- Cautious default: the guard always on, with no option to turn it off.

### W33-D5 🔒 Hot water on each path

- **Recommended: unaffected, because the write is the one VT's "off" gets today.** Checked per
  path (Facts): OTGW's `CH=0` is apart from DHW enable; EMS-ESP's `selflowtemp` writes only the
  heating's setpoint telegram; ESPHome sends CH and DHW enable apart; a relay is boiler-dependent
  (assumed).
- The user guide says that hot water works as when VT says "off", and names the relay case.

### W33-D6 🔒 What the user sees

- **Control state:** the status, its `since`, the threshold and the reading (R2); the reason
  `outdoor_cutoff` (R3).
- **Heat call** (`call_reason`) and **"boiler gives no heat"**: the new reason `outdoor_cutoff`.
- **The Boiler page's Overview and "Boiler now", and the VTherm Dashboard:** "Rooms call — heating
  held off above {threshold} (outdoors {reading})", not "the burner waits" (W31).
- **The journal:** one entry where holding starts and one where it ends, with the reading; a
  release for a doubted or missing reading or a cold room has its own wording. Nothing inside the
  band.
- **A binary sensor "Outdoor cut-off"**, created with control and the option on: on while control
  holds heating off by it. For automations and the history.
- **The action. (a) Recommended: no new action in W33.** The owner chose the plugin over an
  automation; the cut-off is seasonal by itself. (b) An admin-only `set_outdoor_cutoff` action, as
  `set_control`: a new input boundary, with its own tests; later if asked.
- **Diagnostics and the AI assistants' Settings and Boiler status tools:** the option, the status
  and the reading.
- No Repairs notice for the cut-off itself.

### W33-D7 🔒 Interactions

- **VT's holds and activation delay:** ended at once by the cut-off, never started under it (R3).
- **The lowest water temperature and the water's target:** as at VT's "off" today.
- **Mixing valves:** claims cleared as at "Stopped"; B closes, A keeps its target (Facts).
- **The boiler pump's overrun:** the boiler's own. W9 stays later.
- **A circuit run by other automation asking (I8, F3). (a) Recommended: held off too**, as central
  heating. (b) Let it pass, on top of the cut-off as on top of VT.
- **A restart or a settings save. (a) Recommended: no stored state.** The cut-off is worked out
  anew from the reading, whose mean is kept across a restart (I12.22); inside the band it starts
  released (towards heat), which may cost one burner start after a restart in spring. The
  recognition period keeps its last command, as today. (b) Keep the state in the control store,
  so a restart inside the band keeps holding. More state to restore and to test.
- **The comfort correction** frozen while holding (R3).

### W33-D11 🔒 Where the option goes, and at which level

- **(a) Recommended: "Control mode"**, beside "Control on" and the mode. It acts only while
  control runs, and the form says so. It uses the outdoor reading picked under "Heating".
- (b) "Link with Versatile Thermostat", which is about VT's decision. Shown only once a write path
  is known, and its description is VT's helper and thresholds: the cut-off would read as a VT
  setting.
- (c) "Heating", beside the outdoor sensor. That panel picks signals to read; it would be the one
  control setting there.
- (d) "General". Rejected: it says it "never" changes what the plugin does.
- **The level: both simple and advanced.** It is a main choice, and an advanced key would be reset
  by "restore defaults".

### W33-D12 🔒 VT's Auto-TPI

VT 12.1.1 counts a cycle as heated whenever its own central boiler was on (Facts).

- **(a) Recommended: tell the user.** The user guide, and the option's description, say that
  Auto-TPI may learn from cycles that got no heat while the cut-off holds, and that its learning
  is best left off above the threshold.
- (b) Also, later and only with the owner's consent for the issue: ask VT's author for a way, in
  `vtherm_api`, to tell VT's central boiler that the boiler gives no heat.
- (c) The plugin pauses Auto-TPI. Rejected: `set_auto_tpi_mode` wipes the learning and rewrites
  VT's entry (CLAUDE.md), and the plugin does not read Auto-TPI.

### W33-D13 🔒 An unusable stored value

A hand edit or another version may store a threshold out of range, not a number, or a switch that
is not true or false.

- **(a) Recommended: the cut-off off, control runs**, a repair issue names it, and the Control
  state shows `invalid`. Heating follows VT: the side of heat, and control is not lost.
- (b) As every other control number (PB-24): control off with `control_options_invalid`. A
  stand-alone boiler then stops heating.

### W33-D14 🔒 The monitor's analyses under the cut-off

While the cut-off holds, VT may call for hours with no heat. Read as today, that looks like rooms
calling without a rest (principle 14), a stop that is the boiler cycling, a start's cause, or a gap
in the heating threshold's fit.

- **(a) Recommended: in W33.** The cut-off's spans are recorded as a series of their own, and the
  analyses that read VT's call as heat asked of the boiler leave them out: the rest and "Rooms keep
  calling" (`core/stops.py`), a start's cause (`core/starts.py`), the breaks (`core/breaks.py`)
  and the heating threshold's fit (`core/building.py`).
- (b) Later, as its own item. Until then a summer bathroom calling under the cut-off may raise
  "Rooms keep calling" — a false warning, never a change to control.

## Steps

Each step for one agent, in the order of "Building a step with subagents". The coder (`sb-coder`,
on Opus for W33.1–W33.6) and the test writer (`sb-test-writer`) work side by side from this plan,
each in its own worktree. The test writer's tests are listed under "Tests".

- **W33.1 — `core/`, the cut-off itself.** New `core/outdoor_cutoff.py`, pure: the option
  (`CutoffConfig`: on, threshold; none where off or unusable), the status (`CutoffStatus`), the
  state (holding, room guard on, status, since) and `follow_cutoff(previous, config, outdoor,
  doubt, zones, now)` as R2. Constants with their sources in comments: `CUTOFF_BAND_K = 1.0`
  (Siemens, Honeywell), `ROOM_FLOOR_C = 18.0` (WHO 2018; reuse or point to `WALL_THERMOSTAT_LOW`),
  `ROOM_FLOOR_BACK_K = 1.0`, the bounds 10–30 and the default 20 (Danfoss, Honeywell, Remeha),
  each provisional, K4 where it is the plugin's choice.
- **W33.2 — `core/`, control.** `core/controller.py`: `ControlConfig.outdoor_cutoff`,
  `ControlInputs.outdoor_doubt`, `ControlState.cutoff`, `ControlDecision` carries the status;
  `decide` follows the cut-off after the outdoor update; `_want_heat` takes it after the fault;
  `follow_vt` gets `stopped or holding`; claims cleared as at "Stopped" in `_heating_decision`;
  `_on_off_decision` likewise; `Reason.OUTDOOR_CUTOFF`; no `activation_delay` reason under it;
  the comfort correction frozen and the rooms' clocks restarted (R3). The module docstring's
  order of precedence and `_want_heat`'s docstring say the new rule.
- **W33.3 — `core/`, the call, the signal, the journal.** `core/boiler_call.py`:
  `CallReason.OUTDOOR_CUTOFF`, `NoHeatReason.OUTDOOR_CUTOFF` (R3). `core/journal.py`: the kinds
  for start, end and release, with the reading and the threshold.
- **W33.4 — `core/`, the analyses** (only with W33-D14 a). `core/history.py`,
  `core/history_store.py`: a series `outdoor_cutoff` beside `vt_called`; one place that says
  "heat asked of the boiler" (VT's call and not held by the cut-off); `core/stops.py`,
  `core/starts.py`, `core/breaks.py`, `core/building.py` read it.
- **W33.5 — the settings.** `control_config.py`: the two keys, their default and bounds, parsed
  into `CutoffConfig` without raising (W33-D13), the problem kept for the repair issue;
  `config_flow.py`: `mode_schema` (the switch, the temperature revealed), `apply_mode`, the form's
  refusal and the save's (`problem_step`), the hint placeholder, the keys left out of
  `CONTROL_ADVANCED_KEYS` and of the hand-back answers (`fixed_keys`); `const.py`: the comment
  over `REMOVED_CONTROL_OPTIONS` (the new keys are not `summer_threshold`). `translations/en.json`
  (config and options `mode`: fields, descriptions with what it does and what it risks — hot
  water, Auto-TPI, the cold-room release —, the error) and the keys in `pl.json`.
- **W33.6 — the Home Assistant layer.** `control.py`: `_inputs` gives `outdoor_doubt`
  (`_outdoor_suspect` or the indoor warning open), the status into the control status;
  `coordinator.py`: an accessor for the indoor warning, the series recorded (W33.4), the journal
  entries; `sensor.py`: the Control state attributes (`outdoor_cutoff`, `outdoor_cutoff_since`,
  `outdoor_cutoff_threshold`), unrecorded but the status; `binary_sensor.py`: "Outdoor cut-off"
  and the new `call_reason` state; `__init__.py` or `repairs.py`: the issue for an unusable value,
  in the entry's issue list; `diagnostics.py`, `llm.py` (Settings and Boiler status tools);
  `journal.py` (the entries' texts); `entity.py` where the binary sensor's presence is decided;
  `translations/en.json` (Control state's reasons and attribute states, `call_reason`, the
  no-heat reason, the binary sensor, the journal texts, the repair) and the keys in `pl.json`.
- **W33.7 — the page and the VTherm Dashboard.** `frontend/src/boiler-now.ts`, `status.ts`,
  `overview.ts`, `schematic.ts`, `dashboard-widgets.ts`, `journal-view.ts`, `types.ts` as they
  need; the page's texts in `custom_components/vtherm_smart_boiler/frontend/translations/en.json`
  and `pl.json`. The bundle is rebuilt by the main session where `frontend/node_modules` is real.
- **W33.8 — tests** (`sb-test-writer`), from this plan, beside W33.1–W33.7.
- **W33.9 — docs** (`sb-docs-writer`), English and Polish, below.
- **W33.10 — J4** (the main session writes `devenv/j4/`): the scenario below. Run only when the
  owner starts a test session.

## Tests

Every test asserts at control's level: what is written to the boiler, the mode and reasons, the
message, no crash. "Heats" means the path's "on" command; "off" means the path's usual "off".

### Core — `tests/core/test_outdoor_cutoff.py` (new)

Positive:

- Option off: never holds, at 30 °C.
- Starting: effective 20.1 °C at threshold 20 → holds; 20.0 → does not (strictly above).
- Ending: from holding, 19.1 → still holds; 19.0 → released (at or below threshold − 1 K).
- The lower of the two: current 25, mean 18 → no hold; current and mean 21 → holds; holding,
  the current reading drops to 18.9 with the mean at 21 → released at once.
- Back and forth inside the band (19.2, 19.8, 20.0, 19.5 …): from holding it stays holding; from
  released it stays released; no change of state at any step.
- The bounds 10 and 30 work as thresholds.
- Room guard: a trusted room at 17.9 °C, target 21 → released `room_cold`; at 18.5 → still
  released; every such room at 19.0 → the guard ends and, above the threshold, the cut-off holds
  again; a room at 17 °C with target 16.5 (not below its target) → no release.

Negative, at every input:

- Source `held`, `average_24h`, `cold_day`, effective none, NaN, ±inf → released `no_reading`
  at once, from holding too.
- Doubt on → released `doubted` at once; doubt off while above the threshold → holds again; doubt
  off inside the band → stays released.
- A room: untrusted (`room_sensor_lost`) at 5 °C → ignored; temperature none, NaN or inf →
  ignored; target none → not below its target, ignored; a room not started → ignored. None
  crashes.
- Option unusable (threshold none, NaN, out of range) → `invalid`, never holds.
- The clock set back (a step earlier than the last) → no crash, `since` never in the future.

### Core — `tests/core/test_controller.py`

- Holding, VT calling, a zone calling: command "off" (water path: CH off, the water decided as
  at VT's "off"; relay: relay off), mode `idle`, reason `outdoor_cutoff`, no `activation_delay`.
- VT's off-hold running (heated, VT "off", flame on) and the cut-off starts → off at that step.
  The hold through VT's activation delay likewise.
- The cut-off ends with VT calling → heats at the same step.
- A circuit run by other automation asking, VT not calling → off (W33-D7 a).
- The claims cleared at the step it starts: no mixing need claims the boiler's water.
- The boiler's fault and the cut-off → mode `boiler_fault` (fault first).
- Recognition period after a start, above the threshold: the last command kept; the first step
  after it applies the cut-off.
- "Decision 3": VT's decision unknown with a working thermostat → handed back as today; without
  one → off as today. The cut-off changes neither.
- Control off, handed back, latched: no command; the decision still carries the status
  (`holding` where it would hold).
- "Stopped" and the cut-off together → off, no hold; reason `no_demand`, status `holding`.
- Comfort correction on, rooms short: no rise over hours of holding; after the end, no rise
  before the rooms' clocks have counted afresh.
- Option off: `test_summer_and_winter_come_from_vt` passes unchanged.
- A restart: a new state with the outdoor mean restored at 21 °C → holds once the recognition
  period ends; restored at 19.5 °C (inside the band) → released, heats where VT calls.

### Core — `tests/core/test_boiler_call.py`, `test_journal.py`, the analyses

- `call_reason` `outdoor_cutoff` while holding and a room calls; after a fault and before
  `activation_delay` in the order; `no_demand` while holding and nothing calls.
- "Boiler gives no heat": on with reason `outdoor_cutoff` while a room calls; off while none
  calls.
- The journal: one entry at the start and one at the end, with the reading; a release by
  `no_reading`, `doubted` and `room_cold` each with its own kind or cause; none inside the band.
- With W33-D14 (a): a day with the cut-off holding and VT calling 8 h → no "Rooms keep calling",
  no stop counted as cycling, no start caused by those spans, the fit leaves those hours out;
  the same day without the series → as today.

### Home Assistant layer — the settings (`tests/integration/test_config_flow.py`, `test_control_settings.py`, `test_settings_ws.py`)

- The "Control mode" form shows the switch at the simple and the advanced level; switched on, the
  temperature is revealed, pre-filled 20 °C (68 °F where Home Assistant uses °F); saved in °C.
- Refused where neither an outdoor sensor nor a weather entity is picked (the error on the
  switch); accepted with either alone.
- The form's bounds: 9.5 and 30.5 refused, 10 and 30 accepted; text and NaN refused.
- °F: 68 °F stored as 20.0; 50 °F as 10.0.
- Monitoring only: the fields not shown; a stored value kept, unused; no binary sensor.
- Going to "simple" with "restore defaults" keeps both keys.
- A save that changes the threshold while control heats through a lapsing setpoint keeps control
  (no hand-back, I23.5).
- "Heating" losing both outdoor sources while the cut-off is on: "Save and finish" sends the user
  back to "Control mode" with the error; nothing saved.
- The VTherm Dashboard's settings (`settings_ws`): the "Control mode" item shows the new fields;
  a save with the switch on and no outdoor source stops with the form's error, nothing saved.
- The Boiler page's own form (`async_step_page`): a save keeps the stored cut-off as it was.

### Home Assistant layer — the stored value (`tests/integration/test_setup.py`, `test_stored_options.py`)

- Both keys missing → off, no issue.
- Switch on, temperature missing → 20 °C.
- Temperature 9, 31, NaN, inf, "warm", a list, `true` → off, control runs, the repair issue,
  status `invalid`.
- Switch "yes", 1, a list → off, the issue; switch none → off, no issue.
- An entry at minor version 1 with `summer_threshold: 16` → stripped, off (the existing test,
  kept).
- A stray `summer_threshold: 16` at minor version 34 with no new keys → never read, off.
- `summer_threshold: 16` beside the new keys → only the new keys read.

### Home Assistant layer — the outdoor input, at control's level (`tests/integration/`)

With the option on at 20 °C, a room calling, VT's helper on:

- Sensor at 25 °C (and its mean) → off, reason `outdoor_cutoff`, the binary sensor on.
- Sensor unavailable, unknown, stale past its limit, "abc", NaN, inf, 61 °C, −61 °C → after the
  hold, heats; status `no_reading`. Within the hour's hold → released at once too (the source is
  `held`).
- The OTGW's 0.0 after a reset → unknown, released.
- A sensor in °F at 77 °F → 25 °C, holds; with no unit where one is needed → refused as today
  (I14.2), released.
- The weather entity alone at 25 °C → holds; stale → released.
- Sensor cold (12 °C) and the weather entity warm (25 °C), contradicting: the sensor wins, no hold;
  sensor warm and weather cold with the analysis saying "deviates" → released `doubted`.
- The analysis says "stuck" → released `doubted`, though the curve takes the weather.
- The "indoor sensor picked as outdoor" warning open → released `doubted`.
- A trusted room reading 17 °C, calling, while the outdoor sensor reads 25 °C → heats,
  `room_cold`.

### Home Assistant layer — every path (`tests/integration/`)

For the OpenTherm Gateway service, the OTGW firmware over MQTT, EMS-ESP over MQTT, ESPHome, a
boiler module or other entity, and a relay, while the cut-off holds with VT calling:

- The commands written equal those written for VT's "off" in the same situation, keep-alives
  included.
- Nothing is written to any hot-water entity, topic or override.
- Control off, or monitoring only: nothing is written at all.
- Hand-back on exit while holding: as today.

### Home Assistant layer — entities, actions, texts

- The binary sensor exists only with control and the option on; on only while control holds by
  the cut-off; off while released, below or control off.
- Control state attributes and the `call_reason` state; the status recorded, the rest not.
- `set_control` off while holding → hand-back as today; on → the cut-off applies at the next step.
- `tests/test_translations.py`, `tests/test_settings_texts.py` and
  `tests/integration/test_e2e_fixtures.py` (the settings answers, `UPDATE_E2E_FIXTURES=1`).

### The page (vitest, `frontend/src/*.test.ts`; Playwright where a view changes)

- "Boiler now", the Overview and the dashboard widget with `call_reason` `outdoor_cutoff`: the
  words "held off above …" with the threshold and reading in the user's unit; not "the burner
  waits"; no flame drawn.
- The status `room_cold`, `doubted`, `no_reading`: the release words.
- A past moment from the history where the reason was not recorded: no cut-off text is invented.
- Missing or malformed attributes (none, a string for a number, an unknown status): no crash,
  nothing shown for the cut-off.

## J4

- **No scenario today exercises a cut-off**, so none is named for it yet.
- **The simulator can bring each situation about:** `boiler_sim.set_outdoor` (−40 to 40 °C; the
  weather entity reads it + 0.5 K), `fail_signal` with `outdoor` and `weather`,
  `set_room_temperature`, VT's central mode select (`devenv/j4/run.py`), and
  `forget_control_memory` (the outdoor mean restarts at the current reading). The option is set
  through "Control mode" with `save_options` (`devenv/j4/run.py` `control_mode` shows the use).
- **To add (W33.10, the main session):** one scenario file, its steps:
  1. option on at 20 °C, outdoor 25 °C, a room calling → no heat, reason and binary sensor shown;
  2. outdoor 18 °C → heat at once;
  3. outdoor 25 °C, both outdoor signals failed → heat after the release;
  4. outdoor 25 °C, a room set to 4 °C under "Frost protection" → heat (the room guard);
  5. outdoor 25 °C, a room at 16 °C calling → heat (the room guard);
  6. a restart at 25 °C → no heat once the recognition period ends.
- **What J4 cannot bring about,** covered by the tests above instead: a stuck sensor (12 h), a
  sensor deviating from the weather (the simulator's weather follows the sensor), the indoor
  warning (a day of data).
- **Scenarios whose situation the change reaches** (for the pull request's "J4 impact"; the main
  session checks each against its code): G2 (answers the "Control mode" form, which gains fields),
  E5 (VT's "Stopped", whose path through `follow_vt` changes), C2 (the outdoor sensor failed: its
  reasons). With the option off, each must pass as before.

## Risks

- **A warm-reading sensor no check catches, with no room trusted** (every room's thermometer
  lost): the house stays cold above the threshold. The room guard needs one trusted room. The
  user guide says so.
- **A gateway with an OpenTherm thermostat:** `CH=0` masks the thermostat's call too, as VT's
  "off" does now; the wall thermostat cannot heat above the threshold while control runs.
- **A burner start after a restart or a save inside the band** (W33-D7 a), on the side of heat.
- **Auto-TPI** may learn from cycles with no heat (W33-D12).
- **A downgrade** to a version without W33 ignores the keys: the cut-off stops, heating follows
  VT.

## Docs to change (W33.9, English and Polish alike)

- **Scope** (`docs/<language>/specification/scope.md`): principle 11's list of the user's choices
  (the cut-off); principle 12's sixth exception, with its reason (the owner's decision of
  2026-12-16) and its releases; §7's summer bullet (l. 962-964) and the missing-data rule (the
  cut-off released, never zero heat on a failed sensor); §9's strike of 2026-10-10 (lifted for
  this switch, FC1 still struck); §11's list of 2026-09-25 gets a note, not a rewrite.
- **The user guide** (`docs/<language>/user-guide/user-guide.md`): the summer sentence (EN l. 549,
  PL l. 583); the option in "Control mode", what it does and what it risks; hot water per path,
  with the relay case; the releases (no reading, doubted sensor, cold room); Auto-TPI; what the
  page, the binary sensor and the journal show.
- **`technical.md`**: the order of precedence, the module, the entities and attributes.
- **The README pair**: the feature list.
- **`literature.md`**: EN 12098-1 §3.14, Danfoss 1x179, Honeywell §4.2.3.4, Vaillant VRC 720,
  Remeha AP073/AP074, Siemens RVL470 §8.2.2; WHO 2018 gains its new use.
- **`references.md`**, where a reference code is added.
- **The changelog**, under `[Unreleased]`, in the owner's format (Changed).
- **`docs/<language>/development/plan.md`**: W33's row, with a link to this plan, as W36's.
- History stays as it is: `plan-0.2-i8.md`, `plan-0.2.1.md`, the review of 2026-10-04 (its VT-48
  row).

## Out of scope

- A switch from the forecast (FC1, still struck), and learning or applying the threshold by
  itself (the advisor, later).
- A threshold per circuit.
- Any write to the boiler's own summer mode or to hot water; hot-water control.
- Anti-cycling, and any minimum on or off time around the cut-off.
- Exercising pumps and valves during a long cut-off (the boiler's own, and W9's).
- An action for automations (W33-D6 b), and the current preset in `vtherm_api` (W33-D4 c).
