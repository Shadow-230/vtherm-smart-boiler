# Plan 0.2.6, W33 — The central heating held off above an outdoor temperature

Status: decisions recorded 2026-12-18; waiting for the owner's go-ahead to build. Planned
2026-12-18, revised the same day after the plan's critique (twelve findings, each checked by the
main session), then the owner's answers recorded in each 🔒 question. Built only through the flow
of `CLAUDE.md`, "Building a step with subagents". On the control path: the coder runs on Opus.
History once built: only the ✅ of a finished step is added.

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
11. **The cut-off uses exactly the outdoor value the curve uses**, with the plugin's existing
    protections and no rules of its own for the sensor (W33-D3, W33-D15). The owner's words: "a
    cold house is expected if the outdoor temperature matches the assumptions" and "the
    protections for a missing sensor already exist".
12. The rest as recommended: W33-D5, W33-D6, W33-D7 (b), W33-D12, W33-D13, W33-D14.

## What this reverses

Each is brought in line by W33.9's docs, in English and Polish:

- **Principle 11's opt-in** (scope §3) and `CLAUDE.md`'s "every user option has a cautious
  default": a control option on by default that holds heating off. A new, named exception, beside
  principle 12's (the owner's decision of 2026-12-18).
- **Principle 11's fixed safeguard** "on a failed outdoor sensor a safe fallback setpoint, never
  zero heat": with a sensor that fails on a warm day, the held value and then the day's mean keep
  the cut-off holding while the readings stay lost (the owner's accepted risk, Risks).
- **Principle 12** (scope §3): a sixth stated exception, with its reason.
- **Scope §7:** "Summer and winter come from VT: the plugin has no summer switch of its own" and
  the user guide's same sentence; **"Frost protection is VT's … the plugin heats as for any
  call"**: above the threshold VT's frost call is held off too.
- **The owner's strike of 2026-10-10** (scope §9): lifted for this switch only. FC1 stays struck.
- **0.2.1's removal of `summer_threshold`**: it stays in `REMOVED_CONTROL_OPTIONS`; the new
  option has keys of its own.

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
  cut-off; with the cut-off on by default it runs with the option off (W33.8).

### The outdoor value the curve uses

- `OutdoorState.effective` (`core/curve.py` l. 209-218), from `update_outdoor` (l. 290-333):
  - the sensor's reading, else the weather entity's (l. 312-315); the lower of the current
    reading and its mean (3 h; 12 h with an underfloor room);
  - without either, the last effective value for an hour (`held`, l. 316-325);
  - then the last day's mean of the recorded readings, held while the readings stay lost
    (`average_24h`);
  - with too little recorded, `cold_day`: **no effective value** (l. 326: the day mean is none);
    the curve then takes its value at −15 °C.
- **The protections before it:** a stuck sensor is never used, and one deviating warm gives way to
  the weather entity (`core/signal_check.py` `curve_sensor` l. 543-560); readings are used only
  fresh and in range, −60…60 °C (`core/signals.py` l. 144-146), the gateway's 0.0 after a reset
  read as unknown (l. 219-240). The mean is kept across a restart (I12.22). The outdoor repair
  rises after 15 minutes without a reading.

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

In `research/literature/INDEX.md`, unless marked; read again on 2026-12-18 for the band:

- EN 12098-1:2022, §3.14: the "summer/winter switch function".
- Danfoss ECL A231/A331, "Summer, cut-out" 1x179 (pp. 74-75 and the parameter list): off above the
  value; on again once the actual **and** the filtered outdoor temperature are below it; factory
  20 °C, OFF or 1–50 °C. **No band of its own:** the filter does that work.
- Honeywell SDC §4.2.3.4 (pp. 54-55): off on the averaged and current temperature; undone 1 K
  beyond the value — **a fixed 1 K**, not a setting; undone on a sensor defect and while frost
  protection is active; factory 20 °C.
- Vaillant VRC 720, "AT-Abschaltgrenze": 21 °C with a boiler; **no band stated**.
- Remeha Tzerra Ace AP073: 10–30 °C, default 22 °C; AP074 forces summer, "hot water stays on"; a
  "neutral band summer" state (AM091), **its width not stated**.
- Siemens RVL470 §8.2.2: a 1 K switching differential. **Read online (manualslib); not kept, not
  in `INDEX.md`.** Whether it can be set was not seen.
- **So no maker's manual here gives a range for the band**, and none gives a floor for the point
  where heating returns. The range and the floor below are the plugin's proposals, provisional
  (K4).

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
- **No refusal for a missing outdoor source.** The form's description says the cut-off acts only
  with an outdoor sensor or a weather entity picked under "Heating"; without one it never holds
  (status `no_reading`).
- Not an advanced key ("restore defaults" never resets it); not among the answers a save compares
  for a hand-back (I23.5's carry).
- **A stored value is read as follows** (W33-D13):
  - a key missing, or none: its default;
  - a value that cannot be used — a threshold, band or switch of the wrong type, NaN, out of range,
    or a band past the 9 °C floor: the cut-off off, control runs, a repair issue names it, status
    `invalid`.
- **The upgrade** (minor version 35, `__init__.py`): nothing is written into the options (missing
  keys read as their defaults). Where a write path is stored (control configured, switched on or
  not), one issue `outdoor_cutoff_on` is raised: "The outdoor cut-off is on at 20 °C", what it
  does, a link to the settings. Fixable with Home Assistant's confirm flow (acknowledged, it
  goes) and persistent across restarts. It is deleted once the stored cut-off differs from its
  defaults. Raised once, by the migration, never again. A new entry gets the cut-off on, with no
  issue. Monitoring only: no issue.

### R2 — The cut-off's state (pure, `core/outdoor_cutoff.py`)

Worked out at every control step, control on or off, from the previous state, the option and the
outdoor state the curve uses. Nothing else: no rules of its own for the sensor.

1. **Option off or unusable:** never holds.
2. **The value read:** `OutdoorState.effective`, whatever its source — the sensor, the weather
   entity, the hour's held value, the day's mean. With no effective value (none yet, or
   `cold_day`), nothing to compare: not holding, status `no_reading`.
3. **The band:** holding starts once the value is **above** the threshold (strictly), and ends
   once it is **at or below** threshold − band. In between, the state stays as it was.
4. **No stored state:** after a restart or a reload the previous state is "not holding"; the
   outdoor mean is kept across a restart (I12.22).

The status shown: `off`, `holding`, `below` (no hold: under the threshold, or in the band coming
from below), `no_reading`, `invalid`; with `since`, the threshold, the band, the value read and its
source.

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
- **Reasons:** mode `idle` with `outdoor_cutoff` only where VT calls (its helper on). Nothing
  calling, or rooms calling while VT's helper is off: the reasons as today, the status `holding`.
  No `activation_delay` reason under the cut-off.
- **The call and the signal:** `CallReason.OUTDOOR_CUTOFF` where VT calls, after the fault and
  before VT's activation delay; `NoHeatReason.OUTDOOR_CUTOFF` while VT calls and the cut-off
  holds, so SmartPI's "heating unavailable" counts no power.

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
- **The band is a user option**, default 1 K, beside the threshold. No maker's manual read gives a
  range (Facts): 0.5–3 K is proposed, provisional (K4).
- **The threshold's range stays 10–30 °C**; the form refuses anything below 10 °C (the owner chose
  10 °C over 15 °C). The point where heating returns, threshold − band, may not fall below 9 °C
  (proposed, provisional, K4; no source).
- The reading: the curve's effective value (W33-D3).
- The monitor's measured heating threshold is shown in the form's description as a hint when it is
  known, never applied.

For history: off by default, opt-in (principle 11, this plan's earlier recommendation); a fixed
1 K band; a separate 24-hour mean, as Honeywell's "averaged"; the current reading alone.

### W33-D3 ✅ A wrong or missing outdoor reading

**The owner, 2026-12-18: the cut-off uses exactly the outdoor value the curve uses**, with the
plugin's existing protections — the hour's hold of the last value, then the day's mean held while
the readings stay lost, then the cold-day value; a stuck sensor replaced by the weather entity; the
outdoor repair after 15 minutes. No rules of its own: no release for a doubted sensor or the indoor
warning, no special handling of `held` or `average_24h`, no "lower of two live sources". With no
effective value at all, it does not hold (`no_reading`). In the owner's words: "the protections for
a missing sensor already exist".

For history: (earlier recommendation) act only on a live `sensor` or `weather` reading, released at
once on `held`, `average_24h` or `cold_day`, and released while a check doubts the sensor;
(critique) the lower of the sensor and the weather entity.

### W33-D4 ✅ Frost protection and a cold room

**The owner, 2026-12-18: no room guard and no room warning.** Nothing releases the cut-off for a
cold room or a frost call, and no Repairs issue is raised for a cold room. In the owner's words: "a
cold house is expected if the outdoor temperature matches the assumptions". The protection against
a dangerous setting is the threshold's lower limit, 10 °C, and the band's floor (W33-D2). The
accepted risk is in Risks.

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
hold (`no_reading`), and the form's description says so. This changed this plan's earlier rule (a
refusal, then a check at the setup flow's final save).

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

For history: (b) later.

### W33-D15 ✅ The boiler cycling at the cut-off's edges

**The owner, 2026-12-18: the band alone.** The curve's value already holds through a short sensor
dropout (the hour's hold), so a dropout starts nothing; there is no room guard to toggle. No re-arm
delay.

For history: (a) a 30-minute re-arm delay after any release, with a 0.5 K band on the room-target
side; (b) keep the last state while the source is `held`; (c) both — the owner's first answer,
replaced the same day by W33-D3's.

## Steps

Each step for one agent, in the order of "Building a step with subagents". The coder (`sb-coder`,
on Opus for W33.1–W33.6) and the test writer (`sb-test-writer`) work side by side from this plan.

- **W33.1 — `core/`, the cut-off.** New `core/outdoor_cutoff.py`, pure: `CutoffConfig` (on,
  threshold, band; none where off or unusable), `CutoffStatus`, the state (holding, status, since)
  and `follow_cutoff(previous, config, outdoor, now)` as R2. Constants with their sources:
  the threshold's bounds 10–30 and default 20 (Remeha AP073; Danfoss, Honeywell), the band's
  0.5–3 and default 1 (Honeywell, Siemens; the range provisional, K4), the return floor 9 °C
  (provisional, K4, no source).
- **W33.2 — `core/`, control.** `core/controller.py`: `ControlConfig.outdoor_cutoff`,
  `ControlState.cutoff`, the status in `ControlDecision`; `decide` follows the cut-off after the
  outdoor update; `_want_heat` takes it after the fault and before VT's call, a circuit asking
  still heating; `follow_vt` gets `stopped or holding`; claims cleared as at "Stopped" in
  `_heating_decision`; `_on_off_decision` likewise; `Reason.OUTDOOR_CUTOFF` only where VT calls;
  no `activation_delay` reason under it; the comfort correction frozen while holding. The module
  docstring's precedence and `_want_heat`'s docstring say the new rule.
- **W33.3 — `core/`, the call, the signal, the journal.** `core/boiler_call.py`:
  `CallReason.OUTDOOR_CUTOFF`, `NoHeatReason.OUTDOOR_CUTOFF`. `core/journal.py`: the kinds for
  start and end, with the value, its source and the threshold.
- **W33.4 — `core/`, the analyses.** `core/history.py`, `core/history_store.py`: a series
  `outdoor_cutoff` beside `vt_called`, read defensively like the store's other series; one place
  that says "heat asked of the boiler"; `core/stops.py`, `core/starts.py`, `core/breaks.py`,
  `core/building.py` read it.
- **W33.5 — the settings and the upgrade.** `control_config.py`: the three keys, defaults and
  bounds, parsed into `CutoffConfig` without raising, the problem kept for its repair issue;
  `config_flow.py`: `mode_schema` (the switch on by default, the temperature and the band
  revealed), `apply_mode`, the refusals (bounds, the 9 °C floor), the hint placeholder, the keys
  out of `CONTROL_ADVANCED_KEYS` and of the hand-back answers (`fixed_keys`), `MINOR_VERSION`
  35; `__init__.py`: the migration to 35 raising `outdoor_cutoff_on` where a write path is
  stored, the issue in the entry's issue list, deleted once the stored cut-off differs from its
  defaults; `const.py`: the comment over `REMOVED_CONTROL_OPTIONS`. `translations/en.json`
  (config and options `mode`: fields, descriptions with what it does and what it risks — on by
  default, no outdoor value no hold, a failed sensor on a warm day, frost calls held off, hot
  water, Auto-TPI —, the errors, the two issues) and the keys in `pl.json`.
- **W33.6a — the Home Assistant layer, control.** `control.py`: the status into the control
  status; `coordinator.py`: the series recorded (W33.4), the journal entries; `__init__.py` or
  `repairs.py`: the issue for an unusable value.
- **W33.6b — the Home Assistant layer, what the user sees.** `sensor.py`: the Control state
  attributes (`outdoor_cutoff`, `outdoor_cutoff_since`, `outdoor_cutoff_threshold`,
  `outdoor_cutoff_band`), unrecorded but the status; `binary_sensor.py`: "Outdoor cut-off" and the
  new `call_reason` state; `entity.py`; `diagnostics.py`; `llm.py`; `journal.py`;
  `translations/en.json` (reasons, attribute states, `call_reason`, the no-heat reason, the binary
  sensor, the journal texts) and the keys in `pl.json`.
- **W33.7 — the page and the VTherm Dashboard.** `frontend/src/boiler-now.ts`, `status.ts`,
  `overview.ts`, `schematic.ts`, `dashboard-widgets.ts`, `journal-view.ts`, `types.ts` as they
  need; the page's texts in `custom_components/vtherm_smart_boiler/frontend/translations/en.json`
  and `pl.json`. The bundle is rebuilt by the main session where `frontend/node_modules` is real.
- **W33.8 — tests** (`sb-test-writer`), from this plan. Existing tests that assume no cut-off (for
  example `test_summer_and_winter_come_from_vt`, and any that heat above 20 °C outdoors) switch the
  option off, saying why.
- **W33.9 — docs** (`sb-docs-writer`), English and Polish, below.
- **W33.10 — J4** (the main session writes `devenv/j4/`): the scenario below, run only when the
  owner starts a test session.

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
- **It follows the curve's value through each source:** `sensor`, `weather`, `held` (the last
  value: holds where it was above), `average_24h` (the day's mean above → holds; at or below
  threshold − band → ends) — the value and its source in the status.
- The effective value is the lower of the current reading and its mean: current 25, mean 18 → no
  hold.

Negative, at every input:

- No effective value (none yet, `cold_day`), NaN, ±inf → not holding, `no_reading`, from holding
  too.
- Option unusable (threshold or band none, NaN, out of range; threshold − band below 9) →
  `invalid`, never holds.
- The clock set back → no crash, `since` never in the future.

### Core — `tests/core/test_controller.py`

- Holding, VT calling: "off" (water path: CH off, the water as at VT's "off"; relay: relay off),
  mode `idle`, reason `outdoor_cutoff`, no `activation_delay`.
- Holding, rooms calling while VT's helper is off: reasons as today, status `holding`.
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
- A stuck sensor: the curve takes the weather entity (`curve_sensor`) and the cut-off follows that
  value; a sensor lost with no weather entity → the hour's held value, then the day's mean: the
  cut-off holds on while they are above the threshold; with neither, no hold.
- A restart: the mean restored at 21 °C → holds once the recognition period ends; at 19.5 °C (in
  the band) → not holding, heats where VT calls.

### Core — `test_boiler_call.py`, `test_journal.py`, the analyses

- `call_reason` `outdoor_cutoff` while holding and VT calls, after the fault and before
  `activation_delay`; `below_threshold` while holding, rooms calling and VT's helper off;
  `no_demand` while nothing calls.
- "Boiler gives no heat": on with `outdoor_cutoff` while VT calls and the cut-off holds;
  `vt_not_calling` as today while VT's helper is off; off while no room calls.
- The journal: one entry at the start and one at the end; none inside the band.
- A day with the cut-off holding and VT calling 8 h → no "Rooms keep calling", no stop counted as
  cycling, no start caused by those spans, the fit leaves those hours out; without the series →
  as today.
- The stored series, malformed (not a list, values of the wrong type, timestamps not numbers, out
  of order, duplicated, in the future) → the bad points left out, the analyses run as today, no
  crash.

### Home Assistant layer — the settings (`tests/integration/test_config_flow.py`, `test_control_settings.py`, `test_settings_ws.py`)

- "Control mode" shows the switch **on** at both levels for a new entry; the temperature (20 °C,
  68 °F where Home Assistant uses °F) and the band (1 K, shown as 1.8 °F) revealed; saved in °C
  and K.
- **No refusal without an outdoor source**, in the options flow and at setup (where "Control mode"
  comes before "Heating"): saved; the status then `no_reading`, nothing held.
- The threshold: 9.5 and 30.5 refused, 10 and 30 accepted; text, NaN refused.
- The band: 0.4 and 3.1 refused, 0.5 and 3 accepted; text, NaN refused; threshold 10 with band
  1.5 (returns at 8.5) refused, with band 1 accepted; threshold 11 with band 2 accepted.
- °F: 68 °F stored as 20.0 °C; a band of 1.8 °F stored as 1.0 K.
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
- Monitoring only → on (unused), no issue.
- A new entry → on, no issue.
- A key missing, or none → its default.
- Threshold 9, 31, NaN, inf, "warm", a list, `true`; band 0, 4, NaN, "one", a list; switch "yes",
  1, a list; threshold − band below 9 → the cut-off off, control runs, the repair issue, `invalid`.
- An entry at minor version 1 with `summer_threshold: 16` → stripped; the new keys at their
  defaults.
- A stray `summer_threshold: 16` at minor version 35 → never read.

### Home Assistant layer — the outdoor input, at control's level (`tests/integration/`)

With the cut-off at its defaults, VT's helper on, a room calling:

- Sensor at 25 °C (and its mean) → off, reason `outdoor_cutoff`, the binary sensor on.
- The weather entity alone at 25 °C → off.
- No outdoor sensor or weather entity picked → heats, `no_reading`.
- Sensor unavailable, unknown, stale, "abc", NaN, inf, 61 °C, the OTGW's 0.0 after a reset, with
  no weather entity, after 25 °C → the curve's held value: still off for the hour, nothing written
  that lights the burner; then the day's mean: still off while it is above the threshold; the
  outdoor repair after 15 minutes; with too little recorded (`cold_day`) → heats.
- A sensor in °F at 77 °F → 25 °C, off; with no unit where one is needed → refused as today
  (I14.2), the curve's fallbacks follow.
- A stuck sensor at 25 °C while the weather entity reads 12 °C → the curve takes the weather:
  heats. A sensor deviating warm with a colder weather entity → the curve takes the weather: the
  cut-off follows it.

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
- The status `no_reading` and `invalid`: their words.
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
  1. at the defaults, outdoor 25 °C, a room calling → no heat, the reason and the binary sensor
     shown;
  2. outdoor 18.5 °C → heat at once; back to 19.5 °C → still heat (the band);
  3. outdoor 25 °C, both outdoor signals failed for a few minutes → still no heat, the source
     `held` shown;
  4. outdoor 25 °C, VT's "Frost protection", a room at 4 °C → no heat (the owner's decision);
  5. a restart at 25 °C → no heat once the recognition period ends;
  6. threshold 10 °C with a band of 1.5 K → refused.
- **The upgrade:** Y1 and Y2 (`devenv/j4/upgrade.py`) run the migrations from beta.1 and beta.2;
  the migration to minor version 35 raises `outdoor_cutoff_on` there. Their checks of the issues
  must allow it.
- **Every scenario now runs with the cut-off on.** The simulator's outdoor temperature is 3 °C by
  default (`sim/custom_components/boiler_sim/__init__.py` l. 185), and no `set_outdoor` call in
  `devenv/j4/` was found above 18 °C; `run.py` l. 2421 takes its value from its caller, which the
  main session checks.
- **Code that answers or reads the "Control mode" form, which gains fields:** `Run.switch`
  (`run.py` l. 153-176), used by nearly every scenario; the instance setup (`setup_instance.py`
  l. 369); X1 (`device_files.py` `mode_shown` l. 222-242); the options walk (`options.py`
  `GATEWAY_ITEMS` l. 54-62, `base.py` l. 114, `run.py` l. 216); G2 (`run.py` l. 1026-1046).
- **Scenarios whose situation the change reaches:** E5 (`follow_vt`'s stop path), C2 (the outdoor
  sensor failed).

## Risks

- **The owner's accepted risk.** An outdoor sensor that fails on a warm day leaves the curve's held
  value, then the day's mean, in force while the readings stay lost (`core/curve.py`
  `update_outdoor`). Heating stays off until the sensor is fixed. The outdoor repair after 15
  minutes tells the user. There is no other automatic protection. The same holds for a sensor that
  reads warm with no check to catch it, during real frost: heating stays off, VT's frost calls
  included. In the owner's words: "a cold house is expected if the outdoor temperature matches the
  assumptions" and "the protections for a missing sensor already exist".
- **The upgrade turns it on** for every installation with control: above 20 °C outdoors heating
  stops where it ran before. The Repairs notice and the changelog say so.
- **A gateway with an OpenTherm thermostat:** `CH=0` masks the thermostat's call too.
- **A circuit run by other automation heats under the cut-off**: rooms whose valves VT holds open
  may take some of its water.
- **Auto-TPI** may learn from cycles with no heat (W33-D12).
- **A downgrade** ignores the keys: heating follows VT.

## Docs to change (W33.9, English and Polish alike)

- **Scope** (`docs/<language>/specification/scope.md`): principle 11 — the cut-off among the
  user's choices, its on-by-default exception, and the failed-sensor safeguard's limit; principle
  12's sixth exception, with its reason; §7's summer bullet (EN l. 962-964), the frost protection
  bullet and the missing-data rule; §9's strike of 2026-10-10 (lifted for this switch, FC1 still
  struck); §11's list of 2026-09-25 gets a note.
- **The user guide** (`docs/<language>/user-guide/user-guide.md`): the summer sentence (EN l. 549,
  PL l. 583); §4.5 "Frost protection" (EN l. 813, PL l. 859): above the threshold VT's frost calls
  are held off; the option in "Control mode", on by default, its band, what it risks; the failed
  sensor on a warm day; hot water per path, with the relay case and a circuit run by other
  automation; Auto-TPI; the upgrade's notice; what the page, the binary sensor and the journal
  show.
- **`technical.md`**: the order of precedence, the module, the keys and the migration, the
  entities and attributes.
- **The README pair**: the feature list.
- **`literature.md`**: EN 12098-1 §3.14, Danfoss 1x179, Honeywell §4.2.3.4, Vaillant VRC 720,
  Remeha AP073/AP074, Siemens RVL470 §8.2.2 (read online).
- **`references.md`**, where a reference code is added.
- **The changelog**, `[Unreleased]`, Changed: on by default at 20 °C, what the user must do to
  change or switch it off, the failed-sensor risk.
- **`docs/<language>/development/plan.md`**: W33's row, with a link to this plan.
- History stays as it is: `plan-0.2-i8.md`, `plan-0.2.1.md`, the review of 2026-10-04.
  `CLAUDE.md`'s "Where to continue" is the main session's.

## Out of scope

- A switch from the forecast (FC1, still struck); learning or applying the threshold by itself.
- A threshold per circuit.
- Any write to the boiler's own summer mode or to hot water; hot-water control.
- Anti-cycling, any minimum time or re-arm delay around the cut-off.
- A room guard, a room warning, any release for a doubted sensor (W33-D3, W33-D4).
- Exercising pumps and valves during a long cut-off (the boiler's own, and W9's).
- An action for automations, and the current preset in `vtherm_api`.
