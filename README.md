[Polska wersja](README.pl.md)

[![Status][status-shield]](#status)
[![Release][release-shield]][releases]
[![Commit activity on dev][commits-shield]][commits]
[![License][license-shield]][license]
[![HACS][hacs-shield]](#installation)
[![Buy me a coffee][bmc-shield]][bmc]

# Smart Boiler for Versatile Thermostat

<p align="center">
  <img src="docs/images/logo.png" alt="Smart Boiler for Versatile Thermostat logo" width="280" />
</p>

<p align="center"><b>
Runs a central heating boiler from what Versatile Thermostat's rooms need, and always hands it
back safely.
</b></p>

> **Control is off until you switch it on.**
> Smart Boiler's control is tested against a simulated boiler on test Home Assistant instances
> and has run the author's boiler since 2026-12-08. Monitoring only
> reads; control stays off until you switch it on in the plugin's settings.
> Switch it on where you can watch the heating at first. Please report what you see:
> [issues][issues].
> Where it stands: [Status](#status) · what comes next: [Roadmap](#roadmap).

**Smart Boiler for Versatile Thermostat** is a plugin for [Versatile Thermostat][vt] (VT) — not part
of VT and not made by its authors — that runs a central heating boiler — gas, oil, electric or
another fuel, any boiler Home Assistant can talk to, not a heat pump — from what the rooms actually
need: fewer and longer burns, more condensing where the boiler condenses, less fuel per degree-day —
with the same room comfort, and without disturbing the zone algorithms' own room models. VT's
central boiler still decides when the boiler heats; the plugin adds control of the boiler's water
temperature, and always knows how to hand the boiler back to its own control.

It is **not** a room controller (rooms stay with VT and its algorithms), it does not drive the
rooms' valves or heat pumps, and it sends no data outside your Home Assistant itself; only an AI
assistant you set up there can read the boiler's data, and it sends what it reads to the AI
provider you chose.

# What it does

- **Monitor, and control when you choose.** It watches the boiler — burns and their length,
  condensing, hot-water draws, gas per degree-day, signal problems — and after 7 days of data
  diagnoses it: fine, or worth a look and why. It tells why the burner stopped and why a burn ran
  long, names a sensor that cannot be what it was picked for (a return above the flow, an outdoor
  sensor indoors), and suggests the lowest flow temperature for mild weather. Until you switch
  control on, the boiler runs as before; you may switch it on from the first day.
- **Weather-compensated water temperature** on a curve you enter, bounded by the lowest and
  highest water temperature and each circuit's maximum.
- **Every circuit as you have it:** straight from the boiler, behind a buffer or a low-loss header
  with its own flow and return, behind the boiler's own mixer, separate, behind a fixed valve — or
  **behind a mixing valve the plugin runs**, such as underfloor heating beside radiators: its own
  water, fixed or on a curve of its own; the plugin drives the valve — through a controller that
  takes a target, or by the valve's position — closes it when the mixed water is too hot or its
  sensor is lost, and gives the boiler's water the warmest calling circuit needs.
- **Hot water:** a combi boiler or a tank, its temperature and setpoint where the boiler gives
  them, and "Heat hot water now" as a request your own automation answers.
- **Heating on and off as VT decides:** VT's central boiler, with its own thresholds and
  activation delay, switches an on/off helper, and the plugin follows it. The rooms are VT's
  thermostats marked "Used by central boiler"; frost protection is VT's too.
- **Writes through what you have:** the OpenTherm Gateway (Home Assistant's `opentherm_gw` or its
  firmware over MQTT), ESPHome OpenTherm, EMS-ESP, a relay for an on/off boiler, or another
  writable entity you pick — each connection described by its own device file.
- **Safety first:** protection against short cycling, read-back of every write, never fighting
  another controller, nothing written to the boiler's permanent memory, and a safe hand-back to
  the boiler's own control on every exit — retried until confirmed; only a settings save, where the
  setpoint lapses by itself and control stays on, hands nothing back. An entity picked for two
  roles, or one Home Assistant does not have, blocks control with its reason; a hot-water signal
  stuck on is named.
- **A Smart Boiler page in the sidebar, and cards.** The boiler at a glance — its status, the
  installation drawn from your settings with the circuits taking water, the heating curve with
  where it is now, the last 24 h to replay — plus the burner, gas use, analyses, a journal of what
  the plugin decided and why, and the alarms. Nothing else to install; an administrator can change the
  curve there, after confirming. Control is switched in the plugin's settings, by an
  administrator, and by automations. Where VT's own VTherm Dashboard is installed, the plugin
  shows there too — its alarms, the boiler now, a Boiler tab, a widget on each thermostat and its
  settings — with nothing to set up.
- **Ask an AI assistant about the boiler.** Eight read-only tools in Home Assistant's **Assist**
  set — the status, the alarms, the journal, the burner and the diagnosis, the curve, the rooms,
  hot water, the settings — offered while one of the plugin's entities is exposed to voice assistants. None
  changes anything; what a tool answers goes to the AI provider you chose.
- Every option has a cautious default and a text that says what it does and what it risks.

# How it looks

Screenshots from a test Home Assistant with the plugin, Versatile Thermostat and the VTherm
Dashboard, its boiler simulated: a hot-water tank, radiators straight from the boiler, and a floor
behind a mixing valve the plugin runs.

**The Smart Boiler page.** The status and whether control is on, the tiles, and the installation
drawn from your settings: the boiler, the tank and each circuit, the water heated where a room the
plugin sees takes heat, and moving while the burner burns for heating or hot water, or where a pump signal says so.

![The Smart Boiler page: the status, the tiles and the installation drawn from the settings](docs/images/overview-en.png)

**The last 24 h.** The boiler's water, each circuit's own water — the floor's mixed water with
its setpoint and the times its valve closed for safety —, hot water, and the boiler's work, on
one time axis; play it back and the page shows that moment.

![The last 24 h: the boiler's water, each circuit's water, hot water and the boiler's work](docs/images/chart-en.png)

**The heating curve**, drawn as an ordinary chart (the outdoor temperature rises to the right and the water upwards, so the
curve falls to the right), with where it stands now, the last 7 days, and the floor's own curve; an administrator changes it here, before and after drawn.

![The heating curve with where it stands now and the floor's own curve](docs/images/curve-en.png)

**The Burner tab.** Starts per hour, the typical burn, short burns, burner hours and condensing,
for the last 24 h, a day or several; the burns on a timeline, and how long they lasted.

![The Burner tab: the burner's tiles, its burns on a timeline and how long they lasted](docs/images/burner-en.png)

**In the VTherm Dashboard**, where it is installed: the boiler's alarms and warnings with each check
point, and the boiler now — its drawing, the water, the rooms calling and each circuit.

![The VTherm Dashboard: the boiler's alarms and warnings with its check points](docs/images/dashboard-alarms-en.png)

![The VTherm Dashboard: the boiler now, with its drawing and each circuit](docs/images/dashboard-boiler-now-en.png)

# Use cases

- **Is my boiler short-cycling?** Map the boiler's signals and leave control off: the monitor
  counts starts per hour, burn lengths, the condensing share and gas per degree-day, and its
  diagnosis says plainly what each figure means. Nothing is written to the boiler.
- **An OpenTherm boiler with VT in every room.** The plugin sets the water temperature from the
  outdoor temperature and switches heating on and off as VT's central boiler decides, through the
  OpenTherm Gateway, ESPHome OpenTherm or EMS-ESP. With a wall thermostat on the gateway, the boiler goes
  back to it on every hand-back.
- **An on/off boiler.** A relay on the boiler's room-thermostat terminals is switched as VT's
  central boiler decides; the plugin checks the relay or repeats its command, and hands back to
  the relay's rest state.
- **Underfloor heating on a loop without a mixer.** The circuit's highest water temperature caps
  every setpoint, and an alarm tells you when the measured flow stays above it.
- **Radiators straight from the boiler and a floor behind a mixing valve.** The radiators follow
  the boiler's curve, the floor its own water; the plugin drives the floor's valve and asks the
  boiler only for what the warmest calling circuit needs. The floor's own safety limiter stays
  required.

# Requirements

| Requirement | Version |
|---|---|
| Home Assistant | 2026.11.0 or later — the newest VT (12.1.1) needs it; 0.2.4 still runs on 2026.10.4 |
| Versatile Thermostat | 10.6.5 or later (it shows itself as 10.6.4 in Home Assistant); with an older VT the plugin does not control the boiler. The plugin is tested on the newest VT, now 12.1.1, which needs Home Assistant 2026.11.0 and `vtherm_api` 0.14.1 |
| `vtherm_api` | 0.9.0 or later, installed with VT and the plugin |
| SmartPI, Auto-TPI | optional; any VT zone algorithm works; the tests run on SmartPI 1.1.3 |
| VTherm Dashboard | optional; 0.3.0 or later, before 1.0 (checked with 0.4.0) |

Any boiler whose signals Home Assistant shows as entities can be monitored. To control it, the
plugin writes through the OpenTherm Gateway (Home Assistant's `opentherm_gw` or its firmware over
MQTT), ESPHome OpenTherm, EMS-ESP, a relay for an on/off boiler, or another writable entity you
pick. Nothing is written that the boiler would store in its permanent memory. Every connection
is tested against a simulated boiler. What each connection writes and what it does after a hand-back:
[user guide, section 5][guide-connect].

# Installation

Install the newest release, 0.2.6. In short:

1. Add `Shadow-230/vtherm-smart-boiler` from its link: in the Marketplace (Home Assistant 2026.11
   and later) or as a custom repository in HACS (2026.10 and earlier; it offers 0.2.4 only). This
   button opens it in your Home Assistant:

   [![Open this repository in your Home Assistant's Marketplace][marketplace-badge]][marketplace-link]
2. Install it: Home Assistant offers `v0.2.6`.
3. Restart Home Assistant.

Step by step, and by hand: [user guide, section 2][guide-install]. Then the
[quick start][guide-start] takes you through the setup.

# Documentation

Everything a user needs is in the **user guide** — 🇬🇧 [User guide][guide] ·
🇵🇱 [Przewodnik użytkownika][guide-pl]:

| What you want to know | Where in the guide |
|---|---|
| What you need, how to install, the first setup | [1–3][guide] |
| How it works: the boiler diagnosis, heating on and off, the water temperature, frost (VT's), circuits, the zone algorithms | [4][guide-how] |
| How the boiler is connected, and what a hand-back does on each connection | [5][guide-connect] |
| Safety: the hand-back, other controllers, a lost link, fresh data | [6][guide-safety] |
| What each alarm and repair issue means | [7][guide-alarms] |
| The entities | [9][guide-entities] |
| How often data updates, and what stays local | [10, 11][guide-updates] |
| The options and what each one risks | [12][guide-options] |
| Automation examples | [13][guide-automations] |
| Troubleshooting | [14][guide-troubleshooting] |
| Known limitations | [15][guide-limitations] |
| Removal | [16][guide-removal] |

The specification, the technical documentation, the plans and the test reports are listed in
the [documentation map][docs-map].

`main` holds the released code and these documents; the code under development lives on the
[`dev`][dev] branch.

# Status

| Stage | State |
|---|---|
| 0.1 Monitor (read-only) | built, published together with 0.2 |
| 0.2 Control base | built; corrected after three full reviews (0.2.1, 0.2.2, 0.2.3) |
| Tests on a test Home Assistant | done for the release; nothing open in the plugin |
| First pre-release: 0.2.3-beta.1, a beta | published as a GitHub pre-release |
| 0.2.3-beta.2: corrections after the owner's first configuration | a GitHub pre-release |
| 0.2.3-beta.3: the curve, hot water, units, a lighter start, values on published evidence | a GitHub pre-release |
| 0.2.3-beta.4: plainer settings, a boiler diagnosis, why the boiler did it, VT's off after 2 min | a GitHub pre-release |
| 0.2.3-beta.5: device files for every connection, time ranges on the Smart Boiler page, the page in the sidebar a setting | a GitHub pre-release |
| 0.2.3-beta.6: the plugin in the VTherm Dashboard, the boiler's data for AI assistants, wrong input caught, plainer monitor texts, SmartPI 1.0's inputs | a GitHub pre-release |
| 0.2.3-beta.7: hot water now as a request your automation answers, repairs that last and one per room, heating held through VT's activation delay, the comfort correction withdrawn | a GitHub pre-release |
| 0.2.3-beta.8: a circuit behind a mixing valve run by the plugin and shown on every view, every circuit's flow and return, the boiler's water from the warmest calling circuit, VT's "off" held only while the burner burns, the Overview's chart readable on a phone | a GitHub pre-release |
| 0.2.3-rc.1: the first release candidate — the alarms' summary naming the check point, "too few full burns" on the Burner tab, each circuit by its own name | a GitHub pre-release |
| 0.2.3: the first release — the drawing at full size, early warnings judged where the boiler burns nearly all day and saying what they lack, "gives no heat" steady through a start | a GitHub release, replaced by 0.2.4 |
| 0.2.4: 0.2.3's code under the AGPL-3.0; the last release for Home Assistant 2026.10 | a GitHub release |
| 0.2.5: Home Assistant 2026.11.0 or later, tested on VT 12.1.1 and SmartPI 1.1.3, a settings save without a hand-back where the write lapses by itself, the modulation cap's release removed, the drawing and the heating curve corrected, "experimental" removed from control's name | a GitHub release |
| 0.2.6: "Boiler now" draws the water moving while the burner burns where no pump signal is picked | a GitHub release |
| On a real boiler | the author's installation since 2026-12-08, through an OTGW over MQTT; the testers' next |

# Roadmap

| Release | Content |
|---|---|
| 0.2 Control base | the monitor plus control of the water temperature, heating on and off as VT's central boiler decides, the safe hand-back, a circuit behind a mixing valve, the Smart Boiler page and its place in VT's dashboard |
| 0.2.5 The fixes (released) | the documents brought in line, the "Boiler now" drawing and the heating curve's axes corrected, "experimental" removed, a settings save without a hand-back where the write lapses by itself, example automations for "heat hot water now" per boiler interface |
| 0.2.6 The drawing (released) | "Boiler now" draws the water moving while the burner burns where no pump signal is picked |
| 0.3 The boiler's own data | every signal the boiler gives shown and judged; reads and shows only |
| 0.4 Where the starts come from | every start and burner minute of a day with its cause, and what anti-cycling would have saved, counted; observes only |
| Later, in an order set when planned | any circuit layout (a second circuit through the boiler, more mixing valves and pumps), the water temperature, the thermostat-like mode, the boiler known better, suggestions and learning on the water side, then anticipation for slow emitters from recorded forecasts; the Marketplace's default list, more devices |

Targets are aims, not commitments; each release collects data for the next. Details:
[`docs/en/development/plan.md`][plan].

# Contributing

Contributions are welcome — open pull requests against `dev`. Read
[`CONTRIBUTING.md`][contributing] first: this integration controls a home's heating, so every
change is small, tested and reviewed. Which automatic checks run, and when, is in its section
[Checks](CONTRIBUTING.md#checks).

# ☕ Support

If Smart Boiler for Versatile Thermostat is useful to you, you can support its development here:

<a href="https://buymeacoffee.com/shadow23"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="50"></a>

# Authors

[@Shadow-230](https://github.com/Shadow-230)

# License

[GNU Affero General Public License v3.0][license] (AGPL-3.0-only), from the version after 0.2.3:
anyone may use, change and share it for free, and whoever builds it into their own software or
offers it over a network shares their source under the same license. Versions up to and
including 0.2.3 were released under the Apache License 2.0, and stay under it.

[vt]: https://github.com/jmcollin78/versatile_thermostat
[dev]: https://github.com/Shadow-230/vtherm-smart-boiler/tree/dev
[plan]: docs/en/development/plan.md
[contributing]: CONTRIBUTING.md
[license]: LICENSE
[releases]: https://github.com/Shadow-230/vtherm-smart-boiler/releases
[marketplace-link]: https://my.home-assistant.io/redirect/marketplace_repository/?owner=Shadow-230&repository=vtherm-smart-boiler&category=integration
[issues]: https://github.com/Shadow-230/vtherm-smart-boiler/issues
[commits]: https://github.com/Shadow-230/vtherm-smart-boiler/commits/dev
[bmc]: https://buymeacoffee.com/shadow23
[guide]: docs/en/user-guide/user-guide.md
[guide-install]: docs/en/user-guide/user-guide.md#2-installation
[guide-start]: docs/en/user-guide/user-guide.md#3-quick-start
[guide-how]: docs/en/user-guide/user-guide.md#4-how-it-works
[guide-connect]: docs/en/user-guide/user-guide.md#5-connecting-the-boiler
[guide-safety]: docs/en/user-guide/user-guide.md#6-safety-and-hand-back
[guide-alarms]: docs/en/user-guide/user-guide.md#7-alarms-and-repair-issues
[guide-entities]: docs/en/user-guide/user-guide.md#9-entities
[guide-updates]: docs/en/user-guide/user-guide.md#10-how-often-data-updates
[guide-options]: docs/en/user-guide/user-guide.md#12-options-and-risks
[guide-automations]: docs/en/user-guide/user-guide.md#13-automation-examples
[guide-troubleshooting]: docs/en/user-guide/user-guide.md#14-troubleshooting
[guide-limitations]: docs/en/user-guide/user-guide.md#15-known-limitations
[guide-removal]: docs/en/user-guide/user-guide.md#16-removal
[guide-pl]: docs/pl/user-guide/user-guide.md
[docs-map]: docs/en/README.md
[status-shield]: https://img.shields.io/badge/status-first%20release-green.svg?style=for-the-badge
[release-shield]: https://img.shields.io/github/v/release/Shadow-230/vtherm-smart-boiler?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/m/Shadow-230/vtherm-smart-boiler/dev.svg?style=for-the-badge
[license-shield]: https://img.shields.io/badge/license-AGPL--3.0-blue.svg?style=for-the-badge
[hacs-shield]: https://img.shields.io/badge/HACS-custom%20repository-orange.svg?style=for-the-badge
[marketplace-badge]: https://my.home-assistant.io/badges/marketplace_repository.svg
[bmc-shield]: https://img.shields.io/badge/buy%20me%20a%20coffee-shadow23-ffdd00.svg?style=for-the-badge&logo=buymeacoffee&logoColor=black
