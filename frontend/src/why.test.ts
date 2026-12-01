// I16.2: the why of an event on the Journal tab — the evidence worded in Home Assistant's unit and
// the user's language, folded by default and unfolded on a tap or a key, and "Show on the chart"
// leading to the overview's last 24 h at that moment. The tab is built without a browser: Lit's
// server build stands in for the DOM, and what it would draw is read from its templates.
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { JournalAnswer, JournalEntry } from "./journal";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";
import {
  entryKey,
  factLabel,
  factValue,
  formatDuration,
  leftOut,
  onChart,
  splitFacts,
  whyColumns,
  type Why,
  type WhyWords,
} from "./why";
import { localize } from "./localize";

const words = (language: string): WhyWords => ({
  language,
  timeZone: "UTC",
  t: (key, values) => localize(language, key, values),
});

const WHY: Why = {
  facts: [
    ["finding", "water_too_cool", "code"],
    ["run_start", 1_700_000_000, "moment"],
    ["run_length", 3 * 3600 + 15 * 60, "duration"],
    ["outdoor", -3.5, "temperature"],
    ["flow_mean", 45.2, "temperature"],
    ["flow_under_closest", -0.4, "difference"],
    ["modulation_mean", 61.3, "percent"],
    ["paused_by", ["climate.kitchen"], "rows"],
    ["rule_rise", 0.2, "difference"],
    ["rule_reached", 1.0, "difference"],
  ],
  rows: [
    {
      key: "climate.living",
      label: "Living room",
      facts: [
        ["emitter", "radiator", "code"],
        ["deficit", 1.0, "difference"],
        ["demand", 100, "percent"],
        ["rise", 0.1, "difference"],
        ["over", 10800, "duration"],
        ["status", "short_not_warming", "code"],
      ],
    },
    {
      key: "climate.kitchen",
      label: "Kitchen",
      facts: [
        ["emitter", "underfloor", "code"],
        ["deficit", null, "difference"],
        ["status", "window_pausing", "code"],
      ],
    },
  ],
  cut: 2,
};

describe("the evidence in words", () => {
  afterEach(() => followUnit({ config: { unit_system: { temperature: "°C" } } }));

  it("names each fact and gives its value in the user's language", () => {
    const pl = words("pl");
    const value = (i: number) => factValue(WHY.facts[i], pl, WHY.rows);
    expect(value(0)).toBe("Za chłodna woda dla pokoi");
    expect(value(2)).toBe("3 h 15 min");
    expect(value(3)).toBe("-3,5 °C");
    expect(value(6)).toBe("61 %");
    expect(value(7)).toBe("Kitchen"); // the rooms a fact names, by their names
    expect(factLabel(WHY.facts[4], pl)).toBe("Zasilanie, średnio z 30 min");
    expect(factValue(["outdoor", null, "temperature"], pl)).toBe("—");
    expect(factValue(["status", "no_such_code", "code"], pl)).toBe("no_such_code");
  });

  it("reads a difference under zero by its other wording", () => {
    const en = words("en");
    expect(factLabel(WHY.facts[5], en)).toBe("Flow over its setpoint, at its highest");
    expect(factValue(WHY.facts[5], en)).toBe("0.4 °C");
    expect(factLabel(["flow_under_closest", 0.3, "difference"], en)).toBe("Flow under its setpoint, at its closest");
    expect(factValue(["deficit", -0.5, "difference"], en)).toBe("-0.5 °C"); // no other wording
  });

  it("shows temperatures and differences in Home Assistant's unit", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const en = words("en");
    expect(factValue(["flow_mean", 45, "temperature"], en)).toBe("113.0 °F");
    expect(factValue(["deficit", 1, "difference"], en)).toBe("1.8 °F");
  });

  it("tells durations in minutes, hours, and days past two", () => {
    const en = words("en");
    expect(formatDuration(25 * 60, en)).toBe("25 min");
    expect(formatDuration(6 * 3600, en)).toBe("6 h");
    expect(formatDuration(50 * 3600, en)).toBe("2 d 2 h");
  });

  it("keeps the rule's numbers apart and the rooms' columns in order", () => {
    const { told, rule } = splitFacts(WHY);
    expect(rule.map(([key]) => key)).toEqual(["rule_rise", "rule_reached"]);
    expect(told).toHaveLength(8);
    expect(whyColumns(WHY)).toEqual(["emitter", "deficit", "demand", "rise", "over", "status"]);
    expect(WHY.rows.map(leftOut)).toEqual([false, true]);
  });

  it("offers the chart only for a moment within the last 24 h", () => {
    const now = Date.UTC(2026, 11, 1, 12);
    const at = (hours: number): JournalEntry => ({ at: (now - hours * 3600000) / 1000, kind: "alarm_on" });
    expect(onChart(at(1), now)).toBe(true);
    expect(onChart(at(24), now)).toBe(true);
    expect(onChart(at(25), now)).toBe(false);
    expect(onChart(at(-1), now)).toBe(false);
  });
});

interface Template {
  strings: readonly string[];
  values: readonly unknown[];
}

/** The text and markup a template would draw. */
function drawn(value: unknown): string {
  if (Array.isArray(value)) return value.map(drawn).join("");
  if (typeof value === "string" || typeof value === "number") return String(value);
  const template = value as Template | null;
  if (template && Array.isArray(template.strings) && Array.isArray(template.values)) {
    return template.strings.map((part, i) => part + (i < template.values.length ? drawn(template.values[i]) : "")).join("");
  }
  return "";
}

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  answer: JournalAnswer | null;
  days: number;
  render(): unknown;
  toggleWhy(entry: JournalEntry): void;
  showOnChart(entry: JournalEntry): void;
  addEventListener(type: string, listener: (event: Event) => void): void;
};

type OverviewUnderTest = { at: number | null; showMoment(at: number): boolean };

type PanelUnderTest = {
  tab: string;
  showMoment(at: number): Promise<void>;
};

let Journal: new () => JournalUnderTest;
let Overview: new () => OverviewUnderTest;
let Panel: new () => PanelUnderTest;

beforeAll(async () => {
  vi.stubGlobal("location", { hash: "#journal", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  vi.stubGlobal("history", { state: null, replaceState: () => undefined });
  Journal = (await import("./journal-view")).SmartBoilerJournal as unknown as new () => JournalUnderTest;
  Overview = (await import("./overview")).SmartBoilerOverview as unknown as new () => OverviewUnderTest;
  Panel = (await import("./panel")).SmartBoilerPanel as unknown as new () => PanelUnderTest;
});

afterAll(() => void vi.unstubAllGlobals());

describe("the Journal tab", () => {
  const now = Date.now() / 1000;
  const raised: JournalEntry = {
    at: now - 3600,
    kind: "alarm_on",
    subject: "long_burn",
    level: "warning",
    reasons: ["water_too_cool"],
    why: WHY,
  };
  const old: JournalEntry = { ...raised, at: now - 3 * 86400 };
  const call: JournalEntry = { at: now - 1800, kind: "call_on", reasons: ["demand"] };

  function tab(): JournalUnderTest {
    const journal = new Journal();
    journal.hass = { language: "en", states: {} } as unknown as HomeAssistant;
    journal.installation = { entities: {} } as unknown as Installation;
    journal.answer = { entries: [old, raised, call], days: 14, max: 2000 };
    journal.days = 7;
    return journal;
  }

  it("folds the why by default, behind a button that says so", () => {
    const shown = drawn(tab().render());
    expect(shown).toContain("Warning raised · Water too cool for the rooms");
    expect(shown.match(/class="unfold"/g)).toHaveLength(2); // the two entries with a why
    expect(shown).toContain("aria-expanded=false");
    expect(shown).not.toContain("Short by");
  });

  it("unfolds an entry into its table on a tap or a key, and folds it again", () => {
    const journal = tab();
    journal.toggleWhy(raised);
    const shown = drawn(journal.render());
    expect(shown).toContain("aria-expanded=true");
    for (const text of ["Burning for", "3 h 15 min", "Short by", "Living room", "short, not warming"]) {
      expect(shown).toContain(text);
    }
    expect(shown).toContain("left out: window open long, pauses “water too cool”");
    expect(shown).toContain("2 more rooms not shown");
    expect(shown).toContain("The rule");
    expect(shown).toContain("Show on the chart"); // within the last 24 h
    expect(shown).toContain('class="scroll"'); // the rooms' table scrolls inside the card
    journal.toggleWhy(raised);
    expect(drawn(journal.render())).not.toContain("Short by");
  });

  it("offers no chart for an entry older than the last 24 h", () => {
    const journal = tab();
    journal.toggleWhy(old);
    expect(entryKey(old)).not.toBe(entryKey(raised));
    const shown = drawn(journal.render());
    expect(shown).toContain("Short by");
    expect(shown).not.toContain("Show on the chart");
  });

  it("tells the page which moment to show on the chart", () => {
    const journal = tab();
    const moments: number[] = [];
    journal.addEventListener("show-moment", (event) => moments.push((event as CustomEvent<number>).detail));
    journal.showOnChart(raised);
    expect(moments).toEqual([raised.at * 1000]);
  });

  it("moves the overview to that moment where it lies within its last 24 h", () => {
    const overview = new Overview();
    expect(overview.showMoment(Date.now() - 2 * 86400000)).toBe(false);
    expect(overview.at).toBeNull();
    const at = Date.now() - 3600000;
    expect(overview.showMoment(at)).toBe(true);
    expect(overview.at).toBe(at);
  });

  it("switches to the overview and hands it the moment", async () => {
    const panel = new Panel();
    const asked: number[] = [];
    const overview = { showMoment: (at: number) => asked.push(at) };
    Object.defineProperty(panel, "updateComplete", { value: Promise.resolve(true) });
    Object.defineProperty(panel, "renderRoot", { value: { querySelector: () => overview } });
    await panel.showMoment(1234);
    expect(panel.tab).toBe("overview");
    expect(asked).toEqual([1234]);
  });
});
