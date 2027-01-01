// The plugin's settings in the VTherm Dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD6): what the settings' commands answer
// (custom_components/vtherm_smart_boiler/settings_ws.py), the five groups, the search, the draft
// and what a save sends. Nothing here checks a value: the options flow does, on the server.

/** A form field as Home Assistant serializes a flow's form, with the options flow's texts. */
export interface SettingsField {
  name: string;
  required?: boolean;
  selector?: Record<string, Record<string, unknown> | null>;
  /** A field without a selector: "string", "integer", "float", "boolean", "select"… */
  type?: string;
  options?: unknown;
  valueMin?: number;
  valueMax?: number;
  label: string;
  helper: string;
}

/** One form of the options flow, as the page shows it. */
export interface SettingsForm {
  step_id: string;
  title: string;
  description: string;
  fields: SettingsField[];
  values: Record<string, unknown>;
  errors: Record<string, string>;
  error_texts: Record<string, string>;
  token: string;
}

export type ItemState = "ok" | "missing" | "off";

/** One item of the options flow's menu and the form it opens (none where it asks nothing). */
export interface SettingsItem {
  item: string;
  label: string;
  state: ItemState;
  missing: number;
  forms: SettingsForm[];
}

/** What `vtherm_smart_boiler/settings` answers. */
export interface SettingsView {
  entry_id: string;
  title: string;
  running: boolean;
  level: string;
  stored_level: string;
  hidden_advanced: boolean;
  items: SettingsItem[];
  selectors: Record<string, string>;
}

export type StopKind =
  | "errors"
  | "warning"
  | "more"
  | "confirm"
  | "refused"
  | "not_offered"
  | "aborted"
  | "not_saved";

/** Where a save stopped, nothing saved. */
export interface SettingsStop {
  kind: StopKind;
  item: string | null;
  form: SettingsForm | null;
  text?: string;
  /** The save's other warnings: one "keep" keeps them all. Missing from an older plugin. */
  also?: SettingsStop[];
}

/** What `vtherm_smart_boiler/settings/save` answers. */
export type SaveAnswer = { saved: true } | { saved: false; stop: SettingsStop };

export const SETTINGS_COMMAND = "vtherm_smart_boiler/settings";
export const SAVE_COMMAND = "vtherm_smart_boiler/settings/save";

/** The menu's "General": it holds the level of detail. */
export const GENERAL = "level";
export const LEVEL_FIELD = "level";
export const ADVANCED = "advanced";
export const SIMPLE = "simple";
/** The item that adds a circuit: a form to fill, not a setting with a state. */
export const ADD_CIRCUIT = "add_circuit";

/** The five groups, each the options flow's menu items it shows, in the menu's order. An item
 * none names (a later version's) goes to the last group, "other", shown only then: nothing the
 * options flow shows is hidden. */
export const GROUPS: readonly { id: string; items: readonly (string | RegExp)[] }[] = [
  { id: "boiler", items: [GENERAL, "connection", "interface", "wired_thermostat"] },
  { id: "heating", items: ["heating", /^circuit_\d+$/, ADD_CIRCUIT] },
  { id: "hot_water", items: ["hot_water"] },
  { id: "safety", items: ["faults", "gas_power"] },
  { id: "control", items: ["mode", "room_limits", "control", "control_curve", "control_behaviour", "control_alarms"] },
  { id: "other", items: [] },
];

export interface Group {
  id: string;
  items: SettingsItem[];
  state: ItemState;
}

function groupOf(item: string): string {
  const found = GROUPS.find((group) =>
    group.items.some((name) => (typeof name === "string" ? name === item : name.test(item))),
  );
  return found?.id ?? "other";
}

/** The items by group, in the groups' order, each in the menu's order. A group's state: missing
 * where an item misses something; off where its first item is off — control's mode — or it has
 * none — hot water on a boiler without it; else OK. "Add circuit" has no state. */
export function groupsOf(items: readonly SettingsItem[]): Group[] {
  return GROUPS.map((group) => {
    const own = items.filter((item) => groupOf(item.item) === group.id);
    const judged = own.filter((item) => item.item !== ADD_CIRCUIT);
    let state: ItemState = "ok";
    if (judged.some((item) => item.state === "missing")) state = "missing";
    else if (judged.length === 0 || judged[0].state === "off") state = "off";
    return { id: group.id, items: own, state };
  }).filter((group) => group.id !== "other" || group.items.length > 0);
}

/** Text for a search: lower case, without accents. */
export function folded(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
}

/** The fields of a form a search shows: those whose label or help holds it; every field where
 * the item's own label does, or there is no search. */
export function fieldsFound(item: SettingsItem, form: SettingsForm, query: string): SettingsField[] {
  const wanted = folded(query);
  if (!wanted || folded(item.label).includes(wanted)) return form.fields;
  return form.fields.filter((field) => folded(`${field.label} ${field.helper}`).includes(wanted));
}

/** Whether an item shows under a search. */
export function itemFound(item: SettingsItem, query: string): boolean {
  return item.forms.some((form) => fieldsFound(item, form, query).length > 0) || folded(item.label).includes(folded(query));
}

/** The values of each form of each item, by item then step. */
export type Drafts = Record<string, Record<string, Record<string, unknown>>>;

/** Each item's forms' values as read. */
export function draftsOf(items: readonly SettingsItem[]): Drafts {
  const drafts: Drafts = {};
  for (const item of items) {
    drafts[item.item] = {};
    for (const form of item.forms) drafts[item.item][form.step_id] = { ...form.values };
  }
  return drafts;
}

function same(a: unknown, b: unknown): boolean {
  const empty = (value: unknown) => value === undefined || value === null || value === "";
  if (empty(a) && empty(b)) return true;
  return JSON.stringify(a) === JSON.stringify(b);
}

/** Whether a form's draft differs from what was read, on the fields it shows. */
export function formChanged(form: SettingsForm, draft: Record<string, unknown> | undefined, read: Record<string, unknown> | undefined): boolean {
  if (!draft) return false;
  return form.fields.some((field) => !same(draft[field.name], (read ?? {})[field.name]));
}

/** The items whose forms the user changed, in the menu's order. */
export function changedItems(items: readonly SettingsItem[], drafts: Drafts, read: Drafts): string[] {
  return items
    .filter((item) => item.forms.some((form) => formChanged(form, drafts[item.item]?.[form.step_id], read[item.item]?.[form.step_id])))
    .map((item) => item.item);
}

/** What a save sends for an item: each of its forms' fields with the draft's value, `null` for
 * one shown emptied — the options flow then gets it as its own form sends it, left out. */
export function answersOf(item: SettingsItem, drafts: Drafts): Record<string, Record<string, unknown>> {
  const answers: Record<string, Record<string, unknown>> = {};
  for (const form of item.forms) {
    const draft = drafts[item.item]?.[form.step_id] ?? {};
    answers[form.step_id] = Object.fromEntries(form.fields.map((field) => [field.name, draft[field.name] ?? null]));
  }
  return answers;
}

/** The fields the page has shown each form, by item then step. */
export type Seen = Record<string, Record<string, string[]>>;

/** The fields each item's forms show. */
export function seenOf(items: readonly SettingsItem[]): Seen {
  return Object.fromEntries(
    items.map((item) => [item.item, Object.fromEntries(item.forms.map((form) => [form.step_id, form.fields.map((field) => field.name)]))]),
  );
}

/** The fields shown, with those of a form a stopped save showed in `item`. An answer of the
 * user's may hide a field the page showed before: the save then answers it as the form shows it,
 * as Home Assistant's own form sends every field it shows. */
export function seenWith(seen: Seen, item: string, form: SettingsForm): Seen {
  const before = seen[item]?.[form.step_id] ?? [];
  const names = [...before, ...form.fields.map((field) => field.name).filter((name) => !before.includes(name))];
  return { ...seen, [item]: { ...(seen[item] ?? {}), [form.step_id]: names } };
}

/** The choices each list of ticks has offered, by item, then step, then field (W67). */
export type Offered = Record<string, Record<string, Record<string, string[]>>>;

/** The choices a field offers where it is a list of ticks — a select that takes several —, their
 * values as text; `null` for any other field. An entity picker is no list of ticks. */
export function choicesOf(field: SettingsField): string[] | null {
  const select = field.selector?.select as { multiple?: unknown; options?: unknown } | null | undefined;
  if (!select || select.multiple !== true || !Array.isArray(select.options)) return null;
  return select.options.map((option) =>
    typeof option === "object" && option !== null && "value" in option ? String((option as { value: unknown }).value) : String(option),
  );
}

/** The label a select gives one of its choices where its options carry labels (the rooms' names
 * in the lists of ticks); `null` where they do not. */
export function choiceLabel(field: SettingsField, value: unknown): string | null {
  const select = field.selector?.select as { options?: unknown } | null | undefined;
  if (!select || !Array.isArray(select.options)) return null;
  for (const option of select.options) {
    if (typeof option !== "object" || option === null) continue;
    const found = option as { value?: unknown; label?: unknown };
    if (String(found.value) === String(value) && typeof found.label === "string" && found.label !== "") return found.label;
  }
  return null;
}

/** What the page shows of each list of ticks in the named items: the choices it offers. The save
 * sends them, so that a choice the page did not show — a room VT handed over between the page and
 * its save — keeps the value the fresh form gives it, and is not taken as unticked. Only the lists
 * there are: none where no item shows one. */
export function offeredOf(items: readonly SettingsItem[], names: readonly string[]): Offered {
  const offered: Offered = {};
  for (const item of items) {
    if (!names.includes(item.item)) continue;
    for (const form of item.forms) {
      for (const field of form.fields) {
        const choices = choicesOf(field);
        if (choices === null) continue;
        offered[item.item] ??= {};
        offered[item.item][form.step_id] ??= {};
        offered[item.item][form.step_id][field.name] = choices;
      }
    }
  }
  return offered;
}

/** The selector Home Assistant draws a field with: its own, or one made from a plain field's
 * type, as Home Assistant's form makes it; `undefined` for a kind it has none for. */
export function selectorFor(field: SettingsField): Record<string, unknown> | undefined {
  if (field.selector) return field.selector;
  switch (field.type) {
    case "string":
      return { text: {} };
    case "boolean":
      return { boolean: {} };
    case "integer":
    case "float":
      return {
        number: {
          mode: "box",
          step: field.type === "integer" ? 1 : "any",
          ...(field.valueMin !== undefined ? { min: field.valueMin } : {}),
          ...(field.valueMax !== undefined ? { max: field.valueMax } : {}),
        },
      };
    case "select": {
      const options = Array.isArray(field.options) ? field.options : [];
      return {
        select: {
          options: options.map((option) =>
            Array.isArray(option) ? { value: option[0], label: String(option[1]) } : { value: option, label: String(option) },
          ),
        },
      };
    }
    default:
      return undefined;
  }
}

/** A form placed in an item: in place of its step's form, or after the others. */
export function withForm(item: SettingsItem, form: SettingsForm): SettingsItem {
  const at = item.forms.findIndex((shown) => shown.step_id === form.step_id);
  const forms = at < 0 ? [...item.forms, form] : item.forms.map((shown, index) => (index === at ? form : shown));
  return { ...item, forms };
}

/** Where a stop's form shows: the item of its own step where the menu has one (the mode after
 * the connection), else the item it stopped in; a confirmation without an item, by the save. */
export function stopItem(stop: SettingsStop, items: readonly SettingsItem[]): string | null {
  const step = stop.form?.step_id;
  if (step && items.some((item) => item.item === step)) return step;
  return stop.item;
}

/** The state the dashboard's menu shows for the whole section (`dashboard/settings-status.ts`):
 * how many values are missing, or complete. */
export function overallStatus(items: readonly SettingsItem[]): { kind: "complete" } | { kind: "incomplete"; missing: number } {
  const missing = items.filter((item) => item.item !== ADD_CIRCUIT && item.state === "missing");
  if (missing.length === 0) return { kind: "complete" };
  return { kind: "incomplete", missing: missing.reduce((sum, item) => sum + Math.max(1, item.missing), 0) };
}
