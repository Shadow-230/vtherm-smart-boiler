// @vitest-environment happy-dom
// The settings where Home Assistant's form fields are missing (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD6): a plain message and the values as text, nothing to edit — the
// fields are never drawn by a stand-in of the plugin's own.
import { createFakeHost, resetHaControls } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import { definition } from "./dashboard/definition";
import { SETTINGS_ID } from "./dashboard/settings";
import { PLUGIN_ID } from "./dashboard/tags";
import type { SettingsView } from "./settings";
import "./settings-view";

const VIEW: SettingsView = {
  entry_id: "entry",
  title: "Boiler",
  running: true,
  level: "simple",
  stored_level: "simple",
  hidden_advanced: false,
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
          title: "Gas and power",
          description: "",
          fields: [{ name: "boiler_min_power", label: "Lowest output", helper: "Its smallest flame.", selector: { number: {} } }],
          values: { boiler_min_power: 3 },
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

describe("the settings without Home Assistant's fields", () => {
  it("say where to change them, and show the values as text", async () => {
    resetHaControls();
    const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
    host.registerPlugin(definition);
    host.hass.setWebSocketHandler(() => VIEW);
    const entry = host.resolved("general_config").find((found) => found.id === SETTINGS_ID);
    if (!entry) throw new Error("no entry");
    const element = (await host.render(entry, { values: {}, errors: {}, proposeChanges: () => undefined } as never)) as HTMLElement & {
      updateComplete: Promise<unknown>;
    };
    await settle();
    await element.updateComplete;
    await settle();
    await element.updateComplete;
    const root = element.shadowRoot as ShadowRoot;
    (root.querySelector('[data-item="gas_power"] .head') as HTMLElement).click();
    await settle();
    await element.updateComplete;
    expect(root.textContent).toContain("Home Assistant's form fields could not be loaded here");
    expect(root.querySelector("ha-selector")).toBeNull();
    expect(root.querySelector('[data-action="save"]')).toBeNull();
    expect(root.querySelector('[data-field="boiler_min_power"]')?.textContent).toContain("3");
    // The notice in a card of its own, as every block of the settings — never against the edge
    // (the owner, 2026-12-07); each field's label, value and description together.
    const notice = root.querySelector(".note.warning") as HTMLElement;
    expect(notice.className).toBe("card banner note warning");
    const blocks = [...root.children].filter((child) => child.localName !== "style");
    expect(blocks.filter((block) => !block.classList.contains("card"))).toEqual([]);
    const shown = root.querySelector('[data-field="boiler_min_power"] .readonly') as HTMLElement;
    expect([...shown.children].map((part) => part.className)).toEqual(["label", "value", "helper"]);
  });
});
