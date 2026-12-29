// The names both modules share (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD2): the
// page's module defines the elements, the VTherm Dashboard's module names them in its
// contributions. Strings only, so the dashboard's module bundles nothing of the page's.

/** The plugin's identifier in the dashboard: the one the plugin registers in Python
 * (`dashboard.py`, `PLUGIN_ID`). */
export const PLUGIN_ID = "vtherm_smart_boiler";

/** The overview, as a page of the plugin's own tab (`dashboard-views.ts`). */
export const OVERVIEW_PAGE_TAG = "vtherm-smart-boiler-dashboard-overview";

/** The widget on each VT thermostat's overview, "This room and the boiler" (`dashboard-room.ts`,
 * VD5). */
export const ROOM_WIDGET_TAG = "vtherm-smart-boiler-dashboard-room";
/** The Overview's widgets (VD3): the alarms and warnings, the boiler now with the installation's
 * drawing, the heating curve (W57) and the last 24 h (`dashboard-widgets.ts`). */
export const ALARMS_WIDGET_TAG = "vtherm-smart-boiler-dashboard-alarms";
export const BOILER_NOW_WIDGET_TAG = "vtherm-smart-boiler-dashboard-boiler-now";
export const CURVE_WIDGET_TAG = "vtherm-smart-boiler-dashboard-curve";
export const DAY_WIDGET_TAG = "vtherm-smart-boiler-dashboard-day";
/** The page's other views, each a page of the plugin's own tab (`dashboard-views.ts`, VD4). */
export const BURNER_PAGE_TAG = "vtherm-smart-boiler-dashboard-burner";
export const USE_PAGE_TAG = "vtherm-smart-boiler-dashboard-use";
/** The Analyses tab's three sub-tabs, a page each (W63): the burner's activity, the energy, the
 * diagnostics. */
export const ANALYSES_PAGE_TAG = "vtherm-smart-boiler-dashboard-analyses";
export const ANALYSES_ENERGY_PAGE_TAG = "vtherm-smart-boiler-dashboard-analyses-energy";
export const ANALYSES_DIAGNOSTICS_PAGE_TAG = "vtherm-smart-boiler-dashboard-analyses-diagnostics";
export const JOURNAL_PAGE_TAG = "vtherm-smart-boiler-dashboard-journal";
export const STATUS_PAGE_TAG = "vtherm-smart-boiler-dashboard-status";
/** The plugin's settings, as the Configuration menu's entry and the tab's last page
 * (`settings-view.ts`, VD6). */
export const SETTINGS_TAG = "vtherm-smart-boiler-dashboard-settings";
