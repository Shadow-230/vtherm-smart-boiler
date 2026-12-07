// The built dashboard module, as committed beside the plugin (docs/en/development/plans/
// plan-vtherm-dashboard.md, VD2): small, without a second Lit and without the page — it only
// names the page's module and its elements. CI's page job rebuilds it and fails on a difference,
// so what is read here is what its source builds.
import built from "../../../custom_components/vtherm_smart_boiler/frontend/vtherm-smart-boiler-dashboard.js?raw";
import page from "../../../custom_components/vtherm_smart_boiler/frontend/vtherm-smart-boiler-panel.js?raw";
import { describe, expect, it } from "vitest";
import { MAIN_MODULE } from "./start";
import {
  ALARMS_WIDGET_TAG,
  BOILER_NOW_WIDGET_TAG,
  DAY_WIDGET_TAG,
  INSTALLATION_WIDGET_TAG,
  OVERVIEW_PAGE_TAG,
  PLUGIN_ID,
  ROOM_WIDGET_TAG,
} from "./tags";

// What every copy of Lit sets on `globalThis` as it loads.
const LIT_MARKS = ["litHtmlVersions", "reactiveElementVersions", "litElementVersions"];

describe("the dashboard's module", () => {
  it("bundles no Lit, while the page's module does", () => {
    for (const mark of LIT_MARKS) {
      expect(page, mark).toContain(mark);
      expect(built, mark).not.toContain(mark);
    }
  });

  it("defines no element and carries none of the page's other texts", () => {
    expect(built).not.toContain("customElements.define");
    expect(page).toContain("Reconnecting to Home Assistant");
    expect(built).not.toContain("Reconnecting to Home Assistant");
  });

  it("names the page's module and the elements the page defines", () => {
    expect(built).toContain(MAIN_MODULE);
    expect(built).toContain(`"${PLUGIN_ID}"`);
    // VD3 and VD5: the widgets, named here and defined by the page's module.
    for (const tag of [
      OVERVIEW_PAGE_TAG,
      ALARMS_WIDGET_TAG,
      BOILER_NOW_WIDGET_TAG,
      INSTALLATION_WIDGET_TAG,
      DAY_WIDGET_TAG,
      ROOM_WIDGET_TAG,
    ]) {
      expect(built, tag).toContain(tag);
      expect(page, tag).toContain(tag);
    }
  });

  it("stays small beside the page's", () => {
    expect(built.length).toBeLessThan(40_000);
    expect(built.length * 10).toBeLessThan(page.length);
  });
});
