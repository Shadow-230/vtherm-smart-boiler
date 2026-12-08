# Plan 0.2, step I23 — VT's activation delay while the plugin heats

Status: planned 2026-12-08 with the owner's decision of the same day; nothing built. Built after
I22, at the owner's word, on its own branch with one pull request to `dev`. History once built:
only the ✅ of a finished step is added.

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

- **I23.1 The rule** (`core/`, test first). A "heat" the last step applied, or that the
  recognition period keeps, goes on while VT says it waits its activation delay (`vt_delay`, its
  helper off). Then the plugin follows VT.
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
- **I23.2 What it shows.** The control state's reason and the journal say that heating is held
  through VT's activation delay; **Heat call** stays on meanwhile.
- **I23.3 The documentation (EN, PL):**
  - the user guide's §4.3 (when heating goes on and off), §4.6 (VT's activation delay) and §4.7
    (after a restart);
  - `scope.md`;
  - `CHANGELOG.md` [Unreleased].
- **I23.4 J4.** The scenarios that set VT's activation delay (`devenv/j4/vt_boiler.py`,
  `devenv/j4/paths.py`), and a restart while heating with VT's delay above 0. A pull request's
  "J4 impact" names only what the runner's code can bring about; where none can, it says so.

## Evidence to gather first

The read-only check of the owner's history, by the session with access to it:
- how often VT's helper was off for more than 120 s between two heating periods;
- how many of those gaps stopped and restarted the burner, under the plugin's control and before
  it.

It sizes the gain in normal running, beside the restarts.
