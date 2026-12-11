# Plan 0.2, step I30 — Every circuit's supply and return

Status: planned 2026-12-11 with the owner's decision of the same day and built the same day at the
owner's word, on its own branch with one pull request to `dev`, after 0.2.3-beta.8's code reached
`qas`. History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-11).** I30 goes out in 0.2.3-beta.8, with I26 to I29: the owner put it into `qas` before the beta was tagged.

## Where this comes from

The owner's screenshot of the floor's new chart on a test instance (2026-12-11): the floor shows
its mixed water and setpoint, but not its return. The proposal — a circuit return sensor, shown
only — was answered: "every circuit must have a supply and a return".

## The owner's decisions (2026-12-11)

1. Every circuit has a supply and a return, and whoever has the sensors can add them — every
   circuit, also one fed straight from the boiler, whose water with several circuits behind a
   buffer or a separator is not the boiler's. Left empty, a straight circuit's are the boiler's.
2. The return is shown only (the proposal): control never reads it; a lost one shows "—" and
   raises nothing.

## Steps

- **I30.1 ✅ The settings.** Every circuit asks, at every level, its **Circuit flow sensor** and a
  new **Circuit return sensor** (`return_entity`), both optional. The form refuses a boiler signal
  as a circuit's own flow (but on a mixing valve the plugin runs, which has its own check) or
  return, and as a return the circuit's own flow sensor or another circuit's or role's entity;
  its filter anything but a temperature sensor. A straight circuit's own flow, as a mixed one's
  today, is what its rooms receive for "Gives no heat" and its too-hot alarm.
- **I30.2 ✅ The page told.** The installation the page reads names, for every circuit, the
  entities of its supply and its return (`supply_sensor`, `return_sensor`) — its own where picked,
  a straight circuit's otherwise the boiler's signals — and whether they are its own
  (`own_water`).
- **I30.3 ✅ The last 24 h.** A chart for every circuit with water of its own: its flow (a mixing
  valve the plugin runs: its mixed water) in its colour, its return in the return's blue, and that
  valve's setpoint and safety closes as in I29. A straight circuit without its own has none: the
  boiler's chart is its.
- **I30.4 ✅ Boiler now.** Each circuit's own supply and return as figures; a straight circuit
  without its own shows none — its water is the boiler's, in the water group (the owner's screenshot
  of 2026-12-11: they were shown twice).
- **I30.5 ✅ The drawing.** A circuit's own supply at its valve (where the plugin does not run it)
  and its return right of its return pipe; on a narrow card, both named in its list.
- **I30.6 ✅ Tests.** Python: the form at the simple level for each kind, the save and the read,
  each mix-up refused, a stray return on a straight circuit, the page's fields, the Settings tool.
  Vitest: the series (unknown, NaN, °F), the charts, Boiler now's figures, the drawing's values
  and the narrow list, an older plugin's answer. The J4 set-up picks the simulator's floor return.
- **I30.7 ✅ Docs.** The user guide (EN, PL): the circuit's fields, every circuit's supply and
  return; `CHANGELOG.md` [Unreleased].

## J4

No scenario checks a view. MV1 (both circuits calling) brings about the floor's return moving
with its mixed water, on the stand-alone and the entity instances set up again with this
commit's `setup_instance.py`, which picks `sensor.boiler_sim_mixing_return`; the chart, Boiler now
and the drawing are looked at by hand. DB1 mounts the dashboard's widgets with them.
