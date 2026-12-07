// @vitest-environment happy-dom
// The Overview's widgets in the SDK's fake dashboard, placed with the dashboard's own code
// (docs/en/development/plans/plan-vtherm-dashboard.md, VD3): the alarms first and the whole
// width, then Boiler now after VT's central-boiler power, the installation and the last 24 h
// after it — each shown only while the plugin runs.
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import { definition } from "./definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./fake-natives";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, DAY_WIDGET_TAG, INSTALLATION_WIDGET_TAG, PLUGIN_ID } from "./tags";
import { BOILER_POWER, WIDGETS, pluginRuns } from "./widgets";

function placed() {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  const issues = [...NATIVE_PLUGINS, definition].flatMap((plugin) => host.registerPlugin(plugin));
  return { host, issues };
}

/** Home Assistant with the plugin's entities in its registry, in `state`. */
function hassWith(state: string | null, platform = PLUGIN_ID) {
  const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
  host.hass.setEntity({ entity_id: "binary_sensor.boiler_signals", platform });
  host.hass.setEntity({ entity_id: "light.kitchen", platform: "hue" });
  host.hass.setState("light.kitchen", "on");
  if (state !== null) host.hass.setState("binary_sensor.boiler_signals", state);
  return host.hass;
}

describe("the Overview's widgets", () => {
  it("are placed with no issue: the alarms first, then Boiler now, the installation and the last 24 h", () => {
    const { host, issues } = placed();
    expect(issues).toEqual([]);
    expect(host.issues()).toEqual([]);
    const ids = host.resolved("global_widget").map((entry) => entry.id);
    expect(ids).toEqual([
      `${PLUGIN_ID}.widget.alarms`,
      "core.widget.central_mode",
      "core_central_boiler.widget.boiler",
      BOILER_POWER,
      `${PLUGIN_ID}.widget.boiler_now`,
      `${PLUGIN_ID}.widget.installation`,
      `${PLUGIN_ID}.widget.last_24h`,
    ]);
  });

  it("have their sizes and elements", () => {
    const { host } = placed();
    const ours = host.resolved("global_widget").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(ours.map((entry) => [entry.size, (entry.contribution as { component: string }).component])).toEqual([
      [{ columns: "full", rows: 1 }, ALARMS_WIDGET_TAG],
      [{ columns: "full", rows: 1 }, BOILER_NOW_WIDGET_TAG],
      [{ columns: "full", rows: 1 }, INSTALLATION_WIDGET_TAG],
      [{ columns: "full", rows: 2 }, DAY_WIDGET_TAG],
    ]);
    // Boiler now the whole row, Boiler now and the installation as tall as what they show: no
    // half-empty row beside VT's power, no blank space at their bottom.
    expect(WIDGETS.map((widget) => widget.size)).toEqual([
      { columns: "full" },
      { columns: "full" },
      { columns: "full" },
      { columns: "full", rows: 2 },
    ]);
    expect(WIDGETS.map((widget) => widget.placement)).toEqual([
      { first: true },
      { after: BOILER_POWER },
      { after: `${PLUGIN_ID}.widget.boiler_now` },
      { after: `${PLUGIN_ID}.widget.installation` },
    ]);
  });

  it("show while the plugin runs, and only then", () => {
    const { host } = placed();
    const ours = host.resolved("global_widget").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(host.visible(ours, { hass: hassWith("on") })).toHaveLength(4);
    expect(host.visible(ours, { hass: hassWith("off") })).toHaveLength(4);
    // Not loaded: its entities restored unavailable, or no state at all; another platform's.
    expect(host.visible(ours, { hass: hassWith("unavailable") })).toHaveLength(0);
    expect(host.visible(ours, { hass: hassWith(null) })).toHaveLength(0);
    expect(host.visible(ours, { hass: hassWith("on", "other") })).toHaveLength(0);
    // A Home Assistant that gives no registry: nothing to tell by, nothing shown.
    expect(host.visible(ours, { hass: host.hass })).toHaveLength(0);
    expect(host.issues()).toEqual([]);
  });

  it("tells whether the plugin runs from Home Assistant's registry alone", () => {
    expect(pluginRuns({ hass: hassWith("on") })).toBe(true);
    expect(pluginRuns({ hass: hassWith("unavailable") })).toBe(false);
  });
});
