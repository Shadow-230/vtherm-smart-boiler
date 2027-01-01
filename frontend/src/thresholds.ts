// VT's central boiler's two thresholds on the Boiler page (docs/en/development/plans/plan-i14-first-configuration.md,
// I14.12; the owner's note 30): VT starts the boiler when its count of heating devices that are on,
// or their total power, reaches one of them. Both are VT's own `number` entities, picked in the
// plugin's settings; the page shows them and an administrator changes them through Home
// Assistant's `number.set_value`, as a dashboard card would. The plugin reads them for its
// analyses only (I16.3): the rooms that cannot start the boiler by themselves, listed under the
// thresholds with how long each waited at full demand — information only.
import { numberOf } from "./format";
import type { HassEntity, Installation, ZoneCallInfo, ZoneWait } from "./types";

export type ThresholdKey = "devices" | "power";
export const THRESHOLDS: readonly ThresholdKey[] = ["devices", "power"];

export interface ThresholdRow {
  key: ThresholdKey;
  entityId: string;
  /** Whether Home Assistant has the entity at all. */
  found: boolean;
  /** Its value now; `null` while unknown or unavailable. */
  value: number | null;
  unit: string;
  /** What the entity accepts, as it says; `null` where it says nothing. */
  min: number | null;
  max: number | null;
  step: number | null;
}

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** The thresholds the settings name, each read from Home Assistant's states; none where none
 * is picked. */
export function thresholdRows(installation: Installation, states: Record<string, HassEntity>): ThresholdRow[] {
  const picked = installation.vt_thresholds;
  if (!picked) return [];
  return THRESHOLDS.flatMap((key) => {
    const entityId = picked[key];
    if (!entityId) return [];
    const entity = states[entityId];
    const a = entity?.attributes ?? {};
    return [
      {
        key,
        entityId,
        found: entity != null,
        value: numberOf(entity?.state),
        unit: typeof a.unit_of_measurement === "string" ? a.unit_of_measurement : "",
        min: num(a.min),
        max: num(a.max),
        step: num(a.step),
      },
    ];
  });
}

/** A room that cannot start the boiler by itself (I16.3): never, or only from a share of its
 * demand ("from", that share included) or above it ("above", strictly); with the seconds it
 * waited at full demand while VT did not call the boiler, over the last 24 h and 7 days (`null`:
 * not known). "marked" (W66): the user marked it as too small to heat alone, whatever VT's
 * thresholds say. */
export interface AloneRow {
  entityId: string;
  name: string;
  answer: "never" | "marked" | "from" | "above";
  fromPercent: number | null;
  daySeconds: number | null;
  weekSeconds: number | null;
}

function waited(wait: ZoneWait | null): number | null {
  return wait && wait.known_s > 0 ? wait.waiting_s : null;
}

/** A room's answer where it cannot start the boiler by itself; `null` where it can, or that is
 * not known. An older plugin tells no `marked`. */
function answerNotAlone(zone: ZoneCallInfo): AloneRow["answer"] | null {
  switch (zone.answer) {
    case "never":
    case "from":
    case "above":
      return zone.marked === true ? "marked" : zone.answer;
    case "yes":
      return zone.marked === true ? "marked" : null;
    default:
      return null;
  }
}

/** The rooms that cannot start the boiler by themselves, as the plugin judged them: "never"
 * first, then those the user marked (W66), then by the share they need, each by name. None
 * without control or from an older plugin. */
export function roomsNotAlone(installation: Installation): AloneRow[] {
  const zones = installation.zones_call?.zones ?? [];
  const rows: AloneRow[] = [];
  for (const zone of zones) {
    const answer = answerNotAlone(zone);
    if (answer == null) continue;
    rows.push({
      entityId: zone.entity_id,
      name: zone.name,
      answer,
      fromPercent: answer === "never" || answer === "marked" ? null : zone.from_percent,
      daySeconds: waited(zone.day),
      weekSeconds: waited(zone.week),
    });
  }
  // The rooms that need most first: never, then marked, then the higher share — above it before
  // from it.
  const rank = (row: AloneRow) => {
    if (row.answer === "never") return 102;
    if (row.answer === "marked") return 101;
    return (row.fromPercent ?? 100) + (row.answer === "above" ? 0.5 : 0);
  };
  return rows.sort((a, b) => rank(b) - rank(a) || a.name.localeCompare(b.name));
}

/** The owner's choice of 2026-12-04: the rooms that waited at full demand while VT did not call
 * the boiler, in the last 7 days or 24 h, are shown, the longest week's wait first; the others —
 * no wait, or none known yet — are folded, shown only on demand. */
export function roomsThatWaited(rows: AloneRow[]): { waited: AloneRow[]; rest: AloneRow[] } {
  const waited = rows.filter((row) => (row.weekSeconds ?? 0) > 0 || (row.daySeconds ?? 0) > 0);
  waited.sort((a, b) => (b.weekSeconds ?? 0) - (a.weekSeconds ?? 0) || a.name.localeCompare(b.name));
  return { waited, rest: rows.filter((row) => !waited.includes(row)) };
}

/** VT's activation delay the waits leave out, in seconds; `null` where none is left out (not
 * known, 0, or an older plugin). */
export function waitDelay(installation: Installation): number | null {
  const delay = installation.zones_call?.activation_delay_s;
  return typeof delay === "number" && Number.isFinite(delay) && delay > 0 ? delay : null;
}

/** VT reads a threshold of 0 as off: it never lets anything call (VT 10.6.5,
 * `feature_central_boiler_manager.py`; `core/zone_call.py`). */
export function thresholdOff(row: ThresholdRow): boolean {
  return row.found && row.value === 0;
}

/** Whether the device threshold is 1: then a single valve held slightly open keeps the boiler
 * running, which the tile says only then. */
export function deviceThresholdOne(rows: ThresholdRow[]): boolean {
  return rows.some((row) => row.key === "devices" && row.value === 1);
}

/** The threshold the plugin could not read where a listed room was judged on the other alone;
 * `null` where both were read, or nothing rests on one alone. */
export function unjudgedThreshold(installation: Installation): ThresholdKey | null {
  const found = installation.zones_call;
  if (!found || !found.zones.some((zone) => zone.partial)) return null;
  if (found.devices == null && found.power_w != null) return "devices";
  if (found.power_w == null && found.devices != null) return "power";
  return null;
}

/** What an administrator typed, as `number.set_value` takes it — a number within what the
 * entity accepts ("1,5" read as 1.5); `null` for anything it would refuse. */
export function valueToSet(row: ThresholdRow, typed: string): number | null {
  const text = typed.trim().replace(",", ".");
  const value = Number(text);
  if (text === "" || !Number.isFinite(value)) return null;
  if (row.min != null && value < row.min) return null;
  if (row.max != null && value > row.max) return null;
  return value;
}
