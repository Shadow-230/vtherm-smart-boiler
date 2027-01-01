// The "VT thresholds" tile (docs/en/development/plans/plan-i14-first-configuration.md, I14.12; the owner's note
// 30): VT's central boiler's two thresholds, read from Home Assistant's states, each with its
// unit; an administrator changes one through Home Assistant's own `number.set_value` — the plugin
// writes nothing. With none picked, the tile says where to pick them. Under them, the rooms that
// cannot start the boiler by themselves, each with how long it waited at full demand (I16.3):
// information only, no alarm. A value set here asks the plugin to judge the rooms again.
// Where the plugin Zone Boiler Demand is set up and decides (the owner, 2027-01-01), the tile is its:
// its answer and why, in its own words, what its zones ask for against what starts the boiler, the
// zones that count, VT's power threshold, from which its zones by power start, and the device
// threshold as the reserve it is then. Where it does not decide, VT's thresholds stand as without
// it, under a note that says so.
import { LitElement, css, html, nothing } from "lit";
import { errorText } from "./errors";
import { formatNumber } from "./format";
import { minutes } from "./hot-water";
import { localize } from "./localize";
import type { Localize } from "./status";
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
import { demandShare, zoneBoilerDemand, type DemandView, type DemandZone } from "./zone-boiler-demand";

export const THRESHOLDS_TAG = "vtherm-smart-boiler-vt-thresholds";

/** The plugin's page in Home Assistant's settings, where "Configure" opens its options. */
const SETTINGS_PATH = "/config/integrations/integration/vtherm_smart_boiler";

export class SmartBoilerThresholds extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    past: { type: Boolean },
    typed: { state: true },
    busy: { state: true },
    note: { state: true },
    showAll: { state: true },
    demandTexts: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** The Overview shows a past moment: the thresholds and their fields are still today's, but what
   * Zone Boiler Demand answers now is not told as that moment's. */
  declare past: boolean;
  /** What an administrator typed, by threshold, until it is set. */
  declare typed: Partial<Record<ThresholdKey, string>>;
  declare busy: boolean;
  declare note: string;
  /** Whether the rooms that did not wait are unfolded. */
  declare showAll: boolean;
  /** Zone Boiler Demand's own texts in the user's language, from Home Assistant; `null` until
   * they are there, and where that plugin is not set up. */
  declare demandTexts: Localize | null;
  private demandTextsFor = "";

  constructor() {
    super();
    this.past = false;
    this.typed = {};
    this.busy = false;
    this.note = "";
    this.showAll = false;
    this.demandTexts = null;
  }

  protected willUpdate(): void {
    const hass = this.hass;
    const demand = this.demand();
    if (!hass?.loadBackendTranslation || !demand) return;
    const wanted = `${hass.language} ${demand.domain}`;
    if (this.demandTextsFor === wanted) return;
    this.demandTextsFor = wanted;
    this.demandTexts = null; // not the words of another language meanwhile
    const keep = (texts: Localize | null) => {
      if (this.demandTextsFor === wanted) this.demandTexts = texts;
    };
    hass.loadBackendTranslation("entity", demand.domain).then(keep, () => keep(null));
  }

  private demand(): DemandView | null {
    return this.installation ? zoneBoilerDemand(this.installation, this.hass?.states) : null;
  }

  /** Zone Boiler Demand's own words for one of its codes; "" where there are none to be had. */
  private demandWords(demand: DemandView, attribute: "reason" | "control", code: string | null): string {
    if (code == null) return "";
    const key = `component.${demand.domain}.entity.binary_sensor.heat_call.state_attributes.${attribute}.state.${code}`;
    const text = this.demandTexts?.(key);
    return typeof text === "string" ? text.trim() : "";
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
    const demand = this.demand();
    if (demand?.kind === "decides") return this.demandTile(demand, rows);
    // Nor do VT's thresholds decide then: no hint that they start the boiler.
    const neither = demand != null && this.neitherDecides(demand);
    return html`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("vt_thresholds.title")}</div>
      ${demand ? html`<p class="small demand-note">${this.demandNote(demand)}</p>` : nothing}
      ${rows.length
        ? html`<div class="rows">${rows.map((row) => this.row(row))}</div>
            ${neither
              ? nothing
              : html`<p class="muted small">
                  ${this.t("vt_thresholds.hint")}${deviceThresholdOne(rows) ? ` ${this.t("vt_thresholds.hint_one")}` : ""}
                </p>`}`
        : html`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${this.note ? html`<p class="problem small" role="alert">${this.note}</p>` : nothing}
      ${this.alone(installation)}
      ${rows.length ? nothing : this.settingsLink()}
    </section>`;
  }

  private settingsLink() {
    return this.isAdmin
      ? html`<a class="small" href=${SETTINGS_PATH} @click=${(e: MouseEvent) => this.open(e)}
          >${this.t("vt_thresholds.settings")}</a
        >`
      : nothing;
  }

  /** Whether neither Zone Boiler Demand nor VT's thresholds are known to decide: another plugin
   * does, or VT's central boiler is not set up for it. */
  private neitherDecides(demand: DemandView): boolean {
    return demand.control === "taken" || demand.control === "not_configured";
  }

  /** Why VT's thresholds stand here although Zone Boiler Demand is set up: it does not decide now —
   * with why, in its own words — or its answer cannot be read. */
  private demandNote(demand: DemandView): string {
    if (demand.kind === "unseen") return this.t("zone_boiler_demand.unseen");
    const why =
      demand.control === "active"
        ? this.demandWords(demand, "reason", demand.reason)
        : this.demandWords(demand, "control", demand.control);
    const said = this.t(
      this.neitherDecides(demand) ? "zone_boiler_demand.aside_plain" : "zone_boiler_demand.aside",
    );
    return why ? `${said} ${why.replace(/\.$/, "")}.` : said;
  }

  private watts(value: number): string {
    return `${formatNumber(value, this.language, 0)} W`;
  }

  /** The tile where Zone Boiler Demand decides. */
  private demandTile(demand: DemandView, rows: ThresholdRow[]) {
    const power = rows.find((row) => row.key === "power");
    const devices = rows.find((row) => row.key === "devices");
    return html`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("zone_boiler_demand.title")}</div>
      ${this.past
        ? html`<p class="muted small" data-past>${this.t("zone_boiler_demand.past")}</p>`
        : this.demandAnswer(demand)}
      ${power ? html`<div class="rows">${this.row(power, this.t("zone_boiler_demand.power"))}</div>` : nothing}
      ${devices
        ? html`<p class="muted small">${this.t("zone_boiler_demand.device", { value: this.shownValue(devices) })}</p>`
        : nothing}
      ${this.note ? html`<p class="problem small" role="alert">${this.note}</p>` : nothing}
      ${rows.length ? nothing : html`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${rows.length ? nothing : this.settingsLink()}
    </section>`;
  }

  /** Its answer now: heat or no heat, why, what its zones ask for, and which count. */
  private demandAnswer(demand: DemandView) {
    const reason = this.demandWords(demand, "reason", demand.reason);
    const share = demandShare(demand);
    return html`<div>
        <div class="answer" data-heat=${demand.heat ? "yes" : "no"}>
          ${this.t(demand.heat ? "zone_boiler_demand.heat" : "zone_boiler_demand.no_heat")}
        </div>
        ${reason ? html`<p class="small" data-reason>${reason}</p>` : nothing}
      </div>
      ${demand.askedW != null
        ? html`<div class="asked">
            <p class="small">${this.askedText(demand, demand.askedW)}</p>
            ${share != null
              ? html`<div class="bar" aria-hidden="true"><div style=${`width: ${Math.round(share * 100)}%`}></div></div>`
              : nothing}
          </div>`
        : nothing}
      ${demand.zones.length
        ? html`<div>
            <div class="muted small">${this.t("zone_boiler_demand.zones")}</div>
            <ul class="zones">
              ${demand.zones.map(
                (zone) => html`<li><span class="name">${zone.name}</span><span>${this.zoneFigure(zone)}</span></li>`,
              )}
            </ul>
          </div>`
        : nothing}`;
  }

  /** What the zones by power ask for, with where their call ends while they hold it, else where
   * they start the boiler. */
  private askedText(demand: DemandView, watts: number): string {
    const asked = this.watts(watts);
    if (demand.endW != null) return this.t("zone_boiler_demand.asked_end", { asked, end: this.watts(demand.endW) });
    if (demand.startW != null)
      return this.t("zone_boiler_demand.asked_start", { asked, start: this.watts(demand.startW) });
    return this.t("zone_boiler_demand.asked", { asked });
  }

  private zoneFigure(zone: DemandZone): string {
    if (zone.watts != null) return this.watts(zone.watts);
    if (zone.short == null) return "";
    // Two decimals only where the second says something: "0.05 °C", "0.3 °C".
    const digits = Number.isInteger(Math.round(zone.short * 100) / 10) ? 1 : 2;
    const value = `${formatNumber(zone.short, this.language, digits)} ${zone.unit}`;
    return this.t("zone_boiler_demand.zone_short", { value });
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
      row.answer === "never" || row.answer === "marked"
        ? this.t(`vt_thresholds.alone_${row.answer}`)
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

  private row(row: ThresholdRow, label = this.t(`vt_thresholds.${row.key}`)) {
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
    .answer {
      font-size: var(--sb-field-font);
      font-weight: 600;
    }
    .asked {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .bar {
      height: 8px;
      max-width: 480px;
      border-radius: 4px;
      overflow: hidden;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.08));
    }
    .bar > div {
      height: 100%;
      background: var(--state-climate-heat-color, #ff8100);
    }
    ul.zones {
      flex-flow: row wrap;
      gap: 4px 24px;
      margin-top: 2px;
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
