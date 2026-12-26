// W32 (Q2): what the page says of the boiler's own setpoint beside control's — a warmer water asked
// for once, to see whether the boiler follows, and the boiler's own lowest water while it holds that
// above the request — from Control state's `setpoint_probe`, `setpoint_probe_value` and
// `boiler_lowest_water`, with the negative cases at the boundary (the owner, 2026-12-05/06): a
// missing, wrong or mixed-up attribute reads as nothing, never a guess, and no text shows
// "undefined", "null", "NaN" or a bare key.
//
// Written from the plan and the contract ("Told: Control state and the page say while a probe runs,
// and that the boiler holds its own lowest water (its value)"), not from the code. Assumed here,
// from the names the plan uses: the shape `{ probe, asked, lowest }` and the two phases "raised"
// and "returning".
import { afterEach, describe, expect, it } from "vitest";
import { boilerSetpoint, boilerSetpointText, type BoilerSetpoint } from "./boiler-setpoint";
import { liveView, type LiveInputs } from "./live";
import { LANGUAGES, keysOf, localize } from "./localize";
import type { HassEntity, Installation } from "./types";
import { followUnit } from "./units";

const control = (attributes: Record<string, unknown>): HassEntity => ({
  entity_id: "sensor.control_state",
  state: "heating",
  attributes,
  last_changed: "",
  last_updated: "",
});

const en = (key: string, values?: Record<string, string>) => localize("en", key, values);
const pl = (key: string, values?: Record<string, string>) => localize("pl", key, values);

const LEAKS = [/undefined/i, /\bnull\b/i, /NaN/, /\[object/, /boiler_setpoint\./, /\{\w+\}/];

function expectClean(text: string): void {
  expect(typeof text).toBe("string");
  expect(text.trim()).not.toBe("");
  for (const leak of LEAKS) expect(text).not.toMatch(leak);
}

afterEach(() => followUnit());

describe("what Control state says of a probe and of the boiler's own lowest water", () => {
  it("reads a probe that runs, with the warmer water it asks for", () => {
    expect(boilerSetpoint(control({ setpoint_probe: "raised", setpoint_probe_value: 45.5 }))).toEqual({
      probe: "raised",
      asked: 45.5,
      lowest: null,
    });
    expect(boilerSetpoint(control({ setpoint_probe: "returning", setpoint_probe_value: 45.5 }))).toMatchObject({
      probe: "returning",
    });
  });

  it("reads the boiler's own lowest water", () => {
    expect(boilerSetpoint(control({ boiler_lowest_water: 43.3 }))).toEqual({ probe: null, asked: null, lowest: 43.3 });
  });

  it("reads nothing where Control state says neither: no entity, no attributes, other attributes", () => {
    expect(boilerSetpoint(undefined)).toBeNull();
    expect(boilerSetpoint(control({}))).toBeNull();
    expect(boilerSetpoint(control({ water_basis: "calling", mixing_circuits: [] }))).toBeNull();
  });

  it("does not change what it was given", () => {
    const attributes = { setpoint_probe: "raised", setpoint_probe_value: 45.5, boiler_lowest_water: 43.3 };
    const entity = control({ ...attributes });
    boilerSetpoint(entity);
    expect(entity.attributes).toEqual(attributes);
  });

  it("takes a phase that is none of the two as no probe", () => {
    for (const phase of ["dancing", "", "RAISED", "raised ", null, 3, true, {}, ["raised"]]) {
      expect(boilerSetpoint(control({ setpoint_probe: phase, setpoint_probe_value: 45.5 }))).toBeNull();
    }
    // ... and the lowest water beside it is still told
    expect(boilerSetpoint(control({ setpoint_probe: "dancing", boiler_lowest_water: 43.3 }))).toEqual({
      probe: null,
      asked: null,
      lowest: 43.3,
    });
  });

  it.each([
    ["a text", "45.5"],
    ["none", null],
    ["not a number", Number.NaN],
    ["infinite", Number.POSITIVE_INFINITY],
    ["a flag", true],
    ["a list", [45.5]],
    ["zero", 0],
    ["negative", -5],
    ["absurdly hot", 1000],
  ])("tells a probe but not its warmer water where that is %s", (_name, value) => {
    const found = boilerSetpoint(control({ setpoint_probe: "raised", setpoint_probe_value: value }));
    expect(found).not.toBeNull();
    expect(found?.probe).toBe("raised");
    expect(found?.asked).toBeNull();
    expectClean(boilerSetpointText(en, found!, "en"));
    expectClean(boilerSetpointText(pl, found!, "pl"));
  });

  it.each([
    ["a text", "43.3"],
    ["not a number", Number.NaN],
    ["a flag", true],
    ["zero", 0],
    ["negative", -1],
    ["absurdly hot", 500],
    ["a list", [43.3]],
    ["a record", { value: 43.3 }],
  ])("takes a lowest water that is %s as none", (_name, value) => {
    expect(boilerSetpoint(control({ boiler_lowest_water: value }))).toBeNull();
  });

  it("does not take the warmer water of a probe that is not there for one", () => {
    // a value left behind without a phase: nothing runs, and nothing is told of it
    expect(boilerSetpoint(control({ setpoint_probe_value: 45.5 }))).toBeNull();
    expect(boilerSetpoint(control({ setpoint_probe: null, setpoint_probe_value: 45.5, boiler_lowest_water: 43.3 }))).toEqual({
      probe: null,
      asked: null,
      lowest: 43.3,
    });
  });

  it("is not thrown by attributes that are no record", () => {
    for (const attributes of [null, undefined, "raised", 3, []]) {
      const entity = { ...control({}), attributes } as unknown as HassEntity;
      expect(() => boilerSetpoint(entity)).not.toThrow();
      expect(boilerSetpoint(entity)).toBeNull();
    }
  });

  it("reads what Home Assistant's own unit tells, in °C inside", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const found = boilerSetpoint(control({ setpoint_probe: "raised", setpoint_probe_value: 113.9, boiler_lowest_water: 109.9 }));
    expect(found?.asked).toBeCloseTo(45.5, 1);
    expect(found?.lowest).toBeCloseTo(43.3, 1);
  });
});

describe("the boiler's own setpoint, in words", () => {
  const raised: BoilerSetpoint = { probe: "raised", asked: 45.5, lowest: null };

  it("says, in English and Polish, that control asks once for warmer water, with its value", () => {
    for (const [t, language] of [
      [en, "en"],
      [pl, "pl"],
    ] as const) {
      const text = boilerSetpointText(t, raised, language);
      expectClean(text);
      expect(text).toContain(language === "pl" ? "45,5" : "45.5");
    }
    expect(boilerSetpointText(pl, raised, "pl")).not.toBe(boilerSetpointText(en, raised, "en"));
  });

  it("says it without a value where none is told, never with a gap", () => {
    for (const [t, language] of [
      [en, "en"],
      [pl, "pl"],
    ] as const) {
      expectClean(boilerSetpointText(t, { probe: "raised", asked: null, lowest: null }, language));
    }
  });

  it("tells a probe that went on to the return: the boiler took it, control asks for its own again", () => {
    const text = boilerSetpointText(en, { probe: "returning", asked: 45.5, lowest: null }, "en");
    expectClean(text);
    expect(text).not.toBe(boilerSetpointText(en, raised, "en"));
  });

  it("tells the boiler's own lowest water with its value, in the user's unit", () => {
    const found: BoilerSetpoint = { probe: null, asked: null, lowest: 43.3 };
    expect(boilerSetpointText(en, found, "en")).toContain("43.3");
    expectClean(boilerSetpointText(pl, found, "pl"));
    expect(boilerSetpointText(pl, found, "pl")).toContain("43,3");
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const fahrenheit = boilerSetpointText(en, found, "en");
    expect(fahrenheit).toContain("109.9");
    expect(fahrenheit).toContain("°F");
  });

  it("tells the probe where one runs and the lowest water too, the probe first", () => {
    const both: BoilerSetpoint = { probe: "raised", asked: 45.5, lowest: 43.3 };
    expect(boilerSetpointText(en, both, "en")).toBe(boilerSetpointText(en, raised, "en"));
  });

  it("has each text in both languages, with the same placeholders", () => {
    for (const key of keysOf(LANGUAGES.en).filter((k) => k.startsWith("boiler_setpoint."))) {
      expect(keysOf(LANGUAGES.pl)).toContain(key);
      const names = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
      expect(names(localize("pl", key))).toEqual(names(localize("en", key)));
    }
  });
});

describe("the status line and a past moment", () => {
  const INSTALLATION = {
    entry_id: "e1",
    title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [],
    signals: { flame: "binary_sensor.flame", flow: "sensor.flow" },
    weather: null,
    entities: { control: "switch.control", control_state: "sensor.control_state" },
    curve: null,
    short_burn_min: 10,
  } as unknown as Installation;

  const status = (attributes: Record<string, unknown>, past = false) => {
    const states = { "sensor.control_state": control(attributes) };
    const inputs: LiveInputs = {
      installation: INSTALLATION,
      states,
      language: "en",
      t: (key, values) => localize("en", key, values),
      stateText: (e) => e.state,
      ...(past ? { past: true } : {}),
    };
    return liveView(inputs).status;
  };

  it("tells the check that runs and the lowest water on the status, after whose water it is", () => {
    expect(status({ setpoint_probe: "raised", setpoint_probe_value: 45.5 }).water).toContain("45.5");
    expect(status({ boiler_lowest_water: 43.3 }).water).toContain("43.3");
    const both = status({
      water_basis: "calling",
      water_groups: ["main"],
      water_rooms: [],
      water_unknown_rooms: [],
      boiler_lowest_water: 43.3,
    }).water;
    expect(both).toContain("43.3");
  });

  it("says nothing where there is nothing to say, and nothing for a past moment", () => {
    expect(status({}).water).toBeUndefined();
    expect(status({ setpoint_probe: "dancing", boiler_lowest_water: "warm" }).water).toBeUndefined();
    expect(status({ setpoint_probe: "raised", boiler_lowest_water: 43.3 }, true).water).toBeUndefined();
  });
});
