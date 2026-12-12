// I18.3–I18.4: the time range on the page, without a browser — the picker, the windows the
// Overview and the Burner tab ask for, the days drawn as bars, and whether a window goes on with
// the clock. Lit's server build stands in for the DOM; what a view would draw is read from its
// templates.
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { BurnsAnswer } from "./burner";
import type { JournalAnswer } from "./journal";
import { JOURNAL_DAYS, JOURNAL_PRESETS, type Range } from "./range";
import type { HomeAssistant, Installation } from "./types";

const NOW = Date.UTC(2026, 11, 5, 10); // Saturday 5 December, 10:00 in Home Assistant's zone (UTC)
const SECONDS = (iso: string) => Date.parse(iso) / 1000;
const LAST_24H: Range = { kind: "preset", preset: "last_24h" };
const TODAY: Range = { kind: "preset", preset: "today" };
const YESTERDAY: Range = { kind: "preset", preset: "yesterday" };
const DAYS_7: Range = { kind: "preset", preset: "days_7" };
const DAYS_14: Range = { kind: "preset", preset: "days_14" };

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

/** What a template binds, by the binding's name (".heading", "aria-pressed"), in order. */
function bindings(value: unknown, name: string): unknown[] {
  if (Array.isArray(value)) return value.flatMap((item) => bindings(item, name));
  const template = value as Template | null;
  if (!template || !Array.isArray(template.strings) || !Array.isArray(template.values)) return [];
  return template.values.flatMap((bound, i) => [
    ...(template.strings[i].trimEnd().endsWith(`${name}=`) ? [bound] : []),
    ...bindings(bound, name),
  ]);
}

async function flush(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** Home Assistant in English, its zone UTC; each command answered by `answer`, every message kept. */
function hassWith(answer: (message: Record<string, unknown>) => unknown, states: Record<string, unknown> = {}) {
  const asked: Record<string, unknown>[] = [];
  const hass = {
    language: "en",
    locale: { language: "en-GB" },
    config: { time_zone: "UTC" },
    states,
    callWS: async (message: Record<string, unknown>) => {
      asked.push(message);
      return answer(message);
    },
  } as unknown as HomeAssistant;
  return { hass, asked };
}

/** Each pick a view tells the panel. */
function picks(element: { addEventListener(type: string, listener: (event: Event) => void): void }): Range[] {
  const out: Range[] = [];
  element.addEventListener("range-changed", (event) => out.push((event as CustomEvent<Range>).detail));
  return out;
}

type PickerUnderTest = {
  hass?: HomeAssistant;
  range: Range;
  presets: readonly string[];
  keep: number;
  open: boolean;
  from: string;
  to: string;
  render(): unknown;
  pick(range: Range): void;
  toggleOwn(): void;
  showOwn(): void;
  addEventListener(type: string, listener: (event: Event) => void): void;
};

type BurnerUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  range: Range;
  answer: BurnsAnswer | null;
  days: unknown[] | null;
  error: string;
  render(): unknown;
  updated(): void;
  fetchBurns(): Promise<void>;
  pickDay(date: string): void;
  addEventListener(type: string, listener: (event: Event) => void): void;
};

type OverviewUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  parts: readonly string[];
  range: Range;
  picker: boolean;
  history: Record<string, { t: number }[]> | null;
  historyStatus: string;
  render(): unknown;
  willUpdate(changed: Map<string, unknown>): void;
  showMoment(at: number): boolean;
};

type PanelUnderTest = { range: Range; showMoment(at: number): Promise<void> };

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  answer: JournalAnswer | null;
  range: Range;
  zoom: [number, number] | null;
  render(): unknown;
  pickRange(range: Range): void;
};

type ModulationUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  history: Record<string, { t: number; state: string; attributes: Record<string, unknown> }[]> | null;
  from: number;
  to: number;
  status: string;
  heading: string;
  live: boolean;
  render(): unknown;
};

let Picker: new () => PickerUnderTest;
let Burner: new () => BurnerUnderTest;
let Overview: new () => OverviewUnderTest;
let Panel: new () => PanelUnderTest;
let Journal: new () => JournalUnderTest;
let Modulation: new () => ModulationUnderTest;
let rangeHeading: typeof import("./range-picker").rangeHeading;
let dateText: typeof import("./range-picker").dateText;

beforeAll(async () => {
  vi.stubGlobal("location", { hash: "", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  vi.stubGlobal("history", { state: null, replaceState: () => undefined });
  const picker = await import("./range-picker");
  Picker = picker.SmartBoilerRange as unknown as new () => PickerUnderTest;
  rangeHeading = picker.rangeHeading;
  dateText = picker.dateText;
  Burner = (await import("./burner-view")).SmartBoilerBurner as unknown as new () => BurnerUnderTest;
  Overview = (await import("./overview")).SmartBoilerOverview as unknown as new () => OverviewUnderTest;
  Panel = (await import("./panel")).SmartBoilerPanel as unknown as new () => PanelUnderTest;
  Journal = (await import("./journal-view")).SmartBoilerJournal as unknown as new () => JournalUnderTest;
  Modulation = (await import("./modulation-card")).SmartBoilerModulation as unknown as new () => ModulationUnderTest;
});

afterAll(() => void vi.unstubAllGlobals());

beforeEach(() => void vi.spyOn(Date, "now").mockReturnValue(NOW));
afterEach(() => void vi.restoreAllMocks());

describe("the range's picker", () => {
  it("offers the four presets and days of one's own, the range shown pressed", () => {
    const picker = new Picker();
    picker.hass = hassWith(() => null).hass;
    picker.range = YESTERDAY;
    const shown = drawn(picker.render());
    for (const text of ["Last 24 h", "Today", "Yesterday", "7 days", "Choose days"]) expect(shown).toContain(text);
    expect(bindings(picker.render(), "aria-pressed")).toEqual(["false", "false", "true", "false", "false"]);
    // Yesterday is over: it does not go on with the clock; the last 24 h do.
    expect(shown).not.toContain("Updates as it goes");
    picker.range = LAST_24H;
    expect(drawn(picker.render())).toContain("Updates as it goes");
  });

  it("tells the panel a preset picked, and nothing for the range already shown", () => {
    const picker = new Picker();
    picker.hass = hassWith(() => null).hass;
    picker.range = YESTERDAY;
    const told = picks(picker);
    picker.pick(TODAY);
    picker.pick(YESTERDAY);
    expect(told).toEqual([TODAY]);
  });

  it("offers only the days the plugin keeps, and shows days picked in either order", () => {
    const picker = new Picker();
    picker.hass = hassWith(() => null).hass;
    const told = picks(picker);
    picker.toggleOwn();
    // Opened on the days the range covers now: the last 24 h reach into yesterday.
    expect([picker.open, picker.from, picker.to]).toEqual([true, "2026-12-04", "2026-12-05"]);
    const shown = drawn(picker.render());
    expect(shown.match(/<option/g)).toHaveLength(16); // from and to: today and the 7 days before
    expect(bindings(picker.render(), "value")).toContain("2026-11-28");
    expect(bindings(picker.render(), "value")).not.toContain("2026-11-27");
    expect(shown).toContain("Day by day, up to 8 days back.");
    picker.from = "2026-12-03";
    picker.to = "2026-12-01";
    picker.showOwn();
    expect(told).toEqual([{ kind: "days", from: "2026-12-01", to: "2026-12-03" }]);
    expect(picker.open).toBe(false);
  });

  it("offers the Journal's 14 days, and its days of one's own two weeks back", () => {
    const picker = new Picker();
    picker.hass = hassWith(() => null).hass;
    picker.presets = JOURNAL_PRESETS;
    picker.keep = JOURNAL_DAYS;
    picker.range = DAYS_14;
    const shown = drawn(picker.render());
    for (const text of ["Last 24 h", "Today", "Yesterday", "7 days", "14 days", "Choose days"]) expect(shown).toContain(text);
    expect(bindings(picker.render(), "aria-pressed")).toEqual(["false", "false", "false", "false", "true", "false"]);
    picker.toggleOwn();
    expect([picker.from, picker.to]).toEqual(["2026-11-22", "2026-12-05"]);
    const days = drawn(picker.render());
    expect(days.match(/<option/g)).toHaveLength(28); // from and to: today and the 13 days before
    expect(days).toContain("Day by day, up to 14 days back.");
    const told = picks(picker);
    picker.from = "2026-11-01"; // kept within the days the journal keeps
    picker.showOwn();
    expect(told).toEqual([{ kind: "days", from: "2026-11-22", to: "2026-12-05" }]);
  });

  it("names the range: a preset, a day, or days from–to", () => {
    const t = (key: string, values?: Record<string, string>) =>
      key === "range.heading.days" ? `${values?.from} – ${values?.to}` : key;
    expect(dateText("2026-12-03", "en-GB")).toBe("Thu 3 Dec");
    expect(rangeHeading(YESTERDAY, "en-GB", t)).toBe("range.heading.yesterday");
    expect(rangeHeading({ kind: "days", from: "2026-12-03", to: "2026-12-03" }, "en-GB", t)).toBe("Thu 3 Dec");
    expect(rangeHeading({ kind: "days", from: "2026-12-01", to: "2026-12-03" }, "en-GB", t)).toBe("Tue 1 Dec – Thu 3 Dec");
  });
});

const BURNER_INSTALLATION = {
  entities: {
    starts_per_hour: "sensor.starts_per_hour",
    median_burn: "sensor.median_burn",
    short_burn_share: "sensor.short_burn_share",
  },
  short_burn_min: 10,
} as unknown as Installation;

const WINDOW_ANSWER: BurnsAnswer = {
  at: NOW / 1000,
  start: SECONDS("2026-12-04T00:00:00Z"),
  end: SECONDS("2026-12-05T00:00:00Z"),
  burns: [
    { start: SECONDS("2026-12-04T06:00:00Z"), end: SECONDS("2026-12-04T06:08:00Z"), kind: "ch", start_seen: true, end_seen: true },
    { start: SECONDS("2026-12-04T07:00:00Z"), end: SECONDS("2026-12-04T07:20:00Z"), kind: "ch", start_seen: true, end_seen: true },
  ],
  heating: { starts: 2, complete_burns: 2, short_burns: 1, very_short_burns: 0, burn_s: 1680 },
  metrics: {
    starts_per_hour: { value: 0.08, unit: "/h", attributes: { starts: 2, unknown_kind_starts: 0 } },
    median_burn: { value: 14, unit: "min", attributes: {} },
    short_burn_share: { value: 50, unit: "%", attributes: { under_3_min: 0 } },
    burner_hours: { value: 0.47, unit: "h", attributes: {} },
  },
};

/** The plugin's answer for the whole of several days: the burns and the tiles over them. */
const RANGE_ANSWER: BurnsAnswer = {
  at: NOW / 1000,
  start: SECONDS("2026-11-29T00:00:00Z"),
  end: NOW / 1000,
  burns: [],
  heating: { starts: 98, complete_burns: 96, short_burns: 7, very_short_burns: 0, burn_s: 96 * 1260 },
  metrics: {
    starts_per_hour: { value: 0.6, unit: "/h", attributes: { starts: 98, unknown_kind_starts: 0 } },
    median_burn: { value: 21, unit: "min", attributes: {} },
    short_burn_share: { value: 7, unit: "%", attributes: { under_3_min: 0 } },
    burner_hours: { value: 33.6, unit: "h", attributes: {} },
  },
};

describe("the Burner tab over a range", () => {
  function burnerWith(answer: (message: Record<string, unknown>) => unknown, range: Range) {
    const { hass, asked } = hassWith(answer, {
      "sensor.starts_per_hour": { state: "2.5", attributes: { unit_of_measurement: "/h" } },
      "sensor.median_burn": { state: "99", attributes: { unit_of_measurement: "min" } },
    });
    const burner = new Burner();
    burner.hass = hass;
    burner.installation = BURNER_INSTALLATION;
    burner.range = range;
    return { burner, asked };
  }

  it("asks the monitor's own analysis for the last 24 h, and the window for another day", async () => {
    const { burner, asked } = burnerWith(() => WINDOW_ANSWER, LAST_24H);
    await burner.fetchBurns();
    burner.range = YESTERDAY;
    await burner.fetchBurns();
    burner.range = TODAY;
    await burner.fetchBurns();
    expect(asked).toEqual([
      { type: "vtherm_smart_boiler/burns" },
      { type: "vtherm_smart_boiler/burns", start: SECONDS("2026-12-04T00:00:00Z"), end: SECONDS("2026-12-05T00:00:00Z") },
      { type: "vtherm_smart_boiler/burns", start: SECONDS("2026-12-05T00:00:00Z"), end: NOW / 1000 },
    ]);
  });

  it("has the shared picker at its top, with the four presets and days of one's own", () => {
    const { burner } = burnerWith(() => WINDOW_ANSWER, YESTERDAY);
    const shown = burner.render();
    expect(drawn(shown).indexOf("<vtherm-smart-boiler-range")).toBeGreaterThanOrEqual(0);
    expect(bindings(shown, ".range")).toEqual([YESTERDAY]);
    // Neither the Journal's presets nor its days: the picker's own, the history's 8 days.
    expect(bindings(shown, ".presets")).toEqual([]);
    expect(bindings(shown, ".keep")).toEqual([]);
    const picker = new Picker();
    expect([picker.presets, picker.keep]).toEqual([["last_24h", "today", "yesterday", "days_7"], 8]);
  });

  it("reads a range once as it comes, and again only for another", () => {
    const { burner, asked } = burnerWith(() => WINDOW_ANSWER, YESTERDAY);
    burner.updated(); // what Lit does after each render
    burner.updated();
    burner.range = TODAY;
    burner.updated();
    expect(asked.map((message) => message.start)).toEqual([SECONDS("2026-12-04T00:00:00Z"), SECONDS("2026-12-05T00:00:00Z")]);
  });

  it("shows the window's burns and the tiles the plugin worked out for it, not the sensors' 24 h", async () => {
    // Enough complete burns for the typical burn and the short burns (I31.1).
    const enough = { ...WINDOW_ANSWER, heating: { ...(WINDOW_ANSWER.heating as NonNullable<BurnsAnswer["heating"]>), complete_burns: 6 } };
    const { burner } = burnerWith(() => enough, YESTERDAY);
    await burner.fetchBurns();
    const shown = drawn(burner.render());
    expect(shown).toContain("14 min"); // the window's typical burn, not the sensor's 99
    expect(shown).not.toContain("99 min");
    expect(shown).toContain(">0.1<"); // the window's starts per hour, not the sensor's 2.5
    expect(shown).not.toContain("2.5");
    expect(shown).toContain("50 %");
    expect(shown).toContain("heating, over the time shown");
    expect(shown).toContain("Yesterday: burns 2 — heating 2, hot water 0, of unknown kind 0.");
    expect(shown).toContain("Worked out at 10:00");
    // No tile for a metric whose sensor the installation does not have.
    expect(shown).not.toContain("Burner hours");
  });

  it("says below which return the heat source condenses on the condensing tile (I22.9)", async () => {
    const condensing = (boiler: unknown) => {
      const { hass } = hassWith(() => ({ at: NOW / 1000 - 60, burns: [] }), {
        "sensor.condensing_share": { state: "80", attributes: { unit_of_measurement: "%" } },
      });
      const burner = new Burner();
      burner.hass = hass;
      burner.installation = {
        ...BURNER_INSTALLATION,
        entities: { condensing_share: "sensor.condensing_share" },
        boiler,
      } as unknown as Installation;
      burner.range = LAST_24H;
      return burner;
    };
    const oil = condensing({ type: null, dhw: "none", condensing: true, condensing_return: 47 });
    await oil.fetchBurns();
    expect(drawn(oil.render())).toContain("heating burn time with the return below 47 °C");
    // An older plugin without the heat source's value: natural gas's 55 °C.
    const older = condensing({ type: null, dhw: "none", condensing: true });
    await older.fetchBurns();
    expect(drawn(older.render())).toContain("heating burn time with the return below 55 °C");
  });

  it("keeps the sensors' tiles for the last 24 h", async () => {
    const { burner } = burnerWith(() => ({ at: NOW / 1000 - 60, burns: [] }), LAST_24H);
    await burner.fetchBurns();
    const shown = drawn(burner.render());
    expect(shown).toContain(">2.5<");
    expect(shown).toContain("heating, the last 24 h");
    expect(shown).toContain("No burns in the time shown.");
  });

  it("says too few full burns instead of a typical burn or a share from fewer than 5 (I31.1)", async () => {
    const at = NOW / 1000 - 60;
    const heating = (n: number): BurnsAnswer["burns"] =>
      Array.from({ length: n }, (_, i) => ({
        start: at - 3600 * (i + 1),
        end: at - 3600 * (i + 1) + 900,
        kind: "ch" as const,
        start_seen: true,
        end_seen: true,
      }));
    // A tile's part of the page, up to the next tile.
    const tile = (shown: string, key: string) =>
      shown.split('class="card tile" data-key=').find((part) => part.startsWith(`${key}>`)) ?? "";
    // The last 24 h, four complete heating burns: the sensors' figures are not shown for the
    // two tiles that rest on them; the starts keep theirs.
    const four = burnerWith(() => ({ at, burns: heating(4) }), LAST_24H).burner;
    await four.fetchBurns();
    let shown = drawn(four.render());
    expect(tile(shown, "median_burn")).toContain("too few full burns to judge: 4 (at least 5)");
    expect(tile(shown, "median_burn")).not.toContain("99 min");
    expect(tile(shown, "starts_per_hour")).toContain(">2.5<");
    expect(tile(shown, "starts_per_hour")).not.toContain("too few");
    // Five: the figure.
    const five = burnerWith(() => ({ at, burns: heating(5) }), LAST_24H).burner;
    await five.fetchBurns();
    shown = drawn(five.render());
    expect(tile(shown, "median_burn")).toContain("99 min");
    expect(shown).not.toContain("too few");
    // A window the plugin worked out, two complete burns: neither 14 min nor 50 % from them.
    const window = burnerWith(() => WINDOW_ANSWER, YESTERDAY).burner;
    await window.fetchBurns();
    shown = drawn(window.render());
    expect(tile(shown, "median_burn")).toContain("too few full burns to judge: 2 (at least 5)");
    expect(tile(shown, "short_burn_share")).toContain("too few full burns to judge: 2 (at least 5)");
    expect(shown).not.toContain("14 min");
    expect(shown).not.toContain("50 %");
    // Before the plugin has answered, the counts are not known: nothing is said either way.
    const waiting = burnerWith(() => new Promise(() => {}), LAST_24H).burner;
    void waiting.fetchBurns();
    expect(drawn(waiting.render())).not.toContain("too few");
  });

  it("says what the tiles count: heating starts and complete heating burns, beside the burns shown", async () => {
    const at = NOW / 1000 - 60;
    const burns: BurnsAnswer["burns"] = [
      // Running as the last 24 h began: shown, but no start and no length of its own.
      { start: at - 86400, end: at - 86400 + 600, kind: "ch", start_seen: false, end_seen: true },
      { start: at - 7200, end: at - 6600, kind: "ch", start_seen: true, end_seen: true },
      { start: at - 3600, end: at - 3300, kind: "dhw", start_seen: true, end_seen: true },
      // Still running: a start, no length yet.
      { start: at - 300, end: at, kind: "ch", start_seen: true, end_seen: false },
    ];
    const { burner } = burnerWith(() => ({ at, burns }), LAST_24H);
    await burner.fetchBurns();
    const shown = drawn(burner.render());
    expect(shown).toContain("a burn cut by the time shown, or by a gap in the boiler's record such as a restart of Home Assistant, has no true length");
    // I22.8: the sentence and the count say the same — the tiles heating burns only, the timeline
    // every kind (the hot-water burn here), and the one begun before the time shown.
    expect(shown).toContain("The tiles count heating burns only;");
    expect(shown).not.toContain("Heating burns only.");
    expect(shown).toContain(
      "Heating starts: 2 · complete heating burns: 1 · burns on the timeline, of every kind: 4, of them begun before the time shown: 1.",
    );
    // The lengths: the one complete heating burn (10 min), not the two cut ones — said apart.
    // Both cut at the day's edges — running as it began, still running at the analysis.
    expect(shown).toContain("Heating burns left out, as their length is not known: cut by the time shown: 2.");
    expect(shown).not.toContain("short (under");
    // A window the plugin worked out: its own counts.
    const { burner: window } = burnerWith(() => WINDOW_ANSWER, YESTERDAY);
    await window.fetchBurns();
    expect(drawn(window.render())).toContain(
      "Heating starts: 2 · complete heating burns: 2 · burns on the timeline, of every kind: 2, of them begun before the time shown: 0.",
    );
  });

  it("tells a range the plugin refuses in its own words", async () => {
    const { burner } = burnerWith(() => {
      throw { code: "window_outside", message: "The window lies outside the last 8 days the plugin keeps" };
    }, YESTERDAY);
    await burner.fetchBurns();
    expect(burner.error).toBe("The burns could not be read: The range lies outside the last 8 days the plugin keeps.");
    expect(drawn(burner.render())).toContain('role="alert"');
  });

  it("draws several days as bars, from the day summaries and today's burns so far", async () => {
    const day = (iso: string, starts: number, short: number, burnS: number) => ({
      start: SECONDS(iso), end: SECONDS(iso) + 86400, starts, short_burns: short, burn_s: burnS,
    });
    const { burner, asked } = burnerWith(
      (message) =>
        message.type === "vtherm_smart_boiler/days"
          ? { days: [day("2026-12-02T00:00:00Z", 24, 6, 24 * 900), day("2026-12-04T00:00:00Z", 30, 3, 30 * 1200)] }
          : message.start === SECONDS("2026-11-29T00:00:00Z")
            ? RANGE_ANSWER
            : { at: NOW / 1000, burns: [], heating: { starts: 5, complete_burns: 4, short_burns: 1, very_short_burns: 0, burn_s: 3000 } },
      DAYS_7,
    );
    await burner.fetchBurns();
    expect(asked).toEqual([
      { type: "vtherm_smart_boiler/days", since: SECONDS("2026-11-29T00:00:00Z") - 3600 },
      { type: "vtherm_smart_boiler/burns", start: SECONDS("2026-12-05T00:00:00Z"), end: NOW / 1000 },
      { type: "vtherm_smart_boiler/burns", start: SECONDS("2026-11-29T00:00:00Z"), end: NOW / 1000 },
    ]);
    expect(burner.days).toHaveLength(7);
    const shown = drawn(burner.render());
    expect(shown).toContain("Day by day");
    expect(shown).toContain("The last 7 days");
    expect(shown).toContain(": 24 starts, 6 short burns, mean burn 15 min. Show its burns.");
    expect(shown).toContain(": 5 starts, 1 short burns, mean burn 10 min. Show its burns."); // today so far
    expect(shown).toContain(": no summary kept. Show its burns.");
    expect(shown).toContain("A day without bars has no summary");
  });

  it("shows over several days the tiles the plugin worked out for the whole range, above the bars", async () => {
    const { burner } = burnerWith(
      (message) => (message.type === "vtherm_smart_boiler/days" ? { days: [] } : RANGE_ANSWER),
      DAYS_7,
    );
    await burner.fetchBurns();
    const shown = drawn(burner.render());
    expect(shown).toContain("Typical burn");
    expect(shown).toContain("21 min"); // the range's typical burn, not the sensor's 99
    expect(shown).not.toContain("99 min");
    expect(shown).toContain(">0.6<"); // the range's starts per hour, not the sensor's 2.5
    expect(shown).not.toContain("2.5");
    expect(shown).toContain("7 %");
    expect(shown).toContain("heating, over the time shown");
    // What they count, over the whole range: no burn is drawn to compare with.
    expect(shown).toContain("Heating starts: 98 · complete heating burns: 96.");
    expect(shown).not.toContain("burns on the timeline");
    // The tiles first, then the bars.
    expect(shown.indexOf("Typical burn")).toBeLessThan(shown.indexOf("Day by day"));
    // No tile for a metric whose sensor the installation does not have.
    expect(shown).not.toContain("Burner hours");
  });

  it("keeps the bars over several days where the range's tiles cannot be read", async () => {
    const { burner } = burnerWith((message) => {
      if (message.type === "vtherm_smart_boiler/days") return { days: [] };
      if (message.start === SECONDS("2026-11-29T00:00:00Z")) {
        throw { code: "window_outside", message: "The window lies outside the last 8 days the plugin keeps" };
      }
      return { at: NOW / 1000, burns: [], heating: { starts: 0, complete_burns: 0, short_burns: 0, very_short_burns: 0, burn_s: 0 } };
    }, DAYS_7);
    await burner.fetchBurns();
    expect(burner.error).toBe("");
    expect(burner.days).toHaveLength(7);
    const shown = drawn(burner.render());
    expect(shown).toContain("Day by day");
    expect(shown).not.toContain("Typical burn");
  });

  it("reads the summaries and the range's tiles for days of one's own in the past", async () => {
    const { burner, asked } = burnerWith(
      (message) => (message.type === "vtherm_smart_boiler/days" ? { days: [] } : RANGE_ANSWER),
      { kind: "days", from: "2026-12-01", to: "2026-12-03" },
    );
    await burner.fetchBurns();
    expect(asked).toEqual([
      { type: "vtherm_smart_boiler/days", since: SECONDS("2026-12-01T00:00:00Z") - 3600 },
      { type: "vtherm_smart_boiler/burns", start: SECONDS("2026-12-01T00:00:00Z"), end: SECONDS("2026-12-04T00:00:00Z") },
    ]);
    expect(burner.days).toHaveLength(3);
  });

  it("opens a day picked on the bars as the range", () => {
    const { burner } = burnerWith(() => null, DAYS_7);
    const told = picks(burner);
    burner.pickDay("2026-12-02");
    expect(told).toEqual([{ kind: "days", from: "2026-12-02", to: "2026-12-02" }]);
  });

  it("drops the answer for a range no longer shown", async () => {
    const waiting: Array<(answer: unknown) => void> = [];
    const { burner } = burnerWith(() => new Promise((done) => waiting.push(done)), YESTERDAY);
    const first = burner.fetchBurns();
    burner.range = TODAY;
    const second = burner.fetchBurns();
    const todays = { ...WINDOW_ANSWER, start: SECONDS("2026-12-05T00:00:00Z"), end: NOW / 1000 };
    waiting[1](todays);
    await second;
    waiting[0](WINDOW_ANSWER); // yesterday's, late
    await first;
    expect(burner.answer).toEqual(todays);
  });
});

const OVERVIEW_INSTALLATION = {
  entry_id: "e",
  title: "Boiler",
  boiler: { type: "combi", dhw: "none", condensing: true },
  circuits: [],
  signals: { flow: "sensor.flow" },
  weather: null,
  entities: {},
  curve: null,
  short_burn_min: 10,
} as unknown as Installation;

describe("the Overview over a range", () => {
  function overviewWith(range: Range) {
    const { hass, asked } = hassWith(() => ({ "sensor.flow": [{ s: "40", lu: SECONDS("2026-12-04T12:00:00Z") }] }));
    const overview = new Overview();
    overview.hass = hass;
    overview.installation = OVERVIEW_INSTALLATION;
    overview.parts = ["timeline", "modulation"];
    overview.range = range;
    return { overview, asked, hass };
  }

  /** Home Assistant a moment later, the flow just updated. */
  function later(hass: HomeAssistant): HomeAssistant {
    const stamp = new Date(NOW).toISOString();
    return {
      ...hass,
      states: { "sensor.flow": { entity_id: "sensor.flow", state: "45", attributes: {}, last_changed: stamp, last_updated: stamp } },
    };
  }

  it("reads the recorder for the range's window, and a window in the past stays as read", async () => {
    const { overview, asked, hass } = overviewWith(YESTERDAY);
    overview.willUpdate(new Map());
    await flush();
    expect(asked).toMatchObject([
      {
        type: "history/history_during_period",
        start_time: "2026-12-04T00:00:00.000Z",
        end_time: "2026-12-05T00:00:00.000Z",
        entity_ids: ["sensor.flow"],
      },
    ]);
    expect(overview.historyStatus).toBe("ready");
    const read = overview.history;
    overview.hass = later(hass);
    overview.willUpdate(new Map([["hass", hass]]));
    expect(overview.history).toBe(read);
    expect(asked).toHaveLength(1);
  });

  it("reads another range anew, and follows Home Assistant while the window ends now", async () => {
    const { overview, asked, hass } = overviewWith(YESTERDAY);
    overview.willUpdate(new Map());
    await flush();
    overview.range = LAST_24H;
    overview.willUpdate(new Map([["range", YESTERDAY]]));
    expect([overview.history, overview.historyStatus]).toEqual([null, "loading"]);
    await flush();
    expect(asked[1]).toMatchObject({ start_time: new Date(NOW - 86400000).toISOString(), end_time: new Date(NOW).toISOString() });
    overview.hass = later(hass);
    overview.willUpdate(new Map([["hass", hass]]));
    expect(overview.history?.["sensor.flow"].map((sample) => sample.t)).toEqual([Date.parse("2026-12-04T12:00:00Z"), NOW]);
    expect(asked).toHaveLength(2);
  });

  it("drops the recorder's answer for a range no longer shown", async () => {
    const waiting: Array<(answer: unknown) => void> = [];
    const { hass } = hassWith(() => new Promise((done) => waiting.push(done)));
    const overview = new Overview();
    overview.hass = hass;
    overview.installation = OVERVIEW_INSTALLATION;
    overview.parts = ["timeline"];
    overview.range = YESTERDAY;
    overview.willUpdate(new Map());
    overview.range = TODAY;
    overview.willUpdate(new Map([["range", YESTERDAY]]));
    waiting[1]({ "sensor.flow": [{ s: "41", lu: SECONDS("2026-12-05T08:00:00Z") }] });
    await flush();
    waiting[0]({ "sensor.flow": [{ s: "39", lu: SECONDS("2026-12-04T08:00:00Z") }] }); // yesterday's, late
    await flush();
    expect(overview.history?.["sensor.flow"].map((sample) => sample.t)).toEqual([Date.parse("2026-12-05T08:00:00Z")]);
  });

  it("puts the picker under the schematic and the curve, above the modulation and the chart it governs", () => {
    const { overview } = overviewWith(YESTERDAY);
    overview.parts = ["status", "schematic", "curve", "timeline", "modulation"];
    overview.picker = true;
    overview.willUpdate(new Map());
    const shown = overview.render();
    const page = drawn(shown);
    const order = ["schematic", "curve", "range", "modulation", "timeline"].map((tag) =>
      page.indexOf(`<vtherm-smart-boiler-${tag}`),
    );
    expect(order.every((at) => at >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
    expect(bindings(shown, ".range")).toEqual([YESTERDAY]);
    // The shared picker as the Burner tab has it: its four presets and the history's 8 days.
    expect(bindings(shown, ".presets")).toEqual([]);
    expect(bindings(shown, ".keep")).toEqual([]);
    expect(bindings(shown, ".heading")).toEqual(["Yesterday", "Yesterday"]); // the modulation and the chart
    expect(bindings(shown, ".live")).toEqual([false, false]);
  });

  it("gives the schematic and the curve a row each (the owner, 2026-12-06)", () => {
    const { overview } = overviewWith(LAST_24H);
    overview.parts = ["status", "schematic", "curve", "timeline", "modulation"];
    overview.willUpdate(new Map());
    const page = drawn(overview.render());
    const schematic = page.indexOf("<vtherm-smart-boiler-schematic");
    const curve = page.indexOf("<vtherm-smart-boiler-curve");
    const row = (at: number) => page.lastIndexOf('<div class="row single">', at);
    expect(schematic).toBeGreaterThan(0);
    expect(curve).toBeGreaterThan(schematic);
    // Each in a full-width row of its own: the curve's row starts after the schematic.
    expect(row(schematic)).toBeGreaterThanOrEqual(0);
    expect(row(curve)).toBeGreaterThan(schematic);
  });

  it("gives a card on a dashboard no picker: it keeps the last 24 h", () => {
    const { overview } = overviewWith(LAST_24H);
    overview.parts = ["timeline"];
    overview.willUpdate(new Map());
    const shown = overview.render();
    expect(drawn(shown)).not.toContain("<vtherm-smart-boiler-range");
    expect(bindings(shown, ".heading")).toEqual(["The last 24 h"]);
    expect(bindings(shown, ".live")).toEqual([true]);
  });

  it("shows a journal's moment where the range shown holds it", () => {
    const { overview } = overviewWith(DAYS_7);
    expect(overview.showMoment(NOW - 3 * 86400000)).toBe(true);
    overview.range = YESTERDAY;
    expect(overview.showMoment(NOW - 3600000)).toBe(false);
  });

  it("goes back to the last 24 h for a journal's moment the range shown does not hold", async () => {
    const panel = new Panel();
    const asked: number[] = [];
    Object.defineProperty(panel, "updateComplete", { value: Promise.resolve(true) });
    Object.defineProperty(panel, "renderRoot", { value: { querySelector: () => ({ showMoment: (at: number) => asked.push(at) }) } });
    panel.range = DAYS_7;
    await panel.showMoment(NOW - 2 * 86400000);
    expect(panel.range).toEqual(DAYS_7); // within the 7 days: kept
    panel.range = YESTERDAY;
    await panel.showMoment(NOW - 3600000);
    expect(panel.range).toEqual(LAST_24H);
    expect(asked).toEqual([NOW - 2 * 86400000, NOW - 3600000]);
  });
});

describe("the Journal over a range (the owner's decision 1 of 2026-12-07)", () => {
  const entry = (hoursAgo: number) => ({ at: NOW / 1000 - hoursAgo * 3600, kind: "call_on" as const, reasons: ["demand"] });
  function journalWith(range?: Range) {
    const journal = new Journal();
    journal.hass = hassWith(() => null).hass;
    journal.installation = { entities: {} } as unknown as Installation;
    journal.answer = { entries: [entry(24 * 10), entry(24 * 3), entry(1)], days: 14, max: 2000 };
    if (range) journal.pickRange(range);
    return journal;
  }
  const listed = (journal: JournalUnderTest) => (drawn(journal.render()).match(/<li class="item">/g) ?? []).length;

  it("has the shared picker at its top, with the four presets, 14 days and days of one's own two weeks back", () => {
    const shown = journalWith().render();
    const page = drawn(shown);
    expect(page.indexOf("<vtherm-smart-boiler-range")).toBeLessThan(page.indexOf('class="card"'));
    expect(bindings(shown, ".range")).toEqual([LAST_24H]);
    expect(bindings(shown, ".presets")).toEqual([JOURNAL_PRESETS]);
    expect(bindings(shown, ".keep")).toEqual([JOURNAL_DAYS]);
    expect(page).not.toContain('class="windows"'); // its own buttons are gone
  });

  it("lists the range's entries: the last 24 h by default, 7 days, 14 days, a day of one's own", () => {
    const journal = journalWith();
    expect(listed(journal)).toBe(1);
    journal.pickRange(DAYS_7);
    expect(listed(journal)).toBe(2);
    journal.pickRange(DAYS_14);
    expect(listed(journal)).toBe(3);
    journal.pickRange({ kind: "days", from: "2026-11-25", to: "2026-11-25" });
    expect(listed(journal)).toBe(1);
  });

  it("keeps its range to itself: the Overview and the Burner tab do not follow it", () => {
    const journal = journalWith();
    journal.zoom = [NOW - 7200000, NOW];
    const [handler] = bindings(journal.render(), "@range-changed") as ((event: Event) => void)[];
    let stopped = false;
    handler({ detail: DAYS_14, stopPropagation: () => (stopped = true) } as unknown as Event);
    expect(stopped).toBe(true);
    expect(journal.range).toEqual(DAYS_14);
    expect(journal.zoom).toBeNull(); // a range picked shows the whole of it
  });
});

describe("the burner modulation card over a range", () => {
  const START = Date.parse("2026-12-04T00:00:00Z");
  const at = (hour: number) => START + hour * 3600000;
  const record = (...pairs: [number, string][]) => pairs.map(([t, state]) => ({ t, state, attributes: {} }));
  /** Yesterday: the burner on 06:00–08:00, at 60 % then 20 % — highest 60 %, mean while burning
   * 40 %; now it burns at 75 %. */
  function cardFor(live: boolean) {
    const card = new Modulation();
    const stamp = new Date(NOW).toISOString();
    const entity = (entity_id: string, state: string) => ({ entity_id, state, attributes: {}, last_changed: stamp, last_updated: stamp });
    card.hass = hassWith(() => ({}), {
      "binary_sensor.flame": entity("binary_sensor.flame", "on"),
      "sensor.modulation": entity("sensor.modulation", "75"),
    }).hass;
    card.installation = {
      ...OVERVIEW_INSTALLATION,
      signals: { flame: "binary_sensor.flame", modulation: "sensor.modulation" },
    } as unknown as Installation;
    card.history = {
      "binary_sensor.flame": record([at(0), "off"], [at(6), "on"], [at(8), "off"]),
      "sensor.modulation": record([at(0), "0"], [at(6), "60"], [at(7), "20"], [at(8), "0"]),
    };
    card.from = at(0);
    card.to = at(24);
    card.status = "ready";
    card.live = live;
    const shown = drawn(card.render());
    const big = shown.slice(shown.indexOf('class="now'), shown.indexOf("<dl>"));
    const beside = shown.slice(shown.indexOf("<dl>"), shown.indexOf("</dl>"));
    return { big, beside };
  }

  it("shows the modulation now while the range ends now, as a dashboard card always does", () => {
    expect(new Modulation().live).toBe(true); // a card on a dashboard: the last 24 h
    const { big, beside } = cardFor(true);
    expect(big).toContain("75 %");
    expect(big).not.toContain("Mean while burning");
    expect(beside).toContain("Highest");
    expect(beside).toContain("60 %");
    expect(beside).toContain("Mean while burning");
    expect(beside).toContain("40 %");
  });

  it("shows the window's mean while burning, named so, for a range in the past, and not again beside it", () => {
    const { big, beside } = cardFor(false);
    expect(big).toContain("Mean while burning");
    expect(big).toContain("40 %");
    expect(big).not.toContain("75 %");
    expect(beside).toContain("Highest");
    expect(beside).toContain("60 %");
    expect(beside).not.toContain("Mean while burning");
    expect(beside).not.toContain("40 %");
  });
});
