import { describe, expect, it } from "vitest";
import {
  boilerWaterNow, boundOf, chartFor, correctionShown, curveOff, curveOutdoorNow, designWater, draftChanges,
  draftOf, dragTo,
  pageParameters, pastBoiler, pastDecisions, pastEntities, pastSources, pathOf, place, savedValue, stepped,
  steppedSlope, ticks, waterAt, waterBounds, whereNow,
} from "./curve";
import { parseHistory } from "./timeline";
import type { CurveSettings, HassEntity, Installation } from "./types";

const SETTINGS: CurveSettings = {
  slope: 1, shift: 0, room: 20, design_outdoor: -15, design_flow: 55,
  hard_min: 20, hard_max: 70, circuit_max: null, boiler_max: null,
  comfort_correction: false, correction_max_k: 3, advanced: false,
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

  it("places points warmer to the left and colder to the right, as boiler manuals draw it", () => {
    const chart = chartFor(SETTINGS);
    expect(place(chart, 20, 75)).toEqual({ x: 0, y: 0 });
    expect(place(chart, -20, 15)).toEqual({ x: 1, y: 1 });
    expect(pathOf(chart, [[-20, 75], [0, 45]], 1000, 280)).toBe("M1000.0 0.0L500.0 140.0");
    expect(pathOf(chart, [], 1000, 280)).toBe("");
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

// I22 (the owner's decision of 2026-12-08): the comfort correction cannot be switched on in this
// version; the page tells it so, never as a choice.
describe("the comfort correction", () => {
  it("is told as not offered where the plugin says so, whatever it stores", () => {
    expect(correctionShown({ ...SETTINGS, comfort_correction_offered: false })).toBe("not_offered");
    expect(
      correctionShown({ ...SETTINGS, comfort_correction: true, comfort_correction_offered: false }),
    ).toBe("not_offered");
  });
  it("is on or off where it is offered, or the plugin does not say (an older one)", () => {
    expect(correctionShown({ ...SETTINGS, comfort_correction: true })).toBe("on");
    expect(correctionShown(SETTINGS)).toBe("off");
    expect(correctionShown({ ...SETTINGS, comfort_correction_offered: true })).toBe("off");
  });
});
