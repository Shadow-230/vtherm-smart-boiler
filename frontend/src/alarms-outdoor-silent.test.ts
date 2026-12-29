// @vitest-environment happy-dom
// W21 (docs/en/development/plans/plan-w21-vt-safety-warning.md; the owner, 2026-12-28): under the
// warning that VT gets nothing new from its outdoor sensor, the page and the dashboard's alarms
// widget name the sensor that is silent and the rooms whose heat VT has cut so far. Wrong, missing
// and mixed-up input: a list that is none, names that are no text, a sensor that is gone, the
// warning off or not known — nothing throws, nothing is guessed, no raw key is shown.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";
import plugin from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pluginPl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import type { AlarmsView } from "./alarms";
import "./dashboard-widgets"; // defines the widgets' elements
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ALARMS_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { localize } from "./localize";
import { outdoorSilenceLines } from "./status";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => followUnit());

const KEY = "alarm_outdoor_silent";
const ALARM = "binary_sensor.silent";
const SENSOR = "sensor.outside";
const NEVER = /undefined|NaN|\[object|\bnull\b|checks\.|\{\w+\}/;

const textsOf = (tree: unknown) => (key: string): string => {
  let node: unknown = tree;
  for (const part of key.split(".").slice(2)) {
    if (typeof node !== "object" || node === null) return "";
    node = (node as Record<string, unknown>)[part];
  }
  return typeof node === "string" ? node : "";
};
const TEXTS = { en: textsOf(plugin), pl: textsOf(pluginPl) };
type Language = "en" | "pl";

const entity = (id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id: id, state, attributes, last_changed: "", last_updated: "",
});
const statesOf = (attributes: Record<string, unknown>, state = "on", ...more: HassEntity[]) =>
  Object.fromEntries([entity(ALARM, state, attributes), ...more].map((e) => [e.entity_id, e]));
const outside = entity(SENSOR, "unavailable", { friendly_name: "Terrace" });
const lines = (states: Record<string, HassEntity>, language: Language = "en", key = KEY, id: string | null = ALARM) =>
  outdoorSilenceLines((k, v) => localize(language, k, v), states, key, id);

const CUT = { sensors: [SENSOR], rooms_held: ["Living room", "Bedroom"] };

describe("what stands under the warning (outdoorSilenceLines)", () => {
  it("names the sensor and the rooms, in English and in Polish", () => {
    expect(lines(statesOf(CUT, "on", outside))).toEqual(["Silent: Terrace", "Rooms whose heat VT has cut: Living room, Bedroom"]);
    expect(lines(statesOf(CUT, "on", outside), "pl")).toEqual(["Milczy: Terrace", "Pokoje ograniczone przez VT: Living room, Bedroom"]);
  });

  it("says so while VT has cut no room yet", () => {
    const early = statesOf({ sensors: [SENSOR], rooms_held: [] }, "on", outside);
    expect(lines(early)).toEqual(["Silent: Terrace", "VT has cut no room's heat so far"]);
    expect(lines(early, "pl")[1]).toBe("VT nie ograniczył jeszcze żadnego pokoju");
  });

  it("names two sensors, and one that is gone or has no name by its entity", () => {
    const two = { sensors: [SENSOR, "sensor.gone", "sensor.nameless"], rooms_held: [] };
    const nameless = entity("sensor.nameless", "unknown", { friendly_name: "  " });
    expect(lines(statesOf(two, "on", outside, nameless))[0]).toBe("Silent: Terrace, sensor.gone, sensor.nameless");
    const odd = entity(SENSOR, "5", { friendly_name: 7 });
    expect(lines(statesOf(CUT, "on", odd))[0]).toBe(`Silent: ${SENSOR}`);
  });

  it("says nothing while the warning is off, not known or its entity is gone", () => {
    for (const state of ["off", "unknown", "unavailable", ""]) expect(lines(statesOf(CUT, state, outside)), state).toEqual([]);
    expect(lines({})).toEqual([]);
    expect(lines(statesOf(CUT), "en", KEY, null)).toEqual([]);
  });

  it("says nothing for another alarm, though its entity holds the same attributes", () => {
    for (const key of ["outdoor_sensor_problem", "alarm_circuit_too_hot", "", "alarm_outdoor_silent_extra"]) {
      expect(lines(statesOf(CUT, "on", outside), "en", key), key).toEqual([]);
    }
  });

  it.each([["missing", undefined], ["null", null], ["a text", "Bedroom"], ["a number", 3], ["an object", { 0: "Bedroom" }], ["a flag", true]])(
    "leaves out a list that is %s, never saying that no room was cut",
    (_what, wrong) => {
      expect(lines(statesOf({ sensors: wrong, rooms_held: wrong }))).toEqual([]);
    },
  );

  it("keeps the names among other things, and guesses nothing from a list with no name in it", () => {
    expect(lines(statesOf({ sensors: [7, SENSOR, null, ""], rooms_held: ["", "Bath", {}, Number.NaN] }, "on", outside))).toEqual([
      "Silent: Terrace",
      "Rooms whose heat VT has cut: Bath",
    ]);
    expect(lines(statesOf({ sensors: [null], rooms_held: [7] }))).toEqual([]);
  });
});

const ENTITIES = { [KEY]: ALARM, control_state: "sensor.control_state" };
const INSTALLATION = {
  entry_id: "abc", title: "Boiler", entities: ENTITIES, signals: {},
  boiler: { type: "single_tank", dhw: "storage", condensing: true }, circuits: [], weather: null, curve: null, short_burn_min: 10,
} as unknown as Installation;
const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

describe("the dashboard's alarms widget", () => {
  async function widget(states: Record<string, HassEntity>, language: Language = "en", key = KEY) {
    const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
    for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
    host.registerPlugin(definition);
    host.hass.setLanguage(language);
    const alarm = { key, level: "warning", entity_id: ALARM, reason: null, finding: null, limit: null, since: null, why: null };
    host.hass.setWebSocketHandler((message) => {
      if (message.type === "vtherm_smart_boiler/alarms") {
        return { alarms: [alarm], unknown: [], shortfalls: {}, checks: [] } as unknown as AlarmsView;
      }
      if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
      throw { code: "unknown_command", message: String(message.type) };
    });
    const entry = host
      .resolved("global_widget")
      .find((found) => (found.contribution as { component: string }).component === ALARMS_WIDGET_TAG) as PlacedEntry;
    const element = (await host.render(entry, {})) as unknown as HTMLElement & {
      hass: HomeAssistant; texts: unknown; updateComplete: Promise<unknown>;
    };
    await settle();
    element.texts = TEXTS[language];
    const show = async (now: Record<string, HassEntity>) => {
      element.hass = { ...element.hass, states: now } as HomeAssistant;
      await element.updateComplete;
    };
    await show(states);
    const root = element.shadowRoot as ShadowRoot;
    const found = () => [...root.querySelectorAll(`li.alarm[data-key="${key}"] > .found`)].map((line) => fold(line.textContent));
    return { root, found, show };
  }

  it("names the sensor and the rooms under the warning, with no press on Why?", async () => {
    const { root, found } = await widget(statesOf(CUT, "on", outside));
    expect(root.querySelector(".why-part")).toBeNull();
    expect(found()).toEqual(["Silent: Terrace", "Rooms whose heat VT has cut: Living room, Bedroom"]);
    expect((await widget(statesOf(CUT, "on", outside), "pl")).found()[0]).toBe("Milczy: Terrace");
  });

  it("follows the entity: a room cut later is named", async () => {
    const { found, show } = await widget(statesOf({ sensors: [SENSOR], rooms_held: [] }, "on", outside));
    expect(found()[1]).toBe("VT has cut no room's heat so far");
    await show(statesOf(CUT, "on", outside));
    expect(found()[1]).toBe("Rooms whose heat VT has cut: Living room, Bedroom");
  });

  it("shows no junk for wrong attributes, no entity and another alarm", async () => {
    for (const states of [{}, statesOf({}), statesOf({ sensors: 7, rooms_held: { a: 1 } }), statesOf({ sensors: [null], rooms_held: [Number.NaN] })]) {
      const { root, found } = await widget(states);
      expect(root.querySelectorAll("li.alarm")).toHaveLength(1);
      expect(found()).toEqual([]);
      expect(fold(root.textContent)).not.toMatch(NEVER);
    }
    expect((await widget(statesOf(CUT, "on", outside), "en", "alarm_pressure_low")).found()).toEqual([]);
  });
});

describe("the Status and alarms tab", () => {
  async function status(states: Record<string, HassEntity>, language: Language = "en"): Promise<string> {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; texts: unknown; updateComplete: Promise<boolean>;
    };
    element.hass = {
      language, locale: { language, time_zone: "server", time_format: "24" }, config: { time_zone: "UTC" },
      user: { is_admin: true }, states,
    } as unknown as HomeAssistant;
    element.installation = INSTALLATION;
    element.texts = TEXTS[language];
    document.body.append(element);
    await element.updateComplete;
    const text = fold((element.shadowRoot as ShadowRoot).textContent);
    element.remove();
    return text;
  }

  it("names the sensor and the rooms in the warning's row, in English and in Polish", async () => {
    const attributes = { level: "warning", ...CUT };
    expect(await status(statesOf(attributes, "on", outside))).toContain(
      "Silent: Terrace · Rooms whose heat VT has cut: Living room, Bedroom",
    );
    expect(await status(statesOf(attributes, "on", outside), "pl")).toContain(
      "Milczy: Terrace · Pokoje ograniczone przez VT: Living room, Bedroom",
    );
  });

  it("names nothing once the warning is off, and shows no junk for wrong attributes", async () => {
    expect(await status(statesOf({ level: null, ...CUT }, "off", outside))).not.toMatch(/Silent:|Rooms whose heat/);
    const wrong = await status(statesOf({ level: "warning", sensors: "x", rooms_held: 7 }));
    expect(wrong).not.toMatch(/Silent:|Rooms whose heat|VT has cut no room/);
    expect(wrong).not.toMatch(NEVER);
  });
});
