// The "VT thresholds" tile (docs/en/development/plans/plan-i14-first-configuration.md, I14.12; the owner's note
// 30): VT's central boiler's two thresholds, read from Home Assistant's states, each with its
// unit; an administrator changes one through Home Assistant's own `number.set_value` — the plugin
// writes nothing. With none picked, the tile says where to pick them. Under them, the rooms that
// cannot start the boiler by themselves, each with how long it waited at full demand (I16.3):
// information only, no alarm. A value set here asks the plugin to judge the rooms again.
import { LitElement, css, html, nothing } from "lit";
import { errorText } from "./errors";
import { formatNumber } from "./format";
import { minutes } from "./hot-water";
import { localize } from "./localize";
import {
  deviceThresholdOne,
  roomsNotAlone,
  roomsThatWaited,
  thresholdOff,
  thresholdRows,
  waitDelay,
  unjudgedThreshold,
  valueToSet,
  type AloneRow,
  type ThresholdKey,
  type ThresholdRow,
} from "./thresholds";
import type { HomeAssistant, Installation } from "./types";
import { userLocale } from "./time";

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
    showAll: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** What an administrator typed, by threshold, until it is set. */
  declare typed: Partial<Record<ThresholdKey, string>>;
  declare busy: boolean;
  declare note: string;
  /** Whether the rooms that did not wait are unfolded. */
  declare showAll: boolean;

  constructor() {
    super();
    this.typed = {};
    this.busy = false;
    this.note = "";
    this.showAll = false;
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  private shownValue(row: ThresholdRow): string {
    if (!row.found) return this.t("vt_thresholds.missing");
    if (thresholdOff(row)) return this.t("vt_thresholds.off");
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
      // I16.3: the rooms are judged against the thresholds as the plugin reads them.
      this.dispatchEvent(new CustomEvent("installation-changed", { bubbles: true, composed: true }));
    } catch (err) {
      this.note = this.t("vt_thresholds.failed", { message: errorText(err, this.hass?.language) });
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
            <p class="muted small">
              ${this.t("vt_thresholds.hint")}${deviceThresholdOne(rows) ? ` ${this.t("vt_thresholds.hint_one")}` : ""}
            </p>`
        : html`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${this.note ? html`<p class="problem small" role="alert">${this.note}</p>` : nothing}
      ${this.alone(installation)}
      ${this.isAdmin && !rows.length
        ? html`<a class="small" href=${SETTINGS_PATH} @click=${(e: MouseEvent) => this.open(e)}
            >${this.t("vt_thresholds.settings")}</a
          >`
        : nothing}
    </section>`;
  }

  /** A wait, kept on one line ("11 h 30 min" never split). */
  private duration(seconds: number | null): string {
    if (seconds == null) return "—";
    const { hours, minutes: m } = minutes(seconds);
    const text = hours
      ? this.t("vt_thresholds.hours", { hours: String(hours), minutes: String(m).padStart(2, "0") })
      : this.t("vt_thresholds.minutes", { minutes: String(m) });
    return text.replace(/ /g, " ");
  }

  /** I16.3: the rooms that cannot start the boiler by themselves, one line each — those that
   * waited shown, the others folded (the owner, 2026-12-04). */
  private alone(installation: Installation) {
    const rows = roomsNotAlone(installation);
    if (!rows.length) return nothing;
    const unjudged = unjudgedThreshold(installation);
    const { waited, rest } = roomsThatWaited(rows);
    const shown = this.showAll ? [...waited, ...rest] : waited;
    const count = String(rest.length);
    const delay = waitDelay(installation);
    return html`<div class="alone">
      <div class="label">${this.t("vt_thresholds.alone_title")}</div>
      ${shown.length
        ? html`<ul>
            ${shown.map((row) => this.aloneRow(row))}
          </ul>`
        : nothing}
      ${rest.length
        ? html`<p class="muted small">
            ${this.t(waited.length ? "vt_thresholds.alone_rest" : "vt_thresholds.alone_none_waited", { count })}
            <button class="more" aria-expanded=${this.showAll ? "true" : "false"} @click=${() => (this.showAll = !this.showAll)}>
              ${this.t(this.showAll ? "vt_thresholds.alone_show_fewer" : "vt_thresholds.alone_show_all")}
            </button>
          </p>`
        : nothing}
      <p class="muted small">${this.t("vt_thresholds.alone_hint")}</p>
      ${delay != null ? html`<p class="muted small">${this.t("vt_thresholds.alone_delay", { delay: this.duration(delay) })}</p>` : nothing}
      ${unjudged ? html`<p class="muted small">${this.t(`vt_thresholds.alone_partial_${unjudged}`)}</p>` : nothing}
    </div>`;
  }

  private aloneRow(row: AloneRow) {
    // "from X %": that share included (VT's >=); "above X %": only above it (spread switches).
    const answer =
      row.answer === "never"
        ? this.t("vt_thresholds.alone_never")
        : this.t(`vt_thresholds.alone_${row.answer}`, { percent: String(row.fromPercent ?? "—") });
    const wait =
      row.daySeconds == null && row.weekSeconds == null
        ? this.t("vt_thresholds.alone_wait_unknown")
        : this.t("vt_thresholds.alone_wait", {
            day: this.duration(row.daySeconds),
            week: this.duration(row.weekSeconds),
          });
    return html`<li>
      <span class="name">${row.name}</span>
      <span>${answer}</span>
      <span class="muted small wait">${wait}</span>
    </li>`;
  }

  private row(row: ThresholdRow) {
    const label = this.t(`vt_thresholds.${row.key}`);
    const typed = this.typed[row.key];
    const value = typed ?? (row.value != null ? String(row.value) : "");
    const ready = typed != null && valueToSet(row, typed) != null && valueToSet(row, typed) !== row.value;
    // U4 (the owner, 2026-12-07: the boxes out of line): the label above one line — the value, its
    // box and Set, centred on it, the value and the box one height and one font size.
    return html`<div class="row">
      <div class="muted small">${label}</div>
      <div class="line">
        <div class="value">${this.shownValue(row)}</div>
        ${this.isAdmin && row.found
          ? html`<input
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
            </button>`
          : nothing}
      </div>
    </div>`;
  }

  static styles = css`
    :host {
      display: block; /* a row of its own below the tiles: room for both values and their boxes */
      --sb-field: 40px; /* a value and its box: one height */
      --sb-field-font: 24px; /* and one font size */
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
      flex-direction: column;
      gap: 4px;
      min-width: 0;
    }
    .line {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px 10px;
    }
    .value {
      height: var(--sb-field);
      line-height: var(--sb-field);
      font-size: var(--sb-field-font);
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    input {
      width: calc(6ch + 32px); /* six digits, the padding and the browser's arrows */
      height: var(--sb-field);
      font-size: var(--sb-field-font);
      box-sizing: border-box;
      padding: 0 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.24));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      font-family: inherit;
      font-variant-numeric: tabular-nums;
    }
    input:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 1px;
    }
    button.set {
      appearance: none;
      border: 0;
      border-radius: 10px;
      height: var(--sb-field);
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
    button.more {
      appearance: none;
      border: 0;
      background: none;
      padding: 0 2px;
      font: inherit;
      color: var(--primary-color);
      cursor: pointer;
    }
    button.more:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .alone {
      display: flex;
      flex-direction: column;
      gap: 6px;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding-top: 10px;
      min-width: 0;
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    li {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 2px 10px;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .name {
      font-weight: 600;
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
