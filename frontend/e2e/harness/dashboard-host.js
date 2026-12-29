// The VTherm Dashboard's own frontend on the page's sample (docs/en/development/plans/
// plan-u-dashboard-ui.md, U6), for the browser tests only (frontend/e2e/). The preview page
// (frontend/preview/index.html?dashboard=1) builds its sample `hass` and hands it here; this adds
// what the dashboard reads and the page does not: VT's central configuration and two thermostats
// with their states, Home Assistant's registries, the dashboard's own commands, and the plugin's
// commands the page never sends (`alarms`, `zone`, `settings`), answered from what the real
// commands answer (frontend/e2e/fixtures/). Home Assistant's own elements are stood in for first
// (ha-stand-ins.js), so the dashboard and the plugin draw as they do in Home Assistant. It then
// loads the dashboard's module from the unpacked release and mounts its panel as Home Assistant's
// `panel_custom` does: an element given `hass`, `narrow`, `route` and `panel`.
//
// Generic sample values only — no real installation. A command nobody answers here is refused as
// Home Assistant refuses it, and listed in `window.harness.unknown` for the tests to report.

import { defineStandIns } from "./ha-stand-ins.js";

const DASHBOARD_MODULE = "/vtherm_dashboard_static/vtherm-dashboard.js";
const VT = "versatile_thermostat";
const PLUGIN = "vtherm_smart_boiler";

// The page's own commands, answered by the sample as the page is.
const SAMPLE_COMMANDS = new Set([
  `${PLUGIN}/installation`,
  `${PLUGIN}/curve`,
  `${PLUGIN}/curve/save`,
  `${PLUGIN}/days`,
  `${PLUGIN}/burns`,
  `${PLUGIN}/hot_water`,
  `${PLUGIN}/hot_water_request`,
  `${PLUGIN}/hot_water_request/start`,
  `${PLUGIN}/journal`,
  "history/history_during_period",
]);

/** VT's central configuration and two thermostats, by their config entries; each thermostat one
 * of the plugin's rooms (the sample's first two). */
const CENTRAL = { id: "vt_central", device: "device_vt_central", name: "Central configuration" };
const THERMOSTATS = [
  { id: "vt_living_room", device: "device_vt_living_room", climate: "climate.living_room", name: "Living room", area: "living_room", type: "over_switch", switch: "switch.living_room_heater", temperature: 20.6, target: 21, action: "heating", power: 64 },
  { id: "vt_bedroom", device: "device_vt_bedroom", climate: "climate.bedroom", name: "Bedroom", area: "bedroom", type: "over_switch", switch: "switch.bedroom_heater", temperature: 19.2, target: 19, action: "idle", power: 0 },
];

const state = (entity_id, value, attributes = {}) => ({
  entity_id,
  state: value,
  attributes,
  last_changed: new Date(Date.now() - 3600_000).toISOString(),
  last_updated: new Date(Date.now() - 60_000).toISOString(),
  context: { id: "", parent_id: null, user_id: null },
});

/** VT's states: the central mode, its central boiler with its two thresholds, each thermostat's
 * climate and switch. Shaped as VT 10.x publishes them. */
function vtStates() {
  const states = [
    state("select.central_mode", "Auto", { options: ["Auto", "Stopped", "Heat only", "Cool only", "Frost protection"], friendly_name: "Central mode" }),
    state("binary_sensor.central_boiler", "on", {
      friendly_name: "Central boiler",
      device_class: "running",
      is_central_boiler_ready: true,
      central_boiler_manager: {
        activation_scheduled: false,
        delayed_activation_sec: 0,
        nb_active_device_for_boiler_threshold: 1,
        total_power_active_for_boiler_threshold: 4,
      },
    }),
    state("number.boiler_activation_threshold", "1", { min: 0, max: 9, step: 1, mode: "box", friendly_name: "Boiler activation threshold" }),
    state("number.boiler_power_activation_threshold", "4.0", { min: 0, max: 10000, step: 0.1, unit_of_measurement: "kW", mode: "box", friendly_name: "Boiler power activation threshold" }),
    state("sensor.nb_device_active_for_boiler", "1", { friendly_name: "Active devices for boiler", active_device_ids: [THERMOSTATS[0].switch] }),
    state("sensor.total_power_active_for_boiler", "1.3", { unit_of_measurement: "kW", friendly_name: "Total power active for boiler" }),
  ];
  for (const t of THERMOSTATS) {
    states.push(
      state(t.climate, "heat", {
        friendly_name: t.name,
        hvac_modes: ["heat", "off"],
        hvac_action: t.action,
        current_temperature: t.temperature,
        temperature: t.target,
        min_temp: 7,
        max_temp: 35,
        target_temp_step: 0.1,
        preset_modes: ["none", "frost", "eco", "comfort", "boost"],
        preset_mode: "comfort",
        supported_features: 401,
        power_percent: t.power,
        is_device_active: t.action === "heating",
        is_used_by_central_boiler: true,
        specific_states: { is_on: true, messages: [], device_actives: t.action === "heating" ? [t.switch] : [] },
      }),
      state(t.switch, t.action === "heating" ? "on" : "off", { friendly_name: `${t.name} heater` }),
      state(`sensor.${t.climate.split(".")[1]}_energy`, "12.4", { unit_of_measurement: "kWh", device_class: "energy", friendly_name: `${t.name} energy` }),
    );
  }
  return Object.fromEntries(states.map((s) => [s.entity_id, s]));
}

/** W57: the plugin's sample entity of the curve's water now (its registry entry carries the
 * translation key `curve_water_now`; the page's sample installation names none), absent with `?nocurve=1`. */
const CURVE_WATER_NOW = "sensor.sample_curve_water_now";
const hasCurveSensor = () => !new URLSearchParams(window.location.search).get("nocurve");

/** Home Assistant's registries as the frontend holds them (`hass.entities`, `hass.devices`,
 * `hass.areas`, `hass.floors`): VT's devices named by their config entry, and the plugin's
 * entities under its own platform, on its own device. */
function registries(pluginEntities) {
  const devices = {
    [CENTRAL.device]: { id: CENTRAL.device, name: CENTRAL.name, identifiers: [[VT, CENTRAL.id]], area_id: null, manufacturer: "JMCOLLIN", model: "Versatile Thermostat", config_entries: [CENTRAL.id] },
    device_smart_boiler: { id: "device_smart_boiler", name: "Boiler", identifiers: [[PLUGIN, "sample"]], area_id: null, manufacturer: "Smart Boiler", model: "Smart Boiler", config_entries: ["sample"] },
  };
  const entities = {};
  const add = (entity_id, device_id, platform, extra = {}) => {
    entities[entity_id] = { entity_id, device_id, platform, labels: [], area_id: null, ...extra };
  };
  add("select.central_mode", CENTRAL.device, VT);
  add("binary_sensor.central_boiler", CENTRAL.device, VT, { translation_key: "central_boiler" });
  add("number.boiler_activation_threshold", CENTRAL.device, VT);
  add("number.boiler_power_activation_threshold", CENTRAL.device, VT);
  add("sensor.nb_device_active_for_boiler", CENTRAL.device, VT, { translation_key: "nb_device_active_boiler" });
  add("sensor.total_power_active_for_boiler", CENTRAL.device, VT, { translation_key: "total_power_active_boiler" });
  for (const t of THERMOSTATS) {
    devices[t.device] = { id: t.device, name: t.name, identifiers: [[VT, t.id]], area_id: t.area, manufacturer: "JMCOLLIN", model: "Versatile Thermostat", config_entries: [t.id] };
    add(t.climate, t.device, VT);
    add(`sensor.${t.climate.split(".")[1]}_energy`, t.device, VT, { translation_key: "energy" });
    add(t.switch, null, "demo", { area_id: t.area });
  }
  for (const entity_id of pluginEntities) add(entity_id, "device_smart_boiler", PLUGIN);
  // W57: the plugin's sensor of the curve's water now, by its translation key — the curve's widget
  // shows only where it is there (`?nocurve=1`: a house where control does not set the water).
  if (hasCurveSensor()) add(CURVE_WATER_NOW, "device_smart_boiler", PLUGIN, { translation_key: "curve_water_now" });
  const areas = Object.fromEntries(
    THERMOSTATS.map((t) => [t.area, { area_id: t.area, name: t.name, floor_id: "ground_floor", icon: null, picture: null, aliases: [], labels: [] }]),
  );
  const floors = { ground_floor: { floor_id: "ground_floor", name: "Ground floor", level: 0, icon: null, aliases: [] } };
  return { entities, devices, areas, floors };
}

/** The dashboard's own commands (its websocket_api.py), answered as they are for the entries
 * above: the plugin list from the tests' server, the thermostats, their configuration and
 * presets. */
function dashboardCommands(plugins) {
  const location = (t) => ({ device_id: t.device, climate_entity_id: t.climate, area_id: t.area, area_name: t.name, floor_name: "Ground floor", floor_level: 0 });
  const config = (id) => {
    if (id === CENTRAL.id) {
      return {
        id, name: CENTRAL.name, type: "central", version: 2, minor_version: 6, read_only: false, read_only_reason: null,
        values: {
          name: CENTRAL.name, thermostat_type: "thermostat_central_config", outdoor_temperature_sensor_entity_id: "sensor.outdoor",
          use_central_boiler_feature: true, central_boiler_activation_service: "input_boolean/turn_on/input_boolean.vt_boiler",
          central_boiler_deactivation_service: "input_boolean/turn_off/input_boolean.vt_boiler", central_boiler_activation_delay_sec: 0,
          tpi_coef_int: 0.6, tpi_coef_ext: 0.01, minimal_activation_delay: 10, minimal_deactivation_delay: 0,
        },
      };
    }
    const t = THERMOSTATS.find((found) => found.id === id);
    if (!t) return undefined;
    return {
      id, name: t.name, type: t.type, version: 2, minor_version: 6, read_only: false, read_only_reason: null,
      values: {
        name: t.name, thermostat_type: `thermostat_${t.type}`, temperature_sensor_entity_id: `sensor.${t.area}_temperature`,
        cycle_min: 5, underlying_entity_ids: [t.switch], proportional_function: "tpi", use_main_central_config: true,
        use_tpi_central_config: true, use_presets_central_config: true, is_used_by_central_boiler: true,
      },
    };
  };
  return {
    "vtherm_dashboard/get_ui_plugins": () => plugins,
    "vtherm_dashboard/get_thermostats": () => ({
      thermostats: THERMOSTATS.map((t) => ({ id: t.id, name: t.name, type: t.type, read_only: false, ...location(t) })),
      has_central_config: true,
      central_config_id: CENTRAL.id,
      supported_config_version: [2, 6],
      supported_vtherm_versions: ">=13.0,<14.0",
    }),
    "vtherm_dashboard/get_config": (message) => config(message.entry_id) ?? refuse("not_found", "No Versatile Thermostat configuration has this identifier"),
    "vtherm_dashboard/get_central_config": () => config(CENTRAL.id),
    "vtherm_dashboard/get_presets": () => ({ presets: [] }),
  };
}

/** The plugin's commands the page never sends — `settings`, `alarms`, `zone` — answered as the
 * real commands answer them for a generic running entry (frontend/e2e/fixtures/, written and
 * checked by tests/integration/test_e2e_fixtures.py): the settings' texts filled from the
 * options flow's placeholders, only the items and fields it shows; an alarm the plugin raised.
 * Each answer's times moved by as much as this clock is past the one it was asked at. A command
 * with no fixture is left unanswered, and listed. */
function pluginCommands(harness) {
  const kept = new Map();
  const fixture = (name) => {
    if (!kept.has(name)) {
      kept.set(
        name,
        fetch(`/e2e/fixtures/${name}.json`).then((response) => (response.ok ? response.json() : undefined)),
      );
    }
    return kept.get(name);
  };
  const answer = async (name, type) => {
    const found = await fixture(name);
    if (found === undefined) {
      harness.unknown.push(`${type} (no fixture ${name}.json)`);
      return refuse("unknown_command", `No fixture for ${type}: ${name}`);
    }
    harness.fixtures.push(name);
    return structuredClone(found);
  };
  const later = (found) => Date.now() / 1000 - found.asked_at;
  return {
    // W29.4: the "interface" card's command. The sample follows no restart indicator, so the
    // group is `null` and the card draws nothing; the command is answered, not listed unknown.
    [`${PLUGIN}/gateway`]: async () => ({ at: Date.now() / 1000, gateway: null, ignition: null }),
    [`${PLUGIN}/settings`]: async (message, lang) => {
      const language = String(message.language ?? lang);
      // Without a level, the stored one's answer — as the test checks the command answers.
      const level = message.level ?? (await fixture(`settings-${language}-simple`))?.answer?.stored_level ?? "simple";
      return (await answer(`settings-${language}-${level}`, message.type)).answer;
    },
    [`${PLUGIN}/alarms`]: async (message) => {
      const found = await answer("alarms", message.type);
      const shift = later(found);
      for (const alarm of found.answer.alarms) if (typeof alarm.since === "number") alarm.since += shift;
      return found.answer;
    },
    // W32 step 11: `?waters=<case>` runs the house with water by callers (waters.js); the answers
    // of the thermostats in it are the fixtures `zone-waters_<case>-<thermostat>.json`, written
    // from the real command (tests/integration/test_e2e_fixtures_waters.py). A case with none —
    // one the room card is not run in — is left unanswered, and listed.
    [`${PLUGIN}/zone`]: async (message) => {
      const house = new URLSearchParams(location.search).get("waters");
      const name = house ? `zone-waters_${house}-${message.vt_entry_id}` : `zone-${message.vt_entry_id}`;
      return (await answer(name, message.type)).answer;
    },
  };
}

function refuse(code, message) {
  return Promise.reject({ code, message });
}

/** Mounts the dashboard's panel on the page's sample `hass`. */
export async function mount(given, { lang }) {
  // I27: where a test put the dense day into the page (../chart.mjs, `installChartDay`), the
  // sample answers the overview's history from it.
  const sample = window.e2eChartDay?.wrap(given) ?? given;
  // What the tests read: the commands asked, those nobody answers, how many await an answer, the
  // Home Assistant elements stood in for and the fixtures served.
  const harness = (window.harness = { unknown: [], asked: [], pending: 0, standIns: [], fixtures: [] });
  // Before anything draws: the dashboard and the plugin read once which are defined.
  harness.standIns = defineStandIns();
  const plugins = await (await fetch("/e2e/ui-plugins.json")).json();
  const installation = await sample.callWS({ type: `${PLUGIN}/installation` });
  const pluginEntities = Object.values(installation.entities).filter((id) => id in sample.states);
  const own = dashboardCommands(plugins);
  const plugin = pluginCommands(harness);
  const answer = async (message) => {
    const type = String(message.type);
    harness.asked.push(type);
    if (type in own) return own[type](message);
    if (type in plugin) return plugin[type](message, lang);
    if (SAMPLE_COMMANDS.has(type)) return sample.callWS(message);
    harness.unknown.push(type);
    return refuse("unknown_command", `Unknown command: ${type}`);
  };
  const callWS = async (message) => {
    harness.pending += 1;
    try {
      return await answer(message);
    } finally {
      harness.pending -= 1;
    }
  };
  const hass = {
    ...sample,
    ...registries(pluginEntities),
    states: {
      ...sample.states,
      ...vtStates(),
      ...(hasCurveSensor() ? { [CURVE_WATER_NOW]: state(CURVE_WATER_NOW, "48.5", { unit_of_measurement: "°C", friendly_name: "Curve water now" }) } : {}),
    },
    language: lang,
    locale: { language: lang, number_format: "language", time_format: "language", first_weekday: "language" },
    selectedLanguage: lang,
    config: { ...sample.config, state: "RUNNING", version: "2026.11.3", components: ["frontend", VT, "vtherm_dashboard", PLUGIN] },
    user: { id: "harness", name: "Harness", is_admin: sample.user.is_admin, is_owner: sample.user.is_admin },
    connection: { addEventListener() {}, removeEventListener() {} },
    callWS,
  };
  await import(`${DASHBOARD_MODULE}?v=${plugins.dashboard_version}`);
  const panel = document.createElement("vtherm-dashboard-panel");
  // As Home Assistant's frontend sizes its panels: narrow below 870 px.
  panel.narrow = window.innerWidth < 870;
  panel.route = { prefix: "/vtherm", path: location.pathname.slice("/vtherm".length) };
  panel.panel = { url_path: "vtherm", component_name: "custom", config: {} };
  document.body.append(panel);
  panel.hass = hass;
}
