# Plan 0.2, step I26 — The hold of VT's "off": never a start, and its length from the installation's data

Status: planned 2026-12-09 with the owner's decisions of the same day; built at the owner's word,
on its own branch with one pull request to `dev`, before 0.2.3's release candidate. History once
built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-11).** 0.2.3-beta.8 is the plugin's code of `qas` 284af33 with I29 (#455, and #456: the fixes after that J4), I30 (#459, every circuit's flow and return) and the version: I26, I27, I28 and I28.9 in one beta, as I28 was built and through J4 before the beta of I26 and I27 went out, and I29 at the owner's word; its J4 the whole pack on `qas` bdc1a78 and the change's scenarios on 284af33, I29's (MV1, MV2, MV4, MV5, MV8, V8, DB1) once deployed.

## Where this comes from

A read-only analysis of the owner's real boiler by the session with access to it, 2026-12-09
(`research/2026-12-09-burner-gas-breakdown.md` in the main checkout, git-ignored), on one night and
one day of 0.2.3-beta.6 against two weeks of the owner's earlier logic:

- **No proof of more gas.** Gas per degree-day was within the spread of the nights before the
  switch; the morning report's baseline was wrong (the earlier logic burned 94–97 % of VT's call
  time, not 76 %).
- **The one real addition is the hold of VT's "off"** (`VT_OFF_HOLD_S`, 120 s, I12.23). There VT's
  activation delay is as long as the hold, so VT's helper never comes back within it: on 0.2.3-beta.6
  it bridged 1 of 36 offs. The burner burned about 2 min 19 s after VT's "off", against about 20 s
  before; gross about 11 % of the heating gas at that weather, net unknown.
- **The hold lit the burner.** Three times in 16 h, VT called for 4–23 s and turned off before the
  burner lit; the hold kept heating on and the burner lit during it.
- Checked in the code (`core/controller.py` `follow_vt`, on `main` 66e5358): both holds — VT's
  "off" and, since I23, VT's activation delay — apply wherever the last step heated (mode heating
  or fallback), whatever the flame.
- The 120 s came from J4 on the simulator (F24, J4 on `qas` 9924a54), where VT had no activation
  delay and came back within seconds to a minute at its cycles' boundaries. I23 (0.2.3-beta.7)
  chains the hold into the hold through VT's delay where VT announces its wait within the hold; a
  true stop still burns the whole hold.

## The owner's decisions (2026-12-09)

1. The hold never lights the burner: it only lets a burn that is running go on.
2. The hold keeps a default, and the plugin picks its length from the installation's own data,
   so that it suits any installation.
3. The hold's length (the owner, 2026-12-09, after the pump measurement): it is kept only where
   the rooms often call again within it — at least 1 in 3 of VT's "offs" —; otherwise none where
   VT has an activation delay, 30 s where it has none. On the owner's boiler (VT's delay 120 s,
   about 1 in 6 offs with a quick return) the burner then stops at once at VT's "off": about 7
   more starts a day (about 2 an hour), about 1.5 h less burning a day; the pump's 4-minute
   overrun carries the boiler's heat away.
4. The way to 0.2.3: I26 as the next beta; it runs on the owner's boiler for 3–7 quiet days; the
   same analysis again; then the release candidate, a full J4 on it, and 0.2.3.

## Steps

- **I26.1 ✅ The hold never lights the burner.** VT's "off" is held, and VT's activation delay held
  through (I23), only while heat flows — the flame burning without hot water (S-24, as
  `core/controller.py` already reads it):
  - the flame off, or hot water on, at VT's "off" or at the step VT's wait is seen: nothing is
    held, VT's decision applies at once;
  - the flame going out, or hot water starting, during a hold: the hold ends at that step;
  - the flame not known — no signal picked, unavailable, stale past its age limit: the holds work
    by time, as before;
  - the recognition period's kept command after a start, alike.
  - "Stopped", a boiler fault, control off, a hand-back and VT's decision unknown stay never held.
  - Tests first in `tests/core`, with the negative cases of the input boundary: the flame unknown,
    unavailable, stale, flickering on and off between steps, hot water on with the flame, the two
    holds chained with the flame going out between them; and through `control.py` with the flame
    signal fresh, stale and unavailable.
- **I26.2 ✅ The hold's length from the installation's data.** Provisional values (K4), each a named
  constant with its reason:
  - **Default:** 120 s, the hold today, until there are enough samples, and wherever VT's
    activation delay is not known (the returns cannot then be told from VT's own wait).
  - **Samples:** from the history the monitor keeps (VT's helper, the flame, hot water; the last
    7 days): each VT "off" (the helper on → off) at which heat flowed. Its **return** is the next
    "on" of the helper less VT's activation delay as configured (0 where it has none), not below
    0 — when the rooms called again. A return within 180 s counts as one; a later one, or none, is
    a true stop. An "off" where the helper's state, the flame or hot water was not known is no
    sample.
  - **The length:**
    - fewer than 20 samples: the default;
    - returns in at least 1 in 3 of the samples: the 80th percentile of the returns, rounded up
      to 10 s, within 30–180 s;
    - returns in fewer than 1 in 3: no hold (0 s) where VT has an activation delay — VT cannot
      come back sooner, so a hold only burns gas —, and 30 s where it has none, as VT can drop for
      a few seconds and come back (the owner's decision of 2026-12-09, below; it replaces the
      first draft's "fewer than 10 %: 30 s").
  - **How it moves:** worked out at the start and once a day; it moves at most 30 s a day toward
    the new value, from the default at first, so one odd day cannot swing it.
  - **Shown:** Control state's attributes — the hold in force and where it comes from (default,
    learned, the minimum, none) —, the diagnostics with the samples, the returns and their share, the AI
    assistants' **Settings** tool among the values the plugin works out, and a journal entry when
    it changes.
  - The hold through VT's activation delay (I23) keeps its own bound: VT's delay and 30 s.
  - Tests first in `tests/core` for the pure function, with the negative cases: no history, a
    short or gappy one, the helper unknown for a while, VT's delay unknown, NaN, negative or above
    600 s, the flame unknown at an "off", a clock set back, an "on" without an "off" before it,
    duplicated points; and through `control.py` that the length in force reaches `follow_vt`.
- **I26.3 ✅ J4.** The runner reads the hold in force from Control state's attribute instead of the
  constant (`devenv/j4/`: `options.py`, `vt_boiler.py`, `run.py`), so its waits follow a learned
  hold. Where the simulator can bring about a VT call that ends before the burner lights, a
  scenario checks that no ignition follows; where it cannot, the pull request's J4 section says so
  and names the tests that cover it instead.
- **I26.4 ✅ Docs.** The user guide (EN, PL) where it says VT's "off" is followed after 2 minutes;
  `technical.md` and `scope.md` (EN, PL) where they describe the hold; `test-environment.md` (EN,
  PL) for I26.3; `CHANGELOG.md` [Unreleased].

## For 0.3

- The hold's cost in the burner statistics: the burner minutes spent in holds, and the starts the
  holds saved.

## J4

To be named by the pull request, from the runner's code (`devenv/j4/*.py`): the scenarios that hold
VT's "off" and VT's activation delay (V3, V6, R19), E5, and any new one from I26.3.
