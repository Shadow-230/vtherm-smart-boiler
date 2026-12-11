# Plan 0.2, step I28 — A circuit behind a mixing valve, controlled by the plugin

Status: planned 2026-12-09 with the owner's decisions of the same day, for 0.2.3; its open
decisions (below) are answered before the build; built at the owner's word, on its own branch with
one pull request to `dev`. History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-11).** 0.2.3-beta.8 is the plugin's code of `qas` 284af33 with I29 (#455, and #456: the fixes after that J4), I30 (#459, every circuit's flow and return) and the version: I26, I27, I28 and I28.9 in one beta, as I28 was built and through J4 before the beta of I26 and I27 went out, and I29 at the owner's word; its J4 the whole pack on `qas` bdc1a78 and the change's scenarios on 284af33, I29's (MV1, MV2, MV4, MV5, MV8, V8, DB1) once deployed.

## Where this comes from

The owner, 2026-12-09: one boiler, two circuits — radiators fed straight from the boiler, and
underfloor heating behind a mixing valve. The valve must give the floor either a fixed water
temperature or one that follows a curve of its own. The plugin has one curve, so it can serve only
the circuit fed straight.

What the plugin does today (scope §5, "Boilers — any boiler that talks to HA"; I8, decision F6):
- one circuit fed straight from the boiler is controlled, with the one curve;
- beside it, up to three circuits behind a fixed thermostatic valve (`passive_fixed`: the plugin
  only keeps the water under their maximum) or run by other automation (`separate`: the plugin
  keeps the boiler's water at least at their need while they ask, from an entity the user picks);
- a circuit the boiler mixes (`through_boiler`, CH2) or a second circuit fed straight blocks
  control, with a blocker that says why;
- "Per-circuit curves come with CH2" (scope) — later.

So a floor behind a mixing valve works today only where something else works out its water and
drives the valve; the plugin then follows its need. The owner: control must be complete — the
plugin works out the floor's water and drives the valve —, or it gives nothing.

## The owner's decisions (2026-12-09)

1. In 0.2.3, before the release candidate.
2. Complete control: the plugin works out the mixed circuit's water and drives its valve; a sensor
   alone is not enough.
3. For example, at 0 °C outdoors the radiators get 45 °C and the floor 30 °C: the boiler gives the
   water the warmest calling circuit needs, and the valve mixes the floor down to its own.

## The owner's answers (2026-12-09)

- Decision 1: **A and B** in 0.2.3; C (the three-point actuator) is not in 0.2.3.
- Decision 2: yes, the circuit's pump stays the installation's.
- Decision 3: yes, a margin of 5 K.
- Decision 4: **the week counts from the beta that carries I28** on the owner's boiler (answer a). The
  rule for an installation with only a straight circuit stays the same; the code that works out
  the boiler's water is rewritten to serve several circuits, so a week on the real boiler checks
  the new code, not only the tests.
- One averaging function for every curve (the existing one), each curve passing its emitters'
  time constant: the floor slow, the radiators faster (the owner, 2026-12-09, answer a).
- **No swinging water** (the owner, 2026-12-09): radiators' valves open and close often, so a
  circuit that called keeps its claim on the boiler's water for 30 minutes after its last call
  (provisional); the water rises at once (through the ramp and the write deadband) and falls to a
  lower need only once the higher circuit has not called for that long. A circuit's own valve
  still follows its own target.
- **The literature decides the values** (the owner, 2026-12-09): every provisional value and rule of
  this plan — the mixing margin, the 30-minute claim, the outdoor averaging, the valve's loop, the
  floor's protection, the target writes — is checked against the literature and the makers'
  publications by agents side by side, and the build uses what they say, as I13 did.
- **No pull request before the owner's review** (the owner, 2026-12-09): once built, the owner gets
  a summary of what was built and why; the pull request is opened only after that. I26 and I27 keep
  their usual flow.

## Open decisions (as first asked)

1. **Which valve drives in 0.2.3** (each one a field where the user picks the entity):
   - **A — a controller that takes a target temperature** (a mixing module, an ESPHome controller,
     a `number`, `input_number` or `climate` entity): the plugin writes the floor's water; the
     controller runs the valve. Recommended: yes.
   - **B — a valve that takes a position** (a `number` or `valve` entity, 0–100 %): the plugin runs
     the valve's loop itself on the mixed water's sensor. Recommended: yes.
   - **C — a three-point actuator on two switches** (open and close, with its run time): the plugin
     pulses them on the mixed water's sensor. Common, and harder to make safe. Recommended: after
     A and B, in the same step if time allows, else in a later beta before the release candidate.
2. **The circuit's pump:** left to the installation in 0.2.3 (the plugin does not switch it).
   Recommended.
3. **The mixing margin:** the boiler's water at least the mixed circuit's target plus 5 K while it
   calls (provisional, K4-style). Recommended.
4. **The quiet days:** I28 changes how the boiler's water is worked out for every installation, so
   the week of the release criteria counts from the beta that carries I28 on the owner's boiler.
   Recommended.

## Steps

- **I28.1 ✅ The circuit kind.** A new circuit control, "mixing valve run by the plugin", beside
  `unmixed_shared`, `through_boiler`, `separate` and `passive_fixed`. Its fields: what it heats
  (radiators, underfloor, convectors; its rooms as today), its highest water temperature (an
  unmixed floor's above 55 °C confirmed, as I22), its target — **fixed** (one temperature) or **a
  curve of its own** (a slope and a shift, as the main curve's, with an underfloor default) —, the
  mixed water's sensor (after the valve), and the valve's drive (decision 1). The config flow and
  the options, their translations (EN, PL) and descriptions of what each does and risks; a
  migration that leaves stored entries as they are.
- **I28.2 ✅ One outdoor temperature for the house.** First drafted as each curve's own average by
  its emitters; the literature check (2026-12-09: Siemens RVS46/LMS14 "Gebäudezeitkonstante",
  Viessmann Vitotronic coding 90, Buderus RC310 "Dämpfung") found the makers damp the outdoor
  temperature once, for the building, never by emitter, and the owner's rule is that the
  literature decides: one effective outdoor temperature for the house, through the one existing
  function (`core/curve.py`), passed to every curve; its time constant 12 h with a floor anywhere,
  else 3 h (`outdoor_time_constant`, fed by `control_config.house_emitters`).
- **I28.3 ✅ The boiler's water.** The highest need among the circuits that call: the straight
  circuit's curve; each mixed circuit's target plus the mixing margin; a `separate` circuit's need
  as today. Capped as today by the boiler's maximum and the straight circuit's maximum; where only
  the mixed circuit calls, the boiler's water is its target plus the margin, so it runs cooler. A
  circuit calls where one of its rooms calls (VT's decision per room).
- **I28.4 ✅ Driving the valve.**
  - A: the target written to the controller, on a change of at least 0.5 K and at most once a
    minute, kept within the circuit's maximum and the entity's own limits and step; read back where
    the entity tells.
  - B (and C if decided): the plugin's loop on the mixed water — a proportional-integral loop with
    a slow integral and a bounded step, at most the circuit's maximum; the valve closed while no
    room of the circuit calls; the loop's state shown.
  - Every drive: never above the circuit's maximum; the mixed water above the maximum by 2 K for
    60 s closes the valve (A: the target to its lowest) and raises an alarm; the mixed water's
    sensor lost closes the valve and raises an alarm (A: the controller keeps its own safety, the
    target goes to its lowest); none of this rests on the floor's own safety thermostat, which the
    user guide tells to keep.
  - The hand-back: A puts back the target found before control; B and C leave the valve closed
    (the floor without heat rather than too hot), and the user guide says so.
- **I28.5 ✅ What the user sees.** On the Smart Boiler page: the curve card shows each curve (the
  floor's dashed), the schematic the mixing valve with its target, the mixed water and the valve's
  state; Control state and the diagnostics carry each circuit's target; the AI assistants' tools
  tell them; the journal notes the circuit's target written (changes of 1 K or more) and the
  valve's safety closes.
- **I28.6 ✅ The simulator and J4.** The simulator gets a circuit behind a mixing valve (a mixed
  water from the boiler's flow and the circuit's return, a valve with a position and a run time,
  and a controller that takes a target). New scenarios: both circuits calling (the boiler at the
  radiators' curve, the floor at its own); only the floor calling (the boiler at the floor's target
  plus the margin); the mixed water too hot (the valve closed, the alarm); the sensor lost; the
  hand-back; the fixed target.
- **I28.7 ✅ Tests.** Core tests first (the targets, the boiler's water, the loop), with the negative
  cases at every input boundary: the mixed water unknown, stale, NaN, in °F, swapped with the
  boiler's flow; a target above the maximum; the valve's entity missing or read-only; two circuits
  naming the same valve or sensor; the curve's fields out of range. Integration tests through the
  config flow and `control.py`; the page's tests.
- **I28.8 ✅ Docs.** Scope §5 (the circuits table, "per-circuit curves come with CH2"), §11; the user
  guide (EN, PL): the circuits, the new kind, its fields and risks, the floor's safety thermostat;
  `technical.md` (EN, PL); `test-environment.md` (EN, PL); `CHANGELOG.md` [Unreleased]. Plan 0.3's
  W14 is replaced by this step.
- **I28.9 ✅ The mixing circuit's curve set on the page** (the owner's decision of 2026-12-10, on
  seeing the curve card with the floor's line and no way to change it there: "the curve must be
  set from the UI"; I14.12 already keeps the main curve's slope and shift off the settings forms).
  The circuit's form no longer asks its curve's slope and shift: the slope its rooms give is
  stored at the save, the shift 0 until changed. The page's form (`page_schema`) names each
  mixing circuit on a curve of its own by its ID (`mixing_slope.<id>`, `mixing_shift.<id>`), with
  the form's bounds; the page's save takes them by circuit (`curve/save`'s `circuits`) through the
  same settings, and refuses a circuit not offered, a value outside the bounds, NaN or a wrong
  type, changing nothing. The curve card's preview offers the curve to change — **Main** or the
  circuit — above the sliders; the circuit's draft is asked of the plugin as its saved line is,
  drawn solid in its colour over the saved dashed one, its checks hold the save back, and one save
  stores every curve changed. An edit of the circuit in the settings keeps the page's values. J4:
  the set-up's floor and MV7's switch back answer the form without them.

## J4

The scenarios of I28.6, named by the pull request from the runner's code; the instances that carry a
mixing circuit are set up by `devenv/j4/setup_instance.py`.
