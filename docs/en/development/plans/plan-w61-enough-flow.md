# Plan W61, W9, W4 — enough open valves, valves held for the pump, a least pause

Status: where these items stand is on [the board](../plan.md).

## In short

- **The guard (W61).** The boiler starts only once the rooms' valves are open enough together, and stops when they are nearly shut. Smart Boiler (SB) does it itself, in every
  house. Off by default, as everything here.
- **What the boiler gets,** worst house of our trials, burning against nearly shut valves, minutes a day: valves in percent 39 → 2, with truer valves 508 → 6; relays with a 10-minute cycle 47 → 5; floor heating
  35 → 13; relays and percent mixed 30 → 15.
- **What it costs:** in the worst house heating is held for 5 to 12 hours of the day (1 to 4½ hours on average), the worst room up to 0.14 K colder; with relays cycling every
  5 minutes up to 16 hours and 0.28 K; with VT's delay set to 3 to 5 minutes and a 10-minute cycle up to 0.3 K, with a 5-minute one up to 17 hours and 0.5 K. A room that calls alone and does not open far enough stays cold, in frost too.
- **A valve that cannot be read counts as shut. If no other valve is open enough, heating is locked, with an alarm,** for as long as it lasts, in frost too. The user can switch the
  guard off, from the alarm itself.
- **Relays:** a relay counts as an open valve once its actuator had the time to open: VT's activation delay for the boiler, or SB's own field where VT has none set. The wait before the stop is a field of SB's.
- **A circuit run by other automation** (a hot-water tank) passes the guard only where the user ticked that it has its own way for the water.
- **It is no bypass.** The starting limit, 50 %, is far below the least flow some makers ask for. No source turns percent into litres.
- **Valves held for the pump (W9).** SB keeps the last valves open until the boiler's pump stops, and then closes them itself. **It is the first time SB writes a room's valve.** Only
  for valves Versatile Thermostat (VT) regulates in percent. It works together with the guard; without the guard it does little.
- **The least pause (W4),** 3 to 10 minutes. It helps a boiler that starts often in a house with relays or floor heating; elsewhere it does little. **The least burn (W2) is out** (the owner, 2027-01-01).
- **VT is told "no heat"** by SB where Zone Boiler Demand (ZBD) is not there. No protection of the boiler rests on that answer. Other plugins get a sensor, "Heating held".
- The guard and the pause can be built and tested today. W9 needs VT 14. Nothing here goes out before a regular VT 14 and a test on it.

## Start here

The owner said yes on 2027-01-01 (W61.0) and the same day had W9 built on the pre-release, VT 14.0.0-beta1: "no larger changes are likely". The pins stay at VT 13.0.2, which goes on working. Work goes on at the first step without ✅; V14.1, V14.2 and W9.6 wait for a regular VT 14, which is read once more before the release.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md): the entries W61, W9, W2, W4, W59, W62, W64 and W21's second part.
- VT's discussions and issues 2309, 2345, 2367/2368, 2369 and 2418: users ask for a least time on and off, a start by degrees of opening, and a valve kept open through the pump's
  overrun. VT's author: "I will not do more for central boiler in the core of VTherm", and SB is named instead.
- Notes, git-ignored, in `research/2026-12-31-plan-w61/`: `vt14-facts.md` (its facts cited as VT-n), `sb-code-map.md` (MAP), `makers-values.md` (MAK), `sim-trials.md` (SIM),
  `zbd-reply.md`, `brief.md` (the owner's answers).
- Earlier decisions touched: 2026-09-25 (the plugin times nothing against VT; scope §3, principle 12), I12 (VT decides), I21.3 (VT's delay is no cut), I23 and I26 (SB's holds through
  VT's delay and VT's "off"), W33 (the outdoor cut-off), F3 (a circuit run by other automation), W62 (the low-flow warning after 5 minutes; "W61 looks at it again").

## The owner's decisions

**The owner's words, or put to the owner and settled:**

- 2026-12-28, W61: two settings, start above X %, stop below Y %, Y lower than X or the form refuses. SB holds the boiler off itself, in every house. The limit always holds, with no way
  round it; a room alone may stay cold, and the form says so. SB gives out the limit, whether the boiler may start now, the reason and the sum. Offered only from the VT that asks a decider.
- 2026-12-28, W9: opt-in; never against an open window, VT off, "Stopped", the boiler heating other rooms, or a room above its setpoint. With the guard on, as many valves as its least sum
  needs; else the last one. From the moment VT would close it while the burner burns, until the pump stops.
- 2026-12-28, W2 and W4: both off by default, each a fixed number the user sets, nothing worked out by itself. The safeguards go before the least burn. (W2 was dropped on 2027-01-01.)
- 2026-12-31, "opcja a": this plan is written at once for VT 14. A yes to the plan, not to the code and not to a change of VT.
- 2026-12-31, "1i2 ok": W9 holds nothing on relays and `over_valve`. A relay that is on counts only after its actuator's opening time; off counts as 0; not known counts as 0.
- 2026-12-31: ZBD's change is an order of its own. "Pamiętaj że zbd nie będzie odpowiadał za zabezpieczenie pieca" (ZBD will not answer for the boiler's safety). "pamiętaj że SB jeśli ZBD nie
  ma musi wysyłać to do VT" (without ZBD, SB must send it to VT).
- 2026-12-31, on VT's delay beginning anew after each hold and a few more starts in single runs: "to normalne" (that is normal).
- 2026-12-31, on valves run by SmartPI that may not reach the limit: "tak, i gdzieś będzie musiała być definicja jaka to wartość" (somewhere it must be defined what this value is). See
  "The limits".

**The five answers of 2026-12-31, 20:40 UTC, word for word, with our reading of each:**

| Asked | The owner's words | Our reading |
|---|---|---|
| Valves that cannot be read | "1 gdy jedyny zawór to alarm i blokada" (when it is the only valve: alarm and lock) | no stepping aside after a while: heating stays locked, with an alarm (R5, R11) |
| A relay just switched on | "2 zgodnie z konfiguracją" (as configured) | the opening time always holds, in a burn too, and is a setting (R2, R12) |
| A tank or fan heater run by other automation | "3 pasuje mieć jakąś encje albo wyjątek do zaznaczenia lub zdefiniowania" (an entity, or an exception to tick or define) | a tick at the circuit, and an entity beside it (R8) |
| W9, a valve held for the pump | "4 od razu robimy, dane z domów nie mają znaczenia" (we do it at once, data from houses do not matter) | built in this work, without waiting for W10's counts (R32 to R41) |
| W2, the least burn | "5 a" (build it as decided) | taken back by the owner on 2027-01-01, below |

**The yes, 2027-01-01, 00:46 UTC,** to the plan as reworked by these answers and to the start of the code: "1 tak / 2 konfiguracja vt a jesli brak to Sb musi mieć pole / 3ok / 4ok / 5ok" (1 yes; 2 VT's configuration, and where there is none SB
must have a field; 3 to 5 ok). So the opening time comes from VT where VT has one (R2). **On W2, minutes later:** "5 musielibyśmy wymuszać grzanie i wołanie i otwarcie zaworów + dochodzi automatyka kotła" (we would have to force the heating, the
call and the valves open, and the boiler's own automation comes on top). Asked between the plan's W2, one that forces, and none, the owner chose none ("C"): **the least burn is out, the least pause stays.**

**Also ours:** no safeguard rests on VT, on ZBD or on what they are told; "no way round" is about the rooms' heat.

## What the yes to this plan covers

Four things followed from the answers and were put to the owner in words of their own; "1 tak", "2 …", "3ok" and "4ok" answer them:

1. **The lock.** It is told after 2 minutes; a shorter dropout is not. In a house with heads that never tell their opening it comes at each lone call of such a room. It holds in frost too: in our trial, 12 hours at −10 °C, the rooms fell to about 8 °C, and in a longer frost pipes may
   freeze. The way out is the user's: a button in the alarm's repair switches the guard off. It never switches off by itself.
2. **The relays' two numbers.** Opening time: VT's activation delay for its boiler where it is set, up to 5 minutes of it, else SB's field, 3 minutes at first (R2). Wait before the stop: VT has none, so SB's field, 10 minutes at first where a room has a relay, 2 where all valves are in percent. With 10 minutes the
   guard adds hardly any starts in houses with 10- and 15-minute cycles (at worst 1 a day); with 2 it added up to 93. What stays: with 5-minute cycles up to 12.5 more starts a day and the worst room 0.28 K
   colder; with an opening time of 5 minutes up to 9.5 more starts. Those hold for VT's delay at 0; with the delay at 3 / 5 minutes the worst room was 0.22 / 0.32 K colder (10-minute cycle), 0.26 / 0.52 K (5-minute). The cost of the long wait: after the last valve shuts the boiler may heat on for up to 10 minutes; in the worst mixed house with truer valves 73 minutes
   a day against nearly shut valves, where a wait of 2 minutes left 1.5 (with no guard 461).
3. **The tick at the circuit.** "Has its own way for the water", off at first, and an optional entity "Its way is open". Without the tick a tank stays cold while the rooms' valves are shut, all
   summer; with a wrong tick the boiler heats against a shut valve, and only its own protection helps.
4. **W9 may hold a valve in a room up to 1 °C above the highest setpoint of its last 30 minutes.** "Never above its setpoint" by the word makes W9 do nothing, as a valve shuts because its room is warm. With the
   allowance, guard on, all valves in percent, the pump's time against shut valves went from up to 15 minutes a day to 0; the held room got at most 0.35 K warmer, its day's highest temperature 0.07 K. **With relays in the house it helps
   less** (49 → 36 at worst), as relays are not held, **and without the guard little or nothing** (15 → 15 at worst, with truer valves 89 → 90): there the valves are shut because a room goes on calling at a few percent. With the guard it also
   holds while other rooms still call: that is the owner's "as many valves as its least sum needs", which here goes before "never while the boiler heats other rooms".

## Facts

Verified on 2026-12-31: SB at `495f62d7` (paths under `custom_components/vtherm_smart_boiler/`), VT 14.0.0-beta1 (36e2b196) and 13.1.1, `vtherm_api` 0.15.0, SmartPI 1.2.1, Home
Assistant's `config_entries.py`. VT's code was read, not run.

### Smart Boiler today

1. A step runs every 10 s and at VT's changes (`control.py:2525`, `:2641`). `decide` follows the outdoor cut-off first, control on or off. A cut-off that holds is joined to VT's "Stopped",
   which ends I23, I26 and the rooms' claims on the water at once (`core/controller.py:896-955`).
2. Heating on or off is one function for both paths, `_want_heat` (`core/controller.py:1486`): fault, cut-off, VT's call, other automation, nothing.
3. In the recognition period (up to 10 minutes after a start or VT's reload) the last command goes on; only a fault turns it off (`core/controller.py:997-1003`).
4. The cut-off gives its reason only while VT's helper is on (`_want_heat`). If VT is told "no", the helper goes off and that reason is lost.
5. W62 reads a room's valves and relays from the entities `entry_infos` names (`vtherm_link.py:866`, `:1206`), for a warning only: a room's widest valve, not a sum. A plain `over_climate`
   cannot tell. It warns after 5 minutes and looks at no flame (`core/alarms.py:1015`, `LOW_FLOW_HOLD_S`). SB also knows a room's open window, by VT's "off", by VT's automatic detection and by
   the window sensor (`vtherm_link.py:1176-1201`).
6. Nothing in control remembers when a burn or a pause began: `LastCommand` keeps heating, setpoint and the last write (`core/loop.py:525-568`).
7. A circuit run by other automation asks by an entity, or through its rooms (`core/controller.py:1528-1575`), also in "Stopped" and the cut-off.
8. SB closes a mixing valve it runs when no room of the circuit claims water, and for safety (`core/mixing.py:181-182`). A hold that ends the rooms' claims closes it; `mixing_closed` names
   those closed for safety only (`mixing_drive.py:326-328`).
9. SB already reads VT's activation delay (`vtherm_link.py:855`) and whether ZBD is enabled (`:457`), and hears entry changes (`feature_manager.py:239`). It believes the pump's signal once it
   was seen on for 30 s after a burn, but only with W64's option on (`core/boiler_pause.py`, `control.py:4189-4209`). "Heating active" is no pump signal.
10. A room marked "outside the boiler on purpose" gets its circuit's water, "e.g. a radiator kept open as a bypass" (`translations/en.json:306`); the low-flow warning counts its valve.
    A room counts as near freezing below 5 °C, until 7 °C (`core/limits.py:273-274`).

### Versatile Thermostat 13.1 and 14

11. One decider at a time; a second one is refused and the first stays. A VT that asks none raises `CentralBoilerDeciderNotSupportedError` (`vtherm_api/vtherm_api.py:243-296`). VT 13.0.2,
    the newest regular release, asks none.
12. VT asks on a change of its count, power or thresholds, at start, at its delay's end, or when a plugin requests it; never periodically (VT-11). The question carries `threshold_decision`, what
    VT's own thresholds say.
13. `False`: VT's "off" at once, a waiting activation cancelled without an event; its activation delay then begins anew (`feature_central_boiler_manager.py:276-280`). `None`: VT's thresholds
    decide. `True` is obeyed even with VT's "Stopped" (VT-14 to 16).
13a. **VT 14 has no setting for an actuator's opening time.** The one made for it is the boiler's activation delay, one for the house: "If you need to allow time for the valves to open … set a positive value. … Some valves for underfloor heating
    systems may take several minutes to open" (`feature-central-boiler.md:59`; 0 to 600 s in steps of 10, 0 by default, `config_schema.py:231`). Turning off has no delay. Not to be taken for it: "Heating time" of Auto-TPI, the time a **radiator**
    needs for full power (5, 15, 30 minutes), and "Minimum activation delay", the shortest switching of a relay (10 s). SmartPI has none either.
14. Nothing in VT shows that a plugin decided, or why (VT-23): SB must show it.
15. Auto-TPI skips a cycle only where VT's boiler was on at no moment of the room's heating phase. A phase with heat for a part of it is learned as if all of it had come (VT-25 to 28).
16. VT 14: a valve-regulated room is "active" when a valve is open, whatever its head does. It calls the boiler only in mode heat, with `on_percent` above 0 and the valve open
    (`thermostat_climate_valve.py:425-452`).
17. **VT 14 does not count a valve or relay it cannot read as active** (`underlyings.py:419-433`, `:1677-1682`, `:2241-2244`): with a threshold by count its helper goes off by itself. **It goes on
    calling** for a plain `over_climate` by its head's action, and with a threshold by power for `over_switch` and `over_valve`, whose power comes from the algorithm
    (`feature_power_manager.py:389-403`). An unread regulated valve adds none (`sensor.py:1088-1116`).
18. The largest opening the user set for each valve, `max_opening_degrees`, is a text like "80,100" in the thermostat's own settings, which `entry_infos` hands over (`config_schema.py:91-92`,
    `base_thermostat.py:361-369`). So is `max_closing_degree`, one whole number, 0 to 100, normally 100 (`config_schema.py:93-95`, `:118-120`): VT writes a "closed" valve to 100 minus it, and
    calls it open only above that. Both for a valve-regulated `over_climate` and for `over_valve` (`thermostat_valve.py:193-205`, seen while building W61.2); a reading counts over the entity's own `max`.

### VT's valve hook, for W9

19. **When VT asks.** Before each write of a valve it regulates, once per valve, with the value it would write and the cause. Not for relays, `over_valve`, a recalibration or the first priming (VT-32
    to 36). The limit is 10 s, and the plugin must not write the valve inside the call. VT asks only when its demand changes, so a valve already shut cannot be held.
20. **VT never closes a held valve by itself.** It compares its own demand, which has not changed, and writes nothing (`underlyings.py:1707-1724`); nor when the room goes off, a window opens or SB is
    gone (VT-37 to 46). VT's repair would, but it is off by default. After Home Assistant's restart or VT's reload VT writes the closing at its first cycle, if the room's temperature is known.
21. **The contract's way:** answer with the closed value, `handled=True` and `settle_sec`. VT writes nothing and remembers "closed"; the plugin writes the closing, and 100 minus it to a closing entity (VT-39).
    An earlier plugin in the chain that answers `handled=True` keeps SB from being asked. SmartPI 1.2.1 does not use the hook.
22. **A held valve can keep VT calling.** VT 14 leaves it out only where the room's share is 0. At a small share, under VT's own opening threshold, VT counts it and calls the boiler because of the hold (VT-55).
    VT 13.1 counts every open valve (VT-56).
23. **SmartPI 1.2.1** takes a room with an open valve as being heated, while it knows of no power given (VT-59). Its "disturbance" entity holds its learning.

### Home Assistant and Zone Boiler Demand

24. A new config entry is announced before it is set up, one switched on or off before its reload, a removed one after its unload (`config_entries.py:2387-2388`, `:2711-2724`, `:2413-2440`).
25. ZBD registers as decider at the end of its setup. Refused once, it stays "taken" until its own reload (VT-74 to 78). Not working, it answers `None`.
26. ZBD's project proposes to read one sensor of SB's, "heating held", picked by the user; it passes `on` to VT as "do not heat" (`zbd-reply.md`).

### Makers and literature

27. **Actuators.** Thermal ones open in 3 to 4 minutes (Danfoss TWA-A: about 3), one 24 V type in 5 to 6 (Afriso TSA, search extract). Floor controllers wait 2 to 5 minutes, mostly 3, before pump
    and boiler (Salus PL07, Rehau STAR 20, both read) (MAK Q1). A motor valve opens in about 15 s.
28. **Least flow.** 155 l/h at 5.4 kW to 750 at 26.2 kW (Intergas HReco, read); 450 l/h (Viessmann Vitodens 200-W); several modern boilers ask for none (MAK Q3). A 1.5 kW radiator takes 65 l/h at a drop
    of 20 K, so 50 % of one valve would be some 30 l/h, if flow followed the opening. It does not.
29. **Percent and flow.** No maker's curve was found for a radiator valve with a head run in percent. One user found the radiators cold up to an opening of 11 to 22 % (VT's issue 2345), another up to 18 %
    (discussion 2369).
30. **No product was found with such a guard,** or with a valve held through the overrun (MAK Q5). The nearest (search extracts): KNX actuators start the pump once a valve's command passes a limit, with
    hysteresis (Feller); Loxone by the average opening (users: 30 %). Makers ask for a bypass (Worcester TB 0159).
31. **What the boiler does by itself** with too little flow: lowers its power, stops, waits 5 to 10 minutes, starts again (MAK Q3). Its frost guard protects itself, not the house's pipes.
32. (Was the least burn's.)
33. **Pause:** from the factory 2.5 to 5 minutes (Intergas 5, read; Ariston 2.5), Vaillant ecoTEC 20, 2 to 60 (read) (MAK Q6). **Pump overrun:** mostly 5 (Vaillant, Worcester/Buderus, IBC; Wolf 4; Raypak 7,
    3 to 10); one ATAG user saw about 15 (MAK Q4).

### Our trials

34. The project's simulator, some 22,000 runs, no VT, no plugin code: directions are firm, sizes not (SIM §2). Its water always flows fully: a real guard acts more.
35. **X 50 / Y 25, valves in percent,** wait 2 minutes, a day (SIM §3.1, §3.8, §3.9). Y does the work (Y 15 leaves 13 to 18 minutes); above X 50 only the holds get longer.

    | Valves in the model | Burning against nearly shut valves, worst house | Held, mean / worst | Starts more, mean / worst | Worst room colder |
    |---|---|---|---|---|
    | simple | 39 → 2 min | 63 to 91 / 286 min | none more | up to 0.07 K |
    | nearer to real ones | 508 → 6 min | 206 to 274 / 719 min | −2.9 to −3.9 / +2 | up to 0.12 K |

36. **Relays, opening time 3 minutes, always holding** (SIM §3.9): starts more a day than with no guard, mean / worst; last column minutes a day against shut valves. Three rooms, VT's threshold one device:

    | House | Wait 2 min | Wait 5 min | **Wait 10 min** | Burning then (with no guard) |
    |---|---|---|---|---|
    | radiators, 10-min cycle | +28 / +93 | +5.8 / +59 | **−2.9 / 0** | 1.2 / 5.0 (6.6 / 47) |
    | radiators, 15-min cycle | +13 / +65 | −1.2 / +3 | **−1.8 / 0** | 0.6 / 3.0 (3.0 / 16) |
    | radiators, 5-min cycle | +113 / +202 | −12.9 / +13 | **−13.1 / +12.5**, up to 0.28 K colder | 0.6 / 6.3 (5.4 / 31) |
    | floor, 15-min cycle | +18 / +52 | −3 / +0.5 | **−3.9 / −0.5** | 2.7 / 12.8 (9.4 / 35) |
    | relays and percent mixed | +0.5 / +3 | −0.4 / +2 | **−0.7 / +0.5** | 2.2 / 14.8 (4.1 / 30) |

    Mixed, with valves nearer to real ones: 2 min +2.7 / +20 starts and 0.6 / 1.5 minutes; 10 min −4 / +1 and 22 / 73 (with no guard 98 / 461). Valves in percent alone do not need the long wait: 1.4 / 5.8 minutes
    with 2, 4.7 / 24.6 with 10, the starts the same.
    Opening time 5 minutes, wait 10: up to +9.5 starts, the worst room 0.22 K colder; with 5-minute cycles 0.4 to 0.5 K. 1 minute: hardly any protection (146 of 152 minutes left).
    **T taken from VT's delay, which VT waits as well** (960 runs, SIM §3.10), relays, 10-minute cycle, the worst room colder than with VT's delay alone, mean / worst: 3 minutes 0.05 / 0.22 K; 5 minutes 0.13 / 0.32; **10 minutes 0.45 / 0.61, and 0.16 /
    0.37 where only 5 of them count for T.** With relays alone and VT's delay at 3 minutes or more the burner hardly burns against shut valves even without the guard (4 minutes a day at worst): there it adds little.
37. **All openings lost** for 12 h at −10 °C and counted as 0: rooms at 8 °C; with no guard 18 °C. **The trial let VT go on calling.** By fact 17 that holds only for plain `over_climate` heads, a threshold by power
    with relays or `over_valve`, or a ZBD that still calls. With valves VT regulates, and with relays by count, VT stops by itself, guard or no guard. One valve lost: no harm.
38. **A room calling alone, its integral held,** opens to X only by getting colder, by about (X − its opening) ÷ its gain. At SmartPI's safe gain (0.55 per K) X 50 takes 0.5 K and at most 1.4 h (6 h in a
    well-insulated house), X 100 0.9 K and 3 h (21 h). At the smallest gain (0.10) X 50 takes 7 h, or 51 h. **Above 100: never.** With several rooms: at most 0.07 K.
39. **W9** by R32 to R40 (96 houses, each with and without the guard and W9, SIM §3.9). Pump against shut valves, minutes a day, mean / worst; evening setback 0, 1 and 3 K; overrun 5 and 15 minutes; wait 2 minutes, mixed 10:

    | House | Guard on | Guard off |
    |---|---|---|
    | all valves in percent | 5.0 / 15 → **0 / 0** | 5.0 / 15 → 0.7 / 15 |
    | the same, nearer to real ones | 5.6 / 15 → **0 / 0** | 18.1 / 89 → 14.1 / 90 |
    | relays and percent mixed | 11.6 / 49 → 8.4 / 36 | 33 / 156 → 29 / 141 |
    | the same, nearer to real ones | 17.6 / 51 → 12.6 / 34 | 54 / 220 → 49 / 211 |

    Guard on: 1 to 4 holds a day on average, 12.5 at most, 11 minutes in the median with valves in percent (5 to 10 mixed), 18 at most; the held room at most 0.37 K warmer, the day's highest temperature 0.07 K; starts +2.5 at worst. Guard off: rarely a hold; at most 0.15 K; +1.5
    starts. An allowance of 1 °C above the setpoint **now** changed nothing: after a setback the room stands 1 to 3 K above it.
40. **W2, dropped.** Beside the guard it took away 0.2 to 2.5 starts a day on average with SB's hold of VT's "off" at its default, 2 to 14 where SB does not hold it: most short burns are ended by the boiler's own thermostat (SIM §3.9).
41. **W4** of 3 / 5 / 10 minutes from the end of heating: 2.5 / 5.8 / 9.9 starts fewer on average, up to 46 / 116 / 145 in single houses; the worst room 0.01 / 0.02 / 0.13 K colder. Counted from every flame-out, 10 minutes
    cost up to 1.2 K. The trial of 2026-11-26 (scope §11) found no gain with 3 minutes.

### Assumed, or not found

- That a regular VT 14 will be as 14.0.0-beta1 in what is used here, and when it comes. Facts 19 to 22 are to be tried with the real VT before W9 is written (W9.1).
- That a switch VT drives in an `over_switch` room is an actuator with an opening time. SB cannot tell a thermal one from a motor; VT's delay and SB's field are the user's. That VT's delay was set for the valves, as VT's guide advises, and for nothing else.
- That an entity still showing an old opening is right: steady values are not reported again over MQTT and ESPHome, so an age limit does not help. The same for reading a closing back: some heads show the command, not
  the valve (VT's issue 2418).
- Not found: a flow by opening; a pump's time to damage; a published trial of a least burn or pause; whether a head keeps a held opening while it idles.

## The rules

**"A room asks"** (R5, R11): it is in mode heat and VT's power hook told a share above 0; a plain `over_climate`: VT's action is "heating". Not VT's "active": false where a valve cannot be read (fact 17).
**VT starts a thermostat only once all its devices have a known state** (`underlyings.py:175`), so a room whose valve is dead since the restart tells no share at all. For the lock and its alarm alone such a room counts as asking, once R6's
10 minutes are over, unless the mode it was last known in, or VT's "Stopped", says it wants no heat.
**"SB heats for the rooms":** heating is on for any cause but a circuit that passes the guard (R8). **T** is the opening time (R2), **W** the wait before the stop, a setting.

### W61, the guard

- **R1. The sum.** Every single valve counts in percent points: two valves at 20 % are 40. A device two rooms name counts once. See "Which openings count".
- **R2. A relay** counts as 100 once it has been on for T, before a start and in a burn alike; off is 0 at once. **T comes from VT** (the owner, 2027-01-01): the activation delay of VT's boiler (fact 13a) where it is above 0, **at most 5 minutes of it;** SB's own field where it is 0 or
  VT tells none. The 5 minutes are ours: about the longest opening time found (fact 27); more of it only makes the rooms colder, and VT waits its whole delay before a start anyway (R12); only where SB's "no" did not reach VT (another decider, ZBD without the sensor) its helper is
  on already, and the start comes after the 5 minutes. Read at each step; while VT reloads, as last told.
- **R3. Start and stop.** While SB does not heat for the rooms, it starts only with a sum at X or above, so also after any stop with a sum between Y and X. While it heats, it goes on down to Y, the boiler's own relights
  included; a sum below Y for W without a break turns heating off.
- **R4. An opening not known counts as 0,** at once (the owner). No "last known value": in a burn a dropout shorter than W changes nothing.
- **R5. The lock.** Where the guard holds heating and a room that asks has an opening that cannot be read, lost or never told, the hold is a lock, with a reason of its own. No time limit, in frost too. It ends by itself
  when the opening can be read and the sum is enough, when other valves reach X, or when no such room asks. A circuit whose "way is open" entity cannot be read locks in the same way (R8). **No lock while the sum would reach X with every relay
  that is on counted in full:** then a relay is still opening (R12), an ordinary start.
- **R6. After a start.** While SB does not heat, what is not read yet is 0. A kept "heat" goes on; W begins once every device was read, at the latest 10 minutes after the start. A relay found on counts from the step that
  first saw it. While VT reloads, the devices named last go on being read, a relay by its own state, and who asks stands as last told.
- **R7. Held means off,** on both paths and every circuit, whatever VT, a hold of SB's or a room says; in the recognition period too, as for a fault. Only R8 passes.
- **R8. A circuit run by other automation that asks by its entity.** Not ticked "Has its own way for the water": held as the rooms are. Ticked: it passes the guard while it asks. Ticked with an entity "Its way is open": only
  while that is `on` or `open`; anything else, also "opening", is not open. The rooms still need X for their own start meanwhile. A circuit that asks only through its rooms has no tick and does not pass.
- **R9. Followed at every step,** acting only while SB controls. It never raises. An unusable stored value switches it off, with a repair issue; control runs (as W33).
- **R10. A valve SB holds open (W9) never counts,** for a start or for going on.
- **R11. The alarm and two warnings;** their numbers ours, provisional.
  - *The lock's alarm:* once the lock has stood for 2 minutes; after a start not before R6's 10 minutes. A repair (error), an alarm sensor as the others in `ControlAlarm`, and an event at its start and end. It names the rooms, the valves
    or the circuit, the sum and X. With a room near freezing (fact 10) it says so in words of its own. Once given, it clears once all it names can be read for 2 minutes without a break, or once the lock has been away for 10
    minutes without a break: so a head or a relay that comes and goes with each cycle does not repeat it.
  - *The way out:* a button in the repair switches the guard off, after a page that says what is given up. It acts within seconds, by the reload every saved setting brings, and holds until the user switches the guard on again. The page says
    where it does not help: valves VT regulates, which VT itself does not call for while it cannot read them (fact 17).
  - *A lost opening, no lock:* a valve or relay not readable for 10 minutes, whether or not its room asks. A plain warning that names it.
  - *A long hold:* an hour in which SB commanded no heating while the same room asked and stayed 1 K or more below its setpoint (or its temperature is not trusted), whatever the mix of guard, pause and VT's delay after them; the off parts
    of its cycle are bridged. Where VT would not have called either (R18) for longer than one cycle, the hour starts anew.
- **R12. T and VT's delay run together.** Where the sum would reach X with every relay that is on counted in full, SB alone waits for T: "Heating held" is off, VT gets `None` and may begin its delay, `may_start` is `false`, the reason "a
  valve is still opening". The start comes at the later of the two, for every T from 0 to 10 minutes. Where T is VT's delay, they end together for the first relay. With valves in percent VT's delay begins once X is reached.
  **What stays,** for the form and the guide: a relay on for less than T never starts the boiler alone: with 3 minutes a share under 30 % in a 10-minute cycle, under 60 % in a 5-minute one.
- **R13. The end of a pause is told early:** the sensor turns off, and VT is no longer told "no", one activation delay before it, where SB knows the delay. SB holds the boiler to the end by itself.
- **R14. The low-flow warning** (W62) keeps its 5 minutes while the burner burns or its flame is not known. With the flame known out it comes at **10 minutes** of the same stretch: twice the makers' commonest overrun and the top of
  Raypak's range (fact 33), so that an ordinary overrun does not warn. The ATAG's 15 still does. Once given, it stays to the end of its stretch. **Changed by the owner on 2027-01-01: 3 minutes burning, 5 from the flame going out** ("Settled while building", point 23).

### W4, the least pause

- **R15.** It counts from the step at which SB turns heating off, for any reason, not from a flame-out. Until it is over nothing starts: no VT, circuit or frost call.
- **R16.** It never stops a burn and never touches hot water. Only a take of control with no stored stop has no pause before it.

### What is told

- **R17. The reasons,** in the order of "Who wins": fault, pause, guard, cut-off, then VT's. A hold of SB's is the reason only while VT would call; else VT's own reason. **The lock is always named:** VT may have stopped for the same lost valve.
- **R18. Whether VT would call:** where SB is the decider, the last `threshold_decision` VT handed over (fact 12). Beside ZBD or another decider, and before VT first asked, SB does not know it: there VT's helper on, or a room that calls,
  decides, and SB's hold may be named where VT's threshold was not reached. It mends W33's reason (fact 4).
- **R19. "Gives no heat" is on during a hold of the guard and in a pause,** while a room calls or asks. It is true, and principle 4 asks for it: left off, SmartPI would learn from heat that never came. The cost, a held integral and a lone
  room slower to reach X, is small at X 50 (fact 38). With VT told "no" the sensor would be on anyway.
- **R20. Two exceptions, so that it does not flicker.** While only a relay is still opening (R12) it keeps its value: an opening time is part of every start, not a cut (I21.3). And VT's delay right after a hold of SB's belongs to the same
  gap: it stays on until heat comes.

R28 to R31 were the least burn's (W2), dropped by the owner on 2027-01-01.

### W9, valves held open until the pump stops

- **R32. Which valves.** A valve of an `over_climate` that VT regulates, on VT 14 or newer, in a room heated straight from the boiler or behind a fixed valve. Not behind a mixing valve SB runs (it closes by itself, fact 8), not on the second
  circuit, on one of other automation, or in a room "outside the boiler on purpose": there a held valve is no sure way for this pump. That is ours, the more cautious choice.
- **R33. When a hold begins.** VT asks to write a valve closed (cause "regulation" only), the valve reads open, SB controls, and the burner burns for the rooms or the pump runs on after such a burn. Without the guard: every other valve is shut.
  With it: the valves that stay open, with those already held, come to less than Y. Several closings at once are judged one after the other, each knowing the one before. **Only a valve SB has seen VT open** since VT's and SB's last start: VT's first
  writing after a start is never put off, as it closes what a crash left open. A closed value outside the entity's least and greatest is not held either.
- **R34. Never held:** the room not in mode heat, its window open (all three ways of fact 5), shed by VT, its temperature not trusted or **more than 1 °C above the highest setpoint it had in the last 30 minutes** (after a start: since the start);
  **the boiler heating others:** without the guard, while a room that is not held calls or a circuit of other automation asks; with the guard, while a circuit passes it (R8), as then the pump has a way; VT's "Stopped"; hot water; a
  fault; control off or handed back; the outdoor cut-off; none of pump, flame and relay known; the note of R36 not stored.
- **R35. At the opening it stands at.** SB never opens a valve and never writes one wider. So a valve that was open by a few percent is a weak way, or none (fact 29); one that stands within R38's tolerance of its closed value is not held: VT closes it.
- **R36. The note first.** Before SB answers VT it stores the valve, its closing entity, the value to write and the opening it stood at, or the last one VT sent where that is wider (a slow head may still be on its way). If that fails or takes over 2 s, SB answers "no change" and VT closes. Then SB answers with
  the closed value, `handled=True` and a `settle_sec` as long as this hold may last by the settings in force, and no longer: before the end of heating W with the guard, else I26's hold; then the 20 minutes of R37; and
  2 minutes to close. A question that asks for "closed" again while the hold lasts gets the same answer; the hold does not begin anew. Once SB is closing, such a question gets `None`: VT writes "closed" too, and the note stays until the valve reads closed.
- **R37. The end,** whichever comes first: SB has heating off and the pump has read off for 60 s (its signal believed as in fact 9, without W64's option); without a believed signal, 5 minutes from the flame going out, or from the relay's "off"; other
  valves open enough (R33 no longer true); **20 minutes after SB stopped heating for the rooms;** in any case when the announced `settle_sec` is over; anything in R34, at once. What each case does: the table below.
- **R38. The closing is SB's.** It writes the noted value to the opening entity, then 100 minus it to the closing entity, each by its own domain (`number` or `input_number`). It reads both back after a minute, and writes again after 1, 2, 5 and
  10 minutes, then every 30. The note goes only when
  - the valve reads closed: at most the noted value plus the entity's step or 2 points, whichever is more; or
  - VT opens the valve: a question or a told command above the closed value. **VT's "closed" does not end the note:** told means sent, not arrived; or
  - the valve reads wider than the noted opening by more than that tolerance: somebody opened it.

  Any other reading, a little lower, halfway, drifted or none, keeps the note, the repeats and R39's alarm. A room's share says nothing here.
- **R38a. One at a time.** Each valve has one lock, for SB's writings and VT's questions. A question to open first drops the note; one for "closed" while SB closes keeps it. Either then waits for a writing in flight, 8 s at most (VT gives 10), and is
  answered `None`: VT's writing comes last. SB looks for the note again before each of its two writings, so nothing of a dropped note follows. Should a writing have been in flight for longer, SB reads the valve a minute later: closed though VT told an opening, R39's alarm comes in words of its own: the room may stay cold.
- **R39. The alarm.** Not closed 10 minutes after the first write: an alarm (`valve_not_closed`) and a repair that name the room and the valve and say that the radiator may stay warm. They clear by themselves.
- **R40. No burn by SB's own hold.** While a valve is held and no room calls but held ones, SB takes that as VT's "off" (I26 then applies as to any other), "Heating held" is on with the reason `only_held_valves`, and VT is told `False`. It hangs on
  the rooms, not on VT's helper, which goes off by that very answer: so it does not swing. Beside ZBD too: it reads the sensor. A held room never calls and never claims water. With the guard on and another room calling as well, a held valve with a
  small share may lift VT's count over its threshold, for as long as the hold lasts.
- **R41. What is told.** One `binary_sensor`, **Valve held open** (`valve_held`), on while any valve is held, with the rooms and since when. The guide says to pick it as SmartPI's "disturbance" entity: learning then waits (fact 23), in all rooms that
  name it, some 11 minutes a hold, 18 at most in the trials. The journal notes each hold's start, end and cause.

| In a hold | What happens to the valve |
|---|---|
| VT wants it open again | SB drops the note and answers `None`; VT writes it (R38a) |
| VT's demand moves but stays "closed" | the same answer; the hold goes on |
| The room goes off, a window opens, "Stopped", shed, too warm | SB closes at once: VT writes nothing then (fact 20). If VT does ask, `None` |
| Sleep: VT opens the valve in full | SB drops the note and answers `None`; VT writes; SB does not close |
| VT's own turn-off or repair, "closed" | the hold ends; SB answers `None`; VT writes, SB sees to it that the valve reads closed |
| Recalibration | VT sets the room off first: SB writes the closing once, and nothing more once VT reports a command with that cause. VT ends it with its own value, "closed" |
| VT reloads, or the room leaves VT | SB closes at once by the note's entities. VT closes once more at its first cycle, and that writing is never put off (R33) |
| SB's settings are saved, SB unloaded | the closing is written in the unload, waited for 5 s; the note stays until the next start has read it back |
| Home Assistant stops | written in the shutdown job, beside the hand-back, which it never delays; the note stays |
| Home Assistant or SB crashed | at the next start SB works the note off once the valve can be read, by R38. SB answers VT's own first writing with `None` (R33): an opening ends the note, a "closed" does not (R38). Did VT write before SB was up, or only SB fell, SB looks at the room's share as VT's power hook tells it: 0, or under the larger of the room's two thresholds (VT-49, from `entry_infos`; missing: 0), or none told for 5 minutes: VT wants the valve shut, SB closes it. Else VT has opened it: the note goes. A reading a little lower than noted changes nothing |
| SB removed | the unload closes. If that fails, a notification names the valve. **After a crash followed by a removal nobody closes it** until VT moves it: the guide says so |
| The valve does not answer | R38, R39; it is not held again until it has been read closed |
| Another plugin takes VT's write first | SB is not asked: nothing is held |
| An older VT put back | nothing new is held; an open note is worked off |

## Which openings count

| Circuit or room | In the sum | Held by the guard |
|---|---|---|
| Straight from the boiler, or behind a fixed valve | every valve as it stands | yes |
| Behind a mixing valve SB runs, open | as it stands | yes |
| The same, closed **for safety** | 0, for going on and for a start: no water passes, and a start would only be stopped again | yes |
| The same, closed because no room claims water | while SB heats 0. For a **start** as it stands where a room of the circuit calls: the hold itself closed that valve (fact 8), and SB opens it once the boiler heats. With no room calling 0 | yes |
| Second circuit the boiler mixes itself | every valve as it stands; one sum for the house | yes |
| Circuit of other automation, its rooms in VT | their valves as they stand | yes, where it asks through them |
| The same, asking by its entity (a tank, a fan heater) | nothing: SB does not see its valve | yes, unless ticked "Has its own way for the water" (R8) |
| A room marked "outside the boiler on purpose" | its valve as it stands. No way round: water does flow there, and that is what the limit asks | it never calls |
| Valve-regulated `over_climate`, `over_valve` | each opening entity over its own maximum | yes |
| `over_switch` (`switch`, `input_boolean`) | R2; each relay by its own state, "inverted" respected | yes |
| Plain `over_climate` | nothing, it cannot tell: calling alone it is locked, with the alarm (R5) | yes |
| A valve held by W9 | nothing (R10) | – |
| "Bypass or low-loss header" ticked | as above | yes, if switched on; the form says such a house does not need it |
| Hot water | – | never touched |

**Small openings.** A valve at or below VT's own closed position (100 − `max_closing_degree`, fact 18), or at or below 5 % (the low-flow warning's limit), counts as 0. Otherwise six rooms at a "closed" of 10 % would make 60. A
`max_closing_degree` that is missing or no number counts as 100. Everything above counts as it is, though some valves let no water through up to 18 or 22 % (fact 29): no source gives a limit, and it differs from valve to valve. Whoever
knows it sets VT's least opening.

## The settings

**Settings → Control mode → "Start only with enough valves open".** Switched on, its numbers appear:

| Setting | Starts at | Range | Refused |
|---|---|---|---|
| Start from a sum of (X) | 50 % | 20 to 100 %, step 5 | outside it, or no number |
| Stop below a sum of (Y) | 25 % | 5 % to X − 10, step 5 | above X − 10, so also equal to X or above it |
| Opening time of a relay's actuator (T), only where a room has a relay; counts only where VT's activation delay is 0 or not told (R2) | 3 min | 0 to 10, step 1 | outside it, or no number |
| Wait before the stop (W) | 10 min where a room has a relay, else 2 | 1 to 15, step 1 | outside it, or no number |

W's start value is set when the guard is switched on, and does not follow a relay room added later. **The form warns, without refusing,** of a W shorter than T, or under 10 minutes with a relay: the starts in fact 36 are then real. The
frequent-starts alarm names that cause too.

**In the same section, advanced:** "Least pause after heating", off or 3 to 10 minutes, step 1, 5 when switched on; and the switch "Keep the last valves open until the pump stops". **At a circuit "Controlled by other
automation"** that asks by an entity: the tick "Has its own way for the water", and with it the optional entity "Its way is open" (`binary_sensor`, `switch`, `input_boolean`, `valve`).

**Where X, Y come from.** 50 / 25 ended the burning against nearly shut valves in the trials (fact 35). The one user found with such a rule has 50 / 35 (VT's discussion 2369). The makers' flows would ask for 100 to 150 %, by a very weak
reckoning (fact 28); above 100 a room calling alone never gets heat. So the limit is a compromise: it does not promise the maker's flow.

**How to choose them,** in the form in short and in the guide in full:

1. X with valves in percent, with SmartPI or without: 30 to 50 %. Not above 50 until the rooms have learned: SmartPI opens a valve further while a room stays cold, but not while it knows that there is no heat, so in a hold the valve
   opens only as the room cools (fact 38).
2. X never above what a room that must be able to call alone may open in VT.
3. With relays only, X makes no difference: one open relay is 100. VT's cycles there 10 minutes or longer.
4. With relays, set VT's activation delay to the time the actuators need, 3 to 5 minutes: it is the opening time here too. With valves in percent alone it may be 0. In a house of relays alone with that delay set, the guard adds little.

**The form names, and does not refuse:** rooms whose valves together cannot reach X (from the largest openings of fact 18; a text it cannot read counts as 100 and is named); rooms that never tell their opening: calling alone they never get heat;
rooms whose VT cycle is not longer than T: they count only when on through the whole cycle; **which opening time counts now,** VT's or the field's, and that VT's is counted up to 5 minutes, or, under 2 minutes with a relay, protects little; circuits that ask by an entity and are not ticked.

| Not shown, or refused | When |
|---|---|
| The guard and the least pause are not shown | VT asks no decider. One already stored is shown, goes on acting and can be switched off: an older VT put back must not take the boiler's protection away |
| The guard is refused | no room can tell its opening |
| "Keep the last valves open …" is not shown | VT older than 14 (fact 22; by the version, as `vtherm_link.py:155`), no room with a valve VT regulates, or "Bypass or low-loss header" ticked. A stored one then does nothing |

**The texts** (240 characters at most; final wording in the settings steps). All are off by default, so there is no migration and no notice. The form and the reader of stored values share one check.

- **Start only with enough valves open** — The boiler starts only once the rooms' valves are open enough together. No replacement for a bypass. A room calling alone that opens too little, or whose valve cannot be read, gets no heat, in frost too.
  - **Start dopiero przy otwartych zaworach** — Kocioł rusza dopiero, gdy zawory pokoi są razem dość otwarte. Nie zastępuje obejścia. Pokój, który woła sam, a otwiera się za mało albo jego zaworu nie da się odczytać, nie dostanie ciepła, także w mróz.
- **Start from a sum of** — The openings of all valves added up, in percent. An open relay is 100. Choose no more than a room that must be able to call alone can open.
  - **Start od sumy** — Otwarcia wszystkich zaworów razem, w procentach. Otwarty przekaźnik to 100. Wybierz nie więcej, niż może się otworzyć pokój, który ma móc wołać sam.
- **Stop below a sum of** — Below this sum heating stops, once the wait set here is over. At least 10 below the first number; about half of it is a good start.
  - **Stop poniżej sumy** — Poniżej tej sumy grzanie staje, gdy minie ustawiony tu czas czekania. Co najmniej 10 mniej niż pierwsza liczba; na początek mniej więcej połowa.
- **Opening time of a relay's actuator** — A relay counts as an open valve only once on this long. Used only where Versatile Thermostat's activation delay for the boiler is 0; else that delay counts, up to 5 minutes. Thermal actuators: 3 to 5 minutes.
  - **Czas otwierania siłownika przekaźnika** — Przekaźnik to otwarty zawór dopiero po takim czasie od włączenia. Używany tylko, gdy opóźnienie załączenia kotła w Versatile Thermostat to 0; inaczej liczy się tamto, do 5 minut. Siłowniki termiczne: 3 do 5 minut.
- **Wait before the stop** — How long the sum may stay below the second number before heating stops. With relays 10 minutes: a shorter wait means many more starts. With valves in percent 2 minutes are enough.
  - **Czekanie przed zatrzymaniem** — Jak długo suma może być poniżej drugiej liczby, zanim grzanie stanie. Przy przekaźnikach 10 minut: krócej to dużo więcej startów. Przy zaworach w procentach wystarczą 2 minuty.
- **Least pause after heating** — After heating stops the boiler waits this long. For boilers that start often, with relays or floor heating. Rooms wait longer, in frost too; fan convectors cool in minutes.
  - **Najkrótsza przerwa po grzaniu** — Po zatrzymaniu grzania kocioł czeka tyle minut. Dla kotłów, które często startują, przy przekaźnikach lub podłogówce. Pokoje czekają dłużej, także w mróz; klimakonwektory stygną w parę minut.
- **Keep the last valves open until the pump stops** — Smart Boiler closes these valves itself, up to 20 minutes after heating ends. Only valves VT regulates in percent; with relays and others a bypass is needed. If a valve does not close, an alarm names it.
  - **Trzymaj ostatnie zawory otwarte do zatrzymania pompy** — Smart Boiler sam zamyka te zawory, do 20 minut po końcu grzania. Tylko zawory sterowane przez VT w procentach; przy przekaźnikach i innych potrzebne jest obejście. Gdy zawór się nie zamknie, wskaże go alarm.
- **Has its own way for the water** — This circuit's request passes the limit of open valves. Tick it only where its valve is surely open while it asks, e.g. a tank's. Without it a tank stays cold while the rooms' valves are shut.
  - **Ma własną drogę dla wody** — Żądanie tego obiegu omija limit otwartych zaworów. Zaznacz tylko, gdy jego zawór na pewno jest wtedy otwarty, np. przy zasobniku. Bez tego zasobnik zostaje zimny, gdy zawory pokoi są zamknięte.
- **Its way is open** — Optional: a sensor, switch, helper or valve that is on or open while water can flow there. The request then passes only while it is. If it cannot be read, the request waits, and an alarm says so.
  - **Jego droga jest otwarta** — Opcjonalnie: czujnik, przełącznik, pomocnik lub zawór, który jest włączony albo otwarty, gdy woda może tam płynąć. Tylko wtedy żądanie przechodzi. Gdy nie da się go odczytać, żądanie czeka, a alarm to powie.

## Who wins

The first row that applies decides. Both paths alike unless said.

| # | Situation | Water path | Relay path |
|---|---|---|---|
| 1 | Control off, handed back, latched, blocked | SB writes nothing, or hands back; held valves are closed. No guard or pause of SB's acts; a thermostat may heat | the same |
| 2 | Boiler link lost | stale: nothing is written, not even "off"; after 5 minutes a hand-back, as today | does not apply: the link is the relay |
| 3 | The boiler's fault | off, also in the recognition period | the same |
| 4 | VT's "Stopped" | ends I23, I26 and W9 at once. It decides no more than that: VT's own "off" then stands, and row 7 may still heat, as today | the same |
| 5 | Recognition period | the last command goes on and nothing new starts; rows 3 and 8 still turn it off | the same |
| 6 | Least pause (W4) | off, for every asker | off: the relay stays off |
| 7 | A circuit of other automation asks by its entity and has its own way (R8) | on, through rows 8 and 9 | the same |
| 8 | Guard held or locked, or a relay still opening before a start (W61) | off; I23 and I26 end | the same |
| 9 | Outdoor cut-off (W33) | off; a circuit of other automation still heats, as today | the same |
| 10 | VT's helper on, and not for held valves alone (R40) | on | on |
| 11 | VT waits its delay while SB heats (I23) | stays on | the same |
| 12 | VT's "off", its first moments (I26) | stays on for the hold in force | the same |
| 13 | A circuit of other automation asks, through its rooms or without the tick | on | on |
| 14 | Anything else | off | off |

**Hot water** is the boiler's own. A running draw ends rows 11 and 12 and W9's holds. Rows 3, 8 and 9 turn heating off and leave hot water alone; the pause goes on counting. **Two holds:** the upper row's reason is shown; heating comes back once
none holds. **In the recognition period** what the guard turned off stays off to its end, as with a fault. **W9 decides nothing in this table** but row 10: it holds valves, not heating.

## What Smart Boiler gives out

One `binary_sensor`, **Heating held** (`heating_held`), made where control is set up and the guard, the pause, W9 or the cut-off is on.

- **On:** were VT to call now, no heat would come, not even once VT's activation delay is over, because SB holds it back (W61, W4, W33, R40). With the guard: SB does not heat for the rooms and the sum is below X. It does not look at whether VT
  calls, nor at the flame or the pump.
- **Off:** SB holds nothing back; so also while only a relay is opening, in a burn with a sum between Y and X, with control off, handed back, at a fault, in hot water.
- **Unavailable:** SB does not know: before its first step after a start, and after a step that failed.

| Attribute | What it holds |
|---|---|
| `reason` | `valves_too_closed`, `valves_not_known` (the lock), `least_pause`, `outdoor_cutoff`, `only_held_valves`; none while off |
| `may_start` | whether SB would heat now if VT called: also `false` at a fault, while a relay opens and in a pause's last moments (R12, R13); none while SB does not control |
| `start_above`, `stop_below` | X and Y; none with the guard off |
| `openings_sum` | the sum now, in percent, as it counts now |
| `openings_not_known` | how many valves count as 0 because they cannot be read |

Why the state is not "the boiler may start": in a burn with a sum between Y and X it would read "no", and ZBD would stop a burn that may go on. The owner's four values (2026-12-28) are all in the attributes. The outdoor cut-off keeps its own
sensor. Beside it: **Valve held open** (R41), the alarm sensors **Heating locked: a valve cannot be read** (`alarm_valves_not_known`) and **A held valve did not close** (`alarm_valve_not_closed`), and the event
`vtherm_smart_boiler_valve_lock` (`type` "start" or "end", rooms, valves, sum, limit).

## Smart Boiler as Versatile Thermostat's decider

- **R21. When it registers:** control is set up; the guard, the pause, W9 or the cut-off is on; no enabled ZBD entry exists. Last in the setup, taken away by `entry.async_on_unload`. The test is the registration itself: refused as not supported,
  SB is no decider and everything else works the same.
- **R22. The answer comes from memory:** `False` where "Heating held" is on, else `None`. Also `None` before the first step, with control off, blocked or handed back, and at an error inside. Each question's `threshold_decision` is kept for R18.
- **R23. Never `True`.** VT obeys it even in "Stopped" (fact 13), and SB has no use for it.
- **R24. SB asks VT to decide anew** whenever its own answer changes, never inside an answer. Refusals (not configured, not supported) are caught; VT asks by itself once it can.
- **R25. The helper off by SB's own "no" is not "VT does not call":** not for the reasons, not for "Gives no heat", not for I26's samples, nor for the analyses (table below).
- **R26. A circuit of other automation** that SB heats on its own is not told to VT.

| What happens | What Smart Boiler does |
|---|---|
| ZBD is there at the start | never registers. ZBD reads the sensor and tells VT |
| ZBD is added or switched on | leaves the place at Home Assistant's announcement, before ZBD's setup begins (fact 24). Until ZBD registers VT's thresholds decide; SB's holds go on |
| ZBD is switched off | the announcement comes before its unload, so the place is still taken: SB tries again at its next steps until it is free |
| ZBD is removed | registers at the announcement |
| ZBD is there but fails, or was not given the sensor | SB holds the boiler all the same. VT's helper may stay on, and Auto-TPI may learn from cold cycles. The guide says to pick the sensor in ZBD |
| Another plugin holds the place | the same; SB tries again once nobody is registered. Diagnostics show who tells VT |
| Another plugin comes later | VT refuses it: SB has the one place. The changelog and the guide say so |
| VT reloads | the registration stays (VT-21); SB looks at each step whether it is still the one |
| SB's settings are saved (a reload) | VT's thresholds decide for some seconds: at most one more VT delay, and no start, as SB holds the boiler |

**ZBD's side is its own project's order,** not a step here: read the sensor, pass `on` on, register again once the place is free. It should go out before this or with it. Without it Auto-TPI learns wrong in houses with ZBD; the boiler is
protected all the same.

## VT 14: "this room wants heat"

- **R27. For a valve-regulated room outside "auto"** `zone_wants_heat` and `zone_calls` get one more condition: the share VT applied is above 0. With mode heat and `device_active`, which both have today, that is VT 14's own rule (fact 16). The
  share is the one VT's power hook tells (`ZoneState.on_percent`), not VT's live `on_percent`, whose reading acts on the regulation (`vtherm_attributes.py:30-35`). Share not known: as today. Every other kind of room stays as it is.
- **No look at VT's version is needed,** so it changes something on VT 13 too, with every option off. On VT 14 the two functions then agree. Up to 13.1 each keeps today's answer, less a room at a share of 0: `zone_wants_heat` still needs the head
  active there, and `zone_calls` still takes VT's "heating" for an open valve with an idle head (W32). One case differs from VT 14: a room with several heads of which one is off (VT-63).
- **Without it, on VT 14,** a room that wants none would light the boiler through a circuit of other automation that asks by its rooms (`core/controller.py:1565`), turn "Gives no heat" on (`control.py:743`, `:6545`), keep its claim on the water
  (`core/water.py:131`), and be named by the resting relay's notice (`control.py:6752`), the settings' count and the page. The comfort correction (`core/controller.py:2044`, not offered now) takes the same rule; the history's own copies
  (`core/history.py:439`) stay.

This is W59 for these rooms. Its worry, a boiler lit more often for a room nearly warm, is VT 14's own rule from now on; the guard is the safeguard W59 asked about.

**🔒 The pins** (`VT_TESTED`, CI, `vendor/`) move only once a regular VT 14 is out, was checked, and the owner says yes.

## What tells something wrong today, and its cure

"Held" is a new recorded series, beside the cut-off's (`core/history.py:113`): "Heating held", and a relay's opening time (R12) as a kind of its own. "A hold" here means both.

| Feature | What would be wrong | The cure |
|---|---|---|
| Heat call, its event, the assistants, the page, the journal | "rooms call, VT does not"; with a relay opening "VT calls, no heat" | R17's reasons; the journal notes a hold's start and end, not each relay's opening |
| "Gives no heat" | the wrong reason; off in VT's delay after a hold; on for a room whose valve SB holds | R19, R20, R40 |
| The page's drawing, the rooms shown calling | a room held by W9 "takes heat" | shown as "held open for the pump" |
| "Rooms can never call alone" (`core/zone_call.py`) | advises lowering VT's threshold | hours held are left out |
| "Rooms keep calling", the last stop (`core/stops.py`) | a hold told as a rest, or as a call with heat | a hold while a room calls is neither |
| Where the starts come from (`core/starts.py`) | blames VT's cycle | a start after a hold gets a trigger of its own |
| Frequent starts (`core/alarms.py:335`) | the text blames the call | names the guard, and a short W with relays, where most starts follow its holds |
| Unstable ignition (`core/alarms.py:410`) | a burn SB cut counts as a failed one | burns ended by SB's command do not count |
| Breaks; hysteresis from burns (`core/breaks.py`, `core/daily.py`, `core/water_bands.py`) | SB's stop read as the boiler's own | spans held, and burns ended by SB, are left out |
| Long burn without warming (`core/long_run.py`) | a hold is a gap, or ends the run early | held time ends no run and adds nothing to it |
| No sign the boiler heats (`core/heat_sign.py`), the relay's proof | their time starts anew after each hold; with short burns never complete | kept: no false alarm. The guide says so |
| I26's learned length (`core/off_hold.py:163`) | SB's own "no" taken for VT's "off" | an "off" inside a hold, and the return after it, are no samples |
| The building's heat loss (`core/building.py`) | hours held bend the fit | a day held for over 6 h in all while a room called is left out; W33 goes on leaving out any day. Leaving out each day with a short hold would leave no fit. 6 h is ours |
| Low-flow warning (`core/alarms.py:1015`) | tells of an ordinary overrun after the guard's stop | R14. A valve held by W9 counts as open there: it is |
| VT's Auto-TPI | learns from cold cycles | R21, R22; a part-heated cycle cannot be cured (fact 15) |
| VT's plugin for heating failures (1.1.0) | reads a room's share and temperature, not the hold: a room held for long may be told as failed, and VT then stops Auto-TPI there (VT-31) | none in SB; one line in the guide |

## Restart, unload, crash

| What | Guard | Pause |
|---|---|---|
| Home Assistant restarts | R6: a kept "heat" goes on and is judged once every opening is read, or after 10 minutes; else held until X. The lock's alarm not before that | the moment of the last stop is stored with the last command (a new optional field); missing: no pause |
| VT reloads | R6 | goes on |
| SB's settings saved | as a restart | from the store |
| SB unloaded or removed, Home Assistant stopped | the hand-back, as today. A thermostat may then heat against shut valves: the guide says so | none |
| A step of SB's fails | as today; the sensor turns unavailable, the answer to VT `None` | the same |
| The clock set back | a wait that began later than now counts from now | the same: never longer than set |
| A VT that asks no decider put back | acts on; VT cannot be told | acts on |

W9: the table after R41. The clock set back never lengthens a hold: it is timed by the running clock, and after a restart it is over anyway.

## Settled here, to be approved with the plan

Beside the four points of "What the yes to this plan covers":

1. **X 50, Y 25; X at most 100; Y at least 10 below X.** A little stricter than "Y lower than X": a small gap at a large X added starts (SIM §3.1).
2. **Fixed values, not settings:** 2 and 10 minutes (alarm, lost opening), 1 h with 1 K, 6 h, 5 minutes of VT's delay; for W9 20 and 5 minutes, 30 minutes with 1 °C, 60 s, 2 points, 8 s. Each with its source or marked as ours; scope §7's table, provisional (K4).
3. **"Start above X" is taken by the word** (R3): once SB has stopped, X is asked for again, also between Y and X. The boiler's own relights in a burn are free: asking for X there gave three to eight times as many stops (SIM §3.7).
4. **What counts as shut:** VT's own closed position, and anything up to 5 %.
5. **The low-flow warning waits 10 minutes in the overrun** (R14): that changes the owner's 5 minutes of 2026-12-28 for that part only. Taken back by the owner ("Settled while building", point 23).
6. **W33 is told to VT too:** Auto-TPI no longer learns from its cold cycles, and after the cut-off lets go VT waits its delay once more. **So SB takes VT's one decider place in every house without ZBD where only the cut-off is on,** which it is by
   default; a third plugin that wants the place is then refused by VT. In the changelog.
7. **R27 acts with every option off, on VT 13 too:** a valve-regulated room at a share of 0 no longer counts as calling.
8. **A pause holds a tank and a frost call too** (R15), also a circuit with its own way: 10 minutes at most, by our reckoning under 0.2 K.
9. **The least pause is hidden on a VT that asks no decider,** though SB could act without one: VT would go on believing the boiler heats. An older VT put back does not switch off a guard or pause already set: "offered only from" is read as
   offered, not as acting. W9 does stop there: on VT 13 a held valve keeps the boiler on.
10. **W9 holds a valve where it stands** (R35), and only in rooms straight from the boiler (R32).
11. **Beside ZBD too, SB turns heating off where only held rooms call** (R40): for 20 minutes at most it may overrule a ZBD that calls for a reason of its own.

## Settled while building

The first pull request, 2027-01-01. Where a rule above says otherwise, this holds.

1. **What the last burn was for** is stored with the last command: the rooms, or only a circuit that passes the guard. Only a burn for the rooms goes on between Y and X after a restart (R6); a tank's own goes on while the tank asks, and until its request can be read, for 10 minutes at most.
2. **A circuit behind a mixing valve SB runs, its rooms not told by VT:** in a burn for the rooms its way counts as open for 10 minutes after VT last told one of them (or after the start), then as shut. A room with a dead device is never started, and would else keep the boiler on for ever.
3. **Who asks, once VT tells a room no more:** as last told for 10 minutes; then only a thermostat still there, in a heating mode and not under "Stopped". So VT switched off in summer gives no lock and no alarm.
4. **Whether VT would call** (R18): a room that calls stands for VT's call only where VT asks a decider that is not SB (Zone Boiler Demand, another plugin). A VT that asks nobody is judged by its helper, as before.
5. **The sum is shown rounded down** everywhere, so it never reads as enough while heating waits.
6. **A hold whose cause changes is one hold in the journal:** one more start with the new cause after 2 minutes, one end. "Table of cures" had an end and a start.
7. **After a failed step** the boiler is handed back, "Heating held" is unavailable, and a hold told in the journal ends there.
8. **Rooms that never tell an opening** have a repair with words of its own; the alarm keeps its name.
9. **With one single room, dead, on the water path,** the hand-back wins over the lock ("Who wins", row 1).
10. **I26's learned length:** SB's own hold counts as "the rooms called again" only after 30 seconds in which SB neither heated nor held wanted heat. A hold that begins as the burn ends is none.
11. **Breaks of a circuit that passes the guard,** during a hold, are not counted for the rooms.
12. **The one run on the real rules** (W61.12): no rule broken in 534 runs; with the guard off every command as before. Five houses of 244 pass the limit named under "Tests", all with relays: three with a 5-minute cycle in cold weather (1 to 2 starts a day → 8 to 13.5), ten rooms on 15 minutes (17 → 21, cured by a wait
    of 15 minutes) and one with VT's delay at 5 minutes (6.5 → 10.5). The guide advises cycles of 10 minutes or longer.
13. **VT's delay and the guard run together** (R12), so together they cost less, and give less, than fact 36 says: with VT's delay at 1 or 2 minutes the guard changes nothing in houses with relays on 10 or 15 minutes. Put to the owner on 2027-01-01, who chose **"1b"** the same day: **T is the longer
    of VT's delay, at most 5 minutes of it, and SB's own field** (the summary, the list of what the yes covers, R2, the settings table and the field's help above say VT's first). With a longer T the form advises a longer wait: T + 7 minutes, 10 to 15. The field at 0 leaves VT's delay alone. In the trial's twelve houses with a delay of 1 or 2 minutes no house starts more often, the pump's time against shut valves
    falls by a quarter to three quarters, and the worst room is 0.01 to 0.07 K colder.

The second pull request, the least pause, 2027-01-01.

14. **A pause never ends a burn** in the history: the step that ended it is recorded as without the pause. So a burn VT or the limit ended is counted as before, also where another plugin answers VT.
15. **The cause of a start:** the limit's where the limit ended the burn before, or held on after the pause; the pause's only where something else had ended it. Else the limit's short wait would be hidden behind the pause.
16. **A call that comes back within a pause** is a return of VT's call at that moment (I26.2), once one step has shown that nobody called; the 30 seconds of point 10 are not asked for there.
17. **VT waiting its activation delay inside a pause** is a call the pause keeps back: "Gives no heat" is on.
18. **Control switched off inside a pause, then Home Assistant restarted:** the rest of the pause is lost, 10 minutes at most. The boiler was handed back meanwhile.
19. **At the first setup** the option is not offered: the level of detail is chosen after the step it stands in. It is found in the settings afterwards.
20. **The limit and the pause at once:** the step that ends the burn names the limit also on "Heating held", and time in which both hold is the limit's in the history, as without the pause. Read back from the recorder it is the pause's.
21. **A tank in a pause:** its request is no return of VT's call, and "Outdoor cut-off" is off while it waits: it would be heated on a warm day too.
22. **One pull request for both parts.** They are related and were finished together (the owner's rule of 2026-12-26), so they go into `qas` as one.

The third pull request: the sooner alarm and W9, 2027-01-01.

23. **The low-flow alarm protects the boiler and comes as soon as it can** (the owner, "1a", in place of R14): after **3 minutes** of burning against shut valves, or **5 minutes from the flame going out**, each counted on its own; a flame never known counts as out; 8 minutes at the latest, whatever the flame does. A burn of
    3 minutes or more that ends is told at once. 3 is the soonest honest time: SB's own hold of VT's "off" lasts 3 minutes at most, and a thermal actuator takes about 3 to shut. In 24 simulated houses it comes 0.1 times a day while the boiler burns and 0.6 with the flame out.
24. **One setting: "alarm only" or "hold heating and alarm"** (the owner, "tak"). It is the guard's own switch, shown as a choice of two, the alarm only at the start; what is stored stays a yes or no. With a VT that asks no decider it is not shown, and the alarm works by itself.
25. **The guard holds no later than the alarm:** with every valve and relay known and shut in a burn it holds after 3 minutes, where W is longer (rule 6b in `core/valve_guard.py`). A room that cannot tell its opening may be a way for the water: W alone counts there. In 144 runs: nothing changes where VT calls by its
    count of devices, but for mixed houses (7.2 → 8.0 starts a day). Where VT calls by power, which keeps the boiler on through the relays' off parts, burning against shut valves halves; floor heating on relays then starts 19 times a day in place of 14 (9 with no guard). The guide advises the count.
26. **W9.1, VT 14.0.0-beta1's own code:** every fact the rules build on holds. VT 13.0.2 has the same hook and asks as well; only its count differs, so W9 is still not offered there. VT closes a valve also with no room temperature known, and asks a new thermostat's open valve with the cause "startup" first; SB answers nothing to either.
27. **The end of the pump's run without a believed signal** (R37): 5 minutes from the later of SB's stop and the burner going out. A signal lost for up to a minute still counts as it last read.
28. **No share told after a crash** (the table after R41) is taken as "VT wants it shut" only after the longer of 5 minutes and the room's cycle and a minute: VT tells the share at each cycle's start.
29. **A room not known** counts as one that calls: SB turns no heating off for held valves alone beside it (R40), and without the guard nothing is held there (R33). With the guard a valve is held all the same: its opening counts for nothing, so the guard ends the heating after its wait at the latest, and until then the water has a way.
30. **Nobody wants heat while only held rooms call** (R40): the time is no held heat in the history, so I26's samples stay clean.
31. **The alarm keeps silent beside a circuit with its own way:** while a circuit run by other automation, ticked "Has its own way for the water", asks and its way is not read shut, the water has a way, so the rooms' shut valves are not judged (the reason `circuit_own_way`). And with a bypass or a header ticked rule 6b is left out: no alarm comes there.
32. **VT's questions may overlap:** the newer one rules, and an older one still waiting is answered "written by the plugin", or VT's older value would land last. A valve is held only where the last thing VT told of it was an opening: after a hold that was refused or has ended VT opens it again first. A valve two thermostats name is never held.
33. **After a crash** (the table after R41) what VT last asked to write there, where the plugin heard it or VT kept it over the plugin's own restart, settles whether the valve is to be shut; the room's share only where VT has asked nothing yet. The two agree: VT asks before its share moves the valve.
34. **A valve Home Assistant no longer has** for 10 minutes loses its note, with a line in the log: nobody could close it any more.
35. **R40 acts only where every room is known** and none calls or wants heat; not in the recognition period, nor while VT's helper is unknown.
36. **The sensor and the alarm exist** where the option is on with a VT that lets valves be held, and where an earlier run left a note; also with a bypass ticked, though nothing is held there.
37. **While VT reloads** neither the guard nor W9 can be switched on in the settings: the form says to try again in a moment.
38. **A valve that does not close in 10 minutes** is the alarm's from then on: its room counts as held no longer, for the boiler's call (R40) nor for the sensor, which SmartPI may use as a disturbance. So held valves alone keep heating off for 20 minutes after it at most where the valve obeys, and for about 30 where it does not.
39. **A thermostat that regulates the noted valve no more** (its kind changed, another valve picked) ends the note: SB never writes a valve VT does not regulate; where it does not read closed, a notice says so. The same notice comes for a valve gone for 10 minutes, and where no control runs to tell the alarm.
40. **VT's one decider place** is asked for only where SB may have something to answer: not for W9 alone beside a bypass.
41. **W9 as it was built, in the simulator** (192 runs, 2027-01-01, `sim-w9/`; fact 39 is the trial of the rules before the code): with every valve in percent the pump's time against shut valves falls from 4 to 6 minutes a day (17 at worst) to 0, with and without the guard; mixed with relays from 3.1 to 1.5 and from 14.4 to 11.1 with the guard. At most one start a day more and 0.02 K on the day's highest temperature.
42. **The reason held heat is told to everyone** (the owner, 2027-01-01, in our words: SB gives it on an API or in another universal way, and whoever wants to reads it). `vtherm_api`'s decider answers only yes, no or nothing, with no place for a reason, so the universal way is Home Assistant's own: "Heating held" is there wherever control is set up — no longer only where a hold is on —, and the guide (4.16) lists every code of "Heating held", "Heat call" and "Gives no heat" as an interface that stays.

## Steps

One agent a step, core first. Sizes are our estimates in changed lines, code / tests.

| Names the coder and the test writer both use | |
|---|---|
| `core/valve_guard.py` | `GuardConfig` (X, Y, T, W), `GuardState`, `Opening` (percent, relay, on since, mixed, held, room asks), `guard_problem`, `follow_guard` |
| `core/least_times.py` | `PauseConfig`, `pause_problem`, the pause; pure |
| `core/valve_hold.py`, `valve_writer.py` | W9's rule, pure; the hook, the note, the writes: the one module that writes a room's valve |
| `core/controller.py` | `Reason.VALVES_TOO_CLOSED`, `VALVES_NOT_KNOWN`, `VALVES_OPENING`, `LEAST_PAUSE`, `ONLY_HELD_VALVES`; `ControlInputs.openings` |
| `boiler_decider.py` | the one module that registers with VT |
| Settings | `valve_guard`, `valve_guard_start`, `valve_guard_stop`, `valve_guard_opening_min`, `valve_guard_wait_min`, `least_pause`, `hold_last_valves`; at a circuit `own_way`, `own_way_entity` |
| Entities | `heating_held`, `valve_held`; `ControlAlarm.VALVES_NOT_KNOWN`, `VALVE_NOT_CLOSED` |

**First pull request: the guard, the sensor, the decider, VT 14's rule**

- **W61.0 ✅ The owner's yes** to this plan and to the code (2027-01-01).
- **W61.1 ✅ The room's call by VT 14's rule** (R27), in `core/demand.py`; its callers checked one by one. 40 / 150.
- **W61.2 ✅ The openings** in `vtherm_link.py`: each device with its reading, not a room's widest; the largest openings, the closed position and the cycle from VT; the devices kept through VT's reload; rooms outside the boiler. W62's reading stays as
  it is. The list of `test_vt_boundary.py`. 180 / 350.
- **W61.3 ✅ The guard's rule** in core (R1 to R6, R9, R10, R12, R13), pure, in the manner of `core/outdoor_cutoff.py`. 260 / 550.
- **W61.4 ✅ In the controller** (R7, R17, R18, "Who wins"): beside the cut-off, joined to `stopped`, in the recognition period, both paths, the second circuit too; `may_start`. Opus. 200 / 500.
- **W61.5 ✅ The circuits' own way** (R8): the tick, the entity, their form and texts. 120 / 250.
- **W61.6 ✅ The sensor, "Gives no heat"** (R19, R20) **and R14.** 220 / 350.
- **W61.7 ✅ The lock's alarm, its repair with the button, the event, the two warnings** (R11). 250 / 400.
- **W61.8 ✅ The decider** (R21 to R26). 200 / 350.
- **W61.9 ✅ The history and the analyses** (the table of cures). 350 / 500.
- **W61.10 ✅ The settings,** their texts in both languages, the lists of rooms, the repair for a stored value. 250 / 450.
- **W61.11 ✅ The page, the journal, the assistants' tools, the diagnostics;** the page built. 300 / 300.
- **W61.12 ✅ One run on the real rules** (below, "Tests"), its result to the owner where it passes the limit named there.
- **W61.13 ✅ The critique of code and tests,** and its fixes.
- **W61.14 ✅ The documents** in both languages, the changelog, and their critique.

**Second pull request: the least pause**

- **W4.1 ✅ The pause** (R13, R15, R16): the last stop's moment in `LastCommand`, its place in the controller, the sensor, VT told one delay early. 150 / 300.
- **W4.2 ✅ Settings, texts, page, tools, documents, critique.** 150 / 250.

**Third pull request: VT 14 itself**

- **V14.1 🔒 The pins,** once a regular VT 14 is out: what changed since beta1 is read and reported, and the owner says yes. With them the real-VT tests of the decider and `VT_TESTED`. 50 / 200.
- **V14.2 J4's bench and scenarios** for the guard and the times (below), the main session's. 300.

**Fourth pull request: W9**

- **W9.1 ✅ Facts 19 to 22 tried with the real VT 14,** as tests that stay: a held valve is not closed by VT, a room off writes nothing, a small share calls, `written_by_plugin` in both cases, the first writing after a start, a room whose valve is dead since the restart. What differs goes to the owner before the next step. 0 / 250.
- **W9.2 ✅ The rule** in core (R32 to R35, R37, R40), pure. 200 / 450.
- **W9.3 ✅ The hook, the note, the writes** (R36, R38 and the table after R41): start, unload, shutdown, VT's reload, recalibration. Opus. 350 / 600.
- **W9.4 ✅ In the controller and the decider** (R10, R40), the sensor, the alarm and its repair (R39, R41). Opus. 180 / 350.
- **W9.5 ✅ Settings, texts, page, tools, journal, diagnostics.** 200 / 250.
- **W9.6 The bench with valves in percent and its scenarios** (below), the main session's. 350.
- **W9.7 ✅ The critique, the fixes, the documents** in both languages, scope §9 first.

**Then 🔒 the J4 run** on the deployed `qas`, started by the owner.

**Possible before a regular VT 14:** the first two pull requests, with a stand-in for VT's side built on `vtherm_api` 0.15.0's own contract; the real VT 13.0.2 shows the refusal "not supported". W9.2 can be written early too. With VT 13.0.2 neither the guard,
the pause nor W9 is offered; a user would see R27, R14, the circuits' tick and better reasons. **The release waits for** a regular VT 14 and the owner's yes to it, all four pull requests, the J4 run, and ZBD's change
out or going out with it.

## Tests

The test writer works from this plan. Negative cases sit at every place data enters.

### The guard, the times, the rooms, in core

- **The sum:** two valves of a room add up; a device named twice counts once; 49.9 / 50 / 50.1 at X; 25 / 24.9 at Y. A valve's reading: text, NaN, below 0, above its maximum, a maximum of 0 or missing, a bool: 0 or the 100 of W62's rule, never an error.
- **Shut:** 5 and 5.1 %; `max_closing_degree` 90 with a valve at 10 and 10.1 %; six rooms at 10 % make 0; the setting missing, a text, NaN, below 0, above 100: as 100; 0: the valve never counts, as in VT.
- **Start and stop:** in a burn at 30 %, with the boiler's own relight: goes on. VT's "off" at 30 % and its call back: held until X. W 1, 2, 10 and 15: one second before W below Y and back: nothing; at W: off; a break starts it anew.
- **Relays:** T 0, 3 and 10: on for one second less and for T, before a start and in a burn; off for one step; unavailable; inverted; a time later than now. T equal to the cycle: counts only when on through. **T from VT:** its delay 0, 10, 180, 300, 310 and 600 s, missing, a text, NaN, below 0, a bool; changed while a relay opens and in a burn, longer and
  shorter: an open relay that counts 0 again stops the boiler only after W; VT reloading, and gone since the start; the field at 0 and 10 beside each. 10- and 15-minute cycles over a day with T 3 and W 10:
  no more starts against "no guard" than fact 36 gives for the worst house.
- **The lock:** one lost beside enough others: no lock; one lost that is the only one asking; all lost; a plain head alone, and beside a valve at 40 and at 50 %; the lost room off or satisfied: no lock; 12 h: still locked; back: starts at X. In a burn a loss
  shorter than W changes nothing. One reading in every two minutes: no alarm, no crash. A room asks with its share missing, NaN, 0.
  **An ordinary start is no lock:** a plain head asking while a relay is on and opening, T 3 and 10: no lock, no alarm, no event. Over ten cycles, with the relay's off parts and with heat for 5 minutes of each: one alarm, one event at most, one end. A room VT has not started, its valve
  dead since the restart: the alarm after 10 minutes, none where its last mode was off or VT is "Stopped".
- **Mixing valves:** closed for safety in a burn: its rooms count 0, off after W; **no start while it stays closed for safety, its rooms open and calling, over an hour**; safe again: it starts. Closed by the hold itself: the house still starts. Closed with none of its
  rooms calling, beside another circuit below X: no start, no loop.
- **Circuits (R8):** not ticked; ticked; ticked with the entity on, off, open, closed, opening, unavailable, missing, of a wrong kind, a text. Rooms between Y and X beside a passing circuit: they do not keep the boiler on after it.
- **Numbers:** each missing, text, NaN, a bool, just inside and outside; Y equal to X, above X, X − 9, X − 10; swapped.
- **The pause:** 1 s before and after its end; after a stop by VT, the guard, a fault; the stored moment missing, NaN, in the future, a year old.
- **R27:** every kind of room by mode, share (none, 0, 0.04, 1) and `device_active` (yes, no, none). **R14:** flame on, not known, out: 4:59, 5:00, 9:59, 10:00; the flame back at 7 minutes; on and off every minute: warns at 10 at the latest; warned at 5:00, the flame
  out at 5:30: it stays, with no second one.

### W9, in core and with the hook

- **Begins** only as R33 says: another valve at 5 and 5.1 %; with the guard the rest at 24.9 and 25; two closings in the same moment: one held; no guard and another room calling, before and in the hold; a circuit of other automation asking, with and without the guard; VT's first
  writing after a start with the valve open; a closed value under the entity's least; no burn; a burn for hot water; a cause other than regulation; each "never" of R34, one test each; 0.9, 1.0 and 1.1 °C above the
  highest setpoint, now and 29 and 31 minutes ago.
- **Ends:** each cause of R37 and each row of the table after R41; pump signal missing, stuck on, stuck off, blinking, unavailable; 19:59 and 20:00 after the end of heating, with W 15 and an overrun of 5, W 10 and 15; `settle_sec` for each mix
  of guard and I26's hold, and the hold over when it is; no second hold of the same valve without a new demand.
- **The hook:** a request with a field missing, NaN, a bool, an unknown entity, an unknown cause; the store failing, or slow by over 2 s: `None`; an exception: `None`; never a write inside the call; the answer always the closed value VT asked for.
- **The closing:** done; refused by the service; the entity unavailable for 5 and 60 minutes; the value read back wrong, old, text; read as 34 and as 20 where it was noted at 35 (the note stays, written again, the alarm); as 60 (the note goes); the closed value plus 1, 2 and 3 points, with an entity's step of 1, 5
  and 10; an `input_number`; with and without a closing entity; the alarm at 10 minutes and its end.
- **One at a time (R38a),** each in both orders: VT opens between SB's two writings; VT opens while SB's first writing is in flight for 1, 7 and 9 s; VT asks for "closed" while SB closes; sleep in a hold and at its closing. At the end the valve and the closing entity
  stand where VT wrote them. VT's report of SB's own answer (`written_by_plugin` true) does not end the note, nor does VT's own "closed"
  (false) with the valve deaf, in the closing and after a restart: written again, the alarm. A slow head, 40 sent and 25 read as VT asks for "closed", then 40 reached: the note stays.
- **The note:** broken, of an unknown room, of a valve that is gone, a year old, twice the same; after a crash with the valve still open, closed, a little lower, wider; the share 0 with both thresholds 0; under, at and above the larger threshold; from 4 to 5 %
  under a threshold of 10; never told; the thresholds missing, text, NaN; VT's first writing before and after SB is up.
- **Never wider, never elsewhere:** over all runs every write SB makes to a room's valve is the noted closing of a valve it holds, never above where it stands. A guard test finds no other module that writes one.

### At control's level, both paths

Each asserts what is written to the boiler, the mode and the reason, and that nothing crashes.

- **"Who wins":** one test for every row, and each row against the next. The table in `test_controller.py` grows. The reason shown is the upper row's.
- **The guard's stop** in I23, in I26, in the recognition period, in hot water, with the second circuit alone on.
- **One relay room calling alone, T 0, 3 and 10 minutes, VT's delay 0, 120, 300 and 600 s:** the start comes at the later of the two, never at their sum; on for one second less: none.
- **No safeguard rests on VT:** runs with VT's side answering, refusing, raising an error, never asking, and with ZBD there and silent, VT's helper kept on. In each **no run heats while held or in a pause, and from the same state the "off" comes at the same time.** The
  starts may differ: VT's delay begins anew after a "no".
- **All of it off:** a day's run writes exactly what it writes today, with two exceptions, each with its own test: W33's holds with SB as the decider (VT's delay after them), and R27, on VT 13 and 14.
- **A tank asks** through a held guard: heated with the tick, not without it, not with its entity unreadable, and then the alarm.
- **Openings lost for 12 h in frost,** two runs. *VT still calls* (plain heads, relays with a threshold by power, or ZBD): off after W, locked to the end, the alarm after 2 minutes, its frost words below 5 °C. *VT stops by itself:* the same alarm and the same reason. The
  button: the guard off, heating follows VT within a step of the reload; no other setting changed; pressed twice; pressed after the lock has ended.
- **Restart** in a hold, in a lock (the alarm not before 10 minutes), in a burn between Y and X, in a pause, in a burn with the openings coming in one by one; a crash; a save of the settings; an unload in a hold.
- **R40:** VT's helper kept on by a held room at a share of 4 %: heating off after I26's hold, VT told `False`, its helper off by that: still `False` to the end of the hold, no swing, no start; the same beside ZBD; another room calling: heating goes on. A day's run with W9 on: no burn begins or goes on for held rooms alone.
- **R11's hour:** guard, pause and VT's delay in turn; a relay's off parts; a burn at 59 minutes; 0.9 and 1.0 K; VT's threshold not reached.

### The decider, the sensors, the settings and the rest

- Registered only as R21 says; each refusal of `vtherm_api`; `False` or `None` in every state and **never `True`**, one test over all states; a request exactly when the answer changes, none inside an answer.
- ZBD there, added, switched on, off, removed, failing; another plugin first, or later; VT reloaded; a new `vtherm_api` object.
- "Heating held" on, off and unavailable in each state of its section; each attribute and reason; a pause's last moments with a VT delay of 0, 120, 600 s and unknown. "Valve held open" through a hold.
- After SB's own "no" nothing says "VT does not call": Heat call, its event, "Gives no heat", the journal, the page. With `threshold_decision` false, missing and true; beside ZBD.
- "Gives no heat" through a relay's opening, a hold and VT's delay after it: one "on", no "off" between; off for a room that is only held open.
- Every refusal, warning and list of "The settings"; the start value of W with and without a relay room, and a relay room added later; largest openings "80", "80,100", "", "x", more or fewer than the valves; a VT without a decider, a VT 13.1: hidden, and shown where stored. A
  stored value that cannot be used: the guard off, a repair issue, control runs. `config_flow.py` stays at 100 %.
- `test_translations.py`, `test_settings_texts.py`, `test_defaults.py`, `test_settings_every_field.py`, `integration/test_settings_state.py`, `integration/test_connections_record.py`, `test_e2e_fixtures.py`, `test_fixed_values.py`, `test_vt_boundary.py`, `test_llm.py`; the page's own tests.
  The table of cures: one test for each row that changes something.

**One run on the real rules** before the first pull request, and again before the fourth: the trial's houses, with the plugin's own control. The owner is asked where a house gets over 10 % **and** over 3 more starts a day than with no guard.

## J4

Checked against the notes on `devenv/j4/*.py` and the bench (MAP §10). Every simulated room is a relay that opens at once, and the boiler does not mind shut valves. So J4 shows **that** SB holds, stops and closes, not what it is good for.

**The bench needs first:** a VT that asks a decider (V14.1). For VG3 a way to make a relay unreadable (V14.2). For W9 and the rest of VG3 (W9.6) rooms under a VT `over_climate` that regulates a valve: a simulated head with an opening and a closing `number`, whose values follow what is
written, and a way to make them unavailable or deaf. The pump's overrun and its signal are there (300 s after the heating demand).

| New scenario | What it brings about |
|---|---|
| VG1, relay and gateway | one room calls: SB holds for T while VT's delay runs, then heat. All relays off: heating off after W, "Heating held" on, VT told "no" |
| VG2 | Home Assistant restarted in a hold, and in a burn: nothing lit too early, nothing cut without cause |
| VG3 | the only calling room's relay unreadable: off, the alarm after 2 minutes, nothing lit for 15; the repair's button: heat. With the percent rooms: the sum moved across X and Y |
| VG4 | SB's registration through VT's reload and a save of SB's settings. ZBD is not on the bench: its coming and going is for the integration tests |
| VG5, on `mixing.py`'s instances | the guard beside a mixing valve SB runs: after a hold the floor room calls alone and the house starts; the mixed water's sensor lost (as in MV5) with the floor alone calling: off after W, no start until it is back |
| VG6 | E7's circuit asks with all rooms shut: not ticked, no heat; ticked, heat |
| LT1 | a least pause on both paths, VT's threshold moved as in V7; VT told one delay early |
| HV1 | the last room's setpoint lowered in a burn: its valve stays open, closes a minute after the pump stops, read back; VT does not call meanwhile. Again, the setpoint raised in the hold and at the closing: the valve ends where VT wrote it |
| HV2 | in a hold: the room off, "Stopped", a window: closed at once. Then VT's reload, a save of SB's settings, a recalibration |
| HV3 | in a hold: Home Assistant restarted, then killed: the valve closed after each |
| HV4 | the valve deaf at the closing: written again, the alarm after 10 minutes, closed and cleared once it answers |

**To repeat,** as their code or what they watch is touched: OC1 to OC6 (W33 with a decider), E3, V3, V6 and V10 (VT's delay), V7 to V9 (I26), V2, V11, V13 and D8 ("Gives no heat"), E5, E6 (its rule "never off while VT's helper is on" holds only with these options off), E7 (a circuit of other
automation), MV1 to MV9 (the claims on the water, the valve's closing), R1, R14, R18, R19, B3 and the crash. **No scenario** looks at the low-flow warning (rule R14; the R numbers just named are scenarios).

## Documents to change (English and Polish)

| Where | What |
|---|---|
| `scope.md` §3, principle 2 | "missing data never switches heating off by itself": **a new exception with no time limit,** the guard's lock: an opening not known counts as 0. Opt-in, with an alarm, ended by the user |
| §3, principles 11, 12 and 14 | "none of them decides whether to heat"; "nothing the plugin counts or times holds heating off, or on, against VT"; "Anti-cycling, later"; new exceptions 8 (the guard), 9 (the pause), 10 (R40, a call by held valves alone), each with its reason; 1, 6 and 7 beside them (7: a circuit without the tick is held); frost calls. 14: "VT counts a valve held part open as an active device" changes with VT 14 |
| §5 | valves read "for the low-flow warning only, never for control"; the relay path without timers; the reasons of "Gives no heat"; the new sensors, alarms and the event |
| §7 | the missing-data rule and its stated cases; what ends I23 and I26, and I26's samples; VT's delay after SB's own "no"; Auto-TPI under the cut-off, now cured; frost; the low-flow row (R14); the anti-cycling rows; the table of fixed values |
| §8, §11 | "Not taken: a minimum burn" stays, with the owner's reason of 2027-01-01; "VT's central boiler stays and decides"; the restart pause "not built"; the decision of 2026-09-25 |
| **§9, W9's exception** | **SB writes a room's valve, and only this:** the closing VT asked for and SB put off, once per hold, with its repeats. It never opens a valve, never writes one wider, never decides a room's heat. Its conditions (R32 to R39). "It is not built yet" and "on any failure … the valves follow VT again" go: VT does not close a held valve, SB does, with a stored note and an alarm; and what is left if SB is gone |
| `CLAUDE.md` (English only) | the convention on the rooms' valves and relays (W62): read for control now, and written by one module; "No central hook"; the facts on VT 13.1 and 14 and on `vtherm_api` 0.15.0 |
| User guide | the guard with "How to choose them", what it is not, the lock and its way out, rooms that never tell; a tank's tick; the two times; W9: what it does, the risk of a valve left open, SmartPI's disturbance entity; the sensor, and to pick it in ZBD; floor heating and mixing valves; the plugin for heating failures; to switch on "availability" in the radio's integration, or a lost valve is never noticed |
| `docs/en/testing/test-environment.md` | the new test files, the stand-in for VT's side, the bench's percent rooms |
| `technical.md`, `literature.md`, `references.md`, the documentation maps | the new modules; the makers' sources used here |
| `CHANGELOG.md`, the board, `plan-0.3.md`'s entries | `[Unreleased]`, with SB in VT's one decider place; this plan's row, and the rows W61, W9, W4, W59 |

## Out of scope

- ZBD's own change, and any change in VT or SmartPI. A limit for each circuit: there is one sum for the house; where circuits have their own pumps behind a header, the guard is not needed.
- A least opening above 5 % from which a valve counts, a weight for each valve, a flow measured in litres. Anything worked out by itself: X, Y and the times are the user's.
- Opening valves for the sum, a "heat sink" room, valves held on relays and `over_valve`, behind a mixing valve, or for hot water and the pump's run in frost.
- The pump's counts (W10), duty cycling (W5, W8), a signal for each room (W21's second part).
