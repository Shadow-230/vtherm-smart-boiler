// Numbers as the user's language writes them ("41,1" in Polish), and entity states read as numbers.
// I14.13: temperatures and differences in Home Assistant's own unit (`units.ts`).
import { differenceToShown, temperatureUnit, toShown } from "./units";

const UNKNOWN = new Set(["unknown", "unavailable", "none", ""]);

/** The number an entity's state holds; `null` for unknown, unavailable or anything else. */
export function numberOf(state: string | undefined | null): number | null {
  if (state == null || UNKNOWN.has(state)) return null;
  const value = Number(state);
  return Number.isFinite(value) ? value : null;
}

/** W38-D2: whether `value` is an entity id the user picked — a string with content other than
 * blanks. A missing key, an empty or blank string, or anything that is no string (an older or
 * broken answer of the plugin) counts as none. One rule for the modulation card, the day widget,
 * Boiler now's "Modulation" row and the recorder's read, so they always agree. */
export function pickedId(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

/** `value` with `digits` decimals in `language`'s own way, one that rounds to zero without a minus
 * sign; "—" for no value. */
export function formatNumber(value: number | null | undefined, language: string, digits = 1): string {
  if (value == null || !Number.isFinite(value)) return "—";
  if (Number(value.toFixed(digits)) === 0) value = 0;
  try {
    return new Intl.NumberFormat(language, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    }).format(value);
  } catch {
    return value.toFixed(digits);
  }
}

/** A temperature in °C as the page shows it: in Home Assistant's unit, one decimal. */
export function formatTemperature(value: number | null | undefined, language: string, digits = 1): string {
  return value == null || !Number.isFinite(value)
    ? "—"
    : `${formatNumber(toShown(value), language, digits)} ${temperatureUnit()}`;
}

/** A difference in kelvin as the page shows it: in Home Assistant's unit (5 K is 9 °F). */
export function formatDifference(value: number | null | undefined, language: string, digits = 1): string {
  return value == null || !Number.isFinite(value)
    ? "—"
    : `${formatNumber(differenceToShown(value), language, digits)} ${temperatureUnit()}`;
}
