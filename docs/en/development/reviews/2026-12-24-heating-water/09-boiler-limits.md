# 09. The boiler's limits and the fuel

Questions: Q6.5 to Q6.7 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Pages are the PDF's unless "printed" is said. Web pages [22, 24, 42, 44, 45, 46, 48, 51] were read through
WebFetch, which quotes a page by a small model: their words are as it gave them, not seen in print. All
other sources were read in the local file.

## Counts

| | Q6.5 | Q6.6 | Q6.7 | All |
|---|---|---|---|---|
| Findings checked | 33 | 28 | 33 | **94** |
| Confirmed | 27 | 20 | 22 | **69** |
| Corrected | 6 | 6 | 9 | **21** |
| Not supported | 0 | 1 | 0 | **1** |
| Not openable | 0 | 0 | 0 | **0** |
| Second-hand only | 0 | 1 | 2 | **3** |

60 of the 94 are table rows, 34 are claims in the answers, the lists or "For which layouts".

## Q6.5 Least supply temperature

| # | Finding | Source | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|
| 1 | Least heating target 10 to 75 °C, factory 10; anti-cycling 2 to 60 min, factory 20 | [1] | confirmed | pp. 42, 39 | |
| 2 | Least flow limit of circuits 1 to 4, factory 20 °C | [2] | confirmed | pp. 49–50 | Settable 1 to 90 °C, "limited by heat generator-specific parameters". A North American edition |
| 3 | Weather-led regulator, least supply 20 °C, 1 to 127 °C, only in normal heating | [3] | **corrected** | p. 60; code C5 | The numbers fit, but it is no boiler limit: the regulator drives only circuits **with a mixer** ("Regelkreis für 1 Heizkreis mit Mischer"), and C5 bounds the mixed water |
| 4 | Supply 20 to 90 °C; may be joined directly to a floor | [4] | confirmed | pp. 63, 26 | It is the range of the wanted temperature (factory 80), not a named least limit |
| 5 | 30–90 °C on the boiler's controller; frost protection on at 7, off at 15 °C; floor "usually maximum 40 °C" | [5] | confirmed | pp. 61, 8, 33 | It is a **commercial** boiler of 50 to 100 kW ("Worcester Commercial Boiler Series", p. 1), not of a home's size. The 40 °C stands in the warning for manual, service and chimney-sweep running |
| 6 | The same boiler: 30 to 82 °C; 7 and 15 °C | [6] | confirmed | pp. 55, 8 | |
| 7 | Least boiler temperature factory 40 °C, "8 °C up"; the setpoint stays at the limit | [7] | **corrected** | pp. 91, 158 | The installer's setting goes down only to the maker-level limit ("TKmin OEM…TKmax"), which is itself 40 °C from the factory. 8 °C is reached only by changing that second, maker-level parameter. The quotation fits |
| 8 | Ecostream 50 / 54 °C; base temperature 70 gas, 65 oil, 4 K more for the setpoint; condensing: no conditions | [8] | confirmed | pp. 23–24 | |
| 9 | Rapid on/off below 55 °C, 7 kW smallest output, 6.6 kW load at −3 °C, 2 min wait | [9] | confirmed | pp. 6–7, 24 (printed 23) | Winter tests ran at 4.5 °C outside. The "50 °C" test really ran at 48.2 °C supply, 38.4 °C return (p. 9) |
| 10 | "will not fall below this value"; "adjusts this to the higher value" | [10] | confirmed | p. 13 | Set for each heating circuit |
| 11 | A pump circuit may get water warmer than its curve; the pump is switched on and off for it | [11] | confirmed | p. 74 | Named "Overtemperature protection for pump heating circuits" |
| 12 | 4-way mixer for floors and circuits with much water; boiler has no least temperature | [12] | confirmed | pp. 45, 4 | |
| 13 | Floor straight on the boiler only above its base load; else a mixer (screed drying) | [13] | confirmed | p. 17 | |
| 14 | Example: off at 125 °F, on at 90 °F, mean 108 °F instead of 120 | [14] | **corrected** | p. 17 | The two ends are read at different places: off when the **supply** is 125 °F, on again when the **return** is 90 °F |
| 15 | Pump logic 0 to 65 °C, factory 47, non-condensing only; status "Kondens" | [15] | confirmed | pp. 15, 28 | |
| 16 | House exist_06: a low floor setpoint served all but under 5 %; return below 110 °F | [16] | confirmed | p. 34 | "A large fraction of in-floor radiant heat", not "mostly" |
| 17 | Least boiler temperature 20 °C, 20 to 90; burner on below it only with demand; floor direct to 10 kW | [40] | confirmed | pp. 40, 46, 92 | Direct only with oxygen-tight pipes and "depending on the system's pressure loss" |
| 18 | Zone 1: 40 to 82 °C or 20 to 45 °C | [41] | **corrected** | pp. 39, 46 | The low range fits. For the high range the manual contradicts itself: 40–82 °C (parameter 402), "35 à 85 °C" (parameter 420), 35 / 82 °C (technical data, p. 46, which the file itself cites) |
| 19 | Least heating temperature 35 °C high range, 25 °C low range | [42] | confirmed | web p. 44 | |
| 20 | P057: 0 not answered, 1 (factory) held at 30 °C at least, 2 highest set supply; own curve's foot 25 °C, off with OpenTherm | [43] | confirmed | pp. 59 (seen as a picture), 61 | The highest set supply is 90 °C from the factory (P059) |
| 21 | 0–10 V clamped; 0.5 V to start; 80 °F | [44] | confirmed | printed p. 24 | Up to about 3 V the setpoint is held at 80 °F |
| 22 | "does not allow set temp below 20"; 12 °C asked, "will stick at 20C" | [45] | confirmed | posts 49, 48 | The second is in post 48, which quotes another user; the 12 °C was set "on climate card" |
| 23 | Intergas held 40 °C over OpenTherm | [46] | confirmed | post 30 | That the setting was changed comes from post 29 ("If you changed minimum temp override") |
| 24 | No common lowest temperature; makers' settings from 10 to 74 °C | [1–8] | confirmed | as above | See 3 (a mixer's limit) and 5 (a commercial boiler) |
| 25 | The burner lights in much cooler water than the lowest setting | [5, 6] | confirmed | p. 8 | The source says "switches the boiler on"; the conclusion is the agent's and holds |
| 26 | With 7 kW "it burned steadily at 55 °C and more" | [9] | **corrected** | p. 24, Fig. 19 | Not said. The figure shows no 55 °C line; at 60, 70 and 80 °C the burner ran in separate bursts between pauses, at 60 °C with rapid switching in the first hour or two (read off). Right: "rapid on/off was seen below 55 °C" |
| 27 | The smallest output, not a temperature, stops a boiler from holding cool water | [9, 14] | confirmed | p. 24; p. 17 | The authors' reading ("indicating that"), not a test of it |
| 28 | Two makers: the setpoint stays at the least value and is not refused | [7, 10] | confirmed | pp. 91; 13 | |
| 29 | One maker's answer for a direct circuit: pump on and off | [11] | confirmed | p. 74 | |
| 30 | Signs from outside: water stays above, burner cycles, pump stops, status text | [7, 9, 11, 14, 15] | confirmed | as above | Only the cycling was seen in a trial; the rest follows from makers' descriptions |
| 31 | "Asked for less" may mean no heat, the least value or the highest | [43] | confirmed | p. 59 | All three in one maker's document only |
| 32 | No least values found for Baxi, Immergas, ATAG, Ferroli | own search | **corrected** | local files | Contradicted at hand. Immergas Victrix Omnia: "t0 Defines the minimum flow temperature", 20 to 50 °C, factory 25 (`Immergas_Victrix_Omnia_ENG_instructions_1.044008.pdf`, p. 78). Baxi hybrid system CSIi IN: least heating supply setpoint 25 °C (`Baxi_CSIi_IN_ErP_Manuale_766214.pdf`, p. 39). Also Lochinvar Knight: 32 to 190 °F, factory 70 °F (21 °C), "will not be able to program the control with a lower SH set point" (`Lochinvar_KB-SER-08_Knight_service_manual.pdf`, p. 17) |
| 33 | Layouts: direct ones meet the least setting, mixed ones do not; hand-set mixer not told | [1–13] | confirmed | as above | The agent's inference throughout |

## Q6.6 Boilers harmed by a cool return or supply

| # | Finding | Source | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|
| 34 | "Six kinds in one list" | [8] | **corrected** | p. 22, Table 27 | **Five**: Niedertemperatur, NT/Mind-Rücklauf, Ecostream, Brennwert, NT/Sockeltemperatur (the file lists five itself). The rest fits: 10 and 20 K, 8 K, 50 and 75 °C, pumps at 40 / 45 / 50 °C, series on p. 59 |
| 35 | 130 °F at the inlet if the maker gives none; the 105 / 90 °F example | [18] | confirmed | pp. 40, 66–67 | "even after hours of sustained operation" |
| 36 | Lower limit of the curve must prevent condensing; dew points 130 / 125 / 115 °F | [14] | confirmed | p. 22 | |
| 37 | Partial reset, 140 °F least supply | [25] | confirmed | p. 21 | The page also names the price: the warmer water needs a pump or valve to stop overheating at low load |
| 38 | Large boilers: cool return, corrosion, blocked tubes, cold start too | [19] | confirmed | p. 2 | |
| 39 | EU definition of the low-temperature boiler, tests at 50 / 40 / 30 °C | [20] | **corrected** | Art. 2, Art. 5 | The quotation is cut without a mark: it goes on "**, including condensing boilers using liquid fuel**". So under this law an *oil condensing* boiler is a "low-temperature" one. Tests and "standard boiler" fit; the 1992 definitions are indeed repealed (813/2013, Art. 9) |
| 40 | Low temperature = 30 / 37 / 50 °C return; yes/no rows; manual and website; B1 marked | [24] | confirmed | Annex II, Table 1, point 5 | "In force" today was not checked: the page is the text as adopted |
| 41 | Return about 30 °C oil, 40 °C gas; 2.5 million boilers, rate zero; acid dew point 110–120 °C | [21] | confirmed | printed pp. 58, 62, 63 | The return values are those of one maker's series ("Paromat") |
| 42 | Oil: boiler ≥ 38, return ≥ 30; gas: ≥ 50, ≥ 40 °C | [22] | confirmed | web p. 9 | Values clear, their place in the table jumbled here too |
| 43 | Least flow, return, boiler temperature: none | [12] | confirmed | p. 4 | |
| 44 | Oil condensing: the same three none | [17] | confirmed | pp. 6, 15, 21 | |
| 45 | Wood boiler: least return 65 °C | [26] | confirmed | p. 11 | |
| 46 | Start-up relief, the same by the return's temperature | [7] | confirmed | pp. 167–168, 174–175, 203 | |
| 47 | Anti-condensation raises the least burner output; a non-condensing boiler is skipped | [27] | confirmed | pp. 43, 58 | |
| 48 | How to tell a condensing boiler | [23] | confirmed | p. 18 | One sign is left out: a flue-gas heat exchanger added behind a low-temperature boiler |
| 49 | Two boilers lost to cool inlet water | [47] | confirmed | pp. 1–2 | The 2 min on, 2 min off is "as stated by the on-site personnel" |
| 50 | "non-condensing boiler, 93 °F return … a vent corroded through after only one year" | [48] | **corrected** | web page | The photo's vent and the 93 °F are not one case: 93 °F belongs to a drawn example further on; of the vent's boiler no water temperature is told. The words are "Figure 1 shows the results after only one year of operation" |
| 51 | Coated steel tube 500 h in condensate, coating damaged | [49] | confirmed | pp. 22–23 | pH 2.94 and 3.07; laid in collected condensate, not in the furnace |
| 52 | 304 steel heat exchangers of furnaces failed after a few years, from chlorides | [50] | **second-hand** | printed p. 30 | Through a history of others' research; it says so faithfully |
| 53 | Bare copper lost 80 to 118 g; efficiency −2.4 to −6 % | [51] | confirmed | Table 10, abstract | The efficiency range covers the lead-coated ones too, which lost **more** (121 and 220 g) |
| 54 | Condensing boilers are not harmed | [8, 17] | confirmed | as above | |
| 55 | Older boilers: corrosion of boiler, connection, chimney; blocked passages | [18, 19] | confirmed | pp. 66; 2 | |
| 56 | "the American ones give one rule for every non-condensing boiler" | [18, 14, 25] | **corrected** | [18] p. 40 | "That value varies with the design of the boiler and the type of fuel … manufacturers should be consulted"; 130 °F only in the maker's absence. The difference is that they do not name a low-temperature kind |
| 57 | The least value is higher for gas than for oil | [8, 21, 22] | confirmed | as above | |
| 58 | "although oil's acid is the more aggressive" | none given | **not supported** | [21] printed p. 62 | No source is cited. [21] says rather the reverse of the acid itself: the droplets are "not to be classed as problematic" and concentrated sulphuric acid takes little off iron. The cause of the higher value is the gas's higher water dew point ([14]: 130 against 115 °F) |
| 59 | Protection must measure the inlet *and* be able to cut the load off; bypass pump alone "flawed" | [18] | confirmed | pp. 40, 67 | |
| 60 | A maker's expert: damage "unknown for years" in low-temperature boilers | [21] | **corrected** | printed pp. 58, 62–63 | Conditions left out: it is so *because of* "constructive and control measures" (the boiler holds back circuits while its return is cold). And the same page tells of "considerable corrosion" in **gas** boilers in the late 1980s from chlorinated propellants in the air |
| 61 | Layout 9: "a separator or buffer alone does not protect" | [18] | **corrected** | p. 67 | Told for a storage tank with a bypass pump only; nothing is said of a hydraulic separator. For it, this is the agent's inference |

## Q6.7 What the fuel use gains

| # | Finding | Source | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|---|
| 62 | 97.8 % at 100 °F, about 90 % at 140 °F; 98 to 88 % at 22.5 % on; return matters more than on-time | [28] | confirmed | pp. 21–23, 39 | Table 4 is legible: 95.8 % at 4.9 %, 99.0 % at 22.5 %, 97.8 % at 42 % on-time, all at about 100 °F. Uncertainty ±2.4 to 2.7 % |
| 63 | About 95 % at 35 °C, 87 % at 55 °C; at 4–5 kWh 83 against 86 %, "where it cycled, the cool return was no better" | [31] | **corrected** | pp. 12–13, Annex A | No need to read off: the raw figures are printed. At 30 % least output: 82.8 % (5.05 kWh, 35 °C) against 86.3 % (5.26 kWh, 55 °C), **one pair of points**. At smaller loads it is mixed: 75.7 % (0.79 kWh, 35 °C) against 71.4 % (0.74 kWh, 55 °C), where the cool return is better. At 10 % least output: 95.3 to 95.6 % down to 4.2 kWh |
| 64 | Efficiency 83 / 84 / 88 / 89 / 89 %; spring 87 and 90 %, gas −13 % | [9] | confirmed | pp. 2, 20–25 | |
| 65 | Mean 89.9 %; best 95.1 %; re-setting about 2 % | [16] | confirmed | pp. 33–37, 46 | Space heating only |
| 66 | Emitters, bypass valve, 86.2 %, 13 points under the makers' figure | [30] | confirmed | pp. 39, 49, 55 | |
| 67 | About 3 % better where all condensed over 96 % of the year | [37] | **corrected** | slide "Results of changes" (22) | "**Estimated** savings", not measured. The 96, 60–69 and 15–20 % are shares of heating *time* spent condensing; the 15–20 is not a loss of efficiency |
| 68 | Condensing begins at about 115 °F; share of the season gas 96, propane 90, oil 80 % | [38] | **corrected** | pp. 14–15, 28–29 | 115 °F is measured (one oil boiler). The shares are **calculated**, for one house's curve, 20 % excess air and Long Island weather, and by heating load, not by time. For gas it takes 127.8 °F |
| 69 | Table D1 | [29] | confirmed | p. 60 | Printed page is 59, not 58. "Do not apply to non-condensing" is on p. 59 |
| 70 | 97.3 and 88.3 % | [32] | confirmed | p. 23 | "The **theoretical maximum** gross efficiency" |
| 71 | Condensing starts by fuel at 55 / 48 / 45 °C | [34] | confirmed | p. 12 | |
| 72 | 57 °C gas, 48 °C oil | [35] | confirmed | pp. 29, 36 (printed 27, 34) | |
| 73 | 10 sites, 1.54 %; excess air; low load | [36] | confirmed | pp. 10, 17–19, 50 | |
| 74 | Non-condensing: 4 to 16 % less, rooms 1 to 4 °F cooler | [33] | **second-hand** | p. 18 | Hewett and Peterson 1984 through [33]; the temperatures were measured in hallways |
| 75 | Two regimes split at the dew point | [39] | confirmed | pp. 7–8 | |
| 76 | 44 sites, 82 % cool enough, 42 / 37 / 51 °C, adjusted efficiency | [52] | **second-hand** | pp. 26–30 | The gas laboratory's measurements through the evaluator, as the file says. Of the 17 radiator sites 12 are homes; the evaluator calls 1 or 2 sites per kind "too few" to use |
| 77 | 880 boilers, thirds, −23, −18, −3, +10 %, mixed about as radiators | [53] | confirmed | pp. 2–7 | The thirds are on p. 7 |
| 78 | Turin: 27 and 29 %; 22 and 26.5 % to the boiler by assumption | [54] | confirmed | pp. 37, 51 | |
| 79 | "Laboratory: 90 % at 60 °C, 97.8 % at 37.8 °C, the bend near 52 °C" | [28] | **corrected** | pp. 21, 33 | The bend is not in the figures quoted. They were fitted with a **straight line**; the bend was drawn by the authors into the *other* method's points ("'estimated' in order to give an inflection point at 125 °F") |
| 80 | "Houses: 97.5 % in the bin of 80 to 90 °F"; about 85 % at 130 to 150 °F | [16] | **corrected** | pp. 36–37 | **One** house (exist_7, "a typical site"). The 85 % fits the figure |
| 81 | UK: +2.9 / +5.5 / +7.5 points | [29] | confirmed | p. 60 | |
| 82 | Test house: gas −7 / −12 / −19 %, room 0.4 to 1.2 K cooler | [9] | confirmed | p. 2 | See "left out" on what the 19 % is made of |
| 83 | 92.6 / 87.2 / 86.3 % by emitter, too few to be sure | [30] | confirmed | p. 55 | |
| 84 | (1) It gains nothing when the boiler goes on and off | [9, 31] | **corrected** | as 62, 63 | Stated too firmly. [9] only supposes it ("thought to be the reason", "could explain"; ±2.5 points). [31] is mixed (63). **[28], the file's own source, measured the contrary:** cycling at 14.7 to 42 % on-time kept the whole gain of the cool return, and even 4.9 % lost only 2 to 3 points of it |
| 85 | (2) Non-condensing: "typically 1 % or below" against about 9 points | [32, 29] | confirmed | pp. 23; 59 | |
| 86 | (3) Above the dew point: the temperatures by fuel | [34, 35] | confirmed | as above | |
| 87 | (4) When the return is cool already: about 2 % [16], 1.5 % [36] | [16, 36] | **corrected** | [36] pp. 9, 40–41; [16] p. 46 | True of [16] only. In [36] the return was **not** cool: "most sites have a majority of their load occurring when the boilers are not condensing at all". Its 1.5 % is calculated, small because the heaters there needed warm water |
| 88 | (5) Bypass valve: 85.0 against 89.0 % | [30] | confirmed | p. 49 | |
| 89 | Excess air lowers the dew point | [36] | confirmed | pp. 18–19 | |
| 90 | "An oversized boiler did not condense less, only started more often" | [53] | **corrected** | p. 6 | First half fits ("rather better"). The starts were not measured: "a high number of burner starts" is the authors' remark |
| 91 | Layouts 3 to 7: supply above the floor's costs little while the return is cool; "no source measured this" | none | **corrected** | [37] slide 13 | Partly measured in the file's own source: Butcher's laboratory points at 125, 145 and 165 °F supply lie along about one line against the return (steady burning; the ranges of return hardly overlap). Not measured with a mixer |
| 92 | Layout 8: on/off boiler nearly the same gain, 2.7 / 5.2 / 7.0 | [29] | confirmed | p. 60 | Calculated, and for a *condensing* on/off boiler only |
| 93 | A separator can warm the return, no number | [30] | confirmed | pp. 66, 69 | |
| 94 | [30] and [53] differ on the bypass valve | [30, 53] | confirmed | pp. 49; 4 | Not the same measure: efficiency over a year against condensate over a day |

## "How sure", per question

| Question | The file's word | This check's | Why |
|---|---|---|---|
| Q6.5, makers' own least settings | fair | **good** | Ten or more makers' documents read here agree that it is a setting; Immergas, Baxi and Lochinvar add to it (32) |
| Q6.5, the smallest output is the limit | fair | **weak to fair** | One house at one outdoor temperature and the authors' own reading of it; the rest are an example and makers' statements |
| Q6.5, seen from outside | weak | weak | |
| Q6.5, setpoints over a data link | good for one maker, weak for others | the same | |
| Q6.6, condensing may run cool, older may not for long | strong | **good** | Makers and guides agree, but no trial of a boiler exists and the proof is one incident. The law does not say it: it only defines the kinds, and allows a low-temperature boiler to condense |
| Q6.6, the numbers | fair | fair | Each number is one maker's, for its own series |
| Q6.7, the return decides, 8 to 10 points | strong | strong | Three laboratories or houses: 7.8 points over 60 to 38 °C [28], about 8 over 55 to 35 °C [31], about 12 in one house [16]; theory 9 [32] |
| Q6.7, cycling eats the gain | fair | **weak** | The sources disagree: [28] and [31] at a low least output show the gain kept while [9] and one pair of points in [31] do not (84) |
| Q6.7, a house with radiators and a floor | weak | weak | [30] and [53] agree in direction |

## What the answers leave out that their own sources say

- **Q6.5:** the "bosch / buderus 30 °C" is a 50 to 100 kW commercial boiler. A home boiler's document read here
  goes to 20 °C (Remeha, Wolf) or 10 °C (Vaillant).
- **Q6.6:** the return protection of the older regulator [7] is **off from the factory**: least return 8 °C, which
  switches the function off (pp. 175, 203). That a regulator has the function does not mean it protects.
- **Q6.6:** [47] puts the flue gas's dew point at a return of about 135 °F (57 °C), above the "usually sufficient" 130 °F.
- **Q6.6:** [51] found corrosion *slower* at a higher heat input: a small flame is the worse case (single samples).
- **Q6.7, what the 19 % is made of [9], Table 11 (this check's calculation):** the boiler gave 38.2 kWh at 70 °C,
  35.9 at 55 °C (−6 %) and 32.8 at 50 °C (−14 %). So about half of the saving at 55 °C and nearly three quarters of it at 50 °C
  is **less heat given to the house**, not a better boiler. The report's own text says the opposite
  ("primarily attributed to … boiler efficiency"). The file names the cooler room but not this.
- **Q6.7, setback [9]:** 55 °C *with* a 17 °C setback used 14 % more gas than 55 °C without, 1 % more than 70 °C.
- **Q6.7, comfort [9]:** heating up in the morning took 30 min at 70 °C, 56 min at 55 °C; at 50 °C it was not reached.
- **Q6.7, hot water [16]:** 62.6 to 76.1 % while heating water, against 86 to 95 % for the rooms.

## Sources

1. Vaillant, *ecoTEC plus VU … /6-5 OVZ, installation and maintenance*, 0020238195_08, 2021. `2021_Vaillant_ecoTEC_plus_VU_6-6-5_OVZ_installation_maintenance_0020238195_08.pdf`
2. Viessmann, *Vitodens 200-W B2HE service manual*, 6167813, 2021. `2021_Viessmann_Vitodens_200-W_B2HE_service_manual_6167813.pdf`
3. Viessmann, *Vitotronic 200-H service instructions*, 2019. `i28-outdoor/viessmann-vitotronic200h/`
4. Remeha, *Calenta 25L installation and service* (Dutch), 119288, 2010. `2010_Remeha_Calenta_25L_Installatie_Servicehandleiding_119288.pdf`
5. Worcester Bosch, *installation and servicing*, 6720813171. `Worcester_Bosch_6720813171_installation_servicing.pdf`
6. Buderus, *GB162-80/100*, 7746800103, 2012. `Buderus_GB162_80_installation.pdf`
7. Siemens Building Technologies, *RVA63.242 basic documentation* (German), CE1P2373D, 2000. `i28-outdoor/siemens-rva63/`
8. Buderus, *Logamatic 4321/4322 service instructions* (German), 6720803705, 2012. `2012_Buderus_Logamatic_4321-4322_Serviceanleitung_6720803705.pdf`
9. Farmer, Henshaw, Roberts, Fitton, Swan, *Salford Energy House Boiler Flow Temperature Testing, Initial Report*, University of Salford for Nesta, Oct 2022, https://www.nesta.org.uk/documents/2664/UoS_Nesta_Energy_House_Initial_Report_-_FINAL_2022-10-08.pdf. `2022_Salford_Nesta_Energy_House_flow_temperature.pdf`
10. Vaillant, *VRC 700/4 installation*. `i28-valve/vaillant/`
11. Siemens, *Albatros2 RVS46 user manual*, CE1U2353en, 2014. `i28-outdoor/siemens-rvs46/`
12. Viessmann, *Vitola 200 planning guide* (German), 5811 424, 5/2015, https://community.viessmann.de/viessmann/attachments/viessmann/customers-oil/20277/2/vitola_200_typ_vb2a.pdf. `Viessmann_Vitola_200_VB2A_Planungsanleitung.pdf`
13. Buderus, *Logamatic EMS plus planning guide* (German), 6720822108, 2022. `i28-outdoor/buderus-ems-plus/`
14. Arena, *Measure Guideline: Condensing boilers, control strategies*, NREL/DOE Building America, 2013. `2013_Arena_NREL_Measure_Guideline_Condensing_boilers_control_strategies.pdf`
15. Buderus, *Logamatic RC310 installation* (German). `i28-outdoor/buderus-rc310/`
16. Olson, Schoenbauer, *Quality Installation and Retrocommissioning of High-Efficiency Condensing Boilers*, Center for Energy and Environment, 2018. `2018_Olson_Schoenbauer_CEE_Condensing_boilers_QI_retrocommissioning.pdf`
17. Viessmann, *Vitorondens 200-T and Vitoladens planning guide* (German), 5811441, dealer's copy https://www.heizungsdiscount24.de/pdf/Viessmann-Vitorondens-200-T-Oel-Brennwertkessel-Planungsanleitung.pdf. `Viessmann_Vitorondens_200-T_Planungsanleitung.pdf`
18. Caleffi, *idronics 19, Proven hydronic distribution systems*, 2016. `Caleffi_idronics_19_Proven_hydronic_distribution_systems.pdf`
19. Franz, Tuffner, *Vermeidbare Belastungen an Heißwasserkesselanlagen*, Bosch Industriekessel, 2021 (file date), https://www.bosch-industrial.com/de/media/country_pool/knowledge/technical_reports/fachbericht-belastungen-heisswasser.pdf. `Bosch_Industriekessel_Fachbericht_Belastungen_Heisswasser.pdf`
20. Council Directive 92/42/EEC, 21 May 1992, https://www.legislation.gov.uk/eudr/1992/42/pdfs/eudr_19920042_adopted_en.pdf. `1992_Directive_92-42-EEC_boiler_efficiency.pdf`
21. Burger, *Wie zuverlässig sind Öl-NT-Heizkessel? Teil 2*, sbz 18/2000, 58–63, https://www.sbz-online.de/sites/default/files/ulmer/de-sbz/document/file_148612.pdf (the author sat on the maker's management). `SBZ_file_148612_Kessel_Ruecklauftemperatur.pdf`
22. Wolf, *MKS/MUS steel boiler, technical manual*, p. 9, https://www.manualslib.com/manual/854729/Wolf-Mus-85.html?page=9 (web page, no local file)
23. VdZ, *Leitfaden Heizungs-Check nach DIN EN 15378*, 2010. `2010_VdZ_Leitfaden_Heizungs-Check_DIN_EN_15378.pdf`
24. Commission Regulation (EU) 813/2013, Annexes I and II, https://legislation.gov.uk/eur/2013/813/annexes/adopted (web page, no local file)
25. Caleffi, *idronics 14, Controlling hydronic systems*, 2014. `2014_Caleffi_idronics_14_Controlling_hydronic_systems.pdf`
26. Viessmann, *Vitoligno 150-S planning guide* (German), 5784189, 3/2024, https://documents.unidomo.de/de/viessmann/5784189VPA00009_1.pdf. `Viessmann_5784189_Planungsanleitung.pdf`
27. Weil-McLain, *NURO boiler controller, advanced manual*, SVF-725-3000, 2023. `2023_Weil-McLain_NURO_boiler_controller_advanced_manual_SVF-725-3000.pdf`
28. Kelly, Kuklewicz, *A Laboratory Study of a Gas-Fired Condensing Boiler*, NBSIR 80-2094, National Bureau of Standards, 1980, https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir80-2094.pdf. `1980_NBSIR_80-2094_condensing_boiler_test.pdf`
29. BRE, *SAP 10.2*, 11-04-2023. `2023_BRE_SAP_10.2_11-04-2023.pdf`
30. Wolff, Teuber, Budde, Jagnow, *Felduntersuchung … Gas-Brennwertkesseln*, DBU AZ 14133, 2004. `2004_Wolff_Teuber_Budde_Jagnow_DBU_AZ14133_Felduntersuchung_Gas-Brennwertkessel.pdf`
31. DESNZ (BRE, Kiwa), *Lab testing, boiler cycling*, HEM-VAL-05, 2023, OGL v3.0. `2023_DESNZ_HEM-VAL-05_Lab_testing_boiler_cycling.pdf`
32. BRE, *SAP heating efficiency calculation for condensing boilers*, S10TP-12 issue 1.2, 2023, https://bregroup.com/documents/d/bre-group/s10tp-12-seasonal-efficiency-of-condensing-boilers-v1-2. `BRE_S10TP-12_Seasonal_efficiency_condensing_boilers.pdf`
33. Sklarsky, Roth, Kromer, Donnelly, Goswami, *Optimizing Hydronic Heating for Comfort and Performance in Multifamily Housing*, New Ecology for DOE Building America, Sept 2024, OSTI 2499544. `2025_NREL_Optimizing_hydronic_heating_multifamily_OSTI2499544.pdf` (fetched by another agent; the file name's year and body are not the report's)
34. BRE, *Evidence gathering: compensation and TPI heating controls*, 2017. `2017_BRE_Compensation_and_TPI_heating_controls_evidence.pdf`
35. *Leitfaden Einfachmonitoring Einfamilienhäuser*, Energiewendebauen research, 2020. `2020_EWB_Leitfaden_Einfachmonitoring_Einfamilienhaeuser.pdf`
36. Landry, Sui, Quinnell, Lutz, *Commercial Condensing Boiler Optimization*, Center for Energy and Environment, 2016. `2016_Landry_et_al_CEE_Commercial_condensing_boiler_optimization.pdf`
37. Arena, *In-field performance of condensing boilers*, slides, 2012. `2012_Arena_SWA_In-field_performance_condensing_boilers_slides.pdf`
38. Butcher, *Hydronic baseboard … condensing boiler*, Brookhaven National Laboratory, 2004. `2004_Butcher_BNL_Condensing_boilers_baseboard_outdoor_reset.pdf`
39. Satyavada, Baldi, *A novel modelling approach for condensing boilers based on hybrid dynamical systems*, Machines 4(2) 10, 2016, doi:10.3390/machines4020010. `TUDelft_d4e60071_hybrid_boiler_model.pdf` (fetched by another agent)

New in the second round:

40. Wolf, *CGB-2-14/20/24, instructions for the installer* (German), 3063421, https://www.immotecshop24.de/mediafiles/anleitung_prospekte/wolf/cgb-2-14-2k-20-24-be.pdf (dealer's copy). `Wolf_CGB-2-14_20_24_Betriebsanleitung_Fachkraft_3063421.pdf`
41. Ariston, *Genus One +, installer's manual* (French), 12/2022. `Ariston_Genus_One_Plus_notice.pdf`
42. Ariston, *41-116-36 manual*, https://auto.manualsonline.com/manuals/mfg/ariston/4111636.html?p=44 (web page, no local file)
43. Intergas, *Xtreme 24/30/36, installation instructions* (Dutch), 84004408, 2022. `2022_Intergas_Xtreme_installatievoorschrift.pdf` (fetched by another agent; the same file is there twice)
44. Patterson-Kelley, *MACH-05 manual*, https://auto.manualsonline.com/manuals/mfg/pattersonkelley/mach05.html?p=28 (web page, no local file)
45. Home Assistant community, *DIY OpenTherm Thermostat?*, https://community.home-assistant.io/t/diy-opentherm-thermostat/85853/49 (forum)
46. The same thread, post 30, https://community.home-assistant.io/t/diy-opentherm-thermostat/85853/26 (forum)
47. Technical Safety BC, *Incident Summary II-1525788-2023 (33751)*, 2023, https://files.technicalsafetybc.ca/v3/assets/bltdec2ded849740f4d/blt7ab5f6d15725a4a0/651f08ad964d9bef5fc326d7/II-1525788-2023-(33751).pdf. `2023_TechnicalSafetyBC_II-1525788_boiler_condensate_corrosion.pdf`
48. Siegenthaler, *Protecting boilers against flue gas condensation*, ACHR News, 14 Aug 2017, https://www.achrnews.com/articles/135513-protecting-boilers-against-flue-gas-condensation (web page)
49. Gao et al., *Clean Condensing Gas Furnace*, ORNL/SPR-2022/2430, March 2022, https://info.ornl.gov/sites/publications/Files/Pub175937.pdf. `ORNL_Pub175937.pdf`
50. Brodrick, Moore, *Conquering Corrosion*, ASHRAE Journal, April 2000, 29–33. `Brodrick_ASHRAE_Conquering_corrosion_gas_furnaces.pdf`
51. Huang, Sun, Kang, *Fireside Corrosion on Heat Exchanger Surfaces …*, Energies 12(13) 2583, 2019, https://mdpi.com/1996-1073/12/13/2583/html (web page)
52. Econoler for Gaz Métro, *Évaluation du programme PE111, Chaudières efficaces*, final report, 14 Dec 2017, https://www.regie-energie.qc.ca/storage/app/media/Suivis/Suivi_PGEE_Energir/Energir_EvaluationPE111_14dec2017.pdf. `2017_Energir_evaluation_PE111_chaudiere_condensation.pdf` (the measurements: CTGN report 701415, 3 Feb 2017, not seen)
53. Verbraucherzentrale Bundesverband, *Aktion Brennwertcheck*, short report, June 2011, https://www.vzbv.de/sites/default/files/downloads/Brennwertcheck_Studie_Kurzfassung_2011.pdf. `2011_vzbv_Brennwertcheck_Kurzfassung.pdf`
54. La Grassa, *Utilizzo di sistemi smart nel processo di contabilizzazione del calore*, master's thesis, Politecnico di Torino, 2019/2020, https://webthesis.biblio.polito.it/14591/1/tesi.pdf. `2020_PoliTo_tesi_14591_monitoraggio_condomini.pdf`

Licences: none stated, or all rights reserved, unless written above; [20, 24] are published law; [28] is a
U.S. government work.
