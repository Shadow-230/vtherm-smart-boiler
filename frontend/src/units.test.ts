// I14.13: the page in Home Assistant's own unit — each test in °F, then back to °C.
import { afterEach, describe, expect, it } from "vitest";
import { axisTicks, boundOf, fromBound, savedChanges, toBound, whereNow } from "./curve";
import { formatDifference, formatTemperature } from "./format";
import { differenceKelvin, shownSetpoint } from "./hot-water";
import { localize } from "./localize";
import { liveView } from "./live";
import { shownSeries, temperatures } from "./timeline";
import type { CurveSettings, HassEntity, Installation } from "./types";
import {
  attributeCelsius,
  celsiusOf,
  differenceFromShown,
  entityCelsius,
  followUnit,
  fromShown,
  temperatureUnit,
  toShown,
  weatherCelsius,
} from "./units";
import { shownWeek } from "./use";

const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

afterEach(() => followUnit());

describe("Home Assistant's unit", () => {
  it("follows Home Assistant, °C by default", () => {
    expect(temperatureUnit()).toBe("°C");
    followUnit(FAHRENHEIT);
    expect(temperatureUnit()).toBe("°F");
    followUnit({ config: {} });
    expect(temperatureUnit()).toBe("°C");
  });

  it("converts a temperature as a temperature and a difference by the scale", () => {
    followUnit(FAHRENHEIT);
    expect(toShown(20)).toBe(68);
    expect(fromShown(212)).toBeCloseTo(100);
    expect(differenceFromShown(9)).toBeCloseTo(5);
    expect(formatTemperature(45, "en")).toBe("113.0 °F");
    expect(formatTemperature(-15, "en", 0)).toBe("5 °F");
    expect(formatDifference(3, "pl")).toBe("5,4 °F");
    expect(formatDifference(null, "en")).toBe("—");
  });

  it("reads each entity in its own unit; none is unknown in °F, °C in °C", () => {
    expect(celsiusOf(20, undefined)).toBe(20);
    followUnit(FAHRENHEIT);
    expect(celsiusOf(68, "°F")).toBeCloseTo(20);
    expect(celsiusOf(20, "°C")).toBe(20);
    expect(celsiusOf(293.15, "K")).toBeCloseTo(20);
    expect(celsiusOf(68, undefined)).toBeNull();
    expect(celsiusOf(5, "bar")).toBeNull();
    expect(celsiusOf(null, "°C")).toBeNull();
    expect(entityCelsius(entity("sensor.flow", "122", { unit_of_measurement: "°F" }))).toBeCloseTo(50);
    expect(entityCelsius(entity("sensor.flow", "unavailable", { unit_of_measurement: "°F" }))).toBeNull();
    expect(entityCelsius(undefined)).toBeNull();
    // The plugin's attributes and a weather entity's temperature in Home Assistant's unit.
    expect(attributeCelsius(113)).toBeCloseTo(45);
    expect(attributeCelsius("113")).toBeCloseTo(45);
    expect(weatherCelsius(entity("weather.home", "sunny", { temperature: 41, temperature_unit: "°F" }))).toBeCloseTo(5);
    expect(weatherCelsius(entity("weather.home", "sunny", { temperature: 5, temperature_unit: "°C" }))).toBe(5);
    expect(weatherCelsius(undefined)).toBeNull();
  });
});

describe("the page's parts in °F", () => {
  const installation = {
    entry_id: "e1",
    title: "Boiler",
    boiler: { type: null, dhw: "storage", condensing: true },
    circuits: [],
    signals: { flow: "sensor.flow", return: "sensor.return", outdoor: "sensor.outdoor", dhw_setpoint: "sensor.dhw_set" },
    weather: null,
    entities: { control_setpoint: "sensor.setpoint" },
    curve: null,
    short_burn_min: 10,
  } as Installation;

  it("shows the tiles in °F, whatever unit each entity reports", () => {
    followUnit(FAHRENHEIT);
    const states = [
      entity("sensor.setpoint", "113", { unit_of_measurement: "°F", requested: 113, read_back: 113.2 }),
      entity("sensor.flow", "50", { unit_of_measurement: "°C" }), // an entity in its own °C
      entity("sensor.return", "104", { unit_of_measurement: "°F" }),
      entity("sensor.outdoor", "23", { unit_of_measurement: "°F" }),
    ];
    const view = liveView({
      installation,
      states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
      language: "en",
      t: (key, values) => localize("en", key, values),
      stateText: (e) => e.state,
    });
    const tile = (key: string) => view.tiles.find((t) => t.key === key);
    expect(tile("water")?.value).toBe("113.0 °F");
    expect(tile("water")?.detail).toBe(localize("en", "tiles.water_confirmed"));
    expect(tile("flow")?.value).toBe("122.0 °F");
    expect(tile("return")?.value).toBe("104.0 °F");
    expect(tile("return")?.detail).toBe("below 131 °F — the boiler condenses");
    expect(tile("outdoor")?.value).toBe("23.0 °F");
  });

  it("puts the curve's ticks on round °F, the shift and ramp in °F, a save in the form's unit", () => {
    followUnit(FAHRENHEIT);
    expect(axisTicks(20, 80, 10).map((t) => t.label)).toEqual([80, 100, 120, 140, 160]);
    expect(axisTicks(20, 80, 10)[0].at).toBeCloseTo(26.67, 2);
    const outdoor = axisTicks(-20, 20, 10).map((t) => t.label);
    expect(outdoor).toEqual([0, 20, 40, 60]);
    expect(outdoor.some((v) => Object.is(v, -0))).toBe(false);
    const settings: CurveSettings = {
      slope: 1, shift: 2.37, room: 20, design_outdoor: -15, design_flow: 57,
      hard_min: 20, hard_max: 70, circuit_max: null, boiler_max: null,
      comfort_correction: false, correction_max_k: 3, advanced: true, ramp_k_per_min: 1,
      page: {
        slope: { min: 0.2, max: 4, step: 0.05, unit: null, value: 1 },
        shift: { min: -27, max: 27, step: 1, unit: "°F", value: 4 },
        ramp_k_per_min: { min: 0.2, max: 18, step: 0.1, unit: "°F/min", value: 1.8 },
      },
    };
    const shift = boundOf(settings, "shift");
    expect(toBound(5, shift)).toBe(9);
    expect(fromBound(9, shift)).toBe(5);
    expect(toBound(1.1, boundOf(settings, "slope"))).toBe(1.1);
    // Only what changed is sent, in the form's unit; the shift left alone is not sent.
    const draft = { slope: 1.1, shift: 2.37, ramp_k_per_min: fromBound(0.9, boundOf(settings, "ramp_k_per_min")) };
    expect(savedChanges(settings, draft)).toEqual({ slope: 1.1, ramp_k_per_min: 0.9 });
    expect(savedChanges(settings, { ...draft, shift: fromBound(4, shift) })).toMatchObject({ shift: 4 });
    // An older plugin sends no bounds: the curve's own, in °F.
    const { page: _page, ...older } = settings;
    expect(boundOf(older, "shift")).toEqual({ min: -27, max: 27, step: 1, unit: "°F" });
    // "Where we are" from the control state's attributes, in Home Assistant's unit.
    const where = whereNow(entity("sensor.control_state", "heating", { curve_outdoor: 41, target: 113 }));
    expect(where?.outdoor).toBeCloseTo(5);
    expect(where?.water).toBeCloseTo(45);
  });

  it("reads the day's history in each entity's unit and draws it in °F", () => {
    followUnit(FAHRENHEIT);
    const samples = [
      { t: 0, state: "50", attributes: { unit_of_measurement: "°C" } },
      { t: 1, state: "131", attributes: { unit_of_measurement: "°F" } },
      { t: 2, state: "unavailable", attributes: { unit_of_measurement: "°F" } },
    ];
    const series = temperatures(samples);
    expect(series[0][1]).toBe(50);
    expect(series[1][1]).toBeCloseTo(55);
    expect(series[2][1]).toBeNull();
    expect(shownSeries(series).map(([, v]) => (v == null ? null : Math.round(v)))).toEqual([122, 131, null]);
    expect(temperatures([{ t: 0, state: "heating", attributes: { requested: 113 } }], "requested")[0][1]).toBeCloseTo(45);
  });

  it("shows the weeks' gas per °F degree-day, as the sensors do", () => {
    followUnit(FAHRENHEIT);
    const week = { start: 0, end: 1, days: 7, gas: 90, degree_days: 100, per_degree_day: 0.9, low: 0.8, high: null };
    expect(shownWeek(week)).toMatchObject({ degree_days: 180, per_degree_day: 0.5, high: null });
    expect(shownWeek(week).low).toBeCloseTo(0.444, 3);
    expect(shownWeek({ ...week, degree_days: null, per_degree_day: null })).toMatchObject({
      degree_days: null, per_degree_day: null,
    });
  });

  it("reads the hot water's setpoint and switch-on difference in their own units", () => {
    followUnit(FAHRENHEIT);
    const states = { "sensor.dhw_set": entity("sensor.dhw_set", "131", { unit_of_measurement: "°F" }) };
    expect(shownSetpoint(installation, states).value).toBeCloseTo(55);
    expect(differenceKelvin(entity("number.hyst", "9", { unit_of_measurement: "°F" }))).toBeCloseTo(5);
    expect(differenceKelvin(entity("number.hyst", "5", { unit_of_measurement: "°C" }))).toBe(5);
    expect(differenceKelvin(entity("number.hyst", "9"))).toBeCloseTo(5); // none: Home Assistant's
    expect(differenceKelvin(entity("number.hyst", "unknown"))).toBeNull();
  });
});
