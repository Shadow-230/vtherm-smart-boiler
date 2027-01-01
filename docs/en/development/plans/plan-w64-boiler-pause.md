# Plan W64 — "Gives no heat" in the boiler's own pauses

Status: where this item stands is on [the board](../plan.md).

## In short

- After a burn many boilers wait before they light again: from 2 to 60 minutes, often about 20.
  Versatile Thermostat (VT) still calls for heat. On some boilers the pump stands for most of that
  wait, so no warm water reaches the radiators.
- The sensor **Gives no heat** is off in these pauses today. It should be on: SmartPI 1.2.1 can make
  up for the missing heat, but only for the pauses it is told of.
- The new rule: a room calls, control heats, the burner **and** the pump are known to be off for a
  minute. Then the sensor turns on, with a reason of its own. Never from the burner alone, and only
  once the pump's signal has shown that it can be trusted. Nothing is written to a boiler because of it.
- In rooms where SmartPI has no water sensor, or is older than 1.2.1, the same signal can make rooms
  **colder**. So the plan proposes a switch, off by default. That is the one question to the owner
  (W64-Q1).
- **Our trial did not show that it helps:** at most 0.03 K less shortfall, and between 1 start a day
  fewer and 2.3 more. The benefit rests on SmartPI's author: his simulation, and one real house that
  has run 1.2.1 since 2026-12-30. We read what that house shows before the pull request.
- **More starts, what we accept:** we stop and ask only over 10 % **and** over 3 more a day.

## Start here

The owner chose (a) and gave his yes to the code on 2026-12-30. Work goes on at the first step without ✅. No other item has to come first ("Beside the other items", below).

## Where this comes from

- SmartPI 1.2.1 (2026-12-30) divides its command by the share of the time with heat, over pauses
  under 30 minutes that its "heating unavailable" entity shows. It was made for a boiler that waits
  after every burn (KipK/vtherm_smartpi, issue 51).
- `plan-0.3.md`, W64. Earlier decisions that stand: `plan-i21-smartpi-inputs.md` (VT's activation
  delay is no cut), `plan-i12-vtherm-api.md` I12.9 (the sensor), `plan-i13-literature.md` I13.1
  (only while a room calls).
- Notes (git-ignored): `research/2026-12-30-smartpi-1.2.1-impact.md`;
  `research/2026-12-30-w64-boiler-pause/` (notes, the trial's scripts and full output).

## The owner's decisions (2026-12-30)

- "Gives no heat" also reports the short pauses the boiler makes by itself; first a plan he approves.
- It goes into 0.3.3.
- Whether the house overheats is SmartPI's worry, not ours.
- **W64-Q1: (a),** the switch, off by default, one for the whole boiler; a room is left out by not picking
  the sensor in its SmartPI. The code starts.
- **No notice in Home Assistant's repairs** that the switch could be turned on: nothing is broken, and the
  plugin does not read SmartPI's settings. The switch's own text and the guide say what it gives and what
  to set in SmartPI first.

Our reading, not his words: no safeguard here against rooms above their setpoint, only that the sensor
tells the truth and the boiler does not start much more often; and W9 stays in 0.4.

## Facts

Verified on 2026-12-30: the plugin's code at `qas` d6202a47 (paths under
`custom_components/vtherm_smart_boiler/`), SmartPI 1.2.1 and 1.2.0, Home Assistant 2026.11.3.

### The plugin today

1. `no_heat` (`core/boiler_call.py:114-165`) reads control's mode and reasons, never the flame or
   the pump. With heating wanted it is off, or on for hot water with priority.
2. It is worked out once a step (`control.py:3365-3374`), every 10 s (`const.py:135`) and at VT's
   changes. `_follow_heat_sign` (`control.py:4090`) runs before it, but returns at once where a relay
   heats the boiler (`:4098`): what it works out does not exist there.
3. **Pump running** (`Signal.PUMP_RUNNING`) is an optional signal, shown at the advanced level
   (`config_flow.py:332`). It takes any `binary_sensor` the user picks (`:296`). EMS-ESP's template
   maps `heatingpump` to it. It has no part in control.
4. An unavailable or stale entity reads "not known". An age limit exists only for a source seen
   repeating an unchanged value (`core/freshness.py`, `coordinator.py:2468-2474`).
5. **Hot water** is known to be off only by the hot-water signal, or where the boiler's type heats
   none (`coordinator.py:3243-3261`, `core/stuck_draw.py`). Without either it is "on" or "not known",
   never "off". The low-flow warning asks for the same (`core/signal_check.py:401`).
6. "No sign the boiler heats" rises after 30 minutes without a sign of heat (`core/relay.py:155`). It
   judges nothing for 120 s after a draw (`core/heat_sign.py:58`, `core/guards.py:181`).
7. VT's "off" is held only while the flame burns (`_flows`, `core/controller.py:1445-1450`), VT's
   delay held likewise. So a pause cannot stand inside either hold.
8. The settings do not name the hydraulics for certain: **Bypass or low-loss header** is one tick for
   both and for a radiator outside VT; none says "a buffer", nor which pump moves a circuit's water.
9. **Who reads the sensor:** SmartPI where the user picked it, the user's automations, J4. Not the
   Boiler page, not the VTherm Dashboard's cards, not `diagnostics.py` beyond `control.status`. The
   assistants' tools (`llm.py`) do not give it at all today.

### Makers and protocols

10. **The wait.** Vaillant ecoTEC plus (0020238195_08, already in `literature.md`): d.02, 2–60 min, 20
    by default, shorter with warmer water: 20 gives 16.5 min at 30 °C, 9.5 at 50 °C, 1 at 75 °C.
11. **The pump in the wait differs.** The same manual, d.18 (p. 40): the factory value 1, "Comfort",
    is a continuously operating pump; 3, "Eco", an intermittent one. So a boiler set to "Comfort"
    never makes this pause. Weil-McLain NURO (SVF-725-3000): after a stop by temperature the pump runs
    its post time, then the boiler stands by until its timer ends. Only the pump's own signal can tell.
12. **A start** goes: fan, pump, ignition (the Vaillant manual, S.01 to S.03, p. 42). For a moment
    both the burner and the pump are off though all is well.
13. **OpenTherm has no pump bit** (specification v2.2, ID 0). "CH mode" is only "CH active". EMS-ESP's
    `heatingactive` is heat and flame together, never the pump. So **Heating active** cannot stand in
    for the pump: on EMS-ESP it would make every overrun a pause.
14. How often the signals come: EMS-ESP's boiler data every 10 s by default; ESPHome and the
    gateway's firmware on a change.

### SmartPI

15. Its author, issue 51: "A better signal is the pump stopping." The entity should be on while the
    pump is stopped, and off while it still pushes warm water.
16. **The integral,** the part that slowly corrects a room too cold or too warm. 1.2.1 lets it work in
    a pause under 30 minutes only where the command is divided by the share: hot-water heating with its
    water sensor (`learning_block.py`). Everywhere else, and in 1.0 to 1.2.0, it is held while the
    entity is on and for the room's dead time after. The author found on a real house, paused about
    59 % of the time, that the integral "almost never gets to work", which "probably explains part of
    why" two rooms stay about 0.6 °C below their target at night.
17. **The share** (`heat_share.py`, `update`) is made of whole cycles: a time of heat and the pause
    after it. A minute of "off" between two pauses is stored as such a cycle, so the share falls
    towards its floor of a quarter; and a cut of over 30 minutes told as two shorter ones is not seen
    as a cut.
18. While the entity is on, SmartPI counts zero power for its learning. A calibration does not start
    at hours that held a cut of over 30 minutes, or cuts for over a quarter of the time, on one of the
    two days before. So with a boiler that pauses often, calibrations wait. Its author on 2026-12-19:
    he had been "too categorical" and looks into calibrating over several boiler cycles; on
    2026-12-29: calibration "won't start. That's expected for now".
19. **What is known of the gain.** The author's simulation: a rise of 1 °C, not finished after 5.5
    hours, takes a bit less than 3. The first real house (paused 15 minutes, heated 8) has run 1.2.1
    since 2026-12-30; its data come after three or four days.

### The number of starts: a trial on 2026-12-30

20. The simulated pump runs as long as heating is called for, also in the restart wait
    (`sim/custom_components/boiler_sim/plant.py:500-501`). A script outside `sim/` brought the
    standing pump about by shutting every opening from 120 s after the burner's stop to the end of
    the wait. A simple controller of our own divided its command by the share as SmartPI 1.2.1 does.
    **No plugin code, VT or SmartPI took part:** it gives the direction and the size, no proof.
21. The result, three radiators, waits of 10, 14 and 20 minutes, +10 to −10 °C, burner starts a day:

    | VT's threshold | Cases | With the new reason, against today |
    |---|---|---|
    | one room | 54, valves and relays | 0.7 fewer to 1.3 more, of 2 to 81 |
    | two rooms | 9, relays | 1 fewer to 2.3 more, of 2 to 64; the most: from 1.7 to 4 |

    Of the 54, 22 leave the rooms 2.5 to 7 K cold whatever is told, and 8 more pause for under 1.5 %
    of the time: **24 cases say anything.** Waiting 120 s instead of 60 s before the sensor turns on
    changed the starts by about one a day at most.
22. **The rooms gained as little.** The mean shortfall fell by at most 0.03 K. It rose clearly in one
    set-up: a boiler of 8–24 kW with little water, −10 °C, relays, from 0.18 to 0.25 K (starts 19.7 to
    20.7). Nor did the trial show the colder rooms of fact 16 (at most 0.03 K): its controller guesses
    the need nearly right. For the gain and for the harm the author's data weigh more.

### Assumed

- That a pump signal turns on within a minute of the start of heating on every boiler that has one.
- That a boiler burning for heating has its own pump running (R5 leans on it).
- That a signal following the flame goes off within 30 s of it, and so does a boiler's fan (R5).
- How many boilers in use stop their pump in the wait: not found.

## The rule

- **R1. The pause.** **Gives no heat** is on with the reason `boiler_pause` while all hold: control
  heats (mode `HEATING` or `FALLBACK`), a room is known to call, hot water known off (by its signal, or
  a boiler that heats none), the flame known off, and **Pump running** known off and believed (R5).
- **R2. A wait of 60 s, only where the sensor was off.** The burner and the pump must have been off
  together for 60 s without a break, counted within this heating command. The count starts anew at the
  command's start, after hot water, and whenever either comes on or is not known. The wait covers a
  start (fact 12).
- **R3. One gap is told as one.** Where the sensor is already on, for whatever reason, and R1 holds at
  the next step, it stays on and only its reason changes. Else SmartPI would take the minute between
  for heat (fact 17).
- **R4. The end, and "not known".** The sensor turns off at the step that sees the flame or the pump on,
  or does not know the flame, the pump, hot water or a room calling: not known is not "off". Where the
  flame, the pump or hot water came on or was not known, the 60 s begin anew; the boiler's pause itself
  goes on while only the rooms are not known, and is told again as soon as one is known to call. So a
  dropout in a pause cuts the gap in two for SmartPI: rare, and we do not guess.
  **Heating active** is never read in the pump's place.
- **R5. The pump's signal must have earned belief: it was seen on after the burner went out.** Right
  after a burn for heating, the signal reads on for 30 s without a break with the flame known off: the
  pump's overrun. A burn for heating: control heats, and hot water is known off through the burn and
  since. VT's stop may have ended it. Belief is lost when the signal reads off for 60 s in a burn for
  heating, until earned again. During hot water, for 120 s after it (`DRAW_QUIET_S`) **and until the
  signal has once read off since,** nothing is judged for belief, either way: a tank's pump may run on
  for minutes, through a whole short burn (the code critic, 2026-12-30: with 120 s alone it earned
  belief). It is kept in memory only, and cleared when control is switched off.
  The 30 s is provisional, without a source.
  - It stops a signal that follows the flame (EMS-ESP's `heatingactive` picked as the pump), a plug's
    threshold set between "the pump alone" and "burning", a tank's pump, a signal stuck at "off". It
    does not stop a circuit's pump that also runs on after a burn: the texts say to pick the boiler's own.
  - Its cost: a boiler with no overrun never earns it and stays as today; after a restart the sensor is
    as today until the first overrun was seen.
- **R6. The order.** Everything above it in `no_heat` stays: control off, waiting for data, no room
  calling, handed back, the boiler's fault, hot water; then `boiler_pause`; then "off". While control
  waits for data the last value is kept, a pause included, as for every reason.
- **R7. Only told.** The pause goes into the status and nowhere else: not into control's inputs, the
  holds, the limits or any alarm.
- **R8. The user sees whether it works.** With the switch on, the sensor has an attribute
  `boiler_pauses`: `waiting_for_pump` until the pump is believed, then `counted`.

What it gives, once the pump is believed:

| Situation | Sensor |
|---|---|
| The boiler waits, its pump runs on (overrun, or a pump that never stops) | off: the water still warms, and SmartPI's water sensor sees it cool |
| The boiler waits, its pump stands | on, `boiler_pause`, from 60 s after both stopped |
| A room calls and VT with it, the sensor off before | off for the first 60 s; then on if neither the burner nor the pump came on: the boiler still waits after the last burn |
| VT calls after a time of `vt_not_calling`, the cut-off, a hand-back or a fault | stays on, now as `boiler_pause`, until the pump or the burner is seen: on a boiler ready to light, some seconds |
| VT waits its activation delay | off, as today (I21.3); then the 60 s |
| Hot water with priority | on, `hot_water`, as today. After it, both off: stays on as `boiler_pause`. The pump still running: off, then 60 s from its stop |
| Hot water without priority | off, as today; after it the 60 s |
| The boiler never lights | on as above; the alarm "no sign the boiler heats" at 30 min, as today |
| VT stops calling in a pause | stays on, now as `vt_not_calling`, while a room calls |
| VT's "off" held (I26), or held through VT's delay (I23) | as today: both end when the flame goes out (fact 7) |
| A relay heats the boiler | the same rule, where the settings read the boiler's flame and pump through another integration; else as today |
| No room calls | off, whatever the boiler does (I13.1) |

"Only once the burner has burned in this call" was left out: with rooms on relays the boiler often
waits through the whole beginning of VT's short calls. That heat is missing too.

## The question to the owner

### 🔒 W64-Q1 — for every house, or behind a switch?

**The problem.** When the boiler pauses and its pump stands, the rooms get no heat. If the sensor says
so, SmartPI can open the valves further afterwards and make up for it. But it can do that only from
version 1.2.1 on, and only in rooms where it knows the water's temperature. In all other rooms the same
message makes SmartPI stop correcting a room that is too cold for as long as the pause lasts, and for a
while after. Where the boiler pauses often, such a room can stay colder than today. The plugin
cannot see which SmartPI a house has, nor how it is set.

The second trouble: with a buffer tank, or with a second pump in the heating, rooms can still get warm
water while the boiler's own pump stands. Then the sensor would say something untrue, and the plugin
does not know for certain which house is built so.

**Options:**

- **(a) A switch in the settings, off by default:** "Count the boiler's own pauses". Its text says who
  should turn it on. No house changes until someone turns it on, yours included. It can be turned
  on only where the boiler gives a signal of its pump. The cost: one more setting, and whoever does not
  find it stays as today.
- **(b) No switch.** It works by itself after the update, but only in houses where the plugin can be
  fairly sure that the boiler's pump is the only one. Nobody has to find a setting. But rooms without
  SmartPI 1.2.1 or its water sensor may get colder though nobody changed anything, a second pump
  nobody told the plugin of goes unnoticed, and a house with an ordinary bypass valve is left out.
- **(c) A second sensor** beside the first, "pauses included". In SmartPI each room picks the one that
  suits it. No setting, and a choice for each room. But two nearly equal sensors are easy to confuse.

**In each of them** the boiler may start a little more often: in our trial between 1 start a day fewer and
2.3 more. We would stop and ask you only where it is over 10 % more **and** over 3 more a day.

**Recommendation: (a).** An update then makes no house colder by itself, and the one who knows the
house decides.

**The question: (a), (b) or (c)?**

The steps below are written for (a). With (b), W64.3 falls away and R1 also asks: every circuit straight
from the boiler, none with a flow sensor of its own, **Bypass or low-loss header** not ticked. With (c),
W64.3 becomes the second entity.

## Settled here

From the code and the sources; the owner may overrule each.

- **W64-D1 The wait is 60 s,** a fixed value. A sensor that comes a little late only makes SmartPI
  add less, the safe side; 120 s gained nothing in the trial. Provisional, as no source names a
  number.
- **W64-D2 No condition on the hydraulics in the code** under (a). The switch's text and the guide say
  to leave it off with a buffer or a low-loss header. With radiators straight from the boiler and a
  floor with its own pump, the user may turn it on and leaves the sensor out of the floor's
  thermostats in SmartPI; the guide says so.
- **W64-D3 The names.** The reason `boiler_pause`; the setting `count_pauses`, a yes or no in the
  boiler's section; the attribute `boiler_pauses` (R8). The setting's text keeps to the 240 characters
  of `tests/test_settings_texts.py`; the rest is in the guide, SmartPI's name and version too: the
  plugin's texts name no other plugin (I14.9). **Pump running**'s own text says from now on
  that it is the boiler's own pump, not a circuit's.

  | | English | Polish |
  |---|---|---|
  | the reason | The boiler pauses by itself, its pump stands | Kocioł sam robi przerwę, jego pompa stoi |
  | the setting | Count the boiler's own pauses | Licz przerwy, które kocioł robi sam |
  | its text | Turns “Gives no heat” on also while the boiler pauses, its pump off. First set hot-water heating, a water sensor and this sensor in the rooms' algorithm, or rooms may get colder. Calibrations may wait. Not with a buffer or low-loss header. | Włącza „Nie daje ciepła” też, gdy kocioł ma przerwę i stoi jego pompa. Najpierw ustaw w algorytmie pokoi ogrzewanie wodne, czujnik wody i ten czujnik, inaczej pokoje mogą być zimniejsze. Kalibracje mogą czekać. Nie przy buforze i sprzęgle. |
  | the attribute | The boiler's own pauses | Przerwy samego kotła |
  | `counted` | Counted | Liczone |
  | `waiting_for_pump` | Not yet: the pump was not seen running on after a burn | Jeszcze nie: nie widać było, by pompa pracowała po zgaśnięciu palnika |

- **W64-D4 A pump signal from the boiler's power needs no code**, only a recipe in the guide (next
  section).

## Boilers that report no pump: the boiler's power

**Pump running** takes any binary sensor, so a **Threshold** helper on the power of a metering plug
already serves: "upper limit" between the power with everything still and the power with the pump
alone, **hysteresis 0**. Checked:

- The setting **Boiler power** takes a power sensor, but only for a relay (`config_flow.py:3323`), and
  does not stand for the pump. The helper is needed.
- The helper turns "unknown" with the plug's reading (`threshold/binary_sensor.py:268-308`): the pause
  ends. After it, a power inside the hysteresis reads "off", the pump running or not (`:300-302`):
  hence hysteresis 0, Home Assistant's default.
- It earns no age limit, as each write carries a new power: a steady standby power is never taken for
  stale. A plug that hangs without becoming unavailable is not noticed either; R5 catches it at the
  next burn if it hangs at "off".
- Once picked, the same signal is also read by the low-flow warning, the drawing and the pressure's
  trend. A wrong threshold is wrong in all of them.

**The pitfalls the guide names:**

- **The fan or the electronics take power with the pump off:** the helper then shows the pump on. The
  sensor only comes later, or never: as today. The safe side.
- **A limit set too high** misses a pump running slowly: the sensor comes on too early, or belief is
  never earned (R5). In doubt set it lower. Where the pump's least power is close to standby, this way
  does not work.
- **A plug that reports rarely** shows an old power: the sensor comes late, or the burn's power still
  stands after the flame is out and passes for the overrun. Only a plug that reports each change of a
  few watts, or every 10 s or so, is fit.
- **Frost protection** and a pump exercised on a schedule run the pump with no call: no effect on
  this sensor, but a low-flow warning if every valve is closed.
- **Another device on the same socket,** a circuit's pump say, spoils the reading.
- **Never switch the boiler off by the plug:** it would cut the overrun and the frost protection. Only
  where the boiler has a plug by its maker's design; lock the plug's switch.
- The guide gives the way to find the limit (look at the power history in each state), never a value.

This does the first part of W10 for this purpose; W10's counts and W24's readings stay theirs.

## Beside the other items

**W64 needs none of them.** The pump's signal, its reading and the sensor exist today. Later, each
must keep the sensor true:

| Item | What it must do |
|---|---|
| W61 (too few valves open), W4 (a least pause) | The plugin itself then holds the boiler off while VT calls: a reason of its own for each, before `vt_not_calling`, on at once and whatever this switch says. `boiler_pause` cannot stand beside them, as control does not heat then; after the hold R3 joins the two |
| W2 (a least burn) | Nothing: the burner burns. A burn kept after the rooms stop calling is "off", as today |
| W9 (a valve open until the pump stops) | Nothing in the sensor. It reads the same pump signal and should use R5's belief too |
| All of them | Count, in their simulator runs, with SmartPI opening the valves further after pauses under 30 minutes |

## Steps

One agent a step; core first. The names both the coder and the test writer work to:

| Where | Name |
|---|---|
| `core/boiler_pause.py` | `PAUSE_WAIT_S` = 60, `OVERRUN_PROOF_S` = 30, `BELIEF_LOST_S` = 60; `PauseSeen(heating, flame, pump, dhw)`; `PauseState`, with `believed`, `holds` (R1 but for the rooms) and `waited` (it held for 60 s); `follow_boiler_pause(state, seen, now)` |
| `core/boiler_call.py` | `NoHeatReason.BOILER_PAUSE`; `no_heat(…, pause=False, pause_waited=False)` |
| `core/installation.py` | `Boiler.count_pauses`, `False` where missing |
| `ControlStatus`, the sensor's attribute | `boiler_pauses`: `None` with the switch off or control off (no attribute then), else `waiting_for_pump` or `counted` |
| `llm.py`, `_control` | `no_heat`, `no_heat_reason`, `no_heat_reason_text`, `boiler_pauses`, `boiler_pauses_text` |
| `sim/`, `BoilerProfile`; the action `set_lockout` | `pump_stands_in_wait`, `False`; the optional field `pump_stands` |

- **W64.0 🔒 The owner's answer to W64-Q1 and his yes to the plan.** ✅ 2026-12-30: (a).
- **W64.1 The rule** ✅ (coder). A new pure module `core/boiler_pause.py`: the inputs of one step (control
  heats, flame, pump, hot water), a small state (since when both are off; the pump believed and what
  R5 counts; the last draw), and one function giving the new state, in the manner of `core/heat_sign.py`.
  It says two things: R1 holds now, and it has held for 60 s. A start later than now (the clock set
  back) counts from now. `NoHeatReason` gets `BOILER_PAUSE`; `no_heat` gets both, off by default, at
  R6's place: on with `rooms_calling is True` and R1 holding, once the 60 s are over **or** `previous`
  was on (R3).
- **W64.2 The control unit** ✅ (coder). `control.py`: the state followed at every step, on a relay's path
  too. "Control heats" comes from the decision's mode, as R1 says, with writes not stopped; not from
  `_follow_heat_sign`, which does not run there (fact 2). Hot water as control judges a draw
  (`draw_now`), flame and pump by the coordinator's age limits. The result is handed to `no_heat` only
  with the switch on. Cleared when control is switched off or the unit stops; kept in memory only.
  `binary_sensor.py`: the attribute of R8, only with the switch on.
- **W64.3 The switch** ✅ (coder). `Boiler.count_pauses` (`core/installation.py`), read as `bypass` is
  (`config.py`), asked beside it (`config_flow.py`: `heating_fields`, the field, its default "off",
  the save, the settings' list). Shown at the advanced level **where it can work:** control set up (the
  sensor exists only then), the flame and **Pump running** picked, and the hot-water signal picked or a
  boiler type that heats no hot water (`heats_hot_water`). So the first set-up, which asks control
  later, does not show it; the settings afterwards do. A stored "on" stays shown so that it can be
  turned off. No migration: missing means off. A signal stored empty counts as not picked. "Restore
  advanced settings to their defaults" switches it off: it is a choice, not a fact of the boiler.
- **W64.4 The assistants' tools** ✅ (coder). `llm.py`, `_control`: whether the sensor is on, its reason
  and `boiler_pauses`, each with its text.
- **W64.5 The simulator and J4** ✅ (coder for `sim/`; main session for `devenv/j4/`). `BoilerProfile`
  gets a test-only option, off by default: the pump stands in the restart wait once its overrun after
  the burner's stop is over. The simulator's action `set_lockout` gets an optional field for it. Then
  the J4 scenario below.
- **W64.6 The number of starts, on the real rule** ✅ (coder or main session). **One run,** no permanent
  tests: a script that takes the plugin's own control loop with `boiler_pause` and the simulator of
  W64.5 through the trial's set, the switch off and on, with a room controller that divides by the share.
  The script and its result stay in `research/`. **What stops the work,** and the owner is asked: the
  sensor on **with the reason `boiler_pause`** while the simulated pump runs, for more than one step at
  a pause's end (time on for other reasons does not count: VT's stop has an overrun too); or, in any
  case with rooms within 1 °C of their setpoints, over 10 % **and** over 3 more starts a day.
  Done 2026-12-30, 99 cases: from 1 start a day fewer to 0.4 more; on for the pause with the pump running
  never longer than one step; the rooms' shortfall 0.03 K smaller to 0.04 K larger. No stop.
- **W64.7 The tests** ✅ (test writer, beside W64.1 to W64.5), below.
- **W64.8 The critique** ✅ (code critic), its fixes.
- **W64.9 The documents** ✅ (docs writer, docs critic), below.
- **W64.10 The pull request, then the real house** ✅ (main session; released on 2027-01-01 at the owner's
  word, before issue 51 had any data of its house). The owner, 2026-12-30: one pull
  request into `qas` now, its title and text naming no release, and the data read before the release this
  goes out in, not before the pull request. So before that release: read what issue 51 says of the house of
  fact 19, expected from about 2027-01-03. If its rooms got no warmer, or worse, the owner is asked first;
  if nothing is there yet, he is told so. Known on 2026-12-30: with the valve open that house's radiator
  cools by only 1 to 2 °C in a pause (SmartPI's author), so the gain may be small.

## Tests

### The rule (`tests/core/test_boiler_pause.py`, `tests/core/test_boiler_call.py`)

**Positive:** the pump believed after 30 s of overrun, in heating's pause and after VT's stop. Then both
off for 60 s in a heating command with a room calling: on, `boiler_pause`; at 59 s off. Off at the step
that sees the flame, and at the one that sees the pump. A second pause in the same call. `FALLBACK` as
`HEATING`. A call that begins inside the boiler's wait: on after 60 s with no burn in it. The boiler that
never lights: on, and still at 30 min beside the alarm. **One gap:** from each of `vt_not_calling`,
`hot_water`, `outdoor_cutoff`, `handed_back` and `boiler_fault` straight to `boiler_pause` and back,
never "off" between; with VT's delay between: off, then the 60 s.

**Negative, at every input:**

- **The flame:** not mapped, unavailable, stale, on: never a pause, also with the sensor on before.
- **The pump:** not mapped, unavailable, stale, on: the same; **Heating active** off beside it changes
  nothing. Not believed: never a pause, also with the sensor on before.
- **Belief, the wrong signals of R5:** one that follows the flame; a threshold between "the pump alone"
  and "burning"; a tank's pump, on in draws and 5 minutes after them; stuck "off": none earns it, and the
  sensor is as today for a day. On for 29 s after a burn, or 30 s with a gap: not believed. Off for 60 s
  in a burn for heating: lost; for 59 s, or in a draw or 120 s after it: kept. Stuck "on": never a pause.
  A burn for heating that begins and ends while the tank's pump still runs on after a draw: no belief,
  however long after the draw; earned at the first overrun after the signal was once off. A burn with
  control not heating throughout, a pump that starts by itself minutes after a burn, and one on again
  for a minute after a gap: none earns it.
- **Hot water:** running (with priority `hot_water`; without it, off); not known at any moment of the
  burn or the overrun: no belief from it. **The signal lost in the middle of a pause:** off at that
  step, and the 60 s anew once it is back.
- **The rooms:** none calling, none known: off.
- **Blinks:** either signal on, or not known, for one step in the wait or in a pause: off, then the 60 s
  anew. Both off for 50 s, the sensor off before: never on.
- **Mixed-up:** the pump on with the flame off, and the reverse, for hours: never a pause. The flame's
  and the pump's entities swapped: no pause while either is on.
- **The clock** set back in the wait, in a pause or in the overrun: counted anew from that step, no error.
- **Every mode and reason:** `boiler_pause` never hides a fault, a hand-back, the cut-off or VT not
  calling, and never comes with control off. Waiting for data and a start keep the last value.

### At control's level (`tests/integration/`)

**This change writes nothing, and the tests prove it:** the same run of a boiler that burns, pauses with
its pump standing, and burns again, made with the switch off, with it on, and with it on and the pump's signal
lost, stale or stuck. All give the **same list of service calls at the same times**, the same mode,
reasons, setpoint, heat call and alarms. Only **Gives no heat** differs. On the gateway's path and on a
relay's. One such run holds a pause over 30 minutes (the alarm "no sign the boiler heats" comes up as
with the switch off), a hot-water draw, VT's stop and a hand-back. A control step that fails clears what
was believed. Besides:

- the sensor's state, `reason` and `boiler_pauses` through the run; unavailable while control is off; no
  `boiler_pauses` with the switch off;
- a hot-water draw with priority whose end finds both off: the sensor's history has no "off" between;
- a Threshold helper of Home Assistant on a power sensor as the pump: the run above; the power
  unavailable, "unknown", text, and steady for hours;
- a restart in a pause: the sensor unknown until the start is over, then off, `waiting_for_pump`, until
  an overrun was seen;
- a real VT with its activation delay, then a pause (`test_vendor.py`): off in the delay.

### The switch, the texts, the tools

- The form: shown and hidden as W64.3 says, each of the three signals missing in turn, without control,
  and with a boiler that heats no hot water; saved on and off; a stored value that is no yes or no is shown to be fixed,
  as `bypass`; options from before the update read as off; signals removed later leave a stored "on"
  with no effect and `waiting_for_pump`; restoring the defaults switches it off. `config_flow.py` stays
  at 100 %.
- `test_translations.py`, `test_settings_texts.py`, `test_e2e_fixtures.py` (the settings' answers).
- `test_llm.py`: the sensor on with its reason and text, off, unknown; `boiler_pauses` in both values and
  with the switch off.
- The simulator: the option off changes no figure; on, the pump stands only in the wait after its overrun.

### J4

- **Today no scenario can bring the pause about** (fact 20). W64.5 adds what is missing.
- **V13 (new), the boiler's own pause,** on the gateway, in this order:
  1. The switch on **before the burn:** changing it reloads the plugin, which forgets belief. The burner
     burns for heating, the pump on; the wait set to 15 minutes with the pump standing in it.
  2. VT's threshold raised (as in V7): the burner stops, the pump runs on. **The overrun must be seen
     before the wait is judged:** `boiler_pauses` turns `counted`.
  3. The pump stands; the threshold put back inside the wait: `vt_not_calling` becomes `boiler_pause`
     with no "off" between.
  4. A short hot-water draw, which starts the wait anew: `hot_water`; off while the pump runs on; on,
     `boiler_pause`, 60 to 90 s after it stops; off once pump or burner is back.

  Heating stays commanded in 3 and 4. The same again with the switch off: never `boiler_pause`. All put
  back at the end. `NotRun` where the pump never stood or no overrun was seen.
- **Scenarios that expect "off" while control heats,** or read the sensor: V2, V3, V10
  (`vt_boiler.py`), D8, F1 (`run.py`), B3 (`restart.py`), OC1 (`cutoff.py`). Their checks stay: the
  switch is off by default and the simulator's new option too.
- **To repeat after the deploy:** V13; D8 (the draw's end and "heat again"); V3 (the start). The runner's
  files change, so the instance is deployed again first.

## The documents (English and Polish)

- **User guide:** "Gives no heat": the new reason and `boiler_pauses`; when to turn the switch on and when
  not, the floor with its own pump (D2), older SmartPI, calibrations that wait; not beside the learning
  automation for SmartPI 0.6. The sentence that the sensor "stays off … while the burner pauses on its
  own" is put right. **Pump running** (never a circuit's pump) and the new setting; the recipe for a
  boiler that reports no pump, with its pitfalls; the monitoring-only template's optional line.
  **What to set in SmartPI first** comes before all of it: version 1.2.1 or later, hot-water heating with a water
  sensor, "Gives no heat" as the heating unavailable entity, room by room.
- **`scope.md`** (§3's list of the sensor's reasons, the boiler settings), **`technical.md`** ("Gives no
  heat", the new module), the assistants' tools where they are described.
- **`literature.md`:** the pump modes beside Vaillant's d.02; SmartPI's issue 51. Both sources are
  already kept.
- **`CHANGELOG.md`,** `[Unreleased]`: what it does, for whom, off by default. **The board,** and
  `plan-0.3.md` where W64 is described.

## Out of scope

- Rooms above their setpoints, and anything in SmartPI.
- Guessing the pause from the water's temperature, the burner alone or a fixed overrun time.
- A signal per room or per circuit (W21's second part).
- W61, W2, W4, W9, W10, W24: only named here.
- Auto-TPI: it has no input for a pause (`plan-0.3.md`, W61).
- Making the boiler pause less often, or keeping its pump running: the boiler's own settings.
