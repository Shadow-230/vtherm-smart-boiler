# Plan W21 — A warning about the outdoor sensor before VT's safety mode; and whether W23 goes into 0.3

Status: where these items stand is on [the board](../plan.md).

Plainly: VT stops trusting a room once a thermometer has given it nothing new for a set time, 60
minutes by default. It then heats that room at a fixed low rate, 10 % by default. It watches the
outdoor sensor the same way, and the rooms usually share one: when it dies, every room that needs
much heat drops to 10 %, and the house goes cold. This plan makes the plugin say so, and up to half an
hour before it happens where the sensor is plainly gone. It covers W21's first part only.

**The owner's answer (2026-12-28): W21-Q1 (b),** a warning also before, where the sensor is plainly gone;
the outdoor sensor VT names joins the devices `CLAUDE.md` lets the plugin read, written there with the
code. W21's first part goes into 0.3.2, before the boiler's data. W21-Q2 (W23) stays open and holds
nothing up. The facts were read on VT 13.0.0: to check again on the pinned VT before the code.

**Start here.** ✅ W21's first part is built, all four steps (2026-12-28). Two notes on what was built:

- ✅ One reading settled beyond W21-D1's wording, by the plan's own first test: a room VT has already
  cut counts, and is named among the rooms cut, once the sensor has been gone for half the delay, also
  before its outdoor clock passes the delay.
- ✅ Added on the owner's word (2026-12-28): under the warning, the tab "Status and alarms" and the
  VTherm Dashboard's alarms widget name the silent sensor and the rooms VT has cut so far.

It comes from [`plan-0.3.md`](plan-0.3.md), group E, W21 and
W23; 0.3 reads and shows only. The owner's decision of 2026-12-06
([`plan-i20-monitor.md`](plan-i20-monitor.md), I20.7) stands: a quiet room thermometer gets no warning
and stays with VT's own event.

## Facts

Read in the code on `qas` 23333c3e and in VT 13.0.0; nothing was run. `V/` is
`vendor/versatile_thermostat-13.0.0/custom_components/versatile_thermostat/`, `SB/` is
`custom_components/vtherm_smart_boiler/`.

1. **VT's rule** (`V/feature_safety_manager.py`, the same file in VT 10.6.5, 12.0.0, 12.1.1 and
   13.0.0). A thermostat over switches or valves, not off, goes into safety mode when its room clock
   **or** its outdoor clock is older than `safety_delay_min` (`:117`) and its algorithm asks for at
   least `safety_min_on_percent` (`:126-131`). One over climates never does (`:146`), one regulated by
   valve included (`V/thermostat_climate.py:123`, `V/thermostat_climate_valve.py:35`). The defaults
   are 60 min, 0.5 and 0.1 (`V/config_schema.py:482-490`); with no delay VT checks nothing (`:67`).
2. In safety mode the room heats at `safety_default_on_percent` (`V/thermostat_prop.py:65-73`). **At 0
   it is switched off**, with the reason `hvac_off_safety_detection` (`V/state_manager.py:135-138`).
   While off, TPI and SmartPI ask for 0 (`V/prop_algo_tpi.py:127-133`; SmartPI 1.2.0 `algo.py:1533`),
   so VT ends the safety mode at its next check, the room heats, and VT starts it again: in and out
   for as long as the sensor is silent. Inferred, not run.
3. VT sends `versatile_thermostat_safety_event`, "start" and "end" (`V/feature_safety_manager.py:201`,
   `:220`). A room already in safety mode for its own thermometer gets **no second "start"** when the
   outdoor clock runs out too (`:150`).
4. The clock is the sensor state's `last_updated` (`V/base_thermostat.py:2144-2150`), which moves only
   when the value or an attribute changes. An `unavailable` or `unknown` reading is passed over
   (`:2442-2443`): the clock runs on.
5. **After a reload** a room's clocks are first set to "now" (`:427-428`). Where the sensor reads, they
   then take that state's own, old time (`:608-625`), so VT can act at its first check. "Now" stays
   only where the sensor is `unavailable` or `unknown`.
6. VT's action `set_safety` changes the three values in memory only (`:2525-2562`). Its outdoor check
   can be switched off in YAML (`check_outdoor_sensor: false`). `vtherm_api` declares neither.
7. `vtherm_api` 0.14.1 declares both clocks (`interfaces.py:314-341`): a time with a time zone, or
   `None`. `entry_infos` carries the safety values, the type, the cycle and the outdoor sensor's
   entity (`external_temperature_sensor_entity_id`, `V/const.py:69`). VT goes on showing the last
   outdoor value while the sensor is gone (`V/base_thermostat.py:1232-1234`).
8. **How much heat a room takes.** `vtherm_api` does not declare the figure VT compares. Its power hook
   gives two (`underlying_hooks.py:178-180`): the request, after safety and the cap but before VT's
   minimum on and off times, and the share applied. The plugin keeps the applied one as the room's
   duty (`SB/vtherm_link.py:681-709`).
9. The plugin follows VT's safety event for the rooms' trust (`_safety`, `SB/vtherm_link.py:867-916`).
   A monitor's alarm reaches the page, the VTherm Dashboard, the journal and the AI tools by itself;
   its repair issue is written anew when a placeholder changes (`SB/coordinator.py:3226`).
10. **Slow and dead sensors.** Home Assistant's Met.no asks every 55 to 64 minutes
    (`homeassistant/components/met/coordinator.py:104`); VT takes a sensor or an `input_number`
    (`V/config_schema.py:202`), so such a source is a template sensor over the weather. A flat battery
    leaves the last value standing: ZHA calls a battery device unavailable after 6 h by default
    (https://www.home-assistant.io/integrations/zha/), Zigbee2MQTT after 25 h, and only where its
    availability check, off by default, is switched on
    (https://www.zigbee2mqtt.io/guide/configuration/device-availability.html).

**Must the plugin read the outdoor sensor's state?** For (b), yes. What it reads already does not tell
the same: the clock's age is alike for a dead sensor and a steady one (fact 4), and VT's outdoor value
stays (fact 7). The plugin's own outdoor reading tells it only where the user picked the same sensor
in both.

## Decisions

### For the owner

**🔒 W21-Q1. When to warn** about the outdoor sensor. By default VT cuts the heat after 60 minutes.

- (a) **Only once VT has cut a room's heat**, at 90 minutes: the plugin cannot tell a dead sensor from
  a slow one, so it waits longer for both. The rooms are already cooling.
- (b) **Also before, where the sensor is plainly gone** (`unavailable`, `unknown` or missing): about
  half an hour's notice where a hub, a link or a cloud service is lost. It does **not** help with a
  flat battery: that sensor goes on showing its last value for hours, so you are told only after VT
  has cut the heat, at about 90 minutes, as under (a). For (b) the plugin must look at one more device
  of yours that VT names, the outdoor sensor; the rule in `CLAUDE.md` names only the room thermometer
  and the window sensor. It only reads it, never for control.
- (c) **Also before, where the sensor only stands still at one value.** False alarms: fog, a mild
  night, a weather service that updates every hour, after every restart. VT's own page calls that "not
  a big issue" (`vendor/versatile_thermostat-13.0.0/documentation/en/troubleshooting.md:186`).

Recommended: **(b), with the outdoor sensor added to that rule**.

**🔒 W21-Q2. W23, the demand now against VT's thresholds on the Overview.**

- (a) **Leave it for the update after VTherm Fine-Grained Demand's release**, as you said on
  2026-12-15: with that plugin "900 of 1200 W" may no longer be the reason. VT's own sensors show both
  figures meanwhile. **Recommended.**
- (b) Now: from VT's two sensors, picked in two more fields (a wider exception to "VT's data only
  through `vtherm_api`"), or worked out from the rooms' data (wrong just at the threshold).

### Settled here

- **W21-D1 The rule.** Each room is judged by its own outdoor clock. The alarm is on while at least one
  room counts, as one of:
  1. **Cut.** VT's "start" came for the room since the sensor's last value, and its outdoor clock is
     past its delay; where the sensor still reads, past **1.5 times** its delay. The "start" is
     forgotten when the outdoor clock moves or VT hands over a new thermostat. The room does not count
     while it is off for another reason than VT's safety.
  2. **Early**, only where the sensor is gone: it has been gone for half the delay, the outdoor clock
     is between half the delay and the delay plus two of the room's cycles, and the room, over
     switches or valves, heats with a duty above 0 and at or above its safety minimum.
- **W21-D2 Why so.**
  - VT's "end" is not used: at a rate of 0 it comes every other check (fact 2). `rooms_held` therefore
    means "cut since the sensor's last value".
  - **The room's own thermometer plays no part.** An old outdoor clock is enough for VT by itself (its
    "or"), and where a hub dies every sensor goes at once. The text says only what is true of the
    outdoor sensor. The "start" is kept also where it came first for the room's thermometer: no second
    one follows (fact 3).
  - 1.5 times: a healthy hourly weather service would else warn and go, night after night (fact 10).
  - The early warning ends by itself: by then VT has checked the room at least once. So whoever
    switched VT's outdoor check off sees it for less than an hour, and nothing has to guess that
    setting. A sensor gone in the evening with no demand until morning: the early time is over, VT
    cuts the first room that wants much heat at its next check, and that room counts as cut.
- **W21-D3 The duty** is the share applied, for the early warning only. The request is nearer to VT's
  figure, but keeping it means changing the hook's record, which control reads; they differ only where
  VT's minimum on or off time is long against the cycle.
- **W21-D4 Why half.** No publication gives a share. By default it makes 30 minutes, as ASHRAE Guideline
  36 waits before an alarm (§5.21.11, [`literature.md`](../../specification/literature.md)). Half and
  1.5 are provisional.
- **W21-D5 Where it shows.** One alarm of the monitor, level "warning", and one repair issue, for all
  outdoor sensors together. It may stand beside `outdoor_lost_…` (`SB/control.py:3487`), which is about
  the heating water; each names the other in its text (translations only, `control.py` stays as it
  is). The monitor's "Outdoor sensor problem" (`SB/core/signal_check.py:423`) compares the plugin's own
  outdoor value with the weather over hours; this one asks only whether VT still gets values.
- **W21-D6 The plugin's reload.** The watch is kept in `hass.data` for this run of Home Assistant, as
  VT's thermostats are; `_safety` does not change. Only a "start" in the seconds between stop and start
  is missed; a room off with VT's safety reason counts as cut without it. A missed "end" is nothing.

With **(a)** these fall away: part 2 of W21-D1, W21-D3, half in W21-D4, the reading of the sensor's
state (so 1.5 times holds for all), the line in `CLAUDE.md`, and the early part of T6.

## Steps

1. **The rule, `core/vt_safety.py`** (new, no Home Assistant). A watch (per room, the outdoor clock at
   VT's "start"; per sensor, gone since) and `follow(watch, rooms, now)`, which gives the new watch and
   the finding: the rooms that count, those cut, their sensors, the oldest outdoor clock. A clock or a
   delay that cannot be read leaves its room out. `AlarmKind.OUTDOOR_SILENT`: unknown with
   `no_zone_data` where no room can be read, held for an hour first (`settle`), as every alarm.
2. **The reading, `vtherm_link.py`.** `safety_rooms()`: the views of the plugin's rooms, the outdoor
   clock through `runtime_readings`, the settings raw: **no** default for a missing delay, VT's 0.5 for
   a missing minimum. The sensor's state through `_device_state`. A second listener of VT's event, for
   the watch. `ZoneState`, `RUNTIME_MEMBERS`, the hook and `_safety` do not change: control sees none
   of this. `tests/test_vt_boundary.py`'s `READS` gets its rows.
3. **The alarm and its issue.** `coordinator.py`: the watch followed at each refresh, inside a `try`
   that logs and leaves the monitor going; the issue `vt_outdoor_silent`, live state, deleted in
   `async_stop`. `binary_sensor.py`, `entity.py`: `alarm_outdoor_silent` with `sensors`,
   `silent_since`, `rooms_held`. `diagnostics.py`, `icons.json`, the translations, the alarm's "about"
   text on the page; the page's code does not change. The issue, EN (`{rooms}` is "–" while none is):
   - title: "VT has nothing new from the outdoor sensor: rooms may go cold";
   - text: "VT has had no new value from {entity} since {since}. After its safety delay (60 minutes by
     default) VT cuts the heating of rooms that want much heat to a low fixed share, 10% by default.
     Rooms cut so far: {rooms}. Check the sensor: its battery, its link. If it works and only its value
     stands still, set a longer safety delay in VT's advanced settings; a sensor that really failed is
     then noticed later. This notice goes at the latest with the sensor's next new value. A notice “No
     outdoor temperature” beside it is about the heating water."
4. **J4's scenario T6** (`devenv/j4/rooms.py`, the main session's):
   1. The bedroom's own safety delay at 10 min through VT's form. The save reloads the room, and the
      bench's outdoor value stands still, so its clock may be old at once: `nudge_outdoor` (`:177-184`)
      runs from the start. The bedroom 2 K under its target until its duty reaches the minimum.
   2. The bedroom moved by 0.1 K, the nudge stopped, the alarm off. Then, together, `fail_signal
      outdoor` and `freeze_room_sensor` for the bedroom. After about 5 min the alarm and the issue are
      on, VT's `safety_state` still "off", `rooms_held` empty.
   3. VT cuts the bedroom: it is in `rooms_held`, and the alarm stays on for 10 min more. The signal
      back and nudged, the thermometer thawed: alarm and issue gone. Everything put back.

   The bench's clean start does not change: its rooms' delay is 1440 min
   (`devenv/j4/setup_instance.py:83`), so the early warning needs a sensor gone for 12 hours.

## Tests

**The rule** (`test_vt_safety.py` in `tests/core/` and `tests/integration/`; `test_vendor.py`)

- **Everything unavailable at once** (a hub lost): on at half the delay, still on through VT's cut and
  for hours after; the same with the room's clock running out first, so VT's one "start" comes before
  the outdoor clock is past.
- Early: just under half the delay (off), at half (on); the duty just under the minimum (off), at it
  (on); at the delay plus two cycles with no "start": off, and it stays off (VT's check switched off).
- Gone with every room at 0, on a summer day: off. Gone in the evening, demand in the morning: on with
  VT's "start".
- Cut, the sensor gone: the outdoor clock at the delay (off), one second past (on). The sensor still
  reading: at 1.5 times the delay (off), one second past (on). Standing still, no "start": off.
- **A weather service that refreshes every 55 to 64 minutes**, rooms cut each time: no alarm.
- A safety rate of 0, in and out for an hour: on without a break, the room named, the issue written
  once. A minimum of 0 with a rate of 0: cut, the room off all the time: on.
- While cut: a window opened (the room does not count) and closed, also between two checks of VT:
  counts again. Power shedding: stays. The user switches the room off: does not count; on again: does.
- One room reloaded while another is cut: still on. VT reloaded with the sensor still gone: off, on
  again at half the delay. With the sensor standing still and VT acting at its first check: on.
- The plugin's reload while a room is cut: on at the first refresh. A "start" missed in the gap: off
  until the next "start"; with a rate of 0: on.
- The end: at once with a new outdoor value.

**Wrong, missing and mixed-up input** (each: no crash, the monitor goes on, no false alarm)

- The outdoor clock: missing, a property that raises, `None`, not a time, a time without a zone, in the
  future; `now` set back. The delay: missing (off, **not** 60 min), `None`, 0, negative, NaN, a truth
  value, a text. The minimum: missing (0.5), 0 (a duty above 0 is still needed), above 1, NaN, a text.
- The sensor: not named, not a text, no such entity; `unavailable`, `unknown`, missing (gone); a text
  or "nan" (still reads); back for a moment and gone again; two sensors, one gone (its rooms only).
- An event for a room the plugin does not know, without an entity, of another type, an "end" alone; a
  room removed or renamed while cut: not named any more.
- A room over climates, regulated by valve, cooling, not started, without a duty yet; no room at all;
  every thermostat gone while VT reloads (the state held for an hour, then unknown).

**What must not change**

- At control's level: the same day with the alarm on and off gives the same commands to the boiler, on
  the water path and on a relay; an error raised inside the rule changes none either.
- `outdoor_lost_…` comes and goes as before, beside this issue; `thermometer_quiet` never comes back.
- With the real VT: the sensor gone, the alarm comes before VT's "start"; fact 2's events at a rate of 0.

## Documents to change (EN and PL)

- `user-guide.md`: **"When a sensor goes quiet"** (the end of §4.11) names the alarm and the rate of 0,
  and says that `last_seen` helps only a room thermometer (VT has no such field for the outdoor one,
  `V/const.py:68`); the issue's text agrees with it. §7.3 (the alarm, the issue), §9 (the entity), §13
  (the alarm sent to a phone), §14 (every room at the same low rate).
- `technical.md`: what is read, the repair issues' table. `scope.md`: half and 1.5 times the delay, in
  the table of values; `literature.md`: fact 10's two pages. `test-environment.md`: T6. `CLAUDE.md`:
  the outdoor sensor among the user's devices VT names. `CHANGELOG.md`, `[Unreleased]`, **Changed**.
  The board's rows for W21 and W23.

**J4 impact:** T6 (new), and T3 if T6 shares its helpers. A safety rate of 0 and a missed event cannot
be brought about there: the tests cover them.

## What still goes unwarned

- A silent room thermometer: VT's event tells.
- A flat battery, or any sensor that keeps its last value: told only after VT's cut, at 1.5 times the
  delay. A healthy sensor steady for longer than that still warns, once VT has cut a room.
- VT's or Home Assistant's restart with the sensor still gone: the clocks begin at "now", so the notice
  goes and comes back after half the delay.
- A delay shortened by `set_safety`: the warning waits for the delay in the settings. Lengthened: the
  early warning comes too soon, and goes by itself.
- A duty that swings around the minimum: the early warning may go and come within its half hour.
- A "start" missed during the plugin's reload (W21-D6).

**Out of scope:** W21's second part (one signal "this zone gets heat now"); any change of control, the
curve or the rooms' trust; a setting for the shares.

**Not verified:** fact 2's going in and out at a rate of 0 (the test with the real VT settles it);
what VT 13.0.1 and `vtherm_api` 0.15.0 change.
