// @vitest-environment happy-dom
// The settings' two places in the dashboard (docs/en/development/plans/plan-vtherm-dashboard.md,
// VD6): one entry of the Configuration menu, and the last page of the plugin's own tab — the same
// element in both, placed by the SDK's fake dashboard with the dashboard's own code.
import { CORE_TOP_TABS } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";
import { definition } from "./definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./fake-natives";
import { contributions, SETTINGS_ID } from "./settings";
import { noteSettingsStatus, settingsStatus } from "./settings-status";
import { TAB_ID } from "./tab";
import { PLUGIN_ID, SETTINGS_TAG } from "./tags";
import { translations } from "./translations";

/** The plugin registered after the dashboard's own plugins, as the dashboard loads them, so the
 * Overview widgets' placements (VD3) find their targets. */
function registered() {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  return { host, issues: host.registerPlugin(definition) };
}

afterEach(() => noteSettingsStatus(undefined));

describe("the settings in the dashboard", () => {
  it("are one entry of the Configuration menu, with its own save actions", () => {
    const { host, issues } = registered();
    expect(issues).toEqual([]);
    const ours = host.resolved("general_config").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(ours.map((entry) => entry.id)).toEqual([SETTINGS_ID]);
    expect(ours[0].contribution).toMatchObject({ component: SETTINGS_TAG, save_actions: "component" });
    const menu = host.menu(CORE_TOP_TABS.configuration).filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(menu.map((entry) => entry.id)).toEqual([SETTINGS_ID]);
    expect(host.visible(menu, { hass: host.hass, values: {} })).toHaveLength(1);
  });

  it("are the last page of the plugin's own tab, the same element", () => {
    const { host } = registered();
    const pages = host.menu(TAB_ID);
    expect(pages.at(-1)?.id).toBe(`${TAB_ID}.settings`);
    expect(pages.at(-1)?.contribution).toMatchObject({ component: SETTINGS_TAG });
    expect(host.issues()).toEqual([]);
  });

  it("are named in English and in Polish", () => {
    expect(translations.resolve("en", "config.title")).toBe("Boiler (Smart Boiler)");
    expect(translations.resolve("pl", "config.title")).toBe("Kocioł (Smart Boiler)");
    expect(translations.resolve("en", "tab.settings")).toBe("Settings");
    expect(translations.resolve("pl", "tab.settings")).toBe("Ustawienia");
    expect(translations.english[contributions.general_config[0].group]).toBeTruthy();
  });

  it("show in the menu the state the settings last read, and none before", () => {
    const { host } = registered();
    const entry = host.resolved("general_config").find((found) => found.id === SETTINGS_ID);
    if (!entry) throw new Error("no settings entry");
    const context = { hass: host.hass, values: {} };
    expect(settingsStatus()).toBeUndefined();
    expect(host.status(entry, context)).toBeUndefined();
    noteSettingsStatus({ kind: "incomplete", missing: 2 });
    expect(host.status(entry, context)).toEqual({ kind: "incomplete", missing: 2 });
    noteSettingsStatus({ kind: "complete" });
    expect(host.status(entry, context)).toEqual({ kind: "complete" });
    expect(host.statusErrors()).toEqual([]);
  });
});
