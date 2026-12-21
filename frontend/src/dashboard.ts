// The plugin in the VTherm Dashboard (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD2):
// the module the dashboard imports, built on its own (`vtherm-smart-boiler-dashboard.js`). It
// bundles the dashboard's SDK and the plugin's definition, never Lit nor the page: it loads the
// page's module, whose elements it names, then registers.
import { definition } from "./dashboard/definition";
import { start } from "./dashboard/start";

await start(import.meta.url, definition, (url) => import(/* @vite-ignore */ url));
