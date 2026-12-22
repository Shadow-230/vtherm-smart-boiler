# Plan W42 — A mixing valve left as the plugin set it

Status: where this item stands is on [the board](../plan.md).

Plainly: when control ends, the plugin hands a mixing valve back: a controller gets its old
temperature, a position valve is closed. A write that fails is tried again. But if control, the
circuit or its entity has just left the settings, or the plugin is removed, nobody tries again and
nobody is told. The valve stays where the plugin left it. Renaming the entity alone is enough to
lose the old temperature.

## Start here

W42-D1 is decided: (a), the notice (the owner, 2026-12-21). The owner gave the word to build it
on 2026-12-21, and every step is done. The item is aimed at the next release
([`plan-0.3.md`](plan-0.3.md), group G).

**Order with W41** ([`plan-w41-mixing-range.md`](plan-w41-mixing-range.md)): both change
`mixing_drive.py`. W41 first, then W42, **one pull request for both**.

## Where this comes from

- "A held mixing drive of a unit that only hands back (not settled)" in
  [`plan-dr-docs-second-correction.md`](plan-dr-docs-second-correction.md), "What this plan does
  not build", to be traced first.
- **The verdict: partly confirmed**, by reading the code. It needs a hand-back that failed, or a run
  that never made it, **and** settings that no longer name the same circuit and entity. A rename
  needs no failure.
- The plan's critique of 2026-12-21, checked in the code by the main session: cut to the smallest
  safe version. Raw notes: `research/2026-12-21-w42-mixing-held-notes.md` (git-ignored).

## Facts

Verified on `qas` 6d564213 by reading the code (paths under
`custom_components/vtherm_smart_boiler/`); nothing was reproduced by a test.

1. While a drive holds its entity, the control store keeps the entity, the kind of drive, the target
   found and the value written (`control.py:1557`, `mixing_drive.py:445-456`).
2. A start takes the record back only for a circuit with the same ID, entity and drive
   (`mixing_drive.py:458-479`). Anything else is dropped without a word. A unit that only hands
   back has no valves (`control.py:1141-1146`), and there is none at all where the boiler is owed
   nothing (`__init__.py:1792`): the record then stays in the store, unread, and control added back
   months later would take the old hold up again.

| Case | Today |
|---|---|
| Control switched off while held, then a restart | sound: handed back at once; a failure is tried every step, also after the restart |
| A settings save and reload, or a crash and a restart, with the same circuit | sound: handed back, or taken back and tried again |
| Control or the circuit removed, the entity or drive changed, a relay chosen | the old run hands back first; **a write that fails is dropped** |
| A crash while held, and the settings changed before the next start | **never handed back** |
| The entry removed | the unload hands back; **a failure is not told**: only the boiler's debt is read (`__init__.py:1520-1546`) |
| The settings unreadable | **only the boiler's debt is told** (`__init__.py:1700-1728`) |
| The entity renamed while held | the drives do not follow (`control.py:1445-1461`): the hand-back goes to the old name and fails, **the record is dropped**; the next run takes the plugin's own value for the user's |

3. *In a house:* a controller stays at the plugin's last temperature, after a safety close its
   lowest: a cold floor. A position valve stays, say, 40 % open with nobody regulating it, while the
   boiler goes to its own control: the floor may get too-hot water, and only its safety limiter
   protects it.
4. The boiler has a precedent: where its hand-back cannot be made, a repair issue asks the user to do
   it by hand (`__init__.py:1804-1821`), and a lasting one after removal (`:1524-1533`).
5. A fixable issue with no flow of its own gets Home Assistant's plain confirmation
   (`repairs.py`'s last line; Home Assistant 2026.11.3 `components/repairs/issue_handler.py:92-95`),
   which deletes the issue and calls nothing of the plugin.

Assumed: that a write fails at the very moment of a save is rare — a device off the network, or one
being replaced, which is also when a circuit is edited.

## Decision

**The owner, 2026-12-21: (a), as recommended.** The one decision of the next release's plans that no
source settles (the owner's rule of 2026-12-21: the literature first, the owner where it is silent).
Makers' papers describe where an actuator goes by itself when its bus is lost, not who puts back a
valve that a removed controller had set. What was read:
`research/2026-12-21-next-release-decisions-literature.md` (git-ignored).

### W42-D1 A valve's hand-back that failed, and the settings no longer name it

Also where the plugin was removed. As long as the same circuit is in the settings, it is tried again
as today.

- **(a) Recommended. The user is told, once and lastingly.** A repair issue names the entity and what
  to set by hand: a controller to its old temperature, where known; a position valve closed. The
  plugin then forgets the hold and never writes there again. *In a house:* **a position valve may
  stay part open until someone acts, with only the floor's safety limiter protecting it**; a
  controller stays at the plugin's last temperature. The notice stays until it is confirmed.
- **(b) Tried every minute until it is made, whatever the settings say.** *In a house:* the valve is
  handed back within a minute of its device coming back, with nobody acting; a target the user set
  meanwhile must be recognised and left. *The cost:* a second keeper of hand-backs beside control,
  with its own timer, store and confirmation, that must never write to an entity a circuit or a room
  uses now — much code on the control path for a rare case.

## What is built without a question

- **The drives follow a rename at once**, so the save's hand-back goes to the new name. If the new
  name has no state yet at that moment, the hold is stored under it, and the next run tries again.

### The notice (W42-D1 a)

- **One place at the setup.** After the store is read and before any unit is made, the stored holds
  are compared with the circuits control will drive. A hold with its circuit goes to the unit, as
  today. Every other one raises its issue and leaves the control state, which is then saved. This
  covers a setup with control, without it, with a unit that only hands back, on a relay, and after a
  crash with changed settings.
- **Settings unreadable:** the issue is raised for every hold, and the record stays. The next
  setup that can read the settings decides: taken back → the issue goes; else as above.
- **Removal:** an issue for every hold in the state read; it outlives the entry, as do those
  already up.
- **When it goes:** on the user's confirmation, or when its hold is taken back (above); never by
  itself. A second start finds no record and raises nothing; the issue still up stays, as Home
  Assistant keeps it. A state that could not be saved tells again, as the same issue.
- **The integration disabled, or its setup failed with the settings read** (added after the code's
  critique, 2026-12-21): a hold still in the state then is told too, and the record stays. The next
  setup takes it back and the issue goes. The boiler's own "hand-back owed" is told in these cases
  already.
- **The entity is driven by another circuit now** (added likewise), with control switched on: no
  issue, and one that is up goes, since the plugin writes there again. With control switched off
  nothing writes there, so it is told as above. The record leaves the state; the log keeps the old
  temperature. The new circuit's hand-back puts back what it found itself.
- **The entity a circuit no longer uses** (added likewise): of a circuit's two drive fields only the
  one its drive uses counts as named. The other, hidden in the form, is not followed in a rename,
  raises no "entity gone" notice and bars no other field from that entity.
- One issue per entity, persistent, a warning. The old temperature is stored already capped at the
  circuit's maximum, and shown in Home Assistant's unit; without one, the text says it is not known.

## Steps

`sb-coder` **on Opus** and `sb-test-writer` side by side, then `sb-docs-writer`.

- ✅ **W42.1 — `mixing_drive.py`.** A pure function that splits the stored holds: with their circuit,
  to be told, unreadable (no entity named: a log line, dropped). `stored` caps the target found.
  `MixingDrives.rename_entity`, called by `ControlUnit.rename_entity`, whose answer it joins.
- ✅ **W42.2 — `__init__.py`, texts.** The step at the setup, in `_async_report_owed_stored` and in
  `async_remove_entry`; the issue, `mixing_left`, with three texts (a controller with its old
  temperature, without it, a position valve), in `en.json` and `pl.json`. The boiler's hand-back
  (`owes_hand_back`) is not touched, and neither waits for the other.
- ✅ **W42.3 — tests**, below.
- ✅ **W42.4 — docs** (English and Polish):
  - `scope.md`, **principle 11** (`:98-102`; Polish `:102`): "retried until it is confirmed" gets
    this exception — a mixing valve's hand-back that failed and that the settings no longer name is
    told, not retried. The same in §7's rule (`:1350-1354`; `:1425-1429`) and in "The hand-back" of
    a mixed circuit (`:560-563`; `:588-593`).
  - `user-guide.md`: "When control lets go" (`:1307-1313`; `:1367-1374`), the hand-back's chapter
    (`:2525-2529`; `:2614` on), the repair issues. `technical.md:480-497` and its twin.
  - `CHANGELOG.md`, `[Unreleased]`, **Fixed**: "**Mixing valve**: if its hand-back failed and its
    circuit, its entity or control has left the settings, or the plugin was removed, a repair issue
    names the entity and what to set by hand. Renaming the entity no longer loses the temperature it
    had before control. Before, the valve stayed as the plugin had left it, with no notice."

## Tests

Each asserts what is written to the valve, what is stored, the issue, and that the boiler's own
hand-back goes out as today.

**`tests/integration/test_mixing_drive.py`** — the split: the same circuit; another ID, entity or
drive; no circuits; two holds, one with its circuit. Unreadable: not a mapping, a list, no entity, an
entity that is no string → dropped, logged. The target found NaN, text, a truth value or missing →
told without a temperature. The found target above the maximum → stored capped.

**`tests/integration/test_control_mixing.py`, `test_stored_options.py`**

- **The outline that proves the fault:** A holds, 30 written, 35 found; the entity unavailable;
  control taken out by a save → the issue names it and 35 °C, the store holds no `mixing`, nothing is
  written once it is back. B → "close the valve". Today: no issue, the record left.
- The same with the circuit removed, its entity changed (the new one driven as usual), its drive
  changed, a relay chosen, the entity gone for good, a °F Home Assistant.
- The boiler owed as well: its hand-back made and confirmed, the valve told; each with the other
  failing. Two valves, one unavailable: one handed back, one told.
- A crash while held (the store seeded), then options without control or without the circuit → told.
- A second start → no new issue, the first still up; confirmed, then a start → none. Control added
  back with the same circuit → no old hold taken up.
- Options unreadable → told, the record kept; readable again with the same circuit → handed back, the
  issue gone; without it → still told, the record gone.
- Entry removed: handed back → no issue; failed, or the entry not running while held → the issue,
  outliving the entry; a store that cannot be read → the boiler's issue only, no crash.
- The store's save fails, or raising the issue fails → the setup goes on.
- Rename while held, control on and off: the old target written to the new name; **the new name
  without a state at the unload** → handed back at the next run. Two entities renamed at once.
- The sound cases stay: a save, a restart and a switch-off hand back once, no issue.
- `test_a_stored_drive_of_another_shape_is_left` changes: still nothing written; its records that
  name an entity are now told and cleared.

**Texts:** `tests/test_translations.py`.

## J4

To repeat: **MV1** (taking the valve) and **MV6** (the hand-back), on both mixing instances. No
present scenario makes a valve's hand-back fail while the settings change; the in-process tests
cover it.

## What it does not build

- A hand-back tried again without its circuit (W42-D1 b), a circuit taking over another's hold, a
  position checked after the write.
- A target that was unknown when control took the controller: nothing to put back, as today.
- The board's rows and `references.md`: the main session's.

## Added at the owner's word (2026-12-22): the two gaps the critique left

### G1 The temperature a notice names is never above the circuit's maximum

- **The gap.** A record written by an earlier version holds the target found before control
  uncapped (say 60 °C for a floor whose maximum is 40 °C). When no circuit takes it back, the
  notice could name that value.
- **The rule.** Each stored hold also carries `maximum`, the circuit's maximum that `found` was
  capped at. A told hold names `found` capped at its own `maximum`, only where both are finite
  numbers (no boolean) and `maximum` lies within the form's bounds for a circuit's maximum
  (`CIRCUIT_BOUNDS["max_flow"]`, 20 to 90 °C). Otherwise the text is `mixing_left_target_unknown`,
  never a number that may be above the floor's limit. The log line of a taken valve uses the same
  value. A hold its circuit takes back is unchanged. The pure function is
  `core.mixing.told_temperature`.

### G2 A notice lost to a crash is raised again; a hold stays until its notice is confirmed

- **Facts.** Home Assistant saves its repair issues with a delay: 10 s while running, 180 s
  during start-up (`helpers/registry.py`: `SAVE_DELAY`, `SAVE_DELAY_LONG`), and each later change
  postpones the write (`helpers/storage.py`, `async_delay_save`). The plugin tells at its setup,
  often during start-up; a power cut in that window lost the notice while the control state no
  longer held the hold. `helpers/issue_registry.py` `async_get_or_create` keeps
  `dismissed_version` of an issue that exists, so telling again keeps an ignored notice ignored.
  When the user confirms a fix flow, `components/repairs/issue_handler.py` (`async_finish_flow`)
  deletes the issue, and the registry fires `repairs_issue_registry_updated` with `action`
  `remove`, the domain and the issue ID; deleting an absent issue fires nothing.
- **The rule.** A told hold stays in the control state, in both stores, for as long as its
  notice exists, and every setup tells every hold no circuit takes back, again. A hold leaves
  only when its notice goes: the user confirms it (a listener, as long as the entry is loaded),
  or the plugin clears it because control drives the entity again. Then both stores are saved at
  once; a running unit's own copy is cleared too, so no later save brings it back. Every hold of
  the confirmed entity leaves, others stay. The listener ignores another domain, another issue
  of the plugin, `create` and `update`, and an ID whose rest is no entity; it never raises. A
  hold that names no entity is dropped and logged.
- **Accepted:** a notice confirmed while the plugin is disabled comes back once at the next
  setup. **Not covered:** at the plugin's removal the stores go with the entry; a crash within
  Home Assistant's save delay right after can lose that notice. If control starts driving the
  entity while the plugin runs, the hold leaves the state but its notice stays until the next
  setup with control on or the user's confirmation.

### Tests

- **G1, core:** found 60 and maximum 40 give 40; 35 and 40 give 35; equal gives the value; a
  swapped pair (40, 60) gives 40; a missing, `None`, text, boolean, NaN, infinite or out of bounds
  maximum, or such a `found`, gives not known.
- **G1, Home Assistant:** a record without `maximum` whose circuit left → the unknown text; with
  `maximum` 40 → 40 °C, also in °F; a new record carries `maximum` and a capped `found`; the log
  line of a taken valve; a record its circuit takes back is handed back capped.
- **G2:** after a setup both stores still hold the record; a lost notice returns with the same ID;
  a present one stays one; an ignored one stays ignored; a confirmed one takes its hold from both
  stores, with a unit running and without, and the next setup raises nothing; two valves, one
  confirmed → the other stays; a circuit clearing the notice removes the hold.
- **G2, negative:** a `remove` of another domain, of another issue of the plugin or with a bad
  ID, and a `create` or `update`, change nothing; a failing store save is logged, no crash, the
  next start tells again.
- The W42 tests that asserted a told hold leaves at once change to these rules.
