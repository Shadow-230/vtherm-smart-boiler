# Changelog

Every change that reaches a release is listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are `MAJOR.MINOR.PATCH`, with
`-beta.N` for a beta and `-rc.N` for a release candidate (RC), as `0.2.3-beta.1` and `0.2.3-rc.1`.
A release's tag is its version with a `v` in front (`v0.2.3-beta.1`); betas and release candidates
are GitHub pre-releases.

## [Unreleased]

### New

- **Start only with enough valves open** (needs Versatile Thermostat 14): a choice beside the
  low-flow alarm. At first it is "No, alarm only", and nothing is held back. With "Yes, hold heating
  and alarm" the boiler starts only once the rooms' valves are together open enough, 50 % by default,
  and stops below 25 %, or after 3 minutes at the latest with every valve shut. A valve that cannot
  be read then counts as closed and can lock heating with no time limit: read the user guide before
  you choose it. You may mark rooms too small to heat alone, none at first: they wait for other
  rooms, on mild days for hours, and get no heat while those are off. Both lists are in a new tab,
  **Rooms and limits**, which shows once the hold is saved. In it each room has a switch, **Ignore
  the limits below 7 °C**, on for all rooms at first. While such a room asks for heat below 7 °C,
  until it is 9 °C, and its own valve is not surely shut, neither the limit nor a mark holds
  heating back, and a lock ends. VT or Zone Boiler Demand must still call: it is no protection from
  freezing. The boiler may get hot and start often with a valve only a few percent open, and
  between about 5 and 22 % no alarm comes. Untick rooms that are always cold or kept at frost
  protection. A room that lifts the limits shows in the attribute `limits_lifted_by` of **Heating
  held**, in the diagnostics (`limits_lifted_by` and `near_freezing`) and on the card **Open valves**.
- **Keep the last valves open until the pump stops** (needs Versatile Thermostat 14, off by default,
  advanced level): the last valves stay open until the boiler's pump stops, 20 minutes after heating
  at most, and then the plugin closes them. Only valves VT regulates in percent can have it. If Home
  Assistant crashes meanwhile, a valve stays open until the next start. It is no bypass.
- **Least pause after heating** (needs Versatile Thermostat 14, off by default, advanced level):
  after heating stops, for any reason, nothing starts for 3 to 10 minutes, 5 when switched on. Rooms
  wait longer, in frost too, and a tank up to 10 minutes. It never stops a burn, and hot water is
  untouched. Many boilers already wait after a burn: check your boiler's own wait
  first.
- **Heating held**: a sensor that is on while the plugin holds heat back, by the outdoor cut-off,
  the limit of open valves or the least pause, or while only valves held open for the pump would
  call. It is there wherever control is set up, with any VT version, and gives the reason as a fixed
  code. Any automation or plugin may read it: the user guide lists every code.

### Changed

- **Versatile Thermostat 14**: the plugin tells VT when it holds heat back, so Auto-TPI no longer
  learns from those cycles. Only one plugin can do this: with Zone Boiler Demand, pick **Heating
  held** in its settings, where it offers that.
- **A room's call**: a room whose valve VT regulates in percent counts as calling only while the
  share VT gives it is above 0, as in VT 14, also with VT 13. Before, such a room at 0 could light
  the boiler through a circuit run by other automation and turn **Gives no heat** on.
- **Low-flow alarm**: with every valve closed and the pump running, it comes after about 3 minutes while the
  burner burns, or about 5 minutes from the flame going out, about 8 at most. Before, it came after 5 minutes in
  every case, counted from the valves closing. It stops nothing by itself.
- **Zone Boiler Demand on the Overview**: where that plugin decides, its answer, why, and what its
  zones ask for take the place of the **VT thresholds** tile, and the line at the top names it while
  it asks for no heat though rooms call. Shown only: control never reads it.
- **The assistants' tools**: they tell the limit of open valves whole: its status and problem, the
  rooms that lift the limits near freezing, and what keeps the low-flow alarm from coming. They tell
  too the valves a late command may have shut, when VT's activation delay ends, each room's two
  settings and whether it is near freezing, and the plugin's open repairs, each with its title. The
  journal tool gives the cause of a hold's end in words, beside the code. The status tool tells why
  a valve was not kept open (`not_held`), for each valve VT closed itself. A setting that lists
  rooms comes with the rooms' names beside the list (`value_names`; in the journal `before_names` and
  `after_names`), `null` for a room not exposed. An answer says `incomplete` when a part of it could
  not be read, so an empty field is no longer taken for "none". They only read.
- **The diagnostics file**: it lists what the plugin could not read since Home Assistant started
  (`read_failures`), by place and kind of error, with how often and when. It names nothing of your
  house. Send it with a problem report. Empty is normal.

### Fixed

- **Why the boiler does not heat**: **Heat call**, **Control state** and **Gives no heat** name a
  hold of the plugin's own (the outdoor cut-off, the limit of open valves) as the reason while VT
  would call, or a held circuit asks; a lock is always named. Before, the cut-off was named where
  VT's own thresholds would not have called either.
- **Heat call after an error**: when control fails by an error of its own and hands the boiler back,
  **Heat call** is unknown, with the reason that the plugin does not control the boiler. Before, it
  kept what it showed last, "on" too.
- **Whose water the boiler gives**: the line "Calling now" says it means the rooms on that water.
  Before, it could read as every room that calls.
- **Mild days not checked**: the boiler diagnosis now says what is missing and, while the house is
  measured, how far that has got, such as "13 of 21 heating days". Before, it always named the same
  three inputs, and some texts told you to enter the heat loss, which the plugin only measures.
- **After a restart**: where the plugin held the boiler and its settings have not changed, it goes on
  with its last command at once, heating included, as the user guide says. Before, on an installation
  first set up with version 0.2.3 or later, every restart of Home Assistant gave the boiler back
  first, and heating came again only once VT had handed its rooms over.
- **Rooms' names**: a room keeps its name in the repairs and sensors while Versatile Thermostat
  reloads or is switched off. Before, it was named by its entity ID just then.
- **The assistants' tools and your privacy**: two tools named rooms not exposed to the assistant;
  now they only count them. The Boiler status tool named every room on the water in use
  (`rooms_not_exposed` is the count), and the Rooms and the boiler tool every thermostat under
  another one (`drives_not_exposed`). A room under a thermostat that is not exposed is now called by
  its own thermostat's name. Before, every tool called it by the other one's.

## [0.3.3] — 2027-01-01

### New

- **The boiler's own pauses**: with the advanced setting "Count the boiler's own pauses", **Gives no
  heat** is also on while the boiler waits with its pump standing. Off by default. Set SmartPI 1.2.1
  or later, hot-water heating and a water sensor in each room first: the user guide tells how.

### Changed

- **SmartPI 1.2.1**: the plugin is tested on it. In rooms with SmartPI's hot-water heating, its
  water sensor and **Gives no heat** picked, SmartPI now makes up for pauses of the boiler under
  30 minutes, such as heating hot water. A room may then go a little above its setpoint.
- **Underfloor heating on a steep curve**: the circuit's form warns when the circuit's own heating
  curve is too steep for a floor. Lower its slope on the Smart Boiler page: marking rooms as
  underfloor does not change it.
- **Clearer circuit settings**: the fixed mixing valve's field is now called "Valve setting"
  (before, "Fixed temperature"), and the form says at once what a valve run by the plugin requires.
  The user guide tells how to add a circuit; in Polish the valve's controller is "Regulator"
  everywhere.

### Fixed

- **Blocked control**: AI assistants name what keeps control from running, and why an alarm cannot
  be judged. On the VTherm Dashboard's Overview, Control needs a look then, and when it gave the
  boiler back. Before, it was shown as fine.
- **New circuit behind a mixing valve**: its heating curve starts with the slope for floors, 0.5,
  wherever all its rooms have underfloor heating. Before, the house's only circuit and one fed by
  single devices started with 1.2, so a floor could get water hotter than it needs. A slope already
  stored stays: check it on the Smart Boiler page.

## [0.3.2] — 2026-12-30

### Before you update

- **Hot water has priority**: check this setting if the plugin runs a mixing valve by its position.
  Turn it off only where the rooms still get heat while hot water is made.
- **Restart indicator**: change it if you picked a sensor that cannot show a restart, such as a
  temperature. It would show a restart again and again.

### New

- **Silent outdoor sensor**: an alarm and a repair issue come before VT cuts the heat of rooms that
  want much. A sensor that keeps its last value, as with a flat battery, is told only after the
  cut.
- **Restarts of the boiler's interface**: a card in Analyses, Diagnostics counts them over 24 hours
  and 7 days. It needs a restart indicator.
- **Failed ignitions and flame losses**: the same card counts them too, once the boiler's counts
  are picked in Faults and safety. The user guide tells how to make the gateway ask for them.
- **AI assistants (MCP)**: a new tool, Boiler analyses, tells the burner's starts and the gas
  against the weather. The other tools tell the silent sensor, the restarts and the failed
  ignitions.

### Changed

- **Mixing valve run by position, hot water**: while hot water heats, the valve only closes, and
  may open a little after 22 minutes. Before, it could open while no heat came, and hot water left
  in the pipes made it close for safety. The floor may be a little cooler for a while.
- **Mixing valve run by position, water too warm**: from 3 °C above its target, the valve closes
  faster, so the safety has to step in less often.
- **Analyses tab**: three sub-tabs for burner activity, energy and diagnostics. The burner's starts
  show as bars by day and by hour, and the energy signature gives its result first.
- **VTherm Dashboard**: the plugin's pages stand under the headings Burner, Energy, Diagnostics and
  Configuration.

### Fixed

- **Unstable ignition**: no false alarm after the gateway restarts or a new one is added.

## [0.3.1] — 2026-12-28

### Fixed

- **Low-flow warning**: it reads each valve's own opening and each relay's state. Before, it took
  the share of heat VT asks for, so it could warn with a valve held open, stay silent with one
  closed, and one room on a relay turned it off. It now comes after 5 minutes instead of 15, so it
  may also appear while the pump runs on as usual after the burner with every valve closed. Where
  water has another way, such as a radiator outside VT, tick **Bypass or low-loss header**.

## [0.3.0] — 2026-12-27

### Before you update

- **After the update, refresh Home Assistant's page** in the browser (Ctrl+F5): otherwise new
  notices may show no text.
- **Two or more circuits fed straight from the boiler**: control stays off until you say in
  Repairs which water each one gets.
- **Control no longer returns by itself** after another controller took over. Press "Restore
  control" in Repairs, or the house may stay without heat.
- **Automations that read the heat loss**: check `source`. The value `early` does not count yet.

### New

- **Water for the circuits that call**: the boiler gives the water of the calling circuit that
  needs the warmest. Before, the water came from one curve. When a circuit that needs warmer water
  starts to call, the setpoint goes at once to 2 °C below its water and the ramp does the rest,
  so the radiators do not wait a quarter of an hour. Beside a mixing valve the plugin runs by
  position, the valve partly closes in the same step; where it cannot follow, and beside a valve run by
  its controller's target, the water still rises by the ramp. Where the water now rises at once, a
  Setpoint ramp raised for slow rises can be set back.
- **Floor curve ramp**: you can set how fast the water falls once a warmer circuit stops calling,
  0.1 to 10 °C a minute, in the item Boiler water temperature. It shows only where a circuit has
  water of its own. Too high may make the boiler cycle; too low keeps the water too warm for
  longer. Empty, the fall goes by Setpoint ramp.
- **Several circuits**: each circuit fed straight from the boiler has its own water and its own
  highest water.
- **Underfloor heating that shares a circuit with radiators**: right under the list of its rooms
  you can choose its own curve or a fixed temperature for when only the floor heats. Until you
  choose, it follows the radiators' curve, and Repairs asks once; "Leave as it is" is chosen
  already.
- **Confirming a floor's water**: in Repairs, a floor's own water and a limit above 55 °C are
  confirmed on a separate step. It names your range beside the 45 °C advised for everyday use and
  the 55 °C safety limit of the screed and the pipes, and warns above either. An old limit above
  55 °C that was never confirmed is asked about once.
- **A circuit the boiler mixes**: one second circuit can be controlled over ESPHome, or over
  EMS-ESP through a mixing module. It has not been tried on a real module: check that a setpoint
  of 0 stops your boiler.
- **Water before a mixer**: you can set how much warmer the boiler's water is than the water after
  the mixer, 0 to 20 K. Before, it was always 5 K.
- **Heat loss and heating threshold**: the first heat loss shows from the third heating day, with
  its accuracy, and beside the threshold where the days point. Control uses neither.
- **Undoing a reset**: a reset of either value can be undone for up to a year. Only administrators
  and automations can reset and undo.
- **Page and VTherm Dashboard**: they show whose water the boiler gives now, each room's water and
  every circuit's curve.
- **Heating curve in the VTherm Dashboard**: a widget on the Overview, after Boiler now, shows the
  curve and its water. It only shows: change the curve on the page. It is there only where control
  sets the water.

### Changed

- **Settings item**: Lowest water temperature is now **Boiler water temperature**. The field in
  it keeps its name.
- **Minimum flow temperature**: the suggestion compares burns by water temperature over several
  weeks and moves one step at a time. Where the burns do not settle it, the card says "Cannot
  tell".
- **A boiler with a lowest water of its own**: a warmer value the boiler reports gets one test
  before it counts as another controller.
- **Boiler now on the VTherm Dashboard**: it shows the setpoint sent to the boiler beside the
  curve's water, and why they differ. Before, it showed the curve's water alone.
- **With Zone Boiler Demand**: where that plugin is installed and enabled, Smart Boiler no longer
  checks which rooms cannot start the boiler alone, and its repair notices for them go. It no longer
  advises raising VT's thresholds either.
- **Versatile Thermostat**: tested on 13.0.2. The oldest supported version stays the same.

### Fixed

- **Highest water above 55 °C with underfloor heating**: the settings page can save it again.
  Warnings stand by their fields, and one confirmation keeps them all.
- **A boiler switched by a relay**: the relay's own settings can be changed on the settings page.
  Before, it showed only the first control form.
- **Minimum flow temperature**: burns are now judged with control on too, and a burn of 10 minutes
  or more counts even if Versatile Thermostat ended it. Before, in many houses hardly any burn
  counted.
- **Mixing valve run by position**: when its water is too hot or its sensor is lost, the valve is
  always told to close, again every minute. With the sensor lost and the valve still open after 3
  minutes, the boiler's water is held at the circuit's highest. Before, a valve opened by hand or by
  its own restart after the plugin had closed it was not told to close.
- **Valves VT regulates**: a room with an open valve counts as calling, even if its head reports
  idle.
- **Unstable ignition**: a failed start is no longer counted twice after a gateway restart.
- **Short burns**: a burn shorter than a second is kept when the plugin is reloaded.

## [0.2.8] — 2026-12-23

### Changed

- **VTherm Dashboard, the last 24 h**: where a modulation signal is picked in the plugin's
  settings, the widget on the dashboard's Overview now shows the burner's modulation chart at its
  bottom, under the day's charts: the value now or **Burner off**, the highest and the mean while
  burning, the day on a 0–100 % scale. It follows the moment picked or played above it. Before,
  the chart was only on the Smart Boiler page, its dashboard tab and the card **Boiler: burner
  modulation**; **Boiler now** gave the value alone.
- **Documentation**: the user guide, the README and the technical document now say what the plugin
  does in the places where they differed: the diagnosis needs about a week of data and 20 complete
  heating burns; the outdoor cut-off is described wherever the page, the dashboard and the AI
  tools show it; every state of control is named; the settings the guide left out have their
  labels. The README begins with the requirements and the installation, and its links are full
  addresses, for where it is shown outside GitHub. The guide no longer carries the update notes
  of the betas and of releases long past: what still holds is told where the guide describes
  the behaviour. Its longest paragraphs are lists now, with the page's pictures beside them. The
  guide says when the holds may light the burner again and which outdoor sensor is left out of
  the curve. The guide's parts "How it works" and "Alarms and repair issues" are in shorter
  sentences and paragraphs now, and say the same as before. The alarm "Long burn without
  warming" now says that two of its reasons, the water too cool and one room not warming, are
  named only once the water has reached its setpoint; before, the guide tied that to the first
  reason only.
  Before, those places were wrong or silent. What the plugin does is unchanged.
- **Tested versions**: the plugin is now tested on Versatile Thermostat 13.0.0 and SmartPI 1.2.0,
  with `vtherm_api` 0.14.1 as before, and its page is built with the VTherm Dashboard's SDK 0.5.2
  and tested in the dashboard 0.5.2. Before, the tests ran on VT 12.1.1, SmartPI 1.1.3 and the
  dashboard 0.4.0. The plugin needed no change, and Home Assistant 2026.11.0 is still the oldest it
  needs. It uses none of what VT 13 took out of its core (auto-start and stop, heating failure
  detection, auto-fan). The dashboard 0.5 is for VT 13: with VT 12 or older it shows VT's settings
  read-only, so keep the dashboard 0.4 there; the plugin's own page and settings do not depend on
  it. The repair issue "Versatile Thermostat is too old for the plugin" now names VT 13.0.0. With
  SmartPI 1.2, short gaps of heat, such as heating hot water, no longer hold a calibration back.

### Fixed

- **Boiler page, bars on a narrow screen**: a very short burn or safety bar near the end of the
  time shown starts at most 2 px before the lane's right end, so it stays inside the lane and its
  card. This holds for the day chart's lanes (on the page and in the VTherm Dashboard widget) and
  for the Burner tab's lane. Before, on a phone-width view, such a bar stuck out about 1 to 2 px
  past its card for a few minutes at a time. Other bars keep their place and width. Nothing to do
  after the update.
- **Outdoor sensor**: a sensor found stuck stays out of the heating curve and the outdoor cut-off
  until its reading moves 0.1 °C, also after a restart; on an OpenTherm Gateway a reading of exactly
  0 is no such move. One found reading too warm stays out while the weather entity gives no
  reading, until a check with the weather finds it good, but still counts where it reads colder
  than the held value or the weather entity's last-day average, which the curve then follows
  instead. The alarm "Control: outdoor sensor left out" no longer comes on for a sensor colder
  than the weather entity, and says why and since when. Before, the left-out sensor's own
  readings could carry the curve again and leave the house cold. Nothing to do after the update.
- **Mixing valve**: where a controller's lowest temperature is above the circuit's maximum, the
  boiler's water is held at that maximum at once when the mixed water is too hot, or its sensor
  is lost while the controller shows a higher target. A hold begun by too hot water goes on if
  the sensor is then lost. A repair issue names the controller. A position valve whose close is
  not sent for 3 minutes with the sensor lost does the same. Before, the water was held only
  3 minutes after a hot reading, never without the sensor. Set the controller's range to take
  values below the circuit's maximum. The alarms are now "Control: mixed water too hot" and
  "Control: mixed water's sensor lost".
- **Mixing valve, hand-back**: if the hand-back of a valve failed and the plugin no longer drives
  it — its circuit, its entity or control left the settings, or the plugin was removed, disabled
  or failed to set up —, one repair issue names the entity and what to set by hand. It stays until
  you confirm it, and after a restart it comes back only where it was lost, for example by a
  power cut before Home Assistant had saved it. The temperature it names is never above the
  circuit's highest water temperature; where that is not known, as for a valve held by an
  earlier version, it asks for a temperature that suits the circuit. There is
  none where another circuit drives the entity with control on. Renaming the entity is followed
  in the settings, and no longer loses the temperature it had before control. Before, the valve
  stayed as the plugin had left it, with no notice. The boiler's own hand-back is still retried
  until confirmed.
- **Boiler now, once the rooms stop calling**: moving water is drawn only as far as the last
  circuit it enters; where every circuit is closed, only the pump's green mark shows it runs. The
  boiler says **burning · no room calls** or **idle · the pump runs**. While rooms call and the
  boiler stands, its status line says why: VT's central boiler does not call or waits its
  activation delay, or the boiler reports a fault. Before, moving water ended nowhere, and nothing
  said why. Where the plugin does not see the rooms, the drawing is as before. Control is
  unchanged.
- **Page's use comparison in Polish**: the label says "Zużycie wobec wczoraj", as the sensor does.
  Before, it said yesterday against the day before; the figures were right.
- **VT's power threshold in the advice**: the plugin reads VT's central-boiler power threshold as
  the VT you run reads it. With VT 13 or later, a decimal value in kW keeps its fraction: 1.5 kW
  is 1500 W, and 0.8 kW is 800 W. With VT 12 or older, VT cuts the fraction off, and so does the
  plugin: 1.5 kW is 1 kW, and 0.8 kW is 0, which switches VT's power criterion off. Before, the
  plugin always cut it off, so with VT 13 its advice could name a wrong threshold: "a room cannot
  call", the page's numbers, the explanation of starts and the assistant. It only reads the
  threshold for advice and analyses; control and what is written to the boiler are unchanged.
  Nothing to do after the update.

### Diagnostics

- **Control state**: while the plugin keeps heating for the hold after VT's central boiler stops
  asking for heat (30 to 180 s, as worked out from your installation), its `reasons` say
  `vt_off_held`: VT's central boiler stopped asking for heat, and heating goes on for the hold of
  its "off". Before, they said `demand`, that VT's central boiler asks for heat, while VT no
  longer asked and the drawing beside said **burning · no room calls**. The hold, its length in
  `vt_off_hold_s`, and what is written to the boiler are unchanged. Where no hold runs
  (`vt_off_hold_s` 0), nothing changes.

## [0.2.7] — 2026-12-19

### Changed

- **Outdoor cut-off**: above 20 °C outdoors, central heating stays off even when VT calls, frost
  calls too; it comes back at 19 °C (a band of 1 K). On by default. A lost sensor holds it an hour
  at most, a source that stops reporting 6 hours at most; then heating follows VT. Mount the
  outdoor sensor out of the sun. Before, heating followed VT in warm weather too. After the
  update, acknowledge the notice in Repairs; to change it or switch it off, open the plugin's
  settings, **Control mode**. Hot water and circuits run by other automations heat as before.
- **Installation**: Home Assistant now installs each release's zip, its version written in it.
  Before, it installed the release tag's files. Nothing to do: the update comes as before.

### Fixed

- **Two temperature sensors in °F**: with Home Assistant in °F, **Building heating threshold** and
  **Minimum flow temperature for mild weather** now read 59 °F for 15 °C, on the sensors and on
  their cards. Before, they showed the °C figure under a °F label: 15 °C read as 15 °F. In °C
  nothing changes, and control never read them. History recorded before the update keeps the old
  figures, so a graph jumps at the update.
- **Journal's settings changes**: a changed temperature setting shows in Home Assistant's unit, as
  68 °F → 75 °F or 1.8 °F → 3 °F; in °C a difference now shows as °C, not K. Before, it showed the
  stored unit, as 20 °C → 23.89 °C even in °F, and 1 K → 2 K in °C.
- **Boiler drawing, no pump signal**: the water is drawn moving while the burner burns only where
  the page knows what it heats, the radiators or the hot water. A boiler with hot water and no
  hot-water or heating-active signal does not tell what the burner heats, so nothing moves there.
  The drawing is as it was; its notes in the settings and on the page now say so. For a boiler
  driven by a relay, the note now says **Pump running** appears once you read the boiler through
  another integration. Before, it sent you to a field that was not there.

## [0.2.6] — 2026-12-16

### Changed

- **Boiler drawing**: with no pump signal picked, the page draws the boiler's water moving while the
  burner burns for heating or hot water: to the heating side, or to the tank, with the pump and the
  valve's port green and the dashes running. It stops as the flame goes out. Water still goes only
  into circuits with a room open. Before, with no pump signal nothing was drawn moving. A pump
  signal still decides when picked. Colours, states and every value written stay as they were.

## [0.2.5] — 2026-12-16

### Changed

- **Home Assistant 2026.11.0 or later**: the plugin needs Home Assistant 2026.11.0, as Versatile
  Thermostat 12.1.1 does. Before, 2026.10.4 was enough. On Home Assistant 2026.10, stay on 0.2.4.
  The oldest VT supported stays 10.6.5.
- **Versatile Thermostat 12.1.1 and SmartPI 1.1.3**: the plugin is tested on them. VT 12.1 cancels
  its activation delay when the rooms stop calling during it, and starts a fresh one when they call
  again; the plugin heats no sooner than VT, and heating it holds through VT's delay still ends at
  most 30 s after that delay. A VT thermostat renamed in Home Assistant stays one of the plugin's
  rooms. Before, the tests ran on VT 12.0.0 and SmartPI 1.0.2, and with VT 12.0.0 a renamed
  thermostat left the rooms until VT's next reload.
- **Settings save**: saving the settings no longer hands the boiler back where control writes a
  setpoint that lapses by itself within a minute (an OpenTherm Gateway, EMS-ESP, or an entity
  declared as expiring) and stays on with the same connection. The new run takes the boiler up
  before the setpoint lapses; if it does not, the boiler's own control returns by itself, and a
  gateway without a thermostat stops heating. Before, every save handed back: a relay switched off
  and on, and the boiler briefly ran on its own control. Every other case still hands back.
- **Modulation cap**: the plugin no longer removes a cap the first beta (0.2.3-beta.1) may have
  left in the boiler, and writes nothing for it. Where its saved data says a cap may still be in
  force, Repairs shows "A modulation cap may still limit the boiler" once, with how to clear it on
  your device. Before, control removed such a cap at its first start and retried every minute. From
  0.2.3-beta.1 with the cap on, install 0.2.4 first and let it run a few minutes.
- **Control's name**: the entity is now **Control** (Polish **Sterowanie**), and the settings no
  longer say "experimental". Control still stays off until an administrator switches it on. An
  existing installation keeps its entity id (`binary_sensor.<device>_control_experimental`), so
  automations keep working; a new one gets `binary_sensor.<device>_control`. Before, it was
  **Control (experimental)**.
- **Heating curve**: drawn as an ordinary chart, the outdoor temperature rising to the right, so
  the curve falls to the right; the axis says "warmer to the right". A mark beyond the chart's ends
  widens the axis, up to ±40 °C. Before, it was drawn warmer on the left, as some controllers draw
  it, and such a mark fell outside the chart.
- **Boiler drawing**: the Smart Boiler page, its cards and the VTherm Dashboard's **Boiler now**
  show heated water only while the burner burns for heating, water moving only while the **Pump
  running** signal says a pump runs, and water going into a circuit only where a room device in it
  is open. A call with the burner not lit reads "called · the burner is not lit". Before, the
  boiler was drawn heating whenever the plugin's **Heat call** was on. Control and every value
  written to the boiler do not change.
- **"Calls the boiler for heat"**: the page, **Boiler now** and the alarms widget say **Calls the
  boiler for heat** while control passes a call on. Before, they said "Heating", though the boiler
  was only called. The entity's own state in Home Assistant does not change.
- **User guide**: "heat hot water now" examples for the OpenTherm Gateway, EMS-ESP and ESPHome
  OpenTherm, each putting the hot-water setpoint back when the request ends, at Home Assistant's
  start and after 10 minutes raised without a request. The plugin still writes nothing to hot
  water. With SmartPI 1.1, **Gives no heat** keeps SmartPI learning and holds its integral. Before,
  the guide had a generic example and EMS-ESP's `dhw.onetime`, and said SmartPI stops learning.

### Fixed

- **Heated water drawn with the burner off**: the drawing shows heated water in a circuit only while
  the burner burns for heating and a room device in it is open. Before, a call VT made by its power
  threshold with no room open was drawn as heated water flowing while the burner was off. Control
  and every value written to the boiler do not change.

### Diagnostics

- **Control state**: the attribute `modulation_cap_state` is gone.
- **Calling for heat**: new attribute `calling_emitters`, for each circuit with a room calling,
  what the calling rooms heat there: `floor`, `radiator` or `unknown`. The page reads it to draw
  which branch of a circuit took water. Control does not read it.
- **Control**: the attribute `experimental` is gone; it was always `true`.

The VTherm Dashboard 0.3.0 or later, before 1.0, shows the new drawing; checked with 0.4.0, which
SmartPI 1.1.3's screens need.

## [0.2.4] — 2026-12-14

These notes describe the whole plugin. Control is experimental and stays off until an
administrator switches it on in the plugin's settings.

### What it is

Smart Boiler for Versatile Thermostat is a plugin for
[Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat) (VT) that runs a
central heating boiler from what the rooms actually need: fewer and longer burns, more condensing
where the boiler condenses, less fuel per degree-day, with the same room comfort. Gas, oil,
electric or another fuel: any boiler Home Assistant can talk to, not a heat pump. VT's central
boiler still decides when the boiler heats; the plugin sets the boiler's water temperature, and
always knows how to hand the boiler back to its own control. It is not a room controller — the
rooms stay with VT and its algorithms — and it sends no data outside your Home Assistant.

### What it does

- **Monitor, and control when you choose.** It watches the boiler — burns and their length,
  starts per hour, condensing, hot-water draws, gas per degree-day, signal problems — and after 7
  days of data diagnoses it: fine, or worth a look and why. It tells why the burner stopped and
  why a burn ran long, names a sensor that cannot be what it was picked for, and suggests the
  lowest flow temperature for mild weather. An early warning that cannot be judged yet says what
  it lacks. Until you switch control on, the boiler runs as before.
- **Weather-compensated water temperature** on a curve of a slope and a shift, bounded by the
  lowest and the highest water temperature and by each circuit's maximum; the outdoor temperature
  slowed to the house's pace.
- **Heating on and off as VT decides.** VT's central boiler, with its own thresholds and
  activation delay, switches an on/off helper and the plugin follows it; the rooms are VT's
  thermostats marked "Used by central boiler". VT's "off" is held only while the burner burns,
  for a length worked out from your installation.
- **Circuits as you have them:** straight from the boiler — also behind a buffer or a low-loss
  header, with its own flow and return —, behind the boiler's own mixer, separate, behind a fixed
  valve, or behind a mixing valve the plugin runs — its own water, fixed or on a
  curve of its own, the valve driven through a controller that takes a target or by its position,
  closed when the mixed water is too hot or its sensor is lost. The boiler gets the water the
  warmest calling circuit needs. Each circuit's flow and return, where you have the sensors.
- **Writes through what you have:** the OpenTherm Gateway (Home Assistant's `opentherm_gw` or its
  firmware over MQTT), ESPHome OpenTherm, EMS-ESP, a relay for an on/off boiler, or another
  writable entity you pick — each connection described by a device file.
- **Hot water:** the boiler's own hot water and its setpoint where the connection has them, and a
  "Heat hot water now" request that your own automation answers, with an event at each end.
- **Safety first:** protection against short cycling, read-back of every write, never fighting
  another controller, nothing written to the boiler's permanent memory, and a safe hand-back to
  the boiler's own control on every exit — retried until confirmed. An entity picked for two roles
  or missing blocks control with its reason; alarms for the water pressure, the flue gas, a
  circuit too hot and control's own writes; repairs that say what to fix, one per room or sensor.
- **A Smart Boiler page in the sidebar:** the boiler at a glance — its status, the installation
  drawn from your settings, the heating curve with where it is now, the last 24 h as three charts
  to replay — then the burner, gas use, analyses, a journal of what the plugin decided and why,
  and the alarms, over a time range you pick. An administrator changes the curve
  there; control is switched in the plugin's settings.
- **In the VTherm Dashboard**, where it is installed: the alarms with what each check point
  found, the boiler now with its drawing, a Boiler tab, a widget on each thermostat and the
  plugin's settings — with nothing to set up.
- **Ask an AI assistant about the boiler:** eight read-only tools in Home Assistant's Assist set
  — the status, the alarms, the journal, the burner and the diagnosis, the curve, the rooms, hot
  water, the settings. None changes anything; what a tool answers goes to the AI provider you chose.
- In English and Polish, as Home Assistant's language; every option has a cautious default and a
  text that says what it does and what it risks.

### How it looks

Screenshots from a test Home Assistant, its boiler simulated — a hot-water tank, radiators
straight from the boiler and a floor behind a mixing valve the plugin runs: the Smart Boiler page's
top, and its last 24 h.

![The Smart Boiler page: the status, the tiles and the installation drawn from the settings](https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/v0.2.4/docs/images/overview-en.png)

![The last 24 h: the boiler's water, each circuit's water, hot water and the boiler's work](https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/v0.2.4/docs/images/chart-en.png)

More in the [README](https://github.com/Shadow-230/vtherm-smart-boiler#how-it-looks).

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3, the test bench on
  2026.12.1 and the author's boiler on 2026.12.2.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the suite runs on VT
  12.0.0 and `vtherm_api` 0.14.1, its early warnings on the newest releases of each, and the test
  bench ran on VT 12.0.0. Any VT zone algorithm works.
- The VTherm Dashboard, where you use it: 0.3.0 or later, before 1.0; checked with 0.3.1.

### Installing

Add `Shadow-230/vtherm-smart-boiler` in the Marketplace (Home Assistant 2026.11 and later) or as a
custom repository in HACS, install it — Home Assistant offers `v0.2.4` —, and restart Home
Assistant; then the plugin's setup asks for the boiler's signals, the circuits and, when you want
it, control. Step by step: the user guide, sections 2 (installation) and 3 (quick start).

### Tested, and its limits

- Every connection is tested against a simulated boiler on test Home Assistant instances; the
  OpenTherm Gateway over MQTT, stand-alone, has run the author's boiler since 2026-12-08, with no
  fault in control. The release's criteria were checked there before it: control's alarms, every
  setpoint confirmed, no hand-back but at the plugin's stops, starts, the rooms' comfort and gas
  per degree-day.
- What happens while Home Assistant is stopped depends on the connection: an OpenTherm Gateway
  without a thermostat stops heating within a minute, ESPHome keeps its last setpoint until it
  restarts, EMS-ESP returns to the boiler's own setting (the user guide, section 5).
- A floor behind a mixing valve the plugin runs needs its own safety limiter, independent of any
  control: control stays off until you confirm it is fitted.

## [0.2.3] — 2026-12-14

The plugin's first release. These notes describe the whole plugin; what changed since the release
candidate is at the end. Control is experimental and stays off until an administrator switches it
on in the plugin's settings.

### What it is

Smart Boiler for Versatile Thermostat is a plugin for
[Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat) (VT) — not part of VT
and not made by its authors — that runs a central heating boiler from what the rooms actually
need: fewer and longer burns, more condensing where the boiler condenses, less fuel per
degree-day, with the same room comfort. Gas, oil, electric or another fuel: any boiler Home
Assistant can talk to, not a heat pump. VT's central boiler still decides when the boiler heats;
the plugin sets the boiler's water temperature, and always knows how to hand the boiler back to
its own control. It is not a room controller — the rooms stay with VT and its algorithms — and it
sends no data outside your Home Assistant.

### What it does

- **Monitor, and control when you choose.** It watches the boiler — burns and their length,
  starts per hour, condensing, hot-water draws, gas per degree-day, signal problems — and after 7
  days of data diagnoses it: fine, or worth a look and why. It tells why the burner stopped and
  why a burn ran long, names a sensor that cannot be what it was picked for, and suggests the
  lowest flow temperature for mild weather. An early warning that cannot be judged yet says what
  it lacks. Until you switch control on, the boiler runs as before.
- **Weather-compensated water temperature** on a curve of a slope and a shift, bounded by the
  lowest and the highest water temperature and by each circuit's maximum; the outdoor temperature
  slowed to the house's pace.
- **Heating on and off as VT decides.** VT's central boiler, with its own thresholds and
  activation delay, switches an on/off helper and the plugin follows it; the rooms are VT's
  thermostats marked "Used by central boiler". VT's "off" is held only while the burner burns,
  for a length worked out from your installation.
- **Circuits as you have them:** straight from the boiler — also behind a buffer or a low-loss
  header, with its own flow and return —, behind the boiler's own mixer, separate, behind a fixed
  valve, or behind a mixing valve the plugin runs — its own water, fixed or on a
  curve of its own, the valve driven through a controller that takes a target or by its position,
  closed when the mixed water is too hot or its sensor is lost. The boiler gets the water the
  warmest calling circuit needs. Each circuit's flow and return, where you have the sensors.
- **Writes through what you have:** the OpenTherm Gateway (Home Assistant's `opentherm_gw` or its
  firmware over MQTT), ESPHome OpenTherm, EMS-ESP, a relay for an on/off boiler, or another
  writable entity you pick — each connection described by a device file.
- **Hot water:** the boiler's own hot water and its setpoint where the connection has them, and a
  "Heat hot water now" request that your own automation answers, with an event at each end.
- **Safety first:** protection against short cycling, read-back of every write, never fighting
  another controller, nothing written to the boiler's permanent memory, and a safe hand-back to
  the boiler's own control on every exit — retried until confirmed. An entity picked for two roles
  or missing blocks control with its reason; alarms for the water pressure, the flue gas, a
  circuit too hot and control's own writes; repairs that say what to fix, one per room or sensor.
- **A Smart Boiler page in the sidebar:** the boiler at a glance — its status, the installation
  drawn from your settings, the heating curve with where it is now, the last 24 h as three charts
  to replay — then the burner, gas use, analyses, a journal of what the plugin decided and why,
  and the alarms, over a time range you pick. An administrator changes the curve
  there; control is switched in the plugin's settings.
- **In the VTherm Dashboard**, where it is installed: the alarms with what each check point
  found, the boiler now with its drawing, a Boiler tab, a widget on each thermostat and the
  plugin's settings — with nothing to set up.
- **Ask an AI assistant about the boiler:** eight read-only tools in Home Assistant's Assist set
  — the status, the alarms, the journal, the burner and the diagnosis, the curve, the rooms, hot
  water, the settings. None changes anything; what a tool answers goes to the AI provider you chose.
- In English and Polish, as Home Assistant's language; every option has a cautious default and a
  text that says what it does and what it risks.

### How it looks

Screenshots from a test Home Assistant, its boiler simulated — a hot-water tank, radiators
straight from the boiler and a floor behind a mixing valve the plugin runs: the Smart Boiler page's
top, and its last 24 h.

![The Smart Boiler page: the status, the tiles and the installation drawn from the settings](https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/v0.2.4/docs/images/overview-en.png)

![The last 24 h: the boiler's water, each circuit's water, hot water and the boiler's work](https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/v0.2.4/docs/images/chart-en.png)

More in the [README](https://github.com/Shadow-230/vtherm-smart-boiler#how-it-looks).

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3, the test bench on
  2026.12.1 and the author's boiler on 2026.12.2.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the suite runs on VT
  12.0.0, SmartPI 1.0.2 and `vtherm_api` 0.14.1, its early warnings on the newest releases of each,
  and the test bench ran on VT 12.0.0 with SmartPI 1.0.2. Any VT zone algorithm works; SmartPI and
  Auto-TPI are optional.
- The VTherm Dashboard, where you use it: 0.3.0 or later, before 1.0; checked with 0.3.1.

### Installing

Add `Shadow-230/vtherm-smart-boiler` in the Marketplace (Home Assistant 2026.11 and later) or as a
custom repository in HACS, install it — Home Assistant offers `v0.2.3` —, and restart Home
Assistant; then the plugin's setup asks for the boiler's signals, the circuits and, when you want
it, control. Step by step: the user guide, sections 2 (installation) and 3 (quick start).

### Upgrading from the release candidate or a beta

- **From 0.2.3-rc.1:** reload the browser page after the update. Nothing else needs doing: no
  setting changes, and control works as in the release candidate.
- **From a beta:** the user guide's update notes (section 2) say what each step needs; each
  version's section below lists its changes.

### Tested, and its limits

- Every connection is tested against a simulated boiler on test Home Assistant instances; the
  OpenTherm Gateway over MQTT, stand-alone, has run the author's boiler since 2026-12-08, with no
  fault in control. The release's criteria were checked there before it: control's alarms, every
  setpoint confirmed, no hand-back but at the plugin's stops, starts, the rooms' comfort and gas
  per degree-day.
- What happens while Home Assistant is stopped depends on the connection: an OpenTherm Gateway
  without a thermostat stops heating within a minute, ESPHome keeps its last setpoint until it
  restarts, EMS-ESP returns to the boiler's own setting (the user guide, section 5).
- A floor behind a mixing valve the plugin runs needs its own safety limiter, independent of any
  control: control stays off until you confirm it is fitted.

### Since 0.2.3-rc.1

- **Water pressure falling is judged when the boiler burns nearly all day.** It reads the pressure
  only at still moments, the flame off for 10 minutes. The pump's push raises the reading: mixing
  moments with the pump standing and running made the warning unknown for days, or could have
  shown a drop that was not there. Where the pump's signal or the boiler's heating mode is
  mapped, the two are now never compared — the standing moments first, the running ones where
  those are too few, as with a pump that runs all season. Where the last day holds too few still
  moments, the last 48 or 72 hours are taken.
- **Heating hysteresis drifting shows "does not apply"** where the burns end with VT's call, as
  under the plugin's control, instead of "cannot be judged" for good: it is measured on the pauses
  the burner makes by itself while asked, and those then hardly ever come.
- **An early warning that cannot be judged says what it lacks**, as "still readings in the last
  72 h: 7, needed: 15": on its entity, in the VTherm Dashboard's **Boiler: alarms and warnings**,
  on the Smart Boiler page's Status tab and to an AI assistant.
- **An alarm that does not apply is no longer shown as clear** on the Smart Boiler page's Status
  tab: the hysteresis drift where the burns end with the call, and a circuit's water too hot
  where no circuit's own flow is measured, are folded apart as **not applicable**, each with why.
- **The installation's drawing is bigger, and the same size everywhere.** On a laptop it was
  small: it is now drawn at its full size, up to 820 × 500 px, on the Smart Boiler page, in the
  VTherm Dashboard's Boiler tab and in its **Boiler now** widget alike — the widget's drawing was
  smaller than the tab's. Below 1300 px of width the boiler's values go under the drawing instead
  of beside it, so the drawing keeps its size. On a phone the screen's width still sets it.
- **Gives no heat no longer turns on for a moment at Home Assistant's start.** VT's helper comes
  up off for a tenth of a second while VT starts; with a command kept through the start the
  plugin took that for VT not calling, and a zone algorithm reading the sensor (SmartPI's "heating
  unavailable") saw a cut. It now keeps its last value until the start is over, but for a
  hand-back or the boiler's fault, told at once.
- **An AI assistant reads the hold of VT's "off" in seconds.** The journal tool told it as a
  temperature ("held 60 °C", and with Home Assistant in °F a number turned into degrees); it now
  says "held 60 s", as the page does, with its rule in words.
- **"The boiler could not be handed back yet" no longer comes up for a minute after a restart**
  where the boiler's device confirms the hand-back slowly. At a stop the plugin now waits up to
  10 s for the confirmation, not 5 s: an OTGW over MQTT confirmed it in 3–5 s and missed the 5 s
  at 3 of 7 Home Assistant restarts, its repair issue then up until control took the boiler again.
  A hand-back the stop still does not see confirmed is now logged as a warning and shown in the
  journal as **Hand-back sent, not confirmed yet**; before, it left no trace.
- **A water pressure change of exactly 0.2 bar** no longer warns or not by a floating-point
  remainder: a change must be more than the limit, for every trend.

## [0.2.3-rc.1] — 2026-12-12 — release candidate

The first release candidate of 0.2.3, the plugin's first release: the code meant for the release,
given a week on a real boiler before it. These notes describe the whole plugin, not only what
changed since the betas; what changed since the eighth beta is at the end. Control is
experimental and stays off until an administrator switches it on in the plugin's settings.

### What it is

Smart Boiler for Versatile Thermostat is a plugin for
[Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat) (VT) — not part of VT
and not made by its authors — that runs a central heating boiler from what the rooms actually
need: fewer and longer burns, more condensing where the boiler condenses, less fuel per
degree-day, with the same room comfort. Gas, oil, electric or another fuel: any boiler Home
Assistant can talk to, not a heat pump. VT's central boiler still decides when the boiler heats;
the plugin sets the boiler's water temperature, and always knows how to hand the boiler back to
its own control. It is not a room controller — the rooms stay with VT and its algorithms — and it
sends no data outside your Home Assistant.

### What it does

- **Monitor, and control when you choose.** It watches the boiler — burns and their length,
  starts per hour, condensing, hot-water draws, gas per degree-day, signal problems — and after 7
  days of data diagnoses it: fine, or worth a look and why. It tells why the burner stopped and
  why a burn ran long, names a sensor that cannot be what it was picked for, and suggests the
  lowest flow temperature for mild weather. Until you switch control on, the boiler runs as before.
- **Weather-compensated water temperature** on a curve of a slope and a shift, bounded by the
  lowest and the highest water temperature and by each circuit's maximum; the outdoor temperature
  slowed to the house's pace.
- **Heating on and off as VT decides.** VT's central boiler, with its own thresholds and
  activation delay, switches an on/off helper and the plugin follows it; the rooms are VT's
  thermostats marked "Used by central boiler". VT's "off" is held only while the burner burns,
  for a length worked out from your installation.
- **Circuits as you have them:** straight from the boiler — also behind a buffer or a low-loss
  header, with its own flow and return —, behind the boiler's own mixer, separate, behind a fixed
  valve, or behind a mixing valve the plugin runs — its own water, fixed or on a
  curve of its own, the valve driven through a controller that takes a target or by its position,
  closed when the mixed water is too hot or its sensor is lost. The boiler gets the water the
  warmest calling circuit needs. Each circuit's flow and return, where you have the sensors.
- **Writes through what you have:** the OpenTherm Gateway (Home Assistant's `opentherm_gw` or its
  firmware over MQTT), ESPHome OpenTherm, EMS-ESP, a relay for an on/off boiler, or another
  writable entity you pick — each connection described by a device file.
- **Hot water:** the boiler's own hot water and its setpoint where the connection has them, and a
  "Heat hot water now" request that your own automation answers, with an event at each end.
- **Safety first:** protection against short cycling, read-back of every write, never fighting
  another controller, nothing written to the boiler's permanent memory, and a safe hand-back to
  the boiler's own control on every exit — retried until confirmed. An entity picked for two roles
  or missing blocks control with its reason; alarms for the water pressure, the flue gas, a
  circuit too hot and control's own writes; repairs that say what to fix, one per room or sensor.
- **A Smart Boiler page in the sidebar:** the boiler at a glance — its status, the installation
  drawn from your settings, the heating curve with where it is now, the last 24 h as three charts
  to replay — then the burner, gas use, analyses, a journal of what the plugin decided and why,
  and the alarms, over a time range you pick. An administrator changes the curve
  there; control is switched in the plugin's settings.
- **In the VTherm Dashboard**, where it is installed: the alarms with what each check point
  found, the boiler now with its drawing, a Boiler tab, a widget on each thermostat and the
  plugin's settings — with nothing to set up.
- **Ask an AI assistant about the boiler:** eight read-only tools in Home Assistant's Assist set
  — the status, the alarms, the journal, the burner and the diagnosis, the curve, the rooms, hot
  water, the settings. None changes anything; what a tool answers goes to the AI provider you chose.
- In English and Polish, as Home Assistant's language; every option has a cautious default and a
  text that says what it does and what it risks.

### How it looks

Screenshots from a test Home Assistant, its boiler simulated — a hot-water tank, radiators
straight from the boiler and a floor behind a mixing valve the plugin runs: the Smart Boiler page's
top, and its last 24 h.

![The Smart Boiler page: the status, the tiles and the installation drawn from the settings](https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/v0.2.4/docs/images/overview-en.png)

![The last 24 h: the boiler's water, each circuit's water, hot water and the boiler's work](https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/v0.2.4/docs/images/chart-en.png)

More in the [README](https://github.com/Shadow-230/vtherm-smart-boiler#how-it-looks).

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3, the test bench on
  2026.12.1 and the author's boiler on 2026.12.2.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the suite runs on VT
  12.0.0, SmartPI 1.0.2 and `vtherm_api` 0.14.1, and the test bench ran on VT 12.0.0 with SmartPI
  1.0.2. Any VT zone algorithm works; SmartPI and Auto-TPI are optional.
- The VTherm Dashboard, where you use it: 0.3.0 or later, before 1.0; checked with 0.3.1.

### Installing

Add `Shadow-230/vtherm-smart-boiler` in the Marketplace (Home Assistant 2026.11 and later) or as a
custom repository in HACS, switch on its pre-release switch, pick `v0.2.3-rc.1`, and restart Home
Assistant; then the plugin's setup asks for the boiler's signals, the circuits and, when you want
it, control. Step by step: the user guide, sections 2 (installation) and 3 (quick start).

### Upgrading from a beta

- **From 0.2.3-beta.8:** reload the browser page after the update. Nothing else needs doing: no
  setting changes, and control works as in the eighth beta.
- **From an earlier beta:** the user guide's update notes (section 2) say what each step needs;
  each beta's section below lists its changes.

### Tested, and its limits

- Every connection is tested against a simulated boiler on test Home Assistant instances; the
  OpenTherm Gateway over MQTT, stand-alone, has run the author's boiler since 2026-12-08, with no
  fault in control.
- What happens while Home Assistant is stopped depends on the connection: an OpenTherm Gateway
  without a thermostat stops heating within a minute, ESPHome keeps its last setpoint until it
  restarts, EMS-ESP returns to the boiler's own setting (the user guide, section 5).
- A floor behind a mixing valve the plugin runs needs its own safety limiter, independent of any
  control: control stays off until you confirm it is fitted.

### Since 0.2.3-beta.8

- **The alarms' summary says where to look.** With no alarm or warning on, the VTherm Dashboard's
  **Boiler: alarms and warnings** names each check point that needs a look and what it found —
  for the boiler diagnosis, the problems it found, such as frequent starts — instead of "a check
  point needs a look"; else each check point that cannot be checked now.
- **The Burner tab says when there are too few full burns.** With fewer than 5 complete heating
  burns in the time shown, **Typical burn** and **Short burns** say so and how many there are,
  instead of a figure such as 100 % from a single burn.
- **The OpenTherm Gateway over MQTT is checked on a real boiler.** Its device file says so, and
  that a gateway without a thermostat keeps hot water allowed through its own restart.
- **A circuit is shown by the name you gave it.** A circuit named "Dom" in the settings is "Dom"
  on every view; one given no name is "Circuit 1", as the settings' menu calls it — no longer a
  bare "1" on the chart **The last 24 h**, its valve's lane, the Overview's tile or the signals.
- **A mixing valve's words under the drawing are no longer cut.** In Polish its state ran past the
  three lines under the circuit ("sterowanie go nie…"); it is now said in short words, as on its
  tile ("nie prowadzi"), and the whole words show when you point at them.
- **Texts with a count read right for any number.** A noun changes with the number — in Polish
  for 1, for 2 to 4 and for 5 and more — and a text has one form, so the Burner tab said "1
  krótkich" and "1 paleń", and early on the diagnosis "w ostatnich 1 dniach" or "over the last 1
  days". Wherever a count can be 1 or 2 to 4 it now follows its words, as in "krótkie (poniżej 10
  min): 1": the Burner tab, the boiler diagnosis's reasons and figures, the journal, the
  settings' "Now:" lines, VT's cycle and the lowest-water advice in the repairs.
- **An alarm that is off is not "cannot be judged".** Neither the VTherm Dashboard's alarms widget
  nor the Smart Boiler page's Status tab lists, among the alarms that cannot be judged now, one
  whose feature is off because the rooms do not report what it needs — such as **No flow: valves
  closed, pump running** where no room reports its valve opening.

## [0.2.3-beta.8] — 2026-12-11 — beta

The eighth beta: a circuit behind a mixing valve run by the plugin, with its own curve set on the
Smart Boiler page and its water on every view; every circuit's flow and return, where you have
the sensors; the boiler's water from the warmest circuit that calls; one slowed outdoor
temperature for the whole house; VT's "off" held only while the burner burns, for a length worked
out from your installation; and the Overview's chart as three charts on one time axis, readable
on a phone. Control is still experimental and stays off until an administrator switches it on in
the plugin's settings.

### Upgrading from 0.2.3-beta.7

- **Reload the browser page** after the update.
- **Nothing else needs doing.** Without a mixing valve run by the plugin, the boiler's water is
  worked out as before.
- **A house with underfloor heating on another circuit than the curve's** now slows the outdoor
  temperature over about 12 hours instead of 3, for every curve: when it gets mild, the water
  stays a little warmer for longer.
- **Every circuit's form now asks its flow and return sensors**, both optional: add them where
  you have them — left empty, a circuit fed straight from the boiler shows the boiler's.
- **The hold of VT's "off" changes length by itself:** 2 minutes until your installation's last
  7 days give enough samples, then from 30 seconds to 3 minutes, or none. **Control state** shows
  it.

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3, and the test bench
  ran on 2026.12.1.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the suite runs on VT
  12.0.0, SmartPI 1.0.2 and `vtherm_api` 0.14.1, and the test bench ran on VT 12.0.0 with SmartPI
  1.0.2.
- The VTherm Dashboard, where you use it: 0.3.0 or later, before 1.0; checked with 0.3.1.

### Added

- **Every circuit's flow and return.** Every circuit asks, at every level, its own **Circuit flow
  sensor** and a new **Circuit return sensor**, both optional: whoever has the sensors adds them.
  Left empty, a circuit fed straight from the boiler shows the boiler's — pick its own behind a
  buffer or a separator. Each circuit with its own has a chart in **The last 24 h** — its flow,
  its return in the return's blue and, behind a mixing valve the plugin runs, its setpoint —;
  **Boiler now** shows its flow and return under the circuit (the boiler's stay in its water
  group, never twice); the
  installation's drawing shows them at its valve and beside its return pipe. The return is shown
  only: control never reads it. The form refuses a boiler signal as a circuit's own flow or
  return, and the circuit's flow sensor or another circuit's entity as its return.
- **The Smart Boiler page names what blocks control.** While control may not run, the status
  under **Not allowed** lists each blocker — for example a floor's safety limiter not confirmed —
  so the page says what to fix; before, it said only **Not allowed**.
- **A circuit behind a mixing valve, run by the plugin.** A new circuit type, **Mixing valve run
  by the plugin**, for underfloor heating — or any circuit — behind a motorised mixing valve. Its
  water is one fixed temperature or a curve of its own, never above the circuit's highest water
  temperature, which it needs; for a floor the form offers
  45 °C. The plugin drives the valve in one of two ways: it writes the circuit's water to a
  controller that takes a target temperature (a `number`, `input_number` or `climate` entity), or
  it sets the valve's position, 0–100 %, itself, from the mixed water's sensor after the valve (a
  `valve` or `number` entity). If the mixed water stays 2 °C above the circuit's highest water
  temperature for a minute, or its sensor is lost, the valve closes and an alarm says why; if the
  water is still too hot 3 minutes after the close, the boiler's water is capped at the circuit's
  highest water temperature and a third alarm says the valve does not close. A floor needs its
  own safety limiter (EN 1264-4): control stays off until you confirm it is fitted. When control
  lets go, a controller gets back the target it had, never above the circuit's highest water
  temperature, and a valve set by position is left closed — the floor without heat rather than
  too hot. The circuit's pump stays your installation's; a three-point actuator on two switches
  is not supported. **Control state**, the journal, the diagnostics and the AI assistants' tools
  show each such circuit; a repair issue warns where the boiler's highest water temperature is
  too low for the valve to give the circuit its highest water.
  Its curve starts from the slope its rooms give — 0.5 where all are underfloor, else 1.2 — and no
  shift; you change both on the Smart Boiler page, as the main curve's: in **Preview changes**,
  pick the curve to change above the sliders — **Main** or the circuit's name —, see its new line
  drawn in its colour, and save it with the main curve's.
- **A mixing circuit on every view.** A sensor per circuit behind a mixing valve the plugin runs,
  **Mixed water setpoint, circuit N**, kept in history with its valve's state. The chart **The
  last 24 h** draws the circuit's own chart under the boiler's water — its mixed water and its
  setpoint, in the circuit's colour, a close for safety shaded — and a lane for its valve; the
  Overview has a tile with its mixed water, setpoint and state; **Boiler now** in the VTherm
  Dashboard shows its mixed water and setpoint as figures and its own curve in words, and the
  circuit straight from the boiler names the main curve; **Status and alarms → Signals** has a row
  for its mixed water's sensor. Its chart fills from the update on.

### Changed

- **A mixing circuit's target is named setpoint**, as the boiler's water is, on the page, in the
  VTherm Dashboard and in the journal. The words under the installation's drawing leave out what
  stands beside the valve already, so the valve's state is no longer cut off.
- **The boiler's water with several circuits.** The boiler gives the water the warmest circuit
  that calls needs: the straight circuit's curve, a mixed circuit's own water plus 5 °C, or the
  need of a circuit run by other automation. With only the floor calling, the boiler runs cooler:
  at 0 °C outside, with the radiators on 45 °C and the floor on 30 °C, it gives 35 °C. A circuit
  keeps its claim for 30 minutes after its last call, so the water does not jump with each
  radiator cycle: it rises at once, and falls once the warmer circuit has not called for that
  long. Without a mixing valve run by the plugin the water is the same as before.
- **One outdoor temperature for the whole house.** Every curve reads the same slowed outdoor
  temperature, as boiler makers set it once for the building. It follows a 12-hour mean where any
  room of the house has underfloor heating, on any circuit, else a 3-hour one. A house whose floor
  is on another circuit than the curve's now uses 12 hours: its water stays a little warmer for
  longer when it gets mild.
- **The hold of VT's "off" never lights the burner, and its length comes from your
  installation.** The plugin holds VT's "off", and heating through VT's activation delay, only
  while the burner burns for heating: with the flame off, or hot water running, VT's decision
  applies at once, and the flame going out or hot water starting ends a hold. Without a flame
  signal, or with it unavailable or stale, the holds work by time, as before. The hold's length
  is worked out at the start and once a day from the last 7 days: each VT "off" while the burner
  burned, and how soon the rooms called again, VT's activation delay left out. It is 2 minutes
  until there are 20 such "offs", or while VT's activation delay is not known. Where at least 1 in
  3 of them saw the rooms call again within 3 minutes, it is long enough for 8 in 10 of those quick
  returns, from 30 seconds to 3 minutes. Where fewer did, there is no hold where VT has an
  activation delay, as VT cannot come back sooner, and 30 seconds where it has none. It moves at most 30 seconds a
  day. **Control state** shows it (`vt_off_hold_s`, `vt_off_hold_source`), the journal notes
  each change, the diagnostics hold its samples, and the AI assistants' **Settings** tool lists
  it. The hold through VT's activation delay keeps its own limit: VT's delay and 30 seconds.
- **The Overview's chart is three charts on one time axis, readable on a phone.** Before, flow
  and return drawn point by point made a dense band of spikes, and five lines of close colours
  shared it. Now the boiler's water shows the flow as a band from its lowest to its highest, with
  its mean as a line, the return, the setpoint dashed, and the times the boiler heated hot water
  shaded, so the spikes they cause are explained. Hot water shows the tank and its setpoint; it
  is left out where no tank is picked. The boiler's work shows the lanes as before, each with its
  state at the moment marked. One line marks the moment on all three, with its time above; each
  legend entry shows its value then, and a tap on it hides its line or shows it again. The
  temperature axes fit the values shown, and the time axis has more hour marks. The water the
  plugin asks for is named **setpoint** now, on the chart and on the tile **Water — setpoint**.
  The card **Boiler: last 24 h** and the VTherm Dashboard show the same.

### Fixed

- **The AI assistants' Settings tool tells a mixing valve's settings only where they apply.**
  A circuit without a mixing valve run by the plugin no longer lists the valve's fields with their
  defaults; a circuit with one lists only what its choices use — the fixed water for a fixed
  setpoint, the curve's slope and shift on its own curve, the entity of its own drive.

## [0.2.3-beta.7] — 2026-12-09 — beta

The seventh beta: "Heat hot water now" becomes a request that your own automation answers, with
an event at each end; repairs that last, one per room, thermostat, sensor or circuit, with an
"Ignore" that holds; heating held through VT's activation delay; the comfort correction no
longer offered; the page named Smart Boiler in every language; and a read-only Settings tool for
AI assistants. Control is still experimental and stays off until an administrator switches it on
in the plugin's settings.

### Upgrading from 0.2.3-beta.6

- **Reload the browser page** after the update.
- **"Heat hot water now" is a request now.** The plugin no longer raises the hot-water setpoint
  itself: your own automation acts on the new sensor **Hot water: heat-now request** (the user
  guide's §13 has examples). If you picked a script or a button in **Your "heat hot water now"
  script or button**, start it from an automation on the request instead; the field is gone.
- **An automation that calls `vtherm_smart_boiler.heat_hot_water_now` with `config_entry_id`** is
  refused now: the action takes no field.
- **A hot-water setpoint the old run left raised** is put back once at the first start; if that
  fails, a repair names the value to set by hand.
- **The comfort correction is off after the update**, also where you had switched it on: it is
  not offered in this version. The water follows your curve; where a room stays cold, raise the
  curve. Its limit stays stored, and the button **Reset comfort correction** goes.
- **Some repairs are one per room, thermostat, sensor or circuit now:** short cycles in Versatile
  Thermostat (per room), the thermostats VT's central boiler leaves out (per thermostat, each with
  its own **Fix**), ESPHome sensors that do not repeat (per sensor) and a heating circuit with no
  rooms (per circuit). The one repair for all goes at the first start; if you had ignored it,
  ignore again the repairs you mean to.

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3, and the test bench
  ran on 2026.12.1.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the suite runs on VT
  12.0.0, SmartPI 1.0.2 and `vtherm_api` 0.14.1, and the test bench ran on VT 12.0.0 with SmartPI
  1.0.2.
- The VTherm Dashboard, where you use it: 0.3.0 or later, before 1.0; checked with 0.3.1.

### Added

- **"Heat hot water now" as a request.** A press — the **Hot water** tile, the new button **Heat
  hot water now** or the action — turns on the binary sensor **Hot water: heat-now request**, and
  your automation heats the water the way your boiler needs. The plugin turns it off once the
  boiler starts heating hot water, or after 5 minutes, and says how it ended; after a restart it
  comes back off. A press is refused, with its reason, where the boiler heats no hot water, a
  request is on, or the boiler already heats hot water. The plugin writes nothing to the boiler for
  it. The tile shows "asked at", "heating hot water since" or "did not start within 5 minutes",
  and says why the setpoint form is missing where it is; the journal notes each request.
- **An event at every end of a hot-water request**, `vtherm_smart_boiler_hot_water_request_ended`,
  once, with how it ended and when it was asked, ended and the heating started. It also comes
  after a crash of Home Assistant during a request, once Home Assistant has started again. An
  automation that puts the setpoint back needs this one trigger. The user guide's example (§13)
  uses it, with Home Assistant's start and a 10-minute safety net, and puts back a fixed normal
  value, so the setpoint cannot creep up.
- **A repair for each room that can never start the boiler alone.** It names a room Versatile
  Thermostat's central boiler never calls for on its own, how long it waited at full demand over
  the last week, VT's thresholds and the room's power. It comes after 3 hours of waiting in a
  week, needs both of VT's thresholds picked, and goes once the room can call, is unticked or
  removed in VT. One repair per room: ignoring one room's does not hide another's, and renaming
  the room keeps it. The plugin changes nothing in VT.
- **The journal says what a settings save changed:** each field, before and after, with its unit,
  also in the diagnostics and the AI assistants' **Journal** tool. The MQTT top topic and node say
  only "changed"; the tool names an entity only where it is exposed to the assistant.
- **A restart of the boiler's interface leaves a trace.** Where you picked a restart indicator,
  the journal notes the restart and how long control took to send its commands again. The breaks
  and the starts by trigger count the stop it made and the start after it as that restart, no
  longer as another cause.
- **A "Settings" tool for AI assistants**, read only: the settings in force with their units,
  defaults and whether they differ, and the values the plugin reads or works out, with where they
  come from.
- **An unmixed floor's highest water is confirmed above 55 °C.** The field says what to enter —
  the floor's limit from its installer or manual —, and a higher value asks once for a
  confirmation that names the risk.

### Changed

- **Repairs that are advice last, and "Ignore" holds.** A repair from an analysis or a check of
  the settings — the rooms that cannot start the boiler alone, short cycles in VT, thermostats VT
  leaves out, the lowest water's suggestion, the boiler at its power limit, the hot-water split,
  flow and return swapped, the outdoor sensor indoors, ESPHome sensors that do not repeat, a
  circuit without rooms, the setup left unfinished and a changed default's review — is no longer
  deleted at a reload, a settings save or a restart. It shows from Home Assistant's start, and
  one you ignored stays ignored. It goes once its cause is gone, once its input is no longer
  picked, or with the integration; a room or thermostat removed or disabled in Home Assistant
  takes its repair with it. Where one repair would name several rooms, thermostats, sensors or
  circuits, each has its own, so ignoring one does not hide another added later. The lowest
  water's suggestion is one repair whose text follows who sets the water, so a hand-back or
  switching control off and on keeps your **Ignore**; while nothing can be judged it stays as it
  is. The boiler at its power limit stays while the flame is unknown and goes once the flame is
  seen off. The repairs about what happens now — a hand-back owed, a blocker, a signal stuck now
  — keep their rules.
- **The settings item "Lowest water and comfort correction" is now "Lowest water temperature".**
  It asks only the lowest water temperature.
- **The boiler diagnosis says which method applies, and over which days.** The starts are weighted
  to a season only where every day of the window kept its hours by outdoor band; otherwise they
  are the plain figures, and the diagnosis says so, with the last 24 h beside them. "Provisional"
  says why; each figure names the days it covers; the header says how many days were read back
  from before monitoring began. The AI assistants' **Burner** tool tells the same.
- **The Burner tab's line says what the tiles and the timeline count:** heating burns for the
  tiles, burns of every kind on the timeline, with those begun before the time shown.
- **The user guide says what a stand-alone gateway keeps after the plugin.** If heating was off
  when the plugin let go — a hand-back, control switched off, the plugin removed —, the gateway
  keeps "heating off" until a "heating on" or its own restart; the next controller sends "heating
  on" first. **Heating on/off the boiler received** shows which.
- **The page is named Smart Boiler, in every language.** Its name in Home Assistant's sidebar,
  its heading, its tab in the VTherm Dashboard and its entry in the dashboard's Configuration are
  **Smart Boiler** whatever the language — before, "Boiler" in English and "Kocioł" in Polish,
  the sidebar's following Home Assistant's language. The settings and the user guide call it the
  Smart Boiler page; the setting is **Smart Boiler page in the sidebar**. The entry's own name,
  and so its entity IDs, stay as they are. Reload the browser page after the update.
- **Heating goes on through VT's activation delay while the boiler already heats.** Before, a
  restart of Home Assistant while the boiler heated gave an extra burner start: VT, starting,
  waits its delay, and the plugin followed VT's "off" meanwhile. The same could happen at the end
  of VT's cycles, as a gap between two calls is never shorter than VT's delay. Now the plugin
  keeps heating until VT turns its helper on — at most VT's delay and 30 seconds. VT's "off" at
  the end of a cycle, then its delay, is held as one, with no break. After a restart, VT's "off"
  once every room has reported again is held 2 minutes too, so a wait VT announces a little later
  is held through as well. The control state shows the
  reason `activation_delay_held`, **Heat call** stays on, and the journal says so. Nothing is held
  against VT's "Stopped", a boiler fault, control switched off, a hand-back or VT's helper
  unknown; where the boiler was not heating, VT's delay works as before, so the valves open first.

### Removed

- **The built-in "heat now"**, which raised the hot-water setpoint through your entity and put it
  back, with its 5 runs a day and 30 minutes between runs, and the field **Your "heat hot water
  now" script or button**. Hot water is never written by the plugin now.
- **The comfort correction** is no longer offered and no longer described: not in the settings,
  on the Smart Boiler page, in the AI assistants' tools, on **Control state**, **Curve water now**
  and **Features**, or in the user guide. It did not meet its aims. Its button, its alarm and its
  repairs no longer come up.

### Fixed

- **The condensing line on the page follows the fuel.** The Overview's return tile and the Burner
  tab used 55 °C for every boiler; LPG's is 51 °C and oil's 47 °C, as the diagnosis already had
  them.
- **The load below the boiler's lowest output read up to about 10 points high.** Readings half a
  degree below the temperature where the house needs less than the boiler's smallest flame were
  counted above it.
- **The typical burn** of an even count of burns is the mean of the two middle ones, as "median"
  says, no longer the lower one.
- **A burn that runs past midnight** counts in the next day's hours by outdoor band for its part
  in it, for days summarised after the update.
- **The user guide's water sensor for SmartPI 1.0, by circuit.** It sent a circuit behind a mixing
  valve without a flow sensor of its own to the boiler's flow, which is warmer than the water
  after the valve: SmartPI would have given those rooms too little. A table now names the sensor
  and the emitter type for each kind of circuit; a mixing valve without its own sensor leaves
  SmartPI's **Hot-water heating** off, unless a sensor is fitted after the valve.

## [0.2.3-beta.6] — 2026-12-08 — beta

The sixth beta: the plugin in the VTherm Dashboard where it is installed; the boiler's data for AI
assistants through Home Assistant's **Assist**, read only; wrong, missing and mixed-up input caught
wherever the plugin takes it; plainer texts from the monitor after the owner's real data; the
plugin beside SmartPI 1.0's new inputs; and tests on the newest Home Assistant, Versatile
Thermostat and SmartPI. Control is still experimental and stays off until an administrator
switches it on in the plugin's settings.

### Upgrading from 0.2.3-beta.5

- **Reload the browser page** after the update; a Boiler page left open says so itself.
- **Where "Control on" is now refused, or control hands the boiler back,** with a reason about a
  hot-water entity, a read-back, or a setpoint entity or heating switch Home Assistant does not
  have, the settings hold one entity in two roles or one that is missing: pick the right one in
  the form the reason names. Control writes nothing to such an entity meanwhile.
- **A repair that names the hot-water signal** means it read "on" for over 2 hours: check the
  entity picked as **Hot water (DHW) active**.
- **With VT 12.0.0** a thermostat already running joins the plugin without a reload of VT.
- **Where the VTherm Dashboard is installed,** the plugin shows in it by itself; nothing to set up.
- **AI assistants:** one that uses Home Assistant's **Assist** can read the boiler's data while one
  of the plugin's entities is exposed to voice assistants; what it reads goes to the AI provider
  you chose. Expose none to keep it from them.
- **"Suggested lowest water temperature"** is now **"Minimum flow temperature for mild
  weather"**; its entity ID stays.

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3, and the test bench
  ran on 2026.11.3 and 2026.12.1.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the suite runs on VT
  12.0.0, SmartPI 1.0.2 and `vtherm_api` 0.14.1, and the test bench ran on VT 10.6.5 with SmartPI
  0.6.7 and on VT 12.0.0 with SmartPI 1.0.2.
- The VTherm Dashboard, where you use it: 0.3.0 or later, before 1.0; checked with 0.3.1.

### Added

- **The boiler's data for AI assistants (MCP).** An AI assistant that uses Home Assistant's
  **Assist** set of tools — Home Assistant's Model Context Protocol server, or a voice assistant
  with a language model — can now ask the plugin about the boiler, through seven tools: the
  boiler's status, the alarms, the journal (24 hours by default, at most 7 days), the burner and
  the diagnosis, the heating curve, the rooms as the boiler sees them, and hot water. They only
  read: none changes the boiler, control, a setting or hot water. They are offered while at least
  one of the plugin's entities is exposed to voice assistants (Settings → Voice assistants →
  Expose); Home Assistant exposes some of its temperature sensors by itself when "Expose new
  entities" is on. The rooms' tool tells only the rooms whose VT thermostat is exposed. What a
  tool answers goes to the AI provider you chose. VT's own assistant does not use them yet.
- **The plugin in the VTherm Dashboard, where it is installed.** VT's own dashboard — since VT 11
  the place where VT is set up — now shows the plugin by itself; nothing to set up. On its
  Overview: first **Boiler: alarms and warnings** — a summary, the alarms above the warnings,
  each with **Why?**, and six check points —, then **Boiler now** — the installation's drawing,
  large enough for its words to read, beside what the boiler does now, its water, outdoors and the rooms calling, and each circuit
  with its rooms — and the last 24 h. A **Boiler** tab holds the Boiler page's views — Overview with its time range, Burner,
  Use, Analyses, Journal, Status and alarms — and the settings. Each VT thermostat gets **This
  room and the boiler**; a room VT's central boiler does not count gets one grey line saying how
  to change that in VT. The widgets are cards like the dashboard's own, as tall as what they hold;
  the tab stands before **VT add-ons** and its pages keep the
  dashboard's margins. The settings, also in the dashboard's Configuration as **Boiler (Smart
  Boiler)**, come in five groups with a search, the advanced ones behind a switch, and one Save
  that goes through the same checks and confirmations as the settings window and reloads the
  plugin. The dashboard is for administrators; its own frame is in English, French or German,
  the plugin's parts follow your language (English or Polish). Without the dashboard nothing
  changes, and how the boiler is controlled does not change.
- **Two sensors that cannot be what they were picked for are named.** A warning names the flow
  and return entities when, while the boiler heated, the return read more than 5 °C above the
  flow for over an hour of burning, with the flow never more than 5 °C above it in between: two
  sensors of a boiler may differ by up to 4 °C, and while it heats its flow is never below its
  return. The first 10 minutes of each burn, and hot water and 2 minutes after it, are not
  judged. Another names the outdoor sensor when, over a day, it stayed nearly all the time within
  3 °C of the rooms' temperature and at or above 15.5 °C, while the house asked for heat at least
  6 hours — or, with a weather entity, while that read more than 6 °C away on average: it is
  likely an indoor sensor. Each goes once its readings show otherwise. Warnings only: control does
  not change.
- **Device files missing:** when the plugin's folder of device files holds none, or fewer than
  come with the plugin — an update stopped halfway, say —, a repair issue names the folder and the
  connections no file there describes. Those connections stay at monitoring only, as before;
  before, nothing said why. A device file that gives the same key twice is now refused too.
- **A quick humidity rise is noted in the long burn's why.** Where VT reads a room's humidity
  from a sensor picked in its thermostat's settings, a room the alarm names whose humidity rose by
  more than 6 points within an hour is noted: cooking, a bath, drying or airing may be at play.
  6 points is twice the accuracy makers give for common room sensors (±3 %). A hint only: the
  judgement does not change.
- **The burner's breaks by cause and outdoor temperature.** Each time the flame went out in the
  last 8 days is classed by what ended the burn: a rest (nothing asked for heat for longer than
  one room-control period), the boiler going out on its own while heat was asked (DESNZ 2023;
  Bennett, Elwell, Oreszczyn 2019), a short gap in the call within one control period (BRE 2017),
  hot water, a restart of Home Assistant, or not known. They are counted in the 5 °C outdoor bands
  the diagnosis already uses, with the hours the flame was on in each, as field studies show them
  (Landry et al. 2016). The band holding the temperature above which the house needs less than
  the boiler's smallest flame is marked (ASHRAE 103's balance point). The diagnosis card on the
  Boiler page shows them as a short table; the diagnostics download holds them too.
- **A sensor "Curve water now".** It shows the water the plugin's curve gives now, at the outdoor
  temperature the curve uses, held between the lowest and the highest water — with control off
  too, so it can go on one chart beside the water the boiler runs on today. Its attributes give
  the curve, its limits, the outdoor temperature used and its source, and the comfort correction
  beside it; the correction, the ramp and a circuit's need are not in the value. While control is
  off, "Drives the boiler" is off: the value is a preview only. "Control flow setpoint" does not
  change: it still shows only what the boiler confirmed. Not with a relay.
- **An annotated device template, for whoever adds a boiler connection.**
  `docs/en/specification/device-template.yaml` (Polish beside it) is a complete device file for a
  made-up gateway, with a note above every field: what it means, its values, whether it is
  required, its default and what the plugin does with it. A test checks it by the plugin's own
  rules and fails when the format gains a field the example does not show.

### Changed

- **VT's activation delay no longer counts as "Gives no heat".** The delay is part of every start,
  like the time a valve head takes to open, which a zone algorithm learns with the rest. Shown as
  missing heat, it could keep SmartPI 1.0 from starting a calibration at night: SmartPI starts no
  calibration pulse at an hour when heat was missing on one of the two days before, and a boiler
  that starts a few times a night with a delay would mark every hour. **Heat call** still names
  the delay; the reason `activation_delay` of **Gives no heat** is gone.
- **The user guide on SmartPI 1.0 (checked in 1.0.2).** It recommends SmartPI's **Hot-water
  heating** with the circuit's flow as its water sensor, so the plugin's moves of the water no
  longer read to SmartPI as changes in the room; says what SmartPI does with **Gives no heat** —
  learning held, the integral held, a calibration put off and kept from hours that missed heat;
  says to remove the SmartPI 0.6.x automation on 1.0, whose pause cancels a calibration there;
  and gives a template sensor of your own for monitoring only, where **Gives no heat** does not
  exist.
- **Times follow your profile's time format.** The Boiler page, its cards and the plugin's parts
  in the VTherm Dashboard write the hours as your Home Assistant profile asks — 12 hours with
  AM/PM ("8:00 PM"), 24 hours ("20:00"), or your language's or your browser's way — as Home
  Assistant's own pages do; before, the language alone decided, and English always read
  "08:00 PM". The hours of every time axis also stay inside their card at any hour.
- **Tested on the newest Versatile Thermostat, 12.0.0.** The plugin's tests now run on the newest
  releases of VT, SmartPI and `vtherm_api`, and move to each new one. On VT 12.0.0 a thermostat
  already running joins the plugin at once, without the reload of VT the plugin used to ask for.
  The plugin still runs with VT 10.6.5 or later.
- **VT's "Stopped" ends heating at once.** Control follows VT's "off" after 2 minutes, to ride
  out the moment VT turns its central boiler off between two rooms' cycles. VT's central mode
  "Stopped" is no such moment: where VT holds every room off by its central mode, heating now
  goes off at once.
- **One time range picker on the Boiler page, the Journal included.** The Journal now has the
  same buttons as the Overview and the Burner tab — the last 24 h by default, today, yesterday,
  7 days, days of your own — with **14 days** besides, as only the journal keeps that much. Its
  range is its own.
- **The Burner tab says what its tiles count.** A line under them: heating burns only, the
  typical and short burns from complete burns only — a burn cut by the start or the end of the
  time shown has no true length —, with the heating starts, the complete heating burns and the
  burns shown. The tiles counting fewer burns than the chart shows is no longer a puzzle.
- **The Boiler page's views are laid out more tightly.** The installation drawing is sized to
  its circuits, not to the window's width; Status and alarms fill their columns without gaps,
  with no table wider than its card; the Overview's tiles fill their row; VT's thresholds line
  up; the settings are framed, their descriptions wrapped whole; an empty Analyses or Use card
  is one short line. A circuit left without a name shows as its number and how it takes its
  water, such as **Circuit 1 · straight from the boiler**, not "Circuit: 1".
- **The installation comes right under the tiles on the Overview.** The order on the Boiler page
  is now: the status, the tiles, the installation, hot water, the heating curve, then the time
  range, the burner's modulation and the chart. The **Boiler: status** card still shows the
  status, the tiles and hot water.
- **The heating curve has a row of its own on the Overview,** under the installation, which now
  takes the whole width. On a wide screen the curve card shows the chart and its figures side by
  side; on a narrow one, one under the other.
- **"Suggested lowest water temperature" is now "Minimum flow temperature for mild weather"**,
  the makers' term. It is the flow temperature below which the radiators cannot take the boiler's
  minimum output, so on mild days the boiler keeps stopping and starting — a value to consider for
  the curve's lowest water temperature, never set by the plugin. Its card on the Boiler page now
  says why it proposes nothing: too few complete heating burns counted, a signal missing, burns
  long enough, or nothing to suggest. An existing sensor keeps its entity ID.

- **The Burner tab over several days shows the burner's tiles for the whole range.** Over 7 days
  or days of your own, the starts per hour, the typical burn, the short burns, the burner hours and
  the condensing share now come for all of the range, above the bars day by day, worked out with the
  monitor's own rules as for one day. Before, only the bars were shown.
- **The journal tells each alarm from start to end.** An alarm's start says what it found, or
  else what the alarm watches; a change of its level or of what it found while it stays on is an
  entry of its own, old and new, not a new start; its end says how long it lasted and why it
  ended — cleared, the plugin stopped, or the settings changed — and what it last found. At the
  plugin's stop each alarm still on ends; after the start, one still on opens again as "still on
  after the restart", counted from when it first came on, and the chart draws it across the
  restart. Each start and stop says why: Home Assistant started or stopping, a reload, a settings
  save, the integration disabled or enabled again, or a new version — "cause not known" where the
  plugin cannot tell. An end whose start the journal does not hold is drawn, not dropped.
  Entries an earlier version kept stay as they were.
- **Two of the settings' errors about circuits say what is true.** The error for two circuits of
  one internal identifier said they had "the same name", but the check never looks at names, and
  only a hand edit of the stored settings can cause it: it now says so, and to remove one of them.
  The error "At least one circuit is needed" is gone: with no circuit stored the plugin uses one
  by itself, so the settings could never show it.

### Fixed

- **The bars of the Boiler page's lanes stay inside their lane.** A burn begun just before the end
  of the time shown was drawn from its start at its least width, 2–3 px past the card, in the
  last 24 h, the Burner tab and the Journal; it is now drawn back from the lane's end, and the
  Journal's bars no longer start before their lane.
- **The Burner tab's lengths and its tiles agree on short burns.** The chart of how long the
  heating burns lasted, and its "short" mark, counted a burn cut by the start or the end of the
  time shown, whose part in it passes for a short burn — "3 short" beside a "Short burns —" tile
  that counts complete burns only. The chart now counts complete burns only too, and says how
  many burns it left out and why: cut by the time shown, or by a gap in the boiler's record, as
  when Home Assistant restarts.
- **The Journal's hours stay inside its lanes.** A label of the time axis whose hour fell near
  either end of the time shown — 18:00 a few minutes after 18:00, say — stuck out past the card.
  Each label now moves inward near the ends, so none leaves the lanes, whatever the hour.
- **The burner's starts by hour no longer show the energy signature's empty text.** Until a
  whole day is over and kept, the Analyses tab says that no day is there yet.
- **A count read once an hour is no longer a signal problem half of every hour.** The boiler's
  failed-ignition and flame-loss counts, which an automation may read hourly, were judged stale
  30 minutes after each read, so two signal problems showed from half past until the next read —
  on the "Signal problems" sensor, the Signals card and the connection line in the settings. A
  signal that is only shown — those two counts and a wired thermostat's room temperature — now
  gets up to 12 hours from its own rhythm, 5 hours for an hourly read. Nothing that controls the
  boiler or raises an alarm reads their age. Every other signal keeps 10 to 30 minutes.
- **The Signals card names the two ignition counts in words.** It showed the raw keys
  `failed_ignitions` and `flame_losses`; it now shows "Unsuccessful burner starts (count)" and
  "Flame signal too low (count)", as the settings name them.
- **The Boiler page's name in the sidebar follows Home Assistant's language at once.** It was
  set only when the plugin started, so after a change of Home Assistant's language (Settings →
  System → General) it kept the old one until a restart. It now changes at once, with no reload.
  It follows Home Assistant's language, not each user's profile: Home Assistant shows the name an
  integration gives its page as it is, the same for everyone. The page itself follows your
  profile's language, as before.
- **"Since the boiler last stopped" counts only a real rest.** A stop was any flame-off of 30
  minutes or more, whatever its cause — a value with no source. Now a stop is the boiler resting:
  the flame off while nothing asks for heat (VT's call off, or the heating setpoint no warmer
  than the rooms' targets) for longer than one room-control period — the longest of VT's longest
  cycle, 10 minutes (one cycle at 6 an hour, BRE 2017) and the boiler's anti-cycling time where
  you give it. A flame-off while heat is still asked for is the boiler cycling, never a stop
  (DESNZ 2023; Bennett, Elwell, Oreszczyn 2019). Where the call is not known, the figure is
  unknown rather than guessed. "Rooms keep calling" and its journal entry follow: a room calling
  6 h without the boiler resting, the run counted from the last rest, and a room whose
  thermometer is quiet — VT's last measurement older than its thermostat's safety delay — named
  with how long.
- **"Mild days" is said only where the last days show it.** The diagnosis judged the load over
  the whole season kept, so a frosty week read as an autumn one, and the mean burn beside it
  covered other days. Now the load reason says it covers the days kept, and the mean burn names
  its own days. A load often below the boiler's smallest flame says "mild days" only where most of
  the last days' breaks were the boiler going out under a call above that temperature, the rooms
  at their setpoint. Otherwise it names what leads: the rooms' control (rests and short gaps in
  the call), the water warmer than the rooms take (the boiler going out under a call below that
  temperature, the rooms at their setpoint), or the water too cold (the boiler going out under a
  call while a room was short: at this water temperature the radiators cannot take the boiler's
  smallest flame — see Minimum flow temperature for mild weather) — or no cause. The diagnosis's
  table of breaks counts the two apart. A boiler too large for mild days is still named by its
  size.

- **One reason per long burn.** As rooms reached their setpoints in turn, the reason of "Long burn
  without warming" switched back and forth within one burn — "water too cool", then "one room
  not warming", and back —, each switch a new journal entry. Now the reason named stays for the
  burn: another takes its place only once it has been found for 30 minutes without a break, and
  the count starts again whenever the first comes back (ASHRAE Guideline 36: a fault must last
  30 minutes before it is reported, against false alarms). When the rule finds nothing, or the
  burn ends, the alarm ends at once: no source gives a delay before an alarm clears.
- **A hand-back still owed goes back through the connection the boiler was taken with.** Where
  the connection, the write path or the devices it writes to changed in the settings after the
  plugin took the boiler — outside the settings form, or from a restored backup — a hand-back
  still owed after a crash, or one not confirmed yet, went out through the new settings. The
  device that held the boiler got nothing, and the boiler could stay held where it was taken.
  Now the hand-back goes to that device, and control waits — **The boiler is first handed back
  through the connection it was taken with** — until the device confirms it, or until you
  confirm in the repair issue that the boiler runs on its own; only then does control take the
  boiler through the new connection. Where the plugin cannot read how it took the boiler, it
  hands back through the settings as they are now, as before, and the repair issue **The boiler
  could not be handed back yet** stays until you confirm.
- **A weather setting that is no entity stops the plugin with its reason.** A weather setting
  edited by hand into a list, a mapping or a number failed the plugin's start with no reason given,
  before it read what the last run left — a hand-back the boiler was still owed went untold. Now
  the plugin stops with **These settings cannot be used (weather)**, as for any other setting it
  cannot read, and the repair issue tells of a hand-back still owed.
- **A Boiler page tab no longer fails to draw on an incomplete answer.** Where the plugin's answer
  lacked a part a tab reads — a page and a plugin of different versions, say — the Burner and
  Analyses tabs could not be drawn, the Journal showed an empty list, and the page or a card could
  fail as a whole. Each now says **the answer is incomplete: the page and the plugin may be of
  different versions; reload the page**.
- **"Control on" switched off during a restart of the plugin is no longer skipped.** Saved in the
  settings while the plugin was starting again — its stored state already read, a slow gateway
  still taking the hand-back owed — the "off" went to the start after it: the plugin came back
  with control on and took the boiler until its next restart, which then started off. The same
  happened to an "off" that waited for a slow write of the plugin's state while a restart began
  and ended. Either way, the run that comes up now starts off, or switches off at once with its
  hand-back.
- **A hot-water entity can no longer be one that control uses, whichever form comes first.** The
  settings refused one of your hot-water entities only when **Hot water** was filled in after
  control. In the other order, the heating setpoint, the heating switch or the external-control
  switch could be hot water's setpoint or its on/off, and control would have written heating
  water into hot water's setpoint, or switched hot water off. **Control device** and **Boiler
  interface** now refuse such a pick with the same message. Options that hold one anyway —
  edited by hand, or saved before — block control with their own reason: "Control on" is
  refused, nothing is written to the hot-water entity, and a running control hands the boiler
  back. A boiler type without hot water keeps hot-water entities saved before hidden and unused:
  nothing is checked against them.
- **A read-back can no longer be an entity with another role in the settings.** The settings
  refused the flow sensor as the setpoint the boiler received, but not a circuit's flow, request
  or need entity, a room's device, the weather, the external-control switch, the restart
  indicator or VT's helper and thresholds. Control then judged its writes by that entity's value:
  after a hand-back, a value far from the plugin's could pass for a hand-back that got through,
  and a close one for a setpoint the boiler took. **Heating** now refuses such a read-back, and
  the circuit's form, **Control device**, **Boiler interface** and **Link with Versatile
  Thermostat** refuse such an entity where it is a read-back already. Options that hold one anyway
  — edited by hand, or saved before — block control with their own reason: "Control on" is
  refused, nothing is written to the boiler, and a running control hands the boiler back. A
  read-back may still be the entity control writes to, which it then shows as unverified.
- **A hot-water signal stuck on no longer blinds control.** "Hot water (DHW) active" on all the
  time — "Hot water enabled" picked for it, or a stuck sensor — read as an endless draw: control
  judged nothing the boiler showed, so another controller was never caught, and the comfort
  correction never moved. Hot water read on for over 2 hours without a break — a full 200-litre
  tank charges in about half an hour — is no longer hot water for control until it reads off, and
  a repair issue names the signal. Where hot water is told from the flame while "Heating active"
  reads off, a burn read so for over 2 hours is no hot water for control either, and a repair
  issue names "Heating active". A real draw under 2 hours is not touched.
- **A room thermometer that has gone quiet is named where it matters.** Versatile Thermostat's
  safety mode catches a quiet thermometer only in a zone that switches its heating on and off and
  wants at least its safety minimum; a thermometer frozen elsewhere went unnoticed. Now a room
  whose last measurement in VT is older than that thermostat's safety delay in VT — your setting,
  60 minutes where none is set — is named in the long burn's **Why**, with how long ago VT
  measured it. No repair issue warns of it: a quiet thermometer matters only where the plugin
  judges its room. The room still counts everywhere: a sensor that sends only changes reads flat
  in a room stuck below its setpoint with its valve fully open, and that room is the one that
  must raise the water.
- **A circuit asking for heat for a day without a break is named.** A circuit's "Circuit asks
  for heat" entity read on for over 24 hours without a break gives a repair issue naming the
  circuit and the entity, until it reads off: an automation may never turn it off. Control does
  not change: the boiler still heats for the circuit.
- **A message from the boiler interface counts only when it holds the value.** On the OTGW
  firmware over MQTT and on EMS-ESP, the plugin hears the device's own MQTT messages and takes them
  as the values' reports. Any message counted before, empty or broken ones too, and on EMS-ESP
  each boiler-data message counted for every value at once. So a value frozen in Home Assistant
  stayed "fresh" while EMS-ESP kept sending, and control never stopped or handed back. Now an
  empty, unreadable or non-JSON message is no report, and on EMS-ESP a message counts for a value
  only when it holds that value's own field — `curflowtemp` for the flow, `burngas` for the
  flame, and so on, listed in its device file. A value whose field stops coming goes stale after
  its limit: control writes nothing more and hands back five minutes later, as for any stale
  value. EMS-ESP's hot-water values and the setpoint it sends have no field, so Home Assistant's
  own reports alone judge them. A device file that listens on a JSON topic must name each
  signal's field, and one that listens on topics of one value names none.
- **Device files that could not be read stay unread until Home Assistant restarts.** When the
  plugin could not read its device files at start-up, every connection stayed at monitoring
  only, with a repair issue. But a form opened later read the files again, and if that worked,
  control could be switched on for an installation whose settings were taken without the files —
  on EMS-ESP, "off" was then the saved value, not the file's 0 °C. Now a failed read holds for
  the whole run: control stays off and the repair issue stays until Home Assistant restarts. A
  failure just after the files are read now leaves the same state, never a half-set one.
- **A device file's route that only monitors is checked like one that controls.** A route that
  writes — through a gateway, a relay or an entity — must use its own way to stop heating and
  hand the boiler back, even when it only monitors, because a hand-back still owed goes out
  through it. A gateway's route with another device's hand-back is now refused, and so is a
  relay's. The device files that come with the plugin all pass.
- **A clock that jumped ahead no longer leaves "heat now" refused, nor false days in the
  diagnosis.** A run stored while Home Assistant's clock was ahead — by a month, say — counted
  until that date came: "heat now" was refused until then. The day summaries kept any number:
  a day dated in the future, one ending before it starts, a negative or endless time or count.
  At start, the plugin now drops a run's start or end more than a day after now, and a stored
  day that cannot be true: dated more than a day ahead, ending before it starts, not about a day
  long (22 to 26 hours, for clock changes), or holding a negative or endless count, time or
  amount. A warning in the log names what was dropped and why; the rest is kept. Up to a day
  ahead is kept, for a clock set back: those runs still count. The hot-water setpoint to put
  back is kept as stored.
- **"nan" saved from the Boiler page is refused by its field.** A slope, shift, ramp or decision
  interval sent as "nan" was refused only by the save's last check, and the page then said the
  settings needed you to finish the save — with nothing there to finish. Now the page says the
  value is outside what the settings accept, as it does for any other value out of bounds.
  Nothing was saved before either.
- **A settings window no longer undoes a change made while it was open.** The window saved the
  copy of the settings it took when it opened. So an entity's new ID the plugin had followed, a
  repair's answer, a save on the Boiler page or another window's save, made meanwhile, was put
  back as it was before — an entity ID that no longer exists, say. Now **Save and
  finish** stops where the stored settings changed since the window opened, says so, and saves
  nothing: open the settings again to make the change. **Control on** unticked in that window
  still switches control off — switching off is never refused — while ticked it switches nothing.
  A save on the Boiler page that meets such a change says so too and saves nothing. With no
  change meanwhile, both save as before.
- **A broken device file no longer costs you your control mode.** While no checked device file
  described your connection, **Control mode** offered only "Monitoring only", with no default.
  Opening the settings then — to switch control off, or to change anything else — meant saving
  "Monitoring only", and it stayed after a plugin update fixed the file, so control did not come
  back as you had it. Now **Control mode** keeps your saved mode as its default, with a note that
  control waits for the device file, and a save keeps it. **Control on** unticked still switches
  control off. Control stays off until the file passes its check again, then comes back as you
  left it. A connection whose file is checked still offers only its own modes, and choosing
  another connection that no checked file describes asks the mode again.
- **Control no longer runs toward a setpoint entity or heating switch Home Assistant does not
  have.** The **Control device** form took an entity ID by its domain alone, so an ID typed in that
  Home Assistant never had was saved. With such an entity, or one removed or disabled later,
  **Control on** was accepted: control showed "heating", turned the heating switch on again and
  again while every setpoint write failed, and the boiler heated on its own setpoint. Now the form
  refuses an ID Home Assistant has neither as an entity nor in its entity registry, for the
  setpoint entity, the heating switch and the external-control switch; one in the registry that
  has not loaded yet is taken. A setpoint entity or heating switch missing from Home Assistant
  blocks control with its own reason: **Control on** is refused at once, and a control that holds
  the boiler stops writing after a minute and hands the boiler back as far as it can. Control
  resumes by itself once the entity is back. While Home Assistant starts, nothing is blocked for
  this.
- **An outdoor sensor that changes with the weather is no longer called stuck.** When the
  boiler's outdoor sensor and the weather entity changed at the same moment and then both held
  for 12 hours, the weather's old value, there for a few milliseconds, counted as a move of the
  weather: the sensor was called stuck, the "outdoor sensor suspect" alarm came on and the curve
  took the weather entity instead. Now a weather value held under a minute right where the sensor
  changed is left out. A real move of the weather, 3 °C or more while the sensor holds one value
  for 12 hours, still finds a stuck sensor.

## [0.2.3-beta.5] — 2026-12-06 — beta

The fifth beta: what differs between boiler connections now lives in one device file per device —
the setup forms, the safety settings, what control writes and what it reads all come from it, the
code's safety rules refusing any file that breaks them —; time ranges on the Boiler page (the last
24 h, today, yesterday, 7 days, days of your own); the Boiler page in the sidebar a setting; and the
page's and the guide's fixes after the owner's look at beta.4. Control is still experimental and
stays off until an administrator switches it on in the plugin's settings.

### Upgrading from 0.2.3-beta.4

- **Reload the browser page** after the update; a Boiler page left open now says so itself.
- **The Boiler page in the sidebar** is a setting now (**General**, **Boiler page in the
  sidebar**), not a switch on the plugin's device: your choice is kept, and the switch goes.
- **"The boiler's Wi-Fi module or the maker's integration"** is merged into **Another writable
  entity**: a setup that chose it keeps working as it was; reopened, the settings show the merged
  choice.
- **A write type your device fixes now wins** over one saved before. An ESPHome setup saved with
  the hand-back by timeout is now blocked with its reason: ESPHome holds its value, so pick the
  hand-back by value or by switch.
- **A repair "device file failed its check"** means a plugin file is broken: that connection
  monitors only and hands the boiler back until an update brings a good file.

### Requirements

- Home Assistant 2026.10.4 or later; the suite ran on 2026.10.4 and 2026.11.3.
- Versatile Thermostat 10.6.5 or later, with `vtherm_api` 0.9.0 or later; the early warnings ran
  the whole suite with the newest Versatile Thermostat and SmartPI releases and `vtherm_api`
  0.14.1 on 2026-12-05.

### Added

- **A Boiler page left open over an update says to reload:** once Home Assistant is back, the
  page reads its data again and, where the plugin now serves a newer page, shows **Smart Boiler
  has been updated: this page is still the old version.** with **Reload**. Before, an old page
  stayed as it was — its curve card and its schematic from the version before.
- **Device files:** what differs between boiler connections is described in one YAML file per
  device, in `device_templates/` — seven files for the eight connections, the OpenTherm Gateway's
  two routes in one. The plugin reads and checks them at start. A file that fails its check raises
  a repair issue that names it. The cards in the connections document are now these files.
- **What to know about your device, on the Heating screen:** under the hint, a short list gives
  the known limits its device file names — on the OpenTherm Gateway, the setpoint it reports is
  the one it sends, not proof the boiler accepted it; on ESPHome OpenTherm, a low setpoint leaves
  heating enabled and its heating switch turns heating off; on EMS-ESP, the boiler takes a
  setpoint only below its own panel setting. Before, the files named these limits and nothing
  showed them. A device file that names a limit with no text is refused.
- **Time ranges on the Boiler page:** on the Overview under the installation and the heating curve,
  just above the **Burner modulation** card and the chart, and at the top of the Burner tab,
  buttons pick the time shown — **Last 24 h** (the default, as before), **Today**, **Yesterday**,
  **7 days**, or **Choose days**, from–to within the last 8 days, the days the plugin keeps its
  history for. Both tabs show the same range. On the Overview, the chart and the **Burner
  modulation** card follow it, and their titles say it; for a range in the past, the modulation
  card's big number is the range's mean while burning, not the value now. On the Burner tab, for a
  day or less, the tiles and the burns are those of that time, worked out by the plugin with the
  monitor's own rules; over several days, bars day by day show the heating starts, the short burns
  and the mean burn, and a day picked shows its burns. Cards on a dashboard keep the last 24 h.

### Changed

- **The Boiler page in the sidebar is a setting now, not a switch:** **Boiler page in the
  sidebar**, in the plugin's settings under **General** (Settings → Devices & services → **Smart
  Boiler for Versatile Thermostat** → **Configure** → **General**), on by default; the setup asks
  it beside the level of detail. Saved alone, it shows or hides the page at once and reloads
  nothing: control keeps the boiler. The cards stay either way. The switch **Page in the sidebar**
  on the plugin's device is gone. **Upgrading:** your choice is kept — a switch left off, or
  disabled, keeps the page hidden; otherwise the page stays in the sidebar. An automation that
  turned the switch has nothing to turn now: the page is changed in the settings only.
- **What a boiler connection can do now comes from its device file:** its control modes, its
  boiler class, its topologies and its write path. With the files that come with the plugin
  nothing changes. Where no checked file describes your connection — its file failed its check
  or is missing, or the files could not be read — that connection stays at monitoring only until
  a plugin update fixes the file: control is not offered, switching it on is refused with the
  reason, and a control that held the boiler hands it back. The repair issue for a broken file now
  says so. An installation set up before the connection question works as before.
- **What the setup forms ask and suggest for a connection now comes from its device file too:**
  the interface's fields, the writable entity's write types and hand-back, ESPHome's safe-start
  tick, the signals step's hint, and the entities the signals' panels suggest — the OpenTherm
  Gateway's own, and the OTGW firmware's by the MQTT topics the plugin listens to. With the files
  that come with the plugin nothing changes; where no checked file describes the connection,
  nothing is suggested.
- **Control takes its safety settings from the device file too:** how heating stops ("off" as
  the device's own low setpoint, as EMS-ESP's 0, only where the file says the device falls back by
  itself), the lowest override a gateway takes as one that lapses, how the boiler is handed back
  and what confirms it. The rules that keep these safe stay in the plugin and refuse a file that
  breaks them: each way of stopping heating and handing back works only with the connection that
  has it; the gateway's release always sends heating on before it lets go; only a read-back
  confirms a hand-back; a gateway never gets an override below 8 °C that would never lapse; a
  device's own "off" setpoint is below 10 °C, and the device leaves it by itself no later than
  its setpoint lapses. With
  the files that come with the plugin nothing changes. Where no checked file describes the
  connection, a hand-back still owed goes out, and is judged, the way the boiler was taken.
- **Control writes as the device file says too:** the OpenTherm Gateway's service and commands,
  the OTGW firmware's command topic and how its messages are written, whether a write to the
  gateway counts only while its read-back is there, and how often each value is sent again. The
  rules that keep this safe stay in the plugin and refuse a file that breaks them: a value that
  lapses is sent again at least every half of its lapse, a held one at least every 5 minutes; a
  gateway's heating command goes out at least as often as its setpoint; a gateway's writes count
  only while its read-back is there; a gateway route asks the gateway's ID, or the MQTT topics its
  commands go to; a setpoint is written to a tenth of a degree, and "on" and "off" differ. With
  the files that come with the plugin nothing changes. Where no checked file describes the
  connection, a hand-back still owed goes out through the commands the boiler was taken with.
- **The readings follow the device file too:** the MQTT topics the plugin listens to, to know when
  the OTGW firmware or EMS-ESP last reported; how the gateway's own entities are told apart; their
  0 read as "not known yet" and the outdoor 0 rule; their fault flags counting only with the fault
  indication on; and the warning about ESPHome sensors that never repeat a value. An entity of the
  OpenTherm Gateway integration still counts as the gateway's on every connection. The rules that
  keep this safe stay in the plugin and refuse a file that would hide a reading: the gateway's
  entities are told apart only on a gateway's route, the way its commands go, and only theirs
  wait for these rules; the plugin listens only through MQTT, to one topic per signal, never a
  wildcard, and to every signal the route suggests; a report rhythm is at most 15 minutes, which
  the freshness check can judge; the ESPHome warning comes no sooner than its six hours. With the
  files that come with the plugin nothing changes. Where no checked file describes the
  connection, the readings stay as before the files, so the freshness check and the alarms keep
  working.
- **The connections themselves come from the device files:** the setup's first panel offers every
  connection a checked file describes, so a new device is a file and its translated name, with
  no change to the plugin's code. With the files that come with the plugin the panel is as
  before. An installation whose stored connection no checked file describes — its file failed its
  check, or a later version's connection — still starts: it stays at monitoring only, with the
  reason, and a hand-back still owed goes out the way the boiler was taken. Before, such a
  connection could not be read and control was left out. A DIYLess with ESPHome is the ESPHome
  OpenTherm connection.
- **One choice for an entity you pick:** the setup's first panel no longer offers **The boiler's
  Wi-Fi module or the manufacturer's integration**. Pick **Another writable entity**, whose name
  now mentions the module and the manufacturer's integration. The two differed only in the
  boiler class saved with monitoring only, which nothing acts on. An installation that chose the
  module before works as before, with nothing to do: it keeps its choice and its class. Its first
  panel shows **Another writable entity**; saved with that, it keeps its earlier choice.
- **The rooms' wait for the boiler** leaves out VT's activation delay at the start of each wait:
  VT always waits that long before it starts the boiler, so that much is VT's, not the room's. The
  VT thresholds tile names the delay when it is above 0; the diagnostics show it.
- **The VT thresholds tile:** of the rooms that cannot start the boiler alone, only those that
  waited at full heating in the last 7 days are listed, the longest wait first; the others are
  folded under **Show all**. A threshold of 0 shows as **off (0)**, as VT reads it, and the note
  on a device threshold of 1 appears only when it is 1.
- **The user guide on the Boiler page and the cards:** the section opens with the two ways to see
  the plugin's data — the ready page in the sidebar or the cards on a dashboard of your own — and
  a table of what is where and what it is called, the setting **Boiler page in the sidebar** with
  its full path among them. The note on updating from 0.2.3-beta.3 says that the page stays in the
  sidebar and how to hide it.
- **The Use tab:** the degree-days tile says what degree-days are and names the heating threshold
  they count from; the cause "Settings" of the change against yesterday is now **Room targets**:
  it is the rooms' mean target temperature, set in VT, not the plugin's settings.
- The card **Boiler: status** in the card picker says "whether control is on", not "the Control
  switch": control is switched in the plugin's settings.

### Fixed

- **A write type the connection fixes now wins over one saved before.** Switched from "another
  entity" to EMS-ESP, an installation kept the setpoint's write type saved earlier — for example
  "held" — although EMS-ESP's setpoint lapses and the form no longer asks it. Control then sent
  the setpoint only every 5 minutes while EMS-ESP drops it after about one, so the boiler went
  back to its own setpoint in between, and the hand-back by timeout was refused. Control now uses
  the type the device fixes (EMS-ESP's setpoint, ESPHome's setpoint and heating switch) at once,
  without a save, and the next save stores it. A type the device does not fix stays as saved.
  Where a saved choice no longer fits the device's type — a hand-back by timeout on ESPHome,
  whose values are held — control is blocked and says why, as when the choice is made.

## [0.2.3-beta.4] — 2026-12-04 — beta

The fourth beta: the settings and the Boiler page after the owner's look at the beta — plainer
and shorter, the state shown first —, a boiler diagnosis instead of the control verdict, why the
boiler did it (the long burn put right after a check of real runs, its evidence in the journal,
frequent starts traced to their cause, the rooms that cannot start the boiler by themselves), and
the fixes after a full run of the test pack, VT's "off" followed after 2 minutes among them.
Control is still experimental and stays off until an administrator switches it on in the plugin's
settings.

### Upgrading from 0.2.3-beta.3

- **The settings are regrouped.** The boiler's signals are in panels by what they serve
  (Heating, Hot water, Faults and safety, Gas and power, the wired thermostat), the level of
  detail first, the Boiler section's fields in the panels they belong to. Nothing you stored
  moves.
- **Two settings are gone:** the freshness limits (the plugin's own now; a limit you entered is
  dropped) and the Boiler page's sidebar settings (the page keeps its default name and icon; the
  switch "Page in the sidebar" still shows or hides it; build a dashboard from the cards for your
  own name and icon).
- **The control verdict is now the boiler diagnosis.** The sensor keeps its entity ID and
  history, named "Diagnosis", with the states fine, worth a look and not enough data; an
  automation that read "worth enabling" or "not worth enabling" needs the new states. The control
  switch's "verdict" attribute is gone.
- **The long burn** has a new reason, "this room does not warm" (`room_not_warming`), for one
  short room; an automation on its reasons may want it.
- **VT's "off" is followed after 2 minutes**, not 30 s; "on" at once as before.
- **VT's two thresholds**, where picked in "Link with Versatile Thermostat", are now read for the
  advice on rooms that cannot start the boiler alone and on frequent starts.

### Changed

- **VT's "off" is followed after 2 minutes, not 30 s.** On the test bench most burner stops under
  control came from VT's short pauses of 30 s to 2 min at the end of the rooms' cycles; 2 minutes
  bridges most of them, so the boiler starts far less often. "On" still applies at once; a boiler
  fault, a lost link, control switched off and an unknown VT decision are never held. The starts'
  analysis no longer counts a pause control bridged as a new call.
- **The settings, regrouped.** The level of detail comes first. The boiler's signals are split
  into panels by what they serve: Heating, Hot water, Faults and safety, Gas and power, and the
  wired thermostat. Each panel shows only where it can work. The Boiler section is gone: each of
  its fields moved to the panel it belongs to. "Boiler technology" moved to the connection, beside
  the boiler type; "Hot water has priority" to Hot water. The flue-gas limits and each circuit's
  "too hot" alarm moved to Faults and safety. "Control behaviour" is now "Link with Versatile
  Thermostat"; the "off" setpoint moved to the control mode. Every screen opens with one line of
  what the plugin sees now. Nothing you stored changes, except what is removed below.
- **The control verdict is now the boiler diagnosis.** It no longer says whether control is worth
  enabling. It says how the boiler itself is doing: fine, worth a look, or not enough data yet.
  It counts every day, with or without control, and says how many were under control. Each figure
  comes with a plain sentence of what it means, with your numbers. The sensor keeps its entity ID
  and history; the control switch's "verdict" attribute is gone.
- **The Boiler page's schematic:** the boiler's pump sits between the boiler and the hot-water
  valve. With one circuit that is the only pump; with more, a circuit gets its own pump only
  behind a mixer, or as a separate underfloor circuit.
- **The curve card with control off** shows where the curve is now and the water the boiler sets
  itself, and the last 7 days of the boiler's own water against the outdoor temperature.
- **Shorter, plainer texts.** Every setting says in one sentence what it does and in one what a
  wrong value risks; every repair issue what happened, what it means for the heating and what to
  do; refusals, entity names and the page's hints likewise. The detail moved to the user guide,
  whose "Options and risks" now goes screen by screen; the settings' menus link to it. Two alarms
  have new names, "Control: the boiler ignores a command" and "Low flow: valves closed, pump
  running"; their entity IDs stay.

- **The long burn judged more carefully,** after a check of real runs that were all false
  alarms. A rise of 0.2 °C read in 0.1 °C steps now counts as 0.2. A room whose target was just
  raised waits until it reaches it. A run ends when nothing asks for heat. Underfloor rooms are
  judged over 6 h instead of 3 h. A tank charge no longer counts as "the water reached its
  setpoint". One burning run counts once. "Water too cool" now needs more than one room short, or
  more than half of them; a single room gets its own finding, "this room does not warm: check its
  radiator or floor, its valve and its window", never "raise the curve".
- **Windows.** A room with its window open is left out until it is back to its temperature. A
  window open longer than 10 minutes (longer than the usual winter airing) pauses the "water too
  cool" judgement, and for up to 1 h after it closes (6 h for an underfloor room). A room that
  falls short meanwhile is marked "perhaps a neighbour's window". Heating and control never wait
  on it.
- **Why it happened, in the journal.** The long burn, "rooms keep calling" (now in the journal)
  and frequent starts keep their evidence at the moment they come on: the rule, the water, the
  outdoor, each room with its shortfall, demand and rise, the rooms left out and why. An entry
  unfolds on the Boiler page; "Show on the chart" moves the last 24 h to that moment.
- **Frequent starts by their cause.** Each start is put down to VT calling the boiler, the burner
  restarting while VT keeps calling, or hot water. Where short calls from one or two rooms
  dominate, the warning, the diagnosis and the journal point to VT's settings — its thresholds,
  its activation delay, the rooms' cycle; where the burner's own restarts dominate, to the
  boiler's lowest output or the water.

### Added

- The diagnostics show when control last used its one daily rewrite against another controller,
  and from when the next is allowed, for the setpoint, the heating switch and the relay.
- **Rooms that cannot start the boiler by themselves**, beside the VT thresholds tile: each room
  whose heating power never reaches VT's power threshold on its own (or only from a high demand),
  with how long it waited at full demand while the boiler was not called, over the day and the
  week. The plugin reads VT's two thresholds from the entities picked in "Link with Versatile
  Thermostat", for this advice only.

### Removed

- **The freshness limits' settings.** The plugin sets them itself, as it did by default. A limit
  you entered is dropped at the update.
- **The Boiler page's sidebar settings** (title, icon, administrators only). The page has a fixed
  name and icon; the switch "Page in the sidebar" on the plugin's device still shows or hides it.
  The order and hiding in the sidebar are Home Assistant's own. For your own name or icon, build a
  dashboard from the plugin's cards.

### Fixed

- After Home Assistant's units were switched (°C to °F) and back, a later full read of the history
  took the recorded readings in the new unit: the outdoor sensor looked wrong for about half an
  hour and control used the weather instead (pressure could be misread too). The plugin now
  remembers each signal's unit over time and converts every reading as it was recorded.
- "Control on" could be saved while the same save brought a blocker (for example, removing the
  heating switch), and control then took the boiler later without being switched on again; and
  a switch made while a save was still settling was judged against the old settings. "On" is now
  judged against the settings being stored, including what Home Assistant and VT say about them,
  and control writes nothing until its new settings' blockers are judged. "Off" is never lost,
  even during a restart. A switch while the plugin restarts says to try again in a minute.
- The curve card's dots of the last 7 days under control, and the 24 h chart's "requested water"
  line, now come from what Home Assistant records: before, they showed only while the page was
  open.

### Requirements

- Home Assistant 2026.10.4 or later, tested on 2026.10.4 and 2026.11.3; the whole suite also ran
  on 2026.12.0b7 before this release.
- Versatile Thermostat 10.6.5 or later (it shows itself as 10.6.4 in Home Assistant);
  `vtherm_api` 0.9.0 or later. The whole suite also ran with the newest, Versatile Thermostat
  11.0.1, SmartPI 1.0.0 and `vtherm_api` 0.14.1.
- Translations: English and Polish.

## [0.2.3-beta.3] — 2026-11-30 — beta

The third beta: the rest of the corrections after the owner's first configuration — the heating
curve set as boiler makers set it, its numbers on the Boiler page, hot water as the boiler does it
with a built-in "heat now", Home Assistant's own units, a much lighter start, and the plugin's
values, alarms and verdict resting on published evidence, each source named in the documentation.
Control is still experimental and stays off until an administrator switches it on in the plugin's
settings.

### Upgrading from 0.2.3-beta.2

- **Look at the curve on the Boiler page.** The old curve is converted to a slope and a shift at
  the update: on the coldest days, from its design point down to −25 °C, the water is never colder
  than before; from the design point up to +15 °C it stays within about 0.7 °C of what it was
  (1.6 °C for a straight curve); above +15 °C the difference can be larger, under the lowest
  water's floor. The curve's numbers, the ramp and the decision interval are now changed on the
  page, not in the settings; the Building section and the fallback setpoint field are gone.
- **Hot water:** where the plugin's own hot-water setpoint was switched on, its number entity is
  left behind and can be deleted in Settings → Entities. Pick the boiler's own hot-water entities
  in **Boiler signals** instead; the plugin writes nothing for hot water but a "heat now" run.
- **Statistics:** the degree-days, the loss coefficient and the gas per degree-day change their
  units (from K·d and kW/K to °C·d and kW/°C, or °F); Home Assistant may ask to fix their long-term
  statistics in Developer tools → Statistics.
- **The first start after the update reads the history in full once**, gently, after Home
  Assistant has started; later starts read only what is missing.
- **A boiler stored as "not condensing"** is asked its type — low-temperature or standard — and,
  for a standard one, the lowest water from its manual, in a repair; water-temperature control
  waits for the answer.
- **A flue-gas warning you set yourself** is asked once, in a repair, to be checked against the
  boiler's datasheet (keep it, or use the new default of 90 °C); one still at the old default,
  85 °C, moves to 90 °C by itself.
- **The wall thermostat's warning** now comes below 18 °C, not 15 °C: a lower night setting on the
  wall thermostat now raises it.

### Changed

- The heating curve is set as boiler makers set it: a **slope** (0.2–4.0) and a **shift** (−15 to
  +15 K) from a fixed room reference of 20 °C, with a fixed mild bend built in — the emitters no
  longer decide its shape. The curve's room temperature (Auto or Manual, the rooms Auto left out),
  its exponent and offset, and the fallback setpoint field are gone, and so is the **Building**
  section (the design load, the design outdoor temperature, the heating threshold entered): the
  degree-days use the measured heating threshold or the default, and the verdict of the boiler
  against the house waits for the house's measured values. Settings from before are converted at
  the update: the slope and shift are fitted to the old curve, never colder than it on the coldest
  days, from its design point down to −25 °C, and as close to it as they can be from there up to
  +15 °C.
- Without an outdoor temperature — neither the sensor nor the weather entity's — the last reading
  holds for 1 hour (makers switch to a stand-in at once; bus devices declare a value lost after
  5–60 minutes), then the mean of the last day's recorded readings stands in, held until a
  reading returns; with under 6 hours recorded, the curve's value at −15 °C (many makers assume
  0 °C, which leaves rooms cold on a frosty day). Never above the circuit's maximum. After 15
  minutes a repair issue says which one the water follows, and goes
  once a reading returns; the control state names it (`outdoor_source`).
- The Boiler page's tank: its coil runs red where the boiler's water enters, through purple, to
  blue where it leaves, as the underfloor loop is drawn; the tank's own hot and cold water are
  thinner pipes joined to its wall, labelled, and kept clear of the heating pipes.
- The Boiler page's last 24 h stay current from the states the browser already receives: the
  recorder is read once, when the page or a card opens, not again while it stays open.

- **A lighter start.** The plugin keeps its own copy of the last 8 days' history (about 1 MB,
  written every hour and at a stop), so a start or a settings save reads only the gap from the
  recorder, not 8 days of every signal from a database that can be gigabytes; a copy in any doubt
  is dropped and the recorder read as before, gently — after Home Assistant has started, the newest
  day first, in small pieces, control never waiting. The week where the recorder's data ends is not
  read again at every start, and the circuits' entities are no longer read from it. One log line
  per start, and the diagnostics, say what was read and how long it took.

- **Home Assistant's unit everywhere**, °C or °F: the forms, their bounds and steps, the Boiler
  page, the attributes and the messages show temperatures and temperature differences in it, and
  no "K" is shown beside °C any more (inside, the plugin still works in °C; nothing stored
  changes). The degree-days, the loss coefficient and the gas per degree-day change their units
  from K·d and kW/K to °C·d and kW/°C (or °F): Home Assistant may then say their long-term
  statistics' units changed — fixed in Developer tools → Statistics.

- The Boiler page's schematic: a circuit that feeds both radiators and underfloor rooms splits at a
  tee into two branches, a radiator and a floor loop apart from each other, each named under it
  ("radiators", "underfloor") — before, the two touched and read as one; the pump and the tee sit
  higher, leaving more room above the two (the owner's variant B). Circuits with one kind of
  emitter are drawn as before.
- The Boiler page's schematic with 4–5 circuits: a mixer's bypass stays inside its own circuit's
  share instead of merging with its neighbour's return, and each circuit's name and how it is fed
  wrap to its share (smaller at 4–5 circuits, shortened only as a last resort, the full text as a
  tooltip) instead of running into the next circuit's.

- **Control's defaults and advice rest on published evidence**, each source named in the
  documentation:
  - the lowest water by the boiler's type (EU Directive 92/42): condensing 20 °C, low-temperature
    40 °C, a standard boiler the value from its manual, with no default. An entry stored as "not
    condensing" is asked its type and that value in a repair, and water-temperature control waits
    for the answer (a standard boiler run too cold condenses and corrodes); the Boiler page shows
    "—" until it is given;
  - the zone short-cycle warning by fuel: under 10 minutes for gas, 20 for oil (Honeywell, BRE, the
    boilers' own restart locks); the user guide suggests VT's minimal activation of 60 or 240 s;
  - underfloor heating without a mixer: the texts name EN 1264's floor-surface limits (29 °C, 33 °C
    in bathrooms, 35 °C at the edges — about 54 °C supply for a typical floor), say the plugin's limit
    only hands the boiler back, and advise a separate temperature limiter;
  - the ramp: its help names what makers give it for (fewer noises in the pipes, no load peaks);
    makers limit only the rise, the plugin limits the fall too — its own choice, since the simulator
    counts fewer starts that way;
  - "short burns waste gas, and many starts may wear the burner's parts" — no study measures wear
    per start.
- **The control verdict rests on published evidence**, each source named in the documentation:
  - the building's load below the boiler's lowest output is information, shown with the ratio of
    that output to the house's design load; it is a problem only where the ratio is 0.5 or more
    (Bennett & Elwell 2020) or the boiler cycles fast;
  - what control changes: "mainly condensing; it can also add starts where the house needs less
    than the boiler's lowest output" — no longer "only condensing";
  - condensing judged by fuel: 55 °C for natural gas, 51 °C for LPG (now its own heat source),
    47 °C for oil; good from 90, 85 and 75 % of heating burn time; the mean return during heating
    burns shown beside it;
  - the fuel lost to starts (about 3.2 s of full input per start, from the Energy Saving Trust's
    field trial) replaces the share of burns under 10 minutes; a problem from 1 %;
  - a verdict on fewer than 21 days with heating is shown as provisional;
  - each criterion that depends on the weather is weighed by 5 K outdoor bands to a reference
    season — the European average heating season (Regulation 811/2013, Annex VII, Table 12) until
    a year of days is kept, then the house's own year; bands with no heating are left out, and the
    verdict stays provisional until 60 % of the season's weight has been seen (the plugin's
    choice), saying how much is not seen yet;
  - few starts up to 1.5 an hour, frequent above 3, the 10-minute short burn and "not worth
    enabling" for a boiler that already condenses well now cite their sources; the 28-day window
    and the 3-of-4 rule are marked as the plugin's own choice.
- **The monitor's alarms rest on published evidence**, each source named in the documentation:
  - frequent starts follow the boiler's own anti-cycling time where it is given (a new optional
    field): 60 ÷ (that time + 2 min), at most 12 an hour as before;
  - the boiler's ignition counters: 3 or more rises a day is an alarm (boilers lock out after 3–5
    tries; the boiler's own number of tries where it is given, a new optional field), and a rise on
    2 or more days of the last 7 is a warning;
  - burns under a minute: 3 or more in one call for heat, hot water left out, instead of more than
    10 a day (the evidence is weak, and the documentation says so);
  - "the boiler never stops while rooms keep calling": a room counts from 0.5 K below its setpoint
    (thermostat dead bands, EN 215, EN 15316-2) or at VT's full demand, instead of 0.2 K;
  - the flue-gas warning defaults to 90 °C (a healthy boiler reaches 77–86 °C at full power), or the
    boiler's datasheet value + 5 K; the 100 °C alarm stays. At the update a stored 85 °C, the old
    default, moves to the new one; a value the user chose stays, and a repair asks once to check
    it against the boiler's datasheet — keep it, or use the new default;
  - a fouled heat exchanger is judged within one band of the burner's modulation (5 K), or with a
    10 K step where the modulation is not known;
  - the wall thermostat's low-setting warning comes below 18 °C (WHO 2018), not 15 °C.

### Added

- **"Heat now" for a hot-water tank**, built in: where the user picked an entity that changes the
  hot-water setpoint, the Hot water tile's button (administrators only) raises the setpoint by the
  boiler's switch-on difference and 1 K — from the entity's own value where it and the boiler's
  confirmed setpoint agree within 0.5 K, otherwise from the confirmed one —, waits for the charge
  to start — at most 3 minutes —, then puts the setpoint back; the boiler charges on to it. The value put back is kept through a
  restart, a crash or a stop, and goes back at the next start where nobody has changed it since; a
  return is tried at most 3 times, 3 minutes apart, then a repair issue names the value to set by
  hand. At most 5 runs a day, and 30 minutes between runs (a gateway stores the setpoint at each
  write). Refused, with the reason, while
  hot water is off, a charge runs, the tank is warm or the data is not fresh. Also as an action for
  automations, `vtherm_smart_boiler.heat_hot_water_now`. A "heat now" script of the user's still
  takes the button's place where it is picked.
- **The Boiler page's sidebar settings**, a new item in the plugin's settings: show it in the
  sidebar (the same as the device's switch), its title, its icon, and administrators only. Applied
  at once, without a reload, so control is not handed back. Home Assistant's Dashboards page lists
  only Home Assistant's own panels and the dashboards users made, so the page cannot appear there;
  these settings take its place.
- **Hot water as the boiler does it.** Where the boiler heats hot water, optional signals picked
  like its others and suggested where they are recognised: the hot-water temperature, the setpoint
  the boiler confirmed, hot water enabled (the master's bit), the boiler's switch-on difference;
  and the user's own controls — the entity that changes the setpoint (a number, an input number, a
  water heater or a climate, never one of VT's), hot water's on/off, and a "heat now" script or
  button. The Boiler page's **Hot water** tile shows the temperature, the confirmed setpoint and
  the boiler's band, whether it charges now, the last charge and today's — for a tank with
  priority, the time the rooms stood still —, and without the switch-on difference the one the
  last charges show, as approximate. An administrator changes the setpoint, switches hot water and
  runs "heat now" through those entities, with Home Assistant's own actions; the tile says when the
  boiler has not confirmed a new setpoint, and when hot water is off. The last 24 h card shows the
  hot-water temperature and its setpoint.
- **The curve and control's pace on the Boiler page.** The curve's slope and shift, and at the
  advanced level the ramp and the decision interval, leave the settings and are changed on the
  page — each with a short text on what it does and what it risks, and the curve drawn before and
  after the change. An administrator saves them through the settings' own checks. The curve has a
  default, stored once when the settings are first saved (or at the update, where no curve was
  entered): a slope of 1.2, or 0.5 where every room the curve serves is underfloor heating, and a
  shift of 0 — the boiler makers' usual starting values; control no longer waits for the curve to
  be entered. The settings' item that held the curve now holds the lowest water and the comfort
  correction.
- **VT's thresholds on the Boiler page:** two optional fields in "Control behaviour" — VT's device
  threshold and power threshold, suggested from Versatile Thermostat's own entities — and a tile
  that shows both and lets an administrator change them through Home Assistant's own
  `number.set_value`, as a dashboard card would. The plugin never reads them for its own logic.
- **Burner modulation**, a card on the Boiler page and in the dashboard's card picker: the
  modulation now — **Burner off** while the flame signal says so, not 0 % —, the day's highest and
  the mean while burning, and the last 24 h on a 0–100 % chart, its highest point marked and the
  line broken while the burner is off. It follows the 24 h card's moment. No limit line: the
  modulation cap is gone.

### Removed

- The plugin's own hot-water setpoint (0.2.3-beta.2, off by default): the plugin writes nothing
  for hot water any more. Where it was switched on, its number entity is left in Home Assistant's
  entity registry and can be deleted there; the user's own setpoint entity takes its place.

### Fixed

- The Boiler page no longer shows "could not read Smart Boiler's data: [object Object]" when the
  phone's connection to Home Assistant drops (the app in the background, a switch between Wi-Fi
  and mobile data): the page keeps what it shows, says it is reconnecting and reads again once the
  connection is back; an action that fails on a drop says so in plain words.
- The boiler's ignition counters (failed burner starts, flame losses) at a true 0 read as a 0
  again, from an OpenTherm Gateway too: they were read as unknown, which left the signal
  unavailable and one "signal problem" for good (0.2.3-beta.2). A gateway's 0 after its own reset,
  then the count again, still counts no rise.
- Handing the boiler back where its own control resumes (an entity whose hand-back value lets the
  device take over): the device's own value is now the expected result — no more error, resends
  and "another controller holds the boiler" repair; a device still at the plugin's value is sent
  the hand-back again, as before.
- The OTGW firmware over MQTT: its value topics are one table, so the signals form suggests the
  flue-gas sensor too, and the hot-water temperature, setpoint and enable and the two ignition
  counters are heard on their topics like the other signals — a value the firmware stops sending
  now goes stale instead of looking current.

### Requirements

- Home Assistant 2026.10.4 or later, tested on 2026.10.4 and 2026.11.3; Versatile Thermostat
  10.6.5 or later (it shows itself as 10.6.4 in Home Assistant); `vtherm_api` 0.9.0 or later.
- Translations: English and Polish.

## [0.2.3-beta.2] — 2026-11-30 — beta

The second beta: the corrections after the owner's first configuration of 0.2.3-beta.1 — safety,
the setup, the plugin's memory, the monitor and the Boiler page. Control is still experimental: it
has run only against a simulated boiler on test Home Assistant instances, and it stays off until
an administrator switches it on in the plugin's settings.

### Upgrading from 0.2.3-beta.1

- **Answer the underfloor question.** Each circuit fed straight from the boiler is now asked
  whether it feeds underfloor loops without their own mixer. Until it is answered, control stays
  off and a repair names the circuit. A circuit with a room already marked as underfloor counts as
  "Yes"; a circuit with its own mixing valve is not asked.
- **The modulation cap is gone.** Where it was on, the plugin releases it once at its first start.
- **Leave "Hot water" off** where an automation of your own sets the boiler's hot-water setpoint:
  with it on, the plugin would write the same setpoint. The next beta replaces it with the
  boiler's own hot-water entities, picked like its other signals; the plugin will then write
  nothing for hot water.
- Nothing else needs doing: the settings are carried over.

### Changed

- The plugin uses far less memory: at a start the recorder is read one entity at a time and without
  attributes (once about 800 MB at once for a gateway reporting every 10 s), and the history keeps
  a number only once it moves past a small band (0.1 K, 0.02 bar, 1 point) — a gateway's 0.01 °C
  jitter was most of eight days' samples. A change of settings no longer reads the recorder a
  year back: only the last four weeks are summarised again. The diagnostics show the history's
  size.
- A circuit straight from the boiler now says whether it feeds underfloor loops without their own
  mixer: **Yes**, **No** or **I don't know**, asked right after its type, with its highest water
  temperature beside it. The answer does not wait for VT's rooms, so it can be given at the first
  setup. "Yes" needs the highest water temperature. Until the answer is "Yes" or "No", control
  stays off and a repair names the circuit; an entry from before is asked too. Before, a floor
  could only be marked once VT had handed its rooms over, so control could run an unmixed
  underfloor circuit at up to 70 °C.
- With Home Assistant set to °F, a temperature entity that states no unit is no longer read as
  °C: its value could be a device's own °C or a template's °F, so it reads as unknown, and the
  signals form refuses it until the entity has its unit. In °C nothing changes.
- The setup comes in two parts: **Create** appears once the boiler interface, its signals and the
  boiler are confirmed. The other sections can be confirmed then, or later in the options; a
  repair says the setup is not finished, and the options' menu names what is left. Closing the
  setup no longer loses as much, since a restart of Home Assistant ends a setup in progress.
- **Boiler interface**: what is wired to a gateway's thermostat terminals is asked beside the
  connection at once, and only with a thermostat — stand-alone needs no answer. The OTGW topic,
  node and restart indicator say where to find them, with an example.
- **Boiler signals**: over the OTGW firmware's MQTT the entities its value topics feed are filled
  in; the wired thermostat's fields are not asked where the gateway's terminals hold nothing, the
  boiler's electric power only for a relay; descriptions name only the chosen connection's
  details; "one entity for two signals" names the other field. An outdoor sensor that shows the
  weather entity's own value — a template falling back to the forecast — is named on the outdoor
  sensor problem.
- No text names another plugin: the design flow's description no longer speaks of SmartPI.
- **Gas use estimates** is a feature switched on in the boiler's section, off for a new entry: off,
  nothing about gas is asked and no gas figure is computed; on, the gas meter and the gas rates are
  asked together there. An entry with a gas meter or gas rates keeps it on.
- Thermostats Versatile Thermostat's central boiler leaves out on purpose: a parent thermostat over
  other VT thermostats is recognised and no longer warned of — the room is named by the parent, its
  calling and circuit taken from the children; a zone kept outside the boiler on purpose (e.g. a
  radiator left open as a bypass) can be marked so in the repair, undone in the circuit's form,
  and counts as a path for the water in the low-flow warning.
- Where Versatile Thermostat already runs at a first installation, the dialog after **Create**
  says to reload it once, and its repair comes after a minute instead of 15. The Boiler page is
  told too.

- The Boiler page: a circuit with both radiators and underfloor rooms is drawn with both; the
  curve chart is bounded by what control applies — the lowest water and the lower of the circuit's
  and the boiler's maximum — not 20–90 °C; the last 24 h card shows the boiler's states one lane
  each under the temperatures: heat demand (VT's), flame, central heating and hot water, only those
  whose signals are picked.

### Added

- The hot-water setpoint, the owner's one exception to "nothing written to the boiler's persistent
  memory": off by default, switched on under **Hot water** (advanced level) where the boiler heats
  hot water. A number entity writes the boiler's hot-water setpoint only when a person or an
  automation changes it — never from a loop, never at a start — at most 10 times in 24 hours,
  within the boiler's own bounds where they are read (35–65 °C where nothing is known), read back
  where it can be. Through the OpenTherm Gateway, the OTGW firmware over MQTT, or a number entity
  (EMS-ESP, ESPHome); never a relay. The hot-water enable is never sent.
  Replaced in the next beta by the boiler's own hot-water entities (see "Upgrading").

- The boiler stopping once the rooms are warm, shown: the time since the boiler last stopped; a
  warning when the same rooms stay below their setpoints, or at full demand, for 6 hours while the
  boiler never stops (rooms taking turns do not count); and the share of the last day some room was
  active as VT shows it, and VT called the boiler. The principle is in the scope: the rooms reach
  their setpoints and the boiler stops — neither burning at the minimum around the clock nor short
  cycling. Only figures: whether to heat stays Versatile Thermostat's.

- The monitor's judgements have no settings any more: the short burn (10 min), the days of data
  before a verdict (7, then the latest 28), frequent starts (12 in an hour, or 6 an hour for 3
  hours) and unstable ignition (more than 10 burns under a minute a day) are fixed, with their
  sources; the condensing return follows the fuel (55 °C gas, 47 °C oil). The monitor's item asks
  only the flue-gas limits, at the advanced level with a flue-gas sensor.
- Unstable ignition can judge the boiler's own counters: two optional signals, failed burner
  starts (OpenTherm ID 113) and flame losses (ID 114) — more than 2 rises a day; a counter reset
  counts nothing. A combi's short hot-water burns no longer count as unstable ignition.
- The Boiler page's Rooms tile says when Versatile Thermostat needs a reload once (it has handed
  no room over) instead of showing "—", and names each room once — by its parent thermostat where
  one drives other VT thermostats.

### Removed

- The modulation cap (an opt-in limit on the boiler's maximum modulation) is gone: a boiler's power
  is the boiler's, matched by an installer in the boiler, and a cap set from Home Assistant showed
  no gain. If it was on, the plugin releases the cap once at its first start after the upgrade and
  checks the release where it can; a release not done within 2 minutes raises a repair issue.

### Requirements

- Home Assistant 2026.10.4 or later, tested on 2026.10.4 and 2026.11.3; Versatile Thermostat
  10.6.5 or later (it shows itself as 10.6.4 in Home Assistant); `vtherm_api` 0.9.0 or later.
  Also checked against the newest Versatile Thermostat, SmartPI and `vtherm_api` on 2026-11-30.
- Translations: English and Polish.

## [0.2.3-beta.1] — 2026-11-29 — beta

The first public version, a beta for testing: the monitor (0.1) and the control base (0.2). It has
run only against a simulated boiler on test Home Assistant instances, not yet on a real one.
Control is experimental and stays off until an administrator switches it on in the plugin's
settings.

### Added

**Monitor (read-only)**

- Burner metrics: heating starts per hour, the median burn, burner hours, short burns and the
  condensing share, with hot-water draws told apart.
- Degree-days and gas per degree-day — measured with a gas meter you map, else estimated — and the
  change in use against the day before, split into weather, hot water, settings and the rest.
- A verdict on whether control is worth enabling, after 7 days of data by default. Frequent
  short burns name a large boiler as a common cause, never "the main cause", and the boiler's
  lowest and highest output are shown against the house's design load.
- The building's heat loss with its range, taken from the fit with an allowance for days that
  follow each other (never narrower than ±15 %); the heating threshold found from the days once
  there are days on both sides of it; the energy signature with and without control compared
  with their ranges ("no difference shown" where they overlap).
- Gas per degree-day week by week, shown from 14 degree-days a week, with a band from the house's
  own day-to-day scatter; burns under 3 minutes counted beside those under 10; a check that gas
  classed as hot water does not follow the outdoor temperature, with a notice where it does.
- The past from the boiler's signals in the recorder; whether the boiler was called for heat from
  the helper VT's central boiler switches, its recorder history included, or a circuit run by
  other automation asking; the rooms' details from
  the plugin's own reads, kept 8 days in its own storage — nothing is read back from VT's
  thermostats in the recorder, so room details start from the installation.
- Signal health, and each feature active only with its data: the sensor **Features** says why
  one is not.
- Alarms and early warnings: water pressure low, high or falling; flue gas; frequent starts;
  unstable ignition; heating hysteresis drifting, fast or over weeks; low flow; a circuit's water
  too hot; an outdoor
  sensor stuck or deviating; a long burn without warming. Notifications as repair issues.
- A suggested lowest water temperature, never applied.
- Forecasts recorded from a weather entity, for later releases.

**Control (experimental, opt-in)**

- Switched on and off only by an administrator in the plugin's settings ("Control mode",
  "Control on"), as a feature in VT's, and by automations with the action
  `vtherm_smart_boiler.set_control`; a person calling the action is refused. The entity
  **Control (experimental)** shows whether control is on, with what blocks it; it switches
  nothing. After a restart control comes back as the user left it.
- The water temperature on a heating curve, bounded by the lowest and highest water temperature
  and each circuit's maximum; up to four circuits at the advanced level, among them circuits run
  by other automation and circuits behind a fixed valve. A circuit run by other automation holds
  the water at its need while it asks, nothing added; a fixed valve sets no lower bound — the
  boiler follows its curve, the valve standing open at or below its setting.
- Heating on and off as VT's central boiler decides: with its own thresholds and activation
  delay, it switches an on/off helper (`input_boolean`) that the plugin follows — "on" at once,
  "off" once it has lasted 30 seconds: VT turns the helper off for a few seconds between its
  cycles, as one room's valve closes just before another's opens, and following that stopped the
  burner for nothing. **Heat call** shows the plugin's call with the reason when it is off,
  **Calling for heat** the rooms that call, and an event follows each change of the call.
- Write paths: the OpenTherm Gateway (`opentherm_gw`, or its firmware over MQTT), ESPHome
  OpenTherm, EMS-ESP, another writable entity, and a relay for an on/off boiler; how the boiler is
  connected is the setup's first question. Control never writes through a cloud service.
- The curve reads the lower of the outdoor temperature now and its mean over 3 hours, over
  12 hours for a circuit with underfloor heating. The mean is kept through a restart and a change
  of settings; **Curve outdoor temperature** shows the value the curve uses, with the mean, the
  last reading, where it came from and the hours the mean covers. A fallback setpoint when no
  outdoor temperature is known.
- The comfort correction (off by default): it counts a room short only after it has been fully
  open and short for two of its cycles and an hour, rises at most 1 K per four cycles of the
  slowest room it reads, waits while a room warms back after its setpoint was raised, and trims
  the water below the curve — at most 3 K, slowly — while every room is well under open.
- A modulation cap, opt-in and off by default, on the paths that can set it: never below the
  boiler's minimum, released during hot water, at every hand-back and when it is switched off,
  lifted for 3 hours when the house is not getting enough heat.
- A room's temperature judges the curve only while it is trusted: not while VT runs it in safety
  mode, its thermometer is unavailable, or VT has not measured it since the plugin started. A
  room with its window open, or still warming back after it closes, is not the critical zone.
- **Gives no heat**: one binary sensor, on while a room calls for heat and the boiler gives none —
  VT's central boiler not calling, its activation delay, hot water, a boiler fault, or the plugin
  unable to vouch for heat — with the reason; off while no room calls, so a zone algorithm can
  learn from the rest. Pick it in SmartPI 1.0's "heating unavailable" setting, or use it in an
  automation.

**Versatile Thermostat through `vtherm_api`** (step I12)

- The plugin takes from VT only what `vtherm_api` gives. The rooms are the thermostats VT hands
  to the plugin and counts for its central boiler ("Used by central boiler" ticked in VT): the
  plugin keeps no list of rooms, and reads no state of VT's climates, none of the settings in
  VT's config entries, and no history of them. VT 10.6.5 is the oldest supported. At a first installation while VT runs, reload VT
  once; a repair issue reminds you.
- Set at least one of the thresholds of VT's central boiler above 0: both are 0 by default, and a
  threshold of 0 is off, so VT would never switch the helper. VT's central boiler counts as set up
  once it has both its commands. The control state tells VT's decision not known — its helper
  unknown or unavailable — apart from no room known.
- What stays VT's: when to heat and the activation delay, frost protection (VT's frost preset and
  central mode), and the zone algorithms' learning — the plugin pauses none and publishes nothing
  on VT's thermostats.
- An entry from an earlier test build moves over by itself: the plugin's own demand thresholds,
  activation delay, frost protection and learning pauses go with their settings. A repair notice
  lists the values that were set, to set them in VT, and a one-time warning says that frost
  protection is VT's alone.

**Safety**

- Every write read back; changes from outside sorted into lost commands, values ignored from the
  start, the boiler's own limit and another controller — never fought.
- The safe hand-back on every exit, read back and retried until confirmed: control switched off,
  an alarm, a lost boiler link, Home Assistant stopping, and after a restart without a clean stop.
- A boiler link lost again within an hour is taken back only after 10 minutes of fresh data, so a
  link that keeps dropping does not hand the boiler back and take it again every few minutes. A
  signal earns its freshness limit after four unchanged repeats, never shorter than twice its
  second-longest pause.
- Nothing written to the boiler's permanent memory: a target declared persistent, or of unknown
  type, is never written.
- Control refused where it could leave the house without heat: an on/off thermostat on the
  gateway's terminals, no heating switch, a relay not confirmed as a separate contact.
- Removing the integration hands the boiler back, and a repair issue stays if it cannot confirm
  it.

**The Boiler page**

- A page "Boiler" in Home Assistant's sidebar, for every user, in Home Assistant's language; the
  switch **Page in the sidebar** (on by default) takes it away and puts it back (the user guide,
  section 4.12). Its overview shows the status with its reasons, whether **Control** is on — with
  "Change in settings" for an administrator — and tiles for the water asked and confirmed, flow, return, outdoor, flame and
  how many rooms call for heat, as the plugin counts them, with a link to Versatile Thermostat's
  page for an administrator; and the schematic of the installation, drawn from the settings — the
  boiler, its tank or its own hot water, each circuit with its valve, pump and radiators or
  underfloor loop — with the water moving where it flows now, into the circuits whose rooms call,
  and the measured temperatures. The page reads nothing of VT and lists no rooms; and
  the heating curve as control decides the water, with "where we are" on it, the last 7 days'
  decisions and a preview of changes — drag the point at the hardest frost, shift the curve — that
  the plugin checks as the settings do, and that an administrator can save after confirming —
  through the plugin's own settings, their checks and their save; and the last 24 h from the
  recorder — the water the plugin asked, flow, return and the burns — whose scrubber and play show
  any moment of the day in every part of the page. A tab
  **Burner**: the burner's metrics, the monitor's own burns of the last 24 h, and how long the
  heating burns lasted, the short ones marked by the monitor's short-burn length. A tab **Use**:
  gas per degree-day and the degree-days, the last 12 weeks' gas per degree-day, and the change
  against yesterday cause by cause — weather, hot water, settings and the rest; a value not known
  says why. A tab **Status
  and alarms**: the control verdict with its reasons, every alarm with the active ones first, the
  signals' health, the building values with their source — an administrator forgets a measured
  one there, after confirming — and the suggested lowest water temperature with its evidence. A
  tab **Journal**: what the plugin decided and why over the last 14 days — its starts and stops,
  control taking the boiler and handing it back, the heat call, the water setpoint written, a
  circuit's need, the alarms and each settings save, from the page or the settings — as lanes
  that zoom by dragging and as a filtered list. The plugin keeps the journal in a store of its
  own, 14 days and 2,000 entries at most; it only watches and changes nothing. A tab
  **Analyses**: the energy signature — each day's heating gas against its mean outdoor
  temperature, the days only watched and the days under control apart, each with the line the
  plugin fits, and the two compared at the same temperature — and the burner's heating starts by
  hour over the last 4 weeks. Each daily summary now keeps its heating starts hour by hour; days
  kept before show without them.
- **Cards** for your own dashboards, in the card picker while the plugin runs: "Boiler: status"
  (the status, whether control is on and the tiles), "Boiler: schematic" (the installation and the
  circuits taking heat), "Boiler: heating curve" and "Boiler: last 24 h" — the page's own parts, with no
  settings, the same rules for changes.
- The control state's attribute **Curve's outdoor temperature**: the outdoor temperature the
  water was decided with, as the curve reads it; and **Calling for heat**'s **Circuits calling**,
  the circuits the rooms calling are on, kept in the recorder for the page's last 24 h.

### Requirements

- Home Assistant 2026.10.4 or later, tested on 2026.10.4 and 2026.11.3; Versatile Thermostat
  10.6.5 or later (it shows itself as 10.6.4 in Home Assistant); `vtherm_api` 0.9.0 or later.
- Translations: English and Polish.
