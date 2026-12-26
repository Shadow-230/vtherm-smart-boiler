# 13. Layouts 5, 6, 7, 8, 12 and 14, three groups, two emitters in a room

Questions: Q10 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked 2026-12-24. "p." is the page of the PDF file. Local PDFs were read at the place named
(`pdftotext`, one drawing as a picture); web pages through WebFetch, so as extracts. Quotes from
German, Dutch, Hungarian and Spanish are my translation unless in quotation marks in the original.

## Counts

| | Number |
|---|---|
| Findings checked | 88 |
| confirmed | 69 |
| corrected | 17 |
| not supported | 2 |
| not openable | 0 |
| second-hand only | 0 |

Every calculation and conversion in the file was redone; all are right (105 °F ± 5 = 40.6 °C ± 2.8;
140 °F = 60 °C; 2, 4, 5, 10 °F = 1.1, 2.2, 2.8, 5.6 K; 66.1, 58.9, 55.5 less 50 = 16.1, 8.9, 5.5 K;
1.25 / 10.82 MW = 12 %).

---

## §1 One row per layout

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 1 | Layout 5, outside need given as a temperature, or one fixed value by a contact | 6, 11, 13 | confirmed | [6] p. 31, 153, 154; [11] p. 111, 112; [13] p. 35 | |
| 2 | Layout 5, highest of all requests wins | 6, 9, 11 | confirmed | [6] p. 202; [9] p. 11; [11] p. 117 | Wolf [13] is the exception the row leaves out, see 20 |
| 3 | Layout 5, "no request" under 0.8 V, 0.15 V, 1.5 V | 11, 8, 12 | confirmed | [11] p. 111; [8] p. 99; [12] p. 46 | |
| 4 | Layout 5, nothing reported: "Buderus gives the boiler its own curve" | 10 | **corrected** | p. 31, §10.3.7, Tab. 66 | An option, **off from the factory**: "kann der Brennerregelung ein eigener Sollwert in Form einer eigenen Kennlinie vorgegeben werden"; Kesselkennlinie, Werkeinstellung "nein" |
| 5 | Layout 5, ATAG module without a data link: fixed temperatures in the mixed zones, zone 1 is what the boiler is set to | 35 | confirmed | p. 15 | |
| 6 | Layout 6, one OpenTherm controller for both circuits or one for each | 33, 34 | confirmed | [33] p. 7, 21 (parameter 6); [34] p. 5 | |
| 7 | Layout 6, higher of "radiators" and "mixed + boost"; none: off or at a minimum by a setting | 6, 3 | confirmed | [6] p. 165, 181, 202; [3] p. 63 | Factory setting 2: runs only on a request |
| 8 | Layout 6, "whoever sets the mixed temperature does not add it again" | none given | confirmed, as the file's own inference | [6] p. 202 | "Sollwert-Überhöhungen, sind jeweils in den effektiv geforderten Sollwerten enthalten". The file should mark it as its inference |
| 9 | Layout 7 drawn by Viessmann, two mixed circuits, slopes 1.8 and 1.2 | 3 | confirmed | p. 63, Fig. 37 | The figure draws the heating curves, not the pipes |
| 10 | Layout 7 described by "Caleffi for several stations" | 15 | **corrected** | p. 44, 45 | These are **self-acting** valves (layout 4): "Its integral thermostatic mixing valve". Motor valves are named only in idronics 7 [39], p. 36: "Any combination of thermostatic or motorized mixing" |
| 11 | Layout 7, "the boiler never gives a circuit's own temperature, always more" | none given | **corrected** | [22] p. 27; [15] p. 45; [39] p. 36 | Not always: Vaillant's boost is **0 K** from the factory, others may be set to 0; Caleffi: "at **or** above the highest". Nor does the choice between floor and radiators "fall away": with the floor alone the water is floor + boost |
| 12 | Layout 8, source reset by a contact around one target | 16 | confirmed | p. 20, 21 | |
| 13 | Layout 8, source and pump must be off with no demand | 17 | confirmed | p. 7 | |
| 14 | Layout 12, described as a construction by five makers | 5, 12, 19, 20, 21 | confirmed | as under 63, 66, 67 | |
| 15 | Layout 12, "Siemens and Samson use **one** boost setting for a mixing valve and for an exchanger" | 7, 11 | **corrected** | [7] p. 9, line 132; [11] p. 112, 117, 167 | True of Siemens only, and there for **hot water** (block "3-position actuator d.h.w."). Samson's setting names the exchanger alone: "Set point boost of primary exchanger control" |
| 16 | Layout 12, "the difference grows with the heat carried (by the definition of the approach, [20])" | 20 | **not supported** by [20] | p. 45, 46 | The definition says nothing of load; p. 46 only: "based on a specific steady-state load. The measured approach … can vary widely … in transient conditions". The direction is supported by [37], a model |
| 17 | Layout 14, boiler's setpoint is the maximum of its own circuits' and the outside request | 6, 9 | confirmed | [6] p. 202; [9] p. 11 | Hot water replaces all others at Siemens |
| 18 | Layout 14, "as well as external demands" | 32 | confirmed | p. 1 | "sowie externer Vorgaben"; the scheme does not say "maximum" |
| 19 | Layout 14, 0-10 V an "additional", the contact a "minimum" setpoint | 31 | confirmed | p. 86, 88 | |
| 20 | Layout 14, "an outside setpoint is a floor under the water, not a ceiling: the boiler goes higher when its own circuit 2 needs it", as a general rule | 6, 9, 31, 32 | **corrected** | [6] p. 154; [8] p. 98; [13] p. 28, 35 | Right for Siemens, Buderus, Viessmann. **Wolf from the factory does otherwise**: A10 = 0, "Vorrangbetrieb … externe Wärmeanforderung vor Wärmeanforderung für Mischerkreisausgang"; only A10 = 1 takes "das höchst geforderte Niveau". So with some boilers the outside request replaces the own circuit's |
| 21 | "Disagreement": the Viessmann manuals do not settle whether the boost is added over an **unmixed** circuit; example 55 or 63 °C | 3, 5 | **corrected** | [31] p. 60; [5] p. 79, 80, 82; [4] p. 83; [32] p. 2 | The sentence of [5] is quoted rightly, but the same makers' texts settle it: [31] code 9F: "nur in Verbindung mit Mischerkreis"; [5] p. 79: "Differenztemperatur für den Heizkreis mit Mischer", and the boiler water "(= Vorlauftemperatur des Heizkreises ohne Mischer)"; [4]: higher than "the heating circuits with mixing valve"; [32]: the boiler regulates "auf den Vorlauftemperatur-Sollwert des Heizkreises ohne Mischer". So 55 °C in the example. The one text against it is the short code line in [3] p. 40 ("auf den höchsten Vorlauftemperatur-Sollwert addiert"), for a control with mixed circuits only |

---

## §2 The boost (layouts 3, 6, 7)

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 22 | Answer: factory 5 / 5 / 8 / 10 / 10 / 0 K, adjustable from 0 to 20, 30, 40 or 50 | 10, 11, 3, 4, 6, 7, 13, 22 | confirmed | as in the rows below | Samson's 5 K belongs to "primary exchanger control", see 34 |
| 23 | Answer: reasons (a mixer can only cool; faster; less undershoot; valve off its end stop) | 6, 22 | confirmed | [6] p. 181; [22] p. 12 | |
| 24 | Answer: "**One** maker does it otherwise, by the valve's position … that limit is 10 K from the factory" | 33 | **corrected** | [33] p. 21; [34] p. 20, parameter 24 | A second maker's module in this very file does the same: **Remeha c-Mix**, parameter 24, "slowly … if the valve is fully open and the temperature has not yet been reached", 0–20 °C, factory **20**, not 10. Both are sold as related modules, so this is hardly two independent makers |
| 25 | Siemens RVA63: 0…50, factory 10 K; faster; undershoot | 6 | confirmed | p. 181 | |
| 26 | Siemens RVA63: highest request; hot water replaces all, also when lower | 6 | confirmed | p. 202 | |
| 27 | Viessmann 200-H: at least 8 K, 0…40, above the mixed circuits | 3 | confirmed | p. 40, 63 | |
| 28 | Viessmann Vitodens 200-W: 8 K, 0…20, circuits 2, 3, 4 | 4 | confirmed | p. 47, 48, 83 | North-American edition |
| 29 | Viessmann Vitorondens: 0 to 40 K, 8 K | 5 | confirmed | p. 80, 82 | |
| 30 | Buderus 4321/4322: 0…20, 5 K, "should" ask more | 10 | confirmed | p. 40, Tab. 95 | |
| 31 | Buderus EMS plus: maximum of circuits, hot water, contact, 0-10 V | 9 | confirmed | p. 11, §2.2.1 | |
| 32 | Vaillant VRC 700/4: 0…30, 0 K, reasons | 22 | confirmed | p. 12, 27 | The warm-up reason is stated for "mixer circuits with **fixed mixing**" |
| 33 | Wolf MM: 0…30, 10 K | 13 | confirmed | p. 30, 31 | |
| 34 | Samson: highest request "if necessary increased by the Set point boost", 5 K, 0…50; unmixed circuits may overheat | 11 | **corrected** | p. 111, 112, 116, 117 | The parameter's full name was cut: "Set point boost **of primary exchanger control**", in a "Heating and **District Heating** Controller". Numbers and warning are right; it is weak evidence for a boiler's mixer |
| 35 | Siemens RVL472: lines 84 and 132, 10, 0…50 | 7 | confirmed | p. 7, 9 | |
| 36 | Caleffi: at or above the highest supply temperature | 15 | confirmed | p. 45 | Self-acting valves there |
| 37 | De Dietrich AD290: greatest demand, others adjusted; over-temperature 0–20, factory 10 | 33 | confirmed | p. 8, 21 (printed 7, 20) | |
| 38 | Remeha c-Mix: greatest demand steers; up to four modules; cooler circuits adjusted | 34 | confirmed | p. 5 | Left out: its own over-temperature, factory 20 (see 24) |
| 39 | ATAG: "FlowT Offset" 0 °C, not explained | 35 | confirmed | p. 18 | |
| 40 | Vitoladens 300-C: code 9F, 8 K, 0…40 | 31 | confirmed | p. 60 | Left out: "nur in Verbindung mit Mischerkreis" (see 21) |
| 41 | idronics 7: at or above the highest | 39 | confirmed | p. 36 | |
| 42 | Grant at least 10 °C, Uponor at least 15 °C above the floor's flow | 23, 18 | confirmed | [23] p. 33; [18] p. 38 | Each for its own mixing unit |

---

## §3 Layout 5: telling the boiler which water is needed

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 43 | Answer: four ways; the same voltage means different water by maker | several | confirmed | 10 V = 100, 120 or 130 °C in [31], [12], [11], [7] | For (d) see 4: an option, off from the factory |
| 44 | Answer: at Siemens and Buderus the outside request joins the maximum; at Wolf, by a setting, priority or parallel | 6, 9, 13 | confirmed | [6] p. 153, 202; [9] p. 11; [13] p. 28 | Left out: **priority is Wolf's factory setting** |
| 45 | Siemens RVA63: 0-10 V to 130, factory 100; one voltage signal, several contacts | 6 | confirmed | p. 31, 150, 153 | |
| 46 | Siemens RVA63: "what counts as no request": least 5 °C | 6 | **corrected** | p. 153 | S = "Wärmeanforderungs-**Minimalbegrenzung**" = 5 °C. That a request below it counts as none is not said |
| 47 | Siemens RVS46: line through two points; under 0.15 V invalid | 8 | confirmed | p. 97–99 | |
| 48 | Siemens RVL472: 10 V = 130 °C, 30…130; contact 70, 0…140, constant or minimum | 7 | confirmed | p. 11 | |
| 49 | Samson: 12 °C/V, 130 at most, under 10 °C (< 0.8 V) not processed; contact 40 °C | 11 | confirmed | p. 111, 112 | |
| 50 | Remeha Calenta: 0…100 °C or power by a jumper; 1.5 / 1.8 V | 12 | confirmed | p. 45, 46 | The volts are for temperature; for power 2.0 / 2.2 V |
| 51 | Weil-McLain: line by two voltages; a contact needed; replaces the outdoor sensor | 14 | confirmed | p. 39 | |
| 52 | Viessmann: 0-10 V as temperature or modulation [4]; contact with a minimum setpoint [5] | 4, 5 | confirmed | [4] p. 42; [5] p. 78, 79 | |
| 53 | Wolf: contact, fixed temperature, pump runs on | 13 | confirmed | p. 28, 35; range p. 30 | MI14: 50–80 °C, factory 75 |
| 54 | Vitoladens: 1 V = 10 °C … 10 V = 100 °C; 0–1 V no demand; contact 70 °C, 0…127; pumps by code d7 | 31 | confirmed | p. 50, 59, 86, 88 | |
| 55 | Samson warns that a request from outside can overheat unmixed circuits | 11 | confirmed | p. 111, 117 | Siemens has an answer to it that the file leaves out, see "What an answer leaves out" |

---

## §4 Layout 8: on/off boiler

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 56 | Answer: "the floor needs its own mixing valve and pump" | 18, 23 | **corrected** | [23] p. 5, 33; [18] p. 7 | Both add: if the source can hold a constant or variable water temperature "at the requirement for the UFH, it may **not be necessary** to have any further water temperature controls". Grant p. 33: with a boiler the valve and pump "will be required" |
| 57 | Heat sink before the mixing valve when the floor is the only load | 18, 23 | confirmed | [18] p. 7; [23] p. 5 | "may be necessary" |
| 58 | Caleffi: heat source reset, 105 °F ± 5; differential too small cycles | 16 | confirmed | p. 20, 21 | |
| 59 | Caleffi: partial reset, 140 °F; overheating prevented by pump or zone valve | 16 | confirmed | p. 21 | |
| 60 | BEAMA: boiler interlock | 17 | confirmed | p. 7 | |
| 61 | Uponor Push 12: cooler water, greater flow; floor on only when the radiators are; programmer | 18 | confirmed | p. 36, 37 | One room, one loop, self-acting valves |
| 62 | Uponor: the floor's demand switch starts the boiler | 18 | confirmed | p. 39 | "should be wired to energise the boiler"; Grant's p. 5 speaks of the heat sink only |

---

## §5 Layout 12: heat exchanger

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 63 | Definition; 4–10 °F typical, about 2 °F least, 5 °F at most for a heat pump; much more accepted at 180/110 °F | 20 | confirmed | p. 45, 46 | |
| 64 | At most 5 °F for a floor behind a heat pump, electric or condensing boiler; no mixing device needed | 20 | confirmed | p. 56 | "mod/con boiler"; "just a few degrees F above" |
| 65 | Exchanger freezing "in less than one minute" with a cold, antifreeze-filled floor; pump starts once the boiler side is warm | 20 | confirmed | p. 56 | "in some cases, in less than one minute"; one way of protection, not a rule |
| 66 | OEG: 28 kW, 30 plates, 70/50 against 40/50 °C, 20 K between the supplies | 21 | confirmed | web page | The product text says "for decoupling heating or solar circuits"; plastic floor pipe only in a customer's question and answer |
| 67 | Exchanger required (Viessmann, Wolf) or advised (Remeha) where plastic pipe is not oxygen-tight to DIN 4726 | 5, 19, 12 | **corrected** | [5] p. 68; [12] p. 26; [19] p. 68 | Right for Viessmann and Remeha. Wolf's page names neither plastic nor DIN 4726: "Provide system separation by means of a heat exchanger, when using pipes which are not impermeable to oxygen" |
| 68 | Wilo-Safe: floor's supply controlled from the boiler's side by the outdoor temperature, constant flow | 24 | confirmed | web page (English part, printed 14) | |
| 69 | Boosts used by controllers: Samson 5 K, Siemens 10 K | 11, 7 | confirmed | [11] p. 112; [7] p. 9 | Here the names are given rightly |
| 70 | Chyhryn: 66.1 / 58.9 / 55.5 °C at 10.8 / 3.9 / 1.3 MW, cool side 50 °C; a third of the difference at 12 % | 37 | confirmed | web page, Table 6, §5.2 | Fit from a 25 kW exchanger, used at megawatts. The file says itself that flows and returns change |
| 71 | Šlihte: 3–5 °C feasible; 1.18–1.24 times larger, 1.59–1.7 times heavier at 55/21 instead of 70/25 °C; part load left to later | 36 | confirmed | whole paper | For **instantaneous hot water** from district heating in single-family homes, not for a floor; the file's table says so |
| 72 | Approach valid for one steady load, varies in transients | 20 | confirmed | p. 46 | |

---

## §6 Three or more groups

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 73 | "By the maximum in **every** controller read" (Siemens, Buderus up to four circuits, Viessmann 1–4 [4], Samson, Wolf in parallel) | 6, 9, 4, 11, 13 | **corrected** | [6] p. 202; [9] p. 11, 59; [4] p. 47, 48, 83; [11] p. 117; [13] p. 28 | Vitodens [4] states only a difference per mixed circuit, no maximum; Viessmann's maximum is in [3] p. 63 and [5] p. 80. Wolf takes the maximum only after a change of setting. Weil-McLain, named two lines on, does not use it |
| 74 | Weil-McLain: three priorities, targets 120/80 and 180/120 °F, least and greatest time, limit controls | 14 | confirmed | p. 10, 55 | "it is **recommended** to protect low-temperature circuits with limit controls". The order of priorities decides, not equal turns |
| 75 | Water set by the hardest-worked valve; two radiator rooms, one floor room, heat pump; simulated | 25 | confirmed | whole paper | Two days simulated; valves held at 90 %; water 32–34 °C; 13.5 and 21.4 % less electricity than a fixed curve. A hypothesis with simple models: "proof of concept" |

---

## §7 Two emitters in one room

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 76 | Answer: floor for the base, fast emitter for the rest; second setpoint some kelvin lower | 26, 27, 28, 2 | confirmed | as below | "In practice" rests on three makers of KNX room controllers |
| 77 | Answer: floor + fan coil kept comfort best, 1.7–5.7 % against 6.7–11.2 %; floor alone 67–72 % of the time | 1 | **corrected** | p. 19–21, 34 | The numbers are right; the reason is left out: the floor-only case started **when the occupation began** (8:00). "To avoid this discomfort period, we simulated a case in which the floor is preheated three hours before". So the gain is that of a fast warm-up, not of steady heating |
| 78 | Row 1: water 35 / 39 / 42 / 45 °C by the shortfall, "the floor running along on the same water" | 1 | **corrected** | Table 3 p. 29, Fig. 5 p. 40, Table 1 p. 28 | Not in the greatest shortfall: more than 2.5 K below the setpoint (range A) the fan coil runs at 45 °C with the **floor off**. Limits of the steps: 0.5, 1.5, 2.5 K |
| 79 | Row 2: the floor's valve closes when the air rises 0.5 K in six minutes (0.2 K near the setpoint); floor-only surface under 29 °C | 1 | **corrected** | Table 3 p. 29; p. 14, 15, 18 | The numbers are right, but this protection is **switched off in the first warm-up**: it "is ignored when the set-point temperature has not been reached by the first time coming from a general shutdown". No surface temperature is given for floor and fan coil together at 45 °C |
| 80 | Row 3: hours and kWh | 1 | confirmed | Tables 8, 9 p. 34 | Left out: floor with preheating 1157 / 877 / 1625 kWh, a little more than both together |
| 81 | Row 4: state near the setpoint depends on where the room came from | 1 | confirmed | p. 15 | |
| 82 | Málaga 2016: 44 m², 1.33 kW, 35–45 °C, −7.4 % and −20.1 % | 29 | confirmed | web page | Simulated, TRNSYS 17 |
| 83 | *Energies* 13(6), 1420: 19.5 / 24.4 / 23.9 °C; 150 / 134 / 134 / 135 Wh per K; comfort band; "one run each" | 30 | **corrected** | web page, Tables 4, 6 | All numbers right (150.2, 134.4, 133.6, 134.7). "One run each" is **not stated** in the paper. Authors and title, missing in the file: Park B., Ryu S. R., Cheong C. H., *Thermal Comfort Analysis of Combined Radiation-Convection Floor Heating System* |
| 84 | Techem patent: floor base, radiators peak, mostly controlled apart; fixed factors or filters; floor's gain smaller | 2 | confirmed | p. 2 [0004]; p. 3 [0015]–[0025] | A patent's statement, marked so |
| 85 | Theben 0…4 K in steps of 0.5; ABB bathroom; Gira distance, own control law, lock | 26, 27, 28 | confirmed | [26] p. 49, 52; [27] p. 46; [28] p. 4, 17, 94, 95 | |
| 86 | Warsaw model: pipes under a floor give a "considerable amount of heat" **even when insulated** | 38 | **corrected** | p. 6, 7 | "Considerable" is said of bare pipes. "Even when the pipes are insulated, **some** heat is transferred"; 9 mm of insulation cuts it "considerably (by 78 %)" |
| 87 | Two American houses measured for a year; fan coil for cooling and drying; no share for heating | 40 | confirmed | whole summary | "Year Tested: 2011–2012" |

---

## §9 Claims in the list of further questions

| No. | Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|---|
| 88 | Item 8: "Buderus and Wolf ask for hydraulic separation where several pumps stand behind one boiler" | none given | **not supported** | [9] p. 17, 31, 49; [13] p. 8, 41, 42 | Buderus asks for it in the passage on **drying a screed**: with a boiler that does not modulate, too small a load, or a conventional wall boiler. Wolf offers the opposite too: an injection circuit to join a mixed circuit with its pump **without** a separator. No page for the general claim was found in the two documents |
| – | Items 1, 2, 4, 5, 7, 9, 10 | as cited | repeat findings above, not counted again | | Item 2: Samson does warn twice (p. 111, 117); item 10: Remeha too (see 24) |

---

## "How sure", per question

| Part | The file | Mine | Why |
|---|---|---|---|
| §1 Maximum rule and boost | strong as practice, none as a tested optimum | the same, with an exception | Wolf's factory setting is priority for the outside request, not the maximum; hot water replaces all at Siemens |
| §1 Layout 14, 0-10 V and contact | fair | **weak to fair** | Three makers agree, a fourth (Wolf) does otherwise from the factory; the row states it as a general rule |
| §1 Layout 14, OpenTherm | none | none | |
| §2 Boost | fair | fair | Samson's value should not be counted for mixers; five makers remain |
| §3 Interfaces | strong that they exist, none on results | the same | |
| §4 On/off boiler | weak | weak | |
| §5 Exchanger, design | fair | fair | One maker's guide; the paper beside it is on hot water |
| §5 Part load | weak | weak | |
| §6 Three or more groups | strong as practice | **fair** | Two of the five named do not say it as cited ([4] not at all, [13] only after a change of setting), and one maker works by priorities |
| §7 Pattern | fair | fair | |
| §7 Numbers | weak | weak | And they describe a warm-up from cold each morning more than steady heating |

## What an answer leaves out that its own sources say

1. **A maker's cure for unmixed circuits that get too warm water** (matters for layouts 2, 5, 6, 14).
   Siemens RVA63 [6], p. 188, §5.28 "Überhitzungsschutz Pumpenheizkreis", **on from the factory**:
   where another consumer asks for warmer water, the unmixed circuit's pump is cycled with a fixed
   period of 10 minutes, on for at least 3 and off for at least 2; share on = (wanted flow − room
   setpoint) / (measured, damped boiler temperature − room setpoint). The file has only Samson's warning.
2. **Two unmixed circuits get the same water.** Remeha c-Mix [34], p. 7: with both circuits direct "both
   receive the same flow temperature. This can be a disadvantage for comfort"; it then points to two
   mixing valves.
3. **The boost by the valve's position has two factory values**, 10 [33] and 20 [34], in otherwise like
   modules: the value has no known ground.
4. **Contact and 0-10 V can mean a constant or a minimum** at the same maker (Siemens RVL472, line
   185, factory "constant"): whether an outside request lifts or replaces is a setting there.
5. **In [1] the floor gets 39 to 45 °C with no mixer** whenever it runs together with the fan coil, in the
   first warm-up without the protection of 79, and its surface is not reported for that case. As a sign that a floor may bear radiators' water it proves nothing.
6. **[25] reports a result** the file did not read: 13.5 % (well insulated) and 21.4 % (weakly insulated)
   less electricity than a fixed curve, simulated over two days, for a heat pump. It says nothing about a boiler.

## Sources

1. Atienza Márquez A., Cejudo López J. M., Fernández Hernández F., Domínguez Muñoz F., Carrillo
   Andrés A. (2017). A comparison of heating terminal units: fan-coil versus radiant floor, and the
   combination of both. *Energy and Buildings* 138, 621–629. doi:10.1016/j.enbuild.2016.12.092.
   Accepted manuscript, https://riuma.uma.es/bitstreams/2e91b72d-a53e-4bef-85ae-8f4921953368/download.
   Local: `2017_Atienza-Marquez_fan-coil_vs_radiant_floor_combination.pdf`. Licence not stated in the file.
2. Ohl J., Kähler A. (Techem) (2002). *Regelung für Fußbodenheizungen oder kombinierte Fußboden- und
   Radiatorheizungen*, EP 1 204 014 A2.
   https://data.epo.org/publication-server/rest/v1.2/patents/EP1204014NWA2/document.pdf.
   Local: `2002_Techem_EP1204014A2_floor_radiator_control.pdf`.
3. Viessmann, *Vitotronic 200-H HK1B/HK3B, Serviceanleitung*. Local:
   `i28-outdoor/viessmann-vitotronic200h/`.
4. Viessmann, *Vitodens 200-W B2HE Service*, 6167 813-04, 2021. Local: in `INDEX.md`.
5. Viessmann, *Vitorondens 200-T, Planungsanleitung*, 5811441. Local:
   `Viessmann_Vitorondens_200-T_Planungsanleitung.pdf` (fetched by another agent today).
6. Siemens (Landis & Staefa), *RVA63.242, RVA53.242 Basisdokumentation*, CE1P2373D, 14.11.2000. Local:
   `i28-outdoor/siemens-rva63/`.
7. Siemens, *RVL472 Installation Instructions*, G2526en. Local:
   `Siemens_RVD_RVL_basic_documentation_c0DsX6J7.pdf` (fetched by another agent today;
   https://sid.siemens.com/api/khub/documents/c0DsX6J7u6sMiX1k7lTqfw/content).
8. Siemens, *Albatros2 RVS46 User Manual*, CE1U2353en, 2014. Local: `i28-outdoor/siemens-rvs46/`.
9. Buderus, *Logamatic EMS plus Planungsunterlage*, 6 720 822 108 (2022/10). Local:
   `i28-outdoor/buderus-ems-plus/`.
10. Buderus, *Logamatic 4321/4322 Serviceanleitung*, 6720803705, 2012, p. 31 (§10.3.7, the boiler's own
    curve), p. 40. Local: in `INDEX.md`.
11. Samson, *TROVIS 5579 Mounting and Operating Instructions*, EB 5579 EN. Local:
    `Samson_TROVIS_5579_EB5579EN.pdf` (fetched by another agent today).
12. Remeha, *Calenta 25L Installatie- en Servicehandleiding*, 119288, 2010. Local: in `INDEX.md`.
13. Wolf, *Mischermodul MM, Montage- und Bedienungsanleitung*, 3061590, 2009. Local: `i28-valve/wolf/`.
14. Weil-McLain, *ECO Tec Series 2 Advanced Manual*, 550-100-272/1023, 2023. Local:
    `2023_Weil-McLain_ECO_Tec_Series_2_advanced_manual.pdf` (fetched by another agent today).
15. Caleffi, *idronics 19, Proven hydronic distribution systems*. Local:
    `Caleffi_idronics_19_Proven_hydronic_distribution_systems.pdf` (fetched by another agent today).
16. Caleffi, *idronics 14, Controlling hydronic systems*, 2014. Local: in `INDEX.md`.
17. BEAMA, *Underfloor Heating Controls Guide for Domestic Properties*, 2019. Local: `i28-valve/makers/`.
18. Uponor UK, *Underfloor heating installation guide*, July 2013, dealer copy
    https://mytub.co.uk/product_images/Uponor_UFH_Installation.pdf. Local:
    `Uponor_UK_UFH_installation_guide.pdf`.
19. Wolf, *CGB-11 manual*, p. 68, https://www.manualslib.com/manual/992132/Wolf-Cgb-11.html?page=68
    (page extract read 2026-12-24).
20. Caleffi, *idronics 29, Heat exchangers in hydronic and plumbing systems*, © 2019 as printed,
    https://www.caleffi.com/sites/default/files/media/external-file/Idronics_29_NA_Heat%20exchangers%20in%20hydronic%20and%20plumbing%20systems.pdf.
    Local: `Caleffi_idronics_29_Heat_exchangers.pdf`.
21. OEG, *Separation system 28 kW with plate heat exchanger*, 512241911,
    https://www.oeg.net/en/separation-system-28-kw-with-plate-heat-exchanger-512241911 (page read
    2026-12-24).
22. Vaillant, *multiMATIC VRC 700/4 installation instructions*, 0020200781_02. Local: `i28-valve/vaillant/`.
23. Grant UK, *Uflex underfloor heating installation instructions*, DOC0211 rev 1.0, February 2026,
    https://www.grantuk.com/media/i5vhqhl5/ufh-installationinstructions-uk-doc0211-rev10-february-2026.pdf.
    Local: `2026_Grant_UK_UFH_installation_instructions_DOC0211.pdf`.
24. Wilo, *Wilo-Safe WS*, https://www.manualslib.de/manual/578418/Wilo-Safe-Ws-5-24-Yonos-Pico.html?page=18
    (page extract read 2026-12-24).
25. Tahersima F., Stoustrup J., Rasmussen H. (2011). Optimal Power Consumption in a Central Heating
    System with Geothermal Heat Pump. *Proc. 18th IFAC World Congress*. Preprint, Aalborg University.
    Local: `2011_Tahersima_heat_pump_underfloor_radiator_IFAC.pdf` (fetched by another agent today; read
    to the model section, the results not read by me).
26. Theben, *EU 1 KNX Handbuch*, 2022. Local: in `INDEX.md`.
27. ABB, *i-bus KNX Applikationshandbuch Heizung/Lüftung/Klima*, 2CDC500067M0101, © 2010 as printed. Local:
    `ABB_KNX_Applikationshandbuch_HLK_2CDC500067M0101.pdf` (fetched by another agent today).
28. Gira, *KNX Stellantrieb 3*, 2176 00, Produktdokumentation, 10.10.2017. Local:
    `Gira_KNX_heating_actuator_21763210.pdf` (fetched by another agent today).
29. Atienza Márquez A., Peña Suárez J. M., González Muriano M. C. (2016). Estrategia de control de
    emisores de calor de baja temperatura. *III Congreso Edificios Energía Casi Nula*.
    https://construible.es/comunicaciones/estrategia-control-emisores-calor-baja-temperatura (page
    extract).
30. *Energies* 2020, 13(6), 1420, on a combined radiation-convection floor system,
    https://www.mdpi.com/1996-1073/13/6/1420/html (read as an extract of the full page; authors and
    title to be taken from the page before it is cited; its text and its table disagree on which of the
    two series modes is the most efficient).

New in the second round:

31. Viessmann, *Vitoladens 300-C, Typ BC3, 12,9 bis 28,9 kW, Serviceanleitung*, 5681856 DE, 7/2022,
    https://community.viessmann.de/viessmann/attachments/viessmann/customers-oil/22794/1/5681856VSA00007_1.pdf.
    Local: `Viessmann_5681856_Serviceanleitung.pdf`. Quotes translated from German.
32. Viessmann, hydraulic scheme 4802080_1806_01 (wall-mounted gas boiler, circuits with and without a
    mixer), p. 1,
    https://community.viessmann.de/viessmann/attachments/viessmann/customers-gas/114274/1/4802080_01_1804.pdf.
    Local: `Viessmann_4802080_Serviceanleitung.pdf` (not a service manual, despite the file's name).
33. De Dietrich, *Control module 2 circuits AD290, Installation and Service Manual*, 129443-02,
    20-02-2013, https://www.akvedukts.lv/userfiles/files/image/DeDietrich/TI_AD290_EN.pdf. Local:
    `DeDietrich_TI_AD290_EN.pdf` (first fetched by another agent; row in `14-opentherm.md`).
34. Remeha, *c-Mix* manual, Hungarian edition, 2010 (the file's date). Local:
    `2010_Remeha_c-Mix_manual.pdf` (already in the folder; not fetched by me).
35. ATAG, *Mixed heating circuit module II and III, Installation manual*, 8X.51.26.01, 01.20,
    https://www.atagverwarming.nl/getmedia/f49fd034-e3a3-4004-9c98-d1f7f65d6ced/8X512601-Mixed-heating-circuit-module-II-III_eng_nld_fra_de_it-DR.
    Local: `ATAG_8X512601_mixed_heating_circuit_module.pdf`.
36. Šlihte S., Križmane M., Dzelzītis E. (2016). The Effect of Reducing Supply Temperature in Fourth
    Generation District Heat Networks on Design of In-house Heat Substations. *CLIMA 2016*, Aalborg.
    https://vbn.aau.dk/ws/portalfiles/portal/233716964/paper_660.pdf. Local:
    `2016_Aalborg_paper660_4GDH_substation_heat_exchangers_CLIMA.pdf`.
37. Chyhryn S. (2019). Modelling and Analysis of Plate Heat Exchangers for Flexible District Heating
    Systems. *Energies* 12(21), 4141. doi:10.3390/en12214141 (CC BY 4.0; read as an extract of the web
    page, its table asked for twice, with the same numbers).
38. Strzeszewski M. (2002), low-temperature combined floor and radiator heating. *Sustainable Building
    2002*, Oslo. https://strzeszewski.is.pw.edu.pl/articles/oslo2002_low.pdf. Local:
    `2002_Strzeszewski_low_temperature_combined_floor_radiator_Oslo.pdf` (the exact title to be taken
    from the file).
39. Caleffi, *idronics 7, Mixing in hydronic systems*,
    https://www.caleffi.com/sites/default/files/media/external-file/Idronics_7_NA_Mixing%20in%20hydronic%20systems.pdf.
    Local: `Caleffi_idronics_7_Mixing_in_hydronic_systems.pdf`.
40. US DOE Building America, *Air-to-Water Heat Pumps With Radiant Delivery in Low Load Homes, Tucson,
    Arizona and Chico, California*, case study, DOE/GO-102013-4045, November 2013, 2 pp.,
    https://www.energy.gov/sites/prod/files/2014/01/f7/case_study_airtowater_heatpumps.pdf. Local:
    `2014_DOE_case_study_airtowater_heatpumps_radiant.pdf`.
