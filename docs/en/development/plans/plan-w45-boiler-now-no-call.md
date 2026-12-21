# Plan W45 — "Boiler now" once the rooms stop calling

Status: where this item stands is on [the board](../plan.md).

A short step plan for a change of the page only. Nothing changes in control or in what is written
to a boiler.

## What changes on the page

1. **The rooms have stopped calling and the flame is still lit.** Today the boiler says "burning ·
   heating" and moving water runs into pipes that lead nowhere. Then: no moving water on the heating
   side, the pump's green mark, and the boiler says **burning · no room calls**.
2. **The flame is out and the pump still runs.** Today the same dead end, unheated, and the boiler
   says "idle". Then: no moving water on the heating side, the green mark, and **idle · the pump
   runs**.
3. **A room calls again and the boiler stands.** The water into the open circuit stays as it is
   drawn today. New: the line beside the drawing says why the boiler stands: VT's central boiler
   does not call, it waits its activation delay, or the boiler reports a fault.

Also, with several circuits, the dashes stop at the last one the water enters. Today they always
run to the last circuit of the installation, open or not.

## Start here

W45-D1 is settled, below. The owner gave the word to build it on 2026-12-21, and every step is
done. The rules, the table and the tests below are written for the settled answer.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md), group H (the owner, 2026-12-21).
- It changes two approved rules: in [`plan-w31-boiler-now.md`](plan-w31-boiler-now.md), R4, rows 3,
  7 and 10 ("the headers move"); in [`plan-0.2.6.md`](plan-0.2.6.md), W35-D1, "the boiler's own
  pipes move … even where no room device the plugin sees is open". The rest of both stands.
- The plan's critique of 2026-12-21, each point checked in the code first: VT's helper (B1), rooms
  not known (W45-D1), the reason only while rooms call (W1), the plugin's own texts reused.
- Raw notes: `research/2026-12-21-w45-boiler-now-no-call-notes.md` (git-ignored).

## The owner's decisions (2026-12-21, settled)

- The simplest version: nothing remembered from the last call, no time limit, nothing new from the
  plugin, the page only.
- The heating side's dashes run only as far as the last circuit the water moves into. Where it
  moves into none, there are none, and the pump's green mark alone says that it runs. The circuits'
  words and the tank's loop stay.
- "burning · no room calls" only where the rooms are known and none calls.
- The Heat call's reason is said while rooms call and the boiler stands, as for the outdoor cut-off.
- Accepted cost: while a room's valve closes after its call, its water is not drawn.

## Facts

Verified by reading the code on `qas` 6d564213; nothing was run. Page files are in
`frontend/src/`, plugin files in `custom_components/vtherm_smart_boiler/`.

1. **Movement.** `movesOn` (`boiler-now.ts:294-298`) says whether water moves on a side.
   `heatingMoving` is that answer alone (`:314`); a circuit's `moving` also needs a room open in it
   (`:407`). `drawSchematic` puts the dashes on the whole of both headers (`schematic.ts:561-564`),
   up to the installation's last circuit. The three-way valve's ports follow the same readings
   (`:588-590`).
2. **The pump's mark** is green with the signal on, or while a side moves (`schematic.ts:571`). With
   no pump signal picked it hangs on `heatingMoving`, so it needs a reading of its own.
3. **Colour** is apart from movement: the headers are heated while the burner burns for heating
   (`heatingHeated`). This plan does not change it.
4. **The boiler's words** are `boilerWords` (`schematic.ts:307-319`). **The status line** is
   `heatWords` (`live.ts:158-160`): Boiler now's strong line (`dashboard-widgets.ts:910`) and the
   Overview's flame tooltip (`overview.ts:368-369`). The cut-off's sentence takes its place only
   where the burner is not lit or not seen (`live.ts:168`), and opens the Overview's detail.
5. **The Overview already lists Control state's reasons** under its title (`live.ts:132-139`), the
   delay and the fault among them, but not that rooms call. Boiler now lists none.
6. **Everything needed reaches the page**, by Home Assistant's states and the entities the
   installation answer names (`websocket_api.py:292-293`):
   - **Heat call** with `call_reason` (`binary_sensor.py:410`), recorded too;
   - **Calling for heat** with `calling_zones` and `calling_circuits` (`sensor.py:1057-1066`);
   - **Control state** with `unknown_zones`, the rooms not known now (`sensor.py:952`), not
     recorded (`:907`);
   - VT's helper, `heat_demand`, which today only the 24-hour chart reads (`timeline.ts:52, 104`).
7. **A count of 0 does not mean that no room calls.** It covers the rooms VT handed to the plugin and
   known now, a room in its grace period by its last answer (`core/demand.py:70-83`).
   `unknown_zones` comes from the same list (`control.py:3607-3612`). A room that VT counts and has
   not handed over is in none of them. Only VT's helper shows it.
8. **A room split between two circuits** by its devices leaves both circuits "unknown" while it
   alone calls, never open (`boiler-now.ts:369-388`).
9. **"Monitoring only"** has no control unit (`__init__.py:187`), so no **Calling for heat**: the
   rooms are never known there. With control only switched off, they are still counted.
10. **A circuit run by other automation** may ask by its own entity, with no room calling
    (`core/controller.py:1356-1357`). The page is not told which circuit asks.
11. **An installation without circuits** is a configuration error (`core/installation.py:280-281`);
    the page must still draw without a crash.

The reasons the Heat call may give (`core/boiler_call.py:25-35`, their order `:65-80`):

| `call_reason` | Meaning | Shown, while **Calling for heat** is above 0 |
|---|---|---|
| `below_threshold` | rooms call, VT's central boiler does not | yes |
| `activation_delay` | VT's central boiler waits its activation delay | yes |
| `boiler_fault` | the boiler reports its own fault, heating kept off | yes |
| `outdoor_cutoff` | VT calls, the outdoor cut-off holds heating off | as today, by W33's own rule |
| `no_demand` | nothing calls | no |
| `not_controlling` | the plugin does not decide the heating now | no: "Control: …" beside it says so |
| `waiting_data` | cannot tell yet | no: the same |
| absent, `null`, no string, any other word | not given, or a newer version's | no; the word itself is never shown |

## The rules

- **K. A circuit is known closed** where the plugin closed its mixing valve for safety. Otherwise,
  where the rooms are known, it is not open, `calling_circuits` is a list that does not name it, and
  no room on it is in `unknown_zones`. Where `unknown_zones` cannot be read now, only a safety close
  is known. For a past moment, which does not hold that list, the recorded circuits decide.
  Where a room named as calling, or now as not known, is on no circuit of the page, only a safety
  close is known: that room may send water where the page cannot tell (added after the code's
  critique: a room added while the page stays open, or one assigned to no circuit).
- **M1.** The water moves on the heating side where `movesOn` says so. It is drawn moving into each
  open circuit as today. The headers' dashes run from the boiler to the supply of the last circuit
  drawn moving, and back from that circuit's return.
- **M2.** Where every circuit is known closed, nothing moves on the heating side: no dashes from the
  boiler on, and no port of the three-way valve green. This also holds with a bypass or low-loss
  header ticked in the settings. Where no circuit is open and at least one is not known, the headers
  move to the last circuit of the installation, as today (W45-D1 b).
- **M3.** The pump's mark keeps today's rule: green with the signal on, or, with no signal picked,
  while the burner burns for heating or hot water.
- **M4.** Colours, circuits' words, the tank's loop and a combi's tap do not change.
- **B1.** "burning · no room calls" is said only while the burner is `heating` and **all** of these
  hold: it is now, not a past moment; **Calling for heat** is 0; its `calling_zones` and
  `calling_circuits` are empty lists; **Control state**'s `unknown_zones` is an empty list; VT's
  helper is `off`. Anything else keeps "burning · heating". So with no helper picked, or one that is
  unavailable or unknown, the words are not said: a room the plugin does not see might call.
- **B2.** "idle · the pump runs" is said while the burner is `idle` and the pump signal is on,
  whichever way the three-way valve stands. The cut-off's own words come first.
- **W1.** The reason is read as the cut-off's is: the call reads off, and the reason comes from the
  entity the call was read from. It is said only while **Calling for heat** is above 0, and only
  while the burner is not lit or not seen. On the Overview it opens the detail, and the matching
  reason is not told twice (for `below_threshold` that is `no_demand`).

## The states

"Runs" means the pump signal is on, or, while the burner burns, no signal is picked. "Closed" and
"not known" are K's.

| # | Flame | Pump | Rooms and circuits | Heating side drawn | The boiler says | Status line |
|---|---|---|---|---|---|---|
| 1 | lit, heating | runs | a circuit open | heated; moves to the last open circuit | burning · heating | The burner is lit |
| 2 | lit, heating | runs | every circuit closed, none calls, VT's helper off | headers heated, nothing moves, pump green | **burning · no room calls** | The burner is lit |
| 3 | lit, heating | runs | every circuit closed, but a room calls behind a valve closed for safety, or the helper is not off | as 2 | burning · heating | The burner is lit |
| 4 | lit, heating | runs | none open, one not known: only a split room calls, or a room is not known or in its grace period | heated; the headers move to the installation's last circuit, as today | burning · heating | The burner is lit |
| 5 | lit, heating | runs | no room known, or "Monitoring only" | as 4 | burning · heating | The burner is lit |
| 6 | lit, heating | stands, or its signal is not known | any | heated, nothing moves, pump grey | as 1 to 5, by the rooms | The burner is lit |
| 7 | lit, hot water | any | any, none calling too | still and grey; the tank's loop or the tap as today | burning · hot water | The burner is lit |
| 8 | lit, purpose not reported | signal on, valve known to stand to heating | any | unheated; moves as in 1, 2 or 4 | burning · heating or hot water not reported | The burner is lit |
| 9 | out, boiler called (also by the hold of VT's "off") | signal on | any | unheated; moves as in 1, 2 or 4 | called · the burner is not lit | as today |
| 10 | out, not called | signal on | some call | unheated; moves as in 1, 3 or 4 | **idle · the pump runs** | **the reason**, else "The boiler is not heating" |
| 11 | out, not called | signal on | none calls, or not known | none calls: nothing moves, pump green; not known: unheated, as 4 | **idle · the pump runs** | The boiler is not heating |
| 12 | out, not called | stands, not known, or no signal picked | any | nothing moves, pump grey | idle | as 10 or 11, by the rooms |
| 13 | out, the outdoor cut-off holds (frost calls too) | any | any | as 10 to 12 | VT calls · held off, warm outdoors | the cut-off's sentence, as today |
| 14 | out, hot water on | any | any | still; the tank's loop as today | hot water · the burner is not lit | as 10 or 11, by the rooms |
| 15 | not seen: no flame signal (a relay often), or not known | any | any | unheated; moves as in 1, 2 or 4, only with the pump signal on and the valve known to stand to heating | as today | **the reason** while rooms call, else as today |

Where the plugin cannot tell which way the three-way valve stands, nothing moves past the pump, as
today; row 10's and 11's words still hold. With control switched off, the rows hold and no reason is
said. VT's own frost protection is a room calling. The boiler's own, with no room calling, is row 2,
and so is a circuit of another automation asking alone: no room calls then either.

With only the first of several circuits open, the headers' dashes stop at it. With only the last
open, they pass the closed ones, which stay still.

## The texts

New and changed in the page's `frontend/translations/en.json` and `pl.json` of the plugin:

| Key | English | Polish |
|---|---|---|
| `schematic.burning_no_call` (new) | burning · no room calls | pali · żaden pokój nie woła |
| `schematic.idle_pump` (new) | idle · the pump runs | stoi · pompa pracuje |
| `schematic.legend_no_pump`, `legend_no_pump_relay` (their first sentence) | No pump signal: while the burner burns, water is drawn into the circuits where a room is open, or for hot water, if the page knows what it heats | Brak sygnału pompy: gdy palnik pali, woda płynie na rysunku do obiegów, w których pokój jest otwarty, albo na ciepłą wodę, jeśli strona wie, co grzeje |

`legend_no_pump` keeps "; with a pump signal, after a burn too." („; z sygnałem pompy także po
paleniu.”), and both keep where to pick the signal. The **Pump running** field's description
(`translations/en.json:91, 648`, the same lines of `pl.json`) says the same in place of "water is
drawn moving while the burner burns".

*As built, both shorter.* The two legend lines above made the widget's drawing wider than the 540 px
it may take, and the field's description ran past the 240 characters a description may have. They now
begin "No pump signal: water moves only while the burner burns, to circuits with an open room or to
hot water, if the page knows which." („Brak sygnału pompy: woda płynie tylko, gdy palnik pali: do
obiegów z otwartym pokojem lub na c.w.u., jeśli wiadomo, dokąd.”); the field says the same in one
sentence.

**The three reasons get no new key.** The plugin has their texts, under `call_reason` of the Heat
call (`translations/en.json:1893-1903`): "Rooms call, VT's central boiler does not", "VT's central
boiler waits its activation delay", "The boiler reports a fault", and their Polish. The page can
reach them as the journal does (`journal-view.ts:314`):

- the Overview already loads the plugin's texts and hands two readers to `live.ts`
  (`overview.ts:247-250`): a third, `callReasonText`, goes beside them;
- **Boiler now**'s widget gives none today (`dashboard-widgets.ts:875`). It loads them as the alarms'
  widget in the same file does (`:239-249`).

Until they are loaded, or where one is missing, the line stays "The boiler is not heating", or, with
the burner not seen, today's words.

## Decision

### W45-D1 No circuit known open, and at least one not known

**Settled: (b)**, on 2026-12-21 from published guidance, by the owner's rule of that day (the
literature first, the owner where it is silent); the owner may overrule it. U.S. Nuclear Regulatory
Commission, *Human-System Interface Design Review Guidelines*, NUREG-0700, Rev. 3 (2020): a display
shows the equipment's actual status, apart from what is demanded (1.1-15); it gives no false
indication of the plant's status (5.2-3); and information that is not validated is shown as such
(5.2-4). Here the pump or the burner is known to move water, so headers drawn still would be false,
and the circuit already says in words that its rooms are not known. Guidance for control rooms, used
by analogy. What was read: `research/2026-12-21-next-release-decisions-literature.md` (git-ignored).

This happens in three cases: only a room split between two circuits calls; one room is not known;
**Monitoring only**, where the rooms are never known. The settled rule does not name them.

- **(a)** No dashes, as with every circuit closed. Its costs: the water stands still during a split
  room's whole call, while it does flow; and an installation that only monitors never shows its
  heating water moving. The latter undoes the reason for W35-D1, to bring the moving water back.
- **(b)** The headers move there as today, to the installation's last circuit. Its cost: the dead
  end stays in these three cases.

The dead end is shown to be wrong only where every circuit is known closed.

## Settled by this plan (the owner may overrule)

- **The words are "idle · the pump runs"** („stoi · pompa pracuje”), not "pump overrun": a pump may
  run for other reasons too, such as frost protection, and the page sees that it runs, not why.
- **The reason is said in the status line only** (Boiler now's strong line, the Overview's detail and
  its flame's tooltip), not inside the boiler: there it would hide that the pump runs.

## Steps

W45.1, W45.2 and W45.3 run side by side from this plan. The interface, in `BoilerNow`:

- `heatingMoving`: the headers are drawn moving: `movesOn` says so, and a circuit is open or one is
  not known closed. The drawing ends the dashes at the last circuit `moving`; with none moving, at
  the installation's last circuit;
- `knownClosed: boolean`, on each circuit: K;
- `pumpAtWork: boolean`: M3;
- `noRoomCalls: boolean`: B1's conditions but the burner's;
- `stands: "below_threshold" | "activation_delay" | "boiler_fault" | null`: W1's reason, the
  burner's condition apart.

`LiveInputs` gets `callReasonText?: (code: string) => string`; `StatusView` gets `stands?: string`,
the sentence, beside `held`.

The preview's new switches (`frontend/preview/index.html`), on its two circuits, radiators first:

| Switch | What it sets |
|---|---|
| none of them | as today, with VT's helper `on`, `unknown_zones` empty |
| `calling=none` | **Calling for heat** 0, both lists empty; the helper `off`; the Heat call as it is (the hold) |
| `calling=first` | only the bedroom calls: count 1, the circuit `radiators` alone named |
| `unknown=1` | the bathroom, on `radiators`, in `unknown_zones` |
| `vt=on`, `vt=off`, `vt=unavailable` | the helper's state, over what the others set |
| `reason=below_threshold`, `activation_delay`, `boiler_fault`, `no_demand` | the Heat call `off` with that `call_reason`; **Control state** `idle` (`boiler_fault` for the fault) with the same; the helper `off` |

Existing ones go with them: `flame=0`, `pump=…`, `dhw=1`, `rooms=0`.

- ✅ **W45.1 — the code** (coder): `boiler-now.ts` (the readings), `schematic.ts` (the dashes' end, apart
  from the pipes' colours; the pump's mark; `boilerWords`), `live.ts` (the sentence, the Overview's
  detail), `overview.ts` and `dashboard-widgets.ts` (the plugin's texts), the comments that state the
  old rules, the texts above in English and Polish.
- ✅ **W45.2 — the tests** (test writer), below.
- ✅ **W45.3 — the preview's switches** (main session: no writing role owns the file).
- ✅ **W45.4 — the page built** (main session): `npm run build` where `frontend/node_modules` is a real
  folder, not a link; the built files in `custom_components/vtherm_smart_boiler/frontend/` committed;
  the settings' browser fixtures written anew (`UPDATE_E2E_FIXTURES=1`) for the field's description.
- ✅ **W45.5 — the critique** (code critic), its fixes, then the build again.
- ✅ **W45.6 — the documents** (docs writer, docs critic), below.
- ✅ **W45.7 — the small local tests once, then one pull request into `qas`** (main session).

## Tests

**Unit tests** (`boiler-now.test.ts`, `schematic-now.test.ts`, `live.test.ts`,
`outdoor-cutoff.test.ts`, `dashboard-widgets.test.ts`), each by what is drawn and said:

- Every row of "The states", in English and Polish: the dashes, both ports, the pump's mark, the
  colours, the boiler's words, the status line.
- The end of the dashes, measured at both headers: only the first of three circuits open, only the
  middle, only the last, first and last, none; with a mixed circuit and with one that feeds both
  kinds; with one circuit; with a tank, a combi, and no hot water.
- Known closed: a valve closed for safety while its room calls, also with rooms not known; one that
  does not close is not closed. A split room calling alone, one room not known, a room in its grace
  period, no room known: the headers move as today.
- No pump signal, burning, every circuit closed: no dashes, the pump still green, no port green.
- The tank's loop and the combi's tap: the same as before with every room state.
- The Overview's detail tells no reason twice and keeps the others.
- Existing tests that hold the old rule are changed, each naming W45, among them the W35 cases for
  "no room device is open". Those for "the rooms are not known" stay as they are.

**Negative tests.** The outcome at control's level is always the same: the page calls no service.
Each also asserts no crash, and no `undefined`, `NaN`, key or raw code on the page.

- **"no room calls" never said** where VT's helper is on with a count of 0, not picked, missing,
  `unavailable`, `unknown` or any other word; where **Calling for heat** is missing, `unknown`,
  `unavailable`, empty, a word, `NaN`, negative or above 0; where it is 0 but `calling_zones` or
  `calling_circuits` is not empty, missing or no list; where `unknown_zones` holds a room, is
  missing, `null`, a string or an object; where **Control state** is missing or unavailable; at any
  past moment, also one whose entity falls back to today's attributes.
- **The dashes kept** where a list K needs is missing or no list: no circuit is known closed then.
- **"idle · the pump runs" never said** where the pump signal is off, not picked, `unavailable`,
  stale by Signal problems, or shares its entity with another signal.
- **No reason said** where the count is 0, missing or no number, for each of the three; where the
  reason is absent, `null`, a number, a list, an unknown word, `no_demand`, `not_controlling` or
  `waiting_data`; where the call is on; where the flame burns; where the plugin's texts are not
  loaded or lack it.
- **Mixed-up:** a circuit named that does not exist, named twice, or listed out of order; a reason
  on **Control state** that differs from the Heat call's (the Heat call's holds); an installation
  with no circuits.

**Browser tests** (`frontend/e2e/now.mjs`, run by `page.mjs` and `dashboard.mjs`, so on the Overview
and in the VTherm Dashboard, at 1280 and 390 px). Each looks for its words, the dashes, the ports
and the pump, and that no text is cut in the boiler's body:

| Case | Row | Query |
|---|---|---|
| `now-no-call` | 2 | `&calling=none` |
| `now-no-call-vt-on` | 3 | `&calling=none&vt=on` |
| `now-no-call-room-unknown` | 4 | `&calling=none&unknown=1` |
| `now-first-circuit` | 1 | `&calling=first` |
| `now-idle-pump` | 11 | `&flame=0&calling=none&reason=no_demand` |
| `now-stands-threshold`, `-delay`, `-fault` | 10 | `&flame=0&reason=below_threshold` and so on |

`now-rooms-unknown` gets its expected water: moving. The reasons' words are read from the plugin's
own translations, which `pageText` does not read today. The run's new screenshots are looked at in
both sizes; the repository keeps no reference pictures of them.

**Python:** `tests/test_frontend.py` (the built page, the page's texts in both languages),
`tests/test_translations.py`, `tests/test_settings_texts.py`,
`tests/integration/test_e2e_fixtures.py`. No Python code changes.

## J4

None of the scenarios shows these states. The only one that opens the drawing in a browser is DB1
(`devenv/j4/vt_dashboard.py`, `vt_dashboard.mjs`): it checks that **Boiler now** mounts and draws
without an error, not what it shows, and it brings no boiler state about. It is named in the pull
request because the widget's code changes. What the states show is covered by the unit and browser
tests above.

## The documents (English and Polish alike)

- **User guide:** 4.12, "The drawing" (`user-guide.md:1715-1760`), in place of "The boiler's own pipes
  move while it burns for heating, even where no room is open": the water is drawn into the circuits
  where a room is open; where no room the plugin counts calls, only the pump's green mark is left;
  where the plugin does not see a circuit's rooms (**Monitoring only** too), the boiler's own pipes
  still move. The boiler's two new words, with "no room the plugin counts" explained. A closing
  valve's water is not shown. **Boiler now** (`:1990-2010`): the line that says why the boiler
  stands. **Pump running** (`:3269-3275`): as the field's text.
- **Pictures:** none to retake for this item. `overview-*.png` and `dashboard-boiler-now-*.png` show
  a boiler burning with every circuit taking heat, and that view does not change.
- **`literature.md`:** the guidance of W45-D1, with what is taken from it.
- **The board**, its Polish twin, and this item's line in `plan-0.3.md`: a link to this plan, put in
  with the plan itself (`tests/test_docs.py` asks one board row for every plan).
- **The changelog**, `[Unreleased]`, **Fixed**:

  > **Boiler now, once the rooms stop calling**: moving water is drawn only as far as the last
  > circuit it enters; where every circuit is closed, only the pump's green mark shows it runs. The
  > boiler says **burning · no room calls** or **idle · the pump runs**. While rooms call and the
  > boiler stands, the line beside says why: VT's central boiler does not call or waits its
  > activation delay, or the boiler reports a fault. Before, moving water ended nowhere, and nothing
  > said why. Where the plugin does not see the rooms, the drawing is as before. Control is
  > unchanged.

## Out of scope

- Control, the hold of VT's "off", the Heat call and its reasons, any new entity or attribute.
- Remembering the last call, a time limit, or a guess at a closing valve's water.
- Showing which circuit run by other automation asks for heat: the page is not told (fact 10). With
  no room calling, its water is not drawn.
- A circuit feeding both kinds whose two branches are not known (old history): its supply is drawn
  up to the split, as today.
- The words "called · the burner is not lit" and "burning · heating or hot water not reported".
