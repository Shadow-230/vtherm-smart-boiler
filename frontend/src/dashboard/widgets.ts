// The plugin's widgets on the dashboard's Overview (docs/en/development/plans/
// plan-vtherm-dashboard.md, "The screens", VD3), in the owner's order: the boiler's alarms and
// warnings first, the whole width; Boiler now after VT's central-boiler power, the whole width and
// as tall as what it shows (plan-dashboard-ui.md, U5: a half-width one was left alone in its row,
// half of it empty); the installation after it, the whole width and as tall as its compact
// schematic (no minimum height: one left blank space under it); the last 24 h after it, the whole
// width. Each shows only while the plugin runs (decision 8: no setting hides them). The host
// draws the card around each, and each keeps its own inner spacing, as the dashboard's own tiles
// do; the elements are the page's module's (`dashboard-widgets.ts`).
import type { Contributions, GlobalWidgetProps } from "@vtherm/dashboard-sdk";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, DAY_WIDGET_TAG, INSTALLATION_WIDGET_TAG, PLUGIN_ID } from "./tags";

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
  const { entities, states } = context.hass;
  if (!entities) return false;
  for (const entity of Object.values(entities)) {
    if (entity.platform !== PLUGIN_ID) continue;
    const state = states[entity.entity_id];
    if (state && state.state !== "unavailable") return true;
  }
  return false;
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
    id: `${WIDGET}.installation`,
    component: INSTALLATION_WIDGET_TAG,
    size: { columns: "full" },
    placement: { after: `${WIDGET}.boiler_now` },
    visible: pluginRuns,
  },
  {
    id: `${WIDGET}.last_24h`,
    component: DAY_WIDGET_TAG,
    size: { columns: "full", rows: 2 },
    placement: { after: `${WIDGET}.installation` },
    visible: pluginRuns,
  },
] as const;

export const contributions = { global_widget: [...WIDGETS] } satisfies Contributions;
