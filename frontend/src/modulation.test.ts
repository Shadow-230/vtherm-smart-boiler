import { describe, expect, it } from "vitest";
import {
  PERCENT_TICKS,
  modulationAt,
  modulationDay,
  modulationNow,
  modulationPaths,
  place,
  shareOf,
} from "./modulation";
import { HOUR_MS, type History } from "./timeline";
import type { HassEntity, Installation } from "./types";

const INSTALLATION: Installation = {
  entry_id: "e", title: "Boiler", boiler: { type: "combi", dhw: "combi", condensing: true },
  circuits: [],
  signals: { flame: "binary_sensor.flame", modulation: "sensor.modulation" },
  weather: null,
  entities: {},
  curve: null,
  short_burn_min: 10,
};
const NO_FLAME = { ...INSTALLATION, signals: { modulation: "sensor.modulation" } };

function entity(entity_id: string, state: string): HassEntity {
  return { entity_id, state, attributes: {}, last_changed: "", last_updated: "" };
}
const states = (...list: HassEntity[]) => Object.fromEntries(list.map((e) => [e.entity_id, e]));

const FROM = 0;
const TO = 24 * HOUR_MS;
const h = (hours: number) => hours * HOUR_MS;
const record = (...pairs: [number, string][]) => pairs.map(([t, state]) => ({ t, state, attributes: {} }));

// The flame on 2–4 h and 10–11 h; the boiler reports 0 % while off, as many do.
const HISTORY: History = {
  "binary_sensor.flame": record([h(0), "off"], [h(2), "on"], [h(4), "off"], [h(10), "on"], [h(11), "off"]),
  "sensor.modulation": record([h(0), "0"], [h(2), "60"], [h(3), "20"], [h(4), "0"], [h(10), "90"], [h(10.5), "40"], [h(11), "0"]),
};

describe("the modulation now", () => {
  it("is its value while the burner burns", () => {
    const now = modulationNow(INSTALLATION, states(entity("binary_sensor.flame", "on"), entity("sensor.modulation", "34")));
    expect(now).toEqual({ kind: "value", value: 34 });
  });

  it("says the burner is off while the flame is off, not 0 %", () => {
    const now = modulationNow(INSTALLATION, states(entity("binary_sensor.flame", "off"), entity("sensor.modulation", "0")));
    expect(now).toEqual({ kind: "off" });
  });

  it("is the value as reported without a flame signal, and not known where it cannot be read", () => {
    expect(modulationNow(NO_FLAME, states(entity("sensor.modulation", "0")))).toEqual({ kind: "value", value: 0 });
    expect(modulationNow(INSTALLATION, states(entity("sensor.modulation", "unavailable")))).toEqual({ kind: "unknown" });
  });

  it("says when the boiler's modulation signal is not mapped", () => {
    expect(modulationNow({ ...INSTALLATION, signals: {} }, {})).toEqual({ kind: "not_mapped" });
  });
});

// W38-D2: one rule for whether the signal is picked. An id that is blank, whitespace or no text
// is none (a broken or older answer of the plugin), never a signal read as "—".
describe("the modulation's signal that is not picked (W38-D2)", () => {
  const NOT_PICKED: [string, unknown][] = [
    ["an empty string", ""],
    ["blanks", "   "],
    ["a tab", "\t"],
    ["null", null],
    ["a number", 5],
    ["zero", 0],
    ["true", true],
    ["an object", {}],
    ["a list", []],
  ];

  it("is not mapped for each id that is blank or no text", () => {
    for (const [name, id] of NOT_PICKED) {
      const broken = { ...INSTALLATION, signals: { flame: "binary_sensor.flame", modulation: id } } as unknown as Installation;
      expect(modulationNow(broken, states(entity("binary_sensor.flame", "on"))), name).toEqual({ kind: "not_mapped" });
    }
  });

  it("is not mapped for a missing key and for an undefined one, flame or no flame", () => {
    expect(modulationNow({ ...INSTALLATION, signals: { flame: "binary_sensor.flame" } }, {})).toEqual({ kind: "not_mapped" });
    const undefinedId = { ...INSTALLATION, signals: { modulation: undefined } } as unknown as Installation;
    expect(modulationNow(undefinedId, {})).toEqual({ kind: "not_mapped" });
  });

  it("is not mapped even where the flame says the burner is off: nothing to say about a signal not picked", () => {
    const broken = { ...INSTALLATION, signals: { flame: "binary_sensor.flame", modulation: "   " } };
    expect(modulationNow(broken, states(entity("binary_sensor.flame", "off")))).toEqual({ kind: "not_mapped" });
  });

  it("does not turn a picked signal into not mapped: its state unreadable is unknown, never 0", () => {
    for (const state of ["unavailable", "unknown", "", "abc", "NaN", "Infinity", "-Infinity"]) {
      const now = modulationNow(INSTALLATION, states(entity("binary_sensor.flame", "on"), entity("sensor.modulation", state)));
      expect(now, state).toEqual({ kind: "unknown" });
    }
    // The entity missing from the states.
    expect(modulationNow(INSTALLATION, states(entity("binary_sensor.flame", "on")))).toEqual({ kind: "unknown" });
  });

  it("reads a picked signal beside a flame id that is blank or no text, without a crash", () => {
    for (const flame of ["", "   ", null, 5, {}]) {
      const odd = { ...INSTALLATION, signals: { flame, modulation: "sensor.modulation" } } as unknown as Installation;
      expect(modulationNow(odd, states(entity("sensor.modulation", "34")))).toEqual({ kind: "value", value: 34 });
    }
  });

  it("draws no value of a day for a signal not picked: nothing is recorded under it", () => {
    const broken = { ...INSTALLATION, signals: { flame: "binary_sensor.flame", modulation: "   " } };
    const day = modulationDay(broken, HISTORY, FROM, TO);
    expect(day.series.filter(([, v]) => v != null)).toEqual([]);
    expect(day.highest).toBeNull();
    expect(day.mean).toBeNull();
  });
});

describe("the day", () => {
  it("breaks the line wherever the flame is off: no dive to 0", () => {
    const day = modulationDay(INSTALLATION, HISTORY, FROM, TO);
    expect(day.byFlame).toBe(true);
    const drawn = day.series.filter(([, v]) => v != null).map(([, v]) => v);
    expect(drawn).not.toContain(0);
    expect(drawn).toEqual([60, 20, 90, 40]);
    expect(day.off).toEqual([[h(0), h(2)], [h(4), h(10)], [h(11), TO]]);
  });

  it("marks the highest value and when it was first reached", () => {
    expect(modulationDay(INSTALLATION, HISTORY, FROM, TO).highest).toEqual({ t: h(10), value: 90 });
  });

  it("averages the time burning, weighted by how long each value held", () => {
    // 1 h at 60, 1 h at 20, 0.5 h at 90, 0.5 h at 40: (60 + 20 + 45 + 20) / 3 h.
    expect(modulationDay(INSTALLATION, HISTORY, FROM, TO).mean).toBeCloseTo(145 / 3, 6);
  });

  it("counts only what lies in the window", () => {
    const day = modulationDay(INSTALLATION, HISTORY, h(3), TO);
    expect(day.mean).toBeCloseTo((20 + 45 + 20) / 2, 6);
    expect(day.highest).toEqual({ t: h(10), value: 90 });
    expect(modulationDay(INSTALLATION, HISTORY, h(10.5), TO).highest).toEqual({ t: h(10.5), value: 40 });
  });

  it("breaks the line while the flame is not known either", () => {
    const history: History = {
      ...HISTORY,
      "binary_sensor.flame": record([h(0), "unavailable"], [h(2), "on"], [h(4), "off"]),
    };
    const day = modulationDay(INSTALLATION, history, FROM, TO);
    expect(day.series.find(([t]) => t === h(0))?.[1]).toBeNull();
    expect(day.off).toEqual([[h(4), TO]]); // the band only where it says off
  });

  it("draws the values as recorded without a flame signal, and knows no mean then", () => {
    const day = modulationDay(NO_FLAME, HISTORY, FROM, TO);
    expect(day.byFlame).toBe(false);
    expect(day.series.map(([, v]) => v)).toEqual([0, 60, 20, 0, 90, 40, 0]);
    expect(day.off).toEqual([]);
    expect(day.mean).toBeNull();
    expect(day.highest).toEqual({ t: h(10), value: 90 });
  });

  it("is empty with nothing recorded", () => {
    const day = modulationDay(INSTALLATION, {}, FROM, TO);
    expect(day.series).toEqual([]);
    expect(day.highest).toBeNull();
    expect(day.mean).toBeNull();
  });

  it("gives the value at a moment, and whether the burner was off then", () => {
    const day = modulationDay(INSTALLATION, HISTORY, FROM, TO);
    expect(modulationAt(day, h(2.5))).toEqual({ value: 60, off: false });
    expect(modulationAt(day, h(6))).toEqual({ value: null, off: true });
  });
});

describe("the chart", () => {
  it("runs 0–100 % with a line every 20 %", () => {
    expect(PERCENT_TICKS).toEqual([0, 20, 40, 60, 80, 100]);
  });

  it("holds each value until the next, in one piece per burn", () => {
    const day = modulationDay(INSTALLATION, HISTORY, FROM, TO);
    const { line, area } = modulationPaths(day.series, FROM, TO, 240, 100);
    // Two burns, two pieces; 1 % of the height per percent, 10 px per hour.
    expect(line).toBe("M20.0 40.0L30.0 40.0L30.0 80.0L40.0 80.0M100.0 10.0L105.0 10.0L105.0 60.0L110.0 60.0");
    expect(area.match(/M/g)).toHaveLength(2);
    expect(area).toContain("M20.0 100L20.0 40.0");
  });

  it("keeps a value outside 0–100 % at the chart's edge", () => {
    expect(place(h(12), 130, FROM, TO, 240, 100)).toEqual([120, 0]);
    expect(place(h(30), -5, FROM, TO, 240, 100)).toEqual([240, 100]);
    expect(shareOf(h(6), FROM, TO)).toBe(25);
  });
});
