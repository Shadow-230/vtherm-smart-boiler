# Plan W67 — The limits near freezing: a switch for each room

Status: where this item stands is on [the board](../plan.md).

## In short

Two limits may keep the boiler from heating: the limit of open valves (W61) and, inside it, the mark "too
small to heat alone" (W66). Until now the limit held in frost too, and the mark was ignored near freezing by
a tick of its own. Now each room has one switch, "Ignore the limits below 7 °C", on at first, in a tab of
its own. While such a room asks for heat and is below 7 °C, until it is 9 °C, neither limit holds the boiler
back. Versatile Thermostat ("VT") or Zone Boiler Demand must still call. W66's tick goes.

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

Told to the owner with these, and not objected to: on at first; only a real reading counts, no reading is no
frost; the limits are back once every room that lifted them is at 9 °C; an opening that cannot be read does
not lock then; with all valves surely shut the boiler still does not start; the least pause (W4) and the
low-flow alarm stay.

**Ours, told to the owner at 20:51:** the room must also **ask for heat**. One that does not, for it is switched off in VT, its
window is open or it is at its setpoint, has its valve shut: heating with too little flow would not
reach it. It only keeps the boiler's protection on for longer.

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
   against almost no flow and stop by its own protection. That is the owner's choice ("do not respect the
   limits"); the low-flow alarm still comes where all are shut.
5. VT's frost preset is 7 °C by default (W66's plan, fact 4).
6. `config_flow.py`: the menu is `SECTIONS`; each item has a step, a label in `menu_options` of `config` and
   `options`, and `section_shown`. VT hands its rooms over only once the entry is set up, so a first setup
   knows no room, and the hold cannot be chosen there.
7. Nothing of W61 or W66 is released yet: no migration. A stored `valve_guard_small_frost` is no longer read.

## The rules

**F1. Near freezing,** per room, from step to step, kept in memory only:

- It begins at a reading below 7 °C (`FROST_BELOW`) and is over at 9 °C or more (`FROST_RELEASE`). Equal is
  equal: 7.0 °C is not below.
- Only a real reading says either: fresh, from −30 to 45 °C, from a thermometer that is trusted (not
  `room_sensor_lost`).
- With no real reading what was known stays, for an hour at most since the last one (`UNKNOWN_HOLD_S`); then
  the room is not near freezing. So a dead thermometer never takes the limits away for long. The clock set
  back: the hour counts from now.
- Nothing known before, as after a start: not near.

**F2. What lifts the limits:** a room that is near freezing, asks (`GuardRoom.asks`), is not outside the boiler
on purpose, and is not on the list of rooms that keep the limits. One is enough. All are followed, those on the
list too, so the diagnostics tell them.

**F3. While the limits are lifted** (`follow_guard(..., lifted=True)`):

- no mark counts (W66);
- **there is a way** where an opening counts above 0 (rules 2 to 4: a valve open, a relay on for its opening
  time), or where a room that asks cannot tell its opening (rule 8's `locks_heating`) and its water passes
  (rule 10);
- a way: free, before a start and in a burn, whatever the sum;
- no way, but a relay that is on and still opening: `opening`, an ordinary start;
- else as ever: `locked` where a circuit's way cannot be read, else `held`, "too few valves open". So with
  every valve surely shut nothing starts;
- in a burn, no way for the whole wait ends it, and rule 6b (everything read and shut for 3 minutes) stands.

**F4. When the lift ends,** the limits count again at once: before a start the start sum is asked for; in a burn
the sum below the stop holds after the wait, as ever. So a burn is not cut at once.

**F5. What stays:** VT or Zone Boiler Demand calls; the boiler's own fault, the least pause, the outdoor cut-off,
VT's "Stopped", a mixing valve closed for safety, the low-flow alarm, the repairs of a valve that cannot be read.
The lock's alarm ends as the lock does. Its words "a room is near freezing" stay for a room that does not lift
the limits.

**F6. The long hold's repair** (W61) never names a marked room, near freezing neither: its mark counts there only
where the limits are not lifted.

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
  it raises **no** repair: an exception for a room that is gone does nothing.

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

Both give nothing with the limit off or unusable. A room not among the zones is dropped once its hour is over.
Neither raises; the same `now` twice gives the same answer.

**`core/valve_guard.py`:** `GuardConfig.frost_kept: tuple[str, ...] = ()`; `GuardState.lifted_by: tuple[str, ...] =
()`, the rooms that lift the limits now; `follow_guard(..., lifted_by: Sequence[str] = ())`, lifted where it is not
empty. A rule 13 in the module's list. `start` and `stop` of the state stay the user's.

**`core/small_rooms.py`:** `follow_small_rooms(option, rooms, *, unread_ways, settled, lifted) ->
tuple[GuardRoom, ...]`: S3 as it is; with `lifted` no mark counts.

**`core/controller.py`:** `ControlState.near_freezing: Mapping[str, FrostWatch]` in place of `small_frost`; carried over
by `core/loop.py`. Order in the step: the rooms' valves, the watches, the lifting rooms, the marks, the guard; the
second time in a step likewise.

**`control.py`:** `ControlUnit.limits_lifted_by -> tuple[str, ...]` in place of `small_near_freezing`; the long hold
leaves out `self.small_rooms`, whole. A log line, info, once as the limits are lifted and once as they are back.

**Told:**

| Where | What |
|---|---|
| "Heating held" | one attribute more, `limits_lifted`: `true` or `false`, `null` where the sensor knows nothing |
| page, card "Open valves" | one line while lifted: `checks.valves_lifted` with `{rooms}`, in place of the sentence that the sum is too small; the view of the limit gets `lifted_by`, the rooms' names |
| diagnostics | `limits_lifted_by` and `near_freezing` in place of `small_near_freezing` |
| assistants' tool | `valve_guard.limits_lifted_by`, names where the thermostat is exposed; its description |
| settings in the assistants' tool | the stored list under a label of its own, "Rooms that keep the limits near freezing", as the form's label says the opposite |

No new reason code, no new journal entry.

## The form

A new menu item `room_limits` right after "Control mode", in both flows, shown only where control is offered and the
hold is stored (`valve_guard` is `true`). Two fields, each a `SelectSelector`, `multiple`, mode `LIST` (a tick for each
room, by its name; the values are entity IDs), sorted by name:

1. `valve_guard_small_rooms`, W66's list, moved here from "Control mode", where it was an entity picker. Offered: the
   rooms of `GuardView.rooms` not outside the boiler that tell an opening, and those stored. Ticked: those stored.
   Not shown where nothing is offered.
2. `valve_guard_frost_rooms`. Offered: the rooms of `GuardView.rooms` not outside the boiler, and those stored as
   exceptions. Ticked: all but the stored exceptions.

A stored room that VT no longer has is offered under its entity ID.

- Saved: the ticked ones of the first as `valve_guard_small_rooms`; the offered ones **not** ticked of the second as
  `valve_guard_frost_kept`. Each only where it differs from what is stored; an empty list, where nothing is stored, is
  not written. A form confirmed unchanged changes nothing.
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
| step description | How each room counts for the limit of open valves (“Start only with enough valves open” in “Control mode”). | Jak pokoje liczą się w limicie otwartych zaworów („Start dopiero przy otwartych zaworach” w „Trybie sterowania”). |
| `valve_guard_frost_rooms`, label | Ignore the limits below {frost} | Nie respektuj limitów poniżej {frost} |
| its description | All rooms at first. While such a room asks for heat and is below {frost}, until it is {release}, the boiler may heat with too few valves open. Untick rooms that are always cold, such as a garage. VT must still call. | Na początku wszystkie. Gdy taki pokój prosi o ciepło i ma poniżej {frost}, aż będzie miał {release}, kocioł może grzać przy zbyt małym otwarciu zaworów. Odznacz pokoje stale zimne, np. garaż. Wołać nadal musi VT. |
| no rooms now | Versatile Thermostat names no rooms now. Open this again in a moment. | Versatile Thermostat nie podaje teraz pokoi. Otwórz to okno ponownie za chwilę. |
| `valve_guard_small_rooms`, label and description | as in W66's plan | as in W66's plan |
| stored list, label for the assistants | Rooms that keep the limits near freezing | Pokoje, w których limity obowiązują także blisko zamarzania |
| page, `checks.valves_lifted` | The limits do not hold now: near freezing ({rooms}). | Limity teraz nie obowiązują: blisko zamarzania ({rooms}). |
| `valve_guard`, its description's last sentence | With the hold, a room calling alone that opens too little or cannot be read stays cold; near freezing see “Rooms and limits”. | Z blokadą pokój, który woła sam, a otwiera się za mało lub nie da się odczytać, nie dostanie ciepła; wyjątek: „Pokoje i limity”. |

## Tests

**Core.** F1: 6.9, 7.0, 7.1, 8.9, 9.0 °C, up and down; not trusted, not fresh, out of range, no number, no zone; the
hour, at it and past it; the clock set back; a start at 8 °C. F2: asks or not, outside, on the list, two rooms of which
one is back at 9. F3: sum 6 with X 50 is free, before a start and after an hour's burn; 5 and 0, all read: held; a
relay on for less than its time: opening; one valve not read in a room that asks: free, in a room that does not: held;
behind a mixing valve closed for safety: held; a circuit's way not read and all shut: locked; a marked relay alone: free;
with a bypass. F4: the lift ends in a burn with the sum at 10: free for the wait, then held. Nothing lifted: every
test of W61 and W66 as before. F7's bad lists.

**On a real Home Assistant,** both write paths: a room at 6 °C with its valve at 10 % and VT calling: the boiler
heats, VT hears no "no"; at 9 °C the limits are back. VT not calling: nothing. The garage at 3 °C on the list: the
limits hold. A room switched off at 3 °C: they hold. All shut: nothing. The lock lifted, its alarm gone. The
least pause still waits. A dead thermometer: after an hour the limits are back. A restart.

**The form:** the tab shown and hidden; W66's list there and no more in "Control mode", its refusal too; all ticked at first, the garage unticked and ticked again, unchanged, no rooms,
a room that is gone, a room renamed, one removed (no repair), garbage stored. The options VT 13 leaves.

**Told:** the sensor's attribute in each state, the card, the diagnostics redacted, the assistants' tools, the texts in
both languages.

## J4

No scenario of `devenv/j4/` can bring this about: the bench has no decider yet (W61's plan). To be added with VG1: one
room at 6 °C, its valve at 10 %, heats; the same room on the list does not.

## Documents

English and Polish: the user guide (4.3: the limit, "Rooms too small to heat alone", a part of its own "Near freezing";
the sensors in 4.16; the settings in 12.11; the sentence that frost calls are held), `scope.md` (principle 12, exception
8; §7; the defaults; the fixed values), `technical.md`, `references.md`, the board's rows; `CHANGELOG.md`,
`[Unreleased]`, in the item of the limit. W66's plan: a note at its S4 that this plan took its place.
