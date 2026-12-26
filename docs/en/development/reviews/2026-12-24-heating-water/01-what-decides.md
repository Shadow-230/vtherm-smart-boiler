# 01. What decides the water's temperature

Questions: Q1.1 to Q1.6 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked 2026-12-24 by a reader who did not write the file. "p." is the page of the PDF file unless
said otherwise. Web pages ([9], [12], [20], [26], [29], [30], [31], [32], [34], [35]) were read
through a page reader, so a sentence left out by it could have been missed. Q1.6 was checked first and with
the most care; the tables below follow the file's order.

## Counts

| | All | Q1.6 alone |
|---|---|---|
| findings checked | 128 | 60 |
| confirmed | 100 | 41 |
| corrected | 24 | 16 |
| not supported | 4 | 3 |
| not openable | 0 | 0 |
| second-hand only | 0 (parts of 4 rows, listed at the end) | 0 |

"Corrected" includes rows where every number is right but a condition that changes the finding's
worth is missing, or where the finding is used for something its source does not say.

## Q1.1 By what is one supply temperature chosen

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| common buffer, separator or manifold: highest requirement sets the generator; 45 mixed: 30 / 5 / 10; all but one on one level | [1] | confirmed | pp. 47–48, 54 | |
| supply 29–35 °C in 16, 35–41 °C in 4 (floor); 34–45 °C in 30, 45–55 °C in 12 (radiators) | [1] | confirmed | p. 62 | temperatures as the plants were run, energy-weighted, all heat pumps |
| supply lowered until one emitter works at 90 % flow; 34 to 32 °C with sun; leading room changes | [6] | confirmed | pp. 3–6 | |
| curve lowered by the largest valve position | [7] | confirmed | printed pp. 1765–1766 | |
| reference ("worst") room's valves and temperature set the circuit | [8] | confirmed | PDF pp. 37–40 | |
| counts rooms with an open valve, a step for each; cites DE 27 14 511 C2 | [9] | confirmed | description | |
| requests; the first 2 ignored; valve over 95 % sends 1, or 2 / 3 when the air is 8 / 17 °C short for 5 min | [10] y, h | confirmed | y p. 17; h p. 4 | |
| highest setpoint; hot water replaces all others, even if lower | [2] | confirmed | p. 202 | |
| answer: makers of several circuits, highest wins | [2]–[5] | confirmed | as in Q1.3 | [5] says it only for its solar premix function |

## Q1.2 Fixed levels, steps, continuous

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| 35 °C floor alone; 39 / 42 / 45 °C with the fan coil; hours of discomfort 1.7–5.7, 6.7–11.2, 37.5–84.7 % | [11] | confirmed | pp. 13–15, 22–23, 34 | simulated December to February |
| bands of deviation "0.2, 0.5, 1, 1.5, 2 and 2.5 °C" | [11] | corrected | p. 40, Fig. 5 | 0.2, 0.5, 1.5, 2 and 2.5 °C; no band at 1 °C |
| "floor surface kept below 29 °C" | [11] | corrected | pp. 14, 18 | stated for the floor working alone; for both together only one day's figure (Fig. 9) shows up to about 28 °C |
| first and second setpoint, by the thermostat that asks | [12] | confirmed | Application 6 | zone A (first setpoint) is the floor, zone B the fan coils |
| ≥ 80 % and too cool +2 °C; 40–80 % −2 °C; < 40 % −4 °C; about 10 / 15 °C cooler; room 0.5–1 °C below its band | [8] | confirmed | PDF pp. 37–40, 59, 61, 63–66 | 10.7 and 15.2 °C. Left out: the author finds it rather unsuited for permanent use, better for adjusting an existing curve (p. 66) |
| < 0.3: 2 K more; > 0.5: 1 K less; at most 5 K; starts −10 to −15 %; factor +0.15 on 3.05 | [7] | confirmed | printed pp. 1765–1768 | on/off heat pump; the reduction is cancelled for 2 h after a night setback |
| about −15 % heat at 5 °C; under-heating of three circuits; third overheats 1.22 against 0.64 | [13] | confirmed | pp. 1, 3–5 | a regression; data of circuit 1 limited |
| electric power 32 / 37 and 33 / 42 (13.5 and 21.4 %) | [6] | confirmed | Table 2 | |
| every 5 min −2 °F, +3 °F a request beyond 2, at most +7 °F | [10] y | confirmed | p. 17 | |
| +0.5 °C a room, −1 °C when none; every 5 min; 60–80 % of the cycle | [9] | confirmed | description | |
| **NEW** "two or three fixed boiler temperatures … are also sold for a gas boiler" | [27] | corrected | 2022 p. 18; 2024 pp. 19, 57 | the manual gives only the **largest** supply temperature of each zone; whether the water is held fixed or modulated below it is not said |
| **NEW** 45 / 70 / 60 °C in a patent | [28] | confirmed | [0055] | as an example |

## Q1.3 Several circuits ask at once

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| common connection: highest; separate circuits can run in turn, more efficiently | [1] | confirmed | p. 47 | |
| highest setpoint, margins included; +10 K for a mixer (0–50) | [2] | confirmed | pp. 181, 202 | |
| 8 K (0–40) above the highest setpoint needed | [3] | confirmed | 200-H p. 40; KW p. 5 | |
| highest water temperature required is requested | [4] | confirmed | p. 19 | |
| "common maximum value of all heating circuits" | [5] | confirmed | p. 24 | solar premix function only (the row says so) |
| 5 °C (0–20) more than the circuit needs | [17] | confirmed | p. 40 | |
| demand offset; can be off | [18] | confirmed | p. 87 | |
| priorities 1–3, own target or curve, MIN / MAX ON TIME; same priority together; own limit control | [14] | confirmed | pp. 4, 5, 10, 65 | |
| raise 18 °F after each 20 min; overlapping calls look like one long call, "which often occurs" | [15][16] | confirmed | [15] p. 32; [16] pp. 20–21 | |
| answer: "A **measured** warning" | [15][16] | corrected | same | a sentence in the description of the control, not a measurement (the table itself says so) |
| **NEW** three-way valve: in turn when both ask; P036, P050, P060; sensor stops the burner | [27] | confirmed | 2022 p. 18; 2024 pp. 19, 57 | |
| **NEW** all water to the radiators, floor out of service; middle position feeds both | [28] | confirmed | [0038]–[0043], [0053]–[0055] | an outdoor sensor is part of it ([0048]) |
| **NEW** one loop at a time; 80 °C, below 50 °C | [29] | confirmed | description | the valve goes to the radiators for short spells |
| **NEW** 120 / 100 °F one at a time; priority 30 min to 1 h | [30] | confirmed | web article | |
| **NEW** 103 °F at about 24 °F; timers 10/15, 25/35, 30/20 min; pauses of minutes to an hour or two | [31][32] | confirmed | web articles | the 103 °F stands in [32], the recovery from setback and the droop in [31] |
| **NEW** warmer setpoint only on an actual demand; mixing station; floor valve | [33] | confirmed | pp. 14, 55, 57 | "the maximum … of the 2 zones" is about the limit of the setpoint, not a choice between two calls |
| **NEW** the zone with the largest load, aimed at 90 %; no sum or average | [34] | confirmed | whole description | an outdoor sensor is called only a proxy for the load; recalculated "such as once every second" |

## Q1.4 Radiators warmer than the floor may have

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| 32.0 / 35.9 / 38.5 °C; three plants at 2.6 mixed, 42–46 °C; best 4.9 at 32.0 °C | [1] | confirmed | pp. 54, 74–75 | air-to-water heat pumps: not a gas boiler's figure; that the mix is the **cause** is the file's reading |
| one temperature for panel radiators and floor; 115 °F at −10 °F, about 100 °F; buffer 95–105 °F; no reset; thermostatic valves | [20] | confirmed | web article | left out, and it matters for layout 10: the bathroom's floor loop is fed **in series after a towel warmer** |
| **NEW** circuits joined, 34 °C at 0 °C, special radiators in three rooms, factor 5 | [35] | confirmed | web page | the bypass balances flow between floor and radiators; the house had been partly renovated, its heat need halved (40,000 to 20,000 kWh) |
| **NEW** a mixer for unlike temperatures; 60 / 40 °C | [36] | confirmed | printed pp. 46–49 | author from Viessmann |
| **NEW** each floor loop its own mixing module and pump on the hot circuit | [37] | confirmed | pp. 2–4 | circuit at 60–90 °C; "run by its room's sensor" not seen by me |
| extra radiators sized on the floor's flow temperature; no mixing valves | [21] | confirmed | printed p. 47 | a label of the same drawing asks for a mixing valve where the flow is too hot |
| zones share the supply; size emitters for it; boiler "at or above the highest" | [22] | confirmed | pp. 23, 45 | p. 45, not 44 |
| 130 / 105 °F at −10 °F | [24] | confirmed | p. 63 | |
| a floor behind a mixing valve is not a low-temperature system | [19] | confirmed | p. 31, footnote 6 | |
| pump pulsed: formula, 10 min, 3 / 2 min | [2] | confirmed | p. 188 | |
| the same in the RVS46 | [23] | corrected | p. 74 | says only that the pump is switched on and off; no formula, no times |
| 15 °C cooler opened the valve 30 points, about 30 min | [8] | confirmed | p. 36 | |
| "A blending device must be installed"; thermostat above 60 °C | [25] | confirmed | p. 6 | |

## Q1.5 Two curves on one circuit without a mixer

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| electricity 1126 / 1094 / 1157 / 1240 / 1159 kWh; best comfort with both | [11] | confirmed | pp. 10, 13–15, 34 | |
| "the floor surface held below 29 °C" with both working | [11] | corrected | pp. 14, 18 | as in Q1.2 |
| "the maker warns" about warm water at the mixing station, with the quote "When only zone A request heating …" | [12] | corrected | Application 6 | the quote is the **harmless** case (fan coils get the floor's cool water). The warning is the next sentence: with only zone B asking, the mixing station gets the second, warmer setpoint |
| installer's responsibility; gain when only the floor asks | [12] | confirmed | Application 6 | |
| turns between curves | [14] | confirmed | pp. 4, 10, 65 | |
| forum: the higher curve bleeds into the lower | [26] | confirmed | threads 2012, 2014 | users' words, no publication |
| overlapping calls drive the boiler up | [16] | confirmed | pp. 20–21 | |
| **NEW** two-way valve: radiators get the floor's water as a base; sensor ≥ 500 mm; bypass; pump | [27] | confirmed | 2022 p. 18; 2024 p. 19 | |
| **NEW** answer: "a low level for a floor … a high level for radiators" | [27] | corrected | same | largest temperatures only, see Q1.2 |
| **NEW** patents: two levels with a switching valve | [28][29] | confirmed | as in Q1.3 | |
| **NEW** "ALWAYS" a mixing station | [33] | confirmed | p. 14 | |

## Q1.6 Is it enough to know the room and its emitter

### What speaks for it

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| three circuits, own contact, setpoint and curve; 110 / 140 °F | [38] | confirmed | p. 68 | same page: "mixing valves are required for the protection of any low temperature loops" |
| two circuits, highest setpoint when both ask | [39] | confirmed | p. 14 | said for one kind of demand (constant setpoint) |
| temperature or curve by the kind of system behind each contact | [14] | confirmed | pp. 4, 5, 10, 65 | |
| "Makers build it": one level for a floor, one for radiators | [27][28] | corrected | as above | [28] is a patent, not a product; [27] gives only largest temperatures. Both count for less than the bullet says |
| two setpoints by the zone that asks | [33] | confirmed | p. 14 | heat pump |
| "only based on the zone dry-bulb temperature"; best comfort with both | [11] | confirmed | pp. 10, 22 | simulated, one room, heat pump |
| supply 25–40 °C "based on the rooms' need for heat"; no outdoor sensor named | [40] | confirmed | pp. 13, 47, 55 | behind a mixing shunt, floor only |
| weather curve missed 21 °C: 19.0 / 18.0 °C against 21.7 / 21.9 °C | [46] | corrected | pp. 8–16 | numbers right, reason wrong. The authors: not reached "due to set up issues" (curve picked without guidance, heating in 7-hour spells). In tests 2 both reached it in the same time (1:39 and 1:38). Not evidence that a curve lacks the rooms' information |
| a curve ignores sun and gains | [47] | confirmed | p. 1 | simulated example |
| 13.5 / 21.4 % | [6] | confirmed | Table 2 | |
| 15 % less heat at 5 °C | [13] | confirmed | p. 4 | |
| "4 kWh/m² a year less over 107 blocks" | [45] | corrected | p. 9, §3.1.1, Table 4 | −4 kWh/m² and −0.4 °C are for the **64** buildings whose indoor temperature fell. Over all 107: weighted mean −0.2 kWh/m² (±0) and −0.2 °C: **no saving** |
| in [6][13][45] the signal was a temperature or a valve | [6][13][45] | confirmed | as above | |
| "controllers that do without the outdoor temperature use how much …, not only that it asks [6][9][11][40]" | [9] | corrected | description | [9] counts rooms whose on/off valve is open: that **is** the bare call (+0.5 °C each, −1 °C when none). Its outdoor sensor is optional |
| "decisive factors in 45 measured houses": load, type and size of emitters | [1] | corrected | p. 60 | a general statement about heating-circuit temperature, not a result of the 45; balancing, control and users' behaviour are named too |

### What speaks against it

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| 42 radiator plants: 34–45 °C in 30, 45–55 °C in 12 | [1] | corrected | p. 62 | numbers right; but as **run**, not as needed: about half never went below 35 °C, and lowering the curve "seems conceivable" to the authors |
| 178 dwellings 53.1 ± 8.7 °C; needed against installed output predicts it | [41] | confirmed | abstract, p. 9 | at the design outdoor temperature |
| critical radiators about 15 °C above the average difference | [42] | confirmed | p. 16 | in 2 of the 4 houses |
| heat-up 41 / 59 / 157 min at 61 / 55 / 48 °C; 20 / 21 min | [51] | confirmed | Table 1 | afternoon values; the morning ones differ |
| 49–50 °C in the morning, "about 30–33 °C in the evening" at the same 10 °C | [8] | corrected | p. 60, Table 6.2 | evening 30 °C at 11 °C; 33 °C was 14:00 at 15 °C. It is what a slow valve-led controller **set** after a sunny day; the author blames its lag. Not proof of what the rooms needed |
| 55 against 41.6 °C; +8 / 17 / 26 % | [43] | corrected | pp. 14, 23, 26 | numbers right; calculated and simulated for a 42-flat block on district heating, which the bullet does not say |
| +2.1–3.6, +10.4–12.0, −4.1 to −5.5, −15 to −20 %; sag 1.5 / 1.9 K | [44] | confirmed | pp. 18–19 | reference is the house with **no** setback; model without gains or thermal mass. Left out (p. 21): a weather curve "with a little bit of 'room influence'" can keep the saving and trim the sag |
| bathroom floor 100 % all December, never at setpoint; swapped thermostats | [49] | confirmed | pp. 17–20 | one flat, a fault of installation, district heating |
| "A single rogue zone can keep the … loop at maximum" | [10] | corrected | **Addendum t** to Guideline 36-2021, pp. 4–5 | the quote is real but in neither addendum the file lists (y, h) |
| 6 kW boiler held at 70–80 °F, rooms near 60 °F for hours | [53] | confirmed | web article | remedy there: a motor mixer with a sensor at the boiler |

### By case

| Case and finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| one room: 16,314 starts in 1,087 h; 3,950 and 5,758 | [15] | corrected | p. 59, Table 20; pp. 40, 48, 51 | numbers right, use wrong: not "one small caller". The boiler's least output was over twice the **whole** house's design load; the other two houses had a tank or a buffer |
| several rooms: valves 74–79 % and 18 % | [8] | corrected | p. 64 | the third room's setpoint had been lowered to 20 °C, so it does not show unlike need at like setpoints |
| worst room, or a count | [1][2][43][10] | confirmed | as above | |
| unlike emitters at once: highest and mix, pulse, or turns | [2][38][14][27][30] | confirmed | as above | |
| asks without need: raised for nothing | [10][49] | confirmed | as above | |
| leaving rooms out ran away after a power cut | [50] | confirmed | pp. 12–14 | cooling air; the authors' remedy is a limit on the number left out and an alarm, not to drop the idea |
| silent emitter: "ASHRAE gives unseen valves a fixed weight" | [10] | not supported | Addendum y p. 8 | the operator may set the request that **starts the plant** to 1; nothing about a weight in choosing the temperature |
| warm-up: "may never recover from setback" without boost | [52] | confirmed | p. 1 | for a system sized close to its load |
| warm-up: overlapping calls | [16] | confirmed | p. 21 | "may" |
| cold floor cannot reach the setpoint; valve holding a least temperature, or turns | [31][32][53][54] | confirmed | web articles | an engineer's cases and calculations |
| hot water replaces, or alternates, 30 min | [2][38] | confirmed | [2] p. 202; [38] p. 68 | [38]: only where hot water is in its normal mode |
| recovery 4–7 h against about 2 h | [55] | corrected | §5.2.2 | numbers right; the house has **forced-air** heating from a combined boiler, 6 °F setback: not radiators |

### By layout

Mine = what I read the sources to allow. "Fails", "holds" are about a choice by the **caller**.

| Layout | File | Mine | Status | Why |
|---|---|---|---|---|
| 1 | fails when both ask or the floor cannot be shut; "the only source" [27] | **holds with a condition** where the floor can be shut or both live on low water; no source where it stays open on warm water | corrected | [11] is this layout (no mixer, one supply for both, on/off valve on the floor) with **both working**: 39–45 °C and the best comfort, though simulated and in one room. [6] (simulated), [20], [35] run both on one low water. So "fails when both ask" and "the only source" do not follow |
| 1b | no source | no source | confirmed | makers do want a supply that suits the floor's build (two makers' sheets opened); the limiter acts on the return |
| 2 | with a condition | the same | confirmed | [14][38]; [2] p. 188 |
| 3 | with a condition | the same | confirmed | [53][54] |
| 4 | with a condition; source 10–15 K warmer | the same | confirmed | read in Multibeton's sheet; a second maker's figure in file 12 not seen by me |
| 5 | fails where the other controller reports nothing | the same, for the **choice**; heat need not fail | confirmed | Siemens RVA63 pp. 31, 150, 153: 0–10 V as a temperature, a contact as a fixed least setpoint (70 °C default). By file 13 a boiler may then follow its own outdoor curve (second-hand) |
| 6 | with a condition; boiler's own boost | the same | confirmed | 10 K [2], 8 K [3], 5 K [17] |
| 7 | with a condition; best case | the same | confirmed | [2] p. 181, [3] p. 40 |
| 8 | **fails**: "no temperature to set" | **holds with a condition** where the supply is measured; **no source** for a choice by caller | corrected | [24] pp. 20–21, the file's own source: the contact is switched around a water target. So there is a temperature to hold; what is missing is a rule by caller |
| 9 | fails as written; with a condition where the mix is measured | the same | confirmed | [56] pp. 41–42: 160 °F, 10 / 25 gpm, 120 °F, 136 °F; only when the circuits' flow is above the boiler's |
| 10 | fails (inferred); "no source on radiators, then floor" | fails for the choice by caller (inferred); sources on the **layout** exist | not supported | [20] feeds a bathroom floor in series after a towel warmer, on one low water; Strzeszewski 2002 (in the folder, pp. 1–2) draws radiator and floor coil in series, 70 / 50 / 40 °C. The quote on series emitters: idronics 19 p. 22, read |
| 11 | with a condition | **no source**; the condition is inference | corrected | the row says so itself; the verdict should too |
| 12 | with a condition | the same, by physics | confirmed | idronics 29 pp. 45–46: the approach belongs to one steady load, 4–10 °F at design |
| 13 | with a condition; closest | the same | confirmed | [27][28] state it; none measured |
| 14 | with a condition; fails for the second | the same | confirmed | [2] p. 202; Viessmann 5681856 pp. 86, 88: an outside demand is a **least** or additional boiler setpoint. Buderus: second-hand, file 13 |

### What else controllers take, and the comparisons

| Finding | Source | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|
| outdoor, shortfall, valve, time, flow rows | as listed | confirmed | as above | [9] belongs under "number of open valves", see above |
| "least and longest output by stops and turns" | [31] | not supported | web article | relay timers and a 10/15 min example; no rule from the source's output |
| [46]: savings and room temperatures, tests 1 and 2 | [46] | confirmed | tables 1–2 | the authors expect **similar** savings from either form (pp. 15–16) |
| [44] row | [44] | confirmed | pp. 18–19 | |
| [45]: "−4 kWh/m² a year, −0.4 °C", 107 blocks | [45] | corrected | Table 4 | 64 of the 107; over all about zero |
| [13], [6] rows | [13][6] | confirmed | as above | |
| one test each of outdoor and room compensation; evidence thin | [48] | confirmed | pp. 29–30, 37 | |
| no study compares a choice by which room or emitter asks | – | confirmed | – | nothing at hand contradicts it; [11] compares levels by the room's shortfall, but against no outdoor curve |

### Does the conclusion follow?

Partly.

- "As written, the sources do not bear it out": **yes**. No source gives the water from room and
  emitter alone; [41] (measured data), [51] (measured) and [44] (simulated) carry this.
- The measured support is thinner than "several measured sources agree: [1][8][41][51]" says. [1] shows
  how plants were run, [8] what a slow controller set. Solid are [41], across houses, and [51], one house.
  [41] shows that the **kind** of emitter is not enough; a given emitter in a given room has a fixed
  size, so [41] does not speak against "this room with this emitter". Only the weather, the hour,
  the neighbours and warm-up do: [51], [44], [43], [47].
- "The layout does more than place the setting": **yes**, but it rests on layouts 9, 12 and 3, not on 1
  and 8, whose "fails" is too hard.
- A point for the statement is missing: [9] raises the water by the bare number of calls. A patent, no
  result.

## Where the sources disagree

| Finding | Status | What the source says |
|---|---|---|
| "[9][10] count requests and ignore the first few [10]" | confirmed | only [10] ignores any |
| together or in turn; [28]'s middle position | confirmed | |
| [27] without a mixer, [33] always with one | confirmed | |
| "none gives the floor precedence" | not supported | [29] itself claims "la priorité des planchers sur les radiateurs", with the floor interrupted for short moments |
| mixer or none | confirmed | |
| none measured a floor and radiators with a supply that follows who asks | confirmed | |

## How sure

| Question | File | Mine | Why |
|---|---|---|---|
| 1.1 | fair | fair | |
| 1.2 | fair for lower water by the valves; weak which form | the same | [13] is one building, a regression |
| 1.3 | strong / fair / fair | strong / fair / **weak to fair** | taking turns: stated only; one of the "two makers, two patents" is a patent never shown to be sold |
| 1.4 | fair; weak for layout 1 | the same | the efficiency figures are heat pumps' |
| 1.5 | weak | weak | [27] states largest temperatures only |
| 1.6 against, emitter kind | strong | **fair to strong** | two of the four sources named show how plants were run, not what they needed |
| 1.6 against, a call is not a need | fair | fair | a faulty flat, commercial plants, air systems |
| 1.6 against, cold floor | fair | fair | |
| 1.6 for the weaker form | fair | **weak to fair** | many makers, none measured; one of them is a patent |
| 1.6 by layout | weak | weak | 1 and 8 judged too hard, 11 only inferred |
| 1.6 room-led against outdoor-led | weak and mixed | **weaker still** | [45] is about zero over all buildings; [46]'s failure was a wrong set-up |

## What the answers leave out, and matters for a home

- [44] p. 21: a weather curve with a little room influence may keep the saving and trim the sag. It is
  the nearest thing to an answer to Q1.6 in these sources, and the file does not name it.
- [46] pp. 15–16: once set up and balanced, weather and room control did about equally well.
- [11]: warm water at 39–45 °C ran through a floor and a fan coil together, protected by the room's
  temperature and an on/off valve on the floor, with no mixer (simulated).
- [38] p. 68: the maker of the plainest "circuit by contact" boiler still demands mixing valves for
  low-temperature loops.
- [7]: the lowering of the water is cancelled for 2 h after a night setback.
- [8] p. 66: the author would use valve-led control to adjust a curve, not to replace it.
- [20]: the shared low water had **no** outdoor reset; thermostatic valves held the rooms.

## Second-hand, not opened

- Layout 5: what Buderus does where an outside controller reports nothing (file 13).
- Layout 14: Buderus's rule for the second circuit (file 13).
- Layout 4: the second maker's 15 K (file 12).
- [37]: the room sensor of each module not seen.

## Sources

1. D. Günther, J. Wapler, S. Herkel et al., *Wärmepumpen in Bestandsgebäuden. Abschlussbericht des Projektes "WP-QS im Bestand"*, Fraunhofer ISE, 25.11.2025 (2nd version), FKZ 03EN2029A, 241 pp. https://www.ise.fraunhofer.de/content/dam/ise/de/documents/projekte/WP-QS_Schlussbericht.pdf. Licence: none seen. File `2025_Fraunhofer_ISE_WP-QS_im_Bestand_Schlussbericht.pdf`
2. Siemens Building Technologies, *RVA63.242, RVA53.242 Basisdokumentation*, CE1P2373D, 14.11.2000. File `i28-outdoor/siemens-rva63/…` (in INDEX)
3. Viessmann, *Vitotronic 200-H, HK1B/HK3B*, 5727230, 10/2019, file `i28-outdoor/viessmann-vitotronic200h/…` (in INDEX); and *Datenblatt Vitotronic 200, Typ KW1, KW2, KW4, KW5*, 5811 144-7, https://intec-heizung.de/media/pdf/84/e0/3a/Viesssmann-vitotronic200-Datenblatt.pdf, file `Viessmann_Vitotronic_200_KW_Datenblatt.pdf`
4. tekmar, *Universal Reset Module 422, Data Brochure D 422*, 08/07. https://res.cloudinary.com/consolidated-supply/resource/raw/tekmar_422_manual.pdf. File `tekmar_422_House_Control_installation_manual.pdf`
5. Buderus, *Planungsunterlage Logamatic EMS plus*, 6 720 822 108, 2022/10. File `i28-outdoor/buderus-ems-plus/…` (in INDEX)
6. F. Tahersima, J. Stoustrup, H. Rasmussen, *Optimal Power Consumption in a Central Heating System with Geothermal Heat Pump*, 18th IFAC World Congress, 2011 (pre-print). https://vbn.aau.dk/ws/files/56213238/ifacwc_2011_4.pdf. File `2011_Tahersima_heat_pump_underfloor_radiator_IFAC.pdf`
7. K. Huchtemann, R. Streblow, D. Müller, *Adaptive supply temperature control for domestic heat generators*, IBPSA Building Simulation 2013, Chambéry, pp. 1764–1770. File `2013_Huchtemann_Streblow_Mueller_Adaptive_supply_temperature_control_valve_position_AIVC.pdf` (fetched by another agent)
8. Heeb, bachelor thesis, HAW Hamburg, 2021, hdl:20.500.12738/14443. In INDEX
9. Danfoss A/S, *Method for controlling a heating system and heating system*, US 6 454 179 B1, 24.09.2002. https://patents.google.com/patent/US6454179B1/en
10. ASHRAE, Addendum y to Guideline 36-2018 (2021); Addendum h to Guideline 36-2021 (2024). In INDEX
11. A. Atienza Márquez, J. M. Cejudo López, F. Fernández Hernández, F. Domínguez Muñoz, A. Carrillo Andrés, *A comparison of heating terminal units: fan-coil versus radiant floor, and the combination of both*, Energy and Buildings (2017; accepted 30.12.2016), doi:10.1016/j.enbuild.2016.12.092. File `2017_Atienza-Marquez_fan-coil_vs_radiant_floor_combination.pdf` (fetched by another agent)
12. Rotex (Daikin), *RKHBH008BB3V3 installation manual*, Application 6. https://www.manualslib.fr/manual/306895/Rotex-Rkhbh008Bb3V3.html?page=62
13. M. Boegli, Y. Stauffer et al. (CSEM), CLIMA 2022, doi:10.34641/clima.2022.413. In INDEX. The paper's first page says CC BY 4.0; the INDEX row says "no licence stated"
14. Weil-McLain, *ECO Tec Series 2 Advanced Manual*, 550-100-272/1023. https://www.weil-mclain.com/wp-content/uploads/ECO-Tec-Series-2-Advanced-Manual-1023.pdf. File `2023_Weil-McLain_ECO_Tec_Series_2_advanced_manual.pdf`
15. L. Arena, O. Faakye (CARB), *Optimizing Hydronic System Performance in Residential Applications*, NREL, 2013. File `2013_Arena_Faakye_CARB_Optimizing_hydronic_system_performance_NREL_60200.pdf` (fetched by another agent)
16. L. Arena (CARB), *Measure Guideline: Condensing Boilers – Control Strategies*, NREL, 2013. In INDEX
17. Buderus, *Logamatic 4321/4322 Serviceanleitung*, 6 720 803 705, 2012/05. In INDEX
18. Danfoss, *ECL Comfort 210/296/310, A231/A331*, AQ000086469805en-010501, 2021. In INDEX
19. BRE, *SAP 10.2*, 11-04-2023. In INDEX
20. J. Siegenthaler, *Mixed emitters*, PM Magazine. https://www.pmmag.com/articles/102613-john-siegenthaler-mixed-emitters, 7 January 2020
21. Mitsubishi Electric, *Ecodan PUHZ-W50VHA2 user manual*, printed p. 47. https://manualslib.com/manual/2192184/Mitsubishi-Electric-Ecodan-Puhz-W50vha2.html?page=49
22. Caleffi, *idronics 19, Proven hydronic distribution systems*. File `Caleffi_idronics_19_Proven_hydronic_distribution_systems.pdf` (fetched by another agent)
23. Siemens, *Albatros2 RVS46 User Manual*, CE1U2353en, 2014. In INDEX
24. Caleffi, *idronics 14, Controlling hydronic systems*, 2014. In INDEX
25. BEAMA, *Underfloor Heating Controls Guide for Domestic Properties*, 2019. In INDEX
26. Heating Help forum thread, comment 1263159, 2012–2014. https://forum.heatinghelp.com/discussion/comment/1263159/ (users' reports, kept only to show how such boilers are said to behave)

**NEW (second round):**

27. Intergas, *Xtreme 24/30/36 Installatievoorschrift*, 84004408, 2022 (file name 220504), https://www.intergas-verwarming.nl/app/uploads/2018/01/220504-IG-84004408-Installatievoorschrift-Intergas-Xtreme.pdf, file `2022_Intergas_Xtreme_installatievoorschrift.pdf`; and 84004414, November 2024, https://intergas-verwarming.nl/app/uploads/2018/01/84004414.pdf, file `Intergas_84004414_LT-HT_zone.pdf`. English quotes are this agent's translation from the Dutch
28. Chaffoteaux et Maury, *Perfectionnements aux dispositifs de chauffage central à deux circuits de caractéristiques thermiques différentes*, EP 0 790 471 B1, 13.06.2001. File `2001_Chaffoteaux_EP0790471B1_two_circuits_boiler.pdf`
29. Satel, *Installation de chauffage central*, EP 0 242 314 B1, 26.08.1992. https://patents.google.com/patent/EP0242314B1/en
30. J. Siegenthaler, *How to integrate a heat pump with a boiler for dual-temperature hydronic heating and cooling*, Plumbing & Mechanical, 2 July 2025. https://www.pmmag.com/articles/106651-how-to-integrate-a-heat-pump-with-a-boiler-for-dual-temperature-hydronic-heating-and-cooling
31. J. Siegenthaler, *Balancing high- and low-mass heat emitters to prevent temperature droop*, Plumbing & Mechanical, 9 September 2025. https://www.pmmag.com/articles/106783-balancing-high-and-low-mass-heat-emitters-to-prevent-temperature-droop
32. J. Siegenthaler, *How mismatched loads in a dual-temperature heat pump system can limit performance*, Plumbing & Mechanical, 8 October 2025. https://www.pmmag.com/articles/106892-how-mismatched-loads-in-a-dual-temperature-heat-pump-system-can-limit-performance
33. Daikin, *Altherma Low temperature split, ERGA-DV + EHVH-DV, Installer reference guide*, 4P499573-1, 2017.12. https://www.daikin.co.uk/content/dam/document-library/Installer-reference-guide/heat/air-to-water-heat-pump-low-temperature/ERGA-DV+EHVH-DV_4PEN499573-1_Installer%20Reference%20Guide_English.pdf. File `Daikin_ERGA-DV_EHVH-DV_Installer_reference_guide_4PEN499573-1.pdf`
34. Watts Regulator Co., *Zone control with modulating boiler*, US 10 865 997 B2, 15.12.2020. https://patents.google.com/patent/US10865997B2/en. File `2020_US10865997B2_zone_control_modulating_boiler.pdf` (pictures of pages, no text in it)
35. Umweltbundesamt, *Effizienz-Wärmepumpe für Einfamilienhaus nahe Darmstadt*, page updated 19.02.2025. https://www.umweltbundesamt.de/effizienz-waermepumpe-fuer-einfamilienhaus-nahe
36. *Sinnvoll mischen. Einsatz von Heizungsmischern*, SBZ 20/2005, pp. 46 ff. https://www.sbz-online.de/sites/default/files/ulmer/de-sbz/document/file_153852.pdf. File `SBZ_file_153852.pdf`
37. Acome, *Procédé et installation de chauffage par surface rayonnante…*, EP 1 528 331 A1, 04.05.2005. File `2005_EP1528331A1_plancher_radiateurs.pdf`

**NEW (third round, Q1.6).** All read by this agent in the pages named in Q1.6 or here; except [40]
the files were fetched by other agents, whose lists hold their INDEX rows:

38. Lochinvar, *Knight XL Installation & Operation*, 100329949_2000586636 Rev T, 2023, PDF p. 68. https://s3.amazonaws.com/s3.supplyhouse.com/product_files/Lochinvar-KBX0650N-Install-Instructions.pdf. File `Lochinvar_KBX0650N_installation_operation.pdf`
39. ACV, *Prestige System Control ACVMAX*, 660Y2700 C, 2014, p. 14. File `2014_ACV_Prestige_Solo_system_control_660Y2700C.pdf`
40. Danfoss, *Icon2 application guide*, AB432956914381en-010202, 2023.06, pp. 13, 47, 55 (a floor or heating/cooling system behind an electric mixing actuator). https://assets.danfoss.com/documents/282053/AB432956914381en-010202.pdf. File `Danfoss_Icon2_service_manual_AB432956914381en-010202.pdf`
41. Pothof, Vreeken, van Meerkerk, *Data-driven method for optimized supply temperatures in residential buildings*, Energy 284 (2023) 129183, doi:10.1016/j.energy.2023.129183, p. 9. File `2023_Pothof_et_al_Data-driven_supply_temperatures_dwellings_Energy.pdf`
42. Østergaard, Svendsen, *Replacing critical radiators to increase the potential to use low-temperature district heating*, Energy 110 (2016) 75–84, doi:10.1016/j.energy.2016.03.140. File `2016_Ostergaard_Svendsen_Replacing_critical_radiators_LTDH_Energy.pdf`
43. Benakopoulos et al., *Implementation of a strategy for low-temperature operation of radiator systems using data from existing digital heat cost allocators*, Energy 251 (2022) 123844, doi:10.1016/j.energy.2022.123844, PDF pp. 14, 23, 26–28. File `2022_Benakopoulos_et_al_Min_supply_temperature_radiators_heat_cost_allocators_Energy.pdf`
44. Hart-Davis, Liu, Leach, *To zone or not to zone …*, Sustainability 16 (2024) 4710, doi:10.3390/su16114710, CC BY. In INDEX
45. Olsson, Filipsson, Trüschel, *Feedback control in Swedish multi-family buildings …*, Energies 16 (2023) 6747, doi:10.3390/en16186747. File `2023_Olsson_Filipsson_Truschel_Feedback_vs_feedforward_heating_control_multifamily_Energies.pdf`
46. BEAMA / University of Salford, *Assessing the energy savings from advanced room thermostat controls in a whole house test facility*, 2021. https://www.beama.org.uk/static/7f5ebe31-04e1-470e-9befd249359959d9/Salford-tests-on-load-and-weather-compensation.pdf. File `BEAMA_Salford_tests_load_weather_compensation.pdf`
47. Le, Scheunemann, Anisits, *Adaption of the heating curve for heating systems*, Building Simulation 2025, doi:10.26868/25222708.2025.1141. File `2025_Adaption_of_the_heating_curve_IBPSA_BS2025_1141.pdf`
48. BRE, *Evidence gathering – compensation and TPI heating controls*, 2017. File `2017_BRE_Compensation_and_TPI_heating_controls_evidence.pdf`
49. Hu, Smith (DTU), *EnergyLab Nordhavn D10.2c, Smart control of water-based heating services*, 2020, pp. 12, 18–20. https://backend.orbit.dtu.dk/ws/files/245670491/d10.2c_smart_control_of_water_based_heating_services.pdf. File `DTU_D10.2c_smart_control_of_water_based_heating_services.pdf`
50. Casillas et al., *Safe Enough for the Cath Lab*, ACEEE Summer Study 2026, pp. 12–14. https://www.aceee.org/wp-content/uploads/2026/08/safe-enough-for-the-cath-lab-emis-based.pdf. File `2026_ACEEE_SSB26_G36_reset_rogue_zone_suppression_hospitals.pdf`
51. University of Salford for Nesta, *Energy House boiler flow temperature testing, initial report*, October 2022, table 1. https://www.nesta.org.uk/documents/2664/UoS_Nesta_Energy_House_Initial_Report_-_FINAL_2022-10-08.pdf. File `2022_Salford_Nesta_Energy_House_boiler_flow_temperature_initial_report.pdf`
52. US DOE Building America, case study on hydronic systems and setback, DOE/GO-102014-4370, May 2014. File `2014_DOE_Building_America_case_study_hydronic_setback.pdf`
53. J. Siegenthaler, *Avoiding thermal depression*, PM Magazine, 1 November 2012. https://www.pmmag.com/articles/95261-avoiding-thermal-depression
54. J. Siegenthaler, *The Glitch: Thermal bullying*, PM Magazine, 21 May 2019. https://www.pmmag.com/articles/102186-the-glitch-thermal-bullying
55. Schoenbauer, Bohac, Huelman, *Combined Space and Water Heating: Next Steps to Improved Performance*, US DOE Building America, July 2016, §5.2.2. https://www1.eere.energy.gov/buildings/publications/pdfs/building_america/water-heating-improved-performance.pdf. File `DOE_Building_America_water_heating_improved_performance.pdf`
56. Caleffi, *idronics 15, Separation in hydronic systems*, PDF pp. 41–42. File `Caleffi_idronics_15_Separation_in_hydronic_systems.pdf`
