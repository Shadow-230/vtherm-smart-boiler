// The plugin's widgets on the dashboard's Overview (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, "The screens", VD3), in the owner's order: the boiler's alarms and
// warnings first; Boiler now, with the installation's drawing, after VT's central-boiler power;
// the heating curve after it, only showing (plan-w57-dashboard-curve.md); the last 24 h after the
// curve, with the burner's modulation at its bottom where a modulation signal is
// picked (plan-w38-dashboard-modulation.md; plan-b-dashboard-boiler-now.md: one card for the boiler
// now and the installation, the owner, 2026-12-07). Each takes the whole width and is as tall as what it holds (plan-u-dashboard-ui.md,
// U5): no half-empty row beside VT's two-column power widget, no blank space at a widget's
// bottom. From the dashboard 0.4.0 a widget is at least one row of its grid high, 120 px: only a
// card that holds less than that gets the rest as blank space. Each shows only while the plugin
// runs (decision 8: no setting hides them). The host draws the card around each, and each keeps
// its own inner spacing inside it, as the dashboard's own tiles do; the elements are the page's
// module's (`dashboard-widgets.ts`).
import type { Contributions, GlobalWidgetProps } from "@vtherm/dashboard-sdk";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, CURVE_WIDGET_TAG, DAY_WIDGET_TAG, PLUGIN_ID } from "./tags";

/** VT's central-boiler power widget, two columns by two rows (the dashboard's
 * `docs/plugins/native-plugins.md`, 0.3.0): Boiler now comes right after it. Where it is not
 * there, Boiler now goes last, as the dashboard places a missing target. */
export const BOILER_POWER = "core_central_boiler.widget.boiler_power";

const WIDGET = `${PLUGIN_ID}.widget`;

/** Whether the plugin runs, from what Home Assistant gives the browser at once: one of its
 * entities in the registry with a state that is not "unavailable" — not loaded, its entities have
 * none, or one restored unavailable. A Home Assistant that gives no registry tells nothing:
 * nothing shows. Pure, as the dashboard asks of a visibility condition. */
export function pluginRuns(context: Pick<GlobalWidgetProps, "hass">): boolean {
  return runs(context);
}

/** The loop of `pluginRuns`, and, with a translation key, of `curveRuns`: one of the plugin's
 * entities (that key's) with a state that is not "unavailable". */
function runs(context: Pick<GlobalWidgetProps, "hass">, translationKey?: string): boolean {
  const { entities, states } = context.hass;
  if (!entities) return false;
  for (const entity of Object.values(entities)) {
    if (entity.platform !== PLUGIN_ID) continue;
    if (translationKey !== undefined && entity.translation_key !== translationKey) continue;
    const state = states[entity.entity_id];
    if (state && state.state !== "unavailable") return true;
  }
  return false;
}

/** W57: whether the curve's widget shows — the plugin runs and its "curve_water_now" sensor is
 * there with a state that is not "unavailable". That sensor exists only where control sets the
 * water (`sensor.py`); in a monitoring-only or relay house there is no curve, and the widget
 * would be an empty card for good. Pure, as `pluginRuns`. */
export function curveRuns(context: Pick<GlobalWidgetProps, "hass">): boolean {
  return runs(context, "curve_water_now"); // it is one of the plugin's entities: `pluginRuns` holds
}

export const WIDGETS = [
  {
    id: `${WIDGET}.alarms`,
    component: ALARMS_WIDGET_TAG,
    size: { columns: "full" },
    placement: { first: true },
    visible: pluginRuns,
  },
  {
    id: `${WIDGET}.boiler_now`,
    component: BOILER_NOW_WIDGET_TAG,
    size: { columns: "full" },
    placement: { after: BOILER_POWER },
    visible: pluginRuns,
  },
  {
    id: `${WIDGET}.curve`,
    component: CURVE_WIDGET_TAG,
    size: { columns: "full" },
    placement: { after: `${WIDGET}.boiler_now` },
    visible: curveRuns,
  },
  {
    id: `${WIDGET}.last_24h`,
    component: DAY_WIDGET_TAG,
    size: { columns: "full" },
    placement: { after: `${WIDGET}.curve` },
    visible: pluginRuns,
  },
] as const;

export const contributions = { global_widget: [...WIDGETS] } satisfies Contributions;
