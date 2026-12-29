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
  quicker reopening. So nothing here waits for an answer.
- Trials in simulation, 2026-12-28/29 (`research/`, git-ignored): `2026-12-28-valve-hot-water.md` (its last section holds),
  `2026-12-28-valve-ceiling.md` (its section "The literature's form"), and this plan's own rules run on the same houses,
  `2026-12-29-w58-plan-final.py`. **No real house was measured.**
- Literature: `research/2026-12-28-valve-literature2-summary.md` with its four reports.

## What is decided

| | Decision | By which trial | By which source |
|---|---|---|---|
| **R1** | In hot water the valve only closes, always; today only for an hour after a step of the setpoint | 23 to 34 % of houses closed for safety today, 0 to 2 % with R1 to R3 | Viessmann (sliding priority narrows, never widens), Sorel, TECH, Buderus |
| **R2** | A new position for hotter water: the ratio of the two waters to the power 0.6, not within 10 minutes after hot water | the plain ratio lost 12 to 29 % more heat in draws in a row, the power none | the mixing law (Shinskey), GRDF Cegibat 2015; the power from one valve's chart (ESBE VRG130) |
| **R3** | After hot water the valve opens again more quickly for 10 minutes | 5 to 8 min less too cool in the hour after, a floor alone; nobody more closed for safety | **the literature is silent**; the owner decided |
| **R4** | Hot water is believed for 20 minutes; then the loop runs, but no wider than 1.5 times the place it had | belief for a plain hour: 14 to 16 % closed in a charge of 90 minutes; with the limit: 0 | 20 min Honeywell, 35 Danfoss, 60 Siemens RVL472, Vaillant; **silent on the 1.5** |
| **R5** | Water over 3 K too warm: closing in proportion, 10 % a step at most, the same power | 15 % closed after a late lighting, 2 with it; 20 % a step goes too deep, a third of the correction closes more at a low highest temperature | gradual first (Danfoss), closing faster than opening is sold; **silent on a step that grows with the position** |
| **Text** | "Hot water has priority": turn it off by the plumbing, not by the floor | the option left on beside a tank heated in parallel: 18 min too cool, today 19 | Buderus, De Dietrich, Vitodens; Siemens RVP201 asks for priority with a floor |

What stays out, and why:

- **The ceiling while the boiler's water is too cold.** Even its best form hardly helps after a long outage (17 → 13 % closed, R5 1 to 2 %), and it cools the floor of a weak boiler. Makers hold back only for
  boilers that must not condense.
- **Waiting for the hot water instead of the fixed 2 minutes after a step.** Saves 1.7 min, closes for safety oftener where the highest temperature equals the target (19.5 against 8.8 %).
- **R5 only while the boiler's water is 10 K above the target.** On a steep valve it doubles the safety closings.
- **A belief that lasts longer while the water is hot; coming back as the water cools; learning the position; guessing hot water without a signal.** More to remember, hardly better, or cooler floors.
- **A field for the circuit's return; keeping the mixed water's history.** Too little gained; nothing would read it.

## What the plugin does today

Files under `custom_components/vtherm_smart_boiler/`, at `origin/qas` a38b7117.

1. The loop: every 30 s, 2.5 % per K, integral time 240 s, a neutral zone of ±0.5 K, +5 % and −20 % a step at most, written from 1 % on
   (`core/mixing.py`, l. 100–115, `_loop_move` l. 726, `drive_valve` l. 741).
2. A step of the setpoint of 3 K or more takes the valve to **X** (`position_for`, l. 619) for 2 minutes of heating; for 10 minutes after,
   the integral time is 48 s where the water is over 1 K short and the boiler's water has come (`_integral_s`, l. 717).
3. In hot water, and 2 minutes after, the loop only closes, but only within 60 minutes from X (`HOT_WATER_AFTER_X_S`, l. 138).
4. "Hot water" for the valves: "Hot water has priority" **and** hot water now or within 120 s (`control.py`, `_async_follow_mixing`
   l. 3378, `_hot_water_lately` l. 4895). "Now" is `coordinator.draw_now` (l. 3237): the boiler's signal, else the flame without heating;
   unknown counts as none; a run over 2 h is not believed (`core/stuck_draw.py`).
5. Read from the flame, hot water is only "yes" or "unknown", never "no" (`judge_draw`, l. 111–134). The run's start comes from the
   history (`run_start`, l. 68).
6. The step of the setpoint is refused beside such a valve in hot water and 2 min after (`MixingDrives.ready`, `mixing_drive.py` l. 324). This stays.
7. The safety: mixed water over the highest + 2 K for 60 s, or its sensor lost, closes the valve at once, again every 60 s.
8. The commanded setpoint reaches the valve only with a step. It is `None` only on the relay path, where a mixing valve is refused.

## What the trials say

The plan's own rules below, written out and run on the hot-water bench: 300 houses down to the row "starts inside it", 160 below; seed 4242,
not used to choose them (`research/2026-12-29-w58-plan-final.md`, 36 cases). They come out as the bench's recommended set does, medians within a minute; only a minute of hot water every three differs, 40 min against 43.

| | Closed for safety, %: today → plan | Too cool in the hour after, min, median / slowest tenth: today → plan |
|---|---|---|
| A draw of 5 min, alone | 26.3 → 0 | 12.3 / 37.8 → 12.2 / 30.3 |
| 15 min, alone | 27.3 → 0 | 13.5 / 38.0 → 12.4 / 30.8 |
| 15 min, radiators | 34.0 → 0 | 5.7 / 19.4 → 5.5 / 14.6 |
| 40 min, alone | 18.0 → 0 | 12.5 / 35.8 → 13.4 / 30.6 |
| 40 min, radiators | 29.3 → 0 | 5.6 / 18.3 → 6.5 / 15.8 |
| A tank for 90 min, alone / radiators | 17.0 / 22.3 → 0 / 0 | 12.9 / 35.7 → 13.8 / 31.8; 6.8 / 18.8 → 8.6 / 17.9 |
| The circuit starts inside a charge of 60 to 90 min, alone / radiators | 17.0 / 20.7 → 0 / 1.7 | 12.8 / 36.6 → 13.6 / 31.4; 7.2 / 20.1 → 8.8 / 20.3 |
| The same, water 0 to 5 K above the setpoint, radiators | 9.4 → 3.1 | 2.1 / 11.5 → 2.0 / 9.4 |
| Highest equal to the target, 15 min, alone / radiators | 83.1 / 95.6 → 0.6 / 1.9 | 24.9 / 46.4 → 14.6 / 38.2; 12.9 / 25.6 → 5.5 / 16.8 |

| Where the signal lies, or draws come in a row | Too cool in the whole run, min, median / slowest tenth: today → plan |
|---|---|
| Stuck on for 2 h while the floor runs, of 180 | 12.2 / 95.1 → 15.5 / 103.5 |
| Stuck on, then the circuit starts, alone / radiators, of 180 | 33.3 / 95.5 → 37.9 / 107.7; 14.5 / 21.7 → 20.6 / 29.0 |
| Every burn told as hot water, alone / radiators, of 180 | 33.5 / 98.9 → 39.3 / 120.9; 14.5 / 21.7 → 26.9 / 40.6 |
| 1 to 3 min every 5 min for an hour, alone / radiators, of 125 | 44.6 / 73.0 → 43.4 / 70.3; 29.0 / 50.6 → 31.9 / 54.5 |
| Three draws, 3 to 10 min apart, alone, of 125 | 36.5 / 68.5 → 41.4 / 77.0 |

R5 by itself (`2026-12-28-valve-ceiling.md`): over eight situations 6.4 → 1.2 % closed, on a steep valve 9.8 → 3.2 %; missing heat 257 against
264 K × min. A falling target is no danger to it: the water is there in 6 minutes instead of 10. With measured small boilers, 3 to 5
more burner starts in 3 hours in about 1 house of 100.

**Assumed:** the houses, sensors, valves and pauses of the simulation. How often signals lie, charges last over an hour or draws come in rows is not known.

## The rules

**T** = the circuit's target, never above its highest water. **g** = T − 5 K, the assumed return (`X_RETURN_BELOW_K`).
**Signal** = "Hot water has priority" and hot water now or within 120 s: today's `hot_water`. **Told** = signal, and believed (R4).
**Position** = `ValveDrive.output`. **Loop step** = a step at which the loop's 30 s are due. **Setpoint** = the one this step commands.

**One formula** for R2 and R4, `place_at(position, target, was, now)`: the place that serves the water `now` as `position` served the water `was`.

    place_at = position × ((max(was, T + 1) − g) / (max(now, T + 1) − g)) ^ 0.6          WATER_SHARE_POWER = 0.6

T is this step's, so a target that moved meanwhile brings no division by zero and no negative number. `position_for`, for X, **stays as released**,
without the power: the power was not tried there.

**What the valve remembers**, new in `ValveDrive`:

- `hot: HotRun | None`: this run of hot water. `HotRun` (frozen) holds `water` (the water the position was set for; `None` once the belief ran
  out), `place` (the position as the run was taken, `None` where that was 0 %) and `place_water` (the water then).
- `hot_over_at`: when hot water was last over, for R2's 10 minutes.
- `rule`, for the diagnostics. `x_at` goes.

### R1 — In hot water the valve only closes

While told, the loop's move is `min(0, move)` where the mixed water is more than 0.5 K over T, else 0. The last error and the step's time are kept
up to date. The hour goes, and with it `HOT_WATER_AFTER_X_S` and `x_at`. A circuit that starts while told stays at 0 %.

### R2 — A position for the measured water

1. **Taken** at the first step, a loop step or not, at which all hold: told; commanded to heat; the circuit claims; `error` is not `None`; the
   boiler's water known; the setpoint a finite number; `hot` is `None`. `water` and `place_water` = `max(setpoint, min(flow, setpoint + X_FLOW_RISE_K))`, `place` as above.
   Where `hot` is there but its `water` is `None` (believed again), only `water` is taken anew.
2. **Worked out again** at a loop step, told and heating, the flow more than `HOT_WATER_RISE_K` = 5 K above `water` (strictly, each time), and **not
   within 10 minutes** (`REOPEN_S`) from `hot_over_at`: the position becomes `min(position, place_at(position, T, water, flow))`, and `water` becomes the flow. No limit a step.
3. The loop's own closing move (R1, R5) follows from there in the same step. Water that cools again changes nothing.
4. While X stands R2 works too, making X narrower; its 2 minutes run on.

### R3 — After hot water the valve opens more quickly

At the first step commanded to heat at which one of these holds: `x_over_at` = now, `x_setpoint` = the setpoint, `hot_over_at` = now.

- `hot.water` is there and told is over while the signal goes on: `hot.water` becomes `None`; the rest of `hot` stays.
- `hot` is there and the signal is over: `hot` becomes `None`. So the 10 minutes start again where the belief had run out before.

Then the first part's quicker reopening holds unchanged: 48 s for 10 minutes, where the mixed water is over 1 K short and the boiler's water is at
least the setpoint − 1 K; 5 % a step at most. Where X stands, its own end sets the mark again.

### R4 — How long hot water is believed, and the limit after

**The belief.** A run is believed for `HOT_WATER_BELIEVED_S` = 20 minutes from its start, and 120 s of tail; so told is over at the first step more than 22 minutes after it.

- `core/stuck_draw.py`: `DrawSeen` gets `since: float | None`, the start of the run `dhw` was told from, by `run_start`: the signal's, or the
  flame's (`burn_without_heating`) where the flame told it. `None` where `dhw` is not true or there is no history. Its other answers do not change.
  `coordinator.draw_seen_now(snapshot)` gives the whole of it; `draw_now` stays its `dhw`.
- `control.py`: beside `_dhw_seen_at` (l. 3274 and 5608, one helper for both) a second mark `_dhw_believed_at` = now where `since` is `None` or `now − since ≤ HOT_WATER_BELIEVED_S`.
  The valves get today's `hot_water` and new `hot_water_believed` = `|now − _dhw_believed_at| ≤ HOT_WATER_TAIL_S`.
- Only the valves use it. `ready` keeps `_hot_water_lately`, everything else its 2 hours. After 2 hours `draw_now` says no: the signal is over for the valves too.

**The limit.** At a loop step, heating, X not standing, the signal on but not told, **after** the loop's move: `position = min(position, limit)`.

- `hot.place` is there: limit = `HOT_WATER_WIDER` (1.5) × `place_at(hot.place, T, hot.place_water, flow)`; the flow unknown: 1.5 × `hot.place`. Cooler water makes it wider, hotter narrower.
- Else (the circuit was shut, or started inside the run): only while the flow is more than 5 K above the setpoint, limit = 1.5 × `place_at(100, T, T + 1, flow)`. The flow or the setpoint unknown: no limit.

**A limit below the position closes the valve, at once and whole**, also by more than 20 %: this is what holds the valve when the water turns hot after the 20
minutes. It never opens the valve. Above 100 % it is none. (The bench: `valve(…)`, `cap_back`, `cap_plain`, `cap_hot`.)

### R5 — Closing in proportion

At a loop step, heating, X not standing. `over` = mixed water − T. Where `over > min(3, max(0, highest − T) + 0.5)` (strictly; `CLOSE_IN_PROPORTION_K` = 3, `VALVE_DEADBAND_K` = 0.5):

    place = position × (5 / (5 + over)) ^ 0.6
    move  = min(the loop's move, max(place − position, −10))                            CLOSE_IN_PROPORTION_STEP_PCT = 10

then today's bounds, −20 to +5 %. In hot water and without it. It never closes less than the loop. The position is the one after R2. **One place in the
code:** a function of its own, `_in_proportion(position, over, room)`, so that another form stays a small change.

### When the memory ends

| | `hot` | `hot_over_at` | R3's mark |
|---|---|---|---|
| Closed for safety; the claim over; a hand-back | gone | gone | gone |
| Then the signal still on | told: taken anew at the second step, `place` `None`; not told: stays gone, so the second limit holds and R3 does not start | – | – |
| A new X (`ready` allows none in hot water) | gone, taken anew by R2 | stays | gone, set at X's end |
| The boiler commanded off | stays; nothing taken, worked out, limited or ended | runs on | runs on |
| A restart, a reload | gone; nothing new is stored. The belief goes on from the recorder's history | gone | gone |
| The signal unavailable for over 2 minutes | over, R3 starts. Back again: the same run (unknown is no break); believed and taken anew within its 20 minutes, else the second limit | set | set |
| The boiler's water unknown | not taken, or stays; R2 rests; no quicker reopening | – | – |
| The clock set back | stays | ends (`_running`) | ends |

- **A write that fails** (`unwritten_valve`): the drive before goes on, so R2 and the limit are worked out again at the next step. `hot` is the drive before's too, unless the new one's is `None` or its `water` is: what ended has ended.
  `hot_over_at` and R3's marks are the new drive's. Beside X the new, narrower position is kept and tried at every step, as X is.
- **After an unclean restart** the loop goes on from the position last written; `hot` is taken at the second step.
- **Two mixed circuits:** one belief for the house, one `hot` each.
- **"Hot water has priority" off, or no hot water declared:** R1 to R4 do nothing. R5 holds.

### One order of precedence

From the top; what one leaves open goes to the next.

1. Hand-back: 0 %, once. 2. Safety: 0 % at once, again every 60 s. 3. Recognition, or a step that decides nothing: as it is. 4. No claim: 0 %.
5. A new X, at once. 6. The boiler commanded off: held. 7. R2, also at X. 8. X stands: nothing else moves. 9. R1, and R5 in it. 10. Else the loop, with
R3's 48 s and R5. 11. Last, R4's limit.

## The texts

The description of "Hot water has priority" stands twice in each file (`translations/en.json` and `pl.json`, l. 119 and 700). After 20 minutes the valve may open a little, so the text says "held back". English: 236 characters of 240.

- EN: "On (default): while hot water heats, the rooms get none, and a mixing valve run by position is held back. Turn it off only where the tank has its own pump and the rooms get heat meanwhile. A wrong answer makes “gives no heat” wrong."
- PL: "Włączone (domyślnie): gdy grzeje się ciepła woda, pokoje nie dostają ciepła, a wtyczka wstrzymuje otwieranie zaworu mieszającego sterowanego położeniem. Wyłącz tylko wtedy, gdy zasobnik ma własną pompę i pokoje dalej dostają ciepło. Zła odpowiedź myli czujnik „nie daje ciepła”."

**Diagnostics:** one new key `rule` in each circuit of Control state's `mixing_circuits` (`MixingDrives.status`; not recorded), and so in the diagnostics file: what the last loop step followed. `ValveRule`, a `StrEnum`; the first that is true:

| | |
|---|---|
| `hot_water_position` | R2 worked out the position at this step |
| `step` | X stands |
| `hot_water_limit` | R4's limit cut the position at this step |
| `proportion` | R5 closed further than the loop |
| `hot_water` | told: only closing (R1) |
| `reopening` | the 48 s used, after X or after hot water |
| `loop` | the ordinary loop |

`None` where closed, held, handed back, or on a controller's target. No new entity, nothing in the journal or on the page.

**The assistants' tools** (`llm.py`):

- Boiler status, `_mixing_now` (l. 780): `"rule": item.get("rule")`. Its description says what the values mean, and: "hot_water or hot_water_limit: the valve is held back because hot water heats; if the rooms get heat meanwhile,
  the setting 'Hot water has priority' should be off". So an assistant can answer "why does my floor's valve not open?".
- The Settings tool tells the option's name and value, never a setting's description. That stays.

## Steps

The coder and the test writer work side by side: names, defaults and values are above and here.

- **W58.1 — `core/mixing.py`** (control path): `place_at`, `HotRun`, `ValveRule`, the fields of `ValveDrive`; R1, R2, R3, R4's limit, R5 (`_in_proportion`); `unwritten_valve`. `drive_valve` gets
  `setpoint: float | None = None` and `hot_water_believed: bool = True`, so that calls without them keep their meaning. Out: `HOT_WATER_AFTER_X_S`, `x_at`. In: `HOT_WATER_RISE_K` 5, `HOT_WATER_BELIEVED_S` 1200, `HOT_WATER_WIDER` 1.5,
  `WATER_SHARE_POWER` 0.6, `CLOSE_IN_PROPORTION_K` 3, `CLOSE_IN_PROPORTION_STEP_PCT` 10.
- **W58.2 — `core/stuck_draw.py`**: `DrawSeen.since`.
- **W58.3 — Home Assistant's side**: `_BoilerNow` and `MixingDrives.async_step` get `setpoint` and `hot_water_believed`; `decision.command.setpoint` in `_async_follow_mixing`; `coordinator.draw_seen_now`; `_dhw_believed_at`; `rule` in `status()` and `llm.py`; the two descriptions in both languages.
- **W58.4 — the tests**, from this plan. **W58.5 — J4. W58.6 — the documents.** Critics after W58.4 and W58.6.

## Tests

Core numbers: T = 30, highest 45, setpoint 35, position 60 %, last error 0, a step every 30 s, unless said otherwise; so g = 25. All worked out by `research/2026-12-29-w58-plan-final.py numbers`. Each test names what is written to the
valve; the integration ones also that the boiler's setpoint and heating switch are written as without the rule.

### Core: `tests/core/test_mixing_step.py`, `test_mixing.py`, `test_stuck_draw.py`

**R1.** Told with no step before, mixed 24: nothing opens. Mixed 32: closes; 30.5: stands; back from 34 to 24: opens nothing. A circuit that starts while told: 0 %.

**R2** (mixed 30):
- Flow 36, then 70: 25.8 %. Then 75.0: nothing; 75.1: 24.2 %; 50: nothing.
- Flow 36, 41.0: nothing; 41.1: 47.7 %; 46.1: nothing; 46.2: 40.5 %.
- Flow 60 at the first told step, a loop step: 33.1 % in that very step (from 38, not from 60).
- T changes while told, `water` 36, flow 70: T 30 → 45 (highest 50): 22.8 %; the flow at the new g: nothing, no error. T 30 → 25, mixed 25: 30.3 %.
- Told, flow 70, mixed 34: 14.5 % (25.8 less the loop's 11.25).
- X, then hot water inside its 2 minutes, flow 70: X narrowed, its time running on. A new X: `hot` anew.
- **Draws in a row**: 60 s of hot water every 300 s, flow 70 while told and else 36, mixed 30 and else 27, from mixed 29.5: 28.5 % in the first; 47.6 % stands through the second and 66.6 % through the third. Then a draw longer than 10 minutes from the last end: worked out at the first loop step after them (599 s not, 600 s yes).

**R3.** After told, 48 s for 600 s and no longer, 5 % a step. Not with the flow under the setpoint − 1 K, stale or missing; not where `hot` was never taken. Twice where the belief ran out first: 10 minutes from there, 10 again from the signal's end. The boiler commanded off as hot water ends: from the next command to heat.

**R4, the belief** (`DrawSeen.since`): the signal's run; **the flame's run with no signal mapped: a draw at 07:00, burns for the rooms, a draw at 19:00: `since` is 19:00**; the flame off for one sample between two draws: anew; heating on between: anew; a signal unavailable as hot water ends, then off, then on: anew; unavailable
in the middle: the same start; no history: `None`; samples later than now: not counted. Every other answer of `judge_draw` as before.

**R4, the limit** (signal on, `hot_water_believed` false; taken at 60 % with flow 36, mixed 24 since):
- Flow 36: opens to 90.0 % and stands. Flow 50: at once 55.0 %. Flow 70: at once 38.7 %, from 60. Cooler, 31: up to 100 %.
- R2 before it, flow 70: from 25.8 to 30.8, 35.8, 38.7 % and stands; then flow 36: opens on; then 70 again: 38.7 % in one step.
- The water turning hot after the 20 minutes, taken at 20 %: open to 30.0 %, then flow 70: 12.9 % in one step.
- The boiler's water missing: 90 %, no wider.
- The target changed meanwhile, flow 70: T 27: the limit is 43.0 %; T 45 (highest 50): 34.3 %, no error.
- **The limit opens nothing by itself**: a property test over random drives, one step each: never wider than the same step without the limit, and equal to it where that step ends below the limit.
- Shut as the signal began, mixed 24, flow 70: opens from 0 and stands at 44.8 %. Flow 40.0: no limit; 40.1: 86.2 %. Flow or setpoint missing: no limit.
- The circuit starting inside the 20 minutes: 0 % until told is over, then the second limit, not `1.5 × 0`. Starting after them: the second limit at once. Starting before: the first.
- The signal ends inside the 20 minutes: no limit ever. After them: none from that step on.
- Safety, no claim, hand-back in it: 0 % at once, `hot` gone; then the second limit. The boiler commanded off: no write. The limit in X's 2 minutes: none.

**R5** (mixed steady, last error the same):
- 33.0: today's move. 33.1: 50, 40, 30, 22.5, 16.8, 12.6 %.
- Where it begins: highest 31: 31.5 as today, 31.6 yes; highest 32.5: 33.0 as today, 33.1 yes; highest equal to or below the target: from just over 0.5 K.
- At 0 %: nothing. Not at X; not with the boiler off. Never less closing than today's loop (property test).
- The target falls by 5 K, the reading unchanged: 45.9, 35.9, 25.9, 17.1 % after 2 minutes; the reading then below T: nothing closes further.
- A slow valve (240 s), a reading 30 s behind, the mixed water leaping by 6 K: it opens again; how low it went is named in the test.

**Wrong input**, each with what is written. The flow NaN, infinite, missing: R2 rests, R1 holds. In °F or swapped with a hotter reading: never wider. The mixed water NaN or missing: 0 %. The setpoint `None` or NaN: `hot` not taken, R1 holds, no second limit. The target above the highest: the highest counts.

**A failed write.** R2's failing once: the same position at the next step, also where `hot` was taken in the failing step (flow 60). The limit's: again. Failing as told ends: the 48 s run all the same. A close: as W60.

`rule`: each value, and which wins where two are true.

### Existing tests

Found by running them with the plan's rules in place of `drive_valve` (`research/w58_plan_prototype.py`): 387 core and 411 integration tests, all others hold.

| Test | Why it changes |
|---|---|
| `…rules_values_are_the_plan_s` | the constants |
| `…hot_water_beginning_59_minutes…`, `…61_minutes…`, `…stuck_on_after_x_frees_the_valve_after_the_hour` | the hour goes: one test, the same with and without X before |
| `…with_no_step_before_the_writes_are_today_s_in_hot_water_too` | its cases with hot water go |
| `…a_step_of_3_k_takes_x_and_one_of_2_9_k…`, `…closing_ends_x_at_once_and_the_valve_opens_again_as_today`, `…a_close_whose_write_fails_ends_x…`, `…clock_set_back_inside_them…`, `…clock_set_back_after_them…` | they show that X's rules are over by opening in hot water; without hot water in both drives they hold |
| `…the_loop_goes_on_from_x_without_a_leap[too_warm]` | R5 closes further |
| `…the_bench_tells_a_step_without_x_apart` | with R5 that leap no longer closes for safety without X either: it needs a leap that does, or compares the peaks |
| `test_controller_mixing_step.py`: `…each_new_step_starts_another_hour` | the hour goes |
| `test_control_mixing_step.py`: `…hot_water_with_no_step_before_leaves_the_loop_as_today` | turns round: nothing opens |
| the same file: `…a_close_that_fails_inside_x…`, `…an_x_that_never_goes_out_is_dropped…`, `…a_restart_inside_the_two_minutes…` | they open in hot water: without it, or closed while it runs |

`…a_new_step_within_the_ten_minutes…` passes; only its words name the hour.

### Integration: `test_control_mixing_step.py`, `test_mixing_drive.py`, `test_control_mixing.py`

- The whole way through the entities: hot water on, the flow at 70: the position written; off: 2 minutes nothing, then opening. The same with the flow, and the mixed water, in °F.
- **The belief by the clock**: the signal on; at 20 min: nothing opens; at 22 min: nothing; at the next loop step: it opens, no wider than the limit; `ready` still refuses a step. At 2 h and 2 min: no limit.
- **No hot-water signal mapped: two draws by the flame 12 hours apart; the second holds the valve as the first.**
- The signal unavailable for a minute: nothing changes; for 3 minutes, inside and after the 20: by the table above. A reload 15 min into a run: 0 %, opening from some 7 min later. A history that begins with the restart: 20 minutes from there.
- "Hot water has priority" off, or no hot water declared: no R1 to R4. VT not calling: no write. Two valves: each by its own water. Drive A: its writes byte for byte as before.
- `rule` in Control state, `None` for drive A, and in the diagnostics.
- **Boiler status** (`test_control_mixing.py`, beside `…mixing_circuits`): `rule` is `hot_water` in hot water, `loop` else, `None` on drive A, and absent from the state without an error.
- The texts: `test_translations.py`, `test_settings_texts.py`, `test_e2e_fixtures.py`.

## J4 impact

Read in `devenv/j4/mixing.py` and `sim/custom_components/boiler_sim/`. Only the entity instance has a valve run by position.

- **Repeat MV1 to MV7 there.** MV4 brings R5 about: the valve is forced open and the mixed water passes the target + 3 K. One check is added: the plugin's own writes only fall, from the first look over the target + 3 K until the alarm. The runner writes 100 to the same entity, so only values other than 100 count.
- **New: MV9, hot water made while the floor heats.** The floor alone calls; then `boiler_sim.start_dhw` for 35 minutes. The simulator stops the heating's circulation and shows the flow at 70 °C after a minute (`plant.py`, l. 512). Checked: one write near `place_at`'s value, within 3 points; nothing opens for
  22 minutes; then it opens, no wider than the limit from the readings then; after the signal's end and 2 minutes no wider than 5 % a step; the mixed water back at its target; no mixing alarm; `rule` reads `hot_water`, `hot_water_limit`, `reopening`. About 85 min, by estimate.
- **What it cannot show**: hot water left in the pipes meeting the valve. In the simulator hot water does not warm the heating's own water, so no safety close comes with the old code either. The tests and the trials cover that.
- MV9 and MV4's new check are proven in-process first (`tests/integration/test_j4_mixing.py`), failing on a loop that opens in hot water, on R2 left out and on the limit left out.

## Docs to change, English and Polish

- User guide 4.4 (l. 878, "one more rule holds for an hour") and 4.8 (l. 1216): the hour goes; always in hot water; what the limit after 20 minutes does; closing in proportion; when to turn the option off. `rule` in Control state's list (l. 1668) and in 4.15 (the Boiler status tool).
- Scope §3: drive B's loop and "Its valve as the boiler's water rises at once" (l. 575–583); the plugin's own values (l. 1953).
- Technical document: the assistants' tools (l. 265), `mixing_circuits` (l. 669), "A valve as the setpoint goes up at once" (l. 691–720), "Hot water for control" (l. 806).
- Test environment: MV4's check, MV9. `literature.md`: the sources of the table of decisions.
- Changelog, `[Unreleased]`, **Changed**: "Mixing valve run by position, hot water", "Mixing valve run by position, water too warm".

## Risks, and what is not confirmed

**Not confirmed, or confirmed by the simulation alone:**

- **The factor 1.5** and the pair "20 minutes, then a limit": tried against 1 and 40 or 60 minutes only; no source names a factor.
- **The power 0.6** is one maker's valve, read off a chart. It also won on other valves in the simulation.
- **R5 with the power 0.6 away from hot water**: the late lighting and the outages were run with the plain ratio, which closes further. With the power only ordinary running, a falling target and the cases with hot water were run.
- **R3 after hot water**: no maker does it. The owner decided on the simulation.
- **R5's step that grows with the position**: ours alone. The literature warns of a correction repeated before the sensor shows the last one; 10 % a step is against that. With a sensor 1 to 2 minutes behind, on a steep valve, the floor misses 5 to 7 % more heat than today.
- **Two mixed circuits at once** were not simulated.

**Where a house may be worse off than today, by the trials:**

- **A signal that lies**: the floor cooler, never too hot. Worst: every burn told as hot water, the slowest tenth 121 min too cool of 180 instead of 99; with radiators 27 instead of 15 in the usual house.
- **Three draws within half an hour**, a floor alone: 41 min too cool instead of 37, and 8 % less heat.
- **Draws in a row**: in 5 % of houses the water goes 12 to 21 K over the target for a moment, as R2 rests then (today 25 to 31).
- **Less heat after hot water**: 2 to 4 points of the need over the run; part of it is today's overheating.
- **Rare small boilers** start 3 to 5 times more in 3 hours (R5).
- **Not cured**: a missing hot-water signal (21 % still close, today 24); nothing flowing for over 5 minutes after the draw (9 to 16, today 16 to 19); a circuit that starts inside a charge beside radiators (2 to 3, today 9 to 21).

The safety, the caps and the floor's own limiter stay as they are. The limiter is still needed.

## Out of scope

- What stays out, above. The setpoint falling as the radiators stop. A missing sensor of the boiler's water.
- Finding out by itself that a tank is heated beside the rooms, or a warning about it.
- The first part's step, its conditions and its 2 minutes; the 2 hours of `core/stuck_draw.py` for everything else.
