// The settings' state in the dashboard's Configuration menu (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD6). The menu asks a section's `status` at each drawing, and it must
// answer at once without changing anything: it answers what the settings element last read
// (`settings-view.ts`), nothing before. The element lives in the page's module and the `status`
// in the dashboard's, bundled apart: they meet on one global key, a value only.
import type { SectionStatus } from "@vtherm/dashboard-sdk";

const KEY = Symbol.for("vtherm_smart_boiler.settings.status");

type Holder = { [KEY]?: SectionStatus };

/** The state the settings element read, for the menu; `undefined` forgets it. */
export function noteSettingsStatus(status: SectionStatus | undefined): void {
  (globalThis as Holder)[KEY] = status;
}

/** The state the settings element last read; `undefined` before it read any. */
export function settingsStatus(): SectionStatus | undefined {
  return (globalThis as Holder)[KEY];
}
