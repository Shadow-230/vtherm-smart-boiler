// @vitest-environment happy-dom
// The Overview's widgets in the SDK's fake dashboard, placed with the dashboard's own code
// (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD3): the alarms first and the whole
// width, then Boiler now after VT's central-boiler power, the installation, the heating curve after
// it (W57) and the last 24 h after the curve — each shown only while the plugin runs.
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import { definition } from "./definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./fake-natives";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, CURVE_WIDGET_TAG, DAY_WIDGET_TAG, PLUGIN_ID } from "./tags";
import { BOILER_POWER, WIDGETS, curveRuns, pluginRuns } from "./widgets";

function placed() {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  const issues = [...NATIVE_PLUGINS, definition].flatMap((plugin) => host.registerPlugin(plugin));
  return { host, issues };
}

/** The plugin's sensor of the curve's water now, as the registry lists it: `null` for none. */
interface CurveEntity {
  state: string | null;
  platform?: string;
  key?: string | null;
}

/** Home Assistant with the plugin's entities in its registry, in `state`, and the sensor of the
 * curve's water as `curve` says (by default there, with a number). */
function hassWith(state: string | null, platform = PLUGIN_ID, curve: CurveEntity | null = { state: "30" }) {
  const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
  host.hass.setEntity({ entity_id: "binary_sensor.boiler_signals", platform });
  host.hass.setEntity({ entity_id: "light.kitchen", platform: "hue" });
  host.hass.setState("light.kitchen", "on");
  if (state !== null) host.hass.setState("binary_sensor.boiler_signals", state);
  if (curve) {
    host.hass.setEntity({
      entity_id: "sensor.boiler_curve_water_now",
      platform: curve.platform ?? platform,
      translation_key: curve.key === undefined ? "curve_water_now" : curve.key,
    });
    if (curve.state !== null) host.hass.setState("sensor.boiler_curve_water_now", curve.state);
  }
  return host.hass;
}

describe("the Overview's widgets", () => {
  it("are placed with no issue: the alarms first, then Boiler now with the installation, the curve and the last 24 h", () => {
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
      `${PLUGIN_ID}.widget.curve`,
      `${PLUGIN_ID}.widget.last_24h`,
    ]);
  });

  it("have their sizes and elements", () => {
    const { host } = placed();
    const ours = host.resolved("global_widget").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(ours.map((entry) => [entry.size, (entry.contribution as { component: string }).component])).toEqual([
      [{ columns: "full", rows: 1 }, ALARMS_WIDGET_TAG],
      [{ columns: "full", rows: 1 }, BOILER_NOW_WIDGET_TAG],
      [{ columns: "full", rows: 1 }, CURVE_WIDGET_TAG],
      [{ columns: "full", rows: 1 }, DAY_WIDGET_TAG],
    ]);
    // No least height: each as tall as what it holds, no blank space at its bottom, no half-empty
    // row beside it (the dashboard's grid has four columns on a desktop, VT's power widget two).
    for (const widget of WIDGETS) expect(widget.size).toEqual({ columns: "full" });
    expect(WIDGETS.map((widget) => widget.placement)).toEqual([
      { first: true },
      { after: BOILER_POWER },
      { after: `${PLUGIN_ID}.widget.boiler_now` },
      { after: `${PLUGIN_ID}.widget.curve` },
    ]);
  });

  it("show while the plugin runs, and only then", () => {
    const { host } = placed();
    const ours = host.resolved("global_widget").filter((entry) => entry.pluginId === PLUGIN_ID);
    expect(host.visible(ours, { hass: hassWith("on") })).toHaveLength(4);
    expect(host.visible(ours, { hass: hassWith("off") })).toHaveLength(4);
    // Not loaded: its entities restored unavailable, or no state at all; another platform's.
    expect(host.visible(ours, { hass: hassWith("unavailable", PLUGIN_ID, { state: "unavailable" }) })).toHaveLength(0);
    expect(host.visible(ours, { hass: hassWith(null, PLUGIN_ID, { state: null }) })).toHaveLength(0);
    expect(host.visible(ours, { hass: hassWith("on", "other") })).toHaveLength(0);
    // Not running, with no curve sensor either: still none.
    expect(host.visible(ours, { hass: hassWith("unavailable", PLUGIN_ID, null) })).toHaveLength(0);
    // A Home Assistant that gives no registry: nothing to tell by, nothing shown.
    expect(host.visible(ours, { hass: host.hass })).toHaveLength(0);
    expect(host.issues()).toEqual([]);
  });

  // W57: the curve's widget shows only where the plugin has a curve — its sensor of the curve's
  // water exists only where control sets the water — and the other three show without it.
  it.each<[string, CurveEntity | null, boolean]>([
    ["its sensor there with a number", { state: "30" }, true],
    ["its sensor there with no number yet ('unknown')", { state: "unknown" }, true],
    ["no such sensor (a house where control does not set the water)", null, false],
    ["its sensor restored unavailable", { state: "unavailable" }, false],
    ["its sensor with no state at all", { state: null }, false],
    ["a sensor of another integration's, with that key", { state: "30", platform: "other" }, false],
    ["a sensor of the plugin's with another key", { state: "30", key: "control_state" }, false],
    ["a sensor of the plugin's with no key", { state: "30", key: null }, false],
  ])("shows the curve's widget with %s: %s", (_name, curve, shown) => {
    const { host } = placed();
    const ours = host.resolved("global_widget").filter((entry) => entry.pluginId === PLUGIN_ID);
    const hass = hassWith("on", PLUGIN_ID, curve);
    const ids = host.visible(ours, { hass }).map((entry) => entry.id);
    expect(ids.includes(`${PLUGIN_ID}.widget.curve`)).toBe(shown);
    // The others do not wait for it: three where it is not there.
    expect(ids).toEqual(
      [
        `${PLUGIN_ID}.widget.alarms`,
        `${PLUGIN_ID}.widget.boiler_now`,
        ...(shown ? [`${PLUGIN_ID}.widget.curve`] : []),
        `${PLUGIN_ID}.widget.last_24h`,
      ],
    );
    expect(curveRuns({ hass })).toBe(shown);
    expect(pluginRuns({ hass })).toBe(true);
  });

  it("tells whether the curve runs from Home Assistant's registry alone: not without it", () => {
    const { hass } = createFakeHost({ knownPlugins: [PLUGIN_ID] });
    expect(curveRuns({ hass })).toBe(false);
    expect(curveRuns({ hass: hassWith("unavailable", PLUGIN_ID, { state: "30" }) })).toBe(true); // its own sensor is the plugin running
    expect(curveRuns({ hass: hassWith("on", "other") })).toBe(false);
  });

  it("tells whether the plugin runs from Home Assistant's registry alone", () => {
    expect(pluginRuns({ hass: hassWith("on") })).toBe(true);
    expect(pluginRuns({ hass: hassWith("unavailable", PLUGIN_ID, null) })).toBe(false);
  });
});
