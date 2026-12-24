// @vitest-environment happy-dom
// W32, step 1b (docs/en/development/plans/plan-w32-water-by-callers.md, R8 points 3 and 4): the
// Status tab says which circuits are too hot, whose water a long burn was of, and whose water the
// lowest water temperature's suggestion speaks of — each only where the plugin gives it (a house
// with more than one water), in the plugin's words, in English and Polish. A value of the wrong
// type or one that is missing says nothing, and never shows as "undefined" or as a raw key.
import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => followUnit());

function textsOf(tree: unknown): (key: string) => string {
  return (key) => {
    let node: unknown = tree;
    for (const part of key.split(".").slice(2)) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
}
const TEXTS = { en: textsOf(en), pl: textsOf(pl) };

const HOT = "binary_sensor.circuit_too_hot";
const BURN = "binary_sensor.long_burn";
const LOWEST = "sensor.lowest_water";

const state = (id: string, value: string, attributes: Record<string, unknown> = {}) => ({
  entity_id: id,
  state: value,
  attributes,
  last_changed: "",
  last_updated: "",
});

/** The Status tab with these entities; the page's text, whitespace made single. */
async function page(
  entities: Array<ReturnType<typeof state>>,
  language: "en" | "pl" = "en",
): Promise<string> {
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  element.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    user: { is_admin: true },
    states: Object.fromEntries(entities.map((entity) => [entity.entity_id, entity])),
  } as unknown as HomeAssistant;
  element.installation = {
    entry_id: "e",
    title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [],
    signals: {},
    weather: null,
    curve: null,
    short_burn_min: 10,
    entities: {
      alarm_circuit_too_hot: HOT,
      long_burn: BURN,
      lowest_water_suggestion: LOWEST,
    },
  } as unknown as Installation;
  element.texts = TEXTS[language];
  document.body.append(element);
  await element.updateComplete;
  const text = ((element.shadowRoot as ShadowRoot).textContent ?? "").replace(/\s+/g, " ").trim();
  element.remove();
  return text;
}

const NEVER = /undefined|NaN|\[object|null\b|state_attributes|binary_sensor\.|water_of\b/;

describe("the alarm 'circuit's water too hot' names its circuits", () => {
  const on = (attributes: Record<string, unknown>, value = "on") => state(HOT, value, { level: "warning", ...attributes });

  it("lists every circuit too hot, in English and Polish", async () => {
    const found = await page([on({ circuits: ["Floor", "Bath"] })]);
    expect(found).toContain("Circuits too hot: Floor, Bath");
    expect(found).not.toMatch(NEVER);
    const polish = await page([on({ circuits: ["Podłoga", "Łazienka"] })], "pl");
    expect(polish).toContain("Za gorące obiegi: Podłoga, Łazienka");
  });

  it("names one circuit where one is too hot", async () => {
    expect(await page([on({ circuits: ["Floor"] })])).toContain("Circuits too hot: Floor");
  });

  it("names nothing in a house with one circuit (the plugin sends no list)", async () => {
    const found = await page([on({})]);
    expect(found).not.toContain("Circuits too hot");
    expect(found).not.toMatch(NEVER);
    expect(await page([on({ circuits: [] })])).not.toContain("Circuits too hot");
  });

  it("names nothing where the list is of the wrong type, and shows no junk", async () => {
    for (const wrong of ["Floor", 7, null, { Floor: true }, true, [1, 2], [null], [["Floor"]]]) {
      const found = await page([on({ circuits: wrong })]);
      expect(found, JSON.stringify(wrong)).not.toContain("Circuits too hot");
      expect(found, JSON.stringify(wrong)).not.toMatch(NEVER);
    }
  });

  it("shows the names that are text where the list is mixed", async () => {
    const found = await page([on({ circuits: ["Floor", 7, null, "Bath"] })]);
    expect(found).toContain("Circuits too hot: Floor, Bath");
  });

  it("names no circuit once the alarm is clear", async () => {
    // The plugin sends an empty list then; a list left from before must not show in the clear rows.
    expect(await page([on({ circuits: ["Floor"] }, "off")])).not.toContain("Circuits too hot");
    expect(await page([on({ circuits: [] }, "off")])).not.toContain("Circuits too hot");
  });
});

describe("a long burn says whose water it was of", () => {
  const burn = (attributes: Record<string, unknown>) => state(BURN, "on", { reason: "water_too_cool", ...attributes });

  it("says the main curve's, by the plugin's words in each language", async () => {
    expect(await page([burn({ water_of: "main_curve" })])).toContain("Water of: The main curve");
    expect(await page([burn({ water_of: "main_curve" })], "pl")).toContain("Czyja woda: Krzywa główna");
  });

  it("says a circuit by its own name, never translated", async () => {
    expect(await page([burn({ water_of: "Floor" })])).toContain("Water of: Floor");
    expect(await page([burn({ water_of: "Podłoga" })], "pl")).toContain("Czyja woda: Podłoga");
  });

  it("says nothing in a house with one water", async () => {
    const found = await page([burn({})]);
    expect(found).not.toContain("Water of");
    expect(found).not.toMatch(NEVER);
  });

  it("says nothing of a value of the wrong type, and nothing when it is empty", async () => {
    for (const wrong of [7, null, ["Floor"], { name: "Floor" }, true, ""]) {
      const found = await page([burn({ water_of: wrong })]);
      expect(found, JSON.stringify(wrong)).not.toContain("Water of");
      expect(found, JSON.stringify(wrong)).not.toMatch(NEVER);
    }
  });
});

describe("the lowest water temperature's suggestion says whose water it speaks of", () => {
  const sensor = (attributes: Record<string, unknown>) =>
    state(LOWEST, "22", { state: "suggestion", counted_burns: 30, short_share: 70, ...attributes });

  it("names the main curve's hours in each language", async () => {
    expect(await page([sensor({ water_of: "main_curve" })])).toContain("Judged by the water of: The main curve");
    expect(await page([sensor({ water_of: "main_curve" })], "pl")).toContain("Oceniane po wodzie: Krzywa główna");
  });

  it("names nothing in a house with one water, and its other facts stay as they were", async () => {
    const found = await page([sensor({})]);
    expect(found).not.toContain("Judged by the water of");
    expect(found).toContain("30");
    expect(found).not.toMatch(NEVER);
  });

  it("names nothing for a value of the wrong type", async () => {
    for (const wrong of [7, null, ["main_curve"], { main_curve: true }, false]) {
      const found = await page([sensor({ water_of: wrong })]);
      expect(found, JSON.stringify(wrong)).not.toContain("Judged by the water of");
      expect(found, JSON.stringify(wrong)).not.toMatch(NEVER);
    }
  });

  it("gives an unknown name as it is, never as a raw key", async () => {
    const found = await page([sensor({ water_of: "Some circuit" })]);
    expect(found).toContain("Judged by the water of: Some circuit");
  });
});
