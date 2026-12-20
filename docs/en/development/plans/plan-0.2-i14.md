# Plan 0.2, step I14 — Corrections after the first configuration

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

**Releases (the owner, 2026-11-30).** 0.2.3-beta.2 holds what was on `dev` at a78d15f: I14.1–I14.9,
I14.14–I14.19 and the page's first part (I14.16). The curve, its numbers and the units
(I14.11–I14.13), the page's later items (I14.16) and hot water (I14.20) go into 0.2.3-beta.3; none
of them merges into `dev` before `dev` reaches `qas` for beta.2.

0.2.3-beta.3 (the owner, 2026-11-30) holds the rest: I14.11–I14.13, I14.16's later items, I14.20–I14.23,
the ignition counters' 0 (#301) and heat now's limits (#308) — `dev` at 92c22ea; J4 on `qas` before
the release, started by the owner. After that run (`qas` 478f7da, passed), the owner released it
with the values on published evidence, the run's fixes and the test pack (#317–#327, `qas`
65d4f8d), without J4 on them.

## Where this comes from

On 2026-11-29 the owner set up 0.2.3-beta.1 on their own installation for the first time, live,
and wrote 31 notes. The notes as written, what was checked in the code and the owner's answers
are in `research/2026-11-29-owner-config-notes-triage.md` (git-ignored). That installation's
details stay there: this plan is written for any installation. Control was not switched on during
the setup. N1 … N31 below are the notes' numbers.

## The owner's decisions (2026-11-29)

1. The curve's parameters, the ramp, the decision interval and the other thresholds move from
   the settings to the Boiler page. An administrator saves them there, with the settings'
   checks, as with I10's curve. Entities may come later (N12, N18).
2. The curve is set by its slope and shift, as boiler makers do. The emitter type does not
   decide its shape by itself. Whether a bend stays as a third parameter is decided after I14.10
   (N16).
3. Home Assistant's unit (°C or °F) everywhere, differences included: no K beside °C (N13).
4. The modulation cap goes for good, from 0.3 too: the boiler's power is the boiler's (N19).
5. The monitor's judgements have no settings: their values live in the code, with their
   sources. The alarm's value is what has no field; a signal it reads (the boiler's ignition
   counters) is still picked like any other. The flue-gas limits stay fields: they depend on
   the boiler (N9).
6. The setup comes in two parts: a short first part creates the entry, then a repair leads to
   the rest (N7, N10).
7. The hot-water setpoint is controlled now, not "later". This is the owner's exception to
   "nothing written to the boiler's persistent memory" (I14.18, N26).
8. The page explains the curve: a short text per parameter and a preview (N18).
9. A thermostat VT's central boiler does not count can be marked "outside the boiler on
   purpose" (N28).
10. The page shows the boiler's states over the last 24 h, one lane each (N29).

Decided by the owner in the notes themselves: the Building section goes, with its logic (N8); the
curve's room temperature goes — no Auto or Manual, no manual value, no rooms Auto skips — and the
curve has a fixed reference (N14); the fallback setpoint has no field (N17); gas use is a feature
switched on (N6); the page shows VT's central boiler thresholds (N30).

And a principle (N27): the rooms reach their setpoints and the boiler stops. Both extremes are
wrong: burning at the minimum around the clock because the rooms never get warm, and some 30
starts an hour. A few starts an hour are fine. A boiler that runs long while rooms take turns is
fine; the same rooms calling without a break is not.

These decisions change earlier ones: I12.11 (a room is only what VT's central boiler counts — the
second case of I14.8), I13.7 (the modulation cap), I6 and I8 (the building, the curve's room
temperature) and the development plan's "Later" (hot water).

## Steps (one pull request each, in this order)

Seven parts (F and G added later). Each ends with a stop where the owner decides whether the next
one starts. Every step
changes the user guide and the scope in English and Polish together.

### Part A — Safety first

#### I14.1 Underfloor heating without a mixer, asked directly ✅

Today the lists "of them: underfloor" and "of them: convectors" appear only once the circuit has
rooms (`config_flow.circuit_schema`). At a first installation with VT already running, VT has
handed no rooms over yet, so none can be marked. The block `underfloor_without_max_flow` needs a
marked room. So control can be switched on for an unmixed circuit that feeds underfloor loops,
with its highest water temperature empty: 70 °C, held back only by the boiler's own maximum.

Change: the circuit form asks, beside the circuit's type: "Does this circuit feed underfloor
loops without their own mixer? Yes / No / I don't know."
- "Yes" makes the circuit's highest water temperature required; that field stands beside the
  question (N11).
- "I don't know", or no answer, keeps control off, like any other block.
- A marked underfloor room on an unmixed circuit counts as "Yes".
- The room lists stay for what reads them: I13.8's 12-hour outdoor mean and the curve per room.

Existing entries: the question is unanswered, so control stays off (handed back where it was on),
and a repair asks it.

#### I14.2 Temperatures in °F read safely ✅

Before any unit is shown (I14.13), check every temperature the plugin reads — the signals, VT's
rooms, the weather — with Home Assistant set to °F, where sensors report °F. What is known now:
`control.py` converts a read-back to the user's unit only for a message. Whether a value is read
as °C whatever its unit was not checked.

Change: `core/` keeps °C. Each read converts from the entity's own unit, and each write to a
number entity converts to it. What an entity without a unit means is decided in the step. The
tests also run with Home Assistant set to °F. If a read is found unsafe, this step fixes it.

Built: every read and write already took the entity's own unit (an acceptance test ran in °F).
The gap was an entity stating no unit, always taken as °C. Now it is °C only where Home Assistant
runs in °C; in °F it reads as unknown, and the signals form refuses it until it has a unit.

#### I14.3 The modulation cap goes ✅

I13.7's option, its writes, its entity and its texts are removed. The scope and the 0.3 row of
the development plan lose it. An entry that had the cap on releases it once, at its first start
after the upgrade, as at a hand-back: the gateway's `MM=` released, or the picked number entity
set to its maximum. The release is confirmed by read-back. If it is not confirmed, a repair says
so. After that nothing of the cap is kept.

**Stop A.**

### Part B — The setup and its texts

#### I14.4 The setup in two parts (N7, N10, N25) ✅

- The first part asks the boiler interface, its signals and the boiler. "Create" makes the entry
  with control off.
- A repair, "Finish the configuration", then opens the options at the missing sections. The
  circuits come once VT has handed its rooms over.
- Fact to check: Home Assistant keeps a setup's progress in memory only (assumed). A shorter
  first part loses less at a restart.
- VT's reload, at a first installation with VT running (`reload_hint_due`):
  - the message comes right after "Create";
  - the repair `vt_reload_once` comes at once, not after `RELOAD_GRACE_S`;
  - the page's Rooms tile says that VT needs a reload (N23).

Built: "Create" once the interface, the signals and the boiler are confirmed, beside
"Configuration incomplete", which goes on to the rest; the sections left are kept in the options
(`setup_left`) until confirmed there, with the repair `setup_unfinished` and the options' menu
naming them. The reload: the dialog after "Create" (`reload_vt`), the repair after a minute where
the plugin registered while Home Assistant ran, and the page's installation view says so
(`vt_reload_needed`); the Rooms tile's text comes with the page's next change. Home Assistant
keeps a setup's progress in memory only (its flow manager), so a restart ends it — what the
shorter first part answers.

#### I14.5 The boiler interface (N1–N3) ✅

- **The OTGW topic and node:** what they are, where the gateway's web page shows them, and an
  example of a full topic. Where Home Assistant gives a picked MQTT entity's topic, they are
  filled in from it (to check). Otherwise they are typed in.
- **The restart indicator:** what it is for and which firmware values fit, its restart count or
  its uptime. The names are checked in the firmware's sources (`research/diy/`).
- **The gateway's connection and what is wired to its thermostat terminals** are asked in one
  form. "Stand-alone" answers the terminals question.

Built: the texts say where the gateway's web page shows the top topic and the node, with an
example topic; the restart indicator names the firmware's reboot count. The terminals are asked
beside the topology at once, only with a thermostat ("nothing" is no longer offered); stand-alone
stores nothing on the terminals, and stand-alone with a thermostat named is refused. Nothing is
filled in from an MQTT entity: Home Assistant keeps an entity's topics only in its MQTT
integration's internal debug data, no public interface
(`research/2026-11-29-i14-dhw-and-otgw-facts.md`).

#### I14.6 The boiler's signals (N4, N5, N20, N21, N9) ✅

- **Suggestions for the firmware over MQTT:** from the topic and node already known, the
  entities whose topic matches, as for `opentherm_gw`.
- **Only fields that can work** after the earlier answers:
  - no wired-thermostat fields without a wired thermostat;
  - the electric power only for a relay;
  - descriptions that name only the chosen connection;
  - "pump running" says that it depends on the boiler (to check: OpenTherm has no standard pump
    bit).
- **The outdoor sensor:** "pick the raw sensor; the forecast goes in the weather entity". A
  warning comes when the sensor follows the weather entity's temperature exactly for a long
  time: a template that falls back to the forecast hides the sensor's failure.
- **"One entity can feed only one signal"** names both fields.
- **The boiler's counters (optional, advanced level):** failed ignitions and flame losses
  (OpenTherm IDs 113 and 114). They are suggested where the gateway names them; I14.14 reads
  them.

Built: the OTGW firmware's entities suggested from the MQTT integration's debug data (guarded: any
other shape suggests nothing), by the firmware's own labels; the wired thermostat's fields hidden
where the terminals hold nothing, the electric power shown for a relay only; the connection's own
details moved from the fields' descriptions into its hint; the outdoor check's new finding
"follows the weather"; the duplicate's text names the other field. The ignition counters come
with I14.14, which reads them: nothing is kept that nothing uses.

#### I14.7 Gas use as a feature (N6) ✅

One switch, "Gas use estimates", off for a new entry. Off: no gas questions. On: the gas rates and
the gas meter in one place. An existing entry with gas rates or a meter keeps it on.

#### I14.8 Thermostats VT's central boiler does not count (N28, decision 9) ✅

Today a room is a thermostat whose `entry_infos` say VT's central boiler counts it
(`vtherm_link.rooms`). Each other thermostat raises `vt_thermostats_not_counted`, with one
advice: tick it in VT. In two cases that advice breaks the heat call.

- **A parent thermostat.** This is an over_climate thermostat whose climates include thermostats
  VT hands over. A room with two kinds of devices has one VT thermostat per kind and a parent with
  one setpoint above them. VT's central boiler counts the children; counting the parent too would
  count the room twice.
  - It is recognised from `entry_infos` alone: `thermostat_type` is `thermostat_over_climate`,
    and `underlying_entity_ids` holds a thermostat VT hands over (VT 10.6.5 `const.py`,
    `thermostat_climate.py`). This works with one child or several.
  - No warning for it. The room is shown and named by the parent; its calling, circuits and
    emitters come from the children.
- **A zone outside the boiler on purpose,** e.g. a radiator left open as the circuit's bypass.
  - VT's data cannot tell it from a forgotten tick. So the repair offers, per thermostat:
    "I will tick it in VT" or "Outside the boiler on purpose". The choice is kept and can be
    undone in the options.
  - Such a zone belongs to its circuit and gets heat, but never asks for it. This changes I12.11.
    The step settles what each part does with it: "gives no heat", the boiler's verdict and
    degree-days, and the low-flow warning (as a bypass).
- **The repair's text** names both cases, and advises a change in VT only where neither applies.

Built: a parent is an over_climate whose climates include a VT thermostat — one VT handed over,
or one Home Assistant's registry lists as VT's climate (so a child not handed over yet does not
make its parent look like a forgotten tick); the room is named by the parent. The repair is
fixable: its form marks the zones picked as outside the boiler on their circuit (`outside_boiler`,
undone in the circuit's form). Such a zone is no room: "gives no heat", the comfort correction, the
verdict and degree-days do not count it; the low-flow warning counts its valve as a path for the
water. The Boiler page still names rooms by their thermostats (a later page change).

#### I14.9 Texts (N15) ✅

No description names SmartPI or another plugin. The design flow's description is the first to
change; every language is checked.

**Stop B.**

### Part C — The curve and the settings on the page

#### I14.10 How boiler makers define a heating curve (research) 🔒 ✅

Read over the network the boiler makers' manuals and other weather compensators: slope, parallel
shift or foot point, the room-temperature reference, straight or bent. The result goes in
`research/`. Stop: the owner decides whether a bend stays as a third parameter (decision 2), and
the fixed reference.

Done: `research/2026-11-29-i14-curves-and-thresholds.md`. The owner's answer (2026-11-30): a fixed,
mild bend inside the code, no field — the emitters do not decide it; the reference a fixed 20 °C.

#### I14.11 The curve by slope and shift (N8, N14, N16, N17) ✅

- **The curve** is set by its slope and shift, plus its bend if kept, from a fixed
  room-temperature reference (from I14.10). The curve's room temperature, Auto or Manual, its
  manual value and the rooms Auto skips all go.
- **The Building section goes,** with what read it: the curve's design point, the base of the
  degree-days and the verdict of the boiler against the house. Each goes over to measurement
  only, or goes where nothing measures it. The step decides which and lists it in the pull
  request.
- **The fallback setpoint has no field.** With no outdoor temperature, the code uses a value
  decided in the step: the curve at 0 °C outdoors, other controllers' practice (I13.9), or the
  weather entity's temperature. It is never above the circuit's maximum.
- **Existing entries** are migrated so that the water they get stays the same at the migration:
  the new parameters are fitted to the old curve, and the pull request shows the difference. No
  jump in the water temperature after an upgrade.

The owner's answers (2026-11-30): the bend is 1.2, between underfloor (1.1) and radiators (1.3).
With no outdoor temperature — neither the sensor nor the weather entity's — the curve takes the
mean of the plugin's recorded outdoor readings over the 24 h that end at the last good one, held
while the reading stays missing, and a repair issue says so until a reading returns; with under
6 h of readings in that window, the curve's value at −15 °C. Never above the circuit's maximum.

Built: `core/curve.curve_of` (water = 20 °C + shift + slope × the degrees below 20 °C, bent by
`CURVE_BEND` 1.2, the slope its mean down to −15 °C; slope 0.2–4.0 with no default, shift −15 to
+15 K, default 0). The building section went item by item: its design point is no longer asked,
the degree-days base is the measured or default heating threshold, the verdict judges the house
once its values are measured, the design load and `loss_from_design_load` went, and the building
sensors lost their "entered" and "mismatch" attributes. Without an outdoor reading: the last value
held 3 h (decision 9, kept), then `core.curve.day_mean`, then the cold-day value; the repair issue
`outdoor_lost_<entry>` after 15 min, its text following the source; `outdoor_source` sensor,
weather, held, average_24h or cold_day. Migration, options minor 28: the slope and shift fitted to
the old curve over its heating range — the largest difference 0.83 K for a straight curve, 0.38 K
underfloor, 0.51 K radiators, 0.70 K convectors. J4: C6 checks the hold, the issue, the stand-in
and both going; Q3 (the Auto room temperature) removed.

#### I14.12 The settings' numbers on the Boiler page (decisions 1 and 8; N12, N18) ✅

The curve's parameters, the ramp, the decision interval and the other thresholds leave the
settings and are changed on the page. An administrator saves them, with the settings' checks, as
with I10's curve. Each parameter has a short text and a preview of the curve before and after the
change. The shift says what it moves and where.

**VT's thresholds (N30; the owner, 2026-11-29/30).** The plugin does not read them for its own
logic. Two optional entity fields in the settings — VT's device threshold and power threshold —
suggested from Home Assistant's entity registry (platform `versatile_thermostat`, unique IDs
`boiler_activation_threshold` and `boiler_power_activation_threshold`, the same in VT 10.4.0 to
10.6.5), confirmed by the user. A "VT thresholds" tile on the page shows them and lets an
administrator change them through Home Assistant's own `number.set_value`, as a dashboard card
would.

Built: moved to the page — the slope and shift, and at the advanced level the ramp and the decision
interval; kept in the settings — every limit that guards the equipment, the freshness limits, the
boiler's figures and the comfort correction's limit (a cap paired with its switch). The settings'
item "Heating curve" became "Lowest water and comfort correction". `curve/save` opens the options
flow with the page's start data on a form `page` no menu offers, fills in the stored values with
the changes and runs "Save and finish" — the settings' own checks; a value the form does not offer
is refused (`not_available`). The curve has a default (the owner, 2026-11-30: "the curve must have
a default", "slope 1.2 is ok"): `core/curve.default_slope` — 1.2, or 0.5 where every room the curve
serves is underfloor — and a shift of 0, stored once by `config.with_default_curve` at "Create" and
"Save and finish", and by the migration to options minor 29 for entries with no curve entered;
`curve_not_entered` went. VT's thresholds:
`vt_device_threshold_entity`, `vt_power_threshold_entity` in "Control behaviour", limited to VT's
`number` entities, suggested from the registry; the tile spans a row, the view sends
`vt_thresholds: null` without control.

#### I14.13 Home Assistant's units (decision 3, N13) ✅

Every temperature and temperature difference is shown, asked and published in Home Assistant's
unit: in the forms, on the page, in the entities and in the messages. No K anywhere. Inside, °C
(I14.2). Bounds and steps are converted and rounded to sensible steps (decided in the step). The
tests also run in °F.

Built: 13 number fields in 7 forms (10 temperatures; the shift, the comfort limit and the ramp
differences), 18 text placeholders (`config.TEXT_VALUES`), 9 issues, the page. A difference is
converted by scale only (1 K = 1.8 °F); the units per kelvin follow Home Assistant's (°C·d or
°F·d, kW/°C or kW/°F, m³/°C·d); attributes with a temperature or a difference are in Home
Assistant's unit, as its climate and weather entities do (PB-82 replaced); diagnostics stay in °C
with a `units` label. In °F, whole degrees where °C steps by 0.5 or 1, tenths where by tenths,
bounds rounded inward; a value submitted as shown keeps its stored value exactly. No migration.
The hot-water setpoint keeps its entity's own unit. Tests: `tests/integration/test_fahrenheit.py`,
the acceptance test in °F, vitest `units.test.ts`, four °F screenshots.

**Stop C.**

### Part D — The monitor and the page

#### I14.14 The monitor's judgements without settings (decision 5, N9) ✅

- **No fields for** the condensing return threshold, the short burn, the days of data before a
  verdict, frequent starts, unstable ignition and the verdict window.
  - The condensing return threshold is computed, e.g. from the fuel (to check). Whether it means
    anything on an underfloor circuit is decided in the step.
  - The verdict window gets a default; its field goes (N9.8).
- **Frequent starts:** today an alarm above 12 starts in one hour, and a warning above 6 an hour
  for 3 hours (`core/alarms.py`). The values come from the literature, with their sources. Where
  the literature supports it, they come from the boiler's minimum power against the load.
- **Unstable ignition:** judged by the boiler's counters (I14.6) where they are picked; otherwise
  by burns under a minute, as today. To check: whether short hot-water burns of a combi boiler
  raise it falsely.
- **The flue-gas limits** stay fields.
- **Existing entries:** the stored values go at the migration.

Built: no field for the short burn, the days of data (7, then the latest 28 as the verdict's
window), frequent starts and unstable ignition; the monitor's item only at the advanced level with a
flue-gas sensor, asking the flue-gas limits. The condensing return: 55 °C for gas or a fuel not said
(the value always used; 55.6 °C is with no excess air), 47 °C for oil; an electric boiler is not
condensing; the boiler's mixed return is judged, so underfloor changes nothing. The counters (IDs
113, 114) judge more than 2 rises a day (K4), a reset counting nothing; suggested over the firmware's
MQTT only (`opentherm_gw` has no entities for them). A combi's short hot-water burns no longer count
as unstable ignition. Frequent starts keep the convention values: no formula from the boiler's
minimum power was found. Minor version 27 drops the stored values.

#### I14.15 The boiler stops once the rooms are warm (N27, N30) ✅

- **The principle** is written into the scope (§3).
- **Review** what assumes long burns: G11's long burn without warming, the short-burn threshold,
  0.3's duty cycling and FC2. The pull request lists what changes.
- **A figure:** the time since the boiler last stopped.
- **A warning** when the same rooms stay below their setpoints, or fully open, for hours while
  the boiler burns. Rooms taking turns do not count. "Calling" here means below the setpoint or
  at full demand, not a valve open: a room a PI controller holds at its setpoint still opens part
  of the time.
- **VT's counting:** read how VT's central boiler counts active devices against its thresholds
  (`feature_central_boiler_manager.py`). Assumed: with many rooms cycling, one is nearly always
  active, so the boiler rarely stops. If that holds, add a figure: the share of time at least one
  room calls.
- **VT's thresholds on the page (N30):** the number of active devices and the power that start
  the boiler, beside the current count, read only through `vtherm_api`. If the API lacks them,
  VT's author is asked (the I12 rule). That request is published only with the owner's consent.

Built: `core/stops.py` looks only, never decides (principle 12): a stop is the flame off for the
burner's cycling gap or more; a room "calling" is heating and 0.2 K or more below its setpoint, or
fully open; named after 6 hours with the boiler never stopping (provisional, K4); the share of the
last day some room was active as VT shows it (its action), and VT calling where its helper is kept.
VT's own thresholds and count are not in `vtherm_api` (0.13.1 checked on 2026-11-30). The owner
chose a tile that changes VT's own threshold entities instead (I14.12); the drafted request to VT's
author was deleted, never published.

#### I14.16 The page (N22, N23, N24, N29, N31, decision 10) ✅

- **The schematic:**
  - A circuit with both radiators and underfloor rooms is drawn with both, a radiator and a floor
    side by side on the same circuit. Today `emitterOf` (`frontend/src/schematic.ts`) draws only
    a floor once one room has underfloor heating (N31).
  - The circuit's emitters are animated while it takes water, as the pipes are. The step checks
    whether N22's still radiator comes from the same cause.
- **The Rooms tile** says that VT needs a reload while it has handed no rooms over (with I14.4).
- **The curve chart:** its axis and its limit lines come from the real limits — the lowest water,
  and the lower of the circuit's and the boiler's maximum — not 20–90 °C.
- **The last 24 h card:** the boiler's states, one lane each, under the temperatures: heat demand
  (VT's), flame, central heating and hot water. They share the card's time axis and scrubber.
  Only picked signals are shown.

Added by the owner (2026-11-30), for 0.2.3-beta.3:
- **The tank:** its coil red where the boiler's water enters, through purple, to blue where it
  leaves, as the underfloor loop is drawn; the domestic hot- and cold-water pipes joined to the
  tank, labelled, and kept apart from the heating pipes.
- **A burner-modulation card** on the page and in the card picker: the current modulation (the
  burner off shown as off, not 0 %), the day's highest and the mean while burning, and the last
  24 h — the line broken while the flame is off; no limit line (the cap is gone).
- **A mixed circuit split** (the owner, 2026-11-30: "too blended together"): a tee after the pump
  or valve, a branch to the radiator and one to the floor loop at least 32 units apart, each
  returning to a shared return, each named under it; smaller with 4–5 circuits.

Built (2026-11-30): the coil reuses the floor loop's gradient; the domestic pipes 4 wide without
flow dashes, joined to the tank's right wall, never touching a heating pipe, valve, pump or
emitter for 1–5 circuits (a test); the labels `tank_hot_water`, `tank_cold_water` (the combi keeps
its short words). The modulation card in `frontend/src/modulation-card.ts`, from the history the
overview already reads; the mean shown only with a flame signal. The last 24 h kept current from
the browser's states (`advanceHistory`), the recorder read once when the page or a card opens —
the owner's concern for Home Assistant's load.

**Stop D.**

### Part E — The hot-water setpoint

#### I14.17 Facts (research) ✅

How each path writes a hot-water setpoint and reads it back:
- the OTGW's `SW=` (ID 56), kept in the gateway's EEPROM
  (`research/2026-09-26-wall-thermostat-vt-design.md`), and the firmware's MQTT command for it;
- `opentherm_gw`'s service;
- EMS-ESP and ESPHome.

Also: the boiler's hot-water bounds (ID 48), and whether boilers keep ID 56 in their own memory.
The result goes in `research/`.

#### I14.18 The hot-water setpoint (decision 7, N26) ✅

The owner's exception to "nothing written to the boiler's persistent memory":
- **An entity** for the hot-water setpoint; whether a `water_heater` or a `number` is decided in
  the step.
- **Written only on a change** by a person or an automation. Never repeated, never from a loop.
  At most a few writes a day (provisional, K4); a write over that is refused, with a message.
- **Bounds:** within the boiler's own bounds (ID 48 where read), and read back.
- **What stays as it is:** the DHW-enable bit (`HW=`) is still never sent. No schedule and no
  fast charging; those stay "Later".
- **Documents:** the scope's principle and this exception are written down, in English and
  Polish.

Built: a `number` entity (one value, no mode, easy to automate), under the options' item "Hot
water" at the advanced level, off by default; 10 writes in 24 hours, counted through restarts, a
failed write counted too; within ID 48's bounds where their sensors are picked, else the entity's
own range, else 35–65 °C; the read-back (ID 56) shown as not confirmed after 2 minutes. The facts:
`research/2026-11-29-i14-dhw-and-otgw-facts.md`.

Released off by default in 0.2.3-beta.2; replaced by I14.20 in 0.2.3-beta.3 (the owner,
2026-11-30).

**Stop E.**

### Part F — The plugin's memory

#### I14.19 The plugin's memory (N32) ✅

The owner's note 32 (2026-11-29, from the owner's Home Assistant): with the plugin, Core used
21.5 % of the machine's memory instead of 9.4–9.6 %. Checked
(`research/2026-11-29-memory-check.md`): at a start the plugin read 8 days of every watched
entity from the recorder at once, every change as a full state with its attributes — about
800 MB at once for 12 signals reporting every 10 s — and then up to a year back, a week at a
time, again after any change of settings; the live history kept every change, the 0.01 °C
jitter most of it. The owner's decision (2026-11-29), before 0.2.3-beta.2:
1. the recorder read one entity at a time, without attributes (a signal's unit its entity's now;
   the weather's with its attributes, its temperature being one);
2. the history thinned: a number kept only past its band — temperature 0.1 K, pressure 0.02 bar,
   percentages 1 point, power 10 W; flags and the gas meter whole;
3. read again only days with no summary; a settings change summarises again only the verdict's
   reach (28 days), not a year;
4. the history's size in the diagnostics, and tests that pin the thinning.

Built as above (`core/series.append_beyond`, `core/signals.HISTORY_BAND`,
`coordinator._read_recorder`, `core/daily.days_to_summarise`, `core/history.history_size`).

**Stop F:** the test report. The owner decides on 0.2.3-beta.2. Reached 2026-11-30: the owner
released what `dev` held (see "Releases"); the test report's header names the code and its tests.

### Part G — Hot water from the boiler's own entities

#### I14.20 Hot water as the boiler does it (the owner, 2026-11-30) ✅

The owner: the plugin creates nothing for hot water — any OpenTherm integration already exposes
its entities; what matters is how the boiler itself behaves. The boiler charges its tank by its
own setpoint and hysteresis; the plugin shows that, and changes the setpoint only through the
user's own entity.
- **Gone:** I14.18's entity and every write of the plugin's for hot water. The scope's exception
  for hot water goes with it.
- **Signals,** picked like the boiler's others, all optional, suggested over the OTGW firmware's
  MQTT: the hot-water temperature (ID 26), the setpoint the boiler confirmed (ID 56), a writable
  setpoint control, "hot water enabled" (the master's bit), a hot-water enable control, a
  hysteresis entity, and a "heat now" script or button of the user's.
- **A "Hot water" tile** on the page: the temperature, the setpoint and its band; whether the
  boiler charges now; the last charge (start, length, temperature at its start and end); today's
  charges and the time central heating stood for them; the setpoint changed through the user's
  control (administrators only), "waiting for the boiler" until ID 56 matches, "not confirmed"
  after 2 minutes; hot water switched off shown plainly, without an alarm; the user's "heat now"
  run from a button. Without a hysteresis entity, the start difference observed over the last
  charges, shown as approximate.
- **The 24 h card:** the hot-water temperature and its setpoint beside the hot-water lane.

Built: `number.py`, `hot_water.py` and I14.18's `core/hot_water.py` gone, with the "Hot water" item
— no migration (no release but 0.2.3-beta.2 had it, off by default; a leftover section is
ignored, a leftover entity is deleted by hand). Signals, only where the boiler heats hot water:
`dhw_temperature`, `dhw_setpoint`, `dhw_setpoint_control` (number, input number, water heater or
climate — the owner, 2026-11-30 — never VT's: `dhw_control_of_vt`), `dhw_enabled`; at the advanced
level `dhw_enable_control`, `dhw_heat_now`, `dhw_hysteresis` (one field, the switch-on difference;
EMS-ESP's `hyston` is signed). Suggestions: `opentherm_gw`'s `dhw_temp`, `dhw_setpoint`,
`master_dhw_enabled`; the OTGW firmware's `Tdhw`, `TdhwSet`, `dhw_enable`, and its "DHW Control"
climate where nothing else writable reads `TdhwSet`. The observed start difference: the median of
the last 10 charges whose start was seen, from 3, between 0 and 30 K. A command `hot_water` gives
the page the charges. The tile's actions are Home Assistant's own, administrators only, never in
a replay. Facts: `research/2026-11-30-i14-20-dhw-facts.md`.

**Stop G.** The owner decides on 0.2.3-beta.3.

### Part H — After the owner's notes of 2026-11-30, for 0.2.3-beta.3

#### I14.21 A built-in "heat now" (the owner, 2026-11-30) ✅

OpenTherm has no "charge now". Where the user picked a writable setpoint control and the boiler
has a tank: raise the setpoint by the switch-on difference (the entity's, else the observed one,
else a cautious step) plus 1 K, within the entity's bounds; wait for the charge to start, at most
3 minutes; put the setpoint back. The value put back is kept through a restart, and a run cut
short puts it back at the next start. A few runs a day at most: a gateway stores the setpoint in
its EEPROM at each write. Never while hot water is off, a charge runs, the tank is at its setpoint
or the link is lost. The tile's button runs it; the user's own script stays an option.

Built: `core/heat_now.py` (the offer's reasons in order, the raise, the timing), `heat_now.py`.
The raise is the confirmed setpoint + the switch-on difference (the entity's, else the observed
one, else 5 K — EMS-ESP's default `hyston`) + 1 K, rounded up to the entity's step, never past its
maximum; refused where it would not start the boiler (`no_room`) or where the entity and the
confirmed setpoint differ by more than 0.5 K (`not_confirmed`). The wait: `dhw_active`, at most
180 s, then 15 s, then the original back; each write checked against ID 56 (0.5 K, 2 min). 5 runs
in 24 h, counted through restarts, before the raise. The record — entity, original, raise —
saved in its own store before the raise (a failed save refuses the run); at the next start the
original goes back only where the entity or ID 56 still shows the raise; a shutdown job (one
write, 5 s) and the unload put it back; a failed or unconfirmed return is tried again every
minute, a repair issue `heat_now_not_returned` after 5 minutes. The admin action
`vtherm_smart_boiler.heat_hot_water_now`; the page's commands `heat_now`, `heat_now/start`.

Limits (the owner, 2026-11-30: "the limit must be there, and with a delay"; "at most 3 tries and
it stops"; "no stepping, one timeout"; "3 min"): the return is tried at most 3 times in all
(`RETURN_TRIES`), the run's own, a start's and a stop's alike, the count stored before each write
so a restart gives none back, 3 minutes apart (`RETURN_DELAY_S`, longer than the 2-minute
confirmation); after the third, nothing is written, no new run is offered (`not_back`) and the
repair issue names the value, gone once the value is seen back. 30 minutes from the end of a run
to the next (`COOLDOWN_S`, through restarts, refusal `cooldown` with "possible again at HH:MM").

#### I14.22 The Boiler page's sidebar settings (the owner, 2026-11-30) ✅

Home Assistant's Dashboards page lists only its own built-in panels (the frontend's
`PANEL_DASHBOARDS`) and the dashboards users made, so no integration's page can appear there.
Its panel overrides (`frontend/update_panel`, Home Assistant 2026.10.4 and later) work for any
panel: the page's title, icon, "administrators only" and "show in the sidebar" are set in the
plugin's settings through them, as for Home Assistant's own panels.

Built: an options item "Boiler page in the sidebar" with show in the sidebar (mirroring the
device's switch, switched at "Save and finish"), the title (empty: "Boiler" in Home Assistant's
language), the icon (default `mdi:water-boiler`) and administrators only (off), stored in
`options["sidebar"]` only where they differ from the defaults — no migration. Applied through
`panel_custom.async_register_panel`'s own `sidebar_title`, `sidebar_icon` and `require_admin`
(the same in Home Assistant 2026.10.4 and 2026.11.3), not the override store; a save of only
these settings or the level reloads nothing (`NOT_RELOADED`), the page registered again in place.
"Off" still removes the page. Overrides set through `frontend/update_panel` win per key, as Home
Assistant stores them; the user guide says so.

#### I14.23 The start-up's reading of the recorder (the owner, 2026-11-30) ✅

From `research/2026-11-30-startup-history-load.md`, the owner's "yes to all four": the week where
the recorder's data ends is not read again, nor the circuits' entities; the plugin's own store of
the 8-day history, a pure cache saved every 30–60 minutes, so that a start or a reload reads only
the gap; a gentler read of what is left, after Home Assistant has started, the newest day first,
in pieces, control never waiting; the 8-day window kept.

Built: the entry's store keeps how far back the recorder reaches (`reach`), so the edge week is
not asked again under the same settings; the circuits' flow and need entities are no longer read
from the recorder. The copy: store `vtherm_smart_boiler.<entry>.history` (`core/history_store.py`),
a cut and a fingerprint (the plugin's version, the units, each series' source, kind, band,
gateway); at a start the copy, then the recorder from its cut, live states replayed — the same as
one continuous read, sample for sample (`test_recorder.py`). Discarded on any doubt: format,
version (every upgrade reads once in full), mapping, units, a cut outside the window, the
recorder's purge past the cut, a series that does not parse. Written once the history is whole,
every 60 minutes, at an unload and at Home Assistant's stop (cut off at 5 s beside control's
hand-back and heat now's return), not above 400,000 samples; deleted with the entry. The full read,
where the copy is not used, starts after Home Assistant has started: the newest 24 h first, then
one entity-day at a time with 0.25 s pauses; the trends unknown until it is done. One log line per
start, and `history_start` in the diagnostics.

**Stop H.** The owner decides on 0.2.3-beta.3. Reached 2026-11-30: the owner sends it to `qas` for a
J4 run before the release; after the run, the owner releases it with #317–#327.
