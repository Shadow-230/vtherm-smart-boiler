# Plan — The plugin in the VTherm Dashboard

Status: built 2026-12-06/07 (VD1–VD8 ✅), on one branch with the page and monitor fixes of the
same days. Planned 2026-12-06 at the owner's request, after the dashboard's author wrote to us
(discussion #211); the owner's decisions and the screens of the same day are below. Built before
the other plans continue (decision 1). History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

[VTherm Dashboard](https://github.com/bontiv/vtherm_dashboard) (Apache-2.0) adds a "Versatile
Thermostat" page to Home Assistant's sidebar. Since VT 11.0.0 (2026-12-02) it is the place where VT
is configured and watched, plugins included. Other integrations add their own widgets, pages and
settings to it through an SDK (`@vtherm/dashboard-sdk`) and `vtherm_api`'s `register_ui_plugin`.
VT's own plugins (pellet stove, heating failure detection) did so on 2026-12-01.

The owner wants three ways to see the plugin: its own Boiler page, its Lovelace cards, and a place
in the dashboard for those who use it (2026-12-06). The first two stay as they are; this plan adds
the third.

The analysis: `research/2026-12-06-vtherm-dashboard-sdk-analysis.md` (the SDK, the host, VT's
plugins, this plugin's page). Its main facts:

- The dashboard is young: 0.x, ten versions in seventeen days, API changes announced in every
  release under "For plugin authors". Two small breaking changes so far, none in widgets or pages.
  No date for 1.0. The next minor, 0.4.0, may change what a widget's `rows` means (its issue #18).
- A plugin registers in Python (`register_ui_plugin`, `vtherm_api` ≥ 0.11.0) and serves its own
  JavaScript module. The dashboard imports that module; the module calls `registerUiPlugin` while
  it loads. Outside the dashboard the call fails, so the module is separate from our page's.
- Any custom element works, Lit included, and it gets the real `hass`: our websocket commands
  work inside. The host draws the card around a widget; a widget draws none of its own.
- Users cannot hide or reorder widgets: the order is the plugins', and the dashboard hides only a
  widget whose feature is off or whose sensor is missing.
- The dashboard is for administrators only. Its own texts exist in English, French and German.

## The owner's decisions (2026-12-06)

1. **When:** now, before the other plans continue.
2. **What:** everything — the widgets, a tab of our own, a widget on each VT thermostat, and the
   plugin's settings in the dashboard.
3. **The curve's saving** on the dashboard's pages: as on our page today (administrators).
4. **Dashboard versions:** `>=0.3.0-0,<1.0`, the whole 0.x line as VT's plugins do, with an early
   warning against the newest SDK in CI.
5. **New packages** (consent): `@vtherm/dashboard-sdk` (npm, Apache-2.0, no dependencies) and
   `happy-dom` (npm, MIT, for tests that render through the SDK's fake host), with what they depend
   on, into `frontend/node_modules/`.
6. **The test HA:** the session that runs the tests there installs the dashboard; each pull
   request's "J4 impact" says when it is needed.
7. **Later, outside this repository**, each published only with the owner's consent at the time:
   an entry for the plugin in VT's add-on catalog (`bontiv/vtherm-website`,
   `pluginsdb/plugins.json`), and an offer of a Polish translation of the dashboard's own texts.
8. **Everything visible:** all our widgets and diagrams always show while the plugin runs and has
   data; no setting hides them for now.

## The screens (the owner's decisions of 2026-12-06, from a sketch)

**Dashboard › Overview** (`global_widget`, in this order):

1. **Boiler: alarms and warnings** — first, the whole width. A summary (alarms and warnings now;
   "everything works as it should" in green when there are none), the active alarms above the
   warnings, each with "Why?" leading to its details, and check points: the boiler link, the
   signals, the boiler's fault, the pressure, the control's state, the verdict. It reads the
   plugin's existing alarm sensors; no new alarm logic.
2. **Boiler now** — 2 columns × 2 rows, after VT's central-boiler widgets: whether the boiler
   heats, the burner, the flow and return water, the curve's water now, the outdoor temperature,
   the pressure, hot water, the alarms' line. (No link to our tab: the dashboard's navigation is
   not in its SDK.)
3. **Installation** — the plugin's schematic, the whole width, the same element as on our page.
4. **The last 24 h** — the whole width. (No link to our tab, as for Boiler now.)

**Our own tab "Boiler"** (`top_tab` with `tab_page` entries): Overview, Burner, Use, Analyses,
Journal, Status and alarms, Settings — the same views as our sidebar page (Status and alarms added
while building, as everything is shown, decision 8). Its Overview has the Installation right
under the tiles (as decided for our page the same day).

**A VT thermostat's overview** (`thermostat_widget`), "This room and the boiler", 1 column × 2 rows:
whether the room calls for heat now, whether it takes part in VT's central boiler, its circuit,
whether it is the room that lacks most, its shortfall, its window. For a thermostat that does not
take part in VT's central boiler: one grey line saying it does not call the boiler and where to
change that in VT.

**Configuration** (`general_config`): one entry, "Boiler (Smart Boiler)"; the same element opens
from our tab's Settings. Inside, readable with many settings:

- five groups instead of fourteen forms — boiler and connection; heating and circuits; hot water;
  safety and use; control — each with its state (OK, something missing, off);
- a search over the settings;
- the advanced settings hidden behind a switch, as the detail level does today;
- a short help under each field; sections that fold, with a one-line summary;
- one Save, saying how many sections changed.

The fields, their texts and their checks are those of the options flow; saving goes through it, as
the curve's saving does today, and reloads the plugin as today.

**On a phone:** one column, the alarms first.

## Rules

- The dashboard is never required: not in the manifest's `dependencies`, only in
  `after_dependencies`, so that it is set up first when present.
- Capability detection: the plugin registers only where `vtherm_dashboard` is loaded and
  `register_ui_plugin` exists. `vtherm_api>=0.9.0` stays: where the dashboard is installed, its own
  requirement (`>=0.13.1`) already brings the method.
- One code base: the dashboard's widgets and pages reuse the elements of our page and cards. The
  new module only waits for them and registers; it does not bundle Lit or the overview a second
  time.
- The dashboard's conventions: no card or border of our own in a widget, "—" for a missing value
  (never 0), the theme's colours only, readable at 360 px.
- A broken contribution must never reach heating: it shows the dashboard's error card, nothing
  else (the host's own behaviour; tested).
- Data from our own websocket commands, never entity IDs by name: a summary of the alarms, and a
  zone's state by VT's config entry (the `thermostatId` the dashboard gives), are new commands.

## Steps

All steps are built on one local branch, together with the page and monitor fixes of the same day;
each is committed after the full checks, and one pull request goes to `dev` at the end (the owner,
2026-12-06). Each step starts with a test that fails on the code before it. The pull request's "J4
impact" comes from the runner's code: no J4 scenario has the dashboard today, so it says so, names
the tests and screenshots that cover each step, and says that the test HA needs the dashboard
(decision 6).

| Step | What | Proof |
|---|---|---|
| **VD1** ✅ | **Registration in Python.** At setup, where `"vtherm_dashboard" in hass.config.components` and `register_ui_plugin` is callable: register `vtherm_smart_boiler` with the new module's URL on our static path (`/vtherm_smart_boiler_frontend/…?v=<hash>`) and decision 4's range; once per run; withdrawn at unload; a `ValueError` (the same id declared otherwise) logged once and not raised. `after_dependencies` gets `vtherm_dashboard`. Decision 5's consent written into `CLAUDE.md` | registered with the dashboard loaded; nothing and no log without it; nothing with a `vtherm_api` lacking the method; a setup retry and a reload; unload withdraws; the `ValueError` |
| **VD2** ✅ | **The module.** A second Vite entry, `frontend/src/dashboard.ts` → `vtherm-smart-boiler-dashboard.js`, committed and checked by CI's `page` job like the first. It loads our main module from the same URL the page uses (taken from its own URL), so the elements are defined once, then calls `registerUiPlugin` with an English and a Polish catalog drawn from our translations. The SDK's NOTICE goes into `THIRD_PARTY_LICENSES.txt`. Our page and cards change in nothing | the module stays small (no second Lit); the contributions registered in the SDK's fake host; the catalogs complete; the main module loaded once |
| **VD3** ✅ | **The Overview's widgets**: alarms and warnings (with its new command), Boiler now, Installation, the last 24 h, in that order, each without a box of its own | each from its data; "all is well"; an alarm above a warning; "—"; a failing element shows the host's error card; screenshots at 360 px and wide, light and dark |
| **VD4** ✅ | **Our tab** with its six pages, the page's content without our header, the tabs kept inside the element (it does not read or write `location`), the curve saved as today | each page; narrow and wide; saving as today; a screenshot |
| **VD5** ✅ | **The thermostat widget**, with the new zone command; the grey line for a thermostat outside VT's central boiler | a calling room, the room that lacks most, a window open, a room outside the boiler, an unknown entry |
| **VD6** ✅ | **The settings**: the one Configuration entry and our tab's Settings, the five groups, search, advanced hidden, one Save through the options flow | each group's state; a search hit; advanced shown and hidden; a save of two sections; a refused save keeps the draft and says why |
| **VD7** ✅ | **Early warning.** CI's early-warning job also runs the frontend tests with the newest SDK. Needs the `workflow` scope for that one push (the rule in `CLAUDE.md`) | the job green with the current SDK |
| **VD8** ✅ | **Docs.** The user guide's §4.12 (EN, PL): "In the VTherm Dashboard" — what appears where, that it needs nothing, that the dashboard's frame is in English; README (EN, PL); the changelog under `[Unreleased]` | — |

## Order

VD1 and VD2 first (nothing visible yet), then VD3, VD4, VD5 and VD6 side by side, then VD7 and
VD8; one pull request to `dev` at the end. Before VD3, the dashboard's 0.4.0 (issue #18, a widget's
height) is read if it is out, and the author's answers to our questions in discussion #211 if they
have come.

## Risks

- **The dashboard changes fast.** Its changelog is read at each release; an upper bound; the early
  warning. The settings (VD6) sit on the part of the dashboard that has changed most: they come
  last.
- **Two copies of our elements.** Avoided by loading the main module from its one URL; the
  elements are defined behind `customElements.get`, as today.
- **The dashboard's text in English for Polish users.** Ours is translated; theirs is the author's
  (decision 7).
- **No effect on heating.** The widgets read only; the pages and settings save only as our page and
  the options flow do, through the same commands and their checks.
