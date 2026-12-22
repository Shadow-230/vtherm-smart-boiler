# Plan W47 — VT's fresh activation delay in J4, and the hold through it as it is

Status: where this item stands is on [the board](../plan.md).

Plainly: when the burner already burns and VT's central boiler starts to wait its activation
delay, the plugin keeps heating through the wait, so the burner does not stop and start again
(I23). With VT 12.1 and later, VT cancels its wait without a word when the rooms stop calling, and
starts a fresh one when they call again. The plugin then goes on holding, at most VT's delay and
30 seconds from each announcement. The owner decided on 2026-12-22 that **the plugin does not
change**: the hold is bounded, the gain of ending it sooner is small and rare, and the exact
fix needs a signal from VT itself, which comes later. W47 builds two things: the J4 scenarios V6
and R19 learn that a fresh VT delay is VT's normal behaviour (J4's note L69), and the user guide
gets one sentence on how long to set VT's delay.

## Start here

Every decision is settled: W47-D1 by the owner on 2026-12-22 ("nothing in the plugin"), W47-D2
and W47-D3 from the house rules (the owner may overrule each). The plan waits for the owner's
approval (🔒, the house flow); nothing is built before it. Then W47.0 first.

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
    most, and only where VT has a delay set (VT's default, 0, holds nothing).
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
- **The user guide**: one plain sentence — set VT's activation delay only as long as the valves
  need to open; the plugin keeps heating through it, at most the delay and 30 s, also where the
  rooms stop calling meanwhile.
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
3. **VT's delay** in VT's central boiler: 0 to 600 s in steps of 10, default 0 (`CLAUDE.md`, VT
   facts).

### What VT does and what the plugin sees of it

4. **VT 12.1.1 cancels without a word** (`feature_central_boiler_manager.py:241-249`): where the
   call ends, a pending delay is cancelled, with no event; where the call comes back, a fresh full
   delay starts, announced anew (`:258-270`). VT 13.0.0 the same (`:245-250`, read in `vendor/`).
   Up to 12.0.0 the delay ran on and the demand was checked again at its end.
5. **The announcement** (`control.py:2499-2509`): each `delayed_activation_sec` event sets the
   plugin's `_vt_delay` (when, how long). `_vt_delay_end` (`:2532-2544`) gives its end while it
   runs and clears it `VT_DELAY_SLACK_S` (60 s, `:499`) after that end, or once VT's helper is on.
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
    whose VT cancels or runs on its delay (`vt_cancels_delay`, `:94`, `:149-166`) and whose plugin
    holds `delay_s + 30` from the newest wait (`:168-195`); it shows no `activation_at` either.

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
  margin and the cap bound any difference.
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

### W47-D3 A fresh delay after the plugin's bound

**Settled: not judged (`NotRun`).** Where a fresh delay begins later than the bound of the one
before — its announcement (`activation_at` − `DELAY_S`) at or past the earlier `activation_at`
and 30 s, less a control step (W47.1) —, the plugin's hold may have ended by its own rule (fact 2): heating off there is right, and
today's "heating at every look" would fail it wrongly. Both moments are VT's (the plugin's
`activation_at`), so the runner's clock does not enter. At rooms 3 K below this is rare; the
scenario then says why it did not judge, naming both moments. Source: the house's J4 rule — a
scenario judges only the situation it brought about.

## Steps

The plugin does not change. W47.1 and W47.2 go side by side from this plan; W47.3 after them.

- **W47.0 — the board row with the plan** (main session or docs writer): W47's row in "In work",
  English and Polish (`docs/en/development/plan.md`, `docs/pl/development/plan.md`): "VT's fresh
  activation delay in J4 (L69), and the guide's sentence on VT's delay; the plugin does not
  change"; and in `plan-0.3.md` a line in "The next release" (W47 ships nothing a user installs:
  it goes into `qas` when finished). Committed with this plan (`tests/test_docs.py` asks one
  board row for every plan).
- **W47.1 — J4's runner** (main session: `devenv/j4/` is no writing role's), in
  `devenv/j4/vt_boiler.py`:
  - `Look` gains `activation_at: float | None = None` (a default, so every other `Look` stays as
    it is); a new `delay_look(r)` fills it from the same read of Control state as `look()`.
    `look()` does not change, so V8 and V9 do not (fact 10).
  - A pure `moment(value: object) -> float | None`: a string `datetime.fromisoformat` reads with
    a time zone — its timestamp; a string it cannot read, one without a time zone, `None`, a
    number, a truth value, anything else — `None` (no moment).
  - A pure `fresh_ends(looks) -> list[float]`: the distinct moments `activation_at` showed, in
    order, each later than the one before by more than 1 s (rounding); the first is VT's wait
    after the put-back, every later one a fresh announcement (fact 6).
  - A pure `on_deadline(back_at, ends) -> float`: the later of `back_at + DELAY_S + 120` and the
    last of `ends` plus 120 s, never later than `back_at + ON_WAIT_MAX_S` (W47-D2). With no
    moment seen — an older plugin, or every `activation_at` unreadable — today's window.
  - `delay_hold`'s wait for VT's "on" (`:523`): looks by `delay_look` every `LOOK_S` until VT's
    helper is `on` or the runner's clock passes `on_deadline` of the looks so far. Where VT's
    "on" does not come, the check fails with: "VT's 'on' not seen within {s} s of its threshold
    put back (cap {ON_WAIT_MAX_S} s); VT's delay announced to end at: {the ends, as times from
    the put-back}". With no fresh announcement and VT's "on" inside today's window, the scenario
    runs exactly as today.
  - A pure `late_fresh(ends) -> tuple[float, float] | None`: the first pair of consecutive ends
    where the later one's announcement (`end − DELAY_S`) is 20 s or more past the earlier end —
    the bound's 30 s less one control step (10 s), as the plugin's hold may end at the step before
    (W47-D3). Where there is one, `delay_hold` raises `NotRun` before judging: "VT's fresh delay
    was announced {n} s after the plugin's hold through the one before ended (I23's bound): the
    hold ended by its rule; not judged".
  - `judge_held` and `judge_unheld` keep today's checks, on the looks up to VT's "on" through the
    fresh delays. The plugin does not change, so it heats through the chain, as it did in the J4
    run.
  - `V6`'s and `delay_hold`'s docstrings, and R19's in `paths.py` (`:712-718`), say that VT's
    fresh delays (VT 12.1 and later) are awaited, up to the cap. New constant: `ON_WAIT_MAX_S`,
    with its comment (W47-D2).
- **W47.2 — the tests of W47.1** (test writer), below.
- **W47.3 — the documents** (docs writer, docs critic), below.
- **W47.4 — the critique** (code critic) of W47.1 and W47.2, its fixes.
- **W47.5 — the small local tests once, then one pull request into `qas`** (main session):
  `ruff check .`, `ruff format --check .`, `mypy`; `tests/test_j4_scenarios.py`,
  `tests/integration/test_j4_hold.py`, `tests/test_j4_config.py`; `tests/test_docs.py`. No
  plugin module, translation, page or workflow changes; the runner reads no new file (no drift
  guard run); `lib.py` and `run.py` do not change (no `tests/test_j4_source.py`).

## Tests

Each scenario test asserts the scenario's verdict — a pass, a failure with its message, or
`NotRun` — and that VT's threshold and delay are put back.

### Pure functions (`tests/test_j4_scenarios.py`)

- `moment`: `"2026-12-22T10:00:00+00:00"` and the same with microseconds — that moment; another
  time zone (`+01:00`) — the same instant; `"2026-12-22T10:00:00"` (no time zone), `"x"`, `""`,
  `None`, `0`, `1766397600.0`, `True`, a list — `None`.
- `fresh_ends`: one end — one; the same end shown twice, and one 0.5 s later — one; a later end —
  two; an end going `None` between two — the two; an earlier end after a later one (a clock set
  back in Home Assistant) — not a fresh one.
- `on_deadline`: no ends — `back_at + 240`; an end within today's window — `back_at + 240`; an
  end 20 s past it — that end plus 120 s (the J4 failure of efc68e8c, now awaited); an end past
  the cap — `back_at + 720`; exactly at the cap — the cap.
- `late_fresh`: a fresh announcement 19 s past the earlier end — `None`; 20 s — the pair; one
  before the earlier end — `None`; no fresh one — `None`.

### V6 and R19 on the fake (`DelayHA`, `tests/test_j4_scenarios.py:745-860`)

`DelayHA` gains `activation_at` on Control state (the plugin's announced end, ISO with its time
zone, `None` outside the wait) and an option for fresh delays at given seconds (VT cancels and
announces anew); a flag leaves `activation_at` out (an older plugin) or shows it unreadable.

- A fresh delay whose end comes within the cap — V6 and R19 pass, heating at every look, the
  reason `activation_delay_held`.
- VT's "on" past the cap — fails, with the message naming the cap and the ends seen.
- A fresh delay announced after the plugin's bound of the one before — `NotRun`, saying why.
- `activation_at` missing, `"x"`, or without a time zone, with VT's "on" inside today's window —
  passes as today; the same with VT's "on" later — fails as today (no moment, no longer wait).
- The existing V6 and R19 tests pass unchanged.

### The bench (`tests/integration/test_j4_hold.py`)

The bench's Control state shows `activation_at` (its VT's `wait_until`, ISO with its time zone),
and a room's call can end and come back at given times during VT's wait.

- With `vt_cancels_delay` (VT 12.1), the last valve closing 9 s before VT's delay ends and opening
  again: VT's fresh delay, the plugin holding through it — V6 and R19 pass (the efc68e8c case).
- With VT's delay running on (up to 12.0.0) — pass, as today.
- Fresh delays past the cap — fail with the message; a fresh delay after the plugin's bound (the
  plugin stopped by its rule) — `NotRun`.
- A plugin that stops heating at VT's cancel — fails ("heating at every look"), as today.
- V7, V8, V9 and V11 still pass (their code does not change).

## J4

- **V6 and R19** (gateway, relay) run `delay_hold`, whose code changes: they await VT's fresh
  delays up to the cap, and judge as today. Named to repeat.
- **V3 and R18** (`delay_start`) and V8, V9, V11: their code does not change (`look()` stays,
  fact 10): not named. DB1 brings no state about.
- The case of every room going to no heat during VT's delay changes nothing in the plugin: no
  scenario.
- The pull request's "J4 impact": V6 and R19.

## The documents (English and Polish alike)

- **User guide**, 4.6 "VT's activation delay" (`docs/en/user-guide/user-guide.md:931-960`;
  `docs/pl/user-guide/user-guide.md:978`, "Opóźnienie włączenia z VT"), in its first paragraph,
  one plain sentence: set VT's activation delay only as long as the valves need to open — the
  plugin keeps heating through VT's delay, at most the delay and 30 seconds, also where the rooms
  stop calling meanwhile.
- **Test environment** (`docs/en/testing/test-environment.md` §5, the paragraphs on V6 and R19,
  `:764-772`; and its Polish twin): VT's fresh delays are awaited, up to 720 s after the threshold is put back.
- **The board** and **`plan-0.3.md`**: W47.0; on to "Done — Next release" once built.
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
- The burner statistics' cost of the holds (W7, 0.4).
