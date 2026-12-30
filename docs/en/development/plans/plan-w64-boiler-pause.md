# Plan W64 — "Gives no heat" in the boiler's own pauses

Status: where this item stands is on [the board](../plan.md).

## In short

- After a burn many boilers wait before they light again: from 2 to 60 minutes, often about 20.
  Versatile Thermostat (VT) still calls for heat. On some boilers the pump stands for most of that
  wait, so no warm water reaches the radiators.
- The sensor **Gives no heat** is off in these pauses today. It should be on: SmartPI 1.2.1 can make
  up for the missing heat, but only for the pauses it is told of.
- The new rule: a room calls, control heats, the burner **and** the pump are known to be off for a
  minute. Then the sensor turns on, with a reason of its own. Never from the burner alone.
- Nothing is written to a boiler because of it.
- In rooms where SmartPI has no water sensor, or is older than 1.2.1, the same signal can make rooms
  **colder**. So the plan proposes a switch, off by default. That is the one question to the owner
  (W64-Q1).
- A boiler whose pump runs on through the pause changes nothing: the sensor stays off, rightly.

## Start here

Nothing is built. The first step is the owner's answer to W64-Q1 and his yes to the plan (🔒). Then
W64.1 and on, in order. No other item has to come first ("Beside the other items", below). SmartPI
1.2.1's pins must be in `qas` first.

## Where this comes from

- SmartPI 1.2.1 (2026-12-30) divides its command by the share of the time with heat, over pauses
  under 30 minutes that its "heating unavailable" entity shows. It was made for a boiler that waits
  after every burn (KipK/vtherm_smartpi, issue 51).
- `plan-0.3.md`, W64. Earlier decisions that stand: `plan-i21-smartpi-inputs.md` (VT's activation
  delay is no cut), `plan-i12-vtherm-api.md` I12.9 (the sensor), `plan-i13-literature.md` I13.1
  (only while a room calls).
- Notes (git-ignored): `research/2026-12-30-smartpi-1.2.1-impact.md`;
  `research/2026-12-30-w64-boiler-pause/` (notes, the trial's scripts).

## The owner's decisions (2026-12-30)

- "Gives no heat" also reports the short pauses the boiler makes by itself; a plan for his approval
  first.
- It goes into 0.3.3. W9 stays in 0.4.
- Whether the house overheats is SmartPI's worry, not ours. So this plan adds no safeguard of its
  own against rooms above their setpoint. It guards what is the plugin's: that the sensor tells the
  truth, and that the boiler does not start more often.

## Facts

Verified on 2026-12-30: the plugin's code at 03b11fb4 (paths under
`custom_components/vtherm_smart_boiler/`), SmartPI at its tag 1.2.1 and 1.2.0, Home Assistant
2026.11.3.

### The plugin today

1. `no_heat` (`core/boiler_call.py:114-165`) reads control's mode and reasons, never the flame or
   the pump. With heating wanted it is off, or on for hot water with priority.
2. It is worked out once a step (`control.py:3365-3374`), every 10 s (`const.py:135`) and at VT's
   changes. `_follow_heat_sign` (`control.py:4090`), called before it, reads the flame, the hot water
   and the command for "no sign the boiler heats".
3. **Pump running** (`Signal.PUMP_RUNNING`) is an optional signal, shown at the advanced level
   (`config_flow.py:332`). It takes any `binary_sensor` the user picks (`:296`). EMS-ESP's template
   maps `heatingpump` to it. It has no part in control.
4. An unavailable or stale entity reads "not known". An age limit exists only for a source seen
   repeating an unchanged value (`core/freshness.py`, `coordinator.py:2468-2474`).
5. "No sign the boiler heats" rises after 30 minutes of heating commanded, a room calling and no
   sign of heat (`core/heat_sign.py`, `PROOF_WINDOW_S` in `core/relay.py:155`). Its window is longer
   than a common 20-minute wait on purpose.
6. VT's "off" is held only while the flame burns (`_flows`, `core/controller.py:1445-1450`), VT's
   delay held likewise. So a pause cannot stand inside either hold.
7. What the settings know of the hydraulics: **Bypass or low-loss header** (one tick for both, and
   for a radiator outside VT); each circuit's kind; a circuit's own flow sensor, also of a straight
   circuit behind a buffer or a separator. No setting says "a buffer", nor which pump moves a
   straight circuit's water.
8. **Who reads the sensor:** SmartPI where the user picked it, the user's automations, J4. Not the
   Boiler page, not the VTherm Dashboard's cards, not `diagnostics.py` beyond `control.status`. The
   assistants' tools (`llm.py`) do not give it at all today.

### Makers and protocols

9. **The wait.** Vaillant ecoTEC plus (0020238195_08, already in `literature.md`): d.02, 2–60 min, 20
   by default, shorter with warmer water: 20 gives 16.5 min at 30 °C, 9.5 at 50 °C, 1 at 75 °C.
10. **The pump in the wait differs.** The same manual, d.18 (p. 40): the factory value 1, "Comfort",
    is a continuously operating pump; 3, "Eco", an intermittent one. Weil-McLain NURO
    (SVF-725-3000): after a stop by temperature the pump runs its post time, then the boiler stands
    by until its anti-cycle timer ends. So many boilers never make this pause, and only the pump's
    own signal can tell.
11. **A start** goes: fan, pump, ignition (the Vaillant manual, S.01 to S.03, p. 42). For a moment
    both the burner and the pump are off though all is well.
12. **OpenTherm has no pump bit** (specification v2.2, ID 0). "CH mode" is only "CH active". EMS-ESP's
    `heatingactive` is heat and flame together, never the pump. So **Heating active** cannot stand in
    for the pump: on EMS-ESP it would make every overrun a pause.
13. How often the signals come: EMS-ESP's boiler data every 10 s by default; ESPHome and the
    gateway's firmware on a change.

### SmartPI

14. Its author, issue 51: "A better signal is the pump stopping." The entity should be on while the
    pump is stopped, and off while it still pushes warm water: the water sensor counts the falling
    water by itself.
15. **The integral.** 1.2.1 lets it work in a pause under 30 minutes only where the command is divided
    by the share: hot-water heating with its water sensor (`learning_block.py`, `holds_integral`,
    `_short_pause`). Everywhere else, and in 1.0 to 1.2.0, the integral is held while the entity is on
    and for the room's dead time after. The author found on a real house, paused about 59 % of the
    time, that the integral "almost never gets to work", which "probably explains part of why" two
    rooms stay about 0.6 °C below their target at night.
16. While the entity is on, SmartPI counts zero power for its learning. A calibration does not start
    at hours that held a cut of over 30 minutes, or cuts for over a quarter of the time, on one of the
    two days before. With a boiler that pauses often, calibrations then wait, perhaps for good. Its
    author calls that intended: a pulse cannot be measured there.

### The number of starts: a trial on 2026-12-30

17. The simulated pump runs as long as heating is called for, also in the restart wait
    (`sim/custom_components/boiler_sim/plant.py:500-501`). A script outside `sim/` brought the
    standing pump about by shutting every opening from 120 s after the burner's stop to the end of
    the wait: in this model the same thing. The rooms' controller was a simple one of our own, which
    divides its command by the share as SmartPI 1.2.1 does. **No plugin code, VT or SmartPI took
    part:** it gives the direction and the size, no proof.
18. The result, three radiators, waits of 10, 14 and 20 minutes, +10 to −10 °C, burner starts a day:

    | VT's threshold | Cases | With the new reason, against today |
    |---|---|---|
    | one room | 54, valves and relays | 0.7 fewer to 1.3 more, of 2 to 81 |
    | two rooms | 9, relays | 1 fewer to 2.3 more, of 2 to 27; the most: from 1.7 to 4 |

    In the cases with the strongest boiler the rooms stayed 2 to 7 °C cold in every run: those say
    nothing. Waiting 120 s instead of 60 s before the sensor turns on changed the starts by about
    one a day at most.
19. The trial did not show the colder rooms of fact 15 (at most 0.03 °C). Its controller's
    feed-forward is nearly right, so its integral has little to do. The author's data weigh more.

### Assumed

- That a pump signal turns on within a minute of the start of heating on every boiler that has one.
- That a boiler burning for heating has its own pump running (R5 leans on it).
- How many boilers in use stop their pump in the wait: not found.

## The rule

- **R1. The pause.** **Gives no heat** is on with the reason `boiler_pause` while all hold: control
  heats (mode `HEATING` or `FALLBACK`), a room is known to call, no hot water running, the flame known
  off, and **Pump running** known off.
- **R2. A wait of 60 s.** The burner and the pump must have been off together for 60 s without a
  break, counted within this heating command. The count starts anew at the command's start, after hot
  water, and whenever either comes on or is not known. This one wait covers a start (fact 11) and a
  brief dropout in either signal.
- **R3. The end.** The sensor turns off at the step that sees the flame or the pump on.
- **R4. Not known is not "off".** Either signal not mapped, not known or stale: no pause, the sensor as
  today. The same where no room is known to call. **Heating active** is never read in the pump's
  place.
- **R5. The pump's signal must have earned belief.** It counts only once it was seen on while the
  burner burned for heating, hot water known to be off, since control last started. It loses belief when
  it reads off for 60 s in such a burn, until it is seen on in one again. This stops a wrong pick (a
  hot-water pump) and a signal stuck at "off". A boiler that heats water but gives no hot-water
  signal may so never earn it: as today.
- **R6. The order.** Everything above it in `no_heat` stays: control off, waiting for data, no room
  calling, handed back, the boiler's fault, hot water; then `boiler_pause`; then "off". While control
  waits for data the last value is kept, a pause included, as for every reason, until the data come
  back or the hand-back.
- **R7. Only told.** The pause goes into the status and nowhere else: not into control's inputs, the
  holds, the limits or any alarm.

What it gives:

| Situation | Sensor |
|---|---|
| The boiler waits, its pump runs on (overrun, or a pump that never stops) | off: the water still warms, and SmartPI's water sensor sees it cool |
| The boiler waits, its pump stands | on, `boiler_pause`, from 60 s after both stopped |
| VT has just called | off for the first 60 s, as VT's delay is no cut |
| VT called while the boiler still waits after the last burn | on after 60 s: it is a pause, though nothing burned in this call |
| The boiler never lights | on after 60 s; the alarm "no sign the boiler heats" at 30 min, as today |
| Hot water with priority | on, `hot_water`, as today; after it 60 s off, then `boiler_pause` if the boiler still waits |
| VT's "off" held (I26), or held through VT's delay (I23) | as today: both end when the flame goes out (fact 6) |
| A relay heats the boiler | the same rule, where the settings read the boiler's flame and pump through another integration; else as today |
| No room calls | off, whatever the boiler does (I13.1) |

"Only once the burner has burned in this call" was considered for the start and left out: with rooms
on relays VT's calls are short, and the boiler often waits through a call's whole beginning. That
heat is missing too.

## The question to the owner

### 🔒 W64-Q1 — for every house, or behind a switch?

**The problem.** The same signal helps one house and harms another, and the plugin cannot tell which
it is in:

- It no longer reads SmartPI (I12), so it does not know its version nor whether it has a water sensor
  (fact 15). Without them, a sensor on in every pause can leave rooms colder than today.
- With a buffer, a low-loss header or a circuit with its own pump, rooms can get heat while the
  boiler's pump stands. The settings do not name them for certain (fact 7).

**Options:**

- **(a) A switch in the settings, off by default:** "Count the boiler's own pauses", in the heating
  signals, shown at the advanced level once the flame and **Pump running** are picked. Its text says
  who should turn it on. Costs one more setting; whoever does not find it stays as today.
- **(b) No switch,** and the reason works only where the plugin can be fairly sure of the
  hydraulics: every circuit straight from the boiler, none with a flow sensor of its own, **Bypass
  or low-loss header** not ticked. It works by itself after the update. But it misses houses with an
  ordinary bypass valve, does not know of a second pump nobody entered, and the rooms of fact 15 get
  colder without anyone having changed anything.
- **(c) A second sensor** beside the first, "pauses included"; each SmartPI thermostat picks the one
  that suits it. No setting, and a choice per room. But there are two nearly equal sensors to confuse, and
  every later reason has to go into both.

**Recommendation: (a).** An update then changes nothing in any house by itself, scope §3, principle
11 is kept, and the plugin does not have to guess what only the user knows.

**The question: (a), (b) or (c)?**

The steps below are written for (a). With (b), W64.3 falls away and R1 takes (b)'s conditions; with
(c), W64.3 becomes the second entity.

## Settled here

From the code and the sources; the owner may overrule each.

- **W64-D1 The wait is 60 s,** a fixed value. A sensor that comes a little late only makes SmartPI
  add less, the safe side; 120 s gained nothing in the trial. Provisional, as no source names a
  number.
- **W64-D2 No condition on the hydraulics in the code** under (a). The switch's text and the guide say
  to leave it off with a buffer, a low-loss header or a circuit with its own pump. In a house with
  radiators straight from the boiler and a floor with its own pump, the user may turn it on and leave
  the sensor out of the floor's thermostats in SmartPI.
- **W64-D3 The names.** The reason `boiler_pause`; the setting `count_pauses`, a yes or no in the
  boiler's section.

  | | English | Polish |
  |---|---|---|
  | the reason | The boiler pauses by itself, its pump stands | Kocioł sam robi przerwę, jego pompa stoi |
  | the setting | Count the boiler's own pauses | Licz przerwy, które kocioł robi sam |
  | its text | Also turns “Gives no heat” on while the boiler pauses by itself and its pump stands. For SmartPI 1.2.1 with its water sensor; without it rooms may get colder. Off with a buffer, a low-loss header or a circuit with its own pump. | Włącza „Nie daje ciepła” także, gdy kocioł sam robi przerwę i jego pompa stoi. Dla SmartPI 1.2.1 z czujnikiem wody; bez niego pokoje mogą być chłodniejsze. Nie włączaj przy buforze, sprzęgle ani obiegu z własną pompą. |

- **W64-D4 A pump signal from the boiler's power needs no code**, only a recipe in the guide (next
  section).

## Boilers that report no pump: the boiler's power

**Pump running** takes any binary sensor, so a **Threshold** helper on the power of a metering plug
already serves: "upper limit" between the power with everything still and the power with the pump
alone. Checked:

- The setting **Boiler power** takes a power sensor, but only for a relay (`config_flow.py`,
  `signal_shown`), and does not stand for the pump. The helper is needed.
- The helper turns "unknown" with the plug's reading (`threshold/binary_sensor.py`): the pause ends.
- It earns no age limit: each write carries the new power, so none repeats an unchanged value. A
  steady standby power is therefore never taken for stale. But a plug that hangs without becoming
  unavailable is not noticed either; R5 catches it at the next burn if it hangs at "off".
- A **Template** helper works as well and can add a delay; it too writes only on a change.
- Once picked, the same signal is also read by: the low-flow warning (on from then; it then takes
  the pump before **Heating active**), the drawing (water moves as the signal says), and the pressure's trend
  (moments with the pump still or running kept apart). "Heat now" (`core/heat.py`) does not read it.
  A wrong threshold is wrong in all of them.

**The pitfalls the guide names:**

- **The fan or the electronics take power with the pump off:** the helper then shows the pump on. The
  sensor only comes later, or never: as today. The safe side.
- **A limit set too high** misses a pump running slowly after a burn, and the sensor turns on while
  warm water still moves. In doubt set it lower. Modern pumps slow down and draw little: where the
  pump's least power is close to standby, this way does not work.
- **Hot water:** the same pump or another also runs then. The rule does not judge during hot water,
  so the hot-water signal must be picked on a boiler that heats it.
- **Frost protection** and a pump exercised on a schedule run the pump with no call: no effect on
  this sensor, but water shown moving, and a low-flow warning if every valve is closed.
- **Another device on the same socket,** a circuit's pump say, spoils the reading.
- **Never switch the boiler off by the plug:** it would cut the overrun and the frost protection. Only
  where the boiler has a plug by its maker's design; lock the plug's switch.
- The guide gives the way to find the limit (look at the power history in each state), never a value.

This does the first part of W10 (the boiler's power picked as the pump's signal) for this purpose;
W10's counts and W24's readings stay theirs.

## Beside the other items

**W64 needs none of them.** The pump's signal, its reading and the sensor exist today. Later, each
must keep the sensor true:

| Item | What it must do |
|---|---|
| W61 (too few valves open), W4 (a least pause) | The plugin itself then holds the boiler off while VT calls: a reason of its own for each, before `vt_not_calling`, on at once and whatever this switch says. `boiler_pause` cannot stand beside them, as control does not heat then; the 60 s begin after the hold |
| W2 (a least burn) | Nothing: the burner burns. A burn kept after the rooms stop calling is "off", as today |
| W9 (a valve open until the pump stops) | Nothing in the sensor. It reads the same pump signal and should use R5's belief too |
| All of them | Count, in their simulator runs, with SmartPI opening the valves further after pauses under 30 minutes |

## Steps

One agent a step; core first.

- **W64.0 🔒 The owner's answer to W64-Q1 and his yes to the plan.**
- **W64.1 The rule** (coder). A new pure module `core/boiler_pause.py`: the inputs of one step (heating
  commanded, a room calling, flame, pump, hot water), a small state (since when both are off; the
  pump believed; since when it reads off in a burn), and one function giving the new state, in the manner of
  `core/heat_sign.py`. A start later than now (the clock set back) counts from now. `NoHeatReason`
  gets `BOILER_PAUSE`; `no_heat` gets `boiler_pause: bool = False` at R6's place, counted only with
  `rooms_calling is True`.
- **W64.2 The control unit** (coder). `control.py`: the state followed at every step beside
  `_follow_heat_sign`, from the same commanded, hot water and freshness limits; its result handed to
  `no_heat` only with the switch on. Cleared when control is switched off or the unit stops; kept in
  memory only.
- **W64.3 The switch** (coder). `Boiler.count_pauses` (`core/installation.py`), read as `bypass` is
  (`config.py`), asked beside it (`config_flow.py`: `heating_fields`, the field, its default "off",
  the save, the settings' list). Shown at the advanced level with the flame and **Pump running** picked;
  a stored "on" stays shown so that it can be turned off. No migration: missing means off.
- **W64.4 The assistants' tools** (coder). `llm.py`, in the answer on control: whether the sensor is on,
  its reason and the reason's text. That file is being changed by other work now: take the newest
  `qas` first.
- **W64.5 The simulator and J4** (coder for `sim/`; main session for `devenv/j4/`). `BoilerProfile`
  gets a test-only option, off by default: the pump stands in the restart wait once its overrun after
  the burner's stop is over. The simulator's action `set_lockout` gets an optional field for it. Then
  the J4 scenario below.
- **W64.6 The number of starts, on the real rule** (coder; main session). The trial's set again as
  tests in `tests/sim/`, small: the plugin's own control loop and `boiler_pause`, waits of 10 and 20
  minutes, valves and relays (VT at one room and at two), +10 and −10 °C, the switch off and on, with
  a room controller that divides by the share.
  **What stops the work:** in any case with rooms within 1 °C of their setpoints, both over 10 %
  more starts and over 5 more a day; or the sensor on while the simulated pump runs, but for one
  step at the pause's end. Then the pull request waits and the owner is asked.
- **W64.7 The tests** (test writer, beside W64.1 to W64.5), below.
- **W64.8 The critique** (code critic), its fixes.
- **W64.9 The documents** (docs writer, docs critic), below.
- **W64.10 The small local tests once, then one pull request into `qas`** (main session). Its title and
  text name no release.

## Tests

### The rule (`tests/core/test_boiler_pause.py`, `tests/core/test_boiler_call.py`)

**Positive:** both off for 60 s in a heating command with a room calling: on, `boiler_pause`; at 59 s
off. Off at the step that sees the flame, and at the one that sees the pump. A second pause in the
same call. `FALLBACK` as `HEATING`. A call that begins inside the boiler's wait: on after 60 s with no
burn in it. The boiler that never lights: on after 60 s, and still at 30 min beside the alarm.

**Negative, at every input:**

- **The flame:** not mapped, unavailable, stale, on: never a pause.
- **The pump:** not mapped, unavailable, stale, on: never a pause; **Heating active** off beside it
  changes nothing. Never seen on in a burn: never a pause. On only during hot water: not believed. Off
  for 60 s in a burn: belief lost, and won back at the next "on" in a burn. Stuck "off", stuck "on".
- **Hot water:** running (with priority `hot_water`; without it, off); not known while the burner burns: no
  belief from that burn; the wait anew after it.
- **The rooms:** none calling, none known: off.
- **Blinks:** either signal on for one step in the middle: the wait anew; a dropout of 50 s: never on.
- **Mixed-up:** the pump on with the flame off, and the reverse, for hours: never a pause. The flame's
  and the pump's entities swapped: no pause while either is on.
- **The clock** set back in the wait or in a pause: the wait anew from that step, no error.
- **Every mode and reason:** `boiler_pause` never hides a fault, a hand-back, the cut-off or VT not
  calling, and never comes with control off. Waiting for data and a start keep the last value.

### At control's level (`tests/integration/`)

**This change writes nothing, and the tests prove it:** the same run of a boiler that burns, pauses with
its pump standing, and burns again, made with the switch off, with it on, and with it on and the pump's signal
lost, stale or stuck. All give the **same list of service calls at the same times**, the same mode,
reasons, setpoint, heat call and alarms. Only **Gives no heat** differs. On the gateway's path and on a
relay's. Besides:

- the sensor's state and `reason` through the run; unavailable while control is off;
- a Threshold helper of Home Assistant on a power sensor as the pump: the run above; the power
  unavailable, "unknown", text, and steady for hours;
- a restart in a pause: the sensor unknown until the start is over, then off until a burn has shown the
  pump on;
- a real VT with its activation delay, then a pause (`test_vendor.py`): off in the delay.

### The switch, the texts, the tools

- The form: shown and hidden as W64.3 says; saved on and off; a stored value that is no yes or no is
  shown to be fixed, as `bypass`; options from before the update read as off; signals removed later
  leave a stored "on" with no effect. `config_flow.py` stays at 100 %.
- `test_translations.py`, `test_settings_texts.py`, `test_e2e_fixtures.py` (the settings' answers).
- `test_llm.py`: the sensor on with its reason and text, off, unknown.
- The simulator: the option off changes no figure; on, the pump stands only in the wait after its overrun.

### J4

- **Today no scenario can bring the pause about:** the simulated pump runs through the boiler's wait
  (fact 17). W64.5 adds what is missing.
- **V13 (new), the boiler's own pause,** on the gateway: rooms calling, control on, the burner seen burning
  with the pump on; the wait set to 10 minutes with the pump standing in it; a short hot-water draw, whose end
  starts the wait. Expected: `hot_water` in the draw; off while the pump runs or the 60 s last; on,
  `boiler_pause`, at most 90 s after the pump stops; off once pump or burner is back; heating never
  switched off, and the setpoint repeated as before. The same again with the switch off: never
  `boiler_pause`. Everything put back at the end. `NotRun` where the pump never stood.
- **Scenarios that expect "off" while control heats,** or read the sensor: V2, V3, V10
  (`vt_boiler.py`), D8, F1 (`run.py`), B3 (`restart.py`), OC1 (`cutoff.py`). Their checks stay: the
  switch is off by default and the simulator's new option too.
- **To repeat after the deploy:** V13; D8 (the draw's end and "heat again"); V3 (the start). The runner's
  files change, so the instance is deployed again first.

## The documents (English and Polish)

- **User guide:** "Gives no heat": the new reason; when to turn the switch on and when not; the limit with
  SmartPI before 1.2.1 or without its water sensor; calibrations that wait where the boiler pauses
  often; not beside the learning automation for SmartPI 0.6. The sentence that the sensor "stays off
  … while the burner pauses on its own" is put right. **Pump running** and the new setting in the
  settings' part; the recipe for a boiler that reports no pump, with its pitfalls. The template for
  monitoring only gets the pause as an optional line.
- **`scope.md`** (§3's list of the sensor's reasons, the boiler settings), **`technical.md`** ("Gives no
  heat", the new module), the assistants' tools where they are described.
- **`literature.md`:** the pump modes beside Vaillant's d.02; SmartPI's issue 51. Both sources are
  already kept.
- **`CHANGELOG.md`,** `[Unreleased]`: what it does, for whom, off by default. **The board,** and
  `plan-0.3.md` where W64 is described.

## Out of scope

- Rooms above their setpoints, and anything in SmartPI (the owner's words).
- Guessing the pause from the water's temperature, the burner alone or a fixed overrun time.
- A signal per room or per circuit (W21's second part).
- W61, W2, W4, W9, W10, W24: only named here.
- Auto-TPI: it has no input for a pause (`plan-0.3.md`, W61).
- Making the boiler pause less often, or keeping its pump running: the boiler's own settings.
