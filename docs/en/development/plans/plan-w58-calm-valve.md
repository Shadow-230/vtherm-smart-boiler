# Plan W58 — A calmer mixing valve: hot water, and water that is too warm

Status: where this item stands is on [the board](../plan.md).

Plainly: a floor heats through a mixing valve that the plugin opens and closes. The boiler goes off to heat hot water. The floor's
water cools, so the plugin opens the valve, step by step, though no heat can come. Then the hot water left in the boiler and its pipes
meets a wide-open valve. In about every fourth simulated house the floor's water gets too hot and the safety closes the valve. This
plan keeps the valve from opening then. It also makes the valve close sooner whenever the floor's water runs well above its target.

It concerns only a **mixing valve the plugin runs by its position** ("drive B"). A controller that takes a target temperature, a valve
the plugin does not run and a circuit the boiler mixes itself stay as they are.

## Where this comes from

- [`plan-w55-water-rise.md`](plan-w55-water-rise.md), "W58, beside a valve the plugin runs": its first part is built and released in
  0.3.0. Its last section, "The rest", holds the owner's order of 2026-12-26 for what is left. This plan is that rest.
- The owner put it into 0.3.2, planned first, the code only after a yes.
- Trials in simulation, 2026-12-28 (`research/`, git-ignored): `2026-12-28-valve-hot-water.md`, `2026-12-28-valve-ceiling.md`,
  `2026-12-28-w58-plan-start-while-told.md`. Random houses; **no real house was measured**.

## What goes in and what stays out

| | In this plan? | Why |
|---|---|---|
| **Hot water: the valve only closes, always** (R1) | yes | today only for an hour after a step of the setpoint |
| **Hot water: a position for the measured water** (R2) | yes | 23.2 to 24.8 % closed for safety today, 0.2 % with R1 to R3 |
| **After hot water: open again more quickly** (R3) | yes | without it 22 min too cool in the hour after, with it 14 |
| **How long the valve believes "hot water"** (R4) | yes, 🔒 W58-Q2 | R1 makes a false signal cost more than today |
| **Closing in proportion** (R5) | yes, 🔒 W58-Q1 | in place of the ceiling; helps wherever the water is too warm |
| The ceiling while the boiler's water is too cold | **no** | it leaves out what it was for: no help where the burner is out for over 20 min; it cools a floor on a weak boiler (19 → 37 min too cool). R5 does better and costs less |
| Waiting for the hot water in place of the fixed 2 minutes after a step | **no** | saves 1.7 min in ordinary houses, but closes for safety oftener where the highest water equals the target (19.5 against 8.8 %; W55's plan, "First part") |
| A field for the circuit's return sensor | **no** | the boiler's return did worse than none; the circuit's own return makes only the slowest houses 2 to 3 min quicker. Not worth a setting now |
| Keeping the mixed water and the valve's position | **no** | nothing would read them: "nothing is kept that nothing uses". Home Assistant keeps the user's own sensors |
| Learning the valve's position | **no** | about 2 min gained (1.5 against 3.5, median); the plain formula is as safe |
| Guessing hot water from the boiler's water where no signal tells it | **no** | closings fall from 26 to 1.5 %, but the floor is 5 to 8 min longer too cool, also where the water is hot for another reason |
| Opening in hot water up to the measured water's own place | **no** | tried for this plan: beside radiators no better than R1 (110 min too cool against 41 with R4) |

"Too cool" means, in the whole plan, mixed water more than 2 K below its target.

## What the plugin does today

Files under `custom_components/vtherm_smart_boiler/`, at commit df11f53a.

1. The loop: every 30 s, 2.5 % per K, integral time 240 s, a neutral zone of ±0.5 K, opening by at most 5 % and closing by at most
   20 % a step; a move under 1 % is not written (`core/mixing.py`, l. 100–115, `_loop_move` l. 726, `drive_valve` l. 741).
2. A step of the setpoint of 3 K or more takes the valve to a worked-out position, **X** (`position_for`, l. 619), for 2 minutes of the
   command to heat. For 10 minutes after them the integral time is 48 s where the water is over 1 K short and the boiler's water has
   come (`_integral_s`, l. 717).
3. In hot water, and 2 minutes after it, the loop only closes — but only within 60 minutes from X (`HOT_WATER_AFTER_X_S`, l. 138;
   l. 736). With no step in the hour before, the loop opens the valve while no heat comes.
4. "Hot water" for the valves: `MixingDrives.async_step(hot_water=…)` gets "Hot water has priority" **and** hot water now or within 120 s
   (`control.py`, `_async_follow_mixing` l. 3378, `_hot_water_lately` l. 4895). "Now" is `coordinator.draw_now` (l. 3213): the
   boiler's signal, else the flame without heating; unknown counts as none; a run read on for over 2 h is no longer believed
   (`core/stuck_draw.py`, `STUCK_DRAW_S`; the owner, 2026-12-06).
5. The step of the setpoint is refused beside such a valve in hot water and for 2 min after (`MixingDrives.ready`, `mixing_drive.py`
   l. 324). This stays, with the 2 hours of point 4.
6. The safety: mixed water over the highest + 2 K for 60 s, or its sensor lost, closes the valve at once, again every 60 s
   (`follow_safety`, l. 266; `_closed`, l. 596).
7. The commanded setpoint reaches the valve only with a step. It has to be handed over each time. It is always there: `None` only on
   the relay path (`core/controller.py`, l. 570), where a mixing valve is refused (`control_config.py`, `MIXING_ON_RELAY`).

## Facts

### From the trials

8. **R1 to R3 together ("rule D")**, 400 houses a case. Closed for safety, and too cool in the hour after (median / slowest tenth):

| | Closed today | With R1–R3 | Too cool today, min | With R1–R3, min |
|---|---|---|---|---|
| The circuit alone, 1 min of hot water | 4.8 % | 0.2 % | 8.7 / 32.5 | 11.9 / 32.5 |
| alone, 5 min | 23.2 % | 0.2 % | 11.2 / 37.6 | 12.5 / 32.9 |
| alone, 15 min | 24.8 % | 0.2 % | 11.5 / 36.5 | 12.9 / 33.1 |
| alone, a tank charged for an hour | 24.0 % | 0.2 % | 12.5 / 34.5 | 13.6 / 33.2 |
| with radiators, 5 min | 7.2 % | 1.8 % | 0.1 / 16.6 | 4.1 / 16.9 |
| with radiators, 15 min | 34.0 % | 2.0 % | 5.3 / 18.6 | 5.6 / 17.8 |

   In 95 % of houses the mixed water goes no more than about 5 K above its target, today mostly 34 to 38 K (after one minute of hot water 11.5 and 18.6 K). A second set of 400 houses agrees.
9. **R5 alone ("closing in proportion")**, 400 houses a case, 3 hours each. Closed for safety: the boiler lit 1 to 15 min late 5.0 → 0.2 %,
   15 to 60 min late 15.2 → 0.5 %, the burner out for 1 to 20 min 6.5 → 0.5 %, for 20 to 60 min 17.0 → 1.5 %, the highest equal to the
   target 67.2 → 10.2 %. The median of the too-cool minutes hardly moves.
10. **Both together** (200 houses a case, `dp-variants-2805.md`; more below): never more closings than R1 to R3 alone; the highest equal to the
    target 20.5 → 0.0 % alone and 19.0 → 0.5 % with radiators. Its cost beside R1 to R3 alone, too cool in the hour after, median: 0 to 0.4 min after an
    ordinary draw; 1.4 where the reading is frozen, 1.8 where the highest equals the target, 3.6 where nothing flows for 5 to 30 min after the draw.
11. **A circuit that starts while the signal already lies** was in neither trial; it was tried for this plan (120 houses, 3 hours). The
    signal stuck on: with R1 the circuit gets 35 % of its heat alone and 43 % with radiators, today 85 and 97 %. Every burn told as hot
    water, with radiators: 46 % against 100 %. The valve starts closed and may not open. R4 answers this.
12. The valve's pace of reopening is the one constant that matters much. The 5 K of R2 matters only for a false signal; the 2 minutes
    after hot water could be 30 s to 3 min with nearly the same result.

### From the literature

13. **The mixer in hot water:** with hot-water priority Viessmann 200-H, Buderus, Kromschröder, Siemens RVP and RVS, TECH and Danfoss close or
    restrict the mixer; without priority it goes on regulating. A German trade source (SBZ) names the heat left over after a charge as a
    hazard for a floor. The pumps' run-on is 15 s to 10 min. **Not found:** how the mixer opens again after it, or any
    source for the ceiling (`research/2026-12-26-valve-situations-3-fall-dhw.md`).
14. **How long a tank is charged at most** — a setting of the makers, read in their documents in `research/literature/`:

| Maker | The longest charge | As delivered |
|---|---|---|
| Wolf CGB-2, parameter HG20 | 30 to 180 min (300 in one version), or off | 120 min |
| Wolf MM, MI09 | 0 to 5 h | 2 h |
| Siemens RVP540/550, line 780 | 5 to 250 min | 150 min |
| Siemens RVL472, line 129 | — | 60 min |
| Vaillant VRC 700, §8.8.11 | settable, or no limit | — |

    So a real charge can last 2 hours and more. A bare limit of 40 or 60 minutes would cut real ones.
15. R2 and R5 are one law, that of a three-way mixing valve: the share of boiler water is (mixed − return) / (boiler − return). R2 applies it to the
    boiler's measured water, R5 to the mixed water. The return 5 K below the target is the first part's assumption.

### Assumed

16. Everything the simulation assumes: the houses, the sensors' delays, the valves' curves, how long the boiler rests after hot water (1 to 20 min).
    How often real signals lie, and how many boilers leave hot water standing in their pipes, is not known.
17. **Two mixed circuits at once were not simulated.** Each valve runs its own loop from its own readings; nothing is shared but the hot-water signal.
18. **Heating commanded off during hot water** (VT lets the boiler go) was not simulated. The rules below hold the valve still then, as today.

## Trial of both together

**This place is for the results still to come; the rules below hold whichever way they fall.** Three things are open, each one constant or one switch:

| Open | In the rules | If the trial says otherwise |
|---|---|---|
| R1–R3 with R5, 400 houses a case | built together, R2 before R5 | R5 left out while told (tried: 11.0 instead of 7.5 % closed where the reading is frozen, else nearly alike) |
| How long "hot water" is believed (R4) | 40 min, longer while the boiler's water is hot, 2 h at most | the two constants change, or the extension goes |
| The rare short cycling under R5 | from 3 K, at most 20 % a step | the constants change; so far 4 or 5 K do not cure it, and a slower closing eases it (10 % a step) or ends it (5 %), but then 2.7 or 8.3 % of houses close for safety where the boiler lights 15 to 60 min late, not 0.7 % (300 houses, `cycling-tune.md`) |

Results so far (400 houses a case, seed 4101, `dp-4101.md`, still running):

| | Closed: today | R1–R3 | with R5 too | Too cool in the hour after, median: today | R1–R3 | with R5 too |
|---|---|---|---|---|---|---|
| alone, 1 min | 4.8 % | 0.2 % | 0.0 % | 8.7 min | 11.9 | 11.9 |
| alone, 5 min | 23.2 % | 0.2 % | 0.0 % | 11.2 | 12.5 | 12.6 |
| alone, 15 min | 24.8 % | 0.2 % | 0.0 % | 11.5 | 12.9 | 13.0 |
| alone, 40 min | 19.5 % | 0.2 % | 0.0 % | 10.9 | 13.4 | 13.7 |
| with radiators, 1 min | 1.8 % | 1.8 % | 0.2 % | 1.0 | 0.3 | 0.4 |
| with radiators, 5 min | 7.2 % | 1.8 % | 0.2 % | 0.1 | 4.1 | 4.1 |
| with radiators, 15 min | 34.0 % | 2.0 % | 0.2 % | 5.3 | 5.6 | 5.6 |
| with radiators, 40 min | 31.5 % | 2.5 % | 0.0 % | 5.9 | 7.0 | 7.0 |
| alone, started 2 to 8 min before 15 min | 16.5 % | 0.2 % | 0.0 % | 10.9 | 14.9 | 15.4 |

*To be filled in here before the owner's yes: the final table, the value of R4, the finding on short cycling.*

## The rules

Names: **T** = the circuit's target, never above its highest water (`min(target, maximum)`). **g** = T − 5 K, the assumed return (`X_RETURN_BELOW_K`).
**Told** = hot water with priority, believed (R4), now or in the last 120 s (`HOT_WATER_TAIL_S`). **Position** = the loop's own, `ValveDrive.output`.
**Loop step** = a step of `drive_valve` at which its 30 s are due.

### R1 — In hot water the valve only closes

While told, the loop's move is `min(0, move)` where the mixed water is above the neutral zone (more than 0.5 K over T), else 0. The last error and the
step's time are kept up to date, as today. The condition "X was taken less than 60 minutes ago" goes, and with it `HOT_WATER_AFTER_X_S` and
`ValveDrive.x_at`, which nothing else uses. A circuit that starts while told starts from closed, as ever, and stays at 0 % until told is over.

### R2 — A position for the measured water

1. **The water the position was set for** (`hot_from`, °C) is taken at the first step — a loop step or not — at which all hold: told; the boiler commanded
   to heat; the circuit claims; the loop has run before (`error` is not `None`); the boiler's measured water is known; the setpoint is a finite number.
   It is `max(setpoint, min(flow, setpoint + X_FLOW_RISE_K))`, and never less than T + `X_WATER_ABOVE_K`. The setpoint is the one this step commands.
2. **Worked out again:** at a loop step, told and heating, where the measured water is more than `HOT_WATER_RISE_K` = 5 K above `hot_from` — strictly
   more; **after the first time, any amount above it** (`hot_moved`) — the position becomes `position × (hot_from − g) / (flow − g)`, never wider than it was, 0 to 100 %.
   `hot_from` becomes `flow`, `hot_moved` true. No limit of 20 % a step here, as at X. Water that falls again changes nothing.
3. In the same loop step the loop's own closing move (R1, R5) then follows from the new position.
4. **While X stands** R2 works too: it makes X narrower and leaves its 2 minutes running. R1 and R5 do not: the loop does not move then.
5. It ends — `hot_from` `None`, `hot_moved` false — with R3's start, a close for safety, the claim's end, a new X (then taken again by 1), a hand-back, a restart.
6. The boiler commanded off: nothing is taken, worked out or ended; the valve is held.

### R3 — After it the valve opens more quickly

At the first step with the boiler commanded to heat, no longer told, and `hot_from` set: `x_over_at` = now, `x_setpoint` = the setpoint of this step, `hot_from` = `None`.
Then the first part's quicker reopening holds unchanged: 48 s for 10 minutes where the mixed water is more than 1 K short and the fresh boiler water is at
least that setpoint − 1 K; 5 % a step at most. Where `hot_from` was never taken (no reading), the ordinary loop goes on. Where X still stands, the mark is set all
the same; X's own end sets it again.

### R4 — How long "hot water" is believed, for the valves alone (🔒 W58-Q2)

A pure helper in `core/mixing.py`, its state one value in control:

- `HotWaterWatch(since: float | None, seen_at: float | None)` and `follow_hot_water(watch, dhw, now, *, hotter) -> HotWaterWatch`.
- `dhw` true: `since` = its start, kept while the run goes on (a start later than now — the clock set back — starts anew). The run is **believed** while
  `now − since ≤ HOT_WATER_BELIEVED_S` (40 min) **or** `hotter`; believed, `seen_at` = now.
- `hotter`: the boiler's fresh measured water is more than `HOT_WATER_HOTTER_K` = 5 K above the commanded setpoint. Unknown water or setpoint: not hotter.
  It is judged at every step, as tried: a run no longer believed is believed again once the water is that hot.
- `dhw` false: `since` = `None`. `dhw` unknown: `since` stays, and `seen_at` does not move, so an unknown stretch counts as no hot water and does not start the 40 minutes again
  (as `core/stuck_draw.py` has it).
- **Told** = `seen_at` set and `|now − seen_at| ≤ HOT_WATER_TAIL_S`, as `_hot_water_lately` today.
- The longest is still 2 hours from the run's start: `draw_now` then no longer says hot water.

It runs at every control step, control holding the boiler or not, with the value `draw_now` gave this step; so it counts from the signal's start, not from the call of a
circuit. After a restart it counts afresh, and `draw_now`'s 2 hours, read from the history, still end it. **Only the valves use it.** The refusal of a step (`ready`) keeps `_hot_water_lately`.

### R5 — Closing in proportion (🔒 W58-Q1)

At a loop step with the boiler commanded to heat and X not standing: `over` = mixed water − T; `near` = `max(VALVE_DEADBAND_K, min(CLOSE_IN_PROPORTION_K, maximum − T))` with
`CLOSE_IN_PROPORTION_K` = 3 K. Where `over > near` (strictly):

    move = min(the loop's move, position × 5 / (5 + over) − position)        with 5 = X_RETURN_BELOW_K

then the bounds of today, −20 to +5 %. It holds in hot water and without it. It can only close further than the loop, never less.

### One order of precedence

From the top; the first that applies decides, and what it leaves open goes to the next.

| | What holds | The valve | R1–R5 beside it |
|---|---|---|---|
| 1 | Control does not hold the boiler, or lets go | hand-back: 0 %, once | all marks gone |
| 2 | Safety: over the highest + 2 K for 60 s, or the mixed water's reading lost | 0 % at once, again every 60 s | all marks gone |
| 3 | Recognition after a start, or a step that decides nothing | as it is | marks kept |
| 4 | The circuit does not claim (nobody called for the hold; summer) | 0 %, at once | all marks gone |
| 5 | The setpoint goes up at once at this step, the valve ready | X, at once | `hot_from` anew; never in hot water, as `ready` refuses it |
| 6 | The boiler commanded off (VT does not call, the outdoor cut-off) | held | R2's mark kept; nothing worked out; R3 waits for heating |
| 7 | R2: told, the water over 5 K above | the new, narrower position | works beside 8 too |
| 8 | X stands (2 min of heating) | X, or what 7 made of it | no R1, R3, R5 |
| 9 | R1: told | only closes | R5 may close further; the 48 s cannot open |
| 10 | R5: over 3 K too warm | closes to the proportion, 20 % a step at most | |
| 11 | R3, or the 10 minutes after X | opens at 48 s | |
| 12 | Else | the loop as today | |

### In particular

- **A lost reading.** The mixed water: row 2. The boiler's water: `hot_from` is not taken, or stays without being worked out again; R1 and R5 go on; no quicker reopening until it reads again.
  Control itself stops writing without the boiler's water, as today. **A frozen one** (still fresh): R2 cannot see the hot water; R1, R5 and the safety are left (closed 24.8 → 10 %, with R5 7.5 %).
- **A restart, a reload, a changed setting.** Nothing new is stored. The hand-back closes the valve; it starts from closed, and stays closed while told. After an unclean restart the loop goes
  on from the position last written, as today; `hot_from` is taken at the second step.
- **A write that fails.** `unwritten_valve` goes on with the drive before: its position, `hot_from` and `hot_moved`, so R2 is worked out again at the next loop step. Marks that ended at this
  step stay ended (`hot_from` `None` where the new drive has none; `x_over_at`, `x_setpoint` from the new drive). Beside X the new, narrower position is kept and tried at every step, as X is.
- **The clock set back**: `follow_hot_water` starts anew; the 10 minutes of R3 end (`_running`). **An hour forward**: a loop step counts 60 s at most, as today.
- **A circuit whose claim ends in hot water** closes at once; called again, it starts from closed.
- **Two mixed circuits**: one watch for the house, `hot_from` per circuit.
- **"Hot water has priority" off**: told is never true; R1 to R4 do nothing. R5 still holds. **"The boiler heats no hot water"**: the same.

## 🔒 For the owner

**W58-Q1. May the valve close faster whenever the floor's water is more than 3 K too warm, in ordinary running too?** This is new: until now you heard only of a limit for a cold boiler.
Today the valve closes slowly at first, and hot water that comes suddenly often gets past the highest temperature; the safety then shuts the floor for minutes.
- **a)** No: only the rules for hot water. **b)** Yes, from 3 K above the target (or at the circuit's highest temperature, if nearer), 20 % a step at most.
- **Recommendation: b.** The boiler lit 15 to 60 min late: 15.2 → 0.5 % of houses closed for safety. The price: a floor alone with a boiler that keeps going on and off is a little cooler (slowest tenth 34.6 → 36.7 min
  too cool in 3 hours, up to 2 % less heat), and in 3 of 12,800 runs a small boiler (3 to 10 litres) began to go on and off much oftener, the worst 34 starts instead of 1.
- **Shall the valve close in proportion in ordinary running?**

**W58-Q2. How long shall the valve believe "hot water is being made"?** A signal can stick, or call every burn hot water. While it is believed the valve cannot open, and a floor that starts then stays cold.
But a real tank can charge for 2 hours, and opening in the middle of it brings the hot water onto the floor.
- **a)** 2 hours, as the rest of the plugin. **b)** 40 or 60 minutes, then never mind. **c)** 40 minutes, and longer only while the boiler's water is hot (more than 5 K above what heating asks for), 2 hours at most.
- **Recommendation: c** (until the last trial says otherwise). With a stuck signal and radiators on, the floor is too cool for 41 min instead of 121, in 3 hours. A real long charge stays covered, as its water is hot. For a floor alone
  it helps less than b (85 min against 60), as the boiler's water then rises by itself.
- **Shall it be 40 minutes, longer while the boiler's water is hot?**

**W58-Q3. Shall the option "Hot water has priority" say plainly when to turn it off?** It is on by default. Where a tank is charged **beside** the heating, the floor does get heat meanwhile, and the new rule would hold its
valve back for nothing: 67 min too cool instead of 19, in the usual house.
- **a)** Say so in the option's description (texts below). **b)** Leave the text.
- **Recommendation: a.** The plugin cannot find it out by itself: that boilers show "heating active" truly during such a charge is not known.
- **Shall the description say it?**

## The texts

The description of "Hot water has priority" stands twice in each file, for the setup and the options (`translations/en.json` and `pl.json`, l. 119 and 700):

- EN: "On (default): while hot water heats, the rooms get none (a combi, a tank on a three-way valve); a mixing valve run by position may then close but not open. Turn it off where the tank is charged beside the heating, or that
  floor stays too cool. A wrong answer makes “gives no heat” wrong."
- PL: "Włączone (domyślnie): gdy grzeje się ciepła woda, pokoje nie dostają ciepła — kocioł dwufunkcyjny albo zasobnik na zaworze trójdrogowym. Zawór mieszający sterowany położeniem może się wtedy przymykać, ale nie otwierać. Wyłącz, jeśli
  zasobnik ładuje się równocześnie z ogrzewaniem — inaczej podłogówka będzie niedogrzana. Zła odpowiedź myli czujnik „nie daje ciepła”."

**Diagnostics:** one new key `rule` in each circuit of Control state's `mixing_circuits` (`MixingDrives.status`; not recorded) and so in the diagnostics file: which rule the loop's last step followed. Values (`ValveRule`, a `StrEnum` in `core/mixing.py`,
kept in `ValveDrive.rule`): `hot_water_position` (R2 worked out at this step), `step` (X stands), `proportion` (R5 closed further than the loop), `hot_water` (R1), `reopening` (the 48 s used), `loop`; the first that is true, in this order. `None` where
closed, held, handed back, or on a controller's target. No new entity, no journal entry, nothing on the page.

## Steps

- **W58.1 — R1 to R3 in `core/mixing.py`** (control path). `drive_valve` and `_loop_move` get `setpoint: float | None = None`; `ValveDrive` gets `hot_from`, `hot_moved`, `rule` and loses `x_at`; `HOT_WATER_AFTER_X_S` goes, `HOT_WATER_RISE_K` comes; `unwritten_valve` as above; the docstrings.
- **W58.2 — R4**: `HotWaterWatch`, `follow_hot_water`, `hot_water_told`, `HOT_WATER_BELIEVED_S`, `HOT_WATER_HOTTER_K` in `core/mixing.py`.
- **W58.3 — R5** in `_loop_move`, with `maximum − T` handed in; `CLOSE_IN_PROPORTION_K`. By itself: left out where the owner says no.
- **W58.4 — the Home Assistant layer.** `_BoilerNow` and `MixingDrives.async_step` get `setpoint` (default `None`), from `decision.command.setpoint` in `_async_follow_mixing`; there the watch is followed with this step's hot water, flow and setpoint, before
  `async_step`, also where control holds nothing (`setpoint` unknown then). `hot_water=takes_heat and hot_water_told(…)`. The status key. The two descriptions in both languages.
- **W58.5 — the tests** below, written from this plan. **W58.6 — J4** (below). **W58.7 — the documents.** Critics after W58.4 and W58.7.

## Tests

Numbers for the core: T = 30, highest 45, setpoint 35, position 60 %, so g = 25. Each test names what is written to the valve; the integration ones also that the boiler's setpoint and heating switch are written exactly as without the rule.

### Core, `tests/core/test_mixing_step.py` and `test_mixing.py`

R1, R2:
- Told with no step before, mixed 24: no write opens, for the whole time and 120 s after; then it opens, by 5 % a step at most.
- Flow 36 as it begins (`hot_from` 36), then 70: 14.7 % written at that loop step (60 × 11 / 45). Then 75: 13.2 %. Then 50: nothing.
- Edges: flow 41.0 writes nothing, 41.1 writes 41.0 % (60 × 11 / 16.1). After the first time 0.1 K more is worked out again (written once it makes 1 %).
- Flow 60 as it begins: `hot_from` 38, so 60 × 13 / 35 = 22.3 % at the next loop step. Setpoint 30 or lower: `hot_from` at least 31.
- The mixed water 32 while told: closes; 30.5: stands; falling back from 34 to 24: opens nothing.
- X, then hot water inside its 2 minutes with the flow at 70: X narrowed, its time running on, no loop move. A new X: `hot_from` anew.
- The boiler commanded off while told, and hot water ending meanwhile: no write; heating again: the 48 s run from then.
- Safety, no claim, hand-back while told: 0 % at once, `hot_from` gone; a new call while told: 0 % until 120 s after.

R3: at the first step no longer told the integral time is 48 s, for 600 s and no longer; not with the flow below the setpoint − 1 K, stale or missing; not where `hot_from` was never taken.

R4: 40 min believed, one step more not; with the water 5.1 K above the setpoint still, 5.0 K not; water unknown: not; unknown signal for 10 min in the run: does not start anew and counts as none; one reading off: anew; the clock back an hour: anew,
never believed for longer than the limit from then; an hour forward: over. A minute of hot water every three minutes for an hour: never opens while it lasts (the known cost).

R5: over by 3.0 K: today's move; 3.1 K steady: 60 → 40 (the bound), → 24.7 → 15.2 %. The highest 31: from 1.1 K over; the highest equal to or below the target: from just over 0.5 K. At 0 %: nothing. Not at X; not with the boiler off. In hot water as well, after R2. Never less closing than today's loop, over random
drives (property test); never any opening while told.

Wrong input, each with what is written: flow NaN, infinite, missing, stale (R2 does nothing, R1 holds); flow in °F or swapped with the mixed water (a cooler one: nothing worked out; a hotter one: never wider); mixed water NaN or missing: 0 %; setpoint `None`, NaN: no `hot_from`, R1 holds; target above the highest: the highest counts;
position stored as −5, 150 or a text: 0, 100, closed; flow equal to or under g: no division by zero, never wider.

A failed write: R2's write failing once goes out at the next loop step from the same `hot_from`; failing at the step hot water ends: the 48 s run all the same; a close failing: as W60.

The simulated bench already in `test_mixing_step.py` (`the_mixed_water_never_stays_above…`): the same with 15 min of hot water at 70 °C, drives of 60 to 240 s: never above the highest + 2 K for 60 s.

**Existing tests.** Hold unchanged: X, its 2 minutes, the claims, the safety, `can_take`, the reopening after X. Change, as their rule goes: `…rules_values_are_the_plan_s`; `…59_minutes_after_x…` and `…61_minutes_after_x…` (one test: the same with and without X before); `…stuck_on_after_x_frees_the_valve_after_the_hour` (now R4's limit);
`…new_step_within_the_ten_minutes…` (its hour); `…with_no_step_before_the_writes_are_today_s_in_hot_water_too` (without hot water and at most 3 K over it stays; the rest goes); `…hot_water_after_the_step_never_opens…` and `…closes_where_the_mixed_water_is_too_warm` (their flow of 60 now also closes by R2); in `test_controller_mixing_step.py`
`…each_new_step_starts_another_hour`.

### Integration, `tests/integration/test_control_mixing_step.py`, `test_mixing_drive.py`

- `test_hot_water_with_no_step_before_leaves_the_loop_as_today` turns round: nothing opens. `test_a_restart_inside_the_two_minutes…` : closed while hot water runs, and opening after it.
- The whole way through the entities: hot water on, the flow sensor at 70: the position written; off: 2 minutes nothing, then opening. The same with the flow sensor in °F; a mixed-water sensor in °F.
- "Hot water has priority" off, or no hot water declared: no R1 to R4. The signal unavailable: the loop as today. The signal stuck: opens after the limit; the refusal of a step (`ready`) still lasts its 2 hours.
- A reload in hot water: 0 %. VT not calling in hot water: no write. Two valves: each by its own water and position. Drive A beside it: its writes byte for byte as before.
- `rule` in Control state for each value; `None` for drive A.
- The texts: `test_translations.py`, `test_settings_texts.py`, `test_e2e_fixtures.py` (`UPDATE_E2E_FIXTURES=1`).

## J4 impact

Read in `devenv/j4/mixing.py` and `sim/custom_components/boiler_sim/`. Only the entity instance has a valve run by position.

- **Repeat MV1 to MV7 there**: each runs the changed loop. MV4 really brings R5 about: the valve is forced open and the mixed water passes the target + 3 K while the loop regulates. Its checks count 0 % only from the alarm on, so they should hold; one is added: before the alarm the plugin's own writes only fall.
- **New: MV9, hot water made while the floor heats** (that instance alone). The floor alone calls; `ready_for_step`'s wait; `boiler_sim.start_dhw` for 10 minutes (as D8 uses it on the gateway instance; it needs no tank). The simulator then stops the heating's circulation and shows the flow at 70 °C after a minute.
  Checked: no write wider than before; one write near position × (`hot_from` − g) / (flow − g), within 3 points, from the readings just before; nothing opens until 2 minutes after; then it opens, 5 % a step at most; the mixed water comes back to its target; no mixing alarm; `rule` reads `hot_water`, then `reopening`. About 60 min, by estimate.
- **What it cannot show**: hot water left in the pipes meeting the valve. In the simulator hot water does not warm the heating's own water (`plant.py`, l. 512), so no safety close comes with the old code either. The tests and the trials cover that; the same for a stuck signal and for charges over 40 minutes, which would only take long.
  Whether a burner locked out and lit again (`set_fault`) brings water over the target + 3 K there was not checked; no scenario is named for it.
- MV9 is proven in-process first, passing on the plugin and failing on a loop that opens in hot water, on R2 left out and on a valve opened inside the 2 minutes (`tests/integration/test_j4_mixing.py`, with `x_position`'s counterpart held against the plugin's).

## Docs to change, English and Polish

- User guide 4.4 ("one more rule holds for an hour") and 4.8 (the mixing valve's paragraphs): the hour goes; always in hot water; what a tank beside the heating needs; how long the signal is believed; closing in proportion; `rule` in Control state's list (l. 1666).
- Scope §3, drive B's loop and "Its valve as the boiler's water rises at once" (l. 560–583), and the table of the plugin's own values (l. 1952): the new values and their source, the trials.
- Technical document: "A valve as the setpoint goes up at once" and "After X two rules" (l. 676–707); Control state's `mixing_circuits` (l. 655).
- Test environment: MV4's added check, MV9. Literature: the makers' longest charge (fact 14).
- Changelog, `[Unreleased]`, **Changed**: "Mixing valve run by position, hot water", and, with W58-Q1, "Mixing valve run by position, water too warm".

## Risks

Where a real house may be worse off than today, by the trials:

- **Usually a little cooler after hot water:** 1 to 4 minutes, 5 to 8 % less heat in that hour. Part of it is today's overheating.
- **Short draws in a row** (a minute every three, for an hour), the floor alone: 64 min too cool of 2 hours, today 49.
- **A signal that lies**, W58-Q2: with c a floor alone still gets 59 % of its heat in the first 3 hours, today 85 %; every burn told as hot water 85 against 89 %. Never too hot.
- **A tank beside the heating with the option left on** (it is the default): 67 min instead of 19. Only the text guards against it.
- **R5: short cycling in rare small boilers**, and up to 2 % less heat for a floor alone. A mixed-water sensor that jumps up for one reading closes the valve by up to 20 % at once and it opens again by 5 % a step.
- **No help** where the hot-water signal is missing (24.8 % still close; R5 brings some of it down), or where the pump stands still for over 2 minutes after the draw (19.0 → 17.5 %; 22.0 → 13.0 % with R5, other houses).
- **R2 can close too far** where the sensor reads the hot-water side and the heating's own water stays cool. The quicker reopening makes up for it. A valve closed too far on a floor alone leaves the boiler little to heat; the trials counted hardly more burner starts (3.23 → 3.27 a run after 15 min of hot water, 3.18 → 3.26 after 40).
- The safety, the caps and the floor's own limiter stay as they are. The limiter is still needed.

## Out of scope

- Everything marked "no" above. The setpoint falling as the radiators stop. A missing sensor of the boiler's water.
- Finding out by itself that a tank is charged beside the heating; a warning about it could be a later item.
- The first part's step, its conditions and its 2 minutes; the 2 hours of `core/stuck_draw.py` for everything else.
