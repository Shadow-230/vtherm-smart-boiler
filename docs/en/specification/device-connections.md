[Polska wersja](../../pl/specification/device-connections.md)

# Boiler connections and the device template

Status: current. **The plugin uses these files in part.** It reads and checks them at start. From
them it takes which connections there are, and what each can do: its control modes, its boiler
class, its topologies and its write path. The forms take from them what they ask and suggest: the
interface's fields, the writable entity's write types and hand-back, the ticks to confirm, the
signals step's hint, the device's known limits listed under it, and the entities the signals'
panels suggest. Control takes its safety settings
from them too: how heating stops, the lowest setpoint that lapses, how the boiler is handed back and
what confirms it. Control writes as they say too: a gateway's commands, topic and payloads, and how
often each value is sent again. The readings follow them too: the topics the plugin listens to, to
know when the device last reported; how the gateway's own entities are told apart; their 0 as "not
known yet"; their fault flags waiting for the fault indication; and the warning about sensors that
never repeat a value. This document shows the files device by device
([the plan](../development/plans/plan-t-device-templates-2.md)). Names and values are in English in
every language.

## 1. Three layers

One device can be reached in several ways, and each way can differ. So a template has three
layers:

1. **`protocol`**: what the device uses to talk to the boiler (`opentherm`, `ems`, `ebus`, `bsb`,
   `on_off`, `proprietary`, `unknown`).
2. **`behaviour`**: what the device does, however it is reached: how it keeps a setpoint, how it
   stops heating, how it hands the boiler back, and what it does with hot water. Safety depends
   on this layer.
3. **`access`**: a list of routes from Home Assistant to the device. Each route has its own `id`,
   integration, commands, readings and level of verification.

An `access` `id` is the connection name an installation stores today (`opentherm_gw`,
`otgw_mqtt` …), so moving to templates needs no migration.

Files are in YAML, one per device, and ship with a release after review. Users cannot add their
own in the first version, because a template decides what is written to a boiler. How a device is
added: [§8](#8-adding-a-device).

## 2. What a template may not do

A template **chooses** among mechanisms in the code. It does not describe their steps.

- **Writers:** service, MQTT command, entity, relay.
- **Stopping heating:** switch, gateway flag, setpoint value, relay.
- **Hand-back:** value, timeout, switch, gateway release, the relay's rest state.

A device that uses these needs only a file. A new mechanism needs code and tests.

These rules stay in the code and apply whatever a file says:

- nothing is written to a boiler's permanent memory, and a write type that is not known is not
  written;
- a timeout hand-back needs a setpoint that lapses;
- "off" as a low setpoint only where the device falls back by itself (`falls_back_s`) and its
  setpoint lapses. It falls back no later than the setpoint lapses (`expires_after_s`), and that
  "off" is below 10 °C, below any water control asks for heating;
- each mechanism only with the writer that has it: a gateway stops heating with its flag, hands
  the boiler back with its release and is confirmed by its own read-back; a relay stops heating
  with the relay, hands the boiler back with its rest state and is confirmed by the relay's state;
  an entity uses neither one's mechanisms. This holds on every route that writes, also on one that
  only monitors, since a hand-back owed goes out through it;
- the gateway's flag as "off" needs the gateway's release, and the question about the thermostat
  terminals: an on/off contact there, or "I don't know", blocks control;
- the gateway's release always sends `CH=1` before `CS=0`. The order is the code's: a file cannot
  name the steps, and a device with this release must take 0 as its release (`zero_releases`);
- only a read-back confirms a hand-back, never a command's reply: a route that controls names one;
- a gateway never gets an override between 0 and 8 °C, which would never lapse. A file may raise
  this lowest value (`min_c`) up to 10 °C, the lowest water temperature control can hold, and
  never lower it;
- a value that lapses is sent again at least every half of its lapse: the gateway's `CS`, which
  lapses in a minute, at least every 30 s. A held value is sent again at least every 5 minutes;
- a gateway writes with its own types: its `CS` lapses, its `CH=` is held and is sent again at
  least as often as `CS`. A gateway reset then loses "off" for one repeat at most;
- a gateway's write counts only while its read-back is there (`reachable_by: read_back`), because
  its commands return without proving anything;
- a file names a gateway's commands, never the data a call carries or a step. A service route
  asks the gateway's ID; an MQTT route asks the top topic and the node, and its command topic
  names only these two and `{command}`. The release's `0` is the code's;
- an MQTT payload writes a setpoint to a tenth of a degree at least (`setpoint_decimals` 1 or 2),
  and heating's "on" and "off" differ;
- the gateway's own entities are told apart only on a gateway route, the way its writer reads
  them: by their integration on the service route (`platform`), by the Home Assistant device of
  the setpoint read-back on the MQTT route (`same_device`). Only theirs read 0 as "not known yet"
  (`zero_rule: gateway`), and only their fault flags wait for the fault indication
  (`needs_indication: true`). An entity of the OpenTherm Gateway integration counts as the
  gateway's on every connection, whatever a file says;
- the plugin listens for report times only through Home Assistant's MQTT (`integration: mqtt`),
  one topic each, with no wildcard (`+`, `#`), and to every signal the route suggests. The
  prefix names only the topics an installation stores. An empty message is no report. On a JSON
  topic (`"*"`), each signal counts only by its own field (`fields`), one field per signal; a
  route with JSON topics has no other kind, and a route without them names no field;
- a report rhythm is one the freshness check can judge: `report_every_s` only with `periodic`,
  `heartbeat_s` only with `on_change`, each at most 15 minutes, half the 30-minute limit;
- the warning about sensors that never repeat a value names only the route's own platform, one
  the plugin has the text for (ESPHome), and never sooner than its text says (six hours);
- the water temperature limits and the write guards are not parameters;
- **nothing is written through a cloud service** ([section 6](#6-wi-fi-and-the-cloud));
- the plugin never writes hot water through a connection (`dhw.write` is always `none`): "heat
  hot water now" is a request the user's own automation acts on (I22).

A file that fails its check leaves that connection at monitoring only, and a repair issue in Home
Assistant names the file. So does a connection no file gives, or two files give, and a start where
the files could not be read. A read that failed is kept until Home Assistant restarts: a form opened
later, or an entry's reload, does not read the files again, so an installation set up without them
never meets them in the middle of a run. A file that gives the same key twice fails its check. When
the folder holds no file, or fewer than come with the plugin — an update stopped halfway, say —, one
repair issue names the folder and the connections no file there gives. Control is then not offered
for that connection, and switching it on is refused with the reason. Where control ran, it hands the
boiler back, through the way it took the boiler and with that way's own safety settings. The
interface form asks none of the connection's own fields, and the topics stored before stay. The
readings stay as the plugin took them before the files: the same topics heard, the gateway's
entities told the same way, the same warning. So the freshness check and the alarms keep working.
This lasts until a plugin update brings a file that passes. An installation stored before the
connection question has no connection, and works as before.


## 3. The fields

**The files are the source.** They ship in
`custom_components/vtherm_smart_boiler/device_templates/`, one per device. Each card in section 5
shows its file's fields and values as they are, without the file's comments. A test
(`tests/test_device_templates.py`) reads the cards in both languages and fails when a card and its
file differ.

For an example to copy, see [the annotated device template](device-template.yaml): a complete file
for a made-up device, with a note above each field on what it means and which values it takes. A
test (`tests/test_device_template_example.py`) keeps it valid and holding every field.

Top level: `schema_version` (`1`), `id` (the file's name without `.yaml`), `name_key`, `protocol`,
`behaviour`, `access`. Units end the name: `_s` is seconds (1 to 86400), `_c` is °C (0 to 100).
Texts are translation keys, never text, so they show in Home Assistant's language. A field the
format does not have is refused: a file cannot set the water limits or the write guards. The
value after "left out:" in a table is the one a field takes when the file does not give it.

**`behaviour`**

| Field | Values | Meaning |
|---|---|---|
| `topologies` | `gateway_standalone`, `gateway_with_thermostat`, `virtual`; left out: none | how the device can sit between Home Assistant and the boiler |
| `setpoint.write_type`, `ch.write_type` | `expiring`, `held`, `unknown` | how the device keeps a written value; `unknown`: the user declares it, and until then nothing is written. The check refuses `persistent` (kept in the boiler's memory). The writable entity's form starts from it |
| `setpoint.fixed`, `ch.fixed` | `true`, `false`; left out: `false` | `true`: the device fixes the write type, so the form does not ask it. Only with `expiring` or `held` |
| `setpoint.expires_after_s`, `repeat_every_s` (also under `ch`) | numbers | when the value lapses, and how often it is repeated. A lapsing value is repeated at least twice before it lapses; a held one at least every 5 minutes. Control repeats a value this often where it writes it as the type the file gives; otherwise every 30 s if it lapses, every 5 minutes if it is held |
| `setpoint.min_c` | number | the lowest value the device takes as a lapsing one; 10 °C at most. A gateway never gets less than 8 °C, whatever the file says |
| `setpoint.zero_releases` | `true`, `false`; left out: `false` | `true`: 0 releases the device's override. Only with a lapsing setpoint and `min_c` |
| `ch.off_method` | `switch`, `gateway_flag`, `setpoint`, `relay` | how heating is stopped |
| `ch.off_setpoint_c` | number | the value that means "off", with `off_method: setpoint`; below 10 °C |
| `ch.falls_back_s` | number | the device goes back to its own control by itself within this time, at most the setpoint's `expires_after_s`. Only with it, and with a lapsing setpoint, may "off" be a setpoint |
| `hand_back.method` | `value`, `timeout`, `switch`, `gateway_release`, `relay_rest` | how the boiler is given back. The writable entity's form starts from it. `gateway_release` only with `zero_releases` |
| `hand_back.timeout_s` | number | how long the `timeout` method waits, within the code's limits. The writable entity's form suggests it in whole minutes, rounded down. A field the user clears counts as the code's shortest, 1 minute, whatever the file says: a failed hand-back is then told rather too early than too late |
| `hand_back.confirmed_by` | `separate_read_back`, `entity_read_back`, `relay_state`, `none` | what shows the boiler was given back: the gateway's own read-back, where the thermostat's request counts too; the read-back of the entity the user picked; the relay's own state; nothing, only on a route that does not control |
| `on_ha_stop.effect` | `setpoint_lapses`, `held_until_restart`, `stays`, `unknown` | what happens when Home Assistant stops |
| `on_ha_stop.within_s` | number | how soon, by default |
| `dhw.write` | `none` | the plugin never writes hot water through a connection |
| `dhw.active_source` | `status_bit`, `entity`, `inferred`, `none` | how a hot-water run is seen |
| `dhw.enable_kept_by` | `thermostat`, `device`, `not_kept`, `unknown`, or one per topology | who keeps hot water allowed |
| `dhw.flow_during_draw` | `dhw_water`, `ch_water`, `unknown` | what the flow reading shows during a run; it depends on the boiler, so a template leaves it `unknown` |
| `dhw.signals` | `active`, `enable`, `setpoint`, `setpoint_bounds`, `temperature`, `flow_rate`, `burner_starts`, `burner_hours`, `pump_starts`, `pump_hours`; left out: none | what the device can report |
| `dhw.setpoint_control_stored` | `gateway_eeprom`, `device`, `unknown`; left out: `unknown` | where the device keeps a hot-water setpoint written to it, as the user's own automation on the "heat hot water now" request may write it through the user's own entity. A gateway's EEPROM wears with writes |
| `fault_details.needs_indication` | `true`, `false` | a fault's details count only with the boiler's general fault indication on. `true` exactly where a route tells the gateway's own entities apart; it applies to theirs |
| `safety.must_confirm` | `esphome_safe_start`; left out: none | what the user must confirm before control. The writable entity's form asks each as a tick, never ticked for the user, and control stays off until it is ticked. Only on a route that writes through an entity |
| `safety.known_limits` | names; left out: none | what the user should know about the device. Each name is a text under `selector.known_limit.options.<name>` in the translations; the Heating panel lists the picked connection's under its hint. A file that names a limit with no English text is refused |

The boiler's type (combi, tank) and hot-water priority are not here: they belong to the
installation, not to how it is connected.

**The known limits shipped.** Each rests on the device's own documentation or source:

| Name | Device | The text says | Source |
|---|---|---|---|
| `read_back_is_gateway_echo` | OpenTherm Gateway | the gateway reports the setpoint it sends to the boiler, not whether the boiler accepted it | the OTGW firmware's MQTT documentation: `TSet` carries the value sent to the boiler; the gateway's PIC firmware |
| `low_setpoint_leaves_ch_enabled` | ESPHome OpenTherm | a low setpoint leaves heating enabled; its heating switch turns heating off | ESPHome's OpenTherm documentation |
| `setpoint_only_below_panel_setting` | EMS-ESP | the boiler takes a setpoint from EMS-ESP only below the flow temperature set on its own panel, so the panel is set at least as high as the warmest water control may ask for | EMS-ESP's documentation ("tips and tricks") |

**Each route in `access`**

| Field | Values | Meaning |
|---|---|---|
| `id` | a connection name | as stored in the installation; each name is one route in one file |
| `integration` | a Home Assistant domain | absent where any integration will do |
| `link` | `local`, `cloud` | only where Home Assistant cannot tell, as behind an MQTT bridge |
| `verified` | see section 4 | how far this route was checked |
| `boiler_class` | `flow_setpoint`, `on_off`, `read_only`, `by_mode` | what the plugin can do with the boiler; `by_mode`: read only, unless the user chooses full control on purpose |
| `control_modes` | `full`, `on_off`, `monitor` | what the user can choose; `monitor` always |
| `setup_fields` | `gateway_id`, `mqtt_top`, `mqtt_node`, `ems_esp_base`; left out: none | the fields of the interface form this route needs: a service route `gateway_id`, an MQTT route `mqtt_top` and `mqtt_node`. The entities the user picks are not listed |
| `transport.type` | `service`, `mqtt`, `entity`, `relay`, `none` | how commands go |
| `transport.domain`, `setpoint_command`, `ch_command` | text | the service's domain and the two commands the writer calls. The data each call carries is the code's |
| `transport.command_topic` | text with `{field}` | the MQTT command topic: `{mqtt_top}`, `{mqtt_node}`, and `{command}` for the command |
| `transport.payloads` | `setpoint_decimals` (1 or 2; 0 is refused), `ch_on`, `ch_off` | how an MQTT command's payload is written; "on" and "off" differ. The release is always `0` |
| `transport.reachable_by` | `read_back`, `none`; left out: `none` | `read_back`: a write counts as failed while the gateway's read-back is unavailable. Every gateway route has it, and no other route |
| `gateway_source` | `platform`, `same_device`, `none`; left out: `none` | how the gateway's own entities are told: by their integration (the service route), or by the Home Assistant device of its setpoint read-back (the MQTT route); `none` on every other route |
| `readings.report_mode` | `periodic`, `on_change`, `unknown` | how the device reports |
| `readings.report_every_s`, `heartbeat_s` | numbers | its rhythm: `report_every_s` with `periodic`, `heartbeat_s` with `on_change`, each at most 900 s. The plugin does not use it: the freshness check learns each source's rhythm from what it sees |
| `readings.zero_rule` | `gateway`, `none`; left out: `none` | `gateway`: from the gateway, a 0 in the pressure or a measured temperature means "not known yet", as after a reset; an outdoor 0 counts only right after a reading near 0. Exactly where the route tells the gateway's entities apart |
| `readings.listen_prefix` | text with `{field}` | the MQTT topic the device reports under; it names only `mqtt_top`, `mqtt_node` or `ems_esp_base` |
| `readings.listen` | signal: topic; or `"*"`: a list of topics | the topics under the prefix that the plugin listens to, to know when the device last reported. A signal's own topic carries one value: a message counts when it is not empty or only spaces. `"*"`: JSON topics, each message carrying many values; a route with them has no topic of one value. Only with `integration: mqtt`, without wildcards, and with every signal the route suggests |
| `readings.fields` | signal: field | only with `"*"` topics, and needed there: the field that holds each signal's value at the top of a JSON message. A message counts for a signal only when it is a JSON object that holds that field with a value: true or false, a finite number, or text that is not empty. A signal without a field is never heard there; its age comes from Home Assistant alone. Each field belongs to one signal. A route without `"*"` topics has none |
| `readings.repeat_warning` | `platform`, `after_s` | a sensor of that platform that does not repeat an unchanged value within `after_s` is named to the user. Only the route's own integration, `esphome`, and at least 21600 (six hours, as its text says) |
| `suggest.by` | `registry_unique_id`, `mqtt_topic`, `none`; left out: `none` | how the form suggests entities: by the unique IDs the OpenTherm Gateway integration gives the entities of its one gateway set up (`<gateway>-boiler-<key>`), or by MQTT topic. A field the signals' form does not have is not suggested |
| `suggest.keys` | field: `{domain, key}`; or field: signal | with `registry_unique_id`: each field's entity domain and unique ID ending; with `mqtt_topic`: one more field, read from that signal's topic. Every signal in `listen` is suggested by its own topic |
| `suggest.last_domains` | field: domains | entities of these domains are suggested only where no other entity reads that topic |
| `texts.hint` | a translation key of a choice, `selector.<name>.options.<choice>` | the hint on the signals step |

**What changed since the earlier cards.** The cards now follow the files:

- `name` became `name_key`, a translation key.
- `hand_back.confirmed_by: read_back` became `separate_read_back` (a gateway) or `entity_read_back`
  (an entity); the relay has `relay_state`.
- `readings.unknown_values` became `readings.zero_rule`. The code does not list values: it has a
  rule per signal for the gateway, and its own rule for the outdoor temperature.
- `readings.signal_topics` became `readings.listen`, under `readings.listen_prefix`.
- `setup_fields` lists only the interface form's fields. The entities the user picks
  (`setpoint_entity`, `ch_entity`, `relay_entity`) are not listed.
- Not in the format: `hand_back.value`, which is the user's own option, not the device's; and
  `texts.freshness`, a note the code no longer has.

## 4. How far a route was checked

| `verified` | Meaning |
|---|---|
| `real_device` | run on a real boiler |
| `simulator` | run in J4, on a test Home Assistant with the simulator |
| `documents` | read from the device's source or documents, and tested in-process |
| `none` | not checked |

**One route has run on a real boiler:** the OTGW's MQTT route (`otgw_mqtt`), under the plugin's
control from 2026-12-08, a gateway restart included (I22.16, at the owner's word of 2026-12-11).
No other has yet.

## 5. The cards

Each card is its device's file, without the file's comments; the note below it says what they
say.

### OpenTherm Gateway

```yaml
schema_version: 1
id: otgw
name_key: selector.device_template.options.otgw
protocol: opentherm
behaviour:
  topologies: [gateway_standalone, gateway_with_thermostat]
  setpoint:
    write_type: expiring
    fixed: true
    expires_after_s: 60
    repeat_every_s: 30
    min_c: 8
    zero_releases: true
  ch:
    write_type: held
    fixed: true
    repeat_every_s: 30
    off_method: gateway_flag
  hand_back:
    method: gateway_release
    confirmed_by: separate_read_back
  on_ha_stop: {effect: setpoint_lapses, within_s: 60}
  safety:
    must_confirm: []
    known_limits: [read_back_is_gateway_echo]
  dhw:
    write: none
    active_source: status_bit
    enable_kept_by: {gateway_with_thermostat: thermostat, gateway_standalone: device}
    flow_during_draw: unknown
    signals: [active, enable, setpoint, setpoint_bounds, temperature]
    setpoint_control_stored: gateway_eeprom
  fault_details: {needs_indication: true}
access:
  - id: opentherm_gw
    integration: opentherm_gw
    verified: simulator
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    setup_fields: [gateway_id]
    transport:
      type: service
      domain: opentherm_gw
      setpoint_command: set_control_setpoint
      ch_command: set_central_heating_ovrd
      reachable_by: read_back
    gateway_source: platform
    readings:
      report_mode: periodic
      zero_rule: gateway
    suggest:
      by: registry_unique_id
      keys:
        flame: {domain: binary_sensor, key: slave_flame_on}
        flow: {domain: sensor, key: ch_water_temp}
        return: {domain: sensor, key: return_water_temp}
        modulation: {domain: sensor, key: relative_mod_level}
        dhw_active: {domain: binary_sensor, key: slave_dhw_active}
        pressure: {domain: sensor, key: ch_water_pressure}
        low_pressure_fault: {domain: binary_sensor, key: slave_low_water_pressure}
        fault_indication: {domain: binary_sensor, key: slave_fault_indication}
        ch_active: {domain: binary_sensor, key: slave_ch_active}
        dhw_temperature: {domain: sensor, key: dhw_temp}
        dhw_setpoint: {domain: sensor, key: dhw_setpoint}
        dhw_enabled: {domain: binary_sensor, key: master_dhw_enabled}
        ch_setpoint: {domain: sensor, key: control_setpoint}
        ch_enabled: {domain: binary_sensor, key: master_ch_enabled}
    texts: {hint: selector.signal_hint.options.opentherm_gw}
  - id: otgw_mqtt
    integration: mqtt
    verified: real_device
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    setup_fields: [mqtt_top, mqtt_node]
    transport:
      type: mqtt
      command_topic: "{mqtt_top}/set/{mqtt_node}/{command}"
      setpoint_command: ctrlsetpt
      ch_command: chenable
      payloads: {setpoint_decimals: 1, ch_on: "1", ch_off: "0"}
      reachable_by: read_back
    gateway_source: same_device
    readings:
      report_mode: on_change
      heartbeat_s: 60
      zero_rule: gateway
      listen_prefix: "{mqtt_top}/value/{mqtt_node}"
      listen:
        flame: flame
        flow: Tboiler
        return: Tret
        modulation: RelModLevel
        pressure: CHPressure
        dhw_active: domestichotwater
        ch_active: centralheating
        fault_indication: fault
        outdoor: Toutside
        flue_gas: Texhaust
        ch_setpoint: TSet
        failed_ignitions: BurnerUnsuccessfulStarts
        flame_losses: FlameSignalTooLow
        dhw_temperature: Tdhw
        dhw_setpoint: TdhwSet
        dhw_enabled: dhw_enable
    suggest:
      by: mqtt_topic
      keys: {dhw_setpoint_control: dhw_setpoint}
      last_domains: {dhw_setpoint_control: [climate]}
    texts: {hint: selector.signal_hint.options.otgw_mqtt}
```

`CS` lapses unless repeated, and 0 releases it; a value between 0 and 8 °C would never lapse. `CH=0`
stays through `CS=0` and the lapse, until `CH=1` or a gateway reset. Without a thermostat the
gateway keeps hot water allowed (`HW=1`) itself, through its own restart and its PIC's reset
(seen on a real boiler on 2026-12-08). The gateway keeps every `SW=` in its EEPROM.

On the service route the form suggests the integration's own entities, by their unique IDs
(`<gateway>-boiler-<key>`). On the MQTT route the plugin listens to one list of topics: it tells
when the gateway last reported, and the form suggests each entity by its topic. The writable
hot-water setpoint is suggested by the topic of the setpoint it reads; the firmware's own climate
only where no other entity reads that topic. On the MQTT route, entities written by hand in YAML
have no Home Assistant device: they count as the gateway's when its setpoint has none either.

What the gateway shows as the setpoint is what it sends, not what the boiler accepts. So the plugin
makes no probe of a warmer value here. A setpoint read as 0 is judged as on every route that reads it back.

**A second circuit** is not set through the gateway, by the service or by MQTT. The firmware
released so far puts the message's number, 8, in place of the whole degrees of circuit 2's value, so
35 °C goes out as 8 °C. Its author corrected it in a test build. Even with the repaired firmware a
gateway without a thermostat, or with one that does not send circuit 2's temperature, sends the
value only once its owner has typed `AA=8` into it, and `AA=3` where nothing asks the boiler
whether it has a second circuit. The plugin writes neither. The circuit stays refused, with the
reason, until a repaired firmware is released and the plugin supports it.

### ESPHome OpenTherm

```yaml
schema_version: 1
id: esphome_opentherm
name_key: selector.connection.options.esphome
protocol: opentherm
behaviour:
  topologies: [virtual]
  setpoint: {write_type: held, fixed: true}
  ch: {write_type: held, fixed: true, off_method: switch}
  hand_back: {method: value, confirmed_by: entity_read_back}
  on_ha_stop: {effect: held_until_restart, within_s: 900}
  safety:
    must_confirm: [esphome_safe_start]
    known_limits: [low_setpoint_leaves_ch_enabled]
  dhw:
    write: none
    active_source: status_bit
    enable_kept_by: device
    flow_during_draw: unknown
    signals: [active, enable, setpoint, temperature]
    setpoint_control_stored: device
  fault_details: {needs_indication: false}
access:
  - id: esphome
    integration: esphome
    verified: documents
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    transport: {type: entity}
    readings:
      report_mode: on_change
      repeat_warning: {platform: esphome, after_s: 21600}
    texts: {hint: selector.signal_hint.options.esphome}
```

The ESP keeps its last values until it restarts, by default 15 minutes after it loses Home
Assistant's API, and then takes its own start values. A low setpoint leaves heating enabled, so
heating is stopped by its switch. Before control the user confirms that the ESP's start values are
safe. A sensor that does not repeat an unchanged value in its first six hours is named.

The read-back repeats the plugin's own value, whoever else writes, so no probe of a warmer value is
made here.

**A second circuit** works where the boiler says it has one. The plugin writes its number
(`t_set_ch2`) and its switch (`ch2_active`), and reads the sensors `ch2_present` and `ch2_active`.
ESPHome sends the value only while the hub's own option `ch2_active` is on and the setpoint is above
0. The value is held until the ESP restarts, as circuit 1's is. Where the boiler does not show the
circuit as active in time, the plugin gives circuit 2 back alone; circuit 1 goes on.

### EMS-ESP

```yaml
schema_version: 1
id: ems_esp
name_key: selector.connection.options.ems_esp
protocol: ems
behaviour:
  topologies: [virtual]
  setpoint: {write_type: expiring, fixed: true, expires_after_s: 60, repeat_every_s: 30}
  ch: {write_type: unknown, off_method: setpoint, off_setpoint_c: 0, falls_back_s: 60}
  hand_back: {method: timeout, timeout_s: 60, confirmed_by: entity_read_back}
  on_ha_stop: {effect: setpoint_lapses, within_s: 60}
  safety:
    must_confirm: []
    known_limits: [setpoint_only_below_panel_setting, may_keep_setpoint_or_ignore_off]
  dhw:
    write: none
    active_source: entity
    enable_kept_by: device
    flow_during_draw: unknown
    signals: [active, setpoint, temperature]
  fault_details: {needs_indication: false}
access:
  - id: ems_esp
    integration: mqtt
    verified: documents
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    setup_fields: [ems_esp_base]
    transport: {type: entity}
    readings:
      report_mode: periodic
      report_every_s: 10
      listen_prefix: "{ems_esp_base}"
      listen: {"*": [boiler_data, boiler_data_dhw]}
      fields:
        flame: burngas
        flow: curflowtemp
        return: rettemp
        modulation: curburnpow
        pressure: syspress
        outdoor: outdoortemp
        flue_gas: exhausttemp
        ch_active: heatingactive
        dhw_active: tapwateractive
        pump_running: heatingpump
    texts: {hint: selector.signal_hint.options.ems_esp}
```

`selflowtemp` lapses within about a minute, and 0 repeated keeps heating off: EMS-ESP's own "Force
Heating Off". It is the one place where "off" may be a setpoint, because the boiler goes back to its
own control by itself. The boiler takes a setpoint from the bus only below its own panel setting.
The boiler data is JSON, in the nested format and in the single-topic one. A message counts for a
signal only when it holds that signal's field. Each field is the short name EMS-ESP gives the
boiler's own value, which it publishes at the top of its boiler data (its source, `boiler.cpp` and
`locale_translations.h`; its "tips and tricks" read `curflowtemp` there). The hot water's own
values are nested under `dhw`, and the documents do not say where they sit in the single-topic
format. So they have no field, and neither has the setpoint the boiler is sent (`selflowtemp` or
`setflowtemp`, the documents do not say which). Their ages come from Home Assistant alone.

The known limit `may_keep_setpoint_or_ignore_off` tells the user to check two things on their own
boiler before control is switched on. EMS-ESP's documents name a Buderus GB172i with its own heating
curve on that does not let the last setpoint lapse, and a user reports a boiler that ignores "off".
So a setpoint of 0 must stop heating, and the value must go away within a few minutes once nothing
repeats it. The route's read-back is the boiler's own report, so the plugin may make the probe of a
warmer value here.

**A second circuit** works only where no control unit of the boiler runs it, through a mixing module
the plugin can write to (an MM10, an IPM and the like). The plugin writes the module's set flow
temperature, which it reads back from the module's own report, and the pump (`pumpstatus`) once the
module shows the plugin's value. Nobody has confirmed this on a real module yet. Where a control
unit runs the circuit, it stays its own, as "Controlled by other automation".

### Relay on an on/off boiler

```yaml
schema_version: 1
id: relay
name_key: selector.connection.options.relay
protocol: on_off
behaviour:
  ch: {off_method: relay}
  hand_back: {method: relay_rest, confirmed_by: relay_state}
  on_ha_stop: {effect: stays}
  dhw: {write: none, active_source: none, enable_kept_by: unknown, flow_during_draw: unknown}
  fault_details: {needs_indication: false}
access:
  - id: relay
    verified: simulator
    boiler_class: on_off
    control_modes: [on_off, monitor]
    transport: {type: relay}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.relay}
```

The relay's timers and repeats are its own mechanism, set in the relay's form. The relay's own
state shows that the boiler was given back.

### The boiler's Wi-Fi module or the maker's integration

```yaml
schema_version: 1
id: boiler_module
name_key: selector.connection.options.boiler_module
protocol: proprietary
behaviour:
  topologies: [gateway_standalone, gateway_with_thermostat, virtual]
  setpoint: {write_type: unknown}
  ch: {write_type: unknown, off_method: switch}
  hand_back: {confirmed_by: entity_read_back}
  on_ha_stop: {effect: unknown}
  dhw: {write: none, active_source: entity, enable_kept_by: unknown, flow_during_draw: unknown}
  fault_details: {needs_indication: false}
access:
  - id: boiler_module
    verified: none
    boiler_class: by_mode
    control_modes: [full, monitor]
    transport: {type: entity}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.boiler_module}
```

Nothing is known in advance, so nothing is written until the user declares how the entity keeps a
value. It monitors, and sets the water temperature only where the user chooses full control on
purpose (`by_mode`). Through a cloud it stays monitoring only.

**The form no longer offers it** (T11, the owner's decision of 2026-12-05). It differed from
"Another writable entity" only in the class's default, so that card is now the one route for an
entity the user picks. The file stays for entries that chose this route before. Such an entry
keeps its route and runs from this file as before, its class by mode included. The first panel
shows it as "Another writable entity"; chosen again, the entry keeps this route. The code names it
as another name for that route (`ROUTE_ALIASES` in `control_config.py`).

### Another writable entity

```yaml
schema_version: 1
id: other_entity
name_key: selector.connection.options.other_entity
protocol: unknown
behaviour:
  topologies: [gateway_standalone, gateway_with_thermostat, virtual]
  setpoint: {write_type: unknown}
  ch: {write_type: unknown, off_method: switch}
  hand_back: {confirmed_by: entity_read_back}
  on_ha_stop: {effect: unknown}
  dhw: {write: none, active_source: entity, enable_kept_by: unknown, flow_during_draw: unknown}
  fault_details: {needs_indication: false}
access:
  - id: other_entity
    verified: simulator
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    transport: {type: entity}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.other_entity}
```

The user fills in what this card leaves `unknown`; until then nothing is written. Through a cloud
it stays monitoring only. Since T11 it is also the route for the boiler's Wi-Fi module and the
maker's integration, and its name in the form says so. Its class stays `flow_setpoint` with either
mode. With monitoring only, the class acts on nothing: control is off because of the mode. The
water is set only where the user chooses full control on purpose, as on every route. A read-back of its
own makes the probe of a warmer value possible here, as on EMS-ESP. A second circuit is not set
through it, nor through the boiler's own module, DIYLess or a relay.

### Another integration, read only

```yaml
schema_version: 1
id: read_only
name_key: selector.connection.options.read_only
protocol: unknown
behaviour:
  dhw: {write: none, active_source: entity, enable_kept_by: unknown, flow_during_draw: unknown}
access:
  - id: read_only
    verified: none
    boiler_class: read_only
    control_modes: [monitor]
    transport: {type: none}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.read_only}
```

It only monitors: nothing is written.

## 6. Wi-Fi and the cloud

Wi-Fi is how a device connects. It says nothing about where commands go. Home Assistant knows:
each integration's manifest has `iot_class`.

| `iot_class` | Examples | Control |
|---|---|---|
| `local_push` | `opentherm_gw`, `mqtt`, `esphome` | allowed |
| `local_polling` | `incomfort`, `bsblan` | allowed |
| `cloud_polling`, `cloud_push` | `vicare`, `evohome` | **monitoring only** |

A cloud cannot carry this control. With no internet the plugin could not hand the boiler back, and
cloud services limit their calls. On Viessmann's free tier, for example, 1450 calls a day are
allowed and going over blocks the account for 24 hours; Home Assistant's own polling takes 1440.

The plugin cannot see a helper or an MQTT bridge in front of a cloud, and takes an integration
that does not declare `iot_class` for a local one. A template can say `link: cloud` for a route it
knows.

## 7. Routes not covered yet

These exist but have no card of their own, and work today only as "another writable entity" where
they offer writable entities:

- ESPHome over MQTT instead of its native API, with its own `reboot_timeout`;
- the REST interfaces of the OTGW firmware, EMS-ESP and DIYLess;
- DIYLess on its stock firmware (on ESPHome it is the ESPHome OpenTherm route, once its `t_set`
  number is exposed);
- other boiler buses and bridges, such as eBUS or BSB-LAN.

## 8. Adding a device

A new device is a file and its name. No code changes.

1. Write its file in `device_templates/`, like the cards above. The file's `id` is its file name.
   Its route's `id` is new: lower-case letters, digits and `_`, starting with a letter. Start from
   [the annotated device template](device-template.yaml): it shows every field with a note, and
   its header lists these steps with the card and the tests.
2. Add the route's name to every translation file, under `selector.connection.options.<id>`. A new
   hint goes under `selector.signal_hint.options`, a new known limit under
   `selector.known_limit.options`: a file that names a limit with no text is refused.
3. It ships with a release, after review. At start the plugin checks it by the same rules as the
   others.

The first panel then offers the route, before "Another writable entity" and "Another integration,
read only". All it does comes from its file: its modes, class, forms, safety, writing and
readings. The code names a few routes itself, for entries made before the connection question and
for its own readings; a new device needs none of that.

A route can leave the form without leaving the entries that chose it. Its file stays, and the code
names it as another name for a route the form offers (`ROUTE_ALIASES` in `control_config.py`). The
form never offers it again. An entry that stored it keeps it and runs from its file; the first
panel shows it as the route it names. Since T11 the boiler's Wi-Fi module is the one such route:
"Another writable entity" took its place.

If its file later fails its check, or a later version drops it, an entry that stored its route
still starts. It monitors only, with the reason "No checked device file for the boiler's
connection", and a hand-back still owed goes out through the write path the boiler was taken with.
Its stored control mode waits for the file: the mode panel shows it beside monitoring only, with a
note, so a save keeps it, and control comes back with it once the file passes its check again.
Another connection chosen in its place asks the mode again. A stored connection no route can have
is shown on the first panel, to be chosen again.

The proof is a test, not a shipped device: `tests/integration/test_device_file_alone.py` adds a
device file and its name, and the plugin offers, stores and runs it.
