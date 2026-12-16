# Plan 0.2.5, item 2 (W30) — The heating curve drawn with the usual axes

Status: planned 2026-12-16, not started. Built only at the owner's word, through the flow of
`CLAUDE.md` ("Building a step with subagents"), on its own branch with one pull request to `dev`.
W30.1 to W30.4 can be built once this plan is approved; W30.5 waits for a test session the owner
starts. Revised the same day after an independent critique (the far marks by control's state, the
filter in °C, the summer view made a must). History once built: only the ✅ of a finished step is
added.

**Approved by the owner on 2026-12-16:** W30-D1 (a). The page's tests go to `sb-test-writer`: the
guard lets it write `frontend/src/**/*.test.ts` and `frontend/e2e/` (the owner, 2026-12-16).

## Where this comes from

- [`plan-0.2.5.md`](plan-0.2.5.md), item 2, and [`plan-0.3.md`](plan-0.3.md), W30 (the owner,
  2026-12-15): the outdoor temperature rises from left to right and the water upwards, so the
  curve falls to the right. This replaces I10's "as boiler manuals draw it, warmer on the left"
  ([`plan-0.2-i10.md`](plan-0.2-i10.md), history, left as it is).
- A draft step plan and its critique of 2026-12-15 (`research/2026-12-15-curve-axis/`,
  git-ignored); this plan takes both in, checked again on `dev` 57a9af3e (raw notes:
  `research/2026-12-16-0.2.5-small-plans-findings.md`).
- The literature check of 2026-12-15 (`research/2026-12-15-0.2.5-literature-check.md` §2.2;
  `research/literature/INDEX.md`, the SwissEnergy and EN 12098-1 rows): both directions are
  common — warmer on the left in Vaillant's VRC 720 manual, a German textbook and SwissEnergy's
  chart for digital controllers; colder on the left in Danfoss, Remeha, Weil-McLain, DOE/NREL and
  SwissEnergy's chart for analogue controllers. So no text says "as boiler manuals draw it",
  either way.

A drawing only: no value or rule of control is set, no option is added (scope §3, principle 11),
the curve's arithmetic (`core/curve.py`, `core/curve_view.py`) and the points the plugin sends do
not change.

## The owner's decisions (2026-12-15)

1. **D1 (a):** the axis keeps a short hint, now "Outdoor temperature ({unit}), warmer to the right
   — up: water ({unit})" / "Temperatura na zewnątrz ({unit}), cieplej w prawo — w górę: woda
   ({unit})".
2. **D2 (a):** each limit label goes to the end of the chart where the curve is far from its line —
   "highest" at the right (the warm end, where the curve is low), "lowest" at the left (the cold
   end, where the curve is high), each above its line.
3. **Marks past +20 °C** (the boiler's mark with control off in summer) would fall past the right
   edge: the drawn axis is stretched to the warmest mark (`plan-0.2.5.md`, item 2).
4. **D3:** the README's curve pictures retaken from the test Home Assistant in a session the owner
   starts, before the release (recommended in `plan-0.2.5.md`): left for that session (W30.5).

## Facts

Verified on `dev` 57a9af3e unless marked.

1. **One function sets the direction:** `frontend/src/curve.ts:57-63`, `place()`:
   `x = (outdoorTo − outdoor) / (outdoorTo − outdoorFrom)` — warmer to the left; its comment says
   "as boiler manuals draw a heating curve". `y` is already the usual one.
2. **Everything horizontal goes through it** (`frontend/src/curve-card.ts`): `pathOf`
   (`curve.ts:67-74`) for the saved curve, the draft and each mixing circuit's line and draft
   (`:724-737`); `pct` (`:658-661`) for "where we are", the boiler's own water (diamond), the last
   days' dots, each mixing circuit's mark and the administrator's handle (`:672-674`, `:739-749`,
   `:760-776`); the 0 °C grid line (`:665`); the x-axis labels (`:778-786`), whose `first` / `last`
   class comes from `x` itself. A comment there (`:780-781`) names "the last one (−20)".
3. **Nothing else reads the horizontal direction:** dragging the handle reads the pointer's height
   only (`curve-card.ts:430-442`, `dragTo` in `curve.ts`); the keys are ArrowUp and ArrowDown
   only (`curve-card.ts:444-453`); the card has no hover read-out; "where we are"
   (`outdoor → water`) names no side.
4. **One component draws the curve everywhere:** `SmartBoilerCurve` (`curve-card.ts:104`, tag
   `vtherm-smart-boiler-curve`) in the Boiler page's Overview (`overview.ts:307`), the VTherm
   Dashboard's tab (`dashboard-views.ts:385-395`, which renders the Overview) and the dashboard
   card (`cards.ts:29`). The dashboard module `vtherm-smart-boiler-dashboard.js` holds no curve
   code (no `outdoorTo` in it); the panel bundle does.
5. **The limit labels:** both at the right edge, above their line (`curve-card.ts:752-759`; CSS
   `:1269-1276`, `right: 2px`, `translateY(-115%)`). Flipped, the right is the warm end, where the
   curve and a floor's curve come down near the lowest line: the "lowest" label would sit on their
   ends (inferred from the geometry of `docs/images/curve-en.png`, not rendered).
6. **Marks outside the drawn range:** the outdoor axis ends at +20 °C (`chartFor`,
   `curve.ts:45-55`); `place()` does not clamp; `.plot svg` has `overflow: visible`
   (`curve-card.ts:1074-1080`) and the marks are positioned spans. Today a mark warmer than +20 °C
   falls past the *left* edge and one colder than the chart's start past the *right*; flipped,
   the warm one goes past the right edge, out of the card, and the cold one past the left, over
   the water axis' labels (`.yaxis`, `:1053-1057`, beside the plot).
7. **The chart's range is also what the plugin is asked for:** the saved curve over `chartFor`'s
   outdoor range (`curve-card.ts:231-236`); the mixing circuits' curves keyed by `chartFor`'s
   `outdoorFrom` (`:219`); a fixed water's line spans the chart it is given (`fixedLine`,
   `curve.ts:433-440`, called with `chartFor`'s chart through `mixingDrawn`, `:652`). The drawn
   chart is `chartWith(chartFor(...))`, which stretches only the water (`curve.ts:452-456`). The
   curve command takes outdoor temperatures from −40 to +40 °C (`websocket_api.py:433`).
8. **The axis text:** `custom_components/vtherm_smart_boiler/frontend/translations/en.json:221`
   "Outdoor temperature ({unit}), colder to the right — up: water ({unit})", `pl.json:221`; the
   page has only these two languages. The frontend's texts have a parity and a no-empty test
   (`frontend/src/localize.test.ts:63-77`), no unused-key test.
9. **The test that fixes the direction:** `frontend/src/curve.test.ts:51-57` only. No other test
   asserts an `x`; the browser checks (`frontend/e2e/checks.mjs`) check layout, not where a point
   falls.
10. **The committed bundle** is checked by CI (`npm run build`, then a diff of
    `custom_components/vtherm_smart_boiler/frontend/`, `.github/workflows/tests.yml:169-182`). It
    is built only where `frontend/node_modules` is a real folder, not a link (the owner's rule).
11. **The page's preview** has no summer view: `frontend/preview/index.html:85-95` sets
    `curve_outdoor_now` to 3.4 / 3.8 °C.
12. **Who may write what** (the guard, `.claude/agents/hooks/sb_guard.py:26-45`, on this machine):
    the coder's role writes `frontend/src/` (the vitest files are there) and
    `custom_components/` (the frontend's translations and the bundle); the test writer's role
    writes only `tests/`; no subagent role writes `frontend/preview/`, `frontend/scripts/` or
    `frontend/e2e/`.
13. **Docs that name the direction:** `README.md:103` ("drawn as boiler manuals draw it"),
    `README.pl.md:108`; the user guide's Overview row, EN `docs/en/user-guide/user-guide.md:1439`
    ("warmer on the left, colder on the right"), PL `docs/pl/user-guide/user-guide.md:1508`. The
    pictures `docs/images/curve-en.png`, `curve-pl.png` are real screenshots from a test Home
    Assistant (298797b6, 2026-12-12). No other current document names the side.
14. **"Where we are" by control's state.** With control on and deciding, `whereNow`
    (`curve.ts:101-108`) gives the outdoor temperature and the water control decided, whatever
    the outdoor value: the line under the curve reads "where we are: <outdoor> → <water>"
    (`curve-card.ts:676-683`, `:698`). With control off (or on but not deciding), `curveOff`
    (`curve.ts:133-137`) gives the curve's water at `curve_outdoor_now` through `waterAt`
    (`:375-384`), which is `null` outside the plugin's points (they end at +20 °C); with no curve
    water nothing is "shown" (`curve-card.ts:644-645`), and the line under the curve is `offText`
    (`:325-336`): only the boiler's own water ("the boiler sets …", `curve.where_boiler`), the
    outdoor temperature not named. The boiler's diamond is drawn wherever the outdoor value and
    the boiler's water are known (`:673`).
15. **Units:** every outdoor value the card draws is in °C by then — the control state's
    attributes through `attributeCelsius` (`curve.ts:101-116`), entities through `entityCelsius` /
    `celsiusOf` (`units.ts:57-77`); only the axis labels are turned into the shown unit
    (`axisTicks`, `curve.ts:85-88`, °F labels on 20 °F steps).
16. **J4:** `devenv/j4/page_checks.py:70-82` (`curve_problems`) checks the plugin's points as data;
    DB1 (`devenv/j4/vt_dashboard.py`) mounts the dashboard's pages and checks they show without
    errors. Nothing in `devenv/j4/*.py` reads where a point or a label is drawn.

Assumed: none that the steps rely on.

## The stretched axis — the rule

From decision 3 and fact 6. One pure function in `curve.ts`, e.g.
`chartAcross(chart: Chart, outdoors: number[]): Chart`, beside `chartWith`:

- it takes the outdoor temperatures of the marks drawn: "where we are", the boiler's own water
  (diamond), the last days' dots, each mixing circuit's mark; the handle stands at the design
  point, always inside;
- non-finite values (NaN, ±Infinity) are left out;
- the warm end moves only for a mark warmer than `outdoorTo`: to `floor(warmest / 5) × 5 + 5`
  (+23 °C → +25; +25 °C → +30, so a mark is never on the edge), at most +40 °C; the cold end
  likewise for a mark colder than `outdoorFrom`, to `ceil(coldest / 5) × 5 − 5`, at least −40 °C.
  The cold end is part of the same rule because the flip moves a cold mark over the water axis'
  labels (fact 6);
- with no such mark, or a chart whose own range is not finite or not `from < to`, it gives the
  chart back unchanged;
- a mark outside −40…+40 °C (a broken sensor) is not drawn and does not move the axis: the card
  leaves it out in °C, on the values after `attributeCelsius` / `celsiusOf` (fact 15), before it
  calls `chartAcross`; `chartAcross`'s own clamp at ±40 °C is the second guard. With control on,
  "where we are" still says its numbers in words (fact 14, unchanged); with control off the curve
  has no water there, so the line names only the boiler's own water (fact 14, unchanged).

It stretches the **drawing** only (W30-D1 below): the plugin is asked for the same points over the
same range as today (fact 7).

## For the owner

- **W30-D1 🔒 The curve's line on a stretched axis.** (a) *Recommended:* the lines end where the
  plugin's points end, at +20 °C (and at the chart's own cold end); only the axis stretches, with
  its ticks and grid. Nothing changes in what the page asks the plugin; a fixed water's line
  stays as long as the main curve. (b) The page asks the plugin for the curves up to the
  stretched end, so the lines reach the edge; the asks are then keyed by the stretched range too,
  and asked again each time a mark moves the axis to another 5 °C step. (a) keeps the change to the
  drawing and needs no new ask; with control on in summer, "where we are" past +20 °C stands
  beyond the line's end, at the water control decided, which is what it is. W30.1 holds for this
  answer; nothing else does.

## Steps

| Step | What | Who | Proof |
|---|---|---|---|
| **W30.1** ✅ | `frontend/src/curve.ts`: `place()` gives `x = (outdoor − outdoorFrom) / (outdoorTo − outdoorFrom)`; its comment says the usual axes — colder on the left, warmer on the right, water up, the curve falls to the right — the owner's choice of 2026-12-15, replacing I10's. `chartAcross` as the rule above says, with its comment. `chartFor`'s comment ("up to 20 °C outdoors") names the stretch. `frontend/src/curve-card.ts`: the drawn chart is `chartAcross(chartWith(chartFor(settings), …), marks)` with the marks of the rule; a mark outside −40…+40 °C, judged in °C on the converted values (fact 15), left out of the drawing and out of the marks given to `chartAcross`; the "lowest" label gets a class of its own (e.g. `limit-label low`) with `left: 2px; right: auto`, and a CSS comment why (D2 (a)); the comment at `:780-781` names no side ("the first and the last label end inside the chart"). The axis text (`curve.axis`) in `custom_components/vtherm_smart_boiler/frontend/translations/en.json` and `pl.json` as decision 1 gives it, word for word. Nothing else changes: `pathOf`, `dragTo`, the asks (`:219`, `:231-236`), `fixedLine` | `sb-coder` (frontend, its translations) | `npm run check`; W30.2's tests |
| **W30.2** ✅ | The tests below, from this plan and not from W30.1's code: `curve.test.ts` l. 51-57 rewritten, the stretch's and `place()`'s cases added; the card's tests in happy-dom in a new file (e.g. `frontend/src/curve-axis.test.ts`), with fixtures like those of `curve-circuit.test.ts` (the administrator, the preview) and `mixing-views.test.ts` (`curveCard`, mixing circuits). The vitest files live in `frontend/src/`, outside the test writer's guard (fact 12; it matches paths by prefix, so `frontend/src/*.test.ts` cannot be allowed without `frontend/src/` as a whole): a separate agent with the coder's role writes them, in its own worktree, and is given this plan only. The owner may instead widen the tests role's guard to the vitest files; until then this fallback holds | a second `sb-coder` (tests only) | `npm test` in `frontend/` |
| **W30.3** ✅ | The main session: merges W30.1 and W30.2; builds the bundle where `frontend/node_modules` is a real folder (`npm ci` from the lock file, packages consented 2026-11-18, 2026-12-06, 2026-12-07), commits the changed files under `custom_components/vtherm_smart_boiler/frontend/`; runs the full checks of `CLAUDE.md` (core tests, the other tests, `ruff check .`, `ruff format --check .`, `mypy`) and `npm run check`, `npm test`, `npm run e2e` (T2, T3: the layout at 1280 and 390 px, the VTherm Dashboard 0.3.1 included); `npm run screenshots` and a look at the curve views (`desktop-en-control-on`, `desktop-pl-control-off`, `phone-en-control-off-dark`, `desktop-en-fahrenheit-control-off`, `frontend/scripts/screenshots.mjs:143-148`) and the preview with the handle: the curve falls to the right, the end labels inside the chart, each limit label clear of the lines' ends. **The summer view, required** (the main session's own files, fact 12; the browser checks cannot see a stretched axis, as they check layout, not where a mark falls): `frontend/preview/index.html` takes `?off=1&summer=1` — control off, `curve_outdoor_now` at 26 °C, and one of the last days' dots at −28 °C — and `frontend/scripts/screenshots.mjs` gets its view (e.g. `desktop-en-summer-control-off`, 1280 × 900, `?lang=en&off=1&summer=1`, `curve: true`) in the list looked at: the axis runs from −30 to +30, the diamond and the −28 °C dot inside the plot, nothing over the water axis' labels or past the card's right edge | main session | CI's bundle check; T2, T3; the pictures looked at, the summer view's among them |
| **W30.4** ✅ | Docs, EN and PL in the same change (below), and the changelog | `sb-docs-writer` | `sb-docs-critic` |
| **W30.5** 🔒 | `docs/images/curve-en.png`, `curve-pl.png` retaken (decision 4): in a test session the owner starts, once this change is deployed there, the same view and size as 298797b6's (1192 × 539, the curve card with a floor circuit); a pull request of its own, before the release. Not built in this plan's pull request, whose description says the pictures follow. The same session retakes `docs/images/overview-en.png` and `overview-pl.png`, which still show "Control (experimental)" ([`plan-0.2.5-experimental.md`](plan-0.2.5-experimental.md), X.5), once item 1 (W31), which changes the page's texts, is deployed too | main session, in the owner's session | the owner looks at them |

W30.1 and W30.2 run side by side; W30.3 after both; W30.4 beside W30.3.

## The tests

The change touches one input boundary: the marks' outdoor temperatures now decide the drawn
range. Their sources — the control state's attributes, the recorder's dots, the mixing circuits'
state — are tested where they enter (`curve.test.ts` `whereNow`, `curveOutdoorNow`,
`pastDecisions`; `mixing-views.test.ts`; `units.test.ts`; `plan-0.2-i19.md`). Nothing reaches
control or the boiler: the outcome asserted is the drawing.

**`place()` and `pathOf`** (`curve.test.ts`):

- on the chart −20…+20 °C, 15…75 °C: `place(chart, −20, 75)` = `{x: 0, y: 0}`,
  `place(chart, 20, 15)` = `{x: 1, y: 1}`, 0 °C at `x = 0.5`; on `chartFor` with
  `design_outdoor: −22` (−30…+20): 0 °C at `x = 0.6`, −22 °C at `x = 0.16`; `y` as before for the
  same water;
- `pathOf(chart, [[−20, 75], [0, 45]], 1000, 280)` = `"M0.0 0.0L500.0 140.0"`; a falling curve's
  `y` grows to the right; one point gives one `M` and no `L`; an empty list `""`;
- outside the range, no clamping: +25 °C gives `x > 1`, −35 °C `x < 0`;
- `dragTo` unchanged (its tests at `curve.test.ts:262-275` stay as they are).

**The stretch** (`curve.test.ts`, `chartAcross`), each positive and negative:

- no marks, or all inside → the same chart (by value);
- +23 °C → `outdoorTo` 25; +25 °C → 30; +20 °C exactly → unchanged; −23 °C on −20…+20 →
  `outdoorFrom` −25; both ends at once;
- +60 °C, −70 °C → at most +40 / −40;
- NaN, +Infinity, −Infinity among the marks → left out; only non-finite marks → unchanged;
- a chart given with `outdoorFrom ≥ outdoorTo` or a NaN end → returned unchanged, no throw;
- the result always has `outdoorFrom < outdoorTo`; the water range is never touched.

**The card in happy-dom** (the new file):

- the x-axis labels in DOM order: rising numbers and rising `left` percentages; the first (−20)
  with class `first` at 0 %, the last (+20) with `last` at 100 %;
- the main curve's path starts at `M0.0 …` and its last point is lower on the screen than its
  first; a mixing circuit's own line likewise;
- "where we are" at +3 °C right of the middle; the handle at the hardest frost (−15 °C, the
  administrator's preview) left of it; with `design_outdoor: −22` the 0 °C grid line at 60 % of
  the width;
- the "lowest" label has the `low` class and the "highest" not; the card's styles (read from the
  component's static styles, as `settings-spacing.test.ts` does) give `.limit-label.low`
  `left: 2px` and `right: auto`; with no lowest water entered (`hard_min: null`) the "lowest —"
  label still has `low`; with the water limits crossed (`hard_min` above the caps, so the lowest
  equals the highest) both labels are drawn, at opposite ends;
- the axis text in English and in Polish as decision 1 gives it, word for word, and neither text
  contains "colder to the right" / "zimniej w prawo";
- with control off and `curve_outdoor_now` at +26 °C (the boiler's water known): the axis reaches
  +30 (a label "30" with class `last`), the boiler's diamond has `left` below 100 %;
- with control off and `curve_outdoor_now` at +55 °C (fact 14: no curve water there): the
  diamond is not drawn, the axis still ends at +20 (a label "20" with class `last`, none above
  it), the line under the curve names the boiler's own water (`curve.where_boiler`'s text with its
  value), no throw; at NaN: no diamond, the axis unchanged, no throw;
- with control on and `curve_outdoor` at +55 °C (`whereNow`, a decided `target`): the "where we
  are" dot is not drawn, the axis still ends at +20, and the "where we are" line still names
  +55 °C and the water in words; at −55 °C likewise, the axis still starting at its own cold end;
- a last days' dot at −28 °C on a −20…+20 chart: the axis starts at −30 and the dot's `left` is
  at or above 0 %;
- in °F (`units.test.ts`' set-up, Home Assistant's unit °F, the attributes in °F): with control
  off and `curve_outdoor_now` at 80 °F (26.7 °C), the drawn axis is stretched to +30 °C (86 °F) —
  the last label with class `last`, the diamond's `left` below 100 % — and the labels, in °F,
  rise left to right; at 131 °F (+55 °C) the diamond is not drawn and the axis ends at its usual
  warm end (+20 °C), which shows the filter works on the converted value, not on the raw °F
  number.

**Browser:** the existing T2, T3 layout checks, run in W30.3; they check layout, not where a mark
falls, so they do not show the stretched axis. That is seen in W30.3's required summer view
(`?off=1&summer=1`) and its screenshot, looked at; the direction and the stretch are fixed by the
happy-dom tests. No new automated browser check.

## J4

None. No scenario in `devenv/j4/*.py` can show where the curve or a label is drawn (fact 16):
`curve_problems` checks the plugin's points, which do not change, and DB1 only mounts the pages.
What covers the change: the unit and happy-dom tests (W30.2), CI's bundle check, T2 and T3 with the
screenshots looked at, the summer view's among them (W30.3), and the owner's look at W30.5's
pictures.

## Docs to change

- `README.md:103`, `README.pl.md:108`: the sentence on the curve — e.g. "drawn as an ordinary
  chart: the outdoor temperature rises to the right and the water upwards, so the curve falls to
  the right" / "narysowana jak zwykły wykres: temperatura na zewnątrz rośnie w prawo, a woda w
  górę, więc krzywa opada w prawo". The pictures follow in W30.5.
- `docs/en/user-guide/user-guide.md:1439`, `docs/pl/user-guide/user-guide.md:1508`: the Overview
  row — "drawn as boiler manuals draw it: warmer on the left, colder on the right" becomes the same
  words as the README's, adding "some boiler controllers draw it the other way round" / "niektóre
  sterowniki kotłów rysują ją odwrotnie". Item 1 (W31) changes the same row: the main session
  merges whichever comes second.
- `CHANGELOG.md`, `[Unreleased]`, **Changed**, in the owner's format: "Heating curve: drawn as an
  ordinary chart — the outdoor temperature rises to the right and the water upwards, so the curve
  falls to the right; the axis says "warmer to the right"; a mark warmer than +20 °C or colder than
  the chart's start widens the axis instead of falling outside the card. Before, it was drawn
  warmer on the left, as some controllers draw it, and such a mark fell outside the chart." No
  pull request numbers or step codes. W30 removes no attribute, so it has no **Diagnostics** item.
- `docs/en/development/plan.md` and `docs/pl/development/plan.md`: this step plan listed beside
  `plan-0.2.5.md` (the plans' list, EN l. 432).
- Not changed: `plan-0.2-i10.md` and every other plan or report (history); scope and the technical
  description, which name no side; `docs/en/specification/literature.md`, which records the
  sources of the plugin's values and rules — a drawing convention is neither (the sources stay in
  `research/literature/INDEX.md`).

## Out of scope

- The curve's arithmetic, the `vtherm_smart_boiler/curve` command and its points, the water axis
  (`chartWith`), the chart's default range.
- Asking the plugin for points past +20 °C (W30-D1 (b), if not chosen).
- The other charts: the time axes and the Analyses tab's chart, which already rises left to right
  (`analyses-view.ts:155-158`).
- Any option to choose the direction: one drawing for everyone (the owner, 2026-12-15).
- The README's pictures within this pull request (W30.5).
