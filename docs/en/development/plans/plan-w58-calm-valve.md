# Plan W58 — A calmer mixing valve: hot water, and water that is too warm

Status: where this item stands is on [the board](../plan.md).

Plainly: a floor heats through a mixing valve that the plugin opens and closes. The boiler goes off to heat hot water. The floor's
water cools, so the plugin opens the valve, step by step, though no heat can come. Then the hot water left in the boiler and its pipes
meets a wide-open valve. In about every fourth simulated house the floor's water gets too hot and the safety closes the valve. This
plan keeps the valve from opening then. If the owner says yes, the valve also closes sooner whenever the floor's water runs well above its target.

It concerns only a **mixing valve the plugin runs by its position** ("drive B"). A controller that takes a target temperature, a valve
the plugin does not run and a circuit the boiler mixes itself stay as they are.

## Where this comes from

- [`plan-w55-water-rise.md`](plan-w55-water-rise.md), "W58, beside a valve the plugin runs": its first part is built and released in
  0.3.0. Its last section, "The rest", holds the owner's order of 2026-12-26 for what is left. This plan is that rest.
- The owner put it into 0.3.2, planned first, the code only after a yes.
- Trials in simulation, 2026-12-28 (`research/`, git-ignored): `2026-12-28-valve-hot-water.md`, `2026-12-28-valve-ceiling.md` (with
  `cycling-tune.md` in its folder), `2026-12-28-w58-plan-start-while-told.md`, `2026-12-28-w58-plan-one-gap.md`. Random houses; **no real house was measured**.

## 🔒 For the owner

All figures are from simulated houses. "Too cool" means the floor's water more than 2 °C below what it should be. "Shut" means that the
floor's water got too hot and the safety closed the valve.

**W58-Q1. The floor's water suddenly gets too warm: how fast shall the valve close?** This happens above all when the boiler lights late, with the
radiators waiting too: the valve stands wide open and hot water comes at once. Today the valve closes by a few per cent every half minute, whether it stands wide or
nearly shut. New would be: from 3 °C too warm on, the wider it stands, the bigger the step. It would work all the time, not only around hot water.

- **a)** As today. **b)** Bigger steps, at most a tenth of the way every half minute. **c)** At most a fifth.

| | a) today | b) a tenth | c) a fifth |
|---|---|---|---|
| Floor and radiators, the boiler lights 15 to 60 min late: houses shut | 16 in 100 | 3 in 100 | 1 in 100 |
| Floor alone, an ordinary day: houses shut | 0 | 0 | 0 |
| … too cool in the first hour, the slowest tenth of houses | 30 min | 31 min | 34 min |
| … houses where the floor is half an hour or more longer too cool, in 3 hours | – | 0 of 300 | 3 of 300 |
| … houses where the boiler starts 3 times or more oftener, in 3 hours | – | 2 of 300 | 3 of 300 |

So a floor beside radiators gains, and a floor alone pays a little. With c a small boiler (3 to 10 litres of water) rarely began to go on and off much oftener; the worst started 34 times instead of once.

- **Recommendation: b**, until the trial of it is back (below). It takes most of the gain, and no house got much colder.
- **Which one: a, b or c?**

**W58-Q2. How long shall the valve believe that hot water is being made?** While it believes it, it does not open. The signal can be wrong: a sensor sticks on "yes". A
floor that wants heat just then waits. But a real tank may charge for an hour or longer, and a valve that opens in the middle of it meets the hot water at the end.

- **a)** 2 hours, as the rest of the plugin. **b)** 1 hour. **c)** 40 minutes.

| | today | a) 2 hours | b) 1 hour | c) 40 min |
|---|---|---|---|---|
| The signal sticks, a floor alone starts: too cool in 3 hours | 40 min | 130 min | 78 min | 60 min |
| The same, floor and radiators | 14 min | 121 min | 61 min | 40 min |
| A tank charges for 1 hour, floor alone: houses shut | 24 in 100 | 0 | 0 | 19 in 100 |
| The same, floor and radiators | 31 in 100 | 0 | 0 | 18 in 100 |
| A tank charges for 1.5 hours, floor alone: houses shut | 17 in 100 | 0 | 12 in 100 | 12 in 100 |
| The same, floor and radiators | 18 in 100 | 0 | 9 in 100 | 9 in 100 |

**Where the signal lies, every option leaves the floor cooler than today**, never too hot. How often it lies is not known.

- **Recommendation: b.** It covers a charge of an hour whole, is no worse than today in a longer one, and halves the wait of a stuck signal. One maker's controller comes with the same hour.
- **Which one: a, b or c?**

**W58-Q3. Shall the setting "Hot water has priority" say when to turn it off?** It is on by default. In some houses the tank is charged **beside** the heating, and the floor gets heat all the time. There the new
rule would hold the valve back for nothing, unless the setting is off.

| A tank charged for an hour beside the heating, the setting left on | today | with the new rule |
|---|---|---|
| Floor alone: too cool, of 2.5 hours | 19 min | 67 to 70 min |
| Floor and radiators: the usual house | 0 min | 1 min |
| … the slowest tenth of houses | 6 min | 58 min |

- **a)** Say so in the setting's description (the text is below). **b)** Leave the text.
- **Recommendation: a.** The plugin cannot find it out by itself.
- **Shall the description say it?**

## What goes in and what stays out

| | In this plan? | Why |
|---|---|---|
| **Hot water: the valve only closes, always** (R1) | yes | today only for an hour after a step of the setpoint |
| **Hot water: a position for the measured water** (R2) | yes | 23.2 to 24.8 % closed for safety today, 0.2 % with R1 to R3 |
| **After hot water: open again more quickly** (R3) | yes | without it 22 min too cool in the hour after, with it 14 |
| **How long the valve believes "hot water"** (R4) | yes, 🔒 W58-Q2 | R1 makes a false signal cost more than today |
| **Closing in proportion** (R5) | yes, 🔒 W58-Q1 | in place of the ceiling; helps wherever the water is too warm |
| The ceiling while the boiler's water is too cold | **no** | even its best form hardly helps where the burner is out for over 20 min (17.0 → 13.2 % closed, R5 1.5 %), and it cools the floor: a boiler too weak for its setpoint 26 → 31 min too cool in the first hour, a boiler on its own lower curve 19 → 25; R5 leaves both as they are |
| Waiting for the hot water in place of the fixed 2 minutes after a step | **no** | saves 1.7 min in ordinary houses, but closes for safety oftener where the highest water equals the target (19.5 against 8.8 %; W55's plan, "First part") |
| A field for the circuit's return sensor | **no** | the boiler's return did worse than none; the circuit's own return makes only the slowest houses 2 to 3 min quicker. Not worth a setting now |
| Keeping the mixed water and the valve's position | **no** | nothing would read them: "nothing is kept that nothing uses". Home Assistant keeps the user's own sensors |
| Learning the valve's position | **no** | about 2 min gained (1.5 against 3.5, median); the plain formula is as safe |
| Guessing hot water from the boiler's water where no signal tells it | **no** | closings fall from 26 to 1.5 %, but the floor is 5 to 8 min longer too cool, also where the water is hot for another reason |
| Believing hot water for longer while the boiler's water is hot | **no** | tried (40 min, longer while over 5 K above the setpoint): it needs a second rule and constant, yet a one-hour charge with radiators closes 3.0 % where the plain hour closes none, as the charge's water may lie near the setpoint; and a stuck signal costs a floor alone more (85 min too cool against 78), as the boiler's water rises by itself with the valve shut |
| Opening in hot water up to the measured water's own place | **no** | tried for this plan: beside radiators hardly better than R1 (110 min too cool against 122) |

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
5. **Read from the flame, hot water is only ever "yes" or "unknown", never "no"** (`judge_draw`, l. 111–134). So the end of a run cannot be seen in its answer. The 2 hours
   use the run's start from the history (`run_start`, l. 68), where the flame off or heating on ends it.
6. The step of the setpoint is refused beside such a valve in hot water and for 2 min after (`MixingDrives.ready`, `mixing_drive.py`
   l. 324). This stays, with the 2 hours of point 4.
7. The safety: mixed water over the highest + 2 K for 60 s, or its sensor lost, closes the valve at once, again every 60 s
   (`follow_safety`, l. 266; `_closed`, l. 596).
8. The commanded setpoint reaches the valve only with a step. It has to be handed over each time. It is always there: `None` only on
   the relay path (`core/controller.py`, l. 570), where a mixing valve is refused (`control_config.py`, `MIXING_ON_RELAY`).

## Facts

### From the trials

9. **R1 to R3 together ("rule D")**, 400 houses a case, and **with R5 too** (at most 20 % a step; seed 4101, `dp-4101.md`):

| Hot water made | Closed: today | R1–R3 | with R5 | Too cool in the hour after, median: today | R1–R3 | with R5 |
|---|---|---|---|---|---|---|
| alone, 1 min | 4.8 % | 0.2 % | 0.0 % | 8.7 min | 11.9 | 11.9 |
| alone, 5 min | 23.2 % | 0.2 % | 0.0 % | 11.2 | 12.5 | 12.6 |
| alone, 15 min | 24.8 % | 0.2 % | 0.0 % | 11.5 | 12.9 | 13.0 |
| alone, 40 min | 19.5 % | 0.2 % | 0.0 % | 10.9 | 13.4 | 13.7 |
| alone, started 2 to 8 min before 15 min | 16.5 % | 0.2 % | 0.0 % | 10.9 | 14.9 | 15.4 |
| with radiators, 1 min | 1.8 % | 1.8 % | 0.2 % | 1.0 | 0.3 | 0.4 |
| with radiators, 5 min | 7.2 % | 1.8 % | 0.2 % | 0.1 | 4.1 | 4.1 |
| with radiators, 15 min | 34.0 % | 2.0 % | 0.2 % | 5.3 | 5.6 | 5.6 |
| with radiators, 40 min | 31.5 % | 2.5 % | 0.0 % | 5.9 | 7.0 | 7.0 |

   After 5 minutes or more the mixed water goes no more than about 5 K above its target in 95 % of houses, today 23 to 36 K.
10. **R5 beside R1 to R3 costs more in some cases** (median): where nothing flows for 5 to 30 min after the draw, 3.4 min longer too cool in the hour after; where the highest equals the target 1.8, but
    20.5 → 0.0 % closed (200 houses); a tank charged beside the heating with the option left on, alone: 66.8 → 70.3 min too cool, heat 81 → 77 % of the need (today 19.0 min, 95 %).
11. **R5 alone** (400 houses, 3 hours, 20 % a step). With radiators: the boiler lit 1 to 15 min late 5.0 → 0.2 % closed, 15 to 60 min late 15.2 → 0.5 %, the burner out for 1 to 20 min
    6.5 → 0.5 %, 20 to 60 min 17.0 → 1.5 %. A floor alone hardly ever closes for safety there: 0.0 % at a late start, 0.8 % after an outage. In ordinary running 0 to 0.8 %.
12. **What R5 costs falls on the floor alone.** In the first hour the slowest tenth is too cool for 36.7 min instead of 34.6; in 3 hours 13 % of houses are more than 5 min longer too cool, and there is up to 2 %
    less heat. In 3 of 300 houses in ordinary running the boiler started 3 times or more oftener, and in 3 the floor was 30 min or more longer too cool; the worst run of all trials went from 1 to 34 starts and from 4 to 127 min.
    With at most 10 % a step none was 30 min longer too cool, 2 of 300 had the extra starts, and 2.7 % closed after a late lighting instead of 0.7 % (today 16.3 %; `cycling-tune.md`, 300 houses).
13. **A circuit that starts while the signal already lies** was in neither main trial (`…start-while-told.md`, 120 houses, 3 hours). With R1 and 2 hours of belief the circuit gets 35 % of its heat alone and 43 % with
    radiators, today 85 and 97 %; with 60 minutes 63 and 74 %. Every burn told as hot water, with radiators: 46 %, with 60 minutes 85 %, today 100 %.
14. **How long the belief lasts** (R1 to R3 with R5): a one-hour charge closes for safety in no house with 60 minutes, in 19.2 % (alone) and 17.5 % (radiators) with 40; today 24.0 and 31.2 % (400 houses, `dp-limit-4101.md`). In a
    90-minute charge the valve opens in the middle with 60 minutes, and 12.5 and 9.4 % close; today 16.9 and 18.1 % (160 houses, `…one-gap.md`).
15. The 5 K of R2 asked **each time** instead of only the first is as good or a little better in eight cases, and saves one mark (same note). `hot_from` taken as the setpoint alone would save a term, but costs up to 5 min in short draws in a row (`tuning-sixth.md`).
16. The valve's pace of reopening is the one constant that matters much. The 2 minutes after hot water could be 30 s to 3 min with nearly the same result.

### From the literature

17. **The mixer in hot water:** with hot-water priority Viessmann 200-H, Buderus, Kromschröder, Siemens RVP and RVS, TECH and Danfoss close or
    restrict the mixer; without priority it goes on regulating. A German trade source (SBZ) names the heat left over after a charge as a
    hazard for a floor. The pumps' run-on is 15 s to 10 min. **Not found:** how the mixer opens again after it, or any
    source for the ceiling (`research/2026-12-26-valve-situations-3-fall-dhw.md`).
18. **How long a tank is charged at most** — a setting of the makers, read in their documents under `research/literature/` (pages of the PDF):

| Maker | Where | Range | As delivered |
|---|---|---|---|
| Wolf CGB-2 | `Wolf_CGB-2-14_20_24_Betriebsanleitung_Fachkraft_3063421.pdf`, p. 40 and 46, HG20 | 30 to 180 min (300 in one version), or off | 120 min |
| Wolf MM | `i28-valve/wolf/wolf-mm-anleitung-2009.pdf`, p. 30 and 34, MI09 | 0 to 5 h | 2 h |
| Siemens RVP540/550 | `Siemens_sid_fRBOsNBs_OpenTherm.pdf` (G2488), p. 21, line 780 "Limitation of the d.h.w. charging time" | off, 5 to 250 min | 150 min |
| Siemens RVL472 | `Siemens_RVD_RVL_basic_documentation_c0DsX6J7.pdf` (G2526), p. 9, line 129 "Maximum d.h.w. charging time" | off, 5 to 250 min | **60 min** |
| Vaillant VRC 700/4 | `i28-valve/vaillant/vrc700-4-installation.pdf`, §8.8.11, p. 16 | settable, or no limit | — |

    So a real charge can last longer than an hour. `core/stuck_draw.py` reckons 30 min for a whole 200-litre tank at 20 kW; at 10 kW that is an hour.
19. R2 and R5 are one law, that of a three-way mixing valve: the share of boiler water is (mixed − return) / (boiler − return). R2 applies it to the
    boiler's measured water, R5 to the mixed water. The return 5 K below the target is the first part's assumption.

### Assumed

20. Everything the simulation assumes: the houses, the sensors' delays, the valves' curves, how long the boiler rests after hot water (1 to 20 min).
    How often real signals lie, and how many boilers leave hot water standing in their pipes, is not known.
21. **Not simulated:** two mixed circuits at once (each valve runs its own loop from its own readings; only the hot-water signal is shared); heating commanded off during hot water (the rules hold the valve still, as today);
    a target that falls by several K at once; short draws 5 to 10 min apart.

## Trials still to come

**This place is for their results; the rules below hold whichever way they fall.** To be filled in before the owner's yes.

| Trial | In the rules now | If it says otherwise |
|---|---|---|
| R5 at most 10 % a step, everywhere it was tried at 20 %, and beside R1 to R3 | 10 % (one constant) | 20 %, or R5 left out |
| A target that falls by several K at once (the page's curve, a fixed target, a warmer day) | R5 acts on it as on any water too warm | R5 rests for some minutes after the target fell, or the risk is told |
| Hot water made again 3 to 10 min after the last | R2 may narrow the valve a second time before it has reopened (60 → 13 → 7 → 5 %, worked out by the plan's critic) | R2 never narrower than the plain place for the measured water, `position_for(100, …)`, or not again within the 10 minutes of R3 |
| A long charge whose water is near the setpoint | after 60 minutes the ordinary loop, with R3's quicker pace | R3 only where the signal itself ended |

*Results:*

## The rules

Names: **T** = the circuit's target, never above its highest water (`min(target, maximum)`). **g** = T − 5 K, the assumed return (`X_RETURN_BELOW_K`).
**Told** = hot water with priority, believed (R4), now or in the last 120 s (`HOT_WATER_TAIL_S`). **Position** = the loop's own, `ValveDrive.output`.
**Loop step** = a step of `drive_valve` at which its 30 s are due.

### R1 — In hot water the valve only closes

While told, the loop's move is `min(0, move)` where the mixed water is above the neutral zone (more than 0.5 K over T), else 0. The last error and the
step's time are kept up to date, as today. The condition "X was taken less than 60 minutes ago" goes, and with it `HOT_WATER_AFTER_X_S` and
`ValveDrive.x_at`, which nothing else uses. A circuit that starts while told starts from closed, as ever, and stays at 0 % until told is over.

### R2 — A position for the measured water

One number is remembered: **the water the position was set for** (`ValveDrive.hot_from`, °C).

1. It is taken at the first step — a loop step or not — at which all hold: told; the boiler commanded to heat; the circuit claims; the loop has run before (`error` is not
   `None`); the boiler's measured water is known; the setpoint is a finite number. It is `max(setpoint, min(flow, setpoint + X_FLOW_RISE_K))`; the setpoint is the one this step commands.
2. **Worked out again:** at a loop step, told and heating, where the measured water is more than `HOT_WATER_RISE_K` = 5 K above `hot_from` (strictly more, each time), the position becomes
   `position_for(position, target=T, flow=hot_from, step=WaterStep(hot_from, flow))`, and `hot_from` becomes `flow`. That function counts neither water as less than T + 1 K at this step's T, and never gives a wider position;
   so a target that rose meanwhile brings no division by zero and no negative position. No limit per step here, as at X. Water that falls again changes nothing.
3. In the same loop step the loop's own closing move (R1, R5) then follows from the new position.
4. **While X stands** R2 works too: it makes X narrower and leaves its 2 minutes running. R1 and R5 do not: the loop does not move then.
5. It ends (`hot_from` = `None`) with R3's start, a close for safety, the claim's end, a new X (then taken again by 1), a hand-back, a restart.
6. The boiler commanded off: nothing is taken, worked out or ended; the valve is held.

### R3 — After it the valve opens more quickly

At the first step with the boiler commanded to heat, no longer told, and `hot_from` set: `x_over_at` = now, `x_setpoint` = the setpoint of this step, `hot_from` = `None`.
Then the first part's quicker reopening holds unchanged: 48 s for 10 minutes where the mixed water is more than 1 K short and the fresh boiler water is at
least that setpoint − 1 K; 5 % a step at most. Where `hot_from` was never taken (no reading), the ordinary loop goes on. Where X still stands, the mark is set all
the same; X's own end sets it again.

It holds too where told ends because the belief ran out (R4): one rule, and the one tried. There a floor kept cold by a false signal is what matters. In a real charge longer than that the valve opens while no heat
comes, but until now it did so from the first minute (fact 14).

### R4 — How long "hot water" is believed, for the valves alone (🔒 W58-Q2)

One plain limit: a run of hot water is believed for `HOT_WATER_BELIEVED_S` = 60 min from its start.

- `core/stuck_draw.py`: `DrawSeen` gets `since: float | None`, the start of the run that `dhw` was told from, by `run_start`: the signal's (`signal_on`) where the signal told it, the flame's (`burn_without_heating`) where the flame did; `None` where `dhw` is not true or
  there is no history. `judge_draw` works these starts out already for the 2 hours; its other answers do not change. `coordinator.draw_seen_now(snapshot)` gives the whole of it; `draw_now` stays its `dhw`.
- `control.py`: where `_dhw_seen_at` is set (l. 3274 and 5608), a second mark `_dhw_believed_at` = now where `since` is `None` (it begins now) or `now − since ≤ HOT_WATER_BELIEVED_S`. The valves' `hot_water` is
  "Hot water has priority" and `|now − _dhw_believed_at| ≤ HOT_WATER_TAIL_S`.
- So the run ends where the 2 hours' does: the signal read off; or the flame off or heating on. A stretch unknown is no break, and counts as no hot water while it lasts. A restart keeps the start where the recorder kept the history. It counts from
  the signal's start, not from the call of a circuit.
- **Only the valves use it.** The refusal of a step (`ready`) keeps `_hot_water_lately`, and everything else its 2 hours.

### R5 — Closing in proportion (🔒 W58-Q1)

At a loop step with the boiler commanded to heat and X not standing: `over` = mixed water − T; `near` = `max(VALVE_DEADBAND_K, min(CLOSE_IN_PROPORTION_K, maximum − T))` with
`CLOSE_IN_PROPORTION_K` = 3 K. Where `over > near` (strictly):

    place = position × 5 / (5 + over)                                  with 5 = X_RETURN_BELOW_K
    move  = min(the loop's move, max(place − position, −CLOSE_IN_PROPORTION_STEP_PCT))      = 10 %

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
| 6 | The boiler commanded off (VT does not call, the outdoor cut-off) | held | `hot_from` kept; nothing worked out; R3 waits for heating |
| 7 | R2: told, the water over 5 K above | the new, narrower position | works beside 8 too |
| 8 | X stands (2 min of heating) | X, or what 7 made of it | no R1, R3, R5 |
| 9 | R1: told | only closes | R5 may close further; the 48 s cannot open |
| 10 | R5: over 3 K too warm | closes towards the proportion, 10 % a step at most, or by the loop's own move where that is more | |
| 11 | R3, or the 10 minutes after X | opens at 48 s | |
| 12 | Else | the loop as today | |

### In particular

- **A lost reading.** The mixed water: row 2. The boiler's water: `hot_from` is not taken, or stays without being worked out again; R1 and R5 go on; no quicker reopening until it reads again.
  Control itself stops writing without the boiler's water, as today. **A frozen one** (still fresh): R2 cannot see the hot water; R1, R5 and the safety are left (closed 24.8 → 10.0 %, with R5 7.2 %).
- **A restart, a reload, a changed setting.** Nothing new is stored. The hand-back closes the valve; it starts from closed, and stays closed while told. After an unclean restart the loop goes
  on from the position last written, as today; `hot_from` is taken at the second step.
- **A write that fails.** `unwritten_valve` goes on with the drive before: its position and `hot_from`, so R2 is worked out again at the next loop step. Marks that ended at this
  step stay ended (`hot_from` `None` where the new drive has none; `x_over_at`, `x_setpoint` from the new drive). Beside X the new, narrower position is kept and tried at every step, as X is.
- **The clock set back**: samples later than now do not count in `run_start`, as today; the 10 minutes of R3 end (`_running`). **An hour forward**: a loop step counts 60 s at most, as today; the belief ends early.
- **A circuit whose claim ends in hot water** closes at once; called again, it starts from closed.
- **Two mixed circuits**: one belief for the house, `hot_from` per circuit.
- **"Hot water has priority" off**: told is never true; R1 to R4 do nothing. R5 still holds. **"The boiler heats no hot water"**: the same.

## The texts

The description of "Hot water has priority" stands twice in each file, for the setup and the options (`translations/en.json` and `pl.json`, l. 119 and 700). With W58-Q3 (a), 236 characters in English (`FIELD_TEXT_MAX` is 240):

- EN: "On (default): while hot water heats, the rooms get none, and a mixing valve run by position may only close. Turn it off where a tank is charged beside the heating, or its floor stays cool. A wrong answer makes “gives no heat” wrong."
- PL: "Włączone (domyślnie): gdy grzeje się ciepła woda, pokoje nie dostają ciepła, a zawór mieszający sterowany położeniem może się tylko przymykać. Wyłącz, gdy zasobnik ładuje się razem z ogrzewaniem — inaczej podłogówka będzie chłodna. Zła odpowiedź myli czujnik „nie daje ciepła”."

With W58-Q3 (b) the hour alone goes from today's text.

**Diagnostics:** one new key `rule` in each circuit of Control state's `mixing_circuits` (`MixingDrives.status`; not recorded) and so in the diagnostics file: which rule the loop's last step followed. Values (`ValveRule`, a `StrEnum` in `core/mixing.py`,
kept in `ValveDrive.rule`): `hot_water_position` (R2 worked out at this step), `step` (X stands), `proportion` (R5 closed further than the loop), `hot_water` (R1), `reopening` (the 48 s used), `loop`; the first that is true, in this order. `None` where
closed, held, handed back, or on a controller's target. No new entity, no journal entry, nothing on the page.

## Steps

- **W58.1 — R1 to R3 in `core/mixing.py`** (control path). `drive_valve` gets `setpoint: float | None = None`; `ValveDrive` gets `hot_from` and `rule` and loses `x_at`; `HOT_WATER_AFTER_X_S` goes, `HOT_WATER_RISE_K` comes; `unwritten_valve` as above; the docstrings.
- **W58.2 — R4**: `DrawSeen.since` in `core/stuck_draw.py`, `HOT_WATER_BELIEVED_S` in `core/mixing.py`.
- **W58.3 — R5** in `_loop_move`, with `maximum − T` handed in; `CLOSE_IN_PROPORTION_K`, `CLOSE_IN_PROPORTION_STEP_PCT`. By itself: left out where the owner says no.
- **W58.4 — the Home Assistant layer.** `_BoilerNow` and `MixingDrives.async_step` get `setpoint` (default `None`), from `decision.command.setpoint` in `_async_follow_mixing`; `coordinator.draw_seen_now`, `_dhw_believed_at`. The status key. The two descriptions in both languages.
- **W58.5 — the tests** below, written from this plan. **W58.6 — J4** (below). **W58.7 — the documents.** Critics after W58.4 and W58.7.

## Tests

Numbers for the core: T = 30, highest 45, setpoint 35, position 60 %, so g = 25. Each test names what is written to the valve; the integration ones also that the boiler's setpoint and heating switch are written exactly as without the rule.

### Core, `tests/core/test_mixing_step.py`, `test_mixing.py`, `test_stuck_draw.py`

R1, R2:
- Told with no step before, mixed 24: no write opens, for the whole time and 120 s after; then it opens, by 5 % a step at most.
- Flow 36 as it begins (`hot_from` 36), then 70: 14.7 % written at that loop step (60 × 11 / 45). Then 75.0: nothing. 75.1: 13.2 %. Then 50: nothing.
- Edges: flow 41.0 writes nothing, 41.1 writes 41.0 % (60 × 11 / 16.1); then 46.1 nothing, 46.2 writes 31.1 %.
- Flow 60 as it begins: `hot_from` 38, so 60 × 13 / 35 = 22.3 % at the next loop step.
- **T changes while told**: `hot_from` 36, T 30 → 45 (highest 50), flow 70: 60 × 6 / 30 = 12 %, not negative; flow equal to the new g: nothing, no division by zero; T 30 → 25: never wider.
- The mixed water 32 while told: closes; 30.5: stands; falling back from 34 to 24: opens nothing.
- X, then hot water inside its 2 minutes with the flow at 70: X narrowed, its time running on, no loop move. A new X: `hot_from` anew.
- The boiler commanded off while told, and hot water ending meanwhile: no write; heating again: the 48 s run from then.
- Safety, no claim, hand-back while told: 0 % at once, `hot_from` gone; a new call while told: 0 % until 120 s after.
- *(After the trial of draws in a row:)* a minute of hot water every 5 and every 10 minutes, the flow at 70 each time: the position after each draw, held to the value the trial's rule gives.

R3: at the first step no longer told the integral time is 48 s, for 600 s and no longer; not with the flow below the setpoint − 1 K, stale or missing; not where `hot_from` was never taken.

R4, `DrawSeen.since`: the signal's run; **the flame's run with no signal mapped: a draw at 07:00, burns for the rooms, a draw at 19:00 — `since` is 19:00**, not 07:00; the flame off for one sample between two draws: anew; heating on between them: anew; a signal unavailable while hot water ends, then off, then on: anew; unavailable in the middle of a run: the
same start; no history: `None`; samples later than now: not counted. All other answers of `judge_draw` as before.

R5: over by 3.0 K: today's move; 3.1 K steady: 60 → 50 → 40 → 30 → 20 → 12.3 % (the last by the proportion itself; at 20 % a step 60 → 40 → 24.7 → 15.2). The highest 31: from 1.1 K over; the highest equal to or below the target: from just over 0.5 K. At 0 %: nothing. Not at X; not with the boiler off. In hot water as well, after R2. Never less closing than today's loop, over random
drives (property test); never any opening while told. **The target falling by 5 K at once with the mixed water unchanged**: the steps go on closing until the reading follows, each at most 20 %; what is left after 2 and after 5 minutes is named in the test, beside today's; then the reading falls below T and nothing closes further.
**A slow valve** (240 s) and a reading 30 s behind, the mixed water jumping by 6 K: how far the position goes below the plain place's is named in the test, and it opens again.

Wrong input, each with what is written: flow NaN, infinite, missing, stale (R2 does nothing, R1 holds); flow in °F or swapped with the mixed water (a cooler one: nothing worked out; a hotter one: never wider); mixed water NaN or missing: 0 %; setpoint `None`, NaN: no `hot_from`, R1 holds; target above the highest: the highest counts;
position stored as −5, 150 or a text: 0, 100, closed.

A failed write: R2's write failing once goes out at the next loop step from the same `hot_from`; failing at the step hot water ends: the 48 s run all the same; a close failing: as W60.

The simulated bench already in `test_mixing_step.py` (`the_mixed_water_never_stays_above…`): the same with 15 min of hot water at 70 °C, drives of 60 to 240 s: never above the highest + 2 K for 60 s.

**Existing tests.** Hold unchanged: X, its 2 minutes, the claims, the safety, `can_take`, the reopening after X; also `…hot_water_after_the_step_never_opens…`, `…closes_where_the_mixed_water_is_too_warm` (exactly 3 K over) and `…falling_from_too_warm_opens_nothing`, which hand over no setpoint, so that R2 rests. Change, as their rule goes: `…rules_values_are_the_plan_s`;
`…59_minutes_after_x…` and `…61_minutes_after_x…` (one test: the same with and without X before); `…stuck_on_after_x_frees_the_valve_after_the_hour` (the valve's function no longer has a limit; R4's is control's); `…new_step_within_the_ten_minutes…` (its hour); `…with_no_step_before_the_writes_are_today_s_in_hot_water_too` (without hot water and at most
3 K over it stays; the rest goes); in `test_controller_mixing_step.py` `…each_new_step_starts_another_hour`.

### Integration, `tests/integration/test_control_mixing_step.py`, `test_mixing_drive.py`

- `test_hot_water_with_no_step_before_leaves_the_loop_as_today` turns round: nothing opens. `test_a_restart_inside_the_two_minutes…`: closed while hot water runs, and opening after it.
- The whole way through the entities: hot water on, the flow sensor at 70: the position written; off: 2 minutes nothing, then opening. The same with the flow sensor in °F; a mixed-water sensor in °F.
- The belief: the signal on for 60 min: nothing opens; 2 min and a step later: opens, while `ready` still refuses a step until its 2 hours. **No hot-water signal mapped: two draws by the flame 12 hours apart, the second holds the valve as the first.** The signal unavailable as hot water ends, a draw later: held again. A reload 50 min into a run: it opens
  some 12 min later, not an hour.
- "Hot water has priority" off, or no hot water declared: no R1 to R4. The signal unavailable from the start: the loop as today.
- A reload in hot water: 0 %. VT not calling in hot water: no write. Two valves: each by its own water and position. Drive A beside it: its writes byte for byte as before.
- `rule` in Control state for each value; `None` for drive A.
- The texts: `test_translations.py`, `test_settings_texts.py`, `test_e2e_fixtures.py` (`UPDATE_E2E_FIXTURES=1`).

## J4 impact

Read in `devenv/j4/mixing.py` and `sim/custom_components/boiler_sim/`. Only the entity instance has a valve run by position.

- **Repeat MV1 to MV7 there**: each runs the changed loop. MV4 brings R5 about: the valve is forced open and the mixed water passes the target + 3 K while the loop regulates. Its checks count 0 % only from the alarm on, so they should hold. One is added: the plugin's own writes only fall. They are told from the runner's, which writes 100 to the same entity every
  5 s, by their value: only values other than 100 count, from the first look with the mixed water over the target + 3 K until the alarm; before that look the loop may rightly open.
- **New: MV9, hot water made while the floor heats** (that instance alone). The floor alone calls; `ready_for_step`'s wait; `boiler_sim.start_dhw` for 10 minutes (as D8 uses it on the gateway instance; it needs no tank). The simulator then stops the heating's circulation and shows the flow at 70 °C after a minute.
  Checked: no write wider than before; one write near `position_for`'s value, within 3 points, from the readings just before; nothing opens until 2 minutes after; then it opens, 5 % a step at most; the mixed water comes back to its target; no mixing alarm; `rule` reads `hot_water`, then `reopening`. About 60 min, by estimate.
- **What it cannot show**: hot water left in the pipes meeting the valve. In the simulator hot water does not warm the heating's own water (`plant.py`, l. 512), so no safety close comes with the old code either. The tests and the trials cover that; the same for a stuck signal and for charges over an hour, which would only take long.
  Whether a burner locked out and lit again (`set_fault`) brings water over the target + 3 K there was not checked; no scenario is named for it.
- MV9 is proven in-process first, passing on the plugin and failing on a loop that opens in hot water, on R2 left out and on a valve opened inside the 2 minutes (`tests/integration/test_j4_mixing.py`, with `x_position`'s counterpart held against the plugin's); so is MV4's added check.

## Docs to change, English and Polish

- User guide 4.4 ("one more rule holds for an hour") and 4.8 (the mixing valve's paragraphs): the hour goes; always in hot water; what a tank beside the heating needs; how long the signal is believed; closing in proportion; `rule` in Control state's list (l. 1666).
- Scope §3, drive B's loop and "Its valve as the boiler's water rises at once" (l. 560–583), and the table of the plugin's own values (l. 1952): the new values and their source, the trials.
- Technical document: "A valve as the setpoint goes up at once" and "After X two rules" (l. 676–707); Control state's `mixing_circuits` (l. 655); "Hot water for control" (l. 791): the valves' own limit.
- Test environment: MV4's added check, MV9. Literature: the makers' longest charge (fact 18).
- Changelog, `[Unreleased]`, **Changed**: "Mixing valve run by position, hot water", and, with W58-Q1, "Mixing valve run by position, water too warm".

## Risks

Where a real house may be worse off than today, by the trials:

- **Usually a little cooler after hot water:** 0 to 4 minutes, 5 to 8 % less heat in that hour. Part of it is today's overheating.
- **Short draws in a row** (a minute every three, for an hour), the floor alone: 64 min too cool of 2 hours, today 49. Draws 3 to 10 min apart may narrow the valve twice; a trial is ordered.
- **A signal that lies**, W58-Q2: with 60 minutes a floor alone gets 63 % of its heat in the first 3 hours, today 85 %; with radiators 74 against 97 %. Every burn told as hot water: 85 against 89 % alone, 85 against 100 % with radiators. Never too hot.
- **A charge longer than an hour**: 9 to 13 % closed for safety, today 17 to 18 %. Not worse, but not cured.
- **A tank beside the heating with the option left on** (it is the default): 67 to 70 min instead of 19, a floor alone. Only the text guards against it.
- **R5 repeats itself before it sees its effect.** Each 30 s it closes again by a law meant for one move, while a slow drive (240 s for its way) or a slow sensor has not yet shown the first. The valve may then close too far, and only the loop's 240 s bring it back. The gentler 10 % a step is against that.
  R5 does not cure a slow drive either: water leaping by 25 K at once still closes 28 % of houses (today 33 %).
- **A target that falls by several K at once** makes the water "too warm" at once, and R5 closes quickly. It was not simulated; a trial is ordered. The floor then waits for the loop to reopen.
- **R5: short cycling in rare small boilers**, and up to 2 % less heat for a floor alone (fact 12).
- **No help** where the hot-water signal is missing (24.8 % still close; R5 brings some of it down), and little where the pump stands still for over 5 minutes after the draw (19.0 → 15.0 %, with R5).
- **R2 can close too far** where the sensor reads the hot-water side and the heating's own water stays cool. The quicker reopening makes up for it. A valve closed too far on a floor alone leaves the boiler little to heat; the trials counted hardly more burner starts (3.23 → 3.27 a run after 15 min of hot water, 3.18 → 3.26 after 40).
- The safety, the caps and the floor's own limiter stay as they are. The limiter is still needed.

## Out of scope

- Everything marked "no" above. The setpoint falling as the radiators stop. A missing sensor of the boiler's water.
- Finding out by itself that a tank is charged beside the heating; a warning about it could be a later item.
- The first part's step, its conditions and its 2 minutes; the 2 hours of `core/stuck_draw.py` for everything else.
