// The burner's modulation (plan-i14-first-configuration.md, the owner's request of 2026-11-29): the value now — or
// the burner off —, the day's highest and its mean while burning, and the last 24 h on a 0–100 %
// chart with the highest point marked. It reads the history the overview holds for the 24 h card,
// and follows the moment its scrubber picks: a mark at that time with the value then. I18.3: the
// chart, the highest and the mean are those of the page's time range — the last 24 h on a card.
// A range in the past has no "now": its big number is the range's mean while burning, named so,
// and the mean is not repeated beside it (the owner, 2026-12-05).
import { LitElement, css, html, nothing, svg } from "lit";
import { formatNumber } from "./format";
import { localize } from "./localize";
import {
  PERCENT_TICKS,
  modulationAt,
  modulationDay,
  modulationNow,
  modulationPaths,
  shareOf,
} from "./modulation";
import { profileZone, userLocale } from "./time";
import { axisTicks, momentLabel, tickStyle, type History } from "./timeline";
import type { HomeAssistant, Installation } from "./types";

export const MODULATION_TAG = "vtherm-smart-boiler-modulation";

const W = 1000;
const H = 140;

export class SmartBoilerModulation extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    history: { attribute: false },
    from: { type: Number },
    to: { type: Number },
    at: { attribute: false },
    status: { attribute: false },
    heading: { attribute: false },
    live: { attribute: false },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  declare history: History | null;
  declare from: number;
  declare to: number;
  /** The moment the 24 h card picks: `null` for now. */
  declare at: number | null;
  /** "loading", "reconnecting" (the connection dropped before the day was read), "ready", or an
   * error's text. */
  declare status: string;
  /** I18.3: what the range is called, as the hint says it. */
  declare heading: string;
  /** I18.3: whether the window ends now; a window in the past shows its mean as the big number. */
  declare live: boolean;

  constructor() {
    super();
    this.history = null;
    this.from = 0;
    this.to = 0;
    this.at = null;
    this.status = "loading";
    this.heading = "";
    this.live = true;
  }

  private get range(): string {
    return this.heading || this.t("range.heading.last_24h");
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  private percent(value: number | null): string {
    return value == null ? "—" : `${formatNumber(value, this.language, 0)} %`;
  }

  render() {
    const hass = this.hass;
    const installation = this.installation;
    if (!hass || !installation) return nothing;
    const now = modulationNow(installation, hass.states);
    if (now.kind === "not_mapped") {
      return html`<section class="card">
        <h3>${this.t("modulation.title")}</h3>
        <p class="muted">${this.t("modulation.not_mapped")}</p>
      </section>`;
    }
    const ready = this.status === "ready" && this.to > this.from;
    const day = ready ? modulationDay(installation, this.history ?? {}, this.from, this.to) : null;
    const past = !this.live;
    const big = past
      ? html`<span class="label">${this.t("modulation.mean")}</span>
          <span class="big">${this.percent(day?.mean ?? null)}</span>`
      : now.kind === "off"
        ? html`<span class="big off">${this.t("modulation.off")}</span>`
        : html`<span class="big">${this.percent(now.kind === "value" ? now.value : null)}</span>`;
    return html`<section class="card">
      <h3>${this.t("modulation.title")}</h3>
      <div class="muted small">
        ${this.t(day && !day.byFlame ? "modulation.hint_no_flame" : "modulation.hint", { range: this.range })}
      </div>
      <div class="figures">
        <div class="now ${past ? "past" : ""}">${big}</div>
        <dl>
          <div>
            <dt>${this.t("modulation.highest")}</dt>
            <dd>${this.percent(day?.highest?.value ?? null)}</dd>
          </div>
          ${past
            ? nothing
            : html`<div>
                <dt>${this.t("modulation.mean")}</dt>
                <dd>${this.percent(day?.mean ?? null)}</dd>
              </div>`}
        </dl>
      </div>
      ${this.status === "loading"
        ? html`<p class="muted">${this.t("modulation.loading")}</p>`
        : this.status === "reconnecting"
          ? html`<p class="muted">${this.t("panel.reconnecting")}</p>`
        : this.status !== "ready"
          ? html`<p class="error" role="alert">${this.t("modulation.error", { message: this.status })}</p>`
          : day && this.history?.[installation.signals.modulation]?.length
            ? this.chart(day) // a day the burner never burned draws an empty chart: that is what happened
            : html`<p class="muted">${this.t("modulation.no_history")}</p>`}
    </section>`;
  }

  private chart(day: ReturnType<typeof modulationDay>) {
    const { from, to } = this;
    const lang = this.language;
    const zone = profileZone(this.hass);
    const { line, area } = modulationPaths(day.series, from, to, W, H);
    const grid = PERCENT_TICKS.map((v) => `M0 ${(((100 - v) / 100) * H).toFixed(1)}H${W}`).join("");
    const share = (t: number) => `${shareOf(t, from, to).toFixed(3)}%`;
    const height = (value: number) => `${(100 - Math.min(100, Math.max(0, value))).toFixed(2)}%`;
    // A mark's words stay inside the chart: from its left edge, to its right edge, or centred.
    const side = (t: number) => {
      const s = shareOf(t, from, to);
      return s < 8 ? "start" : s > 92 ? "end" : "";
    };
    const highest = day.highest;
    const moment = this.at == null ? null : modulationAt(day, this.at);
    return html`
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${PERCENT_TICKS.map((v) => html`<span style="top: ${100 - v}%">${v} %</span>`)}
        </div>
        <div class="plot-wrap">
          <div
            class="plot"
            role="img"
            aria-label=${this.t("modulation.aria", {
              range: this.range,
              highest: this.percent(highest?.value ?? null),
              mean: this.percent(day.mean),
            })}
          >
            <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
              ${svg`
                <path class="grid" d=${grid}></path>
                <path class="area" d=${area}></path>
                <path class="line" d=${line}></path>
              `}
            </svg>
            ${highest
              ? html`<span class="dot" style="left: ${share(highest.t)}; top: ${height(highest.value)}"></span>
                  <span
                    class="mark ${highest.value > 80 ? (shareOf(highest.t, from, to) > 85 ? "left" : "right") : side(highest.t)}"
                    style="left: ${share(highest.t)}; top: ${height(highest.value)}"
                    >${this.percent(highest.value)}</span
                  >`
              : nothing}
            ${this.at != null && moment
              ? html`<span class="cursor" style="left: ${share(this.at)}"></span>
                  ${moment.value != null
                    ? html`<span class="dot now" style="left: ${share(this.at)}; top: ${height(moment.value)}"></span>`
                    : nothing}
                  <span class="moment ${side(this.at)}" style="left: ${share(this.at)}"
                    >${momentLabel(this.at, { from, to, live: this.live }, lang, zone)} ·
                    ${moment.value != null ? this.percent(moment.value) : moment.off ? this.t("modulation.off") : "—"}</span
                  >`
              : nothing}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${axisTicks(from, to, this.offsetWidth < 560, lang, zone).map(
              (tick) => html`<span style=${tickStyle(shareOf(tick.t, from, to))}>${tick.label}</span>`,
            )}
          </div>
        </div>
      </div>
    `;
  }

  static styles = css`
    :host {
      display: block;
      --sb-modulation: var(--state-climate-heat-color, #ff8100);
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
    /* VD3, W38: inside a widget of the VTherm Dashboard, which draws the card itself — no box of
       its own (the attribute "plain"), as the timeline's and the schematic's. */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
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
    .error {
      color: var(--error-color, #db4437);
    }
    .figures {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      justify-content: space-between;
      gap: 8px 24px;
      margin: 10px 0 0;
    }
    /* A range in the past: its mean, named above the big number. */
    .now.past {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .label {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .big {
      font-size: 34px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .big.off {
      font-size: 22px;
      color: var(--secondary-text-color);
    }
    dl {
      display: flex;
      gap: 20px;
      margin: 0;
    }
    dt {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    dd {
      margin: 2px 0 0;
      font-size: 18px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .chart {
      display: flex;
      gap: 8px;
      padding-top: 18px; /* room for the moment's chip above the chart */
    }
    .yaxis {
      position: relative;
      width: 38px;
      flex: none;
      height: 140px;
    }
    .yaxis span {
      position: absolute;
      right: 0;
      transform: translateY(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .plot-wrap {
      flex: 1;
      min-width: 0;
    }
    .plot {
      position: relative;
      height: 140px;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .grid,
    .line {
      fill: none;
      vector-effect: non-scaling-stroke;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
      stroke-dasharray: 4 4;
    }
    .line {
      stroke: var(--sb-modulation);
      stroke-width: 2px;
      stroke-linejoin: round;
    }
    .area {
      fill: color-mix(in srgb, var(--sb-modulation) 16%, transparent);
      stroke: none;
    }
    .dot {
      position: absolute;
      width: 9px;
      height: 9px;
      border-radius: 50%;
      transform: translate(-50%, -50%);
      background: var(--sb-modulation);
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
      pointer-events: none;
    }
    .dot.now {
      background: var(--primary-text-color);
    }
    .mark,
    .moment {
      position: absolute;
      font-size: 11px;
      font-weight: 600;
      white-space: nowrap;
      pointer-events: none;
      font-variant-numeric: tabular-nums;
    }
    /* The highest value just above its point — nothing of the line is higher —, or beside it near
       the top, always inside the chart. */
    .mark {
      transform: translate(-50%, calc(-100% - 6px));
      color: var(--primary-text-color);
      background: var(--card-background-color, #fff);
      padding: 0 3px;
      border-radius: 4px;
    }
    .mark.start {
      transform: translate(-4px, calc(-100% - 6px));
    }
    .mark.end {
      transform: translate(calc(-100% + 4px), calc(-100% - 6px));
    }
    .mark.right {
      transform: translate(7px, -50%);
    }
    .mark.left {
      transform: translate(calc(-100% - 7px), -50%);
    }
    /* The moment the 24 h card picks: its line, and its time and value in a chip at the top. */
    .cursor {
      position: absolute;
      top: -4px;
      bottom: -4px;
      width: 2px;
      margin-left: -1px;
      background: var(--primary-text-color);
      border-radius: 1px;
      pointer-events: none;
    }
    .moment {
      top: -2px;
      transform: translate(-50%, -100%);
      padding: 1px 6px;
      border-radius: 6px;
      background: var(--primary-text-color);
      color: var(--card-background-color, #fff);
    }
    .moment.start {
      transform: translate(0, -100%);
    }
    .moment.end {
      transform: translate(-100%, -100%);
    }
    .xaxis {
      position: relative;
      height: 16px;
      margin-top: 4px;
    }
    .xaxis span {
      position: absolute;
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
  `;
}

if (!customElements.get(MODULATION_TAG)) {
  customElements.define(MODULATION_TAG, SmartBoilerModulation);
}
