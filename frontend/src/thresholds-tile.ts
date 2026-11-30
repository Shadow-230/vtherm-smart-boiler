// The "VT thresholds" tile (docs/en/development/plans/plan-0.2-i14.md, I14.12; the owner's note
// 30): VT's central boiler's two thresholds, read from Home Assistant's states, each with its
// unit; an administrator changes one through Home Assistant's own `number.set_value` — the plugin
// writes nothing. With none picked, the tile says where to pick them.
import { LitElement, css, html, nothing } from "lit";
import { formatNumber } from "./format";
import { localize } from "./localize";
import { thresholdRows, valueToSet, type ThresholdKey, type ThresholdRow } from "./thresholds";
import type { HomeAssistant, Installation } from "./types";

export const THRESHOLDS_TAG = "vtherm-smart-boiler-vt-thresholds";

/** The plugin's page in Home Assistant's settings, where "Configure" opens its options. */
const SETTINGS_PATH = "/config/integrations/integration/vtherm_smart_boiler";

export class SmartBoilerThresholds extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    typed: { state: true },
    busy: { state: true },
    note: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** What an administrator typed, by threshold, until it is set. */
  declare typed: Partial<Record<ThresholdKey, string>>;
  declare busy: boolean;
  declare note: string;

  constructor() {
    super();
    this.typed = {};
    this.busy = false;
    this.note = "";
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return this.hass?.locale?.language ?? this.hass?.language ?? "en";
  }

  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  private shownValue(row: ThresholdRow): string {
    if (!row.found) return this.t("vt_thresholds.missing");
    const digits = row.step != null && row.step < 1 ? 1 : 0;
    return `${formatNumber(row.value, this.language, digits)}${row.unit ? ` ${row.unit}` : ""}`;
  }

  private async set(row: ThresholdRow): Promise<void> {
    const value = valueToSet(row, this.typed[row.key] ?? "");
    if (value == null || !this.hass) return;
    this.busy = true;
    this.note = "";
    try {
      await this.hass.callService("number", "set_value", { entity_id: row.entityId, value });
      this.typed = { ...this.typed, [row.key]: undefined };
    } catch (err) {
      const message = (err as { message?: unknown })?.message;
      this.note = this.t("vt_thresholds.failed", { message: typeof message === "string" ? message : String(err) });
    } finally {
      this.busy = false;
    }
  }

  private open(event: MouseEvent): void {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    window.history.pushState(null, "", SETTINGS_PATH);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  render() {
    const installation = this.installation;
    if (!this.hass || !installation || installation.vt_thresholds == null) return nothing;
    const rows = thresholdRows(installation, this.hass.states);
    return html`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("vt_thresholds.title")}</div>
      ${rows.length
        ? html`<div class="rows">${rows.map((row) => this.row(row))}</div>
            <p class="muted small">${this.t("vt_thresholds.hint")}</p>`
        : html`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${this.note ? html`<p class="problem small" role="alert">${this.note}</p>` : nothing}
      ${this.isAdmin && !rows.length
        ? html`<a class="small" href=${SETTINGS_PATH} @click=${(e: MouseEvent) => this.open(e)}
            >${this.t("vt_thresholds.settings")}</a
          >`
        : nothing}
    </section>`;
  }

  private row(row: ThresholdRow) {
    const label = this.t(`vt_thresholds.${row.key}`);
    const typed = this.typed[row.key];
    const value = typed ?? (row.value != null ? String(row.value) : "");
    const ready = typed != null && valueToSet(row, typed) != null && valueToSet(row, typed) !== row.value;
    return html`<div class="row">
      <div>
        <div class="muted small">${label}</div>
        <div class="value">${this.shownValue(row)}</div>
      </div>
      ${this.isAdmin && row.found
        ? html`<div class="edit">
            <input
              type="number"
              inputmode="decimal"
              aria-label=${this.t("vt_thresholds.new_value", { name: label })}
              min=${row.min ?? nothing}
              max=${row.max ?? nothing}
              step=${row.step ?? "any"}
              .value=${value}
              @input=${(e: Event) => (this.typed = { ...this.typed, [row.key]: (e.target as HTMLInputElement).value })}
              @keydown=${(e: KeyboardEvent) => {
                if (e.key === "Enter" && ready) void this.set(row);
              }}
            />
            <button class="set" ?disabled=${!ready || this.busy} @click=${() => this.set(row)}>
              ${this.t("vt_thresholds.set")}
            </button>
          </div>`
        : nothing}
    </div>`;
  }

  static styles = css`
    :host {
      display: block;
      grid-column: 1 / -1; /* a full row of the tiles: room for both values and their boxes */
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .rows {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 32px;
    }
    .row {
      display: flex;
      align-items: flex-end;
      flex-wrap: wrap;
      gap: 8px 14px;
    }
    .value {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .edit {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    input {
      width: 88px;
      min-height: 36px;
      box-sizing: border-box;
      padding: 0 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.24));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      font: inherit;
    }
    input:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 1px;
    }
    button.set {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 12px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: transparent;
      color: var(--primary-color);
    }
    button.set:disabled {
      color: var(--disabled-text-color, #9e9e9e);
      cursor: default;
    }
    button.set:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    p {
      margin: 0;
    }
    .problem {
      color: var(--error-color, #db4437);
    }
    a {
      color: var(--primary-color);
      font-weight: 600;
      text-decoration: none;
      align-self: flex-start;
    }
    a:hover {
      text-decoration: underline;
    }
    a:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
      border-radius: 4px;
    }
  `;
}

if (!customElements.get(THRESHOLDS_TAG)) {
  customElements.define(THRESHOLDS_TAG, SmartBoilerThresholds);
}
