// @vitest-environment happy-dom
// The plugin's settings as the dashboard shows them (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD6): the five groups and their states, the search, the advanced
// settings behind a switch, one Save through the options flow, its errors where they belong, and
// a confirmation that only the user gives. Home Assistant's fields are the SDK's stand-ins.
import { createFakeHost, defineHaControlMocks, resetHaControls, type MockHaElement } from "@vtherm/dashboard-sdk/testing";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { definition } from "./dashboard/definition";
import { SETTINGS_ID } from "./dashboard/settings";
import { noteSettingsStatus, settingsStatus } from "./dashboard/settings-status";
import { TAB_ID } from "./dashboard/tab";
import { PLUGIN_ID, SETTINGS_TAG } from "./dashboard/tags";
import type { SettingsField, SettingsForm, SettingsItem, SettingsView } from "./settings";
import { SmartBoilerSettings } from "./settings-view";

function field(name: string, label: string, extra: Partial<SettingsField> = {}): SettingsField {
  return { name, label, helper: `${label}: what it does.`, required: false, selector: { text: {} }, ...extra };
}

function form(step: string, fields: SettingsField[], values: Record<string, unknown> = {}): SettingsForm {
  return { step_id: step, title: step, description: "", fields, values, errors: {}, error_texts: {}, token: `token-${step}` };
}

function item(name: string, label: string, forms: SettingsForm[], state: SettingsItem["state"] = "ok", missing = 0): SettingsItem {
  return { item: name, label, state, missing, forms };
}

const LEVEL = field("level", "Level of detail", {
  required: true,
  selector: { select: { options: ["simple", "advanced"], translation_key: "level" } },
});

function view(level = "simple"): SettingsView {
  const gas = [field("boiler_min_power", "Lowest output", { selector: { number: { min: 0, max: 100 } } })];
  if (level === "advanced") gas.push(field("boiler_max_power", "Highest output", { selector: { number: { min: 0, max: 100 } } }));
  return {
    entry_id: "entry",
    title: "Boiler",
    running: true,
    level,
    stored_level: "simple",
    hidden_advanced: false,
    selectors: { "level.options.simple": "Simple", "level.options.advanced": "Advanced" },
    items: [
      item("level", "General", [form("level", [LEVEL, field("sidebar_page", "Boiler page in the sidebar", { selector: { boolean: {} } })], { level, sidebar_page: true })]),
      item("connection", "Connection and boiler type", [form("connection", [field("connection", "Connection"), field("heat_source", "Heat source", { required: true })], { connection: "opentherm_gw" })], "missing", 1),
      item("heating", "Heating", [form("heating", [field("flow", "Flow temperature", { selector: { entity: {} } })], { flow: "sensor.flow" })]),
      item("gas_power", "Gas and power", [form("gas_power", gas, { boiler_min_power: 3 })]),
      item("mode", "Control mode", [form("mode", [field("control_mode", "Control mode")], { control_mode: "monitor" })], "off"),
    ],
  };
}

async function settle(): Promise<void> {
  for (let i = 0; i < 30; i += 1) await Promise.resolve();
}

type Message = Readonly<Record<string, unknown>>;

/** The settings as the Configuration menu shows them, the plugin answering with `answer`. */
async function shown(answer: (message: Message) => unknown, where: "config" | "tab" = "config") {
  const host = createFakeHost({ knownPlugins: [PLUGIN_ID] });
  host.registerPlugin(definition);
  const asked: Message[] = [];
  host.hass.setWebSocketHandler((message) => {
    asked.push(message);
    return answer(message);
  });
  const entry =
    where === "config"
      ? host.resolved("general_config").find((found) => found.id === SETTINGS_ID)
      : host.menu(TAB_ID).at(-1);
  if (!entry) throw new Error("no entry");
  const props = where === "config" ? { values: {}, errors: {}, proposeChanges: () => undefined } : {};
  const element = (await host.render(entry, props as never)) as SmartBoilerSettings;
  element.refetchMs = 0;
  await settle();
  await element.updateComplete;
  await settle();
  await element.updateComplete;
  return { host, element, asked, root: element.shadowRoot as ShadowRoot };
}

function reading(message: Message): SettingsView {
  if (message.type !== "vtherm_smart_boiler/settings") throw { code: "unknown_command", message: String(message.type) };
  return view(String(message.level ?? "simple"));
}

async function redraw(element: SmartBoilerSettings): Promise<void> {
  await settle();
  await element.updateComplete;
  await settle();
  await element.updateComplete;
}

function text(root: ShadowRoot): string {
  return (root.textContent ?? "").replace(/\s+/g, " ");
}

function open(root: ShadowRoot, name: string): void {
  (root.querySelector(`[data-item="${name}"] .head`) as HTMLElement).click();
}

function selector(root: ShadowRoot, name: string): MockHaElement {
  return root.querySelector(`[data-field="${name}"] ha-selector`) as unknown as MockHaElement;
}

function button(root: ShadowRoot, action: string): HTMLElement {
  return root.querySelector(`[data-action="${action}"]`) as HTMLElement;
}

beforeAll(() => {
  defineHaControlMocks();
});

beforeEach(() => {
  resetHaControls();
  noteSettingsStatus(undefined);
});

describe("the settings element", () => {
  it("is defined by the page's module, once, under the name both places give", () => {
    expect(customElements.get(SETTINGS_TAG)).toBe(SmartBoilerSettings);
  });

  it("shows the five groups, each with its state, from the plugin's own command", async () => {
    const { root, asked } = await shown(reading);
    expect(asked[0]).toMatchObject({ type: "vtherm_smart_boiler/settings", language: "en" });
    expect(asked[0]).not.toHaveProperty("level");
    const groups = [...root.querySelectorAll("[data-group]")].map((group) => [
      group.getAttribute("data-group"),
      group.getAttribute("data-state"),
    ]);
    expect(groups).toEqual([
      ["boiler", "missing"],
      ["heating", "ok"],
      ["hot_water", "off"],
      ["safety", "ok"],
      ["control", "off"],
    ]);
    expect(text(root)).toContain("Boiler and connection");
    expect(text(root)).toContain("Something missing");
    // Folded: each item's one-line summary, no field drawn yet.
    expect(root.querySelector("ha-selector")).toBeNull();
    expect(text(root)).toContain("Lowest output: 3");
    expect(settingsStatus()).toEqual({ kind: "incomplete", missing: 1 });
  });

  it("is the same in the plugin's tab", async () => {
    const { root } = await shown(reading, "tab");
    expect(root.querySelectorAll("[data-group]")).toHaveLength(5);
  });

  it("opens a section with each field drawn by Home Assistant, its help under it", async () => {
    const { root, element } = await shown(reading);
    open(root, "level");
    await redraw(element);
    const level = selector(root, "level");
    expect(level.label).toBe("Level of detail");
    expect(level.helper).toBe("Level of detail: what it does.");
    expect(level.required).toBe(true);
    expect(level.value).toBe("simple");
    expect(level.selector).toEqual(LEVEL.selector);
    expect((level as unknown as { localizeValue: (key: string) => string }).localizeValue("level.options.advanced")).toBe("Advanced");
  });

  it("finds the settings whose label or help holds the search", async () => {
    const { root, element } = await shown(reading);
    const search = root.querySelector("input[type=search]") as HTMLInputElement;
    search.value = "lowest";
    search.dispatchEvent(new Event("input"));
    await redraw(element);
    const fields = [...root.querySelectorAll("[data-field]")].map((found) => found.getAttribute("data-field"));
    expect(fields).toEqual(["boiler_min_power"]);
    expect([...root.querySelectorAll("[data-group]")].map((group) => group.getAttribute("data-group"))).toEqual(["safety"]);
    search.value = "nothing like this";
    search.dispatchEvent(new Event("input"));
    await redraw(element);
    expect(root.querySelectorAll("[data-field]")).toHaveLength(0);
    expect(text(root)).toContain("No setting matches");
  });

  it("hides the advanced settings until the switch shows them, as the level of detail", async () => {
    const { root, element, asked } = await shown(reading);
    open(root, "gas_power");
    await redraw(element);
    expect(selector(root, "boiler_max_power")).toBeNull();
    const toggle = root.querySelector("ha-switch[data-action=advanced]") as unknown as MockHaElement;
    expect(toggle.checked).toBe(false);
    toggle.change(true);
    await redraw(element);
    expect(asked.at(-1)).toMatchObject({ type: "vtherm_smart_boiler/settings", level: "advanced" });
    expect(selector(root, "boiler_max_power")).not.toBeNull();
    expect(text(root)).toContain("Changed sections: 1"); // General: its level
    toggle.change(false);
    await redraw(element);
    expect(selector(root, "boiler_max_power")).toBeNull();
    expect(text(root)).not.toContain("Changed sections");
  });

  it("saves every changed section with one Save, through the options flow", async () => {
    const { root, element, asked } = await shown((message) => {
      if (message.type === "vtherm_smart_boiler/settings/save") return { saved: true };
      return reading(message);
    });
    open(root, "gas_power");
    open(root, "heating");
    await redraw(element);
    selector(root, "boiler_min_power").change(5);
    selector(root, "flow").change(undefined); // emptied
    await redraw(element);
    expect(text(root)).toContain("Changed sections: 2");
    button(root, "save").click();
    await redraw(element);
    const saves = asked.filter((message) => message.type === "vtherm_smart_boiler/settings/save");
    expect(saves).toHaveLength(1);
    expect(saves[0].sections).toEqual({
      heating: { heating: { flow: null } },
      gas_power: { gas_power: { boiler_min_power: 5 } },
    });
    expect(saves[0].confirm).toEqual({});
    // The fields the page showed each form: those an answer hides are sent as the form shows them.
    expect(saves[0].seen).toEqual({ heating: { heating: ["flow"] }, gas_power: { gas_power: ["boiler_min_power"] } });
    expect(text(root)).toContain("Saved");
    expect(text(root)).not.toContain("Changed sections");
  });

  it("keeps the draft after a refused save and shows each error where it belongs", async () => {
    const refused: SettingsForm = {
      ...form("heating", [field("flow", "Flow temperature", { selector: { entity: {} } })], { flow: "sensor.humidity" }),
      errors: { flow: "not_temperature", base: "something_else" },
      error_texts: { flow: "This is no temperature.", base: "Something else is wrong." },
    };
    const { root, element } = await shown((message) => {
      if (message.type === "vtherm_smart_boiler/settings/save") return { saved: false, stop: { kind: "errors", item: "heating", form: refused } };
      return reading(message);
    });
    open(root, "heating");
    await redraw(element);
    selector(root, "flow").change("sensor.humidity");
    await redraw(element);
    button(root, "save").click();
    await redraw(element);
    const fieldError = root.querySelector('[data-field="flow"] [role=alert]');
    expect(fieldError?.textContent).toContain("This is no temperature.");
    expect(text(root)).toContain("Something else is wrong.");
    expect(selector(root, "flow").value).toBe("sensor.humidity");
    expect(text(root)).toContain("Changed sections: 1");
    expect(text(root)).toContain("Not saved");
  });

  it("asks a confirmation with its own text, and saves only once the user gives it", async () => {
    const confirmation: SettingsForm = {
      ...form("confirm_blocking", [field("save_anyway", "Save anyway", { selector: { boolean: {} } })], { save_anyway: false }),
      title: "This change stops control",
      description: "With this change control cannot run: a reason (0 other reasons).",
      token: "abc123",
    };
    const { root, element, asked } = await shown((message) => {
      if (message.type !== "vtherm_smart_boiler/settings/save") return reading(message);
      return (message.confirm as Record<string, unknown>).abc123
        ? { saved: true }
        : { saved: false, stop: { kind: "confirm", item: null, form: confirmation } };
    });
    open(root, "gas_power");
    await redraw(element);
    selector(root, "boiler_min_power").change(5);
    await redraw(element);
    button(root, "save").click();
    await redraw(element);
    const saves = () => asked.filter((message) => message.type === "vtherm_smart_boiler/settings/save");
    expect(saves()).toHaveLength(1);
    expect(text(root)).toContain("This change stops control");
    expect(text(root)).toContain("With this change control cannot run");
    const tick = root.querySelector('[data-confirm] [data-field="save_anyway"] ha-selector') as unknown as MockHaElement;
    expect(tick.value).toBe(false); // never ticked for the user
    tick.change(true);
    await redraw(element);
    button(root, "confirm").click();
    await redraw(element);
    expect(saves()).toHaveLength(2);
    expect(saves()[1].confirm).toEqual({ abc123: { save_anyway: true } });
    expect(text(root)).toContain("Saved");
  });

  it("drops a confirmation the user cancels, and saves nothing", async () => {
    const confirmation = { ...form("confirm_blocking", [], {}), title: "This change stops control", token: "abc123" };
    const { root, element, asked } = await shown((message) => {
      if (message.type !== "vtherm_smart_boiler/settings/save") return reading(message);
      return { saved: false, stop: { kind: "confirm", item: null, form: confirmation } };
    });
    open(root, "gas_power");
    await redraw(element);
    selector(root, "boiler_min_power").change(5);
    await redraw(element);
    button(root, "save").click();
    await redraw(element);
    button(root, "cancel").click();
    await redraw(element);
    expect(root.querySelector("[data-confirm]")).toBeNull();
    expect(asked.filter((message) => message.type === "vtherm_smart_boiler/settings/save")).toHaveLength(1);
    expect(text(root)).toContain("Changed sections: 1");
  });

  it("shows every warning of the save at its field, and one press keeps them all", async () => {
    const warned = (step: string, name: string, token: string): SettingsForm => ({
      ...form(step, [field(name, name, { selector: { entity: {} } })], { [name]: 1 }),
      errors: { [name]: "hot" },
      error_texts: { [name]: `${name} is hot.` },
      token,
    });
    const { root, element, asked } = await shown((message) => {
      if (message.type !== "vtherm_smart_boiler/settings/save") return reading(message);
      const confirm = message.confirm as Record<string, unknown>;
      if (confirm.one && confirm.two) return { saved: true };
      const second = { kind: "warning", item: "heating", form: warned("heating", "flow", "two") };
      return { saved: false, stop: { kind: "warning", item: "gas_power", form: warned("gas_power", "boiler_min_power", "one"), also: [second] } };
    });
    open(root, "gas_power");
    await redraw(element);
    selector(root, "boiler_min_power").change(5);
    await redraw(element);
    button(root, "save").click();
    await redraw(element);
    expect(root.querySelector('[data-field="boiler_min_power"] [role=alert]')?.textContent).toContain("boiler_min_power is hot.");
    expect(root.querySelector('[data-field="flow"] [role=alert]')?.textContent).toContain("flow is hot.");
    expect(text(root)).toContain("Gas and power, Heating");
    button(root, "keep").click();
    await redraw(element);
    const saves = asked.filter((message) => message.type === "vtherm_smart_boiler/settings/save");
    expect(saves).toHaveLength(2);
    expect(saves[1].confirm).toEqual({ one: {}, two: {} });
    expect(text(root)).toContain("Saved");
  });

  it("shows a form the save led to, and sends it with the next save", async () => {
    const mode: SettingsForm = form("mode", [field("control_mode", "Control mode"), field("control_on", "Control on")], { control_mode: "full" });
    let saves = 0;
    const { root, element, asked } = await shown((message) => {
      if (message.type !== "vtherm_smart_boiler/settings/save") return reading(message);
      saves += 1;
      return saves === 1 ? { saved: false, stop: { kind: "more", item: "connection", form: mode } } : { saved: true };
    });
    open(root, "connection");
    await redraw(element);
    selector(root, "connection").change("read_only");
    await redraw(element);
    button(root, "save").click();
    await redraw(element);
    expect(selector(root, "control_mode").value).toBe("full");
    button(root, "save").click();
    await redraw(element);
    const sent = asked.filter((message) => message.type === "vtherm_smart_boiler/settings/save");
    expect(sent[1].sections).toMatchObject({ connection: { connection: { connection: "read_only" } }, mode: { mode: { control_mode: "full" } } });
    expect(sent[1].seen).toMatchObject({ mode: { mode: ["control_mode", "control_on"] } });
  });

  it("tells an administrator's error as one", async () => {
    const { root } = await shown(() => {
      throw { code: "unauthorized", message: "Unauthorized" };
    });
    expect(root.querySelector("[role=alert]")?.textContent).toContain("Unauthorized");
  });
});
