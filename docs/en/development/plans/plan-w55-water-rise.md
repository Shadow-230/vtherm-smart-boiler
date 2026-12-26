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
8. **Not beside a valve the plugin runs** (added 2026-12-26: the gate failed). In a house with another circuit behind a mixing valve the plugin drives (`config.mixing`), a joining
   group rises by the ramp, as today, whether that circuit calls, is held or neither (widened by the code's critic: a valve run through its controller's target stays open after the hold, and one run
   by position takes up to 120 s to close). In the gate's worst case, the valve wide open, a 16 K leap kept the mixed water above the circuit's highest + 2 K for up to 120 s, and the safety would close it.
   The joining group is remembered (rule 5): its step does not come later either. A joining mixed circuit steps where it is the only such circuit. Fixed valves, circuits of other automation and EMS-ESP's module are not concerned.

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
  every 30 s and closes by 20 % a step at most; its safety closes it after 60 s above the highest + 2 K. The test below is a **gate**: it did happen there, so rule 8 leaves such a house as it is today.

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

- Who set it **faster** because of this fault gets faster falls with it, and may go back to 1, or give the fall its own rate (below). The changelog says so.
- Who set it **slower**, against noise in the pipes, no longer slows a circuit that joins. The guide says so, and what helps: water for the
  two circuits that lies closer together. No option brings the slow rise back.

## The fall's own rate

The owner's word (2026-12-26): the ramp governs other things too, so this fall gets a setting of its own, well described, also on cycling. Fixed: `fall_k_per_min`,
"Floor curve ramp" / "Rampa krzywej podłogówki", 0.1 to 10 K a minute, one value for all circuits, both levels, no default. **Empty: as Setpoint ramp**, so an update changes nothing.

**The rule** (`core/controller.py`; `ControlConfig.fall_k_per_min: float | None = None`, `None`: the ramp's rate)

1. **What is remembered**, in memory only: at each step that commands a setpoint, the need of every group that calls or is held (`GroupNeed.boiler`), its valve closed or not.
2. **It begins** at such a step when a remembered group neither calls nor is held any more, its last need was above the target now, and the setpoint is above the target.
3. **It runs** at its own rate towards the target of the moment, whatever moves that: the curve, another group leaving, a cooler group or a circuit without a group asking. No fall is split in two.
4. **It ends** when the target is reached or is no longer below the setpoint; at a pause's start, a cap that applies at once, a fault, a hand-back, a new session. After it, the ramp.
5. **All else keeps the ramp:** falls of the curve, the correction or a need; a circuit without a group that stops asking; a valve closed for safety while its hold runs; the last 2 K of a
   rise. A fall already running by the ramp stays so when a **cooler** group leaves (rule 2: its need is not above the target).

**The setting.** In the part `control_curve`. Shown where control has a group beside the main curve's: a circuit or its floor rooms with water of their own, a mixing valve the plugin runs, a circuit of
other automation answered for. Not on a relay, not for ESPHome's second circuit alone (its water is not the boiler's). Where it is hidden, the stored value is kept, not read and not judged. Where it is
shown, a wrong stored one (text, NaN, 0, negative, above 10) is treated as the ramp's: `_checked` refuses it, control stays off, the repair "The control settings cannot be used" comes and the log names
the key. So the form must decide what it shows without that value, or nobody could mend it.

**Its description** (`data_description`, setup and options), short and for any layout, no floor, radiators or mixing valve named (the owner, 2026-12-26). Under 240 characters: no exception and no placeholder.

- EN: "How fast the water temperature is lowered once a warmer circuit stops calling. Too high: the boiler may cycle. Too low: the boiler gives too warm water for longer. Empty: as “Setpoint ramp”."
- PL: "Tempo obniżania temperatury wody, gdy cieplejszy obieg przestanie wołać. Za wysokie: kocioł może taktować. Za niskie: kocioł dłużej podaje zbyt ciepłą wodę. Puste: jak „Rampa nastawy”."
- **The guide** says it at more length: it is for the way down only, 1 °C a minute is usually enough, and adds. EN: "Nothing else falls at this pace: when the curve asks for cooler water, the setpoint follows Setpoint ramp. A faster fall also makes the next rise larger."
  PL: "Nic innego nie spada w tym tempie: gdy krzywa prosi o chłodniejszą wodę, nastawa idzie w tempie rampy. Szybszy spadek to też większy następny wzrost."
- **What is known.** Too low: the setpoint staying high is certain by the rule; the simulation shows it with a slow ramp both ways (0.5 K a minute, calls 45 minutes apart: at 20–25 K it never came back down), with a floor that has
  no mixer. Too high: that a boiler goes out above its setpoint is a maker's rule (fact 13); that the fall leads to cycling is **assumed**, so "may": no run over days looked at a faster fall.
- One sentence more in `water_choice` of the circuit's form (then in `LONGER` too): "How fast the water falls after a warmer circuit is set by “Floor curve ramp” under “Boiler water temperature”." / "Jak szybko woda spada po cieplejszym
  obiegu, ustawiasz polem „Rampa krzywej podłogówki” w „Temperatura wody z kotła”."

**The part's new name** (menu item and step title, setup and options): "Boiler water temperature" / "Temperatura wody z kotła". No item, entity or attribute has it; the nearest, which stay, are "Excess of the boiler's water"
and "Check of the boiler's water temperature". Its text begins "The water the boiler gives; the heating curve itself…" / "Woda, którą daje kocioł; samą krzywą grzewczą…". `hard_min` keeps its name.

| | The old name points to the part: changed | It means the value: stays |
|---|---|---|
| `translations`, en and pl | `menu_options.control_curve` and `step.control_curve.title` (both flows); `blocked_hard_min_above_max`, `blocked_lowest_water_from_manual`; `lowest_water_suggestion`; in Polish alone also the suggestion for the main curve's water (line 4155) | `data.hard_min`; `floor_own_water` and `hard_min_above_max` (forms, repairs); `boiler_lowest_water`; Control state's reasons and attributes; the English line 4155 |
| `frontend/translations`, `repairs.py`, `devenv/j4/` | none: J4 walks by the step's id | `lowest_water_hint`, `lowest_water_found` |
| Tests | `test_translations.py`: `named` (1563) and the fields of the step (1394); the four `frontend/e2e/fixtures/settings-*.json`, written anew | `test_translations.py` 490, `test_llm.py` 1046, `test_control_probe_told.py` 124 |
| `user-guide.md` | EN 150, 726, 749, 3352, heading 12.12 with its links (2036, 3352, 3675, 3781); PL 162, 763, 787, 3472, heading 12.12 with its links (2111, 3472, 3802, 3910) | EN 737, 3063, 3083, 3355; PL 775, 3166, 3186, 3474 |
| Other docs | `technical.md` EN 699, PL 723; `scope.md`, the Wizard row, EN 216, PL 225 | `scope.md` EN 1157, 1569, 1670, PL 1211, 1665, 1772; the changelog's old item |

**What the second coding step touches**

- `core/controller.py`: `ControlConfig` (the field, its check above 0), `ControlState` (the needs, whether the fall runs), `_heating_decision` (rules 1 to 4, the rate given to `_ramp`), `_follow_water` and `_release` (both cleared
  at a fault and a hand-back). `_ramp` and the rise do not change.
- `control_config.py`: `CONTROL_BOUNDS`, `parse_control` (read only where it applies, else `None`). `config_flow.py`: a helper "the fall applies" over the stored circuits, `control_curve_schema` (optional, step 0.1, `K/min`),
  `apply_control_curve` (only where shown), `SETTINGS` (the journal's name and unit come from it). Not in `CONTROL_ADVANCED_KEYS`. °F needs nothing: `shown_kind` knows `K/min`.
- `llm.py` `_applies` and `_setting_groups`: not told where hidden. `diagnostics.py` `_control` and `websocket_api.py` `_curve_settings`: the value in force. `frontend/src/types.ts` and `sent-setpoint.ts` `sentWhyText`: "at most {rate} a
  minute" names the ramp's rate and would be false; with a value set and the setpoint above its target it takes `sent_setpoint.ramp_plain`, which names none. The translations; the page built.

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
3. ✅ The code. `core/water.py`: a group's need (`GroupNeed`) also tells whether its hold runs, valve closed or not. `core/controller.py`:
   the memory of rules 5 and 6, apart from `water_followed`; the ramp's starting point by rule 2. `core/guards.py`: `_clipped`'s 0.05 K, nothing
   else. The texts of the modules and of `_choose_water` are corrected. The page's one text, en and pl, and the page built.
   **3b**, after it: the fall's own rate and the part's new name, by the list in "The fall's own rate".
4. ✅ The tests, beside step 3, from this plan.
5. ✅ A critic of both; the docs; their critic; the small local tests; one pull request.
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
| **The fall's rate** | the ramp at 1, the fall at 0.1, 4 and 10: from the step the hold ends, at that rate to the floor's water and to the waiting water; the curve moves, another group leaves, a circuit without a group asks meanwhile: the same rate to the new target; the hold ends while the link is gone: from the next setpoint decided | **empty: every setpoint of every row above as without the setting, the ramp at 0.1, 1 and 10**; the curve, the correction, a need, a lifted cap, a circuit without a group, a closed valve, the last 2 K of a rise: the ramp; a cooler group leaves during a ramp's fall: the ramp |
| Its end | the target reached, then the curve falls: the ramp | the warmer group calls again half-way: the step up, then its next fall at the rate; a fault, a pause, control off and on half-way: as without the setting |
| Its field | stored and read back at 0.1 and 10, also in °F (0.2 to 18); emptied: the key goes; both levels, setup and options, every kind of house of `test_settings_every_field.py`: form and control agree where it applies; the journal, `llm.py`, the diagnostics, the page's data | text, NaN, 0, −1, 10.1 in the form: refused, nothing saved; stored: control off, its repair, nothing written to the boiler, the form still shows the field; stored but hidden, or on a relay: control runs, the value kept |

**The boiler's own limit** (`test_loop.py`, `test_guards.py`), the ramp at 1 and 10: 30 confirmed, a step towards 46, 40 shown and held for 10 minutes: "clipped",
no rewrite, no block, no hand-back; the same with steps of 29.98 and 30.02 s, on a grid of 0.5 and 1 K, with an exact target and one that is not. Negative:
two values 0.9 K apart are no clip; a foreign value above the last value sent is another controller still. Also: the old value read back for up to 120 s is no
other controller; a failed write is sent again; a hand-back right after the step; a probe running as a group joins, the request below, at and above what the boiler showed.
**A fall at 10 K a minute**: a read-back up to 120 s late is no other controller, no rewrite, no hand-back. `test_journal.py` names the new unit; `sent-setpoint.test.ts`: no rate named in such a fall, the ramp's in any other.

**The gate** (`test_mixing.py`): the valve wide open and regulating, sampled every 30 s, moving with a real drive's lag (`VALVE_RUN_S`), the boiler's water 16 K warmer
within half a minute: it failed, so rule 8. The tests now hold that beside an open valve the plugin runs the setpoint goes by the ramp, and that at that pace the mixed water never stays above the circuit's highest + 2 K for 60 s. The tests in fact 10 change on purpose; no other existing test may.

## J4 impact

Judged by the code in `devenv/j4/`:

- **WC3** (`water.py`): one circuit at a fixed 30 °C calls, then all rooms: this very case. Its old check waits up to 30 minutes for the water, so it passes with or without
  this change. Its new check: within two steps of the call the setpoint written is at most 2 K below the curve's.
- **WC5**, **WC6** (`water.py`), **MV3** (`mixing.py`, also the hold) and **WD4** (`second.py`) bring a rise by a joining group about too. Their checks stay.
- **E7** and **C6** (`run.py`) must pass unchanged: a circuit without a group, and a slow fall. The fall's own rate: no scenario sets the field; the tests cover it. MV3 and WD4 show its fall with the field empty.
- The short burn itself is **not** J4's to show: the test bench's boiler (`sim/custom_components/boiler_sim/profiles.py`) has no fixed power at its start, so its water does
  not leap as a real one's. The simulation with that addition, and the boiler of the house where it was seen, show it.

## Docs to change, English and Polish

- `specification/scope.md`: §5, "The hold" and the ramp's paragraph; §7, "The water temperature follows the curve", the setting's line and the
  tables of values (Ramp, with the Siemens QAA73.110 default; "The ramp works both ways"; "A group's claim held"). The reasons stay for what the ramp still does.
- `specification/literature.md`: Siemens QAA73.110; "none of them sets a domestic default" is corrected.
- `user-guide/user-guide.md`: "The hold" ("Both go at the ramp's pace"), the ramp's paragraph, the table of values; section 12.12 under the part's new name, with the fall's sentences. The fall's setting also in `scope.md` §5 and §7.
- `technical/technical.md`: the water's order of work; `testing/test-environment.md`: WC3's new check.
- `CHANGELOG.md`, `[Unreleased]`, **Fixed**: "**Water for a warmer circuit**: when radiators start to call while a floor heats, the setpoint goes almost to their water at once. Before, it rose by
  1 °C a minute, and the boiler could light and go out again. If you raised Setpoint ramp because of this, you can set it back."
  **New**: "**Floor curve ramp**: you can set how fast the setpoint falls once that circuit no longer calls. Empty, it falls as before." **Changed**: "The settings item Lowest water temperature is now **Boiler water temperature**."
- The board's row, by the main session.

## Out of scope

- The ramp in a house with one water, its default, and a second setting for the rise.
- The hold's length (W32, Q3), when the boiler heats (VT's), and holding a burn or delaying a start (W2, W5).
- A boiler's own limits on its rise, and a floor's protection from hot water's leftover.
- The gap of fact 9 at a session's start, at the start after a pause and with a slower ramp: a separate item, proposed for the board.

## W58, beside a valve the plugin runs

Rule 8 leaves such a house with the ramp. The owner (2026-12-26) chose what W58 is to be, in two parts, after a look through the literature and a simulation
(`research/2026-12-26-valve-literature-summary.md`, `research/2026-12-26-valve-trials.md`, git-ignored).

1500 random houses (rises of 5 to 25 K, drives of 30 to 240 s, many boilers), the plugin's own valve loop and safety. How often the safety closed the
circuit, how warm the mixed water got, and when the radiators had their water:

| The way | Closed | Above the target, 95 % of houses | Water after, median |
|---|---|---|---|
| The ramp, 1 K a minute (today) | 3.7 % | 6.0 K | 13.3 min |
| The full step, the valve as today | 14.6 % | 8.8 K | 2.9 min |
| Three steps, the valve by the boiler's measured water | 0.1 % | 4.6 K | 5.4 min |
| The full step, the valve by the measured water | 0.2 % | 5.5 K | 2.6 min |
| **The full step, the valve at once by the setpoint, then by the measured water** | **0.1 %** | **4.0 K** | **2.4 min** |
| The valve first, the boiler waiting for it | 0.1 % | 3.9 K | 3.3 min |

This replaces the first bench of the same day (288 hard cases), which left out the burner going out and spoke for the three steps.

### First part, the quick fix for the next release candidate

"Now a quick fix that goes into the RC" (the owner, 2026-12-26), then: the boiler's water counts "at a step, not in normal running", and "if the step is larger than that, the valve sets itself to X for 2–3 minutes". After a look at eight situations of the valve the owner took one into it:
**the radiators joining a boiler that heats the circuit**, with guards, tried first. It replaces rule 8 where the valve can follow; no new setting, nothing stored; the one text changed is the description of "Hot water has priority", as it now also tells the valve. The owner's yes to the code: 2026-12-26. ✅ Built the same day; J4 is the owner's to start.

1. **When.** Only at the step of rules 1 to 7 (a group joining), where it lifts the setpoint by 3 K or more; a smaller step is given too, by the same rule 5, and the valve runs on as today. Never at the ramp, at the measured water rising or falling, at a start after a pause, or as the burner goes out.
2. **What.** In that control step the valve goes to X = its position × (flow − g) / (new setpoint − g), whether or not the loop's 30 s are due and also while the boiler is off. The new setpoint is what this step commands, 2 K under the need, as tried. The flow is the boiler's measured water at that moment, **counted as no more than the setpoint before this step + 3 K**, so that a reading stuck high still closes the valve; the guards of rule 5 take it as read. That setpoint is the one commanded in the step before (`previous`, its caps in it), neither the last one written nor the read-back; the decision hands both the old and the new one on to the valve. g is the circuit's target − 5 K, an assumed return; neither water counts as less than the target + 1 K. X is never wider than the position the valve has.
   X and its 2 minutes are kept also where its write fails: it is tried again at every step until they are over, then dropped, and today's loop goes on.
3. **For 2 minutes** the loop on the mixed water moves nothing, keeping its last error and time up to date; then it goes on from X, as today. **Guard: the 2 minutes count only while the boiler is commanded to heat**, as VT may switch it on up to 10 minutes after the step. A step counts 60 s at most (`VALVE_MAX_DT_S`); a clock set back ends them. Hot water does not.
   The safety (the highest + 2 K for 60 s, a lost reading), the circuit no longer claiming and the hand-back end them at once, as today.
4. **After X, two rules of its own for the loop**, else as today:
   - **It reopens more quickly**: for 10 minutes after the 2 minutes have ended, its integral time is 48 s in place of 240 s in every step where the mixed water is more than 1 K under its target and the flow is fresh and at least the new setpoint − 1 K. The 5 % a step at most stays. X is worked out for a valve that opens evenly, so it often closes a little too far.
   - **In hot water it only closes**, where hot water takes the heat from the rooms ("Hot water has priority", on by default; a tank charged beside the heating keeps the loop as today): while hot water is being made or was in the last 2 minutes, and X was taken less than 60 minutes ago, the loop's move is 0 unless the mixed water is above the target's neutral zone, where it may close. Its last error and time are kept up to date. Today the loop opens the valve wide while no heat comes, and the hot water left in the pipes then meets it. The same for all hot water, with no such step before it, is the next part's first item.

   The 60 minutes run from the step that took X, the 10 from the end of the 2 minutes, both by the clock; a start later than now (the clock set back) ends them. Closing for safety, the claim's end, a hand-back and a restart end both rules; where X never went out, neither applies; a new X starts both again.
5. **The step beside such a valve** is given only where the valve can take X, else rule 8's ramp for that claim, as today:
   - it is run by position, its entity is there, its last write did not fail, it is not closed for safety and stands at no X already;
   - no hot water is being made, nor was any in the last 2 minutes, whose heat still comes through the pipes; unknown counts as none, as elsewhere in control;
   - **guard: the boiler's reading, fresh, leaves X something to do**: it is lower than the new setpoint − 1 K, else X would be nearly the position the valve already has, held for 2 minutes. So it reads after hot water, or where it is stuck at the radiators' water. The new setpoint is the one commanded, its caps applied: where a cap brings it within 1 K of the reading, the ramp. And it is not more than 1 K cooler than the mixed water, which cannot be warmer than what feeds it. The boiler's water, the mixed water and the position are those read in this step.
   A circuit that claims no water needs only its valve written closed for 240 s, counted from the first closed step of this session (kept in the drive: a restart leaves no time of the last write). Every such circuit must be able to.

Two guards tried and dropped. "The mixed water near its target" within 1.5 to 3 K sent 14 to 28 % of ordinary houses to the ramp and closed oftener than none, as the water swings with the burner. "The mixed water fits the position" (a share of at least half the position squared) was in this plan first; an independent check of the simulation found that it refused 10 % of
ordinary houses and half of those where the burner had just rested, and that the plain comparison above did better. Tried again on 800 new houses, that held. The 2 minutes after hot water came last, from the plan's critic, with hot water made at 50 to 75 °C (600 houses, `quick-fix-11.md`): where it ended just as the radiators called, 25.5 % closed today, 30.2 % without them, 25.5 % with; 10 or 20 minutes only bring the ramp back where X does better (`quick-fix-10.md`).

The first form of this rule was worse than today in three places. The owner (2026-12-26) had them looked into before deciding; the flow counted at most 3 K over the old setpoint, the quicker reopening and the closing only in hot water came of it, one for each. Before and after, the three together on 400 houses drawn anew
(`research/2026-12-26-valve-trials-results/quick-fix-13.md`; each alone, with what was tried and dropped, in `quick-fix-12-cool.md`, `-dhw.md`, `-stuck.md`), closed for safety:

| | Today | The step, the valve as today | The rule before | **The rule now** |
|---|---|---|---|---|
| Ordinary houses | 3.0 % | 12.8 % | 0.8 % | **0.8 %** |
| The circuit's highest equal to its target | 74.2 % | 86.0 % | 11.8 % | **10.2 %** |
| VT releases the boiler 1 to 10 minutes late | 7.8 % | 10.5 % | 1.5 % | **1.2 %** |
| The boiler lights 1 to 15 minutes late | 19.0 % | 20.5 % | 7.5 % | **7.5 %** |
| The burner out for 5 minutes before | 5.5 % | 12.2 % | 1.8 % | **1.8 %** |
| The circuit began cold 8 to 20 minutes before | 2.0 % | 2.5 % | 1.2 % | **1.2 %** |
| The boiler's reading stuck at the radiators' water | 3.0 % | 12.8 % | 3.0 % | **3.0 %** |
| The reading stuck 1.5 to 5 K under the new setpoint | 3.0 % | 12.8 % | 11.2 % | **1.2 %** |
| Hot water ending as the radiators call | 25.5 % | 29.5 % | 25.5 % | **25.5 %** |
| Hot water beginning 0 to 2 minutes after the call | 26.5 % | 28.0 % | 28.2 % | **2.0 %** |
| Hot water beginning 2 to 10 minutes after | 29.8 % | 31.8 % | 32.5 % | **2.2 %** |
| Hot water beginning 10 to 30 minutes after | 33.0 % | 33.8 % | 33.8 % | **1.8 %** |
| Hot water beginning 30 to 60 minutes after | 35.8 % | 36.0 % | 35.0 % | **16.5 %** |
| A minute of hot water every 3 minutes, for 50 minutes | 4.0 % | 10.2 % | 0.0 % | **0.5 %** |

And the minutes in the first hour with the mixed water more than 2 K too cool, median and slowest tenth:

| | Today | The rule before | **The rule now** |
|---|---|---|---|
| Ordinary houses | 0 / 5.2 | 2.0 / 13.1 | **2.0 / 7.2** |
| The burner out for 5 minutes before | 3.0 / 16.5 | 10.4 / 18.0 | **5.9 / 16.7** |
| The circuit began cold 8 to 20 minutes before | 4.4 / 11.8 | 10.7 / 16.7 | **5.2 / 13.5** |
| VT releases the boiler 1 to 10 minutes late | 9.1 / 19.5 | 15.3 / 23.4 | **11.8 / 19.1** |
| Hot water beginning 2 to 10 minutes after | 25.6 / 39.5 | 27.8 / 40.6 | **29.3 / 40.0** |

Radiators' water after, median: 13.4 minutes today, **2.4** with the rule; the slowest tenth 20.3 and 7.7. Mixed water above the target, 95 % of ordinary houses: 6.3 and 4.4 K. The guards send about 2 ordinary houses in 100 to the ramp.

- **After a rest of the burner no rule at all, or X only once the water warms** (the owner's question, 2026-12-26; `quick-fix-14.md`, 400 other houses, the burner out for 5 minutes before): with no X there, the floor is too cool for 3.9 minutes as today (3.6), but 10.2 % close, today 4.2 % and with X 0.5 %: the water does pass the limit. With X once the measured water had risen by 2 K, or after 2 minutes, 0.5 % close and the
  floor is as cool as with X at once (6.5 against 6.2 minutes): the cause is X worked out from cooled water, not its moment. In ordinary houses the waiting saves 1.7 minutes (0.3 against 2.0) and where the boiler lights late it closes less often (1.5 against 5.5 %), but oftener where the highest equals the target (19.5 against 8.8 %) or the tank is charged beside the heating (3.2 against 1.0 %). Left out: one more state for a small gain.
- **2 minutes, not 3, 5 or 10**: closed 0.1, 0.4, 0.8 and 2.0 % (`quick-fix-5.md`). In ordinary running the valve moves as today.
- **Nowhere closed for safety oftener than today** in the 29 cases tried (`quick-fix-13-taps.md` holds four of them). The step alone, the valve as today, is worse than the ramp in nearly all of them.
- **The price**: some 1 to 3 minutes more too cool in the median with no hot water, as X must close before the hot water comes. The floor's heat in the hour is some 10 % less in ordinary houses, partly because today's water overshoots; against water at its target all hour it lacks 1.5 %, and 10 % where VT releases late, some 0.4 kWh, by our own estimate 0.15 K of a slab's temperature (65 mm of screed, 80 m²).
- **The price in hot water**: 4 to 5 minutes more too cool in the median, the floor's heat in the hour some 15 % less (2.93 against 3.45 kWh), the mixed water back 6 to 7.5 minutes later than today. Part of today's quick return is the overheating itself. Where hot water runs across the end of the 60 minutes the rule ends in the middle of it.
- **A setpoint write that fails**: the 2 minutes count by the command to heat, not by the setpoint reaching the boiler. Where the write fails for longer than them, today's loop has the valve again when the warmer water comes, as where the boiler lights late.
- **A hot-water signal that lies** (stuck on, or every burn told as hot water, where "heating active" is stuck off): the plugin takes a draw for none only after 2 hours, so the valve may not open again until the 60 minutes are over; one house in ten was too cool for some 70 minutes, half of them for 3. Never too hot. With burns told as draws, each new step starts another hour.
- **A reading that freezes at a random moment** lands in the band just under the new setpoint in some 5 % of cases, on assumed days of calls; over all such readings the rule closes 2.5 %, today 4.8 %.
- **Hard cases that still close** (a bench of single cases, not in those files): the valve wide open, the water leaping 25 K in 30 s and a drive of 240 s, with a highest 2.5 or 5 K above the target. The safety closes the valve there, as it should.

Code: `core/controller.py` (`ControlInputs` gets the circuits that can take X, none by default, and the fresh flow, none by default; `_choose_water` takes them out of `valves`; the flow is held against the new setpoint in `_ramp`, the one place that knows it with its caps and the setpoint before, and refused there the joining is dropped and the ramp goes on; the step told in the decision), `core/mixing.py` (`ValveDrive`: X, the time of heating still to stand, when X was taken and when it ended, the new setpoint, closed since when; `drive_valve`; who can take X, a pure function), `mixing_drive.py` (the step, the flow and hot water passed; X tried again), `control.py` (the wiring). Nothing else.
The inputs hold the valve's state of the step before: X is worked out from the readings of its own step.

Tests, on what is written to the valve and the boiler: the gate of rule 8 again, the flow 16 and 25 K up within 30 s, drives of 60 to 240 s: never above the highest + 2 K for 60 s but for the hard cases above, where the valve must be closed and not reported stuck; X in the very step of the setpoint; nothing moved for 2 minutes, then the loop without a leap; a step of 2.9 and of 3 K, each also beside a valve that cannot take X: the ramp; X 10 s after a move of the loop, and with the boiler off;
VT's delay of 0 and 600 s; the ramp, a start after a pause, a cold start, the burner out and the water swinging by itself: the same writes as today; the safety, the claim's end and the hand-back inside the 2 minutes; hot water beginning inside them; positions 0 and 100 %; a highest equal to the target; a second group joining inside them: the ramp; two valves, one by target: the ramp; a restart beside an idle closed valve; the reading just under the new setpoint − 1 K (X), at it and above it (the ramp); 1 K cooler than the mixed water (X) and just over (the ramp); the flow at g and just under it (the ramp beside mixed water at its target; X only where the mixed water is as cold); hot water ended just under and just over 2 minutes ago, and the reading low after it; a cap that brings the new setpoint within 1 K of the flow: the ramp.
After X: the quicker reopening at its edges (1 K under the target, the flow 1 K under the new setpoint, 10 minutes), never above 5 % a step, never with the flow stale or missing; hot water beginning inside the 2 minutes, just after, and 59 and 61 minutes after X: never a wider valve while it lasts nor for 2 minutes after, closing where the mixed water is too warm, then open again; hot water unknown, one stuck on from just after X (free again after 60 minutes), every burn told as hot water, a draw every 3 minutes for an hour; "Hot water has priority" off: the loop as today; each end of the two rules (closed for safety, the claim's end, a hand-back, a restart, the clock set back inside the 10 and the 60 minutes, X never written); a new step within the 10 minutes; no step before: the same writes as today, in hot water too.
Negative: the flow NaN, missing, stale, in °F, stuck at the radiators' water (the ramp) and a little under the new setpoint (X from the old setpoint + 3 K), cooler than the mixed water, lost inside the 2 minutes; the mixed water lost at the step; the clock back and an hour forward inside them; X's write failing once (X goes out at the next step) and always (dropped after the 2 minutes, today's loop); hot water unknown; the setpoint's write failing; the valve unavailable with no write due: each the ramp, or, where the step is already given, X or today's loop; never a wider valve. The tests of rule 8 drive a valve by its target and stay; those by position are new.

J4 on the instance whose valve takes a position: MV1 to MV7 again, as they run this loop (MV8 runs with control off). MV3 alone has radiators joining a circuit that heats: its step is just above rule 1's 3 K (34.6 to about 37.9 °C) and needs a change and checks there alone. The change: the bedroom calls only once the circuit's mixed water is at its target and the flow is under 36 °C, about 1 K more than the guard needs (the simulator lets the water swing up to 5 K above its setpoint) (today it calls while the valve has hardly opened, so its position would tell nothing yet). The checks: the setpoint near the curve within two minutes of the call, as WC3 checks it, the valve closed to X in that step, and the mixed water near its target after.
The guards, VT's delay and a failed write have no scenario: the tests above cover them. On the instance whose controller takes a target the ramp stays, and nothing is to be repeated for it.
With them, at the owner's word (2026-12-26), one new scenario on the gateway instance for the setting of PR 609 that no scenario sets, **WC7** (`devenv/j4/water.py`, described in the test environment's document): "Floor curve ramp" at 3 K a minute beside a setpoint ramp of 1, the warmer rooms stop calling, and the
setpoints written fall at the field's pace after the hold. Its code comes with this part's; it changes nothing in the plugin.

Docs, English and Polish: the guide's and the scope's sentences on the ramp beside a mixing valve (with the scope's table row): the quick rise needs a valve run by position, and what "Hot water has priority" tells it (with the option's description, in both languages); the technical document and MV3 in the test environment's; the changelog's sentence on the ramp inside the item there, no second item.

### The rest

What the rest of W58 holds, for 0.3.1 or later, planned on its own first. The owner (2026-12-26) put it in this order, after a look at eight situations of the valve
(`research/2026-12-26-valve-situations-summary.md`, git-ignored, and the four reports beside it):

1. **Hot water made while the circuit calls** (first), with no step in the hour before it; the first part covers the hour after one. Today the loop opens the valve while no heat comes, and hot leftover water then meets it: closed for safety in 27.4 % of the simulated houses where hot water
   began 5 minutes after the radiators' call, 24.5 % where it ended at it. Idea: during hot water the valve may close, never open; then a position by the boiler's measured water, held while that water is well above
   its level before. Makers close or restrict the mixer then.
2. **A ceiling while the boiler's water is too cold**, for three situations: the start after a long pause, the burner out and lit again while rooms call, a boiler that does not light. The valve does not open beyond
   the position worked out for water at the setpoint while the boiler's water is clearly short of it; let go after some 15 minutes without a rise. Our own inference, untried: no source has it as such. The owner's
   question behind it: at a cold start the mixer should be open, but at the position right for the water still to come.
3. **What was listed before:**
   - The valve waiting for the hot water in place of the first part's fixed 2 minutes, then corrected by the measured water.
   - A field for the circuit's return sensor, optional: the circuit's own return is recommended; the boiler's may be used, with a larger error. Used as it is, the boiler's return did **worse than no sensor**:
     once radiators warm it, the valve closes too far, for some 19 minutes in the median. So it is left out while too warm.
   - The mixed water and the valve's position kept. The plugin keeps neither today.
   - Later, as a part of its own: the position learnt from them. Learning shortened the cool spell to about a minute, from some ten steady moments; the plain formula was as safe.

Left as they are, decided: the radiators' end (the setpoint falling) and a missing boiler sensor (control hands back as today). Struck out: the start after a short pause (within the hold the valve stands and the
setpoint does not jump; after it the valve is closed).

It needs a sensor of the boiler's water and a valve that takes a position; elsewhere the ramp stays. The drive's run time need not be known. Not known: a real house (all ranges are assumed), a controller that takes
a target, two mixed circuits.
