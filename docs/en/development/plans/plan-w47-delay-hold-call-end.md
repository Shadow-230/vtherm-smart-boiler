# Plan W47 — VT's fresh activation delay in J4, and the hold through it as it is

Status: where this item stands is on [the board](../plan.md).

Plainly: when the burner already burns and VT's central boiler starts to wait its activation
delay, the plugin keeps heating through the wait, so the burner does not stop and start again
(I23). With VT 12.1 and later, VT cancels its wait without a word when the rooms stop calling, and
starts a fresh one when they call again. The plugin then goes on holding, at most VT's delay and
30 seconds from each announcement. The owner decided on 2026-12-22 that **the plugin does not
change**: the hold is bounded, the gain of ending it sooner is small and rare, and the exact
fix needs a signal from VT itself, which comes later. W47 builds two things: the J4 scenarios V6
and R19 learn that a fresh VT delay is VT's normal behaviour (J4's note L69), and the user guide's
bullet on the hold's length says how the hold counts and how long to set VT's delay.

## Start here

Every decision is settled: W47-D1 by the owner on 2026-12-22 ("nothing in the plugin"), W47-D2
and W47-D3 from the house rules (the owner may overrule each). The owner approved the plan on
2026-12-22, as it stands (🔒 passed). W47.1 and W47.2 side by side, then W47.0 and W47.3.

## Where this comes from

- J4 on `qas` efc68e8c (2026-12-22): V6 failed once. The last open valve closed 9 s before the
  end of VT's 120-s delay; VT cancelled its delay, counted anew once a valve opened again, and
  switched on about 20 s after the runner had stopped waiting (`delay_hold` waits
  `DELAY_S + 120` s, `devenv/j4/vt_boiler.py:523`). The plugin heated throughout; of the about
  260 s it held, about 30 s had no valve open. The J4 report's data are on its own branch, not on
  this machine: the timeline and the numbers are the main session's summary (assumed as
  reported).
- The main session's analysis of the same day, `research/2026-12-22-delay-hold-after-call-ends.md`
  (git-ignored): its facts, options, the case left as it is, and "For J4 (L69)".
- [`plan-i23-activation-delay.md`](plan-i23-activation-delay.md) (the hold through VT's delay, the
  owner's decision of 2026-12-08), [`plan-i26-off-hold.md`](plan-i26-off-hold.md) (the hold of
  VT's "off"; only while heat flows) and [`plan-w46-vt-off-hold-reason.md`](plan-w46-vt-off-hold-reason.md)
  (the reason `vt_off_held`).
- Raw notes: `research/2026-12-22-w47-delay-hold-call-end-notes.md` (git-ignored).

## The owner's decisions (2026-12-22)

- **W47-D1: nothing in the plugin.** After weighing the options (below, "Options not taken"), the
  plugin's hold through VT's delay stays as it is. The owner's reasons:
  - Under every rule the hold is bounded: at most VT's delay and 30 s per announcement, 630 s at
    most per announcement, and only where VT has a delay set (VT's default, 0, holds nothing). A
    fresh announcement while the plugin still heats starts it again (fact 2).
  - Comfort and safety are untouched; the boiler's own thermostat and the flame rule (I26.1)
    still end a burn; the I23 trade-off — a hold rather than a stop and a start — stands.
  - In J4 on efc68e8c, about 30 s of the about 260 s held had no valve open.
  - What the option "no heat this cycle" would gain is small and rare: a few minutes at most,
    where every room goes to no heat during a delay (a night setback, windows, rooms switched
    off). Its cost is a change on the control path with its tests.
  - The exact fix needs a signal of VT's own decision. It comes later: from VTherm Fine-Grained
    Demand (FGD) publishing "the house calls", or from VT sending an event at its silent cancel.
- **J4's note L69**: V6 and R19 (the shared `delay_hold`) take VT's fresh delay as VT's normal
  behaviour: they wait for VT's "on" through fresh announcements, and judge as today.
- **The user guide**: the existing bullet on the hold's length says that the hold counts from
  VT's latest announcement, so a fresh call during it starts it again; that it holds also where
  the rooms stop calling meanwhile; so set VT's activation delay only as long as the valves need
  to open.
- No changelog item: nothing a user installs changes.

## Facts

Verified by reading the code on `qas` efc68e8c and VT 12.1.1 under `vendor/`; nothing was run.
Plugin files are under `custom_components/vtherm_smart_boiler/`, VT's under
`vendor/versatile_thermostat-12.1.1/custom_components/versatile_thermostat/`.

### The hold, as it stays

1. **`follow_vt`** (`core/controller.py:1265-1301`): while VT waits (`inputs.vt_delay` and VT's
   helper off) and the last step heated, heating is held while `now - wait_since` is under
   `_delay_bound` — VT's delay as configured, at most 600 s, and `VT_DELAY_MARGIN_S` 30 s
   (`:1329-1335`); `wait_since` is the newest announcement (`_wait_since`, `:1318-1326`). Nothing
   is held where VT's helper is on or not known, "Stopped" or the outdoor cut-off holds, heat does
   not flow (the flame off, hot water; I26.1), or VT's delay is unknown, 0 or not a finite
   positive number. Whether a room still calls is not looked at.
2. **A chain.** A fresh announcement while the plugin still heats starts a fresh bound; one after
   the bound finds the plugin not heating, and nothing is held (fact 1: no step that heated).
   With `e` the earlier announced end, the bound is `e + 30 s` (`DELAY_S` 120 s is under 600 s).
   An announcement requests a control step at once (fact 5), and the clock's steps come every 10 s
   (`const.py:131`). So a fresh announcement before `e + 30 s` meets a step whose last step
   heated, and the hold goes on for certain. From `e + 30 s` the hold may have ended — at the
   first clock step at or after it, so by `e + 40 s` at the latest, or later where the hold of
   VT's "off" (I26) still runs: **the uncertain band** begins at `e + 30 s`.
3. **VT's delay** in VT's central boiler: 0 to 600 s in steps of 10, default 0 (`CLAUDE.md`, VT
   facts).

### What VT does and what the plugin sees of it

4. **VT 12.1.1 cancels without a word** (`feature_central_boiler_manager.py:241-249`): where the
   call ends, a pending delay is cancelled, with no event; where the call comes back, a fresh full
   delay starts, announced anew (`:258-270`). VT 13.0.0 the same (`:245-250`, read in `vendor/`).
   Up to 12.0.0 the delay ran on and the demand was checked again at its end.
5. **The announcement** (`control.py:2499-2509`): each `delayed_activation_sec` event sets the
   plugin's `_vt_delay` (when, how long) and requests a step at once (`_request_step`,
   `:2511-2522`). `_vt_delay_end` (`:2532-2544`) gives its end while it runs and clears it
   `VT_DELAY_SLACK_S` (60 s, `:499`) after that end, or once VT's helper is on. The plugin does
   not see VT's cancel: it keeps the announced wait until then.
6. **Control state's `activation_at`** (`ControlStateSensor`, `sensor.py:894`, its attributes
   `:971`; `entity.py:216-228`): VT's announced end while the plugin counts the wait as running,
   as `dt_util.utc_from_timestamp(t).isoformat()` — an ISO string with its time zone
   (`+00:00`) — or `None`. So, to the runner, **a fresh announcement** is `activation_at` showing
   a later moment than before while VT's helper stays `off`; the plugin's reason stays
   `activation_delay_held` where it holds. Between two announcements `activation_at` may keep the
   old end (the plugin cannot see VT's cancel) or go `None` 60 s after it.
7. **VT's count criterion** counts devices active, so a TPI room counts only in the on part of its
   cycle (VT's `sensor.py:867-920`, `underlyings.py:491-496`). **VT's power criterion** sums each
   thermostat's `mean_cycle_power` — device power times duty over the whole cycle
   (`sensor.py:1066-1090`, `feature_power_manager.py:389-403`) —, so VT keeps calling through a
   room's off part. The plugin may not read VT's thresholds for control (the owner's rule).
7a. **VT's own flag, for later only** (not used now): VT publishes
   `central_boiler_manager.activation_scheduled` on its central boiler binary sensor
   (`feature_central_boiler_manager.py:456` in 12.1.1, `:457` in 13.0.0; `binary_sensor.py:396`
   leaves it out of the recorder). Whether VT writes its state again at the silent cancel, so
   that the flag shows it, is **not known** (not traced). A possible independent check later.
8. **FGD, planned, not released** (`research/2026-12-14-0.3-priorities/HANDOVER-fine-grained-demand.md`
   §4.1, §6): VT asks it at each central-boiler decision; per room a request with hysteresis, and
   a house power criterion; VT keeps its delay, its commands and its cancel.

### J4

9. **`delay_hold`** (`devenv/j4/vt_boiler.py:466-535`), run by V6 (`:538-544`, the gateway) and R19
   (`paths.py:712-718`, the relay): VT's delay `DELAY_S` 120 s; the rooms 3 K below their
   setpoints; VT's threshold raised for `GAP_S` and put back; then
   `until(vt_on, DELAY_S + 120, LOOK_S)` (`:523`) — a fresh delay that ends later fails the
   scenario (the J4 failure). Then `judge_held` (`:385-463`) or, with a hold in force of 0 s,
   `judge_unheld` (`:359-383`).
10. **`look()`** (`:319-330`) is used by `delay_hold` and by V8 (`:864`) and V9 (`:957`); `Look`
    (`:292`) is a `NamedTuple`. Changing `look()` touches V8 and V9.
11. **VT's cycle** in J4's instances is 5 minutes (`devenv/j4/run.py:1157`, `cycle_min`).
12. **The stand-ins**: the fake `DelayHA` of `tests/test_j4_scenarios.py` (`:745-860`), whose VT
    waits 120 s once and shows no `activation_at`; the bench of `tests/integration/test_j4_hold.py`,
    whose VT cancels or runs on its delay (`vt_cancels_delay`, `:94`, `:155-171`). **The bench's
    plugin sees VT's cancel; the real one does not**: with `vt_cancels_delay`, `_vt` clears
    `wait_since` as the call ends (`:160-163`), and `_plugin` holds `delay_s + 30` only while
    `wait_since` is set (`:182-193`), where the real plugin keeps VT's announced end (fact 5). The
    bench shows no `activation_at` either.
12a. **A `NotRun` hides a failure**: the runner's verdict is "NOT RUN" for any `NotRun`, whatever
    `r.ok` (`devenv/j4/run.py:1684-1701`).
12b. **V3 and R18** (`delay_start`, `vt_boiler.py:237-248`) keep a fixed window: their rooms are in
    a full call, so the valves stay open and VT's delay runs through without a cancel.

### The literature (in `docs/en/specification/literature.md`)

13. What backs the I23 trade-off the decision keeps: a start costs — GASTEC at CRE (2009),
    Table 3 and Appendix B, about 3.2 s of full input per start; DESNZ (2026), unburnt methane at
    each start; the makers' restart locks (Vaillant ecoTEC plus d.02, 20 min; Wolf HG09, 7 min;
    Bosch/Buderus code 202, under 10 min). The other side, weighed by the owner: GASTEC (2009)
    p. 79 says the room thermostat should switch the boiler off once the house is at its
    temperature, and that TRVs with low loads make the boiler cycle on its own thermostat — the
    gain the option "no heat this cycle" would take, in the few minutes it would end sooner.

### Assumed (not verified)

- The J4 timeline and numbers of efc68e8c, as the main session summarised them.
- How often a call ends during VT's delay in real houses: VT's delay must be set and the pulses
  short. No data from a real installation was read.
- That the test Home Assistant's clock and the runner's agree within a few seconds (both set by
  the network's time): the runner compares `activation_at` with its own clock (W47.1); the 120-s
  margin, `SKEW_S` and the cap bound any difference.
- That the test Home Assistant's clock is not set back during a run. If it is, an announced end
  earlier than the one before is no fresh one (`fresh_ends`): the wait may fall back to today's
  window and the scenario may FAIL where VT's "on" came later — a possible false failure, which
  its message (the ends seen) lets the main session tell.
- That V6's and R19's rooms, 3 K below, rarely close a valve inside VT's delay: once per room per
  VT cycle at most (fact 11). The cap (W47-D2) is set from this.

## Decisions

### W47-D1 The plugin's hold through VT's delay

**Settled: nothing in the plugin** — the owner, 2026-12-22, with the reasons above. Nothing in
`custom_components/` changes.

### W47-D2 How long `delay_hold` waits through fresh delays

**Settled: up to the newest announced end and 120 s, never more than `ON_WAIT_MAX_S` =
3 × (`DELAY_S` + 120) s = 720 s after VT's threshold is put back.** Today's window is
`DELAY_S + 120` s; it stays the least. Each fresh delay ends `DELAY_S` after its announcement, so
the wait follows the newest `activation_at` seen, plus the same 120 s margin today gives VT's
"on" after its end. The cap: a fresh delay starts only once a valve opens again after VT's cancel,
at most once per room per VT cycle (5 min in J4, fact 11; assumed); 720 s leaves room for two
fresh delays beyond the first (efc68e8c had one) and keeps the scenario's time bounded. A run
that needs more is not VT's normal behaviour as J4 brings it about, and is reported, not waited
out. Source: the house rule "when in doubt, the more cautious option" — a scenario that fails
clearly rather than one that waits without end.

Only plausible moments count: an announced end is kept where it lies from
`back_at − DELAY_S − SKEW_S` to `back_at + ON_WAIT_MAX_S + DELAY_S` (`back_at`: when VT's
threshold is put back, on the runner's clock; `SKEW_S` 60 s, for the two clocks, assumed above).
A moment far in the past or the future (year 9999) is no fresh delay and cannot stretch the wait.

### W47-D3 A fresh delay after the plugin's bound

**Settled: not judged (`NotRun`), and only while nothing has failed.** With `e` the earlier
announced end, a fresh announcement (`activation_at` − `DELAY_S`) **at `e + 29 s` or later** —
the bound's 30 s less 1 s for the moments' timing — may come where the plugin's hold had ended by
its own rule (fact 2: the uncertain band begins at `e + 30 s`). Heating off there is right, and
today's "heating at every look" would fail it wrongly. Before `e + 29 s` the hold goes on for
certain (fact 2), and the run is judged as today. Both moments are the plugin's `activation_at`,
so the runner's clock does not enter. At rooms 3 K below this is rare; the scenario then says why
it did not judge, naming both moments.

A `NotRun` is raised only while `r.ok`: the runner makes any `NotRun` the verdict "NOT RUN"
(fact 12a), which would hide a check that failed before. Where one has, the late fresh delay is a
note, and the FAIL stands. Source: the house's J4 rule — a scenario judges only the situation it
brought about, and hides no failure.

## Steps

The plugin does not change. W47.1 and W47.2 go side by side from this plan; W47.0 and W47.3
together after them, before W47.5's local tests.

- **W47.0 — the board rows** (docs writer, with W47.3): W47's row in "In work", English and Polish
  (`docs/en/development/plan.md`, `docs/pl/development/plan.md`): "VT's fresh activation delay in
  J4 (L69), and the guide on how the hold through VT's delay counts; the plugin does not change"
  (`tests/test_docs.py` asks one board row for every plan). The line in `plan-0.3.md`'s "The next
  release" is the main session's (W47 ships nothing a user installs: it goes into `qas` when
  finished). Neither is on the branch yet.
- **W47.1 — J4's runner** (main session: `devenv/j4/` is no writing role's), in
  `devenv/j4/vt_boiler.py`:
  - `Look` gains `activation_at: float | None = None` (a default, so every other `Look` stays as
    it is); a new `delay_look(r)` fills it from the same read of Control state as `look()`.
    `look()` does not change, so V8 and V9 do not (fact 10).
  - A pure `moment(value: object) -> float | None`: a string `datetime.fromisoformat` reads with
    a time zone — its timestamp; a string it cannot read, one without a time zone, `None`, a
    number, a truth value, anything else — `None` (no moment).
  - A pure `fresh_ends(looks, back_at) -> list[float]`: the distinct moments `activation_at`
    showed, in order, inside W47-D2's window, each later than the one kept before by more than
    1 s (rounding); the first is VT's wait after the put-back, every later one a fresh
    announcement (fact 6). An end earlier than the one kept before is dropped. No looks, or no
    readable moment — `[]`. New constant: `SKEW_S` 60 s.
  - A pure `on_deadline(back_at, ends) -> float`: the later of `back_at + DELAY_S + 120` and the
    last of `ends` plus 120 s, never later than `back_at + ON_WAIT_MAX_S` (W47-D2). With no
    moment seen — an older plugin, or every `activation_at` unreadable — today's window; ends
    before `back_at` never shorten it.
  - `delay_hold`'s wait for VT's "on" (`:523`), in this order at each turn: a look by
    `delay_look`; VT's helper `on` — the wait ends; else `on_deadline` worked out again with that
    look included; the runner's clock past it — the wait ends; else a wait of `LOOK_S`. So a
    fresh end first seen at the look that crosses today's window still extends the wait. Where
    VT's "on" does not come, the check fails with: "VT's 'on' not seen within {s} s of its
    threshold put back (cap {ON_WAIT_MAX_S} s); VT's delay announced to end at: {the ends, as
    times from the put-back}". With no fresh announcement and VT's "on" inside today's window,
    the scenario runs exactly as today.
  - A pure `late_fresh(ends) -> tuple[float, float] | None`: the first pair of consecutive ends
    `(e, f)` where the later one's announcement, `f − DELAY_S`, is at `e + 29 s` or later
    (W47-D3); `None` where no pair is. Only under a hold above 0 s: with 0 s nothing is held,
    and `judge_unheld` judges heating off as today. Where there is one: while `r.ok`,
    `delay_hold` raises
    `NotRun` before judging — "VT's fresh delay was announced {f − DELAY_S − e:.0f} s after the
    end of the one before, at or past the plugin's bound (its end and 30 s): the hold may have
    ended by its rule; not judged" (the number is 29 or more, never negative); where a check has
    already failed, the same words as a note, and the run goes on to its verdict, FAIL.
  - `judge_held` and `judge_unheld` keep today's checks, on the looks up to VT's "on" through the
    fresh delays. The plugin does not change, so it heats through the chain, as it did in the J4
    run.
  - `V6`'s and `delay_hold`'s docstrings, and R19's in `paths.py` (`:712-718`), say that VT's
    fresh delays (VT 12.1 and later) are awaited, up to the cap. New constant: `ON_WAIT_MAX_S`,
    with its comment (W47-D2).
- **W47.2 — the tests of W47.1** (test writer), below; with them, the bench's plugin made true
  to the real one:
  - **Its own announced wait** in `tests/integration/test_j4_hold.py`'s `Bench`: set at each of
    the bench's VT announcements (a wait beginning, `wait_until` set from `None`) to that moment
    and `delay_s`; cleared once VT's helper is on, or at its end and 60 s (as `_vt_delay_end`,
    fact 5) — never at VT's cancel. `_plugin` holds `delay_s + 30` from it (where today it reads
    VT's `wait_since`); the reason `activation_delay` and `heats_on_wait` follow it too; the
    bench's `activation_at` is its end, ISO with its time zone, `None` while none runs — not
    VT's `wait_until`.
  - **Existing bench tests whose verdict could change**: none is expected to. V6 and R19's
    (`:476-543`, `:980`) raise VT's threshold while no wait runs and put it back once: no cancel
    during a wait, so the plugin's own wait is VT's. V10's (`:999-1040`) cancel a wait while the
    plugin is not heating: nothing is held either way (fact 1: no step that heated); its
    `heats_on_wait` plugin still heats at the first announcement, so that test still fails
    "the plugin heating"; only `activation_delay` now stays in Control state's reasons from the
    cancel until the fresh announcement, as the real plugin shows it — V10 does not look for its
    absence. The tests with no VT delay (`delay_s` 0: no announcement) do not meet the change.
    The test writer runs the bench's file; any verdict that changes is reported with why, and is
    right only where it follows the real plugin's `_vt_delay_end`.
- **W47.3 — the documents** (docs writer, docs critic), below, with W47.0.
- **W47.4 — the critique** (code critic) of W47.1 and W47.2, its fixes.
- **W47.5 — the small local tests once, then one pull request into `qas`** (main session), as
  `CLAUDE.md` "Local tests" sets them:
  - `ruff check .`, `ruff format --check .`, `mypy`;
  - the core tests without Home Assistant (`tests/core`, with `--cov`), then with
    `--cov-append` the touched files and those that load the changed modules:
    `tests/test_j4_scenarios.py`, `tests/integration/test_j4_hold.py`,
    `tests/test_j4_config.py`, `tests/integration/test_j4_paths.py` (imports `paths`, runs R19),
    `tests/integration/test_j4_cutoff.py` (loads `vt_boiler`), and what else
    `grep -rl "vt_boiler\|paths" tests/` finds;
  - the guide's readers: `tests/test_settings_texts.py`,
    `tests/integration/test_guide_hot_water.py`, `tests/integration/test_guide_hot_water_routes.py`,
    and what else `grep -rl "user-guide" tests/` finds (on a427a9ae also `tests/test_ci_select.py`,
    `tests/test_release.py`, `tests/integration/test_config_flow.py`); and `tests/test_docs.py`.
  No plugin module (no floor to read), translation, page or workflow changes; the runner reads no
  new file (no drift guard run); `lib.py` and `run.py` do not change (no
  `tests/test_j4_source.py`).

## Tests

Each scenario test asserts the scenario's verdict — a pass, a failure with its message, or
`NotRun` — and that VT's threshold and delay are put back.

### Pure functions (`tests/test_j4_scenarios.py`)

- `moment`: `"2026-12-22T10:00:00+00:00"`, the same with microseconds, and with a `Z` suffix —
  that moment; another time zone (`+01:00`) — the same instant; `"2026-12-22T10:00:00"` (no time
  zone), `"x"`, `""`, `None`, `0`, `1766397600.0`, `True`, a list — `None`.
- `fresh_ends`: no looks — `[]`; every `activation_at` `None` or unreadable — `[]`; one end —
  one; the same end shown twice, and one 0.5 s later — one; a later end — two; an end going
  `None` between two — the two; an earlier end after a later one (a clock set back in Home
  Assistant) — dropped; an end far in the past (year 2000), one in year 9999, and one just
  outside either edge of W47-D2's window — dropped; one 10 s before `back_at` — kept (inside the
  window).
- `on_deadline`: no ends — `back_at + 240`; ends only before `back_at` — `back_at + 240`; an end
  within today's window — `back_at + 240`; an end 20 s past it — that end plus 120 s (the J4
  failure of efc68e8c, now awaited); an end past the cap — `back_at + 720`; exactly at the cap —
  the cap.
- `late_fresh`, with `e` the earlier end: a fresh announcement at `e + 28 s` — `None` (the hold
  goes on for certain); `e + 29 s` and `e + 30 s` — the pair; one before `e` — `None`; no fresh
  one — `None`; three ends, only the second pair late — that pair.
- The wait loop: a fresh end first seen at the look that crosses `back_at + 240` — the wait goes
  on to that end and 120 s; VT's "on" at that same look — the wait ends there.

### V6 and R19 on the fake (`DelayHA`, `tests/test_j4_scenarios.py:745-860`)

`DelayHA` gains `activation_at` on Control state (the plugin's announced end, ISO with its time
zone, `None` outside the wait) and an option for fresh delays at given seconds (VT cancels and
announces anew); a flag leaves `activation_at` out (an older plugin) or shows it unreadable.

- A fresh delay whose end comes within the cap — V6 and R19 pass, heating at every look, the
  reason `activation_delay_held`.
- VT's "on" past the cap — fails, with the message naming the cap and the ends seen.
- A fresh delay announced at or past the plugin's bound of the one before — `NotRun`, saying why,
  its number positive.
- The check "VT's helper off at once" failing, then a late fresh delay — the verdict FAIL, the
  late fresh delay a note (W47-D3).
- A late fresh delay and VT's "on" missed together (past the cap) — FAIL: the wait's check
  fails first, so `r.ok` is false and the late fresh delay is a note.
- `activation_at` missing, `"x"`, or without a time zone, with VT's "on" inside today's window —
  passes as today; the same with VT's "on" later — fails as today (no moment, no longer wait).
- The existing V6 and R19 tests pass unchanged.

### The bench (`tests/integration/test_j4_hold.py`)

The bench's plugin keeps its own announced wait (W47.2), its Control state shows `activation_at`
from it, and a room's call can end and come back at given times during VT's wait.

- With `vt_cancels_delay` (VT 12.1), the last valve closing 9 s before VT's delay ends and opening
  again: VT cancels, the plugin keeps its announced wait and heats on, VT's fresh delay comes —
  V6 and R19 pass (the efc68e8c case).
- With VT's delay running on (up to 12.0.0) — pass, as today.
- Fresh delays past the cap — fail with the message; a fresh delay at or past the plugin's bound
  (the plugin stopped by its rule) — `NotRun`.
- A plugin that stops heating at VT's cancel (the bench as before W47.2: holding only on VT's own
  wait) — fails ("heating at every look").
- The existing bench tests keep their verdicts (W47.2 says why); V7, V8, V9, V10 and V11 still
  pass where they passed.

## J4

- **V6 and R19** (gateway, relay) run `delay_hold`, whose code changes: they await VT's fresh
  delays up to the cap, and judge as today. Named to repeat.
- **V3 and R18** (`delay_start`) and V8, V9, V11: their code does not change (`look()` stays,
  fact 10): not named. DB1 brings no state about.
- The case of every room going to no heat during VT's delay changes nothing in the plugin: no
  scenario.
- The pull request's "J4 impact": V6 and R19.

## The documents (English and Polish alike)

- **User guide**, 4.6 "VT's activation delay": the existing bullet "The hold lasts at most VT's
  delay and 30 seconds, counted from when VT announced its wait (provisional)…"
  (`docs/en/user-guide/user-guide.md:950-951`, and its Polish twin under "Opóźnienie włączenia z
  VT", "Podtrzymanie trwa najwyżej…", `docs/pl/user-guide/user-guide.md:999`), extended — no
  sentence beside it. Its content:
  - the hold counts from VT's latest announcement, so a fresh call during the hold starts it
    again (a chain can hold longer than one delay and 30 seconds, fact 2);
  - it holds also where the rooms stop calling meanwhile;
  - so set VT's activation delay only as long as the valves need to open.
  Plain words; `tests/test_docs.py`'s rule (DR.16): no sentence over 40 words, no block over 150
  words, in both languages.
- **Test environment** (`docs/en/testing/test-environment.md` §5, the paragraphs on V6 and R19,
  `:764-772`; and its Polish twin): VT's fresh delays are awaited, up to 720 s after the threshold is put back.
- **The board** (docs writer) and **`plan-0.3.md`** (main session): W47.0; on to "Done — Next
  release" once built.
- **No changelog item**: nothing a user installs changes.

## Options not taken

- **"No heat this cycle"**: end the hold through VT's delay where every room is known and none
  has a device on, a valve open, a duty above 0 or a heating action, into the hold of VT's "off"
  counted from that moment. Sure under VT's count, VT's power and FGD alike (facts 7, 8). Not now:
  a small, rare gain — a few minutes, where every room goes to no heat during a delay — against
  a change on the control path with its tests (W47-D1).
- **A zone's own call** (`zone_wants_heat`, VT's `is_device_active`): VT's own signal only under
  its count criterion; under its power criterion or FGD, VT keeps calling through a room's off
  part, and the plugin would stop the burner there while VT still waits — a stop and a start
  more (fact 7).
- **The exact rule** from VT's own four entities (its thresholds and criteria), or the plugin's
  model of VT's rule: VT's thresholds are never for control (the owner's rule); it would need the
  owner's exception.

## Later

- **VT's cancel event**: VT 12.1.1 and 13.0.0 cancel a pending delay with no event (fact 4). With
  one, the plugin would end the hold exactly when VT stops calling, whatever decides. A request
  to VT's author (the house rule: what the API lacks is asked of VT's author); how it is made is
  the owner's — in the owner's session on FGD and VT's extension points, or an issue on VT, only
  with the owner's consent.
- **FGD's "the house calls"**: once FGD publishes the house's call, the plugin could end the hold
  where it ends.

## Out of scope

- Anything in `custom_components/`: the hold, its bound, the reasons, the journal, the
  diagnostics.
- What VT does: its silent cancel, its fresh delay, its thresholds.
- A new J4 scenario for the call's end during VT's delay.
- V3 and R18 (`delay_start`, `vt_boiler.py:237-248`) keep their fixed window: their rooms are in a
  full call, so the valves stay open and VT's delay runs through without a cancel (fact 12b).
- `central_boiler_manager.activation_scheduled` (fact 7a) as a check: not used until it is
  known whether VT writes it at the silent cancel.
- The burner statistics' cost of the holds (W7, 0.4).
