# 05. The curves of the emitters

Questions: Q4.1 to Q4.4 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

"p." is the printed page, "pdf p." the file's. "Conf." = confirmed, "corr." = corrected, "2nd" =
second-hand. Web pages were read through the fetch tool's extract. The calculations were redone by
hand (the guard refuses inline scripts); each is right unless a row says otherwise.

**Counts:** 98 findings checked; 68 confirmed; 26 corrected; 0 not supported; 0 not openable;
4 second-hand only.

---

## Q4.1 Curves by emitter

### Claims of the answer

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 1 | Curve against the outdoor temperature, fixed by the emitter and a design point | [3,5,6,10,12,13] | conf. | as in the rows below | "All sources" is too much: [1] and [4] find it by measuring |
| 2 | Floor: measured 35 ± 3 °C at −10 °C (31–45), rising 2 to 10 K from +15 to −10 °C | [1] | corr. | p. 60–65, Fig. 43 | Numbers right, but it is the **heat pump's** supply (axis "WP_Vorlauf"), with a buffer's or mixer's surcharge in it, from trend lines of 21 plants; not the temperature in the floor circuit |
| 3 | Floor: stated 30–50 °C at the design point | [2,3,5,14] | corr. | [2] p. 3; [3] p. 57, 129; [5] p. 19–21; [14] | 25–50 °C: IDM 25–35; SwissEnergy 30–50 at −8; Danfoss 35 at −10 and 45 at −30; Buderus default 45 (settable 30–60). The outdoor points differ |
| 4 | Radiators: about 39–56 °C at −10 °C in houses with a heat pump | [1] | conf. | p. 65, Fig. 44 | Read off a figure, 54 plants; the heat pump's supply again |
| 5 | Radiators: need of 53.1 °C (SD 8.7), 178 Dutch homes | [4] | conf. | p. 6, 8–9 | |
| 6 | Radiators: stated 50–75 °C by the building's age | [2,3,5] | corr. | [2] p. 3; [3] p. 57; [5] p. 19 | By age: SwissEnergy **35–70** at −8, Danfoss 50–65 at −10. Buderus' 75 is one default, not by age |
| 7 | Sources disagree on age: chosen by age, or "poorly correlated" | [2,3,4] | conf. | same | |
| 8 | Radiators **sized for cool water**: 35–40 °C at −8 °C | [2] | corr. | p. 3 | The row is radiator heating in buildings "Built after 2010"; nothing on how the radiators were sized |
| 9 | Well sized panel radiators at floor-like temperatures | [1] | conf. | p. 62 | |
| 10 | Fan convectors: tekmar 88 °C, Buderus 75 °C | [5,10] | corr. | [5] p. 19; [10] p. 18 | Only tekmar's "Fancoil" is one (air handlers included). Buderus' "Konvektor" is a convector without a fan |
| 11 | Floor and a towel radiator run at the floor's temperature | [1] | conf. | p. 45 | Two buildings. In one other plant the bathroom radiator hangs on the hot-water or combined store (p. 47, 54) |

### Rows

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 12 | 77 heat pumps in German **single-family** houses, 90–370 m²; floors 31–45, 28–38 at +15; radiators 39–56, 32–47 at +10; against EN 14825 | [1] | corr. | p. 34, 60–65 | 59 single-family, 13 two-family and 5 three-family houses, 90–380 m². The temperatures are right, as the heat pump's supply |
| 13 | Season means: 20 floor-led 16 at 29–35, 4 at 35–41; 42 radiator-led 30 at 34–45, 12 at 45–55 °C | [1] | conf. | p. 62 | Weighted by energy; the heat pump's supply |
| 14 | 45 mixed houses (30/5/10), one level set by the highest demand, floor on an admixing circuit | [1] | conf. | p. 47–48, 54 | The admixing circuit is on p. 54 and 75 |
| 15 | 53.1 / 8.7 / 49.6 / 55.3 / about 70; T = 36.2η + 32.2, R² 0.46 | [4] | conf. | p. 6, 8–9 | Calculated for 18 h of heating a day (a margin of a third); homes with an unbalanced floor heating were left out |
| 16 | Swedish 8 % and 87 %, 109 systems, Swiss 35–58 °C, up to 80 % in Denmark | [7] | conf. | p. 6–7 | |
| 17 | Table by age, at −8 / +15 °C | [2] | conf. | p. 3 | Written for caretakers, offices included |
| 18 | 65/60/50 and floor 35 °C at −10; six-point curves | [3] | conf. | p. 57, 129 | A milder factory curve (75/60/50/45/40/28) stands beside them |
| 19 | 30…75…85, floor 30…45…60 °C, −10 °C | [5] | conf. | p. 14, 16, 19–21 | Also there: foot point 25 °C, highest floor supply 48 °C |
| 20 | 75 / 45 °C; "floor" **only** for a mixed circuit | [6] | corr. | p. 32, 34 | Only recommended: "Es wird empfohlen, das Heizsystem Fussboden nur in Verbindung mit gemischten Heizkreisen zu aktivieren" |
| 21 | Slope: floor 0.2–0.8, low-temperature 0.8–1.6, delivered 1.4 | [8] | conf. | p. 24–25 | |
| 22 | 1.8 / 1.4 / 1.0 / under 0.5; floor's highest 50 °C | [9] | conf. | p. 82, 85 | |
| 23 | 49 / 60 / 88 / 82 / 71 °C; boiler not under 60, mixed not under 38 | [10] | conf. | p. 17–18 | The boiler's 60 °C holds for every kind but the floors; the 38 °C for the fan coil only |
| 24 | 0.4 gives 40 °C at −15; defaults 1.20 and 0.60 | [11] | conf. | 700/4 p. 13; 720/3 p. 6, 17 | |
| 25 | 105/125/150/180 °F at −10 °F = 41/52/66/82 °C at −23 °C; the misprinted ratio | [12] | conf. | p. 20 | 40.6 / 51.7 / 65.6 / 82.2 / −23.3 °C; the remark on 0.31 against 0.44 is right |
| 26 | Slope 0.3–0.5 / 1.0–1.2 / 1.4–1.6 | [13] | 2nd | p. 2 | Through Le 2025, from Bialozyt 2022; the file says so |
| 27 | Kromschröder 0.4–0.8, over 1.0, 1.20; IDM 25–35, 40–50, lowest 20–25 and 30 °C | [14] | conf. | p. 30; web page | Left out: IDM's "Standard radiators requiring 55–70°C" |
| 28 | Siemens RVD/RVL, **district heating**: 30 °C at +15, 60 °C at −5 | [15] | corr. | p. 4, lines 14/15 | Values right. The file is the installation instructions of a "Heating controller" RVL472, whose plants have boilers; it does not say district heating |
| 29 | Curve "defined by two or more parameters"; no starting values | [16] | conf. | cl. 3.9 | |
| 30 | 80.5 / 60.9 / 45.8 / 37.6 °C; bent slightly upwards | [17] | conf. | p. 19 (pdf 27), p. B-146 | An input of a one-room model with a solid-fuel boiler |
| 31 | Why a real supply stands above the ideal curve | [1] | conf. | p. 64 | It also names guidance by the room |
| 32 | Lowest supply at 20 °C outdoors: floor 20, radiators 22–23 °C | [2] | conf. | p. 4 | |
| 33 | Layouts: 1, 2 and 9 from [1]; nothing for 13 | [1,12] | corr. | p. 47 | [1] does speak for **13**: circuits connected apart can be fed in turn at levels of their own, which it calls more efficient |

## Q4.2 Setting and checking the curve

### Claims of the answer

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 34 | 3 °C at a time, two weeks, until somebody complains; Danfoss one step a day | [2,3] | conf. | [2] p. 1–4; [3] p. 129 | |
| 35 | Cold in frost: steeper slope; cold in mild weather: **a shift** | [2,9,18] | corr. | [9] p. 81; [18] p. 67; [2] p. 2 | Shift up **and** slope down: "level needs to be increased and the gradient decreased" [9]; "Steigung senken, parallel anheben" [18]. A shift alone overheats in frost |
| 36 | Siemens by itself: under 4 °C slope, 4–12 both, above 12 nothing; room sensor | [19] | conf. | RVA63 p. 113–114 | The thresholds are in the RVA63 text only |
| 37 | Three ways from data: heat use and output; the most open valve | [4,7,20–24] | conf. | rows below | |
| 38 | A model that learns **the house** | [13,25] | corr. | [13] p. 1–3; [25] | True of [25] only. [13] is a rule-based expert system on the boiler's own data; it "does not require … complex models" |
| 39 | A few cold rooms: mend them, not the curve | [2,7,21,22] | conf. | rows below | |
| 40 | Supply for the critical flats, or room (90 % quantile) | [20,21] | conf. | same | |
| 41 | What users must state to the controllers | [3,5,6,10] | conf. | same | In the manuals it is mostly the installer who states it |

### Rows

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 42 | Steps, critical rooms, 5 °C ≈ 2.5 °C, 2 ≈ 2, 3 ≈ 1, 4–6 % | [2] | conf. | p. 1–4 | |
| 43 | Lowest value with comfortable rooms; one step a day | [3] | conf. | p. 129 | |
| 44 | Four cases | [18] | conf. | p. 67, Table 12 | |
| 45 | Daily adaptation; reference room | [19] | conf. | RVA63 p. 113–114; RVS46 p. 68 | |
| 46 | Adaptive curve off by default; starting curve; right sensor | [11] | conf. | 720/3 p. 13 | Right page 13. It also needs the room influence set to "Erweitert" |
| 47 | η ≤ 0.63 → 55 °C; 0.57 kW per MWh; the technician | [4] | conf. | p. 6–10 | Calculated from measurements |
| 48 | **3 office buildings, measured**, +3.4 / −4.8 K, no complaints | [20] | corr. | whole | Tried in **one** building (A) for three days. The two figures are A's **calculated** curve; only valve openings were compared, and two radiators were near fully open. The other two were calculated |
| 49 | Season mean 41.6 °C if alike, 55 °C with the critical flats (told as measured) | [21] | corr. | p. 14–20 | Both are **calculated** means weighted by heat, 41.6 for December and January. Measured: the trial at 5–11 °C outdoors, 3 of 42 flats complaining |
| 50 | Critical radiators **need 15 K or more** above the average; 9 replaced → 50/27 °C | [22] | corr. | p. 75–84 | "approximately 15° C or more above the average" is the **log-mean difference**, not the supply, in houses 1 and 4. The 9 were in houses 2 and 4 |
| 51 | Valve < 0.3: 1 K down; > 0.5: 2 K up; at most 5 K; balance needed | [23] | conf. | p. 1766–1769 | |
| 52 | About 15 % less energy, **underheating alike** (−0.72 → −0.78; −0.88 → −0.93) | [24] | corr. | results | The third circuit is left out: under −0.31 → −0.19, but overheating **0.64 → 1.22** K·h/day. The 15 % comes from a regression at 5 °C, on little data for that circuit |
| 53 | 7 K lower on average; undersized radiator; factory settings | [13] | conf. | results | |
| 54 | 25 % ± 3.4, 10 sites | [25] | conf. | results | 3–51 % by site; the authors are the product's maker; it uses a room and a sun sensor |
| 55 | Curve by trying; "adjustment period" | [26] | conf. | pdf p. 16–17, 26 | The boiler burns oil |
| 56 | 12 blocks, 19 changes, 11.3 / 12.8 % | [27] | conf. | whole | |
| 57 | Weather compensation **is open loop**; "must be tuned" | [28] | corr. | p. 12 | Only "The most basic type" is open loop; with room compensation it is not |
| 58 | Curves changed by 1 to over 10 K; radiators room by room | [1] | conf. | p. 62; pdf p. 10 | Right page 10, not 6 |
| 59 | Whose need decides; what a complaint means | [2,7,20–22] | conf. | same | |
| 60 | Who may lower it: **the occupant** [2, 26] or a technician | [2,4,26] | corr. | [2] p. 1–4 | [26] yes. [2] speaks to caretakers and operators, who are to "Inform users" |
| 61 | The critical-room and valve methods were tested on **single-temperature** systems | [20,21,23,24] | corr. | [24] | [24]'s three circuits each had a mixing valve and set point of its own: layout 7, with radiators. The others: right |

## Q4.3 Converting an emitter's output

### Claims of the answer

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 62 | Power law with the logarithmic mean | [4,20–23] | corr. | [4] p. 5–6 | Right for [20–23]. [4] uses the logarithmic mean but **no exponent**: it takes the heat transfer from the measurement |
| 63 | Radiators ≈ 1.3 (1.2–1.4) | [23,29] | conf. | [29] p. 3 | For the "1.15–1.3 on four real ones" see row 72 |
| 64 | "Usual exponent understates plate radiators at low flow **and temperature**": 640 against 554 W | [34] | conf. | part 1 | +15.5 % is right; it is one point, 60/30/20. Part 2: generally up to about 10 % |
| 65 | 50 K → 30 K leaves 60 / 53 / 51 / 49 % | arithmetic | conf. | by hand | 60 / 53 / 51.5 / 48.9 % |

### Rows

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 66 | "1,0 < n < 1,05", n = 1 used | [30] | conf. | cl. 6.1–6.2, p. 9–10 | For pipes in the screed; a draft |
| 67 | Tile 31.9/26.2/23.3/21.7; carpet 38.4/29.4/24.9/22.5; n ≈ 1.07 | [35] | conf. | p. 22–23 | By hand 1.07 for tile, 1.04 for carpet |
| 68 | 11.1 W/m²K, 9 K → about 100 W/m² | [36] | conf. | p. 4–5 | |
| 69 | −19 / +18 / +49 / +98 % | [37] | conf. | p. 14 | By hand with n = 1 and a 10 K spread: −18.9 / +18.7 / +49.5 / +98.5 % |
| 70 | n 1.30/1.32/1.35 and 1.26/1.28/1.27; 640 / 554 W; limit 0.7 | [34] | conf. | part 1, Table 1 | |
| 71 | "EN 442 fits radiators without convection plates"; extended law ± 1 % (± 4 %), kind **laboratory** | [34] | corr. | part 2 | Both come from **simulation**, not the laboratory |
| 72 | Four real radiators, n 1.3 / 1.25 / 1.15 / 1.25, **makers' data** | [18] | 2nd | p. 81, Table 18 | Through klimaaktiv, from Inschlag 2012, one example system. The same table's outputs contradict them: radiator 3 (566 / 702 / 894 W) gives n ≈ 1.27–1.37, radiator 4 ≈ 1.30–1.39 (my arithmetic). Do not use 1.15 |
| 73 | 1.2–1.4, mostly 1.3 | [29] | conf. | p. 3 | |
| 74 | 1.1 at low temperature; 1.5 for a convector | [22] | 2nd | manuscript p. 12 | Assumed there, from "a recent study [42]" |
| 75 | "poorly visible" | [4] | conf. | p. 5–6 | |
| 76 | 1.2360 / 1.2477 / 1.2528; 282 / 374 / 576 W | [31] | conf. | data sheet | |
| 77 | 2.19 / 3.45 / 4.70 / 5.33 kW; n ≈ 1.0 and 1.1; 1.29 at 10 K | [33] | conf. | p. 33 (pdf 11) | n = 1.00 and 1.10 by hand, **at a 5 K drop only**. At 10 K the same table gives 1.29 kW at 40 °C and 3.10 at 50: n ≈ 1.7 on mean water; from 50 to 65 °C about 1.05. So no straight line at low flow |
| 78 | Fin-tube ^1.4; fan coil straight-line; 90 % at half flow | [32] | conf. | web page | Another source of the file, [27], uses 1.31 for baseboards and 1.2 for cast-iron radiators |

## Q4.4 Averaging the outdoor temperature

### Claims of the answer

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 79 | Makers tie the averaging to the building, not the emitter | [5,8,19,40,41] | conf. | rows below | [15] does not belong here (row 83) |
| 80 | "Speaks against averaging but settles nothing" | [39] | corr. | pdf p. 6, 13 | It compares the **higher** of a moving average and a forecast ("depending on which is higher") with the present value, and **both** companies also steer by room sensors in the flats. It says nothing on averaging as such |
| 81 | "The buildings' own time constants are **much longer** (25–209 h)" than the makers' 10–50 h | [38,43] | corr. | [43] Table 1; [38] p. 3 | The ranges overlap: [43]'s own table gives a light 1980s house **9 h**, and [38]'s light building 25 h is a maker's "medium". Right for heavy buildings and for the two measured blocks |
| 82 | No source for floor against radiators, or for one boiler with both | – | conf. | all sources of Q4.4 | None of those read says anything; the free part of [16] has no clause on it |

### Rows

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 83 | 10 / 25 / 50 h, default 20: **outdoor averaging**, district heating | [15] | corr. | p. 7, line 63 | Values right. The line is the building's time constant under "Space heating"; the document does not say that it averages the outdoor temperature, nor is it for district heating |
| 84 | Default 15 h (0–50); > 20 h **the plant** answers slowly | [19] | corr. | RVS46 p. 103 | ">20 hours: The **room temperature** responds more slowly" |
| 85 | Every 10 min; ½ + ½ heavy, ¾ + ¼ light (default) | [19] | conf. | RVA63 p. 112, 211–212 | |
| 86 | Actual temperature's share fixed at 50 % | [40] | conf. | ManualsLib p. 437, extract | The building's time constant can be set beside it |
| 87 | Light / medium / heavy, one setting, no hours | [5,41] | conf. | RC310 p. 14; EMS plus p. 14 | Default medium |
| 88 | Mean of actual and damped, average building | [8] | conf. | p. 60, 48 | |
| 89 | 3 °C/h (1–6), rising and falling apart, off by default | [9] | conf. | p. 88, 155 | Its purpose: no overload when warm wind or sun reaches the sensor |
| 90 | 24 h moving mean plus k·(T − T 24 h ago) | [42] | corr. | claims and description, web | Formula right. Left out: the device it describes is the **charging of a night-storage heater** (claim 11), not a heating circuit's supply |
| 91 | 6, 12 and 24 h **compared**, 24 h best; the higher value; 6.9 %; lower indoor temperature; 25 / 66 / 160 h | [38] | corr. | abstract; p. 3, 20–22 | 6 and 12 h are only drawn as curves; the saving is worked out for 24 h alone, for **two** buildings, "a theoretical result". 24 h was chosen "because of the variation length of the outdoor temperatures"; no room was measured. It adds that steadier heating could also be better for the rooms |
| 92 | "Significantly less"; "could not be determined"; no averaging time | [39] | conf. | pdf p. 6, 13 | See row 80 |
| 93 | 209 and 120 h | [43] | conf. | p. 3–4 | Fitted by a model; only the first block is said to stand in Västerås |
| 94 | 9 to 181 h, up to 626 h | [43] | 2nd | Table 1 | Through Cederbladh, from Johra et al. 2019; the file says "cites" |
| 95 | Danfoss: mass for start and stop times only | [3] | conf. | p. 73 | |

## Questions the publications ask

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 96 | 1: Olesen controls the mean water temperature; flow matters as much | [33–35] | conf. | [35] p. 4 of the file | |
| 97 | 2 to 6 | [1,2,4,7,19,22,23] | conf. | as rows 31, 36, 39, 51, 59 | In 6, the floors' 28–38 °C is the heat pump's supply |
| 98 | 7: the higher value answers warming at once, cooling late | [9,38] | conf. | [38] p. 20 | The reasoning is the file's own, and right |

---

## "How sure", per question

| Question | The file | Mine | Why |
|---|---|---|---|
| Q4.1 radiators, level under the makers' defaults | strong | strong | three bodies of data |
| Q4.1 floors, the same | strong | **fair** | only [1] measured floors, and that at the heat pump, not in the circuit |
| Q4.1 starting curves | fair | fair | |
| Q4.1 radiators sized for cool water | fair | **weak** | [2] speaks of buildings after 2010; only one sentence of [1] is left |
| Q4.1 fan convectors, towel rails | weak | weak | fan convectors: one maker, not two |
| Q4.2 from the rooms | fair | fair | |
| Q4.2 from heat use and radiator output | strong | **fair** | [4] and the curves of [20, 21] are calculated; tried for three days in one office (outdoors about freezing, by the axis of its Fig. 8), and for a few days in one block at 5–11 °C outdoors. Neither trial met hard frost |
| Q4.2 from the valves | fair | fair | the one measured test overheated more in one of three circuits |
| Q4.2 floors | weak | weak | |
| Q4.3 radiators | strong | strong | |
| Q4.3 floors | strong | **fair** | all calculation on EN 1264, and only its draft's sample was read; no output measured |
| Q4.3 towel rails | fair | fair | |
| Q4.3 fan coils | weak | weak | and not a straight line at low flow (row 77) |
| Q4.4 tied to the building | fair | fair | one source fewer |
| Q4.4 best time | weak | weak | no source measured it |
| Q4.4 floor against radiators | none | none | |

## What an answer leaves out that matters for a home

- **Q4.1:** the German field data are the heat pump's supply. A buffer or a mixer lies between it and the emitter, so
  they are no measure of what a floor circuit on a gas boiler needs.
- **Q4.1:** ordinary radiators at 55–70 °C stand in the very IDM page quoted for its low values [14].
- **Q4.1, layout 13:** [1] p. 47, feeding circuits in turn at levels of their own (row 33).
- **Q4.2:** cold rooms in mild weather need two changes, not one (row 35).
- **Q4.2:** in the one measured test of the valve method one circuit's overheating nearly doubled (row 52).
- **Q4.2:** the supply calculated from heat use and radiator output [20, 21] was not tried in hard frost, where a mistake
  means a cold house.
- **Q4.3:** a fan coil's output collapses at low flow and cool water (row 77): −41 % at 40 °C when the drop goes from
  5 to 10 K, but −10 % at 50 °C.
- **Q4.3:** the exponent of convectors is given as 1.31, 1.4 and 1.5 by three of the file's own sources.
- **Q4.4:** taking the higher of mean and present lowers the room temperature by how much "is difficult to say" [38]:
  the savings quoted are partly heat not delivered.

## Sources

All in `research/literature/` of the main project unless a web page is named. "Own study only" where no licence is stated.

1. Fraunhofer ISE (2025), *WP-QS im Bestand*, final report, 241 pp. `2025_Fraunhofer_ISE_WP-QS_im_Bestand_Schlussbericht.pdf`. No licence noted.
2. SwissEnergy / SFOE (07/2022), *Operational optimisation – heating: Set the heating curve*, 4 pp., https://pubdb.bfe.admin.ch/en/publication/download/9982. `BFE_Operational_optimisation_heating_set_the_heating_curve.pdf`
3. Danfoss (2021), *Operating Guide ECL Comfort 210/296/310, A231/A331*, AQ000086469805en-010501. `2021_Danfoss_ECL_Comfort_210-296-310_A231-A331_operating_guide.pdf`
4. Pothof, Vreeken, van Meerkerk (2023), *Data-driven method for optimized supply temperatures in residential buildings*, Energy 284, 129183, doi:10.1016/j.energy.2023.129183. CC BY-NC 4.0. `2023_Pothof_et_al_Data-driven_supply_temperatures_dwellings_Energy.pdf`
5. Buderus (2016), *RC310 Installationsanleitung*, 6720864703. `i28-outdoor/buderus-rc310/rc310-installation.pdf`
6. Buderus (2012), *Logamatic 4321/4322 Serviceanleitung*, 6 720 803 705. `2012_Buderus_Logamatic_4321-4322_Serviceanleitung_6720803705.pdf`
7. Østergaard, Smith, Tunzi, Svendsen (2022), *Low-temperature operation of heating systems to enable 4th generation district heating: A review*, Energy 248, 123529, doi:10.1016/j.energy.2022.123529. `2022_Oestergaard_et_al_Low_temperature_operation_heating_systems_Energy.pdf`
8. Viessmann (2019), *Vitotronic 200-H HK1B/HK3B Montage- und Serviceanleitung*, 5727230. `i28-outdoor/viessmann-vitotronic200h/serviceanleitung-vitotronic200h-hk1b-hk3b.pdf`
9. Samson, *TROVIS 5579*, EB 5579 EN. `Samson_TROVIS_5579_EB5579EN.pdf`
10. tekmar (2007), *House Control 422 installation manual*. `tekmar_422_House_Control_installation_manual.pdf`
11. Vaillant, *VRC 700/4*, 0020200781_02, `i28-valve/vaillant/vrc700-4-installation.pdf`; *sensoCOMFORT VRC 720/3* (2026), 0020334315_06, `2026_Vaillant_sensoCOMFORT_VRC_720-3_Betriebs-_und_Installationsanleitung_0020334315_06.pdf`
12. Caleffi (2014), *idronics 14: Controlling hydronic systems*. `2014_Caleffi_idronics_14_Controlling_hydronic_systems.pdf`. In Fig. 5-4 the slab floor's printed ratio (0.31) does not fit its printed 105 °F (that would be 0.44); the temperatures are quoted here, not the ratio.
13. Le, Scheunemann, Anisits (2025), *Adaption of the heating curve for heating systems*, IBPSA Building Simulation 2025, doi:10.26868/25222708.2025.1141. `2025_Adaption_of_the_heating_curve_IBPSA_BS2025_1141.pdf`
14. Elster Kromschröder (2013), *Lago 0321*, `i28-valve/kromschroeder/kromschroeder-lago-0321.pdf`; IDM, *Weather compensation in heat pump controls*, https://www.idm-energie.at/en/heat-pump-control/weather-compensation/ (read 2026-12-24)
15. Siemens (2002), *RVD/RVL basic documentation*. `Siemens_RVD_RVL_basic_documentation_c0DsX6J7.pdf`
16. CEN (2022), *EN 12098-1:2022 Controls for heating systems – Part 1*, public sample (12 pp.), https://cdn.standards.iteh.ai/samples/72332/433da3b77ad342b7a9c3a00d547ea418/SIST-EN-12098-1-2023.pdf. © CEN. `2023_CEN_EN_12098-1_2022_sample.pdf`
17. Gerbig (2026), dissertation, University of Rostock. `2026_Gerbig_Dissertation_Rostock_RL_pump_control.pdf`
18. klimaaktiv, *Leitfaden Wärmeverteilung/Hydraulik*. `2022_klimaaktiv_Leitfaden_Waermeverteilung_Hydraulik.pdf`
19. Siemens (2000), *RVA63.242 Basisdokumentation*, CE1P2373D, `i28-outdoor/siemens-rva63/rva63.242-bedienungsanleitung.pdf`; Siemens (2014), *RVS46 User Manual*, CE1U2353en, `i28-outdoor/siemens-rvs46/user-manual-rvs46.pdf`
20. Stock, Althaus, Johnen, Xhonneux, Müller (2023), *Method development for lowering supply temperatures in existing buildings using minimal building information and demand measurement data*, arXiv:2311.01800v2. `2023_Stock_et_al_Lowering_supply_temperatures_minimal_building_information_arXiv.pdf`
21. Benakopoulos, Tunzi, Salenbien, Hansen, Svendsen (2022), *Implementation of a strategy for low-temperature operation of radiator systems using data from existing digital heat cost allocators*, Energy 251, 123844, doi:10.1016/j.energy.2022.123844. `2022_Benakopoulos_et_al_Min_supply_temperature_radiators_heat_cost_allocators_Energy.pdf`
22. Østergaard, Svendsen (2016), *Replacing critical radiators to increase the potential to use low-temperature district heating*, Energy 110, 75–84. `2016_Ostergaard_Svendsen_Replacing_critical_radiators_LTDH_Energy.pdf`
23. Huchtemann, Streblow, Müller (2013), *Adaptive supply temperature control for domestic heat generators*, BS2013, Chambéry. `2013_Huchtemann_Streblow_Mueller_Adaptive_supply_temperature_control_valve_position_AIVC.pdf`
24. Boegli et al. (2022), *Smart thermostatic valves based heat generator control to cut heating bills*, CLIMA 2022, doi:10.34641/clima.2022.413. CC BY 4.0. `2022_Boegli_et_al_Smart_thermostatic_valves_heat_generator_control_CLIMA.pdf`
25. Lindelöf et al. (2015), *Field tests of an adaptive, model-predictive heating control system*, CISBAT 2015. `2015_Lindelof_et_al_Field_tests_adaptive_MPC_heating_CISBAT.pdf`
26. Butcher (2004), *Hydronic baseboard thermal distribution system with outdoor reset control*, Brookhaven National Laboratory, https://www.osti.gov/servlets/purl/15010018. US government work. `2004_Butcher_BNL_Condensing_boilers_baseboard_outdoor_reset.pdf`
27. Roth, Kromer (2024), *Using connected boiler data to accurately quantify overheating and energy savings from outdoor air reset curve changes in multi-family buildings*, ACEEE Summer Study. © ACEEE. `2024_ACEEE_Connected_boiler_data_outdoor_air_reset_curve_changes.pdf`
28. BRE (2017), *Evidence gathering – compensation and TPI heating controls*. `2017_BRE_Compensation_and_TPI_heating_controls_evidence.pdf`
29. Tahersima et al. (2011), IEEE CDC. `2011_Tahersima_Eliminating_oscillations_TRV_radiators_CDC.pdf`
30. CEN (2021), *FprEN 1264-2:2021 Water based surface embedded heating and cooling systems – Part 2*, public sample (13 pp.; its pages carry prEN 1264-2:2020), https://cdn.standards.iteh.ai/samples/67087/575134dbb60e431486b6ccd16b64a314/kSIST-FprEN-1264-2-2021.pdf. © CEN. `2021_CEN_FprEN_1264-2_sample.pdf`. The draft; the published EN 1264-2:2021 was not read.
31. Stelrad (2024), *Matte Black Towel Rail* data sheet, https://www.stelrad.com/wp-content/uploads/2024/09/28968_Stelrad-HS-Matte-Black-Towel-Rail-Web.pdf. `2024_Stelrad_Matte_Black_Towel_Rail_datasheet.pdf`
32. Caleffi (21 Oct 2024), *Estimating heat emitter output*, https://www.caleffi.com/en-us/node/13006 (web page, read 2026-12-24)
33. Baxi, *Dati prestazionali IQF* (fan coils), 15 pp., `Baxi_IQF_fan_coil_performance_data.pdf`; address in the INDEX row below. The 45 °C / 5 K figure in its table breaks the row's order and was not used.
34. Gritzki et al. (2021), REHVA Journal 01/2021 pp. 46–53 and 04/2021 pp. 47–54 (web, rehva.eu)
35. Olesen (2002), *Radiant floor heating in theory and practice*, ASHRAE Journal, July 2002. `2002_Olesen_Radiant_floor_heating_in_theory_and_practice_ASHRAE.pdf`
36. Danfoss (06/2009), *Planning underfloor heat: handbook*, VGCTC202 / AG000086464394. `Danfoss_AG000086464394_floor_heating_application_guide.pdf`
37. Gabanyi (05.05.2022), SPRIND validation of flow control for floor heating, AP 1 + AP 2. `SPRIND_Gabanyi_Validierung_Massenstromregelung_Fussbodenheizung_AP1_AP2.pdf`
38. Hilding, Nilsson (2009), *Analysis and development of control strategies for a district heating central*, MSc thesis EX078/2009, Chalmers, https://publications.lib.chalmers.se/records/fulltext/99408.pdf. `2009_Hilding_Nilsson_Control_strategies_district_heating_central_Chalmers_MSc.pdf`
39. Olsson, Filipsson, Trüschel (2023), *Feedback control in Swedish multi-family buildings …*, Energies 16(18), 6747, doi:10.3390/en16186747. MDPI (open access). `2023_Olsson_Filipsson_Truschel_Feedback_vs_feedforward_heating_control_multifamily_Energies.pdf`
40. Siemens, *LMS14* user documentation, ManualsLib p. 437 (web)
41. Buderus (2022), *Planungsunterlage EMS plus*, 6 720 822 108. `i28-outdoor/buderus-ems-plus/planungsunterlage-ems-plus.pdf`
42. Vaillant, patent AT 398858 B (1992/95) (web)
43. Cederbladh, Dahlberg, Vouros, Kyprianidis, Saletti, Morini (2023), *Optimal indoor temperature flexibility for thermal peak shaving in buildings connected to the district heating network*, SIMS 64, Västerås, https://ecp.ep.liu.se/index.php/sims/article/download/755/660/772. `2023_SIMS_filtered_outdoor_temperature_peak_shaving.pdf`
