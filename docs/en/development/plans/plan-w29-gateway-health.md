# Plan W29 — The gateway's health, and the counts nobody asks the boiler for

Status: where this item stands is on [the board](../plan.md).

Plainly: the plugin already notices when the boiler's interface restarts, where the user picked a
sensor that shows it. What the user cannot see is how often it happens. This plan adds that count to
the page, says in the guide which sensor to pick for each interface, and refuses a sensor that cannot
show a restart. The second part is about two of the boiler's own counts, failed ignitions and flame
losses (OpenTherm IDs 113 and 114). Many gateways never ask for them. The user can tell the gateway
to ask; the plan recommends to explain that, with its one trap, in the user guide, and not to make
the plugin send messages. Nothing here changes what is written to a boiler, nor how control judges.

## Start here

✅ Built, every step but the withdrawn W29.2 (2026-12-28), with W29-Q1 (a). One thing was added to
W29.1: where a restart could not be counted, the count, short of one, is dropped and begins anew.
**The owner's answers (2026-12-28): W29-Q1 (a),**
the user tells the gateway and the guide says how; and W29 goes into 0.3.2, before the common base ("the
base" here) of [`plan-w26-boiler-counters.md`](plan-w26-boiler-counters.md). So one thing changes: **the
rows of W29.4 do not wait for the base's card.** They stand by themselves on the page's tab "Status and
alarms", with the same texts, states and rules, read by a small answer of their own; they move into the
card "The boiler's own data" when W26 builds it. The rest of the plan holds, the count's own guard (B8)
too. Where the recipe has the user check the burner's starts, it is the gateway's own entity, as W26's row is
not there yet.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md), group F, W29, and "Releases after 0.2.5", 0.3: "the OTGW asking
  itself for IDs 113 and 114 last". 0.3 reads and shows only (the owner, 2026-12-15).
- I22.19 (the owner, 2026-12-08): a restart of the interface in the journal, the breaks and the
  starts; nothing is sent because of it. I14.14: IDs 113 and 114 as optional signals.

## Facts

Verified on `qas` 23333c3e by reading; nothing was run. Plugin files are under
`custom_components/vtherm_smart_boiler/`. PIC: `research/diy/otgw-pic/gateway-6.6.asm`. OTF:
`research/diy/otgw-firmware/v1.7.5/`. "Page": read over the network on 2026-12-23, through a tool
that summarises: the gateway's [commands](https://otgw.tclcode.com/firmware.html), esphome.io,
`emsesp/docs`, and files of the named releases of `OTGW-firmware`, `pyotgw` and `EMS-ESP32`.

### What the plugin does with restarts today

1. **The field.** "Boiler interface" asks **Restart indicator** (`restart_entity`, any `sensor`)
   where control is wanted and the connection is not read-only (`config_flow.py:1094-1109`). A
   change to the mode that only monitors keeps a stored one (`apply_interface`), and the control
   unit, blocked, runs on and follows it (`__init__.py:197`; `control_config.py:3014`).
2. **It is an input of control.** A restart it shows, or its own outage, is a trace
   (`control.py:5271`, `:5287-5297`). With a trace, a boiler back at its own value is a lost command,
   written again; without one, a second time within an hour that no send explains is another
   controller, and control steps aside (`core/guards.py:651-653`).
3. **What it reads.** A timestamp is a boot time. A duration, or a number in `ms`, `s`, `min`, `h`,
   `d` or `w`, is an uptime. Any other number is a counter (`transport/entities.py:362-385`): a
   temperature then shows a "restart" at every change. A text shows none, ever. The form looks at
   the domain only (`config_flow.py:518`).
4. **What it keeps.** A change within 10 min of the last *change* is the same restart
   (`core/interface_restart.py`, `shown`): the 10 minutes slide, so a gateway that restarts every
   6 minutes all day is one restart. The moments are kept 8 days, 200 at most, in the last-run
   record with a copy in the main store (`coordinator.py:1150`, `:3478-3482`). The sliding watch is
   not stored; each start of the control unit begins it anew (`control.py:1310`).
5. **What is missing.** No count of restarts anywhere for the user. Restarts while Home Assistant or
   the plugin was not running are not seen (`control.py:5571-5574`). The last-run record knows when
   that was (`down`); a reload within one run of Home Assistant leaves no gap there.

### What the interfaces publish

6. **OTGW firmware 1.7.5 (MQTT)** gives its uptime, version, reboot count and reason, and dropped
   messages (OTF `MQTTstuff.ino:1160-1184`, `:1236-1243`). `reboot_count` has no unit and no device
   class and is `total_increasing` (Page: `mqtt_configuratie.cpp`). It counts the starts of the ESP
   (`OTGW-firmware.ino:182`), each of which resets the PIC too, not a reset of the PIC alone.
7. **`opentherm_gw` (Home Assistant 2026.11.3, pyotgw 2.2.3)** has no uptime, restart counter or
   reset cause as an entity (`research/2026-09-27-q3-7-outage-trace-per-path.md`). **EMS-ESP 3.8.6**
   announces "Uptime", a text, and "Uptime (sec)", a duration, side by side (Page: `mqtt.cpp`).
   **ESPHome** has an uptime sensor only where the user's YAML adds one (Page: "Uptime Sensor").
8. **How many restarts are too many: no source gives a number.** EMS-ESP's guide says a healthy
   board runs "for long periods without spontaneous restarts", and names the power supply and memory
   (Page: "Troubleshooting"). Some restarts are by design: the OTGW firmware can restart nightly
   (`OTGW-firmware.ino:328-339`), and ESPHome restarts after 15 min without Home Assistant.

### The gateway's commands

9. **`AA=113` asks for good.** It adds the ID to "the list of alternative commands to send to the
   boiler" (Page), a read request with the value 0, stored in the gateway's own EEPROM (PIC
   `:4617-4636`). The list has 32 places, holds 116 to 123 as shipped (`:5479`), and takes the same
   ID twice. A full list answers `NS`. `DA=113` takes one entry away; `NF`: none is left.
10. **A boiler that never answers an ID blocks the list, for good.** `AlternativeDone` is cleared as
    an entry goes out (`:2411`) and set only by a response (`:2464`); the next entry is taken only
    once it is set (`:3451`). So a silent 113 is asked over and over, and 114 and 116 to 123, W26's
    counters, are not asked again. The entry is stored: a restart of the gateway gives each earlier
    entry one turn, then it stops at the same place. `DA=113` ends it.
11. **An "unknown" answer blocks nothing.** The list moves on, and at the fourth "unknown" in a row
    the gateway strikes the ID out by itself (`:2437-2447`). A boiler should answer so: OpenTherm v2.2
    (2003) wants a reply to every message (p. 19) and "UNKNOWN-DATAID" for one not supported (p. 23).
    How many boilers stay silent instead, no source read here says.
12. **Neither `AA` nor `PM` displaces the control setpoint.** Stand-alone, the gateway sends a fixed
    round of 16 messages, about one a second, 3 of them free places (`:1818-1841`). With an OpenTherm
    thermostat a place is free only where it asks for an ID the boiler does not know (`:2396-2413`);
    where it asks for none, neither is ever sent. With ten IDs in the list a stand-alone gateway asks
    for each about once a minute (worked out, not measured).
13. **`PM=113` asks once** and stores nothing (`:4984-4995`). Its flag is cleared only by an answer
    to that ID (`:2431-2434`): a silent boiler is asked in every free place, and the list waits,
    until another `PM=` replaces it or the gateway restarts.
14. **The OTGW firmware's queue** carries `CS=` and `CH=` too, and sends each command up to 5 times,
    5 s apart, until an answer with its two letters comes; `NS` and `NF` are none, so those go out
    all 5 times (OTF `OTGW-Core.ino:2922-2923`, `:3056-3135`). It keeps one entry per two-letter
    command (`:2951-2996`) for a command from its web interface (Page: `restAPI.ino`): `AA=114` sent
    at once can replace `AA=113`. Its **boot commands** go out at every start (`:868-910`).
15. **What comes back.** Over MQTT an entity by itself at the first valid answer,
    `BurnerUnsuccessfulStarts` or `FlameSignalTooLow` (`:4396-4419`); an "unknown" one is listed in
    `otgw-firmware/boiler/unsupported_msgids`, e.g. `113R` (`MQTTstuff.ino:1205-1234`). **pyotgw 2.2.3
    does not decode IDs 113, 114 and 36** (Page: `messages.py`, `vars.py`): with `opentherm_gw` no
    entity ever shows the answer, whoever asks. It does know ID 115 (`oem_diag`), and its action
    `send_transparent_command` takes `AA` (Page: `services.py` of Home Assistant 2026.11.3).
16. **What mapping the counts changes.** With either mapped and known, "unstable ignition" is judged
    by them instead of by short burns (`coordinator.py:3028-3032`; `core/alarms.py:433`). A boiler
    that answers 0 without counting would silence that alarm.

**Assumed:** the firmware 5.x of the older PIC treats `AA`, `DA` and `PM` as 6.6 does; older releases
of the OTGW firmware have the topics of facts 6 and 15; the gateway's web page sends its commands
through the web interface of fact 14.

## Decisions

Settled here, by the facts or the rules of 0.3; the owner may overrule each.

- **W29-D1 No new field.** The owner's line (`plan-0.3.md`, group F) names versions, uptime and dropped
  publications beside the restarts; this plan leaves those three out. Versions are on Home Assistant's
  device page. The uptime says only what the restart indicator gives. A dropped publication shows as a
  reading that grows old, and the gateway's own counter of them moves once an hour at most.
- **W29-D2 Information only, no alarm** (fact 8; B5), and no new entity (B4): an automation can use
  the interface's own counter.
- **W29-D3 The plugin never fills the indicator in.** It is an input of control (fact 2): filled in
  by itself, it would change how control judges on installations that have none, and 0.3 does not do
  that. The guide and the field's description name the sensor for each interface; the user picks it.
- **W29-D4 A sensor that cannot show a restart is refused when it is picked** (W29.3). This changes
  only what the form accepts. A stored one stays, works as before and is not judged.

### 🔒 W29-Q1 The counts of failed ignitions and flame losses: who asks the boiler?

The boiler may keep two counts that tell of ignition trouble early. A gateway shows them only if
somebody asks the boiler, and many thermostats and gateways never do. Whoever asks, one trap is the
same: if the boiler does not answer at all, the gateway keeps asking for that one, and no longer for
the burner's starts and hours, which W26 shows (facts 10, 13).

- **(a) The user tells the gateway; the guide says how. Recommended.** `AA=113` and `AA=114`, typed
  once in the gateway's web interface. From then on the gateway asks by itself. For: the plugin sends
  nothing, and nothing new shares the queue that carries heating on, heating off and the setpoint. It
  is the gateway's own, documented way, and serves the ionisation current (ID 36, W25) and the
  diagnostic code (ID 115, W28) too. Against: with a silent boiler the trap is stored and lasts,
  through restarts too, until the user sends `DA=113`. So the recipe has the user check the burner's
  starts before and after, and says how to undo it.
- **(b) The plugin asks, by `PM=`, off by default.** It stores nothing, and the trap ends with the
  gateway's restart. But it would be 0.3's only message sent to a gateway, in the queue control uses;
  it works on the MQTT connection only (fact 15); and it needs a switch, its rules, an addendum to
  this plan with its own critic, tests and a J4 scenario, for the same two numbers.
- **(c) Neither.** Whoever has the entities maps them, as today.

With (b) or (c) the flame's current (ID 36, W25) and the diagnostic code (ID 115, W28) stay without
this help: where nobody asks the boiler for them, they have no value.

**Recommendation: (a)**, because the plugin then sends nothing (the base's B7), and the trap is seen
and undone by the person who typed the command. Where a thermostat leaves no free place, neither (a)
nor (b) works (fact 12). (a) does not break scope §3, principle 11: that forbids the plugin to write
to the boiler's permanent memory, and this is the gateway's own, written by the user's hand and
undone by `DA=`. The question: **(a), (b) or (c)?**

## Steps

| Step | What | Who |
|---|---|---|
| **W29.1** | The count: `core/interface_restart.py`, `control.py`, the last-run record | coder |
| **W29.3** | The form's refusal, and the field's description (en, pl) | coder |
| **W29.4** | The rows on the card, the diagnostics, the AI tool — after W26's base | coder |
| **W29.5** | The simulator's restart counter; the J4 scenario | coder; main session |
| **W29.6** | By W29-Q1: (a) the guide's recipe; (b) an addendum first; (c) nothing | docs writer |
| **W29.7** | The docs, English and Polish; the changelog | docs writer |
| **W29.8** | The boiler's failed ignitions and flame losses on the card; the card moved to the tab Analyses (the owner, 2026-12-28) | coder; main session |

W29.2, a suggestion for the field, is withdrawn (W29-D3). The tests are written beside the code.

### W29.1 The count

- **Its own moments.** Every change that shows a restart goes to the count, also one the journal's
  sliding rule passes over. The first is counted; the next once 10 minutes or more have passed since
  the last one **counted**. **The last restart** is the latest change. The journal, the breaks and the
  starts keep their rule and their moments, and control reads none of the count.
- **Guarded and last (the base's B8).** `_note_outage` sets `_restart_value` only after
  `_interface_restarted` (`control.py:5604-5613`). An error between the two would leave the old value,
  and every later reading would show the same restart again, each a false trace for control. So the
  count is called after `_restart_value` is set, in a `try` of its own: an error is logged once per
  run of failures and leaves `_restart_value`, `_restart_at`, the journal and the breaks as today.
  Where the record is read or written, an error leaves out `interface_watch` alone.
- **Stored** in the last-run record, with the copy in the main store: `interface_watch` = the
  indicator's entity ID, since when it is followed, the counted moments (8 days, 200 at most, the
  newest), the last restart. At most about 144 a day are possible, so 24 h are always whole; with 200
  kept inside the 7 days the count is "200 or more".
- **Begins anew, from now,** at this version's first start and with another indicator; emptied with none.
- **A rename of the entity keeps it:** `_follow_renames` (`__init__.py`) gives `interface_watch` the
  new ID, as `rename_in_control` (`control_config.py:1612`) does for the options.
- **The windows** end now and take in a moment exactly 24 h or 7 days old. **The clock set back:**
  counted moments and a last restart later than now are dropped, and a "since" later than now
  becomes now; the next change is counted by the same rule.

### W29.3 The form's refusal

Judged only for a sensor other than the stored one, and only where it has a value: one missing from
the states, `unavailable` or `unknown` is taken. In this order:

| The sensor | Form |
|---|---|
| device class `timestamp` or `duration` | taken |
| any other device class | refused |
| not a number (EMS-ESP's "Uptime") | refused |
| a unit of time the plugin knows (fact 3) | taken |
| any other unit: "°C", "%", "days", "hours" | refused |
| no unit, `state_class` `measurement` | refused |
| no unit, any other or no `state_class` (the OTGW firmware's `reboot_count`) | taken |

"days" would be read as a counter and show a restart at every step. The error: "This sensor cannot
show a restart. Pick an uptime, a restart counter or the time of the last start." The field's
description names each interface's sensor (12.3, below) and keeps what it says about control.

### W29.4 The rows

The group `gateway`, "The boiler's interface", in the base's form. It is `null` unless the unit that
runs control follows an indicator — also while that unit is blocked or switched off; one that only
hands back does not count.

- `state`: `ok` or `unavailable`, the indicator's health now; `unavailable` also where it is unknown,
  removed or not readable. `readings` and `lists` are empty: the indicator is no signal.
- `facts`: `restarts_24h`, `restarts_7d` (both `null` unless `ok`), `more` (200 or more),
  `last_restart`, `since`. After an error in the count, `state` and `facts` are `null` (B8).
- **Restarts** reads "Last 24 h: 1 · last 7 days: 3", "none" or "200 or more"; in any state
  but `ok`, "Not known now", never "none". **Last restart**: its moment; left out where none is known.
- `notes`: `counted_since`, "Counted since {date}", while followed for under 7 days and always with
  `unavailable`; `ha_off`, "Home Assistant was off for {h} h in this time; restarts then are not
  counted", where the last-run record's downtimes in the 7 days and after `since` pass an hour in all.
- No colour, no warning. The assistants' status tool gives the group; no new tool.

### W29.8 The boiler's failed ignitions and flame losses (added 2026-12-28)

The owner (2026-12-28): the two counts are shown in 0.3.2, on the same card as the restarts, with the
last 24 hours, the last 7 days and the boiler's own count; the card moves from "Status and alarms" to
the new part "Diagnostics" of the tab Analyses. Reading and showing only: no write, no alarm, no entity,
and "unstable ignition" is judged as before.

- **The answer.** The command `gateway` gives a second group beside `gateway`: `ignition`, in the base's
  form; `null` where neither `failed_ignitions` nor `flame_losses` is mapped. It does not ask for
  a control unit nor for a restart indicator. The diagnostics and the assistants' status tool get it
  as `ignition_health`.
- `readings`: one per mapped signal, failed ignitions first: `signal`, `state` (`ok`, `stale` or
  `unavailable`, as the Signals card says of it), `value` (a whole number; `null` where unavailable),
  `unit` null, `reported_at`, `feeds` null.
- `facts`: `failed_ignitions_24h`, `failed_ignitions_7d`, `flame_losses_24h`, `flame_losses_7d`: the rises
  as the alarm counts them (`counter_rises`), over the seven days the history keeps. `null` where the
  signal is not mapped, its state is not `ok`, or no value is known in that time. Never 0 for unknown.
- `notes`, each with its `signal`: `counted_since` (`at`), where the first known value of the 7 days is
  more than an hour after their start; `zero`, where the count reads 0: some boilers answer 0 and
  never count. `state` is `null`; an error leaves `state`, `facts` null and `notes` empty, the
  readings stay, and is logged once per run of failures.
- **The card**, "The boiler and its interface": the restarts' rows as before where a restart indicator
  is set, and a row per mapped count: "Failed ignitions": "Last 24 h: 1 · last 7 days: 3" or "none", below
  it muted "The boiler's own count: 12"; "Not known now" in any state but `ok` and where a rise is
  `null`. Either part stands without the other. With neither, one muted line says what to pick and
  where, as the part "Diagnostics" would else be empty.
- **The alarm put right with it** (the owner, 2026-12-28): "unstable ignition" came back for a moment
  a day after a gateway's reset, as the day then began in the gateway's 0 and the count read back
  looked new. The count that stood before the window is now known in it; after a fall to a lower
  count, the 0 comes back to that one; and a 0 shorter than an hour with nothing known before it, as
  a gateway just added shows, makes the count after it the first one, not a rise.
- **After a start** the facts are `null` until the recorder's history is read.
- **Tests:** only the counts, only the indicator, both, neither; a control unit missing or
  switched off; a counter unavailable, stale, a text, negative, NaN, above its range; reset to 0 and
  read back (no rise), started again (counted whole), Home Assistant off while it rose (counted at the
  next value); known for a day only; an error in it with the restarts beside untouched. At control's
  level: the same commands and the same verdict on unstable ignition as without the card.

## Tests

- **Core** (`tests/core/test_interface_restart.py`): a change every 6 minutes for 3 hours, 31 in all:
  16 counted, the last restart is the 31st, the journal has one entry and the breaks one moment.
  Changes 9 min 59 s apart: one; 10 min: two. None; one now; one exactly 24 h and 7 days old (in), a
  second older (out); 199, 200 and 201 moments. Stored data: `interface_watch` missing, a list, a
  text, a flag; moments with NaN, infinity, text, in the future, out of order, doubled; no "since".
  The clock set back an hour with a restart later than the new now: the fixed outcome.
- **The form** (`tests/integration/test_config_flow.py`): each row of W29.3's table; an empty unit, a
  unit that is a number, NaN as the value; missing, unavailable, unknown. A stored temperature saved
  unchanged: taken; changed to another: refused. An empty field stays empty, with the reboot count
  present in Home Assistant.
- **Control's level** (`tests/integration/test_interface_restart.py`): the commands, their moments and
  the verdict on a fall-back, with a trace and without one, are those of the version before. The
  indicator jumps, goes back, turns NaN, unavailable or text, or is swapped: nothing is written
  because of it and control goes on. **The count raises** at each change: one log line, `_restart_value`
  updated, a later reading of the same value shows no restart, the same commands and the same verdict
  on a fall-back, the journal and the breaks as without the error; the record is still saved.
- **The count there:** after a reload, a restart, a rename (kept), a damaged record (the other copy),
  another indicator (anew), a change to the mode that only monitors (goes on). An indicator
  unavailable, removed or a text: not known, never 0. Home Assistant off for 59 and 61 minutes.
- **The page:** each row and muted line in English and Polish, "Not known now" among them.

## J4

- **W29.5** adds to the simulator a sensor "gateway restarts", a counter with no unit, kept through
  Home Assistant's restart: unavailable while the gateway is away (10 s, `simulation.py:63`), one
  higher **when it is back**, not at the reset. Today nothing there shows a restart.
- **A new scenario, C8** (the gateway instance): it takes off an indicator a broken run left, maps the
  sensor, and control heats; one `reset_gateway`; once the gateway is back, the last 24 h count 1, the
  journal has the entry with its seconds, the command is sent again as in C5, no alarm, no hand-back.
  At its end, also where a check failed, it takes the indicator off, so C5 keeps its run without one.
  Mapping begins the count and the journal's watch anew (fact 4): an earlier reset is not waited out.
- **To repeat:** C5, Z7 and W26's Z9 (all use `reset_gateway`, which changes). **Not in J4:** the
  form's refusals (tested in-process) and the rows as drawn (W26's own check of the card).

## Docs to change (English and Polish)

- **User guide 12.3** (one line each in 5.3, 5.7, 5.8): which sensor to pick — OTGW firmware: its
  reboot count; EMS-ESP: "Uptime (sec)", not "Uptime"; ESPHome: an uptime sensor added in its YAML;
  Home Assistant's OpenTherm Gateway integration: none. What the form refuses; that a wrong sensor
  stored earlier shows restarts all the time and should be changed.
- **The card's section:** what the count leaves out; what a healthy interface does; what to look at
  (the restart's reason, the power supply, the Wi-Fi); that a nightly restart set in the gateway counts.
- **With (a), a new section, "Boiler data the gateway does not ask for":**
  1. What it is for: failed ignitions (113), flame losses (114), the flame's current (36) and the
     diagnostic code (115). With the OTGW firmware over MQTT, all four. With Home Assistant's OpenTherm
     Gateway integration, 115 only, sent by its action `opentherm_gw.send_transparent_command`; it
     shows none of the others. Where the entity already has a value, send nothing.
  2. Before anything, note the burner's starts and hours and see that the starts rise after a burn.
  3. **One ID at a time.** In the gateway's web interface send `AA=113` and **wait for its answer**
     (`AA: 113`). `NS` means the list is full and nothing was added: take away an entry you do not need
     with `DA=`, then try again.
  4. Check over the next burns that the starts and the hours still rise, then do the next ID. **If they
     stop, or no value comes within some minutes, send `DA=113`** and wait for its answer. The boiler
     does not answer, or does not know the ID (`113R` among the gateway's unsupported IDs), or the
     thermostat leaves no free place. `NF` then only says that the entry was already gone.
  5. Send each once, never from an automation or as a boot command: each time adds an entry to the
     gateway's permanent memory. To clear a doubled one, send `DA=113` until the answer is `NF`, wait
     half a minute, as the gateway repeats that last one, then send `AA=113` once.
  6. **Map failed ignitions or flame losses only once you have seen the count above 0.** Some boilers
     may answer 0 and never count. Mapped, a count replaces the warning made from short burns, so one
     that never moves silences it.
- **With (a), the links to that section** from the fields of 113 and 114 (12.6) and from W28's two
  fields, the flame's current and the diagnostic code: W28 is built first and ships without them.
- Under `docs/<language>/`: `technical/technical.md` (`interface_watch`), `specification/scope.md`
  (beside the row on the interface's restarts), `testing/test-environment.md` (the simulator, C8).
  `CHANGELOG.md` (`[Unreleased]`); the board.

## Out of scope

- Resets of the PIC alone; time lost while the entry is disabled and Home Assistant runs on (fact 5).
- Decoding IDs 113, 114 and 36 in pyotgw: a wish for its author, if the owner wants it published.
