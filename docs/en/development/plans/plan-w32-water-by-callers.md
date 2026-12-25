# Plan W32 — The water follows the emitters that heat, in any layout

Status: where this item stands is on [the board](../plan.md). This text is **preliminary**: the
logic, set against what the plugin and VT already do. See "Start here".

Plainly: a floor needs cooler water than radiators. Today, in most houses, the boiler gives the
radiators' water even when only the floor heats. The aim is that the boiler gives the water of those
who heat now, in every way radiators and floors can be connected to one boiler.

## Start here

The order of work (the owner, 2026-12-24):

1. ✅ The questions, and their check in the publications: 16 readers, 16 others who checked every
   finding. The result is [the review of the publications](../reviews/2026-12-24-heating-water/README.md).
2. ✅ What the plugin and VT do today, read in the code by 16 readers, each on one subject.
3. ✅ This plan corrected by it: what works already, what changes, what is new, what cannot be known.
4. ✅ The owner's word to start the critic (2026-12-24). Chosen before it: the hold (R5.1), and the
   excess as [a field the user sets](#the-field-for-the-excess), not a rule by the type of the valve.
5. ✅ The plan's critics (five, 2026-12-24): 30 corrections, gone through with the owner one by one.
6. ✅ The 30 points set against the publications, that check challenged by a critic of its own, and this
   plan corrected (the owner's word, 2026-12-24). What stayed in doubt is in
   [Open questions](#open-questions); where a decision and the publications differ is
   [listed](#where-the-owners-decisions-and-the-publications-differ).
7. ✅ A critic of the corrected plan, its 15 findings checked and worked in.
8. ✅ The owner's answers to all six questions (2026-12-24).
9. ✅ A critic of the whole plan once more, with the fix for a setpoint read as 0 in it (the owner's word, 2026-12-24): 12 findings,
   checked in the code and, for the guard, by running `core/guards.py` alone; 11 worked in. The twelfth, to release the fix for the zeros
   before W32, stays as the owner chose: in W32.
10. ✅ What stays refused listed, the OpenTherm gateway's and EMS-ESP's reasons checked in the makers' documents, and three changes for EMS-ESP
    (the lowest water that moves, the message's causes, the warning), on the owner's word (2026-12-24).
11. ✅ **The owner approved the whole plan** (2026-12-24, 10:14 UTC).
12. ✅ The simulator's results and a critic of the late changes; the owner's five answers
    (2026-12-24, 11:50 UTC): [After the approval](#after-the-approval). Where it and the text elsewhere differ, it holds.
13. The code, by [the steps](#steps). The simulator and the larger pieces of code are built in
    threads of their own, one after another (the owner, 2026-12-24).

How the rules are chosen:

- **By publications, not by our own guesses** (the owner, 2026-12-24). Each rule names its source.
  Most sources are makers' documents: they say how it is done, not that it is the best way. Where
  they are silent, the plan says so. **We have measured and simulated nothing yet.**
- **An earlier decision does not close a matter** (the owner, 2026-12-24). Where the publications,
  the code or a real house give a reason to change one, it is put to the owner with its reasons and
  considered again. It is neither passed over in silence nor changed in silence.
- **Nothing here waits for VTherm Fine-Grained Demand**, which has no beta yet (the owner,
  2026-12-24). The plan stands on the VT, `vtherm_api` and SmartPI released today.

## What is built

The plugin can already do it in one layout: beside a mixing valve it runs itself, the circuits that
call decide the water, and the highest need wins. **This plan makes that the rule for every layout**
where the boiler takes a water temperature.

**No house gets other water for its floor or radiators until its user chooses it.** Each group has a question with three answers:
**the main curve** (at first), **a curve of its own**, **a fixed temperature** (the owner, 2026-12-24).
The choice is stored as a choice: a curve or a temperature that merely stands in the settings, as a
mixing valve's form or an earlier version left it, switches nothing on. Houses with a mixing valve the
plugin runs have their own water already and keep it.

**After the update** (the owner, 2026-12-24) a repair with a form, as the plugin already has for the boiler's
technology, asks the three kinds of houses that need an answer:

| The house | Until the form is answered | What the form asks |
|---|---|---|
| Two or more circuits fed straight from the boiler | control stays refused, as today | each circuit's water; the floor's highest water where missing |
| A second circuit "Mixed through the boiler" (6), on ESPHome or EMS-ESP | control stays refused, as today | circuit 2's setpoint and switch, the floor's water, its highest water; on EMS-ESP, whether the boiler's control unit runs that circuit |
| A circuit "Controlled by other automation" | works as today | mixer or not, the circuit's water, the floor's highest water where it has no mixer |

Every other house is asked nothing. "Water temperature needed", where stored, goes on working as today until the
form is answered.

**What does change without a question** (accepted by the owner with the approval, 2026-12-24):

- *Houses with a mixing valve the plugin runs* (3, 7), as they choose their water already: a room of which nothing
  is known no longer holds the radiators' water (R1, Q1); an "idle" head with an open valve does (R1); the first
  water after a pause (R5.3); the hold, if Q3 shortens it there; where every circuit is mixed, the water while
  nobody calls (R3.4).
- *Houses on EMS-ESP, the boiler's own module or an entity the user picked:* before a steadily warmer value ends control, the plugin makes one
  probe, 2 °C warmer for 2 minutes. Where that shows the boiler's lowest water, control goes on ([Q2](#q2-the-boiler-gives-warmer-water-than-asked)).
- *Every house whose boiler's setpoint is read back:* a setpoint read as 0 for less than 2 minutes no longer counts as another controller, unless it is the fourth within an hour (R6.4).
- *Every house, for information only:* a repair names rooms silent for 10 minutes (Q1); the page shows who holds the water (R8).

**When** the boiler heats stays VT's decision (principle 12). The owner, 2026-12-24: the way the boiler is
started does not change; W32 only decides the temperature of the water. No sign added here may start the
boiler, also not for a circuit of another controller, whose rooms start it today.

### What stays refused

The owner asked for the whole list (2026-12-24). Each refusal names its reason to the user.

| Refused | Why | What lifts it |
|---|---|---|
| Two or more circuits fed straight from the boiler (2, 12, 13), the form not answered | the plugin does not know each circuit's water | the answer in the form |
| A floor fed straight from the boiler without its highest water | it could get water that is too warm | the temperature entered |
| "Mixed through the boiler" (6) on ESPHome or EMS-ESP, the form not answered | circuit 2's entities and water are not known | the form; the value must also be readable. On ESPHome the boiler must say that it has a second circuit |
| The same on the OpenTherm gateway | firmware 6.8 sends about 8 °C in place of our value | a released repaired firmware; for some gateways `AA=8` typed by the user as well |
| The same on EMS-ESP, where the boiler's control unit runs that circuit | the control unit writes over our value | nothing: the control unit goes on running it, as today. Without one it works (R6.3) |
| The same through the boiler's own module or an entity the user picks | W32 builds it for ESPHome and EMS-ESP | a later item, on the owner's word |
| The same on DIYLess | no way to set circuit 2 was found | a change by its maker |
| A second circuit whose temperature cannot be set from outside (14) | there is nothing to control it with | nothing on the plugin's side |

Besides the refusals, the plan's other rules that stop control or limit it:

| Rule | What happens | Where |
|---|---|---|
| A floor in circuit 2, without its highest water | control of circuit 2 is refused until it is entered | R6.3 |
| A floor on another controller's circuit that has no mixer, without its highest water | control is refused until it is entered | R4.4 |
| Circuit 2 on ESPHome: the boiler does not show it as active | circuit 2 alone is given back; circuit 1 goes on | R6.3 |
| Circuit 2 on EMS-ESP: the read-back is not ours after one repeated write | circuit 2 alone is given back; circuit 1 goes on | R6.3 |
| The probe of 2 °C, more than three times in 24 hours | a warmer read-back is judged as today: the boiler may be given back | Q2 |
| A setpoint read as 0 for a moment, the fourth time within an hour | judged as today: it may count as another controller | R6.4 |

### Set against today

| Element | Today | With this plan |
|---|---|---|
| The highest need among those who call wins | works beside a mixing valve the plugin runs (layouts 3, 7) | every layout with a water temperature |
| A curve of its own | the main curve; one more for each circuit behind a valve the plugin runs | any circuit, and the floor rooms on a shared one |
| Two circuits fed straight from the boiler (2) | control refused | works |
| A second circuit the boiler mixes (6) | control refused | works on ESPHome where the boiler allows it, and on EMS-ESP without the boiler's control unit; last step |
| A circuit of another controller (5) | can only raise the water | alone, it gets its own water, also cooler than the main curve |
| A floor behind a fixed thermostatic valve (4) | the main curve always | its own curve, with the excess of [Q5](#q5-the-excess-before-a-fixed-valve), while only it calls |
| A radiator whose head says "idle" with its valve open | does not call | counts for the choice of water only, never for the boiler's start |
| The hold after the last call | 30 minutes or two VT cycles, in 3 and 7 only | 15 minutes or one VT cycle, once the simulator has compared the two ([Q3](#q3-how-long-the-hold-lasts)) |
| 1 K a minute | the user's setting | the same |
| The floor's highest water | caps the boiler's water always | the same, checked on every circuit fed straight |
| The boiler's setpoint stays warmer than asked | taken for another controller: control is given back | one probe first; the boiler's own lowest water no longer ends control (Q2) |
| The setpoint read as 0 for a moment | from about 20 seconds: another controller; the second time in a day control is given back | under 2 minutes: sent again, not judged; the fourth within an hour is judged (R6.4) |
| Which room holds the water | not shown | shown |
| Whether a floor's valve is really shut | cannot be known: VT tells what it asked, not what the valve did | the same; so the cap always holds |

## The aim, in the owner's words

- 2026-12-16 ([`plan-0.3.md`](plan-0.3.md), section C): while only the low-temperature emitters call,
  the boiler gives the water they need; as soon as a room of the higher group calls, the water
  rises. In every layout, with mixing valves and without.
- 2026-12-24: every layout is included; with separate circuits all the more: when only the floor
  heats, the water has the floor's temperature.
- 2026-12-24: the room that calls, and what heats it, decide the water. The publications confirm it
  in part: the emitter tells which curve to take (R2), the weather the point on it, and the layout
  what reaches the emitters (R3).
- 2026-12-24: radiators and a floor on one circuit without a mixing valve (1, 1b) are a rare case. The
  usual layouts, with separate circuits, come first and set the rules.
- 2026-12-24: today's VT and its limits for starting the boiler are too general and do not control
  well. So nothing seen under them is a yardstick: not the number of starts, not how far the valves
  open. Both also depend on the version of VT and SmartPI in use.
- 2026-12-24: the plan says how such control is carried out, above all with OpenTherm.

## The words used

- **Emitter:** what gives heat to a room: a radiator, a floor loop, a fan convector, a towel rail.
- **Circuit:** pipes with their own pump, valve or mixer, as entered in the plugin's settings; at
  most four.
- **Group:** those who share one water: a circuit, or the rooms marked "underfloor" on a circuit they
  share with others.
- **Call:** a room takes heat now (R1).
- **Own water:** what the user gives a group: a curve, or one fixed temperature.
- **Excess:** how much warmer the boiler's water must be than the water after a mixer, so that the
  mixer can reach it.
- **The boiler's water:** the one temperature the plugin asks the boiler for.

## The layouts

| # | Layout | How it is entered |
|---|---|---|
| 1 | Radiators and a floor on one circuit, no mixing valve | one circuit "straight from the boiler" |
| 1b | As 1, the floor loop behind a return limiter (RTL) valve | the same |
| 2 | Two or more circuits fed straight from the boiler, each with its own pump or zone valve | two circuits "straight from the boiler" |
| 3 | A floor behind a motor-driven mixing valve the plugin runs | "Mixing valve run by the plugin" |
| 4 | A floor behind a fixed thermostatic mixing valve | "Thermostatic mixing valve (fixed)" |
| 5 | A circuit whose mixer or pump another controller runs | "Controlled by other automation" |
| 6 | A second circuit the boiler itself mixes, its temperature set from outside | "Mixed through the boiler" |
| 7 | All circuits behind motor-driven mixing valves | as 3, each |
| 8 | An on/off boiler, without a data link | the relay; no water temperature exists |
| 9 | A hydraulic separator or a buffer between the boiler and the circuits | as the circuits behind it |
| 10 | A floor fed from the radiators' return, in series | as 1 |
| 11 | A floor behind a mixing valve set by hand | as 1 |
| 12 | A floor behind a heat exchanger | "straight from the boiler" |
| 13 | A diverting valve that feeds one circuit at a time | as 2 |
| 14 | As 6, but the second circuit's temperature cannot be set from outside | "Mixed through the boiler" |

In each there may also be other low-temperature emitters, three or more groups, a room fed by two
circuits, and emitters without a thermostat. Several layouts may stand in one house.

## The logic

"Part" is a part of [the review](../reviews/2026-12-24-heating-water/README.md); it has the pages
and the full names of the sources.

### R1. Who heats

A group heats while at least one of its rooms calls.

- **A room calls** while VT says that its device is active: today's reading.
- **For the choice of water alone** a room under VT's direct valve control counts also while its valve stands
  open and its head reports "idle". The sign is VT's own action "heating", which looks at the valves alone; not the
  share VT last applied, which stays above 0 when the head is lost. VT counts such a room for the boiler, the plugin does not; once the water
  follows the rooms, its radiator would get the floor's water. Without the entity for the valve's closing
  degree VT may misjudge the valve, so R8 shows the room.
- **Cooling never counts:** in an automatic mode only heating does, as today.
- **A circuit of another controller** calls also while its entity "Circuit asks for heat" is on.
- **A room of which VT gives nothing** does not count, at once; nothing of it is remembered, and a repair names it
  (the owner, 2026-12-24: "if we do not know that it heats, we do not heat";
  [Q1, answered](#q1-a-room-of-which-nothing-is-known)).
- **A room whose head, valve or relay is unavailable** simply does not call, as VT itself says of it; no further reading, no
  repair ([Q6, answered](#q6-how-an-unavailable-head-is-recognised)).
- **A room fed by two circuits** calls for both, as today: VT does not tell which device is on.
- **An emitter without a thermostat**, or a room marked "Outside the boiler on purpose", never calls. It
  gets the water the others get, as today. Silent or not, a room so marked raises no repair and changes no water.
- **A room that never gets warm** counts like any other. R8 shows that it holds the water.

*Source:* manuals of three boilers that keep a setpoint for each circuit and give the water of the one
that calls: Lochinvar Knight XL, ACV Prestige, Weil-McLain ECO Tec
([part 12](../reviews/2026-12-24-heating-water/12-layouts-direct-and-mixed.md)). Leaving rooms out by
itself went wrong once ([part 02](../reviews/2026-12-24-heating-water/02-signs-of-need.md), Q2.5).

### R2. The water of a group

- Each circuit may be given **water of its own**: a curve (slope and shift, set on the page like the
  main one), or one fixed temperature. The plugin has this today for a circuit behind a valve it runs.
- On one circuit shared by floor rooms and others, **the rooms marked "underfloor" may get a curve of
  their own**. This is new: today a curve belongs to a circuit.
- **The choice is explicit:** main curve, own curve or fixed temperature ([What is built](#what-is-built)).
- A group whose choice is the main curve takes the main curve.
- **A circuit of another controller that asks only through an entity**, with no temperature: a floor gets the
  floor's curve; where nothing tells what it is, the main curve (the owner, 2026-12-24). So for a floor the form
  requires a curve of its own or a fixed temperature, the curve pre-filled with the plugin's usual slope for
  floors. The makers read give such a contact a fixed temperature the installer sets (Samson, Siemens, Buderus;
  parts 12, 13).
- **One value, not two:** in the form's answer the circuit's own water replaces "Water temperature needed"; the old value is
  shown and, on the user's yes, becomes the fixed temperature. A need read from an entity goes on as today, exact
  and with nothing added. Left standing beside a cooler own water, the need would win and the choice do nothing.
- All curves read the same outdoor temperature, as today.

*Source:* measured in German houses with heat pumps: at −10 °C outdoors floors ran at 31 to 45 °C,
mostly about 35, radiators at 39 to 56 °C (Fraunhofer ISE 2025,
[part 05](../reviews/2026-12-24-heating-water/05-curves.md)). Makers give each circuit its own curve:
Buderus RC310 starts from 45 °C for a floor and 75 °C for radiators at −10 °C. An explicit choice between a
curve and a constant temperature for each circuit: Buderus EMS plus, Vaillant VRC 720. "Main curve at first"
is the plugin's caution, not a source's.

### R3. From the groups' water to the boiler's water

1. **The highest wins:** of the groups that heat now, the one with the warmest water sets the boiler's.
2. **Behind a mixer the circuit's excess is added, once.** The excess is
   [a field of the circuit](#the-field-for-the-excess), 0 to 20 K, at first 5, before a fixed valve 10. The user sets it
   freely; the field's text tells what each type usually needs. Before a fixed valve
   it grows with the need for heat ([Q5](#q5-the-excess-before-a-fixed-valve)).
3. **Which circuits have the field:**

| The circuit | The field | Against today |
|---|---|---|
| Behind a motor-driven mixer the plugin runs (3, 7) | yes | 5 K stays, and can now be changed |
| Behind a motor-driven mixer another controller runs (5) | yes, once the user says that it has a mixer (R4.4) | new: today nothing is added |
| Behind a fixed thermostatic valve (4) | yes | new: today nothing is added |
| Mixed by the boiler (6) | no: the boiler adds its own | new |
| Without a mixer (1, 2, 12, 13) | no | the same |

4. **When nobody calls**, the water waits at the main curve, as today. Where no group takes the main curve (7, or
   2 with own water for both), it waits at the highest of the groups' own waters instead, each with its excess: our proposal, no source.

*Source for 1:* Siemens RVA63, Buderus EMS plus, Viessmann Vitotronic 200-H, Lochinvar. In the measured
German houses with unlike emitters the warmest need set the one level in all plants but one (part 12).

*Source for 2 and 3:* the makers' factory values for a motor-driven mixer are Vaillant 0 K, Buderus 5,
Siemens RVS46 5, Viessmann 8, Wolf 10, Siemens RVA63 10; every one lets the user change it, up to 20 to
50 K ([part 13](../reviews/2026-12-24-heating-water/13-layouts-boiler-mixed-and-others.md), §2). Two of
them say why (Siemens, Vaillant): a mixer can only cool, and with warmer water before it the circuit warms
up faster and dips less.

*A decision considered again.* On 2026-10-14 the owner decided that nothing is added to a need of
another controller's circuit, after a test in which a fan heater asking for 50 °C got 55. **That stays
for such a need**: it is the water the boiler must give, and a fan heater has no mixer. A floor behind
another controller's mixer is a different case: the user knows the water *after* the mixer, and the
makers add an excess there. So the form asks which of the two it is.

*A known trap:* the excess must be larger than the drop at which the boiler lights again. In one house
5 K stood against 10 K, and the floor had 22 instead of 26 °C for four hours (a user's report,
[part 15](../reviews/2026-12-24-heating-water/15-other-interfaces.md), row 52). This is why the user
must be able to change it; the guide says so.

### R4. Limits

1. **The floor's highest water** caps the boiler's water wherever the floor has no mixer, at every
   moment, whoever calls — as today. In layout 2 the radiators therefore never get more than the floor
   may have; a house whose radiators need more needs a mixer on the floor's circuit.
2. **The boiler's lowest water:** a floor that needs cooler water gets the boiler's lowest, as today.
3. **The plugin is not the floor's protection.** A limiter that works without the control and without
   power must be there; the guide says so today, and the form says it in every new layout with a floor.
4. **A floor entered as "Controlled by other automation" is asked** whether it has a mixer. Today it is
   not, and one with only a pump may get the radiators' water with no limit. Without a mixer it stays in its
   kind, so that it keeps its own request for heat, and its highest water becomes required and caps the
   boiler (the owner, 2026-12-24).
5. **Two or more circuits fed straight:** the highest water of **each** is checked; today only the first
   one's is. A floor without it blocks control, and the message names the circuit (the owner, 2026-12-24).
6. **The limit is today's, unchanged**; a warning is added (the owner, 2026-12-24): in the form where radiators
   and an unmixed floor share the boiler's water, and in the text of the highest water where no floor is entered:
   above 55 °C, or 45 °C in mastic asphalt, it is more than makers allow a floor. A warning refuses nothing. The form and the guide say what the makers do: Lochinvar
   requires a mixer to protect cooler circuits, Buderus recommends at most one circuit without one.
7. **A boiler that must not condense** keeps the lowest water its manual gives: the plugin already asks for it
   and does not control without it. W32 changes nothing there.
8. **A floor behind a heat exchanger:** its highest water is entered for the boiler's side: the floor's limit plus
   the exchanger's difference. That difference shrinks with the load, so in mild weather the floor could get more
   than its limit: its own limiter behind the exchanger is needed. The field's text says both; no new mechanism
   (the owner, 2026-12-24).
9. **An RTL valve is not a mixing valve**: one sentence at the choice of the circuit's kind sends such a loop to
   "straight from the boiler".

*Source for 1:* at most 55 °C at the pipes, 45 °C in mastic asphalt (IMI Heimeier Multibox); the maker of
the covering goes first (Wavin) ([part 10](../reviews/2026-12-24-heating-water/10-floor-and-comfort.md),
Q7.1). No source allows more because a valve is said to be closed. *For 2:*
[part 09](../reviews/2026-12-24-heating-water/09-boiler-limits.md), Q6.5: asked for less than 30 °C, one
boiler gives 30 °C, nothing, or its highest water, by its own setting. *For 3:* the draft of EN 1264-4
and makers alike (part 10, Q7.2).

### R5. From one group's water to another's

1. **The hold:** a group counts as heating for **15 minutes after its last call, or one VT cycle of its
   slowest room where that is longer** (the owner, 2026-12-24). It bridges the off part of each cycle of a
   relay room, in which the room does not call at all. Today, in 3 and 7, it is 30 minutes or two cycles,
   whichever is longer. One cycle is built unless the simulator shows the water jumping:
   [Q3](#q3-how-long-the-hold-lasts). VT is not asked to hold anything and no valve is moved: the hold is
   the plugin's, and only about the water. It serves every room: [Q4](#q4-which-rooms-the-hold-serves).
2. **A rise starts at once, a fall after the hold.** Both by the user's setting "Setpoint ramp",
   1 K a minute by default, as today.
3. **When heating starts after a pause, the water starts at the calling group's own temperature.** New:
   today it starts from the main curve and falls by 1 K a minute, so a floor that calls alone is first
   sent the radiators' water. **A pause begins only when the holds of all groups have run out**; until then
   the water serves the warmest group still held, so a gap of a few minutes never drops it.

*Source:* that water must change more slowly than valves is said often
([part 04](../reviews/2026-12-24-heating-water/04-no-jumping.md)). How long a call must last, and how
many changes a day are too many: no source.

*A decision considered again.* The 30 minutes of 2026-12-09 were provisional: two common cycles of 10 to
15 minutes. For central heating by gas or oil VT advises cycles of 30 to 60 minutes; two of them hold the
warmer water for one to two hours after one short call. One cycle covers every gap as long as each cycle
has an on part; when a room leaves out a whole cycle, the water may fall and rise again. The 15 minutes
are about the time one maker's boiler waits before it lights again, at 30 °C (below). To look at with it: today the cycles of
rooms with a regulated valve count too, though such a room calls without a break. A room with little need may
leave out a whole cycle: where the pulse would be shorter than VT's shortest allowed, VT gives none and
reports an applied share of 0 (`cycle_scheduler.py`, 13.0.0), so the plugin sees no call at all.

*What to expect:* when the setpoint falls below the water in the boiler, the burner goes out, the pump
mostly runs on, and the boiler waits before it lights again: 16.5 minutes at a target of 30 °C with
Vaillant's factory setting ([part 08](../reviews/2026-12-24-heating-water/08-boiler-starts.md), Q6.2).
This is no fault.

### R6. Sending it

1. **One setpoint** (every layout but 6): written, repeated and given back as today.
2. **The boiler may hold more than it is asked for.** Its own lowest water does that, from 10 to 40 °C by the
   boiler (part 09). Today the plugin takes any steadily warmer read-back for another controller and gives
   control back. Cooler water, asked for more often, would make that common. So the plugin first makes **one probe,
   2 °C warmer** (the owner, 2026-12-24): a boiler at its lowest water follows it, another controller does not.
   The whole of it is in [Q2](#q2-the-boiler-gives-warmer-water-than-asked). Water above the floor's highest is
   never asked for and never taken for normal.
3. **Two setpoints** (6): circuit 1 as today; the floor's own water goes to circuit 2, without an excess.
   - **Whether** the boiler heats is decided as today, by VT's helper and the circuits that ask; without it both enable
     bits are off, whichever room calls. The rooms choose only **which** circuit is enabled. While the boiler is to
     heat and no known room calls, the circuits enabled last stay so (after a start: both), so the burner is not
     switched off and on with the rooms' cycles.
   - Switching on: first the setpoint, then the enable bit. Giving back: the lowest water, the enable
     bit on, then the release — the order the plugin has for circuit 1. On the OpenTherm gateway the
     setpoint alone switches circuit 2 on, so there this order cannot be kept.
   - **By connection** (the owner, 2026-12-24): ESPHome first, then EMS-ESP without the boiler's control unit. The others are refused, with the reason:
     - *The OpenTherm gateway*, through `opentherm_gw` and through its MQTT firmware alike, until a repaired gateway firmware is released.
       The released 6.8 puts the message's number, 8, in place of the whole degrees of circuit 2's value at every write: 35 °C goes out as 8 °C.
       It is a fault, not the gateway's protection, which drops a value not repeated within a minute and is alike for both circuits; circuit 1 is right. The author
       corrected it on 2026-12-11 ([ticket b341e8215b](https://otgw.tclcode.com/support/tktview/b341e8215b),
       [commit 1ead722](https://github.com/hvxl/otgw/commit/1ead722)), so far in a test build only.
       **With the repaired firmware too**, a gateway without a thermostat, or with one that does not send circuit 2's temperature, sends it only once the user
       has typed `AA=8` into it (and `AA=3`, where nothing asks the boiler whether it has a second circuit). The form and the guide say so; the plugin does not write it.
     - *EMS-ESP* (the owner, 2026-12-24): **allowed where no control unit of the boiler runs that circuit**, for the mixer modules it can write to (MM10, IPM, MM50, MM100, MM200 and the others of that group). The form asks whether there is
       one, and says, as the guide does, that nobody has confirmed this on a real module yet. With a control unit the circuit stays its own, as today: it would write over our value.
       How long a module holds a value once Home Assistant is gone is no reason to refuse (the owner, 2026-12-24): that is the board's protection, not the plugin's.
       - **The read-back is the module's own report, no echo of ours** **[V, `mixer.cpp`, 3.9.1]**: EMS-ESP takes `flowsettemp` only from the module's status message (0xAB, 0x10C, 0x2D7), and asks for that message after a write.
         It says that the module has the value, not that the water is so warm. Whole degrees; a module reports about once a minute (EMS-ESP's developer, [issue 766](https://github.com/emsesp/EMS-ESP32/issues/766)).
       - **The module does not take the value, or something writes over it:** where the read-back is not ours 2 minutes after a write (`CONFIRM_TIMEOUT_S`), the value is written once more, as for circuit 1; the same again,
         and **circuit 2 alone is given back, with the reason**; circuit 1 goes on. No probe of Q2 here. A 0 is judged by R6.4.
       - **The boiler does not know what the module needs [A]:** without a control unit nobody tells it. So here, unlike on ESPHome, the boiler is asked for the higher of circuit 1's water and circuit 2's + the excess, as in layout 3.
       - **Switching on** is the module's pump (`pumpstatus`), and only once the setpoint has been read back: on an MM10 the pump's command carries the setpoint last reported, so sent too early it would bring the old one back **[V, `mixer.cpp`]**.
     - *DIYLess:* no way to set circuit 2 was found. *The boiler's own module and an entity the user picks:* not built in W32.
   - **Circuit 2's highest water** is required where it feeds a floor, and caps its setpoint.
   - **The boiler refuses** (ESPHome): where circuit 2 does not show as active within the time the plugin gives circuit 1's
     commands, its control is given back and the user told; circuit 1 goes on.
   - **Home Assistant fails:** circuit 2 follows circuit 1's rules for the same device: a value that lapses,
     lapses; one that is held stays until the device restarts. The floor's own limiter is then the protection.
   - On ESPHome control of circuit 2 is refused, with the reason, unless the boiler says that it has one (ID 3),
     the value can be read back, and it lapses or can be given back when Home Assistant stops.

4. **A setpoint read as 0 for a moment is not another controller** (the owner, 2026-12-24: the fix goes into W32; its details are
   Claude's). It is a fault of the released version (0.2.8 has it), found while the probe of Q2 was looked at.
   - **Today** a 0 held for two steps, about 20 seconds, after a confirmed setpoint, outside hot water and the 2 minutes after it, is judged as
     another controller: written over once; a second time within 24 hours control is given back and stays off until the user switches it on
     again, or comes back by itself where that option is on. One step of 0 does nothing, unless 0 is the value from before the plugin.
   - **Now** a 0 is not judged until it has lasted 2 minutes, the time a write has to show (`CONFIRM_TIMEOUT_S`). Until then it uses up neither
     the day's one rewrite nor the count of fall-backs within an hour, and does not end a rewrite that waits to be read back: the next real value decides.
   - **It is answered all the same:** at its second step (at the first, as today, where 0 was the value from before the plugin) the setpoint and heating
     on/off are sent again. A gateway that has restarted shows 0 too, and a device that holds its value would otherwise wait up to 5 minutes for it.
   - **Repeated zeros:** the fourth separate 0 within an hour is judged as today, however short. Without this an automation that writes 0 every
     minute would never be seen, as the plugin overwrites it within 30 seconds, and the boiler could go on and off without end. The number is ours, no source.
   - **The value from before the plugin:** a 0 becomes it only when read before the plugin's first send, or after 2 minutes of it.
   - **As today:** a 0 that lasts 2 minutes; any other value, at once; the information "commands lost"; heating on/off, where 0 means "off".

5. **Boilers on EMS-ESP that may not obey "off" or let go** (the owner, 2026-12-24): EMS-ESP's documents say that a Buderus GB172i with its own
   heating curve on does not let the last setpoint lapse, and a user reports a boiler that ignores "off". There a setpoint of 0 might not stop heating, and a hand-back might not happen by itself. W32 adds **a warning, in the guide and
   in the form for EMS-ESP**: check on your own boiler, before control is switched on, that a setpoint of 0 stops heating and that the value goes away within a few minutes once it is
   no longer repeated. A protection in control itself is a separate item, after a confirmed case.
   Sources: [Special Functions](https://emsesp.org/Special-Functions/), [issue 951](https://github.com/emsesp/EMS-ESP32/issues/951).

*Source:* the OpenTherm specification 2.2; for a boiler that adds the excess itself: Siemens RVA63,
De Dietrich AD290, Remeha c-Mix ([part 14](../reviews/2026-12-24-heating-water/14-opentherm.md), Q11.4).
For the order of switching a second circuit there is no source; the plugin's own order for circuit 1 is
taken over.

### R7. When something fails

All of it as today; no new rule is needed:

- **The outdoor temperature is lost:** the plugin's own order of replacements, for every curve.
- **One room is not known:** it does not count, and a repair names it (R1). **All rooms, or VT's own call, are not known:** there is no water to
  choose; heating stops or control is given back, as today.
- **The boiler is called while no known room calls:** the holds that still run decide, then the water of
  R3.4. This is no fault: under VT's power threshold it happens in every cycle.
- **Three cases that are not the same**, none with a new mechanism (the owner, 2026-12-24, of the restart: the
  plugin starts anew too, so it is no problem):
  - *Home Assistant restarts:* the last command is given again at once; the holds are gone, which counts as a
    pause: the water may fall at once to the calling group's.
  - *VT alone is reloaded:* the plugin goes on, its rooms are unknown for up to 10 minutes; the last command and the times of the
    holds stay.
  - *A settings save:* the plugin's entry reloads and the holds are gone, as at a restart; the boiler is kept without a hand-back only where the plugin
    does so today.
  - Today the radiators' water then comes for the length of the hold, because unknown rooms count as calling.
    With R1's rule an unknown room holds nothing. Until every room has reported, or for at most 10 minutes, nothing new is decided and the last command stays, as today
    (`core/zone_watch.py`); then the known rooms choose the water.
- **The link to the boiler is lost:** as today.

*Source for the first:* no maker read stops the heating for it: Danfoss, Viessmann and tekmar take 0 °C,
Buderus the coldest value, Samson a fixed water of 50 °C
([part 11](../reviews/2026-12-24-heating-water/11-failures.md), Q9.3).

### R8. What the user sees

New: today nothing tells whose water the boiler gives.

1. The page and Control state name **the group and the rooms that hold the water** now, also when it is
   the hold after a call, or nobody. A room of which nothing is known is named as such.
2. The curve card shows each group's curve and marks the one in use. Today it shows the main curve as
   the one in force also when only a mixed floor calls.
3. Advice about "the curve", the lowest water and long burns names the group it speaks of, and judges it
   by the hours when that group's water was given.
4. The alarm "circuit's water too hot" names its circuit.
5. What says a constant "+ 5 K" today — the mixing repair, the diagnostics, the assistant's answer (`llm.py`) —
   gives the circuit's own excess, as do the two reasons that say "plus the margin". The hint "a floor behind a mixer: leave the need empty" is written anew.

### Each layout

"Own water" is the floor's, from R2; "the higher" is the higher of it and the radiators' curve.

| # | Only the floor heats | Both heat | State | Source |
|---|---|---|---|---|
| 3 | own water + the excess | the higher | works today | Siemens, Viessmann, Buderus: part 12 |
| 7 | own water + the excess | the highest of all, each with its excess | works today | Viessmann, Siemens: part 13 |
| 2 | own water | the higher, up to the floor's highest | new: control is refused today | Siemens, Buderus, Lochinvar: part 12 |
| 5 | own water, + the excess where it has a mixer | the higher, up to the floor's highest where it has none | changed: today it only raises | Siemens, Samson: part 13 |
| 4 | own water + the excess (Q5), up to the valve's setting + the excess | the higher | changed: today the main curve | Multibeton, Rossweiner, Uponor: part 12 |
| 9 | as the circuits behind it ask | the same | as those circuits | Viessmann, Wolf, Buderus: part 07 |
| 12 | own water, entered with the exchanger's difference in it: 2 to 6 K (sets that need 20 K do not suit this layout) | the higher, up to the floor's highest | new, as 2 | Caleffi, OEG: part 13 |
| 13 | own water | the higher, up to the floor's highest | new, as 2 | Intergas: parts 01, 14 |
| 1 | own water, where the floor rooms were given one | the main curve | new; without it as today | no source for a floor that cannot be shut: part 12 |
| 6 | circuit 2: own water; the boiler adds its excess (on EMS-ESP the plugin, R6.3) | each circuit its own; the boiler makes the higher (on EMS-ESP the plugin) | new: control is refused today | Siemens, De Dietrich, Remeha: parts 13, 14 |
| 1b, 10, 11 | the main curve | the main curve | as today | parts 07, 12, 13 |
| 8 | no water temperature exists | — | as today | part 13 |
| 14 | control refused | — | as today | part 13 |

- **1b, 10 and 11 look the same to the plugin as 1.** The guide says not to give the floor a curve of its
  own there: a loop behind a return limiter needs the water its valve was chosen for (1b), a floor on the
  radiators' return has water only while they do (10), and behind a mixer set by hand cooler boiler water
  cools the floor too (11).
- **9:** makers hold the temperature at a sensor in or after the separator. The plugin holds the boiler's
  own, as today. Behind a separator the water can be cooler than the boiler's when the circuits draw more than
  the boiler's pump gives: 13 K at 2.5 times the flow (part 07). The field's text and the guide say so (the
  owner, 2026-12-24). Holding it at the separator is a control loop of its own; it is a separate item.
- **13:** the makers' own control gives the water of the circuit the valve feeds now. The plugin does not
  see the valve; the floor is safe, as its highest water caps it.
- **14:** what an outside setpoint does to a circuit the boiler runs alone differs by maker: a lower bound
  at Siemens, Buderus and Viessmann, a priority at Wolf. For OpenTherm nothing is known.

### An example

Layout 3, made-up numbers: the floor's curve gives 33 °C, the radiators' 48 °C, the excess is 5 K.

- Only the floor heats: the boiler gives 38 °C.
- The radiators join: the water rises to 48 °C in 10 minutes, and the mixer still holds the floor at 33.
- The radiators stop calling: the water stays for the hold (15 minutes, or one VT cycle where longer), then
  falls back to 38 °C. The burner may stay out until it has cooled.

### What it does not promise

- **Fewer starts.** They come mainly from a load below the boiler's least output; whether cooler water
  alone changes them, the sources disagree (part 08).
- **A known saving.** Nobody has compared such a choice of water with a plain weather curve in a house
  with a floor and radiators ([part 01](../reviews/2026-12-24-heating-water/01-what-decides.md), Q1.6),
  and the simulator cannot show a saving in gas.
- **The floor's water at all times.** With TPI or SmartPI a radiator room that is warm enough often goes on
  calling a little. So "only the floor heats" comes mainly in mild or sunny weather and at setbacks.
- **Protection from hot water's leftover.** After a hot-water charge the boiler may push its hot water into
  the circuits. One maker, tekmar, keeps a low-temperature zone without a mixer closed until it has cooled
  ([part 06](../reviews/2026-12-24-heating-water/06-warm-up-hot-water-rooms.md), Q4.6). The plugin drives
  no pump or valve of a circuit fed straight; the guide says what to set.

The guide also tells the user what the change means for the rooms' own control:

- **TPI and Auto-TPI** know nothing of the water. A floor tuned on cool water overshoots a little when the
  radiators' water comes.
- **SmartPI** with "Hot-water heating" needs its water sensor once the water changes with the callers.
- **A sensitive floor covering:** the water's change in a day is limited to 5 K (the Danish flooring trade), about
  2.8 K (the American wood trade) or about 1.1 K (Superior Flooring), each stated without a measurement (part
  10, Q7.1). The guide gives all three, the form a short warning, only where a floor without a motor-driven
  mixer stands beside radiators: 1, 2, 4, 12 (the owner, 2026-12-24). Who has such a covering gives the floor no
  water of its own, or a curve close to the radiators'.
- **A fixed valve in frost** may need setting again once its water changes: makers adjust such a set at one temperature
  of the boiler's water, e.g. 70 °C. One sentence in the guide.
- **Setting the floor's curve is the user's** (the owner, 2026-12-24). One sentence: rooms tuned on warmer water may
  heat more weakly on cooler, and TPI does not make up for it.

## Open questions

✅ **All six are answered** (the owner, 2026-12-24); their options stay here as the record.

### Q1. A room of which nothing is known

✅ **Answered** (the owner, 2026-12-24), points 3 and 9. A room that falls silent has been changed or taken off by someone,
or has failed. Either way it does not count, at once; a failure is reported as a repair; nothing is remembered, as the
plugin controls the boiler, not the rooms. No exception for a group of which many rooms are silent.

- **The function "Outside the boiler on purpose" counts too** (the owner, the same message): R1.
- **What follows, known and accepted by the rule:** when every radiator room is silent and only the floor heats, the water
  falls to the floor's until the fault is repaired. The publications are divided here; one, on ventilation, advises
  against leaving many rooms out at once (Casillas 2026; parts 02, 11). The repair is what tells the user.
- **The repair:** one for all silent rooms, naming them; raised after 10 minutes (the owner, 2026-12-24), the wait the plugin
  already has before it reports that no room is known, so a reload of VT raises none; gone by itself once they answer. It says:
  if this was on purpose, untick "Used by central boiler" for the thermostat in VT, then mark it "Outside the boiler on
  purpose" in its circuit (the field offers only thermostats VT does not count).
- **How the plugin tells them apart**, by what it has today (`vtherm_link.py`: `rooms`, `not_counted`; `outside_boiler`):

| The thermostat | What it is | New repair |
|---|---|---|
| marked "Outside the boiler on purpose" | no room: gets the water, never asks | no |
| VT does not count it, not marked | no room; today's repair asks "Left out of the central boiler on purpose?" | no, today's stays |
| removed from Home Assistant | goes from the rooms by itself | no |
| VT counts it, but gives nothing of it | a room that is silent | **yes** |

- **Not touched:** the memory of 10 minutes the plugin has for the boiler's own call (`GRACE_S`), as the boiler's start does
  not change. The hold (Q3, Q4) belongs to the water, not to a room: a silent room is treated as one that has stopped calling.

### Q2. The boiler gives warmer water than asked

✅ **Answered: one probe, 2 °C warmer** (the owner, 2026-12-24), point 4. No published way was found to tell a boiler's own lowest
water from another controller, so the probe is our own idea.

1. **First the field.** "Lowest water temperature" exists already. Entered rightly, the case never arises, as the plugin asks for
   nothing below it. The form asks the user to check it before an unmixed floor gets water of its own.
2. **When the probe is made:** only while the plugin asks for heating, when the same read-back stays warmer than the request, in place of what the guard does today:
   - in place of giving control back: the one repeated write has not changed the value, or that write is already spent for the day;
   - in place of "ignored from the start", where the boiler rested at this value before the plugin (three failed attempts today);
   - at the second lost command in a row, where it falls back to that value later (today the command is repeated every 2 minutes without end).
3. **The probe:** the read-back + 2 °C takes the place of the request, at once and without the ramp, and is repeated like any setpoint. After 2 minutes the plugin
   looks at the **setpoint the boiler reports**, not at the water's real temperature, which wanders by more than that by itself.
4. **It follows** when the reported setpoint is within 0.5 °C of the value sent (after rounding to the entity's step), two steps in a row. Readings of 0 and missing ones are skipped; the next real value
   decides, up to 5 minutes from the probe's start. After that a 0 is judged by R6.4, and with nothing read the probe ends with no verdict: a lost read-back never gives control back by itself (`scope.md` §7).
5. **Then the plugin asks for its own request again.** The boiler shows the earlier value once more: that is its lowest water. Control goes on, and the user is told of it: raise
   the field to it, or lower the boiler's own curve where that sets it. **The plugin goes on asking for its own value and accepts the warmer read-back** (the owner, 2026-12-24): that lowest water may be the
   boiler's own heating curve, which falls again as it gets warmer outside, and asking for no less would hold the water up. "Off" stays as it is. The day's one
   repeated write is given back. If the boiler shows the request instead, it has no such lowest water: the earlier value was a change from outside, judged as today.
   - **It may move:** a warmer read-back within 2 °C of the last one accepted is accepted, and becomes the last one. **A larger move gets a new probe**, not a hand-back at once (the owner, 2026-12-24).
     At most three probes in 24 hours; after them such a move is judged as today, so that two controllers do not fight without end. The number is ours, no source.
   - **Never accepted:** a read-back above the highest water allowed, the floor's included: judged as today.
6. **It does not follow**, another real value is read: another controller holds the boiler; control is given back, as today. After this verdict any
   later value that is not the plugin's is judged as today, for the session. **The message names every cause it may have** (the owner, 2026-12-24): another controller; the boiler's own heating curve; a boiler that does not
   take a setpoint from outside, as a GB172i with its curve switched off.
7. **It ends early, with no verdict,** when heating is called off ("off" goes out in the same step), hot water begins, control is given back, a blocker rises, the settings are saved or Home Assistant restarts, or the
   request itself reaches the read-back. The plugin's own value goes out again, and a probe may be made later. The stored last command is always the request, never the probe's
   value. A verdict and the lowest water found last for the session, also through a hand-back within it; after a restart the probe may be made again.
8. **No probe** where the read-back + 2 °C would pass the highest water allowed, the floor's included: judged as today. During hot water and 2 minutes after it the plugin waits.
9. **By connection:** EMS-ESP, where the entity written to is itself the boiler's report; the boiler's own module and another entity the user picks, with a read-back of its own. Not over ESPHome and the OpenTherm gateway, whose read-back repeats our own
   request, whoever else writes: a probe there could mislead, so the reaction stays as today and what helps is the field.

- **Where it helps:** only where the read-back is the boiler's own setpoint. On EMS-ESP it is: `selflowtemp` is read from what the boiler broadcasts
  (its [source](https://github.com/emsesp/EMS-ESP32/blob/v3.9.1/src/devices/boiler.cpp), 3.9.1), and one GB172i, asked for 31 under its own curve of 33, went on showing 33 ([discussion 3447](https://github.com/emsesp/EMS-ESP32/discussions/3447)). For an entity the user picks the plugin cannot know it; the return to
  the request (point 5) is what tells a repeated value from a lowest water there.
- **Why 2 °C:** more than the plugin's tolerance for a read-back (0.5 °C), with room for a boiler that rounds its setpoint. **Why 2 minutes:** the time the
  plugin already gives a write to show (`CONFIRM_TIMEOUT_S`). Readings of one boiler bear both out; they are one boiler's, and a
  reported setpoint confirms that it was received, not that the water is so warm.
- **What stays in doubt:** a second controller that happens to be silent during the probe and writes its value again just after it could be taken for the boiler's lowest
  water. Its next value more than 2 °C away gets a new probe, three in 24 hours at most, and the water never passes the highest allowed.
- **The danger it guards against:** an Intergas setting answers a request under 30 °C with the boiler's highest water, up to
  90 °C (part 09, row 20; from the factory it gives 30 °C). That is above the limit, so no probe is made and control is given back.
- **Not chosen:** control goes on where one value stays the same across requests 1 °C apart, without a probe (a second controller
  with one low value would pass); silence for 2 to 3 minutes (EMS-ESP takes 1 to over 4 minutes to let a value go, and then takes the panel's);
  a probe of 1 °C (too little for a boiler that rounds).

### Q3. How long the hold lasts

✅ **Answered: a** (the owner, 2026-12-24), points 10 and 11: 15 minutes, or one VT cycle where longer. Only a trial in
the simulator that shows the water jumping brings the question back. No source gives a length.

- **a)** 15 minutes or one cycle (the owner's choice). **b)** 30 minutes or two cycles, as today.
- A room that leaves out a whole cycle breaks a, not b. The controllers' other way, to count a room by its commanded power
  and not by its valve (MDT, Theben, Gira), does not help: VT reports 0 for a pulse left out.
- The simulator tries it with rooms that leave out cycles. A mixing valve the plugin
  runs closes with the end of the hold, so it stays at b until the simulator has compared the two for it as well.

### Q4. Which rooms the hold serves

✅ **Answered: a** (the owner, 2026-12-24), point 5: every room. It replaces the earlier answer, only rooms VT switches in a cycle.

- But a thermostat of another device (`climate`), and a head that reports "idle", break off their call too.
- A regulating valve that shuts for a moment would begin a "pause" (R5.3), and the water would drop at once.
- **a)** Every room, as today beside a mixing valve. **b)** Every room whose call can break off by itself, none for VT's own
  regulating valves. **c)** Rooms with a relay only, the earlier answer.
- **Why a:** one rule, no jump with any device. Its price: the warmer water stays some 15 minutes longer after a
  regulating valve has really shut.

### Q5. The excess before a fixed valve

✅ **Answered: b** (the owner, 2026-12-24), point 17: the excess grows with the need for heat, once the simulator has compared it
with a; where the result does not bear it out, a stays. Only a fixed valve is concerned, not a motor-driven mixer. Before it
the owner had chosen the curve + a constant excess, and doubted it for mild weather.

- **What the publications say:** Wittigsthal asks for at least 15 K "at the greatest need (nominal output)", so in frost;
  Multibeton for 10 to 15 K without naming the weather. About mild weather none says anything on the excess.
- **a)** The whole excess always (the earlier choice). **b)** An excess that grows with the need for heat: small in
  mild weather, whole in frost. **c)** None, the decision of 2026-10-14.
- **Why a stays without a result:** too warm a floor is the smaller fault. The rule of b: excess × (curve now − 20) / (full − 20), between 0 and the whole, where "full" is the lower of the curve at
  −15 °C and the valve's setting; where "full" is 20 °C or less, the whole excess. Made-up numbers, full at 40 °C, excess
  10: at a curve of 26 the boiler gives 29, at 35 it gives 42.5, at 40 it gives 50. Where the coldest days are milder
  than −15 °C and the valve is set above the curve, b gives a little less than the whole on them (about three quarters
  at −5 °C).
- **The reason is our own:** with a fixed share of hot water mixed in, the difference needed falls with the heat given
  off. For a fixed temperature the whole excess is added.

### Q6. How an unavailable head is recognised

✅ **Answered: no new mechanism** (the owner, 2026-12-24), point 9. VT gives "not active" both for a head that is unavailable
and for one that is idle. Such a room does not call; the repair of Q1 is for rooms of which VT gives nothing. Nothing more
is read from Home Assistant.

**Can a lost device look like endless heating?** Read in VT 10.6.5, 12.0.0, 12.1.1 and 13.0.0 (`underlyings.py`, `is_device_active`):

- *Shown as unavailable or unknown:* no. A relay, a valve, a climate and a directly controlled valve all count as not active.
- *Cut off, but Home Assistant goes on showing its last state:* yes, if that state was "heating" or "open", until the
  connection comes back or its integration marks it unavailable. VT itself takes the room for heating then. It is so today,
  for the boiler's call too, and reading the availability would not have shown it. The page names the room that holds the
  water (R8).

## After the approval

The owner's answers of 2026-12-24 (11:50 UTC), after the simulator (7920 runs) and a critic of the parts added last:

1. **The hold beside a mixing valve the plugin runs** is 15 minutes or one cycle too, as everywhere (Q3, R5.1).
2. **The excess before a fixed valve is constant** (Q5, option a): the trial did not bear out the one that grows with
   the need. **Before a fixed valve the field starts at 10 K**, before a motor-driven mixer at 5 (the owner, 2026-12-24, 12:02
   UTC, in place of 5 whatever the valve): at 5 the floor was too cold in 93 of 240 trials, at 10 in 29. In frost, before a
   valve that lets in little hot water, 10 K was too little and 15 K helped.
3. **An accepted lowest water may move by at most 2 °C in total within an hour** (Q2, point 5); more, or faster, gets a new
   probe. Otherwise another controller could raise the water step by step up to the limit unseen.
4. **After three probes in 24 hours only such a larger move is judged as today**, not every warmer read-back. Probes ended early
   without a verdict are counted apart. The count lasts its day, across sessions.
5. **Circuit 2 on EMS-ESP given back** (R6.3): with no control unit nothing takes the circuit over. The plugin sets
   the lowest water, leaves the pump on and shows an error, "the floor is not heated". Until the module's report confirms that value, the
   boiler's water stays at or below circuit 2's highest; the radiators may get cooler water meanwhile.

Details of the code, from the same critic:

- *The probe is not passed by two controllers taking turns:* it fails where the old value shows again after ours has shown. On the
  return the old value must hold for 2 minutes without our request showing. A request shown later, below the
  accepted value, becomes the last one accepted.
- *During "off" no warmer value is accepted:* judged as today. A boiler that keeps its own curve during "off" so probably still ends
  control; the guide says it.
- *An accepted lowest water* is a state of its own: it raises no "confirmation missing".
- *The probe's value is stored beside the request*, never as the command, so that after a crash the hand-back waits until it is gone
  too, and it is never taken for the boiler's lowest water.
- *A probe is not counted* where the move was first seen after the plugin had asked for warmer water than it.
- *Circuit 2's pump on EMS-ESP:* where a module reports 0 while its pump is off, the pump is tried once before circuit 2 is given back, on the
  modules whose pump command carries no setpoint (IPM, MMPLUS). The pump is judged by its own report; the setpoint is
  repeated as circuit 1's.
- *Layout 6 has the field for the excess on EMS-ESP only.*
- *The refusals' texts:* the OpenTherm gateway needs the repaired firmware **and** a later plugin version, and `AA=8` is not asked for before then;
  a circuit the boiler's control unit runs is entered as "Controlled by other automation".

## Where the owner's decisions and the publications differ

| Decision | The publications | What the plan does |
|---|---|---|
| An unknown room does not count (3, 9) | divided; against leaving many rooms out at once | the owner's decision, with a repair (Q1) |
| Nothing known of a circuit: the main curve (15) | makers set a fixed temperature for it | the decision, with the field "Water temperature needed" offered; an undeclared floor without a mixer would get the radiators' water, which is why the form asks |
| The first wish not to cut radiators that need 55 °C (16) | none allows a floor without a mixer more than its limit | the owner's later choice: today's limit |
| A constant excess before a fixed valve (17) | asked for at the greatest need; silent on mild weather | replaced by the owner's answer to Q5 |
| A separator: only a text (20) | Viessmann and others put a sensor behind it | the decision; control by a sensor is an item of its own |

On how to tell the boiler's lowest water from another controller (4) and on points 1, 13, 24 to 26 and 28 to 30, on how the work is done, the publications are silent. The others agree.

## The field for the excess

The owner, 2026-12-24: the excess is a setting with a short text, not a rule written down by the type of
the valve; the user sets it freely.

- **Name:** "Excess of the boiler's water" (Polish: "Zapas temperatury wody z kotła").
- **Its text, one sentence:** "How much warmer the boiler's water should be than the water after the mixer:
  usually 5 to 10 °C for a motor-driven mixer, 10 to 15 °C for a fixed thermostatic valve."
  (The owner, 2026-12-24, after the plan's critic: the makers' factory values are 0, 5, 5, 8, 10, 10, 10
  and 20 K for a motor-driven mixer, 10 to 15 K for a fixed valve; part 13, rows 22, 24, 37.)
- **Range** 0 to 20 K; **at first** 5 K before a motor-driven mixer, 10 K before a fixed valve ([After the approval](#after-the-approval)).
- **Its price:** a fixed valve that lets in little hot water may leave the floor too cool on the coldest days at 10 too. So the text
  names that valve and its 10 to 15.
- **Houses that run already:** behind a mixer the plugin runs the field shows 5, as today. Behind a fixed
  valve, or a mixer of another controller, the excess is added only once the user gives the circuit water of
  its own.

### Why 10 K is the usual value before a fixed valve

Layout 4. The decision of 2026-10-14 was considered again; **the owner chose the curve + a constant excess** ("rather b", 2026-12-24; row 2 below, option a of Q5), and
later that day made its 10 K the value the field's text names, not one the plugin sets.

- **Then:** the boiler follows its curve, the valve standing open when the water is at or below its
  setting; nothing is added. Before that the plugin kept the water at the setting + 5 K.
- **The makers:** the water before such a valve should be 10 to 15 K above the floor's (Multibeton,
  Rossweiner; Grant and Honeywell at least 10, Uponor at least 15). Three makers name too cool water
  before the valve as a cause of a floor that does not warm up (part 12, rows 17, 73 to 76).
- **What they do not say:** whether that holds in mild weather too. A fixed valve is set for the coldest
  day; on a mild day the floor needs less. Wittigsthal alone ties its 15 K to the greatest need, and calls one
  setting for the whole year "not favourable" between the seasons (its FB-fix sheet, 06/2013, pp. 4, 5).

| | Only the floor heats | In mild weather | On the coldest days |
|---|---|---|---|
| row 1 | the floor's own curve, nothing added (as decided in October) | the coolest water | the valve may not reach its setting: the case the makers warn of |
| **row 2** | **the floor's own curve + the excess**, here 10 K | warmer than the floor needs; how much depends on what the set mixes in: [Q5](#q5-the-excess-before-a-fixed-valve) | the makers' 10 K above the setting |
| row 3 | always the setting + 10 to 15 K | warmer than today: the boiler condenses less | the makers' 10 to 15 K |

**Why row 2.** On the coldest days, for which the makers give their figure, it gives what they ask for;
on mild days it heats the water less than row 3 does. Made-up numbers, a valve set to 40 °C, a floor curve
of 26 °C at +10 and 40 at −10: row 2 gives 36 and 50 °C, row 3 gives 50 °C all the time, row 1 gives 26 and 40.

## Facts

Facts about the plugin and the devices, not proposals.

### The plugin today

Read on `qas` eeacfb13; paths under `custom_components/vtherm_smart_boiler/`.

1. **The choice of water** exists only beside a mixing valve the plugin runs (`core/controller.py`,
   `_claims`): the main curve while its rooms claim it or nobody claims anything, and the highest need of
   the mixed circuits that claim. Elsewhere the main curve always applies.
2. **A room calls** by an order, not by any of several signs (`core/demand.py`, `zone_wants_heat`): in a
   heating mode VT's "device active" alone decides wherever VT gives it, and every VT we support does. The
   opening and the duty are read only without it.
3. **An unknown room** that is not solely on mixed circuits renews the main curve's claim at once and
   without an end (`_follow_claims`). One solely on mixed circuits does not call.
4. **The hold** is 1800 s or two cycles (`CLAIM_HOLD_S`, `CLAIM_CYCLES`), kept in memory only. "Stopped", a
   boiler fault, the outdoor cut-off, control off and a hand-back end it at once.
5. **The ramp** (`_ramp`) is a user's setting, 0.1 to 10 K a minute, 1 by default. The first setpoint of a
   session has none. The setpoint goes on being worked out while heating is off.
6. **An upper cap always beats a need** (`core/limits.py`, `limit_flow`). The cap is the lowest "Highest water
   temperature" of the circuits fed straight, 70 °C without one. An unmixed floor without its highest water,
   or with the floor question unanswered, blocks control.
7. **More than one circuit fed straight, or any "Mixed through the boiler", blocks control**
   (`control_config.py`, `_circuit_blockers`).
8. **A circuit of another controller** starts the boiler by itself, through its entity or its rooms, and holds
   the water at or above "Water temperature needed", entered or read from an entity
   (`core/circuit_requests.py`). The main curve still applies beside it. The form tells the user to leave
   the need empty for a floor behind a mixer.
9. **A fixed valve's circuit** has its setting ("Fixed temperature"); it tells the rooms what water they get
   and sets nothing for the boiler.
10. **Rooms and emitters:** a room is "radiator" where nothing is marked, "underfloor" or "convector"; one
    thermostat over a radiator and a floor has one mark.
11. **A steady read-back above the request** has no class of its own (`core/guards.py`, `classify`): it is taken
    for another controller. Only one below it is known as the boiler's limit.
12. **Only the first circuit is written and read back** (`transport/writers.py`, `core/signals.py`).

### What a call means in VT

| The room's device | VT says "active" | Without a break? |
|---|---|---|
| Relay (most floors) | while the relay is on | no: off in the off part of every cycle |
| Valve | above its closed position, however little | yes |
| Climate, plain | while the device's own action is neither idle nor off | as the device decides |
| Climate with direct valve control | while the head is not idle **and** a valve is open | as the device decides |

VT's action ("heating") and its count for the boiler look, in the last kind, at the valves alone (13.0.0,
`thermostat_climate_valve.py`). An unavailable device looks like one that does not call, not like an unknown
one. Before the code, the step checks this in every VT the plugin supports.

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
| EMS-ESP | `selflowtemp`, lapses in about a minute; 0 means "heating off" **[V]** | a mixer module's set flow temperature, writable for MM10, IPM and MMPLUS **[V, 3.8.6]**; how long it holds: no maker says; its control unit writes over it (EMS-ESP's developer, [discussion 958](https://github.com/emsesp/EMS-ESP32/discussions/958)) | the same entity: the module's own report **[V, 3.9.1]** |
| A writable entity the user picks | by the user's answers | a second entity, by the user's answers | what the user picks |
| The relay | no water temperature exists | — | — |

When `opentherm_gw` unloads, it sends `CS=0` and `C2=0`, not `CH=1` or `H2=1` **[V, HA]**.

## Tests

Positive, and negative at every input boundary, each asserted at control's level: nothing wrong written to
the boiler, a blocker or a hand-back where needed, a clear message. The list is completed for each step
before its code.

| Rule | Positive | Negative |
|---|---|---|
| R1 | each kind of thermostat; "idle" with an open valve; a room on two circuits | an unknown room, all unknown, an unavailable device, cooling, "Stopped" |
| R2 | a curve or a fixed value for each type; clearing it brings today's behaviour back, value for value | a value that is no number, out of range, of a circuit removed; a shared circuit with no floor room |
| R3 | each row of the layouts' table; three groups; nobody calls | an excess of the wrong type, missing or out of range; a need without a value |
| R4 | the cap with each combination of callers | no highest water; the question unanswered; the lowest above the highest |
| R5 | the hold by time and by cycles; the first water after a pause | the clock set back; a cycle that is no number; a settings save within the hold |
| R6 | water held above the request; the order of circuit 2's messages on and back | ID 3 unanswered; a refused ID 8; the read-back missing; a restart in the middle |
| R8 | who holds the water in each case of R1 | a room renamed or removed while it holds it |

Every existing test of layouts without water of their own stays as it is, but for the guard's: `tests/core/test_guards.py` asserts today's reaction to a second and third 0
within an hour and to a steady warmer value, which R6.4 and Q2 change on purpose. One test asserts that rooms choose
nothing without a mixing valve (`tests/core/test_controller_mixing.py`); it stays true there, and gets its
counterpart.

Added after the critics:

- **After the update:** each house of the table in [What is built](#what-is-built), its repair unanswered, answered, answered
  with wrong values; a stored need and a stored curve that must switch nothing on; back to the older version and forward
  again.
- **The boiler's start:** no sign of R1 changes it, in any layout.
- **Failures:** one room silent, a group silent, each for longer and shorter than 10 minutes
  (its call ends at once, the water changes after the hold, the repair comes after the 10 minutes); a room marked "Outside the boiler on purpose" silent: no repair; a head, a
  valve and a relay unavailable, the last applied share above 0: the room does not call; VT reloaded;
  the read-back lost while water is held above the request.
- **The probe of Q2:** in each of its three places, and with the day's repeated write already spent; followed and confirmed by the return; followed, but the request is shown on the return; not followed;
  the read-back 0 during it, at its end, and for longer than 5 minutes; unknown at its end and to the end of the 5 minutes: no hand-back; hot water in the middle; heating called off in the
  middle: "off" in that step, also where it is a setpoint of 0; "off" after a lowest water was found; read-back + 2 °C exactly at the highest water and above it; a boiler that rounds to whole degrees;
  a value that lapses in a minute; ESPHome and the gateway: no probe; a lowest water that moves by just under and just over 2 °C, slowly over a day, above the highest water, and a fourth larger move in 24 hours; a hand-back, a settings save and a restart in the middle: the probe's value is neither left nor stored.
- **A setpoint of 0** (R6.4): for one step, 20 seconds, just under and just over 2 minutes; twice and four times in an hour, twice in a day; every minute without end; sent again, with heating on/off, on a device that holds its value; during a rewrite that waits; during
  hot water; with 0 the value from before the plugin, and a short 0 that must not become it; 0 changing with another foreign value; heating on/off read as 0: judged as today.
- **Another controller:** one that really holds a value below the floor's highest water, steady or moving; one above it; one that writes again after a probe
  that was followed.
- **Water and limits:** a need beside own water; own water below the lowest or above the highest; only the second straight
  circuit without its highest water.
- **The repair:** answered in part; its circuit removed meanwhile; opened twice.
- **Layout 6:** each refused connection names its own reason; on EMS-ESP: the question of the control unit unanswered or answered "yes"; a module that keeps its old value, one written over at once and one every few minutes, one that reports late, nothing or 0: circuit 2 alone given back, circuit 1 unchanged; the pump never sent before the setpoint is read back; the boiler's water never below circuit 2's + the excess; a room calls while VT does not; VT calls while no known room does; Home Assistant stopped in the middle.
- **The excess of Q5:** a flat curve, "full" at or under 20 °C, a valve set below the curve.
- **The page's commands:** a choice of water for a circuit that does not exist, of a wrong kind, out of range.

**The simulator is a hint, not proof** (the owner, 2026-12-24): its houses are typical ones, and no comparison with a
measured house was found. It compares rules, not absolute figures. For information, not as a condition: it could be set
beside published measurements (Klemke 2016), and a rule should do well in several houses.

**What is measured** (the owner, 2026-12-24): for how many hours the floor gets its own water, and how long rooms with
radiators take to warm up after a setback. A trial counts only if it holds hours in which only the floor heats. The
starts are a check that nothing gets worse: over 24 hours at +8 and at −5 °C at most 1.10 times today's, or at most 6 an
hour with a median burn of 10 minutes; no room's mean more than 0.3 K colder, no floor room warmer by more than 0.3 K.
No publication gives an agreed pass mark.

## Steps

**One release holds the whole of W32**, in 0.3: pieces 5 to 10 reach `qas` only when no other release goes out before W32 is whole, and J4 runs once, on the whole, before that release (the owner,
2026-12-24). The pieces below are how the code is built.

1. ✅ **What the user sees** (R8) in houses that have the choice already (3, 7). Control unchanged.
2. ✅ **The simulator:** a mixer in its many-day runs, two circuits with their own pumps, a fixed valve that is not perfect, a
   boiler that holds its lowest water, the wait after a falling setpoint, setbacks, sun in single rooms, each room's own
   cycle, cycles left out.
3. ✅ **The rules in `core/`**, reached by the simulator alone: who counts, the hold, the highest wins, the excess, the limits. No
   setting leads to them, so a release made meanwhile behaves as before.
4. ✅ **The trial:** Q3 and Q5 compared. 🔒 Results: [After the approval](#after-the-approval). Nothing of control changes for a user before it.
5. ✅ **Layouts 3 and 7** take the rules, and the excess becomes a field.
6. ✅ **What the read-back means:** a setpoint of 0 (R6.4), then water held above the request (R6.2), the probe of Q2.
7. ✅ **Two circuits fed straight** (2, 12, 13): each one's limit checked, the choice of water, the repair; only here is the refusal lifted.
8. ✅ **A circuit of another controller** (5): the mixer's question, its water, its limit, its repair.
9. ✅ **Layout 4**, then **layout 1**.
10. ✅ **Layout 6** on ESPHome, then on EMS-ESP without the boiler's control unit, with its repair; every other connection refused with its reason. A part of the board's item CH2.
11. 🔒 J4 on the owner's word, the release, then the owner's boiler.

## J4 impact

To be completed with each step. MV1 to MV8 (`devenv/j4/mixing.py`) run the choice of water, E7
(`devenv/j4/run.py`) the need of another controller's circuit, U1 and U2 (`devenv/j4/paths.py`) layout 1 in
the settings, without a curve of the floor's own. No scenario today has layout 2, 4 or 6, or a second
OpenTherm setpoint. MV1 to MV8 hold a 30-minute claim in their code (`CLAIM_HOLD_S`), so a shorter hold for
a mixing valve changes them. J4's rooms are on/off valves, so the idle head of R1 is covered by tests alone.
D5 (`devenv/j4/run.py`) drops the gateway's setpoint three times within an hour and expects the third to end control: on a stand-alone gateway it reads 0, so with R6.4 it takes a fourth, and the
scenario changes. D3 and D4 force a warmer setpoint on the gateway, where no probe is made: they must pass unchanged. No scenario has a boiler with a lowest water of its own.

## What this changes in earlier decisions

Each was confirmed by the owner with the approval (2026-12-24):

- **2026-10-14, nothing added for a mixer:** the field for the excess also behind a mixer of
  another controller and before a fixed valve (R3.2). A need for a load without a mixer stays exact.
- **2026-12-09, the excess fixed at 5 K:** 5 K stays as the first value, the user may change it (R3.2).
- **2026-12-09, the hold of 30 minutes or two cycles:** 15 minutes or one cycle, after the simulator (R5.1).
- **`scope.md` §5, "one direct circuit", and its line on a circuit controlled through the boiler
  ("+ mixing margin"):** layouts 2 and 6 are allowed, and the boiler adds its excess itself (on EMS-ESP the plugin does).
- **An unknown room holds the warmer water** beside a mixing valve (today's rule): it does not count (R1, Q1).
- **2026-09-27, another steady value is written over once, then control is given back:** one probe comes between the two, for a warmer value
  only (R6.2, Q2).
- **2026-09-27, any other value held for two steps is another controller:** not a 0 of less than 2 minutes (R6.4).
- **2026-09-27, answer E, a second unexplained fall-back within an hour is another controller:** for a short 0 it is the fourth (R6.4). `scope.md` §7 changes with it.
- **"Ignored from the start" after three attempts:** a warmer value gets the probe first (Q2).
- **2026-11-17, starts as the mark of a good result:** now only a check that nothing gets worse.
- **0.3 changes nothing in control** (the board, `plan-0.3.md`): with this item it does. Both are changed once
  the plan is approved.

## Out of scope

- **When the boiler heats:** VT's.
- **Holding a burn or delaying a start** (W2, W5): planned apart.
- **Driving a circuit's pump or a three-point actuator** (W14's rest).
- **Holding the water at a separator's sensor** (layout 9): an item of its own.
