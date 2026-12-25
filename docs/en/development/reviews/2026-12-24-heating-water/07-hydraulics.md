# 07. Flow and hydraulics; layouts 9, 10 and 13

Questions: Q5.1 to Q5.3, Q10 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Pages are the PDF's pages. "Conf." = confirmed, "corr." = corrected, "not supp." = not supported,
"2nd" = second-hand. Web pages were read through the fetch tool's extract, as in the file checked.
All conversions and calculations were redone; every one is right unless a row says otherwise.

**Counts:** 113 findings checked; 90 confirmed; 20 corrected; 1 not supported; 0 not openable;
2 second-hand only.

---

## Q5.1 Division of the flow

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 1 | Too low a pressure drop: too much flow there, less for the others, a warmer supply needed | [1] | conf. | p. 5 | Stated in an introduction, for heat pumps |
| 2 | 160 heat pumps, about 15 % as expected; flow and curve the main reasons | [1] | 2nd | p. 5 | Through [1], from Poulsen et al. 2017. The page adds "besides installation errors and too small heat emitters", which the file leaves out |
| 3 | Uncoordinated valves make the flow fluctuate, more so with warmer water | [1] | conf. | p. 5 | The example named is manifold valves of a floor |
| 4 | Manifold under pressure: circuits influence one another, cure a regulated differential pressure; sum of flows is the boiler's; balancing harder; used for one-family houses, condensing boilers, radiators with a floor | [2] | conf. | p. 33–34 | |
| 5 | A zone valve closes: total flow falls, flow in the open zones rises at once; its size depends on the system; a lifted closed valve lets warm water through | [3] | conf. | p. 20–21 | |
| 6 | A pump regulated by pressure largely removes this | [3] | conf. | p. 24 | "operating point stabilizes so that differential pressure remains unchanged" |
| 7 | Floor circuit: 6,860 / 6,180 / 2,950 Btu/h at 2.0 / 1.0 / 0.2 gpm, 105 °F | [4] | conf. | p. 8 | The same page: at low flow the heat "is a strong function of flow rate", so "only weakly" holds for the upper half of the range alone |
| 8 | Hand-set valves: flow in the others rises; pressure-independent ones: it stays | [4] | conf. | p. 24–25 | Fig. 3-24 gives numbers the file does not: one of four circuits (8 of 22 gpm) closes, the others go from 6 to 6.2, 4 to 4.5 and 4 to 4.6 gpm |
| 9 | For the same heat a floor needs more flow | [5] | 2nd | p. 14 (printed 4) | Through Karlsson, from Olesen et al. 2009; the file says so |
| 10 | Pump with three times the head: valves near their closed end, "on-off controls"; bedroom over 20.8 °C 1,865 to 3,616 h | [6] | conf. | p. 5, Table 3 | |
| 11 | Pump with falling pressure: 1,865 to 1,526 h, more hours too cool | [6] | conf. | p. 5–6, Table 4 | |
| 12 | Mean flow 20–30 % of the design flow | [7] | conf. | p. 49 | Stated, "ca.", with no measurement shown |
| 13 | Radiators and floor on one line with thermostatic valves, one pressure-regulated pump all season; same nominal supply temperature | [29] | corr. | p. 45–46, drawing 4-19 | The words are right. Left out: in both drawings a hydraulic separator stands between the heat source and this circuit. It is layout 1 **behind** 9, not fed straight from a boiler. Drawn: eight radiators and one floor loop |
| 14 | Danfoss: radiator valves set by the radiators' heat; relief valve 20 kPa; pump 20 kPa at 1,000 l/h | [28] | conf. | p. 5, 8, 10–11 | The page's title is "floor heating **with hybrid**, manifold in the living room"; the source drawn is a boiler and/or a heat pump |
| 15 | Thermostatic valves "can influence" the set balance; closing radiators by hand changes total flow and division | [31] | conf. | p. 20, 23 | The report itself says (p. 23) that the literature gives too little for clear statements on these parameters |
| 16 | "No measured or simulated division was found" | – | conf. | – | Nothing in the sources opened contradicts it |

## Q5.2 Least flow

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 17 | Under 1–1.5 l/kW a least flow is needed; often not stated; depends on return, limit, power, water held; the means named | [8] | conf. | p. 5 | |
| 18 | With a bypass 35: 87.8 % and 85.0 %; without 23: 91.8 % and 89.0 %; opens over wide parts of part load; loads 8.2 / 10.1 % | [7] | conf. | p. 7, 49 | The authors call it "statistically secured by the high number of installations" |
| 19 | Pressure-regulated pumps: 88.7 % with, 91.3 % without | [7] | conf. | p. 51 | 28 and 31 installations |
| 20 | By emitter: floors 91.5 %, radiators 89.8 %, both 90.3 %; standby losses | [7] | corr. | p. 55–57 | Numbers right, the condition left out: "only **three** of the installations" have floors alone; "a statistically secured statement … is therefore not possible". 40 with radiators, 15 with both |
| 21 | Laboratory: 11.3 / 12 starts/h at 344 l/h; 4.6 at 103 l/h; with bypass 4.1 and 6.7; use 107.6 against 103.4 %; return 1–3 K warmer; flue gas unchanged | [12] | conf. | p. 2–5, Figs. 6–10 looked at | The start counts are printed in the figures, not read off a curve. The 1–3 K hold at the burner's start; in Fig. 9 the boiler's return then peaks some 8 K above the circuit's |
| 22 | "The bypass did not reduce condensing" | [12] | conf. | p. 4 | The maker's inference from equal flue gas temperatures; condensate was not given |
| 23 | Model boiler off below 1/12 of its flow; 1,355 / 668 / 1,016 starts at 60 / 70 / 80 °C; the cause at 80 °C | [6] | conf. | p. 2–4, Table 2 | At 60 °C the model's fixed 15 min between two starts sets the number |
| 24 | Remeha limits the difference and the rise, so no demand on the flow | [9] | conf. | p. 18 (printed 16) | p. 16: when the flow is too small (difference 50 °C or more) the boiler blocks for 10 minutes |
| 25 | "Two others give 0 l/h" | [10] | corr. | GB162 p. 55; Worcester p. 61 | One boiler, not two: both manuals are for the **GB162** (Buderus USA, Worcester UK), 47 to 100 kW, larger than a home's |
| 26 | A single GB162 "must be installed with the low loss header" | [10] | conf. | GB162 p. 11, 13 | |
| 27 | Direct cool zone: check the flow, perhaps add a pump; safety thermostat at least 2 m away; bypass open from the factory | [11] | conf. | p. 8, 20, 45 | The thermostat is optional ("suitable to add"). 4.2 to 20.8 kW is the heat **input** |
| 28 | Vaillant: 195–345 l/h at least power, 530–1,511 at nominal; "nominal, **not** a least flow" | [13] | corr. | p. 8, 17 | Table right, conclusion wrong. §7.2, under the diagram that marks these same nominal flows: "The flow rate must not fall below the value in the diagram." A bypass at least 1.5 m away is on the list of parts to install |
| 29 | Automatic bypass where all flow can stop and none is inside; 3 m circuit; constant pressure enough otherwise | [14] | conf. | p. 1 | Also: with a pump at fixed speed a bypass is required where valves can much reduce the flow |
| 30 | At least 3 gpm; condensing range about 53 % of the season (computed) | [15] | conf. | p. 14–15 | Earlier study; Ithaca, New York; 180 °F factory curve |
| 31 | "**Without** the primary loop the pumps gave no more than 1.5 gpm upstairs" | [15] | corr. | p. 74 | The 1.5 gpm was reached with the loop or tank **in place**: "If the primary loops had been eliminated, the system pressure would have been even higher, resulting in even lower flows" |
| 32 | Towel rail 2,000 against 16,000 Btu/h; the buffer gives a "trickle" | [3] | conf. | p. 33–34 | It is about power, not a least flow |
| 33 | Intergas table: l/h by set power; bypass "for example"; the floor's section says the same | [30] | conf. | p. 17, 60 | The 25 % row exists for the 30 and 36 only |
| 34 | About 29 l/h per kW set (own division) | [30] | conf. | p. 60 | 28.7 in every row: a 30 K drop |
| 35 | Danfoss: 40 l/h and 4 l per kW of the least power; heat pump 175 and 10 | [28] | conf. | p. 7, 9 | The pages speak of the water through the whole system |
| 36 | With a floor manifold: relief valve 20 kPa, the buffer holds all the water | [28] | conf. | p. 8–9 | "since no radiator is left open" is the file's reading of the comparison with system 1 |
| 37 | Separator where the boiler lets through less than the circuits take, e.g. wall-hung with a floor | [32] | conf. | web page | |
| 38 | Separator "in any case" where the design flow exceeds the boiler's greatest; the 300-W needs nothing for a least flow | [34] | conf. | p. 20, 95 | |
| 39 | Most boilers have a least flow, often only in the manual; "no demands" indicates an inner overflow | [36] | corr. | p. 7 | Left out on the same page, and it bears on row 24: some makers "limit the rise of temperature over time, which **in fact equals** the demand for a least flow" |
| 40 | "Two makers do give figures" | [28][30] | corr. | – | Three: Vaillant too (row 28) |
| 41 | "The two sides on the bypass" | [7][12] | conf. | p. 7; p. 4–5 | p. 57 of [7] adds a likely cause: Vaillant's boilers, for which a bypass is advised or built in, did worse as a make |

## Q5.3 Bypass, separator, buffer, pump

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 42 | Separator: three cases, formulas 6-2 and 6-3 | [16] | conf. | p. 39–42 | |
| 43 | Examples 136 °F and 123.3 °F | [16] | conf. | p. 41–42 | Both redone |
| 44 | Separators to be avoided for condensing boilers; boiler pump by the return | [2] | corr. | p. 21, 55, 63 | "**only** fit well with several heat sources" is more than the source, which says "advantageous with several". Left out: it often cannot be done without them (p. 55, 63) |
| 45 | Same two directions; hydraulic, not thermal decoupling; pump slows above 45 °C return | [17] | conf. | p. 2–4 | The example is a block of 15 flats, 94.5 kW |
| 46 | House on a separator, 669 h, about 2 kWh/(m²·a) above the mean | [7] | conf. | p. 148 | "One reason **can** be" the separator, beside little use in summer |
| 47 | Boiler through a buffer: 23.8 against 15.9 | [7] | conf. | p. 7, 152 | |
| 48 | 1.082 with buffer, 2.230 with loop; 69.8 and 72.5 %, ± 11 % | [15] | conf. | p. 32, 57, 60, 68 | Same table: setback 1.133 against constant temperature 2.223, as large an effect; and the buffer ran with the slowed controls too (p. 68) |
| 49 | 25 l: about 70 % (50 °C) or 90 % (65 °C) fewer starts; little above 200 l; 65 °C costs 2–3 % | [18] | corr. | p. 12–14, 23–24 | Numbers right, layout left out: a boiler held at a **constant** 50 or 65 °C with a **mixing valve** before the radiators |
| 50 | "A 2 l separator changes the starts little and lowers the efficiency **slightly**" | [18] | corr. | p. 19–20, Fig. 3.1 looked at | The text says "slightly lower"; the figure's table gives boiler 0.98 to **0.92** and system 0.87 to **0.81**: 6 points. Starts fall from about 25,000 to 21,000 (read off the bars) |
| 51 | Buffer "halves the starts or better but gave no measured saving" | [15][18] | conf. | as above | [18] is simulated: the boiler gains with volume, the system loses |
| 52 | Three pumps: 99.18 / 99.14 / 99.04 %; 13 / 10 / 5 kWh | [6] | conf. | p. 6, Table 4 | |
| 53 | The modulating pump's fuel benefit was "not seen … nor in simulation" | [6][7] | corr. | [6] p. 6, Table 4 | True of the boiler's **efficiency**. The fuel did fall: 9,907, 9,857, 9,723 kWh, with less heat delivered and cooler rooms (bathroom too cool 1,300 to 3,000 h) |
| 54 | The circuits' pump may need a bypass on its own side | [10] | conf. | p. 16 | |
| 55 | Boiler's flow 10–30 % lower; T1 > T3, returns about equal; boiler pump at constant speed | [34] | conf. | p. 95 (drawing's list); p. 10, 18, 26 | |
| 56 | "At least 10 to 30 % lower" | [32] | conf. | web page | Its aim: no supply water mixed into the return |
| 57 | 0.8 to 0.6 times | [33] | conf. | web page | "in most cases" |
| 58 | Usual practice 20 % higher on the boiler's side; return 4–8 K warmer at the design point, more at part load | [36] | conf. | p. 19, 30–31 | It is said "especially" of middle and larger plants. By my reckoning 20 % more flow warms the return by a sixth of the supply–return difference, so 4–8 K means 24–48 K; with 10–20 K, as in a home, 2–3 K |
| 59 | Falling flow hidden from the boiler; a buffer first makes it raise its power | [36] | conf. | p. 24, 31 | |
| 60 | Matching the flows: about 5 % gas | [36] | conf. | p. 31 | Simulated, unpublished in-house work |
| 61 | "The sources differ" on the way to set it | [32][33][34][36] | conf. | – | Floß tells the usual practice in order to criticise it; he does not advise it. All four want no overflow into the return |

## Q10, layout 9

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 62 | Widely described; every circuit offered the same supply | [2][16][17] | conf. | [16] p. 32, 44 | |
| 63 | Small floor load: supply unmixed, return warmed; many open: supply cooler | [16][17] | conf. | [16] p. 40–41; [17] p. 4 | |
| 64 | The boiler's least flow is taken care of | [8][16] | corr. | [8] p. 5 | [8] says it, and [36] p. 7; not found in [16] |
| 65 | 24 °F (13 K) at a flow ratio of 2.5 | [16] | conf. | p. 41 | |
| 66 | Caleffi: sensor in the separator's top or on the circuits' outlet | [16] | conf. | p. 41 | Conditional: "**if** the boiler firing rate is to be modulated based on the supply temperature to the distribution system" |
| 67 | Setting for the sensor's place; without it the pump runs all the time | [19] | conf. | RC310 text, "Fühler hydr. Weiche install."; MM100, T0 | The manuals are Buderus's; "Bosch" was not opened. The boiler's **setpoint** is not mentioned there |
| 68 | Vaillant shows a system flow temperature | [20] | conf. | §8.2.22 | |
| 69 | Weil-McLain: system sensor default in a network, boiler's own for local demands | [21] | conf. | p. 14 | |
| 70 | Viessmann: circuit's setpoint from curve, outdoor, room, mode; boiler follows the circuit without mixer; with the separator's sensor "the setpoint is controlled to it"; a limiter caps the boiler; 1,200–1,300 l/h | [35] | conf. | 4802643 p. 1; 4802645 p. 1; 4802667 p. 1–2 | |
| 71 | Sensor compulsory with a separator | [34] | conf. | p. 99, 102 | |
| 72 | Wolf: boiler temperature control (01, 02), collector control (11, 12), E2 | [38] | conf. | p. 48 | 11 and 12 also cover a heat exchanger ("Systemtrennung"): of use for layout 12 |
| 73 | A12/815: "no separator control", may be undersupplied | [37] | conf. | p. 13, 45 | The sentence after it ("a boiler held at the curve …") is the file's inference |
| 74 | Floß: burner by the boiler's own supply; proposal 5 K above, pump holds the circuits' supply | [36] | conf. | p. 24, 31 | |
| 75 | Buffer measured instead of the boiler | [3] | conf. | p. 33 | |
| 76 | "Makers regulate to the circuits' side (Viessmann, Wolf, Buderus, **Vaillant, Caleffi** alike)" | [16][20][34][35][37][38] | corr. | as above | Holds for Viessmann, Wolf, Buderus. Vaillant's paragraph only lets the installer **read** the value; Caleffi's is conditional and about where the sensor sits |

## Q10, layout 10

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 77 | Towel rail before the bathroom floor; 115 °F, 100 °F on average, buffer 95–105 °F | [22] | conf. | web page | The heat comes from a geothermal **heat pump**; the file does not say so |
| 78 | DTU: a floor on another floor's return | [23] | conf. | p. 6 (paper's 4) | |
| 79 | Vasco warns against "the unwanted form" of this layout | [25] | corr. | p. 23, looked at | Another thing: the floor unit's **pump** in series with the primary pump and radiator valves, cured by a bypass that separates them. No floor fed from a radiator's return |
| 80 | "each time a heat emitter … goes from inactive to active …" | [24] | conf. | p. 22 | |
| 81 | "A valve that stops the flow in a pure series circuit stops it for all" | [24] | not supp. | p. 17–19 | p. 18 says an emitter of **high flow resistance** restricts the whole circuit. True by plain hydraulics, but the file's inference |
| 82 | Subtract each emitter's drop, size for the entering water | [24] | conf. | p. 17, 22 | |
| 83 | "Usual design drop of such a circuit": 20 °F in North America, 30–40 °F in Europe | [24] | corr. | p. 18 | 20 °F is for series circuits. For Europe the source speaks of "hydronic distribution systems" in general |
| 84 | Strzeszewski: 70, 50, 40 °C; limiter; valve; 29–33 °C | [39] | conf. | p. 2, drawing looked at | |
| 85 | "In print after all, **twice**" | [39][40] | corr. | [40] p. 126 | Once. The second is radiators then fan coils, as the file itself says further on |
| 86 | Radiators then fan coils: bypasses, warmer return at a lower supply, gains by design temperatures | [40] | conf. | p. 126, 129–130 | Behind a district heating exchanger, found by drawing |
| 87 | Sports building "with floor heating placed in the second level gained 4 °C", otherwise more than 5 | [40] | corr. | p. 5–7, drawing looked at | The gain is of the whole cascade of eight loads (1,440 kW), against all in parallel. In the 4 °C case the second level held an air handler (210 kW), a pool (30) and a day-care floor (**45**); the 5.3 °C case added a 150 kW floor under a car park |
| 88 | One-family houses "almost insignificant", small fan-coil load | [40] | conf. | p. 7 | |
| 89 | DTU: 28.6 °C, over 80 % of the season, 25.6 against 25.7 °C, "very impractical" | [23] | corr. | p. 8–10 (paper's 6–8) | Results right. "Bathroom floors at 30 °C, the other floors at 24 °C" are the **water's** supply temperatures; the floors' surface is 27.5–29 °C in the bathrooms. Results are for November to February |

## Q10, layout 13

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 90 | Intergas: three-way valve divides the heat over both zones; alternately when both ask, continuously when one does; two thermostats; floor without its own pump | [30] | conf. | 2024 p. 19; 2022 p. 18; drawings looked at | |
| 91 | Second kit: two-way valve; radiators get the same cool water "as a base" | [30] | conf. | p. 19 | |
| 92 | P035, P036, P050, P060, P090, P100; bypass with thermostatic valves | [30] | conf. | 2024 p. 19, 57 | |
| 93 | Caleffi calls this kind of zoning "obsolete" | [3] | corr. | p. 15 | Another valve: one three-way valve per zone, which lets the flow a zone does not need "**return to the boiler**". Not one valve feeding circuits in turn |
| 94 | Pumps by turns, slab and air heater | [26][27] | conf. | web pages | A heat pump in both |
| 95 | Each priority its own settings, target or curve | [21] | conf. | p. 4, 14 | |
| 96 | One 48.9 °C supply, a mixer for the slab | [26] | conf. | web page | |
| 97 | Not above 103 °F of 120 °F, at 24 °F outdoors | [27] | conf. | web page | |
| 98 | No turns while only one asks | [26][27] | conf. | web pages | |
| 99 | 10 and 15 min; about 10–15 | [26] | conf. | web page | |
| 100 | 25 / 35 and 20 / 30 min | [27] | conf. | web page | |
| 101 | At most 30, at least 15 min; 1–240 or off | [21] | conf. | p. 53, 67–68 | A new higher priority breaks the lower one's least time at once (p. 68) |
| 102 | tekmar and Caleffi: priority 60 min, 1 hour; then the others | [41][42] | conf. | p. 7; p. 77 | |
| 103 | Bosch: circuit 1 decides and caps; 50 / 55 / 45 °C | [43] | conf. | web copy, p. 18 | Machine-read text |
| 104 | A slab hides the breaks, a fast emitter does not; average over about an hour | [27] | conf. | web page | |
| 105 | At the slab's turn: balance or mixer's target, the lower | [26] | conf. | web page | |
| 106 | Pump of the ended demand 30 s; timers start anew | [21] | conf. | p. 3, 53, 68 | |
| 107 | Strapped sensor, 500 mm, stops the burner; "onverhoopt"; no wait described | [30] | conf. | p. 19 | |
| 108 | Pump runs on 2 min into the zone that ended | [41][42] | conf. | p. 7; p. 77 | An option set by a switch; tekmar's is after the **last** call |
| 109 | Three-way valve "must be used" when only the floor asks | [44] | conf. | p. 1 | |

## Beside the questions, and the added questions

| # | Finding | Src | Status | Place read | What the source says, where it differs |
|---|---|---|---|---|---|
| 110 | A large floor holds the water below the setpoint; 14 kW heat pump | [26][27] | conf. | web pages | 48,000 Btu/h |
| 111 | Fewer starts at less flow and small load | [12] | conf. | Figs. 6–8 | |
| 112 | Starts lowest at 70 °C; valves cut the flow | [6] | conf. | p. 4 | One simulated house |
| 113 | "a supply raised **from under 35** to 40 °C" masked local faults | [23] | corr. | p. 4 (paper's 2) | "less than 35 °C **should have been sufficient**"; the earlier setting is not given. Second-hand there, from Hu and Smith 2020 |

---

## "How sure", per question

| Question | The file | Mine | Why |
|---|---|---|---|
| Q5.1 direction | fair | fair | Same |
| Q5.1 numbers for radiators with a floor | none | none | One computed case for four like circuits exists (row 8) |
| Q5.2 bypass and less condensing gain | strong | **fair** | One study of unlike groups (make, load, place), against one laboratory test. The direction has good reasons and other authors behind it; the 4 points as the bypass's own effect are not shown |
| Q5.2 no general figure | fair | fair | Same |
| Q5.2 grows with the power | fair | fair | Better founded than told: Intergas is a 30 K drop, Danfoss about 21 K, Vaillant 20 K |
| Q5.2 boilers that ask for no least flow | (not graded) | **weak** | Rows 24, 25, 39: one maker, one boiler of 47–100 kW, and an author who calls it a least flow by another name |
| Q5.2 a floor alone | none | none | And the 91.5 % rests on three houses |
| Q5.3 separator's rule | strong | strong | Mass and heat balance |
| Q5.3 buffer and starts | fair | fair | The simulated case is a mixed circuit |
| Q5.3 pump and fuel | weak | weak | Same |
| Layout 9, mixing | strong | strong | Same |
| Layout 9, makers regulate to the circuits' side | strong | **fair** | Three makers say it, not five; Floß and Weil-McLain's local demands show the other way |
| Layout 10 | weak | weak | One drawing for radiator then floor, not two |
| Layout 13, times | weak | weak | Same |
| Layout 13, a product on a gas boiler | fair | fair | Same |

## What the answers leave out

- **Q5.2:** Vaillant's sentence that the flow must not fall below the diagram's value, for 12 to 35 kW
  boilers, a home's size. Remeha's "no demand" ends in a 10-minute block when the flow is too small.
- **Q5.2:** the field study has three houses with a floor alone.
- **Q5.3:** the only simulated figure for a separator is a loss of 6 points, not a slight one. In
  that case the boiler's flow is constant, the boiler is held at 50 °C, and a mixer follows.
- **Q5.3:** in Arena's house, night setback cut the starts as much as the buffer did.
- **Q5.1:** the only maker's drawing of radiators with a floor stands behind a separator, so the
  boiler's water is not the water in that circuit.
- **Layout 10:** the one drawing takes 70/50/40 °C for granted; whether the floor's water is cool
  enough when the radiator's valve or the limiter closes is not said.

## Sources

1. Jensen, S. Ø. (2018). *Combined optimization of heat pumps and heat emitting systems* (OPSYS).
   Danish Technological Institute, Energy and Climate, May 2018. Local:
   `2018_Jensen_DTI_OPSYS_main_report.pdf` (fetched by another agent; URL in its file).
2. Kulterer, K., Mair am Tinkhof, O. (2018, layout 2020). *Leitfaden für optimierte Wärmeverteilung
   und Hydraulik*. Austrian Energy Agency for the Austrian climate ministry (klimaaktiv).
   https://klimaaktiv.at/fileadmin/Bibliothek/Downloads/Industrie/2022_Leitfaden_Waermeverteilung_Hydraulik.pdf.
   Excerpts allowed with the source named. Local: `2022_klimaaktiv_Leitfaden_Waermeverteilung_Hydraulik.pdf`.
3. Caleffi North America (2009). *idronics 5, Zoning hydronic systems*. Already in the index. Local:
   `2009_Caleffi_idronics_5_Zoning_hydronic_systems.pdf`.
4. Caleffi North America. *idronics 8, Hydronic balancing*, 68 pp.
   https://www.caleffi.com/sites/default/files/media/external-file/Idronics_8_NA_Hydronic%20balancing.pdf.
   © Caleffi. Local: `Caleffi_idronics_8_Hydronic_balancing.pdf`.
5. Karlsson, H. (2010). *Thermal modelling of water-based floor heating systems: supply temperature
   optimisation and self-regulating effects*. PhD thesis, Chalmers University of Technology, Göteborg. Local: `2010_Karlsson_Chalmers_Embedded_water_based_surface_heating_thesis.pdf`
   (fetched by another agent).
6. Magni, M., Campana, J. P., Morini, G. L. (2018). Dynamic simulation as a tool for the analysis of
   the interactions among the controllers of HVAC systems. In: *Building Simulation Applications BSA
   2017*, bu,press, pp. 37–44. https://doi.org/10.13124/9788860461360,
   https://pro.unibz.it/library/bupress/publications/fulltext/9788860461360_05.pdf. Local:
   `bupress_9788860461360_05_TRV_pump_boiler_interaction.pdf`.
7. Wolff, D., Teuber, P., Budde, J., Jagnow, K. (2004). *Felduntersuchung: Betriebsverhalten von
   Heizungsanlagen mit Gas-Brennwertkesseln*, final report, DBU AZ 14133. Already in the index. Local:
   `2004_Wolff_Teuber_Budde_Jagnow_DBU_AZ14133_Felduntersuchung_Gas-Brennwertkessel.pdf`.
8. Jagnow, K., Halper, C., Timm, T. (2004). Optimierung von Heizungsanlagen, Teil 2: Einfluss der
   Anlagentechnik. *SBZ* 8/2004. Local: `sbz-online_152358_Ventilautoritaet.pdf` (fetched by another
   agent).
9. Remeha (2010). *Calenta, installation and service manual* (NL), 119288. In the index. Local:
   `2010_Remeha_Calenta_25L_Installatie_Servicehandleiding_119288.pdf`.
10. Buderus, *GB162-80 installation* (`Buderus_GB162_80_installation.pdf`); Worcester Bosch,
    6 720 813 171 installation and servicing (`Worcester_Bosch_6720813171_installation_servicing.pdf`).
11. Immergas. *Victrix Omnia, instructions and recommendations*, 1.042016ENG. Local:
    `Immergas_Victrix_Omnia_ENG_instructions_1.044008.pdf` (fetched by another agent).
12. Böhm, G. (Buderus Heiztechnik) (1997). Wie effektiv sind Brennwertkessel? *SBZ* 6/1997, pp.
    144–151; tests by FH Köln (Sommer, Polkow). Local:
    `1997_SBZ_file_186069_Brennwertkessel_Brennerstarts.pdf` (fetched by another agent).
13. Vaillant (2021). *ecoTEC plus VU 6-6/5 OVZ, installation and maintenance*, 0020238195_08. In the index.
14. Worcester Bosch (2022). *Technical Bulletin TB 0159*. In the index.
15. Arena, L., Faakye, O. (2013). *Optimizing hydronic system performance in residential
    applications*. CARB for NREL/US DOE, NREL/SR-5500-60200. https://www.osti.gov/servlets/purl/1096690.
    US government-sponsored, no licence stated. Local:
    `2013_Arena_Faakye_CARB_Optimizing_hydronic_system_performance_NREL_60200.pdf`.
16. Caleffi North America. *idronics 15, Separation in hydronic systems*, 56 pp. Read in a third
    party's copy of the maker's PDF: https://hearth.com/talk/attachments/idronics_15_na_2019-pdf.295715.
    © Caleffi. Local: `Caleffi_idronics_15_Separation_in_hydronic_systems.pdf`.
17. Buscher, E., Walter, K. (2002). Rücklauftemperatur als zentrale Größe. *SBZ* 5/2002, pp. 86–89.
    https://www.sbz-online.de/sites/default/files/ulmer/de-sbz/document/file_150312.pdf. Local:
    `SBZ_150312_Pumpenauslegung_Brennwertgeraete.pdf`.
18. Heinz, A. (2007). *PCM storage to reduce cycling rates for boilers*. IEA SHC Task 32, report C6.3.
    Local: `2007_Heinz_IEA_SHC_Task32_C6.3_PCM_storage_reduce_boiler_cycling.pdf` (fetched by another
    agent).
19. Buderus, *Logamatic RC310, installer's manual* and *MM100* (`i28-valve/buderus/`): RC310 setting
    "Fühler hydr. Weiche install."; MM100 terminal T0.
20. Vaillant, *multiMATIC VRC 700/4, installation* (`i28-valve/vaillant/`), §8.2.22.
21. Weil-McLain (2023). *ECO Tec series 2, advanced manual*, 550-100-272/1023, p. 3–4, 14, 53, 67–68.
    Local: `2023_Weil-McLain_ECO_Tec_Series_2_advanced_manual.pdf` (fetched by another agent).
22. Siegenthaler, J. (2020). Mixed emitters. *Plumbing & Mechanical*, 7 January 2020.
    https://www.pmmag.com/articles/102613-john-siegenthaler-mixed-emitters. Web page, read through
    the fetch tool's extract.
23. Smith, K. M., Hu, N., Østergaard, D. S., Svendsen, S. (2021). A novel concept for energy-efficient
    floor heating systems with minimal hot water return temperatures. *J. Phys.: Conf. Ser.* 2069,
    012106. https://doi.org/10.1088/1742-6596/2069/1/012106. CC BY 3.0. Local:
    `2021_Smith_et_al_DTU_Floor_heating_cascade_low_return_JPCS_2069.pdf` (page numbers: the paper's own).
24. Caleffi North America. *idronics 19, Proven hydronic distribution systems*.
    https://www.caleffi.com/sites/default/files/media/external-file/Idronics_19_NA_Proven%20hydronic%20distribution%20systems.pdf.
    © Caleffi. Local: `Caleffi_idronics_19_Proven_hydronic_distribution_systems.pdf`.
25. Vasco (2023). *Vloerverwarming, technische brochure*, p. 23. Local:
    `2023_Vasco_vloerverwarming_technische_brochure.pdf` (fetched by another agent).
26. Siegenthaler, J. Balancing high and low mass heat emitters to prevent temperature droop.
    *Plumbing & Mechanical*. https://www.pmmag.com/articles/106783-balancing-high-and-low-mass-heat-emitters-to-prevent-temperature-droop.
    Web page, read through the fetch tool's extract.
27. Siegenthaler, J. (2025). Hydronics Workshop. *Plumbing & Mechanical*, October 2025.
    https://digitaledition.pmmag.com/october-2025/hydronics-workshop/. Web page, read through the
    fetch tool's extract.

**[new]**

28. Danfoss (2026). *Handleiding waterzijdig inregelen*, AD448558833041nl-NL0102, 20 pp.
    https://assets.danfoss.com/documents/latest/282851/AD448558833041nl-NL0102.pdf. © Danfoss. Local:
    `Danfoss_NL_AD448558833041_hybrid_balancing.pdf`.
29. Caleffi North America (2025). *idronics 36*, on zoning, 64 pp.
    https://www.caleffi.com/sites/default/files/media/file/Idronics%2036%20Final.pdf. © Caleffi.
    Local: `Caleffi_idronics_36_zoning.pdf`.
30. Intergas. *Xtreme 24, 30, 36, installatievoorschrift*: issue of 2022 (local:
    `2022_Intergas_Xtreme_installatievoorschrift.pdf`, fetched by another agent) and issue 84004414 of
    2024 (https://intergas-verwarming.nl/app/uploads/2018/01/84004414.pdf, local:
    `Intergas_84004414.pdf`). © Intergas.
31. Bakker, E. J., Strootman, K. J. (2003). *Parameterstudie waterzijdig inregelen / CV-optimalisatie in
    woningen*. ECN-C--03-039.
    https://publications.tno.nl/publication/34628291/P7fZ32/c03039.pdf. Local: `2003_TNO_c03039.pdf`.
32. Rogatty, W. (2007). Handwerkerfragen zur Brennwerttechnik. *SBZ* 13/2007.
    https://www.sbz-online.de/Archiv/Heftarchiv/article-147238-101902/handwerkerfragen-zur-brennwerttechnik-.html.
    Web page, read through the fetch tool's extract. The author is with Viessmann.
33. Schlapmann, D. (1997). Hydraulische Schaltungen bei Brennwertkesseln. *IKZ-Haustechnik* 10/1997, p.
    99 ff. https://www.ikz.de/ikz-archiv/1997/10/9710099.php. Web page, read through the extract.
34. Viessmann (2019). *Planungsanleitung Vitodens 200-W, 222-W, 300-W*, 5811430, 5/2019.
    https://www.meinhausshop.de/media/pdf/Planungsanleitung-Vitodens_200-W-Vitodens_Gas-Brennwertkessel.pdf
    (a dealer's copy). © Viessmann. Local: `Viessmann_Vitodens_200W_Planungsanleitung.pdf`.
35. Viessmann. System sheets 4802643_2005_03, 4802667_2004_02, 4802645_2302_04, from the maker's
    community site (addresses in the index rows). © Viessmann.
36. Floß, A. (2022). *Optimierung von Heizungsanlagen mit bivalenter Wärmeerzeugung mittels BHKW und
    BW-Kessel*. Lecture manuscript, Hochschule Biberach, September 2022, 38 pp. Put online by the
    university for research. Local: `2022_Floss_Biberach_BHKW_Brennwert_Hydraulik.pdf`.
37. Buderus. *Logamatic EMS Servicehandbuch*. Local: `Buderus_Logamatic_EMS_Servicehandbuch.pdf`
    (fetched by another agent).
38. Wolf (2024). *CGB-2, Betriebsanleitung für die Fachkraft*, 3063421_202405. Local:
    `Wolf_CGB-2-14_20_24_Betriebsanleitung_Fachkraft_3063421.pdf` (fetched by another agent).
39. Strzeszewski, M. (2002). Low-temperature combined floor/radiator heating systems. *Sustainable
    Building 2002*, Oslo, 23–25 September 2002, 7 pp. Local:
    `2002_Strzeszewski_low_temperature_combined_floor_radiator_Oslo.pdf` (fetched by another agent).
40. Snoek, C., Yang, L., Onno, T., Frederiksen, S., Korsman, H. (2002). *Optimization of district
    heating systems by maximizing building heating system temperature difference*. IEA District Heating
    and Cooling, Annex VI, 133 pp.
    https://www.iea-dhc.org/fileadmin/documents/Annex_VI/Optimization_of_DH_Systems_by_maximizing_T_Differences.pdf.
    Year from the file's date. Local: `2002_IEA_DHC_AnnexVI_Maximizing_T_differences.pdf`.
41. tekmar (2020). *306P switching relay*, installation manual, 306P_D 02/20.
    https://www.cochranesupply.com/media/assets/product/documents/Tekmar/306Install.pdf. © tekmar.
    Local: `tekmar_306P_install.pdf`.
42. Caleffi North America (2014). *idronics 14, Controlling hydronic systems*. In the index.
43. Bosch. *HPC 400*, service menu. https://www.manualslib.com/manual/2424534/Bosch-Hpc-400.html?page=18.
    Read through the fetch tool's extract of a machine-read page.
44. Worcester Bosch (2019). *Technical Bulletin TB 0137 B*. Local: `Worcester_Bosch_TB0137_underfloor.pdf`
    (another agent's; mine is a copy).
