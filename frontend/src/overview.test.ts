// The overview's order, without a browser: Lit's server build stands in for the DOM, and what it
// would draw is read from its template.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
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

// W46 (docs/en/development/plans/plan-w46-vt-off-hold-reason.md): while VT's "off" is held, the status
// line's detail tells Control state's reason `vt_off_held` in the plugin's own words, in the user's
// language — where it told `demand`'s, "VT's central boiler asks for heat", while VT did not.
describe("the overview's status tells the hold of VT's off (W46)", () => {
  const TEXTS: Record<string, unknown> = { en: en as unknown, pl: pl as unknown };
  /** Home Assistant's `loadBackendTranslation` answer: the plugin's texts by their full key. */
  const pluginTexts = (language: string) => (key: string): string => {
    let node: unknown = TEXTS[language];
    for (const part of key.replace(/^component\.vtherm_smart_boiler\./, "").split(".")) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
  const reason = (language: string, code: string) =>
    pluginTexts(language)(`component.vtherm_smart_boiler.entity.sensor.control_state.state_attributes.reasons.state.${code}`);

  const at = "2026-12-06T10:00:00Z";
  const state = (entity_id: string, value: string, attributes: Record<string, unknown> = {}) => ({
    entity_id,
    state: value,
    attributes,
    last_changed: at,
    last_updated: at,
  });

  /** The Overview's status as drawn: the markup, and every call the page made to Home Assistant. */
  function status(language: string, reasons: unknown, count = "0") {
    const calls: string[] = [];
    const states = {
      ...STATES,
      "binary_sensor.flame": state("binary_sensor.flame", "on"),
      "binary_sensor.dhw": state("binary_sensor.dhw", "off"),
      "sensor.control_state": state("sensor.control_state", "heating", reasons === undefined ? {} : { reasons }),
      "binary_sensor.called": state("binary_sensor.called", "on", { call_reason: "demand" }),
      "sensor.calling": state("sensor.calling", count, { calling_zones: [], calling_circuits: [] }),
      "switch.control": state("switch.control", "on"),
    };
    const overview = new Overview() as OverviewUnderTest & { texts: unknown };
    overview.hass = {
      language,
      states,
      user: { is_admin: true },
      callService: async (...args: unknown[]) => void calls.push(`service ${String(args[0])}.${String(args[1])}`),
      callWS: async (message: { type: string }) => void calls.push(`ws ${message.type}`),
    } as unknown as HomeAssistant;
    overview.texts = pluginTexts(language);
    overview.installation = {
      ...INSTALLATION,
      entities: {
        control: "switch.control",
        control_state: "sensor.control_state",
        boiler_called: "binary_sensor.called",
        demand_count: "sensor.calling",
      },
    };
    overview.parts = ["status"];
    overview.picker = true;
    return { markup: drawn(overview.render()), calls };
  }

  it.each(["en", "pl"])("shows the plugin's text of vt_off_held, and not demand's (%s)", (language) => {
    const { markup, calls } = status(language, ["outdoor_sensor", "vt_off_held"]);
    const held = reason(language, "vt_off_held");
    expect(held, language).toBeTruthy();
    expect(markup).toContain(`<p>${reason(language, "outdoor_sensor")}, ${held}</p>`);
    expect(markup).not.toContain(reason(language, "demand"));
    expect(markup).not.toContain("vt_off_held"); // never the raw code
    expect(calls).toEqual([]); // drawing the hold asks nothing of Home Assistant
  });

  it("shows demand's text where VT calls, and not the hold's", () => {
    const { markup } = status("en", ["outdoor_sensor", "demand"], "2");
    expect(markup).toContain(reason("en", "demand"));
    expect(markup).not.toContain(reason("en", "vt_off_held"));
  });

  it("shows no raw code, no undefined and no number where the reasons are wrong or missing", () => {
    for (const reasons of [undefined, null, 3, "vt_off_held", { vt_off_held: true }, [], [null, 1, {}]]) {
      const { markup, calls } = status("en", reasons);
      expect(markup, String(reasons)).not.toMatch(/vt_off_held|undefined|NaN|\[object/);
      expect(calls).toEqual([]);
    }
  });

  it("does not show the hold's text before the plugin's texts are loaded", () => {
    const overview = new Overview() as OverviewUnderTest & { texts: unknown };
    overview.hass = {
      language: "en",
      states: {
        ...STATES,
        "sensor.control_state": state("sensor.control_state", "heating", { reasons: ["vt_off_held"] }),
      },
    } as unknown as HomeAssistant;
    overview.texts = null;
    overview.installation = { ...INSTALLATION, entities: { control_state: "sensor.control_state" } };
    overview.parts = ["status"];
    const markup = drawn(overview.render());
    expect(markup).not.toMatch(/vt_off_held/);
  });
});
