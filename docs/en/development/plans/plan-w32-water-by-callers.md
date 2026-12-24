# Plan W32 — The water follows the emitters that call, in any layout

Status: where this item stands is on [the board](../plan.md). This text is **preliminary**: see
"Start here".

Plainly: a floor needs cooler water than radiators. Today, in most houses, the boiler gives the
radiators' water even when only the floor heats. This plan makes the boiler give the water of those
who really need heat now: the floor's while only the floor does, the radiators' as soon as a
radiator room does. It covers every way radiators and floors can be connected to one boiler.

## Start here

The order of work (the owner, 2026-12-24):

1. This preliminary plan.
2. 🔒 The owner's preliminary confirmation.
3. Only then the plan's critic, and a separate check of **every element of the plan** against
   scientific publications and makers' manuals ("To check in publications", below) — not only the
   open decisions. An earlier decision of the owner that a publication contradicts is reported to
   the owner, never changed by the check.
4. The plan corrected.
5. 🔒 The owner's approval. Only what the sources and the critic left open is put to the owner.
6. The code, one pull request per step ("Steps").

No critic and no check starts before the owner's word in 2.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md), section C, W32 (the owner, 2026-12-16): while only the
  low-temperature emitters call, the boiler gives the water they need; as soon as a room of the
  higher group calls, the water rises; in every layout, with mixing valves and without.
- 2026-12-24: this item is chosen for 0.3 in place of the earlier scope. **All layouts are in it.**
  They are ordered into steps; none is dropped or put off. Where a layout lacks facts, its step
  begins with finding them.
- 2026-12-24: today's thresholds for calling the boiler are not built on; they change with VTherm
  Fine-Grained Demand (FGD). A floor alone is assumed to be able to call the boiler.
- It replaces the simplification of 2026-12-09, "a curve per circuit, no switching between emitter
  types inside one circuit" (`research/2026-12-09-lit-0.3/f-floor-curve.md`, git-ignored).

Standing decisions this plan keeps: no swinging water; the highest claim sets the boiler's water;
the 5 K mixing margin (all I28, [`plan-i28-mixing-control.md`](plan-i28-mixing-control.md)); a fixed
valve sets no lower bound (2026-10-14); the curve's fixed 20 °C reference (2026-12-08); one
effective outdoor temperature for the house; scope §3, principles 11 to 14.

## Two questions, kept apart

- **Does the house need heat?** VT's central boiler decides now, FGD later. Smart Boiler follows the
  helper as today (principle 12). Nothing here changes that.
- **How warm is the water?** This item's only question. Its rule never starts or stops heating. It
  reads only what `vtherm_api` gives of each room, so it works the same with FGD and without it.

ASHRAE Guideline 36 keeps the same two apart, on the same valve: a *plant request* from 95 % open
until under 10 %, and a *hot-water reset request*, for warmer water, from 95 % until under 85 %
(Addendum h to the 2021 edition, §5.6.8.3 and §5.6.8.4).

*Note, nothing built for it:* FGD keeps each room's request for heat, with hysteresis. That is "this
room wants heat". Whether a room needs its **warmer** water stays Smart Boiler's own. If FGD
published its request, it could one day stand where this rule reads "the room calls".

## Facts

Verified on `qas` eeacfb13 by reading the code (paths under
`custom_components/vtherm_smart_boiler/`); nothing was reproduced by a test.

1. **Claims exist only beside a mixing valve the plugin runs.** Without one the main curve always
   applies (`core/controller.py:1512-1529`, `_claims`). Even there, a room on any other circuit, or
   on none, claims the curve (`:1415-1420`, `_mixing_only`).
2. **A circuit run by other automation only raises the water** to its need (`:1119`). While only it
   asks, the main curve still applies.
3. **A room calls when its valve is open at all**, or VT says a device is active, or its duty is
   above 0 (`core/demand.py`, `zone_wants_heat`). A valve that a PI controller holds a few percent
   open calls almost without a break. The rule would then do little; I28 has this weakness today.
4. A claim holds 30 minutes after the last call, or two of the slowest room's VT cycles (`:283-284`,
   `:1461`). A room not known claims the curve, never a mixed circuit (`:1433-1458`). Claims are not
   stored across a restart; "Stopped", a fault and the outdoor cut-off clear them.
5. **What the plugin knows of a room's effort**: the duty or opening VT applied, 0 to 1
   (`vtherm_link.py`, `_applied`; `ZoneState.demand`, `core/readings.py`). A TPI duty is already a
   mean over its cycle. VT maps it to the valve's own lowest and highest opening afterwards
   (VT 13.0.0, `underlyings.py`, `_get_controlled_percent`), so VT's minimum opening is not in it
   (read, not traced through every thermostat type). A room with several valves shows the last one
   VT reported.
6. The emitter of every room is known, with one circuit too: radiator, underfloor or convector
   (`core/installation.py`). One room has one emitter per circuit.
7. The main curve is one slope and one shift; a mixed circuit has its own, set on the Smart Boiler
   page. Defaults: 0.5 where all rooms are underfloor, else 1.2 (`core/curve.py`).
8. The lowest of the highest temperatures of all circuits fed straight caps the boiler's water
   (`control_config.py:2338`), already for several such circuits. An unmixed floor without a highest
   water blocks control.
9. More than one circuit fed straight, or any the boiler mixes, blocks control
   (`control_config.py:3304-3322`) — not on the relay path, which has blockers of its own.
10. **SmartPI 1.2.0 with its hot-water option** divides its command by the emitter's output at the
    measured water, and skips part of its learning while the water is under 4 K above the room
    (`documentation/en/vtherm_smartpi.md`, "Hot-water heating"). So cooler water opens its valves
    wider, by design. Without a sensor its option suits only water that follows the outdoors.
11. **A second setpoint on an OpenTherm gateway:** `C2`, from 8 °C up, lapses unless repeated within
    a minute; `H2` is its enable bit, 1 at first
    ([otgw.tclcode.com](https://otgw.tclcode.com/firmware.html)). Its details, with those of every
    other path, are in "How it is carried out, by write path".
12. **ESPHome** has the number `t_set_ch2`, the switch `ch2_active` and the sensor `ch2_present`
    (`research/diy/esphome-opentherm/schema.py`).
13. **EMS-ESP**: a mixer module's set flow temperature is writable, in the released 3.8.6 too
    (`src/devices/mixer.cpp`, read online). How long it holds, and whether the room controller
    writes over it, it does not say.
14. The plugin writes and reads back only the first circuit (`transport/writers.py`,
    `core/signals.py`).

**What stays assumed** is listed once, at the end of "How it is carried out, by write path".

## The layouts

"Main" is the higher-temperature group, on the main curve. "Cooler" is the group that manages with
less: a floor, or any room the user puts there.

| # | Layout | Today | What changes | What protects the floor |
|---|---|---|---|---|
| 1 | Radiators and a floor on one circuit, no mixing valve | the main curve always | a second curve on that circuit, the cooler group's; its water while only that group needs heat | the circuit's highest water caps **all** the water, always, as today; above 55 °C confirmed (I22.18) |
| 1b | As 1, the floor loop behind a return limiter (RTL) valve | as 1 | as 1 | as 1; the limiter stays the installation's |
| 2 | Two or more circuits fed straight, own pumps or zone valves | control refused | allowed; each circuit its own curve; the highest claim sets the water | the lowest of their highest temperatures caps all the water, whichever calls (decision E) |
| 3 | A floor behind a mixing valve the plugin runs (I28) | the highest claim, by "any valve open" | the same claims, by real need | I28, W41 and W42, unchanged |
| 4 | A floor behind a fixed thermostatic valve | the main curve always | while only it needs heat: its setting + 5 K, never above the main curve | the valve, as today; no lower bound added |
| 5 | A circuit run by other automation (a mixer, a pump) | the main curve, raised to its need | while only it asks: its need, nothing added; its need not known: the main curve | its own controller, as today |
| 6 | A circuit the boiler mixes: OpenTherm CH2, EMS-ESP HC2 to HC4 | control refused | a second setpoint, from that circuit's curve; the first from the claims of the others | that circuit's highest water caps its setpoint; the boiler's mixer; the floor's own limiter confirmed, as for I28 |
| 7 | All circuits behind mixing valves | the highest claim | as 3 | as 3 |
| 8 | The relay (on/off boiler) | no water temperature is set | nothing: there is no water to choose; the setting is not offered | the boiler's own dial, as today |

- **Other low-temperature emitters** (radiators sized for cool water, fan convectors): the user puts
  the room in the cooler group. A towel rail needs hot water: the main group, unless the user says
  otherwise.
- **A room fed by two circuits** (I8.8b) calls through both: VT does not say which device heats. Its
  need is judged for the warmer circuit.
- **A radiator and a floor loop as two thermostats in one room**: each is judged alone. The guide
  says to set the radiator's a little lower, so it helps only when the floor cannot.
- **One thermostat over both, on one circuit**: the main group, until the user says otherwise.

## The rule

Each group or circuit has its own water now (its curve, its fixed value or its need) and may
**claim** it. The boiler gets the highest water claimed, within the limits, as I28 does.

- Among the groups that call, one that is **not** the coolest claims its water only while a room of
  it *really needs* it (decision A).
- The coolest group that calls always claims its own. So a small call that stands alone keeps its
  own water: radiators a few percent open with no floor calling get the main curve.
- No group known to call, every room unknown, or anything not told: the main curve.
- A cooler group's water is never above the main curve's. In a house controlled today, no room ever
  gets hotter water than now.

## Decisions — all to be settled in step 3

None is a question to the owner now. Each gives the problem, the options, my recommendation, what
sources say, and what the check looks for.

### A. When does a group really need its water?

A valve opened by a few percent is almost always there (fact 3). But cooler water makes the
radiators' valves open wider. If that alone counts as need, the water swings for ever: cool water,
wide valves, hot water, narrow valves, cool water. SmartPI's option does it strongest (fact 10).

- **(a) Any open valve**, as today. Never too cool; mostly without effect.
- **(b) Real need — recommended.** Two questions, by which water runs now:
  - *Cooler water runs:* a room needs its own water at once when it is 0.5 K or more below its
    setpoint; when it has been 0.3 K below for an hour; or when its mean opening over a whole VT
    cycle is 80 % or more, so the cooler water no longer suffices.
  - *Its own water runs:* the room goes on needing it until its opening, **worked out for the cooler
    water**, has been under 60 % for the whole hold, and the room was not short in it. Worked out:
    opening × ((own water − room) ÷ (cooler water − room)) to the power 1.3.
  - Example: 45 °C for the radiators, 30 °C for the floor, a room at 20 °C. The factor is 3.3. A
    radiator at 10 % would stand at about 33 % on the floor's water: it does not need more. At 25 %
    it would stand at over 80 %: it does.
- **(c) Real need, by one fixed pair of openings** for both waters. Simpler, but one pair cannot be
  right for both: any "off" level times that factor above the "on" level swings without end.

With (b), always on the warmer side:

- a room not known, one whose thermometer is not trusted, and a calling thermostat that tells no
  opening or duty, count as needing;
- no "need ended" before a full window of readings, so after a restart the water starts warm;
- a cooler water less than 5 K above the room serves no radiator: any call there is a need;
- a raised setpoint is a shortfall, so it acts at once; a room VT turned off for a window does not
  call, and back below its setpoint after airing it needs its water;
- hot water with priority, or no heat flowing: the openings of that time are not averaged, and no
  need ends in it.

*Sources so far.* Guideline 36: 95 % until under 85 %, or a supply temperature far short (above).
Heeb 2021 (thesis, full text): warmer water when both valves are 80 % open **and** the room is
short, cooler below 80 %; about 30 minutes for the valves to settle; some thermostats passed 80 %
only at 1.5 K short, so opening alone is not enough. Boegli 2022: valve opening "reflects the actual
heating needs"; about 15 % saved in one building. EN 442: the exponent 1.3.

*The weak point:* the example takes heat as proportional to opening. A real radiator valve may give
much of its heat at a small opening. The water would then fall too soon, the room would call it
back, and it would swing. The shortfall rule keeps the room warm; C's (c) stops the swing.

*The check looks for:* any controller that drops to a lower group's water, and by what sign; how
much heat a valve gives at 5 to 30 % open; numbers for a shortfall and its time. A source showing
swings at such a gap, or a better pair, changes the numbers. One showing that openings cannot be
trusted would leave only the shortfall.

### B. Where each group's water comes from

- **(a) Two groups per straight circuit, "main" and "cooler" — recommended.** The cooler one has a
  slope and shift of its own, set on the page beside the main curve, as a mixed circuit's. Floors
  start in the cooler group, all else in the main; the user can move a room. Start: slope 0.5, shift
  0. A second straight circuit, or one the boiler mixes, has its own curve in the same way. A fixed
  valve needs no curve (layout 4).
- (b) A curve per emitter type, three per circuit. More to set, no known gain.
- (c) A curve per room. Beyond any maker's controller.

**Existing houses:** nothing gets colder without the user's knowledge. One setting, "The water
follows the rooms that need it", is **off** for everyone until an administrator turns it on, on the
page, seeing both curves (principle 11). Off, control decides exactly as today, for I28's houses
too; in layouts 2 and 6, refused until now, the first setpoint then follows the highest curve of the
straight circuits whoever calls. (The other options: on for new set-ups only, or on for all.)

*Sources so far:* makers give each circuit a curve and take the highest request (Siemens LMS14,
Buderus 4321, Viessmann, Kromschröder E8; [literature](../../specification/literature.md)).
*The check looks for:* start slopes for floors and low-temperature radiators; any maker with two
curves on **one** unmixed circuit; whether setting + 5 K is right for a self-acting valve.

### C. The rise and the fall

- **(a) As I28:** up at once, at the ramp's 1 K a minute; down only when the need has been over for
  the hold (30 minutes, or two of the slowest room's cycles), at the same ramp.
- (b) A slower fall near the cooler water (W12 in `plan-0.3.md`), if (a) stops the boiler too often.
- **(c) As (a), with a longer hold after a fall that did not last — recommended:** need back within
  2 hours of a fall doubles the next hold, up to 4 hours; a fall that lasts sets it back. A swing
  then dies out by itself, on the warm side.

**How the fall is written.** The water in the pipes is warmer than the new setpoint, so the burner
may stop. Three ways:

- **The ramp, 1 K a minute — recommended**, as a falling curve is followed today (scope S-23).
  Nothing new to build. If the water cools faster than the ramp, the burner may start again on the
  way down and stop once more.
- One step to the cooler water: one sure stop, then a long pause.
- A setpoint kept just under the measured flow, so that the burner turns down instead of stopping.
  It needs a flow reading, and the boiler's own switch-off difference, which no path tells.

A wait before the fall is the hold itself. *Sources so far:* no maker gives a reason for a slow
fall; no published rate was found (`research/2026-12-09-lit-0.3/d-water.md`). That note advises
steps smaller than the boiler's switch-off difference. W32.2 runs the ramp against the step.
*The check looks for:* a fall's rate against that difference; an off-delay for a circuit's request
longer or shorter than 30 minutes.

### D. Short burns while only the floor heats

A floor takes little heat, and cool water leaves less room above the setpoint. A boiler above its
least output then starts often. Warmer water does not surely help: earlier simulations of this
plugin showed **more** starts with it (`research/2026-11-26-lit-water.md`, git-ignored).

- **(a) A brake back to today's rule — recommended.** It counts burner starts for heating while the
  cooler water runs. More than 6 an hour over 3 such hours, with a median burn under 10 minutes,
  **and** more than 1.10 times the starts an hour under the warmer water in the last 7 days: the
  cooler water is not used for 24 hours. Three times in 7 days: off until the user resets it, with a
  notice. It moves only between this feature and today's behaviour, never beyond (principle 13), and
  never holds the burner. Without a flame signal, or without enough hours of warmer water to compare
  with, it does not act, and the page says so.
  **It also acts when the boiler does not light for the cooler water:** the cooler group calls, and
  for an hour the flame is off while the flow is over 5 K below the setpoint, hot water aside. Some
  boilers refuse a low setpoint and tell nobody; without this the floor would be colder than today.
- (b) Raise the cooler water in small steps. More learning, no proof it helps.
- (c) Count and tell only.

Principle 14 allows a few starts an hour; the brake acts only where the feature makes them worse.
*Sources so far:* HEM-VAL-05, below its least output a boiler cycles; Vaillant ecoTEC, the restart
lockout is **longer** at a low target (25 minutes at 30 °C against 1 at 75 °C, at a 30-minute
setting), so starts fall but pauses grow; 6 cycles an hour (Honeywell, BRE).
*The check looks for:* starts against water temperature at the same load; whether a long lockout
leaves a floor short.

### E. The floor's protection

- **(a) Nothing weaker than today — recommended.** Straight circuits: the lowest of their highest
  temperatures caps the water always, also while only radiators call, because VT may open the
  floor's valve at any moment and hot water stands in the boiler. Where that keeps the radiators too
  cool, the form says so and names the ways out: a mixing or a fixed valve for the floor.
- (b) The cap lifted while the floor's pump or zone valve reads closed, from an entity the user
  picks. Hotter radiators, but the floor then rests on a reading.
- (c) As (b), and only with the floor's own limiter confirmed.

*Sources so far:* EN 1264-4 §4.2.2.5.1, a limiter that is independent of the control; DIN 18560-2,
55 °C at the elements in cement and calcium-sulphate screeds; EN 1264, 29 °C at the surface.
*The check looks for:* what the standard asks of an unmixed floor; what makers ask with zone valves.

### F. What the rooms' controllers see

The same opening gives less heat on cooler water. SmartPI with a water sensor corrects for it, and
opens wider. Without one, its model sees a weaker room. A TPI room settles a little further below
its setpoint, up to the limits in A. Options: **(a) say it in the guide and measure it in the
simulator — recommended:** SmartPI with its hot-water option and the sensor of the circuit's own
flow; (b) offer the setting only where no room of the main group runs SmartPI without a sensor (the
plugin reads nothing of SmartPI, I12, so it cannot know). *The check looks for:* the effect of a
step in supply temperature on TPI and PI room control.

### G. Everything else that can happen

| Situation | What the water does |
|---|---|
| Restart | the command kept through the recognition period, as today; then the main curve until a full window is known |
| Settings saved or reloaded | as a restart |
| Lost link, hand-back, control off, "Stopped", a boiler fault, the outdoor cut-off holding | as today; every claim is cleared, and heating again starts warm |
| VT's decision, or every room, unknown | as today; the main curve while anything asks |
| No outdoor temperature | every curve at its design point, as today (W40's stand-ins first) |
| A mixed circuit closed for safety | claims nothing; the others by the rule; W41's hold still caps the water |
| A failed write or a clip | as today's guards; a rise that cannot go out is tried again |
| The lowest water temperature above the cooler curve | the lowest holds; the form says how much of the feature is left |

*The check looks for:* what makers' controllers do with a circuit's request after a restart and on a
lost room signal.

### H. What the user sees

**Recommended (a):** Control state tells each group's water, whether it calls, whether it needs it
and why ("a room is short", "valves wide open", "not known", "held"), and which one sets the water.
The page draws each curve, the one in force marked, with one sentence: "Water for the floor: no
radiator room needs more." The journal notes each change of the group in force and each act of the
brake. Diagnostics and the AI assistants' tools carry the same. The form tells the risks: rooms a
little cooler for a time, a slower warm-up by the ramp, maybe more starts. (b) Control state only.
No publication settles this; it is checked against principle 11.

### I. Proof before a real boiler

The simulator first, then J4 on the test Home Assistant, then the owner's boiler on the owner's
word. Layouts 1 to 6; rooms by TPI, by a PI controller that holds valves slightly open, and by one
that also corrects for the water; −5, +3 and +8 °C with a daily swing; a small and a large boiler.
Measured against today's rule: kelvin-hours each room is short, starts an hour, median burn, mean
water, return temperature, hours on each water, changes of water a day. **Pass, provisional:**

- no room's mean more than 0.3 K below its mean under today's rule; no room short by over 0.5 K
  longer than the ramp and the hold explain;
- starts at most 1.10 times today's, or at most 6 an hour with a median burn of 10 minutes or more
  (J4's criterion, scope §7);
- at a steady outdoor temperature and unchanged setpoints, no repeating swing of the water;
- a mean water lower than today's in every layout that has a cooler group, or that layout is not
  worth it and goes back to the owner.

The simulator takes heat as proportional to opening (`boiler_sim/plant.py`); a real valve is not. So
every run is repeated with a curved valve.

### J. A measurement on real data before the numbers are fixed

A general method; no house's figures are written here or into the code. From the plugin's own
history of its rooms (eight days; the recorder for longer), over the hours the boiler heated and hot
water did not, count the share in which every main-group room was closed, open under 5, 10 and 20 %,
or short by 0.3 and 0.5 K; and, with both curves, the share in which rule (b) would have chosen the
cooler water, and the changes of water a day. Under 10 % of hours by (b): the feature gives that
house little, and it is said so. *The check looks for:* published distributions of radiator valve
openings under PI control.

### K. Layout 6: what the first setpoint says while only the boiler-mixed circuit calls

The OpenTherm specification gives both setpoints but not how a boiler joins them. A boiler may light
only for the first.

- **(a) Each circuit its own — recommended:** the first circuit off, the second on with its own
  water. It follows the specification's meaning of the bits.
- (b) The first setpoint carries the higher of the two, both circuits on. It lights a boiler that
  heeds only the first, but may run the first circuit's pump: warm water where nobody asked.
- (c) As (a), with (b) as a setting for a boiler shown to need it. More to explain, and a wrong
  answer warms radiators, not the floor.

The plugin never tries out by itself which one works. *The check looks for:* boiler manuals that
offer circuit 2 over OpenTherm, and what they do with circuit 1 off.

## How it is carried out, by write path

Marks: **[V]** verified in the source named, **[A]** assumed. Sources, once: *spec*, the OpenTherm
protocol specification 2.2; *OTGW*, the gateway's
[firmware](https://otgw.tclcode.com/firmware.html) and
[stand-alone](https://otgw.tclcode.com/standalone.html) pages; *PIC*, the source of the gateway's
firmware 6.6 (`research/diy/otgw-pic/`, facts only); *HA*, `opentherm_gw` in Home Assistant
2026.11.3 with pyotgw 2.2.3.

### OpenTherm, one setpoint: layouts 1 to 5 and 7

These layouts need only today's setpoint, ID 1 (`CS`). It moves between the groups' waters; nothing
new is sent.

| Layout | `CS` while only the cooler group needs heat | `CS` otherwise |
|---|---|---|
| 1, 1b | the cooler curve | the main curve |
| 2 | the cooler circuit's own curve | the highest claim |
| 3, 7 | the mixed circuit's target + 5 K | the highest claim |
| 4 | the valve's setting + 5 K, at most the main curve | the main curve |
| 5 | that circuit's need | the main curve, or the need where higher |

- **Heating stays enabled.** `CH=1` for as long as the house needs heat; a change of water never
  touches it. With `CH=0` the boiler has no heating request, whatever the setpoint **[V, spec
  §5.3.1]**.
- **How often:** every 30 s, as today; the gateway drops `CS` after a minute **[V, OTGW]**.
- **Read back:** `TSet`. It shows what the gateway sends, **not** that the boiler agrees **[V,
  `research/2026-09-24-write-paths-f1-f6.md`]**. The boiler's answer is seen only in the flow
  temperature, the flame and the modulation.
- **Handed back:** as today: the lowest water, `CH=1`, `CS=0`, until the read-back shows it.

**What the boiler does as the setpoint falls below the measured flow.**

1. It turns down, then stops the burner some kelvin above the setpoint; 2 K on one test boiler, 6 K
   its default **[V for that boiler, HEM-VAL-05]**.
2. The pump runs on, as heating is still enabled **[V in every report found,
   `research/2026-09-27-q3-2-low-setpoint-and-pump.md`]**. That is wanted: the warm water goes into
   the rooms.
3. Its own wait begins, and it is longer at a low target: 16.5 minutes at 30 °C by default on one
   boiler, 25 at the longest setting **[V, Vaillant ecoTEC plus, d.02]**.
4. If the radiators need their water inside that wait, the setpoint rises at once but the burner may
   not. Whether a higher setpoint shortens a running wait is **[A]**: no. This is one more reason
   for A's early signs and C's long hold.

**A setpoint too low for the boiler.** In mild weather the cooler curve may ask 25 to 30 °C. Some
boilers then do not light, or light and stop at once; one maker's lowest is 30 °C **[V, the same
note]**. No OpenTherm message tells the lowest heating setpoint: ID 49 bounds the *highest heating
setpoint*, ID 48 the hot water's, and ID 57 is the highest itself **[V, spec]**. So:

- the user's lowest water temperature stays the floor of every curve; the form asks for the boiler's
  own lowest from its manual, and says why it matters more with this item on;
- a boiler that does not light for the cooler water is caught by the brake (decision D).

**A changed value** is judged by today's four classes (scope §3, principle 11; `core/guards.py`):

| What the read-back shows | Class | What the plugin does |
|---|---|---|
| The old value | lost | sends again |
| Never ours, from the first sends | ignored | stops writing it, says so |
| One same lower value for several sent ones | clipped | accepts it, shows the limit |
| Another value, moving by itself | another controller | writes once more, then blocks and hands back |

Two waters give the second class more to compare, not a new rule. A clip **upwards**, a boiler that
holds 30 °C when sent 25, is not a class today **[A: seen only where a path reads the boiler's own
value]**. W32.2 adds it as a clip: accepted, shown, never above the floor's highest water.

### OpenTherm, two setpoints: layout 6

ID 1 stays for the straight circuits; ID 8 (`C2`) is the boiler-mixed circuit's. ID 0 has an enable
bit for each, 0 for circuit 1 (`CH`) and 4 for circuit 2 (`H2`) **[V, spec]**. By K (a):

| Who calls | `CS` | `CH` | `C2` | `H2` |
|---|---|---|---|---|
| only the straight circuits | their claim | 1 | the lowest water | 0 |
| only circuit 2 (the floor) | the lowest water | 0 | its curve | 1 |
| both | their claim | 1 | its curve | 1 |
| none | the lowest water | 0 | the lowest water | 0 |

"The lowest water" is never under 8 °C: below it the gateway's one-minute lapse does not work, and
the value would stay for ever **[V, PIC]**.

**Is there a second circuit?** Three signs, in this order, each needed for the next:

1. Before anything is written: ID 3 says "CH2 present" **[V, spec]**. "No", or not readable: a
   blocker with a clear message.
2. `H2=0`, then `C2` with the circuit's water. `TsetCH2` shows our value within 120 s, today's
   limit. If not: the class "ignored", and `H2` is never set to 1.
3. Only then `H2=1`. The boiler's own bit "CH2 active" (ID 0, bit 5 of its answer) comes on. Not
   within 10 minutes, three times: circuit 2 is handed back with a notice; the straight circuits go
   on **[own numbers]**.

The order protects the floor. A standing `C2` makes the gateway send circuit 2's enable bit in ID 0,
also where ID 8 itself never goes out **[V, PIC]**. Without `H2=0` first, the boiler would be told
to run circuit 2 with no temperature from us, at whatever it holds itself.

**A boiler may refuse ID 8.** Only IDs 0, 1, 3, 14, 17 and 25 are obligatory **[V, spec §5.2]**. It
then answers Unknown-DataID; Data-Invalid means it knows the ID but not this value. After three
Unknown-DataID answers in a row the gateway stops sending the ID, and tells nobody **[V, PIC]**;
Home Assistant's library drops both answers **[V, HA]**. An old `TsetCH2` may stay on screen. So
the read-back alone never proves circuit 2; the boiler's own bit does.

**The gateway does not always send ID 8.** This is the main trap:

| What is on the gateway | Does ID 8 go out? | What is needed |
|---|---|---|
| OpenTherm thermostat that sends ID 8 | yes, with our value in it **[V, PIC]** | nothing |
| OpenTherm thermostat that does not | only in a free place | `AA=8` by the user, and a free place |
| On/off thermostat, or none (stand-alone) | no: its own list has neither ID 8 nor ID 3 **[V, OTGW, PIC]** | `AA=8` and `AA=3` by the user |
| Monitor mode | nothing is controlled | today's blocker |

`AA` is kept in the gateway's permanent memory **[V, OTGW]**. So the plugin never sends it: the user
types it once and the guide says how, and how to undo it, as recommended in
[`plan-w29-gateway-health.md`](plan-w29-gateway-health.md), W29-Q1 (a).

**What lapses and what stays [V, OTGW, PIC].**

| | Lapses in a minute | Lost at a gateway reset | Stays until told |
|---|---|---|---|
| `CS`, `C2` (8 °C and up) | yes | yes | — |
| `CH=0`, `H2=0` | no | yes, back to 1 | yes, also through `CS=0` and `C2=0` |

- **Repeat:** both pairs every 30 s, the enable bit before the setpoint. After a reset the bit is 1,
  so a `C2` sent first would switch the floor on by itself.
- **Plugin or Home Assistant gone:** within a minute an OpenTherm thermostat's own setpoint and bits
  pass again. With an on/off thermostat, or none, a standing `CH=0` goes on masking circuit 1, as
  today. Circuit 2's enable bit is the gateway's only while a `C2` stands, so it goes off with it:
  no heat, never too hot.
- **Hand-back, in this order:** `C2` at the lowest water, `H2=1`, `C2=0`; then circuit 1 as today.
  The mixed floor goes first, so that it is not left on a hot boiler. Each step is repeated until
  the read-back shows it. A silent gateway is told in the journal; the lapse does the rest.
- **After it, stand-alone:** nobody heats circuit 2. The form says so, as it does for circuit 1.

### OpenTherm, by integration

| | Circuit 1 | Circuit 2: writes | Circuit 2: reads | Handed back |
|---|---|---|---|---|
| `opentherm_gw` | services, as today | no service of its own; `send_transparent_command` with `C2` and `H2` **[V, HA]** | "Control setpoint 2", "CH2 present", "CH2 active" **[V, HA]** | the order above; when unloaded it sends `CS=0` and `C2=0` itself, but not `CH=1` or `H2=1` **[V, HA]** |
| OTGW firmware, MQTT | `ctrlsetpt`, `chenable` | `ctrlsetpt2`, `chenable2` **[V, 1.7.5]** | `TsetCH2`, `ch2_present`, `TflowCH2`, the status bits **[V]** | the order above |
| ESPHome `opentherm` | `t_set`, the switch `ch_enable` | `t_set_ch2`, the switch `ch2_active` **[V]** | `ch2_present`, `ch2_active` (sensor), `t_flow_ch2` **[V]** | by the user's answers, as circuit 1 today |
| DIYLess, own firmware | one setpoint | none found **[A: closed]** | — | as today; layout 6 refused, with ESPHome on the board as the way out |

- **`opentherm_gw`:** from 2026.11 there are also numbers and switches for both circuits, disabled
  by default. They show the value as taken before the gateway has sent it; the raw command does not
  **[V, HA]**. So the raw command is recommended: its read-back is honest.
- **OTGW firmware:** it repeats a lost command after 5 s, up to 5 times **[V]**. Nothing is added.
- **ESPHome** holds and resends every value itself, so nothing lapses while the device runs. Circuit
  2's bit goes out only with the hub's option `ch2_active`, off by default, its switch on, **and**
  the setpoint above 0 **[V, `hub.cpp`]**. The option cannot be read from Home Assistant: the guide
  tells it, and the boiler's bit shows it. After a restart the device's own start values apply.

### The other paths

| Path | Layouts 1 to 5, 7 | Layout 6 |
|---|---|---|
| **EMS-ESP** | `selflowtemp`, repeated every 30 s as it lapses in about a minute; taken only below the panel's own setting; the boiler stops above it and restarts below it by its own differences **[V]**; read back from the same entity; handed back as today | HC2 to HC4 through the mixer module's set flow temperature **[V: writable for MM10, IPM and MMPLUS, 3.8.6]**. Whether it lapses, and who writes over it, **[A]**. The thermostat's settings per circuit are permanent and are never written |
| **A writable entity the user picks** | the one entity moves between the waters; how often and how it is handed back, by the user's answers (lapses or holds), as today | a second entity and, where it exists, a second switch, each with its own answers and guard. No read-back of the boiler's circuit: the user confirms it |
| **The relay** | no water temperature exists. The setting is not offered; the boiler's dial must suit the floor, or a fixed valve must guard it, as today | a boiler with two circuits mixes for itself by its own controller; nothing is written |

`selflowtemp` 0 means "heating off" to EMS-ESP **[V]**: a missing or wrong cooler water must never
become 0. On every path the value goes through the same limits before the writer.

### What needs a real device or the simulator

Not settled by documents so far. W32.7 searches first; what stays open is tried in the simulator in
each possible form, then on the owner's word on a device.

1. Which setpoint lights the burner with both circuits on, and what a boiler does with circuit 1 off
   and circuit 2 on.
2. How a boiler that has no circuit 2 answers ID 8, and whether any answers "accepted" and does
   nothing.
3. Whether `AA=8` carries `C2` on a stand-alone gateway (read in the source, not seen), and how
   often it is sent.
4. Whether a rising setpoint ends the boiler's wait early.
5. Whether the pump of circuit 1 rests with `CH=0` while circuit 2 heats.
6. How long an EMS mixer keeps a written set temperature.
7. Whether DIYLess's own firmware has a second circuit.

## To check in publications

Step 3 goes through every row, one by one. "Own" is our own choice, without a source now.

| Element | Value or rule here | Rests on now | What to look for |
|---|---|---|---|
| Two separate questions: heat, and how warm | two rules, not one | Guideline 36, Add. h §5.6.8.3–4 | the same split in heating controllers for houses |
| The highest claim sets the water | maximum of the claims | Siemens LMS14 §6.12.5, E8, Wolf MM, Viessmann (I28) | any case for a mean or weighted request |
| Only a group that needs it claims the warmer water | decision A | Guideline 36, Heeb, Boegli | layouts with two emitter kinds, not only one |
| Need, on the cooler water | mean opening ≥ 80 % over one cycle | Heeb 80 % with a shortfall; Guideline 36 95 % | the level and the averaging time |
| Need, by shortfall | 0.5 K at once; 0.3 K for 1 h | the plugin's own 0.5 and 0.3 K | comfort bands (EN 16798-1, ISO 7730), control accuracy (EN 15500-1) |
| Need ended | < 60 %, worked out for the cooler water, over the hold | own; Guideline 36's gap is 10 points | a gap that does not swing |
| The conversion between two waters | the ratio of excess temperatures to the power 1.3 | EN 442 | log-mean or mean water; exponents of convectors and fan units; opening against output |
| Water that serves no radiator | < 5 K above the room | SmartPI skips learning under 4 K | the output of radiators at small excess |
| Unknown room, untrusted thermometer | counts as needing | own, the warmer side | fault rules in Guideline 36 and makers' manuals |
| The hold | 30 min, or two cycles | I28, own; Guideline 36, Add. y | request off-delays; radiator and valve settling times |
| The longer hold after a fall that did not last | need back within 2 h: doubled, to 4 h at most | own | adaptive holds and back-off against hunting |
| The rise and the fall | 1 K/min both ways | Siemens RVL482, Danfoss ECL, Weil-McLain for the rise; own for the fall | the fall's effect on stops; heat-up times |
| Layout 1: two curves on one unmixed circuit | the cooler while only the floor needs it | the owner, 2026-12-16; no maker found | any published trial, and its risks |
| Layout 1b: a return limiter on the loop | as layout 1 | own | what makers of such valves ask of the supply |
| Layout 2: several straight circuits | own curve each, the highest claim | makers, for mixed circuits | the same for zone valves without a mixer |
| Layout 3: a floor behind a mixing valve the plugin runs | its target + 5 K while only it needs heat; the radiators claim by need, not by any open valve | makers' highest request (I28); decision A for the need | whether makers let an unmixed circuit drop its request while its valves are slightly open |
| Layout 7: all circuits behind mixing valves | the highest target + 5 K among those that need it | as layout 3 | the same, with no straight circuit |
| Layouts 3 and 7: the mixing margin | target + 5 K | Siemens, Brötje, Buderus, Kromschröder (I28) | whether need-based claims change it |
| Layout 4: a fixed valve's water | setting + 5 K at most, no lower bound | the owner, 2026-10-14; own for the + 5 K | a self-acting valve's proportional band and loss |
| Layout 5: other automation | its need, nothing added | the owner, 2026-10-14 | makers' external heat requests |
| Layout 6: a second OpenTherm setpoint | written, read back, repeated, handed back | the gateway's documentation | the OpenTherm specification; boiler manuals on circuit 2 |
| Layout 6: the floor's protection | its circuit's highest water, the boiler's mixer, its own limiter | EN 1264-4; I28 | what makers ask of a floor on a boiler-mixed circuit |
| Layout 6: EMS circuits | not yet a rule | fact 13 only | EMS-ESP's documents, Buderus mixer manuals |
| Layout 8: the relay | no water is chosen; the boiler's dial must suit the floor | own; scope §5 | what makers ask of an on/off boiler with a floor and radiators |
| Other low-temperature emitters | in the cooler group by the user's choice; a towel rail in the main one | own | water needs of fan convectors, low-temperature radiators and towel rails |
| A room fed by two circuits | its need judged for the warmer one | I8.8b, own | control of rooms with a floor and a radiator |
| A radiator and a floor loop in one room, two thermostats | each judged alone, the radiator's set a little lower | own | the same, and the difference between the two setpoints |
| One thermostat over a radiator and a floor loop | the main group, until the user says otherwise | own, the warmer side | the same |
| The start curve of a cooler group | slope 0.5, shift 0 | Vaillant, Viessmann (I14.12) | start values for low-temperature radiators |
| One outdoor temperature, its mean | 12 h with a floor, else 3 h | makers; Kull 2020 (I28.2) | whether two waters change it |
| The curve's fixed 20 °C reference | unchanged | the owner, 2026-12-08 | nothing new expected; a contradiction is reported |
| Off by default | off for all | principle 11 | no publication can exist: product policy |
| The floor's cap on straight circuits | the lowest maximum, always | I14.1; EN 1264-4; DIN 18560-2 | the standard's rule for unmixed floors |
| Confirmation above 55 °C; 45 °C offered behind a valve | unchanged | EN 1264, Uponor, DIN 18560-2 (I22.18, I28) | confirm in the standards' own text |
| The floor's own limiter confirmed in layout 6 | asked, as I28 | EN 1264-4 §4.2.2.5.1 | the same clause for boiler-run mixers |
| W41's too-hot rules | 2 K, 60 s, 180 s, unchanged | [literature](../../specification/literature.md) | confirm only |
| The brake: what it measures | > 6 starts/h, median burn < 10 min, over 3 h | Honeywell, BRE, Bennett 2019 | starts against water at one load |
| The brake: the comparison | 1.10 times, over 7 days | J4's criterion; own | a fair comparison in different weather |
| The brake: what it does | 24 h; off after 3 in 7 days | own | bounded adaptation, step-back rules |
| No burner hold by this item | none | principle 12 | nothing: decided elsewhere (W2, W5) |
| Effect on SmartPI and TPI | told, not controlled | SmartPI's documentation | supply steps and room control |
| Hand-back and restart | as today; warm first | scope §6; the gateway's documents | makers' behaviour after a power cut |
| Lapsing second setpoint | repeated every 30 s | the gateway: within 1 min | the same for the other paths |
| Heating stays enabled while the water moves | `CH=1` throughout | OpenTherm 2.2 §5.3.1 | boiler manuals; newer versions of the protocol |
| The fall below the measured flow | the ramp, not a step or a wait | HEM-VAL-05, Vaillant d.02; own | burner stops per fall; a rate against the switch-off difference |
| The boiler's wait at a low target | accepted; early signs and a long hold | Vaillant ecoTEC plus | other makers' waits; whether a new setpoint ends one |
| The pump at a low setpoint | runs on, wanted | users' and makers' reports (Q3.2) | makers' manuals on pump modes |
| The boiler's lowest heating setpoint | asked of the user | Intergas, Immergas manuals (Q3.2) | the lowest setpoints of other makers |
| A boiler that does not light for the cooler water | 1 h, 5 K: back to today's rule | own | makers' "no heat" delays |
| The meaning of IDs 48, 49 and 57 | none is the lowest heating setpoint | OpenTherm 2.2 §5.3 | confirm in the text and in manuals |
| A clip upwards | accepted and shown | own | boilers known to raise a low setpoint |
| IDs 1 and 8 together (decision K) | each circuit its own | OpenTherm 2.2, silent on how they join | manuals of boilers with circuit 2 over OpenTherm |
| Signs of a second circuit | ID 3 bit 5; ID 0 answer bit 5 within 10 min, three times | OpenTherm 2.2; own numbers | how boilers set these bits |
| Refusal of ID 8 | Unknown-DataID, Data-Invalid | OpenTherm 2.2 §4.4 | compatibility lists that name ID 8 |
| `AA=8`, `AA=3` | typed by the user | the gateway's documentation and source | its author's words on `C2` stand-alone |
| `H2=0` outlives `C2=0` | `H2=1` at the hand-back | the gateway's source, 6.6 | the documentation; other firmware versions |
| Hand-back order for two circuits | the mixed floor first | own | makers' switch-off order, pump run-on |
| ESPHome's three conditions for circuit 2 | all told in the guide | its source | its documentation |
| EMS mixer's set temperature | not yet a rule | `mixer.cpp`, 3.8.6 | how long it holds; who writes it |
| Hot water with priority | time not averaged | own | makers' treatment of requests during priority |
| The simulator's emitters, valves and rooms | proportional, and a curved valve | EN 442; own | a published valve curve (EN 215) and floor model |
| Pass criteria | 0.3 K, 0.5 K, 1.10, 6 an hour, 10 min | K4, 2026-11-17 | comfort and cycling measures in published trials |
| The 10 % share in J | "little use" below it | own | seasonal shares of floor-only heating |
| How a setting is stored, the page, the journal | — | principles 7 and 11 | no publication can exist: internal |

## Steps

One pull request each. **CP** marks the control path (the stronger model for the coder). Every step
brings its tests, its documents in both languages, its texts and its changelog item. No step changes
a house whose setting is off.

- **W32.1 The simulator learns the layouts.** A shared circuit and two straight ones, a fixed valve,
  a circuit with its own controller; PI rooms, with and without the water's correction, written from
  their description; a curved valve; I's measures. **The boiler:** a second setpoint and enable bit;
  one that refuses ID 8, takes it and does nothing, or lights only for the first setpoint; one that
  does not light for a low setpoint, or raises it; a longer wait at a low target. **The gateway:**
  `C2`, `H2`, their lapse and reset, `AA`, the three refusals. Ships nothing a user installs.
- **W32.2 CP The rule in `core/`, switched off.** A pure module `core/water_groups.py`: groups,
  need, claims. `core/controller.py` takes its claims from it. With the setting off its decisions
  are today's; a test holds the two equal. The simulator's runs of every layout and of A's options.
  🔒 The results and the numbers to the owner.
- **W32.3 CP Layouts 3 and 7, with the setting, the brake and what the user sees.** The smallest
  real change: curves and claims are there already.
- **W32.4 CP Layouts 1 and 1b:** the cooler group, its rooms in the circuit's form, its curve on the
  page.
- **W32.5 CP Layout 2:** several straight circuits, each with a curve. The blocker goes; every place
  that takes "the" straight circuit is gone through (`control_config.py:2130`, `:2354`, `:3317`).
- **W32.6 CP Layouts 4 and 5.**
- **W32.7 Layout 6, the facts first.** The open list of "What needs a real device or the simulator",
  per path: manuals, the protocol, released firmware. No device is touched. 🔒 What was found to the
  owner, with what each path can do safely. A path without a safe hand-back is told, not guessed.
- **W32.8 CP Layout 6 on the gateways** (`opentherm_gw`, the OTGW's MQTT): the three signs of a
  second circuit, then `C2` and `H2` written, repeated, read back and handed back in the order
  above, with guards of their own.
- **W32.9 CP Layout 6 on writable entities** (ESPHome) **and EMS-ESP**, as W32.7 allows. Nothing is
  written to a boiler's permanent memory (principle 11).
- **W32.10 🔒 J4 on the owner's word**, then the owner's boiler.

## Tests

Core first, then through the settings and `control.py`. Each asserts what is written to the boiler.

- **Positive:** for each layout, only the cooler group, only the main, both, and none calling; the
  rise at once, the fall after the hold; a small radiator call beside the floor, and alone; the
  brake's trip, its day and its reset; both setpoints handed back; the setting off equal to today.
- **Negative, the need:** opening or duty absent, NaN, out of 0 to 1; temperature or setpoint
  unknown, in °F, swapped; an untrusted thermometer; a room gone, renamed or in two groups; no cycle
  told; the clock set back or forward; hot water inside the window. Always the warmer water.
- **Negative, the water:** the cooler curve above the main one, or equal; the cooler water at or
  below the room; the lowest water above it; a cap below both; no outdoor temperature.
- **Negative, the floor:** never above the lowest maximum in any mix of calls, also at a rise, a
  restart and a trip of the brake; a second circuit's maximum missing blocks control.
- **Negative, forms, stores and page:** slope and shift out of range, text, NaN; a cooler group
  without rooms, or with all; a damaged stored value (the setting off, a repair issue); a save by a
  user who is no administrator.
- **Negative, layout 6:** the second setpoint not read back, clipped, changed from outside, lapsed;
  `H2=1` never sent before the second setpoint is read back;
  the gateway restarted with `H2=0` wanted (the floor must not come on); its entity missing; the
  link lost with only circuit 2 on; the setpoints swapped; "CH2 present" off, unknown or changing;
  ID 8 refused, or taken with no effect; no `AA=8`; the hand-back cut off after each of its steps.
  Always a guard, a blocker or a hand-back, with a clear message.
- **Negative, the writing, every path:** the cooler water under 8 °C, 0, NaN or missing never
  reaches the gateway, and never becomes EMS-ESP's 0; a boiler that does not light for it, raises it
  or clips it; `CH` never changes when only the water does; the relay path writes no water.

## J4 impact

Read in `devenv/j4/*.py`. Nothing starts without the owner.

- **To repeat**, as their code path is touched: MV1 to MV8 (`mixing.py`) and E7, the circuit that
  asks through a helper (`options.py`).
- **To be written, as no scenario can bring them about today:**
  - layout 3 with the setting on: a radiator slightly open does not hold the water, a raised
    setpoint does (`mixing.py` sets rooms by setpoint and `boiler_sim.set_room_temperature` exists;
    whether VT's duty can be held small long enough is to be tried);
  - layout 1: the simulator's `shared_loop` without its mixing valve, on an instance of its own;
  - layout 2, with W32.1's simulator; layout 4 likewise; layout 5 with only the helper asking and a
    need **below** the curve (E7's is above it);
  - layout 6: the simulated `opentherm_gw` knows no `C2` or `H2` yet; with W32.1's, the four
    situations of its table, a boiler that refuses ID 8, a gateway restart, the hand-back;
  - the brake: a boiler too large for the floor; judged in the simulator, only its display in J4.

## Documents to change (English and Polish)

Scope §3 (principle 11's list of settings), §5 (the circuits' table, "One curve…", CH2 "later"), §7
(the water, the fixed values), §11; `literature.md`; `device-connections.md` (the second setpoint);
the user guide §4.4, §4.10, §4.11, §4.12, §5, §7, §9, §12.4, §12.9, §15; `technical.md`;
`test-environment.md`; the README's feature list; `CHANGELOG.md`, `[Unreleased]`.

## Out of scope

- **When the boiler heats**, VT's thresholds, a room's request: VT's, later FGD's.
- **A burn held or a start delayed** (W2, W5): planned apart; the brake only goes back a rule.
- **Driving a circuit's pump, or a three-point actuator** (W14's rest): the installation's. Layouts
  that have them are served as layout 2 or 5.
- **Learning a curve or its shift** (W11, W13): this item chooses between waters the user set.
- **Reading SmartPI or FGD:** no dependency is added (I12).
