// The Analyses tab (docs/en/development/plans/plan-w63-analyses-tab.md), in three sub-tabs, each kept
// mounted: the burner's starts of the last 28 days, day by day and hour by hour
// (analyses-starts.ts); the energy signature — each day's heating gas against its mean outdoor
// temperature, the days without control and those under control apart, each with the line the
// plugin fitted, its result said first —, both from vtherm_smart_boiler/days; and how often the
// boiler's interface restarted, with the boiler's failed ignitions and flame losses
// (gateway-health.ts), which reads its own answer. The VTherm Dashboard shows each sub-tab as a page
// of its menu (`only`): that part alone, without the row of sub-tabs.
import { LitElement, css, html, nothing, svg, type TemplateResult } from "lit";
import {
  GROUPS,
  axisTicks,
  drawnSignature,
  emptySignature,
  leftOut,
  niceAxis,
  signatureRanges,
  tickDigits,
  verdictOf,
  type DaysAnswer,
  type Group,
  type Signature,
  type SignatureDay,
  type Verdict,
} from "./analyses";
import { SECTIONS, sectionChoice, sectionOf, type Section } from "./analyses-sections";
import { startsCard, startsData, startsStyles, type Picked, type StartsData } from "./analyses-starts";
import { errorText, listIn } from "./errors";
import { formatNumber, formatTemperature } from "./format";
import "./gateway-health";
import { LANGUAGES, localize, textsFor } from "./localize";
import { Reconnect } from "./reconnect";
import { dateKey, homeZone, userLocale, zonesDiffer } from "./time";
import { shortDayLabel } from "./timeline";
import type { HomeAssistant, Installation } from "./types";
import { differenceFromShown, differenceToShown, temperatureUnit, toShown } from "./units";

export const ANALYSES_TAG = "vtherm-smart-boiler-analyses";

const REFRESH_MS = 30 * 60000; // a new day is summarised once a day; the fits follow it
const H = 300; // the signature's height, px
const PAD = { left: 44, right: 20, top: 12, bottom: 30 };
/** What a line needs, for an answer that does not say (core.building's own rules). */
const NEED_DAYS = 7;
const NEED_SPREAD_K = 8;

export class SmartBoilerAnalyses extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    only: { attribute: false },
    answer: { state: true },
    error: { state: true },
    width: { state: true },
    section: { state: true },
    pointedDay: { state: true },
    heldDay: { state: true },
    pointedHour: { state: true },
    heldHour: { state: true },
    stopDay: { state: true },
    stopHour: { state: true },
    pointedDot: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** The one sub-tab drawn, without the row of them; `null` for all three behind the row. */
  declare only: Section | null;
  declare answer: DaysAnswer | null;
  declare error: string;
  /** The signature's drawing width, px, as its card lays it out. */
  declare width: number;
  /** The sub-tab shown. */
  declare section: Section;
  /** The day ("YYYY-MM-DD") and the clock hour of the starts pointed at, and those held. */
  declare pointedDay: string | null;
  declare heldDay: string | null;
  declare pointedHour: number | null;
  declare heldHour: number | null;
  /** The day and the hour last focused or clicked: where Tab enters each chart. */
  declare stopDay: string | null;
  declare stopHour: number | null;
  /** The signature's day pointed at: its start, s. */
  declare pointedDot: number | null;
  private timer: number | undefined;
  private readonly retry = new Reconnect(this, () => this.hass?.connection);
  /** The read going on, and when the last good one ended, ms. */
  private reading?: Promise<void>;
  private readAt: number | null = null;
  private resize?: ResizeObserver;
  /** The drawing's box the observer watches. */
  private watched: Element | null = null;
  /** The starts as last worked out, and from what. */
  private starts?: { answer: DaysAnswer; zone: string | undefined; today: string; data: StartsData };
  private readonly days: Picked<string>;
  private readonly hours: Picked<number>;

  constructor() {
    super();
    this.only = null;
    this.answer = null;
    this.error = "";
    this.width = 640;
    this.section = sectionOf(sectionChoice.section);
    this.pointedDay = null;
    this.heldDay = null;
    this.pointedHour = null;
    this.heldHour = null;
    this.stopDay = null;
    this.stopHour = null;
    this.pointedDot = null;
    const view = this;
    this.days = {
      finger: null,
      get pointed() {
        return view.pointedDay;
      },
      set pointed(date) {
        view.pointedDay = date;
      },
      get held() {
        return view.heldDay;
      },
      set held(date) {
        view.heldDay = date;
      },
      get stop() {
        return view.stopDay;
      },
      set stop(date) {
        view.stopDay = date;
      },
    };
    this.hours = {
      finger: null,
      get pointed() {
        return view.pointedHour;
      },
      set pointed(hour) {
        view.pointedHour = hour;
      },
      get held() {
        return view.heldHour;
      },
      set held(hour) {
        view.heldHour = hour;
      },
      get stop() {
        return view.stopHour;
      },
      set stop(hour) {
        view.stopHour = hour;
      },
    };
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => void this.fetchDays(), REFRESH_MS);
    if (!this.hasUpdated) return; // the first mount: `firstUpdated` reads
    this.requestUpdate(); // put back in the page: its drawing is watched again
    if (this.outdated()) void this.fetchDays();
  }

  /** Whether the days shown may lack some that passed meanwhile: the last read failed or is old,
   * or was made on another day of Home Assistant's. */
  private outdated(): boolean {
    const [read, now, zone] = [this.readAt, Date.now(), homeZone(this.hass)];
    return read === null || this.error !== "" || now - read >= REFRESH_MS || dateKey(read, zone) !== dateKey(now, zone);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearInterval(this.timer);
    this.watch(null);
  }

  protected firstUpdated(): void {
    void this.fetchDays();
  }

  protected willUpdate(): void {
    this.toggleAttribute("dark", this.hass?.themes?.darkMode === true);
    if (!this.answer) return;
    // A day no longer among the days drawn is let go.
    const { slots } = this.startsOf(this.answer);
    const gone = (date: string | null) => date !== null && !slots.some((slot) => slot.date === date);
    if (gone(this.heldDay)) this.heldDay = null;
    if (gone(this.pointedDay)) this.pointedDay = null;
  }

  protected updated(): void {
    this.watch(this.isConnected ? this.renderRoot.querySelector(".plot") : null);
  }

  /** The width follows the drawing in the page: another one after an error or an empty answer. A
   * hidden box tells 0, which is left out; its width comes as it is shown. */
  private watch(box: Element | null): void {
    if (box === this.watched) return;
    this.resize?.disconnect();
    this.resize = undefined;
    this.watched = box;
    if (!box) return;
    this.resize = new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      if (width > 0 && Math.abs(width - this.width) > 1) this.width = width;
    });
    this.resize.observe(box);
  }

  /** Reads the days; asked again while a read goes on, it is that one. The diagnostics alone need
   * none: their card reads its own answer. */
  private fetchDays(): Promise<void> {
    if (this.only === "diagnostics") return Promise.resolve();
    this.reading ??= this.readDays().finally(() => (this.reading = undefined));
    return this.reading;
  }

  private async readDays(): Promise<void> {
    if (!this.hass) return;
    try {
      const answer = await this.hass.callWS<DaysAnswer>({ type: "vtherm_smart_boiler/days" });
      listIn(answer, "days"); // I19.10: drawn only whole
      this.answer = answer;
      this.readAt = Date.now();
      this.error = "";
      this.retry.done("days");
    } catch (err) {
      // A dropped connection: the tab keeps what it shows and reads again once it is back.
      if (this.retry.dropped(err, "days", () => this.fetchDays())) return;
      this.error = this.t("analyses.error", { message: errorText(err, this.hass?.language) });
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  /** The language the texts come in: English where the page has none of the user's. */
  private get textLanguage(): string {
    const language = this.hass?.language;
    return language && textsFor(language) !== LANGUAGES.en ? language : "en";
  }

  private choose(section: Section): void {
    this.section = section;
    sectionChoice.section = section;
  }

  /** A part with nothing to show yet: short lines under its title, not a card the whole width
   * holding one line (plan-u-dashboard-ui.md, U2). */
  private empty(title: string, ...texts: string[]): TemplateResult {
    return html`<p class="empty"><b>${title}</b>${texts.map((text) => html` <span class="muted">${text}</span>`)}</p>`;
  }

  // ---------------------------------------------------------------------- the burner's starts

  /** The starts of `answer`, worked out once for it and for today: a pointer's every move draws. */
  private startsOf(answer: DaysAnswer): StartsData {
    const now = Date.now();
    const zone = homeZone(this.hass);
    const today = dateKey(now, zone);
    const kept = this.starts;
    if (kept && kept.answer === answer && kept.zone === zone && kept.today === today) return kept.data;
    const data = startsData(answer.days, now, zone);
    this.starts = { answer, zone, today, data };
    return data;
  }

  private startsBox(answer: DaysAnswer): TemplateResult {
    const data = this.startsOf(answer);
    // The starts need no gas: a day shows here once its summary is kept (plan-u-dashboard-ui.md, U2).
    if (!data.slots.length) {
      return this.empty(this.t("analyses.starts"), this.t(this.installation?.signals?.flame ? "analyses.no_starts" : "analyses.empty_no_flame"));
    }
    const zone = homeZone(this.hass);
    return startsCard(
      data,
      {
        t: (key, values) => this.t(`analyses.${key}`, values),
        language: this.language,
        textLanguage: this.textLanguage,
        zone,
        zoneNote: zone && zonesDiffer(this.hass) ? this.t("analyses.hours_zone", { zone }) : null,
      },
      this.days,
      this.hours,
    );
  }

  // ---------------------------------------------------------------------- the energy signature

  private gas(value: number, unit: string): string {
    return `${formatNumber(value, this.language, value < 10 ? 2 : 1)}${unit ? ` ${unit}` : ""}`;
  }

  private dotText(day: SignatureDay, unit: string): string {
    return this.t("analyses.day", {
      date: shortDayLabel(day.start * 1000, this.language, homeZone(this.hass)),
      outdoor: formatTemperature(day.outdoor, this.language),
      gas: this.gas(day.gas, unit),
      group: this.t(day.controlled ? "analyses.control" : "analyses.observing"),
    });
  }

  /** The result in one sentence. */
  private resultText(verdict: Verdict, signature: Signature): string {
    const say = (key: string, values?: Record<string, string>) => this.t(`analyses.result_${key}`, values);
    const whole = (value: number) => formatNumber(value, this.language, 0);
    switch (verdict.kind) {
      case "less":
      case "more":
        return say(verdict.kind, { percent: whole(verdict.percent) });
      case "too_few_days":
        return say(`too_few_days_${verdict.group}`, {
          observing: whole(verdict.observing),
          control: whole(verdict.control),
          need: whole(signature.min_days ?? NEED_DAYS),
        });
      case "too_little_spread": {
        const need = differenceToShown(signature.min_spread_k ?? NEED_SPREAD_K);
        const degrees = (value: number, digits: number) => `${formatNumber(value, this.language, digits)} ${temperatureUnit()}`;
        return say(`too_little_spread_${verdict.group}`, {
          // Rounded down, so it never reads as the spread needed.
          spread: degrees(Math.floor(differenceToShown(verdict.spread) * 10) / 10, 1),
          need: degrees(need, Math.abs(need - Math.round(need)) < 1e-6 ? 0 : 1),
        });
      }
      case "not_heating":
      case "too_scattered":
        return say(`${verdict.kind}_${verdict.group}`);
      default:
        return say(verdict.kind);
    }
  }

  /** The likely range of a change that is shown, under the result. */
  private rangeText(verdict: Verdict): string | null {
    if (verdict.kind !== "less" && verdict.kind !== "more") return null;
    return this.t(`analyses.result_range_${verdict.kind}`, {
      from: formatNumber(verdict.from, this.language, 0),
      to: formatNumber(verdict.to, this.language, 0),
    });
  }

  private plot(signature: Signature, unit: string, result: string): TemplateResult {
    const width = Math.max(260, this.width);
    const { x: [c0, c1], y: [y0, y1] } = signatureRanges(signature);
    // I14.13: the outdoor axis in Home Assistant's unit; the days and lines are in °C.
    const [x0, x1] = [toShown(c0), toShown(c1)];
    const px = (x: number) => PAD.left + ((x - x0) / (x1 - x0)) * (width - PAD.left - PAD.right);
    const sx = (celsius: number) => px(toShown(celsius));
    const py = (y: number) => H - PAD.bottom - ((y - y0) / (y1 - y0)) * (H - PAD.top - PAD.bottom);
    const lines = GROUPS.flatMap((group) => {
      const line = signature[group].line;
      if (!line) return [];
      const at = (x: number) => line.intercept + line.slope * x;
      return [svg`<line class="fit ${group}" x1=${sx(line.low)} y1=${py(at(line.low))} x2=${sx(line.high)} y2=${py(at(line.high))}></line>`];
    });
    const point = (day: SignatureDay) => {
      const group = day.controlled ? "control" : "observing";
      return svg`<circle
        class="day ${group} ${day.fitted ? "" : "hollow"}"
        cx=${sx(day.outdoor)}
        cy=${py(day.gas)}
        r="4.5"
        @mouseenter=${() => (this.pointedDot = day.start)}
        @mouseleave=${() => (this.pointedDot = null)}
      ><title>${this.dotText(day, unit)}</title></circle>`;
    };
    // Each axis's ticks, written with the decimals of its step.
    const axis = (low: number, high: number, count?: number) => {
      const digits = tickDigits(niceAxis(low, high, count).step);
      return axisTicks(low, high, count).map((v) => ({ v, text: formatNumber(v, this.language, digits) }));
    };
    return html`<svg
      class="signature"
      width=${width}
      height=${H}
      viewBox="0 0 ${width} ${H}"
      role="img"
      aria-label=${this.t("analyses.signature_summary", { count: String(signature.days.length), result })}
    >
      ${axis(y0, y1).map(
        ({ v, text }) => svg`<line class="grid" x1=${PAD.left} x2=${width - PAD.right} y1=${py(v)} y2=${py(v)}></line>
          <text class="tick" x=${PAD.left - 6} y=${py(v) + 4} text-anchor="end">${text}</text>`,
      )}
      ${axis(x0, x1, width < 420 ? 4 : 6).map(
        ({ v, text }) => svg`<line class="grid" x1=${px(v)} x2=${px(v)} y1=${PAD.top} y2=${H - PAD.bottom}></line>
          <text class="tick" x=${px(v)} y=${H - PAD.bottom + 16} text-anchor=${px(v) > width - PAD.right - 20 ? "end" : "middle"}>${text} ${temperatureUnit()}</text>`,
      )}
      ${lines}
      ${signature.days.filter((d) => !d.controlled).map(point)}
      ${signature.days.filter((d) => d.controlled).map(point)}
    </svg>`;
  }

  /** What the drawing's axes show: the gas by its source — a meter whose unit is not known now is
   * still a meter. */
  private axisNote(answer: DaysAnswer, unit: string): string {
    if (unit) return this.t("analyses.y_unit", { unit });
    return this.t(answer.gas_source === "meter" ? "analyses.y_no_unit" : "analyses.y_estimated");
  }

  private slope(group: Group, signature: Signature, unit: string): TemplateResult | typeof nothing {
    const line = signature[group].line;
    if (!line) return nothing;
    // I14.13: per degree of Home Assistant's unit — per °F, five ninths of per °C.
    const gas = this.gas(-line.slope * differenceFromShown(1), unit);
    return html`<p class="slope muted small">${this.t(`analyses.slope_${group}`, { gas })}</p>`;
  }

  private signatureBox(answer: DaysAnswer, installation: Installation): TemplateResult {
    const title = this.t("analyses.signature");
    const signature = drawnSignature(answer.signature);
    const count = leftOut(answer.signature);
    const left = this.t("analyses.left_out", { count: formatNumber(count, this.language, 0) });
    if (!signature) {
      const texts = emptySignature(answer, installation).map((key) => (key === "left_out" ? left : this.t(`analyses.${key}`)));
      return this.empty(title, ...texts);
    }
    const unit = answer.gas_unit ?? "";
    const verdict = verdictOf(signature);
    const result = this.resultText(verdict, signature);
    const range = this.rangeText(verdict);
    const dot = signature.days.find((day) => day.start === this.pointedDot);
    return html`<section class="card signature-card">
      <h3>${title}</h3>
      <p class="result">${result}</p>
      ${range === null ? nothing : html`<p class="result-range muted small">${range}</p>`}
      ${count > 0 ? html`<p class="left-out muted small">${left}</p>` : nothing}
      <p class="muted small">${this.t("analyses.signature_hint")}</p>
      <div class="legend">
        <span><i class="dot observing"></i>${this.t("analyses.observing")}</span>
        <span><i class="dot control"></i>${this.t("analyses.control")}</span>
        <span><i class="dot hollow"></i>${this.t("analyses.not_fitted")}</span>
      </div>
      <div class="plot">${this.plot(signature, unit, result)}</div>
      <p class="muted small axis-note">${this.axisNote(answer, unit)}</p>
      <p class="signature-line">${dot ? this.dotText(dot, unit) : " "}</p>
      ${GROUPS.map((group) => this.slope(group, signature, unit))}
    </section>`;
  }

  // ---------------------------------------------------------------------- the sub-tabs

  /** A sub-tab drawn from the days' answer, or what stands in its place: the first read, a
   * dropped connection — above what is shown —, an error. */
  private fromDays(draw: (answer: DaysAnswer) => TemplateResult): TemplateResult {
    const waiting = this.retry.waiting;
    const shown = this.error
      ? html`<p class="error card" role="alert">${this.error}</p>`
      : this.answer
        ? draw(this.answer)
        : waiting
          ? nothing
          : html`<p class="muted small loading">${this.t("panel.loading")}</p>`;
    return html`${waiting ? html`<p class="muted small reconnecting">${this.t("panel.reconnecting")}</p>` : nothing}${shown}`;
  }

  private box(section: Section, installation: Installation): TemplateResult {
    switch (section) {
      case "burner":
        return this.fromDays((answer) => this.startsBox(answer));
      case "energy":
        return this.fromDays((answer) => this.signatureBox(answer, installation));
      case "diagnostics":
        return html`<vtherm-smart-boiler-gateway-health .hass=${this.hass} .installation=${installation}></vtherm-smart-boiler-gateway-health>`;
    }
  }

  render() {
    const installation = this.installation;
    if (!this.hass || !installation) return nothing;
    const only = this.only;
    if (only) return html`<div class="box" data-section=${only}>${this.box(only, installation)}</div>`;
    return html`<nav class="sections" aria-label=${this.t("analyses.sections.label")}>
        ${SECTIONS.map(
          (section) => html`<button
            type="button"
            class="section"
            data-section=${section}
            aria-current=${this.section === section ? "page" : "false"}
            @click=${() => this.choose(section)}
          >
            ${this.t(`analyses.sections.${section}`)}
          </button>`,
        )}
      </nav>
      ${SECTIONS.map(
        (section) => html`<div class="box" data-section=${section} ?hidden=${this.section !== section}>${this.box(section, installation)}</div>`,
      )}`;
  }

  static styles = [
    css`
      :host {
        display: flex;
        flex-direction: column;
        gap: 16px;
        container-type: inline-size;
        --sb-observing: #2a78d6;
        --sb-control: #eb6834;
        --sb-bar: #2a78d6;
        --sb-bar-earlier: #84b9f3;
        --sb-hatch: var(--divider-color, rgba(0, 0, 0, 0.12));
        --sb-no-data: repeating-linear-gradient(45deg, transparent 0 3px, var(--sb-hatch) 3px 5px);
      }
      :host([dark]) {
        --sb-observing: #5b9cf0;
        --sb-control: #f08a5d;
        --sb-bar: #5b9cf0;
        --sb-bar-earlier: #2d5f9c;
      }
      [hidden] {
        display: none !important;
      }
      /* The sub-tabs, quieter than the page's own tabs above them. */
      .sections {
        display: flex;
        gap: 4px;
        overflow-x: auto;
        white-space: nowrap;
        box-shadow: inset 0 -1px 0 var(--divider-color, rgba(0, 0, 0, 0.12));
      }
      .section {
        appearance: none;
        flex: none;
        height: 40px;
        margin: 0;
        padding: 0 10px;
        border: 0;
        border-bottom: 2px solid transparent;
        background: none;
        font: inherit;
        font-size: 14px;
        color: var(--secondary-text-color);
        cursor: pointer;
      }
      .section[aria-current="page"] {
        color: var(--primary-text-color);
        font-weight: 600;
        border-bottom-color: var(--primary-color, #03a9f4);
      }
      .section:focus-visible {
        outline: 2px solid var(--primary-color, #03a9f4);
        outline-offset: -3px;
        border-radius: 4px;
      }
      /* The browser's forced colours draw a transparent line too. */
      @media (forced-colors: active) {
        .section:not([aria-current="page"]) {
          border-bottom-color: Canvas;
        }
      }
      .box {
        display: flex;
        flex-direction: column;
        gap: 12px;
        min-width: 0;
      }
      .empty {
        margin: 0;
        font-size: 14px;
        line-height: 1.45;
      }
      .empty span {
        display: block;
        margin-top: 4px;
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
      /* The title steps back: the sentence with the result is what is read first. */
      h3 {
        margin: 0;
        font-size: 14px;
        font-weight: 500;
        color: var(--secondary-text-color);
      }
      p {
        margin: 6px 0;
      }
      .box > p {
        margin: 0;
      }
      .muted {
        color: var(--secondary-text-color);
      }
      .small {
        font-size: 12px;
        line-height: 1.45;
      }
      .error {
        color: var(--error-color, #db4437);
      }
      .legend {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 14px;
        font-size: 12px;
        font-variant-numeric: tabular-nums;
        color: var(--secondary-text-color);
      }
      .legend span {
        display: inline-flex;
        align-items: center;
        gap: 6px;
      }
      .dot {
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 50%;
      }
      .dot.observing {
        background: var(--sb-observing);
      }
      .dot.control {
        background: var(--sb-control);
      }
      .dot.hollow {
        box-shadow: inset 0 0 0 2px var(--secondary-text-color);
      }
      .result {
        margin: 6px 0 4px;
        font-size: 16px;
        font-weight: 600;
        line-height: 1.35;
      }
      .result-range,
      .left-out {
        margin: 0 0 6px;
      }
      .plot {
        width: 100%;
        overflow: hidden;
        margin-top: 10px;
      }
      svg.signature {
        display: block;
        max-width: 100%;
      }
      .grid {
        stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
        stroke-width: 1;
      }
      .tick {
        fill: var(--secondary-text-color);
        font-size: 11px;
        font-variant-numeric: tabular-nums;
      }
      .fit {
        stroke-width: 2.5;
        stroke-linecap: round;
      }
      .fit.observing {
        stroke: var(--sb-observing);
      }
      .fit.control {
        stroke: var(--sb-control);
      }
      circle.day {
        stroke: var(--card-background-color, #fff);
        stroke-width: 2;
        cursor: default;
      }
      circle.day.observing {
        fill: var(--sb-observing);
      }
      circle.day.control {
        fill: var(--sb-control);
      }
      circle.day.hollow {
        fill: var(--card-background-color, #fff);
        stroke-width: 2;
      }
      circle.day.hollow.observing {
        stroke: var(--sb-observing);
      }
      circle.day.hollow.control {
        stroke: var(--sb-control);
      }
      circle.day:hover {
        r: 6.5;
      }
      .axis-note {
        margin-top: 2px;
      }
      .signature-line {
        min-height: 1.4em;
        font-size: 13px;
        line-height: 1.4;
        font-variant-numeric: tabular-nums;
      }
      .slope {
        margin: 2px 0;
        font-variant-numeric: tabular-nums;
      }
      @container (max-width: 560px) {
        .signature-line {
          min-height: 2.8em;
        }
      }
    `,
    startsStyles,
  ];
}

if (!customElements.get(ANALYSES_TAG)) {
  customElements.define(ANALYSES_TAG, SmartBoilerAnalyses);
}
