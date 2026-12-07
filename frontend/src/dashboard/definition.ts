// The plugin's definition for the dashboard (docs/en/development/plans/plan-vtherm-dashboard.md,
// VD2): its identifier, its catalogs and the contributions of each part, merged by hook in the
// order listed. A later step writes its contributions in a file of its own in this folder and
// lists it in `PARTS`.
import type { Contributions, HookName, UiPluginDefinition } from "@vtherm/dashboard-sdk";
import { contributions as settings } from "./settings";
import { contributions as tab } from "./tab";
import { PLUGIN_ID } from "./tags";
import { translations } from "./translations";

/** Each part's contributions, in order. */
export const PARTS: readonly Contributions[] = [tab, settings];

/** The parts' contributions by hook, each hook's in the parts' order. */
export function merged(parts: readonly Contributions[]): Contributions {
  const byHook: Partial<Record<HookName, unknown[]>> = {};
  for (const part of parts) {
    for (const [hook, entries] of Object.entries(part) as [HookName, readonly unknown[]][]) {
      byHook[hook] = [...(byHook[hook] ?? []), ...entries];
    }
  }
  return byHook as Contributions;
}

export const definition: UiPluginDefinition = {
  id: PLUGIN_ID,
  translations,
  contributions: merged(PARTS),
};
