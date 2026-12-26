# The publications on the heating water, 2026-12-24

What publications say on one question: which water a boiler should give when radiators, floors and
other emitters share it. It is the ground of
[plan W32](../../plans/plan-w32-water-by-callers.md). History, kept as written, in English only.
It reports what others found; it decides nothing for the plugin.

## How it was made

**Nothing here was measured or simulated for this project.** "Measured" and "simulated" say what the
authors of a publication did. 16 readers each took a part of [the questions](#the-questions) and
collected findings from scientific papers, reports, standards, patents and makers' documents. 16 other
readers then opened the sources and checked every finding. The places most depends on were read a
third time.

| Result of the check | Findings |
|---|---|
| confirmed: the source says so | 1325 |
| corrected: the source says something else, or less, or under a condition that was left out | 345 |
| second-hand: known only through another text | 34 |
| not supported by the source | 17 |
| not openable | 1 |
| **all** | **1722** |

"Confirmed" means that the source says it, not that it is proven. So each statement below ends with
its kind:

- *(measured)*: in houses, buildings or a laboratory;
- *(simulated)*: calculated by the authors;
- *(stated)*: said by a maker, a standard or an author who shows no measurement;
- *(no answer)*: nothing was found.

## The parts

| Part | Subject | Questions |
|---|---|---|
| [01](01-what-decides.md) | What decides the water's temperature | Q1 |
| [02](02-signs-of-need.md) | Signs of need, and whose need sets the water | Q2.1, Q2.4 to Q2.6, Q2.10 |
| [03](03-valve-opening.md) | What an open valve says | Q2.2, Q2.3, Q2.7, Q2.9 |
| [04](04-no-jumping.md) | Protection from constant jumping | Q3 |
| [05](05-curves.md) | The curves of the emitters | Q4.1 to Q4.4 |
| [06](06-warm-up-hot-water-rooms.md) | Warm-up, hot water and the rooms' controllers | Q4.5, Q4.6, Q8 |
| [07](07-hydraulics.md) | Flow and hydraulics; layouts 9, 10 and 13 | Q5, Q10 |
| [08](08-boiler-starts.md) | The boiler's starts | Q6.1 to Q6.4, Q6.8 |
| [09](09-boiler-limits.md) | The boiler's limits and the fuel | Q6.5 to Q6.7 |
| [10](10-floor-and-comfort.md) | The floor and comfort | Q7, Q2.8 |
| [11](11-failures.md) | When something fails | Q9 |
| [12](12-layouts-direct-and-mixed.md) | Layouts 1, 1b, 2, 3, 4 and 11 | Q10 |
| [13](13-layouts-boiler-mixed-and-others.md) | Layouts 5, 6, 7, 8, 12 and 14, three groups, two emitters in a room | Q10 |
| [14](14-opentherm.md) | OpenTherm | Q11.1 to Q11.8 |
| [15](15-other-interfaces.md) | EMS-ESP, ESPHome, DIYLess, a user's entity | Q11.9 |
| [16](16-proof.md) | The proof | Q12 |

Each part holds its findings with their status, the place in the source and what the source says, and
its own numbered list of sources.

## Is the room that calls, with its emitter, enough to choose the water?

**In part** ([01](01-what-decides.md), Q1.6). The emitter tells which curve to take. It does not tell
the temperature: the weather does, and the sources add what the rooms really lack.

For it:

- Boilers are sold that work so: each circuit has its own call and its own curve, and the boiler gives
  the water of the one that calls (Lochinvar, ACV, Weil-McLain). Lochinvar's is a boiler for large
  buildings. *(stated)*
- A floor and a fan coil in one room on one water: 35 °C for the floor alone, 39 to 45 °C with the fan
  coil (Atienza 2017). *(simulated)*

Against it:

- One house with the same radiators needs other water by the weather and by whether it is warming up
  (Salford 2022). *(measured)*
- 178 Dutch houses with radiators needed 53 °C on average at −10 °C, with a spread of about 9 K either
  way (Pothof 2023). *(measured, the need calculated)*
- Who does not call counts too: with neighbours cooler by 2, 4 or 6 K a flat needs 8, 17 or 26 % more
  heat (Benakopoulos 2022). *(simulated)*
- Water raised so that heated rooms never sag cost a heat pump 2 to 12 % more electricity with every
  other room set back; water led by the weather alone took 15 to 20 % less, with rooms 1.5 to 1.9 K
  cooler at worst (Hart-Davis 2024). *(simulated)*
- A call is not always a need: in one flat the bathroom called all December, because two thermostats
  had been swapped. *(measured)*

Nobody has compared, in a house with a floor and radiators, water chosen by who calls with a plain
weather curve. *(no answer)*

## The layouts

The numbers are those of the plan's table of layouts. The usual ones come first.

- **3, a floor behind a motor-driven mixer, radiators straight from the boiler**
  ([12](12-layouts-direct-and-mixed.md)). Only the floor: its water plus a fixed excess. Only the
  radiators: theirs. Both: the higher. Excess from the factory: Vaillant 0 K, Buderus 5, Viessmann 8,
  Wolf 10, Siemens 10 (a newer one 5); nobody says where the numbers come from, and it belongs to
  mixed circuits only. *(stated)* In 45 German houses with unlike emitters the radiators led in 30,
  the floor in 5, neither in 10, nearly always at one level of water (Fraunhofer 2025). *(measured)*
  In one house an excess of 5 K was smaller than the 10 K at which the boiler lit again: the floor
  stood at 22 instead of 26 °C for four hours. *(a user's report)*
- **7, all circuits behind motor-driven mixers** ([13](13-layouts-boiler-mixed-and-others.md)). The
  highest mixed water plus the excess. *(stated)*
- **6, a second circuit the boiler mixes, its temperature set from outside**
  ([13](13-layouts-boiler-mixed-and-others.md), [14](14-opentherm.md)). The boiler adds the excess
  itself, so it is not added again. Two setpoints are joined by the greatest demand (Siemens, De
  Dietrich, Remeha). *(stated)* The OpenTherm specification is silent on it; whether circuit 1 must be
  on while only circuit 2 heats, and in what order the two are switched on and given back: *(no
  answer)*.
- **14, the boiler runs its second circuit alone** ([13](13-layouts-boiler-mixed-and-others.md)). At
  Siemens, Buderus and Viessmann an outside temperature is then only a lower bound; Wolf gives the
  outside request priority from the factory. *(stated)* Over OpenTherm: *(no answer)*.
- **9, a hydraulic separator or a buffer** ([07](07-hydraulics.md)). The circuits get a mix that
  depends on the flows, so Viessmann regulates by a sensor in or after the separator, and Wolf and
  Buderus have a control of their own for it. *(stated)* What to do without that sensor: *(no
  answer)*.
- **4, a floor behind a self-acting mixer** ([12](12-layouts-direct-and-mixed.md)). The water before
  the valve must be 10 to 15 K warmer than its setting (Multibeton, Rossweiner, Uponor); Multibeton,
  Uponor and IMI list too cool boiler water as a cause of a cold floor. *(stated)*
- **2, separate circuits without a mixer** ([12](12-layouts-direct-and-mixed.md)). One calls: its own
  water. Both: the highest (Siemens, Buderus, Lochinvar), or in turns (Weil-McLain: at most 30
  minutes, the other at least 15). The floor then gets the radiators' water: Siemens pulses its pump,
  Kromschröder stops it 8 K above the highest allowed, Lochinvar asks for a mixer. *(stated)*
  Fraunhofer calls turns the more efficient way, not measured. *(stated)*
- **5, another controller runs the mixer or the pump** ([13](13-layouts-boiler-mixed-and-others.md)).
  It may tell its need by a voltage, a contact with a fixed temperature, or a bus; every maker reads
  the voltage otherwise. Where it tells nothing the water cannot be chosen. *(stated)*
- **8, an on/off boiler** ([13](13-layouts-boiler-mixed-and-others.md)). No temperature can be given,
  only the time of heating. Held around a target by the contact, it needs a sensor on the supply
  (Caleffi). *(stated)*
- **12, a floor behind a heat exchanger** ([13](13-layouts-boiler-mixed-and-others.md)). The boiler's
  side is 2 to 6 K warmer in a good exchanger, up to 20 K in ready-made sets (Caleffi, OEG).
  *(stated)*
- **13, a diverting valve** ([07](07-hydraulics.md), [14](14-opentherm.md)). One group heats at a time
  and gets its own water; Intergas sells such a kit. When both call, time decides. *(stated)*
- **11, a mixer set by hand** ([12](12-layouts-direct-and-mixed.md)). It holds a share, not a
  temperature: cooler boiler water cools the floor too (Caleffi). *(stated)*
- **10, a floor on the radiators' return** ([07](07-hydraulics.md)). The floor has water only while the
  radiators have flow; a choice by who calls: *(no answer)*.
- **1, radiators and a floor on one circuit without a mixer** ([12](12-layouts-direct-and-mixed.md)). The
  sources know one temperature for all. Lowered until one valve is nearly fully open, it took 13.5 and
  21.4 % less electricity than a usual curve, over two days with a heat pump (Tahersima 2011).
  *(simulated)* Two levels are sold only with a valve that shuts the floor off and a sensor that stops
  the burner (Intergas). *(stated)* A floor that cannot be shut, on water that changes with who calls:
  *(no answer)*.
- **1b, the floor behind a return limiter** ([12](12-layouts-direct-and-mixed.md)). The limiter watches
  the return only; IMI and Climapor ask for a supply that suits the floor. *(stated)*
- **Three or more groups:** the highest request, or turns by priority. *(stated)* **A floor and a
  radiator in one room:** the floor carries the base, the radiator comes in up to 4 K lower (Theben;
  alike ABB and Gira). *(stated)*

## What holds for all layouts

- **Signs that the water is too cool or too warm** ([02](02-signs-of-need.md),
  [03](03-valve-opening.md)). The most open valve: near its end (80 to 98 %) too cool, clearly below
  it too warm; about five separate lines of sources, one of them measured. For on/off valves the
  on-time: 60 to 80 % (Danfoss) or 90 % (Watts). An opening is no measure of heat: at the same full
  opening 90 or 35 litres an hour flowed. *(measured)* What a controller's cycle, dead band and
  smallest opening do to these signs: *(no answer)*.
- **Whose need counts** ([02](02-signs-of-need.md)). Mostly the worst supplied room. *(stated)* A room
  that never gets warm can hold the water at its highest; leaving such rooms out by itself went wrong
  once, after a power cut. *(measured, in ventilation)* An emitter that never asks: *(no answer)*.
- **Protection from jumping** ([04](04-no-jumping.md)). Slower than the valves, in small steps, with
  pauses, a range without reaction, a bounded change, an averaged signal. Pauses 5 to 60 minutes,
  steps 0.5 to 4 K, bounds of 5 K; the authors who tried ±5 K in about 1200 flats later thought ±10 K
  would do. How long a call must last before the water changes, and how many changes a day are too
  many: *(no answer)*.
- **Curves** ([05](05-curves.md)). At −10 °C outdoors floors ran at 31 to 45 °C, mostly about 35, and
  radiators at 39 to 56 °C (Fraunhofer 2025, the heat pump's supply). *(measured)* Factory curves of
  radiators are mostly too high. *(measured)*
- **Warm-up and hot water** ([06](06-warm-up-hot-water-rooms.md)). Until the thermostat was reached in
  mild weather: 73 minutes at 70 °C, 156 at 55, 292 at about 50 (Salford 2022). *(measured)* Hot water
  has priority almost everywhere. *(stated)* Which circuit gets water first after it: *(no answer)*.
- **The boiler** ([08](08-boiler-starts.md), [09](09-boiler-limits.md)). The number of starts follows
  mainly from a load below the boiler's least output. *(measured)* Whether cooler water alone lowers
  it: the sources disagree. *(simulated)* A setpoint below the water's temperature puts the burner
  out, the pump mostly runs on, and the boiler waits: 16.5 minutes at 30 °C (Vaillant's factory
  setting). The least water is a maker's setting, 10 to 40 °C; under 30 °C Intergas gives 30 °C,
  nothing or its highest, by a setting. *(stated)* Condensing gains by a cool return: 8 to 12 points
  between 55 to 60 and 35 to 38 °C. *(measured)*
- **The floor** ([10](10-floor-and-comfort.md)). At most 55 °C at the pipes, 45 in mastic asphalt; 29 °C
  on the surface, 35 at outside walls, about 27 under coverings. A safety device that works without the
  control and without power is asked for (draft EN 1264-4 and makers). The Danish flooring trade allows
  a change of the supply of 5 K a day in everyday use, the American wood trade 2.8 K of the floor.
  *(stated)* Whether warmer water may run while the floor's valve is closed, and what proves it closed:
  *(no answer)*.
- **Failures** ([11](11-failures.md)). A room's sensor lost: go on by the weather (Samson, Viessmann,
  Buderus, Worcester). The outdoor sensor lost: nobody stops the heating; some take 0 °C, some the
  coldest value, some a fixed water. *(stated)* When it is not known who calls: *(no answer)*.
- **OpenTherm and other links** ([14](14-opentherm.md), [15](15-other-interfaces.md)). The protocol sets
  no limit to how fast a setpoint moves. A gateway that falls silent may be read as a request for heat.
  An EMS boiler forgets a set temperature after 1 to 4 minutes, by users' reports. *(stated)*
- **The proof** ([16](16-proof.md)). The same house with the old and the new control by turns, compared
  over days of like weather and at the same room temperature. *(measured)* What result counts as
  passed: *(no answer)*.

## Left without an answer

1. When it is not known who calls: a warm house or a safe floor.
2. Warmer water behind a closed floor valve, and what proves it closed.
3. A floor that cannot be shut, on a circuit it shares with radiators.
4. How long a call must last before the water changes, and how many changes a day are acceptable.
5. How far, and for how long, a room may be cooler in a home.
6. What to do with an emitter that never calls.
7. When a room counts as never warm enough, and what then.
8. Which is better for two circuits without a mixer that call together: the highest water or turns.
9. One time of averaging the outdoor temperature for a floor and radiators, or two.
10. Which circuit heats first after hot water.
11. The order of switching on and giving back a second OpenTherm circuit.
12. Which result of a trial is good.

## The questions

The questions the readers were given, as plan W32 held them on 2026-12-24. The layouts they name are in
[the plan](../../plans/plan-w32-water-by-callers.md#the-layouts).

Where to look first is marked: **[S]** standards, **[M]** makers' documents, **[D]** protocol and
device documents, or a trial. Without a mark: scientific publications.

### Q1. What decides the water's temperature?

1. By what is one supply temperature chosen where unlike emitters share a boiler: by the group that
   asks, by single rooms, by the total heat asked for, by the outdoor temperature alone, or
   otherwise?
2. Does it move between fixed levels, in steps, or continuously? With what results?
3. How is the boiler's temperature chosen when several circuits ask at once?
4. When the radiators on a circuit need warmer water than the floor on it needs, or may have, what
   is given, and what does each side lose?
5. Has a boiler been run with two heating curves on **one** circuit without a mixing valve? With
   what results and risks?
6. Is it enough to know which room asks and which emitter heats it to choose the water's
   temperature, whatever the layout, so that the layout only says where that temperature is set and
   which limits hold? What speaks for it, what against it, and in which layouts or cases does it
   fail?

### Q2. Request and need

1. By which signs do published controllers tell that the water is too cool, or warmer than needed,
   for a room or a circuit? Which measurements does each sign require, with which levels, over what
   time?
2. What does an open valve say about need?
3. What do room controllers' valves do at a steady room temperature? What does a short or
   alternating opening say about a group's need, and over what time is it judged?
4. When few of a group's rooms ask, whose need sets the water?
5. How is a room treated that never reaches its temperature, whatever the water (a small emitter, a
   stuck valve, an open window)?
6. How is the need of an emitter taken into account that sends no request?
7. Which share of its heat does a radiator give at a small valve opening, and a floor loop? What
   becomes of the radiators' rooms when their valves are little open and the water gets cooler?
8. How far, and for how long, may a room be below its temperature before comfort suffers? **[S]** in
   part.
9. How do controllers treat a raised setpoint, an open window and a warm-up when they set the
   supply temperature?
10. Are there signs of need that do not depend on the room controller's own logic? With the same
    need, how much do its cycle, dead band, smallest opening and valve curve change how often and
    how far a valve opens?

### Q3. Constant jumping: how is the curve protected from it?

1. How do published controllers keep a supply temperature from jumping back and forth when the
   circuits or rooms that ask for it change?
2. Which means do they use, with which values, and how were the values chosen? (Words to search by:
   hysteresis, hold time, rate limit, filter, trim and respond, request counting.)
3. How fast may the water rise, and how fast may it fall? Is there a reason for the two to differ?
4. Does cooler water change the valves' openings enough to bring the request for warmer water back?
   If so, how is this handled?
5. How is it judged that a supply temperature is steady enough?
6. What does a change of the water's temperature cost in itself: noise, wear, comfort?

### Q4. The water of each group

1. How is the supply temperature found for a floor, for radiators, for radiators sized for cool
   water, for fan convectors and for a towel rail, against the outdoor temperature? Which starting
   curves are published?
2. How is each group's supply temperature set and checked in an existing house whose design data are
   unknown? What must its user state?
3. How is the output of an emitter converted from one water temperature to another?
4. Over what time is the outdoor temperature averaged for a floor and for radiators, and what is used
   when one boiler serves both?
5. Which water is given in a warm-up, in a setback and for frost protection, to a floor and to
   radiators?
6. How is the heating water handled during and after hot water with priority? Which circuit gets
   which water first after it?

### Q5. Flow and hydraulics

1. How does the flow divide between radiators and floor loops on one circuit, and how does that
   change as valves close?
2. What least flow does a boiler need, and what is done when only a floor takes heat?
3. What do a bypass, a hydraulic separator, a buffer and a modulating pump change in the water that
   reaches the emitters and returns to the boiler?

### Q6. The boiler

1. Does cooler water at a small load raise or lower a boiler's starts, and by how much?
2. What happens when the setpoint falls below the water's temperature at that moment: the burner, the
   pump, the wait before the next start?
3. How is a boiler protected from frequent starts when only a floor takes heat?
4. How many starts, and how short a burn, are held to be harmful or acceptable?
5. Below which supply temperature do boilers not light or not hold the water? What is done when the
   floor needs cooler water than that, and how is it seen from outside? **[M]**
6. Which boilers are harmed by a cool return or a cool supply, below which temperature, and how is
   this known of an installed boiler? **[M]** in part.
7. What does the fuel use gain from cooler water, and when does it gain nothing?
8. What can the water's temperature change in a boiler's starts when another controller decides when
   the boiler heats?

### Q7. The floor and its rooms

1. Which water and surface temperatures are allowed for heated floors, by construction? **[S]**
2. What do the standards ask of a floor on a circuit without a mixing valve, behind a self-acting
   valve, behind a boiler-run mixer, and on a circuit beside radiators? **[S]**
3. May the water be warmer while the floor's own valve or pump is closed? On what evidence that it is
   closed?
4. What must still protect the floor when the control has failed? **[S]** in part.
5. How much does a room with a heated floor overheat when warmer water runs for the radiators? What
   does the warm water left in the pipes and in the floor do afterwards?

### Q8. The rooms' own controllers

1. What does a change of supply temperature do to rooms under on/off, PI and time-proportional
   control? Do settings tuned at one water temperature still hold at another?
2. How do controllers that learn a room model take a supply temperature that changes with who asks?
3. How fast do a radiator, a convector and a floor answer such a change, the valve drive's own time
   and the water's travel time included?

### Q9. When something fails

1. What do published controllers do with a request after a restart?
2. What do they do when a room's temperature or a valve's position is lost, old, frozen or
   implausible?
3. And when the outdoor temperature is lost or implausible?
4. And when the link to the boiler is lost?
5. When it is not known who asks, which group's water is given? How are a cold house and an
   overheated floor weighed against each other?
6. In what state is a boiler with one or two circuits left when an outside control ends? **[M]**,
   **[D]**

### Q10. Each layout, on its own

For **each** of the 15 layouts, one row:

- Is it described, and by whom?
- Which water does the boiler give while only the floor heats, only the radiators, both, and none?
- What differs here from the general answers to Q1 to Q9?

And for the single layouts and cases:

- **1b:** what do the makers of return limiters ask of the supply? **[M]**
- **2:** what flows into a floor circuit without a mixer when the radiators' water runs?
- **3, 6, 7:** how much warmer than the mixed water must the boiler's be?
- **4, 11:** how much warmer than its setting must the water before the valve be, and how does the
  mixed water move when the boiler's does? **[M]**
- **5:** how does an outside controller tell a boiler which water it needs? **[M]**
- **8:** what do makers ask of an on/off boiler that feeds a floor and radiators, and of the
  boiler's own setting? **[M]**
- **9:** how does the water that leaves a separator or a buffer differ from the boiler's, and on
  which of them is the curve set?
- **10:** which supply gives the floor its water when it lives on the radiators' return?
- **12:** how much warmer must the boiler's side of the exchanger be?
- **13:** how are the turns of the circuits set, and what happens to the water at each turn?
- **Three or more groups:** how is one boiler temperature found for them?
- **Two emitters in one room:** how is the heat shared out?

### Q11. OpenTherm and the other write paths **[D]**

One setpoint:

1. How does a boiler follow a setpoint that moves by steps or by a ramp? What do the protocol and
   boiler makers ask? **[M]**
2. How is a boiler recognised that ignores, clips or raises a setpoint, and what is done then?
3. What happens when the boiler applies its own weather curve, room influence or limits to a
   setpoint from outside? **[M]**

Two setpoints (layout 6):

4. How does a boiler join the setpoints of its two circuits? Which one lights the burner?
5. What must the two enable bits say while only one circuit asks?
6. How is a second circuit recognised for certain before it is switched on? In what order are its
   setpoint and its enable bit sent, so that a floor never starts without a temperature?
7. How do boilers, not the gateway, behave after a restart of their own or of the gateway: what do
   they keep, what must be sent again?
8. In what order are the two circuits given back?

EMS-ESP, ESPHome, DIYLess and a user's own entity:

9. The same questions 1 to 8, one row per interface. For EMS-ESP: how long does a mixer module keep a
   written temperature, and who else writes it?

### Q12. The proof

1. How have such controls been tried: for how long, against what, with which measures of comfort,
   starts and fuel?
2. What counted as passed?
3. Which models of a radiator valve, a floor and a boiler are good enough to judge this in a
   simulator?
4. Which shares of the heating season does a floor heat alone in published houses with both?
5. Against what is a new control compared where the control in use is itself poor, and how is it
   shown to work with room controllers of different logic?
