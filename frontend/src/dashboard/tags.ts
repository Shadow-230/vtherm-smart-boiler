// The names both modules share (docs/en/development/plans/plan-vtherm-dashboard.md, VD2): the
// page's module defines the elements, the VTherm Dashboard's module names them in its
// contributions. Strings only, so the dashboard's module bundles nothing of the page's.

/** The plugin's identifier in the dashboard: the one the plugin registers in Python
 * (`dashboard.py`, `PLUGIN_ID`). */
export const PLUGIN_ID = "vtherm_smart_boiler";

/** The overview, as a page of the plugin's own tab (`dashboard-views.ts`). */
export const OVERVIEW_PAGE_TAG = "vtherm-smart-boiler-dashboard-overview";

/** The plugin's settings, as the Configuration menu's entry and the tab's last page
 * (`settings-view.ts`, VD6). */
export const SETTINGS_TAG = "vtherm-smart-boiler-dashboard-settings";
