# Plan W66 — A room too small to heat alone

Status: where this item stands is on [the board](../plan.md).

## In short

W61's limit of open valves counts an open relay as 100 %. So one bathroom radiator on a relay may start
the boiler alone, a load far too small for it. The user may mark such rooms, with a relay or a valve in
percent: a marked room counts for the limit only together with others. Near freezing it may heat alone
after all, unless the user switches that off. Nothing changes where no room is marked. Like the limit,
it needs a Versatile Thermostat ("VT") that asks a decider (VT 14) and "Yes, hold heating and alarm".

## Where this comes from

- The owner, 2027-01-01: a relay should have a definition, something like "too small to heat alone".
- [W61's plan](plan-w61-enough-flow.md): the limit, "the guard" in the code. Its rules R1 to R12 hold here.
- Notes (git-ignored): `research/2027-01-01-small-rooms/brief.md`; the trials in
  `research/2027-01-01-low-flow-alarm/mixed-power/`.

## The owner's decisions

**W66-Q1, answered 2027-01-01, 17:39 UTC: (a), the code is approved.** A mark on a room; near freezing
such a room may heat alone unless the user switches that off; its frost limit is the temperature of VT's
frost preset for that room, and where there is none, the plugin's own 5 °C. The low-flow alarm, the lock
and W9's held valves stay as they are. Not chosen: a weight for each relay, and VT's power threshold
alone (nearly the same with valves in percent, many alarms with relays alone).

- **W66-Q2. The texts** in "Texts" below. They can change while the code is built.
- 🔒 **W66-Q3, for the merge only, not for the code. May the plugin read this one temperature from the
  attributes the thermostat publishes?** `vtherm_api` 0.15.0 declares no preset temperature. (a) Yes, an
  exception for this one number. (b) 5 °C for every room until VT's author adds it to the API. (c) A
  number typed in the plugin. **Recommended, and built: (a).** Without the yes the reader gives `None`:
  every room's limit is then 5 °C, and the rest stands.

## Facts

Paths are under `custom_components/vtherm_smart_boiler/`, as of 2027-01-01 (`qas` 9a9c86e8).

Verified:

1. `core/valve_guard.py`: `_total` (for the guard and W9's `open_sum`) adds each device once, at its lower
   reading; a valve W9 holds, one behind a shut mixing valve and a relay before its opening time count 0.
2. `core/controller.py`: `_rooms_valves` and `_follow_guard` are called twice in a step that ends a burn
   with the guard free. Rooms outside the boiler on purpose never ask, but their openings count.
3. `coordinator.py` (`_held_recorded`, `_hold_of`) takes every reason of "Heating held" but the least
   pause, the cut-off and the held valves as the limit's: a new one needs no change there.
4. `core/limits.py`: `FROST_ALARM_LIMIT` 5 °C, `FROST_ALARM_RELEASE` 7 °C, `room_temperatures` (fresh,
   from −30 to 45 °C). `core/alarms.py`: `UNKNOWN_HOLD_S`, an hour. `ZoneState.room_sensor_lost`: a
   thermometer not trusted.
5. `control_config.map_control_entities` follows single entities only: a list needs its own branch.
6. `diagnostics._named_entities` looks into lists and tuples, not into sets: the new fields are tuples.
7. `tests/test_valve_guard_config.py` and `_report_valve_guard` (`__init__.py`) count on five `GUARD_KEYS`.
8. The reasons of "Heating held", "Heat call" and "Gives no heat" are an interface promised to others
   (user guide 4.16; `CODES_PROMISED` and `HELD_IN_ORDER` in the tests). Added to, never renamed.
9. Our trials, on made-up houses: burning for the bathroom alone fell from 6–11 minutes a day to 0,
   starts from about 12 to 11.6–12.1 a day. The bathroom was short by 0.5 K on average instead of 0.2,
   1.3 K in the worst house, and waited up to 8 hours. With three floors and two bathrooms the
   bathrooms were about 4 K too cold. VT's power threshold gave nearly the same with valves in percent.
10. The pinned VT 13.0.2 asks no decider; no file of `devenv/j4/` mentions the limit.
11. VT 13.0.2 and 14.0.0-beta1, `base_thermostat.py`: `update_custom_attributes` publishes
    `preset_temperatures: {"frost_temp": …}` in Home Assistant's unit, 0 where the thermostat holds no such
    preset. A preset the user never set is not 0: VT takes the thermostat's lowest temperature for it, 7 °C
    by default, or its highest with VT's "AC mode" on (`init_presets`, `number.py`). A new value is
    published at once only while the preset is in use, else at VT's next cycle or change.

Assumed: VT 14's regular release hands rooms and openings over as its beta does (W61's facts). No maker or
standard was found that gives such a cap: it is ours, provisional. 5 °C and the 2 °C are the alarm's.

## The rules

"Marked" is the user's list; a room outside the boiler on purpose is never marked nor unmarked.

**S1. The cap.** Each device counts as in W61 (fact 1) and belongs to one group:

- **U**, if an unmarked room names it, or a marked one whose mark does not count now (S4);
- else **M**, if a marked room names it;
- else **O**: only rooms outside the boiler on purpose name it. They never call, so they lift no cap.

The sum: `0` while U is 0 and a device of M is open; else `U + min(M, U) + O`. "Open" here takes a relay
from the moment it is on: else a marked relay beside an open radiator of O would start the boiler for
its first minutes. With nothing of M open, or no mark counting, that is today's sum. It is the sum for
the start, for going on in a burn, and — each group with every relay that is on taken in full — for "a
relay is still opening".

- Only marked rooms open: no start; a burn goes on for the wait, then stops.
- With the start at 50 and the stop at 25 and O at 0, U must be 25 to start and 12.5 to go on.
- Rule 6b, the unread valves and the relays' times do not know the mark: a marked valve that is open
  is a way for the water. `open_sum` (W9) stays physical: no cap.

**S2. The state,** when the guard is not free, in this order: `OPENING` (S1's sum with relays in full
reaches the start) → `SMALL_ROOMS`, new (some mark counts, and the sum with no mark and relays in full
reaches the start) → `LOCKED` (W61's rule) → `HELD`. So the new state says: it is the marks alone. In a
burn the start sum is asked too, not the stop sum: could heating start without the marks? The lock comes
after it: it stands only where it would stand with no mark, so the marks bring no new lock.

**S3. When no mark counts at all.** The sum and the state are then today's:

- **No unmarked room is left to wait for:** none has a device and tells its opening. Until the guard has
  read every device once (`GuardState.all_read`, at most 10 minutes after a start) one VT has not started
  yet is taken as there. Else a house whose other rooms were removed would never heat.
- **The lock's own cause stands in the rest of the house:** an unmarked room asks and has an opening that
  cannot be read, never tells one, or names no device; or a circuit's way cannot be read
  (`unread_ways`). An open relay of a marked room then still lets the house heat. A marked room's own
  valve that cannot be read is no such cause.

**S4. Near freezing,** with the tick on, per marked room. **F** is the larger of the preset's temperature
(`ZoneState.frost_temp`) and 5 °C; 5 °C where that is `None`. It is judged anew at each step, never
remembered. "Near" is kept from step to step:

| Reading now | Nothing known before | Near before | Not near before |
|---|---|---|---|
| below F, trusted or not | near | near | near |
| F to below F + 2, trusted | near | near | not near |
| F + 2 or more, trusted | not near | not near | not near |
| F to below F + 2, not trusted | near | near | not near; the hour runs |
| F + 2 or more, not trusted; none, not fresh, or outside −30 to 45 °C | still nothing known; the hour runs | near | not near; the hour runs |

- After an hour in the cells where it runs: **near**. So at F = 5 a trusted 6.0 °C after it is near, until
  7. A room that is near is called exempt below.
- A room that stands in its frost preset is mostly near, so its mark seldom counts there; VT's own call
  still ends at the preset's temperature. A high preset has no cap: it only means heat as without a mark.
- The mark of a room that is near does not count, and with the tick off nothing is ever near. "Nothing
  known" counts as marked. W61 still holds for a room near freezing: a valve that opens to 30 % at most
  does not reach 50 alone. And VT must call: below its thresholds nothing heats, in frost too.
- The hour runs from the first step of an unbroken row of such cells; at a start of Home Assistant from
  the first step. The clock set back: from now. The clock set forward may end it early: more heat.
- Kept in memory only, also while S3 holds the marks off. A saved setting reloads the plugin: judged anew.

**S5. Stored values never put the limit out of use:** losing the boiler's protection for a bad list
would be worse. Not a list: no marks. An entry that is no text, or blank: left out, the rest counts.
Twice the same: once. The tick: only a stored `false` is off. What was left out goes into the log at
setup. The limit off: neither is read.

**S6. The journal** tells a hold for this cause, or a change to it, once it has stood for 30 minutes
(ours, provisional; the other causes 2, as today), and its end at once, as today: a marked relay calls
and stops with each VT cycle. Shorter holds are seen in the history of the sensor "Heating held" only.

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
- `GuardRoom.outside: bool = False`: outside the boiler on purpose; set by `_rooms_valves`, from
  `config.outside_zones`. `GuardRoom.small: bool = False`: the mark as it counts at this step (after S3
  and S4); never with `outside`. With no room `small`, `follow_guard` does not look at `outside`.
- `GuardStatus.SMALL_ROOMS = "small_rooms"`; it is in `GuardState.holding`.
- `GuardState.small_rooms: tuple[str, ...] = ()`: the rooms whose mark counts now, whatever the status.
- `GuardState.all_pct: float | None = None`: the sum with no mark, relays by their opening time;
  `None` where no mark counts. `sum_pct` is S1's sum, the one acted on; `openings_sum` shows it.
- `follow_guard` and `open_sum` keep their signatures.

**`core/small_rooms.py`,** new, pure:

```python
@dataclass(frozen=True, slots=True)
class FrostWatch:
    near: bool | None = None          # None: nothing known
    unread_since: float | None = None  # from when the hour runs; None: it does not

def follow_small_rooms(
    previous: Mapping[str, FrostWatch],
    option: GuardConfig | None,
    rooms: Sequence[GuardRoom],
    zones: Sequence[ZoneState],
    now: float,
    *,
    unread_ways: Sequence[str],
    max_age_s: float | None,
    all_read: bool,
) -> tuple[tuple[GuardRoom, ...], dict[str, FrostWatch]]: ...
```

`frost_limit(frost_temp: float | None) -> float` beside it gives F; F + 2 is F with
`FROST_ALARM_RELEASE - FROST_ALARM_LIMIT` added, compared with the guard's `_EPSILON` (°F). S3 and S4 are
judged here, by `GuardRoom.asks`, `tells`, `openings`, `started` and `outside`. It returns
the rooms with `small` set, and a watch for each marked room while the tick is on. It never raises. The
same `now` twice gives the same answer. The limit off, or no marks: the rooms as given and `{}`.

**The preset's temperature** (W66-Q3): `ZoneState.frost_temp: float | None = None`, °C, filled in
`VThermLink.zone()` from the thermostat VT handed over, never from a Home Assistant state:
`runtime_readings(thermostat, PUBLISHED_MEMBERS)`, with `PUBLISHED_MEMBERS = ("extra_state_attributes",)`
in `vtherm_attributes.py`, and there the pure parser
`frost_preset(attributes: object, temperature_unit: object) -> float | None`. Usable: a mapping, in it the
mapping `preset_temperatures`, in it `frost_temp`, a real number (no bool, no text), finite, above 0 as VT
gives it, and within `PLAUSIBLE_ROOM` once in °C. Else `None`. Never raises. `frost_away_temp` is not
used: the mark needs one limit, and the one for home is mostly the higher.

**`core/controller.py`:**

- `ControlState.small_frost: Mapping[str, FrostWatch]`, empty at first, beside `asked`.
- Called after **each** `_rooms_valves` and before `_follow_guard`, with the `all_read` of the guard
  before the step and the same `ways.unread` that `_follow_guard` gets.
- `Reason.SMALL_ROOMS_WAIT` and `HeldReason.SMALL_ROOMS_WAIT`, both `"small_rooms_wait"`;
  `_GUARD_REASON[SMALL_ROOMS]`; `SMALL_ROOMS` in `GUARD_STOPS`.

**The code `small_rooms_wait`** is the 17th. It takes the place of `valves_too_closed` in every rule
(R18 too: named only while it keeps a call back). Written after `valves_too_closed` in each list:

| Where | What |
|---|---|
| `core/boiler_call.py` | `CallReason`, `NoHeatReason`, `_HOLD_CALL`, `_HOLD_NO_HEAT` |
| `control.py` | `_GAP_GOES_ON` |
| `core/journal.py`, `journal.py` | `ValvesCause.SMALL_ROOMS = "small_rooms"`, `_VALVES_CAUSE`; S6: `SMALL_ROOMS_TOLD_S = 1800.0` in place of `VALVES_TOLD_S` while the cause now is this one; for it `_valves_told` gives `ValvesHeld(cause)` with no figures |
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
`checks.valves_small_held` (nobody calls), `journal.valves_held_small_rooms`. With this reason no figures
are shown, in the sentence, on the card (the sum, the start, the stop) or in the journal: "together 0 %"
beside an open relay would puzzle. The websocket needs nothing: it lists no settings of the limit.

**Renamed or removed rooms:** `map_control_entities` also visits the list, each entity under the key
`valve_guard_small_rooms`; an entry that is no text stays as it is. So a rename is followed, and a removed
room raises the existing repair of a removed entity; its mark does nothing.

## The form

In "Control mode", under "Wait before the stop", only while the hold is chosen:

- **The list** `valve_guard_small_rooms`: `EntitySelector`, `multiple=True`, `include_entities`: the
  rooms of `GuardView.rooms` that are not outside the boiler and tell an opening, and those stored.
  Not shown where that is empty. A stored room that is gone stays listed until it is unpicked.
- **The tick** `valve_guard_small_frost`: once a room is marked. The form already comes again when an
  answer reveals a field, so the user sees the tick before he saves.
- `apply_guard` writes the two only while they are shown; an empty list, or the tick left on, is not
  written where nothing is stored. Hidden, the stored values stay.

**Refused,** on the list's own field, `valve_guard_small_rooms_never`: a room is marked and no unmarked
room of the boiler tells its opening (`RoomOpenings.tells`; every room marked included). Judged only
where VT holds its rooms handed over, and the list or the choice of the hold differs from what is
stored: a form confirmed unchanged is taken. The refusals there are today come first.

**Notes:** `guard_note_reach` leaves the marked rooms out, as it would tell the user to lower the sum for
a room he marked. No new note; the others stay.

## The long hold's repair

The issue `rooms_held_long` keeps its ID and its hour. If one of the rooms it names is in
`GuardState.small_rooms`, it shows the text `rooms_held_long_small`, with one more placeholder, `small`:
those rooms' names. Else today's text. The text follows when that changes.

## Texts

Each field's description is at most 240 characters, the placeholders' names counted. `{small_frost}` is
5 °C (`format_temperature`) and `{small_band}` 2 °C (`format_difference`), in Home Assistant's unit, given
to the form by `small_room_placeholders(system)`. "Frost" and "Ochrona przed mrozem" are VT's own names of
the preset, on its card and on the number that sets its temperature.

| Key | English | Polish |
|---|---|---|
| list, label | Rooms too small to heat alone | Pokoje za małe na samodzielne grzanie |
| list, description | For small rooms, such as a bathroom. Alone they do not start the boiler: they wait until other rooms' valves are open, for hours on mild days, and get no heat while the others are off. Not for a room that often calls alone. | Dla małych pokoi, np. łazienki. Same nie uruchomią kotła: czekają na zawory innych pokoi, w łagodne dni godzinami, a gdy inne są wyłączone, nie dostaną ciepła. Nie dla pokoju, który często woła sam. |
| tick, label | Near freezing such a room may heat alone | Blisko zamarzania taki pokój może grzać sam |
| tick, description | On at first. Below the temperature of its preset “Frost” in VT, at least {small_frost}, the room counts as any other until it is {small_band} warmer; after an hour with no reading too. VT must still call. Off: its pipes may freeze. | Na początku włączone. Pokój liczy się jak inne poniżej temperatury presetu VT „Ochrona przed mrozem” (co najmniej {small_frost}), aż będzie o {small_band} cieplej, i po godzinie bez odczytu. VT musi wołać. Wyłączone: rury mogą zamarznąć. |
| `valve_guard_small_rooms_never` | Leave out at least one room that tells how far its valves are open: otherwise heating would never start. | Zostaw poza listą co najmniej jeden pokój, który podaje otwarcie zaworów: inaczej grzanie nigdy by nie ruszyło. |
| `small_rooms_wait`, every list | A room too small to heat alone waits for other rooms | Pokój za mały na samodzielne grzanie czeka na inne |
| repair, title | Rooms have waited an hour for heat: one too small to heat alone waits for others | Pokoje od godziny czekają na ciepło: pokój za mały na samodzielne grzanie czeka na inne |
| repair, description | {rooms}: {short} or more below the set temperature, or a room whose thermometer cannot be trusted. For an hour the limit of open valves has kept heating off. Too small to heat alone by your setting: {small}. Such a room gets heat only while other rooms' valves are open too, and none while those rooms are off. Let it wait, or take it off the list “Rooms too small to heat alone” in “Control mode”: then it may start the boiler alone. If other rooms are named here too, check that their valves can be read, choose a lower “Start from a sum of” (now {limit} %), or let them open further in Versatile Thermostat. Lower the sum only as far as the water still has a way, such as a bypass. This notice goes once the rooms get heat. | {rooms}: co najmniej {short} poniżej zadanej temperatury albo pokój, którego termometrowi nie można ufać. Od godziny limit otwartych zaworów wstrzymuje grzanie. Według ustawień za małe na samodzielne grzanie: {small}. Taki pokój dostaje ciepło tylko wtedy, gdy otwarte są też zawory innych pokoi, a gdy tamte są wyłączone, nie dostaje go wcale. Niech poczeka albo usuń go z listy „Pokoje za małe na samodzielne grzanie” w „Trybie sterowania”: wtedy będzie mógł sam uruchomić kocioł. Jeśli są tu też inne pokoje, sprawdź, czy ich zawory da się odczytać, obniż „Start od sumy” (teraz {limit} %) albo pozwól im otworzyć się szerzej w Versatile Thermostat. Obniżaj sumę tylko tak, by woda nadal miała którędy płynąć, np. obejściem. To powiadomienie zniknie, gdy pokoje dostaną ciepło. |
| `status.small_rooms_wait` | Heating waits: a room too small to heat alone waits for other rooms | Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne |
| `schematic.held_small` | heating waits · a small room waits for others | grzanie czeka · mały pokój czeka na inne |
| `checks.valves_small` | Heating waits: a room too small to heat alone waits for other rooms. | Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne. |
| `checks.valves_small_held` | Too little is open beside rooms too small to heat alone: heating would wait if it were called now. | Poza pokojami za małymi na samodzielne grzanie otwarte jest za mało: gdyby teraz zawołano o ciepło, grzanie by czekało. |
| `journal.valves_held_small_rooms` | A room too small to heat alone waited for other rooms. | Pokój za mały na samodzielne grzanie czekał na inne. |

## Steps

W66.1 to W66.3 are one coder's, W66.4 may be a second one's; W66.5 and W66.6 the test writers', beside them.

1. **W66.1 Core:** `valve_guard.py`, `small_rooms.py`, `controller.py`, `boiler_call.py`, `journal.py`,
   `readings.py`; the preset's reading in `vtherm_attributes.py` and `vtherm_link.py`.
2. **W66.2 Options and form:** `control_config.py`, `config_flow.py`, the log line in `__init__.py`.
3. **W66.3 Told:** `control.py`, `journal.py`, `diagnostics.py`, `llm.py`, the docstring of
   `binary_sensor.py`, both `translations/*.json` with the texts above.
4. **W66.4 Page:** the five files of `frontend/src/` that hold the limit's words (`valves.ts`, `live.ts`,
   `schematic.ts`, `status-view.ts`, `journal-view.ts`), both page translations.
5. **W66.5 Core tests.** 6. **W66.6 The other tests.** 7. **W66.7 The documents,** once the code stands.
8. **W66.8** The main session: merge, build the page, the small local set once, the board, the pull request.

## Tests

X is 50, Y 25, W 2 min and T 3 min unless said. "Off" and "heats" are what is written to the boiler;
each row at control's level checks it on both paths (relay and water), with VT's answer and the reason.

**`tests/core/test_valve_guard_small.py`** (new), the guard alone:

| Marked | Unmarked | Expected |
|---|---|---|
| relay open | none open | sum 0, `all_pct` 100, `SMALL_ROOMS` |
| relay open | valve 24 / 25 | 48 `SMALL_ROOMS` / 50 `FREE` |
| relay open | valve at 5 (shut); held by W9; behind a shut mixing valve | 0, `SMALL_ROOMS` |
| valve 30 / 29 | valve 20 | 40, `SMALL_ROOMS` (all 50) / 40, `HELD` (all 49) |
| valve 10 | valve 45 | 55, `FREE`: the cap does not touch a small mark |
| relay on for 1 min | none | `SMALL_ROOMS` at once, not `OPENING` |
| relay open | relay on for 1 min, then 3 | `OPENING`, then `FREE` |
| relay open; a second marked room asks, its valve cannot be read | none open | 0, `SMALL_ROOMS`; the relay off: `LOCKED`, the second room named |
| one relay named by both rooms | the same | 100, `FREE`, in either order of the rooms |
| relay open, or on for 1 min; a radiator outside the boiler at 100 | none open | 0, `SMALL_ROOMS` |
| relay open; the same radiator | valve 20 | 20 + 20 + 100 = 140, `FREE` |
| relay off; the same radiator | none open | 100, `FREE`, as today |
| one relay named by a marked room and one outside the boiler | none open | 0, `SMALL_ROOMS` |

With `follow_small_rooms` before it: a marked relay open beside an unmarked room that asks, its relay
unreadable; the same with a plain over_climate, and with a room that names no device; or a circuit in
`unread_ways`: 100, `FREE`, no mark counts. The unmarked room no longer asks: 0, `SMALL_ROOMS`. In a burn
the unmarked at 12.5 goes on and at 12.4 stops after W, not before; all unmarked shut and a marked one
open stops after W, not at rule 6b's 3 minutes; every valve shut, at 6b; with a bypass not at 6b. Two
marked rooms and one unmarked: one cap for both. `open_sum` with `small` set equals `open_sum` without. No
mark: every state equal to today's, field by field.

**`tests/core/test_small_rooms.py`** (new), S3 and S4:

- Every cell of S4's table with F at 5, 7 and 12: F − 0.1, F, F + 1.9 and F + 2, trusted and not, and with
  none, not fresh, NaN, −31 and 46 °C: the state at 3599 s, near at 3600 s; then a trusted F + 1: near, a
  trusted F + 2: not. A preset at 3 or `None`: F is 5.
- The preset raised and lowered, while near and while not: the next step judges by the new F. The
  thermostat handed over anew, its attributes not there yet: F is 5 until they are.
- A start with no temperature: marked for the hour. VT reloading in between: the same hour goes on.
  The clock set back during the hour; the same `now` twice.
- The tick off: marked at 3 °C and after the hour. A mark taken off while near: no watch left.
- No unmarked room: no mark counts; likewise where the only unmarked one is outside the boiler or never
  tells. An unmarked room not started: marks count until `all_read`. One with a dead valve: they count
  while it does not ask, and not while it asks; a marked one's dead valve changes nothing.
- A marked room that is unknown, outside the boiler, twice on two circuits; the limit off or unusable.

**`tests/core/test_controller_small_rooms.py`** (new), at control's level:

- A marked relay calls alone: nothing lit for an hour, `small_rooms_wait`, "held", no start allowed.
  An unmarked room opens to 25: heats in the same step. It shuts in the burn: off after W.
- The other rooms in "off" mode, their valves shut: the marked one waits with no end, 24 h here.
- An unmarked room's relay becomes unreadable while it asks: the marked relay alone heats, no lock.
- At 4.9 °C alone: heats; back at 7.0 °C with nobody else: off after W. The tick off: stays off. At
  4 °C with VT not calling: stays off, and the reason is VT's own. At 6.5 °C alone: heats with the preset
  at 7, waits with none.
- Home Assistant restarts while the room is exempt at 5.5 °C, its thermometer not trusted at first: it
  goes on heating, and with the thermometer trusted again too.
- The temperature lost for an hour: heats, and the reason goes. A valve at 30 alone at 4 °C: off,
  `valves_too_closed`.
- The step that ends a burn judges the marks for the next one at once (the second call).
- Who wins: boiler fault, least pause, a circuit with its own way, the cut-off and VT's "Stopped", each
  beside a marked room alone. Hot water untouched. A start's recognition period with "heat" kept.

**`tests/core/test_boiler_call.py`, `tests/core/test_journal_valves.py`:** the code in both orders; S6 at
29:59 and 30:00, its date, its end at once, no figures; a change to this cause at 29:59 and 30:00, from it
to another at 2 minutes; a relay that calls in cycles for a day: nothing told.

**The preset's temperature:**

- `tests/test_vtherm_attributes.py`, the parser: no attributes, `None`, not a mapping; the section or the key
  missing, or the section no mapping; `None`, 0, −5, `True`, "7", NaN and infinity: `None`; 3, 7 and 12 as
  they are, 46: `None`; 41 and 44.6 °F: 5 and 7; an unknown unit: `None`. The link's tests: an attribute
  property that raises, and one that is missing: `None`, the room's other values whole.
- `tests/test_vt_boundary.py`, a rule of its own: `PUBLISHED_MEMBERS` holds that one name, is used in
  `VThermLink.zone` alone and handed to `frost_preset` alone, which takes those two keys and no other. A
  planted second key, place and name each fail. `tests/test_vtherm_names.py`: both keys in `VT_NAMES`.
- `tests/integration/test_vendor.py`, on a real VT 13.0.2: the temperature set for a room is read, a changed
  one after VT's next cycle at the latest; 0 as none; a preset never set as the thermostat's lowest.

**Options and form** (`tests/test_valve_guard_config.py`, `tests/integration/test_valve_guard_settings.py`):

- Stored list: missing, `None`, a text, a number, a mapping, `[]`, with `None`, a number, blanks and the
  same twice; the tick: missing, `None`, `"off"`, 0, `false`. Each: the limit itself goes on, and a run
  shows whether the room may heat alone.
- The fields: absent with "alarm only", with VT 13, with no room that tells; the tick only after a room is
  marked; a stored room that is gone is shown and can be unpicked; a foreign climate and a room outside
  the boiler are refused or not offered.
- Refused on its own field: all marked; the others never tell, or only one outside the boiler does; the
  hold chosen anew with such a stored list. Taken: one unmarked room that tells; VT reloading; a stored
  list that no longer fits, with nothing changed.
- Saved and reloaded: nothing written by a form confirmed unchanged; the hold off keeps both.
- The notes: of two rooms that open to 20 %, `guard_note_reach` names the unmarked one alone.
- A marked room renamed: the mark follows, and it still holds. Removed: the repair, and the others heat.

**Told** (the existing `test_valve_guard_*`, `test_heating_held_for_all.py`, `test_guard_rooms.py`,
`test_boiler_decider.py`): on a real Home Assistant with VT's double that obeys the decider
(`ObeyingVt`): a marked relay calls alone, VT hears "no", the boiler gets nothing, the sensors give the
code; the journal, diagnostics (redacted), history copy and its day's hours, the assistants (a room not exposed
only counted), the repair's two texts and the change between them, a restart of Home Assistant mid-hold. With
the other rooms off, the repair names the marked room after an hour.

**Lists and texts:** `test_translations.py`, `test_docs.py`, `test_valve_guard_texts.py`,
`test_settings_texts.py`, `test_least_pause_texts.py`, `test_defaults.py`, `test_fixed_values.py`,
`test_control_config.py` (the visitor), the browser tests' settings answers (`UPDATE_E2E_FIXTURES=1`).

**Page:** `open-valves.test.ts`, `open-valves-card.test.ts`, `open-valves-widget.test.ts`,
`open-valves-journal.test.ts`: the code in each place, called and not called; no figures in the sentence,
on the card or in the journal; an unknown code as today.

## J4

None can bring it about today (fact 10); the tests with `ObeyingVt` cover it. Once W61's bench for VT 14
is there, VG1 (one relay room calls) gets a second part with that room marked: nothing lit until another
opens, then heat. Written with VG1, not here.

## Documents to change (English and Polish)

All by the docs writer but where said; the same headings in both languages.

- `user-guide.md`: "Start only with enough valves open" (a part of its own on the small rooms: what it
  does, whom it helps, its price as in fact 9, said to be from simulations; that unmarked rooms need half the
  start sum; that with the others off, as in summer, a marked bathroom gets no heat).
- There too, at step 7 ("how VT calls the boiler") and at the power threshold in "Link with Versatile
  Thermostat": a threshold above the small room's power keeps VT from calling for it alone, in frost too,
  whatever the tick says. With the mark the threshold may stay below that power, and only then can the
  frost tick help. With relays alone VT calls by number: there the mark is the way.
- There too: set the preset "Frost" in VT for such a room (never set, it stands as fact 11 says); a high one
  means the mark seldom counts.
- In the guide also: the reasons in 4.3; "Heating held", whose `openings_sum` is the sum that counts (marked
  rooms by their cap, so 0 beside an open relay); the codes in 4.16 after `valves_too_closed`; "Gives no
  heat"; the card, the drawing, the journal and its 30 minutes; the repairs' table; 12.11.
- `scope.md`: principle 12, exception 8, and §7, the limit: S1 to S4; the reasons in §5; the table of
  fixed values: at least 5 °C, the 2 °C, the hour, S6's 30 minutes; what is read of VT: the preset.
- `technical.md`: the limit's part, the reasons, the keys, the journal, the repair's second text, and in the
  list of what is read of VT the preset's temperature, with why it is an exception.
- `references.md`: W66 in the range of work items. `test-environment.md`: a line under the limit.
- `CHANGELOG.md`, `[Unreleased]`, inside the item "Start only with enough valves open" (not released yet,
  so no "Before"). The two READMEs only if their line on the limit no longer fits.
- The main session: `CLAUDE.md`'s rule on VT's data, once the owner gives the exception (W66-Q3); the board;
  the test report, `unreleased.md` §4, if it lists coverage.

## Out of scope

- A weight for a relay; a list made by the plugin; a longest wait for a marked room (the repair tells it
  after an hour); the low-flow alarm, the lock, W9, Zone Boiler Demand, what is written to the boiler.
- Rooms "outside the boiler on purpose" are not followed when renamed or removed
  (`config._circuit_entities` leaves the list out). Seen while planning, older than this item: for the main session.
