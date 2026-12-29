# Plan W58 — A calmer mixing valve: hot water, and water that is too warm

Status: where this item stands is on [the board](../plan.md).

Plainly: a floor heats through a mixing valve that the plugin opens and closes. The boiler goes off to heat hot water. The floor's
water cools, so the plugin opens the valve, step by step, though no heat can come. Then the hot water left in the boiler and its pipes
meets a wide-open valve. In about every fourth simulated house the floor's water gets too hot and the safety closes the valve. This
plan keeps the valve from opening then, and closes it sooner whenever the floor's water runs well above its target.

It concerns only a **mixing valve the plugin runs by its position** ("drive B"). A controller that takes a target temperature, a valve
the plugin does not run and a circuit the boiler mixes itself stay as they are.

## Where this comes from

- [`plan-w55-water-rise.md`](plan-w55-water-rise.md), "W58, beside a valve the plugin runs": its first part was released in 0.3.0. Its
  last section, "The rest", is this plan.
- The owner, 2026-12-29: "if the simulations and the literature confirm the approach, start writing the code"; and on R3 "A": with the
  quicker reopening.
- Trials in simulation, 2026-12-28/29 (`research/`, git-ignored): `2026-12-29-w58-plan-simple.md` with its script, **the rules of this plan**;
  `2026-12-28-valve-ceiling.md`, "The literature's form" (R5); `2026-12-28-valve-hot-water.md` (the forms tried before). **No real house was measured.**
- Literature: `research/2026-12-28-valve-literature2-summary.md` with its four reports.

## The rules in short

- **R1** While hot water heats, the valve only closes.
- **R2** And it stands no wider than a limit worked out from the boiler's measured water.
- **R3** Once it may open again, it opens more quickly: from the 22nd minute of a long hot water, and for 10 minutes after any hot water.
- **R4** Hot water is believed for 20 minutes. Then, while the signal lasts, the valve may open, up to 1.5 times that limit. After 2 hours it is free.
- **R5** With or without hot water: from 3 K too warm, the wider the valve stands, the bigger the step it closes.

## What is decided

| | Decided by which trial | What the sources say |
|---|---|---|
| **R1** | today 23 to 34 % of houses close for safety after 5 to 40 minutes of hot water, with the rules 0 | for: Viessmann (sliding priority narrows, never widens), Sorel, TECH, Buderus |
| **R2** | the simplest of six forms, and as safe as the best ([below](#why-this-form-of-the-limit)) | the mixing law is textbook (Shinskey), and GRDF Cegibat 2015 describes a valve that opens only partly for hotter water. **No maker sets a valve by it**, and SBZ 2009 calls the formula hardly adjustable in practice; here it only limits, the loop regulates |
| **R3** | 5 to 8 min less too cool in the hour after, a floor alone; nobody more closed for safety (run with the form before). Quicker only after hot water, not from its 22nd minute: 7 to 11 min more too cool under a signal that lies ([R3](#r3--after-hot-water-the-valve-opens-more-quickly)) | **silent**: no maker does it. The owner decided on "for 10 minutes after hot water"; the part from the 22nd minute goes beyond his words |
| **R4** | belief for a plain hour: 14 to 16 % closed in a charge of 90 minutes; with the limit: 0 | **20 minutes alone would go against every source**: at Honeywell's 20 and Danfoss's 35 minutes, as at the 60 of Siemens, Vaillant and Burnham, the boiler itself goes over to heating and its water cools; ours stays hot. The limit is what makes 20 minutes safe. **Silent on 1.5** |
| **R5** | the boiler lit 15 to 60 min late: 18.0 → 4.0 % closed; out for 20 to 60 min: 21.3 → 7.3; highest equal to the target: 68.3 → 22.3. The whole correction at 10 % a step, not a third of it: 18 against 36 % at highest equal to the target. The power 0.6 or the plain ratio: the same but there (22.3 against 18.7) | gradual first (Danfoss); closing faster than opening is sold. **Silent on a step that grows with the position**; repeating a correction before the sensor shows the last is warned of |
| **The power 0.6** | the plain ratio cost 7 to 29 % more missing heat (K × min) than today in draws in a row, the power 0 to 4 % (tried in a form of R2 before this one) | one maker's valve, read off its chart (ESBE VRG130) |
| **The setting's text** names the plumbing, not the floor | – | Buderus, De Dietrich, Vitodens: heating beside the tank only where the plumbing allows it. Against: Siemens RVP201 asks for priority with a floor |

What stays out, and why:

- **The ceiling while the boiler's water is too cold.** Even its best form hardly helps after a long outage, and it cools the floor of a weak boiler. Makers hold back only for boilers that must not condense.
- **Waiting for the hot water instead of the fixed 2 minutes after a step.** Saves 1.7 min, closes for safety oftener where the highest temperature equals the target (19.5 against 8.8 %).
- **R5 only while the boiler's water is 10 K above the target.** On a steep valve it doubles the safety closings.
- **Learning the position; guessing hot water without a signal; a field for the circuit's return; keeping the mixed water's history.** Little gained, or cooler floors.

### Why this form of the limit

Before, the valve remembered the position and the water at which hot water began, and worked the new position out from them. That narrowed the valve twice for the same water, after a restart or a second draw, and held a valve nearly shut that
had just begun to open. Now it **remembers nothing**: the limit is the position of a wide-open valve, worked out anew at each step for the water of that step. Against the form that remembers only the water ("S0" in the script), 160 houses a case (the seed is named; 7171 was not used to choose):

| | S0 | This plan |
|---|---|---|
| Closed for safety, 28 cases side by side (seed 7171) | 0 to 13.8 % | the same in 23; more in 4, by one to four houses of 160; fewer in 1, by two |
| … the most: a tank beside the heating, the option left on | 5.6 % | **8.1 %** (today 27.5) |
| Tank of 90 min, water rising, usual / steep valve with cold return, radiators (6161) | 1.2 / 1.2 % | 1.2 / 1.2 % |
| Signal stuck, the circuit starts, alone: too cool of 180 min, median | 33.9 | 33.9 |
| A draw every 5 min for an hour, alone: too cool of 125 min, median / slowest tenth | 42.7 / 73.3 | **47.1 / 79.4** (today 45.0 / 74.5) |
| … water above its target in 95 % of houses | 15.8 K | **10.1 K** (today 32.2) |

So it costs 4 to 6 minutes in draws in a row, where the water is calmer, and a few safety closings where today has many more. Everywhere else the time too cool is at most 2 minutes longer, and for the tank beside the heating 5 to 7 minutes shorter.

The limit after the 20 minutes holds at **any** water. Tied to "over 5 K above the setpoint", as tried first, it closed 10 % of houses beside radiators in a charge whose water is near their setpoint; without the condition 0.6 %, at no cost elsewhere.
In the 20 minutes the condition stays: without it the slowest tenth of floors beside radiators was 22 min too cool under a stuck signal instead of 3.

## What the plugin does today

Files under `custom_components/vtherm_smart_boiler/`, at `origin/qas` a38b7117.

1. The loop: every 30 s, 2.5 % per K, integral time 240 s, a neutral zone of ±0.5 K, +5 % and −20 % a step at most, written from 1 % on
   (`core/mixing.py`, l. 100–115, `_loop_move` l. 726, `drive_valve` l. 741).
2. A step of the setpoint of 3 K or more takes the valve to **X** (`position_for`, l. 619) for 2 minutes of heating; for 10 minutes after,
   the integral time is 48 s where the water is over 1 K short and the boiler's water has come (`_integral_s`, l. 717; marks `x_over_at`, `x_setpoint`).
3. In hot water, and 2 minutes after, the loop only closes, but only within 60 minutes from X (`HOT_WATER_AFTER_X_S`, l. 138, mark `x_at`).
4. "Hot water" for the valves: "Hot water has priority" **and** `_hot_water_lately`: hot water now or within 120 s (`control.py`, l. 3378 and 4895; `_dhw_seen_at` is set at l. 3274 and 5608). "Now" is `coordinator.draw_now`: the boiler's signal, else the
   flame without heating; unknown counts as none. A run over 2 h is not believed, but `judge_draw` then goes on to the flame (`core/stuck_draw.py`, l. 125–133), and every "off" of a source begins its run anew. **So `stuck_draw` cannot say how long hot water has lasted for a valve; R4 has a mark of its own.**
5. The step of the setpoint is refused beside such a valve in hot water and 2 min after (`MixingDrives.ready`, `mixing_drive.py` l. 324). This stays.
6. The safety: mixed water over the highest + 2 K for 60 s, or its sensor lost, closes the valve at once, again every 60 s.
7. **Without the boiler's measured water the loop does not run at all**: a step without it gives no command (`_boiler_link`, `control.py` l. 4873; `core/controller.py` l. 1042–1061), so the valve stands, but for the safety; after 5 such minutes within 10 control hands back and the valve closes.
8. The commanded setpoint reaches the valve only with a step. It is `None` only on the relay path, where a mixing valve is refused.

## What the trials say

The rules as below, 160 houses a case, seed 7171, not used to choose them. "Closed" = closed for safety. Today → this plan.

| | Closed, % | Too cool in the hour after, min, median / slowest tenth |
|---|---|---|
| A draw of 5 min, alone | 28.7 → 0 | 15.0 / 38.8 → 13.0 / 32.0 |
| 15 min, radiators | 28.1 → 0 | 5.6 / 19.6 → 6.2 / 21.2 |
| 40 min, alone / radiators | 23.8 / 23.8 → 0 / 0 | 15.1 / 38.0 → 12.2 / 36.0; 5.3 / 19.9 → 5.8 / 20.8 |
| A tank for 90 min, water rising from 60 to 80 °C, alone / radiators | 35.6 / 29.4 → 0 / 0 | 16.5 / 39.1 → 13.0 / 32.4; 9.9 / 21.1 → 8.8 / 22.1 |
| The same where the slab holds the water, radiators | 51.2 → 1.9 | 10.2 / 20.3 → 6.1 / 20.6 |
| A charge of 60 to 120 min, water 0 to 5 K above the setpoint, radiators | 14.4 → 0 | 0.3 / 9.8 → 2.5 / 6.2 |
| The circuit starts inside a charge, alone / radiators | 21.2 / 18.8 → 0 / 0 | 14.4 / 38.2 → 12.2 / 33.4; 8.4 / 21.7 → 9.5 / 22.4 |
| The same, steep valve, radiators | 26.2 → 0 | 10.3 / 22.3 → 9.7 / 22.6 |
| Hot water beginning 0 to 2 min after the radiators' call (X) | 2.5 → 0 | 9.2 / 21.2 → 7.5 / 21.5 |
| X, and 0 to 10 min later a tank for 60 to 90 min, the radiators going on / stopping meanwhile | 20.6 / 23.8 → 0 / 0 | 7.5 / 20.9 → 8.1 / 21.8; 15.0 / 37.5 → 12.2 / 33.2 |
| The same, the highest 2.5 K above the target | 63.1 / 55.0 → 3.1 / 1.2 | 11.7 / 23.4 → 8.1 / 22.1; 20.8 / 39.8 → 12.2 / 33.5 |
| Highest equal to the target, 15 min, alone / radiators | 84.4 / 98.1 → 5.6 / 9.4 | 25.7 / 49.0 → 15.2 / 39.1; 14.0 / 28.2 → 6.1 / 23.6 |
| The same, a tank for 90 min, radiators | 92.5 → 13.8 | 15.2 / 32.1 → 9.2 / 24.4 |
| A charge told by the flame alone, the burner out for 3 min every 22, radiators (seed 6161) | 23.1 → 1.2 | 5.7 / 15.8 → 7.6 / 11.1 |

| Where the signal lies, or draws come in a row | Too cool in the whole run, min, median / slowest tenth |
|---|---|
| Stuck on for 2 h while the floor runs, of 180 | 12.3 / 102.8 → 16.8 / 106.9 |
| Stuck on, then the circuit starts, alone / radiators, of 180 | 36.2 / 104.5 → 33.9 / 112.6; 14.1 / 18.1 → 20.1 / 29.2 |
| The circuit starts 0 to 5 min before the signal sticks, alone, of 180 | 34.2 / 108.1 → 41.4 / 116.2 |
| The same, radiators (6161) | 12.0 / 18.4 → 25.0 / 30.0 |
| Every burn told as hot water, alone, of 180 | 36.4 / 107.5 → 37.0 / 112.7 |
| A charge beside the heating, the option left on, for 60 min alone, of 150; the circuit starting before 90 min of it, radiators, of 180 | 20.1 / 56.1 → 16.5 / 54.8; 11.5 / 17.4 → 24.3 / 32.7 |
| 1 to 3 min every 5 min for an hour, alone / radiators, of 125 | 45.0 / 74.5 → 47.1 / 79.4; 31.0 / 53.8 → 33.6 / 64.5 |
| Three draws, 3 to 10 min apart, alone, of 125 | 37.7 / 80.5 → 38.6 / 79.0 |

## The rules

**T** = the circuit's target, never above its highest water. **Loop step** = a step at which the loop's 30 s are due. **Setpoint** = the one this step commands. **Position** = `ValveDrive.output`.
**Hot water** = "Hot water has priority" and `_hot_water_lately`, for at most 2 hours (R4). **Told** = hot water, for at most its first 22 minutes (R4).

`ValveDrive` remembers nothing new for the rules. `x_at` goes, and with it `HOT_WATER_AFTER_X_S`. `position_for`, for X, **stays as released**, without the power: it was not tried there.

**While X stands, nothing of R1, R2, R3 or R5 moves the valve**, as today. They begin with the first loop step after its 2 minutes.

At a loop step, commanded to heat, X not standing, in this order: the loop's move; R1; R5; the bounds −20 to +5 % and 0 to 100 %; last, R2's limit.

### R1 — In hot water the valve only closes

While told, the move is `min(0, move)` where the mixed water is more than 0.5 K over T, else 0. The last error and the step's time are kept up to date. A circuit that starts while told stays at 0 %.
The same after the 22 minutes while hot water lasts and the boiler's water is unknown. Control never gets there (point 7 above); `drive_valve` by itself must not open blindly.

### R2 — The limit

    wide_open(T, flow) = 100 × (6 / (max(flow, T + 1) − T + 5)) ^ 0.6
    position = min(position, wide_open(T, flow))            told, and flow > setpoint + 5 K
    position = min(position, 1.5 × wide_open(T, flow))      hot water, no longer told

with 6 = `X_RETURN_BELOW_K` + `X_WATER_ABOVE_K`, 5 = `X_RETURN_BELOW_K`: the place at which hotter water gives what a wide-open valve gives with water 1 K above the target.

- **It closes at once and whole**, also by more than 20 %: this holds the valve when the water turns hot. It never opens the valve. Over 100 % it is none.
- It is worked out from this step's T and water. So a changed target, a second draw, a restart or a failed write need no rule.
- Water that cools again widens the limit; the valve follows only by the loop's own opening, so not while told.
- The setpoint not a finite number: no limit while told. The flow unknown: none, and R1 holds.

### R3 — After hot water the valve opens more quickly

At every step, a loop step or not, at which hot water lasts, commanded to heat, X not standing and the setpoint a finite number: `x_over_at` = now, `x_setpoint` = the setpoint. So the first part's quicker reopening
(48 s where the mixed water is over 1 K short and the boiler's water at least the setpoint − 1 K; 5 % a step at most) holds after the 22 minutes, and for 10 minutes after the last step with hot water. While told R1 lets nothing open. The setpoint missing: the marks stay as they are.

So in a long hot water the 48 s may hold for up to 108 minutes on end: from the 22nd minute to the second hour, and 10 minutes more. The limit of R2 bounds it. The other way — the ordinary 240 s until hot water is over, the 48 s only then — was tried and left out (seed 7171, too cool of 180 min, median / slowest tenth):

| The signal lies for 2 h | Today | This plan | 48 s only after |
|---|---|---|---|
| The circuit starts 0 to 5 min before, alone / radiators | 34.2 / 108.1; 11.9 / 17.2 | 41.4 / 116.2; 24.7 / 29.4 | 52.3 / 119.8; 32.0 / 39.1 |
| It starts 1 to 15 min into it, alone / radiators | 36.2 / 104.5; 14.1 / 18.1 | 33.9 / 112.6; 20.1 / 29.2 | 45.1 / 114.4; 28.1 / 36.6 |
| It runs all along, alone | 12.3 / 102.8 | 16.8 / 106.9 | 18.6 / 106.0 |

In real charges of 60 to 120 minutes the two are within 2 minutes, and the closings within one house of 160.

### R4 — How long hot water is believed

One mark in `control.py`, `_dhw_run_since`, for the whole house. Where `_dhw_seen_at` is set (l. 3274 and 5608, one helper for both): hot water now, and `_hot_water_lately(now)` not true **before** it is set → `_dhw_run_since = now`.
A gap of up to 120 s is no break, whatever told the hot water: the signal, or the flame after it.

- The valves get `hot_water` = priority, `_hot_water_lately`, and `now − _dhw_run_since ≤ HOT_WATER_MOST_S` = 2 h; and `hot_water_believed` = `now − _dhw_run_since ≤ HOT_WATER_BELIEVED_S + HOT_WATER_TAIL_S` = 20 min + 120 s. Told = both.
- A hot water that never pauses for more than 120 s stays one run: after 2 hours the valve is free, until such a pause.
- `core/stuck_draw.py`, `ready` and everything else stay as they are.
- **A restart or a reload** begins the run anew. The valve then starts from closed; after an unclean restart it holds where it was written, for 22 minutes at most.
- **The clock** an hour forward: a new run at the next hot water. Set back by more than 120 s: a new run too; by less: told for that much longer.

### R5 — Closing in proportion

`over` = mixed water − T. Where `over > min(3, max(0, highest − T) + 0.5)` (strictly; `CLOSE_IN_PROPORTION_K` = 3, `VALVE_DEADBAND_K` = 0.5):

    place = position × (5 / (5 + over)) ^ 0.6
    move  = min(move, max(place − position, −10))                            CLOSE_IN_PROPORTION_STEP_PCT = 10

In hot water and without it. It never closes less than the loop. A function of its own, `_in_proportion(position, over, room)`.

### In particular

- **Closed for safety, no claim, a hand-back**: 0 % as today, all marks gone. Called again in hot water: 0 % while told, then up to the limit.
- **The boiler commanded off**: held; no rule moves anything, no mark is set.
- **A write that fails** (`unwritten_valve`): the drive before goes on, so the limit is worked out again at the next step; X's marks from the new drive, as today, without `x_at`.
- **Two mixed circuits**: one mark for the house, each its own limit. **"Hot water has priority" off, or no hot water declared**: R1 to R4 do nothing. R5 holds.

**One order of precedence**, from the top: hand-back; safety; recognition, or a step that decides nothing; no claim; a new X; the boiler commanded off; X stands; then the loop with R1, R5 and R2's limit last.

## The texts

The description of "Hot water has priority" stands twice in each file (`translations/en.json` and `pl.json`, l. 119 and 700). After 20 minutes the valve may open a little, so the text says "held back". English: 236 characters of 240.

- EN: "On (default): while hot water heats, the rooms get none, and a mixing valve run by position is held back. Turn it off only where the tank has its own pump and the rooms get heat meanwhile. A wrong answer makes “gives no heat” wrong."
- PL: "Włączone (domyślnie): gdy grzeje się ciepła woda, pokoje nie dostają ciepła, a wtyczka wstrzymuje otwieranie zaworu mieszającego sterowanego położeniem. Wyłącz tylko wtedy, gdy zasobnik ma własną pompę i pokoje dalej dostają ciepło. Zła odpowiedź myli czujnik „nie daje ciepła”."

**Diagnostics:** one new key `rule` in each circuit of Control state's `mixing_circuits` (`MixingDrives.status`; not recorded), and so in the diagnostics file. `ValveRule`, a `StrEnum`, worked out at **every step at which the drive is decided**, a loop step or not:
which rule holds the valve there. The first that is true:

| | |
|---|---|
| `step` | X stands |
| `hot_water_limit` | a limit of R2 applies, worked out from this step's water, and the position is no lower than that limit − 1 % (`VALVE_MIN_CHANGE_PCT`): also where the valve stands wider than it between two loop steps |
| `hot_water` | only closing: told, or hot water with the boiler's water unknown |
| `proportion` | the mixed water is so far too warm that R5 applies |
| `reopening` | the 48 s are in force (`_integral_s` gives them), so the water is over 1 K short |
| `loop` | the ordinary loop |

`None` where closed, held, handed back, or on a controller's target. It is a field of `ValveDrive` that does not count when two are compared (`field(default=None, compare=False)`). No new entity, nothing in the journal or on the page.

**The assistants' tools** (`llm.py`):

- Boiler status, `_mixing_now` (l. 780): `"rule": item.get("rule")`. Its description says what the values mean, and: "hot_water or hot_water_limit: the valve is held back because hot water heats; if the rooms get heat meanwhile,
  the setting 'Hot water has priority' should be off".
- The Settings tool tells the option's name and value, never a setting's description. That stays.

## Steps

The coder and the test writer work side by side: names, defaults and values are above and here.

- **W58.1 — `core/mixing.py`** (control path): `wide_open`, `_in_proportion`, `ValveRule`, `ValveDrive.rule`; R1, R2, R3, R5; `x_at` and `HOT_WATER_AFTER_X_S` out, also in `unwritten_valve`. `drive_valve` gets `setpoint: float | None = None` and
  `hot_water_believed: bool = True`, so that calls without them keep their meaning. New: `HOT_WATER_RISE_K` 5, `HOT_WATER_BELIEVED_S` 1200, `HOT_WATER_MOST_S` 7200, `HOT_WATER_WIDER` 1.5, `WATER_SHARE_POWER` 0.6, `CLOSE_IN_PROPORTION_K` 3, `CLOSE_IN_PROPORTION_STEP_PCT` 10.
- **W58.2 — Home Assistant's side**: `_dhw_run_since` and its helper in `control.py`; `_BoilerNow` and `MixingDrives.async_step` get `setpoint` (`decision.command.setpoint`) and `hot_water_believed`; `rule` in `status()` and `llm.py`; the two descriptions in both languages.
- **W58.3 — the tests**, from this plan. **W58.4 — J4. W58.5 — the documents.** Critics after W58.3 and W58.5.

## Tests

Core numbers: T = 30, highest 45, setpoint 35, position 60 %, last error 0, mixed 30, a step every 30 s, unless said otherwise. All worked out by `FORMS=U5 … research/2026-12-29-w58-plan-simple.py numbers`. Each test names what is written to the
valve; the integration ones also that the boiler's setpoint and heating switch are written as without the rule.

### Core: `tests/core/test_mixing_step.py`, `test_mixing.py`

**R1.** Told with no step before, mixed 24: nothing opens. Mixed 32: closes; 30.5: stands; back from 34 to 24: opens nothing. A circuit that starts while told: 0 %.

**R2, told:**
- Flow 36, then 70: 29.9 %; 75: 28.0 %; back to 50 and 70: nothing.
- Edges: flow 40.0: nothing; 40.1: 57.5 %; 41: 55.5; 46.1: 47.0. Flow 60 at the first told step: 34.7 % in that step, nothing after.
- From 25 %, flow 70: nothing.
- Flow 70 and mixed 34: 29.9 %, then R5 from there: 21.0 %.
- T 30 → 45 (highest 50), flow 70: 38.1 %; the flow at T − 5: nothing, no error. T 30 → 25, mixed 25: 28.0 %.
- **Never narrowed twice**, flow 70 each time: a second draw 1, 3, 9.5, 10 or 10.5 minutes after the first: back to 29.9 % at its first loop step, and it stands. An unclean restart at 25.8 %: nothing. A minute of hot water every 5 minutes (else flow 36, mixed 27): 29.9 % in each.
- A step of the setpoint, then hot water inside X's 2 minutes, flow 70: X stands to its end; at the first loop step after it the limit.

**R2, no longer told** (mixed 24 since the draw began, position 60 %):
- Flow 36: 65, 70, … 100 %. Flow 40: opens to 86.6 % and stands. 50: 63.7 %. 60: at once 52.1. 70: 44.8. 80: 39.7.
- From 0 % and from 5 %, flow 70: 5 % a step up to 44.8 %, the same end: **what the valve stood at before does not matter.**
- The water turning hot: open to 75 % at 36, then flow 70: 44.8 % in one step, by over 20 %.
- T 27: 43.1 %; T 45 (highest 50): 57.1 %.
- The flow missing, or not a finite number: nothing opens; mixed 32: closes. The setpoint missing: the limit as with it, no quicker reopening.
- A property test over random drives, one step each: never wider than the same step without the limit, and equal to it where that step ends below the limit.

**R3.** After told: 48 s while hot water lasts, then for 600 s and no longer, 5 % a step. Not with the flow under the setpoint − 1 K. A step without hot water at 599 s: yes; 600 s: no. The setpoint missing in hot water: no quicker reopening begins. The boiler commanded off while hot water lasts: no mark set.

**R5** (mixed steady, last error the same):
- 33.0: today's move. 33.1: 50, 40, 30, 22.5, 16.8, 12.6 %.
- Where it begins: highest 31: 31.5 as today, 31.6 yes; highest 32.4: 32.9 as today, 33.0 yes; highest equal to or below the target: from just over 0.5 K.
- At 0 %: nothing. Not at X; not with the boiler off. Never less closing than today's loop (property test).
- The target falls by 5 K, the reading unchanged: 45.9, 35.9, 25.9, 17.1 % after 2 minutes; the reading then below T: nothing closes further.
- A slow valve (240 s), a reading 30 s behind, the mixed water leaping by 6 K: it opens again; how low it went is named in the test.

**Wrong input**, each with what is written: the flow in °F or swapped with a hotter reading: only narrower; with a cooler one: no limit, R1 holds. The mixed water NaN or missing: 0 %. The target above the highest: the highest counts.

**A failed write**: the limit's failing once: the same position at the next step. Failing as told ends: the 48 s run all the same. A close: as W60. **X's end after a limit that never went out**: from the position last written.

**The setpoint missing while told**, flow 70, once `None` and once NaN: 60 % stands; mixed 32 then closes, to 55.8 %. `rule`: `hot_water`.

`rule`: each value, at a loop step and between two; which wins where two are true; two drives alike but for `rule` are equal. **It is steady**: the valve at the limit for 70 °C, the flow moving between 69.5 and 70.5 from step to step between two loop steps: `hot_water_limit` at every one, told and after.
The position 1.1 % below the limit: not `hot_water_limit`.

### Existing tests

Run with the plan's rules in place of `drive_valve` (`research/w58_plan_prototype.py`, with the mark in `control.py`): 424 core tests (`test_stuck_draw.py` among them, none of which changes) and 411 integration tests. These fail, 31 and 6 cases; all others hold.

| Test | Why it changes |
|---|---|
| `…rules_values_are_the_plan_s` (holds in the prototype) | the constants |
| `…hot_water_beginning_59_minutes…`, `…61_minutes…`, `…stuck_on_after_x_frees_the_valve_after_the_hour` | the hour goes: one test, the same with and without X before |
| `…with_no_step_before_the_writes_are_today_s_in_hot_water_too` | its cases with hot water go |
| `…a_step_of_3_k_takes_x_and_one_of_2_9_k…`, `…closing_ends_x_at_once_and_the_valve_opens_again_as_today`, `…a_close_whose_write_fails_ends_x…`, `…clock_set_back_inside_them…`, `…clock_set_back_after_them…` | they show that X's rules are over by opening in hot water; without hot water in both drives they hold |
| `…the_loop_goes_on_from_x_without_a_leap[too_warm]` | R5 closes further |
| `…the_bench_tells_a_step_without_x_apart` | with R5 that leap no longer closes for safety without X either: it needs a leap that does, or compares the peaks |
| `test_controller_mixing_step.py`: `…each_new_step_starts_another_hour` | the hour goes |
| `test_control_mixing_step.py`: `…hot_water_with_no_step_before_leaves_the_loop_as_today` | turns round: nothing opens |
| the same file: `…a_close_that_fails_inside_x…`, `…an_x_that_never_goes_out_is_dropped…`, `…a_restart_inside_the_two_minutes…` | they open in hot water: without it, or closed while it runs |

### Integration: `test_control_mixing_step.py`, `test_mixing_drive.py`, `test_control_mixing.py`

- The whole way through the entities: hot water on, the flow at 70, the valve wider than the limit: the limit written; off: 2 minutes nothing, then opening. The same with the flow, and the mixed water, in °F.
- **The belief by the clock**: at 20 min and at 22 min: nothing opens; at the next loop step: it opens, no wider than 1.5 times the limit; `ready` still refuses a step. At 2 h: free.
- **A signal that chatters**: on for 4 minutes, off for 100 s, over and over: one run, opening at 22 min, free at 2 h. Off for 119 and 120 s: one run; 121 s and a step: a new one.
- **No hot-water signal mapped**: "heating active" stuck off, the burner 4 min on and 100 s off: the same. Two draws by the flame 12 hours apart: the second holds the valve as the first.
- **The signal on for over 2 h with the flame on and "heating active" off**: the run is not begun anew as the plugin turns to the flame.
- The signal unavailable for a minute: nothing changes; for 3 minutes: over, then a new run. A reload in hot water: 0 %, opening from 22 minutes later. The clock an hour forward, a minute and an hour back.
- The boiler's water lost in hot water: no write; back again: the limit.
- "Hot water has priority" off, or no hot water declared: no R1 to R4. VT not calling: no write. Two valves: each by its own target. Drive A: its writes byte for byte as before.
- `rule` in Control state, `None` for drive A, and in the diagnostics. **Boiler status**: `rule` is `hot_water` in hot water, `loop` else, `None` on drive A, and absent from the state without an error.
- The texts: `test_translations.py`, `test_settings_texts.py`, `test_e2e_fixtures.py`.

## J4 impact

Read in `devenv/j4/mixing.py` and `sim/custom_components/boiler_sim/`. Only the entity instance has a valve run by position.

- **Repeat MV1 to MV7 there.** MV4 brings R5 about: the valve is forced open and the mixed water passes the target + 3 K. One check is added: the plugin's own writes only fall, from the first look over the target + 3 K until the alarm. The runner writes 100 to the same entity, so only values other than 100 count.
- **New: MV9, hot water made while the floor heats.** The floor alone calls; then `boiler_sim.start_dhw` for 35 minutes. The simulator stops the heating's circulation and shows the flow at 70 °C after a minute (`plant.py`, l. 512). Checked: no write wider than the limit for that water, within 1 point, and where the valve
  stood wider one write at it; nothing opens for 22 minutes; then it opens, no wider than 1.5 times the limit; 2 minutes after the signal's end 5 % a step at most; the mixed water back at its target; no mixing alarm; `rule` reads `hot_water` or `hot_water_limit`, then `reopening`. About 85 min, by estimate.
- **What it cannot show**: hot water left in the pipes meeting the valve. In the simulator hot water does not warm the heating's own water, so no safety close comes with the old code either. The tests and the trials cover that.
- MV9 and MV4's new check are proven in-process first (`tests/integration/test_j4_mixing.py`), failing on a loop that opens in hot water and on the limit left out. There it also shows whether the simulated floor's valve stands wider than the limit as hot water begins; that was not checked for this plan.

## Docs to change, English and Polish

- User guide 4.4 (l. 878, "one more rule holds for an hour") and 4.8 (l. 1216): the hour goes; always in hot water; what the limit does; closing in proportion; when to turn the option off. `rule` in Control state's list (l. 1668) and in 4.15 (the Boiler status tool).
- Scope §3: drive B's loop and "Its valve as the boiler's water rises at once" (l. 575–583); the plugin's own values (l. 1953).
- Technical document: the assistants' tools (l. 265), `mixing_circuits` (l. 669), "A valve as the setpoint goes up at once" (l. 691–720), "Hot water for control" (l. 806).
- Test environment: MV4's check, MV9. `literature.md`: the sources of the table of decisions.
- Changelog, `[Unreleased]`, **Changed**: "Mixing valve run by position, hot water", "Mixing valve run by position, water too warm".

## Risks, and what is not confirmed

**Not confirmed, or confirmed by the simulation alone:**

- **R2 as a limit**: no maker sets a valve by the formula. The simulation knows the usual houses, a steep valve, a cold return and a slab that holds its water.
- **The factor 1.5**: tried against 1 only; no source names a factor.
- **The power 0.6** is one maker's valve, read off a chart. It also won on other valves in the simulation.
- **R3**: no maker does it. The owner decided on the simulation for the 10 minutes after hot water; the part from the 22nd minute rests on the simulation alone.
- **R5's step that grows with the position**: ours alone. With a sensor 1 to 2 minutes behind, on a steep valve, the floor misses 5 to 7 % more heat than today.
- **Two mixed circuits at once** were not simulated.

**Where a house may be worse off than today, by the trials:**

- **A signal that lies**: the floor cooler, never too hot. Most where radiators run too and the circuit has just started: 25 min too cool of 180 instead of 12; alone 41 instead of 34.
- **The same with a valve that opens late**, radiators running: 1.5 times the limit may be too little for such a valve. In the worst corner (target 40 °C, return 13 to 15 K below it, exponent of the valve's curve 1.6 to 1.8, a weak suction) the floor's water stays 5 to 7 K short for the 98 minutes, today none; among random late valves (exponent 1.4 to 1.8, return 10 to 15 K below) about 2 of 100 are over 2 K short, as today, but the slowest tenth is too cool for 30 min of 180 instead of 5.
- **A tank beside the heating with the option left on**, the circuit just started, radiators: 24 instead of 12. Only the text guards against it.
- **Draws in a row** for an hour: 2 to 3 min more too cool of 125, in the slowest tenth 5 to 11.
- **Less heat after hot water**: 1 to 7 points of the need over the run; part of it is today's overheating.
- **Rare small boilers**: 3 or more extra starts in 3 hours in 26 of 4,000 runs, fewer in 6 (R5).
- **Every burn told as hot water with pauses over 2 minutes** is a new run each time: the valve opens only in the pauses.
- **Not cured**: a missing hot-water signal (26 % still close, today 31); nothing flowing for over 5 minutes after the draw (18, today 24); a tank beside the heating with the option left on (8, today 28); highest equal to the target (6 to 14, today 84 to 98).

The safety, the caps and the floor's own limiter stay as they are. The limiter is still needed.

## Out of scope

- What stays out, above. The setpoint falling as the radiators stop. A missing sensor of the boiler's water.
- Finding out by itself that a tank is heated beside the rooms, or a warning about it.
- The first part's step, its conditions and its 2 minutes; the 2 hours of `core/stuck_draw.py` for everything else.
