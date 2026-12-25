# 11. When something fails

Questions: Q9.1 to Q9.6 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Each finding was read again in its source. "A" = a claim in an answer or in running text, "T" = a row of
a table. Pages are the printed ones; "PDF p." where they differ.

**Counts:** findings checked 151 (66 table rows, 85 claims in text); confirmed 130; corrected 20; not
supported 1; not openable 0; second-hand only 0. One finding may stand both in an answer and in a row;
each place is counted. [20] rests on its abstract alone, and the web pages listed at the end on the
page-reading tool's quotes.

## Q9.1

| Q | Finding | Source | Status | Read at | What the source says, where it differs |
|---|---|---|---|---|---|
| 9.1 A | The makers read do not carry an old request over a restart as if it were fresh | [1], [2] | **corrected** | [1] p. 65, 78, 80, 124–125; [2] p. 25 | Both offer it as a choice. [1]: "Stellgröße wie vor Busspannungsausfall" sets the valve value held at the power loss; a stored forced position and emergency state are restored by themselves. [2]: the enable bit "as before bus failure". Right wording: the makers leave it to the installer; one of the choices is the old value |
| 9.1 A | Gira: heat demand first "none" after the bus returns, then corrected after condition and delay | [1] | confirmed | p. 53 | The delay is optional |
| 9.1 A | Gira: valve commands start at 0 %, the watch starts anew | [1] | confirmed | p. 79, 80 | Only the command **objects** hold 0; the valve itself goes to the value chosen for the return (p. 65), which counts in the heat demand (p. 53) |
| 9.1 A | One gateway starts at a preset flow, 50 °C by factory, and adjusts with the first valve value | [2] | confirmed | p. 25, 63 | |
| 9.1 A | "Two gateways to a boiler"; the other treats an outside temperature as "sensor open" until heartbeat and value come | [3] | **corrected** | App. A, notes 7–11 and register table, PDF p. 81–82 | [3] is the boiler's own controller, no gateway. Note 11 belongs to the header, outdoor, analogue and hot-water temperatures only; the flow setpoint (register 172) and the CH demand (173) do not carry it, so nothing is said about an old setpoint or demand at power-up |
| 9.1 A | ASHRAE: fixed first setpoint, a delay before requests count (example 5 min) | [4] | confirmed | §5.1.15.2–3, PDF p. 5–7 | Said of a start of the fan or plant, not of a restart of the controller |
| 9.1 A | A field report shows the danger of judging requests right after a power cut | [5] | **corrected** | "Runaway Rogue Zone Suppression", PDF p. 12 | The air unit came back "relatively quickly"; the chillers "did not recover for several hours". The harm came in those hours without cooling, from a rule that took faulty zones' requests away, not from judging requests just after a restart |
| 9.1 T | [1] Gira row | [1] | confirmed | p. 53, 79, 80 | Left out: the choice "as before the power loss" (p. 65, 125) |
| 9.1 T | [2] Theben row (20–90 °C, 50; modes; enable off / on / as before; setpoint valid after one reception; steps of 2 K) | [2] | confirmed | p. 25, 62, 63 | |
| 9.1 T | [3] Weil-McLain row | [3] | confirmed | PDF p. 82, note 11 | For the temperatures named above only |
| 9.1 T | [4] ASHRAE row (SP0, Td = 5 min, steps every 2 min) | [4] | confirmed | PDF p. 5–7 | |
| 9.1 T | [6] Samson: error messages held back about 3 min after a restart | [6] | confirmed | p. 125 | |
| 9.1 T | [7] Bosch: no settings lost, starts by itself, only time and date | [7] | confirmed | §2.6, p. 5 | Settings, not requests: it does not bear on the question |
| 9.1 A | Layouts: nothing about an on/off boiler (8) | [1] | confirmed | [1] p. 53 | None is named; but Gira's one bit acts through a relay on a boiler's control input, so it comes near one |

## Q9.2

| Q | Finding | Source | Status | Read at | What the source says, where it differs |
|---|---|---|---|---|---|
| 9.2 A | Weather-led control: drop the room's influence, go on by the outdoor temperature | [6, 8, 9, 10] | confirmed | as in the rows | |
| 9.2 A | Some keep the last setting made at the room unit | [9, 10] | confirmed | [9] p. 54; [10] p. 58–59 | |
| 9.2 A | A fixed opening: 0–50 %, 0–100 % in steps of 10, "a set interval" | [11, 1, 12] | confirmed | [11] p. 32; [1] p. 79; [12] PDF p. 14 | |
| 9.2 A | One maker turns the floor heating up and leaves radiator valves at the last setpoint | [13] | confirmed | page 11, web | |
| 9.2 A | A boiler relay stays off by factory; "20 % on, 80 % off" for frost protection | [14] | confirmed | §3.3, §4.2, p. 7 | |
| 9.2 A | "Old" after 5 to 60 min, set by the user, at least twice the sender's interval | [1, 11] | **corrected** | [1] p. 79, 130; [11] p. 14, 32 | 5–60 min is Theben's. Gira: minutes 0–59 and seconds 10–59, so from 10 s to about 1 h, factory 10 min 10 s. Twice the interval: both |
| 9.2 A | 60 minutes [14]; 90 minutes until the alarm [13] | [13, 14] | confirmed | [14] §3.3; [13] page 11 | |
| 9.2 A | Outside the measuring range = broken or shorted | [15] | confirmed | p. 59 | |
| 9.2 A | Below 0 °F = failed, in a heating plant | [16] | confirmed | §5.21.10.8, PDF p. 25 | |
| 9.2 A | Frozen: a boiler's flow sensor "signals a constant value", no limit given | [17] | confirmed | PDF p. 43 | F.71 names the cause: sensor wrongly placed on the pipe, or defective |
| 9.2 A | Sea-water rule: 3 equal readings suspect, 5 failed; limits set locally | [18] | confirmed | Test 8, p. 19 | |
| 9.2 A | Valve position: alarm over 10 % for 90 s | [16] | confirmed | §5.21.10.7 | Of a hot-water **plant's** own valves, not of rooms' valves |
| 9.2 A | Lasting faults did more harm; violations 13–51 times (one zone), 6–39 times (four); cut by 55 to 87.5 % | [19] | confirmed | §4.3.2 | 55.1–86.4 % one zone, 70.0–87.5 % four zones |
| 9.2 A | A second paper diagnoses a failed sensor zone by zone and changes the gain (abstract) | [20] | confirmed | abstract, repository page | |
| 9.2 A | Thesis "simulates **a house** with one failed room sensor" | [39] | **corrected** | p. 7, 27, 49 (PDF p. 19, 39, 61) | "namišljenega poslovnega objekta": an imagined **office** building, 12 × 12 m |
| 9.2 A | Thesis: freezing the valve is the usual practice, fit for a short failure, unfit for "a few days or more" | [39] | confirmed | abstract; p. 1 (PDF p. 13) | |
| 9.2 A | Thesis: the room moved by several degrees even in the short term | [39] | confirmed | p. 40 (PDF p. 52) | |
| 9.2 A | Thesis: valve set by neighbours' valves, by a ratio that depends on the outdoor temperature; deviation 0.28 °C sunny, 0.18 °C shaded; the sunny room best with the neighbour of the same sun | [39] | confirmed | p. 41 (PDF p. 53) | 0.2811 and 0.1775 |
| 9.2 A | Building-analysis product: 0 to 40 °C, "changes in the value", 120 h in a week | [40] | confirmed | web page | The page prints the high limit as "[°F]: 40°C" |
| 9.2 T | [39] row | [39] | **corrected** | PDF p. 19, 25, 39 | Office building, not a house; radiators fed at 80 °C (−25 °C outside) to 40 °C (+10 °C): confirmed |
| 9.2 T | [40] row | [40] | confirmed | web page | |
| 9.2 T | [41] Reppa: one virtual sensor per zone, 2 zones, simulated | [41] | confirmed | abstract, introduction | |
| 9.2 T | [19] Xu row | [19] | confirmed | §4.1, 4.2, 4.3 | |
| 9.2 T | [20] row | [20] | confirmed | abstract only | |
| 9.2 T | [16] row (0 °F = −17.8 °C) | [16] | confirmed | §5.21.10.7–8 | |
| 9.2 T | [8] Viessmann codes | [8] | confirmed | p. 57–58 | |
| 9.2 T | [9] Buderus | [9] | confirmed | table 122, p. 54 | |
| 9.2 T | [10] Worcester | [10] | confirmed | table 24, p. 58–59 | |
| 9.2 T | [6] Samson | [6] | confirmed | §8.2, p. 126 | Left out: "switches from optimizing mode to reduced operation" |
| 9.2 T | [11] Theben EU 1 | [11] | confirmed | p. 14, 18, 32 | |
| 9.2 T | [1] Gira emergency value | [1] | confirmed | p. 51, 79–80 | |
| 9.2 T | [21] Gira drive | [21] | confirmed | p. 52, 60 | |
| 9.2 T | [12] Uponor | [12] | confirmed | PDF p. 14, 98 | |
| 9.2 T | [13] Danfoss Link | [13] | confirmed | page 11, web | |
| 9.2 T | [14] Honeywell | [14] | confirmed | §3.3, §4.2, table 4.5.2 | |
| 9.2 T | [15] Honeywell SDC | [15] | confirmed | §4.3, p. 59 | |
| 9.2 T | [17] Vaillant | [17] | confirmed | PDF p. 43 | |
| 9.2 T | [18] QARTOD | [18] | confirmed | p. 19 | Its example tolerance is 0.05° |
| 9.2 A | How sure: "five makers" drop the room influence | [6, 8, 9, 10] | **corrected** | as above | Four documents: Samson, Viessmann, Buderus, Worcester; the last two are Bosch brands with the same text |

## Q9.3

| Q | Finding | Source | Status | Read at | What the source says, where it differs |
|---|---|---|---|---|---|
| 9.3 A | No maker read stops the heating | all | confirmed | as in the rows | |
| 9.3 A | Way 1: 0 °C (Danfoss, Viessmann, tekmar, Theben's factory value) | [22, 8, 23, 2] | confirmed | as in the rows | |
| 9.3 A | Way 2: the coldest value, the design temperature, so the warmest water of the curve (Buderus, Worcester) | [9, 10] | confirmed | [9] p. 54–55, §8.1 p. 18; [10] p. 58 | "Warmest water" follows from §8.1: this value sets the end point of the curve |
| 9.3 A | Way 2 also: Remeha gives 90 °C when both sensors are missing | [24] | **corrected** | p. 19 | It is a fixed flow setpoint (way 3), no outdoor value. "bij afwezigheid van ruimte- en buitentemperatuurvoeler": where neither sensor is there; the text does not say it acts on a fault |
| 9.3 A | Way 3: Samson 50 °C, or the circuit's upper limit where lower | [6] | confirmed | §8.2, p. 126 | |
| 9.3 A | Fourth: storage heater control keeps the last effective value, stored daily; by hand if the fault lasts | [25] | confirmed | p. 10, 60 | |
| 9.3 A | Two makers end the summer switch-off | [2, 15] | confirmed | [2] p. 26; [15] p. 55 | |
| 9.3 A | Buderus: "heats, if need be, with higher temperatures and so secures the heat supply" | [26] | confirmed | table 3, p. 59 | Said for the boiler, outdoor and flow sensors alike |
| 9.3 A | Wrong value: outside the normal range, or none for 30 to 60 min | [2] | confirmed | p. 17, 30 | Range: below −40 or above 60 °C |
| 9.3 T | [22] Danfoss | [22] | confirmed | A230 p. 26; A231 p. 25–26 | |
| 9.3 T | [8] Viessmann | [8] | confirmed | p. 54 | |
| 9.3 T | [23] tekmar | [23] | confirmed | p. 30 | |
| 9.3 T | [2] Theben | [2] | confirmed | p. 17, 26, 30 | Summer mode can be set again by hand |
| 9.3 T | [9] Buderus | [9] | confirmed | p. 54–55 | |
| 9.3 T | [10] Worcester | [10] | confirmed | p. 58 | |
| 9.3 T | [6] Samson | [6] | confirmed | p. 126 | |
| 9.3 T | [24] Remeha CP010, 0–90 °C, factory 90 | [24] | confirmed | p. 19 | |
| 9.3 T | [15] Honeywell | [15] | confirmed | p. 55 | |
| 9.3 T | [25] Stiebel Eltron | [25] | confirmed | p. 10, 60 | |
| 9.3 T | [26] Buderus 4211 | [26] | confirmed | p. 59 | |
| 9.3 T | [27] Buderus RC310 | [27] | confirmed | p. 32 | |

## Q9.4

| Q | Finding | Source | Status | Read at | What the source says, where it differs |
|---|---|---|---|---|---|
| 9.4 A | Where there is a rule, the last value is first held for a short time, then a fixed temperature or no demand | [28] | **corrected** | [28] p. 60 | Only Viessmann holds the last value first (60 s). Weil-McLain may run on the last setpoint **without** an end; its heartbeat time (30–90 s) is a detection time. Buderus and Worcester simply lose the demand |
| 9.4 A | Viessmann, group: last value 60 s, then 60 °C (0–80); off by factory; frost protection under 5 °C stays | [28] | confirmed | p. 60 | |
| 9.4 A | Weil-McLain in a group: standby, or a fixed or the last known setpoint | [3] | confirmed | p. 68 | |
| 9.4 A | Weil-McLain under a building system: heartbeat 30–90 s; temperatures count as failed; demand dropped or switched on | [3] | confirmed | p. 41–42; PDF p. 82 | |
| 9.4 A | Worcester/Buderus: no heat demand, no heating | [10] | confirmed | table 24, p. 58 | |
| 9.4 A | OpenTherm: at least every second; after 1 min "communications fault" | [29] | confirmed | p. 10, 19 | 1 s + 15 % |
| 9.4 A | OpenTherm: a short circuit counts as a **full** heat demand within 15 s | [29] | **corrected** | §3.5, p. 17 | "a heat demand"; "full" is not in the text |
| 9.4 A | OpenTherm: no action of the boiler is named when frames stop with the line in its normal state | [29] | **corrected** | §3.5, p. 17, with §3.2.2.1, p. 14 | In the allowed software detection a short circuit **is** "a low-voltage state (Vlow) with no valid communications frame for at least 5 seconds", and Vlow is the line's idle state (p. 14). So a master gone silent on an idle line can be taken for a heat demand after 5 to 15 s (this check's reading of the two places together) |
| 9.4 A | Buderus EMS, service handbook: "es findet kein Heizbetrieb statt" | [42] | confirmed | PDF p. 74 | |
| 9.4 A | Baxi: E83–E87, H.00.81; nothing on whether the boiler stops | [43] | confirmed | web page | |
| 9.4 A | Remeha F203, check the connection; nothing on the boiler | [44] | confirmed | §7.1, web | |
| 9.4 A | Honeywell T4R: 0 = off, 1 = 20 % on / 80 % off | [45] | confirmed | table, setting 9:LC | |
| 9.4 A | A watchdog in the building's control; back to the original logic | [30] | confirmed | §4.4, web | |
| 9.4 T | [30] Lin row | [30] | confirmed | §4.4, web | The file on disk under its name is a web page; read at mdpi.com |
| 9.4 T | [5] says a design for "safe and resilient" control exists **in [30] and a sister paper** | [5] | **corrected** | "Background/Approach", PDF p. 2–3 | "In addition to" those two papers the team "detailed communication architecture design"; where it is published is not said |
| 9.4 T | [28] row | [28] | confirmed | p. 60 | |
| 9.4 T | [3] row, the system pump too | [3] | confirmed | p. 41–42, 68–69; notes 7, 11 | |
| 9.4 T | [10] row | [10] | confirmed | p. 58 | |
| 9.4 T | [29] row | [29] | confirmed | p. 10, 17, 19 | See the two corrections above |
| 9.4 T | [14] row | [14] | confirmed | §3.3, §4.2 | |
| 9.4 T | [42] row | [42] | confirmed | PDF p. 74 | |
| 9.4 T | [43] row | [43] | confirmed | web page | |
| 9.4 T | [44] row | [44] | confirmed | web page | |
| 9.4 T | [45] row | [45] | confirmed | 2-page guide | |
| 9.4 A | Pergantis: network failures as steady work, no fallback given (§6.1) | arXiv 2402.07032 | confirmed | **§6.3** "Deployment labor", at ar5iv | A task in a list of labour per home; the page is 6.3, not 6.1 |

## Q9.5

| Q | Finding | Source | Status | Read at | What the source says, where it differs |
|---|---|---|---|---|---|
| 9.5 A | Mixing valve closes: Danfoss, Viessmann, "safety function" | [22, 8] | confirmed | A230 p. 26, A231 p. 25; [8] p. 54–55; ECL 110 p. 38 | "Safety function" is Danfoss's word only |
| 9.5 A | Opens fully: Buderus | [9] | confirmed | p. 54 | |
| 9.5 A | Goes to 30 %: Samson | [6] | confirmed | p. 126 | |
| 9.5 A | Fixed output while there is a call: tekmar | [23] | confirmed | p. 30 | |
| 9.5 A | Column "What it protects" (the floor / the heat supply) | [22, 8, 9] | **not supported** | as above | None of these places says what is protected; it is the file's own inference and is not marked so. Nearest: Buderus's older 4211, "stellt so die Wärmeversorgung sicher" [26] p. 59 |
| 9.5 A | Two empty houses of about 123 m² in Poland; the table's hours and temperatures | [46] | confirmed | tables 1–2, §3.4, 3.5, 6, web | §3.2 gives the resilience threshold as 18 °C |
| 9.5 A | A house gets cold in hours to days, "by its weight and insulation" | [46, 47] | **corrected** | [46] §4, 6 | The masonry house has **no floor insulation**; the authors: the contrast is "driven more by ground coupling". So its slow cooling is not that of a masonry house as such |
| 9.5 A | Simulated 120 m² house, down to −13 °C: hours; one to two days; about a week | [47] | confirmed | the page | End-of-terrace, solid construction, sun, people and appliances still warming it |
| 9.5 A | Patent: "fail safe position … minimum temperature water"; hot is not; no word on cold or frost | [48] | confirmed | both parts of the page text | A patent's statement, as the file says. The file read two thirds; the rest holds no word on frost either |
| 9.5 A | German trade article: valves closed without power are the usual choice for floors; open ones for frost protection | [49] | confirmed | web page | |
| 9.5 A | 447 radiator burns 2013–2019; eight deaths, all 55 or older; 43 °C for new radiators in hospitals, schools, care homes | [50] | confirmed | PMC page | The authors add that people with impaired feeling still burn at 43 °C |
| 9.5 A | Before the first valve position: preset flow 50 °C, limit 70 °C; floor and radiators not told apart | [2] | confirmed | p. 25, 63 | But each of its two circuits has its own set of these values |
| 9.5 A | Wolf: without a safety thermostat a mixer's fault can bring very high temperatures and cracks | [31] | confirmed | p. 8 | |
| 9.5 A | "The makers put the floor's last protection in a separate thermostat that stops the pump" | [31] | **corrected** | p. 8 | One maker. And stopping the mixer pump alone is enough only with an injection circuit; else Wolf demands a valve closed without power in front of that pump, or that the thermostat locks the boiler |
| 9.5 A | Theben: floor limit is "keine Sicherheits-Temperaturbegrenzungsfunktion" | [11] | confirmed | p. 33 | |
| 9.5 A | WHO: strong recommendation, 18 °C "safe and well-balanced"; no time given | [32] | confirmed | PDF p. 19, 54 | "has been proposed as"; more than 18 °C may be needed for old, young and ill people |
| 9.5 A | A closed valve without power can let the pipe freeze | [21] | confirmed | p. 52 | |
| 9.5 A | "In a **hospital's** air system" a rule took away the requests; more than 30 zones on 22 August 2025; each lowered the supply; rule removed everywhere | [5] | **corrected** | PDF p. 12 | "a large AHU serving over 50 zones" in one of the three medical sites; which, is not said. The supply is the duct **pressure**. Common reason: no cooling for hours, all dampers open. The rest: confirmed |
| 9.5 A | A single faulty zone can drive the supply to its limit | [5] | confirmed | PDF p. 2 | |
| 9.5 T | [5] row, "hospital" | [5] | **corrected** | PDF p. 12 | As above |
| 9.5 T | [32] row | [32] | confirmed | PDF p. 19, 53–56 | |
| 9.5 T | [6, 8, 9, 22, 23] row | same | confirmed | as above | |
| 9.5 T | [31] row | [31] | confirmed | p. 8 | |
| 9.5 T | [2, 11, 21] row | same | confirmed | as above | |
| 9.5 T | [46] row: "two outages of 6 and 9 days" | [46] | **corrected** | §2.1.2, 6, web | 28 December–2 January and 14–22 February are the campaigns' dates; the text calls the second a "7-day heating outage" and gives no exact hours |
| 9.5 T | [47] row | [47] | confirmed | the page | |
| 9.5 T | [48] row | [48] | confirmed | web page | |
| 9.5 T | [49] row | [49] | confirmed | web page | |
| 9.5 T | [50] row | [50] | confirmed | web page | |

## Q9.6, and claims in the list of further questions

| Q | Finding | Source | Status | Read at | What the source says, where it differs |
|---|---|---|---|---|---|
| 9.6 A | The enable bit after the gateway's restart: off, on, as before | [2] | confirmed | p. 25 | |
| 9.6 A | Demand 0 = standby; "mode off" only for service or the season's end | [3] | confirmed | notes 8, 10, PDF p. 82 | |
| 9.6 A | Dutch boiler: own curve only with an on/off thermostat | [33] | confirmed | §7.6, p. 57 | |
| 9.6 A | Two masters for one circuit: "can no longer work correctly" | [10] | confirmed | A18/825, p. 59 | "Depending on the heating programs set" |
| 9.6 A | By hand: pumps on, 60 to 90 °C | [26] | confirmed | p. 60–61 | |
| 9.6 A | Brötje ignores all other requests | [34] | confirmed | §5.2.10, p. 22 | |
| 9.6 A | Siemens: upper flow limits as the demand, both pumps on, mixers without power | [35] | confirmed | §3.5, p. 45 | Left out: the limit on the boiler's highest temperature no longer acts |
| 9.6 A | Bosch points to the mixer's hand mode | [36] | confirmed | §7.3, PDF p. 21 (printed 20) | |
| 9.6 A | "In all of these a person must set the floor's mixer" | [26, 34, 35, 36] | **corrected** | as above | Buderus, Siemens and Bosch say so; Brötje's section says nothing of a mixer |
| 9.6 A | Intergas: "thermostat not connected or defective" is a cause of no heating, "so there a silent thermostat means no heat" | [37] | **corrected** | §8.2.1 and 8.2.3, PDF p. 72 | The same page names a thermostat "defect of kort gesloten" as a cause of heating that stays on unwanted |
| 9.6 T | [2] row | [2] | confirmed | p. 25 | |
| 9.6 T | [3] row | [3] | confirmed | PDF p. 82 | |
| 9.6 T | [33] row | [33] | confirmed | p. 57 | |
| 9.6 T | [10] row | [10] | confirmed | p. 59 | |
| 9.6 T | [26] row | [26] | confirmed | p. 60–61 | |
| 9.6 T | [34] row | [34] | confirmed | p. 22 | |
| 9.6 T | [35] row | [35] | confirmed | p. 45 | |
| 9.6 T | [36] row | [36] | confirmed | PDF p. 21 | |
| list 2 | Gira counts a room on its emergency value in the demand | [1] | confirmed | p. 79 | |
| list 3 | A fault ends with the first good value | [1, 2, 14] | **corrected** | [1] p. 79–80; [14] §3.3; [2] p. 17, 30 | [1] and [14] say so; [2] does not say when its fault ends |
| list 3 | Lin gives the original value back once the fault is mended | [30] | confirmed | §2.5, web | For the rogue-zone algorithm |
| list 4 | Vaillant lowers the emergency temperature so that people notice (heat pump) | [38] | confirmed | PDF p. 14 | Factory 25 °C |
| list 6 | Theben has a third value when valve command and outdoor temperature both fail | [11] | confirmed | p. 32 | |

## "How sure", per question

| Q | The file's word | This check | Why |
|---|---|---|---|
| 9.1 | weak; "the makers point one way" | weak; and they do **not** point one way | Gira and Theben both offer the old value as a choice |
| 9.2 | fair for dropping the room influence (five makers) | fair | Four documents of three houses, all stated |
| 9.2 | weak for the opening | weak | |
| 9.2 | weak for the frozen valve | weak | One simulation of an imagined office building |
| 9.2 | none for the time of a steady reading | none | |
| 9.3 | fair, "two camps" | fair | Three camps by the file's own list: 0 °C, coldest value, fixed flow |
| 9.4 | weak to fair | weak | The opening rule rests on one maker, and OpenTherm's text can mean the contrary: silence taken for a heat demand |
| 9.5 | none for the question | none | |
| 9.5 | weak for the makers' habits | weak | What each habit protects is inferred |
| 9.5 | fair for the cooling times | fair for light and for poorly insulated houses, weak for heavy ones | The one heavy house measured stands on uninsulated ground |
| 9.6 | weak; none for the order | the same | |

## What an answer leaves out

- **9.1** Gira can bring the valve back to its position before the power loss (p. 65), and that position
  counts in the heat demand (p. 53): an old request can come back by this way.
- **9.2** The Ljubljana thesis lists what is still to be tried (p. 50): whether its way stands a change of
  the heating water's temperature, and rooms used at different hours. For water that changes with who
  asks, this is the weak point of judging a room by its neighbours.
- **9.4** OpenTherm: silence on an idle line may be read as a heat demand (above). It matters for an
  outside control that stops without a word.
- **9.5** Buderus warns that by hand the mixer must not be closed fully, so that the water does not freeze
  ([26] p. 61): the cold side, from a maker, for the very valve in question.
- **9.5** Casillas et al. name the remedy: a limit on how many rooms may be ignored at once, and an alarm
  for each ([5], discussion).
- **9.5** The fact sheet: in an old house pipes may freeze "after just a few days" [47].
- **9.5** Wolf: the safety thermostat must lock the boiler or a valve, not the pump alone [31].
- **9.6** Siemens by hand: the limit on the boiler's highest temperature and the return protection are off
  ([35] p. 45).

## Sources

Local files are in `research/literature/` unless noted; all are for own study only unless a licence
is given.

1. Gira, *Heizungsaktor 6fach REG, Best.-Nr. 2158 00, Produktdokumentation*, 23.01.2015.
   `Gira_KNX_Heizungsaktor_21583110_Handbuch.pdf` (saved by another agent today; address in its file). © Gira.
2. Theben, *KNX-OT Gateway S, 8559201*, May 2015. `Theben_KNX_OTBox_S_Handbuch.pdf` (saved by another
   agent today). © Theben.
3. Weil-McLain, *NURO boiler controller, advanced manual*, SVF-725-3000, 2023.
   `2023_Weil-McLain_NURO_boiler_controller_advanced_manual_SVF-725-3000.pdf`. © WM Technologies.
4. ASHRAE, *Addendum t to Guideline 36-2021*, 2024. `2024_ASHRAE_Guideline_36-2021_Addendum_t.pdf`. © ASHRAE.
5. Casillas, House, Lin, Huang, Granderson (LBNL), Guymon, Carter (ENFRA), *Safe Enough for the Cath
   Lab: EMIS-Based ASHRAE Guideline 36 Reset Control with Rogue Zone Suppression in Hospitals*, ACEEE
   Summer Study 2026. `2026_ACEEE_SSB26_G36_reset_rogue_zone_suppression_hospitals.pdf` (saved by
   another agent today). © ACEEE.
6. Samson, *TROVIS 5579, Mounting and Operating Instructions*, EB 5579 EN, September 2010.
   `Samson_TROVIS_5579_EB5579EN.pdf` (saved by another agent today). © Samson.
7. Bosch, *CR 400 / CW 400 / CW 800*, 6 720 820 871, 2016. `Bosch_CR400_CW400_CW800_operating_manual_AU.pdf`.
8. Viessmann, *Vitotronic 200-H HK1B, HK3B, Montage- und Serviceanleitung*, 5727230, 10/2019.
   `i28-outdoor/viessmann-vitotronic200h/serviceanleitung-vitotronic200h-hk1b-hk3b.pdf`.
9. Buderus, *Logamatic 4321/4322 Serviceanleitung*, 6 720 803 705, 2012.
   `2012_Buderus_Logamatic_4321-4322_Serviceanleitung_6720803705.pdf`.
10. Worcester Bosch, *GB162-50/65/80/100 installation and servicing instructions*, 6720813171, 2015.
    `Worcester_Bosch_6720813171_installation_servicing.pdf`.
11. Theben, *KNX Handbuch EU 1 KNX, EU 1 S RF KNX*, 2022.
    `2022_Theben_EU_1_KNX_heating_actuator_Handbuch.pdf`.
12. Uponor, *Smatrix Wave Pulse, installation and operation manual*, 1095344 v2, 06/2020,
    https://brandportal.uponor.com/m/802baa60a5b3ed2/original/IOM-Smatrix-Wave-PULSE-EN-1095344-v2-202006.pdf.
    `2020_Uponor_Smatrix_Wave_Pulse_IOM_1095344_v2.pdf`. © Uponor.
13. Danfoss, *Danfoss Link user manual*, page 11, https://www.manualslib.com/manual/1578027/Danfoss-Link.html?page=11
    (web page, not kept). © Danfoss.
14. Honeywell, *CM921 / CM927 installation guide* (with the BDR91 relay box),
    https://cdn.shopify.com/s/files/1/1151/3080/files/CM921_927_-Installation-Guide_1.pdf.
    `Honeywell_CM921_927_wireless_programmable_thermostat_installation_guide.pdf`. The BDR91's own
    leaflet says the same of the red light: https://manualslib.com/manual/1410457/Honeywell-Bdr91.html?page=11.
15. Honeywell, *SDC / DHC operating instructions*, EN2H-0220GE51, 2008.
    `2008_Honeywell_SDC_DHC_heating_controller_EN2H-0220GE51.pdf`.
16. ASHRAE, *Addendum y to Guideline 36-2018*, 2021. `2021_ASHRAE_Guideline_36-2018_Addendum_y.pdf`.
17. Vaillant, *ecoTEC plus VU ..6/6-5 OVZ*, 0020238195_08, 2021.
    `2021_Vaillant_ecoTEC_plus_VU_6-6-5_OVZ_installation_maintenance_0020238195_08.pdf`.
18. U.S. IOOS (NOAA), *QARTOD temperature and salinity manual* v2.1, 2020.
    `2020_QARTOD_temperature_salinity_manual_v2.1.pdf`.
19. Xu, Fu, Wang, O'Neill, Zhu, *Learning-based Framework for Sensor Fault-Tolerant Building HVAC
    Control with Model-assisted Learning*, BuildSys 2021, https://arxiv.org/abs/2106.14144.
    `2021_Xu_Fu_Wang_ONeill_Zhu_Sensor_fault-tolerant_HVAC_control_BuildSys.pdf`. © ACM.
20. Papadopoulos, Reppa, Polycarpou, Panayiotou, *Distributed Design of Sensor Fault-Tolerant Control
    for Preserving Comfortable Indoor Conditions in Buildings*, IFAC-PapersOnLine 51-24 (2018)
    688–695, doi:10.1016/j.ifacol.2018.09.650. Abstract only,
    https://repository.tudelft.nl/record/uuid:790b0e84-7505-402e-bb4a-c41b1a4d23d1.
21. Gira, *KNX Stellantrieb 3, Best.-Nr. 2176 00, Produktdokumentation*, 10.10.2017,
    https://partner.gira.com/data3/21763210.pdf. `Gira_KNX_heating_actuator_21763210.pdf`. © Gira.
22. Danfoss, *ECL Comfort 210/296/310, A230* (2022) and *A231/A331* (2021).
    `i28-valve/danfoss/ecl210-310-a230-operating-AQ163786479450en.pdf`,
    `2021_Danfoss_ECL_Comfort_210-296-310_A231-A331_operating_guide.pdf`. The ECL 110 (p. 38) also
    closes the valve.
23. tekmar, *Universal Reset Module 422*, D 422, 08/2007. `tekmar_422_House_Control_installation_manual.pdf`
    (saved by another agent today). © tekmar.
24. Remeha, *Servicehandleiding Tzerra Ace*, 7680249 v.05, 2021. `2021_Remeha_Tzerra_Ace_Servicehandleiding_NL.pdf`.
25. Stiebel Eltron, *EAC 5 charge controller*, 2020. `2020_Stiebel_Eltron_EAC_5_charge_controller_operation_installation.pdf`.
26. Buderus, *Logamatic 4211 Bedienungsanleitung*, 63019672, 2003.
    `2003_Buderus_Logamatic_4211_Bedienungsanleitung_63019672.pdf`.
27. Buderus, *Logamatic RC310 Installationsanleitung*, 6720864703, 2016.
    `i28-valve/buderus/rc310-installation-fachmann.pdf`.
28. Viessmann, *Vitodens 200-W B2HE Service*, 6167 813-04, 2021.
    `2021_Viessmann_Vitodens_200-W_B2HE_service_manual_6167813.pdf`.
29. OpenTherm Association, *OpenTherm Protocol Specification* v2.2, 2003.
    `2003_OpenTherm_Protocol_Specification_v2.2.pdf`.
30. Lin, Pritoni, Chen, Granderson, *Development and Implementation of Fault-Correction Algorithms in
    Fault Detection and Diagnostics Tools*, Energies 13 (2020) 2598, doi:10.3390/en13102598, CC BY 4.0
    (licence not checked in the text). Not kept: the PDF address gave an error page.
31. Wolf, *Mischermodul MM*, 3061590_0809, 2009. `i28-valve/wolf/wolf-mm-anleitung-2009.pdf`.
32. World Health Organization, *WHO Housing and health guidelines*, 2018,
    https://iris.who.int/server/api/core/bitstreams/be014865-921a-482c-89e4-9191c7476e13/content.
    `2018_WHO_Housing_and_health_guidelines.pdf`. © WHO; licence not checked.
33. Intergas, *Kombi Kompakt HReco installatievoorschrift*, 88399809, 2018.
    `2018_Intergas_HReco_Installatievoorschrift_88399809.pdf` (saved by another agent today).
34. Brötje, *SGB 125–300 i Bedienungsanleitung*, 7703250-03, 2019. `Broetje_SGB_125-300_i_Installation_Service.pdf`.
35. Siemens (Landis & Staefa), *RVA63.242 Basisdokumentation*, CE1P2373D, 2000.
    `i28-outdoor/siemens-rva63/rva63.242-bedienungsanleitung.pdf`.
36. Bosch, *mixer module installation instructions* (file name MM200, footer HSM2), 6721821629, 03/2024. `Bosch_MM200_Installationsanleitung.pdf`
    (saved by another agent today).
37. Intergas, *Xtreme installatievoorschrift*, 84004408, 2022, §8.2.1, PDF p. 72.
    `2022_Intergas_Xtreme_Installatievoorschrift_84004408.pdf` (saved by another agent today).
38. Vaillant, *sensoCOMFORT VRC 720/3*, 0020334315_06, 2026, "Temperatur Notbetrieb", PDF p. 14.
    `2026_Vaillant_sensoCOMFORT_VRC_720-3_Betriebs-_und_Installationsanleitung_0020334315_06.pdf`.

**New, second round:**

39. Nikolovski, *Programski modul za optimizacijo vodenja ogrevanja v primeru izpadov temperaturnih
    senzorjev* (heating control when temperature sensors fail), diploma thesis, University of
    Ljubljana, Faculty of Electrical Engineering, 2015, http://hdl.handle.net/20.500.12556/RUL-30720.
    `2015_Nikolovski_heating_control_temperature_sensor_failure_Ljubljana.pdf`.
40. CopperTree Analytics, *Zone Air Temperature sensor may be faulty*,
    https://support.coppertreeanalytics.com/?p=239 (web page, not kept).
41. Reppa, Papadopoulos, Polycarpou, Panayiotou, *A Distributed Virtual Sensor Scheme for Smart
    Buildings based on Adaptive Approximation*, 2014, https://zenodo.org/record/1256745.
    `2014_Reppa_Papadopoulos_Polycarpou_Panayiotou_virtual_sensor_HVAC_WCCI.pdf`.
42. Buderus, *Logamatic EMS und EMS plus, Servicehandbuch*, 8737803973 (50), 2017/08.
    `Buderus_EMS_plus_Servicehandbuch.pdf` (already in the folder, saved by another agent).
43. Baxi, *Error codes*, https://baxi.co.uk/trade/technical-support/error-codes (web page, not kept).
44. Remeha, *iSense* manual, page 25, https://www.manualslib.com/manual/731540/Remeha-I-Sense.html?page=25
    (web page, not kept).
45. Honeywell, *T4R wireless installation guide*, 2016,
    https://www.tlc-direct.co.uk/Technical/DataSheets/Honeywell_Lyric/Honewell%20T4R%20wireless%20Installation%20Guide.pdf.
    `2018_Honeywell_T4R_wireless_installation_guide.pdf` (the file name's year is wrong: it is © 2016).
46. Gortych, Kuczyński, *Winter Thermal Resilience of Lightweight and Ground-Coupled Mediumweight
    Buildings: An Experimental Study During Heating Outages*, Energies 18 (2025) 4022,
    https://www.mdpi.com/1996-1073/18/15/4022. Not kept: read on the web.
47. Passive House Institute / iPHA, *outPHit: Passive House and EnerPHit in the energy crisis*, fact
    sheet 2023/29. `PHI_outPHit_fact_sheet_29_passive_house_energy_crisis.pdf`.
48. US patent 5,556,027, https://patents.google.com/patent/US5556027A/en (web page, not kept).
49. 42watt, *Stellmotor Fußbodenheizung*, https://42watt.de/magazin/stellmotor-fussbodenheizung (web
    page, not kept).
50. Brewer, Mabvuure, Pinto-Lopes, El-Muttardi, *Epidemiology and Outcomes of Radiator Burns at a High
    Throughput Burns Centre*, Annals of Burns and Fire Disasters 34 (2021) 125–134,
    https://pmc.ncbi.nlm.nih.gov/articles/PMC8396153. Not kept: read on the web.
