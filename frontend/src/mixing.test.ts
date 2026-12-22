// I28.5: a circuit behind a mixing valve the plugin runs, as the page reads it — Control state's
// `mixing_circuits` and the installation's settings — with the negative cases at the boundary
// (the owner, 2026-12-05/06): a wrong, missing or mixed-up value reads as not known, never as a
// figure, and nothing fails.
import { afterEach, describe, expect, it } from "vitest";
import { localize } from "./localize";
import {
  colourOf,
  commandWords,
  isMixing,
  mixingDetail,
  mixingFor,
  mixingNow,
  mixingSettings,
  needsAttention,
  stateWords,
  type MixingNow,
} from "./mixing";
import type { CircuitInfo, HassEntity } from "./types";
import { followUnit } from "./units";

const control = (mixing: unknown): HassEntity => ({
  entity_id: "sensor.control_state",
  state: "heating",
  attributes: mixing === undefined ? {} : { mixing_circuits: mixing },
  last_changed: "",
  last_updated: "",
});

const ITEM = {
  circuit: "floor",
  drive: "target",
  target: 32.5,
  mixed_water: 31.8,
  command: 32.5,
  read_back: 32,
  state: "regulating",
  safety: null,
  valve_not_closing: false,
  drive_failed: false,
};

const circuit = (extra: Partial<CircuitInfo> = {}): CircuitInfo => ({
  id: "floor",
  name: "Floor",
  control: "mixing_valve",
  fixed_temperature: null,
  max_flow: 45,
  needed: null,
  zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
  ...extra,
});

const en = (key: string, values?: Record<string, string>) => localize("en", key, values);
const pl = (key: string, values?: Record<string, string>) => localize("pl", key, values);

afterEach(() => followUnit(undefined));

describe("what Control state says of each mixing valve", () => {
  it("reads each circuit's target, mixed water, command, state and safety", () => {
    expect(mixingNow(control([ITEM]))).toEqual([
      {
        circuit: "floor",
        drive: "target",
        target: 32.5,
        mixed: 31.8,
        command: 32.5,
        readBack: 32,
        state: "regulating",
        safety: null,
        notClosing: false,
        driveFailed: false,
      },
    ]);
  });

  it("reads B's command and read-back as a position, 0–100 %", () => {
    const [b] = mixingNow(control([{ ...ITEM, drive: "position", command: 40, read_back: 38 }]));
    expect([b.command, b.readBack]).toEqual([40, 38]);
    // A position outside 0–100 % is none; without a drive neither can be told.
    const [wrong] = mixingNow(control([{ ...ITEM, drive: "position", command: 140, read_back: -3 }]));
    expect([wrong.command, wrong.readBack]).toEqual([null, null]);
    const [none] = mixingNow(control([{ ...ITEM, drive: "lever", command: 40 }]));
    expect([none.drive, none.command, none.readBack]).toEqual([null, null, null]);
  });

  it("reads its temperatures in Home Assistant's unit: °F as °C", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const [f] = mixingNow(control([{ ...ITEM, target: 95, mixed_water: 86, command: 95, read_back: 95 }]));
    expect(f.target).toBeCloseTo(35);
    expect(f.mixed).toBeCloseTo(30);
    expect(f.command).toBeCloseTo(35);
  });

  it("reads none where Control state says nothing: no attribute, not a list, a past moment", () => {
    expect(mixingNow(undefined)).toEqual([]);
    expect(mixingNow(control(undefined))).toEqual([]);
    expect(mixingNow(control("floor"))).toEqual([]);
    expect(mixingNow(control({ floor: ITEM }))).toEqual([]);
    expect(mixingNow(control([]))).toEqual([]);
  });

  it("takes a wrong value as not known: a text, NaN, infinite, implausible, an unknown code", () => {
    const [item] = mixingNow(
      control([
        {
          ...ITEM,
          target: "32.5",
          mixed_water: Number.NaN,
          command: Number.POSITIVE_INFINITY,
          read_back: 400,
          state: "dancing",
          safety: "too_cold",
          valve_not_closing: "yes",
          drive_failed: 1,
        },
      ]),
    );
    expect(item).toEqual({
      circuit: "floor",
      drive: "target",
      target: null,
      mixed: null,
      command: null,
      readBack: null,
      state: null,
      safety: null,
      notClosing: false,
      driveFailed: false,
    });
  });

  it("leaves out an item that names no circuit, and keeps the first of a circuit named twice", () => {
    const list = mixingNow(
      control([null, 3, "floor", [ITEM], { ...ITEM, circuit: "" }, { ...ITEM, circuit: 7 }, ITEM, { ...ITEM, target: 50 }]),
    );
    expect(list).toHaveLength(1);
    expect(list[0].target).toBe(32.5);
    expect(mixingFor(list, "floor")).toBe(list[0]);
    expect(mixingFor(list, "radiators")).toBeNull();
  });
});

describe("what the installation says of a mixing circuit", () => {
  it("is only a circuit the plugin runs a mixing valve on", () => {
    expect(isMixing(circuit())).toBe(true);
    for (const other of ["unmixed_shared", "through_boiler", "separate", "passive_fixed"] as const) {
      expect(isMixing(circuit({ control: other }))).toBe(false);
      expect(mixingSettings(circuit({ control: other }))).toBeNull();
    }
  });

  it("reads its water fixed or on a curve, its curve, its drive and its maximum", () => {
    expect(
      mixingSettings(
        circuit({ mixing_target: "curve", mixing_slope: 0.5, mixing_shift: -2, mixing_drive: "position", mixing_temperature: 30 }),
      ),
    ).toEqual({ mode: "curve", fixed: 30, slope: 0.5, shift: -2, drive: "position", maximum: 45 });
  });

  it("reads none of what the plugin does not hand over: an older plugin", () => {
    expect(mixingSettings(circuit({ max_flow: null }))).toEqual({
      mode: null, fixed: null, slope: null, shift: null, drive: null, maximum: null,
    });
  });

  it("takes a value out of the settings' bounds, of the wrong type or code, as not known", () => {
    const wrong = {
      mixing_target: "both", mixing_temperature: 90, mixing_slope: 9, mixing_shift: Number.NaN,
      mixing_drive: "three_point", max_flow: 140,
    } as unknown as Partial<CircuitInfo>;
    expect(mixingSettings(circuit(wrong))).toEqual({
      mode: null, fixed: null, slope: null, shift: null, drive: null, maximum: null,
    });
    const texts = { mixing_temperature: "30", mixing_slope: "0.5", max_flow: "45" } as unknown as Partial<CircuitInfo>;
    expect(mixingSettings(circuit(texts))).toMatchObject({ fixed: null, slope: null, maximum: null });
  });
});

describe("a mixing valve in words", () => {
  const now = (extra: Partial<MixingNow> = {}): MixingNow => ({ ...mixingNow(control([ITEM]))[0], ...extra });

  it("says every state the drive can be in, in English and Polish", () => {
    for (const state of ["off", "recognition", "idle", "safety", "regulating", "held", "full_open", "no_value"] as const) {
      for (const t of [en, pl]) {
        const words = stateWords(now({ state }), t);
        expect(words).toBeTruthy();
        expect(words).not.toContain("mixing.");
      }
    }
    expect(stateWords(now({ state: null }), en)).toBeNull();
  });

  it("says a safety close with its cause, and a valve that does not close, plainly", () => {
    expect(stateWords(now({ state: "safety", safety: "too_hot" }), en)).toBe(
      "valve closed for safety: the mixed water is too hot",
    );
    expect(stateWords(now({ state: "safety", safety: "sensor_lost" }), en)).toBe(
      "valve closed for safety: the mixed water's sensor is lost",
    );
    expect(stateWords(now({ state: "safety", safety: null }), en)).toBe("valve closed for safety");
    expect(stateWords(now({ notClosing: true, state: "safety", safety: "too_hot" }), en)).toMatch(/^the valve does not close/);
    expect(stateWords(now({ state: "safety", safety: "too_hot" }), pl)).toBe(
      "zawór zamknięty dla bezpieczeństwa: woda zmieszana za gorąca",
    );
    expect(needsAttention(now())).toBe(false);
    expect(needsAttention(now({ driveFailed: true }))).toBe(true);
    expect(needsAttention(null)).toBe(false);
  });

  it("says a controller that takes no low enough value in its own words, never 'closed', whatever the safety asks", () => {
    // W41: its lowest is above the circuit's highest, so the plugin cannot close the valve through
    // it: a safety cause does not change what is said.
    for (const safety of ["too_hot", "sensor_lost", null] as const) {
      expect(stateWords(now({ state: "no_value", safety }), en)).toBe(
        "the controller takes no value up to the circuit's highest temperature",
      );
      expect(stateWords(now({ state: "no_value", safety }), pl)).toBe(
        "sterownik nie przyjmuje żadnej wartości do najwyższej temperatury obiegu",
      );
      for (const t of [en, pl]) expect(stateWords(now({ state: "no_value", safety }), t)).not.toMatch(/closed|zamknięty/);
    }
  });

  it("says a valve that does not close first, whatever else the drive says", () => {
    for (const state of ["no_value", "safety", "regulating"] as const) {
      expect(stateWords(now({ notClosing: true, state, safety: "too_hot" }), en)).toMatch(/^the valve does not close/);
      expect(stateWords(now({ notClosing: true, state, safety: "too_hot" }), pl)).toMatch(/^zawór się nie zamyka/);
    }
  });

  it("still asks for attention where the controller takes no value and a safety asks to close", () => {
    expect(needsAttention(now({ state: "no_value", safety: "too_hot" }))).toBe(true);
    expect(needsAttention(now({ state: "no_value", safety: "sensor_lost" }))).toBe(true);
    // Its words go in the warning, not among the parts, and are not "closed".
    const detail = mixingDetail(null, now({ state: "no_value", safety: "too_hot", mixed: 49 }), "en", en);
    expect(detail.warning).toBe("the controller takes no value up to the circuit's highest temperature");
    expect(detail.parts).not.toContain(detail.warning);
    expect(detail.warning).not.toMatch(/closed/);
    const lost = mixingDetail(null, now({ state: "no_value", safety: "sensor_lost", mixed: null }), "pl", pl);
    expect(lost.warning).toBe("sterownik nie przyjmuje żadnej wartości do najwyższej temperatury obiegu");
  });

  it("says A's command as the setpoint sent and B's as the valve's position", () => {
    expect(commandWords(now(), "en", en)).toBe("setpoint sent 32.5 °C");
    expect(commandWords(now({ drive: "position", command: 40 }), "en", en)).toBe("valve open 40 %");
    expect(commandWords(now({ command: null }), "en", en)).toBeNull();
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    expect(commandWords(now({ command: 35 }), "en", en)).toBe("setpoint sent 95.0 °F");
  });

  it("names the circuit's target, then the mixed water, the command and the state", () => {
    const settings = mixingSettings(circuit({ mixing_target: "fixed", mixing_temperature: 30 }));
    expect(mixingDetail(settings, now(), "en", en)).toEqual({
      fed: "mixing valve · setpoint 32.5 °C",
      parts: ["mixed 31.8 °C", "setpoint sent 32.5 °C", "regulating"],
      // I29.5: A's command is the setpoint itself, and the mixed water stands at the valve.
      brief: ["regulating"],
      warning: null,
    });
    expect(mixingDetail(settings, now({ drive: "position", command: 40 }), "en", en).parts).toEqual([
      "mixed 31.8 °C",
      "valve open 40 %",
      "regulating",
    ]);
    expect(mixingDetail(settings, now({ state: "held", command: 25 }), "pl", pl)).toEqual({
      fed: "zawór mieszający · zadana 32,5 °C",
      parts: ["zmieszana 31,8 °C", "wysłana zadana 25,0 °C", "wstrzymany: kocioł teraz nie grzeje"],
      // F38: under the drawing, the state's short words; the whole ones in the list.
      brief: ["wysłana zadana 25,0 °C", "wstrzymany"],
      warning: null,
    });
    // Without what the drive does — control off, an older plugin, a past moment — its setting.
    expect(mixingDetail(settings, null, "en", en)).toEqual({ fed: "mixing valve · setpoint 30 °C", parts: [], brief: [], warning: null });
    const curve = mixingSettings(circuit({ mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0 }));
    expect(mixingDetail(curve, null, "en", en).fed).toBe("mixing valve · its own curve");
    expect(mixingDetail(mixingSettings(circuit()), null, "en", en).fed).toBe("mixing valve run by the plugin");
    expect(mixingDetail(null, null, "pl", pl).fed).toBe("zawór mieszający prowadzony przez wtyczkę");
  });

  it("puts what needs the user's eye in the warning, not among the parts", () => {
    // A closed for safety: its target to its lowest, said beside the mixed water.
    const hot = mixingDetail(null, now({ state: "safety", safety: "too_hot", mixed: 49, command: 10 }), "en", en);
    expect(hot.warning).toBe("valve closed for safety: the mixed water is too hot");
    expect(hot.parts).toEqual(["mixed 49.0 °C", "setpoint sent 10.0 °C"]);
    const lost = mixingDetail(null, now({ state: "safety", safety: "sensor_lost", mixed: null }), "en", en);
    expect(lost.warning).toBe("valve closed for safety: the mixed water's sensor is lost");
    expect(lost.parts).not.toContain("mixed —");
    expect(mixingDetail(null, now({ notClosing: true }), "en", en).warning).toMatch(/^the valve does not close: the boiler's water/);
    expect(mixingDetail(null, now({ driveFailed: true }), "en", en).warning).toBe(
      "the last command to the valve did not go through",
    );
  });

  it("gives each mixing circuit a colour of the page's palette, in turn", () => {
    expect([0, 1, 2, 3, 4].map(colourOf)).toEqual([0, 1, 2, 0, 1]);
  });
});
