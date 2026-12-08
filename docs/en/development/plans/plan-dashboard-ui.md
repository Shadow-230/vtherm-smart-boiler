# Plan — The plugin's look in the VTherm Dashboard and on the Boiler page

Status: planned 2026-12-07 at the owner's request, after the test session looked at the plugin in
the real VTherm Dashboard 0.3.1 (test instance 4, qas d9e10d9) with the owner. Built now, on one
branch, one pull request to `dev`, before `qas`'s J4 (#403 not merged yet). History once built:
only the ✅ of a finished step is added.

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

The test session's notes (2026-12-07, the owner's screenshots):

- **F33**: "Boiler: alarms and warnings" and "Boiler now" never show in the real dashboard: it
  mounts a contribution with `Object.assign(element, props)`, its props carry `language`, and both
  widgets define a read-only `language` getter (`frontend/src/dashboard-widgets.ts:230`, `:558`),
  so the assignment throws. The tests passed because the SDK's fake host does not pass `language`.
- **The look** (the owner: "windows apart, without borders … far from our design"): widgets and
  pages must look like the Boiler page — cards with borders, aligned to the grid, no empty boxes.
  The installation schematic is oversized (about 1000 px tall at a 2000-px window for one boiler
  and one radiator). Status and alarms: cards of very different heights leave gaps; a table wider
  than its card. Overview: the tiles leave the row's right empty; VT's thresholds tile has its
  inputs out of line. Settings: no frame; descriptions cut mid-word. A circuit shown as "Circuit: 1".
  Analyses and Use: full-width cards holding one line. Two different range pickers. The plugin's
  tab after "VT add-ons".
- **Content**: Analyses' "Burner starts by hour" shows the energy signature's empty text (both use
  `analyses.no_days`, `frontend/src/analyses-view.ts:217`, `:270`). Burner: the tiles read 0 starts
  while the chart shows 3 burns — the tiles count complete burns only, the chart every burn.

## The owner's decisions (2026-12-07)

1. **One range picker everywhere**, the same presets: the last 24 h, today, yesterday, 7 days, pick
   days; the Journal adds 14 days, as only it keeps that much.
2. **The Burner tab's tiles say what they count**: from the complete burns, with how many burns are
   shown ("from 1 complete burn, 3 shown") — a burn cut by the window has no honest length.
3. **The plugin's tab before "VT add-ons"** (`core_complements.top.complements`).
4. **Consent**: the VTherm Dashboard 0.3.1 release (`vtherm_dashboard.zip`, Apache-2.0) downloaded
   into the git-ignored `.tools/vtherm_dashboard/0.3.1/`, checked against its published SHA-256
   (`a7d8e799…08f2`), to render the plugin in the real dashboard locally: tests and screenshots.
5. **Automated tests are planned with it** (below), so that neither F33 nor the look can come back
   unnoticed.

## The steps

| Step | What | Proof |
|---|---|---|
| **U1** ✅ | **F33**: no read-only property any host may set — the widgets' getter renamed; every contribution's element accepts the host's whole props | the host-faithful mount test (T1) failed before, passes after |
| **U2** ✅ | **Content**: the starts' empty text its own; the Burner tab's tiles say what they count (decision 2); a circuit shown by its name, or by what it is | each text in EN and PL; the tiles with complete and cut burns |
| **U3** ✅ | **One range picker** (decision 1) on the Overview, the Burner tab and the Journal | the presets of each view; the Journal's 14 days |
| **U4** ✅ | **The Boiler page's views** (shared with the dashboard): the schematic compact — sized to its content and growing with the circuits, not the width; a compact variant for the dashboard's widget; Status and alarms in a grid without gaps, its table within its card; the Overview's tiles filling their row; VT's thresholds tile aligned; Settings framed, descriptions wrapped; compact empty states for Analyses and Use | T3's layout checks at 1280 and 390 px |
| **U5** ✅ | **In the dashboard**: each widget a card as the dashboard's own tiles are, its size fit to its content; the tab placed before "VT add-ons" (decision 3) | T2 in the real dashboard 0.3.1 |
| **U6** ✅ | **The real dashboard, locally** (decision 4): `scripts/bootstrap_dashboard.sh` fetches the release zip, checks its SHA-256, unpacks it into `.tools/vtherm_dashboard/0.3.1/`; a harness page runs its frontend with a fake Home Assistant and the plugin's modules | the harness shows the dashboard's Overview with the plugin's widgets |
| **U7** ✅ | **The tests** (below), in `npm` scripts and CI | each runs green; each fails on the defect it guards |
| **U8** ✅ | The user guide (EN, PL) where it shows the page and the dashboard; the test layers in `docs/en/development/plan.md` (EN, PL); the changelog under `[Unreleased]` | — |

## The automated tests

| Test | What it catches | Where it runs |
|---|---|---|
| **T1 — mount as the host does** (vitest, happy-dom) | every contribution's element (widgets, pages, the thermostat widget, the settings) mounted with `Object.assign` and the whole props of its hook as the dashboard 0.3.1 passes them — `language`, `hass`, `narrow`, `central`, `thermostatId`, `values`, `centralValues`, `subpath` …, read from the SDK's types —, then set again on a change: nothing throws, something renders | the `page` job, every pull request |
| **T2 — the real dashboard** (Playwright, headless Chromium) | the dashboard 0.3.1's own frontend with a fake Home Assistant: its Overview, the Boiler tab's pages, a thermostat's overview, Configuration → the plugin's settings; no "could not be shown" card, no console error; geometric checks — widgets of a row equal in height, nothing wider than its card, no text cut without an ellipsis, the schematic within its bounds; screenshots at 1280 and 390 px | locally (`npm run e2e:dashboard`); in CI, a job that fetches the release by its SHA-256 on GitHub's servers (the `workflow` scope for that one push) |
| **T3 — our own page** (Playwright) | the Boiler page's views at 1280 and 390 px with the same geometric checks, the schematic's height bounded for one and for four circuits; screenshots beside T2's | locally (`npm run e2e:page`) and in CI |
| **T4 — the bench** | the same views in the real Home Assistant with the real dashboard, at both widths, compared with the Boiler page, shown to the owner | the test session, for every version that touches the dashboard |

T2 and T3 are browser tests: CI runs them with the Chromium Playwright pins (`frontend/package.json`).
A fake Home Assistant cannot draw Home Assistant's own elements (`ha-card`, `ha-selector`): T2
defines plain stand-ins for them (`frontend/e2e/harness/ha-stand-ins.js`), so the dashboard and the
plugin take the paths they take in Home Assistant; Home Assistant's own look is T4's.

## Order

U1 and U2 first (F33 before anything), then U3, U4, U6, then U5 and U7 on U6's harness, then U8.
Each step committed after the full checks; one pull request to `dev`.
