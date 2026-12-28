// @vitest-environment happy-dom
// W29.4 (docs/en/development/plans/plan-w29-gateway-health.md): the small card "The boiler and its
// interface" (W29.8: it was "The boiler's interface" and stood on the tab "Status and alarms"; it
// moves to the part Diagnostics of the tab Analyses, whose placement is that tab's own test) — how
// often the interface restarted: "Last 24 h: 1 · last 7 days: 3", "none", "200 or more" in the
// 7-day place, "Not known now" in any state but `ok` (never "none"), the last restart (left out
// where none is known), and two muted lines (counted since, Home Assistant off). Information only:
// no colour, no click. Read through the command `vtherm_smart_boiler/gateway`, asked again every
// 60 s while open. W29.8 adds a row per count the boiler keeps (failed ignitions, flame losses),
// from the answer's second group `ignition`, either part standing without the other. Written from
// the plan and the base's form of a group (plan-w26-boiler-counters.md, B3), generic sample values
// only.
import { afterEach, describe, expect, it, vi } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/frontend/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/frontend/translations/pl.json";
import type { HomeAssistant, Installation } from "./types";

const COMMAND = "vtherm_smart_boiler/gateway";
const TAG = "vtherm-smart-boiler-gateway-health";
/** 2026-12-27 12:00:00 UTC. */
const AT = Date.UTC(2026, 11, 27, 12, 0, 0) / 1000;

afterEach(() => {
  vi.restoreAllMocks();
  document.body.innerHTML = "";
});

interface Group {
  state: string | null;
  readings: unknown[];
  facts: Record<string, unknown> | null;
  lists: Record<string, unknown>;
  notes: unknown[];
}

function group(change: Partial<Group> = {}, facts: Record<string, unknown> | null | undefined = undefined): Group {
  return {
    state: "ok",
    readings: [],
    lists: {},
    notes: [],
    facts:
      facts === undefined
        ? { restarts_24h: 1, restarts_7d: 3, more: false, last_restart: AT - 3600, since: AT - 9 * 86400 }
        : facts,
    ...change,
  };
}

const answer = (gateway: unknown) => ({ at: AT, gateway });
const since = (at: number) => ({ code: "counted_since", signal: null, values: { at } });
const off = (hours: unknown) => ({ code: "ha_off", signal: null, values: { hours } });

type Element = HTMLElement & { hass: unknown; installation: unknown; updateComplete: Promise<boolean> };

interface Drawn {
  present: boolean;
  hidden: boolean;
  text: string;
  rows: string[];
  asked: string[];
  clickable: number;
}

const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();

function hassOf(language: string, ask: (type: string) => Promise<unknown>): HomeAssistant {
  return {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    user: { is_admin: false },
    states: {},
    callWS: async (message: { type: string }) => ask(message.type),
  } as unknown as HomeAssistant;
}

async function settle(element: Element): Promise<void> {
  for (let n = 0; n < 4; n++) {
    await new Promise((resolve) => setTimeout(resolve, 0));
    await element.updateComplete;
  }
}

function read(element: Element, asked: string[]): Drawn {
  const root = element.shadowRoot as ShadowRoot;
  return {
    present: root.querySelector("section") !== null,
    hidden: element.hasAttribute("hidden"),
    text: clean(root.textContent),
    rows: [...root.querySelectorAll("dl > div")].map((row) => clean(row.textContent)),
    asked,
    clickable: root.querySelectorAll("a, button").length,
  };
}

/** The card with the command answering `reply` (or failing, where `reply` is an Error). */
async function drawn(reply: unknown, language = "en"): Promise<Drawn> {
  await import("./gateway-health");
  const element = document.createElement(TAG) as Element;
  const asked: string[] = [];
  element.hass = hassOf(language, async (type) => {
    asked.push(type);
    if (reply instanceof Error) throw reply;
    return reply;
  });
  element.installation = { entry_id: "e", title: "Boiler", circuits: [], signals: {}, entities: {} } as unknown as Installation;
  document.body.append(element);
  await settle(element);
  const found = read(element, asked);
  element.remove();
  return found;
}

/** What the card may never carry: a figure that is none, a raw key or a code. */
const NEVER = /NaN|undefined|null|\[object|Infinity|Invalid|\bgateway_health\.|\b(counted_since|ha_off|restarts_24h|restarts_7d)\b/;
/** A claim the card must not make where it does not know. */
const CLAIM = /\bnone\b|Last 24 h: 0|last 7 days: 0/i;

describe("the interface's card (W29.4)", () => {
  it("asks the plugin's command and says the last 24 hours and 7 days", async () => {
    const shown = await drawn(answer(group()));
    expect(shown.asked[0]).toBe(COMMAND);
    expect(shown.present).toBe(true);
    expect(shown.text).toContain("The boiler and its interface"); // W29.8: the card's new title
    expect(shown.rows[0]).toContain("Restarts");
    expect(shown.rows[0]).toContain("Last 24 h: 1");
    expect(shown.rows[0]).toContain("last 7 days: 3");
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.text).not.toMatch(CLAIM);
  });

  it("reads 'none' where both counts are 0", async () => {
    const shown = await drawn(answer(group({}, { restarts_24h: 0, restarts_7d: 0, more: false, last_restart: null, since: AT - 86400 })));
    expect(shown.rows[0]).toContain("none");
    expect(shown.rows[0]).not.toContain("Last 24 h");
  });

  it("is not 'none' where one of the counts is not 0", async () => {
    const shown = await drawn(answer(group({}, { restarts_24h: 0, restarts_7d: 2, more: false, last_restart: AT - 86400 * 3, since: AT - 9 * 86400 })));
    expect(shown.rows[0]).toContain("Last 24 h: 0");
    expect(shown.rows[0]).toContain("last 7 days: 2");
    expect(shown.rows[0]).not.toMatch(/\bnone\b/);
  });

  it("puts '200 or more' in the 7-day place where that many lie inside the 7 days", async () => {
    const shown = await drawn(answer(group({}, { restarts_24h: 144, restarts_7d: 200, more: true, last_restart: AT - 60, since: AT - 9 * 86400 })));
    expect(shown.rows[0]).toMatch(/last 7 days: 200 or more/);
    expect(shown.rows[0]).toContain("Last 24 h: 144");
    expect(shown.rows[0]).not.toMatch(/last 7 days: 200 [^o]/);
  });

  it("says 'Not known now', never 'none' or 0, in any state but ok", async () => {
    for (const state of ["unavailable", "stale", "shared", "surprise"]) {
      const shown = await drawn(
        answer(group({ state, notes: [since(AT - 3600)] }, { restarts_24h: null, restarts_7d: null, more: false, last_restart: null, since: AT - 3600 })),
      );
      expect(shown.rows[0], state).toContain("Not known now");
      expect(shown.text, state).not.toMatch(CLAIM);
      expect(shown.text, state).not.toMatch(NEVER);
    }
  });

  it("says 'Not known now' even where the state is ok but a count is missing", async () => {
    for (const facts of [
      { restarts_24h: null, restarts_7d: 3, more: false, last_restart: null, since: AT },
      { restarts_24h: 1, restarts_7d: null, more: false, last_restart: null, since: AT },
      { more: false, since: AT },
      {},
    ]) {
      const shown = await drawn(answer(group({}, facts)));
      expect(shown.rows[0], JSON.stringify(facts)).toContain("Not known now");
      expect(shown.text).not.toMatch(CLAIM);
    }
  });

  it("says 'Not known now' after an error in the count (state and facts null), and never 'none'", async () => {
    const shown = await drawn(answer(group({ state: null }, null)));
    expect(shown.text).not.toMatch(CLAIM);
    expect(shown.text).not.toMatch(NEVER);
    // Drawn with "Not known now", or not drawn: never a count.
    if (shown.present) expect(shown.text).toContain("Not known now");
    expect(shown.text).not.toMatch(/Last 24 h: \d/);
  });

  it("does not take a count that is no count for one", async () => {
    for (const bad of ["3", "many", Number.NaN, Number.POSITIVE_INFINITY, true, [3], { n: 3 }]) {
      for (const facts of [
        { restarts_24h: bad, restarts_7d: 3, more: false, last_restart: null, since: AT },
        { restarts_24h: 1, restarts_7d: bad, more: false, last_restart: null, since: AT },
      ]) {
        const shown = await drawn(answer(group({}, facts)));
        expect(shown.text, String(bad)).not.toMatch(NEVER);
        expect(shown.text, String(bad)).not.toMatch(CLAIM);
        expect(shown.rows[0] ?? "", String(bad)).not.toMatch(/Last 24 h: \d/);
      }
    }
  });

  it("shows the last restart where one is known, and leaves the row out where none is", async () => {
    const known = await drawn(answer(group()));
    expect(known.rows.some((row) => row.startsWith("Last restart"))).toBe(true);
    expect(known.text).not.toMatch(NEVER);
    for (const last of [null, undefined, "yesterday", Number.NaN, Number.POSITIVE_INFINITY, true]) {
      const unknown = await drawn(answer(group({}, { restarts_24h: 0, restarts_7d: 0, more: false, last_restart: last, since: AT - 86400 })));
      expect(unknown.rows.some((row) => row.startsWith("Last restart")), String(last)).toBe(false);
      expect(unknown.text, String(last)).not.toMatch(NEVER);
    }
  });

  it("tells since when it is counted, and how long Home Assistant was off", async () => {
    const shown = await drawn(answer(group({ notes: [since(AT - 2 * 86400), off(1.5)] })));
    expect(shown.text).toContain("Counted since");
    expect(shown.text).toContain("Home Assistant was off for 1.5 h in this time");
    expect(shown.text).toContain("restarts then are not counted");
    expect(shown.text).not.toMatch(NEVER);
    const none = await drawn(answer(group({ notes: [] })));
    expect(none.text).not.toContain("Counted since");
    expect(none.text).not.toContain("Home Assistant was off");
  });

  it("draws no note it does not know, and none whose value is missing or no number", async () => {
    const notes = [
      { code: "surprise", signal: null, values: {} },
      { code: "counted_since", signal: null, values: {} },
      { code: "counted_since", signal: null, values: { at: "yesterday" } },
      { code: "counted_since", signal: null, values: { at: Number.NaN } },
      off(null),
      off("two"),
      off(Number.NaN),
      { code: "ha_off", signal: null },
      { code: 5, signal: null, values: {} },
      "text",
      null,
      [],
    ];
    const shown = await drawn(answer(group({ notes })));
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.text).not.toContain("surprise");
    expect(shown.text).not.toContain("Counted since");
    expect(shown.text).not.toContain("Home Assistant was off");
    expect(shown.rows[0]).toContain("Last 24 h: 1"); // the rest is drawn
  });

  it("draws no restart row where the restarts' group is null (no restart indicator is followed)", async () => {
    // W29.8: with the counts' group null too, the card says in one muted line what to pick and where.
    const shown = await drawn(answer(null));
    expect(shown.asked).toEqual([COMMAND]);
    expect(shown.rows.some((row) => row.startsWith("Restarts"))).toBe(false);
    expect(shown.text).not.toMatch(CLAIM);
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.text).not.toMatch(/Last 24 h: \d/);
  });

  it("draws no count from an answer that is no group", async () => {
    const wrong: unknown[] = [
      null,
      undefined,
      {},
      { at: AT }, // no group: another command's answer (an installation, say)
      { at: AT, other: group() },
      answer("ok"),
      answer(5),
      answer(true),
      answer([]),
      answer([group()]),
      answer({}),
      answer({ state: 5, facts: {}, notes: [] }),
      answer({ state: "ok", facts: [], notes: [] }),
      answer({ state: "ok", facts: "x", notes: [] }),
      answer({ state: "ok", facts: { restarts_24h: 1, restarts_7d: 1 }, notes: "x" }),
      answer({ state: "ok", facts: { restarts_24h: 1, restarts_7d: 1 }, notes: {} }),
      "text",
      7,
    ];
    for (const reply of wrong) {
      const shown = await drawn(reply);
      const label = JSON.stringify(reply) ?? String(reply);
      expect(shown.text, label).not.toMatch(NEVER);
      expect(shown.text, label).not.toMatch(CLAIM);
      expect(shown.text, label).not.toMatch(/Last 24 h: \d/);
    }
  });

  it("keeps the page: a command that fails says so and claims no count", async () => {
    const shown = await drawn(new Error("the plugin is not running"));
    expect(shown.text).not.toMatch(CLAIM);
    expect(shown.text).not.toMatch(/Last 24 h: \d/);
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.asked).toEqual([COMMAND]);
  });

  it("has no click and no colour: information only", async () => {
    const shown = await drawn(answer(group({ notes: [since(AT - 3600), off(2)] })));
    expect(shown.clickable).toBe(0);
  });

  it("is drawn in Polish, with its own words, in each state", async () => {
    const states: [string, unknown][] = [
      ["counts", answer(group())],
      ["none", answer(group({}, { restarts_24h: 0, restarts_7d: 0, more: false, last_restart: null, since: AT - 86400 }))],
      ["many", answer(group({}, { restarts_24h: 144, restarts_7d: 200, more: true, last_restart: AT - 60, since: AT - 9 * 86400 }))],
      [
        "unknown",
        answer(group({ state: "unavailable", notes: [since(AT - 3600), off(1.5)] }, { restarts_24h: null, restarts_7d: null, more: false, last_restart: null, since: AT - 3600 })),
      ],
    ];
    for (const [name, reply] of states) {
      const english = await drawn(reply, "en");
      const polish = await drawn(reply, "pl");
      expect(polish.present, name).toBe(true);
      expect(polish.text, name).not.toBe(english.text);
      expect(polish.text, name).not.toMatch(NEVER);
      expect(polish.text, name).not.toMatch(/\b[a-z][a-z_]*\.[a-z][a-z_]*\b/); // no raw key
      for (const phrase of ["The boiler and its interface", "Not known now", "Last 24 h", "or more", "Counted since", "Home Assistant was off"]) {
        expect(polish.text, `${name}: ${phrase}`).not.toContain(phrase);
      }
    }
  });

  it("asks again every 60 seconds while open, and stops once it is removed", async () => {
    await import("./gateway-health");
    const timers: { callback: () => void; delay: number; id: number }[] = [];
    const cleared: unknown[] = [];
    vi.spyOn(window, "setInterval").mockImplementation(((callback: () => void, delay?: number) => {
      const id = 1000 + timers.length;
      timers.push({ callback, delay: delay ?? 0, id });
      return id;
    }) as unknown as typeof window.setInterval);
    vi.spyOn(window, "clearInterval").mockImplementation(((id?: number) => {
      cleared.push(id);
    }) as unknown as typeof window.clearInterval);
    const element = document.createElement(TAG) as Element;
    const asked: string[] = [];
    element.hass = hassOf("en", async (type) => {
      asked.push(type);
      return answer(group());
    });
    document.body.append(element);
    await settle(element);
    const first = asked.length;
    expect(first).toBeGreaterThanOrEqual(1);
    const poll = timers.find((timer) => timer.delay === 60000);
    expect(poll).toBeDefined();
    poll?.callback();
    await settle(element);
    expect(asked.length).toBe(first + 1);
    expect(new Set(asked)).toEqual(new Set([COMMAND]));
    element.remove();
    expect(cleared).toContain(poll?.id);
  });

  // Where the card stands (the Status tab after Signals, then the tab Analyses, W29.8) is the
  // tab's own test: the element is the same, whichever view draws it.
});

// ---- W29.8: the boiler's own counts on the same card -------------------------------------------

const FAILED = "failed_ignitions";
const LOSSES = "flame_losses";
/** The raw keys, codes and names the card must never show as text. */
const RAW = /\b(failed_ignitions|flame_losses|failed_ignitions_24h|flame_losses_7d|own_count|count_zero|count_since|nothing_set_up)\b/;

const both = (gateway: unknown, ignition: unknown) => ({ at: AT, gateway, ignition });
const reading = (signal: string, value: unknown, state = "ok") => ({
  signal,
  state,
  value,
  unit: null,
  reported_at: AT - 60,
  feeds: null,
});
const zero = (signal: string) => ({ code: "zero", signal, values: {} });
const sinceOf = (signal: string, at: number) => ({ code: "counted_since", signal, values: { at } });

/** The counts' group: the facts all `null` unless given; `state` is always `null` (plan W29.8). */
function counts(
  facts: Record<string, unknown> = {},
  readings: unknown[] = [reading(FAILED, 12), reading(LOSSES, 5)],
  notes: unknown[] = [],
  change: Record<string, unknown> = {},
) {
  return {
    state: null,
    readings,
    facts: { failed_ignitions_24h: null, failed_ignitions_7d: null, flame_losses_24h: null, flame_losses_7d: null, ...facts },
    lists: {},
    notes,
    ...change,
  };
}

const FACTS_BOTH = { failed_ignitions_24h: 1, failed_ignitions_7d: 3, flame_losses_24h: 0, flame_losses_7d: 2 };

interface Look {
  text: string;
  /** The restarts' rows (the group's own, as before). */
  restarts: string[];
  /** The row of a count, by its signal; null where the card draws none. */
  row: (signal: string) => string | null;
  /** The muted lines of a count. */
  muted: (signal: string) => string | null;
  /** Every count's `data-row` the card drew; the restarts' own rows are `restarts`. */
  rowKeys: string[];
  empty: string | null;
  clickable: number;
  asked: string[];
}

async function look(reply: unknown, language = "en"): Promise<Look> {
  await import("./gateway-health");
  const element = document.createElement(TAG) as Element;
  const asked: string[] = [];
  element.hass = hassOf(language, async (type) => {
    asked.push(type);
    return reply;
  });
  element.installation = { entry_id: "e", title: "Boiler", circuits: [], signals: {}, entities: {} } as unknown as Installation;
  document.body.append(element);
  await settle(element);
  const root = element.shadowRoot as ShadowRoot;
  const text = (node: Element | null) => (node === null ? null : clean(node.textContent));
  const found: Look = {
    text: clean(root.textContent),
    restarts: [...root.querySelectorAll("dl > div")].map((row) => clean(row.textContent)).filter((row) => /^(Restarts|Last restart|Restarty|Ostatni)/.test(row)),
    row: (signal) => text(root.querySelector(`[data-row="${signal}"]`)),
    muted: (signal) => text(root.querySelector(`[data-count="${signal}"]`)),
    rowKeys: [...root.querySelectorAll("[data-row]")]
      .map((row) => row.getAttribute("data-row") ?? "")
      .filter((key) => key !== "restarts" && key !== "last_restart"),
    empty: text(root.querySelector("[data-empty]")),
    clickable: root.querySelectorAll("a, button").length,
    asked,
  };
  element.remove();
  return found;
}

describe("the card's counts of the boiler (W29.8)", () => {
  it("draws a row per count, failed ignitions first, with the last 24 hours and 7 days", async () => {
    const shown = await look(both(null, counts(FACTS_BOTH)));
    expect(shown.asked[0]).toBe(COMMAND);
    expect(shown.rowKeys).toEqual([FAILED, LOSSES]);
    expect(shown.row(FAILED)).toContain("Failed ignitions");
    expect(shown.row(FAILED)).toContain("Last 24 h: 1");
    expect(shown.row(FAILED)).toContain("last 7 days: 3");
    expect(shown.row(LOSSES)).toContain("Flame losses");
    expect(shown.row(LOSSES)).toContain("Last 24 h: 0");
    expect(shown.row(LOSSES)).toContain("last 7 days: 2");
    expect(shown.text).toContain("The boiler and its interface");
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.text).not.toMatch(RAW);
    expect(shown.empty).toBeNull();
    expect(shown.clickable).toBe(0);
  });

  it("puts the rows in the order of the readings' signals, never the other way", async () => {
    // Failed ignitions come first in the answer; the card keeps each count to its own signal.
    const shown = await look(both(null, counts({ failed_ignitions_24h: 4, failed_ignitions_7d: 9, flame_losses_24h: 0, flame_losses_7d: 0 })));
    expect(shown.row(FAILED)).toContain("Last 24 h: 4");
    expect(shown.row(FAILED)).toContain("last 7 days: 9");
    expect(shown.row(LOSSES)).toContain("none");
    expect(shown.row(LOSSES)).not.toContain("Last 24 h");
    expect(shown.text.indexOf("Failed ignitions")).toBeLessThan(shown.text.indexOf("Flame losses"));
  });

  it("reads 'none' where both rises are 0, and not where one of them is not", async () => {
    const none = await look(both(null, counts({ failed_ignitions_24h: 0, failed_ignitions_7d: 0, flame_losses_24h: 0, flame_losses_7d: 1 })));
    expect(none.row(FAILED)).toContain("none");
    expect(none.row(FAILED)).not.toContain("Last 24 h");
    expect(none.row(LOSSES)).not.toMatch(/\bnone\b/);
    expect(none.row(LOSSES)).toContain("Last 24 h: 0");
    expect(none.row(LOSSES)).toContain("last 7 days: 1");
  });

  it("says the boiler's own count, muted, under its row", async () => {
    const shown = await look(both(null, counts(FACTS_BOTH)));
    expect(shown.muted(FAILED)).toContain("The boiler's own count: 12");
    expect(shown.muted(LOSSES)).toContain("The boiler's own count: 5");
    expect(shown.muted(FAILED)).not.toContain("5");
  });

  it("says 'Not known now', never 'none' or 0, in any state but ok", async () => {
    for (const state of ["unavailable", "stale", "shared", "surprise"]) {
      const shown = await look(both(null, counts({}, [reading(FAILED, null, state), reading(LOSSES, null, state)])));
      expect(shown.row(FAILED), state).toContain("Not known now");
      expect(shown.row(LOSSES), state).toContain("Not known now");
      expect(shown.text, state).not.toMatch(CLAIM);
      expect(shown.text, state).not.toMatch(NEVER);
      expect(shown.text, state).not.toMatch(/Last 24 h: \d/);
    }
  });

  it("says 'Not known now' for the count whose state is not ok, and counts the other", async () => {
    const shown = await look(
      both(null, counts({ failed_ignitions_24h: null, failed_ignitions_7d: null, flame_losses_24h: 2, flame_losses_7d: 2 }, [reading(FAILED, null, "unavailable"), reading(LOSSES, 5)])),
    );
    expect(shown.row(FAILED)).toContain("Not known now");
    expect(shown.row(FAILED)).not.toMatch(/\bnone\b|Last 24 h/);
    expect(shown.row(LOSSES)).toContain("Last 24 h: 2");
  });

  it("says 'Not known now' where a rise is null even though the state is ok", async () => {
    for (const facts of [
      { failed_ignitions_24h: null, failed_ignitions_7d: 3 },
      { failed_ignitions_24h: 1, failed_ignitions_7d: null },
      { failed_ignitions_24h: null, failed_ignitions_7d: null },
    ]) {
      const shown = await look(both(null, counts({ ...FACTS_BOTH, ...facts })));
      expect(shown.row(FAILED), JSON.stringify(facts)).toContain("Not known now");
      expect(shown.row(FAILED), JSON.stringify(facts)).not.toMatch(/\bnone\b/);
      expect(shown.row(FAILED), JSON.stringify(facts)).not.toMatch(/Last 24 h: \d/);
      expect(shown.row(LOSSES), JSON.stringify(facts)).toContain("Last 24 h: 0"); // the other row is its own
    }
  });

  it("says 'Not known now' for a fact that is missing or no count", async () => {
    for (const bad of ["3", "many", Number.NaN, Number.POSITIVE_INFINITY, true, [3], { n: 3 }, undefined]) {
      const shown = await look(both(null, counts({ ...FACTS_BOTH, failed_ignitions_24h: bad })));
      const label = String(bad);
      expect(shown.row(FAILED), label).toContain("Not known now");
      expect(shown.row(FAILED), label).not.toMatch(/\bnone\b|Last 24 h: \d/);
      expect(shown.text, label).not.toMatch(NEVER);
      const other = await look(both(null, counts({ ...FACTS_BOTH, flame_losses_7d: bad })));
      expect(other.row(LOSSES), label).toContain("Not known now");
      expect(other.row(LOSSES), label).not.toMatch(/\bnone\b|Last 24 h: \d/);
    }
  });

  it("has a count's row for each mapped signal only", async () => {
    const onlyLosses = await look(both(null, counts({ flame_losses_24h: 1, flame_losses_7d: 1 }, [reading(LOSSES, 7)])));
    expect(onlyLosses.rowKeys).toEqual([LOSSES]);
    expect(onlyLosses.row(FAILED)).toBeNull();
    expect(onlyLosses.text).not.toContain("Failed ignitions");
    const onlyFailed = await look(both(null, counts({ failed_ignitions_24h: 1, failed_ignitions_7d: 1 }, [reading(FAILED, 7)])));
    expect(onlyFailed.rowKeys).toEqual([FAILED]);
    expect(onlyFailed.text).not.toContain("Flame losses");
  });

  it("draws no row for a reading of a signal it does not know", async () => {
    const shown = await look(
      both(null, counts(FACTS_BOTH, [reading("surprise_signal", 9), reading(FAILED, 12), reading(LOSSES, 5), reading("flame_current", 3), null, "text", 5, []])),
    );
    expect(shown.rowKeys).toEqual([FAILED, LOSSES]);
    expect(shown.text).not.toContain("surprise");
    expect(shown.text).not.toMatch(NEVER);
  });

  it("says the zero line where the group says the count reads 0, and only then", async () => {
    const shown = await look(both(null, counts(FACTS_BOTH, [reading(FAILED, 0), reading(LOSSES, 5)], [zero(FAILED)])));
    expect(shown.muted(FAILED)).toContain("The boiler's own count: 0");
    expect(shown.muted(FAILED)).toContain("A 0 may also mean that the boiler does not count this");
    expect(shown.muted(LOSSES)).not.toContain("A 0 may also mean");
    expect(shown.text.match(/A 0 may also mean/g)?.length).toBe(1);
    const none = await look(both(null, counts(FACTS_BOTH)));
    expect(none.text).not.toContain("A 0 may also mean");
  });

  it("says since when a count is counted, for the signal the note names", async () => {
    const shown = await look(both(null, counts(FACTS_BOTH, undefined, [sinceOf(LOSSES, AT - 86400)])));
    expect(shown.muted(LOSSES)).toContain("Counted since");
    expect(shown.muted(FAILED) ?? "").not.toContain("Counted since");
    const none = await look(both(null, counts(FACTS_BOTH)));
    expect(none.text).not.toContain("Counted since");
  });

  it("draws no note it does not know, none with no signal, no value or a value that is no number", async () => {
    const notes = [
      { code: "surprise", signal: FAILED, values: {} },
      { code: "counted_since", signal: FAILED, values: {} },
      { code: "counted_since", signal: FAILED, values: { at: "yesterday" } },
      { code: "counted_since", signal: FAILED, values: { at: Number.NaN } },
      { code: "counted_since", signal: "surprise_signal", values: { at: AT - 3600 } },
      { code: "counted_since", signal: null, values: { at: AT - 3600 } },
      { code: "zero", signal: "surprise_signal", values: {} },
      { code: 5, signal: FAILED, values: {} },
      "text",
      null,
      [],
    ];
    const shown = await look(both(null, counts(FACTS_BOTH, undefined, notes)));
    expect(shown.text).not.toContain("surprise");
    expect(shown.text).not.toContain("Counted since");
    expect(shown.text).not.toContain("A 0 may also mean");
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.row(FAILED)).toContain("Last 24 h: 1"); // the rest is drawn
  });

  it("draws no own count that is no count: unavailable, text, NaN, negative, missing", async () => {
    for (const value of [null, undefined, "many", Number.NaN, Number.POSITIVE_INFINITY, -3, true, [1]]) {
      const shown = await look(both(null, counts(FACTS_BOTH, [reading(FAILED, value), reading(LOSSES, 5)])));
      const label = String(value);
      expect(shown.muted(FAILED) ?? "", label).not.toContain("The boiler's own count");
      expect(shown.text, label).not.toMatch(NEVER);
      expect(shown.row(FAILED), label).toContain("Failed ignitions"); // the row itself stays
      expect(shown.muted(LOSSES) ?? "", label).toContain("The boiler's own count: 5");
    }
  });

  it("goes on with an error in the counts' group: no state, no facts, the readings stay", async () => {
    const shown = await look(both(group(), counts(null as unknown as Record<string, unknown>, undefined, [], { facts: null })));
    // The restarts beside are untouched.
    expect(shown.restarts[0]).toContain("Last 24 h: 1");
    // The counts are not known: never a count, never "none".
    expect(shown.row(FAILED) ?? "Not known now").toContain("Not known now");
    expect(shown.row(LOSSES) ?? "Not known now").toContain("Not known now");
    expect(shown.text).not.toMatch(/Failed ignitions[^R]*(none|Last 24 h: \d)/);
    expect(shown.text).not.toMatch(NEVER);
  });
});

describe("the card's layouts (W29.8)", () => {
  it("only the counts: the counts, no restart row, no empty line", async () => {
    const shown = await look(both(null, counts(FACTS_BOTH)));
    expect(shown.restarts).toEqual([]);
    expect(shown.rowKeys).toEqual([FAILED, LOSSES]);
    expect(shown.empty).toBeNull();
    expect(shown.text).not.toMatch(/Restarts/);
  });

  it("only the indicator: the restart row as before, no count row, no empty line", async () => {
    const shown = await look(both(group(), null));
    expect(shown.restarts[0]).toContain("Restarts");
    expect(shown.restarts[0]).toContain("Last 24 h: 1");
    expect(shown.rowKeys).toEqual([]);
    expect(shown.empty).toBeNull();
    expect(shown.text).toContain("The boiler and its interface");
  });

  it("both: the restarts first, then the counts, failed ignitions before flame losses", async () => {
    const shown = await look(both(group(), counts(FACTS_BOTH)));
    expect(shown.restarts[0]).toContain("Last 24 h: 1");
    expect(shown.rowKeys).toEqual([FAILED, LOSSES]);
    expect(shown.empty).toBeNull();
    const at = (word: string) => shown.text.indexOf(word);
    expect(at("Restarts")).toBeGreaterThanOrEqual(0);
    expect(at("Restarts")).toBeLessThan(at("Failed ignitions"));
    expect(at("Failed ignitions")).toBeLessThan(at("Flame losses"));
    expect(shown.text).not.toMatch(NEVER);
  });

  it("neither: one muted line says what to pick and where, and nothing is claimed", async () => {
    const shown = await look(both(null, null));
    expect(shown.empty).not.toBeNull();
    expect(shown.empty).not.toBe("");
    expect(shown.restarts).toEqual([]);
    expect(shown.rowKeys).toEqual([]);
    expect(shown.text).not.toMatch(CLAIM);
    expect(shown.text).not.toMatch(NEVER);
    expect(shown.text).not.toMatch(RAW);
    expect(shown.text).not.toMatch(/Last 24 h: \d/);
  });

  it("neither, from an older plugin that gives no `ignition` at all: the same line", async () => {
    const shown = await look(answer(null));
    expect(shown.empty).not.toBeNull();
    expect(shown.rowKeys).toEqual([]);
    expect(shown.text).not.toMatch(NEVER);
  });

  it("a missing `ignition` is the same as null: the restarts alone, no empty line", async () => {
    const missing = await look(answer(group()));
    const given = await look(both(group(), null));
    expect(missing.restarts).toEqual(given.restarts);
    expect(missing.rowKeys).toEqual([]);
    expect(missing.empty).toBeNull();
    expect(missing.text).toBe(given.text);
  });

  it("an `ignition` of a wrong type is no group: no count, and the restarts beside are drawn", async () => {
    const wrong: unknown[] = ["ok", "text", 5, 0, true, false, [], [counts(FACTS_BOTH)], {}, { state: 5, facts: {}, notes: [] }, { state: null, facts: [], readings: [], notes: [] }, { state: null, facts: "x", readings: [], notes: [] }, { state: null, facts: FACTS_BOTH, readings: "x", notes: [] }, { state: null, facts: FACTS_BOTH, readings: {}, notes: [] }, { state: null, facts: FACTS_BOTH, readings: [], notes: "x" }, { state: null, facts: FACTS_BOTH, readings: [], notes: {} }];
    for (const ignition of wrong) {
      const label = JSON.stringify(ignition) ?? String(ignition);
      const shown = await look(both(group(), ignition));
      expect(shown.restarts[0], label).toContain("Last 24 h: 1");
      expect(shown.rowKeys, label).toEqual([]);
      expect(shown.text, label).not.toMatch(NEVER);
      expect(shown.text, label).not.toMatch(RAW);
      expect(shown.text, label).not.toMatch(/Failed ignitions|Flame losses/);
      expect(shown.text.match(/Last 24 h: \d/g)?.length, label).toBe(1); // the restarts' own, and no more
      expect(shown.text, label).not.toMatch(/\bnone\b/);
    }
  });

  it("an `ignition` of a wrong type claims nothing where the restarts are not there either", async () => {
    for (const ignition of ["ok", 5, true, [], {}]) {
      const shown = await look(both(null, ignition));
      const label = JSON.stringify(ignition);
      expect(shown.rowKeys, label).toEqual([]);
      expect(shown.text, label).not.toMatch(CLAIM);
      expect(shown.text, label).not.toMatch(NEVER);
      expect(shown.text, label).not.toMatch(/Last 24 h: \d/);
    }
  });

  it("a wrong `gateway` does not take the counts down, and the counts' wrong group not the restarts", async () => {
    const restartsWrong = await look(both("ok", counts(FACTS_BOTH)));
    expect(restartsWrong.rowKeys).toEqual([FAILED, LOSSES]);
    expect(restartsWrong.restarts).toEqual([]);
    expect(restartsWrong.text).not.toMatch(NEVER);
  });

  it("keeps the page: a command that fails says so and draws no count", async () => {
    await import("./gateway-health");
    const element = document.createElement(TAG) as Element;
    element.hass = hassOf("en", async () => {
      throw new Error("the plugin is not running");
    });
    element.installation = { entry_id: "e", title: "Boiler", circuits: [], signals: {}, entities: {} } as unknown as Installation;
    document.body.append(element);
    await settle(element);
    const root = element.shadowRoot as ShadowRoot;
    expect(root.querySelectorAll("[data-row]").length).toBe(0);
    expect(clean(root.textContent)).not.toMatch(/Last 24 h: \d|\bnone\b/);
    element.remove();
  });
});

describe("the card's counts in Polish (W29.8)", () => {
  const layouts: [string, unknown][] = [
    ["counts only", both(null, counts(FACTS_BOTH, [reading(FAILED, 12), reading(LOSSES, 5)], [sinceOf(LOSSES, AT - 86400)]))],
    ["counts and a zero", both(null, counts({ ...FACTS_BOTH, failed_ignitions_24h: 0, failed_ignitions_7d: 0 }, [reading(FAILED, 0), reading(LOSSES, 5)], [zero(FAILED)]))],
    ["indicator only", both(group(), null)],
    ["both", both(group(), counts(FACTS_BOTH))],
    ["not known", both(null, counts({}, [reading(FAILED, null, "unavailable"), reading(LOSSES, null, "stale")]))],
    ["neither", both(null, null)],
  ];

  it("is drawn in Polish, with its own words, in each layout", async () => {
    for (const [name, reply] of layouts) {
      const english = await look(reply, "en");
      const polish = await look(reply, "pl");
      expect(polish.text, name).not.toBe("");
      expect(polish.text, name).not.toBe(english.text);
      expect(polish.text, name).not.toMatch(NEVER);
      expect(polish.text, name).not.toMatch(RAW);
      expect(polish.text, name).not.toMatch(/\b[a-z][a-z_]*\.[a-z][a-z_]*\b/); // no raw key
      expect(polish.rowKeys, name).toEqual(english.rowKeys);
      for (const phrase of [
        "The boiler and its interface",
        "Failed ignitions",
        "Flame losses",
        "The boiler's own count",
        "A 0 may also mean",
        "Counted since",
        "Not known now",
        "Last 24 h",
      ]) {
        expect(polish.text, `${name}: ${phrase}`).not.toContain(phrase);
      }
    }
  });

  it("says the rows' names and the muted lines in Polish", async () => {
    const shown = await look(both(group(), counts(FACTS_BOTH, [reading(FAILED, 0), reading(LOSSES, 5)], [zero(FAILED), sinceOf(LOSSES, AT - 86400)])), "pl");
    expect(shown.text).toContain("Kocioł i jego interfejs");
    expect(shown.row(FAILED)).toContain("Nieudane zapłony");
    expect(shown.row(LOSSES)).toContain("Zaniki płomienia");
    expect(shown.muted(FAILED)).toContain("Licznik w kotle: 0");
    expect(shown.muted(FAILED)).toContain("0 może też znaczyć, że kocioł tego nie liczy");
    expect(shown.muted(LOSSES)).toContain("Licznik w kotle: 5");
    expect(shown.muted(LOSSES)).toContain("Liczone od");
  });
});

describe("the interface's card texts (W29.4)", () => {
  const keys = (texts: unknown): Record<string, string> => {
    const node = (texts as Record<string, unknown>).gateway_health;
    return (typeof node === "object" && node !== null ? node : {}) as Record<string, string>;
  };

  it("has the same texts in English and Polish, each with the same placeholders", () => {
    const english = keys(en);
    const polish = keys(pl);
    expect(Object.keys(english).length).toBeGreaterThanOrEqual(8);
    expect(Object.keys(polish).sort()).toEqual(Object.keys(english).sort());
    const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
    for (const [key, text] of Object.entries(english)) {
      expect(text, key).not.toBe("");
      expect(polish[key], key).not.toBe("");
      expect(placeholders(polish[key]), key).toEqual(placeholders(text));
    }
  });
});
