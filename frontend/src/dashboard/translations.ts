// The dashboard's catalogs (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD2): the
// `dashboard` section of the page's own translations, English the source, each language kept
// complete (`translations.test.ts`). The dashboard takes flat keys ("tab.title"); the files nest
// them, as the rest of the page's texts. Only that section is imported, so the dashboard's module
// carries none of the page's other texts.
import { defineTranslations, type Catalog } from "@vtherm/dashboard-sdk";
import { dashboard as en } from "../../../custom_components/vtherm_smart_boiler/frontend/translations/en.json";
import { dashboard as pl } from "../../../custom_components/vtherm_smart_boiler/frontend/translations/pl.json";

interface Section {
  readonly [key: string]: string | Section;
}

/** A nested section as the dashboard's flat catalog: `{tab: {title}}` → `{"tab.title"}`. */
export function catalogOf(section: Section, prefix = ""): Catalog {
  const catalog: Record<string, string> = {};
  for (const [name, value] of Object.entries(section)) {
    if (typeof value === "string") catalog[`${prefix}${name}`] = value;
    else Object.assign(catalog, catalogOf(value, `${prefix}${name}.`));
  }
  return catalog;
}

/** The languages of the plugin's texts besides English: each complete. */
export const LANGUAGES = ["pl"] as const;

export const translations = defineTranslations(catalogOf(en), { pl: catalogOf(pl) });
