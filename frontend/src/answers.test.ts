// I19.10, the testing session's list §3, item 12: the page given an answer of the plugin's that
// lacks a part it reads — a page and a plugin of different versions, an answer cut short — shows
// an error in its own words, never a tab that cannot be drawn. Without a browser: Lit's server
// build stands in for the DOM; what a view would draw is read from its templates.
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { HomeAssistant, Installation } from "./types";

const NOW = Date.UTC(2026, 11, 5, 10);
const INCOMPLETE = "the answer is incomplete: the page and the plugin may be of different versions; reload the page";
const INCOMPLETE_PL = "odpowiedź jest niepełna: strona i wtyczka mogą być z różnych wersji; odśwież stronę";

interface Template {
  strings: readonly string[];
  values: readonly unknown[];
}

/** The text and markup a template would draw: its parts and the texts and templates in it. */
function drawn(value: unknown): string {
  if (Array.isArray(value)) return value.map(drawn).join("");
  if (typeof value === "string" || typeof value === "number") return String(value);
  const template = value as Template | null;
  if (template && Array.isArray(template.strings) && Array.isArray(template.values)) {
    return template.strings.map((part, i) => part + (i < template.values.length ? drawn(template.values[i]) : "")).join("");
  }
  return "";
}

const INSTALLATION = {
  entry_id: "abc",
  title: "Boiler",
  page_version: null,
  boiler: { type: "flow_setpoint", dhw: "storage", condensing: true },
  circuits: [],
  signals: {},
  hot_water_controls: {},
  weather: null,
  heat_demand: null,
  entities: {},
  curve: null,
  short_burn_min: 10,
  room_names: {},
  vt_thresholds: null,
  zones_call: null,
} as unknown as Installation;

/** Home Assistant in `language`, its zone UTC; every command answered with `answer`. */
function hassWith(answer: unknown, language = "en") {
  return {
    language,
    locale: { language },
    config: { time_zone: "UTC" },
    states: {},
    user: { is_admin: true },
    callWS: async () => answer,
    callService: async () => undefined,
  } as unknown as HomeAssistant;
}

type View = Record<string, unknown> & { render(): unknown };

async function view(path: string, name: string, answer: unknown, language = "en"): Promise<View> {
  const module = (await import(path)) as Record<string, new () => View>;
  const made = new module[name]();
  made.hass = hassWith(answer, language);
  made.installation = INSTALLATION;
  return made;
}

/** Each fetch run in turn, then what the view draws — which must not fail. */
async function shown(made: View, ...fetches: string[]): Promise<string> {
  for (const fetch of fetches) await (made[fetch] as () => Promise<void>).call(made);
  return drawn(made.render());
}

// Answers without the part each read needs: nothing at all, an empty mapping, the part of
// another type.
const MISSING: [string, unknown][] = [
  ["nothing", null],
  ["an empty answer", {}],
];

beforeAll(() => {
  vi.stubGlobal("location", { hash: "", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  vi.stubGlobal("history", { state: null, replaceState: () => undefined });
});

afterAll(() => void vi.unstubAllGlobals());

beforeEach(() => void vi.spyOn(Date, "now").mockReturnValue(NOW));
afterEach(() => void vi.restoreAllMocks());

describe("a tab given an answer without the part it reads", () => {
  const TABS: [string, string, string, string, string][] = [
    // tab, module, element, fetch, the error's sentence
    ["the Burner tab", "./burner-view", "SmartBoilerBurner", "fetchBurns", "The burns could not be read"],
    ["the Use tab", "./use-view", "SmartBoilerUse", "fetchWeeks", "The use could not be read"],
    ["the Analyses tab", "./analyses-view", "SmartBoilerAnalyses", "fetchDays", "The analyses could not be read"],
    ["the Journal tab", "./journal-view", "SmartBoilerJournal", "fetchJournal", "The journal could not be read"],
  ];
  const PARTS: Record<string, string> = {
    fetchBurns: "burns",
    fetchWeeks: "weeks",
    fetchDays: "days",
    fetchJournal: "entries",
  };

  for (const [tab, path, name, fetch, sentence] of TABS) {
    for (const [what, answer] of [...MISSING, ["its part of another type", { [PARTS[fetch]]: "garbage" }]] as [string, unknown][]) {
      it(`${tab}, given ${what}, tells it in its own words`, async () => {
        const made = await view(path, name, answer);
        const out = await shown(made, fetch);
        expect(made.error).toBe(`${sentence}: ${INCOMPLETE}`);
        expect(out).toContain('role="alert"');
        expect(out).toContain(INCOMPLETE);
      });
    }
  }

  it("the Burner tab over several days, given days without their list, tells it", async () => {
    const made = await view("./burner-view", "SmartBoilerBurner", {});
    made.range = { kind: "preset", preset: "days_7" };
    const out = await shown(made, "fetchBurns");
    expect(made.error).toBe(`The burns could not be read: ${INCOMPLETE}`);
    expect(out).toContain('role="alert"');
  });

  it("speaks Home Assistant's language", async () => {
    const made = await view("./use-view", "SmartBoilerUse", {}, "pl");
    await shown(made, "fetchWeeks");
    expect(made.error).toContain(INCOMPLETE_PL);
  });
});

describe("the page and its cards given an installation without its parts", () => {
  const INCOMPLETE_INSTALLATIONS: [string, unknown][] = [
    ...MISSING,
    ["no entities", { ...INSTALLATION, entities: undefined }],
    ["no boiler", { ...INSTALLATION, boiler: null }],
    ["circuits of another type", { ...INSTALLATION, circuits: "garbage" }],
  ];

  for (const [path, name, where] of [
    ["./panel", "SmartBoilerPanel", "the page"],
    ["./cards", "SmartBoilerCard", "a card"],
  ]) {
    for (const [what, answer] of INCOMPLETE_INSTALLATIONS) {
      it(`${where}, given ${what}, shows its error and draws no tab`, async () => {
        const made = await view(path, name, answer);
        const out = await shown(made, "fetchInstallation");
        expect(made.load).toEqual({ kind: "error", message: INCOMPLETE });
        expect(out).toContain(INCOMPLETE);
        expect(out).not.toContain("vtherm-smart-boiler-overview");
      });
    }
  }

  it("a whole installation is shown as before", async () => {
    const made = await view("./panel", "SmartBoilerPanel", INSTALLATION);
    await shown(made, "fetchInstallation");
    expect(made.load).toEqual({ kind: "ready", installation: INSTALLATION });
  });
});

describe("the cards that read an answer of their own are drawn whatever it lacks", () => {
  for (const [what, answer] of MISSING) {
    it(`the curve, given ${what}, says it could not be read`, async () => {
      const made = await view("./curve-card", "SmartBoilerCurve", answer);
      await shown(made, "askSaved", "askDraft");
      expect(String(made.error)).toMatch(/^The curve could not be read: /);
    });

    it(`hot water, given ${what}, is drawn`, async () => {
      const made = await view("./hot-water-card", "SmartBoilerHotWater", answer);
      await shown(made, "askCharges", "askHeatNow", "startHeatNow");
    });
  }
});
