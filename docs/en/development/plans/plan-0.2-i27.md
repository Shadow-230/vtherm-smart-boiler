# Plan 0.2, step I27 — The Overview's chart, readable on a phone

Status: planned 2026-12-09 with the owner's decisions of the same day; built from the same day at
the owner's word by four agents side by side (the pure functions, the view, the browser tests, the
docs). Its own pull request to `dev`, opened after I26's is merged and merged by Claude once its
checks pass, as I26's; released with I26 in the next beta (the owner, 2026-12-09: built at once, so
in one beta; `docs/en/development/plan.md`, "The way to 0.2.3", step 1). Page only: control does not change. History once
built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-11).** 0.2.3-beta.8 is the plugin's code of `qas` 284af33 with I29 (#455, and #456: the fixes after that J4), I30 (#459, every circuit's flow and return) and the version: I26, I27, I28 and I28.9 in one beta, as I28 was built and through J4 before the beta of I26 and I27 went out, and I29 at the owner's word; its J4 the whole pack on `qas` bdc1a78 and the change's scenarios on 284af33, I29's (MV1, MV2, MV4, MV5, MV8, V8, DB1) once deployed.

## Where this comes from

A screenshot of the Smart Boiler page's Overview on a phone, the owner's real boiler, 2026-12-09:
the chart "Last 24 h" is not readable.

- Flow and return, drawn point by point over 24 h, make a dense band of spikes; at a phone's width
  one burn is a few pixels wide.
- Five lines share the band 45–50 °C: the water the plugin asks, the tank, the tank's setpoint, and
  flow and return at their peaks. Their colours are close (orange, pink, magenta).
- The temperature axis runs 10–70 °C, so a third of the height is empty.
- Three hour marks for the day.
- The four lanes below (VT's call, the flame, heating, hot water) read well.

## The owner's decisions (2026-12-09)

1. Split the chart into two or three charts on one time axis.
2. The mock-up made that day is approved (a private page of the owner's, not in the repository):
   - three charts on one time axis — the boiler's water, hot water, and the boiler's work (the
     lanes);
   - flow as a band from its lowest to its highest with its mean as a line, return as a line, the
     plugin's request as a dashed line;
   - hot water's charges shaded on the boiler's water, so the spikes they cause are explained;
   - hot water: the tank and its setpoint on their own low chart;
   - one vertical line for the moment through all three, its time above the first; the legend
     shows each line's value at that moment, and a tap on an entry hides its line;
   - more hour marks.
3. The plugin's request is named **setpoint** ("zadana" in Polish), not "the plugin asks" ("prośba
   wtyczki").

## Steps

- **I27.1 ✅ Three charts, one time axis.** The boiler's water, hot water, and the boiler's work, one
  under the other, on one time axis for the time range picked (I18: the last 24 h, today, yesterday,
  several days); one moment and one scrubber for all three, with play as today. A chart whose
  entities are not picked is left out: hot water without a tank sensor, a lane without its entity.
  The card on a dashboard of one's own (**Boiler: last 24 h**) gets the same.
- **I27.2 ✅ The boiler's water.**
  - Flow is grouped in equal slices of time, about one per two pixels of the chart's width (5 min for
    24 h on a phone); each slice draws its lowest and highest as a band and its mean as the line.
    Return is the slices' mean line. A slice without a reading leaves a gap: no line across missing
    data.
  - The setpoint (the plugin's request, the attribute it has today) as a dashed step line.
  - Hot water's charges (the hot-water signal on) shaded across the chart's height.
  - The temperature axis fits the values shown: their lowest and highest, rounded out to 5 °C, at
    least 20 K tall, lines every 10 °C. In °F, the same in Home Assistant's unit.
- **I27.3 ✅ Hot water.** The tank's temperature and its setpoint (dashed), from the entities picked
  today; the axis fits them, at least 10 K tall.
- **I27.4 ✅ The boiler's work.** The lanes as today: VT's call, the flame, heating, hot water — each
  with its state at the moment at its right end.
- **I27.5 ✅ The moment and the legends.** One vertical line through the three charts; its time above
  the first. Each chart's legend shows each line's value at the moment, in Home Assistant's unit; a
  tap on an entry hides its line and shows it again (for the page while it is open; nothing stored).
  Each entry a real button with a touch area of at least 44 px, and `aria-pressed`.
- **I27.6 ✅ Hour marks** every 3 h for a day, fewer or more for other ranges, so that labels never
  touch at 390 px; the range's end marked "now" where it ends now.
- **I27.7 ✅ Names and colours.**
  - "The plugin asks" / "prośba wtyczki" becomes **setpoint** / **zadana** in the chart's legend.
    The water tile, "Water — the plugin asks" / "Woda — prośba wtyczki", follows, so one value has
    one name on the page; the translations of every language the page has.
  - Flow orange, return blue, the setpoints neutral and dashed, the tank magenta, hot water's shade
    a light magenta; the lanes keep their colours. The pairs drawn together checked for colour-blind
    readers on the dark and the light theme before building.
- **I27.8 ✅ Tests.** Vitest: the slices (lowest, highest and mean; an empty slice; unknown and
  unavailable readings; a range with no data; one reading only; NaN), the axis (a single value, all
  values equal, °F), the legend's values at a moment and its toggles, the lanes' states at a
  moment, the hour marks for each range at 390 and 1280 px. The page's screenshots and the VTherm
  Dashboard's view (DB1) at 390 px in Polish and 1280 px in English.
- **I27.9 ✅ Docs.** The user guide (EN, PL) where it describes the Overview's chart and the card;
  `CHANGELOG.md` [Unreleased].

## J4

To be named by the pull request, from the runner's code (`devenv/j4/*.py`): the scenarios that
render the page or the VTherm Dashboard in a browser (DB1 and any that open the Overview).
