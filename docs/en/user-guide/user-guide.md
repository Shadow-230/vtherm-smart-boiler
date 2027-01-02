[Polska wersja](../../pl/user-guide/user-guide.md)

# Smart Boiler for Versatile Thermostat — user guide

Status: current.

> **Control is off until you switch it on.** The plugin's control is tested against a simulated boiler and runs
> the author's boiler. Control stays off until you
> switch it on. Switch it on where you can watch the heating at first, and report what you see.

Smart Boiler for Versatile Thermostat is a plugin (not part of VT and not made by its authors) for
Versatile Thermostat (VT), a Home Assistant integration that runs the rooms of a house. VT decides
how much heat each room needs. This plugin watches a central heating boiler (gas, oil, electric or
another fuel; not a heat pump) and, once you switch control on, decides when the boiler heats and
how warm its water is. It does not control rooms or their valves, with one exception you switch on
yourself: it can keep the last valves open until the boiler's pump stops, and then close them
([4.3](#keep-the-last-valves-open-until-the-pump-stops)). It can also run the mixing valve of
a heating circuit, such as underfloor heating ([4.10](#410-circuits-and-zones)).

This guide is the full manual for using the plugin. The specification, with every rule and
decision, is [`docs/en/specification/scope.md`](../specification/scope.md): it is the reference
for developers. Where the two differ, the texts in the integration's own forms are the reference.
How the plugin is built is described in the [technical documentation](../technical/technical.md).

## Contents

1. [Prerequisites](#1-prerequisites)
2. [Installation](#2-installation)
3. [Quick start](#3-quick-start)
4. [How it works](#4-how-it-works)
5. [Connecting the boiler](#5-connecting-the-boiler)
6. [Safety and hand-back](#6-safety-and-hand-back)
7. [Alarms and repair issues](#7-alarms-and-repair-issues)
8. [State diagram of control](#8-state-diagram-of-control)
9. [Entities](#9-entities)
10. [How often data updates](#10-how-often-data-updates)
11. [What stays local](#11-what-stays-local)
12. [Options and risks](#12-options-and-risks)
13. [Automation examples](#13-automation-examples)
14. [Troubleshooting](#14-troubleshooting)
15. [Known limitations](#15-known-limitations)
16. [Removal](#16-removal)

<a id="prerequisites"></a>

## 1. Prerequisites

- **Home Assistant 2026.11.0 or later** — the newest Versatile Thermostat (13.0.2) needs it, and
  the plugin is tested on it.
- **Versatile Thermostat 10.6.5 or later**, with its thermostats (the plugin calls them zones
  or rooms) set up for the rooms this boiler heats, and **Used by central boiler** ticked in
  each of them: the plugin's rooms are the thermostats VT's central boiler counts. With an older
  VT the plugin does not control the
  boiler and asks you to update VT. VT 10.6.5 shows itself as 10.6.4 in Home Assistant, which
  the plugin accepts. VT 10.6.5 itself needs `vtherm_api` 0.9.0.
- The `vtherm_api` library, 0.9.0 or later. Home Assistant installs it with VT and the plugin.
- **Versatile Thermostat 14 or later** for three options: **Start only with enough valves open**,
  **Least pause after heating** and **Keep the last valves open until the pump stops**
  ([4.3](#start-only-with-enough-valves-open)). With an older VT they are not offered. They were
  built while VT 14 was still a pre-release (14.0.0-beta1), and are not tested in a real home. The
  rest of the plugin needs no more than the version above.
- **A boiler that Home Assistant can read**, through any integration that shows its signals as
  entities: for example the OpenTherm Gateway (OTGW), EMS-ESP or an ESPHome OpenTherm controller.
  A boiler with only on/off room-thermostat terminals can be monitored and switched by a relay.
- **The signals mapped.** You pick the entity that provides each signal; none is required for
  monitoring. Flame and flow temperature enable the burner's metrics and the boiler link, and
  control of the water temperature needs both. Every other signal (return temperature, water
  pressure, modulation, outdoor temperature, a gas meter and others) enables more of the monitor.
- **For control:** a way to write to the boiler and to hand it back (see
  [Connecting the boiler](#5-connecting-the-boiler)), and VT's central boiler set up to switch a
  helper the plugin follows (see [When heating goes on and off](#43-when-heating-goes-on-and-off)).

SmartPI and VT's Auto-TPI (VT's self-learning time-proportional algorithm) are optional; the
plugin works with any VT zone algorithm. VT's own VTherm Dashboard is optional too: where it is
installed, the plugin shows there as well ([4.12](#412-the-smart-boiler-page-and-cards)).

**What VT's thermostats show.** Nothing from the plugin; only in the VTherm Dashboard, each
thermostat's overview gets the plugin's widget **This room and the boiler**, which only shows
([4.12](#412-the-smart-boiler-page-and-cards)). To keep a zone algorithm from learning
while the boiler gives no heat, the plugin has one sensor, **Gives no heat** (see
[Beside VT's zone algorithms](#411-beside-vts-zone-algorithms)).

<a id="installation"></a>

## 2. Installation

Install the newest release. It needs Home Assistant 2026.11.0 or later (see
[Prerequisites](#1-prerequisites)). What each release changes, and what to do after the update, is
in its notes on the [releases page](https://github.com/Shadow-230/vtherm-smart-boiler/releases).
Home Assistant offers a release as it is; betas and release candidates of a next version, if
any, only once you switch pre-releases on for this repository. Pick a release, not the branch
`main`: the branch reports version 0.0.0 (HACS installs its own files; the Marketplace refuses
that pick).

**Home Assistant 2026.11 and later (the Marketplace)**

1. Settings → **Marketplace**, then find the plugin in one of two ways:
   - **Search**: look for `Smart Boiler`. No GitHub account is needed.
   - **From its link**: select **Add from link** (upper right), enter
     `Shadow-230/vtherm-smart-boiler` and select **Add**. A repository added from its link needs
     the GitHub connection; Home Assistant asks for it the first time.
2. Open **Smart Boiler for Versatile Thermostat** and install it: it offers the newest release.
3. Restart Home Assistant.

On a Home Assistant older than 2026.11, update Home Assistant first: the current release does not
install there.

Home Assistant then offers each new release as an update. With the repository's pre-release
switch on (Settings → Devices & services → **Marketplace** or **HACS** → this repository's device;
the entity is disabled at first), it offers the betas and release candidates of the next version
too — for testing.

**Updating:** what to do after an update, if anything, is in each release's notes.

**Restart after installing**, even where Home Assistant does not ask for it: VT finds the plugin
only when its thermostats start.

**Manual installation:** download `vtherm_smart_boiler.zip` from the newest release on
the [releases page](https://github.com/Shadow-230/vtherm-smart-boiler/releases) and unpack it into
a new folder `custom_components/vtherm_smart_boiler/` in your Home Assistant configuration, then
restart Home Assistant. Updates are then up to you.

Only one entry of the integration can exist: it runs one boiler.

<a id="quick-start"></a>

## 3. Quick start

1. **Prepare VT.** Set up VT's thermostats for the rooms, and tick **Used by central boiler** in
   each thermostat whose room this boiler heats: those are the plugin's rooms, and VT's central
   boiler counts only them. There is no list of rooms to keep in the plugin. For control, create
   an on/off helper (Settings → Devices & services → Helpers → Toggle) and set up VT's central
   boiler in VT's central configuration: its thresholds and activation delay, and its two
   commands on the helper (`input_boolean.your_helper/input_boolean.turn_on` and
   `…/input_boolean.turn_off`). Set at least one threshold above 0 (which one suits your valves:
   [4.3](#43-when-heating-goes-on-and-off)): both are 0 by default, and a threshold at 0 is off, so
   VT would never switch the helper. Never point VT's commands at the boiler itself: two controllers must never drive the
   same boiler. Monitoring works without this; control waits for it.
2. **Create the entry.** Settings → Devices & services → Add integration → **Smart Boiler for
   Versatile Thermostat**. The first screens ask how the boiler is connected and what kind it is
   (heat source, type and, for a boiler that burns fuel, its technology), then the control mode
   — full control, on/off or monitoring only — and then a name, the level of detail and whether
   the Smart Boiler page is in the sidebar (on by default). Nothing else is chosen for you and nothing
   is switched on.
3. **Go through the menu.** Each item is one screen; confirming it brings you back to the menu.
   Items that do not apply are not shown.
   - **Connection and boiler type** — how Home Assistant reaches the boiler, the heat source, the
     boiler type and its technology ([12.2](#122-connection-and-boiler-type)).
   - **Boiler interface** — only where your connection needs it: the MQTT topics, the gateway,
     how it is wired, the restart indicator.
   - **Heating**, **Hot water**, **Faults and safety**, **Gas and power**, **Wired thermostat** —
     the boiler's signals and facts, one set of functions per screen. Pick the entity for each
     signal you have and leave the rest empty. Control of the water temperature needs at least the
     flame and the flow, and also the heating setpoint the boiler received; control by a relay needs
     none of these signals.
   - **Circuit: <name>** — one item per heating circuit (up to four at the advanced level): its
     type, its rooms, which of them are underfloor or convectors, its highest water temperature.
     **Add circuit**, below them at the advanced level, adds another.
   - **Control items** — with full control or on/off: the control device, the control mode, the
     boiler water temperature, the link with VT, and what happens when the boiler does not
     listen ([4.2](#42-control-is-opt-in)). **Rooms and limits** comes after the control mode, but only
     once the limit of open valves holds heating. The heating curve
     itself is set on the Boiler page ([4.4](#44-the-water-temperature)).

   **Create** appears once the boiler interface and the boiler's screens are confirmed. The
   circuits and the control items can wait for the integration's options: a repair, "Smart
   Boiler's setup is not finished", reminds you. **Configuration incomplete** opens the next
   screen to confirm, or one with a problem. Closing the window discards the setup. What each
   field does and risks, in full: [Options and risks](#12-options-and-risks).
4. **Reload VT once.** VT hands its thermostats to the plugin only when it starts them. If VT
   already runs, restart Home Assistant, or reload Versatile Thermostat's entries in Settings →
   Devices & services, once after **Create**. The dialog after **Create** says so, and a repair
   issue "Reload Versatile Thermostat once" reminds you; it goes by itself once VT has handed a
   thermostat over. Until then the plugin knows no room.
5. **Read the boiler diagnosis.** Once it has 7 days of data and 20 complete heating burns, the
   sensor **Diagnosis** says how the boiler runs: fine, worth a look, or not enough data yet
   ([4.1](#41-monitoring-and-the-boiler-diagnosis)). It says nothing about control: you may switch
   control on whenever you like.
6. **Switch control on** in the integration's options: **Control mode**, tick **Control on**,
   then **Save and finish** — on the first day or later. Only an administrator opens the options.
   If something is missing, a window says what, nothing changes, and the monitor keeps running.
   Untick it to switch control off: the boiler is handed back at once. Until you switch it on, the
   plugin writes nothing to the boiler. An automation switches control with the action
   `vtherm_smart_boiler.set_control` (`enabled`: on or off), with the same checks; called by a
   person — from a dashboard, a script you start, the developer tools — it is refused. An
   automation started by hand ("Run") carries no person either, so anyone who may run such an
   automation switches control with it: give one only to people who may switch control. The
   entity **Control** of the integration's device shows whether control is on; it
   switches nothing. On an installation made before this version it keeps its old id
   (`binary_sensor.<device>_control_experimental`) under the new name. A new installation gets
   `binary_sensor.<device>_control`.

**Changing settings later.** The integration's options open the same menu, with **General** (the
level of detail and the Smart Boiler page in the sidebar) first and **Save and finish** last. Nothing is
saved until you choose it: it checks everything, saves, and reloads the integration once — while
control holds the boiler, it is handed back and taken again. The exception: where control heats
through a setpoint that lapses by itself within a minute (an OpenTherm Gateway, EMS-ESP, or an
entity declared as expiring after one minute) and the saved settings keep control on, on the same
write path and connection, nothing is handed back and the new run takes control up within the
lapse ([5.2](#52-what-hand-back-means)). Changing only the level, or the
Smart Boiler page in the sidebar, reloads nothing. Each screen opens with what the plugin sees now. The
menu names the screens you changed; closing the window discards them. A problem found at the save
opens its screen with the reason. A change that would stop control asks first. If the settings
changed while the window was open — a save on the Smart Boiler page, a repair, another settings window,
or an entity's new ID the plugin followed — the save stops and saves nothing, so it never undoes
that change: close the window and open the settings again. Only **Control on** unticked there
still switches control off, as switching off is never refused; ticked, it switches nothing. A
save on the Smart Boiler page that meets such a change says so and saves nothing: save it again.

<a id="how-it-works"></a>

## 4. How it works

The details of every rule are in the specification:
[`docs/en/specification/scope.md`, §7](../specification/scope.md#7-features-by-stage) and
[§10](../specification/scope.md#10-assess-alongside-control).

### 4.1 Monitoring and the boiler diagnosis

After you add the integration, it only watches the boiler. It writes nothing, and the boiler
runs as it did before — under Versatile Thermostat's central boiler, a wall thermostat or its own
regulation — until you switch control on, which you may do from the first day. It records, for
example:

- burns and how long they last, and how often the boiler starts;
- how much of the time the boiler condenses (if you map the signals it needs);
- hot-water draws, and, with **Gas use estimates** on, gas per degree-day (measured with a gas
  meter you map, else estimated);
- problems with the signals it reads.

The diagnosis needs **7 days of data** (at least 90 % of them with known data) and **20 complete
heating burns**, and then covers the latest 28 days with data. They count
calendar days from the day you created the entry. These, like the monitor's other judgements,
have their values in the plugin, with no field. The other judgements are the short burn, the
condensing return (from the fuel: 55 °C for natural gas, 51 °C for LPG, 47 °C for oil; 55 °C
where the fuel is not said), frequent starts and unstable ignition. Only the flue-gas limits are
yours, as they depend on the boiler. Each value's source is in the specification's table of fixed
values.

Two facts about your boiler, both optional, at the advanced level in **Faults and safety**, make two of those
judgements follow it. Its **anti-cycling time** — how long it waits after a heating burn before it
may start again, set in its installer menu: with it, frequent starts alarm above 60 ÷ (that time +
2 min) starts an hour, never above 12. With it too, a stop needs a rest longer than that time
([Since the boiler last stopped](#9-entities)). Its **ignition tries before a lockout**, from its
manual, asked where you map one of its ignition counters: with it, the counters alarm at that many rises
in a day. Where a boiler shortens its anti-cycling time as the water gets hotter, enter the
shortest.

**Where the past comes from.** The boiler's signals are read back from Home Assistant's recorder:
the last 8 days, and older days as far back as the recorder reaches, up to a year. A number is kept
only once it moves past a small band (0.1 °C, 0.02 bar, 1 point), so a gateway's tiny jitter does
not fill the memory. A day already summarised is not read again, but for the last four weeks after
a change of settings.

The plugin also keeps its own copy of these 8 days. After a restart or a settings save that
reloads it, it reads the copy, then only what the recorder got since — seconds or minutes, not 8
days. The copy is written every hour and when Home Assistant stops.

If anything about the copy is in doubt — the first start, other entities, another unit, a new
plugin version, more than 8 days down — the plugin reads the 8 days from the recorder as before.
It does so only once Home Assistant has started, the last day first, then the rest in small steps.
Until then the figures that need the older days show unknown.

Whether the boiler was called for heat — which tells a heating burn from a hot water draw —
comes from the helper VT's central boiler switches: on means VT called for heat. Its recorder
history counts too, so this works for the days before you installed the plugin.

The rooms' details — temperatures, targets, which rooms call, valve openings — are the plugin's own:
it notes them every time it reads the rooms and keeps the last 8 days in its own storage. It does
not read them back from VT's thermostats in the recorder, so analyses that need room details
start from the installation. Without a helper (monitoring only), whether the boiler was called
also comes from the rooms the plugin noted. A circuit run by other automation asking for heat,
through the entity you picked for it, counts as a call too, whatever the helper shows.

Then the sensor **Diagnosis** says how the boiler runs, from its own figures:

| Diagnosis | Meaning |
|---|---|
| Fine | enough was measured, and no problem was found |
| Worth a look | a problem was found: frequent starts, much fuel lost to starts, little condensing, or mild days that make the boiler run in short rounds or show it too large |
| Not enough data yet | too little was measured, or too few of the checks could be made |

It is a diagnostic screen: it says nothing about switching control on, and control never reads
it. It covers every day with data, with or without control, so it shows the boiler as it runs
now, and it says how many of those days were under control. Only heating burns count; hot-water
burns are left out. Without a hot-water or heating signal, which burns heated hot water is a
guess, and the screen says so. The Smart Boiler page's **Status and alarms** tab says each reason in
plain words, with its figures.

A diagnosis on fewer than **21 days with heating** is shown as **provisional**: in a government
trial of heat-loss meters, a week of data scattered about ±33 %, three weeks about 15 % (TEST,
2022).

A month in winter and one in spring give a boiler different starts and condensing. So the
diagnosis splits the outdoor temperature into 5 °C bands and weighs each by the hours a whole
heating season has in it, as field studies do (Landry et al. 2016). It uses the average European
season (Ecodesign, 4,910 hours from −10 to +15 °C) until the plugin has kept a full year of days,
then this house's own year. Colder or warmer days count as the season's coldest or warmest
band. Bands with no heating yet are left out, and the diagnosis says how much of the season it has
**not seen yet**. It stays provisional until it has seen 60 % of it — the plugin's choice, as no
publication sets one.

**Which method, and over which days.** The weighting needs each day's heating hours by outdoor
band. Days read back from Home Assistant's history, from before the plugin kept them, do not have
them. While such a day is in the diagnosis's window, the starts, the fuel lost to starts and the
condensing are the plain figures of the window, not weighted. The diagnosis says which method
applies, so you see why a figure moves on the day the last such day leaves the window.

Beside the starts, the diagnosis shows the last 24 hours too. **Provisional** says why: fewer than
21 days with heating, days without their hours by band, or less than 60 % of the season seen.

Each figure names the days it covers. The starts, the short burns, the fuel lost to starts and the
condensing cover the diagnosis's window. The mean return covers the days that kept it. The starts
by trigger cover the days that kept that split. The breaks cover the last 8 days. The diagnosis's
header shows the day monitoring began and, where older days were read back from the history, how
many.

What each check and the building values mean (the sources are here; the screen shows none):

- **Starts.** "Few" means up to 1.5 starts an hour with heating, "frequent" more than 3; in
  between it is information. The US test standard for boilers counts about 1.3–1.4 starts an hour
  over a season and 2 at most (ASHRAE 103); in UK homes the median is about 4 (Bennett et al.
  2019).
- **Fuel lost to starts.** Each start loses fuel to purging and lighting the burner: about 3.2
  seconds of the boiler's full input, from a field trial's model (EST/GASTEC 2009). The diagnosis
  adds it up over the starts and the fuel burnt, and names a problem from **1 %** — about what a
  better control saves. This is how short burns are judged: many short burns that lose little
  fuel are fine.
  - At full power 1 % is a mean burn of about 5 minutes.
  - Where the plugin knows the modulation and the boiler's lowest and highest output, it counts
    how hard the burner fired: at a third of full power, a 15-minute burn costs as much as a
    5-minute one. Without them it counts as if at full power, which gives the lower figure.
  - Beside the fuel lost to starts, the shares of burns under 10 minutes and under 3 minutes; the
    3-minute ones lose most (1.5 % each and more).
- **Load below the boiler's lowest output.** When the house needs less than the boiler's lowest
  output, the boiler must switch on and off: it heats in rounds.
  - **What it measures.**
    - That happens above the outdoor temperature where the house's heat loss equals the boiler's
      lowest output; the screen names that temperature, the share of heating time above it and how
      long a burn lasts on average.
    - The diagnosis judges this over every day the plugin kept, the whole season so far, not only
      the last four weeks: one month can differ from the season twice over; and it weighs the time
      by band, like the rest.
    - The screen says how many days the share covers, and how many the mean burn covers.
    - The heating time is kept by whole degree.
    - Where that temperature, or the heating threshold, falls inside a degree, only the part of the
      degree on each side counts there. A burn that runs past midnight counts in the next day for
      its part in it (for days summarised after the update).
  - **When it is a problem.**
    - From 30 % of heating time this load is **information**: fine while the rounds are long.
    - This load becomes a **problem** only in two cases:
      - where the boiler's lowest output is half the house's design load or more (a boiler too big
        for mild days: Bennett and Elwell 2020);
      - or where the boiler also starts often or loses 1 % to its starts (HEM-VAL-05).
  - **The reasons.**
    - The screen says **mild days** only where the last days' breaks (below) show it: most of them
      the boiler going out under a call above that temperature, the rooms at their setpoint.
    - Otherwise the screen names what leads:
      - **the rooms' control** — rests and short gaps in the call, so not mild days;
      - **water warmer than the rooms take** — the boiler going out under a call at or below that
        temperature, where it could match the house, the rooms at their setpoint;
      - or **water too cold** — the boiler going out under a call while a room was short, in any
        weather. At this water temperature the radiators cannot take the boiler's smallest flame,
        so it cannot run without breaks; see **Minimum flow temperature for mild weather**.
    - Either water reason is a problem too where the boiler starts often or loses 1 % to its starts.
    - Where no cause leads, the screen says so.
  - **Lower shares, and more figures.**
    - Between 10 % and 30 % this load is information too, and below 10 % it is fine.
    - Beside the reasons, the diagnosis shows, each where it is known:
      - the boiler's lowest and highest output;
      - what the house needs on the coldest day it is designed for (the heat loss at the design
        outdoor temperature);
      - the lowest output as a share of it — well matched below half, too large from half.
- **Breaks by outdoor temperature.** Each time the flame went out in the last 8 days is classed
  by what ended the burn. It is counted in the 5 °C band of the outdoor temperature then, beside
  the hours the flame was on in that band — the form field studies use (Landry et al. 2016):
  - **rest**: nothing asked for heat for longer than one room-control period — the boiler resting,
    as "Since the boiler last stopped" counts it;
  - **out under a call**: heat was still asked for, so the boiler's own control ended the burn.
    This is cycling, which comes when the house needs less than the boiler's smallest flame (DESNZ
    2023), or when the water reaches its limit before the rooms are warm (Bennett, Elwell,
    Oreszczyn 2019). Two columns, by the rooms as the flame went out:
    - **rooms short** — a heating room 0.5 °C or more below its setpoint, or at VT's full demand:
      the water too cold, as a radiator gives less the cooler its water (EN 442);
    - **rooms at setpoint** — every room known and none short: the water warmer than the rooms
      need.

    Where no room is short but one is not known (its mode, temperature or setpoint), or no room is
    kept, the break is counted as not told;
  - **short call gap**: the call ended with the flame and came back within one control period —
    the rooms' control working in cycles (BRE 2017);
  - **hot water**: the burn before heated hot water; a rest after it still counts as a rest;
  - after a **restart** of Home Assistant;
  - across a **restart of the boiler's interface**: the flame went out from 5 minutes before to
    1 minute after the interface restarted, as its restart indicator shows
    ([5.3](#53-the-gateway-topology)); rises of the indicator within 10 minutes are one restart;
  - **not told**: the call or the flame not known.

  The band holding the temperature above which the house needs less than the boiler's smallest
  flame is marked: the balance point of the US boiler test (ASHRAE 103). The diagnosis card shows
  the bands as a short table; the diagnostics download holds them too.
- **Condensing** counts the heating burn time with the return below the fuel's line, which the
  screen names. Below half the time it is little (BEIS 2022). It is good from 90 % for natural
  gas, 85 % for LPG and 75 % for oil — a little under what outdoor-reset control reached in a
  study (Butcher 2004); in between it is information. Beside it, the mean return during heating
  burns: the lower it is, the more the boiler gains (SAP 10.2 rates a boiler by it).
- **The building's heat loss**, measured from the boiler's use and the weather, counts only after
  about **3 weeks of heating** (21 heating days). Before that it is shown, never used.
  - **A first value after 3 heating days.** From the third heating day the sensor shows an early
    value, with its source `early`. It gives how far off the value may be (for example ±60 %), its
    likely range and how many of the 21 days it has. With 1 or 2 days it stays `unknown`. It
    stays `unknown` too where the days say too little, a range of ±100 % or wider, as in a mild
    or very even week. It says what it waits for: more days, colder or milder days, or a
    more certain measurement, which more days bring, colder and milder ones.
  - **It is shown only.** The early value decides nothing: the diagnosis, the degree-days, the
    estimate from the boiler's power and the outdoor cut-off's hint wait for a value that counts.
    Control never reads it. Early on, the value rests partly on what is usual for houses and the
    range is wide; it narrows as days come.
  - **A value that counts** has a range of at most ±50 %. It is shown with its likely range, from
    how closely the days follow the line. Days that follow each other are alike (a cold spell,
    the building's mass), so they count for less, and the range is wider. It is never narrower
    than ±15 %, the best published methods reach.
  - **The heating threshold.** Its sensor keeps showing 15 °C, from the default, until it is
    measured: the degree-days use it, so it must be true. From the third day its attributes say
    where the days point, for example "about 16 °C, ±4 °C"; while that range is 8 K wide or more,
    it rests mostly on what is usual for houses. Once at least a week of days lies on each side
    of the threshold, it is found from the days themselves.
  - **For an automation.** An automation that reads the heat-loss sensor must look at its
    attribute `source`: `early` means a first, rough value, not a measurement that counts. An
    example is in [13](#automation-examples).

  Nothing about the building is entered: the heat loss and the heating threshold are measured. The
  check of the mild days needs both. Until they count, the diagnosis says what is missing and how
  far the measuring has got, for example "13 of 21 heating days". After a reset it also says from
  which day on the days count. Where something else is missing first, it names that instead: the
  boiler's lowest output, a day of outdoor temperatures in heating weather, or what the measuring
  itself needs, the burner's modulation and the boiler's highest output.
- **Resetting a building value, and undoing it.** The reset buttons forget the measured heat loss
  or the heating threshold. Days from before no longer count. A first value comes back after 3
  heating days, and one that counts after 3 weeks of heating at the earliest, often later. Until
  then the diagnosis cannot check the mild days, and the threshold stays at 15 °C, also for the
  degree-days. Nothing changes in control or in the settings.
  - **Undo.** A reset can be undone for up to a year, as long as the plugin keeps a heating day
    from before it. The buttons **Undo the reset of the measured heat loss** and **Undo the reset
    of the measured heating threshold** make those days be used again, with the days since, and
    the sensor's attributes say how many they are. The forgotten value itself is not kept: it is
    worked out again from the days, within seconds. Do not undo a reset after the house has
    changed (insulation, windows, an extension): old and new days would be mixed.
  - **A second reset** before a value counted moves the moment and keeps the first one's record,
    so a double press loses nothing.
  - **Who may press.** Only an administrator, or an automation, may press these four buttons;
    any other user is refused.
  - **The journal** has each reset and each undo, with the value it had (the heat loss to three
    decimals) and whether a person or an automation pressed.
  - **The day counts.** `reset_days_before` and `reset_days_since` count heating days only, not
    all days.
- **Gas per degree-day over a week** is shown only from 14 degree-days in the week (on average,
  days 2 °C below the heating threshold). In a milder week the heating threshold's own
  uncertainty, about 2 °C, could change the degree-days as much as they are, so the figure would
  say little about the house. Once the energy signature has a line, each week gets a band: where
  its value likely lies, from how much the house's own days scatter around that line.
- **Hot water against the weather.** Hot water is used about the same all year. If the gas the
  plugin counts as hot water clearly follows the outdoor temperature over at least 4 weeks, a
  repair issue says that hot water and heating may be told apart wrongly. Following means falling
  or rising by 3 % or more of its mean for each degree. Check the hot-water and heating signals.
  The heat loss and the gas per degree-day would carry the same error. It is information only.
- **Use against yesterday** compares two days; a day's use moves a lot on its own (the building
  still warm or cold from yesterday, sun, people). When the part no cause explains stays within
  15 % of the day before, it is marked as normal variation.

### 4.2 Control is opt-in

Control is **off by default**. You switch it on in the integration's options (**Control mode**,
**Control on**, then **Save and finish**); the entity **Control** shows whether it
is on. You can switch it on from the first day, once every required setting is filled in, for
example:

- the control mode "full control" or "on/off" (monitoring only keeps control off, and
  **Control** says so);
- a way to write to the boiler and a way to hand it back (see
  [Connecting the boiler](#5-connecting-the-boiler)), fitting the boiler's connection;
- one or more heating circuits fed straight from the boiler. With several, you say which water
  each gets ([4.10](#410-circuits-and-zones)). Beside them there may be circuits behind a fixed
  thermostatic mixing valve, behind a mixing valve the plugin runs itself
  ([4.10](#a-circuit-behind-a-mixing-valve)), or controlled by other automation. There may also be
  one circuit the boiler mixes itself, a second heating circuit of the boiler. That is set only
  over ESPHome, or over EMS-ESP where no control unit of the boiler runs it
  ([4.10](#a-circuit-the-boiler-mixes));
- VT's central boiler set up with its two commands on an on/off helper, and that helper picked in
  **Link with Versatile Thermostat** (see [When heating goes on and off](#43-when-heating-goes-on-and-off)).

When something is missing, **Control** says what. The monitor keeps running, and the
boiler stays with its own control or its thermostat.

### 4.3 When heating goes on and off

**Setting up VT.**

- Versatile Thermostat's central boiler decides whether the boiler heats.
- Set it up in VT's central configuration, as VT's documentation describes: its thresholds (how many
  devices call, or how much power) and its activation delay. There, put its two commands on an
  on/off helper (`input_boolean`) you create — never on the boiler itself.
- At least one threshold must be above 0: both are 0 by default, and a threshold at 0 is off, so VT
  never switches the helper and nothing heats.
- **Which threshold to set depends on the rooms' valves.** It decides how often the boiler's pump
  pushes against shut valves:
  - **Every room on a relay:** let VT call by the number of devices. Set the device threshold and
    leave the power threshold at 0. VT takes a room's power as its mean over the cycle. So by power
    it goes on calling while the relay is off and the valve is shut.
  - **Rooms with valves in percent, with or without some on relays:** let VT call by power, and
    leave the device threshold at 0. By number a valve calls as soon as it is open at all, also at
    5 % or less, which this plugin counts as shut. Set the power threshold above the power of the
    small rooms, and below the power of any room that must be able to heat alone. The numbers, and
    what a room under the threshold gives up, are [below](#start-only-with-enough-valves-open), step 7.
- Then pick that helper in the plugin's **Link with Versatile Thermostat**.
- In the same item you may pick VT's two thresholds: the plugin suggests VT's own entities, and you
  keep them or pick others.
- The Smart Boiler page then shows the two thresholds in its **VT thresholds** tile, where an
  administrator can change them.
- The plugin never reads the two thresholds to decide anything: it reads them for its advice and
  analyses only (below).
- It reads the power threshold as the VT you run reads it. With VT 13 or later, a decimal value in
  kW keeps its fraction: 1.5 kW is 1500 W, and 0.8 kW is 800 W. With VT 12 or older, VT cuts the
  fraction off: 1.5 kW is 1 kW, and 0.8 kW is 0, which switches VT's power criterion off.
  Where the plugin cannot tell VT's version, it reads the threshold as VT 13 does, keeping the
  fraction.

**How the plugin follows.**

- The plugin follows the helper: on, the boiler heats; off, it does not.
- The plugin adds the water temperature and its safety rules.
- VT's activation delay is the heat call's on-delay: a room calling for a moment does not start the
  boiler.
- The plugin adds no pause of its own, unless you switch on **Least pause after heating**
  ([below](#the-least-pause-after-heating)).

**The hold.**

- While the burner burns — or the plugin cannot tell —, the plugin follows VT's "off" once it has
  lasted the hold (below). Between its cycles VT turns the helper off for a moment, as one room's
  valve closes just before another's opens — a few seconds at VT's 5-minute cycle, often up to a
  minute or two at 15 minutes. Following that stopped the burner for nothing.
- The cost: heating for up to the hold after the rooms stop calling, while the rooms' thermal valve
  actuators take 2–4 minutes to close anyway (provisional).
- While the hold runs, the control state shows the reason `vt_off_held`: "VT's central boiler
  stopped asking for heat: heating goes on for the hold of its "off"". **Heat call** stays on.
  The Overview's status says the same, beside the drawing's **burning · no room calls**
  ([4.12](#412-the-smart-boiler-page-and-cards)). How long the hold is stays in `vt_off_hold_s`
  beside it. Where no hold runs (the hold in force is 0 s), `vt_off_held` never appears.
- If the rooms call again within the hold, VT first waits its activation delay before it turns the
  helper on.
- The plugin keeps heating through that wait too, so the burner does not stop and start again (see
  [VT's activation delay](#46-vts-activation-delay)).
- Where the plugin knows the flame, the hold never lights the burner: with the flame off, or hot
  water running, VT's "off" applies at once, and the flame going out or hot water starting ends a
  hold.
- Without a flame signal, or with it unavailable or stale, the hold works by time alone. On a relay
  boiler a hold may then light the burner again.

**When the plugin acts.**

- The plugin checks every 10 seconds, and at once when the helper changes. "On" heats at once.
  "Off" stops heating once it has lasted the hold, or, if VT starts its activation delay
  meanwhile, once that delay is over — at once with the flame off or hot water running. A boiler
  fault, a lost link, control switched off and VT's decision not known are never held. Neither is
  VT's central mode "Stopped": with every room off by it, VT's "off" stops heating at once.
- **How long the hold is.** The plugin works it out from your installation, at the start and once a
  day. It looks at each VT "off" of the last 7 days at which the burner burned for heating, and at
  when the rooms called again: VT's helper back on, less VT's activation delay. All these values
  are provisional.
  - Until there are 20 such "offs", or while VT's activation delay is not known, the hold is 2
    minutes.
  - Where at least 1 in 3 of them saw the rooms call again within 3 minutes, it is long enough for
    8 in 10 of those quick returns, rounded up to 10 seconds, from 30 seconds to 3 minutes.
  - Where fewer did, the hold seldom pays: there is none where VT has an activation delay (VT
    cannot come back sooner), and it is 30 seconds where VT has none.
  - It moves at most 30 seconds a day, so one odd day cannot swing it.
  - **Control state** shows it in `vt_off_hold_s` (seconds), and where it comes from in
    `vt_off_hold_source`: `default`, `learned`, `minimum` or `none`.
  - The journal notes each change; the diagnostics download holds the "offs" counted, the returns
    and their share.
- Control is blocked without the helper, while VT's central boiler is not set up (ticked, with
  both commands), and while its commands switch anything but the helper; a repair issue then names
  what they switch. If VT switches your boiler's relay today, pick that relay in the plugin (the
  relay path) and point VT's commands at the helper.
- VT counts only the rooms marked "used by the central boiler" in VT: mark every room that should
  call the boiler.
- If the helper is neither on nor off, nothing can ask for heat (see
  [After a restart](#47-after-a-restart)).
- The plugin counts the rooms that call, for display. Where VT gives no device state, a room calls
  with its valve open at all, or, without a valve, with its duty cycle above 0 — VT's own rule.
- A zone counts only once VT has handed its thermostat to the plugin and started it. The plugin
  reads the room only from VT's thermostat, never from what VT's climate entity shows. A room
  whose thermostat was already running when the plugin was installed is handed over only when VT
  reloads; until then it is "unknown", as is a room VT has not started yet — never "no demand".
- VT's central mode (Auto, Stopped, Heat only, Cool only, Frost protection) acts through the
  zones. With every zone stopped, nothing calls for heat, so the boiler stays off. "Stopped" in
  VT does not hand the boiler back, and it means nobody heats: frost protection is VT's (see
  [Frost protection](#45-frost-protection)).
- Summer and winter come from VT: if VT's zones are off, the boiler does not heat. On top of it,
  the plugin's outdoor cut-off holds central heating off above an outdoor temperature, 20 °C by
  default ([The outdoor cut-off](#the-outdoor-cut-off)).
- **VT's cycle for rooms that call the boiler: at least 10 minutes for gas, 20 for oil.** VT
  switches a room's heating on and off in cycles (5 minutes by default). The plugin follows the
  rooms at once, so each gap between their pulses stops the burner.
  - Room-thermostat makers give a gas boiler 6 cycles an hour at most, with at least 1 minute on
    and off. They give an oil boiler 3 cycles an hour at most, with at least 4 minutes (Honeywell
    DT90; BRE takes 6 an hour for gas).
  - Boilers also wait before they start again by themselves: by default 7 minutes (Wolf), 10
    (Bosch, Buderus) or 20 (Vaillant).
  - So set VT's cycle to at least 10 minutes for a gas boiler and 20 for an oil boiler, and VT's
    **minimal activation** time to at least 60 seconds for gas, 240 seconds for oil.
  - In the simulation a 10–15 minute cycle cut a gas boiler's starts by a third to a half in mild
    weather, with the rooms as warm.
  - While control is set up, the plugin raises a repair issue for each room VT switches in shorter
    cycles ("Short cycles in Versatile Thermostat"). Which cycles are short depends on the heat
    source you chose: under 10 minutes for gas and any other source, under 20 for oil.
  - Each room has its own issue, so ignoring one room's does not hide another's. It changes
    nothing in VT itself.
- A circuit controlled by other automation asks for heat while its **Circuit asks for heat**
  entity is on, or one of its zones calls: heating goes on for it, whatever VT's central boiler
  says — its mixer needs the water. One exception: with **Yes, hold heating and alarm** under
  **Start only with enough valves open**, it passes only with **Has its own way for the water** ticked
  ([A circuit with its own way for the water](#a-circuit-with-its-own-way-for-the-water)). If that
  entity is unavailable or unknown, the circuit asks nothing (its zones still can), and the
  control state shows the reason `circuit_request_unknown`. If it reads on for over 24 hours
  without a break, a repair issue names the circuit and the entity ([7.3](#73-zones)): an
  automation may never turn it off. The plugin still heats for it.
- **What the plugin shows** (with control set up):
  - **Heat call** — on while the plugin calls the boiler for heat (VT's frost protection included,
    as VT calls for it).
    - Off while it controls the boiler and does not call it, with the reason:
      - nothing calls;
      - rooms call but VT's central boiler does not (where Zone Boiler Demand decides and
        asks for no heat, the page says "Rooms call, Zone Boiler Demand does not ask for heat yet");
      - VT's central boiler waits its activation delay;
      - the boiler reports a fault;
      - VT calls but the outdoor cut-off holds heating off
        ([The outdoor cut-off](#the-outdoor-cut-off));
      - the least pause after heating is not over (`least_pause`)
        ([The least pause after heating](#the-least-pause-after-heating));
      - too few valves open (`valves_too_closed`), a valve cannot be read and heating is locked
        (`valves_not_known`), or a valve is still opening (`valves_opening`)
        ([Start only with enough valves open](#start-only-with-enough-valves-open));
      - a room too small to heat alone waits for other rooms (`small_rooms_wait`)
        ([Rooms too small to heat alone](#rooms-too-small-to-heat-alone));
      - only valves held open for the pump would call (`only_held_valves`)
        ([Keep the last valves open until the pump stops](#keep-the-last-valves-open-until-the-pump-stops)).
    - Unknown while it does not control the boiler (control off, blocked, handed back) or cannot
      tell yet.
    - It stays on while heating is held through VT's activation delay.
    - Its attributes show the rooms calling and when VT's activation delay ends.
  - **Calling for heat** — the rooms calling now, which they are, and the circuits they are on. A
    room whose valve VT regulates counts while the valve is open, also where its head says idle,
    but not while the share VT gives it is 0 (VT 14's rule, which the plugin follows with VT 13
    too). A room whose valve the plugin only keeps open for the boiler's pump does not count.
  - The event `vtherm_smart_boiler_boiler_call`, fired when the call changes and when VT's
    central boiler begins to wait its activation delay, for your automations (`entry_id`,
    `boiler_called`, `call_reason`, `activation_at`).

#### Rooms that cannot start the boiler alone

VT calls the boiler when the number of heating devices reaches its **device threshold**, or their
power reaches its **power threshold** (a threshold of 0 is off). A room with one valve and a
device threshold of 2 can never start the boiler alone: it heats only while other rooms call too.
Such a room may wait in the cold at full demand while the boiler stays off.

With both thresholds picked (**Link with Versatile Thermostat**), the **VT thresholds** tile on
the Smart Boiler page's Overview lists such rooms, with:

- **never alone** — it cannot reach a threshold;
- **alone only from X % heating** or **alone only above X % heating** — it can, at that share of
  its demand, from it or only above it. VT staggers a room's several switches over its cycle, so
  they are never all on at once below a share;
- how long it waited at full demand, with the boiler not called, over 24 h and over 7 days. VT's
  activation delay at the start of each wait is left out, since VT always waits that long before
  it starts the boiler. The tile names the delay when it is above 0.

The rooms that waited in the last 7 days or 24 h are listed, the longest wait first. The others —
no wait, or none known yet — are folded into one line: **Show all** lists them too. The tile shows
a threshold of 0 as **off (0)**, as VT reads it, and the note on a device threshold of 1 only when
it is 1.

A room that does not appear even under **Show all** calls the boiler alone. The tile judges by one
threshold if the other is not picked or cannot be read, and says so. It is information only: the
plugin changes nothing. What to change is in VT: lower the threshold (or set it to 1 device), or
leave such rooms to heat with the others. The plugin reads each room's power, power unit and
devices from VT's own settings for it; where VT's duty cap is set in its YAML, it is not seen.

**A room you marked.** With **Yes, hold heating and alarm** chosen, the tile says **only with others
(your mark)** for a room marked as
[too small to heat alone](#rooms-too-small-to-heat-alone). Such a room gets no repair issue of the kind
below. Where the page tells why starts are frequent, **Starts the boiler alone** says the same for it.

**A repair for each room.** Once such a room has waited 3 hours at full demand over the last 7
days, VT's activation delay left out, it gets its own repair issue, **… can never start the boiler
alone** ([7.3](#73-zones)). The issue names the room, how long it waited, VT's two thresholds and
the room's power and devices in VT. It needs both thresholds picked: with one, "never" cannot be
told. It goes once the room can start the boiler alone, once you untick or remove the room in VT,
or once you no longer pick one of the thresholds. It stays through a reload and a restart of Home
Assistant.

If you choose **Ignore** on the issue, it stays ignored for that room only: another room that comes
to wait gets its own issue. Renaming the room keeps its issue. The 3 hours are the plugin's choice,
provisional: a lower threshold in VT means more starts, so the notice waits for more than one cold
morning.

**With Zone Boiler Demand.** Where the plugin Zone Boiler Demand for Versatile Thermostat is
installed and enabled, it decides which room calls the boiler, not VT's thresholds. Smart Boiler
then checks none of this: no list and no repair issue, and those there were go within 5 minutes.
When starts are frequent, its advice names Zone Boiler Demand's settings too.

While Zone Boiler Demand decides, the **VT thresholds** tile becomes **Zone Boiler Demand**:

- its answer (**Heat** or **No heat**) and why, in its own words;
- the power the zones that call by power ask for together, against the power from which they start
  the boiler (or below which their call ends);
- the zones that count now;
- VT's power threshold, with its field for an administrator, because it still starts those zones;
- VT's device threshold in one line: a reserve, for when Zone Boiler Demand gives no answer.

While it does not decide, or its answer cannot be read, the tile shows VT's two thresholds as
before, with a note. It does not decide while it waits for VT, VT cannot ask it, another plugin
decides in VT, or it has no answer. A past moment picked on the chart shows no answer of it.
The tile only shows: the plugin never controls by it, and
writes nothing to Zone Boiler Demand.

#### Frequent starts, and what started them

When starts come too often, the plugin says what started each one, over the last 3 hours (the
alarm: the last hour):

- **VT called** — VT's call came at most 5 minutes before the flame. This time is longer where
  the boiler's own waiting time is known: that time and 2 minutes. VT's activation delay is added
  where the rooms' call stands in for the helper;
- **lit again** — VT kept calling and the boiler stopped and lit again by itself (while control
  heats, a pause of VT's shorter than 2 minutes, the hold's default, counts as calling);
- **after the limit of open valves let go** (`hold`) — the start came right after a hold of
  **Start only with enough valves open** ended ([Start only with enough valves open](#start-only-with-enough-valves-open)).
  The wait of a [room too small to heat alone](#rooms-too-small-to-heat-alone) does not count here: the
  other room's call started the boiler;
- **after the least pause** (`pause`) — the start came right after **Least pause after heating**
  had kept heat waiting, and the limit of open valves had not ended the burn before it
  ([The least pause after heating](#the-least-pause-after-heating));
- **after hot water** — hot water ran just before;
- **after the boiler's interface restarted** — the start after the stop a restart of the gateway
  or another interface made, as its restart indicator shows ([5.3](#53-the-gateway-topology)),
  unless VT's call came after that stop;
- **not told** — none of these could be seen.

A trigger with more than half of the starts names the likely cause, with what to look at:

| Cause | What to look at |
|---|---|
| VT's set-up: short calls from one or two rooms (a call under 10 minutes) | raise VT's device or power threshold, set its activation delay, or lengthen the rooms' cycle; see the **VT thresholds** tile |
| VT's frequent calls (more rooms, or longer; with Zone Boiler Demand, any) | VT's activation delay and the rooms' cycle; with Zone Boiler Demand also a higher power threshold in VT or a larger hysteresis in its settings |
| The boiler's smallest flame is above the house's need | nothing to change in VT: the boiler can only switch on and off in this weather |
| The water warmer than the rooms take | the heating curve may be set too high |
| The boiler's own restarts, the load not known | either of the two above; the house's heat loss, once known, tells which |
| Right after hot water | nothing to change for heating |
| The limit of open valves stops heating and lets go again | lengthen **Wait before the stop**, or lower **Start from a sum of**, in **Control mode**; with relays wait one cycle or more, and see how VT should call ([step 7](#start-only-with-enough-valves-open)). With everything shut it stops after 3 minutes at the latest, even with a longer wait |
| The boiler starts again as soon as the least pause is over | VT calls almost without a break: lengthen **How long the pause lasts**, and look at the thresholds and activation delay of VT's central boiler, or at Zone Boiler Demand's settings if you use it |
| The boiler's interface restarts | nothing to change in VT or the boiler: look at the interface's power supply and connection |

The journal's entry for the warning or the alarm shows it under **Why** ([4.12](#412-the-smart-boiler-page-and-cards)),
with each start and how it was told. The sensor **Diagnosis**'s starts rows say the same.

#### Start only with enough valves open

A boiler that heats while the rooms' valves are nearly shut pushes its water through a few small
openings. It runs hot, stops at once and starts again. Here you choose what the plugin does about
it:

| Choice | What it does | What it costs |
|---|---|---|
| **No, alarm only** (the default) | an alarm tells you when the pump pushes against shut valves. Nothing is held back: the boiler heats whenever VT calls | nothing, but nothing stops the burner either: finding the cause is up to you |
| **Yes, hold heating and alarm** | the same alarm, and the boiler heats only while the valves of all rooms together are open enough. This guide calls that **the limit of open valves**, or the limit | rooms may wait longer for heat. A room that calls alone and opens too little, or whose valve cannot be read, gets no heat. Near freezing a room may lift the limits ([Near freezing](#near-freezing-when-the-limits-do-not-hold)) |

**How to choose.** Start with the alarm only. If it comes again and again, first put the cause right:
a valve, a bypass, or the way VT calls: by the number of devices or by power
([When heating goes on and off](#43-when-heating-goes-on-and-off)).
Choose the hold where the boiler still burns against shut valves, no bypass can be fitted, and you
can live with a room that waits. With a VT older than 14 there is no choice, and the alarm works
alone.

**The alarm** is **Low flow: valves closed, pump running** ([7.1](#71-boiler-and-water)). It comes
while every room's valve and relay is shut and the pump runs:

- after about **3 minutes** with the burner burning;
- after about **5 minutes** counted from the flame going out. A flame that is not known counts as
  out;
- after about 8 minutes in all, where the flame keeps going on and off.

Control looks every 10 seconds, so each of these can come up to 10 seconds later.

By itself it stops nothing and opens nothing. Only the choice **Yes, hold heating and alarm** also
stops the burner. Neither stops the pump: the boiler runs it on by itself. For that there is a bypass, or
[Keep the last valves open until the pump stops](#keep-the-last-valves-open-until-the-pump-stops).

**What keeps the alarm from coming.** The form names the first four where they apply:

- neither **Pump running** nor **Heating active** is set under **Heating**. One is enough. **Pump
  running** is the better one: **Heating active** may go off while the pump still runs on;
- a room that never tells how far its valves are open, also one outside the boiler on purpose: as long as it
  is in the list, the alarm cannot judge;
- the boiler heats hot water too, and **Hot water (DHW) active** is not set under **Hot water**;
- **Bypass or low-loss header** is ticked: the water always has a way;
- a circuit with its own way for the water asks for heat, and that way is not shut. The alarm
  waits until it stops asking.

**The limit, in full:**

- **What it is for.** Fewer starts against shut valves, and less heat lost in a boiler that runs
  hot with nowhere for its water to go. It protects the boiler and the pump, not the comfort of
  one room.
- **What it does.** It adds up the openings of all the rooms' valves, in percent points: two
  valves open 20 % each make 40. A relay on which a room's valve runs counts as 100 once it has
  been on for the opening time (below), and as 0 when it is off. Then:
  - **To start**, the sum must reach **Start from a sum of**. Until then heating is held, whatever
    VT calls for. After any stop the same sum is asked for again.
  - **While it heats**, the boiler goes on as long as the sum stays at or above **Stop below a
    sum of**. Its own relights do not ask for the start sum again.
  - **To stop**, the sum must stay below **Stop below a sum of** for the time set in **Wait
    before the stop**. Heating then goes off. A dip shorter than that changes nothing.
  - **With everything shut** it stops after about 3 minutes at the latest, also with a longer wait,
    so the hold never comes later than the alarm. This asks for every valve and relay to be read and shut
    all that time. Where one cannot be read, a room never tells its opening, or **Bypass or low-loss
    header** is ticked, the wait alone counts.
  - A valve that is almost shut counts as 0: one at or below VT's own closed position, or at or
    below 5 %. Otherwise six rooms at a "closed" of 10 % would make 60.
  - A valve that cannot be read counts as closed, at once ([The lock](#the-lock-a-valve-that-cannot-be-read)).
  - A device two rooms name counts once.
  - Hot water that the boiler heats itself is never held. A tank entered as a circuit is held,
    unless it has its own way for the water
    ([A circuit with its own way for the water](#a-circuit-with-its-own-way-for-the-water)).
- **What it is not.**
  - No flow is measured. The sum says how far the valves are open, not how much water passes.
  - It does not take over the boiler's own protection: its minimum flow, its pump's run-on and its
    limits stay the boiler's.
  - It is not a bypass. Where the boiler has an overflow or bypass valve, or the house has a low-loss
    header with pumps of their own, water always has a way and you probably do not need it. The
    form says so where **Bypass or low-loss header** is ticked under **Heating**.
  - With relays it cannot follow a valve closely: a relay is on or off, and a thermal actuator
    follows it minutes later. Between two rooms' pulses the boiler may still push against shut
    valves for up to about 3 minutes.
  - It does not open any valve. Valves stay VT's. The one thing the plugin ever writes to a room's
    valve is a closing it put off, by an option of its own
    ([Keep the last valves open until the pump stops](#keep-the-last-valves-open-until-the-pump-stops)).
- **What it needs.** Versatile Thermostat 14 or later. With an older VT the choice is not offered:
  the form does not show it. A hold chosen before an older VT was put back keeps acting, and the
  form still shows it, so that you can go back to **No, alarm only**. The form refuses the hold
  where no room tells how far its valves are open (a relay, or a valve VT regulates in percent), as
  the limit could never be met. At a first setup, VT may not have handed over its rooms yet. The
  form then asks you to save with **No, alarm only** and choose the hold later in the settings.
- **What needs no hold and no VT 14.** A room's call by VT 14's rule, under **Calling for
  heat** ([4.3](#43-when-heating-goes-on-and-off)), and the alarm above.
- **Which rooms count.** A room whose valve VT regulates in percent counts by the opening it
  reports. A room on a relay counts by the relay's state; an inverted relay is read as inverted. A
  circuit run by other automation that asks through its rooms counts by their valves. A room
  outside the boiler on purpose counts too: water does flow there. A room whose thermostat head
  never tells its opening counts for nothing
  ([Rooms that never tell their opening](#rooms-that-never-tell-their-opening)).
- **Floor heating and mixing valves.** Behind a mixing valve the plugin runs, the rooms count by
  their valves. While the valve is shut for safety, they count 0. While it is shut because none
  of them needs water, they count 0 until one of them calls. Floors often call alone: keep the
  start sum within what the floor rooms can open.

**The settings.** In the settings, **Control mode**, under **Start only with enough valves open**,
choose **Yes, hold heating and alarm**. Its fields then show:

| Setting | Default | Range | Risk |
|---|---|---|---|
| **Start from a sum of** | 50 % | 20 to 100 %, in steps of 5 | Too low: the boiler starts against shut valves, and the limit protects little. Too high: a lone room that opens its valve only a little never gets heat. |
| **Stop below a sum of** | 25 % | 5 % up to 10 below the start sum, in steps of 5 | Too high: the boiler stops while a room still needs heat, and starts again. Too low: it goes on against nearly shut valves. |
| **Opening time of a relay's actuator** (only where a room has a relay) | 3 min | 0 to 10 min, in steps of 1 | Too short: a relay counts as open before the valve is. Too long: the rooms wait longer for the boiler. |
| **Wait before the stop** | 10 min where a room has a relay, else 2 min | 1 to 15 min, in steps of 1 | Too short with relays: many more starts. Too long: the boiler goes on a while against nearly shut valves. With everything shut it is about 3 minutes at most. |

Two more settings belong to the limit: **Rooms too small to heat alone** and **Ignore the limits below
7 °C**. They are in a tab of their own, **Rooms and limits**, right after **Control mode**: it shows
once the hold is saved ([Rooms too small to heat alone](#rooms-too-small-to-heat-alone), [Near
freezing](#near-freezing-when-the-limits-do-not-hold)).

The form refuses a number outside its range, and a stop sum less than 10 below the start sum. It only
warns where the wait is too short for relays: under 10 minutes, or under the opening time and 7 minutes
more, up to 15. It warns too where an opening time counts under 2 minutes. It also names, and does not
refuse:

- rooms whose valves together cannot reach the start sum, and rooms whose largest opening could
  not be read, which count as fully open;
- rooms that never tell their opening;
- rooms whose VT cycle is not longer than the opening time: their relay counts only when on
  through the whole cycle;
- circuits that ask by an entity and are not ticked **Has its own way for the water**;
- which opening time counts.

The wait's first value is set when you choose the hold. It does not follow a relay room you
add later.

**The opening time of a relay.** A valve on a relay opens slowly: a thermal actuator takes 3 to 5
minutes. The time the plugin waits is the longer of two: the field **Opening time of a relay's
actuator**, and VT's own activation delay for the boiler, counted up to 5 minutes. With the field
at 3 minutes and VT's delay at 1, it is 3 minutes; with VT's delay at 4, it is 4. They run
together and are not added up. The form shows the field wherever a room has a relay, and says
which of the two counts. With the field at 0, VT's delay alone counts.

A relay that has been on for less than the time never starts the boiler
alone. With 3 minutes, a room that calls alone at a share under 30 % of a 10-minute cycle waits
until it has cooled enough to ask for more. In a 5-minute cycle it needs 60 %.

**How to choose the numbers.** In small steps:

1. Before you choose the hold, switch on availability for your valves, and read
   [The lock](#the-lock-a-valve-that-cannot-be-read). A valve that cannot be read can stop
   heating with no time limit. Only a room near freezing may lift it
   ([Near freezing](#near-freezing-when-the-limits-do-not-hold)). The way out is the button in the
   repair issue, or the choice **No, alarm only**.
2. List the rooms that must be able to call the boiler alone, and find out in VT how far their
   valve can open. The start sum must not be higher than the least of these, or such a room never
   gets heat.
3. With valves in percent, pick a **start sum of 30 to 50 %**. Do not go above 50 % until the
   rooms have learned: SmartPI opens a valve further while a room stays cold, but not while it
   knows that there is no heat. So while heating is held, the valves open only as the rooms cool.
   Where a room that must call alone opens less than 30 %, take the lower number. Under 20 %, the
   least start sum, give the room a larger opening in VT, or stay with **No, alarm only**.
4. Pick the **stop sum** at about half of the start sum, rounded to 5 and at least 10 below it.
5. Pick the **wait**: 2 minutes with valves in percent, 10 minutes with relays. Where a relay's
   opening time is longer than 3 minutes, add as much to the wait. A relay switched on again counts
   as shut for that time, and a wait too short for it stops the boiler while rooms still call.
6. With relays only, the start sum makes no difference: one open relay is 100, so any start sum
   from 20 to 100 % is met by one relay. A relay whose room you
   [marked as too small](#rooms-too-small-to-heat-alone) does not do that alone. What matters is the
   time. Set the **opening time** to what the slowest actuator of the house needs: thermal ones 3 to 5
   minutes. 0 or 1 is enough only where every relay drives a motor that opens in seconds. VT's
   activation delay need not be set for it, but a longer one counts. VT's cycles should be 10 minutes or longer.
7. Set **how VT calls the boiler**. It matters for the alarm alone too.
   - **Every room on a relay: by the number of devices.** By power VT goes on calling through a
     relay's off part, with every valve shut. The alarm then comes often, and the limit holds often.
     In our simulations the alarm came 6 to 20 times a day on average by a power threshold of 350 to
     1000 W, and less than once a day by number.
   - **Valves in percent in the house, alone or beside relays: by power.** By number the alarm came 1
     to 6 times a day on average, and 20 times in the worst run. By power it depends on the
     threshold. At a very low one, 350 W, it came about once a day or less in houses of five rooms or
     more, and 5 to 18 times in houses of three rooms. At 2000 W, about 15 % of all the rooms' power
     in those houses, it hardly came at all.
   - **How high the power threshold:** above the power of the small rooms, and below the power of any
     room that must be able to heat alone. While the rooms called together, they were as warm at 2000
     W. A small room wanted warmer than the rest was not. A bathroom set to 24 °C stayed about 0.6 °C
     short on average, instead of 0.2 °C. In mild weather it waited up to 8 hours for the others.
     Alone it gets no heat at all. With the limit on you can mark such a room instead, and
     keep the threshold below its power
     ([Rooms too small to heat alone](#rooms-too-small-to-heat-alone)).
   - **With Zone Boiler Demand deciding** (it needs VT 13.1 or later), VT's thresholds matter less: in
     the simulations the alarm hardly came then.
8. Save, and look at the result for a few days: the sensor **Heating held** ([below](#the-sensor-heating-held)),
   the journal, and whether a room waits for heat.

A worked example, with invented numbers: a flat has five rooms with valves in percent, and SmartPI in
each. The bathroom must be able to call alone, and its valve can open to 100 %. The other valves
can open to 60 % at most. So the start sum is 40 %: it is within the 30 to 50 % of step 3 and below
the most every room can open. The stop sum is 20 %, half of 40, and at least 10 below it. The wait is 2
minutes. Two rooms calling, each at 20 %, make 40, and the boiler starts. If the openings then
fall to 15 % together and stay there for 2 minutes, heating goes off. Had the bathroom's valve
been able to open only to 30 %, the start sum of 40 would leave it cold when it calls alone: the
form names such a room.

Frost calls are held too, but for a room that may lift the limits near freezing
([Near freezing](#near-freezing-when-the-limits-do-not-hold)). A room that is not let do so, and
can never reach the start sum, gets no heat from this boiler. So keep the start sum within what
such a room can open. A low sum protects less, and a high sum may leave a small room cold.

#### Rooms too small to heat alone

An open relay counts as 100, so it reaches any start sum by itself. One bathroom radiator on a relay
may then start the boiler alone, though it takes far less heat than the boiler gives. You can mark
such a room, on a relay or with a valve in percent. The boiler then does not heat for it alone: it waits
until other rooms are open too.

**Where it is set.** In the tab **Rooms and limits**, right after **Control mode**. The tab shows
once **Yes, hold heating and alarm** is saved, in **Control mode**: so it needs Versatile Thermostat
14. It has two lists, each with a tick for every room, by its name:

- **Rooms too small to heat alone** — empty at first. With no room ticked nothing changes. It offers
  the rooms that tell how far their valves are open, but for those outside the boiler on purpose. The
  form refuses a list that leaves no other such room: heating would never start.
- **Ignore the limits below 7 °C** — the second list, for
  [near freezing](#near-freezing-when-the-limits-do-not-hold). It does not offer a room set as outside
  the boiler on purpose either: such a room never lifts the limits.

While Versatile Thermostat starts or reloads, it has not handed over its rooms yet. The tab then says
so: open the settings again a moment later. In a first setup the hold is refused, so the tab is not in
the menu at all. The tab is the same at the simple and the advanced level.

With **No, alarm only**, the two lists are not followed when a room's entity ID changes. After you
go back to holding heating, look at both lists.

**What the mark does.** The marked rooms together count at most as much as all the other rooms
together. While no other room is open, they count 0.

- **To start**, the other rooms must be open to at least half of **Start from a sum of**. The marked
  rooms can add the rest, as far as they are open.
- **While the boiler heats**, a marked room gets heat with the rest. Once the other rooms fall below
  half of **Stop below a sum of**, a marked room cannot keep the boiler on by itself. Heating stops after
  the time in **Wait before the stop**. The stop after about 3 minutes does not come then: the marked room's
  open valve is a way for the water.

An example, with invented numbers: the start sum is 50, the stop sum 25 and the wait 10 minutes. The
bathroom is on a relay and marked, and the relay's opening time is over. The living room has a valve in
percent.

| Bathroom | Living room | The sum | The boiler |
|---|---|---|---|
| calls, its relay is open | shut | 0 | waits |
| its relay is open | open to 10 % | 10 + 10 = 20 | waits |
| its relay is open | open to 25 % | 25 + 25 = 50 | starts, and both rooms get heat |
| its relay is still open | closes to 12 % | 12 + 12 = 24 | stops after 10 minutes |

The bathroom's relay counts 100, but only as far as the living room is open: at 25 % that is 25, and
25 + 25 = 50. So the bathroom waits for the living room. Without the mark it would count 100 and start the boiler alone.

**Whom it helps, and what it costs.** It is for a small room that seldom calls alone, where the other
rooms usually call too. These figures come from our simulations of made-up houses, not from real ones:

- In houses with valves in percent and a bathroom or two on relays, the boiler no longer burned for a
  bathroom alone. Without the mark it did so for 6 to 11 minutes a day on average. The number of starts
  stayed nearly the same.
- The bathroom was 0.5 °C too cold on average, instead of 0.2 °C, and 1.3 °C in the worst house. In mild
  weather it waited up to 8 hours.
- In a house of three rooms with floor heating and two bathrooms that called for much of the day, both
  bathrooms were about 4 °C too cold once marked. **Do not mark a room that often calls alone.**
- **While the other rooms are off, as in summer, a marked bathroom gets no heat at all.** There is no
  time limit.

**Near freezing** no mark counts while a room lifts the limits. The switch for each room is in the
next part ([Near freezing](#near-freezing-when-the-limits-do-not-hold)).

**When the mark does not count.** The limit then works as if no room were marked:

- no other room that can tell its opening is left, because such rooms were removed, for instance. A room
  that VT has not started, or that is disabled in VT, is none to wait for either. Only in the first 10
  minutes after the plugin's start is it still waited for;
- another room asks for heat and its valve cannot be read or never tells its opening, or the way of a
  circuit cannot be read. Without this the whole house would be locked, though the marked room is open.

**What you see while it waits.**

- **Control state**, **Heat call**, **Gives no heat** and **Heating held** give the reason **A room too
  small to heat alone waits for other rooms** (`small_rooms_wait`), where the mark alone
  keeps heating off. Where too little is open without the mark too, or everything is shut, the reason is
  **Too few valves open**.
- On **Heating held**, `openings_sum` is 0 while only marked rooms are open, also beside an open relay.
  That is no fault. Where the reason is **Too few valves open**, or a valve cannot be
  read, it counts the marked rooms in full.
- On the Smart Boiler page the status line, the drawing and the card **Open valves** say it in words,
  with no figures.
- The journal tells it only after 30 minutes. Such a room calls and stops with each cycle of VT, and
  would fill the journal. Shorter waits are in the history of **Heating held**.
- No repair issue comes, however long the room waits: waiting is what the mark is for. The repair
  **Rooms have waited an hour for heat** never names a marked room.

**What to do then.** Nothing, if the room can wait: heat comes once other rooms open. If it waits too
often or too long, take it off the list. It may then start the boiler alone again.

**The mark, or VT's power threshold?** VT's threshold can do nearly the same
([step 7](#start-only-with-enough-valves-open)):

- **The threshold is enough** where VT calls by power and the threshold is above the small room's power.
  VT then does not call for that room alone. In the simulations the result was nearly the same. It needs
  neither VT 14 nor the hold. What it costs is in step 7. Near freezing, VT makes no call for that room
  alone, so there is no call that could lift the limits.
- **The mark is the way** where every room is on a relay, as VT then calls by number. It also lets you keep
  VT's threshold below the small room's power: VT then calls for that room, and near freezing the
  switch for it lets the call through. That is no frost protection, which stays with VT.

**What the mark leaves alone.** The low-flow alarm comes as before, and so does the lock, but for near
freezing. The plugin writes nothing else to the boiler or to a valve because of it.

#### Near freezing: when the limits do not hold

A room that is almost freezing may lift the limits: **neither the limit of open valves nor the mark
"too small to heat alone" holds heating back then**. It is a choice for each room, in **Rooms and
limits**, in the list **Ignore the limits below 7 °C** (the numbers are in Home Assistant's unit).

**What the switch does.** The limits do not hold while at least one ticked room meets all three:

- is near freezing: it reads below 7 °C, and stays so until it reads 9 °C or more. Exactly 7.0 °C is not
  below. The two degrees between keep the limits from coming and going with the thermometer's last
  digit;
- **asks for heat**: a room that is switched off in VT, has its window open or is at its setpoint gets
  no water whatever the boiler does, so lifting the limits would help no one;
- has **its own valve not surely shut**. A valve at 5 % or less, or at VT's closed position, counts as
  shut. A valve that is open, a valve that cannot be read, or a relay that is on and still opening
  counts as a way for the water. Behind a mixing valve that is closed for safety there is none. For a
  room with no way the limits stay, and a lock stays too. A relay that is on but still opening lifts the
  limits too: a start then waits until it has opened, and that alone does not keep a burn going.

One such room is enough. All rooms are ticked at first, so it works as soon as you save the hold. The
lists do not decide for a room you add later: it is ticked.

A cold room on a relay that is switched on each time for less than its valve needs to open gets no
water, so it does not keep a burn going. A relay that is only opening puts the stop off by one
opening time at most (3 minutes unless you set another). If no cold room's valve has opened by the
end of the wait, heating stops at the latest one opening time after it, also where several rooms'
relays take turns. It starts again as soon as one of them has opened.

**After a restart.** The plugin does not keep across a start that a room was near freezing. After a
restart or a saved setting, a room at 7 to 9 °C is not near freezing until it reads below 7 °C again.
Below 7 °C nothing is lost.

**What it does not do.** **Smart Boiler gives no protection from freezing; that stays with Versatile
Thermostat or Zone Boiler Demand.** The switch only lets a call through that is there already. It never
starts heating by itself. Where nobody calls, it does nothing. These stay as they are: the least pause
after heating, the outdoor cut-off, VT's mode "Stopped", the boiler's own fault, a mixing valve closed for
safety and the low-flow alarm. Where every valve is surely shut, the boiler still does not start.

**What it costs.** Near freezing the boiler may be asked to heat with a valve only a few percent open.
Then it gets too little water, runs hot and starts often. That is your choice when you leave a room
ticked. Note too:

- **The low-flow alarm is silent in between.** It comes only where all valves are at 5 % or less. Some
  valves let no water through up to about 22 %. So between about 5 and 22 % nothing warns you.
- **When the limits come back.** Once no ticked room is near freezing and asking any more, the limits
  count again at once. A burn that goes on is not cut at that moment: the sum below the stop sum holds it
  after the wait, as always.

**Which rooms to untick.**

- Rooms that are always cold, such as a garage or a cellar. They would lift the limits for the whole
  winter.
- Rooms kept at VT's frost preset. It is 7 °C by default, so such a room never reaches 9 °C and would lift
  the limits at each of its calls, all winter.

**A thermometer that fails.** Only a real reading counts. A restart, or a short time in VT's safety mode,
does not hide a cold room: a measurement VT made less than an hour ago still counts. If the thermometer is
gone, the plugin keeps what it knew for an hour. Then the room is no longer near freezing and the limits are
back. A thermometer that hangs and still shows an old value is believed as long as VT believes it, as
everywhere in the plugin.

**The lock.** Near freezing it ends for a room that may lift the limits, and so does its alarm, also where
VT does not call: the limit then holds nothing back, and that VT does not call is VT's. For a room that
does not lift the limits the repair still says **Heating is locked and a room is near freezing**
([The lock](#the-lock-a-valve-that-cannot-be-read)).

**What you see.**

- **Heating held**, attribute `limits_lifted_by`: the thermostats of the rooms that lift the limits now.
  The list is empty where none does ([The sensor Heating held](#the-sensor-heating-held)).
- The Smart Boiler page: the card **Open valves** says "The limits do not hold now: near freezing", with
  the rooms and the sum. No start or stop sum stands beside it.
- The diagnostics: `limits_lifted_by` and `near_freezing`, the rooms that are near freezing, whether or
  not they may lift the limits.
- The assistants' tools: the status tool tells `limits_lifted_by`, and the Rooms tool tells each room's
  switch ([4.15](#415-ai-assistants-mcp)).

An example, with invented numbers. A house has a bathroom, a living room and a garage. The start sum is
50 %. The garage is unticked, the others are ticked. At night the living room falls to 6.5 °C and asks
for heat. Its valve is open to 10 %, so it is not shut. VT calls. The sum of all openings is 10 %, far
below 50, yet the boiler heats. It goes on until the living room reads 9 °C. If the garage falls to 3 °C
and calls alone, the limits hold for it: it waits for the sum, and gets no heat at once.

#### The lock: a valve that cannot be read

A valve whose opening is not known counts as closed. The rule is the cautious one for the boiler.
But while a room that asks for heat has such a valve, and the sum falls short, heating is held
and stays held, **with no time limit**. The hold ends by itself once the opening
can be read and the sum is enough, or once other valves together reach the start sum, or once no
such room asks. Near freezing it ends too, for a room that may lift the limits
([Near freezing](#near-freezing-when-the-limits-do-not-hold)). This is a hold of its own, called a
lock, and it is shown with its own reason.

Where the sum would reach the start sum if every relay that is on counted in full, there is no
lock: a relay is still opening, and the start only waits.

- **The alarm and the repair.** Once the lock has stood for 2 minutes, the binary sensor
  **Heating locked: a valve cannot be read** turns on. After a start it does not come before 10
  minutes have passed. A repair issue appears, and the event `vtherm_smart_boiler_valve_lock`
  fires. Its fields are `entry_id`, `type` (`start` or `end`), `rooms`, `valves`, `circuits`,
  `sum` and `limit` (the start sum). The repair names the rooms without heat, the valves and relays that cannot be read, the
  circuits whose way cannot be read, the sum now and the sum needed. It has its own words where a
  room is near freezing and does not lift the limits (**Heating is locked and a room is near
  freezing**).
- **When the alarm goes.** Once everything it names can be read for 2 minutes without a break, or
  once the lock has been away for 10 minutes. It also goes, and the repair with it, as soon as the
  plugin lets go of the boiler: control switched off, or the boiler handed back, as to a working
  thermostat once no room has answered for 10 minutes.
- **When a room lifts the lock.** A room near freezing that lifts the limits ends the lock and its
  alarm, also where VT does not call. Where a cold room on a relay lifts the limits in turns with VT's
  cycle, the alarm may stay on although the boiler heats in between; it goes ten minutes after the lock
  does.
- **First, look at the device.** Check the battery, the radio link and the device itself. Where you
  can, open the valve by hand. Once it can be read and the valves are open enough, heating comes
  back by itself.
- **The way out.** The repair has a confirm button: **Switch the limit of open valves off?** Its
  page tells what you give up. Heating then starts as soon as VT calls, also with too few valves
  open. The boiler may get too little water, run hot and start often. The button acts within
  seconds, and the limit stays off until you choose **Yes, hold heating and alarm** again under
  **Start only with enough valves open** in the settings. The low-flow alarm stays. The button does
  not help with valves VT regulates itself: VT does not call for them while it cannot read them.
  Closing the window keeps the limit.
- **A warning before the lock.** A valve or relay that cannot be read for 10 minutes gets a repair
  issue of its own, **A valve cannot be read**, whether or not its room asks for heat now. A valve that
  the alarm **Heating locked: a valve cannot be read** already names gets no repair of its own. None
  comes while control does not set the boiler's heating.
- **A long wait.** The plugin may hold heating for an hour while the same room asks for it and
  stays 1 K or more below its setpoint. The repair issue **Rooms have waited an hour for heat: too
  few valves open** then names the rooms. It says what helps: see to an unreadable valve first,
  or lower the start sum, or give the room a larger opening in VT, or choose **No, alarm only**.
  A room marked as too small to heat alone is never named
  ([Rooms too small to heat alone](#rooms-too-small-to-heat-alone)).
  A plugin that detects failed room heating reads a room's share and temperature, not this hold:
  it may report a room held for long as failed, and VT then stops Auto-TPI there.
- **If the plugin is unloaded or removed,** its hold ends and the boiler is handed back. A
  thermostat, or the boiler's own control, may then heat against shut valves.
- **Switch on "availability".** A radio valve that has gone silent often keeps its last value in
  Home Assistant, and so is never noticed as lost. In the integration that brings your valves (for
  a Zigbee network, its availability setting), switch availability on, so that a lost valve shows
  as unavailable. Otherwise the limit counts the old value as the truth.

#### Rooms that never tell their opening

A room whose head is a plain climate entity, and not a valve VT regulates in percent or a relay,
tells no opening. The plugin cannot tell whether water can flow through it, so it counts for
nothing. Calling alone, such a room gets no heat while the limit is on. Other rooms whose valves
are open enough start the boiler, and then it heats too. The repair issue **Heating is locked: a
room never tells how far its valves are open** says so, with the same way out, and points to the
settings, not to an integration. The alarm keeps its name. What to do: choose **No, alarm only**, or
change such a room to a head whose opening VT regulates in percent, or to a relay.

Such a room also keeps the low-flow alarm from coming, for the whole house: it may be open, and the
plugin cannot tell.

#### A circuit with its own way for the water

A circuit run by other automation and asking by its entity (a hot water tank or a fan heater, say)
has a way for its water that the plugin does not see: its valve is not among the rooms'. So by
default it is held like the rooms and waits for the valves to open: a tank stays cold while the
rooms' valves are shut. The least pause holds such a circuit too. Under **Circuits**, in the
circuit's form:

- Tick **Has its own way for the water** where its valve is surely open while it asks. Its request
  then passes the limit, and the boiler heats for it at once. The rooms still need the start sum
  for their own start meanwhile.
- You may also pick **Its way is open**, a `binary_sensor`, `switch`, `input_boolean` or `valve`.
  The request then passes only while that is on or open. Anything else, also "opening", is not
  open. If it cannot be read, the request waits, and the lock's alarm names the circuit.

A circuit that asks only through its rooms has no tick and does not pass.

While a ticked circuit asks and its way is not shut, the low-flow alarm is not judged either: the
water has a way.

#### The sensor Heating held

With control set up, the binary sensor **Heating held** (`binary_sensor.boiler_heating_held` for an
entry named "Boiler") shows whether the plugin itself keeps heat back. It is there wherever control is
set up, also while no option that holds heat back is on: it is then off. Any automation or plugin may
read it ([4.16](#416-why-there-is-no-heat-for-automations-and-other-plugins)).

- **On:** were VT to call now, no heat would come, because the plugin holds it back. The cause is the
  least pause, too few valves open, a room too small to heat alone that waits for others, a valve that
  cannot be read, or the outdoor cut-off. Also where only valves held open for the pump would call.
  It does not look at whether VT calls, nor at the flame.
- **Off:** nothing is held back. So also while only a relay is still opening, while the boiler
  heats with a sum between the stop sum and the start sum, with control off or handed back, and
  at a fault of the boiler.
- **Unavailable:** the plugin does not know: before its first step after a start, after a step
  that failed, and while control waits for data.

Its attributes:

- `reason`: `least_pause`, `valves_too_closed`, `small_rooms_wait`, `valves_not_known` for the lock,
  `outdoor_cutoff`, or `only_held_valves`; none while off;
- `may_start`: whether heating would start now if VT called; `false` also at a boiler fault, while
  a relay is still opening and to the end of the least pause; none while control is off or handed back;
- `start_above` and `stop_below`: the two sums; none where the limit is off;
- `openings_sum`: the sum now, rounded down, so it never reads as the start sum while the plugin
  still waits. With `small_rooms_wait` the marked rooms count in it only as far as the others do, so it
  can be 0 beside an open relay. With `valves_too_closed` and `valves_not_known` they
  count in full;
- `openings_not_known`: how many valves count as 0 because they cannot be read;
- `limits_lifted_by`: the climate entities of the rooms that lift the limits now, because they are
  [near freezing](#near-freezing-when-the-limits-do-not-hold); an empty list where none does; none where
  the sensor knows nothing.

The sensor is not "the boiler may start": while the boiler heats with a sum between the two, it
goes on.

**Gives no heat** is on during a hold, while a room calls or asks. Its reasons are **Least pause
after heating: the boiler waits** (`least_pause`), **Too few valves
open** (`valves_too_closed`), **A room too small to heat alone waits for other rooms**
(`small_rooms_wait`) and **A valve cannot be read: heating locked** (`valves_not_known`).
No heat comes then. Left off, SmartPI would learn from heat that never came
([Gives no heat](#gives-no-heat)). The price: SmartPI corrects a little slower, and a lone room
reaches the start sum later. It does not turn on while only a relay is still opening: the opening
time is part of every start. Right after a hold it stays on through VT's activation delay, until
heat comes. With `only_held_valves` it stays off: no room waits for heat then.

**Heat call** says why it is off: **Least pause after heating: the boiler waits**, **Too few valves
open**, **A valve cannot be read: heating locked** or **A valve is still opening**. For marked rooms it
says **A room too small to heat alone waits for other rooms**. With
`only_held_valves` it says **Only valves held open for the pump would call**. The plugin's hold is
named while VT would call, or a held circuit asks. The lock is always named.

#### What is told to VT

Versatile Thermostat 14 asks one plugin whether its central boiler may heat. Where the plugin
holds heat back (**Heating held** on), it answers "no" and VT's own helper stays off. It never
says "yes", and otherwise leaves the decision to VT's thresholds. VT then waits its activation delay
anew after a hold, and VT's Auto-TPI does not learn from cycles that gave no heat. In the least
pause it says "no" until one of VT's activation delays before the pause ends.

- **One place.** VT has one such place. The plugin takes it while control is set up and the limit,
  the outdoor cut-off, the least pause or **Keep the last valves open until the pump stops** is on,
  and Zone Boiler Demand is not set up and enabled. The last option does not count beside a bypass,
  as it does nothing there. A third plugin that wants the place is refused by VT. The outdoor cut-off
  is on by default, so in most houses on VT 14 Smart Boiler has the place.
- **With Zone Boiler Demand** it is that plugin that tells VT, and Smart Boiler leaves the place
  when Zone Boiler Demand comes, or when it is switched on. Pick the sensor **Heating held** in
  its settings, where it offers that. Without it the boiler is held all the same, but VT's helper
  may stay on and Auto-TPI may learn from cycles with no heat.
- **Another plugin holds the place:** the same; the plugin holds the boiler and does not tell VT.
  The diagnostics file says who tells VT.
- **VT before 14** asks no plugin, so it is told nothing, and the limit is not offered there. The
  sensor **Heating held** is there with such a VT too.

#### The least pause after heating

A boiler with relays or floor heating may start again soon after it stops. Each start costs gas and
wears the boiler. **Least pause after heating** makes the boiler wait a set time after heating
stops. It is off by default.

- **What it does.** The pause counts from the step at which the plugin turns heating off. Any
  reason will do: VT's "off", the limit of open valves, the outdoor cut-off, VT's mode "Stopped", a
  fault of the boiler, or a circuit that stops asking. It does not count from the flame going out. Until it
  is over nothing starts. That holds for every room, every frost call and every circuit, a ticked
  one and a tank included.
- **What it does not touch.** It never stops heating that runs. Hot water the boiler heats itself
  goes on, and the pause counts on under it. The mixing valves do not close for it. Handing the
  boiler back is no stop. A restart keeps the rest of a pause. It does not where the boiler was
  handed back in it: you switched control off, or the plugin handed the boiler back itself, after an
  error or a lost link to the boiler. Then the boiler may start once more, at most 10 minutes
  early.
- **What it costs.** Rooms wait longer for heat, in frost too. A tank waits up to 10 minutes. The
  air from fan convectors turns cold within the pause: with them keep it at 3 minutes, or leave it
  off. Many boilers already wait after a burn: makers give 2.5 to 5 minutes from the factory. So
  check your boiler's own wait first. The pause does not replace the limit of open valves,
  nor the other way round.
- **Where and how long.** In the settings, **Control mode**, at the advanced level: tick **Least
  pause after heating** and set **How long the pause lasts**, 3 to 10 minutes, 5 when you switch it
  on. It is offered with VT 14, or where it is already switched on. The first setup does not ask
  for it: open the settings afterwards. Start with 5
  minutes. Lengthen it by a minute where starts stay frequent and the rooms keep their
  temperature. A value that cannot be used switches the pause off and raises the repair issue
  **The least pause's settings cannot be used**; saving clears it.
- **What you see.** **Heating held** shows the reason `least_pause`. VT is told "no" until one of
  VT's activation delays before the pause ends, so both waits end together. The sensor then goes
  off, `may_start` stays `false`, and heat still waits to the pause's end. **Gives no heat** is on
  through the pause while a room calls, and through VT's delay right after. **Heat call** and
  **Control state** say **Least pause after heating: the boiler waits**. Where several hold while
  someone calls, the reason shown is the first of: a fault of the boiler, the pause, the limit of
  open valves, the outdoor cut-off, VT's own. The page says it in the status line, **Boiler now**, the drawing and
  the card **Open valves**. The journal does not tell pauses: there may be dozens a day, and the
  analyses do not learn from their gaps.

#### Keep the last valves open until the pump stops

After a burn many boilers keep their pump running for some minutes, to carry the last heat away.
Often that is just when the rooms' last valves shut. The pump then pushes against shut valves. With
this option the last valves stay open until the pump stops, and then Smart Boiler closes them. It
is off by default. It is the only case in which Smart Boiler writes to a room's valve.

**Do you need it?** Only if the boiler has no bypass and its pump runs on with every valve shut. You may
hear the pump or the pipes then. Or the alarm **Low flow: valves closed, pump running** comes after the
flame went out. If neither happens, leave it off.

**What happens, step by step:**

1. VT wants to close one of the last open valves, while the burner burns for the rooms or the pump
   runs on after it.
2. Smart Boiler leaves the valve as it stands. It never opens a valve, and never opens one further.
   So a valve that was open only a few percent is a narrow way for the water.
3. The wait ends with the first of these: the pump has stood for a minute, other valves are open
   enough, or **20 minutes** have passed since heating stopped.
4. Smart Boiler closes the valve itself and looks a minute later whether it reads closed. If not, it
   closes it again: after 1, 2, 5 and 10 minutes, then every half hour.

If VT wants the valve open again, it opens at once. The valve is closed at once when:

- the room is switched off or its mode changes, its window opens, or VT switches it off to save
  power;
- the room gets more than 1 °C warmer than the highest setpoint it had in the last 30 minutes, or its
  temperature is not known;
- the boiler heats hot water or reports a fault, the outdoor cut-off holds, or VT's central mode is
  "Stopped";
- the boiler heats others: with **No, alarm only** another room calls for heat, or a circuit run by
  other automation asks for it;
- neither the burner, nor the pump, nor the relay can be read;
- control is off or has handed the boiler back.

**Which rooms can have it.** Only rooms whose valve VT regulates in percent: VT's "over climate" with
direct valve control. Their circuit must be fed straight from the boiler or stand behind a fixed
mixing valve. These never hold a valve open:

- rooms on a relay, rooms VT runs as "over valve", and "over climate" rooms where the head regulates
  itself;
- rooms behind a mixing valve the plugin runs, on a circuit the boiler mixes itself, or on one run
  by other automation;
- rooms outside the boiler on purpose;
- a valve that two thermostats share.

The form names the rooms it leaves out.

**What it needs:**

- **Versatile Thermostat 14 or later.** With an older VT the option is not shown and does nothing.
- **The signal Flame**, unless a relay switches your boiler. Without it Smart Boiler cannot tell that
  the boiler heated, so it holds no valve. The form says so.
- **Pump running helps.** With it, Smart Boiler sees when the pump stops. It trusts this signal only
  after it has seen the pump run on after a burn
  ([The boiler's own pauses](#the-boilers-own-pauses)). Until then, or with no such signal, it closes
  the valves 5 minutes after the burner has gone out and heating has stopped. That is too early where
  the pump runs on longer.

**Together with Start only with enough valves open.** The two belong together:

- With **Yes, hold heating and alarm** it keeps as many valves open as it takes for the openings
  together not to fall below **Stop below a sum of**.
- With **No, alarm only** it seldom acts: it holds a valve only where every other valve is shut and
  no other room calls. Beside a room whose state is not known it holds none.

**What it brings, as simulated.** Where VT regulates every valve in percent, the pump's time against
shut valves fell from up to 17 minutes a day to none. The boiler started at most once more a day and
used the same heat. In houses that also have relays it helped only in part.

**The boiler does not burn for a held valve.** A room whose valve is only held does not call. Where
no other room calls, heating stops as at VT's "off". **Heating held** then shows the reason
`only_held_valves`, and VT is told "no". A valve that does not close within 10 minutes no longer counts
as held: from then on it is the alarm's, and holds no heating back.

**What it risks.** While a valve is held, closing it is up to Smart Boiler: VT already takes it as
closed.

- **If Home Assistant crashes meanwhile, the valve stays open** until the next start. Then Smart
  Boiler closes it, unless VT has opened it since. If the plugin's files are gone by that start, nobody
  closes the valve and nothing tells you: after a crash look at the radiators.
- **If the plugin is disabled or removed meanwhile,** it closes the valve first. If the valve does not
  answer, it stays open until VT moves it or somebody closes it, and a repair issue names it.
- Until then the radiator warms whenever the boiler heats, and the room gets a little warmer. In an
  ordinary hold the room gets a little of the last heat, too.
- **The plugin stops looking after a valve** that is gone from Home Assistant for 10 minutes, renamed or
  with its device removed. It also does where you change the thermostat meanwhile, so that VT no longer
  regulates that valve: to a relay, to the head's own regulation or to another valve. Where the valve
  does not read closed then, the repair issue **A valve may have been left open** names it.

**It is no bypass.** A bypass or a low-loss header is still the sure way. Where **Bypass or low-loss
header** is ticked, the option does nothing, as the water always has a way.

**How to switch it on.** In the settings, **Control mode**, at the advanced level, tick **Keep the
last valves open until the pump stops**. The tick shows only where at least one room can have it. At a
first setup, and while VT reloads, VT has not handed its rooms over: the form then refuses the tick,
so switch it on later. Once on, it is always shown with VT 14, so that you can switch it off. Where
it can do nothing, because of a bypass or as no room has a fitting valve, a note says why. Then look
at the sensor and the journal for a few days.

**What you see:**

- The binary sensor **Valve held open** (`binary_sensor.boiler_valve_held_open` for an entry named
  "Boiler"): on while a valve is held, and until it reads closed, 10 minutes after it was first told to
  close at most. After that the alarm below takes over. Its attributes: `rooms`, `valves`,
  `zones` (the thermostats) and `since`.
- The alarm **A held valve did not close**: on once a valve does not read closed 10 minutes after it was
  first told to close. Where the pump's stop ends the hold, closing starts about a minute later, so the
  alarm comes about 11 minutes after the pump. It also comes once a late command may have shut a valve
  VT had opened. It changes nothing in control.
- Three repair issues ([7.2](#72-control)): **A valve kept open for the boiler's pump did not
  close**, **A late command may have shut a valve** and **A valve may have been left open**.
- The journal: **Valve held open for the boiler's pump** with the room, and **Valve no longer held
  open for the boiler's pump** with the reason. That is for example "The pump stopped.", "Other
  valves are open enough." or "20 minutes since heating stopped." A room with several held valves has
  one such pair, from the first valve held to the last one let go. At most 24 pairs a day are kept.
- On the Smart Boiler page the circuit says **held open for the pump** instead of taking heat, and in
  the VTherm Dashboard the room says so too.

**Not every closing is put off.** The first closing of a valve after a start of Home Assistant, VT or the
plugin goes through where VT has not opened that valve since the start. That closes what a crash may
have left open. So does one where the valve is almost shut already. A valve whose closing was not put
off must be opened by VT again before it can be held.

**After a start or a saved setting.** A room's valve is not kept open until the room's thermometer has
reported anew. This holds after a start of Home Assistant, a restart of VT or of the plugin, and a
saved setting. VT closes the valve itself then, as it always did. With a thermometer that reports
seldom that may take an hour or more. Nothing needs doing.

**Why a valve was not kept open.** Each time VT closes a valve while the option is on, Smart Boiler
notes why it did not keep it open, or why keeping it open ended. Most of the reasons are normal. Where
you see them:

- the journal tells why a hold **ended**, in words;
- the assistants' Boiler status tool tells why a valve was **not held** (`not_held` and
  `not_held_count`): for each valve VT closed, the last reason as a code and in words, and when. It
  names a room and its valve only where they are exposed to the assistant;
- the diagnostics file has both: `valve_hold`, with `not_held` in it.

Nothing in them changes what is written to a valve. A note goes when the valve is held, the room
leaves, or the option is switched off.

| Code | What it says | Normal? |
|---|---|---|
| `not_offered` | The setting is off, or this room's valve can no longer be held. | Normal. Check the list of rooms above if you expected a hold. |
| `no_control` | Smart Boiler no longer controls the boiler. | Normal while control is off or handed back. Where control stopped on a fault, its own alarm says why. |
| `fault` | The boiler reports a fault. | Look at the boiler. |
| `stopped` | VT's central mode is "Stopped". | Normal. |
| `hot_water` | The boiler heats hot water. | Normal. |
| `cutoff` | The outdoor cut-off holds heating off. | Normal. |
| `boiler_unknown` | Neither the pump, the burner nor the relay can be read. | Check those signals if it lasts. |
| `room_off` | The room no longer heats: it was switched off or its mode changed. | Normal. |
| `window` | A window is open. | Normal. |
| `shed` | VT holds the room off to save power. | Normal. |
| `not_trusted` | The room's temperature or its setpoint is not known. | Normal after a start or a saved setting: it ends with the next report of the room's thermometer. If it lasts, check the thermometer. |
| `too_warm` | The room got too warm. | Normal. |
| `others_heated` | The boiler heats other rooms or circuits. | Normal. |
| `others_open` | Other valves are open enough. | Normal. |
| `not_regulation` | VT closes the valve for another reason than the room's temperature. | Normal. |
| `not_closing` | VT does not close the valve fully. | Normal. |
| `still_closing` | Smart Boiler is still closing this valve from before. | Normal. |
| `first_writing` | Since the last start VT has not opened this valve yet. | Normal after a start. |
| `no_reading` | The valve's opening cannot be read. | Check the valve's entity if it lasts. |
| `out_of_range` | The valve does not take the value VT closes it with. | Check the valve's range if it lasts. |
| `nearly_shut` | The valve is almost shut already. | Normal. |
| `no_run` | The boiler has not just heated the rooms, or its water no longer moves. | Normal. |
| `not_stored` | Smart Boiler could not store that it holds this valve. | Look at the disk: without this note the next start could not close the valve. |
| `pump_stopped` | The pump stopped. | Normal: the hold ends as meant. |
| `time_up` | 20 minutes since heating stopped. | Normal: the longest hold after heating. |
| `announced_over` | The longest time a valve is held is over. | Normal. |
| `vt_opened` | VT opened the valve. | Normal. |
| `vt_closed` | VT closes the valve itself. | Normal. |
| `room_gone` | VT no longer has the room, or it is being reloaded. | Normal. |
| `unloaded` | Smart Boiler or Home Assistant stops. | Normal. |

The codes down to `others_open` can tell both: why a valve was not held, and why a hold ended. The
next nine (`not_regulation` to `not_stored`) tell only why a valve was not held. The rest tell only why
a hold ended (the journal).

**SmartPI.** SmartPI learns from the room's temperature, and a held valve warms a room SmartPI has
just told to stop. So pick **Valve held open** as SmartPI's **Disturbance entity (optional)**, for the
rooms whose valves may be held ([Gives no heat](#gives-no-heat)). SmartPI then does not learn while
a valve is held, and goes on regulating.

### 4.4 The water temperature

While heating is on, the plugin sets the boiler's water (flow) temperature:

1. **The heating curve** — an administrator changes it on the Smart Boiler page, as boiler makers
   set it: its **slope** and its **shift** (0 by default). No settings form asks them.
   Its slope starts at a default: 0.5 where every room the curve serves is underfloor heating, 1.2
   otherwise — radiators, convectors, a mix, or rooms not known yet. These are the boiler makers'
   usual starting values: about 0.3–0.5 for underfloor, 1.0–1.5 for radiators. The default is
   stored once, when the control settings are first saved, by the rooms known then. So it never
   moves by itself later. Control may start on it.

   The water is 20 °C plus the shift when it is 20 °C outside, and it gets warmer as it gets
   colder. The shift moves the whole curve up or down by the same amount at every outdoor
   temperature. The slope turns it around its point at 20 °C outside, so it changes the water most
   in frost. Raise the shift when rooms are short in mild weather, lower it when they overheat.
   The page draws the curve before and after a change, and says what each value does, before you
   save.

   The slope is the average rise per degree down to −15 °C, so the water at −15 °C is
   20 °C + shift + 35 × slope. The curve bends gently, by a fixed amount between what underfloor
   heating and radiators need: a little steeper in mild weather, flatter in frost. Above 20 °C
   outside the water stays at 20 °C + shift.

   A slope of 1.0 with no shift gives about 37 °C at 5 °C outside and 55 °C at −15 °C. Radiators
   usually need a slope of about 1.0 to 1.5, underfloor heating about 0.3 to 0.6. If your boiler
   has its own curve, its slope and shift are a good start. The slope goes from 0.2 to 4.0, the
   shift from −15 to +15 °C. Too steep, or shifted too high, wastes gas and makes the burner start
   and stop; too low leaves rooms cold. The bend is fixed, with no setting, and the curve no
   longer depends on a room temperature or on your rooms.

   The settings' **Boiler water temperature** item shows the highest water temperature of the
   circuits fed straight from the boiler and the boiler's maximum heating setpoint — the lower
   applies: a curve above it is cut there. With several circuits, the curve serves every circuit
   and every room whose water you left on **The main curve**. A circuit may have water of its own: a
   fixed temperature or a curve of its own ([4.10](#410-circuits-and-zones)), whose slope and
   shift you change on the Smart Boiler page, as this curve's.

   **After an upgrade** the plugin turns the curve you had into a slope and shift that give
   nearly the same water: within about 1 °C, over the heating season's outdoor temperatures. On colder days the water is never lower than
   before; above +15 °C, where little heat is needed, the difference can be larger. Check the new
   values once on the Smart Boiler page.
2. **Lowest water temperature** — the curve never goes below it. Its default follows the
   boiler's technology:
   - **condensing:** 20 °C. Such a boiler is meant to run on cool water; Vaillant's VRC 470
     controller even starts at 15 °C.
   - **low-temperature:** 40 °C. EU Directive 92/42 defines such a boiler as one that runs
     continuously at a supply of 35 to 40 °C, so the plugin takes the upper end.
   - **standard:** no default. Enter the lowest flow temperature from its manual; it is often far
     higher (ASHRAE Guideline 36 uses 68 °C for boilers that do not condense). Until you enter it,
     control stays off.

   It goes from 10 to 75 °C. A value you stored earlier is never lowered: after an update it
   stays as it was. If you then say the boiler is low-temperature or standard, the plugin asks
   for the value again (**Lowest water temperature**, in the **Boiler water temperature** item)
   and control waits until you save it.

   **After an update**, an entry that said the boiler does not condense, before this
   question existed, gets a repair, "Control waits: is the boiler low-temperature or standard?".
   Its form asks which, and the lowest water from the boiler's manual, with no default. Control
   waits until you answer; monitoring goes on. A condensing boiler's entry is not asked.

   The lowest water too low, and the boiler may stop by itself again and again in mild weather; a
   boiler that does not condense may condense in its flue and corrode. Too high: warmer water than
   the rooms need. The monitor may suggest a higher value if it sees many short burns; nothing
   changes by itself.
3. **What other circuits need** — while it asks, the water never goes below the need of a
   circuit controlled by other automation, read from an entity: exact, nothing is added to it.
   Where you chose the circuit's water, the higher of that and the need is taken. A circuit with
   water of its own that calls sets the boiler's water to its own water, plus its excess where a
   mixer stands before it (below). A fixed valve with no water of its own sets no lower bound:
   the boiler follows its curve, and the valve stands open while the water is at or below its
   setting. The control state shows the reason `limit_circuit_need` when a need holds the water,
   and `mixing_only` when only circuits with water of their own set it.
4. **Highest water temperature** — the circuit's, in its form (**Circuit: <name>**): never
   above it, whatever the curve or another circuit asks; 70 °C where it
   is empty. Every circuit that gets the boiler's water with no mixer caps the water for the
   whole house, whoever calls. The lowest of their values holds. A circuit behind a mixer or a
   fixed valve is guarded by them, and its own too-hot alarm tells.

   A circuit behind a mixing valve the plugin runs needs its own highest water temperature: its
   water and its valve never go above it.

   The field is needed where a circuit feeds underfloor loops without their own mixer
   (section 4.10).

   Above the curve only another circuit's need raises the water. The boiler itself may overshoot
   it a little; an alarm tells you when the measured flow stays too high — on a circuit fed
   straight from the boiler, not while hot water is heated: the circuit gets none of that water.
   (Before, the curve had a highest water temperature of its own; an update keeps the lower of it
   and the circuit's.)

**Whose water the boiler gives.** The boiler takes one water temperature, but a floor needs
cooler water than radiators. So the plugin gives the water of the rooms that heat now. A **group**
is a circuit, or the rooms with underfloor heating on a circuit they share with others. Each group
has its water: **the main curve** (the first answer), **a curve of its own**, or **a fixed
temperature** ([4.10](#410-circuits-and-zones)). Of the groups that heat, the one with the warmest
water sets the boiler's. A curve or a temperature that merely stands in the settings switches
nothing on: a group changes its water only when you choose it. The Smart Boiler page, **Control
state** and the assistant's answer say whose water the boiler gives now, and which rooms hold it
([4.12](#412-the-smart-boiler-page-and-cards)).

A mixing valve can only cool the boiler's water, never warm it. So behind a mixer the boiler gives
the circuit's water plus an **excess**, and the valve mixes down to the circuit's own water.
Boiler controllers do the same (Siemens, Buderus, Wolf, Viessmann, Kromschröder). For example, at
0 °C outside, with an excess of 5 °C:

| What calls | The radiators' curve | The floor's water | The boiler's water |
|---|---|---|---|
| Radiators and floor | 45 °C | 30 °C | 45 °C; the valve mixes the floor down to 30 °C |
| Only the floor | — | 30 °C | 35 °C (30 °C + 5 °C), once the radiators' hold has ended (below) |
| Only the radiators | 45 °C | — | 45 °C |

**Who calls.** A room calls while VT says one of its devices is active, as for the boiler's start.
Some cases differ for the water, never for whether the boiler heats, which stays VT's decision.
The open-valve case below also counts in what the plugin shows (**Calling for heat**, **Gives no
heat** and the page):

- A room under VT's direct valve control also calls while its valve stands open and its head says
  "idle": VT's own action says "heating". Without this its radiator would get the floor's water. It
  is the valve's state, not the share VT last applied.
- Cooling never calls.
- A room VT gives nothing of does not call, at once, and nothing of it is remembered. After 10
  minutes a repair issue names it (**Versatile Thermostat gives nothing of some rooms**, [7.3](#73-zones)).
  So when every radiator room is silent and only the floor heats, the water falls to the floor's
  until the fault is repaired.
- A room whose head, valve or relay is unavailable does not call, as VT itself says of it.
- A room marked **Outside the boiler on purpose** never calls, and raises no repair.
- A circuit controlled by other automation also calls while its **Circuit asks for heat** is on.
- A room on two circuits calls for both.

**The hold.** A room under VT's TPI calls only for part of each cycle, so its call comes and goes.
The water must not jump up and down with each cycle. So a group keeps its claim on the boiler's
water for 15 minutes after its last call. Where one VT cycle of its slowest room is longer, the
claim lasts that long. It holds for every kind of room, and in a house with a mixing valve the
plugin runs too. A room that leaves out a whole cycle may still let the water fall and rise again.

When a warmer group begins to call, the setpoint goes almost to its water at once: to 2 °C below it,
and the ramp does the rest. With the ramp alone, the radiators would wait a quarter of an hour for
their water, and the boiler could light and go out again. At once means only a group that starts to
call: a rise of the curve, of the outdoor temperature or of a circuit's need, and a circuit of other
automation you have not answered for, still go by the ramp. A group that needs cooler water changes
nothing. The water is never above the circuits' and the boiler's highest. If the radiators call
again within their hold, nothing changes; after it, they count as starting again.

The water falls to a lower group's only once the warmer group's hold has run out. It falls at the
ramp's pace, or at the pace of **Floor curve ramp** where you set one
([12.12](#1212-boiler-water-temperature)).

**Beside a mixing valve the plugin runs.** Here a leap of the boiler's water is safe only if the
valve partly closes in time. Otherwise the mixed water could stay above the circuit's highest for a minute
or two, and the valve would close for safety.

- **A valve that takes a position** follows. The boiler's water rises at once, and in the same step
  the plugin partly closes the valve, to a position worked out for the warmer water. A rise of less than
  3 °C needs no such move. The valve stays there for about two minutes, counted while the boiler
  is told to heat. Then the plugin runs it by the mixed water again. In a simulation, not a
  measured house, the radiators had their water after 2 to 3 minutes instead of about 13.
- **A valve run through its controller's target** cannot be closed that way, so the water still
  rises by the ramp.

The water also rises by the ramp beside a valve that takes a position when:

- hot water is being made, or was in the last two minutes;
- the plugin has no fresh reading of the boiler's water;
- that reading is already within 1 °C of the new setpoint or above it, or is more than 1 °C cooler
  than the mixed water;
- the valve is unavailable, did not take its last command, or is closed for safety;
- the valve is still in its two minutes after an earlier rise;
- its circuit's hold has just ended, or control has just started, and the valve has been closed for
  less than 4 minutes.

With several mixing valves, one that cannot follow is enough for the ramp.

What you may notice: the floor's water can be a little too cool for a few minutes, because the
valve often closes slightly too far. The plugin then opens it again faster than usual, while the
mixed water is more than 1 °C too cool and the boiler's water has come.

**The valve while hot water heats.** Where **Hot water has priority** is on
([4.8](#48-hot-water)), a valve the plugin runs by position is held back whenever hot water is
made, after a rise or not. No heat reaches the rooms then, but the boiler's water is hot, and it
stays hot in the pipes after the tank is full. A wide-open valve would let it into the floor.

- **The first 22 minutes of hot water:** the valve may only close. Where the boiler's water is more
  than 5 °C above its setpoint, it also stands no wider than a limit worked out anew at each step
  from that water: the hotter the water, the narrower the limit.
- **From the 22nd minute**, while the signal lasts, the valve may open again, but no wider than
  1.5 times that limit. A long charge of a big tank would else leave the floor without heat for a
  long time.
- **After 2 hours** of hot water without a pause of 2 minutes, the plugin no longer believes the
  signal. The valve is free again. A signal stuck on cannot hold a floor cold for longer.
- **Once the valve may open again,** it opens faster than usual: an integral time of 48 s instead
  of 240 s, 5 % a step at most. This holds while the mixed water is more than 1 °C too cool and
  the boiler's water has come. The quicker reopening holds from the 22nd minute of a long hot
  water and for 10 minutes after any hot water.
- **Water far too warm, with or without hot water:** when the mixed water is more than 3 °C above
  its target, the valve closes by a share of its position, at most 10 % a step. Where the circuit's
  highest water is near its target, this starts sooner. The wider the valve stands and the warmer
  the water, the bigger the step. The valve never closes less than the ordinary loop would close it.

So the floor may be a little cooler for a while: during hot water, and after it while the valve
opens again. In the plugin's own simulation of houses (no real house was measured), the safety
closed the valve after hot water in about one house in four. With these rules it did so in no house
in most cases, and in about one in seven at the worst. The limit, the factor 1.5 and the step of 10
% come from that simulation alone: no maker sets a valve this way.

Turn **Hot water has priority** off only where the rooms still get heat while hot water is made: a
tank with its own pump beside the heating, a buffer, a combi that shares its heat. Then no hot-water
rule holds the valve; the closing in proportion and the rules after a rise still do. Left on there,
it holds the floor back for no reason. Turned off where the rooms get no heat, the valve may open
wide and the floor may get too hot.

When a floor stays cool, look at two things. First, whether the hot-water signal is stuck on
(the repair issue "Hot water active has been on for hours" names it, [7.2](#72-control)); after
2 hours the valve is free all the same. Second,
`rule` in **Control state** ([4.10](#a-circuit-behind-a-mixing-valve)): `hot_water` or
`hot_water_limit` means that hot water holds the valve. None of this replaces the floor's own
safety limiter ([4.10](#a-circuit-behind-a-mixing-valve)).

A short call gives a floor more heat than before, but the target of its water is
never above its highest. Where the water now rises at once, a **Setpoint ramp** you raised because
of the slow rise can be set back; beside a valve run through its controller's target the ramp still
sets the rise. If you set it lower, to quiet the pipes, it no longer slows a group whose water
rises at once; water for the two circuits that lies
closer together helps.

When heating starts after a pause, the water starts at the calling group's own temperature, with
no ramp. So a floor that calls alone is not first sent the radiators' water. A pause begins only
when the holds of all groups have run out. When the boiler is off and the water cools, it may
stay out for some minutes before it lights again. That is no fault.

A claim held while no room calls never starts the burner: VT still decides whether the boiler
heats. "Stopped" in VT, the boiler's own fault, the outdoor cut-off, control switched off and a
hand-back end every claim. While nobody calls, the water waits at the main curve; where no group
takes the main curve — every circuit has water of its own — it waits at the highest of their
waters, each with its excess.

**The excess.** The field **Excess of the boiler's water** (in the form of a circuit behind a
mixer) says how much warmer the boiler's water is than the water after the mixer. It goes from 0
to 20 K in steps of 0.5 K. It starts at 5 K behind a motor-driven mixer and at 10 K behind a fixed
thermostatic valve; the field says usually 5 to 10 K for the first and 10 to 15 K for the second.
It is added once, to the circuit's water. Makers' factory values for a motor-driven mixer run
from 0 to 10 K, and 10 to 15 K before a fixed valve.

- Too small: the mixer cannot reach its water and the floor stays cool. In a user's report 5 K stood
  against 10 K, and the floor had 22 instead of 26 °C for four hours. The excess must be larger
  than the drop at which the boiler lights again.
- Too large: the water is warmer than needed, and a condensing boiler condenses less.
- A fixed valve that lets in little hot water may leave the floor too cool on the coldest days
  even at 10 K; 15 K helped in the plugin's simulation. Makers set such a valve at one boiler
  temperature, for example 70 °C, so it may need setting again once the boiler's water changes.
- Behind a mixer that other automation runs, the field is offered once you say the circuit has a
  mixer. Where the circuit has none, nothing is added. Where the boiler mixes the circuit itself
  (ESPHome), the boiler adds its own excess; on EMS-ESP the plugin does ([4.10](#a-circuit-the-boiler-mixes)).
- Where the field's value was stored for another kind of circuit, the new kind's first value
  applies: a mixing valve's 5 K never stands before a fixed valve unasked.

The boiler's maximum and the straight circuit's still cap the water. Where that cap is below a
mixed circuit's highest water plus its excess, a repair issue warns that the circuit may stay
short on the coldest days ([7.2](#72-control)).

**What it does not promise, and what it asks of the rooms.**

- The plugin does not promise fewer burner starts or a saving of gas. Nobody has compared such a
  choice of water with a plain weather curve in a house with a floor and radiators.
- With TPI or SmartPI a radiator room that is warm enough often goes on calling a little. So
  "only the floor heats" comes mainly in mild or sunny weather and at setbacks.
- A room's own controller does not know the water. TPI and Auto-TPI tuned on cool water overshoot
  a little when the radiators' water comes. Rooms tuned on warmer water may heat more weakly on
  cooler. Setting the floor's curve is yours.
- SmartPI with "Hot-water heating" needs its water sensor once the water changes with the callers.
- A sensitive floor covering limits how much the water may change in a day. Figures given are 5 K
  (the Danish flooring trade), about 2.8 K (the American wood trade) and about 1.1 K (one maker
  of wooden floors), each stated without a measurement. Under such a covering give the floor no
  water of its own, or a curve close to the radiators'.
- The plugin drives no pump or valve of a circuit fed straight. After a hot-water charge the
  boiler may push its leftover hot water into the circuits. The floor's own limiter protects it.

The water temperature changes slowly, up and down (the ramp, default 1 °C per minute), except
where a warmer group starts to call and where **Floor curve ramp** sets the fall (above). Boiler
controllers from Siemens, Danfoss and Weil-McLain limit only the rise. Their manuals give the
reasons: fewer cracking noises in the pipes, no load peaks after a setback, and no overreaction
of the burner's firing rate. No maker says why a fall must be immediate. The one maker default
found, Siemens' QAA73.110 room unit, is 5 °C per minute for the rise. Slowing the fall too is
the plugin's own choice: in its simulation, with a daily outdoor swing at −5 °C, the burner
started less often with the ramp both ways than with the ramp on a rise only.

The water is re-decided every 5 minutes by default (the decision interval). At the advanced level
an administrator changes both on the Smart Boiler page; at the simple level they keep their
defaults.

The outdoor temperature the curve reads is the lower of the current one and its mean over the
last hours: a cold morning raises the water at once, a mild afternoon lowers it only slowly. It
is one value for the whole house: every curve reads it, the main curve and the curve of each
circuit behind a mixing valve. Boiler makers do the same: they set how slowly the outdoor
temperature counts once, by how heavy the building is, never per circuit or per radiator type
(Siemens, Viessmann, Buderus).

The mean covers about 3 hours. Where any room of the house, on any circuit, has underfloor
heating, it covers about 12 hours (provisional). Concrete floors make a house slow to warm up or
cool down, so its water should not follow a short mild spell. The water then stays a little warmer
for longer when it gets mild.

Before, the mean's 12 hours held only where the curve's own circuit had an underfloor room; a
house with a floor on another circuit now uses 12 hours for every curve. The plugin does not know
how heavy your house is: a heavy house with radiators keeps the 3-hour mean, and one bathroom
floor makes the whole house use 12 hours.

The mean is kept through a restart and a change of settings: it then goes on from where it was,
catching up with the time it missed, rather than starting again at the current temperature.
**Curve outdoor temperature** shows the value the curve uses, with the mean, the last reading,
where it came from and the hours the mean covers; the control state shows it too
(`curve_outdoor`).

If the outdoor sensor is lost, the plugin uses the weather entity. A sensor the plugin finds
stuck, or reading too warm, is left out in the same way, and it stays out until there is
evidence it is good again (see the field "Outdoor temperature sensor"). If both are lost, the curve
keeps the last outdoor temperature for 1 hour. Boiler controllers do not hold a reading for
longer: a broken wired sensor is replaced at once, and a device that gets the value over a bus
counts it as lost after 5 to 60 minutes (Theben's KNX controller).

After that hour, the curve uses the **average outdoor temperature of the last 24 hours** the
plugin recorded, up to the last good reading, and keeps it until a reading returns; Stiebel
Eltron's EAC 5 does the same. While the sensor is left out, the average uses the weather
entity's readings alone. If less than 6 hours of that day were recorded (a fresh install, or
the history lost), it uses the curve's water at −15 °C outside (the shift included), as Buderus
and Remeha controllers take their coldest design point. Many boiler makers assume 0 °C outside
instead; on a −15 °C day that leaves rooms near 10 °C, so the plugin takes the cold side, and the
room valves stop any overheating. The water always stays within the lowest and highest water
temperatures.

A sensor left out as reading too warm still counts while the weather entity gives nothing, but
only while it reads colder than the held value or that average: the curve takes the colder one.
A stuck sensor is never used.

Once both have been missing for 15 minutes (inside the 5 to 60 minutes above), a repair issue
says what the water follows. It names the last reading and until when, the average, or the
cold-day value. Where the outdoor sensor is left out, it says so and why: its reading stood
still while the weather changed, or it read much warmer than the weather entity. It goes once an
outdoor temperature comes back or the sensor can be trusted again. The control state's
`outdoor_source` shows where the outdoor temperature comes from: `sensor`, `weather`, `held`,
`average_24h` or `cold_day`. A failed outdoor sensor never means zero heat.

**Which rooms judge the curve.** A room's temperature counts for the long burn's "water too
cool" and the critical zone only while the plugin can trust it. It is left out while VT runs
that thermostat in its safety mode, while the
room's thermometer (the sensor set in VT) is unavailable or unknown, and after the plugin starts
until VT has measured the room again. The room still counts when it calls for heat. **Control
state** lists such rooms in its attribute `room_sensor_lost_zones`; no alarm rises for them.

**A thermometer that has gone quiet.** A thermometer can freeze and still look available. VT's
safety mode catches that only for a zone that switches its heating on and off and wants at least
its safety minimum. So once VT's last measurement of a room is older than that thermostat's
safety delay in VT — your setting, 60 minutes if none is set — the plugin names the room where it
judges it. It does so in the long burn's **Why**, with how long ago VT measured it
([7.1](#71-boiler-and-water)).

No repair issue warns of a quiet thermometer: it matters only where the plugin judges its room.
No publication says how long a healthy sensor in a steady room may stay silent, so the plugin
takes your own VT setting.

The quiet room is not left out: many sensors send a value only when it changes, and a room flat
below its setpoint with its valve fully open — the water too cold for it — reads just like a
frozen one. That room is the one that must raise the water.

### 4.5 Frost protection

Frost protection is VT's job; the plugin has none of its own. Use VT's frost preset on a
thermostat, or VT's central mode "Frost protection": VT then makes a cold room call, its central
boiler turns the helper on, and the plugin heats as for any other call. So keep VT's central
boiler on the helper. "Stopped" in VT means nobody heats, a cold room included. Above the outdoor
cut-off's threshold, VT's frost calls are held off too
([The outdoor cut-off](#the-outdoor-cut-off)). While control
does not hold the boiler and nothing else heats, the alarm "handed back while a room is near
freezing" tells you of a room below 5 °C ([Safety and hand-back](#6-safety-and-hand-back)).

The limit of open valves, where the hold is chosen, is different. A room near freezing that asks for
heat lifts it, as long as its own valve is not surely shut and it is ticked in **Rooms and limits**:
VT's call then gets through with too few valves open. That switch makes no call of its own. A room
that is not ticked, or whose valve is surely shut, gets no heat while the sum falls short, and a
valve that cannot be read locks heating for it ([Near
freezing](#near-freezing-when-the-limits-do-not-hold)).

#### The outdoor cut-off

Above an outdoor temperature, the plugin holds central heating off, whatever VT calls. It is
the "warm weather shutoff" of a boiler controller. It saves fuel on mild days, when a room that
calls does so only for a moment.

- **The option** is in the settings, **Control mode**, at both levels of detail (it is hidden
  while the mode is monitoring only): **Outdoor cut-off**, **Cut-off threshold** and **Cut-off
  band**. The threshold and the band show only while **Outdoor cut-off** is ticked; switching it
  off keeps their stored values.

  It is **on by default**, at **20 °C** with a band of **1 K**: heating comes back once the
  outdoor temperature is at the threshold less the band (19 °C by default). The threshold goes
  from 10 to 30 °C in steps of 0.5; the band from 0.5 to 3 K. The form refuses a point of return
  below 9 °C. In °F the band shows in whole degrees, so 1 K shows as 2 °F.

  If you pick the control mode while setting up, the form is shown a second time, with the
  cut-off revealed. The default is stored only once you change it.
- **What it compares.** The outdoor value the heating curve uses: the lower of the current
  reading and its slow mean ([4.4](#44-the-water-temperature)). So when a warm spell begins, it
  can take a while before the cut-off holds. It acts on today's outdoor temperature, within a
  day. A boiler maker's seasonal switch works on a heavily damped value. This one does not.
- **How to choose the threshold.** Pick a value at or above the temperature your rooms are kept
  at. A lower one leaves cool days with no heat from the boiler. Where the monitor has measured
  at what outdoor temperature your house needs heating, the form's text says so. The plugin
  never sets the threshold for you.
- **While it holds.** VT's call gives no heat, frost protection's call included: a cold room
  stays cold. On OpenTherm the plugin writes what VT's "off" writes: central heating off. A
  boiler that is told only to stop heating still makes hot water. A circuit run by another
  automation (a hot water tank, for instance) still heats, but with the limit of open valves on,
  only where it has **Has its own way for the water** ticked. With a relay at the room-thermostat
  terminals the relay goes off; that it leaves hot water alone is assumed, as such a relay
  switches space heating only. Check it on your boiler. VT's holds and its activation delay end
  at once, and none starts while the cut-off holds.
- **Frost.** VT's frost calls are held off above the threshold too. It is warm outdoors then, so
  a room is unlikely to freeze. Still, keep the threshold at or above the rooms' temperature if
  you rely on VT's frost protection.
- **A lost sensor.** For one hour the last value counts. Then the cut-off lets go, and heating
  follows VT. Where you picked a weather entity, it decides after the hour. If the plugin leaves
  the sensor out as stuck or reading too warm, the weather entity decides at once, also after a
  restart. Without any outdoor value the cut-off never holds: a failed sensor never means a cold
  house.
- **A source that stops reporting but keeps its value.** After 6 hours without a report, the
  cut-off lets go and heating follows VT. A sensor that sends only when its value changes may
  be let go after 6 quiet hours, though it is fine. It comes back at its next report.
- **Where to put the outdoor sensor.** Out of direct sun at any time of the day, away from
  vents (kitchen, bathroom, dryer, the boiler's flue), and not in a heated or warm space. A
  sensor in the sun reads several degrees high and holds heating off on a cool day
  ([literature](../specification/literature.md)).
- **VT's self-learning (Auto-TPI).** With VT before 14, VT's central boiler is still on under the
  cut-off, so Auto-TPI counts those cycles as heated and may learn from cycles that gave no heat.
  Best switch its learning off in warm weather. From VT 14 the plugin tells VT that its boiler gives
  no heat, and Auto-TPI leaves those cycles out. That is not so where another plugin has VT's one
  place, or Zone Boiler Demand was not given the sensor ([What is told to VT](#what-is-told-to-vt)).
- **What it shows.** The attribute `outdoor_cutoff` of **Control state** is one of `off`,
  `holding`, `below`, `no_live_reading` and `invalid`. `holding` stays so while control does not
  run the boiler; only its text in Home Assistant then says it would hold. `no_live_reading`
  means heating follows VT. `invalid` means a stored value cannot be used: the cut-off is off,
  control runs, and a repair issue names it. With `outdoor_cutoff_since`,
  `outdoor_cutoff_threshold` and `outdoor_cutoff_band`.

  The binary sensor **Outdoor cut-off** exists only while control and the option are on; it is
  on while control holds heating off by it. The Smart Boiler page's Overview, **Boiler now** and
  the VTherm Dashboard's widget say "VT calls — heating held off above 20 °C (outdoors 24 °C)",
  with your values; the **Status and alarms** tab has an **Outdoor cut-off** card.

  The journal has one entry where holding starts and one where it ends, with the value, the
  threshold and the source. It records nothing inside the band, and nothing while control is
  off.
- **The monitor.** Its analyses of stops, starts and breaks leave out the spans when the
  cut-off held. The building's heat-loss measure leaves out whole days on which it held while VT
  called.
- **The limit of open valves** leaves out likewise the breaks and burns it made, and the heat-loss
  measure leaves out a day on which it held wanted heat back for over 6 hours in all.
- **After an update**, an entry with control gets a one-time repair notice, "The outdoor cut-off
  is on at 20 °C", which you acknowledge. It says how to change the threshold or switch the
  option off. A new entry gets the cut-off on, with no notice.

### 4.6 VT's activation delay

VT's activation delay is set in VT's central boiler (0 to 600 seconds). It is for slow valves
(for example thermoelectric heads on underfloor heating), so they open before the boiler and its
pump start. The plugin has no delay of its own, but for the limit of open valves, which waits for a
relay's [opening time](#start-only-with-enough-valves-open).

- While VT waits it out and the boiler is not heating, the plugin shows "off" with the reason
  `activation_delay` and when the delay ends. The boiler starts when VT turns the helper on. With
  the limit of open valves on, it may start later: the helper is on, and the plugin shows "off" with
  the reason `valves_opening` until a relay's opening time is over.
- **Gives no heat** stays off meanwhile: the delay is part of every start. It stays on through
  the delay right after the outdoor cut-off, the limit of open valves or the least pause held heat
  back, until heat comes ([Gives no heat](#gives-no-heat)).
- **If the burner is already burning** when VT starts to wait, the plugin keeps heating until VT
  turns the helper on. The valves are open already, so waiting gains nothing, and stopping
  would cost an extra burner start. This happens at the end of VT's cycles: VT turns the helper
  off for a moment, and once the rooms call again it waits its delay. The plugin holds heating
  through both parts, with no break between them. It also happens after a restart
  ([After a restart](#47-after-a-restart)).
  - The control state shows the reason `activation_delay_held`. **Heat call** stays on. The
    journal says "Heating held on through VT's activation delay". This reason and the hold of VT's
    "off" (`vt_off_held`, [4.3](#43-when-heating-goes-on-and-off)) never stand together: a step is
    in one hold or the other.
  - The hold lasts at most VT's delay and 30 seconds, counted from VT's latest announcement of its
    wait (provisional). Each fresh announcement starts the count again, so in all the hold can run
    longer than one delay. If VT has not turned the helper on by then, the plugin follows VT's
    "off". The plugin holds even if the rooms stop calling meanwhile, as VT gives no sign of it.
    So set VT's activation delay only as long as the valves need to open.
  - It never holds heating against VT's central mode "Stopped", a boiler fault, control switched
    off, a hand-back, or a helper that is neither on nor off. With VT's delay at 0, or not known
    yet, nothing is held.
  - Where the plugin knows the flame, it never lights the burner, as the hold of VT's "off"
    ([4.3](#43-when-heating-goes-on-and-off)). With the flame off, or hot water running, nothing
    is held, and the flame going out or hot water starting ends the hold. Without a flame signal,
    or with it unavailable or stale, it holds by time alone, and on a relay boiler it may then
    light the burner again.

### 4.7 After a restart

**Recognition period.** After Home Assistant starts or VT reloads, the plugin waits until every
zone has reported, for at most 10 minutes. The zones are the rooms the plugin knew before — VT
hands its thermostats over only as it starts them. It takes no new decision meanwhile. If it was
controlling the boiler before the restart, and nothing has changed that forbids it, it keeps or
restores its last command at once. If something has changed, it hands
the boiler back first.

**VT's delay at a restart.** VT, as it starts, may keep its helper off and wait its activation
delay before it turns the helper on. If the plugin's last command was "heat", it keeps heating
through the recognition period and then, while the burner burns — or the plugin cannot tell —,
through the rest of VT's delay. So VT's delay adds no extra burner start after a restart. If VT
has not turned the helper on within its delay and 30 seconds, heating stops
([VT's activation delay](#46-vts-activation-delay)).

In the same case, if VT has not announced its wait yet when the recognition period ends, its
"off" is held from then, as at the end of VT's cycles
([4.3](#43-when-heating-goes-on-and-off)). If VT announces its wait within the hold, heating
goes on through it, with no break. If it does not, heating stops once the hold is over. With the
flame off, or hot water running, nothing is held here either.

**The history after a start.** Once Home Assistant has started, the plugin reads its own copy
of the last 8 days and then only the time since the copy was written (see
"Where the past comes from" in [4.1](#41-monitoring-and-the-boiler-diagnosis)). The log has one line per
start that says what it read and how long it took.

**Grace period.** If a zone becomes unknown while VT runs, its last answer is kept for 10
minutes. After that it drops out and the other zones decide. **Control state** lists the zones
it cannot see in its attribute `unknown_zones`.

**No zone answers.** If every zone is unknown after these periods, or VT's helper is neither on nor
off, nothing can ask for heat:

| Your installation | What happens |
|---|---|
| A working thermostat or room controller (see below) | the boiler is handed back to it |
| No working thermostat | the plugin keeps heating off; it does **not** hand back |

In both cases an alarm ("Control: no zone answers", or "Control: VT's decision unknown") and a
repair issue appear. Control resumes by itself when a zone, or the helper, answers again.

A **working thermostat** is one of:

- an OpenTherm thermostat wired to the gateway's thermostat terminals;
- on an entity path with the virtual topology, the tick "The boiler has its own room controller";
- on a relay, that tick together with the relay's state after hand-back set to "on".

**A thermostat VT has not started** counts as unknown, even after the recognition period. VT may
show such a thermostat as "off" until it starts. The plugin does not read that "off" as "no
demand".

### 4.8 Hot water

The boiler type says whether the boiler heats hot water: single-function without hot water,
single-function with a tank, combi (instantaneous hot water) or combi with a built-in tank. For
every boiler that heats hot water the panels ask whether **hot water has priority**:

- **With priority** (default) — while the boiler heats hot water, the rooms get no heat. This is
  usual for a combi and for a tank charged through a three-way valve. **Gives no heat** is then
  on during the draw, with the reason "hot water".
- **Without priority** — hot water and heating run together (a tank charged in parallel, a
  buffer, a combi that shares its heat). Hot water then does not count as heat the rooms miss.

With the wrong answer, **Gives no heat** is wrong during hot water: a zone algorithm that reads it
pauses its learning for nothing, or learns from draws that took the rooms' heat. How burns are
told apart as heating or hot water does not depend on it.

The answer also tells a mixing valve that the plugin runs by position. With priority, the valve is
held back while hot water is made ([4.4](#44-the-water-temperature)): it only closes, stands no
wider than the boiler's water allows, and may open a little only after 22 minutes. Wrongly set to
priority, it leaves the floor cooler than needed during hot water. Wrongly set to no priority, the
valve may open wide while no heat comes, and close for safety when the hot water left in the pipes
reaches it. Turn priority off only where the rooms still get heat while hot water is made (a tank
with its own pump beside the heating, a buffer, a combi that shares its heat). The boiler's water
is then very hot. The floor depends on its valve and its own safety limiter.

**The boiler runs its hot water itself.** It heats the water by its own setpoint and its own
switch-on difference: a tank is charged when it falls that far below the setpoint, until it
reaches it. The plugin shows how the boiler behaves. It never writes to hot water by itself: no
setpoint, no on/off, no schedule. **Heat hot water now** ([below](#heat-now)) only asks, and your
own automation acts. In **Hot water** you can pick, each optional and only where the boiler heats
hot water:

- **Hot-water temperature** — the tank's, or a combi's outlet (OpenTherm ID 26; on the OTGW
  firmware `Tdhw`).
- **Hot-water setpoint, as the boiler confirms it** (ID 56; `TdhwSet`).
- **Your entity that changes the hot-water setpoint** — a number, an input number, a water
  heater or a climate, such as EMS-ESP's selected hot-water temperature, your own template number
  or the OTGW firmware's "DHW Control". Never one of Versatile Thermostat's, as hot water has no
  VT thermostat. Picked alone, its value is shown as the setpoint.
- **Hot water enabled** — on while the thermostat or the gateway lets the boiler heat hot water
  (the master's bit; `dhw_enable` on the OTGW firmware).
- At the advanced level: **your hot-water on/off** (a switch, a select or an input boolean) and
  **the boiler's hot-water switch-on difference**. The switch-on difference is a boiler setting
  OpenTherm does not carry (on EMS-ESP "hysteresis on temperature"). The tile shows the boiler's
  band with it.

None of your own hot-water entities can be one that control writes or reads — its setpoint
entity, heating switch, external-control switch, read-backs or the wall thermostat's setpoint.
Control would write heating water into hot water's setpoint, or switch hot water off. The settings
refuse such a pick, whichever you fill in first. Options that hold one anyway — edited by hand, or
saved before this check — block control ([7.2](#72-control)). With a boiler type without hot
water, hot-water entities saved before stay hidden and unused, and nothing is checked against
them.

**Hot water (DHW) active**, under **Hot water** too, is on only while the boiler heats hot water
— not **Hot water enabled**, which stays on all day. While hot water runs, control judges nothing
a draw can explain ([6.2](#62-changes-seen-from-outside)).

A real draw or charge is much shorter than 2 hours: a full 200-litre tank charges in about half an
hour at 20 kW. So once **Hot water (DHW) active** reads on for over 2 hours without a break,
control no longer takes it for hot water until it reads off once. A repair issue names it
([7.4](#74-connection)).

Without a hot-water signal, hot water is told by the flame burning while **Heating active** is
off. Such a burn lasting over 2 hours without a break is no hot water for control either, and a
repair issue names **Heating active**. A signal unavailable for a while is no break. A real draw
under 2 hours is not touched.

With Home Assistant's OpenTherm Gateway the temperature, the setpoint and "enabled" are suggested
for a new mapping. Over the OTGW firmware's MQTT they are suggested likewise, with a writable
entity of yours that reads `TdhwSet` as the setpoint's entity, else the firmware's own "DHW
Control" climate. The gateway's integration has no entity that changes the setpoint: there the
tile shows it and says it is changed at the boiler or in its own integration.

The **Hot water** tile on the Smart Boiler page
([4.12](#412-the-smart-boiler-page-and-cards)) shows:

- the temperature;
- the confirmed setpoint;
- the boiler's band, where you pick its switch-on difference;
- whether the boiler heats hot water now;
- the last charge: when, how long, the tank at its start and end;
- today's charges.

For a tank with priority, the charges' time is the time the rooms got no heat. Without the
switch-on difference, a tank's tile shows the difference the last charges show: how far below the
setpoint the tank was when each began — their median, from 3 charges on, about, as a reading can
be a minute old. When hot water is switched off at the boiler or the gateway, the tile says so
plainly; there is no repair issue, as people switch it off on purpose.

An administrator can use your own entities from the tile, through Home Assistant's own actions,
as a dashboard card would: set the setpoint within the entity's own minimum and maximum, and switch
hot water on or off. Where the setpoint form is missing, the tile says why: no entity to change the
setpoint is picked, your entity is unavailable, or it gives no range to set it in.

After a change of the setpoint the tile says "waiting for the boiler" until the confirmed setpoint
matches, and "not confirmed by the boiler" if it does not within 2 minutes. Where your on/off and
the boiler's "enabled" disagree for over a minute, it says the command was not taken.

Too high a setpoint scalds at the tap; the boiler may keep the value in memory that wears with many
writes, and hot water left off means none until someone notices. The tile's **Heat hot water now**
makes a request ([below](#heat-now)).

#### Heat now

OpenTherm has no "charge the tank now", and each boiler interface does it its own way. So
**Heat hot water now** only asks: it turns on the binary sensor **Hot water: heat-now request**.
Your own automation acts on it, the way your boiler needs — it raises the setpoint for a while,
or starts your script ([13](#13-automation-examples)).
The plugin writes nothing to the boiler for it.

You make a request with:

- the **Heat hot water now** button on the **Hot water** tile;
- the plugin's button **Heat hot water now**;
- the action `vtherm_smart_boiler.heat_hot_water_now`, which takes no field.

A person must be an administrator for each of them; an automation may always ask. All three exist
only where the boiler type heats hot water.

A press is refused, with its reason, when:

- the boiler type heats no hot water;
- a request is already on;
- the boiler already heats hot water: **Hot water (DHW) active** is on. A reading on for over 2
  hours is stuck ([above](#48-hot-water)) and refuses nothing.

The plugin turns the request off itself, so it never stays on and your automation never has to:

- when **Hot water (DHW) active** turns on: the boiler started heating hot water;
- after 5 minutes otherwise: "no heating within the time" where **Hot water (DHW) active** reads
  off, "not known" where it is not picked, unavailable, stale or stuck;
- when Home Assistant or the plugin stops while it is on: "cut short by a stop". After a restart
  it comes back off, never on again.

At each end the plugin fires the event `vtherm_smart_boiler_hot_water_request_ended`, once, after
the sensor shows the request off. Its data: `outcome` (`charge_started`, `no_charge`, `unknown`
or `cut_by_stop`), and when the request was asked, when it ended and when the heating started
(`asked_at`, `ended_at`, `charge_at`, the last empty without heating). A request that Home
Assistant's crash cut short is told once Home Assistant has started again. So an automation that
puts your setpoint back needs this one trigger, whatever ended the request
([13](#13-automation-examples)).

The 5 minutes run on Home Assistant's own clock, so a clock set back neither shortens nor
stretches them. The sensor's attributes say when the request was asked and when it ends at the
latest, and how the last one ended: when it was asked, when it ended and when the heating
started. The tile shows the same — "asked at 14:35", "heating hot water since 14:36", "did not
start heating hot water within 5 minutes" — or why a press was refused. The tile's button is
greyed out while a request is on. The journal notes each request and how it ended.

Without **Hot water (DHW) active** the plugin cannot see the boiler heat hot water: a request
then always runs its 5 minutes and ends "not known". Pick that signal for the request to end when
the heating starts.

The plugin's former built-in "heat now", which raised the setpoint through your entity and put it
back, is gone. A setpoint it left raised is put back once at the first start after the update: only
where your entity, or the boiler, still shows the raised value, and checked against the setpoint
the boiler confirms. If that fails, a repair names the value to set by hand
([7.5](#75-monitor-and-the-plugin-itself)).

### 4.9 Open windows

Open windows are VT's to handle. VT's own window detection — a window sensor, or its automatic
detection by the temperature's slope — turns the zone off or lowers its setpoint; such a zone no
longer asks for heat. The plugin has no window handling of its own that touches heating. It only
keeps a room with an open window out of its critical zone ([Entities](#9-entities)) and out of
the long burn's judgement, and pauses that judgement while a window stays open long
([7.1](#71-boiler-and-water)).

**Where the plugin sees a window open.** In three places, for each room:

- VT holds the zone off because of a window;
- VT's automatic window detection says a window is open;
- the window sensor VT names in the thermostat's settings reads "on" (your own device; the plugin
  reads its state in Home Assistant).

A room with **no window sensor and no automatic detection in VT** is not seen: its open window
looks like a room that fails to warm. Where such a room has a window you open, **turn on VT's
automatic window detection** for it. The plugin never turns anything on in VT.

### 4.10 Circuits and zones

Each circuit has an item of its own in the settings' menu, **Circuit: <name>**. To add another, set
**Level of detail** in **General** to advanced, then choose **Add circuit**; there may be four in all.
At the simple level the menu has neither **Add circuit** nor any circuit after the first; those you
added go on working.

A circuit is the part of the heating fed one way, picked as its **Circuit type**:

- **Straight from the boiler** — a circuit that gets the boiler's water as it is, with no mixer.
  There may be several: two circuits each with its own pump or zone valve, a diverting valve that
  feeds one circuit at a time, or a floor behind a heat exchanger. A loop behind an RTL (return
  limiter) valve is no mixing valve either: enter it here. Its form asks right after the type:
  **Underfloor loops without their own mixer** — Yes, No or I don't know. The answer does not wait
  for VT's rooms, so it can be given at the first setup.
  - "Yes" needs the circuit's highest water temperature, the floor's limit from its installer or
    manual: too hot water can damage a floor. The European standard EN 1264 caps a floor's
    surface at 29 °C, 35 °C at its edges and 33 °C in bathrooms. Uponor shows a typical floor
    passing 29 °C above a supply of about 54 °C, so the limit is often that or lower.
  - **The plugin's limit cuts nothing.** It only caps the setpoint the plugin sends, and its
    alarm can hand the boiler back. Whenever the plugin does not control the boiler — handed
    back, Home Assistant down — the boiler's own settings apply. So fit a separate temperature
    limiter on the floor's supply that stops the floor's pump, as floor-heating makers require,
    and set the boiler's own maximum too.
  - Until the answer is "Yes" or "No", control stays off, and a repair names the circuit. A room
    marked with underfloor heating on this circuit counts as "Yes".
  - For underfloor loops on this circuit (the answer "Yes", or a room marked with underfloor
    heating) the highest water field says what to enter. A value above 55 °C asks once for a
    confirmation that names the risk: the same value sent again keeps it, as the floor is yours
    to judge. The confirmation is kept with the circuit, so a later save does not ask again; a
    new value above 55 °C asks again. A floor without a mixer on a circuit that radiators
    share, or that is fed straight, gets the boiler's water as it is: the more reason for the
    limiter, and the form warns once above 55 °C.
  - **This circuit's water** — **The main curve** (the first answer), **A curve of its own** or
    **A fixed temperature**. With one straight circuit you may leave it. With two or more,
    control stays off until each has an answer, and a repair asks it after an update (below).
    A curve's slope and shift are set on the Smart Boiler page; the form pre-fills the
    plugin's usual slope for floors. A circuit with underfloor rooms needs a curve of its own or
    a fixed temperature: the main curve is for radiators and may be too hot for a floor. Each
    circuit's highest water is checked, and the message names the circuit.
  - **The highest water of a circuit with no mixer caps the boiler's water for the whole
    house**, whoever calls. So radiators on another circuit never get more than the floor may
    have. A house whose radiators need more needs a mixer on the floor's circuit.
  - **Water temperature for underfloor heating**, right under the list of the floor's rooms.
    Where they share the circuit with radiators and nothing separates them, they may get water of
    their own: **The main curve** (first), **A curve of its own** or **A fixed temperature**. Left
    empty, the floor follows the radiators' curve. It counts only while only the floor rooms
    heat; when the radiators call too, the floor gets their water. Choose the main curve where
    the loops have a return limiter, a mixer set by hand, or run on the radiators' return. A
    floor on the radiators' return has water only while they do. Behind a mixer set by hand
    cooler boiler water cools the floor too. Behind a sensitive covering give the floor no
    water of its own, or a curve close to the main one.
  - A floor behind a **heat exchanger**: enter its highest water for the boiler's side — the
    floor's limit plus the exchanger's difference, 2 to 6 K. That difference shrinks with the
    load, so in mild weather the floor could get more than its limit: fit its own limiter behind
    the exchanger.
  - Behind a **hydraulic separator** or a buffer the water can be cooler than the boiler's when
    the circuits draw more than the boiler's pump gives (about 13 K at 2.5 times the flow). The
    plugin holds the boiler's own water, not the separator's.
  - Behind a **diverting valve** that feeds one circuit at a time the plugin does not see the
    valve; the floor is safe because its highest water caps the water.
- **Thermostatic mixing valve (fixed)** — its setting is asked (**Valve setting**): it tells the
  zones what water they get. With no water of its own, the boiler follows its curve and the valve stands open
  while the water is at or below its setting. With **A curve of its own** or **A fixed
  temperature** the rooms behind it set the water of the valve's circuit plus its excess (first
  value 10 K), up to the valve's setting plus the excess ([4.4](#44-the-water-temperature)).
- **Controlled by other automation** — a mixer or a pump that something else runs; the plugin
  never drives it. It may name an entity that is on while it wants heat (**Circuit asks for
  heat**) and the water it needs (a value, or an entity whose reading comes first). A need is
  for a load that wants water hotter than the curve whatever the weather, such as a fan
  heater, a ventilation coil or a tank. Nothing is added to it. While it asks, the water stays
  at that need at least. Its form asks **The circuit has its own mixer**: Yes or No.
  - Unanswered, all works as it did, with the need entered.
  - Answered, you choose **This circuit's water** (the main curve, a curve of its own, or a
    fixed temperature). The plugin works the water out itself. The old "Water temperature
    needed" is shown and, on your yes, becomes the fixed temperature.
  - A need read from an entity goes on as it is, exact. The higher of it and the chosen water
    is taken.
  - With a mixer: the circuit has the excess field, as a mixer the plugin runs.
  - Without a mixer — a pump alone does not cool the water —: a floor there needs its highest
    water and a curve of its own or a fixed temperature, and that highest water caps the
    boiler's water for the whole house. A wrong "Yes" can send too hot water into a floor.
  - Where the limit of open valves is on and the circuit asks by an entity, its
    request waits for the open valves like a room's. It passes only with **Has its own way for
    the water** ticked, and **Its way is open** if you pick one ([A circuit with its own way for
    the water](#a-circuit-with-its-own-way-for-the-water)).
- **Mixing valve run by the plugin** — a circuit behind a motorised mixing valve, most often
  underfloor heating. The plugin works out the circuit's own water and drives the valve
  ([below](#a-circuit-behind-a-mixing-valve)).
- **Mixed through the boiler** (a second heating circuit of the boiler) — set only over ESPHome
  and over EMS-ESP without a control unit of the boiler ([below](#a-circuit-the-boiler-mixes)).

**After an update**, a repair issue with a form, **Say which water the heating circuits get**,
asks the houses that need an answer. These are two or more circuits fed straight from the boiler
(control stays off until it is answered), and a circuit controlled by other automation (it works
as before meanwhile). It asks for each circuit its water, and its highest water where a floor
lacks it. Answered in part, it stays with the rest.

A second one, **Choose the water for underfloor heating**, asks where a floor shares a straight
circuit with radiators and its water was never chosen. Control goes on as before meanwhile. The
first answer, **Leave as it is (the main curve)**, is chosen already: send it and nothing changes.
Any answer ends the question for good. Where the circuit has water of its own, the floor gets that
water today, so there the main curve would be a change and no answer is chosen for you. What each
answer means is above, under **Water temperature for underfloor heating**.

A third one, **High water limit for underfloor heating**, asks where a floor's highest water is
above 55 °C and was never confirmed, also for a floor alone on its circuit. **Keep** confirms the
value; **Change the limit** asks for another. Control goes on with the limit entered until you
answer. Every other house is asked nothing.

**Before the water is saved**, these repairs ask you to confirm two things on a separate step, with
**Save** and **Back**. Nothing is saved before **Save**.

- **Is the floor protected against overheating?** — when the floor gets water of its own. The
  plugin cannot know whether a temperature limiter protects the floor. The limiter must work
  without power and without the plugin. A return limiter (RTL) on the loop limits the water coming
  back, not the water going in. The step names the lowest and the highest water the floor gets
  while the plugin controls the boiler: no cooler than **Lowest water temperature**, no warmer than
  the circuit's **Highest water temperature**. Behind a mixer that other automation runs, the mixer
  sets the water, so no degrees are named.
- **A high maximum** — in everyday use a floor's water should not pass 45 °C. Above it the step
  asks you to check whether the floor needs it. 55 °C is the safety limit for the screed and the
  pipes, not a temperature for everyday use. Mastic asphalt takes 45 °C at most. Water above 55 °C
  can crack the screed, warp the flooring and harm the pipes. Keep such a value only if your
  installer agrees. That warning shows each time the floor gets water of its own. With the main
  curve it shows until the value is confirmed once.

Under a sensitive covering, such as wood, keep the floor's own curve close to the main one, so that
its water does not swing.

**Warnings of a circuit's form** stand by the field they are about, all at once. One confirmation
keeps them: on the settings page the button **Keep my answer and save**, in Home Assistant's own
settings form the same answers submitted again. An answer kept is not warned of again until you change it.

**A circuit's own curve keeps its slope.** The plugin stores the slope once, when the circuit is first
saved with a curve of its own. Marking rooms as underfloor later does not change it. With a slope of
1.2, the start for radiators, the water is about 46 °C at 0 °C outside, where 0.5 gives 31 °C: a floor
would get water at its highest temperature through much of the winter. So the form warns, when you
save it, where a floor is on a curve steeper than 0.6, and names the slope. Save, then lower the
slope on the Smart Boiler page ([4.4](#44-the-water-temperature)). A slope you keep is not warned of
again until it changes.

In its first setup the plugin does not know VT's rooms yet. The house's only circuit, where the
plugin runs its valve, then works with the slope 1.2, too warm for a floor. Once the setup is done,
open this form again, mark the rooms with underfloor heating and save: the plugin stores the slope
that suits them, 0.5 where all of them have it.

This warning comes where underfloor heating is all the circuit heats, or where you say a circuit
without a valve feeds underfloor loops and mark none of its rooms. A circuit run by other
automation, or mixed by the boiler, gets it with any floor on it. Where radiators share the curve
of another circuit with a floor, no warning comes: the slope has to suit them, and only the circuit's
highest water temperature holds the floor's water down. Nor does one come when a room with radiators
joins a circuit whose curve started at 0.5: raise the slope yourself then, or the room stays cold.

The rooms are VT's: the thermostats VT hands to the plugin and counts for its central boiler
(**Used by central boiler** ticked in VT). The plugin keeps no list of rooms. With one circuit
every room is on it, and its form only asks which rooms have underfloor heating or convectors;
the rest are radiators. With several circuits each lists the rooms it feeds (an area adds its
rooms at the save), and of them those with underfloor heating or convectors. When you add a
second circuit, the first keeps every room the new one does not take; when one circuit is left,
it takes every room again.

A room fed by two circuits — a radiator on one, a floor loop on the other — goes into each by its
own devices (**Single devices of a room**, advanced level); it stays one room, counted once. A
room in no circuit still counts for how many rooms call, but for no circuit's water.

VT's thermostats its central boiler does not count are named in repairs, one for each
thermostat: tick them in VT where the boiler heats their room and they should ask for heat. Two
kinds are left out on purpose, and the plugin tells them apart:

- **A parent over other VT thermostats.** A room with two kinds of devices — a floor loop on a
  relay and a radiator head — has one VT thermostat per kind. Above them is a "thermostat over
  climate" whose devices are those thermostats: one setpoint, presets and schedule for the room.
  VT's central boiler counts the two below it, not the parent, or the room would count twice.
  The plugin recognises such a parent from VT's settings (its devices include a VT thermostat)
  and never names it. The room is named by the parent, while its call for heat, its circuit and
  its emitters come from the thermostats below.
- **A zone outside the boiler on purpose** — a radiator left open, unscheduled, as the circuit's
  bypass, say. VT's settings cannot tell it from a forgotten tick, so the repair asks: **Fix**
  marks the ones you pick as outside the boiler on purpose, on their circuit. Such a zone gets
  the circuit's water and never asks for heat. It is no room, so it plays no part in "Gives no
  heat" or the rooms' checks. Its valve or relay, where the plugin can read it, counts as a
  way for the water in the low-flow alarm. So mark only a thermostat the circuit's water really
  flows through: an electric heater marked here could hide a real warning. A thermostat left
  unmarked is not looked at: with its radiator open and every room closed, the warning would be
  false. The circuit's form (**Outside the boiler on purpose**) shows and undoes the choice.

#### A circuit behind a mixing valve

Pick **Mixing valve run by the plugin** as the circuit's type where a motorised mixing valve
feeds the circuit — most often underfloor heating beside radiators fed straight from the boiler.
The plugin then works out the circuit's own water, drives the valve, and asks the boiler for
water warm enough for the valve to mix ([4.4](#44-the-water-temperature)). The circuit's pump
stays your installation's: the plugin does not switch it. One installation may have several such
circuits, up to four circuits in all; **Add circuit** is in the menu at the advanced level
([above](#410-circuits-and-zones)). On a relay (an on/off boiler) the plugin sets no water
temperature, so it cannot run a mixing valve: control stays off with that reason.

The form asks, besides the rooms and which of them have underfloor heating:

- **Highest water temperature** — required. The circuit's water and the valve never go above
  it. For a floor the form offers 45 °C, the limit for a mastic asphalt screed; cement and
  calcium-sulphate screeds allow 55 °C (DIN 18560-2 with EN 1264-4). Ask your installer which
  screed you have. Too high: a hot screed may crack and the floor may warp. Too low: the rooms
  stay cold in frost. Above 55 °C the form asks once to confirm, as for a floor without a mixer.
- **Its water follows** — **A curve of its own** (the default) or **A fixed temperature**.
  - **A fixed temperature** (20–70 °C): the same water whatever the weather. Too high: rooms too
    warm and, on a floor, a hot screed; too low: rooms cold.
  - **A curve of its own**: its slope (0.2–4.0) and shift (−15 to +15 °C) are set on the Smart
    Boiler page, as the main curve's — this form does not ask them. It starts from its rooms: a
    slope of 0.5 where all are underfloor, 1.2 otherwise, and no shift. It keeps that slope when
    you mark rooms as underfloor later ([above](#410-circuits-and-zones)). They work as the main
    curve's ([4.4](#44-the-water-temperature)), on the same outdoor temperature. Raise the slope
    slowly if the rooms stay cold in frost, the shift if they are cold in mild weather too. With
    0.5 and no shift the water is about 31 °C at 0 °C outside and 37.5 °C at −15 °C.
- **Excess of the boiler's water** — how much warmer the boiler's water is than the water after
  the valve: 0 to 20 K, first value 5 K ([4.4](#44-the-water-temperature)). The boiler's water is
  the circuit's water plus this.
- **Circuit flow sensor** — required: the mixed water's temperature, after the valve. Never the
  boiler's own flow sensor: the plugin would read the boiler's water as the mixed water, and the
  form refuses it. The valve's safety rests on this sensor (below).
- **Circuit return sensor** — optional: the floor's return, shown beside its mixed water (below);
  control does not use it.
- **How the valve is driven** — one of two:
  - **A controller that takes a target temperature** (the default): a mixing module or
    controller with its own loop, shown in Home Assistant as a `number`, an `input_number` or a
    `climate` entity. Pick it in **Controller's target temperature**. The plugin writes the
    circuit's water there, in the entity's own unit, within its limits and on its step. It writes
    a change of 0.5 °C or more, at most once a minute, and the same value again every 5 minutes.
    The controller runs the valve and keeps its own safety. The entity must take values up to the
    circuit's highest water temperature.
  - **A valve that takes a position** (0–100 %): a `valve` entity with a position, or a `number`
    in %. Pick it in **Valve position**. The plugin runs the valve itself on the mixed water: every
    30 seconds it opens the valve a little (5 % at most) or closes it (20 % at most), until the
    mixed water is within 0.5 °C of the circuit's water. The valve stays in use while the circuit
    claims the boiler's water, and closes once that claim has ended. While the boiler is told not
    to heat, the valve stays where it is. When a warmer group starts to call and the boiler's
    water rises at once, the plugin partly closes the valve in the same step
    ([4.4](#44-the-water-temperature)).
  - A three-point actuator on two switches (open, close) is not supported.
- **The floor's safety limiter is fitted** — asked where a room on the circuit has underfloor
  heating. The European standard EN 1264-4 requires every water-heated floor to have a safety
  limiter, independent of any control and working without power too. It must cut the floor's
  heat — most often a thermostat on the floor's supply that stops its pump. Boiler and floor
  makers (Buderus, Viessmann, Wolf, ESBE) require it too. **Control stays off until you confirm
  it is fitted.** The plugin's own safety does not replace it: if Home Assistant stops, or a
  valve sticks open, only the limiter protects the floor.

**The valve's safety.** For both kinds of drive:

- The mixed water above the circuit's highest water temperature by 2 °C for a minute: the plugin
  closes the valve — a position of 0 %, or the controller's lowest target (10 °C where the
  entity tells none). The alarm **Control: mixed water too hot** comes on. The valve opens again
  once the water is back at or below the highest water temperature.
- Still that hot 3 minutes after the close: the valve does not close. The plugin caps the
  boiler's water at the circuit's highest water temperature, so the radiators may get less, and
  the alarm **Control: mixing valve does not close, boiler water capped** comes on. Check the
  valve and its actuator.
- The mixed water's sensor lost — unavailable, unknown, not a number, out of range or not
  reported for too long (the boiler flow's age limit): the plugin closes the valve at once. The
  alarm **Control: mixed water's sensor lost** comes on.
- A circuit closed for safety asks nothing of the boiler. The boiler's control goes on for the
  other circuits.
- A controller whose **lowest temperature is above the circuit's highest water temperature**
  cannot be told to close: it takes no value at or below the highest. The plugin then holds the
  boiler's water at that highest value at once, without the 3 minutes' wait. It does so when the
  mixed water is too hot, and when the sensor is lost while the controller shows a target above
  the highest value, or has never shown one. The alarm **Control: mixing valve does not close,
  boiler water capped** comes on.
  - After too hot water, the hold ends when the water is at or below the highest value and the
    controller shows a target at or below it. A lost sensor does not end it, whatever the
    controller shows.
  - After a lost sensor, it ends once the controller shows a target at or below the highest
    value, or once the sensor is back and the water is at or below it.
  - The plugin still writes the controller's lowest value where the controller shows a higher
    target, never where it shows a lower one. So a close never opens the valve.
  - After a minute with the range wrong, while control is on, a repair issue names the
    controller. Fix its range, so that it takes values below the highest water temperature.
- A **valve that takes a position** gets 0 % at every safety close, whatever the plugin wrote last:
  somebody may have opened it since. The plugin sends 0 % again every minute while the close lasts.
  A valve on batteries gets more commands during such a fault, so they run down faster.
  - With the mixed water's sensor lost, the boiler's water may also be held at the circuit's
    highest water temperature, with the same alarm. This happens when the valve was open by
    the last command and the close has not gone out for 3 minutes. It also happens when the last position the valve reported is still above 5 % after
    3 minutes. The hold ends once the close is out and the valve reports 5 % or less, or once the
    sensor is back.
  - A close that failed is sent once the valve is available again, also where its circuit calls for
    nothing by then.
  - A valve somebody opens while its circuit calls for nothing stays as it is until the mixed water
    is too hot or its sensor is lost.

**When control lets go** — switched off, a hand-back for any reason, or Home Assistant stopping:
a controller gets back the target it had before control took it. It is never above the
circuit's highest water temperature, and inside the controller's range. A controller
whose lowest temperature is above that highest value gets its lowest value where it shows a
higher target, else nothing. A valve driven by position is left closed — the floor without heat
rather than too hot. Turn the floor's heating back on yourself, or switch control on again.
After a restart the plugin knows what it took, and hands it back. In the first minutes after a
start (the recognition period) nothing new is written. A write that fails is tried again at the
next step and shown in **Control state** (`drive_failed`); it never stops the boiler's control.

A controller or valve entity renamed in Home Assistant is followed, in the settings too, as
every other entity the settings name.

One case is not tried again: a valve the plugin no longer drives, whose hand-back failed, or
was never made. Its circuit, its entity or control left the settings, or the plugin was
removed, disabled or failed to set up for good. The plugin cannot reach it any more, so it
tells you with one repair issue for that entity (see the repair issues below), and writes
there no more. The notice stays until you confirm it. After a restart the plugin raises it again
only where it was lost, for example by a power cut before Home Assistant had saved it.

The controller then stays at the last temperature the plugin gave it, and a position valve
may stay part open with nothing regulating it. Set it by hand as the issue says. The issue goes
when you confirm it, or when a later setup takes the valve back. There is none where another
circuit drives that entity now with control on. Of a circuit's two drive entities, only the
one its drive uses counts.

Confirm the issue once you have set the valve. For a valve with its own controller, until then
the plugin keeps the temperature the controller had before control. If a circuit takes that
valve back later, this is the temperature it gives back when control ends, never above the
circuit's highest water temperature. A position valve has no such temperature.

**What you see.** **Control state** lists each such circuit in its attribute `mixing_circuits`:

- its water now;
- the mixed water;
- what the plugin last wrote (°C for a controller, % for a valve);
- what the entity shows;
- the drive's state (`regulating`, `idle`, `held`, `full_open`, `safety`, `recognition`,
  `no_value` or `off`);
- a safety close's cause (`too_hot`, `sensor_lost`);
- for a valve run by position, `rule`: what holds the valve now, the first that applies:
  - `step`: the boiler's water setpoint went up at once, and the valve is held at its new place for
    2 minutes;
  - `hot_water_limit`: the limit worked out from the boiler's water holds it;
  - `hot_water`: hot water heats, and the valve only closes;
  - `proportion`: the mixed water is far too warm, and the valve closes by a share of its position;
  - `reopening`: the valve opens faster than usual after a rise or hot water;
  - `loop`: the ordinary loop.

  `rule` shows only while the valve regulates; else it is empty. `hot_water` and `hot_water_limit`
  also show for up to 2 minutes after hot water has ended.

A circuit's water now is also a sensor of its own, **Mixed water setpoint, circuit N**, kept in
Home Assistant's history with the drive's state and a safety close's cause. The journal notes the
circuit's setpoint written (changes of 1 °C or more) and each safety close asked for
([4.12](#412-the-smart-boiler-page-and-cards)).

On the Smart Boiler page and in the VTherm Dashboard, each such circuit has:

- a tile on the Overview, **<circuit> — mixed water**, with its setpoint and its valve's state
  under it;
- its words under the installation's drawing — its setpoint and its valve's state in short words,
  such as **not driven**. The whole words show when you point at them, and in the list under a
  narrow drawing. The mixed water stands at the valve;
- its own chart in **The last 24 h**, under the boiler's water. The chart fills from the update
  on: the hours before it are not there. It shows:
  - the mixed water, its setpoint dashed, in the circuit's colour from the heating curve, and
    the times its valve was closed for safety shaded red;
  - a lane **<circuit>: valve** with the boiler's work — green while the plugin drives the
    valve, red while it is closed for safety.
- in **Boiler now**, its mixed water and setpoint as figures and its own curve in words (slope,
  shift and highest water, or its fixed water); the circuit straight from the boiler names the
  main curve's slope and shift;
- a row **<circuit>: mixed water** under **Status and alarms → Signals**: **Fine** while the
  plugin reads it, **Lost** when it is unavailable or the valve was closed for it, **Not known**
  before control has read it.

**Every circuit's supply and return** (I30). Whoever has the sensors can add them, for every
circuit. A circuit fed straight from the boiler shares the boiler's flow and return, unless you
pick its own — with several circuits behind a buffer or a separator, its water is not the
boiler's. Every other circuit has its own: its **Circuit flow sensor** and, where you pick one,
its **Circuit return sensor**.

Each circuit with its own sensors has a chart in **The last 24 h**: its supply (a mixing valve
the plugin runs: its mixed water) in its colour, its return in the return's blue, and that
valve's setpoint dashed. **Boiler now** shows its supply and return as figures under the circuit.
A straight circuit without its own shows none: its water is the boiler's, in the **Water** group.

For a circuit with its own sensors, the drawing shows its supply at its valve and its return
beside its return pipe, and on a narrow card names both under it.

The return is shown only: control never reads it.

A valve left closed all summer may stick: boiler makers move theirs briefly every day, and the
plugin does not yet. Move it by hand now and then, or let its controller do it.

#### A circuit the boiler mixes

Pick **Mixed through the boiler** where the boiler runs a second heating circuit itself, with its
own mixer, and that circuit's water can be set from outside. The plugin then sends two setpoints:
circuit 1's, as always, and the water of this circuit, apart from it. One circuit of this type is
allowed. Its form asks the circuit's water (**This circuit's water**), its highest water where it
feeds a floor, and whether it feeds a floor (**Underfloor loops without their own mixer**) — also
for floor rooms VT does not know. A
floor there needs a curve of its own or a fixed temperature, and its highest water, which caps
this circuit's setpoint. A floor still needs its own safety limiter.

Whether the boiler heats stays VT's decision, as for circuit 1: without it both circuits are off,
whichever room calls. The rooms only choose which circuit is enabled. While the boiler is to heat
and no known room calls, the circuits enabled last stay so, and the burner is not switched off and
on with the rooms' cycles. Switching on: first the setpoint, then the switch.

Which connection decides how it works:

- **ESPHome** — works where the boiler says it has a second circuit. The form asks the second
  circuit's number (`t_set_ch2`), its switch (`ch2_active`) and two sensors, **The boiler has a
  second circuit** (`ch2_present`) and **The second circuit is on** (`ch2_active`); the setpoint's
  read-back too, where the number does not show it itself. ESPHome sends the value only while the
  hub's own option `ch2_active` is on and the setpoint is above 0. A missing or silent second
  circuit never stops circuit 1.
  - The boiler says "no" for 2 minutes: circuit 2 alone is given back, or never taken.
  - The boiler says nothing, or its entities are away: circuit 2 waits. Nothing but its "off" is
    written. It goes on by itself once the boiler says it has the circuit, and the plugin tells
    you after 3 minutes.

  The boiler adds its own excess to this circuit's water. Where the circuit is not shown as active in time, or keeps another value than
  the plugin's, the plugin gives circuit 2 back alone; circuit 1 goes on.
- **EMS-ESP, where no control unit of the boiler runs the circuit** — through a mixing module the
  plugin can write to (an MM10, an IPM and the like). **A control unit of the boiler runs this
  circuit** must be answered: "Yes" keeps control off, and you enter the circuit as **Controlled by
  other automation**, because the control unit writes over the plugin's value. **Nobody has
  confirmed this on a real module yet.**
  - The module's set flow temperature is written and read back. The read-back is the module's
    own report (whole degrees, about once a minute). It says the module has the value, not that
    the water is so warm.
  - The pump (`pumpstatus`) is switched on only once the module shows the plugin's value. On an
    MM10 the pump's command carries the setpoint last reported. The question **The pump's
    command carries the setpoint** has a cautious answer: "Yes, or I don't know". "No" tries the
    pump at once after the module has shown the plugin's water, where a module shows no water
    while its pump is off. A 0 never counts as too warm.
  - Nobody tells the boiler what the module needs. So the plugin asks the boiler for the higher
    of circuit 1's water and this circuit's water plus its excess (the field, first value 5 K).
  - A read-back that is not the plugin's 2 minutes after a write gets one more write. The same
    again and circuit 2 is given back. No probe is made here.
  - Check before you switch control on that a setpoint of 0 stops heating on your boiler
    ([5.8](#58-ems-esp)).
- **Refused, with the reason in Control state:**
  - The OpenTherm Gateway, by the service and by MQTT. The firmware released so far puts the
    message's number, 8, in place of circuit 2's whole degrees, so 35 °C goes out as 8 °C.
  - With the repaired firmware too, a gateway without a thermostat sends it only once `AA=8` is
    typed into it (and `AA=3`). The plugin never writes that.
  - DIYLess: no way to set circuit 2 was found.
  - The boiler's own module and an entity you pick: not built.
  - A circuit the boiler's control unit runs, or one whose temperature cannot be set from
    outside: enter it as **Controlled by other automation**.

**When it is given back.** A failure of circuit 2 gives back circuit 2 alone; circuit 1 goes on.
The fault lasts until you switch control off and on, or save the settings. A hot-water draw
judges nothing.

- On ESPHome the lowest water is written, the switch is left on, and the release follows, as for
  circuit 1.
- On EMS-ESP nothing takes the circuit over. The plugin writes the lowest water, leaves the pump
  on and shows an error: the floor is not heated. Until the module's report confirms that value,
  the boiler's water stays at or below this circuit's highest water, so the radiators may get cooler
  water meanwhile. The lowest water is written three times at most.
  - The hand-back is done once the pump's own report says "on". If it does not, the pump is told
    once more, then you are told.
  - Where only the setpoint's entity is gone and the switch is there, a pump that needs the "No"
    answer is switched on before the hold is dropped. With "Yes", the repair tells you.
  - If the hand-back is not done, the repair **The circuit mixed by the boiler could not be
    handed back yet** stays until it is done or you confirm it. It is told with control off
    too, until the hand-back is done.
- If Home Assistant stops, circuit 2 follows circuit 1's rules for the same device: a value that
  lapses, lapses; one that is held stays until the device restarts. The floor's own limiter is
  then the protection.

What you see: the alarm **Control: circuit mixed by the boiler given back** and a repair issue
that names the circuit and the reason. **Control state** says the circuit's phase, its water and
what its device reports in `second_circuit`. The page draws it in its drawing, and in **Boiler
now** ([4.12](#412-the-smart-boiler-page-and-cards)).

### 4.11 Beside VT's zone algorithms

The plugin reads VT's zones and never changes their settings or algorithms, nor pauses their
learning.

The heating curve already raises the water temperature as it gets colder outside. Some zone
algorithms count the outdoor temperature as well, so the weather then acts twice:

- **TPI** (VT's time-proportional algorithm) adds `tpi_coef_ext` × (target − outdoor) to each
  zone's heating time. With the plugin's curve, colder weather brings both warmer water and longer
  heating times. The term is VT's setting, per zone; the plugin does not change it.
- **SmartPI** (checked in 0.6.7, 1.0.2, 1.1.3 and 1.2.1) learns an outdoor term of its own
  (`u_ff1` in 0.6.x; from 1.0 the holding power it learns), with the water the plugin sends. From
  SmartPI 1.0 the option **Hot-water heating** changes this (below).

How a zone behaves with both depends on its room and its algorithm; the plugin describes this and
gives no advice on TPI's settings.

#### SmartPI 1.0 and the water temperature

SmartPI 1.0 and later (checked in 1.0.2, 1.1.3 and 1.2.1) has a per-thermostat option,
**Hot-water heating**, for radiators or a heated floor fed with hot water. We recommend it, with a water
sensor, for every SmartPI room the plugin's curve feeds and whose water a sensor shows. In SmartPI's settings of the thermostat, tick
**Hot-water heating**; on its second screen, **Boiler / supply water**, tick **Use a
water-temperature sensor**. SmartPI wants the water before the room's own valve, the same for the
whole circuit. By the room's circuit:

| The room's circuit | **Water-temperature sensor** | **Emitter type** |
|---|---|---|
| Radiators, no mixing valve | the boiler's **Flow temperature** | radiators |
| Underfloor without its own mixing valve | the boiler's **Flow temperature** | a heated floor |
| A mixing valve with its own flow sensor | that circuit's **Circuit flow sensor** | as the circuit's emitters |
| Straight from the boiler, behind a buffer or a separator, with its own flow sensor (I30) | that circuit's **Circuit flow sensor** | as the circuit's emitters |
| A mixing valve without its own flow sensor | none: leave **Hot-water heating** off | — |

A circuit behind a mixing valve gets cooler water than the boiler's flow, so the boiler's reading
would make SmartPI give its rooms too little. Without a sensor of its own, no reading shows that
water: leave the option off in its rooms, and SmartPI works as before. To use the option there,
fit a sensor on the circuit's supply after the mixing valve (a pipe sensor through ESPHome or
Zigbee, say). Pick it both in SmartPI and in the plugin as the circuit's **Circuit flow
sensor**. The plugin then also sees the heat reaching that circuit.

Why: the plugin moves the water — along the curve as the outdoor temperature changes, and with
each new curve. With the sensor, SmartPI divides its command by what the radiator gives at the
measured water. With the sensor, it also learns the room at a fixed reference water temperature.
So a change of water does not look to it like a change in the room. A thermostat that has already
learned keeps what it learned: SmartPI converts it once.

Limits: SmartPI uses a general radiator model (75 °C for radiators and 45 °C for a floor as its
reference), not your radiators' own. The rest is left to its integral. While the water is very
cold it skips part of its learning, and while the sensor gives no value it pauses all of it.
Without a sensor, the option switches SmartPI's outdoor term off, as for a pure heating curve: the
plugin's own changes of the water then go unseen, so pick the sensor. SmartPI's changelog says the
option needs Home Assistant 2026.11 or later.

#### Gives no heat

With control set up, the binary sensor **Gives no heat** (`binary_sensor.boiler_gives_no_heat`
for an entry named "Boiler") is on while a room VT counts calls for heat and the boiler gives
none. A room whose valve VT regulates counts while the valve is open, also where its head says
idle, but not while the share VT gives it is 0; so the sensor may be on with `vt_not_calling`. It is off while the boiler does give heat, as far as the plugin drives it. While no room
calls, it is off: no room misses heat, and a zone algorithm can learn from the rest. Its attribute
`reason` says why it is on:

- **VT's central boiler does not call for heat** (`vt_not_calling`) — a room calls, but VT's
  helper is off: VT's thresholds are not reached, or both are 0;
- **The boiler heats hot water** (`hot_water`) — only with hot water priority;
- **The boiler reports a fault** (`boiler_fault`);
- **The outdoor cut-off holds central heating off** (`outdoor_cutoff`) — VT calls, but it is
  warmer outdoors than the threshold ([The outdoor cut-off](#the-outdoor-cut-off));
- **Least pause after heating: the boiler waits** (`least_pause`) — a room calls or asks, and
  **Least pause after heating** holds heating back
  ([The least pause after heating](#the-least-pause-after-heating));
- **Too few valves open** (`valves_too_closed`) and **A valve cannot be read: heating locked**
  (`valves_not_known`) — a room calls or asks, and the plugin holds heating back by **Start only
  with enough valves open** ([Start only with enough valves open](#start-only-with-enough-valves-open));
- **A room too small to heat alone waits for other rooms** (`small_rooms_wait`) — a room calls or asks,
  and only marked rooms are open, or the others too little
  ([Rooms too small to heat alone](#rooms-too-small-to-heat-alone));
- **The plugin cannot vouch for heat** (`handed_back`) — it handed the boiler back (an alarm, a
  lost boiler link), control is blocked, another controller has the boiler, or VT's decision is
  unknown;
- **The boiler pauses by itself, its pump stands** (`boiler_pause`) — only with the setting
  **Count the boiler's own pauses** on: the boiler waits before it lights again and its pump is
  off ([The boiler's own pauses](#the-boilers-own-pauses)). With the setting off, which is the
  default, this reason never comes up.

VT's activation delay does not turn it on: the delay is part of every start, like the time a
valve head takes to open, which a zone algorithm learns with the rest. **Heat call** still
names it (`activation_delay`). One exception: right after the outdoor cut-off, the limit of open
valves or the least pause held heat back, the sensor stays on through VT's delay, until heat comes.

It is unavailable while control is off: the plugin then does not drive the boiler and cannot
tell. It keeps its last value while the plugin waits for data (a boiler link stale for a
moment), and while Home Assistant starts (VT's helper may come up off for a moment then). After a
restart that value is unknown until the start is over. The plugin pauses no zone's learning
itself; use the sensor as follows.

- **SmartPI 1.0 and later:** pick the sensor in SmartPI's per-thermostat setting **Heating
  unavailable entity (optional)**, for each SmartPI thermostat (checked in SmartPI 1.0.2, 1.1.3
  and 1.2.1). While it is on, SmartPI holds its integral; once it is off, the integral stays held
  a little longer, for the radiator's dead time. SmartPI 1.2.1 treats short pauses in another way
  (below). SmartPI 1.1 and later go on learning meanwhile and count that no heat reached the room;
  SmartPI 1.0 stopped learning, and put a calibration's pulses off until the sensor was off. Only
  "on" counts, so "unavailable" lets it learn as usual.
  After a hand-back (`handed_back`) the integral stays held for as long as the hand-back lasts;
  SmartPI's other terms keep the room meanwhile.
- **Short pauses (SmartPI 1.2.1 and later):** in a room with **Hot-water heating** and its water
  sensor, SmartPI makes up for pauses shorter than 30 minutes, such as heating hot water. It
  measures for what part of the time there is heat, asks for more by that measure, up to four times
  as much, and does not hold its integral. A room may so go a little above its setpoint afterwards.
  Once the heat goes on without a pause, the extra ends. A pause of 30 minutes or more is treated as
  before, and so is every pause in a room without that option or its sensor. A short hand-back
  counts as a pause too, also where the boiler heats by itself meanwhile. SmartPI shows the measure
  as `water.heat_time_share` (1: nothing is added).
- **SmartPI's calibrations (1.0 and later):** SmartPI remembers when heat was missing, and starts
  no calibration pulse at hours when it was missing on one of the two days before. From SmartPI
  1.2 only a long gap counts: more than 30 minutes in a row, or more than a quarter of those
  hours; short gaps, such as heating hot water, no longer hold a calibration back. SmartPI 1.2
  asks for the sensor to be on only while no heat at all reaches the radiators. With the setting
  **Count the boiler's own pauses** off, the default, the plugin's sensor stays off while the
  plugin has the boiler heating, also while the burner pauses on its own between runs. With it on,
  the sensor is on in a pause where the pump stands too. A boiler that pauses often may then keep
  calibrations waiting ([The boiler's own pauses](#the-boilers-own-pauses)).
- **A valve held open for the pump (SmartPI 1.0 and later):** this is for **Keep the last valves open
  until the pump stops**. Pick the sensor **Valve held open** in SmartPI's per-thermostat setting
  **Disturbance entity (optional)**, for the rooms whose valves may be held. The held valve warms the
  room a little after SmartPI told it to stop. While the sensor is on, SmartPI learns nothing from
  that and goes on regulating. Only "on" counts
  ([Keep the last valves open until the pump stops](#keep-the-last-valves-open-until-the-pump-stops)).
- **SmartPI 0.6.x** has no such setting. An automation can switch its learning off while the
  sensor is on, and back on otherwise, with SmartPI's own action
  `vtherm_smartpi.set_smartpi_learning` (field `learning_enabled`; checked in SmartPI 0.6.7). Put
  your SmartPI thermostats in `entity_id`. `to: null` reacts to on and off, not to a change of
  reason. It also switches learning back on that you switched off yourself. **Remove this
  automation when you move to SmartPI 1.0 or later:** there, a pause by this action cancels a
  calibration in progress and refuses new ones, and from 1.1 the action is deprecated; pick the
  sensor in SmartPI's setting instead.

  ```yaml
  automation:
    - alias: "SmartPI learns only while the boiler gives heat"
      triggers:
        - trigger: state
          entity_id: binary_sensor.boiler_gives_no_heat
          to: null
        - trigger: homeassistant
          event: start
      actions:
        - action: vtherm_smartpi.set_smartpi_learning
          target:
            entity_id:
              - climate.your_smartpi_thermostat
          data:
            learning_enabled: "{{ not is_state('binary_sensor.boiler_gives_no_heat', 'on') }}"
  ```

- **Auto-TPI** (VT 10.6.5): VT already skips Auto-TPI's learning while its central boiler is off,
  in thermostats marked "used by the central boiler" — so "VT not calling" and its activation
  delay need nothing. From VT 14 the plugin's own holds (the outdoor cut-off, the limit of open
  valves) reach Auto-TPI too, as the plugin tells VT ([What is told to VT](#what-is-told-to-vt)).
  For hot water, a boiler fault or a hand-back VT offers no clean pause: its
  action `set_auto_tpi_mode` wipes what Auto-TPI learned by default and rewrites the thermostat's
  settings, so it is not a pause to automate.

**Without control.** In monitoring only the sensor does not exist, and with control off it is
unavailable: the plugin does not drive the boiler, and does not know whether VT's central boiler
calls. A template binary sensor of your own can stand in for it, from VT's binary sensor
**Central boiler** and your boiler's hot water and fault. In Home Assistant: Settings → Devices &
services → Helpers → Create helper → Template → Template a binary sensor, with this state, your
entities in place of the three examples:

```jinja
{% set vt = state_attr('binary_sensor.your_vt_central_boiler', 'central_boiler_manager') or {} %}
{% set calling = vt.get('nb_active_device_for_boiler', 0) | int(0) > 0 %}
{{ calling and (
     (is_state('binary_sensor.your_vt_central_boiler', 'off')
      and not vt.get('activation_scheduled', false))
     or is_state('binary_sensor.your_boiler_hot_water', 'on')
     or is_state('binary_sensor.your_boiler_fault', 'on')
     or (is_state('binary_sensor.your_boiler_flame', 'off')
         and is_state('binary_sensor.your_boiler_pump', 'off'))
   ) }}
```

It is on while a device VT counts calls for heat and VT's central boiler does not call (its
activation delay left out), the boiler heats hot water, or it reports a fault. Leave the
hot-water line out if your boiler heats the rooms and hot water together.

Pick it in SmartPI 1.0 or later as above. The attribute `central_boiler_manager` is VT's (checked
in VT 10.6.5, 12.0.0 and 12.1.1); the plugin does not read it.

The last two lines of the template are optional. They add the boiler's own pause: the burner and
the boiler's own pump both off, as the setting **Count the boiler's own pauses** does with
control. Use them only after reading [The boiler's own pauses](#the-boilers-own-pauses). The
template has none of the plugin's checks, neither the wait of one minute nor the check that the
pump's signal can be trusted. Where the pump's signal follows the flame, leave them out. In the
Template helper's additional options, set its **Delay on** to one minute, so that a start, when
both are off for a moment, does not show. The helper's delay also delays the other lines, and is
not VT's activation delay.

**When a sensor goes quiet.** VT puts a zone into its safety mode when it gets no new value from
the room or outdoor sensor for its safety delay, 60 minutes by default. This applies while the
zone wants at least half of the heating time. The zone then heats for only 10% of the time until a
new value arrives (VT's defaults). A healthy sensor that sends only changes can stay quiet that
long when the temperature is steady.

If a zone keeps going into safety mode for this reason, set a longer safety delay in that zone's
advanced settings in VT, or give VT the sensor's `last_seen` attribute, if it has one. With a
longer delay, a sensor that really failed is noticed later. `last_seen` helps a room thermometer
only: VT has no such field for the outdoor sensor.

The plugin does not change this setting. It keeps counting the zone's call for heat, does not rely
on its temperature, and lists it in the attribute `room_sensor_lost_zones` of **Control state**.

The plugin uses the same delay for every zone, safety mode or not. It uses it only to name a quiet
thermometer: once VT's last measurement is older than it, the long burn's **Why** names the room
with its age ([4.4](#44-the-water-temperature)), and the room still counts. A sensor that sends
only changes, in a room at a steady temperature, is named too; a longer delay, or `last_seen`,
avoids it.

**The warning about the outdoor sensor.** The outdoor sensor is usually one for all rooms. When it
goes silent, every room that wants much heat drops to the low share at once, and the house cools
with no other sign. So the plugin watches VT's outdoor clock (the time since VT last got a new
outdoor value) for each room over switches or valves. It raises the alarm **VT gets nothing new from
the outdoor sensor** (a warning) and a repair issue with it ([7.3](#73-zones)). It is information
only: control, the water and the boiler do not change.

The alarm comes in two cases:

- **Before VT cuts the heat.** The sensor is gone (unavailable, unknown or missing) for half of
  VT's safety delay, so 30 minutes by default, and a room still asks for at least VT's safety
  minimum. VT will cut that room at its next check.
- **After VT has cut it.** VT has cut a room, and the outdoor clock is past its delay. A room VT
  has already cut while the sensor has been gone for half the delay counts at once, and is named
  among the rooms VT has cut, also before its clock passes the delay. Where the
  sensor still reads, the plugin waits 1.5 times the delay instead, so that a healthy sensor behind
  an hourly weather service does not warn night after night.

On the tab **Status and alarms**, and in the widget **Boiler alarms** of the VTherm Dashboard, the
silent sensor and the rooms VT has cut so far stand right under the warning.

It goes at the latest with the sensor's next new value. Its attributes give the sensors, since
when they are silent and the rooms VT has cut so far. Rooms over climates are never judged, as VT
never puts them into safety mode. A room that is switched off does not count, nor one VT has turned
off for an open window.

What goes unwarned: a sensor that keeps its last value, such as one with a flat battery, is
told only after VT has cut the heat, at 1.5 times the delay. A healthy sensor that stays steady
for longer than that warns too, once VT has cut a room. With a safety rate of 0 in VT, the room is
off while cut, and the alarm stays on. After a restart of VT or of Home Assistant, with the sensor
still gone, the notice goes and comes back after half the delay. A delay shortened by VT's
`set_safety` service is not seen: the warning waits for the delay in the settings.

#### The boiler's own pauses

After a burn many boilers wait before they light again: from 2 to 60 minutes, often about 20.
VT still calls for heat meanwhile. On some boilers the pump stands for most of that wait, so no
warm water reaches the radiators. Other boilers keep the pump running then. By default **Gives no
heat** is off in such a pause, because the plugin has the boiler heating. The setting **Count the
boiler's own pauses** (advanced level, **Heating**, off by default) turns it on there, with the
reason `boiler_pause`. Only SmartPI 1.2.1 and later can make use of it.

**Set SmartPI first, room by room.** Turn the setting on only after this is done, in the settings
of each room's SmartPI:

1. SmartPI 1.2.1 or later.
2. **Hot-water heating** on.
3. Its water temperature sensor picked: the circuit's flow, as in
   [SmartPI 1.0 and the water temperature](#smartpi-10-and-the-water-temperature).
4. **Gives no heat** picked as **Heating unavailable entity (optional)**.

A room you want left out keeps SmartPI without this sensor. The plugin cannot see SmartPI's
settings and shows no repair about them. With an older SmartPI, or with no water sensor, SmartPI
holds its correction for as long as the sensor is on and a little after. Where the boiler pauses
often, such a room can stay colder than today.

**What it gives, and for whom.** SmartPI then knows of the pauses. It divides its command by the
share of the time with heat, up to four times the command, so the rooms get the missing heat
back. A room may go a little above its setpoint afterwards; that is SmartPI's doing. The setting
is for a boiler that waits after a burn with its pump standing, and whose radiators hang straight
on it. In our own simulation the gain was very small: the rooms' mean temperature moved by a few
hundredths of a degree, up or down, and the boiler's starts by at most one a day. The benefit rests
on SmartPI's author: his own simulation, and data from one house.

**Leave it off:**

- With a boiler whose pump never stops in the pause (a pump set to run all the time): there is
  nothing to gain, and the sensor stays off.
- With a buffer tank or a low-loss header: rooms can still get warm water while the boiler's own
  pump stands, so the sensor would say something untrue. The plugin cannot tell how your house is
  built; that is yours to judge.
- For a floor with its own pump, beside radiators straight from the boiler: its water moves while
  the boiler's pump stands. You may turn the setting on for the radiators, but leave the sensor out
  of the floor thermostats' SmartPI.
- If you use the automation for SmartPI 0.6.x above: it would stop learning at every pause. Remove
  it on moving to SmartPI 1.0 or later, as said there.

SmartPI's calibrations may wait: with many pauses SmartPI starts no calibration pulse at hours
that held a long gap, over 30 minutes in a row or over a quarter of the time, on one of the two
days before.

**When the sensor turns on.** All of these must hold at once:

- control heats (heating, or its fallback) and a room is known to call for heat;
- the burner is known to be off and so is the pump, for one minute in a row. The minute covers a
  start, when the burner and the pump are both off for a moment while the fan runs and the
  burner lights;
- hot water is known to be off: by its signal, or on a boiler that heats none;
- the pump's signal has earned trust (below).

A signal that is unavailable, stale or not picked counts as not known, never as off: the sensor
then turns off, and the minute begins again. **Heating active** is never read in the pump's place.
Where the sensor is already on for another reason (VT not calling, hot water, the outdoor cut-off,
a hand-back, a fault) and the pause follows, it stays on with only its reason changed, so SmartPI
does not see a gap. It turns off at the step that sees the burner or the pump on, or when no room
calls. Nothing written to the boiler changes, nothing in control reads the sensor, and no alarm
depends on it.

**Whether it works: `boiler_pauses`.** With the setting on, the sensor has the attribute
`boiler_pauses`. `waiting_for_pump` means: not yet, the pump was not seen running on after a burn.
The sensor then works as with the setting off. `counted` means the plugin trusts the pump's signal
and tells the pauses.

**Pump running** may be any binary sensor, so the plugin trusts it only after a test. After a burn
for heating with no hot water, it must see the signal on for 30 seconds in a row, with the burner
known off: the pump's run-on. It takes one such burn. A signal that follows the flame, or a plug's
limit set between the pump alone and the burner, goes off with the flame and never earns trust.
Neither does a signal stuck at off.

The trust is lost when the signal reads off for a minute while the burner heats the rooms. While hot
water is heated nothing is judged, nor for two minutes after it and until the signal has once gone
off, as a tank's pump may run on for minutes. Trust earned before stays then. The trust is kept in
memory only. Saving the setting reloads the plugin, so it always begins at `waiting_for_pump`, and so
does a restart of Home Assistant or a reload of the plugin.

**Where it stays at `waiting_for_pump`.** After a few burns for heating with no hot water, check
that **Pump running** is the boiler's own pump, and that it stays on at least 30 seconds after the
flame goes out. A signal that follows the flame, or a boiler with no run-on, never earns trust.
Then leave the setting off: it changes nothing.

**Pump running must be the boiler's own pump,** never a circuit's pump or a tank's. A circuit's
pump that also runs on after a burn would pass for the boiler's own.

**The setting is shown** at the advanced level, only where it can work: control set up, **Flame**
and **Pump running** picked, and a hot-water signal picked, or a boiler type that heats no hot
water. A setting stored as on stays shown, so that you can turn it off. "Restore advanced settings
to their defaults" turns it off.

**A boiler that reports no pump.** If the boiler's power can be measured, a metering plug on its
mains gives a pump signal. In Home Assistant: Settings → Devices & services → Helpers → Create
helper → Threshold Sensor. Pick the plug's power sensor as the **Input sensor** and set only the
**Upper limit**, with the **Hysteresis** at 0, its default. Pick the helper as **Pump running**.

To find the limit, look at the plug's power history in each state: everything standing still, the
pump alone, and the burner burning. Put the limit between the standing power and the pump's power
alone. This guide gives no value: it differs from boiler to boiler. The pitfalls:

- **The fan or the electronics draw power with the pump off:** the helper then shows the pump on,
  and the sensor comes late or never. That is the safe side.
- **A limit set too high** misses a pump that runs slowly: the sensor comes on too early, or trust
  is never earned. In doubt set it lower. Where the pump's least power is close to the standing
  power, this way does not work.
- **A plug that reports rarely** shows an old power. Use only one that reports each change of a
  few watts, or every 10 seconds or so.
- **Frost protection** and a pump exercised on a schedule run the pump with no call: no effect on
  this sensor, but the low-flow alarm may come if every valve is closed.
- **Another device on the same plug,** a circuit's pump say, spoils the reading.
- **Never switch the boiler off by the plug:** that would cut the pump's run-on and the frost
  protection. Lock the plug's switch.
- When the plug's power is unavailable or unknown, the helper is unknown and the pause ends.
- Once picked, the same signal is also read by the low-flow alarm, the drawing and the
  pressure's trend. A wrong limit is wrong in all of them.

### 4.12 The Smart Boiler page and cards

You see the plugin's data in two ways. Both show the same data, with the same parts:

- **The Smart Boiler page**, ready to use: the plugin adds it to Home Assistant's sidebar, with a fixed
  name and icon.
- **The plugin's cards** on a dashboard of your own: you pick the cards and their order, and give
  the dashboard its name and icon.

Use both, or only one. Hiding the page leaves the cards. Where VT's own VTherm Dashboard is
installed, the plugin shows there too, with nothing to set up
([In the VTherm Dashboard](#in-the-vtherm-dashboard)).

**What is where.** The plugin's own names follow Home Assistant's language; these are the English
ones.

| What | Where | Its name |
|---|---|---|
| The ready page | Home Assistant's sidebar | **Smart Boiler** |
| Show or hide the page, for every user | Settings → Devices & services → **Smart Boiler for Versatile Thermostat** → **Configure** → **General** | the setting **Smart Boiler page in the sidebar** |
| Reorder or hide items in your own sidebar | your profile (bottom of the sidebar) → **Change the order and hide items from the sidebar** → **Edit**; or press and hold the sidebar's header | Home Assistant's own, for each user |
| The cards | your dashboard → edit → **Add card** → search for "Boiler" | **Boiler: status**, **Boiler: schematic**, **Boiler: heating curve**, **Boiler: last 24 h**, **Boiler: burner modulation** |
| A dashboard of your own | Settings → Dashboards → **Add dashboard** | the name and icon you give it |
| The plugin in the VTherm Dashboard, where it is installed | the dashboard's Overview, its tab **Smart Boiler**, each thermostat, and its **Configuration** | see [In the VTherm Dashboard](#in-the-vtherm-dashboard) |

Everyone sees the page. Only an administrator can change anything on it, and every change asks
for confirmation first.

**The page in the sidebar.** The page has a fixed name and icon. The setting **Smart Boiler page in
the sidebar** (the plugin's settings, **General**; on by default) shows it or hides it, at once
and without reloading the plugin. Off, the page is gone, and its address no longer opens it,
but the cards stay. There is no setting for the name, the icon or the audience. The order of the
sidebar and what each person sees in it are Home Assistant's own (the table above). Home
Assistant's own **Dashboards** page (Settings → Dashboards) cannot list this page: it lists only the
dashboards you made, never a page an integration adds.

**The page's name in the sidebar** is **Smart Boiler** in every language: Home Assistant shows the
name an integration gives its page as it is, the same for every user. The page itself follows your
profile's language.

**Your own dashboard from the cards.** If you want another name, icon or place, build a
dashboard from the plugin's cards:

1. Open Settings → Dashboards, add a dashboard, and give it a name and an icon.
2. Open it, switch on editing and add a card. The card picker lists the plugin's cards under
   "Boiler" (the cards are listed below).
3. Add the cards you want, in the order you want, and save.

From then on, that dashboard's name, icon, order and who sees it are Home Assistant's own, in
Settings → Dashboards. You may take the plugin's own page out of the sidebar with the setting
above.

| Tab | What it shows |
|---|---|
| Overview | From the top: the status, the tiles, the installation, hot water, the heating curve, then the time range with the burner's modulation and the charts. Told in full below the table. |
| Burner | For the time range shown (below), one day or less: the burner's metrics, the short burns with the share under 3 minutes beside them, and the burns (heating, hot water, unknown). Also how long the complete heating burns lasted, the short ones marked. Told in full below the table. |
| Use | Gas per degree-day and the degree-days, the last 12 weeks' gas per degree-day, and the change against yesterday, cause by cause. A value not known says why. Told in full below the table. |
| Analyses | Three sub-tabs: the burner's heating starts, day by day over the last 4 weeks and by hour; the energy signature; and diagnostics: the interface's restarts, the boiler's failed ignitions and flame losses. Told in full below the table. |
| Journal | What the plugin decided and why, over the time range picked at its top — the last 24 h unless you pick another, at most the last 14 days (below). Told in full below the table. |
| Status and alarms | The boiler diagnosis, the boiler's outputs against what the house needs, the outdoor cut-off card, the open valves card, every alarm, the signals' health, the building values, and the minimum flow temperature for mild weather. Told in full below the table. |

**Use, in full.**

- Gas per degree-day and the degree-days: for each day, how many degrees colder than the heating
  threshold it was outside, added up over the last 7 days. The tile names the threshold now.
- The last 12 weeks' gas per degree-day. The weather evens out per degree of cold, so the weeks
  compare, and lower is better. Each week has its value from 14 degree-days, and its likely band
  from the house's own day-to-day scatter.
- The change against yesterday, cause by cause: **Weather**, **Hot water**, **Room targets** (the
  rooms' mean target temperature, set in VT, not the plugin's settings) and **The rest**.
- A value not known says why.

**Analyses, in full.**

The tab has three sub-tabs, picked in a row of buttons at its top: **Burner activity**,
**Energy** and **Diagnostics**. The page remembers your pick while it stays open. A sub-tab that
waits for data, or cannot read it, says so. In the VTherm Dashboard the row of buttons is not
drawn: the three sub-tabs are pages of the Smart Boiler tab's menu, each under its subject (see
"The tab Smart Boiler" below).

**Burner activity.** The burner's starts for heating, not for hot water. Today is not shown: a day
appears once it is over and the plugin has kept its summary.

- The sentence at the top gives the average starts a day over the last 7 days and the week
  before. Where both have an average, the outdoor temperature of both follows: the weather alone
  changes the number of starts.
- One bar for each of the last 28 days, the last 7 stronger. The dashed line is the average of all
  the whole days drawn.
- A day is **whole** when the plugin saw the burner for 90 % of it. An average takes whole days
  only and needs 4 of them; with fewer, the card says how many it has. A day with part of its
  data missing is a hatched bar, a day with no summary a hatched, empty column.
- Below the days, the average starts in each hour over the last 4 weeks. An hour needs 4 whole days
  with data for it. Many hours in a row with starts mean the boiler cycles.
- **Pointing** at a day or an hour shows its numbers in the line under the days. The line shows what
  you point at; where you point at nothing, what is held. Use the mouse, or the keyboard (Tab, then the arrow keys, Home and
  End). On a phone, tap, or slide a finger sideways: each bar passed is held. A click, tap, Enter
  or Space **holds** a day, and the hours then show that day instead of the average. The same
  again, or Escape, lets it go. The hours work the same, on their own.

**Energy.** The energy signature: each day's heating gas against its mean outdoor temperature.
Colder days take more gas. Where no gas meter is picked, the gas is estimated from the modulation
and the two gas rates, in the unit of the boiler's gas figures.

- **The result comes first**: how much less or more gas the house takes under control than
  without it at similar outdoor temperatures, with the likely range below. A difference shows only
  where the two ranges do not overlap; else it says there is no clear difference yet.
- The drawing shows the days the plugin only watched and the days under control apart, each group
  with its line where it has one. A hollow dot is a day in no line (a warm day, or one without
  heating gas). Under it, a small line per group: how much more gas a day takes for each degree
  colder.
- **No comparison yet** comes with its reason. Mostly wait for more days: each group needs 7
  heating days. A day without control comes only while control is off or not set up; a day under
  control, when the plugin controls the boiler for an hour or more. Or wait for other weather: the
  days must spread over 8 °C (14.4 °F). Where the gas does not follow the weather, check the gas
  meter, or the modulation and the gas rates.
- **Days left out**: a day is fitted only with the gas source it was measured with. After another
  gas meter or other gas settings, the older days are left out and the card says how many. They
  count again if you go back to the same source. The last 28 days are summarised again for the new
  source. A change made before the plugin marked its days with a source cannot be told apart.
- **An empty card** says what to pick and where: the flame signal, the gas source and the outdoor
  temperature. With an oil boiler there is nothing to compare.

**Diagnostics.** The card **The boiler and its interface** shows how often the boiler's interface
restarted, and how often the boiler failed to light or lost its flame. It informs only: no colour,
no alarm, and control does not use it. Where nothing is picked for it, it says what to pick and
where. What cannot be read now, or in the first moments after a start, shows as "Not known now",
never as "none".

- **Restarts**, where you picked a **restart indicator** ([12.3](#123-boiler-interface)) and control
  is set up: "Last 24 h: 1 · last 7 days: 3", "none", or "200 or more"; and the **Last restart**,
  where one is known. "Counted since {date}" shows while the count is under 7 days old, or the
  indicator cannot be read now. "Home Assistant was off for {h} h in this time; restarts then are
  not counted" shows where Home Assistant was off for more than an hour in all.
  - **What the count leaves out:** a restart while Home Assistant was off, a restart of the
    gateway's PIC chip alone (the indicator does not show it), and the time the plugin's entry was
    switched off while Home Assistant ran. A change that comes within 10 minutes
    of one already counted is the same restart.
  - **A healthy interface** restarts seldom: once in weeks, after an update or a power cut. A
    nightly restart that you set in the gateway counts too.
  - **What to look at** when it restarts often: the reason of the restart if the interface says
    it, its power supply, and the Wi-Fi.
- **Failed ignitions** and **Flame losses**, each where you picked the boiler's own count of them
  ([12.6](#126-faults-and-safety)), with or without control: the last 24 hours and 7 days, and under
  them "The boiler's own count: 12", the total the boiler reports.
  - They are the same figures the alarm **Unstable ignition** is judged by; the table of alarms in
    [7](#7-alarms-and-repair-issues) says from when it warns.
  - A restart of the gateway, which shows 0 for a moment, adds nothing.
  - "A 0 may also mean that the boiler does not count this" shows beside a 0: some boilers answer 0
    and never count.
  - "Counted since {date}" shows where the count was not yet known for the whole 7 days.

The assistants' status tool and the diagnostics give the same figures (`gateway_health`,
`ignition_health`).

**Journal, in full.**

The Journal shows:

- the plugin's starts and stops;
- control taking the boiler, handing it back, or keeping it through a settings save;
- at a stop, a hand-back sent but not confirmed yet, which the next start sends again;
- the heat call;
- each time the outdoor cut-off starts and stops holding central heating off, with the outdoor
  temperature, the threshold and why it stopped;
- each time the limit of open valves starts and stops holding heating back — too few valves open,
  or a valve that cannot be read — with the openings together, the sum needed and, at the end, how
  long it held. A hold whose cause changes is one hold: one more start with the new cause after 2
  minutes, and one end. Where a room too small to heat alone waits for other rooms, the journal tells it
  only after 30 minutes, and with no sums;
- each time a room's valve begins to be held open for the boiler's pump and when that ends, with the
  room and the reason;
- the water setpoint written (changes of 1 °C or more);
- a circuit's need;
- the water of a circuit behind a mixing valve while control drives it (its first value, then
  changes of 1 °C or more), and each time a safety close of its valve is asked for, with the cause;
- the hold of VT's "off" when its length changes;
- the alarms;
- each **Heat hot water now** request and how it ended;
- each reset of a measured building value and each undo, with the value it had and whether a
  person or an automation pressed; an administrator sees the person's name;
- a restart of the boiler's interface with how long control took to send its commands again;
- the settings saved, each field changed with its value before and after (the MQTT top topic and
  node only as "changed").

Each start and stop says why: Home Assistant started or stopping, a reload, a settings save, the
integration disabled or enabled again, or a new version. Where the plugin cannot tell, it says so.

Each alarm has an entry when it starts — with what it found, or else what the alarm watches. It has
another entry when its level or what it found changes while it stays on, and one when it ends:
cleared, the plugin stopped or the settings changed, with how long it lasted.

At a stop each alarm still on ends; after the start, one still on opens again as "still on after
the restart", counted from when it first came on. Entries an earlier version kept stay as they
were.

You see it as lanes that zoom by dragging across them, and as a list you can filter.

**Why:** an entry for a long burn, for rooms that keep calling or for frequent starts unfolds under
**Why**. It shows what the plugin saw at that moment:

- its figures;
- each room and how it stood (short and not warming, left out for a window, a target just raised
  and so on; a thermometer gone quiet, with how long ago VT measured it);
- the rule's values;
- for starts, each start with what started it.

**Show on the chart** moves the Overview's charts to that moment, within the last 24 hours; where
another time range is picked that does not hold it, the charts go back to the last 24 h. The
evidence is kept at the event only, on the newest 100 entries, and is in the diagnostics too.

**Status and alarms, in full.**

- The boiler diagnosis, each reason in plain words with its figures and the days each figure
  covers. Also the method the starts were judged by, why it is provisional, and the day monitoring
  began with the days read back from before it ([4.1](#41-monitoring-and-the-boiler-diagnosis)).
- The boiler's outputs against what the house needs.
- The card **Outdoor cut-off**, shown while the cut-off is on. It says whether it holds central
  heating off now, with its threshold, band, the outdoor value, where that comes from and since
  when.
- The card **Open valves**, shown where the limit of open valves is on. It says
  whether heating waits, is locked by a valve that cannot be read, is held by the outdoor cut-off
  or the least pause instead, or is not held. Where only valves held open for the pump would call, it
  says that heating waits until a room calls. It shows the openings together, the start and stop sums, how many
  valves cannot be read, and whether heating would start now if VT called. Where a room too small to heat
  alone waits for others, it says so and leaves the sums out. While the plugin does not know yet, just
  after a start or while the boiler gives no data, it says "Not known now."
- Every alarm, the active ones first, each opening its history. One that cannot be judged says why,
  and a trend says how many readings it has and needs. One that does not apply here — the
  hysteresis drift where the burns end with VT's call, or a circuit's water too hot where no
  circuit's own flow is measured — is folded apart as **not applicable**, with why.
- The signals' health.
- The building values with where they come from: the plugin measures them itself from the
  monitored days, and there is nothing to enter. While a value does not count yet, the page shows
  how far the measuring has got: the heating days against the 21 a value that counts needs, and
  the outdoor spread of those days against 8 K.
  - The heat loss, from 3 heating days, shows an early value with the chip "Early", its likely
    range and accuracy, and says that nothing uses it yet. Before that it shows "—" and
    "1 of 3 heating days for a first value; the plugin uses it from 21 days". Where the week was too mild or
    too even for a range under ±100 %, it says so.
  - The heating threshold shows 15 °C with the chip "Assumed". From 3 days it
    shows beside it where the days point ("so far about 16 °C, ±4 °C"). While the range is wide,
    it says that this rests mostly on what is usual for houses.
  - While a reset can be undone, the page shows "Reset: {date}" and the button **Undo the reset**
    beside **Reset**. Both buttons ask for confirmation and say what they cost; they work for an
    administrator only.
- The minimum flow temperature for mild weather with its evidence, or why it proposes nothing
  now ([12.12](#1212-boiler-water-temperature)):
  - "No change needed" where the coldest water seen often enough mostly gives long burns;
  - "Counting", with how many of the 20 burns a band has;
  - "No value to propose" where the boiler stops early at every water temperature seen often
    enough;
  - its estimate from the boiler's power, worded "if the curve just keeps the rooms warm with
    the valves open", with the outdoor temperature it was read at.
- Advice about "the curve", the lowest water and the long burns names whose water it speaks of
  (**Judged by the water of**, **Water of**) and uses only the hours when that group's water
  was given, as the history keeps it. History from before it was kept counts for the main curve
  where the house has no other group, and is left out otherwise. In a house with the main curve
  alone every text stays as it is. The alarm **Circuit water too hot** names its circuit
  (**Circuits too hot**).
- Whose water the boiler gives now, and what the boiler's own lowest water is while it holds one
  (**The boiler's own lowest water**).

**Overview, in full.**

**The status and the tiles.**

- The status with its reasons — while control may not run (**Not allowed**), what blocks it, each
  named, so you know what to fix — and whether **Control** is on. An administrator gets
  **Change in settings**, which opens the plugin's page in Home Assistant's settings, where control
  is switched. The status's flame is filled while the burner burns, outlined in the heating colour
  while the boiler is called for heat and the burner is not lit — also where the plugin does not
  see the burner — and grey otherwise.
- The status's title says **Calls the boiler for heat** where control passes a call on (with
  "fallback setpoint" while it uses its fallback): the command the plugin gives, not a sign that the
  boiler heats.
- The status's line under the title says what the burner does. It says **Called for heat — the
  burner is not lit right now**, **Called for heat — the plugin does not see the burner** or **The
  plugin does not see the burner** where no flame signal can be read.
- Where VT calls and the outdoor cut-off holds central heating off, the line says so, with the
  threshold and the outdoor temperature where it knows them ([The outdoor
  cut-off](#the-outdoor-cut-off)).
- Where the least pause holds heating while VT or a room calls, the line reads **Heating waits: the
  least pause after heating is not over yet**.
- Where the limit of open valves holds heating while VT or a room calls, the line says so too. It
  reads **Heating waits: openings together 30 %, 50 % needed to start**, or **Heating is locked: a
  valve cannot be read** (with the valves named where the alarm names them), or **Heating starts
  once the valve is open**. For marked rooms it reads **Heating waits: a room too small to heat alone
  waits for other rooms**. The alarm **Heating locked: a valve cannot be read** shows the same names
  in the VTherm Dashboard's alarm widget
  ([Start only with enough valves open](#start-only-with-enough-valves-open)).
- Tiles for the water setpoint, flow, return, outdoor, flame and how many rooms call, as the plugin
  counts them: each room once, named as the plugin names it. Two thermostats a parent thermostat
  drives are one room, under the parent's name.
- A circuit behind a mixing valve the plugin runs has a tile of its own: its mixed water, with its
  setpoint and the state of its valve.
- A circuit the boiler mixes shows its setpoint and what its device reports. Its phase is in
  words: **mixed by the boiler · setpoint …**, **waiting until its device takes the setpoint**,
  **on**, **off: no heat for this circuit now**, **its device is out of reach**, **being given
  back** or **given back**.
- **Whose water the boiler gives**, in a house where any circuit has water of its own:
  - **Boiler water set by: …** with the circuits or **main curve** and the rooms calling now on
    that water.
  - **the water is held after the last call from: …** while no room calls but the hold runs.
  - **No call sets the boiler's water now; it waits** where nobody calls.
  - **The boiler heats only the circuit it mixes itself: …** with its setpoint, where only the rooms
    of that circuit call. The other circuits are off then, the tile with the water setpoint shows
    that circuit's, and `water_basis` is `nobody`: it tells of the other circuits' water.
  - **VT gives no data for: …** for the rooms of which VT says nothing.
  - The words tell calling and held apart, never by colour alone. Control state has the same in
    `water_basis` (`calling`, `held` or `nobody`), `water_groups`, `water_rooms` and
    `water_unknown_rooms`.
- While the boiler holds a lowest water of its own, or the plugin tests it, the status says so
  (**The boiler does not go below its own lowest water, … ; control asks for cooler water and goes
  on**, [6.2](#62-changes-seen-from-outside)).
- While Versatile Thermostat has handed no room over, the tile says to reload it once.
- An administrator also gets a link to Versatile Thermostat's page, where the rooms are.

**The drawing.**

- The installation drawn from the settings and from the boiler signals you picked.
- The water is drawn heated only while the burner burns for heating (the flame on, hot water apart):
  a call for heat alone does not heat it.
- With no pump signal picked, the water is drawn moving while the burner burns for heating or for
  hot water. It moves to the heating side while the burner burns for heating, and to the tank
  while it heats hot water. The boiler's pump turns green.
- Where the plugin cannot tell heating from hot water (**burning · heating or hot water not
  reported**), nothing is drawn moving.
- A boiler with a tank also has a three-way valve and the tank's loop in the drawing, and the
  valve's port on that side turns green.
- A combi has no three-way valve: while it heats hot water its tap is drawn moving, and while it
  heats its heating side moves, its pump green in both.
- The drawing stops as the flame goes out, even if the boiler's pump runs on.
- While the outdoor cut-off holds central heating off, the boiler in the drawing says **VT calls ·
  held off, warm outdoors**.
- While the least pause holds heating, the boiler in the drawing says **heating waits · the least
  pause after heating**.
- While the limit of open valves holds heating, the boiler in the drawing says **heating waits ·
  too few valves open**, **heating locked · a valve cannot be read** or **heating starts once the
  valve is open**. For marked rooms it says **heating waits · a small room waits for others**.
- Where no room calls but a valve held open for the pump, the boiler in the drawing says **only
  valves held open for the pump would call**.
- While the boiler heats hot water, the circuits stay still and grey, because the water goes to the
  tank: the boiler gives hot water priority, which is not a fault.
- With a **Pump running** signal picked, the water is drawn as the signal says, also after a burn
  where the plugin knows which way the boiler sends the water. A boiler with a tank and no
  hot-water signal does not tell it, so nothing moves there. While the signal is off or not known,
  no water is drawn moving.
- Water goes into a circuit only where a room device in it is open, as the plugin counts the rooms
  (**Calling for heat**). The boiler's own pipes move only as far as the last circuit the water
  goes into. Where no room the plugin counts calls, and every circuit is known closed, no pipe
  moves and only the pump's green mark shows that it runs. A circuit is known closed where the
  plugin closed its mixing valve for safety, or where the rooms are known and none of its rooms
  calls.
- Water also goes into a circuit where a valve is held open for the pump, as it does flow there. That
  circuit is not drawn as heated.
- Where the plugin does not see a circuit's rooms, the boiler's own pipes still move while it
  burns for heating, as far as the last circuit of the installation. That is so with **Monitoring
  only**, with a room not known, and while only a room split between two circuits calls.
- The water of a room's valve that is still closing is not drawn.
- The plugin counts rooms only under control. So with control off (**Monitoring only**) a circuit
  reads that the plugin does not see its rooms wherever the burner may heat, and **takes no heat**
  where the burner is known to be off.
- Each circuit says what it does:
  - **takes heat** (heated, and a room in it is open);
  - **circulates, not heated now** (the pump runs, the burner is not lit, a room is open);
  - **held open for the pump** (no room in it calls; a valve there is kept open until the pump stops);
  - **circulates, no room the plugin sees takes heat** (shown while the pump runs: the water goes
    round, no room in it calls);
  - **no room the plugin sees takes heat** (shown while the pump is off or not known);
  - **takes no heat** (hot water is heated, or the burner is known to be off);
  - **the plugin does not see whether this circuit takes heat** or **the plugin does not see this
    circuit's rooms now**, where a signal or the rooms are not known.
- The boiler itself says **burning · heating**, **burning · no room calls**, **burning · hot
  water**, **called · the burner is not lit**, **idle · the pump runs**, **hot water · the burner
  is not lit**, **burning · heating or hot water not reported**.
  Where it cannot see the burner, it says **the plugin does not see the burner**.
  - **burning · no room calls** is said while the burner heats and the plugin knows that no room
    calls: **Calling for heat** is 0, no room is unknown, and VT's central boiler helper is off. It
    is said only for now, not for a past moment. With no helper picked, or one that is not
    available, the boiler says **burning · heating**, because a room the plugin does not see might
    call.
    - During the hold after VT's "off" ([4.3](#43-when-heating-goes-on-and-off)) the Overview's
      status says why the burner still burns: `vt_off_held`, "VT's central boiler stopped asking
      for heat: heating goes on for the hold of its "off"".
  - **idle · the pump runs** is said while the burner is not lit, the boiler is not called and
    the pump signal is on. While the outdoor cut-off holds heating off, its own words stand
    instead. A pump may run for other reasons too, such as frost protection, so the words do not say
    why.
- For a past moment the drawing uses what was recorded: the circuits that were calling and, for a
  circuit that feeds both radiators and a floor, which kind of room called. History from before the
  plugin recorded this shows the circuit's supply only, not which branch.
- A circuit that feeds both radiators and underfloor rooms splits below its pump into two branches,
  a radiator and a floor loop apart, each named under it in a wide card.
- The circuit, or its floor rooms, whose water the boiler gives now is marked **in use now**, in
  words: **calling** apart from **held after the last call**. Nothing is marked where nobody
  calls, for a past moment, or where Control state cannot be read.
- In a narrow card the circuits are listed by name below the drawing.
- A circuit you left without a name shows as its number and how it takes its water, such as
  **Circuit 1 · straight from the boiler**.
- Where the boiler heats hot water, the **Hot water** tile ([4.8](#48-hot-water)).

![The Smart Boiler page: the status, the tiles and the installation drawn from the settings](../../images/overview-en.png)

**The modulation.**

- The burner's modulation:
  - its value now — **Burner off** while the flame signal says the burner is off, not 0 %;
  - the highest and the mean while burning over the time range shown, the mean weighted by time and
    counting only the time the flame was on;
  - for a time range in the past, the big number is that mean, named so, with only the highest
    beside it;
  - below them, that time range on a 0–100 % chart, its highest point marked.
- The modulation line breaks while the burner is off, so a boiler that reports 0 % when off shows no
  dive to 0.
- Without a flame signal the line shows the values as reported, and the mean is not known.
- Without the modulation signal the card says where to map it: the plugin's settings, **Heating**,
  **Modulation**.

**The heating curve and the VT thresholds.**

- The heating curve with "where we are", the last 7 days' decisions and a preview of changes to its
  slope and shift. It is drawn as an ordinary chart:
  - the outdoor temperature rises to the right and the water upwards, so the curve falls to the
    right (some boiler controllers draw it the other way round);
  - a mark beyond the chart's ends widens the axis, up to ±40 °C. The cold end starts at −20 °C or
    colder, set by the design frost, and the warm end at +20 °C, while the curve's lines end at
    +20 °C;
  - its lines mark the lowest water and the highest the installation lets through: the lowest of
    the circuit's maximum (70 °C where it has none), the boiler's own and control's.
- Where no lowest water is entered — a standard boiler, or one stored as not condensing before the
  question — the page shows "—". It asks for the value from the boiler's manual, never the
  20 °C that only stands in while control waits.
- With control off, the curve card shows where the curve is now: at the outdoor temperature it
  would use now, a read-only value (the attribute `curve_outdoor_now` of **Control state**). It
  also shows, as its own mark, the boiler's own water now. The dots of the last 7 days are the
  boiler's own water against the outdoor temperature, by the hour.
- Below the chart, a panel changes what the page may change: the slope and the shift, and at the
  advanced level the ramp and the decision interval. Each has one control, with a short text on
  what it does and what it risks. The slope and the shift are drawn on the chart, before and
  after — dashed the saved curve, solid the new one — until you save. You can also drag the blue
  point at the hardest frost, or use the up and down arrow keys, to change the slope.
- A circuit may be on a curve of its own: behind a mixing valve the plugin runs, fed straight,
  run by other automation, behind a fixed valve, or the boiler's second circuit. Floor rooms may
  be on a curve of their own too. Then first pick the curve to change, **Main** or the circuit's
  name (a floor's as **<circuit>: underfloor**). Its slope and shift change that curve, drawn
  solid in its colour over its saved dashed line. One save stores every curve changed. The card
  draws every group's curve and marks the one in use now. The main curve is drawn only where
  "main" is among the groups that set the water.

![The heating curve with where it stands now and the floor's own curve](../../images/curve-en.png)

- The **VT thresholds** tile shows VT's two thresholds, if you picked them in **Link with Versatile
  Thermostat**, with their units. An administrator changes them there, through Home Assistant's own
  `number.set_value`. Under them the tile lists the rooms that cannot start the boiler alone and
  waited for it, the others folded under **Show all**
  ([4.3](#43-when-heating-goes-on-and-off)). A threshold of 0 shows as off.
- Where Zone Boiler Demand decides, the tile is **Zone Boiler Demand** instead: its answer, why,
  the power its zones ask for against the power that starts the boiler, and VT's power
  threshold; VT's device threshold only as a reserve ([4.3](#43-when-heating-goes-on-and-off)).
- With a device threshold of 1, a single valve held slightly open at its setpoint keeps the boiler
  running.

**The charts.**

- The time range shown — the last 24 h unless you pick another (below) — from the recorder, as
  up to three charts on one time axis, each only where its entities are picked. A circuit with
  water of its own adds a chart (below).
- The boiler's water: the flow as a band from its lowest to its highest in each short stretch of
  time, with its mean as a line; the return; the setpoint, dashed; and the times the boiler heated
  hot water, shaded.
- Hot water, where picked: the tank and its setpoint, dashed.
- The boiler's work: when VT asked for heat (the helper its central boiler switches), the flame,
  central heating and hot water — one lane each, where its entity is picked, with its state at the
  moment marked.
- A circuit with water of its own — behind a mixing valve the plugin runs, or with a sensor of its
  own — has a chart of its own, **its name: its water**, after the boiler's water. It shows its
  supply and return from its own sensors and, for a mixing valve the plugin runs, its setpoint,
  with the stretches its valve was closed for safety shaded.
- The mixing valve has one more lane in the boiler's work, **its name: valve**, where its setpoint
  entity is picked.

![The last 24 h: the boiler's water, each circuit's water, hot water and the boiler's work](../../images/chart-en.png)

- The temperature axes fit the values shown.
- One line marks the moment on every chart, its time above them; each legend entry shows its value
  then, and a tap on it hides its line or shows it again while the page is open.
- Pick or play any moment, and the tiles, the schematic, the curve and the modulation show it —
  the modulation with a mark at that time and the value then.

**Burner, in full.**

**One day or less.**

- A burn cut by the start or the end of the time shown, or by a gap in the boiler's record such as a
  restart of Home Assistant, has no true length. So it is left out of the lengths shown, as on the
  tiles, and how many were, and why, is said there.

**Several days.**

- Over several days: the burner's metrics for the whole range, then bars day by day — the heating
  starts, the short burns and the mean burn — and a day picked shows its burns.

![The Burner tab: the burner's tiles, its burns on a timeline and how long they lasted](../../images/burner-en.png)

**The time range.** On the Overview, under the installation and the heating curve, and at the top
of the Burner tab, buttons pick what time the page shows. On the Overview they stand just above the
**Burner modulation** card and the charts, which all follow the range. The buttons are **Last 24 h**
(the default), **Today**, **Yesterday**, **7 days** and **Choose days** — a day or several days,
from–to, picked from lists of the last 8 days.

Both tabs show the same range: pick it on one, and the other follows. The page keeps it while it is
open; reloaded, it starts again from the last 24 h. While the range ends now, **Updates as it
goes** shows beside the buttons, and the page goes on with the clock; a range in the past stays as
it was read. The days are Home Assistant's own days, from midnight to midnight in its time zone.

The Journal has the same buttons at its top, with **14 days** besides and days of your own two
weeks back, as only the journal keeps that much. Its range is its own: picking one there leaves
the Overview and the Burner tab as they were.

- **On the Overview**, the charts and the **Burner modulation** card follow the range: their
  titles say it, the highest and the mean are those of the range, and you pick or play any moment
  of it. Over several days the time axis shows the days, and a moment shows with its day. A range
  in the past, such as yesterday, has no value now: there the modulation card's big number is the
  range's mean while burning, named so, with the highest beside it.
- **On the Burner tab**, for one day or less — the last 24 h, today, yesterday or one day of your
  own — the tiles and the burns are those of that time. For the last 24 h they are the plugin's
  sensors, as before. For another range the plugin works them out with the monitor's own rules.
  - Over several days the tab shows the tiles for the whole range first, worked out the same way.
    They are the starts per hour and the burner hours over all of it, the typical burn and the
    shares of all its heating burns. Then come bars day by day: the heating starts, the short burns
    and the mean burn (the burn time over the starts).
  - Past days come from the plugin's daily summaries, today so far from its burns, drawn fainter.
    A day without bars has no summary: the plugin kept none of it, for example because it was not
    running that day. Pick a day under the bars to see its burns.
  - A line under the tiles says what they count: the tiles count heating burns only. The typical
    and short burns count complete ones only, because a burn cut by the start or the end of the
    time shown has no true length. The same holds for a burn cut by a gap in the boiler's record,
    such as a restart of Home Assistant. The line gives the heating starts, the complete heating
    burns, and the burns on the timeline, of every kind, with how many of them began before the
    time shown. So the tiles may count 1 complete burn while the timeline shows 3.
  - The typical burn is the median: the middle burn, or with an even count the mean of the two
    middle ones. With fewer than 5 complete heating burns, the typical burn and the short burns say
    **too few full burns to judge** and how many there are, not a figure: a single burn would read
    100 %. The sensors keep their values.
  - The condensing line, on the Burner tab and on the Overview's return tile, is the one for your
    fuel: 55 °C for natural gas, 51 °C for LPG, 47 °C for oil.

**Why 8 days.** The plugin keeps its own copy of the boiler's history for 8 days. Within it, the
burns of any time can be worked out with the same rules as the last 24 h. Older days are kept only
as daily summaries — the counts, not the single burns — so a range of your own reaches 8 days
back. The Overview reads Home Assistant's recorder, which keeps 10 days by default, so the same
8 days hold there.

**Cards keep the last 24 h.** The cards on a dashboard of your own have no range buttons: **Boiler:
last 24 h** and **Boiler: burner modulation** always show the last 24 h.

**Changes from the page.** An administrator, after confirming:

- saves the heating curve's slope and shift, and at the advanced level the ramp and the decision
  interval, **through the plugin's own settings**. Every check the settings make applies, a refusal
  shows their own error text, the plugin reloads as after any settings save, and the journal notes
  it. A save the settings would stop for (a confirmation, another section) is not made from the
  page: finish it in the settings;
- changes VT's two thresholds with Home Assistant's own `number.set_value`, as a dashboard card
  would; the plugin writes nothing there;
- forgets a measured building value with the plugin's own reset buttons, and undoes that
  ([4.1](#41-monitoring-and-the-boiler-diagnosis)): it is fitted again from the days that start
  after that. Only an administrator may do either;
  the page asks first, and says what it costs;
- uses your own hot-water entities on the **Hot water** tile — the setpoint and the on/off —
  through Home Assistant's own actions, and makes a **Heat hot water now** request, which writes
  nothing to the boiler ([4.8](#heat-now)).

Control is not switched from the page: it is switched in the plugin's settings (**Control mode**,
**Control on**), where the page leads an administrator.

**What it shows, and what not.** The page shows only what the plugin and Home Assistant already
know. The curve's points, the burns, the weeks, the signature and the journal come from the
plugin, not from a second copy of its rules. The page reads nothing of VT: it has no list of
rooms, and no thermostat's temperature or target; those are on VT's own page — the names of the
rooms calling come from the plugin. A value whose entity is not picked in the settings is not
shown. An unknown value is a gap, never the last one carried on.

The Overview's charts and modulation, over the time range picked, and the curve's last 7 days come
from Home Assistant's recorder (10 days by default). The page follows your profile's language
(English and Polish; other languages show English; its name, Smart Boiler, is the same in every
language) and the light or dark theme, and it works on a phone.

Times follow your profile's time zone and its time format — 12 hours with AM/PM ("8:00 PM"), 24
hours ("20:00"), or your language's or your browser's way — as Home Assistant's own pages do. The
days the plugin counts, and the starts by day and by hour, are days in Home Assistant's time zone;
where your profile's zone differs, the **Burner activity** sub-tab of **Analyses** says so.

**Cards.** The overview's parts are also cards for your own dashboards: **Boiler: status**,
**Boiler: schematic**, **Boiler: heating curve**, **Boiler: last 24 h** and **Boiler: burner
modulation** (where to find them: the table at the start of this section). They have no settings:
each finds the plugin by itself, and the same rules apply to changes. They are there while the
plugin runs, whether the page is in the sidebar or not.

After an update, reload the browser page if a card still shows the old version. A Smart Boiler page
left open over an update says so itself, once Home Assistant is back: **Smart Boiler has been
updated: this page is still the old version.**, with **Reload**.

The plugin's answer may lack a part the page needs — for example where the page and the plugin are
of different versions. The tab or card then says **the answer is incomplete: the page and the
plugin may be of different versions; reload the page** instead of failing to draw.

#### In the VTherm Dashboard

The **VTherm Dashboard** is Versatile Thermostat's own dashboard, an integration of its own.
Since VT 11 it is the place where VT is set up and watched, plugins included. Where it is
installed, the plugin shows there too. You set nothing: the plugin finds the dashboard by itself.
If you install the dashboard later, the plugin joins it as soon as the dashboard is set up, with
no reload of the plugin; if the dashboard was open in your browser, reload that browser page.
Without the dashboard, nothing changes. The plugin is made for the dashboard's versions from
0.3.0 up to 1.0 (not 1.0 itself). The dashboard 0.5 is for VT 13. With VT 12 or older, keep the
dashboard 0.4: the 0.5 shows VT's settings read-only there. The plugin's own page and settings
do not depend on this.

**On the dashboard's Overview**, in this order:

- **Boiler: alarms and warnings**, first and the whole width.
  - At the top, a summary: how many alarms and warnings are on, or **Everything works as it
    should** in green when nothing is on, needs a look or is unknown.
  - With no alarm or warning on, the summary says where to look: each check point that needs a
    look, with what it found, else each check point that cannot be checked now.
  - Below the summary, the alarms on now, alarms above warnings. **Why?** beside each unfolds what
    the alarm watches, why it is on, what it found, its limit, since when, and the evidence the
    plugin kept. Alarms that cannot be judged now are named under them; one whose feature is off —
    for example because no room tells whether its valve or relay is open — is not.
  - Then six check points: **Boiler link**, **Signals**, **Boiler fault**, **Water pressure**,
    **Control** and **Boiler diagnosis**. When the diagnosis says the boiler is worth a look, it
    names the problems it found, such as frequent starts. **Control** needs a look when an alarm of
    its own is on, when a blocker keeps it from running, or when it has given the boiler back, not
    when you switched it off. A check point the plugin cannot judge shows **Not known**, never
    "fine", and so does **Control** while Home Assistant starts.

  The widget reads the plugin's own alarms; it adds none.

  ![The VTherm Dashboard: the boiler's alarms and warnings with its check points](../../images/dashboard-alarms-en.png)
- **Boiler now**, after VT's own central-boiler widget, the whole width. On the left is the same
  drawing of the installation as on the Smart Boiler page, drawn larger so its words read, with its
  legend. Beside it stands what the boiler does now, in groups, each value only where the plugin
  has it:
  - **Boiler**: what the burner does, in the words of the Overview: burning, called for heat with
    the burner not lit, or not seen by the plugin. The group also holds a line "Control: …" with
    the state of control, the burner's modulation, the curve's water now, and a line with the
    alarms and warnings. In the "Control: …" line, **Calls the boiler for heat** is shown where
    control passes a call on: it is the command, not a sign of heat. Where rooms
    call, the boiler is not called and the burner does not show a flame, the group's first line
    says why, as the Overview does. VT's boiler does not call, or waits its delay. The boiler has a
    fault. The outdoor cut-off or the least pause holds heating. Too few valves are open. A valve
    cannot be read or is still opening. Only valves held for the pump would call.
    - While control runs, **Setpoint sent to the boiler** stands beside **Curve water now**: the
      value control last sent.
    - Where the two differ by half a degree Celsius or more, a line below says why, if the plugin
      knows it. The setpoint may be moving to its target step by step; the line then gives the
      target and the ramp's pace. Or heating is off now, a circuit needs other water, or a
      circuit's maximum holds the setpoint;
  - **Water**: the flow and the return, the water pressure, hot water;
  - **Outdoor and rooms**: the outdoor temperature, and how many rooms call of how many there are
    (each room once);
  - **Circuits**: each circuit by its name, or by its number where it has no name. Each circuit
    shows how it is fed, what it does now in the drawing's words (**takes heat** only while the
    burner burns for heating and a room in it is open), and its rooms, those calling marked.
    - A circuit behind a mixing valve the plugin runs shows its mixed water and setpoint as
      figures and its own curve in words.
    - In a house where any group has water of its own, each circuit tells its real choice: the
      main curve, a curve of its own or a fixed temperature. This holds also for a circuit
      straight from the boiler, a fixed valve's and one run by other automation. Beside it is the
      water of the floor rooms that share the circuit, where they have their own.
    - The circuit, or its floor rooms, whose water the boiler gives now is marked, **calling**
      apart from **held**. It is shown in words and not by colour alone. Nothing is marked where
      nobody calls. A house with the main curve alone looks as before.
    - A circuit the boiler mixes shows its setpoint and what its device reports.

  On a phone the groups go under the drawing.

  ![The VTherm Dashboard: the boiler now, with its drawing and each circuit](../../images/dashboard-boiler-now-en.png)
- **Heating curve**, the whole width, after **Boiler now**: the same as the card **Boiler: heating
  curve**. It shows where the boiler is on the curve, each circuit's water, the chart and the
  curve's settings. It only shows: there is no **Preview changes**, no slider and no link to the
  settings. Change the curve on the Smart Boiler page, in the dashboard's tab **Smart Boiler** or
  in the card. The widget is there only where control sets the water temperature. It also hides if
  you disable the entity **Curve water now**.
- **The last 24 h**, the whole width: the same charts as on the Overview of the Smart Boiler page,
  with its scrubber and play. At its bottom, under the day's charts, is the **Burner modulation**
  card. It follows the moment you pick or play on the charts, as on the page. It is there only
  where a modulation signal is picked in the plugin's settings (**Heating**, **Modulation**).
  Without that signal the widget shows the charts alone.

**The tab Smart Boiler** in the dashboard's top bar has the Smart Boiler page's tabs as its pages.
They are in a menu on the left, divided by headings by subject: **Overview** with its time range, then
**Burner** (**Burner**, **Burner activity**), **Energy** (**Use**, **Energy signature**),
**Diagnostics** (**Diagnostics**, **Journal**, **Status and alarms**) and, last,
**Configuration** (**Settings**). Overview has no heading. The headings are always open. On a phone a button
at the top opens the menu. The page's tab **Analyses** is no entry of its own there: its three
sub-tabs are pages under their subjects, and the row of buttons is not drawn. On the Smart Boiler
page itself nothing changes.

The pages are the page's own views, without the page's header. The
Overview and the Burner page share one time range, as on the page; the Journal has its own. The
Journal has no **Show on the chart** there. The tab stands before the dashboard's **VT add-ons**. An administrator saves the heating curve and forgets a building value there
as on the page, after confirming.

**On each VT thermostat's overview**, the widget **This room and the boiler** shows:

- whether the room calls for heat now (for a room whose valve VT regulates, an open valve counts,
  also where its head says idle, but not at a share of 0). For a room whose valve the plugin only keeps
  open it says **No, held open for the pump**;
- that VT's central boiler counts it;
- its circuit;
- whether it needs heat most in its circuit;
- how far it is below or above its setpoint;
- its window: open, closed, or closed while the room warms back;
- in a house where any group has water of its own, three lines. They are left out where the
  plugin is older or the house has the main curve alone:
  - **Water for this room**: the main curve, a curve of its own or a fixed temperature. For floor
    rooms that share a circuit: **Underfloor: a curve of its own** or **Underfloor: a fixed
    temperature**.
  - **The boiler's water now**, in one of five lines:
    - **Set for the rooms with this water**
    - **Still held for the rooms with this water, after the last call**
    - **For others in the house, not for this room**
    - **Waits: no call sets it**
    - **Not for this room: the boiler sets its circuit's water separately**
  - **Data from VT**, which says **None now** where VT gives nothing of this room.

The widget asks the plugin again every 30 seconds. For a room VT's central boiler does not count,
the widget shows one grey line instead: the room does not call the boiler, and to change that, tick
**Used by central boiler** in that thermostat's settings in VT. A room you left outside the boiler
on purpose, in its circuit in the plugin's settings, says that instead; a parent thermostat names
the thermostats it drives, which call for its room. The widget stays hidden for a thermostat the
plugin does not know and while the plugin is not running.

**The settings** are in the dashboard's **Configuration**, group **Plugins**, as **Smart
Boiler**; the same opens from the tab's **Settings**. They are the plugin's own settings — the
same fields, help and checks as in the settings window (Settings → Devices & services → **Smart
Boiler for Versatile Thermostat** → **Configure**) — laid out to read more easily:

- five groups: **Boiler and connection**, **Heating and circuits**, **Hot water**, **Safety and
  use** and **Control**, each with its state: **OK**, **Something missing** or **Off**. In each
  group the sections fold, each with a one-line summary;
- a search over the settings' names and help;
- the advanced settings behind the switch **Advanced settings**. It is the level of detail in
  **General**: switched, it is saved with your other changes;
- one **Save** for all your changes, which says how many sections changed, and **Discard**.

The save goes through the same steps as **Save and finish** in the settings window
([3](#3-quick-start)). Every check applies. A change that needs your confirmation asks first, and
goes only once you confirm. A refused save saves nothing: your changes stay, and the reason shows
at its field or section. A save reloads the plugin, as after any settings save. Control is
switched there too, in **Control mode**, by the same rules. If the settings changed elsewhere
meanwhile, nothing is saved: read the settings again. Where the dashboard cannot load Home
Assistant's form fields, the settings are only shown, with where to change them.

Each widget is a card like the dashboard's own, as tall as what it holds; the tab's pages keep
the dashboard's own margins.

**Who sees what.** The dashboard is for administrators only. Its own frame — its menus and its
own texts — is in English, French or German. The plugin's parts follow your profile's language
(English and Polish; other languages show English). All the plugin's parts show whenever the
plugin runs: the dashboard lets no one hide or reorder another integration's widgets, and the
plugin has no setting for it.

**Nothing changes in control.** The widgets and pages only show what the plugin knows. A change
made there is the same as one made on the Smart Boiler page or in the settings window, through the same
checks. How the plugin controls the boiler does not change.

### 4.13 A modulation cap left by an earlier version

An earlier version could limit the boiler's maximum modulation. The plugin has no such function
now and writes nothing to the boiler for it.

A repair issue "A modulation cap may still limit the boiler" comes up where the plugin's store
says a cap may be in force. It comes once, when the plugin reads its data at a start, and stays
until you ignore it. Undo the cap by hand, by the route the boiler is written through:

- **An OpenTherm Gateway:** clear the gateway's maximum-modulation override. In Home Assistant, use
  the OpenTherm Gateway action "Set maximum modulation" with level −1. Or switch the gateway off
  and on again. Never set it to 100 %: that override never lapses, and it takes the place of a room
  thermostat's own maximum.
- **Another device:** set its maximum modulation back to its own value, usually 100 %.
- **A device whose values lapse by themselves, such as EMS-ESP:** nothing. A cap there went away
  within about a minute, and no repair is shown.

### 4.14 °C or °F

The plugin uses Home Assistant's own unit, °C or °F (Settings → System → General → Unit
system). It applies to everything you see and enter:

- **The settings:** each temperature field shows its value, its limits and its step in that
  unit. In °F the fields take whole degrees. A value you leave as it is stays exactly as saved.
- **A difference** — the curve's shift, the ramp, a margin — is
  shown in the same unit: 1 °C of difference is 1.8 °F. You never see K.
- **The Smart Boiler page and the cards** show every temperature in that unit, and the curve's chart
  has its axes in it.
- **The entities:** Home Assistant converts the temperature sensors itself. The plugin gives its
  attributes with a temperature (for example the decided flow setpoint) in the same unit, as
  Home Assistant's climate and weather entities do. Degree-days are °C·d or °F·d; the building's
  loss is kW per °C or per °F.
- **Messages** — repair issues, errors in the settings, refusals — name degrees in that unit.

Inside, the plugin always works in °C, and stores its settings in °C. So switching Home
Assistant between °C and °F changes nothing in the heating. The diagnostics file keeps the
plugin's own record in °C, and says so. Each sensor you pick is read in its own unit; one
without a unit is read as °C only where Home Assistant runs in °C (section 3, the boiler's signals).
The plugin also remembers each signal's unit over time, so the readings Home Assistant recorded
before a switch are converted as they were recorded. One case it cannot see: a switch and a
switch back made entirely while the plugin was not running; the readings of that time may be
misread for a while after its next start.

The examples in this guide are in °C.

### 4.15 AI assistants (MCP)

An AI assistant can ask the plugin about your boiler: "Is the boiler heating?", "Why did it
stop last night?", "Does it start too often?". The plugin adds nine tools for this to Home
Assistant's set of AI tools called **Assist** (named "Device control" since Home Assistant
2026.11). Two kinds of assistant use that set:

- Home Assistant's own voice assistant, when it uses a language model (an AI conversation agent
  with **Control Home Assistant** set to **Assist**, or **Device control**);
- any AI app connected to Home Assistant's **Model Context Protocol server** (the integration
  "Model Context Protocol Server").

The plugin has no MCP code of its own: Home Assistant serves its tools.

**What the tools answer:**

| Tool | Answers |
|---|---|
| Boiler status | whether the burner is on and its modulation, flow and return water, the outdoor temperature, the water pressure, hot water, the state of control with its reasons and what blocks it. Also the restarts of the boiler's interface, and the boiler's failed ignitions and flame losses |
| Boiler alarms | the alarms and warnings on now, with their reasons, since when and their evidence, the alarms that cannot be judged now and why, and the six check points. The warning about the outdoor sensor names that sensor and the rooms VT has cut. Also the plugin's open repairs in Home Assistant, each with its key, title, severity and since when; a name in a title shows as "…" |
| Boiler journal | what the plugin noted and why, newest first — the last 24 hours by default, at most 7 days |
| Boiler burner | starts per hour, the median burn, short burns, burner hours, and the boiler diagnosis with its reasons, the days each figure covers, its method and why it is provisional. Where the mild days are not checked yet, what is missing and how far the measuring has got |
| Boiler analyses | what the tab **Analyses** shows: the burner's starts of the last 28 days, by day and by hour, and this week against the week before. Also the gas against the weather over all days kept, up to a year, watched and under control |
| Heating curve | the curve's slope and shift, the water it gives now, the lowest and highest water, and the suggested minimum flow temperature for mild weather |
| Rooms and the boiler | each VT thermostat as the boiler sees it: calling now, its circuit, whether it needs heat most there, how far it is below its setpoint, its window, and whether the plugin holds one of its valves open for the pump. A thermostat that drives others tells which, those not exposed to the assistant only as a number. While the limit of open valves holds heating, also its two settings, whether it is near freezing and whether it can start the boiler alone |
| Hot water | hot water now, the last charges, and the **Heat hot water now** request: whether one is on, why a press would be refused now, and how the last one ended |
| Boiler settings | the settings in force, grouped as the settings' menu: each value with its unit, its default and whether it differs. It can tell one group only |

Ask "Why does control not run?" and the Boiler status tool names each blocker, as **Control state**
does, also while control is off. Where control gave the boiler back and stays so until you switch
it off and on, the tool names the alarm that did it.

In a house where a circuit has water of its own, the Boiler status tool tells whose water the
boiler gives now, and for which rooms ([The water temperature](#44-the-water-temperature)). A room
not exposed to the assistant is only counted there. With a
circuit the boiler mixes itself, it tells that circuit's state too. The Rooms and the boiler tool
then tells what each room's water follows: the main curve, a curve of its own or a fixed
temperature.

The Boiler status tool also tells the outdoor cut-off: whether it holds now or would hold, with its
threshold, band, outdoor value, its source and since when ([The outdoor cut-off](#the-outdoor-cut-off)).
For each circuit behind a mixing valve, it tells its water now, the mixed water, what the valve
was last told (°C or %) and the drive's state. It also tells which of the six rules holds a valve
run by position (`rule`, as in Control state), and whether the valve is closed for safety or does
not close.

Where Zone Boiler Demand is set up, the Boiler status tool also tells what it says
(`zone_boiler_demand`): whether it decides, its answer and reason, and how many zones count. It
also tells the power its zones that call by power ask for, the power from which they start the
boiler and the power below which their call ends. It names no zone.

The Boiler status tool tells the least pause (`least_pause`): whether it is on, whether the value
can be used, the minutes, whether it holds heat back now and when it ends. The Boiler settings tool
tells the setting. The journal never tells the pause: no entry says it.

The Boiler status tool also tells the limit of open valves (`valve_guard`): whether the plugin
holds the rooms' heat back now, the reason, and whether heating would start if VT called. With **No,
alarm only** its `on` is false. Its `status` is one of free, opening, held, locked, small_rooms,
invalid or off. Where a stored value cannot be used, `problem` says which, and the limit then holds
nothing. The tool tells the sum of the openings, the start and stop sums and the valves that cannot be
read. It names the rooms without heat only where they are exposed to the assistant.

It names the circuits whose way cannot be read by their names, exposed or not, while the lock's alarm
is on. It also tells the rooms marked as too small to heat alone whose mark counts now: their number,
and the names of those exposed to the assistant.

It tells too the rooms that lift the limits now because they are near freezing
(`limits_lifted_by`, with their number in `limits_lifted_by_count`; `null` while the limit is off or
while that is not known). And it tells `alarm_cannot_come_because`: what in your installation keeps the low-flow alarm from ever
coming: a bypass or low-loss header, no pump signal, a room whose valves never tell their opening, or
no hot-water signal. With **No, alarm only** that alarm is the only guard against a pump that pushes
against shut valves, so it is worth asking.

The Boiler status tool also tells **Keep the last valves open until the pump stops**
(`hold_last_valves`): whether the option is on and can act here. If it cannot, `cannot_act_because`
says why: VT older than 14, a bypass, no flame signal or no valve that fits. It tells how many valves
are held now, since when, and whether one is being closed or did not close. It also tells the valves a
late command of the plugin may have shut after VT had opened them (`shut_late` and `shut_late_count`,
the other finding of the alarm **A held valve did not close**): their rooms may stay cold.

While the option is on, the tool also tells each valve VT closed itself and why it was not kept open,
the last time (`not_held` and `not_held_count`, with `cause`, its words in `cause_text`, and `at`).
Most reasons are normal
([Keep the last valves open until the pump stops](#keep-the-last-valves-open-until-the-pump-stops)).
It names a room and its valve only where they are exposed to the assistant. The Rooms and the boiler tool tells it
for each room (`held_open`). The Boiler settings tool tells the option, too.

The Boiler status tool also tells when VT's activation delay for its central boiler ends
(`start_due_at`, as **Heat call** shows it), and describes `no_heat` with its reason, `boiler_pauses`
and `rooms_calling`.

While the limit of open valves holds heating, the Rooms and the boiler tool tells each room's two
settings, `too_small_to_heat_alone` and `limits_ignored_near_freezing`. It tells whether the room is
near freezing (`near_freezing`), and whether it can start the boiler alone, as the thresholds tile
tells it. `can_call_alone` has one more answer, `only_with_others`: a room you marked as too small to
heat alone. `near_freezing` is not known (`null`) where the room's temperature has not been known for an
hour: it may be cold.

The Boiler settings tool tells the limit's status and the sum, too. It gives the two lists of **Rooms
and limits** under their labels. One is the rooms too small to heat alone. The other is the rooms that
keep the limits near freezing, that is the rooms left unticked in **Ignore the limits below 7 °C**.
Where VT is older than 14 and nothing is stored, it leaves out the limit, its numbers and the least
pause: they are not offered there.

The Boiler journal tool also lists the limit's starts and stops, the outdoor cut-off's starts and
stops, and each room with a valve held open, with the reason why that ended. For the limit's stop it
tells the cause in words, beside its code. It lists each settings save too, with each field it changed,
before and after, a temperature in Home Assistant's unit.

Where a setting lists rooms, the tools give the rooms' names beside the list, in the same order. In
the Boiler settings tool they are `value_names`. In the Boiler journal tool they are `before_names`
and `after_names`. A room not exposed to the assistant shows as `null`.

Where a part of an answer could not be read, the answer has `incomplete`: the places that failed, as
short codes. What is empty or missing there is then a fault of the plugin, not "none" and not "not
known yet". The rest of the answer stands. If it persists, send the diagnostics file with your report
([What stays local](#what-stays-local)). An answer with no `incomplete`
was read whole. A tool that fails altogether answers with an error.

For each circuit behind a mixing valve, the Heating curve tool tells whether its water is fixed or
on its own curve, and the fixed water or the slope and shift. For each such circuit it also tells its
highest water, its water now and its excess: how much warmer the boiler's water is than the
circuit's (you set it, 0 to 20 K). Each other circuit with water of its own is told the same way,
without its water now, and with an excess only where it has a mixer.

The Boiler settings tool also tells the building's values, such as the heat loss. A first, rough
value is marked as early and not used. The tool also tells the values the plugin reads or works out,
with where they come from. Examples are VT's thresholds, the outdoor cut-off's status now and the
outdoor value it reads, and the hold of VT's "off" or the outdoor mean's hours, read from the rooms
of the whole house.

The tools' names are in English in every language. The answers use your language and your unit (°C
or °F) where the plugin has the words; each value comes with its code too.

**The tools only read.** None of them changes the boiler, control, a setting or hot water. Even
when you ask an assistant to "turn the heating up", these tools cannot do it.

**How to turn them on.** The tools follow Home Assistant's own **Expose** screen (Settings → Voice
assistants → **Expose**). They are offered while at least one of the plugin's entities is exposed
there — for example **Control state** or **Diagnosis**.

The **Rooms and the boiler** tool tells only the rooms whose VT thermostat is exposed, and the
evidence in the other tools names only those rooms too. The **Boiler alarms**, **Boiler journal** and
**Boiler settings** tools name an entity only where it is exposed; otherwise they say an entity is set, not
which. The MQTT top topic and node are never told: the journal says only that they changed, the
settings only whether they are set.

Note that Home Assistant exposes some new entities by itself when **Expose new entities** is on,
which is its default: some of the plugin's temperature sensors are then exposed, and the tools are
on. To turn the tools off, un-expose all of the plugin's entities.

**Privacy.** What a tool answers goes to the AI provider you chose for the assistant or the MCP
app — a cloud service, unless you run the model yourself. It holds facts about your home: when
it is heated, the temperatures, room names. Expose the plugin's entities only if you accept that.

**VT's own assistant.** Versatile Thermostat's own AI assistant accepts a fixed list of VT's tool
names, so it does not use the plugin's tools yet.

### 4.16 Why there is no heat, for automations and other plugins

Three binary sensors say why no heat comes. Each gives the reason as a fixed code in an attribute.
Anyone may read them: an automation, a dashboard, another plugin, a program outside Home Assistant.
None of them is made for one plugin. They are there wherever control is set up, with any version of
Versatile Thermostat.

| Sensor | On | Off | The code is in |
|---|---|---|---|
| **Heating held** | the plugin itself holds heat back: were VT to call now, none would come | the plugin holds nothing back; that alone is no promise of heat | `reason`, while on |
| **Heat call** | the plugin calls the boiler for heat | it does not call it | `call_reason`, while not on |
| **Gives no heat** | a room calls for heat and the boiler gives none | heat comes, no room calls, or a start is under way: VT's activation delay, or a valve that is opening | `reason`, while on |

**Which one to read:**

- Whether the plugin holds heat back, and why: **Heating held**. It does not ask whether anyone calls.
- Whether a call for heat would bring heat now: the attribute `may_start` of **Heating held**. Only `true`
  means yes.
- Whether rooms near freezing lift the limits now: the attribute `limits_lifted_by` of **Heating held**,
  a list of climate entities, empty where none does ([4.3](#near-freezing-when-the-limits-do-not-hold)).
- Why the boiler is not heating: **Heat call**.
- When to stop something because the rooms get no heat, such as a controller that learns: **Gives no
  heat**.

**The codes:**

| Code | What it means | Heating held | Heat call | Gives no heat |
|---|---|---|---|---|
| `least_pause` | the least pause after heating is not over | yes | yes | yes |
| `valves_not_known` | a valve cannot be read: heating is locked | yes | yes | yes |
| `valves_too_closed` | too few valves are open | yes | yes | yes |
| `small_rooms_wait` | a room too small to heat alone waits for other rooms | yes | yes | yes |
| `valves_opening` | a valve is still opening, heat comes soon | – | yes | – |
| `outdoor_cutoff` | it is warmer outdoors than the cut-off's threshold | yes | yes | yes |
| `only_held_valves` | only valves held open for the pump would call | yes | yes | – |
| `no_demand` | nothing calls | – | yes | – |
| `below_threshold` | rooms call, VT's central boiler does not | – | yes | – |
| `vt_not_calling` | the same, as **Gives no heat** names it | – | – | yes |
| `activation_delay` | VT waits its activation delay | – | yes | – |
| `hot_water` | the boiler heats hot water | – | – | yes |
| `boiler_fault` | the boiler reports a fault | – | yes | yes |
| `boiler_pause` | the boiler pauses by itself, its pump stands | – | – | yes |
| `handed_back` | the plugin cannot vouch for heat: the boiler is handed back, say, or control is blocked | – | – | yes |
| `not_controlling` | the plugin does not control the boiler now | – | yes | – |
| `waiting_data` | the plugin cannot tell yet | – | yes | – |

**Rules for whoever reads them:**

- **Look at the state first, then at the code.** On is on, whatever the code.
- **"Unavailable" and "unknown" mean "not known", never "off".** What each sensor shows while the plugin
  does not control the boiler, or cannot tell, is in the table below.
- **The codes are the same in every language and stay the same** from version to version. Home
  Assistant shows the user a text in their language. A new kind of hold may add a code: treat one you
  do not know as "no heat, for another reason".
- **One code at a time.** Where several holds stand at once, **Heating held** names the first of them in
  the table's order.
- **The least pause ends early on Heating held:** its code goes one of VT's activation delays before the
  end, so that VT's wait and the pause end together. With a delay as long as the pause the code never
  comes. Heat still waits to the end: until then the attribute `may_start` is `false`.
- **Let the user pick the entity:** its entity ID can be renamed. Its unique ID cannot: the config entry's
  ID with `_heating_held`, `_boiler_called` or `_no_heat` after it, of the integration
  `vtherm_smart_boiler`.
- Nothing has to be registered, and the plugin does not know who reads.

**While the plugin does not control the boiler, or cannot tell:**

| When | Heating held | Heat call | Gives no heat |
|---|---|---|---|
| control is switched off | off, `may_start` empty | unknown, `not_controlling` | unavailable |
| the boiler is handed back, or control is blocked | off, `may_start` empty | unknown, `not_controlling` | on with `handed_back`; off when no room calls |
| the boiler reports a fault | off, `may_start` is `false` | off, `boiler_fault` | on with `boiler_fault`; off when no room calls |
| control fails by an error of its own, and the boiler is handed back | unavailable while it fails | unknown, `not_controlling` | on with `handed_back` |
| the plugin waits for the boiler's data | unavailable | unknown, `waiting_data` | its last value |
| no room answers, or VT's decision is not known | as usual | unknown, `waiting_data` | on with `handed_back` |
| after a restart, while the plugin goes on with its last command | as usual | on if that command was to heat, else unknown with `waiting_data` | unavailable until Home Assistant has started |
| Home Assistant starts, and there is no such command | off, `may_start` empty | unknown, `not_controlling` | unavailable |

Versatile Thermostat itself is told only "no heat", without the reason: its plugin interface has no
place for one ([What is told to VT](#what-is-told-to-vt)).

**An example.** Tell me when a room that calls has had no heat for an hour and the plugin's own hold is
the reason at that moment. Put your own entity in place of `binary_sensor.boiler_gives_no_heat`:

```yaml
automation:
  - alias: "No heat for an hour, and Smart Boiler holds it back"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_gives_no_heat
        to: "on"
        for: "01:00:00"
    conditions:
      - condition: template
        value_template: >-
          {{ state_attr('binary_sensor.boiler_gives_no_heat', 'reason') in
             ['valves_too_closed', 'small_rooms_wait', 'valves_not_known', 'outdoor_cutoff'] }}
    actions:
      - action: persistent_notification.create
        data:
          title: "No heat"
          message: >-
            {{ state_attr_translated('binary_sensor.boiler_gives_no_heat', 'reason') }}
```

<a id="connecting-the-boiler"></a>

## 5. Connecting the boiler

The plugin reads the boiler through entities you pick in its forms. To control the boiler it
also needs a way to **write** to it — a "write path" — and a way to give the boiler back to its
own control — the **hand-back**.

Details: [`docs/en/specification/scope.md`, §5](../specification/scope.md#5-hardware-circuits-and-zone-algorithms) and
[Gateway topology](../specification/scope.md#gateway-topology). Each connection, field by field:
[Boiler connections](../specification/device-connections.md).

The first panel asks **how the boiler is connected**. The answer decides what the plugin can
write, how it hands the boiler back, and what the control device offers:

| Connection | What the plugin writes | "Heating off" | Hand-back | If Home Assistant stops |
|---|---|---|---|---|
| OpenTherm Gateway (integration) | the control setpoint, repeated every 30 s | the gateway's heating enable off | the safe hand-back | the gateway drops the setpoint within a minute: a thermostat on it takes over; without one, heating stops |
| OTGW firmware over MQTT | the same, as the firmware's MQTT commands | as above | as above | as above |
| ESPHome OpenTherm | the setpoint number and the heating switch, both held by the ESP | the heating switch off | a value you declare (offered) | the ESP keeps the last setpoint and heating until it restarts, then takes its start values ([5.7](#57-esphome-opentherm)) |
| EMS-ESP | its flow setpoint, which lapses, repeated every 30 s | setpoint 0 ([5.8](#58-ems-esp)) | the device's timeout, 1 minute (offered) | the setpoint lapses within about a minute: the boiler returns to its own setting |
| Relay (on/off boiler) | the relay | relay off | its rest state | the relay stays as it was |
| Another writable entity, such as the boiler's Wi-Fi module or the manufacturer's integration (advanced) | what you pick, with the write type you declare | a heating switch | your choice | up to the device |
| Another integration, read only | nothing | — | — | — |

DIYLess with ESPHome: pick ESPHome OpenTherm.

The boiler's Wi-Fi module and the manufacturer's integration have no choice of their own any more:
pick "Another writable entity". An installation that chose "The boiler's Wi-Fi module or the
manufacturer's integration" before keeps working as it did, with nothing to do. The first panel
shows it as "Another writable entity"; saved with that choice, it keeps its earlier one.

A control
set up for another connection is blocked ("The control set up does not fit the boiler's
connection"). ESPHome and EMS-ESP are controllers on Home Assistant's side: their topology is
"virtual". The Wi-Fi module and manufacturer integrations usually write to the boiler's memory
or through a cloud, so control is offered only with a write type that is known and not
persistent.

**Control never writes through a cloud service.** Without internet the plugin could not hand the
boiler back, and cloud services limit how often they may be called. An entity whose integration
says it works through a cloud is refused as a write target and blocks control; it can still be
monitored. Wi-Fi alone is fine: a device Home Assistant reaches locally is not a cloud. A helper
or an MQTT bridge in front of a cloud cannot be seen by the plugin, so do not use one for control.

### 5.1 The write paths

The boiler's connection decides it; an installation set up before the connection question
still picks it in the item **Control device** ("Write path"). Monitoring only is a control mode.

- **Writable entity** — a boiler interface that offers writable entities, for example EMS-ESP
  or an ESPHome OpenTherm controller. The plugin writes the flow setpoint, and heating on and off
  through a switch.
- **OpenTherm Gateway (OTGW)**, through Home Assistant's `opentherm_gw` integration. The plugin
  writes the control setpoint and heating on and off through the gateway.
- **OTGW firmware over MQTT** (Message Queuing Telemetry Transport) — the same, sent as the
  firmware's MQTT commands.
- **Relay (on/off boiler)** — for a boiler with only room-thermostat terminals. Heating on and
  off only.

A heating on/off switch is **required** for water-temperature control in this version, except on
EMS-ESP, whose own setpoint 0 keeps heating off ([5.8](#58-ems-esp)). Without it, control stays
blocked and the monitor runs.

#### A writable entity

You pick the setpoint entity and the heating on/off switch, and declare how each keeps its
value ("Write type"):

| Write type | Meaning | What the plugin does |
|---|---|---|
| Expiring | the device drops the value unless it is repeated | repeats it every 30 seconds |
| Held by the device | the device keeps the last value | sends it on a change and every 5 minutes |
| Persistent | the value is stored in the boiler's memory | not written: control stays off |
| Unknown (default) | — | not written: control stays off |

You also pick the **hand-back method**:

- **Write a value** — a setpoint written on hand-back. You declare what it does: "Its own control
  resumes" or "Heating stops" (**What the hand-back value does**). The same number means
  different things on different devices, so there is no default.
- **Device timeout** — the device returns to its own control when the plugin stops writing. You
  enter the device's timeout (default 1 minute, 1 to 60).
- **Turn off a switch** — an "external control" switch that hands control back to the device
  (**External control switch**). It is on while the plugin controls and off at the hand-back. Its
  own **External control switch write type** is declared as above: expiring is turned on again
  every 30 seconds, held when control starts and every 5 minutes; persistent or unknown (the
  default) is refused.

The form shows a method's own fields once the method is picked, and the heating switch's write type
(**Heating switch write type**) once a heating switch is picked; a write type the connection fixes
(ESPHome's, EMS-ESP's setpoint) is not asked: the plugin uses the device's, whatever was saved
before. Any other value no longer shown is kept as it was.

#### The OpenTherm Gateway

The plugin sends the control setpoint and repeats it every 30 seconds, as the gateway drops it
otherwise. "Heating off" is the gateway's heating-enable switched off, held, and sent again with
every repeat. The plugin never changes the gateway's mode.

### 5.2 What hand-back means

On every exit — control switched off, an alarm set to hand back, Home Assistant stopping, a lost
boiler link, an error — the plugin hands the boiler back (see
[Safety and hand-back](#6-safety-and-hand-back)). What happens next depends on your
installation.

One exit hands nothing back: a settings save where control heats through a setpoint that lapses
by itself within a minute — an OpenTherm Gateway, EMS-ESP, or a picked entity declared as expiring
after one minute — and the saved settings keep control on, on the same write path and connection.
The new run takes control up within the lapse. If it does not come back in time, the boiler's own
control returns within the lapse; on a stand-alone gateway, heating stops. Repairs then shows that a
hand-back is owed. A picked entity counts
only with its setpoint declared as expiring, the timeout as the hand-back, the device's timeout
stored as 1 minute, and either no heating switch or one declared as expiring. Control must also be
heating, with its last setpoint fresh and read back as written. Otherwise the save hands back.
Every other save hands back as written here.

| Installation | After hand-back |
|---|---|
| Gateway with an OpenTherm thermostat | the thermostat takes over; heating continues |
| Gateway without a thermostat (stand-alone) | heating **stops** until control resumes or you act |
| Writable entity, value "Its own control resumes" | the boiler's own control heats |
| Writable entity, value "Heating stops" | heating **stops** until control resumes |
| Relay, "Relay after hand-back" = off (default) | no heat, unless a thermostat wired to the boiler calls |
| Relay, "Relay after hand-back" = on | the boiler heats on its own dial or thermostat |

After a hand-back, or while Home Assistant is down, the boiler's (or the wall thermostat's) own
maximum water temperature applies, not the plugin's: an unmixed underfloor circuit then rests on
that limit.

**A stand-alone gateway can keep "heating off".** Every gateway hand-back sends the lowest water,
then "heating on" (`CH=1`; over the OTGW firmware's MQTT, `chenable` 1), then clears the override
(`CS=0`). So the plugin leaves no "heating off" behind at a hand-back. What a gateway keeps is a
"heating off" (`CH=0`) that some other controller left. It keeps it after the override lapses,
until something sends "heating on" or the gateway restarts. A controller that comes after it and
sends only a setpoint then gets no heat: it must send "heating on" first, or the gateway must
restart. **Heating on/off the boiler received** (in **Heating**, where you picked it) shows which
the boiler has.

**Control** shows what a hand-back does in your installation ("On hand-back").

### 5.3 The gateway topology

You declare how the gateway is wired ("Gateway connection", in **Boiler interface**); Home
Assistant cannot read it. Only the connections that fit the write path are offered; ESPHome and
EMS-ESP are virtual without asking.

A circuit mixed by the boiler is refused on a gateway, and no probe of a warmer water is made
there ([4.10](#a-circuit-the-boiler-mixes), [6.2](#62-changes-seen-from-outside)).

| Gateway connection | What the plugin may do |
|---|---|
| Gateway with a thermostat | control; hand-back returns the boiler to the thermostat |
| Gateway without a thermostat (stand-alone) | control; hand-back stops heating |
| Virtual: a controller on the Home Assistant side | control through that controller's entities |

Beside the connection the same form asks **what is wired to the gateway's thermostat
terminals**, only where a thermostat is on them; stand-alone needs no answer — its terminals hold
nothing:

| Answer | Control |
|---|---|
| OpenTherm thermostat | allowed |
| On/off contact (two wires) | **blocked**: monitor only |
| I don't know | **blocked** until you check |

The OTGW firmware's **top topic** and **node** are on the gateway's own web page, in its MQTT
settings: the top topic is `OTGW` by default, the node `otgw-` and the chip's ID (e.g.
`otgw-AABBCCDDEEFF`). Any MQTT entity of the gateway shows both in its topic, e.g.
`OTGW/value/otgw-AABBCCDDEEFF/Tboiler`. Its **restart indicator** is best its reboot count
(`…/otgw-firmware/reboot_count`), which rises at each restart of the gateway. With Home Assistant's
OpenTherm Gateway integration there is no such sensor: leave the field empty. The form tells which
sensors it takes ([12.3](#123-boiler-interface)).

Why an on/off contact blocks control: a gateway keeps a "heating off" (`CH=0`) that another
controller left, even after the override ends. An on/off thermostat on the gateway could then not
heat the house. An OpenTherm thermostat is not affected.

Things to know with a gateway:

- **Stand-alone:** if Home Assistant stops for more than about a minute, the setpoint lapses and
  the boiler stops heating. After a stand-alone hand-back, frost protection rests on the boiler's
  own, if it has one. The plugin leaves no "heating off" behind; a gateway keeps only one that
  another controller left ([5.2](#52-what-hand-back-means)).
- **With a thermostat:** while the plugin controls, the wall thermostat's heating setting and its
  off switch do nothing (its hot-water settings still work). After a hand-back it heats by its own
  setting and program. The plugin warns when the wall thermostat's setpoint is unknown or below
  18 °C, the lowest the WHO advises indoors in the cold season (if you map that signal).
- A VT zone built on the gateway's own thermostat entity is refused.

### 5.4 The relay (on/off boiler)

The relay is a switch, or a boiler thermostat entity switched between heat and off. An
`input_boolean` (a Home Assistant helper) is refused, because it confirms nothing. The plugin
switches heating on and off only; it does not set a water temperature. So there is no circuit
mixed by the boiler and no probe of a warmer water on a relay ([4.10](#a-circuit-the-boiler-mixes)).

The plugin cannot read the relay's own settings, so the form asks you:

- the tick "this is a separate relay contact, not a setting stored in the boiler's memory" —
  control does not start without it;
- its state after a power cut (**State after a power cut**), its own switch-off timer, and whether
  it reports its real state (each defaults to "I don't know", treated cautiously):
  - **reports its real state** — yes: the plugin writes only on a difference and checks the
    relay; no or "I don't know": it repeats its command, unconfirmed;
  - **state after a power cut** — off: the boiler waits for Home Assistant; on, last or "I don't
    know": after a power cut the boiler may heat without control until Home Assistant is back;
  - **own switch-off timer** — none, a length (**Timer length (min)**, 10 to 120 minutes; "on" is
    repeated at half of it), or "I don't know". Whether a Shelly relay restarts its auto-off timer
    on a repeated "on" is not documented;
- the repeat interval (10 to 300 seconds, default 300) — asked only where something is repeated:
  the relay does not report its state, or it may have its own timer; a declared timer's length
  is asked with the timer, and "boiler heats above" with the boiler's power mapped (advanced);
- "Relay after hand-back": off (default) or on.

If Home Assistant stops, the relay stays as it was; you can switch it by hand in its own app or
web page. A relay with its own switch-off timer switches heating off by itself. A relay in the
boiler's power supply also cuts the boiler's pump overrun and its own frost protection, and the
room-thermostat terminals may carry mains voltage.

A relay out of reach raises an alarm after 5 minutes. There is no hand-back then, since nothing
could reach the relay; the command is sent again when it returns.

### 5.5 The tick "The boiler has its own room controller"

Tick it only if the boiler has a room controller of its own that asks for heat by itself once the
plugin lets go — for example a room unit on the boiler's bus. It is off by default.

- On a writable entity: when VT gives no answer at all, the boiler is handed back to that
  controller, and every other hand-back goes to it too.
- On a relay: it counts only with "Relay after hand-back" = on.
- On a gateway it is not offered: the thermostat terminals answer decides.

Without the tick, when VT gives no answer the boiler does not heat, and an alarm and a repair
issue tell you why.

### 5.6 Nothing goes to the boiler's permanent memory

The plugin writes only values that expire or that the device holds in working memory. A target
declared persistent, or of unknown type, is never written: control stays off and says why. Curve
parameters stored in the boiler are never written. The plugin also leaves the boiler's hot-water
enable and setpoint as they are: **Heat hot water now** only asks your automation
([4.8](#heat-now)). A change you make from the Boiler page's **Hot water** tile, or your automation
makes on a request, is your own action on your own entity: a gateway may keep a hot-water setpoint
in memory that wears with writes, so keep such writes few. One write is left to the plugin: at the
first start after the update, it puts back once a setpoint its former built-in "heat now" left
raised.

### 5.7 ESPHome OpenTherm

An ESP running ESPHome's OpenTherm component is the boiler's master: it keeps sending the last
setpoint and heating on/off it was given. If Home Assistant stops, the ESP goes on with them until
it restarts — by default 15 minutes after its last Home Assistant connection (its API
`reboot_timeout`) — and then takes the start values of its own configuration. So control on
ESPHome needs the tick **"On the ESP: safe start values and a short API reboot_timeout"**, never
ticked for you. Without it, control does not start ("The ESP's safe start not confirmed").

The tick confirms three settings in the ESP's own configuration (ESPHome's
[OpenTherm documentation](https://esphome.io/components/opentherm/) names them for your version):

- the setpoint number and the heating switch start at values that are safe with nobody
  controlling them — heating off, or a moderate water temperature;
- neither restores its last value after a restart (`restore_value` off);
- the API `reboot_timeout` is a few minutes, so the ESP falls back to those values soon after
  Home Assistant is gone.

In the plugin: the setpoint number is the setpoint entity, the heating switch the heating switch;
both are held by the device, as ESPHome holds them — the form does not ask their write types —,
with the hand-back "Write a value", whose value and effect you declare.

With heating off at start, a house whose Home Assistant stays down after the ESP restarts is **not
heated** until Home Assistant returns. With a moderate start — heating on and a moderate water
temperature, for example 45 °C — the boiler heats without any room control until Home Assistant
is back: rooms may overheat, and underfloor heating needs its own limit.

`force_update: true` matters for the data's freshness: Home Assistant writes an ESPHome sensor's
value only when it changes, unless the ESP sends it with `force_update`. Without it the plugin
cannot tell a steady value from a frozen one. If a numeric sensor has not repeated an unchanged
value in the first six hours, it gets a repair issue of its own, "The ESPHome sensor … does not
repeat unchanged values". Binary sensors (the flame) cannot repeat; they are judged by
availability.

As the restart indicator, pick an uptime sensor that you add in the ESP's YAML: the OpenTherm
component has none of its own. The form takes a number in seconds or another unit of time, and
refuses the rest ([12.3](#123-boiler-interface)).

A second heating circuit of the boiler is set here too, where the boiler says it has one: its
number `t_set_ch2` and its switch `ch2_active`
([4.10](#a-circuit-the-boiler-mixes)). The ESP's read-back repeats the plugin's own value, so
the plugin makes no probe of a warmer value here ([6.2](#62-changes-seen-from-outside)).

### 5.8 EMS-ESP

EMS-ESP's flow setpoint (`selflowtemp`) lapses within about a minute, and EMS-ESP does not repeat
it, so the plugin writes it every 30 seconds. Pick it as the setpoint entity and as its
read-back. It is expiring, as EMS-ESP's setpoint is — the form does not ask its write type —,
with the hand-back "Device timeout" of 1 minute offered: the plugin stops writing and the boiler
returns to its own setting within about a minute. A settings save that keeps control hands
nothing back here: the new run writes the setpoint again within that minute ([5.2](#52-what-hand-back-means)).

- **"Heating off" is setpoint 0**, EMS-ESP's own documented way to keep heating off ("Force
  Heating Off"), written every 30 seconds like any setpoint — only with the setpoint kept
  "Expiring", so that a stopped Home Assistant leaves the boiler on its own control within about
  a minute. No heating switch is needed on this connection; never use EMS-ESP's "heating
  activated" for it — the boiler stores it in its memory. What the boiler's pump does at
  setpoint 0 is not known.
- If the boiler ignores the 0 from the start, control stops and hands back ("The boiler did not
  take "heating off": switch control off and on").
- The boiler takes a setpoint from the bus only below its own panel setting (EMS-ESP's
  documentation): with that setting below the plugin's highest water temperature, higher
  setpoints are not taken, and the plugin reports it.
- **Check your own boiler before you switch control on.** EMS-ESP's documents name a Buderus
  GB172i with its own heating curve on that does not let the last setpoint lapse, and a user
  reports a boiler that ignores "off". Check that a setpoint of 0 stops heating, and that the
  value goes away within a few minutes once nothing repeats it. The form shows this warning.
  The plugin has no protection against it yet.
- The entity written here is itself the boiler's own report, so the plugin may test a warmer value
  than asked once ([6.2](#62-changes-seen-from-outside)).
- A second heating circuit, through a mixing module, works where no control unit of the boiler
  runs it ([4.10](#a-circuit-the-boiler-mixes)). Nobody has confirmed it on a real module yet.
- For fresh data the plugin listens to EMS-ESP's own repeats on its MQTT base topic (see
  [Fresh data](#68-fresh-data)).
- As the restart indicator pick "Uptime (sec)", not "Uptime": the second one is a text, and the
  form refuses it ([12.3](#123-boiler-interface)).

### 5.9 Boiler data the gateway does not ask for

Some of the boiler's own counts exist on the boiler but are asked for by few gateways: the
**failed ignitions** (OpenTherm ID 113), the **flame losses** (ID 114), the **flame's current**
(ID 36) and the boiler's **diagnostic code** (ID 115). Unstable ignition is told much better by
the count of failed ignitions than by short burns ([12.6](#126-faults-and-safety)).

You can tell the gateway to ask for them. **The plugin sends nothing of this.** You type the
commands into the gateway yourself, and you can take each one back. Read this section to the end
before the first command: one wrong step can stop the gateway asking for other data, and some of
what you type stays in the gateway's permanent memory.

**What you get, by interface.**

- **The OTGW firmware over MQTT:** all four. An entity for each appears by itself at the first
  valid answer.
- **Home Assistant's OpenTherm Gateway integration:** the diagnostic code (115) only; it shows
  none of the others, whoever asks for them. See below the steps.
- **Where the entity already has a value:** send nothing.

**The steps** are for the OTGW firmware's web interface. Do them one ID at a time. Send the
commands one by one and wait for each answer.

1. **Before you begin**, note the burner's starts and hours, and see that the starts rise after
   a burn. They are entities of the gateway in Home Assistant. You need them to check the next
   steps.
2. **Ask for one ID.** Send `AA=113` and wait for its answer (`AA: 113`). The answer `NS` means
   the gateway's list is full and nothing was added. Take away an entry you added yourself with
   `DA=` and its ID, and try again. Never take away IDs 116 to 123: the burner's and the pumps'
   starts and hours come from them, and they are in the list as shipped.
3. **Check over the next burns** that the starts and the hours still rise, and that a value for
   the ID comes within some minutes. Then do the next ID in the same way.
4. **If the starts stop rising, or no value comes, send `DA=113`** (the ID you added) and wait for
   its answer. A boiler that never answers an ID blocks the gateway's list: the other IDs on it,
   such as the ones the plugin's own counters need, are then not asked again. The cause can be
   that the boiler does not answer, that it does not know the ID (the OTGW firmware lists it
   among its unsupported IDs, e.g. `113R`), or that an OpenTherm thermostat leaves no free place.
   The answer `NF` then only says that the entry was already gone.
5. **Send each command once**, by hand, never from an automation and never as a boot command of
   the gateway: each time adds an entry to the gateway's permanent memory, and the list has 32
   places. To clear an entry added twice, send `DA=113` until the answer is `NF`. The gateway may
   repeat that last command for a while, so wait half a minute. Then send `AA=113` once.
6. **Fill in the plugin's fields only once you have seen the count above 0.** They are
   **Unsuccessful burner starts (count)** and **Flame signal too low (count)** ([12.6](#126-faults-and-safety)).
   Some boilers answer 0 and never count. Filled in, a count replaces the warning made from short
   burns, so a count that never moves silences that warning.

**With Home Assistant's OpenTherm Gateway integration** there are no such steps, only the
diagnostic code. Note the burner's starts and hours first. Then run the action
`opentherm_gw.send_transparent_command` ("Send transparent command") once from Developer tools,
with your gateway as `gateway_id`, Command `AA` and Argument `115`. It shows no answer of the
gateway. Within some minutes the integration's sensor "Manufacturer-specific diagnostic code"
should have a value, and the starts and hours must still rise. If not, run the same action with
Command `DA` and Argument `115`. Never run it from an automation.

**What it risks.** Asking for an ID changes the gateway's own list of questions, and it keeps the
list through a restart. With ten IDs in the list, a stand-alone gateway asks for each about once a
minute (worked out, not measured). The control setpoint is not displaced by it. Home Assistant's
integration does not decode IDs 113, 114 and 36, so with it no entity would show their answers.

**To undo it:** `DA=<ID>` for each entry you added. Then the gateway asks as it did before.

<a id="safety-and-hand-back"></a>

## 6. Safety and hand-back

This section explains how the plugin hands the boiler back, how it reacts when something else
changes the boiler, and how control resumes after it stopped.

Details: [`docs/en/specification/scope.md`, §5](../specification/scope.md#5-hardware-circuits-and-zone-algorithms) (the safe
hand-back) and [§7](../specification/scope.md#7-features-by-stage) (control base).

### 6.1 The safe hand-back

The plugin hands the boiler back on **every exit**, for example:

- you switch control off, or remove or reload the integration;
- an alarm set to hand back;
- Home Assistant stopping;
- the boiler link lost for 5 minutes;
- the plugin's own monitor failing for 5 minutes;
- an internal error;
- the plugin stepping aside from another controller.

One save is the exception: a settings save while control heats through a setpoint that lapses by
itself within a minute (an OpenTherm Gateway, EMS-ESP, or a picked entity declared as expiring
after one minute), where the saved settings keep control on, on the same write path and
connection. Nothing is handed back; the new run takes control up within the lapse
([5.2](#52-what-hand-back-means)). Removing or disabling the integration, a reload from Home
Assistant's integrations page and Home Assistant's own restart still hand back.

The hand-back has three parts, sent one after another at once, each tried whatever the others do:

1. the water set to the lowest water temperature;
2. heating switched on where a thermostat or the boiler's own control takes over;
3. the release: on a gateway the override is cleared; on an entity, the hand-back value, the
   external-control switch off, or the device's timeout.

A relay goes to its "Relay after hand-back" state instead.

A circuit behind a mixing valve the plugin runs is handed back too, first at Home Assistant's
stop: a controller gets back the target it had before control took it, never above the circuit's
highest water temperature; a valve driven by position is left closed — the floor without heat
rather than too hot ([4.10](#a-circuit-behind-a-mixing-valve)). A write that fails there is
tried again at the next step — except for a valve the plugin no longer drives, which is told
with one repair issue and not tried again.

A room's valve that is held open for the boiler's pump is closed at a hand-back, at every settings
save and reload, and when Home Assistant stops. The plugin waits up to 5 seconds for it to close.
Where it does not read closed by then, the plugin looks again at its next start and closes it
([4.3](#keep-the-last-valves-open-until-the-pump-stops)).

A hand-back is **retried every minute until it is confirmed**, and the plugin remembers it
through restarts. While it is owed, a repair issue says so. If you return the boiler to its own
control by hand, you can confirm that in the repair issue and the plugin stops retrying.

A steady other value on the setpoint's read-back after the hand-back counts as another
controller's ("Another controller took the boiler after the hand-back") only once the hand-back
value reached the setpoint. If the device restarted, or its entities were away, since then, the
value is its own start value: the hand-back stays owed, shown as failed, and is sent again.
Where the hand-back value says "Its own control resumes", another value after the hand-back is
what you asked for: the device's own control. It confirms the hand-back, with no warning — but
only a value away from the lowest water temperature and from the plugin's last one.

What the boiler does after a hand-back depends on your installation: see
[What hand-back means](#52-what-hand-back-means).

### 6.2 Changes seen from outside

Every write is read back — from the entities mapped in **Heating** as **Heating setpoint the
boiler received** and, if mapped, **Heating on/off the boiler received**. The plugin shows the value
the boiler confirmed, or "unknown" — never
the value it asked for. When the read-back shows something the plugin did not write, it sorts it
into one of four kinds:

- **Lost command** — the boiler is back at its value from before, after an outage or a restart.
  The plugin sends the command again. After 3 within 24 hours, an information alarm.
- **Ignored from the start** — the boiler never takes the value in the first 3 tries of a
  session. The plugin stops sending that value for this session and tells you (see below). One
  case differs: after a step aside, control restored with the button (or off and on) while the
  other controller still holds its value steps aside again (see below).
- **Clipped** — always the same lower value, whatever is sent. The plugin accepts it as the
  boiler's own limit; information only.
- **Another controller** — a steady value the plugin did not write. The plugin writes its value
  back once; a second change within 24 hours makes it step aside. Where the value is warmer than
  asked, a test comes first (below).

**A 0 read back.** A setpoint read as 0 is not judged until it has lasted 2 minutes, the time a
write has to show. Until then it uses up neither the day's one rewrite nor the count of
hand-backs, and a rewrite that waits to be read back goes on waiting. The plugin answers all the
same: at the second step it sends the setpoint and heating on/off again, as a gateway that has
restarted shows 0 too. A 0 that lasts 2 minutes, and the fourth separate 0 within an hour, are
judged as above; without the second, an automation writing 0 every minute would never be seen.
Any other value is judged at once, as before. Heating on/off read as 0 means "off" and is not
touched.

**A warmer value than asked.** Some boilers keep a lowest water of their own, from 10 to 40 °C by
the boiler, and show it as the setpoint however cool the plugin asks. Cooler water, asked for more
often, makes that common. So where the same read-back stays warmer than the request, and the
plugin asks for heating, it makes **one test** before it steps aside:

- It asks once for the read-back plus 2 °C, never above the highest water allowed, the
  floor's included. It looks, from 2 minutes on and for at most 5, at the setpoint the boiler
  reports, not at the water's real temperature. Control state tells while it runs (**Check of
  the boiler's water temperature**).
- The boiler follows: the plugin asks for its own value again. If the boiler shows the earlier
  value, that is its lowest water. Control goes on. The plugin keeps asking for its own value and
  accepts the warmer read-back, as the lowest water may be the boiler's own curve, which falls
  again as it gets warmer outside. "Off" stays as it is. A repair issue, **The boiler has a lowest
  water temperature of its own**, says to raise **Lowest water temperature** to it, or to lower
  the boiler's own curve where that sets it. If the boiler shows the plugin's request instead,
  the earlier value came from outside and is judged as above.
- The accepted value may move by at most 2 °C in total within an hour. A larger move gets a new
  test, at most three in 24 hours; after them such a move is judged as above, so that two
  controllers do not fight without end. A read-back above the highest water allowed is never
  accepted, nor one while the plugin does not ask for heating.
- The boiler does not follow and shows another value: another controller holds it, and control
  steps aside as above. The repair issue **The boiler does not take the plugin's water
  temperature: control stepped aside** names every cause. It may be another controller that
  writes to the boiler, the boiler's own heating curve, or a boiler that takes no water
  temperature from outside (some do with their own curve switched off). A boiler that keeps its
  own curve while it is "off" is probably still taken for another controller. No warmer value is
  accepted then.
- The test ends with no verdict, and the plugin's own value goes out again, where heating is
  called off, hot water begins, control is handed back, or the request reaches the read-back.

The test is made only where the read-back is the boiler's own setpoint: on EMS-ESP, through the
boiler's own module and for an entity you pick. Not on ESPHome and the OpenTherm Gateway, whose
read-back repeats the plugin's value whoever else writes: a test there could mislead, and what
helps is **Lowest water temperature**, entered rightly. A second controller that happens to be
silent during the test could be taken for the boiler's own lowest water; the water never passes
the highest allowed, and its next value more than 2 °C away gets a new test.

During hot water, and 2 minutes after it, nothing is sorted: the boiler serves the tap, and what it
shows can change for that. Hot water read for over 2 hours without a break is not taken for hot
water ([4.8](#48-hot-water)), so a stuck signal cannot hide another controller for good.

**The plugin never fights another controller.** When it steps aside, it makes the full safe
hand-back and stays off (a "latch"). It never comes back by itself, however long the other
controller is quiet. A repair issue appears; its button opens the dialog **Restore control**.
Confirming it does the same as switching control off and on, which works too (in the options:
untick **Control on** and save, then tick it and save again). The same button is on the repair
of every latched control, whatever the cause. While something else keeps control from the boiler,
the dialog says so and changes nothing: the entity **Control** tells what is missing.

If the other controller still holds its value, control steps aside again, about 6 to 8 minutes
after you restored it. If this repeats with no other controller there, the boiler itself may be
holding a warmer lowest water than the plugin asks for: check its settings. A value lower than
asked, and not the one held before, may be the boiler's own limit: that only informs. After a
restart or a reload the plugin no longer remembers the step aside, and a value the boiler does
not take only informs too.

Until somebody confirms, the boiler is not under the plugin's control. A wired thermostat
heats the house by itself then, but with a stand-alone gateway nobody asks the boiler for
heat. To be told, build a notification on the plugin's alarm "Control: changed by another
controller" (an entity of the Boiler device), in the way of the examples in
[13](#13-automation-examples).

If the boiler ignores the plugin's **"heating off" or "heating on"** from the start of a session,
control is blocked and the boiler handed back, with an alarm. It stays blocked until you fix the
cause and restore control: the button in the repair, or control switched off and on.

If the read-back shows another setpoint for 5 minutes, the alarm "the boiler's confirmation is
missing" and a repair issue appear. This alone never hands the boiler back. A lowest water the
boiler holds, found by the test above, raises neither.

### 6.3 A lost boiler link

The plugin writes nothing without fresh data. When the flame or flow reading is not fresh for 5
minutes within the last 10, the link is lost:

- the alarm "Control: boiler link lost" appears and the plugin hands back;
- with a thermostat, the thermostat takes over; stand-alone, heating stops;
- control resumes by itself once the data has been fresh for 60 seconds without a break — for
  10 minutes where the link was lost again within an hour, so a link that keeps dropping does not
  hand the boiler back and take it again every few minutes.

A failed outdoor sensor is not a lost link: the plugin uses a fallback setpoint, never zero heat.

### 6.4 The boiler's own fault

You may map the boiler's own fault signals: its low-water-pressure fault, and another fault that
stops it. On an OTGW a fault counts only while the boiler's "Fault indication" is on as well, and
that signal must be mapped too. With the OTGW firmware over MQTT, the gateway's entities are those
on the same Home Assistant device as its setpoint. Entities written by hand in YAML have no device:
they count as the gateway's when the setpoint has none either.

While such a fault reads "on" for 5 minutes, the plugin keeps heating off — with no hand-back
and no latch. It heats again by itself as soon as every mapped fault
reads off (or unknown). Read the fault on the boiler and follow its manual.

Low, high or falling water pressure and hot flue gas only inform, with a notification that says
what to do. A broken pressure sensor never stops heating.

### 6.5 No sign the boiler heats

A lockout, a panel set to summer or a gas fault may leave every read-back looking right. If heating
is on while a room calls, and for 30 minutes the flame stays off (or, without a flame signal, the
flow temperature does not rise by 5 °C) while the water stays below the plugin's setpoint, the
plugin raises the alarm "Control: no sign the boiler heats" and a repair issue. Nothing is judged
during a hot-water draw and for 2 minutes after it. This never hands back: control goes on. Both
clear at the first sign of heat, or when you switch control off.

### 6.6 A relay that stops taking commands

- **Out of reach** (unavailable for 5 minutes): an alarm and a repair issue; no hand-back; the
  command is sent again when the relay returns.
- **Never takes the command** in the first 3 tries: a repair issue. If it is the "off" or "on"
  that is not taken, control is blocked and the relay handed back.
- **Stops taking commands** during a session (about 15 minutes, three checks): a repair issue.
  If "off" is not taken, control is blocked — the boiler may keep heating — and the relay is
  handed back. If "on" is not taken, the house is not heated and the plugin keeps sending "on".
- **Switched by something else** (an automation, its button, a person): written back once; a
  second change within 24 hours makes the plugin step aside.

### 6.7 How control resumes

| Why control stopped | Control resumes |
|---|---|
| An alarm set to hand back (a latch) | when you confirm **Restore control** in the repair, or switch control off and on |
| Another controller (stepped aside) | when you confirm **Restore control** in the repair, or switch control off and on |
| "Heating off" or "on" ignored; a relay stops taking "off" | the same, after fixing it |
| An internal error | when you switch control off and on |
| Any other value ignored from the start | at the next session |
| Boiler link lost | by itself, after 60 seconds of fresh data (10 minutes after a second loss within an hour) |
| Relay out of reach | by itself, when the relay returns |
| The boiler's own fault | by itself, when the fault clears |
| No zone answers | by itself, when a zone answers |
| The plugin's own monitor failing | by itself, when it works again |
| A blocker: a missing setting, Home Assistant starting | by itself, once it is gone |
| The setpoint entity or heating switch missing from Home Assistant | by itself, once it is back |

VT's central boiler not set up, or its commands switching anything but the helper, is a blocker
too: control waits until you set it right in VT. After a start, control also waits until VT has
handed its thermostats to the plugin.

A setpoint entity or heating switch that Home Assistant no longer has — removed or disabled — is
a blocker too. Switching control on is refused at once. If control holds the boiler, it waits one
minute, as an integration that reloads brings its entities back within it. Then it stops writing
and hands the boiler back as far as it can: what cannot go through stays owed, with its alarm.
While Home Assistant starts, nothing is blocked for this: an integration may still be setting up.
Control resumes by itself once the entity is back.

A latch survives a restart and is named in one repair issue. An alarm with a hand-back reaction
that is already active when you switch control on blocks control at once.

### 6.8 Fresh data

A signal is fresh while its entity is available and, where it has an age limit, while its last
report is within that limit. Without a fresh flame and flow, control writes nothing and hands
back after five minutes ([A lost boiler link](#63-a-lost-boiler-link)); on a relay the limits
judge the monitor only, as control switches the relay by the relay's own state. The limits are
the plugin's own: there is no form for them, and you cannot change them. A limit is set for each
mapped signal and for the weather entity, from what the plugin sees of that source while it runs:

- **At first: no limit.** Only whether the entity is available counts, until the source is seen
  repeating an unchanged value at least four times in the run. Then the limit is five times its
  own rhythm and at least twice its second-longest pause, from 10 to 30 minutes for the boiler's
  signals and from 3 to 12 hours for the weather entity. A boiler signal that is only shown —
  the failed-ignition and flame-loss counts, a wired thermostat's room temperature — may get up
  to 12 hours: nothing that controls the boiler or raises an alarm reads its age. So a count that
  an automation reads once an hour gets 5 hours, and it is no signal problem between two reads.
  A source that reports only changes never gets one: a steady value is not a stale one, and a
  limit would stop control in steady weather.
- **After a restart** a source earns its limit again.
- **A limit stored by an earlier version** is dropped at the update.

Home Assistant writes an MQTT or ESPHome entity's value only when it changes, so its own report
time says nothing about a steady value. The interfaces repeat their values themselves — the OTGW
firmware at least every 60 seconds, EMS-ESP every 10 seconds by default — and on these two the
plugin listens to the device's MQTT messages (reading only) and takes them as the signals'
reports. A message counts only when it holds the value: an empty one never, and on EMS-ESP only
one that holds that value's own field (`curflowtemp` for the flow, for example). So a device that
keeps sending messages without a value lets its age run, and a value that froze goes stale.
EMS-ESP's hot-water values and the setpoint it sends have no field: Home Assistant's reports alone
judge them. The topics are asked with the connection: the OTGW firmware's top topic and node, or
EMS-ESP's base topic. With EMS-ESP's boiler publish time at 0 (changes only), nothing repeats.
On ESPHome the repeats come from `force_update: true` on its sensors ([5.7](#57-esphome-opentherm)).
The OpenTherm Gateway integration rewrites its entities on every report by itself.

<a id="alarms-and-repair-issues"></a>

## 7. Alarms and repair issues

The plugin tells you about problems in two ways:

- **Alarms** are binary sensors of the integration's device. Most only inform. Only the few named
  in [Safety and hand-back](#6-safety-and-hand-back) change control.
- **Repair issues** appear in Home Assistant under Settings → System → Repairs. Each says what
  happened and what to do, and closes by itself when its cause is gone.

**Which repair issues last.** An issue that is advice — from an analysis of the boiler's data, or
from a check of your settings — lasts. It stays through a reload, a settings save and a restart
of Home Assistant, and shows from Home Assistant's start. If you choose **Ignore**, it stays
ignored. It goes only when the plugin finds its cause gone, when you no longer pick the input it
rests on in the settings, or when you remove the integration. If the cause comes back after that,
it is a new issue, and it shows again. An input that is unavailable for a while changes nothing.

These issues are advice:

- the rooms that can never start the boiler alone
- short cycles in Versatile Thermostat
- the thermostats VT's central boiler leaves out
- the lowest water temperature's suggestion
- the boiler at its power limit (it goes when that burn ends: when the flame is seen off; while
  the flame is unknown it stays)
- hot water and heating told apart wrongly
- flow and return swapped
- the outdoor sensor reading like a room
- ESPHome sensors that do not repeat
- a heating circuit with no rooms
- the setup left unfinished
- the review of a changed default

The other issues tell what happens now: a hand-back owed, a blocker, a signal stuck now. Each
follows its own rule. Some go at a reload and come back at once while the cause holds.

**One issue per room, thermostat, sensor or circuit.** The rooms that can never start the boiler
alone and the short cycles in VT have one issue for each room. The thermostats VT's central
boiler leaves out have one for each thermostat, the ESPHome sensors that do not repeat one for
each sensor, and the heating circuits with no rooms one for each circuit. Ignoring one issue does
not hide another's: one added later gets its own issue, and it shows. Renaming a room keeps its
issue. A room or thermostat you remove, or disable in Home Assistant, loses its issue.

The lowest water temperature's suggestion is one issue. Its text follows who sets the water: the
plugin while control is switched on, else the boiler or its thermostat. The text changes in
place, so **Ignore** holds. A short hand-back, a lost link or Versatile Thermostat reloading
changes nothing. While nothing can be judged, for example with control off on a stand-alone
gateway, the issue stays as it is.

An alarm whose input is unknown keeps its last state for 60 minutes, then shows "unknown". An
unknown value never raises an alarm. Some alarms exist only when the signals they need are
mapped. The names below are the ones shown in Home Assistant in English.

### 7.1 Boiler and water

Alarms from the monitor. They inform; the plugin keeps heating.

| Alarm | Meaning | What to do |
|---|---|---|
| Water pressure low | below the "add water" level you set | add water as the manual says |
| Water pressure high | above the limit you set | see the repair issue below |
| Water pressure falling | falling by more than 0.2 bar, water temperature allowed for: the last day against days 4 to 8 before, read only at still moments, the flame off for 10 minutes. The pump's push raises the reading. So where its signal or the boiler's heating mode is mapped, moments with the pump standing and with it running are never compared. The standing ones come first, the running ones where those are too few — a pump that runs all season. Where the boiler burns nearly all day, the last 48 or 72 hours are taken for enough still moments. While it cannot be judged, it says how many still readings it has and needs | look for a leak |
| Flue gas too hot | above the limits you set — by default a warning above 90 °C, which a healthy condensing boiler stays below at full power, and an alarm above 100 °C, below plastic flues' 120 °C rating. For the warning, the flue-gas temperature in the boiler's technical data at full power with 80/60 °C water, plus 5 °C, fits it best | book a boiler service |
| Flue gas rising above return | flue gas hotter above the return than before: the last day against days 4 to 8 before, at like power — within one band of 10 modulation points, a rise of more than 5 °C. With no modulation signal, more than 10 °C, as power alone moves the difference by 10–23 °C | book a service |
| Frequent starts | the alarm: more starts in the last hour than the limit — 12, or 60 ÷ (your boiler's anti-cycling time + 2 min) where you give that time, never above 12; a warning: more than 6 an hour over the last 3 hours. It names the trigger of the starts and the likely cause ([4.3](#43-when-heating-goes-on-and-off)) | check VT's cycle (10–15 min for gas, at least 20 for oil), VT's thresholds and activation delay, the curve and the limits — as its cause says |
| Unstable ignition | 3 or more heating burns lost within a minute of ignition in one call for heat (within 15 minutes where the call is not known), hot-water draws not counted. The evidence for this rule is weak. Where you map the boiler's own counts of failed starts or of a flame signal too low (advanced, Boiler signals), the rule uses those counts instead. It then gives an alarm at a rise of 3 or more on either in a day — or of your boiler's ignition tries, where you give them. With those counts it also warns for a rise on 2 or more of the last 7 days | have it checked |
| Heating hysteresis drifting | the boiler's on/off band drifts over time: by more than 3 °C from the last day to days 4–8 before (a fault). Or it drifts over weeks — the last week's daily medians against those of the 3 weeks ending 3 weeks before, by more than 3 °C or twice the usual day-to-day scatter. That is a slow drift: about 1 °C a week shows. Its attribute says which. It is measured on the burner's own pauses while heat is asked for; where the burns end with VT's call — as under the plugin's control — such pauses hardly ever come, and it shows "does not apply" instead of staying unknown. While it cannot be judged, it says how many pauses it has and needs | have it checked |
| Low flow: valves closed, pump running | the pump runs and every room's way for the water is closed (5 % open or less). It comes after about 3 minutes with the burner burning, or about 5 minutes from the flame going out, about 8 minutes at most in all. A flame that is not known counts as out. Once given, the warning stays to the end of its stretch. It stops nothing by itself. A valve held open for the pump counts as open; a room on a relay is closed while its relay is off. If a room cannot be read, another one that is open clears the warning, and so does the pump's stop; otherwise it keeps its last state for an hour, then is unknown. It is not judged while the boiler heats hot water. What else keeps it from coming: [4.3](#start-only-with-enough-valves-open) | check valves or bypass; where water has another way, tick **Bypass or low-loss header**. How VT should call, by number or by power: [4.3](#start-only-with-enough-valves-open). With VT 14: **Keep the last valves open until the pump stops**, or the choice **Yes, hold heating and alarm** |
| Circuit water too hot | flow above the circuit's alarm temperature for its time (a circuit fed straight from the boiler: not while hot water is heated). The alarm and its text name the circuit | check its maximum |
| Long burn without warming | the burner on for 3 h — gaps of up to 30 min included, so a boiler that keeps stopping and starting counts too — and the rooms not warming. Told in full below the table. | water too cool: raise the curve; one room: that room; too hot: lower it — the curve, or on an on/off boiler its own water setting |
| Rooms keep calling | a room calling for 6 h without the boiler resting — the same rooms below their setpoints by 0.5 °C or more — more than a room controller's normal swing — or at VT's full demand, all that time. Rooms taking turns do not count. The boiler rests when nothing asks for heat for longer than one room-control period: the longest of VT's longest cycle, 10 minutes (one cycle at 6 an hour, BRE 2017) and your boiler's anti-cycling time where you give it. A pause while heat is still asked for is the boiler cycling, not a rest. Its attributes name the rooms, and its journal entry shows each room and since when it called, and a room whose thermometer is quiet — VT's last measurement older than its thermostat's safety delay — with how long (**Why**) | the water too cool for them, or their own controllers; see the long burn's reason |

**Long burn without warming**, in full:

- A run ends when the flame is off while nothing asks for heat, so one run is one request. The
  hours the tank charges do not count.
- A radiator room is judged over 3 h, an underfloor room over 6 h, as a floor answers slowly.
- A room whose target was just raised, or whose window is open or just closed, is left out until
  it is back. Back means less than 0.3 °C under its earlier temperature. It is left out for no
  more than 1 h, or 6 h for a floor.
- A window open more than 10 minutes in any room, longer than an ordinary airing (the
  Umweltbundesamt advises 5 to 10 minutes), pauses "water too cool" until it is closed and its
  room back. A room that fell short meanwhile is tagged "perhaps a neighbour's window".
- The alarm's reason says:
  - the water too cool for the rooms short — more than one room, or more than half of them
  - one room not warming (alone in an otherwise satisfied house: check its radiator or floor
    loop, its valve and its window; not the curve)
  - the boiler at its power limit (the flame on throughout, below its setpoint at high
    modulation)
  - or the water too hot

  The first two are named only where the flow reached its setpoint at least once in the last half
  hour, or stays above it with the boiler at its minimum.
- One reason per run: the reason named stays until another has been found for 30 minutes without
  a break, so rooms recovering in turn do not switch it back and forth. When the first comes back
  within the 30 minutes, the count starts again (ASHRAE Guideline 36: a fault must last 30
  minutes before it is reported, against false alarms).
- When the rule finds nothing, the alarm ends at once: no source gives a delay before an alarm
  clears.
- The alarm's **Why** names a room whose thermometer has gone quiet
  ([4.4](#44-the-water-temperature)), with how long ago VT measured it.
- Where VT reads a room's humidity from a sensor picked in its thermostat's settings, a room the
  alarm names whose humidity rose by more than 6 points within an hour is noted in the why.
  Such a rise may come from cooking, a bath, drying or airing. The 6 points are twice the
  accuracy makers give for common room sensors (±3 %), as two readings may each be off that much.
  The note changes nothing in the judgement.

Repair issues:

| Repair issue | Meaning and what to do |
|---|---|
| Heating water pressure is low: add water | below the "add water" level you set from the manual. Heating goes on; the boiler stops by itself if the pressure falls too far. Add water with the filling tap as the manual says, watching the gauge, then close the tap; if it keeps falling, look for a leak |
| Heating water pressure is high | above your alarm limit; heating goes on. Check that the filling tap is closed. To lower the pressure, let the system cool, then let a little water out at a radiator's bleed valve until the gauge shows the cold pressure from the manual. A pressure that jumps when heating runs points to the expansion vessel |
| Heating water pressure keeps falling | it fell over the last days, the water's temperature allowed for: risk of a leak. Look for drips at radiators, valves, the boiler and the safety valve's outlet; if you find none, have the system checked |
| Flue gas too hot | above your alarm limit; heating goes on, but the boiler's own flue protection may turn it down or lock it out. Book a service: heat exchanger, flue, condensate pipe, water circulation |
| Check your flue-gas warning: its default changed | after the update, where you had set your own flue-gas warning: the default is now 90 °C, as a healthy condensing boiler's flue gas reaches 77–86 °C at full power. Check your value against the boiler's technical data — the flue-gas temperature at full power with 80/60 °C water, plus 5 °C — then pick **Keep my value** (it is not asked again) or **Use the new default**. It also goes once you change the value in the settings (**Faults and safety**) |
| The boiler reports a fault that stops it | the plugin keeps heating off while the boiler reports it, and switches it on again once the fault clears. Read the fault on the boiler and follow its manual |
| The boiler keeps stopping at the lowest water temperature | in the coldest 2 K band of water setpoint seen in at least 20 burns over the last weeks, more than half of the heating burns stopped within minutes. The water was warm enough, yet rooms still asked for heat, and a warmer band did better. It names a lowest water temperature one 2 K step higher to set under **Boiler water temperature**: longer burns are likely, fewer starts are not guaranteed. Nothing changes until you change it ([12.12](#1212-boiler-water-temperature)) |
| The boiler keeps stopping at its lowest water temperature | the same, where the device sets the water itself: raise its lowest flow temperature, or its curve's foot point; the plugin changes nothing there |
| On the main curve's water the boiler keeps stopping at the lowest temperature | the same, counted only on the hours when the main curve's water was given, where some circuits have water of their own. Burns for those circuits do not count. Consider the lowest water temperature it names; nothing changes until you do |
| The boiler has a lowest water temperature of its own | the boiler does not go below the value it names, though the plugin asks for cooler water: it showed it after the test of a warmer value ([6.2](#62-changes-seen-from-outside)). Control goes on; in mild weather the boiler may stop and start more often. Raise **Lowest water temperature** to that value, or lower the boiler's own heating curve where that sets it. It goes when the read-back shows the plugin's request again |
| The boiler is at its power limit for … | 3 h of burning without a break at 90 % modulation or more, the water well below its setpoint, rooms short. Check that the boiler is set to its full heating power, and whether the house loses more heat than the boiler was sized for. Control changes nothing |

For pressure, your alarm limit must be below the safety valve's rating, printed on the valve.

**At the update to this version.** A flue-gas warning still at the old default, 85 °C, moves to the
new default, 90 °C, by itself, with no notice. A value you set yourself stays as it is; where it
judges your boiler — a condensing one with a flue-gas sensor — the repair issue above asks you once
to check it. With your alarm limit not above 90 °C, the old default stays too and the issue asks you
to change both in the settings (**Faults and safety**).

### 7.2 Control

Control alarms are named "Control: …".

| Alarm | Meaning |
|---|---|
| Control: write failed | a write did not go through; it is sent again every step |
| Control: the boiler ignores a command | a value was never taken; the alarm names the entity |
| Control: changed by another controller | something else wrote to the boiler |
| Control: hand-back failed | the hand-back has not been confirmed |
| Control: internal error | an error in the plugin stopped control |
| Control: the boiler's confirmation is missing | a setpoint not shown back for 5 minutes |
| Control: commands often lost | 3 lost commands within 24 hours (information) |
| No outdoor temperature (3 variants: the water follows the last reading until a given time, the last day's average, or the cold-day value; a repair issue) | neither the outdoor sensor nor the weather entity has given a temperature for 15 minutes while control runs; check both — it goes once a reading returns |
| No outdoor temperature to trust (the same 3 variants; a repair issue) | the same, but the plugin leaves the outdoor sensor out as stuck or reading too warm, and says which; the average then rests on the weather entity alone. Check both — it goes once the weather entity reads again or the sensor can be trusted again |
| Heating locked: a valve cannot be read | **Start only with enough valves open** holds heating, and a room that asks for heat has a valve or relay whose opening cannot be read (lost, or never told), or a circuit's "way is open" entity cannot be read. Such a valve counts as closed. It comes 2 minutes into the lock, 10 minutes after a start; the repair issue and the event `vtherm_smart_boiler_valve_lock` come with it. It goes once all it names can be read for 2 minutes, or the lock has been away for 10 ([4.3](#the-lock-a-valve-that-cannot-be-read)) |
| A held valve did not close | a room's valve was held open for the boiler's pump and does not read closed 10 minutes after the plugin first told it to close (where the pump's stop ends the hold, about 11 minutes after the pump). Or a late command may have shut a valve VT had opened. Until it closes, the radiator warms whenever the boiler heats. Look at the valve and its radio link; the repair issues below say more. It changes nothing in control ([4.3](#keep-the-last-valves-open-until-the-pump-stops)) |
| Control: no sign the boiler heats | heating on for 30 minutes with no flame or rise |
| Control: the monitor keeps failing | the plugin's monitor failed for 5 minutes; handed back |
| Control: mixed water too hot | a circuit behind a mixing valve the plugin runs: its mixed water above the circuit's highest water temperature by 2 °C for a minute. Control closes the valve, as far as it can, until the water is back at or below it ([4.10](#a-circuit-behind-a-mixing-valve)) |
| Control: mixed water's sensor lost | that circuit's mixed water cannot be read: unavailable, unknown or not reported for too long. Control closes the valve, as far as it can, until a reading returns; check the sensor |
| Control: circuit mixed by the boiler given back | the plugin no longer sets the water of the circuit the boiler mixes. It says why. The device did not report the plugin's water back. Another controller changes its water or its switch. The switch did not take the command. The boiler does not run it. The boiler says it has no second circuit. Its entity takes no water up to the circuit's highest. Its entities are not available, or the boiler has not said it has the circuit (`out_of_reach`). Or there is an error in the plugin. The other circuits go on. A repair issue names the circuit ([4.10](#a-circuit-the-boiler-mixes)) |
| Control: mixing valve does not close, boiler water capped | the mixed water still too hot 3 minutes after the close, or the valve cannot be told to close: a controller whose lowest temperature is above the circuit's highest. For a valve run by position with the sensor lost, also a close that has not gone out for 3 minutes where the last command left the valve open, or a last reported position still above 5 % after 3 minutes. The boiler's water is capped at that circuit's highest water temperature until it is over; check the valve and its actuator, the controller's range, and that the floor's safety limiter works |

Repair issues about control:

| Repair issue | Meaning and what to do |
|---|---|
| Heating is locked (2 variants: a valve or relay cannot be read, or a room never tells how far its valves are open) | the limit of open valves holds heating for a room that asks, as it cannot tell whether water can flow. It names the rooms, the valves, the circuits, the sum now and the sum needed. Check the device's battery, radio link and the device itself; heat comes back by itself. **Switch the limit of open valves off?** is the way out, and what it gives up is told on its page; it does not help with valves VT regulates itself ([4.3](#the-lock-a-valve-that-cannot-be-read)) |
| Heating is locked and a room is near freezing (2 variants, the same two) | the same, with a room near freezing that does not lift the limits (for instance it is unticked in **Rooms and limits**): act now, pipes may freeze. Open the valve by hand if you can ([Near freezing](#near-freezing-when-the-limits-do-not-hold)) |
| A valve cannot be read | a valve or relay has not been readable for 10 minutes, whether or not its room asks for heat. The limit counts it as closed, so heating may start later, or not at all if such a room calls alone. It goes once it can be read |
| Rooms have waited an hour for heat: too few valves open | for an hour the limit has held heating, while the rooms it names stayed 1 K or more below their setpoint, or their thermometer cannot be trusted. See to an unreadable valve first; else lower the start sum, give the room a larger opening in VT, or choose **No, alarm only** |
| A valve kept open for the boiler's pump did not close | 10 minutes after the plugin told the valve to close, it still does not read closed. The plugin goes on trying. Check the valve's power and its radio link, or close it by hand. It goes once the valve closes or VT moves it ([4.3](#keep-the-last-valves-open-until-the-pump-stops)) |
| A late command may have shut a valve | the plugin's closing may have reached the valve after VT had opened it again. The room may stay cold until VT moves the valve again. Raise the room's temperature until the valve opens, then set it back. It goes once the valve moves |
| A valve may have been left open | the plugin held a valve open, the valve did not read closed after that, and the plugin cannot make sure of it any more. It was switched off or removed meanwhile, the valve is gone from Home Assistant, VT no longer regulates it, or control does not run. The radiator may stay warm. Close the valve by hand. Or, where VT still regulates it, raise the room's temperature until the valve moves, then set it back: VT then closes it. The confirm button only dismisses the issue; it moves nothing. There is one issue per valve. It stays after the plugin is removed too, and goes by itself where the valve reads closed 2 minutes later, or once the plugin runs again and has seen the valve close or move |
| The limit of open valves cannot be used | a stored switch, sum, time or wait cannot be used: the limit is off and control runs as before. Set **Start only with enough valves open** again in **Control mode**; saving clears it |
| The least pause's settings cannot be used | a stored switch or number of minutes cannot be used: the pause is off and control runs as before. Set **Least pause after heating** again in **Control mode**; saving clears it |
| The boiler could not be handed back yet | its setpoint entity, heating switch or gateway does not take the hand-back. It is retried every minute; meanwhile the boiler may keep the last water temperature. Check that the device is available. Told in full below the table. |
| Another controller took the boiler after the hand-back | an automation, a device's program or another integration holds what the plugin had set. The hand-back counts as done, and the plugin does not write there again. Where a hand-back stops heating, the boiler heats only under that controller |
| Another controller writes to the boiler: control stepped aside | it changed the plugin's value again after the plugin wrote it back once. Stop it, then confirm **Restore control** in the repair (or switch control off and on). If it still writes, control steps aside again |
| Another controller switches the boiler: control stepped aside | the same, for a switch the plugin had not switched |
| Control stopped: the boiler does not take "heating off" | from the start of the session. Where a hand-back stops heating, the boiler does not heat until control resumes. Check the heating switch and the boiler's settings, then confirm **Restore control** in the repair (or switch control off and on) |
| Control stopped: the boiler does not take "heating on" | from the start of the session, or the entity that confirms the switch never showed it — that entity confirms the switch; it is not a status of whether the boiler heats now. The house is not heated until control resumes, frost protection included |
| The boiler ignores a value: control handed it back | your setting **Boiler ignores a value** says to hand back; the alarm "Control: the boiler ignores a command" names the entity. Check it and the boiler's settings, then confirm **Restore control** in the repair (or switch control off and on) |
| Control stays handed back after an earlier alarm | an earlier version handed back for an alarm that now only informs; confirm **Restore control** in the repair (or switch control off and on) |
| Control stopped after an error in the plugin | see the log; switch control off and on, and report it with the log if it comes back |
| Control stopped and the boiler does not heat | something blocks control (**Control state** lists it), and here a hand-back stops heating. It heats again when control resumes once the blocker is gone, or when you return the boiler to its own control. Frost protection rests on the boiler's own, if it has one |
| The boiler does not accept the command: the house is not heated | the water temperature the plugin writes has not been taken since the start of the session, and nothing else heats, frost protection included. The plugin keeps control and tries again at the next session — when you switch control off and on, or after a restart. Check the boiler's settings and the entities picked |
| The boiler does not show the plugin's water temperature | for 5 minutes the read-back has shown another value: the boiler may keep its own (a limit, a lock), or the read-back may be late or wrong. Control goes on without a hand-back. Check the boiler's maximum and the heating setpoint picked under **Heating** |
| The boiler does not take the plugin's water temperature: control stepped aside | the boiler held a warmer value and did not follow the warmer one the plugin asked for once ([6.2](#62-changes-seen-from-outside)), so the plugin handed the boiler back: a thermostat, its own control or another controller heats now, if any. It names the entity and the value. Causes to check: another controller that writes to the boiler; the boiler's own heating curve; a boiler that takes no water temperature from outside, as some do with their own curve switched off. Then switch control off and on |
| Choose the water for underfloor heating | a form, for a floor that shares a circuit straight from the boiler with radiators and whose water was never chosen: it follows the radiators' curve, also while it heats alone. Control goes on as before. It asks which water the floor gets then: leave it as it is (the main curve), a curve of its own or a fixed temperature. A floor's own water, and a limit above 55 °C, are confirmed on a step of their own. Any answer ends it ([4.10](#410-circuits-and-zones)) |
| High water limit for underfloor heating: … | a floor's highest water is above 55 °C and was never confirmed: that is the safety limit for the screed and the pipes, not a temperature for everyday use, for which 45 °C at most is advised. Control goes on with it. **Keep** it only if your installer agrees, or **Change the limit** ([4.10](#410-circuits-and-zones)) |
| Say which water the heating circuits get | a form, one for the whole entry: with two or more circuits fed straight from the boiler (control stays off until it is answered), or a circuit controlled by other automation (it works as before until you answer). For each circuit it asks its water — the main curve, a curve of its own or a fixed temperature —, the highest water where a floor lacks it, and for other automation whether the circuit has a mixer. The "Water temperature needed" entered before is shown and, on your yes, becomes the fixed temperature. Answered in part, it stays with the rest; a circuit removed meanwhile is dropped. It goes when every answer is in ([4.10](#410-circuits-and-zones)) |
| The circuit mixed by the boiler is given back | circuit 2 alone, for the reason it names (its device did not take the water, another controller writes to it, it is not shown active and so on). The boiler and its interface run that circuit on their own; the other circuits go on as before. Check the circuit's entities and the boiler. To try again, switch control off and on, or save the settings ([4.10](#a-circuit-the-boiler-mixes)) |
| The circuit mixed by the boiler cannot be set now | circuit 2's entities are not available, or the boiler has not said that it has a second circuit. Nothing but its "off" is written, and circuit 1 goes on. Told after 3 minutes. It sets the circuit by itself once the entities are there and the boiler says it has it ([4.10](#a-circuit-the-boiler-mixes)) |
| The circuit mixed by the boiler is not heated (4 variants: with or without the advice on a module that reported 0; the module's report confirmed or not) | EMS-ESP's mixing module: nothing takes the circuit over, so it is left at the lowest water temperature with its pump on, and its floor or radiators are not heated. Until the module reports that temperature, the boiler's water stays at or below this circuit's highest. The "could not confirm" variants say to set the module yourself, the lowest water and its pump on. The 0 variants say to answer "No" to whether the pump's command carries the setpoint, where the module shows no water while its pump is off; saving tries again. Check the module and its entities, then switch control off and on |
| The circuit mixed by the boiler could not be handed back yet | circuit 2's device may keep the last water the plugin set, or a mixing module's pump may stay off. The plugin tries again by itself, three writes of the lowest water to a module at most. Set the circuit on the device yourself — the lowest water, and the module's pump on — then confirm; also if the device is gone for good |
| No sign the boiler heats | heating on for 30 minutes while a room calls (not judged during a hot-water draw and for 2 minutes after it), with no flame or rise in the flow and the water below its setpoint ([6.5](#65-no-sign-the-boiler-heats)). Check for a lockout, summer mode, heating switched off on the panel or in the maker's app, or no gas. Control goes on without a hand-back |
| Control waits for the gateway's confirmation | the heating setpoint the boiler received (picked under **Heating**; on the gateway its "Control setpoint 1") has shown no value for 5 minutes. Without it the plugin could never see a hand-back get through, so it does not take the boiler |
| The control settings cannot be used | control is off and the monitor keeps running; the log names the setting. Set control up again in the settings |
| Control waits: is the boiler low-temperature or standard? | the settings say the boiler does not condense, but not which kind. Answer in its form, with the lowest water from the boiler's manual ([4.4](#44-the-water-temperature)); a value stored before is used only once you confirm it. Monitoring goes on |
| Some alarm reactions are no longer offered | those alarms now only inform; the plugin stops heating only while the boiler itself reports a fault that stops it |
| Boiler water too low for a mixing valve | a warning, one for each circuit behind a mixing valve the plugin runs: its highest water temperature plus its excess (5 °C at first) is above the boiler's highest water temperature, or the straight circuit's. On the coldest days that circuit may stay short. Raise that maximum if the installation allows it, or lower the mixed circuit's. It is checked at each start of the plugin, after a settings save too, and goes at its stop |
| The mixing valve's controller cannot go low enough | a warning, one for each circuit behind a mixing valve the plugin runs whose controller's lowest temperature is above the circuit's highest water temperature. It comes after a minute with control on. The plugin can neither set the circuit's temperature there nor close the valve through it; at most it asks for the controller's lowest. The mixed water may get too hot. Its sensor may be lost while the controller asks for more than the highest value. Then the boiler's water is held at the highest value instead, so the radiators on the same boiler get cooler water too. Put the controller's range right, so that it takes values below the highest water temperature, and check the temperature it is set to. It goes by itself |
| Set the mixing valve's controller back by hand | a mixing valve's controller the plugin held, whose hand-back failed or was never made, and the plugin no longer drives it. The plugin does not write there now. Set the controller to the temperature the issue names, or to another that suits its circuit. The named temperature is the one it had before control, never above the circuit's highest water temperature. Where that is not known, for example for a valve held by an earlier version, the issue asks for a temperature that suits the circuit, never above the highest the floor or the radiators may get. There is one issue per valve, and it stays until you confirm it. After a restart it comes back only if it was lost, for example by a power cut before Home Assistant had saved it. It also goes by itself where a circuit takes the valve back |
| Close the mixing valve by hand | the same for a valve driven by position: it may stay part open with nothing regulating it, and the circuit behind it, a floor for example, may get water that is too hot; only its own safety limiter protects it. Close it by hand, or give it to a controller of its own, then confirm in the issue. There is one issue per valve, and it stays until you confirm it. After a restart it comes back only if it was lost, for example by a power cut before Home Assistant had saved it |

**The boiler could not be handed back yet**, in full:

- If you returned the boiler to its own control by hand, or the device is gone for good, confirm
  in the issue. The plugin stops retrying, forgets what it owed, and the settings accept another
  device.
- Where the connection or its devices changed in the settings since the plugin took the boiler,
  the hand-back still goes to the device that took it. In that case, control takes the boiler
  through the new settings only once the hand-back is done or confirmed (**Control state**: **The
  boiler is first handed back through the connection it was taken with**).
- Right after a restart or a reload the issue can show for about a minute, where the boiler's
  device did not confirm the hand-back before the stop ended. It goes by itself once the
  hand-back is confirmed or control takes the boiler again, and the journal shows **Hand-back
  sent, not confirmed yet** at the stop.

**Control** also names the setup answers that keep control off: monitoring only, a control or a
topology that does not fit the boiler's connection, and on ESPHome the safe start not confirmed.
It also names:

- a boiler connection that no checked device file of the plugin describes: that connection stays
  at monitoring only until a plugin update (§7.5)
- an entity that control writes or reads and that is also one of your hot-water entities
  ([4.8](#48-hot-water)): control stays off until you pick a separate entity for each
- a read-back that has another role in the settings — a circuit's sensor, the weather, VT's
  helper or thresholds, another entity of control's ([12.4](#124-heating)): control stays off
  until you pick a separate entity for each

For a circuit behind a mixing valve the plugin runs ([4.10](#a-circuit-behind-a-mixing-valve)),
control names:

- a setting missing — the highest water temperature, its water, the mixed water's sensor or the
  valve's entity (`mixing_incomplete`)
- an entity of it with another role — the boiler's flow, another circuit's, a room or an entity
  control writes (`mixing_entity_in_two_roles`)
- such a circuit on a relay, which sets no water temperature (`mixing_on_relay`)
- a floor on it without its safety limiter confirmed (`mixing_floor_limiter_not_confirmed`)

Control stays off until each of these is put right in the circuit's form; the monitor keeps
running.

For circuits that get their own water, control also names, always with the circuit's name:

- no heating circuit is set up (`one_direct_circuit_only`)
- several circuits straight from the boiler, and not said which water each needs
  (`circuits_water_not_answered`)
- a circuit's own water not set in full: a curve without its slope, or a fixed temperature
  without its value (`circuit_water_incomplete`)
- a floor on a circuit without a mixer, with no highest water temperature or no answer to
  whether it feeds a floor (`underfloor_not_answered`)

For a circuit the boiler mixes ([4.10](#a-circuit-the-boiler-mixes)), each with its own reason:

- the OpenTherm Gateway cannot set a second circuit yet (`second_circuit_gateway_faulty`)
- the connection cannot set it: DIYLess, the boiler's own module, an entity you pick, the relay
  (`second_circuit_not_settable`)
- not said whether a control unit of the boiler runs the circuit
  (`second_circuit_control_unit_not_answered`), or one does
  (`second_circuit_control_unit`): enter it as **Controlled by other automation**
- an entity of the circuit is missing or does not fit (`second_circuit_entities`)
- not said whether it feeds a floor (`second_circuit_floor_not_answered`), or a floor without its
  highest water (`second_circuit_without_max_flow`)
- more than one such circuit (`second_circuit_two`)

A failure while control runs gives back circuit 2 alone and blocks nothing else. A boiler that
does not say it has a second circuit blocks nothing either ([4.10](#a-circuit-the-boiler-mixes)).

### 7.3 Zones

| Alarm | Meaning |
|---|---|
| Control: handed back while a room is near freezing | a room below 5 °C while nothing heats: frost protection rests on the boiler's own |
| Control: no zone answers | no zone known: nothing can ask for heat |
| Control: VT's decision unknown | VT's helper is neither on nor off: nothing can ask for heat |
| VT gets nothing new from the outdoor sensor | a warning: VT's outdoor clock for a room over switches or valves is old. Either the sensor is gone for half of VT's safety delay while a room asks for much heat, or VT has already cut such a room to its low share. Its attributes `sensors`, `silent_since` and `rooms_held` name the sensors, since when, and the rooms VT has cut. Information only ([4.11](#411-beside-vts-zone-algorithms)) |

| Repair issue | Meaning and what to do |
|---|---|
| Versatile Thermostat gives no answer (3 variants) | no room answers, so nothing can ask for heat. Check that VT is loaded, its thermostats are on, and they are the ones in the plugin's settings |
| Versatile Thermostat's decision is unknown (2 variants) | the helper VT's central boiler switches has been neither on nor off for ten minutes: the plugin keeps heating off, or hands the boiler back to its thermostat or its own room controller. Check that the helper exists and that VT's central boiler switches it |
| Versatile Thermostat's central boiler switches something other than the helper | its commands must switch only the helper picked in the plugin: the activation command turning it on, the deactivation command turning it off. Two controllers must never drive the boiler, so control waits. If what it switches is the boiler's relay, pick that as the relay in the plugin's control settings |
| Set the heat-call thresholds in Versatile Thermostat | after an update: the plugin's own heat-call settings are gone, and the issue names yours. Set VT's device-count and power thresholds and its activation delay; VT has no valve-opening threshold |
| The outdoor cut-off is on at … | after an update, with control on: central heating now stays off above the threshold. Acknowledge it, or change the threshold or switch the option off in **Control mode** ([The outdoor cut-off](#the-outdoor-cut-off)) |
| The outdoor cut-off's settings cannot be used | a stored threshold, band or switch is unusable: the cut-off is off and control runs as before. Set the cut-off again in **Control mode**; saving clears the issue |
| Frost protection is now Versatile Thermostat's alone | after an update: give every thermostat a frost preset in VT, or use VT's central mode "Frost protection", and keep VT's central boiler's two commands on the helper. VT's "Stopped" heats nothing, not even against frost |
| The heating circuit … has no rooms | one issue per circuit, with several circuits: the plugin cannot tell when it needs heat, and shows no critical room for it. Add its rooms, or remove the circuit |
| Underfloor heating without a water limit | an unmixed floor with no highest water temperature: control stays off. Enter the floor's limit from its installer or manual ([4.10](#410-circuits-and-zones)); it only caps what the plugin sends, so fit a separate temperature limiter on the floor's supply |
| Underfloor heating without a mixer: not answered | a circuit without a mixer — fed straight from the boiler, run by other automation without a mixer, or mixed through the boiler — whose settings do not say whether it feeds underfloor loops without their own mixer: control stays off. Answer "Yes" or "No" in each circuit's settings; with "Yes", enter its highest water temperature |
| VT has nothing new from the outdoor sensor: rooms may go cold | the alarm above, as a repair issue. It names the sensor, since when VT has had no new value, and the rooms VT has cut so far. Check the sensor, its battery and its link. If it works and only its value stands still, set a longer safety delay in VT's advanced settings; a sensor that really failed is then noticed later. It goes at the latest with the sensor's next new value. The issue "No outdoor temperature" beside it is about the heating water |
| Versatile Thermostat gives nothing of some rooms | for 10 minutes VT has given nothing of the rooms it names, while at least one other room is known (with none known, the repair above stands alone). The plugin treats them as rooms that do not call, so the water is set for the other rooms only: where only a floor heats, it may be cooler than the radiators need. Nothing is changed in the boiler. Check that these thermostats are loaded and on; the issue goes by itself once they answer or leave. If it is on purpose, untick **Used by central boiler** for the thermostat in VT, then mark it **Outside the boiler on purpose** in its circuit. Not raised while Home Assistant starts, in the plugin's first minutes, or for a room marked outside the boiler on purpose |
| Short cycles in Versatile Thermostat for …: many boiler starts | one issue per room: set the room's cycle in VT to at least the minutes it names (10 for gas, 20 for oil), and VT's minimal activation to at least the seconds it names (60, 240) — why: [4.3](#43-when-heating-goes-on-and-off). The plugin changes nothing in VT |
| Versatile Thermostat is too old for the plugin | older than the oldest version the plugin supports, or it cannot load the plugin's feature manager: VT cannot hand its thermostats over. Update VT; control is blocked meanwhile |
| Reload Versatile Thermostat once | at a first installation while VT runs: restart Home Assistant or reload VT's entries; until then the plugin knows no room. Its "Submit" checks again; the issue also goes by itself as soon as a thermostat comes |
| Versatile Thermostat's central boiler leaves out … | one issue per thermostat: it never makes the boiler heat. Tick "Used by central boiler" in VT if this boiler heats its room. A thermostat left out on purpose (a bypass) is marked with its issue's **Fix**, or in its circuit's form (§4.10). Such a thermostat gets its circuit's water, never asks for heat and is named no more, and the circuit's settings undo it. A parent over other VT thermostats is never named |
| … can never start the boiler alone | one issue per room: VT's central boiler never starts the boiler for this room on its own: it gets heat only while another room calls. It names the room and its entity, and how long it waited at full demand over the last 7 days while the boiler was not called (VT's activation delay left out). It also names VT's two thresholds and the room's power and devices in VT. It comes once the room has waited 3 hours in that week, only with both of VT's thresholds picked, and goes once the room can start the boiler alone. The plugin changes nothing in VT: lower a threshold there, or leave the room to heat with the others ([4.3](#rooms-that-cannot-start-the-boiler-alone)) |
| A circuit has asked for heat for a day without a break | a circuit's **Circuit asks for heat** entity read on for over 24 hours without a break; a stretch unavailable is no break. The issue names each such circuit and its entity. The boiler still heats for it: the plugin changes nothing. Likely an automation that never turns the entity off, or an entity that means something else: check the automation, or pick another entity in the circuit's settings. The issue goes once the entity reads off |

"3 variants": the boiler does not heat, or it is back on its own control (its thermostat or its
own room controller), or the plugin only monitors.

### 7.4 Connection

When "Signals" is off, its attributes name the signal with the problem.

| Alarm | Meaning |
|---|---|
| Signals | on (connected) while flame and flow, or the relay, are known and fresh |
| Control: boiler link lost | flame or flow not fresh for 5 minutes within 10; handed back |
| Control: relay out of reach | the relay unavailable for 5 minutes; no hand-back |
| Outdoor sensor problem | the outdoor sensor is stuck, far from the weather entity, or shows the weather entity's own value |
| Control: outdoor sensor left out | on while the plugin keeps the outdoor sensor out as stuck or reading too warm; control uses the weather entity or a fallback instead. Its attributes `reason` (stuck, or reading too warm) and `since` say why and from when. Not on for a sensor that reads colder than the weather entity: that one is used |

| Repair issue | Meaning and what to do |
|---|---|
| The boiler's data is lost: control handed it back | flame or flow not fresh for 5 minutes within 10: nothing is written without fresh data. Check the device, its link and the flame and flow entities; control resumes once the data is fresh for a minute |
| The relay cannot be reached (4 variants) | out of reach for 5 minutes. The plugin sends its command again once it is back; meanwhile you can switch it in its own app or page. Until then it stays as it was, or does what its own settings say after a power cut. Each variant names what you declared: off (the boiler waits off), on or its last state (the boiler may heat without control), or not known |
| The relay does not take the command | three tries this session failed: control stops until you switch it off and on, and the plugin tries again when control next takes the boiler. In the "off" variant the boiler may keep heating |
| The relay has stopped taking commands (two variants) | for about 15 minutes — three checks — it showed none of the plugin's commands. Not "on": the house is not heated, frost protection included; the plugin sends "on" again at every check. Not "off": the boiler may keep heating and control stops; the relay was set once to its state after hand-back, which cannot be relied on either |
| Something else switches the relay: control stepped aside | an automation, its button, a person, or restarts it does not report. The plugin switched it once to its state after hand-back and leaves it alone. Declare its state after a power cut and its timer, then confirm **Restore control** in the repair (or switch control off and on) |
| The relay switches itself off every few minutes: control stepped aside | its own timer (auto-off, "inching") or an automation; a timer that short starts the boiler each time, so at the fourth within a day the plugin steps aside. Set the timer to at least 30 min, or switch it off, and declare it |
| Control stopped: the relay does not take "off", Control stopped: the relay does not take "on" | from the start of the session; the relay was set once to its state after hand-back, which cannot be relied on either, and the monitor keeps running. Check it, then confirm **Restore control** in the repair (or switch control off and on) |
| Control stopped: the relay stopped taking "off" | the same, after it took commands earlier in the session |
| The relay keeps switching off a fixed time after "on" | while its timer is "I don't know": its own timer or an automation such as a "maximum run time", which look the same. The plugin switches it on again at once, no longer counts these, and repeats "on" at least every half of that time. Read the timer's length in the relay's own settings and declare it, or change the automation |
| The boiler does not heat while control is off | the relay rests off while rooms call or are near freezing: switch control on, change the relay's state after hand-back, or switch the relay in its own app |
| Say what is wired to the gateway's thermostat terminals | answer it under **Boiler interface**; without a thermostat the boiler does not heat meanwhile |
| The wall thermostat would keep the house cool after a hand-back | its setting is below 18 °C, the lowest the WHO advises indoors in the cold season: raise it |
| The wall thermostat reports no setpoint | check its setting and program, and that its setpoint, picked under **Wired thermostat**, reports |
| An entity the plugin uses is gone | pick another one in the settings; until then the plugin works without it |
| The ESPHome sensor … does not repeat unchanged values | one issue per sensor. Home Assistant writes an ESPHome sensor only on a change unless the ESP sends it with `force_update: true`; without it a steady value cannot be told from a frozen one, and the sensor is judged by availability alone. Add `force_update: true` to it on the ESP |
| Hot water active has been on for hours | **Hot water (DHW) active** read on for over 2 hours without a break, longer than any real draw: likely **Hot water enabled** picked for it, or a stuck sensor. Until it reads off, control no longer takes it for hot water: it sorts the boiler's read-back again ([4.8](#48-hot-water)). Pick the boiler's own "hot water active" |
| Heating active stays off while the boiler burns | the flame burnt for over 2 hours without a break while **Heating active** read off, with no hot-water signal to tell: likely an entity the boiler never sets, or a stuck sensor. Control no longer takes such a burn for hot water; the issue goes once heating active reads on. Check it, or clear it |
| Flow and return temperatures look swapped | while the boiler heated, the return read more than 5 °C above the flow for over an hour of burning within the last day, the flow never more than 5 °C above it in between. While a boiler heats, the water leaving it is never cooler than the water coming back; a boiler's own sensors may differ by up to 4 °C (its maker states ±2 °C each). The first 10 minutes of each burn, hot water and the 2 minutes after it are not judged. The two entities are likely swapped, or the return entity reads something else: check **Flow temperature** and **Return temperature** under **Heating**, and where the sensors sit. The plugin changes nothing; the issue goes once the flow reads more than 5 °C above the return while the boiler heats |
| The outdoor sensor reads like a room | over the last day, nearly all the time (95 %), the outdoor sensor stayed within 3 °C of the rooms' mean temperature and at or above 15.5 °C, while the house asked for heat for at least 6 hours. Above about 15.5 °C outside a house needs no heating (the base of UK degree days), so a real outdoor sensor would have read colder. It is likely an indoor sensor: check **Outdoor temperature sensor** under **Heating**, and that it hangs outdoors, out of the sun. The plugin changes nothing; a day without heating asked keeps the issue, and it goes once the readings leave the rooms' range |
| The outdoor sensor reads like a room, far from the weather | the same within the rooms' range, while the weather entity read more than 6 °C away on average over the day — the plugin's own limit for a sensor far from the weather. An indoor sensor, or a weather entity for another place: check both. While the sensor reads far warmer than the weather entity, the heating curve already uses the weather entity instead. It goes once the readings leave the rooms' range or come within 6 °C of the weather |

### 7.5 Monitor and the plugin itself

| Repair issue | Meaning and what to do |
|---|---|
| The plugin's monitor keeps failing: control handed the boiler back | for 5 minutes, an error in the plugin (the log has it). Control resumes by itself once the monitor works again |
| The plugin's monitor failed for a while; control is back | report it with the log if it recurs |
| The plugin did not start: the house is not heated | here a hand-back stops heating (a gateway without a thermostat, a hand-back value that stops heating, or a relay resting "off"). Read the entry's error in Settings → Devices & services, fix it and reload the entry; heat by other means meanwhile |
| The plugin did not start: the house may not be heated | its settings cannot be read, so it cannot tell what the boiler does without it. Read the error, fix it and reload the entry; check the boiler |
| The plugin's memory of the boiler could not be read | the file where it remembers whether it holds the boiler is missing or damaged. It hands back first, where its settings allow; the issue goes once the boiler shows that hand-back, and control then works as usual |
| The plugin cannot save its memory of the boiler | a full disk or read-only storage (the log has the error). Control does not take the boiler, as a restart could forget what it wrote; the plugin tries every minute, and control resumes once saving has worked for a few minutes |
| The boiler may still hold a value from Smart Boiler | hand back by hand: reset the setpoint entity, or clear the gateway's overrides |
| Hot water and heating may be told apart wrongly | the gas counted as hot water changes with the outdoor temperature, while hot water is used about the same all year. So some heating burns may count as hot water, or the other way round. The building's heat loss and the gas per degree-day take the same error. Check the hot-water and heating signals. Information only; it goes once the hot-water gas no longer follows the weather |
| A modulation cap may still limit the boiler | an earlier version may have left a cap, and the plugin no longer removes it ([4.13](#413-a-modulation-cap-left-by-an-earlier-version)). On an OpenTherm Gateway, clear its override (the action "Set maximum modulation", level −1) or switch it off and on; elsewhere set the device's maximum modulation back to its own value, usually 100 %. Then ignore the message |
| A device file of the plugin failed its check | a file that came with the plugin, which says what a boiler connection can do, did not pass its check. The connections it describes stay at monitoring only until a plugin update fixes the file: control does not run for them, and where control ran, it handed the boiler back. **Control mode** keeps the mode you saved, with a note that control waits for the device file; you can still switch control off there, and a save keeps the mode. Once the file is fixed, control comes back as you left it. Update or reinstall the plugin; if the notice stays, tell the plugin's author |
| Device files of the plugin are missing | the plugin's folder of device files holds none, or fewer than come with the plugin — an update may have stopped halfway. The notice names the folder and the connections no file there describes: they stay at monitoring only until their files are back, control is not offered for them, and where control ran, it handed the boiler back. Update or reinstall the plugin; if the notice stays, tell the plugin's author |
| Smart Boiler's setup is not finished | sections left for later run with their defaults, and control stays off where they are needed: confirm each in the settings and choose **Save and finish**. A circuit's rooms can be picked once Versatile Thermostat has handed them over |
| The hot-water setpoint has not been put back yet | after the update: the plugin's former built-in "heat now" left the hot-water setpoint raised. After the update, the first start's one write did not bring the setpoint back as the boiler confirms it within 2 minutes — or your entity stayed away for 5 minutes, or the old run had spent its 3 tries. It names your entity and the value, in the entity's unit. Set it yourself, there or at the boiler; nothing more is written, and the issue goes once the value is back |
| The hot-water setpoint may still be raised | the integration was removed before a setpoint the former built-in "heat now" raised was back: set the value it names yourself |

"The boiler may still hold a value" and "may still be raised" appear after the integration was
removed before it could finish its cleanup.

<a id="state-diagram"></a>

## 8. State diagram of control

The diagram shows the states control goes through and what moves it from one to the next. It
follows the table "How control resumes" in
[`docs/en/specification/scope.md`, §7](../specification/scope.md#7-features-by-stage) and
[How control resumes](#67-how-control-resumes) above.

```mermaid
stateDiagram-v2
    state "Monitoring only (control off)" as Monitoring
    state "Control on, not allowed or waiting for data" as Waiting
    state "Handed back, resumes by itself" as HandedBack
    state "Latched, handed back" as Latched

    [*] --> Monitoring
    Monitoring --> Waiting: you switch control on
    Waiting --> Controlling: no blocker left, recognition period over

    state Controlling {
        state "Idle (heating off)" as Idle
        state "Heating" as Heating
        state "Fallback setpoint" as Fallback
        state "Boiler fault: heating off" as BoilerFault
        [*] --> Idle
        Idle --> Heating: VT's helper on, or a circuit asks
        Heating --> Idle: demand gone
        Idle --> Fallback: heat asked, outdoor temperature unknown
        Heating --> Fallback: outdoor temperature lost
        Fallback --> Heating: outdoor temperature back
        Fallback --> Idle: demand gone
        Idle --> BoilerFault: the boiler reports its fault
        Heating --> BoilerFault: the boiler reports its fault
        Fallback --> BoilerFault: the boiler reports its fault
        BoilerFault --> Idle: the fault clears, no demand
        BoilerFault --> Heating: the fault clears, heat still asked
    }

    Controlling --> HandedBack: link lost, no zone answers, monitor failing
    Controlling --> Waiting: a blocker (nothing written, handed back once)
    HandedBack --> Controlling: the cause is gone
    Controlling --> Latched: another controller, heating off or on ignored
    Controlling --> Latched: an alarm set to hand back, an internal error
    Latched --> Controlling: you confirm Restore control in the repair
    Controlling --> Monitoring: you switch control off, hand-back
    HandedBack --> Monitoring: you switch control off
    Latched --> Monitoring: you switch control off, then on again to resume
    Waiting --> Monitoring: you switch control off
```

Notes on the diagram:

- The sensor **Control state** has eight states. **Off** is "Monitoring only". **Not allowed**
  is a blocker (a missing setting, VT's central boiler not set up or switching the boiler itself,
  Home Assistant starting): control writes nothing, and hands the boiler back once where it was
  controlling. **Waiting for data** is a stale boiler link, a read-back not yet known, and the
  recognition period after a start. A command the plugin held before a restart is kept or
  restored at once, without waiting. **Handed back** is the boiler given back to its own control.
  Inside "Controlling" the states are **Idle**, **Heating** and **Fallback setpoint**.
- **Fallback setpoint** shows while heat is wanted and the outdoor temperature is unknown (the
  curve is then taken at its design point, see [4.4](#44-the-water-temperature)). Never with a
  relay: there the boiler sets its own water temperature.
- **No zone answers** hands the boiler back only where a working thermostat or room controller
  takes over; without one, the plugin keeps heating off instead (see
  [After a restart](#47-after-a-restart)).
- **Boiler fault: heating off** is the boiler's own fault: heating is kept off, with no
  hand-back and no latch, until the fault clears.
- **A relay out of reach** is not drawn either: there is no hand-back, and the command is sent
  again when the relay returns.
- Nothing brings a latch back by itself. The button **Restore control** in its repair issue
  does what switching control off and on does, in one step. It never forces heat: every
  blocker and every limit still judge the next step.
- A value the boiler ignores from the start (other than heating off or on) is left out for the
  session and written again at the next one.

<a id="entities"></a>

## 9. Entities

All belong to one device, named as you named the entry ("Boiler" by default). A monitor entity
exists only while the signals it needs are mapped; the sensor **Features** says which are
inactive and why. Some are hidden by default (marked *hidden*); **Forecast snapshots** is
disabled by default.

**Monitor**

| Entity | What it shows |
|---|---|
| Heating starts per hour | burner starts for heating, per hour over the last 24 h; burns that may have been hot water apart |
| Median heating burn | the typical length of a heating burn: the middle one, or with an even count the mean of the two middle ones |
| Heating burner hours (24 h) *hidden* | burner hours for heating in the last 24 h |
| Short heating burns *hidden* | the share of heating burns shorter than the short-burn length (10 min by default); the share under 3 minutes in its attributes |
| Condensing share | the share of heating burn time with the return below the fuel's line (55 °C natural gas, 51 °C LPG, 47 °C oil) |
| Degree-days (7 days) *hidden* | the week's degree-days, from the heating threshold |
| Gas per degree-day | gas per degree-day over the last 7 days, measured with a gas meter you map, else estimated; none in a week under 14 degree-days |
| Use against yesterday *hidden* | the change in use against the day before, split into weather, hot water, room targets (the rooms' mean target temperature) and the rest — the rest marked when it is normal day-to-day variation |
| Diagnosis | fine, worth a look, or not enough data yet — with its reasons, the figures beside them and the days each covers, the days under control it covers, whether it is still provisional and why, the method the starts were judged by (`plain` or `season`), and the days read back from before monitoring began |
| Signal problems | how many mapped signals have a problem; each one's health in the attributes |
| Features | how many features are inactive now, and why |
| Building loss coefficient, Building heating threshold *hidden* | the building values in use — measured, or the default — with their source; a measured loss with its likely range. A value counts from 21 heating days and a range of ±50 % or less. Until then the heat loss shows an early value with the source `early`, or is `unknown` until there is one. Check `source` in an automation: nothing uses an early value. The threshold stays at 15 °C, with the days' own value in `early`. Attributes: `heating_days`, `heating_days_needed`, `outdoor_spread`, `outdoor_spread_needed`, `waits_for` (`days`, `spread` or `accuracy`), `accuracy` (the loss's in %, the threshold's in K), `likely_range`; and, while a reset can be undone, `reset_at`, `reset_days_before` and `reset_days_since` |
| Minimum flow temperature for mild weather | the flow temperature below which the radiators cannot take the boiler's minimum output, so on mild days the boiler keeps stopping and starting; a value to consider for the curve's lowest water temperature, never set by the plugin. Its card says why it proposes nothing now: too few complete heating burns counted, a signal missing, burns long enough, short at every water temperature (`short_everywhere`), or nothing to suggest. It is judged by 2 K bands of the water setpoint ([12.12](#1212-boiler-water-temperature)); attributes `reference` and `reference_to` (the judged band), `bands` (each with its burns and short burns), `band_burns_needed` (20), and `estimate_from_power` with the outdoor temperature it was read at, `estimate_outdoor` |
| Forecast snapshots *disabled* | how many recorded forecasts are kept, for later releases |
| Critical zone, circuit … | per circuit, the zone whose own controller works hardest now; never a room whose temperature is not trusted, nor one with its window open — by its sensor, VT's automatic detection or VT holding it off — nor one still warming back after the window closes, until it is less than 0.3 °C under its target (exactly 0.3 °C under is still short) or has risen less than 0.2 °C in 30 minutes |
| Signals | on while flame and flow (and a relay) are known and fresh |
| Outdoor sensor problem *hidden* | the boiler's outdoor sensor is stuck or disagrees with the weather entity, or shows the weather entity's own value (a template falling back to the forecast, say) |
| Long burn without warming | the burner on for 3 h (short gaps included) without the rooms warming, with the likely reason ([7.1](#71-boiler-and-water)) |
| Since the boiler last stopped | hours since the boiler last rested: the flame off while nothing asked for heat (VT's call off, or the boiler's heating setpoint no warmer than the rooms' targets) for longer than one room-control period — the longest of VT's longest cycle, 10 minutes and your boiler's anti-cycling time where you give it. A flame-off while heat is still asked for is the boiler cycling, never a stop. 0 while stopped; "at least" where the history kept holds no stop, or where the call was not known through a pause that might have been one; unknown where the call is not known at all. A long flame-off while heat is still asked for is not judged apart: with water far too cold, the boiler waits for its water to cool before it lights again, so the pause is long while the rooms still take heat, slowly — its length alone cannot tell |
| Rooms active (24 h) | how much of the last day at least one room was active as VT shows it (its heater or valve active), and how much VT called the boiler: VT counts a valve held part open as active, so this shows why the boiler may hardly stop |
| Rooms keep calling | the same rooms short for 6 h while the boiler never rested |
| Alarms (binary sensors, on = problem) | one per check: water pressure, flue gas, starts, ignition, low flow, a circuit's water too hot and the others, and VT's silent outdoor sensor — the [alarm table](#7-alarms-and-repair-issues). The three early warnings (water pressure falling, flue gas rising above return, heating hysteresis drifting) are *hidden* |

**Control**

| Entity | What it shows or does |
|---|---|
| Control | whether control is on; it switches nothing (control is switched in the options). Its attributes say what blocks it, what a hand-back does in your installation (**On hand-back**) and what happens while Home Assistant is down (**If Home Assistant is down**): where the gateway stops heating at a hand-back, it drops the plugin's setpoint about a minute after Home Assistant stops, and the boiler heats again only once control resumes |
| Control state | off, not allowed, handed back, waiting for data, heating, idle, fallback setpoint or boiler fault — with its reasons; the outdoor temperature the water was decided with; the hold of VT's "off" in force and where it comes from ([4.3](#43-when-heating-goes-on-and-off)); each circuit behind a mixing valve the plugin runs, in `mixing_circuits` ([4.10](#a-circuit-behind-a-mixing-valve)); whose water the boiler gives, in `water_basis` (`calling`, `held` or `nobody`), `water_groups` (circuit IDs, or `main`), `water_rooms` and `water_unknown_rooms` (climate entities), where a mixing valve the plugin runs or any circuit's own water exists ([4.4](#44-the-water-temperature)); the test of a warmer value while it runs, `setpoint_probe` (`raised` or `returning`) with `setpoint_probe_value`, and the boiler's own lowest water in `boiler_lowest_water` ([6.2](#62-changes-seen-from-outside)); the circuit the boiler mixes in `second_circuit` (its phase, target, read-back and fault, [4.10](#a-circuit-the-boiler-mixes)) |
| Control flow setpoint | the setpoint as the boiler confirms it; unknown otherwise, never the value asked for. "Confirmed by the gateway" is what the gateway sends, not what the boiler accepted |
| Curve outdoor temperature | the outdoor temperature the curve uses — the lower of now and the mean — with the mean, the last reading, its source and the hours the mean covers ([4.4](#44-the-water-temperature)); not with a relay |
| Mixed water setpoint, circuit N | a circuit behind a mixing valve the plugin runs: its setpoint now, unknown while control gives none; with the drive's state and a safety close's cause — kept in history, so the page draws its day ([A circuit behind a mixing valve](#a-circuit-behind-a-mixing-valve)) |
| Curve water now | the water the plugin's curve gives now, at the outdoor temperature the curve uses, held between the lowest and the highest water — with control off too, so you can put it on one chart beside the water your boiler runs on today. Its attributes give the slope, the shift, the bend, the lowest and highest water (no lowest where none is entered), the outdoor temperature used and its source; the ramp and a circuit's need are not in the value. **Drives the boiler** is off while control is off: the value is then a preview only. Unlike **Control flow setpoint**, it is never what the boiler got; not with a relay |
| Heat call | on while the plugin calls the boiler for heat, off with the reason while it does not; an event fires when it changes |
| Outdoor cut-off | only with control and the option on: on while control holds central heating off because it is warmer outdoors than the threshold. Its attributes give the status, since when, the threshold, the band, the outdoor value read and its source ([The outdoor cut-off](#the-outdoor-cut-off)) |
| Heating held | on while the plugin itself holds heat back, whether or not VT calls: the least pause, too few valves open, a valve that cannot be read, the outdoor cut-off, or only valves held open for the pump that would call. On too while a room too small to heat alone waits for others. Off while it holds nothing; unavailable while it does not know. Its attributes: `reason`, `may_start`, `start_above`, `stop_below`, `openings_sum`, `openings_not_known` and `limits_lifted_by` ([4.3](#the-sensor-heating-held)) |
| Valve held open | only with control set up, **Keep the last valves open until the pump stops** on and VT 14 or later. On while a room's valve is held open for the boiler's pump, until it reads closed; off once the alarm **A held valve did not close** takes over. Its attributes: `rooms`, `valves`, `zones` and `since`. For SmartPI's **Disturbance entity (optional)** ([4.3](#keep-the-last-valves-open-until-the-pump-stops)) |
| Gives no heat | on while a room calls for heat and the boiler gives none, with the reason, the boiler's own pauses included with the setting **Count the boiler's own pauses**; unavailable while control is off — for zone algorithms ([Gives no heat](#gives-no-heat)) |
| Calling for heat | the rooms calling now, which they are, and the circuits they are on |
| Control: … (binary sensors) | the control alarms: write failed or ignored, another controller, hand-back failed, boiler link lost, handed back while a room is near freezing and the others. Those of a mixing valve, and of a circuit the boiler mixes, show only where one is set |
| Reset measured heat loss, Reset measured heating threshold | forget the measured building values; days from before no longer count. Administrators and automations only |
| Undo the reset of the measured heat loss, Undo the reset of the measured heating threshold | make the days from before the reset count again, for up to a year; unavailable while there is nothing to undo. Administrators and automations only ([4.1](#41-monitoring-and-the-boiler-diagnosis)) |

**Hot water** (only where the boiler type heats hot water)

| Entity | What it shows or does |
|---|---|
| Hot water: heat-now request | on while a **Heat hot water now** request is on: your automation acts on it ([4.8](#heat-now)). Its attributes: when it was asked and when it ends at the latest; how the last one ended — the boiler started heating hot water, no heating within the time, not known, or cut short by a stop —, when it was asked, when it ended and when the heating started. An event fires at each end ([4.8](#heat-now)) |
| Heat hot water now | a button that makes a request, as the tile does: an administrator's or an automation's; a refused press says why |

Problems that need you also show as repair issues under Settings → Repairs.

<a id="how-often-data-updates"></a>

## 10. How often data updates

- Boiler signals are read when they change, and at least every **30 s**; the rooms, through VT's
  thermostats, every **30 s** and at every control step.
- Control takes a step every **10 s**; an expiring setpoint is repeated every **30 s**, a held one
  on a change and every 5 minutes.
- The monitor's metrics and the diagnosis are computed every **5 minutes**.
- With a weather entity, forecasts are recorded every **30 minutes** (kept for later releases;
  nothing uses them for control yet).
- A signal counts as stale past its age limit: the plugin's own, set for each signal from what it
  sees of that source, with no form to change it ([Fresh data](#68-fresh-data)).

<a id="what-stays-local"></a>

## 11. What stays local

Everything. The plugin talks to no cloud service and sends nothing outside Home Assistant. It
reads entities, writes only to the targets you pick, keeps its state, the rooms' last 8 days, a
copy of the boiler's last 8 days and recorded forecasts in Home Assistant's own storage
(`.storage`), and its sensors go to Home
Assistant's recorder like any other. A diagnostics download (the integration's device → Download diagnostics) replaces
entity IDs and the gateway's identifiers before you share it.

The download also has `read_failures`: what the plugin could not read since Home Assistant started,
by place. Each row gives the place as a short code, the kind of error, the plugin's own file and line,
how often it failed, and the first and last time. Empty is normal. Nothing in it names your house: no
entity, no name and no text of an error. Send it with a problem report.

One exception is yours to make: if you expose the plugin's entities to an AI assistant, what its
tools answer goes to the AI provider you chose ([4.15](#415-ai-assistants-mcp)).

<a id="options-and-risks"></a>

## 12. Options and risks

Every option has a cautious default. Its form says in a sentence what it does and in another
what a wrong value risks; this section gives the rest, screen by screen in the menu's order —
described, not advised. Values are in °C here; the forms show them in Home Assistant's unit. A
field is asked only where it can work: the wired thermostat's setpoint not where the gateway's
terminals hold nothing, the boiler's electric power only for a relay.

### 12.1 General

- **Level of detail** — simple (default) or advanced. It changes only which fields you see, never
  what the plugin does; changing only the level reloads nothing at **Save and finish**. **Add
  circuit**, and the circuits after the first, are in the menu at the advanced level only.
- **Restore advanced settings to their defaults** — offered when you switch to simple. It resets
  the flue-gas limits, the "off" setpoint, the alarm reactions, **Count the boiler's own pauses**,
  and the Smart Boiler page's ramp and decision interval, then reloads the integration at the save.
  What you said about the installation stays: the signals, the boiler, the circuits, the pressure
  limits. Unticked, the advanced values stay active, hidden; the menu then reads "General (some
  hidden advanced settings are active)".
- **Smart Boiler page in the sidebar** — on (default) or off, for every user. Off, the page leaves
  Home Assistant's sidebar and its address no longer opens it; the cards stay. Saved alone, or
  with the level, it reloads nothing: the page comes or goes at once. Its place in the sidebar,
  and hiding it for yourself only, are Home Assistant's own
  ([4.12](#412-the-smart-boiler-page-and-cards)).

### 12.2 Connection and boiler type

- **Connection** — required, no default. It decides what control writes, what "heating off" is,
  the hand-back, and what the boiler does if Home Assistant stops: the table in
  [5](#5-connecting-the-boiler).
- **Heat source** — natural gas, LPG, oil, electric or other; required. An electric boiler has no
  flame, flue gas or condensing, so those fields and alarms go. It sets the return temperature
  below which the flue gas condenses, and the shortest VT cycle the plugin advises: 10 minutes for
  gas or LPG, 20 for oil (Honeywell DT90).
- **Boiler type** — heating only or combi, each with or without a tank; required. It tells
  hot-water runs from heating.
- **Boiler technology** — asked for a boiler that burns fuel: condensing (default),
  low-temperature or standard, as EU Directive 92/42 names them. A condensing boiler gets the
  condensing flue-gas limits and is judged on how often it condenses. The answer sets the lowest
  water temperature's default ([12.12](#1212-boiler-water-temperature)). A wrong answer
  warns late or for nothing, skews the boiler diagnosis, and may let a boiler that does not
  condense run too cool.

### 12.3 Boiler interface

- **OTGW top-level topic** and **OTGW node** — on the gateway's own web page, in its MQTT
  settings. The top topic is `OTGW` by default and may hold a slash (e.g. `home/OTGW`); the node
  is `otgw-` and the chip's ID (e.g. `otgw-AABBCCDDEEFF`). Any MQTT entity of the gateway shows
  both in its topic: values come under `top/value/node/` (e.g.
  `OTGW/value/otgw-AABBCCDDEEFF/Tboiler`), and the plugin's commands go to `top/set/node/`.
- **EMS-ESP base topic** — `ems-esp` by default; its boiler data come under `base/boiler_data`.
  Where EMS-ESP publishes only on change, its values are judged by Home Assistant's reports alone
  ([6.8](#68-fresh-data)).
- **Gateway ID** — the gateway as set up in the OpenTherm Gateway integration; only enabled ones
  are offered. On a gateway, by the integration or over MQTT, the gateway keeps heating on/off,
  and the plugin sends it again with the control setpoint every 30 s.
- **Gateway connection** — with a thermostat, stand-alone, or virtual (a controller on Home
  Assistant's side: ESPHome, EMS-ESP). With a thermostat, its heating setting does nothing while
  the plugin controls. Stand-alone, heating stops on a hand-back, or when Home Assistant is down
  for over a minute. See [5.3](#53-the-gateway-topology).
- **What is wired to the gateway's thermostat terminals** — only for a gateway with a thermostat;
  stand-alone needs no answer, its terminals hold nothing. Why an on/off contact blocks control:
  [5.3](#53-the-gateway-topology).
- **Thermostat's own water setpoint** — with an OpenTherm thermostat, its device's "Control
  setpoint 1". It tells the thermostat's request from another controller and confirms a
  hand-back to the thermostat; over MQTT no hand-back is confirmed without it.
- **Restart indicator** — on the OTGW firmware best its reboot count
  (`top/value/node/otgw-firmware/reboot_count`), which rises at each restart of the gateway's
  ESP; its uptime works too, but reports only every 5 minutes. Elsewhere an uptime, a restart
  counter or a boot time. After a restart, the boiler falling back to its own value is sent again,
  not taken for another controller. Which sensor to pick:
  - **OTGW firmware:** its reboot count.
  - **EMS-ESP:** "Uptime (sec)", not "Uptime": the second is a text, not a number.
  - **ESPHome:** an uptime sensor you add in its YAML; the OpenTherm component has none.
  - **Home Assistant's OpenTherm Gateway integration:** none. Leave the field empty.

  The form refuses a sensor that cannot show a restart: one that is no number, one in a unit that
  is not a unit of time (a temperature, a percentage), and a measurement with no unit. A time of
  the last start, an uptime in seconds, minutes, hours or days, and a counter with no unit are
  taken. A counter you make yourself, in YAML or as a template, must therefore have no unit (not
  "restarts") and no state class `measurement`. A sensor that has no value yet is taken. A wrong
  sensor you stored earlier stays and works as before, but it shows a restart again and again:
  change it. The plugin never fills this field in for you. On the page, a card in **Analyses**,
  **Diagnostics**, counts the restarts ([4.12](#412-the-smart-boiler-page-and-cards)).

### 12.4 Heating

- **The hint above the fields** names what to pick for your connection:
  - OpenTherm Gateway: where one gateway is set up, its boiler device's entities are filled in.
    Its thermostat device has entities of the same names that show what the thermostat sees: not
    those, except the wired thermostat's setpoint (its "Room setpoint 1"). The gateway's two
    faults count only while the fault indication is on: the gateway never clears their details.
  - OTGW firmware over MQTT: where the gateway's value topics feed one entity each, they are
    filled in; else pick the boiler's flame, boiler water temperature (flow), return water
    temperature, relative modulation, CH water pressure, hot water active and fault indication.
  - ESPHome OpenTherm: also `ch_pressure`, `dhw_active`, `fault_indication` and
    `low_water_pressure` on the other screens.
  - EMS-ESP: also `syspress` (pressure) and its hot-water active entity; a boiler lockout needs a
    template sensor from its service codes.
  - An electric boiler: the heating elements' on/off (a contactor, or the boiler's own "heating"
    state) is the flame. An oil boiler: there is no gas meter, and the gas figures do not apply.
- **Under the hint, a short list** says what to know about your device, where its file names it:
  the gateway's read-back, ESPHome's heating switch, EMS-ESP's panel setting.
- **Do you also read the boiler through another integration?** — only for a relay. No (default):
  only the flame, flow, return, the boiler's electric power, gas, outdoor and weather are asked;
  other signals are removed at the save. Yes: every boiler signal.
- **Flame** — every burner metric and the boiler link read it.
- **What 0 % modulation means** — OpenTherm defines 0 % as the boiler's lowest power; some
  interfaces give a percentage of the highest power.
- **Heating setpoint the boiler received** — required for control of the water temperature. The
  entity you write to, or EMS-ESP's `selflowtemp`, shows the setpoint as unverified.
- **Heating on/off the boiler received** — e.g. the gateway's "Central heating 1" that reads
  On/Off, not the one that reads Running. With it, heating on/off is checked like the setpoint;
  without it, unverified. A slower entity delays noticing a change.
- **Neither read-back may have another role in the settings** — another signal, a circuit's flow,
  request or need entity, a room's device, the weather, the external-control switch, the restart
  indicator, VT's helper or thresholds. Control would judge its writes, and a hand-back, by that
  entity's value: a value far from the plugin's could pass for a hand-back that got through, a
  close one for a setpoint the boiler took. The settings refuse such a pick, whichever you fill
  in first. Options that hold one anyway — edited by hand, or saved before this check — block
  control ([7.2](#72-control)). Each read-back may still be the entity control writes to: the
  setpoint entity for the setpoint, the heating switch for heating on/off. It then shows the
  value as unverified.
- **Pump running** — the boiler's own heating pump, never a circuit's or a tank's. OpenTherm has no
  standard pump bit, so many boilers do not report it. Without it,
  while the burner burns, the installation's drawing shows the water moving into the circuits where
  a room is open, or into the hot water. It does so only where it knows what the burner heats, the
  radiators or the hot water. A boiler with hot water and no hot-water
  or heating-active signal does not tell what the burner heats, so no water is drawn moving there.
  With the pump signal, it decides too: the water also shows moving while the pump runs on after a
  burn, and none while it is off or not known. With a relay, the field is there only at the advanced
  level, once you answer Yes to reading the boiler through another integration.

  The low-flow alarm needs this signal or **Heating active**. With it, a valve held open for the
  pump closes soon after the pump stops.
- **Bypass or low-loss header** — at the advanced level, once the pump or the central heating
  active signal is mapped. Tick it with an automatic bypass valve or a low-loss header: closed
  valves cannot stop the flow there, so the low-flow alarm is off and no valve is held open for
  the pump. Tick it also where water has
  a way the plugin does not see, such as a radiator outside VT: the warning counts the rooms'
  valves and relays only. Default: not ticked. A wrong tick gives false warnings or misses a
  real one.
- **Count the boiler's own pauses** — at the advanced level, shown once control is set up, **Flame**
  and **Pump running** are picked, and hot water is known off by its signal or the boiler heats
  none. Turns **Gives no heat** on also while the boiler pauses by itself, its pump off. Default:
  off. Set SmartPI first, and do not use it with a buffer or a low-loss header: the risks and the
  way are in [The boiler's own pauses](#the-boilers-own-pauses). A wrong choice makes rooms
  colder or tells something untrue.
- **Outdoor temperature sensor** — a template that falls back to a forecast hides the sensor's
  failure, and the check then compares forecast with forecast. The forecast goes in the weather
  entity. The sensor is checked against the weather entity: one stuck, far off or showing the
  forecast itself is named. A stuck one is left out of the curve and of the outdoor cut-off. A
  far-off one is left out only while it reads warmer than the weather entity; one that reads
  colder is used. The plugin takes a left-out sensor back only on evidence that it is good:
  - A stuck sensor stays out until its reading is 0.1 °C or more away from the value it was
    stuck at, whatever the weather entity does. On an OpenTherm Gateway a reading of exactly 0
    does not count as that move, as the gateway shows 0 after a reset; the next other value does.
  - A sensor that read much warmer stays out while the weather entity gives no reading, until a
    check made with a fresh weather reading finds it good, or colder. Where the weather entity
    reads, the colder of the two values is used, as before. Where it gives no reading, the sensor
    still counts while it reads colder than the stand-in (the held value or the last day's
    average); once it reads warmer, the stand-in is used again.
  - A missing or failed check takes neither back. A restart keeps both. Picking another sensor,
    or removing the weather entity, clears them. Picking another weather entity clears only the
    one for reading too warm.

  The weather entity gives no reading when it is unavailable or, once the plugin has learned how
  often it updates, when it has not updated for longer than its age limit (3 to 12 hours). The
  plugin then keeps the last outdoor value for 1 hour and falls back to the weather entity's
  average of the last day, or, with under 6 hours recorded, to the cold-day value. A left-out
  sensor's readings are never part of that average. A stuck sensor is never used. Repair or
  replace a sensor the plugin reports as stuck or reading too warm, and pick a weather entity
  that stays available.
- **Maximum heating setpoint** — flow above it points to hot water.
- Temperatures are read in each entity's own unit. An entity that states no unit counts as °C;
  with Home Assistant set to °F it is refused — its value could be the device's own °C or °F —
  so give it its unit first ([4.14](#414-c-or-f)).

### 12.5 Hot water

Each hot-water field — the OpenTherm signals, your own entities and what the Smart Boiler page
does with them — is explained in [4.8](#48-hot-water). The field **Your "heat hot water now"
script or button** is gone: start such a script from an automation on the request
([13](#13-automation-examples)). **The boiler's hot-water switch-on difference** stays: the tile
shows the boiler's band with it.

### 12.6 Faults and safety

- **Water pressure** — from an OpenTherm Gateway, 0 bar counts as unknown: the gateway shows 0
  after a restart.
- **Add water below**, **High pressure warning**, **High pressure alarm** — they only inform. The
  safety valve's rating is often 3 bar in Europe; read yours on the valve.
- **Boiler's low-water-pressure fault** and **Boiler lockout** — on for 5 minutes, control
  switches heating off without a hand-back until the fault clears
  ([6.4](#64-the-boilers-own-fault)).
- **Flue gas temperature** — the flue-gas signal. It turns on the flue-gas alarm and an early
  warning of a fouled heat exchanger.
- **Flue gas warning** — best set to the flue-gas temperature in the boiler's technical data at
  full power with water at 80 °C flow and 60 °C return, plus 5 °C. Default 90 °C: a healthy
  boiler stays below it at full power. **Flue gas alarm**: default 100 °C.
- **Unsuccessful burner starts** (OpenTherm ID 113; OTGW firmware `BurnerUnsuccessfulStarts`) and
  **Flame signal too low** (ID 114; `FlameSignalTooLow`) — with either, unstable ignition is
  judged by the boiler's counts instead of burns under a minute: a rise of 3 or more in a day on
  either is an alarm (or by your boiler's own tries, below), and a rise on 2 of the last 7 days a
  warning. A reset or a restart of a count counts nothing. The page shows both counts in Analyses,
  Diagnostics ([4.12](#412-the-smart-boiler-page-and-cards)). Many gateways never ask the boiler
  for these two counts; how to tell the gateway to, and its one trap, is in
  [5.9](#59-boiler-data-the-gateway-does-not-ask-for).
- **Ignition tries before a lockout** — empty (default): 3, one usual lockout's worth.
- **Anti-cycling time** — some makers use 5 to 20 minutes; where it shortens as the water gets
  hotter, enter the shortest. The frequent-starts alarm comes above 60 ÷ (this time + 2) starts in
  an hour, never above 12; empty (default): above 12.
- **Circuit: too hot above** and **too hot for** — an information alarm while the measured flow
  stays above the limit: from the circuit's maximum + 5 °C, for 10 minutes. It needs a flow
  reading and the circuit's highest water temperature. Both fields are at the advanced level only.

### 12.7 Gas and power

- **Gas use estimates** — off by default; on for an entry from before this switch that has a gas
  meter or gas rates. Not for an oil boiler. On, the gas meter and — without one, for a gas boiler
  with a modulation signal — the boiler's gas rates are asked, and the change in use is shown. For
  a relay, a gas meter also proves the boiler heats.
- **Gas at minimum power** and **at maximum power** — from the manual's technical data.
- **Minimum power** — a house that often needs less than it makes the boiler cycle.
- **Maximum power** — the highest heating power in kW (1 to 500), asked where a modulation signal
  is mapped. With the minimum power and the modulation it estimates heat. It must be above the
  minimum power; a wrong value skews the heat and gas figures.

### 12.8 Wired thermostat

- **Wired thermostat setpoint** — read from the thermostat's side. The warning comes below 18 °C,
  the lowest the WHO advises indoors in the cold season. Not asked where the gateway's terminals
  hold nothing.
- **Wired thermostat room temperature** — the room temperature the wired thermostat sends to the
  boiler. It is only recorded; control does not use it.

### 12.9 Circuits

The circuit types, the underfloor question — with EN 1264's limits for a floor and the separate
temperature limiter a floor needs, as the plugin's limit cuts nothing —, the rooms, a room's
single devices, the rooms outside the boiler on purpose and a circuit's water need are explained
in [4.10](#410-circuits-and-zones); the highest water temperature and the 12-hour outdoor mean
for a house with underfloor rooms in [4.4](#44-the-water-temperature); a circuit behind a mixing
valve the plugin runs — its water, its curve, its sensor, its drive and the floor's safety
limiter, with what each risks — in [4.10](#a-circuit-behind-a-mixing-valve). Besides:

- **Add circuit** — in the settings' menu, at the advanced level, until there are four circuits
  ([4.10](#410-circuits-and-zones)).
- **Add an area's rooms** — a shortcut: the area's rooms are added to the circuit's list at the
  save ([4.10](#410-circuits-and-zones)).
- **Of them, underfloor** — with one circuit, of every room; their curve exponent applies. Marked
  later, they do not change the slope of the circuit's own curve; where it is too steep for a floor,
  the form warns once ([4.10](#410-circuits-and-zones)).
- **Valve setting** — the temperature set on a thermostatic mixing valve (fixed); required for that
  type. It tells the rooms what water they get, so enter the valve's real setting
  ([4.10](#410-circuits-and-zones)).
- **Highest water temperature** — 70 °C where empty; the boiler may overshoot it by its own
  hysteresis. For underfloor loops without their own mixer its text asks for the floor's limit
  from its installer or manual; above 55 °C it asks once to confirm, naming the risk
  ([4.10](#410-circuits-and-zones)). A circuit behind a mixing valve the plugin runs needs it;
  for a floor the form offers 45 °C, mastic asphalt's limit — 55 °C for cement and
  calcium-sulphate screeds.
- **Fixed water temperature** — for a circuit behind a mixing valve the plugin runs whose water
  follows **A fixed temperature**: the water the valve gives the circuit, whatever the weather
  ([4.10](#a-circuit-behind-a-mixing-valve)). Too high: rooms too warm and, on a floor, a hot
  screed; too low: rooms stay cold.
- **This circuit's water** — **The main curve** (the first answer), **A curve of its own** or **A
  fixed temperature**, for a circuit fed straight, one run by other automation and one the boiler
  mixes. With two circuits fed straight control waits for an answer. A curve's slope and shift
  are set on the Smart Boiler page ([4.10](#410-circuits-and-zones)). Too cool: its rooms stay
  cold.
- **This circuit's fixed temperature** — the water the circuit gets while it heats, whatever the
  weather. Too high: rooms too warm and more gas; too low: rooms stay cold. Behind a hydraulic
  separator it may arrive cooler.
- **Water temperature for underfloor heating**, **Fixed water temperature for underfloor heating** — for
  the floor rooms that share a straight circuit with radiators: counts while only they heat
  ([4.10](#410-circuits-and-zones)).
- **The circuit has its own mixer** — for a circuit run by other automation. A mixer cools the
  boiler's water; a pump alone does not. A wrong "Yes" can send too hot water into a floor; with
  "No" its highest water temperature caps the boiler's water for the whole house. Unanswered, all
  works as before.
- **Excess of the boiler's water** — 0 to 20 K, step 0.5, for a circuit behind a mixer: 5 K at
  first behind a motor-driven mixer and a mixer of other automation, 10 K before a fixed valve
  ([4.4](#44-the-water-temperature)).
- **A control unit of the boiler runs this circuit**, **This circuit's water setpoint**, **This
  circuit's switch**, **The boiler has a second circuit**, **The second circuit is on**, **Water
  setpoint read back**, **The pump's command carries the setpoint**. These are for a circuit the
  boiler mixes, by connection ([4.10](#a-circuit-the-boiler-mixes)). A wrong entity can send too
  hot water into a floor, or leave rooms cold.
- **Circuit flow sensor** — the circuit's own water: after its valve where it has one; for a
  circuit fed straight from the boiler, after a buffer or a separator. Asked for every circuit at
  every level, optional — left empty, a straight circuit's is the boiler's. Required for a mixing
  valve the plugin runs, whose safety rests on it; never the boiler's own flow.
- **Circuit return sensor** — the water coming back from the circuit's rooms, for every circuit,
  optional: left empty, a straight circuit's is the boiler's. Shown only: the Smart Boiler page and
  the VTherm Dashboard draw it beside the circuit's flow; control does not use it. The form
  refuses the circuit's own flow sensor, one of the boiler's signals, or another circuit's or
  role's entity.
- **The floor's safety limiter is fitted** — required for a floor behind a mixing valve the
  plugin runs: control stays off until you tick it (EN 1264-4). Tick it only once the limiter is
  there.
- **Circuit asks for heat** — unreadable, it asks nothing, and the control state says so.
- **Has its own way for the water** — for a circuit run by other automation that asks by an
  entity: its request passes the limit of open valves. Tick it only where its valve is
  surely open while it asks, such as a tank's. Without it a tank stays cold while the rooms' valves
  are shut ([A circuit with its own way for the water](#a-circuit-with-its-own-way-for-the-water)).
- **Its way is open** — optional, with the tick: a `binary_sensor`, `switch`, `input_boolean` or
  `valve` that is on or open while water can flow there. The request passes only then. If it cannot
  be read, the request waits, and the lock's alarm says so.
- **Remove this circuit** — not offered for the only one.

### 12.10 Control device

The writable entity ([5.1](#51-the-write-paths)):

- **Setpoint entity** — a number or input number. Another value — the boiler's maximum, a
  hot-water setting — would be overwritten every 30 s or 5 min. One of your hot-water entities
  ([4.8](#48-hot-water)) is refused here, as for the heating switch and the external-control
  switch.
- **Write type** — unknown by default: not written. Expiring or held must be declared; a wrong
  declaration wears the boiler's memory or lets a value lapse. Held: "off" included, the value
  stays while Home Assistant is down.
- **Heating on/off switch** — without it "off" would be a low setpoint. It is turned back on at
  hand-back where the boiler or a thermostat takes over. Never EMS-ESP's "heating off" flag.
- **Heating switch write type** — what the device does with the switch's state: expiring is
  repeated every 30 s, held is written on a change and every 5 min. Persistent or unknown (the
  default) is refused.
- **Hand-back method** — before it, the lowest water temperature is written and the heating
  switch turned back on where the boiler takes over. "Device timeout" works only with expiring
  writes.
- **Hand-back value** — never above the highest water temperature, and never cut down to it: such
  a value is refused. The hand-back is done once the read-back shows it.
- **What the hand-back value does** — "Its own control resumes" or "Heating stops"; no default.
  Declared "own control" where heating really stops, a hand-back leaves the house unheated.
- **External control switch** — with the hand-back method "Turn off a switch": on while control
  runs, off at the hand-back. Never a setting stored in the device's memory, and not the heating
  switch.
- **External control switch write type** — expiring: turned on again every 30 s while control
  runs; held: on when control starts and every 5 min. Persistent or unknown (default): refused, as
  it would wear the boiler's memory.
- **Device timeout** — 1 to 60 minutes; default 1, as EMS-ESP's setpoint. The boiler stays at the
  lowest water temperature that long, and the hand-back is judged after it.
- **The boiler has its own room controller** — e.g. a room unit on its EMS bus; hand-backs then go
  to it, also when VT gives no answer at all ([5.5](#55-the-tick-the-boiler-has-its-own-room-controller)).
- **On the ESP: safe start values and a short API reboot_timeout** — the ESP keeps the last
  setpoint and heating until it restarts, by default 15 minutes after its last Home Assistant
  connection ([5.7](#57-esphome-opentherm)).

The setpoint entity, the heating switch and the external-control switch must be entities Home
Assistant has: an ID it has neither as an entity nor in its entity registry is refused. One in the
registry that has not loaded yet — Home Assistant starting, its integration reloading — is taken.

The relay ([5.4](#54-the-relay-onoff-boiler)):

- **Relay** — not a helper, not a VT zone's switch, never a setting stored in the boiler's
  memory. A Zigbee relay may look available long after it dies.
- **Not a setting stored in the boiler's memory** — EMS-ESP's "heating activated", for example,
  is stored in memory. Control does not start without the tick.
- **The relay reports its real state** — yes: the plugin writes only when the state differs.
- **State after a power cut** — the relay's own setting ([5.4](#54-the-relay-onoff-boiler)). Off:
  the boiler waits for Home Assistant. Any other answer (default: I don't know): the boiler may
  heat uncontrolled until Home Assistant is back.
- **Relay's own switch-off timer** — Tasmota's PulseTime or a Shelly's auto-off; whether a Shelly
  restarts it on a repeated "on" is not documented. None: written only on a difference. A length
  (**Timer length (min)**, exactly as set in the relay, 10 to 120):
  "on" is repeated at half of it, and if Home Assistant stops, the relay switches heating off by
  itself. I don't know (default): "on" is repeated at the repeat interval. Switch-offs that come
  the same time after "on", 9 minutes or more (a 10-minute timer measured up to a minute short),
  are taken for its timer; other ones count as something else switching the relay, and the fourth
  within a day makes the plugin step aside. Set a relay timer only once the plugin's control
  starts.
- **Repeat interval** — empty (default): 300 s, or VT's keep-alive where it was at most 300 s.
  Some relays store every command.
- **Relay after hand-back** — off: the plugin tells you when a room asks for heat or nears
  freezing. On: the rooms are limited only by their valves.

### 12.11 Control mode

- **Control on** — off by default, in the integration's options only; an automation switches it
  with an action ([3](#3-quick-start), step 6).
- **Off setpoint** — default 10 °C, at least 1 °C below the lowest water temperature. Control
  without a heating switch is blocked in this version, so it is not written yet.
- **Outdoor cut-off** — on by default. Above the threshold, central heating stays off even when
  VT calls, frost calls too. Hot water still heats, and so does a circuit run by other
  automation (with the limit of open valves on, only one with **Has its own way for the water**
  ticked). It needs an outdoor sensor or a weather entity under **Heating**; without a live
  reading it does not hold. Risk: a cool day above the threshold stays unheated, and a sensor in
  the sun keeps heating off ([The outdoor cut-off](#the-outdoor-cut-off)). The two fields below
  show only while this is ticked; switching it off keeps their stored values.
- **Cut-off threshold** — default 20 °C, 10 to 30 °C in steps of 0.5. Keep it at or above the
  rooms' temperature.
- **Cut-off band** — default 1 K, 0.5 to 3 K. Heating comes back once outdoors is this much
  below the threshold; the form refuses a point of return below 9 °C. While the cut-off holds,
  VT before version 14 may learn from cycles with no heat: best switch its self-learning off in
  warm weather. From VT 14 the plugin tells VT, and it does not, but for the cases in
  [What is told to VT](#what-is-told-to-vt).
- **Start only with enough valves open** — a choice, offered only with VT 14 or later
  ([Start only with enough valves open](#start-only-with-enough-valves-open)):
  - **No, alarm only**, the default: the low-flow alarm tells you when the pump pushes against shut
    valves, and nothing is held back.
  - **Yes, hold heating and alarm**: the boiler also starts only once the rooms' valves are together
    open enough. It then goes on until they stay below a lower sum for the wait, or for about 3 minutes
    with everything shut. A valve that cannot be read counts as closed, and locks heating without a
    time limit. Risk: a lone room that opens too little gets no heat; a sum that is
    too low protects little. The fields below, down to **Wait before the stop**, show only
    with this choice, and so does the tab **Rooms and limits** (below).
- **Start from a sum of**, **Stop below a sum of**, **Opening time of a relay's actuator** and
  **Wait before the stop** — their defaults, ranges and risks are in the table in 4.3. The
  opening time shows where a room has a relay. Where VT's activation delay for the boiler, at most
  5 minutes of it, is longer, that counts instead.
- **Least pause after heating** — off by default, advanced level, offered with VT 14 or later.
  After heating stops, nothing starts until the pause is over, a tank and frost calls included.
  Risk: rooms wait longer for heat. With it, **How long the pause lasts** — 3 to 10 minutes, 5
  when switched on ([The least pause after heating](#the-least-pause-after-heating)).
- **Keep the last valves open until the pump stops** — off by default, advanced level, offered with
  VT 14 or later where at least one room can have it, and not with **Bypass or low-loss header**
  ticked. Once on, it stays visible, with a note where it can do nothing. The last valves stay open
  until the pump has stopped, 20 minutes after heating at most, and then the plugin closes them. Risk:
  if Home Assistant crashes meanwhile, the valve stays open until the next start and the radiator stays
  warm while the boiler heats
  ([Keep the last valves open until the pump stops](#keep-the-last-valves-open-until-the-pump-stops)).

**Rooms and limits.** A tab of its own, right after **Control mode**, in the setup and in the options, at
both levels. It shows only once **Yes, hold heating and alarm** is saved, and with control offered. It
has a tick for each room, by its name, in two lists. Where Versatile Thermostat names no rooms yet, the
tab says so and saves nothing.

- **Rooms too small to heat alone** — empty at first. A room ticked does not start the boiler alone:
  it waits until other rooms' valves are open. Risk: on mild days it may wait for hours, and while the
  other rooms are off it gets no heat. Not for a room that often calls alone. The form refuses a list
  that leaves no other room that tells its opening
  ([Rooms too small to heat alone](#rooms-too-small-to-heat-alone)).
- **Ignore the limits below 7 °C** — all rooms ticked at first. While such a room asks for heat below
  7 °C, until it reads 9 °C, and its own valve is not surely shut, the boiler may heat with too few valves
  open. Risk: it may get hot and start often, and between about 5 and 22 % no alarm comes. Untick rooms that
  are always cold, and rooms kept at frost protection. What is saved is the list of rooms left unticked; a
  room that Versatile Thermostat hands over later is ticked. Smart Boiler gives no protection from
  freezing: VT or Zone Boiler Demand must still call
  ([Near freezing](#near-freezing-when-the-limits-do-not-hold)).

### 12.12 Boiler water temperature

The lowest water temperature's default by the boiler's technology — condensing 20 °C,
low-temperature 40 °C, standard none — is explained in [4.4](#44-the-water-temperature). The
water is capped by the lower of the circuits' highest water temperature (70 °C where none is
entered) and the boiler's maximum heating setpoint. The plugin may suggest a lowest water
temperature, as the "Minimum flow temperature for mild weather"; it never changes it itself.

**Floor curve ramp.** The field is in this item, in the setup and in the options, at both
levels. It says how fast the water falls once a warmer circuit stops calling. The name is the
one the field was given for underfloor heating, but it applies after any circuit that needed
warmer water than the rest.

- It is for the way down only. Nothing else falls at this pace: when the curve asks for cooler
  water, the setpoint follows **Setpoint ramp**. A faster fall also makes the next rise larger.
- It goes from 0.1 to 10 °C per minute, one value for all circuits, with no default. Empty,
  the fall goes at the pace of **Setpoint ramp**, as before.
- The Setpoint ramp's own default is 1 °C a minute.
- Too high: the boiler may cycle (this is assumed, not measured). Too low: the boiler gives
  too warm water for longer.
- It shows only where a circuit has water of its own beside the main curve: a circuit or its
  underfloor rooms, a mixing valve the plugin runs, or a circuit of other automation you have
  answered for. It does not show on a relay boiler, nor for ESPHome's second circuit alone. Where
  it is hidden, a value you stored is kept and not used. Where it shows, a value outside the
  range keeps control off and raises the repair "The control settings cannot be used".

**How the suggestion is judged.**

- **Water bands.** Each complete heating burn goes into a 2 K band of the water setpoint at its
  start (30–32 °C, 32–34 °C and so on, from 10 to 90 °C). It is looked at
  when heat was called at its start and no hot water was made. Where several waters are given, only the burns of the water in question
  count. There are three kinds:
  - **Long**: it lasted 10 minutes or more. It counts whatever ended it and however open the
    valves were.
  - **Short**: it ended sooner, heat was called throughout and at its end, the water reached its
    setpoint, a calling room's valve was at least half open, and the water at the start was
    below the setpoint.
  - **Undecided**: any other burn that was looked at, for example where VT ended the call early,
    the valves were throttled, or the setpoint moved more than 2 K in the first 10 minutes. It
    says nothing sure.
- **What is judged.** The coldest band with at least 20 burns, of all three kinds. Two shares are
  worked out: the least (short burns of all) and the most (short plus undecided, of all). The
  band is **good enough** where even the most is at most half; the card says "No change needed",
  with no number. It is mostly short where even the least is above half.
- **The suggestion.** If the band is mostly short and a warmer band with 20 burns is good
  enough, the suggestion is one 2 K step up. That is the judged band's upper edge
  (30–32 °C short: 32 °C), never above 50 °C and never closer than 2 K
  below the lowest cap. It is one step only: warm bands come from cold weather, when burns are
  long anyway. The next step needs new evidence, so a second suggestion may follow some days
  after you act on the first. Where the shares do not settle it, the card says **Cannot tell**,
  with how many burns could not be judged, and gives no value.
- **Short at every water temperature.** If every band with enough burns is mostly short, there
  is no value to propose (the state `short_everywhere`). Nothing seen says that warmer water
  would help; the cause may be the rooms' control or a boiler too large. See the breaks in the
  diagnosis.
- **Too few burns.** With no band of 20 burns, the card says it is counting, with the fullest
  band's count ("12 of 20 burns at 30–32 °C").
- **How long.** The last 28 days. Where the plugin sets the water, a band short of burns may
  take days up to 180 back, so autumn's mild weather still speaks in January. Where a device
  sets the water, 28 days only, as the plugin cannot know that you raised it there; a suggestion
  you have already acted on may stay up to 28 days. With control on, bands wholly below the
  lowest water set are left out. After you change the lowest water setting, only the days begun
  since the change count, in every band. So the sensor counts anew for a while, and shows
  "Counting" until 20 burns are in again.
- **What it cannot tell.** The coldest bands come in mild weather, when fewer rooms call. A burn
  that VT ended early, or that throttled valves made unclear, is undecided or long, not
  dropped. Days counted by an earlier version are counted again, as far as the 8-day history
  reaches; older ones say nothing. Longer burns are likely after a raise; fewer
  starts are not certain.
- **The estimate from the boiler's power.** Beside it, the sensor may give an "about" value: the
  curve's own water, its shift included, at the outdoor temperature where the house needs the
  boiler's lowest power. That temperature is the diagnosis's own crossover, and the sensor names
  it (`estimate_outdoor`). It needs both building values to count. It holds only if the curve
  just keeps the rooms warm there with the valves open. Where the curve is warmer than needed,
  the true value is lower. Where it is too cold, or valves are closed, the true value is higher,
  by 10 K or more with half of them closed. So it is no limit either way, and it never becomes
  the suggestion.

### 12.13 Link with Versatile Thermostat

- **Helper switched by VT's central boiler** — no default. Create it and give VT's central boiler
  its two commands on it ([3](#3-quick-start), step 1). VT decides whether the boiler heats, with
  its own thresholds and activation delay; the plugin follows the helper and sets the water.
- **VT's device threshold** and **power threshold** — optional; the plugin suggests VT's own
  number entities. Only for the Smart Boiler page's tile. With a device threshold of 1, one valve held
  slightly open keeps the boiler running.

### 12.14 When the boiler does not listen or another controller drives it

- **Boiler ignores a value** — offered where a hand-back returns the boiler to a thermostat or to
  its own control.
- Control never returns by itself, so there is no setting for it. After a step aside, confirm
  **Restore control** in the repair issue ([6.2](#62-changes-seen-from-outside)). The two
  "return by itself" options of earlier versions are removed from the settings at the update.

### 12.15 On the Smart Boiler page

| Value | Default | What it does, and what it risks |
|---|---|---|
| Heating curve | slope 1.2, or 0.5 where every room the curve serves is underfloor; shift 0 — stored once, at the first save of the control settings | too steep or shifted too high wastes gas and makes the burner cycle; too low leaves rooms cold |
| Setpoint ramp (advanced) | 1 °C per minute, up and down (makers limit the rise: Siemens RVL482, Danfoss ECL, Weil-McLain NURO; the fall too is the plugin's choice, from its simulation; a warmer group that starts to call is served at once, to 2 °C below its water) | faster: sudden jumps of the burner's power, noise in the pipes and more starts; slower warms rooms up late |
| Floor curve ramp | empty: the fall goes at the Setpoint ramp's pace; 0.1 to 10 °C per minute (in the Boiler water temperature item, only where a circuit has water of its own beside the main curve) | for the way down only, after a warmer circuit stops calling. Too high: the boiler may cycle (assumed). Too low: the boiler gives too warm water for longer |
| Decision interval (advanced) | 5 min | shorter follows the weather sooner but moves the water more often; heating on and off follows VT at once anyway |

Every default and the reason for it: the defaults table in [`docs/en/specification/scope.md`, §7](../specification/scope.md#7-features-by-stage).

<a id="automation-examples"></a>

## 13. Automation examples

The entity IDs below are for an entry named "Boiler"; find yours on the integration's device.

Tell me when control hands the boiler back and cannot confirm it:

```yaml
automation:
  - alias: "Boiler hand-back failed"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_control_hand_back_failed
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "The boiler's hand-back has not got through — check Settings → Repairs."
```

Tell me when the boiler is worth a look. The sensor keeps the ID it was created with: on an
installation from before it was renamed, that is `sensor.boiler_control_verdict`.

```yaml
automation:
  - alias: "Boiler worth a look"
    triggers:
      - trigger: state
        entity_id: sensor.boiler_diagnosis
        to: "worth_a_look"
    actions:
      - action: notify.notify
        data:
          message: "Boiler diagnosis: {{ state_attr('sensor.boiler_diagnosis', 'reasons_text') }}"
```

Tell me when VT gets nothing new from the outdoor sensor, before the rooms go cold:

```yaml
automation:
  - alias: "Outdoor sensor silent for VT"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_vt_gets_nothing_new_from_the_outdoor_sensor
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "VT gets nothing new from the outdoor sensor: check its battery and its link."
```

Read the building's heat loss only once it counts. Until then the sensor may show a first, rough
value with the source `early`, which nothing in the plugin uses. The sensor is hidden by default.
This template sensor passes its state on only where `source` is not `early` and not `default`:

```yaml
template:
  - sensor:
      - name: "Heat loss that counts"
        unit_of_measurement: "kW/K"
        state: >
          {% set s = 'sensor.boiler_building_loss_coefficient' %}
          {% if state_attr(s, 'source') not in ['early', 'default', none]
             and states(s) not in ['unknown', 'unavailable'] %}
            {{ states(s) }}
          {% else %}
            unknown
          {% endif %}
```

Hand the boiler back before a service visit — switching control off does it. Untick **Control
on** in the options, or let an automation do it, here when a helper you create is switched on.
Anyone who may switch that helper then switches control:

```yaml
automation:
  - alias: "Boiler: control off for a service visit"
    triggers:
      - trigger: state
        entity_id: input_boolean.boiler_service_visit
        to: "on"
    actions:
      - action: vtherm_smart_boiler.set_control
        data:
          enabled: false
```

Ask for hot water at 17:00 on workdays. The action only makes a request: one of the automations
below heats the water ([4.8](#heat-now)). It takes no field:

```yaml
automation:
  - alias: "Hot water before the evening"
    triggers:
      - trigger: time
        at: "17:00:00"
    conditions:
      - condition: time
        weekday: [mon, tue, wed, thu, fri]
    actions:
      - action: vtherm_smart_boiler.heat_hot_water_now
        continue_on_error: true  # refused while the boiler already heats hot water, among others
```

Answer the request by raising the hot-water setpoint through your own entity, and put it back
once the request ends. `number.your_hot_water_setpoint` stands for your entity, the one picked as
**Your entity that changes the hot-water setpoint**. First create a helper
`input_number.hot_water_setpoint_normal` (Settings → Devices & services → Helpers, a number from
0 to 90) and set it to the tank's normal setpoint: the value the tank keeps when no request is
on. The put-back always writes this value, never one read earlier, so the setpoint cannot creep
up. If you copied an earlier version of this example, which kept the setpoint it found when a
request came, replace it: after a crash during a request, it could move the setpoint up by a step
each time, towards a value that scalds.

The raise sets the normal value plus a step, but never above your entity's own maximum (its
attribute `max`). Raise by more than the boiler's switch-on difference — here 6 °C for a
difference of 5 °C — and stay below a value that scalds at the tap. The request ends once the
boiler heats hot water, so the boiler goes on heating up to the value put back. The raise waits
while the maximum is not above the normal value.

The put-back has three triggers, each for a reason:

- **The event `vtherm_smart_boiler_hot_water_request_ended`.** The plugin fires it at every end
  of a request, whatever ended it: the boiler started heating hot water, no heating within the
  time, not known, or cut short by a stop — also when Home Assistant starts again after a crash
  during a request ([4.8](#heat-now)).
- **Home Assistant's start.** In case the event was missed: an automation stopped by Home
  Assistant's stop before it wrote, or one switched off at the time.
- **The setpoint above the normal value for 10 minutes, with no request on.** A safety net for
  anything else, a setpoint raised by hand included.

Both automations write only when the value differs from what your entity shows by more than
0.5, so a boiler that rounds to whole degrees does not set off a write at every trigger; give the
helper whole degrees too. The put-back also writes only
while no request is on: a gateway may keep the setpoint in memory that wears with writes.
A request writes twice, so do not ask every few minutes. A setpoint you raise by hand comes back
to the normal value after 10 minutes: to change the tank's setpoint for good, change the helper
instead.

```yaml
automation:
  - alias: "Hot water now: raise the setpoint"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        to: "on"
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      highest: "{{ state_attr('number.your_hot_water_setpoint', 'max') }}"
      raised: "{{ [normal | float(0) + 6, highest | float(0)] | min }}"
    conditions:
      - "{{ is_number(normal) and is_number(highest) and highest | float > normal | float }}"
      - "{{ not is_number(states('number.your_hot_water_setpoint')) or (states('number.your_hot_water_setpoint') | float(0) - raised | float(0)) | abs > 0.5 }}"
    actions:
      - action: number.set_value
        target:
          entity_id: number.your_hot_water_setpoint
        data:
          value: "{{ raised }}"
  - alias: "Hot water now: put the setpoint back"
    max_exceeded: silent  # a trigger while it writes is dropped quietly
    triggers:
      - trigger: event
        event_type: vtherm_smart_boiler_hot_water_request_ended
      - trigger: homeassistant
        event: start
      - trigger: template
        value_template: >-
          {{ states('number.your_hot_water_setpoint') | float(0)
             > states('input_number.hot_water_setpoint_normal') | float(999) + 0.5
             and not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}
        for:
          minutes: 10
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      current: "{{ states('number.your_hot_water_setpoint') }}"
    conditions:
      - "{{ not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}"
      - "{{ is_number(normal) and is_number(current) and (current | float - normal | float) | abs > 0.5 }}"
    actions:
      - action: number.set_value
        target:
          entity_id: number.your_hot_water_setpoint
        data:
          value: "{{ normal }}"
```

Where your entity is a water heater or a climate, use `water_heater.set_temperature` or
`climate.set_temperature` with `temperature` instead, and read its maximum from the attribute
`max_temp` and its setpoint from the attribute `temperature`. Neither automation writes anything
until the helper holds a number. The put-back also waits while your entity's value is not known,
as just after a start.

The generic example above fits any entity that takes a number. Each boiler interface also has its
own way in, so here is one variant per route. All keep the same safety net: the normal value is put
back when the request ends, at Home Assistant's start, and after 10 minutes above it with no
request on. All raise by a step but never above the entity's own highest value, and write only
where the value differs. Replace the placeholder names (`your_…`) with your own; the helper
`input_number.hot_water_setpoint_normal` is the one created above. In these variants the put-back
triggers when the request sensor goes from on to off, which is when the plugin ends a request; the
event above works the same.

**Pick the step.** Read your boiler's own switch-on difference for the tank in its settings: the
tank is charged only when it is that much below its setpoint. Use that difference plus a margin of
1 °C or so. Makers' defaults are 5 K (Vaillant, for a boiler), 5 K with a range of 2 to 20 K (Buderus) and 6 K with a range of
2 to 15 K (Remeha); yours may differ, so do not copy them. A step below the
difference starts no charge, and a much larger one only brings the water nearer to the tap's
scalding limit. The examples use 6.

**OpenTherm Gateway (the main example).** Raise the hot-water setpoint and put it back, through the
action `opentherm_gw.set_hot_water_setpoint`. Read the setpoint from the sensor that shows what the
boiler reports as its hot-water setpoint, and the highest value from the sensor that shows the
boiler's upper bound for it (OpenTherm ID 48). After a gateway reset such a bound may read 0 until
the boiler is asked again, so the raise waits until it is above the normal value. Both sensors
belong to the gateway integration; check their names on its device. The gateway and EMS-ESP
actions refuse no value, so their put-backs write nothing while a valid highest value (above 0)
is below the normal value: the normal value would be above what the boiler takes, and every
write would repeat. Where the highest value is 0 or unknown, the put-back still writes, so a
raised setpoint comes down.

```yaml
automation:
  - alias: "Hot water now (OTGW): raise the setpoint"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        to: "on"
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      highest: "{{ states('sensor.your_hot_water_setpoint_upper_bound') }}"
      raised: "{{ [normal | float(0) + 6, highest | float(0)] | min }}"
    conditions:
      - "{{ is_number(normal) and is_number(highest) and highest | float > normal | float }}"
      - "{{ not is_number(states('sensor.your_hot_water_setpoint_reported')) or (states('sensor.your_hot_water_setpoint_reported') | float(0) - raised | float(0)) | abs > 0.5 }}"
    actions:
      - action: opentherm_gw.set_hot_water_setpoint
        data:
          gateway_id: your_gateway_id
          temperature: "{{ raised }}"
  - alias: "Hot water now (OTGW): put the setpoint back"
    max_exceeded: silent
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        from: "on"
        to: "off"
      - trigger: homeassistant
        event: start
      - trigger: template
        value_template: >-
          {{ states('sensor.your_hot_water_setpoint_reported') | float(0)
             > states('input_number.hot_water_setpoint_normal') | float(999) + 0.5
             and not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}
        for:
          minutes: 10
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      current: "{{ states('sensor.your_hot_water_setpoint_reported') }}"
      highest: "{{ states('sensor.your_hot_water_setpoint_upper_bound') }}"
    conditions:
      - "{{ not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}"
      - "{{ highest | float(0) <= 0 or highest | float >= normal | float(0) }}"
      - "{{ is_number(normal) and is_number(current) and (current | float - normal | float) | abs > 0.5 }}"
    actions:
      - action: opentherm_gw.set_hot_water_setpoint
        data:
          gateway_id: your_gateway_id
          temperature: "{{ normal }}"
```

With the gateway's firmware on MQTT, give each automation this action instead of
`opentherm_gw.set_hot_water_setpoint`, with the command `maxdhwsetpt` on the topic
`<top topic>/set/<node>/maxdhwsetpt` and the temperature as the payload. In the raise:

```yaml
    actions:
      - action: mqtt.publish
        data:
          topic: your_top_topic/set/your_node_id/maxdhwsetpt
          payload: "{{ raised }}"
```

In the put-back:

```yaml
    actions:
      - action: mqtt.publish
        data:
          topic: your_top_topic/set/your_node_id/maxdhwsetpt
          payload: "{{ normal }}"
```

The gateway stores every hot-water setpoint it is given (`SW=`) in its own EEPROM, and that memory
wears with writes. A request therefore costs two writes: do not ask every few minutes, and do not
write the setpoint from a loop. Two more gateway commands are not for an automation. `HW=0`,
`HW=1` and `HW=A` (hot water off, on or automatic) are stored in the same EEPROM too. `HW=P`, the
gateway's own one-time charge, is not stored, but its author calls it experimental, it exists only
in the firmware for the PIC16F1847 chip, and it was not tried here. The action
`opentherm_gw.set_hot_water_ovrd` takes no `P`; it would go through
`opentherm_gw.send_transparent_command` (`HW`, argument `P`) or, over MQTT, the command `hotwater`
with the payload `P`.

**EMS-ESP.** Raise the selected hot-water temperature, `dhw/seltemp` (EMS-ESP 3.8.6), and put it
back. This is EMS-ESP's own advice: its boiler command `dhw.onetime` does not recharge on call as
most people expect. It checks the tank's temperature and recharges only when it is below the
setpoint by more than the switch-on difference, so as a "heat now" it does nothing in a tank that
is only a little cool. The command goes to the base topic, `ems-esp` by default; the value is read
from the number EMS-ESP gives Home Assistant for the selected hot-water temperature (its attribute
`max` is the highest value).

```yaml
automation:
  - alias: "Hot water now (EMS-ESP): raise the selected temperature"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        to: "on"
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      highest: "{{ state_attr('number.your_selected_hot_water_temperature', 'max') }}"
      raised: "{{ [normal | float(0) + 6, highest | float(0)] | min }}"
    conditions:
      - "{{ is_number(normal) and is_number(highest) and highest | float > normal | float }}"
      - "{{ not is_number(states('number.your_selected_hot_water_temperature')) or (states('number.your_selected_hot_water_temperature') | float(0) - raised | float(0)) | abs > 0.5 }}"
    actions:
      - action: mqtt.publish
        data:
          topic: ems-esp/boiler
          payload: '{"cmd": "dhw.seltemp", "data": {{ raised }}}'
  - alias: "Hot water now (EMS-ESP): put the selected temperature back"
    max_exceeded: silent
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        from: "on"
        to: "off"
      - trigger: homeassistant
        event: start
      - trigger: template
        value_template: >-
          {{ states('number.your_selected_hot_water_temperature') | float(0)
             > states('input_number.hot_water_setpoint_normal') | float(999) + 0.5
             and not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}
        for:
          minutes: 10
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      current: "{{ states('number.your_selected_hot_water_temperature') }}"
      highest: "{{ state_attr('number.your_selected_hot_water_temperature', 'max') }}"
    conditions:
      - "{{ not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}"
      - "{{ highest | float(0) <= 0 or highest | float >= normal | float(0) }}"
      - "{{ is_number(normal) and is_number(current) and (current | float - normal | float) | abs > 0.5 }}"
    actions:
      - action: mqtt.publish
        data:
          topic: ems-esp/boiler
          payload: '{"cmd": "dhw.seltemp", "data": {{ normal }}}'
```

EMS-ESP's commands and its entities in Home Assistant differ a little between versions: check the
command for your device in EMS-ESP's page "Commands and API Reference". Where EMS-ESP's number is
in Home Assistant, the generic example above does the same through `number.set_value`.

**ESPHome OpenTherm.** The component has no one-time charge. Raise its hot-water setpoint number
(the one set up with `t_dhw_set`) and put it back: that is the generic example above, with this
number as your entity and no other change. ESPHome sends the value to the boiler on every cycle
and holds it, so the put-back must happen: a value left raised stays raised. Give the number a safe
`initial_value` (the normal setpoint), so that after the device restarts the boiler gets that value
and not the last raise.

**Not checked.** Whether a boiler keeps the hot-water setpoint (OpenTherm ID 56, EMS-ESP's
`seltemp`) in memory that survives a power cut, and how wear on it adds up, is not known for any
boiler: treat every write as a cost, as above. Nor is it known how long a raised setpoint must
hold before a charge starts: the plugin ends the request once the boiler heats hot water, which is
why the put-back waits for that. The commands above come from the interfaces' documents and source;
they were not tried on a real boiler.

The put-backs of the OpenTherm Gateway and EMS-ESP examples compare with what the boiler reports
back, not with what was written. Where the boiler's reading does not follow a write, the safety net
cannot see the raised value: check once by hand that the reading follows a write. It is also not
checked that EMS-ESP's number in Home Assistant carries a `max` attribute; look at the number's
attributes before you rely on it.

Where you picked a "heat hot water now" script before the update, start it the same way: an
automation on the request whose action is `script.turn_on` with your script.

<a id="troubleshooting"></a>

## 14. Troubleshooting

- **Control does not switch on, or the control state says "Not allowed".** The attributes of
  **Control** (`blockers_text`, `blocked_by_text`) say what is missing; a repair issue usually says
  what to do.
- **The control state stays "Handed back".** The plugin stepped aside — another controller, the
  boiler ignoring "heating off", an alarm set to hand back. Fix the cause, then confirm **Restore
  control** in the repair, or switch control off and on.
- **The plugin knows no room, or misses one.** VT hands a thermostat over only when it starts it:
  after a first installation, restart Home Assistant or reload VT's entries once. A room counts
  only with **Used by central boiler** ticked in its thermostat in VT; repair issues name the
  thermostats that lack it.
- **The diagnosis says "Not enough data yet", or a sensor is missing.** The sensors **Features** and
  **Signal problems** name the missing or stale signals.
- **"Signals" is off.** Flame or flow is stale or unknown: check the boiler's integration, or the
  signal's age limit ([Fresh data](#68-fresh-data)).
- **An alarm is on.** The [alarm table](#7-alarms-and-repair-issues) says what each means and what to do.
- **A room calls and the boiler does not start.** Where the limit of open valves or
  **Least pause after heating** is on, look at **Heating held** and its attributes. `reason`,
  `openings_sum` and `start_above` say whether the pause is not over, the valves are not open
  enough, or one cannot be read ([4.3](#the-sensor-heating-held)). `small_rooms_wait` means that a room
  you marked waits for other rooms ([4.3](#rooms-too-small-to-heat-alone)).
- **The low-flow alarm comes often.** The boiler burns, or its pump runs on, against shut valves. Look
  at how VT calls: by the number of devices where every room is on a relay, else by power, with a
  threshold above the small rooms' power ([4.3](#43-when-heating-goes-on-and-off)). Where the alarm comes after the burner has stopped, the
  pump runs on for long: a bypass helps, or with VT 14 the option **Keep the last valves open until
  the pump stops**.
- **A radiator stays warm after its room stopped calling.** With **Keep the last valves open until the
  pump stops** on, look at the sensor **Valve held open**. While it is on, the valve is open on
  purpose, 20 minutes after heating at most. Where **A held valve did not close** is on, look at the valve
  ([7.2](#72-control)).
- **Every room heats at the same low rate, and the house cools.** VT may have put them into safety
  mode: it got no new value from the outdoor sensor or a room thermometer for its safety delay. The
  alarm "VT gets nothing new from the outdoor sensor" and its repair issue say whether it is the
  outdoor one ([4.11](#411-beside-vts-zone-algorithms)). Check the sensor, its battery and its link.
- **Logs.** Debug logging:

  ```yaml
  logger:
    logs:
      custom_components.vtherm_smart_boiler: debug
  ```

  With a problem report, attach the diagnostics download. Under `read_failures` it lists what the
  plugin could not read since Home Assistant started ([What stays local](#what-stays-local)). It
  also says when control last used its one daily rewrite against another controller, and from when the next is allowed (under
  `rewrites`): after that one rewrite, another controller's change makes control step aside at
  once, by design.

<a id="known-limitations"></a>

## 15. Known limitations

- **Changes no read-back can see:** heating switched off or summer mode on the boiler's panel, a
  lockout, the maker's app, another controller's modulation limit, the hot-water enable, a boiler
  that clamps the setpoint behind a gateway — the gateway still shows the plugin's value. They
  show only through their effects: no sign the boiler heats while VT calls (after 30 minutes).
- **A boiler that clips a steady setpoint** looks like another controller: a lower value is
  recognised as the boiler's own limit only once the plugin has sent values at least 1 °C apart.
  With one steady value it is written back once, and a second change within 24 h makes the plugin
  step aside.
- One boiler per Home Assistant (one entry). No heat pumps, no hot-water control. Rooms' valves are
  VT's: the plugin only puts off the closing of the last ones, where you switch that on
  ([4.3](#keep-the-last-valves-open-until-the-pump-stops)).
- **A mixing valve:** only a controller that takes a target or a valve that takes a position; a
  three-point actuator on two switches is not driven. The circuit's pump stays the
  installation's. The plugin does not move a valve now and then against sticking, as boiler
  makers' controllers do every day.
- Water-temperature control needs a heating on/off switch (except EMS-ESP); a gateway with an
  on/off thermostat on its terminals is monitor only.
- VT's central boiler must be set up, its commands on a helper the plugin follows.
- Several circuits fed straight from the boiler need an answer for each one's water before control
  starts ([4.10](#410-circuits-and-zones)). Only one circuit the boiler mixes itself is set, only
  over ESPHome and over EMS-ESP without a control unit of the boiler; nobody has confirmed the
  EMS-ESP way on a real module yet. A circuit whose temperature cannot be set from outside is not
  controlled.
- **No promise of fewer starts or a saving of gas** from the choice of water; nobody has compared
  it with a plain weather curve in a house with a floor and radiators ([4.4](#44-the-water-temperature)).
- A boiler that keeps its own heating curve while the plugin sends "off" is probably still taken
  for another controller ([6.2](#62-changes-seen-from-outside)). The plugin has no protection
  yet for a boiler on EMS-ESP that does not let a setpoint go, or ignores "off" ([5.8](#58-ems-esp)).
- The plugin does not hold the water at a hydraulic separator's sensor, and drives no pump or
  zone valve of a circuit fed straight.
- A connection that only reads ("Another integration, read only") is monitor only: nothing is
  written ([5.1](#51-the-write-paths)).
- A relay must be confirmed as a separate contact, not a setting stored in the boiler's memory,
  before control starts ([5.4](#54-the-relay-onoff-boiler)).
- Forecasts are recorded, not used for control yet.
- On a Home Assistant install outside its container or OS image, Home Assistant installs the
  client libraries of the MQTT and OpenTherm Gateway integrations with the plugin, even if you use
  neither; without network access then, the plugin does not set up.

<a id="removal"></a>

## 16. Removal

1. Optionally switch control off first (**Control mode**, untick **Control on**) and check the
   boiler is back under its own control.
2. Delete the entry: Settings → Devices & services → Smart Boiler for Versatile Thermostat →
   Delete. The plugin hands the boiler back, puts back a hot-water setpoint its former built-in
   "heat now" still left raised, and deletes its stored state, its journal, the rooms' history
   and its forecasts. If the hand-back could not be confirmed, or the setpoint could not be put
   back, a repair issue stays after removal: do it by hand. The unload hands back like
   any other exit, so it leaves no "heating off" on a gateway
   ([5.2](#52-what-hand-back-means)). A room's valve held open for the pump is closed; where it
   does not read closed, the repair issue **A valve may have been left open** names it.
3. Remove it in the Marketplace or HACS (or delete its folder) and restart Home Assistant.
4. To let VT's central boiler drive the boiler again, point its commands back at the boiler in VT's
   central configuration.
