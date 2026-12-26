# 14. OpenTherm

Questions: Q11.1 to Q11.8 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

Checked 2026-12-24. Every row (67) and every claim of the answers, plus the claims of the list "Questions
the publications ask" that say more than a row. PDFs were read with `pdftotext`; page numbers are the printed
ones, with the PDF page where it differs. Web pages were read through the page tool, which gives pieces of
up to 125 characters: marked (web).

## Counts

| Status | Rows of the tables | Claims of the answers and of the list of questions | Together |
|---|---|---|---|
| confirmed | 65 | 21 | 86 |
| corrected | 2 | 11 | 13 |
| not supported | 0 | 2 | 2 |
| not openable | 0 | 0 | 0 |
| second-hand only | 0 | 0 | 0 |
| **checked** | **67** | **34** | **101** |

The rows are good: numbers, units and conditions fit nearly everywhere. The faults are in the **answers**,
which say more than the rows below them.

---

## Q11.1

| Finding | Source | Status | Read at | What the source says, where not simply confirmed |
|---|---|---|---|---|
| No rate, step or settling time; 0 to 100 °C; "only needs to control to the value" | 1 | confirmed | §5.3.1, p. 24 | |
| Throttles at the setpoint, off at setpoint +5 °C, 10 min block on a too fast rise | 2 | confirmed | p. 14 (PDF 16) | The 10 min block also comes at too little flow, ΔT ≥ 50 °C |
| The same +5 °C and 10 min; three gradients | 3 | confirmed | p. 6, p. 27 codes 33 to 35 | |
| Power raised slowly, lowered at the setpoint; least off time 5 min (0 to 15) | 4, 5 | confirmed | [4] pp. 59, 60; [5] pp. 53, 54 | |
| Ignition ramp 180 s (0 to 840), time between ignitions 180 s (0 to 600) | 6 | confirmed | p. 78, t5, t6 | The page prints the delivered value as "18", range "0 - 600 seconds (step 10 sec)". 180 s is the reading 18 × 10 s, not a printed number |
| Integral threshold 50 K·min (5 to 255), higher is later | 11 | confirmed | p. 42 | Works only with 1606.0 = 1, which is the delivered setting |
| "CH setpoint change limit" Off, 0.1 / 0.2 / 0.5 / 1 / 2 °F/s | 7 | confirmed | p. 26 | Conversion redone: 0.056 to 1.11 K/s |
| Need-driven setpoint in 2 K steps; delay none or 1 to 30 min | 8 | confirmed | pp. 26, 63 | |
| Rise limit 5 K/min (0 to 15), both circuits, only the rise | 24 | confirmed | pp. 16, 49 | |
| Band 1.6 K (1.0 to 2.0); after 10 min (2 to 15) without the right movement of the room, 1 K | 28 | confirmed | pp. 20, 21 | |
| Flash memory; a new value only beyond a tolerance of 1 °C | 27 | confirmed | (web) | Wording exact: "Some boilers might write setpoint temperature into the Flash memory." |
| Below the lowest value or the water's temperature the pump runs with no flame; brief flames, water to 40 °C, until 25 to 33 | 9 | confirmed | issue text, 2026-01-11 | |
| Setpoint 38.1, water 45, enable on, no flame: about 125 W; off: 12 W some 15 min later | 10 | confirmed | issue text, 2026-09-19 | |
| *Answer:* the protocol asks nothing about rate or step; the controller "does not need to know how" | 1 | confirmed | p. 24 | "the master does not need to know how the slave is controlling the supply" |
| *Answer:* the boiler "stops a few degrees above it" [2, 3, 4, 5, 6] | 2 to 6 | **corrected** | as above | Only [2] and [3], two manuals of **one** maker (Remeha), say +5 °C. Intergas only: "omdat de gevraagde temperatuur is bereikt" ([5] p. 6). Immergas gives no such value. Viessmann [11] stops by an integral |
| *Answer:* the boiler "waits before it lights again" [2 to 6] | 2 to 6 | confirmed | as above | A time is given only by Intergas and Immergas; Remeha's manuals only name an anti-cycling state ([2] p. 61, [3] p. 27) |
| *Answer:* Viessmann's room correction "moves it by 1 K each 10 minutes as delivered", one of three controllers that "slow themselves" | 28 | **corrected** | p. 21 | Only if the room has **not** moved the right way within the 10 min: "has not increased during the I-time, the set flow temperature is increased by 1 K". The band part follows the room at once, with no limit. It is no limit on the setpoint's speed; two controllers [8, 24] slow themselves, not three |
| *Answer:* one maker limits the setpoint's own speed, "bumps", "overreactions" | 7 | confirmed | p. 26 | |
| *Answer:* pump without flame as long as the enable bit is on | 9, 10 | confirmed | issue texts | [10]: the pump then still ran on for up to about 15 min after the bit went off |

## Q11.2

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| Reaction to an OpenTherm thermostat 0 / 1 / 2, 1 as delivered, 30 °C; highest flow 90 (10 to 90) | 4 | confirmed | p. 59 | |
| The same with parameter E, 30 (10 to 60); choice 3 delivered on the 36; the display's temperature is the maximum | 5 | confirmed | pp. 6, 53 | |
| t0 25 (20 to 50), t1 85; OpenTherm not named | 6 | confirmed | p. 78 | Least t1 is t0 + 5 |
| The zone 1 setpoint limits what the cascade controller asks; min and max interact | 12 | confirmed | pp. 60, 62 | Said of Immergas's own cascade controller on its bus, **not** of an OpenTherm setpoint. It also cuts the hot-water request |
| Boiler setpoint limited by "Setpoint min" and "max"; a lower switch-on threshold is raised | 13 | confirmed | pp. 200, 201 (web) | |
| 90 °C "or obtained from the boiler" | 14 | confirmed | p. 1, category 3 | |
| Answers to a write; "may be modified by the slave in some circumstances" | 1 | confirmed | §4.4.2, p. 21 | |
| Setpoint 60, water 39, boiler off; the user thinks min and max do not apply | 15 | **corrected** | posts 143 to 145, 2022-11-20 (web) | The reply (post 144) is left out: "heating demand is below boiler's minimum output power (for remeha quinta 45 pro its 8 kw". It is a boiler cycling at too small a load, no sign of one that ignores a setpoint |
| Some boilers need certain messages at initialisation | 16 | confirmed | `opentherm.mdx`, line 68 | |
| *Answer:* raises: "Intergas answers a request below 30 °C with 30 °C, as delivered [4, 5]" | 4, 5 | **corrected** | [4] p. 59; [5] p. 53 | On the HReco only the 24 and 30. The 36 is delivered on choice 3: "Load Control actief" |
| *Answer:* ignores, or answers always with the highest flow | 4, 5 | confirmed | as above | |
| *Answer:* clips: "the boiler's own maximum applies above the controller's value [2, 4, 5, 6, 12, 13]" | 2, 4, 5, 6, 12, 13 | **corrected** | as named | Said of an OpenTherm setpoint only by [5] p. 6: "Voor de laatste twee situaties geldt echter als maximum de op het display ingestelde temperatuur". [2] p. 62, [4] and [6] only have a highest-flow setting; [12] speaks of its cascade controller; [13] of the boiler's setpoint in general. The rest is inference |
| *Answer:* the protocol allows the boiler "to answer Data-Invalid or Unknown-DataID" | 1 | **corrected** | §5.2, p. 23 | True of writes in general, not of circuit 1's setpoint: for ID 1 the slave "Must respond with WRITE_ACK". ID 8 is not on the mandatory list and may be answered so |
| *Layouts:* a floor asking for less than the lowest value gets the lowest value | 4, 5 | confirmed | as above | With choice 1 only; with 0 it gets nothing, with 2 the highest |

## Q11.3

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| Intergas: own curve only with an on/off thermostat, not active with OpenTherm | 4, 5 | confirmed | [4] pp. 25, 61; [5] p. 57 | |
| Remeha: internal curve with an on/off thermostat; with OpenTherm the curve is set on the controller | 2 | confirmed | p. 40 (PDF 42) | It does not say outright that the boiler's curve is off with OpenTherm |
| Immergas Omnia: the outdoor probe always operates; curve by the control's position | 6 | confirmed | pp. 23, 53 | |
| Immergas Pro: heating request type "room thermostat setpoint" with OpenTherm | 12 | confirmed | pp. 46 to 50 | Page 60 adds that this is the **delivered** value ("valore di default") |
| Baxi CSIi P10: 00, 02, 03 | 17 | confirmed | p. 37 | 00 is delivered |
| Baxi Luna P10: 00 to 03, 01 the highest | 25 | confirmed | p. 36 | |
| Remeha Tzerra: flow setpoint adjusted automatically; CP240 = 3 | 3 | confirmed | pp. 11, 22 | |
| On/off thermostat has priority over the OpenTherm one | 4 | confirmed | p. 24 | |
| *Answer:* Immergas lowers the *highest* flow, an outside setpoint above it "would be clipped"; its own remote control, not OpenTherm | 6 | confirmed | p. 23 | The clipping is the author's inference, worded as one |
| *Answer:* on three boilers a parameter decides whose setpoint counts | 12, 17, 25 | confirmed | as above | As delivered all three already take the remote's |
| *Answer:* "Limits stay in force in every case (Q11.2)" | – | **not supported** | – | Only [5] says it of an OpenTherm setpoint (see Q11.2). No source says "in every case" |

## Q11.4

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| AD290: greatest demand; +10 °C (0 to 20) slowly, valve fully open and not reached; priority none; limits 0 to 100 °C; OpenTherm 3.0 | 18 | confirmed | pp. 7, 10, 19, 20, 22, 23 | |
| c-Mix: greatest demand; 20 °C as delivered (0 to 20) | 26 | confirmed | pp. 5, 20 | |
| Baxi Luna P10 = 03: the higher of the two requests | 25 | confirmed | p. 36 | Two **sources of a request** (remote, room thermostat), not two circuits; delivered 00 |
| Viessmann controller: two curves, two setpoints, times on both; joining not stated | 28 | confirmed | pp. 9, 19, 23 | |
| Siemens LMS14: highest value becomes the common setpoint; hot water first, may be lower | 13 | confirmed | p. 262 (web) | "…the highest temperature value called for becomes the common flow temperature setpoint." |
| Baxi CSIi P10 = 03: the higher of two | 17 | confirmed | p. 37 | As the Luna: request sources, delivered 00 |
| Buderus: "common maximum of all heating circuits", said of function H | 19 | confirmed | p. 24 | |
| Viessmann: 8 K (0 to 40) on the highest flow setpoint | 21 | confirmed | p. 40 | |
| Siemens RVS46: mixing valve boost 5 °C (0 to 50) | 20 | confirmed | pp. 43, 44, 74 | |
| Intergas LT/HT: alternately; two-way kit gives the radiators the floor's water | 4, 5 | confirmed | [4] p. 18; [5] p. 19 | |
| *Answer:* the specification is silent on how they combine | 1 | confirmed | pp. 23 to 25, whole text searched for CH2 | |
| *Answer:* "Siemens, Baxi and Buderus name the highest value too" for joining **circuits** | 13, 17, 19, 25 | **corrected** | as above | True of Siemens. Baxi: the higher of a remote's and a room thermostat's request, only when P10 is changed to 03. Buderus: a **mixer behind a solar buffer** holds the highest circuit setpoint, not the boiler. Viessmann [21] does belong here |
| *Answer:* margins 5 K, 8 K, up to 10 K (20 K c-Mix) | 18, 20, 21, 26 | confirmed | as above | |
| *Answer:* a boiler that heats the circuits in turn | 4, 5 | confirmed | as above | |
| *Answer:* none describes a boiler that receives ID 1 **and** ID 8; the AD290 sends the boiler one setpoint | 18 | confirmed | pp. 7, 12, 13 | "One setpoint" is inferred from "controls the initial boiler temperature"; the manual names no IDs |

## Q11.5

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| ID 0 bits 0 and 4; CH enable has priority; nothing on bit 4 beside bit 0 | 1 | confirmed | pp. 23, 24 | |
| Theben: an enable object for each circuit; the same ID for both in its table | 8 | confirmed | pp. 25, 61 | |
| Siemens: circuit 1 off only when circuit 2 is off or absent | 24 | confirmed | p. 33 | |
| Tasmota: setpoint 2 sent only while circuit 2 is enabled; "Refer to your boiler manual" | 27 | confirmed | (web) | |
| AD290: the pump runs when its circuit has a demand | 18 | confirmed | p. 14 | |
| ESPHome: the enable switch must turn heating off where the setpoint cannot be 0; also CH2 | 16 | confirmed | `opentherm.mdx`, lines 262 to 268 | |
| Enable left on keeps the pump running | 10 | confirmed | issue text | |
| *Answer:* nothing found; not repeated for circuit 2; controllers treat them as independent | 1, 8, 18 | confirmed | as above | [18] speaks of the circuits' control ("independently of each other", p. 6), not of the bits |

## Q11.6

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| ID 3 bit 5; all flags must be supported; exchange recommended before control and status | 1 | confirmed | pp. 23, 25 | |
| Siemens: circuit 2's settings only if present and supported | 24 | confirmed | p. 33 | |
| OTGateway: makers use CH2 differently; three choices | 29 | confirmed | (web) | Exact: "manufacturers use CH2 differently, so there is no single practical behavior across models." |
| AD290: detection by "Save config"; sensors for mixed and direct; ± 1 minute | 18 | confirmed | pp. 7, 10, 16, 21 | |
| Immergas Pro: safety thermostat in series with the zone's pump | 12 | confirmed | p. 45 | |
| Immergas Omnia: "suitable to add" a thermostat, at least 2 m | 6 | confirmed | p. 20 | Marked "optional" |
| Intergas: contact sensor ≥ 500 mm stops the burner; 55 °C pipe thermostat | 4, 5 | confirmed | [4] p. 18; [5] pp. 18, 19 | 55 °C stands only in [5] |
| Siemens "Delay heat request", per circuit | 13 | confirmed | p. 147 (web) | Not active where a system pump must start before the circuit's valve |
| *Answer:* makers "ask for a thermostat on the floor's pipe that cuts the pump or the burner by itself [4, 5, 6, 12]" | 4, 5, 6, 12 | **corrected** | as above | Immergas Omnia [6] only calls it suitable, an optional kit, and does not say there what it cuts. That makers "do not rely on the order of messages" is the author's inference; none speaks of messages |
| *Answer:* the specification gives no order for setpoint and enable bit | 1 | confirmed | whole text | |
| *Answer:* water that is too warm may arrive for about a minute | 18 | confirmed | p. 21 | "the boiler is still supplying heat" |

## Q11.7

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| ID 3 at least at start-up; 20 s | 1 | confirmed | p. 9; p. 23 | |
| Omnia error 31: "Summer", heating cannot be activated | 6 | confirmed | p. 55 | The cause may also be an incompatible remote control |
| Baxi E 012, resets when cleared | 17 | confirmed | p. 53 | |
| AD290 errors 221, 222; heating meanwhile not stated | 18 | confirmed | p. 18 | |
| Theben: enable after reset; a setpoint counts once received; 90 s | 8 | confirmed | pp. 25, 62, 68 | |
| Tasmota: a lost link; three tries; switch 2 not kept | 27 | confirmed | (web) | Exact: "Proper boiler implementation will flag external panel error and take control back," |
| Remeha iBase: 60 seconds without communication | 30 | confirmed | p. 25 (web) | |
| Daikin D2C stays off for some minutes | 22 | confirmed | issue 11, 2024-10-22 (web) | After switching **heating** off, not after a restart; its author calls it "the normal behavior". It does not answer this question |
| ESPHome: IDs 2, 124, 126 on initialisation | 16 | confirmed | line 68 | "again after a restart" is the author's reading, said so |
| *Answer:* "no text was found in [the specification] on what a boiler does when the controller falls silent" | 1 | **corrected** | §3.5, p. 17; §3.2, pp. 12, 14; §2.3, p. 10 | There is text. A boiler must read a short circuit of the line as a **heat demand**, and may detect it by software as "a low-voltage state (Vlow) with no valid communications frame for at least 5 seconds". Vlow is also the line's idle state. So a controller that is wired but silent may be taken, after 5 to 15 s, for an on/off thermostat **asking for heat**. (The joining of the two sentences is this check's; the specification draws no such example.) On the controller's side, 1 min without a valid answer is "COMMUNICATIONS FAULT" |
| *Answer:* Immergas, "if the remote control is not found after the boiler's power has been cut" | 6 | confirmed | p. 55 | |
| *Answer:* Theben does not use a setpoint received earlier | 8 | confirmed | p. 62 | See "left out": what it uses instead |
| *Answer:* no document says that a boiler keeps a setpoint through its own restart | all | confirmed | no contradiction in the sources read | |

## Q11.8

| Finding | Source | Status | Read at | What the source says |
|---|---|---|---|---|
| Siemens: consumers must not shut down in the overrun; mixer at the former setpoint | 13 | confirmed | p. 206 (web) | Also when the burner shuts down, not only when a request ends |
| AD290: run-on 3 to 30 min, or 0, 1, 10, continuous | 18 | confirmed | p. 14 | |
| Home Assistant clears the override at a restart or shutdown | 23 | **corrected** | (web) | Right, but the words "carries risk" that the answer puts in quotation marks are not there: "Because of the potential consequences of leaving this setting enabled for a long time" |
| *Answer:* nothing found on the order | – | confirmed | no contradiction at hand | |

## "Questions the publications ask": claims beyond the rows

| Claim | Source | Status | What the source says |
|---|---|---|---|
| 1. "Several boilers need an installer parameter for an outside setpoint to count at all" [4, 5, 12, 17] | 4, 5, 12, 17 | **not supported** | All four take it as delivered: [4] and [5] 24/30 choice 1; [12] "valore di default"; [17] P10 = 00, the remote's setpoint. A changed parameter can make it not count; that is another thing |
| 2. 30 °C as delivered on two boilers | 4, 5 | **corrected** | The HReco 36 is on load control as delivered |
| 3. Margin 5, 8, up to 10 K, may be added twice | 18, 20, 21 | confirmed | "Twice" is an inference, plausible |
| 7. A second controller "may have priority" [4], "or the higher of the two wins" [17] | 4, 17 | **corrected** | [17] only with P10 changed to 03; as delivered the remote's counts |
| 8. Frost protection below 7 °C, 20 °C water until 10 °C | 18 | confirmed | p. 17 |
| 9. "One report measured about 113 W" | 10 | **corrected** | It measured 125 W and 12 W; 113 W is the difference. Electricity only, no heat was measured |

---

## "How sure", per question

| Question | The file | This check | Why |
|---|---|---|---|
| Q11.1 | fair (limits itself and stops a few degrees above, "five makers"); weak (pace); none (series of steps) | fair that boilers limit their own power; **weak** for "a few degrees above"; the rest the same | +5 °C comes from one maker only |
| Q11.2 | fair that boilers do all three; none for a method | fair for raising and ignoring, but **one maker** (Intergas); **weak** for clipping an OpenTherm setpoint; none for a method | Only [5] says the maximum holds against an OpenTherm setpoint |
| Q11.3 | fair for each boiler named; weak as a rule | the same, without "limits stay in force in every case" | |
| Q11.4 | fair to strong for "the highest", four maker groups | **fair** | Nothing is measured, so not "strong" by the brief's scale. The groups that say it of circuits: De Dietrich/Remeha, Siemens, Viessmann. Baxi and Buderus speak of something else |
| Q11.5 | none; one weak sign | the same | |
| Q11.6 | strong that ID 3 is the sign; weak against relying on it; none on the order | the same, with "strong" meaning only "the text of 2.2, 2003, is clear" | One document, not the newest version |
| Q11.7 | weak | weak, but not empty | The specification does speak of a silent line (above) |
| Q11.8 | none | none | |

## What the answers leave out, though their own sources say it

1. **A silent controller may read as a heat demand** ([1] §3.5, p. 17): see Q11.7. It matters when a gateway
   stays wired but stops talking. Which water the boiler then gives, the specification does not say; with an
   on/off demand, [2] and [5] use the boiler's own setting (p. 14; p. 6).
2. **After a restart of a Tasmota gateway "the CH2 setpoint starts with the saved central heating setpoint"**
   [27] (web): a floor on circuit 2 would start with circuit 1's temperature. It bears directly on Q11.6
   ("a floor never starts without a temperature") and Q11.7.
3. **Theben after a restart uses its own "flow set point value after reset", 50 °C as delivered** (20 to 90),
   for each circuit, until a value arrives ([8] pp. 25, 62). Its delivered maximum is 70 °C.
4. **Siemens: the maximum flow limit is no safety function**, "as is required for example for floor heating"
   (our translation, [24] p. 34). The strongest maker's sentence for Q11.6, and not used.
5. **ID 1 must be acknowledged, ID 8 need not be** ([1] §5.2, p. 23): an acknowledged ID 1 proves nothing about
   clipping, while the answer to ID 8 is a second sign of a second circuit beside ID 3.
6. **ID 57 and ID 49** let the controller read the highest heating setpoint and its bounds, where the boiler
   supports them ([1] §5.3.5): the only means in the sources of seeing a clip coming. [29] uses it.
7. **A direct circuit is overheated by the other's request:** Siemens switches its pump on and off against that
   ("Overtemp prot pump circuit", on as delivered, [20] pp. 43, 74). It matters for layout 2.
8. **Baxi: with a floor, P16 = 01 limits the heating setpoint to 45 °C** ([25] p. 36; [17] p. 37).
9. **Intergas HReco:** with a very low heat need and a controller that supports it, the boiler goes over to load
   control, burning for a while at its least power ([5] §2.4, PDF 7): the setpoint is then not what sets the heat.
10. **OTGateway** [29]: "the boiler will not accept a setpoint outside its supported range." (Q11.2)

## Sources

1. OpenTherm Association (2003). *OpenTherm Protocol Specification v2.2.* © OpenTherm Association. Local: `2003_OpenTherm_Protocol_Specification_v2.2.pdf`.
2. Remeha (2010). *Calenta 25L, Installatie- en servicehandleiding*, 119288-AF. © Remeha. Local: `2010_Remeha_Calenta_25L_Installatie_Servicehandleiding_119288.pdf`.
3. Remeha (2021). *Tzerra Ace, Servicehandleiding*, 7680249 v.05. © Remeha. Local: `2021_Remeha_Tzerra_Ace_Servicehandleiding_NL.pdf`.
4. Intergas (2022). *Xtreme, Installatievoorschrift*, 84004408. <https://www.intergas-verwarming.nl/app/uploads/2018/01/220504-IG-84004408-Installatievoorschrift-Intergas-Xtreme.pdf>. No licence stated. Local: new, below.
5. Intergas. *Kombi Kompakt HReco 24/30/36, Installatievoorschrift*, 88399809. <https://www.intergas-verwarming.nl/app/uploads/2018/01/88399809-Installatievoorschrift-HReco.pdf>. No licence stated. Local: new, below.
6. Immergas. *Victrix Omnia, instructions and recommendations*, 1.042016ENG. <https://www.immergas.ge/production_docs/VictrixOmnia_ENG_008_01HJ4_1714035997.pdf>. No licence stated. Local: new, below.
7. Weil-McLain (2023). *NURO boiler controller, advanced manual*, SVF-725-3000. © WM Technologies. Local: `2023_Weil-McLain_NURO_boiler_controller_advanced_manual_SVF-725-3000.pdf`.
8. Theben (2015). *KNX-OT Gateway S, handbook* (English text). <https://theben.de/ocsmedia/optimized/full/o5603v42_Handbuch_KNXOTBox_S_Handbuch.PDF>. No licence stated. Local: new, below.
9. GitHub, `diyless/opentherm-thermostat3`, issue 31 (2026-01-11). Local: `research/diy/diyless/opentherm-thermostat3-issue-31.json`.
10. GitHub, `diyless/opentherm-thermostat`, issue 74 (2026-09-19). Local: `research/diy/diyless/opentherm-thermostat-issue-74.json`.
11. Viessmann (2021). *Vitodens 200-W B2HE 85 to 199, Service*, 6167 813-04. © Viessmann. Local: `2021_Viessmann_Vitodens_200-W_B2HE_service_manual_6167813.pdf`.
12. Immergas. *Victrix Pro V2, Installazione in cascata*, STD.010506/004. <https://immergas.com/media/Prodotto/64f08f12e9c7f69161fbe109/Victrix-Pro_V2_Inst_cascata.pdf>. No licence stated. Local: new, below.
13. Siemens (2015). *LMS14.. Boiler Management Unit, User Manual*, CC1U7471en, release 6, 617 pp. Online copy <https://www.manualslib.com/manual/1308475/Siemens-Lms14.html>, pp. 142, 147, 200, 201, 206, 262. © Siemens. Not kept.
14. Atlantic. *Navilink H55, installation guide*, 42010938-025 AA, hosted on a forum (address in the row below). No licence stated. Local: new, below.
15. Home Assistant community, "DIY OpenTherm Thermostat?", <https://community.home-assistant.io/t/diy-opentherm-thermostat/85853?page=7> and `?page=8`.
16. ESPHome documentation, `opentherm` component. CC BY-NC-SA 4.0. Local: `research/diy/esphome-opentherm/docs/opentherm.mdx`; the CH2 sentence on enable flags read there and on <https://github.com/FreeBear-nc/esphome-opentherm>.
17. Baxi (2017). *CSIi IN ErP, manuale per l'uso e l'installazione*, 7662142.02 (4-04/17). <https://edge.sitecorecloud.io/bdrthermea1-platform-production-864a/media/Project/BaxiIT/BaxiIT/Documents/Manuali-Instal-e-uso/76621420240417-CSIi-IN-ErP-it.pdf>. No licence stated. Local: new, below.
18. De Dietrich (2013). *Control module 2 circuits AD290, Installation and Service Manual*, 129443-02, 20-02-2013, 28 pp. <https://www.akvedukts.lv/userfiles/files/image/DeDietrich/TI_AD290_EN.pdf>. No licence stated. Local: new, below.
19. Buderus (2022). *Planungsunterlage Logamatic EMS plus*, 6 720 822 108. © Bosch. Local: `i28-outdoor/buderus-ems-plus/planungsunterlage-ems-plus.pdf`.
20. Siemens (2014). *Albatros2 RVS46.., User Manual*, CE1U2353en. © Siemens. Local: `i28-outdoor/siemens-rvs46/user-manual-rvs46.pdf`.
21. Viessmann (2019). *Vitotronic 200-H, Typ HK1B und HK3B*, 5727230 DE. © Viessmann. Local: `i28-outdoor/viessmann-vitotronic200h/serviceanleitung-vitotronic200h-hk1b-hk3b.pdf`.
22. GitHub, `olegtarasov/esphome-opentherm`, issue 11. <https://github.com/olegtarasov/esphome-opentherm/issues/11>.
23. Home Assistant, `opentherm_gw.set_control_setpoint`. <https://www.home-assistant.io/actions/opentherm_gw.set_control_setpoint/>.
24. Siemens (2002). *QAA73.110, room unit for boiler control with OpenTherm interface, Basic Documentation*, CE1P2284cz (Czech), 23.04.2002, 60 pp. © Siemens. Local: new, address below.
25. Baxi. *Luna Duo-tec E*, manual in several languages, 128 pp. (English part used). No licence stated. Local: new, address below.
26. Remeha (2010). *c-Mix*, manual (Hungarian), 26 pp. No licence stated. Local: new, address below.
27. Tasmota documentation, *OpenTherm*. <https://tasmota.github.io/docs/OpenTherm>.
28. Viessmann (2018). *OpenTherm room temperature controller, for Vitodens 100-W, 111-W and 050-W, Installation and service instructions*, 5837759 GB, 12/2018, 28 pp. © Viessmann. Local: new, address below.
29. OTGateway wiki, *Settings*. <https://github.com/Laxilef/OTGateway/wiki/Settings>.
30. Remeha. *iBase*, manual. <https://www.manualslib.de/manual/526801/Remeha-Ibase.html?page=25>. Not kept.
