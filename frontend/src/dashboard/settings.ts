// The plugin's settings in the dashboard (docs/en/development/plans/plan-vd-vtherm-dashboard.md,
// VD6): one entry of the Configuration menu, "Smart Boiler", and the same element as the
// last page of the plugin's own tab. The element saves through the plugin's own commands — the
// options flow —, so it draws its own save actions; the menu shows the state it last read.
import type { Contributions } from "@vtherm/dashboard-sdk";
import { settingsStatus } from "./settings-status";
import { MENU_GROUPS, TAB_ID } from "./tab";
import { PLUGIN_ID, SETTINGS_TAG } from "./tags";

/** The Configuration menu's entry. */
export const SETTINGS_ID = `${PLUGIN_ID}.settings`;

export const contributions = {
  general_config: [
    {
      id: SETTINGS_ID,
      title: "config.title",
      group: "config.group",
      icon: "mdi:water-boiler",
      component: SETTINGS_TAG,
      save_actions: "component",
      status: () => settingsStatus(),
    },
  ],
  tab_page: [
    {
      id: `${TAB_ID}.settings`,
      tab: TAB_ID,
      title: "tab.settings",
      icon: "mdi:cog-outline",
      group: MENU_GROUPS.configuration,
      component: SETTINGS_TAG,
      placement: { last: true },
    },
  ],
} satisfies Contributions;
