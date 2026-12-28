// @vitest-environment happy-dom
// W29.4 (docs/en/development/plans/plan-w29-gateway-health.md): the small card "The boiler's
// interface" on the tab "Status and alarms", right after Signals — how often the interface
// restarted: "Last 24 h: 1 · last 7 days: 3", "none", "200 or more" in the 7-day place, "Not known
// now" in any state but `ok` (never "none"), the last restart (left out where none is known), and
// two muted lines (counted since, Home Assistant off). Information only: no colour, no click. Not
// drawn where the group is `null`. Read through the command `vtherm_smart_boiler/gateway`, asked
// again every 60 s while open. Written from the plan and the base's form of a group
// (plan-w26-boiler-counters.md, B3), generic sample values only.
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
    expect(shown.text).toContain("The boiler's interface");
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

  it("draws nothing where the group is null (no restart indicator is followed)", async () => {
    const shown = await drawn(answer(null));
    expect(shown.asked).toEqual([COMMAND]);
    expect(shown.present).toBe(false);
    expect(shown.hidden).toBe(true);
    expect(shown.text).toBe("");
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
      for (const phrase of ["The boiler's interface", "Not known now", "Last 24 h", "or more", "Counted since", "Home Assistant was off"]) {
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

  it("is drawn by the Status tab right after Signals, and asks the command once", async () => {
    await import("./status-view");
    const status = document.createElement("vtherm-smart-boiler-status") as Element & { texts: unknown };
    const asked: string[] = [];
    const control = "sensor.control_state";
    const problems = "sensor.signal_problems";
    const states = Object.fromEntries(
      [control, problems].map((id) => [id, { entity_id: id, state: "idle", attributes: {}, last_changed: "", last_updated: "" }]),
    );
    status.hass = {
      ...hassOf("en", async (type) => {
        asked.push(type);
        return answer(group());
      }),
      states,
    };
    status.installation = {
      entry_id: "e", title: "Boiler",
      boiler: { type: "single_tank", dhw: "storage", condensing: true },
      circuits: [], signals: {}, weather: null, curve: null, short_burn_min: 10,
      entities: { control_state: control, signal_problems: problems },
    } as unknown as Installation;
    status.texts = null;
    document.body.append(status);
    await status.updateComplete;
    await new Promise((resolve) => setTimeout(resolve, 0));
    const root = status.shadowRoot as ShadowRoot;
    const grid = root.querySelector(".grid") as HTMLElement;
    const children = [...grid.children];
    const index = children.findIndex((child) => child.localName === TAG);
    expect(index).toBeGreaterThan(0);
    const before = children[index - 1];
    expect(clean(before.textContent)).toMatch(/signal/i); // the card just before is Signals
    expect(asked.filter((type) => type === COMMAND).length).toBeGreaterThanOrEqual(1);
    status.remove();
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
