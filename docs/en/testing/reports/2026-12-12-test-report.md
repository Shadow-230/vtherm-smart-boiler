# Smart Boiler for Versatile Thermostat — test report

Status: history — kept as it was written, in English only. The current documents: [the documentation map](../../README.md).

**Tests in real Home Assistant installations with a simulated boiler, gateway and house, 10 to 12 December 2026, on the `qas` branch from commit bdc1a78 to ef3e819, 0.2.3-rc.1's code (I26 to I31), on Home Assistant 2026.12.1, Versatile Thermostat 12.0.0 and SmartPI 1.0.2**

This is the plain-language report. The detailed technical report is [`unreleased.md`](unreleased.md):
- section 4.22 for bdc1a78, and 4.23 for the seven versions after it;
- section 5 for the burner's starts;
- L52–L54, F35, F36, F38, F39 and O3–O6 in section 7.

The report of the tests before it is [`2026-12-09-test-report.md`](2026-12-09-test-report.md).

## In short

- **Beta 7 is what we tested on 9 December.** Its released files are exactly that code with the new
  version number.
- **Beta 8 came out on 11 December from f2aec5b**, one of the versions tested here. Its released
  files are exactly that code. We checked this a day late, on 12 December.
- **How the plugin drives the boiler has not changed since bdc1a78.** The seven later versions changed
  the pages, the settings and the tests. So bdc1a78 got the full set of tests, and each later version
  got the tests for what it changed.
- **bdc1a78: 41 tests, all passed.**
  - Three failed at the first try because of the tests themselves, and passed when repeated
    properly.
  - One needs a day between its two parts. It passed on 11 December.
  - What they showed:
    - **VT's "off" no longer lights the burner.** While the burner burns, the plugin still waits
      before it follows VT's "off". With the flame out it follows VT at once.
    - **How long that wait is now comes from your own house.** On installations with history the
      plugin worked out 130 s and 100 s by itself; a new one starts at 2 minutes.
    - **"Stopped" still ends the heating at once**, without that wait.
    - **With a relay**, the heating is still kept through VT's start delay while the burner burns.
    - **A floor behind a mixing valve, run by the plugin, works with both kinds of valve:** one
      whose controller takes a temperature, and one that takes a position. Its water follows its own
      curve, the valve closes when the floor's water is too hot or its thermometer is lost, and
      control is handed back safely.
    - **The new Overview chart** shows without error in the real VTherm Dashboard.
    - **The older tests on the two houses that now have a floor** passed.
- **The later versions:**
  - **The floor's curve is set on the Smart Boiler page** (284af33). It is saved, kept and used at
    once, and values out of range are refused.
  - **The floor is shown on every view** (f4de7f2): its tile, its chart, its valve and Boiler now.
    A new sensor keeps a history of the floor's setpoint.
  - **Every circuit can show its own flow and return** (1efae75). A circuit fed straight from the
    boiler no longer repeats the boiler's water (f2aec5b).
  - **The Burner tab says "too few full burns to judge"** instead of a figure from one or two burns.
    The alarms' summary names what it cannot check yet (a3c6d52).
  - **New tests:** hot water starting while VT's "off" is held (f4de7f2), and the burner going out
    by itself then (582a19b). Both end the wait at once.
  - **0.2.3-rc.1's code** (ef3e819): texts with a number now read right for any number. In Polish,
    for example, "krótkie (poniżej 10 min): 3" instead of "3 krótkich". It was checked in Polish
    and English, on a computer and a phone-sized screen, with no error.
- **Small things we found, all fixed before the last version:**
  - the AI assistants' settings list showed fields that did not belong;
  - a circuit without a name had a chart called "1" instead of "Circuit 1";
  - in Polish, words under the drawing were cut off.
- **Fixes to the tests:**
  - the floor tests measured while the boiler was pausing (L52, L54). They now wait, and measure
    while the burner burns;
  - setting up a test installation again now adds a missing floor circuit, with its whole curve
    (L53).
- **The burner's starts at +8 °C, over 24 hours: this passes.**
  - With the plugin: 50 starts. Without it: 82. That is about 40 % fewer.
  - Burns lasted 12 minutes instead of 8.
  - The rooms were a little warmer, about 0.1 °C.
- **Something to think about, not a fault:**
  - a floor behind the valve only gets heat while VT calls for it, because the boiler follows VT;
  - when only the floor calls, the boiler's water is 5 °C above what the floor needs. A boiler that
    lights again only 5 °C below its target lets the floor's water drop about 2 °C between burns.
- **The test machine stopped** for about 8 hours on the night of 10 December, because too much memory
  was in use. Two tests were cut and run again, and the starts were measured again from the start.
- **Our own slips:**
  - On 10 December a dashboard test switched off control on the installation measuring the starts,
    so the first measurement was void. We started it again.
  - A question we put to you stopped our work for about 3 hours 40 minutes.
  - On 11 December we assumed a cut test would put the floor back by itself. It did not, so the test
    did not run until we put the floor back by hand.
  - Twice we first looked at a page in the wrong language, and repeated it. This changed no
    result.
  - Our page check opened some tabs by their address, which kept showing the tab already open.
    So on two versions we did not look at the Status tab, nor, in Polish, at the Use, Analyses and
    Journal tabs. Other checks found no error on them. On 0.2.3-rc.1's code we looked at every tab
    in both languages.

## What we tested

| Area | Result |
|---|---|
| Beta 7: the released files are the tested code | yes |
| Beta 8: the released files are the tested code (f2aec5b) | yes |
| VT's "off" never lights the burner. The wait ends when the burner goes out or hot water starts | works |
| The wait learned from the house | seen (130 s and 100 s); not checked by a test |
| "Stopped", VT's start delay, the relay | works |
| A floor behind a mixing valve, both kinds of valve | works |
| The floor's curve on the page | works |
| The floor, and every circuit's water, on the views; the new sensor | works |
| The Burner tab, the alarms' summary, the AI assistants' tools | works |
| The pages in Polish and English, on a computer and a phone-sized screen | no error |
| 0.2.3-rc.1's texts with numbers | read right |
| The older tests on the changed houses | works |
| The burner's starts at +8 °C | 50 against 82 starts in 24 h: passes |

## What is left

- **Nothing in the plugin's control.** No fault was found in what it does with the boiler or the
  valve, and the small things found during these days are fixed.
- **One small thing found on the last version, for the coding session (F39):** the page's alarm
  list calls "no flow" "unknown" on an installation where that alarm is switched off. The dashboard
  and the AI assistants' tool already leave it out.
- **Decided, nothing to do now** (plan I31):
  - the floor's 5 °C margin stays. It is looked at again with data in 0.3 (O5);
  - the Burner tab's histogram keeps its count of short burns (O6);
  - two cases no test covers yet go to 0.3: the learned wait checked against the house's data, and
    VT cycles longer than 30 minutes.
- **Waiting for you before the release candidate goes out.** These are not the test bench's:
  - leaving the host's stop out of criterion 5;
  - a trial of switching control off;
  - gas meter readings for a week.
