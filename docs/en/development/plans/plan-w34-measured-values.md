# Plan W34 and W53 — The measured building values, and the minimum flow temperature

Status: where these items stand is on [the board](../plan.md).

Plainly, two changes to what the monitor shows. Nothing in control changes, and nothing new is
written to a boiler.

- **W34.** The building's heat loss shows a first value after 3 heating days, not after weeks, with
  its accuracy and how far the measuring has got. The heating threshold shows where the days point,
  with its accuracy, just as early. A reset can be undone, says what it costs, and goes into the journal.
- **W53.** The "Minimum flow temperature for mild weather" is judged on the water temperatures the
  boiler really gave, over weeks, and proposes only what the burns support. Its estimate from the
  boiler's power uses the same house and the same curve as the rest of the plugin.

## Start here

✅ W34.A: the owner approved this plan on 2026-12-25, with the recommended choices: W34-D1 (a), the
early values are shown only, and W34-D2 (a), administrators and automations reset and undo.
The same day the owner put it into the release W32 goes out in ("the last changes of the new
version", with many agents): both items are built at once, on a branch that stands on W32's
(`claude/project-thread-97yo7l`), and go into `qas` with it or after it.

## Where this comes from

- W34's record in [`plan-0.3.md`](plan-0.3.md) (the owner, 2026-12-16): undo, confirmation,
  journal, and two open decisions. W53 is new: with control on, its sensor never had a value.
- **The owner, 2026-12-25:** (1) build both: the minimum flow judged by water bands over a longer
  time with its estimate put right, and the reset that can be undone with progress shown; (2) "the
  loss and the threshold should start to show much sooner, since we show the accuracy in % anyway;
  waiting a month may look like a failure rather than on purpose".
- The analysis and the simulations (git-ignored, on the owner's machine):
  `research/2026-12-25-building-fit-lowest-water-analysis.md` and
  `research/2026-12-25-w34-early-value-simulation.py`, `…-tuning.py`, `…-house-days.py`, all on
  made-up houses. What one installation showed is told here without its figures.

## Facts

Verified in the code of `qas` eeacfb13 (under `custom_components/vtherm_smart_boiler/`).

**The building values**

1. A fit needs 7 heating days and either an 8 K spread of their outdoor means or a trusted
   threshold; it counts from 21 days, confidence 0.5 and a range of at most ±50 %
   (`core/building.py`, `fit_daily_load`).
2. The loss has no default, so its sensor is `unknown` until it counts. The threshold's default is
   15 °C, and its sensor always has a value (`core/parameters.py`).
3. An early two-value fit can lie far off, its threshold held at the 22 °C bound. It never counts,
   but the page shows it as "measured".
4. A reset forgets the value and sets `fit_since`; the day summaries stay 365 days
   (`coordinator.py`, `async_reset_measured`). Only days summarised under the settings in force
   count (`core/analysis.py`, `analyse`).
5. **Control never reads either value**: no module of control names them (`control.py`,
   `control_config.py`, `mixing_drive.py`, `core/controller.py`, `loop.py`, `limits.py`,
   `off_hold.py`, `outdoor_cutoff.py`), nor does W32's branch add a reader.
6. What reads them, all monitor: the degree-days and gas per degree-day (`core/monitor.py`; a day
   **keeps** its degree-days as counted with that moment's threshold), the day-to-day report, the
   energy signature (`ws_days`), the diagnosis's load check, crossover and sizing, the estimate
   from power, the AI assistants' settings tool (`llm.py`, `_building`), and the page's text on
   degree-days, from the threshold sensor's **state** (`use-view.ts`).
7. All take `effective()`, which asks for confidence 0.5, but one: the outdoor cut-off's hint takes
   the measured threshold with **no** confidence asked (`config_flow.py`, `_async_cutoff_hint`), so
   a value that does not count can reach the user there.
8. Neither sensor has a state class: no long-term statistics, only the recorder's states. Both are
   hidden by default (`sensor.py`).
9. The reset buttons work for any user; "Heat hot water now" refuses a person who is not an
   administrator and lets automations through (`button.py`).

**The minimum flow temperature**

10. With control on, the reference is the lowest water *setting* ±1 K, 20 °C by default for a
    condensing boiler. A curve of slope 0.5 with no shift gives 23.5 °C at 15 °C outdoors, so no
    usual curve counts a burn: "not enough burns" for ever.
11. Where another device sets the water, the reference is the week's lowest setpoint: after a cold
    week it proposes a value that would warm every milder day.
12. The evidence reads the raw history, 8 days long; a kept day holds no burn by water temperature.
13. The estimate takes the load as loss × (room − design outdoor) and leaves the curve's shift out;
    the diagnosis's crossover takes the measured threshold. With a loss of 0.25 kW/K, a threshold of
    15 °C and a lowest power of 3 kW, the crossover is 8 °C outdoors for the one, 3 °C for the other.
14. After a change of the settings key, days are read again 28 days back at most, and only as far as
    the recorder reaches; older ones stop counting, for the heat loss too (fact 4).

**The literature**

15. Heating limits run from 10 °C (a passive house) through 12 and 15 °C to 18.3 °C (heating all
    year): Loga (2004), Tab. 1–2. The Swiss, German and British degree-days use 12, 15 and 15.5 °C.
16. Seven days give ±33 % on a heat loss, 21 days 15–28 % (Loughborough for BEIS, 2022, p. 92).
17. Weighing what is known beforehand together with the days is a published way (Smertinas et al.
    2025, a Bayesian energy signature; preprint). Days that follow each other are alike (Annex 58).
18. The outdoor temperature above which the boiler's lowest power covers the house is the house's
    balance point less that power over its loss (Liu 2002, NISTIR 6913, p. 19): the diagnosis's
    formula. `research/2026-09-27-q3-4-lowest-water-temperature-rule.md` defines the estimate as the
    curve's water at that crossover; it found no published closed formula.

**Assumed:** the heat of a day scatters about 15 %; no one builds on the loss sensor being
`unknown`; the curve just keeps the rooms warm (W53-4).

## Settled: the early values (A)

**The method**, one pure function, `early_building`, from the third heating day on:

- Every threshold between 5 and 22 °C is tried, each with the loss that fits the days best through
  it. Each is weighed by how likely it is beforehand (a normal curve around 15 °C with 2.5 K, so
  95 % between 10 and 20 °C, fact 15; around the threshold in use with 2 K once that counts) and by
  how well the days fit it.
- The scatter starts from 4 imagined days of 15 % and gives way to the real ones; days that follow
  each other count for less (a correlation of 0.5 until 10 days can tell it).
- The value shown is the middle of what is left; the range its 2.5–97.5 % part, never narrower than
  ±15 %. Its days are the fit's: complete, colder than the threshold in use, with heat, not held by
  the cut-off, begun after the loss's reset.

The rule that a fit never goes through a merely assumed threshold (P-32) stays for the value that
counts. Here that error is in the range. The simpler way, the loss through 15 °C with ±3 K, was
tried: where the true threshold is 12 or 18 °C its range holds the truth **less** often as days
come (about 85 % of runs at 3 days, 60 % at 21). The rule above lets the days narrow the threshold.
On `sim/house_days.py`, days scattered by 10–20 %, 200 runs each, 2–4 °C outdoors:

| Heating days | Range, middle run | Truth inside, thresholds 12 to 18 °C | at 10 °C | A value shown |
|---|---|---|---|---|
| 3 | ±62–70 % | 99–100 % | 86 % | 76–86 % of runs |
| 5 | ±56–61 % | 98–100 % | 89 % | 92–97 % |
| 9 | ±45–53 % | 99–100 % | 90 % | 98–100 % |
| 14 | ±32–40 % | 96–100 % | 90 % | all |
| 21 | ±25–34 % | 96–100 % | 94 % | all |

Its limit, said openly: where a house's days scatter by 25 %, the range holds the truth in 75–82 % of
runs for a threshold of 10 °C, also at 21 days, in 82–92 % for 18 °C and in 91–96 % for 12 °C. A wider start
(3 K) gains some 5 to 15 points at the ends, and shows ±80 % at 3 days in place of ±63 %.

**What is shown when.**

| State | Loss sensor | Heating threshold sensor |
|---|---|---|
| 0–2 heating days, or a range of ±100 % or wider | `unknown`, with progress | 15.0 °C, source `default`, with progress |
| From 3 heating days | the early value, source `early`, ±% | the state 15.0 °C, still in use, and beside it the days' own: "so far about 16 °C, ±4 °C" |
| Today's conditions met (fact 1) | today's fitted value, as now | today's fitted value, as now |

- **No value from one or two days**: nothing tells the house from one odd day. A mild week waits
  longer by itself, its range being wider (in a mild autumn 27 % of runs show at 3 days, 68 % at 5).
- **The hand-over needs no rule of its own.** The early value draws towards the fit as days come.
  Where the fit begins to count, the step is 0–12 % in the middle run (35 % at worst), and the
  fitted value lies inside the early range in 97–100 % of runs.
- **A fit that does not count is no longer shown on the page** (fact 3), so none held at a bound is;
  the attributes `measured`, `measured_confidence` and `measured_range` stay.
- **The threshold's early value stands beside the one in use,** from the same day as the loss's. The
  sensor's state **is** the base of the degree-days (fact 6), so another number there would be
  untrue: it stays 15 °C, "assumed", and the page shows under it where the days point and how
  closely. The accuracy is in °C, as a share of a temperature in °C means nothing. In the first
  days it says little (about 10 K wide at 3 days, 6 K at 21), and the page says that it rests
  mostly on what is usual for houses until the range is under 8 K wide.
- **In the sensor's state, not only in an attribute**: the owner wants the sensor not to look
  broken, and no statistics are touched (fact 8). An automation that took any number as final must
  look at `source`; the changelog and the guide say so.

**New attributes** of both while the value does not count: `heating_days`, `heating_days_needed`
(21), `outdoor_spread`, `outdoor_spread_needed` (8 K) and `waits_for` (`days`, `spread` or
`accuracy`); of the loss, `accuracy` (±%, the wider side) and `likely_range` (kW/K); of the
threshold, `early` (°C, the middle), `accuracy` (±°C, the wider side) and `likely_range` (°C). Units follow Home Assistant (`attribute_units`), and what moves with
each analysis stays out of the recorder. The early values are not stored: the first analysis after a
start works them out from the kept days.

### ✅ W34-D1 May the early value decide anything? (B) — (a), shown only

- **The problem:** the diagnosis, the degree-days, the estimate from power and the cut-off's hint
  wait for a value that counts. The early one could serve them sooner.
- **Options:** (a) shown only: it decides nothing until today's conditions are met (21 days,
  confidence 0.5, ±50 %); (b) it feeds the diagnosis, marked provisional; (c) it feeds everything.
- **Recommendation: (a).** Published trials put the bar at three weeks (fact 16). Under (b) or (c)
  the diagnosis could blame the boiler's size on five days and take it back, and the degree-days
  kept with each day would mix two bases for a year. Control reads neither value in any option.

How (a) is kept true: the early values travel apart (`Analysis.early`), never in `ParameterSet`, so
nothing that asks for a parameter can get one. A test names their only readers: the coordinator, the
sensors and the assistants' tool. The cut-off's hint (fact 7) will ask for a value that counts.

## Settled: the reset and its undo (C)

- **Undo makes the earlier days count again.** A reset now keeps beside its moment an earlier
  reset's moment, if one was in force. The undo puts that back (or none) and starts an analysis,
  which fits every day that counts, within seconds. The forgotten value itself is not kept: fitted
  under settings changed since, it would feed the diagnosis with a figure the days no longer give.
- **A second reset** before a value has counted moves the moment and keeps the first one's record,
  so a double press loses nothing. After one has counted, it makes a new record.
- **How long:** a year, as long as a day from before the reset is kept. Many days since do not
  matter: they only better the refit, unless the house changed. A reset made by an earlier version
  can be undone too, while an earlier usable day exists. The text gives the number
  of earlier days that would count again; days kept under other settings do not (fact 4).
- **By two more buttons**, `restore_loss_coefficient` and `restore_heating_threshold`, each value
  apart, configuration entities like the resets, unavailable while there is nothing to undo.

**The confirmation, loss:** "The measured heat loss is set aside, and only days from now on count. A
first, rough value comes back after 3 heating days at the earliest; one that counts after 3 weeks of
heating at the earliest, often later.
Until then the diagnosis cannot check the mild days. Nothing changes in control or in the
settings. You can undo this for a year." **Threshold:** the same, and "until
then 15 °C is used, also for the degree-days". **Undo:** "The {n} earlier heating days count
again, with the {m} since {date}. Do not undo it if the house has changed since: insulation,
windows, an extension."

**The journal:** two kinds, `building_reset` and `building_restored`: when, which value, what it was,
and who, a person or an automation. The entry keeps the user's ID, not a name; the page's command
gives the name to administrators only; the assistants and the diagnostics download get no ID.

### ✅ W34-D2 Who may reset and undo — (a), administrators and automations

- **The problem:** any user of Home Assistant can press the reset entities today, and one press
  costs weeks. The page already asks an administrator only.
- **Options:** (a) administrators and automations only, as "Heat hot water now"; (b) as today, since
  a reset can now be undone.
- **Recommendation: (a)**, for all four buttons: one rule for every such button, already in the code.

## Settled: the minimum flow temperature (D)

**W53-1 The evidence by water bands.** Which burns count stays as today: complete, heating, heat
called throughout, no hot water, ended on temperature, a calling room's valve at least half open,
and W32's rule on whose water it was. New is where a burn goes: a 2 K band of its setpoint at its
start (30–32 °C and so on, 10 to 90). Each day keeps, per band, the burns counted and those short
(`DaySummary.water_bands`), in two lists: the main curve's burns, and those of the hours another
device held the boiler (W32's `MAIN_GROUP` and `DEVICE_WATER`). In a house with one water both hold
the same.

**W53-2 What is judged.**

- The coldest band with at least 20 burns. At most half of them short: **good enough**.
- More than half short, and a warmer band with at least 20 burns that is not: the **suggestion** is
  one step, the judged band's upper edge (30–32 °C short: 32 °C), never above 50 °C nor closer than
  2 K below the lowest cap; where that leaves nothing, nothing is proposed, as today. One step only,
  as today's +2 K: warm bands come from cold weather, when burns are long anyway, so the good band's
  own temperature would be a floor far too high on mild days. The next step needs new evidence.
- Every band with enough burns mostly short, also where there is only one: **no value**, a new state
  `short_everywhere`. Nothing seen says warmer water would help; the cause may be the rooms' control
  or too large a boiler. Today's +2 K would be a guess. The page points to the diagnosis's breaks.
- No band with 20 burns: `no_data`, with the fullest band's count.
- With control on, bands that lie whole below the lowest water set are left out: that water cannot
  come again. After a change of that setting (its moment is stored) only the days begun since count,
  in every band: older burns at that water came in other weather, and would call a raise good that
  nothing has tried yet, or ask for the next step at once.

**W53-3 How long.** The last 28 days, the diagnosis's window. Where the **plugin** sets the water, a
band short of 20 burns may take days up to 180 back (a winter half-year), so autumn's mild weather
still speaks in January. Where a **device** sets it, 28 days only: the plugin cannot know that the
user raised it there. The suggestion may stay up to 28 days after, and the guide says so.

What it cannot tell: cold bands come in mild weather, when fewer rooms call. The filters take out
closed valves and calls that ended; the guide says longer burns are likely, fewer starts not certain.

**The entity and the issue** keep their keys, so the history and the user's "Ignore" hold. The
issue's text stays; its reference reads as the band ("30–32 °C"), its days are the days used.
`short_everywhere` drops the issue, as "good enough" does. New attributes: `bands`,
`band_burns_needed` and `reference_to`; `reference` is the judged band's lower edge.

**Settings, stored days, downgrade.**

- The settings key does **not** change: a new one would take the kept days from the heat loss
  (fact 14). A kept day still in the 8-day history gets its bands added, nothing else of it changed;
  an older one has none and says nothing here. A day read again from the recorder gets its bands as
  any day does, where the setpoint and, with more than one water, whose water it was are still
  known; a burn without either is not counted. Days under other settings leave their bands out too.
  The rooms now shape one stored field without being in the key: the comment there is put right.
- Bands that cannot be true are read as none and the **day is kept**, as the heat loss rests on it.
  Checked: even edges 10–90, whole numbers, 0 ≤ short ≤ counted ≤ 1,440, no band twice.
- An earlier version ignores the bands and the reset's record and drops both at its next save; an
  old reset can then still be undone, back to every day. `fit_since` keeps its form, so an earlier
  version still honours a reset. A record whose moment is not `fit_since`'s own is ignored.

**W53-4 One estimate from power (E):** the curve's own water, its shift included, at the outdoor
temperature where the house needs the boiler's lowest power,
`curve.flow(model.outdoor_at_load(lowest power))`, with the diagnosis's own model of the house
(`trusted_load_model`: both values must count).

- Why: it is Q3.4's definition, "the curve's flow at the crossover", with the measured crossover in
  place of the assumed one. The user finds it as one point on the curve's drawing, at the outdoor
  temperature the diagnosis names. One house, one crossover.
- An example, slope 1.0, shift +5, fact 13's house: 34.3 °C today, 44.2 °C then, at 3 °C outdoors.
- **Assumed, and said:** the curve just keeps the rooms warm there, with the valves open. Where the
  curve is warmer than needed the true value is lower (38.6 °C in the example, were the curve right
  on the coldest day); where it is too cold, or valves are closed, it is higher, by 10 K or more
  with half of them closed (Q3.4). So it is no bound either way: it is worded "about, if the curve
  just keeps the rooms warm with the valves open", with its outdoor temperature (a new attribute
  `estimate_outdoor`), and never becomes the suggestion.
- The gaps stay; "design load" now needs both building values, and its text says so. "Not below the
  design load" is a crossover at or below the curve's design outdoor temperature. The boiler's
  sizing keeps its design load: a design day counts no gains, and it is no crossover.

## Settled: what the page says (F)

| Situation | Status page |
|---|---|
| Loss, under 3 days | "—", "1 of 3 heating days for a first value; it counts from 21" |
| Loss, early | the value, chip **Early**, "likely 0.10–0.40 (±60 %) · 5 of 21 heating days · outdoors 6 of 8 K apart · shown only, nothing uses it yet" |
| Loss, 3 days or more, range still ±100 % or wider | "—", "5 heating days so far; the weather was too mild or too even for a first value" |
| Enough days, not counted | the same, and "the days still scatter too much" or "colder or milder days are needed" |
| Threshold | "15 °C", chip **Assumed**, the days; from 3 of them "so far about 16 °C, ±4 °C", with "mostly what is usual for houses, few days yet" while the range is 8 K wide or more |
| A reset in force | "Reset on {date}", and **Undo the reset** beside **Reset** |
| Minimum flow, good enough | "No change needed" in the value's place: "At the coldest water seen often enough, 30–32 °C, most burns are long enough" |
| Too few burns | "Counting": "12 of 20 burns at 30–32 °C" |
| Short everywhere | "No value to propose": "The boiler stops early at every water temperature seen often enough. See the breaks in the diagnosis." |

The minimum-flow sensor's state stays `unknown` there: a temperature sensor takes no text. The reset
works also while only an early value is shown. With a value that counts, the page is as today.

## Steps

Tests are written beside the code, from this plan; no writer runs a set of checks.

1. ✅ **W34.1** `core/building.py`, `core/analysis.py`: `early_building` with its range, days, spread
   and `waits_for`; `Analysis.early`, by each value's own `fit_since`.
2. ✅ **W34.2** `coordinator.py`, `button.py`, both `journal.py`, `diagnostics.py`: the reset's record,
   the undo, the buttons' rule, the journal's kinds. An analysis' early value is taken only where
   `fit_since` is still the one it started with, as the fit's is; a reset clears the shown one.
3. ✅ **W34.3** `sensor.py`, `llm.py`, `websocket_api.py`, `config_flow.py` (the hint): states,
   attributes, translation keys; the assistants' tool tells the early loss apart, "not used yet".
4. ✅ **W34.4** The page: `status.ts`, `status-view.ts`, `journal.ts`; built.
5. ✅ **W53.1** `core/lowest_water.py`, `core/daily.py`, `core/analysis.py`: the bands per day, the
   judgement over days, the estimate from the load model.
6. ✅ **W53.2** `coordinator.py`, `sensor.py`, `llm.py`: both lists with W32's waters, the bands added
   to the history's kept days (once the history is read back whole), the issue's placeholders.
7. ✅ **W53.3** The page's card.

After step 4, and again after 7: the code critic, the docs with their critic, the small local tests
once, the pull request.

## Tests

**Positive**

- `early_building` on `sim/house_days.py`, the table's houses: the truth inside in at least 95 % of
  runs (85 % at 10 °C), the middle range narrower at each step; where the fit counts, it lies inside
  in at least 95 %.
- The loss `unknown` at 2 heating days, early at 3, `measured` with today's own figures once it
  counts. A house whose values count shows no other figure than before.
- A reset, then the undo: `fit_since` as before, and the analysis it starts gives the value,
  confidence and range from before; the journal has both. With the settings changed in between, the
  undo gives only what the days under the new settings give, never the old value.
- The threshold's early value and its ±°C from 3 days, the state and the degree-days still at 15 °C.
- Bands: 25 short of 30 at 30–32 °C and 5 of 30 at 34–36 °C propose 32 °C, not 34; good only at
  44–46 °C proposes 32 °C too. After the raise to 32 °C, 30 long burns at 32–34 °C from before it
  give `no_data`, not `good_enough`. A day read back from the recorder has its bands. The default setting of
  20 °C with a usual curve now counts burns: the fault itself. A cold week on a device, short at
  38–40 °C alone, gives `short_everywhere`, not 40 °C. Twelve burns in 28 days and 15 before them:
  judged with control on, `no_data` on a device.
- The estimate equals the curve at the diagnosis's crossover, for shifts of −5, 0 and +10 K.

**Negative, at each boundary.** Each asserts that `ParameterSet` holds no early value, that the
diagnosis, the degree-days and the hint are the same with and without it, and that every command to
the boiler and the lowest-water setting are unchanged:

- **Days:** outdoor mean or heat NaN, infinite, negative or missing; all at one temperature; heat
  that falls with the cold; one huge day; only days warmer than the threshold; a gap of weeks; days
  of 23 and 25 hours; days the cut-off held. No crash, no NaN, no value or a wide one.
- **Clock set back:** a reset in the future, days ahead of now: it counts from now, the undo works.
- **Stored fields:** the reset's record absent, not a mapping, of a parameter that cannot be reset,
  its earlier moment NaN, a text or in the future, its own moment not `fit_since`'s: ignored with one log line.
  Bands absent, not a list, with edges odd, twice or out of range, short above counted, a negative
  or infinite count: none, the day and the loss kept.
- **Races:** a reset during an analysis (neither its fit nor its early value taken); an undo during
  one; two resets in a row; an undo with no reset and a second undo (refused in the user's language,
  nothing changed or journaled); a stop during either.
- **Users:** not an administrator, since deleted, an automation, on all four buttons; no ID in the
  assistants' answers or the diagnostics download.
- **Water:** the setpoint missing or NaN at a burn's start; 19, 20 and 21 burns; a share of exactly
  one half; a setpoint on an edge (32.0 goes up); caps below the good band; the lowest water inside
  a band; control switched during a day; two waters, with a burn of the other circuit or of no known
  water (never counted); the read-back as the only source with control off.
- **Estimate:** no power, no curve, one value not counting, a crossover below the design outdoor
  temperature or above the room's, a boiler that does not condense: a named gap or the curve's water.
- **Versions:** the days and store of 0.2.8; this version's store read by 0.2.8's reader and back.
- **Page:** each row of (F); attributes missing or of another type; °F; a user who is not an
  administrator has no working button; EN and PL.

Existing tests that hold the old reference, +2 K or the old estimate change with W53, each named in
its pull request.

## J4 impact

By the code of `devenv/j4/*.py`, no scenario presses a reset, waits 3 heating days or counts burns by
water band: none brings these situations about, and the core and integration tests cover them. To
repeat, as each reads something changed: **T1** (°F: the threshold and minimum-flow sensors), **P2**
(the page's commands: a day gains a field) and **DB1** (the plugin's views in the VTherm Dashboard).

## Documents to change

In English and Polish: the user guide (4.1 on the heat loss, the Status page, 12.12, the entity
table, reading `source` in an automation), `technical.md`, the scope (§7 on the lowest water; the
fixed values: 3 days, 15 ± 2.5 K, 4 days of 15 %, 2 K bands, 28 and 180 days), `references.md` (W34,
W53) and `literature.md` (new uses of Loga, Smertinas and Liu). The changelog: **Changed**, **Fixed**
(the sensor that never had a value) and **Diagnostics**. Translations: the source `early`, the
attributes and codes, `short_everywhere`, the "design load" gap, two buttons, the refusals, the
journal's kinds, the texts of (F) and the confirmations.

## Risks

- A wide early figure is taken for a measurement: the chip, the ±% and "nothing uses it yet" stand
  beside it on the page; the entity alone has only its attributes.
- The new estimate is often warmer than today's, and a user may enter it: hence its condition in the
  wording, its outdoor temperature, and the burns' own evidence above it.
- An undo after the house was changed mixes two houses: the confirmation says so.

## Out of scope

Any use of either value by control; applying the suggestion by itself (W13); a threshold entered by
hand; a loss from gas bills; a judgement of each other circuit's water (W32, CH2); the figures kept a
year for the advisor (W20).
