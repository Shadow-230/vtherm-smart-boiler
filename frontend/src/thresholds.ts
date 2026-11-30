// VT's central boiler's two thresholds on the Boiler page (docs/en/development/plans/plan-0.2-i14.md,
// I14.12; the owner's note 30): VT starts the boiler when its count of heating devices that are on,
// or their total power, reaches one of them. Both are VT's own `number` entities, picked in the
// plugin's settings; the page shows them and an administrator changes them through Home
// Assistant's `number.set_value`, as a dashboard card would. The plugin reads neither.
import { numberOf } from "./format";
import type { HassEntity, Installation } from "./types";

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
