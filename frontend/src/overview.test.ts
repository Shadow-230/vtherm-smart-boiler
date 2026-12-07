// The overview's order, without a browser: Lit's server build stands in for the DOM, and what it
// would draw is read from its template.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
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
