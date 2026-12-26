// A circuit behind a mixing valve the plugin runs (docs/en/development/plans/plan-i28-mixing-control.md,
// I28.5), as the page shows it: what its settings say — its water fixed or on a curve of its own,
// its maximum, how the valve is driven — from the installation, and what its drive does now from
// Control state's `mixing_circuits`. The plugin decides everything; this reads and checks what
// it says, so a wrong, missing or mixed-up value shows as not known, never as a figure. Pure.
import { formatDifference, formatNumber, formatTemperature } from "./format";
import type { CircuitInfo, HassEntity } from "./types";
import { attributeCelsius, entityCelsius } from "./units";

/** What a mixing circuit's drive does now (`core/mixing.py`, `DriveState`). */
export const MIXING_STATES = [
  "off",
  "recognition",
  "idle",
  "safety",
  "regulating",
  "held",
  "full_open",
  "no_value",
] as const;
export type MixingState = (typeof MIXING_STATES)[number];

/** Why the valve was closed for safety (`core/mixing.py`, `SafetyCause`). */
export const SAFETY_CAUSES = ["too_hot", "sensor_lost"] as const;
export type SafetyCause = (typeof SAFETY_CAUSES)[number];

/** How the valve is driven: A, a target written to a controller; B, a position (0–100 %). */
export type MixingDrive = "target" | "position";

/** A mixing circuit's drive now, as Control state says it: temperatures in °C (its attributes are
 * in Home Assistant's unit), the command and what its entity shows back — A in °C, B in % —;
 * `null` for what is not known or not plausible. */
export interface MixingNow {
  circuit: string;
  drive: MixingDrive | null;
  target: number | null;
  mixed: number | null;
  command: number | null;
  readBack: number | null;
  state: MixingState | null;
  safety: SafetyCause | null;
  /** Still too hot after the close: the boiler's water is capped at the circuit's maximum. */
  notClosing: boolean;
  /** Its drive's last write failed. */
  driveFailed: boolean;
}

/** What a mixing circuit's settings say: its water fixed or on a curve of its own, the fixed
 * temperature (°C), the curve's slope and shift (K), how the valve is driven, and its maximum
 * (°C); `null` for what the installation does not hand over or holds out of the settings' bounds. */
export interface MixingSettings {
  mode: "fixed" | "curve" | null;
  fixed: number | null;
  slope: number | null;
  shift: number | null;
  drive: MixingDrive | null;
  maximum: number | null;
}

/** The settings' own bounds (`config_flow.py`, the circuit's form): the fixed water 20–70 °C, the
 * slope 0.2–4, the shift ±15 K; a maximum a water temperature can be. W32: the fixed water of a
 * circuit run by other automation — a fan heater, a tank — goes to 90 °C. */
const FIXED = [20, 70] as const;
const FIXED_OTHER = [20, 90] as const;
const SLOPE = [0.2, 4] as const;
const SHIFT = [-15, 15] as const;
const WATER = [10, 95] as const;
/** A temperature the plugin can show for a circuit's water at all, °C: outside, it is no reading. */
const PLAUSIBLE = [-40, 120] as const;

function within(value: unknown, [low, high]: readonly [number, number]): number | null {
  return typeof value === "number" && Number.isFinite(value) && value >= low && value <= high ? value : null;
}

/** A temperature one of the plugin's attributes holds, in Home Assistant's unit, as °C; `null`
 * where it is no plausible water temperature. */
function celsius(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return within(attributeCelsius(value), PLAUSIBLE);
}

/** A circuit the plugin runs a mixing valve on. */
export function isMixing(circuit: Pick<CircuitInfo, "control">): boolean {
  return circuit.control === "mixing_valve";
}

/** A mixing circuit's settings; `null` for any other circuit. */
export function mixingSettings(circuit: CircuitInfo): MixingSettings | null {
  if (!isMixing(circuit)) return null;
  const mode = circuit.mixing_target === "fixed" || circuit.mixing_target === "curve" ? circuit.mixing_target : null;
  const drive = circuit.mixing_drive === "target" || circuit.mixing_drive === "position" ? circuit.mixing_drive : null;
  return {
    mode,
    fixed: within(circuit.mixing_temperature, FIXED),
    slope: within(circuit.mixing_slope, SLOPE),
    shift: within(circuit.mixing_shift, SHIFT),
    drive,
    maximum: within(circuit.max_flow, WATER),
  };
}

/** W32: whose water a choice is for — the circuit's, or that of the floor rooms sharing it. */
export type WaterOf = "water" | "floor";

/** W32: what a circuit the plugin runs no mixing valve on, or its floor rooms, was answered to
 * take as its water; `null` where the plugin does not count it as answered: for a kind that is
 * not asked, and for another automation's circuit until its mixer is answered too. */
export function waterChoice(circuit: CircuitInfo, of: WaterOf): "main_curve" | "own_curve" | "fixed" | null {
  const straight = circuit.control === "unmixed_shared";
  const other = circuit.control === "separate" && typeof circuit.has_mixer === "boolean";
  const mixed = circuit.control === "passive_fixed" || circuit.control === "through_boiler";
  if (!(straight || (of === "water" && (other || mixed)))) return null;
  const choice = of === "water" ? circuit.water_choice : circuit.floor_choice;
  return choice === "main_curve" || choice === "own_curve" || choice === "fixed" ? choice : null;
}

/** W32: water of its own as the curve card draws it — fixed, or on a curve of its own —, in the
 * shape of a mixing circuit's settings, with no drive; `null` for one on the main curve or not
 * answered. Behind a fixed valve the valve's setting is its highest water. */
export function ownWaterSettings(circuit: CircuitInfo, of: WaterOf): MixingSettings | null {
  const choice = waterChoice(circuit, of);
  if (choice !== "own_curve" && choice !== "fixed") return null;
  const [slope, shift, fixed] =
    of === "water"
      ? [circuit.water_slope, circuit.water_shift, circuit.water_temperature]
      : [circuit.floor_slope, circuit.floor_shift, circuit.floor_temperature];
  return {
    mode: choice === "fixed" ? "fixed" : "curve",
    fixed: within(fixed, of === "water" && circuit.control === "separate" ? FIXED_OTHER : FIXED),
    slope: within(slope, SLOPE),
    shift: within(shift, SHIFT),
    drive: null,
    maximum: within(circuit.control === "passive_fixed" ? circuit.fixed_temperature : circuit.max_flow, WATER),
  };
}

/** One circuit's drive from Control state, checked; `null` for an item that names no circuit. */
function readOne(raw: unknown): MixingNow | null {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const item = raw as Record<string, unknown>;
  if (typeof item.circuit !== "string" || !item.circuit) return null;
  const drive = item.drive === "target" || item.drive === "position" ? item.drive : null;
  // A's command and read-back are temperatures; B's a position, 0–100 %. Without a drive the
  // page cannot tell which: neither is shown.
  const command = (value: unknown) =>
    drive === "target" ? celsius(value) : drive === "position" ? within(value, [0, 100]) : null;
  const state = MIXING_STATES.find((code) => code === item.state) ?? null;
  return {
    circuit: item.circuit,
    drive,
    target: celsius(item.target),
    mixed: celsius(item.mixed_water),
    command: command(item.command),
    readBack: command(item.read_back),
    state,
    safety: SAFETY_CAUSES.find((code) => code === item.safety) ?? null,
    notClosing: item.valve_not_closing === true,
    driveFailed: item.drive_failed === true,
  };
}

/** Each mixing circuit's drive now, from Control state's `mixing_circuits`, in its order; a
 * circuit named twice keeps its first. None where Control state does not say — no mixing valve,
 * an older plugin, or a past moment of the recorder, which does not keep them. */
export function mixingNow(controlState: HassEntity | undefined): MixingNow[] {
  const list = controlState?.attributes.mixing_circuits;
  if (!Array.isArray(list)) return [];
  const seen = new Set<string>();
  return list.flatMap((raw) => {
    const item = readOne(raw);
    if (!item || seen.has(item.circuit)) return [];
    seen.add(item.circuit);
    return [item];
  });
}

/** One circuit's drive now, or `null`. */
export function mixingFor(list: MixingNow[], circuitId: string): MixingNow | null {
  return list.find((item) => item.circuit === circuitId) ?? null;
}

/** The colours the mixing circuits' lines and points take on the curve card, in their order:
 * the page's own palette (the Overview's return, demand and hot-water lines), none of the main
 * curve's, "where we are" or the past days'. */
export const MIXING_COLOURS = 3;

export function colourOf(index: number): number {
  return ((index % MIXING_COLOURS) + MIXING_COLOURS) % MIXING_COLOURS;
}

type Words = (key: string, values?: Record<string, string>) => string;

/** A mixing circuit's drive in words: its state; a safety close and its cause, plainly; a valve
 * that does not close. A controller that takes no value low enough closes nothing, whatever the
 * safety asks: that is said, never "closed". `null` where nothing is known. */
export function stateWords(now: MixingNow, t: Words): string | null {
  if (now.notClosing) return t("mixing.not_closing");
  if (now.state === "no_value") return t("mixing.state_no_value");
  if (now.state === "safety" || now.safety) {
    return now.safety ? t(`mixing.safety_${now.safety}`) : t("mixing.state_safety");
  }
  return now.state ? t(`mixing.state_${now.state}`) : null;
}

/** The drive's command as the page shows it: A, the target written; B, the valve's position. */
export function commandWords(now: MixingNow, language: string, t: Words): string | null {
  if (now.command == null) return null;
  return now.drive === "position"
    ? t("mixing.command_position", { value: `${formatNumber(now.command, language, 0)} %` })
    : t("mixing.command_target", { value: formatTemperature(now.command, language) });
}

/** Whether the circuit asks for attention now: closed for safety, or a valve that does not
 * close, or its drive's write failed. */
export function needsAttention(now: MixingNow | null): boolean {
  return now != null && (now.notClosing || now.state === "safety" || now.safety != null || now.driveFailed);
}

/** What the drawing and the lists say of a mixing circuit, in words: how it is fed with its
 * target ("mixing valve · target 32.5 °C"), then — where Control state says it — the mixed water,
 * the drive's command (A: the target written, its lowest while closed for safety; B: the valve's
 * position) and its state; `brief`, under the drawing's circuit, its state in short words. A circuit whose drive says nothing names its setting: the fixed
 * temperature, or its own curve. */
export function mixingDetail(
  settings: MixingSettings | null,
  now: MixingNow | null,
  language: string,
  t: Words,
): { fed: string; parts: string[]; brief: string[]; warning: string | null } {
  // The target now to a tenth, as the mixed water beside it; a fixed setting as the settings hold it.
  const live = now?.target ?? null;
  const target = live ?? (settings?.mode === "fixed" ? settings.fixed : null);
  const fed =
    target != null
      ? t("schematic.plugin_valve_target", { value: formatTemperature(target, language, live != null ? 1 : 0) })
      : settings?.mode === "curve"
        ? t("schematic.plugin_valve_curve")
        : t("schematic.plugin_valve");
  const parts: string[] = [];
  // I29.5: what the drawing writes under the circuit, where the mixed water stands at its valve:
  // without it, and without A's command where it is the setpoint itself — never cut.
  const brief: string[] = [];
  if (now) {
    if (now.mixed != null) parts.push(t("mixing.mixed", { value: formatTemperature(now.mixed, language) }));
    const command = commandWords(now, language, t);
    if (command) {
      parts.push(command);
      const same = now.drive === "target" && now.target != null && Math.abs((now.command ?? 0) - now.target) < 0.05;
      if (!same) brief.push(command);
    }
    const state = stateWords(now, t);
    if (state && !needsAttention(now)) {
      parts.push(state);
      // F38: the drawing's block holds three lines, so its state in the short words the tile
      // and the chart's lane use ("not driven"); the whole words are its tooltip and the list's.
      brief.push(now.state ? t(`mixing.short_${now.state}`) : state);
    }
  }
  const warning = !now
    ? null
    : now.notClosing || now.state === "safety" || now.safety
      ? (stateWords(now, t) as string)
      : now.driveFailed
        ? t("mixing.drive_failed")
        : null;
  return { fed, parts, brief, warning };
}

/** I29.4: a mixing circuit's water now — its mixed water and its setpoint (°C) and its drive's
 * state — from its two sensors where the plugin names them, so a past moment shows them as they
 * were; else from Control state (an older plugin). `null` for what is not known or not a
 * plausible water temperature. */
export function mixingValues(
  circuit: CircuitInfo,
  states: Record<string, HassEntity>,
  now: MixingNow | null,
): { mixed: number | null; setpoint: number | null; state: MixingState | null } {
  // A sensor's state in its own unit, read as °C (`entityCelsius`) — not converted again.
  const reading = (id: string | null | undefined) => waterReading(states, id);
  const own = circuit.mixing_setpoint ? states[circuit.mixing_setpoint] : undefined;
  const code = circuit.mixing_setpoint ? own?.attributes.drive_state : now?.state;
  return {
    mixed: circuit.mixing_sensor ? reading(circuit.mixing_sensor) : (now?.mixed ?? null),
    setpoint: circuit.mixing_setpoint ? reading(circuit.mixing_setpoint) : (now?.target ?? null),
    state: MIXING_STATES.find((known) => known === code) ?? null,
  };
}

/** I30: whether a circuit's supply and return are its own — any circuit not fed straight from the
 * boiler, or one with a sensor of its own (behind a buffer or a separator), as the plugin says
 * (`own_water`); an older plugin's answer: by its type. A straight circuit's otherwise are the
 * boiler's, on the boiler's chart. */
export function ownWater(circuit: Pick<CircuitInfo, "control" | "own_water">): boolean {
  return typeof circuit.own_water === "boolean" ? circuit.own_water : circuit.control !== "unmixed_shared";
}

/** I30: a water sensor's reading as °C, read in its own unit; `null` where it is not known or no
 * plausible water temperature. */
export function waterReading(states: Record<string, HassEntity>, id: string | null | undefined): number | null {
  const entity = id ? states[id] : undefined;
  return entity ? within(entityCelsius(entity), PLAUSIBLE) : null;
}

/** I29.4: a mixing circuit's own water in words — its own curve's slope, shift and highest
 * water, or its fixed water and highest water; `null` where its settings say neither. */
export function settingWords(settings: MixingSettings | null, language: string, t: Words): string | null {
  if (!settings) return null;
  const top = settings.maximum == null ? null : formatTemperature(settings.maximum, language, 0);
  if (settings.mode === "curve" && settings.slope != null && settings.shift != null) {
    const values = { slope: formatNumber(settings.slope, language, 2), shift: formatDifference(settings.shift, language, 1) };
    return top == null ? t("mixing.own_curve", values) : t("mixing.own_curve_max", { ...values, max: top });
  }
  if (settings.mode === "fixed" && settings.fixed != null) {
    const value = formatTemperature(settings.fixed, language, 0);
    return top == null ? t("mixing.own_fixed", { value }) : t("mixing.own_fixed_max", { value, max: top });
  }
  return null;
}

/** I29.6: a mixing circuit's sensor in the Signals list — fine while the drive reads it, lost when
 * its safety closed the valve for a lost sensor or the sensor says it is unavailable, not known
 * otherwise (no drive yet, an older plugin). */
export interface MixingSignal {
  id: string;
  name: string;
  entity: string | null;
  status: "ok" | "unavailable" | "unknown";
}

export function mixingSignals(
  circuits: readonly CircuitInfo[],
  controlState: HassEntity | undefined,
  states: Record<string, HassEntity>,
): MixingSignal[] {
  const now = mixingNow(controlState);
  return circuits.filter(isMixing).map((circuit) => {
    const told = mixingFor(now, circuit.id);
    const entity = typeof circuit.mixing_sensor === "string" && circuit.mixing_sensor ? circuit.mixing_sensor : null;
    const reported = entity ? states[entity]?.state : undefined;
    const status =
      told?.safety === "sensor_lost" || reported === "unavailable"
        ? "unavailable"
        : told?.mixed != null
          ? "ok"
          : "unknown";
    return { id: circuit.id, name: circuit.name, entity, status };
  });
}
