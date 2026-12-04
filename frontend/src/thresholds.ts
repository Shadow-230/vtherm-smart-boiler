// VT's central boiler's two thresholds on the Boiler page (docs/en/development/plans/plan-0.2-i14.md,
// I14.12; the owner's note 30): VT starts the boiler when its count of heating devices that are on,
// or their total power, reaches one of them. Both are VT's own `number` entities, picked in the
// plugin's settings; the page shows them and an administrator changes them through Home
// Assistant's `number.set_value`, as a dashboard card would. The plugin reads them for its
// analyses only (I16.3): the rooms that cannot start the boiler by themselves, listed under the
// thresholds with how long each waited at full demand — information only.
import { numberOf } from "./format";
import type { HassEntity, Installation, ZoneWait } from "./types";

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
 * not known). */
export interface AloneRow {
  entityId: string;
  name: string;
  answer: "never" | "from" | "above";
  fromPercent: number | null;
  daySeconds: number | null;
  weekSeconds: number | null;
}

function waited(wait: ZoneWait | null): number | null {
  return wait && wait.known_s > 0 ? wait.waiting_s : null;
}

/** The rooms that cannot start the boiler by themselves, as the plugin judged them: "never"
 * first, then by the share they need, each by name. None without control or from an older
 * plugin. */
export function roomsNotAlone(installation: Installation): AloneRow[] {
  const zones = installation.zones_call?.zones ?? [];
  const rows: AloneRow[] = [];
  for (const zone of zones) {
    if (zone.answer !== "never" && zone.answer !== "from" && zone.answer !== "above") continue;
    rows.push({
      entityId: zone.entity_id,
      name: zone.name,
      answer: zone.answer,
      fromPercent: zone.answer === "never" ? null : zone.from_percent,
      daySeconds: waited(zone.day),
      weekSeconds: waited(zone.week),
    });
  }
  // The rooms that need most first: never, then the higher share — above it before from it.
  const rank = (row: AloneRow) =>
    row.answer === "never" ? 102 : (row.fromPercent ?? 100) + (row.answer === "above" ? 0.5 : 0);
  return rows.sort((a, b) => rank(b) - rank(a) || a.name.localeCompare(b.name));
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
