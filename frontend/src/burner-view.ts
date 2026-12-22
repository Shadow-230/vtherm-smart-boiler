// The Burner tab (docs/en/development/plans/plan-i10-boiler-page.md, I10.5): the monitor's burner
// metrics as tiles, its burns on a timeline, and how long the heating burns lasted. The burns are
// the monitor's own (vtherm_smart_boiler/burns); nothing is judged here. I18.4: the page's time
// range, picked at the top — for one day or less, the burns and the tiles of that window, worked
// out by the plugin with the monitor's own rules (the sensors' last 24 h for the default); over
// several days, the tiles of the whole range, then bars day by day from the plugin's day summaries
// (vtherm_smart_boiler/days) and, for today, from its burns so far. A day picked shows its burns.
import { LitElement, css, html, nothing } from "lit";
import type { DaysAnswer } from "./analyses";
import {
  begunBefore,
  cutCauses,
  dayFigures,
  histogram,
  minutesOf,
  FULL_BURNS_NEEDED,
  recentBurns,
  tileBasis,
  tooFewBurns,
  veryShortShare,
  type BurnInfo,
  type BurnsAnswer,
  type DayFigures,
} from "./burner";
import { condensingReturn } from "./live";
import { formatNumber, formatTemperature, numberOf } from "./format";
import { connectionDropped, errorText, listIn } from "./errors";
import { localize } from "./localize";
import {
  DEFAULT_RANGE,
  burnsFields,
  byDays,
  dayRange,
  daysIn,
  sameRange,
  windowOf,
  type Range,
} from "./range";
import "./range-picker";
import { dateText, rangeEvent, rangeHeading } from "./range-picker";
import { Reconnect } from "./reconnect";
import { dateKey, homeZone, profileZone, startOfDay, userLocale } from "./time";
import { axisTicks, BAR_MIN_PX, barStyle, clock, tickStyle } from "./timeline";
import type { HomeAssistant, Installation } from "./types";

export const BURNER_TAG = "vtherm-smart-boiler-burner";

const DAY_S = 86400;
const REFRESH_MS = 5 * 60000; // the monitor analyses every 5 minutes
const METRICS: [key: string, digits: number][] = [
  ["starts_per_hour", 1],
  ["median_burn", 0],
  ["short_burn_share", 0],
  ["burner_hours", 1],
  ["condensing_share", 0],
];
/** The tiles whose words name the last 24 h: over another window, "the time shown". */
const OVER_TIME = new Set(["starts_per_hour", "burner_hours"]);

/** What a tile shows: its value with its unit, and beside the short burns the share under 3 min. */
interface Tile {
  key: string;
  value: number | null;
  unit: unknown;
  under: number | null;
}

export class SmartBoilerBurner extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    range: { attribute: false },
    answer: { state: true },
    days: { state: true },
    error: { state: true },
    hovered: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** I18.2: the page's time range, from the panel; picked at the top of the tab. */
  declare range: Range;
  /** The burns of the range: the monitor's last analysis, or the window's (I18.1) — over several
   * days only for its tiles, none where it could not be read. */
  declare answer: BurnsAnswer | null;
  /** I18.4: over several days, each day's figures. */
  declare days: DayFigures[] | null;
  declare error: string;
  /** The burn or the bucket the pointer is on: its text. */
  declare hovered: string;
  /** The range what is shown was read for: until another range's read answers, it says so. */
  private shownFor: Range | null = null;
  /** The range last read; another one is read as it comes. */
  private fetchedFor: Range | null = null;
  /** Each read's number: an answer for a range no longer shown is dropped. */
  private asking = 0;
  /** Whether the range is drawn day by day, worked out once a minute: the tab draws again at
   * every state Home Assistant sends. */
  private known = { key: "", several: false };
  private timer: number | undefined;
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.range = DEFAULT_RANGE;
    this.answer = null;
    this.days = null;
    this.error = "";
    this.hovered = "";
  }

  connectedCallback(): void {
    super.connectedCallback();
    // A window that ends now is read again as the monitor analyses; one in the past stays.
    this.timer = window.setInterval(() => {
      if (windowOf(this.range, Date.now(), homeZone(this.hass)).live) void this.fetchBurns();
    }, REFRESH_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearInterval(this.timer);
  }

  protected updated(): void {
    if (this.hass && !(this.fetchedFor && sameRange(this.fetchedFor, this.range))) {
      this.fetchedFor = this.range;
      void this.fetchBurns();
    }
  }

  /** What the range shows: over several days, the day summaries the plugin kept and, for today,
   * the burns so far, with the whole range's burns for its tiles; else the burns of the window —
   * the monitor's own analysis for the last 24 h, as the sensors show it. */
  async fetchBurns(): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    const range = this.range;
    const zone = homeZone(hass);
    const now = Date.now();
    const window = windowOf(range, now, zone);
    const asked = ++this.asking;
    try {
      if (byDays(range, window, zone)) {
        const days = daysIn(window, zone);
        const today = dateKey(now, zone);
        const last = days[days.length - 1];
        const [stored, todays, whole] = await Promise.all([
          // An hour's margin before the first day's midnight; the days are matched by date.
          hass.callWS<DaysAnswer>({ type: "vtherm_smart_boiler/days", since: startOfDay(window.start, zone) / 1000 - 3600 }),
          last?.date === today
            ? hass.callWS<BurnsAnswer>({ type: "vtherm_smart_boiler/burns", start: last.start / 1000, end: last.end / 1000 })
            : Promise.resolve(null),
          // The tiles of the whole range: the bars are shown without them where it cannot be read.
          hass
            .callWS<BurnsAnswer>({ type: "vtherm_smart_boiler/burns", start: window.start / 1000, end: window.end / 1000 })
            .catch((err: unknown) => {
              if (connectionDropped(err)) throw err;
              return null;
            }),
        ]);
        if (asked !== this.asking) return;
        this.days = dayFigures(days, listIn(stored, "days"), todays, today, zone);
        this.answer = whole;
      } else {
        const fields = burnsFields(range, window);
        // Today at its very first moment: an empty window holds no burns, and is not asked for.
        const answer =
          fields === null
            ? { at: now / 1000, start: window.start / 1000, end: window.end / 1000, burns: [] }
            : await hass.callWS<BurnsAnswer>({ type: "vtherm_smart_boiler/burns", ...fields });
        if (asked !== this.asking) return;
        listIn(answer, "burns"); // I19.10: drawn only whole
        this.answer = answer;
        this.days = null;
      }
      this.shownFor = range;
      this.error = "";
      this.retry.done("burns");
    } catch (err) {
      if (asked !== this.asking) return;
      // A dropped connection: the tab keeps what it shows and reads again once it is back.
      if (this.retry.dropped(err, "burns", () => this.fetchBurns())) return;
      this.shownFor = range;
      // A range the plugin refuses is told in its own words (errors.ts).
      this.error = this.t("burner.error", { message: errorText(err, this.hass?.language) });
    }
  }

  /** A day picked on the bars: the range becomes that day, here and on the Overview. */
  pickDay(date: string): void {
    this.dispatchEvent(rangeEvent(dayRange(date)));
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  /** The tiles: for the last 24 h from the sensors; for another window from the plugin's
   * answer, each worked out as its sensor works it out — none while that answer is read. */
  private tileValues(answer: BurnsAnswer | null): Tile[] {
    const hass = this.hass as HomeAssistant;
    const installation = this.installation as Installation;
    const ownWindow = !sameRange(this.range, DEFAULT_RANGE);
    return METRICS.flatMap(([key]) => {
      const entity = hass.states[installation.entities[key] ?? ""];
      if (!ownWindow) {
        if (!entity) return [];
        const under = key === "short_burn_share" ? veryShortShare(entity) : null;
        return [{ key, value: numberOf(entity.state), unit: entity.attributes.unit_of_measurement, under }];
      }
      const metric = answer?.metrics?.[key];
      if (!metric || !installation.entities[key]) return [];
      const share = metric.attributes?.under_3_min;
      const under = key === "short_burn_share" && typeof share === "number" ? share : null;
      return [{ key, value: metric.value, unit: metric.unit, under }];
    });
  }

  private tiles(answer: BurnsAnswer | null) {
    const installation = this.installation as Installation;
    const lang = this.language;
    // I14.13: the return below which the boiler condenses, in Home Assistant's unit; I22.9: its
    // heat source's own, from the plugin (lower for LPG and oil than natural gas's 55 °C).
    const condensingBelow = formatTemperature(condensingReturn(installation), lang, 0);
    const shortMin = formatNumber(installation.short_burn_min, lang, 0);
    const ownWindow = !sameRange(this.range, DEFAULT_RANGE);
    const digits = new Map(METRICS);
    // I31.1: the counts the tiles rest on, once the plugin has answered for the time shown.
    const basis = answer?.at != null ? tileBasis(answer, 0) : null;
    return this.tileValues(answer).map(({ key, value, unit, under }) => {
      const few = tooFewBurns(key, basis);
      const shown =
        value == null || few
          ? "—"
          : `${formatNumber(value, lang, digits.get(key) ?? 0)}${typeof unit === "string" && unit !== "/h" ? ` ${unit}` : ""}`;
      const detail =
        ownWindow && OVER_TIME.has(key)
          ? this.t("burner.heating_shown")
          : this.t(`burner.${key}_detail`, { value: shortMin, return: condensingBelow });
      return html`<div class="card tile" data-key=${key}>
        <div class="tile-label">${this.t(`burner.${key}`)}</div>
        <div class="tile-value">${shown}</div>
        <div class="muted small">${detail}</div>
        ${few
          ? html`<div class="muted small few">
              ${this.t("burner.too_few_burns", { count: String(basis?.complete ?? 0), least: String(FULL_BURNS_NEEDED) })}
            </div>`
          : under == null
            ? nothing
            : html`<div class="muted small">${this.t("burner.under_3_min", { value: formatNumber(under, lang, 0) })}</div>`}
      </div>`;
    });
  }

  /** What the tiles count (decision 2): the heating starts and the complete heating burns, and
   * the burns the timeline shows beside them — over several days, where no burn is drawn, the
   * counts alone. Nothing before an analysis. I22.8: the sentence says what each count holds —
   * the tiles heating burns only, the timeline burns of every kind, with those begun before the
   * time shown (`shown` the timeline's burns, `from` its start, s). */
  private counted(answer: BurnsAnswer | null, shown: BurnInfo[] | null, from = 0) {
    if (answer?.at == null) return nothing;
    const basis = tileBasis(answer, shown?.length ?? 0);
    const values = {
      starts: String(basis.starts),
      complete: String(basis.complete),
      shown: String(basis.shown),
      before: String(shown ? begunBefore(shown, from) : 0),
    };
    return html`<p class="muted small counted">
      ${this.t(shown == null ? "burner.counted_days" : "burner.counted", values)}
    </p>`;
  }

  private burnText(burn: BurnInfo, lang: string): string {
    return this.t("burner.burn", {
      from: clock(burn.start * 1000, lang, profileZone(this.hass)),
      to: clock(burn.end * 1000, lang, profileZone(this.hass)),
      minutes: String(minutesOf(burn)),
      kind: this.t(`burner.${burn.kind === "ch" ? "heat" : burn.kind}`),
    });
  }

  render() {
    if (!this.hass || !this.installation) return nothing;
    const heading = rangeHeading(this.range, this.language, (key, values) => this.t(key, values));
    const current = this.shownFor !== null && sameRange(this.shownFor, this.range);
    const several = this.severalDays();
    return html`
      <vtherm-smart-boiler-range .hass=${this.hass} .range=${this.range}></vtherm-smart-boiler-range>
      ${several ? this.daysPart(heading, current) : this.burnsPart(heading, current)}
    `;
  }

  private severalDays(): boolean {
    const zone = homeZone(this.hass);
    const now = Date.now();
    const key = `${JSON.stringify(this.range)}|${zone}|${Math.floor(now / 60000)}`;
    if (this.known.key !== key) this.known = { key, several: byDays(this.range, windowOf(this.range, now, zone), zone) };
    return this.known.several;
  }

  /** What a part says while its range is read, or once it could not be. */
  private state(current: boolean) {
    return html`${this.retry.waiting ? html`<p class="muted small">${this.t("panel.reconnecting")}</p>` : nothing}
    ${this.error && current
      ? html`<p class="error" role="alert">${this.error}</p>`
      : !current
        ? html`<p class="muted">${this.t("burner.loading")}</p>`
        : nothing}`;
  }

  /** One day or less: the tiles, the burns on a timeline, and how long they lasted. */
  private burnsPart(heading: string, current: boolean) {
    const installation = this.installation as Installation;
    const lang = this.language;
    const answer = current && !this.error ? this.answer : null;
    const own = answer?.start != null && answer.end != null;
    const to = own ? (answer.end as number) : Date.now() / 1000;
    const from = own ? (answer.start as number) : to - DAY_S;
    const span = Math.max(1, to - from);
    const burns = answer ? recentBurns(answer.burns, to, to - from) : [];
    const buckets = histogram(burns, installation.short_burn_min);
    const most = Math.max(4, ...buckets.map((b) => b.count));
    const shortCount = buckets.filter((b) => b.short).reduce((n, b) => n + b.count, 0);
    // The window the burns were found in: the plugin's own for a window it worked out, else the
    // monitor's last day, up to its analysis.
    const found: [number, number] = own ? [from, to] : [(answer?.at ?? to) - DAY_S, answer?.at ?? to];
    const cut = cutCauses(burns, ...found);
    const cutParts = [
      ...(cut.window ? [this.t("burner.cut_by_window", { count: String(cut.window) })] : []),
      ...(cut.gap ? [this.t("burner.cut_by_gap", { count: String(cut.gap) })] : []),
    ];
    const shareOf = (t: number) => ((Math.min(Math.max(t, from), to) - from) / span) * 100;
    const share = (t: number) => `${shareOf(t).toFixed(3)}%`;
    const count = (kind: string) => String(burns.filter((b) => b.kind === kind).length);
    const label = (from: number, to: number) =>
      to === Number.POSITIVE_INFINITY ? `${formatNumber(from, lang, 0)}+` : `${formatNumber(from, lang, 0)}–${formatNumber(to, lang, 0)}`;
    const ticks = axisTicks(from * 1000, to * 1000, this.offsetWidth < 560, lang, profileZone(this.hass));
    const tiles = this.tiles(answer);
    return html`
      ${tiles.length ? html`<section class="tiles">${tiles}</section>${this.counted(answer, burns, from)}` : nothing}
      <section class="card">
        <div class="head">
          <div>
            <h3>${this.t("burner.timeline")}</h3>
            <div class="muted small">${heading}</div>
          </div>
          <div class="legend">
            <span><i class="box ch"></i>${this.t("burner.heat")}</span>
            <span><i class="box dhw"></i>${this.t("burner.dhw")}</span>
            <span><i class="box unknown"></i>${this.t("burner.unknown")}</span>
          </div>
        </div>
        ${this.state(current)}
        ${!answer
          ? nothing
          : answer.at == null
            ? html`<p class="muted">${this.t("burner.no_analysis")}</p>`
            : html`
                <div
                  class="strip"
                  role="img"
                  aria-label=${this.t("burner.summary", {
                    range: heading, count: String(burns.length), heat: count("ch"), dhw: count("dhw"), unknown: count("unknown"),
                  })}
                >
                  ${ticks.map((tick) => html`<span class="hour" style="left: ${share(tick.t / 1000)}"></span>`)}
                  ${burns.map(
                    (burn) => html`<span
                      class="burn ${burn.kind}"
                      style=${barStyle(burn.start, burn.end, from, to, BAR_MIN_PX)}
                      @mouseenter=${() => (this.hovered = this.burnText(burn, lang))}
                      @mouseleave=${() => (this.hovered = "")}
                    ></span>`,
                  )}
                </div>
                <div class="xaxis" aria-hidden="true">
                  ${ticks.map((tick) => html`<span style=${tickStyle(shareOf(tick.t / 1000))}>${tick.label}</span>`)}
                </div>
                <p class="muted small hover" aria-live="polite">
                  ${this.hovered ||
                  (!burns.length
                    ? this.t("burner.none")
                    : answer.metrics
                      ? this.t("burner.worked_out", { time: clock(answer.at * 1000, lang, profileZone(this.hass)) })
                      : this.t("burner.as_of", { time: clock(answer.at * 1000, lang, profileZone(this.hass)) }))}
                </p>
              `}
      </section>
      ${answer?.at != null
        ? html`<section class="card">
            <div class="head">
              <h3>${this.t("burner.lengths")}</h3>
              ${shortCount
                ? html`<span class="chip warn">${this.t("burner.short", {
                    count: String(shortCount),
                    value: formatNumber(installation.short_burn_min, lang, 0),
                  })}</span>`
                : nothing}
            </div>
            <p class="muted small">${this.t("burner.lengths_hint")}</p>
            ${cutParts.length
              ? html`<p class="muted small" data-cut>${this.t("burner.cut_left_out", { parts: cutParts.join("; ") })}</p>`
              : nothing}
            <div class="bars" role="img" aria-label=${buckets.map((b) => this.t("burner.count", { label: label(b.from, b.to), count: String(b.count) })).join("; ")}>
              ${buckets.map(
                (b) => html`<div class="bar-cell">
                  <span class="bar-count">${b.count || ""}</span>
                  <span class="bar ${b.short ? "short" : ""}" style="height: ${((b.count / most) * 100).toFixed(1)}%"></span>
                </div>`,
              )}
            </div>
            <div class="bar-labels" aria-hidden="true">
              ${buckets.map((b) => html`<span>${label(b.from, b.to)}</span>`)}
            </div>
            <div class="muted small center">${this.t("burner.minutes")}</div>
          </section>`
        : nothing}
    `;
  }

  /** Several days: the tiles of the whole range, then each day's starts, short burns and mean burn
   * as bars; a day picked opens its burns. */
  private daysPart(heading: string, current: boolean) {
    const figures = current && !this.error ? this.days : null;
    const answer = current && !this.error ? this.answer : null;
    const tiles = this.tiles(answer);
    return html`${tiles.length ? html`<section class="tiles">${tiles}</section>${this.counted(answer, null)}` : nothing}<section class="card">
      <div class="head">
        <div>
          <h3>${this.t("burner.by_day")}</h3>
          <div class="muted small">${heading}</div>
        </div>
      </div>
      <p class="muted small">${this.t("burner.by_day_hint")}</p>
      ${this.state(current)} ${figures ? this.dayCharts(figures) : nothing}
    </section>`;
  }

  private dayCharts(figures: DayFigures[]) {
    const lang = this.language;
    const zone = homeZone(this.hass);
    const shortMin = formatNumber((this.installation as Installation).short_burn_min, lang, 0);
    const number = (value: number | null) => (value == null ? "—" : formatNumber(value, lang, 0));
    const charts: [key: string, label: string, value: (day: DayFigures) => number | null][] = [
      ["starts", this.t("burner.day_starts"), (day) => day.starts],
      ["short", this.t("burner.day_short", { value: shortMin }), (day) => day.short],
      ["mean", this.t("burner.day_mean"), (day) => day.meanMin],
    ];
    const part = (t: number, options: Intl.DateTimeFormatOptions) => {
      try {
        return new Intl.DateTimeFormat(lang, { ...options, timeZone: zone }).format(t);
      } catch {
        return "";
      }
    };
    return html`
      ${charts.map(([key, label, value]) => {
        const most = Math.max(1, ...figures.map((day) => value(day) ?? 0));
        return html`<div class="day-chart ${key}">
          <div class="day-title">${label}</div>
          <div class="day-bars" aria-hidden="true">
            ${figures.map((day) => {
              const v = value(day);
              return html`<div class="day-cell ${day.today ? "today" : ""}" @click=${() => this.pickDay(day.date)}>
                <span class="bar-count">${number(v)}</span>
                <span class="day-bar" style="height: calc((100% - 18px) * ${v == null ? 0 : (v / most).toFixed(3)})"></span>
              </div>`;
            })}
          </div>
        </div>`;
      })}
      <div class="day-picks">
        ${figures.map((day) => {
          const name = dateText(day.date, lang);
          const words =
            day.starts == null
              ? this.t("burner.day_none", { day: name })
              : this.t("burner.day_button", {
                  day: name, starts: number(day.starts), short: number(day.short), mean: number(day.meanMin),
                });
          return html`<button class="day ${day.today ? "today" : ""}" aria-label=${words} title=${words} @click=${() => this.pickDay(day.date)}>
            <span>${part(day.start, { weekday: "short" })}</span><span class="num">${part(day.start, { day: "numeric" })}</span>
          </button>`;
        })}
      </div>
      ${figures.some((day) => day.starts == null && !day.today)
        ? html`<p class="muted small">${this.t("burner.day_missing")}</p>`
        : nothing}
    `;
  }

  static styles = css`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      --sb-ch: #2a78d6;
      --sb-dhw: #eb6834;
      --sb-unknown: #9c9a93;
      --sb-warn: #fab219;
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
    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
    }
    .counted {
      margin: -8px 0 0; /* under the tiles it speaks of */
    }
    .tile {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .tile-label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .tile-value {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px 16px;
      margin-bottom: 10px;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .center {
      text-align: center;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 6px 14px;
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .box {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 3px;
    }
    .ch {
      background: var(--sb-ch);
    }
    .dhw {
      background: var(--sb-dhw);
    }
    .unknown {
      background: var(--sb-unknown);
    }
    .strip {
      position: relative;
      height: 56px;
      border-radius: 6px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .hour {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 1px;
      background: var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .burn {
      position: absolute;
      top: 6px;
      bottom: 6px;
      border-radius: 3px;
      min-width: ${BAR_MIN_PX}px;
    }
    .burn:hover {
      outline: 2px solid var(--primary-text-color);
      outline-offset: 1px;
    }
    .xaxis {
      position: relative;
      height: 16px;
      margin-top: 6px;
    }
    .xaxis span {
      position: absolute;
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .hover {
      min-height: 16px;
      margin: 8px 0 0;
    }
    .chip {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
    }
    .chip.warn {
      background: rgba(250, 178, 25, 0.18);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--sb-warn);
    }
    .bars {
      position: relative;
      height: 180px;
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 10px;
      border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
      margin-top: 12px;
    }
    .bar-cell {
      position: relative;
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      align-items: stretch;
    }
    .bar {
      display: block;
      border-radius: 4px 4px 0 0;
      background: var(--sb-ch);
      min-height: 0;
    }
    .bar.short {
      background: var(--sb-warn);
    }
    .bar-count {
      text-align: center;
      font-size: 12px;
      font-weight: 600;
      margin-bottom: 2px;
      font-variant-numeric: tabular-nums;
    }
    .bar-labels {
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 10px;
      font-size: 11px;
      color: var(--secondary-text-color);
      text-align: center;
      margin-top: 6px;
    }
    .day-chart {
      margin-top: 12px;
    }
    .day-title {
      font-size: 12px;
      font-weight: 600;
      color: var(--secondary-text-color);
      margin-bottom: 4px;
    }
    .day-bars,
    .day-picks {
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 6px;
    }
    .day-bars {
      height: 96px;
      border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
    }
    .day-cell {
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      align-items: stretch;
      min-width: 0;
      cursor: pointer;
    }
    .day-bar {
      display: block;
      border-radius: 4px 4px 0 0;
      background: var(--sb-ch);
    }
    .short .day-bar {
      background: var(--sb-warn);
    }
    /* Today, so far: the bars fainter. */
    .day-cell.today .day-bar {
      opacity: 0.55;
    }
    .day-cell .bar-count {
      font-size: 11px;
      height: 16px;
      line-height: 16px;
      margin-bottom: 2px;
      overflow: hidden;
    }
    .day-picks {
      margin-top: 8px;
    }
    button.day {
      appearance: none;
      border: 0;
      border-radius: 8px;
      min-width: 0;
      min-height: 40px;
      padding: 4px 0;
      font: inherit;
      font-size: 11px;
      line-height: 1.2;
      display: flex;
      flex-direction: column;
      align-items: center;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
      cursor: pointer;
    }
    button.day .num {
      font-size: 13px;
      font-weight: 600;
    }
    button.day.today {
      box-shadow: inset 0 0 0 1px var(--primary-color);
    }
    button.day:hover {
      background: color-mix(in srgb, var(--primary-color) 18%, transparent);
    }
    button.day:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
  `;
}

if (!customElements.get(BURNER_TAG)) {
  customElements.define(BURNER_TAG, SmartBoilerBurner);
}
