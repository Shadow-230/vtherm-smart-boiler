# Plan W61, W9, W2, W4 — enough open valves, a least burn, a least pause

Status: where these items stand is on [the board](../plan.md).

## In short

- **The guard (W61).** The boiler starts only once the rooms' valves are open enough together, and stops when they are nearly shut. Smart
  Boiler (SB) does it itself, in every house. Off by default.
- **What the boiler gets,** worst house of our trials: burning against nearly shut valves 39 → 2 minutes a day; with truer valves 508 → 10.
- **What it costs there:** heating is held for 5 to 12 hours of the day in the worst house (1 to 3½ hours on average), the worst room up to
  0.12 K colder. A room that calls alone and does not open far enough stays cold, in frost too.
- **It is no bypass.** The starting limit, 50 %, is far below the least flow some makers ask for. No source turns percent into litres.
- **A valve that cannot be read counts as shut,** by the owner's decision; for how long is question 1. Versatile Thermostat (VT) itself no
  longer counts most such valves either.
- **The least pause (W4).** After heating stops, the boiler waits 3 to 10 minutes. It helps a boiler that starts very often in a house with
  relays or floor heating; elsewhere it does little. Off by default.
- **The least burn (W2)** saves almost no starts in most houses, but some in houses of relays or floors where SB does not hold VT's "off": we
  recommend to put it off until real houses show how many there are. **A held valve (W9)** would act
  about once a day at most and needs SB to write a room's valve: we recommend to put it off.
- **VT is told "no heat"** by SB where Zone Boiler Demand (ZBD) is not there. No protection of the boiler rests on that answer. Other plugins
  get one sensor, "Heating held", with the reason, the limits and the sum.
- **Five questions to the owner.** Everything else is settled below, with its source.
- Most of it can be built and tested today. It cannot go out before VT has a regular release that asks a decider, and a test on it.

## Start here

Nothing is built. First the owner's answers (W61.0), then the first step without ✅. The work does not go into `qas` until the owner says that
the version being made there is closed; until then it waits on its branch.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md): the entries W61, W9, W2, W4, W59, W62, W64 and W21's second part.
- VT's discussions and issues 2309, 2345, 2367/2368, 2369 and 2418: users ask for a least time on and off, a start by degrees of opening, and a
  valve kept open through the pump's overrun. VT's author: "I will not do more for central boiler in the core of VTherm", and SB is named instead.
- Notes, git-ignored, in `research/2026-12-31-plan-w61/`: `vt14-facts.md` (its facts cited as VT-n), `sb-code-map.md` (MAP), `makers-values.md`
  (MAK), `sim-trials.md` (SIM, its scripts beside it), `zbd-reply.md`.
- Earlier decisions touched: 2026-09-25 (the plugin times nothing against VT; scope §3, principle 12), I12 (VT decides), I21.3 (VT's delay is no
  cut), I23 and I26 (SB's holds through VT's delay and VT's "off"), W33 (the outdoor cut-off), F3 (a circuit run by other automation), W62 (the
  low-flow warning after 5 minutes; "W61 looks at it again").

## The owner's decisions

**The owner's words, or put to the owner and settled:**

- 2026-12-28, W61: two settings, start above X %, stop below Y %, Y lower than X or the form refuses. SB holds the boiler off itself, in every
  house. The limit always holds, with no way round it; a room alone may stay cold, and the form says so. SB gives out the limit, whether the
  boiler may start now, the reason and the sum. Offered only from the VT that asks a decider.
- 2026-12-28, W9: opt-in; never against an open window, VT off, "Stopped", the boiler heating other rooms, or a room above its setpoint. With the
  guard on, as many valves as its least sum needs; else the last one.
- 2026-12-28, W2 and W4: both off by default, each a fixed number the user sets, nothing worked out by itself. Put to the owner with no objection: the
  plugin acts, and the safeguards go before the least burn.
- 2026-12-31, "opcja a": this plan is written at once for VT 14. A yes to the plan, not to the code and not to a change of VT.
- 2026-12-31, "1i2 ok": W9 holds nothing on relays and `over_valve`. In W61 a relay that is on counts only after its actuator's opening time; off
  counts as 0; not known counts as 0. The owner was told that a room whose valve is not known "may wait longer for heat".
- 2026-12-31: ZBD's change is an order of its own. "Pamiętaj że zbd nie będzie odpowiadał za zabezpieczenie pieca" (ZBD will not answer for the
  boiler's safety). "pamiętaj że SB jeśli ZBD nie ma musi wysyłać to do VT" (without ZBD, SB must send it to VT).
- 2026-12-31, on VT's delay beginning anew after each hold and a few more starts in single runs: "to normalne" (that is normal).
- 2026-12-31, on valves run by SmartPI that may not reach the limit: "tak, i gdzieś będzie musiała być definicja jaka to wartość" (somewhere it
  must be defined what this value is). See "The limits".

**Our reading, not the owner's words:** no safeguard rests on VT, on ZBD or on what they are told. "No way round" is about the rooms' heat. The owner was not told
of three cases: rooms that never get heat because no opening can be read, the starts that the relay rule adds, and a tank heated by other automation.
They are questions 1 to 3.

## Facts

Verified on 2026-12-31: SB at `495f62d7` (paths under `custom_components/vtherm_smart_boiler/`), VT 14.0.0-beta1 (36e2b196) and 13.1.1,
`vtherm_api` 0.15.0, SmartPI 1.2.1, Home Assistant's `config_entries.py`. VT's code was read, not run.

### Smart Boiler today

1. A step runs every 10 s and at VT's changes (`control.py:2525`, `:2641`). `decide` follows the outdoor cut-off first, control on or off. A cut-off
   that holds is joined to VT's "Stopped", which ends I23, I26 and the rooms' claims on the water at once (`core/controller.py:896-955`).
2. Heating on or off is one function for both paths, `_want_heat` (`core/controller.py:1486`): fault, cut-off, VT's call, other automation, nothing.
3. In the recognition period (up to 10 minutes after a start or VT's reload) the last command goes on; only a fault turns it off
   (`core/controller.py:997-1003`). A rule put into `_want_heat` alone would not act there.
4. The cut-off gives its reason only while VT's helper is on (`_want_heat`). If VT is told "no", the helper goes off and that reason is lost.
5. W62 reads a room's valves and relays from the entities `entry_infos` names (`vtherm_link.py:866`, `:1206`), for a warning only: a room's widest
   valve, not a sum. A plain `over_climate` cannot tell. It warns after 5 minutes and looks at no flame (`core/alarms.py:1015`, `LOW_FLOW_HOLD_S`).
6. Nothing in control remembers when a burn or a pause began: `LastCommand` keeps heating, setpoint and the last write (`core/loop.py:525-568`).
7. A circuit run by other automation asks by an entity, or through its rooms (`core/controller.py:1528-1575`), also in "Stopped" and the cut-off.
8. SB closes a mixing valve it runs when no room of the circuit claims water, and for safety (`core/mixing.py:181-182`). A hold that ends the rooms'
   claims closes it; `mixing_closed` names those closed for safety only (`mixing_drive.py:326-328`).
9. SB already reads VT's activation delay (`vtherm_link.py:855`) and whether ZBD is enabled (`:457`), and hears entry changes (`feature_manager.py:239`).
10. A room marked "outside the boiler on purpose" gets its circuit's water, "e.g. a radiator kept open as a bypass" (`translations/en.json:306`); the
    low-flow warning counts its valve (`coordinator.py:3380`).

### Versatile Thermostat 13.1 and 14

11. One decider at a time; a second one is refused and the first stays. A VT that asks none raises `CentralBoilerDeciderNotSupportedError`
    (`vtherm_api/vtherm_api.py:243-296`). VT 13.0.2, the newest regular release, asks none.
12. VT asks on a change of its count, power or thresholds, at start, at its delay's end, or when a plugin requests it. Never periodically (VT-11). The
    question carries `threshold_decision`, what VT's own thresholds say. VT keeps its last state while its settings are unloaded.
13. `False`: VT's "off" at once, a waiting activation cancelled without an event; its activation delay then begins anew
    (`feature_central_boiler_manager.py:276-280`). `None`: VT's thresholds decide. `True` is obeyed even with VT's "Stopped" (VT-14 to 16).
14. Nothing in VT shows that a plugin decided, or why (VT-23): SB must show it.
15. Auto-TPI skips a cycle only where VT's boiler was on at no moment of the room's heating phase. A phase with heat for a part of it is learned as if
    all of it had come (VT-25 to 28). SB cannot change that.
16. VT 14: a valve-regulated room is "active" when a valve is open, whatever its head does. It calls the boiler only in mode heat, with `on_percent`
    above 0 and the valve open (`thermostat_climate_valve.py:425-452`).
17. **VT 14 does not count a valve or relay it cannot read as active** (`underlyings.py:419-433`, `:1677-1682`, `:2241-2244`): with a threshold by count
    its helper goes off by itself. **It goes on calling** for a plain `over_climate` by its head's action, and with a threshold by power for `over_switch`
    and `over_valve`, whose power comes from the algorithm (`feature_power_manager.py:389-403`). An unread regulated valve adds none (`sensor.py:1088-1116`).
18. The largest opening the user set for each valve, `max_opening_degrees`, is a text like "80,100" in the thermostat's own settings, which `entry_infos`
    hands over (`config_schema.py:91-92`, `base_thermostat.py:361-369`). So is `max_closing_degree`, one whole number for the thermostat, 0 to 100,
    normally 100 (`config_schema.py:93-95`, `:118-120`): VT writes a "closed" valve to 100 minus it, and calls it open only above that. Both for a
    valve-regulated `over_climate` only; for `over_valve` the entity's `max` counts.
19. The valve hook can keep a valve open, but VT never closes it afterwards by itself: it compares its own demand, which has not changed, and writes
    nothing (`underlyings.py:1707-1724`); nor when the room goes off or SB is gone (VT-37 to 46). VT's repair would; it is off by default.

### Home Assistant and Zone Boiler Demand

20. A new config entry is announced before it is set up, one switched on or off before its reload, a removed one after its unload
    (`config_entries.py:2387-2388`, `:2711-2724`, `:2413-2440`).
21. ZBD registers as decider at the end of its setup. Refused once, it stays "taken" until its own reload (VT-74 to 78). Not working, it answers `None`.
22. ZBD's project proposes to read one sensor of SB's, "heating held", picked by the user; it passes `on` to VT as "do not heat" (`zbd-reply.md`).

### Makers and literature

23. **Actuators.** Thermal ones open in 3 to 4 minutes (Danfoss TWA-A: about 3), one 24 V type in 5 to 6 (Afriso TSA, search extract). Floor controllers
    wait 2 to 5 minutes, mostly 3, before pump and boiler (Salus PL07, Rehau STAR 20, both read) (MAK Q1).
24. **Least flow.** 155 l/h at 5.4 kW to 750 at 26.2 kW (Intergas HReco, read); 450 l/h (Viessmann Vitodens 200-W); several modern boilers ask for none
    (MAK Q3). A 1.5 kW radiator takes 65 l/h at a drop of 20 K, so 50 % of one valve would be some 30 l/h, if flow followed the opening. It does not.
25. **Percent and flow.** No maker's curve was found for a radiator valve with a head run in percent. One user found the radiators cold up to an opening of
    11 to 22 % (VT's issue 2345), another up to 18 % (discussion 2369).
26. **No product was found with such a guard,** or with a valve held through the overrun (MAK Q5). The nearest (search extracts): KNX actuators start the pump
    once a valve's command passes a limit, with hysteresis (Feller); Loxone by the average opening (users: 30 %). Makers ask for a bypass (Worcester TB 0159).
27. **What the boiler does by itself** with too little flow: lowers its power, stops, waits 5 to 10 minutes, starts again (MAK Q3). Its frost guard is not the pipes'.
28. **Lost readings.** Radio thermostats heat for 20 % of the time when the signal is gone (Honeywell, an option; Heatmiser; search extracts) (MAK Q7).
29. **Too hot.** Makers stop 3 to 6 K above the setpoint (Weil-McLain, read; NREL) (MAK Q6).
30. **Pause:** from the factory 2.5 to 5 minutes (Intergas 5, read; Ariston 2.5), Vaillant ecoTEC 20, 2 to 60 (read) (MAK Q6). **Pump overrun:** mostly 5
    (Vaillant, Worcester/Buderus, IBC; Wolf 4; Raypak 7, 3 to 10); one ATAG user saw about 15 (MAK Q4).

### Our trials

31. The project's simulator, 17,500 runs, no VT, no plugin code: directions are firm, sizes not (SIM §2). Its water always flows fully: a real guard acts more.
32. **X 50 / Y 25, valves in percent,** a day (SIM §3.1, §3.8). Y does the work (Y 15 leaves 13 to 18 minutes); above X 50 only the holds get longer.

    | Valves in the model | Burning against nearly shut valves, worst house | Held, mean / worst | Starts more, mean / worst | Worst room colder |
    |---|---|---|---|---|
    | simple | 39 → 2 min | 63 / 286 min | none more | up to 0.07 K |
    | nearer to real ones | 508 → 10 min | 206 / 710 min | −2.9 / +2 | 0.03 / 0.12 K |

33. **Relays,** starts more a day than with no guard, mean / worst; last column minutes a day against shut valves. Three rooms only,
    VT's threshold at one device, its delay 0:

    | House | "On" counts after 180 s always; stop after 120 s | the same; stop after 300 s | "On" counts at once while heating; stop after 120 s | Burning then (with no guard) |
    |---|---|---|---|---|
    | radiators, 10-min cycle | +28 / +93 | +6 / +59 | −3.1 / 0 (VT's threshold at two devices: −1.3 / +1) | 1.4 / 6.9 (6.6 / 47) |
    | radiators, 5-min cycle | +113 / +202 | −13 / +13 | −4.9 / 0 | 0.2 / 1.5 (5.4 / 31) |
    | radiators, 15-min cycle | +13 / +65 | −1.2 / +3 | −1.8 / 0 | 0.6 / 3.0 (3.0 / 16) |
    | floor, 15-min cycle | +18 / +52 | −3 / +0.5 | −3.9 / −0.5 | 2.7 / 12.8 (9.4 / 35) |
    | relays and percent mixed | +0.5 / +3 | −0.4 / +2 | +0.3 / +3 | 0.2 / 1.3 (4.1 / 30) |

34. **All openings lost** for 12 h at −10 °C and counted as 0: rooms at 8 °C; with the guard let go 18 °C. **The trial let VT go on calling.** By fact 17 that
    holds only for plain `over_climate` heads, a threshold by power with relays or `over_valve`, or a ZBD that still calls. With valves VT regulates, by
    either threshold, and with relays by count VT stops by itself, guard or no guard, and the 8 °C is VT's own doing. One valve lost: no harm.
35. **A room calling alone, its integral held,** opens to X only by getting colder, by about (X − its opening) ÷ its gain. At SmartPI's safe gain (0.55 per
    K) X 50 takes 0.5 K and at most 1.4 h (6 h in a well-insulated house), X 100 0.9 K and 3 h (21 h). At the smallest gain (0.10) X 50 takes 7 h, or 51 h.
    **Above 100: never.** With several rooms: at most 0.07 K.
36. **W9.** The last valve shuts while the burner burns at most once a day, nearly always when the setpoint drops in the evening, the room then about 1 K
    above its new setpoint. Pump against shut valves today, worst house: 7 minutes a day with valves in percent, in the simple model (with real valves
    perhaps far more), 170 with relays, where W9 holds nothing.
37. **W2** of 3 / 5 / 10 minutes: 0 / 0.3 / 0.9 starts a day fewer of 104; most short burns are ended by the boiler's own thermostat. It does something
    with relays or floors where SB's hold of VT's "off" is 0: 9 to 36 fewer on average, up to 122 in one house; beside the guard 1 to 17, up to 59, tried only with a
    wait of 300 s. SB sets that hold to 0 only where VT has a delay and seldom calls again within 3 minutes (I26); the trial did not pick such houses. With all valves shut 8 kW heats 5 l of water by 10 K in 20 s.
38. **W4** of 3 / 5 / 10 minutes from the end of heating: 2.5 / 5.8 / 9.9 starts fewer on average, up to 46 / 116 / 145 in single houses; the worst room 0.01 /
    0.02 / 0.13 K colder. Counted from every flame-out, 10 minutes cost up to 1.2 K. The trial of 2026-11-26 (scope §11) found no gain with 3 minutes.

### Assumed, or not found

- That a regular VT 14 will be as 14.0.0-beta1 in what is used here, and when it comes.
- That a switch VT drives in an `over_switch` room is an actuator that opens in about 3 minutes. A motor valve opens in 15 s; SB cannot tell them apart.
- That an entity still showing an old opening is right: steady values are not reported again over MQTT and ESPHome, so an age limit does not help.
- Not found: a measured opening time of a radiator valve head; a flow by opening; a pump's time to damage; a published trial of a least burn or pause.

## The rules

**"A room asks"** (R5, R11): it is in mode heat and VT's power hook told a share above 0; a plain `over_climate`: VT's action is "heating". Not VT's
"active": false where a valve cannot be read (fact 17). **"SB heats for the rooms":** heating is on for any cause but a circuit's own entity (R8).

### W61, the guard

- **R1. The sum.** Every single valve counts in percent points: two valves at 20 % are 40. A device two rooms name counts once. See "Which openings count".
- **R2. A relay** counts as 100 once on for 180 s; while SB heats for the rooms at once; off is 0 at once. (W61-Q2; the owner's rule by the word: always after 180 s.)
- **R3. Start and stop.** While SB does not heat for the rooms, it starts only with a sum at X or above, so also after any stop with a sum between Y and X. While
  it heats, it goes on down to Y, the boiler's own relights included; a sum below Y for **120 s** without a break turns heating off. (W61-Q2 (b): 300 s.)
- **R4. An opening not known counts as 0,** at once (the owner). No "last known value": in a burn R3's wait already covers a dropout under 120 s.
- **R5. The guard steps aside** where **no room that asks has a known opening.** One rule for valves that are lost and for rooms that can never tell (W61-Q1). One count, from 0 to 10
  minutes: forward while at least one room asks and none that asks has a known opening; back at the same pace while one that asks has one; standing while no room asks, and 10 minutes of that
  without a break set it to 0. **At 10 minutes the guard steps aside, at 0 it is back,** by R3. So a loss under 10 minutes, or many short ones, change nothing; a head that heats in short
  bursts gets its heat; and nothing goes to and fro. A shut valve in a room that asks for nothing does not count as known; one valve read of a room's two does. Ten minutes is the
  plugin's grace for a lost room.
  *What it does not cure:* one room that asks, can be read and opens too little keeps the guard in force, and the rooms that cannot tell wait with it.
  *Rooms behind a mixing valve closed for safety* take no part here, neither as asking nor as known: nothing starts for them alone, and they keep nobody else waiting. Where only such rooms ask, the guard is back at once.
- **R6. After a start.** R5's count begins at 0. While SB does not heat, what is not read yet is 0. A kept "heat" goes on; R3's wait begins once every device was read, at the latest 10
  minutes after the start. A relay found on counts from the step that first saw it. While VT reloads, the devices named last go on being read, a relay by its own
  state, and who asks stands as last told.
- **R7. Held means off,** on both paths and every circuit, whatever VT, a hold of SB's or a room says; in the recognition period too, as for a fault. Only R8 passes.
- **R8. A circuit run by other automation that asks by its entity** goes through the guard, as through the cut-off (W61-Q3); the rooms still need X for their own
  start meanwhile. One that asks only through its rooms does not go through.
- **R9. Followed at every step,** acting only while SB controls. It never raises. An unusable stored value switches it off, with a repair issue; control runs (as W33).
- **R10. A valve SB holds open (W9) never counts,** for a start or for going on.
- **R11. Two warnings,** their numbers ours, provisional. *A long hold:* an hour in which SB commanded no heating while the same room asked and stayed 1 K or more
  below its setpoint (or its temperature is not trusted), whatever the mix of guard, pause and VT's delay after them; the off parts of its cycle are bridged. Where VT
  would not have called either (R18) for longer than one cycle, the hour starts anew. It names the rooms, the sum and X. In the trials the worst lone room was about
  0.5 K down at X 50. *Lost openings:* a valve or relay of the sum not readable for 10 minutes, whether or not its room asks; it names them, and says if R5 acts.
- **R12. A relay's opening time and VT's delay run together.** Where the sum would reach X with every relay that is on counted in full, SB alone waits for the 180 s:
  "Heating held" is off, VT gets `None` and may begin its delay, `may_start` is `false`, the reason "a valve is still opening". The start comes at the later of the two.
  **The limit that stays,** for the form and the guide: a relay on for less than 180 s never starts the boiler alone. That is a share under 30 % in a 10-minute cycle,
  under 60 % in a 5-minute one. A VT delay above 180 s raises it, as today: 300 s ask for 50 % of 10 minutes. For valves in percent VT's delay begins once X is reached.
- **R13. The same for a hold whose end SB knows,** the pause and R5's 10 minutes: the sensor turns off, and VT is no longer told "no", one activation delay before that
  end, where SB knows the delay. SB holds the boiler to the end by itself. For R5 not before its count
  stands at 5 minutes and only while it goes forward, or each short dropout would make the sensor flicker; a VT delay above 5 minutes then ends that much later.
- **R14. The low-flow warning** (W62) keeps its 5 minutes while the burner burns or its flame is not known. With the flame known out it comes at **10 minutes** of the
  same stretch: twice the makers' commonest overrun and the top of Raypak's range (fact 30), so that an ordinary overrun does not warn. The ATAG's 15 still does.
  Once given, the warning stays to the end of its stretch, also where the flame goes out in it.

### W4, the least pause

- **R15.** It counts from the step at which SB turns heating off, for any reason, not from a flame-out. Until it is over nothing starts: no VT, circuit or frost call.
- **R16.** It never stops a burn and never touches hot water. Only a take of control with no stored stop has no pause before it.

### What is told

- **R17. The reasons,** in the order of "Who wins": fault, pause, guard, cut-off, then VT's. A hold of SB's is the reason only while VT would call; else VT's own reason.
- **R18. Whether VT would call:** where SB is the decider, the last `threshold_decision` VT handed over (fact 12). Beside ZBD or another decider, and before VT first asked,
  SB does not know it: there VT's helper on, or a room that calls, decides, and SB's hold may be named where VT's threshold was not reached. It mends W33's reason (fact 4).
- **R19. "Gives no heat" is on during a hold of the guard and in a pause,** while a room calls. It is true, and principle 4 asks for it: left off, SmartPI would learn
  from heat that never came. The cost, a held integral and a lone room slower to reach X, is small at X 50 (fact 35). With VT told "no" the sensor would be on anyway.
- **R20. Two exceptions, so that it does not flicker.** While only a relay is still opening (R12) it keeps its value: an opening time is part of every start, not a cut
  (I21.3). And VT's delay right after a hold of SB's belongs to the same gap: it stays on until heat comes.

## Which openings count

| Circuit or room | In the sum | Held by the guard |
|---|---|---|
| Straight from the boiler, or behind a fixed valve | every valve as it stands | yes |
| Behind a mixing valve SB runs, open | as it stands | yes |
| The same, closed **for safety** | 0, for going on and for a start: no water passes, and a start would only be stopped again. Its rooms take no part in R5 | yes |
| The same, closed because no room claims water | while SB heats 0. For a **start** as it stands where a room of the circuit calls: the hold itself closed that valve (fact 8), and SB opens it once the boiler heats. With no room calling 0: it would stay closed | yes |
| Second circuit the boiler mixes itself | every valve as it stands; one sum for the house | yes |
| Circuit of other automation, its rooms in VT | their valves as they stand | where it asks through them, yes |
| The same, asking by its entity (a tank, a fan heater) | nothing: its way is not known | no (W61-Q3) |
| A room marked "outside the boiler on purpose" | its valve as it stands. No way round: water does flow there, and that is what the limit asks | it never calls |
| Valve-regulated `over_climate`, `over_valve` | each opening entity over its own maximum | yes |
| `over_switch` (`switch`, `input_boolean`) | R2; each relay by its own state, "inverted" respected | yes |
| Plain `over_climate` | nothing, it cannot tell. The form names these rooms: calling alone they get heat only after 10 minutes, beside a room that opens too little not before the sum reaches X (W61-Q1) | yes |
| "Bypass or low-loss header" ticked | as above | yes, if switched on; the form says such a house does not need it |
| Hot water | – | never touched |

**Small openings.** A valve at or below VT's own closed position (100 − `max_closing_degree`, fact 18), or at or below 5 % (the low-flow warning's limit), counts as 0.
Otherwise six rooms at a "closed" of 10 % would make 60. A `max_closing_degree` that is missing or no number counts as 100. Everything above counts as it is, though some
valves let no water through up to 18 or 22 % (fact 25): no source gives a limit, and it differs from valve to valve. Whoever knows it sets VT's least opening.

## The limits: where they are and how to choose them

**Settings → Control mode → "Start only with enough valves open".** Switched on, two numbers appear:

| Setting | Starts at | Range | Refused |
|---|---|---|---|
| Start from (X) | 50 % | 20 to 100 %, step 5 | outside it, or no number |
| Stop below (Y) | 25 % | 5 % to X − 10, step 5 | above X − 10, so also equal to X or above it |

**What the numbers follow from.** 50 / 25 ended the burning against nearly shut valves in the trials (fact 32). The one user found with such a rule has 50 / 35 (VT's
discussion 2369). The makers' flows would ask for 100 to 150 %, by a very weak reckoning (fact 24); above 100 a room calling alone never gets heat. So the limit is a
compromise: it ends burning against nearly shut valves; it does not promise the maker's flow.

**How to choose X,** in the form in short and in the guide in full:

1. Valves in percent, with SmartPI or without: 30 to 50 %. Not above 50 until the rooms have learned: SmartPI opens a valve further while a room stays cold, but not while it
   knows that there is no heat, so in a hold the valve opens only as the room cools (fact 35).
2. Never above what a room that must be able to call alone may open in VT. SB reads the largest openings (fact 18), and **the form lists the rooms whose valves together
   cannot reach X.** It does not refuse: the owner accepted that such a room may stay cold. A text it cannot read counts as 100, and the form names that room.
3. Relays only: X makes no difference, one open relay is 100. Cycles of 10 minutes or longer: with 5 the worst rooms got 0.3 K colder, and a lone room needs a share of 60 %.
4. VT's own activation delay runs beside a relay's 3 minutes, so up to 3 minutes it costs relay rooms nothing. With valves in percent it may be 0.

**The least pause, in the same section, advanced level:** off, or 3 to 10 minutes, step 1; 5 when switched on.

**Not shown:** the guard and the least pause, where VT asks no decider. One already stored is shown, goes on acting and can be switched off: an older VT put back must not take
the boiler's protection away. **Refused:** the guard, where no room can tell its opening.

**The texts, in outline** (at most 240 characters each; the wording is W61.8's and W4.2's):

| English label | Polish label | What the text must say |
|---|---|---|
| Start only with enough valves open | Start dopiero przy otwartych zaworach | adds up all valves; no bypass; a room calling alone that does not open so far stays cold, in frost too |
| Start from a sum of | Start od sumy | an open relay is 100 %, after 3 minutes; not above what a lone room can open |
| Stop below a sum of | Stop poniżej sumy | about half of the first; after 2 minutes below it |
| (a line: rooms that cannot tell) | | their names; alone they get heat 10 minutes late, then with no guard; beside rooms that open too little they wait with them |
| Least pause after heating | Najkrótsza przerwa po grzaniu | for boilers that start often, with relays or floor heating; rooms wait longer, in frost too; fan convectors cool in minutes; a boiler with a timer of its own waits twice |

All are off by default, so there is no migration and no notice. The form and the reader of stored values share one check.

## Who wins

The first row that applies decides. Both paths alike unless said.

| # | Situation | Water path | Relay path |
|---|---|---|---|
| 1 | Control off, handed back, latched, blocked | SB writes nothing, or hands back. No guard or pause of SB's acts; a thermostat may heat | the same |
| 2 | Boiler link lost | stale: nothing is written, not even "off"; after 5 minutes a hand-back, as today | does not apply: the link is the relay |
| 3 | The boiler's fault | off, also in the recognition period | the same |
| 4 | VT's "Stopped" | ends I23, I26 (and W2) at once. It decides no more than that: VT's own "off" then stands, and row 7 may still heat, as today | the same |
| 5 | Recognition period | the last command goes on and nothing new starts; rows 3 and 8 still turn it off | the same |
| 6 | Least pause (W4) | off, for every asker | off: the relay stays off |
| 7 | A circuit of other automation asks by its entity | on, through rows 8 and 9 (W61-Q3; F3) | the same |
| 8 | Guard held, or a relay still opening before a start (W61) | off; I23, I26 (and W2) end | the same |
| 9 | Outdoor cut-off (W33) | off; a circuit of other automation that asks through its rooms still heats, as today | the same |
| 10 | VT's helper on | on | on |
| 11 | VT waits its delay while SB heats (I23) | stays on | the same |
| 12 | VT's "off", its first moments (I26) | stays on for the hold in force | the same |
| 13 | Least burn (W2), only on W2-Q1 (a) | stays on to its age, unless the water is too hot | only with a water temperature |
| 14 | A circuit of other automation asks through its rooms | on | on |
| 15 | Anything else | off | off |

**Hot water** is the boiler's own. A running draw ends rows 11 to 13. Rows 3, 8 and 9 turn heating off and leave hot water alone; the pause goes on counting. **Two holds:** the
upper row's reason is shown; heating comes back once none holds. **In the recognition period** what the guard turned off stays off to its end, as with a fault.

## What Smart Boiler gives out

One `binary_sensor`, **Heating held** (`heating_held`), made where control is set up and the guard, the pause or the cut-off is on.

- **On:** were VT to call now, no heat would come, not even once VT's activation delay is over, because SB holds it back (W61, W4, W33). With the guard: SB does not heat for the
  rooms, the sum is below X and the guard has not stepped aside (R5). It does not look at whether VT calls, nor at the flame or the pump.
- **Off:** SB holds nothing back; so also while the guard stands aside (R5), while only a relay is opening, in a burn with a sum between Y and X, with control off, handed back, at a fault, in hot water.
- **Unavailable:** SB does not know: before its first step after a start, and after a step that failed.

| Attribute | What it holds |
|---|---|
| `reason` | `valves_too_closed`, `least_pause`, `outdoor_cutoff`; none while off |
| `may_start` | whether SB would heat now if VT called: also `false` at a fault, while a relay opens and in the last moments of a hold (R12, R13); none while SB does not control |
| `start_above`, `stop_below` | X and Y; none with the guard off |
| `openings_sum` | the sum now, in percent, as it counts now |
| `openings_not_known` | how many valves count as 0 because they cannot be read |

Why the state is not "the boiler may start": in a burn with a sum between Y and X it would read "no", and ZBD would stop a burn that may go on. The owner's four values (2026-12-28)
are all in the attributes. The outdoor cut-off keeps its own sensor.

## Smart Boiler as Versatile Thermostat's decider

- **R21. When it registers:** control is set up; the guard, the pause or the cut-off is on; no enabled ZBD entry exists. Last in the setup, taken away by `entry.async_on_unload`. The
  test is the registration itself: refused as not supported, SB is no decider and everything else works the same.
- **R22. The answer comes from memory:** `False` where "Heating held" is on, else `None`. Also `None` before the first step, with control off, blocked or handed back, and at an error
  inside. Each question's `threshold_decision` is kept for R18.
- **R23. Never `True`.** VT obeys it even in "Stopped" (fact 13), and SB has no use for it. So where VT itself stops calling (fact 17), R5 brings no heat.
- **R24. SB asks VT to decide anew** whenever its own answer changes, never inside an answer. Refusals (not configured, not supported) are caught; VT asks by itself once it can.
- **R25. The helper off by SB's own "no" is not "VT does not call":** not for the reasons, not for "Gives no heat", not for I26's samples, nor for the analyses (table below).
- **R26. A circuit of other automation** that SB heats on its own is not told to VT.

| What happens | What Smart Boiler does |
|---|---|
| ZBD is there at the start | never registers. ZBD reads the sensor and tells VT |
| ZBD is added or switched on | leaves the place at Home Assistant's announcement, before ZBD's setup begins (fact 20). Until ZBD registers VT's thresholds decide; SB's holds go on |
| ZBD is switched off | the announcement comes before its unload, so the place is still taken: SB tries again at its next steps until it is free |
| ZBD is removed | registers at the announcement |
| ZBD is there but fails, or was not given the sensor | SB holds the boiler all the same. VT's helper may stay on, and Auto-TPI may learn from cold cycles. The guide says to pick the sensor in ZBD |
| Another plugin holds the place | the same; SB tries again once nobody is registered. Diagnostics show who tells VT |
| Another plugin comes later | VT refuses it: SB has the one place. The changelog and the guide say so |
| VT reloads | the registration stays (VT-21); SB looks at each step whether it is still the one |
| SB's settings are saved (a reload) | VT's thresholds decide for some seconds: at most one more VT delay, and no start, as SB holds the boiler |

**ZBD's side is its own project's order,** not a step here: read the sensor, pass `on` on, register again once the place is free. It should go out before this or with it. Without it
Auto-TPI learns wrong in houses with ZBD; the boiler is protected all the same.

## VT 14: "this room wants heat"

- **R27. For a valve-regulated room outside "auto"** `zone_wants_heat` and `zone_calls` get one more condition: the share VT applied is above 0. With mode heat and `device_active`, which
  both have today, that is VT 14's own rule (fact 16). The share is the one VT's power hook tells (`ZoneState.on_percent`), not VT's live `on_percent`, whose reading acts on the regulation
  (`vtherm_attributes.py:30-35`). Share not known: as today. A valve SB holds (W9) never makes a room call. Every other kind of room stays as it is.
- **No look at VT's version is needed,** so it changes something on VT 13 too, with every option off. On VT 14 the two functions then agree. Up to 13.1 each keeps today's answer, less a
  room at a share of 0: `zone_wants_heat` still needs the head active there, and `zone_calls` still takes VT's "heating" for an open valve with an idle head (W32). One case differs from VT
  14: a room with several heads of which one is off (VT-63).
- **Without it, on VT 14,** a room that wants none would light the boiler through a circuit of other automation that asks by its rooms (`core/controller.py:1565`), turn "Gives no heat" on
  (`control.py:743`, `:6545`), keep its claim on the water (`core/water.py:131`), and be named by the resting relay's notice (`control.py:6752`), the settings' count and the page. The comfort
  correction (`core/controller.py:2044`, not offered now) takes the same rule; the history's own copies (`core/history.py:439`) stay.

This is W59 for these rooms. Its worry, a boiler lit more often for a room nearly warm, is VT 14's own rule from now on; the guard is the safeguard W59 asked about.

**🔒 The pins** (`VT_TESTED`, CI, `vendor/`) move only once a regular VT 14 is out, was checked, and the owner says yes.

## What tells something wrong today, and its cure

"Held" is a new recorded series, beside the cut-off's (`core/history.py:113`): "Heating held", and a relay's opening time (R12) as a kind of its own. "A hold" here means both.

| Feature | What would be wrong | The cure |
|---|---|---|
| Heat call, its event, the assistants, the page, the journal | "rooms call, VT does not"; with a relay opening "VT calls, no heat" | R17's reasons; the journal notes a hold's start and end, not each relay's opening |
| "Gives no heat" | the wrong reason; off in VT's delay after a hold | R19, R20 |
| "Rooms can never call alone" (`core/zone_call.py`) | advises lowering VT's threshold | hours held are left out |
| "Rooms keep calling", the last stop (`core/stops.py`) | a hold told as a rest, or as a call with heat | a hold while a room calls is neither |
| Where the starts come from (`core/starts.py`) | blames VT's cycle | a start after a hold gets a trigger of its own |
| Frequent starts (`core/alarms.py:335`) | the text blames the call | names the guard where most starts follow its holds |
| Unstable ignition (`core/alarms.py:410`) | a burn SB cut counts as a failed one | burns ended by SB's command do not count |
| Breaks; hysteresis from burns (`core/breaks.py`, `core/daily.py`, `core/water_bands.py`) | SB's stop read as the boiler's own | spans held, and burns ended by SB, are left out |
| Long burn without warming (`core/long_run.py`) | a hold is a gap, or ends the run early | held time ends no run and adds nothing to it |
| No sign the boiler heats (`core/heat_sign.py`), the relay's proof | their time starts anew after each hold; with short burns never complete | kept: no false alarm. The guide says so |
| I26's learned length (`core/off_hold.py:163`) | SB's own "no" taken for VT's "off" | an "off" inside a hold, and the return after it, are no samples |
| The building's heat loss (`core/building.py`) | hours held bend the fit | a day held for over 6 h in all while a room called is left out; W33 goes on leaving out any day. Leaving out each day with a short hold would leave no fit. 6 h is ours |
| Low-flow warning (`core/alarms.py:1015`) | tells of an ordinary overrun after the guard's stop | R14 |
| VT's Auto-TPI | learns from cold cycles | R21, R22; a part-heated cycle cannot be cured (fact 15) |
| VT's plugin for heating failures (1.1.0) | reads a room's share and temperature, not the hold: a room held for long may be told as failed, and VT then stops Auto-TPI there (VT-31) | none in SB; one line in the guide |

## Restart, unload, crash

| What | Guard | Pause |
|---|---|---|
| Home Assistant restarts | R6: a kept "heat" goes on and is judged once every opening is read, or after 10 minutes; else held until X | the moment of the last stop is stored with the last command (a new optional field); missing: no pause |
| VT reloads | R6 | goes on |
| SB's settings saved | as a restart | from the store |
| SB unloaded or removed, Home Assistant stopped | the hand-back, as today. A thermostat may then heat against shut valves: the guide says so | none |
| A step of SB's fails | as today; the sensor turns unavailable, the answer to VT `None` | the same |
| The clock set back | a wait that began later than now counts from now | the same: never longer than set |
| A VT that asks no decider put back | acts on; VT cannot be told | acts on |

## Questions to the owner

### 🔒 W61-Q1 — rooms whose valve cannot be read

**The problem.** You decided that an unknown opening counts as shut, and that such a room may wait longer for heat. Counted strictly, some rooms would not wait longer but never get any: a
room with a smart head that VT only gives a temperature (it never tells its opening), when it calls alone; and every room when the radio network fails. Where VT regulates
the valves itself, and with relays where it counts devices, it stops calling by itself when it cannot read them, and no choice here helps. The choice matters where VT, or Zone Boiler Demand, still calls. In our trial of that
case, 12 hours at −10 °C, the rooms fell to about 8 °C.

- **(a) After 10 minutes the guard steps aside,** when none of the rooms that ask for heat has an opening that can be read, with a warning where a valve was lost. Heating then works as
  today, and the boiler protects itself. The guard is back once a room that asks could be read for 10 minutes, or none asked. The cost: such a room gets heat 10 minutes late, again at each new
  call after a longer break, and then without the guard. **And it is not helped while another room asks that can be read but opens too little:** then all wait until that room's valve and
  the others reach the limit, or it asks no more. The warning about a long hold tells you.
- **(b) It stays strict:** no heat until enough valves can be read. Safest for the flow. A room with such a head never gets heat alone, and a house nobody is in may freeze.
- **(c) The guard cannot be switched on in a house with such heads;** for lost valves it stays strict. The clearest, but it takes the guard from many mixed houses.

**Recommendation: (a).** A boiler with too little flow turns itself down and stops; a frozen pipe does not mend itself. It fits what you were told, "may wait longer", and the plugin's
standing rule: "Missing data never switches heating off by itself". **The question: (a), (b) or (c)?**

### 🔒 W61-Q2 — a relay just switched on, while the boiler already heats

**The problem.** You decided that a relay counts as an open valve only after about 3 minutes, and as shut the moment it goes off. Radiators on relays take turns: one opens as another shuts.
In between, the plugin would see "nothing open" and stop the boiler, though water still flows. In our trials this added as many as 93 more starts a day with 10-minute cycles, and 202 with
5-minute ones.

- **(a) The 3 minutes count only for a start.** While the boiler already heats, a relay switched on counts at once. The boiler stops after 2 minutes with too little open. In our trial houses, with three
  rooms, on average 1 to 5 starts a day fewer than with no guard, at worst 1 more; where relays and percent valves are mixed about as many as today, at worst 3 more. Burning against shut valves in the worst house: radiators 7 minutes a day instead
  of 47, floors 13 instead of 35. The cost: for up to 3 minutes the boiler may heat while the next valve still opens.
- **(b) As you decided, with a longer wait:** the boiler stops only after 5 minutes. On average hardly more starts, in single houses up to 59 more a day.
- **(c) As you decided, with 2 minutes.** The strictest on flow, and by far the most starts.

One limit stays in all three: a relay on for under 3 minutes never starts the boiler alone. A lone room gets no heat below 30 % of a 10-minute cycle, or 60 % of a 5-minute one.

**Recommendation: (a).** It costs almost no starts, and the second valve is already on its way. **The question: (a), (b) or (c)?**

### 🔒 W61-Q3 — a tank or a fan heater run by another automation

**The problem.** You said the limit always holds. The plugin also knows circuits that another automation runs: a hot-water tank, say, that asks for the boiler by its own entity. Its valve is
in no room, so the plugin does not see it open. In summer all radiators are shut and the sum is 0: with no exception the tank would never get hot.

- **(a) Such a circuit goes through the guard** while its own entity asks, as it already goes through the outdoor cut-off. Rooms still need the limit. The cost: the plugin trusts that this
  circuit opens its own way for the water.
- **(b) The limit holds for it too.** Simple and strict, but the tank stays cold whenever the rooms' valves are shut.
- **(c) A tick for each such circuit,** "has its own way for the water". The most exact, and one more setting to miss.

**Recommendation: (a). The question: (a), (b) or (c)?**

### 🔒 W9-Q1 — the last valve held open until the pump stops: build it now?

**The problem.** The aim is that the pump does not push against shut valves after a burn. VT does not close a held valve afterwards, so the plugin would have to close it itself, also at a
restart and after its own failure; where that fails, a radiator stays warm until VT next moves it. And it would seldom act: about once a day at most, in houses with valves in percent. There our
trial saw the pump work against shut valves some 7 minutes a day; with real valves it may be far more, which nobody has measured. With relays it is up to 170, but there you decided to hold
nothing. Your condition "never in a room above its setpoint" leaves almost no case, since a valve shuts because its room is warm: it would have to allow about 1 °C.

- **(a) Build it now,** as the last step, with that 1 °C and a plan of its own. The largest and riskiest part of this work, and the first time the plugin writes a room's valve.
- **(b) Put it off until W10 has counted,** in real houses, how long the pump runs against shut valves. Until then the guide speaks of a bypass. Nothing else here waits for it.
- **(c) Drop it.**

**Recommendation: (b).** The numbers do not speak for it today; real houses may. **The question: (a), (b) or (c)?**

### 🔒 W2-Q1 — the least burn: build it, put it off, or drop it?

**The problem.** You decided to have a setting that keeps heating on until a burn is 3 to 10 minutes old. In most of our trial houses it saves almost nothing: at 10 minutes, 1 start a day of 104. Most short
burns are ended by the boiler itself, and the plugin already holds the boiler through VT's brief "off". **It does save starts in one kind of house:** relays or floors, where the plugin has given up that hold, because VT
has a delay and seldom calls again soon. There the trial saw 9 to 36 starts a day fewer on average, up to 122 in one house; beside the guard 1 to 17, up to 59. With the guard's wait of 2 minutes (W61-Q2 (a)) it was not
tried and would be less, as the least burn could go on for 2 minutes at most once all relays are off. How many real houses are like that we do not know. It needs the guard or a bypass, or it would push heat against shut valves.

- **(a) Build it as decided,** off by default, with a text that says which houses it is for. About 500 lines with their tests.
- **(b) Put it off** until real houses show, by the analyses the plugin already has, how many short burns VT ends. Nothing else here waits for it.
- **(c) Drop it.** One setting less to understand; the least pause also saves starts in houses of relays or floors.

**Recommendation: (b).** The gain is there only in some houses, and the plugin can count it before we build. **The question: (a), (b) or (c)?**

## Settled here, to be approved with the plan

1. **X 50, Y 25; X at most 100; Y at least 10 below X.** A little stricter than "Y lower than X": a small gap at a large X added starts (SIM §3.1).
2. **180 s, 120 s, 10 minutes, 1 h with 1 K, 6 h** are fixed values, not settings, each with its source or marked as ours; scope §7's table, provisional (K4).
3. **"Start above X" is taken by the word** (R3): once SB has stopped, X is asked for again, also between Y and X. The boiler's own relights in a burn are free: asking for X there gave three to
   eight times as many stops. Between "by the word" and a stop that lasts only below Y the trial saw next to no difference (SIM §3.7).
4. **What counts as shut:** VT's own closed position, and anything up to 5 %.
5. **Warnings.** Two new ones (R11). The low-flow warning waits 10 minutes in the overrun (R14): that changes the owner's 5 minutes of 2026-12-28 for that part only.
6. **W33 is told to VT too:** Auto-TPI no longer learns from its cold cycles, and after the cut-off lets go VT waits its delay once more. **So SB takes VT's one decider place in every house without
   ZBD where only the cut-off is on,** which it is by default; a third plugin that wants the place is then refused by VT. In the changelog.
7. **R27 acts with every option off, on VT 13 too:** a valve-regulated room at a share of 0 no longer counts as calling.
8. **A pause holds a tank and a frost call too** (R15): 10 minutes at most, by our reckoning under 0.2 K.
9. **The least pause is hidden on a VT that asks no decider,** though SB could act without one: VT would go on believing the boiler heats. An older VT put back does not switch off a guard or pause
   already set: "offered only from" is read as offered, not as acting.
10. **On W2-Q1 (a) only:** the least burn needs the guard or "Bypass or low-loss header", and stops at 5 K too hot (makers: 3 to 6).

## Steps

One agent a step, core first. Sizes are our estimates in changed lines, code / tests.

| Names the coder and the test writer both use | |
|---|---|
| `core/valve_guard.py` | `GuardConfig`, `GuardState`, `Opening` (percent, relay, on since, mixed, room asks), `guard_problem`, `follow_guard` |
| `core/least_times.py` | `LeastTimes`, `times_problem`, the pause; pure |
| `core/controller.py` | `Reason.VALVES_TOO_CLOSED`, `VALVES_OPENING`, `LEAST_PAUSE`; `ControlInputs.openings` |
| `boiler_decider.py` | the one module that registers with VT |
| Settings; entity | `valve_guard`, `valve_guard_start`, `valve_guard_stop`, `least_pause`; `heating_held` |

**First pull request: the guard, the sensor, the decider, VT 14's rule**

- **W61.0 🔒 The owner's answers, and the owner's yes to the code.**
- **W61.1 The room's call by VT 14's rule** (R27), in `core/demand.py`; its callers checked one by one. 40 / 150.
- **W61.2 The openings** in `vtherm_link.py`: each device with its reading, not a room's widest; the largest openings and the closed position from VT; the devices kept through VT's reload; rooms
  outside the boiler. W62's reading stays as it is. The list of `test_vt_boundary.py`. 180 / 350.
- **W61.3 The guard's rule** in core (R1 to R6, R9, R10, R12, R13), pure, in the manner of `core/outdoor_cutoff.py`. 280 / 550.
- **W61.4 In the controller** (R7, R8, R17, R18, "Who wins"): beside the cut-off, joined to `stopped`, in the recognition period, both paths, the second circuit too; `may_start`. Opus. 200 / 500.
- **W61.5 The sensor, "Gives no heat"** (R19, R20), **the two warnings** (R11) **and R14.** 300 / 450.
- **W61.6 The decider** (R21 to R26). 200 / 350.
- **W61.7 The history and the analyses** (the table of cures). 350 / 500.
- **W61.8 The settings,** their texts in both languages, the lists of rooms, the repair for a stored value. 200 / 400.
- **W61.9 The page, the journal, the assistants' tools, the diagnostics;** the page built. 300 / 300.
- **W61.10 One run on the real rules** (below, "Tests"), its result to the owner where it passes the limit named there.
- **W61.11 The critique of code and tests,** and its fixes.
- **W61.12 The documents** in both languages, the changelog, and their critique.

**Second pull request: the least pause**

- **W4.1 The pause** (R13, R15, R16): the last stop's moment in `LastCommand`, its place in the controller, the sensor, VT told one delay early. 150 / 300.
- **W2.1 The burn,** only on W2-Q1 (a) ("W2, if it is built"). Opus. 150 / 350.
- **W4.2 Settings, texts, page, tools, documents, critique.** 150 / 250.

**Third pull request: VT 14 itself**

- **V14.1 🔒 The pins,** once a regular VT 14 is out: what changed since beta1 is read and reported, and the owner says yes. With them the real-VT tests of the decider and `VT_TESTED`. 50 / 200.
- **V14.2 J4's bench and scenarios** (below), the main session's. 300.
- **V14.3 🔒 The J4 run** on the deployed `qas`, started by the owner.

**Last, and only on W9-Q1 (a): W9,** by a plan of its own. Our estimate: 500 / 700, and a bench that does not exist.

**Possible before a regular VT 14:** the first two pull requests, with a stand-in for VT's side built on `vtherm_api` 0.15.0's own contract; the real VT 13.0.2 shows the refusal "not supported". With
it the guard and the pause are not offered; what a user would see is R27, R14 and better reasons. **Not possible:** a test with the real decider, the third pull request, W9, the release.
**The release waits for** a regular VT 14 and the owner's yes to it, the J4 run, and ZBD's change out or going out with it.

### W2, if it is built

- **The rule:** where VT's "off" comes and the burn is younger than the set time (3 to 10 minutes, 5 when switched on), heating stays on until that age. The age counts from the first step with the flame on
  for heating; on a relay with no flame known, from the relay's "on". I23 and I26 come first, so it adds only what they leave. It keeps a burn, it never lights one; none for a burn whose beginning was not
  seen. VT shows "off" meanwhile, and nothing wrong is learned (VT-29).
- **Only with a known way for the water:** the guard on, or "Bypass or low-loss header" ticked. Otherwise the form refuses it, as on a relay with no water temperature known, and a stored one does nothing.
- **Ended at once by** the guard held, the cut-off, a fault, "Stopped", control off, hot water, the flame going out, a failed step, the water's temperature not known, and **water too hot**: 5 K above the
  setpoint SB asks for (fact 29) or, on a relay, 5 K above where it stood at VT's "off"; on both paths the circuit's highest water, where set.
- Names: `least_burn`, `Reason.LEAST_BURN`, "Least burn" / "Najkrótsze palenie". It counts as heating where heating or hot water is inferred (`core/cycles.py:111`).
- Tests: each thing that ends it; a flame blinking; water missing, stale, 4.9 and 5.0 K up; begun as hot water; neither guard nor bypass. J4: LT2, with the bypass ticked, ended by hot water and by a fault.

### W9, if it is built

A new, narrow exception to "Smart Boiler writes no room valve". What the facts force on its own plan:

- Asked by VT's valve hook (an `over_climate` valve VT regulates, VT 14 only), SB answers with the closed value and `handled=True`. VT then never closes the valve itself (fact 19): **SB must write the closing
  it has put off,** unless VT has moved the valve since. A note of valve and value is stored first and worked off after a crash. If SB is removed then, nobody closes it until VT moves it.
- It ends with the pump or, without its signal, 5 minutes after the flame (fact 30); 20 minutes at the longest; at once by each of the owner's "never" (over 1 °C above the setpoint), hot water, a fault, SB's unload.
- With the guard on it holds as many valves as Y needs. A held valve never counts in the sum (R10) nor makes a room call; it can still make VT call (VT-55), where SB answers "no".

## Tests

The test writer works from this plan. Negative cases sit at every place data enters.

### The rules, in core

- **The sum:** two valves of a room add up; a device named twice counts once; 49.9 / 50 / 50.1 at X; 25 / 24.9 at Y. A valve's reading: text, NaN, below 0, above its maximum, a maximum of 0 or missing, a bool: 0
  or the 100 of W62's rule, never an error.
- **Shut:** 5 and 5.1 %; `max_closing_degree` 90 with a valve at 10 and 10.1 %; six rooms at 10 % make 0; the setting missing, a text, NaN, below 0, above 100: as 100; 0: the valve never counts, as in VT.
- **Start and stop:** in a burn at 30 %, with the boiler's own relight: goes on. VT's "off" at 30 % and its call back: held until X. 119 s below Y and back: nothing; 120 s: off; a break starts it anew.
- **Relays:** on for 179 and 180 s before a start; on for 0 s while heating (Q2 (a)); off for one step; unavailable; inverted; a time later than now. 5-, 10- and 15-minute cycles over a day: no more starts
  against "no guard" than fact 33 gives for the worst house.
- **Rooms that cannot tell** (Q1 (a)): one lost, all but one, all; for 60 s, 9:59, 10:00 and 12 h; lost for 30 s in every 5 minutes, or for every second minute, over a day: never aside, heating goes on. Lost for 3 minutes of every 4: aside after 18.
  A head heating 8 minutes of every 12: aside in its second burst; 1 minute of every 12: never. Once aside: a known opening, or no room asking, for 9:59: still aside; 10:00: back. All lost but one room that is off, or warm with its valve shut: aside. Plain heads with one
  readable room: that room warm: aside; asking with too little open: the guard holds, and the hour of R11 names them all. No room asks: never aside. The share missing, NaN, 0. Back by R3, in a burn after 120 s.
- **Mixing valves:** closed for safety in a burn: its rooms count 0, off after 120 s; **no start while it stays closed for safety, its rooms open and calling, over an hour**; safe again: it starts. The same with plain heads calling on another circuit: aside after 10 minutes, and they get heat; once only the closed circuit's rooms ask: back at once. Closed by the
  hold itself: the house still starts. Closed with none of its rooms calling, beside another circuit below X: no start, no loop.
- **Numbers:** each missing, text, NaN, a bool, just inside and outside; Y equal to X, above X, X − 9, X − 10; swapped.
- **The pause:** 1 s before and after its end; after a stop by VT, the guard, a fault; the stored moment missing, NaN, in the future, a year old.
- **R27:** every kind of room by mode, share (none, 0, 0.04, 1) and `device_active` (yes, no, none).
- **R14:** flame on, not known, out: 4:59, 5:00, 9:59, 10:00; the flame back at 7 minutes; a flame on and off every minute warns at 10 at the latest. Warned at 5:00, the flame out at 5:30: it stays, with no second one at 10:00.

### At control's level, both paths

Each asserts what is written to the boiler, the mode and the reason, and that nothing crashes.

- **"Who wins":** one test for every row, and each row against the next. The table in `test_controller.py` grows. The reason shown is the upper row's.
- **The guard's stop** in I23, in I26, in the recognition period, in hot water, with the second circuit alone on.
- **One relay room calling alone, VT's delay 0, 120, 300 and 600 s,** the relay on for 179, 181, 299, 301 and 600 s: the start comes at the later of 180 s and the delay, never at their sum; below it none.
- **No safeguard rests on VT:** runs with VT's side answering, refusing, raising an error, never asking, and with ZBD there and silent, VT's helper kept on. In each **no run heats while held or in a pause, and from the
  same state the "off" comes at the same time.** The starts may differ: VT's delay begins anew after a "no".
- **All of it off:** a day's run writes exactly what it writes today, with two exceptions, each with its own test: W33's holds with SB as the decider (VT's delay after them), and R27, on VT 13 and 14.
- **A tank asks** through a held guard and is heated (Q3 (a)); a room that calls meanwhile between Y and X does not keep the boiler on after the tank; a circuit that asks through its rooms is not let through.
- **Restart** in a hold, in a burn between Y and X, in a pause, in a burn with the openings coming in one by one; a crash; a save of the settings; an unload in a hold.
- **Openings lost for 12 h in frost** (Q1 (a)), two runs. *VT still calls* (plain heads, relays with a threshold by power, or ZBD): off after 2 minutes, heating follows VT again after 10. *VT stops by itself* (valves it regulates, or relays with a threshold by count): SB gives
  `None` after 10 minutes, `may_start` is true, nothing is lit, and the reason is VT's own. The warning is up in both, and with every room off.
- **R11's hour:** guard, pause and VT's delay in turn; a relay's off parts; a burn at 59 minutes; 0.9 and 1.0 K; VT's threshold not reached.

### The decider, the sensor, the settings and the rest

- Registered only as R21 says; each refusal of `vtherm_api`; `False` or `None` in every state and **never `True`**, one test over all states; a request exactly when the answer changes, none inside an answer.
- ZBD there, added, switched on, off, removed, failing; another plugin first, or later; VT reloaded; a new `vtherm_api` object.
- The sensor on, off and unavailable in each state of its section, a sum between Y and X in a burn and outside one; each attribute; a pause's and R5's last moments with a VT delay of 0, 120, 600 s and unknown; R5's dropouts under 5 minutes: no flicker. The guard aside: off, VT told `None`.
- After SB's own "no" nothing says "VT does not call": Heat call, its event, "Gives no heat", the journal, the page. With `threshold_decision` false, missing and true; beside ZBD.
- "Gives no heat" through a relay's opening, a hold and VT's delay after it: one "on", no "off" between.
- Every refusal of "The limits"; no room can tell; some cannot: named; largest openings "80", "80,100", "", "x", more or fewer than the valves; a VT without a decider: hidden, and shown where stored. A stored pair
  that cannot be used: the guard off, a repair issue, control runs. `config_flow.py` stays at 100 %.
- `test_translations.py`, `test_settings_texts.py`, `test_defaults.py`, `test_settings_every_field.py`, `integration/test_settings_state.py`, `integration/test_connections_record.py`, `test_e2e_fixtures.py`,
  `test_fixed_values.py`, `test_vt_boundary.py`, `test_llm.py`; the page's own tests. The table of cures: one test for each row that changes something.

**One run on the real rules** before the first pull request: the trial's houses, with the plugin's own control. The owner is asked where a house gets over 10 % **and** over 3 more starts a day than with no guard.

## J4

Checked against the notes on `devenv/j4/*.py` and the bench (MAP §10). Every simulated room is a relay that opens at once, and the boiler does not mind shut valves. So J4 shows **that** SB holds and stops, not what it is
good for. **The bench needs first** a VT that asks a decider (V14.1); for openings in percent and lost ones also rooms with a settable opening in `boiler_sim` and a way to make one unavailable (V14.2).

| New scenario | What it brings about |
|---|---|
| VG1, relay and gateway | one room calls: SB holds for 180 s while VT's delay runs, then heat. All relays off: heating off after 120 s at the latest, "Heating held" on, VT told "no" |
| VG2 | Home Assistant restarted in a hold, and in a burn: nothing lit too early, nothing cut without cause |
| VG3, needs the percent rooms | the sum moved across X and Y; one opening lost; all lost for over 10 minutes |
| VG4 | SB's registration through VT's reload and a save of SB's settings. ZBD is not on the bench: its coming and going is for the integration tests |
| VG5, on `mixing.py`'s instances | the guard beside a mixing valve SB runs: after a hold the floor room calls alone and the house starts; the mixed water's sensor lost (as in MV5) with the floor alone calling: off after 120 s, no start until it is back |
| LT1 | a least pause on both paths, VT's threshold moved as in V7; VT told one delay early |

**To repeat,** as their code or what they watch is touched: OC1 to OC6 (W33 with a decider), E3, V3, V6 and V10 (VT's delay), V7 to V9 (I26), V2, V11, V13 and D8 ("Gives no heat"), E5, E6 (its rule "never off while VT's
helper is on" holds only with these options off), E7 (a circuit of other automation), MV1 to MV9 (the claims on the water, the valve's closing), R1, R14, R18, R19, B3 and the crash. **No scenario:** W9 (no valve in percent
under VT's `over_climate` on the bench) and rule R14 (no scenario looks at the low-flow warning; the R numbers above are scenarios).

## Documents to change (English and Polish)

| Where | What |
|---|---|
| `scope.md` §3, principle 2 | "missing data never switches heating off by itself": the guard's "not known counts as 0" is a new exception, for 10 minutes at most where only such rooms ask |
| §3, principles 11, 12 and 14 | "none of them decides whether to heat"; "nothing the plugin counts or times holds heating off, or on, against VT"; "Anti-cycling, later"; new exceptions 8 (the guard), 9 (the pause) and, on W2-Q1 (a), 10 (the burn), each with its reason; 1, 6 and 7 beside them; frost calls. 14: "VT counts a valve held part open as an active device" changes with VT 14 |
| §5 | valves read "for the low-flow warning only, never for control"; the relay path without timers; the reasons of "Gives no heat"; the new sensor |
| §7 | the missing-data rule and its stated cases; what ends I23 and I26, and I26's samples; VT's delay after SB's own "no"; Auto-TPI under the cut-off, now cured; frost; the low-flow row (R14); the anti-cycling rows; the table of fixed values |
| §8, §9, §11 | "Not taken: a minimum burn", as W2-Q1 is answered; "VT's central boiler stays and decides"; W9 as W9-Q1 is answered; the restart pause "not built"; the decision of 2026-09-25 |
| `CLAUDE.md` (English only) | the convention on the rooms' valves and relays (W62); "No central hook"; the facts on VT 13.1 and 14 and on `vtherm_api` 0.15.0 |
| User guide | the guard with "How to choose X", what it is not, rooms that cannot tell; the pause; the sensor, and to pick it in ZBD; SmartPI; floor heating and mixing valves; the plugin for heating failures; to switch on "availability" in the radio's integration, or a lost valve is never noticed |
| `docs/en/testing/test-environment.md` | the new test files, the stand-in for VT's side, the bench's percent rooms |
| `technical.md`, `literature.md`, `references.md`, the documentation maps | the new modules; the makers' sources used here |
| `CHANGELOG.md`, the board, `plan-0.3.md`'s entries | `[Unreleased]`, with SB in VT's one decider place; this plan's row, and the rows W61, W9, W2, W4, W59 |

## Out of scope

- ZBD's own change, and any change in VT or SmartPI. A limit for each circuit: there is one sum for the house; where circuits have their own pumps behind a header, the guard is not needed.
- A least opening above 5 % from which a valve counts, a weight for each valve, a flow measured in litres. Anything worked out by itself: X, Y and the times are the user's.
- Opening valves for the sum, a "heat sink" room, or valves held on relays and `over_valve`.
- The pump's counts (W10), duty cycling (W5, W8), a signal for each room (W21's second part).
