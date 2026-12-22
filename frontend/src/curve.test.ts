import { describe, expect, it } from "vitest";
import {
  OUTDOOR_LIMIT, boilerWaterNow, boundOf, chartAcross, chartFor, curveOff, curveOutdoorNow, designWater,
  draftChanges, drawable, draftOf, dragTo,
  pageParameters, pastBoiler, pastDecisions, pastEntities, pastSources, pathOf, place, savedValue, stepped,
  steppedSlope, ticks, waterAt, waterBounds, whereNow,
  type Chart,
} from "./curve";
import { parseHistory } from "./timeline";
import type { CurveSettings, HassEntity, Installation } from "./types";

const SETTINGS: CurveSettings = {
  slope: 1, shift: 0, room: 20, design_outdoor: -15, design_flow: 55,
  hard_min: 20, hard_max: 70, circuit_max: null, boiler_max: null, advanced: false,
};

function state(attributes: Record<string, unknown>, value = "heating"): HassEntity {
  return { entity_id: "sensor.control_state", state: value, attributes, last_changed: "", last_updated: "" };
}

describe("the chart", () => {
  it("reaches past the design frost and the highest water", () => {
    expect(chartFor(SETTINGS)).toEqual({ outdoorFrom: -20, outdoorTo: 20, waterFrom: 15, waterTo: 75 });
    expect(chartFor({ ...SETTINGS, design_outdoor: -22, hard_max: 80 })).toMatchObject({
      outdoorFrom: -30, waterTo: 85,
    });
  });

  // N24: the axis ran 20–90 °C with a "highest 90 °C" line while the curve flattened at the
  // boiler's 65 °C; the circuit had no maximum of its own (70 °C applies).
  it("bounds the water by what control applies: the lowest, and the lowest of the caps", () => {
    const owner = { ...SETTINGS, hard_max: 90, circuit_max: 70, boiler_max: 65 };
    expect(waterBounds(owner)).toEqual({ lowest: 20, highest: 65 });
    expect(chartFor(owner)).toMatchObject({ waterFrom: 15, waterTo: 70 });
    const floor = { ...SETTINGS, hard_max: 90, circuit_max: 40, boiler_max: 80, design_flow: 38 };
    expect(waterBounds(floor).highest).toBe(40);
    expect(chartFor(floor)).toMatchObject({ waterTo: 45 });
    expect(waterBounds({ ...SETTINGS, hard_max: 90 }).highest).toBe(90); // no other cap sent
    expect(chartFor({ ...SETTINGS, hard_min: 30 }).waterFrom).toBe(25);
    // A design point above the highest stays on the chart, where it can be dragged back.
    expect(chartFor({ ...owner, design_flow: 72 }).waterTo).toBe(80);
  });

  // The owner's decision of 2026-11-30: a standard boiler without its manual's lowest water —
  // the plugin sends none, and the page shows "—" instead of the 20 °C that only stands in.
  it("has no lowest where none is entered, and the chart starts below the room reference", () => {
    const none = { ...SETTINGS, hard_min: null };
    expect(waterBounds(none)).toEqual({ lowest: null, highest: 70 });
    expect(chartFor(none)).toMatchObject({ waterFrom: 15, waterTo: 75 });
  });

  // W30 (plan-w30-curve-axes.md): the usual axes — colder on the left, warmer on the right, the water
  // up, so the curve falls to the right (the owner, 2026-12-15).
  it("places points colder to the left and warmer to the right, the water up: the curve falls to the right", () => {
    const chart = { outdoorFrom: -20, outdoorTo: 20, waterFrom: 15, waterTo: 75 };
    expect(place(chart, -20, 75)).toEqual({ x: 0, y: 0 });
    expect(place(chart, 20, 15)).toEqual({ x: 1, y: 1 });
    expect(place(chart, 0, 45).x).toBeCloseTo(0.5, 10);
    expect(place(chart, 0, 45).y).toBeCloseTo(0.5, 10);
    expect(pathOf(chart, [[-20, 75], [0, 45]], 1000, 280)).toBe("M0.0 0.0L500.0 140.0");
    expect(pathOf(chart, [], 1000, 280)).toBe("");
  });

  it("places 0 °C and the design frost by the chart's own cold end", () => {
    const chart = chartFor({ ...SETTINGS, design_outdoor: -22 }); // -30…+20
    expect(chart).toMatchObject({ outdoorFrom: -30, outdoorTo: 20 });
    expect(place(chart, 0, 45).x).toBeCloseTo(0.6, 10);
    expect(place(chart, -22, 45).x).toBeCloseTo(0.16, 10);
    // The water's share is the water axis' alone: the same water, the same y, whatever the outdoors.
    expect(place(chart, -22, 45).y).toBe(place(chart, 15, 45).y);
    expect(place(chart, 0, 60).y).toBeLessThan(place(chart, 0, 30).y); // warmer water higher up
  });

  it("draws a falling curve down to the right, one point as one M, none as nothing", () => {
    const chart = chartFor(SETTINGS);
    const path = pathOf(chart, [[-20, 66], [0, 45], [20, 20]], 1000, 280);
    const numbers = [...path.matchAll(/[ML]([\d.]+) ([\d.]+)/g)].map((m) => [Number(m[1]), Number(m[2])]);
    expect(numbers).toHaveLength(3);
    expect(numbers[0][0]).toBe(0);
    expect(numbers[2][0]).toBe(1000);
    expect(numbers[0][1]).toBeLessThan(numbers[1][1]);
    expect(numbers[1][1]).toBeLessThan(numbers[2][1]); // y grows to the right: lower on the screen
    expect(pathOf(chart, [[0, 45]], 1000, 280)).toBe("M500.0 140.0");
    expect(pathOf(chart, [[0, 45]], 1000, 280)).not.toContain("L");
  });

  it("does not clamp: a point past the chart's ends falls outside it", () => {
    const chart = chartFor(SETTINGS);
    expect(place(chart, 25, 45).x).toBeGreaterThan(1);
    expect(place(chart, -35, 45).x).toBeLessThan(0);
    expect(place(chart, 20.5, 45).x).toBeGreaterThan(1);
  });

  it("puts ticks on round values", () => {
    expect(ticks(-20, 20, 10)).toEqual([-20, -10, 0, 10, 20]);
    expect(ticks(15, 75, 10)).toEqual([20, 30, 40, 50, 60, 70]);
  });
});

describe("where we are", () => {
  it("is the decided water at the curve's outdoor temperature", () => {
    expect(whereNow(state({ curve_outdoor: 3.8, target: 41.1 }))).toEqual({
      outdoor: 3.8, water: 41.1,
    });
  });
  it("is nowhere before a decision", () => {
    expect(whereNow(state({ curve_outdoor: null, target: 41 }))).toBeNull();
    expect(whereNow(state({ curve_outdoor: 3, target: null }))).toBeNull();
    expect(whereNow(undefined)).toBeNull();
  });
});

describe("the last days' decisions", () => {
  const hour = 3600;
  const control = { control: "sensor.control_state" };
  it("keeps one heating decision an hour, carrying attributes forward", () => {
    // An older recording, or one without the confirmed setpoint: the decided water.
    const dots = pastDecisions(
      parseHistory({
        "sensor.control_state": [
          { s: "heating", a: { curve_outdoor: 2, target: 44 }, lu: 10 * hour },
          { s: "heating", lu: 10 * hour + 600 }, // the same hour
          { s: "idle", a: { curve_outdoor: 3, target: 43 }, lu: 11 * hour },
          { s: "heating", lu: 12 * hour }, // the attributes of the state before
          { s: "heating", a: { curve_outdoor: null, target: 40 }, lu: 13 * hour },
          { s: "heating", a: { curve_outdoor: 6, target: 39.5 }, lu: 14 * hour },
        ],
      }),
      control,
    );
    expect(dots).toEqual([[2, 44], [3, 43], [6, 39.5]]);
  });

  // I15.2: the recorder keeps no decided water (it changes too often); the dots read the setpoint
  // the boiler confirmed, else the one it reported — before, Home Assistant showed none.
  it("reads the water the boiler confirmed then, as the recorder keeps it", () => {
    const history = parseHistory({
      "sensor.control_state": [
        { s: "heating", a: { curve_outdoor: 2 }, lu: 10 * hour },
        { s: "heating", a: { curve_outdoor: 1 }, lu: 11 * hour + 60 },
        { s: "heating", a: { curve_outdoor: 0 }, lu: 12 * hour + 60 },
      ],
      "sensor.control_setpoint": [
        { s: "44.0", a: { unit_of_measurement: "°C" }, lu: 10 * hour - 30 },
        { s: "unknown", lu: 11 * hour },
        { s: "46.5", lu: 12 * hour },
      ],
      "sensor.ch_setpoint": [{ s: "45.5", a: { unit_of_measurement: "°C" }, lu: 9 * hour }],
    });
    const sources = { ...control, setpoint: "sensor.control_setpoint" };
    expect(pastDecisions(history, sources)).toEqual([[2, 44], [0, 46.5]]);
    // Not confirmed at 11:01: the heating setpoint the boiler reported then.
    expect(pastDecisions(history, { ...sources, boilerSetpoint: "sensor.ch_setpoint" })).toEqual([
      [2, 44], [1, 45.5], [0, 46.5],
    ]);
    expect(pastDecisions(history, {})).toEqual([]); // no control state
  });
});

describe("with control not setting the water (I15.2)", () => {
  const hour = 3600;
  it("reads the outdoor temperature the curve would use now, control on or off", () => {
    expect(curveOutdoorNow(state({ curve_outdoor_now: -10.3 }, "disabled"))).toBe(-10.3);
    expect(curveOutdoorNow(state({ curve_outdoor_now: null }, "disabled"))).toBeNull();
    expect(curveOutdoorNow(state({}, "disabled"))).toBeNull(); // an older plugin
    expect(curveOutdoorNow(undefined)).toBeNull();
  });

  it("reads the boiler's own water: the setpoint it reports, else control's read-back", () => {
    const entity = (state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
      entity_id: "x", state, attributes, last_changed: "", last_updated: "",
    });
    const reported = entity("55.2", { unit_of_measurement: "°C" });
    const readBack = entity("unknown", { read_back: 54.9 });
    expect(boilerWaterNow(reported, readBack)).toBe(55.2);
    expect(boilerWaterNow(entity("unavailable"), readBack)).toBe(54.9);
    expect(boilerWaterNow(undefined, readBack)).toBe(54.9);
    expect(boilerWaterNow(undefined, entity("unknown", { read_back: null }))).toBeNull();
    expect(boilerWaterNow(undefined, undefined)).toBeNull();
  });

  it("puts the curve's water at that outdoor temperature beside the boiler's own", () => {
    const points: [number, number][] = [[-20, 65], [-10, 55], [0, 45], [20, 25]];
    expect(curveOff(-10.3, points, 55.2)).toEqual({ outdoor: -10.3, water: expect.closeTo(55.3, 5), boiler: 55.2 });
    expect(curveOff(-10.3, points, null)).toMatchObject({ water: expect.closeTo(55.3, 5), boiler: null });
    // Off the curve's points, or no outdoor temperature: the boiler's water alone; nothing at all.
    expect(curveOff(25, points, 40)).toEqual({ outdoor: 25, water: null, boiler: 40 });
    expect(curveOff(null, points, 40)).toEqual({ outdoor: null, water: null, boiler: 40 });
    expect(curveOff(-10, null, 40)).toEqual({ outdoor: -10, water: null, boiler: 40 });
    expect(curveOff(25, points, null)).toBeNull();
    expect(curveOff(null, points, null)).toBeNull();
  });

  it("reads the last days' dots from the entities the installation names", () => {
    const installation = {
      entities: { control_state: "sensor.control_state", control_setpoint: "sensor.control_setpoint" },
      signals: {
        ch_setpoint: "sensor.ch", outdoor: "sensor.outdoor", flame: "binary_sensor.flame",
        dhw_active: "binary_sensor.dhw", ch_active: "binary_sensor.ch_active",
      },
      weather: null,
    } as unknown as Installation;
    const sources = pastSources(installation);
    expect(sources).toEqual({
      control: "sensor.control_state", setpoint: "sensor.control_setpoint", boilerSetpoint: "sensor.ch",
      outdoor: "sensor.outdoor", weather: undefined, flame: "binary_sensor.flame", hotWater: "binary_sensor.dhw",
      heating: "binary_sensor.ch_active",
    });
    expect(pastEntities({ ...sources, setpoint: "sensor.ch" })).toEqual([
      "sensor.control_state", "sensor.ch", "sensor.outdoor", "binary_sensor.flame", "binary_sensor.dhw",
      "binary_sensor.ch_active",
    ]);
  });

  // The boiler's own setpoints against the outdoor temperature: at most one an hour, only while
  // it heated the rooms and control left the water to it.
  const day = () => ({
    "sensor.control_state": [
      { s: "disabled", lu: 0 },
      { s: "heating", lu: 5 * hour }, // control on from 05:00 to 06:00: not the boiler's own
      { s: "disabled", lu: 6 * hour },
    ],
    "sensor.ch": [
      { s: "40.0", a: { unit_of_measurement: "°C" }, lu: 0 },
      { s: "52.5", lu: 2 * hour + 1200 },
      { s: "60.0", lu: 3 * hour + 1200 }, // hot water: a tank's charge
      { s: "48.0", lu: 4 * hour + 600 },
    ],
    "sensor.outdoor": [
      { s: "2.0", a: { unit_of_measurement: "°C" }, lu: 0 },
      { s: "-1.5", lu: 2 * hour },
    ],
    "binary_sensor.flame": [
      { s: "on", lu: 1 * hour + 300 }, // 01:05, heating
      { s: "off", lu: 1 * hour + 900 },
      { s: "on", lu: 1 * hour + 1800 }, // the same hour
      { s: "off", lu: 1 * hour + 2400 },
      { s: "on", lu: 2 * hour + 1500 }, // 02:25, the setpoint since 02:20
      { s: "off", lu: 2 * hour + 2000 },
      { s: "on", lu: 3 * hour + 1500 }, // 03:25, hot water: none
      { s: "off", lu: 3 * hour + 2000 },
      { s: "on", lu: 5 * hour + 600 }, // 05:10, under control: none
      { s: "off", lu: 5 * hour + 1200 },
      { s: "on", lu: 6 * hour + 600 }, // 06:10
      { s: "off", lu: 6 * hour + 1200 },
    ],
    "binary_sensor.dhw": [
      { s: "off", lu: 0 },
      { s: "on", lu: 3 * hour + 1400 },
      { s: "off", lu: 3 * hour + 2100 },
    ],
  });
  const sources = {
    control: "sensor.control_state", boilerSetpoint: "sensor.ch", outdoor: "sensor.outdoor",
    flame: "binary_sensor.flame", hotWater: "binary_sensor.dhw",
  };

  it("draws the boiler's own setpoint while it heated the rooms, at most one an hour", () => {
    expect(pastBoiler(parseHistory(day()), sources)).toEqual([[2, 40], [-1.5, 52.5], [-1.5, 48]]);
  });

  it("tells the boiler heated the rooms by its central heating, where that is picked", () => {
    const history = parseHistory({
      ...day(),
      "binary_sensor.ch_active": [
        { s: "off", lu: 0 },
        { s: "on", lu: 2 * hour + 1500 }, // only the burn at 02:25 heated the rooms
        { s: "off", lu: 2 * hour + 2000 },
      ],
    });
    expect(pastBoiler(history, { ...sources, heating: "binary_sensor.ch_active" })).toEqual([[-1.5, 52.5]]);
  });

  it("reads the weather's temperature without an outdoor sensor", () => {
    const { "sensor.outdoor": _sensor, ...rest } = day();
    const history = parseHistory({
      ...rest,
      "weather.home": [{ s: "cloudy", a: { temperature: 28.4, temperature_unit: "°F" }, lu: 0 }],
    });
    const dots = pastBoiler(history, { ...sources, outdoor: undefined, weather: "weather.home" });
    expect(dots).toHaveLength(3);
    for (const [outdoor] of dots) expect(outdoor).toBeCloseTo(-2, 9); // 28.4 °F
    expect(dots.map(([, w]) => w)).toEqual([40, 52.5, 48]);
  });

  it("draws none without the boiler's setpoint, without a sign it heated, or under control", () => {
    const history = parseHistory(day());
    expect(pastBoiler(history, { ...sources, boilerSetpoint: undefined })).toEqual([]);
    expect(pastBoiler(history, { ...sources, flame: undefined })).toEqual([]);
    expect(pastBoiler(history, { ...sources, control: undefined })).toEqual([]);
    const controlled = parseHistory({ ...day(), "sensor.control_state": [{ s: "heating", lu: 0 }] });
    expect(pastBoiler(controlled, sources)).toEqual([]);
  });
});

describe("dragging the point at the hardest frost (I14.11)", () => {
  const chart = chartFor(SETTINGS);
  it("sits at the water the slope and shift give there", () => {
    expect(designWater(SETTINGS, { slope: 1, shift: 0 })).toBe(55);
    expect(designWater(SETTINGS, { slope: 0.6, shift: 2.5 })).toBeCloseTo(43.5);
  });
  it("changes the slope on the form's steps, the shift kept", () => {
    const at = place(chart, -15, 47.3);
    expect(dragTo(chart, at.y, SETTINGS, { slope: 1, shift: 2 })).toEqual({ slope: 0.7 });
  });
  it("stays within the form's bounds", () => {
    expect(dragTo(chart, 2, SETTINGS, { slope: 1, shift: 0 })).toEqual({ slope: 0.2 });
    expect(steppedSlope(9)).toBe(4);
    expect(steppedSlope(1.234)).toBe(1.25);
  });
});

describe("reading the water off the points", () => {
  const points: [number, number][] = [[-10, 50], [0, 40], [10, 30]];
  it("interpolates between points", () => {
    expect(waterAt(points, -5)).toBe(45);
    expect(waterAt(points, 10)).toBe(30);
  });
  it("gives nothing outside them", () => {
    expect(waterAt(points, 15)).toBeNull();
    expect(waterAt([], 0)).toBeNull();
    expect(waterAt([[0, 40], [0, 40]], 0)).toBe(40);
  });
});

// I14.12: the page changes the curve's slope and shift, and at the advanced level control's ramp
// and decision interval — what the plugin's view offers, on the settings' bounds and steps.
describe("the page's numbers (I14.12)", () => {
  const PAGE = {
    slope: { min: 0.2, max: 4, step: 0.05, unit: null },
    shift: { min: -15, max: 15, step: 0.5, unit: "°C" },
    ramp_k_per_min: { min: 0.1, max: 10, step: 0.1, unit: "K/min" },
    decision_interval_min: { min: 1, max: 30, step: 1, unit: "min" },
  };
  const ADVANCED = { ...SETTINGS, page: PAGE, ramp_k_per_min: 1, decision_interval_min: 5 };

  it("offers what the plugin's view names, in the page's order", () => {
    expect(pageParameters(ADVANCED)).toEqual(["slope", "shift", "ramp_k_per_min", "decision_interval_min"]);
    const simple = { ...ADVANCED, page: { shift: PAGE.shift, slope: PAGE.slope } };
    expect(pageParameters(simple)).toEqual(["slope", "shift"]);
    expect(pageParameters(SETTINGS)).toEqual(["slope", "shift"]); // an older plugin: the curve's
  });
  it("takes each parameter's bounds from the settings, the curve's own for an older plugin", () => {
    expect(boundOf(ADVANCED, "ramp_k_per_min")).toEqual(PAGE.ramp_k_per_min);
    expect(boundOf(SETTINGS, "slope")).toEqual({ min: 0.2, max: 4, step: 0.05, unit: null });
    expect(boundOf(SETTINGS, "shift")).toEqual({ min: -15, max: 15, step: 0.5, unit: "°C" });
  });
  it("puts a value on its step, within its bounds", () => {
    expect(stepped(1.234, PAGE.slope)).toBe(1.25);
    expect(stepped(0.36, PAGE.ramp_k_per_min)).toBe(0.4);
    expect(stepped(-20, PAGE.shift)).toBe(-15);
    expect(stepped(7.6, PAGE.decision_interval_min)).toBe(8);
    expect(stepped(99, PAGE.decision_interval_min)).toBe(30);
  });
  it("drafts from the saved values and sends only what changed", () => {
    const draft = draftOf(ADVANCED);
    expect(draft).toEqual({ slope: 1, shift: 0, ramp_k_per_min: 1, decision_interval_min: 5 });
    expect(draftChanges(ADVANCED, draft)).toEqual({});
    expect(draftChanges(ADVANCED, { ...draft, shift: 1.5, ramp_k_per_min: 0.5 })).toEqual({
      shift: 1.5,
      ramp_k_per_min: 0.5,
    });
    // At the simple level the pace is not the page's: never sent, even if a draft held it.
    expect(draftChanges({ ...ADVANCED, page: { slope: PAGE.slope, shift: PAGE.shift } }, draft)).toEqual({});
  });
  it("reads a value the settings hold, none where they hold none", () => {
    expect(savedValue(ADVANCED, "ramp_k_per_min")).toBe(1);
    expect(savedValue({ ...ADVANCED, ramp_k_per_min: null }, "ramp_k_per_min")).toBeNull();
    expect(savedValue(SETTINGS, "decision_interval_min")).toBeNull();
  });
});

// W30: a drawn axis that reaches the warmest mark and the coldest, in steps of 5 °C, never past
// ±40 °C — the drawing only; the plugin is asked for the same points.
describe("the stretched axis", () => {
  const chart = chartFor(SETTINGS); // -20…+20, water 15…75
  const stretched = (outdoors: number[], from: Chart = chart) => chartAcross(from, outdoors);

  it("fixes the limit at ±40 °C", () => {
    expect(OUTDOOR_LIMIT).toBe(40);
  });

  it("gives the chart back unchanged where there are no marks or all lie inside", () => {
    expect(stretched([])).toEqual(chart);
    expect(stretched([0, 10, -10])).toEqual(chart);
    expect(stretched([20])).toEqual(chart); // exactly at the warm end
    expect(stretched([-20])).toEqual(chart); // exactly at the cold end
    expect(stretched([20, -20, 3.4])).toEqual(chart);
  });

  it("moves the warm end to the next 5 °C step past the warmest mark, never onto the edge", () => {
    expect(stretched([23])).toEqual({ ...chart, outdoorTo: 25 });
    expect(stretched([25])).toEqual({ ...chart, outdoorTo: 30 });
    expect(stretched([26])).toEqual({ ...chart, outdoorTo: 30 });
    expect(stretched([20.1])).toEqual({ ...chart, outdoorTo: 25 });
    expect(stretched([21, 26, 24])).toEqual({ ...chart, outdoorTo: 30 }); // the warmest decides
  });

  it("moves the cold end likewise for a mark colder than the chart's start", () => {
    expect(stretched([-23])).toEqual({ ...chart, outdoorFrom: -25 });
    expect(stretched([-25])).toEqual({ ...chart, outdoorFrom: -30 });
    expect(stretched([-28])).toEqual({ ...chart, outdoorFrom: -30 });
    expect(stretched([-20.1])).toEqual({ ...chart, outdoorFrom: -25 });
    expect(stretched([-23, -33])).toEqual({ ...chart, outdoorFrom: -35 });
    // Marks inside a chart that already reaches colder do not move it.
    const frosty = chartFor({ ...SETTINGS, design_outdoor: -22 }); // from -30
    expect(stretched([-28], frosty)).toEqual(frosty);
    expect(stretched([-33], frosty)).toEqual({ ...frosty, outdoorFrom: -35 });
  });

  it("moves both ends at once", () => {
    expect(stretched([23, -23])).toEqual({ ...chart, outdoorFrom: -25, outdoorTo: 25 });
    expect(stretched([26, 0, -28])).toEqual({ ...chart, outdoorFrom: -30, outdoorTo: 30 });
  });

  it("stops at +40 and -40 °C", () => {
    expect(stretched([60])).toEqual({ ...chart, outdoorTo: 40 });
    expect(stretched([-70])).toEqual({ ...chart, outdoorFrom: -40 });
    expect(stretched([40])).toEqual({ ...chart, outdoorTo: 40 });
    expect(stretched([-40])).toEqual({ ...chart, outdoorFrom: -40 });
    expect(stretched([1000, -1000])).toEqual({ ...chart, outdoorFrom: -40, outdoorTo: 40 });
    expect(stretched([37])).toEqual({ ...chart, outdoorTo: 40 }); // 35 + 5
  });

  it("leaves NaN and infinite marks out", () => {
    expect(stretched([Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, 22])).toEqual({
      ...chart, outdoorTo: 25,
    });
    expect(stretched([Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY])).toEqual(chart);
    expect(stretched([Number.POSITIVE_INFINITY])).toEqual(chart);
    expect(stretched([Number.NEGATIVE_INFINITY])).toEqual(chart);
    expect(stretched([Number.NaN])).toEqual(chart);
  });

  it("gives back a chart whose own range is inverted, empty or not a number, and does not throw", () => {
    const inverted = { ...chart, outdoorFrom: 20, outdoorTo: -20 };
    expect(stretched([30], inverted)).toEqual(inverted);
    expect(stretched([-30], inverted)).toEqual(inverted);
    const empty = { ...chart, outdoorFrom: 5, outdoorTo: 5 };
    expect(stretched([30], empty)).toEqual(empty);
    for (const bad of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      expect(stretched([30], { ...chart, outdoorTo: bad })).toEqual({ ...chart, outdoorTo: bad });
      expect(stretched([-30], { ...chart, outdoorFrom: bad })).toEqual({ ...chart, outdoorFrom: bad });
    }
    expect(() => stretched([30], { ...chart, outdoorFrom: Number.NaN, outdoorTo: Number.NaN })).not.toThrow();
  });

  it("keeps the ends in order and the water range untouched, and does not change what it was given", () => {
    const given = Object.freeze({ ...chart });
    for (const marks of [[], [26], [-28], [60, -70], [Number.NaN], [23, -23]]) {
      const out = chartAcross(given, marks);
      expect(out.outdoorFrom).toBeLessThan(out.outdoorTo);
      expect(out.waterFrom).toBe(chart.waterFrom);
      expect(out.waterTo).toBe(chart.waterTo);
    }
    expect(given).toEqual(chart);
  });

  it("puts a stretched mark inside the drawn chart, off the edge", () => {
    for (const mark of [20.1, 23, 25, 26, 34.9, 39, -20.1, -23, -25, -28, -39]) {
      const x = place(stretched([mark]), mark, 45).x;
      expect(x).toBeGreaterThan(0);
      expect(x).toBeLessThan(1);
    }
  });
});

describe("what can be drawn", () => {
  it("takes a finite outdoor temperature from -40 to +40 °C", () => {
    for (const v of [-40, -28, 0, 20, 26, 39.9, 40]) expect(drawable(v)).toBe(true);
  });

  it("leaves out a broken sensor's value: beyond ±40 °C, NaN, infinite", () => {
    for (const v of [40.1, 55, 1000, -40.1, -55, Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      expect(drawable(v)).toBe(false);
    }
  });
});
