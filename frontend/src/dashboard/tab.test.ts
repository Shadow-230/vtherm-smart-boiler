// The Boiler tab's pages in the SDK's fake dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD4): the views of the plugin's own page, in its order and under its
// names, placed with the dashboard's own code.
import type { TabPageContribution } from "@vtherm/dashboard-sdk";
import { createFakeHass, createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import built from "../../../custom_components/vtherm_smart_boiler/frontend/vtherm-smart-boiler-dashboard.js?raw";
import page from "../../../custom_components/vtherm_smart_boiler/frontend/vtherm-smart-boiler-panel.js?raw";
import { analyses as enAnalyses, dashboard as enDashboard, tabs as enTabs } from "../../../custom_components/vtherm_smart_boiler/frontend/translations/en.json";
import { analyses as plAnalyses, dashboard as plDashboard, tabs as plTabs } from "../../../custom_components/vtherm_smart_boiler/frontend/translations/pl.json";
import { definition } from "./definition";
import { CORE_TABS, NATIVE_IDS, NATIVE_PLUGINS } from "./fake-natives";
import { ADD_ONS_TAB, PAGES, TAB_ID } from "./tab";
import {
  ANALYSES_DIAGNOSTICS_PAGE_TAG,
  ANALYSES_ENERGY_PAGE_TAG,
  ANALYSES_PAGE_TAG,
  BURNER_PAGE_TAG,
  JOURNAL_PAGE_TAG,
  OVERVIEW_PAGE_TAG,
  PLUGIN_ID,
  STATUS_PAGE_TAG,
  USE_PAGE_TAG,
} from "./tags";
import { translations } from "./translations";

const ORDER = ["overview", "burner", "analyses", "use", "analyses_energy", "analyses_diagnostics", "journal", "status"];
/** The menu as the owner agreed it (2026-12-28 and 29): each heading's key with the pages under it. */
const MENU: [group: string | undefined, pages: string[]][] = [
  [undefined, ["overview"]],
  ["tab_group.burner", ["burner", "analyses"]],
  ["tab_group.energy", ["use", "analyses_energy"]],
  ["tab_group.diagnostics", ["analyses_diagnostics", "journal", "status"]],
  ["tab_group.configuration", ["settings"]],
];

/** The plugin registered after the dashboard's own plugins, as the dashboard loads them, so the
 * Overview widgets' placements (VD3) find their targets. */
function registered() {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  return { host, issues: host.registerPlugin(definition) };
}

describe("the Boiler tab in the top bar", () => {
  const ids = (host: ReturnType<typeof createFakeHost>) => host.resolved("top_tab").map((entry) => entry.id);

  it("stands right before VT add-ons, after the Dashboard and the Thermostats (decision 3)", () => {
    const { host, issues } = registered();
    expect(issues).toEqual([]);
    expect(ids(host)).toEqual([CORE_TABS.dashboard, CORE_TABS.thermostats, TAB_ID, ADD_ONS_TAB, CORE_TABS.configuration]);
  });

  it("follows the Thermostats for a user who is not shown VT add-ons", () => {
    const { host } = registered();
    const user = createFakeHass({ isAdmin: false });
    expect(host.visible(host.resolved("top_tab"), { hass: user }).map((entry) => entry.id)).toEqual([
      CORE_TABS.dashboard,
      CORE_TABS.thermostats,
      TAB_ID,
      CORE_TABS.configuration,
    ]);
  });

  it("goes last of the bar's start in a dashboard without VT add-ons, which notes the missing target", () => {
    const natives = NATIVE_PLUGINS.filter((native) => native.id !== "core_complements");
    const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...natives.map((native) => native.id), PLUGIN_ID] });
    for (const native of natives) host.registerPlugin(native);
    const issues = host.registerPlugin(definition);
    expect(issues.map((issue) => [issue.level, issue.code, issue.contributionId])).toEqual([["warning", "target_missing", TAB_ID]]);
    expect(ids(host)).toEqual([CORE_TABS.dashboard, CORE_TABS.thermostats, TAB_ID, CORE_TABS.configuration]);
  });
});

describe("the Boiler tab's pages", () => {
  it("lists the page's views first, in the menu's order, each placed without an issue", () => {
    const { host, issues } = registered();
    expect(issues).toEqual([]);
    expect(host.issues()).toEqual([]);
    const menu = host.menu(TAB_ID);
    expect(menu.slice(0, ORDER.length).map((entry) => entry.id)).toEqual(ORDER.map((name) => `${TAB_ID}.${name}`));
    expect(menu.slice(0, ORDER.length).map((entry) => (entry.contribution as { component: string }).component)).toEqual([
      OVERVIEW_PAGE_TAG,
      BURNER_PAGE_TAG,
      ANALYSES_PAGE_TAG,
      USE_PAGE_TAG,
      ANALYSES_ENERGY_PAGE_TAG,
      ANALYSES_DIAGNOSTICS_PAGE_TAG,
      JOURNAL_PAGE_TAG,
      STATUS_PAGE_TAG,
    ]);
    expect(PAGES.map((page) => page.name)).toEqual(ORDER);
  });

  it("has the headings by subject, each once over its own pages, the settings last", () => {
    const { host } = registered();
    const runs: [string | undefined, string[]][] = [];
    for (const entry of host.menu(TAB_ID)) {
      const group = (entry.contribution as TabPageContribution).group;
      const name = entry.id.slice(TAB_ID.length + 1);
      const last = runs.at(-1);
      if (last && last[0] === group) last[1].push(name);
      else runs.push([group, [name]]);
    }
    expect(runs).toEqual(MENU);
  });

  it("gives each heading its text in English and in Polish", () => {
    const told = (language: string) => MENU.flatMap(([group]) => (group ? [translations.resolve(language, group)] : []));
    expect(told("en")).toEqual(["Burner", "Energy", "Diagnostics", "Configuration"]);
    expect(told("pl")).toEqual(["Palnik", "Energia", "Diagnostyka", "Konfiguracja"]);
  });

  it("keeps the order wherever a later part puts its own page", () => {
    // A page of another part, contributed before the tab's and placed last: the plugin's own stay together, first.
    const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
    for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
    const later: TabPageContribution = {
      id: `${TAB_ID}.later`,
      tab: TAB_ID,
      title: "tab.title",
      component: "x-later",
      placement: { last: true },
    };
    const contributions = { ...definition.contributions, tab_page: [later, ...(definition.contributions.tab_page ?? [])] };
    expect(host.registerPlugin({ ...definition, contributions })).toEqual([]);
    const ids = host.menu(TAB_ID).map((entry) => entry.id);
    expect(ids.slice(0, ORDER.length)).toEqual(ORDER.map((name) => `${TAB_ID}.${name}`));
    expect(ids.slice(ORDER.length)).toContain(later.id); // beside VD6's Settings, also placed last
  });

  it("shows every page to every user the dashboard shows the tab to", () => {
    const { host } = registered();
    const menu = host.menu(TAB_ID);
    expect(host.visible(menu, { hass: host.hass })).toHaveLength(menu.length);
  });

  it("names each page as the page names its tab, in English and in Polish", () => {
    for (const name of ORDER.filter((page) => !page.startsWith("analyses"))) {
      const key = `tab.${name}`;
      expect((enDashboard.tab as Record<string, string>)[name]).toBe((enTabs as Record<string, string>)[name]);
      expect((plDashboard.tab as Record<string, string>)[name]).toBe((plTabs as Record<string, string>)[name]);
      expect(translations.resolve("en", key)).toBe((enTabs as Record<string, string>)[name]);
      expect(translations.resolve("pl-PL", key)).toBe((plTabs as Record<string, string>)[name]);
    }
    // The analyses' three under their sub-tabs' names; the energy signature under its card's, as its
    // heading is "Energy" already.
    for (const [language, tab, analyses] of [
      ["en", enDashboard.tab, enAnalyses],
      ["pl", plDashboard.tab, plAnalyses],
    ] as const) {
      expect(tab.analyses, language).toBe(analyses.sections.burner);
      expect(tab.analyses_energy, language).toBe(analyses.signature);
      expect(tab.analyses_diagnostics, language).toBe(analyses.sections.diagnostics);
    }
    expect(translations.resolve("en", "tab.burner")).toBe("Burner");
    expect(translations.resolve("pl", "tab.journal")).toBe("Dziennik");
    expect(translations.resolve("en", "tab.status")).toBe("Status and alarms");
    expect(translations.resolve("pl", "tab.status")).toBe("Stan i alarmy");
  });
});

describe("the built modules", () => {
  it("name each page in the dashboard's module, and define it in the page's", () => {
    for (const { component } of PAGES) {
      expect(built).toContain(component);
      expect(page).toContain(component);
    }
  });
});
