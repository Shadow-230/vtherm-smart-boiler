// W61.11 (docs/en/development/plans/plan-w61-enough-flow.md, R17 to R20, "What Smart Boiler gives
// out"; the fifth wave's contract, section 1, point 5): the Journal tab tells when the plugin's
// limit of open valves began to hold wanted heat back (`valves_held`) and when it let go
// (`valves_held_end`), in the group of the calls, as the outdoor cut-off's two entries: the cause
// (`too_closed`, `not_known`), the openings together (`value`, percent), the sum needed
// (`threshold`, percent), and at the end how long it held (`duration`, seconds). A part of the
// wrong type or missing reads as not said, never a crash, never a guess. Written from the plan
// and the contract, not from the code.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { groupOf, shownEntries, type JournalEntry } from "./journal";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  optionTexts: ((key: string) => string) | null;
  texts: ((key: string) => string) | null;
  entryText(entry: JournalEntry): { title: string; detail: string };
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

type Extra = Record<string, unknown>;
const start = (extra: Extra = {}) =>
  ({ at: AT, kind: "valves_held", cause: "too_closed", value: 30, threshold: 50, ...extra }) as unknown as JournalEntry;
const end = (extra: Extra = {}) =>
  ({ at: AT, kind: "valves_held_end", cause: "too_closed", value: 55, threshold: 50, duration: 1800, ...extra }) as unknown as JournalEntry;

const said = (entry: JournalEntry, language = "en"): string => {
  const { title, detail } = tab(language).entryText(entry);
  return `${title} | ${detail}`;
};

/** A figure that is not one, a raw key or a code the page has no words for. */
const NEVER =
  /NaN|undefined|null|\[object|Infinity|\bjournal\.[a-z_]+|\bvalves_held(_end)?\b|\b(too_closed|not_known|small_rooms)\b|\bgremlins\b|\{\w+\}/;

describe("the limit of open valves begins to hold heating back (W61.11)", () => {
  it("is filed with the calls, as the outdoor cut-off's entries are, without a crash", () => {
    expect(groupOf(start())).toBe("call");
    expect(groupOf(end())).toBe("call");
    expect(groupOf(start())).toBe(groupOf({ at: AT, kind: "cutoff_start" } as unknown as JournalEntry));
  });

  it("tells the start: why, the openings together and the sum needed", () => {
    const { title, detail } = tab().entryText(start());
    expect(title).toBe(localize("en", "journal.valves_held"));
    expect(title).toMatch(/limit of open valves/i);
    expect(detail).toContain(localize("en", "journal.valves_held_too_closed"));
    expect(detail).toContain("30 %");
    expect(detail).toContain("50 %");
    expect(detail).toBe(
      `${localize("en", "journal.valves_held_too_closed")} · ${localize("en", "journal.valves_held_figures", { value: "30", threshold: "50" })}`,
    );
    expect(said(start())).not.toMatch(NEVER);
  });

  it("tells a valve that cannot be read in words of its own, apart from too few open", () => {
    const locked = said(start({ cause: "not_known" }));
    const closed = said(start());
    expect(locked).not.toBe(closed);
    expect(locked).toContain(localize("en", "journal.valves_held_not_known"));
    expect(locked).toMatch(/cannot be read/i);
    expect(locked).not.toMatch(NEVER);
  });

  it("tells the figures in percent, whole, in the user's language", () => {
    const pl = said(start(), "pl");
    expect(pl).not.toBe(said(start(), "en"));
    expect(pl).toMatch(/30\s*%/);
    expect(pl).toMatch(/50\s*%/);
    expect(pl).not.toMatch(NEVER);
    expect(pl).not.toMatch(/limit of open valves/i);
    expect(said(start({ cause: "not_known" }), "pl")).not.toBe(pl);
  });

  it("tells a sum of 0 (every valve shut) as a figure, not as a missing one", () => {
    const text = said(start({ value: 0 }));
    expect(text).toMatch(/(^|[^\d])0 %/);
    expect(text).toContain("50 %");
    expect(text).not.toMatch(NEVER);
  });
});

describe("the limit of open valves lets go (W61.11)", () => {
  it("tells the end with how long it held, another title than the start's", () => {
    const { title, detail } = tab().entryText(end());
    expect(title).toBe(localize("en", "journal.valves_held_end"));
    expect(title).not.toBe(tab().entryText(start()).title);
    expect(detail).toContain(localize("en", "journal.valves_held_for", { duration: "30 min" }));
    expect(detail).toContain(localize("en", "journal.valves_held_too_closed"));
    expect(said(end())).not.toMatch(NEVER);
  });

  it("tells a long hold in hours and minutes, a short one in seconds", () => {
    expect(said(end({ duration: 5400 }))).toMatch(/1 h 30 min/);
    expect(said(end({ duration: 45 }))).toMatch(/45 s/);
  });

  it("tells a duration of 0 without a crash and with no figure that is none", () => {
    const text = said(end({ duration: 0 }));
    expect(text).not.toMatch(NEVER);
    expect(text).toContain(localize("en", "journal.valves_held_too_closed"));
  });

  it("a start tells no duration, whatever the entry holds", () => {
    expect(said(start({ duration: 1800 }))).not.toMatch(/held for|30 min/);
  });

  it("tells it in Polish, each cause apart, no raw key", () => {
    for (const cause of ["too_closed", "not_known"]) {
      const pl = said(end({ cause }), "pl");
      expect(pl, cause).not.toBe(said(end({ cause }), "en"));
      expect(pl, cause).not.toMatch(NEVER);
      expect(pl, cause).toMatch(/30 min/);
    }
    expect(said(end({ cause: "too_closed" }), "pl")).not.toBe(said(end({ cause: "not_known" }), "pl"));
  });

  it("tells the end of a lock with no figures of a sum the entry does not hold", () => {
    const text = said(end({ cause: "not_known", value: undefined, threshold: undefined }));
    expect(text).toContain(localize("en", "journal.valves_held_not_known"));
    expect(text).not.toMatch(/openings together/);
    expect(text).toMatch(/30 min/);
  });
});

// W66: a room too small to heat alone waited for others. The entry holds no figures, and none is
// shown where one holds them all the same: "together 0 %" beside an open relay would puzzle.
describe("a room too small to heat alone waited for other rooms (W66)", () => {
  const bare = { cause: "small_rooms", value: undefined, threshold: undefined };
  const CAUSE = {
    en: "A room too small to heat alone waited for other rooms.",
    pl: "Pokój za mały na samodzielne grzanie czekał na inne.",
  };

  it("tells the start and the end with the cause in the plan's words, in both languages", () => {
    for (const language of ["en", "pl"] as const) {
      const began = tab(language).entryText(start(bare));
      expect(began.title).toBe(localize(language, "journal.valves_held"));
      expect(began.detail).toBe(CAUSE[language]);
      expect(localize(language, "journal.valves_held_small_rooms")).toBe(CAUSE[language]);
      const over = tab(language).entryText(end(bare));
      expect(over.title).toBe(localize(language, "journal.valves_held_end"));
      expect(over.detail).toContain(CAUSE[language]);
      expect(over.detail).toContain(localize(language, "journal.valves_held_for", { duration: "30 min" }));
      for (const text of [began, over]) expect(`${text.title} ${text.detail}`).not.toMatch(NEVER);
    }
    expect(groupOf(start(bare))).toBe("call");
  });

  it("shows no figures even where the entry holds them, right or wrong", () => {
    for (const figures of [{ value: 0, threshold: 50 }, { value: "x", threshold: Number.NaN }, { value: null, threshold: null }]) {
      for (const entry of [start({ cause: "small_rooms", ...figures }), end({ cause: "small_rooms", ...figures })]) {
        expect(said(entry), JSON.stringify(figures)).not.toMatch(/%/);
        expect(said(entry), JSON.stringify(figures)).not.toMatch(NEVER);
      }
    }
  });

  it("takes no cause nearly the same for it", () => {
    for (const cause of ["small_rooms_wait", "Small_Rooms", "gremlins", null, 7, ["small_rooms"]]) {
      expect(said(start({ cause })), JSON.stringify(cause)).not.toContain(CAUSE.en);
    }
  });
});

// A hold whose cause changes stays one hold: one more `valves_held` with its own cause, dated when
// the cause changed, with no end between; the one end comes when the hold ends, with the cause
// last told and how long the whole hold lasted.
describe("a change of cause: two starts in a row, then one end (W61.11)", () => {
  const FIRST = AT;
  const SECOND = AT + 900;
  const LAST = AT + 3600;
  const run = (): JournalEntry[] => [
    start({ at: FIRST, cause: "too_closed", value: 30, threshold: 50 }),
    start({ at: SECOND, cause: "not_known", value: 0, threshold: 50 }),
    end({ at: LAST, cause: "not_known", value: 55, threshold: 50, duration: 3600 }),
  ];

  it("keeps all three in the group of the calls, in order", () => {
    const entries = run();
    expect(entries.map(groupOf)).toEqual(["call", "call", "call"]);
    const shown = shownEntries(entries, (FIRST - 1) * 1000, (LAST + 1) * 1000, new Set(["call"]));
    expect(shown.map((e) => e.kind)).toEqual(["valves_held_end", "valves_held", "valves_held"]);
    expect(shown.map((e) => e.at)).toEqual([LAST, SECOND, FIRST]);
  });

  it("tells each start with its own cause and figures, under one title", () => {
    const [first, second] = run().map((entry) => tab().entryText(entry));
    expect(first.title).toBe(second.title);
    expect(first.title).toBe(localize("en", "journal.valves_held"));
    expect(first.detail).toContain(localize("en", "journal.valves_held_too_closed"));
    expect(first.detail).toMatch(/openings together 30 %, 50 % needed/);
    expect(second.detail).toContain(localize("en", "journal.valves_held_not_known"));
    expect(second.detail).not.toContain(localize("en", "journal.valves_held_too_closed"));
    expect(second.detail).toMatch(/openings together 0 %, 50 % needed/);
  });

  it("tells the one end with the cause last told and the whole hold's duration", () => {
    const last = tab().entryText(run()[2]);
    expect(last.title).toBe(localize("en", "journal.valves_held_end"));
    expect(last.detail).toContain(localize("en", "journal.valves_held_not_known"));
    expect(last.detail).toContain(localize("en", "journal.valves_held_for", { duration: "1 h" }));
  });

  it("tells all three in Polish, the two causes apart, no raw key", () => {
    const [first, second, last] = run().map((entry) => tab("pl").entryText(entry));
    expect(first.detail).not.toBe(second.detail);
    for (const text of [first, second, last]) {
      expect(`${text.title} ${text.detail}`).not.toMatch(NEVER);
    }
    expect(last.detail).toMatch(/1 h/);
  });

  it("tells a change of cause with figures missing without a crash: the new cause alone", () => {
    const changed = start({ at: SECOND, cause: "not_known", value: undefined, threshold: undefined });
    expect(tab().entryText(changed).detail).toBe(localize("en", "journal.valves_held_not_known"));
  });
});

// The lock's alarm stays on for a while after the lock has gone: its own text says nothing of
// heating being locked now.
describe("the lock's alarm, its 'about' text (W61.11)", () => {
  const raised = { at: AT, kind: "alarm_on", subject: "alarm_valves_not_known", level: "alarm" } as unknown as JournalEntry;

  it("says a valve or relay could not be read and that the limit counts it as shut, in both languages", () => {
    const en = localize("en", "journal.about_alarm_valves_not_known");
    const pl = localize("pl", "journal.about_alarm_valves_not_known");
    expect(en).toMatch(/could not be read/i);
    expect(en).toMatch(/shut/i);
    expect(pl).toMatch(/liczy go jako zamknięty/);
    expect(pl).not.toBe(en);
  });

  it("says nothing of heating being locked now, in either language", () => {
    expect(localize("en", "journal.about_alarm_valves_not_known")).not.toMatch(/locked|keeps heating/i);
    expect(localize("pl", "journal.about_alarm_valves_not_known")).not.toMatch(/zablokowan|trzyma grzanie/i);
  });

  it("tells it in the alarm's entry of the journal", () => {
    for (const language of ["en", "pl"]) {
      const { detail } = tab(language).entryText(raised);
      expect(detail, language).toContain(localize(language, "journal.about_alarm_valves_not_known"));
      expect(detail, language).not.toMatch(NEVER);
    }
  });
});

describe("wrong, missing and mixed-up input: what cannot be read is not said", () => {
  const BAD: [string, unknown][] = [
    ["missing", undefined],
    ["null", null],
    ["a text", "30"],
    ["a word", "abc"],
    ["empty", ""],
    ["NaN", Number.NaN],
    ["Infinity", Number.POSITIVE_INFINITY],
    ["a flag", true],
    ["negative", -5],
    ["a list", [30]],
    ["an object", { v: 30 }],
  ];
  const entry = (make: (extra?: Extra) => JournalEntry, field: string, value: unknown) =>
    make(value === undefined ? { [field]: undefined } : { [field]: value });

  it("a sum that is none: no sum told, the cause and the rest kept", () => {
    for (const make of [start, end]) {
      for (const [label, value] of BAD) {
        const entryWith = entry(make, "value", value);
        expect(() => tab().entryText(entryWith), label).not.toThrow();
        const text = said(entryWith);
        expect(text, label).not.toMatch(NEVER);
        expect(text, label).not.toMatch(/openings together/);
        expect(text, label).toContain(localize("en", "journal.valves_held_too_closed"));
      }
    }
  });

  it("a sum needed that is none: the sum now alone is told, never a made-up need", () => {
    for (const make of [start, end]) {
      for (const [label, value] of BAD) {
        const text = said(entry(make, "threshold", value));
        expect(text, label).not.toMatch(NEVER);
        expect(text, label).not.toMatch(/needed|potrzeba/);
        expect(text, label).toMatch(/openings together \d+ %/);
      }
    }
  });

  it("neither figure: only the cause, no junk", () => {
    const text = tab().entryText(start({ value: undefined, threshold: undefined }));
    expect(text.detail).toBe(localize("en", "journal.valves_held_too_closed"));
    expect(`${text.title} ${text.detail}`).not.toMatch(NEVER);
  });

  it("a duration that is none: the end is told without how long", () => {
    for (const [label, value] of BAD) {
      const text = said(end({ duration: value }));
      expect(text, label).not.toMatch(NEVER);
      expect(text, label).not.toMatch(/held for/);
      expect(text, label).toContain(localize("en", "journal.valves_held_too_closed"));
    }
  });

  it("a cause the page does not know, of the wrong type or missing: not said, no raw code, no crash", () => {
    for (const cause of ["gremlins", "TOO_CLOSED", "too_closed ", "", null, undefined, 7, true, ["too_closed"], { cause: "too_closed" }]) {
      for (const make of [start, end]) {
        const e = make({ cause });
        expect(() => tab().entryText(e), String(cause)).not.toThrow();
        const { title, detail } = tab().entryText(e);
        expect(title, String(cause)).not.toBe("");
        expect(`${title} ${detail}`, String(cause)).not.toMatch(NEVER);
        expect(detail, String(cause)).not.toContain(localize("en", "journal.valves_held_too_closed"));
        expect(detail, String(cause)).not.toContain(localize("en", "journal.valves_held_not_known"));
        // What the entry does hold is still told.
        expect(detail, String(cause)).toMatch(/openings together \d+ %, 50 % needed/);
      }
    }
  });

  it("everything wrong at once: a title, no crash, no junk", () => {
    const wreck = { at: AT, kind: "valves_held_end", cause: 3, value: "x", threshold: [], duration: {} } as unknown as JournalEntry;
    const text = tab().entryText(wreck);
    expect(text.title).not.toBe("");
    expect(`${text.title} ${text.detail}`).not.toMatch(NEVER);
    expect(text.detail).toBe("");
  });

  it("a hold that ends with no start in sight: the end is told as it is, nothing waits for a pair", () => {
    expect(() => tab().entryText(end())).not.toThrow();
    expect(tab().entryText(end()).title).not.toBe("");
  });

  it("the entry's other fields — reasons, subject, previous — change nothing it says", () => {
    const plain = said(start());
    expect(said(start({ reasons: ["gremlins", 3], subject: "x", previous: 99, level: "high" }))).toBe(plain);
  });

  it("tells the same without the integration's own texts loaded: all its words are the page's", () => {
    const bare = tab();
    bare.texts = null;
    const text = bare.entryText(start());
    expect(text.title).toBe(localize("en", "journal.valves_held"));
    expect(text.detail).toContain("30 %");
    expect(text.detail).toContain(localize("en", "journal.valves_held_too_closed"));
  });
});
