// The time range's picker (docs/en/development/plans/plan-0.2-i18.md, I18.3–I18.4): the four
// presets as buttons, and days of one's own — two lists offering only the days the plugin keeps —
// on the Overview above the burner modulation and the chart, and at the top of the Burner tab.
// One range for both: a pick goes to the panel as a `range-changed` event with the new `Range`,
// and both views follow it. Cards on a dashboard have no picker: they keep the last 24 h. The
// same picker at the top of the Journal (plan-dashboard-ui.md, the owner's decision 1), with 14
// days besides and days of one's own two weeks back, as only the journal keeps that much; the
// Journal keeps its range to itself.
import { LitElement, css, html, nothing } from "lit";
import { localize } from "./localize";
import {
  PRESETS,
  RANGE_DAYS,
  type Preset,
  ownRange,
  pickableDays,
  sameRange,
  windowOf,
  daysIn,
  type LocalDay,
  type Range,
} from "./range";
import { homeZone } from "./time";
import type { HomeAssistant } from "./types";

export const RANGE_TAG = "vtherm-smart-boiler-range";

type Translate = (key: string, values?: Record<string, string>) => string;

/** A date "YYYY-MM-DD" as a day is named in the user's language ("Thu 3 Dec"): the calendar
 * date itself, whatever the zone. */
export function dateText(date: string, language: string): string {
  const [year, month, day] = date.split("-").map(Number);
  const t = Date.UTC(year, month - 1, day, 12);
  try {
    return new Intl.DateTimeFormat(language, { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(t);
  } catch {
    return date;
  }
}

/** What a range is called above what it shows: "The last 24 h", "Yesterday", "Thu 3 Dec –
 * Sat 5 Dec". */
export function rangeHeading(range: Range, language: string, t: Translate): string {
  if (range.kind === "preset") return t(`range.heading.${range.preset}`);
  const from = dateText(range.from, language);
  return range.from === range.to ? from : t("range.heading.days", { from, to: dateText(range.to, language) });
}

/** A pick told to the panel: both views follow it. */
export function rangeEvent(range: Range): CustomEvent<Range> {
  return new CustomEvent<Range>("range-changed", { detail: range, bubbles: true, composed: true });
}

export class SmartBoilerRange extends LitElement {
  static properties = {
    hass: { attribute: false },
    range: { attribute: false },
    presets: { attribute: false },
    keep: { attribute: false },
    open: { state: true },
    from: { state: true },
    to: { state: true },
  };

  declare hass?: HomeAssistant;
  declare range: Range;
  /** The presets offered, in order: the four by default; the Journal's add 14 days. */
  declare presets: readonly Preset[];
  /** How many days back one can pick: the history's by default; the Journal's 14. */
  declare keep: number;
  /** The days of one's own shown to pick from. */
  declare open: boolean;
  declare from: string;
  declare to: string;
  /** The days to pick from and whether the range ends now, worked out once a minute: the
   * picker draws again at every state Home Assistant sends. */
  private known: { key: string; live: boolean; days: LocalDay[] } = { key: "", live: false, days: [] };

  constructor() {
    super();
    this.range = { kind: "preset", preset: "last_24h" };
    this.presets = PRESETS;
    this.keep = RANGE_DAYS;
    this.open = false;
    this.from = "";
    this.to = "";
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return this.hass?.locale?.language ?? this.hass?.language ?? "en";
  }

  /** A preset or days picked: the panel hears it. */
  pick(range: Range): void {
    this.open = false;
    if (!sameRange(range, this.range)) this.dispatchEvent(rangeEvent(range));
  }

  /** The days of one's own shown, or hidden again: shown from the days the range covers now. */
  toggleOwn(): void {
    this.open = !this.open;
    if (!this.open) return;
    const zone = homeZone(this.hass);
    const now = Date.now();
    const days = daysIn(windowOf(this.range, now, zone, this.keep), zone);
    const today = pickableDays(now, zone, this.keep).at(-1) as LocalDay;
    this.from = days[0]?.date ?? today.date;
    this.to = days.at(-1)?.date ?? today.date;
  }

  /** "Show": the days picked, in either order, kept within the days the plugin keeps. */
  showOwn(): void {
    const zone = homeZone(this.hass);
    this.pick(ownRange(this.from, this.to, Date.now(), zone, this.keep));
  }

  private daysNow(): { live: boolean; days: LocalDay[] } {
    const zone = homeZone(this.hass);
    const now = Date.now();
    const key = `${JSON.stringify(this.range)}|${zone}|${this.keep}|${Math.floor(now / 60000)}`;
    if (this.known.key !== key) {
      this.known = { key, live: windowOf(this.range, now, zone, this.keep).live, days: pickableDays(now, zone, this.keep) };
    }
    return this.known;
  }

  render() {
    const { live, days } = this.daysNow();
    const lang = this.language;
    const options = (chosen: string) =>
      [...days].reverse().map(
        (day) => html`<option value=${day.date} ?selected=${day.date === chosen}>${dateText(day.date, lang)}</option>`,
      );
    return html`
      <div class="bar" role="group" aria-label=${this.t("range.label")}>
        ${this.presets.map((preset) => {
          const on = this.range.kind === "preset" && this.range.preset === preset;
          return html`<button
            class="pill preset ${on ? "on" : ""}"
            aria-pressed=${on ? "true" : "false"}
            @click=${() => this.pick({ kind: "preset", preset })}
          >
            ${this.t(`range.${preset}`)}
          </button>`;
        })}
        <button
          class="pill own ${this.range.kind === "days" ? "on" : ""}"
          aria-pressed=${this.range.kind === "days" ? "true" : "false"}
          aria-expanded=${this.open ? "true" : "false"}
          @click=${() => this.toggleOwn()}
        >
          ${this.range.kind === "days" ? rangeHeading(this.range, lang, (k, v) => this.t(k, v)) : this.t("range.own")}
        </button>
        ${live ? html`<span class="note"><i class="dot" aria-hidden="true"></i>${this.t("range.live")}</span>` : nothing}
      </div>
      ${this.open
        ? html`<form
            class="days"
            aria-label=${this.t("range.own")}
            @submit=${(e: Event) => {
              e.preventDefault();
              this.showOwn();
            }}
          >
            <label
              >${this.t("range.from")}
              <select @change=${(e: Event) => (this.from = (e.target as HTMLSelectElement).value)}>
                ${options(this.from)}
              </select></label
            >
            <label
              >${this.t("range.to")}
              <select @change=${(e: Event) => (this.to = (e.target as HTMLSelectElement).value)}>
                ${options(this.to)}
              </select></label
            >
            <button type="submit" class="pill on">${this.t("range.show")}</button>
            <span class="hint">${this.t("range.own_hint", { days: String(this.keep) })}</span>
          </form>`
        : nothing}
    `;
  }

  static styles = css`
    :host {
      display: block;
    }
    .bar,
    .days {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .days {
      margin-top: 10px;
      gap: 8px 12px;
    }
    .pill {
      appearance: none;
      border: 0;
      font: inherit;
      font-size: 13px;
      font-weight: 600;
      min-height: 36px;
      padding: 0 14px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
      cursor: pointer;
      white-space: nowrap;
    }
    .pill.on {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    .pill:focus-visible,
    select:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .note,
    .hint {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .note {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--success-color, #43a047);
    }
    label {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      color: var(--secondary-text-color);
    }
    select {
      font: inherit;
      font-size: 14px;
      min-height: 36px;
      padding: 0 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    .hint {
      flex: 1 1 100%;
    }
  `;
}

if (!customElements.get(RANGE_TAG)) {
  customElements.define(RANGE_TAG, SmartBoilerRange);
}
