import { describe, expect, it } from "vitest";
import { thresholdRows, valueToSet } from "./thresholds";
import type { HassEntity, Installation } from "./types";

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

const BASE = { entry_id: "e", title: "Boiler", circuits: [], signals: {}, weather: null, entities: {}, curve: null, short_burn_min: 10 };

function installation(vt_thresholds: Installation["vt_thresholds"]): Installation {
  return { ...BASE, boiler: { type: null, dhw: "none", condensing: false }, vt_thresholds };
}

const STATES = {
  "number.vt_devices": entity("number.vt_devices", "1", { min: 0, max: 9, step: 1 }),
  "number.vt_power": entity("number.vt_power", "5.5", { min: 0, max: 10000, step: 0.1, unit_of_measurement: "kW" }),
  "number.vt_gone": entity("number.vt_gone", "unavailable"),
};

// I14.12 (N30): VT's two thresholds, read from Home Assistant's states — the plugin reads neither.
describe("VT's thresholds", () => {
  it("reads each picked entity's value, unit and bounds", () => {
    const rows = thresholdRows(installation({ devices: "number.vt_devices", power: "number.vt_power" }), STATES);
    expect(rows).toEqual([
      { key: "devices", entityId: "number.vt_devices", found: true, value: 1, unit: "", min: 0, max: 9, step: 1 },
      { key: "power", entityId: "number.vt_power", found: true, value: 5.5, unit: "kW", min: 0, max: 10000, step: 0.1 },
    ]);
  });
  it("names one Home Assistant does not have, and skips one not picked", () => {
    const rows = thresholdRows(installation({ devices: "number.nowhere", power: null }), STATES);
    expect(rows).toEqual([
      { key: "devices", entityId: "number.nowhere", found: false, value: null, unit: "", min: null, max: null, step: null },
    ]);
    expect(thresholdRows(installation({ devices: "number.vt_gone", power: null }), STATES)[0].value).toBeNull();
  });
  it("has nothing to show without control or from an older plugin", () => {
    expect(thresholdRows(installation(null), STATES)).toEqual([]);
    expect(thresholdRows(installation(undefined), STATES)).toEqual([]);
  });
  it("takes a typed value only within what the entity accepts", () => {
    const [devices, power] = thresholdRows(
      installation({ devices: "number.vt_devices", power: "number.vt_power" }),
      STATES,
    );
    expect(valueToSet(devices, "2")).toBe(2);
    expect(valueToSet(devices, "10")).toBeNull();
    expect(valueToSet(devices, "-1")).toBeNull();
    expect(valueToSet(power, " 7,5 ")).toBe(7.5);
    expect(valueToSet(power, "")).toBeNull();
    expect(valueToSet(power, "lots")).toBeNull();
    const unbounded = { ...power, min: null, max: null };
    expect(valueToSet(unbounded, "123456")).toBe(123456);
  });
});
