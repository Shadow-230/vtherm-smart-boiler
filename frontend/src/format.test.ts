import { describe, expect, it } from "vitest";
import { formatNumber, formatTemperature, numberOf, pickedId } from "./format";

// W38-D2: the one rule for whether an entity id is picked: a string with content other than
// blanks. What a broken or older answer of the plugin may hold in its place is never an id.
const NOT_PICKED: [string, unknown][] = [
  ["undefined", undefined],
  ["an empty string", ""],
  ["blanks", "   "],
  ["a tab", "\t"],
  ["a line break", "\n"],
  ["null", null],
  ["a number", 5],
  ["zero", 0],
  ["not a number", Number.NaN],
  ["true", true],
  ["an object", {}],
  ["a list", []],
];

describe("pickedId (W38-D2)", () => {
  it("is true for an entity id", () => {
    for (const id of ["sensor.modulation", "binary_sensor.flame", "number.x_1"]) {
      expect(pickedId(id), id).toBe(true);
    }
  });

  it("is false for what is no id: blank, whitespace, no text, no value", () => {
    for (const [name, value] of NOT_PICKED) {
      expect(pickedId(value), name).toBe(false);
    }
  });

  it("is false for a key a mapping does not hold", () => {
    const signals: Record<string, string> = { flame: "binary_sensor.flame" };
    expect(pickedId(signals.modulation)).toBe(false);
    expect(pickedId(signals.flame)).toBe(true);
  });

  it("is false for a list or an object that holds an id", () => {
    expect(pickedId(["sensor.modulation"])).toBe(false);
    expect(pickedId({ entity_id: "sensor.modulation" })).toBe(false);
  });

  it("is a type guard: what it accepts is a string", () => {
    const value: unknown = "sensor.modulation";
    if (!pickedId(value)) throw new Error("an entity id is picked");
    expect(value.length).toBeGreaterThan(0);
  });
});

describe("numberOf", () => {
  it("reads a number from a state", () => {
    expect(numberOf("41.5")).toBe(41.5);
    expect(numberOf("-3")).toBe(-3);
  });
  it("gives nothing for an unknown state", () => {
    for (const state of ["unknown", "unavailable", "none", "", "on", undefined, null]) {
      expect(numberOf(state)).toBeNull();
    }
  });
});

describe("formatNumber", () => {
  it("writes numbers as the language does", () => {
    expect(formatNumber(41.25, "pl")).toBe("41,3");
    expect(formatNumber(41.25, "en")).toBe("41.3");
    expect(formatNumber(34, "en", 0)).toBe("34");
  });
  it("writes a dash for no value", () => {
    expect(formatNumber(null, "en")).toBe("—");
    expect(formatNumber(Number.NaN, "en")).toBe("—");
    expect(formatTemperature(null, "pl")).toBe("—");
  });
  it("still writes a number for a language the browser does not know", () => {
    expect(formatNumber(1.5, "xx-not-a-language-%%")).toBe("1.5");
  });
  it("puts the unit after the number", () => {
    expect(formatTemperature(4.1, "pl")).toBe("4,1 °C");
  });
});
