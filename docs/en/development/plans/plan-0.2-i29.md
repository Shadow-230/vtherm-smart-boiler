# Plan 0.2, step I29 — A mixing circuit shown on every view

Status: planned 2026-12-11 with the owner's decisions of the same day and built the same day at the owner's word,
on its own branch with one pull request to `dev`, before 0.2.3-beta.8, which waits for it (the
owner, 2026-12-11). History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-11).** 0.2.3-beta.8 is the plugin's code of `qas` 284af33 with I29 (#455, and #456: the fixes after that J4), I30 (#459, every circuit's flow and return) and the version: I26, I27, I28 and I28.9 in one beta, as I28 was built and through J4 before the beta of I26 and I27 went out, and I29 at the owner's word; its J4 the whole pack on `qas` bdc1a78 and the change's scenarios on 284af33, I29's (MV1, MV2, MV4, MV5, MV8, V8, DB1) once deployed.

## Where this comes from

The owner's screenshots of the VTherm Dashboard on a test instance with I28 (2026-12-11): a floor
behind a mixing valve the plugin runs, on its own curve, is not seen on the chart **The last 24 h**,
and its curve's settings are not seen in **Boiler now**. A check of every view, on the page's
sample data with such a circuit and in the code (2026-12-11):

- The curve card draws the circuit's own line, its point and its settings (slope, shift, highest
  water) — on the page's Overview and in the dashboard's Boiler tab only, not on the dashboard's
  home.
- **The last 24 h** draws only the boiler's water. Control state keeps `mixing_circuits` out of
  the recorder (its mixed water changes with every reading), and the page does not know the
  mixed water's sensor: nothing of the circuit's past can be drawn.
- **Boiler now** names the circuit's target, mixed water and state, not its curve.
- The Overview's tiles have nothing of the circuit.
- The installation's drawing cuts the text under the circuit at 1280 px ("… · target sen…"), so
  the valve's state is not seen.
- **Status and alarms → Signals** lists the boiler's signals only; the mixed water's sensor, whose
  loss closes the valve, is not there.
- The Burner, Use and Analyses tabs are the boiler's and the house's; the journal and the alarms
  name the circuit already.

## The owner's decisions (2026-12-11)

1. The whole proposal, with its mock-up (a picture made that day, not in the repository):
   - **The last 24 h**: one chart per mixing circuit under the boiler's water — its mixed water as
     a line, its setpoint dashed, in the circuit's colour from the curve card, the times its valve
     was closed for safety shaded —, and a lane per circuit among the boiler's work: driven, closed
     for safety;
   - **Boiler now**: the circuit's mixed water and setpoint as figures and its own curve in words
     (slope, shift, highest water); the straight circuit names the main curve's slope and shift;
   - the Overview: a tile per mixing circuit — its mixed water, its setpoint and its state;
   - the installation's drawing: the text under a circuit on lines of its own, never cut;
   - **Signals**: a row per mixing circuit's sensor — fine, lost or not known.
2. The circuit's target is named **setpoint** ("zadana" in Polish), as the boiler's water since
   I27, wherever the page and the dashboard show it.
3. 0.2.3-beta.8 waits for I29.

## Steps

- **I29.1 ✅ The circuit's setpoint recorded.** A sensor per circuit behind a mixing valve the plugin
  runs, **Mixed water setpoint, circuit N**: its setpoint in Home Assistant's unit, unknown while
  control has none; its drive's state and a safety close's cause as attributes, recorded, so the
  chart draws its lane. Created with control, removed with the circuit or its type changed. Its
  mixed water stays the user's own sensor, which Home Assistant records already.
- **I29.2 ✅ The page told the entities.** The installation the page reads names, for each mixing
  circuit, its mixed water's sensor and the setpoint sensor of I29.1.
- **I29.3 ✅ The last 24 h.** A chart per mixing circuit, under the boiler's water, on the same time
  axis, moment and scrubber: the mixed water from its sensor's history, the setpoint from I29.1's
  history, a safety close shaded; its axis fits the values, at least 10 K tall. A lane per circuit
  among the boiler's work: driven (regulating, fully open, held), closed for safety, else empty. A
  circuit without history yet — the first hours after the update — draws what it has. The page and
  the dashboard's card alike.
- **I29.4 ✅ Boiler now and the tiles.** In the dashboard's **Boiler now**, each mixing circuit shows
  its mixed water and setpoint as figures and its curve in words (or its fixed water), and the
  straight circuit the main curve's slope and shift. On the Overview, a tile per mixing circuit:
  its mixed water, then its setpoint and its state.
- **I29.5 ✅ The drawing.** The circuit's name, kind and values on lines of their own under the
  drawing, so no word is cut at any width the page is drawn.
- **I29.6 ✅ Signals.** A row per mixing circuit: **<circuit>: mixed water** — fine while the drive
  reads it, lost when its safety closed the valve for a lost sensor, not known otherwise; a tap
  opens the sensor.
- **I29.7 ✅ Names.** "target" becomes **setpoint** / **zadana** in the page's and the dashboard's
  texts for a mixing circuit (the drawing, Boiler now, the curve card, the journal's words), in
  every language the page has.
- **I29.8 ✅ Tests.** Python: the sensor's value, attributes and unit, °F, unknown without a
  setpoint, no sensor without a mixing circuit, the installation's new fields, wrong and missing
  values. Vitest: the chart's series from the two histories (unknown, unavailable, NaN, a sensor in
  °F, a missing entity, no history), the lane's states, Boiler now's figures and curve words, the
  tile, the signal row; an installation without a mixing valve looks exactly as before. The page's
  screenshots with a mixing circuit (`?plugmix=1`), at 390 and 1280 px.
- **I29.9 ✅ Docs.** The user guide (EN, PL) where it describes the chart, Boiler now, the tiles, the
  drawing and the signals, and the new sensor; `CHANGELOG.md` [Unreleased].

## After J4 on `qas` bdc1a78 and 284af33 (the owner, 2026-12-11)

The testing session's report for the coding session (on the bench,
`results/vtherm_smart_boiler/2026-12-10-prompt-j4-bdc1a78.md`, read at the owner's word): no fault
in control; F35 in the plugin; L52 and L53 in the pack; two gaps — the page's save of a circuit's
curve and hot water during the hold of VT's "off" never brought about —, and the floor's base
with no tool to put it back. The owner's decision: these first, then 0.2.3-beta.8.

- **I29.10 ✅ F35.** The AI assistants' Settings tool tells a mixing valve's fields only for a
  circuit behind one the plugin runs, and of those only what its target and its drive use; a
  stored field not in force is left out.
- **I29.11 ✅ L52.** The mixing scenarios start control only once VT runs every calling room at
  full duty through a cycle start (`on_percent` ≥ 0.99, the valve on 70 s in a row); a hold window
  is judged on the looks while control heats; MV4 times the trip from the last unbroken stretch
  above the limit.
- **I29.12 ✅ L53.** The set-up adds the floor's circuit whenever the entry has none.
- **I29.13 ✅ The floor's base.** `base.py mixing`: the circuit's form back to its curve, its
  highest water and the limiter, its slope and shift saved as the page saves them; the runner's
  refusal names it.
- **I29.14 ✅ MV8.** The floor's curve saved through the page's command: out of bounds refused,
  saved and shown, the circuit's target following, put back.
- **I29.15 ✅ V8.** Hot water started while VT's "off" is held ends the hold at that step; not run
  where the hold in force is too short to tell. The flame going out by itself during the hold
  stays V6's, where it happens, and the in-process tests'.

## J4

None of J4's scenarios checks a view. MV1 (both circuits calling), MV4 (the mixed water too hot,
the valve closed) and MV5 (the sensor lost) of `devenv/j4/mixing.py` bring about the situations
the new chart, lane, tile and signal row show, on the two instances with a mixing circuit; the
views are then looked at by hand, as for I27.

I29.10 to I29.15: MV1, MV2 and MV4 with the wait of L52; MV8; V8 on the gateway; the set-up on the
stand-alone and entity instances; `base.py mixing` where an MV scenario is refused for the floor's
base; the Settings tool by hand (F35).
