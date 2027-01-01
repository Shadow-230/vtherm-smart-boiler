import { describe, expect, it } from "vitest";
import { localize } from "./localize";
import {
  deviceThresholdOne,
  roomsNotAlone,
  roomsThatWaited,
  thresholdOff,
  thresholdRows,
  unjudgedThreshold,
  valueToSet,
  waitDelay,
} from "./thresholds";
import type { HassEntity, Installation, ZoneCallInfo, ZonesCall } from "./types";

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

// I14.12 (N30): VT's two thresholds, read from Home Assistant's states by the page itself.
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
  it("reads a threshold of 0 as off, as VT does, and names the device threshold of 1", () => {
    const zero = { ...STATES, "number.vt_devices": entity("number.vt_devices", "0", { min: 0, max: 9, step: 1 }) };
    const off = thresholdRows(installation({ devices: "number.vt_devices", power: "number.vt_power" }), zero);
    expect(off.map(thresholdOff)).toEqual([true, false]);
    expect(deviceThresholdOne(off)).toBe(false);
    const one = thresholdRows(installation({ devices: "number.vt_devices", power: "number.vt_power" }), STATES);
    expect(deviceThresholdOne(one)).toBe(true);
    // Not found or unknown is not "off".
    expect(thresholdOff(thresholdRows(installation({ devices: "number.nowhere", power: null }), STATES)[0])).toBe(false);
    expect(thresholdOff(thresholdRows(installation({ devices: "number.vt_gone", power: null }), STATES)[0])).toBe(false);
    for (const language of ["en", "pl"]) {
      expect(localize(language, "vt_thresholds.off")).toContain("0");
      expect(localize(language, "vt_thresholds.alone_rest", { count: "3" })).toContain("3");
      expect(localize(language, "vt_thresholds.alone_none_waited", { count: "3" })).toContain("3");
    }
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

function zone(name: string, answer: ZoneCallInfo["answer"], extra: Partial<ZoneCallInfo> = {}): ZoneCallInfo {
  return {
    entity_id: `climate.${name.toLowerCase()}`,
    name,
    answer,
    from_percent: null,
    decided_by: null,
    partial: false,
    day: null,
    week: null,
    ...extra,
  };
}

function judged(zones_call: ZonesCall | null | undefined): Installation {
  return { ...installation({ devices: "number.vt_devices", power: "number.vt_power" }), zones_call };
}

// I16.3: the rooms that cannot start the boiler by themselves, as the plugin judged them.
describe("the rooms that cannot start the boiler alone", () => {
  const wait = { known_s: 86400, full_s: 20000, waiting_s: 4000 };
  const zones = [
    zone("Office", "yes", { decided_by: "devices" }),
    zone("Bath", "from", { from_percent: 54, decided_by: "power", day: wait, week: wait }),
    zone("Floor", "never", { day: wait, week: { known_s: 7 * 86400, full_s: 90000, waiting_s: 20000 } }),
    zone("Attic", "never", { day: { known_s: 0, full_s: 0, waiting_s: 0 } }),
    zone("Hall", "unknown"),
  ];

  it("lists only those that never or only partly call alone, never first, with their wait", () => {
    const rows = roomsNotAlone(judged({ devices: 2, power_w: 800, zones }));
    expect(rows.map((row) => row.name)).toEqual(["Attic", "Floor", "Bath"]);
    expect(rows[1]).toEqual({
      entityId: "climate.floor",
      name: "Floor",
      answer: "never",
      fromPercent: null,
      daySeconds: 4000,
      weekSeconds: 20000,
    });
    expect(rows[2].fromPercent).toBe(54);
    // Nothing known of its wait: not a wait of 0.
    expect([rows[0].daySeconds, rows[0].weekSeconds]).toEqual([null, null]);
  });

  it("keeps VT's strict rule apart: above a share, after from that same share", () => {
    const strict = [
      zone("Study", "from", { from_percent: 50 }),
      zone("Hall", "above", { from_percent: 50, decided_by: "devices" }),
      zone("Porch", "from", { from_percent: 60 }),
    ];
    const rows = roomsNotAlone(judged({ devices: 2, power_w: 800, zones: strict }));
    expect(rows.map((row) => [row.name, row.answer, row.fromPercent])).toEqual([
      ["Porch", "from", 60],
      ["Hall", "above", 50],
      ["Study", "from", 50],
    ]);
    for (const language of ["en", "pl"]) {
      const above = localize(language, "vt_thresholds.alone_above", { percent: "50" });
      const from = localize(language, "vt_thresholds.alone_from", { percent: "50" });
      expect(above).toContain("50 %");
      expect(above).not.toEqual(from);
    }
    expect(localize("en", "vt_thresholds.alone_above", { percent: "50" })).toContain("above 50 %");
  });

  it("shows the rooms that waited, the longest first, and folds the others", () => {
    const { waited, rest } = roomsThatWaited(roomsNotAlone(judged({ devices: 2, power_w: 800, zones })));
    expect(waited.map((row) => row.name)).toEqual(["Floor", "Bath"]);
    // Its wait known as none, or not known at all: folded.
    expect(rest.map((row) => row.name)).toEqual(["Attic"]);
    const quiet = [zone("Hall", "never", { week: { known_s: 7 * 86400, full_s: 0, waiting_s: 0 } })];
    expect(roomsThatWaited(roomsNotAlone(judged({ devices: 2, power_w: 800, zones: quiet })))).toEqual({
      waited: [],
      rest: [expect.objectContaining({ name: "Hall", weekSeconds: 0 })],
    });
    // A wait in the last 24 h alone counts too.
    const today = [zone("Porch", "from", { from_percent: 40, day: wait })];
    expect(roomsThatWaited(roomsNotAlone(judged({ devices: 2, power_w: 800, zones: today }))).waited).toHaveLength(1);
  });

  // W66 (docs/en/development/plans/plan-w66-small-rooms.md): a room the user marked as too small to
  // heat alone does not start the boiler alone, whatever VT's thresholds say of it.
  it("lists a marked room as marked, with no share, under those that never call", () => {
    const marked = [
      zone("Porch", "above", { from_percent: 99 }),
      zone("Wc", "from", { from_percent: 54, marked: true, day: wait, week: wait }),
      zone("Bath", "yes", { marked: true }),
      zone("Cellar", "never", { marked: true }),
      zone("Attic", "never", { marked: false }),
      zone("Office", "yes", { marked: false }),
      zone("Hall", "unknown", { marked: true }),
    ];
    const rows = roomsNotAlone(judged({ devices: 2, power_w: 800, zones: marked }));
    expect(rows.map((row) => [row.name, row.answer, row.fromPercent])).toEqual([
      ["Attic", "never", null],
      ["Bath", "marked", null],
      ["Cellar", "marked", null],
      ["Wc", "marked", null],
      ["Porch", "above", 99],
    ]);
    expect([rows[3].daySeconds, rows[3].weekSeconds]).toEqual([4000, 4000]); // its wait stays told
  });

  it("takes only a plain yes for a mark: none from an older plugin, and nothing odd", () => {
    for (const odd of [undefined, null, false, "true", "yes", 1, [], {}]) {
      const zones_call = {
        devices: 2,
        power_w: 800,
        zones: [
          zone("Bath", "yes", { marked: odd as unknown as boolean }),
          zone("Wc", "from", { from_percent: 54, marked: odd as unknown as boolean }),
        ],
      };
      const rows = roomsNotAlone(judged(zones_call));
      expect(rows.map((row) => [row.name, row.answer, row.fromPercent]), String(odd)).toEqual([["Wc", "from", 54]]);
    }
  });

  it("says how much of each wait VT's activation delay leaves out, only where it leaves some", () => {
    expect(waitDelay(judged({ devices: 2, power_w: 800, activation_delay_s: 600, zones }))).toBe(600);
    expect(waitDelay(judged({ devices: 2, power_w: 800, activation_delay_s: 0, zones }))).toBeNull();
    expect(waitDelay(judged({ devices: 2, power_w: 800, activation_delay_s: null, zones }))).toBeNull();
    expect(waitDelay(judged({ devices: 2, power_w: 800, zones }))).toBeNull(); // an older plugin
    expect(waitDelay(judged(null))).toBeNull();
    for (const language of ["en", "pl"]) {
      expect(localize(language, "vt_thresholds.alone_delay", { delay: "10 min" })).toContain("10 min");
    }
  });

  it("lists nothing without control or from an older plugin", () => {
    expect(roomsNotAlone(judged(null))).toEqual([]);
    expect(roomsNotAlone(judged(undefined))).toEqual([]);
  });

  it("says which threshold was not judged where a room rests on the other alone", () => {
    const partial = [zone("Floor", "never", { partial: true })];
    expect(unjudgedThreshold(judged({ devices: null, power_w: 800, zones: partial }))).toBe("devices");
    expect(unjudgedThreshold(judged({ devices: 2, power_w: null, zones: partial }))).toBe("power");
    expect(unjudgedThreshold(judged({ devices: 2, power_w: 800, zones }))).toBeNull();
    expect(unjudgedThreshold(judged(null))).toBeNull();
  });

  it("has its texts in English and Polish", () => {
    for (const language of ["en", "pl"]) {
      const text = localize(language, "vt_thresholds.alone_from", { percent: "54" });
      expect(text).toContain("54 %");
      const wait = localize(language, "vt_thresholds.alone_wait", { day: "1 h 07 min", week: "5 h 33 min" });
      expect(wait).toContain("1 h 07 min");
      expect(wait).toContain("5 h 33 min");
    }
  });
});
