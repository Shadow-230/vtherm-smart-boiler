# Plan 0.2.6, W33 — The central heating held off above an outdoor temperature

Status: approved by the owner on 2026-12-18 ("tak", after the settings form was shown); built
the same day (W33.1 … W33.10 ✅; the J4 scenarios OC1 … OC5 written, run only when the owner
starts a test session). Planned
2026-12-18, revised the same day after the plan's critique (twelve findings, each checked by the
main session), then the owner's answers recorded in each 🔒 question, then the owner's decisions
after a review of the makers' manuals, the standards and the studies (decisions 11, 13–15), then
the technical fixes of a second critique and the owner's answers to its two questions (decisions
16, 17; W33-D16, W33-D17). Built only through the flow of `CLAUDE.md`, "Building a step with
subagents". On the control path: the coder runs on Opus. History once built: only the ✅ of a
finished step is added.

Release: W33 ships in 0.2.7, together with W36's change to how the plugin is installed (the owner,
2026-12-18: 0.2.7 is not released for the release mechanics alone). As for every change, its pull
request names no release.

## Where this comes from

- [`plan-0.2.6.md`](plan-0.2.6.md), section "W33 The central heating held off above an outdoor
  temperature", with its open questions W33-D1 … W33-D10, "The owner's decisions of 2026-12-16"
  and "What this reverses". This plan keeps each question, adds the ones the checks raised
  (W33-D11 … W33-D15), and records the owner's answer of 2026-12-18 in each. The options not
  chosen stay, for history.
- The raw notes: `research/2026-12-16-0.2.6-outdoor-cutoff.md` and
  `research/2026-12-18-w33-plan-notes.md` (git-ignored, on the owner's machine).
- The literature review of 2026-12-18: `research/2026-12-18-w33-literature-manufacturers.md` (the
  makers' controllers) and `research/2026-12-18-w33-literature-standards.md` (standards, building
  physics, studies). The main session spot-checked their key values in the PDFs.

What it does, in one sentence: above a threshold, 20 °C unless the user sets another, the plugin
holds central heating off whatever VT calls, on the same outdoor temperature the heating curve
uses. Hot water works as before.

## The owner's decisions

Of 2026-12-16 (`plan-0.2.6.md`):

1. **Smart Boiler gets the function**, not a user automation and not the VTherm Fine-Grained
   Demand plugin.
2. **Only central heating** is held off above the threshold. Hot water works normally.

Of 2026-12-18:

3. The option belongs to the plugin's general, house-wide settings: **one value for the whole
   house**.
4. W33 ships in 0.2.7 with W36's installation change.
5. Nothing reaches the owner's boiler before the owner's review.
6. **The cut-off is on by default**, at 20 °C, for new and existing installations; after the
   upgrade a Repairs issue says so once (W33-D2).
7. **The band (hysteresis) is a user option**, default 1 K (W33-D2).
8. **"Off" as VT's "off"**, `CH=0` on the gateway: "so as not to overdo it, and do not let the
   boiler switch on" (W33-D1).
9. **No refusal for a missing outdoor source** (W33-D11).
10. **No room guard and no room warning** (W33-D4). The protection against a dangerous setting is
    the threshold's lower limit, 10 °C (chosen over 15 °C), and the band's floor.
11. **The cut-off compares the outdoor value the curve uses** (`OutdoorState.effective`, the
    lower of the current reading and its mean), not a value damped for it alone, chosen after the
    literature review over a separately damped value (W33-D2, W33-D3). The curve stays as it is.
    In the owner's words (W33-D4): "a cold house is expected if the outdoor temperature matches
    the assumptions".
12. The rest as recommended: W33-D5, W33-D6, W33-D7 (b), W33-D12, W33-D13, W33-D14.

After the literature review, the same day:

13. **A sensor fault: an hour, then the cut-off lets go** (W33-D3). While the curve holds the
    last value for its hour (`held`), the cut-off keeps acting on it. At the day's mean
    (`average_24h`), the cold-day value (`cold_day`) or no value at all, it lets go: heating
    follows VT, the status `no_live_reading`. When a live reading returns, it acts again by the
    threshold and the band, with no re-arm delay (W33-D15). The curve stays as it is. The reason:
    every maker that says what it does on a sensor fault heats, and none keeps its cut-off (Facts,
    "The literature"). This replaces decision 11's first form ("exactly the curve's value, with no
    rules of its own"), which held the cut-off on the day's mean while the readings stayed lost.
14. **The remaining accepted risk is a live sensor that reads wrong** — in the sun, or in a warm
    place. The user guide says where to mount the sensor (Risks, Docs).
15. **Out of scope, with their reasons:** exercising pumps and valves during the cut-off, and a
    threshold per circuit (Out of scope).

After the plan's second critique, the same day:

16. **The sensor dropping to the weather entity: an hour, as without a weather entity**
    (W33-D16 (a)). For the hour after the sensor's last reading, the curve's switch to the
    weather entity changes nothing; then the weather entity decides by the threshold and the band.
    Not for a sensor the monitor's check rejects (stuck, or deviating warm): there the weather
    entity decides at once — the main session's reading of the owner's intent, towards heat.
17. **A frozen reading: released after 6 hours without a report** (W33-D17 (a)). The value is the
    plugin's own choice, provisional (K4).

## What this reverses

Each is brought in line by W33.9's docs, in English and Polish:

- **Principle 11's opt-in** (scope §3) and `CLAUDE.md`'s "every user option has a cautious
  default": a control option on by default that holds heating off. A new, named exception, beside
  principle 12's (the owner's decision of 2026-12-18).
- **Principle 12** (scope §3): a sixth stated exception, with its reason.
- **Scope §7:** "Summer and winter come from VT: the plugin has no summer switch of its own" and
  the user guide's same sentence; **"Frost protection is VT's … the plugin heats as for any
  call"**: above the threshold VT's frost call is held off too.
- **The owner's strike of 2026-10-10** (scope §9): lifted for this switch only. FC1 stays struck.
- **0.2.1's removal of `summer_threshold`**: it stays in `REMOVED_CONTROL_OPTIONS`; the new
  option has keys of its own.

Not reversed: principle 11's fixed safeguard, "on a failed outdoor sensor a safe fallback
setpoint, never zero heat". After the curve's hour without a live reading the cut-off lets go and
heating follows VT (decision 13). An earlier form of this plan listed it here; the owner's
decision after the literature review removed it.

## Facts

Verified on `dev` 2dcc453c, VT 12.1.1, 12.0.0 and 10.6.5 (`vendor/`), `vtherm_api` 0.14.1
(`.venv/`), unless marked. File and line in `research/2026-12-18-w33-plan-notes.md`.

### The settings

- **One config entry for the boiler.** Its options menu (`translations/en.json` l. 526-546;
  `config_flow.py` `SECTIONS` l. 3994-3997) has "General" ("The level changes only what you see,
  never what the plugin does", en.json l. 750-761), "Heating" (the outdoor sensor and the weather
  entity are picked there), "Control mode" (`mode`: "Control on", the control mode, the off
  setpoint), and the control items.
- **"Control mode" is always on the menu**, monitoring only too: `mode` is not among
  `CONTROL_ITEMS` (l. 3990), so `section_shown` returns true (l. 4045-4055). Its form
  (`mode_schema` l. 781-804) reveals a field once another answer needs it (the "A2" round in
  `async_step_mode` l. 4238-4256) and refuses with a field error (`_off_setpoint_errors`
  l. 4273-4293). `apply_mode` (l. 1134-1147) stores the mode in `boiler` and the off setpoint in
  `control`. The setup and options flows share the form (`_Steps`). At setup it comes straight
  after "Connection", before "Heating" (l. 5199-5204).
- **The level:** `restore_advanced_defaults` (l. 3801-3814) drops `CONTROL_ADVANCED_KEYS`.
- **Monitoring only stores no write path:** no Control state, no Heat call, no "boiler gives no
  heat" (`sensor.py` l. 608-614, `binary_sensor.py` l. 79-89); a control section stored beside it
  is kept, unused (`control_offered` l. 4029-4035, "A3").
- **The VTherm Dashboard's settings** show the options flow's forms as they are (`settings_ws.py`
  l. 1-17): no form of its own is needed.
- **A stored control number** out of bounds raises (`control_config.py` `_checked`
  l. 1571-1584), which turns control off (`control_options_invalid`, `__init__.py` l. 1490-1510);
  `_correction_limit_kept` (l. 1596-1603) is the pattern of a value that never stops control.
- **Migration:** minor version 34 (`config_flow.py` l. 5179). A one-time notice at an upgrade is
  raised by a migration step, as `_migrate_frost` (`__init__.py` l. 1060-1083, an issue
  `is_persistent=True`) and the reactions' notice (l. 1190-1210). A fixable issue with no flow of
  its own gets Home Assistant's confirm flow (`repairs.py` l. 451-467, `ConfirmRepairFlow`).
- **`changed_defaults.py` does not fit the upgrade notice.** It reviews a *stored* value against an
  *old default*: an equal value is dropped, another is kept for review with "keep my value" or
  "use the new default" (its docstring, l. 1-14; `migrate`, `pending`, `keep`, `use_default`).
  Here nothing is stored, there is no old default, and the notice only informs. W33 uses an issue
  of its own, raised by the migration to minor version 35.
- **Services:** `set_control` and `heat_hot_water_now` only.

### Control

- `core/controller.py`: `decide` (l. 747-813) updates the outdoor state at every step, control on
  or off. `_decide` (l. 816-842): control off, latch, blockers, link, read-back; the boiler's
  fault; the recognition period and "decision 3"; then the heating decision
  (`_heating_decision` l. 987-1135; `_on_off_decision` l. 1138-1182 for a relay).
- **VT's "Stopped"** (`stopped_by_central_mode` l. 1185-1191) ends every hold at once through
  `follow_vt(..., stopped)` (l. 1194-1229) and clears the circuits' claims (l. 1001-1003, I28.3).
- `_want_heat` (l. 1273-1290): the fault first, then VT's call, then a circuit run by other
  automation asking (I8, F3). Its docstring says "summer or winter act on the zones themselves".
- **A circuit run by other automation may feed a tank** ("a fan heater, a ventilation coil, a
  tank", `docs/en/user-guide/user-guide.md` l. 1080-1086).
- **The comfort correction is not offered in this version** (I22, `control_config.py`
  l. 170-178). It rises only with heat flowing and is frozen while hot water runs (`_correction`
  l. 1548-1590).
- **Mixing valves (I28):** with the claim gone, drive B closes at once (`core/mixing.py`
  `drive_valve`); drive A keeps its target (`mixing_drive.py` l. 309-318).
- **The call and "no heat":** `core/boiler_call.py` `CallReason` (l. 25-33), `boiler_call`
  (l. 54-73: rooms calling while VT does not is `below_threshold`), `NoHeatReason` (l. 76-82).
- `tests/core/test_controller.py` l. 304-313 `test_summer_and_winter_come_from_vt` assumes no
  cut-off; it stays as it is, since in `core/` the cut-off is off unless a test gives it (R1,
  "The default lives in the settings only").

### The outdoor value the curve uses

- `OutdoorState` (`core/curve.py` l. 208-218) carries `effective` and its `source`
  (`OutdoorSource`, l. 200-205: `sensor`, `weather`, `held`, `average_24h`, `cold_day`; the
  default is `cold_day`). `update_outdoor` (l. 293-333) sets them:
  - the sensor's reading, else the weather entity's (l. 312-315): the **live** sources; the
    lower of the current reading and its mean (3 h; 12 h with an underfloor room), l. 333;
  - without either, the last effective value for `DEFAULT_HOLD_S`, one hour (l. 233), from the
    last real reading (`held`, l. 322-324);
  - then the last day's mean of the recorded readings, held while the readings stay lost
    (`average_24h`, l. 320-321, 325-326);
  - with too little recorded, `cold_day`: **no effective value** (l. 325-326: the day mean is
    none); the curve then takes its value at −15 °C.
- **A stored state after a restart** keeps `effective`, `source` and `updated_at`
  (`control.py` l. 736-760): with the readings lost at start-up, the hour counts from the last
  real reading before the restart.
- **The protections before it:** a stuck sensor is never used, and one deviating warm gives way to
  the weather entity, or, with no weather reading, to the held value and the fallback
  (`core/signal_check.py` `curve_sensor` l. 543-560). The controller gets only what
  `curve_sensor` lets through (`control.py` l. 4171-4178): a sensor with no reading and one the
  check rejected both arrive as none, so the cut-off needs to be told which (R2 rule 3). Readings
  are used only fresh and in range, −60…60 °C (`core/signals.py` l. 144-146), the gateway's 0.0
  after a reset read as unknown (l. 219-240). The mean is kept across a restart (I12.22). The
  outdoor repair rises after 15 minutes without a reading.
- **When a source last reported.** A `Reading` carries `reported_at`, "when its source last
  reported it, changed or not", and `changed_at` (`core/readings.py` l. 12-24). For an entity,
  `reported_at` is Home Assistant's `last_reported`, else `last_updated`
  (`transport/entities.py` `reported_at` l. 27-30); for a boiler signal it is the later of that and
  the last MQTT message heard for it with its value (`reading` l. 170-176; I19.4, the docstring of
  `core/freshness.py`). The weather entity's reading comes the same way
  (`read_weather_temperature`, l. 244). **Freshness gives a source an age limit only once it has
  been seen repeating an unchanged value** (`core/freshness.py`, docstring): a source that
  reports only on a change has no limit, so a value it stopped sending stays "fresh" — the frozen
  case of W33-D17. The outdoor sensor's limit and the weather entity's are kept apart
  (`coordinator.py` `weather_max_age` l. 2141-2144).
- **Which source reaches W33-D17's 6 hours.** A boiler signal's earned limit runs from 10 to
  30 min, or up to 12 h for a diagnostic one (`core/freshness.py` l. 54-56, `signal_limit`
  l. 104-108). `Signal.OUTDOOR` is not diagnostic: its spec sets no `diagnostic`, which defaults to
  false (`core/signals.py` l. 116, 144-146). So an outdoor sensor that has earned a limit goes
  stale within 30 min and takes W33-D16's path (no reading). The weather entity's limit runs from
  3 to 12 h (`coordinator.py` l. 537, 2141-2144). **Only an outdoor sensor that never earned a
  limit (one that reports only on a change), or a weather entity still below its own limit,
  reaches the 6 hours.**

### VT and `vtherm_api`

- `vtherm_api` 0.14.1 declares no current preset (`interfaces.py` l. 134-310); its optional
  `requested_preset` (l. 343-371; VT 12.0.0 and later) never shows VT's central mode "Frost
  protection", which sets the current preset (VT 12.1.1 `state_manager.py` l. 177-183, 234-237).
  With no room guard (W33-D4), the plugin needs neither.

### Hot water on each path

- **OTGW:** "off" is `CH=0`; the plugin never touches the DHW-enable override
  (`transport/writers.py` l. 25-33).
- **EMS-ESP:** "off" is `selflowtemp` 0, written as telegram 0x1A `UBASetPoints` (or 0x2E): flow
  setpoint, burner power, pump; no hot-water telegram (`research/diy/ems-esp/src/boiler.cpp`
  v3.8.6, l. 1249-1262, 2501-2524).
- **ESPHome OpenTherm:** its heating switch; CH enable (bit 0) and DHW enable (bit 1) are sent
  apart (`research/diy/esphome-opentherm/hub.cpp` l. 73-84).
- **Other entity, boiler module:** a heating switch; **relay:** the relay off. Every device file
  declares `dhw.write: none`.

### VT's Auto-TPI

Read in VT 12.1.1, not seen: Auto-TPI skips a cycle's learning only where VT's own central boiler
was off during its on-phase (`auto_tpi_manager.py` l. 342-351, 671-672, 1504;
`prop_handler_tpi.py` l. 222-235; `feature_central_boiler_manager.py` l. 304-319). Under the
cut-off VT's central boiler is on, so Auto-TPI counts those cycles as heated.

### The literature

A summary of the review of 2026-12-18: the makers' controllers in
`research/2026-12-18-w33-literature-manufacturers.md` (MAN; its §14 compares them, §15 draws the
patterns) and the standards, building physics and studies in
`research/2026-12-18-w33-literature-standards.md` (STD). The files are in
`research/literature/INDEX.md` unless marked below. **The makers' values are settings, not
evidence: no maker gives a reason for its default or its band** (MAN §16).

- **The function is everywhere.** Every weather-compensating controller read has it, as a
  "summer/winter changeover" (Buderus, Bosch, Siemens, Brötje, Wolf, Weishaupt) or a "heating
  limit", "economy function" or "cut-off" (Viessmann, Danfoss, Honeywell, Vaillant). EN 12098-1
  defines a "summer/winter switch function" that switches heating "depending on a function of the
  outside air temperature" and leaves the function open (§3.14, STD §1); its requirement and test
  are in no free preview, not read.
- **Defaults 17–25 °C, most often 17–20 °C:** 17 °C (Buderus Logamatic 4000, EMS plus RC310,
  Siemens RVA63), 18 °C (Siemens RVS), 20 °C (Danfoss, Honeywell, Brötje, Wolf, Weishaupt's
  example), 21 °C (Vaillant with a boiler), 22 °C (Remeha), 25 °C (Viessmann Vitodens 200-W)
  (MAN §14, §15.2).
- **Ranges from 8–10 °C up to 30–40 °C:** 8–30 (Siemens), 10–30 (Remeha, Buderus 4000, EMS plus
  through EMS-ESP), 10–35 (Viessmann), 0–40 (Wolf), 1–50 (Danfoss) (MAN §14).
- **The band: 1 K, or ±1 K around the setting** (a 2 K band): on again 1 K below (Buderus/Bosch,
  Siemens LMS14, Honeywell), ±1 K (Siemens RVA63 and RVS46, Viessmann 200-W). Several state none;
  Danfoss has none and lets its filter do the work. **No maker, standard or study gives a range
  for the band, or a floor for the point where heating returns** (MAN §15.5; STD §3.2).
- **The outdoor value compared.** Most makers compare a **damped** value: a building time
  constant of 12–21 h or more (Siemens 15 h by default, 0–50 h; Viessmann A6 21.3 h), or a mean
  (Brötje, Wolf); Buderus says the switch comes "a few hours" after the threshold is reached
  (MAN §15.3). That is a **seasonal** switch, like the heating limit of building physics, which
  is defined on the daily mean (STD §1, §3.1). The US **"warm weather shutoff"** works on the
  **current** outdoor temperature: factory 68–72 °F (20–22 °C), set "no lower than" the room
  setpoint, 1–2 K above it with night setback (Arena 2013, PDF pp. 22, 36; STD §1, §2.1). **W33
  is of the second kind:** the curve's effective value is the lower of the current reading and
  its 3 h mean (12 h with an underfloor room), so it may act within a day; at 20 °C it seldom
  acts in the heating season (STD §6).
- **Where both values are used, the makers switch off on the warmer view and on again on the
  colder** (Danfoss: on only when current and filtered are below; Honeywell, Siemens RVL470,
  LMS14's 24-hour limit; MAN §15.4). The curve's `min(current, mean)` is the other way round — off
  only when both are above, on as soon as either falls —: the side of heat.
- **The heating limit by building standard,** on the daily mean (Loga, IWU 2004, Tab. 1; SFOE
  leaflet; STD §2.1): old buildings 15–17 °C, renovated 12–15 °C, new 10–12 °C, passive houses
  8–10 °C. The European limit is "always set lower than the room temperature" (SFOE).
- **Hot water always continues** under the makers' cut-off: what is switched off is the heating
  circuit — its pump, its mixing valve, Viessmann's flow setpoint at 0 °C (MAN §15.6).
- **Frost protection** stays active under the cut-off and works on the outdoor temperature at
  1–5 °C (Viessmann on at 1 °C, off at 3 °C; Buderus 4000 1 °C; EMS plus 5 °C; Danfoss 2 °C
  recommended; Vaillant below 4 °C for over 4 h), Remeha at −10 °C (MAN §15.7). **With a true
  reading it can never meet a cut-off at 10 °C or above;** it protects against a wrong one
  (STD §6).
- **On an outdoor-sensor fault, every maker that says what it does heats:** Danfoss assumes 0 °C,
  Viessmann controls as at 0 °C, Buderus 4000 assumes the design minimum, Honeywell undoes its
  cut-off. **None keeps the cut-off.** Vaillant, Remeha, Siemens, Brötje, Wolf and Buderus EMS
  plus do not say (MAN §15.8, §16; STD §3.4).
- **Pumps and valves are exercised** after 24 h or more standing still, from daily to every third
  day, for 5 s to 7 min (Danfoss, Honeywell, Siemens, Wolf, Buderus MM100; MAN §15.7).
- **The makers set the threshold per heating circuit**, some with one central value for every
  circuit (Siemens RVA63 and RVS, Buderus 4000; MAN §14).
- **A sunlit sensor reads high:** a shielded sensor in front of a façade read up to 2.8 °C high,
  peaks 2.9–4.8 °C, "up to 5 degrees" with no wind (Teichmann et al., *Sensors* 2024; STD §3.3);
  a bare sensor in direct sun was not measured, its error assumed larger. Arena 2013 (PDF p. 30)
  puts it away from every exhaust vent and out of direct sun "during any portion of the day";
  the SFOE leaflet warns that the reading is "often wrong (faulty outdoor sensor or solar
  radiation)".
- **How W33's values compare.** 20 °C sits among the makers' defaults (the commonest value with
  17 °C) and at the bottom of the US warm weather shutoff's factory values. It is above every
  European heating limit, but that is another quantity: a daily-mean limit of 15 °C and a
  current-value cut-off of 20 °C are different rules (STD §6). The range 10–30 °C is the makers'
  commonest (Remeha, Buderus); its bottom reaches the new-building and passive-house limits, though
  on a 3 h value 10 °C is already sharp — an afternoon at 11 °C could cut heating on a day whose
  mean is 6 °C (STD §6) —, and its top serves only as "almost never". The band's default, 1 K, is
  the makers' value; **its range 0.5–3 K and the 9 °C return floor remain the plugin's proposals,
  provisional (K4).**
- **Copies without a row in `INDEX.md`:** Siemens RVA63 and RVS46 and Viessmann Vitotronic 200-H
  (`research/literature/i28-outdoor/`), Wolf's mixer module (`i28-valve/`); their sources are in
  `research/2026-12-09-i28-literature-outdoor.md` and `…-valve.md` (MAN §16). Siemens RVL470,
  Siemens LMS14 and Wolf BM-2 were read online, not kept.

### Assumed

- **A relay at the thermostat terminals** switches space heating only (a combination boiler's
  room-thermostat contact as usually wired). Either way it is VT's own "off".
- **EMS-ESP:** that the boiler still heats hot water with `UBASetPoints` at 0.
- **The water while a circuit asks under the cut-off** is worked out as under "Stopped" today with
  such a circuit asking. A test pins it (W33.8).

## The rules (the owner's decisions written in)

### R1 — The option

- Three keys in the `control` section:
  - `outdoor_cutoff`: on or off, **default on**;
  - `outdoor_cutoff_temperature`: °C, **10–30** in steps of 0.5, default 20;
  - `outdoor_cutoff_band`: K, **0.5–3** in steps of 0.5, default 1 (provisional, K4: below
    0.5 K, a sensor reporting in half degrees toggles it on one step, `core/signals.py` l. 227;
    3 K is the plugin's choice).
- Shown in "Control mode" at both levels of detail; hidden in monitoring only. The temperature and
  the band are revealed while the switch is on ("A2"); switched off, they are kept, hidden.
  Temperatures in °F, and the band as a difference in °F, where Home Assistant uses °F (I14.13).
- **The form refuses** a threshold outside 10–30 °C, a band outside 0.5–3 K, and a band that puts
  the point where heating returns (threshold − band) below **9 °C** — the range's bottom less the
  default band, so 10 °C keeps working with 1 K. No source gives such a floor; 9 °C is the
  plugin's proposal, provisional (K4).
- **The floor in °F.** A °F answer is stored rounded to two decimals and clamped to the bounds
  (`units.py` `stored_value` l. 285-291), so threshold − band may land a hair under 9 °C (or
  9.00 °C may come out 8.999…). The floor is compared with a tolerance, the same in the form and
  in the stored value's parser: at least the controller's `_EPSILON` (`core/controller.py`
  l. 1444, 1e-9) for the arithmetic, and wide enough for the two stored values' rounding to two
  decimals (`STORED_DIGITS`, `units.py` l. 200) — 0.01 K is proposed (two values, each off by
  up to 0.005). A stored value off the 0.5 step (as a °F answer gives) is never unusable for
  that: only the bounds and the floor count. The floor's error names the floor in the user's unit
  (48.2 °F where Home Assistant uses °F).
- **The default lives in the settings only.** In `core/`, `ControlConfig.outdoor_cutoff` defaults
  to none (off), so no core test changes by itself; "on at 20 °C with 1 K" is applied where the
  stored options are read (`control_config.py`).
- **No refusal for a missing outdoor source.** The form's description says the cut-off acts only
  with an outdoor sensor or a weather entity picked under "Heating"; without one it never holds
  (status `no_live_reading`).
- Not an advanced key ("restore defaults" never resets it); not among the answers a save compares
  for a hand-back (I23.5's carry).
- **A stored value is read as follows** (W33-D13):
  - a key missing, or none: its default;
  - the switch off (a usable `false`): the cut-off off; the hidden threshold and band are kept
    but neither checked nor refused, in the form or in the store;
  - a value that cannot be used — a threshold, band or switch of the wrong type, NaN, out of range,
    or a band past the 9 °C floor (with the tolerance above): the cut-off off, control runs, a
    repair issue names it, status `invalid`. The issue is a live state, as
    `control_options_invalid` is (`__init__.py` `_report_control_problem` l. 1490-1510): raised or
    deleted at each setup from the stored value, so a fixed value clears it at the save's reload.
- **The upgrade** (minor version 35, `__init__.py`): nothing is written into the options (missing
  keys read as their defaults). Where a write path is stored (control configured, switched on or
  not), one issue `outdoor_cutoff_on` is raised: "The outdoor cut-off is on at 20 °C", what it
  does, a link to the settings. Fixable with Home Assistant's confirm flow (acknowledged, it
  goes) and persistent across restarts. It is deleted once the stored cut-off differs from its
  defaults, and once the entry becomes monitoring only (checked at each setup). Raised once, by
  the migration, never again. A new entry gets the cut-off on, with no issue. Monitoring only: no
  issue.
- **Removing the entry** deletes both issues: `outdoor_cutoff_on` and the unusable value's join
  the list `async_remove_entry` deletes (`__init__.py` l. 1425-1448).

### R2 — The cut-off's state (pure, `core/outdoor_cutoff.py`)

Worked out at every control step, control on or off, from the previous state, the option, the
outdoor state the curve uses — its effective value and its source (Facts) — and two inputs the
Home Assistant layer adds (W33.6a): **whether the monitor's check rejected a live sensor**
(`curve_sensor` gave none while the sensor had a fresh reading: stuck, or deviating warm), and
**the report time of the live source the curve took** (`Reading.reported_at`, Facts, "When a
source last reported"). Nothing else. The curve is not changed: it goes on using the weather
entity, the day's mean and the cold-day value as today.

1. **Option off or unusable:** never holds (status `off`, `invalid`).
2. **A live reading, or the curve's hour:** with the source `sensor` or `weather` (live), or
   `held` (the curve's last value for its hour after the readings are lost), the effective value
   is compared by the band (rule 5), except as rules 3 and 4 say. Holding goes on through a
   dropout of less than an hour.
3. **The sensor without a reading, the weather entity standing in** (W33-D16): where the curve's
   source is `weather` because the outdoor sensor has **no reading** — missing, unavailable, or
   stale by its earned limit —, and the cut-off last acted on the sensor less than the curve's
   hour ago (`DEFAULT_HOLD_S`, `core/curve.py` l. 233), the state **stays as it was**, as on
   `held`: the weather entity's value is shown, not compared. After that hour, the weather
   entity's value is compared by the band. Each step the cut-off acts on the sensor starts the
   hour again, so a sensor that drops out and comes back changes the state at most once an hour.
   **Not where the check rejected a live sensor** (stuck, or deviating warm, `core/signal_check.py`
   `curve_sensor` l. 543-560): there the weather entity is compared at once, as the curve takes
   it. With no outdoor sensor picked, the weather entity is always compared. The time the
   cut-off last acted on the sensor is kept in its state in memory, never stored.
4. **A frozen reading** (W33-D17): where the live source the cut-off acts on — the sensor, or the
   weather entity — has **sent no report for 6 hours** (`FROZEN_S`), neither a new value nor the
   same value again, the cut-off **lets go**: not holding, status `no_live_reading`, heating
   follows VT. A fresh report brings it back by the band (rule 5) from "not holding". The age is
   `now − reported_at`, never below zero (a report "later than now", the clock set back, counts
   from now). 6 hours is the plugin's own choice, provisional (K4): no source gives one. A value
   the source repeats unchanged is a report and keeps it live.
5. **The band:** holding starts once the value is **above** the threshold (strictly), and ends
   once it is **at or below** threshold − band. In between, the state stays as it was.
6. **No live reading past the hour:** with the source `average_24h` or `cold_day`, or no
   effective value at all (no outdoor source picked, none yet, a value that is not finite): **not
   holding, at once, from holding too**, status `no_live_reading`. Heating follows VT. The day's
   mean is never compared, whatever its value.
7. **A live reading back** after rule 4 or 6: compared by rule 5 from "not holding" — above the
   threshold, holding again at that step; in the band or below, not holding. **No re-arm delay**
   (W33-D15).
8. **No stored state:** after a restart or a reload the previous state is "not holding", and the
   time the cut-off last acted on the sensor is unknown (rule 3 then compares the weather entity
   at once); the outdoor state is kept across a restart (I12.22), its source included, so the
   readings lost at start-up give `held` until an hour after the last real reading, then rule 6.

The status shown: `off`, `holding`, `below` (no hold: under the threshold, or in the band coming
from below), `no_live_reading`, `invalid`; with `since`, the threshold, the band, the value read,
its source and when that source last reported.

**Why `no_live_reading`, not `no_reading`** (the name the owner left to the plan): at
`average_24h` the curve has a value, so "no reading" would contradict the value shown beside it.
**One status covers every release for want of a live reading** — no source picked, a source lost
past the hour, a source frozen for 6 hours —: the source shown beside it tells which (`sensor` or
`weather`: frozen; `average_24h` or `cold_day`: lost or none picked), so one status keeps one
word on the page and in the translations. "No source picked" and "lost" cannot be told apart by
the pure function (with neither, the curve's source is `cold_day` too, `core/curve.py` l. 205);
the form's description covers the first, the outdoor repair issue the second.

### R3 — What control does while it holds

- **Heating off as VT's "off":** the command each path's device file defines for "off", with its
  keep-alives — `CH=0` on the gateway, the heating switch off on ESPHome and an entity,
  `selflowtemp` 0 on EMS-ESP, the relay off. No hand-back, nothing written to the boiler's own
  memory. The water decided as at VT's "off" today.
- **Precedence:** control off, a latch, the blockers, the link, the read-back, the boiler's fault,
  the recognition period and "decision 3" come first, as today. Then the cut-off, which holds off
  VT's call, VT's frost calls included.
- **A circuit run by other automation asking still heats**, on top of the cut-off as on top of VT
  (it may be a tank): the reason `circuit_asks`, as today.
- **Holds end at once:** VT's off-hold and the hold through VT's activation delay end at the step
  the cut-off starts, as at "Stopped". When it ends, VT's "on" applies at the same step.
- **The circuits' claims** are cleared, as at "Stopped" (I28.3): drive B closes, drive A keeps its
  target; a circuit run by other automation keeps its need.
- **The comfort correction** (not offered, I22) is frozen while the cut-off holds.
- **Reasons — one rule, by VT's helper:**
  - **VT's helper on** (VT calls): mode `idle`, reason `outdoor_cutoff`; never
    `activation_delay` (VT is not waiting).
  - **VT's helper off:** the reasons as today, the status `holding`. That includes
    `activation_delay` while VT waits its delay: today's `_vt_waits` (`core/controller.py`
    l. 1265-1269) shows it only while VT's helper is off and heating is not wanted, and the cut-off
    changes neither. `outdoor_cutoff` is never shown there.
  - A circuit run by other automation asking: `circuit_asks`, as today, whatever VT's helper.
- **The call and the signal:** `CallReason.OUTDOOR_CUTOFF` where VT's helper is on and the
  cut-off holds, after the fault; with VT's helper off, `boiler_call` (`core/boiler_call.py`
  l. 54-73) is unchanged — `activation_delay` (l. 68-69), `below_threshold` or `no_demand` as
  today. The two never meet, since they depend on opposite states of VT's helper.
  `NoHeatReason.OUTDOOR_CUTOFF` while VT calls and the cut-off holds, so SmartPI's "heating
  unavailable" counts no power.

### R4 — Where it does not act

- **Monitoring only:** the fields hidden; a stored value kept, unused; no entity, no issue.
- **Control configured but off, handed back or latched:** nothing written; the Control state shows
  "would hold".
- **After a hand-back** to a thermostat or the boiler's own control ("decision 3"'s included), the
  boiler is theirs.

## For the owner (🔒) — answered 2026-12-18

### W33-D1 ✅ How heating is held off on each path

**The owner, 2026-12-18: (a)** — as VT's "off" today, keep-alives included: `CH=0` on the
gateway, CH enable off through ESPHome's heating switch; no hand-back, nothing written to the
boiler's memory. In the owner's words, `CH=0` "so as not to overdo it, and do not let the boiler
switch on". Monitoring only: the fields hidden; control off: "would hold" (i). This changed
`plan-0.2.6.md`'s recommendation, which let the option be set in monitoring only: monitoring only
has no Control state to show it.

For history: (b) a hand-back — the boiler goes back to its thermostat and heats; (c) the boiler's
own summer mode — a write to its memory, not on every path; (ii) the fields in monitoring only, with
an entity of their own.

### W33-D2 ✅ The default, the threshold and the band

**The owner, 2026-12-18:**

- **On by default**, threshold **20 °C**, for new entries and, at the upgrade, existing ones. A
  new exception to principle 11's opt-in ("What this reverses").
- **After the upgrade a Repairs issue says so once**, with a link to the settings; it goes when
  acknowledged or when the setting is changed. An issue of its own, not `changed_defaults.py`
  (Facts: that module reviews a stored value against an old default; here nothing is stored).
- **The band is a user option**, default 1 K, beside the threshold — the makers' value. No maker,
  standard or study gives a range (Facts, "The literature"): 0.5–3 K is proposed, provisional
  (K4).
- **The threshold's range stays 10–30 °C**; the form refuses anything below 10 °C (the owner chose
  10 °C over 15 °C). The point where heating returns, threshold − band, may not fall below 9 °C
  (proposed, provisional, K4; no source).
- **The reading: the curve's effective value**, confirmed after the literature review over a value
  damped for the cut-off alone. Most makers compare a damped value (a building time constant of
  12–21 h, a seasonal switch); the US warm weather shutoff (Arena 2013: factory 68–72 °F, no lower
  than the room setpoint) works on the current temperature. W33 is of the latter kind: it may act
  within a day, and at 20 °C it seldom acts in the heating season (Facts, "The literature").
- **20 °C and 10–30 °C kept** after the review: 20 °C is among the makers' defaults (17–25 °C,
  most often 17–20 °C) and their commonest range is 10–30 °C (Facts, "How W33's values
  compare").
- The monitor's measured heating threshold is shown in the form's description as a hint when it is
  known, never applied. It is shown only where it lies below the current threshold − band. At or
  above that point the cut-off itself shapes the days: those it held while VT called are left out
  of the fit (W33-D14), so a change point found there is not measured and would only echo the
  setting. At setup there is no monitor yet: the hint is empty.

For history: off by default, opt-in (principle 11, this plan's earlier recommendation); a fixed
1 K band; a separate 24-hour mean, as Honeywell's "averaged", or a damped value with a building
time constant, as most makers (considered after the literature review, not chosen); the current
reading alone.

### W33-D3 ✅ A wrong or missing outdoor reading

**The owner, 2026-12-18, after the literature review: an hour, then the cut-off lets go**
(decision 13, R2):

- While the curve holds the last value for its hour (`held`), the cut-off keeps acting on it.
- At `average_24h`, `cold_day` or no value at all, it lets go at once: heating follows VT, the
  status `no_live_reading`.
- When a live reading returns, it acts again by the threshold and the band. No re-arm delay.
- The curve stays as it is; the plugin's other protections stay too — a stuck sensor never used,
  one deviating warm giving way to the weather entity (or, without one, to the hour and then the
  release), the outdoor repair after 15 minutes. No release for a doubted live sensor or for the
  indoor warning, and no "lower of two live sources".

The reason: every maker that says what it does on a sensor fault heats — Danfoss assumes 0 °C,
Viessmann controls as at 0 °C, Buderus the design minimum, Honeywell undoes its cut-off — and none
keeps the cut-off (Facts, "The literature").

For history:

- **The owner's first answer of 2026-12-18**, replaced the same day: the cut-off uses exactly the
  outdoor value the curve uses, the day's mean included, held while the readings stay lost, with
  no rules of its own ("the protections for a missing sensor already exist"). Its accepted risk —
  a sensor failing on a warm day keeping heating off until fixed — is gone with it.
- (earlier recommendation) act only on a live `sensor` or `weather` reading, released at once on
  `held` too, and released while a check doubts the sensor;
- (critique) the lower of the sensor and the weather entity.

### W33-D4 ✅ Frost protection and a cold room

**The owner, 2026-12-18: no room guard and no room warning.** Nothing releases the cut-off for a
cold room or a frost call, and no Repairs issue is raised for a cold room. In the owner's words: "a
cold house is expected if the outdoor temperature matches the assumptions". The protection against
a dangerous setting is the threshold's lower limit, 10 °C, and the band's floor (W33-D2). The
literature agrees as far as a true reading goes: the makers' frost protection works at 1–5 °C
outdoors and can never meet a cut-off at 10 °C or above; it guards against a wrong reading. A lost
sensor is now released after the hour (W33-D3); a live sensor that reads wrong is the accepted
risk (Risks).

For history: (a) a room guard, releasing below 18 °C (WHO 2018) and 0.5 K below the room's target,
back at 19 °C; (b) also VT's frost preset through `requested_preset`; (c) asking VT's author for the
current preset in `vtherm_api`; a Repairs warning for a trusted room below 5 °C, cleared at 7 °C
(S-57's values; Vaillant holds rooms at 5 °C at least under frost protection, Honeywell's room
frost-protection limit is 10 °C).

### W33-D5 ✅ Hot water on each path

**The owner, 2026-12-18: as recommended** — unaffected, because the write is the one VT's "off"
gets today (Facts); a relay is boiler-dependent (assumed). A tank on a circuit run by other
automation keeps heating (W33-D7). The user guide says so and names the relay case.

### W33-D6 ✅ What the user sees

**The owner, 2026-12-18: as recommended.**

- **Control state:** the status, `since`, the threshold, the band, the value read and its source;
  the reason `outdoor_cutoff` where VT calls.
- **Heat call** (`call_reason`) and **"boiler gives no heat"**: `outdoor_cutoff`, where VT calls.
- **The page's Overview and "Boiler now", and the VTherm Dashboard:** "VT calls — heating held off
  above {threshold} (outdoors {value})", not "the burner waits" (W31).
- **The journal:** one entry where holding starts and one where it ends, with the value and its
  source; nothing inside the band.
- **A binary sensor "Outdoor cut-off"**, created with control and the option on: on while control
  holds heating off by it.
- **No new action.** This changed `plan-0.2.6.md`'s recommendation (an admin-only action, as
  `set_control`): the owner chose the plugin over an automation, and an action is a new input
  boundary.
- **Diagnostics and the AI assistants' Settings and Boiler status tools:** the option, the status
  and the value.
- **Repairs:** the upgrade's one-time notice (W33-D2) and an unusable stored value (W33-D13); none
  for the cut-off itself.

For history: (b) an admin-only `set_outdoor_cutoff` action.

### W33-D7 ✅ Interactions

**The owner, 2026-12-18: as recommended.**

- VT's holds and activation delay ended at once, never started under the cut-off.
- The lowest water temperature and the water's target as at VT's "off".
- Mixing valves: claims cleared as at "Stopped".
- The boiler pump's overrun: the boiler's own; W9 later.
- **A circuit run by other automation asking: (b) it still heats**, on top of the cut-off as on top
  of VT: it may be a tank, and holding it off would cut hot water (decision 2 of 2026-12-16). This
  changed `plan-0.2.6.md`'s recommendation and this plan's first one (held off as central
  heating).
- **A restart or a save: (a) no stored state.** Above the threshold the cut-off holds again once
  the recognition period ends; inside the band it starts not holding.
- The comfort correction, not offered, frozen while holding.

For history: (a) the circuit held off too; (b) the state kept in the control store.

### W33-D11 ✅ Where the option goes, and at which level

**The owner, 2026-12-18:** in "Control mode", at both levels of detail, hidden in monitoring only.
**No refusal when no outdoor source is picked**, in the form or at the final save: with the
cut-off on by default it would block every save. Without an outdoor value the cut-off does not
hold (`no_live_reading`), and the form's description says so. This changed this plan's earlier
rule (a refusal, then a check at the setup flow's final save).

For history: (b) "Link with Versatile Thermostat"; (c) "Heating"; (d) "General", rejected.

### W33-D12 ✅ VT's Auto-TPI

**The owner, 2026-12-18: as recommended (a)** — the user guide and the option's description say
that Auto-TPI may learn from cycles with no heat while the cut-off holds, and that its learning is
best left off above the threshold.

For history: (b) later, with the owner's consent for the issue, ask VT's author for a way to tell
VT's central boiler that the boiler gives no heat; (c) pausing Auto-TPI, rejected.

### W33-D13 ✅ An unusable stored value

**The owner, 2026-12-18: as recommended (a)** — the cut-off off, control runs, a repair issue names
it, the status `invalid`.

For history: (b) control off with `control_options_invalid`, as PB-24.

### W33-D14 ✅ The monitor's analyses under the cut-off

**The owner, 2026-12-18: as recommended (a), in W33** — the cut-off's spans recorded as a series of
their own, left out where an analysis reads VT's call as heat asked of the boiler: `core/stops.py`,
`core/starts.py`, `core/breaks.py`, `core/building.py`.

**The heating threshold's fit works on whole days** (`core/building.py` l. 150-175,
`change_point`: each day's energy against its daily mean outdoor temperature). Leaving out only
the cut-off's hours would lower a day's energy against an unchanged mean and pull the fit down.
So the fit leaves out **whole days on which the cut-off held while VT called**; the other
analyses, which work on spans, leave out the spans. (A fix after the second critique.)

For history: (b) later.

### W33-D15 ✅ The boiler cycling at the cut-off's edges

**The owner, 2026-12-18: the band alone, confirmed after the literature review.** No re-arm
delay. A dropout shorter than the hour starts nothing: the cut-off keeps acting on `held`. A
longer one releases once, after the hour, and a live reading back above the threshold holds again
at once: one start and one stop per loss of over an hour. A sensor that comes and goes is bounded
by the same hour, since each real reading starts the hour again (`core/curve.py` l. 322-324): it
cannot release more than once an hour. The same hour bounds a sensor that drops to the weather
entity (W33-D16), and a frozen source is let go once, after 6 hours (W33-D17). There is no room
guard to toggle. No maker read sets a
timer of its own beside its damping, except the Ariston group's minimum time above the threshold
(MAN §15.3).

For history: (a) a 30-minute re-arm delay after any release, with a 0.5 K band on the room-target
side; (b) keep the last state while the source is `held` — what decision 13 now does, within the
hour; (c) both — the owner's first answer, replaced the same day by W33-D3's.

## For the owner (🔒) — after the second critique, answered 2026-12-18

Two findings of the plan's second critique, checked by the main session and put to the owner.

### W33-D16 ✅ The sensor dropping to the weather entity

The finding: where the sensor drops out for a step and the curve takes the weather entity, a
weather entity that reads a little colder could end the hold at once and the sensor's return start
it again — the boiler started and stopped several times an hour (holding on `sensor` at 21 °C,
`weather` at 18.5 °C, the sensor lost for one step several times an hour).

**The owner, 2026-12-18: (a), "an hour, as without a weather entity"** (R2 rule 3):

- While the outdoor sensor has no reading (missing, unavailable, stale by its earned limit), for
  the hour after the cut-off last acted on it (`DEFAULT_HOLD_S`), the curve's switch from `sensor`
  to `weather` does not change the cut-off's state, as `held` does not.
- After that hour, the weather entity's value decides by the threshold and the band.
- At most one start an hour.
- **The one exception, the main session's reading of the owner's intent, towards heat:** this
  applies only to a sensor without a reading. Where the monitor's check rejects a live sensor
  (`curve_sensor` gives none for a stuck sensor, or for one deviating warm, `core/signal_check.py`
  l. 543-560), the weather entity decides at once, as the curve does. Otherwise a stuck-warm
  sensor that keeps reporting would keep the cut-off on its value indefinitely.

For history: **(b)**, put to the owner and not chosen — "The weather entity stands in at once, as
the curve does. With a sensor that drops out often, the boiler may start every few minutes." It
was the plan's rule before the answer.

### W33-D17 ✅ A frozen reading

The finding: a source that reports only on a change earns no age limit (`core/freshness.py`), so
a sensor or weather entity that stops sending keeps its last value "fresh" for ever, and a warm
value frozen in summer would hold heating off into the autumn.

**The owner, 2026-12-18: (a), "release after 6 hours without a reading"** (R2 rule 4):

- The cut-off lets go (heating follows VT) when the source it acts on — the sensor or the weather
  entity — has sent no report for 6 hours: neither a new value nor the same value again. 6 hours
  is the plugin's own choice, provisional (K4).
- The report time is the one the plugin already reads for freshness, `Reading.reported_at`:
  Home Assistant's `last_reported` (else `last_updated`), or a later MQTT message heard with the
  value (Facts, "When a source last reported").
- A fresh report brings it back by the threshold and the band. The curve is not changed.
- The status: `no_live_reading`, reused (R2, "Why `no_live_reading`"): the source shown beside it
  (`sensor` or `weather`) tells a frozen source from a lost one.

For history: **(b)**, put to the owner and not chosen — "No change; the user guide describes the
risk. A stuck sensor is found after 12 h, and only with a weather entity." It was the plan's rule
before the answer: no age limit of the cut-off's own, a value acted on for as long as freshness
let the curve use it.

## Steps

Each step for one agent, in the order of "Building a step with subagents". The coder (`sb-coder`,
on Opus for W33.1–W33.6) and the test writer (`sb-test-writer`) work side by side from this plan.

- **W33.1 — `core/`, the cut-off.** ✅ New `core/outdoor_cutoff.py`, pure: `CutoffConfig` (on,
  threshold, band; none where off or unusable), `CutoffStatus`, the state (holding, status, since,
  and when it last acted on the sensor) and `follow_cutoff(previous, config, outdoor,
  sensor_rejected, reported_at, now)` as R2: the sources it compares (`sensor`, `weather`, `held`)
  named in one place, every other source or a missing or non-finite value released
  (`no_live_reading`); the weather entity standing in for a sensor without a reading kept to the
  state for the hour (rule 3, `DEFAULT_HOLD_S` from `core/curve.py`, not a copy); `FROZEN_S` =
  6 h (rule 4; the plugin's own, provisional, K4, no source). Constants with their sources: the
  threshold's bounds 10–30 (Remeha AP073, Buderus Logamatic 4000) and default 20 (Danfoss,
  Honeywell, Brötje, Wolf; the US warm weather shutoff's factory 68–72 °F, Arena 2013), the
  band's default 1 (Honeywell, Siemens, Buderus/Bosch) and its range 0.5–3 (provisional, K4, no
  source), the return floor 9 °C (provisional, K4, no source). The module docstring says why the
  day's mean is never compared: every maker that states its sensor-fault rule heats.
- **W33.2 — `core/`, control.** ✅ `core/controller.py`: `ControlConfig.outdoor_cutoff` (default
  none, off: the "on at 20 °C" default lives only in `control_config.py`, R1), `ControlState.cutoff`,
  the status in `ControlDecision`; `ControlInputs` gains `outdoor_sensor_rejected` (default false)
  and `outdoor_reported_at` (default none, read as "no report known": the frozen rule then does
  not act, so a caller that does not give it changes nothing); `decide` follows the cut-off after
  the outdoor update;
  `_want_heat` takes it after the fault and before VT's call, a circuit asking still heating;
  `follow_vt` gets `stopped or holding`; claims cleared as at "Stopped" in `_heating_decision`;
  `_on_off_decision` likewise; the reasons by R3's one rule — `Reason.OUTDOOR_CUTOFF` only where
  VT's helper is on, `_vt_waits` and its `activation_delay` unchanged where it is off; the comfort
  correction frozen while holding. The module docstring's precedence and `_want_heat`'s
  docstring say the new rule.
- **W33.3 — `core/`, the call, the signal, the journal.** ✅ `core/boiler_call.py`:
  `CallReason.OUTDOOR_CUTOFF`, `NoHeatReason.OUTDOOR_CUTOFF`. `core/journal.py`: the kinds for
  start and end, with the value, its source and the threshold.
- **W33.4 — `core/`, the analyses.** ✅ `core/history.py`, `core/history_store.py`: a series
  `outdoor_cutoff` beside `vt_called`, read defensively like the store's other series; one place
  that says "heat asked of the boiler"; `core/stops.py`, `core/starts.py`, `core/breaks.py` leave
  out the spans; `core/building.py`'s fit (`change_point` and the days it is given) leaves out
  **whole days** on which the cut-off held while VT called (W33-D14).
- **W33.5a — the settings.** ✅ `control_config.py`: the three keys, defaults and bounds, parsed into
  `CutoffConfig` without raising, the problem kept for its repair issue; the 9 °C floor compared
  with the tolerance of R1, an off-step value accepted. `config_flow.py`: `mode_schema` (the
  switch on by default, the temperature and the band revealed while it is on and a control mode
  is picked — the "A2" round at setup too), °F through `units.py` (the threshold as a
  temperature, the band as a difference), `apply_mode` (hidden fields keep their stored values),
  the refusals (bounds; the floor, its error naming 9 °C in the user's unit), the hint
  placeholder (empty at setup; only a measured threshold below threshold − band), the keys out of
  `CONTROL_ADVANCED_KEYS` and of the hand-back answers (`fixed_keys`); `const.py`: the comment
  over `REMOVED_CONTROL_OPTIONS`. `translations/en.json` (config and options `mode`: fields,
  descriptions with what it does and what it risks — on by default, no live outdoor reading no
  hold, a lost sensor holding for an hour and then letting go or giving way to the weather
  entity, a source silent for 6 hours let go, a sensor in the sun or a warm place reading high
  (mount it out of the sun), frost calls held off, hot water, Auto-TPI —, the errors) and the
  keys in `pl.json`.
- **W33.5b — the upgrade and the issues.** ✅ `config_flow.py`: `MINOR_VERSION` 35. `__init__.py`:
  the migration to 35 raising `outdoor_cutoff_on` where a write path is stored; at each setup,
  `outdoor_cutoff_on` deleted once the stored cut-off differs from its defaults or the entry is
  monitoring only; both new issues added to `async_remove_entry`'s list (l. 1425-1448);
  `translations/en.json` (the two issues) and the keys in `pl.json`.
- **W33.6a — the Home Assistant layer, control.** ✅ `control.py` `_inputs` (l. 4171-4178): the
  two new inputs — `outdoor_sensor_rejected` true where the snapshot had a fresh sensor value and
  `curve_sensor` gave none; `outdoor_reported_at`, the `reported_at` of the reading the curve
  takes (the sensor's from the snapshot, else the weather entity's from
  `read_weather_temperature`), none where neither is taken; the status into the control
  status; `coordinator.py`: the series recorded (W33.4), the journal entries; `__init__.py`: the
  unusable value's issue raised or deleted at each setup, as `_report_control_problem`
  (l. 1490-1510) does for `control_options_invalid`.
- **W33.6b — the Home Assistant layer, what the user sees.** ✅ `sensor.py`: the Control state
  attributes (`outdoor_cutoff`, `outdoor_cutoff_since`, `outdoor_cutoff_threshold`,
  `outdoor_cutoff_band`), unrecorded but the status; `binary_sensor.py`: "Outdoor cut-off" and the
  new `call_reason` state; `entity.py`; `diagnostics.py`; `llm.py`; `journal.py`;
  `translations/en.json` (reasons, attribute states, `call_reason`, the no-heat reason, the binary
  sensor, the journal texts) and the keys in `pl.json`.
- **W33.7 — the page and the VTherm Dashboard.** ✅ `frontend/src/boiler-now.ts`, `status.ts`,
  `overview.ts`, `schematic.ts`, `dashboard-widgets.ts`, `journal-view.ts`, `types.ts` as they
  need; the page's texts in `custom_components/vtherm_smart_boiler/frontend/translations/en.json`
  and `pl.json`. The bundle is rebuilt by the main session where `frontend/node_modules` is real.
- **W33.8 — tests** ✅ (`sb-test-writer`), from this plan. In `core/` the cut-off is off unless a
  test gives it, so core tests change only where they test it. Existing Home Assistant tests that
  assume no cut-off (any that heat above 20 °C outdoors through the stored options) switch the
  option off, saying why. `tests/integration/test_j4_upgrade.py` l. 145 asserts the J4 copy of
  the minor version equals `MINOR_VERSION`: it follows W33.10's change.
- **W33.9 — docs** ✅ (`sb-docs-writer`), English and Polish, below.
- **W33.10 — J4** ✅ (the main session writes `devenv/j4/` and `sim/`): the scenario below, run only
  when the owner starts a test session; `devenv/j4/upgrade_stores.py` l. 227 `CURRENT_MINOR` 34 →
  35 (read by `tank.py` l. 599 and checked by `tests/integration/test_j4_upgrade.py` l. 145);
  `j4_faults.restore_entry` deletes `outdoor_cutoff_on` as it deletes the cap issue
  (`sim/custom_components/j4_faults/__init__.py` l. 165-167).

## Tests

Every test asserts at control's level: what is written to the boiler, the mode and reasons, the
message, no crash. "Heats" means the path's "on" command; "off" means the path's usual "off".

### Core — `tests/core/test_outdoor_cutoff.py` (new)

Positive:

- Option off: never holds, at 30 °C.
- Threshold 20, band 1: 20.1 → holds; 20.0 → does not (strictly above); from holding, 19.1 →
  holds, 19.0 → ends.
- Band 0.5: from holding, 19.6 → holds, 19.5 → ends. Band 3: 17.1 → holds, 17.0 → ends.
- Back and forth inside the band (19.2, 19.8, 20.0, 19.5 …): no change of state at any step.
- The bounds: threshold 10 with band 1 (returns at 9.0), threshold 30 with band 3.
- **The live sources and the hour are compared:** `sensor` and `weather` at 25 → holds; `held`
  at 25 → holds, from not holding too (a restart inside the hour); `held` at 19.5 → the state
  stays as it was (the band) — the value and its source in the status.
- **Through a dropout inside the hour:** holding at 25 on `sensor`, then `held` at 25 for
  several steps → holding throughout, `since` unchanged, no end and no new start.
- **The weather entity standing in for a sensor without a reading** (R2 rule 3, W33-D16):
  - the critique's case: holding on `sensor` at 21 °C, the weather entity at 18.5 °C, the sensor
    lost for one step several times an hour (the source `sensor`, `weather`, `sensor` …) → holding
    throughout, no end and no start; the weather's value shown, not compared;
  - the sensor lost for 59 minutes, the weather entity at 18.5 °C → still holding; at 61 minutes
    → the weather decides: ends (18.5 ≤ 19); with the weather at 19.5 → still holding (the band);
  - not holding on `sensor` at 18 °C, the weather entity at 25 °C for 59 minutes → not holding;
    after the hour → holds;
  - **the sensor rejected by the check** (`sensor_rejected` true: stuck, or deviating warm),
    holding on `sensor` at 21 °C, the weather entity at 18.5 °C → ends at that step;
  - no outdoor sensor ever seen (only `weather`) → the weather compared at every step;
  - a restart (no state) with the source `weather` → the weather compared at once.
- **A frozen reading** (R2 rule 4, W33-D17), on `sensor` and again on `weather`, holding at 25 °C:
  - the value unchanged but re-reported (`reported_at` moving on) for 10 h → holding;
  - no report for 5 h 59 min → holding;
  - no report for 6 h 01 min → not holding, `no_live_reading`, the source still `sensor` (or
    `weather`) shown;
  - a report after that at 25 °C → holds at that step; at 19.5 °C → not holding (from "not
    holding", in the band); at 18.5 °C → not holding;
  - `reported_at` none (no report time known) → acts by the band, no release;
  - `reported_at` later than now (the clock set back) → age 0, acts; the clock then moving on 6 h
    from that moment → released, never earlier; `reported_at` NaN or ±inf → treated as none, no
    crash.
- A source change between `sensor` and `weather` with the sensor's reading fresh and not rejected
  does not occur (the curve takes the sensor); a `weather` source with `sensor_rejected` false and
  no sensor seen since the start → compared (rule 3's last case).
- **A live reading back after the release:** released (`average_24h`), then `sensor` at 25 →
  holds at that step; at 20.1 → holds; at 20.0 → not holding (strictly above); at 19.5 (in the
  band) → not holding, then 20.1 → holds. No delay at any step.
- The effective value is the lower of the current reading and its mean: current 25, mean 18 → no
  hold.

Negative, at every input:

- **Released past the hour:** holding at 25, then the source `average_24h` with a value of 25,
  30 or 60 → not holding at that step, `no_live_reading`; the day's mean never compared, from
  not holding too.
- `cold_day`, or no effective value with any source (none yet, a restored state with none) → not
  holding, `no_live_reading`, from holding too.
- A value NaN, +inf or −inf on `sensor`, `weather` or `held` → not holding, `no_live_reading`,
  no crash.
- `held` with no effective value (should not happen) → not holding, no crash.
- Option unusable (threshold or band none, NaN, out of range; threshold − band below 9) →
  `invalid`, never holds, whatever the source.
- The clock set back → no crash, `since` never in the future.

### Core — `tests/core/test_controller.py`

- Holding, VT calling (its helper on): "off" (water path: CH off, the water as at VT's "off";
  relay: relay off), mode `idle`, reason `outdoor_cutoff`, no `activation_delay`.
- Holding, rooms calling while VT's helper is off: reasons as today, status `holding`, no
  `outdoor_cutoff` reason.
- **Holding, VT's helper off and VT waiting its delay** (`vt_delay` true) → off, reason
  `activation_delay` as today, no `outdoor_cutoff`; VT's helper then on → reason
  `outdoor_cutoff`, `activation_delay` gone, still off. The same with the option off → today's
  reasons exactly (the helper on → heats).
- Holding, VT's frost call (a room at VT's frost preset calling, or under "Frost protection") →
  off, reason `outdoor_cutoff` (the owner's decision: no release).
- VT's off-hold, and the hold through VT's activation delay, running as the cut-off starts → off at
  that step. The cut-off ends with VT calling → heats at the same step.
- **Holding, a circuit run by other automation asking → heats** at its need, reason `circuit_asks`;
  with no mixing circuit and the claims cleared → no crash.
- The claims cleared at the step it starts.
- The boiler's fault first; the recognition period keeps its last command; "decision 3" as today.
- Control off, handed back, latched: no command; the status `holding` where it would hold.
- "Stopped" and the cut-off together → off, no hold.
- The comfort correction switched on in the core config (not offered to users), rooms short: no
  rise over hours of holding.
- **The sensor lost, through `update_outdoor` itself** (the curve's real function, not a stub),
  no weather entity, holding at 25 °C, VT calling: at 59 minutes after the last reading → still
  off, the source `held`, nothing written that lights the burner; at 61 minutes, with a day's
  mean of 25 → heats at that step (the path's "on", the reason no longer `outdoor_cutoff`),
  `no_live_reading`; with too little recorded (`cold_day`) → heats likewise. The water and the
  curve at that step are the curve's as today (the day's mean, or the cold-day value), unchanged
  by the cut-off.
- **The default in `core/`:** a `ControlConfig()` with no cut-off given, outdoor 30 °C, VT
  calling → heats, as before W33.
- **The reading back** at 25 °C after that → off at that step, reason `outdoor_cutoff` where VT
  calls; at 19.5 °C → heats on.
- **A sensor that comes and goes**, readings 70 minutes apart at 25 °C, VT calling throughout →
  at most one release and one hold per gap; never more than one start an hour.
- **The sensor lost with a weather entity** (W33-D16), VT calling, holding on `sensor` at 21 °C,
  the weather entity at 18.5 °C: the sensor lost for one step several times an hour → off
  throughout, no start; lost for 61 minutes → heats at that step (the weather decides).
- A stuck sensor (`sensor_rejected`): the curve takes the weather entity (`curve_sensor`) and the
  cut-off compares it at once; a stuck sensor with no weather entity → the curve's hour on
  `held`, then released.
- A sensor deviating warm with a colder weather entity → the weather compared at once; with no
  weather reading → the curve's hour, then released.
- **A frozen reading at control's level** (W33-D17): holding at 25 °C on `sensor`, VT calling, no
  report for 6 h 01 min → heats at that step, `no_live_reading`; a report then at 25 °C → off at
  that step.
- A restart: the stored state with the source `sensor` at 21 °C → holds once the recognition
  period ends; at 19.5 °C (in the band) → not holding, heats where VT calls; the readings lost at
  start-up, the last reading 30 minutes before → `held`, holds, then released 30 minutes later;
  the last reading 2 hours before → released at once.

### Core — `test_boiler_call.py`, `test_journal.py`, the analyses

- `call_reason` `outdoor_cutoff` while holding and VT's helper is on, after the fault;
  `activation_delay` while holding, VT's helper off and VT waiting its delay; `below_threshold`
  while holding, rooms calling and VT's helper off with no delay; `no_demand` while nothing
  calls.
- "Boiler gives no heat": on with `outdoor_cutoff` while VT calls and the cut-off holds;
  `vt_not_calling` as today while VT's helper is off; off while no room calls.
- The journal: one entry at the start and one at the end; none inside the band.
- A day with the cut-off holding and VT calling 8 h → no "Rooms keep calling", no stop counted as
  cycling, no start caused by those spans; without the series → as today.
- **The heating threshold's fit (`core/building.py`):** days on which the cut-off held while VT
  called are left out **whole** — the same days with only those hours removed would lower each
  day's energy at an unchanged mean: assert the fit with the days left out equals the fit of the
  other days alone, and differs from the hours-removed one. A day on which the cut-off held while
  VT did not call → kept. Too few days left on either side → no point found, as today
  (`MIN_FIT_DAYS`).
- **The form's hint:** a measured threshold of 15 °C with the cut-off at 20 °C and 1 K → shown;
  19 °C (= threshold − band) or 22 °C → not shown; no measured value → not shown.
- The stored series, malformed (not a list, values of the wrong type, timestamps not numbers, out
  of order, duplicated, in the future) → the bad points left out, the analyses run as today, no
  crash.

### Home Assistant layer — the settings (`tests/integration/test_config_flow.py`, `test_control_settings.py`, `test_settings_ws.py`)

- "Control mode" shows the switch **on** at both levels for a new entry; the temperature (20 °C,
  68 °F where Home Assistant uses °F) and the band (1 K, shown as 1.8 °F) revealed; saved in °C
  and K.
- **No refusal without an outdoor source**, in the options flow and at setup (where "Control mode"
  comes before "Heating"): saved; the status then `no_live_reading`, nothing held.
- The threshold: 9.5 and 30.5 refused, 10 and 30 accepted; text, NaN refused.
- The band: 0.4 and 3.1 refused, 0.5 and 3 accepted; text, NaN refused; threshold 10 with band
  1.5 (returns at 8.5) refused, with band 1 accepted; threshold 11 with band 2 accepted.
- °F: 68 °F stored as 20.0 °C; a band of 1.8 °F stored as 1.0 K.
- **The floor in °F:** 51 °F with a band of 2.8 °F (10.56 °C − 1.56 K = 9.00 °C after rounding,
  checked by the main session) → accepted, stored, and the stored value not unusable at the next
  setup (control runs, the cut-off on, no repair issue); 50 °F with 2.8 °F (10.00 °C − 1.56 K =
  8.44 °C) → refused, the error naming
  48.2 °F; a pair whose stored difference lands 0.005 under 9 °C → accepted (the tolerance), 0.02
  under → refused. The values stored from °F, off the 0.5 step → read as usable.
- **The switch off** with the hidden threshold and band left as stored (25 °C and 2 K, say) →
  saved, the switch off, the threshold and band unchanged, no refusal from the hidden fields; a
  stored pair past the floor hidden behind the switch off → no refusal either.
- **At setup**, "Control mode" picks the mode in the same form: monitoring only → the cut-off's
  fields hidden; a control mode → the "A2" round shows them, the switch on; back to monitoring
  only → hidden again, nothing refused.
- **The hint at setup** → empty (no monitor yet); the description reads without it.
- Monitoring only: the fields hidden; a stored value kept, unused; no binary sensor, no issue.
- "Restore defaults" at "simple" keeps the three keys.
- A save that changes the threshold or the band while control heats through a lapsing setpoint
  keeps control (I23.5).
- The VTherm Dashboard's settings show the new fields; a refused band stops its save, nothing
  saved.
- The Boiler page's own form keeps the stored cut-off.

### Home Assistant layer — the stored value and the upgrade (`tests/integration/test_setup.py`, `test_stored_options.py`)

- **An entry at minor version 34 without the keys, control configured** → after the migration:
  the cut-off on at 20 °C with a 1 K band; the issue `outdoor_cutoff_on` raised once; after a
  restart, not raised again; acknowledged → gone; the setting changed (off, or another threshold or
  band) → gone; the setting saved unchanged → stays.
- The same entry with control configured but switched off → the issue raised.
- The issue raised, then the entry made monitoring only → gone at the next setup.
- The entry removed → `outdoor_cutoff_on` and the unusable value's issue both gone.
- Monitoring only → on (unused), no issue.
- A new entry → on, no issue.
- A key missing, or none → its default.
- Threshold 9, 31, NaN, inf, "warm", a list, `true`; band 0, 4, NaN, "one", a list; switch "yes",
  1, a list; threshold − band below 9 by more than the tolerance → the cut-off off, control runs,
  the repair issue, `invalid`.
- Threshold 10.56 with band 1.56 (stored from °F, off the step), and threshold − band 0.005 under
  9 → usable, no issue; 0.02 under 9 → unusable, the issue.
- **The unusable value's issue is a live state:** raised at setup; the value fixed and saved → gone
  at the reload; the value made unusable again by hand in the store → raised at the next setup.
- An entry at minor version 1 with `summer_threshold: 16` → stripped; the new keys at their
  defaults.
- A stray `summer_threshold: 16` at minor version 35 → never read.

### Home Assistant layer — the outdoor input, at control's level (`tests/integration/`)

With the cut-off at its defaults, VT's helper on, a room calling:

- Sensor at 25 °C (and its mean) → off, reason `outdoor_cutoff`, the binary sensor on.
- The weather entity alone at 25 °C → off.
- No outdoor sensor or weather entity picked → heats, `no_live_reading`.
- **A dropout under the hour:** sensor unavailable, unknown, stale, "abc", NaN, inf, 61 °C, the
  OTGW's 0.0 after a reset, with no weather entity, after 25 °C → the curve's held value: still
  off at 59 minutes, the source `held` shown, nothing written that lights the burner; the outdoor
  repair after 15 minutes.
- **A dropout over the hour:** the same at 61 minutes, a day's mean of 25 °C recorded → heats
  (the path's "on", as VT calls), `no_live_reading`, the binary sensor off, the journal's end
  entry; with too little recorded (`cold_day`) → heats likewise. The outdoor repair stays.
- **The reading back** at 25 °C → off at that step; at 19.5 °C → heats on.
- **The sensor lost, the weather entity live** (W33-D16): holding on the sensor at 25 °C, the
  sensor unavailable, the weather entity at 25 °C → off, the source `weather`; the weather
  entity at 18 °C → still off for the hour after the sensor's last reading, the weather's value
  shown; at 61 minutes → heats; the sensor back and lost again several times within an hour →
  no start.
- A sensor in °F at 77 °F → 25 °C, off; with no unit where one is needed → refused as today
  (I14.2), the curve's fallbacks follow.
- **A sensor the check rejects** (W33-D16's exception): stuck at 25 °C while the weather entity
  reads 12 °C → the curve takes the weather: heats at that step. A sensor deviating warm with a
  colder weather entity → the weather compared at once.
- **A frozen reading** (W33-D17), the entity's `last_reported` set by the test: an MQTT-style
  sensor that writes only on a change and has earned no age limit, holding at 25 °C → off at
  5 h 59 min without a report, heats at 6 h 01 min (`no_live_reading`, the source `sensor`
  shown); the same value re-reported (a new `last_reported`, the state unchanged) → off, the
  6-hour count started again; an MQTT message heard for
  the signal with its value (I19.4) counts as a report. The same for the weather entity alone.

### Home Assistant layer — every path (`tests/integration/`)

For the OpenTherm Gateway service, the OTGW firmware over MQTT, EMS-ESP over MQTT, ESPHome, a boiler
module or other entity, and a relay, while the cut-off holds with VT calling:

- The commands written equal those for VT's "off" in the same situation, keep-alives included.
- Nothing written to any hot-water entity, topic or override.
- Control off, or monitoring only: nothing written.
- Hand-back on exit while holding: as today.

### Home Assistant layer — entities, actions, texts

- The binary sensor exists only with control and the option on; on only while control holds by
  the cut-off.
- Control state attributes and `call_reason`; the status recorded, the rest not.
- `set_control` off while holding → hand-back as today; on → the cut-off applies.
- `tests/test_translations.py`, `tests/test_settings_texts.py`,
  `tests/integration/test_e2e_fixtures.py` (`UPDATE_E2E_FIXTURES=1`).

### The page (vitest, `frontend/src/*.test.ts`; Playwright where a view changes)

- "Boiler now", the Overview and the dashboard widget with `call_reason` `outdoor_cutoff`: "held off
  above …" with the threshold and value in the user's unit; not "the burner waits"; no flame.
- The status `no_live_reading` and `invalid`: their words.
- A past moment whose reason was not recorded: no cut-off text invented.
- Missing or malformed attributes: no crash, nothing shown for the cut-off.

## J4

- **No scenario today exercises a cut-off.**
- **The simulator can bring each situation about:** `boiler_sim.set_outdoor` (a temperature in
  °C; the weather entity reads it + 0.5 K), `fail_signal` with `outdoor` and `weather`,
  `set_room_temperature`, VT's central mode select (`devenv/j4/run.py`), and
  `forget_control_memory` (the outdoor mean restarts at the current reading). The option is set
  through "Control mode" with `save_options`.
- **To add (W33.10, the main session):** one scenario file, its steps:
  1. at the defaults, `set_outdoor` 25 °C, then `forget_control_memory` so the curve's mean
     starts at 25 °C (from the simulator's 3 °C the 3 h mean would take hours to pass 20 °C; as U1
     does, `run.py` l. 732-745, `paths.py` l. 1242-1248), a room calling → no heat, the reason
     and the binary sensor shown;
  2. the band: from holding at 25 °C, outdoor 19.5 °C → still no heat (inside the band; the
     effective value is the lower of the reading and its mean, so it reads 19.5 °C at once); then
     18.5 °C → heat at that step;
  3. outdoor 25 °C (with `forget_control_memory` again), both outdoor signals failed for a few
     minutes → still no heat, the source `held` shown; the signals back → still no heat, no
     journal entry for an end or a start;
  4. outdoor 25 °C, VT's "Frost protection", a room at 4 °C → no heat (the owner's decision);
  5. a restart at 25 °C → no heat once the recognition period ends;
  6. threshold 10 °C with a band of 1.5 K → refused;
  7. **the release after the hour, without waiting it:** both outdoor signals failed, then
     `j4_faults.restart_with_stores` (`sim/custom_components/j4_faults/__init__.py`
     l. 132-147) with a control store whose outdoor state has `source: sensor`, an effective
     value of 25 °C and `updated_at` two hours back (read by `control.py` `_outdoor`
     l. 745-760) → after the recognition period, heat where VT calls, the status
     `no_live_reading`; the signals back at 25 °C → no heat again at once. Checked by the main
     session: `restart_with_stores` disables and enables only the plugin's entry (l. 132-147),
     `STORES` has `"control": ".control"` (l. 51-53), the control store's `outdoor` is
     `{average, effective, source, updated_at}` (`control.py` l. 728-762), and the simulator's
     failed signals stay failed while only the plugin restarts (`boiler_sim/__init__.py`
     l. 382-388);
  8. **the weather entity standing in** (W33-D16): holding at 25 °C on the sensor, only the
     outdoor sensor failed (`fail_signal` `outdoor`), then `set_outdoor` 17 °C (the weather entity
     reads it + 0.5 K, `boiler_sim/weather.py` l. 17, 43-44) → still no heat, the source
     `weather` and its 17.5 °C shown (the hour after the sensor's last reading); the sensor back
     at 17 °C → heat at that step.
- **Not in J4, covered by the tests:** the weather entity deciding once the hour has run (the
  cut-off's memory of the sensor is not stored, so a restart cannot stand in for the hour), and a
  frozen reading (W33-D17: no simulator service keeps a value available while it stops
  reporting, and 6 hours is too long for a run).
- **The upgrade:** Y1 and Y2 (`devenv/j4/upgrade.py`) run the migrations from beta.1 and beta.2;
  the migration to minor version 35 raises `outdoor_cutoff_on` there. Their checks of the issues
  must allow it. `j4_faults.restore_entry` deletes `outdoor_cutoff_on` beside the cap issue
  (l. 165-167), so the next Y1 or Y2 run sees it raised again rather than ignored.
  `upgrade_stores.py` l. 227 `CURRENT_MINOR` becomes 35 (`tank.py` l. 599 reads it;
  `tests/integration/test_j4_upgrade.py` l. 145 checks it against `MINOR_VERSION`).
- **Every scenario now runs with the cut-off on.** The simulator's outdoor temperature is 3 °C by
  default (`sim/custom_components/boiler_sim/__init__.py` l. 185), and no `set_outdoor` call in
  `devenv/j4/` was found above 18 °C; `run.py` l. 2421 takes its value from its caller, which the
  main session checks.
- **Code that answers or reads the "Control mode" form, which gains fields:** `Run.switch`
  (`run.py` l. 153-176), used by nearly every scenario; the instance setup (`setup_instance.py`
  l. 369); X1 (`device_files.py` `mode_shown` l. 222-242); the options walk (`options.py`
  `GATEWAY_ITEMS` l. 54-62, `base.py` l. 114, `run.py` l. 216); G2 (`run.py` l. 1026-1046).
- **Scenarios whose situation the change reaches:** E5 (`follow_vt`'s stop path), C2 (the outdoor
  sensor failed); Y1, Y2 and Z5 (`tank.py` l. 565, which reads `CURRENT_MINOR` at l. 599);
  U1 and U2 share `forget_control_memory` with the new scenario, unchanged.
- **The pull request's "J4 impact"** names the new scenario, E5, C2, Y1, Y2, Z5, X1, G2, and
  every scenario that goes through `Run.switch` or the options walk (the form gains fields).

## Risks

- **The owner's accepted risk: a live sensor that reads wrong.** A sensor in the sun, or in a warm
  place (a boiler room, a loft, near an exhaust vent), reads high while it still reports. The
  cut-off then holds heating off, VT's frost calls included, while the rooms cool. The size of the
  error: a shielded sensor in front of a façade read up to 2.8 °C high, peaks 2.9–4.8 °C, "up to 5
  degrees" with no wind (Teichmann et al. 2024); a bare sensor in direct sun was not measured and
  is assumed to err more. What limits it: the curve's lower of the current reading and its 3 h
  mean, so a short sunlit spike does not cut heating, and heating returns as soon as either
  falls; a sensor deviating warm from the weather entity gives way to it at once (`curve_sensor`,
  W33-D16's exception); a
  sensor indoors limits itself — the house cools, the reading falls, heating returns. What does
  not: a sensor in the sun all afternoon passes the mean too, and one in a warm, unheated room
  can hold heating off while the house cools. No automatic protection beyond these; the remedy is
  where the sensor is mounted — out of direct sun at any time of the day and away from every
  exhaust vent (Arena 2013, PDF p. 30; SFOE) — and the user guide says so (Docs). In the owner's
  words: "a cold house is expected if the outdoor temperature matches the assumptions".
- **A lost sensor holds heating off for up to an hour** above the threshold (the curve's `held`),
  then lets go: heating follows VT, on the day's mean or the cold-day value as the curve does
  today. The outdoor repair after 15 minutes tells the user. A warm day's mean can no longer hold
  heating off (decision 13).
- **A sensor that comes and goes** above the threshold: one release after each gap of over an
  hour, and one hold when it returns — at most one start an hour (W33-D15). With a weather entity,
  likewise: the weather entity decides only an hour after the sensor's last reading (W33-D16).
- **A sensor lost while the weather entity reads colder** keeps heating off for up to an hour
  after the sensor's last reading, though the weather entity is below threshold − band (W33-D16).
- **A frozen reading:** a source that stops reporting but keeps its value — an MQTT sensor whose
  device died, a weather service that stopped updating — keeps a warm value in force for up to
  6 hours, then the cut-off lets go (W33-D17). 6 hours is the plugin's own choice, provisional
  (K4). The other way round, a sensor that reports only on a change and earned no age limit, on a
  night when the temperature does not move by its step, may be released after 6 hours though it
  works: heating then follows VT — towards heat — until its next report.
- **The upgrade turns it on** for every installation with control: above 20 °C outdoors heating
  stops where it ran before. The Repairs notice and the changelog say so.
- **A gateway with an OpenTherm thermostat:** `CH=0` masks the thermostat's call too.
- **A circuit run by other automation heats under the cut-off**: rooms whose valves VT holds open
  may take some of its water.
- **Auto-TPI** may learn from cycles with no heat (W33-D12).
- **A downgrade** ignores the keys: heating follows VT.

## Docs to change (W33.9, English and Polish alike)

- **Scope** (`docs/<language>/specification/scope.md`): principle 11 — the cut-off among the
  user's choices and its on-by-default exception; the failed-sensor safeguard kept (after the
  curve's hour the cut-off lets go); principle 12's sixth exception, with its reason; §7's summer
  bullet (EN l. 962-964), the frost protection bullet and the missing-data rule; §9's strike of
  2026-10-10 (lifted for this switch, FC1 still struck); §11's list of 2026-09-25 gets a note.
- **The user guide** (`docs/<language>/user-guide/user-guide.md`): the summer sentence (EN l. 549,
  PL l. 583); §4.5 "Frost protection" (EN l. 813, PL l. 859): above the threshold VT's frost calls
  are held off; the option in "Control mode", on by default, its band, what it risks; that it acts
  on the current outdoor temperature within a day, not as a makers' seasonal switch on a damped
  value, and how to choose the threshold (at or above the rooms' temperature); a lost sensor — an
  hour, then heating follows VT, or the weather entity decides where one is picked (at once
  where the plugin's check finds the sensor stuck or reading too warm); **a source that stops
  reporting but keeps its value: up to 6 hours, then heating follows VT**, and a sensor that
  reports only on a change may be let go after 6 quiet hours; **where to mount the outdoor
  sensor**: out of direct sun at any time of the day, away from exhaust vents (kitchen, bathroom,
  dryer, the boiler's flue), not in a heated or warm space, and why (a sensor in the sun reads
  several degrees high and holds heating off) (Arena 2013, PDF p. 30; Teichmann et al. 2024;
  SFOE); hot water per path, with the relay
  case and a circuit run by other automation; Auto-TPI; the upgrade's notice; what the page, the
  binary sensor and the journal show.
- **`technical.md`**: the order of precedence, the module, the keys and the migration, the
  entities and attributes.
- **The README pair**: the feature list.
- **`literature.md`**: the sources W33's values and rules rest on — EN 12098-1 §3.14; Danfoss
  1x179 and its sensor-fault rule; Honeywell §4.2.3.4; Vaillant VRC 720; Remeha AP073/AP074;
  Siemens RVL470 §8.2.2 (read online); Viessmann Vitotronic 200-H (A5, A6) and Vitodens 200-W;
  Buderus Logamatic 4000 and RC310, Bosch CW 400; Siemens RVA63 and RVS46; Brötje SGB; Wolf
  BM-2 and MM; Arena 2013 (warm weather shutoff, the sensor's siting); Teichmann et al. 2024 (the
  sunlit sensor); Loga, IWU 2004 and the SFOE leaflet (the heating limit by building). The
  copies without a row in `INDEX.md` (Facts, "The literature") get their source from the i28
  notes; the main session adds their rows, which the planner's guard did not let this plan do.
- **`references.md`**, where a reference code is added.
- **The changelog**, `[Unreleased]`, Changed: on by default at 20 °C, what the user must do to
  change or switch it off; a lost outdoor sensor holds heating off for at most an hour, a source
  that stops reporting for at most 6 hours; mount the sensor out of the sun.
- **`docs/<language>/development/plan.md`**: W33's row, with a link to this plan.
- History stays as it is: `plan-0.2-i8.md`, `plan-0.2.1.md`, the review of 2026-10-04.
  `CLAUDE.md`'s "Where to continue" is the main session's.

## Out of scope

- A switch from the forecast (FC1, still struck); learning or applying the threshold by itself.
- **A threshold per circuit**, as the makers set it: later, if a user asks. The owner wants one
  house-wide value (decision 3).
- Any write to the boiler's own summer mode or to hot water; hot-water control.
- Anti-cycling, any minimum time or re-arm delay around the cut-off.
- A value damped for the cut-off alone (decision 11); any change to the curve's outdoor value or
  its hour.
- A room guard, a room warning, any release for a doubted live sensor (W33-D3, W33-D4).
- **Exercising pumps and valves during the cut-off** (anti-seize), which the makers do after 24 h
  or more standing still: in summer today VT does not call either, so the valves already stand
  still all summer; W33 adds no new idle time. It stays with W9 and W14's rest (`plan-0.3.md`)
  (the owner, 2026-12-18).
- An action for automations, and the current preset in `vtherm_api`.
