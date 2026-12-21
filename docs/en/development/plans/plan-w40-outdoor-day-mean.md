# Plan W40 — A rejected outdoor sensor must not come back into the heating curve

Status: where this item stands is on [the board](../plan.md).

Plainly: when the plugin has found the outdoor sensor stuck, or reading too warm, it leaves the
sensor out of the heating curve. But if the weather entity is then lost for over an hour, the
"last day's average" that stands in is mostly that same bad sensor's readings. And after up to a
day without the weather, the check can forget its verdict and hand the bad sensor straight back.
Both can leave the house cold, unattended. This plan settles what the curve follows instead.

## Start here

W40.1 is the first step; nothing is built before the owner's answers to W40-D1 to W40-D4 (🔒).

## Where this comes from

- Finding **W-1** of the documents' check of 2026-12-21: `research/2026-12-21-dc6-checks.md`,
  section 4.5 ("Finding W-1") and section 9.
- `plan-dr-docs-second-correction.md` (in work beside this item, not yet on `qas`), **DR-D11**, decided
  (a) by the owner on 2026-12-21: W-1 starts at once as its own work item on the control path.
  Where this fix is not merged when DR's documents are ready, DR.4 and DR.28 put one interim
  clause on the fault into the scope (§7) and the user guide, in English and Polish; this item's
  pull request takes that clause out (W40.6).
- The owner, 2026-12-21: start W-1 now, from its plan; the owner approves the plan (🔒) before any
  code is written.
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
    (`coordinator.py:678`) until the first analysis, which runs after the history's restore and
    the recorder's read (`:1299-1318`). In every case `curve_sensor` then hands the **raw sensor
    straight to the curve** (fact 2), as source `sensor`, with no mean in between.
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
    sensor it has found faulty. No source says when a "stuck" finding may end; W40-D2's rule is the
    plugin's own, on the cautious side. This plan sets no new value: the hour, the 24 h, the 6 h
    and −15 °C stay.

### Assumed

- How long the first analysis takes after a start (fact 10 d): not measured; the restore and the
  recorder's read of up to 8 days, so seconds to minutes.
- That a weather integration that loses the internet turns its entity unavailable, or stops it
  updating; both are covered (fact 10 a, b).

## For the owner (🔒)

### W40-D1 What the day's mean rests on while the sensor is left out

"Left out" here means: the check's last verdict (or W40-D2's kept one) rejects the sensor —
stuck, or deviating warm — **whether or not it has a reading right now** (fact 3). Where it is not
left out, the mean stays as today. The first hour is the same in every option: the last effective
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

- **(a) Recommended. Control keeps the rejection until there is evidence the sensor is good.** Set
  when the check rejects the sensor (stuck, or deviating warm as `curve_sensor` judges it). Ends
  only: for stuck, once the sensor's reading has changed from the value it was stuck at; for
  deviating, once a check judged with the weather entity fresh finds it neither stuck nor deviating
  warm. "Unknown" and "no analysis yet" never end it. Kept with control's state across a restart
  and a reload; dropped when the user changes the outdoor sensor or the weather entity, or removes
  the weather entity (then nothing can check the sensor, and it is used as today). *In a house:* a
  stuck sensor stays out for as long as it is stuck, whatever the weather does; a sensor repaired
  is taken back at its first changed reading. Errs to the weather entity or the stand-ins (more
  heat) rather than a bad sensor.
- **(b) Only "unknown" and "no analysis yet" keep the last rejection.** Smaller. *In a house:*
  closes the restart's minutes and the 22-h lapse, not a stuck verdict turning OK against a frozen
  or a steady weather (fact 10 a, b): the bad sensor can still come back.
- **(c) Leave it.** *In a house:* within a day of a weather outage — sooner on a steady day — the
  stuck or sun-warmed sensor carries the curve again, and a stuck value above 20 °C can hold
  heating off by the cut-off.

Recommendation: (a).

### W40-D3 Telling the user

- **(a) Recommended.** The outdoor-lost repair issue (fact 19) gets its own wording while the sensor
  is left out: "the outdoor sensor is left out (stuck / reading too warm) and the weather entity
  gives no temperature; the water follows …", in English and Polish, and the average named as the
  weather entity's under W40-D1 (a). The alarm "outdoor sensor left out" (fact 20) follows
  control's own rejection: on exactly while the curve leaves the sensor out (not for a colder
  deviating one it uses), and not off while W40-D2 keeps the rejection. *In a house:* the notice
  says what is wrong and what to check; the alarm is true.
- **(b) The issue's wording only.** The alarm keeps its present meaning, and can be off while the
  sensor is left out.
- **(c) Nothing new.** The issue's text stays wrong in this case.

Recommendation: (a).

### W40-D4 A J4 scenario

No present scenario can bring a rejected sensor about (fact 22; "J4" below).

- **(a) Recommended. No new scenario.** The change is in pure functions and control's inputs; the
  in-process tests drive the real control with Home Assistant (the steps' tests).
- **(b) A new scenario** that seeds the history's copy with a stuck sensor and a moving weather
  (`j4_faults.restart_with_stores`), sets the simulator to the stuck value, fails the weather, and
  waits the hour. Not proven feasible: the live sensor's first reading must not end the stuck
  tail; over an hour per run.

Recommendation: (a).

## Steps

Built by `sb-coder` **on Opus** (the control path) and `sb-test-writer` side by side; then
`sb-docs-writer`. As written for the recommended answers; another answer changes W40.1 to W40.4.

- **W40.1 — `core/`: what the day's mean reads** (W40-D1). A pure function in `core/curve.py` (or
  beside `day_mean`) that, given the two recorded series and whether the sensor is left out, gives
  the readings the mean rests on: the weather's alone when left out, `History.outdoor()`'s merge
  otherwise. `History.outdoor()` is not changed (fact 13). Tests first.
- **W40.2 — `core/`: the kept rejection** (W40-D2). A pure state in `core/signal_check.py`: from the
  previous state, the check's verdict (or none), the live sensor reading, the weather's freshness,
  gives the new state — rejected or not, why (stuck / warm), the value it was stuck at, since when.
  `curve_sensor` takes it, so "left out" has one source. A verdict from an analysis that ran
  before the sensor's reading changed does not set it again (the analysis lags up to 300 s). Its
  stored form, and a parser that drops
  an unreadable one (wrong type, unknown reason, NaN or infinite numbers, a time in the future)
  to "not rejected", with a log line. Tests first.
- **W40.3 — The Home Assistant layer.** `control.py` `_inputs` and `_outdoor_day_mean` use
  W40.1-W40.2; `sensor_rejected` for the cut-off follows the kept rejection (fact 3), so a sensor
  left out and without a reading is rejected there too. The state stored with control's state
  (`control.py:767-800`), read back at start; dropped where the outdoor sensor's or the weather
  entity's entity changed, or the weather was removed. `_outdoor_suspect` follows the kept
  rejection (W40-D3 a).
- **W40.4 — Texts** (W40-D3 a). Three new repair-issue texts for the left-out sensor (held, average,
  cold day), `translations/en.json` the source, the Polish in `pl.json` by the docs writer.
- **W40.5 — Tests** (the test writer, from this plan): below.
- **W40.6 — Docs** (English and Polish alike):
  - `docs/en/specification/scope.md` §7, the outdoor paragraph (`:1089-1098`; Polish `:1138` on):
    DR's interim clause out where it is merged; the rule written — a sensor found stuck or reading
    warm stays out until its reading changes or a check with the weather finds it good; while it is
    out and the weather entity is lost past the hour, the mean is the weather entity's recorded
    readings; the restart keeps it. The fallback table row (`:1554`; Polish `:1646`) if it needs a
    word.
  - `docs/en/user-guide/user-guide.md`: the outdoor stand-in paragraph (`:736-750`; Polish from
    `:781`) — one plain sentence on a left-out sensor; the field "Outdoor temperature sensor"
    (`:2969-2972`; Polish `:3086`) — DR.28's interim clause out.
  - The repair issue's description in the guide where it lists the three texts.
  - `CHANGELOG.md` `[Unreleased]`, **Fixed**, the owner's format, e.g.: "**Outdoor temperature**:
    when the outdoor sensor is found stuck or reading too warm, it stays out of the heating curve
    until its reading changes or the weather entity shows it is right again, also after a restart.
    If the weather entity is then lost for over an hour, the curve uses the weather entity's
    average of the last day. Before, that average was mostly the faulty sensor's own readings, and
    after up to a day without the weather the sensor could carry the curve again: the house could
    stay cold. Nothing to do after the update."

## Tests

Every test asserts at control's level what is written to the boiler (the setpoint, or heating
off), the curve's `outdoor_source` and reasons, and the cut-off's state; none only a helper's
return. Values are examples, no installation's.

### Core — `tests/core/test_curve.py`, `test_signal_check.py`, `test_controller.py`

- The mean's readings: sensor left out → the weather's mean; not left out → the merge as today;
  left out with the weather covering 6 h exactly → a mean, 5 h 59 min → `None` (cold day); an
  empty weather series → `None`; NaN or infinite values in a series are never averaged.
- The kept rejection, each transition: STUCK → rejected; stuck then UNKNOWN → still rejected; then
  OK with the sensor unchanged → still rejected; the sensor's reading changed → not rejected at
  that step, and the STUCK of the analysis made before that change does not set it again; the
  same value again after a gap without a reading → still rejected. DEVIATES warm
  with the weather fresh → rejected; DEVIATES cold → not; DEVIATES at exactly 6 K → not
  (DEVIATES is strictly above, `signal_check.py:504`); OK judged with the weather stale → still
  rejected; OK with the weather fresh → not. FOLLOWS_WEATHER → not. No check at all and no stored
  state → not (as today). Stored form round trip; each wrong stored input dropped.
- `decide` at control's level: left out, weather lost, 59 min → `held`, the setpoint as before;
  60 min (inclusive) → still `held`; 61 min → `average_24h` at the weather's mean, the water the
  curve's at that mean; days later → the same, held; the weather back → `weather` at once; the
  sensor's reading changed → `sensor`.

### Home Assistant layer, in process — `tests/integration/test_control.py`, `test_outdoor_cutoff_control.py`

Extend `test_a_stuck_outdoor_sensor_leaves_the_curve` (`:4641`) past the hour, with a history of
a sensor stuck at +10 °C and a weather entity near −5 °C:

- **Stuck sensor**, weather unavailable: after the hour the setpoint is the curve at the weather's
  mean, never at +10 °C; the repair issue's left-out text; the alarm on.
- **Warm-deviating sensor** (+7 K): the same. **Cold-deviating sensor** (−7 K): used, the mean as
  today, the alarm off (W40-D3 a).
- **Weather unavailable, stale (past its limit), absent from Home Assistant, not configured**: each.
  Not configured → no check, the sensor used as today.
- **The weather back**: `weather` at once, the issue gone.
- **The lapse**: the analysis then gives UNKNOWN, then OK with the sensor's value unchanged → the
  curve stays off the sensor; the cut-off never holds on a stuck +25 °C.
- **The stuck sensor also without a reading**: the mean is the weather's; the cut-off's
  `sensor_rejected` true.
- **Restart in each state** — weather carrying, held, average held, the stand-in issue up — and a
  reload: before the first analysis the sensor is still left out; after it, as before the restart.
  A control store from before this change (no rejection kept): starts as today.
- **Stored rejection wrong**: a string, a list, an unknown reason, NaN, a time in the future →
  dropped, logged, no crash, the first analysis judges again.
- **Settings**: the outdoor sensor's entity changed, the weather entity changed, the weather
  entity removed → the rejection dropped.
- **Readings**: the sensor `unknown`, `unavailable`, text, NaN, 61 °C, −61 °C, a gateway's 0 →
  no reading; none changes the kept rejection or ends it. The weather's temperature attribute
  missing, text, NaN, out of range, in °F → read as the weather path reads it today.
- **History**: empty (a fresh install), under 6 h of weather, the history's copy lost at restart →
  cold-day value, the cold-day text.
- **A mixed circuit**: its target follows the weather's mean.

### Texts

`tests/test_translations.py`, `tests/test_settings_texts.py` for the three new issue keys.

## J4

No present scenario can bring the changed situation about: a sensor rejected needs 12 h of a still
sensor while the weather moves 3 K, or 6 K between them over 2 h, and the simulator's weather
entity always reads the sensor plus 0.5 K (fact 22). What covers the change: the in-process tests
above, which run the real control in Home Assistant.

The neighbours the change runs through, with the sensor lost rather than rejected — to repeat once
deployed: **OC4** (`devenv/j4/cutoff.py`: both readings lost past the hour after a restart, source
`average_24h` or `cold_day`, through `_outdoor_day_mean`) and **OC5** (the weather standing in for
a lost sensor, through `_inputs`). No J4 file is changed (W40-D4 a).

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
