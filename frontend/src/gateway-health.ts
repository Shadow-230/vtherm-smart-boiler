// How often the boiler's interface restarted (plan-w29-gateway-health.md, W29.4): a small card on
// the tab "Status and alarms", right after Signals — on the page and in the VTherm Dashboard,
// which shows the same tab. The plugin's command `gateway` answers in the form of the boiler's own
// data (plan-w26-boiler-counters.md, B3); nothing is reckoned here. Information only: no colour, no
// warning. No card where no restart indicator is set (`null`), nor before the first answer.
import { LitElement, css, html, nothing } from "lit";
import { IncompleteAnswer, errorText } from "./errors";
import { formatNumber } from "./format";
import { localize } from "./localize";
import { Reconnect } from "./reconnect";
import { profileZone, userLocale } from "./time";
import type { HomeAssistant, Installation } from "./types";
import { momentLabel } from "./why";

export const GATEWAY_HEALTH_TAG = "vtherm-smart-boiler-gateway-health";
const REFRESH_MS = 60000;

/** A note of the group: a code with its values, for the whole group (`signal` null). */
export interface GatewayNote {
  code: string;
  signal: string | null;
  values: Record<string, unknown>;
}

/** The group as the plugin answers it (gateway_health.py). `state` null: an error in the count. */
export interface GatewayGroup {
  state: string | null;
  facts: Record<string, unknown> | null;
  notes: GatewayNote[];
}

/** What the card draws, in words. `last` null: no restart known, the row is left out. */
export interface GatewayCard {
  restarts: string;
  last: string | null;
  notes: string[];
}

export interface GatewayWords {
  t: (key: string, values?: Record<string, string>) => string;
  language: string;
  timeZone?: string;
}

function isMapping(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function finite(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** The group in the plugin's answer; `null` where no restart indicator is set. Any other answer is
 * incomplete. */
export function gatewayOf(answer: unknown): GatewayGroup | null {
  if (!isMapping(answer) || !("gateway" in answer)) throw new IncompleteAnswer("gateway");
  const group = answer.gateway;
  if (group === null) return null;
  if (!isMapping(group)) throw new IncompleteAnswer("gateway");
  const { state, facts, notes } = group;
  if (state !== null && typeof state !== "string") throw new IncompleteAnswer("gateway.state");
  if (facts !== null && !isMapping(facts)) throw new IncompleteAnswer("gateway.facts");
  if (!Array.isArray(notes)) throw new IncompleteAnswer("gateway.notes");
  const read = notes.flatMap((note: unknown): GatewayNote[] =>
    isMapping(note) && typeof note.code === "string"
      ? [
          {
            code: note.code,
            signal: typeof note.signal === "string" ? note.signal : null,
            values: isMapping(note.values) ? note.values : {},
          },
        ]
      : [],
  );
  return { state, facts, notes: read };
}

/** "Restarts": the last 24 h and 7 days, "none", or "200 or more" where that many are kept inside
 * the 7 days; in any state but `ok`, or with a count missing, "Not known now" — never "none". */
function restartsText(group: GatewayGroup, words: GatewayWords): string {
  const day = finite(group.facts?.restarts_24h);
  const week = finite(group.facts?.restarts_7d);
  if (group.state !== "ok" || day === null || week === null) return words.t("not_known_now");
  if (day === 0 && week === 0) return words.t("none");
  const number = (value: number) => formatNumber(value, words.language, 0);
  return words.t("counts", {
    day: number(day),
    week: group.facts?.more === true ? words.t("many") : number(week),
  });
}

/** A note in words; `null` for a code the page does not know, or one without its value. */
function noteText(note: GatewayNote, words: GatewayWords): string | null {
  if (note.code === "counted_since") {
    const at = finite(note.values.at);
    return at === null
      ? null
      : words.t("counted_since", { date: momentLabel(at * 1000, words.language, words.timeZone) });
  }
  if (note.code === "ha_off") {
    const hours = finite(note.values.hours);
    return hours === null
      ? null
      : words.t("ha_off", { hours: formatNumber(hours, words.language, Number.isInteger(hours) ? 0 : 1) });
  }
  return null;
}

/** What the card says of a group. */
export function gatewayCard(group: GatewayGroup, words: GatewayWords): GatewayCard {
  const last = finite(group.facts?.last_restart);
  return {
    restarts: restartsText(group, words),
    last: last === null ? null : momentLabel(last * 1000, words.language, words.timeZone),
    notes: group.notes.map((note) => noteText(note, words)).filter((text) => text !== null),
  };
}

export class SmartBoilerGatewayHealth extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    group: { state: true },
    error: { state: true },
  };

  declare hass?: HomeAssistant;
  /** Read again with it: the plugin's settings may have changed. */
  declare installation?: Installation;
  /** `null`: nothing to draw — no restart indicator, or no answer yet. */
  declare group: GatewayGroup | null;
  declare error: string;
  private timer: number | undefined;
  private started = false;
  private asked: Installation | undefined; // the installation shown at the last such read
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.group = null;
    this.error = "";
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => void this.ask(), REFRESH_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearInterval(this.timer);
  }

  protected willUpdate(): void {
    this.toggleAttribute("hidden", !this.group && !this.error);
  }

  protected updated(): void {
    if (!this.hass || (this.started && this.asked === this.installation)) return;
    this.started = true;
    this.asked = this.installation;
    void this.ask();
  }

  private async ask(): Promise<void> {
    if (!this.hass) return;
    try {
      this.group = gatewayOf(await this.hass.callWS<unknown>({ type: "vtherm_smart_boiler/gateway" }));
      this.error = "";
      this.retry.done("gateway");
    } catch (err) {
      // A dropped connection: the card keeps what it shows and reads again once it is back.
      if (this.retry.dropped(err, "gateway", () => this.ask())) return;
      this.error = this.t("error", { message: errorText(err, this.hass?.language) });
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, `gateway_health.${key}`, values);
  }

  render() {
    if (!this.hass || (!this.group && !this.error)) return nothing;
    const card = this.group
      ? gatewayCard(this.group, {
          t: (key, values) => this.t(key, values),
          language: userLocale(this.hass),
          timeZone: profileZone(this.hass),
        })
      : null;
    return html`<section class="card">
      <h3>${this.t("title")}</h3>
      ${this.error
        ? html`<p class="error" role="alert">${this.error}</p>`
        : card
          ? html`<dl>
                <div data-row="restarts">
                  <dt>${this.t("restarts")}</dt>
                  <dd>${card.restarts}</dd>
                </div>
                ${card.last === null
                  ? nothing
                  : html`<div data-row="last_restart">
                      <dt>${this.t("last_restart")}</dt>
                      <dd>${card.last}</dd>
                    </div>`}
              </dl>
              ${card.notes.map((note) => html`<p class="muted small">${note}</p>`)}`
          : nothing}
    </section>`;
  }

  static styles = css`
    /* A card of the tab's columns (status-view.ts), which flow round what draws nothing. */
    :host {
      display: block;
      break-inside: avoid;
      margin: 0 0 16px;
    }
    :host([hidden]) {
      display: none;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      min-width: 0;
    }
    h3 {
      margin: 0 0 8px;
      font-size: 16px;
      font-weight: 600;
    }
    dl {
      margin: 8px 0 0;
    }
    dl > div {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 2px 12px;
      padding: 8px 0;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    dd {
      margin: 0;
      font-variant-numeric: tabular-nums;
    }
    p {
      margin: 6px 0;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
  `;
}

if (!customElements.get(GATEWAY_HEALTH_TAG)) {
  customElements.define(GATEWAY_HEALTH_TAG, SmartBoilerGatewayHealth);
}
