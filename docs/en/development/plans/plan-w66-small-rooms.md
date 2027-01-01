# Plan W66 — A room too small to heat alone

Status: where this item stands is on [the board](../plan.md).

## In short

- W61's limit of open valves (Smart Boiler, "SB", starts only with enough valves open) counts an open
  relay as 100 %. So one bathroom radiator on a relay may start the boiler alone, and the boiler
  starts and stops on a load far too small for it.
- The user may mark such rooms, with a relay or with a valve in percent. A marked room counts for the
  limit only together with others.
- Near freezing a marked room may heat alone after all, unless the user switches that off.
- Nothing changes for anybody who marks no room. Like the limit, it needs a Versatile Thermostat
  ("VT") that asks a decider (VT 14) and the choice "Yes, hold heating and alarm".

## Where this comes from

- The owner, 2027-01-01, 15:10 UTC: a relay should have a definition, something like "too small to
  heat alone". At 16:14 UTC, asked to choose: it is a protection, so the user may choose to have it
  ignored at the freezing threshold.
- [W61's plan](plan-w61-enough-flow.md) (the limit, its rules R1 to R12, "the guard" in the code). Its
  rules hold here; this plan names them and does not repeat them.
- Notes (git-ignored): `research/2027-01-01-small-rooms/brief.md`; the trials in
  `research/2027-01-01-low-flow-alarm/mixed-power/`.

## The owner's decisions

| # | Decision | State |
|---|---|---|
| D1 | A mark on a room, on or off; no weight and no number for a relay | our reading of the 16:14 answer, **to be confirmed** (W66-Q1) |
| D2 | The user chooses whether the mark is ignored near freezing; at first it is | the same |
| D3 | The low-flow alarm, the lock and W9's held valves stay as they are | told to the owner with D1 |

🔒 **No code before W66-Q1 is answered.**

- **W66-Q1. Is D1 with D2 what was meant?** (a) The mark, and the tick "Near freezing such a room may
  heat alone", on at first. (b) A weight for each relay instead: finer, but nobody knows the number
  for his radiator. (c) Nothing new: VT's own power threshold, set above the small room's power, does
  nearly the same (Facts, 9), but with no exception for frost. **Recommended: (a).**
- **W66-Q2. The texts** in "Texts" below, for approval with the plan. They can change while the code
  is built.

## Facts

Paths are under `custom_components/vtherm_smart_boiler/`, as of 2027-01-01 (`qas` 9a9c86e8).

Verified:

1. `core/valve_guard.py`: `_total` adds each device once, at its lower reading; a valve W9 holds, one
   behind a mixing valve that is shut, and a relay before its opening time count 0. `open_sum` (W9)
   uses the same `_total`. `_all_shut` is rule 6b.
2. `core/controller.py`: `_rooms_valves` builds the `GuardRoom`s, `_follow_guard` follows them. Both
   are called twice in a step that ends a burn with the guard free. Rooms outside the boiler on
   purpose get no zone, so they never ask, but their openings count.
3. `coordinator.py` (`_held_recorded`, `_hold_of`) takes every reason of "Heating held" but the least
   pause, the cut-off and the held valves as the limit's. A new reason of the limit needs no change
   there.
4. `core/limits.py` has the plugin's freezing numbers: `FROST_ALARM_LIMIT` 5 °C, `FROST_ALARM_RELEASE`
   7 °C, `room_temperatures` (fresh, and from −30 to 45 °C). `core/alarms.py` `UNKNOWN_HOLD_S`: an
   hour. `ZoneState.room_sensor_lost` says a thermometer cannot be trusted.
5. `control_config.map_control_entities` follows only single entities, so a list needs its own branch
   for a renamed or removed room.
6. `diagnostics._named_entities` looks into lists and tuples, not into sets: the new fields are tuples.
7. `tests/test_valve_guard_config.py` holds `GUARD_KEYS` to five keys and `__init__.py`
   (`_report_valve_guard`) unpacks five: the new keys stay out of it.
8. The reasons of "Heating held", "Heat call" and "Gives no heat" are an interface promised to others
   (user guide 4.16; `CODES_PROMISED` and `HELD_IN_ORDER` in the tests). Added to, never renamed.
9. Our trials, on made-up houses: burning for the bathroom alone fell from 6–11 minutes a day to 0,
   starts from about 12 to 11.6–12.1 a day. The bathroom was short by 0.5 K on average instead of 0.2,
   1.3 K in the worst house, and waited up to 8 hours. With three floors and two bathrooms the
   bathrooms were about 4 K too cold. VT's power threshold gave nearly the same.
10. The pinned VT 13.0.2 asks no decider; no file of `devenv/j4/` mentions the limit.

Assumed: VT 14's regular release hands rooms and openings over as its beta does (W61's facts); the
trials' houses stand for real ones only roughly. No maker or standard was found that gives a cap of
this kind: it is the plugin's own, provisional. The freezing numbers are those of the existing alarm.

## The rules

**S1. The cap.** The devices are split in two: those of marked rooms and the others. A device two
rooms name is a marked one only if **every** room naming it is marked: an unmarked room keeps its
right to heat. Each device counts as in W61 (fact 1). Then
`counted = others + min(marked, others)`. It is the sum for the start, for going on in a burn, and —
with every relay that is on taken in full — for "a relay is still opening".

- Only marked rooms open: 0. No start; a burn goes on for the wait, then stops.
- With the start at 50 and the stop at 25, the unmarked rooms must give 25 to start and 12.5 to go on.
- Rule 6b, the unread valves and the relays' times do not know the mark: a marked valve that is open
  is a way for the water.
- `open_sum` (W9) stays physical: no cap.

**S2. The state,** when the guard is not free, in this order:
`OPENING` (S1's sum with relays in full reaches the start) → `LOCKED` (W61's rule, unchanged) →
`SMALL_ROOMS`, new (some mark counts, and the sum with no mark and relays in full reaches the start)
→ `HELD`. So the new state says: it is the marks alone. In a burn the start sum is asked too, not the
stop sum: the question is whether heating could start without the marks.

**S3. Whose mark counts.** A room in the list, not outside the boiler on purpose, and not exempt by
S4. No mark counts at all where no unmarked room is left to wait for. An unmarked room is there if it
is not outside the boiler and tells an opening; until the guard has read every device once
(`GuardState.all_read`, at most 10 minutes after a start) one that VT has not started yet is there too.
Else a house whose other rooms were removed would never heat. A dead valve of an unmarked room still
tells (W61's sense): the marks go on, and the lock says what is wrong.

**S4. Near freezing,** with the tick on, per marked room:

| The room's temperature | Near freezing? |
|---|---|
| read, below 5 °C, trusted or not | yes |
| read and trusted, 7 °C or more | no |
| read and trusted, from 5 to below 7 °C | as before; with nothing before, yes |
| not read: none, not fresh, outside −30 to 45 °C, or not trusted and 5 °C or more | as before, for an hour; after it the room is exempt until a trusted reading |

- An exempt room counts as an unmarked one in S1. W61 still holds for it: a valve that opens to 30 %
  at most does not reach 50 alone.
- The hour runs from the first step without a reading; at a start of Home Assistant from the first step.
  The clock set back: the hour counts from now. The clock set forward may end it early: more heat, not
  less.
- Kept in memory only. A saved setting reloads the plugin and judges anew.
- The tick off: no room is ever exempt.

**S5. Stored values never put the limit out of use:** losing the boiler's protection for a bad list
would be worse. Not a list: no marks. An entry that is no text, or blank: left out, the rest counts.
Twice the same: once. The tick: only a stored `false` is off. What was left out goes into the log at
setup. The limit off: neither is read.

**S6. The journal does not chatter.** A marked relay calls and stops with each VT cycle. So a told hold
whose last cause is `small_rooms` ends only after 30 minutes with no hold, dated when it went; at
once if the boiler is called for heat or control lets go of the boiler. A change between
`too_closed` and `small_rooms` is told after 30 minutes; a change to or from `not_known` after 2, as
today. 30 minutes is ours, provisional: longer than VT's usual cycles.

## Interfaces

The coder and the test writer work from these names alone.

**Options,** in the section `control`; no migration:

| Key, constant in `control_config.py` | Type | Missing |
|---|---|---|
| `valve_guard_small_rooms`, `VALVE_GUARD_SMALL_ROOMS` | list of climate entity IDs | no marks |
| `valve_guard_small_frost`, `VALVE_GUARD_SMALL_FROST` | bool | `True` |

`GUARD_SMALL_KEYS` holds the two. `GUARD_KEYS`, `GUARD_DEFAULTS` and `GUARD_BOUNDS` stay as they are.
`parse_valve_guard` fills the two new fields of `GuardConfig`; its result's shape stays.
`unusable_small_rooms(data) -> bool` says whether S5 left anything out; `_report_valve_guard` logs it.

**`core/valve_guard.py`:**

- `GuardConfig.small_rooms: tuple[str, ...] = ()` (sorted, once each),
  `GuardConfig.small_frost_alone: bool = True`.
- `GuardRoom.small: bool = False`: the mark as it counts at this step (after S3 and S4).
- `GuardStatus.SMALL_ROOMS = "small_rooms"`; it is in `GuardState.holding`.
- `GuardState.small_rooms: tuple[str, ...] = ()`: the rooms whose mark counts now, whatever the status.
- `GuardState.all_pct: float | None = None`: the sum with no mark, relays by their opening time;
  `None` where no mark counts. `sum_pct` is the capped sum, the one acted on and shown.
- `follow_guard` and `open_sum` keep their signatures.

**`core/small_rooms.py`,** new, pure:

```python
@dataclass(frozen=True, slots=True)
class FrostWatch:
    near: bool | None = None          # None: never read
    unread_since: float | None = None

def follow_small_rooms(
    previous: Mapping[str, FrostWatch],
    option: GuardConfig | None,
    rooms: Sequence[GuardRoom],
    zones: Sequence[ZoneState],
    now: float,
    *,
    outside: Collection[str],
    max_age_s: float | None,
    all_read: bool,
) -> tuple[tuple[GuardRoom, ...], dict[str, FrostWatch]]: ...
```

It returns the rooms with `small` set, and a watch for each marked room. It never raises. The same
`now` twice gives the same answer. The limit off, or no marks: the rooms as given and `{}`.

**`core/controller.py`:**

- `ControlState.small_frost: Mapping[str, FrostWatch]`, empty at first, beside `asked`.
- Called after **each** `_rooms_valves` and before `_follow_guard`, with the `all_read` of the guard
  before the step and `config.outside_zones`.
- `Reason.SMALL_ROOMS_WAIT` and `HeldReason.SMALL_ROOMS_WAIT`, both `"small_rooms_wait"`;
  `_GUARD_REASON[SMALL_ROOMS]`; `SMALL_ROOMS` in `GUARD_STOPS`.

**The code `small_rooms_wait`** is the 17th. It takes the place of `valves_too_closed` in every rule
(R18 too: named only while it keeps a call back). Written after `valves_too_closed` in each list:

| Where | What |
|---|---|
| `core/boiler_call.py` | `CallReason`, `NoHeatReason`, `_HOLD_CALL`, `_HOLD_NO_HEAT` |
| `control.py` | `_GAP_GOES_ON` |
| `core/journal.py`, `journal.py` | `ValvesCause.SMALL_ROOMS = "small_rooms"`, `_VALVES_CAUSE`; S6: `SMALL_ROOMS_GAP_S = 1800.0` and `ValvesWatch.gone_since: float \| None = None` |
| `translations/*.json` | every list that has `valves_too_closed`: five in each language, and control's reasons where they are listed |
| page | `VALVE_REASONS`, `HELD_VALVES`, `valvesWords`, `valvesCard`, the journal's causes |
| tests | `CODES_PROMISED` (three sensors), `HELD_IN_ORDER` |

"Heating held" keeps its attributes. VT is answered `False`, as for any hold. "Gives no heat" is on
while a room calls or asks. The history copies and the analyses take it as the limit's hold (fact 3).

**Diagnostics:** the settings show the two new fields by themselves (`asdict`); the state adds
`small_rooms` and `all_pct`. Room IDs are redacted like the others.

**Assistants' tools (`llm.py`):** `valve_guard` in the boiler's status adds `small_rooms` (names, where
the thermostat is exposed) and `small_rooms_count`; `null` while the limit is off. Its description and the
journal tool's name the new reason and cause. The settings tool gets both settings through `SETTINGS`:
the list with `entity=True`; the tick with a `default_of` that gives `True` only where rooms are marked.

**Page:** `status.small_rooms_wait`, `schematic.held_small`, `checks.valves_small`,
`checks.valves_small_held` (nobody calls), `journal.valves_held_small_rooms`. The websocket needs
nothing: it lists no settings of the limit.

**Renamed or removed rooms:** `map_control_entities` also visits the list, each entity under the key
`valve_guard_small_rooms`; an entry that is no text stays as it is. A rename is followed; a removed
room raises the existing repair of a removed entity. Until it is taken off, such a mark does nothing.

## The form

In "Control mode", under "Wait before the stop", only while the hold is chosen:

- **The list** `valve_guard_small_rooms`: `EntitySelector`, `multiple=True`, `include_entities`: the
  rooms of `GuardView.rooms` that are not outside the boiler and tell an opening, and those stored.
  Not shown where that is empty. A stored room that is gone stays listed until it is unpicked.
- **The tick** `valve_guard_small_frost`: once a room is marked. The form already comes again when an
  answer reveals a field, so the user sees the tick and the note naming his rooms before he saves.
- `apply_guard` writes the two only while they are shown; an empty list, or the tick left on, is not
  written where nothing is stored. Hidden, the stored values stay.

**Refused,** on the list's own field, `valve_guard_small_rooms_never`: with the largest openings VT names
(`RoomOpenings.reach`; 100 where a telling room's is not read), S1's sum of the unmarked and the
marked rooms stays below the start sum. Rooms outside the boiler and those that tell nothing give 0.
One rule covers all three: every room marked, no other room that can tell, and others that cannot open
far enough. Judged only where VT holds its rooms handed over, the start sum is valid, and the list, the
start sum or the choice of the hold differs from what is stored: a form confirmed unchanged is taken.

**Notes:** `guard_note_reach` leaves marked rooms out, as it would tell the user to lower the sum for a
room he marked. New: `guard_note_small` names the marked rooms; `guard_note_small_frost` only with
the tick off. The other notes stay.

## The long hold's repair

The issue `rooms_held_long` keeps its ID and its hour. If one of the rooms it names is in
`GuardState.small_rooms`, it shows the text `rooms_held_long_small`, with one more placeholder, `small`:
those rooms' names. Else today's text. The text follows when that changes.

## Texts

Each field's description is at most 240 characters. `{small_frost}` and `{small_release}` are 5 and 7 °C
in Home Assistant's unit (`format_temperature`), given to the form by `small_room_placeholders(system)`.

| Key | English | Polish |
|---|---|---|
| list, label | Rooms too small to heat alone | Pokoje za małe na samodzielne grzanie |
| list, description | For small rooms, such as a bathroom. Their open valves count at most as much as those of the other rooms together, so alone they do not start the boiler: they wait for another room. Empty: every room may heat alone. | Dla małych pokoi, np. łazienki. Ich otwarte zawory liczą się najwyżej tyle, co zawory pozostałych pokoi razem, więc same nie uruchomią kotła: czekają na inny pokój. Puste: każdy pokój może grzać sam. |
| tick, label | Near freezing such a room may heat alone | Blisko zera taki pokój może grzać sam |
| tick, description | On at first. Below {small_frost} in the room, or after an hour with no temperature read, the room counts as any other, until it is {small_release} again. Off: it waits for other rooms in frost too, and pipes in it may freeze. | Na początku włączone. Poniżej {small_frost} w pokoju albo po godzinie bez odczytu temperatury liczy się on jak inne, aż będzie znów {small_release}. Wyłączone: czeka na inne pokoje także w mróz i rury w nim mogą zamarznąć. |
| `valve_guard_small_rooms_never` | With these rooms marked, heating would never start: the other rooms cannot open their valves far enough, or cannot tell how far they are open. Take a room off the list, or lower the start sum. | Przy tych zaznaczonych pokojach grzanie nigdy by nie ruszyło: pozostałe nie otworzą zaworów dość szeroko albo nie podają ich otwarcia. Usuń pokój z listy albo obniż sumę startu. |
| `guard_note_small` | Too small to heat alone, so they get heat only while other rooms' valves are open too: {rooms}. | Za małe na samodzielne grzanie, więc dostają ciepło tylko wtedy, gdy otwarte są też zawory innych pokoi: {rooms}. |
| `guard_note_small_frost` | These rooms wait for the others in frost too, as “Near freezing such a room may heat alone” is off: {rooms}. | Te pokoje czekają na inne także w mróz, bo „Blisko zera taki pokój może grzać sam” jest wyłączone: {rooms}. |
| `small_rooms_wait`, every list | A room too small to heat alone waits for other rooms | Pokój za mały na samodzielne grzanie czeka na inne |
| repair, title | Rooms have waited an hour for heat: one too small to heat alone waits for others | Pokoje od godziny czekają na ciepło: pokój za mały na samodzielne grzanie czeka na inne |
| repair, description | {rooms}: {short} or more below the set temperature, or a room whose thermometer cannot be trusted. For an hour the limit of open valves has kept heating off. Too small to heat alone by your setting: {small}. Such a room gets heat only while other rooms' valves are open too. Let it wait, or take it off “Rooms too small to heat alone” in “Control mode”: then it may start the boiler alone. For the other rooms named here, if any: see to a valve that cannot be read, choose a lower “Start from a sum of” (now {limit} %), or a larger opening in Versatile Thermostat. Lower the sum only as far as the water still has a way, such as a bypass. This notice goes once the rooms get heat. | {rooms}: co najmniej {short} poniżej zadanej temperatury albo pokój, którego termometrowi nie można ufać. Od godziny limit otwartych zaworów wstrzymuje grzanie. Według ustawień za małe na samodzielne grzanie: {small}. Taki pokój dostaje ciepło tylko wtedy, gdy otwarte są też zawory innych pokoi. Może poczekać albo usuń go z „Pokoje za małe na samodzielne grzanie” w „Trybie sterowania”: wtedy sam uruchomi kocioł. Innym wymienionym tu pokojom, jeśli są, pomoże zawór, który znów da się odczytać, niższy „Start od sumy” (teraz {limit} %) albo większe otwarcie w Versatile Thermostat. Obniżaj sumę tylko tak, by woda nadal miała którędy płynąć, np. obejściem. To powiadomienie zniknie, gdy pokoje dostaną ciepło. |
| `status.small_rooms_wait` | Heating waits: a room too small to heat alone waits for other rooms | Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne |
| `schematic.held_small` | heating waits · a small room waits for others | grzanie czeka · mały pokój czeka na inne |
| `checks.valves_small` | Heating waits: a room too small to heat alone waits for other rooms. | Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne. |
| `checks.valves_small_held` | Too little is open beside rooms too small to heat alone: heating would wait if it were called now. | Poza pokojami za małymi na samodzielne grzanie otwarte jest za mało: gdyby teraz zawołano o ciepło, grzanie by czekało. |
| `journal.valves_held_small_rooms` | A room too small to heat alone waited for other rooms. | Pokój za mały na samodzielne grzanie czekał na inne. |

## Steps

W66.1 to W66.3 are one coder's (the control path: the stronger model), W66.4 may be a second one's.
W66.5 and W66.6 are the test writers', beside them, from this plan.

1. **W66.1 Core:** `core/valve_guard.py`, `core/small_rooms.py`, `core/controller.py`,
   `core/boiler_call.py`, `core/journal.py`.
2. **W66.2 Options and form:** `control_config.py`, `config_flow.py` (fields, placeholders, refusal,
   notes, `apply_guard`, `SETTINGS`), the log line in `__init__.py`.
3. **W66.3 Told:** `control.py`, `journal.py`, `diagnostics.py`, `llm.py`, the docstring of
   `binary_sensor.py`, both `translations/*.json` with the texts above.
4. **W66.4 Page:** `frontend/src/valves.ts`, `live.ts`, `schematic.ts`, `status-view.ts`,
   `journal-view.ts`, both page translations. Built once, by the main session, after the merge.
5. **W66.5 Core tests.** 6. **W66.6 The other tests** (Python, then the page's).
7. **W66.7 The documents** (docs writer), once the code stands.
8. **W66.8** The main session: merge, build, the small local set once, the board, the pull request.

## Tests

X is 50, Y 25, W 2 min and T 3 min unless said. "Off" and "heats" are what is written to the boiler;
each row at control's level checks it on both paths (relay and water), with VT's answer and the reason.

**`tests/core/test_valve_guard_small.py`** (new), the guard alone:

| Marked | Unmarked | Expected |
|---|---|---|
| relay open | none open | sum 0, `all_pct` 100, `SMALL_ROOMS` |
| relay open | valve 24 / 25 | 48 `SMALL_ROOMS` / 50 `FREE` |
| relay open | valve at 5 (shut) | 0, `SMALL_ROOMS` |
| valve 30 / 29 | valve 20 | 40, `SMALL_ROOMS` (all 50) / 40, `HELD` (all 49) |
| valve 10 | valve 45 | 55, `FREE`: the cap does not touch a small mark |
| relay on for 1 min | none | `SMALL_ROOMS` at once, not `OPENING` |
| relay open | relay on for 1 min, then 3 | `OPENING`, then `FREE` |
| relay open | relay that cannot be read, asks | `LOCKED`, the room named |
| relay open | valve held by W9; valve behind a shut mixing valve | 0, `SMALL_ROOMS` |
| one relay named by both rooms | the same | 100, `FREE`, in either order of the rooms |

Also: in a burn the unmarked at 12.5 goes on and at 12.4 stops after W, not before; all unmarked shut and a
marked one open stops after W, not at rule 6b's 3 minutes; every valve shut, marked ones too, at 6b;
with a bypass the same but for 6b. Two marked rooms and one unmarked: one cap for both. `open_sum` with
`small` set equals `open_sum` without. No mark: every state equal to today's, field by field.

**`tests/core/test_small_rooms.py`** (new), S3 and S4:

- 4.9, 5.0, 6.9 and 7.0 °C, each coming from near, from not near and from nothing known.
- No reading, not fresh, NaN, −31 and 46 °C, and 20 °C from a thermometer not trusted: the last state for
  3599 s, exempt at 3600 s, ended by a trusted 7.0. An untrusted 4 °C: near.
- A start with no temperature: marked for the hour. VT reloading in between: the same hour goes on.
  The clock set back during the hour; the same `now` twice.
- The tick off: marked at 3 °C and after the hour. A mark taken off while near: no watch left.
- No unmarked room: no mark counts; likewise where the only unmarked one is outside the boiler or never
  tells. An unmarked room not started: marks count until `all_read`, not after. One with a dead valve: marks count.
- A marked room that is unknown, outside the boiler, twice on two circuits; the limit off or unusable.

**`tests/core/test_controller_small_rooms.py`** (new), at control's level:

- A marked relay calls alone: nothing lit for an hour, `small_rooms_wait`, "held", no start allowed.
  An unmarked room opens to 25: heats in the same step. It shuts in the burn: off after W.
- The same at 4.9 °C: heats; back at 7.0 °C with nobody else: off after W. The tick off: stays off.
- The temperature lost for an hour: heats, and the reason goes. A valve at 30 alone at 4 °C: off,
  `valves_too_closed`.
- The step that ends a burn judges the marks for the next one at once (the second call).
- Who wins: boiler fault, least pause, a circuit with its own way, the cut-off and VT's "Stopped", each
  beside a marked room alone. Hot water untouched. A start's recognition period with "heat" kept.
- The reason with VT not calling: VT's own, as R18 says.

**`tests/core/test_boiler_call.py`, `tests/core/test_journal_valves.py`:** the code in both orders; S6 at 29:59 and 30:00, ended at once by a call and by a hand-back, its date,
24 a day, a cause that changes and comes back, the clock set back.

**Options and form** (`tests/test_valve_guard_config.py`, `tests/integration/test_valve_guard_settings.py`):

- Stored list: missing, `None`, a text, a number, a mapping, `[]`, with `None`, a number, blanks and the
  same twice; the tick: missing, `None`, `"off"`, 0, `false`. Each: the limit itself goes on, and a run
  shows whether the room may heat alone.
- The fields: absent with "alarm only", with VT 13, with no room that tells; the tick only after a room is
  marked; a stored room that is gone is shown and can be unpicked; a foreign climate and a room outside
  the boiler are refused or not offered.
- Refused on its own field: all marked; the others never tell; the others reach 24 of the 25 needed.
  Taken: 25; VT reloading; a stored list that no longer fits with nothing changed; the start sum lowered so
  that it fits. Raising the start sum so that it no longer fits: refused.
- Saved and reloaded: nothing written by a form confirmed unchanged; the hold off keeps both.
- The notes: a marked room is not in `guard_note_reach`; the two new ones, in both languages.
- A marked room renamed: the mark follows, and it still holds. Removed: the repair, and the others heat.

**Told** (the existing `test_valve_guard_*`, `test_heating_held_for_all.py`, `test_guard_rooms.py`,
`test_boiler_decider.py`): on a real Home Assistant with VT's double that obeys the decider
(`ObeyingVt`): a marked relay calls alone, VT hears "no", the boiler gets nothing, the sensors give the
code; the journal, diagnostics (redacted), history copy and its day's hours, the assistants (a room not exposed
only counted), the repair's two texts and the change between them, a restart of Home Assistant mid-hold.

**Lists and texts:** `test_translations.py` (`CODES_PROMISED`, the notes' helper), `test_docs.py`
(`HELD_IN_ORDER`), `test_valve_guard_texts.py`, `test_settings_texts.py`, `test_least_pause_texts.py`,
`test_defaults.py`, `test_fixed_values.py`, `test_control_config.py` (the visitor), the settings' answers for
the browser (`UPDATE_E2E_FIXTURES=1`).

**Page:** `open-valves.test.ts`, `open-valves-card.test.ts`, `open-valves-widget.test.ts`,
`open-valves-journal.test.ts`: the code in each place, called and not called; no figures in the sentence; an
unknown code as today.

## J4

None can bring it about today: the bench's VT 13.0.2 asks no decider, so the setting is not offered, and
no scenario touches the limit (fact 10). The tests with `ObeyingVt` cover it. Once W61's bench for VT 14 is
there, VG1 (one relay room calls) gets a second part with that room marked: nothing lit until another
opens, then heat. Written with VG1, not here.

## Documents to change (English and Polish)

All by the docs writer but where said; the same headings in both languages.

- `user-guide.md`: "Start only with enough valves open" (a part of its own on the small rooms: what it
  does, whom it helps, its price as in fact 9, said to be from simulations; that VT's power threshold does
  nearly the same; that unmarked rooms need half the start sum; that in summer, with the others off, a marked
  bathroom gets no heat); the reasons in 4.3; "Heating held"; the table of codes in 4.16 after `valves_too_closed`;
  "Gives no heat"; the card, the drawing and the journal; the repairs' table; "Control mode" in 12.11.
- `scope.md`: principle 12, exception 8, and §7, the limit: S1 to S4; the reasons in §5; the table of
  fixed values: 5 and 7 °C, the hour, S6's 30 minutes.
- `technical.md`: the limit's part, the reasons, the keys, the journal, the repair's second text.
- `references.md`: W66 in the range of work items. `test-environment.md`: a line under the limit.
- `CHANGELOG.md`, `[Unreleased]`, inside the item "Start only with enough valves open" (not released yet,
  so no "Before"). The two READMEs only if their line on the limit no longer fits.
- The main session: the board, in both languages; the test report, `unreleased.md` §4, if it lists coverage.
- W61's plan stays as it is: history.

## Out of scope

- A weight or a power for a relay; a list made by the plugin from the rooms' sizes.
- The low-flow alarm, the lock, W9, Zone Boiler Demand, what is written to the boiler.
- A longest wait for a marked room: it waits as long as the others are shut, and the repair says so after an hour.
- Rooms "outside the boiler on purpose" are not followed when renamed or removed
  (`config._circuit_entities` leaves the list out). Seen while planning, older than this item: for the main session.
