// I22: the Journal tab tells the new entries — "Heat hot water now" asked and how its request
// ended, a restart of the boiler's interface, and what a settings save changed (before → after
// with its unit; a withheld value only "changed") — from what the plugin keeps, each part checked:
// a part of the wrong type or missing reads as not said, never a crash.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import {
  changeValue,
  fieldName,
  groupOf,
  settingChanges,
  type JournalAnswer,
  type JournalEntry,
} from "./journal";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  optionTexts: ((key: string) => string) | null;
  answer: JournalAnswer | null;
  entryText(entry: JournalEntry): { title: string; detail: string };
  render(): unknown;
};

let Journal: new () => JournalUnderTest;

beforeAll(async () => {
  vi.stubGlobal("location", { hash: "#journal", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  vi.stubGlobal("history", { state: null, replaceState: () => undefined });
  Journal = (await import("./journal-view")).SmartBoilerJournal as unknown as new () => JournalUnderTest;
});

afterAll(() => void vi.unstubAllGlobals());

const AT = Date.UTC(2026, 11, 8, 14, 40) / 1000;

function tab(language = "en"): JournalUnderTest {
  const journal = new Journal();
  journal.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states: {},
  } as unknown as HomeAssistant;
  journal.installation = { entities: {} } as unknown as Installation;
  return journal;
}

const EN = { t: (key: string) => localize("en", key), language: "en" };

describe("a settings save's changes (I22.19)", () => {
  it("reads each change, a withheld one without its values, whatever the entry holds", () => {
    const entry: JournalEntry = {
      at: AT,
      kind: "settings",
      changes: [
        { field: "curve.hard_min", before: 25, after: 30, unit: "°C", redacted: false },
        { field: "interface.mqtt_top", before: null, after: null, unit: null, redacted: true },
        // A withheld field whose entry holds values all the same: never kept.
        { field: "interface.mqtt_node", before: "old-node", after: "new-node", unit: null },
        { field: "", before: 1, after: 2 },
        { before: 1, after: 2 },
        "garbage",
        null,
        ["field", 1],
        { field: "signals.flow", before: "sensor.a", after: "sensor.b", unit: 5 },
      ],
    };
    expect(settingChanges(entry)).toEqual([
      { field: "curve.hard_min", before: 25, after: 30, unit: "°C", redacted: false },
      { field: "interface.mqtt_top", before: null, after: null, unit: null, redacted: true },
      { field: "interface.mqtt_node", before: null, after: null, unit: null, redacted: true },
      { field: "signals.flow", before: "sensor.a", after: "sensor.b", unit: null, redacted: false },
    ]);
    expect(settingChanges({ at: AT, kind: "settings" })).toBeNull(); // kept before I22.19
    expect(settingChanges({ at: AT, kind: "settings", changes: "curve" })).toBeNull();
    expect(settingChanges({ at: AT, kind: "settings", changes: [] })).toEqual([]);
  });

  it("words each value: none, on or off, a number with its unit, an entity's ID, a list", () => {
    expect(changeValue(null, "°C", EN)).toBe("not set");
    expect(changeValue("", null, EN)).toBe("not set");
    expect(changeValue(undefined, null, EN)).toBe("not set");
    expect(changeValue(true, null, EN)).toBe("on");
    expect(changeValue(false, null, EN)).toBe("off");
    expect(changeValue(30, "°C", EN)).toBe("30 °C");
    expect(changeValue(1.25, null, EN)).toBe("1.25");
    expect(changeValue(Number.NaN, "°C", EN)).toBe("—");
    expect(changeValue("sensor.flow", null, EN)).toBe("sensor.flow");
    expect(changeValue(["climate.a", "climate.b"], null, EN)).toBe("climate.a, climate.b");
    expect(changeValue([], null, EN)).toBe("not set");
    expect(changeValue({ a: "x".repeat(200) }, null, EN)).toHaveLength(80);
    expect(changeValue(1.5, "°C", { t: (key) => localize("pl", key), language: "pl" })).toBe("1,5 °C");
  });

  it("names a field by its section and its label in the settings, else its key", () => {
    const section = (key: string) => (key === "curve" ? "Heating curve" : null);
    expect(fieldName("curve.hard_min", section, (key) => (key === "hard_min" ? "Lowest water" : ""))).toBe(
      "Heating curve · Lowest water",
    );
    expect(fieldName("curve.slope", section, () => "")).toBe("Heating curve · slope");
    expect(fieldName("circuits.floor.max_flow", () => null, () => "")).toBe("circuits · floor · max flow");
    expect(fieldName("lonely", section, () => "")).toBe("lonely");
  });

  it("is told in the list: before → after with the unit, a withheld one only changed, the rest counted", () => {
    const journal = tab();
    journal.optionTexts = (key) =>
      key === "component.vtherm_smart_boiler.options.step.heating.data.flow" ? "Flow temperature" : "";
    const changes = [
      { field: "signals.flow", before: "sensor.a", after: "sensor.b", unit: null, redacted: false },
      { field: "curve.hard_min", before: 25, after: 30, unit: "°C", redacted: false },
      { field: "interface.mqtt_top", before: null, after: null, unit: null, redacted: true },
    ];
    expect(journal.entryText({ at: AT, kind: "settings", subject: "page", changes, reasons: ["signals", "curve"] })).toEqual({
      title: "Settings saved from this page",
      detail: "Signals · Flow temperature: sensor.a → sensor.b · Heating curve · hard min: 25 °C → 30 °C · interface · mqtt top: changed",
    });
    const many = Array.from({ length: 15 }, (_, i) => ({ field: `monitor.k${i}`, before: i, after: i + 1, unit: null, redacted: false }));
    const detail = journal.entryText({ at: AT, kind: "settings", changes: many }).detail;
    expect(detail.split(" · ").filter((part) => part.includes("→"))).toHaveLength(12);
    expect(detail).toMatch(/ · 3 more$/);
    // Kept before I22.19: the sections, as before; a save that changed nothing says so.
    expect(journal.entryText({ at: AT, kind: "settings", reasons: ["curve"] }).detail).toBe("Heating curve");
    expect(journal.entryText({ at: AT, kind: "settings", changes: [] }).detail).toBe("nothing changed");
    expect(journal.entryText({ at: AT, kind: "settings", changes: "x" }).detail).toBe("");
  });

  it("never shows a withheld value, in Polish too", () => {
    const journal = tab("pl");
    const detail = journal.entryText({
      at: AT,
      kind: "settings",
      changes: [{ field: "interface.mqtt_node", before: "secret-node", after: "other-node", unit: null, redacted: false }],
    }).detail;
    expect(detail).toBe("interface · mqtt node: zmieniono");
    expect(detail).not.toContain("secret");
  });
});

describe("a hot-water request and a restart of the boiler's interface (I22)", () => {
  it("are filed under the heat call and control", () => {
    expect(groupOf({ at: AT, kind: "hot_water_request" })).toBe("call");
    expect(groupOf({ at: AT, kind: "hot_water_request_end" })).toBe("call");
    expect(groupOf({ at: AT, kind: "interface_restart" })).toBe("control");
  });

  it("tell the request and how it ended, with when it was asked", () => {
    const journal = tab();
    expect(journal.entryText({ at: AT, kind: "hot_water_request" })).toEqual({ title: "Heat hot water now: asked", detail: "" });
    const end = (extra: Partial<JournalEntry>) =>
      journal.entryText({ at: AT, kind: "hot_water_request_end", since: AT - 300, ...extra });
    expect(end({ cause: "charge_started", duration: 70 })).toEqual({
      title: "Heat hot water now: request ended",
      detail: expect.stringMatching(/^the boiler started heating hot water after 1 min · asked at .*14:35$/),
    });
    expect(end({ cause: "charge_started", duration: null }).detail).toMatch(/^the boiler started heating hot water · asked at/);
    expect(end({ cause: "no_charge", duration: null }).detail).toMatch(/^no charge within 5 min · asked at/);
    expect(end({ cause: "unknown" }).detail).toMatch(/^not known whether a charge started: no hot-water signal/);
    expect(end({ cause: "cut_by_stop" }).detail).toMatch(/^cut short as Home Assistant or the plugin stopped/);
    // Wrong or missing: a code the page does not know as it is; no press time, none said.
    expect(end({ cause: "brand_new", since: undefined }).detail).toBe("brand_new");
    expect(end({ cause: "no_charge", since: Number.NaN }).detail).toBe("no charge within —");
    expect(end({ cause: "charge_started", duration: -5 }).detail).toMatch(/^the boiler started heating hot water · /);
    expect(end({ cause: undefined, since: undefined }).detail).toBe("");
  });

  it("tell a restart of the boiler's interface, and when control sent its commands again", () => {
    const journal = tab();
    expect(journal.entryText({ at: AT, kind: "interface_restart", duration: 27 })).toEqual({
      title: "The boiler's interface restarted",
      detail: "control sent its commands again after 27 s",
    });
    expect(journal.entryText({ at: AT, kind: "interface_restart", duration: null }).detail).toBe(
      "control was off, so nothing had to be sent again",
    );
    expect(journal.entryText({ at: AT, kind: "interface_restart" }).detail).toBe(
      "control was off, so nothing had to be sent again",
    );
    const pl = tab("pl");
    expect(pl.entryText({ at: AT, kind: "interface_restart", duration: 27 }).title).toBe("Interfejs kotła uruchomił się ponownie");
  });

  it("draw in the list and the lanes without failing", () => {
    const journal = tab();
    journal.answer = {
      entries: [
        { at: AT - 600, kind: "hot_water_request" },
        { at: AT - 540, kind: "hot_water_request_end", cause: "charge_started", since: AT - 600, duration: 60 },
        { at: AT - 300, kind: "interface_restart", duration: 27 },
        { at: AT - 60, kind: "settings", changes: [{ field: "curve.slope", before: 1.2, after: 1.4, unit: null }] },
      ],
      days: 14,
      max: 2000,
    };
    expect(() => journal.render()).not.toThrow();
  });
});

describe("the hold of VT's \"off\" moving (I26.2)", () => {
  const moved = (extra: Partial<JournalEntry>): JournalEntry => ({ at: AT, kind: "vt_off_hold", ...extra });

  it("is filed under control", () => {
    expect(groupOf(moved({}))).toBe("control");
  });

  it("tells the hold now and before, and the rule it follows", () => {
    const journal = tab();
    expect(journal.entryText(moved({ value: 90, previous: 120, reasons: ["learned"] }))).toEqual({
      title: "VT's \"off\" now held 90 s",
      detail: "was 120 s · learned: how soon the rooms called again over the last week",
    });
    expect(journal.entryText(moved({ value: 30, previous: 60, reasons: ["minimum"] })).detail).toBe(
      "was 60 s · the shortest: the rooms seldom called again soon, and VT has no activation delay",
    );
    expect(journal.entryText(moved({ value: 90, previous: 60, reasons: ["default"] })).detail).toMatch(/^was 60 s · the default/);
    // The owner's decision of 2026-12-09: no hold — VT's "off" followed at once.
    expect(journal.entryText(moved({ value: 0, previous: 30, reasons: ["none"] }))).toEqual({
      title: "VT's \"off\" now followed at once",
      detail: "was 30 s · none: the rooms seldom called again soon, and VT's activation delay keeps it from coming back sooner",
    });
    expect(tab("pl").entryText(moved({ value: 0, previous: 30, reasons: ["none"] })).title).toBe("„Wyłącz” VT wykonywane teraz od razu");
    expect(tab("pl").entryText(moved({ value: 90, previous: 120, reasons: ["learned"] })).detail).toMatch(/^było 120 s · wyuczone/);
  });

  it("says nothing it cannot read: a value of the wrong type, a rule it does not know", () => {
    const journal = tab();
    expect(journal.entryText(moved({}))).toEqual({ title: "The hold of VT's \"off\" changed", detail: "" });
    expect(journal.entryText(moved({ value: Number.NaN, previous: -5, reasons: ["brand_new"] }))).toEqual({
      title: "The hold of VT's \"off\" changed",
      detail: "",
    });
    const wrong = { at: AT, kind: "vt_off_hold", value: "90", previous: null, reasons: [] } as unknown as JournalEntry;
    expect(journal.entryText(wrong)).toEqual({ title: "The hold of VT's \"off\" changed", detail: "" });
  });

  it("draws in the list and the lanes without failing", () => {
    const journal = tab();
    journal.answer = { entries: [moved({ value: 90, previous: 120, reasons: ["learned"] })], days: 14, max: 2000 };
    expect(() => journal.render()).not.toThrow();
  });
});

describe("a circuit behind a mixing valve (I28.5)", () => {
  const target = (extra: Partial<JournalEntry>): JournalEntry => ({ at: AT, kind: "mixing_target", subject: "floor", ...extra });
  const closed = (extra: Partial<JournalEntry>): JournalEntry => ({ at: AT, kind: "mixing_closed", subject: "floor", ...extra });
  const withCircuits = (language = "en") => {
    const journal = tab(language);
    journal.installation = {
      entities: {},
      circuits: [
        { id: "floor", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null, zones: [] },
        { id: "2", name: "2", control: "mixing_valve", fixed_temperature: null, max_flow: 40, needed: null, zones: [] },
      ],
    } as unknown as Installation;
    return journal;
  };

  it("files the target with the water and the safety close with control", () => {
    expect(groupOf(target({}))).toBe("water");
    expect(groupOf(closed({}))).toBe("control");
  });

  it("tells the circuit's target, its first and each change with the one before, by the circuit's name", () => {
    const journal = withCircuits();
    expect(journal.entryText(target({ value: 32 }))).toEqual({
      title: "Floor: Mixed water setpoint set to 32.0 °C",
      detail: "the setpoint the plugin gives the mixing valve",
    });
    expect(journal.entryText(target({ value: 30, previous: 32 })).title).toBe("Floor: Mixed water setpoint 30.0 °C (was 32.0 °C)");
    expect(journal.entryText(target({ subject: "2", value: 30 })).title).toBe(
      "Circuit 2 · mixing valve run by the plugin: Mixed water setpoint set to 30.0 °C",
    );
    expect(withCircuits("pl").entryText(target({ value: 30, previous: 32 })).title).toBe(
      "Floor: Zadana wody zmieszanej 30,0 °C (było 32,0 °C)",
    );
  });

  it("tells it in Home Assistant's unit", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    try {
      expect(withCircuits().entryText(target({ value: 30, previous: 35 })).title).toBe("Floor: Mixed water setpoint 86.0 °F (was 95.0 °F)");
    } finally {
      followUnit(undefined);
    }
  });

  it("tells a safety close and its cause; a cause it does not know is not said", () => {
    const journal = withCircuits();
    expect(journal.entryText(closed({ cause: "too_hot" }))).toEqual({
      title: "Floor: Mixing valve closed for safety",
      detail: "The mixed water was too hot.",
    });
    expect(journal.entryText(closed({ cause: "sensor_lost" })).detail).toBe("The mixed water's sensor was lost.");
    expect(journal.entryText(closed({ cause: "gremlins" })).detail).toBe("");
    expect(withCircuits("pl").entryText(closed({ cause: "too_hot" }))).toEqual({
      title: "Floor: Zawór mieszający zamknięty dla bezpieczeństwa",
      detail: "Woda zmieszana była za gorąca.",
    });
  });

  it("says nothing it cannot read: a value of the wrong type, a circuit no longer there or none", () => {
    const journal = withCircuits();
    expect(journal.entryText(target({ value: Number.NaN, previous: 30 })).title).toBe("Floor: The mixed water's setpoint changed");
    const wrong = { at: AT, kind: "mixing_target", subject: "floor", value: "32", previous: "30" } as unknown as JournalEntry;
    expect(journal.entryText(wrong).title).toBe("Floor: The mixed water's setpoint changed");
    expect(journal.entryText(target({ value: 30, previous: Number.POSITIVE_INFINITY })).title).toBe("Floor: Mixed water setpoint set to 30.0 °C");
    expect(journal.entryText(target({ subject: "gone", value: 30 })).title).toBe("gone: Mixed water setpoint set to 30.0 °C");
    expect(journal.entryText(target({ subject: undefined, value: 30 })).title).toBe("A mixed circuit: Mixed water setpoint set to 30.0 °C");
    // A journal of an installation the page does not have: the entry's own ID.
    expect(tab().entryText(closed({ cause: "too_hot" })).title).toBe("floor: Mixing valve closed for safety");
  });

  it("draws in the list and the lanes without failing", () => {
    const journal = withCircuits();
    journal.answer = {
      entries: [target({ value: 32 }), closed({ cause: "too_hot" }), target({ value: 30, previous: 32 })],
      days: 14,
      max: 2000,
    };
    expect(() => journal.render()).not.toThrow();
  });
});
