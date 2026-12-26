// What the boiler's own setpoint shows beside control's (docs/en/development/plans/
// plan-w32-water-by-callers.md, Q2): a warmer water asked for once, to see whether the boiler
// follows, or the boiler's own lowest water while it holds that above the request — from Control
// state's `setpoint_probe`, `setpoint_probe_value` and `boiler_lowest_water`. The plugin decides
// everything; a wrong or missing value shows nothing, never a guess. Pure.
import { formatTemperature } from "./format";
import type { HassEntity } from "./types";
import { attributeCelsius } from "./units";

/** Where a probe stands (`core/probe.py`, `ProbePhase`): the warmer value asked for, or the
 * plugin's own again. */
export const PROBE_PHASES = ["raised", "returning"] as const;
export type ProbePhase = (typeof PROBE_PHASES)[number];

/** No boiler's water is above it, °C. */
const WATER_MAX_C = 130;

export interface BoilerSetpoint {
  /** A probe running; `null`: none. */
  probe: ProbePhase | null;
  /** The warmer water it asks for, °C; `null`: not told. */
  asked: number | null;
  /** The boiler's own lowest water while it holds it, °C; `null`: none now. */
  lowest: number | null;
}

type Words = (key: string, values?: Record<string, string>) => string;

function waterOf(value: unknown): number | null {
  if (typeof value !== "number") return null;
  const found = attributeCelsius(value);
  return found != null && found > 0 && found <= WATER_MAX_C ? found : null;
}

/** What Control state says of the boiler's own setpoint; `null` where nothing — no probe, no
 * lowest water of the boiler's own, an older plugin, a past moment (the recorder does not keep
 * it). */
export function boilerSetpoint(controlState: HassEntity | undefined): BoilerSetpoint | null {
  const a = controlState?.attributes;
  const probe = PROBE_PHASES.find((phase) => phase === a?.setpoint_probe) ?? null;
  const lowest = waterOf(a?.boiler_lowest_water);
  if (!probe && lowest == null) return null;
  return { probe, asked: probe ? waterOf(a?.setpoint_probe_value) : null, lowest };
}

/** It in words: the probe where one runs, else the boiler's own lowest water. */
export function boilerSetpointText(t: Words, found: BoilerSetpoint, language: string): string {
  if (found.probe === "returning") return t("boiler_setpoint.returning");
  if (found.probe === "raised") {
    return found.asked == null
      ? t("boiler_setpoint.raised_plain")
      : t("boiler_setpoint.raised", { value: formatTemperature(found.asked, language) });
  }
  return t("boiler_setpoint.lowest", { value: formatTemperature(found.lowest, language) });
}
