// The circuit the boiler mixes itself (docs/en/development/plans/plan-w32-water-by-callers.md, R6.3), as
// the page shows it: what it does now, its water, what its device reports back and whether it was
// given back alone, from Control state's `second_circuit`. The plugin decides everything; this reads
// and checks what it says, so a wrong or missing value shows as not known. Pure.
import { formatTemperature } from "./format";
import type { HassEntity } from "./types";
import { attributeCelsius } from "./units";

/** What the circuit does now (`core/second_circuit.py`, `SecondPhase`). */
export const SECOND_PHASES = [
  "not_held",
  "waiting",
  "heating",
  "idle",
  "out_of_reach",
  "giving_back",
  "given_back",
] as const;
export type SecondPhase = (typeof SECOND_PHASES)[number];

/** The circuit now, as Control state says it: temperatures in °C (its attributes are in Home
 * Assistant's unit); `null` for what is not known or not plausible. */
export interface SecondCircuitNow {
  circuit: string;
  phase: SecondPhase | null;
  target: number | null;
  readBack: number | null;
  /** Given back alone (`SecondFault`): its alarm and its repair issue say why. */
  lost: boolean;
}

/** A temperature the plugin can show for a circuit's water at all, °C: outside, it is no reading. */
const PLAUSIBLE = [-40, 120] as const;

function celsius(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  const read = attributeCelsius(value);
  return read != null && read >= PLAUSIBLE[0] && read <= PLAUSIBLE[1] ? read : null;
}

/** The circuit now; `null` where Control state does not say — no such circuit, an older plugin, or a
 * past moment of the recorder, which does not keep it. */
export function secondCircuitNow(controlState: HassEntity | undefined): SecondCircuitNow | null {
  const raw: unknown = controlState?.attributes.second_circuit;
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const item = raw as Record<string, unknown>;
  if (typeof item.circuit !== "string" || !item.circuit) return null;
  return {
    circuit: item.circuit,
    phase: SECOND_PHASES.find((code) => code === item.phase) ?? null,
    target: celsius(item.target),
    readBack: celsius(item.read_back),
    lost: typeof item.fault === "string" && item.fault !== "",
  };
}

type Words = (key: string, values?: Record<string, string>) => string;

/** What the drawing and the lists say of it, in words: its water ("mixed by the boiler · setpoint
 * 32.5 °C"), what its device reports back where that is another value, and what it does now; and
 * what needs the user's eye, once it was given back. */
export function secondDetail(
  now: SecondCircuitNow,
  language: string,
  t: Words,
): { fed: string; warning: string | null } {
  const shown = (value: number) => formatTemperature(value, language, 1);
  const parts = [now.target == null ? t("schematic.boiler_mixed") : t("second_circuit.target", { value: shown(now.target) })];
  if (now.readBack != null && (now.target == null || Math.abs(now.readBack - now.target) >= 0.5)) {
    parts.push(t("second_circuit.read_back", { value: shown(now.readBack) }));
  }
  if (now.phase) parts.push(t(`second_circuit.phase_${now.phase}`));
  return { fed: parts.join(" · "), warning: now.lost ? t("second_circuit.lost") : null };
}
