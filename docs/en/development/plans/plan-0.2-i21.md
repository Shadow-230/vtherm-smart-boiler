# Plan 0.2, step I21 — SmartPI 1.0's new inputs and the plugin

Status: planned 2026-12-08 at the owner's request, with the owner's decisions of the same day; I21.1 to
I21.3 built the same day on one branch, one pull request to `dev`; I21.5 and I21.4 after the
release. History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

SmartPI 1.0 was released on 2026-12-03 (1.0.2 on 2026-12-07). A session on the owner's own
installation found that its blueprint, written for SmartPI 0.6.x, paused SmartPI's learning
through its action, and that in 1.0 this pause cancels a calibration in progress. The owner asked
what of SmartPI 1.0's new options the plugin can use. The analysis, read over the network from
SmartPI's tag 1.0.2, is in `research/2026-12-08-smartpi-1-0-2-options.md` (git-ignored).

## Facts (SmartPI 1.0.2, checked 2026-12-08)

- One learning block, four causes: the pause by `set_smartpi_learning` (saved), a "disturbance"
  entity, a "heating unavailable" entity, and a water sensor without a value
  (`smartpi/learning_block.py`). An entity is a `binary_sensor` or an `input_boolean`; only `on`
  counts; it is read at the start of every calculation.
- The pause by the action cancels a calibration in progress and refuses new ones. A block by an
  entity puts a calibration off: its pulses wait until the block ends (`smartpi/calibration.py`).
- "Heating unavailable" holds every learning and the integral; once off, the integral stays held
  for the effective dead time. Every "on" seen goes into a log; a calibration pulse does not start
  while the log shows a cut in the same hours of one of the two days before, over the pulse's
  3–6 h window, and a cut ends a pulse in progress (`smartpi/pulse_timing.py`, `cut_expected`).
- "Disturbance" holds every learning, the integral free.
- "Hot-water heating": with a water sensor, SmartPI works in power at a reference water
  temperature (75 °C radiators, 45 °C floor, exponent 1.2) and sends VT that power divided by
  the radiator's share at the measured water (`smartpi/water_curve.py`; `algo.py` 709–771); a
  thermostat that has learned is converted once (`smartpi/water_transition.py`). Without a sensor
  its outdoor feed-forward is off. The author has benched no fixed-temperature supply yet and
  published no field result (`.agents/context/status.md`).
- Automatic calibration: 3 days after an upgrade that left only carried-over values, or after a
  learning stage that kept nothing; at most 3 attempts per mode, 20 h apart, in a quiet night
  window (`smartpi/auto_calibration.py`).

## The owner's decisions (2026-12-08)

1. **D1:** the user guide recommends "Hot-water heating" with a water sensor — the circuit's flow,
   else the boiler's — for every SmartPI room the plugin's curve feeds, after the check above.
2. **D2:** VT's activation delay no longer counts as "Gives no heat".
3. **D3:** monitoring only gets a recipe in the user guide — a template sensor of the user's own
   from VT's central boiler, hot water and the boiler's fault — not a sensor of the plugin's: the
   plugin cannot see VT's call there.
4. **D4:** a hand-back stays "Gives no heat"; the guide says SmartPI then holds its integral for
   as long as it lasts.
5. **D5:** the SmartPI 0.6.x automation stays in the guide, with a warning to remove it on 1.0.
6. The beta.6 release notes get no SmartPI warning.
7. **The water sensor by circuit** (the owner, after the release, options A and C): a circuit
   behind a mixing valve without its own flow sensor leaves SmartPI's hot-water heating off —
   the boiler's flow is warmer than the water after the valve —, unless a sensor is fitted after
   the valve; no water sensor of the plugin's (the boiler's and the circuits' own suffice).

## Steps

- **I21.1 ✅ The documentation.** The user guide (EN, PL): §4.6 and §4.11 — SmartPI 1.0 and the
  water temperature (D1), what SmartPI does with "Gives no heat", the delay left out (D2), the
  hand-back's held integral (D4), the 0.6.x automation's warning (D5), the template for
  monitoring only (D3); `scope.md` and `technical.md` (EN, PL); `CHANGELOG.md` [Unreleased].
- **I21.2 ✅ `CLAUDE.md`'s facts on SmartPI** brought to 1.0.2.
- **I21.3 ✅ VT's activation delay is no cut.** `core/boiler_call.py` `no_heat`: off during the
  delay, the reason `activation_delay` of "Gives no heat" removed with its translations; **Heat
  call** keeps its own. Test first: `tests/core/test_boiler_call.py`
  (`test_vt_activation_delay_is_no_cut`).
- **I21.4 ✅ A start under a real VT.** With VT's delay 0, a room starting to call may be seen before
  VT turns its helper on, and "Gives no heat" show `vt_not_calling` for a moment. SmartPI reads the
  entity only at a calculation, so a short blink is rarely seen, but a longer one would act as the
  delay did. A test with the real VT (CI only: VT is fetched there) records the sensor's states as
  a room starts to call; a fix only if it shows a gap. Built: `tests/integration/test_vendor.py`
  (`test_gives_no_heat_does_not_blink_as_a_real_vt_starts_and_stops_the_boiler`) records every
  state the sensor is written as the room starts and stops calling: it stays off throughout, on
  VT 12.0.0 and 10.6.5 — no fix. The test fails when a hot-water draw turns the sensor on inside
  the window, so it would see a blink.

- **I21.5 ✅ The water sensor by circuit** (decision 7): the user guide (EN, PL) gives a table —
  radiators or underfloor without a mixing valve: the boiler's flow; a mixing valve with its own
  sensor: that sensor; a mixing valve without one: the option off, or a sensor fitted after the
  valve; `CHANGELOG.md` [Unreleased].

## J4

V3 (`devenv/j4/vt_boiler.py`) sets VT's activation delay to 120 s and reads "Gives no heat" while
the rooms wait it: brought to I21.3 (it now expects "off", the control state's reason still
`activation_delay`), to repeat once deployed. The core tests cover I21.3; I21.4 is CI's.
