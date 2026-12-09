# Plan 0.2, step I23 — VT's activation delay while the plugin heats

Status: planned 2026-12-08 with the owner's decisions of the same day; I23.1–I23.4 built the same
day at the owner's word, on its own branch with one pull request to `dev`; I23.5 and I23.6 are for
consideration. History once built:
only the ✅ of a finished step is added.

**Release (the owner, 2026-12-09).** 0.2.3-beta.7 is the plugin's code of `qas` 7834ab2 with only the version changed: I22 (without I22.16, which waits), I23, I24 and I25; its J4 the testing session's codes y, z and aa (#444).

## Where this comes from

A Home Assistant restart on the owner's real boiler, 2026-12-08, while it heated (the report of
the session with access to it; `research/2026-12-08-ha-switch-report.md`, git-ignored):

- **The restart.** Home Assistant stopped at 18:05:40: the plugin handed the boiler back. At the
  start, the recognition period gave the stored command again: heating on, 18:06:55.
- **VT's own start.** It turned its central boiler's helper off (18:06:53) and waited its
  activation delay, 120 s there.
- **The extra start.** Once every zone had reported (18:07:35), the plugin followed VT's "off" at
  once, with the reason `activation_delay`. The burner had lit about 20 s before and stopped.
- **The real start.** VT turned the helper on at 18:08:55; the flame came at 18:09:38. Heating
  stood about 4 min, with one extra start.

Why, in the code (`core/controller.py` `follow_vt`): VT's "off" is held `VT_OFF_HOLD_S` (120 s)
only where the last step applied "on" and heated. The recognition period's kept command is no such
step, so the delay's "off" applied at once.

The same may happen without a restart. VT waits its activation delay at every switch-on. An
"off" at a cycle's boundary followed by VT's delay keeps the helper off for the gap plus the
delay, longer than the plugin's hold: the burner stops and starts again. How often is measured
first: a read-only check of the owner's history by the session with access to it (the owner,
2026-12-08).

## The owner's decision (2026-12-08)

While the plugin heats and VT's central boiler waits its activation delay, heating goes on until
the delay ends; then the plugin follows VT. This includes the command a recognition period keeps
after a start.
- VT's delay is there so that slow valves open before the boiler starts. While the boiler already
  heats, waiting gains nothing.
- **Not chosen:** keeping the stored command back after a start until VT decides. It removes the
  extra start but keeps the gap, and on a stand-alone gateway a gap is no heat.

## Steps

- **I23.1 ✅ The rule** (`core/`, test first). A "heat" the last step applied, or that the
  recognition period keeps, goes on while VT says it waits its activation delay (`vt_delay`, its
  helper off). Then the plugin follows VT.
  - **Chained with the hold of VT's "off"** (the owner, 2026-12-08). A gap at a cycle's
    boundary has two parts: first VT "off" with no demand, which `VT_OFF_HOLD_S` holds; then,
    once the rooms call again, VT's wait. Heating stays on through both, with no step between
    them where the burner could stop: the hold of VT's "off" ends only into the hold through
    the delay, never into an "off" while VT already waits.
  - The hold lasts at most VT's delay as configured (the plugin reads it) and a margin.
  - It holds nothing against:
    - VT's "Stopped";
    - the boiler's own fault;
    - control switched off;
    - a hand-back;
    - VT's decision unknown;
    - VT's delay while the plugin was not heating, which works as today: the valves open first.
  - At the delay's end, VT's "on" goes on and its "off" applies with the usual hold.
  - Negative tests:
    - a delay event without the helper off;
    - a delay that never ends, or is longer than configured;
    - VT reloading during the delay;
    - "Stopped" during the delay;
    - the clock set back;
    - the delay configured 0 or unknown.
- **I23.2 ✅ What it shows.** The control state's reason and the journal say that heating is held
  through VT's activation delay; **Heat call** stays on meanwhile.
- **I23.3 ✅ The documentation (EN, PL):**
  - the user guide's §4.3 (when heating goes on and off), §4.6 (VT's activation delay) and §4.7
    (after a restart);
  - `scope.md`;
  - `CHANGELOG.md` [Unreleased].
- **I23.4 ✅ J4.** The scenarios that set VT's activation delay (`devenv/j4/vt_boiler.py`,
  `devenv/j4/paths.py`), and a restart while heating with VT's delay above 0. A pull request's
  "J4 impact" names only what the runner's code can bring about; where none can, it says so.

## The evidence (2026-12-08)

A read-only check of the owner's history by the session with access to it
(`research/2026-12-08-ha-switch-report.md`, git-ignored, holds the figures):

- VT turns its helper on only once its activation delay has passed after the rooms call again,
  so a gap between two calls is never shorter than the delay.
- With a delay of 120 s, the plugin's hold of VT's "off" (`VT_OFF_HOLD_S`, 120 s) almost never
  covers one.
- In the eight days before the plugin took the owner's boiler, gaps a little longer than the
  delay stopped and relit the burner a few times a day: about one heating start in eight.
- Under the plugin the first hours, in mild weather, held no such gap. A Home Assistant restart
  gave the one extra start above.

## For consideration — a settings save without a hand-back (the owner, 2026-12-08)

- **I23.5.** Every settings save reloads the plugin, and a reload hands the boiler back (the
  review's question 10, kept as built at K4; Z4-08).
  - On a stand-alone gateway a hand-back stops heating: the owner's first day under control
    had three saves and three extra burner starts.
  - To weigh: no hand-back at a reload where the write path lapses by itself (an expiring
    setpoint: the OTGW, EMS-ESP) and the saved settings keep control allowed. If the plugin does
    not come back, the boiler returns to its own control within the lapse, as when Home
    Assistant stops.
  - Where the device holds the last value (ESPHome, a held entity, a relay), the hand-back
    stays.
  - Decided by the owner before anything is built: it changes the safe hand-back's "every
    exit". Negative tests: a reload that fails, one that changes the write path or the
    connection, one that switches control off, one during a hand-back owed.

## For consideration — the figures the analyses need, kept a year (the owner, 2026-12-08)

- **I23.6.** The plugin keeps its raw series 8 days (`HISTORY_DAYS`) and its daily summaries a
  year (`core/daily.py` `KEEP_DAYS`). An analysis of a longer span needs Home Assistant's
  recorder, which many users keep only 10 days.
  - The raw series stay at 8 days: a longer copy would be rewritten every hour and repeat the
    recorder.
  - Instead, the day's summary keeps, as small counts, what the analyses ask again and again:
    - VT's call gaps by length (up to the hold, up to the hold plus VT's delay, longer), and the
      burner starts each length caused (I23's gain, measured before and after);
    - per room, the hours it was fully open and short of its setpoint, how many rooms at once,
      and the water against its setpoint meanwhile (the comfort correction's analysis).
  - Their exact shape is set after the comfort correction's analysis (requested 2026-12-08), so
    that it keeps what that analysis found it needs.
  - Negative tests: a day cut by a restart; a room handed over late; VT's delay changed during a
    day; a summary from an older version without the new counts.
