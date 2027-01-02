# Plan W68 — the plugin tells what it could not read

Status: where this item stands is on [the board](../plan.md).

## In short

- On the test Home Assistant one part of an assistants' answer came back empty after a restart. The
  log had the reason; nothing else did. An empty field looked just like "not known yet".
- So the plugin keeps a list of its failed reads and gives it in the diagnostics file. An assistants'
  tool says when its answer is incomplete. Both say **which part**, never whose: no name, no entity,
  no text of the error.
- It also tells why a valve was not kept open for the boiler's pump (W9). Until now only the log for
  debugging had it.
- The reports change nothing in control: nothing is written to a boiler or a valve because of them. One
  fault in control, found while the paths were listed, is put right beside them (W68.7).

## The owner's decisions (2027-01-02)

- The findings of the test run are put right at once, in one pull request.
- The plugin reports what it could not read: the three reports below, in the same pull request ("yes").
- The tests touch every path of what changed since 0.3.3.

## What is built

**W68.1 Failed reads.** `core/failed_reads.py` counts, `failed_reads.py` keeps one list for each
Home Assistant run, across the plugin's reloads. For each place that failed: `place` (a fixed code),
`error` (the error's class), `where` (the plugin's own file and line), `count`, `first` and `last`. At
most 50 rows; a place beyond them still counts as failing. The counting itself never raises.

The rule: every error the plugin catches without expecting it, and logs with its trace, is counted
where it is caught. A test reads the code for it. Not counted: a write to a device that failed, which
has its own alarm, and an answer of another shape from another version of Versatile Thermostat, which
is "not known".

**W68.2 The log.** An error is logged with its trace once; again only after that read has worked and
fails anew. Between, it goes to the log for debugging. Places that had a rule of their own for the log
keep it, and only count here: such a count keeps no other error of its place out of the log.

**W68.3 The diagnostics file** has `read_failures`, the list, empty where nothing failed; also while the
entry does not run.

**W68.4 The assistants' tools.** An answer a part of which failed has `incomplete`, the places' codes,
sorted; absent where nothing failed. The status tool says so also after a failed step of control, until
a step works again: what it tells is then empty or not now's. A tool that fails whole answers an error, as before. Each tool's
description says it.

**W68.5 Why a valve is not kept open.** For each valve Versatile Thermostat closed while "Keep the last
valves open until the pump stops" is on, the last reason it was not kept open: the room, the valve, the
cause's code, when. In the status tool as `not_held` (with the cause in words, and `not_held_count`; a
room and a valve named only where exposed), in the diagnostics under `valve_hold`. Forgotten once the
valve is held, the room goes, or the option is off.

**W68.6 The findings put right with it:** a repair restored after a restart is told with its severity,
and one repair that cannot be read hides no other; the settings tool gives the limit's wait the
default its form starts from (10 minutes where a room has a relay); a list of rooms comes with the
rooms' names (`value_names`; in the journal `before_names` and `after_names`), `null` for a room not
exposed; the guide says that after a start or a saved setting a valve is not kept open until the
room's thermometer reports anew.

**W68.7 What the list of all paths found:**

- **A burn without end near freezing.** With several cold rooms on relays that took turns, each on for
  less than its opening time, some way was always "opening", and the burn went on against shut valves.
  An opening way now puts the hold off by one opening time at most
  ([plan W67](plan-w67-limits-near-freezing.md), F3); heating starts again as soon as one of them has opened.
- **The page's card "Open valves"** was gone while "Heating held" gives no state (control waits for
  data). Where the limit is on it now says "Not known now."; the lock's alarm, which exists only with
  the limit on, tells that it is.
- **The rooms that lift the limits** were told also while control does not set the boiler's heating.
  Nothing holds then, so none is told. While control waits for data and its last command stands, they
  are "not known", not "none".
- The attribute `limits_lifted_by` of "Heating held" had no name in Home Assistant.

## The places

| Code | What could not be read |
|---|---|
| `tool_<name>` | a whole answer of that assistants' tool |
| `settings_texts`, `repairs_texts`, `entity_texts` | words; codes stand in their place |
| `settings_defaults` | which settings not stored are in force at their defaults; those are left out |
| `repairs`, `repair_titles` | the open repairs, one repair's title |
| `rooms_call_alone` | whether a room starts the boiler alone |
| `control_step`, `control_listeners` | a step of control; what shows its state |
| `hand_back`, `carry` | the hand-back; what a settings save carries over |
| `off_hold` | how long an "off" of VT is waited out |
| `held_valves`, `held_valves_shown` | the valves kept open: the work on them, what is told of them |
| `valves_not_held` | why valves were not kept open |
| `mixing_valves`, `second_circuit` | the mixing valves, the circuit the boiler mixes |
| `hot_water_request`, `heat_now_return` | the request for hot water, the old "heat now" |
| `repairs_raised` | a repair that could not be raised or taken back |
| `vt_thresholds`, `control_values` | VT's thresholds, control's worked-out values |
| `interface_restarts`, `ignition_counts` | the boiler's interface's restarts, the ignition counts |
| `diagnostics_outdoor_sensor`, `diagnostics_valve_guard`, `diagnostics_decider`, `diagnostics_held_valves`, `diagnostics_control_state` | a section of the diagnostics file |
| `vt_hooks`, `vt_decider` | what VT tells or asks the plugin, and the plugin's place in VT |
| `monitor`, `analysis`, `why`, `outdoor_silence`, `outdoor_silence_notice`, `rooms_cannot_call`, `lowest_water_evidence`, `forecast_snapshot` | the monitor's look, an analysis, its evidence |
| `advice`, `stored_data`, `history`, `journal` | what is stored, for the next run too |
| `device_files`, `page`, `setup` | the connections' files, the page, the end of a failed setup |

## Tests

- Counting: first, again, worked and failed anew; two errors at one place; the 50 rows; a count that
  itself fails; no name, ID or error text in any row.
- Each tool with a part failing: `incomplete` names it, the rest of the answer stands; nothing failing:
  no `incomplete`; the next answer after it works again has none.
- The diagnostics file with a failed section, and while the entry does not run.
- `not_held`: each cause as VT closes a valve; exposed and not; forgotten as above; with the option
  off; nothing of it changes what is written to a valve.
- All tools and the diagnostics file after Home Assistant's own stores are loaded as after a restart;
  each start value of the settings' forms against the default the settings tool tells, in a house with
  valves only, with a relay and mixed; every cause and reason code in the user guide, in both languages.

## J4

None of its own: the test Home Assistant reads the tools and the diagnostics file in every run.
