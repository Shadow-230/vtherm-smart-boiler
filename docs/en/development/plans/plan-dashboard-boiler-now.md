# Plan — Boiler now with the installation's drawing, in the VTherm Dashboard

Status: decided and built 2026-12-07 at the owner's request, after the look of
`plan-dashboard-ui.md` reached `qas`. One branch, one pull request to `dev`. History once built:
only the ✅ of a finished step is added.

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

The owner, looking at the real VTherm Dashboard on a 2000-px screen: the **Installation** widget
is "terribly empty". The drawing is compact (about 300–450 px wide) on a card the whole width,
nearly 2000 px. **Boiler now**, right above it, shows the same flow, return, pressure and outdoor
values as the drawing. A widget can take 1, 2 or 3 columns of the dashboard's grid (at least
280 px each) or the whole row (the SDK's `WidgetSize`, 0.3.1). Three options were drawn as
mock-ups, wide and on a phone:

1. Boiler now and the installation as one card.
2. The installation with a panel of its circuits beside the drawing.
3. A narrower installation (2 columns).

## The owner's decision (2026-12-07)

**Option 1.** It must also scale well on a phone.

- **Boiler now** keeps its place (after VT's central-boiler power) and the whole width.
- On the left, the page's own schematic, compact, without its heading or its list of circuits
  (`bare`). Its column is at least 500 px, so the schematic names its circuits on the drawing.
- Beside the drawing, four groups:
  - **Boiler**: whether it heats, control's state, the burner's modulation, the curve's water now,
    and the alarms' line;
  - **Water**: flow, return, pressure, hot water;
  - **Outdoor and rooms**: the outdoor temperature, and the rooms calling of the rooms there are,
    each room once;
  - **Circuits**: each by its name or its number, how it is fed, whether it takes heat now, and
    its rooms, those calling marked.
- At 960 px or wider, the drawing and the groups are side by side; below that, the groups go
  under the drawing.
- The **Installation** widget is gone. The Boiler page does not change.

## The steps

| Step | What | Proof |
|---|---|---|
| **B1** ✅ | The card: `DashboardBoilerNow` draws the schematic (`bare`) and the four groups; `circuitsNow` works the circuits out from the plugin's data. `circuitFed` (`schematic.ts`) is shared, so the drawing and the card name a circuit the same way. `DashboardInstallation` and its tag are removed | `dashboard-widgets.test.ts`: the groups and their values; side by side and stacked; a missing or unreadable value shown as "—"; the circuits and their rooms. Wrong, missing and mixed-up input: no list of thermostats calling, a list with what is not a thermostat, the count unavailable, no rooms handed over, an older plugin without the rooms' names, a room on two circuits |
| **B2** ✅ | The dashboard's widgets: three, the last 24 h after Boiler now | `dashboard/widgets.test.ts`, `built.test.ts`; T1 and T2 at 1280 and 390 px |
| **B3** ✅ | The preview's sample: the rooms' names, and the pressure with its unit as Home Assistant shows it ("1,6 bar"; the sample showed "1.6") | T2's screenshots |
| **B4** ✅ | The user guide (EN, PL), the scope and the technical description (EN, PL), the changelog under `[Unreleased]` | — |
