# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 16 December 2026, on the `qas` branch at commit 67dc3dee, on Home Assistant 2026.12.1, Versatile Thermostat 12.1.1, SmartPI 1.1.3 and the VTherm Dashboard 0.4.0**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md),
section 4.1. The report of the tests before it is [`2026-12-13-al-test-report.md`](2026-12-13-al-test-report.md).

## In short

- **The newest Versatile Thermostat and SmartPI work with the plugin.** All eight test
  installations were raised to VT 12.1.1 and SmartPI 1.1.3 and came up as before. VT's new
  behaviour — it cancels its start delay when the call goes away, and begins a fresh one when it
  comes back — is followed: the boiler waits, then heats.
- **Saving a setting no longer stops the boiler where it does not need to.** With a gateway whose
  setpoint lapses by itself, a save now keeps control and the boiler keeps heating. Where it must
  still hand back (a device that keeps its value, such as the entity installation), it still does.
- **The stand-alone test of that failed, but not because of the plugin.** That installation has a
  floor circuit behind a mixing valve, and the plugin deliberately hands back while a mixing valve
  is held. With the floor circuit taken out for a moment, the same test passed. The test needs
  fixing, not the plugin.
- **The old modulation-cap code is gone.** An installation updated from the first beta with a cap
  in force gets a single warning with what to do, and nothing is written to the boiler for it; one
  updated from the second beta gets no warning at all.
- **The pages:** the heating curve now has colder on the left and the water going up; "Boiler now"
  draws hot water only with the flame and moving water only with the pump; the word
  "experimental" is gone. No page shows an error.
- **The long run passed:** 3.5 hours of control at −2 °C, one room run by SmartPI 1.1.3 and two by VT's own TPI. The boiler
  followed the rooms all along, no alarm, hot water left alone. Two rooms stayed a little cool with
  the default curve, and the plugin said so, as it should.

## What we tested

| Area | Result |
|---|---|
| VT 12.1.1's start delay, cancelled and begun anew | works |
| VT's delay and its "off" while the boiler heats, on the gateway and on the relay | heating held, as it should be |
| VT's "Stopped" | heating ends at once |
| A settings save keeps control (gateway with a room thermostat; stand-alone without the floor) | works |
| A settings save on the entity installation still hands back | works |
| Reloads, disabling, a restart, a crash of Home Assistant | as before |
| Updating from an early beta with a modulation cap | one warning, nothing written |
| The pages and the VTherm Dashboard 0.4.0 | no error |
| 3.5 hours of control | works |

## What is left

- Nothing in the plugin.
- For the tests (the coding session): the stand-alone save test must run without a held mixing
  valve; one relay test named in the change list never runs; two tests could print what they
  passed on.
- The README's new pictures of the curve and the overview: taken; they wait for the owner's look
  and a pull request of their own.
