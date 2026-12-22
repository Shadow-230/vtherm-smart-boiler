// @vitest-environment happy-dom
// The dashboard's module as it loads (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD2):
// the page's module by the cards' own address, once, before the registration.
import { DashboardNotFoundError } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";
import { definition } from "./definition";
import { TAB_ID } from "./tab";
import { PLUGIN_ID } from "./tags";
import { MAIN_MODULE, mainModuleUrl, start } from "./start";

const OWN = "http://ha.local:8123/vtherm_smart_boiler_frontend/vtherm-smart-boiler-dashboard.js?v=0123456789ab&panel=ba9876543210";
const CARDS = "http://ha.local:8123/vtherm_smart_boiler_frontend/vtherm-smart-boiler-panel.js?v=ba9876543210";

let host = createFakeHost({ knownPlugins: [PLUGIN_ID] });

afterEach(() => host.uninstall());

describe("the page's module", () => {
  it("is the one the cards load: the same folder, the page's version", () => {
    expect(MAIN_MODULE).toBe("vtherm-smart-boiler-panel.js");
    expect(mainModuleUrl(OWN)).toBe(CARDS);
  });

  it("keeps no other part of the dashboard module's address", () => {
    expect(mainModuleUrl(`${OWN}&x=1#frag`)).toBe(CARDS);
  });

  it("has no version where the address gives none", () => {
    expect(mainModuleUrl("http://ha.local/dev/vtherm-smart-boiler-dashboard.js")).toBe(
      "http://ha.local/dev/vtherm-smart-boiler-panel.js",
    );
    expect(mainModuleUrl("http://ha.local/dev/d.js?panel=")).toBe("http://ha.local/dev/vtherm-smart-boiler-panel.js");
  });

  it("carries a strange version as a value, never as a path or another parameter", () => {
    const url = new URL(mainModuleUrl("http://ha.local/f/d.js?panel=../x%26y%3D1"));
    expect(url.pathname).toBe("/f/vtherm-smart-boiler-panel.js");
    expect([...url.searchParams.keys()]).toEqual(["v"]);
    expect(url.searchParams.get("v")).toBe("../x&y=1");
  });
});

describe("the module as the dashboard loads it", () => {
  it("loads the page's module once, then registers", async () => {
    host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
    host.install();
    const loaded: string[] = [];
    await start(OWN, definition, async (url) => {
      expect(host.resolved("top_tab")).toEqual([]); // not registered before the page's module
      loaded.push(url);
    });
    expect(loaded).toEqual([CARDS]);
    expect(host.resolved("top_tab").map((entry) => entry.id)).toEqual([TAB_ID]);
  });

  it("registers nothing when the page's module cannot be loaded", async () => {
    host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
    host.install();
    const failed = new Error("404");
    await expect(start(OWN, definition, async () => Promise.reject(failed))).rejects.toBe(failed);
    expect(host.resolved("top_tab")).toEqual([]);
  });

  it("fails outside the dashboard, where nothing loads it", async () => {
    await expect(start(OWN, definition, async () => undefined)).rejects.toBeInstanceOf(DashboardNotFoundError);
  });
});
