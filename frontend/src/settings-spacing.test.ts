// @vitest-environment happy-dom
// The settings' spacing (the owner, 2026-12-07, on the dashboard's screenshot: "the settings still
// lack margins in places"): the dashboard's own 16-px gutter around them, every block a card padded
// 16 px on all four sides as the Boiler page's cards (overview.ts, status-view.ts), and air between
// one field and the next. happy-dom lays nothing out: these check the structure and the values
// set; the browser tests (`npm run e2e`) and the screenshots measure.
import { createFakeHost, defineHaControlMocks, resetHaControls } from "@vtherm/dashboard-sdk/testing";
import { beforeAll, describe, expect, it } from "vitest";
import { definition } from "./dashboard/definition";
import { SETTINGS_ID } from "./dashboard/settings";
import { PLUGIN_ID } from "./dashboard/tags";
import type { SettingsView } from "./settings";
import { SmartBoilerSettings } from "./settings-view";

const VIEW: SettingsView = {
  entry_id: "entry",
  title: "Boiler",
  running: true,
  level: "simple",
  stored_level: "simple",
  hidden_advanced: true,
  selectors: {},
  items: [
    {
      item: "gas_power",
      label: "Gas and power",
      state: "ok",
      missing: 0,
      forms: [
        {
          step_id: "gas_power",
          title: "What the boiler burns",
          description: "The boiler's figures.\n\nFrom its data plate.",
          fields: [
            { name: "boiler_min_power", label: "Lowest output", helper: "Its smallest flame.", selector: { number: {} } },
            { name: "boiler_max_power", label: "Highest output", helper: "Its largest flame.", selector: { number: {} } },
          ],
          values: { boiler_min_power: 3, boiler_max_power: 24 },
          errors: {},
          error_texts: {},
          token: "t",
        },
      ],
    },
  ],
};

async function settle(): Promise<void> {
  for (let i = 0; i < 30; i += 1) await Promise.resolve();
}

/** The declarations of every rule naming `selector` in its list, in order. */
function declarations(selector: string): Record<string, string> {
  const css = String(SmartBoilerSettings.styles).replace(/\/\*[\s\S]*?\*\//g, "");
  const found: Record<string, string> = {};
  for (const [, selectors, body] of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!selectors.split(",").some((one) => one.trim().replace(/\s+/g, " ") === selector)) continue;
    for (const line of body.split(";")) {
      const at = line.indexOf(":");
      if (at > 0) found[line.slice(0, at).trim()] = line.slice(at + 1).trim();
    }
  }
  return found;
}

/** Every selector of the styles that names `part` (a class), alone or with more. */
function selectorsNaming(part: string): string[] {
  const css = String(SmartBoilerSettings.styles).replace(/\/\*[\s\S]*?\*\//g, "");
  return [...css.matchAll(/([^{}]+)\{/g)]
    .flatMap(([, selectors]) => selectors.split(","))
    .map((one) => one.trim().replace(/\s+/g, " "))
    .filter((one) => new RegExp(`\\${part}(?![\\w-])`).test(one));
}

beforeAll(() => {
  defineHaControlMocks();
});

describe("the settings' spacing", () => {
  it("gives the settings the dashboard's own 16-px gutter, its cards 16 px apart", () => {
    // The dashboard's own configuration sections and pages sit 16 px from its menu and the
    // screen's edges; a plugin's section is given the bare content area.
    expect(declarations(":host")).toMatchObject({ display: "flex", "flex-direction": "column", gap: "16px", padding: "16px" });
  });

  it("pads every card 16 px on all four sides, as the Boiler page's cards", () => {
    expect(declarations(".card")).toMatchObject({ padding: "16px", "box-sizing": "border-box" });
    // No card of its own trims that or adds to the gap between cards: the toolbar, the groups, the
    // save bar, a notice (a paragraph's own margin set to 0 aside).
    for (const part of [".toolbar", ".group", ".save-bar", ".banner", ".note"]) {
      for (const selector of selectorsNaming(part).filter((one) => !one.includes(" "))) {
        const spacing = Object.entries(declarations(selector)).filter(
          ([name, value]) => (name.startsWith("padding") || name.startsWith("margin")) && value !== "0",
        );
        expect(spacing, selector).toEqual([]);
      }
    }
  });

  it("keeps a notice that warns readable in its card: its text in the page's colour, the warning's colour at its start", () => {
    // Home Assistant's warning orange (#ffa600) as the text of a whole card is hard to read on
    // white; its alerts colour a mark, not the text.
    for (const [kind, colour] of [["warning", "var(--warning-color, #ffa600)"], ["error", "var(--error-color, #db4437)"]]) {
      expect(declarations(`.banner.${kind}`)).toMatchObject({
        color: "var(--primary-text-color)",
        "border-inline-start": `4px solid ${colour}`,
      });
    }
  });

  it("groups a field's label, value and description, 16 px from the next field", () => {
    expect(declarations(".form")).toMatchObject({ display: "flex", "flex-direction": "column", gap: "16px" });
    expect(declarations(".readonly")).toMatchObject({ display: "flex", "flex-direction": "column", gap: "2px" });
    expect(declarations(".texts")).toMatchObject({ display: "flex", "flex-direction": "column", gap: "8px" });
    expect(Object.keys(declarations(".field")).filter((name) => name.startsWith("margin"))).toEqual([]);
    // A section's fields end 16 px above the next section's line; a section's head 12 px from it.
    expect(declarations(".body")).toMatchObject({ "padding-bottom": "16px" });
    expect(declarations(".head")).toMatchObject({ padding: "12px 0" });
    // The last section adds nothing to the card's own 16 px at the bottom.
    expect(declarations(".item:last-child > :last-child")).toMatchObject({ "padding-bottom": "0", "margin-bottom": "0" });
  });

  it("puts every block in a card, and a form's texts together above its fields", async () => {
    resetHaControls();
    const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
    host.registerPlugin(definition);
    host.hass.setWebSocketHandler(() => VIEW);
    const entry = host.resolved("general_config").find((found) => found.id === SETTINGS_ID);
    if (!entry) throw new Error("no entry");
    const element = (await host.render(entry, { values: {}, errors: {}, proposeChanges: () => undefined } as never)) as SmartBoilerSettings;
    await settle();
    await element.updateComplete;
    await settle();
    await element.updateComplete;
    const root = element.shadowRoot as ShadowRoot;
    (root.querySelector('[data-item="gas_power"] .head') as HTMLElement).click();
    await settle();
    await element.updateComplete;
    const blocks = [...root.children].filter((child) => child.localName !== "style");
    // The toolbar, the notice that advanced settings are hidden, the five groups, the save bar.
    expect([...new Set(blocks.map((block) => block.className))]).toEqual([
      "toolbar card",
      "card banner note",
      "group card",
      "save-bar card",
    ]);
    const form = root.querySelector('[data-step="gas_power"]') as HTMLElement;
    // The form's title with its texts, closer to them than to the fields.
    expect([...form.children].map((child) => child.className)).toEqual(["texts", "field", "field"]);
    const texts = [...(form.querySelector(".texts")?.children ?? [])].map((child) => child.localName);
    expect(texts).toEqual(["h4", "p", "p"]);
    expect(root.querySelector('[data-field="boiler_min_power"] ha-selector')).not.toBeNull();
  });
});
