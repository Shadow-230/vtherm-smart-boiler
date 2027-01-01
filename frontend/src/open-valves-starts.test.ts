// @vitest-environment happy-dom
// W61.11 (docs/en/development/plans/plan-w61-enough-flow.md, R17 to R20; the fifth wave's contract,
// section 1, point 4): frequent starts — the split by trigger has a new key `hold` (the starts
// right after the limit of open valves let go of wanted heat; an older plugin's split without it:
// 0), its words in "by trigger", and the cause `holds` with its finding and its advice: the limit
// of open valves stops and lets go again; lengthen "Wait before the stop", or lower the start sum;
// with relays a wait of one cycle or more. Written from the plan and the contract, not from the
// code.
import { describe, expect, it } from "vitest";
import { localize } from "./localize";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { diagnosisReasons, reasonCause, reasonFigures, type ReasonFormat, type ReasonInfo } from "./status";
import { factValue, type WhyWords } from "./why";

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id, state, attributes, last_changed: "", last_updated: "",
});

const formatIn = (language: string): ReasonFormat => ({
  t: (key, values) => localize(language, key, values),
  number: (value, digits) =>
    new Intl.NumberFormat(language, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value),
  temperature: (value) => `${Math.round(value)} °C`,
});
const EN = formatIn("en");
const PL = formatIn("pl");

const ZERO = { call: 0, restart: 0, hot_water: 0, interface_restart: 0, hold: 0, unknown: 0, short_calls: 0 };
const SPLIT = { call: 41, restart: 9, hot_water: 4, interface_restart: 0, hold: 0, unknown: 2, short_calls: 30 };
const reasonWith = (triggers: unknown, extra: Record<string, unknown> = {}): ReasonInfo =>
  ({ code: "frequent_starts", kind: "problem", value: 4.2, limit: 3, triggers, ...extra }) as unknown as ReasonInfo;

const NEVER = /NaN|undefined|null|\[object|Infinity|\bchecks\.[a-z_]+|\bwhy\.[a-z_]+|\{\w+\}/;

// W66 (docs/en/development/plans/plan-w66-small-rooms.md, "Settled while building", 6): in the
// table "Starts the boiler alone" a room marked as too small to heat alone has a word of its own,
// which the plugin gives as the answer `marked`. The page words it; it never works it out.
describe("the answer of a room too small to heat alone", () => {
  const wordsIn = (language: string): WhyWords => ({
    language, timeZone: "UTC", t: (key, values) => localize(language, key, values),
  });

  it("is told in plain words in both languages", () => {
    expect(factValue(["answer", "marked", "code"], wordsIn("en"))).toBe("only with others (your mark)");
    expect(factValue(["answer", "marked", "code"], wordsIn("pl"))).toBe("tylko z innymi (Twoje oznaczenie)");
  });

  it("leaves the other answers their words, each another one", () => {
    for (const language of ["en", "pl"]) {
      const said = ["yes", "from", "above", "never", "unknown", "marked"].map((code) =>
        factValue(["answer", code, "code"], wordsIn(language)));
      expect(new Set(said).size, language).toBe(6);
      for (const text of said) expect(text, language).not.toMatch(NEVER);
    }
  });

  it("a code near to it that the page does not know is no mark", () => {
    for (const code of ["Marked", "marked ", "small", "gremlins"]) {
      expect(factValue(["answer", code, "code"], wordsIn("en")), code).not.toContain("your mark");
    }
  });
});

describe("the split by trigger: the entity's `hold`", () => {
  const read = (split: unknown) =>
    diagnosisReasons(entity("sensor.verdict", "worth_a_look", { reasons: [{ code: "frequent_starts", kind: "problem", value: 4, limit: 3, triggers: split }] }))[0];

  it("keeps the starts after the limit of open valves let go", () => {
    expect(read({ ...SPLIT, hold: 6 })?.triggers).toEqual({ ...SPLIT, hold: 6, pause: 0 });
    expect(read({ ...SPLIT, hold: 0 })?.triggers?.hold).toBe(0);
  });

  it("reads an older plugin's split, with no `hold`, as none counted and keeps the rest", () => {
    const { hold: _hold, ...older } = SPLIT;
    const triggers = read(older)?.triggers;
    expect(triggers).toEqual({ ...older, hold: 0, pause: 0 });
  });

  it("reads a `hold` of the wrong type or below 0 as none counted, and keeps the rest of the split", () => {
    for (const wrong of [null, "3", "abc", "", Number.NaN, Number.POSITIVE_INFINITY, -1, true, false, [3], { n: 3 }]) {
      const triggers = read({ ...SPLIT, hold: wrong })?.triggers;
      expect(triggers, JSON.stringify(wrong)).toEqual({ ...SPLIT, hold: 0, pause: 0 });
    }
  });

  it("drops the whole split where another count is wrong, whatever `hold` is", () => {
    expect(read({ ...SPLIT, hold: 3, call: "many" })?.triggers).toBeUndefined();
    expect(read({ ...SPLIT, hold: 3, unknown: -1 })?.triggers).toBeUndefined();
    expect(read({ ...SPLIT, hold: 3, short_calls: null })?.triggers).toBeUndefined();
  });

  it("reads a split that is no object as none", () => {
    for (const wrong of [null, "x", 3, [], true]) expect(read(wrong)?.triggers, JSON.stringify(wrong)).toBeUndefined();
  });
});

describe("the split by trigger: its words", () => {
  it("names the starts after the limit of open valves let go where one was counted", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, hold: 5 }), EN);
    expect(line).toBe(
      "VT called 41 · lit again 9 · after hot water 4 · after the limit of open valves let go 5 · not told 2",
    );
    expect(line).not.toMatch(NEVER);
  });

  it("names nothing of it where none was counted: the split reads as before", () => {
    expect(reasonFigures(reasonWith(SPLIT), EN)).toEqual(["VT called 41 · lit again 9 · after hot water 4 · not told 2"]);
  });

  it("names both the boiler's interface restart and the limit of open valves where both were counted", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, interface_restart: 2, hold: 5 }), EN);
    expect(line).toBe(
      "VT called 41 · lit again 9 · after hot water 4 · after the boiler's interface restarted 2 · after the limit of open valves let go 5 · not told 2",
    );
  });

  it("tells a split whose only start is one after the limit let go: the hold alone makes it worth telling", () => {
    const [line] = reasonFigures(reasonWith({ ...ZERO, hold: 1 }), EN);
    expect(line).toBe("VT called 0 · lit again 0 · after hot water 0 · after the limit of open valves let go 1 · not told 0");
  });

  it("tells nothing for a split of zeros", () => {
    expect(reasonFigures(reasonWith(ZERO, { cause: undefined }), EN)).toEqual([]);
  });

  it("tells a split put together by hand without `hold` as before, no crash, no junk", () => {
    const { hold: _hold, ...older } = SPLIT;
    const figures = reasonFigures(reasonWith(older), EN);
    expect(figures).toEqual(["VT called 41 · lit again 9 · after hot water 4 · not told 2"]);
    for (const wrong of ["3", null, Number.NaN, -1, [3]]) {
      const text = reasonFigures(reasonWith({ ...SPLIT, hold: wrong }), EN).join(" ");
      expect(text, JSON.stringify(wrong)).not.toMatch(NEVER);
      expect(text, JSON.stringify(wrong)).not.toMatch(/limit of open valves/);
    }
  });

  it("keeps the days it spans beside the split", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, hold: 5 }, { triggers_days: 8 }), EN);
    expect(line).toContain("days: 8");
    expect(line).toContain("after the limit of open valves let go 5");
  });

  it("tells it in Polish, the same figures and no raw key", () => {
    const [pl] = reasonFigures(reasonWith({ ...SPLIT, hold: 5 }), PL);
    const [en] = reasonFigures(reasonWith({ ...SPLIT, hold: 5 }), EN);
    expect(pl).not.toBe(en);
    expect(pl).not.toMatch(/limit of open valves/);
    expect(pl).toMatch(/limit otwartych zaworów/);
    expect(pl).toMatch(/\b5\b/);
    expect(pl).not.toMatch(NEVER);
    expect(reasonFigures(reasonWith({ ...SPLIT, interface_restart: 1, hold: 5 }), PL)[0]).toMatch(/limit otwartych zaworów/);
  });
});

describe("the cause `holds`: the limit of open valves stopping heating and letting go again", () => {
  const holds = reasonWith({ ...SPLIT, hold: 30 }, { cause: "holds" });

  it("names the cause and what to change: the wait before the stop, the start sum, a cycle with relays", () => {
    const text = reasonCause(holds, EN);
    expect(text).toMatch(/limit of open valves/i);
    expect(text).toContain("Wait before the stop");
    expect(text).toMatch(/start/i);
    expect(text).toMatch(/relay/i);
    expect(text).toMatch(/cycle/i);
    expect(text).not.toMatch(NEVER);
  });

  it("is another text than any other cause's", () => {
    const others = ["vt_setup", "vt_calls", "boiler_minimum", "restarts", "hot_water", "mixed"].map((cause) => reasonCause(reasonWith(SPLIT, { cause }), EN));
    expect(others).not.toContain(reasonCause(holds, EN));
  });

  it("says it in Polish, no raw key", () => {
    const pl = reasonCause(holds, PL);
    expect(pl).not.toBe(reasonCause(holds, EN));
    expect(pl).toMatch(/limit otwartych zaworów/i);
    expect(pl).not.toMatch(/Wait before the stop|limit of open valves/);
    expect(pl).not.toMatch(NEVER);
  });

  it("says nothing where no cause is named", () => {
    expect(reasonCause(reasonWith(SPLIT), EN)).toBe("");
    expect(reasonCause(reasonWith(SPLIT, { cause: "" }), EN)).toBe("");
  });

  it("is kept by the reading of the entity, and a cause of the wrong type is dropped", () => {
    const read = (cause: unknown) =>
      diagnosisReasons(entity("sensor.verdict", "fine", { reasons: [{ code: "frequent_starts", kind: "problem", value: 4, limit: 3, cause }] }))[0];
    expect(read("holds")?.cause).toBe("holds");
    for (const wrong of [3, null, true, ["holds"], { cause: "holds" }]) expect(read(wrong)?.cause, JSON.stringify(wrong)).toBeUndefined();
  });
});

describe("the Status tab's alarm Frequent starts names the cause `holds`", () => {
  const ALARM = "binary_sensor.alarm_frequent_starts";

  async function row(attributes: Record<string, unknown>, language = "en"): Promise<string> {
    await import("./status-view");
    const texts = (key: string) => (key ? "" : "");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; texts: unknown; updateComplete: Promise<boolean>;
    };
    element.hass = {
      language, locale: { language, time_zone: "server", time_format: "24" }, config: { time_zone: "UTC" },
      user: { is_admin: true },
      states: { [ALARM]: entity(ALARM, "on", attributes) },
    } as unknown as HomeAssistant;
    element.installation = {
      entry_id: "e", title: "Boiler", boiler: { type: "single_tank", dhw: "storage", condensing: true },
      circuits: [], signals: {}, weather: null, curve: null, short_burn_min: 10,
      entities: { alarm_frequent_starts: ALARM },
    } as unknown as Installation;
    element.texts = texts;
    document.body.append(element);
    await element.updateComplete;
    const text = ((element.shadowRoot as ShadowRoot).textContent ?? "").replace(/\s+/g, " ").trim();
    element.remove();
    return text;
  }

  it("tells the finding in the row, in English and in Polish", async () => {
    expect(await row({ cause: "holds" })).toContain(localize("en", "why.finding_holds"));
    expect(await row({ cause: "holds" }, "pl")).toContain(localize("pl", "why.finding_holds"));
    expect(localize("pl", "why.finding_holds")).not.toBe(localize("en", "why.finding_holds"));
  });

  it("names no cause from one of the wrong type, and no junk", async () => {
    for (const cause of [3, null, true, ["holds"], { c: 1 }]) {
      const text = await row({ cause });
      expect(text, JSON.stringify(cause)).not.toContain(localize("en", "why.finding_holds"));
      expect(text, JSON.stringify(cause)).not.toMatch(/NaN|undefined|\[object/);
    }
  });
});
