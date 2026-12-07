// For the tests only: the dashboard's own contributions our contributions are placed among, as its
// native plugins declare them (the dashboard's `docs/plugins/native-plugins.md` and its 0.3.1
// release) — `core` with its top tabs, `core_central_boiler` with its Overview widgets, and
// `core_complements` with "VT add-ons", the top tab the plugin's tab goes before; they load before
// any third-party plugin, in this order. Nothing outside the tests imports this file, so neither
// module bundles it.
import { defineTranslations, type UiPluginDefinition } from "@vtherm/dashboard-sdk";
import { ADD_ONS_TAB } from "./tab";
import { BOILER_POWER } from "./widgets";

const translations = defineTranslations({});

/** The dashboard's own top tabs (`core.top.*`): the Dashboard and the Thermostats first, the
 * Configuration at the end of the bar. */
export const CORE_TABS = { dashboard: "core.top.dashboard", thermostats: "core.top.thermostats", configuration: "core.top.configuration" };

export const NATIVE_PLUGINS: readonly UiPluginDefinition[] = [
  {
    id: "core",
    translations,
    contributions: {
      top_tab: [
        { id: CORE_TABS.dashboard, title: "top.dashboard" },
        { id: CORE_TABS.thermostats, title: "top.thermostats" },
        { id: CORE_TABS.configuration, title: "top.configuration", zone: "end" },
      ],
      global_widget: [{ id: "core.widget.central_mode", component: "x-central-mode", placement: { first: true } }],
    },
  },
  {
    id: "core_central_boiler",
    translations,
    contributions: {
      global_widget: [
        {
          id: "core_central_boiler.widget.boiler",
          component: "x-central-boiler",
          size: { columns: 1, rows: 2 },
          placement: { after: "core.widget.central_mode" },
        },
        { id: BOILER_POWER, component: "x-boiler-power", size: { columns: 2, rows: 2 }, placement: { after: "core_central_boiler.widget.boiler" } },
      ],
    },
  },
  {
    id: "core_complements",
    translations,
    contributions: {
      // "VT add-ons", after the Thermostats, for administrators only.
      top_tab: [
        {
          id: ADD_ONS_TAB,
          title: "top.complements",
          placement: { after: CORE_TABS.thermostats },
          visible: ({ hass }) => hass.user?.is_admin === true,
        },
      ],
    },
  },
];

export const NATIVE_IDS = NATIVE_PLUGINS.map((plugin) => plugin.id);
