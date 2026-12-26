# Smart Boiler for Versatile Thermostat — test report

Status: history — in English only; added to with each test run until this version is released, then kept as it is. The current documents: [the documentation map](../../README.md).

**Tests of W32, "the water follows the rooms that call", in real Home Assistant installations with a simulated boiler, gateway and house, 24 and 25 December 2026, on its own branch at commits 8fc8b3ee, 33c0bf1a, 31e4058c, b245b78f, 77b993d1, 5f5e1cc2 and cf9de06c, and at 877895b9, which adds the measured building values, on Home Assistant 2026.12.1, Versatile Thermostat 13.0.1 (the last three commits on 13.0.2), SmartPI 1.2.0 and the VTherm Dashboard 0.5.2**

This is the plain-language report of the version after 0.2.8, one for the whole version. The
detailed technical report is [`unreleased.md`](unreleased.md). The report of the tests before it is
[`2026-12-22-test-report.md`](2026-12-22-test-report.md).

## In short

- **Everything new in W32 works on the test installations.** The water follows the warmest circuit
  that calls, each circuit can have its own water, and the boiler can mix a second circuit itself.
- **We found three faults in the plugin. All are fixed and seen fixed.** Failed starts of the boiler
  could be counted twice after two resets, which could raise a false alarm; 0.2.8 has this fault
  too. And with only the circuit that the boiler mixes itself heating, the page and the dashboard said that
  nobody was calling for heat; the heating itself was right. The third is the next point.
- **Control now comes back only when you say so.** After the plugin has stepped aside for another
  controller, its notice in Repairs has a button, "Restore control"; it no longer comes back by
  itself. We found that with the other controller still holding its value, the plugin stayed in
  control on paper while the boiler ran at the other's temperature. Now it steps aside again after
  about six and a half minutes.
- **What worked before still works.** We ran the whole set of tests, not a sample. Five tests failed
  once and passed when repeated: four because of the moment or the state they started in,
  one because of a burn of a tenth of a second missing from the plugin's own copy of the history. That copy is
  now fixed, and the test passes.
- **The update from 0.2.8 went through on all eight installations.** Where two circuits are fed
  straight from the boiler, control waits until you answer which water each needs. That is meant.
- **Versatile Thermostat 13.0.2, out on 25 December, works too.** We repeated five short tests on it:
  VT's threshold, its settings, its decision missing for a while, and heating with a gateway without a
  thermostat.

- **The last two versions passed all fifteen new tests for W32 and a short check of the rest.** The update from 0.2.8, the
  history's copy, a floor with water of its own, a second circuit out of reach, the page's data, and
  undoing a reset of the measured heat loss after a restart.

## What we tested

| Area | Result |
|---|---|
| Update from 0.2.8 with one circuit: control goes on | works |
| Update from 0.2.8 with two circuits: control waits, a repair asks about each circuit | works |
| Two circuits straight from the boiler: the warmest need wins, and the water stays 15 minutes after the last call, or as long as VT's cycle where that is longer | works |
| The lowest limit of the circuits is never passed | works |
| Floor rooms and radiators on one circuit, the floor with water of its own | works |
| A second circuit that the boiler mixes, over ESPHome and with EMS-ESP's module: both circuits, only the floor, only the radiators | works, played on the simulator |
| The same circuit in trouble: it keeps an old value, the boiler has none, or does not run it. It alone is given back and the rest heats on | works |
| A thermostatic valve on the floor, the boiler's water 10 °C over the floor's | works |
| A boiler that cannot go below 45 °C: one test 2 °C warmer, then control goes on, with a notice | works |
| Another controller that holds its own value: control steps aside | works |
| Seventy quiet minutes after that: control stays away until you press the button | works |
| "Restore control" on a gateway with and without a thermostat, and with a relay. While something else is in the way it refuses and says so | works |
| The button, or control switched off and on, while the other controller still holds its value: control steps aside again | works after the fix |
| Starting control for the first time while such a value already stands: a warning only | works |
| A setpoint that reads 0 for a moment: three times in an hour nothing happens, after that control steps aside: at the fourth, or at the fifth where the fourth is very short | works |
| The page and the dashboard, in Polish and English | work; one wrong sentence, fixed |
| The mixing valve that the plugin drives, as before W32: normal work, too hot, the sensor lost, handed back | works |
| The gateway: restarts, lost connections, commands not taken, another controller | works |
| Six hours of control without a break | works: no alarm, the water sent every 30 seconds |
| A boiler switched by a relay | works |
| A boiler controlled through entities, EMS-ESP over MQTT among them | works |
| A gateway without a thermostat, and the hot-water request | work |
| VT's central boiler, rooms that drop out, windows, the outdoor cut-off, °F | work |
| A second circuit whose devices drop out: told after three minutes, the first heats on, and it comes back by itself | works |
| The measured heat loss reset, Home Assistant restarted, the reset undone: the value returns, and the journal has both | works, on simulated heating days |
| Counting the boiler's failed starts and lost flames | works after the fix, the week's warning too |

## Good to know

- On a gateway without a thermostat, a setpoint that stays at 0 does not make the plugin step aside.
  It keeps sending its own water, and after about 10 minutes it tells you that the boiler does not
  take the command. This is as before W32.
- After the boiler's own reset, one failed start can go uncounted: the one that brings the count
  exactly back to where it stood.

- After a step aside, a boiler that by itself keeps its water warmer than the plugin asks looks like
  another controller, and the plugin steps aside again. The guide says so.

## What these tests could not show

- Whether a real boiler with EMS-ESP's mixing module, or one with ESPHome, takes the second
  circuit's temperature and keeps it. That needs such a boiler.
- The comfort correction: this version does not offer it.
- How often the boiler starts over several days: left out, as W32 does not change when it starts.

- A radiator whose valve Versatile Thermostat regulates itself: our simulator has none, so that
  change has automated tests only.

## What is left

- Nothing for the coding session from these tests.
