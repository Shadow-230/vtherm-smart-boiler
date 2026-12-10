# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 10 and 11 December 2026, on the `qas` branch (commit bdc1a78: I26, I27 and I28), on Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- section 4.22 for this version;
- section 5 for the burner's starts;
- L52, L53, F35, O3 and O4 in section 7.

The report of the tests before it is [`2026-12-09-test-report.md`](2026-12-09-test-report.md).

## In short

- **Beta 7 is what we tested on 9 December.** Its released files are exactly that code with the new
  version number.
- **The new version bdc1a78: 41 tests, 58 runs.** 54 runs passed. Three failed at the first try
  because of the tests themselves, and each passed when repeated properly. One test needs a day
  between its two parts: ⟨TBD-Z8⟩.
  - **VT's "off" no longer lights the burner.** While the burner burns, the plugin still waits
    before it follows VT's "off", as before. With the flame out it follows VT at once, so the
    boiler is not kept ready to light again. This is what happened on your boiler three times in
    16 hours, and a new test checks exactly that case.
  - **How long that wait is now comes from your own house.** On an installation with a few days of
    history the plugin worked out 130 s by itself; a new one starts at 2 minutes.
  - **"Stopped" still ends the heating at once**, also during that wait.
  - **With a relay**, the heating is still kept through VT's start delay while the burner burns, and
    the relay follows the valves.
  - **A floor behind a mixing valve, run by the plugin, works with both kinds of valve:**
    - a valve whose own controller takes a temperature;
    - a valve that takes a position.

    All seven tests passed on both:
    - the floor's water at its own curve;
    - the boiler's water at what the floor needs when only the floor calls;
    - the radiators' warmer water kept 30 minutes after their last call;
    - the valve closed about a minute after the floor's water gets too hot, and the boiler's water
      limited to 45 °C when the valve does not close;
    - the valve closed when its thermometer is lost;
    - control handed back safely;
    - a fixed floor temperature.
  - **The new Overview chart** shows without error in the real VTherm Dashboard, on a computer and on
    a phone-sized screen.
  - **The AI assistants' Settings tool and the diagnostics** show the new wait and the floor circuit,
    and give away no password.
  - **The older tests on the two houses that now have a floor** passed: the stand-alone gateway, hot
    water, and the entity path.
- **The three tests that failed at first** set a room "cold" in the middle of VT's cycle. VT only
  uses the new value at its next cycle, so the boiler paused for a few minutes and the test measured
  in that pause. The plugin did the right thing each time. The test needs a fix (L52).
- **Something to think about, not a fault:** a floor behind the valve only gets heat while VT calls
  for it, because the boiler follows VT. With short VT cycles its water stands still between calls.
- **The burner's starts** are measured again from 16:03 our time on 10 December: ⟨TBD⟩.
- **Our own slips:**
  - In the morning, a dashboard test we ran on the installation measuring the starts switched its
    control off, so the first measurement compared two installations without the plugin. We switched
    control back on at 16:03 and started the measurement again. The same test had also switched off
    control on the installation you look at; it was switched back on at the same time.
  - A question we put to you stopped our work for about 3.5 hours while we waited for the answer.
    Nothing important was missed, but two final checks ran late.

## What we tested

| Area | Result |
|---|---|
| Beta 7: the released files are the tested code | yes |
| VT's "off" never lights the burner | works |
| The wait learned from the house | seen (130 s on one installation); not yet checked by a test |
| "Stopped", VT's start delay, the relay | works |
| A floor behind a mixing valve, both kinds of valve: water, claims, safety, hand-back | works |
| The Overview's new chart and the plugin in the VTherm Dashboard | no error |
| The AI assistants' Settings tool, the diagnostics | works; one list shows fields that do not belong (low) |
| The older tests on the changed houses | works |
| The burner's starts at +8 °C | ⟨TBD⟩ |

## What needs a decision

- **Nothing in the plugin.** No fault was found in what it does with the boiler or the valve.
- **Two fixes for the tests** (L52, and a small one, L53), and a cosmetic one for the Settings tool (F35), for the coding
  session.
