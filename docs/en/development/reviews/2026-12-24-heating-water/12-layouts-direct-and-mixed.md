# 12. Layouts 1, 1b, 2, 3, 4 and 11

Questions: Q10 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked on 2026-12-24 against the sources. Pages are the PDF's own page count unless said otherwise.
"web" = read through WebFetch, so the quotes are the tool's. No source was missing; none was fetched
again; no search was made.

## Counts

Findings checked: 95 (answers, lists and evidence rows; a claim standing both in an answer and in a
row is one finding, except row 46, which repeats row 3). Confirmed 76; corrected 18; not supported 1;
not openable 0; second-hand only 0.

## Findings, in the file's order

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 1 | General | Three boilers hold a setpoint or curve per circuit and give the water of the circuit that asks | 35, 36, 37 | corrected | 35 pp. 7, 68; 36 pp. 9–12; 37 pp. 4, 52, 55 | True of the function. But [35] is rated 399 to 999 MBH input (p. 7), about 117 to 293 kW: not a home's boiler. Say: "three boilers, two of them of a home's size" |
| 2 | General | Lochinvar: 110 °F and 140 °F; 140 °F until satisfied, then 110 °F | 35 | confirmed | p. 68 | |
| 3 | General | The Prestige "does the same" when both circuits ask | 36 | corrected | p. 14, under "Parallel Shift" | Said only for one demand type: "When a Constant option is chosen in Demand Type, continuous CH1 and CH2 heating calls are generated. Simultaneous CH1 and CH2 calls will result in … the highest". With room thermostats the same is likely, not stated. For hot water without priority the highest target is stated generally |
| 4 | General | ECO Tec serves the circuits in turn, by priority, longest 30 and shortest 15 min as delivered | 37 | confirmed | pp. 4, 53 | Units M = minutes; the combi's default is 60 for the longest |
| 5 | General | One field study: one temperature level per house, set by the emitter that needs the warmest water | 3 | confirmed | pp. 47, 54 | With one exception among the plants |
| 6 | Table, 1 | One temperature, lowered until a valve stands at 90 % of its flow; 34, then 32 °C | 1 | confirmed | sections 4.2, 5.1, fig. 6 | |
| 7 | Table, 1 | 46 °C at design for all emitters, buffer 35 to 40.5 °C | 2 | confirmed | web | 115 °F; 95 to 105 °F |
| 8 | Table, 1 | ISE's 5 "floor-led" houses are layout 1; the bathroom radiator runs at the floor's level (32.0 °C in one) | 3 | corrected | pp. 47, 54, 75 | Numbers right (ID 555, mean heating-circuit temperature 32.0 °C). The source does not say that radiator and floor hang on one circuit without a mixer: that is the agent's reading and must be marked so |
| 9 | Table, 1 | Boiler's highest setpoint limited to the floor's | 16, 17 | confirmed | 16 p. 44; 17 p. 30 | |
| 10 | Table, 1b | The radiators' water reaches the loop; only the return is limited; the maker leaves the supply to the plant; 15 or 20 m² | 4, 5, 6, 7 | confirmed | 4 p. 1; 5 p. 3; 6 p. 12; 7 p. 1 | |
| 11 | Table, 2 | The highest request; the cooler circuit gets that water, its pump pulsed or stopped above a limit | 8, 9, 10, 12, 13, 35, 36 | confirmed | as rows 34–39, 41, 44, 46 | For [36] with the condition of row 3 |
| 12 | Table, 2 | tekmar: without a request no boiler target | 13 | confirmed | p. 19 | "'– – –' is displayed" |
| 13 | Table, 3 | The floor's setpoint plus a fixed excess; with a buffer the buffer's own curve, whoever asks | 8, 18, 20, 21 | confirmed | 8 pp. 181, 202; 18 p. 80; 20 p. 40; 21 p. 65 | |
| 14 | Table, 3 | Excess added to the highest setpoint of the mixed circuits [15] or of all [18] | 15, 18 | confirmed | 15 pp. 40, 63; 18 pp. 80, 82, 84 | |
| 15 | Table, 3 | None asks, with a buffer: boiler off | 21 | confirmed | p. 65 | "circulator (P4), motorized mixing valve (MV1) and the boiler are turned off" |
| 16 | Table, 4 | Makers ask for a boiler 10 to 15 K above; the pump may push water into the radiators' return when the boiler side stops | 22, 23, 24 | confirmed | 22 sheets 01–04; 23 p. 1; 24 pp. 38, 90, 91 | |
| 17 | Table, 4 | "A boiler curve falling below the setting plus the margin is not dealt with in any source" | 22, 24, 41 | corrected | 22 sheet 04; 24 pp. 90, 91; 41 p. 4 | A weather curve is indeed not named, but too cool water before the valve is: all three list it as a cause of a floor that does not reach its temperature, two with the cure: "Auf min. 10 - 15 K über gewünschter Fußbodenheizungstemperatur anheben" |
| 18 | Table, 11 | The boiler follows the radiators' curve; 130 °F gives 105 °F at −10 °F | 38 | confirmed | pp. 20, 21 | |
| 19 | Table, 11 | Accepted only for a floor of one zone, never set back | 38 | confirmed | pp. 22, 58, 59 | [29] agrees; [40] does not (row 83) |
| 20 | Statements | One store, separator or manifold: the highest requirement; separate circuits: alternating operation more efficient; all but one plant on one level | 3 | confirmed | p. 47 | |
| 21 | Statements | 5 led by the floor, 30 by the radiators, 10 neither; a fixed property of the house | 3 | confirmed | pp. 47, 48 | "Fixed property" is the agent's reading, a fair one |
| 22 | Layout 1, answer and row | Simulation: 3 rooms, heavy concrete, one ground-source heat pump; 13.5 and 21.4 % less electricity | 1 | confirmed | sections 2.1, 3.1, 5.2, table 2, 6 | Recalculated: 32/37, 33/42. The saving is not simulated electricity but worked out from a mean COP curve of about 100 heat pump models |
| 23 | Layout 1, answer and row | One built house: 46 °C at −23 °C, about 38 °C on average, no mixer, no weather curve, 119 gal | 2 | confirmed | web | The 100 °F is stated, not said to be measured; also a breezeway slab and a towel warmer |
| 24 | Layout 1, answer | "In five measured houses the few radiators simply run on the floor's water" | 3 | corrected | p. 47 | Given as description and example of the group ("Beschreibung / Beispiele"), at the floor's *temperature level*; the piping is not told (row 8) |
| 25 | Layout 1, row | 77 houses, 45 with unlike emitters; floor-heated and floor-led: 29–35 °C in 16, 35–41 °C in 4 | 3 | confirmed | pp. 47, 48, 62 | |
| 26 | Layout 1, answer | "Boiler makers who allow a floor straight on the boiler" ask for a limit and for a separate contact | 16, 17 | corrected | 16 pp. 1, 28, 44; 17 pp. 25, 30 | Not two makers' views: both manuals are for the same boiler, the GB162 (50 to 100 kW, "Commercial Boiler Series"). [16]: "must be equipped with a safety limiter"; [17] only: the contact "can be used" |
| 27 | Layout 1, row | Limit "in most cases 45 °C" | 16 | confirmed | p. 44 | The limit does not apply to hot water |
| 28 | Layout 1, row | Limit to the floor circuit's maximum; the open contact switches the boiler off | 17 | confirmed | pp. 25, 30 | It switches hot water off too (row 91) |
| 29 | 1b, answer | They ask that the plant's supply suits the floor's build-up; screed at the pipes 55 °C, mastic asphalt 45 °C | 4, 5, 6 | confirmed | 4 p. 1; 5 pp. 3, 4; 6 p. 12 | All three are IMI Heimeier's |
| 30 | 1b, answer and row | Climapor: at most 55 °C in the loop; surface 33–35 °C with tiles; 15 m²; closed for good where the air is warmer than the setting | 7 | confirmed | p. 1 | |
| 31 | 1b, answer and rows | IMI: 15 m² [4], 20 m² and 100 m at 12 mm [5, 6]; opens only below the setting; 0–5 = 0–50 °C; valve to 120 °C; spiral | 4, 5, 6 | confirmed | 4 p. 1; 5 pp. 2–4; 6 p. 12 | |
| 32 | 1b, row | Oventrop: 99, 91, 74, 61 W/m² at 75, 150, 225, 300 mm, 35 °C return, 24 °C room, 33 °C surface; 100 °C; 20 m² | 30 | confirmed | table | The 75 mm row is for 7.5 m² only (100 m of pipe) |
| 33 | 1b, "How sure" | "Three makers agree" on what is asked of the supply | 4–7, 30 | corrected | as above | Two: IMI (three sheets of one maker) and Climapor. Oventrop's sheet sets no condition for the supply but the valve's 100 °C |
| 34 | 2, answer and row | Siemens: supply can be higher through another consumer's request; 10-minute period, the share's formula, 3 min on, 2 min off, on by default | 8 | confirmed | p. 188 | Pump off for good where the asked supply is at or under the room setpoint; no effect where a supply sensor is fitted (mixed circuit) |
| 35 | 2, row | Highest request sets the boiler; a hot-water request replaces all others | 8 | confirmed | p. 202 | Also when hot water asks for less than a heating circuit |
| 36 | 2, row | The same protection, on by default; the causes named | 9 | confirmed | pp. 43, 74 | The way of pulsing is not given here |
| 37 | 2, answer and row | Kromschröder: pump off 8 K above the highest allowed supply, on again below limit + 5 K | 10 | confirmed | 5.6.1, p. 34 | |
| 38 | 2, answer and row | Buderus: at most one unmixed circuit recommended; floor only with an additional temperature guard | 11 | confirmed | pp. 5, 6 (printed 4, 5) | The guard's sentence is for any floor, not the unmixed one alone |
| 39 | 2, answer and row | Boiler setpoint = the largest of the circuits', hot water, outside requests | 12 | confirmed | p. 11 | |
| 40 | 2, answer and row | Direct floor (screed drying) only where it surely takes more than the boiler's lowest output; "in all other cases" a mixer | 12 | confirmed | p. 17 | The page also says a direct floor on a modulating condensing boiler is "oft üblich" |
| 41 | 2, answer and row | tekmar: highest request; hot water may damage a low-temperature system without a mixer; boiler cooled into the tank first | 13 | confirmed | pp. 19, 25 | Only in DHW mode 2 or 4 with the boiler's minimum off; the purge ends after 4 min, at 20 °F (11 K) below the hot-water target, or at the present target |
| 42 | 2, answer | "A closed valve or standing pump is not by itself tight" | 31 | corrected | pp. 12, 13, 61, 62 | The source speaks of "any unblocked piping circuit" with a standing circulator. Nothing on closed valves: these block. Strike "closed valve" |
| 43 | 2, row | A swing check valve does not stop forward flow, a spring-loaded one does | 31 | confirmed | pp. 12, 13, 62 (61 has the fault, not the valve) | A weighted flow check does too; 0.3 psi is enough up to about 25 ft (7.6 m) of height |
| 44 | 2, answer and row | Lochinvar: three requests with own setpoint and curve, the highest wins; mixing valves required | 35 | confirmed | p. 68 | |
| 45 | 2, row | Prestige: CH1 82 / 27 °C, CH2 55 / 27 °C | 36 | confirmed | pp. 10–12 | All four are the defaults |
| 46 | 2, row | Prestige: simultaneous calls, the highest setpoint | 36 | corrected | p. 14 | As row 3: "Constant" demand types only |
| 47 | 2, answer and row | ECO Tec: limit controls recommended on low-temperature circuits, wired to the external limit; up to three priorities; 1–240 min or off; the same priority runs together | 37 | confirmed | pp. 4, 5, 10, 53 | |
| 48 | 2, answer | Targets 80–120 °F for a slab, 120–180 °F for cast-iron radiators | 37 | confirmed | p. 55 | "Slab on grade"; a thin slab is 80–140 °F |
| 49 | 2, answer | "None of the three says what becomes of the hot water left in the boiler and pipes" | 36, 37 | not supported | 36 p. 13; 37 p. 68 | Two say it. [36]: 5 min of post pump "allows the heat remaining in the boiler … to be sent to the heating system", other calls ignored meanwhile. [37]: the ended circuit's pumps run on (30 s) "before switching to another call for heat". Neither says how hot the rest still is |
| 50 | 2, "How sure" | "Highest request": six makers | 8, 12, 13, 18, 35, 36 | confirmed | as above | Siemens, Buderus, tekmar, Viessmann, Lochinvar, ACV (with its condition) |
| 51 | 3, answer and row | Siemens 10 K, 0–50; the reasons | 8 | confirmed | p. 181 | |
| 52 | 3, answer and row | Siemens 5 K, 0–50; "added to the request" | 9 | confirmed | pp. 43, 44, 74 | |
| 53 | 3, answer and row | 10 K, 0–50, line 84, interconnected plants | 14 | confirmed | p. 7 | The file is the RVL472's installation instructions, G2526en, not the "basic documentation" |
| 54 | 3, answer and row | Vitotronic 200-H: 8 K, 0–40, on the highest present setpoint of the mixed circuits | 15 | confirmed | pp. 40, 63 | "min." 8 K above |
| 55 | 3, answer and row | Vitodens 200-W: 8 K, 0–20, per circuit | 32 | confirmed | pp. 47, 48 | |
| 56 | 3, answer and row | Planning guide: 0–40 K above the highest present setpoint, 8 K; floor or over 15 l/kW through a 3-way mixer; a guard | 18 | confirmed | pp. 68, 80, 82, 84 | The guide is for an **oil** condensing boiler; the file does not say so |
| 57 | 3, row | Example: floor alone behind a separator, boiler raised by the set difference | 19 | confirmed | p. 1 | Boilers of 45 to 150 kW |
| 58 | 3, answer and row | Buderus 5 K, 0–20 | 20 | confirmed | p. 40 | |
| 59 | 3, answer and row | Caleffi: 54 and 41 °C at design, 25-gal buffer on the radiators' curve also for the floor alone | 21 | confirmed | pp. 63–65 (61, 62 are on another subject) | |
| 60 | 3, answer | "In 45 measured heat-pump houses … on average 34–45 °C in 30 of the radiator or radiator-led houses and 45–55 °C in 12"; the level is the radiators' | 3 | corrected | pp. 47, 54, 62 | The 42 plants are 15 with radiators only and 27 radiator-led ones: not 42 of the 45. The level is the radiators' in 30 of the 45. Mixing in the return: right (pp. 54, 75) |
| 61 | 3, answer | In about half it never fell under 35 °C, also in mild weather | 3 | confirmed | p. 62 | Told as a deviation from what usual curves lead one to expect; for those always over 40 °C a better setting "scheint … denkbar", not as a need |
| 62 | 3, row | ID 548: half floors, half radiators, one store; 39–54 °C, mean 48 °C | 3 | confirmed | p. 61 | |
| 63 | 3, "How sure" | An excess is used: five controllers, three makers | 8, 9, 14, 15, 18, 20, 32 | confirmed | as above | |
| 64 | 4, answer | Boiler at least 10–15 K warmer, by the manifold's size [22, 23]; at least 15 K [24] | 22, 23, 24 | confirmed | 22 sheets 01, 02, 04; 23 p. 1; 24 p. 38 | [22] and [23] say it in almost the same words, so perhaps not two independent statements |
| 65 | 4, answer | 10 K between hot inlet and mixed outlet as condition for accuracy or for closing the hot side | 25, 26, 28 | confirmed | web, web, p. 2 | Accuracy: [25] only. [26] and [28]: cut-off when the cold side fails, a tap's need |
| 66 | 4, answer | "While that holds, the mixed water stays within ±3 K" | 25, 27 | corrected | 25 web; 27 p. 2 | [25] yes, but at unchanged pressure and at least 9 l/min. [27] names no margin: ±3 "depend on pressure and temperature", at 70 °C hot and 10 °C cold supply |
| 67 | 4, answer | Reacts "within a few seconds" | 31 | confirmed | p. 41 | Said of "high-quality" valves |
| 68 | 4, answer and row | ESBE 10–30 °C version: ±2 K at 3 K | 25 | confirmed | web | |
| 69 | 4, answer | Water cooler than the setting: hot port fully open, cold closed | 31 | confirmed | p. 43 | Described for a cold start |
| 70 | 4, answer | "The makers' cure for a floor that stays too cool is to open the return throttle, not to change the valve" | 22 | corrected | sheets 02–04 | That is the setting-up step *at the design temperature* of the boiler side. In the fault list the first cause is "Vorlauftemperatur im Primärkreis zu gering", its cure to raise it to at least 10–15 K above |
| 71 | 4, answer and row | IMI: adjust at a high boiler temperature; first cause a heat source below plan; 70 °C, 44/36 °C, 35 m²; 20–50 °C; thermostat stops the pump | 41 | confirmed | pp. 3–5 | |
| 72 | 4, answer and row | Oventrop: 90 °C before, 50 °C after; pump off at 60 °C, on again below; fixed or weather-led; no lowest value | 42 | confirmed | p. 2 | |
| 73 | 4, row | Multibeton: 70 to 35 °C; return 20–25 °C at least; guard 55 °C; pump into the radiators' return; check valve or separator | 22 | confirmed | sheets 01, 02, 04 | |
| 74 | 4, row | Rossweiner: 10–15 °C "to secure enough heat"; 70 to 40 °C; over 55 °C; 15 kW | 23 | confirmed | p. 1 | |
| 75 | 4, row | Uponor: 15 °C above; "also the first thing to check when the floor stays cold" | 24 | corrected | pp. 38, 90, 91 | It is one of the checks, the sixth of nine for a room that fails to warm; not the first |
| 76 | 4, row | Honeywell: hot inlet at least 10 K above the setting; also for floor heating | 26 | confirmed | web | |
| 77 | 4, row | Danfoss: ±3 °C, floors to 200 m², 70 °C hot | 27 | confirmed | p. 2 | 200 m² for DN 25 |
| 78 | 4, row | Caleffi: ±2 °C; 10 °C for the shut-off; hot inlet at least 55 °C; for taps | 28 | confirmed | p. 2 | |
| 79 | 11, answer and row | Proportional reset with a hand-set valve; 54 / 41 °C; figure 4-11 | 38, 29, 40 | confirmed | 38 pp. 20, 21; 29, 40 web | |
| 80 | 11, answer | 180 and 130 °F at 0 °F | 39 | confirmed | web | |
| 81 | 11, row | "Hand-set three-way valve: the two weather lines stay proportional" | 39 | corrected | web | The worked example has two hand-set flow valves (V1, V2) and closely spaced tees, no three-way valve. That one appears only for a further, still cooler manifold |
| 82 | 11, answer and row | One more cold zone: 112.5 to 109.5 °F, for hours with a heavy slab; "cannot respond"; "should only be used" for floors NOT zoned, NOT set back; radiators may be zoned | 38 | confirmed | pp. 22, 57, 58 | 44.7 and 43.1 °C recalculated |
| 83 | 11, row | The same with "hot water … reset by the boiler"; check valve in the hot pipe | 40 | confirmed | web | Left out: it gives the hand-set valve for "the lower temperature **zones**" (more than one) and asks for a motor only with "frequent setback … or temperature adjustment" |
| 84 | 11, row | [29] "stated, no figures" | 29 | corrected | web | No figures for the two circuits, but it warns as [38] does: not a good idea "to supply a zoned distribution system", worse with setback or much mass |
| 85 | 4, related | Uponor and Grant: a heat sink before the mixer may be needed when the boiler feeds only the floor; no further control where the source holds the temperature | 24, 33 | confirmed | 24 p. 7; 33 p. 5 | The two texts are the same word for word: one statement, not two |
| 86 | 4, related | Uponor's one-loop pump set heats only while the radiators are on | 24 | confirmed | p. 37 | |
| 87 | 4, related | "The British standard-setting guide" asks for a mixing device and a high-limit thermostat over 60 °C | 34 | corrected | p. 6 | Content right. BEAMA is a trade association; the guide sets no standard: "If we expand on the DBSCG requirements" (the government's compliance guide) |
| 88 | Contradictions | Lochinvar and ACV the highest, Weil-McLain in turn | 35, 36, 37 | confirmed | as above | ACV with the condition of row 3 |
| 89 | Contradictions | Hand-set valve moves with the boiler's curve; a self-acting one is meant to hold. 10–15 K against 5–10 K. Siemens pulses at any excess, Kromschröder from 8 K | 22, 38, 41; 8, 10 | confirmed | as above | |
| 90 | Contradictions | "[2] and [29] plead for one cool temperature for all rather than warm water mixed down in front of a condensing boiler" | 2, 29 | corrected | web | [2]: yes to one temperature, for cost and simplicity, with a heat pump; no condensing boiler. [29]: against running the boiler hotter than any load needs, but for unlike emitters its answer *is* mixing, with a motor on the valve |
| 91 | Questions 8 | The guard stops the boiler in some, only the pump in others | 17, 22, 23, 37, 42 | confirmed | as above | [16, 17]: the open contact stops the boiler "for heating operation and for domestic hot water operation" |
| 92 | Questions 5 | The excess goes to the unmixed radiators too | 18 | confirmed | p. 80 | Boiler water "= Vorlauftemperatur des Heizkreises ohne Mischer" |
| 93 | Questions 9 | "Only then is that valve accepted at all" | 38 | corrected | 38 p. 22; 40 web | True of [38] and [29]; [40], by the author of [29], uses it for several zones without frequent setback |
| 94 | Questions 10 | Needs within 10 °F of each other can probably share one mixing assembly | 38 | confirmed | p. 56 | |
| 95 | Sources, 43 | Radiators 60 °C and a bathroom floor 40 °C; a bypass at 65 / 35 °C | 43 | confirmed | file pp. 2, 3 (printed 48, 50) | |

Conversions were all redone: right.

"Nothing found": no source at hand contradicts the five entries. The third (the mixed temperature
below the margin) stands for curves and measurements, not for makers' words (row 17).

## "How sure", per question

| Question | The file's word | Mine | Why |
|---|---|---|---|
| Layout 1 | weak for boilers; fair for "one level for all is what is done" | weak for boilers; **weak** for layout 1 itself | ISE's 45 houses show one level at the *heat source*. Most of them then mix the floor down: that is layout 3. Only the 5 floor-led ones may be layout 1, and their piping is not told. [16] and [17] are one boiler |
| 1b | fair for what makers ask (three makers); none for a changing supply | fair, on **two** makers; none | Rows 29, 33 |
| Layout 2 | fair to strong for "highest request"; fair for the changing water; none for the effect | the same, but "fair" only for "it is offered" | Three manuals, one of them for 117–293 kW; nobody reports its result |
| Layout 3 | strong for the excess and its size; none that it is the best | the same | |
| Layout 4 | fair to strong for 10–15 K (six makers) | **fair** | Three makers ask it for the heat, two of them in nearly the same words. The other three give 10 K for accuracy or for a cut-off, one on a tap valve |
| Layout 11 | fair for the behaviour | fair for the behaviour; **weak** for "only one zone" | [40] says otherwise |

## What the answers leave out that their own sources say

- **The heat left behind** has a published treatment: the ended circuit's pump runs on, 5 min [36, p. 13]
  or 30 s [37, p. 68], before the next circuit is served; the Prestige ignores other calls meanwhile.
- **A floor's safety contact stops hot water too** [16, p. 28; 17, p. 25].
- Uponor's floor behind a self-acting valve needs water at least 15 K above its own; too cool water
  before the valve is a listed fault with three makers [22, 24, 41]. This is the direct warning for
  cooler boiler water when only such a floor asks.
- tekmar's purge may end with the water still hot: after 4 min or 11 K under the hot-water target [13, p. 25].
- [29] and [38] both say why a hand-set valve fails: a zone that opens, a setback, a heavy floor.
- [43, printed p. 50]: a mixer lowers the number of burner starts, "zeigt die Praxis"; said by a maker's
  editor, with no number.
- [2]: the buffer was held at 95–105 °F only to preheat hot water; a weather curve would have allowed
  cooler water.
- [35, p. 69]: with its weather curve on, the boiler raises a request's setpoint in steps (at most 20)
  while the request goes on too long. A sign of need by time, useful for Q2.

## Sources

1. Tahersima, F., Stoustrup, J., Rasmussen, H. (2011), Optimal Power Consumption in a Central Heating
   System with Geothermal Heat Pump, 18th IFAC World Congress; preprint, Aalborg University (vbn.aau.dk).
   Local: `2011_Tahersima_heat_pump_underfloor_radiator_IFAC.pdf`. Private study.
2. Siegenthaler, J. (2020-01-07), Mixed emitters, *Plumbing & Mechanical*.
   <https://www.pmmag.com/articles/102613-john-siegenthaler-mixed-emitters>. No licence stated.
3. Günther, D. et al. (2025-11-25), *WP-QS im Bestand, Abschlussbericht*, Fraunhofer ISE, 241 pp.,
   FKZ 03EN2029A. Local: `2025_Fraunhofer_ISE_WP-QS_im_Bestand_Schlussbericht.pdf`.
4. IMI Hydronic Engineering (2/2021), *Flyer RTL mit Voreinstellung*, 3401-01.483.
   <https://assets.imi-hydronic.com/Documents/Marketing%20material/German%20International/Flyer_RTL_mit_Voreinstellung.pdf>.
   Local: `IMI_Heimeier_Flyer_RTL_mit_Voreinstellung.pdf`. (The full RTL sheet, 3400-01.483, 11.2017, says the
   same, 15 m²; local under a wrong name, see below.)
5. IMI Heimeier (10.2022), *RTL-DX*, ed. 2. <https://www.heinze.de/m2/94/65394/etc/49/48750849.pdf>.
   Local: `IMI_Heimeier_RTL_heinze_48750849.pdf`.
6. IMI Heimeier (10.2022), *Multibox K, RTL, K-RTL*, 3600-01.483 ed. 5.
   Local: `IMI_Heimeier_Multibox_K_RTL_K-RTL_DE.pdf` (fetched by another agent).
7. Climapor (2021), *RTL UP Rücklauftemperaturbegrenzer, Montage- und Bedienungsanleitung*.
   <https://media.hornbach.at/hb/ownersmanual/as.47409563.pdf>. Local: `2021_Climapor_RTL_Regelbox_Anleitung.pdf`.
8. Siemens / Landis & Staefa (2000), *RVA63.242, RVA53.242 Basisdokumentation*, CE1P2373D. In INDEX.
9. Siemens (2014), *RVS46.. User Manual*, CE1U2353en. In INDEX.
10. Elster Kromschröder (06.13), *Lago 0321*. In INDEX.
11. Buderus (2022/07), *MM100*, 6721842828. Local: `i28-valve/buderus/mm100-installation-6721842828.pdf`.
12. Buderus, *Planungsunterlage Logamatic EMS plus*. Local: `i28-outdoor/buderus-ems-plus/planungsunterlage-ems-plus.pdf`.
13. tekmar, *House Control 422, installation manual*. Local: `tekmar_422_House_Control_installation_manual.pdf`
    (fetched by another agent).
14. Siemens, *RVD… / RVL… Basic documentation*. Local: `Siemens_RVD_RVL_basic_documentation_c0DsX6J7.pdf` (another agent).
15. Viessmann (2019), *Vitotronic 200-H HK1B, HK3B*, 5727230. In INDEX.
16. Worcester Bosch, *Installation and servicing*, 6720813171. Local:
    `Worcester_Bosch_6720813171_installation_servicing.pdf` (another agent).
17. Buderus (2014/10), *Logamax plus GB162-80/100 kW*, 7746800103. Local: `Buderus_GB162_80_installation.pdf`.
18. Viessmann, *Planungsanleitung Vitorondens 200-T*. Local: `Viessmann_Vitorondens_200-T_Planungsanleitung.pdf` (another agent).
19. Viessmann (2015), *Anlagenbeispiel* 4605522_1504_04. Local: `2015_Viessmann_4605522_Anlagenbeispiel.pdf` (another agent).
20. Buderus (2012), *Logamatic 4321/4322 Serviceanleitung*, 6720803705. In INDEX or local.
21. Caleffi (2014), *idronics 14, Controlling hydronic systems*. Local:
    `2014_Caleffi_idronics_14_Controlling_hydronic_systems.pdf` (another agent).
22. Multibeton (08/2026 on the sheet), *Festwert-Regelset, Datenblatt*.
    <https://multibeton.de/resources/dokumentation-fbh/p_06_regelset-de.pdf>. Local: `2024_Multibeton_P06_Regelset.pdf`.
23. Rossweiner Armaturen (11/2013), *Festwertregelset F36, Montage- und Betriebsanleitung*, 5395100.
    <https://documents.unidomo.de/de/flma_festwertregelset.pdf>. Local: `Roth_Festwertregelset.pdf` (named wrongly: not Roth).
24. Uponor UK (July 2013), *UFH installation guide, technical information*. Local:
    `Uponor_UK_UFH_installation_guide.pdf` (another agent).
25. ESBE, *VTA370 / VTA570*, product page. <https://esbe.eu/group/products/controllers/vta370-vta570>.
26. Honeywell, *TM200*, product page.
    <https://buildings.honeywell.com/ae/en/products/by-category/building-management/field-devices/valves/expansion-valves/themostatic-mixing-valve-tm200>.
27. Danfoss (2024.02), *TVM-H data sheet*, AI125086478445en-010603.
    <https://assets.danfoss.com/documents/364976/AI125086478445en-010603.pdf>. Local: `Danfoss_AI125086478445_shunt.pdf`.
28. Caleffi (2024), *5213TMX series*, 48290.02.
    <https://www.caleffi.com/sites/default/files/media/external-file/48290_EN.pdf>. Local: `Caleffi_48290_521_thermostatic_mixing_valve.pdf`.
29. Siegenthaler, J. (2006-03-30), A Burning Question, *Plumbing & Mechanical*.
    <https://www.pmmag.com/articles/89697-a-burning-question>.
30. Oventrop, *Unibox / Unibox RTL, Datenblatt* (dealer-hosted).
    <https://media.selfio.de/downloads/pdf/F11828-Datenblatt-Unibox-Unibox-RTL.pdf>. Local: `Oventrop_Unibox_RTL_Datenblatt_F11828.pdf`.
31. Caleffi, *idronics 19, Proven hydronic distribution systems*. Local:
    `Caleffi_idronics_19_Proven_hydronic_distribution_systems.pdf` (another agent).
32. Viessmann (09/2021), *Vitodens 200-W B2HE Service*, 6167813-04. In INDEX.
33. Grant UK (2026), *UFH installation instructions*, DOC0211. Local:
    `2026_Grant_UK_UFH_installation_instructions_DOC0211.pdf` (another agent).
34. BEAMA (2019), *Underfloor heating controls guide*. In INDEX (p. 6).
35. Lochinvar (file dated 2023-05-16), *Knight XL 400–1000, Installation & Operation Manual*,
    100329949_2000586636 Rev T.
    <https://s3.amazonaws.com/s3.supplyhouse.com/product_files/Lochinvar-KBX0650N-Install-Instructions.pdf>.
    Local: `Lochinvar_KBX0650N_installation_operation.pdf`.
36. ACV (2014), *Prestige 42-50-75-100-120 Solo, System Control ACVMAX*, 660Y2700 C.
    <https://downloads.acv.com/NT_660Y2700_C_Prestige_2014_SOLO%2042-50-75-100-120-System%20control_EN.pdf>.
    Local: `2014_ACV_Prestige_Solo_system_control_660Y2700C.pdf`.
37. Weil-McLain (10/2023), *ECO Tec Series 2, Advanced Manual*, 550-100-272/1023.
    Local: `2023_Weil-McLain_ECO_Tec_Series_2_advanced_manual.pdf` (another agent).
38. Caleffi (2009), *idronics 7, Mixing in hydronic systems*, 80 pp.
    <https://www.caleffi.com/sites/default/files/media/external-file/Idronics_7_NA_Mixing%20in%20hydronic%20systems.pdf>.
    Local: `2009_Caleffi_idronics_7_Mixing_in_hydronic_systems.pdf`.
39. Siegenthaler, J. (2000-06-23), Two For The Price Of One, *Plumbing & Mechanical*.
    <https://www.pmmag.com/articles/84915-two-for-the-price-of-one>.
40. Siegenthaler, J. (2008-09-15), Lowering Radiant Temperatures, *Plumbing & Mechanical*.
    <https://pmmag.com/articles/99594-lowering-radiant-temperatures>.
41. IMI Heimeier, *Fußboden-Regel-Set* (undated copy). <https://www.heinze.de/m2/94/65394/etc/00/48750800.pdf>.
    Local: `IMI_Heimeier_Festwertregelset_heinze_48750800.pdf`.
42. Oventrop (V2417), *Regufloor HN24 / HW24, Datenblatt*, DE-02103-11516.
    <https://media.contorion.de/content/pdf/ede/de/ovdb_1151601-1.pdf>. Local: `Oventrop_Regufloor_1151601.pdf`.
43. Rogatty, W. (Viessmann) (2005), Sinnvoll mischen, *SBZ* 20/2005, pp. 46–51.
    <https://www.sbz-online.de/sites/default/files/ulmer/de-sbz/document/file_153852.pdf>.
    Local: `SBZ_153852_Heizkreise_Radiatoren_Fussbodenheizung.pdf`. Read; adds for layout 3: a house with
    radiators and a small floor "in the bathroom", boiler e.g. 60 °C, floor 40 °C; where the difference
    is large (65 to 35 °C) a bypass with a fixed return share gives the mixer a better working range.

All makers' documents: all rights reserved, own study only.
