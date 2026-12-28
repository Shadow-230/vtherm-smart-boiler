// "The boiler and its interface" (plan-w29-gateway-health.md): how often the boiler's interface
// restarted (W29.4) and the boiler's own counts of failed ignitions and flame losses (W29.8), in a
// small card — on the page and in the VTherm Dashboard, which shows the same tab. The plugin's
// command `gateway` answers in the form of the boiler's own data (plan-w26-boiler-counters.md, B3);
// nothing is reckoned here. Information only: no colour, no warning. Either part stands without the
// other; with neither set up, one line says what to pick and where. No card before the first answer.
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

/** The boiler's own counts the card has a row for; the names of their rows and texts too. */
const COUNTS = ["failed_ignitions", "flame_losses"];

/** A note of a group: a code with its values, for the whole group (`signal` null) or one signal. */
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

/** One of the boiler's own counts: its state now and where it stands (`null`: not known). */
export interface CountReading {
  signal: string;
  state: string | null;
  value: number | null;
}

/** The boiler's own counts as the plugin answers them (W29.8). `facts` null: an error in them. */
export interface IgnitionGroup {
  readings: CountReading[];
  facts: Record<string, unknown> | null;
  notes: GatewayNote[];
}

/** What the card draws of the restarts, in words. `last` null: no restart known, the row is left
 * out. */
export interface GatewayCard {
  restarts: string;
  last: string | null;
  notes: string[];
}

/** What the card draws of one of the boiler's own counts, in words. */
export interface CountRow {
  signal: string;
  rises: string;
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

/** A number that can be a count; `null` for any other. */
function countIn(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value : null;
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
  return { state, facts, notes: notesOf(notes) };
}

/** The boiler's own counts in the plugin's answer; `null` where none is mapped, and in the answer
 * of an older plugin, which has none. Any other answer is incomplete. */
export function ignitionOf(answer: unknown): IgnitionGroup | null {
  if (!isMapping(answer)) throw new IncompleteAnswer("ignition");
  const group = answer.ignition;
  if (group === null || group === undefined) return null;
  if (!isMapping(group)) throw new IncompleteAnswer("ignition");
  const { readings, facts, notes } = group;
  if (!Array.isArray(readings)) throw new IncompleteAnswer("ignition.readings");
  if (facts !== null && !isMapping(facts)) throw new IncompleteAnswer("ignition.facts");
  if (!Array.isArray(notes)) throw new IncompleteAnswer("ignition.notes");
  const read = readings.flatMap((reading: unknown): CountReading[] =>
    isMapping(reading) && typeof reading.signal === "string"
      ? [
          {
            signal: reading.signal,
            state: typeof reading.state === "string" ? reading.state : null,
            value: countIn(reading.value),
          },
        ]
      : [],
  );
  return { readings: read, facts, notes: notesOf(notes) };
}

function notesOf(notes: unknown[]): GatewayNote[] {
  return notes.flatMap((note: unknown): GatewayNote[] =>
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
}

/** A count over the last 24 h and 7 days: both, "none", or — in any state but `ok`, or with one of
 * them missing — "Not known now", never "none". `many`: 200 or more inside the 7 days. */
function countsText(state: string | null, inDay: unknown, inWeek: unknown, words: GatewayWords, many = false): string {
  const day = countIn(inDay);
  const week = countIn(inWeek);
  if (state !== "ok" || day === null || week === null) return words.t("not_known_now");
  if (day === 0 && week === 0) return words.t("none");
  const number = (value: number) => formatNumber(value, words.language, 0);
  return words.t("counts", { day: number(day), week: many ? words.t("many") : number(week) });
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
  return note.code === "zero" ? words.t("count_zero") : null;
}

/** What the card says of the interface's restarts. */
export function gatewayCard(group: GatewayGroup, words: GatewayWords): GatewayCard {
  const { state, facts, notes } = group;
  const last = finite(facts?.last_restart);
  return {
    restarts: countsText(state, facts?.restarts_24h, facts?.restarts_7d, words, facts?.more === true),
    last: last === null ? null : momentLabel(last * 1000, words.language, words.timeZone),
    notes: notes.map((note) => noteText(note, words)).filter((text) => text !== null),
  };
}

/** What the card says of the boiler's own counts, a row for each one mapped: how much it rose,
 * below it where the count stands — its last value, also where it is not reported any more. */
export function countRows(group: IgnitionGroup, words: GatewayWords): CountRow[] {
  return group.readings
    .filter(({ signal }) => COUNTS.includes(signal))
    .map(({ signal, state, value }) => ({
      signal,
      rises: countsText(state, group.facts?.[`${signal}_24h`], group.facts?.[`${signal}_7d`], words),
      notes: [
        value === null ? null : words.t("own_count", { count: formatNumber(value, words.language, 0) }),
        ...group.notes.filter((note) => note.signal === signal).map((note) => noteText(note, words)),
      ].filter((text) => text !== null),
    }));
}

export class SmartBoilerGatewayHealth extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    answer: { state: true },
    error: { state: true },
  };

  declare hass?: HomeAssistant;
  /** Read again with it: the plugin's settings may have changed. */
  declare installation?: Installation;
  /** `null`: no answer yet, nothing to draw; a part `null` in it: not set up. */
  declare answer: { gateway: GatewayGroup | null; ignition: IgnitionGroup | null } | null;
  declare error: string;
  private timer: number | undefined;
  private started = false;
  private asked: Installation | undefined; // the installation shown at the last such read
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.answer = null;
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
    this.toggleAttribute("hidden", !this.answer && !this.error);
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
      const answer = await this.hass.callWS<unknown>({ type: "vtherm_smart_boiler/gateway" });
      // Either part stands without the other: one that cannot be read is said so below it.
      const failures: unknown[] = [];
      const part = <T>(read: (answer: unknown) => T | null): T | null => {
        try {
          return read(answer);
        } catch (err) {
          failures.push(err);
          return null;
        }
      };
      this.answer = { gateway: part(gatewayOf), ignition: part(ignitionOf) };
      this.error = failures.length ? this.t("error", { message: errorText(failures[0], this.hass?.language) }) : "";
      this.retry.done("gateway");
    } catch (err) {
      // A dropped connection: the card keeps what it shows and reads again once it is back.
      if (this.retry.dropped(err, "gateway", () => this.ask())) return;
      this.answer = null;
      this.error = this.t("error", { message: errorText(err, this.hass?.language) });
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, `gateway_health.${key}`, values);
  }

  render() {
    if (!this.hass || (!this.answer && !this.error)) return nothing;
    return html`<section class="card">
      <h3>${this.t("title")}</h3>
      ${this.parts({
        t: (key, values) => this.t(key, values),
        language: userLocale(this.hass),
        timeZone: profileZone(this.hass),
      })}
      ${this.error ? html`<p class="error" role="alert">${this.error}</p>` : nothing}
    </section>`;
  }

  private parts(words: GatewayWords) {
    const { gateway = null, ignition = null } = this.answer ?? {};
    const rows = ignition ? countRows(ignition, words) : [];
    if (!gateway && !ignition) {
      return this.error ? nothing : html`<p class="muted small" data-empty>${this.t("nothing_set_up")}</p>`;
    }
    // Set up, and not one count in it the card can read: never "nothing set up".
    if (!gateway && !rows.length) return html`<p class="muted small">${this.t("not_known_now")}</p>`;
    return html`${gateway ? this.restarts(gatewayCard(gateway, words)) : nothing}
    ${rows.length ? this.counts(rows) : nothing}`;
  }

  private restarts(card: GatewayCard) {
    return html`<dl>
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
      ${card.notes.map((note) => html`<p class="muted small">${note}</p>`)}`;
  }

  private counts(rows: CountRow[]) {
    return html`<dl>
      ${rows.map(
        (row) => html`<div data-row=${row.signal}>
          <dt>${this.t(row.signal)}</dt>
          <dd>${row.rises}</dd>
          ${row.notes.length
            ? html`<dd class="notes" data-count=${row.signal}>
                ${row.notes.map((note) => html`<p class="muted small">${note}</p>`)}
              </dd>`
            : nothing}
        </div>`,
      )}
    </dl>`;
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
    /* A count's muted lines, below its row. */
    dd.notes {
      flex-basis: 100%;
    }
    dd.notes p {
      margin: 0;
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
