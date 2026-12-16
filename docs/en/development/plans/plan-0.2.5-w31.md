# Plan 0.2.5, item 1 — W31 "Boiler now" drawn as the boiler really is

Status: planned 2026-12-16, revised the same day after the plan's critique; not started. Built
only at the owner's word, through the flow of `CLAUDE.md`, "Building a step with subagents", after
the owner's answers to the 🔒 decisions below. History once built: only the ✅ of a finished step
is added.

**Approved by the owner on 2026-12-16:** D1.1 (a), D1.2 (ii), D2 (b), D3 (a) — the guard now lets
`sb-test-writer` write `frontend/src/**/*.test.ts` and `frontend/e2e/`, and keeps `sb-coder` from the
`*.test.ts` files.

## Where this comes from

[`plan-0.2.5.md`](plan-0.2.5.md), item 1, from [`plan-0.3.md`](plan-0.3.md), W31 (the owner,
2026-12-15). A case seen in the owner's screenshots that evening (notes in
`research/2026-12-15-case-vt-calls-no-room.md`, git-ignored): VT's central boiler called by its
power criterion, met with no room device open; the boiler was called, its burner off for minutes
(the boiler's own panel said so), and the plugin's drawing still showed the water heated and
flowing into the only circuit. One installation: a reason to look, never a source of values.

Two rules of `frontend/src/schematic.ts` make it so:

- `modeOf` (`schematic.ts:280-289`): the boiler is drawn heating whenever the plugin's **Heat
  call** is on, or the flame is on;
- N22 (`schematic.ts:621-625`): the only circuit takes the boiler's water whenever the boiler is
  drawn heating, whatever the rooms say.

The words built on them say the same: the boiler's status in the drawing, the status with its
flame icon on the Overview and in the VTherm Dashboard's **Boiler now**, the line "Control:
Heating" there, and each circuit's "takes heat".

## The owner's decisions (2026-12-15, `plan-0.2.5.md` item 1)

1. **A call is not heating.** Heating is drawn only while the burner burns for heating (the flame,
   hot water apart). Called with the burner off, the boiler is drawn called and waiting, its water
   not as being heated.
2. **Water flows where it really goes.** It is drawn moving only while a pump signal the user
   mapped says a pump runs. Without one, it is not drawn moving: the plugin does not know. Neither
   EMS-ESP's `heatingactive` nor OpenTherm's CH mode says the pump runs. Water goes into a room's
   radiators or floor only while a room device of that kind in that circuit is open.
3. **The words and icons say the same as the drawing.** With the burner off, no lit flame, and
   nothing reads as heating: "Control: Heating" names the command passed on and says so, or gives
   way to "called — the burner waits". A circuit reads "takes heat" only while the burner burns
   for heating and a room device in it is open; otherwise "circulates, no room the plugin sees
   takes heat", or "takes no heat". The words say "the plugin sees".
4. It replaces `modeOf`'s call-as-heating and N22, and the texts built on them, on the Boiler
   page, its cards and the VTherm Dashboard's **Boiler now**.
5. Tests: each state in vitest, the page in Playwright. J4: DB1 (it draws).

Nothing here changes control: the page only reads Home Assistant's states and writes nothing; the
one Python part (W31.2, only with D2 b) adds a display attribute that nothing in control reads.

## Facts

Verified on `dev` 57a9af3e unless marked; raw notes in `research/2026-12-16-w31-plan-notes.md`
(the critique's points in its section "Revision").

### What the page gets today

| Information | Where it comes from | Notes |
|---|---|---|
| The call (the command passed on) | the plugin's **Heat call**, `entities.boiler_called` (`binary_sensor.py:387-406`) | Created only with control configured (`binary_sensor.py:79-81`). State "unknown" while control does not control (`core/boiler_call.py:60-63`). Where it is absent or unknown, the page falls back to **Control state** in `heating` or `fallback` (`live.ts:104-117`). Recorded. |
| CH enabled as the boiler got it | control's read-back `ch_confirmed_entity` | **Not given to the page**: `ch_enabled` is in `NOT_SIGNALS` (`const.py:102-116`) and left out of `config.signals` (`config.py:718`). Control state's attributes `heating_on` (the command) and `heating_confirmation` (the read-back's verdict) reach the page, unrecorded (`sensor.py:891-913, 938-939`). |
| The flame | the signal `flame` in `installation.signals` (`websocket_api.py:282`) | A binary sensor the user picks. A relay installation usually has none. |
| Burning for hot water | the signal `dhw_active` | EMS-ESP's template maps `tapwateractive` = DHW and flame (`device_templates/ems_esp.yaml:59`; `research/2026-12-15-0.2.5-literature-check.md` §2.1). |
| CH mode | the signal `ch_active` | EMS-ESP: `heatingactive` = heat and flame (`ems_esp.yaml:58`); OpenTherm: CH mode, "CH active", not the flame and not the pump (OpenTherm 2.2 §5.3.1). |
| A pump running | the signal `pump_running` | **Already there**: a binary sensor the user maps, at the advanced level, in the panel **Heating** (`config_flow.py:291, 1261-1264`; the page's settings group "Heating and circuits", `frontend/translations/en.json:999`). Its description: "On while the heating pump runs, where the boiler reports it (many do not). It turns on the low-flow warning: every valve closed while the pump runs." (`translations/en.json:85, 633`; `pl.json:85, 633`). EMS-ESP maps `heatingpump` (`ems_esp.yaml:60`). Read by the low-flow warning and the pressure analysis (`coordinator.py:2970-2984`); **no frontend file reads it today**. |
| One entity for two signals | the config flow | Refused: "one entity feeds one signal" (`config_flow.py:3675-3690`, `entity_for_two_signals`). A store from before or a hand edit may still hold it: the page must not trust it. |
| The signals' freshness | **Signal problems** (`sensor.signal_problems`), attribute `signals`: each signal `ok`, `not_mapped`, `unavailable` or `stale` (`sensor.py:316-328`; `core/signal_check.py:17-49`, every signal of `SIGNAL_SPECS` listed) | Unrecorded (`sensor.py:630-636`). Stale only where the source earned an automatic limit (`coordinator.py:2133-2139`). Read on the page already by `signalList` (`status.ts:618-625`). |
| Room devices open, per circuit | **Calling for heat** (`sensor.demand_count`), attribute `calling_circuits` (`sensor.py:1035-1056`) | Created only with control (`sensor.py:608-610`). State "unknown" with no zone known. `calling_circuits` is recorded; `calling_zones` (which rooms) is not (`sensor.py:1040`). Built in `control.py:5176-5199`. |
| A room on two circuits | the installation | A room split by its devices is listed once on each circuit, with its `devices` (`core/installation.py:177-185`; the page sees it as one `entity_id` in two circuits' `zones`, `websocket_api.py:274-278`). Whenever such a room calls, `calling_circuits` names **both** circuits, whichever device is open (`control.py:5194-5198`: every circuit holding a calling zone). |
| Room devices open, per kind (radiator or floor) | — | Only live, from `calling_zones` and each zone's emitter on the installation (`websocket_api.py:274-278`; Python `EmitterType` radiator, underfloor, convector, `core/installation.py:123-126`). **A past moment has no way to tell** which branch of a circuit feeding both kinds was open. |
| The boiler's hot water | `installation.boiler.type`, `.dhw` | `hotWaterOf` (`schematic.ts:211-222`) maps `single` to none, and **anything else it does not know** (a missing or malformed type and `dhw`) to none too: right for the drawing's shape, wrong as proof that a boiler has no hot water. |

"Monitoring only" stores no write path, so control is not configured (`control_config.py:1427`,
`__init__.py:154-158`): there is no **Heat call** and no **Calling for heat** then.

### A past moment on the Overview

- The Overview draws a picked moment of the last 24 h with `statesAt` (`overview.ts:197-201`,
  `timeline.ts:280-301`): each entity with samples as it stood then; **every entity without
  samples keeps its live state** — its state and attributes as they are now.
- **Signal problems** is not among the watched entities (`timeline.ts:33-57`): on a past moment it
  is always today's. Its `stale` or `unavailable` must not apply to a past moment.
- `calling_zones` is unrecorded, but samples the page added while open carry the live attributes
  (`timeline.ts:256`): where a past sample has it, it was true then.
- The Overview knows whether it shows now or a past moment (`this.at`, `overview.ts:113, 277`);
  the drawing's card is given the moment's states only (`overview.ts:297-301`,
  `schematic-card.ts:65-75`), not whether they are past. **Boiler now** and the card used alone
  always show now.

### What draws it today

- `drawSchematic(installation, mode, active, warn)` (`schematic.ts:449-597`) colours the supply red
  and the return blue and marks them flowing while the mode is heat; the boiler's pump green while
  it heats or charges the tank; each circuit in `active` coloured, flowing, its own pump and valve
  green.
- The status in the boiler (`schematic.ts:667-676`): flame on → "burning · heating" or "burning ·
  hot water"; flame off and mode heat → "pause between burns"; else "idle" — so hot water with the
  flame off reads "idle".
- The status (`live.ts:144-163`): its title is **Control state**'s text ("Heating",
  `inputs.stateText`, `live.ts:151`), its `heat` `burning` (flame on), `called` or `off`. The
  Overview's hero (`overview.ts:355-366`) and **Boiler now** (`dashboard-widgets.ts:896-905`: the
  strong line `status.heat_*`, the small line "Control: {title}") draw the flame filled while
  burning, outlined in the heating colour while called (`overview.ts:479-491`,
  `dashboard-widgets.ts:988-1002`). With **Heat call** and **Control state** both absent or
  unknown, `heat` is `burning` or `off` from the flame alone (`live.ts:104-117`). A flame not
  picked reads "The boiler is not heating".
- The alarms widget's check point "control" words **Control state**'s code by Home Assistant's
  text as well (`dashboard-widgets.ts:434-435`).
- Circuit words: `schematic.takes_heat` or `schematic.no_heat` in the card's list
  (`schematic-card.ts:178-182`) and **Boiler now**'s circuits (`dashboard-widgets.ts:824-828`,
  through `circuitsNow`, `:632-650`; that file already has a type `CircuitNow`).
- The legend: "still" for grey, "white dashes — the water flows · green — a pump or valve at work"
  (`schematic-card.ts:206-211`).
- The page's texts today: `status.heat_called` "Called for heat — the burner is not lit right
  now", `status.heat_burning` "The burner is lit", `status.heat_off` "The boiler is not heating"
  (`frontend/translations/en.json:20-22`); `schematic.pause`, `idle`, `takes_heat`, `no_heat`,
  `legend_idle`, `legend_moving`, `aria` (`en.json:132-159`).

### The literature and the interfaces

From `research/2026-12-15-0.2.5-literature-check.md` §2.1 (sources in `research/literature/` and
`research/diy/`, git-ignored):

- OpenTherm Protocol Specification v2.2, §5.3.1, ID 0, p. 24–25: the master's "CH enable", the
  slave's "CH mode", "DHW mode" and "Flame status" are separate bits; no pump bit (only pump
  counters, IDs 117, 121, 122). **Verified there.** What CH mode means for the pump, what the flame
  with neither mode means, and which wins with both set are **not defined** in the spec.
- EMS-ESP 3.8.6 (`boiler.cpp:1213-1214, 1236, 1333`): `heatingactive` = heat and flame,
  `tapwateractive` = DHW and flame, `heatingpump` a separate live bit. **Verified there.**
- A pump runs on after a burn for minutes (Vaillant d.01 1–60 min, Remeha 0–99 min, Worcester Bosch
  TB 0159), and an automatic bypass is open then: water flows with the flame off, and with no room
  device open. **Verified there.**

### Assumed

- **A room that "calls" has a device open now.** The plugin counts a room as calling
  (`core/demand.py:35-55`) from VT's device state where VT gives it outside auto mode (on VT 12
  read from `is_device_active`, `vtherm_attributes.py:72-74`); in auto mode from VT's
  `hvac_action`; else from a valve open above 0 or a duty cycle above 0; else from `hvac_action`.
  Only the first says a device is open now: a duty above 0 is a pulse somewhere in the cycle, and
  the device may be closed between pulses. **Assumed** for the drawing; the words say "the plugin
  sees" for that reason.
- A boiler's burner never burns without water moving through it. **Not used**: decision 2 asks for
  a mapped pump signal. A pump reported off while the burner heats is taken as a contradiction
  (R4), not as proof of either.
- A circuit's own pump (behind a mixer) runs while water moves into that circuit's rooms. No signal
  exists for it (W14's rest, `plan-0.3.md`); the drawing ties its mark to the circuit's water.
- With hot water (DHW mode), the boiler's three-way valve sends the water to the tank or the plate
  exchanger only, as the drawing assumes today (`schematic.ts:467, 525-528`).
- `pump_running` on an EMS-ESP boiler with a separate charge pump may read off during a tank charge;
  the tank loop is then drawn still — the cautious reading.

## The rules

One pure function, new, in `frontend/src/boiler-now.ts`, reads the states once; the drawing, the
status and the circuits' words all take what it returns, so they cannot disagree. Its interface
is pinned in step W31.1.

### R1 — Each input read as on, off, not known, or not picked

For `flame`, `dhw_active`, `ch_active` and `pump_running` (signals):

- **not picked** (`none`): no entity id for it in `installation.signals` (absent, or not a
  non-empty string);
- **not known** (`unknown`), any of:
  - the entity is missing from the states, or its state is anything but `on` or `off`
    (`unavailable`, `unknown`, empty, `ON`, `true`, `1` …);
  - its entity id is also picked for another of the four (one entity for two signals, a mix-up the
    config flow refuses): **each** of the signals sharing it is not known;
  - **now only** (`live` true): **Signal problems** (`installation.entities.signal_problems`, as
    `status-view.ts:402` finds it) has a `signals` map (a plain object) whose entry for it is
    anything but `ok` — `stale`, `unavailable`, `not_mapped` (said of a picked signal: a
    contradiction), an unknown string, a non-string;
- **on** / **off** otherwise. Where **Signal problems** is absent or its own state is
  `unavailable` or `unknown`, its `signals` is not a plain
  object (an array, a string, `null`, absent), or the map has no entry for the signal (an older
  plugin), the state counts as it is. **On a past moment** (`live` false) **Signal problems is not
  read at all**: it is always today's there (Facts).

The call: the **Heat call**'s `on` or `off`; where it is not picked or not known, **Control state**
`heating` or `fallback` is on, any other state but `unavailable`, `unknown` or empty is off, those
are not known; without either entity, not picked.

### R2 — What the burner does

**No hot water** holds only where `boiler.type === "single"`, or where `boiler.type` is none of
`single_tank`, `combi`, `combi_tank`, `single` and `boiler.dhw === "none"`. A missing or malformed
`boiler`, `type` or `dhw` is **not** "no hot water" (unlike `hotWaterOf`, which stays for the
drawing's shape).

| Flame | Hot water (`dhw_active`) | CH mode (`ch_active`) | Burner |
|---|---|---|---|
| on | on | any | **hot water** (`hot_water`) |
| on | off | on, not known or not picked | **heating** (`heating`) |
| on | off | off | **lit, for what not reported** (`lit_unknown`) |
| on | not known or not picked | on | **heating** |
| on | not known or not picked | off | **lit, for what not reported** |
| on | not known or not picked | not known or not picked | **heating** where the boiler has no hot water; else **lit, for what not reported** |
| off | on | any | **hot water, the burner not lit** (`hot_water_unlit`) |
| off | off, not known or not picked | any | **waiting** (`waiting`) where the call is on; else **idle** (`idle`) |
| not known or not picked | any | any | **not seen** (`unknown`) |

Hot water wins where both modes are set (the spec leaves it open; drawing hot water never shows the
rooms heated that may not be). "Heating" is inferred from the bits, as the literature check says;
the call never makes "heating" by itself.

### R3 — Where the water goes

- **The valve's side** (`ValveSide`):
  - hot water `on` → `hot_water` (the tank's loop with a tank; nothing of the heating with a combi);
  - else the boiler has no hot water (R2), or hot water is `off`, or the burner is **heating** →
    `heating`;
  - else (hot water not known or not picked, the boiler may have hot water, the burner not
    **heating**) → `unknown`: the plugin cannot tell where the three-way valve sends the water.
- **Heated** (red supply, blue return, the mixer's colour): the heating side only while the burner
  is **heating**; the tank's loop only while it is **hot water**. Otherwise the still colour —
  also while the water moves.
- **Moving** (the white dashes; the boiler's pump and the three-way valve's ports green): only
  while `pump_running` is `on`, and then only on the valve's side where it is `heating` or
  `hot_water`. With the side `unknown`, nothing past the boiler is drawn moving (the boiler's own
  pump mark is green, as its signal says). Pump not picked, not known or off: nothing moves. A
  combi's house-water pipes still move while hot water is `on`: that is the tap's water, not the
  pump's (as today).
- **Rooms known**: only where **Calling for heat** is there with a number as its state. Then each
  circuit is **open**, **closed** or **not known** (`Open`), first rule that applies:
  1. a mixing valve the plugin closed for safety, unless it does not close → closed (as today,
     `schematic.ts:633-639`);
  2. not named in `calling_circuits` → closed (the recorded, plugin's own list decides, never more
     heat than it says — whatever `calling_zones` or `calling_emitters` say);
  3. (D2 b) `calling_emitters` is a plain object and its entry for the circuit is a valid list
     (below): any `floor` or `radiator` → open; only `unknown` → not known;
  4. `calling_zones` is an array (live, or a past sample that has it): any calling zone on the
     circuit that is on no other circuit → open; else any calling zone on it that is also on
     another circuit (a split room) → not known; else (named, but no calling zone on it — a
     contradiction) → not known;
  5. otherwise (a past moment without either, an older plugin): the circuit holds a room that is
     also on another circuit → not known; else open.

  Rooms not known (no **Calling for heat**, or its state `unknown`, `unavailable`, not a number) →
  every circuit not known.
- **Branches** (a circuit feeding both kinds, N31; per 🔒 D2), each `open`, `closed` or `unknown`:
  from rule 3, a kind listed is open; a kind not listed is not known where `unknown` is listed,
  else closed; from rule 4, a kind is open where a calling zone of that kind wholly on the circuit
  says so, not known where only split rooms or nothing tell, closed where every calling zone on it
  is wholly on it and of the other kind; from rule 5, both not known. A circuit of one kind: its
  kind's branch is the circuit's `Open`, the other `closed`. A closed circuit: both closed.
- **`calling_emitters` read** (D2 b): valid only as a plain object whose entries are arrays of
  strings from `floor`, `radiator`, `unknown`, each once at most. An entry that is anything else
  (not an array, a non-string, an unknown word such as `convector` or `Floor`, a duplicate) is
  malformed: that circuit is read by rules 4–5, its branches not known — never open from it.
- `calling_circuits`: a name that is no circuit of the installation, a non-string, a duplicate:
  ignored; not an array: rooms read as known with no circuit named (every circuit closed) — the
  plugin says the rooms are known and names none.
- A zone of the installation without an emitter counts as a radiator (as `emittersOf` today).

### R4 — Each circuit's state and words

From the burner `B` (R2), the valve's side `V` and the pump `P` (R3), the circuit's `Open` `O`
and whether rooms are known; the first row that applies:

| # | When | State | Drawn | Words (key) |
|---|---|---|---|---|
| 1 | `B` hot water, or hot water with the burner not lit | `none` | still | "takes no heat" (`schematic.no_heat`) |
| 2 | `B` waiting or idle, `P` on, `V` heating, `O` open | `flows` | still colour, moving into the open branch(es) | "circulates, not heated now" (`schematic.circulates_not_heated`) |
| 3 | `B` waiting or idle, `P` on, `V` heating, `O` closed | `bypass` | the circuit still; the headers move | "circulates, no room the plugin sees takes heat" (`schematic.circulates_no_room`) |
| 4 | `B` waiting or idle, otherwise | `none` | still | "takes no heat" |
| 5 | `B` heating, `O` open, `P` off | `heat_unknown` | still (a contradiction: burning with the pump reported off) | "the plugin does not see whether this circuit takes heat" (`schematic.heat_unknown`) |
| 6 | `B` heating, `O` open, `P` on, not picked or not known | `heat` | heated, into the open branch(es); moving only with `P` on | "takes heat" (`schematic.takes_heat`) |
| 7 | `B` heating, `O` closed, `P` on | `bypass` | the circuit still; the headers move | "circulates, no room the plugin sees takes heat" |
| 8 | `B` heating, `O` closed, `P` not on | `no_room` | still | "no room the plugin sees takes heat" (`schematic.no_room_takes_heat`) |
| 9 | `B` lit for what not reported, or not seen, `O` open | `heat_unknown` | still colour; moving into the open branch(es) only with `P` on and `V` heating | "the plugin does not see whether this circuit takes heat" |
| 10 | `B` lit for what not reported, or not seen, `O` closed, `P` on, `V` heating | `bypass` | the circuit still; the headers move | "circulates, no room the plugin sees takes heat" |
| 11 | `B` lit for what not reported, or not seen, `O` closed, otherwise | `no_room` | still | "no room the plugin sees takes heat" |
| 12 | `B` heating, lit for what not reported, or not seen, `O` not known, rooms not known | `rooms_unknown` | still | "the plugin does not see this circuit's rooms now" (`schematic.rooms_unknown`) |
| 13 | `B` heating, lit for what not reported, or not seen, `O` not known, rooms known (a split room) | `heat_unknown` | still | "the plugin does not see whether this circuit takes heat" |

So: with the pump reported `off`, no circuit is `heat` (rows 5, 8); without a flame signal, or a
flame lit for an unknown purpose, no circuit reads "not heated" nor "takes heat" while a room in it
is open (row 9) — the plugin does not see it. With the burner known unlit, "takes no heat" is true
whatever the valve or the rooms (rows 1, 4).

A circuit is drawn **heated** only in `heat`; **moving** only where `P` is `on`, `V` is `heating`
and `O` is open (rows 2, 6, 9). A branch is heated or moving only where the circuit is and the
branch is open; a branch not known: the circuit's supply drawn to its tee as the circuit, both
branches still. A circuit's own pump and its mixer's valve are drawn at work only while its water
is drawn moving. The card's narrow list, **Boiler now**'s circuits and the drawing's text
alternative (`schematic.aria`, "Circuits taking heat") all take this state; only `heat` marks a
circuit as taking heat ("on" class, the pill).

### R5 — The words for the boiler

In the drawing, inside the boiler (`schematic.*`), and the status with its flame icon (`status.*`;
the Overview's hero, **Boiler now**'s strong line, the cards):

| Burner (R2) | Call (R1) | In the boiler | Status line | Flame icon (`HeatState`, class) |
|---|---|---|---|---|
| heating | any | `schematic.burning_heating` (kept) | `status.heat_burning` (kept) | `burning`, filled |
| hot water | any | `schematic.burning_hot_water` (kept) | `status.heat_burning` | `burning`, filled |
| lit, for what not reported | any | `schematic.burning_unknown` (new) | `status.heat_burning` | `burning`, filled |
| hot water, the burner not lit | any | `schematic.hot_water_unlit` (new) | `status.heat_off` (kept) | `off`, grey |
| waiting | on | `schematic.called` (new; replaces `pause`), text per 🔒 D1 | `status.heat_called`, text per 🔒 D1 | `called`, outlined in the heating colour |
| idle | any | `schematic.idle` (kept) | `status.heat_off` | `off`, grey |
| not seen | on | `schematic.called_burner_unknown` (new) | `status.heat_called_unknown` (new) | `called_unknown`, styled as `called` |
| not seen | off, not known or not picked | `schematic.burner_unknown` (new) | `status.heat_unknown` (new) | `unknown`, styled as `off` |

`HeatState` (`live.ts:36`) becomes `"burning" | "called" | "called_unknown" | "off" | "unknown"`.
The modulation under the boiler's status stays shown only while the flame is `on` (as today).

### R6 — The legend

- The grey entry: `schematic.legend_idle` "not heated" (was "still": the still colour now also
  shows water moving unheated) — **only where the burner is known**: heating, hot water, hot water
  with the burner not lit, waiting, idle. Where it is lit for what not reported or not seen:
  `schematic.legend_heat_unknown` (new) instead.
- Pump `on` or `off`: `schematic.legend_moving` as today.
- Pump not picked: `schematic.legend_no_pump` (new), naming where to pick one.
- Pump not known: `schematic.legend_pump_unknown` (new).

### The texts (English; the Polish twins in `frontend/translations/pl.json`, plain words, W31.4)

| Key | English |
|---|---|
| `schematic.burning_unknown` | burning · heating or hot water not reported |
| `schematic.hot_water_unlit` | hot water · the burner is not lit |
| `schematic.called` | per D1 (ii): called · the burner is not lit — or (i): called · the burner waits |
| `schematic.called_burner_unknown` | called · the plugin does not see the burner |
| `schematic.burner_unknown` | the plugin does not see the burner |
| `schematic.circulates_not_heated` | circulates, not heated now |
| `schematic.circulates_no_room` | circulates, no room the plugin sees takes heat |
| `schematic.no_room_takes_heat` | no room the plugin sees takes heat |
| `schematic.rooms_unknown` | the plugin does not see this circuit's rooms now |
| `schematic.heat_unknown` | the plugin does not see whether this circuit takes heat |
| `schematic.legend_idle` (changed) | not heated |
| `schematic.legend_heat_unknown` | heat not seen by the plugin |
| `schematic.legend_no_pump` | No pump signal is picked: the plugin cannot tell when the water flows, so none is drawn moving. Pick one in Settings → Heating and circuits → Pump running (Advanced settings). |
| `schematic.legend_pump_unknown` | The pump signal is not known now: no water is drawn moving. |
| `status.heat_called` | per D1 (ii): kept, "Called for heat — the burner is not lit right now" — or (i): "Called for heat — the burner waits" |
| `status.heat_called_unknown` | Called for heat — the plugin does not see the burner |
| `status.heat_unknown` | The plugin does not see the burner |
| `status.control_heating` (D1 a) | Calls the boiler for heat |
| `status.control_fallback` (D1 a) | Calls the boiler for heat — fallback setpoint |

Kept as they are: `schematic.burning_heating`, `burning_hot_water`, `idle`, `takes_heat`,
`no_heat`, `legend_moving`, `aria`, `nobody`; `status.heat_burning`, `heat_off`. Removed:
`schematic.pause` (only `schematic.ts:674` reads it). The settings path in `legend_no_pump` is
the page's own (its group "Heating and circuits", `frontend/translations/en.json:999`, its toggle
"Advanced settings", `:994`); the coder checks it against those keys and their Polish twins when
writing the Polish.

## Open decisions (🔒, the owner)

1. 🔒 **D1 — "Control: Heating", and the words while the burner is not lit.** Two questions.

   **D1.1 — the control line.** The owner's decision 3 leaves two ways, and a third exists:
   - **(a)** The page words control's two calling states as the command they are, everywhere it
     shows **Control state**'s text — the Overview's hero title, **Boiler now**'s line "Control: …"
     and the alarms widget's check point "control" (`dashboard-widgets.ts:434-435`): `heating` →
     `status.control_heating`, `fallback` → `status.control_fallback`; every other state keeps
     Home Assistant's own text. All three go through one helper, `controlStateText` (W31.4), so no
     place can word it differently. The entity itself, its state value and its text in Home
     Assistant do not change. While the burner is not lit, **Boiler now** reads the status line
     over "Control: Calls the boiler for heat": the same thing twice, never a contradiction.
   - **(b)** While control calls and the burner is not **heating**, **Boiler now**'s control line is
     left out (the strong line says the call); otherwise as today. The Overview's hero and the
     alarms widget keep "Heating".
   - **(c)** **Control state**'s text for `heating` renamed in Home Assistant's translations (EN,
     PL) to "Calls for heat": every place, Home Assistant's own cards and history included, says
     it. Automations are untouched (the state value stays `heating`), but a name users know changes
     and the release note must say so.

   **Recommended: (a)** — one rule in one helper, nothing hidden, Home Assistant's entity left as it
   is.

   **D1.2 — the words while called and the burner is not lit** (`schematic.called`,
   `status.heat_called`):
   - **(i)** The owner's wording: "called · the burner waits", "Called for heat — the burner
     waits".
   - **(ii)** Neutral: "called · the burner is not lit", and the status line kept as it is today,
     "Called for heat — the burner is not lit right now".

   **Recommended: (ii)** — "waits" says the burner will light, and the plugin cannot know it: the
   boiler's own anti-cycling, its room thermostat or limit, a fault, or VT's call with no room open
   (the case that started this item) may keep it off. (ii) says only what the plugin sees, and
   keeps a text users already know.
2. 🔒 **D2 — Which branch of a circuit feeding both radiators and a floor took water, on a past
   moment.** Live, the page can tell from `calling_zones` and each zone's emitter; the recorder keeps
   only `calling_circuits`, so a moment of the last 24 h cannot.
   - **(a)** Frontend only: R3's rules 4–5; on a past moment without `calling_zones` the circuit's
     supply is drawn to its tee as the circuit's state says, and neither branch — the page does not
     claim which; the words stay the circuit's.
   - **(b)** A small Python part (step W31.2): **Calling for heat** gains a recorded attribute
     `calling_emitters`, `{circuit id: [kinds]}` for the circuits `calling_circuits` names, the
     kinds sorted, each once, from `floor` (a calling room wholly on the circuit, underfloor),
     `radiator` (wholly on it, radiator or convector — the drawing's two branches) and `unknown` (a
     calling room on more than one circuit: which of its devices is open is not known); the page
     reads it by R3's rule 3, live and past alike. History from before the update has none: there
     (a)'s drawing.

   **Recommended: (b)** — a floor's cycle beside radiators is a common case, and a look back at it
   is what the last 24 h are for; the change is one display attribute, nothing of control's
   decisions.
3. 🔒 **D3 — Who writes the frontend tests.** The guard of the subagents
   (`.claude/agents/hooks/sb_guard.py`, local to this machine, `WRITE_ROOTS` at lines 26-45) lets
   `sb-test-writer` write only `tests/` and `.tmp/`; the page's vitest files are
   `frontend/src/*.test.ts` (inside the coder's `frontend/src/`), and `frontend/e2e/` and
   `frontend/preview/` (the Playwright suite and the page's sample) are in no role's area. The
   guard matches **path prefixes only** (`_allowed`, line 132: a root ending in `/` matches any path
   under it, any other root the exact path), so `frontend/src/**/*.test.ts` cannot be written as a
   root. Likewise `sb-docs-writer` writes Home Assistant's translations, not the page's
   (`custom_components/vtherm_smart_boiler/frontend/translations/`, the coder's area).
   - **(a)** The owner has the guard extended (a change to `.claude/`, outside the repository and
     outside the planner's area): the tests role gains `frontend/e2e/` and `frontend/preview/` as
     roots, and a **suffix rule** — a path under `frontend/src/` ending in `.test.ts` — with the
     coder's role refused those same paths; `test_sb_guard.py` gains the cases (the test writer
     may and the coder may not write `frontend/src/boiler-now.test.ts` and
     `frontend/src/sub/x.test.ts`; the test writer may not write `frontend/src/boiler-now.ts`,
     `frontend/src/x.test.tsx` or `frontend/src/test.ts`) and is run before use. The tests then come
     from the plan and not from the new code, as the flow wants; the coder writes the page's
     translations in both languages and the docs critic reads their Polish.
   - **(b)** No guard change: the coder writes the vitest tests **in a separate run**, given only
     this plan (not its own code's diff), before or beside the code run; the main session writes
     the Playwright part and the preview's states (W31.6).

   **Recommended: (a)**; (b) is the fallback if the guard's change waits.

## Steps

Order: W31.1, then W31.2 (if D2 b) beside it, then W31.3 and W31.4 (one coder after the other: both
change the page's translations); W31.5 beside W31.1–W31.4, from this plan; W31.6 and W31.7 last.

- **W31.1 The reading, one pure function** ✅ (`sb-coder`; `frontend/src/boiler-now.ts`, new;
  `frontend/src/live.ts` for one optional field). No Home Assistant call, no write; nothing but the
  states and the installation. Its interface, exactly:

  ```ts
  // live.ts, LiveInputs gains one optional field:
  //   /** The states are a past moment's (the Overview's picked moment); absent: now. */
  //   past?: boolean;

  /** R1: on, off, not known, not picked. */
  export type Reading = "on" | "off" | "unknown" | "none";
  /** R2. */
  export type Burner =
    | "heating" | "hot_water" | "lit_unknown" | "hot_water_unlit" | "waiting" | "idle" | "unknown";
  /** R3: where the three-way valve sends the water. */
  export type ValveSide = "heating" | "hot_water" | "unknown";
  /** R3: a circuit's, or a branch's, room devices. */
  export type Open = "open" | "closed" | "unknown";
  /** R4. */
  export type CircuitState =
    | "heat" | "flows" | "bypass" | "no_room" | "rooms_unknown" | "heat_unknown" | "none";

  export interface BranchesNow {
    radiator: Open;
    floor: Open;
  }

  export interface CircuitHeat {
    id: string;
    /** R3's rules 1–5; "unknown" for every circuit while rooms are not known. */
    open: Open;
    /** R3's branches; a circuit of one kind: its kind's = `open`, the other "closed". */
    branches: BranchesNow;
    /** A mixing valve the plugin closed for safety that closes (R3 rule 1). */
    safetyClosed: boolean;
    state: CircuitState;
    /** Drawn in the heated colours: `state === "heat"`. */
    heated: boolean;
    /** Drawn with the dashes: pump "on", valve "heating", `open === "open"`. */
    moving: boolean;
  }

  export interface BoilerNow {
    /** Now (true) or a past moment (false): Signal problems is read only now. */
    live: boolean;
    call: Reading;
    flame: Reading;
    hotWater: Reading;
    chMode: Reading;
    pump: Reading;
    /** R2: the boiler surely has no hot water. */
    noHotWater: boolean;
    burner: Burner;
    valve: ValveSide;
    /** The boiler's supply and return headers heated: burner "heating". */
    heatingHeated: boolean;
    /** The headers moving: pump "on" and valve "heating". */
    heatingMoving: boolean;
    /** The tank's loop heated: burner "hot_water". */
    tankHeated: boolean;
    /** The tank's loop moving: pump "on" and valve "hot_water". */
    tankMoving: boolean;
    /** Calling for heat there with a number as its state. */
    roomsKnown: boolean;
    /** In the installation's order, every circuit once. */
    circuits: CircuitHeat[];
  }

  export function boilerNow(inputs: LiveInputs, live: boolean): BoilerNow;
  ```

  Callers pass `live = inputs.past !== true`. The mixing valves' safety closes are read from
  **Control state** as `schematicView` reads them today (`mixingNow`, `mixingFor`). Exported for
  W31.3 and W31.4 alongside it: `heatStateOf(now: BoilerNow): HeatState` (R5's last column).
- **W31.2 The branches recorded** ✅ (Opus coder: `control.py` is on the control path; Python; only
  with D2 b). `ControlStatus` (`control.py:920-935`) is frozen and holds tuples: it gains
  `calling_emitters: tuple[tuple[str, tuple[str, ...]], ...] = ()` — pairs of a circuit id and
  its sorted kinds, in the order of `calling_circuits`. `_call_shown` (`control.py:5176-5199`)
  builds it from the same calling zones and installation as `calling_circuits`: per circuit named,
  each calling zone on it gives `unknown` where that zone is on more than one circuit of the
  installation (or lists `devices`), else `floor` for `EmitterType.UNDERFLOOR`, `radiator` for
  radiator and convector. `DemandCountSensor` (`sensor.py:1035-1056`) shows it as a dict
  `{circuit id: [kinds]}`, built there only, recorded (not in `_unrecorded_attributes`). Nothing
  else reads it; control's decisions do not change. The diagnostics dump `asdict(status)`
  (`diagnostics.py:112`), so `calling_emitters` appears there as pairs: its test
  (`tests/integration/test_diagnostics.py`) is updated (W31.5). The attribute's name in Home
  Assistant's translations is W31.7's.
- **W31.3 The drawing** ✅ (`sb-coder`; `frontend/src/schematic.ts`, `schematic-card.ts`).
  `modeOf` and N22 go; `drawSchematic(installation, now: BoilerNow, warn)` takes W31.1's result
  instead of a mode and a set of active circuits: heated and moving per R3 and R4, each circuit by
  its `CircuitHeat`, each branch on its own. `CircuitDraw` gains `state: CircuitState`; `active`
  stays, true only for `heat`. `Schematic` gains `now: BoilerNow` (its `mode` and `flame` go or
  derive from it). `schematicView` calls `boilerNow(inputs, inputs.past !== true)`. The card gains
  a property `past` (boolean, default false) put into its inputs; the Overview sets it
  (`.past=${replay}`, `overview.ts:297-301`) and gives `past: this.at != null` to `liveView`. The
  boiler's words per R5; the legend per R6; the narrow list's words per R4. Comments that name N22
  or the call as heating are brought in line.
- **W31.4 The status and the words** ✅ (`sb-coder`; `frontend/src/live.ts`, `overview.ts`,
  `dashboard-widgets.ts`, the page's translations EN and PL). `heatState` gives way to
  `heatStateOf(boilerNow(inputs, inputs.past !== true))` (R5); the two new classes styled
  (`called_unknown` as `called`, `unknown` as `off`) in both places that style the flame. D1.1 as
  decided — with (a), one exported helper in `live.ts`,
  `controlStateText(code: string, homeAssistantText: string, t: Translate): string`, used by
  `statusView`'s title (`live.ts:151`) and the alarms widget's check point (`dashboard-widgets.ts:
  434-435`), and nowhere else words **Control state**'s code; D1.2 as decided. **Boiler now**'s
  circuits (`circuitsNow`) and their pill per R4. Every new key of "The texts" in
  `frontend/translations/en.json` and `pl.json`; `schematic.pause` removed.
- **W31.5 The tests** ✅ (per D3; from this plan, not from the code): below. With D2 b, the Python
  tests in `tests/` (`sb-test-writer`).
- **W31.6 The page in a browser** ✅ (the main session: it builds the page bundle where
  `frontend/node_modules` is a real folder, and runs the browser tests — heavy work). The preview
  (`frontend/preview/index.html`) maps a pump: `signals.pump_running` → a new entity
  `binary_sensor.pump`, **on by default**, beside `?flame=0`: `?pump=off|unknown|none` (`none`:
  the signal removed from the installation, as `?nomod` does for modulation, `index.html:379`),
  `?dhwsignal=none` (the hot-water signal removed), `?rooms=0` (no **Calling for heat**),
  `?stale=pump` (Signal problems says the pump stale). `frontend/e2e/page.mjs` and `dashboard.mjs`
  open the cases below.
- **W31.7 The docs** ✅ (`sb-docs-writer`): below, with Home Assistant's translations.

## Tests

Each asserts what the user sees and what the page does: the drawing's paths (which are heated,
which carry the dashes), each circuit's state and words, the boiler's words, the flame's class,
the legend — and that the page sends nothing (a fake `hass` whose `callService` fails the test).
Every input boundary has its wrong, missing and mixed-up cases (CLAUDE.md, "Negative tests").
Generic installations only (circuits "A", "B"; no installation's values).

### vitest — `boiler-now` (W31.1)

- **R1**, for each of `flame`, `dhw_active`, `ch_active`, `pump_running`: not picked (absent, `""`,
  a number); picked but absent from the states; `unavailable`; `unknown`; `""`; `ON`; `true`; `1`;
  `on`; `off`.
- **Signal problems, now** (`live` true): entry `stale`, `unavailable`, `not_mapped`, `"weird"`, `3`,
  `null` while the state is `on` → not known; `ok` while the state is `unavailable` → not known;
  `ok` while `on` → on; the map lacks the signal → the state counts; `signals` an array, a string,
  `null`, absent, Signal problems absent or `unavailable` → the state counts.
- **Signal problems, a past moment** (`live` false): Signal problems names the pump `stale`, the
  recorded pump is `on` → pump on, the water drawn moving (headers, the open circuit); likewise
  `unavailable` for the flame with the recorded flame `on` → burner from the flame.
- **One entity for two signals**: `flame` and `pump_running` the same id, state `on` → both not
  known, burner not seen, nothing moving; `flame` and `dhw_active` the same → both not known, burner
  not seen (never hot water); `ch_active` and `pump_running` the same, flame `on`, hot water `off` →
  CH mode and pump not known, burner heating (CH not known), nothing moving.
- **The call**: Heat call `on`, `off`; absent or `unknown` → from Control state `heating`,
  `fallback` → on; `idle`, `not_allowed`, an unknown code → off; `unavailable`, `unknown` → not
  known; neither entity → not picked.
- **R2**: every row of the table; both modes set (flame on, hot water on, CH on) → hot water; flame
  on, hot water off, CH off → lit, for what not reported; flame off with the call on → waiting;
  flame off, call off, not known, not picked → idle; flame not known with the call on and off → not
  seen. The call alone never gives heating (call on, flame not picked → not seen).
- **No hot water** (flame on, hot water and CH mode not picked): `type: "single"` → heating;
  `type: null, dhw: "none"` → heating; `type: "combi", dhw: "none"` → lit, for what not reported;
  `boiler` absent, `{}`, `type: "SINGLE"`, `type: 3`, `type: null` with `dhw` absent, `"storage"`,
  `3`, `""` → lit, for what not reported; the valve's side then not known.
- **R3, the valve's side**: hot water on → hot water; hot water off → heating; hot water not picked
  on a tank boiler with the burner waiting and the pump on → not known: no path past the boiler
  moving, the boiler's pump green, circuits `none`; the same with the burner heating (flame on, CH
  on) → heating; no hot water (single) with hot water not picked → heating.
- **R3, rooms**: **Calling for heat** absent; its state `unknown`, `unavailable`, `"abc"` → rooms
  not known, every circuit `unknown`; a number with `calling_circuits` missing, a string, an object
  → rooms known, every circuit closed; holding non-strings, an id of no circuit, a duplicate → only
  real circuits, once; a circuit not named while `calling_zones` puts a calling room on it → closed.
- **R3, split rooms**: room R on A and B (one `entity_id` in both circuits' `zones`), live,
  `calling_zones` [R], `calling_circuits` [A, B] → A and B `unknown`; with S wholly on A also
  calling → A open, B unknown; a past moment without `calling_zones` or `calling_emitters` → A and B
  unknown (A holds a split room); a circuit C holding no split room, named → open.
- **R3, branches**: a circuit feeding both kinds with `calling_zones` naming a floor room wholly on
  it → floor open, radiator closed; naming only a split room → both not known; (D2 b)
  `calling_emitters` `{A: ["floor"]}` → floor open, radiator closed; `{A: ["floor", "unknown"]}` →
  floor open, radiator not known; `{A: ["unknown"]}` → A not known; `{B: ["floor"]}` with B not in
  `calling_circuits` → B closed; malformed — the map an array, `{A: "floor"}`, `{A: [3]}`,
  `{A: ["convector"]}`, `{A: ["Floor"]}`, `{A: ["floor", "floor"]}` → A by rules 4–5, branches not
  known, never open from it; a past moment without either → both not known. Zones missing an
  emitter → radiator.
- **R4**: every row reached, its state and its words. In particular:
  - **pump reported off**: burner heating, A open → `heat_unknown`, never `heat`; A closed →
    `no_room`; the headers heated, nothing moving, no crash;
  - **relay without a flame signal**: flame not picked, call on, rooms known, A open →
    `heat_unknown`; status `called_unknown`; the grey legend entry `legend_heat_unknown`, never
    `legend_idle`;
  - **flame on with hot water and CH mode not picked** (a boiler with hot water), A open →
    `lit_unknown`, A `heat_unknown`, nothing past the boiler moving even with the pump on;
  - a mixing valve closed for safety → closed (`no_room`, `bypass` or `none`), never `heat` nor
    `flows`; one that does not close → as its rooms say.
- **The case** (VT's power criterion met with no room device open, the burner off for minutes):
  call on, flame off, hot water off, pump on, rooms known, none open → burner waiting, every circuit
  `bypass`, nothing heated, the headers moving; the same with the pump not picked → nothing moving,
  every circuit `none`; with the pump not known → likewise.
- Pump on while the burner is heating and hot water off, A open, B closed → A `heat`, heated and
  moving; B `bypass`.

### vitest — the drawing (W31.3)

- Heated paths (`red`, `blue`, `mix`, `radOn`, `floorOn`, `coilOn`) empty unless the burner is
  heating (heating side) or hot water (tank's loop); `flow` empty unless the pump is on and the
  valve's side known; with the pump on and the burner waiting, `flow` holds the headers and the open
  circuits' paths while `red` is empty.
- Tank: hot water with the pump on → the coil moves, the heating side still; hot water with the
  flame off → coil still-coloured, moving only with the pump. Combi: the tap's arrows move while
  hot water is on, whatever the pump.
- A circuit feeding both: only the open branch heated or moving; a branch not known → the supply to
  the tee as the circuit, both branches still.
- The boiler's pump mark green only with the pump on; a circuit's own pump and its mixer's valve
  green only while its water moves; the three-way valve's ports likewise, on the moving side only.
- The boiler's words for every row of R5 and both D1.2 texts as decided, in English and Polish
  (key present, no raw key shown).
- The legend for the pump on, off, not picked (its text names the settings path), not known; the
  grey entry for a known and an unseen burner.
- The text alternative names only the circuits in `heat`; "none" otherwise.
- A past moment through the card's `past` property: Signal problems ignored (as above).
- The tests that assert the old rules (`schematic.test.ts:94-104` for `modeOf`, `:944` for N22,
  and the others that draw a circuit taking heat from the call alone) are rewritten to the new
  ones, not deleted.

### vitest — the status and the words (W31.4)

- `liveView`'s `heat` for every row of R5, with the flame not picked, unavailable, stale (now),
  stale with the recorded flame on (a past moment, `past: true`).
- D1.1 as decided: with (a), `controlStateText` and its three places — the hero's title, **Boiler
  now**'s control line, the alarms widget's check point — for `heating`, `fallback`, `idle`,
  `not_allowed`, an unknown code (Home Assistant's text kept), and an empty code.
- **Boiler now** (`dashboard-widgets.test.ts`): the strong line, the control line, the flame's
  class, each circuit's pill and words (R4); the Overview's hero (`overview.test.ts`) likewise.
- A past moment (states as the recorder keeps them: no `calling_zones`, no `signals`, no
  `heating_on`) draws per D2 and reads the signals as their recorded states say.

### Python (W31.2, only with D2 b)

- `calling_emitters`: one radiator room open → `{A: ["radiator"]}`; a convector → `radiator`; a
  floor and a radiator on one circuit, both calling → `["floor", "radiator"]`; a room split across
  A and B calling → `{A: ["unknown"], B: ["unknown"]}`, and with a floor room wholly on A calling
  too → `{A: ["floor", "unknown"], B: ["unknown"]}`; no zone known → `{}`; a calling zone on no
  circuit → left out; a zone not calling → its circuit absent; recorded (not in
  `_unrecorded_attributes`); `ControlStatus.calling_emitters` a tuple of pairs of a string and a
  tuple (no list or dict in the frozen status); the sensor's attribute a dict of lists.
- Diagnostics: `status.calling_emitters` present as pairs, the redaction as before
  (`test_diagnostics.py`).
- Nothing in control changes: the existing control tests pass unchanged.

### Playwright (W31.6)

On the page's sample at 1280 and 390 px, EN and PL, the layout checks as today, and for each of:
called and burning with the pump on (the default); called, the burner not lit, the pump on (the
case); hot water; pump not picked; pump stale; hot-water signal not picked with the burner not lit;
rooms not known (no **Calling for heat**) — the Overview's drawing and status, and **Boiler now**
in the dashboard: no error, the words of R4–R6 present, no text cut.

## J4

DB1 (`devenv/j4/vt_dashboard.py`) mounts **Boiler now** in the real VTherm Dashboard and checks it
draws without an error; it does not check what the drawing shows. No scenario in `devenv/j4/*.py`
reads the drawing's content. What covers the change: the vitest and Playwright cases above. The
test bench's simulator publishes `pump_running` with its overrun
(`sim/custom_components/boiler_sim/binary_sensor.py:21-22`, mapped by
`devenv/j4/setup_instance.py:96`), so the owner sees the moving water there when looking.

## The docs to change (W31.7, English and Polish alike)

- Home Assistant's translations, `custom_components/vtherm_smart_boiler/translations/en.json` and
  `pl.json`, the description of **Pump running** (`:85` and `:633` in each; principle 11: what it
  does now): it also decides whether the Boiler page draws the water moving. English: "On while
  the heating pump runs, where the boiler reports it (many do not). It turns on the low-flow
  warning: every valve closed while the pump runs. The Boiler page draws the water moving only
  while it is on; without it, no water is drawn moving." Polish by the docs writer, plain words.
- With D2 b: the attribute's name under `entity.sensor.demand_count.state_attributes`
  (`translations/en.json:1892-1901` and its twin): `calling_emitters`, English "Emitters calling,
  by circuit", Polish by the docs writer. If a test requires the name at W31.2's commit, the coder
  adds the English one there and the docs writer the Polish.
- `docs/en/user-guide/user-guide.md` and `docs/pl/user-guide/user-guide.md`, §4.12: the Overview's
  row (the installation's drawing: heated only while the burner burns for heating, moving only
  with a pump signal, into the rooms' circuits with a device open; the words of R4; the flame's
  states of R5; D1); "In the VTherm Dashboard", **Boiler now** (the same words and the control line
  per D1).
- The same guide, §12.4, **Pump running**: with it, the installation's drawing shows the water
  moving; without it, nothing is drawn moving. No recipe for standing in a missing signal (below,
  "Out of scope").
- `docs/en/technical/technical.md` and `docs/pl/technical/technical.md`, §2 (the page's cards): the
  schematic's rule as now (`boiler-now.ts`, the signals it reads, a past moment without Signal
  problems, `calling_circuits` and — D2 b — `calling_emitters` recorded).
- `README.md` and `README.pl.md`, "How it looks": "the water moving where a circuit takes heat" →
  heated where a room the plugin sees takes heat, moving where a pump signal says so.
- `CHANGELOG.md`, `[Unreleased]`: one entry (the owner's format, Changed).

The page's Polish texts are the coder's (W31.4), per D3.

## Out of scope

- The pump's overrun counted, and a plug's power as a pump or burner signal inside the plugin (W10,
  W24, `plan-0.3.md`). Valves held open through the overrun (W9).
- **Recipes that stand in a missing pump or burner signal** (a smart plug's power made a binary
  sensor with Home Assistant's Threshold helper): left to W24 and W10, which weigh them — a plug in
  the boiler's supply that switches off stops the boiler and its frost protection.
- The CH-enabled read-back on the drawing: the call is the plugin's **Heat call**; whether the
  boiler took it stays control's read-back, on **Status and alarms** and in the journal.
- The boiler's electric power as proof of a relay's burner (X8 stays as it is): a relay without a
  flame signal reads "the plugin does not see the burner".
- A room's device open within its cycle: the plugin counts a room as calling by VT's device state
  where VT gives it, else by its duty or valve (Facts, "Assumed"); the drawing takes that count.
- Signal problems on a past moment (unrecorded, not watched); entities the recorder keeps nothing of
  take their live state on a past moment (`statesAt`), as every part of the Overview does.
- Rooms in "Monitoring only": the plugin counts rooms only under control, so there the circuits read
  "the plugin does not see this circuit's rooms now" wherever the burner may heat (R4, row 12) and
  "takes no heat" where it is known unlit, where N22 drew the only circuit heated. Counting rooms
  without control is for the monitoring mode's future (`plan-0.3.md`, "Releases after 0.2.5").
- **Boiler now**'s "Hot water" row and the flame tile (they report the boiler's DHW mode and flame
  as they are), the timeline's lanes, the Burner tab.
- VT's power sum by room (W23), anti-cycling (W2, W5), the rooms' pulses known ahead (W8).
- The README's pictures: retaken from the test Home Assistant with W30's D3 (`plan-0.2.5.md`,
  item 2), where `pump_running` is mapped.
