// I22: the Journal tab tells the new entries — "Heat hot water now" asked and how its request
// ended, a restart of the boiler's interface, and what a settings save changed (before → after
// with its unit; a withheld value only "changed") — from what the plugin keeps, each part checked:
// a part of the wrong type or missing reads as not said, never a crash.
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import {
  changeValue,
  fieldName,
  fieldValue,
  groupOf,
  settingChanges,
  type JournalAnswer,
  type JournalEntry,
} from "./journal";
import integrationEn from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import integrationPl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  optionTexts: ((key: string) => string) | null;
  texts: ((key: string) => string) | null;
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

  it("words the limit of open valves' change as the form's two choices, any other field as a value", () => {
    const PL = { t: (key: string) => localize("pl", key), language: "pl" };
    expect(fieldValue("control.valve_guard", true, null, EN)).toBe("yes, hold heating and alarm");
    expect(fieldValue("control.valve_guard", false, null, EN)).toBe("no, alarm only");
    expect(fieldValue("control.valve_guard", true, null, PL)).toBe("tak, blokada i alarm");
    expect(fieldValue("control.valve_guard", false, null, PL)).toBe("nie, tylko alarm");
    // another field's yes or no stays "on" or "off"; a number keeps its unit
    expect(fieldValue("control.other_switch", true, null, EN)).toBe("on");
    expect(fieldValue("control.other_switch", false, null, EN)).toBe("off");
    expect(fieldValue("curve.hard_min", 30, "°C", EN)).toBe("30 °C");
    // a stored value that is no yes or no (an older or hand-edited entry) is said as any value,
    // never as a choice it is not, and never a crash
    expect(fieldValue("control.valve_guard", null, null, EN)).toBe("not set");
    expect(fieldValue("control.valve_guard", undefined, null, EN)).toBe("not set");
    expect(fieldValue("control.valve_guard", "alarm_only", null, EN)).toBe("alarm_only");
    expect(fieldValue("control.valve_guard", 1, null, EN)).toBe("1");
    expect(fieldValue("control.valve_guard", Number.NaN, null, EN)).toBe("—");
    expect(fieldValue("control.valve_guard", [true], null, EN)).toBe("on");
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

  // The entry says that a safety close was asked for (the plugin cannot know the valve closed), in
  // the page's words for the entry — whatever they are — with the circuit put first.
  const closeTitle = (language: string, circuit: string): string =>
    localize(language, "journal.mixing_circuit", { circuit, text: localize(language, "journal.mixing_closed") });

  it("tells a safety close and its cause; a cause it does not know is not said", () => {
    const journal = withCircuits();
    expect(journal.entryText(closed({ cause: "too_hot" }))).toEqual({
      title: closeTitle("en", "Floor"),
      detail: "The mixed water was too hot.",
    });
    expect(journal.entryText(closed({ cause: "sensor_lost" })).detail).toBe("The mixed water's sensor was lost.");
    expect(journal.entryText(closed({ cause: "gremlins" })).detail).toBe("");
    expect(withCircuits("pl").entryText(closed({ cause: "too_hot" }))).toEqual({
      title: closeTitle("pl", "Floor"),
      detail: "Woda zmieszana była za gorąca.",
    });
  });

  it("does not say the valve is closed: only that a safety close was asked for", () => {
    const en = withCircuits().entryText(closed({ cause: "too_hot" })).title;
    const pl = withCircuits("pl").entryText(closed({ cause: "too_hot" })).title;
    expect(en).not.toMatch(/closed/i);
    expect(en).toMatch(/ask|request|tried|told|attempt|sent|issued|order|command/i);
    expect(pl).not.toMatch(/zamknięty|zamknięta|zamknięte|zamknięto/i);
    expect(pl).toMatch(/zamknięci|zamykani|zamknąć|zamknij|zażąd|poprosz|prób|polec|wysła|wydan|nakaz/i);
    expect(localize("en", "journal.mixing_closed")).not.toMatch(/closed/i);
    expect(localize("pl", "journal.mixing_closed")).not.toMatch(/zamknięty|zamknięta|zamknięte|zamknięto/i);
    // the same entry with a cause the page does not know says the same, and no cause
    const unknown = withCircuits().entryText(closed({ cause: "gremlins" }));
    expect(unknown.title).toBe(en);
    expect(unknown.detail).toBe("");
    // and with no cause at all
    expect(withCircuits().entryText(closed({})).detail).toBe("");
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
    expect(tab().entryText(closed({ cause: "too_hot" })).title).toBe(closeTitle("en", "floor"));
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

// W33.7 (docs/en/development/plans/plan-w33-outdoor-cutoff.md, "What the user sees"): one entry where the
// outdoor cut-off begins to hold central heating off and one where it ends — the outdoor value
// (°C, as the plugin keeps it), its source as the one reason, the threshold (°C) and, on an end,
// the cause: `below` or `no_live_reading`. Written from the plan, not from the code.
describe("the outdoor cut-off begins and ends (W33.7)", () => {
  type Extra = Record<string, unknown>;
  const start = (extra: Extra = {}) =>
    ({ at: AT, kind: "cutoff_start", reasons: ["sensor"], value: 25.3, threshold: 20, ...extra }) as unknown as JournalEntry;
  const end = (extra: Extra = {}) =>
    ({ at: AT, kind: "cutoff_end", reasons: ["sensor"], value: 18.5, threshold: 20, cause: "below", ...extra }) as unknown as JournalEntry;
  /** The integration's texts as the page receives them from Home Assistant: a dotted key under
   * `component.<domain>.`, as in the integration's translation file. The source's words are there. */
  const textsOf = (tree: unknown) => (key: string): string => {
    let node: unknown = tree;
    for (const part of key.split(".").slice(2)) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
  const withTexts = (language: string): JournalUnderTest => {
    const journal = tab(language);
    journal.texts = textsOf(language === "pl" ? integrationPl : integrationEn);
    return journal;
  };
  const said = (entry: JournalEntry, language = "en"): string => {
    const { title, detail } = withTexts(language).entryText(entry);
    return `${title} | ${detail}`;
  };
  /** A figure that is not one, a raw key or a code the page has no words for. */
  const NEVER = /NaN|undefined|null|\[object|Infinity|\bjournal\.[a-z_]+|\bcutoff_(start|end)\b|\bno_live_reading\b|\baverage_24h\b|\bcold_day\b/;
  const has = (text: string, value: number, unit = "°C", comma = false): boolean => {
    const [whole, fraction] = String(value).split(".");
    const point = comma ? "," : "\\.";
    const digits = fraction ? `${whole}${point}${fraction}` : `${whole}(${point}0)?`;
    return new RegExp(`(^|[^\\d.,])${digits} ${unit}`).test(text);
  };

  it("files the two with control, wherever the page puts them: no crash", () => {
    expect(() => groupOf(start())).not.toThrow();
    expect(() => groupOf(end())).not.toThrow();
  });

  it("tells the start: the heating held off, the outdoor value and the threshold", () => {
    const text = said(start());
    expect(text).toMatch(/held off|cut-off/i);
    expect(has(text, 25.3)).toBe(true);
    expect(has(text, 20)).toBe(true);
    expect(text).not.toMatch(NEVER);
    expect(tab().entryText(start()).title).not.toBe("");
  });

  it("tells the end with its cause: the outdoor temperature fell, or there was no live reading", () => {
    const below = said(end({ cause: "below" }));
    const lost = said(end({ cause: "no_live_reading", reasons: ["held"], value: 25 }));
    expect(below).not.toBe(lost);
    expect(has(below, 18.5)).toBe(true);
    expect(has(below, 20)).toBe(true);
    expect(has(lost, 25)).toBe(true);
    expect(below).not.toMatch(NEVER);
    expect(lost).not.toMatch(NEVER);
    // The end is not the start: another title.
    expect(tab().entryText(end()).title).not.toBe(tab().entryText(start()).title);
  });

  it("tells the source: sensor, weather, held, the last day's mean, the cold-day value", () => {
    // The source's words come from the integration's texts, as the reasons' do.
    const sources = ["sensor", "weather", "held", "average_24h", "cold_day"];
    const texts = sources.map((source) => said(start({ reasons: [source] })));
    expect(new Set(texts).size).toBe(5);
    for (const source of sources) {
      expect(said(start({ reasons: [source] })), source).not.toMatch(NEVER);
      expect(said(end({ reasons: [source] })), source).not.toMatch(NEVER);
    }
    expect(said(start({ reasons: ["sensor"] }))).toContain("Boiler's outdoor sensor");
    expect(said(start({ reasons: ["sensor"] }), "pl")).not.toContain("Boiler's outdoor sensor");
    // Without the integration's texts (not loaded yet) the source is left out, never a raw code.
    const bare = tab().entryText(start({ reasons: ["sensor"] }));
    expect(`${bare.title} ${bare.detail}`).not.toMatch(/\bsensor\b/);
    // A source it has no words for says nothing.
    expect(said(start({ reasons: ["gremlins"] }))).toBe(said(start({ reasons: [] })));
  });

  it("tells the value and the threshold in Home Assistant's unit", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    try {
      const text = said(start({ value: 25, threshold: 20 }));
      expect(has(text, 77, "°F")).toBe(true);
      expect(has(text, 68, "°F")).toBe(true);
      expect(text).not.toMatch(/°C/);
      const ended = said(end({ value: 18.5, threshold: 20, cause: "below" }));
      expect(has(ended, 65.3, "°F")).toBe(true);
      expect(has(ended, 68, "°F")).toBe(true);
    } finally {
      followUnit(undefined);
    }
  });

  it("tells all of it in Polish, with the decimal comma and no raw key", () => {
    for (const entry of [start(), end({ cause: "below" }), end({ cause: "no_live_reading" })]) {
      const pl = said(entry, "pl");
      expect(pl).not.toBe(said(entry, "en"));
      expect(pl).not.toMatch(NEVER);
    }
    expect(has(said(start(), "pl"), 25.3, "°C", true)).toBe(true);
    expect(has(said(start(), "pl"), 20, "°C", true)).toBe(true);
    expect(said(end({ cause: "below" }), "pl")).not.toBe(said(end({ cause: "no_live_reading" }), "pl"));
  });

  it("says nothing it cannot read: a value or a threshold of the wrong type, missing or out of range", () => {
    const bad: unknown[] = [undefined, null, "abc", "", Number.NaN, Number.POSITIVE_INFINITY, [25], { v: 25 }, true, 500, -300];
    for (const value of bad) {
      for (const field of ["value", "threshold"]) {
        for (const make of [start, end]) {
          const entry = make({ [field]: value });
          expect(() => tab().entryText(entry), `${field} ${String(value)}`).not.toThrow();
          expect(said(entry), `${field} ${String(value)}`).not.toMatch(NEVER);
        }
      }
    }
  });

  it("does not tell a temperature no weather has, in either part", () => {
    for (const value of [500, -300]) {
      for (const field of ["value", "threshold"]) {
        for (const make of [start, end]) {
          expect(said(make({ [field]: value })), `${field} ${value}`).not.toMatch(/(^|[^\d])(500|300)(\.0)? °C/);
        }
      }
    }
  });

  it("never makes up a figure: where the threshold is missing, the text carries no °C figure for it", () => {
    for (const make of [start, end]) {
      const none = { threshold: undefined, value: undefined };
      expect(said(make(none))).not.toMatch(/\d/);
    }
    // An entry kept before the threshold was kept reads as it was: the value alone.
    const text = said(start({ threshold: undefined }));
    expect(has(text, 25.3)).toBe(true);
    expect(text).not.toMatch(/(^|[^\d.])20(\.0)? °C/);
  });

  it("says nothing of a source or a cause it does not know, or of the wrong type", () => {
    for (const reasons of [undefined, null, [], [""], ["gremlins"], [5], "sensor", { 0: "sensor" }]) {
      const text = said(start({ reasons }));
      expect(text, JSON.stringify(reasons)).not.toMatch(NEVER);
      expect(text, JSON.stringify(reasons)).not.toMatch(/gremlins/);
    }
    for (const cause of [undefined, null, "", "gremlins", 5, ["below"], {}]) {
      const text = said(end({ cause }));
      expect(text, JSON.stringify(cause)).not.toMatch(NEVER);
      expect(text, JSON.stringify(cause)).not.toMatch(/gremlins/);
    }
    // An end without a cause is told as an end, and not as one of the two causes.
    expect(said(end({ cause: undefined }))).not.toBe(said(end({ cause: "below" })));
    expect(said(end({ cause: "gremlins" }))).toBe(said(end({ cause: undefined })));
  });

  it("draws in the list and the lanes without failing, well formed or not", () => {
    const journal = tab();
    journal.answer = {
      entries: [start(), end(), end({ cause: "no_live_reading" }), start({ value: "x", threshold: null, reasons: 7 })],
      days: 14,
      max: 2000,
    };
    expect(() => journal.render()).not.toThrow();
  });
});

// O9: a setting change's value is told in Home Assistant's unit — the plugin keeps °C and kelvin;
// the page converts a temperature by x·9/5+32, a difference by x·9/5, a rate "per kelvin" by
// x/1.8, with at most one decimal for a temperature or a difference.
describe("a changed value in Home Assistant's unit (O9)", () => {
  const fahrenheit = () => followUnit({ config: { unit_system: { temperature: "°F" } } });
  const celsius = () => followUnit({ config: { unit_system: { temperature: "°C" } } });
  afterEach(() => followUnit(undefined)); // no later test inherits °F

  it("tells a temperature in °F, a difference by the scale alone, with one decimal at most", () => {
    fahrenheit();
    expect(changeValue(20, "°C", EN)).toBe("68 °F");
    expect(changeValue(23.89, "°C", EN)).toBe("75 °F");
    expect(changeValue(0, "°C", EN)).toBe("32 °F");
    expect(changeValue(-10, "°C", EN)).toBe("14 °F");
    expect(changeValue(1, "K", EN)).toBe("1.8 °F");
    expect(changeValue(1.67, "K", EN)).toBe("3 °F");
    expect(changeValue(0, "K", EN)).toBe("0 °F");
    expect(changeValue(5, "K", EN)).toBe("9 °F");
    expect(changeValue(0.5, "K", EN)).toBe("0.9 °F");
    expect(changeValue(21.9, "°C", EN)).toBe("71.4 °F"); // 71.42 cut to one decimal
  });

  it("tells a rate per kelvin per °F, and the unit of one in the same system", () => {
    fahrenheit();
    expect(changeValue(1, "K/min", EN)).toBe("1.8 °F/min");
    expect(changeValue(0.5, "K/min", EN)).toBe("0.9 °F/min");
    expect(changeValue(1.8, "kW/K", EN)).toBe("1 kW/°F"); // per kelvin, divided by 1.8
    expect(changeValue(0.36, "kW/K", EN)).toBe("0.2 kW/°F");
  });

  it("tells degree-days and a quantity per kelvin or per degree-day in °F, by the plugin's own rules", () => {
    // `units.py` `_IN_KELVIN`: "K·d" → "{u}·d" with power 1 (× 1.8), "/K" → "/{u}" and "/K·d" →
    // "/{u}·d" with power −1 (÷ 1.8); three decimals at most, as any unit but a plain kelvin.
    fahrenheit();
    expect(changeValue(1, "K·d", EN)).toBe("1.8 °F·d");
    expect(changeValue(2.5, "K·d", EN)).toBe("4.5 °F·d");
    expect(changeValue(0, "K·d", EN)).toBe("0 °F·d");
    expect(changeValue(1.8, "/K", EN)).toBe("1 /°F");
    expect(changeValue(3.6, "/K", EN)).toBe("2 /°F");
    expect(changeValue(0.1, "/K", EN)).toBe("0.056 /°F"); // 0.0555… to three decimals
    expect(changeValue(0.9, "/K·d", EN)).toBe("0.5 /°F·d");
    expect(changeValue(1.8, "/K·d", EN)).toBe("1 /°F·d");
    expect(changeValue(0, "/K·d", EN)).toBe("0 /°F·d");
    // Not told with one decimal as a plain kelvin is: three decimals.
    expect(changeValue(1.23456, "K·d", EN)).toBe("2.222 °F·d");
  });

  it("tells every unit measured in kelvin in °C as °C, its number as it is", () => {
    celsius();
    expect(changeValue(2.5, "K·d", EN)).toBe("2.5 °C·d");
    expect(changeValue(0.4, "kW/K", EN)).toBe("0.4 kW/°C");
    expect(changeValue(1.5, "K/min", EN)).toBe("1.5 °C/min");
    expect(changeValue(3.6, "/K", EN)).toBe("3.6 /°C");
    expect(changeValue(0.9, "/K·d", EN)).toBe("0.9 /°C·d");
    followUnit(undefined); // Home Assistant's unit not known: °C as well
    expect(changeValue(0.4, "kW/K", EN)).toBe("0.4 kW/°C");
    expect(changeValue(1.5, "K/min", EN)).toBe("1.5 °C/min");
  });

  it("tells a non-finite value of a unit measured in kelvin as a dash in °F", () => {
    fahrenheit();
    for (const unit of ["K·d", "/K", "/K·d", "kW/K", "K/min"]) {
      expect(changeValue(Number.NaN, unit, EN)).toBe("—");
      expect(changeValue(Number.POSITIVE_INFINITY, unit, EN)).toBe("—");
      expect(changeValue(null, unit, EN)).toBe("not set");
    }
  });

  it("tells the number in the user's language, with the unit after it", () => {
    fahrenheit();
    const polish = { t: (key: string) => localize("pl", key), language: "pl" };
    expect(changeValue(1, "K", polish)).toBe("1,8 °F");
    expect(changeValue(20, "°C", polish)).toBe("68 °F");
  });

  it("tells nothing else in °F: a unit that is no temperature's stays as it is", () => {
    fahrenheit();
    expect(changeValue(50, "%", EN)).toBe("50 %");
    expect(changeValue(3.5, "kW", EN)).toBe("3.5 kW");
    expect(changeValue(15, "min", EN)).toBe("15 min");
    expect(changeValue(1.25, null, EN)).toBe("1.25");
    expect(changeValue(0.123456, "kW", EN)).toBe("0.123 kW"); // the old three decimals stay
  });

  it("tells a °C value as °C and a kelvin difference as °C, never as K", () => {
    celsius();
    expect(changeValue(20, "°C", EN)).toBe("20 °C");
    expect(changeValue(1, "K", EN)).toBe("1 °C");
    expect(changeValue(1.5, "K", EN)).toBe("1.5 °C");
    expect(changeValue(0.5, "K", EN)).toBe("0.5 °C");
    expect(changeValue(1, "K", { t: (key) => localize("pl", key), language: "pl" })).toBe("1 °C");
  });

  it("tells a °C value as °C when Home Assistant's unit is not known", () => {
    followUnit(undefined);
    expect(changeValue(20, "°C", EN)).toBe("20 °C");
    expect(changeValue(1, "K", EN)).toBe("1 °C");
    followUnit({});
    expect(changeValue(20, "°C", EN)).toBe("20 °C");
    followUnit({ config: { unit_system: { temperature: "K" } } }); // a unit it does not know
    expect(changeValue(20, "°C", EN)).toBe("20 °C");
  });

  it("tells a unit that is no temperature's in °C as it always did", () => {
    celsius();
    expect(changeValue(50, "%", EN)).toBe("50 %");
    expect(changeValue(3.5, "kW", EN)).toBe("3.5 kW");
    expect(changeValue(15, "min", EN)).toBe("15 min");
    expect(changeValue(1.25, null, EN)).toBe("1.25");
  });

  it("converts nothing wrong or missing in °F: not a number, no value, a yes or no, a text", () => {
    fahrenheit();
    expect(changeValue(Number.NaN, "°C", EN)).toBe("—");
    expect(changeValue(Number.NaN, "K", EN)).toBe("—");
    expect(changeValue(Number.POSITIVE_INFINITY, "°C", EN)).toBe("—");
    expect(changeValue(Number.NEGATIVE_INFINITY, "K/min", EN)).toBe("—");
    expect(changeValue(null, "°C", EN)).toBe("not set");
    expect(changeValue(undefined, "K", EN)).toBe("not set");
    expect(changeValue("", "°C", EN)).toBe("not set");
    expect(changeValue(true, "°C", EN)).toBe("on");
    expect(changeValue(false, "K", EN)).toBe("off");
    // A text that reads as a number is a text (an entity's ID, a name): never converted.
    expect(changeValue("20", "°C", EN)).toBe("20");
    expect(changeValue("sensor.flow", "°C", EN)).toBe("sensor.flow");
    // A list's items carry no unit: told as they are.
    expect(changeValue([20, 30], "°C", EN)).toBe("20, 30");
    expect(changeValue([], "°C", EN)).toBe("not set");
  });

  it("converts nothing wrong or missing in °C either", () => {
    celsius();
    expect(changeValue(Number.NaN, "K", EN)).toBe("—");
    expect(changeValue(null, "K", EN)).toBe("not set");
    expect(changeValue(true, "K", EN)).toBe("on");
    expect(changeValue("1", "K", EN)).toBe("1");
  });

  it("follows the unit as Home Assistant changes it, and the reset leaves °C", () => {
    fahrenheit();
    expect(changeValue(20, "°C", EN)).toBe("68 °F");
    celsius();
    expect(changeValue(20, "°C", EN)).toBe("20 °C");
    followUnit(undefined);
    expect(changeValue(20, "°C", EN)).toBe("20 °C");
  });
});

describe("what a probe of the boiler's setpoint found (W32, Q2)", () => {
  const found = (extra: Record<string, unknown> = {}) =>
    ({ at: AT, kind: "lowest_water_found", value: 43.3, previous: 37.5, ...extra }) as unknown as JournalEntry;
  const refused = (extra: Record<string, unknown> = {}) =>
    ({ at: AT, kind: "probe_not_followed", value: 43.3, previous: 45.5, ...extra }) as unknown as JournalEntry;
  const LEAKS = /undefined|null|NaN|Infinity|\{\w+\}|journal\./;

  it("tells the boiler's own lowest water beside the request, and a boiler that did not follow", () => {
    const journal = tab();
    const lowest = journal.entryText(found());
    const not = journal.entryText(refused());
    expect(lowest.title).not.toBe("");
    expect(not.title).not.toBe("");
    expect(lowest.title).not.toBe(not.title);
    expect(lowest.detail).toContain("43.3");
    expect(lowest.detail).toContain("37.5");
    expect(not.detail).toContain("43.3");
    expect(not.detail).toContain("45.5");
    for (const text of [lowest, not]) expect(`${text.title} ${text.detail}`).not.toMatch(LEAKS);
  });

  it("tells it in Polish and in Fahrenheit", () => {
    expect(tab("pl").entryText(found()).detail).toContain("43,3");
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    expect(tab().entryText(found()).detail).toContain("109.9");
    followUnit(undefined);
  });

  it("tells what it can where a value is missing, and never a wrong one", () => {
    const journal = tab();
    for (const make of [found, refused]) {
      for (const value of [undefined, null, "warm", Number.NaN, Number.POSITIVE_INFINITY, true, [], {}]) {
        for (const key of ["value", "previous"]) {
          const text = journal.entryText(make({ [key]: value }));
          expect(text.title).not.toBe("");
          expect(`${text.title} ${text.detail}`).not.toMatch(LEAKS);
        }
      }
    }
    // no value shown: no detail, not a half sentence; only the request missing: the value alone
    expect(journal.entryText(found({ value: null })).detail).toBe("");
    expect(journal.entryText(found({ previous: null })).detail).toContain("43.3");
    expect(journal.entryText(found({ previous: null })).detail).not.toContain("37.5");
  });

  it("files the lowest water with the water, a boiler that did not follow with control's own acts", () => {
    expect(groupOf(found())).toBe("water");
    expect(groupOf(refused())).toBe("control");
  });
});
