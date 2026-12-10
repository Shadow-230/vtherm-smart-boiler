// A circuit behind a mixing valve the plugin runs (docs/en/development/plans/plan-0.2-i28.md,
// I28.5), as the page shows it: what its settings say — its water fixed or on a curve of its own,
// its maximum, how the valve is driven — from the installation, and what its drive does now from
// Control state's `mixing_circuits`. The plugin decides everything; this reads and checks what
// it says, so a wrong, missing or mixed-up value shows as not known, never as a figure. Pure.
import { formatNumber, formatTemperature } from "./format";
import type { CircuitInfo, HassEntity } from "./types";
import { attributeCelsius } from "./units";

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
 * slope 0.2–4, the shift ±15 K; a maximum a water temperature can be. */
const FIXED = [20, 70] as const;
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
 * that does not close. `null` where nothing is known. */
export function stateWords(now: MixingNow, t: Words): string | null {
  if (now.notClosing) return t("mixing.not_closing");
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
 * the drive's command (A's only where it is not the target) and its state. A circuit whose drive
 * says nothing names its setting: the fixed temperature, or its own curve. */
export function mixingDetail(
  settings: MixingSettings | null,
  now: MixingNow | null,
  language: string,
  t: Words,
): { fed: string; parts: string[]; warning: string | null } {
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
  if (now) {
    if (now.mixed != null) parts.push(t("mixing.mixed", { value: formatTemperature(now.mixed, language) }));
    // A's command is said where it is not the target itself (closed for safety: its lowest).
    const same = now.drive === "target" && live != null && now.command != null && Math.abs(now.command - live) < 0.1;
    const command = same ? null : commandWords(now, language, t);
    if (command) parts.push(command);
    const state = stateWords(now, t);
    if (state && !needsAttention(now)) parts.push(state);
  }
  const warning = !now
    ? null
    : now.notClosing || now.state === "safety" || now.safety
      ? (stateWords(now, t) as string)
      : now.driveFailed
        ? t("mixing.drive_failed")
        : null;
  return { fed, parts, warning };
}
