// I14.13 (the owner's decision 3): every temperature and difference the page shows is in Home
// Assistant's own unit, °C or °F. Inside, the page works in °C as the plugin does: its commands
// answer in °C (differences in kelvin); an entity's state is read in its own unit; the plugin's
// own attributes are in Home Assistant's unit, as its climate and weather entities give theirs.
import type { HassEntity } from "./types";

const UNKNOWN = new Set(["unknown", "unavailable", "none", ""]);

/** A number from a state or an attribute (as `format.numberOf`, kept here so the two modules
 * do not import each other). */
function numberOf(value: string | null | undefined): number | null {
  if (value == null || UNKNOWN.has(value)) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export type TemperatureUnit = "°C" | "°F";

let shown: TemperatureUnit = "°C";

/** Home Assistant's unit, from `hass.config.unit_system.temperature`: the page and each card
 * follow it whenever Home Assistant hands them its state. */
export function followUnit(hass?: { config?: { unit_system?: { temperature?: string } } }): void {
  shown = hass?.config?.unit_system?.temperature === "°F" ? "°F" : "°C";
}

/** The unit the page shows. */
export function temperatureUnit(): TemperatureUnit {
  return shown;
}

const F_PER_K = 9 / 5;

/** A temperature in °C in the unit shown. */
export function toShown(celsius: number): number {
  return shown === "°F" ? celsius * F_PER_K + 32 : celsius;
}

/** A temperature in the unit shown back in °C. */
export function fromShown(value: number): number {
  return shown === "°F" ? (value - 32) / F_PER_K : value;
}

/** A difference in kelvin in the unit shown: by the scale alone (5 K is 9 °F). */
export function differenceToShown(kelvin: number): number {
  return shown === "°F" ? kelvin * F_PER_K : kelvin;
}

/** A difference in the unit shown back in kelvin. */
export function differenceFromShown(value: number): number {
  return shown === "°F" ? value / F_PER_K : value;
}

/** A temperature in `unit` as °C; `null` for a unit that is no temperature's. No unit is Home
 * Assistant's own where it runs in °C, unknown where it runs in °F — a device's °C and a
 * template's °F cannot be told apart (I14.2). */
export function celsiusOf(value: number | null | undefined, unit: unknown): number | null {
  if (value == null || !Number.isFinite(value)) return null;
  const own = unit == null || unit === "" ? (shown === "°C" ? "°C" : null) : unit;
  if (own === "°C" || own === "C") return value;
  if (own === "°F" || own === "F") return (value - 32) / F_PER_K;
  if (own === "K") return value - 273.15;
  return null;
}

/** An entity's state as °C, read in the entity's own unit. */
export function entityCelsius(entity: HassEntity | undefined): number | null {
  return entity ? celsiusOf(numberOf(entity.state), entity.attributes.unit_of_measurement) : null;
}

/** A number one of the plugin's attributes holds — in Home Assistant's unit — or a climate's,
 * a water heater's or a weather entity's (`unit` its own where it states one), as °C. */
export function attributeCelsius(value: unknown, unit?: unknown): number | null {
  const number = typeof value === "number" ? value : numberOf(typeof value === "string" ? value : null);
  return celsiusOf(number, unit ?? shown);
}

/** A weather entity's temperature as °C, in its own `temperature_unit`. */
export function weatherCelsius(weather: HassEntity | undefined): number | null {
  return weather ? attributeCelsius(weather.attributes.temperature, weather.attributes.temperature_unit) : null;
}
