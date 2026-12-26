# 15. EMS-ESP, ESPHome, DIYLess, a user's entity

Questions: Q11.9 ([the questions](README.md#the-questions)). Part of the review of
[the publications on the heating water](README.md), 2026-12-24. History, kept as written.

Each row is one finding as a second reader found it in the source, with its place. "The file"
and "the answer" are the first reader's report, not kept here: where a row says "corrected",
its last column holds what the source says. Numbers in square brackets are the sources at the
end. "Local", "File" and `INDEX.md` point to `research/literature/`, kept outside the
repository.

How the sources were read: local PDF files with `pdftotext`; EMS-ESP's boiler code, EMS-ESP's
documents, ESPHome's and DIYLess's files locally; EMS-ESP's mixer code (v3.8.6 and v3.9.1), the GitHub
threads and Home Assistant's pages through WebFetch, whose quotes are extracts of the tool.
Page numbers are the printed ones; "PDF" marks a page of the file.

## Counts

- Findings checked: 98
- Confirmed: 83 (one with a right page in place of a wrong one: 12)
- Corrected: 12 (rows 2, 31, 34, 45, 54, 67, 68, 83, 84, 86, 87, 91)
- Not supported: 2 (44b, 90)
- Not openable: 1 (94)
- Second-hand only: 0

## Table

Status: `conf.` = confirmed, `corr.` = corrected, `not supp.` = not supported.

### Part A: how long, and what happens when the link is lost

| # | Question | Finding | Source | Status | Read at | What the source says, where it differs or adds |
|---|---|---|---|---|---|---|
| 1 | A | MM10, link lost: flow controlled to 50 °C, circuit pump on permanently | [29] | conf. | p. 76 (PDF 47), A32 to A34, 816 | "Wenn MM10 in Ordnung ist, wird die Vorlauftemperatur auf 50 °C geregelt und die HK2-Pumpe dauerhaft angesteuert". It adds: "Die Monitordaten im RC3x sind ungültig" |
| 2 | A | MM50, MM100, MM200, link lost: fault listed (816; 3061 to 3068; 3101 to 3108), no effect given | [30] | corr. | p. 188, 200, 201 (PDF 174, 186, 187) | Codes and the missing effect are right, but the manual says only "Mischermodul". It names MM10, MM50 and MM100; **MM200 does not occur in it at all** |
| 3 | A | MM50 on a fault in the module: position set by the module | [31] | conf. | p. 8 | "auf eine vom Modul festgelegte Position gestellt … mit reduzierter Wärmeleistung weiter zu betreiben" |
| 4 | A | MM10, flow sensor failed: motor loses power, stays in the last state; pump by the setpoint | [29], [30] | conf. | [29] p. 62 (PDF 40), 807; [30] p. 200 | "verbleibt im zuletzt angesteuerten Zustand"; "sofort" is from [30], not [29] |
| 5 | A | MM50, MM100, flow sensor failed: first the middle position, then no power | [30] | conf. | p. 200 (PDF 186), 807 | "vorher das Stellglied in Mittelstellung gefahren" |
| 6 | A | WM10, link lost: pump of circuit 1 on permanently | [29] | conf. | p. 74 (PDF 46); the same in [30] p. 192 | |
| 7 | A | EMS-ESP writes the mixer's temperature once, no repeat, no timer | [1] | conf. | `mixer.cpp` v3.9.1: 13 `write_command` calls, all in `set_…` functions | |
| 8 | A | For the boiler a repeat only for "heating off", every 60 s | [2] | conf. | `boiler.cpp`, lines 1253 to 1263 | EMS-ESP's own **scheduler** can repeat any other value: see "left out" |
| 9 | A | Same telegram the thermostat uses, not a stored parameter | [1][3][10] | conf. | `mixer.cpp`; wiki: 0xAC sent by RC35 to MM10 | "Not stored" is inferred from the telegram, not stated |
| 10 | A | Module's own PI control, "gets only the setpoint from thermostat" | [4] | conf. | issue 151, 16 October 2020 | Said with "(0xAC)", so of the MM10 |
| 11 | A | MM100 on a fault: position set by the module, reduced heat output | [5] | conf. | p. 10 (PDF 11) | |
| 12 | A | IPM on a fault: heating pump on, mixer 10 % open, frost protection | [6] | conf. | **p. 30**, not 31 (PDF 10); German edition p. 10 | "motorventil stillet på 10 % (frostbeskyttelse)"; German: "Mischerstellmotor 10 % auf" |
| 13 | A | MM200: no position; mixer by hand "if need be" | [7] | conf. | p. 20 (section 7.3) and 21 | "kann der gemischte Heizkreis notfalls am Mischermotor im manuellen Betrieb gesteuert werden" |
| 14 | A | MM100's fault list, and no silent bus in it | [5] | conf. | p. 11 (PDF 12) | |
| 15 | A | The thermostat writes the mixer; overwrites any command; without one "a write is possible" | [3] | conf. | discussion 958, 9 December 2020 | Two days later he adds what the file leaves out: see 45 |
| 16 | A | Boiler: overwritten "a few seconds later" | [8] | conf. | issue 359, 15 February 2022 | |
| 17 | A | Boiler: the thermostat writes every 61 s | [9] | conf. | issue 376, 24 February 2022: 22:35.594 and 23:36.344 = 60.8 s | |
| 18 | A | Two control units on one circuit: the largest setpoint is taken (A18, 825) | [29] | conf. | p. 79 (PDF 48) | For circuit 1 with an RC2x and an RC3x |
| 19 | A | MM100 only on control units with an EMS plus bus | [5] | conf. | p. 5 (PDF 6) | |
| 20 | A | Takes part only at positions 1 to 4 (heating circuits) | [5] | conf. | p. 4 and 10 | Positions 9 and 10 are valid too, as a hot-water circuit. [30] lists faults for 8 heating circuits |
| 21 | A | Outside the maker's use without a control unit; users do it with boilers, none reported with a mixer | [5], own | conf. | 958: his plant has two CW100 and an MM200, and no write succeeded | Own inference; no source at hand contradicts it |
| 22 | A | MM10: 0xAC first byte, back from 0xAB, pump command writes both, 0xAA "activated" | [1][10] | conf. | `mixer.cpp`, v3.8.6 and v3.9.1 | The EMS wiki [10] calls the second byte the **valve position in %**, EMS-ESP the pump. The sources disagree |
| 23 | A | MMPLUS: 0x2E1 plus circuit, second byte; back from 0x2D7; pump separate; 0x2CD "activated" | [1] | conf. | as 22 | |
| 24 | A | IPM: 0x123 first byte, back from 0x10C, pump separate, no "activated" | [1] | conf. | as 22 | |
| 25 | A | IPM: tank pump on at or below 10 °C | [6] | conf. | p. 30 | |
| 26 | A | No range for the mixer's temperature; boiler 0 to 90 °C | [1][2] | conf. | `mixer.cpp`; `boiler.cpp` line 163 | |
| 27 | A | Real read-back: setpoint, pump, valve position in the module's status telegram | [3][1] | conf. | 958, 11 December 2020 | The maintainer names setpoint and pump (0x2D7); the valve position is from the code |
| 28 | A | Floor's limiter at MC1, cuts the pump's power | [5] | conf. | p. 4 and 6 | |
| 29 | A | Newest release 3.9.1 (November 2026), writes as 3.8.6 | [1] | conf. | release of 11 November 2026; both files read | |

### Q11.1 to Q11.3

| # | Question | Finding | Source | Status | Read at | What the source says, where it differs or adds |
|---|---|---|---|---|---|---|
| 30 | 11.1 EMS | Whole degrees, 0 to 90 °C, no rate limit | [2] | conf. | `set_flow_temp`, line 2501 on | |
| 31 | 11.1 EMS | Room controllers change **it** in steps of 0.5 K and 0.1 K; one drops straight to 5 °C | [8] | corr. | issue 359, 23 February 2022 | "the minimum step size is 0.5 K with the Bosch, he quickly controls the heating temperature to 5 degrees, by rounding up the target value if it gets too hot". Which value has the step is not said. It cannot be the boiler's setpoint: that is one byte in whole degrees. The drop to 5 °C is right (one user) |
| 32 | 11.1 ESPHome | No ramp; 0.1 °C steps; 0 to 100 °C; a request up to 1 s, "about half a minute" | [12][13] | conf. | `schema.py` 730 to 749; `hub.h`, comment on repeating requests | |
| 33 | 11.1 DIYLess | PI, Kp 30, Ki 0.01; 1 K of error is 30 K of water | [14] | conf. | configuration overview, "PID Settings" | The proportional part alone |
| 34 | 11.1 DIYLess | Fault, corrected in 2.2.3: swing between the lowest water temperature and 10 °C with no heat asked for | [15] | corr. | issue 29, 30 October 2025; README 2.2.3 | A condition is missing: "when CHMin is defined and is > 10 degrees **and heating curve is activated**" |
| 35 | 11.1 entity | Outside the range is refused; must fit the step | [16] | conf. | `number.set_value` page | What happens to a value off the step is not said |
| 36 | 11.2 EMS | Seen: read from 0x18, about every 10 s, not echoed | [2] | conf. | line 1323; `EMS-bus.md` line 53 | On EMS plus boilers from 0xE4 (line 1484), not 0x18 |
| 37 | 11.2 EMS | Above the heating temperature it is not taken | [17][18][19] | conf. | `tips-and-tricks.md` line 25; `Troubleshooting.md` 144 | |
| 38 | 11.2 EMS | Condens 7000i: 12 °C under 12; 5 °C for 0; toggles | [19] | conf. | 2641, 6 November 2025 | He suspects the repeated sending by his controller, and reports that `heatingoff` "works reliably" |
| 39 | 11.2 EMS | GB122i: ignored while emergency operation was on (40 °C, factory), accepted about 3 min after | [19] | conf. | 2641, 13 December 2026 | |
| 40 | 11.2 ESPHome | No read-back; answer's type to the log only; indirect signs | [12][13] | conf. | `hub.cpp`, `process_response`; `opentherm.cpp` 532 to 539 | The type is not checked at all: a value in an "invalid" or "unknown" reply is still published to the sensor |
| 41 | 11.2 DIYLess | Publishes setpoint, state, limits; 80 °C without a maximum | [14][20] | conf. | README 2.1; overview, "CH Max" | "either your defined value or 80 °C" |
| 42 | 11.2 DIYLess | Boiler with a factory minimum of 25 °C: pump without a flame | [15] | conf. | issue 31, 11 January 2026 | Also "because the water in the system is already warmer than the setpoint" |
| 43 | 11.2 entity | No state topic: optimistic, shows the written value | [21] | conf. | "`true` if no `state_topic` defined" | |
| 44a | 11.3 EMS | Control unit computes and writes again within seconds to a minute; change its curve or room setpoint | [8][9] | conf. | issue 359, 19 February 2022; 376 | |
| 44b | 11.3 EMS | The maintainer's advice "or to feed it a room temperature" | [8][9] | not supp. | both threads, whole | Neither says it. EMS-ESP's own document does: *Special functions*, "Remote Thermostats" (`remotetemp`). A right fact with the wrong source |
| 44c | 11.3 EMS | A setting taken by EMS-ESP and dropped by the boiler (switch-off hysteresis) | [22] | conf. | lares 2304, 22 October 2026 | "Writes are accepted by EMS-ESP and silently dropped by the boiler" |
| 44d | 11.3 ESPHome | `otc_active`, off by default; `otc_hc_ratio` | [12][13] | conf. | docs lines 225, 239; `hub.h` | |
| 44e | 11.3 DIYLess | Own PI, curve, schedule; water only by the manual topic; hysteresis from 2.2 | [14][20] | conf. | overview, "targetTemperature_manual"; README 2.2 | That the hysteresis stays in between is inferred. A contrary report was left out: see "left out" |

### Q11.4 to Q11.6

| # | Question | Finding | Source | Status | Read at | What the source says, where it differs or adds |
|---|---|---|---|---|---|---|
| 45 | 11.4 EMS | The highest wins, "computed by the control unit, **not by the boiler** or a module" | [23] | corr. | p. 11, sections 2.2.1 and 2.2.2 | The maximum is right. But "berechnet das **Regelgerät**", and the same page counts the Regelgerät to the heat generator: "Wärmeerzeuger (Geräteelektronik/Feuerungsautomat, Regelgerät und Basiscontroller) sowie Bedieneinheiten". In [23] the room or system unit (RC310) is the "Bedieneinheit". Who computes it is open by [23] |
| 46 | 11.4 EMS | Mixed circuit asks for more: 0 to 20 K, factory 5 K | [24] | conf. | p. 17 | "0 ... **5** ... 20 K: Anhebung der Wärmeerzeugung für Mischer" |
| 47 | 11.4 EMS | Maintainer: "usually about 5 degrees more" | [3] | conf. | 958, 11 December 2020 | |
| 48 | 11.4 EMS | One house: 32 + 10 = 42 °C | [22] | conf. | 22 October 2026, about 09:01 | |
| 49 | 11.4 EMS | Without a control unit nothing found computes the maximum | own | conf. | 958, 11 December 2020 | The source is stronger: "Than you have to send a command to the mixers and the boiler" |
| 50 | 11.4 ESPHome | Sends both, joins nothing | [13] | conf. | `hub.cpp`, `build_request_` | |
| 51 | 11.4 DIYLess | "CH Min" for floor and radiators on one circuit | [14] | conf. | overview, "CH Min" | |
| 52 | 11.4 | Offset 5 K, hysteresis −10 K: 22 °C against 26 °C, about 4 h with no start | [22] | conf. | night of 20 to 21 October 2026, 23:28 to 03:30 | |
| 53 | 11.4 | Hysteresis −5 K: starts from about 2.4 to 6 to 7 an hour | [22] | conf. | 21 to 22 October 2026 | 7 at night (runs 3 to 4 min instead of 9 to 10), 6 by day. The house asked for 2 to 3 kW, the boiler's least is about 11 kW: the condition belongs with the number |
| 54 | 11.5 EMS | "**No enable bits.** Setpoint 0 means off" | [1][2] | corr. | wiki [10], 0x1A; `tips-and-tricks.md` line 21; `boiler.cpp` 1257 to 1262 | The boiler's setpoint telegram carries a **heating demand** (0 or 100 %) beside the temperature, and the boiler has its own `heatingactivated`, which "you will need to set … to `on`". There is no OpenTherm bit, but there is more than the setpoint. EMS-ESP writes the temperature byte alone |
| 55 | 11.5 EMS | Mixed circuit: pump, and "activated" on MM10 and MMPLUS | [1] | conf. | `mixer.cpp` | |
| 56 | 11.5 EMS | Boiler's circuit pump runs while any circuit asks for more than 11 °C | [23] | conf. | p. 11, 2.2.3 | Two exceptions on the page: off by "Fremdwärmeerkennung", and briefly off to protect boilers that need a warm return |
| 57 | 11.5 ESPHome | Bit = hub option and switch and setpoint above 0, each alone | [12][13] | conf. | docs 255 to 268; `hub.cpp`, STATUS | The second quote is "(This also holds for cooling and CH2.)" |
| 58 | 11.5 DIYLess | Mode `heat` or `off` | [14] | conf. | overview, "mode" | In `heat` with no demand the enable bit stayed on (local issue 74): see "left out" |
| 59 | 11.6 EMS | Product numbers 69, 100, 102, 159, 160, 161 | [10] | conf. | `device_library.h` v3.8.6 | It also lists a mixer built into a boiler (8) and MZ100 (193) |
| 60 | 11.6 EMS | Circuit = coding switch 1 to 4; at 0 it does not take part | [5] | conf. | p. 4, 10, 11 | Bus addresses for 8 circuits (0x20 to 0x27) |
| 61 | 11.6 EMS | MM10's pump command: setpoint and pump in one telegram; the others separate | [1] | conf. | `set_pump` | The MM10's setpoint command alone writes the setpoint only |
| 62 | 11.6 ESPHome | `ch2_present` read only at start-up, "unlikely to change" | [12] | conf. | docs 272 to 274 | In full: "unlikely to change without restarting the boiler" |
| 63 | 11.6 ESPHome | Enable may go before the setpoint; no bit at 0 or unknown; an unanswered request is repeated | [13] | conf. | `hub.cpp`, `start_conversation_`, `read_response_`, `handle_timeout_error_` | |
| 64 | 11.6 DIYLess | No second circuit | [14][20] | conf. | neither file has "CH2" or a second circuit | Absent, not stated |

### Q11.7, Q11.8, the lost link, the user's entity

| # | Question | Finding | Source | Status | Read at | What the source says, where it differs or adds |
|---|---|---|---|---|---|---|
| 65 | 11.7 EMS | Kept "only in working memory", falls back to its heating temperature and heats | [19] | conf. | 2641, 13 and 14 December 2026 | |
| 66 | 11.7 EMS | 1 to 2 min; about 2 min; about 60 s (U052); about 4 min 20 s (GB122i) | [19][4][9] | conf. | 3 October 2025; 16 October 2023; title of 376; 13 December 2026 | |
| 67 | 11.7 EMS | A maintainer said on **3** December 2026 that no resend is needed; marked second-hand | [25] | corr. | issue 255, API: his own comment, 4 December 2026, 16:57 UTC | Not second-hand: he wrote it himself. "there is **no EMS-side** 'must resend every minute or it falls back' for flow setpoint … Once written it sticks until something else writes it" |
| 68 | 11.7 ESPHome | The ESP sends in a loop, "so a boiler's restart needs **nothing** from outside" | [12][13] | corr. | `hub.cpp`, `write_initial_messages_`; `schema.py` 841 on; docs 68 to 69; [32] p. 9 | Setpoints and status are repeated. The controller's own data (ID 2, 124, 126) go out **once, at the ESP's start**, though "some boilers require" them; after a restart of the boiler alone they are not sent again |
| 69 | 11.7 ESPHome | After its own restart: initial, saved, lowest, or no value; switch by its restore mode | [13] | conf. | `opentherm_number.cpp`, `setup`; header line 17; `opentherm_switch.cpp` | Default of the CH2 switch: restore, else off |
| 70 | 11.7 ESPHome | Reboots after 15 min without a client, can be turned off | [26] | conf. | `components_api.mdx` 113 to 116 | |
| 71 | 11.7 DIYLess | Boilers heated on through a lost link until a restart, once 1.5 days | [27] | conf. | issue 27 (1 December 2025); issue 20 (18 December 2025) | A third user: "heat at maximum" |
| 72 | 11.7 DIYLess | Listed as corrected in 3.0.0, 19 September 2026 | [20] | conf. | README, v3.0.0 | |
| 73 | 11.7 DIYLess | Lost room sensor: off by default, or a fixed temperature; 60 s, 120 s | [14] | conf. | overview, "Sensor Failure Settings" | |
| 74 | 11.8 EMS | Boiler: stop sending; heats at its panel's value; "force heating off" off writes it once | [2][19] | conf. | `boiler.cpp` 3526 to 3541 | Only on a change from on to off |
| 75 | 11.8 ESPHome | The only master; the quote | [12] | conf. | docs 31 to 32 | |
| 76 | 11.8 DIYLess | `mode_manual` off returns it to its room control | [14] | conf. | overview, "mode_manual": "manual, off" | The values are stated; what "off" returns to is inferred |
| 77 | Link | OpenTherm: 20 s, then OT/-; 1 min, then "communications fault"; short circuit 5 to 15 s is a heat demand | [32] | conf. | p. 9, 10 and 17 | |
| 78 | Link | What a boiler does on a silent line is not said | [32] | conf. | the same, and a search of the whole file | |
| 79 | Link | EMS: bus lost, "no heating operation takes place" (A01, 816) | [29][30] | conf. | [29] p. 74; [30] p. 88 (PDF 74) | |
| 80 | Link | ESPHome: a lost reply is logged, the same request goes again; nothing becomes unavailable | [13] | conf. | `hub.cpp`, error handlers | One exception: a timer error on the ESP32 stops the component for good (`mark_failed`) |
| 81 | Link | DIYLess: "OpenTherm Connection State" | [20] | conf. | README 2.1 | 3.0.0 also corrects "False OpenTherm disconnections" |
| 82 | Link | GTW-08: cancel, never cancel, or hold for minutes with its own temperature and power; factory choice not named | [33] | conf. | p. 26 and 27, registers 21020 to 21025 | "The installer chooses" is inferred: the registers can be written over the bus |
| 83 | Entity | "will assume that any state changes published … did work" | [21][34] | corr. | [34] only | The sentence is on the page of the MQTT **climate**, not of the number. The number's page [21] says only that optimistic is on without a state topic |
| 84 | Entity | When the **writing stops**: lapses (EMS boiler), holds (GTW-08), "heats at a fixed value (MM10's 50 °C)" | [29] | corr. | [29] p. 76 | The MM10's 50 °C is for a **lost link to the module**. What it does when only the writing stops is unknown, as Part A itself says |

### Contradictions and questions

| # | Question | Finding | Source | Status | Read at | What the source says, where it differs or adds |
|---|---|---|---|---|---|---|
| 85 | Contr. | 60 s, 1 to 2 min, 2 min, 4 min 20 s; all lapse | [9][19][4][18] | conf. | as 66; `Troubleshooting.md` 144 | |
| 86 | Contr. | "Must be resent": "withdrawn **eleven days** later" | [19][25] | corr. | 4 and 14 December 2026 | Ten days. He does not withdraw it; he says another thing in another thread: "goes back to heatingtemp when it stops coming" |
| 87 | Contr. | "A mixed circuit **left alone**": MM10 50 °C, IPM 10 %, MM50 and MM100 a position | [29][6][5][31] | corr. | as 1, 3, 11, 12 | Only the MM10's is for a lost link. The IPM's, MM50's and MM100's are for a **fault shown by the module**; no source says they hold for a module left alone |
| 88 | Contr. | 0 means off [28]; toggled on a Condens 7000i [19] | [28][19] | conf. | `Special-Functions.md` 25; 2641 | |
| 89 | Quest. 1 | Offset against the burner's hysteresis | [22] | conf. | 2304 | His rule: "The switch-on hysteresis must not exceed the mixer offset"; equal was enough (10/−10, 7/−7 were set) |
| 90 | Quest. 2 | "In EMS the boiler and the modules do **not**" compute the maximum | [23] | not supp. | p. 11 | See 45: [23] names the Regelgerät and counts it to the heat generator |
| 91 | Quest. 6 | "MM10 **one**, the others **three**" commands | [1] | corr. | `mixer.cpp` | MM10 **two** (setpoint with pump; "activated" apart, 0xAA); MM50, MM100, MM200 **three**; IPM **two** (it has no "activated") |
| 92 | Layouts | Part A: 6, 7, 3 with the mixer on the EMS bus, 14 with a control unit | own | conf. | against `handover.md` | Own reading; fits the rows. By 10 of "left out" the MM10 row is for older EMS only |
| 93 | Layouts | Part B: which rows speak to which layouts | own | conf. | against `handover.md` | Own reading; fits the rows |
| 94 | Not found | The Bosch FW 120 manual's fault pages name no effect for the IPM | none named | not openable | | The file gives neither an address nor a local file |

The other "not found" statements were checked only for contradiction: none was found in the sources at hand.

## "How sure", per question

| Question | The file | This check | Why |
|---|---|---|---|
| A, who writes the mixer | fair | fair | maintainer, wiki and code agree |
| A, position on a fault | fair | fair | makers' manuals, stated |
| A, MM10 with its link lost | fair | fair, **for the older EMS with an RC3x only** | [23], p. 11: MM10 and WM10 are not approved for EMS plus |
| A, link lost for the others; holding time | none | none | |
| 11.1 EMS | weak | weak | the steps are no evidence on the setpoint |
| 11.1 ESPHome, DIYLess, entity | fair | fair | |
| 11.2 | fair, weak | the same | |
| 11.3 EMS, ESPHome | fair | fair | |
| 11.3 DIYLess | fair | **weak** | one user's trace says manual mode clears the enable bit |
| 11.4 EMS, the highest wins | fair | fair | two manuals, one house |
| 11.4 EMS, who computes it | fair | **weak** | the planning document points to the boiler's own Regelgerät |
| 11.4 DIYLess | fair (stated) | the same | |
| 11.5 EMS | fair | **weak** | "no enable bits" is not what the sources say |
| 11.5 ESPHome | fair | fair | documents and code agree |
| 11.6 | fair | fair | |
| 11.7 EMS | fair | fair | the lapse is sure, its time is not |
| 11.7 ESPHome | fair | fair for the ESP's restart, **weak** for the boiler's | the once-sent messages |
| 11.7 DIYLess | fair | fair | that 3.0.0 cures it is the maker's word alone |
| 11.8 | fair; none for the mixer | the same; DIYLess **weak** | "returns to room control" is inferred |
| Link lost | fair; none for the boiler | the same | |

## What the answers leave out

1. **The remote controller lost, EMS (the nearest documented case to "the controller falls silent").**
   [29], p. 74, A21 to A24, 816: "Raumregler fahren **maximale Vorlauftemperatur**": a circuit ruled by
   the room goes to its highest flow temperature when its RC2x is lost. [30], p. 194, has the same effect. For
   a floor this matters as much as the MM10's 50 °C. It is on the very page the file cites for the WM10.
2. **DIYLess, manual mode may give no heat.** Local issue 76 (24 September 2026, firmware 3.0.0, a heat
   pump): commanding a fixed water temperature "also sets CHEnabled to false", so "Manual Mode doesn't
   actually produce heat in my setup". One user, no reply from the maker. It speaks against the one way the file
   names for setting the water (Q11.3).
3. **DIYLess, the enable bit without demand.** Local issue 74 (19 September 2026, firmware 2.2.3, ATAG
   Q25S): setpoint 10 °C, no flame, enable still on, the pump running, about 113 W more until `off`.
4. **EMS-ESP can repeat by itself.** Its *Troubleshooting* (line 144) and the maintainer on 14 December 2026
   point to its **scheduler** for sending the value every minute. So the repeat need not hang on
   Home Assistant.
5. **Too fast a repeat may be dropped.** The same comment as [25]: "Same-value writes are skipped for
   **55 s** by the write limiter; a 60 s heartbeat of the same value still gets through". Against a boiler
   that lapses after about 60 s this leaves almost no room.
6. **Without a control unit both must be written.** [3], 11 December 2020: "you have to send a command to
   the mixers and the boiler". It answers the file's own question 2 in part.
7. **The mixer's offset can be written** by EMS-ESP on the MMPLUS family (`flowtempoffset`, 0 to 20 K,
   0x2CD): the cure for the starved mixer of [22].
8. **Which EMS values may be written often.** 14 December 2026: the setpoint is not stored; the heating
   temperature, emergency temperature and emergency operation are, and do not belong in "an automation that
   writes them every few minutes".
9. **OpenTherm, a late boiler.** [32], p. 9: a boiler must answer within the first 20 s "or future OT/+
   communications will not be possible unless the room unit is reset or re-connected" (for a unit that
   can do both OT/+ and OT/-). It bears on Q11.7: a boiler that starts later than its gateway.
10. **The MM10 is not approved for EMS plus** ([23], p. 11), so its fault behaviour holds for older plants only.
11. **DIYLess, the 10 °C** its setpoint falls to comes from the controller, not from the boiler: by a user's
    trace the integral does not go below 10 ([15], comments of 15 February 2026).

## Sources

1. EMS-ESP32 (2026), `src/devices/mixer.cpp`, v3.8.6 and v3.9.1, <https://github.com/emsesp/EMS-ESP32/blob/v3.9.1/src/devices/mixer.cpp>, LGPL-3.0; code, read online 2026-12-24.
2. EMS-ESP32 v3.8.6, `src/devices/boiler.cpp`, lines 163, 1249 to 1262, 1323, 2501 to 2527, 3526 to 3541; LGPL-3.0; local `research/diy/ems-esp/src/boiler.cpp`.
3. EMS-ESP32, discussion 958 / issue 139, "How to control my installation", December 2020, <https://github.com/emsesp/EMS-ESP32/discussions/958>; MichaelDvP (maintainer).
4. EMS-ESP32, issue 151, "thermostat emulation", 16 October 2020 and 16 October 2023, <https://github.com/emsesp/EMS-ESP32/issues/151>.
5. Bosch Thermotechnik / Buderus (2022), *Logamatic MM100 Installationsanleitung*, 6721842828, p. 4 to 6, 10, 11; local `research/literature/i28-valve/buderus/mm100-installation-6721842828.pdf`; maker, read in the parts named.
6. Junkers/Bosch (2009), *IPM 1 | IPM 2 installation manual*, 6 720 619 973 (2009/09), Danish part, p. 31, <https://www.bosch-homecomfort.com/dk/media/country_pool/residential/professionals/downloadcenter/documents/udg_ede_produkter/131.pdf>; maker. The German edition 6 720 616 082 (2008/03), p. 10, says the same (<https://www.manualslib.de/manual/240182/Junkers-Ipm-1.html?page=10>).
7. Bosch (2024), *HSM2-U / HSM2-M 20/7 MM200, Installations- und Wartungsanleitung*, 6721821629 (2024/03), p. 20 and 21, dealer's copy <https://www.heizungsdiscount24.de/pdf/Bosch-Schnellmontageset-HSM2-MM200-Installationsanleitung.pdf>; maker.
8. EMS-ESP32, discussion 975 / issue 359, February 2022, <https://github.com/emsesp/EMS-ESP32/discussions/975>; local `research/diy/ems-esp/issues/`.
9. EMS-ESP32, issue 376, February 2022, <https://github.com/emsesp/EMS-ESP32/issues/376>; local copy as [8]; the log lines of 24 February 2022, 61 s apart.
10. EMS-ESP32 v3.8.6, `src/core/device_library.h`, <https://github.com/emsesp/EMS-ESP32/blob/v3.8.6/src/core/device_library.h>; EMS wiki, "Telegramme", <https://emswiki.thefischer.net/doku.php?id=wiki:ems:telegramme> (0xAC: the room controller to the MM10).
11. Buderus (2012), *Funktionsmodul xM10 Installationsanleitung*, 6 720 642 468 (2012/10), dealer's copy <https://documents.unidomo.de/de/buderus/6720642468.pdf>; mounting only.
12. ESPHome (2026), *OpenTherm*, <https://esphome.io/components/opentherm>, CC BY-NC-SA 4.0; local `research/diy/esphome-opentherm/docs/opentherm.mdx`.
13. ESPHome `opentherm` component, commit bf95be55, `hub.cpp`, `hub.h`, `schema.py`, `opentherm_macros.h`, `number/opentherm_number.cpp`; local `research/diy/esphome-opentherm/`; GPL-3.0 / MIT.
14. DIYLess (2022), *OpenTherm Thermostat configuration overview*, <https://diyless.com/blog/opentherm-thermostat-cfg-overview>; local copy `research/diy/diyless/`.
15. DIYLess, issues opentherm-thermostat 29 (maker's reply, 30 October 2025) and opentherm-thermostat3 31 (user, January 2026); local copies.
16. Home Assistant, *number.set_value*, <https://www.home-assistant.io/actions/number.set_value/>.
17. EMS-ESP documentation, *Tips and tricks*, "Controlling the flow temperature"; local `research/diy/ems-esp/docs/tips-and-tricks.md`, lines 19 to 27.
18. EMS-ESP documentation, *Troubleshooting*, lines 142 to 144; *Boilers*, command table; local.
19. EMS-ESP32, discussion 2641, October 2025 to December 2026, <https://github.com/emsesp/EMS-ESP32/discussions/2641>; users with a Condens 7000i and a GB122i-24, maintainers' answers.
20. DIYLess, *opentherm-thermostat* README, firmware 2.1 to 3.0.0; local `research/diy/diyless/opentherm-thermostat-README.md`.
21. Home Assistant, *MQTT Number*, <https://www.home-assistant.io/integrations/number.mqtt/>.
22. GitHub, alexander-zimmermann/lares, issue 2304, October 2026, <https://github.com/alexander-zimmermann/lares/issues/2304>; one user's measurements: a 30 kW gas combi boiler, RC310, MM100, floor heating.
23. Buderus (2022), *Planungsunterlage Modulares Regelsystem Logamatic EMS plus*, 6 720 822 108 (2022/10), p. 11, sections 2.2.1 and 2.2.3; local `research/literature/i28-outdoor/buderus-ems-plus/planungsunterlage-ems-plus.pdf`.
24. Buderus (2016), *Logamatic RC310 Installationsanleitung*, 6720864703 (2016/11), p. 17, table 8; local `research/literature/i28-valve/buderus/rc310-installation-fachmann.pdf`.
25. GitHub, BarBaar44/Cloudless-Multiroom-Thermostat, issue 255, answers of the EMS-ESP maintainer proddy dated 3 December 2026, second-hand, <https://github.com/BarBaar44/Cloudless-Multiroom-Thermostat/issues/255>.
26. ESPHome, *Native API*, `reboot_timeout`; local `research/diy/esphome-opentherm/docs/components_api.mdx`, lines 113 to 116.
27. DIYLess, issues opentherm-thermostat3 27 and opentherm-thermostat 20, <https://github.com/diyless/opentherm-thermostat3/issues/27>, <https://github.com/diyless/opentherm-thermostat/issues/20>.
28. EMS-ESP documentation, *Special functions*, "Force heating off"; local.
29. **[new]** Buderus (2009), *Logamatic EMS Servicehandbuch*, 60 PDF pages, two printed pages on each; the page named is the first or the second of its spread (62/63, 74/75, 76/77, 78/79 = PDF pages 40, 46, 47, 48); dealer's copy <https://documents.unidomo.de/de/Prospekt/Buderus/Buderus-Logamatic-EMS-Servicehandbuch.pdf>; maker, fault tables read. Year from the file's date.
30. **[new]** Buderus (2017), *Servicehandbuch Logamatic EMS plus*, 8737803973 (2017/08), p. 188, 200, 201 (PDF pages 174, 186, 187), <https://www.buderus.lu/resource/blob/78806/673856dd4782ba0c1c7e2a5ea452b329/servicehandbuch-ems-plus-data.pdf>; maker, fault tables searched.
31. **[new]** Buderus (2013), *Logamatic MM50 Installationsanleitung*, 6 720 807 434 (2013/06), p. 8, dealer's copy <https://intec-heizung.de/media/pdf/10/b9/a7/Buderus-Logamatic-MM50-Funktionsmodul-Installationsanleitung.pdf>; maker.
32. **[new]** The OpenTherm Association (2003), *OpenTherm Protocol Specification v2.2*, p. 10 (section 2.3) and 17 (section 3.5); local `research/literature/2003_OpenTherm_Protocol_Specification_v2.2.pdf`; protocol.
33. **[new]** Remeha / De Dietrich (2023), *GTW-08 Modbus configuration manual*, 7854678 v.01 (15.09.2023), section 5.12, p. 26 and 27, copy <https://taphome.com/compatibility/devices/de-dietrich-hpi-s-11-tr/manufacturer/gtw-08-configuration-manual.pdf>; maker.
34. **[new]** Home Assistant, *MQTT climate (HVAC)*, <https://www.home-assistant.io/integrations/climate.mqtt/>.
