// The overview's order, without a browser: Lit's server build stands in for the DOM, and what it
// would draw is read from its template.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { LANGUAGES, keysOf, localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";

const INSTALLATION: Installation = {
  entry_id: "e1",
  title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true, dhw_priority: true },
  circuits: [],
  signals: { flame: "binary_sensor.flame", dhw_active: "binary_sensor.dhw" },
  hot_water_controls: {},
  weather: null,
  entities: {},
  curve: null,
  short_burn_min: 10,
};

/** The flame known: its tile shows. */
const STATES = {
  "binary_sensor.flame": {
    entity_id: "binary_sensor.flame",
    state: "off",
    attributes: {},
    last_changed: "2026-12-06T10:00:00Z",
    last_updated: "2026-12-06T10:00:00Z",
  },
};

/** Where each block opens, in the order the overview draws them. */
const BLOCKS = {
  status: '<section class="card hero"',
  tiles: '<section class="tiles"',
  installation: "<vtherm-smart-boiler-schematic",
  hot_water: "<vtherm-smart-boiler-hot-water",
  curve: "<vtherm-smart-boiler-curve",
  range: "<vtherm-smart-boiler-range",
  modulation: "<vtherm-smart-boiler-modulation",
  timeline: "<vtherm-smart-boiler-timeline",
} as const;

interface Template {
  strings: readonly string[];
  values: readonly unknown[];
}

/** The markup a template would draw: its parts and the texts and templates in it. */
function drawn(value: unknown): string {
  if (Array.isArray(value)) return value.map(drawn).join("");
  if (typeof value === "string" || typeof value === "number") return String(value);
  const template = value as Template | null;
  if (template && Array.isArray(template.strings) && Array.isArray(template.values)) {
    return template.strings.map((part, i) => part + (i < template.values.length ? drawn(template.values[i]) : "")).join("");
  }
  return "";
}

type OverviewUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  parts: readonly string[];
  picker: boolean;
  render(): unknown;
};

let Overview: new () => OverviewUnderTest;
let PARTS: readonly string[];

beforeAll(async () => {
  vi.stubGlobal("window", globalThis);
  const module = await import("./overview");
  Overview = module.SmartBoilerOverview as unknown as new () => OverviewUnderTest;
  PARTS = module.PARTS;
});

afterAll(() => void vi.unstubAllGlobals());

/** The blocks the overview draws, in their order. */
function order(parts: readonly string[], installation = INSTALLATION, picker = true): string[] {
  const overview = new Overview();
  overview.hass = { language: "en", states: STATES } as unknown as HomeAssistant;
  overview.installation = installation;
  overview.parts = parts;
  overview.picker = picker;
  const markup = drawn(overview.render());
  return Object.entries(BLOCKS)
    .map(([name, opening]) => [name, markup.indexOf(opening)] as const)
    .filter(([, at]) => at >= 0)
    .sort((a, b) => a[1] - b[1])
    .map(([name]) => name);
}

describe("the overview's order", () => {
  it("puts the installation right under the tiles, then hot water and the curve (the owner, 2026-12-06)", () => {
    expect(order(PARTS)).toEqual([
      "status",
      "tiles",
      "installation",
      "hot_water",
      "curve",
      "range",
      "modulation",
      "timeline",
    ]);
  });

  it("draws no hot water where the boiler heats none", () => {
    const none = { ...INSTALLATION, boiler: { ...INSTALLATION.boiler, dhw: "none" } };
    expect(order(PARTS, none)).toEqual(["status", "tiles", "installation", "curve", "range", "modulation", "timeline"]);
  });

  it("keeps each card's own part: the status card still shows the banner, the tiles and hot water", () => {
    expect(order(["status"])).toEqual(["status", "tiles", "hot_water"]);
    expect(order(["schematic"])).toEqual(["installation"]);
    expect(order(["curve"])).toEqual(["curve"]);
    expect(order(["modulation"], INSTALLATION, false)).toEqual(["modulation"]);
    expect(order(["timeline"], INSTALLATION, false)).toEqual(["timeline"]);
  });
});

// Item 3 of 0.2.5 (the owner, 2026-12-15): the word "experimental" goes. The control row says
// "Control" alone — no muted span after it — and its On/Off pill and hint are as before.
const CONTROL = "binary_sensor.boiler_control";

/** The overview's control row as it is drawn: the markup from its opening to the end of the
 * pill, for a control entity in the given state (or none in the installation). */
function controlRow(language: string, controlState: string | null, admin = true): string {
  const states: Record<string, unknown> = { ...STATES };
  if (controlState !== null) {
    states[CONTROL] = {
      entity_id: CONTROL,
      state: controlState,
      attributes: { friendly_name: "Boiler Control" },
      last_changed: "2026-12-06T10:00:00Z",
      last_updated: "2026-12-06T10:00:00Z",
    };
  }
  const overview = new Overview();
  overview.hass = { language, states, user: { is_admin: admin } } as unknown as HomeAssistant;
  overview.installation = { ...INSTALLATION, entities: controlState === null ? {} : { control: CONTROL } };
  overview.parts = ["status"];
  overview.picker = true;
  const markup = drawn(overview.render());
  const start = markup.indexOf('<div class="control">');
  if (start < 0) return "";
  return markup.slice(start, markup.indexOf("</span>", markup.indexOf('class="pill', start)) + "</span>".length);
}

/** The words of the row's label, the markup out. */
function labelText(row: string): string {
  const label = row.slice(row.indexOf('<div class="label">'), row.indexOf('<div class="muted small">'));
  return label
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

describe("the overview's control row says Control alone (0.2.5)", () => {
  it("reads Control in English, with no muted span and no (experimental)", () => {
    const row = controlRow("en", "off");
    expect(row).not.toBe("");
    expect(labelText(row)).toBe("Control");
    expect(row).not.toMatch(/experimental/i);
    expect(row).not.toContain("<span class=\"muted\"");
  });

  it("reads Sterowanie in Polish, with no muted span and no (eksperymentalne)", () => {
    const row = controlRow("pl", "off");
    expect(labelText(row)).toBe("Sterowanie");
    expect(row).not.toMatch(/eksperyment/i);
    expect(row).not.toContain("<span class=\"muted\"");
  });

  it("keeps the On/Off pill as it was", () => {
    expect(controlRow("en", "on")).toContain('<span class="pill on" role="status">');
    expect(controlRow("en", "on")).toMatch(/pill on[^>]*>\s*On\s*<\/span>/);
    expect(controlRow("en", "off")).toMatch(/class="pill "[^>]*>\s*Off\s*<\/span>/);
    expect(controlRow("pl", "on")).toMatch(/pill on[^>]*>\s*Wł[^<]*<\/span>/);
  });

  it("keeps the hint under the label: the settings for an administrator, the other text for others", () => {
    expect(controlRow("en", "off", true)).toContain("Switched in the plugin's settings");
    expect(controlRow("en", "off", false)).toContain("Only an administrator changes this");
  });

  it("draws no row where the installation has no control entity, and none where it is unknown", () => {
    expect(controlRow("en", null)).toBe("");
    // The control entity listed but without a state (not yet known to the page): no row, no crash.
    const overview = new Overview();
    overview.hass = { language: "en", states: STATES } as unknown as HomeAssistant;
    overview.installation = { ...INSTALLATION, entities: { control: "binary_sensor.missing" } };
    overview.parts = ["status"];
    const markup = drawn(overview.render());
    expect(markup).not.toContain('<div class="control">');
    expect(markup).not.toMatch(/experimental|eksperyment/i);
  });

  it("an unavailable control entity still reads Control alone, and says it is not available", () => {
    const row = controlRow("en", "unavailable");
    expect(labelText(row)).toBe("Control");
    expect(row).toContain("Not available now.");
  });

  it("has no text key control.experimental in either language", () => {
    for (const [code, texts] of Object.entries(LANGUAGES)) {
      const keys = keysOf(texts);
      expect(keys, code).not.toContain("control.experimental");
      expect(keys.filter((key) => key.startsWith("control.")), code).toContain("control.label");
      expect(localize(code, "control.experimental"), code).toBe("control.experimental"); // the key itself: no text
    }
  });

  it("has no text in either language that says experimental or eksperymentalne", () => {
    for (const [code, texts] of Object.entries(LANGUAGES)) {
      const found = keysOf(texts).filter((key) => /experimental|eksperyment/i.test(localize(code, key)));
      expect(found, code).toEqual([]);
    }
  });
});
