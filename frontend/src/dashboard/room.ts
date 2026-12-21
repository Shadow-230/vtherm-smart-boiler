// The widget on each VT thermostat's overview, "This room and the boiler" (docs/en/development/
// plans/plan-vd-vtherm-dashboard.md, VD5). The page's module defines its element (`dashboard-room.ts`)
// and keeps what the plugin last answered for each thermostat; the widget is hidden — never an
// empty card — while that answer is that the plugin cannot match the thermostat or is not
// running. The dashboard asks the visibility condition at each change, and it must not change
// anything: it only reads that answer, through the element's class — the one place both modules
// share.
import type { Contributions } from "@vtherm/dashboard-sdk";
import { PLUGIN_ID, ROOM_WIDGET_TAG } from "./tags";

/** The widget's identifier, as the dashboard names widgets: `<plugin>.widget.<name>`. */
export const ROOM_WIDGET_ID = `${PLUGIN_ID}.widget.room`;

/** What the element's class tells of a thermostat. */
interface Answers {
  shownFor(thermostatId: string): boolean;
}

/** Whether the widget shows for a thermostat, as the page's module last learnt it; hidden while
 * the element is not defined — a page's module that did not load draws nothing. */
export function roomShown(thermostatId: string): boolean {
  if (typeof customElements === "undefined") return false;
  const widget = customElements.get(ROOM_WIDGET_TAG) as Partial<Answers> | undefined;
  return typeof widget?.shownFor === "function" ? widget.shownFor(thermostatId) : false;
}

export const contributions = {
  thermostat_widget: [
    {
      id: ROOM_WIDGET_ID,
      component: ROOM_WIDGET_TAG,
      size: { columns: 1, rows: 2 },
      visible: ({ thermostatId }) => roomShown(thermostatId),
    },
  ],
} satisfies Contributions;
