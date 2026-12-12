// What the overview shows now, from Home Assistant's entity states: the status with its reasons,
// the Control switch, and the tiles. A pure function: the component draws what it returns. A value
// whose entity is not picked in the settings is not shown; nothing is filled in. Nothing of VT is
// read (plan-0.2-i12.md, decision 6): the rooms calling are the plugin's own count, with a link to
// VT's own page for the rooms themselves.
import { circuitName } from "./circuit-name";
import { formatNumber, formatTemperature, numberOf } from "./format";
import { isMixing, mixingFor, mixingNow, mixingValues } from "./mixing";
import { attributeCelsius, entityCelsius, weatherCelsius } from "./units";
import type { HassEntity, Installation } from "./types";

export type Translate = (key: string, values?: Record<string, string>) => string;

export interface Tile {
  key: string;
  label: string;
  value: string;
  detail: string;
  /** A page of Home Assistant the tile leads to, in Home Assistant's settings: an administrator's. */
  link?: { path: string; text: string };
}

/** VT's own page in Home Assistant's settings, where its thermostats — the rooms — are. */
export const VT_PATH = "/config/integrations/integration/versatile_thermostat";

export interface StatusView {
  title: string;
  detail: string;
  /** "burning": the burner is lit (heating or hot water); "called": the boiler is called for
   * heat, the burner not lit right now (between burns); "off": neither. */
  heat: HeatState;
  /** The control state's own code ("heating", "idle", …), or "monitoring" without control. */
  code: string;
}

export type HeatState = "burning" | "called" | "off";

export interface ControlView {
  entityId: string;
  on: boolean;
  available: boolean;
}

export interface LiveView {
  status: StatusView;
  control: ControlView | null;
  tiles: Tile[];
}

export interface LiveInputs {
  installation: Installation;
  states: Record<string, HassEntity>;
  language: string;
  t: Translate;
  /** Home Assistant's own text for an entity's state, in its language. */
  stateText: (entity: HassEntity) => string;
  /** A control reason's text in the user's language; empty where it is not to be had. */
  reasonText?: (code: string) => string;
  /** A blocker's text in the user's language; empty where it is not to be had (I28). */
  blockerText?: (code: string) => string;
}

/** °C: natural gas's condensing return (the user guide's metric), only where an older plugin does
 * not give its heat source's own (plan-0.2-i22.md, I22.9). */
export const CONDENSING_BELOW = 55;
/** A return the page takes as a heat source's condensing return: the fuels' lie between 47 °C
 * (oil) and 55 °C (natural gas); outside this, the answer is not one. */
const CONDENSING_PLAUSIBLE: [number, number] = [30, 70];

/** I22.9: the return below which the heat source condenses, °C — the plugin's, by its fuel (LPG's
 * and oil's lower than natural gas's); natural gas's where an older plugin does not give it, or
 * gives no plausible temperature (wrong type, not finite, out of range). */
export function condensingReturn(installation: Installation): number {
  const value = installation.boiler?.condensing_return;
  const [low, high] = CONDENSING_PLAUSIBLE;
  return typeof value === "number" && Number.isFinite(value) && value >= low && value <= high ? value : CONDENSING_BELOW;
}

function state(inputs: LiveInputs, entityId: string | null | undefined): HassEntity | undefined {
  return entityId ? inputs.states[entityId] : undefined;
}

function signal(inputs: LiveInputs, name: string): HassEntity | undefined {
  return state(inputs, inputs.installation.signals[name]);
}

function plugin(inputs: LiveInputs, key: string): HassEntity | undefined {
  return state(inputs, inputs.installation.entities[key]);
}

/** The circuits the rooms calling are on, as the plugin names them ("Calling for heat"): the
 * circuits that take the water while the boiler heats. None where the plugin does not say. */
export function callingCircuits(inputs: LiveInputs): string[] {
  const calling = plugin(inputs, "demand_count")?.attributes.calling_circuits;
  return Array.isArray(calling) ? calling.filter((c): c is string => typeof c === "string") : [];
}

function flameOn(inputs: LiveInputs): boolean {
  return signal(inputs, "flame")?.state === "on";
}

// The control states that call the boiler for heat (``core.boiler_call``), where the plugin's
// "Heat call" sensor is not there to say it.
const CALLING_MODES = new Set(["heating", "fallback"]);

/** Whether the boiler is lit, called for heat between burns, or neither: the plugin's "Heat
 * call" says whether it is called, else the control state does. */
function heatState(inputs: LiveInputs, flame: boolean): HeatState {
  if (flame) return "burning";
  const called = plugin(inputs, "boiler_called");
  if (called && called.state !== "unavailable" && called.state !== "unknown") {
    return called.state === "on" ? "called" : "off";
  }
  const control = plugin(inputs, "control_state");
  return control && CALLING_MODES.has(control.state) ? "called" : "off";
}

/** Codes told in the user's language; where one has no text there, the text the plugin wrote in
 * Home Assistant's language (F20). */
function codesDetail(
  control: HassEntity,
  key: "reasons" | "blockers",
  text: ((code: string) => string) | undefined,
): string {
  const written = control.attributes[`${key}_text`];
  const fallback = typeof written === "string" ? written : "";
  const codes = control.attributes[key];
  if (!text || !Array.isArray(codes) || !codes.length) return fallback;
  const texts = codes.map((code) => text(String(code)));
  return texts.every(Boolean) ? texts.join(", ") : fallback;
}

/** Why control is as it is: while control may not run ("not allowed"), what blocks it — each
 * blocker named, so the page says what to fix (I28, the owner's decision of 2026-12-10); else
 * its reasons. */
function reasonsDetail(inputs: LiveInputs, control: HassEntity): string {
  if (control.state === "not_allowed") {
    const blockers = codesDetail(control, "blockers", inputs.blockerText);
    if (blockers) return blockers;
  }
  return codesDetail(control, "reasons", inputs.reasonText);
}

function statusView(inputs: LiveInputs): StatusView {
  const { t } = inputs;
  const flame = flameOn(inputs);
  const heat = heatState(inputs, flame);
  const control = plugin(inputs, "control_state");
  if (control && control.state !== "unavailable") {
    return {
      title: inputs.stateText(control),
      detail: reasonsDetail(inputs, control),
      heat,
      code: control.state,
    };
  }
  const flameEntity = signal(inputs, "flame");
  const detail = !flameEntity
    ? t("status.monitoring_detail")
    : flame
      ? t("status.burner_on")
      : t("status.burner_off");
  return { title: t("status.monitoring"), detail, heat, code: "monitoring" };
}

function controlView(inputs: LiveInputs): ControlView | null {
  const entityId = inputs.installation.entities.control;
  const entity = state(inputs, entityId);
  if (!entityId || !entity) return null;
  return { entityId, on: entity.state === "on", available: entity.state !== "unavailable" };
}

function tiles(inputs: LiveInputs): Tile[] {
  const { t, language, installation } = inputs;
  const out: Tile[] = [];

  const setpoint = plugin(inputs, "control_setpoint");
  if (setpoint) {
    // I14.13: the plugin's attributes are in Home Assistant's unit; compared in °C. A past moment
    // of the last 24 h holds the state as the recorder keeps it, without `requested` and
    // `read_back` (they change with every write): there the state, the setpoint the boiler
    // confirmed, is the water asked for, confirmed (I15.2).
    const recorded = !("requested" in setpoint.attributes);
    const requested = recorded ? entityCelsius(setpoint) : attributeCelsius(setpoint.attributes.requested);
    const readBack = attributeCelsius(setpoint.attributes.read_back);
    const confirmed =
      requested != null && (recorded || (readBack != null && Math.abs(requested - readBack) < 0.5));
    out.push({
      key: "water",
      label: t("tiles.water"),
      value: formatTemperature(requested, language),
      detail:
        requested == null
          ? t("tiles.water_none")
          : confirmed
            ? t("tiles.water_confirmed")
            : t("tiles.water_waiting"),
    });
  }

  const flow = signal(inputs, "flow");
  if (flow) {
    out.push({
      key: "flow",
      label: t("tiles.flow"),
      value: formatTemperature(entityCelsius(flow), language),
      detail: t("tiles.flow_detail"),
    });
  }

  const ret = signal(inputs, "return");
  if (ret) {
    const value = entityCelsius(ret);
    const below = condensingReturn(installation); // I22.9: the heat source's own
    const condenses = installation.boiler.condensing && value != null && value < below;
    out.push({
      key: "return",
      label: t("tiles.return"),
      value: formatTemperature(value, language),
      detail: condenses
        ? t("tiles.return_condensing", { value: formatTemperature(below, language, 0) })
        : t("tiles.return_detail"),
    });
  }

  const outdoor = signal(inputs, "outdoor");
  const weather = state(inputs, installation.weather);
  const weatherTemperature = weatherCelsius(weather);
  if (outdoor || weatherTemperature != null) {
    const sensor = entityCelsius(outdoor);
    out.push({
      key: "outdoor",
      label: t("tiles.outdoor"),
      value: formatTemperature(sensor ?? weatherTemperature, language),
      detail: sensor != null ? t("tiles.outdoor_sensor") : t("tiles.outdoor_weather"),
    });
  }

  const flame = signal(inputs, "flame");
  if (flame) {
    const lit = flame.state === "on";
    const modulation = numberOf(signal(inputs, "modulation")?.state);
    const hotWater = signal(inputs, "dhw_active")?.state === "on";
    out.push({
      key: "flame",
      label: t("tiles.flame"),
      value: lit ? t("tiles.flame_on") : t("tiles.flame_off"),
      detail:
        lit && hotWater
          ? t("tiles.flame_hot_water")
          : lit && modulation != null
            ? t("tiles.flame_modulation", { value: formatNumber(modulation, language, 0) })
            : "",
    });
  }

  // I29.4: each mixing circuit the plugin runs — its mixed water, then its setpoint and its
  // valve's state — read from its two sensors, so a moment of the day shows them as they were;
  // from Control state where the plugin names no sensors (an older one).
  out.push(...mixingTiles(inputs));

  // How many rooms call, as the plugin counts them — each room once, two thermostats a parent
  // drives being one room named by it (I14.8); the rooms themselves are VT's, on its page. While
  // VT has handed no room over, the tile says to reload VT once (I14.4, N23).
  const calling = plugin(inputs, "demand_count");
  const reload = installation.vt_reload_needed === true;
  if (calling || reload) {
    const rooms = callingRooms(installation, calling);
    const count = reload ? null : numberOf(calling?.state);
    out.push({
      key: "rooms",
      label: t("tiles.rooms"),
      value: formatNumber(count == null ? null : (rooms?.length ?? count), language, 0),
      detail: reload
        ? t("tiles.rooms_reload")
        : rooms?.length
          ? t("tiles.rooms_named", { names: rooms.join(", ") })
          : t("tiles.rooms_detail"),
      link: { path: VT_PATH, text: t("tiles.rooms_link") },
    });
  }
  return out;
}

/** I29.4: a tile per circuit behind a mixing valve the plugin runs; none without one. */
function mixingTiles(inputs: LiveInputs): Tile[] {
  const { t, language, installation, states } = inputs;
  const now = mixingNow(plugin(inputs, "control_state"));
  return installation.circuits.filter(isMixing).map((circuit) => {
    const { mixed, setpoint, state } = mixingValues(circuit, states, mixingFor(now, circuit.id));
    const words = state ? t(`mixing.short_${state}`) : null;
    const value = formatTemperature(setpoint, language);
    return {
      key: `mixing:${circuit.id}`,
      label: t("tiles.mixing", { name: circuitName(circuit.name, t) }),
      value: formatTemperature(mixed, language),
      detail:
        setpoint != null && words
          ? t("tiles.mixing_detail", { setpoint: value, state: words })
          : setpoint != null
            ? t("tiles.mixing_setpoint", { setpoint: value })
            : (words ?? ""),
    };
  });
}

/** The rooms calling, by their names, each once (I14.8) — `null` where the plugin gives no
 * names (an older plugin) or no list of the thermostats calling. */
export function callingRooms(
  installation: Installation,
  calling: HassEntity | undefined,
): string[] | null {
  const names = installation.room_names;
  const zones = calling?.attributes.calling_zones;
  if (!names || !Array.isArray(zones)) return null;
  const named = zones.filter((z): z is string => typeof z === "string").map((z) => names[z] ?? z);
  return [...new Set(named)];
}

/** The overview's live part: what the boiler and control do now. */
export function liveView(inputs: LiveInputs): LiveView {
  return { status: statusView(inputs), control: controlView(inputs), tiles: tiles(inputs) };
}
