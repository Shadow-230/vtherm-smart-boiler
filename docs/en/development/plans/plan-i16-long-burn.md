# Plan 0.2, step I16 — Why the boiler did it: the long burn put right, its evidence, the starts and the zones that cannot call

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

## Where this comes from

On 2026-12-01 the owner asked for the long-burn sensor's three "water too cool" runs on their own installation to be analysed on real data. A read-only session replayed the plugin's own rule on its own stores. All three were false as a curve signal:

- a neighbour's open window;
- twice a rounding error;
- a slow underfloor room.

A second study asked whether room relations are worth a plugin. Verdict: a smaller one, separate from Smart Boiler, later.

The owner then asked for:

- the long burn's rule to be put right;
- every such event to show where it comes from, not only that it happened;
- frequent starts to be traced to their cause, VT's thresholds included;
- the zones that cannot call the boiler by themselves to be shown.

The reports and the session's notes: `research/2026-11-30-settings-rework-decisions.md` (git-ignored). The reports themselves stay in the testing session's folder, with the house's names.

## The owner's decisions (2026-12-01)

1. **The long burn's rule is put right**, as the analysis proposed:
   - the comparisons with the thresholds have a tolerance;
   - a room whose target was raised recently is left out;
   - a flame-off while nothing asks for heat ends a run;
   - underfloor rooms are judged over a longer window or by their rate of rise;
   - runs are counted per burning run;
   - the samples taken while the tank charges are left out.
2. **Windows: the whole house does not stop for a short airing.**
   - The room with a window open is left out, and after the window closes until it is back near its temperature before the opening.
   - A window open longer than a threshold (about 10 min, longer than a usual winter airing; checked against published airing advice before it is used) in any counted room pauses the "water too cool" judgement, with a hold after it closes: until that room is back near its earlier temperature, at most about 1 h for a radiator room and about 6 h for an underfloor room (the analysis saw 5–13 h after long airings of a floor). Only that information pauses; heating and control never wait on it.
   - A room that falls short while another room's window is open, or within the hold, is tagged "perhaps a neighbour's window".
   - Which rooms affect which is not known to the plugin. When `vtherm_api` carries it (a "zone disturbed" field, to be asked of VT's author once the room-relations plugin starts), only the rooms affected are left out instead of the pause. Smart Boiler exposes no interface of its own for it ("we must agree it with VT's API; for now no leg is needed").
   - **Where windows are read** (the owner's rule: through the API, with the exceptions the rule names): VT holding the zone off for a window (`hvac_off_reason`, a member `vtherm_api` declares); VT's automatic window detection (the event `vtherm_api` names, `WINDOW_AUTO_EVENT`); the window sensor the thermostat's `entry_infos` names, the user's own device, its state read from Home Assistant (the exception since I12). Since when a window is open: the sensor's last change, else when the plugin saw it.
3. **"Water too cool" needs the shortness spread over the house:** more than one room, or a share of them. One short room in an otherwise satisfied house is that room's own finding: check its emitter, valve or window. It is not the curve's.
4. **The why of an event.**
   - At the moment of judgement the plugin keeps the evidence for:
     - the long burn;
     - "rooms keep calling";
     - frequent starts.
   - The journal shows it under the entry, unfolded on demand, with "show on the chart" where the moment is within the last 24 h.
   - The diagnostics carry the same.
   - The evidence is kept only at the event, never at every look.
5. **Frequent starts by their trigger:**
   - VT called the boiler: the helper switched on, with the zones active then and their duty, and the call's length;
   - the burner restarted while VT kept calling: the minimum output above the load, or the curve;
   - after hot water.

   Where short VT calls with one or few zones dominate, the warning, the diagnosis's starts rows and the journal's why name VT's set-up (its device threshold, its power threshold, its activation delay, the zones' cycle and minimal activation) and point to the page's VT tile. Where the burner's own restarts dominate, they point to the boiler's minimum against the load, or to the water.
6. **VT's two thresholds are read** from the number entities the user picks (I14.12), as an exception to "VT's data only through `vtherm_api`" (`vtherm_api` 0.13.1 has neither them nor a window state): for the analyses and the advice only, never for control. `CLAUDE.md` says so. The request to VT's author (later, with the room-relations plugin) asks for both in the API; the exceptions go once it has them.
7. **Zones that cannot call the boiler by themselves:**
   - From VT's power for each thermostat against VT's power threshold (VT calls when the active power reaches it), and the device threshold apart: say for each zone "never alone", "alone from X % demand" or "yes".
   - Measure how long such a zone waits at full demand while the boiler is not called.
   - Information only.
8. **Room relations are a separate plugin, later** (`research/2026-12-01-prompt-room-relations-analysis.md` and its report): openings without a window sensor, neighbours' reactions, a "house disturbed" signal, the neighbour map as a diagnostic. Smart Boiler may later read its signal, where the user picks it. Not in this step.

## Steps

| Step | What | Proof |
|---|---|---|
| **I16.1** ✅ | The long burn's rule (decisions 1–3) in `core/long_run.py`, with the tolerance where `core/controller.py` compares a room with its thresholds | core tests replaying the analysis's cases: the 0.2 rise, the 0.3 deficit, a raised target, a neighbour's window (with and without relations known), one room against a satisfied house, a slow underfloor recovery, request cycles stitched by the gap, a tank charge, a flicker counted once |
| **I16.2** ✅ | The why (decision 4): the snapshot, kept with the journal's entry, the page's unfolding and "show on the chart", the diagnostics; the long burn and "rooms keep calling" first | core and integration tests; vitest; the screenshots |
| **I16.3** ✅ | The zones that cannot call (decisions 6, 7): the thresholds read from the picked entities, each zone's power from what VT hands over; a per-zone answer and the wait; shown on the page | core and integration tests; vitest |
| **I16.4** ✅ | Frequent starts by their trigger (decision 5), on the why of I16.2 and the thresholds of I16.3 | core tests per trigger; integration tests |
| **I16.5** ✅ | The documents, English and Polish: the user guide, the scope; `CLAUDE.md`'s exception (decision 6); the changelog under `[Unreleased]` | — |

One pull request to `dev` at the end, as I15. Its "J4 impact" is named from the runner's code.
