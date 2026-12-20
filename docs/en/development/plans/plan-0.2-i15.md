# Plan 0.2, step I15 — The settings and the page after the owner's look at the beta

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

## Where this comes from

On 2026-11-30 the owner updated their own installation to 0.2.3-beta.3, sent its diagnostics and
went through the settings and the Boiler page. The update itself went cleanly (no repair issue,
the start from the history's copy in 0.2 s, the converted curve on the boiler's own water). Their
conclusion: "too many parameters at once in one place", every text too long and complicated, and
a verdict that contradicts what the plugin is for. The J4 run on `qas` 65d4f8d left three findings
in the test pack (L28, L29, F28). The notes of the session:
`research/2026-11-30-settings-rework-decisions.md`, `research/2026-11-30-owner-beta3-diagnostics-review.md`.

## The owner's decisions (2026-11-30)

1. **Boiler signals in panels**, one per set of functions, each shown only where it makes sense:
   Heating, Hot water, Faults and safety, Gas and power, Wired thermostat.
2. **The Boiler section goes**: each of its fields moves to the panel it belongs to. "Boiler
   technology" moves from the control mode to the connection, beside the boiler type; "Hot water
   has priority" to the Hot water panel.
3. **The monitor's thresholds** (the flue-gas limits) are alarms: they move to Faults and safety,
   and so does each circuit's "too hot" alarm. The rest of a circuit stays with the circuit.
4. **Freshness limits:** the plugin decides them — today's automatic limits are the base — and the
   user cannot change them. The form goes; a stored limit is dropped at the update.
5. **Control behaviour** becomes "Link with Versatile Thermostat" (VT's helper and its two
   thresholds); the "off" setpoint moves to the control mode. **Alarm reactions** become "When the
   boiler does not listen or another controller drives it", in plain words; the third field (after
   the external-control switch) only at the advanced level. Defaults unchanged.
6. **The level of detail** comes first, on a first screen "General".
7. **The Boiler page in the sidebar** is no setting: the options item (title, icon, administrators
   only, shown) goes; the page keeps a fixed name and icon and is shown or hidden by the device's
   switch, as today. Whoever wants another name, icon or order builds a dashboard from the
   plugin's cards, where all of that is Home Assistant's own (the user guide says how). The order
   and hiding in the sidebar are Home Assistant's own anyway. A stored title or icon returns to
   the default at the update.
8. **Every screen shows the state now first**, then what can be changed. No mockup.
9. **Texts:** every field one sentence on what it does and one on what a wrong value risks;
   details move to the user guide. The same for sections, repair issues and the page.
10. **The verdict goes** (option A): no "worth enabling" or "not worth enabling" any more — a
    control plugin does not argue against itself. Its figures stay as a diagnostic screen, each
    with a plain text of what it means; no source codes on the card.
11. **The schematic's pumps:** the boiler's pump always on the supply between the boiler and the
    hot-water valve. One circuit with both radiators and underfloor rooms: that pump only, the
    circuit's tee as today. Separate circuits without a mixer: the boiler's pump and one before the
    underfloor circuit. With a mixer: the boiler's pump and one before each mixed circuit.
12. **The curve card with control off:** "where we are" at the outdoor the curve would use now and
    the curve's water there, with the boiler's own water now as its own mark; the 7 days' dots from
    the boiler's own setpoint against the outdoor, hourly, from the recorder. Under control, as
    today. The x axis's last label not cut.
13. **Hot water stays out of the start counts** — checked, already so: only heating burns count
    (`core/metrics.CH_KINDS`); without a hot-water signal the split is a guess, and the diagnostic
    screen says so.
14. **What the plugin exposes through `vtherm_api`:** parked.
15. **The order:** the test fixes, then the settings and the page, then the device templates. All
    in one pull request to `dev` ("do all the corrections, then a pull request to dev").

## Steps

| Step | What | Proof |
|---|---|---|
| **I15.1** ✅ | The test pack: T4/T5 read the rooms from the page's data, not the redacted diagnostics (L28); B1/B3/B5/B6 compare the copy's burns within 1 s (F28); the raise in Z1/Z4/Z5/Z6 timed from the ask, a late raise its own finding, the plugin's "Heat now:" lines kept in the diagnosis (L29); the Polish test report's entries (m) and (n) | in-process tests showing each check failing on its fault |
| **I15.2** ✅ | The Boiler page: the pumps (decision 11); the curve card with control off (decision 12) | vitest; the screenshots with the overlap check |
| **I15.3** ✅ | The diagnostic screen instead of the verdict (decisions 10, 13): the `verdict` sensor keeps its entity and history, named "Boiler diagnosis", its state the boiler's own condition — fine, worth a look (a problem found), or not enough data — never a word on enabling control; the control sensor's `verdict` attribute and the "changed by control" notes go; every reason's text says plainly what the figure means | core and integration tests; vitest |
| **I15.4** ✅ | The settings' structure (decisions 1–8): the menu, the panels, the moves, the drops (options minor 31: the freshness limits and the sidebar's settings removed), each screen's state first; the setup flow the same; the J4 runner's walk (`devenv/j4/walk.py`, `options.py`, `setup_instance.py`) and its in-process test follow. Stored option keys stay where they are: a form reads and writes its section, so nothing else moves | `config_flow.py` 100 %; every module ≥ 95 %; `test_j4_walk.py` |
| **I15.5** ✅ | The texts (decision 9): every option, section, repair and page text, English and Polish | the translations' parity test; a length check on field descriptions |
| **I15.6** ✅ | The documents: the user guide's settings and the dashboard from the cards, the scope, the changelog under `[Unreleased]` | — |

The pull request's "J4 impact": every scenario whose setup or walk goes through the options flow,
named from the runner's code at the end.
