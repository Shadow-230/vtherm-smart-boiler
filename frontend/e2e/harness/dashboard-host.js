// The VTherm Dashboard's own frontend on the page's sample (docs/en/development/plans/
// plan-dashboard-ui.md, U6), for the browser tests only (frontend/e2e/). The preview page
// (frontend/preview/index.html?dashboard=1) builds its sample `hass` and hands it here; this adds
// what the dashboard reads and the page does not: VT's central configuration and two thermostats
// with their states, Home Assistant's registries, the dashboard's own commands, and the plugin's
// commands the page never sends (`alarms`, `zone`, `settings`). It then loads the dashboard's
// module from the unpacked release and mounts its panel as Home Assistant's `panel_custom` does:
// an element given `hass`, `narrow`, `route` and `panel`.
//
// Generic sample values only — no real installation. A command nobody answers here is refused as
// Home Assistant refuses it, and listed in `window.harness.unknown` for the tests to report.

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
  `${PLUGIN}/heat_now`,
  `${PLUGIN}/heat_now/start`,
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
        id, name: CENTRAL.name, type: "central", version: 2, minor_version: 5, read_only: false, read_only_reason: null,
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
      id, name: t.name, type: t.type, version: 2, minor_version: 5, read_only: false, read_only_reason: null,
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
      supported_config_version: [2, 5],
      supported_vtherm_versions: ">=10.6.6,<13.0",
    }),
    "vtherm_dashboard/get_config": (message) => config(message.entry_id) ?? refuse("not_found", "No Versatile Thermostat configuration has this identifier"),
    "vtherm_dashboard/get_central_config": () => config(CENTRAL.id),
    "vtherm_dashboard/get_presets": () => ({ presets: [] }),
  };
}

/** The `alarms` command's answer (the plugin's websocket_api.py, `alarms_view`): the sample's
 * frequent starts as a warning, every check point read. */
function alarms(installation) {
  const check = (key, s, codes = [], value = null) => ({ key, state: s, codes, value });
  return {
    alarms: [
      {
        key: "alarm_frequent_starts",
        level: "warning",
        entity_id: installation.entities.alarm_frequent_starts ?? null,
        reason: null,
        finding: "vt_setup",
        limit: 3,
        since: Math.round(Date.now() / 1000) - 2 * 3600,
        why: null,
      },
    ],
    unknown: ["alarm_flue_gas_high"],
    checks: [
      check("link", "ok"),
      check("signals", "problem", ["pressure"]),
      check("boiler_fault", "not_set_up"),
      check("pressure", "ok", [], 1.6),
      check("control", "ok", ["heating"]),
      check("verdict", "problem", ["worth_a_look"]),
    ],
  };
}

/** The `zone` command's answer (`zone_view`) for a VT thermostat's config entry: its room, the
 * circuits that feed it as the sample's installation names them. */
function zone(installation, entryId) {
  const t = THERMOSTATS.find((found) => found.id === entryId);
  if (!t) return { role: "unknown", entity_id: null, calling: null, circuits: [], critical: null, deficit: null, window: null, on_purpose: false, children: [] };
  const circuits = installation.circuits
    .filter((circuit) => circuit.zones.some((z) => z.entity_id === t.climate))
    .map((circuit) => ({ id: circuit.id, name: circuit.name, critical: true }));
  return {
    role: "room",
    entity_id: t.climate,
    calling: t.action === "heating",
    circuits,
    critical: true,
    deficit: Math.round((t.target - t.temperature) * 10) / 10,
    window: "closed",
    on_purpose: false,
    children: [],
  };
}

/** The `settings` command's answer (the plugin's settings_ws.py): the settings' groups, each
 * field labelled and described by the plugin's own texts (translations/<lang>.json, the options'
 * steps), so their lengths are the real ones. */
function settings(texts, level) {
  const steps = texts.options.step;
  const SELECTORS = {
    connection: { select: { options: ["opentherm_gw", "esphome", "ems_esp", "relay"], translation_key: "connection" } },
    heat_source: { select: { options: ["gas_boiler"], translation_key: "heat_source" } },
    level: { select: { options: ["simple", "advanced"], translation_key: "level" } },
    sidebar_page: { boolean: {} },
    restore_defaults: { boolean: {} },
    control_on: { boolean: {} },
  };
  const VALUES = {
    level: { level, sidebar_page: true },
    connection: { connection: "opentherm_gw", heat_source: "gas_boiler" },
    heating: { flame: "binary_sensor.flame", flow: "sensor.flow", return: "sensor.return", modulation: "sensor.modulation" },
    hot_water: { dhw_active: "binary_sensor.dhw" },
    gas_power: { boiler_min_power: 3.5, boiler_max_power: 28 },
    mode: { control_on: true, control_mode: "curve" },
  };
  const selector = (step, name) =>
    SELECTORS[name] ??
    (/power|gas_at|minutes|_min$|_max$|below|above|limit/.test(name) ? { number: { min: 0, max: 100, step: 0.1, mode: "box" } } : { entity: {} });
  const form = (step) => {
    const data = steps[step]?.data ?? {};
    const descriptions = steps[step]?.data_description ?? {};
    return {
      step_id: step,
      title: steps[step]?.title ?? step,
      description: steps[step]?.description ?? "",
      fields: Object.keys(data).map((name) => ({
        name,
        label: data[name],
        helper: descriptions[name] ?? "",
        required: name === "connection" || name === "level",
        selector: selector(step, name),
      })),
      values: VALUES[step] ?? {},
      errors: {},
      error_texts: {},
      token: `token-${step}`,
    };
  };
  const item = (name, label, step, itemState = "ok", missing = 0) => ({ item: name, label, state: itemState, missing, forms: [form(step)] });
  const menu = steps.init?.menu_options ?? {};
  return {
    entry_id: "sample",
    title: "Boiler",
    running: true,
    level,
    stored_level: "simple",
    hidden_advanced: false,
    selectors: { "level.options.simple": "Simple", "level.options.advanced": "Advanced" },
    items: [
      item("level", menu.level ?? "General", "level"),
      item("connection", menu.connection ?? "Connection", "connection"),
      item("heating", menu.heating ?? "Heating", "heating", "missing", 1),
      item("hot_water", menu.hot_water ?? "Hot water", "hot_water"),
      item("gas_power", menu.gas_power ?? "Gas and power", "gas_power"),
      item("faults", menu.faults ?? "Faults", "faults"),
      item("mode", menu.mode ?? "Control mode", "mode"),
    ],
  };
}

function refuse(code, message) {
  return Promise.reject({ code, message });
}

/** Mounts the dashboard's panel on the page's sample `hass`. */
export async function mount(sample, { lang }) {
  // What the tests read: the commands asked, those nobody answers, and how many await an answer.
  const harness = (window.harness = { unknown: [], asked: [], pending: 0 });
  const plugins = await (await fetch("/e2e/ui-plugins.json")).json();
  const texts = await (await fetch(`/translations/${lang}.json`)).json();
  const installation = await sample.callWS({ type: `${PLUGIN}/installation` });
  const pluginEntities = Object.values(installation.entities).filter((id) => id in sample.states);
  const own = dashboardCommands(plugins);
  const answer = async (message) => {
    const type = String(message.type);
    harness.asked.push(type);
    if (type in own) return own[type](message);
    if (type === `${PLUGIN}/alarms`) return alarms(installation);
    if (type === `${PLUGIN}/zone`) return zone(installation, String(message.vt_entry_id));
    if (type === `${PLUGIN}/settings`) return settings(texts, String(message.level ?? "simple"));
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
    states: { ...sample.states, ...vtStates() },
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
