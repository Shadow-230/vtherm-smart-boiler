# Plan W55 — The boiler's water rises at once when a warmer group joins

Status: where this item stands is on [the board](../plan.md).

Plainly: a floor heats alone with cool water, then the radiators call. Today the boiler's setpoint climbs
to the radiators' water by 1 K a minute, about a quarter of an hour. The boiler lights late and may go out
after half a minute. This plan lets the setpoint go almost there in one step. Falls stay slow.

## Where this comes from

- One occurrence in one house, seen on 0.3.0-rc.2. In round, neutral numbers, used in the whole plan: a floor fed straight from
  the boiler called alone at 30 °C. The radiators joined and needed 46 °C. The boiler lit some 6 minutes later. Its water gained
  about 12 K in half a minute, passed the setpoint of that moment by about 6 K, and the burner went out while the call went
  on. With the setpoint already high, the same rise of the water had let it burn 17 minutes.
- The owner's word (2026-12-26): the slow rise was meant against constant jumping, and it does not work.
- [`plan-w32-water-by-callers.md`](plan-w32-water-by-callers.md), R5: this plan changes its R5.2.
- Raw notes: `research/2026-12-26-w55-plan-notes.md` (git-ignored).

## What guards against jumping today

The owner's assumption is half right. Two mechanisms were built, and only one of them guards:

| Mechanism | What it does | Does it guard against jumping? |
|---|---|---|
| **The hold** (R5.1): a group keeps its claim for 15 minutes after its last call, or one cycle | bridges the pauses between calls | **Yes.** It is what W32 and the guide give for it |
| **The slow fall**: 1 K a minute, after the hold | a short gap in the calls costs only a few degrees | **Yes.** It bounds the size of the next rise |
| **The slow rise**: 1 K a minute | delays the water the radiators ask for | **No.** W32 kept it "as today", with no reason of its own |

Why the slow rise does not guard (worked out from `core/water.py` and `core/controller.py`, not run):

- The target follows the **claim**, not the call. After one minute of a call the radiators' claim lasts 15 more, and the
  ramp goes on climbing. So up to about 16 K a one-minute call brings the full water today as well, only late.
- Up to there the step adds **no** swing and no larger one: hold and fall space them, 15 + 16 = 31 minutes for 16 K.
- **Beyond about 16 K at 1 K a minute, 8 K at 0.5, this no longer holds.** Today the ramp cuts a short call's rise there; the
  step brings all of it. Such swings get larger, not more frequent (the longer fall spaces them), and only the caps bound them.
- It does not slow the water itself: some 12 K in half a minute, seen while the setpoint rose by 1 K a minute.

[Part 04 of the review](../reviews/2026-12-24-heating-water/04-no-jumping.md) agrees: "fast up, slow down" is
what the two sources on the water's rate advise (Nos. 61, 63). It judges that evidence weak for a home.

## Facts

### In the code, verified (qas 2ba3e312)

1. `_ramp` (`core/controller.py`, 2119) limits a rise and a fall alike. The ramp is skipped for a session's
   first setpoint, a cap below the last setpoint, and the start after a pause (`after_pause`, 1239).
2. `after_pause` needs that **no** group calls or is held. A floor that calls all day never lets it happen.
3. A group that begins or ends its claim is decided in the same step (`followed`, 1181). Only the ramp keeps the setpoint back.
4. `state.water_followed[0]` holds the claims, but is written only where the water is decided anew, not at every step, and
   leaves out a circuit whose valve is closed for safety. So it cannot serve as the memory of who is new.
5. The target is limited before the ramp: every cap — `direct_cap` (R4.1), a circuit's, the boiler's, that of
   a valve that does not close — is in `limited` (1229), and `install_cap` is checked again (1247).
6. A house with one water never gets here: `_choose_water` returns no claims there.
7. A circuit of other automation not yet answered for ("without a group") has no hold and no claim. While
   it asks there is no pause, and a group beginning beside it is ramped (`_choose_water`).
8. A probe ends without a verdict once the request reaches what the boiler showed (`core/guards.py`,
   `_probe_step`). Its own value goes out without the ramp already.
9. **A boiler's own limit is told from another controller only by two unread values at least 1 K apart** (`_clipped`, `core/guards.py`,
   941). One big step sends one: 30 confirmed, 46 sent, 40 shown. After 120 s that is another controller: one rewrite, then the plugin
   blocks and hands back. The ramp avoids it at 1 K a minute. A session's start and the start after a pause have the gap already.
10. Existing tests that ask for the slow rise and must change: `test_controller_mixing.py` (two tests of a rise
    within a hold's reach, one of a second start), `test_controller_rooms_fixes.py` (the group beside a circuit
    without a group), `test_controller_own_water.py` (the ramp under the floor's highest water).

### What the makers do

11. **The highest request sets the boiler's setpoint**, and none names a rate for the change from one circuit
    to another: Siemens RVA63 (§6.1, "the momentary boiler setpoint"), Viessmann Vitotronic 200-H (coding 9F,
    + 8 K), Buderus EMS plus (§2.2.1), tekmar 422 (p. 18). **Not found** for Vaillant (VRC 700, 720).
12. **A limit on the rise** is a separate setting where it exists, nearly always off as delivered:

| Maker | Limit | As delivered | Its reason |
|---|---|---|---|
| Siemens RVL472, RVL482 | 1–600 K/h | off | cracking noise in the pipes |
| Danfoss ECL A231 | a time, after a setback | off | load peaks in the supply network |
| Weil-McLain NURO (a commercial boiler) | 0.1–2 °F a second, both ways | off | "bumps" that make the firing rate overreact |
| **Siemens QAA73.110, a room unit for OpenTherm boilers** (2002, pp. 16, 49) | 0–15 K a minute, the rise only | **on, 5 K a minute** | none given |

The last row is new: [`scope.md`](../../specification/scope.md) says that no maker's domestic default was found.

13. **Boilers limit the rise themselves:** Remeha's Calenta goes out at the setpoint + 5 °C and limits its own
    rise (pp. 14, 16); Buderus stops above 70 K a minute (EMS service book, fault 564). So the observed stop
    has a known rule behind it; that this boiler has it is **assumed**.

### What a floor allows

14. **How warm:** the floor's highest water, R4.1. It caps every step, whoever calls. Unchanged.
15. **How fast, in everyday use:** no limit per minute or hour was found, for any floor. The limits that exist are **per day**: 5 K
    (the Danish trade), 2.8 K (American wood trade), 1.1 K (one maker), for wood and other coverings, none measured
    ([part 10](../reviews/2026-12-24-heating-water/10-floor-and-comfort.md), Q7.1). A swing of 16 K breaks each in 16 minutes
    as in one: the ramp never protected such a floor. What the guide says stays: give it no water of its own.
16. **For tiles and bare screed in everyday use the sources are silent.** In the *first* heating two makers go from 3 days at 20–25 °C straight
    to the highest design temperature (IMI Heimeier p. 12; Lanxess); the Tile Association asks for 5 °C a day (2014, §8.1.1).
17. EN 1264-4 is at hand only as a preview; no clause on a rate in use was seen there. **Not verified** in the full text.
18. **The floor gets more heat, most of all from short calls**, by our own sum, never above its highest water. A long call: 8 K more on
    average over the first 16 minutes. A one-minute call: about half as much again as today at 16 K, over twice as much at 24 K.

## The variants

| | The rise | For | Against |
|---|---|---|---|
| a | as today | nothing to build | the fault stays, and it guards against nothing |
| **b** | **at once when a group begins to claim the water; the ramp for all else** | gives the makers' behaviour at a circuit change; touches nothing in a house with one water | the setpoint jumps by nearly the whole difference; short calls give a floor more heat |
| c | no ramp on any rise | what most makers deliver (fact 12) | changes every house just before a release, those with one water too, where nothing was wrong: each rise of the correction, the outdoor temperature or a lifted cap would be a jump, and nothing is measured for that |
| d | an own, faster rate, e.g. 5 K a minute | one maker's default | 5 K a minute gives the setpoint 1.4 K in 17 seconds, the water 12: the same early stop is likely. A second setting |
| e | from the measured water | the setpoint never starts below it | needs a sensor not every house has; gains 1 K here; after a short burn it follows the boiler's own overshoot |
| f | b with a longer hold, or a least gap between steps | fewer steps | radiators would again wait; the hold and the fall already space full swings by half an hour |
| g | a call must last some minutes first | short calls change nothing | a room under TPI calls only briefly in each cycle and would never be served; no source gives a time |

**Recommended: b.** It is the smallest change that cures the fault, and it leaves both real guards as they are.

## The rule

1. **A group is new** when it claims the boiler's water, a room or circuit of it **calls now** (as R5.3 asks), and it is not remembered (rule 5).
2. **Up at once, to 2 K below:** the setpoint starts this step from the higher of the last setpoint and 2 K under the new group's
   need (excess included; the target where that is lower). The rest goes by the ramp, so a difference up to 2 K stays as today.
3. **Never down:** a new group that needs cooler water changes nothing. A fall waits for the hold and follows the ramp.
4. **Every cap first:** the target already holds them all, so the setpoint ends at the lowest of them.
5. **Only once:** a group is remembered from its first call until it neither calls nor is held, its valve closed for safety or not. The memory
   is kept up at **every** step that commands a setpoint, whether or not the water is decided anew, and not stored. A step that commands
   none (recognition period, no link) adds nobody. A new group's call has the water decided in that very step.
6. **A need that comes late:** a circuit of other automation with a need entity is remembered only once that entity has given a number
   since the circuit began to ask. Until then its group's own water counts; its first number still takes the step, later ones do not.
7. The start after a pause (R5.3), up and down, stays as it is.

**Why 2 K below (fact 9).** The ramp then sends the values the guard needs: 44, 45, 46. With only 1 K left the last write may go out half a
degree early and the rest stay in the 0.5 K deadband: less than 1 K apart. With 2 K left at 1 K a minute, 1 K is reached after a minute, in time
for the 120 s. The steps' clock may make it 0.999 K, so the guard compares with the 0.05 K it already allows an exact value (`EXACT_K`). A ramp
slower than 1 K a minute can be too late, **as it is today**: neither widened nor cured here. Letting the guard take one value for a limit was
weighed and refused: another controller's value looks the same, and that would loosen the guard in every house. A limit within the last 2 K meets the ramp, as today.

Case by case ("at once" is always by rule 2):

| Case | What happens |
|---|---|
| The radiators join the floor; a mixed circuit does, by motor or fixed valve | at once; the mixed one to its water + the excess |
| They call again within their hold | they were never gone: nothing changes |
| They call again while the water falls after the hold | at once back up, by as much as it fell: 5 minutes past the hold is 5 K |
| Its call began and ended while the link was gone; only its hold runs | the ramp; its next call: at once |
| A circuit of other automation, answered for, begins to ask | at once, to its exact need, also where that number comes some steps later |
| The same, not yet answered for (no group) | the ramp, as today: 🔒 W55-Q2 |
| Its need rises while it asks already, or is lost and comes back | the ramp: a restless entity cannot shake the water |
| The curve, the outdoor temperature, the correction; a cap is lifted | the ramp |
| Two groups join in one step | at once to the higher |
| A group joins during a slow rise and needs less than the target | at once to its need, then the ramp |
| A circuit the boiler mixes: over ESPHome | no claim on this water: nothing. Over EMS-ESP: as a mixed circuit |
| A valve closed for safety opens again beside another group's claim | the ramp; else hot water, close, open and jump could go round and round |
| The same with no other claim | the start after a pause, at once, as today (R5.3) |
| A changed setting is saved, a restart, control off and on | a new session: its first setpoint is the target |
| A fault | every claim is gone: the start after a pause |
| "Stopped", the cut-off | the rooms' claims go; a circuit of other automation that still asks keeps its claim, and rooms that call later join it at once |

What else changes with it:

- **`Reason.RAMP`** is shown for the last 2 K only. No new reason: Control state already names whose water it is.
- **The loop** writes some three values instead of about 16. The deadband, the 120 s and the write-rate guard stay.
- **A boiler that shows a new setpoint late** (over a minute) may be told as "holds its own limit" until it shows it: information only.
- **A probe** running when a group joins ends without a verdict where the new request reaches what the boiler showed, as today.
- **A mixing valve the plugin runs** meets something **new**: after a pause it starts closed, here it is wide open and regulating as the water leaps. It checks
  every 30 s and closes by 20 % a step at most; its safety closes it after 60 s above the highest + 2 K. The test below is a **gate**: if that happens there, b goes back to the owner.

## 🔒 The owner's decisions

**W55-Q1. How should the water rise when a warmer circuit starts to call?** Today the radiators wait a quarter of an hour, and the boiler may go out again.
- **a)** As today. **b)** At once for a circuit that starts to call; slowly for everything else. **c)** At once for every rise. **d)** A faster rate.
  **g)** At once after 3 minutes or more of calling.
- **Recommendation: b**, with rules 1 to 7. The 15-minute hold and the slow fall stay. The price: a floor gets more heat from short calls (fact 18).

**W55-Q2. A circuit of other automation whose water the user has not answered for yet: also at once?** It has the same fault, but
W32 promises that it works as before until the form is answered, and it has no hold.
- **a)** Leave it as it is. **b)** At once too. **Recommendation: a.** Answering the form brings the new behaviour.

**The hold is not opened again.** W32's Q3 says that only the simulator showing the water jumping does that. The simulation below decides
whether it must be asked: more than 1.10 times today's starts (W32's own bound), a floor above its highest water, or a mixing valve closed
for safety that stays open today, and b goes back to the owner.

## The setting "Setpoint ramp"

It keeps its name, its 1 K a minute, its bounds (0.1 to 10) and every stored value; nothing is migrated. Its meaning narrows, so the text on the page
(`custom_components/vtherm_smart_boiler/frontend/translations`, en and pl) changes, about so: *"How fast the setpoint follows the curve, up and down, in
{unit} per minute. When a circuit that needs warmer water starts to call, the setpoint goes almost there at once. Too fast makes the burner's power jump; too slow warms the rooms late."*

- Who set it **faster** because of this fault gets faster falls with it, and may go back to 1. The changelog says so.
- Who set it **slower**, against noise in the pipes, no longer slows a circuit that joins. The guide says so, and what helps: water for the
  two circuits that lies closer together. No option brings the slow rise back.

## Simulation

`research/2026-12-26-w55-rise-simulation.md`: the plugin's own `decide` against the simulated house and boiler. The short first burn
appears only with a start at a fixed power added to the simulator (10 kW for 30 s, **assumed**, fitted to the one burn seen).
One transition, 16 runs each, minutes from the radiators' call; "short" is a burn under 2 minutes before the first of 5 or more:

| | lasting ignition | target water | short burns |
|---|---|---|---|
| a, today | 4.2 | 15.3 | 1.00 |
| **b** | 0 | 5.4 | 0 |
| d, 5 K a minute | 1.6 | 7.4 | 0.50 |
| g, 3 minutes, the setpoint standing still meanwhile | 3.5 | 9.0 | 0.31 |
| g, 5 minutes, standing still | 5.9 | 11.5 | 0.75 |
| g, 3 or 5 minutes, the ramp meanwhile | 4.2 | 9.6 to 9.8 | 1.00 |

- **The wait (g), the owner's leaning of 2026-12-26, 3 minutes or more:** over days with relay rooms, standing still gave the radiators their
  water while they called in 58–61 % of the transitions at 3 minutes and 21–29 % at 5: the on part of a TPI cycle is often shorter than the
  wait. With the ramp meanwhile the days are as today. Its merit: a call shorter than the wait does not heat the floor.
- **Starts with b** over days: +0.9 (SD 3.2) and +1.8 (SD 4.2) a day, within the noise: too few transitions to test the 1.10 bound.
  1.5 to 1.8 steps a day, 13–17 K each. Comfort and energy: no measurable change.
- **The floor with b:** never above its highest by the setpoint; about 1 % more heat over the days. With calls 45 minutes apart +67 % (1 minute long),
  +8 % (10 minutes); at a difference of 25 K +74 %. Its water rises by 21–25 K in 10 minutes, against 16–17.
- **Weak point of b:** on a boiler with a 7 kW minimum 4 of 18 transitions had no burn of 5 minutes for most of an hour (today 1 of 18); few runs.
- **A valve the plugin runs**, a bench and its worst case: a 16 K step closed it for safety in 14 of 135 cases, only where the boiler's water had been
  0–1 K above the circuit's target; none at the default excess of 5 K, though close; at 25 K 43 of 135; today none. Step 4's gate test decides
  whether a house with such a valve gets the step.
- Radiators only: every setpoint the same. Not simulated: circuits of other automation, a whole house with a valve, a valve closed for safety.

## Steps

1. ✅ The facts and this plan.
2. ✅ A critic of the plan; the simulation filled in; the owner's answer (2026-12-26): W55-Q1 b, a step up at once, over a wait of 3 minutes; W55-Q2 by the plan's recommendation, a.
3. The code. `core/water.py`: a group's need (`GroupNeed`) also tells whether its hold runs, valve closed or not. `core/controller.py`:
   the memory of rules 5 and 6, apart from `water_followed`; the ramp's starting point by rule 2. `core/guards.py`: `_clipped`'s 0.05 K, nothing
   else. The texts of the modules and of `_choose_water` are corrected. The page's one text, en and pl, and the page built.
4. The tests, beside step 3, from this plan.
5. A critic of both; the docs; their critic; the small local tests; one pull request.
6. 🔒 J4 on the owner's word, with 0.3.0.

Step 3 is on the control path. Before it starts, the main session checks that no other thread has these three modules open.

## Tests

`tests/core`, on the setpoint commanded, with the ramp at 1 K a minute unless said otherwise.

| | Positive | Negative |
|---|---|---|
| The step | the radiators join a floor that calls: 2 K below their water in that very step, the rest by the ramp; with the ramp at 0.1, 0.5 and 10 too; 20 and 25 K apart | 2 K apart and less: the ramp alone; the floor joins the radiators: nothing; the outdoor temperature falls while both call: 1 K a minute |
| The hold | a call again at 14 minutes: the setpoint never moved | at 20 minutes: back up by exactly what fell; one minute of a call: the hold, then the slow fall |
| **Short calls in turn** | radiators 5 minutes on, 10 off, for 3 hours: one rise, no fall | 1 on, 20 off, at 16, 20 and 25 K and at 0.5 K a minute: each rise no larger than the fall before it, never above the caps; full swings at least the hold and the whole fall apart |
| Caps | the floor's highest water below the radiators' need: the setpoint ends there, exactly; equal to it; the boiler's maximum lower still | a valve that does not close caps the water while a group joins: no step above the cap |
| Each kind of group | motor mixer, fixed valve, other automation with and without a need of its own, three groups, two in one step | over ESPHome circuit 2 joins: circuit 1 as before; a circuit without a group: the ramp |
| Need | an exact need above the group's water; the number one step, and ten minutes, after the request: at once then, once | the need NaN, infinite, missing, unavailable: the group's own water at once, never a number that is none; rising while it asks, or lost and back: the ramp |
| Outdoor | none known: the fallback's water, within the caps | NaN from the sensor: as none |
| Clock | an hour forward with both calling: nobody is new, at most 1 K; an hour back: nothing jumps | a step of 0 s: a new group's step still comes, nothing else moves |
| Steps that decide nothing | a call begins in the recognition period, or with the boiler's link gone: the step comes with the first setpoint decided | the call over by then, its hold still running: no step, and its next call takes it; the hold over too: none |
| Safety close | a mixed circuit begins to call behind a closed valve, a floor calling: nothing; the memory holds between two decisions too | the valve opens again: the ramp, ten times in a row too, **the floor calling throughout**; with no other claim: the start after a pause |
| Ends of claims | a fault: the start after a pause; a settings save, control off and on, a restart: the first setpoint is the target; "Stopped" with a circuit of other automation asking: rooms that call later join at once | none of them starts the boiler |
| One water only | — | a house without water of its own: every setpoint as before, step by step, over a day |

**The boiler's own limit** (`test_loop.py`, `test_guards.py`), the ramp at 1 and 10: 30 confirmed, a step towards 46, 40 shown and held for 10 minutes: "clipped",
no rewrite, no block, no hand-back; the same with steps of 29.98 and 30.02 s, on a grid of 0.5 and 1 K, with an exact target and one that is not. Negative:
two values 0.9 K apart are no clip; a foreign value above the last value sent is another controller still. Also: the old value read back for up to 120 s is no
other controller; a failed write is sent again; a hand-back right after the step; a probe running as a group joins, the request below, at and above what the boiler showed.

**The gate** (`test_mixing.py`): the valve wide open and regulating, sampled every 30 s, moving with a real drive's lag (`VALVE_RUN_S`), the boiler's water 16 K warmer
within half a minute: the mixed water never above the circuit's highest + 2 K for 60 s. The tests in fact 10 change on purpose; no other existing test may.

## J4 impact

Judged by the code in `devenv/j4/`:

- **WC3** (`water.py`): one circuit at a fixed 30 °C calls, then all rooms: this very case. Its check waits up to 30 minutes for the water, so it passes with or without
  this change. It needs one check more: within two steps of the call the setpoint is at most 2 K below the curve's.
- **WC5**, **WC6** (`water.py`), **MV3** (`mixing.py`, also the hold) and **WD4** (`second.py`) bring a rise by a joining group about too. Their checks stay.
- **E7** and **C6** (`run.py`) must pass unchanged: a circuit without a group, and a slow fall.
- The short burn itself is **not** J4's to show: the test bench's boiler (`sim/custom_components/boiler_sim/profiles.py`) has no fixed power at its start, so its water does
  not leap as a real one's. The simulation with that addition, and the boiler of the house where it was seen, show it.

## Docs to change, English and Polish

- `specification/scope.md`: §5, "The hold" and the ramp's paragraph; §7, "The water temperature follows the curve", the setting's line and the
  tables of values (Ramp, with the Siemens QAA73.110 default; "The ramp works both ways"; "A group's claim held"). The reasons stay for what the ramp still does.
- `specification/literature.md`: Siemens QAA73.110; "none of them sets a domestic default" is corrected.
- `user-guide/user-guide.md`: "The hold" ("Both go at the ramp's pace"), the ramp's paragraph, the table of values.
- `technical/technical.md`: the water's order of work; `testing/test-environment.md`: WC3's new check.
- `CHANGELOG.md`, `[Unreleased]`, **Fixed**: "**Water for a warmer circuit**: when radiators start to call while a floor heats, the setpoint goes almost to their water at once. Before, it rose by
  1 °C a minute, and the boiler could light and go out again. If you raised Setpoint ramp because of this, you can set it back."
- The board's row, by the main session.

## Out of scope

- The ramp in a house with one water, its default, and a second setting for the rise.
- The hold's length (W32, Q3), when the boiler heats (VT's), and holding a burn or delaying a start (W2, W5).
- A boiler's own limits on its rise, and a floor's protection from hot water's leftover.
- The gap of fact 9 at a session's start, at the start after a pause and with a slower ramp: a separate item, proposed for the board.
