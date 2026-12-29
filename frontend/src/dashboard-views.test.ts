// @vitest-environment happy-dom
// The plugin's views in the SDK's fake dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD2): drawn with only what the dashboard gives — `hass` and
// `narrow` —, each reads the installation itself.
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it, vi } from "vitest";
import {
  DashboardAnalyses,
  DashboardAnalysesDiagnostics,
  DashboardAnalysesEnergy,
  DashboardBurner,
  DashboardJournal,
  DashboardOverview,
  DashboardPage,
  DashboardStatus,
  DashboardUse,
  DashboardView,
} from "./dashboard-views";
import { definition } from "./dashboard/definition";
import { TAB_ID } from "./dashboard/tab";
import { OVERVIEW_PAGE_TAG, PLUGIN_ID } from "./dashboard/tags";
import { PARTS } from "./overview";
import { SmartBoilerSettings } from "./settings-view";
import type { Installation } from "./types";

const INSTALLATION = {
  entry_id: "abc",
  entities: {},
  signals: {},
  boiler: { type: null, dhw: "none", condensing: true },
  circuits: [],
} as unknown as Installation;

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** The overview page as the dashboard shows it, the plugin answering with `answer`. */
async function shown(answer: (message: Readonly<Record<string, unknown>>) => unknown, language = "en") {
  const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
  host.registerPlugin(definition);
  host.hass.setLanguage(language);
  const asked: unknown[] = [];
  host.hass.setWebSocketHandler((message) => {
    asked.push(message.type);
    return answer(message);
  });
  const element = (await host.render(host.menu(TAB_ID)[0], { narrow: true })) as DashboardOverview;
  await settle();
  await element.updateComplete;
  return { element, asked, root: element.shadowRoot as ShadowRoot };
}

describe("the overview as a page of the plugin's tab", () => {
  it("is defined by the page's module, once", () => {
    expect(customElements.get(OVERVIEW_PAGE_TAG)).toBe(DashboardOverview);
  });

  it("reads the installation itself and shows every part of the overview", async () => {
    const { element, asked, root } = await shown((message) => {
      if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
      throw { code: "unknown_command", message: "not in this test" };
    });
    expect(element.narrow).toBe(true);
    expect(asked[0]).toBe("vtherm_smart_boiler/installation");
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
    const overview = root.querySelector("vtherm-smart-boiler-overview") as unknown as {
      installation: unknown;
      parts: unknown;
      hass: unknown;
    };
    expect(overview).not.toBeNull();
    expect(overview.installation).toBe(INSTALLATION);
    expect(overview.parts).toEqual(PARTS);
    expect(overview.hass).toBe(element.hass);
  });

  // W38-D1: only the widget "The last 24 h" sets `modulation-below` and `plain`; the tab keeps the
  // modulation above the day's charts, with the range picker above both, and a box for each.
  it("sets neither modulation-below nor plain, whatever the installation's modulation signal", async () => {
    for (const modulation of [undefined, "sensor.modulation", "", "   ", 5, null]) {
      const installation = { ...INSTALLATION, signals: modulation === undefined ? {} : { modulation } } as unknown as Installation;
      const { root } = await shown(() => installation);
      const overview = root.querySelector("vtherm-smart-boiler-overview") as unknown as HTMLElement & {
        parts: unknown;
        picker: unknown;
        modulationBelow: unknown;
        plain: unknown;
      };
      expect(overview, String(modulation)).not.toBeNull();
      expect(overview.hasAttribute("modulation-below"), String(modulation)).toBe(false);
      expect(overview.hasAttribute("plain"), String(modulation)).toBe(false);
      expect(overview.modulationBelow ?? false).toBe(false);
      expect(overview.plain ?? false).toBe(false);
      expect(overview.parts).toEqual(PARTS);
      expect(overview.picker).toBe(true);
    }
  });

  it("asks once, however often the dashboard hands it a new hass", async () => {
    const { element, asked } = await shown(() => INSTALLATION);
    element.hass = { ...(element.hass as object) } as typeof element.hass;
    await element.updateComplete;
    await settle();
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
  });

  it("reads the installation again after a save from it, once the plugin runs again", async () => {
    const after = { ...INSTALLATION, entry_id: "after the save" } as Installation;
    const answers: unknown[] = [INSTALLATION, { code: "not_running" }, after];
    const { element, root, asked } = await shown((message) => {
      if (message.type !== "vtherm_smart_boiler/installation") throw { code: "unknown_command" };
      const answer = answers.shift();
      if (answer && (answer as { code?: string }).code === "not_running") throw answer;
      return answer;
    });
    const waits: number[] = [];
    const timer = vi.spyOn(window, "setTimeout").mockImplementation(((done: () => void, ms: number) => {
      waits.push(ms);
      done();
      return 0;
    }) as unknown as typeof window.setTimeout);
    try {
      const overview = root.querySelector("vtherm-smart-boiler-overview") as HTMLElement & { installation: unknown };
      overview.dispatchEvent(new CustomEvent("installation-changed"));
      for (let i = 0; i < 10 && answers.length; i += 1) await settle();
      await settle();
      expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(3);
      expect(waits).toEqual([2000, 2000]); // asked again while the reload runs
      await element.updateComplete;
      const shownNow = root.querySelector("vtherm-smart-boiler-overview") as HTMLElement & { installation: unknown };
      expect(shownNow.installation).toBe(after);
    } finally {
      timer.mockRestore();
    }
  });

  it("says, in the user's language, that the plugin is not running", async () => {
    const { root } = await shown(() => {
      throw { code: "not_running", message: "Smart Boiler is not set up" };
    }, "pl");
    expect(root.textContent).toContain("Smart Boiler nie działa");
    expect(root.querySelector("vtherm-smart-boiler-overview")).toBeNull();
  });

  it("tells an error as one, without a card of its own", async () => {
    const { root } = await shown(() => {
      throw { code: "unknown_error", message: "boom" };
    });
    const alert = root.querySelector('[role="alert"]');
    expect(alert?.textContent).toContain("boom");
    expect(root.querySelector("ha-card")).toBeNull();
  });

  it("tells an incomplete answer in its own words, never [object Object]", async () => {
    const { root } = await shown(() => ({ entry_id: "abc" }));
    expect(root.textContent).toContain("the answer is incomplete");
    expect(root.textContent).not.toContain("[object Object]");
  });
});

/** The declarations of every `:host` rule of `styles`, in order: the last one wins. */
function host(styles: unknown): Record<string, string> {
  const css = String(styles).replace(/\/\*[\s\S]*?\*\//g, "");
  const found: Record<string, string> = {};
  for (const [, selectors, body] of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!selectors.split(",").some((one) => one.trim() === ":host")) continue;
    for (const line of body.split(";")) {
      const at = line.indexOf(":");
      if (at > 0) found[line.slice(0, at).trim()] = line.slice(at + 1).trim();
    }
  }
  return found;
}

describe("the tab's pages' gutter", () => {
  // The dashboard gives a plugin's page the bare content area; its own pages pad themselves 16 px
  // from its menu and the screen's edges. happy-dom lays nothing out: the browser tests
  // (`npm run e2e`, checks.mjs) measure it.
  const PAGES = {
    DashboardOverview,
    DashboardBurner,
    DashboardAnalyses,
    DashboardUse,
    DashboardAnalysesEnergy,
    DashboardAnalysesDiagnostics,
    DashboardJournal,
    DashboardStatus,
  };

  it("pads every page of the tab 16 px, as the settings, its last page", () => {
    expect(host(SmartBoilerSettings.styles)).toMatchObject({ padding: "16px", "box-sizing": "border-box" });
    for (const [name, page] of Object.entries(PAGES)) {
      expect(page.prototype, name).toBeInstanceOf(DashboardPage);
      expect(host(page.styles), name).toMatchObject({ display: "block", padding: "16px", "box-sizing": "border-box" });
    }
  });

  it("leaves a widget's view without one: the dashboard draws its box", () => {
    expect(Object.keys(host(DashboardView.styles)).filter((name) => name.startsWith("padding"))).toEqual([]);
  });
});
