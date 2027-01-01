// What the overview shows now, from Home Assistant's entity states: the status with its reasons,
// the Control switch, and the tiles. A pure function: the component draws what it returns. A value
// whose entity is not picked in the settings is not shown; nothing is filled in. Nothing of VT is
// read (plan-i12-vtherm-api.md, decision 6): the rooms calling are the plugin's own count, with a link to
// VT's own page for the rooms themselves.
import { boilerNow, heatStateOf, type BoilerNow, type Stands } from "./boiler-now";
import { boilerSetpoint, boilerSetpointText } from "./boiler-setpoint";
import { circuitName } from "./circuit-name";
import { formatNumber, formatTemperature, numberOf } from "./format";
import { isMixing, mixingFor, mixingNow, mixingValues } from "./mixing";
import { attributeCelsius, entityCelsius, weatherCelsius } from "./units";
import type { HassEntity, Installation } from "./types";
import { secondAlone, secondAloneText } from "./second-circuit";
import { namesShort } from "./valves";
import { waterSource, waterSourceNames, waterSourceText } from "./water-source";
import { zoneBoilerDemand } from "./zone-boiler-demand";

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
  /** What the burner does and the call, as the page can see them (`boiler-now.ts`, R5):
   * "burning": the burner is lit (heating, hot water, or for what the boiler does not say);
   * "called": the boiler is called for heat, the burner known not lit; "called_unknown": called,
   * the burner not seen; "off": idle, or hot water with the burner not lit; "unknown": the
   * burner is not seen and nothing calls. */
  heat: HeatState;
  /** W33: "VT calls — heating held off above {threshold} (outdoors {value})", where VT calls and
   * the outdoor cut-off holds heating off and the burner is not lit; absent otherwise. It takes
   * the place of the burner's words (`heatWords`): nothing waits for the burner here. W61: the
   * same place tells that the plugin's limit of open valves holds heating ("Heating waits:
   * openings together 30 %, 50 % needed to start", "Heating is locked: a valve cannot be read",
   * "Heating starts once the valve is open"). */
  held?: string;
  /** W45: why the boiler stands while rooms call — "Rooms call, VT's central boiler does not" (where
   * Zone Boiler Demand decides, "…, Zone Boiler Demand does not ask for heat yet"), "VT's
   * central boiler waits its activation delay" or "The boiler reports a fault", in the plugin's own
   * words (`callReasonText`), where the burner is not lit or not seen; absent otherwise, and where
   * the plugin's texts are not loaded. Takes the burner's words' place as `held` does, after it. */
  stands?: string;
  /** W32 (R8): whose water the boiler gives now, in words (`water-source.ts`), then what the
   * boiler's own setpoint shows — a check that runs, its own lowest water (`boiler-setpoint.ts`,
   * Q2); absent where Control state says neither, and for a past moment. */
  water?: string;
  /** The control state's own code ("heating", "idle", …), or "monitoring" without control. */
  code: string;
}

export type HeatState = "burning" | "called" | "called_unknown" | "off" | "unknown";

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
  /** W45: a Heat call reason's text (`call_reason`) in the user's language; empty where it is not
   * to be had. */
  callReasonText?: (code: string) => string;
  /** The states are a past moment's (the Overview's picked moment); absent: now. */
  past?: boolean;
}

/** °C: natural gas's condensing return (the user guide's metric), only where an older plugin does
 * not give its heat source's own (plan-i22-heat-now.md, I22.9). */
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

/** What Control state's `heating` and `fallback` are, in words (the owner, 2026-12-16): the
 * command the plugin passes on to the boiler — not that the boiler heats. Every other state keeps
 * Home Assistant's own text. The one place that words Control state's code: the status's title,
 * Boiler now's line "Control: …" and the alarms widget's check point all go through it. */
export function controlStateText(code: string, homeAssistantText: string, t: Translate): string {
  if (code === "heating") return t("status.control_heating");
  if (code === "fallback") return t("status.control_fallback");
  return homeAssistantText;
}

/** Codes told in the user's language; where one has no text there, the text the plugin wrote in
 * Home Assistant's language (F20). `skip`: a code the page tells in words of its own — left out
 * here, and the plugin's written text, which cannot leave it out, not used instead. */
function codesDetail(
  control: HassEntity,
  key: "reasons" | "blockers",
  text: ((code: string) => string) | undefined,
  skip?: string,
): string {
  const written = control.attributes[`${key}_text`];
  const fallback = typeof written === "string" && skip === undefined ? written : "";
  const codes = control.attributes[key];
  if (!text || !Array.isArray(codes) || !codes.length) return fallback;
  const texts = codes.filter((code) => code !== skip).map((code) => text(String(code)));
  return texts.every(Boolean) ? texts.join(", ") : fallback;
}

/** Why control is as it is: while control may not run ("not allowed"), what blocks it — each
 * blocker named, so the page says what to fix (I28, the owner's decision of 2026-12-10); else
 * its reasons. `held` (W33, W61): the outdoor cut-off or the limit of open valves is told in its
 * own sentence, so its reason is not told twice. */
function reasonsDetail(
  inputs: LiveInputs,
  control: HassEntity,
  held: { text: string; skip: string } | null,
  stands: { text: string; skip: string } | null,
): string {
  if (control.state === "not_allowed") {
    const blockers = codesDetail(control, "blockers", inputs.blockerText);
    if (blockers) return blockers;
  }
  // W45: the sentence of why the boiler stands leads, and the control reason that says the same is
  // not told twice (the others stay). W61: the limit of open valves likewise, by its own reason.
  const skip = held == null ? stands?.skip : held.skip;
  const reasons = codesDetail(control, "reasons", inputs.reasonText, skip);
  const lead = held?.text ?? stands?.text ?? null;
  return lead == null ? reasons : [lead, reasons].filter(Boolean).join(" · ");
}

/** W45, the plugin's words for each reason the boiler stands, and the control reason that tells the
 * same (`below_threshold`: no room's call reaches the boiler, so Control state says "no demand"). */
const STANDS_SKIPS: Record<Stands, string> = {
  below_threshold: "no_demand",
  activation_delay: "activation_delay",
  boiler_fault: "boiler_fault",
};

/** W45, W1: the sentence of why the boiler stands while rooms call, with the control reason it
 * replaces; `null` where there is none to tell or the plugin's text for it is not to be had. */
function standsWords(inputs: LiveInputs, now: BoilerNow): { text: string; skip: string } | null {
  if (now.stands == null) return null;
  const skip = STANDS_SKIPS[now.stands];
  // Zone Boiler Demand decides in place of VT's thresholds: it is named. Only now: a past moment
  // does not hold what it said then.
  if (now.stands === "below_threshold" && inputs.past !== true) {
    const demand = zoneBoilerDemand(inputs.installation, inputs.states);
    if (demand?.heat === false) return { text: inputs.t("status.stands_zone_boiler_demand"), skip };
  }
  const text = inputs.callReasonText?.(now.stands);
  return typeof text === "string" && text.trim() !== "" ? { text, skip } : null;
}

/** W33 (the owner's decisions of 2026-12-18): VT calls and the outdoor cut-off holds heating off —
 * "VT calls — heating held off above {threshold} (outdoors {value})", in Home Assistant's unit;
 * only the figures the states give, so a past moment, which keeps neither, says "held off by the
 * outdoor cut-off" and no more. */
function heldWords(inputs: LiveInputs, now: BoilerNow): { text: string; skip: string } | null {
  const { cutoff } = now;
  if (!cutoff) return valvesWords(inputs, now);
  const { t, language } = inputs;
  const skip = "outdoor_cutoff";
  if (cutoff.threshold == null) return { text: t("status.held_plain"), skip };
  const threshold = formatTemperature(cutoff.threshold, language);
  return {
    text:
      cutoff.outdoor == null
        ? t("status.held_threshold", { threshold })
        : t("status.held", { threshold, value: formatTemperature(cutoff.outdoor, language) }),
    skip,
  };
}

/** W61: the plugin's own limit of open valves holds heating off while VT or a room calls — one
 * sentence, with the figures the states give: the openings together and the sum needed to start;
 * for the lock, the names of the valves that cannot be read, where the alarm names them; a relay
 * still opening, that heating starts once it is open; W4: the least pause after heating, that
 * heating waits for its end. A figure the states do not give is left out, a past moment keeps
 * none: the plain sentence. Never "VT does not call". */
function valvesWords(inputs: LiveInputs, now: BoilerNow): { text: string; skip: string } | null {
  const { valves } = now;
  if (!valves) return null;
  const { t, language } = inputs;
  const skip = valves.reason;
  if (valves.reason === "valves_opening") return { text: t("status.valves_opening"), skip };
  // W4: the least pause after heating, told in the same place; it has no figures of the valves.
  if (valves.reason === "least_pause") return { text: t("status.least_pause"), skip };
  // W9: nobody calls but the rooms whose valves are held open for the boiler's pump.
  if (valves.reason === "only_held_valves") return { text: t("status.only_held_valves"), skip };
  // W66: rooms too small to heat alone are what keeps heating off; no figures are told.
  if (valves.reason === "small_rooms_wait") return { text: t("status.small_rooms_wait"), skip };
  if (valves.reason === "valves_not_known") {
    const names = namesShort(t, valves.valves);
    // No valve cannot be read (a head that never tells its opening, a circuit whose way is not
    // known): not "a valve cannot be read".
    const plain = valves.notKnown === 0 ? "status.valves_locked_unread" : "status.valves_locked";
    return { text: names ? t("status.valves_locked_named", { valves: names }) : t(plain), skip };
  }
  if (valves.start == null) return { text: t("status.valves_held_plain"), skip };
  const start = formatNumber(valves.start, language, 0);
  return {
    text:
      valves.sum == null
        ? t("status.valves_held_start", { start })
        : t("status.valves_held", { sum: formatNumber(valves.sum, language, 0), start }),
    skip,
  };
}

/** The status line's words for the burner and the call: the cut-off's sentence where it applies,
 * else (W45) why the boiler stands while rooms call, else the burner's (`status.heat_<heat>`). */
export function heatWords(status: StatusView, t: Translate): string {
  return status.held ?? status.stands ?? t(`status.heat_${status.heat}`);
}

function statusView(inputs: LiveInputs): StatusView {
  const { t } = inputs;
  const now = boilerNow(inputs, inputs.past !== true);
  const heat = heatStateOf(now);
  // The call is off for the cut-off, and the burner is not lit: not "called, the burner waits".
  // Where the flame burns (hot water) the burner's own words stand.
  const notLit = heat === "off" || heat === "unknown";
  const held = notLit ? heldWords(inputs, now) : null;
  // W45: rooms call and the boiler stands (the burner not lit or not seen): the plugin's own words
  // for why; never together with the cut-off's sentence.
  const stands = notLit && held == null ? standsWords(inputs, now) : null;
  const control = plugin(inputs, "control_state");
  if (control && control.state !== "unavailable") {
    const source = inputs.past === true ? null : waterSource(control);
    const boiler = inputs.past === true ? null : boilerSetpoint(control);
    const names = waterSourceNames(inputs.installation, t);
    const alone = inputs.past === true ? null : secondAlone(control, names);
    const water = [
      source == null
        ? ""
        : waterSourceText(
            t,
            source,
            names,
            alone == null ? null : secondAloneText(t, alone, inputs.language),
          ),
      boiler == null ? "" : boilerSetpointText(t, boiler, inputs.language),
    ].filter(Boolean);
    return {
      title: controlStateText(control.state, inputs.stateText(control), t),
      detail: reasonsDetail(inputs, control, held, stands),
      heat,
      ...(held == null ? {} : { held: held.text }),
      ...(stands == null ? {} : { stands: stands.text }),
      ...(water.length ? { water: water.join(" ") } : {}),
      code: control.state,
    };
  }
  // The words say what the icon says: the flame as the plugin can know it (R1), not the entity's
  // raw state.
  const detail =
    now.flame === "none"
      ? t("status.monitoring_detail")
      : now.flame === "on"
        ? t("status.burner_on")
        : now.flame === "off"
          ? t("status.burner_off")
          : t("status.burner_not_seen");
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
    // W32 (R6.3): the circuit the boiler mixes itself heats alone: its water is the boiler's now,
    // not the first circuit's waiting one.
    const control = plugin(inputs, "control_state");
    const alone =
      inputs.past === true ? null : secondAlone(control, waterSourceNames(installation, t));
    out.push({
      key: "water",
      label: t("tiles.water"),
      value: formatTemperature(alone ? alone.target : requested, language),
      detail: alone
        ? t("tiles.water_second", { name: alone.name })
        : requested == null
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
