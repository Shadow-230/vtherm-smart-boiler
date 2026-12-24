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
5. The plan's critic — only after 4.
6. Corrections, then 🔒 the owner's approval, then the code, by [the steps](#steps).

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

**Nothing changes in a house until its user gives a circuit, or the floor rooms on a shared circuit,
water of their own.** Without it the main curve serves them, as today. So no separate on/off switch
is needed: entering the floor's curve switches the choice on, clearing it switches it off. Houses with a
mixing valve the plugin runs have the choice already; step 1 corrects a few details there.

**When** the boiler heats stays VT's decision (principle 12).

### Set against today

| Element | Today | With this plan |
|---|---|---|
| The highest need among those who call wins | works beside a mixing valve the plugin runs (layouts 3, 7) | every layout with a water temperature |
| A curve of its own | the main curve; one more for each circuit behind a valve the plugin runs | any circuit, and the floor rooms on a shared one |
| Two circuits fed straight from the boiler (2) | control refused | works |
| A second circuit the boiler mixes (6) | control refused | works where the boiler and the gateway allow it; last step |
| A circuit of another controller (5) | can only raise the water | alone, it gets its own water, also cooler than the main curve |
| A floor behind a fixed thermostatic valve (4) | the main curve always | its own curve while only it calls |
| A radiator whose head says "idle" with its valve open | does not call | calls, as VT counts it |
| The hold after the last call | 30 minutes or two VT cycles, in 3 and 7 only | 15 minutes or one VT cycle, in every layout, once the simulator has compared the two |
| 1 K a minute | the user's setting | the same |
| The floor's highest water | caps the boiler's water always | the same |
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

- **A room calls** while VT says that its device is active, **or VT's own action for it is "heating"**.
  The first is today's reading; the second is new.
- **Why the second:** with VT's direct valve control a radiator's head may report "idle" while its
  valve stands open. VT then counts the room for the boiler, the plugin does not. Today that does no
  harm; once the water follows the rooms, such a radiator would get the floor's water.
- **A circuit of another controller** calls also while its entity "Circuit asks for heat" is on.
- **A room whose state is not known** stays as today: it counts as calling, unless it hangs only on
  circuits with their own water. So the doubt falls on the warmer side.
- **A room fed by two circuits** calls for both, as today: VT does not tell which device is on.
- **An emitter without a thermostat**, or one marked "Outside the boiler on purpose", never calls. It
  gets the water the others get, as today.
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
- A group without water of its own takes the main curve.
- All curves read the same outdoor temperature, as today.

*Source:* measured in German houses with heat pumps: at −10 °C outdoors floors ran at 31 to 45 °C,
mostly about 35, radiators at 39 to 56 °C (Fraunhofer ISE 2025,
[part 05](../reviews/2026-12-24-heating-water/05-curves.md)). Makers give each circuit its own curve:
Buderus RC310 starts from 45 °C for a floor and 75 °C for radiators at −10 °C.

### R3. From the groups' water to the boiler's water

1. **The highest wins:** of the groups that heat now, the one with the warmest water sets the boiler's.
2. **Behind a mixer the circuit's excess is added, once.** The excess is
   [a field of the circuit](#the-field-for-the-excess), 0 to 20 K, 5 at first. The plugin never picks it by
   the type of the valve; the field's text tells what each type usually needs.
3. **Which circuits have the field:**

| The circuit | The field | Against today |
|---|---|---|
| Behind a motor-driven mixer the plugin runs (3, 7) | yes | 5 K stays, and can now be changed |
| Behind a motor-driven mixer another controller runs (5) | yes, once the user says that it has a mixer (R4.4) | new: today nothing is added |
| Behind a fixed thermostatic valve (4) | yes | new: today nothing is added |
| Mixed by the boiler (6) | no: the boiler adds its own | new |
| Without a mixer (1, 2, 12, 13) | no | the same |

4. **When nobody calls**, the water waits at the main curve, as today. Where no circuit takes the main
   curve (7), it waits at the highest of the circuits' own waters instead.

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
   not, and one with only a pump may get the radiators' water with no limit. Without a mixer it is to
   be entered as "straight from the boiler".

*Source for 1:* at most 55 °C at the pipes, 45 °C in mastic asphalt (IMI Heimeier Multibox); the maker of
the covering goes first (Wavin) ([part 10](../reviews/2026-12-24-heating-water/10-floor-and-comfort.md),
Q7.1). No source allows more because a valve is said to be closed. *For 2:*
[part 09](../reviews/2026-12-24-heating-water/09-boiler-limits.md), Q6.5: asked for less than 30 °C, one
boiler gives 30 °C, nothing, or its highest water, by its own setting. *For 3:* the draft of EN 1264-4
and makers alike (part 10, Q7.2).

### R5. From one group's water to another's

1. **The hold:** a group counts as heating for **15 minutes after its last call, or one VT cycle of its
   slowest room where that is longer** (the owner, 2026-12-24). It bridges the off part of each cycle of a
   relay room, in which the room does not call at all. Today, in 3 and 7, it is 30 minutes or two cycles;
   that stays there until the simulator has compared the two: how long the water is too warm, and how
   often the burner goes out.
2. **A rise starts at once, a fall after the hold.** Both by the user's setting "Setpoint ramp",
   1 K a minute by default, as today.
3. **When heating starts after a pause, the water starts at the calling group's own temperature.** New:
   today it starts from the main curve and falls by 1 K a minute, so a floor that calls alone is first
   sent the radiators' water.

*Source:* that water must change more slowly than valves is said often
([part 04](../reviews/2026-12-24-heating-water/04-no-jumping.md)). How long a call must last, and how
many changes a day are too many: no source.

*A decision considered again.* The 30 minutes of 2026-12-09 were provisional: two common cycles of 10 to
15 minutes. For central heating by gas or oil VT advises cycles of 30 to 60 minutes; two of them hold the
warmer water for one to two hours after one short call. One cycle covers every gap as long as each cycle
has an on part; when a room leaves out a whole cycle, the water may fall and rise again. The 15 minutes
are about the time a boiler waits before it lights again (below). To look at with it: today the cycles of
rooms with a regulated valve count too, though such a room calls without a break.

*What to expect:* when the setpoint falls below the water in the boiler, the burner goes out, the pump
mostly runs on, and the boiler waits before it lights again: 16.5 minutes at a target of 30 °C with
Vaillant's factory setting ([part 08](../reviews/2026-12-24-heating-water/08-boiler-starts.md), Q6.2).
This is no fault.

### R6. Sending it

1. **One setpoint** (every layout but 6): written, repeated and given back as today.
2. **The boiler may hold more than it is asked for.** New: water held steadily above a low request is
   taken for the boiler's own lowest water, and the user is told to raise "Lowest water temperature".
   Today the plugin takes it for another controller and gives control back. Cooler water, asked for
   more often, would make that common.
3. **Two setpoints** (6): circuit 1 as today; the floor's own water goes to circuit 2, without an excess.
   - Each circuit's enable bit follows its own rooms.
   - Switching on: first the setpoint, then the enable bit. Giving back: the lowest water, the enable
     bit on, then the release — the order the plugin has for circuit 1.
   - Control of circuit 2 is refused, with the reason, unless the boiler says that it has one (ID 3),
     the value can be read back, and it lapses or can be given back when Home Assistant stops.

*Source:* the OpenTherm specification 2.2; for a boiler that adds the excess itself: Siemens RVA63,
De Dietrich AD290, Remeha c-Mix ([part 14](../reviews/2026-12-24-heating-water/14-opentherm.md), Q11.4).
For the order of switching a second circuit there is no source; the plugin's own order for circuit 1 is
taken over.

### R7. When something fails

All of it as today; no new rule is needed:

- **The outdoor temperature is lost:** the plugin's own order of replacements, for every curve.
- **One room is not known:** R1. **All rooms, or VT's own call, are not known:** there is no water to
  choose; heating stops or control is given back.
- **The boiler is called while no known room calls:** the holds that still run decide, then the main
  curve. This is no fault: under VT's power threshold it happens in every cycle.
- **A restart of Home Assistant or a reload of VT:** the holds are not kept, the rooms are unknown at
  first, so the warmer water comes for as long as the hold (R5.1).
- **The link to the boiler is lost:** as today.

*Source for the first:* no maker read stops the heating for it: Danfoss, Viessmann and tekmar take 0 °C,
Buderus the coldest value, Samson a fixed water of 50 °C
([part 11](../reviews/2026-12-24-heating-water/11-failures.md), Q9.3).

### R8. What the user sees

New: today nothing tells whose water the boiler gives.

1. The page and Control state name **the group and the rooms that hold the water** now, also when it is
   the hold after a call, an unknown room, or nobody.
2. The curve card shows each group's curve and marks the one in use. Today it shows the main curve as
   the one in force also when only a mixed floor calls.
3. Advice about "the curve", the lowest water and long burns names the group it speaks of, and judges it
   by the hours when that group's water was given.
4. The alarm "circuit's water too hot" names its circuit.

### Each layout

"Own water" is the floor's, from R2; "the higher" is the higher of it and the radiators' curve.

| # | Only the floor heats | Both heat | State | Source |
|---|---|---|---|---|
| 3 | own water + the excess | the higher | works today | Siemens, Viessmann, Buderus: part 12 |
| 7 | own water + the excess | the highest of all, each with its excess | works today | Viessmann, Siemens: part 13 |
| 2 | own water | the higher, up to the floor's highest | new: control is refused today | Siemens, Buderus, Lochinvar: part 12 |
| 5 | own water, + the excess where it has a mixer | the higher | changed: today it only raises | Siemens, Samson: part 13 |
| 4 | own water + the excess, up to the valve's setting + the excess | the higher | changed: today the main curve | Multibeton, Rossweiner, Uponor: part 12 |
| 9 | as the circuits behind it ask | the same | as those circuits | Viessmann, Wolf, Buderus: part 07 |
| 12 | own water, entered with the exchanger's difference in it: 2 to 6 K, up to 20 in ready-made sets | the higher, up to the floor's highest | new, as 2 | Caleffi, OEG: part 13 |
| 13 | own water | the higher, up to the floor's highest | new, as 2 | Intergas: parts 01, 14 |
| 1 | own water, where the floor rooms were given one | the main curve | new; without it as today | no source for a floor that cannot be shut: part 12 |
| 6 | circuit 2: own water; the boiler adds its excess | each circuit its own; the boiler makes the higher | new: control is refused today | Siemens, De Dietrich, Remeha: parts 13, 14 |
| 1b, 10, 11 | the main curve | the main curve | as today | parts 07, 12, 13 |
| 8 | no water temperature exists | — | as today | part 13 |
| 14 | control refused | — | as today | part 13 |

- **1b, 10 and 11 look the same to the plugin as 1.** The guide says not to give the floor a curve of its
  own there: a loop behind a return limiter needs the water its valve was chosen for (1b), a floor on the
  radiators' return has water only while they do (10), and behind a mixer set by hand cooler boiler water
  cools the floor too (11).
- **9:** makers hold the temperature at a sensor in or after the separator. The plugin holds the boiler's
  own, as today. Holding it at the separator is a control loop of its own; it is a separate item, not
  this one.
- **13:** the makers' own control gives the water of the circuit the valve feeds now. The plugin does not
  see the valve; the floor is safe, as its highest water caps it.
- **14:** what an outside setpoint does to a circuit the boiler runs alone differs by maker: a lower bound
  at Siemens, Buderus and Viessmann, a priority at Wolf. For OpenTherm nothing is known.

### An example

Layout 3, made-up numbers: the floor's curve gives 33 °C, the radiators' 48 °C, the excess is 5 K.

- Only the floor heats: the boiler gives 38 °C.
- The radiators join: the water rises to 48 °C in 10 minutes, and the mixer still holds the floor at 33.
- The radiators stop calling: the water stays for 15 minutes, or one VT cycle where that is longer, then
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
- **A sensitive floor covering:** the Danish flooring trade asks for at most 5 K of change a day under
  coverings, without a measurement behind it (part 10, Q7.1). Who has one gives the floor no water of its
  own, or a curve close to the radiators'.

## The field for the excess

The owner, 2026-12-24: the excess is a setting with a short text, not a rule written down by the type of
the valve; the user sets it freely.

- **Name:** "Excess of the boiler's water" (Polish: "Zapas temperatury wody z kotła").
- **Its text, one sentence:** "How much warmer the boiler's water should be than the water after the mixer:
  usually 5 to 10 °C for a motor-driven mixer, 10 to 15 °C for a fixed thermostatic valve."
  (The owner, 2026-12-24, after the plan's critic: the makers' factory values are 0, 5, 5, 8, 10, 10, 10
  and 20 K for a motor-driven mixer, 10 to 15 K for a fixed valve; part 13, rows 22, 24, 37.)
- **Range** 0 to 20 K; **at first** 5 K, whatever the valve.
- **Its price:** who has a fixed valve and leaves 5 may have too cool a floor on the coldest days. So the text
  names that valve.
- **Houses that run already:** behind a mixer the plugin runs the field shows 5, as today. Behind a fixed
  valve, or a mixer of another controller, the excess is added only once the user gives the circuit water of
  its own.

### Why 10 K is the usual value before a fixed valve

Layout 4. The decision of 2026-10-14 was considered again; **the owner chose b** ("rather b", 2026-12-24), and
later that day made its 10 K the value the field's text names, not one the plugin sets.

- **Then:** the boiler follows its curve, the valve standing open when the water is at or below its
  setting; nothing is added. Before that the plugin kept the water at the setting + 5 K.
- **The makers:** the water before such a valve should be 10 to 15 K above the floor's (Multibeton,
  Rossweiner; Grant and Honeywell at least 10, Uponor at least 15). Three makers name too cool water
  before the valve as a cause of a floor that does not warm up (part 12, rows 17, 73 to 76).
- **What they do not say:** whether that holds in mild weather too. A fixed valve is set for the coldest
  day; on a mild day the floor needs less.

| | Only the floor heats | In mild weather | On the coldest days |
|---|---|---|---|
| a | the floor's own curve, nothing added (as decided) | the coolest water | the valve may not reach its setting: the case the makers warn of |
| **b** | **the floor's own curve + the excess**, here 10 K | close to today's, or cooler | the makers' 10 K above the setting |
| c | always the setting + 10 to 15 K | warmer than today: the boiler condenses less | the makers' 10 to 15 K |

**Why b.** On the coldest days, for which the makers give their figure, it gives what they ask for;
on mild days it does not heat the water without need. Made-up numbers, a valve set to 40 °C, a floor curve
of 26 °C at +10 and 40 at −10: b gives 36 and 50 °C, c gives 50 °C all the time, a gives 26 and 40.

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
   boiler fault, control off and a hand-back end it at once.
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
| EMS-ESP | `selflowtemp`, lapses in about a minute; 0 means "heating off" **[V]** | a mixer module's set flow temperature, writable for MM10, IPM and MMPLUS **[V, 3.8.6]**; how long it holds **[A]** | the same entity |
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

Every existing test of layouts without water of their own stays as it is. One asserts that rooms choose
nothing without a mixing valve (`tests/core/test_controller_mixing.py`); it stays true there, and gets its
counterpart.

**The mark of a good result** is the owner's of 2026-11-17, taken against today's control instead of the
boiler's own: over 24 hours at +8 and at −5 °C at most 1.10 times the starts, or at most 6 an hour with a
median burn of 10 minutes; no room's mean more than 0.3 K colder. Added here: no floor room warmer than
today by more than 0.3 K.

## Steps

One pull request each, with its tests, its documents in both languages and its changelog item.

1. **What the user sees** (R8) for the houses that have the choice already (3, 7), and the corrections
   there: the idle head (R1), the first water after a pause (R5.3), the excess as a field (R3.2),
   layout 7 with nobody calling (R3.4).
2. **The simulator** learns a mixer in its many-day runs, two circuits with their own pumps, a fixed valve, a
   boiler that holds its lowest water, and the wait after a falling setpoint.
3. **The rule for circuits with water of their own:** layouts 2, 5, 12, 13; the question about the mixer
   (R4.4); water held above the request (R6.2). Tried in the simulator against today's control, the two
   holds of R5.1 side by side. 🔒 Results.
4. **Layout 4**, with the field for the excess.
5. **Layout 1:** the floor rooms' own curve on a shared circuit.
6. **Layout 6:** the gateways first, then ESPHome; EMS-ESP only once it is known how long a mixer module
   holds its value. This is the board's item CH2. It is the largest step.
7. 🔒 J4 on the owner's word, then the owner's boiler.

## J4 impact

To be completed with each step. MV1 to MV8 (`devenv/j4/mixing.py`) run the choice of water, E7
(`devenv/j4/run.py`) the need of another controller's circuit, U1 and U2 (`devenv/j4/paths.py`) layout 1 in
the settings, without a curve of the floor's own. No scenario today has layout 2, 4 or 6, or a second
OpenTherm setpoint. J4's rooms are on/off valves, so the idle head of R1 is covered by tests alone.

## What this changes in earlier decisions

Each is the owner's to confirm with the approval:

- **2026-10-14, nothing added for a mixer:** the field for the excess also behind a mixer of
  another controller and before a fixed valve (R3.2). A need for a load without a mixer stays exact.
- **2026-12-09, the excess fixed at 5 K:** 5 K stays as the first value, the user may change it (R3.2).
- **2026-12-09, the hold of 30 minutes or two cycles:** 15 minutes or one cycle, after the simulator (R5.1).
- **`scope.md` §5, "one direct circuit", and its line on a circuit controlled through the boiler
  ("+ mixing margin"):** layouts 2 and 6 are allowed, and the boiler adds its excess itself.
- **0.3 changes nothing in control** (the board, `plan-0.3.md`): with this item it does. Both are changed once
  the plan is approved.

## Out of scope

- **When the boiler heats:** VT's.
- **Holding a burn or delaying a start** (W2, W5): planned apart.
- **Driving a circuit's pump or a three-point actuator** (W14's rest).
- **Holding the water at a separator's sensor** (layout 9): an item of its own.
