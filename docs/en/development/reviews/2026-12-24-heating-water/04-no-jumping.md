# 04. Protection from constant jumping

Questions: Q3.1 to Q3.6 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Every finding was compared with its own source: the local PDFs by text (`pdftotext`), figures and the
scanned patent [32] by eye, web pages [10], [29], [37], [38], [44] and the RVL470 manual through the
page reader. "pdf p." is the page of the file, "printed p." the number on the page.

## Counts

- Findings checked: 107
- Confirmed: 85 (some with a condition added in the last column)
- Corrected: 18
- Not supported: 1 (No. 64)
- Not openable: 0
- Second-hand only: 3 (Nos. 54, 55, 83)

One row is one finding; where an answer only repeats a table row, it is checked in that row and not
counted twice. What the file says it did *not* find is no finding and was not checked.

## The findings

| No. | Question | Finding in a few words | Source | Status | Where I read it | What the source says, or what is missing |
|---|---|---|---|---|---|---|
| 1 | Read first | On four spring days the setpoint went up once and down once a day while requests flickered | [31] | confirmed | Fig. 3b, pdf p. 12 (by eye); pdf p. 11 | Left out: it stood at its two limits (90 and 130 °F) most of the time, and the rise came with the morning end of the night setback |
| 2 | Read first | That building feeds floors, radiators, air coils and heat pumps | [30], [31] | confirmed | [30] pdf p. 20, Fig. 4 | "One office building": [31] calls it mixed-use (offices, auditorium, gallery) |
| 3 | Read first | Request above 95 %, ended below 85 %; two ignored; small step every 5 min | [30], [31] | confirmed | [31] pdf pp. 10–11; [30] printed pp. 15–16, 19 | |
| 4 | Read first | Second building: only an average day published | [30] | confirmed | Fig. 26, printed p. 52 | |
| 5 | Read first | Swings of the neediest room make all loops unstable; "only in very damped form" | [33] | confirmed | HLH p. 20 | |
| 6 | Read first | Flats: "the rooms' spread fell from 0.32 to 0.20 °C", no energy saved | [34] | corrected | printed pp. 35–36, 53 | It is the standard deviation *over time* of each group's daily mean (mean of ten groups), not a spread between rooms. Rooms got warmer (21.46 to 21.73 °C), the outdoor spread was smaller too (3.7 to 3.3), and the 3 groups at gain 1 improved as much ("något förbryllande"). No saving against control group 1, a "marginell" one against group 2 |
| 7 | Read first | Only [6], [5], [9], [35] say how a value was found; "[9] (weeks of tuning on site)" | [9] | corrected | pdf p. 11 | The tuning described is of the rogue-zone rule's threshold (70 to 67 °F); of the reset's own values only "some degree of parameter tuning" |
| 8 | Q3.1 answer | Changed at fixed intervals by small steps, "between two thresholds it is not changed at all [1, 5, 6, 9]" | [1], [5], [6], [9] | corrected | [2] printed p. 6; [1] printed p. 15 | Right for [5], [6], [9]. Not for [1]: Guideline 36 trims or responds at each step; the setpoint "is not expected to remain static except at its minimum and maximum values", and its up step grows with the requests |
| 9 | Q3.1 answer | Water "shall act slower than the valves", steps "long enough to ensure a stable control behaviour" | [5] | confirmed | p. 1766 | A second reason is given there: heat generators run on and off, which makes rooms and valves oscillate |
| 10 | Q3.1 answer | "typically does generate low-frequency cyclic hunting" | [2] | confirmed | printed p. 2 | |
| 11 | Q3.1 answer | Cost term "prevents abrupt changes" | [7] | confirmed | pdf p. 6 | |
| 12 | Q3.1 answer | Baumgarth: signal delayed or averaged | [33] | confirmed | HLH p. 20 | |
| 13 | Q3.1 answer | Danfoss: pause after each change; "only when a lasting change appears" | [32] | confirmed | cols. 1–3 (by eye) | |
| 14 | Q3.1 table | Baumgarth 1992 | [33] | confirmed | HLH pp. 20–21 | Left out: it needs a steady electronic valve signal, "kein Thermostatventil", and is drawn for a circuit behind a motor mixing valve |
| 15 | Q3.1 table | CalNEXT: 39 against 49 °C, −9.4 % gas measured, −7.5 % normal year; a "room's own valve loop" tuned anew | [30] | corrected | printed pp. 33–34, 61–63; pdf pp. 73–74, 79–80 | Numbers right (the sub-hourly meter gave 15 %). The loop was no room's: it was the *reheat coils of the cleanrooms' air handlers* at Site 1, retuned to cure unstable humidity |
| 16 | Q3.1 table | Duarte Roa: winter and spring | [31] | confirmed | pdf pp. 11–12, Fig. 3 (by eye) | |
| 17 | Q3.1 table | Danfoss patent | [32] | confirmed | cols. 1–4 (by eye) | Left out: no dead zone and no upper bound; in its Fig. 2 the setpoint moves at nearly every step |
| 18 | Q3.1 table | Dahlblom, Jensen: curve plus gain × mean room error, bounded, no integral | [34] | confirmed | printed p. 9 | |
| 19 | Q3.1 table | Guideline 36, Add. y | [1] | confirmed | §5.21.4.1, printed p. 15 | |
| 20 | Q3.1 table | Guideline 36, Add. t | [2] | confirmed | printed pp. 1–6 | |
| 21 | Q3.1 table | Huchtemann 2013 | [5] | confirmed | pp. 1765–1768 | |
| 22 | Q3.1 table | Heeb: "University building", four states | [6] | corrected | printed pp. 15, 25–28 | The building is a "Kultur- und Veranstaltungszentrum" on a local heat network; one radiator circuit with 25 rooms. The four states are right |
| 23 | Q3.1 table | Tahersima IFAC, one water for floor and radiators | [7] | confirmed | §4.2, pdf pp. 5–6 | |
| 24 | Q3.1 table | "measured in 3 hospitals … 146 zones"; still from 3:00 to 8:30 | [9] | corrected | pdf pp. 6–7, 10 | The 146 zones and the day shown are *one* hospital's air system, cooling season; three sites in all |
| 25 | Q3.1 table | Seidl: "cycles of hours", "oscillate" | [10] | confirmed | web page, page reader | The reader found nothing on a hot-water reset of its own |
| 26 | Q3.1 layouts | Floors on a loop of their own | [30] | confirmed | pdf p. 20, Fig. 4 | |
| 27 | Q3.2 answer | Three intervals compared, little difference; moves not counted | [5] | confirmed | pp. 1766–1768 | |
| 28 | Q3.2 answer | Values "shall be tuned to provide stable control" | [2] | confirmed | printed p. 3 | |
| 29 | Q3.2 answer | Slowest valve drive, 10 min | [8] | confirmed | App. E, pdf p. 8 | Also "minimum safe time between heat pump switches" |
| 30 | Q3.2 table | Trim and respond as run | [30] | confirmed | Table 1, printed p. 19 | 90–130 °F is Site 2; Site 1 had 120–190 °F |
| 31 | Q3.2 table | Pause after a change, −1 / +0.5 °C per room, 5 min | [32] | confirmed | cols. 4–5 (by eye) | |
| 32 | Q3.2 table | Threshold 60 to 80 % open time, floors | [32] | confirmed | col. 2 (by eye) | |
| 33 | Q3.2 table | Target opening 80 to 90 % | [33] | confirmed | HLH pp. 20–21 | It may have to be much lower with a poor valve characteristic |
| 34 | Q3.2 table | Code example 98 / 94 %; "The designer sets the values" | [44] | corrected | web page, page reader | 98 and 94 % are right as an example. What the designer determines is "the chilled and hot water temperature setpoint values", not the valve thresholds |
| 35 | Q3.2 table | Bound ±5 °C, gain 10, 40 at first in 6 groups | [34] | confirmed | printed pp. 9–11, 55–56, 93 | Left out: gain was 1 in 3 of the 10 groups; the bound was often reached when tenants complained of cold (printed p. 55) |
| 36 | Q3.2 table | Room target down by 0.1 °C, some weeks apart; 0.5 °C too coarse | [34] | confirmed | printed p. 56 | It is the authors' advice for later, not a thing they tried |
| 37 | Q3.2 table | 0 to 10 °C, factory 5 | [39] | confirmed | printed pp. 138–139; factory value pdf pp. 231, 238 | Only with control by the room thermostat |
| 38 | Q3.2 table | Bosch/Worcester 3 K per K, 0 to 10 | [37] | confirmed | web page, page reader | |
| 39 | Q3.2 table | NIBE Dutch example 2 | [41] | confirmed | the one page | NIBE F470: factory 2.0, range 0 to 6 ([40] p. 21) |
| 40 | Q3.2 table | Siemens about 60 % and 20 % | [38] | confirmed | web page, page reader | |
| 41 | Q3.2 table | Vaillant: room error added once more, off at the factory | [42] | confirmed | p. 17 | |
| 42 | Q3.2 table | Wait 24 h; one notch; inertia 2 to 3 days | [37], [45] | confirmed | [37] page reader; [45] p. 8 | |
| 43 | Q3.2 table | Slowed outdoor temperature; "Not for floor heating, say the authors" | [35] | corrected | printed pp. 21, 43–44 | Numbers right. One author, who says "troligen" (probably). The model has no sun, people, wind or airing, and even unfiltered the spread is below 0.1 °C |
| 44 | Q3.2 table | Floor valves' period 1 h or more | [36] | confirmed | printed pp. 44–45 | |
| 45 | Q3.2 table | Trim and respond, hot water: −2, +3, at most +7 °F | [1] | confirmed | printed p. 15 | |
| 46 | Q3.2 table | Unlike steps, so that the setpoint cannot stall | [4] | confirmed | foreword | |
| 47 | Q3.2 table | 95 / 85 %, 1 request; 2 or 3 by the air temperature | [3] | confirmed | §5.6.8.3 | The air is that *after* the coil, not the room's |
| 48 | Q3.2 table | Plant request above 95 % until below 10 % | [3] | confirmed | §5.6.8.4 | |
| 49 | Q3.2 table | Ignored requests 2; 0 for critical zones | [1], [2] | confirmed | [1] printed p. 15; [2] printed p. 4 | |
| 50 | Q3.2 table | Band 6 to 8 requests of 146; "tuned on site" | [9] | corrected | pdf pp. 6–7, 11 | Values right. "Some degree of parameter tuning" is all that is said of them |
| 51 | Q3.2 table | Dead zone 0.3 to 0.5, 5 K below the curve | [5] | confirmed | Table 2, pp. 1766–1767 | 0.5 is the valve's *nominal* opening |
| 52 | Q3.2 table | Four states with −2, −4, +2 K | [6] | confirmed | printed pp. 25–28, 39 | The final version rises by 3 K/h |
| 53 | Q3.2 table | Open window: more than 3 K too cool, wait | [6] | confirmed | printed p. 25 | |
| 54 | Q3.2 table | Low-pass filter on flow and on supply minus return | [12] | second-hand | [0013]–[0014], p. 3 | Ohl 1999 through a Techem patent; no values (the file says so) |
| 55 | Q3.2 sources | Baumgarth 1991 (largest lift at 90 %) and 2000 (fixed amount, equal intervals) | [12] | second-hand | pp. 2–3 | Through the same patent |
| 56 | Q3.2 table | Outdoor temperature 3 °C/h, 1 to 6 | [13] | confirmed | p. 88 | |
| 57 | Q3.2 table | Mixer: neutral zone, protection against oscillation | [14] | confirmed | pp. 76, 77, 138 | |
| 58 | Q3.2 table | Data each 60 min: +3 K per hour | [6] | confirmed | printed p. 34 | |
| 59 | Q3.2, Q3.4 | One step 70 to 55 °C: valves +30 points, "2 points per K", settled in 30 min | [6] | corrected | printed pp. 21–24, Figs. 4.3–4.5 (by eye) | The text says so, but the "before" of 20 % is the *mean* of a valve cycling between 0 and 39–51 %; afterwards it stood at about 49 %. Its top opening did not rise, and it opened about when its own cycle was due (my reading). One step in one room does not carry "2 points per K" |
| 60 | Q3.2 | Text and code of [6] differ on 30 and 60 min | [6] | confirmed | printed pp. 25, 27 | |
| 61 | Q3.3 answer, table | Guideline 36: up to 47 K/h up, 13 K/h down | [1] | confirmed | printed p. 15 | |
| 62 | Q3.3 table | Reason: "respond rapidly to increasing demand" | [2] | corrected | printed p. 6 | Said of an example for duct *static pressure*, not of water, and not as the reason for unlike rates |
| 63 | Q3.3 answer, table | Heeb: up faster than down, cold rooms harm comfort; 4 instead of 3 K/h advised | [6] | confirmed | printed pp. 25–28, 34, 52 | Left out: with a valve below 40 % open the fall (4 K/h) is faster than the final rise (3 K/h) |
| 64 | Q3.3 answer, table | Seidl advises fast up, slow down, for stability of the *water* | [10] | not supported | web page, page reader | Said of trim and respond for "pump or fan speed" (pressure). Nothing on the rate of a water temperature |
| 65 | Q3.3 answer, table | Huchtemann: 2 K down, 1 K up; reset 2 h after a setback | [5] | confirmed | Fig. 2, Table 2, p. 1766 | |
| 66 | Q3.3 answer | "Makers limit only the rise, and leave the limit off at the factory" | [14]–[17] | corrected | [16] p. 26 | True of Siemens [15] and Danfoss [14]. Weil-McLain limits both ways; Remeha's limit is built in and not off |
| 67 | Q3.3 table | Danfoss patent, up and down | [32] | confirmed | cols. 1, 4 (by eye) | |
| 68 | Q3.3 table | In the mornings more heat than with fixed water | [30] | confirmed | printed p. 54 | Site 1 only (steam-heated) |
| 69 | Q3.3 table | Siemens RVL472 / RVL470: rise limit, off, noise | [15] | confirmed | RVL472 line 83; RVL470 §9.2.2, printed p. 30 (page reader; the file says §9.2.1) | Two more reasons there: protects sensitive objects, prevents too great a load on the heat source |
| 70 | Q3.3 table | Danfoss ramp 1 to 99 min after a setback | [14] | confirmed | p. 72; factory OFF on p. 137 | |
| 71 | Q3.3 table | Weil-McLain, both ways | [16] | confirmed | p. 26 | |
| 72 | Q3.3 table | Remeha: the boiler limits its own rise, then blocks | [17] | confirmed | Calenta printed pp. 14, 16; Tzerra Ace pdf pp. 6, 27 | Tzerra Ace's substatus 33–35 are about the heat exchanger's temperature |
| 73 | Q3.4 answer | The water falls until a zone asks or a valve opens | [2], [5], [7] | confirmed | [2] printed p. 2; [5] p. 1766; [7] pdf p. 6 | |
| 74 | Q3.4 answer | "Two buildings confirm … by measurement: with cooler water the flow rose" | [30] | corrected | printed pp. 52, 61 | Flow was measured and plotted at Site 1 only. At Site 2 the pump's power is plotted and the flow is stated. No valve opening is shown at either |
| 75 | Q3.4 answer | Requests came back once a day "and not in a quick circle" | [31] | corrected | Fig. 3b, pdf pp. 11–12 | The requests did flicker; the daily rise followed the end of the heat pumps' night setback, so it is the timetable's doing and no test of the loop |
| 76 | Q3.4 table | About 100 against 45 gallons a minute | [30] | confirmed | Fig. 26, printed p. 52 (by eye: about 95 against 42) | |
| 77 | Q3.4 table | Loop through the most open valve | [33] | confirmed | HLH p. 20 | |
| 78 | Q3.4 table | Trials of 1982, 1983: water "varied strongly", cold radiators | [34] | confirmed | printed p. 5 | In those trials the exhaust air's temperature was controlled |
| 79 | Q3.4 table | NIBE: too high a room factor, floors | [40] | confirmed | p. 21 | |
| 80 | Q3.4 table | Huchtemann: unstable behaviour possible | [5] | confirmed | pp. 1766, 1768 | |
| 81 | Q3.4 table | Tahersima: the others "demand for more flow" | [7] | confirmed | Fig. 6, pdf p. 6 | |
| 82 | Q3.4 table | Oscillation at small flows | [18], [19] | confirmed | CCA pp. 2–3, 5 | |
| 83 | Q3.4 table | Swings grow with too warm water, floors | [20] | second-hand | p. 5 (not p. 16) | Through the report's introduction, citing Jensen, Olesen, Paulsen 2014 |
| 84 | Q3.4 table | New curve: openings no higher, but curve partly higher | [21] | confirmed | pdf pp. 5, 8–9 | At 5 °C outside 3.4 K higher, at −10 °C 4.8 K lower; two valves stood near 100 % |
| 85 | Q3.4 table | 60, 70, 80 °C: cycles 1355, 668, 1016 | [22] | confirmed | Table 2 and text, p. 40 | At 60 °C the cycles were limited only by a least time of 15 min between switches; the kitchen was under 19.9 °C for 335 h |
| 86 | Q3.4 table | Warning on ignoring zones after a power cut | [9] | corrected | pdf pp. 12–14 | It was the duct *static-pressure* reset of another system (over 50 zones), not a temperature; chillers were out for hours |
| 87 | Q3.5 answer, table | At most 2 changes in 60 min | [1] | confirmed | printed pp. 28–32 | The quoted diagnosis goes with changes of operating state; for starts it is an oversized boiler, for stages the thresholds |
| 88 | Q3.5 answer, table | NIST: sums over a band; steady state regained after quiet readings | [23] | confirmed | pp. 415–417 | Laboratory, with faulty gains set on purpose |
| 89 | Q3.5 answer, table | PNNL: zero crossings against chance; chillers every 2 min | [24] | confirmed | §3.3 pp. 7–8; pp. 13–14 | |
| 90 | Q3.5 table | "A cyclic pattern is characteristic of a robust T&R loop" | [2] | confirmed | printed p. 6 | |
| 91 | Q3.5 table | Flats: 0.32 to 0.20 °C, slope 0.063 to 0.036, weak spots | [34] | confirmed | printed pp. 35–36, 53 | Here the file names the daily mean rightly; see No. 6 |
| 92 | Q3.5 table | Spread of the room temperature | [5] | confirmed | Fig. 9 | |
| 93 | Q3.5 table | Weekly deviation 16 % less; 26 and 0 % | [11] | confirmed | §3.1, p. 11 | It is the deviation of *weekly means*, so it says nothing of swings within a day |
| 94 | Q3.5 table | "simulated and one house, 80 days": flow 0–600 against 480–580 l/h | [25] | corrected | Figs. 5, 6, pdf pp. 2–3, 5 | Both flow figures are *simulated*. The house gave a setpoint 7 K lower on average and one typical day without burner switching |
| 95 | Q3.6 table | Rise limit prevents cracking noise | [15] | confirmed | line 83 | |
| 96 | Q3.6 table | Knocking from fast length change; quick cut "can lead to noises" | [26] | confirmed | §2.4, pdf p. 15; pdf p. 34 | District heating centrals |
| 97 | Q3.6 table | Obstructed expansion after a setback | [29] | confirmed | web page, page reader | |
| 98 | Q3.6 table | Protection "increases the lifetime" | [14] | confirmed | p. 76 | |
| 99 | Q3.6 table | Oscillations shorten actuators' life | [18] | confirmed | p. 2 | |
| 100 | Q3.6 table | Valves moved up to five times as often; 9–13 % | [20] | confirmed | p. 16 | |
| 101 | Q3.6 table | "premature wear", "accelerated wear" | [24], [27] | confirmed | [24] p. 8; [27] p. 10 | [27] says it of hunting |
| 102 | Q3.6 answer, table | Room: 1.1 K at any rate, else 2.2 K/h | [28] | confirmed | §3.1 and conclusions | Left out: below 0.5 K/h a drift is felt as steady |
| 103 | Q3.6 answer, table | About 30 % fewer burner starts, simulated | [25] | confirmed | pdf p. 5 | Against a fixed curve of slope 1.4; water about 10 K cooler on average |
| 104 | Q3.6 answer, table | 10 to 15 % fewer *burner* starts | [5] | corrected | pp. 1767–1768 | Fewer operating intervals of an on/off *heat pump* with a buffer; no burner in it |
| 105 | Questions, item 7 | In [30] the room's control "had to be tuned again before the reset could run" | [30] | corrected | printed pp. 33–34 | Tuned to cure the cleanrooms' humidity, which allowed the second try of the *chilled*-water reset; the hot-water reset had been done before |
| 106 | Questions, item 3 | 5 K down [5]; ±5 °C judged too little [34]; 5 °C factory [39] | [5], [34], [39] | confirmed | as Nos. 51, 35, 37 | |
| 107 | Source list | adapterm: "step by step", hourly profiles, "a correction value to *lower*" only | [43] | confirmed | data sheet and TGA 7-2006 p. 59 | |

## How sure, per question

| Question | The file | Mine | Why |
|---|---|---|---|
| Q3.1 | strong for the principle, fair for flats, weak for a house | strong that such means are used; **fair** that they give a still setpoint; flats **weak to fair**; house weak | Steadiness was seen in one building on a few days, with the setpoint mostly at its limits. In the flats the steadier rooms came with milder outdoor swings, and equally at gain 1 |
| Q3.2 | strong / fair / weak | same | "Weeks of tuning on site" falls away as a derivation of values |
| Q3.3 | fair / weak | same | Seidl falls out, so "fast up, slow down" for water rests on Guideline 36 and Heeb alone |
| Q3.4 | strong that the loop exists (three buildings measured) | **fair** by measurement, strong by design and models | Measured are one valve that was already cycling, one flow meter and one pump's power |
| Q3.5 | fair for the methods, none for a limit in a home | same | |
| Q3.6 | weak / fair / weak | same | One of the two results on starts is a heat pump's, not a burner's |

## What the answers leave out that matters for a home

- **The daily wave is limit to limit.** In [31] the setpoint ran between 90 and 130 °F, i.e. the
  bounds did much of the work (my reading of Fig. 3).
- **The cause of the morning rise is the night setback** ([31] pdf p. 11): many rooms ask at once.
  The same is likely in a house whose rooms change their setpoint at the same hour (my inference).
- **Guideline 36 does not stand still by intent** ([2] printed p. 6); a real dead zone is found only
  in [5], [6] and [9].
- **Thermostatic heads give no usable signal** for Baumgarth's method ([33]: "kein Thermostatventil").
- **Boilers switch for a reason the valves do not see:** [5] p. 1766 names the heat source's own
  on/off running as a cause of swings in rooms and valves.
- **Warm water can cost comfort or starts at both ends** ([22] p. 40): at 60 °C rooms were cold for
  hundreds of hours and the boiler cycled at its lowest output; at 80 °C the flow became too small.
- **The bound was often reached when tenants complained** ([34] printed p. 55): a bound protects,
  but it is also where the complaint starts.
- **Room drifts below 0.5 K/h are felt as steady** ([28], conclusions).

## Sources

1. ASHRAE, *Addendum y to Guideline 36-2018*, 2021. © ASHRAE. `2021_ASHRAE_Guideline_36-2018_Addendum_y.pdf`. Guideline.
2. ASHRAE, *Addendum t to Guideline 36-2021*, 2024. © ASHRAE. `2024_ASHRAE_Guideline_36-2021_Addendum_t.pdf`. Guideline.
3. ASHRAE, *Addendum h to Guideline 36-2021*, 2024. © ASHRAE. `2024_ASHRAE_Guideline_36-2021_Addendum_h.pdf`. Guideline.
4. ASHRAE, *Addendum b to Guideline 36-2018*, 2019. © ASHRAE. `2019_ASHRAE_Guideline_36-2018_Addendum_b.pdf`. Guideline.
5. Huchtemann, Streblow, Müller, *Adaptive supply temperature control for domestic heat generators*, Building Simulation 2013 (IBPSA), pp. 1764–1770. No licence stated. `2013_Huchtemann_Streblow_Mueller_Adaptive_supply_temperature_control_valve_position_AIVC.pdf` (fetched by another agent). Paper.
6. Heeb, *Smart Pro HeaT: Entwurf und Umsetzung einer bedarfsgeführten Regelung zur Optimierung der Vorlauftemperatur*, bachelor thesis, HAW Hamburg, 2021, hdl:20.500.12738/14443. `2021_Heeb_HAW_Hamburg_Bedarfsgefuehrte_Vorlauftemperaturregelung_smartpro.pdf`. Thesis.
7. Tahersima, Stoustrup, Rasmussen, *Optimal Power Consumption in a Central Heating System with Geothermal Heat Pump*, IFAC World Congress 2011. Private study. `2011_Tahersima_heat_pump_underfloor_radiator_IFAC.pdf`. Paper.
8. Minko, Bendtsen, Jensen, *OPSYS Appendix E: Control strategies, algorithms, and simulation results*, AAU/DTI, 2018. `2018_DTI_OPSYS_Appendix_E_control_strategies_simulation.pdf`. Report: signals every 10 min, "the opening/closing time of the valves" and the least safe time between heat pump switches.
9. Casillas et al., *EMIS-Based ASHRAE Guideline 36 Reset Control with Rogue Zone Suppression in Hospitals*, ACEEE Summer Study 2026. © ACEEE. `2026_ACEEE_SSB26_G36_reset_rogue_zone_suppression_hospitals.pdf`. Paper.
10. Seidl, *Using demand-based reset strategies*, Consulting-Specifying Engineer, 1 July 2008, https://www.csemag.com/using-demand-based-reset-strategies/. Trade article, read through a page reader; the page's by-line names the staff.
11. Olsson, Filipsson, Trüschel, *Feedback Control in Swedish Multi-Family Buildings for Lower Energy Demand and Assured Indoor Temperature: Measurements and Interviews*, Energies 16 (2023) 6747, doi:10.3390/en16186747. CC BY. `2023_Olsson_Filipsson_Truschel_Feedback_vs_feedforward_heating_control_multifamily_Energies.pdf`. Paper; Dahlblom and Jensen quoted from its p. 5.
12. Techem, EP 2 182 297 B1, 2017. `2017_Techem_EP2182297B1_supply_temperature_lowering_limit.pdf`. Patent, pp. 2–3; also describes Baumgarth 1991 (largest valve lift held at 90 %) and 2000 (fixed amount at equal intervals).
13. Samson, *TROVIS 5579, EB 5579 EN*, §5.5, p. 88. https://www.samsongroup.com/document/e55790en_1.9x.pdf. © Samson. `Samson_TROVIS_5579_EB5579EN.pdf`. Maker.
14. Danfoss, *ECL Comfort 210/296/310, A231/A331*, 2021.02. © Danfoss. `2021_Danfoss_ECL_Comfort_210-296-310_A231-A331_operating_guide.pdf`. Maker.
15. Siemens, *RVL472 Installation Instructions G2526en*, 2002, line 83. https://sid.siemens.com/api/khub/documents/c0DsX6J7u6sMiX1k7lTqfw/content. © Siemens. `Siemens_RVD_RVL_basic_documentation_c0DsX6J7.pdf` (the file's name is wrong: it is the RVL472's installation sheet). The RVL470's basic documentation, §9.2.1 and printed p. 30, says the same (read as web pages on manualslib). Maker.
16. Weil-McLain, *NURO advanced manual SVF-725-3000*, 2023, p. 26. `2023_Weil-McLain_NURO_boiler_controller_advanced_manual_SVF-725-3000.pdf`. Maker.
17. Remeha, *Calenta 25L* (2010) and *Tzerra Ace* (2021) service manuals. `2010_Remeha_Calenta_25L_Installatie_Servicehandleiding_119288.pdf`, `2021_Remeha_Tzerra_Ace_Servicehandleiding_NL.pdf`. Maker.
18. Tahersima, Stoustrup, Rasmussen, *Stability Performance Dilemma in Hydronic Radiators with TRV*, IEEE CCA 2011, doi:10.1109/CCA.2011.6044404. `2011_Tahersima_Stability_performance_dilemma_TRV_CCA.pdf`. Paper.
19. The same authors, *Eliminating Oscillations in TRV-Controlled Hydronic Radiators*, IEEE CDC 2011, doi:10.1109/CDC.2011.6161216. `2011_Tahersima_Eliminating_oscillations_TRV_radiators_CDC.pdf`. Paper.
20. Jensen et al., *OPSYS main report*, Danish Technological Institute, 2018. `2018_DTI_OPSYS_main_report_72043.pdf`. Report.
21. Stock et al., on lowering supply temperatures in existing buildings, 2023, arXiv:2311.01800. `2023_Stock_et_al_Lowering_supply_temperatures_existing_buildings_arXiv.pdf`. Paper.
22. Magni, Campana, Morini, *Dynamic Simulation as a Tool for the Analysis of the Interactions Among the Controllers of HVAC Systems*, bu,press, doi:10.13124/9788860461360. `bupress_9788860461360_05_TRV_pump_boiler_interaction.pdf`. Paper.
23. Veronica (NIST), *Automatically detecting faulty regulation in HVAC controls*, HVAC&R Research 19 (2013) 412–422, doi:10.1080/10789669.2013.789369. Not subject to US copyright, by its own note. `2010_Veronica_NIST_detecting_faulty_regulation.pdf` (the year in the name is wrong). Paper.
24. Salsbury et al. (PNNL), *A New Control Score Concept for Building Performance Assessment*, 2023, doi:10.1016/j.jobe.2022.105770, OSTI 1964127. `2023_Control_score_concept_building_performance_OSTI1964127.pdf`. Paper.
25. Le, Scheunemann, Anisits, *Adaption of the heating curve for heating systems*, Building Simulation 2025, doi:10.26868/25222708.2025.1141. `2025_Adaption_of_the_heating_curve_IBPSA_BS2025_1141.pdf`. Paper.
26. Hilding, Nilsson, MSc thesis, Chalmers, 2009. `2009_Hilding_Nilsson_Control_strategies_district_heating_central_Chalmers_MSc.pdf`. Thesis.
27. Caleffi, *idronics 14*, 2014, p. 10. `2014_Caleffi_idronics_14_Controlling_hydronic_systems.pdf`. Maker's handbook.
28. Hensen, *Literature Review on Thermal Comfort in Transient Conditions*, Building and Environment 25 (1990) 309–316. `AIVC_airbase_4595_Hensen.pdf` (fetched by another agent; relevant parts read, a scan with reading errors). Paper.
29. Öko-Test, article on a knocking heating system, 12 Feb 2026, https://www.oekotest.de/bauen-wohnen/Heizung-knackt-Was-tun-gegen-stoerende-Geraeusche_16096_1.html. Press, read through a page reader.

(new, round 2)

30. Jayarathne, Singla, Duarte, Zou, Raftery, Kiriu, Cheng, *ASHRAE Guideline 36 Open-Source Supervisory Control Technology Development and Demonstration*, CalNEXT ET22SWE0039, final report, 31 Oct 2025. `2025_CalNEXT_ET22SWE0039_Guideline36_open_source_demonstration_final_report.pdf`. Report.
31. Duarte Roa, Raftery, Prakash, Peffer, *Field Demonstration of the Brick Ontology to Scale up the Deployment of ASHRAE Guideline 36 Control Sequences*, 2023, OSTI 1996791. `2023_DuarteRoa_Raftery_Brick_G36_hot_water_reset_field_demo_OSTI1996791.pdf`. Paper.
32. Neve, Seerup, Kühne (Danfoss), US 6 454 179 B1, *Method for controlling a heating system and heating system*, 24 Sep 2002. `2002_US6454179B1_supply_temperature_by_zone_demand.pdf` (pictures of the pages, read by eye). Patent. It names DE 31 23 649 A1 and DE 27 14 511 C2 as older methods of the kind.
33. Baumgarth, *Energieoptimale Einzelraumregelung bei Heiz- und Klimaanlagen*, HLH 43 (1992) Nr. 1, pp. 20–23. `AIVC_airbase_5819_energieoptimale_Einzelraumregelung.pdf`. Trade journal; my translations.
34. Dahlblom, Jensen, *Reglering av värmesystem i flerbostadshus med individuell värmemätning*, Lund University, TVIT-11/3006, 2011. `2011_Dahlblom_Jensen_individuell_varmematning_TVIT-3006.pdf`. Report; my translations. The journal paper (Dahlblom, Nordquist, Jensen, *Energy and Buildings* 166 (2018) 23–34, doi:10.1016/j.enbuild.2018.01.013) was read as abstract only.
35. Jensen, *Reglering av värmesystem med framkoppling*, Lund University, TVIT-7036, 2009. `2011_Dahlblom_Jensen_Reglering_varmesystem_flerbostadshus_LTH.pdf` (**the file's name is wrong**: it is Jensen 2009). Report; one m² of one building, simulated.
36. Neogrid, AAU, Wavin, Bosch, DTI, *Teknisk rapport for OPSYS 2.0-projektet*, March 2023. `2018_DTI_OPSYS_Bilag1_teknisk_rapport.pdf` (the year in the name is wrong). Report.
37. Worcester (Bosch), *Greensource* heat pump manual, p. 14, https://www.manualslib.com/manual/578124/Worcester-Greensource-Heat-Pump.html?page=14. Maker, read through a page reader.
38. Siemens, *Albatros2* user manual, p. 80, https://www.manualslib.com/manual/3049546/Siemens-Albatros2.html?page=80. Maker, read through a page reader.
39. Daikin, *Altherma 3 R F, installer reference guide 4P618956-1*, 2020.03. `Daikin_EHVH-UD6V_ERGA04-08DVA_Installer_reference_guide_4PEN618956-1.pdf`. Maker. Its claim that the room's correction gives fewer on/off cycles is stated only.
40. NIBE, *F470 user manual UHB EN 2340-1*. `NIBE_331296-5_installer_manual.pdf` (**the file's name is wrong**). Maker.
41. NIBE (Dutch), *Handige (handmatige) instelling temperatuurregeling*, one page. `2019_NIBE_Handmatige_instelling_koelen_verwarmen.pdf`. Maker.
42. Vaillant, *sensoCOMFORT VRC 720/3*, 0020334315_06, p. 17. `2026_Vaillant_sensoCOMFORT_VRC_720-3_Betriebs-_und_Installationsanleitung_0020334315_06.pdf` (fetched by another agent). Maker.
43. Techem *adapterm / Ecotech*, valve-free sensing of each radiator's load, in blocks of flats: *TGA Fachplaner* 7-2006, p. 59 (`TGA_Fachplaner_132661_adapterm_Vorlauftemperatur.pdf`) and the data sheet of 2018 (`Techem_adapterm_Datenblatt_20180416.pdf`): the water is adapted "step by step", by hourly profiles, "a correction value to *lower*" only; no step or limit given. Maker, not used above.
44. Energy Code Ace, *NA7.5.8 Supply Water Temperature Reset Controls Acceptance* (2016 reference, by its address), https://energycodeace.com/site/custom/public/reference-ace-2016/Documents/1312na758supplywatertemperatureresetcontrolsacceptance.htm. Explanation of California's code, read through a page reader.
45. Danfoss Poland, *Jak optymalnie ustawiać regulator pogodowy ECL Comfort 210, 310?*. `Danfoss_AC435642515013pl_ECL_regulator.pdf`. Maker.
