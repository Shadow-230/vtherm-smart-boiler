# 08. The boiler's starts

Questions: Q6.1 to Q6.4, Q6.8 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked 2026-12-24 against the sources themselves. Page = the printed page; "pdf" = the page of the
file where the two differ. Charts marked "read off" were looked at again.

## Counts

| | Table rows | Claims in answers and running text | Together |
|---|---|---|---|
| Checked | 58 | 36 | **94** |
| Confirmed | 47 | 23 | **70** |
| Corrected | 8 | 13 | **21** |
| Not supported | 0 | 0 | **0** |
| Not openable | 0 | 0 | **0** |
| Second-hand | 3 | 0 | **3** |

Three confirmed rows ([30], [31], [32]) rest on an abstract only, read through the fetch tool, as the
file says. Most corrections concern a condition left out or a claim that reaches further than its
source; the numbers in the tables themselves held almost everywhere.

## Q6.1 Cooler water at a small load

| Finding | Source | Status | Read at | What the source says, or a note |
|---|---|---|---|---|
| Table: up to 10–11 starts an hour below 1 kW, 6 at 2 kW, 1–2 near 4 kW, almost none above | [1] | confirmed | p. 20–21, Fig. 3.3; boiler data p. 9, house p. 6 | Read off again: the same. The least stop time of 5 min caps the count |
| Table: G1a / G1b / G1c 24,000 / 25,000 / 21,500 a year; derived 23,900 / 25,000 / 21,300 | [1], [2] | confirmed | [1] p. 12–13, 19–20; [2] p. XI, 120 | 1194, 1251, 1066 g at 50 mg: recalculated. The CO table is on p. 120, not 119 |
| Table: buffer, 50 against 65 °C: 7,200/2,950; 2,000/1,150; 850/600 | [1], [2] | confirmed | [1] p. 23–24, Fig. 3.8; [2] p. 115 | Read off again: the same |
| Table: about 10 K cooler, starts −30 %, energy −8.2 % | [3] | confirmed | p. 5 | Note: this is an adapting method that watches the burner's switching itself and lowers the water only "when there is a clear excess of heat" (p. 4), more in mild weather. It is not a fixed 10 K |
| Table: field, 80 days, 7 K lower, no switching on the typical day | [3] | confirmed | p. 5–6 | The day shown: up to 6 K by day, 8 K at night |
| Table: bench, 11.3 / 12 / 4.6 / 4.1 / 6.7 starts an hour | [4] | confirmed | p. 146–150, Figs. 6–10 | All five numbers printed in the charts, with these loads and flows |
| Table: over 50 cycles a day at 8.5 times; none at 0.5; bigger emitters "not clear" | [5] | confirmed | p. 715–718, 722 | |
| Table: too small emitters: "the system will short cycle" | [6] | confirmed | p. 15–16 (pdf 24–25) | |
| Table: emitters under their rating: short cycling increased | [7] | confirmed | p. 56 (pdf 67) | |
| Table: hotter water, more of the season in cycling | [9] | confirmed | p. 38 (pdf 48) | Stated; the source had no test of it on this boiler |
| Table: flow about 1.2 l/min, supply about 90 °C, mean about 67.5 °C | [30] | confirmed (abstract only) | the publication's page | Measured or simulated is not said there either |
| Table: Vaillant lockout 16.5 / 13 / 9.5 / 6 / 2.5 / 1 min | [14] | confirmed | p. 29; default p. 39 | Heating only; boilers 12–35 kW |
| Answer: load against least output decides the starts | [1, 2, 5, 8] | confirmed | as above; [8] p. 41 | |
| Answer: "Fewer", about 30 % with 10 K cooler water | [3] | confirmed | p. 2–3, 5 | With the note above |
| Answer: "About the same", 24,000 against 25,000 | [1, 2] | confirmed | p. 20 | |
| Answer: with a buffer the cooler setting had "about twice the starts" | [1, 2] | **corrected** | [1] p. 15, 24 | It depends on the size: 2.4 times at 25 l, 1.7 at 100 l, 1.4 at 500 l. And the burner relit at a fixed 50 °C in both cases, so the cooler setting left almost no span. With a relight level that falls with the setting it need not hold |
| Answer: "More: … where the emitters cannot give off the boiler's least output" | [6, 7] | **corrected** | [6] p. 15; [7] p. 56 | Both speak of **undersized** baseboards, not of cooler water. That cooler water has the same effect is this file's own inference and is not marked so |
| Answer: the maker's logic "works towards fewer starts" | [14] | confirmed | p. 29 | The purpose is stated ("to prevent frequent switching"), an effect is not |
| Conflict: "a strongly throttled flow gave far fewer starts on the bench" | [4] | **corrected** | p. 148 | The load fell with the flow: 0.88 kW at 103 l/h, against 2.4 and 4.7 kW at 344 l/h. The source names "die längeren Brenner-Aus-Zeiten" and the thermal mass. It does not show the effect of the flow alone, so it does not contradict [8] and [30] |
| Conflict: the field trial names low flow behind valves as a cause | [8] | **corrected** | p. 65 (pdf 79) | "due to **low loads**/low water pumping rates due to TRVs": low load comes first |
| Conflict: the Korean study names it too; [3] explains its result by a higher, steadier flow | [30], [3] | confirmed | abstract; p. 2–3 | |

## Q6.2 The setpoint falls below the water

| Finding | Source | Status | Read at | What the source says, or a note |
|---|---|---|---|---|
| Table: bands, setback shifts them, lockout 0–600 s, slowed setpoint | [10] | **corrected** (reach) | p. 22, 24, 26 | All numbers and words fit. But it is the controller of the SVF 725–3000, a **commercial** boiler family: 725 to 3,000 thousand Btu/h, about 210 to 880 kW. The file does not say so |
| Table: off at setpoint + 5 °C; own states for anti-cycling | [11] | confirmed | p. 14 (pdf 16), 60–61 (pdf 62–63) | |
| Table: "controlled stop", causes, hysteresis 1–10, factory 10 | [17] | confirmed | p. 23, 26 | |
| Table: on/off bands, 180 s, wait aborted | [12] | confirmed | the manuals site, p. 17 | "180 sec. **settable**"; models 85, 120 and 160, by their names larger than a house needs (output not on the page) |
| Table: restart lockout by target supply temperature | [14] | confirmed | p. 29 | |
| Table: least burn "unabhängig vom aktuellen Sollwert", 0–300 s, factory 120 s | [15] | confirmed | p. 30, tab. 62 | The pump table on the same page runs from 50 to 2,000 kW: not a wall boiler's controller |
| Table: integral, 50 K·min, 5–255 | [16] | confirmed | p. 42 | Sizes 8.5–199 thousand Btu/h (2.5–58 kW): fits a house |
| Table: off at 58, 60, 62 °C, one at the setpoint, one holds 3.5 kW; relight at 48–50 °C | [18] | confirmed | p. 11, 28–32 | The rig was "force cooled" to bring the relights about (p. 36, 39) |
| Table: 120 °F, off 125, on at 90 °F return, mean 108 °F | [6] | confirmed | p. 6–8 (pdf 15–17) | |
| Table: off at setting + 5 K, flow maintained, least stop time | [1] | confirmed | p. 12 | |
| Table: stop when the supply rises too fast, pump runs on, wait | [19] | confirmed | p. 6–7 | One author, G. Bennett (the file's list has it right, its tables do not) |
| Answer: "the makers' logic", bands and lockout, [10–14] | [10–14] | **corrected** | as above | A switch-off band: [10], [11], [12]. A switch-on band: [10], [12], [17]. [14] describes the lockout only; [13] is a field study, not a maker |
| Answer: a lowered setpoint moves both bands down | [10] | confirmed | p. 22 | Only this one maker says it, for a commercial boiler |
| Answer: the pump runs on while the call lasts, or for an overrun | [1, 6], [10] | confirmed | as above | |
| Answer: three exceptions | [15], [16], [12] | confirmed | as above | |
| Derived: a step larger than the band stops a burning boiler | – | confirmed (as derived) | – | Holds only where the water stands near the old setpoint, and not on the devices of the "exceptions" |
| How sure: "eight makers' devices" | – | **corrected** | the table | Seven devices of six makers (Weil-McLain, Remeha twice, Bosch, Vaillant, Buderus, Viessmann); three of the seven are not home sized |

## Q6.3 Only a floor takes heat

| Finding | Source | Status | Read at | What the source says, or a note |
|---|---|---|---|---|
| Table: house 1, 16,314 cycles in 1,087 h, about 4 min | [7] | confirmed | p. 13–14, 24, 29, 48 (pdf 24–25, 35, 40, 59) | 35,452 Btu/h = 10.4 kW, 16,047 = 4.7 kW, 4.0 min: recalculated |
| Table: house 3, 3,950; buffer 1.082 against 2.230; setback 1.133 against 2.223 | [7] | **corrected** (conditions) | p. 24, 40, 45–47, 57 | Numbers right, per degree-day in **°F**. Left out: the house was **unoccupied** throughout; two of the three buffer periods ran without the boost and after the pumps' flow was cut from 1.5 to 1.0 gpm |
| Table: stop time; water content 24,000 / 15,000 / 10,000; 50 l to 20 % | [1] | **corrected** (condition) | p. 22–24, 27 | The water-content numbers are those of G1a alone. **With a mixer** (G1b) the effect is much weaker: about 25,000 / 22,000 / 18,000 (read off), "due to the lower mass flow rates in the boiler cycle" |
| Table: what two makers do | [2] | confirmed | p. 8 | |
| Table: "work largely below the burner's modulation range"; mean load 9 %; overflow valves 4 points | [20] | **corrected** (condition) | p. 49, 67, 69 | The sentence on the modulation range is about **new buildings** of 25–50 W/m². The rest fits |
| Table: buffer formula "(boiler output − load)" | [21] | **corrected** | p. 35, formula 7-1 | v = t · Q_heat source / (500 · ΔT): the boiler's **full output, no load taken off**. The micro-load example (eight times) fits (p. 33) |
| Table: buffer near or under least output; limit on input | [6] | confirmed | p. 9, 15 | |
| Table: 2,849 to 297 starts a month; 3 to 148 | [22] | second-hand | p. 8–9, Table 4 (pdf 17–18) | Through the thesis, from its [SPHL12, p. 42]. An office with laboratories; no floor |
| Table: most hours at part loads of 0–40 % | [31] | confirmed (abstract only) | koreascience.or.kr | EnergyPlus is among its keywords |
| Table: a wider on-off span: less fuel, more swing; floor thickness without effect | [32] | confirmed (abstract only) | koreascience.kr, JAKO198711919517316 | Authors there: Jo, Min, Choi |
| Answer: the floor house and its cause | [7] | confirmed | p. 47–48 | The cause is the authors' explanation. Hot-water starts may be in the count |
| Answer: the means found | [2, 6, 7, 20, 21] | confirmed | as above | |
| Answer: "Measured: a 30 US gal buffer halved the starts" | [7] | **corrected** (condition) | p. 46, 57 | In the unoccupied house with **baseboards**, the input capped at 50 %. The authors: the buffer mode "benefitted from these extra controls and not only the benefit of the mass" |
| Answer: stop time 2, 5, 10 min: 53,000 / 24,000 / 13,000 | [1] | confirmed | p. 23, Fig. 3.7 | Radiators |
| Answer: 25 l cut the starts by 70 to 90 % | [1] | **corrected** (condition) | p. 24 | Not a spread: about 70 % at 50 °C, 90 % at 65 °C. The cooler setting gains less |

## Q6.4 How many starts, how short a burn

| Finding | Source | Status | Read at | What the source says, or a note |
|---|---|---|---|---|
| Table: loss by burn length | [8] | confirmed | p. 18 (pdf 32) | Calculated, with estimates for unburnt gas |
| Table: no visible fall of efficiency with oversizing | [8] | confirmed | p. 41 (pdf 55) | |
| Table: 53 / 93 a day; half above 50; 70 % under 10 min; ideal 2 | [13] | confirmed | p. 16–18 | "not … a representative sample" (p. 13) |
| Table: over 50 cycles, 4 points; 6–9 % in the abstract | [5] | confirmed | p. 709, 723–724 | |
| Table: three of four: over half under 6 min; the 1:10 boiler | [19] | confirmed | p. 5, 7–9 | That boiler also had weather compensation, so its long burns are not the cool water's proof |
| Table: 5 or more an hour, "not necessarily a fault" | [23] | confirmed | p. 27–28 (pdf 43–44) | |
| Table: 10 min; "often less than one minute" | [21] | confirmed | p. 30 | |
| Table: 6 an hour and 1 min; oil 3 and 4 min; relay 100,000 | [25] | confirmed | p. 2, 6 | Gas boilers under 30 kW |
| Table: 2 an hour at half load; 9.68 / 33.26 min; 1.3 | [26], [27] | confirmed | [26] p. 4, 7; [27] p. 26150 | |
| Table: least burn 120 s | [15] | confirmed | p. 30 | |
| Table: methane per start in four boilers; "under detection in one" | [18] | **corrected** | p. 29 | Not an absence: methane peaks "were recorded", but the gas flow was too low to measure, so "a mass emission could not be calculated". The four numbers fit; their uncertainty is about ±37 % |
| Table: 50 mg CO and 46 mg hydrocarbons; over twice the steady CO | [2] | confirmed | p. 82–83, 119–120 | 1194 against 500 g: 2.4 times |
| Table: five gas boilers, 2–50 and 3–500 times | [2] citing Pfeiffer 1999 | second-hand | p. 1 (pdf 21) | Through [2], as the file says |
| Table: longer life by fewer starts: "Eher nein" from both | [2] | confirmed | p. 8 | One makes gas boilers, the other pellet boilers |
| Table: "no conclusive evidence"; two DOE papers disagree | [7] | confirmed | p. 57 | |
| Table: "severe"; "extra wear"; purge losses "minimal" | [28] | confirmed | p. 34 (pdf 42) | Blocks of flats and commercial plants |
| Answer: the industry does not define a short cycle | [21] | confirmed | p. 30 | |
| Answer: a German guide "leaves the starts unjudged for want of time" | [24] | **corrected** | p. 17 | What it leaves out are the influences on the yearly **standstill (ventilation) loss**: oversizing, modulation, inertia, flow, settings. The starts are named in passing; harm is not its subject |
| Answer: "the marks in use lie between about 1.3 and 6 cycles an hour" | [23, 25, 26, 27] | **corrected** | as above | These are not marks of harm: 1.3 and 2 are averages **assumed for an efficiency test**, 6 is a thermostat's setting (3 to 12 offered), and only 5 is a mark, and that "not necessarily a fault" |
| Answer: "between 3 and 10 minutes of burn" | [8, 21] | **corrected** | [21] p. 30; [13] p. 6 | 10 min is [21]'s. [8] sets no 3-minute mark; it only says that 180 s cost about 1.5 %. The 3 minutes stand in [13]: "3 minutes or less … significant negative impact on the efficiency" |
| Answer: loss 1.5 / 4.1 / 11.8 % | [8] | confirmed | p. 18 | |
| Answer: emissions per start | [18], [2] | confirmed | as above | |
| Answer: wear is often stated | [21, 23, 28] | confirmed | p. 30; p. 27; p. 34 | |
| Answer: two boiler makers: "rather no" | [2] | confirmed | p. 8 | See above: one of them pellets |
| Answer: "a field study found 'no conclusive evidence'" | [7] | **corrected** | p. 57 | It is what the authors found in the **literature**. Life or wear was not studied in the houses |

## Q6.8 Another controller decides when the boiler heats

| Finding | Source | Status | Read at | What the source says, or a note |
|---|---|---|---|---|
| Table: a simple "call for heat"; cycling begins within the call | [19] | confirmed | p. 6–7 | |
| Table: thermostat and valves "not aligned" | [13] | confirmed | p. 14 | |
| Table: call ends at the thermostat, burner stops inside it | [6] | confirmed | p. 6–8, Fig. 2 | |
| Table: "several on/off cycles … during one sustained call"; three a minute | [9] quoting a maker | second-hand | p. 2 (pdf 12) | Through Kweller, as the file says |
| Table: on- and off-time equations; 4·N·X·(1−X) | [26] | confirmed | p. 4 | Recalculated: N = 2, X = 0.225 gives 9.7 and 33.3 min |
| Table: cycle rate is a setting | [25] | confirmed | p. 2, 6 | |
| Table: constant 2.223, setback 1.133, "reset curve and boost" | [7] | **corrected** (condition) | p. 24, 46 | The **boost was off** in two of the four constant periods and on in all setback periods; the house was unoccupied; per degree-day in °F |
| Table: under 9 % of the time; one site, 10 h, about 10 degrees | [29] | confirmed | p. 1–2, 44 | One evening at one site; the authors call the comparison of the days "difficult" (p. 45) |
| Table: "low flow brings very rapid cycling" | [8] | **corrected** | p. 65 (pdf 79) | "low loads/low water pumping rates": see Q6.1 |
| Answer: two kinds of start | [6, 13, 19] | confirmed | as above | |
| Answer: 3, 6, 9 or 12 an hour | [25] | confirmed | p. 2 | |
| Answer: most cycles at half load | [26] | confirmed | p. 4 | Follows from its equations; the source does not say it in words |
| Answer: the water acts inside a call and on the call's length | – | confirmed (as derived) | – | |
| Answer: "**measured** signs: water held too low on average … stretches the call" | [6] | **corrected** | p. 8 | A **worked example**, nothing measured: the system "**may** not be able to maintain" the temperature, or "the time needed … to recover from a setback period may increase" |
| Answer: setback halved the starts | [7] | confirmed | p. 46 | With the boost and the empty house noted above |

One more claim set, in "Questions the publications ask" (the numbers in items 2–4, 6 and 7):
confirmed, they repeat the rows above; hot water is 36 of 93 starts a day on average ([13], p. 16). Item 5
("the sources contradict each other") falls with the correction to [4].

## How sure, per question

| Question | The file | This check | Why they differ |
|---|---|---|---|
| Q6.1 load below least output drives the starts | strong | strong | – |
| Q6.1 effect of cooler water alone | weak | weak | One of the two simulations is an adapting control, the other has a fixed relight level: neither tries the water's temperature alone |
| Q6.2 the logic | fair | fair in kind; **weak** for what a *lowered* setpoint does | Only one maker says it, for a commercial boiler; three of seven devices are not home sized |
| Q6.3 floor-only load cycles much; volume and stop time help | fair | fair | The measured buffer effect is confounded (see above), but [1] points the same way |
| Q6.3 floors themselves | weak | weak | – |
| Q6.4 how often real boilers start | strong | **fair** | One make of British combination boilers, "not … representative"; four case houses; three US houses |
| Q6.4 emissions at each start | strong | **fair** | That a start emits is strong. The amount is not: one boiler for CO, four for methane with a fourfold spread, results "in no way … conclusive" ([18] p. 9) |
| Q6.4 loss by burn length | fair | fair | – |
| Q6.4 a limit; wear | weak; none | weak; none | – |
| Q6.8 two kinds of start | fair | fair | – |
| Q6.8 how far the water shifts them | weak | weak | – |

## What the answers leave out and a home needs

1. **Fewer starts can cost heat.** [5], p. 724: a longer anti-cycle time "may alleviate the problem
   slightly but risks inadequate heating control". [6], p. 7: these settings "can affect response time
   and occupant comfort". Q6.3 lists the stop time as a means without this.
2. **More starts did not cost efficiency in the buffer case.** With the cooler setting the condensing
   boiler was 2–3 % better in spite of more starts ([1] p. 24). [8], p. 41, says the same of a cooler return.
3. **With a mixer, more water in the boiler helps much less** ([1] p. 22–23). This matters for layouts 3 and 7.
4. **Overflow (bypass) valves:** the bench article defends them, the field study found 4 points less
   boiler efficiency with them ([4] p. 148–151 against [20] p. 49). Only the second is told.
5. **The start itself:** house 1 cycled so much because the boiler starts at full output; house 3's
   was capped and cycled far less even without its buffer ([7] p. 48–49). The answer to Q6.3 could say
   that the cap, not the buffer, is the authors' reason for the difference between the houses.
6. **Lockouts are per device and can be long at a floor's water:** up to 25 min at 30 °C at the highest
   setting ([14] p. 29).

## Sources

1. A. Heinz, *PCM storage to reduce cycling rates for boilers*, report C6.3 of IEA SHC Task 32
   (Graz University of Technology), 2007. https://forum.iea-shc.org/Data/Sites/1/publications/task32-c6.3.pdf.
   No licence stated. `2007_Heinz_IEA_SHC_Task32_C6.3_PCM_storage_reduce_boiler_cycling.pdf`
2. A. Heinz, W. Streicher et al., *Fortschrittliche Wärmespeicher zur Erhöhung von solarem Deckungsgrad
   und Kesselnutzungsgrad sowie Emissionsverringerung durch verringertes Takten*, final report, 2006,
   Berichte aus Energie- und Umweltforschung (15/2007 as cited in [3]).
   https://nachhaltigwirtschaften.at/resources/edz_pdf/0715_fortschrittliche_waermespeicher.pdf.
   Licence not looked up. `2006_Heinz_Streicher_Fortschrittliche_Waermespeicher_Takten_Endbericht.pdf`
3. H. T. Le, T. Scheunemann, J. Anisits, *Adaption of the heating curve for heating systems*, Building
   Simulation 2025, doi:10.26868/25222708.2025.1141. The first author holds a patent application on the
   method. `2025_Adaption_of_the_heating_curve_IBPSA_BS2025_1141.pdf`
4. G. Böhm (Buderus Heiztechnik), *Wie effektiv sind Brennwertkessel?*, sbz 6/1997, p. 144–151, with
   measurements by FH Köln (Sommer, Polkow).
   https://sbz-online.de/sites/default/files/ulmer/de-sbz/document/file_186069.pdf. © sbz.
   `1997_SBZ_file_186069_Brennwertkessel_Brennerstarts.pdf`
5. G. Bennett, C. Elwell, *Effect of boiler oversizing on efficiency: a dynamic simulation study*, BSERT
   41(6), 2020, 709–726, doi:10.1177/0143624420927352. https://discovery.ucl.ac.uk/10098290/. © the authors.
   `2020_Bennett_Elwell_Effect_of_boiler_oversizing_on_efficiency.pdf`
6. L. Arena, *Measure Guideline: Condensing Boilers — Control Strategies*, NREL/DOE Building America, 2013.
   `2013_Arena_NREL_Measure_Guideline_Condensing_boilers_control_strategies.pdf`
7. L. Arena, O. Faakye, *Optimizing Hydronic System Performance in Residential Applications*, NREL/DOE
   Building America, October 2013.
   https://www1.eere.energy.gov/buildings/publications/pdfs/building_america/optimizing_hydronic_system_perf.pdf.
   US government-sponsored, no licence stated.
   `2013_DOE_BA_Optimizing_hydronic_system_perf_case_study.pdf` (the full report, despite the file's name)
8. GASTEC at CRE for the Energy Saving Trust, *In-situ monitoring of efficiencies of condensing boilers*,
   2009. `2009_EST_Gastec_In-situ_monitoring_condensing_boilers_phase1.pdf`
9. E. R. Kweller, *Laboratory tests of a gas fueled modulating type hot water boiler*, NBSIR 85-3142, 1985.
   https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir85-3142.pdf. US government work.
   `1985_NBSIR_85-3142_Gas_boilers_part_load_modulation.pdf`
10. Weil-McLain, *NURO boiler controller, advanced manual*, SVF-725-3000, 2023.
    `2023_Weil-McLain_NURO_boiler_controller_advanced_manual_SVF-725-3000.pdf`
11. Remeha, *Calenta 25L installatie- en servicehandleiding*, 119288, 2010.
    `2010_Remeha_Calenta_25L_Installatie_Servicehandleiding_119288.pdf`
12. Bosch, *SSB85* manual, p. 17, read on https://www.manualslib.com/manual/1401571/Bosch-Ssb85.html?page=17
    (web page read through the fetch tool; no local file).
13. G. Bennett, C. Elwell, T. Oreszczyn, *Space heating operation of combination boilers in the UK*, BSERT
    40(1), 2019, 75–92, accepted manuscript.
    `2018_Bennett_Elwell_Oreszczyn_Space_heating_operation_combination_boilers_AAM.pdf`
14. Vaillant, *ecoTEC plus VU ..6/6-5 OVZ*, 0020238195_08, 2021.
    `2021_Vaillant_ecoTEC_plus_VU_6-6-5_OVZ_installation_maintenance_0020238195_08.pdf`
15. Buderus, *Logamatic 4321/4322 Serviceanleitung*, 6720803705, 2012.
    `2012_Buderus_Logamatic_4321-4322_Serviceanleitung_6720803705.pdf`
16. Viessmann, *Vitodens 200-W B2HE service manual*, 6167813, 2021.
    `2021_Viessmann_Vitodens_200-W_B2HE_service_manual_6167813.pdf`
17. Remeha, *Tzerra Ace servicehandleiding*, 7680249 v.05, 2021. `2021_Remeha_Tzerra_Ace_Servicehandleiding_NL.pdf`
18. NPL, Kiwa for DESNZ, *Boiler methane emissions report*, 2026, OGL v3.0.
    `2026_DESNZ_NPL_Boiler_methane_emissions.pdf`
19. G. Bennett, *Heating systems through the lens of the boiler: detailed case studies*, BSERT 41(3), 332–342
    (title and pages as cited in [5]), accepted manuscript. https://discovery.ucl.ac.uk/10087357/.
    `2019_Bennett_Elwell_Boiler_case_studies_BSERT_AAM.pdf`
20. D. Wolff, P. Teuber, J. Budde, K. Jagnow, DBU final report AZ 14133, 2004.
    `2004_Wolff_Teuber_Budde_Jagnow_DBU_AZ14133_Felduntersuchung_Gas-Brennwertkessel.pdf`
21. Caleffi, *idronics 5: Zoning hydronic systems*, 2009. `2009_Caleffi_idronics_5_Zoning_hydronic_systems.pdf`
22. U. Pryputsch, *Bilanzierung und Optimierung einer Wärmeerzeugungsanlage*, master's thesis, HAW Hamburg, 2013.
    https://reposit.haw-hamburg.de/bitstream/20.500.12738/6210/1/lsab13_55_MA_UT.pdf. Licence not looked up.
    `2013_HAW_Hamburg_lsab13_55_MA_heating.pdf`
23. J. Sklarsky et al. (New Ecology), *Optimizing Hydronic Heating for Comfort and Performance in Multifamily
    Housing*, US DOE Building America, 2024. https://www.osti.gov/servlets/purl/2499544.
    `2024_OSTI_2499544_condensing_boilers_multifamily.pdf`
24. VdZ, *Leitfaden zum Heizungs-Check nach DIN EN 15378*, 2010, p. 17.
    `2010_VdZ_Leitfaden_Heizungs-Check_DIN_EN_15378.pdf`
25. Honeywell, *DT90 data sheet*, EN0H-8578, 2008. `2008_Honeywell_DT90_digital_room_thermostat_datasheet_EN0H-8578.pdf`
26. S. T. Liu, NISTIR 6913, NIST, 2002. `2002_NISTIR_6913_Proposed_revisions_ASHRAE_103_furnaces_boilers.pdf`
27. US DOE, Federal Register 62(91), 12 May 1997. `1997_FR_62-91_DOE_furnaces_boilers_test_procedure.pdf`
28. R. Landry et al. (CEE), *Commercial condensing boiler optimization*, 2016.
    `2016_Landry_et_al_CEE_Commercial_condensing_boiler_optimization.pdf`
29. GASTEC at CRE et al., *TPI control project extension*, 2010.
    `2010_EST_Gastec_In-situ_monitoring_condensing_boilers_phase2.pdf`
30. M. Bang et al. (authors' names in Korean on the page), short cycling of a condensing boiler at low load
    in flats (title translated here), SAREK summer conference 2026.
    https://aeprl.snu.ac.kr/publication/pro_k_2026_02/. Abstract only, no local file.
31. B. H. Yu, B.-M. Seo, J.-W. Moon, K. H. Lee, *Analysis of the Part Load Ratio Characteristics and Gas Energy
    Consumption of a Hot Water Boiler …*, KJACR 27(9), 2015, 455–462, doi:10.6110/KJACR.2015.27.9.455.
    Abstract only (the server gave no PDF), no local file.
32. Cho, Min, Choi (names transcribed here), *Simulation of the hot water ONDOL heating system by response factor
    method*, Trans. KSME 11(3), 1987, 409–424, doi:10.22634/KSME.1987.11.3.409. Abstract only, no local file.
