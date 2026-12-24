# Plan W32 — The water follows the emitters that call, in any layout

Status: where this item stands is on [the board](../plan.md). This text is **preliminary**: it holds
the aim, the layouts, the facts and the **questions**. It defines no rule. See "Start here".

Plainly: a floor needs cooler water than radiators. Today, in most houses, the boiler gives the
radiators' water even when only the floor heats. The aim is that the boiler gives the water of those
who heat now, in every way radiators and floors can be connected to one boiler.

## Start here

**Rules come from publications, not from our own guesses** (the owner, 2026-12-24). So this text asks
and does not answer. A first draft of the same day had rules and numbers of our own; they are
withdrawn, and nobody is to start from them.

The order of work:

1. This text: the aim, the layouts, the facts, the questions.
2. 🔒 The owner's confirmation.
3. The publications' check answers every question. Its task holds the questions only: no value of
   ours, no option we like, no value the plugin uses today.
4. The rules are written into this plan, each with its source. Where nothing is published, the plan
   says "no source" and the owner is asked; no number of our own is put in its place.
5. The plan's critic.
6. 🔒 The owner's approval.
7. The code, one pull request per step.

Neither the check nor the critic starts before the owner's word in 2.

**How an answer is given:** what the source says, in its own numbers; for which building, emitters
and boiler; how it was found (measured in houses, in a laboratory, simulated, or only stated); its
exact place. Scientific publications come first; standards, then makers' manuals and protocol
documents, are marked apart. Sources that disagree are both shown. "Nothing found" is an answer. A
source that contradicts an earlier decision of the owner is reported to the owner, never applied.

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

This item asks only **how warm the water is**. Whether the house needs heat stays VT's decision, and
FGD's later (principle 12).

## The layouts

| # | Layout | Today |
|---|---|---|
| 1 | Radiators and a floor on one circuit, no mixing valve | the main curve always |
| 1b | As 1, the floor loop behind a return limiter (RTL) valve | as 1 |
| 2 | Two or more circuits fed straight from the boiler, own pumps or zone valves | control refused |
| 3 | A floor behind a mixing valve the plugin runs (I28) | the highest need among the circuits that call |
| 4 | A floor behind a fixed thermostatic valve | the main curve always |
| 5 | A circuit run by other automation (a mixer, a pump) | the main curve, raised to its need |
| 6 | A circuit the boiler mixes: OpenTherm CH2, EMS-ESP HC2 to HC4 | control refused |
| 7 | All circuits behind mixing valves | as 3 |
| 8 | The relay (on/off boiler) | no water temperature is set |

Within a layout there may also be: other low-temperature emitters (radiators sized for cool water,
fan convectors, a towel rail); a room fed by two circuits; a radiator and a floor loop as two
thermostats in one room; one thermostat over both.

## The questions

### Q1. Constant jumping: how is the curve protected from it?

1. How do published controllers keep a supply temperature from jumping back and forth when the
   circuits or rooms that ask for it change?
2. Which means do they use — a difference between "on" and "off", a time the request is held, a limit
   on the rate of change, a filter, a step up and down by the number of requests, a longest number
   of changes a day —, with which values, and what decides the value?
3. How fast may the water rise, and how fast may it fall? Is there a reason for the two to differ?
4. Cooler water makes room valves open wider, which can call the warmer water back. Is this loop
   described, how is it recognised, and how is it damped?
5. How is it judged that a supply temperature is steady enough?
6. Room valves may open for minutes only, and by turns. How is a group's lasting need told from one
   valve's passing one?

### Q2. Need: when does a room or a circuit need warmer water?

1. By which signs do published controllers tell that the water is too cool for a room or circuit:
   the valve's opening, the duty cycle, the room's shortfall, the return temperature, the heat
   delivered? With which levels, over what time?
2. Does "the valve is open" mean "warmer water is needed"? What do room controllers' valves do at a
   steady room temperature?
3. How much of its heat does a radiator give at a small valve opening, and a floor loop?
4. How far, and for how long, may a room be below its setpoint before comfort suffers?
5. How are a raised setpoint, an open window and a warm-up after a setback told apart from a lasting
   need?
6. While the radiators' valves are only a little open, or open by turns, which share of the heat do
   they still take, and what becomes of their rooms when the water is cooler?
7. Which signs of need do not depend on the room controller's own logic, so that they mean the same
   after that logic changes, and with another make of controller?

### Q3. The water of each group

1. How is the supply temperature found for a floor, for radiators, for radiators sized for cool
   water, for fan convectors and for a towel rail, against the outdoor temperature? Which starting
   curves are published?
2. Which temperature does the boiler give when several circuits ask at once?
3. Has a boiler been run with two curves on **one** circuit without a mixing valve? With what result
   and what risks?
4. How is the output of an emitter converted from one water temperature to another?
5. Does it change how the outdoor temperature is averaged when a floor and radiators take turns?

### Q4. The boiler's starts

1. Does cooler water at a small load raise or lower a boiler's starts, and by how much?
2. What happens when the setpoint falls below the water's temperature at that moment: the burner, the
   pump, the wait before the next start?
3. How is a boiler protected from frequent starts when only a floor takes heat?
4. How many starts, and how short a burn, are held to be harmful or acceptable?
5. Below which supply temperature do boilers not light, and how is that seen from outside?
6. What does the fuel use gain from cooler water, and when does it gain nothing?
7. How much of a boiler's starts comes from the rooms' request going on and off, and how much from
   the water's temperature? What can the water change while another decides when the boiler heats?
8. What does a rule for the water ask of whoever decides when the boiler heats, and what does it
   cost when that decision rests on a fixed number of devices or a fixed power?

### Q5. The floor's protection

1. Which water and surface temperatures are allowed for heated floors, by construction?
2. What do the standards ask of a floor on a circuit without a mixing valve, behind a fixed valve,
   behind a boiler-run mixer, and on a circuit beside radiators?
3. May the water be warmer while the floor's own valve or pump is closed? On what evidence that it is
   closed?
4. What must still protect the floor when the control has failed?

### Q6. The rooms' own controllers

1. What does a change of supply temperature do to rooms under PI and time-proportional control?
2. How do controllers that learn a room model take a supply temperature that changes between two
   levels?
3. How fast do a radiator, a convector and a floor answer such a change?
4. With the same need for heat, how much do the controller's cycle, dead band, smallest opening and
   valve curve change how often and how far a valve opens?

### Q7. When something fails

1. What do published controllers do with a request after a restart, with a lost room reading, a lost
   outdoor reading or a lost link to the boiler?
2. How is the water handled during and after hot water with priority?
3. In what state is a boiler with one or two circuits left when the control ends?

### Q8. Each layout, on its own

For **each** of 1, 1b, 2, 3, 4, 5, 6, 7 and 8, and for each case below the table of layouts:

1. Is it described, and by whom?
2. Which water does the boiler give while only the floor heats, only the radiators, both, and none?
3. How is the change from one to the other made?
4. What protects the floor?
5. What happens to the boiler's starts?

And for the single layouts:

- **1b:** what do the makers of return limiters ask of the supply?
- **2:** what flows into a floor circuit without a mixer when the radiators' water runs?
- **4:** how much warmer than its setting must the water before a self-acting valve be?
- **3, 6, 7:** how much warmer than the mixed water must the boiler's be?
- **5:** how does an outside controller tell a boiler what water it needs?
- **8:** what do makers ask of an on/off boiler that feeds a floor and radiators?
- **Two emitters in one room:** how are they shared out?

### Q9. OpenTherm and the other write paths

One setpoint (layouts 1 to 5 and 7):

1. How does a boiler follow a setpoint that moves by steps or by a ramp? What do the protocol and
   boiler makers ask?
2. How is a boiler recognised that ignores, clips or raises a setpoint, and what is done then?

Two setpoints (layout 6):

3. How does a boiler join the setpoints of its two circuits? Which one lights the burner?
4. What must the two enable bits say while only one circuit calls?
5. How is a second circuit recognised for certain before it is switched on? In what order are its
   setpoint and its enable bit sent, so that a floor never starts without a temperature?
6. What must be repeated, how often, and what is lost at a restart of the gateway or the boiler?
7. In what order are the two circuits given back?

EMS-ESP, ESPHome, DIYLess and a user's own entity:

8. The same questions 1 to 7. For EMS-ESP: how long does a mixer module keep a written temperature,
   and who else writes it?

### Q10. The proof

1. How have such controls been tried: for how long, against what, with which measures of comfort,
   starts and fuel?
2. What counted as passed?
3. Which models of a radiator valve, a floor and a boiler are good enough to judge this in a
   simulator?
4. Which shares of the heating season does a floor heat alone in published houses with both?
5. Against what is a new control compared where the control in use is itself poor?
6. How is a control of the water shown to work with room controllers of different logic?

## Facts

These are facts about the plugin and the devices, not proposals.

### The plugin today

Read on `qas` eeacfb13 (paths under `custom_components/vtherm_smart_boiler/`). The values here are
not given to the publications' check. Each earlier decision they rest on is asked for among the
questions, as everything else is.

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

## What no publication can settle

These are the owner's, asked in step 6 with the rules in hand: whether the feature is on or off after
an update; how it is shown on the page, in Control state and in the journal; the order of the
layouts in the releases. How a setting is stored is the code's own matter.

## Beside the publications

A read of the owner's own history, made by the owner in another session (2026-12-24), tells how long
only the floor took heat and how far the radiators' valves stood open. By the owner's word it is a
hint, never an oracle: it was recorded under a control that is itself too general, and while new
releases of VT and SmartPI came out, so its parts are not compared without the versions they ran
under. It may suggest a question; it answers none and sets no rule. No value of it goes into the
plugin, its tests or its documents, and the publications' check is not given it.

## Steps, once the rules are approved

One pull request each; the content follows from the rules.

1. The simulator learns the layouts, a second setpoint and enable bit, and boilers that refuse or
   ignore them.
2. The rules in `core/`, switched off, tried in the simulator against today's control. 🔒 Results.
3. Layouts 3 and 7. 4. Layouts 1 and 1b. 5. Layout 2. 6. Layouts 4 and 5.
7. Layout 6: on the gateways, then ESPHome and EMS-ESP.
8. 🔒 J4 on the owner's word, then the owner's boiler.

Every step brings its tests, its documents in both languages and its changelog item. The tests are
positive, and negative at every input boundary, each asserted at control's level: nothing wrong
written to the boiler, a blocker or a hand-back where needed, a clear message.

## J4 impact

To be named once the rules stand. MV1 to MV8 (`devenv/j4/mixing.py`) and E7 (`options.py`) run code
this item touches. No scenario today has layout 1, 2, 4 or 6, or a second OpenTherm setpoint.

## Out of scope

- **When the boiler heats:** VT's, later FGD's.
- **Holding a burn or delaying a start** (W2, W5): planned apart.
- **Driving a circuit's pump or a three-point actuator** (W14's rest).
- **Learning a curve or its shift** (W11, W13).
