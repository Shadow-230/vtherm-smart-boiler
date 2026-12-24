# Plan W32 — The water follows the emitters that call, in any layout

Status: where this item stands is on [the board](../plan.md). This text is **preliminary**: it holds
the logic with the source of each rule, and the points no source settles. See "Start here".

Plainly: a floor needs cooler water than radiators. Today, in most houses, the boiler gives the
radiators' water even when only the floor heats. The aim is that the boiler gives the water of those
who heat now, in every way radiators and floors can be connected to one boiler.

## Start here

The order of work:

1. ✅ The questions, read by a critic (2026-12-24).
2. ✅ 🔒 The owner's confirmation (2026-12-24).
3. ✅ The publications' check: 16 readers, 16 other readers who checked every finding (2026-12-24).
   The result, with the questions, is
   [the review of the publications](../reviews/2026-12-24-heating-water/README.md).
4. ✅ The logic below, written from it.
5. 🔒 The owner's answers to ["Left to the owner"](#left-to-the-owner).
6. The plan's critic, on the owner's word.
7. 🔒 The owner's approval.
8. The code, one pull request per step.

**Rules come from publications, not from our own guesses** (the owner, 2026-12-24). Each rule names
its source and what stands behind it: a measurement in houses, a calculation, or a maker's document
that shows no result. Most rules rest on makers' documents: they say how it is done, not that it is
the best way. Where the sources are silent, the plan says "no source" and the owner decides. **We
have measured and simulated nothing yet**; the simulator is step 1 of the code.

## What is built

The boiler gets the water temperature of the group that heats now, at the weather of the moment, as
the layout of the pipes allows. While only the floor heats, the water is the floor's.

What is new, by layout:

- **Control comes to layouts it refuses today:** separate circuits without a mixer (2) and a second
  circuit the boiler mixes (6).
- **The choice of water comes to layouts that always get the main curve today:** a self-acting mixer
  (4), and those not told apart today (9, 12, 13).
- **Layouts 3 and 7 work so already** where the plugin runs the mixing valve; little changes there.

**When** the boiler heats stays VT's decision, and FGD's later (principle 12).

## The aim, in the owner's words

- 2026-12-16 ([`plan-0.3.md`](plan-0.3.md), section C): while only the low-temperature emitters call,
  the boiler gives the water they need; as soon as a room of the higher group calls, the water
  rises. In every layout, with mixing valves and without.
- 2026-12-24: every layout is included; with separate circuits all the more: when only the floor
  heats, the water has the floor's temperature.
- 2026-12-24: today's thresholds for calling the boiler are not built on; they change with VTherm
  Fine-Grained Demand (FGD). A floor alone is assumed to be able to call the boiler.
- 2026-12-24: today's VT and its limits for starting the boiler are too general and do not control
  well. So nothing seen under them is a yardstick: not the number of starts, not how far the valves
  open, not how often only the floor takes heat.
- 2026-12-24: the number of calls and of valve openings depends on the logic of the VT and SmartPI
  version in use.
- 2026-12-24: the plan says how such control is carried out, above all with OpenTherm.
- 2026-12-24: every element and every layout goes through the publications.
- 2026-12-24, the owner's understanding: the room that calls and what heats it decide the water's
  temperature, so one way of choosing it serves every layout. The publications confirm it in part:
  the emitter tells which curve to take (R2), the weather the point on it, and the layout changes
  what reaches the emitters (R3).
- 2026-12-24: radiators and a floor on one circuit without a mixing valve (layouts 1 and 1b) are a
  rare case, not the usual way to build. So the usual layouts, with separate circuits, come first
  and set the rules; layouts 1 and 1b stay included, as an exception with its own limits.

## The words used

- **Emitter:** what gives heat to a room: a radiator, a floor loop, a fan convector, a towel rail.
- **Group:** the emitters that need water of about the same temperature.
- **Circuit:** pipes with their own pump, valve or mixer. A circuit may hold one group or more.
- **Call:** a room takes heat now: an open valve, a running device, a duty above zero.
- **Curve of a group:** the water its emitters need at each outdoor temperature, set by the user.
- **Excess:** how much warmer the boiler's water must be than the mixed water, so that a mixer can
  reach it.
- **The boiler's water:** the one temperature the plugin asks the boiler for.

## The layouts

| # | Layout | Water temperature that can be set |
|---|---|---|
| 1 | Radiators and a floor on one circuit, no mixing valve | the boiler's |
| 1b | As 1, the floor loop behind a return limiter (RTL) valve | the boiler's |
| 2 | Two or more circuits fed straight from the boiler, each with its own pump or zone valve | the boiler's |
| 3 | A floor behind a motor-driven mixing valve | the boiler's, and the mixed water |
| 4 | A floor behind a self-acting (fixed thermostatic) mixing valve | the boiler's |
| 5 | A circuit whose mixer or pump another controller runs | the boiler's |
| 6 | A second circuit the boiler itself mixes, its temperature set from outside | both |
| 7 | All circuits behind motor-driven mixing valves | the boiler's, and each mixed water |
| 8 | An on/off boiler, without a data link | none |
| 9 | A hydraulic separator or a buffer between the boiler and the circuits | the boiler's, not what leaves the separator |
| 10 | A floor fed from the radiators' return, in series | the boiler's |
| 11 | A floor behind a mixing valve set by hand | the boiler's |
| 12 | A floor behind a heat exchanger | the boiler's |
| 13 | A diverting valve that feeds one circuit at a time | the boiler's |
| 14 | As 6, but the second circuit's temperature cannot be set from outside | the first circuit's |

In each of them there may also be:

- other low-temperature emitters (radiators sized for cool water, fan convectors, a towel rail);
- three or more groups;
- a room fed by two circuits; a radiator and a floor loop as two thermostats in one room; one
  thermostat over both;
- emitters without a controller, or with a self-acting valve only.

Several layouts may stand in one house.

## The logic

"Part" is a part of [the review](../reviews/2026-12-24-heating-water/README.md); it has the pages
and the full names of the sources.

### R1. Who heats

A group heats while at least one of its rooms calls. A room calls as the plugin reads it today
(Facts, "The plugin today", 3).

- *Source:* the manuals of three boilers that hold a setpoint or a curve for each circuit and give
  the water of the one that calls: Lochinvar Knight XL, p. 68; ACV Prestige, pp. 9–12; Weil-McLain
  ECO Tec, pp. 4, 52, 55 ([part 12](../reviews/2026-12-24-heating-water/12-layouts-direct-and-mixed.md)).
  They show no results; Lochinvar's is a boiler for large buildings.

### R2. The water of a group

The group's water is what its own curve gives at the outdoor temperature. The user sets a curve for
each group. All curves use the one outdoor value the plugin has today.

- *Source:* measured in German houses with heat pumps: at −10 °C outdoors floors ran at 31 to 45 °C,
  mostly about 35, radiators at 39 to 56 °C (Fraunhofer ISE 2025, pp. 60–65,
  [part 05](../reviews/2026-12-24-heating-water/05-curves.md)). Makers give each circuit its own curve
  too: Buderus RC310 starts from 45 °C for a floor and 75 °C for radiators at −10 °C (pp. 19–21).

### R3. From the groups' water to the boiler's water

1. **The highest wins:** of the groups that heat now, the one that needs the warmest water sets the
   boiler's water.
2. **The excess** is added for a circuit behind a motor-driven mixer, and only for it. It is added
   once: where the boiler mixes the circuit itself, the boiler adds it.
3. **The layout** says where the temperature is held and what else must be added; the table below has
   it for each.

- *Source for 1:* makers: Siemens RVA63, p. 202; Buderus EMS plus, p. 11; Viessmann Vitotronic 200-H,
  p. 63; Lochinvar, p. 68. In the measured German houses with unlike emitters the warmest need set the
  one level in all plants but one (Fraunhofer ISE, p. 47). The other way, circuits in turns: only
  Weil-McLain, p. 53 ([part 12](../reviews/2026-12-24-heating-water/12-layouts-direct-and-mixed.md)).
- *Source for 2:* factory values: Vaillant 0 K, Buderus 5, Siemens RVS46 5, Viessmann 8, Wolf 10,
  Siemens RVA63 10 ([part 13](../reviews/2026-12-24-heating-water/13-layouts-boiler-mixed-and-others.md),
  §2). None says why. The plugin's 5 K stays (the owner, 2026-12-09).
- *A known trap:* the excess must be larger than the drop at which the boiler lights again. In one
  house 5 K stood against 10 K, and the floor had 22 instead of 26 °C for four hours (a user's
  report, [part 15](../reviews/2026-12-24-heating-water/15-other-interfaces.md), row 52). The guide
  must say so.

### R4. Limits

1. **The floor's highest water.** Where the boiler's water reaches the floor without a mixer, it never
   goes above the highest the user gives for the floor. Without that value control stays blocked, as
   today.
2. **The boiler's lowest water.** Where a floor needs cooler water than the boiler gives, it gets the
   boiler's lowest.
3. **The plugin is not the floor's protection.** A safety device that works without the control and
   without power must be there; the guide says so.

- *Source for 1:* at most 55 °C at the pipes, 45 °C in mastic asphalt (IMI Heimeier Multibox, p. 12);
  what the maker of the covering says goes first (Wavin)
  ([part 10](../reviews/2026-12-24-heating-water/10-floor-and-comfort.md), Q7.1).
- *Source for 2:* the lowest water is a setting of the maker, from 10 to 40 °C in home boilers. Asked
  for less than 30 °C, Intergas gives 30 °C, nothing, or its highest water, by its parameter P057
  (Xtreme, p. 59) ([part 09](../reviews/2026-12-24-heating-water/09-boiler-limits.md), Q6.5). So the
  plugin never asks for less than the boiler's lowest.
- *Source for 3:* the draft of EN 1264-4, 4.2.2.5.1, and makers alike (part 10, Q7.2).

### R5. From one group's water to another's

A group counts as heating for a while after its last call, so that the water does not jump with each
short call; and the water moves slowly to its new temperature.

- *Source:* that water must change more slowly than valves is said often
  ([part 04](../reviews/2026-12-24-heating-water/04-no-jumping.md)). **How long a call must last, and
  how many changes a day are too many: no source.** Until the simulator has shown better, the values
  the owner set for a mixing valve hold in every layout: 30 minutes after the last call, or two VT
  cycles of the group's slowest room; 1 K a minute (2026-12-09).
- *What to expect:* when the setpoint falls below the water in the boiler, the burner goes out, the
  pump mostly runs on, and the boiler waits before it lights again: 16.5 minutes at a target of 30 °C
  with Vaillant's factory setting
  ([part 08](../reviews/2026-12-24-heating-water/08-boiler-starts.md), Q6.2). This is no fault.

### R6. Sending it

1. **One setpoint** (every layout but 6): written and repeated as today.
2. **Two setpoints** (layout 6): the boiler's own water goes to circuit 1, the floor's to circuit 2,
   without an excess. The plugin first reads whether the boiler has a second circuit (ID 3); where it
   does not say so, control stays refused.
3. An answer of the gateway is not taken for the boiler's agreement (Facts, "OpenTherm and the
   gateway").

- *Source:* the OpenTherm specification 2.2; for a boiler that adds the excess itself: Siemens RVA63,
  p. 202, De Dietrich AD290, pp. 7, 20, Remeha c-Mix, p. 5
  ([part 14](../reviews/2026-12-24-heating-water/14-opentherm.md), Q11.4). **In what order circuit 2's
  setpoint and enable bit are sent and given back: no source** (D7).

### R7. When something fails

1. **The outdoor temperature is lost:** as today; the plugin has its own order of replacements.
2. **It is not known who calls** (a room's data are missing, or the boiler is called and no known room
   calls): **no source** (D1).
3. **The link to the boiler is lost, a restart, the hand-back:** as today. For circuit 2, D7.

- *Source for 1:* no maker read stops the heating for it: Danfoss, Viessmann and tekmar take 0 °C,
  Buderus the coldest value, Samson a fixed water of 50 °C
  ([part 11](../reviews/2026-12-24-heating-water/11-failures.md), Q9.3).

### Each layout

While only the radiators heat, layouts with separate circuits get the water of their curve. The usual
layouts come first.

| # | Only the floor heats | Both heat | Today | Source |
|---|---|---|---|---|
| 3 | the floor's water + the excess | the higher of that and the radiators' | the same, with 5 K, where the plugin runs the valve | Siemens, Viessmann, Buderus: part 12 |
| 7 | the floor's water + the excess | the highest mixed water + the excess | the same | Viessmann, Siemens: part 13 |
| 6 | circuit 2: the floor's water; the boiler adds its excess | each circuit its own; the boiler makes the higher | control refused | Siemens, De Dietrich, Remeha: parts 13, 14 |
| 2 | the floor's water | the highest, never above the floor's highest (D2) | control refused | Siemens, Buderus, Lochinvar: part 12 |
| 4 | the valve's setting + 10 to 15 K | the higher of that and the radiators' | the main curve | Multibeton, Rossweiner, Uponor: part 12 |
| 9 | as the circuits behind it ask, held at a sensor in or after the separator | the same | the main curve, held at the boiler | Viessmann, Wolf, Buderus: part 07 |
| 5 | what the other controller asks for, where it tells it; otherwise the main curve | the higher of the two | the main curve, raised to the circuit's need | Siemens, Samson: part 13 |
| 13 | the floor's water while the valve feeds the floor | the water of the circuit the valve feeds now; its own controller sets the turns | not told apart | Intergas: parts 01, 14 |
| 12 | the floor's water + the exchanger's difference, 2 to 6 K, up to 20 in ready-made sets | the higher of that and the radiators' | not told apart | Caleffi, OEG: part 13 |
| 1 | the main curve, or the floor's water (D3) | the main curve | the main curve | no source for a floor that cannot be shut: part 12 |
| 1b | the main curve, which must suit the floor | the main curve | the main curve | IMI, Climapor: part 12 |
| 8, 10, 11, 14 | nothing to choose: stays as today | the same | as today | parts 07, 12, 13 |

What the user states for it, once each: the valve's setting (4), the sensor in or after the separator
(9), the exchanger's difference (12), the entity that shows which circuit the valve feeds (13). Where
a layout's answer is missing, it stays as today.

Why four layouts have nothing to choose: an on/off boiler takes no temperature (8); a floor on the
radiators' return has water only while they do (10); behind a mixer set by hand cooler boiler water
cools the floor too (11); and what an outside setpoint does to a second circuit the boiler runs alone
differs by maker (14: a lower bound at Siemens, Buderus and Viessmann, a priority at Wolf), with
nothing known for OpenTherm.

### An example

Layout 3, made-up numbers: the floor's curve gives 33 °C, the radiators' 48 °C, the excess is 5 K.

- Only the floor heats: the boiler gives 38 °C.
- The radiators join: it gives 48 °C, and the mixer still holds the floor at 33 °C.
- The radiators stop calling: 30 minutes later the water goes back to 38 °C. The burner may stay out
  until it has cooled.

### What it does not promise

- **Fewer starts.** They come mainly from a load below the boiler's least output; whether cooler water
  alone changes them, the sources disagree
  ([part 08](../reviews/2026-12-24-heating-water/08-boiler-starts.md)).
- **A known saving.** Nobody has compared such a choice of water with a plain weather curve in a house
  with a floor and radiators ([part 01](../reviews/2026-12-24-heating-water/01-what-decides.md), Q1.6).

## Left to the owner

No source settles these. Each has a proposal; none is decided.

| # | Question | What is known | Proposal |
|---|---|---|---|
| D1 | It is not known who calls: which water? | without a room's sensor makers go on by the weather (part 11, Q9.2) | the warmest group's water, never above the floor's highest: the house stays warm, the floor safe |
| D2 | Layout 2: may the water go above the floor's highest while the floor's valve is closed? | no source allows it, nor says what proves a valve closed; makers pulse or stop the floor's pump, or ask for a mixer (parts 10, 12) | no. The price: the radiators never get more than the floor may have |
| D3 | Layout 1: may the water be the floor's while only the floor calls? | no source for a floor that cannot be shut; the water only gets cooler than today's | yes, as a choice that is off at first, after the simulator |
| D4 | How long does a call hold the water, and how many changes a day are too many? | no source | today's 30 minutes; the simulator compares other values |
| D5 | Where the floor gets the boiler's water itself (1, 2), may its water change by more than 5 K a day? | the Danish flooring trade asks for at most 5 K a day under coverings, without a measurement; tiles are not named (part 10, Q7.1) | the user states the covering; the form warns where the two curves lie further apart |
| D6 | An emitter that never calls, such as a towel rail without a thermostat | no source | it does not count; it gets the water the others get |
| D7 | Circuit 2 over OpenTherm: the order of switching on and giving back, and whether circuit 1 must be on | no source for the order; at one Siemens controller circuit 1 goes off only when circuit 2 is off or absent (part 14, Q11.5) | first the setpoint, then the enable bit; back in reverse, so that the floor never runs without a temperature |
| D8 | A room that never gets warm keeps its group heating for ever | leaving such rooms out by itself went wrong once (part 02, Q2.5) | it counts like any other; the page shows which room holds the water |
| D9 | Layout 4: which value between 10 and 15 K? | Multibeton and Rossweiner 10 to 15 K, Uponor at least 15 (part 12) | 15 K, the one value that suits all three; in mild weather this may be warmer than the radiators' curve |
| D10 | What result of the trial is good? | compare the same house by turns, at the same room temperature; no pass mark is published (part 16) | set after the simulator's results, before J4 |

## Facts

These are facts about the plugin and the devices, not proposals.

### The plugin today

Read on `qas` eeacfb13 (paths under `custom_components/vtherm_smart_boiler/`). The publications' check
was not given these values.

| Layout | Today |
|---|---|
| 1, 1b, 4 | the main curve always |
| 2, 6 | control refused |
| 3, 7 | the highest need among the circuits that call |
| 5 | the main curve, raised to the circuit's need |
| 8 | no water temperature is set |
| 9 | known only as "the water always has a path" (`core/installation.py`, `bypass`) |
| 10 to 14 | not told apart from the others |

1. A choice of water among circuits exists only beside a mixing valve the plugin runs; elsewhere the
   main curve always applies (`core/controller.py`, `_claims`, `_mixing_only`).
2. A circuit run by other automation only raises the water to its need; the main curve still applies.
3. A room calls when its valve is open at all, or VT says a device is active, or its duty is above 0
   (`core/demand.py`, `zone_wants_heat`). A valve held a few percent open calls almost without a
   break.
4. Beside a mixing valve, a circuit's claim holds 30 minutes after its last call, or two of its
   slowest room's VT cycles; the water moves by 1 K a minute; a mixed circuit gets 5 K above its
   target (the owner's decisions of 2026-12-09). They stay as they are until this plan changes them.
5. The plugin knows of a room: its temperature, its setpoint, whether it calls, and the duty or
   opening VT applied (`ZoneState`, `core/readings.py`). It knows each room's emitter, with one
   circuit too (`core/installation.py`).
6. There is one main curve, by slope and shift; a mixed circuit has its own (`core/curve.py`).
7. The lowest of the highest temperatures of the circuits fed straight caps the boiler's water. An
   unmixed floor without a highest water blocks control.
8. More than one circuit fed straight, or any the boiler mixes, blocks control
   (`control_config.py`, `_circuit_blockers`).
9. Only the first circuit is written and read back (`transport/writers.py`, `core/signals.py`).

### What an opening and a call mean

They follow from the version and the settings of VT and SmartPI, read in the releases kept in
`vendor/`:

- **A call:** VT counts a radiator as active when its valve stands above its closed position,
  however little (VT 10.4.0 and 13.0.0, `underlyings.py`, `is_device_active`). VT raises the smallest
  opening and drops the openings under a threshold by the user's settings.
- **An opening is not a share of heat.** SmartPI's valve curve, a user's option, puts 0 to 90 % of
  its demand between two openings, 7 % and 15 % by default (1.0.0; in 0.4.0 80 % of the demand up to
  15 %). With it a radiator open 15 % may give nearly all its heat; without it 15 % is 15 % of the
  demand.
- **How often a valve moves** changed too: in 1.0.0 the control near the setpoint; in 1.1.3 the
  closing above the setpoint, for valves that report idle while open; in 1.2.0 a new option, off by
  default, that moves the valve between two openings within each cycle (SmartPI's `CHANGELOG.md`).
- **The boiler's call** after VT's delay changed in 12.1.0: a drop during the wait now cancels it.

So a level of opening, or a count of openings, found under one version need not hold under the next.

### OpenTherm and the gateway

Marks: **[V]** verified in the source named, **[A]** assumed. *spec*: the OpenTherm protocol
specification 2.2; *OTGW*: the gateway's [firmware](https://otgw.tclcode.com/firmware.html) and
[stand-alone](https://otgw.tclcode.com/standalone.html) pages; *PIC*: the source of the gateway's
firmware 6.6 (`research/diy/otgw-pic/`, facts only); *HA*: `opentherm_gw` in Home Assistant 2026.11.3
with pyotgw 2.2.3.

- **Circuit 1:** the setpoint is ID 1 (`CS`), its enable bit is in ID 0 (`CH`). With `CH=0` the
  boiler has no heating request, whatever the setpoint **[V, spec §5.3.1]**.
- **Circuit 2:** the setpoint is ID 8 (`C2`), its enable bit is in ID 0 (`H2`) **[V, spec]**. ID 3
  says whether the boiler has a second circuit; the boiler's own bit "CH2 active" is in its answer
  to ID 0 **[V, spec]**.
- **Obligatory** are only IDs 0, 1, 3, 14, 17 and 25 **[V, spec §5.2]**. A boiler may answer ID 8 with
  Unknown-DataID or Data-Invalid. After three Unknown-DataID answers in a row the gateway stops
  sending the ID **[V, PIC]**; Home Assistant's library drops both answers **[V, HA]**.
- **The read-back** (`TSet`, `TsetCH2`) shows what the gateway sends, not that the boiler agrees
  **[V, `research/2026-09-24-write-paths-f1-f6.md`]**.
- **The lowest heating setpoint** is told by no message: ID 49 bounds the highest heating setpoint,
  ID 48 the hot water's, ID 57 is the highest itself **[V, spec]**.

| | Lapses in a minute | Lost at a gateway reset | Stays until told |
|---|---|---|---|
| `CS`, `C2` of 8 °C and up | yes | yes | — |
| `CS`, `C2` under 8 °C | no **[V, PIC]** | yes | yes |
| `CH=0`, `H2=0` | no | yes, back to 1 | yes, also through `CS=0` and `C2=0` |

- **A standing `C2` makes the gateway send circuit 2's enable bit, also where ID 8 itself never goes
  out** **[V, PIC]**. The boiler could then be told to run circuit 2 with no temperature from us.

| What is on the gateway | Does ID 8 go out? |
|---|---|
| OpenTherm thermostat that sends ID 8 | yes, with our value in it **[V, PIC]** |
| OpenTherm thermostat that does not | only as an added message (`AA=8`), in a free place |
| On/off thermostat, or none | no: its own list has neither ID 8 nor ID 3 **[V, OTGW, PIC]**; only as added messages (`AA=8`, `AA=3`) |
| Monitor mode | nothing is controlled |

- `AA` is kept in the gateway's permanent memory **[V, OTGW]**; the plugin writes nothing there
  (principle 11), so only the user could type it.

### By integration

| | Circuit 1 | Circuit 2: writes | Circuit 2: reads |
|---|---|---|---|
| `opentherm_gw` | services, as today | `send_transparent_command` with `C2` and `H2`; from 2026.11 numbers and switches too, disabled by default, which show a value before the gateway has sent it **[V, HA]** | "Control setpoint 2", "CH2 present", "CH2 active" **[V, HA]** |
| OTGW firmware, MQTT | `ctrlsetpt`, `chenable` | `ctrlsetpt2`, `chenable2` **[V, 1.7.5]** | `TsetCH2`, `ch2_present`, `TflowCH2`, the status bits **[V]** |
| ESPHome `opentherm` | `t_set`, the switch `ch_enable` | `t_set_ch2`, the switch `ch2_active`; sent only with the hub's own option `ch2_active` on and a setpoint above 0 **[V, `hub.cpp`]** | `ch2_present`, `ch2_active` (sensor), `t_flow_ch2` **[V]** |
| DIYLess, own firmware | one setpoint | none found **[A: closed]** | — |
| EMS-ESP | `selflowtemp`, lapses in about a minute; 0 means "heating off" **[V]** | a mixer module's set flow temperature, writable for MM10, IPM and MMPLUS **[V, 3.8.6]**; how long it holds **[A]** | the same entity |
| A writable entity the user picks | by the user's answers | a second entity, by the user's answers | what the user picks |
| The relay | no water temperature exists | — | — |

When `opentherm_gw` unloads, it sends `CS=0` and `C2=0`, not `CH=1` or `H2=1` **[V, HA]**.

## Beside the publications

These are the owner's too, asked with the rules approved: whether the feature is on or off after an
update; how it is shown on the page, in Control state and in the journal; the order of the layouts in
the releases. How a setting is stored is the code's own matter.

A read of the owner's own history, made by the owner in another session (2026-12-24), tells how long
only the floor took heat and how far the radiators' valves stood open. By the owner's word it is a
hint, never an oracle: it was recorded under a control that is itself too general, and while new
releases of VT and SmartPI came out, so its parts are not compared without the versions they ran
under. It sets no rule. No value of it goes into the plugin, its tests or its documents.

## Steps, once the rules are approved

One pull request each. The order of the layouts is a proposal: the usual ones first.

1. The simulator learns the layouts, a second setpoint and enable bit, and boilers that refuse or
   ignore them.
2. The rules in `core/`, switched off, tried in the simulator against today's control. 🔒 Results.
3. Layouts 3 and 7: what R1 to R5 change there.
4. Layout 6: on the gateways, then ESPHome and EMS-ESP.
5. Layout 2.
6. Layouts 4 and 5.
7. Layouts 9, 12 and 13.
8. Layouts 1 and 1b.
9. 🔒 J4 on the owner's word, then the owner's boiler.

Every step brings its tests, its documents in both languages and its changelog item. The tests are
positive, and negative at every input boundary, each asserted at control's level: nothing wrong
written to the boiler, a blocker or a hand-back where needed, a clear message.

## J4 impact

To be named once the rules stand. MV1 to MV8 (`devenv/j4/mixing.py`) and E7 (`options.py`) run code
this item touches. No scenario today has layout 1, 2, 4 or 6, or a second OpenTherm setpoint.

## Out of scope

- **When the boiler heats:** VT's, later FGD's. What a decision by a fixed number of devices or a
  fixed power costs is asked there, not here.
- **Holding a burn or delaying a start** (W2, W5): planned apart.
- **Driving a circuit's pump or a three-point actuator** (W14's rest).
