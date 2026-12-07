// The plugin's own tab in the dashboard's top bar, "Boiler", and its pages (docs/en/development/
// plans/plan-vtherm-dashboard.md, "Our own tab"). VD2 gives it its Overview; VD4 adds the page's
// other views here.
import type { Contributions } from "@vtherm/dashboard-sdk";
import { OVERVIEW_PAGE_TAG, PLUGIN_ID } from "./tags";

/** The tab's identifier: its pages name it. */
export const TAB_ID = `${PLUGIN_ID}.tab`;

export const contributions = {
  top_tab: [{ id: TAB_ID, title: "tab.title", icon: "mdi:water-boiler" }],
  tab_page: [
    {
      id: `${TAB_ID}.overview`,
      tab: TAB_ID,
      title: "tab.overview",
      icon: "mdi:view-dashboard-outline",
      component: OVERVIEW_PAGE_TAG,
      placement: { first: true },
    },
  ],
} satisfies Contributions;
