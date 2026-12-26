# Plan W24 — The boiler's electricity

Status: where this item stands is on [the board](../plan.md).

Plainly: a boiler uses electricity too, for its fan, its pump and its electronics. A measuring plug can
say how much. Today the plugin asks for the boiler's electric power only where a relay drives the boiler,
as a sign that it heats. With this plan every connection may give the power and the plug's own energy
counter. The page then shows the power now, the electricity of the last 24 hours, and what the boiler
draws with the burner on, with only its pump running, and at rest. Nothing is judged, and nothing changes
in what is written to a boiler. A relay's sign of heat works as today.

## Start here

Nothing is built. W24-Q1 is the owner's (🔒); the plan is written for its recommended answer. The card
"The boiler's own data", its command and the rules for a signal that is only shown (`shown_only`, B1a) are
"The base, settled" of [`plan-w26-boiler-counters.md`](plan-w26-boiler-counters.md), which goes in first.

## Where this comes from

- [`plan-0.3.md`](plan-0.3.md), group F, W24 (the owner, 2026-12-15): optional, for every connection, no
  installation's values. 0.3 reads and shows only. The brief of 2026-12-23: no made-up threshold.
- X8 (`plan-0.2.2-details.md`, R4, R12): `boiler_power` with "Boiler heats above", a relay's proof of heat.
  I14.6 (N5) then hid the field from every other connection.
- W10 (0.4) will count the pump's overrun and needs a power history fine enough to show a pump.

## Facts

Checked in the code of `qas` 23333c3e; nothing was run. Plugin files are under
`custom_components/vtherm_smart_boiler/`.

### Who reads `boiler_power` today

| Reader | Where | On a connection that is no relay |
|---|---|---|
| The relay's proof: the power and its threshold | `control.py:5975-5994`, `core/relay.py:966-992` | never reached (`control.py:5919`) |
| "No sign the boiler heats"; the feature "proof of heat" | `control.py:3646-3676`; `core/signal_check.py:347-363` | do not look at the power |
| The field; "Boiler heats above" | `config_flow.py:2588-2589`; `:3214-3232` | hidden, which W24 lifts; the relay's form only |
| The trace of an outage | `control.py:5566-5592`, `:5264-5298` | **control reads it** (fact 1) |
| Rooms on the boiler's own thermostat | `control.py:2443`, `config_flow.py:3945-3953` | **a blocker** (fact 2) |
| One entity in two roles | `control_config.py:3052-3082`, `:3113-3128`, `:3190-3225` | **three blockers** (fact 2) |
| The age limit | `core/freshness.py:104-108` | at most 30 min, as `diagnostic` is false; the proof needs that |
| The history and its copy | `coordinator.py:2058-2084`, `:1807-1845` | 8 days; no analysis reads it |
| The year's fill | `coordinator.py:1448` | read, though no day summary uses it (`SUMMARY_SIGNALS`, `:4422-4432`) |
| "Signal problems", the diagnostics | `sensor.py:319-331`, `diagnostics.py:396`, `:411` | an unavailable plug counts as a problem |
| The page's overview | `frontend/src/timeline.ts:35-60` | its day is loaded, though nothing draws it |
| The assistants' settings tool | `llm.py:1588-1644` | wrong with a plug on MQTT (W24.4) |

### What must not reach control

1. **An outage's trace.** Control takes a changed target as lost in an outage, not as another controller's
   hand, where the target or another entity *of the same device that the plugin reads* was unavailable.
   A power sensor on the interface's own device that alone goes unknown would change that judgement.
2. **Blockers.** A room's climate on the same device as a mapped signal gives `zone_on_boiler_thermostat`.
   One entity in two roles gives `entity_for_two_signals`, `read_back_in_another_role` or
   `mixing_entity_in_two_roles`. Each holds control back.
3. **The relay's question** "read through another integration?" starts at yes where a stored signal is not
   in `RELAY_SIGNALS` (`config_flow.py:2554-2564`, `const.py:107`).

### The history and the counter

4. The history keeps a power only when it moves by 10 W (`core/signals.py:77-86`): a small pump cannot be
   told from rest (fact 12). The proof reads the live value, so a finer step does not touch it.
5. After any update the whole copy is read from the recorder again, as the plugin's version is in its
   fingerprint (`coordinator.py:1840`). The finer step adds no read of its own.
6. Past 400,000 samples the copy of **every** series is not written (`core/history_store.py:138-142`), and
   each start reads 8 days of everything. The 10 W step prevents that today for a relay home with a fast
   plug. The full read also holds 8 days of one entity's rows at once (`coordinator.py:1556-1577`):
   691,200 for a plug that reports every second.
7. The plugin already counts a meter that only rises, over gaps, resets and a daily restart
   (`core/metrics.py:293-342`). But it takes a 0 as a restart and counts the whole reading again when it
   comes back (`meter_rise`, `:304`). The gas meter's 0 is therefore unknown (`units.py:173-176`).
8. A sum of the power misses what happened between two reports: "intrinsically inaccurate", says Home
   Assistant's own helper for it ([Integral](https://www.home-assistant.io/integrations/integration/)).

### Boilers, interfaces and published figures

9. An electric boiler's flame signal reads "heating on" (`scope.md` §5). Its electricity is its fuel, and
   the gas meter's field takes an energy counter for it (`config_flow.py:298`, `:2769-2773`). Heat pumps
   are outside the scope (`scope.md:28`).
10. OpenTherm has no ID for the boiler's own electric power (109 to 112 are an electricity *producer's*:
    OTGW firmware 1.7.5, `OTGW-Core.h:470-473`), nor has ESPHome's. EMS-ESP's `nrgtotal` comes with a
    telegram named "energy supplied" (`boiler.cpp:75`, `:481`): assumed to be heat. So no device file
    suggests these signals, and the guide warns against a counter of heat.
11. For the guide only, never a limit: 43 condensing boilers in a field trial used about 100 to over 750 kWh
    of electricity a year, standby mostly "substantially less than 15W" (GASTEC for the Energy Saving Trust,
    2009, §5.4.4, §7.10, §8.8).
12. Vaillant ecoTEC plus (0020238195_08): 2 W at standby, at most 23 to 44 W by size. Its frost protection
    works only with the electric supply on (§5.6.3, p. 10).
13. A pump of 48 W takes up to 0.42 A at 230 V (Grundfos UPS2 PH 40/60): volts times amperes gives 97,
    about twice the real power.

## What is decided here

- **W24-D1 The day's electricity comes from the plug's own counter,** a second optional signal
  `boiler_energy` (facts 7, 8). From the power alone no energy is shown. A user whose plug has no counter
  can make one with Home Assistant's Integral helper; the guide says so with its limit.
  - **A 0 is unknown.** A daily counter still works: 1.20, then 0.01, counts 0.01. For its first hours after
    midnight it may read "Not known now"; the guide prefers a counter that never restarts.
  - **The kWh is shown only while the counter's reading is `ok`,** and it was known 24 h ago. A counter that
    did not move says so, never "0.00 kWh": it may be frozen.
  - **No more decimals than the counter gives:** as many as the day's readings have, at most two.
- **W24-D2 Three draws, told by the plugin's own signals, with no threshold.** The power's time-weighted
  median over the kept history while the flame is on (**Burner on**), while it is off and the pump runs
  (**Pump alone**), and while both are off (**At rest**), each with the hours counted.
  - The pump is `pump_running` only: "Heating active" does not say that a pump runs. Without a pump signal
    there is one value, **Burner off**. Without a flame signal there is none. A time with a used signal
    unknown is left out.
  - **A stretch counts only from the first new value the power gave after the state changed, and only where
    that value came in the stretch's first half.** Before it the power is still the old state's. A value
    that comes late may already belong to the next state: a fan starts before the flame. A stretch whose
    beginning was not seen does not count. With none left there is no figure, and the row says why.
  - **What this costs:** two states in a row that differ by less than 1 W give no new value (the history
    cannot tell "the same" from "not reported"), e.g. with a zone pump that is not on the plug: no figure.
- **W24-D3 An ignition's draw is left out,** though the owner's line of 2026-12-15 names it. An igniter works
  for seconds, so most plugs report too seldom to catch it; no published figure was found to set it
  against; and nothing would use it. What it draws is inside "Burner on".
- **W24-D4 No daily record and no entity:** Home Assistant's Energy dashboard has the days.
- **W24-D5 The power's history: a step of 1 W, and at most its newest 20,000 samples** — a hard bound, as
  the rooms' store has one (`ROOMS_MAX_POINTS`, `coordinator.py:486`). The counter's step is 0.01 kWh.
  - *What the bound costs:* a power that moves by 1 W or more at every report covers 5.5 hours at one
    report a second, 2.3 days at one in 10 s, all 8 days at one in 35 s. The hours stand beside each draw. A
    steady draw adds no samples.
  - It serves W10 too: a 10 s plug keeps yesterday whole; for a faster one W10 must count as it goes.
- **W24-D6 Nothing new enters control.** `boiler_energy` is `shown_only`, everywhere. `boiler_power` is a
  signal of today and goes by the entry's connection (an entry from before that question: by control's path):
  - *A relay: as today,* in the proof, the trace, the boiler's side, the blockers and "Signal problems".
  - *Any other: as a `shown_only` signal,* in all five points of B1a. Its 30-minute age limit stays: the row
    then says when the power was last reported.
  - *On both* the overview's day and the year's fill leave it out. A relay home loses nothing: no view of the
    page draws the power and no day summary holds it (both searched).
- **W24-D7 An electric boiler** may give the power; "Burner on" is then its heating power, in kW. The counter
  is not offered: the gas-use meter is its place (fact 9). **A stored `boiler_energy` goes when the heat
  source is saved as electric** (`apply_connection`, `config_flow.py:970`). Otherwise `gas_error`
  (`:2784-2791`) would refuse the same meter there because of a field nobody sees.
- **W24-D8 The one place where 0.3 changes how control judges in an existing installation:** an entry that
  moved from a relay to another connection and still holds a hidden `boiler_power`. Today control reads it
  (facts 1, 2). After W24 it does not: a blocker that came only from the power goes, so control may be
  switched on, or run again, where it was held back; and the power's outage no longer excuses a target
  changed from outside, so control may step aside where it did not. Both are what an entry without the power
  does today. The field is seen again at the advanced level and the card shows its rows. The relay's threshold
  stays stored, unread; back on a relay, both work again. The changelog item says this.

## W24-Q1 🔒 The current

The owner's line of 2026-12-15 names "the power and the current shown". Amperes alone do not say what a small
pump uses: volts times amperes can be twice the real power (fact 13). A plug that gives the current gives
the power too (assumed), and no figure of the plugin would read the current.

- (a) No field for the current. The guide says to pick the power, and why.
- (b) A field `boiler_current` and one row that shows it, nothing more.
- (c) The current times a voltage in place of a missing power: a wrong figure, up to double.

**Recommendation: (a).** It leaves out something the owner's line names; the amperes stay on the plug's page.

## The steps

Core first; every step is one agent's.

- **W24.1 The signals and the history** (`core/signals.py`, `units.py`, `const.py`, `core/series.py`,
  `core/history.py`, `coordinator.py`).
  - `Signal.BOILER_ENERGY`: a new kind `ENERGY` in kWh, low 0, `shown_only` and `diagnostic`, last in
    `SIGNAL_PRECEDENCE`, and in `RELAY_SIGNALS` (fact 3). To kWh from mWh, Wh, kWh, MWh, GWh, TWh, J, kJ,
    MJ and GJ. No unit, any other unit and a 0 are unknown.
  - The steps and the bound of W24-D5: the oldest samples go in the analysis's own clean-up every 5 minutes
    (`drop_before`) and in a history rebuilt from the recorder. The power's full read turns each day into
    samples before it reads the next, so one day's rows are held, not eight.
  - `BOILER_POWER` stays `diagnostic=False`: true would stretch its age limit to 12 h and let a dead plug
    prove heat.
- **W24.2 The power without a relay** (what control reads, so the stronger model): `role_signals`, and what
  else asks for `shown_only`, take `boiler_power` as such by W24-D6; `watchedEntities` and the year's fill
  leave it out always. **One entity for two signals:** the power stands before the wired thermostat's two and
  the five fault signals in `SIGNAL_PRECEDENCE` (`core/signals.py:206-214`). With the blocker gone it would
  keep the entity, and the real signal would be dropped in silence. So `_signals()` (`config.py:716`) is given
  the connection, and without a relay it places the power after every signal of today. On a relay the order
  stays.
- **W24.3 The figures** (`core/electricity.py`, new, no Home Assistant import; `coordinator.py`): the day's kWh
  by `meter_consumption`, its decimals, the draws with their hours. By the base's rule B8 they run beside
  W26's comparison, never inside `analyse` or `_compute`: in a guarded job of their own, off the event loop, on
  the copy of the history the analysis made. Control reads the analysis's result for the outdoor sensor
  (`control.py:4483`), so an error here must not cost it. Where it raises: `state` and `facts` are `null`,
  `lists` and `notes` empty, the `readings` stay, and there is one log line per run
  of failures.
- **W24.4 What the user sees.** The form, in "Gas and power", advanced level: `boiler_power` on every
  connection, then `boiler_energy` (sensor, device class energy; not for an electric boiler); W24-D7's drop.
  The card's group; the assistants' boiler status tool gives it too. `_under_topics` (`llm.py:1614`) leaves
  the two signals out: a Zigbee2MQTT plug is an MQTT entity too, and would make that answer "no".
- **W24.5 The simulator:** a power from its own flame and pump, made-up round figures named as such, a
  counter that adds it up, both made unavailable by `fail_signal`.
- **W24.6 The documents and the board's row.**

### The rows and the texts

| Row | Shows | Else |
|---|---|---|
| Power now | whole watts; from 1000 W in kW with one decimal | the base's words |
| Electricity, last 24 h | kWh (W24-D1) | "Not known now", with the note's reason |
| Burner on · Pump alone · At rest (or Burner off) | whole watts, and "over 31 h" beside each | the same; a state never seen is not shown |

The group's title is **Electricity**. Its data, in the base's shape:

```json
{"electricity": {
  "state": null,
  "readings": [
    {"signal": "boiler_power", "state": "ok", "value": 41.0, "unit": "W", "reported_at": 1766480391.0, "feeds": null},
    {"signal": "boiler_energy", "state": "ok", "value": 412.37, "unit": "kWh", "reported_at": 1766480380.0, "feeds": null}],
  "facts": {"day_kwh": 0.84, "day_decimals": 2},
  "lists": {"draws": [
    {"state": "burner_on", "watts": 62.0, "seconds": 111600},
    {"state": "pump_alone", "watts": 38.0, "seconds": 40200},
    {"state": "at_rest", "watts": null, "seconds": 0}]},
  "notes": [{"code": "draw_no_change", "signal": null, "values": {"state": "at_rest"}}]}}
```

- `state` is always `null`. `readings` holds the signals stored. `day_kwh` and `day_decimals` are both `null`
  where the kWh is not shown; the row is drawn where `boiler_energy` is stored.
- `draws` come in this order; the fourth state, `burner_off`, stands alone in place of `pump_alone` and
  `at_rest` where no pump signal is mapped. `seconds` is the time counted; `watts` is `null` where none was.
- The notes, each drawn in its own row:

| Code | `signal`, `values` | Sentence |
|---|---|---|
| `day_unknown` | `boiler_energy`, `{}` | "Not known now: the counter must be known now and 24 h ago." |
| `day_not_moved` | `boiler_energy`, `{}` | "Not known now: the counter did not move in 24 h." |
| `draw_no_change` | `null`, `{"state": …}` | "Not known now: the power showed no change when this state began. Either the draw is the same, or the plug reports too seldom." |

The fields' help:

- The power's help: "The boiler's electric power, e.g. from a measuring plug: shown on the page. Everything
  on that plug is counted: a gateway, zone pumps, valve actuators. **A plug that can switch off also
  switches off the boiler's frost protection: lock it on.** An electric boiler: a meter in the switchboard,
  never a plug. For a relay the power can also prove that the boiler heats."
- The counter's help: "The same meter's own counter of electricity used, in kWh: the last 24 hours are shown.
  Everything on the plug is counted. Not a counter of heat."

## The tests

- **Units:** each energy unit gives the same kWh; 0 unknown, the smallest value above it known, below 0
  unknown; NaN, infinite, text, a truth value, no unit, "W": unknown.
- **The day:** a steady counter over a gap; unknown at either end; **high, 0, high again counts nothing**;
  1.20, 0, 0.01 counts 0.01; a plug replaced; a counter that never came, did not move, is unavailable or
  old now: no kWh. Decimals: whole Wh, tenths of a kWh, MWh.
- **The draws:** three states with known medians; **3-minute burns with a report every 5 minutes: none within
  a burn, or only in its second half, gives no figure; in its first half gives the burn's true draw, never
  the draw at rest**; a long rest whose only new value is the fan before the next flame, and two like
  states: `watts` `null` with `draw_no_change`; no pump signal; the pump unknown for a while; no flame;
  `ch_active` alone never makes "Pump alone"; hot water counts as "Burner on".
- **The history:** 2 W and 6 W are two values, 2.0 W and 2.9 W one; the proof gets 2.9 W all the same; every
  other signal keeps the samples it keeps today. **A noisy plug at 1 s for 8 days: at most 20,000 samples
  after each clean-up, and the copy is still written;** read back from the recorder it gives the same newest
  samples, one day's rows held at a time. Neither signal is in the year's fill or `watchedEntities`, on any
  path; a relay home's overview is drawn as before.
- **Control unchanged — at control's level:** one parametrised test over OTGW by services, by MQTT, ESPHome,
  EMS-ESP and another writable entity. The same run with and without the two signals, the power at 5000 W,
  0, unavailable, NaN and in volts: the same commands in the same order, state, blockers and alarms.
  - The power, then the counter, on the target's own device goes unknown while the target is changed from
    outside: control steps aside exactly as without it.
  - A room's climate on the plug's device; stored options with one entity as the power and as another
    signal, a read-back or a mixing sensor: no blocker because of the power.
  - One entity stored as the power and as the wired thermostat's setpoint, then as a fault signal: that signal
    keeps it and works, the power's row says "Not read"; on a relay the order and the blocker as today.
  - **The figures raise:** the same commands go out, the outdoor sensor's rejection still follows the
    analysis, and the answer is W24.3's.
  - **An entry moved from a relay, with a mapped power and a threshold:** the same run as an entry that never
    had them; moved back, the proof works again.
- **The relay as today:** the existing tests pass unchanged (`tests/core/test_relay.py:1941`, `:2587`,
  `tests/core/test_signal_check.py:505-530`, `tests/test_config.py:573-610`). The power on the relay's
  device stays in its trace. `boiler_energy` alone never proves heat, and leaves the relay's question at no.
- **The form:** the power on every connection at the advanced level only
  (`tests/integration/test_config_flow.py:383` changes); a power in the counter's field and the reverse, and
  one entity for the gas meter and the counter: refused. **A gas home with a counter becomes electric: the
  counter is gone from the options, and the same meter is accepted as the energy meter.**
- **The card, the assistants:** each row unknown, old and known; no signal, no group; 999 W and 1000 W; a plug
  on MQTT leaves "listen under these topics" true where the boiler's signals do.

## J4

Once W24.5 is in, a read of this group, with the plug made unavailable once, joins W26's new Z9. Z9 runs on the
stand-alone instance, so both signals are mapped there (`devenv/j4/setup_instance.py`, `TANK_SIGNALS`). On a
fresh instance the day's kWh can only be "Not known now": the counter was not known 24 h ago. The two names
`fail_signal` takes go into the runner's reset (`SIGNALS`, `devenv/j4/lib.py:376-391`), so a run that stops
half-way leaves no plug failed. To repeat, each read in its code:

- **R2** (`devenv/j4/paths.py:195`, the relay restarts, seen unavailable) and **R12** (`:511`): the relay's
  own outage goes through the trace that W24.2 changes.
- **C5** (`devenv/j4/run.py:606`, a gateway reset), the water path's one with an interface restart: its
  read-backs share a device and go unavailable together, so the trace's search by device runs.
- **R14** (`paths.py:571`), **B1** (`run.py:344`), **B3** (`restart.py:52`): the proof; the history's copy.

**The relay instance gets the mapped power** (`setup_instance.py`, `sb_relay`), without "Boiler heats above":
R2, R12 and R14 then run as in a relay home with a plug, their proof still the flame's. No scenario can make
a power sensor alone go unknown on the target's device (the simulator's boiler sensors have none): the
in-process tests cover that.

## The documents to change

English and Polish: the user guide §12.7, its §12 opening line and §12.2's relay line (`user-guide.md:3272`,
`:3356`), the card's section; the scope §5; `technical.md`; `literature.md` (GASTEC 2009, the pump's data
sheet); the test environment's relay and stand-alone roles; the changelog's `[Unreleased]`, whose item says
W24-D8's change plainly. §12.7 also says:

- **What is counted:** everything on the plug, a gateway, zone pumps and valve actuators too; a pump fed from
  elsewhere is in no figure. Why the power and not the current; why a draw can be "Not known now".
- **A plug that can switch the boiler off can leave it without frost protection** (fact 12) and stop its pump
  after a burn. Choose a meter that does not switch, or lock the switch on, and have it come back on after a
  power cut. The plugin never switches it.
- **An electric boiler** is measured by a meter in the switchboard, fitted by an electrician, never by a plug.

## Not in this plan

Any alarm or advice on the electricity, its cost, or a comparison with the label; the electricity in the
days' and weeks' summaries, in the diagnosis, or taken off the gas; the pump's overrun counted (W10); its
hours from the boiler (W26-Q1); heat pumps; the current (unless W24-Q1 is answered (b)).
