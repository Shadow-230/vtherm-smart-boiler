// @vitest-environment happy-dom
// The plugin's definition in the SDK's fake dashboard, which validates and places it with the
// dashboard's own code (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD2).
import { assertCompleteTranslations, createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import { PARTS, definition, merged } from "./definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./fake-natives";
import { TAB_ID } from "./tab";
import { OVERVIEW_PAGE_TAG, PLUGIN_ID } from "./tags";
import { LANGUAGES, catalogOf, translations } from "./translations";

/** The plugin registered after the dashboard's own plugins, as the dashboard loads them. */
function registered() {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) expect(host.registerPlugin(native)).toEqual([]);
  return { host, issues: host.registerPlugin(definition) };
}

describe("the plugin's definition for the dashboard", () => {
  it("registers without an issue, under the identifier the plugin registers in Python", () => {
    const { host, issues } = registered();
    expect(definition.id).toBe("vtherm_smart_boiler");
    expect(issues).toEqual([]);
    expect(host.issues()).toEqual([]);
  });

  it("puts its own tab in the top bar, the overview its first page", () => {
    const { host } = registered();
    const tabs = host.resolved("top_tab").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(tabs.map((entry) => entry.id)).toEqual([TAB_ID]);
    const pages = host.menu(TAB_ID);
    expect(pages[0].id).toBe(`${TAB_ID}.overview`); // the others: tab.test.ts
    expect(pages[0].contribution).toMatchObject({ component: OVERVIEW_PAGE_TAG });
  });

  it("shows its tab for every user the dashboard shows it to", () => {
    const { host } = registered();
    const ours = host.resolved("top_tab").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(host.visible(ours, { hass: host.hass })).toHaveLength(1);
    expect(host.visible(host.menu(TAB_ID), { hass: host.hass })).toHaveLength(host.menu(TAB_ID).length);
  });

  it("titles each entry from its catalog, in English and in Polish", () => {
    const titles = Object.values(definition.contributions)
      .flat()
      .map((entry) => (entry as { title?: string }).title)
      .filter((title): title is string => title !== undefined);
    expect(titles.slice(0, 2)).toEqual(["tab.title", "tab.overview"]);
    expect(titles).toEqual(expect.arrayContaining(["tab.settings", "config.title"]));
    for (const title of titles) expect(translations.english[title]).toBeTruthy();
    expect(translations.resolve("en", "tab.title")).toBe("Smart Boiler");
    expect(translations.resolve("pl", "tab.title")).toBe("Smart Boiler");
    expect(translations.resolve("pl-PL", "tab.overview")).toBe("Przegląd");
  });

  it("keeps the catalog of every language complete", async () => {
    expect(LANGUAGES).toEqual(["pl"]);
    await assertCompleteTranslations(translations, [...LANGUAGES]);
  });
});

describe("the parts of the definition", () => {
  it("flattens a nested section of the translations", () => {
    expect(catalogOf({ tab: { title: "Boiler", sub: { a: "A" } }, b: "B" })).toEqual({
      "tab.title": "Boiler",
      "tab.sub.a": "A",
      b: "B",
    });
  });

  it("merges the parts' contributions by hook, in the parts' order", () => {
    const one = { top_tab: [{ id: "a", title: "t" }] };
    const two = { top_tab: [{ id: "b", title: "t" }], tab_page: [] };
    expect(merged([one, two])).toEqual({
      top_tab: [{ id: "a", title: "t" }, { id: "b", title: "t" }],
      tab_page: [],
    });
    expect(merged(PARTS)).toEqual(definition.contributions);
  });
});
