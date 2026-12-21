// The Analyses and Use tabs with nothing to show yet (docs/en/development/plans/
// plan-u-dashboard-ui.md, U2): each part says so in a short line under its title — not a card the
// whole width holding one line —, and the burner starts by hour say why in their own words: the
// starts need no gas. Without a browser: Lit's server build stands in for the DOM; what a view
// would draw is read from its templates.
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { HomeAssistant, Installation } from "./types";

const NOW = Date.UTC(2026, 11, 5, 10);
const DAY_S = 86400;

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

const INSTALLATION = { entry_id: "abc", entities: {}, signals: {}, circuits: [] } as unknown as Installation;

function hassWith(answer: unknown, language = "en", states: Record<string, unknown> = {}) {
  return {
    language,
    locale: { language },
    config: { time_zone: "UTC" },
    states,
    callWS: async () => answer,
  } as unknown as HomeAssistant;
}

type View = Record<string, unknown> & { render(): unknown };

async function shown(path: string, name: string, fetch: string, answer: unknown, language = "en", states = {}) {
  const module = (await import(path)) as Record<string, new () => View>;
  const made = new module[name]();
  made.hass = hassWith(answer, language, states);
  made.installation = INSTALLATION;
  await (made[fetch] as () => Promise<void>).call(made);
  return drawn(made.render());
}

/** The short lines of the parts with nothing to show, each its title then its text. */
function emptyLines(out: string): string[] {
  return [...out.matchAll(/<p class="empty"[^>]*>([\s\S]*?)<\/p>/g)].map((match) =>
    match[1].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim(),
  );
}

beforeAll(() => {
  vi.stubGlobal("window", globalThis);
});

afterAll(() => void vi.unstubAllGlobals());

beforeEach(() => void vi.spyOn(Date, "now").mockReturnValue(NOW));
afterEach(() => void vi.restoreAllMocks());

describe("the Analyses tab with nothing to show yet", () => {
  const analyses = (answer: unknown, language = "en") =>
    shown("./analyses-view", "SmartBoilerAnalyses", "fetchDays", answer, language);

  it("says so in a short line for each part, the starts in their own words", async () => {
    const out = await analyses({ days: [] });
    expect(emptyLines(out)).toEqual([
      "Energy signature No day yet: a day shows once its gas and outdoor temperature are known.",
      "Burner starts by hour No day yet: a day shows once it is over and the plugin has kept its summary.",
    ]);
    expect(out).not.toContain('class="card"');
    expect(out).not.toContain("Heating starts in each hour"); // the hint of a part that shows something
  });

  it("speaks Home Assistant's language", async () => {
    expect(emptyLines(await analyses({ days: [] }, "pl"))).toEqual([
      "Sygnatura energetyczna Jeszcze żadnego dnia: dzień pojawia się, gdy znany jest jego gaz i temperatura zewnętrzna.",
      "Starty palnika według godzin Jeszcze żadnego dnia: dzień pojawia się, gdy się skończy i wtyczka zapisze jego podsumowanie.",
    ]);
  });

  it("draws the starts of a day without gas, the signature still a short line", async () => {
    const start = NOW / 1000 - 2 * DAY_S;
    const out = await analyses({ days: [{ start, starts: 3, hourly_starts: Array(24).fill(0).fill(1, 5, 8) }] });
    expect(emptyLines(out)).toEqual([
      "Energy signature No day yet: a day shows once its gas and outdoor temperature are known.",
    ]);
    expect(out).toContain('class="card"');
    expect(out).toContain("Heating starts in each hour");
  });
});

describe("the Use tab with nothing to show yet", () => {
  const use = (answer: unknown, states = {}) => shown("./use-view", "SmartBoilerUse", "fetchWeeks", answer, "en", states);

  it("says so in a short line for each part", async () => {
    const out = await use({ weeks: [] });
    expect(emptyLines(out)).toEqual([
      "Gas per degree-day — 12 weeks No week yet: the daily summaries are filled day by day.",
      "Use against yesterday No report yet: it needs two days of data.",
    ]);
    expect(out).not.toContain('class="card wide"');
    expect(out).not.toContain('class="card side"');
  });

  it("keeps a part's card once it shows something", async () => {
    const week = { start: NOW / 1000 - 7 * DAY_S, end: NOW / 1000, days: 7, gas: 10, degree_days: 25, per_degree_day: 0.4 };
    const out = await use({ weeks: [week] });
    expect(out).toContain('class="card wide"');
    expect(emptyLines(out)).toEqual(["Use against yesterday No report yet: it needs two days of data."]);
  });
});
