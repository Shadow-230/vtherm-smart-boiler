# Plan W38 — The burner's modulation in the dashboard's "The last 24 h"

Status: where this item stands is on [the board](../plan.md).

Plainly: the Smart Boiler page shows the burner's modulation in a card of its own: the value now
or **Burner off**, the highest value, the mean while burning, and the range on a 0–100 % chart.
The VTherm Dashboard's Overview does not show it. W38 puts that card at the bottom of the
plugin's widget **The last 24 h**, in the same box, under the day's charts and their scrubber.
It follows the moment picked or played on the charts, and it goes on with the day while the
widget is open. The recorder is read once, as today. Where no modulation signal is picked, the
widget stays as it is. The plugin's own page, the dashboard's Smart Boiler tab and the user's own
cards keep their order and look. Only the page's code changes. Nothing changes in control or in
what is written to a boiler.

## Start here

The plan is written; it waits for its critique and the owner's approval (🔒, W38.A). The owner
settled the item's form on 2026-12-22 (below). W38-D1 to W38-D6 are settled from the code, the
house rules and published sources; the owner may overrule each. No other decision is open.
After the approval: W38.1 and W38.2 side by side, then W38.3, W38.4 and W38.5.

## Where this comes from

- The record of W38 in [`plan-0.3.md`](plan-0.3.md) (the owner, 2026-12-19): the dashboard's main
  page shows the burner's modulation chart too, between the plugin's last 24 h and the outdoor
  temperature. The record proposed a fourth widget, with one open decision (🔒): what a widget
  shows without a modulation signal.
- The board's row, "0.3 · W38 · The burner's modulation chart in the VTherm Dashboard; proposed,
  one open decision (🔒)" (`docs/en/development/plan.md:33`, the Polish twin `:33`).
- [`plan-i14-first-configuration.md`](plan-i14-first-configuration.md) (the modulation card),
  [`plan-i18-time-ranges.md`](plan-i18-time-ranges.md) (the range and its picker),
  [`plan-vd-vtherm-dashboard.md`](plan-vd-vtherm-dashboard.md) (VD3, the widgets; decision 8, a
  widget shows only while the plugin runs) and [`plan-u-dashboard-ui.md`](plan-u-dashboard-ui.md)
  (U5, the widgets' sizes; T1 to T4, the tests). None of their rules changes.
- Raw notes: `research/2026-12-22-w38-dashboard-modulation-notes.md` (git-ignored).

## The owner's decisions (2026-12-22)

1. **W38 is built now, for the next release**, not in 0.3. Its record in `plan-0.3.md` moves to
   "The next release", and its board row (English and Polish) moves with it (W38.0).
2. **The form is (b): the modulation chart at the bottom of the widget "The last 24 h"**
   (`DashboardDay`, `frontend/src/dashboard-widgets.ts`), not a fourth widget. The record's
   fourth widget is not built.
   - It sits in the same card, under the timeline, its state bars and its scrubber. So it comes
     before whatever follows the widget on the dashboard (on the owner's dashboard, the
     dashboard's own outdoor tile).
   - It follows the scrubber and play, as on the plugin's page. The recorder is read once.
   - It is not shown where no modulation signal is picked: the widget has the installation, so
     it knows. **The record's open 🔒 decision falls away**: no widget's visibility is decided by
     the dashboard from Home Assistant's states, and the plugin tells the browser nothing new. The
     record's second open point (whether the two widgets are linked) falls away too: one card,
     one scrubber.
3. The plugin's own page, the dashboard's Smart Boiler tab and the user's own cards keep their
   order and look: the modulation above the day's charts, under the range picker.

## Facts

Verified by reading the code on `qas` 13eb2e8f; nothing was run. Page files are under
`frontend/src/` unless named otherwise.

### The overview and its parts

1. **The parts.** `PARTS = ["status", "schematic", "curve", "timeline", "modulation"]`
   (`overview.ts:46`); `HISTORY_PARTS = ["timeline", "modulation"]` (`:50`). PARTS' order is not
   the order drawn: `render` (`:284-355`) draws, in a fixed template, the status (`:305`), the
   installation (`:306-315`), hot water (`:316`), the curve (`:317-321`), the range picker where
   `picker` is set and a history part is shown (`:322-324`), the modulation (`:325-337`), then the
   timeline (`:338-353`).
2. **Who mounts the overview.** The page's panel, with no `parts` (the default PARTS) and
   `picker` (`panel.ts:204-212`); the dashboard's Smart Boiler tab, `.parts=${PARTS}` and `picker`
   (`dashboard-views.ts:386-395`); each of the user's cards, its one part (`cards.ts:26-32`,
   `:110-115`); the widget **The last 24 h**, `plain` and `.parts=${["timeline"]}`
   (`dashboard-widgets.ts:1164-1178`). Only the widget sets `plain` on the overview.
3. **The timeline's hint.** The timeline gets `.alone=${this.parts.length === 1}` (`overview.ts:348`)
   and shows `timeline.hint_alone` where it is alone, else `timeline.hint` (`timeline-card.ts:316`).
   `hint`: "Scroll or play it back: the tiles, the schematic, the curve and the modulation show that
   moment. …"; `hint_alone`: "Scroll or play it back: the charts, the boiler's states and the
   legends show that moment. …" (`custom_components/vtherm_smart_boiler/frontend/translations/en.json:299-300`,
   `pl.json` the same lines). With two parts, `length === 1` would turn the widget's hint into
   `hint`, which names the tiles, the schematic and the curve the widget does not have.
4. **One read, kept current.** `willUpdate` (`overview.ts:120-146`) reads the range's window from
   the recorder once where any history part is shown (`:133-141`), and while the window ends now
   keeps it current from the states Home Assistant sends, with `advanceHistory` — no further
   query (`:142-145`). The entities read are `watchedEntities(installation)`
   (`timeline.ts:33-57`), which holds every picked signal (`:49`). So the modulation's entity is
   in the widget's read today already: adding the part adds no read and no entity.
5. **The scrubber and play.** The timeline sends `at-change` (`overview.ts:351`); the overview
   keeps `at` and hands it to the modulation (`:332`), with the states at that moment (`.hass=${shown}`,
   `:327`, `shown()` at `:197-201`). Play moves the same `at`. The modulation draws a cursor and the
   moment's value (`modulation-card.ts:180-189`).

### The modulation card

6. **No signal picked.** `modulationNow` returns `not_mapped` where
   `installation.signals.modulation` is empty or missing (`modulation.ts:20-25`). The card then
   shows its own box with its title and `modulation.not_mapped`, "The boiler's modulation signal is
   not picked: pick it in the plugin's settings, under Heating." (`modulation-card.ts:87-93`;
   frontend `en.json:765`). The field is the installation answer's `signals.modulation`, the entity
   the user picked for the signal `modulation` (`websocket_api.py:283`; `core/signals.py:34`). The
   page types `signals` as `Record<string, string>` (`types.ts:133`), and `installationOf` checks
   only that `signals` is a mapping (`errors.ts:87-96`). A truthy id that is no string (a number,
   an object, from an older or broken answer) passes `!id` and reads as `unknown` ("—").
7. **Readings.** The value now is `numberOf(state)` (`modulation.ts:28`): `null` for `unknown`,
   `unavailable`, `none`, an empty string, or anything that is not a finite number
   (`format.ts:5-12`); the card then shows "—", never 0 (`modulation-card.ts:79-81`, `:102`). The
   flame `off` shows **Burner off** (`modulation.ts:27`). The history's values go through
   `numbers` (`timeline.ts:307-313`): `null` where not a finite number, so the line breaks there.
   Without a flame signal, the hint is `hint_no_flame` and there is no mean (`modulation.ts:56-63`;
   card `:106`). Nothing recorded: `modulation.no_history` (`:129-131`); the read failed:
   `modulation.error` with `role="alert"` (`:127-128`), as the timeline does for the same read.
8. **Outside 0–100 %.** The figures show the value as reported (`percent`, `:79-81`); the line,
   the area and the highest mark are drawn at the chart's edge (`place`, `modulation.ts:125-129`;
   `height`, `modulation-card.ts:142`). This is the page's rule today, and it stays.
9. **Its box.** The card always draws its own box (`.card`, `modulation-card.ts:206-214`). The
   timeline and the schematic drop theirs where the element has the attribute `plain`, by CSS
   alone (`:host([plain]) .card`, `timeline-card.ts:646-654`; `schematic-card.ts:248-249`); the
   modulation card has no such rule. Its heading is `h3`, 16 px, semi-bold (`:215-219`), the same
   as the timeline's (`timeline-card.ts:663-667`).
10. **Narrow.** The figures wrap (`.figures`, `flex-wrap`, `:229-236`); the time axis takes fewer
    labels under 560 px of the card's own width (`:192`); the y axis is 38 px (`:277-282`).

### The widget and the dashboard

11. **The widget.** `DashboardDay` reads the installation once (`DashboardView`,
    `dashboard-views.ts:62-91`), shows `range.heading.last_24h` with a spinner while it waits
    (`dashboard-widgets.ts:1167-1169`), then mounts the overview (`:1171-1177`). Its own padding
    is 16 px, as the dashboard's tiles (`WIDGET_STYLES`, `:138-145`). The widgets' list
    (`dashboard/widgets.ts:37-59`) does not change: three widgets, the whole width, no rows.
12. **Its size in the VTherm Dashboard 0.5.2.** `size.rows` and the grid are unchanged since 0.4.0
    (`research/2026-12-22-dashboard-0.5.2-impact.md:79-81`, read at the release's
    `components/widgets.ts`): a widget without rows takes one row of 120 px at least and grows with
    what it holds (`CLAUDE.md`, "VTherm Dashboard"). So the widget grows by the card's height, some
    270 px wide and some 300 px on a phone (estimated from the card's CSS: heading, hint, figures,
    a 140-px chart with its axis), and nothing beside it is cut or squeezed. The page's pins are
    0.5.2 (`frontend/package.json:22`, `scripts/bootstrap_dashboard.sh:13`,
    `frontend/e2e/server.mjs:30`).
13. **No new text.** Every text the card shows exists in English and Polish (frontend
    `en.json:758-770`, `pl.json` the same keys). W38 adds no key.

### The tests and J4 today

14. **Unit tests.** `dashboard-widgets.test.ts:849-868` ("the last 24 h"): the overview's parts
    `["timeline"]`, `plain`, no box of the widget's own, one installation read; "drop their box
    only where they are told to" lists the schematic and the timeline. `dashboard/widgets.test.ts:29-62`:
    the three widgets' order, sizes and placement. `overview.test.ts:96-120`: the order of PARTS,
    and each card's own part. `dashboard-views.test.ts:72`: the tab's overview gets PARTS.
15. **Browser tests.** `frontend/e2e/dashboard.mjs`: every view at 1280 px in English and 390 px in
    Polish (`browser.mjs:91-104`), with the layout checks (`checks.mjs`, among them: a card holds
    everything inside it, text 16 px inside a box, nothing wider than the screen); the I27 chart
    checks on the widget, with and without the tank (`dashboard.mjs:61-65`, `chart.mjs`, found by
    `data-chart`, which the modulation chart does not carry). The sample takes `?nomod=1` (no
    modulation signal, `frontend/preview/index.html:9`, `:436`) and `?dark=1` (`:5`, `:66-68`,
    `:81`, `:837`); the dashboard's harness runs on that sample (`e2e/server.mjs:145-146`,
    `e2e/harness/dashboard-host.js:1-10`). No browser test uses `?dark=1` today.
16. **J4's DB1** (`devenv/j4/vt_dashboard.py`) mounts the plugin in the real VTherm Dashboard of a
    test instance, at 1280 px in English and 390 px in Polish, the Overview with the plugin's three
    widgets among its views (docstring, `:1-41`; `WIDGETS`, `:70`). For each it checks: mounted
    with the host's props, drawn, no failure, no error banner (`.error[role=alert]`, through the
    shadow roots, `vt_dashboard.mjs:63-68`), no "could not be shown", no error in the console or the
    page (`view_problems`, `:407-443`). It does not look at what a widget holds. It runs on every
    role (`tests/test_j4_dashboard.py:68-71`). The gateway roles (gateway, starts, standalone) and
    the entity role map the signal `modulation` (`devenv/j4/setup_instance.py:87-101`, `:507-519`,
    `:577`); the relay role does not (`:530-535`). So DB1 mounts the widget with and without a
    modulation signal, by the instance it runs on.

### Assumed (not verified)

- The dashboard's box around a widget is an `ha-card` (its bundle holds `<ha-card`); with Home
  Assistant's default themes its background is `--card-background-color`, which the modulation's
  marks use for their patch (`modulation-card.ts:331`, `:351`, `:384`). A theme that sets
  `--ha-card-background` apart would show the patch in another colour; the timeline in the same
  box does the same today (`timeline-card.ts:639`). Out of scope.
- Under `?dark=1` the harness gives the plugin's parts the dark theme's variables (the sample's
  `body.dark`); whether the dashboard's own frame follows is the dashboard's, not checked here.
- A widget left open while a modulation signal is picked or removed in the settings keeps its parts
  until it is mounted again (the installation is read once, fact 11); assumed that the dashboard
  mounts its Overview anew when it is opened again. On the page and the tab the same holds today.
- The NUREG-0700 page numbers below are read from the PDF's text, each guideline on the page
  whose footer follows it.

## Decisions

### W38-D1 How the widget puts the modulation under the timeline

- (a) **An option of the overview, `modulationBelow`** (attribute `modulation-below`), false by
  default: where it is set, the timeline is drawn before the modulation; nothing else moves.
- (b) The order of `parts` as the caller gives it.

**Settled: (a).** PARTS lists the timeline before the modulation while the page draws them the
other way round (fact 1). Under (b) the page and the tab would flip, unless PARTS were reordered,
and the order of the other three parts (fixed by the owner on 2026-12-06) would stand beside a
caller's order for two of them only. Under (a) no caller but the widget sets the option, so the
page, the tab and the cards cannot move; a test holds each of them to its order.

### W38-D2 What decides that the modulation is shown

**Settled:** a modulation signal is picked where `installation.signals.modulation` is a string
that is not empty once trimmed. One pure function, `modulationPicked(installation)` in
`modulation.ts`, decides it for both: the widget leaves the part out where it is false, and
`modulationNow` returns `not_mapped` there (fact 6). So the widget's leaving out and the card's
"not picked" always agree. The one change on the page: an id that is no string, from a broken or
older answer, now says "not picked" in place of "—"; a real answer never holds one (fact 6).

### W38-D3 The heading inside the widget

- (a) **The card's own title, "Burner modulation"** ("Modulacja palnika"), with its own hint
  ("The last 24 h. The line breaks while the burner is off.").
- (b) The range's heading, "The last 24 h".
- (c) None.

**Settled: (a).** NUREG-0700 Rev. 3 asks each data group of a display for a distinct, unique and
descriptive label, the same item given the same label wherever it appears (1.3.3-1, 1.3.3-4,
p. 1-39), and allows display areas to be set apart by blank space (1.5-2, p. 1-57). The widget's
title is already "The last 24 h" (the timeline's heading), so (b) would give one card two equal
headings for two different things, and (c) would leave the chart without a name. The record's
"Its texts are the card's own" (`plan-0.3.md`, W38) says the same. The two areas are set apart by
the overview's own 16-px gap (`overview.ts:453-457`), with no rule line.

### W38-D4 The timeline's hint in the widget

**Settled:** the timeline is "alone" where no part but the two history parts is shown, in place of
"one part only" (fact 3). The widget keeps `hint_alone` ("the charts … show that moment"), which
holds for the modulation's chart too; the page and the tab keep `hint`; each card keeps its own.
No text changes.

### W38-D5 J4

**Settled: DB1 does not change.** What the widget draws from given states is checked by the page's
unit tests and the browser tests in CI, on both cases, at three widths, light and dark. DB1, on a
real instance, adds what only a real dashboard can show: the widget mounts, draws, and shows no
error. That already covers the new part, as an error banner of the modulation card is one of the
alerts DB1 looks for (fact 16). Vocke (2018), already in `literature.md`: a higher-level test covers
only what the lower ones cannot.

### W38-D6 The pictures and the changelog's section

**Settled:** no picture is taken or retaken. The guide's and the README's dashboard pictures show
the alarms widget and Boiler now (`docs/images/dashboard-alarms-*.png`,
`dashboard-boiler-now-*.png`), not this widget, and the page's pictures do not change. So the
drift guard's rule on pictures is not reached. The changelog's item goes under **Changed**: the
widget shows something new; nothing was wrong.

## Steps

The coder works on the page only, not on the control path: Sonnet. W38.1 and W38.2 go side by
side from this plan.

- **W38.0 — the record and the board** (with this plan's approval, before the pull request;
  `tests/test_docs.py` asks one board row for every plan):
  - the main session: W38's record in `plan-0.3.md` — into "The next release" (its table, a row
    "W38, the modulation in the dashboard's last 24 h"; out of the 0.3 line at `:102-107`), the
    record at `:390-421` with the owner's decisions of 2026-12-22 and a link to this plan, and
    question 10 (`:639`) answered;
  - the docs writer: the board rows, English and Polish — W38 out of "To do" (`plan.md:33`) and
    into "In work", linking this plan; on to "Done — Next release" once built (W38.5).
- **W38.1 — the page** (coder):
  - `modulation.ts`: `modulationPicked(installation: Installation): boolean` (W38-D2), its doc
    comment; `modulationNow` uses it for `not_mapped`.
  - `modulation-card.ts`: `:host([plain]) .card` drops the box (no background, border, radius,
    shadow or padding), as `timeline-card.ts:646-654`; its comment (VD3, W38).
  - `overview.ts`: the property `modulationBelow` (`{ type: Boolean, attribute:
    "modulation-below" }`), false in the constructor, its doc comment (W38-D1). In `render`, the
    modulation's and the timeline's templates are made once, and drawn modulation then timeline,
    or timeline then modulation where `modulationBelow` is set; the range picker stays above both.
    The modulation gets `?plain=${this.plain}`. The timeline gets `.alone` true where every shown
    part is a history part (W38-D4). The module's header comment says where the widget puts the
    modulation.
  - `dashboard-widgets.ts`, `DashboardDay`: `.parts` is `["timeline", "modulation"]` where
    `modulationPicked(installation)`, else `["timeline"]`; the attribute `modulation-below`; its
    doc comment and the module's header comment. `dashboard/widgets.ts`'s header comment (`:1-11`)
    names the modulation at the widget's bottom. Nothing else changes: no text, no command, no
    widget, no option.
  - The page is not built here (W38.5).
- **W38.2 — the tests** (test writer), below, from this plan.
- **W38.3 — the critique** (code critic), and its fixes.
- **W38.4 — the documents** (docs writer, docs critic), below.
- **W38.5 — the small local tests once, then one pull request into `qas`** (main session): the
  page built where `frontend/node_modules` is real (`npm run build`), its built files committed;
  then the local set of `CLAUDE.md`, "Local tests", for the page — `tsc` (in `npm run build`),
  `npm test` in `frontend/`, the browser tests (`npm run e2e`, both T2 and T3: a view changed),
  `tests/test_frontend.py` for the built page; for the documents, `tests/test_docs.py` and the
  tests that read them (`grep -rl "user-guide.md" tests/`). No translation, Python module, script
  or workflow changes, so no other set applies; no test reads a new file, so the drift guard is
  not run. The board row to "Done — Next release". The pull request's "J4 impact" names DB1
  (below).

## Tests

Each asserts what the user sees: which parts are drawn, in which order, with which texts and
values, and that nothing is asked of Home Assistant beyond today's one installation read and one
recorder read. No service is called in any case.

### Unit tests

**The widget** (`frontend/src/dashboard-widgets.test.ts`, "the last 24 h", in the SDK's fake host;
the recorder's read answered by the test):

- With a modulation signal: the overview gets `["timeline", "modulation"]`, `plain` and
  `modulation-below`; in its shadow root the modulation follows the timeline
  (`compareDocumentPosition`), with the attribute `plain`; the widget has no box of its own; the
  installation is asked once and `history/history_during_period` once, its `entity_ids` holding
  the modulation's entity. The card shows **Burner modulation**, its hint with "The last 24 h", the
  value now, **Highest** and **Mean while burning**, and its chart; in Polish the same from the
  Polish texts, with no raw key.
- Without one (`signals` with no `modulation`): `["timeline"]` only; no modulation element, and
  neither the card's title nor its "not picked" text anywhere in the widget; the timeline as
  today.
- **Mixed-up signal**: `modulation` `""`, `"   "`, `null`, `5`, `{}` or `[]` (a broken answer,
  cast past the type): left out as with none; no error, no crash.
- **The signal's state now** (picked): `unavailable`, `unknown`, `""`, `"abc"`, `"NaN"`,
  `"Infinity"`, the entity missing from the states: the big number "—", never "0 %"; `"34"`:
  "34 %"; the flame `off`: **Burner off**.
- **Out of 0–100 %**: a state `130` and a recorded `130`: "130 %" in the figures, the line and the
  highest mark at the chart's top edge (`top: 0.00%`); `-5`: drawn at the bottom edge. As the page
  (fact 8).
- **The history**: an answer with nothing for the modulation: **Nothing recorded in the time
  shown.**, no chart, no alert; an empty answer `{}`: the same, and the timeline's own no-history
  line; non-numeric recorded values: the line breaks there, no dive to 0 (no path point at
  100 % of the height for them); a refused read: both parts say the history could not be read
  (`role="alert"`), nothing else; a dropped connection before the read: both say they are
  reconnecting, and read again once the connection is back (still one read per connection).
- **The flame not shown** (no flame signal): the hint without the flame, the mean "—", the big
  number the value as reported, never **Burner off**; the flame `unavailable`: the value, as the
  page.
- **The scrubber and play**: an `at-change` from the timeline with a moment inside the day: the
  modulation's `at` is that moment, its cursor and the moment's chip are drawn, with the value
  then, or **Burner off** where the flame was off; `at-change` `null`: no cursor. Play sends the
  same event: one test that a moment the timeline sends while playing reaches the modulation.
- **Live**: after the first read, a new state of the modulation's entity (`57`): the big number
  "57 %" and the history holds the new sample; the recorder is still asked once.
- **Phone**: the widget given `narrow`: the same parts and order.
- **No box where not told**: the test "drop their box only where they are told to" adds
  `SmartBoilerModulation`: its styles hold `:host([plain]) .card`, and a new card has no `plain`.

**The overview** (`frontend/src/overview.test.ts`, by the markup's order as today):

- `modulationBelow` is false on a new overview.
- PARTS, `picker` on: the order of today — status, tiles, installation, hot water, curve, range,
  modulation, timeline — with `modulationBelow` unset and set to false (the page and the tab).
- `["timeline", "modulation"]`, `picker` off, `modulationBelow` true: timeline, modulation.
  The same without `modulationBelow`: modulation, timeline (the record of today's order).
- PARTS with `modulationBelow` true: the range stays above both, then timeline, modulation.
- Each card's own part as today (`["modulation"]`, `["timeline"]`), with and without
  `modulationBelow`: one part, nothing else.
- The timeline's `alone`: true for `["timeline"]` and `["timeline", "modulation"]`, false for
  PARTS and for `["status", "timeline"]`. The modulation's `plain` follows the overview's: set in
  the widget, not on the page.

**The modulation's rule** (`frontend/src/modulation.test.ts`): `modulationPicked` true for an
entity id; false for a missing key, `""`, `"   "`, `null`, a number, an object and a list;
`modulationNow` `not_mapped` for each of the false ones.

**The tab and the page** (`frontend/src/dashboard-views.test.ts`, `frontend/src/panel.test.ts`):
the overview they mount has no `modulation-below` and no `plain`; the tab's parts stay PARTS.

**The dashboard's list** (`frontend/src/dashboard/widgets.test.ts`): unchanged — still three
widgets in the same order and sizes; no fourth widget appears. Nothing to add.

### Browser tests

`frontend/e2e/dashboard.mjs` (T2), in the real VTherm Dashboard 0.5.2:

- New views **day-modulation** (the sample as it is) and **day-no-modulation** (`&nomod=1`), each
  light and dark (`&dark=1`), at the usual widths (1280 px in English, 390 px in Polish) and at
  360 px in Polish (the longer texts on the narrowest phone). Each runs the dashboard's checks and
  the layout checks (nothing past the widget's box, no text cut, text 16 px inside it, no sideways
  scroll), and takes a screenshot into `.tmp/screenshots/dashboard/`.
- With the signal: one modulation card inside the widget's overview, after the timeline in the
  page and below its bottom on the screen; no box of its own (no border, no background, no
  padding); its heading the plugin's **Burner modulation** in the page's language; its line drawn
  (a path that is not empty). In dark: its heading in the dark theme's text colour, which differs
  from the box's background.
- Without the signal: no modulation card, and the "not picked" text nowhere in the widget.
- **The order elsewhere does not change**: on the tab's Overview (`boiler-overview`), the range
  picker, then the modulation, then the timeline, by their places on the screen. The same check on
  the plugin's own page's Overview in `frontend/e2e/page.mjs` (T3).
- The I27 chart views on the widget (`dashboard.mjs:61-65`) now hold the modulation too and must
  still pass as they are.

## J4

- **DB1** (`devenv/j4/vt_dashboard.py`) mounts the changed widget in the real dashboard and fails
  on an error the new part could raise there: a failed mount, an error banner, a console error
  (fact 16). Its checks do not change (W38-D5). The pull request's "J4 impact" names it, run on an
  instance whose role maps the modulation signal (gateway, starts, standalone or entity) and on
  the relay instance, which maps none; each needs the VTherm Dashboard installed there, else DB1
  reads NOT RUN.
- No other scenario mounts the dashboard or the page's widgets.
- The owner's look at the dashboard on the test instance (T4, `docs/en/development/plan.md`,
  "Test environment") covers how it looks in Home Assistant's real theme; it is not J4.

## The documents (English and Polish alike)

- **User guide**, 4.12, "In the VTherm Dashboard" (`docs/en/user-guide/user-guide.md:2102`;
  Polish `docs/pl/user-guide/user-guide.md:2180`): in place of "the same charts as on the Smart
  Boiler page", the widget shows the same charts as the Overview of the Smart Boiler page, with its
  scrubber and play, and at its bottom the **Burner modulation** card — only where a modulation
  signal is picked in the plugin's settings (**Heating**, **Modulation**). It follows the moment
  picked or played on the charts, as on the page. Without the signal, the widget shows the charts
  alone.
- **Technical description** (`docs/en/technical/technical.md:180-182`; Polish
  `docs/pl/technical/technical.md:182-183`): "the last 24 h" becomes "the last 24 h, with the
  burner's modulation at its bottom where a modulation signal is picked".
- **Pictures:** none (W38-D6).
- **The board** and **`plan-0.3.md`**: W38.0.
- **The changelog**, `[Unreleased]`, **Changed**, in the owner's format:

  > **VTherm Dashboard, the last 24 h**: where a modulation signal is picked in the plugin's
  > settings, the widget on the dashboard's Overview now shows the burner's modulation at its
  > bottom, under the day's charts: the value now or **Burner off**, the highest and the mean
  > while burning, and the last 24 h on a 0–100 % chart. It follows the moment picked or played
  > on the charts above it, and goes on with the day while the widget is open. Before, the
  > modulation was shown only on the Smart Boiler page and in the dashboard's Smart Boiler tab.
  > Without a modulation signal the widget is as before. The page, the tab and your own cards keep
  > their order.

## Out of scope

- A fourth widget, and any change to the dashboard's list of widgets, their sizes or placement.
- A setting to hide or show the modulation in the widget: it shows wherever its signal is picked.
- The modulation card's rules on the page: values outside 0–100 % shown as reported (fact 8), two
  alerts where the one read fails (fact 7), the marks' patch colour (assumed above).
- A modulation part for the user's own day card (`vtherm-smart-boiler-day-card`): the separate
  **Boiler: burner modulation** card stays.
- Any change to J4's runner, to control, or to what is written to a boiler.
