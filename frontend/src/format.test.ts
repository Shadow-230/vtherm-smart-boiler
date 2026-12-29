import { describe, expect, it } from "vitest";
import { formatDifference, formatNumber, formatTemperature, numberOf, pickedId } from "./format";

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
  // W63-D6: a number that rounds to zero has no minus sign, on the whole page.
  const plain = (text: string) => text.replace("−", "-");

  it.each([
    ["en", "0.0", "-0.1"],
    ["pl", "0,0", "-0,1"],
  ])("leaves the minus off a number that rounds to zero, in %s", (language, zero, one) => {
    expect(formatNumber(-0.04, language, 1)).toBe(zero);
    expect(formatNumber(-0.0049, language, 1)).toBe(zero);
    expect(formatNumber(-0, language, 1)).toBe(zero);
    expect(plain(formatNumber(-0.05, language, 1))).toBe(one);
    expect(plain(formatNumber(-0.06, language, 1))).toBe(one);
    expect(plain(formatNumber(-0.04, language, 2))).toBe(language === "en" ? "-0.04" : "-0,04");
    expect(plain(formatNumber(-1.26, language, 1))).toBe(language === "en" ? "-1.3" : "-1,3");
  });

  it("leaves the minus off with no decimals too, where the number rounds to 0", () => {
    expect(formatNumber(-0.4, "en", 0)).toBe("0");
    expect(formatNumber(-0.4, "pl", 0)).toBe("0");
    expect(plain(formatNumber(-0.6, "en", 0))).toBe("-1");
    expect(formatNumber(-0, "en", 0)).toBe("0");
  });

  it("keeps the sign of a number that does not round to zero, and writes a positive one as before", () => {
    expect(plain(formatNumber(-12.5, "en"))).toBe("-12.5");
    expect(formatNumber(0.04, "en", 1)).toBe("0.0");
    expect(formatNumber(0.06, "en", 1)).toBe("0.1");
  });

  it("leaves the minus off a temperature and a difference that round to zero", () => {
    expect(formatTemperature(-0.04, "en")).toBe("0.0 °C");
    expect(formatTemperature(-0.04, "pl")).toBe("0,0 °C");
    expect(plain(formatTemperature(-0.06, "en"))).toBe("-0.1 °C");
    expect(formatDifference(-0.04, "en")).toBe("0.0 °C");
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
