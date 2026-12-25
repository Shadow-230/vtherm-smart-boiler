# 16. The proof

Questions: Q12.1 to Q12.5 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked on 2026-12-24 against the sources. Local PDFs were read by `pdftotext`, pages as printed
unless "PDF p." is written; "web" = read through WebFetch, so its quotes are the tool's. No source
was missing; one search was used, none of the source files was fetched again.

## Counts

Findings checked: 100 (the 55 table rows, six of them split in two or three because their parts
fared differently, and the claims of the answers, layout statements and question list that are not
in a row). Confirmed 75; corrected 21; not supported 1; not openable 0; second-hand only 3.

"Kh" = Kelvin-hours. "R" = table row, "A" = answer, "L" = layout statement, "Q" = question list.

## Q12.1

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 1 | R | Boegli: three circuits behind mixers, −15 %, Kh too cold and too warm | 1 | confirmed | pp. 3–5, Tab. 1–3, p. 4 fn 1 | Conditions left out: circuit 1 ran the new control only from 23 Apr 2021, its baseline is mostly winter; the Kh averages are not corrected for weather, so 0.64→1.22 is partly the season |
| 2 | R | Lindelöf: ten sites in turns, 25.4 ± 3.4 %, 3–51 % | 2 | confirmed | pp. 413, 415–418, Tab. 1, Fig. 3 | Left out: the authors are the maker (Neurobat); standard error at a single site up to ±0.53; emitters and boilers not stated |
| 3 | R | Pergantis: 59 days, 33 new, −18.7 %, discomfort 4.8 / 4.6 % | 3 | confirmed | web, §1.5, 3.1, 5–5.3 | Air-to-air, as the file says. The rest of the 59 days was commissioning and old control |
| 4 | R | Ewing: −1.2 to 14.8 %, mean 7.3 %; 71.9→72.6 °F | 4 | confirmed | pp. 2.51–2.55 | The work included a tune-up of the boilers |
| 5 | R | Heeb: "a gap of five days"; one circuit of a test building | 12 | corrected | pp. 41–54 | The outage ran from 3 May 12:00 to 7 May 16:00: about **four** days. The building is an event centre on a local heat network, not a home and not a boiler. −10.7 / −15.2 K, up to 9 °C, "repeat in winter" are right |
| 6 | R | Le: −8.2 %, about 30 % fewer starts, 80 days, −7 K | 9 | confirmed | pp. 4–5 | 8 of 12 rooms heated. The results of the bench step are not presented |
| 7 | R | Kummert: supply temperature "of two offices' zone" | 34 | corrected | pp. 565–567 | The control sets the **building's** radiator water; two offices are its reference zone, the other rooms keep thermostatic valves (p. 565). Turns, 170 days, one week left out, −13 and −12 % are right |
| 8 | R | PARR: starts and gas at Cary and Chicago | 35 | confirmed | pp. xi, 12–16, 19, 23 (Tab. 9), 31 (Tab. 14), 34 | Left out: season 1 gave no noticeable change, the figures follow a chip change; Chicago rests on about one month of data; after complaints in a cold snap the site switched the units off (the cause was later found elsewhere) |
| 9 | R | Nesta: −0.209 kWh/day; 22 / 20.7 / 20.4 % | 8 | confirmed | web | |
| 10 | R | Olsson: −4 kWh/m², −0.4 °C where the temperature fell | 7 | confirmed | abstract; pp. 5–7 | All buildings together: about ±0 |
| 11 | R | Roth: 12.8 against 11.3 %; 13 and 16 of 19 | 13 | confirmed | whole paper | |
| 12 | R | Roth: about half of the outdoor sensors badly placed | 13 | second-hand | footnote 14 | A quotation of New Ecology 2018, another set of buildings; not the 12 sites |
| 13 | R | BEAMA: 7-hour tests at 4.2 and 8.9 °C | 14 | confirmed | §2.2, Tab. 4 | |
| 14 | R | BOPTEST: Kh, excursions, no measure of starts | 6 | confirmed | web, Eq. 13, 17 | |
| 15 | R | Shi & Jones: three field tests, "−31.9 % energy and −36.2 % Kh" | 5 | corrected | §1.1; pp. 10–12, Tab. 4 | Both figures are from a **BOPTEST simulation** with a heat pump. In the house (three six-day runs) "weather-matched quantitative energy comparisons cannot be made", and the built-in control had the **lowest** Kh (0.0020 against 0.0145–0.0284 per step) |
| 16 | R | OSTI: five or more starts an hour, 0–28 % | 10 | confirmed | PDF p. 43 (printed 27) | |
| 17 | R | Khabbazi: 57 / 22 %; 9 % give an interval; 71 % | 11 | confirmed | pp. 16–22 | Left out: all heating and cooling, 154 of 206 tests in commercial buildings, only predictive and learning control |
| 18 | R | BRE: field trials ideal, rarely done | 15 | confirmed | §5.1, p. 23 | |
| 19 | R | Trial of time-proportional thermostats: 82.86→83.21 %, not significant | 15 | second-hand | pp. 97–98, §5.7.3 | The Energy Saving Trust's trial, as BRE quotes it |
| 20 | A | The usual way: new and old control in turns in one building | 1–4, 34 | confirmed | as rows 1–4, 7 | |
| 21 | A | The comparison is "daily heat against outdoor temperature" in all four | 1–4 | corrected | as rows 1–4 | Outdoor temperature in [1][2]; the difference **indoor minus outdoor** in [3][4] |
| 22 | A | Kh, share of time in ±0.5 °C, deviation, asking the people | 1, 2, 3, 5, 6, 8 | confirmed | as above | |
| 23 | A | "spread of weekly mean temperature" | 7 | corrected | Eq. 1 | The standard deviation of the building's **hourly** mean temperature **within** each week |
| 24 | A | No field trial of a supply-temperature control read here reports starts; PARR's does, for a delay | 1–4, 9, 12, 34, 35 | confirmed | as above | |
| 25 | A | At least 7 days, better a month; measured baseline in the same building | 11 | confirmed | pp. 16–22 | |
| 26 | L | "Radiators on one circuit without a mixer [9][12]" | 9, 12 | corrected | 12 pp. 15, 20 | [12]'s circuit sits behind a motor-driven three-way mixer, one of five circuits: layout **7**. [9] does not say |
| 27 | L | [1] behind mixers (7, near 6); [4] layout 2; [5] floor only | 1, 4, 5 | confirmed | as above | In [1] the boiler's own control drives the mixers |

## Q12.2

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 28 | R | Class VI not verified; 19.0 / 18.0 against 21.3 / 21.9 °C | 14 | confirmed | §3.1 Tab. 1, §4.1 | |
| 29 | R | Kummert: discomfort above 5 % dissatisfied, 21–24 °C, occupied hours | 34 | confirmed | pp. 564–565 | |
| 30 | R | Setpoint shifted until 3 % of the time is too cold | 16 | confirmed | §2.4–2.5 | |
| 31 | R | The same 3 % rule | 17 | confirmed | method | |
| 32 | R | Hajian: under 6 % of the year below 21 °C; 0.2 against 0 %; −8.9 % | 18 | confirmed | pp. 3–4, 10 | −8.9 % is the space heating's peak; the total's −13.7 %. "Practically no effect" on energy is the authors' word |
| 33 | R | Running average of Kh at or below the budget | 5 | confirmed | §1.1, pp. 10–12 | A target inside the control, not an agreed mark; in the house "close to or below" it |
| 34 | R | "no significative impact on comfort" | 1 | confirmed | p. 5 | With the season's caveat of row 1 |
| 35 | R | Rooms reach the setpoint; some allowed 2 °C below | 12 | confirmed | pp. 41–54 | One reference room was at times 0.5–1 °C below even that; the author calls the control prone to faults (radio links) |
| 36 | R | Compared with a criterion or another control | 6 | confirmed | web | |
| 37 | A | A conclusion only if both heat and discomfort are equal or less | 34 | confirmed | pp. 565–567 | |
| 38 | A | Five or more starts in an hour is a "warning sign" | 10 | corrected | PDF p. 43 | "not necessarily a fault on its own": the flag is raised when over 40 % of those hours are at ≤ 30 % or ≥ 90 % firing |
| 39 | A | No agreed pass mark; none for starts | all | confirmed | – | Nothing at hand contradicts |
| 40 | L | Used with radiators or with floor, never in one house with both | 1, 5, 12, 14, 16–18 | confirmed | as above | |

## Q12.3

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 41 | R | Andersen: 2.4·10⁻³ mm, about 1 %; hysteresis the main difficulty | 19 | confirmed | §5–6 | |
| 42 | A | "about 1 % of its **travel**" | 19 | corrected | §5–6 | "relative uncertainty of 1%", not of the travel. Steady model, temperature changed slowly; the head's own heat-up time is not in it |
| 43 | R | Kopmann: flow tripled, 0.02 mm; 1000→500 W; 2 K; 4 K; one wrong boundary | 20 | confirmed | §6 | The rooms and the heat output are simulated |
| 44 | R | Tahersima: high gain at low demand, the room swings | 27 | confirmed | abstract, §I | |
| 45 | R | LBL: 5 elements, 1.24, 0.35; no check stated | 28 | confirmed | web | |
| 46 | R | LBL: at low flow the return may be calculated below the room | 28 | corrected | web | The page says this of the **EN 442-2 method**; its own model is split in elements and differs from it there |
| 47 | R | Karlsson: 16 %, 0.3–1.5 °C, 3.0 h, 3.23 days; two-node "surprisingly accurate" | 21 | confirmed | pp. 13–17, 35 | Bare slab without a floor covering |
| 48 | R | Sourbron: 7.5 and 6 % | 29 | confirmed | abstract | |
| 49 | R | Kull: +29 / +23 % before, 0.2 / 1.3 % after calibration; 2146 W | 16 | confirmed | results | Calibrated and judged on the same three days: no independent check. 2146 W is the on/off case |
| 50 | R | Parts: 1–5 %, about 1 K, < 1 %, 2.5 %, +1.3 %, 7 min | 22 | confirmed | abstract; §4.3.3 | |
| 51 | R | "all plain on/off cases overstated (5.7 and 4.8 %)" | 22 | corrected | PDF pp. 20–21 | All overstated, but 5.7 / 4.8 % is the default case alone (2 K dead band) |
| 52 | R | OPSYS: 8 % below the bench in 21 days; return "almost identical" | 30 | confirmed | p. 12 | |
| 53 | R | Bennett: over 50 starts a day at 8.5 times; 53; 6–9 % | 25 | confirmed | pp. 713–719, 723 | One simulated home (28 kW) beside a median from another study: no check of the model's starts |
| 54 | R | DESNZ: 0.42 kWh, 54.6 °C, 50.4 %, about 88 % | 23 | confirmed | pp. 8, 12 | |
| 55 | A | "steady-state curves … overstate the efficiency below the boiler's lowest output" | 23 | corrected | pp. 4, 8, 12 | The model tested **already corrects for cycling**. It fits a boiler of 30 % least output, cycling too, and overstates one of 10 % below its least output |
| 56 | R | Satyavada & Baldi: about 0.5 %, steady only | 24 | confirmed | 2018, pp. 126–128 | The 2016 paper gives no percentage ("good match") |
| 57 | R | BOPTEST (a): 81 m², 6 zones, 0.9, 11 %, 600 s | 26 | confirmed | web | |
| 58 | R | BOPTEST (b): ±1 K, two loops, library floor, envelope briefly checked | 26 | confirmed | web | |
| 59 | R | BOPTEST (b): 44.5 m² | 26 | not supported | web | The cited page gives no floor area in its text |
| 60 | A | The ready houses use a boiler efficiency of 0.9 "and state no check" | 26 | corrected | web | Only (a) has a boiler and states no check; (b) has a heat pump and states a brief check of the envelope |
| 61 | R | Carlon: 10 / 30 %; fuel 10 % | 36 | confirmed | abstract | |
| 62 | R | Kummert: 470 / 486, 686 / 708; 3.5 and 6 % | 34 | confirmed | pp. 563, 567, Tab. 4–5 | |
| 63 | R | Tahersima: 32 / 37 and 33 / 42; 13.5 and 21.4 % | 37 | confirmed | Tab. 2 | |
| 64 | R | Hajian: under 15 %, 8.94 % | 18 | confirmed | §2.4 | |
| 65 | A | A model checked with one control may not hold for a very different one | 34 | confirmed | p. 563 | |
| 66 | L | No checked model for 1, 1b, 4, 9, 10, 12; no ready house with both emitters | 26, 37 | confirmed | – | Nothing at hand contradicts |

## Q12.4

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 67 | R | ISE: 45 houses; 5 / 30 / 10; a third and two thirds; one temperature level but for one | 31 | confirmed | pp. 46–47, 54, 75 | |
| 68 | A | Floor-only share of the heated area from about 96 % to 0 % | 31 | confirmed | Fig. 27, p. 47 | Read off the graph; fan coils count among the rest in a few houses |
| 69 | R | Leiria: bathroom floor "always in use", possible summer load, no share | 32 | confirmed | PDF pp. 6, 11 | |
| 70 | R | Brand: 40 %, 0.6–2.2 °C | 38 | confirmed | web, abstract | Simulated, as the file says |
| 71 | L | [31]: both emitters at one level, "the floor by mixing in return water" | 31 | corrected | pp. 47, 54, 75 | True where the radiators need warmer water. In the floor-led houses the heat pump's water is already at the floor's level and the bathroom radiator runs at it; how these are piped is not said |

## Q12.5

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 72 | R | Boegli: default curve; curves too warm on purpose | 1 | confirmed | pp. 1–2; Tab. 2–3 | |
| 73 | R | Lindelöf: existing weather-led control; seldom set well | 2 | confirmed | p. 413 | "remarkably difficult to properly configure" |
| 74 | R | BEAMA: 15 / 9 %, then 8 / 7 % | 14 | confirmed | Tab. 1, 2, 4 | |
| 75 | A | The saving fell "after the boiler was adjusted and balanced" | 14 | corrected | §3.2.1, §4.2, §5.1, p. 20 | Between the phases the boiler was **replaced** (32→24 kW) and the neighbouring house's heating changed, so the heat loss did too. Part of the 8 % may be a cooler room (20.3 against 21.0 °C). Not a clean pair |
| 76 | R | Kummert: 15–20 and about 10 %; two baselines | 34 | confirmed | pp. 565, 567 | Simulated season |
| 77 | A | The control "did badly with an on/off electric heater" | 34 | corrected | p. 569 | Only in the cold period (6 % saved, more discomfort); in the warm one 25 % saved with better comfort |
| 78 | R | OPSYS 2.0: −11 % cost, 97 days, −2.3 %, skilled owner | 33 | confirmed | pp. 10–11 | The 11 % is "estimated". Load shifting by price, not a supply control |
| 79 | A | The well-adjusted curve is what the authors "call not representative" | 33 | corrected | p. 11 | They say so of the savings of the **price-led control**, for two reasons: a skilled owner with a low temperature from the start, **and** a low-energy house |
| 80 | R | OPSYS 2018: baseline "typical uncoordinated on/off control" | 30 | confirmed | pp. 9–14 | |
| 81 | R | OPSYS 2018: valves up to five times as often | 30 | corrected | pp. 15–16 | A **two-day simulation**, against on/off driven by a PI rule |
| 82 | R | BRE: conditions met under 9 % of the time | 15 | second-hand | p. 97 | The Energy Saving Trust's trial, as BRE quotes it |
| 83 | R | Khabbazi: twin buildings or a climate chamber are best | 11 | confirmed | pp. 17–18 | |
| 84 | R | Kull and Parts: on/off and PI; default PI settings do not suit floors | 16, 22 | confirmed | results | [22] is simulated rooms with laboratory actuators, not one house |
| 85 | A | Simulated baseline tends to overstate; "put a thumb on the scale" | 11 | confirmed | pp. 17–18 | "**may** systematically overestimate"; no statistical proof |
| 86 | A | Standard case: thermostat with thermostatic valves; base case among the most important factors | 15 | confirmed | §5.2, p. 23 | |
| 87 | A | "or the test house's built-in control [6]" | 6 | corrected | – | Not in [6]; it is in **[5]**, p. 10: "built-in BOPTEST PI controller" |
| 88 | A | "BRE suspects, without proof," a conflict with the boiler's own logic | 15 | corrected | p. 98 | The trial's report names it as a possible reason; BRE adds: "No evidence of this conflict occurring was identified" |
| 89 | A | No trial of one supply control over different room controllers | – | confirmed | – | Nothing at hand contradicts |

## Question list

Items 3, 4, 7, 9 and 10 only repeat rows 28, 3, 11, 5 and 1; item 8 repeats row 88.

| # | Where | Finding | Src | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|---|
| 90 | Q1 | The order of the tests matters for controls that learn | 14 | confirmed | p. 15 | |
| 91 | Q1 | A full week in a very heavy building | 34 | confirmed | pp. 565–566 | |
| 92 | Q1 | "No other length was found" | 11 | corrected | p. 22 | The review gives one: the effects of the building's heat store "typically last no more than a handful of days" |
| 93 | Q2 | One sensor up to 9 °C too warm | 12 | confirmed | p. 42 | |
| 94 | Q2 | "about half were badly placed at the sites of [13]" | 13 | corrected | footnote 14 | Not at its sites: a quotation of New Ecology 2018 (row 12) |
| 95 | Q5 | Valve movements as wear | 30 | confirmed | pp. 15–16 | With row 81's condition |
| 96 | Q6 | Some buildings with room feedback used more | 7 | confirmed | pp. 5–7 | |
| 97 | Q7 | The prediction rests on the share of emitters without room control | 13 | confirmed | whole paper | |
| 98 | Q11 | A controlled quarter overstated the saving by 195 % | 39 | confirmed | web, full text | Cost, not heat: 1.83 against 0.62 dollars in a five-day cold snap; electric heat pump |
| 99 | Q12 | Fewer starts in spring and autumn, more in midwinter | 35 | confirmed | Tab. 9 | |
| 100 | Q13 | People open windows when too warm; the model must show it | 34 | confirmed | pp. 566–567 | |

## "How sure", per question

| Question | The file | Mine | Why |
|---|---|---|---|
| Q12.1 | strong for the way of testing; weak for starts | the same, but only **fair** for Kh as proof | Turns in one building are well founded. For Kh, [5]'s gain is simulated and [1]'s averages are not corrected for season |
| Q12.2 | fair; weak; none | the same | |
| Q12.3 | fair for valve and floor; fair for starts of oversized boilers; weak at the lowest output | valve and floor the same; starts **weak** | [25] is one simulated home that meets another study's median; its count of starts was never checked. For the floor, [16] was calibrated and judged on the same three days |
| Q12.4 | none | the same | |
| Q12.5 | fair; none | **weak to fair**; none | That the baseline changes the result is well argued, but the laboratory pair changed the boiler and the heat loss too, and [34]'s two figures are simulated |

## What the answers leave out, that matters for a home

1. **The built-in floor control kept the rooms best in the only field test of a Kh budget [5].** The
   file reads as if the new control had won there.
2. **Rooms got cold or people complained in two trials.** In [12] a reference room fell below even
   its allowance and radio links failed; in [35] the site switched the devices off in a cold snap.
3. **A trial has to be long after a change:** [11] gives "a handful of days" for the heat store.
4. **Who measured:** [2] was written by the maker of the control, [14] is a trade association's.
5. **Not a home's gas boiler:** [3] air heat pump, [5] and [33] heat pumps, [7] district heating, [12]
   a heat network, [24] a 944 kW boiler, [34] a university building. The rows mostly say so, the
   answers do not.
6. [31]: circuits connected separately can be fed in turn at different temperatures, "damit
   effizienter" (p. 47), yet all but one of the 45 houses use one level.

## Sources

Local files are in `research/literature/`.

1. Boegli, Stauffer, Koch, Gorecki, Langou, Hutter (2022), smart thermostatic valves and heat generator control, CLIMA 2022, doi 10.34641/clima.2022.413. CC BY 4.0 (printed in the paper; the row in `INDEX.md` says "no licence stated" and is to be corrected). `2022_Boegli_et_al_Smart_thermostatic_valves_heat_generator_control_CLIMA.pdf`
2. Lindelöf et al. (2015), field tests of an adaptive predictive heating controller, CISBAT 2015, pp. 413–418, https://infoscience.epfl.ch/record/213358. No licence noted. `2015_Lindelof_et_al_Field_tests_adaptive_MPC_heating_CISBAT.pdf`
3. Pergantis et al. (2024), arXiv 2402.07032, https://arxiv.org/abs/2402.07032. Web page.
4. Ewing, Neumeyer, Pigg, Schlegel (1988), *Effectiveness of boiler control retrofits on small multifamily buildings in Wisconsin*, ACEEE Summer Study, vol. 2. `1988_ACEEE_V2_005_boiler_reset_cutout_field_test.pdf`
5. Shi, Jones (2026), Kelvin-hour budgets in predictive control, arXiv 2609.06698. `2026_Kelvin-hour_budgets_MPC_field_arXiv_2609.06698.pdf`
6. IBPSA Project 1, BOPTEST, appendix on measures, https://ibpsa.github.io/project1-boptest/docs-design/appendix_KPI.html. Web page.
7. Olsson, Filipsson, Trüschel (2023), *Feedback Control in Swedish Multi-Family Buildings …*, Energies 16:6747, doi 10.3390/en16186747, CC BY. `2023_Olsson_Filipsson_Truschel_Feedback_vs_feedforward_heating_control_multifamily_Energies.pdf`
8. Nesta (2023), *The impact of boiler optimisation on gas consumption and household comfort*, https://www.nesta.org.uk/report/the-impact-of-boiler-optimisation-on-gas-consumption-and-household-comfort. Web page; its tables disagree with one another in places.
9. Le, Scheunemann, Anisits (2025), *Adaption of the heating curve for heating systems*, IBPSA Building Simulation, doi 10.26868/25222708.2025.1141. `2025_Adaption_of_the_heating_curve_IBPSA_BS2025_1141.pdf`
10. New Ecology (2024), *Optimizing Hydronic Heating for Comfort and Performance in Multifamily*, OSTI 2499544. `2024_OSTI_2499544_condensing_boilers_multifamily.pdf`
11. Khabbazi et al. (2025), review of field demonstrations of predictive and learning control, arXiv 2503.05022v6. `2025_Khabbazi_et_al_Field_demonstrations_MPC_RL_HVAC.pdf`
12. Heeb (2021), bachelor thesis, HAW Hamburg, hdl 20.500.12738/14443. `2021_Heeb_HAW_Hamburg_Bedarfsgefuehrte_Vorlauftemperaturregelung_smartpro.pdf`
13. Roth, Kromer (2024), changes of the outdoor reset curve from connected-boiler data, ACEEE. `2024_ACEEE_Connected_boiler_data_outdoor_air_reset_curve_changes.pdf`
14. BEAMA / University of Salford (2021), *Assessing the energy savings from advanced room thermostat controls in a whole house test facility*. Trade association. `BEAMA_Salford_tests_load_weather_compensation.pdf`
15. BRE for BEIS (2017), *Evidence gathering – compensation and TPI heating controls*. `2017_BRE_Compensation_and_TPI_heating_controls_evidence.pdf`
16. Kull, Thalfeldt, Kurnitski (2019), E3S Web of Conferences 111:01081 (CLIMA 2019), CC BY. `2019_Vosa_Tallinn_IDA-ICE_UFH_calibration_CLIMA_01081.pdf` (wrong author in the file name)
17. Kull et al. (2020), Energies 13:2068. In `INDEX.md` (`i28-outdoor/kull-2020-energies/`)
18. Hajian, Ahmed, Kurnitski (2022), Energy and Buildings 268:112174, CC BY. `2023_Aalto_dynamic_heating_control_apartment_building.pdf`
19. Andersen et al. (2002), hysteresis of a thermostatic valve, IFAC, © IFAC. `2002_Andersen_thermostatic_valve_hysteresis_IFAC_2986.pdf`
20. Kopmann et al. (2016), CLIMA 2016 vol. 9, paper 475. `2016_RWTH_HiL_radiator_thermostatic_valve_CLIMA_paper475.pdf`
21. Karlsson (2010), embedded water-based surface heating, thesis, Chalmers. `2010_Karlsson_Embedded_water_surface_heating_Chalmers_thesis.pdf`
22. Parts et al. (2023), JBPS 16(6):772–796, doi 10.1080/19401493.2023.2201818, CC BY-NC (accepted manuscript). `2023_Parts_et_al_Wax_actuators_empirical_model_JBPS.pdf`
23. DESNZ (2023), *Lab testing – boiler cycling*, HEM-VAL-05. `2023_DESNZ_HEM-VAL-05_Lab_testing_boiler_cycling.pdf`
24. Satyavada, Baldi: (2016) Machines 4(2):10, doi 10.3390/machines4020010; (2018) Energy 142:121–129, doi 10.1016/j.energy.2017.09.124; both CC BY. `TUDelft_d4e60071_hybrid_boiler_model.pdf`, `TUDelft_1f33f56b_condensing_boiler_model.pdf`
25. Bennett, Elwell (2020), effect of boiler oversizing, BSERT 41(6):709–726, doi 10.1177/0143624420927352. `2020_Bennett_Elwell_Effect_of_boiler_oversizing_on_efficiency.pdf`
26. IBPSA Project 1, BOPTEST test houses: https://ibpsa.github.io/project1-boptest/docs-testcases/multizone_residential_hydronic/index.html and https://ibpsa.github.io/project1-boptest/docs-testcases/twozone_apartment_hydronic/index.html. Web pages.
27. Tahersima, Stoustrup, Rasmussen (2011), *Stability Performance Dilemma in Hydronic Radiators with TRV*, IEEE CCA, doi 10.1109/CCA.2011.6044404. `2011_Tahersima_Stability_performance_dilemma_TRV_CCA.pdf`
28. LBL, Modelica Buildings Library, https://simulationresearch.lbl.gov/modelica/releases/latest/help/Buildings_Fluid_HeatExchangers_Radiators.html. Web page.
29. Sourbron et al. (2016), CLIMA 2016 vol. 2, KU Leuven. `KULeuven_434179_RC_model_concrete_core_activation.pdf`
30. Danish Technological Institute (2018), *OPSYS*, main report. `2018_DTI_OPSYS_main_report_72043.pdf`
31. Fraunhofer ISE (2025), *WP-QS im Bestand*, final report. `2025_Fraunhofer_ISE_WP-QS_im_Bestand_Schlussbericht.pdf`
32. Leiria et al. (2024), *From showers to heaters* (energy signature), doi 10.2139/ssrn.4900485, CC BY 4.0. `2024_Leiria_et_al_From_showers_to_heaters_energy_signature.pdf`
33. Danish Technological Institute (2022/23), *OPSYS 2.0*, EUDP report. `2022_DTI_OPSYS2_EUDP_rapport.pdf`
34. Kummert, André, Argiriou (2005), *Performance comparison of heating control strategies combining simulation and experimental results*, IBPSA Building Simulation 2005, Montréal, pp. 563–570, https://strathprints.strath.ac.uk/6580/. No licence noted. `2006_Kummert_strathprints006580.pdf` (year in the file name wrong)
35. Partnership for Advanced Residential Retrofit (2014), *Field Test of Boiler Primary Loop Temperature Controller*, U.S. DOE Building America, https://www.osti.gov/biblio/1220341. No licence noted. `2014_PARR_Field_test_boiler_primary_loop_temperature_controller.pdf`
36. Carlon et al. (2015), *Experimental validation of a thermodynamic boiler model under steady state and dynamic conditions*, Applied Energy 138:505–516. Record page of the University of Bolzano; abstract only.
37. Tahersima, Stoustrup, Rasmussen (2011), *Optimal Power Consumption in a Central Heating System with Geothermal Heat Pump*, 18th IFAC World Congress, Aalborg University's pre-print. `2011_Tahersima_heat_pump_underfloor_radiator_IFAC.pdf`
38. Brand, Dalla Rosa, Svendsen (2014), in-house substations' bypass for bathrooms, Energy 67:256–267. Record at https://econpapers.repec.org/RePEc:eee:energy:v:67:y:2014:i:c:p:256-267; abstract only.
39. Khabbazi, Kircher (2026), *Small HVAC Control Demonstrations in Larger Buildings Often Overestimate Savings*, arXiv 2602.22499, CC BY 4.0. Web page, read through the fetch tool's extract.
