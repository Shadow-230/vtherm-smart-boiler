// What the dashboard's module does as it loads (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD2): the page's module first — the plugin's elements are defined
// there —, then the definition registered, while the module is still loading, as the dashboard
// requires. The page's module is imported by the address the cards load it from on every page of
// Home Assistant (`panel.py`), so the browser runs it once; the plugin gives its version in the
// dashboard module's own address (`dashboard.py`).
import { registerUiPlugin, type UiPluginDefinition } from "@vtherm/dashboard-sdk";

/** The page's module, beside the dashboard's. */
export const MAIN_MODULE = "vtherm-smart-boiler-panel.js";

/** The page's module address from the dashboard module's own: the same folder, and the page's
 * version as `v` — the address the cards load. Without a version (a development address), the
 * module without one. */
export function mainModuleUrl(own: string): string {
  const url = new URL(MAIN_MODULE, own);
  const version = new URL(own).searchParams.get("panel");
  if (version) url.searchParams.set("v", version);
  return url.href;
}

/** The page's module loaded through `load`, then `definition` registered. A page's module that
 * cannot be loaded stops it: the dashboard then lists the plugin as failed, and shows nothing of
 * it. */
export async function start(
  own: string,
  definition: UiPluginDefinition,
  load: (url: string) => Promise<unknown>,
): Promise<void> {
  await load(mainModuleUrl(own));
  registerUiPlugin(definition);
}
