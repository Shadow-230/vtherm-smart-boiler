# Plan W57 — The heating curve on the dashboard's Overview

Status: where this item stands is on [the board](../plan.md).

The owner's decision of 2026-12-26: the heating curve gets a widget of its own on the VTherm
Dashboard's Overview. Today the curve is on the Smart Boiler page, on the dashboard's Smart Boiler
tab and on the card **Boiler: heating curve**, but not on the dashboard's main page. Only the
page's code changes: nothing in control, in Python, or in what is written to a boiler.

## What is built

**W57-D1 What it shows.** The page's own curve card (`curve-card.ts`), drawn once more and not
written a second time: "where we are", each circuit's water, the chart with its marks and legend,
and the list of the curve's settings. Its texts, its states (no curve, control off, a lost
connection) and its units are the card's own.

**W57-D2 It only shows.** The dashboard's widgets change nothing (`plan-vd-vtherm-dashboard.md`,
"No effect on heating"). So the widget has no **Preview changes**, no sliders, no handle on the
chart, no save and no link to the settings. The curve is changed where it is today: on the page,
on the dashboard's Smart Boiler tab and on the card. The curve card gets an attribute for it,
`view-only`; without the attribute the card is as before.

**W57-D3 Its look.** The host draws the box, so the card drops its own with the attribute `plain`,
as the timeline, the modulation and the schematic do. The widget keeps the 16 px of every widget
of ours, its title is the card's own, and its waiting heading is the same text, so nothing moves.
It takes the whole width: from 820 px the chart and its figures stand side by side, on a phone
one under the other, as on the page.

**W57-D4 Its place.** After **Boiler now**, before **The last 24 h**: the order of the page's own
Overview. `last_24h` is placed after the curve's widget. It shows while the plugin runs and has a
curve. In a house that is only monitored, or whose heating a relay switches, there is none, and no
one can hide a widget: it would be an empty card for good. The dashboard asks for this from what
Home Assistant gives the browser at once, so the sign is the plugin's sensor of the curve's water
now, which exists only where control sets the water (`sensor.py`). A user who disables that sensor
loses the widget too; accepted.

**W57-D5 What it reads.** What the card reads on the page: the installation, the curve's points and
the last 7 days once from the recorder. A Home Assistant without a recorder gives no dots and no
error. The read costs what it costs on the page and on the card; its time on a real recorder is not
measured. It is made beside the drawing, so the curve does not wait for it. The dots are read once
while the widget is open, as on the card; accepted.

**W57-D6 A broken answer.** The main curve's points are checked as the other circuits' already are:
what is not a pair of finite numbers is left out, and an answer with nothing to draw is told in
words, on the page and the card too.

## Files

- `frontend/src/dashboard/tags.ts`: `CURVE_WIDGET_TAG`, `vtherm-smart-boiler-dashboard-curve`.
- `frontend/src/dashboard/widgets.ts`: the widget `vtherm_smart_boiler.widget.curve`.
- `frontend/src/dashboard-widgets.ts`: `DashboardCurve`, a `WidgetView`, holding
  `<vtherm-smart-boiler-curve plain view-only>` with `hass` and `installation`.
- `frontend/src/curve-card.ts`: the two attributes; the points checked (D6).
- `devenv/j4/vt_dashboard.py`: `WIDGETS` names the new widget, as `tests/test_j4_dashboard.py`
  holds it against `widgets.ts`; it expects the widget only where the installation has a curve.
  `vt_dashboard.mjs` counts the curve card's own error line as an error shown.
- The page built; the user guide's "In the VTherm Dashboard", the technical document, the
  test environment and the scope where they list the widgets (English and Polish), the changelog,
  the board.

## Tests

- **The widget list** (`dashboard/widgets.test.ts`, `dashboard/built.test.ts`,
  `tests/test_j4_dashboard.py`): four widgets, in the order alarms, Boiler now, curve, last 24 h;
  the whole width; the curve shown only where there is one.
- **The widget** (`dashboard-widgets.test.ts`): the title, "where we are", the chart, the legend and
  the settings' list, in English and in Polish; one installation read; no box of its own; its title
  while it waits; the widgets' shared look.
- **It only shows**: for an administrator and for another user there is no button, no slider, no
  handle, no dialog and no link, and no `curve/save` is ever sent.
- **The card elsewhere is as before**: without the attributes it has its box, its **Preview
  changes** and its settings link.
- **Negative**: no curve in the installation; no `control_state` entity; a recorder's read that
  fails or is malformed; the curve's points refused or malformed; the plugin not running; a dropped
  connection. Each: a plain message or "—", no "NaN" or "undefined", no crash.
- **In the real dashboard** (`frontend/e2e/dashboard.mjs`): one curve widget between Boiler now and
  the last 24 h, inside the dashboard's box, no box of its own, no button, nothing cut, at the
  usual widths and 360 px, light and dark.

## J4

DB1 mounts every widget of `WIDGETS` in a real Home Assistant, so it covers this one after the
change to the runner.
