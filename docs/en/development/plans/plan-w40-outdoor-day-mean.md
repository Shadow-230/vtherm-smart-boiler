# Plan W40 — A rejected outdoor sensor must not come back into the heating curve

Status: where this item stands is on [the board](../plan.md).

Plainly: when the plugin has found the outdoor sensor stuck, or reading too warm, it leaves the
sensor out of the heating curve. But if the weather entity is then lost for over an hour, the
"last day's average" that stands in is mostly that same bad sensor's readings. And after up to a
day without the weather, the check can forget its verdict and hand the bad sensor straight back.
Both can leave the house cold, unattended. This plan settles what the curve follows instead.

## Start here

W40-D1 to W40-D4 are settled ("Decisions", below). The owner gave the word to build it on
2026-12-21, and every step is done. The item is aimed at the next release (the owner, 2026-12-21;
[`plan-0.3.md`](plan-0.3.md), "Releases after 0.2.5" and group G). The session that corrected the
documents does not build it.

## Where this comes from

- Finding **W-1** of the documents' check of 2026-12-21: `research/2026-12-21-dc6-checks.md`,
  section 4.5 ("Finding W-1") and section 9.
- `plan-dr-docs-second-correction.md` (done and merged), **DR-D11**, decided (a) by the owner on
  2026-12-21: W-1 gets its own work item on the control path. Plan DR's interim clauses are in the
  scope (§7) and the user guide, in English and Polish, naming both known faults — the day's mean
  and the lapsing verdict; this item's pull request takes them out (W40.6).
- The owner, 2026-12-21: first had this plan written at once (DR-D11 (a)), then put the item into
  the plan for the next release. The owner approves the plan (🔒) before any code is written.
- The plan's critique of 2026-12-21 (twelve points), taken after each was checked in the code:
  W40-D2 keeps decision 12's colder-wins rule, the stuck kind ends by the history's band, the
  weather entity changed is a sub-question, W40-D4 offers the control store's short scenario.
- The planner's raw notes: `research/2026-12-21-w40-outdoor-day-mean-notes.md` (git-ignored).

## Facts

Verified on `qas` f4e5e100 by reading the code (file:line, paths under
`custom_components/vtherm_smart_boiler/`). Nothing here was reproduced by a test.

### The path into the curve

1. **Control's inputs** (`control.py:4224-4234`). The weather entity counts only while fresh by
   its own automatic age limit (`weather_max_age`, 3 to 12 h once earned, `coordinator.py:552-555`,
   `2203-2206`). The check is `getattr(coordinator.analysis, "outdoor", None)` — the last
   analysis' verdict, **not aged** (`control.py:4231`). Then `sensor = curve_sensor(check,
   fresh_sensor, weather)` and `day = _outdoor_day_mean(now)` only where `sensor` and `weather`
   are both `None` (`:4233-4234`).
2. **`curve_sensor`** (`core/signal_check.py:543-561`): no check, or no reading → the reading as
   it is (`:552-553`); STUCK → `None`; DEVIATES → the sensor only where it reads at or below the
   weather entity, or, without a weather reading, where the check's mean difference is below 0;
   every other verdict — OK, FOLLOWS_WEATHER, **UNKNOWN** — → the sensor (`:561`).
3. **"Rejected" for the cut-off** is `fresh_sensor is not None and sensor is None`
   (`control.py:4241`): a sensor found stuck that has no reading right now is not "rejected"
   there.
4. **The hold and the stand-ins** (`core/curve.py:202-207`, `233`, `241-242`, `294-333`): without
   either reading, the last effective value holds for `DEFAULT_HOLD_S` (1 h, inclusive); then
   `day_mean` stands in as source `average_24h`, **held until a reading returns** (`:319-321`);
   with too little recorded, source `cold_day` and no value (`:325-326`).
5. **`_outdoor_day_mean`** (`control.py:4297-4313`) is asked only after the hold; it returns
   `None` while an `average_24h` is held. It reads `history.outdoor()` over the 24 h that end at
   `OutdoorState.updated_at` (the last reading the curve took). **`day_mean`**
   (`core/curve.py:245-258`): time-weighted mean of the known values; `None` under 6 h known.
6. **`History.outdoor()`** (`core/history.py:135-148`) gives the sensor's recorded value wherever
   it is known and the weather's only where it is not. The history records the sensor's reading
   and the weather's as they come (`coordinator.py:2077`, `2087`), whatever the check found.
   **Nothing in the history marks a verdict**; the two series stay apart
   (`History.signals[OUTDOOR]`, `History.weather`), so a mean can be taken from either. The
   history reaches 8 days (`const.py:134`) and is kept across a restart (its hourly copy plus the
   recorder since, `coordinator.py:1299-1318`; `core/history_store.py:52` keeps the weather).
7. **After the stand-ins** (`core/controller.py:707-712`, `1092-1100`, `1024-1031`): with no
   effective value, the water is the curve at its design point, −15 °C (`fallback_setpoint`), while
   a room asks; the hard minimum while none asks; control's mode is `fallback`. A mixed circuit
   reads the same effective value (`:1470`).
8. **Kept across a restart** (`control.py:767-800`, I12.22): the curve's `OutdoorState`, its
   source included. An `average_24h` taken before a restart is held after it until a reading
   returns.

So, confirmed: the sensor rejected (stuck, or deviating warm), the weather entity without a fresh
reading past the hour → the day's mean is the rejected sensor's own readings (fact 6), held for as
long as the weather stays lost (fact 4). Also where the stuck sensor has no reading at that moment
(fact 3): the mean is the same.

### Can the verdict lapse while the sensor stays bad (point 2)

9. **The check needs the weather's history.** It runs every 300 s (`const.py:132`,
   `coordinator.py:933-936`) on the last 24 h (`core/analysis.py:369-372`). UNKNOWN under 2 h of
   overlap (`core/signal_check.py:493-494`). STUCK needs the weather values recorded over the
   sensor's flat tail to span at least 3 K (`:509-540`, P-26). An unavailable weather entity is
   recorded as no value; a stale one keeps its last number in the history.
10. **Yes, it lapses.** (a) Weather unavailable: STUCK ends as soon as the weather values left in
    the 24-h window span under 3 K — on a steady day within hours — and at the latest when the
    overlap falls under 2 h, about 22 h after the loss; the verdict is then OK, DEVIATES or
    UNKNOWN. (b) Weather stale (its number frozen): the frozen value still counts as known, so
    once its last move leaves the window STUCK ends and the sensor is judged OK wherever it is
    within 6 K. (c) DEVIATES turns UNKNOWN about 22 h after the loss; against a frozen weather it
    may turn OK. (d) After a restart or a reload, `coordinator.analysis` is `None`
    (`coordinator.py:678`) until the first analysis, which runs only after the history's restore,
    the recorder's read since the copy, and the day summaries read from the recorder
    (`_async_fill_days`, up to a year a week at a time; `:1299-1318`, `1419-1425`). In every case
    `curve_sensor` then hands the **raw sensor straight to the curve** (fact 2), as source
    `sensor`, with no mean in between.
10a. **An analysis that keeps failing** leaves its last results in force (`coordinator.py:3771`,
    "the monitor keeps its last results"), and control reads the verdict unaged (fact 1): a
    rejection then stands for good — the cautious direction. The monitor failing is a blocker that
    hands control back (`control.py:3204`) in any case.
10b. **The history keeps a temperature only once it moves 0.1 K** from the last value kept
    (`core/signals.py:72-80` `HISTORY_BAND`, `core/series.py:72-80` `append_beyond`, applied at
    `coordinator.py:2078`). A sensor wobbling under 0.1 K is flat for the check. `OutdoorCheck`
    (`core/signal_check.py:432-436`) carries no stuck value and no tail start.
11. **The cut-off then compares the bad sensor** (`core/outdoor_cutoff.py:85-86`, `237-255`): its
    source is `sensor`. Its rule 4 lets go only where the sensor has sent no report for 6 h
    (`FROZEN_S`, `:77`); a sensor that keeps reporting its stuck value is compared. A sensor stuck
    above the threshold (20 °C by default) would then hold heating off.
12. A fresh weather entity that moves under 3 K in a day also never finds a stuck sensor stuck
    (fact 9): P-26's own limit, older than W-1. The plan's W40-D2 (a) closes it where the stuck
    verdict was once reached; finding one never reached is out of scope.

### Who else reads the same values (point 6)

13. **`history.outdoor()`'s other readers** — the analyses, not control: `core/analysis.py:360-366`
    (the weather alone where STUCK, PB-20), `core/monitor.py:314` and `core/breaks.py:408` (given
    that series), `core/daily.py:539-553` (P-86, per day). Not affected as long as
    `History.outdoor()` stays as it is; this plan does not change it.
14. **`day_mean` and `_outdoor_day_mean`** have one caller each: control (`control.py:4234`,
    `4313`).
15. **The outdoor cut-off** never uses the day's mean (`core/outdoor_cutoff.py:28-33`, rule 6:
    `average_24h` and `cold_day` are not compared). Affected only through the lapse (fact 11).
16. **Frost protection** is VT's (`core/controller.py:43`, `61`): the plugin has none that reads the
    outdoor value. Not affected.
17. **Mixed circuits** take the curve's effective value (fact 7): affected exactly as the curve.
18. **The comfort correction's rule 5** reads the live sensor or weather (`core/controller.py:1569-1571`),
    never the mean; and the correction is not offered (I22). Not affected.

### What the user is told today (point 5)

19. **A repair issue** (warning), `outdoor_lost_held`, `_average_24h` or `_cold_day`, once a
    stand-in has served 15 minutes while control holds the boiler (`control.py:495-497`,
    `3364-3420`). Its text says "Neither the outdoor sensor nor the weather entity gives a
    temperature" (`translations/en.json:3883-3894`) — **not true when the sensor reads but is left
    out**, and it calls the mean "the average of the last 24 hours", not saying whose.
20. **The alarm `outdoor_sensor_suspect`**, "Control: outdoor sensor left out"
    (`control.py:3203`, `4320-4324`; `en.json:3061-3062`): from the check aged to 1 h
    (`coordinator.py:2838-2845`, `core/alarms.py:47`), on for STUCK and for **any** DEVIATES — also a
    colder one the curve uses — and off once the check lapses (fact 10). Control's own rejection
    (fact 1) is not aged: the two can disagree.
21. The hidden binary sensor "Outdoor sensor problem" (`binary_sensor.py:363-389`) and the journal's
    finding (`journal.py:113-119`) follow the same aged check.

### The simulator (for J4)

22. The simulator's weather entity reads the outdoor sensor plus 0.5 K
    (`sim/custom_components/boiler_sim/weather.py:17`, `44`); no service holds the sensor still
    while the weather moves, or parts them by 6 K. `j4_faults.restart_with_stores` can replace the
    history's copy (`sim/custom_components/j4_faults/__init__.py:44-53`, `199-213`).

### The literature

23. The makers on an outdoor sensor's fault take a fixed stand-in at once — 0 °C (Viessmann,
    Danfoss ECL, tekmar, Siemens RVL470), the design minimum (Buderus Logamatic, Remeha) — and
    Stiebel Eltron's EAC 5 its stored daily value with the sensor and the forecast lost
    ([literature](../../specification/literature.md), lines 340-352, 612-619). None keeps using a
    sensor it has found faulty. No heating source says when a "stuck" finding may end; the U.S.
    standard for sea temperature sensors does (W40-D2, "Settled"). This plan sets no new value:
    the hour, the 24 h, the 6 h and −15 °C stay.

### Assumed

- How long the first analysis takes after a start (fact 10 d): not measured; the restore and the
  recorder's read of up to 8 days, so seconds to minutes.
- That a weather integration that loses the internet turns its entity unavailable, or stops it
  updating; both are covered (fact 10 a, b).

## Decisions

Settled on 2026-12-21 from published sources, by the owner's rule of that day: open questions are
answered from the literature, and the owner is asked only where it is silent. The options stay below
as they were weighed; the owner may overrule any of them. What was read:
`research/2026-12-21-next-release-decisions-literature.md` (git-ignored).

- **W40-D1: (a).** With the sensor and the forecast both lost, Stiebel Eltron's EAC 5 goes on with the
  outdoor value it stores every 24 hours; no maker goes on with a sensor it has found faulty
  (fact 23). So a last-day value, and not the faulty sensor's.
- **W40-D2: (a), with (a1).** U.S. Integrated Ocean Observing System, *Manual for Real-Time Quality
  Control of In-situ Temperature and Salinity Data*, v2.1 (2020), Test 8 "Flat Line Test", p. 19:
  each new reading is flagged while it repeats the ones before it within a tolerance. The finding
  so lasts as long as the value does, ends with the first reading beyond the tolerance, and asks no
  second source. Its flag manual, v1.2 (2020): "not evaluated, not available or unknown" is a flag
  apart from "pass", so no verdict is no all-clear. A standard for sea water, used by analogy; the
  0.1 K is the plugin's own band.
- **W40-D3: (a).** ISA-18.2, as Siemens' white paper of 2021 gives it: an alarm asks for a timely
  response, and where none is needed it should not be configured. A sensor reading colder is used, and
  only makes the water warmer.
- **W40-D4: (b).** A matter of how the change is tested, not of what the plugin does; no source
  applies. The scenario is written with the change; a run is still started by the owner only.

### W40-D1 What the day's mean rests on while the sensor is left out

"Left out" here means: the check's last verdict (or W40-D2's kept one) rejects the sensor —
stuck, or deviating with a mean difference above 0 (it has read warmer) — **whether or not it has
a reading right now** (fact 3). The mean is only asked with no fresh weather reading (fact 1),
which is where a deviating verdict decides (W40-D2). Where it is not left out, the mean stays as
today. The first hour is the same in every option: the last effective
value holds (fact 4), which was the weather entity's.

- **(a) Recommended. The weather entity's recorded readings alone.** The same 24 h ending at the
  last good reading, the same 6-h minimum; too little → the cold-day value. *In a house:* the
  curve goes on from the source it was already following, so the water barely moves when the
  weather is lost. After the hour: the weather's last-day mean, held. Long outage: that mean, held
  until a reading returns. Errs as the mean does for any house without a sensor: warmer than a
  cold night, colder than a mild afternoon. With the weather entity for somewhere else, its error
  carries on — as it did while it carried the curve.
- **(b) The merged readings with the stretches when the sensor was rejected left out.** Needs the
  verdicts' times recorded (none are today, fact 6); the 12 h before a stuck sensor is found stuck
  stay in. *In a house:* the mean stays partly the bad sensor's — W-1's error, smaller. Errs to a
  colder house where the sensor is stuck warm.
- **(c) No mean: the cold-day value after the hour.** The curve at −15 °C while a room asks.
  *In a house:* never too little heat; the most gas and the hottest water for as long as the weather
  is lost (days, on an internet outage); rooms without working valves overheat; a condensing boiler
  condenses less. Errs to a warmer house. The most cautious against cold.

Recommendation: (a). It follows the owner's own answer for lost readings (I14.11: the last day's
mean) with a source the plugin has not found wrong; (c) if the owner prefers never to trust a
weather mean after a sensor fault.

### W40-D2 The verdict that lapses (fact 10)

Without this, a fix of the mean alone closes W-1's door, and the bad sensor comes back by another
within a day of a weather outage — into the curve and the cut-off (fact 11).

- **(a) Recommended. Control keeps the rejection until there is evidence the sensor is good.**
  Two kinds, each with its own rule:
  - *Stuck.* Set when the check says STUCK. `check_outdoor` then also gives the tail's value and
    the time its tail began (W40.2; the check has neither today, fact 10b). It ends only on a
    reading 0.1 K or more away from that value — exactly what the history keeps as a change
    (`core/series.py:76-80` skips a move under the band), so the check and the rejection agree and a
    wobble under 0.1 K cannot toggle it. A STUCK verdict whose tail value is already 0.1 K or more
    from the live reading (an analysis older than the sensor's move) does not set it again. While
    kept, the sensor is never used, weather or not (as STUCK today).
  - *Deviating warm.* Set when the check says DEVIATES with a mean difference above 0; ends when
    a check judged with the weather entity fresh (below) gives anything but DEVIATES above 0.
    **It decides only where there is no fresh weather reading.** With one, today's rule stays as
    it is: at each step the colder of the two is used (`curve_sensor`, decision 12) — a sensor
    warmer on average but colder right now is used, as today.
  - "Unknown", "no analysis yet" and a failing analysis never end either kind.
  - "Judged with the weather entity fresh": control passes its own freshness of the weather
    entity (`weather_max_age`, fact 1) into the pure state at the step that takes the new verdict.
    Chosen over a rule from the check's own data because the plugin has one freshness rule for the
    weather (`control.py:4216-4219`, P-41), the same that decides whether the curve takes the
    weather at all; a rule of its own (say, a weather sample in the window's last hours) would be a
    second one, and an hourly source would trip it. Its limit: a weather entity frozen but not yet
    past its limit (3–12 h) counts as fresh, as it does for the curve itself today.
  - Kept with control's state across a restart and a reload, its time clamped to now where it lies
    in the future (PB-28, as `core/curve.py:317-318` does); an unreadable stored one dropped with a log
    line (the first analysis judges again).
  - The outdoor sensor's entity changed in the settings, or the weather entity removed: dropped
    (another sensor, or nothing left to check one with: used as today). The weather entity changed
    to another: see the sub-question below.

  *In a house:* a stuck sensor stays out for as long as it is stuck, whatever the weather does; a
  sensor repaired is taken back at its first real change. Errs to the weather entity or the
  stand-ins (more heat) rather than a bad sensor. *The cost:* a sensor that read warm stays out,
  whenever the weather is lost, until the weather has been back long enough for the check to judge
  it again (2 h of overlap at least, `MIN_OVERLAP_S`; in practice until its 24-h mean difference is
  within 6 K); and a sound, steady sensor wrongly found stuck (fact 12: only where the weather moved
  3 K while it held one value for 12 h) stays out until its first change of 0.1 K.

  **Sub-question, the weather entity changed to another** (with (a)):
  - *(a1) Recommended.* A stuck rejection is kept: it says nothing about the weather entity, and
    ends by itself at the sensor's first real change. A deviating one is dropped: it was judged
    against the old entity. *In a house:* a stuck sensor stays out across the change; a sensor
    found warm against the old entity is no longer kept out: while the new weather entity reads,
    the colder of the two is used anyway; only if the new one is lost before it has 2 h of
    overlap to judge by does the warm sensor carry the curve.
  - *(a2)* Both dropped. *In a house:* a stuck sensor carries the curve (and the cut-off) again
    for at least 12 h, until the check finds it stuck anew.
- **(b) Only "unknown" and "no analysis yet" keep the last rejection.** Smaller. *In a house:*
  closes the restart's minutes and the 22-h lapse, not a stuck verdict turning OK against a frozen
  or a steady weather (fact 10 a, b): the bad sensor can still come back.
- **(c) Leave it.** *In a house:* within a day of a weather outage — sooner on a steady day — the
  stuck or sun-warmed sensor carries the curve again, and a stuck value above 20 °C can hold
  heating off by the cut-off.

Recommendation: (a), with (a1) for a changed weather entity.

**Added after the code's critique (2026-12-21).** Three rules that (a) left open:

- *The colder one wins over the stand-in too.* A sensor kept as reading warm errs warm, so outside it
  is at least as cold as it shows. (a)'s "more heat rather than a bad sensor" is untrue where the
  weather entity is lost and it then turns colder than the stand-in: the curve would stay at the last
  day's mean, for days, with the sensor showing frost. So with no weather reading the curve takes the
  colder of the stand-in (the held value, or the day's mean) and that sensor's fresh reading: decision
  12's rule, as with a weather reading. The stand-in itself is kept apart: once the sensor reads
  warmer again, the curve is back on it. The source stays the stand-in's, and so does the repair
  issue. On the day's mean the cut-off keeps to `no_live_reading`; in the held hour it compares the
  colder of the two, which can end its hold and never begin one. The cold-day value stays as it is,
  and the stuck kind is never used, as before.
- *A gateway's 0 is no evidence.* An OpenTherm Gateway shows 0 after a reset, and near 0 °C its zero
  rule takes that for a reading. A reading of exactly 0.0 on a gateway path therefore neither ends the
  stuck kind nor counts as a move away from the stuck value; the next other value does.
- *The alarm says why and since when*, in its attributes `reason` (`stuck` before `warm`) and `since`.
  A stored stuck value whose time cannot be read is kept, counted from now: a broken time is no
  evidence that the sensor is good.

### W40-D3 Telling the user

- **(a) Recommended.** The outdoor-lost repair issue (fact 19) gets its own wording while the sensor
  is left out: "the outdoor sensor is left out (stuck / reading too warm) and the weather entity
  gives no temperature; the water follows …", in English and Polish, and the average named as the
  weather entity's under W40-D1 (a). The alarm "outdoor sensor left out" (fact 20) follows
  W40-D2's kept state: on while a stuck or a warm-deviating rejection is kept — also at a step
  where the weather reads and the warm one happens to read colder and is used (no flicker step by
  step) — and not off while W40-D2 keeps it. *In a house:* the notice says what is wrong and what to
  check; the alarm stays on as long as the sensor is distrusted. *The cost:* a sensor that reads
  more than 6 K **colder** than the weather entity no longer raises the alarm (today it does,
  fact 20), as the curve uses it. It still shows as the hidden binary sensor "Outdoor sensor
  problem" (status `deviates`, `binary_sensor.py:363-389`) and as a warning in the journal
  (`journal.py:113-119`), neither of which changes.
- **(a′)** As (a), but the alarm also stays on for a colder-deviating sensor, as today. *In a
  house:* the user meets no change there; the alarm's name ("left out") is untrue for it, as today.
- **(b) The issue's wording only.** The alarm keeps its present meaning, and can be off while the
  sensor is left out.
- **(c) Nothing new.** The issue's text stays wrong in this case.

Recommendation: (a).

### W40-D4 A J4 scenario

No present scenario can bring a rejected sensor about (fact 22; "J4" below).

- **(a) No new scenario.** The change is in pure functions and control's inputs; the in-process
  tests drive the real control with Home Assistant (the steps' tests).
- **(b) Recommended. A short scenario of the restart path, by the control store.**
  `j4_faults.restart_with_stores` replaces the control store as well as the history's copy
  (`sim/custom_components/j4_faults/__init__.py:44-53`, `199-213`); OC4 already seeds the curve's
  outdoor state through it (`devenv/j4/cutoff.py:502-506`). Once W40.3 stores the kept rejection,
  a scenario can: set the simulator's outdoor to 25 °C; fail the weather; restart with a control
  store holding a kept stuck rejection at 25.0 °C and an outdoor state whose last reading is 2 h
  old (as OC4); then check that the curve's source is never `sensor` — before the first analysis
  and after it (the simulator's sensor and weather agree, so the check finds it OK, which ends
  nothing with the weather lost) —, `average_24h` or `cold_day` instead, the cut-off
  `no_live_reading` and heat where VT calls (today's code: the sensor at 25 °C, the cut-off
  holding, no heat); the weather back: source `weather`; the outdoor set to 3 °C: the sensor's
  change ends the rejection, source `sensor`. Minutes, no hour's wait. As found in the code, not
  run: feasible. The day's mean itself cannot be told apart there (the simulator's weather is the
  sensor + 0.5 K, fact 22). *Who writes it:* `devenv/j4/` is in no subagent's paths (the
  agents' table: the coder writes `sim/`, `custom_components/`…, the test writer `tests/`…); the
  main session assigns it.
- **(c) The long scenario** seeding the history's copy with a stuck sensor and a moving weather,
  then waiting the hour. Not proven feasible (the live sensor's first reading must not end the
  tail); over an hour per run. Not recommended.

Recommendation: (b): it is the only check of the restart path and the cut-off in a real Home
Assistant, and cheap.

## Steps

Built by `sb-coder` **on Opus** (the control path) and `sb-test-writer` side by side; then
`sb-docs-writer`. As written for the settled answers; the owner's other word would change W40.1 to
W40.4.

- ✅ **W40.1 — `core/`: what the day's mean reads** (W40-D1). A pure function in `core/curve.py` (or
  beside `day_mean`) that, given the two recorded series and whether the sensor is left out, gives
  the readings the mean rests on: the weather's alone when left out, `History.outdoor()`'s merge
  otherwise. `History.outdoor()` is not changed (fact 13). Tests first.
- ✅ **W40.2 — `core/`: the kept rejection** (W40-D2). `check_outdoor` also returns, for STUCK, the
  tail's value and the time the tail began (`OutdoorCheck` gains two fields, `None` elsewhere). A
  pure state in `core/signal_check.py`: from the previous state, the check's verdict (or none), the
  live sensor reading (°C, or none) and whether control reads the weather entity fresh now, it gives
  the new state — rejected or not, the kind (stuck / warm), the stuck value, since when — by
  W40-D2 (a)'s rules: the stuck kind ends on a reading 0.1 K or more from the stuck value (the
  history's band, `HISTORY_BAND`, one constant, not a copy); a STUCK verdict whose value is already
  that far from the live reading does not set it; the warm kind decides only without a fresh
  weather reading. `curve_sensor` takes the state, so "left out" has one source; with a fresh
  weather reading and no stuck kind, its colder-wins rule is today's, unchanged. Its stored form,
  and a parser that drops an unreadable one (wrong type, unknown kind, NaN or infinite numbers) to
  "not rejected" with a log line, and clamps a time later than now to now (PB-28). Tests first.
- ✅ **W40.3 — The Home Assistant layer.** `control.py` `_inputs` and `_outdoor_day_mean` use
  W40.1-W40.2, the state followed at every control step, control on or off (the cut-off runs with
  control off, `core/controller.py:60`); `sensor_rejected` for the cut-off follows the kept
  rejection (fact 3), so a sensor left out and without a reading is rejected there too. The state
  stored with control's state (`control.py:767-800`), read back at start and through a reload
  (an options save that changes no entity keeps it); dropped where the outdoor sensor's entity
  changed or the weather entity was removed; on a changed weather entity, by W40-D2's sub-question.
  `_outdoor_suspect` follows the kept state (W40-D3 a). The docstrings of `core/outdoor_cutoff.py`
  (rules 3 and 8, `:15-20`, `:35-36`: "where the monitor's check rejected a live sensor" becomes
  "while control keeps the sensor left out"; "Nothing is stored" keeps true of the cut-off's own
  state, the rejection it is given being stored by control) and of `_inputs` and
  `_outdoor_day_mean` brought in line.
- ✅ **W40.4 — Texts** (W40-D3 a). Three new repair-issue texts for the left-out sensor (held, average,
  cold day), `translations/en.json` the source, the Polish in `pl.json` by the docs writer.
- ✅ **W40.5 — Tests** (the test writer, from this plan): below.
- ✅ **W40.6 — Docs** (English and Polish alike):
  - DR's interim clauses, in the scope §7 and the user guide with their Polish twins, now name
    **both** known faults — the day's mean and the lapsing verdict: both taken out, wherever they
    stand when this pull request is made.
  - `docs/en/specification/scope.md` §7, the outdoor paragraph (`:1089-1098`; Polish `:1138` on):
    the rule written — a sensor found stuck stays out until its reading moves 0.1 K; one found
    reading warm stays out, where the weather entity gives no reading, until a check with the
    weather finds it good; with a weather reading the colder of the two is used, as before; while
    it is out and the weather entity is lost past the hour, the mean is the weather entity's
    recorded readings; a restart keeps it. The fallback table row (`:1554`; Polish `:1646`) if it
    needs a word.
  - `scope.md`, the outdoor cut-off's paragraph (`:1003-1008`; Polish `:1049-1052`): "at once where
    the monitor's check found the sensor stuck or reading too warm" → while the plugin keeps the
    sensor left out (also after a restart); "Nothing is stored" stays true of the cut-off's own
    state — the sentence made exact. The guide's twin: "A lost sensor" (`user-guide.md:816-819`;
    Polish `:863`).
  - `docs/en/user-guide/user-guide.md`: the outdoor stand-in paragraph (`:736-750`; Polish from
    `:781`) — one plain sentence on a left-out sensor; the field "Outdoor temperature sensor"
    (`:2969-2972`; Polish `:3086`); the alarm "Control: outdoor sensor left out" in the guide's
    alarm table (`:2635`, Polish twin): when it comes on (W40-D3).
  - The repair issue's description in the guide where it lists the three texts.
  - `literature.md`, "Safety and data quality" (English and Polish): the two manuals of W40-D2, each
    with what is taken from it.
  - `CHANGELOG.md` `[Unreleased]`, **Fixed**, the owner's format, e.g.: "**Outdoor temperature**:
    an outdoor sensor found stuck stays out of the heating curve and the outdoor cut-off until its
    reading moves, also after a restart; one found reading too warm stays out while the weather
    entity gives no reading. If the weather entity is then lost for over an hour, the curve uses the
    weather entity's average of the last day. The alarm "Control: outdoor sensor left out" now comes
    on only while the sensor is left out, no longer for a sensor reading colder than the weather
    entity, which the curve uses; "Outdoor sensor problem" still shows it. Before, that average
    was mostly the faulty sensor's own readings, and after up to a day without the weather the
    sensor could carry the curve again: the house could stay cold. The last value still holds for
    an hour, the average needs 6 hours recorded, and without it the water follows the curve at
    −15 °C, as before. Nothing to do after the update." (For W40-D3 (a′), the alarm's sentence
    goes.)

## Tests

Every test asserts at control's level what is written to the boiler (the setpoint, or heating
off), the curve's `outdoor_source` and reasons, and the cut-off's state; none only a helper's
return. Values are examples, no installation's.

### Core — `tests/core/test_curve.py`, `test_signal_check.py`, `test_controller.py`

- The mean's readings: sensor left out → the weather's mean; not left out → the merge as today;
  left out with the weather covering 6 h exactly → a mean, 5 h 59 min → `None` (cold day); an
  empty weather series → `None`; NaN or infinite values in a series are never averaged.
- `check_outdoor` gives the tail's value and start for STUCK, none otherwise; the start where the
  tail is cut by the window's start.
- The kept rejection, each transition. Stuck kind: STUCK → kept; then UNKNOWN → kept; then OK with
  the sensor unchanged → kept; a reading 0.09 K from the stuck value → kept; 0.1 K → ends at that
  step; a wobble of ±0.05 K over many steps → kept throughout; a STUCK verdict whose value is 0.1 K
  or more from the live reading → not set; the stuck value again after a gap without a reading →
  kept; no reading at all → kept. Warm kind: DEVIATES with a mean difference above 0 → set;
  below 0 → not; at exactly 6 K → not DEVIATES (strictly above, `signal_check.py:504`); OK with the
  weather not fresh → kept; OK, FOLLOWS_WEATHER or DEVIATES below 0 with the weather fresh → ends.
  **Weather fresh, warm kind kept, the sensor colder than the weather now → the sensor is used**
  (decision 12 unchanged); warmer now → the weather. No check and no stored state → not kept (as
  today). Stored form round trip; each wrong stored input dropped; a time later than now → now.
- **The property** (the item's aim), over generated sequences of verdicts, readings and
  weather freshness (fixed seeds with Python's `random`, or `itertools.product` over the
  boundary values; no new package): while the state is kept, the sensor's value never reaches
  `update_outdoor`, the day's mean, `follow_cutoff` or a mixed circuit's target — the curve's
  effective value is never the stuck value unless the weather or the mean equals it; and with a
  fresh weather reading and no stuck kind, the result equals today's `curve_sensor`.
- `decide` at control's level: left out, weather lost, 59 min → `held`, the setpoint as before;
  60 min (inclusive) → still `held`; 61 min → `average_24h` at the weather's mean, the water the
  curve's at that mean; days later → the same, held; the weather back → `weather` at once; the
  sensor's reading changed → `sensor`.

### Home Assistant layer, in process — `tests/integration/test_control.py`, `test_outdoor_cutoff_control.py`

Extend `test_a_stuck_outdoor_sensor_leaves_the_curve` (`:4641`) past the hour, with a history of
a sensor stuck at +10 °C and a weather entity near −5 °C:

- **Stuck sensor**, weather unavailable: after the hour the setpoint is the curve at the weather's
  mean, never at +10 °C; the repair issue's left-out text; the alarm on.
- **Warm-deviating sensor** (+7 K): the same. With the weather fresh and the sensor reading
  colder than it at that step: the setpoint is the curve at the sensor's value, as today, and the
  alarm stays on (no flicker). **Cold-deviating sensor** (−7 K): used, the mean as today, the alarm
  off (W40-D3 a; on for (a′)).
- **At every step of each case above, the setpoint written is never the curve at the stuck value**
  (the property, at control's level), the mixed circuit's target likewise.
- **Weather unavailable, stale (past its limit), absent from Home Assistant, not configured**: each.
  Not configured → no check, the sensor used as today.
- **The weather back**: `weather` at once, the issue gone.
- **The lapse**: the analysis then gives UNKNOWN, then OK with the sensor's value unchanged → the
  curve stays off the sensor; the cut-off never holds on a stuck +25 °C.
- **A wobble**: stuck at +25 °C, the sensor reporting 25.0, 25.05, 24.96 … for hours, the analysis
  finding it stuck at each run: the rejection never ends, the cut-off's state does not change, the
  setpoint does not move with it.
- **Control switched off and on** while the sensor is left out: the cut-off (it runs with control
  off) never compares the sensor; switched on, the first setpoint is not the curve at the stuck
  value.
- **The stuck sensor also without a reading**: the mean is the weather's; the cut-off's
  `sensor_rejected` true.
- **Restart in each state** — weather carrying, held, average held, the stand-in issue up — and a
  reload: before the first analysis the sensor is still left out; after it, as before the restart.
  A control store from before this change (no rejection kept): starts as today.
- **Stored rejection wrong**: a string, a list, an unknown kind, a NaN or infinite value →
  dropped, logged, no crash, the first analysis judges again. A time later than now → counted from
  now, the rejection kept.
- **Settings**: the outdoor sensor's entity changed, the weather entity removed → dropped; the
  weather entity changed → by W40-D2's sub-question (a1: the stuck kind kept, the warm kind
  dropped); an options save that changes no entity (the reload) → kept.
- **Readings**: the sensor `unknown`, `unavailable`, text, NaN, 61 °C, −61 °C → no reading; none
  changes the kept rejection or ends it. The same temperature in another unit (the entity moved
  from °C to °F, 10 °C as 50 °F) → no change, kept. Stuck at 0.3 °C on a gateway path: the
  gateway's 0 is no reading (`units.py:170-172`) → kept; the same 0 on another path is a real
  reading 0.3 K away → ends. The weather's temperature attribute missing, text, NaN, out of range,
  in °F → read as the weather path reads it today.
- **History**: empty (a fresh install), under 6 h of weather, the history's copy lost at restart →
  cold-day value, the cold-day text.
- **A mixed circuit**: its target follows the weather's mean.

### Texts

`tests/test_translations.py`, `tests/test_settings_texts.py` for the three new issue keys.

## J4

No present scenario can bring a check's rejection about: it needs 12 h of a still sensor while
the weather moves 3 K, or 6 K between them over 2 h, and the simulator's weather entity always
reads the sensor plus 0.5 K (fact 22). W40-D4 (b) would bring a kept rejection about through the
control store. Otherwise what covers the change: the in-process tests above.

J4 impact — the scenarios that run through the changed code, to repeat once deployed (checked in
their code):

- **C6** (`devenv/j4/run.py:1802-1923`): both readings lost; `held`, the repair issue, then
  `average_24h` (or `cold_day`) through `_outdoor_day_mean`, and back.
- **T1** (`devenv/j4/run.py:2714`, `2814-2827`): after `restart_with_stores`, no
  `alarm_outdoor_sensor_suspect` and the curve's source `sensor` — through the alarm's new source
  and the restart's start without an analysis.
- **OC4** (`devenv/j4/cutoff.py`, its `OC4`): both readings lost past the hour after a restart with
  a seeded control store; `average_24h` or `cold_day`, the cut-off `no_live_reading`.
- **OC5** (`devenv/j4/cutoff.py`, its `OC5`): the weather standing in for a lost sensor, through
  `_inputs` and the cut-off's `sensor_rejected`.
- With W40-D4 (b), the new scenario.

## What it does not build

- Finding a stuck sensor sooner, or with a weather entity that moves under 3 K a day (fact 12):
  P-26's own rule.
- The analyses' outdoor series (fact 13): they keep their own rule (STUCK → the weather); a
  deviating sensor there is not this item.
- A mean taken before this change and stored (fact 8) stays held after the update until a reading
  returns; a restart with the sensor reading replaces it. Rare: it needs the update in the middle of
  the double fault with the sensor unreadable.
- The weather entity's own trust: a weather entity for somewhere else still carries the curve as
  today.
- The board's row and `references.md`: the main session's.
