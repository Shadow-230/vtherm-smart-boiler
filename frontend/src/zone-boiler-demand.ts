// What Zone Boiler Demand says of the boiler now (the owner, 2027-01-01). Where that plugin is set
// up, it answers VT's central boiler zone by zone, and VT's two thresholds decide only while it
// gives no answer. The page reads its heat call — a binary sensor, which the plugin finds by its
// unique id (`websocket_api.installation_view`) — from Home Assistant's states and shows it;
// nothing here reaches control. The rules are those of `core/zone_boiler_demand.py`: a value that is
// missing, of a wrong type or against another is not known, never a guess. Pure.
import type { HassEntity, Installation } from "./types";

/** "decides": VT asks it and it answers; "aside": VT does not ask it, or it has no answer;
 * "unseen": what it does cannot be read. */
export type DemandKind = "decides" | "aside" | "unseen";

/** A zone that counts now: one that calls by power with the watts it asks for, one that calls by
 * temperature with what it lacks, in `unit`. */
export interface DemandZone {
  name: string;
  watts: number | null;
  short: number | null;
  unit: string;
}

export interface DemandView {
  kind: DemandKind;
  /** Its domain: Home Assistant keeps its own words under it. */
  domain: string;
  /** Its answer; `null` but where it decides, as every figure below. */
  heat: boolean | null;
  /** Whether VT follows it (its own code); `null` where unseen. */
  control: string | null;
  /** Why it answers so (its own code). */
  reason: string | null;
  /** What the zones that call by power ask for together, W. */
  askedW: number | null;
  /** From which they start the boiler, W: VT's power threshold; `null` while that is off. */
  startW: number | null;
  /** Below which their call ends, W, while they hold it. */
  endW: number | null;
  zones: DemandZone[];
}

const CONTROLS = ["active", "waiting", "unsupported", "taken", "not_configured"];
/** The states of its heat call, with the answer (its attribute `answer`) each stands for. */
const ANSWERS: Readonly<Record<string, string>> = { on: "heat", off: "idle" };
const KNOWN_ANSWERS = ["heat", "idle", "defer"];
const CODE = /^[a-z_]+$/;
const UNITS = ["°C", "°F"];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function amount(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null;
}

function zonesOf(value: unknown, unit: unknown): DemandZone[] {
  if (!Array.isArray(value)) return [];
  const shown = typeof unit === "string" && UNITS.includes(unit) ? unit : "";
  return value.flatMap((row: unknown) => {
    if (!isRecord(row) || typeof row.zone !== "string" || row.zone.trim() === "") return [];
    const byPower = row.way === "percent";
    const short = byPower || !shown ? null : amount(row.shortfall);
    return [{ name: row.zone, watts: byPower ? amount(row.asked_w) : null, short, unit: short == null ? "" : shown }];
  });
}

/** Zone Boiler Demand now; `null` where it is not set up, or an older plugin does not say. */
export function zoneBoilerDemand(
  installation: Installation,
  states: Record<string, HassEntity> | undefined,
): DemandView | null {
  const given: unknown = installation.zone_boiler_demand;
  if (!isRecord(given) || typeof given.domain !== "string" || given.domain.trim() === "") return null;
  const unseen: DemandView = {
    kind: "unseen",
    domain: given.domain,
    heat: null,
    control: null,
    reason: null,
    askedW: null,
    startW: null,
    endW: null,
    zones: [],
  };
  const entity = typeof given.heat_call === "string" ? states?.[given.heat_call] : undefined;
  const a: Record<string, unknown> = isRecord(entity?.attributes) ? entity.attributes : {};
  const state = entity?.state;
  const answers = state === "on" || state === "off";
  const control = CONTROLS.find((code) => code === a.control);
  if ((!answers && state !== "unknown") || control === undefined) return unseen;
  const reason = typeof a.reason === "string" && CODE.test(a.reason) ? a.reason : null;
  if (control !== "active" || !answers) return { ...unseen, kind: "aside", control, reason };
  const answer = KNOWN_ANSWERS.find((code) => code === a.answer);
  if (answer !== undefined && answer !== ANSWERS[state]) return unseen;
  const heat = state === "on";
  const startW = amount(a.vt_power_threshold) || null; // 0: the threshold is off
  const end = heat ? amount(a.end_w) : null;
  return {
    kind: "decides",
    domain: given.domain,
    heat,
    control,
    reason,
    askedW: amount(a.asked_w),
    startW,
    endW: end != null && startW != null && end > startW ? null : end,
    zones: zonesOf(a.zones_calling, a.temperature_unit),
  };
}

/** What the zones by power ask for against what starts the boiler, 0 to 1; `null` where either is
 * not known. */
export function demandShare(view: DemandView): number | null {
  return view.askedW == null || view.startW == null ? null : Math.min(1, view.askedW / view.startW);
}
