// @vitest-environment happy-dom
// The Analyses tab rebuilt (docs/en/development/plans/plan-w63-analyses-tab.md): three sub-tabs,
// the burner's starts as bars by day and by hour, the energy signature saying its result first.
// Written from the plan, with generic sample figures; the element is mounted in happy-dom and
// read through its shadow root. happy-dom lays nothing out: the browser tests measure.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { sectionChoice } from "./analyses-sections";
import { SmartBoilerAnalyses } from "./analyses-view";
import { dayLabel } from "./journal";
import { shortDayLabel } from "./timeline";
import type { ConnectionEvents, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const TAG = "vtherm-smart-boiler-analyses";
const GATEWAY_TAG = "vtherm-smart-boiler-gateway-health";
const DAY_S = 86400;
/** Saturday 2026-12-05, 10:00 UTC: "today" of these tests, Home Assistant's zone UTC. */
const NOW = Date.UTC(2026, 11, 5, 10);
const TODAY_S = Date.UTC(2026, 11, 5) / 1000;
const LOST = { type: "result", success: false, error: { code: 3, message: "Connection lost" } };
const INCOMPLETE = "the answer is incomplete: the page and the plugin may be of different versions; reload the page";

type Element = HTMLElement & {
  hass: unknown;
  installation: unknown;
  updateComplete: Promise<boolean>;
  fetchDays(): Promise<void>;
  requestUpdate(): void;
};

// ------------------------------------------------------------------------ the browser's width

/** A ResizeObserver the test drives: it keeps what it observes and calls back on `fire`. */
class FakeObserver {
  static all: FakeObserver[] = [];
  observed = new Set<globalThis.Element>();
  disconnected = false;

  constructor(private readonly callback: (entries: unknown[], observer: unknown) => void) {
    FakeObserver.all.push(this);
  }

  observe(target: globalThis.Element): void {
    this.observed.add(target);
  }

  unobserve(target: globalThis.Element): void {
    this.observed.delete(target);
  }

  disconnect(): void {
    this.observed.clear();
    this.disconnected = true;
  }

  fire(target: globalThis.Element, width: number): void {
    this.callback([{ target, contentRect: { width, height: 300 } }], this);
  }
}

beforeEach(() => {
  FakeObserver.all = [];
  vi.stubGlobal("ResizeObserver", FakeObserver);
  vi.spyOn(Date, "now").mockReturnValue(NOW);
  sectionChoice.section = "burner";
});

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  followUnit(undefined);
  sectionChoice.section = "burner";
});

// ---------------------------------------------------------------------------------- sample data

/** The summary of the day `k` days before today: whole, 3 starts, outdoors 4.5, no hour with a start. */
function summary(k: number, change: Record<string, unknown> = {}): Record<string, unknown> {
  const start = TODAY_S - k * DAY_S;
  return {
    start,
    end: start + DAY_S,
    starts: 3,
    observed_s: DAY_S,
    outdoor_mean: 4.5,
    unseen_hours: [],
    hourly_starts: Array<number>(24).fill(0),
    gas_key: "",
    ...change,
  };
}

const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
const daysFor = (ks: number[], change: (k: number) => Record<string, unknown> = () => ({})) => ks.map((k) => summary(k, change(k)));
const hoursWith = (by: Record<number, number>) => Array.from({ length: 24 }, (_, h) => by[h] ?? 0);
const labelOf = (k: number, language = "en") => dayLabel(TODAY_S * 1000 - k * DAY_S * 1000, language, "UTC");
const dateOf = (k: number) => new Date(Date.UTC(2026, 11, 5 - k)).toISOString().slice(0, 10);

const COMPARED = {
  outdoor: 1,
  observing: 10,
  control: 8.5,
  change: -0.15,
  observing_low: 9,
  observing_high: 11,
  control_low: 8,
  control_high: 9,
  change_low: -0.27,
  change_high: -0.03,
  shown: true,
};

const fitOf = (slope: number, days: number, low = -6, high = 8) => ({
  line: { slope, intercept: 12, low, high, days, r_squared: 0.9, balance: 15 },
  reason: null,
  days,
  spread_k: high - low,
});
const lacking = (reason: string | null, change: Record<string, unknown> = {}) => ({ line: null, reason, days: 3, spread_k: 4.5, ...change });

const DOTS = [
  { start: TODAY_S - 20 * DAY_S, outdoor: -4, gas: 14.8, controlled: false, fitted: true },
  { start: TODAY_S - 15 * DAY_S, outdoor: 6, gas: 4.1, controlled: false, fitted: true },
  { start: TODAY_S - 9 * DAY_S, outdoor: -1, gas: 11.2, controlled: true, fitted: true },
  { start: TODAY_S - 3 * DAY_S, outdoor: 9, gas: 2.4, controlled: true, fitted: false },
];

function signatureOf(change: Record<string, unknown> = {}) {
  return {
    days: DOTS,
    observing: fitOf(-0.8, 8),
    control: fitOf(-0.6, 9),
    comparison: COMPARED,
    min_days: 7,
    min_spread_k: 8,
    left_out: 0,
    ...change,
  };
}

function answerOf(days: unknown, change: Record<string, unknown> = {}) {
  return {
    days,
    signature: signatureOf(),
    gas_unit: "m³",
    gas_source: "meter",
    gas_rates_offered: false,
    ...change,
  };
}

/** A calendar of 28 whole days. */
const FULL = () => answerOf(daysFor(range(1, 28)));

function installationOf(signals: Record<string, string> = { flame: "binary_sensor.flame", outdoor: "sensor.outdoor" }, weather: string | null = null) {
  return { entry_id: "e", title: "Boiler", circuits: [], signals, weather, entities: {}, boiler: { type: null, dhw: "none", condensing: true } } as unknown as Installation;
}

// ---------------------------------------------------------------------------------- the harness

interface Mounted {
  element: Element;
  root: ShadowRoot;
  hass: HomeAssistant;
  installation: Installation;
  asked: string[];
}

interface Options {
  language?: string;
  zone?: string;
  installation?: Installation;
  connection?: ConnectionEvents;
  unit?: "°C" | "°F";
  profileZone?: "local" | "server";
}

async function settle(element: Element): Promise<void> {
  for (let n = 0; n < 4; n++) {
    await new Promise((resolve) => setTimeout(resolve, 0));
    await element.updateComplete;
  }
}

/** The tab with the plugin answering the days with what `reply` gives (a rejection when it throws). */
async function mount(reply: () => unknown, options: Options = {}): Promise<Mounted> {
  const language = options.language ?? "en";
  const asked: string[] = [];
  if (options.unit === "°F") followUnit({ config: { unit_system: { temperature: "°F" } } });
  const hass = {
    language,
    locale: { language, time_zone: options.profileZone ?? "server" },
    config: { time_zone: options.zone ?? "UTC", unit_system: { temperature: options.unit ?? "°C" } },
    themes: { darkMode: false },
    user: { is_admin: true },
    states: {},
    connection: options.connection,
    callWS: async (message: { type: string }) => {
      asked.push(message.type);
      if (message.type === "vtherm_smart_boiler/gateway") return { at: NOW / 1000, gateway: null };
      return reply();
    },
  } as unknown as HomeAssistant;
  const installation = options.installation ?? installationOf();
  const element = document.createElement(TAG) as Element;
  element.hass = hass;
  element.installation = installation;
  document.body.append(element);
  await settle(element);
  return { element, root: element.shadowRoot as ShadowRoot, hass, installation, asked };
}

/** The plugin answering `answer` every time. */
const showing = (answer: unknown, options: Options = {}) => mount(() => answer, options);

/** Read the days again, as the half-hourly timer does, and let the page draw. */
async function reread(view: Mounted): Promise<void> {
  await view.element.fetchDays();
  await settle(view.element);
}

/** Run `act`, then let the page draw. */
async function act(view: Mounted, action: () => void): Promise<void> {
  action();
  await settle(view.element);
}

const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const textOf = (node: ParentNode | null | undefined) => clean((node as globalThis.Element | null | undefined)?.textContent);
const all = <T extends globalThis.Element = HTMLElement>(root: ParentNode, selector: string) => [...root.querySelectorAll<T>(selector)];
const box = (view: Mounted, section: string) => view.root.querySelector<HTMLElement>(`div.box[data-section="${section}"]`) as HTMLElement;
const card = (view: Mounted) => view.root.querySelector<HTMLElement>(".starts-card") as HTMLElement;
const dayCol = (view: Mounted, k: number) => view.root.querySelector<HTMLElement>(`.days-plot .day-col[data-date="${dateOf(k)}"]`) as HTMLElement;
const dayCols = (view: Mounted) => all(view.root, ".days-plot .day-col");
const hourCol = (view: Mounted, hour: number) => view.root.querySelector<HTMLElement>(`.hours-plot .hour-col[data-hour="${hour}"]`) as HTMLElement;
const hourCols = (view: Mounted) => all(view.root, ".hours-plot .hour-col");
const line = (view: Mounted) => textOf(view.root.querySelector(".starts-line"));
const hasClass = (col: HTMLElement, name: string) =>
  col.classList.contains(name) || (col.firstElementChild?.classList.contains(name) ?? false);
const heightOf = (col: HTMLElement) => Number.parseFloat((col.querySelector("i") as HTMLElement).style.height);
/** Whether some element with no children inside `root` has a text matching `pattern`: an axis' written value. */
const hasLeaf = (root: HTMLElement, pattern: RegExp) => all(root, "*").some((n) => n.children.length === 0 && pattern.test(textOf(n)));

/** What may never be on the page: a figure that is none, a raw key, an object. */
const JUNK = /NaN|undefined|null|\[object|Infinity|\banalyses\.[a-z_]+/;

function noJunk(view: Mounted): void {
  expect(textOf(view.root), "text").not.toMatch(JUNK);
  for (const node of all(view.root, "*")) {
    for (const attribute of node.getAttributeNames()) {
      expect(`${attribute}="${node.getAttribute(attribute)}"`, node.tagName).not.toMatch(JUNK);
    }
  }
}

// ---------------------------------------------------------------------------- the pointer, the keys

function pointer(type: string, pointerType: string): PointerEvent {
  return new PointerEvent(type, { pointerType, bubbles: type === "pointerover" || type === "pointerout", composed: true });
}

const over = (target: HTMLElement, pointerType = "mouse") => {
  target.dispatchEvent(pointer("pointerover", pointerType));
  target.dispatchEvent(pointer("pointerenter", pointerType));
};
const out = (target: HTMLElement, pointerType = "mouse") => {
  target.dispatchEvent(pointer("pointerout", pointerType));
  target.dispatchEvent(pointer("pointerleave", pointerType));
};

/** A key as a browser handles it: the keydown, then the click it makes of Enter and Space on a button. */
function press(target: HTMLElement, key: string): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, composed: true, cancelable: true });
  target.dispatchEvent(event);
  if (!event.defaultPrevented && (key === "Enter" || key === " ")) target.click();
  return event;
}

/** The key pressed where the focus is. */
function pressFocused(view: Mounted, key: string): KeyboardEvent {
  return press(view.root.activeElement as HTMLElement, key);
}

// ================================================================================= the sub-tabs

describe("the sub-tabs", () => {
  it("are three buttons in a row with a label, and three boxes, the first shown", async () => {
    const view = await showing(FULL());
    const row = view.root.querySelector("nav.sections") as HTMLElement;
    expect(row).not.toBeNull();
    expect(`${row.getAttribute("aria-label") ?? ""} ${textOf(row)}`).toContain("Parts of the analyses");
    const buttons = all(row, "button.section");
    expect(buttons.map((b) => b.dataset.section)).toEqual(["burner", "energy", "diagnostics"]);
    expect(buttons.map((b) => textOf(b))).toEqual(["Burner activity", "Energy", "Diagnostics"]);
    expect(buttons.map((b) => b.getAttribute("aria-current"))).toEqual(["page", "false", "false"]);
    const boxes = all(view.root, "div.box");
    expect(boxes.map((b) => b.dataset.section)).toEqual(["burner", "energy", "diagnostics"]);
    expect(boxes.map((b) => b.hasAttribute("hidden"))).toEqual([false, true, true]);
  });

  it("speaks Home Assistant's language", async () => {
    const view = await showing(FULL(), { language: "pl" });
    const row = view.root.querySelector("nav.sections") as HTMLElement;
    expect(`${row.getAttribute("aria-label") ?? ""} ${textOf(row)}`).toContain("Części analiz");
    expect(all(row, "button.section").map((b) => textOf(b))).toEqual(["Praca palnika", "Energia", "Diagnostyka"]);
  });

  it("show only the box that is clicked, and mark its button", async () => {
    const view = await showing(FULL());
    const button = (name: string) => view.root.querySelector<HTMLButtonElement>(`button.section[data-section="${name}"]`) as HTMLButtonElement;
    await act(view, () => button("energy").click());
    expect(all(view.root, "div.box").map((b) => b.hasAttribute("hidden"))).toEqual([true, false, true]);
    expect(all(view.root, "button.section").map((b) => b.getAttribute("aria-current"))).toEqual(["false", "page", "false"]);
    await act(view, () => button("diagnostics").click());
    expect(all(view.root, "div.box").map((b) => b.hasAttribute("hidden"))).toEqual([true, true, false]);
    expect(all(view.root, "button.section").map((b) => b.getAttribute("aria-current"))).toEqual(["false", "false", "page"]);
    await act(view, () => button("burner").click());
    expect(all(view.root, "div.box").map((b) => b.hasAttribute("hidden"))).toEqual([false, true, true]);
  });

  it("keep the choice for a page made anew, as the tab's range is kept", async () => {
    const view = await showing(FULL());
    await act(view, () => (view.root.querySelector('button.section[data-section="energy"]') as HTMLElement).click());
    view.element.remove();
    const again = await showing(FULL());
    expect(all(again.root, "div.box").map((b) => b.hasAttribute("hidden"))).toEqual([true, false, true]);
    expect(all(again.root, "button.section").map((b) => b.getAttribute("aria-current"))).toEqual(["false", "page", "false"]);
  });

  it.each([
    ["an unknown name", "x"],
    ["null", null],
    ["a number", 7],
    ["a list", ["energy"]],
  ])("show the first where the kept choice is %s", async (_name, kept) => {
    sectionChoice.section = kept as never;
    const view = await showing(FULL());
    expect(all(view.root, "div.box").map((b) => b.hasAttribute("hidden"))).toEqual([false, true, true]);
    expect(all(view.root, "button.section").map((b) => b.getAttribute("aria-current"))).toEqual(["page", "false", "false"]);
  });

  it("are plain buttons, reached by Tab and used with Enter and Space", async () => {
    const view = await showing(FULL());
    for (const button of all<HTMLButtonElement>(view.root, "button.section")) {
      expect(button.tagName).toBe("BUTTON");
      expect(button.getAttribute("tabindex")).not.toBe("-1");
    }
  });

  describe("in every state of the days' answer", () => {
    const STATES: [string, () => unknown][] = [
      ["while the days load", () => new Promise(() => undefined)],
      ["with no day", () => ({ days: [] })],
      ["with a broken answer", () => ({})],
      ["with an answer that is nothing", () => null],
      ["with a days' list of another type", () => ({ days: "garbage" })],
      [
        "after a failed read",
        () => {
          throw new Error("boom");
        },
      ],
      [
        "after a dropped connection",
        () => {
          throw LOST;
        },
      ],
    ];

    it.each(STATES)("draw the row, the three boxes and the gateway's card %s", async (_name, reply) => {
      const view = await mount(reply);
      expect(view.root.querySelector("nav.sections")).not.toBeNull();
      expect(all(view.root, "nav.sections button.section")).toHaveLength(3);
      expect(all(view.root, "div.box").map((b) => b.dataset.section)).toEqual(["burner", "energy", "diagnostics"]);
      const gateway = box(view, "diagnostics").querySelector(GATEWAY_TAG) as (HTMLElement & { hass: unknown; installation: unknown }) | null;
      expect(gateway).not.toBeNull();
      expect(gateway?.hass).toBe(view.hass);
      expect(gateway?.installation).toBe(view.installation);
    });

    it("draw the gateway's card, with the same hass and installation, in the third box of a good answer too", async () => {
      const view = await showing(FULL());
      const gateway = box(view, "diagnostics").querySelector(GATEWAY_TAG) as (HTMLElement & { hass: unknown; installation: unknown }) | null;
      expect(gateway?.hass).toBe(view.hass);
      expect(gateway?.installation).toBe(view.installation);
      expect(box(view, "burner").querySelector(GATEWAY_TAG)).toBeNull();
      expect(box(view, "energy").querySelector(GATEWAY_TAG)).toBeNull();
    });
  });

  it("have the row quieter than the page's own tabs, one line on a phone", () => {
    const css = String(SmartBoilerAnalyses.styles).replace(/\s+/g, " ");
    expect(css).toMatch(/\[hidden\] ?\{ ?display: ?none ?!important;? ?\}/);
    expect(css).toMatch(/\.sections[^{]*\{[^}]*overflow-x: ?auto/);
    expect(css).toMatch(/\.section[^{]*\{[^}]*white-space: ?nowrap|\.sections[^{]*\{[^}]*white-space: ?nowrap/);
  });

  it("draw the bars in the plan's colours, light and dark", () => {
    const css = String(SmartBoilerAnalyses.styles).toLowerCase();
    for (const colour of ["#2a78d6", "#5b9cf0", "#84b9f3", "#2d5f9c"]) expect(css, colour).toContain(colour);
  });
});

// ============================================================ the days' answer in the first two boxes

describe("the days' answer, in the burner's box and the energy's alike", () => {
  const both = (view: Mounted) => [box(view, "burner"), box(view, "energy")];

  it("says it is loading in both while the days are read", async () => {
    const view = await mount(() => new Promise(() => undefined));
    for (const one of both(view)) expect(textOf(one)).toContain("Loading…");
    const polish = await mount(() => new Promise(() => undefined), { language: "pl" });
    for (const one of both(polish)) expect(textOf(one)).toContain("Wczytywanie…");
  });

  it("shows a failed read as an alert in both, and the next good read clears it", async () => {
    let next: unknown = new Error("boom");
    const view = await mount(() => {
      if (next instanceof Error) throw next;
      return next;
    });
    for (const one of both(view)) {
      expect(one.querySelector('[role="alert"]')).not.toBeNull();
      expect(textOf(one)).toContain("The analyses could not be read: boom");
    }
    next = FULL();
    await reread(view);
    for (const one of both(view)) expect(one.querySelector('[role="alert"]')).toBeNull();
    expect(card(view)).not.toBeNull();
  });

  it.each([
    ["nothing", null],
    ["an empty answer", {}],
    ["a list of another type", { days: "garbage" }],
    ["a mapping for the list", { days: { a: 1 } }],
  ])("shows %s as the incomplete answer in both, and the next good read clears it", async (_name, broken) => {
    let next: unknown = broken;
    const view = await mount(() => next);
    for (const one of both(view)) {
      expect(one.querySelector('[role="alert"]')).not.toBeNull();
      expect(textOf(one)).toContain(INCOMPLETE);
    }
    expect(textOf(view.root)).not.toMatch(JUNK);
    next = FULL();
    await reread(view);
    for (const one of both(view)) expect(one.querySelector('[role="alert"]')).toBeNull();
  });

  it("says in both that it is reconnecting when the first read is caught in a dropped connection, and shows no alert", async () => {
    const view = await mount(() => {
      throw LOST;
    });
    for (const one of both(view)) {
      expect(textOf(one)).toContain("Reconnecting to Home Assistant…");
      expect(one.querySelector('[role="alert"]')).toBeNull();
    }
  });

  it("keeps what is shown when a later read is caught in a dropped connection, and says it is reconnecting above", async () => {
    let drop = false;
    const view = await mount(() => {
      if (drop) throw LOST;
      return FULL();
    });
    drop = true;
    await reread(view);
    const burner = box(view, "burner");
    expect(card(view)).not.toBeNull();
    expect(burner.querySelector('[role="alert"]')).toBeNull();
    expect(textOf(burner)).toContain("Reconnecting to Home Assistant…");
    expect(textOf(box(view, "energy"))).toContain("Reconnecting to Home Assistant…");
    const notice = all(burner, "*").find((n) => n.children.length === 0 && textOf(n).includes("Reconnecting"));
    expect(notice).toBeDefined();
    expect((notice?.compareDocumentPosition(card(view)) ?? 0) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("reads again once the connection is back, and the notice goes", async () => {
    const listeners: Array<() => void> = [];
    const connection: ConnectionEvents = {
      addEventListener: (_event, listener) => void listeners.push(listener),
      removeEventListener: (_event, listener) => {
        const at = listeners.indexOf(listener);
        if (at >= 0) listeners.splice(at, 1);
      },
    };
    let drop = false;
    const view = await mount(
      () => {
        if (drop) throw LOST;
        return FULL();
      },
      { connection },
    );
    drop = true;
    await reread(view);
    expect(textOf(view.root)).toContain("Reconnecting to Home Assistant…");
    drop = false;
    for (const listener of [...listeners]) listener();
    await settle(view.element);
    expect(textOf(view.root)).not.toContain("Reconnecting to Home Assistant…");
    expect(card(view)).not.toBeNull();
  });

  it("says in both that there is nothing yet, for no day at all", async () => {
    const view = await showing({ days: [] });
    for (const one of both(view)) expect(one.querySelector(".empty")).not.toBeNull();
    expect(card(view)).toBeNull();
    expect(box(view, "energy").querySelector(".signature-card")).toBeNull();
  });
});

// ===================================================================== the signature's width

describe("the signature's width", () => {
  const plotOf = (view: Mounted) => view.root.querySelector(".plot") as HTMLElement;
  const widthOf = (view: Mounted) => (view.root.querySelector("svg.signature") as SVGElement).getAttribute("width");
  const live = () => FakeObserver.all.filter((o) => !o.disconnected);
  const observing = (target: globalThis.Element) => live().some((o) => o.observed.has(target));

  it("observes the plot and follows the width it is given", async () => {
    const view = await showing(FULL());
    expect(observing(plotOf(view))).toBe(true);
    const observer = live().find((o) => o.observed.has(plotOf(view))) as FakeObserver;
    await act(view, () => observer.fire(plotOf(view), 500));
    expect(widthOf(view)).toBe("500");
  });

  it("changes nothing for a width of 0, as a hidden box gives", async () => {
    const view = await showing(FULL());
    const observer = live().find((o) => o.observed.has(plotOf(view))) as FakeObserver;
    await act(view, () => observer.fire(plotOf(view), 500));
    await act(view, () => observer.fire(plotOf(view), 0));
    expect(widthOf(view)).toBe("500");
  });

  it("takes the true width as the box is shown", async () => {
    const view = await showing(FULL());
    const observer = live().find((o) => o.observed.has(plotOf(view))) as FakeObserver;
    await act(view, () => (view.root.querySelector('button.section[data-section="energy"]') as HTMLElement).click());
    await act(view, () => observer.fire(plotOf(view), 412));
    expect(widthOf(view)).toBe("412");
  });

  it("observes a new plot after an error took the old one away", async () => {
    let next: unknown = FULL();
    const view = await mount(() => {
      if (next instanceof Error) throw next;
      return next;
    });
    const first = plotOf(view);
    expect(observing(first)).toBe(true);
    next = new Error("boom");
    await reread(view);
    expect(view.root.querySelector(".plot")).toBeNull();
    next = FULL();
    await reread(view);
    expect(plotOf(view)).not.toBeNull();
    expect(observing(plotOf(view))).toBe(true);
  });

  it("observes a new plot after an answer with no signature took the old one away", async () => {
    let next: unknown = FULL();
    const view = await mount(() => next);
    next = answerOf(daysFor(range(1, 5)), { signature: signatureOf({ days: [] }) });
    await reread(view);
    expect(view.root.querySelector(".plot")).toBeNull();
    next = FULL();
    await reread(view);
    expect(observing(plotOf(view))).toBe(true);
  });

  it("forgets its observer when the element is taken out, and observes the plot again when it is put back", async () => {
    const view = await showing(FULL());
    const first = FakeObserver.all.length;
    expect(first).toBeGreaterThan(0);
    view.element.remove();
    expect(live()).toEqual([]);
    document.body.append(view.element);
    view.element.requestUpdate();
    await settle(view.element);
    expect(observing(plotOf(view))).toBe(true);
  });
});

// ============================================================================ the starts card

describe("the burner's starts card", () => {
  describe("the sentence", () => {
    const SENTENCE = (view: Mounted) => textOf(view.root.querySelector(".starts-sentence"));
    /** Seven whole days, `starts` the count of each by day offset. */
    const week = (starts: (k: number) => number) => answerOf(daysFor(range(1, 7), (k) => ({ starts: starts(k) })));

    it.each([
      ["1", () => 1, "Last 7 days: 1.0 starts a day on average.", "Ostatnie 7 dni: średnio 1,0 startu dziennie."],
      ["3", () => 3, "Last 7 days: 3.0 starts a day on average.", "Ostatnie 7 dni: średnio 3,0 startu dziennie."],
      ["9.9", (k: number) => (k === 1 ? 9 : 10), "Last 7 days: 9.9 starts a day on average.", "Ostatnie 7 dni: średnio 9,9 startu dziennie."],
      ["10", () => 10, "Last 7 days: 10 starts a day on average.", "Ostatnie 7 dni: średnio 10 startów dziennie."],
      ["22", () => 22, "Last 7 days: 22 starts a day on average.", "Ostatnie 7 dni: średnio 22 starty dziennie."],
      ["46", () => 46, "Last 7 days: 46 starts a day on average.", "Ostatnie 7 dni: średnio 46 startów dziennie."],
      ["0", () => 0, "Last 7 days: 0 starts a day on average.", "Ostatnie 7 dni: średnio 0 startów dziennie."],
    ])("says the week's mean of %s starts in both languages", async (_name, starts, english, polish) => {
      expect(SENTENCE(await showing(week(starts)))).toBe(english);
      expect(SENTENCE(await showing(week(starts), { language: "pl" }))).toBe(polish);
    });

    it("adds the week before where it has 4 whole days or more", async () => {
      const answer = answerOf(daysFor(range(1, 14), (k) => ({ starts: k <= 7 ? 3 : 4 })));
      expect(SENTENCE(await showing(answer))).toBe("Last 7 days: 3.0 starts a day on average, 4.0 the week before.");
      expect(SENTENCE(await showing(answer, { language: "pl" }))).toBe(
        "Ostatnie 7 dni: średnio 3,0 startu dziennie, tydzień wcześniej 4,0.",
      );
    });

    it("writes the week before with no decimals for 0, as the mean", async () => {
      const answer = answerOf(daysFor(range(1, 14), (k) => ({ starts: k <= 7 ? 3 : 0 })));
      expect(SENTENCE(await showing(answer))).toBe("Last 7 days: 3.0 starts a day on average, 0 the week before.");
    });

    it("leaves the week before out where it has only 3 whole days", async () => {
      const answer = answerOf(daysFor([...range(1, 7), 8, 9, 10], () => ({ starts: 3 })));
      expect(SENTENCE(await showing(answer))).toBe("Last 7 days: 3.0 starts a day on average.");
      const part = answerOf(daysFor(range(1, 14), (k) => ({ starts: 3, observed_s: k <= 7 || k <= 10 ? DAY_S : 1000 })));
      expect(SENTENCE(await showing(part))).toBe("Last 7 days: 3.0 starts a day on average.");
    });

    it("says there are too few whole days where the last 7 hold 3 whole days", async () => {
      const answer = answerOf(daysFor(range(1, 7), (k) => ({ starts: 3, observed_s: k <= 3 ? DAY_S : 1000 })));
      expect(SENTENCE(await showing(answer))).toBe("Not enough whole days in the last 7 for an average: 3, and 4 are needed.");
      expect(SENTENCE(await showing(answer, { language: "pl" }))).toBe(
        "Za mało pełnych dni z ostatnich 7, by podać średnią: 3, a potrzeba 4.",
      );
    });

    it("counts the whole days of the last 7, also where days are fewer or none are whole", async () => {
      const two = answerOf(daysFor([1, 2]));
      expect(SENTENCE(await showing(two))).toBe("Not enough whole days in the last 7 for an average: 2, and 4 are needed.");
      const none = answerOf(daysFor(range(1, 7), () => ({ observed_s: 0 })));
      expect(SENTENCE(await showing(none))).toBe("Not enough whole days in the last 7 for an average: 0, and 4 are needed.");
    });

    it("takes 4 whole days among the 7 as enough", async () => {
      const answer = answerOf(daysFor(range(1, 7), (k) => ({ starts: 4, observed_s: k <= 4 ? DAY_S : 1000 })));
      expect(SENTENCE(await showing(answer))).toBe("Last 7 days: 4.0 starts a day on average.");
    });
  });

  describe("the weather under it", () => {
    const WEATHER = (view: Mounted) => view.root.querySelector(".starts-weather");
    const outdoors = (last: number | null, before: number | null) =>
      answerOf(daysFor(range(1, 14), (k) => ({ outdoor_mean: k <= 7 ? last : before })));

    it("gives the outdoor temperature of both weeks where the week before is in the sentence", async () => {
      const view = await showing(outdoors(4, 6));
      expect(textOf(WEATHER(view))).toBe(
        "Outdoors 4.0 °C on average in these days, 6.0 °C the week before. The weather alone changes the number of starts.",
      );
      const polish = await showing(outdoors(4, 6), { language: "pl" });
      expect(textOf(WEATHER(polish))).toBe("Na zewnątrz średnio 4,0 °C, tydzień wcześniej 6,0 °C. Sama pogoda zmienia liczbę startów.");
    });

    it.each([
      ["the last week's outdoor temperature is not known", null, 6],
      ["the week before's outdoor temperature is not known", 4, null],
      ["neither is known", null, null],
    ])("says only that the weather changes the starts where %s", async (_name, last, before) => {
      const view = await showing(outdoors(last, before));
      expect(textOf(WEATHER(view))).toBe("The weather alone changes the number of starts.");
    });

    it("says only that the weather changes the starts where only 3 days of a week have an outdoor temperature", async () => {
      const answer = answerOf(daysFor(range(1, 14), (k) => ({ outdoor_mean: k <= 3 || (k > 7 && k <= 12) ? 4 : null })));
      expect(textOf(WEATHER(await showing(answer)))).toBe("The weather alone changes the number of starts.");
    });

    it("leaves the line out where the week before is not in the sentence", async () => {
      expect(WEATHER(await showing(answerOf(daysFor(range(1, 7)))))).toBeNull();
      expect(WEATHER(await showing(answerOf(daysFor([...range(1, 7), 8, 9, 10]))))).toBeNull();
    });

    it("leaves the line out where the sentence says there are too few days", async () => {
      const answer = answerOf(daysFor(range(1, 14), (k) => ({ observed_s: k <= 3 ? DAY_S : k > 7 ? DAY_S : 1000 })));
      const view = await showing(answer);
      expect(textOf(view.root.querySelector(".starts-sentence"))).toContain("Not enough whole days");
      expect(WEATHER(view)).toBeNull();
    });
  });

  describe("the legend", () => {
    const LEGEND = (view: Mounted) => textOf(view.root.querySelector(".starts-card .legend"));

    it("names the recent days, the earlier days and the average where all are drawn", async () => {
      const view = await showing(answerOf(daysFor(range(1, 28))));
      const legend = LEGEND(view);
      expect(legend).toContain("Last 7 days");
      expect(legend).toContain("Earlier days");
      expect(legend).toContain("Average: 3.0");
      expect(legend).not.toContain("Part of the data missing");
      expect(legend).not.toContain("No data");
      const polish = LEGEND(await showing(answerOf(daysFor(range(1, 28))), { language: "pl" }));
      expect(polish).toContain("Ostatnie 7 dni");
      expect(polish).toContain("Wcześniejsze dni");
      expect(polish).toContain("Średnia: 3,0");
    });

    it("leaves out the earlier days where there are none, and the average below 4 whole days", async () => {
      const legend = LEGEND(await showing(answerOf(daysFor([1, 2, 3]))));
      expect(legend).toContain("Last 7 days");
      expect(legend).not.toContain("Earlier days");
      expect(legend).not.toContain("Average");
    });

    it("names a part day and a day with no data where they are drawn", async () => {
      const answer = answerOf(daysFor(range(1, 28).filter((k) => k !== 9), (k) => (k === 12 ? { observed_s: 1000 } : {})));
      const legend = LEGEND(await showing(answer));
      expect(legend).toContain("Part of the data missing");
      expect(legend).toContain("No data");
      const polish = LEGEND(await showing(answer, { language: "pl" }));
      expect(polish).toContain("Brak części danych");
      expect(polish).toContain("Brak danych");
    });

    it("writes an average of 9.96 as 10, with no decimals", async () => {
      // 28 days: 27 of 10 and one of 9 give 279 / 28 = 9.964.
      const answer = answerOf(daysFor(range(1, 28), (k) => ({ starts: k === 28 ? 9 : 10 })));
      expect(LEGEND(await showing(answer))).toContain("Average: 10");
      expect(LEGEND(await showing(answer, { language: "pl" }))).toContain("Średnia: 10");
    });

    it("writes an average of 0 with no decimals", async () => {
      expect(LEGEND(await showing(answerOf(daysFor(range(1, 28), () => ({ starts: 0 })))))).toContain("Average: 0");
    });
  });

  describe("the days", () => {
    const MIXED = () =>
      answerOf(
        daysFor(
          range(1, 28).filter((k) => k !== 7),
          (k) => ({ starts: { 1: 5, 2: 0, 3: 1, 4: 2, 5: 22 }[k] ?? 3, ...(k === 6 ? { observed_s: 40000, outdoor_mean: null } : {}) }),
        ),
      );

    it("are 28 buttons, oldest first, each by its date with a bar in it, but for a day without data", async () => {
      const view = await showing(MIXED());
      const cols = dayCols(view);
      expect(cols).toHaveLength(28);
      expect(cols.map((c) => c.getAttribute("data-date"))).toEqual(range(1, 28).reverse().map(dateOf));
      for (const col of cols) {
        expect(col.tagName).toBe("BUTTON");
        expect(col.querySelector("i.day-bar") === null, col.getAttribute("data-date") ?? "").toBe(hasClass(col, "none"));
      }
      expect(cols.filter((col) => hasClass(col, "none"))).toHaveLength(1);
    });

    it("mark the last 7 as recent, a part day, a day with no data and a day of 0 starts", async () => {
      const view = await showing(MIXED());
      for (const k of range(1, 7)) expect(hasClass(dayCol(view, k), "recent"), `recent ${k}`).toBe(true);
      for (const k of range(8, 28)) expect(hasClass(dayCol(view, k), "recent"), `earlier ${k}`).toBe(false);
      expect(hasClass(dayCol(view, 6), "part")).toBe(true);
      expect(hasClass(dayCol(view, 7), "none")).toBe(true);
      expect(hasClass(dayCol(view, 2), "zero")).toBe(true);
      for (const k of [1, 3, 4, 5, 8]) {
        for (const name of ["part", "none", "zero"]) expect(hasClass(dayCol(view, k), name), `${name} ${k}`).toBe(false);
      }
      expect(hasClass(dayCol(view, 7), "zero")).toBe(false); // no data is not 0 starts
    });

    it("hold none held at first", async () => {
      const view = await showing(MIXED());
      expect(dayCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([]);
      expect(dayCols(view).some((c) => hasClass(c, "held"))).toBe(false);
    });

    it("put the dates under every 7th day counted back from the last", async () => {
      const view = await showing(FULL());
      const text = textOf(view.root.querySelector(".days-plot"));
      for (const k of [1, 8, 15, 22]) expect(text, `day ${k}`).toContain(shortDayLabel(TODAY_S * 1000 - k * DAY_S * 1000, "en", "UTC"));
      for (const k of [2, 3, 4, 5, 6, 7, 9]) expect(text, `day ${k}`).not.toContain(shortDayLabel(TODAY_S * 1000 - k * DAY_S * 1000, "en", "UTC"));
    });

    it("draw the average as a dashed line only where it is known", async () => {
      expect((await showing(FULL())).root.querySelector(".days-plot .mean-line")).not.toBeNull();
      expect((await showing(answerOf(daysFor([1, 2, 3])))).root.querySelector(".mean-line")).toBeNull();
      expect((await showing(answerOf(daysFor(range(1, 7), () => ({ observed_s: 1000 }))))).root.querySelector(".mean-line")).toBeNull();
    });

    it("say what each day shows, with its outdoor temperature where known", async () => {
      const view = await showing(MIXED());
      expect(dayCol(view, 1).getAttribute("aria-label")).toBe(`${labelOf(1)}: 5 starts, outdoors 4.5 °C on average`);
      expect(dayCol(view, 2).getAttribute("aria-label")).toBe(`${labelOf(2)}: 0 starts, outdoors 4.5 °C on average`);
      expect(dayCol(view, 3).getAttribute("aria-label")).toBe(`${labelOf(3)}: 1 start, outdoors 4.5 °C on average`);
      expect(dayCol(view, 4).getAttribute("aria-label")).toBe(`${labelOf(4)}: 2 starts, outdoors 4.5 °C on average`);
      expect(dayCol(view, 5).getAttribute("aria-label")).toBe(`${labelOf(5)}: 22 starts, outdoors 4.5 °C on average`);
      expect(dayCol(view, 6).getAttribute("aria-label")).toBe(`${labelOf(6)}: 3 starts, data for part of the day only`);
      expect(dayCol(view, 7).getAttribute("aria-label")).toBe(`${labelOf(7)}: no data`);
    });

    it("say it in Polish with the form the count asks for", async () => {
      const view = await showing(MIXED(), { language: "pl" });
      const outdoors = "na zewnątrz średnio 4,5 °C";
      expect(dayCol(view, 1).getAttribute("aria-label")).toBe(`${labelOf(1, "pl")}: 5 startów, ${outdoors}`);
      expect(dayCol(view, 2).getAttribute("aria-label")).toBe(`${labelOf(2, "pl")}: 0 startów, ${outdoors}`);
      expect(dayCol(view, 3).getAttribute("aria-label")).toBe(`${labelOf(3, "pl")}: 1 start, ${outdoors}`);
      expect(dayCol(view, 4).getAttribute("aria-label")).toBe(`${labelOf(4, "pl")}: 2 starty, ${outdoors}`);
      expect(dayCol(view, 5).getAttribute("aria-label")).toBe(`${labelOf(5, "pl")}: 22 starty, ${outdoors}`);
      expect(dayCol(view, 6).getAttribute("aria-label")).toBe(`${labelOf(6, "pl")}: 3 starty, dane tylko z części dnia`);
      expect(dayCol(view, 7).getAttribute("aria-label")).toBe(`${labelOf(7, "pl")}: brak danych`);
    });

    it("name the label of the days' chart", async () => {
      const view = await showing(MIXED());
      const label = view.root.querySelector(".days-plot")?.getAttribute("aria-label") ?? textOf(view.root.querySelector(".days-plot"));
      expect(label).toContain("Starts of each day");
    });
  });

  describe("the card's order and the zone's note", () => {
    const follows = (first: globalThis.Element | null | undefined, second: globalThis.Element | null | undefined) =>
      Boolean(first && second && first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING);

    it("is the title, the sentence, the weather, the hint, the legend, the days, the line, the hours", async () => {
      const answer = answerOf(daysFor(range(1, 28), (k) => ({ outdoor_mean: k <= 7 ? 4 : 6 })));
      const view = await showing(answer);
      const starts = card(view);
      const title = starts.querySelector("h3");
      const sentence = starts.querySelector(".starts-sentence");
      const weather = starts.querySelector(".starts-weather");
      const hint = all(starts, "*").find((n) => n.children.length === 0 && textOf(n).includes("Point at a day, or pick it, to see its hours below."));
      const legend = starts.querySelector(".legend");
      const days = starts.querySelector(".days-plot");
      const pointed = starts.querySelector(".starts-line");
      const hours = starts.querySelector(".hours-plot");
      expect(textOf(title)).toBe("Burner starts");
      const order = [title, sentence, weather, hint, legend, days, pointed, hours];
      expect(order.every((node) => node !== null && node !== undefined)).toBe(true);
      for (let k = 0; k + 1 < order.length; k++) expect(follows(order[k], order[k + 1]), `part ${k}`).toBe(true);
    });

    it("says in the hint what to do, in both languages", async () => {
      expect(textOf(card(await showing(FULL())))).toContain("Starts for heating, without hot water. Point at a day, or pick it, to see its hours below.");
      expect(textOf(card(await showing(FULL(), { language: "pl" })))).toContain(
        "Starty na ogrzewanie, bez ciepłej wody. Wskaż dzień albo go wybierz, a niżej zobaczysz jego godziny.",
      );
    });

    it("keeps the line for what is pointed at tall while it is empty", () => {
      const css = String(SmartBoilerAnalyses.styles).replace(/\s+/g, " ");
      expect(css).toMatch(/\.starts-line[^{]*\{[^}]*(min-)?height:/);
    });

    it("keeps the zone's note where the profile's zone is not Home Assistant's", async () => {
      const browser = new Intl.DateTimeFormat().resolvedOptions().timeZone;
      const home = browser === "Asia/Tokyo" ? "Europe/Warsaw" : "Asia/Tokyo";
      const differs = await showing(FULL(), { profileZone: "local", zone: home });
      expect(textOf(card(differs))).toContain(`Days and hours in Home Assistant's time zone (${home}).`);
      const same = await showing(FULL(), { profileZone: "server", zone: home });
      expect(textOf(card(same))).not.toContain("Days and hours in Home Assistant's time zone");
    });

    it("counts the days in Home Assistant's zone, not the browser's", async () => {
      const start = Date.UTC(2026, 11, 3, 15) / 1000; // 2026-12-04 00:00 in Tokyo
      const answer = answerOf([{ ...summary(1), start, end: start + DAY_S }]);
      const view = await showing(answer, { zone: "Asia/Tokyo" });
      expect(dayCols(view).map((c) => c.getAttribute("data-date"))).toEqual(["2026-12-04"]);
    });
  });

  describe("the hours", () => {
    /** Yesterday with 10 starts at 05:00, four other days with 1, the rest none: 14 in 28 days, 0.5 an hour on average. */
    const SCALES = () =>
      answerOf(
        daysFor(range(1, 28), (k) => ({
          starts: k === 1 ? 10 : k <= 5 ? 1 : 0,
          hourly_starts: hoursWith({ 5: k === 1 ? 10 : k <= 5 ? 1 : 0 }),
        })),
      );

    it("are 24 buttons, each with a bar", async () => {
      const view = await showing(SCALES());
      expect(hourCols(view).map((c) => c.getAttribute("data-hour"))).toEqual(range(0, 23).map(String));
      for (const col of hourCols(view)) expect(col.querySelector("i.hour-bar")).not.toBeNull();
    });

    it("show the average first, with its top value written, one decimal", async () => {
      const view = await showing(SCALES());
      const text = textOf(card(view));
      expect(text).toContain("Average starts by hour, last 4 weeks");
      expect(hasLeaf(view.root.querySelector(".hours-plot") as HTMLElement, /^0[.,]5\b/)).toBe(true);
      expect(heightOf(hourCol(view, 5))).toBeCloseTo(100, 0);
    });

    it("show a day's hours on the day's own scale, the average's place taken", async () => {
      const view = await showing(SCALES());
      await act(view, () => over(dayCol(view, 1)));
      const text = textOf(card(view));
      expect(text).toContain(`Starts by hour, ${labelOf(1)}`);
      expect(text).not.toContain("Average starts by hour, last 4 weeks");
      const plot = () => view.root.querySelector(".hours-plot") as HTMLElement;
      expect(hasLeaf(plot(), /^10\b/)).toBe(true);
      expect(hasLeaf(plot(), /^0[.,]5\b/)).toBe(false);
      expect(heightOf(hourCol(view, 5))).toBeCloseTo(100, 0); // 10 of 10, not 10 of the average's 0.5
      await act(view, () => over(dayCol(view, 3)));
      expect(hasLeaf(plot(), /^10\b/)).toBe(false);
      expect(heightOf(hourCol(view, 5))).toBeCloseTo(100, 0); // 1 of 1
    });

    it("put an hour with a day's count of 0 as a line on the axis, not a bar", async () => {
      const view = await showing(SCALES());
      await act(view, () => over(dayCol(view, 1)));
      expect(hasClass(hourCol(view, 6), "zero")).toBe(true);
      expect(hasClass(hourCol(view, 5), "zero")).toBe(false);
    });

    it("hatch an hour known in part and leave one without data empty, on the day shown", async () => {
      const answer = answerOf(
        daysFor(range(1, 28), () => ({ hourly_starts: hoursWith({ 3: 2 }), unseen_hours: [3, 4] })),
      );
      const view = await showing(answer);
      await act(view, () => over(dayCol(view, 1)));
      expect(hasClass(hourCol(view, 3), "part")).toBe(true);
      expect(hasClass(hourCol(view, 4), "none")).toBe(true);
      expect(hasClass(hourCol(view, 5), "part")).toBe(false);
      expect(hasClass(hourCol(view, 5), "none")).toBe(false);
      expect(hourCol(view, 3).getAttribute("aria-label")).toBe(`${labelOf(1)} 03:00 — starts: 2, data for part of the hour only`);
      expect(hourCol(view, 4).getAttribute("aria-label")).toBe(`${labelOf(1)} 04:00 — no data`);
      expect(hourCol(view, 5).getAttribute("aria-label")).toBe(`${labelOf(1)} 05:00 — starts: 0`);
    });

    it("say what an hour of the average shows, and that an hour has too few days for one", async () => {
      const answer = answerOf(
        daysFor(range(1, 28), (k) => ({ hourly_starts: hoursWith({ 3: 2 }), unseen_hours: k <= 25 ? [4] : [] })),
      );
      const view = await showing(answer);
      expect(hourCol(view, 3).getAttribute("aria-label")).toBe("03:00 — starts on average: 2.0");
      expect(hourCol(view, 4).getAttribute("aria-label")).toBe("04:00 — not enough days with data for an average");
      expect(hasClass(hourCol(view, 4), "none")).toBe(true);
      const polish = await showing(answer, { language: "pl" });
      expect(hourCol(polish, 3).getAttribute("aria-label")).toBe("03:00 — starty, średnio: 2,0");
      expect(hourCol(polish, 4).getAttribute("aria-label")).toBe("04:00 — za mało dni z danymi, by podać średnią");
    });

    it("show no average on fewer than 4 whole days", async () => {
      const view = await showing(answerOf(daysFor([1, 2, 3], () => ({ hourly_starts: hoursWith({ 3: 2 }) }))));
      expect(hourCols(view).every((c) => hasClass(c, "none"))).toBe(true);
      expect(hourCol(view, 3).getAttribute("aria-label")).toBe("03:00 — not enough days with data for an average");
    });
  });

  describe("nothing to draw", () => {
    it("is the short empty line where no day is kept, with no bars", async () => {
      const view = await showing({ days: [] });
      expect(card(view)).toBeNull();
      expect(dayCols(view)).toEqual([]);
      expect(textOf(box(view, "burner"))).toContain("No day yet: a day shows once it is over and the plugin has kept its summary.");
    });
  });

  describe("no figure that is none", () => {
    const GARBAGE = [
      null,
      7,
      "yesterday",
      [1, 2],
      summary(1, { start: Number.NaN }),
      summary(2, { start: "2026-12-03" }),
      summary(3, { starts: -1 }),
      summary(4, { starts: 1.5 }),
      summary(5, { starts: "3" }),
      summary(6, { hourly_starts: "garbage" }),
      summary(7, { hourly_starts: [1, 2, "x", null, -1] }),
      summary(8, { unseen_hours: "abc" }),
      summary(9, { unseen_hours: [99, "x", null] }),
      summary(10, { observed_s: "all" }),
      summary(11, { end: null }),
      summary(12, { outdoor_mean: "warm" }),
      summary(13, { outdoor_mean: Number.NaN }),
    ];

    it("is drawn on any day the answer holds, in both languages", async () => {
      for (const language of ["en", "pl"]) {
        const view = await showing(answerOf(GARBAGE, { signature: signatureOf({ comparison: null }) }), { language });
        noJunk(view);
        expect(dayCols(view).length).toBeGreaterThan(0);
      }
    });

    it("is drawn for a normal answer, a part day and a gap, also in Polish", async () => {
      const answer = answerOf(daysFor(range(1, 28).filter((k) => k !== 9), (k) => (k === 12 ? { observed_s: 1000, outdoor_mean: null } : {})));
      noJunk(await showing(answer));
      noJunk(await showing(answer, { language: "pl" }));
    });

    it("is drawn where nothing of a week is known", async () => {
      const answer = answerOf(daysFor(range(1, 14), () => ({ outdoor_mean: null, observed_s: null, hourly_starts: null, unseen_hours: null })));
      noJunk(await showing(answer));
    });

    it("is drawn while pointing at a day with broken hours", async () => {
      const answer = answerOf(daysFor(range(1, 28), (k) => (k === 1 ? { hourly_starts: "garbage" } : {})));
      const view = await showing(answer);
      await act(view, () => over(dayCol(view, 1)));
      noJunk(view);
      await act(view, () => dayCol(view, 1).click());
      noJunk(view);
    });
  });
});

// ================================================================================ the pointing

describe("pointing at a day and at an hour", () => {
  const POINTS = () =>
    answerOf(
      daysFor(range(1, 28), (k) => ({
        starts: { 1: 5, 2: 0, 3: 1, 4: 2, 5: 22 }[k] ?? 3,
        hourly_starts: hoursWith({ 5: 2, 18: k }),
        ...(k === 6 ? { observed_s: 40000, outdoor_mean: null } : {}),
      })),
    );
  const text1 = () => `${labelOf(1)}: 5 starts, outdoors 4.5 °C on average`;
  const text3 = () => `${labelOf(3)}: 1 start, outdoors 4.5 °C on average`;
  const MEAN_TITLE = "Average starts by hour, last 4 weeks";

  it("shows nothing at first: no line, the average below", async () => {
    const view = await showing(POINTS());
    expect(line(view)).toBe("");
    expect(textOf(card(view))).toContain(MEAN_TITLE);
  });

  it("shows the day the pointer comes over, with its hours below, and lets go as the pointer leaves", async () => {
    const view = await showing(POINTS());
    await act(view, () => over(dayCol(view, 1)));
    expect(line(view)).toBe(text1());
    expect(textOf(card(view))).toContain(`Starts by hour, ${labelOf(1)}`);
    expect(dayCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([]);
    await act(view, () => out(dayCol(view, 1)));
    expect(line(view)).toBe("");
    expect(textOf(card(view))).toContain(MEAN_TITLE);
  });

  it("follows the pointer from one day to another", async () => {
    const view = await showing(POINTS());
    await act(view, () => over(dayCol(view, 1)));
    await act(view, () => over(dayCol(view, 3)));
    expect(line(view)).toBe(text3());
  });

  it("does not point at a day for a finger, which only taps", async () => {
    const view = await showing(POINTS());
    await act(view, () => over(dayCol(view, 1), "touch"));
    expect(line(view)).toBe("");
    expect(textOf(card(view))).toContain(MEAN_TITLE);
    await act(view, () => dayCol(view, 1).click());
    expect(dayCol(view, 1).getAttribute("aria-pressed")).toBe("true");
    expect(line(view)).toBe(text1());
  });

  it("points at the day that has the focus, and lets go as the focus leaves", async () => {
    const view = await showing(POINTS());
    await act(view, () => dayCol(view, 3).focus());
    expect(line(view)).toBe(text3());
    await act(view, () => dayCol(view, 3).blur());
    expect(line(view)).toBe("");
  });

  it("holds a day that is clicked, and keeps it after the pointer has gone", async () => {
    const view = await showing(POINTS());
    await act(view, () => over(dayCol(view, 1)));
    await act(view, () => dayCol(view, 1).click());
    await act(view, () => out(dayCol(view, 1)));
    expect(dayCol(view, 1).getAttribute("aria-pressed")).toBe("true");
    expect(hasClass(dayCol(view, 1), "held")).toBe(true);
    expect(line(view)).toBe(text1());
    expect(textOf(card(view))).toContain(`Starts by hour, ${labelOf(1)}`);
  });

  it("lets a held day go at a second click, though the pointer is still over it, and leaves nothing", async () => {
    const view = await showing(POINTS());
    await act(view, () => over(dayCol(view, 1)));
    await act(view, () => dayCol(view, 1).click());
    await act(view, () => dayCol(view, 1).click());
    expect(dayCol(view, 1).getAttribute("aria-pressed")).not.toBe("true");
    expect(line(view)).toBe("");
    expect(textOf(card(view))).toContain(MEAN_TITLE);
  });

  it("holds one day at a time: another click lets the first go", async () => {
    const view = await showing(POINTS());
    await act(view, () => dayCol(view, 1).click());
    await act(view, () => dayCol(view, 3).click());
    expect(dayCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([dayCol(view, 3)]);
    expect(line(view)).toBe(text3());
  });

  it("shows the pointed day over the held one, and the held one again when the pointer leaves", async () => {
    const view = await showing(POINTS());
    await act(view, () => dayCol(view, 1).click());
    await act(view, () => over(dayCol(view, 3)));
    expect(line(view)).toBe(text3());
    await act(view, () => out(dayCol(view, 3)));
    expect(line(view)).toBe(text1());
  });

  it("holds a day for Enter and for Space, as a click", async () => {
    const view = await showing(POINTS());
    await act(view, () => dayCol(view, 3).focus());
    await act(view, () => void press(dayCol(view, 3), "Enter"));
    expect(dayCol(view, 3).getAttribute("aria-pressed")).toBe("true");
    await act(view, () => void press(dayCol(view, 3), " "));
    expect(dayCol(view, 3).getAttribute("aria-pressed")).not.toBe("true");
  });

  it("lets go of all with Escape, and stops the key only where something was held or pointed at", async () => {
    const view = await showing(POINTS());
    await act(view, () => dayCol(view, 1).click());
    await act(view, () => over(dayCol(view, 3)));
    await act(view, () => dayCol(view, 3).focus());
    const held = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, composed: true, cancelable: true });
    const stop = vi.spyOn(held, "stopPropagation");
    await act(view, () => void dayCol(view, 3).dispatchEvent(held));
    expect(stop).toHaveBeenCalled();
    expect(dayCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([]);
    expect(line(view)).toBe("");
    expect(textOf(card(view))).toContain(MEAN_TITLE);

    // Nothing held or pointed at now: the key goes on to whoever else listens for it.
    await act(view, () => dayCol(view, 3).blur());
    const idle = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, composed: true, cancelable: true });
    const spare = vi.spyOn(idle, "stopPropagation");
    dayCol(view, 3).dispatchEvent(idle);
    expect(spare).not.toHaveBeenCalled();
  });

  describe("by keys", () => {
    it("has one tab stop in the days, at the last day, and one in the hours, at hour 0", async () => {
      const view = await showing(POINTS());
      expect(dayCols(view).filter((c) => c.getAttribute("tabindex") === "0")).toEqual([dayCol(view, 1)]);
      expect(dayCols(view).filter((c) => c.getAttribute("tabindex") === "-1")).toHaveLength(27);
      expect(hourCols(view).filter((c) => c.getAttribute("tabindex") === "0")).toEqual([hourCol(view, 0)]);
      expect(hourCols(view).filter((c) => c.getAttribute("tabindex") === "-1")).toHaveLength(23);
    });

    it("moves the tab stop to the bar shown", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 10).click());
      expect(dayCols(view).filter((c) => c.getAttribute("tabindex") === "0")).toEqual([dayCol(view, 10)]);
      await act(view, () => hourCol(view, 7).click());
      expect(hourCols(view).filter((c) => c.getAttribute("tabindex") === "0")).toEqual([hourCol(view, 7)]);
    });

    it("moves by the arrows, Home and End, and stops at the ends", async () => {
      const view = await showing(POINTS());
      const at = () => (view.root.activeElement as HTMLElement | null)?.getAttribute("data-date");
      await act(view, () => dayCol(view, 1).focus());
      await act(view, () => void pressFocused(view, "ArrowRight"));
      expect(at()).toBe(dateOf(1));
      await act(view, () => void pressFocused(view, "ArrowLeft"));
      expect(at()).toBe(dateOf(2));
      await act(view, () => void pressFocused(view, "ArrowLeft"));
      expect(at()).toBe(dateOf(3));
      await act(view, () => void pressFocused(view, "ArrowRight"));
      expect(at()).toBe(dateOf(2));
      await act(view, () => void pressFocused(view, "Home"));
      expect(at()).toBe(dateOf(28));
      await act(view, () => void pressFocused(view, "ArrowLeft"));
      expect(at()).toBe(dateOf(28));
      await act(view, () => void pressFocused(view, "End"));
      expect(at()).toBe(dateOf(1));
    });

    it("moves among the hours the same way", async () => {
      const view = await showing(POINTS());
      const at = () => (view.root.activeElement as HTMLElement | null)?.getAttribute("data-hour");
      await act(view, () => hourCol(view, 0).focus());
      await act(view, () => void pressFocused(view, "ArrowLeft"));
      expect(at()).toBe("0");
      await act(view, () => void pressFocused(view, "ArrowRight"));
      expect(at()).toBe("1");
      await act(view, () => void pressFocused(view, "End"));
      expect(at()).toBe("23");
      await act(view, () => void pressFocused(view, "ArrowRight"));
      expect(at()).toBe("23");
      await act(view, () => void pressFocused(view, "Home"));
      expect(at()).toBe("0");
    });

    it("shows the day the focus moved to", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 1).focus());
      await act(view, () => void pressFocused(view, "ArrowLeft"));
      await act(view, () => void pressFocused(view, "ArrowLeft"));
      expect(line(view)).toBe(text3());
    });
  });

  describe("the hours", () => {
    it("show the hour the pointer is over, of the average, with its count", async () => {
      const view = await showing(POINTS());
      await act(view, () => over(hourCol(view, 5)));
      expect(line(view)).toBe("05:00 — starts on average: 2.0");
      await act(view, () => out(hourCol(view, 5)));
      expect(line(view)).toBe("");
    });

    it("show the hour of the day that is shown, with that day's own count", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 3).click());
      await act(view, () => over(hourCol(view, 18)));
      expect(line(view)).toBe(`${labelOf(3)} 18:00 — starts: 3`);
    });

    it("show the hour over the day, and the day again once the hour is let go", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 1).click());
      await act(view, () => over(hourCol(view, 5)));
      expect(line(view)).toBe(`${labelOf(1)} 05:00 — starts: 2`);
      await act(view, () => out(hourCol(view, 5)));
      expect(line(view)).toBe(text1());
    });

    it("hold an hour on their own: a day and an hour at once, each let go on its own", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 1).click());
      await act(view, () => hourCol(view, 5).click());
      expect(dayCol(view, 1).getAttribute("aria-pressed")).toBe("true");
      expect(hourCol(view, 5).getAttribute("aria-pressed")).toBe("true");
      expect(line(view)).toBe(`${labelOf(1)} 05:00 — starts: 2`);
      await act(view, () => hourCol(view, 18).click());
      expect(hourCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([hourCol(view, 18)]);
      expect(dayCol(view, 1).getAttribute("aria-pressed")).toBe("true");
      await act(view, () => hourCol(view, 18).click());
      expect(hourCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([]);
      expect(dayCol(view, 1).getAttribute("aria-pressed")).toBe("true");
    });

    it("do not point at an hour for a finger", async () => {
      const view = await showing(POINTS());
      await act(view, () => over(hourCol(view, 5), "touch"));
      expect(line(view)).toBe("");
    });

    it("let go with Escape together with the day", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 1).click());
      await act(view, () => hourCol(view, 5).click());
      await act(view, () => void press(hourCol(view, 5), "Escape"));
      expect(dayCols(view).concat(hourCols(view)).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([]);
      expect(line(view)).toBe("");
    });
  });

  describe("a new answer", () => {
    it("keeps the day held and the day focused, drawn from the same dates", async () => {
      const view = await showing(POINTS());
      await act(view, () => dayCol(view, 3).click());
      await act(view, () => dayCol(view, 8).focus());
      await reread(view);
      expect(dayCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([dayCol(view, 3)]);
      expect((view.root.activeElement as HTMLElement | null)?.getAttribute("data-date")).toBe(dateOf(8));
      expect(textOf(card(view))).toContain(`Starts by hour, ${labelOf(8)}`); // the focused one is pointed at
    });

    it("lets a held day go when its slot is no longer among the 28", async () => {
      let next: unknown = POINTS();
      const view = await mount(() => next);
      await act(view, () => dayCol(view, 28).click());
      expect(dayCol(view, 28).getAttribute("aria-pressed")).toBe("true");
      // The next day: the oldest day is out, a new day is in.
      vi.mocked(Date.now).mockReturnValue(NOW + DAY_S * 1000);
      next = answerOf(daysFor(range(0, 27)));
      await reread(view);
      expect(view.root.querySelector(`.days-plot .day-col[data-date="${dateOf(28)}"]`)).toBeNull();
      expect(dayCols(view)).toHaveLength(28);
      expect(dayCols(view).filter((c) => c.getAttribute("aria-pressed") === "true")).toEqual([]);
      expect(textOf(card(view))).toContain(MEAN_TITLE);
      expect(line(view)).toBe("");
    });
  });

  it("keeps the starts' text out of the energy box", async () => {
    const view = await showing(POINTS());
    await act(view, () => dayCol(view, 1).click());
    await act(view, () => over(hourCol(view, 5)));
    const energy = box(view, "energy");
    expect(energy.querySelector(".starts-line")).toBeNull();
    expect(textOf(energy)).not.toContain(labelOf(1));
    expect(textOf(energy)).not.toContain("starts on average");
  });

  it("gives each button the text the line shows for it", async () => {
    const view = await showing(POINTS());
    await act(view, () => over(dayCol(view, 5)));
    expect(line(view)).toBe(dayCol(view, 5).getAttribute("aria-label"));
    await act(view, () => out(dayCol(view, 5)));
    await act(view, () => over(hourCol(view, 18)));
    expect(line(view)).toBe(hourCol(view, 18).getAttribute("aria-label"));
  });

  it("is not a live region, so a screen reader hears the text once", async () => {
    const view = await showing(POINTS());
    const pointed = view.root.querySelector(".starts-line") as HTMLElement;
    expect(pointed.getAttribute("aria-live")).toBeNull();
    expect(pointed.closest("[aria-live]")).toBeNull();
  });
});

// ================================================================================ the signature

describe("the energy signature's card", () => {
  const energy = (view: Mounted) => box(view, "energy");
  const result = (view: Mounted) => textOf(view.root.querySelector(".result"));
  const range_ = (view: Mounted) => textOf(view.root.querySelector(".result-range"));

  it("says its result first, then its range, the days left out, the legend, the drawing and the line", async () => {
    const view = await showing(answerOf(daysFor(range(1, 28)), { signature: signatureOf({ left_out: 2 }) }));
    const section = energy(view).querySelector(".signature-card") as HTMLElement;
    expect(section).not.toBeNull();
    const parts = [
      section.querySelector("h3"),
      section.querySelector(".result"),
      section.querySelector(".result-range"),
      section.querySelector(".left-out"),
      section.querySelector(".legend"),
      section.querySelector("svg.signature"),
      section.querySelector(".signature-line"),
    ];
    expect(parts.every((p) => p !== null)).toBe(true);
    for (let k = 0; k + 1 < parts.length; k++) {
      expect(Boolean((parts[k] as globalThis.Element).compareDocumentPosition(parts[k + 1] as globalThis.Element) & Node.DOCUMENT_POSITION_FOLLOWING), `part ${k}`).toBe(true);
    }
    expect(textOf(parts[0])).toBe("Energy signature");
  });

  it("names the groups in its legend as the plan does", async () => {
    const view = await showing(FULL());
    const legend = textOf(energy(view).querySelector(".signature-card .legend"));
    expect(legend).toContain("Without control");
    expect(legend).toContain("Under control");
  });

  describe("its result", () => {
    const RESULTS: [string, Record<string, unknown>, string, string][] = [
      [
        "less",
        {},
        "Under control the house takes about 15 % less gas than without it at similar outdoor temperatures.",
        "Pod sterowaniem dom zużywa około 15 % mniej gazu niż bez niego przy podobnej temperaturze na zewnątrz.",
      ],
      [
        "more",
        { comparison: { ...COMPARED, change: 0.2, change_low: 0.05, change_high: 0.4 } },
        "Under control the house takes about 20 % more gas than without it at similar outdoor temperatures.",
        "Pod sterowaniem dom zużywa około 20 % więcej gazu niż bez niego przy podobnej temperaturze na zewnątrz.",
      ],
      [
        "no clear difference",
        { comparison: { ...COMPARED, shown: false } },
        "So far no clear difference in gas with and without control.",
        "Na razie nie widać wyraźnej różnicy w zużyciu gazu ze sterowaniem i bez niego.",
      ],
      [
        "a change that rounds to 0 %",
        { comparison: { ...COMPARED, change: -0.004, change_low: -0.01, change_high: -0.001 } },
        "So far no clear difference in gas with and without control.",
        "Na razie nie widać wyraźnej różnicy w zużyciu gazu ze sterowaniem i bez niego.",
      ],
      [
        "no overlap",
        { comparison: null, observing: fitOf(-0.8, 8, -6, 0), control: fitOf(-0.6, 9, 5, 12) },
        "No comparison yet: the days without control and under control had no outdoor temperature in common.",
        "Jeszcze bez porównania: dni bez sterowania i pod sterowaniem nie miały wspólnych temperatur zewnętrznych.",
      ],
      ["both lines and no comparison", { comparison: null }, "No comparison yet.", "Jeszcze bez porównania."],
      [
        "too few days in both groups",
        { comparison: null, observing: lacking("too_few_days", { days: 3 }), control: lacking("too_few_days", { days: 2 }) },
        "Not enough heating days to compare: without control 3, under control 2, and each needs 7. A day without control comes only while control is off or not set up.",
        "Za mało dni grzania, by porównać: bez sterowania 3, pod sterowaniem 2, a po każdej stronie potrzeba 7. Dzień bez sterowania przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione.",
      ],
      [
        "too few days without control",
        { comparison: null, observing: lacking("too_few_days", { days: 3 }) },
        "Not enough heating days without control to compare: 3, and 7 are needed. Such a day comes only while control is off or not set up.",
        "Za mało dni grzania bez sterowania, by porównać: 3, a potrzeba 7. Taki dzień przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione.",
      ],
      [
        "too few days under control",
        { comparison: null, control: lacking("too_few_days", { days: 2 }) },
        "Not enough heating days under control to compare: 2, and 7 are needed. Such a day comes only when the plugin controls the boiler for an hour or more.",
        "Za mało dni grzania pod sterowaniem, by porównać: 2, a potrzeba 7. Taki dzień przybywa tylko, gdy wtyczka steruje kotłem godzinę lub dłużej.",
      ],
      [
        "too little spread without control",
        { comparison: null, observing: lacking("too_little_spread", { spread_k: 4.5 }) },
        "The days without control are too alike to compare: their outdoor temperatures spread over 4.5 °C, and 8 °C is needed.",
        "Dni bez sterowania są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o 4,5 °C, a potrzeba 8 °C.",
      ],
      [
        "too little spread under control",
        { comparison: null, control: lacking("too_little_spread", { spread_k: 4.5 }) },
        "The days under control are too alike to compare: their outdoor temperatures spread over 4.5 °C, and 8 °C is needed.",
        "Dni pod sterowaniem są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o 4,5 °C, a potrzeba 8 °C.",
      ],
      [
        "not heating without control",
        { comparison: null, observing: lacking("not_heating") },
        "No comparison: on the colder days without control the boiler took no more gas than on the milder ones.",
        "Bez porównania: w chłodniejsze dni bez sterowania kocioł nie zużył więcej gazu niż w cieplejsze.",
      ],
      [
        "not heating under control",
        { comparison: null, control: lacking("not_heating") },
        "No comparison: on the colder days under control the boiler took no more gas than on the milder ones.",
        "Bez porównania: w chłodniejsze dni pod sterowaniem kocioł nie zużył więcej gazu niż w cieplejsze.",
      ],
      [
        "too scattered without control",
        { comparison: null, observing: lacking("too_scattered") },
        "No comparison: the days without control differ too much in gas at similar outdoor temperatures.",
        "Bez porównania: dni bez sterowania za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej.",
      ],
      [
        "too scattered under control",
        { comparison: null, control: lacking("too_scattered") },
        "No comparison: the days under control differ too much in gas at similar outdoor temperatures.",
        "Bez porównania: dni pod sterowaniem za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej.",
      ],
      ["a reason it does not know", { comparison: null, observing: lacking("weather_was_odd") }, "No comparison yet.", "Jeszcze bez porównania."],
      ["a reason with its number missing", { comparison: null, observing: lacking("too_few_days", { days: undefined }) }, "No comparison yet.", "Jeszcze bez porównania."],
    ];

    it.each(RESULTS)("says %s, in both languages", async (_name, change, english, polish) => {
      const answer = answerOf(daysFor(range(1, 28)), { signature: signatureOf(change) });
      expect(result(await showing(answer))).toBe(english);
      expect(result(await showing(answer, { language: "pl" }))).toBe(polish);
    });

    it("gives the range small below for a less and a more only", async () => {
      const less = await showing(answerOf(daysFor(range(1, 28))));
      expect(range_(less)).toBe("Likely 3–27 % less.");
      expect(range_(await showing(answerOf(daysFor(range(1, 28))), { language: "pl" }))).toBe("Prawdopodobnie o 3–27 % mniej.");
      const more = answerOf(daysFor(range(1, 28)), {
        signature: signatureOf({ comparison: { ...COMPARED, change: 0.2, change_low: 0.05, change_high: 0.4 } }),
      });
      expect(range_(await showing(more))).toBe("Likely 5–40 % more.");
      expect(range_(await showing(more, { language: "pl" }))).toBe("Prawdopodobnie o 5–40 % więcej.");
      for (const change of [
        { comparison: { ...COMPARED, shown: false } },
        { comparison: null },
        { comparison: null, control: lacking("not_heating") },
      ]) {
        const none = await showing(answerOf(daysFor(range(1, 28)), { signature: signatureOf(change) }));
        expect(range_(none), JSON.stringify(change)).toBe("");
      }
    });

    it("says the spread rounded down, so it never reads as the needed value", async () => {
      const answer = answerOf(daysFor(range(1, 28)), {
        signature: signatureOf({ comparison: null, observing: lacking("too_little_spread", { spread_k: 7.96 }) }),
      });
      expect(result(await showing(answer))).toBe(
        "The days without control are too alike to compare: their outdoor temperatures spread over 7.9 °C, and 8 °C is needed.",
      );
      expect(result(await showing(answer, { language: "pl" }))).toBe(
        "Dni bez sterowania są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o 7,9 °C, a potrzeba 8 °C.",
      );
    });

    it("says the spread and the needed value in the unit shown: 7.96 K is 14.3 of 14.4 °F", async () => {
      const answer = answerOf(daysFor(range(1, 28)), {
        signature: signatureOf({ comparison: null, observing: lacking("too_little_spread", { spread_k: 7.96 }) }),
      });
      expect(result(await showing(answer, { unit: "°F" }))).toBe(
        "The days without control are too alike to compare: their outdoor temperatures spread over 14.3 °F, and 14.4 °F is needed.",
      );
    });

    it("gives a decimal to the needed value only where it is not whole", async () => {
      const answer = answerOf(daysFor(range(1, 28)), {
        signature: signatureOf({ comparison: null, min_spread_k: 8.5, observing: lacking("too_little_spread", { spread_k: 4.5 }) }),
      });
      expect(result(await showing(answer))).toContain("and 8.5 °C is needed");
    });

    it("takes the days needed from the answer's own rule", async () => {
      const answer = answerOf(daysFor(range(1, 28)), {
        signature: signatureOf({ comparison: null, min_days: 5, observing: lacking("too_few_days", { days: 2 }) }),
      });
      expect(result(await showing(answer))).toContain("2, and 5 are needed");
    });

    it("leaves out R², the balance temperature, the counts and the gas at one temperature", async () => {
      const text = textOf(energy(await showing(FULL())));
      expect(text).not.toMatch(/R²|R2/);
      expect(text).not.toMatch(/balance|no heating gas from|At [-\d.]+ °C/i);
      expect(text).not.toMatch(/\(\d+ days/);
    });
  });

  describe("the days left out", () => {
    const leftOut = (view: Mounted) => view.root.querySelector(".left-out");

    it("are named with their number, where there are any", async () => {
      const answer = answerOf(daysFor(range(1, 28)), { signature: signatureOf({ left_out: 2 }) });
      expect(textOf(leftOut(await showing(answer)))).toBe("Days left out: 2. Their gas was measured with another meter or other gas settings.");
      expect(textOf(leftOut(await showing(answer, { language: "pl" })))).toBe(
        "Pominięte dni: 2. Ich gaz zmierzono innym licznikiem albo przy innych ustawieniach gazu.",
      );
    });

    it.each([
      ["0", 0],
      ["missing", undefined],
      ["null", null],
      ["a text", "2"],
      ["negative", -1],
      ["with a fraction", 1.5],
      ["NaN", Number.NaN],
    ])("are not named where the number is %s", async (_name, value) => {
      const answer = answerOf(daysFor(range(1, 28)), { signature: signatureOf({ left_out: value }) });
      expect(leftOut(await showing(answer))).toBeNull();
    });
  });

  describe("the slopes", () => {
    it("say how much more gas a day each degree colder takes, for each group with a line", async () => {
      const text = textOf(energy(await showing(FULL())));
      expect(text).toContain("Without control: 0.80 m³ more gas a day for each degree colder.");
      expect(text).toContain("Under control: 0.60 m³ more gas a day for each degree colder.");
      const polish = textOf(energy(await showing(FULL(), { language: "pl" })));
      expect(polish).toContain("Bez sterowania: o 0,80 m³ więcej gazu na dzień na każdy stopień chłodniej.");
      expect(polish).toContain("Pod sterowaniem: o 0,60 m³ więcej gazu na dzień na każdy stopień chłodniej.");
    });

    it("are per degree of the unit shown: in °F five ninths of the °C's", async () => {
      const text = textOf(energy(await showing(FULL(), { unit: "°F" })));
      expect(text).toContain("Without control: 0.44 m³ more gas a day for each degree colder.");
      expect(text).toContain("Under control: 0.33 m³ more gas a day for each degree colder.");
    });

    it("are left out for a group with no line", async () => {
      const answer = answerOf(daysFor(range(1, 28)), { signature: signatureOf({ comparison: null, control: lacking("too_few_days", { days: 2 }) }) });
      const text = textOf(energy(await showing(answer)));
      expect(text).toContain("Without control: 0.80 m³ more gas a day for each degree colder.");
      expect(text).not.toContain("Under control: 0.60");
      expect(text).not.toMatch(/Under control: [\d.]+ m³ more gas/);
    });

    it("are written with no unit where the gas is estimated", async () => {
      const text = textOf(energy(await showing(answerOf(daysFor(range(1, 28)), { gas_unit: null, gas_source: "modulation" }))));
      expect(text).toContain("Without control: 0.80 more gas a day for each degree colder.");
      expect(text).toContain("Up: heating gas per day, estimated from the modulation. Across: the day's mean outdoor temperature.");
    });
  });

  describe("the drawing", () => {
    it("has the count of days and the result for its label", async () => {
      const view = await showing(FULL());
      const label = view.root.querySelector("svg.signature")?.getAttribute("aria-label");
      expect(label).toBe(
        `Days: ${DOTS.length}. Under control the house takes about 15 % less gas than without it at similar outdoor temperatures.`,
      );
      const polish = await showing(FULL(), { language: "pl" });
      expect(polish.root.querySelector("svg.signature")?.getAttribute("aria-label")).toBe(
        `Dni: ${DOTS.length}. Pod sterowaniem dom zużywa około 15 % mniej gazu niż bez niego przy podobnej temperaturze na zewnątrz.`,
      );
    });

    it("says what the axes mean, with the meter's unit or without it", async () => {
      expect(textOf(energy(await showing(FULL())))).toContain("Up: heating gas per day (m³). Across: the day's mean outdoor temperature.");
      const noUnit = textOf(energy(await showing(answerOf(daysFor(range(1, 28)), { gas_unit: null, gas_source: "meter" }))));
      expect(noUnit).toContain("Up: heating gas per day, by the gas meter. Across: the day's mean outdoor temperature.");
      expect(noUnit).not.toContain("estimated from the modulation");
    });

    it("draws a dot for each day, the days under control after the days watched", async () => {
      const view = await showing(FULL());
      expect(all(view.root, "svg.signature circle.day")).toHaveLength(4);
      expect(all(view.root, "svg.signature circle.day.observing")).toHaveLength(2);
      expect(all(view.root, "svg.signature circle.day.control")).toHaveLength(2);
      expect(all(view.root, "svg.signature circle.day.hollow")).toHaveLength(1);
    });

    it("leaves out a dot without a finite temperature or gas", async () => {
      const dots = [
        ...DOTS,
        { start: TODAY_S - 5 * DAY_S, outdoor: null, gas: 3, controlled: false, fitted: true },
        { start: TODAY_S - 6 * DAY_S, outdoor: "cold", gas: 3, controlled: false, fitted: true },
        { start: TODAY_S - 7 * DAY_S, outdoor: 2, gas: null, controlled: true, fitted: true },
        { start: TODAY_S - 8 * DAY_S, outdoor: 2, gas: Number.NaN, controlled: true, fitted: true },
        { start: TODAY_S - 8 * DAY_S, outdoor: Number.POSITIVE_INFINITY, gas: 3, controlled: true, fitted: true },
        null,
        "dot",
      ];
      const view = await showing(answerOf(daysFor(range(1, 28)), { signature: signatureOf({ days: dots }) }));
      expect(all(view.root, "svg.signature circle.day")).toHaveLength(4);
      noJunk(view);
    });
  });

  describe("the pointed dot", () => {
    const dot = (view: Mounted, group: "observing" | "control", n = 0) =>
      all<SVGElement & HTMLElement>(view.root, `svg.signature circle.day.${group}`)[n];
    const signatureLine = (view: Mounted) => textOf(view.root.querySelector(".signature-line"));
    const dotText = (k: number, outdoor: string, gas: string, group: string) =>
      `${shortDayLabel(TODAY_S * 1000 - k * DAY_S * 1000, "en", "UTC")}: ${outdoor}, ${gas} — ${group}`;

    it("shows its day by its short date, with the temperature, the gas and the group, as the pointer enters", async () => {
      const view = await showing(FULL());
      await act(view, () => dot(view, "observing", 0).dispatchEvent(new MouseEvent("mouseenter")));
      expect(signatureLine(view)).toBe(dotText(20, "-4.0 °C", "14.8 m³", "Without control"));
      await act(view, () => dot(view, "control", 0).dispatchEvent(new MouseEvent("mouseenter")));
      expect(signatureLine(view)).toBe(dotText(9, "-1.0 °C", "11.2 m³", "Under control"));
    });

    it("lets the text go as the pointer leaves", async () => {
      const view = await showing(FULL());
      await act(view, () => dot(view, "observing", 0).dispatchEvent(new MouseEvent("mouseenter")));
      await act(view, () => dot(view, "observing", 0).dispatchEvent(new MouseEvent("mouseleave")));
      expect(signatureLine(view)).toBe("");
    });

    it("keeps the text, with no leave, until the next dot is pointed at", async () => {
      const view = await showing(FULL());
      await act(view, () => dot(view, "observing", 0).dispatchEvent(new MouseEvent("mouseenter")));
      await act(view, () => dot(view, "observing", 1).dispatchEvent(new MouseEvent("mouseenter")));
      expect(signatureLine(view)).toBe(dotText(15, "6.0 °C", "4.10 m³", "Without control"));
    });

    it("is drawn in Polish too, the group in its own words", async () => {
      const view = await showing(FULL(), { language: "pl" });
      await act(view, () => dot(view, "observing", 0).dispatchEvent(new MouseEvent("mouseenter")));
      expect(signatureLine(view)).toMatch(/[-−]4,0 °C, 14,8 m³ — Bez sterowania$/);
    });

    it("is not the starts' line", async () => {
      const view = await showing(FULL());
      await act(view, () => dot(view, "observing", 0).dispatchEvent(new MouseEvent("mouseenter")));
      expect(line(view)).toBe("");
    });
  });

  describe("a broken signature", () => {
    it.each([
      ["missing", undefined],
      ["null", null],
      ["a text", "garbage"],
      ["with days of another type", { days: "x", observing: lacking("too_few_days"), control: lacking("too_few_days"), comparison: null }],
      ["with days that are none", { days: null, observing: null, control: null, comparison: null }],
      ["with an empty list of days", { days: [], observing: null, control: null, comparison: null }],
    ])("is no day to show where it is %s, and the page draws", async (_name, signature) => {
      const view = await showing(answerOf(daysFor(range(1, 28)), { signature }));
      expect(energy_(view).querySelector(".signature-card")).toBeNull();
      expect(energy_(view).querySelector(".empty")).not.toBeNull();
      expect(card(view)).not.toBeNull(); // the starts do not need the gas
      noJunk(view);
    });

    const energy_ = (view: Mounted) => box(view, "energy");

    it.each([
      ["no fits", { days: DOTS, comparison: null }],
      ["fits that are null", { days: DOTS, observing: null, control: null, comparison: null }],
      ["fits that are texts", { days: DOTS, observing: "x", control: 5, comparison: null }],
      ["a comparison that is a text", { days: DOTS, observing: fitOf(-0.8, 8), control: fitOf(-0.6, 9), comparison: "x" }],
      [
        "a comparison with numbers that are none",
        { days: DOTS, observing: fitOf(-0.8, 8), control: fitOf(-0.6, 9), comparison: { ...COMPARED, change: Number.NaN, change_low: "x" } },
      ],
    ])("is drawn without a crash and without a figure that is none, with %s", async (_name, signature) => {
      const view = await showing(answerOf(daysFor(range(1, 28)), { signature }));
      noJunk(view);
      expect(card(view)).not.toBeNull();
      expect(textOf(view.root.querySelector(".result"))).not.toBe("");
    });

    it("counts a line with a number that is not finite as no line", async () => {
      const broken = { ...fitOf(-0.8, 8), line: { slope: "steep", intercept: Number.NaN, low: -6, high: 8, days: 8, r_squared: 0.9, balance: 15 }, reason: null };
      const answer = answerOf(daysFor(range(1, 28)), { signature: signatureOf({ comparison: null, observing: broken }) });
      const view = await showing(answer);
      noJunk(view);
      expect(textOf(energy_(view))).not.toContain("Without control: ");
      expect(textOf(view.root.querySelector(".result"))).toBe("No comparison yet.");
    });
  });
});

// ================================================================== the gas source and the units

describe("the gas unit", () => {
  it("is the meter's own", async () => {
    const view = await showing(answerOf(daysFor(range(1, 28)), { gas_unit: "kWh", gas_source: "meter" }));
    expect(textOf(box(view, "energy"))).toContain("Up: heating gas per day (kWh).");
  });

  it("is an estimate where the answer names none, and says so", async () => {
    const view = await showing(answerOf(daysFor(range(1, 28)), { gas_unit: null, gas_source: "modulation" }));
    expect(textOf(box(view, "energy"))).toContain("estimated from the modulation");
  });
});
