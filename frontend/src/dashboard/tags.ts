// The names both modules share (docs/en/development/plans/plan-vtherm-dashboard.md, VD2): the
// page's module defines the elements, the VTherm Dashboard's module names them in its
// contributions. Strings only, so the dashboard's module bundles nothing of the page's.

/** The plugin's identifier in the dashboard: the one the plugin registers in Python
 * (`dashboard.py`, `PLUGIN_ID`). */
export const PLUGIN_ID = "vtherm_smart_boiler";

/** The overview, as a page of the plugin's own tab (`dashboard-views.ts`). */
export const OVERVIEW_PAGE_TAG = "vtherm-smart-boiler-dashboard-overview";

/** The page's other views, each a page of the plugin's own tab (`dashboard-views.ts`, VD4). */
export const BURNER_PAGE_TAG = "vtherm-smart-boiler-dashboard-burner";
export const USE_PAGE_TAG = "vtherm-smart-boiler-dashboard-use";
export const ANALYSES_PAGE_TAG = "vtherm-smart-boiler-dashboard-analyses";
export const JOURNAL_PAGE_TAG = "vtherm-smart-boiler-dashboard-journal";
export const STATUS_PAGE_TAG = "vtherm-smart-boiler-dashboard-status";
