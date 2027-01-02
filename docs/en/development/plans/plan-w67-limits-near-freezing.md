# Plan W67 — The limits near freezing: a switch for each room

Status: where this item stands is on [the board](../plan.md).

## In short

Two limits may keep the boiler from heating: the limit of open valves (W61) and, inside it, the mark "too
small to heat alone" (W66). Until now the limit held in frost too, and the mark was ignored near freezing by
a tick of its own. Now each room has one switch, "Ignore the limits below 7 °C", on at first, in a tab of
its own. While such a room asks for heat, its own valve is not surely shut, and it is below 7 °C, until it is
9 °C, neither limit holds the boiler back. Versatile Thermostat ("VT") or Zone Boiler Demand must still call.
W66's tick goes. The assistants' tools tell it, and what they left out of 0.4 until now.

## The owner's decisions

All of 2027-01-01, in the project chat.

- **20:41 UTC:** the mark protects the boiler, it does not steer, so "we need a definition of whether we may
  start despite the flow limit when something freezes".
- **20:45:** "let us simplify": one switch, "do not respect the limits when at least one room falls below 7",
  in place of three options (a lower sum near freezing; never; as it was). So no second number.
- **20:46:** a switch per zone instead, as a garage or cellar that is always below 7 °C would take the limits
  away for the whole winter. A zone is read as a room, that is a VT thermostat; told to the owner.
- **20:47:** a new tab in the configuration. **20:51:** W66's mark "too small to heat alone" moves there too.
- **20:37, on W66's notice:** "we steer only the boiler". A marked room is never named for its long wait.
- **20:51:** "remember MCP": the assistants must know it, and the rest of 0.4. Read as: what they are told. The
  tools only read (`plan-m-mcp.md`, decision 3), and that stays.

Told to the owner with these, and not objected to: on at first; only a real reading counts, no reading is no
frost; the limits are back once every room that lifted them is at 9 °C; an opening that cannot be read does
not lock then; with all valves surely shut the boiler still does not start; the least pause (W4) and the
low-flow alarm stay.

**Ours:** the room must also **ask for heat** (told at 20:51) and have **its own valve not surely shut** (the
critic; told after). One that is switched off in VT, has its window open, is at its setpoint or has its valve shut
gets no water: heating with too little flow would not help it. Both only keep the boiler's protection on for
longer.

## Facts

Paths are under `custom_components/vtherm_smart_boiler/`, as of `qas` 1904c7ea.

1. `core/valve_guard.py` gets no temperature: a lock or too small a sum holds with no time limit, in frost
   too. `core/controller.py`, `_want_heat`, row 8, before VT's call. Tests: `test_the_limit_holds_in_frost_too`,
   `test_a_lock_in_frost_lasts_twelve_hours_and_ends_when_the_valve_is_back`.
2. `core/small_rooms.py`: `FrostWatch`, `_follow_frost`, for marked rooms only: an hour with no reading counted
   as near freezing. Carried in `ControlState.small_frost`, and over a new session by `core/loop.py`.
3. `core/controller.py`, `_judge_marks` and `_follow_guard` run twice in a step that ends a burn with the guard
   free.
4. Some valves let no water through up to 11 to 22 % (W61's plan, fact 29). So near freezing the boiler may run
   against almost no flow, get hot, start often and stop by its own protection. That is the owner's choice ("do not
   respect the limits"). The low-flow alarm comes only where all valves are at 5 % or less: between that and about
   22 % nothing warns. The setting's description and the guide say so.
5. VT's frost preset is 7 °C by default (W66's plan, fact 4). A room kept there never reaches 9 °C, so it lifts the
   limits at each of its calls, all winter: the setting's description says to untick it.
6. `config_flow.py`: the menu is `SECTIONS`; each item has a step, a label in `menu_options` of `config` and
   `options`, and `section_shown`. VT hands its rooms over only once the entry is set up, so a first setup
   knows no room, and the hold cannot be chosen there.
7. Nothing of W61 or W66 is released yet: no migration. A stored `valve_guard_small_frost` is no longer read.
8. `core/zones.py`, `room_trusted`: false while VT is in safety mode, while the thermometer is unavailable, and after
   a start until VT measures again (`ZoneState.temperature_at`). A thermometer that hangs but still shows a value
   stays trusted for as long as VT believes it.
9. `settings_ws.py`, `_Drive`: the page's save opens a fresh flow and sends the values the page holds. So the rooms
   offered there may not be those the page showed.
10. `__init__.py`, `_follow_entities`: every entity the options name is followed, and its removal raises
   `entity_removed`.

## The rules

**F1. Near freezing,** per room, from step to step, kept in memory only:

- It begins at a reading below 7 °C (`FROST_BELOW`) and is over at 9 °C or more (`FROST_RELEASE`). Equal is
  equal: 7.0 °C is not below.
- Only a real reading says either: fresh, from −30 to 45 °C, and trusted (not `room_sensor_lost`), or measured by
  VT less than an hour ago (`temperature_at`): so a restart or a short safety mode does not hide a cold room.
- With no real reading what was known stays, for an hour at most since the last one (`UNKNOWN_HOLD_S`); then
  the room is not near freezing. So a thermometer that is gone never takes the limits away for long. One that hangs
  and still shows a value is believed for as long as VT believes it, as everywhere in the plugin; the guide says so.
- Nothing known before, as after a start: not near. A kept time later than now counts as now; a measurement VT dates
  later than now, by a clock set back since, tells nothing: a dead thermometer would count as read until then.
- The assistants are told "not known" where no real reading is less than an hour old: the limits count, but the room
  may be cold.

**F2. What lifts the limits:** a room that is near freezing, asks (`GuardRoom.asks`), is not outside the boiler
on purpose, is not on the list of rooms that keep the limits, and whose **own way is not surely shut**: its water
passes (rule 10), and

- one of its own openings counts above 0 (rules 2 to 4), or it cannot tell its opening (rule 8's `locks_heating`):
  it **has a way**; or
- a relay of it is on and still within its opening time: its way **is opening**.

One room is enough. All rooms are followed, those on the list too, so the diagnostics tell them.

**F3. While the limits are lifted:**

- no mark counts (W66), and nothing locks;
- before a start: free where such a room has a way or the sum is enough; else `opening`, an ordinary start;
- in a burn: free. A way ends the waits of rules 6 and 6b; one that is only opening does not: they run as
  without the lift, and hold as it goes without having opened. Else a relay on for less than its opening time at
  every cycle would keep a burn going for ever, with no water through its valve. For the same reason an opening way
  puts the hold off by one opening time at most (W68, 2027-01-02): several cold rooms whose relays take turns, none
  of them on for long enough, would else keep the burn together. The hold is `opening` then, and heating starts
  again as soon as one of them has opened. Two things are accepted there: in the recognition period after a
  restart, ten minutes at most, the burn kept is not cut by an `opening` (nothing new is decided then); and while
  relays go on taking turns "Gives no heat" keeps its last value, as in any opening time, until for a moment none
  of them is on.

So the state is `free` or `opening`, never another. Where no room lifts, every rule stands whole, rule 8's lock
too: with the cold room's own valve surely shut nothing starts for it.

**F4. When the lift ends,** the limits count again at once: before a start the start sum is asked for; in a burn
the sum below the stop holds after the wait, as ever. So a burn is not cut at once.

**F5. What stays:** VT or Zone Boiler Demand calls; the boiler's own fault, the least pause, the outdoor cut-off,
VT's "Stopped", a mixing valve closed for safety, the low-flow alarm, the repairs of a valve that cannot be read.
The lock's alarm ends as the lock does, also where VT does not call: the limit then keeps nothing back, and that VT
does not call is VT's. Its words "a room is near freezing" stay for a room that does not lift the limits.

**F6. The long hold's repair** (W61) never names a marked room.

**F7. Stored values never put the limit out of use:** not a list, no exceptions; an entry that is no entity ID is
left out and logged at setup, as W66's S5.

## Interfaces

The coder and the test writer work from these names alone.

**Options,** in the section `control`, no migration:

| Key, constant in `control_config.py` | Type | Missing |
|---|---|---|
| `valve_guard_frost_kept`, `VALVE_GUARD_FROST_KEPT` | list of climate entity IDs: the rooms that **keep** the limits near freezing | none: every room lifts them |

- Gone: `valve_guard_small_frost`, `VALVE_GUARD_SMALL_FROST`, `GuardConfig.small_frost_alone`.
- `stored_frost_kept(data) -> tuple[str, ...]`, as `stored_small_rooms`. The check of bad entries
  (`unusable_small_rooms`) covers both lists; the log line names the one.
- `map_control_entities` visits this list as W66's: a rename is followed while the hold is on. A removed room in
  it raises **no** repair, and no repair names this field: an exception for a room that is gone does nothing.

**`core/near_freezing.py`,** new, pure; `FrostWatch` and its helpers leave `core/small_rooms.py`:

```python
FROST_BELOW, FROST_RELEASE = 7.0, 9.0  # °C


@dataclass(frozen=True, slots=True)
class FrostWatch:
    near: bool = False
    read_at: float | None = None  # the last real reading; None: none yet


def follow_near_freezing(
    previous: Mapping[str, FrostWatch],
    option: GuardConfig | None,
    zones: Sequence[ZoneState],
    now: float,
    *,
    max_age_s: float | None,
) -> dict[str, FrostWatch]: ...


def lifting_rooms(
    watches: Mapping[str, FrostWatch], option: GuardConfig | None, rooms: Sequence[GuardRoom]
) -> tuple[str, ...]: ...
```

`lifting_rooms`: the rooms near freezing that ask, are not outside and not on the list; whether their own way is
open is the guard's to judge. Sorted. Both give nothing with the limit off or unusable. A room not among the zones is
dropped once its hour is over. Neither raises; the same `now` twice gives the same answer.

**`core/valve_guard.py`:** `GuardConfig.frost_kept: tuple[str, ...] = ()`; `follow_guard(..., may_lift: Sequence[str] =
())`, from `lifting_rooms`; `GuardState.lifted_by: tuple[str, ...] = ()`, those of them whose own way is open or
opening (F2), sorted: the limits are lifted where it is not empty. Then `GuardState.small_rooms` is empty and
`all_pct` is `None`. A rule 13 in the module's list. `sum_pct`, `start` and `stop` stay as they are.

**`core/small_rooms.py`:** `follow_small_rooms(option, rooms, *, unread_ways, settled) -> tuple[GuardRoom, ...]`: S3
alone.

**`core/controller.py`:** `ControlState.near_freezing: Mapping[str, FrostWatch]` in place of `small_frost`; carried over
by `core/loop.py`. Order in the step: the rooms' valves, the watches (once in a step), the marks, the guard.

**`control.py`:** `ControlUnit.limits_lifted_by -> tuple[str, ...]` in place of `small_near_freezing`; the long hold
leaves out `self.small_rooms`, whole. A log line at debug level as the limits are lifted and as they are back: a relay
in VT's cycle does both every few minutes.

**Told:**

| Where | What |
|---|---|
| "Heating held" | one attribute more, `limits_lifted_by`: the climate entity IDs, empty where none, `null` where the sensor knows nothing |
| page, card "Open valves" | one line while lifted, `checks.valves_lifted` with `{sum}` and `{rooms}`, in place of `checks.valves_open` and of any hold's line: no start or stop sum beside it; the view of the limit gets `lifted_by`, the rooms' names |
| diagnostics | `limits_lifted_by` and `near_freezing` in place of `small_near_freezing` |
| journal and assistants' settings | the stored list under a label of its own, "Rooms that keep the limits near freezing", as the form's label says the opposite: `valve_guard_frost_kept` in `options.step.room_limits.data`, a key no form field has |

No new reason code, no new journal entry.

## The form

A new menu item `room_limits` right after "Control mode", in both flows, shown only where control is offered and the
hold is stored (`valve_guard` is `true`). Two fields, each a `SelectSelector`, `multiple`, mode `LIST` (a tick for each
room, by its name; the values are entity IDs), sorted by name:

1. `valve_guard_small_rooms`, W66's list, moved here from "Control mode", where it was an entity picker. Offered: the
   rooms of `GuardView.rooms` not outside the boiler that tell an opening, and those stored. Ticked: those stored.
   Not shown where nothing is offered.
2. `valve_guard_frost_rooms`. Offered: the rooms of `GuardView.rooms` not outside the boiler. Ticked: all but the
   stored exceptions.

A room marked as small that VT no longer has is offered under its entity ID. A stored exception that is not offered
is not shown and stays stored.

- Saved: the ticked ones of the first as `valve_guard_small_rooms`; of the second the rooms **this form offered** and
  that are not ticked, with the stored exceptions it did not offer, as `valve_guard_frost_kept`. The flow remembers what
  it offered: a room VT hands over between the form and its answer never becomes an exception. Each only where it
  differs from what is stored; an empty list, where nothing is stored, is not written. A form confirmed unchanged
  changes nothing.
- The page (fact 9): with its values the page sends, for each list of ticks it shows, the choices it offered
  (`offered`: by item, step and field). A choice the page did not show keeps the value the fresh form gives it. A
  page that sends none is answered as before.
- W66's refusal `valve_guard_small_rooms_never` moves here with the field and its rule. "Control mode" judges the list
  no more: a hold switched on beside a stored list that leaves no other room is harmless, as no mark counts then (S3).
- No room to offer, as VT starts or reloads: the form with no field and a sentence that says so; confirming it
  changes nothing.
- An answer that is no list or names a room not offered is refused by the selector.
- "Control mode" has neither of W66's two fields. Its note `guard_note_reach` leaves out the rooms stored as small.
- At the simple level as at the advanced one: shown by the same rule as the limit itself.

## Texts

Field descriptions are at most 240 characters, the placeholders' names counted. `{frost}` and `{release}` are 7 and
9 °C in Home Assistant's unit. No text promises protection from freezing.

| Key | English | Polish |
|---|---|---|
| menu, step title | Rooms and limits | Pokoje i limity |
| step description | How each room counts for the limit of open valves (“Start only with enough valves open” in “Control mode”). The boiler still heats only when Versatile Thermostat calls. | Jak pokoje liczą się w limicie otwartych zaworów („Start dopiero przy otwartych zaworach” w „Trybie sterowania”). Kocioł nadal grzeje tylko wtedy, gdy woła Versatile Thermostat. |
| `valve_guard_frost_rooms`, label | Ignore the limits below {frost} | Nie respektuj limitów poniżej {frost} |
| its description | All rooms at first. While such a room asks for heat below {frost}, until it is {release}, the boiler may heat with too few valves open: it may get hot and start often. Untick rooms that are always cold or kept at frost protection. | Na początku wszystkie. Gdy taki pokój prosi o ciepło poniżej {frost}, aż będzie miał {release}, kocioł może grzać przy zbyt małym otwarciu zaworów: przegrzewać się i często startować. Odznacz pokoje stale zimne lub na ochronie przed mrozem. |
| no rooms now | Versatile Thermostat names no rooms now. Open this again in a moment. | Versatile Thermostat nie podaje teraz pokoi. Otwórz to okno ponownie za chwilę. |
| `valve_guard_small_rooms`, label and description | as in W66's plan | as in W66's plan |
| stored list, label for the assistants | Rooms that keep the limits near freezing | Pokoje, w których limity obowiązują także blisko zamarzania |
| page, `checks.valves_lifted` | {sum} % open. The limits do not hold now: near freezing ({rooms}). | Otwarcie: {sum} %. Limity teraz nie obowiązują: blisko zamarzania ({rooms}). |
| `valve_guard`, its description's last sentence | With the hold, a room calling alone that opens too little or cannot be read stays cold; near freezing see “Rooms and limits”. | Z blokadą pokój, który woła sam, a otwiera się za mało lub nie da się odczytać, nie dostanie ciepła; wyjątek: „Pokoje i limity”. |

**Texts that are no longer true and change with it,** English and Polish: `checks.valves_hint` and the page's other
sentences on the limit; `valve_guard` in "Control mode"; the repair `valve_opening_lost`; the form's notes on rooms that
never tell; the lock's repairs, where they say that frost calls are held too.

**Places a menu item needs:** `SECTIONS`, `CONTROL_ITEMS` and `control_item_shown`, `SETTING_GROUPS` and the two rows of
`SETTINGS` in `config_flow.py`; `_CONTROL_STEPS` in `settings_state.py`; `GROUPS` in `frontend/src/settings.ts`; the
list of steps in `frontend/src/journal.ts`; `_applies` in `llm.py`.

## The assistants' tools

An audit of `llm.py` against the whole of 0.4 (2027-01-01). No tool changes anything, and none is added. Names as ever
only where exposed; numbers of rooms and valves always.

| Tool | New or put right |
|---|---|
| Boiler status, `valve_guard` | `limits_lifted_by` and `limits_lifted_by_count`; its `status` in words of the description, "small rooms" too; `problem` described; `alarm_cannot_come_because`: what in this installation keeps the low-flow alarm from ever coming, as the form's notes say (a bypass, no pump signal, no hot-water signal), for with "alarm only" it is the only guard |
| Boiler status, `hold_last_valves` | `shut_late_count` and `shut_late`: valves a late command of the plugin may have shut (the alarm `valve_not_closed`'s other finding), so the room may stay cold |
| Boiler status | `start_due_at`: when VT's activation delay ends, as "Heat call" shows it; `no_heat`, its reason, `boiler_pauses` and `rooms_calling` described |
| Rooms | while the limit holds heating: `too_small_to_heat_alone` and `limits_ignored_near_freezing` (the settings of each room); `near_freezing`; and, as the thresholds tile tells it, whether the room can start the boiler alone |
| Alarms | `repairs`: the plugin's open repairs in Home Assistant — key, title, severity, since when —, those the user dismissed left out. A title's placeholder for a room, a zone, a circuit or an entity is shown as "…"; so the tools say "a valve may have been left open", "rooms have waited an hour", "a room is near freezing" |
| Settings | the two lists of the new tab under their labels; the values of `valve_guard_status` whole; the limit, its numbers and the least pause left out as not offered where VT is older than 14 and nothing is stored |
| Journal | the cause of `valves_held_end` in words: today its raw code comes out, as no text has that key. The least pause is described as never told there |

Left as it is, on purpose: Zone Boiler Demand's zones by name; its own codes; the form's notes on single rooms.

## Tests

**Core.** F1: 6.9, 7.0, 7.1, 8.9, 9.0 °C, up and down; not trusted but measured 59 and 61 minutes ago, not fresh, out
of range, no number, no zone; the hour, at it and past it; the clock set back; a start at 8 °C; a start at 6 °C with the
measurement older than the start. F2: asks or not, outside, on the list, two rooms of which one is back at 9; its own
valve at 5, 5.1 and 10 %, at VT's closed position, held open by the plugin, shared with another room; its relay off,
on for less than its time, on; not read; names no device; behind a mixing valve closed for safety and an idle one.
F3: sum 6 with X 50 is free, before a start and after an hour's burn; the cold room's valve shut and another room's at
10: held; shut, and an opening elsewhere not read in a room that asks: locked, as ever; a relay just on: opening, in a
burn free; a marked relay alone: free; with a bypass. F4: the lift ends in a burn with the sum at 10: free for the
wait, then held. Nothing lifted: every test of W61 and W66 as before. F7's bad lists.

**On a real Home Assistant,** both write paths: a room at 6 °C with its valve at 10 % and VT calling: the boiler
heats, VT hears no "no"; at 9 °C the limits are back. VT not calling: nothing. The garage at 3 °C on the list: the
limits hold. A room switched off at 3 °C: they hold. All shut: nothing. The lock lifted, its alarm gone. The
least pause still waits. A thermometer that turns unavailable: after an hour the limits are back. A restart with the
room at 6 °C measured ten minutes before.

**The form:** the tab shown and hidden; W66's list there and no more in "Control mode", its refusal too; all ticked at
first, the garage unticked and ticked again, unchanged, no rooms, a room that is gone, a room renamed, one removed (no
repair), garbage stored. The options VT 13 leaves. A room VT hands over between the form and its answer, in Home
Assistant's form and on the page's path: no exception. A stored exception VT does not hand over now: kept by a save.

**Told:** the sensor's attribute in each state, the card, the diagnostics redacted, the texts in both languages. The
assistants' tools: each row of the table above, with a thermostat and a valve exposed and not; a repair whose title
names a room; each cause of `valves_held_end` in words, in both languages.

**Tests of W66 to move or change:** `tests/core/test_small_rooms.py`, `test_controller_small_rooms.py`,
`tests/test_fixed_values.py`, `test_defaults.py`, `test_small_rooms_texts.py`, `test_translations.py`,
`tests/integration/test_valve_guard_small_settings.py`, `small_rooms_support.py`, `connections_record.json`,
`frontend/src/settings.test.ts`.

## J4

No scenario of `devenv/j4/` can bring this about: the bench has no decider yet (W61's plan). To be added with VG1: one
room at 6 °C, its valve at 10 %, heats; the same room on the list does not.

## Documents

English and Polish: the user guide (4.3: the limit, "Rooms too small to heat alone", a part of its own "Near freezing",
with the risk of fact 4, a thermometer that hangs, rooms kept at frost protection; 4.15 by the table above, and two
errors there: `least_pause` is the status tool's, and `locked_circuits` names circuits always; the sensors in 4.16; the
settings in 12.11; each sentence that frost calls are held too), `scope.md` (principle 12, exception
8; §7; the defaults, with principle 11, of which this is the second option on at first; the
fixed values), `technical.md`, `references.md`, the board's rows; `CHANGELOG.md`,
`[Unreleased]`, in the item of the limit. W66's plan: a note at its S4 that this plan took its place.
