# Device templates — the plan brought up to the code

Status: planned 2026-11-30; T2 and T3 built, S1 passed (2026-12-04); T4, T5, T6, T7 and T8 built
(2026-12-05), the J4 runs of T7 and T8 left to the user; S2 passed (2026-12-05); T9 built
(2026-12-05), its J4 run left to the user; T10 and T11 built (2026-12-05); T12 next: the whole J4,
started by the user. History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-06).** 0.2.3-beta.5 is `qas` 69ece67: the device templates T3–T11, I18's time ranges, the sidebar setting and the page's fixes, with J4 on that very code (in progress at the release, no plugin finding). I19, on `dev` after it, is not in it.

This plan replaces [`plan-device-templates.md`](plan-device-templates.md) of 2026-11-22, which stays
as history. It brings that plan up to the code on `dev` at `dab848d`. Its draft, with every line
reference, is `research/2026-11-30-device-templates-plan-draft.md` (git-ignored).

**Goal.** What differs between boiler connections moves out of the code's tables into one YAML file
per device. A new variant of a known kind then needs a file and its translated name, not a code
change. What control does, and every safety rule around it, stays as it is.

Paths are under `custom_components/vtherm_smart_boiler/` unless they start with `tests/`, `devenv/`,
`sim/` or `docs/`.

## The owner's decisions

### 2026-11-22, still in force

1. **A template of parameters**, not a plugin that works a device out by itself. Each device has
   its file, and the fields describe how it behaves.
2. **In English**, with the field names chosen before anything is written:
   [`device-connections.md`](../../specification/device-connections.md).
3. **Three layers:** `protocol`, `behaviour`, and `access`, a list of routes. One device runs over
   different protocols and integrations, Wi-Fi and makers' clouds included.
4. **The limits:** a template chooses among mechanisms in the code and never describes their
   steps. It cannot get round a safety rule. A file that fails its check leaves the connection at
   monitoring.
5. **YAML**, shipped with a release after review. **No user files** in the first version.
6. **No control through a cloud** (#208).
7. **After the first release, before 0.3:** moving the tables touches the code that writes to a
   boiler. Its start is set by decision 3 of 2026-11-30.

### 2026-11-30

1. **The draft is accepted**, except T1 ("T1: we have no testers for now; the rest OK").
2. **T1, the testers' survey, is deferred** until there are testers. It holds nothing up: stop S2
   does not wait for it.
3. **When:** the build starts after the current changes that rest the plugin's values on published
   evidence, and ends before 0.3.
4. **One OTGW topic list.** The topics the form's suggestions read and the topics the report times
   listen to differed. A separate small fix, outside this plan, makes them one list (in progress on
   2026-11-30). The templates carry that one list.
5. The draft's recommendations stand, as listed in "Risks and decisions" below. What the draft left
   to a stop (S1, S2) is still decided there.

### 2026-12-04, stop S1

The owner approved, on the files of T3 ("1 i 2 zgoda"):

1. **The folder** `device_templates/` in the plugin, one YAML file per device. It joins the agreed
   layout.
2. **Seven files for eight routes:** one device, several routes (decision 3 of 2026-11-22). The
   OpenTherm Gateway is one file with two routes, `opentherm_gw` and `otgw_mqtt`, so its safety
   layer is written once. Every stored `Connection` value is exactly one route `id`: no migration.
3. **The format** as built: `behaviour`, `access`, every text a translation key; the cards in
   `device-connections.md` mirror the files.

Carried to T4: a broken file raises its repair issue now, but control still takes the code's own
tables. T4 makes a route no checked file gives monitoring only, and changes the issue's text, which
says for now that nothing changes.

### 2026-12-05, stop S2

The owner decided T11, after T8 and without T1's answers (no testers yet):

1. **`opentherm_gw` stays on its services** ("zgoda na A"). Checked on Home Assistant's `dev` that
   day: the services `set_control_setpoint`, `set_central_heating_ovrd` and `set_max_modulation`
   are registered with no deprecation; the entities `control_setpoint_override` and
   `central_heating_1_override` are disabled by default and `assumed_state`, and send the gateway the
   same commands. Going over to them would add set-up steps, raise the oldest supported Home
   Assistant to 2026.11 and redo the gateway's J4 pack, for no change at the boiler. **Revisit
   when** Home Assistant announces the services' deprecation: after T8 the route is a file, and the
   entity writer exists, so the move is then a file and a small part of code.
2. **`boiler_module` and `other_entity` merged** ("tak"): one route in the form; `boiler_module`
   stored before stays readable as another name for it, with its class's default.

T11 does the merge only.

## 1. Where things stand

**The main finding.** Six of the eight connections already write through entities the user picks.
Only the two OpenTherm Gateway routes and the relay have write code of their own. Most of the
per-connection logic is not in writing at all. It is in the forms, the suggestions and the readings.

### 1.1 Per write path (`WritePath`, `control_config.py`)

| Path | What is written | Repeat, expiry | Hand-back | Confirmation |
|---|---|---|---|---|
| `opentherm_gw` | services `opentherm_gw.set_control_setpoint` (°C) and `set_central_heating_ovrd` (`transport/writers.py`) | `CS` repeated every 30 s (`KEEPALIVE_S`); `CS` lapses in 60 s; a value between 0 and 8 °C is refused, it would never lapse (`OTGW_MIN_SETPOINT`) | `CS=<lowest>`, `CH=1`, `CS=0`, each tried alone; a retry leaves `CS=<lowest>` out (PB-10) | the gateway's own `control_setpoint` sensor must leave the value or show the thermostat's request (the `OTGW_PATHS` branches in `control.py`); a write fails while that sensor is unavailable (`_require_connected`) |
| `otgw_mqtt` | `mqtt.publish` on `<top>/set/<node>/ctrlsetpt` ("%.1f") and `chenable` ("1"/"0") | as above | as above, as payloads | as above; a publish proves nothing |
| `entity` (ESPHome, EMS-ESP, boiler module, other entity) | `set_value` on a number or input number, in the entity's own unit and on its grid; a switch on/off; an optional external-control switch | expiring: every 30 s; held: every 300 s (`core/guards.py`); unknown or persistent: never written | value, timeout (60–3600 s, default 60, `core/hand_back.py`) or switch | the user's read-back entity; an `assumed_state` entity confirms nothing |
| `relay` | switch on/off, or climate heat/off, with the plugin's own `Context` | the relay's own repeat and timer, from its form (`RELAY_KEYS`) | the rest state: "off" unless the user chose "on" | the relay's own state |
| legacy cap release | `set_max_modulation` −1, `maxmodulation` "-", or the number to its maximum (`modulation_cap.py`) | once, at the first start after I14.3 | — | the number's read-back only |

**Known pitfalls, kept in code.** `CH=0` is the gateways' "off". The gateway keeps it through `CS=0`
and the lapse, until `CH=1` or a reset. So a hand-back always sends `CH=1` before `CS=0`, and an
on/off contact or "I don't know" on the terminals blocks control. A PIC reset loses `CS`, `MM` and
`CH`; a Data-Invalid reply clears `CS` silently. So only the read-back confirms.

### 1.2 Per connection (`Connection`, `control_config.py`), on top of its path

| Connection | Form | Suggestions | Readings | Other |
|---|---|---|---|---|
| `opentherm_gw` | gateway ID, asked only when there is not exactly one gateway; topologies; terminals | by registry unique ID `<gateway>-boiler-<key>`, 14 fields with hot water (`GATEWAY_SIGNALS`, `gateway_entities`) | 0 means unknown for temperatures and pressure (`zero_is_unknown`); outdoor 0 only after a reading near 0 (`GatewayOutdoor`); fault flags count only with the fault indication on, except its own; gateway entities told by platform (`gateway_signals`) | modes full and monitor (`CONNECTION_MODES`) |
| `otgw_mqtt` | top topic and node (`TOPIC_KEYS`) | from the MQTT integration's debug data, by topic `<top>/value/<node>/<label>`, 16 fields; the firmware's "DHW Control" climate suggested last (`OTGW_MQTT_SIGNALS`, `_SUGGESTED_LAST`) | listens to the same topics for report times (`OTGW_TOPICS`, `transport/mqtt_reports.py`); gateway entities: the same Home Assistant device as the read-back; the same zero rule | the two topic lists made one (decision 4 of 2026-11-30) |
| `esphome` | virtual topology forced; defaults held / held / value (`_ENTITY_DEFAULTS`, `fixed_write_types`); the "safe start" tick required (`ESPHOME_SAFE_START`) | none | a warning when an ESPHome sensor never repeats in 6 h (`_check_repeats`) | 11 texts |
| `ems_esp` | virtual; defaults expiring / unknown / timeout; topic base | none | listens to `<base>/boiler_data` and `boiler_data_dhw` (`EMS_ESP_TOPICS`) | "off" is setpoint 0 without a switch (`EMS_ESP_OFF_SETPOINT`): the only exception to "no off as a low setpoint" (`off_as_low_setpoint_allowed`) |
| `relay` | its own form; electric power field | none | — | modes on/off and monitor |
| `boiler_module` | as another entity | none | — | class read-only unless full control is chosen |
| `other_entity`, `read_only` | — | none | — | read only: monitoring, no path |

**Cloud.** Any entity whose integration declares a cloud `iot_class` is monitoring only
(`transport/entities.py`). This is already generic and stays in code.

**Hot water** (I14.20, I14.21). Nothing is written through a connection. "Heat now" writes only the
user's own setpoint entity by its domain (`heat_now.py`), with limits in code (5 runs a day, 3 return
tries). Only the suggestions differ per connection.

**Units** (I14.13). Everything inside is °C. The gateway routes always send °C. The entity route
converts to the entity's unit; an entity without a unit is refused when Home Assistant runs in °F.

### 1.3 Size (at `dab848d`)

| Connection | Code (lines) | Test files naming it | J4 scenarios |
|---|---|---|---|
| `opentherm_gw` | ≈ 140 writer, ≈ 120 form and suggestions, plus readings | 25 | ≈ 59 on the gateway instance, 2 stand-alone |
| `otgw_mqtt` | ≈ 120 writer, ≈ 90 suggestions, 123 `mqtt_reports.py` (shared) | 8 | 0 |
| `esphome` | ≈ 40 (defaults, tick, repeat warning) | 4 | 0 |
| `ems_esp` | ≈ 50 (defaults, off as 0, topics) | 5 | 0 |
| `relay` | 107 writer, its form and `core/relay` | 30 | 18 (`devenv/j4/paths.py`) |
| `other_entity` (entity path) | 284 writer, shared | 4 | 10 (`devenv/j4/paths.py`) |
| `boiler_module`, `read_only` | ≈ 10 each | 3 each | 0 |

The main test files: `tests/integration/test_writers.py` (57 tests), `test_transport.py`,
`tests/test_control_config.py` (111 tests), `test_config_flow.py`, `test_control.py`. J4 has 89
scenarios in all.

### 1.4 How the first plan's steps map here

| First plan | Here | What changed |
|---|---|---|
| — | T1 | new: the testers' survey (deferred) |
| — | T2 | new: today's behaviour recorded before anything moves |
| T1 format and check | T3 | the cards in `device-connections.md` are behind the code and are brought up to it first: the gateway's suggestions by unique ID, the MQTT suggestions (I14.6), the counters (I14.14), the hot-water fields and "climate last" (I14.20), the restart indicator (I14.5), the ESPHome repeat warning, the EMS-ESP off-setpoint exception. `unknown_values` there lists a value, but the code uses a per-signal flag and a special outdoor rule: a mechanism, not a value |
| T2 what a connection can do | T4 | entries stored before the connection question have no `connection` (only `connection_suggested_by`) and keep today's mapping |
| T3 forms | T5 | takes the suggestions too (I14.6, I14.20), not only defaults and confirmations |
| T4 setpoint and heating off | T6 | — |
| T5 writing | T7 | the legacy cap release (I13.7, I14.3) stays out of templates |
| T6 readings | T8 | adds the repeat warning, the fault-indication gate and the gateway outdoor rule |
| T7 tests | T3 (the cards' test), T9 (the simulator) | the simulator emulates today only an `opentherm_gw` gateway, a relay and generic entities (`devenv/config/*.yaml`, `sim/custom_components/boiler_sim`) |
| T8 DIYLess | T10 | DIYLess's own ESPHome configuration drives `t_set` from a PID climate on the ESP, with the `t_set` number commented out (`research/diy/diyless/esphome-opentherm-thermostat/diyless-thermostat.yaml`). "A file only" holds only for DIYLess with its `t_set` number exposed and no PID on the ESP |
| T9 whole J4 | T12 | a J4 run is started only by the user (the rule of 2026-11-27) |

Also new: the names in the files are translation keys, so the key-parity test covers them.

## 2. What a template must express

A field selects a mechanism or gives it a number. A new mechanism needs code and tests. Values are
in °C (`_c`) and seconds (`_s`); the forms show them in Home Assistant's unit (I14.13). Texts are
translation keys, never text.

**Top level:** `schema_version`, `id`, `name_key` (a translation key), `protocol`.

**`behaviour`** (safety depends on it)

| Field | Values | Selects | Replaces |
|---|---|---|---|
| `topologies` | gateway_standalone, gateway_with_thermostat, virtual | which topologies the form offers and the check accepts | `VIRTUAL_CONNECTIONS`, `PATH_TOPOLOGIES` |
| `setpoint.write_type`, `setpoint.fixed` | expiring, held, unknown; true/false | the guard's write type; whether the form lets the user change it | `_ENTITY_DEFAULTS`, `fixed_write_types` |
| `setpoint.repeat_every_s`, `expires_after_s` | numbers | the repeat timer | `KEEPALIVE_S` |
| `setpoint.min_c`, `setpoint.zero_releases` | a number; a bool | the refusal of 0 < v < min, and 0 as the release | `OTGW_MIN_SETPOINT` |
| `ch.write_type`, `ch.off_method`, `ch.off_setpoint_c` | as the cards; off: switch, gateway_flag, setpoint, relay | how "off" is written | `_off_setpoint`, `fixed_off`, `EMS_ESP_OFF_SETPOINT` |
| `ch.falls_back_s` | a number | lets the code rule allow off as a low setpoint (only with an expiring setpoint) | `off_as_low_setpoint_allowed` |
| `hand_back.method`, `value`, `timeout_s` | value, timeout, switch, gateway_release, relay_rest | the hand-back writer | `HandBack`, the gateway writers' hand-back |
| `hand_back.confirmed_by` | separate_read_back, entity_read_back, relay_state, none | which target confirms, and whether the thermostat's request counts | the `OTGW_PATHS` branches in `control.py`, `RELEASE_JUDGED_BY` |
| `on_ha_stop.effect`, `within_s` | as the cards | the texts and the hand-back effect | `HandBackEffect` |
| `safety.must_confirm`, `known_limits` | key names | ticks in the form; translated warnings | `ESPHOME_SAFE_START` |
| `dhw.write` | none (the only value) | nothing; the check refuses any other | — |
| `dhw.active_source`, `enable_kept_by`, `flow_during_draw`, `signals` | as the cards | which hot-water fields the form shows | I14.20's field list |
| `dhw.setpoint_control_stored` | gateway_eeprom, device, unknown | a translated warning beside "heat now"; its limits stay in code | — |
| `fault_details.needs_indication` | a bool | the fault-indication gate | the gate in `transport/entities.py` |

**`access`** (one route each)

| Field | Values | Selects | Replaces |
|---|---|---|---|
| `id` | the stored connection text | the route; no migration | `Connection` |
| `integration`, `link`, `verified` | as the cards | the cloud check, texts | — |
| `boiler_class` | flow_setpoint, on_off, read_only, by_mode | the class | `boiler_class_for` |
| `control_modes` | full, on_off, monitor | the modes offered | `CONNECTION_MODES` |
| `setup_fields` | gateway_id, mqtt_top, mqtt_node, ems_esp_base … | the interface form | `TOPIC_KEYS`, `interface_fields` |
| `transport.type` | service, mqtt, entity, relay, none | the writer class | `CONNECTION_PATH`, `make_writer` |
| `transport.domain`, `setpoint_command`, `ch_command`, `command_topic`, `payloads` | text | the command names and payload formats | constants in the gateway writers |
| `transport.reachable_by` | read_back, none | "write failed while the gateway is offline" | `_require_connected` |
| `gateway_source` | platform, same_device, none | how the gateway's own entities are told | `gateway_signals` |
| `readings.report_mode`, `report_every_s`, `heartbeat_s` | as the cards | freshness | the inputs of `core/freshness.py` |
| `readings.listen` | signal: topic, or "*" | the report-time topics | `OTGW_TOPICS`, `EMS_ESP_TOPICS` |
| `readings.zero_rule` | gateway, none | the gateway zero rule and outdoor rule | `zero_is_unknown`, `GatewayOutdoor` |
| `readings.repeat_warning` | {platform, after_s} | the "never repeats" warning | `_check_repeats` |
| `suggest.by`, `suggest.keys`, `suggest.last_domains` | registry_unique_id, mqtt_topic, none; field: key | the suggestion finder | `GATEWAY_SIGNALS`, `OTGW_MQTT_SIGNALS`, `_SUGGESTED_LAST` |
| `texts.hint`, `texts.freshness` | translation keys | the step's hint | `SIGNAL_HINT`, `FRESHNESS_NOTE` |

**The rules the check applies, in code:**

- write types only expiring or held;
- a timeout hand-back needs an expiring setpoint;
- off as a low setpoint only with `falls_back_s` and an expiring setpoint;
- a `gateway_flag` off needs a `gateway_release` hand-back and blocks on/off terminals;
- `dhw.write` is `none`;
- `link: cloud`, or a cloud `iot_class`, means monitoring only;
- water limits and guards are not fields;
- a stored `write_path` that does not match the route's `transport.type` leaves the entry at
  monitoring.

## 3. Entities first

The route "an entity the user picks, plus a template" is the default for any device that is not
known. A known device gets its own template, so the form can fill defaults and suggestions.

| Connection | Entity + template | Condition | The user gains / loses | Migration |
|---|---|---|---|---|
| `esphome`, `ems_esp`, `boiler_module`, `other_entity`, `read_only` | **now**: they already write through entities | — | nothing visible; the same forms | none |
| `relay` | already entity-based; its rest state and timers stay a mechanism | — | nothing | none |
| `opentherm_gw` | **possible later**: the number `control_setpoint_override` and the switch `central_heating_1_override`, with `gateway_release` kept | the oldest supported Home Assistant must be 2026.11.0 or later (today 2026.10.4, `hacs.json`) | gains: no gateway ID. Loses: the number is hidden by default and must be enabled; it is `assumed_state`; the switch's "off" is the same sticky `CH=0`; the hand-back stays a gateway mechanism, so little code goes | none, if it is a second route; moving stored entries would need a migration: not advised |
| `otgw_mqtt` | **no** | only if the firmware adds writable `CS` and `CH` entities | a user's hand-made MQTT entities would be "another entity" and lose the gateway hand-back | — |

Checked over the network on 2026-11-30:

- Home Assistant core 2026.10.4 has no `opentherm_gw/number.py`. 2026.11.0 has it: two numbers,
  0–90 °C, step 0.1, disabled by default, `assumed_state`, 0 shown as unknown.
- `opentherm_gw/switch.py` at 2026.10.4 has `central_heating_1_override` and `_2`; on and off are
  `set_ch_enable_bit(1/0)`.
- The OTGW firmware v1.7.5's discovery (`research/diy/otgw-firmware/v1.7.5/MQTTstuff.ino`) has two
  climates ("Thermostat" sends `TT=`, "DHW Control" sends `SW=`), one number (the outside
  temperature override), a "reset gateway" button and eight GPIO/LED selects. Nothing writes `CS`
  or `CH`.

## 4. Steps

One pull request each, one open at a time. Each ends with its "J4 impact". In T3–T8 the record of T2
must not change: the same calls, the same options. If it does, work stops and the owner is asked. A
J4 run is started only by the user.

| Step | What | Tests and proof | J4 |
|---|---|---|---|
| **T1 🔒** — deferred: no testers yet | Ask the testers which connection, topology and Home Assistant version they use. Claude drafts the text; the owner publishes it or consents. Starts once there are testers; holds nothing up | — | none |
| **T2** ✅ | Record today's behaviour, with no code change, once the one OTGW topic list is merged. For each connection × topology × mode: the modes, class, path, form fields, defaults, suggestions (a fake registry and fake MQTT debug data), and every call a writer makes for a setpoint, heating on and off, the repeat and the hand-back (domain, service, data; topic, payload; entity, value) | a golden file in `tests/`; it must pass unchanged in T3–T8 | none: in-process only |
| **T3 🔒** ✅ | The format, the loader, the check and the eight files, not yet used. Loaded once at setup in an executor, with Home Assistant's own `yaml` and `voluptuous` (no new package). The cards in `device-connections.md` brought up to the code, in English and Polish, and a test keeps them equal to the files. **Stop S1:** the owner approves the folder (new, outside the agreed layout) and the format, on real files | the files equal today's tables; every check rule has a refused file; a broken file gives monitoring and a repair issue | none |
| **T4** ✅ | What a connection can do, from the file: modes, class, topologies, write path. Entries without `connection` keep today's mapping. Moved: `CONNECTION_MODES`, `CONNECTION_PATH`, `VIRTUAL_CONNECTIONS` and `boiler_class_for`'s table are gone, read from the files at each run's start (setup, forms, migration); `PATH_TOPOLOGIES` stays, the write paths' own rule and the mapping for entries without a connection; a route no checked file gives monitors only (`device_file_not_checked`) | T2 unchanged | none |
| **T5** ✅ | Forms and suggestions from the file: setup fields, defaults, fixed write types, ticks, hint keys, both suggestion finders. The OTGW topics as one list. Moved: `TOPIC_KEYS`, `_ENTITY_DEFAULTS`, the ESPHome checks, `SIGNAL_HINT`, `GATEWAY_SIGNALS`, `OTGW_MQTT_SIGNALS` and `_SUGGESTED_LAST` are gone, read from the file (`ConnectionForm`) at each run's read; the finders' mechanisms stay in code; the suggestions read the file's `readings.listen`, which `OTGW_TOPICS` equals until T8; `_PATH_SETUP_FIELDS` stays, the write path's own fields for entries without a connection; a route no checked file gives asks none of its fields and suggests nothing | T2 unchanged; the options flow's tests unchanged | none: the J4 setup uses the forms, so a deploy that sets up passes |
| **T6** ✅ | Safety parameters from the file: the off method and value, `falls_back_s`, `min_c`, the hand-back method and its confirmation. The code's rules refuse a file that breaks them. Moved: `EMS_ESP_OFF_SETPOINT` and the EMS-ESP checks in `_off_setpoint`, `off_as_low_setpoint_allowed` and `fixed_off` are gone, read from the file (`ConnectionSafety`); the `OTGW_PATHS` branches in `control.py` read what confirms and how the boiler is handed back; `RELEASE_JUDGED_BY` is keyed by what confirms; `PATH_SAFETY`, the write paths' own, stands in for entries without a connection, a route no checked file gives and a path left from another connection; `OTGW_MIN_SETPOINT` stays the gateway writers' floor; new rules: each mechanism only with its writer, the release with `zero_releases`, a read-back for a route that controls, `min_c` at most 10 °C; a cleared timeout field stays the code's 60 s | T2 unchanged; one refused file per rule | none |
| **T7** ✅ | Writing from the file: service names, topics, payloads. The five writer mechanisms stay as they are. The cap release stays as it is. Moved: the gateway writers' domain and command names, the MQTT command topic and payloads, `reachable_by`, the gateways' write types and each value's repeat are read from the file (`ConnectionWriting`); `PATH_WRITING`, the write paths' own (`OTGW_SERVICES`, `KEEPALIVE_S`, `OTGW_CH_REFRESH_S`), stands in where `PATH_SAFETY` does; a value written as another type than the file gives keeps the code's repeat; `expires_after_s` is used by the check only — the guards still take two repeats as the lapse, never later than the file's; the data each call carries and the release's `0` stay in code; new rules: a held repeat at most 5 minutes, a gateway's own types with `CH=` repeated with `CS`, `reachable_by: read_back` on every gateway route and no other, the writer's setup fields (`gateway_id`; `mqtt_top`, `mqtt_node`), a command topic naming only those and `{command}`, payloads to a tenth of a kelvin with on and off apart | T2 unchanged; `test_writers.py` unchanged; one refused file per rule | **yes:** the gateway's B1, B2, B4, C3, C4, C5, L1; the stand-alone S1, S2; the entity's N1, N8; the relay none |
| **T8** ✅ | Readings from the file: listen topics, report rhythm, zero rule, gateway source, repeat warning, fault gate. Moved: the topics heard for report times (`readings.listen` under `listen_prefix`), how the gateway's MQTT entities are told (`gateway_source: same_device`), the zero and outdoor rule (`zero_rule`), the fault gate (`needs_indication`) and the repeat warning's platform and wait are read from the file (`ConnectionReadings`); `otgw_topics` and `ems_esp_topics` are gone; `CONNECTION_READINGS`, the code's own by connection (`OTGW_TOPICS`, `EMS_ESP_TOPICS`, ESPHome's six hours), stands in where no checked file gives the connection, and `PATH_READINGS` keeps a stored OTGW-MQTT path telling the gateway's entities by device; an `opentherm_gw` entity stays the gateway's on every connection (the code's rule: a file says it per route only); the report rhythm has no reader — freshness learns it — and is only checked; new rules: a gateway source only on a gateway route, the one its writer reads by; the zero rule and the fault gate exactly with it; listening only through MQTT, without wildcards, to every signal suggested, under a prefix of stored topics; a rhythm at most half the freshness cap; the warning for its route's own platform, one with a text, never sooner than the text | T2 unchanged; the freshness and alarm tests unchanged; one refused file per rule | **yes:** the gateway's F1, F2 (the boiler's own fault, through the fault gate's path). No scenario maps the gateway's own pressure, outdoor or fault flags, or uses MQTT or ESPHome: the zero and outdoor rules, the gate itself, the topics and the warning are proved in-process |
| **S2 🔒** ✅ | The owner decides T11 (risks 6 and 7), with T1's answers if it has run | — | — |
| **T9** ✅ | The simulator takes a behaviour from a template for its entity instance: a setpoint that lapses after 60 s (like EMS-ESP), one held until a reboot (like ESPHome), off as setpoint 0. Built: the simulator reads the plugin's own file, checked by the plugin's rules (`device:` in its configuration, `set_device` in place); N9 (EMS-ESP) and N10 (ESPHome) are modes of the entity instance, each set up through the forms and putting the base back | the simulator's tests in `tests/sim/` | yes: new scenarios for the lapsing and held entities |
| **T10** ✅ | The proof: DIYLess on ESPHome (its `t_set` number exposed, no PID on the ESP) added as a file and its translated name, with no Python change. Built: the routes are the checked files' ids — the form offers them, an entry stores any route's id, and one no checked file gives monitors only (T4's blocker, the hand-back through the path the boiler was taken with); `Connection` keeps only the ids the code names (entries before the question, the code's own readings, the relay's forms, read only), `boiler_module` is known by its file alone. The proof is a test-only device file (`tests/integration/test_device_file_alone.py`), not a shipped DIYLess file: a DIYLess on ESPHome is the `esphome` route already (the owner, 2026-12-05) | T2's record unchanged; the test's file offered, stored and run, then monitoring only without it | none: in-process; T9's held behaviour covers it |
| **T11** ✅ | Only if S2 says so: the `opentherm_gw` entity route, or `boiler_module` and `other_entity` merged. Built (S2: the merge only): the form offers `other_entity` alone, its file and class (`flow_setpoint`) unchanged — with monitoring only the class acts on nothing, and full control gives `flow_setpoint` on both; its name in the form names the Wi-Fi module and the maker's integration. `boiler_module.yaml` stays as the alias's own file: a stored `boiler_module` keeps its id and runs from it as before, its class `by_mode` included; the code names it as another name (`ROUTE_ALIASES`), the first panel shows it as `other_entity`, and chosen again it stays stored. No migration | T2's record: the connection selector no longer lists `boiler_module`; the `boiler_module` walks start from an entry that stored it, so only their first panel differs (shown and answered as `other_entity`); every other entry unchanged | none: no J4 scenario stores `boiler_module`; the in-process tests and T2's record cover it |
| **T12 🔒** | The whole J4, started by the user, and the owner's decision before a release | — | full |

## 5. Risks and decisions

1. **The move touches the code that writes to the boiler.** A slip means a cold house. Agreed: T2's
   record first; small steps; J4 after T7 and T8.
2. **ESPHome, EMS-ESP and the OTGW firmware over MQTT have no J4 today.** Their "same calls" proof is
   in-process only. Agreed: T9 before the final J4; they stay `verified: documents`.
3. **Names and hints must stay translation keys.** So "a file only" means "no Python change": a new
   device also needs its name in `translations/`. Agreed.
4. **The two OTGW topic lists differed** (`flue_gas` only in the listen list; hot water and the
   counters only in the suggestions). Settled by the separate fix (decision 4 of 2026-11-30).
5. **The legacy cap release** (≈ 350 lines). Agreed: it stays out of the templates and goes at 0.3,
   outside this plan, after a beta in which no entry still owes a release.
6. **`opentherm_gw` by entities.** Proposed: no migration; keep the services; think again only if
   Home Assistant deprecates them or the oldest supported version passes 2026.11. Decided at S2:
   the services stay; revisit when Home Assistant announces their deprecation (2026-12-05).
7. **Fewer choices in the form.** `boiler_module` and `other_entity` differ only in the class's
   default. Proposed: merge them after T8, keeping `boiler_module` readable as another name for the
   same route. Decided at S2: merged, at T11 (2026-12-05).
8. **Routes nobody uses.** Agreed: keep all eight; after T8 a route costs a file, not code.
9. **No usage data.** T1 waits for testers (decision 2 of 2026-11-30); nothing else waits for it.
10. **Folder and format.** Proposed: `device_templates/` in the plugin, one YAML file per device.
    Decided at S1: approved, seven files for eight routes (2026-12-04).

## 6. Rough size

Estimated from earlier steps of a similar kind.

| Step | Size (lines) | Like |
|---|---|---|
| T1 | text only | — |
| T2 | ≈ 800–1200 test lines | I6.5 |
| T3 | ≈ 1200–1600 (loader, check, 8 files, cards in two languages) | I6.1 and the connections document (303 +) |
| T4 | ≈ 400–700 changed | I6.2 |
| T5 | ≈ 900–1300 changed | I8.4b |
| T6 | ≈ 400–700 | I6.2 |
| T7 | ≈ 600–1000, plus a J4 run | I6.6a |
| T8 | ≈ 400–700 | I6.5 |
| T9 | ≈ 500–900 (the simulator, an instance's setup, scenarios) | the simulator's room window (145 +), J4's setup (507 +) |
| T10 | ≈ 100–200 | the OTGW-MQTT gateway signals (206 +) |
| T11 | ≈ 600–900, if chosen | I14.6 and a writer |
| T12 | a J4 run and its report | — |

About 6,000–9,000 changed lines in all: 9 pull requests (10 with T11), plus T1's text once there
are testers and T12's run. J4 runs after T7, T8 and T9, each started by the user, before the full
one.
