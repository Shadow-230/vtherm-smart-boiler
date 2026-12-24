# 03. What an open valve says

Questions: Q2.2, Q2.3, Q2.7, Q2.9 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked 2026-12-24 by an agent that did not write the file. "PDF p." is the page of the local file,
"p." the printed page. Web pages were read through a reading tool, which shortens and paraphrases:
the quotes from [1], [15], [16], [21], [27], [28], [29] and [37] are as that tool gave them.

## Counts

| | Rows of the tables | Claims in the text | All |
|---|---|---|---|
| Checked | 57 | 48 | **105** |
| Confirmed | 44 | 31 | **75** |
| Corrected | 12 | 15 | **27** |
| Not supported | 0 | 1 | **1** |
| Not openable | 0 | 0 | **0** |
| Second-hand only | 1 | 1 | **2** |

The claims are those of the four answers and the season paragraph (35), the ten questions at the end
(10) and three remarks in the source list (3). A claim that only repeats its table row is not counted
twice. One fault often shows both in a row and in an answer: the 27 corrections stem from about 20
separate faults. A "confirmed" with a note has the right numbers; the note says what limits them.

## Q2.2 What does an open valve say about need?

### Table rows

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.2 | Any open valve is a need; floors by share of open time, 60 to 80 % | [1] | confirmed | patent page, summary and description | A patent's statement, no test |
| 2.2 | > 95 % one request until < 85 %; 2 or 3 requests at 8 / 17 °C; plant > 95 % until < 10 % | [2] | confirmed | PDF p. 4, §5.6.8.3, §5.6.8.4 | The 8 and 17 °C are of the **supply air** behind the coil, not of the room |
| 2.2 | Raises only at ≥ 80 % open and room too cold; Fourdeg heads | [3] | confirmed | pp. 25 to 27, 33 to 36, 38 | Left out: the rule lowers too (40 to 80 % open: −2 °C/h; < 40 %: −4 °C/h) |
| 2.2 | Highest opening: < 0.3 lowers by 1 K, > 0.5 raises by 2 K | [4] | **corrected** | fig. 2 p. 1765, p. 1766, table 2 p. 1768 | The steps are swapped. < 0.3: water **2 K lower**; > 0.5: water **1 K higher**. The table's 2 K ("rise") and 1 K ("drop") belong to the reduction below the curve, not to the water |
| 2.2 | Flow about 10 % below 55 % opening; 90 or 35 l/h by the neighbours' valves | [5] | confirmed | §3.3 p. 7, figs. 7, 8 p. 9 | **One** radiator (a guest room, an older valve body), pressure from the district heating, no pump of the house's own. 90 and 35 l/h are the two extremes: all neighbours shut, all full open |
| 2.2 | Opening "reflects the actual heating needs"; rule not published | [6] | confirmed | §2.1, §2.3 | Left out: overheating in one circuit rose from 0.64 to 1.22 Kh a day |
| 2.2 | 7 flats: rooms at 0 % and near 100 %; swapped thermostats | [31] | confirmed | PDF pp. 12 to 20 | The open doors are the authors' explanation, as the row says |
| 2.2 | One bedroom's loop always on, the living room's never | [32] | confirmed | §4.3.1, pp. 8, 9 | 10 to 15 January; "seems likely" |
| 2.2 | About 30 % of the radiators off; few radiators stand fully open | [36] | confirmed | §3.4, PDF pp. 19, 20; introduction, PDF p. 6 | From heat cost allocators, no valve positions. The fully open valve is stated in the introduction, not measured. Left out: 3 of 42 flats complained |
| 2.2 | Total flow about 0.4 = about 80 % output; test of +5 K | [27] | confirmed | patent page, description | – |
| 2.2 | One valve held at 90 %; saving 13.5 to 21.4 % | [26] | confirmed | §§1.2, 2, 5, table 2 | Two simulated days, against a maker's standard curve; heat pump |
| 2.2 | Request at > 80 %; at most 0.9 °F (0.5 K) per 72 h | [37] | confirmed | page, water temperature reset, option 1 | Written for heavy slabs in well-insulated buildings; metal ceiling panels are excluded, so "ceilings" means slabs |

### Claims in the answer

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.2 | "another counts **such a shortfall** as more requests" (a room colder than wanted) | [2] | **corrected** | PDF p. 4 | The shortfall is of the supply air against its setpoint. No room temperature enters that rule |
| 2.2 | Same opening, 90 or 35 l/h, "depending only on the neighbours' valves" | [5] | confirmed | figs. 7, 8 | Say "at one radiator" |
| 2.2 | The same percentage means different things by make | [3] | confirmed | pp. 22, 35 to 38 | – |
| 2.2 | Unbalanced: positions "would not include the information on the load" | [4] | confirmed | p. 1769 | A statement, not tested there |
| 2.2 | "an open inner door let one room heat its neighbours" | [31] | **corrected** | PDF pp. 14 to 20 | Not measured: "Open internal doors may be blamed for the first three phenomena". The authors infer it and support it by simulation (PDF pp. 24 to 30) |
| 2.2 | A radiator always open can mean others are turned off | [36] | confirmed | PDF p. 6 | Stated |
| 2.2 | Techem avoids the room with the greatest opening "**for this reason**" (neighbours, doors) | [27] | **not supported** | description, prior art | The patent's reason is another: the whole supply would follow the room with the highest need, so the water gets hot ("hohe Systemtemperaturen") and pipe losses grow |
| 2.2 | Aalborg lets the most open valve lead | [26] | confirmed | §2 | Simulated |
| 2.2 | Berkeley lets "the room with the most open valve lead" | [37] | **corrected** | option 1 | It counts the requests of **all** zones above 80 % and moves the water by their number |
| 2.2 | "eight floor-heated flats, agreeing" that the opening is no measure of heat | [31], [32] | **corrected** | as above | Seven flats were surveyed, only two looked into; one more in [32]. None measured heat per loop. They show a wrong thermostat and one room heating another, not a poor link between opening and heat |

**How sure.** That the opening is no plain measure of heat: the file "strong", mine **fair**. The flow
curve rests on one radiator, and the flats show something else (above). The theory in Q2.7 supports it.
Which threshold is right: weak, agreed.

## Q2.3 Short and alternating openings

### Table rows

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.3 | 70 °C: 0 to 40-50 % about hourly; 55 °C: steady 49 % | [3] | confirmed | pp. 21, 22, figs. 4.3, 4.4 | Peaks about 67 to 78 min apart. One evening |
| 2.3 | Steady at 75 % load, 50 °C; on/off at 42 % load, 70 °C | [7] | confirmed | pp. 47 to 49, figs. 3, 5, 6 | Load and water differ at once, so neither cause is shown alone |
| 2.3 | High load steady; medium load swings 2 K; very low load nearly shut | [8] | confirmed | PDF pp. 8 to 10, figs. 8, 9 | One very-low-load room also reached a steady state; the other's results are faulty by the authors' word |
| 2.3 | Holding 20 °C: mostly 0 to 20 %; after +2 K: 40 to 75 % | [5] | confirmed | fig. 5 p. 7 | – |
| 2.3 | At mean load on-off; "not a serious problem" with weather-led water | [9] | confirmed | pp. 13, 16 | The second half holds for a **balanced** system |
| 2.3 | Low authority and small temperature drop: "practically two-point control" | [10] | confirmed | pp. 146, 148 | – |
| 2.3 | Radiator reacts more strongly and more slowly at low flow | [11] | confirmed | §§II to IV | The text has 50 °C water, its table II 70 °C; supported by a valve maker |
| 2.3 | Closing valves and a heat pump's cycling | [30] | confirmed | PDF pp. 5, 20 to 22 | Left out: the authors found little effect on efficiency once runs lasted over about 8 min. A heat pump, not a gas boiler |
| 2.3 | 60 / 70 / 80 °C: 3258 / 2854 / 1919 h, 1355 / 668 / 1016 starts | [35] | confirmed | §§3, 4.1, tables 2, 3 | Left out: at 60 °C the bathroom was below its setpoint for 3144 h, the kitchen for 335 h; the model has a 15 min lock between switches |
| 2.3 | A day's heat in 3 hours: "a valve open for a short time then means too warm water, not a small need" | [31] | **corrected** | PDF pp. 22, 37, 44 | The conclusion is the agent's. The 3 hours were set by the schedule (04 to 07 h), and the source calls it "a part-load of roughly 12.5 %" |
| 2.3 | Rooms rose 1 °C in 6 to 12 h, then shut for 1 to 2 days | [32] | confirmed | §4.3.1, p. 8 | With water about 10 K too warm. The source adds: lower temperatures "would allow shorter intervals". Not so in the bedroom that ran without a break |
| 2.3 | Steps of 5, 20, 60 min nearly the same | [4] | confirmed | p. 1766, fig. 8 p. 1768 | Simulated |
| 2.3 | Hold after a change, example 5 min | [1] | confirmed | summary | – |
| 2.3 | "Sign must last 5 min" | [2] | **corrected** | PDF p. 4, §5.6.8.3 | The 5 min hold only for the 2- and 3-request steps (supply air too cold). The request by opening (> 95 %) has no time |

### Claims in the answer

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.3 | Alternating goes with a **small** load or too warm water: "[3], [7], [8], [9] and [10] all say" so | as named | **corrected** | as above | [7] and [9] say it. [3] names only the warm water; [8] saw it at **medium** load; [10] blames low authority with a small temperature drop |
| 2.3 | Judged over 5 min | [1], [2] | **corrected** | as above | Only [1], as an example of a pause between steps; [2] sets no time for the opening |
| 2.3 | Judged over 30 to 60 min | [3] | confirmed | pp. 25 to 27 | – |
| 2.3 | Steps of 5, 20 and 60 min all worked | [4] | confirmed | fig. 8 p. 1768 | – |
| 2.3 | "Floors need far longer": two days from one opening to the next | [32] | **corrected** | §4.3.1, p. 8 | Condition left out: water about 45.6 °C where 35 °C was designed. With cooler water the source expects shorter gaps. That an hour "says next to nothing about a heavy floor" is the agent's conclusion |
| 2.3 | Heavy floors: a step every 72 h | [37] | confirmed | option 1 | Stated |
| 2.3 | December, share of open time per room | [31] | confirmed | PDF pp. 14 to 20 | – |
| 2.3 | One week, radiators on or off | [36] | confirmed | §3.4 | – |
| 2.3 | 63 heads, 14 flats, every 20 min; over half the setpoints < 14 °C | [38] | confirmed | PDF pp. 4, 6, 8 | – |
| 2.3 | On/off floor valves driven by share of time | [13] | confirmed | introduction | Stated |

**How sure.** Alternating with too warm water: the file "strong", mine **fair to strong** for
radiators. Alternating as a sign of a small load: **fair** (two sources; one laboratory saw it at medium
load). The two floor buildings do not support it: one ran by a schedule, the other had water 10 K too
warm. Judging time: radiators weak, agreed. "A heavy floor needs days": the file "fair", mine **weak to
fair** (one flat with too warm water, one guideline that only states it).

## Q2.7 Heat at a small opening; cooler water

### Table rows

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.7 | 80/60: 50 % load at 20 % flow | [9] | confirmed | p. 13 fig. 2.3, pp. 21, 22 | Redone by hand (n = 1.3): about 49 % |
| 2.7 | About 90/70: 50 % heat at 25 % flow; half stroke 75 % flow | [10] | confirmed | pp. 146, 148 | The source prints it, but by hand 90/70 at 25 % gives about 61 %. It does not fit [9]'s formula |
| 2.7 | 774 W at ⅓ flow; 0.78 against 0.94 at 0.34 | [7] | confirmed | pp. 47, 48, 52 | – |
| 2.7 | Type 22, small flow: 640 against 554 W (+15.5 %) | [15] | confirmed | parts "Measurements", "Summary" | 15.5 % is one case; the summary gives up to about 10 %. Types without convector plates may show none |
| 2.7 | Bare slab: 6,860 / 6,180 / 2,950 Btu/h | [14] | confirmed | pp. 22, 23 | −10 % and 43 % recalculated: right |
| 2.7 | 6,800 / 6,200 / 5,000 / 3,400 Btu/h | [16] | confirmed | "Balancing Act", fig. 1 | 50 % recalculated: right. Floor type not given |
| 2.7 | 75 → 60 °C flow × 3, same heat; 45 °C heat halved; kind "laboratory" | [8] | **corrected** | PDF pp. 8 to 10 | The heat is **simulated**: "the heat output between radiator and room/cabin cannot be measured". Flow and valve lift are measured. At 45 °C the room was still falling at the end (about 19.5 °C) |
| 2.7 | 70 → 55 °C: +30 points; two rooms at 74 and 79 % | [3] | confirmed | pp. 22 to 24, table 6.3 p. 52 | The 30 points count from the mean of the swinging (about 20 %) |
| 2.7 | Water must fall 20 to 30 K; −10 K water = −3 to −5 K room | [17] | confirmed | p. 2 | The second is given as theory |
| 2.7 | Supply cut 53 → 34 °C, return about 40 → below 35 °C | [18] | **corrected** | field test part | In two steps, 53 → 43 → 34 °C within days; a day after the last, the setting went up to **38 °C** for fear of complaints. An earlier try had failed |
| 2.7 | 40 → 35 °C: "many complaints" | [31] | confirmed | PDF pp. 11, 12 | – |
| 2.7 | Living ≤ 33, bedrooms 37, 40, > 45.6 °C; model "fitted to 31 days"; 35 °C "no longer enough" | [32] | **corrected** | §§4.3.2, 4.4, 5 | Fitted on 14 days, checked on 17. A **setting** of 35 °C gave at most 32.5 °C of real water, which "may be too low": not proof that 35 °C water is too cool |
| 2.7 | Self-regulation factor −0.65 to −0.77 | [33] | **corrected** | PDF pp. 39 to 44 (printed 29 to 34), table 1 | −0.64 to −0.77 (−0.637 without heat recovery). About 70 %, 4 h, 50 to 60 h, 12 to 100 h: right |
| 2.7 | A model fed with the opening as good as one fed with the **heat** | [34] | **corrected** | PDF pp. 7, 13, 14, eq. 13 | The room's heat was **not measured**: the flat's metered heat was split by design flows and valve signals. One bedroom, one-hour forecast |
| 2.7 | Straight-line assumption not practical for radiator valves | [39] | confirmed | introduction, p. 3 | Stated |
| 2.7 | 40 % flow = about 80 % output | [27] | confirmed | description | By hand 73 to 84 %. Fits [9]; not [10] (above) |
| 2.7 | Radiator and floor on one water open towards 90 % | [26] | confirmed | §5.1, fig. 6 | Simulated |

### Claims in the answer

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.7 | "about 75 % of the load at ⅓ of nominal flow, **measured**", as a point on the radiator's curve | [7] | **corrected** | pp. 47, 48 | 75 % is of the **room's** design load (the rest are free gains), not of the radiator's output; nominal flow is for 75/65 °C. No point of heat against flow |
| 2.7 | One block "was **measured** by accident"; "many **flats** complained" | [31] | **corrected** | PDF pp. 11, 12 | "many complaints" from residents, no number of flats; no temperature measured at that test |
| 2.7 | Suspected faults; swapped thermostats in the flat examined | [31] | confirmed | PDF pp. 12 to 20 | – |
| 2.7 | 33 to 35 °C for the flat, 37 / 40 / > 45.6 °C for three bedrooms | [32] | confirmed | §§4.3.2, 4.4 | A model's result |
| 2.7 | A floor corrects itself by about 70 %, after hours, nothing under 12 h | [33] | confirmed | PDF pp. 39 to 44 | Calculated, for a floor **without** thermostat valves; with room control on it the figure does not carry over |
| 2.7 | Open time "predicted the room as well as the **measured** heat did" | [34] | **corrected** | as above | As the heat **estimated** partly from those same valve signals |
| 2.7 | Aarhus calls it impractical for radiators | [39] | confirmed | p. 3 | – |
| 2.7 | "those whose valves are little open … take more flow [3], [8]" | [3], [8] | **corrected** | [3] pp. 22 to 24; [8] PDF pp. 8 to 10 | [3] only. In [8] the room that took three times the flow was the one with the **high** load |
| 2.7 | The room with the high load lacks heat first | [8], [3], [32] | confirmed | as above | – |
| 2.7 | Parallel radiators share one pressure | [5] | confirmed | §3.3 | – |

**How sure.** Radiator, heat against flow: strong in shape, agreed; in numbers fair, but **without** the
laboratory point the file counts ([7], above), and [10]'s number is off. Floor loop: fair to weak,
agreed. Cooler water opens the valves: the file "strong", mine **fair to strong** (one laboratory with
simulated rooms, one evening in one building). Floor rooms: weak to fair, agreed; [32]'s claim that
35 °C stopped being enough does not count.

## Q2.9 Raised setpoint, open window, warm-up

### Table rows

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.9 | Boost at most 1 h; ramp 1 to 99 min; (room − 20) × slope × 2.5 | [19] | confirmed | pp. 57, 72 | +5 K recalculated: right |
| 2.9 | "Schnellaufheizung" 0 to 100 %; window: earlier value for an hour | [20] | confirmed | PDF pp. 14, 17, 19 | – |
| 2.9 | Reduction to zero for 2 h after the setback | [4] | confirmed | pp. 1767, 1769 | – |
| 2.9 | > 3 °C too cold = window, an hour's pause; sun-lit rooms cold in the evening | [3] | confirmed | pp. 25, 37, 49, 50, 52 | That the cooler water was the cause is the author's assumption |
| 2.9 | After a setback +0.5 °C per asking room every 5 min; none: −1 °C | [1] | confirmed | summary, examples | An example in a patent |
| 2.9 | Requests held back 9 min per °C, at most 30 min | [21] | second-hand | LBNL's library, block TimeSuppression | Through LBNL's description of the guideline; its numbers are as the file gives them |
| 2.9 | +2 K: 40 to 75 %, 1 to 2 K beyond; built-in PI heats on | [5] | confirmed | p. 5, fig. 4; p. 7, fig. 5 | The built-in PI is fig. 4 (first experiment), not fig. 5 |
| 2.9 | Heads limit the return so that a window or setback draws no large flow; kind "measured" | [22] | **corrected** | §1.1; end of §2.3 | **Stated** as the design's aim ("should help"), not measured. What was measured is the return temperature |
| 2.9 | Warm-up 2.6 and 4.6 times shorter at 55 °C | [23] | confirmed | results, fig. 4 | Laboratory, 18 → 22 °C |
| 2.9 | Electricity +10 % bungalow, +19 % detached when the water is raised | [24] | **corrected** | §§3.3 to 3.5, tables 14, 15 | One cold moment and the worst room layout only. Over ten years of weather: +2 to 4 % and +10 to 12 %; in the other layout it **falls** by 4 to 5.5 %. With the curve kept −15 to −20 %; sag 1.5 to 1.9 K right |
| 2.9 | "Avoids valve positions"; window detection had to be off; −18.44 and −5.3 %; three buildings | [29] | **corrected** | web page, §§2.2, 4.3 and results | Valve positions are not mentioned at all. The detection was a problem in **one** building. The two savings are of two buildings; the third had no result yet |
| 2.9 | After a night setback starts high, then lowers | [27] | confirmed | description | – |
| 2.9 | Setback of 1 to 6 K: at most 0.7 K; steady setpoint better | [31] | confirmed | PDF pp. 22, 44, tables 3 to 5 | The 0.7 K too is simulated, for one cold day |
| 2.9 | Thermostat lowers its setpoint at a rapid fall, "**so the need disappears before it can reach the water**" | [32] | **corrected** | §4.3.1 | The first half is the source's. The second is the agent's conclusion |

### Claims in the answer

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| 2.9 | Weather controllers raise the water for a time; Danfoss's is off from the factory | [19], [20] | confirmed | [19] p. 57 and parameter list | – |
| 2.9 | "every source found" keeps the water from following a window | [3], [20], [1] | confirmed | as above | "Every" is three; one of them tried it |
| 2.9 | Guideline 36 does the opposite after a setpoint change | [21] | second-hand | as above | Air zones, not radiators |
| 2.9 | Valve heads "took the **falling water**" for a window | [29] | **corrected** | §§2.2, 4.3 | Not cooler water. The controller shut the heating **fully** for at least 2 h each night to measure, the pump running on; heads in one house took that cooling for airing |
| 2.9 | With 40 °C water the size of a setback "hardly mattered: the rooms **never cooled**" | [31] | **corrected** | PDF pp. 22, 44 | Mainly simulated, one cold day, told as seen. The source ties it to the warm water: with cooler water the rooms would settle nearer the lower setpoint |

**How sure.** That such rules exist: fair, agreed. That they are right: weak, agreed. The new link
"cooler water looks like an open window": **weak**, for a full shut-off only, one house.

## Questions at the end, and remarks in the source list

| Q | Finding | Source | Status | Read at | What the source says, or what limits it |
|---|---|---|---|---|---|
| list 1 | Balance as a condition; neighbours' effect | [4], [5] | confirmed | as above | – |
| list 2 | Opening and share of time are two measures | [1] | confirmed | as above | – |
| list 3 | Weight 0 = ignored; alarm over 70 %; "rogue zone" | [25] | confirmed | addendum t, §5.1.14, PDF pp. 3, 4 | The alarm: the cumulative share above 70 % for 1 hour without a break, once 40 run hours are passed |
| list 4 | No room always the coldest; chosen anew each hour | [3] | confirmed | pp. 25 to 27 | – |
| list 5 | Flow × 3; pump from 20 to 70 kPa | [8], [18] | confirmed | as above | The authors of [18] set the pump up themselves |
| list 6 | A room went cold in the evening after sun | [3] | confirmed | pp. 49, 50 | Cause assumed by the author |
| list 7 | One room heats another through open doors | [31], [32] | **corrected** | as above | Inferred in both ("may be blamed", "seems likely") and simulated; not measured |
| list 8 | Swapped thermostats found on site | [31] | confirmed | PDF pp. 14 to 20 | – |
| list 9 | Heads take **falling water** for an open window: "it happened" | [29] | **corrected** | as above | A full nightly shut-off, in one of three houses |
| list 10 | Fewest starts at 70 °C, most at 60 °C | [35] | confirmed | tables 2, 3 | Simulated |
| sources | Two methods, "significant reduction", no number | [28] | confirmed | both abstracts at OSTI | Only the abstracts |
| sources | States only that cooler water lengthens a floor's reaction | [40] | confirmed | text | For well-insulated houses |
| sources | Its own trial is on steam heating | [12] | confirmed | executive summary | – |

## What the answers leave out that matters for a home

- **Lowering.** [3]'s published rule also lowers the water by the opening (40 to 80 %: −2 °C/h; under 40 %:
  −4 °C/h). The answer gives only the raising half.
- **Too cool water costs comfort before it costs starts.** In [35] at 60 °C the bathroom missed its
  setpoint for 3144 h. In [36] 3 of 42 flats complained; in [18] the operators went back up to 38 °C.
- **A circuit can overheat under valve-led water:** [6], from 0.64 to 1.22 Kh a day in one circuit.
- **Sources whose heat source is not a gas boiler:** heat pump [4], [24], [26], [30]; district heating
  [3], [5], [18], [22], [31], [32], [36]. Only [6] (measured) and [35] (simulated) have a gas boiler. The
  tables say so mostly, the answers do not. What the valve and the emitter do carries over; pressure,
  least output and number of starts do not.
- **[32] ties its two-day gaps to too warm water**, so a well-set floor may answer sooner.
- **[33] has no thermostat valves**, while homes often do.
- **[2], [21], [25] are for air systems.** Their numbers (95 / 85 %, 9 min per °C) are not tested on radiators.

## Limits of this check

- One inline calculation was refused by the guard; the radiator points (80/60 at 20 %, 90/70 at 25 and
  40 %, 75/65 at 40 % flow) were redone by hand with the logarithmic mean and n = 1.3, good to about
  1 or 2 points.
- Values read off printed curves ([3], [5], [7], [8]) were compared by eye.

## Sources

1. C. Neve, J. Seerup, E. Kühne (Danfoss A/S), *Method for controlling a heating system and heating system*, US 6 454 179 B1, 2002. https://patents.google.com/patent/US6454179B1/en. Patent.
2. ASHRAE, *Addendum h to Guideline 36-2021*, 2024. © ASHRAE. Local: `2024_ASHRAE_Guideline_36-2021_Addendum_h.pdf`.
3. Heeb, bachelor thesis, HAW Hamburg, 2021, hdl:20.500.12738/14443. Local: `2021_Heeb_HAW_Hamburg_Bedarfsgefuehrte_Vorlauftemperaturregelung_smartpro.pdf`.
4. K. Huchtemann, R. Streblow, D. Müller, "Adaptive supply temperature control for domestic heat generators", *Proc. BS2013 (IBPSA)*, Chambéry, 2013, pp. 1764–1770. https://www.aivc.org/sites/default/files/p_1416.pdf. Local: `2013_Huchtemann_Streblow_Mueller_Adaptive_supply_temperature_control_valve_position_AIVC.pdf`.
5. V. Amato, R. E. Hedegaard, M. D. Knudsen, S. Petersen, "Room-level load shifting of space heating in a single-family house – A field experiment", *Energy & Buildings* 281 (2023) 112750, doi:10.1016/j.enbuild.2022.112750, CC BY. Local: `2023_AarhusU_EnergyBuildings_S0378778822009215.pdf`.
6. M. Boegli et al. (CSEM), CLIMA 2022, doi:10.34641/clima.2022.413, CC BY 4.0. Local: `2022_Boegli_et_al_Smart_thermostatic_valves_heat_generator_control_CLIMA.pdf`.
7. M. Iivonen (Rettig ICC), "Radiators, convectors and energy efficiency", *REHVA Journal* 1/2018, pp. 46–53. Local: `2018_REHVA_Journal_1_radiators_TRV_heat_gains.pdf`.
8. N. Kopmann, F. Krause, M. Simmer, K. Huchtemann, D. Müller, "Dynamic test bench for the analysis of the operating behaviour of radiators under controllable boundary conditions", *CLIMA 2016*, vol. 9, Aalborg University. https://vbn.aau.dk/ws/portalfiles/portal/233778846/paper_475.pdf. Local: `2017_Aalborg_paper475_radiators.pdf` (the year in the file's name is wrong: 2016). Pages are the PDF's.
9. R. Petitjean, *Balancing of radiator systems* (TA handbook 3), 3rd ed., Tour & Andersson AB, 2002, © all rights reserved. Local: `TA_Petitjean_Balancing_of_radiator_systems.pdf`.
10. K. Jagnow, C. Halper, T. Timm, "Optimierung von Heizungsanlagen, Teil 2: Einfluss der Anlagentechnik", *SBZ* 8/2004, pp. 144 ff. Local: `sbz-online_152358_Ventilautoritaet.pdf`.
11. **NEW.** F. Tahersima, J. Stoustrup, H. Rasmussen, "Stability performance dilemma in hydronic radiators with TRV", *IEEE Conference on Control Applications*, 2011, doi:10.1109/CCA.2011.6044404 (pre-print; supported by Danfoss). Local, fetched in this round by another agent: `2011_Tahersima_Stability_performance_dilemma_TRV_CCA.pdf`. Their two later papers (among them doi:10.1109/CDC.2011.6161216) and the thesis: not read.
12. J. Dentz, E. Ansanelli (ARIES), *Thermostatic Radiator Valve Evaluation*, US DOE Building America, 2015. Local: `2015_Dentz_Ansanelli_ARIES_Thermostatic_radiator_valve_evaluation.pdf`. Its own trial is on steam heating and is not used here.
13. K. M. Smith, N. Hu, D. S. Østergaard, S. Svendsen, *J. Phys.: Conf. Ser.* 2069 (2021) 012106, doi:10.1088/1742-6596/2069/1/012106, CC BY 3.0. Local: `2021_Smith_et_al_floor_heating_intermittent_flow_JPCS2069.pdf`.
14. Caleffi North America, *idronics* 14, "Controlling hydronic systems", 2014. Local: `2014_Caleffi_idronics_14_Controlling_hydronic_systems.pdf`.
15. R. Gritzki, C. Felsmann, M. Rösler, A. Gritzki, M. Iivonen, J. Naumann, "Can we still trust in EN 442? Part 1", *REHVA Journal* (2021, by the file reference; issue not checked). https://www.rehva.eu/rehva-journal/chapter/can-we-still-trust-in-en-442-new-operating-definitions-for-radiators-part-1-measurements-and-simulations.
16. J. Siegenthaler, "Balancing Act", *Plumbing & Mechanical*, 18 June 2000. https://www.pmmag.com/articles/85333-balancing-act.
17. KEA-BW, *AH6.1 Thermostatventil auf Funktionsfähigkeit überprüfen*, no date. Local: `KEA-BW_AH6.1_Thermostatventil.pdf`.
18. T. Benakopoulos, R. Salenbien, D. Vanhoudt, S. Svendsen, "Improved control of radiator heating systems with thermostatic radiator valves without pre-setting function", *Energies* 12 (2019) 3215. https://www.mdpi.com/1996-1073/12/17/3215.
19. Danfoss, *ECL Comfort 210/296/310, application A231/A331, operating guide*, AQ000086469805en-010501, 2021. Local: `2021_Danfoss_ECL_Comfort_210-296-310_A231-A331_operating_guide.pdf`.
20. Buderus, *Logamatic RC310, Installationsanleitung für den Fachmann*, 6720864703 (2016/11). Local: `i28-valve/buderus/rc310-installation-fachmann.pdf`.
21. LBNL, *Modelica Buildings Library* v10, block TimeSuppression (after ASHRAE Guideline 36, May 2020, §5.1.20). https://simulationresearch.lbl.gov/modelica/releases/v10.0.0/help/Buildings_Controls_OBC_ASHRAE_G36_Generic.html.
22. M. Tunzi, D. S. Østergaard, S. Svendsen, "Development and test of a novel electronic radiator thermostat with a return temperature limiting function", *Energies* 15 (2022) 367, doi:10.3390/en15010367, CC BY 4.0 (the file's name wrongly holds a fourth author). Local: `2022_Tunzi_Benakopoulos_Ostergaard_Svendsen_electronic_radiator_thermostat_Energies.pdf`.
23. C. Klemke et al., CLIMA 2016, unsteady operation of floor heating. Local: `2016_Klemke_Saeb_Gilani_Kriegel_unsteady_floor_heating_CLIMA.pdf`.
24. D. Hart-Davis, L. Liu, M. Leach, "To zone or not to zone …", *Sustainability* 16 (2024) 4710, CC BY 4.0. Local: `2024_Hart-Davis_Liu_Leach_To_zone_or_not_to_zone_Sustainability.pdf`.

(25 stands under "Questions the publications ask" below.) **NEW, second round:**

26. F. Tahersima, J. Stoustrup, H. Rasmussen, "Optimal power consumption in a central heating system with geothermal heat pump", *18th IFAC World Congress*, 2011 (pre-print). Local, fetched by another agent: `2011_Tahersima_heat_pump_underfloor_radiator_IFAC.pdf`.
27. Gutmann, A. Kähler, Klein, J. Ohl, Schulz (Techem), EP 2 182 297, filed with priority of 2008, granted 2017. https://patents.google.com/patent/EP2182297A2/de. Patent.
28. A. Kähler, J. Ohl, "Heizenergieeinsparung mit Vorlauftemperaturadaption, Verfahren und Feldergebnisse", *HLH* 59 (2008), no. 7, pp. 27–31, and no. 8, pp. 26–30. https://www.osti.gov/etdeweb/biblio/21240555, https://www.osti.gov/etdeweb/biblio/21092014. **Abstract only**: two methods, one from valve positions, one from heat cost allocators; "significant reduction" of energy, no number. No open copy found.
29. Brückner, *Auswertung des Feldtests eines selbstadaptierenden Vorlaufreglers*, August 2014. https://silo.tips/download/auswertung-des-feldtests-eines-selbstadaptierenden-vorlaufreglers.
30. R. Green, T. Knowles (EA Technology), *The effect of thermostatic radiator valves on heat pump performance*, report 6507, June 2011. Local: `2012_BRE_DECC_Effect_of_thermostatic_radiator_valves_on_heat_pump_performance.pdf` (**the file's name is wrong**: neither BRE nor 2012).
31. K. M. Smith, N. Hu (DTU), *EnergyLab Nordhavn D10.2c: Smart control of water-based heating services*, 2020. Pages are the PDF's. Local: `2020_EnergyLab_Nordhavn_D10_2c_smart_control_water_based_heating.pdf`.
32. L. Sarran, K. M. Smith, C. A. Hviid, C. Rode, "Grey-box modelling and virtual sensors enabling continuous commissioning of hydronic floor heating", *Energy* 261 (2022) 125282. Local: `2022_DTU_floor_heating_apartment_fault_diagnosis_S0360544222021673.pdf`.
33. H. Karlsson, *Thermal modelling of water-based floor heating systems – supply temperature optimisation and self-regulating effects*, doctoral thesis, Chalmers, 2010. Local: `2010_Karlsson_floor_heating_self_regulation_Chalmers_thesis.pdf`.
34. F. Bünning et al. (Empa, ETH), "Physics-informed linear regression is competitive with two machine learning methods in residential building MPC", *Applied Energy* 310 (2022), arXiv:2110.15911v2. Local: `2022_Bunning_physics_informed_linear_regression_MPC_arXiv_2110_15911.pdf`.
35. M. Magni, J. P. Campana, G. L. Morini, "Dynamic simulation as a tool for the analysis of the interactions among the controllers of HVAC systems", *Building Simulation Applications BSA 2017*, bu,press, 2018, pp. 37 ff. Local, fetched by another agent: `bupress_9788860461360_05_TRV_pump_boiler_interaction.pdf`.
36. T. Benakopoulos, M. Tunzi, R. Salenbien, K. K. Hansen, S. Svendsen, "Implementation of a strategy for low-temperature operation of radiator systems using data from existing digital heat cost allocators", *Energy* 251 (2022) 123844, doi:10.1016/j.energy.2022.123844. Local: `2022_Benakopoulos_implementation_low_temperature_heat_cost_allocators.pdf`.
37. Center for the Built Environment, UC Berkeley, *Sequences of operations for high thermal mass radiant systems*. https://radiant.cbe.berkeley.edu/doc/add_resources/cbe_rad_soo.htm.
38. T. Rehm, T. Schneiders, F. Scholzen, "Datenerhebung und Analyse der Heizenergieeffizienz mit Smart Home Technologien", *18. Symposium Energieinnovation*, Graz, 2024. Local: `2024_Rehm_smart_thermostats_field_study_EnInnov.pdf`.
39. M. D. Knudsen, M. Fiorentini, S. Petersen, "A heat-measurement-free strategy for economic model predictive control of hydronic radiators", *J. Building Engineering* 97 (2024) 110694. Local: `2024_AarhusU_proxy_based_economic_MPC_radiators.pdf`.
40. T. M. Kull, M. Thalfeldt, J. Kurnitski, "PI parameter influence on underfloor heating energy consumption and setpoint tracking in nZEBs", *Energies* 13 (2020) 2068, doi:10.3390/en13082068, CC BY. Read, no row above: it only **states** that cooler water makes a floor's long reaction time longer still. Local: `2020_Kull_et_al_floor_heating_control_Energies_13_2068.pdf`.
