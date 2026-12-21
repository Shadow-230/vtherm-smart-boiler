// STAND-INS for Home Assistant's own elements — for the browser tests only (docs/en/development/
// plans/plan-u-dashboard-ui.md, T2). Not Home Assistant's code: each is a few lines written here so
// that the VTherm Dashboard and the plugin take the paths they take in Home Assistant, where these
// elements exist, instead of their fallbacks for a page without them. The dashboard (its SDK's
// `ensureHaControls`, `haControlsStatus`) counts Home Assistant's components as loaded once
// `ha-selector` is defined, and draws each of the others where it is defined; the plugin's settings
// are editable only then (src/settings-view.ts). Defined here: the components `ensureHaControls`
// waits for in Home Assistant — `ha-selector`, `ha-switch`, `ha-button`, `ha-icon`, `ha-alert`,
// `ha-card`, `ha-dialog`, `ha-expansion-panel`, `ha-service-picker`, `ha-data-table` — one of its
// spinners (`ha-spinner`), and `ha-svg-icon` and `ha-icon-button`, which the dashboard draws too.
// The optional ones it does not wait for (`ha-progress-button`, `ha-list-base`,
// `ha-list-item-button`) are left out: the dashboard's fallbacks draw those parts.
//
// What they draw is plain: Home Assistant's card look from its own theme variables, a field as a
// labelled input (text, number, entity, area), a select, a switch, a button, an icon as a small
// glyph. Home Assistant's real look is checked on the bench (T4). Each element defined here
// carries the attribute `data-stand-in` once in the page.

/** The tags defined here, in the order above. */
export const STAND_INS = [
  "ha-selector",
  "ha-switch",
  "ha-button",
  "ha-icon",
  "ha-alert",
  "ha-card",
  "ha-dialog",
  "ha-expansion-panel",
  "ha-service-picker",
  "ha-data-table",
  "ha-spinner",
  "ha-svg-icon",
  "ha-icon-button",
];

const fire = (el, type, detail) =>
  el.dispatchEvent(detail === undefined ? new Event(type, { bubbles: true, composed: true }) : new CustomEvent(type, { detail, bubbles: true, composed: true }));

const escape = (text) =>
  String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** An element with a shadow root, its properties stored and drawn again on change. */
class StandIn extends HTMLElement {
  static props = [];
  static styles = "";

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.values = {};
    this.queued = false;
  }

  connectedCallback() {
    // A property set before the element was defined shadows the accessor: taken over.
    for (const name of this.constructor.props) {
      if (Object.hasOwn(this, name)) {
        const value = this[name];
        delete this[name];
        this[name] = value;
      }
    }
    if (!this.hasAttribute("data-stand-in")) this.setAttribute("data-stand-in", "");
    this.draw();
  }

  attributeChangedCallback() {
    this.later();
  }

  later() {
    if (this.queued) return;
    this.queued = true;
    queueMicrotask(() => {
      this.queued = false;
      if (this.isConnected) this.draw();
    });
  }

  /** Draws the shadow root anew from `html()`; an element that keeps its controls overrides it. */
  draw() {
    this.shadowRoot.innerHTML = `<style>${this.constructor.styles}</style>${this.html()}`;
  }

  html() {
    return "<slot></slot>";
  }
}

function define(tag, element) {
  for (const name of element.props) {
    Object.defineProperty(element.prototype, name, {
      configurable: true,
      get() {
        return this.values[name];
      },
      set(value) {
        if (this.values[name] === value) return;
        this.values[name] = value;
        this.later();
      },
    });
  }
  if (!customElements.get(tag)) customElements.define(tag, element);
}

// --- the card --------------------------------------------------------------------------------

class Card extends StandIn {
  static props = ["header"];
  static observedAttributes = ["header"];
  static styles = `
    :host {
      display: block;
      position: relative;
      box-sizing: border-box;
      background: var(--ha-card-background, var(--card-background-color, #fff));
      box-shadow: var(--ha-card-box-shadow, none);
      border-radius: var(--ha-card-border-radius, 12px);
      border-width: var(--ha-card-border-width, 1px);
      border-style: solid;
      border-color: var(--ha-card-border-color, var(--divider-color, #e0e0e0));
      color: var(--primary-text-color);
    }
    .card-header {
      display: block;
      margin: 0;
      padding: 12px 16px 16px;
      font-size: var(--ha-card-header-font-size, 24px);
      font-weight: normal;
      line-height: 32px;
      color: var(--ha-card-header-color, var(--primary-text-color));
    }
    ::slotted(.card-content) { padding: 16px; }
    ::slotted(.card-actions) { border-top: 1px solid var(--divider-color, #e8e8e8); padding: 4px 16px; }
  `;

  html() {
    const header = this.header ?? this.getAttribute("header");
    return `${header ? `<h1 class="card-header">${escape(header)}</h1>` : ""}<slot></slot>`;
  }
}

// --- icons -----------------------------------------------------------------------------------

const ICON_STYLES = `
  :host {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    vertical-align: middle;
    width: var(--mdc-icon-size, 24px);
    height: var(--mdc-icon-size, 24px);
    color: inherit;
    fill: currentColor;
    flex: none;
  }
  svg { width: 100%; height: 100%; display: block; }
`;

/** An icon by its name (`mdi:…`): a small glyph, the name as its title. */
class Icon extends StandIn {
  static props = ["icon"];
  static observedAttributes = ["icon"];
  static styles = ICON_STYLES;

  html() {
    const name = this.icon ?? this.getAttribute("icon") ?? "";
    return `<svg viewBox="0 0 24 24" aria-hidden="true"><title>${escape(name)}</title><circle cx="12" cy="12" r="5"></circle></svg>`;
  }
}

/** An icon by its SVG path, drawn as given. */
class SvgIcon extends StandIn {
  static props = ["path"];
  static styles = ICON_STYLES;

  html() {
    return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${escape(this.path ?? "")}"></path></svg>`;
  }
}

class IconButton extends StandIn {
  static props = ["label", "path", "disabled"];
  static styles = `
    :host { display: inline-block; flex: none; }
    button {
      display: inline-flex; align-items: center; justify-content: center;
      width: var(--mdc-icon-button-size, 48px); height: var(--mdc-icon-button-size, 48px);
      padding: 0; border: 0; border-radius: 50%; background: none; color: inherit; cursor: pointer;
    }
    svg, ::slotted(*) { width: var(--mdc-icon-size, 24px); height: var(--mdc-icon-size, 24px); fill: currentColor; }
  `;

  html() {
    const label = escape(this.label ?? "");
    const icon = this.path ? `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${escape(this.path)}"></path></svg>` : "<slot></slot>";
    return `<button type="button" aria-label="${label}" title="${label}" ${this.disabled ? "disabled" : ""}>${icon}</button>`;
  }
}

class Spinner extends StandIn {
  static observedAttributes = ["size"];
  static styles = `
    :host { display: inline-block; flex: none; }
    .ring {
      box-sizing: border-box; border-radius: 50%;
      border: 3px solid var(--divider-color, #e0e0e0); border-top-color: var(--primary-color, #03a9f4);
    }
  `;

  html() {
    const size = { tiny: 16, small: 20, medium: 48, large: 68 }[this.getAttribute("size") ?? "medium"] ?? 48;
    return `<div class="ring" role="progressbar" style="width: ${size}px; height: ${size}px"></div>`;
  }
}

// --- a button, a switch ----------------------------------------------------------------------

class Button extends StandIn {
  static props = ["disabled"];
  static observedAttributes = ["appearance", "variant", "size"];
  static styles = `
    :host { display: inline-block; flex: none; }
    button {
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      box-sizing: border-box; min-height: 40px; padding: 0 16px; border-radius: 20px;
      border: 1px solid transparent; font: inherit; font-size: 14px; font-weight: 500; cursor: pointer;
      background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff);
    }
    button.filled { background: color-mix(in srgb, var(--primary-color, #03a9f4) 16%, transparent); color: var(--primary-color, #03a9f4); }
    button.outlined { background: none; border-color: var(--divider-color, #e0e0e0); color: var(--primary-color, #03a9f4); }
    button.plain { background: none; color: var(--primary-color, #03a9f4); }
    button.danger { --primary-color: var(--error-color, #db4437); }
    button:disabled { opacity: 0.5; cursor: default; }
  `;

  connectedCallback() {
    super.connectedCallback();
    if (!this.listening) {
      this.listening = true;
      // A disabled button takes no click, even one on the element itself.
      this.addEventListener("click", (event) => this.disabled && event.stopImmediatePropagation(), { capture: true });
    }
  }

  html() {
    const kind = [this.getAttribute("appearance") ?? "accent", this.getAttribute("variant") ?? ""].join(" ");
    return `<button type="button" part="base" class="${escape(kind)}" ${this.disabled ? "disabled" : ""}><slot name="start"></slot><slot></slot><slot name="end"></slot></button>`;
  }
}

class Switch extends StandIn {
  static props = ["checked", "disabled"];
  static styles = `
    :host { display: inline-flex; align-items: center; flex: none; padding: 4px; cursor: pointer; }
    :host([aria-disabled="true"]) { cursor: default; opacity: 0.5; }
    .track {
      position: relative; width: 36px; height: 14px; border-radius: 7px;
      background: var(--switch-unchecked-track-color, #9e9e9e);
    }
    .knob {
      position: absolute; top: -3px; left: -2px; width: 20px; height: 20px; border-radius: 50%;
      background: var(--switch-unchecked-button-color, #fafafa); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
    }
    .on .track { background: color-mix(in srgb, var(--switch-checked-color, var(--primary-color, #03a9f4)) 50%, transparent); }
    .on .knob { left: 18px; background: var(--switch-checked-color, var(--primary-color, #03a9f4)); }
  `;

  connectedCallback() {
    super.connectedCallback();
    if (!this.listening) {
      this.listening = true;
      this.setAttribute("role", "switch");
      this.tabIndex = 0;
      this.addEventListener("click", () => this.toggle());
      this.addEventListener("keydown", (event) => {
        if (event.key === " " || event.key === "Enter") {
          event.preventDefault();
          this.toggle();
        }
      });
    }
  }

  toggle() {
    if (this.disabled) return;
    this.checked = !this.checked;
    fire(this, "change");
  }

  draw() {
    this.setAttribute("aria-checked", String(Boolean(this.checked)));
    this.setAttribute("aria-disabled", String(Boolean(this.disabled)));
    super.draw();
  }

  html() {
    return `<div class="${this.checked ? "on" : ""}"><div class="track"><div class="knob"></div></div></div>`;
  }
}

// --- a field: Home Assistant's selector ------------------------------------------------------

const FIELD_STYLES = `
  :host { display: block; }
  .box {
    box-sizing: border-box; min-height: 56px; padding: 6px 12px 4px;
    background: var(--input-fill-color, var(--secondary-background-color, #f5f5f5));
    border-radius: 4px 4px 0 0; border-bottom: 1px solid var(--input-idle-line-color, rgba(0, 0, 0, 0.42));
    display: flex; flex-direction: column; justify-content: center; min-width: 0;
  }
  .label {
    display: block; font-size: 12px; line-height: 16px; color: var(--secondary-text-color);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .row { display: flex; align-items: center; gap: 4px; min-width: 0; }
  input, select, textarea {
    flex: 1 1 auto; width: 100%; min-width: 0; box-sizing: border-box; margin: 0; padding: 2px 0;
    border: 0; background: transparent; color: var(--primary-text-color); font: inherit; font-size: 16px;
    text-overflow: ellipsis; outline: none;
  }
  .unit { color: var(--secondary-text-color); white-space: nowrap; }
  .helper { margin: 4px 16px 0; font-size: 12px; line-height: 16px; color: var(--secondary-text-color); }
  .pickers { display: flex; flex-direction: column; gap: 8px; }
  .picker { cursor: pointer; }
  .value { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 16px; line-height: 24px; color: var(--primary-text-color); }
  .toggle { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 48px; }
  .toggle .text { flex: 1 1 auto; min-width: 0; }
  fieldset { border: 0; margin: 0; padding: 0; }
  fieldset label { display: flex; align-items: center; gap: 8px; min-height: 32px; }
`;

/** What a selector asks for: `picker` (an entity, an area, a device: each picked shown by its
 * name, as Home Assistant's pickers show them), `number`, `select`, `boolean`, else `text`. */
const PICKERS = ["entity", "area", "device"];
function kindOf(selector) {
  const name = Object.keys(selector ?? {})[0] ?? "text";
  if (PICKERS.includes(name)) return "picker";
  return ["number", "select", "boolean"].includes(name) ? name : "text";
}

class Selector extends StandIn {
  static props = ["hass", "name", "selector", "value", "label", "helper", "required", "disabled", "localizeValue"];
  static styles = FIELD_STYLES;

  /** Drawn anew only when what the field asks changes — a picker also when what it holds
   * does —; its value set in place, so a field the user is typing in keeps its focus. */
  draw() {
    const selector = this.selector ?? {};
    const kind = kindOf(selector);
    const config = Object.values(selector)[0] ?? {};
    const held = kind === "picker" ? [this.value, this.disabled] : [];
    const shape = JSON.stringify([kind, config, this.label, this.helper, this.required, typeof this.localizeValue, ...held]);
    if (shape !== this.shape) {
      this.shape = shape;
      super.draw();
      this.wire(kind, config);
    }
    this.fill(kind, config);
  }

  labelText() {
    return `${this.label ?? this.name ?? ""}${this.required ? " *" : ""}`;
  }

  optionsOf(config) {
    return (config.options ?? []).map((option) => {
      const value = typeof option === "object" && option !== null ? option.value : option;
      const own = typeof option === "object" && option !== null ? option.label : undefined;
      const key = config.translation_key ? `${config.translation_key}.options.${value}` : "";
      const localized = key && typeof this.localizeValue === "function" ? this.localizeValue(key) : "";
      return { value: String(value), label: localized || own || String(value) };
    });
  }

  /** How a picker names what it holds: an entity by its friendly name — without one, its
   * object ID with spaces, as Home Assistant's frontend names it —, an area by its name. */
  nameOf(id) {
    if (typeof id !== "string" || !id) return "";
    const name = this.hass?.states?.[id]?.attributes?.friendly_name ?? this.hass?.areas?.[id]?.name;
    if (typeof name === "string" && name) return name;
    return id.includes(".") ? id.slice(id.indexOf(".") + 1).replace(/_/g, " ") : id;
  }

  /** What a picker holds, one by one: none shows one empty picker. */
  picked(config) {
    const value = this.value;
    const entries = Array.isArray(value) ? value : value === undefined || value === null || value === "" ? [] : [value];
    return entries.length || config.multiple ? entries : [undefined];
  }

  html() {
    const selector = this.selector ?? {};
    const kind = kindOf(selector);
    const config = Object.values(selector)[0] ?? {};
    const label = escape(this.labelText());
    const helper = this.helper ? `<div class="helper">${escape(this.helper)}</div>` : "";
    if (kind === "picker") {
      const entries = this.picked(config);
      const boxes = (entries.length ? entries : [undefined]).map((id, index) => {
        const head = index === 0 ? `<span class="label">${label}</span>` : "";
        const title = id ? ` title="${escape(id)}"` : "";
        return `<div class="box picker" role="button" tabindex="0" data-index="${index}"${title}>${head}<span class="value">${escape(this.nameOf(id))}</span></div>`;
      });
      return `<div class="pickers">${boxes.join("")}</div>${helper}`;
    }
    if (kind === "boolean") {
      return `<div class="toggle"><span class="text">${label}</span><ha-switch></ha-switch></div>${helper}`;
    }
    if (kind === "select" && (config.multiple || config.mode === "list")) {
      const type = config.multiple ? "checkbox" : "radio";
      const options = this.optionsOf(config)
        .map((o) => `<label><input type="${type}" name="choice" value="${escape(o.value)}"><span>${escape(o.label)}</span></label>`)
        .join("");
      return `<fieldset><legend class="label">${label}</legend>${options}</fieldset>${helper}`;
    }
    let control;
    if (kind === "select" && config.custom_value) {
      // A select that takes any value: a text field offering the options, as Home Assistant's
      // combo box does.
      const options = this.optionsOf(config)
        .map((o) => `<option value="${escape(o.value)}">${escape(o.label)}</option>`)
        .join("");
      control = `<input type="text" list="choices"><datalist id="choices">${options}</datalist>`;
    } else if (kind === "select") {
      const options = this.optionsOf(config)
        .map((o) => `<option value="${escape(o.value)}">${escape(o.label)}</option>`)
        .join("");
      control = `<select><option value=""></option>${options}</select>`;
    } else if (kind === "number") {
      const bounds = ["min", "max", "step"].filter((k) => config[k] !== undefined).map((k) => `${k}="${escape(config[k])}"`).join(" ");
      const unit = config.unit_of_measurement ? `<span class="unit">${escape(config.unit_of_measurement)}</span>` : "";
      control = `<div class="row"><input type="number" ${bounds}>${unit}</div>`;
    } else if (config.multiline) {
      control = `<textarea rows="3"></textarea>`;
    } else {
      control = `<input type="text">`;
    }
    return `<label class="box"><span class="label">${label}</span>${control}</label>${helper}`;
  }

  wire(kind, config) {
    const root = this.shadowRoot;
    const send = (value) => {
      this.values.value = value;
      fire(this, "value-changed", { value });
    };
    if (kind === "picker") {
      // A picker clicked becomes a text field holding what it picked; left, it shows it again.
      for (const box of root.querySelectorAll(".picker")) {
        const edit = () => {
          if (this.disabled || box.querySelector("input")) return;
          const index = Number(box.dataset.index);
          const entries = this.picked(config);
          box.innerHTML = `<span class="label">${escape(this.labelText())}</span><input type="text">`;
          const input = box.querySelector("input");
          input.value = entries[index] ?? "";
          input.addEventListener("change", () => {
            const text = input.value.trim();
            if (!Array.isArray(this.value) && !config.multiple) return send(text || undefined);
            const next = [...entries];
            if (text) next[index] = text;
            else next.splice(index, 1);
            return send(next.filter(Boolean));
          });
          input.addEventListener("blur", () => {
            this.shape = undefined;
            this.draw();
          });
          input.focus();
        };
        box.addEventListener("click", edit);
        box.addEventListener("keydown", (event) => (event.key === "Enter" || event.key === " ") && (event.preventDefault(), edit()));
      }
      return;
    }
    if (kind === "boolean") {
      root.querySelector("ha-switch").addEventListener("change", (event) => {
        event.stopPropagation();
        send(event.target.checked === true);
      });
      return;
    }
    if (kind === "select" && (config.multiple || config.mode === "list")) {
      root.querySelector("fieldset").addEventListener("change", () => {
        const picked = [...root.querySelectorAll("input:checked")].map((input) => input.value);
        send(config.multiple ? picked : picked[0]);
      });
      return;
    }
    const input = root.querySelector("input, select, textarea");
    input.addEventListener("change", () => {
      const text = input.value;
      if (kind === "number") send(text === "" ? undefined : Number(text));
      else if (Array.isArray(this.value) || config.multiple) send(text.split(",").map((part) => part.trim()).filter(Boolean));
      else send(text === "" ? undefined : text);
    });
  }

  fill(kind, config) {
    const root = this.shadowRoot;
    const value = this.value;
    for (const control of root.querySelectorAll("input, select, textarea, ha-switch")) control.disabled = Boolean(this.disabled);
    if (kind === "picker") return;
    if (kind === "boolean") {
      root.querySelector("ha-switch").checked = value === true;
      return;
    }
    if (kind === "select" && (config.multiple || config.mode === "list")) {
      const picked = new Set((Array.isArray(value) ? value : [value]).map(String));
      for (const input of root.querySelectorAll("input")) input.checked = picked.has(input.value);
      return;
    }
    const input = root.querySelector("input, select, textarea");
    const text = value === undefined || value === null ? "" : Array.isArray(value) ? value.join(", ") : typeof value === "object" ? JSON.stringify(value) : String(value);
    if (input.value !== text) input.value = text;
  }
}

class ServicePicker extends StandIn {
  static props = ["hass", "value", "label", "disabled"];
  static styles = FIELD_STYLES;

  html() {
    return `<label class="box"><span class="label">${escape(this.label ?? "")}</span><input type="text" value="${escape(this.value ?? "")}" ${this.disabled ? "disabled" : ""}></label>`;
  }

  draw() {
    super.draw();
    const input = this.shadowRoot.querySelector("input");
    input.addEventListener("change", () => fire(this, "value-changed", { value: input.value }));
  }
}

// --- an alert, a panel that folds, a dialog, a table -----------------------------------------

class Alert extends StandIn {
  static props = ["title"];
  static observedAttributes = ["alert-type", "title"];
  static styles = `
    :host { display: block; }
    .alert {
      display: flex; gap: 8px; align-items: flex-start; padding: 8px 12px; border-radius: 4px;
      background: color-mix(in srgb, var(--color) 12%, transparent); color: var(--primary-text-color);
    }
    .alert::before { content: ""; flex: none; width: 4px; align-self: stretch; border-radius: 2px; background: var(--color); }
    .info { --color: var(--info-color, #039be5); }
    .warning { --color: var(--warning-color, #ffa600); }
    .error { --color: var(--error-color, #db4437); }
    .success { --color: var(--success-color, #43a047); }
    .content { flex: 1 1 auto; min-width: 0; }
    .title { font-weight: 500; }
  `;

  html() {
    const type = this.getAttribute("alert-type") ?? "info";
    const title = this.getAttribute("title") ?? this.title ?? "";
    return `<div class="alert ${escape(type)}" role="${type === "error" ? "alert" : "status"}">
      <div class="content">${title ? `<div class="title">${escape(title)}</div>` : ""}<slot></slot></div>
      <slot name="action"></slot>
    </div>`;
  }
}

class ExpansionPanel extends StandIn {
  static props = ["header", "secondary", "expanded"];
  static observedAttributes = ["header", "outlined", "expanded"];
  static styles = `
    :host { display: block; }
    :host([outlined]) { border: 1px solid var(--outline-color, var(--divider-color, #e0e0e0)); border-radius: 6px; }
    .top { display: flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 8px 0 16px; cursor: pointer; }
    .header { flex: 1 1 auto; min-width: 0; }
    .secondary { display: block; color: var(--secondary-text-color); font-size: 12px; }
    .chevron { flex: none; transition: transform 0.15s; }
    .open .chevron { transform: rotate(180deg); }
    .container { padding: 0 16px 8px; }
  `;

  get open() {
    return Boolean(this.expanded) || this.hasAttribute("expanded");
  }

  html() {
    const header = escape(this.header ?? this.getAttribute("header") ?? "");
    const secondary = this.secondary ? `<span class="secondary">${escape(this.secondary)}</span>` : "";
    return `<div class="${this.open ? "open" : ""}">
      <div class="top" role="button" tabindex="0" aria-expanded="${this.open}">
        <div class="header"><slot name="header">${header}</slot>${secondary}</div>
        <svg class="chevron" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5z"></path></svg>
      </div>
      ${this.open ? `<div class="container"><slot></slot></div>` : ""}
    </div>`;
  }

  draw() {
    super.draw();
    const top = this.shadowRoot.querySelector(".top");
    const toggle = () => {
      const expanded = !this.open;
      fire(this, "expanded-will-change", { expanded });
      this.removeAttribute("expanded");
      this.expanded = expanded;
      fire(this, "expanded-changed", { expanded });
    };
    top.addEventListener("click", toggle);
    top.addEventListener("keydown", (event) => (event.key === "Enter" || event.key === " ") && (event.preventDefault(), toggle()));
  }
}

class Dialog extends StandIn {
  static props = ["open", "heading"];
  static observedAttributes = ["header-title", "open"];
  static styles = `
    :host { display: contents; }
    .scrim { position: fixed; inset: 0; z-index: 10; display: flex; align-items: center; justify-content: center; background: rgba(0, 0, 0, 0.32); }
    .dialog {
      box-sizing: border-box; width: min(560px, calc(100vw - 32px)); max-height: calc(100vh - 32px); overflow: auto;
      padding: 24px; border-radius: 28px; background: var(--card-background-color, #fff); color: var(--primary-text-color);
    }
    h2 { margin: 0 0 16px; font-size: 22px; font-weight: 400; }
    .actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 24px; }
  `;

  html() {
    if (!(this.open || this.hasAttribute("open"))) return "";
    const title = escape(this.getAttribute("header-title") ?? this.heading ?? "");
    return `<div class="scrim"><div class="dialog" role="dialog" aria-modal="true" aria-label="${title}">
      ${title ? `<h2>${title}</h2>` : ""}<slot></slot>
      <div class="actions"><slot name="secondaryAction"></slot><slot name="primaryAction"></slot></div>
      <slot name="footer"></slot>
    </div></div>`;
  }

  connectedCallback() {
    super.connectedCallback();
    if (!this.listening) {
      this.listening = true;
      document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && this.open) {
          this.open = false;
          fire(this, "closed");
        }
      });
    }
  }
}

class DataTable extends StandIn {
  static props = ["columns", "data"];
  static styles = `
    :host { display: block; overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 8px; text-align: start; border-bottom: 1px solid var(--divider-color, #e0e0e0); }
  `;

  html() {
    const columns = Object.entries(this.columns ?? {}).filter(([, column]) => !column?.hidden);
    const head = columns.map(([key, column]) => `<th>${escape(column?.title ?? key)}</th>`).join("");
    const rows = (this.data ?? []).map((row) => `<tr>${columns.map(([key]) => `<td>${escape(row?.[key] ?? "")}</td>`).join("")}</tr>`).join("");
    return `<table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`;
  }
}

const ELEMENTS = {
  "ha-selector": Selector,
  "ha-switch": Switch,
  "ha-button": Button,
  "ha-icon": Icon,
  "ha-alert": Alert,
  "ha-card": Card,
  "ha-dialog": Dialog,
  "ha-expansion-panel": ExpansionPanel,
  "ha-service-picker": ServicePicker,
  "ha-data-table": DataTable,
  "ha-spinner": Spinner,
  "ha-svg-icon": SvgIcon,
  "ha-icon-button": IconButton,
};

/** Defines every stand-in not yet defined; resolves to the tags defined. Call it before the
 * dashboard's module and the plugin's draw anything: both read once which are defined. */
export function defineStandIns() {
  const defined = [];
  for (const tag of STAND_INS) {
    if (customElements.get(tag)) continue;
    define(tag, ELEMENTS[tag]);
    defined.push(tag);
  }
  return defined;
}
