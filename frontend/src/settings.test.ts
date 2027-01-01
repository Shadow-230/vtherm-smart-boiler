// The settings' groups, search, draft and save (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD6): pure, nothing checked here — the options flow checks.
import { describe, expect, it } from "vitest";
import {
  answersOf,
  changedItems,
  draftsOf,
  fieldsFound,
  folded,
  groupsOf,
  itemFound,
  overallStatus,
  seenOf,
  seenWith,
  selectorFor,
  stopItem,
  withForm,
  type SettingsField,
  type SettingsForm,
  type SettingsItem,
} from "./settings";

function field(name: string, label: string, helper = ""): SettingsField {
  return { name, label, helper, selector: { text: {} } };
}

function form(step: string, fields: SettingsField[], values: Record<string, unknown> = {}): SettingsForm {
  return { step_id: step, title: "", description: "", fields, values, errors: {}, error_texts: {}, token: step };
}

function item(name: string, state: SettingsItem["state"] = "ok", forms: SettingsForm[] = [], label = name): SettingsItem {
  return { item: name, label, state, missing: state === "missing" ? 2 : 0, forms };
}

describe("the groups", () => {
  it("hold the options flow's items in five groups, in the menu's order", () => {
    const items = ["level", "connection", "interface", "heating", "hot_water", "faults", "gas_power", "wired_thermostat", "circuit_1", "circuit_2", "add_circuit", "control", "mode", "room_limits", "control_curve", "control_behaviour", "control_alarms"].map((name) => item(name));
    expect(groupsOf(items).map((group) => [group.id, group.items.map((found) => found.item)])).toEqual([
      ["boiler", ["level", "connection", "interface", "wired_thermostat"]],
      ["heating", ["heating", "circuit_1", "circuit_2", "add_circuit"]],
      ["hot_water", ["hot_water"]],
      ["safety", ["faults", "gas_power"]],
      // W67: the tab "Rooms and limits" is the control group's, right after the control mode.
      ["control", ["control", "mode", "room_limits", "control_curve", "control_behaviour", "control_alarms"]],
    ]);
  });

  it("put the tab 'Rooms and limits' in the control group and never in a group of its own", () => {
    const groups = groupsOf([item("level"), item("mode"), item("room_limits")]);
    expect(groups.map((group) => group.id)).not.toContain("other");
    expect(groups.find((group) => group.id === "control")?.items.map((found) => found.item)).toEqual(["mode", "room_limits"]);
  });

  it("say the tab is off with its group where the control mode is off, as its neighbours are", () => {
    const states = groupsOf([item("level"), item("mode", "off"), item("room_limits")]);
    expect(states.find((group) => group.id === "control")?.state).toBe("off");
  });

  it("hide nothing the options flow shows: an item none names goes to a group of its own", () => {
    const groups = groupsOf([item("level"), item("something_new")]);
    expect(groups.at(-1)).toMatchObject({ id: "other", items: [{ item: "something_new" }] });
  });

  it("say what is missing first, then off, else OK", () => {
    const states = groupsOf([item("level"), item("connection", "missing"), item("heating"), item("add_circuit", "missing"), item("mode", "off"), item("control_curve")]);
    expect(states.map((group) => [group.id, group.state])).toEqual([
      ["boiler", "missing"],
      ["heating", "ok"], // adding a circuit has no state
      ["hot_water", "off"], // no item: the boiler has none
      ["safety", "off"],
      ["control", "off"], // its mode is off
    ]);
  });

  it("give the dashboard's menu the count of what is missing", () => {
    expect(overallStatus([item("level"), item("heating")])).toEqual({ kind: "complete" });
    expect(overallStatus([item("connection", "missing"), item("add_circuit", "missing")])).toEqual({ kind: "incomplete", missing: 2 });
  });
});

describe("the search", () => {
  const heating = item("heating", "ok", [form("heating", [field("flow", "Flow temperature", "Water to the radiators"), field("return", "Return temperature")])], "Heating");

  it("finds a field by its label or its help, without regard to case or accents", () => {
    expect(fieldsFound(heating, heating.forms[0], "RADIATORS").map((found) => found.name)).toEqual(["flow"]);
    expect(folded("Ciepła woda")).toBe("ciepła woda".normalize("NFD").replace(/[̀-ͯ]/g, ""));
    expect(fieldsFound(heating, heating.forms[0], "temperature")).toHaveLength(2);
    expect(itemFound(heating, "nothing")).toBe(false);
  });

  it("shows every field of an item whose own name it finds", () => {
    expect(fieldsFound(heating, heating.forms[0], "heat")).toHaveLength(2);
    expect(fieldsFound(heating, heating.forms[0], "")).toHaveLength(2);
  });
});

describe("the draft and the save", () => {
  const items = [
    item("heating", "ok", [form("heating", [field("flow", "Flow"), field("return", "Return")], { flow: "sensor.a" })]),
    item("gas_power", "ok", [form("gas_power", [field("boiler_min_power", "Min")], { boiler_min_power: 3 })]),
  ];

  it("counts the items whose forms changed, an emptied field as empty", () => {
    const read = draftsOf(items);
    const drafts = draftsOf(items);
    expect(changedItems(items, drafts, read)).toEqual([]);
    drafts.gas_power.gas_power.boiler_min_power = 3;
    drafts.heating.heating.return = "";
    expect(changedItems(items, drafts, read)).toEqual([]);
    drafts.heating.heating.flow = undefined;
    expect(changedItems(items, drafts, read)).toEqual(["heating"]);
  });

  it("sends every field a form shows, an emptied one as null", () => {
    const drafts = draftsOf(items);
    drafts.heating.heating.flow = undefined;
    expect(answersOf(items[0], drafts)).toEqual({ heating: { flow: null, return: null } });
  });

  it("names the fields the page has shown each form", () => {
    expect(seenOf(items)).toEqual({ heating: { heating: ["flow", "return"] }, gas_power: { gas_power: ["boiler_min_power"] } });
    const seen = seenOf(items);
    expect(seenWith(seen, "heating", form("heating", [field("flow", "Flow"), field("needed", "Need")]))).toEqual({
      ...seen,
      heating: { heating: ["flow", "return", "needed"] },
    });
  });

  it("puts a form the save stopped at in place of its step's, or after", () => {
    const placed = withForm(items[0], form("heating", [field("flow", "Flow")]));
    expect(placed.forms).toHaveLength(1);
    expect(withForm(items[0], form("control_entity", [])).forms.map((found) => found.step_id)).toEqual(["heating", "control_entity"]);
  });

  it("shows a form in the item of its own step where the menu has one", () => {
    const mode = [...items, item("mode")];
    expect(stopItem({ kind: "more", item: "connection", form: form("mode", []) }, mode)).toBe("mode");
    expect(stopItem({ kind: "more", item: "control", form: form("control_entity", []) }, mode)).toBe("control");
    expect(stopItem({ kind: "confirm", item: null, form: form("confirm_blocking", []) }, mode)).toBeNull();
  });
});

describe("the fields", () => {
  it("are drawn with their own selector, or one made from a plain field's type", () => {
    expect(selectorFor({ ...field("a", "A"), selector: { entity: { multiple: false } } })).toEqual({ entity: { multiple: false } });
    const plain = (extra: Partial<SettingsField>) => selectorFor({ name: "x", label: "", helper: "", ...extra });
    expect(plain({ type: "string" })).toEqual({ text: {} });
    expect(plain({ type: "boolean" })).toEqual({ boolean: {} });
    expect(plain({ type: "integer", valueMin: 1, valueMax: 5 })).toEqual({ number: { mode: "box", step: 1, min: 1, max: 5 } });
    expect(plain({ type: "float" })).toEqual({ number: { mode: "box", step: "any" } });
    expect(plain({ type: "select", options: [["a", "A"], ["b", "B"]] })).toEqual({
      select: { options: [{ value: "a", label: "A" }, { value: "b", label: "B" }] },
    });
    expect(plain({ type: "constant" })).toBeUndefined();
  });
});
