// @vitest-environment happy-dom
// The Boiler tab's pages in the SDK's fake dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD4): each the very view the plugin's own page shows under that tab,
// drawn with only what the dashboard gives — `hass` and `narrow` —, without the page's header or
// tabs, and never touching the address, which the dashboard owns.
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it, vi } from "vitest";
import { sectionChoice } from "./analyses-sections";
import { ANALYSES_TAG } from "./analyses-view";
import { BURNER_TAG } from "./burner-view";
import { DashboardPage, tabRange } from "./dashboard-views";
import { definition } from "./dashboard/definition";
import { TAB_ID } from "./dashboard/tab";
import { PLUGIN_ID } from "./dashboard/tags";
import { JOURNAL_TAG } from "./journal-view";
import type { JournalEntry } from "./journal";
import { OVERVIEW_TAG } from "./overview";
import { DEFAULT_RANGE, type Range } from "./range";
import { RANGE_TAG } from "./range-picker";
import { STATUS_TAG } from "./status-view";
import type { Installation } from "./types";
import { USE_TAG } from "./use-view";

const INSTALLATION = {
  entry_id: "abc",
  entities: {},
  signals: {},
  boiler: { type: null, dhw: "none", condensing: true },
  circuits: [],
  page_version: "now",
} as unknown as Installation;

/** Each page of the tab and the view of the plugin's page it shows. */
const VIEWS: [page: string, view: string][] = [
  ["overview", OVERVIEW_TAG],
  ["burner", BURNER_TAG],
  ["use", USE_TAG],
  ["analyses", ANALYSES_TAG],
  ["analyses_energy", ANALYSES_TAG],
  ["analyses_diagnostics", ANALYSES_TAG],
  ["journal", JOURNAL_TAG],
  ["status", STATUS_TAG],
];

type View = HTMLElement & { hass: unknown; installation: unknown; range?: Range; updateComplete: Promise<boolean> };
type Answer = (message: Readonly<Record<string, unknown>>) => unknown;

const shownElements: HTMLElement[] = [];

afterEach(() => {
  for (const element of shownElements.splice(0)) element.remove();
  tabRange.pick(DEFAULT_RANGE);
});

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** The plugin answering with the installation, nothing else. */
function installationOnly(installation: Installation = INSTALLATION): Answer {
  return (message) => {
    if (message.type === "vtherm_smart_boiler/installation") return installation;
    throw { code: "unknown_command", message: "not in this test" };
  };
}

function link() {
  const listeners: Array<() => void> = [];
  return {
    listeners,
    addEventListener: (_event: "ready", listener: () => void) => void listeners.push(listener),
    removeEventListener: (_event: "ready", listener: () => void) => {
      const at = listeners.indexOf(listener);
      if (at >= 0) listeners.splice(at, 1);
    },
    ready: () => listeners.slice().forEach((listener) => listener()),
  };
}

/** A page of the tab as the dashboard shows it, the plugin answering with `answer`. */
async function shown(page: string, props: Record<string, unknown> = {}, answer: Answer = installationOnly()) {
  const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
  host.registerPlugin(definition);
  const asked: string[] = [];
  host.hass.setWebSocketHandler((message) => {
    asked.push(String(message.type));
    return answer(message);
  });
  const entry = host.menu(TAB_ID).find((candidate) => candidate.id === `${TAB_ID}.${page}`);
  if (!entry) throw new Error(`no page ${page}`);
  const element = (await host.render(entry, props as never)) as DashboardPage;
  shownElements.push(element);
  await settle();
  await element.updateComplete;
  return { host, element, asked, root: element.shadowRoot as ShadowRoot };
}

/** Records every read of `location` and `history`, through `window` or not, until restored. */
function watchAddress() {
  const touched: string[] = [];
  const undo: Array<() => void> = [];
  for (const target of new Set<object>([globalThis, window])) {
    for (const name of ["location", "history"]) {
      const own = Object.getOwnPropertyDescriptor(target, name);
      const value = (target as Record<string, unknown>)[name];
      Object.defineProperty(target, name, {
        configurable: true,
        get: () => {
          touched.push(name);
          return value;
        },
      });
      undo.push(() => {
        if (own) Object.defineProperty(target, name, own);
        else delete (target as Record<string, unknown>)[name];
      });
    }
  }
  return { touched, restore: () => undo.reverse().forEach((step) => step()) };
}

describe("the Boiler tab's pages", () => {
  it.each(VIEWS)("%s: the page's own view, with hass and the installation, without the page's frame", async (page, tag) => {
    const { element, root, asked } = await shown(page);
    const view = root.querySelector(tag) as View | null;
    expect(view).not.toBeNull();
    expect(view?.hass).toBe(element.hass);
    expect(view?.installation).toBe(INSTALLATION);
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
    // One view, the page's content only: no header, title, menu button nor tabs of the page's.
    expect(root.querySelectorAll(VIEWS.map(([, other]) => other).join(","))).toHaveLength(1);
    expect(root.querySelector("header, h1, nav, ha-menu-button")).toBeNull();
  });

  it.each([
    // I22.19: the journal reads the settings' own texts too, for the labels of what a save changed.
    ["journal", JOURNAL_TAG, ["entity/vtherm_smart_boiler", "options/vtherm_smart_boiler"]],
    ["status", STATUS_TAG, ["entity/vtherm_smart_boiler"]],
  ])("%s: the plugin's own texts in the user's language, as the page hands them over", async (page, tag, categories) => {
    const { element, root } = await shown(page);
    const texts = (key: string) => `text of ${key}`;
    const asked: string[] = [];
    element.hass = {
      ...(element.hass as object),
      loadBackendTranslation: async (category: string, integration?: string) => {
        asked.push(`${category}/${integration}`);
        return texts;
      },
    } as never;
    await element.updateComplete;
    await settle();
    await element.updateComplete;
    expect([...asked].sort()).toEqual(categories);
    expect((root.querySelector(tag) as View & { texts: unknown }).texts).toBe(texts);
  });

  it("never reads nor writes the address, as it is drawn, a range picked or the screen narrowed", async () => {
    const address = watchAddress();
    try {
      for (const [page] of VIEWS) {
        const { element, root } = await shown(page, { narrow: true });
        element.narrow = false;
        await element.updateComplete;
        if (page === "overview") {
          const overview = root.querySelector(OVERVIEW_TAG) as View;
          const picker = overview.shadowRoot?.querySelector(RANGE_TAG) as View;
          (picker.shadowRoot?.querySelectorAll<HTMLButtonElement>("button.preset")[2] as HTMLButtonElement).click();
          await settle();
          await element.updateComplete;
        }
      }
      expect(address.touched).toEqual([]);
    } finally {
      address.restore();
    }
  });

  it.each([
    ["analyses", "burner", true],
    ["analyses_energy", "energy", true],
    ["analyses_diagnostics", "diagnostics", false],
  ])("%s: its one part of the analyses, no row of sub-tabs, the days read only where they are drawn", async (page, section, days) => {
    // The sub-tab last picked on the plugin's own page changes nothing here.
    sectionChoice.section = section === "energy" ? "diagnostics" : "energy";
    try {
      const { root, asked } = await shown(page);
      const view = root.querySelector(ANALYSES_TAG) as View;
      await view.updateComplete;
      const inside = view.shadowRoot as ShadowRoot;
      expect(inside.querySelector("nav, button.section")).toBeNull();
      const boxes = [...inside.querySelectorAll<HTMLElement>("div.box")];
      expect(boxes.map((box) => [box.dataset.section, box.hidden])).toEqual([[section, false]]);
      expect(asked.includes("vtherm_smart_boiler/days")).toBe(days);
      expect(inside.querySelector("vtherm-smart-boiler-gateway-health") !== null).toBe(section === "diagnostics");
      expect(sectionChoice.section).not.toBe(section); // nor does the page here change that pick
    } finally {
      sectionChoice.section = "burner";
    }
  });

  it("draws the same view on a phone and keeps it as the screen widens", async () => {
    const { element, root } = await shown("overview", { narrow: true });
    expect(element.narrow).toBe(true);
    const view = root.querySelector(OVERVIEW_TAG);
    expect(view).not.toBeNull();
    element.narrow = false;
    await element.updateComplete;
    expect(root.querySelector(OVERVIEW_TAG)).toBe(view);
  });
});

describe("the curve on the Overview page", () => {
  it("is saved as on the page: by the curve card itself, for an administrator, the installation read again after", async () => {
    const after = { ...INSTALLATION, entry_id: "after the save" } as Installation;
    const answers = [INSTALLATION, after];
    const { root, asked } = await shown("overview", {}, (message) => {
      if (message.type !== "vtherm_smart_boiler/installation") throw { code: "unknown_command" };
      return answers.shift();
    });
    const overview = root.querySelector(OVERVIEW_TAG) as View;
    const curve = overview.shadowRoot?.querySelector("vtherm-smart-boiler-curve") as View & {
      hass: { user?: { is_admin: boolean } };
    };
    expect(curve).not.toBeNull();
    expect(curve.hass.user?.is_admin).toBe(true); // the fake dashboard's user: an administrator
    expect(curve.installation).toBe(INSTALLATION);
    // The 2 s the page waits before asking again, as the plugin reloads, passed at once.
    const timer = vi.spyOn(window, "setTimeout").mockImplementation(((done: () => void) => {
      done();
      return 0;
    }) as unknown as typeof window.setTimeout);
    try {
      // What the card says once its save went through (curve-card.ts), heard through the views.
      curve.dispatchEvent(new CustomEvent("installation-changed", { bubbles: true, composed: true }));
      await settle();
      await overview.updateComplete;
    } finally {
      timer.mockRestore();
    }
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(2);
    expect((root.querySelector(OVERVIEW_TAG) as View).installation).toBe(after);
  });
});

describe("the tab's time range", () => {
  const YESTERDAY: Range = { kind: "preset", preset: "yesterday" };

  it("gives the Overview the page's picker, whose pick changes the range it shows", async () => {
    const { element, root } = await shown("overview");
    const overview = root.querySelector(OVERVIEW_TAG) as View & { picker: boolean };
    expect(overview.picker).toBe(true);
    expect(overview.range).toEqual(DEFAULT_RANGE);
    const picker = overview.shadowRoot?.querySelector(RANGE_TAG) as View;
    expect(picker).not.toBeNull();
    (picker.shadowRoot?.querySelectorAll<HTMLButtonElement>("button.preset")[2] as HTMLButtonElement).click();
    await settle();
    await element.updateComplete;
    await overview.updateComplete;
    expect(overview.range).toEqual(YESTERDAY);
    expect((overview.shadowRoot?.querySelector(RANGE_TAG) as View).range).toEqual(YESTERDAY);
  });

  it("is one for the Overview and the Burner page, as on the page: the one opened next shows it", async () => {
    const overview = await shown("overview");
    (overview.root.querySelector(OVERVIEW_TAG) as View).dispatchEvent(
      new CustomEvent("range-changed", { detail: YESTERDAY, bubbles: true, composed: true }),
    );
    await overview.element.updateComplete;
    const burner = await shown("burner");
    expect((burner.root.querySelector(BURNER_TAG) as View).range).toEqual(YESTERDAY);
    // A day picked on the Burner page: the Overview, still open, follows it too.
    const day: Range = { kind: "days", from: "2026-12-01", to: "2026-12-01" };
    (burner.root.querySelector(BURNER_TAG) as View).dispatchEvent(
      new CustomEvent("range-changed", { detail: day, bubbles: true, composed: true }),
    );
    await overview.element.updateComplete;
    expect((overview.root.querySelector(OVERVIEW_TAG) as View).range).toEqual(day);
  });
});

describe("the page left open over an update", () => {
  it("reads the installation again once the connection is back, and says to reload a page no longer served", async () => {
    const answers = [INSTALLATION, { ...INSTALLATION, page_version: "new" }];
    const connection = link();
    const reloads: number[] = [];
    const { element, root, asked } = await shown(
      "burner",
      { ownVersion: "now", reload: () => reloads.push(1) },
      (message) => {
        if (message.type !== "vtherm_smart_boiler/installation") throw { code: "unknown_command" };
        return answers.shift();
      },
    );
    // The fake dashboard's hass has no connection: the one Home Assistant gives, handed afresh.
    element.hass = { ...(element.hass as object), connection } as never;
    await element.updateComplete;
    expect(connection.listeners).toHaveLength(1);
    expect(root.querySelector(".stale")).toBeNull();
    connection.ready(); // Home Assistant restarted after an update, the connection back
    await settle();
    await element.updateComplete;
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(2);
    const notice = root.querySelector('.stale[role="status"]');
    expect(notice?.textContent).toContain("Smart Boiler has been updated: this page is still the old version.");
    (notice?.querySelector("button") as HTMLButtonElement).click();
    expect(reloads).toEqual([1]);
    expect(root.querySelector(BURNER_TAG)).not.toBeNull(); // the view stays below the notice
    element.remove();
    expect(connection.listeners).toHaveLength(0);
  });

  it("says nothing where the version is not known, as from an older plugin", async () => {
    const older = { ...INSTALLATION, page_version: undefined } as Installation;
    const { root } = await shown("journal", { ownVersion: "now" }, installationOnly(older));
    expect(root.querySelector(".stale")).toBeNull();
    expect(root.querySelector(JOURNAL_TAG)).not.toBeNull();
  });
});

describe("the Journal page", () => {
  it("offers no 'Show on the chart': the dashboard alone switches its pages", async () => {
    const entry: JournalEntry = {
      at: Date.now() / 1000 - 3600,
      kind: "alarm_on",
      subject: "long_burn",
      level: "warning",
      reasons: ["water_too_cool"],
      why: { facts: [["finding", "water_too_cool", "code"]], rows: [] },
    };
    const { root } = await shown("journal", {}, (message) => {
      if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
      if (message.type === "vtherm_smart_boiler/journal") return { entries: [entry], days: 14, max: 2000 };
      throw { code: "unknown_command" };
    });
    const journal = root.querySelector(JOURNAL_TAG) as View & { chart: boolean; toggleWhy(entry: JournalEntry): void };
    await settle();
    journal.toggleWhy(entry);
    await journal.updateComplete;
    expect(journal.chart).toBe(false);
    expect(journal.shadowRoot?.querySelector(".why")).not.toBeNull();
    expect(journal.shadowRoot?.querySelector(".to-chart")).toBeNull();
    // On the plugin's own page the same view offers it.
    journal.chart = true;
    await journal.updateComplete;
    expect(journal.shadowRoot?.querySelector(".to-chart")).not.toBeNull();
  });
});
