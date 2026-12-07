// Every time axis of the page places its hours' labels by one rule (`timeline.tickStyle`): at its
// tick, moved back by the same share of its own width, so none leaves its card whatever the hour
// and the language ("08:00 PM", "20:00"). A label centred on its tick left the card when an hour
// fell near either end of the time shown — the Journal's just after 18:00, the Burner tab's
// "00:00" just after 23:00 (CI, 2026-12-07) — found only by a run at that hour; `npm run
// e2e:hours` runs every view at each full hour, this keeps each axis on the rule at any hour.
import { describe, expect, it } from "vitest";
import burner from "./burner-view.ts?raw";
import journal from "./journal-view.ts?raw";
import modulation from "./modulation-card.ts?raw";
import { tickStyle } from "./timeline";
import timeline from "./timeline-card.ts?raw";

const AXES = { burner, journal, modulation, timeline };

/** The CSS rule for an axis's labels, from a view's source. */
function labelRule(source: string): string {
  const match = /\.xaxis span \{[^}]*\}|\.tick \{[^}]*\}/.exec(source);
  return match ? match[0] : "";
}

describe("the time axes' labels", () => {
  it("are placed by the one rule in every view", () => {
    for (const [name, source] of Object.entries(AXES)) {
      expect(source, name).toContain("tickStyle(");
      // No label centred by its rule alone: the inline style moves it.
      expect(labelRule(source), name).not.toContain("translateX(-50%)");
    }
  });

  it("stay within the axis at either end and between, for any label no wider than the axis", () => {
    for (const share of [0, 0.5, 4, 50, 96, 99.9, 100]) {
      const [, at, back] = /left: ([\d.]+)%; transform: translateX\(-([\d.]+)%\)/.exec(tickStyle(share))!;
      for (const [axis, label] of [
        [300, 30], // "20:00" on a phone
        [300, 56], // "08:00 PM" on a phone
        [1100, 56],
      ]) {
        const start = (Number(at) / 100) * axis - (Number(back) / 100) * label;
        expect(start).toBeGreaterThanOrEqual(0);
        expect(start + label).toBeLessThanOrEqual(axis + 1e-9);
      }
    }
  });
});
