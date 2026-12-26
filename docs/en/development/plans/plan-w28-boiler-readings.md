# Plan W28 — The flame's current, the highest heating water, the maker's codes (W25, W27, W28)

Status: where this item stands is on [the board](../plan.md).

Plainly: three small readings that a boiler may give. How strong its flame signal is (W25), the
highest heating water reported for it (W27), and the maker's code of a fault, kept after the fault
has gone so that it can be read to a service engineer (W28). The plugin reads and shows them.
Nothing written to a boiler changes, nor when heating goes on or off, nor the water's temperature.

**Start here:** nothing is built. The owner's question (🔒 W28-Q1) comes first; then W28.1. The common
base — signals that are only shown, the panel and the card "The boiler's own data" — is settled in
[`plan-w26-boiler-counters.md`](plan-w26-boiler-counters.md), "The base, settled", and goes in first.

## The owner's decisions (2026-12-15)

- All three are in 0.3, which only reads and shows.
- W25: "a trend of the flame's quality beside the failed ignitions and flame losses"
  ([`plan-0.3.md`](plan-0.3.md), group F). W28-Q1 asks how much of a trend.
- W27: ID 57 is a suggestion for the parameter the user enters, and a finding where the two differ.
  **No new cap; nothing changes the water.**
- W28: the fault code is read only while the fault bit is on; a code's meaning comes only from the
  maker's published table.

## Facts

Read on `qas` 23333c3e. Plugin files are under `custom_components/vtherm_smart_boiler/`; bare line
numbers are those of the gateway's PIC source, `research/diy/otgw-pic/gateway-6.6.asm`.

| Reading | OTGW firmware 1.7.5 (topic) | `opentherm_gw` (key) | ESPHome `opentherm` | EMS-ESP 3.8.6 (field) |
|---|---|---|---|---|
| Flame's current, ID 36 | `ElectricalCurrentBurnerFlame`, µA, no device class | none | `flame_current`, µA | `flamecurr`, µA, no device class |
| Highest heating setpoint, ID 57 | `MaxTSet`, °C | `max_ch_setpoint`, °C | the sensor `max_t_set` | `heatingtemp`, 0–90 °C, a writable number |
| Its upper bound, ID 49 | `MaxTSetUBMaxTSetLB_value_hb` | `slave_ch_max_setp` | `max_t_set_ub` | none |
| Fault code, ID 5 low byte | `OEMFaultCode` | `slave_oem_fault` | `oem_fault_code` | none |
| Diagnostic code, ID 115 | `OEMDiagnosticCode` | `oem_diag` | `oem_diagnostic_code` | none taken (fact 5) |

Verified in `research/diy/`: `otgw-firmware/v1.7.5/OTGW-Core.h` and `.ino:1995-2331`,
`esphome-opentherm/schema.py:214-224, 316-373`, `ems-esp/src/boiler.cpp:208-213, 284-318`; and in Home
Assistant 2026.11's `opentherm_gw/sensor.py` with pyotgw 2.2.3's `vars.py` (network).

1. **The gateway asks for few of them.** Stand-alone, the OTGW asks for ID 57, not for 36 or 115
   (`:1820-1838`); those come only where a thermostat asks or the user adds the ID with the gateway's
   `AA=` command. Through `opentherm_gw` ID 36 has no source: pyotgw has no message 36. **ID 5 is
   asked for once, as the fault bit or the diagnostic bit comes on while both were off**
   (`:2745-2759`). So a fault that begins while the diagnostic bit is on brings no read; with a
   thermostat wired the read waits for a free place; and the last fault's code stays on the entity.
2. **ID 57 is not always the boiler's own.** It is readable and writable (specification v2.2 §5.3,
   0–127 °C). On an OTGW, `SH=` turns the read into a write of the user's own maximum (`:3150-3163`);
   where the boiler does not know the ID, the gateway answers with that maximum, else ID 49's upper
   bound, else **90** (`:3164-3178`, `:265`, `:1277`), and the firmware publishes it. EMS-ESP's
   `heatingtemp` is the setting on the boiler's panel, above which the boiler takes no setpoint.
   ESPHome's *number* of the same name publishes only its own stored value (`opentherm_number.cpp`).
3. **The specification on codes** (v2.2 §5.3.1): the fault code's "meaning is unknown to the master
   but can be used for display purposes"; it says nothing of 0 or 255. **ID 36 is not in v2.2**: its
   meaning rests on the interfaces' sources.
4. **The number may not be the display's code:** for a Remeha Avanta users report 133 over OpenTherm
   with the gas cut off, and E4 in the manual and on the display (openHAB community, thread 39160,
   posts 146 and 147, 2020).
5. **EMS's service number is a status, not a fault:** the GB162's table 24 numbers faults (6A / 227)
   and ordinary phases (5H / 268) alike, so it changes on a healthy boiler.
6. **What the fault bit means is the maker's choice:** only a lockout, or a warning too
   (`research/2026-09-27-q3-9-boiler-fault-per-path.md`).
7. **The current in the makers' manuals.** The least: 3 µA (Remeha Tzerra Ace 2021, §7.5.1; Calenta 25L
   2010, §7.3.2), 4 µA (Rinnai E60SRN, p. 60), 5 µA (Worcester GB162 2015, §10.2.11), all but Rinnai's
   read after 1 minute of burning. The usual one differs by burner several times over and moves with
   the power (US patent 6783355 B2, 2004). Some boilers hold the flame **by** it: Viessmann's Vitodens
   200-W B2HE "regularly carries out an automatic self-calibration; also after a power outage", for
   about 20 s "shortly after the burner starts" — not after each start. There a steady value says
   little. **No source found gives a fall that means a fault.**
8. The cap on the water comes from `ParameterKey.MAX_CH_SETPOINT`, only where the user entered one
   (`core/limits.py:121`, `config.py:1342`); it also separates hot-water burns from heating
   (`core/cycles.py:145-147`). Set too low, it makes rooms cold. Its range is 20–95 °C, its tolerance
   3 K (`core/parameters.py:67`). A field filled in by the form is saved with the form, so a filled-in
   maximum would become a cap when the user saves something else.
9. **`fault_indication` is more than information on an OTGW.** `low_pressure_fault` and
   `boiler_lockout` reported by the gateway count only while it reads "on" (`core/alarms.py:1161`,
   `coordinator.py:3064`): whoever unmaps it loses the stop on both. Its field says today "It informs;
   it stops nothing". The repair issue `boiler_fault` comes from those two, after 5 minutes.
10. The history keeps changes only, not reports (`core/series.py`). It holds 8 days, the journal 14.

**Assumed:** that a 0 with the flame off is what boilers send for ID 36; that `heatingtemp` means the
same on every EMS boiler; that some boilers send 255 for "no code".

## What is built

### The signals (W28.1)

All four are optional, asked in the base's panel, `shown_only` and `diagnostic`.

| Signal | Kind | Plausible | Band kept | Asked |
|---|---|---|---|---|
| `flame_current` | new: a small current, in µA | 0–200 | 1 µA | not for an electric heat source |
| `max_ch_setpoint_reported` | temperature | 20–127 °C | 0.1 K | always |
| `fault_code` | new: `code`, a whole number | 0–255 | every change | once the fault indication is mapped |
| `diagnostic_code` | `code` | 0–65535 | every change | always |

- **The current's samples.** 1 µA is the resolution the GB162's manual asks of the meter. The current
  spans some tens of µA, so it should change less often than the modulation at 1 point (17,803
  samples in a measured history). That is an argument, not a measurement: if the first real
  `history_samples` is above the base's 20,000, the band becomes 2 µA.
- **Entities:** `sensor`, by domain alone, as a device class would hide the current of the OTGW and
  EMS-ESP. For the maximum also `number`, **only on an EMS-ESP connection** (fact 2). None is written.
- **Units:** µA, uA, mA, A, with both spellings of the micro sign; none counts as µA. The form refuses
  any other (`flame_current_not_a_current`); read later, it is unknown.
- A code of 12.5 or past its range is unknown. 20 °C as the least maximum drops the gateway's 0.
- Device files: `otgw.yaml` gets the four topics and the keys `max_ch_setpoint`, `slave_oem_fault`,
  `oem_diag`; `ems_esp.yaml` gets `flamecurr`, `heatingtemp`; the twin lists in `control_config.py` follow.
- **The fault indication's field** now says: "The boiler's general fault signal. By itself it stops
  nothing. On an OpenTherm Gateway keep it picked: without it the low-pressure fault and the lockout
  do not stop heating."

### W25 The flame's current (W28.2)

Written for W28-Q1 (b): pure, `core/flame_current.py`, over the last 7 days of history.

- **What counts as steady flame:** burns whose start was seen, hot-water burns included. The history
  keeps changes only (fact 10), so a report is told by the change it made. A value that came 60 s or
  more into the burn counts for the time it stood; one that came sooner and still stands counts from
  5 minutes into the burn; one from before the burn, and 0, never. The last change before the flame
  goes off is left out, unless it had stood for 5 minutes: the current can fall before the flame reads
  off. 60 s is the makers' 1 minute; 5 minutes is the plugin's choice for slow polls, provisional.
- **Rows** (group `flame`, drawn where the current is mapped): **Now** — "24 µA", "no flame", or
  "settling" in the first minute. **Usual in steady flame, 7 days** — the median by time. **Failed
  starts, 7 days** and **Flame losses, 7 days** — by `counter_rises`, where those counters are mapped.
- A 0 after 60 s of flame reads **"Not known now: the boiler gives no value"**, never "0 µA"; so does
  the usual row where the 7 days hold only 0 in steady flame. With no steady value: "Not known now".
- Under the group: "Your boiler's manual gives its least current, often 3 to 5 µA, and at what power.
  Some boilers steer the flame by it, so a steady value does not prove a clean electrode."
- **No alarm, no colour, no comparison** (fact 7), and nothing new in the daily summaries.

### W27 The highest heating water (W28.3)

Pure, `core/reported_maximum.py`.

- **Steady or nothing.** The value is offered and compared only once 24 h of known history lie within
  0.5 K (the plugin's choice, provisional). A value that moves is somebody's request, not a limit,
  and a low one typed in becomes a real cap and a cold house.

  | The reported value | What the form and the card's row (group `max_setpoint`) say |
  |---|---|
  | steady | "Reported over the interface: 75 °C (the boiler's limit, or the gateway's own)" |
  | moved by more in 24 h | "The value reported changes; it is not a limit to enter." |
  | known for less than 24 h | "Not reported long enough to judge yet." |
  | not mapped, or not known now | the form: nothing; the card: no group, or "Not known now" |

- **In the form** the words end the parameter's description in Heating; the field is never filled in
  (fact 8). A steady value outside the parameter's 20–95 °C is not offered: the form says nothing.
- **On the card** the row adds "set here: 80 °C" or "nothing set here". The remark comes only with a
  steady value and a setting **more than 3 K above it**: "Set here 80 °C, reported 75 °C. Water asked
  above 75 °C may not come; check the boiler's own setting." No repair issue, no alarm.
- The signal's description: "ID 57. Where a thermostat or your gateway writes that value, pick the
  upper bound (ID 49) instead. On EMS-ESP: heating temperature. On ESPHome: the sensor, not the number."

### W28 The codes (W28.4)

Pure, `core/boiler_faults.py`: the log of the boiler's faults. `journal.py` keeps it and follows the
monitor with a listener of its own, beside the journal's look.

- **A fault** begins as the fault indication turns to a known "on" and ends once it has read "off" for
  5 minutes (`ALARM_HOLD_S`), dated at the first "off". An unknown bit neither begins nor ends one.
- **A start or an end nobody saw.** The open fault is stored; "on" before and after a break is one
  fault. Where the bit was not known right before the change, the fault is marked and has no exact
  length: "ended while Home Assistant or the interface was off", or "already on when first seen at
  14:02" — so at the first start too.
- **Whose code it is.** Codes are taken only while the bit is on, up to 5 different ones in order. A
  code is **this fault's** where the entity changed to it during the fault or within 60 s before its
  start (the two are polled apart). A change is one the plugin saw: from another known code, or from
  `unknown` that had lasted 60 s (a message the broker had kept arrives sooner and proves nothing).
  Any other code is shown with **"may be from an earlier fault"**, and gives way to this fault's own.
- **The common case of that caution is the same fault coming back:** its code does not change, so
  nothing shows that it was read again. The guide says so.
- 0 and 255 are shown as they are. With the bit off no code is given as current, in no answer. The
  last diagnostic code known during the fault is kept with it; now, it is a plain row.
- **Kept:** the last 20 faults, with no age limit, in the journal's store under the key `faults`, a
  list of the answer's fault objects (below): an engineer often comes later than the journal's 14 days.
- **The fault line on the card** follows the fault indication alone, by its age limit as the stop does:
  a fresh "on" — "The boiler reports a fault since 14:02, code 133"; a fresh "off" — "None now";
  unknown, old or unavailable — "Not known now"; not mapped — no line, as in a group with the
  diagnostic code alone.

| Place | What it says |
|---|---|
| The card, group `codes`, drawn where a code or the fault indication is mapped | the fault line; the last 5 faults with start, length and codes; **Diagnostic code** |
| The journal, control on or off, each in its place by time | `boiler_fault`, "The boiler reports a fault", written once a code is there or 60 s have passed; `boiler_fault_end`, "The boiler's fault ended", with its length and all its codes |
| The repair issue `boiler_fault` | where a fault code is mapped: "The boiler's code: 133" only if it is this fault's, else "The boiler's code: see the Smart Boiler page"; with none mapped, as today |

The issue keeps its ID and its text `issues.boiler_fault`; the two others are `boiler_fault_code` (with
`{code}`) and `boiler_fault_see_page`. A journal `Entry` gets `codes` and `codes_own`; its `cause` is
`not_seen` for a start or an end nobody saw, its `duration` the length.

- **No new notice in 0.3** for a fault bit alone: it could be a false alarm on a boiler that heats well
  (fact 6). One can come later, once the log shows what the bit means on real boilers.
- **Left out of 0.3:** makers' tables, as none was found published for the numbers sent over OpenTherm
  (fact 4); EMS-ESP's service number (fact 5) and texts, so EMS-ESP has no codes here.

### The answer, key by key (W28.5)

The three groups of `vtherm_smart_boiler/boiler_data`, in the base's shape. `…` stands for the other
keys of a reading (`unit`, `reported_at`, `feeds`).

```json
{"flame": {
  "state": null,
  "readings": [{"signal": "flame_current", "state": "ok", "value": 24.0, …},
               {"signal": "failed_ignitions", "state": "ok", "value": 12, …},
               {"signal": "flame_losses", "state": "ok", "value": 3, …}],
  "facts": {"usual": 26.0, "only_zero": false, "failed_starts": 2, "flame_losses": 0,
            "since": 1765876000.0, "until": 1766480400.0},
  "lists": {}, "notes": [{"code": "compare_with_manual", "signal": null, "values": {}}]},
 "max_setpoint": {
  "state": "steady",
  "readings": [{"signal": "max_ch_setpoint_reported", "state": "ok", "value": 75.0, …}],
  "facts": {"set_here": 80.0},
  "lists": {}, "notes": [{"code": "set_above_reported", "signal": "max_ch_setpoint_reported",
                          "values": {"set": 80.0, "reported": 75.0}}]},
 "codes": {
  "state": "fault",
  "readings": [{"signal": "fault_indication", "state": "ok", "value": true, …},
               {"signal": "fault_code", "state": "ok", "value": 133, …},
               {"signal": "diagnostic_code", "state": "ok", "value": 4711, …}],
  "facts": {"since": 1766476920.0, "code": 133, "code_own": true},
  "lists": {"faults": [
    {"start": 1766476920.0, "start_seen": true, "end": null, "end_seen": false, "length_s": null,
     "codes": [133], "codes_own": true, "diagnostic_code": 4711}]},
  "notes": [{"code": "tell_both", "signal": null, "values": {}}]}}
```

- **`flame.state`:** `no_flame`; `settling`; `no_value` (0 after 60 s of flame); else `null`, and the row
  shows the reading, a 0 as "Not known now". `usual` is `null` with no steady value; `only_zero` tells
  why. `failed_starts` and `flame_losses` are the 7 days' rises, drawn where their reading is there.
- **`max_setpoint.state`:** `steady`, `moving`, `too_short`, `null` where not known now. The value is
  drawn only with `steady`; else its words stand alone. `set_here` is `null` where none is entered.
- **`codes.state`:** `fault`, `no_fault`, `null` for "Not known now"; no `fault_indication` in `readings`,
  no fault line. The reading `fault_code` has the value `null` unless the state is `fault`; it has no row.
  `facts` are `null` one by one without a fault now.
- **A fault:** `length_s` is `null` while it is open and where its start or end was not seen. An "off"
  not yet 5 minutes old is given as its `end`, and taken back if the bit returns. All codes of one
  fault share `codes_own`: `false` is the caution. All 20 are in the answer; the card draws 5.
- **The notes' sentences:** `compare_with_manual`: W25's under the group; `set_above_reported`: W27's
  remark; `tell_both`: "The number comes over the boiler's interface and may differ from the code on its
  display. Tell the engineer both. It may come late, or not at all."
- Temperatures are in °C; the page and the assistants convert them. The burner tool gives `flame` and
  `max_setpoint`, the alarms' tool `codes`.

**An error stays where it is** (the base's B8). The flame's figures run in a guarded job of their own,
off the event loop, after the analysis and on its copy of the history; the maximum's in a `try` in
`boiler_data.py` and one in the form; the fault log in its listener's. None is in `_compute` or
`analyse`. Where one raises: `state` and `facts` are `null`, `lists` and `notes` empty, the `readings`
stay, one log line. The issue only reads the code the log last left; after an error in the log it stands
with today's text.

## Decision for the owner

### 🔒 W28-Q1 How much of the flame current's history to show

Your line of 2026-12-15 asks for "a trend of the flame's quality". Dirt builds up over months, but no
published source says what fall matters, and on boilers that steer the flame by this current a steady
value says little.

- **(a)** One small figure a day, kept for a year, and this week shown beside a month ago.
- **(b)** The value now and the usual one of the last 7 days. This is less than your line asks: 7 days
  only, no trend over months.
- **(c)** The value now only.

**Recommended: (b).** The user gets a number to hold against the boiler's manual. A comparison over
months would invite a conclusion nobody can support. With (a) this plan gets an addendum.

## The steps

- **W28.1** The four signals, the units, the form, the device files, the simulator.
- **W28.2** W25. **W28.3** W27. **W28.4** W28: the module, the store, the journal's kinds, the issue.
- **W28.5** The answer in `boiler_data.py`, the assistants' tools, the page, °F, the translations.
- **W28.6** J4's runner and the documents. Then one pull request, after W26's.

The test writer works beside the coder from this plan. `core/controller.py`, `core/limits.py`,
`core/cycles.py` and `control.py` stay as they are; the critic checks that by the diff.

**The simulator.** `boiler_sim` gets a flame-current sensor (moving with the modulation, 0 without a
flame), and `set_fault` an optional `code` and a third fault, `general_fault`: the fault indication
alone, the burner not stopped. That is small: `set_fault` takes only the two faults that stop it today
(`simulation.py:77, 322, 744`), and `plant.fault` keeps to those two. The `opentherm_gw` stand-in gets
its three keys, the fault code read once per new fault and kept after it clears.

## The tests

- **Units and signals:** 24 µA in both spellings, "uA", 0.024 mA, 0.000024 A and no unit read 24; "V",
  "%", a unit that is no text: unknown. The current at −0.1, 0, 200, 200.1 and 0.3 A; codes −1, 0,
  12.5, "12.0", 255, 256, "E4", and for ID 115 65535 and 65536; the maximum at 0, 19.9, 20, 127, 127.1
  and in °F. Each with NaN, infinity, text, `unavailable`, `unknown`. Noise past the history's limit.
- **The form:** the simple level shows no new field and a save changes nothing; the interface's
  entities suggested, on `opentherm_gw` no current; a `number` as the maximum taken on EMS-ESP, refused
  on the others; one entity for two signals; a power sensor as the current. **With 75 °C reported, the
  form saved untouched leaves `max_ch_setpoint` absent.** Each row of W27's words, in °C and °F; a
  steady 19 and 96 °C not offered, 20 and 95 offered.
- **W25, each with its figures:** the current falls to 0, or to 3, before the flame reads off (the
  median is the steady value's); a poll every 90 s and every 5 minutes (the settling minute's value is
  not counted); 24 in every burn and 0 between them (24); the same 24 with the flame on and off (no
  usual value, as it does not follow the flame); always 0 (`no_value` and `only_zero`);
  a value at 59, 60 and 61 s, one standing 299 and 300 s; a start not seen; the flame unknown; the
  current missing or stale; no burn in 7 days. No fall, whatever its size, raises an alarm.
- **W27:** moving by 0.5 and 0.6 K; 23 h and 24 h known; a gap; the gateway's 0 and stand-in 90. Set 80
  against a steady 75 (the remark), 77 (3 K: none) and 76.9; set lower; none set; against a value that
  moves (none). **At control's level: for reported 0, 30, 75, 90, NaN and unavailable, every write is
  byte for byte that of the same run without the signal**, on the water path and the relay, and
  hot-water burns are told as before. No service is ever called on the picked `number`.
- **W28, the codes:** a code changing 61 s, 60 s and 1 s before the start, and during the fault; the
  same fault twice, its code unchanged (the caution); `unknown` for 59 s and 60 s, then a code; a code
  kept by the broker after a restart (the caution); the fault's own code replacing it; the bit off with
  a code of 133 (no fault, no current code); six codes.
- **W28, the gateway:** a fault beginning while the diagnostic bit is on, so nothing is read: the old
  code with the caution, or no code. A thermostat wired, the code coming 10 minutes in: the journal's
  start without it; the card, the issue and the journal's end with it.
- **W28, Home Assistant off:** a fault that ended meanwhile: one entry, marked, no length, no current
  fault. One already on at the first start: "already on when first seen", its code with the caution.
  On before and after a restart: one fault.
- **W28, the log:** off for 299 s and 300 s; a bit flickering each 10 s for an hour (one fault, two
  journal entries); the bit unknown or stale; the clock set back; 21 faults; only the code mapped (no
  log); a damaged store (the bad record dropped, the rest and the journal kept). The issue with this
  fault's code, one under caution, none, and none mapped.
- **W28, the fault line:** a fresh "off" (`no_fault`), and unknown, past its age limit and unavailable
  (`null`, "Not known now", an open fault kept); the indication not mapped, the diagnostic code alone:
  no line.
- **W28, at control's level:** the fault bit and any code alone never stop heating, write nothing and
  open no issue, however long. The stop on the two mapped faults is as before, on an OTGW only with
  the indication mapped.
- **An error, at control's level:** the fault log, the flame's figures and the maximum's each made to
  raise for more than 5 minutes: the same commands go out as without it, no `monitor_failed`, the
  outdoor sensor judged as before, the stop on the two mapped faults still works, and its issue has
  today's text; the group's `state` and `facts` `null`, its `readings` there, one log line.
- **The answer:** the same keys in the command, the diagnostics and the assistants' tools. **The page**,
  EN and PL, 1280 and 390 px: each state, a code it does not know; no "—", raw key or `NaN`. **The
  simulator:** `general_fault` alone leaves the burner on; with a lockout beside it the burner stops.

## J4

- **F1 and F2** (`devenv/j4/run.py:948-993`): each also sets a code of its own and checks that the
  repair issue names it and that the card's data keep it after the fault.
- **F3** (new, the same instance): `general_fault` alone for 6 minutes with heating on — no "off"
  written, no issue, the state unchanged, the fault in the log; then the same fault and code again — a
  second entry, with the caution. **Before each fault it waits the runner's `TRACE` (310 s) with none
  on**, as F1 and F2 do already (`run.py:956`): a fault ends only after 300 s of "off", so the faults of
  F1, F2 and F3 stay separate ones. Also the flame's current with the burner on
  and off, and the reported maximum beside the entered one.
- `setup_instance.py` maps the four signals; the runner's `reset` (`run.py:311`) also clears
  `general_fault` and the code. The timing of a real gateway's ID 5 is covered by the unit tests only.

## The documents (English and Polish alike)

- User guide: 4.12 (the card), 6.4 (the fault log, the caution and its common case, a code that comes
  late or not at all, what to tell the engineer; **keep the fault indication picked on an OTGW**, said
  again in 12.6), 7.1 (the repair issue), 12's new panel, 12.4 (the maximum's words), 5.8 (EMS-ESP: no
  fault code, and why). The guide and the fields only say that a gateway may not ask for IDs 36 and
  115, and that ID 36 comes over the firmware's MQTT alone; what the user can do is W29's to add.
- Scope §6 (signals) and §7 (fixed values); device connections; the technical description;
  `literature.md` (the manuals and the patent); the test environment; `[Unreleased]`; the board's rows.

## Out of scope

Any use of ID 57 or the flame's current in control; writing ID 57 (`SH=`); an alarm on the current; ID
5's other flags; resetting a lockout over OpenTherm (ID 4); ID 49 as a signal of its own; the plugin
asking the gateway for IDs (W29's plan).
