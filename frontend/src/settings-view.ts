// The plugin's settings in the VTherm Dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD6): the Configuration menu's entry "Smart Boiler" and the
// last page of the plugin's own tab, one element. It shows the options flow's forms in five groups
// that fold, each with its state, a search over the settings' labels, the advanced settings behind
// the level of detail's switch, and one Save. It checks nothing itself: the save goes through the
// options flow on the server (`settings_ws.py`), which answers where it stopped — its errors, a
// form to answer, a confirmation the user alone gives. The fields are Home Assistant's own
// (`ha-selector`), which the dashboard loads; without them, the values are only shown.
import { ensureHaControls } from "@vtherm/dashboard-sdk";
import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { noteSettingsStatus } from "./dashboard/settings-status";
import { SETTINGS_TAG } from "./dashboard/tags";
import { errorInfo, errorText } from "./errors";
import { localize } from "./localize";
import {
  ADD_CIRCUIT,
  ADVANCED,
  GENERAL,
  LEVEL_FIELD,
  SAVE_COMMAND,
  SETTINGS_COMMAND,
  SIMPLE,
  answersOf,
  changedItems,
  choiceLabel,
  draftsOf,
  fieldsFound,
  groupsOf,
  itemFound,
  offeredOf,
  overallStatus,
  seenOf,
  seenWith,
  selectorFor,
  stopItem,
  withForm,
  type Drafts,
  type SaveAnswer,
  type Seen,
  type SettingsField,
  type SettingsForm,
  type SettingsItem,
  type SettingsStop,
  type SettingsView,
} from "./settings";
import type { HomeAssistant } from "./types";

type Load = { kind: "loading" } | { kind: "ready" } | { kind: "not_configured" } | { kind: "error"; message: string };
type Controls = "waiting" | "loaded" | "missing";
type Action = "keep" | "discard_item" | "reload";

/** A message above the save actions, or at the section it concerns. */
interface Note {
  kind: "success" | "info" | "error";
  text: string;
  item?: string | null;
  action?: Action;
  /** The forms whose warnings "keep" confirms, all at once. */
  tokens?: string[];
}

/** A confirmation the options flow asks, with the answers the user gives it. */
interface Pending {
  form: SettingsForm;
  item: string | null;
  values: Record<string, unknown>;
}

type Values = Record<string, unknown>;

export class SmartBoilerSettings extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { attribute: false },
    // What the dashboard hands a configuration section: unused — the section saves through the
    // plugin's own commands, not the dashboard's draft.
    values: { attribute: false },
    errors: { attribute: false },
    proposeChanges: { attribute: false },
    draft: { attribute: false },
    load: { state: true },
    controls: { state: true },
    items: { state: true },
    drafts: { state: true },
    query: { state: true },
    opened: { state: true },
    saving: { state: true },
    note: { state: true },
    pending: { state: true },
  };

  declare hass?: HomeAssistant;
  declare narrow: boolean;
  declare load: Load;
  declare controls: Controls;
  declare items: SettingsItem[];
  declare drafts: Drafts;
  declare query: string;
  declare opened: ReadonlySet<string>;
  declare saving: boolean;
  declare note: Note | undefined;
  declare pending: Pending | undefined;
  /** How long after a save the settings are read again, the plugin reloading meanwhile. */
  refetchMs = 2000;
  private view?: SettingsView;
  /** Each form's values as read at the stored level: what a change is measured against. */
  private read: Drafts = {};
  /** Items whose form a stopped save showed: sent with the next save, changed or not. */
  private shownByStop = new Set<string>();
  /** The fields the page has shown each form since the settings were read. */
  private seen: Seen = {};
  /** The confirmations and warnings the user gave, by the form's token. */
  private confirmations: Record<string, Values> = {};
  private requested = false;

  constructor() {
    super();
    this.narrow = false;
    this.load = { kind: "loading" };
    this.controls = "waiting";
    this.items = [];
    this.drafts = {};
    this.query = "";
    this.opened = new Set();
    this.saving = false;
  }

  protected willUpdate(): void {
    if (this.hass && !this.requested) {
      this.requested = true;
      void ensureHaControls().then((found) => {
        this.controls = found.loaded ? "loaded" : "missing";
      });
      void this.fetch();
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, `settings.${key}`, values);
  }

  // --- reading ------------------------------------------------------------------------------

  /** The settings at `level` (the stored one without it); `keep`: the user's draft stays, for
   * the fields still shown. */
  private async fetch(level?: string, keep = false): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    try {
      const view = await hass.callWS<SettingsView>({
        type: SETTINGS_COMMAND,
        language: hass.language,
        ...(level ? { level } : {}),
      });
      this.apply(view, keep);
      this.load = { kind: "ready" };
    } catch (err) {
      this.load =
        errorInfo(err).code === "not_configured"
          ? { kind: "not_configured" }
          : { kind: "error", message: errorText(err, hass.language) };
    }
  }

  private apply(view: SettingsView, keep: boolean): void {
    this.view = view;
    const fresh = draftsOf(view.items);
    this.seen = seenOf(view.items); // at another level, only what it shows
    if (!keep) {
      this.read = fresh;
      this.drafts = draftsOf(view.items);
      noteSettingsStatus(overallStatus(view.items));
    } else {
      const drafts: Drafts = {};
      for (const item of view.items) {
        drafts[item.item] = {};
        this.read[item.item] ??= {};
        for (const form of item.forms) {
          const before = this.drafts[item.item]?.[form.step_id] ?? {};
          const names = new Set(form.fields.map((field) => field.name));
          const kept = Object.fromEntries(Object.entries(before).filter(([name]) => names.has(name)));
          drafts[item.item][form.step_id] = { ...form.values, ...kept };
          this.read[item.item][form.step_id] = { ...form.values, ...(this.read[item.item][form.step_id] ?? {}) };
        }
      }
      this.drafts = drafts;
    }
    this.items = view.items;
  }

  // --- the draft ----------------------------------------------------------------------------

  private changed(): string[] {
    const changed = new Set(changedItems(this.items, this.drafts, this.read));
    for (const item of this.shownByStop) changed.add(item);
    return this.items.map((item) => item.item).filter((name) => changed.has(name));
  }

  private setValue(item: string, step: string, name: string, value: unknown): void {
    const forms = this.drafts[item] ?? {};
    this.drafts = { ...this.drafts, [item]: { ...forms, [step]: { ...(forms[step] ?? {}), [name]: value } } };
  }

  private levelShown(): string {
    const value = this.drafts[GENERAL]?.[GENERAL]?.[LEVEL_FIELD];
    return typeof value === "string" ? value : (this.view?.level ?? SIMPLE);
  }

  /** The advanced settings shown or hidden: the level of detail in General, read again. */
  private async setAdvanced(on: boolean): Promise<void> {
    const level = on ? ADVANCED : SIMPLE;
    this.setValue(GENERAL, GENERAL, LEVEL_FIELD, level);
    await this.fetch(level === this.view?.stored_level ? undefined : level, true);
  }

  private discard(): void {
    if (!this.view) return;
    this.shownByStop.clear();
    this.confirmations = {};
    this.pending = undefined;
    this.note = undefined;
    if (this.view.level !== this.view.stored_level) {
      void this.fetch();
      return;
    }
    this.items = this.view.items;
    this.drafts = draftsOf(this.view.items);
    this.seen = seenOf(this.view.items);
  }

  private discardItem(name: string): void {
    const original = this.view?.items.find((item) => item.item === name);
    this.shownByStop.delete(name);
    this.items = this.items.map((item) => (item.item === name && original ? original : item));
    if (original) this.seen = { ...this.seen, ...seenOf([original]) };
    this.drafts = { ...this.drafts, [name]: { ...(this.read[name] ?? {}) } };
    this.note = undefined;
  }

  private toggle(name: string): void {
    const opened = new Set(this.opened);
    if (opened.has(name)) opened.delete(name);
    else opened.add(name);
    this.opened = opened;
  }

  // --- saving -------------------------------------------------------------------------------

  private async save(): Promise<void> {
    const hass = this.hass;
    const changed = this.changed();
    if (!hass || this.saving || changed.length === 0) return;
    this.saving = true;
    this.note = undefined;
    const sections = Object.fromEntries(
      this.items.filter((item) => changed.includes(item.item)).map((item) => [item.item, answersOf(item, this.drafts)]),
    );
    try {
      const seen = Object.fromEntries(Object.keys(sections).map((name) => [name, this.seen[name] ?? {}]));
      // W67: the choices each list of ticks shows now, so that a choice the page did not show keeps
      // the value the fresh form gives it. Sent only where a list is shown.
      const offered = offeredOf(this.items, Object.keys(sections));
      const answer = await hass.callWS<SaveAnswer>({
        type: SAVE_COMMAND,
        language: hass.language,
        sections,
        seen,
        ...(Object.keys(offered).length > 0 ? { offered } : {}),
        confirm: this.confirmations,
      });
      if (answer.saved) this.saved();
      else this.stopped(answer.stop);
    } catch (err) {
      this.note = { kind: "error", text: errorText(err, hass.language) };
    } finally {
      this.saving = false;
    }
  }

  private saved(): void {
    this.shownByStop.clear();
    this.confirmations = {};
    this.pending = undefined;
    this.read = JSON.parse(JSON.stringify(this.drafts)) as Drafts; // nothing left to save
    this.note = { kind: "success", text: this.t("saved") };
    window.setTimeout(() => void this.fetch(), this.refetchMs);
  }

  private label(name: string | null | undefined): string {
    const item = this.items.find((one) => one.item === name);
    return item ? this.itemLabel(item) : (name ?? "");
  }

  /** U2 (the owner, 2026-12-07: "Circuit: 1"): a circuit named by the name its settings hold, as
   * edited here; one without a name by its number and what it is ("Circuit 1 · Unmixed, straight
   * from the boiler"). Any other item by the options flow's own label. */
  private itemLabel(item: SettingsItem): string {
    const number = /^circuit_(\d+)$/.exec(item.item)?.[1];
    if (!number) return item.label;
    for (const form of item.forms) {
      const values = this.drafts[item.item]?.[form.step_id] ?? form.values;
      const name = typeof values.name === "string" ? values.name.trim() : "";
      if (name) return this.t("circuit_named", { name });
      const control = form.fields.find((field) => field.name === "control");
      if (control && values.control) {
        return this.t("circuit_unnamed", { number, kind: this.valueText(control, values.control) });
      }
    }
    return this.t("circuit_number", { number });
  }

  /** Where the save stopped, shown where it belongs; the draft stays. */
  private stopped(stop: SettingsStop): void {
    const at = stopItem(stop, this.items);
    const named = { item: this.label(at), text: stop.text ?? "" };
    if (stop.form && (stop.kind === "errors" || stop.kind === "warning" || stop.kind === "more") && at) {
      const forms = [stop, ...(stop.kind === "warning" ? (stop.also ?? []) : [])];
      const places = forms.flatMap((one) => {
        const item = stopItem(one, this.items);
        return one.form && item ? [{ item, form: one.form }] : [];
      });
      for (const place of places) this.place(place.item, place.form);
      if (stop.kind === "warning") named.item = [...new Set(places.map((place) => this.label(place.item)))].join(", ");
      this.note = {
        kind: stop.kind === "more" ? "info" : "error",
        text: this.t(`stop.${stop.kind}`, named),
        item: at,
        ...(stop.kind === "warning" ? { action: "keep" as const, tokens: places.map((place) => place.form.token) } : {}),
      };
      return;
    }
    if (stop.kind === "confirm" && stop.form) {
      const item = at && this.items.some((found) => found.item === at) ? at : null;
      this.pending = { form: stop.form, item, values: { ...stop.form.values } };
      if (item) this.opened = new Set([...this.opened, item]);
      this.note = { kind: "info", text: this.t("stop.confirm"), item };
      return;
    }
    if (stop.kind === "refused" && stop.form) {
      const text = [stop.form.title, stop.form.description].filter(Boolean).join(": ");
      this.note = { kind: "error", text: `${this.t("stop.refused")} ${text}`, item: at };
      if (at) this.opened = new Set([...this.opened, at]);
      return;
    }
    // An item no longer offered, a window ended (changed meanwhile), nothing saved.
    const actions: Partial<Record<SettingsStop["kind"], Action>> = { not_offered: "discard_item", aborted: "reload" };
    const kind = stop.kind === "not_offered" || stop.kind === "aborted" ? stop.kind : "not_saved";
    const action = actions[kind];
    this.note = { kind: "error", text: this.t(`stop.${kind}`, named), item: at, ...(action ? { action } : {}) };
  }

  /** A form the save stopped at, put in its item with the user's answers to it. */
  private place(name: string, form: SettingsForm): void {
    this.items = this.items.map((item) => (item.item === name ? withForm(item, form) : item));
    this.seen = seenWith(this.seen, name, form);
    const forms = this.drafts[name] ?? {};
    this.drafts = { ...this.drafts, [name]: { ...forms, [form.step_id]: { ...form.values } } };
    this.read[name] ??= {};
    this.shownByStop.add(name);
    this.opened = new Set([...this.opened, name]);
  }

  private run(note: Note): void {
    if (note.action === "keep" && note.tokens) {
      this.confirmations = { ...this.confirmations, ...Object.fromEntries(note.tokens.map((token) => [token, {}])) };
      void this.save();
    } else if (note.action === "discard_item" && note.item) {
      this.discardItem(note.item);
    } else if (note.action === "reload") {
      this.discard();
      void this.fetch();
    }
  }

  private confirm(): void {
    const pending = this.pending;
    if (!pending) return;
    this.confirmations = { ...this.confirmations, [pending.form.token]: { ...pending.values } };
    this.pending = undefined;
    void this.save();
  }

  private cancel(): void {
    this.pending = undefined;
    this.note = { kind: "info", text: this.t("stop.not_saved") };
  }

  // --- drawing ------------------------------------------------------------------------------

  private readonly localizeValue = (key: string): string => this.view?.selectors[key] ?? "";

  private valueText(field: SettingsField, value: unknown): string {
    if (value === undefined || value === null || value === "") return "—";
    if (Array.isArray(value)) return value.length ? value.map((one) => this.valueText(field, one)).join(", ") : "—";
    if (typeof value === "boolean") return this.t(value ? "on" : "off");
    const select = field.selector?.select as { translation_key?: string } | undefined;
    if (select?.translation_key) {
      return this.view?.selectors[`${select.translation_key}.options.${String(value)}`] ?? String(value);
    }
    const label = choiceLabel(field, value);
    if (label !== null) return label;
    if (field.selector?.entity && typeof value === "string") {
      const name = this.hass?.states[value]?.attributes.friendly_name;
      return typeof name === "string" ? name : value;
    }
    const unit = (field.selector?.number as { unit_of_measurement?: string } | undefined)?.unit_of_measurement;
    return unit ? `${String(value)} ${unit}` : String(value);
  }

  private summary(item: SettingsItem): string {
    const parts: string[] = [];
    for (const form of item.forms) {
      const values = this.drafts[item.item]?.[form.step_id] ?? {};
      for (const field of form.fields) {
        const value = values[field.name];
        if (value === undefined || value === null || value === "" || (Array.isArray(value) && !value.length)) continue;
        parts.push(`${field.label}: ${this.valueText(field, value)}`);
        if (parts.length === 3) return parts.join(" · ");
      }
    }
    return parts.length ? parts.join(" · ") : item.forms.length ? this.t("nothing_set") : this.t("asks_nothing");
  }

  /** A form's title and texts, together: closer to each other than to the fields. */
  private text(text: string, title?: string): TemplateResult | typeof nothing {
    // The options flow's texts may hold Markdown links, "[words](address)"; the rest is text.
    const paragraphs = text.split(/\n\s*\n/).filter((part) => part.trim());
    if (!title && !paragraphs.length) return nothing; // no empty block, which would add a gap
    return html`<div class="texts">
      ${title ? html`<h4>${title}</h4>` : nothing}
      ${paragraphs.map((paragraph) => {
        const pieces: (string | TemplateResult)[] = [];
        let rest = paragraph;
        for (let found = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(rest); found; found = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(rest)) {
          pieces.push(rest.slice(0, found.index));
          const safe = /^https?:\/\//.test(found[2]);
          pieces.push(safe ? html`<a href=${found[2]} target="_blank" rel="noreferrer">${found[1]}</a>` : found[1]);
          rest = rest.slice(found.index + found[0].length);
        }
        pieces.push(rest);
        return html`<p class="description">${pieces}</p>`;
      })}
    </div>`;
  }

  private field(
    form: SettingsForm,
    field: SettingsField,
    values: Values,
    change: (name: string, value: unknown) => void,
  ): TemplateResult {
    const code = form.errors[field.name];
    const error = code ? (form.error_texts[field.name] ?? code) : undefined;
    const selector = selectorFor(field);
    const editable = this.controls === "loaded" && selector !== undefined;
    return html`<div class="field" data-field=${field.name}>
      ${editable
        ? html`<ha-selector
            .hass=${this.hass}
            .name=${field.name}
            .selector=${selector}
            .value=${values[field.name]}
            .label=${field.label}
            .helper=${field.helper}
            .required=${field.required === true}
            .disabled=${this.saving}
            .localizeValue=${this.localizeValue}
            @value-changed=${(event: CustomEvent<{ value: unknown }>) => change(field.name, event.detail?.value)}
          ></ha-selector>`
        : html`<div class="readonly">
            <span class="label">${field.label}</span>
            <span class="value">${this.valueText(field, values[field.name])}</span>
            ${field.helper ? html`<span class="helper">${field.helper}</span>` : nothing}
          </div>`}
      ${error ? html`<p class="error" role="alert">${error}</p>` : nothing}
    </div>`;
  }

  private form(item: SettingsItem, form: SettingsForm): TemplateResult {
    const values = this.drafts[item.item]?.[form.step_id] ?? {};
    const fields = fieldsFound(item, form, this.query);
    const names = new Set(form.fields.map((field) => field.name));
    const general = Object.entries(form.errors).filter(([name]) => !names.has(name));
    // A circuit's form is titled by its circuit, which the item's head names already.
    const titled = form.title && form.title !== item.label && !/^circuit_\d+$/.test(item.item);
    return html`<div class="form" data-step=${form.step_id}>
      ${this.text(this.query ? "" : form.description, titled ? form.title : undefined)}
      ${general.map(([name, code]) => html`<p class="error" role="alert">${form.error_texts[name] ?? code}</p>`)}
      ${fields.map((field) =>
        this.field(form, field, values, (name, value) => this.setValue(item.item, form.step_id, name, value)),
      )}
    </div>`;
  }

  private noteView(note: Note): TemplateResult {
    return html`<div class="note ${note.kind}" role=${note.kind === "error" ? "alert" : "status"}>
      <span>${note.text}</span>
      ${note.action && this.controls === "loaded"
        ? html`<ha-button data-action=${note.action} @click=${() => this.run(note)}>${this.t(note.action)}</ha-button>`
        : nothing}
    </div>`;
  }

  private confirmation(pending: Pending): TemplateResult {
    const values = pending.values;
    return html`<div class="confirm" data-confirm role="alertdialog" aria-label=${pending.form.title}>
      ${this.text(pending.form.description, pending.form.title)}
      ${pending.form.fields.map((field) =>
        this.field(pending.form, field, values, (name, value) => {
          this.pending = { ...pending, values: { ...values, [name]: value } };
        }),
      )}
      <div class="actions">
        <ha-button data-action="cancel" @click=${() => this.cancel()}>${this.t("cancel")}</ha-button>
        <ha-button data-action="confirm" appearance="filled" @click=${() => this.confirm()}>${this.t("confirm")}</ha-button>
      </div>
    </div>`;
  }

  private item(item: SettingsItem, changed: ReadonlySet<string>): TemplateResult {
    const open = this.opened.has(item.item) || this.query.trim() !== "";
    const judged = item.item !== ADD_CIRCUIT;
    const badge =
      !judged || item.state === "ok"
        ? nothing
        : html`<span class="badge ${item.state}"
            >${item.state === "missing" && item.missing
              ? this.t("missing_count", { count: String(item.missing) })
              : this.t(`state.${item.state}`)}</span
          >`;
    const note = this.note?.item === item.item ? this.note : undefined;
    const pending = this.pending?.item === item.item ? this.pending : undefined;
    return html`<div class="item" data-item=${item.item}>
      <button class="head" aria-expanded=${open ? "true" : "false"} @click=${() => this.toggle(item.item)}>
        <span class="title">${this.itemLabel(item)}</span>
        ${changed.has(item.item) ? html`<span class="badge changed">${this.t("changed")}</span>` : nothing} ${badge}
        <span class="summary">${this.summary(item)}</span>
      </button>
      ${note ? this.noteView(note) : nothing}
      ${open
        ? html`<div class="body">
            ${item.forms.length ? item.forms.map((form) => this.form(item, form)) : html`<p class="description">${this.t("asks_nothing")}</p>`}
            ${pending ? this.confirmation(pending) : nothing}
          </div>`
        : nothing}
    </div>`;
  }

  private toolbar(): TemplateResult {
    const advanced = this.levelShown() === ADVANCED;
    const general = this.items.some((item) => item.item === GENERAL);
    return html`<div class="toolbar card">
      <input
        type="search"
        .value=${this.query}
        placeholder=${this.t("search")}
        aria-label=${this.t("search")}
        @input=${(event: Event) => {
          this.query = (event.target as HTMLInputElement).value;
        }}
      />
      ${this.controls === "loaded" && general
        ? html`<label class="switch">
            <ha-switch
              data-action="advanced"
              .checked=${advanced}
              .disabled=${this.saving}
              @change=${(event: Event) => void this.setAdvanced((event.target as HTMLInputElement).checked)}
            ></ha-switch>
            <span>
              <span class="label">${this.t("advanced")}</span>
              <span class="helper">${this.t("advanced_help")}</span>
            </span>
          </label>`
        : nothing}
    </div>`;
  }

  private saveBar(changed: string[]): TemplateResult | typeof nothing {
    const note = this.note && !this.items.some((item) => item.item === this.note?.item) ? this.note : undefined;
    const pending = this.pending && this.pending.item === null ? this.pending : undefined;
    const names = changed.map((name) => this.label(name)).join(", ");
    // A card only with something in it: no empty frame where the fields are only shown.
    if (!pending && !note && !changed.length && this.controls !== "loaded") return nothing;
    return html`<div class="save-bar card">
      ${pending ? this.confirmation(pending) : nothing} ${note ? this.noteView(note) : nothing}
      ${changed.length
        ? html`<p class="changes">${this.t("changed_sections", { count: String(changed.length), names })}</p>`
        : nothing}
      ${this.controls === "loaded"
        ? html`<div class="actions">
            <ha-button data-action="discard" .disabled=${this.saving || !changed.length} @click=${() => this.discard()}
              >${this.t("discard")}</ha-button
            >
            <ha-button
              data-action="save"
              appearance="filled"
              .disabled=${this.saving || !changed.length || this.pending !== undefined}
              @click=${() => void this.save()}
              >${this.t("save")}</ha-button
            >
          </div>`
        : nothing}
    </div>`;
  }

  render() {
    // Every block a card, a notice too: nothing against the edge (the owner, 2026-12-07).
    switch (this.load.kind) {
      case "loading":
        return html`<p class="card banner note">${this.t("loading")}</p>`;
      case "not_configured":
        return html`<p class="card banner note">${this.t("not_configured")}</p>`;
      case "error":
        return html`<p class="card banner note error" role="alert">${this.t("error", { message: this.load.message })}</p>`;
    }
    const changed = this.changed();
    const changedSet = new Set(changed);
    const query = this.query.trim();
    // Searched by the names shown.
    const labelled = this.items.map((item) => ({ ...item, label: this.itemLabel(item) }));
    const groups = groupsOf(labelled)
      .map((group) => ({ ...group, shown: query ? group.items.filter((item) => itemFound(item, query)) : group.items }))
      .filter((group) => !query || group.shown.length > 0);
    return html`
      ${this.toolbar()}
      ${this.controls === "missing" ? html`<p class="card banner note warning">${this.t("no_controls")}</p>` : nothing}
      ${this.view?.hidden_advanced && this.levelShown() !== ADVANCED
        ? html`<p class="card banner note">${this.t("hidden_advanced")}</p>`
        : nothing}
      ${query && groups.length === 0 ? html`<p class="card banner note">${this.t("no_match", { query })}</p>` : nothing}
      ${groups.map(
        (group) => html`<section class="group card" data-group=${group.id} data-state=${group.state}>
          <h3>
            <span>${this.t(`groups.${group.id}`)}</span>
            <span class="badge ${group.state}">${this.t(`state.${group.state}`)}</span>
          </h3>
          ${group.shown.map((item) => this.item(item, changedSet))}
        </section>`,
      )}
      ${this.saveBar(changed)}
    `;
  }

  static styles = css`
    /* The dashboard gives a plugin's section and page the bare content area, while its own
       sections and pages sit 16 px from its menu and the screen's edges: the same gutter here,
       and 16 px between the cards, as on the Boiler page (overview.ts) — nothing against an edge
       (the owner, 2026-12-07: "the settings still lack margins in places"). */
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding: 16px;
      box-sizing: border-box;
      color: var(--primary-text-color);
    }
    /* U4 (the owner, 2026-12-07: "no frame"): the toolbar, each group, the save bar and each
       notice are cards, as the Boiler page's, padded 16 px on all four sides. */
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      min-width: 0;
    }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 24px;
      align-items: center;
    }
    input[type="search"] {
      flex: 1 1 220px;
      min-width: 0;
      padding: 8px 12px;
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, transparent);
      border: 1px solid var(--divider-color);
      border-radius: 8px;
    }
    .switch {
      display: flex;
      gap: 12px;
      align-items: center;
      flex: 1 1 260px;
    }
    .switch .label {
      display: block;
    }
    .helper,
    .summary,
    .description {
      color: var(--secondary-text-color);
      font-size: 0.9em;
    }
    .switch .helper {
      display: block;
    }
    .group h3 {
      display: flex;
      gap: 8px;
      align-items: baseline;
      flex-wrap: wrap;
      margin: 0 0 8px;
      font-size: 1.05em;
    }
    /* The sections of a group, one under the other with a line between, as the Boiler page's
       lists: a section's head 12 px from its line, its fields ending 16 px above the next. */
    .item {
      border-top: 1px solid var(--divider-color);
      min-width: 0;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 8px;
      align-items: baseline;
      width: 100%;
      padding: 12px 0;
      text-align: start;
      font: inherit;
      color: inherit;
      background: none;
      border: none;
      cursor: pointer;
    }
    .head .title {
      font-weight: 500;
    }
    /* Wrapped as the Boiler page's lists are: whole words, a word longer than the line alone
       broken. */
    .head .summary {
      flex-basis: 100%;
      min-width: 0;
      overflow-wrap: break-word;
    }
    .item > .note {
      margin: 0 0 12px;
    }
    .body {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding-bottom: 16px;
    }
    /* The group's last section ends at the card's own 16 px, as its other sides. */
    .item:last-child > :last-child {
      padding-bottom: 0;
      margin-bottom: 0;
    }
    /* A form: its title, its texts together, then its fields — 16 px between one and the next,
       each field's label, value and description together, 2 px apart, as a row of the Boiler
       page's lists (status-view.ts). */
    .form,
    .confirm {
      display: flex;
      flex-direction: column;
      gap: 16px;
      min-width: 0;
    }
    .form h4,
    .confirm h4 {
      margin: 0;
    }
    .texts {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .description {
      margin: 0;
      white-space: pre-line;
    }
    .readonly {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .readonly .label {
      font-weight: 500;
    }
    .badge {
      font-size: 0.8em;
      padding: 1px 8px;
      border-radius: 10px;
      border: 1px solid var(--divider-color);
      color: var(--secondary-text-color);
    }
    .badge.ok {
      color: var(--success-color, var(--secondary-text-color));
    }
    .badge.missing {
      color: var(--warning-color, var(--primary-text-color));
    }
    .badge.changed {
      color: var(--primary-color);
    }
    .note {
      margin: 0;
      color: var(--secondary-text-color);
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .note.error,
    .error {
      color: var(--error-color, #db4437);
    }
    .note.success {
      color: var(--success-color, var(--primary-text-color));
    }
    .note.warning {
      color: var(--warning-color, var(--primary-text-color));
    }
    /* A notice card that warns, or tells an error: its text in the page's colour — Home
       Assistant's warning orange is hard to read as a whole card's text on white —, the colour
       a bar at its start, as Home Assistant's alerts mark theirs. */
    .banner.warning {
      color: var(--primary-text-color);
      border-inline-start: 4px solid var(--warning-color, #ffa600);
    }
    .banner.error {
      color: var(--primary-text-color);
      border-inline-start: 4px solid var(--error-color, #db4437);
    }
    .error {
      margin: 4px 0 0;
    }
    .form > .error {
      margin: 0;
    }
    .confirm {
      padding: 16px;
      border: 1px solid var(--warning-color, var(--divider-color));
      border-radius: 8px;
    }
    .save-bar {
      position: sticky;
      bottom: 0;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .changes {
      margin: 0;
    }
    .actions {
      display: flex;
      justify-content: space-between;
      gap: 12px;
    }
  `;
}

if (!customElements.get(SETTINGS_TAG)) {
  customElements.define(SETTINGS_TAG, SmartBoilerSettings);
}
