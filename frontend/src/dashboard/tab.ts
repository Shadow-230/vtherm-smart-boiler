// The plugin's own tab in the dashboard's top bar, "Boiler", and its pages (docs/en/development/
// plans/plan-vd-vtherm-dashboard.md, "Our own tab"): VD2 gave it its Overview, VD4 the page's other
// views, Status and alarms among them (all the plugin's views, the owner's decision 8), in the
// page's order (`panel.ts`, `TABS`) — each page the very view the page shows under that tab, so the
// two cannot drift apart. The menu has headings, as other plugins' entries have (the owner,
// 2026-12-28 and 29): the burner, the energy, the diagnostics and the settings, by subject, so the page's tab Analyses is
// no entry of its own here — its three sub-tabs are a page each under the heading they belong to,
// and no second row of tabs stands in a page. The tab stands right before the dashboard's "VT add-ons"
// (plan-u-dashboard-ui.md, decision 3, U5).
import type { Contributions, TabPageContribution } from "@vtherm/dashboard-sdk";
import {
  ANALYSES_DIAGNOSTICS_PAGE_TAG,
  ANALYSES_ENERGY_PAGE_TAG,
  ANALYSES_PAGE_TAG,
  BURNER_PAGE_TAG,
  JOURNAL_PAGE_TAG,
  OVERVIEW_PAGE_TAG,
  PLUGIN_ID,
  STATUS_PAGE_TAG,
  USE_PAGE_TAG,
} from "./tags";

/** The tab's identifier: its pages name it. */
export const TAB_ID = `${PLUGIN_ID}.tab`;

/** "VT add-ons", the dashboard's own top tab (its native plugin `core_complements`, 0.3.1), which
 * the plugin's tab goes right before. Where a dashboard has none, the tab goes last of the bar's
 * start, as the dashboard places a missing target, and the dashboard notes that it is missing. */
export const ADD_ONS_TAB = "core_complements.top.complements";

/** The menu's headings, each a key of the plugin's texts. The dashboard draws one above each run of
 * pages that name it, and folds none; the Overview has none. The settings' page (`settings.ts`) has
 * its own, as the dashboard leaves no space before a page without one. */
export const MENU_GROUPS = {
  burner: "tab_group.burner",
  energy: "tab_group.energy",
  diagnostics: "tab_group.diagnostics",
  configuration: "tab_group.configuration",
} as const;

/** The tab's pages in order: each one's name — its title's key under `tab.` and its id's end —,
 * icon, heading and element. `analyses`, the burner's activity, is the first of the page's tab
 * Analyses: its address is the one that tab had here before. */
export const PAGES = [
  { name: "overview", icon: "mdi:view-dashboard-outline", component: OVERVIEW_PAGE_TAG },
  { name: "burner", icon: "mdi:fire", group: MENU_GROUPS.burner, component: BURNER_PAGE_TAG },
  { name: "analyses", icon: "mdi:chart-box-outline", group: MENU_GROUPS.burner, component: ANALYSES_PAGE_TAG },
  { name: "use", icon: "mdi:chart-bar", group: MENU_GROUPS.energy, component: USE_PAGE_TAG },
  { name: "analyses_energy", icon: "mdi:chart-scatter-plot", group: MENU_GROUPS.energy, component: ANALYSES_ENERGY_PAGE_TAG },
  { name: "analyses_diagnostics", icon: "mdi:stethoscope", group: MENU_GROUPS.diagnostics, component: ANALYSES_DIAGNOSTICS_PAGE_TAG },
  { name: "journal", icon: "mdi:notebook-outline", group: MENU_GROUPS.diagnostics, component: JOURNAL_PAGE_TAG },
  { name: "status", icon: "mdi:alert-circle-outline", group: MENU_GROUPS.diagnostics, component: STATUS_PAGE_TAG },
] as const;

const pageId = (name: string): string => `${TAB_ID}.${name}`;

/** The pages as the dashboard takes them: the first at the top of the menu, each other just after
 * the one before it, so they stay together and in order wherever a later page is placed. */
const tabPages: TabPageContribution[] = PAGES.map((page, at) => ({
  id: pageId(page.name),
  tab: TAB_ID,
  title: `tab.${page.name}`,
  icon: page.icon,
  ...("group" in page ? { group: page.group } : {}),
  component: page.component,
  placement: at === 0 ? { first: true } : { after: pageId(PAGES[at - 1].name) },
}));

export const contributions = {
  top_tab: [{ id: TAB_ID, title: "tab.title", icon: "mdi:water-boiler", placement: { before: ADD_ONS_TAB } }],
  tab_page: tabPages,
} satisfies Contributions;
