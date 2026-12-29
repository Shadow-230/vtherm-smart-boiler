// W63-D1 (docs/en/development/plans/plan-w63-analyses-tab.md): the Analyses tab's three sub-tabs.
// `sectionOf` reads any stored value as one of the three, the first for anything it does not
// know; `sectionChoice` keeps the choice while Home Assistant's page stays open, as the tab's
// range is kept, so the dashboard making the page anew does not lose it. Written from the plan.
import { afterEach, describe, expect, it } from "vitest";
import { SECTIONS, sectionChoice, sectionOf } from "./analyses-sections";

afterEach(() => {
  sectionChoice.section = "burner";
});

describe("the sub-tabs", () => {
  it("are three, the burner's first", () => {
    expect([...SECTIONS]).toEqual(["burner", "energy", "diagnostics"]);
  });

  it("read each of the three as itself", () => {
    for (const section of SECTIONS) expect(sectionOf(section)).toBe(section);
  });

  it.each([
    ["an unknown name", "x"],
    ["an empty text", ""],
    ["a name in capitals", "Energy"],
    ["a name with a space", " energy"],
    ["null", null],
    ["undefined", undefined],
    ["a number", 7],
    ["NaN", Number.NaN],
    ["a boolean", true],
    ["a list holding a name", ["energy"]],
    ["a mapping", { section: "energy" }],
    ["a function", () => "energy"],
  ])("read %s as the first", (_name, value) => {
    expect(sectionOf(value)).toBe("burner");
  });

  it("is not fooled by the names of an object's own members", () => {
    for (const value of ["constructor", "toString", "__proto__", "length", "0"]) {
      expect(sectionOf(value), value).toBe("burner");
    }
  });
});

describe("the kept choice", () => {
  it("starts at the first", () => {
    expect(sectionOf(sectionChoice.section)).toBe("burner");
  });

  it("is kept for the next page made", () => {
    sectionChoice.section = "energy";
    expect(sectionOf(sectionChoice.section)).toBe("energy");
    sectionChoice.section = "diagnostics";
    expect(sectionOf(sectionChoice.section)).toBe("diagnostics");
  });

  it("is read as the first where what is kept is no name", () => {
    for (const value of ["x", null, 7, undefined]) {
      sectionChoice.section = value as never;
      expect(sectionOf(sectionChoice.section), String(value)).toBe("burner");
    }
  });
});
