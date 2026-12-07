// For the tests only: the dashboard's own Overview widgets our widgets are placed among, as its
// native plugins declare them (the dashboard's `docs/plugins/native-plugins.md`, 0.3.0) — `core`
// and `core_central_boiler` load before any third-party plugin. Nothing outside the tests imports
// this file, so neither module bundles it.
import { defineTranslations, type UiPluginDefinition } from "@vtherm/dashboard-sdk";
import { BOILER_POWER } from "./widgets";

const translations = defineTranslations({});

export const NATIVE_PLUGINS: readonly UiPluginDefinition[] = [
  {
    id: "core",
    translations,
    contributions: {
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
];

export const NATIVE_IDS = NATIVE_PLUGINS.map((plugin) => plugin.id);
