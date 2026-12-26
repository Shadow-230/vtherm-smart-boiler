# Plan W26 — The boiler's own counters, and the base of 0.3's readings

Status: where this item stands is on [the board](../plan.md).

Plainly: many boilers count their own burner starts and hours. The plugin counts starts too, from
the flame. This plan reads the boiler's counts where an entity gives them, shows them, and says
whether the two counts agree over the last 7 days. Where they do not, it says which is higher and
what can cause it. It corrects nothing: no figure, no alarm and no command changes.
The plan also builds what the other readings of 0.3 stand on: a settings panel and a card on the
page, both named **The boiler's own data**, and a rule that keeps these readings out of control.

## Start here

Not started. The plan waits for the owner's approval (🔒) and the answer to W26-Q1. After that:
W26.1 first; then W26.2, W26.3 and W26.4 side by side; then W26.5 to W26.9.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md), group F, W26 (the owner, 2026-12-15), and "Releases after 0.2.5": 0.3
  "reads and shows only"; its aim is "every signal the boiler gives shown and judged, the plugin's
  start count agreeing with the boiler's own".
- The release's common base (B1 to B8), settled here. The plans of W24, W25, W27, W28 and W29 use it.

## Facts

Verified on `qas` 23333c3e. Plugin files are under `custom_components/vtherm_smart_boiler/`.

1. **The IDs**, OpenTherm Protocol Specification v2.2 (2003), p. 27, all u16 (0 to 65535), "reset by
   writing zero is optional for slave": 116 "Number of starts burner", 119 "Number of starts burner in
   DHW mode", 120 "Number of hours that burner is in operation (i.e. flame on)", 123 the same "during
   DHW mode". The pumps' starts are 117 and 118, their hours 121 and 122.
2. **Does 116 hold the hot-water starts?** By these words yes, but it is not said outright. The
   gateway's PIC firmware calls it "Central heating burner starts"
   (`research/diy/otgw-pic/gateway-6.6.asm:130-138`), pyotgw and Home Assistant the total. So the
   plugin assumes neither: the comparison tells (R5). Nor is it said whether an attempt without a
   flame counts in 116; ID 113 counts those apart.
3. **Who gives the counts:**

   | Interface | Burner starts, hours; hot water's | Unit of the hours |
   |---|---|---|
   | OTGW firmware 1.7.5, MQTT (`OTGW-Core.h:477-484`) | `BurnerStarts`, `BurnerOperationHours`; `DHWBurnerStarts`, `DHWBurnerOperationHours` | none in its discovery; "hrs" in its own table |
   | `opentherm_gw`, Home Assistant 2026.9.3 and 2026.11.0 (pyotgw 2.2.3 `vars.py`) | `burner_starts`, `burner_hours`; `dhw_burner_starts`, `dhw_burner_hours` | `h` |
   | EMS-ESP 3.8.6 (`boiler.cpp:310-311`) | `burnstarts` (24 bits), `burnworkmin`; **none for hot water** | `min` |
   | ESPHome `opentherm` (`schema.py:224-293`) | `burner_starts`, `burner_operation_hours`; `dhw_burner_starts`, `dhw_burner_operation_hours` | none |

4. EMS-ESP's `starts` and `workm`, under `dhw`, are the hot water's own starts and active time
   (`boiler.h:92-94`), not the burner's. They must not be picked for 119 and 123.
5. **A 0 can mean three things:** a true 0, "not asked yet", or "the boiler never answers". pyotgw
   takes the counts from the gateway's summary at connect, 0 included (`pyotgw.py:820-824`); the OTGW
   firmware sends nothing until a valid answer (`OTGW-Core.ino:1184`). Every reset of the gateway
   clears its kept values to 0 until the boiler is asked again. For IDs 113 and 114 a 0 is a reading,
   as "unknown" would leave a true 0 unavailable for good (`core/signals.py:157-163`).
6. The OTGW asks for 116 to 123 by itself (`gateway-6.6.asm:5479`); stand-alone, for each about every
   43 s. What reaches Home Assistant can be slower: a flame polled once a minute can miss a burn of
   30 s whole.
7. **The plugin's own count.** A start counts only where the flame was known to be off right before it
   (`core/cycles.py`, `find_burns`, `Burn.start_seen`). The week's burns, each with its kind, are in
   `Analysis.week.burns` (`core/analysis.py`), worked out every 5 minutes off the event loop. A burn
   that serves both heating and hot water gets the kind of its longer part (`classify_burn`).
8. `counter_rises` (`core/alarms.py:498`) adds a counter's steps up. A fall counts nothing; the way
   back up to the old count counts only what lies above it (the gateway's 0 after a reset).
9. `_suggested` (`config_flow.py:4624`) offers a panel's entities only while **none** of that panel's
   own is mapped, and only where the device file names them: today `otgw.yaml` alone. EMS-ESP's file
   names fields for the report times, no suggestions.
10. A stored signal this version does not know is left out with a log line (`config.py:728`).
11. The history's copy holds 400,000 samples in all, usually about 90,000 (`coordinator.py:485-493`).
    Past the limit it is not written, and the next start reads the recorder instead.
12. **Control reads every mapped signal**, whatever it is: as a trace of an outage (`control.py:5569`
    `_track_outages`, `:5264` `_trace_entities`), as the boiler's side (`control.py:2443`;
    `config_flow.py:3945`), and in the blockers on one entity in two roles (`control_config.py:3114`,
    fed by `config.py:744-758`; `mixing_blockers`, `:3052`; `read_backs_in_another_role`, `:3188`;
    `relay_in_another_role`, `:2937`).

**Assumed:** a u16 counter goes from 65535 to 0; the recorder holds an entity's earlier states (where
the user leaves it out, the comparison starts at the save); the flame's report is never a whole burn
later than the counter's step (R4 rests on it).

## The base, settled

**B1 The signals.** Each new reading is a signal the user maps to an entity. It is optional, has no
default, and a missing one never blocks control. It is `diagnostic=True` where nothing judges its
age. New ones go to the end of `SIGNAL_PRECEDENCE`, so an entity picked twice stays with its older
role. No new minor version: `MINOR_VERSION` stays 35, as an unknown stored key does no harm
(fact 10). The first start after mapping reads the recorder once in full.

**B1a Signals that are only shown: `shown_only`.** A new field of `SignalSpec`, false for every
signal of today, true for each new one of 0.3. `EntryConfig.role_signals` gives the mapped signals
without them, and control reads that in place of `signals`. The field does five things:

- (a) **No trace of an outage.** The entity is not in `_track_outages`, so not in `_trace_entities`.
  Else one count gone unknown on the interface's own device would look like an outage of the target,
  and control would judge another controller's hand otherwise.
- (b) **Not the boiler's side** (`control.py:2443`, `boiler_side_entities`): a smart plug's device is
  not the boiler's thermostat.
- (c) **A missing or an old value is normal.** It is not counted in the sensor "Signal problems"
  (`sensor.py:319`), in the page's check "signals" (`websocket_api.py:1115-1122`) nor in the "Now:"
  line's number and total (`settings_state.py:80-88`). One function in `core/signal_check.py` gives
  the health that counts. Every signal's health stays in the attributes.
- (d) **A clash never blocks control.** Where one entity is stored for an older signal and a shown
  one, the shown one is dropped (B1) and `entity_for_two_signals` is not raised for it. The card's row
  says so: "Not read: its entity already feeds {older signal}."; the diagnostics and the assistants
  too, and one log line at setup. The three other blockers of fact 12 get `role_signals`, also inside
  `others`, so they do not see shown signals. `options_blockers` (`config_flow.py:3757-3774`) gets the
  same, or the form would warn of a block control does not have. A clash of two signals of today stays
  a blocker. The forms go on refusing every such pair, shown signals included.
- (e) **Not read where not used.** The page's `watchedEntities` (`frontend/src/timeline.ts:35`) asks
  the recorder for every change of each signal: shown ones are left out, as no chart draws them. The
  fill of older day summaries (`coordinator.py:1448`) leaves them out too. The 8-day history reads
  them (`:1345`, `:1530`).

What else reads every mapped signal:

| Place | With a shown signal |
|---|---|
| The page's list **Signals** (`status-view.ts:403-458`, from the sensor's attributes) | left out, also from its line of signals not mapped: they have their own card. The `installation` answer names every shown signal, mapped or not, in a new key, `shown_only` |
| The hot-water setpoint taken from the user's control (`config.py:738`) | an entity stored for a shown signal no longer stops that |
| The features and the boiler link | none of them names a shown signal |
| Followed entities (`coordinator.py:929`), age limits, report times, the 8-day history with its copy, the diagnostics, the assistants' settings tool (`llm.py:1382`, `:1588`) | as any signal; a change starts no control step |
| `relay_reads_boiler` (`config_flow.py:2554`), `apply_panel` | as any signal beyond the relay's; W24 adds its one to `RELAY_SIGNALS` |

**B2 Where they are asked.** One new panel, **The boiler's own data** (`boiler_data`), after "Gas and
power", at the advanced level only. It holds the counters, the ionisation current (W25), the maximum
setpoint (W27) and the maker's codes (W28). The reason is fact 9: only the interfaces whose device
file names entities get suggestions, and only while the panel has none mapped. In an older panel,
already in use, they would never come. Two stay beside their partners: the boiler's electricity (W24)
in "Gas and power", and the gateway's health (W29) beside the restart indicator. The simple level
shows no new menu item (`panel_shown`), nor does a relay that reads nothing else (`signal_shown`).

**B3 Where they are shown.** One card, **The boiler's own data**, on the page's tab **Status and
alarms**, right after **Signals**. The VTherm Dashboard shows the same tab, so it needs no widget.
One read-only command, `vtherm_smart_boiler/boiler_data`, for any signed-in user. The groups with
their titles, in the drawing order: `counters` "Burner counts", `flame` "Flame", `electricity`
"Electricity", `max_setpoint` "Highest heating water", `codes` "Faults", `gateway` "The boiler's
interface". While `codes` says a fault is on now (`fault`), that group is drawn first. A group that has
nothing set up is `null` and not drawn; with all `null` there is no card. Every group has the same five
keys. `counters`, with everything it can hold:

```json
{"at": 1766480400.0, "groups": {"counters": {
  "state": "boiler_more",
  "readings": [
    {"signal": "burner_starts", "state": "ok", "value": 41230, "unit": null, "reported_at": 1766480391.0, "feeds": null},
    {"signal": "dhw_burner_starts", "state": "ok", "value": 0, "unit": null, "reported_at": 1766480388.0, "feeds": null},
    {"signal": "burner_hours", "state": "stale", "value": 12410.0, "unit": "h", "reported_at": 1766430000.0, "feeds": null},
    {"signal": "dhw_burner_hours", "state": "shared", "value": null, "unit": "h", "reported_at": null, "feeds": "gas_meter"}],
  "facts": {"boiler": 96, "plugin": 80, "heating": 61, "gaps": 2, "allowed": 3, "since": 1765876000.0, "until": 1766300000.0},
  "lists": {},
  "notes": [
    {"code": "zero", "signal": "dhw_burner_starts", "values": {}},
    {"code": "hours_too_fast", "signal": "burner_hours", "values": {}},
    {"code": "last_moved", "signal": "burner_starts", "values": {"at": 1766300000.0}},
    {"code": "gaps", "signal": null, "values": {"gaps": 2, "allowed": 3}},
    {"code": "failed_starts", "signal": null, "values": {"count": 4}}]},
 "flame": null, "electricity": null, "max_setpoint": null, "codes": null, "gateway": null}}
```

- `state`: the group's own state, a code from its plan's list, or `null`. Here it is R5's verdict; W28's
  codes are `no_flame` and `settling` for `flame`, `fault` and `no_fault` for `codes`.
- `readings`: one per signal stored. Its `state`: `ok`, `stale`, `unavailable`, or `shared` (B1a d,
  the older signal in `feeds`). `value` is `null` for the last two.
- `facts`: named plain values, `null` where not known, and `null` as a whole after an error (B8).
  `lists`: named lists of objects of plain values, newest first (W28's last faults, W24's
  draws). Each plan names its own keys.
- `notes`: sentences, each a code with its values: under the row of its `signal`, else under the group.
- Times are seconds since the epoch. No text, no entity ID. The page draws no code it does not know.

A row has the name on the left, the value on the right and a muted line below where there is something
to say. A click opens the entity. **A missing value** reads "Not known now" everywhere, with
": {reason}" after it where a plan has one: no "—", no other word, never 0 nor the last value.
**Stale:** the last value, with "Last reported {time ago}"; it is not hidden. The card asks again every
60 s while open; a failed or broken answer shows the page's usual error line, and the rest of the tab
stays. A new module, `boiler_data.py`, puts the answer together once, for the command, the assistants'
tools and the diagnostics.

**B4 No mirrored entity.** The plugin creates no entity that repeats one the user already has. A new
one only for a result of the plugin's own that an automation would use. W26 adds none.

**B5 Judgement.** No alarm and no made-up threshold. A limit is used only where a published source
gives it, and that source is named. Else the value is shown as information.

**B6 The rest.** *History:* room for all of 0.3 is about 310,000 samples; the four counters take under
5,000. Every analogue reading sets a band in `HISTORY_BAND`, and its plan shows that it stays under
20,000 samples in 8 days. *Diagnostics:* the command's answer, as `boiler_data`. *Assistants
(`llm.py`):* the burner tool gives `counters`; each plan names the tool for its own; no new tool.

**B7 No request.** The plugin sends the gateway no request of its own for these readings, and writes
nothing. What happens with the data the gateway does not ask for by itself depends on the owner's
answer to W29-Q1.

**B8 An error stays where it is.** Every calculation of 0.3 runs in a guarded job or `try` of its own,
never inside `_compute` or `analyse`. An error in `_compute` gives the blocker `monitor_failed`, a
hand-back, after five minutes (`coordinator.py:2134-2150`, `control.py:2633`). One in `analyse` fails
`ANALYSIS_JOB`, whose result control reads for the outdoor sensor (`control.py:4483`). Where a
calculation raises, the group's `state` and `facts` are `null`, its `readings` stay, there is one log
line per run of failures, and everything else goes on. Each plan has a test at control's level: the
calculation raises, the same commands go out.

**The files one such signal touches:** `core/signals.py`; `config_flow.py` (`SIGNAL_FIELDS`,
`PANEL_SIGNALS`); `control_config.py` (`OTGW_TOPICS`, `EMS_ESP_FIELDS`) with the same names in
`device_templates/*.yaml` and `device-connections.md`; both translations (the field and its description
under `config` and `options`; its name under the connection sensor's `problems`, which the card uses);
`tools/mapping.example.toml`; and the tests that pin the lists: `core/test_readings.py`,
`core/test_freshness.py`, `test_translations.py`, `integration/test_config_flow.py`.

**What the panel touches once:** `config_flow.py` (`PANELS`, `_PANEL_FIELDS`, `async_step_boiler_data`,
`SETTING_GROUPS`, `SETTINGS`), `settings_state.py`, the page's `settings.ts` and `journal.ts`
(`OPTION_STEPS`), `devenv/j4/setup_instance.py` (`PANELS`),
`tests/integration/connections_record.json` and the browser tests' settings answers.

## W26: the rules

- **R1 Four signals:** `burner_starts` (ID 116), `dhw_burner_starts` (119), `burner_hours` (120),
  `dhw_burner_hours` (123), all `shown_only` and `diagnostic`. The two hot-water ones are asked only
  where the boiler heats hot water. The pumps' four: W26-Q1.
- **R2 Reading.** Starts: a counter, 0 to 16,777,215 (24 bits); an entity in a unit of time is unknown.
  Hours: a new kind, `DURATION`, in hours, 0 to 280,000; `s`, `min`, `h`, `hrs`, `d` and `w` are
  converted, no unit means hours, any other is unknown; band 0.25 h. **A 0 is a reading for all four,
  from a gateway too** (fact 5). A count of 0, the hot-water one too, is shown as "0" with the note
  `zero`: "The boiler counted none, or it does not keep this count, or it was not asked yet."
- **R3 The comparison** (`core/boiler_counters.py`, pure), of `burner_starts` alone. The last 7 days
  are cut at the counter's own steps. In each stretch between two steps the counter's rise is set
  against the plugin's starts seen in it. The time before the first step and after the last is left
  out, as the counter may not have shown those starts yet.
  - *A gateway's 0:* 41,230, then 0, then 41,232. The very next step reaches the old count, so the way
    down and up is one stretch, and only what lies above the old count counts: 2.
  - *A reset by an engineer:* 41,230, then 0, then 1, 2, 3. The next step stays below the old count, so
    it counts from the new value: 3. The stretch that ended in the fall is left out on both sides, as
    starts may be lost in it. 65,535 to 0 is the same.
  - *The counter unknown between two steps:* 41,230, unknown, 41,235. The boiler went on counting: the
    rise is 5, against the plugin's starts of that whole time. It is not a gap.
  - *The flame unknown at any moment of a stretch* (Home Assistant down, the interface gone): the
    stretch is left out on both sides.
- **R4 What difference is normal: gaps + 1.** A gap is a time left out between two compared stretches,
  neighbours counted as one. No gap: a difference of 1 is normal; one gap: 2; two gaps: 3. The reason:
  at the ends of an unbroken run the counter's step and the flame's report can come in either order,
  which moves one start in or out. No share or percentage is added, as none is published. Where there
  was a gap, the text names both (note `gaps`): "Times left out: {gaps}. Because of them a difference
  of up to {allowed} says nothing."
- **R5 The verdict**, by the first that holds. `R`: the boiler's rise; `N`: the plugin's starts; `H`:
  those not of hot water; `S`: the plugin's starts after the counter's newest step, or all of them
  where it never stepped.

  | Code | When | What the user reads |
  |---|---|---|
  | `not_moving` | `S` is 2 or more, and between its first and last start lie 24 h or more in which the counter and the flame were both known | "The boiler's count has not moved {since when / in the last 7 days}, although the burner started {s} times. The boiler or its interface may not keep it{, or the boiler counts heating starts only}." |
  | `too_little` | no stretch to compare | "Nothing to compare yet." |
  | `agrees` | `R` and `N` differ by no more than R4 allows | "The counts agree: {r} by the boiler, {n} by the plugin." |
  | `heating_only` | the same for `R` and `H`, `H` above 0 | "The boiler seems to count heating starts only: {r}, and the plugin saw {h} for heating." |
  | `boiler_more` | `R` is higher | "The boiler counted {r}, the plugin saw {n}. Either the flame is reported too seldom, so short burns are missed, or the boiler also counts attempts without a flame." |
  | `plugin_more` | `N` is higher | "The plugin saw {n}, the boiler counted {r}. The flame entity may flicker, or another counter is picked{, or the boiler counts heating starts only}." |

  - **No verdict** (`null`) without a flame signal, without a known counter, and while the recorder's
    history is still being read (`_history_back`).
  - **A counter that stopped** never reads `agrees` in silence: where its newest step is over a day old
    and the plugin saw a start after it, the row adds "The boiler's count last moved {when}." (note
    `last_moved`), until `not_moving` takes over. The last words of `not_moving` stand where hot-water
    starts are among `S`: in summer a combi burns for hot water only, and a count of heating starts
    rightly stands still.
  - `heating_only` needs "hot water active" mapped, as else a burn's kind is partly a guess. The last
    words of `plugin_more` stand where hot-water starts were seen: a burn that starts for one and goes
    on for the other has the kind of its longer part (fact 7), so `R` can miss `H` too.
  - `boiler_more` adds, where `failed_ignitions` rose in the same time, "The boiler also counted {f}
    failed starts." All of it is plain information in one colour; the guide says what to check.
- **R6 The hours and the hot-water count are shown as numbers**, not compared and with nothing
  calculated from them: no average burn, no share.
- **R7 It corrects nothing and breaks nothing.** Every figure, alarm and diagnosis stays on the
  plugin's own count. The comparison is a job of its own in the coordinator (B8), on the copy and the
  burns of the analysis that has just ended, off the event loop; `_job_failed` logs its errors. The
  result is not stored.
- **R8 Hours that cannot be hours.** Hours that rose (`counter_rises`) over the last 7 days by more
  than the time between their first and last known value plus 1 h, as whole hours can be off by one:
  "This cannot be hours: it rises faster than time. Check that starts and hours are not swapped, and
  the entity's unit."

The card's group, as a user sees it:

> **Burner starts** 41,230 — The counts agree: 96 by the boiler, 96 by the plugin (last 7 days).
> **of these, for hot water** 9,870
> **Burner hours** 12,410 h
> **of these, for hot water** 1,105 h

## 🔒 For the owner

### W26-Q1 The pumps' counters

The boiler can also count its pumps' starts and hours (IDs 117, 118, 121, 122). Nothing in 0.3 would
use them: shown alone they repeat an entity the user already has. W10 in 0.4 will need the heating
pump's hours, to tell its overrun without a smart plug. The recorder keeps the counts meanwhile.

- **(a) Only the burner's four now;** the heating pump's hours come with W10, which uses them. The
  pumps' starts and the hot-water pump are left out until something needs them.
- (b) The burner's four and the heating pump's hours (121), shown as a number.
- (c) All eight.

**Recommended: (a).** Four fields that each give an answer. It is less than group F's text says ("all
in 0.3"), so the owner decides. With (b) or (c) only R1 grows: same kinds, same card.

## Steps

- **W26.1 Shown, and kept out of control** (coder, **the stronger model: the control path**): the field
  `shown_only`, the four signals with their kinds (`core/signals.py`, `units.py`), `role_signals`, and
  B1a in every Python file it names.
- **W26.2 The comparison** (coder): `core/boiler_counters.py` (R3 to R5, R8) and its job (R7).
- **W26.3 The form and the names** (coder): the panel, the four fields, the device files. `otgw.yaml`:
  the four topics and the four `opentherm_gw` keys. `ems_esp.yaml`: the fields `burner_starts:
  burnstarts` and `burner_hours: burnworkmin`, for the report times; none for hot water (fact 4).
- **W26.4 The simulator** (coder): the boiler counts its own starts and burning time, heating and hot
  water, kept through a restart; an older store starts at 0. One service adds starts only the boiler
  counted, one sets the counts to 0. `opentherm_gw`'s stand-in gives the four by pyotgw's keys, with
  the 0 after a reset. The stand-alone role maps them.
- **W26.5 What tells it** (coder): `boiler_data.py`, the command, the diagnostics, the burner tool.
- **W26.6 The card** (coder): `boiler-data.ts` (pure), `boiler-data-card.ts`, in `status-view.ts`; the
  page's side of B1a; the texts; sample data in the preview; both modules built.
- **W26.7 The tests** (test writer, beside the code, from this plan). **W26.8 J4** (main session): Z9
  and its in-process test. **W26.9 The docs**, then the critics.

## Tests

- **Control's level, the base:** the same run with and without shown signals mapped gives the same
  commands in the same order, the same state and blockers, where
  - one of them, on the target's own device, goes unknown while another controller changes the target;
  - a room's thermostat sits on the device of a shown signal (no `zone_on_boiler_thermostat`);
  - the stored options hold one entity for an older signal and a shown one; for a shown one and the
    setpoint's read-back, a mixing valve's sensor, or the relay (each time `options_blockers` gives
    the same blockers as control);
  - the comparison raises at every run (B8);
  - every counter is missing, wrong or jumping (alarms, diagnosis and day summaries the same too).
- **What must not change:** `shown_only` is false for each signal of today, by name; one of those gone
  unknown on the target's device is still a trace; two of them on one entity still block;
  `failed_ignitions` and `flame_losses` unavailable still count in all three places of B1a (c). Every
  shown signal stands last in `SIGNAL_PRECEDENCE`, and in no link, feature or protection.
- **A missing or old shown signal:** "Signal problems" 0, the check "ok", the "Now:" line current, its
  health in the attributes; with only shown signals mapped the check reads "not set up".
- **Not read where not used:** `watchedEntities` without them, with all others, also with an answer
  that lacks `shown_only`; the fill of older days does not ask the recorder for them, the 8 days do.
- **The comparison:** the counter's step before and after the flame's report; a counter polled hourly;
  R3's four cases with their numbers; 65535 to 0; a fall while the counter is unknown; an empty series;
  no flame; a week with a clock change; the history still being read.
  - *R4:* no gap: a difference of 1 agrees, 2 does not; one gap: 2 and 3; two gaps: 3 and 4; on each
    side. Two neighbouring stretches left out are one gap; one at the week's edge is none.
  - *15 gaps and a real loss of 15 %:* the boiler counts 100, the plugin 85: within the 16 allowed, and
    the text names the 15 and the 16. The boiler counts 400, the plugin 340: `boiler_more`.
  - *`not_moving`:* never stepped, with 0 and 1 start; 2 starts 23 h 59 min and 24 h apart; 48 h apart
    with 25 h of flame unknown (none); stopped after moving: the note first, then `not_moving`;
    with only hot-water starts, with one among others (both name the heating-only cause) and with none.
  - *`heating_only`*, and the same without "hot water active"; `plugin_more` with and without its last
    words; `boiler_more` with and without failed starts.
- **R7, B8:** the comparison raises: one log line in two runs, `state` and `facts` `null`, the counts
  still shown; alarms, diagnosis, trends and day summaries as without the error.
- **Reading, each of the four:** text, NaN, infinity, a truth value, negative, above the range, empty,
  `unknown`, `unavailable`, stale; 0 from a gateway and from another source: 0. Hours in each unit of
  R2, with none, in "starts" and in `m³`; starts with the unit `h`.
- **R8:** up by the time plus 1 h, and a little more; minutes without a unit; starts and hours swapped;
  a gateway's 0 and back.
- **The form:** the panel is absent at the simple level and for a relay that reads nothing else; no
  hot-water fields for a boiler without hot water. The OTGW entities are suggested on an entry that
  already maps other signals, and not once one of the panel's is mapped; none on EMS-ESP and ESPHome.
  A cleared field's key is removed (`apply_panel`, `config_flow.py:1818`). One entity for two fields,
  of this panel or another, is refused.
- **The command, the assistants' tool, the diagnostics:** the same answer in all three; the example's
  shape key by key; nothing mapped; a shared entity; `not_running`; no entity ID; read-only.
- **The page:** each verdict and note in English and Polish; an unknown code; `null` groups; a missing
  or broken answer; a stale value with its time; an unavailable one "Not known now", never 0; a list and
  a group state (made-up data, for W28); each group's title; `codes` first with `fault`, in its place
  with `no_fault`; no shown signal under **Signals**, mapped or not, also with none mapped; 390 and
  1280 px, light and dark. And **the pinned lists** named under "The base".

## J4

- **Z9, new, on the stand-alone role** (`devenv/j4/tank.py`): the four counters read from the gateway;
  after real burns of the simulator the difference has not changed; 3 starts only the boiler counted
  raise it by 3; the gateway's 0 after its reset is read as 0, and the way back up changes nothing;
  after a reset at the boiler the new starts count from 0. With the hot-water counts at a true 0 their
  health is "ok", the card's data say 0, and "Signal problems" stays 0. `CS` and `CH` are written as
  before. It judges changes of the difference, as an earlier run's starts stay in the 7 days. It needs
  W26.4: today's simulator has no burner counter. Z9 goes into `STANDALONE` (`devenv/j4/run.py:1430`),
  and each new `fail_signal` name into the runner's reset (`SIGNALS`, `devenv/j4/lib.py:376-391`).
- **To repeat:** Z7 (the same stand-in of the gateway's counters changes), DB1 (the tab is mounted in
  the dashboard), C5 and N1 (a target back from an outage: its trace, in `control.py`, is touched). A
  count alone gone unknown while another controller acts: only the in-process test covers it. Which
  scenarios the panel's place in `setup_instance.py` touches is read at the pull request.

## Docs (English and Polish)

- The user guide: the new panel in chapter 12 with what each field needs and risks, and that EMS-ESP
  gives no burner count for hot water (its `starts` and `workm` are the hot water's); the card in the
  row **Status and alarms** and in "in full"; "the counts do not agree", what to check.
- `technical.md`: the command (ten now), its answer, `shown_only`, the new modules.
  `device-connections.md`: the names, and the same line on EMS-ESP. `literature.md`: the
  specification's p. 27. `scope.md`: the comparison, and that it corrects nothing.
  `test-environment.md`: the simulator's counters and Z9. `CHANGELOG.md`, `[Unreleased]`: one item.

## Out of scope

- Correcting or replacing the plugin's count, comparing the hot-water count, averages from the
  counters, an entity or an alarm for a difference: later, if real boilers show a need.
- The pumps' overrun and running in frost (W10, 0.4). Resetting a counter at the boiler (`RS=`): a
  write to the boiler, never.
- The second burner stage of EMS-ESP (`burn2workmin`) and heat pumps' counters.
