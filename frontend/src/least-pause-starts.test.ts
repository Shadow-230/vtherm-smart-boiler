// @vitest-environment happy-dom
// W4 (docs/en/development/plans/plan-w61-enough-flow.md, R15, R17; the contract
// research/2026-12-31-plan-w61/contract-pause.md, B): frequent starts — the split by trigger has a
// new key `pause` (the starts right after the least pause ended; an older plugin's split without
// it: 0, and a split put together by hand may leave it out), its words in "by trigger" beside the
// interface restart's and the limit's, and the cause `pauses` with its finding and its advice: the
// boiler starts again as soon as the pause is over, so VT calls almost without a break; a longer
// pause saves more starts; the thresholds and the activation delay of VT's central boiler are worth
// a look. Written from the plan and the contract, not from the code.
import { describe, expect, it } from "vitest";
import { localize } from "./localize";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { diagnosisReasons, reasonCause, reasonFigures, type ReasonFormat, type ReasonInfo } from "./status";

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

const ZERO = { call: 0, restart: 0, hot_water: 0, interface_restart: 0, hold: 0, pause: 0, unknown: 0, short_calls: 0 };
const SPLIT = { call: 41, restart: 9, hot_water: 4, interface_restart: 0, hold: 0, pause: 0, unknown: 2, short_calls: 30 };
const reasonWith = (triggers: unknown, extra: Record<string, unknown> = {}): ReasonInfo =>
  ({ code: "frequent_starts", kind: "problem", value: 4.2, limit: 3, triggers, ...extra }) as unknown as ReasonInfo;

const NEVER = /NaN|undefined|null|\[object|Infinity|\bchecks\.[a-z_]+|\bwhy\.[a-z_]+|\{\w+\}/;

describe("the split by trigger: the entity's `pause`", () => {
  const read = (split: unknown) =>
    diagnosisReasons(entity("sensor.verdict", "worth_a_look", { reasons: [{ code: "frequent_starts", kind: "problem", value: 4, limit: 3, triggers: split }] }))[0];

  it("keeps the starts after the least pause", () => {
    expect(read({ ...SPLIT, pause: 6 })?.triggers).toEqual({ ...SPLIT, pause: 6 });
    expect(read({ ...SPLIT, pause: 0 })?.triggers?.pause).toBe(0);
  });

  it("keeps the pause's starts beside the limit's and the interface's, each its own count", () => {
    const triggers = read({ ...SPLIT, interface_restart: 2, hold: 3, pause: 5 })?.triggers;
    expect(triggers).toEqual({ ...SPLIT, interface_restart: 2, hold: 3, pause: 5 });
  });

  it("reads an older plugin's split, with no `pause`, as none counted and keeps the rest", () => {
    const { pause: _pause, ...older } = SPLIT;
    expect(read(older)?.triggers).toEqual({ ...older, pause: 0 });
    const { hold: _hold, pause: _none, ...oldest } = SPLIT;
    expect(read(oldest)?.triggers).toEqual({ ...oldest, hold: 0, pause: 0 });
  });

  it("reads a `pause` of the wrong type or below 0 as none counted, and keeps the rest of the split", () => {
    for (const wrong of [null, "3", "abc", "", Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, -1, true, false, [3], { n: 3 }]) {
      const triggers = read({ ...SPLIT, pause: wrong })?.triggers;
      expect(triggers, JSON.stringify(wrong)).toEqual({ ...SPLIT, pause: 0 });
    }
  });

  it("drops the whole split where another count is wrong, whatever `pause` is", () => {
    expect(read({ ...SPLIT, pause: 3, call: "many" })?.triggers).toBeUndefined();
    expect(read({ ...SPLIT, pause: 3, unknown: -1 })?.triggers).toBeUndefined();
    expect(read({ ...SPLIT, pause: 3, short_calls: null })?.triggers).toBeUndefined();
  });

  it("reads a split that is no object as none", () => {
    for (const wrong of [null, "x", 3, [], true]) expect(read(wrong)?.triggers, JSON.stringify(wrong)).toBeUndefined();
  });

  it("does not read the pause's count as the limit's, nor the limit's as the pause's", () => {
    expect(read({ ...SPLIT, hold: 7 })?.triggers).toMatchObject({ hold: 7, pause: 0 });
    expect(read({ ...SPLIT, pause: 7 })?.triggers).toMatchObject({ hold: 0, pause: 7 });
  });
});

describe("the split by trigger: its words", () => {
  it("names the starts after the least pause where one was counted", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, pause: 5 }), EN);
    expect(line).toBe("VT called 41 · lit again 9 · after hot water 4 · after the least pause 5 · not told 2");
    expect(line).not.toMatch(NEVER);
  });

  it("names nothing of it where none was counted: the split reads as before", () => {
    expect(reasonFigures(reasonWith(SPLIT), EN)).toEqual(["VT called 41 · lit again 9 · after hot water 4 · not told 2"]);
  });

  it("names the interface restart and the pause where both were counted", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, interface_restart: 2, pause: 5 }), EN);
    expect(line).toBe(
      "VT called 41 · lit again 9 · after hot water 4 · after the boiler's interface restarted 2 · after the least pause 5 · not told 2",
    );
  });

  it("names the limit and the pause where both were counted", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, hold: 3, pause: 5 }), EN);
    expect(line).toBe(
      "VT called 41 · lit again 9 · after hot water 4 · after the limit of open valves let go 3 · after the least pause 5 · not told 2",
    );
  });

  it("names all three where all were counted", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, interface_restart: 1, hold: 3, pause: 5 }), EN);
    expect(line).toBe(
      "VT called 41 · lit again 9 · after hot water 4 · after the boiler's interface restarted 1 · after the limit of open valves let go 3 · after the least pause 5 · not told 2",
    );
  });

  it("tells a split whose only start is one after the pause: the pause alone makes it worth telling", () => {
    const [line] = reasonFigures(reasonWith({ ...ZERO, pause: 1 }), EN);
    expect(line).toBe("VT called 0 · lit again 0 · after hot water 0 · after the least pause 1 · not told 0");
  });

  it("tells nothing for a split of zeros", () => {
    expect(reasonFigures(reasonWith(ZERO, { cause: undefined }), EN)).toEqual([]);
  });

  it("tells a split put together by hand without `pause` as before, no crash, no junk", () => {
    const { pause: _pause, ...older } = SPLIT;
    expect(reasonFigures(reasonWith(older), EN)).toEqual(["VT called 41 · lit again 9 · after hot water 4 · not told 2"]);
    const { hold: _hold, ...oldest } = older;
    expect(reasonFigures(reasonWith(oldest), EN)).toEqual(["VT called 41 · lit again 9 · after hot water 4 · not told 2"]);
    for (const wrong of ["3", null, Number.NaN, -1, [3], Number.POSITIVE_INFINITY, true]) {
      const text = reasonFigures(reasonWith({ ...SPLIT, pause: wrong }), EN).join(" ");
      expect(text, JSON.stringify(wrong)).not.toMatch(NEVER);
      expect(text, JSON.stringify(wrong)).not.toMatch(/least pause/);
    }
  });

  it("keeps the days it spans beside the split", () => {
    const [line] = reasonFigures(reasonWith({ ...SPLIT, pause: 5 }, { triggers_days: 8 }), EN);
    expect(line).toContain("days: 8");
    expect(line).toContain("after the least pause 5");
  });

  it("tells it in Polish, the same figures and no raw key, in each combination", () => {
    for (const extra of [{}, { interface_restart: 1 }, { hold: 3 }, { interface_restart: 1, hold: 3 }]) {
      const split = { ...SPLIT, ...extra, pause: 5 };
      const [pl] = reasonFigures(reasonWith(split), PL);
      const [en] = reasonFigures(reasonWith(split), EN);
      expect(pl, JSON.stringify(extra)).not.toBe(en);
      expect(pl, JSON.stringify(extra)).not.toMatch(/least pause/);
      expect(pl, JSON.stringify(extra)).toMatch(/najkrótszej przerwie/);
      expect(pl, JSON.stringify(extra)).toMatch(/\b5\b/);
      expect(pl, JSON.stringify(extra)).not.toMatch(NEVER);
    }
  });
});

describe("the cause `pauses`: the boiler starting again as soon as the least pause is over", () => {
  const pauses = reasonWith({ ...SPLIT, pause: 30 }, { cause: "pauses" });

  it("names the cause and what to look at: a longer pause, the thresholds and the activation delay of VT's central boiler", () => {
    const text = reasonCause(pauses, EN);
    expect(text).toMatch(/least pause/i);
    expect(text).toMatch(/as soon as/i);
    expect(text).toMatch(/longer pause/i);
    expect(text).toMatch(/threshold/i);
    expect(text).toMatch(/activation delay/i);
    expect(text).toMatch(/VT's central boiler/);
    expect(text).not.toMatch(NEVER);
  });

  it("is another text than any other cause's", () => {
    const others = ["vt_setup", "vt_calls", "boiler_minimum", "restarts", "hot_water", "holds", "mixed"].map((cause) => reasonCause(reasonWith(SPLIT, { cause }), EN));
    expect(others).not.toContain(reasonCause(pauses, EN));
  });

  it("says it in Polish, no raw key", () => {
    const pl = reasonCause(pauses, PL);
    expect(pl).not.toBe(reasonCause(pauses, EN));
    expect(pl).toMatch(/przerw/i);
    expect(pl).not.toMatch(/least pause|activation delay/);
    expect(pl).not.toMatch(NEVER);
  });

  it("says nothing where no cause is named", () => {
    expect(reasonCause(reasonWith(SPLIT), EN)).toBe("");
    expect(reasonCause(reasonWith(SPLIT, { cause: "" }), EN)).toBe("");
  });

  it("is kept by the reading of the entity, and a cause of the wrong type is dropped", () => {
    const read = (cause: unknown) =>
      diagnosisReasons(entity("sensor.verdict", "fine", { reasons: [{ code: "frequent_starts", kind: "problem", value: 4, limit: 3, cause }] }))[0];
    expect(read("pauses")?.cause).toBe("pauses");
    for (const wrong of [3, null, true, ["pauses"], { cause: "pauses" }]) expect(read(wrong)?.cause, JSON.stringify(wrong)).toBeUndefined();
  });

  it("does not take the limit's cause for the pause's", () => {
    const holds = reasonCause(reasonWith({ ...SPLIT, hold: 30 }, { cause: "holds" }), EN);
    expect(holds).not.toBe(reasonCause(pauses, EN));
    expect(holds).toMatch(/limit of open valves/i);
    expect(reasonCause(pauses, EN)).not.toMatch(/Wait before the stop/);
  });
});

describe("the words of the split in the page's texts", () => {
  it("has the pause's words in English and Polish, told differently, with no placeholder left", () => {
    for (const key of ["why.finding_pauses", "why.advice_pauses", "why.by_pause", "why.trigger_pause"]) {
      const en = localize("en", key);
      const pl = localize("pl", key);
      expect(en, key).not.toBe(key);
      expect(pl, key).not.toBe(key);
      expect(pl, key).not.toBe(en);
      expect(en, key).not.toMatch(/\{\w+\}/);
      expect(pl, key).not.toMatch(/\{\w+\}/);
    }
  });
});

describe("the Status tab's alarm Frequent starts names the cause `pauses`", () => {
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
    expect(await row({ cause: "pauses" })).toContain(localize("en", "why.finding_pauses"));
    expect(await row({ cause: "pauses" }, "pl")).toContain(localize("pl", "why.finding_pauses"));
    expect(localize("pl", "why.finding_pauses")).not.toBe(localize("en", "why.finding_pauses"));
  });

  it("names no cause from one of the wrong type, and no junk", async () => {
    for (const cause of [3, null, true, ["pauses"], { c: 1 }]) {
      const text = await row({ cause });
      expect(text, JSON.stringify(cause)).not.toContain(localize("en", "why.finding_pauses"));
      expect(text, JSON.stringify(cause)).not.toMatch(/NaN|undefined|\[object/);
    }
  });
});
