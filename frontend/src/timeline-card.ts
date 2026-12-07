// The last 24 h card (docs/en/development/plans/plan-0.2-i10.md, I10.3d): the water the plugin
// asked, flow and return, the hot water and its setpoint (plan-0.2-i14.md, I14.20), the boiler's states one lane each — heat demand, flame, heating, hot
// water (plan-0.2-i14.md, I14.16) —, and a scrubber with play that picks the moment the whole
// overview shows. It tells the overview the moment with an `at-change` event: a time, or `null`
// for now. I18.3: it draws the window of the page's time range — the last 24 h on a card —, its
// title the range's; a window in the past has no "now" on it.
import { LitElement, css, html, nothing, svg } from "lit";
import { formatTemperature } from "./format";
import { localize } from "./localize";
import { profileZone } from "./time";
import {
  axisTicks,
  hotWaterSeries,
  momentLabel,
  rangeOf,
  requestedWater,
  shownSeries,
  stateLanes,
  stepPath,
  temperatures,
  known,
  valueAt,
  tickStyle,
  type History,
  type Series,
} from "./timeline";
import type { HomeAssistant, Installation } from "./types";

export const TIMELINE_TAG = "vtherm-smart-boiler-timeline";

const W = 1000;
const H = 170;
const STEPS = 720; // the scrubber's steps over the window: two minutes each over a day
const TICK_MS = 100;

export class SmartBoilerTimeline extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    history: { attribute: false },
    from: { type: Number },
    to: { type: Number },
    at: { attribute: false },
    status: { attribute: false },
    alone: { attribute: false },
    heading: { attribute: false },
    live: { attribute: false },
    playing: { state: true },
    speed: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  declare history: History | null;
  declare from: number;
  declare to: number;
  declare at: number | null;
  /** "loading", "reconnecting" (the connection dropped before the day was read), "ready", or an
   * error's text. */
  declare status: string;
  /** Shown on its own, as a card: the moment picked shows here only. */
  declare alone: boolean;
  /** I18.3: what the range is called — the card's title. */
  declare heading: string;
  /** I18.3: whether the window ends now; one in the past has no "now" on it. */
  declare live: boolean;
  declare playing: boolean;
  declare speed: number;
  private timer: number | undefined;

  constructor() {
    super();
    this.history = null;
    this.from = 0;
    this.to = 0;
    this.at = null;
    this.status = "loading";
    this.alone = false;
    this.heading = "";
    this.live = true;
    this.playing = false;
    this.speed = 1;
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this.stop();
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return this.hass?.locale?.language ?? this.hass?.language ?? "en";
  }

  private emit(at: number | null): void {
    this.dispatchEvent(new CustomEvent("at-change", { detail: at, bubbles: true, composed: true }));
  }

  private stepOf(at: number | null): number {
    if (at == null || this.to <= this.from) return STEPS;
    return Math.round(((at - this.from) / (this.to - this.from)) * STEPS);
  }

  /** The moment of a step; the last is now — or, in a window in the past, its end. */
  private timeOf(step: number): number | null {
    if (step >= STEPS) return this.live ? null : this.to;
    return this.from + ((this.to - this.from) * step) / STEPS;
  }

  private moment(at: number, lang: string): string {
    return momentLabel(at, { from: this.from, to: this.to, live: this.live }, lang, profileZone(this.hass));
  }

  private stop(): void {
    if (this.timer !== undefined) window.clearInterval(this.timer);
    this.timer = undefined;
    this.playing = false;
  }

  private togglePlay(): void {
    if (this.playing) {
      this.stop();
      return;
    }
    let step = this.at == null ? 0 : this.stepOf(this.at);
    this.playing = true;
    this.emit(this.timeOf(step));
    this.timer = window.setInterval(() => {
      step += this.speed;
      if (step >= STEPS) {
        this.stop();
        this.emit(this.timeOf(STEPS));
      } else {
        this.emit(this.timeOf(step));
      }
    }, TICK_MS);
  }

  render() {
    if (!this.installation || !this.hass) return nothing;
    const lang = this.language;
    const body =
      this.status === "loading"
        ? html`<p class="muted">${this.t("timeline.loading")}</p>`
        : this.status === "reconnecting"
          ? html`<p class="muted">${this.t("panel.reconnecting")}</p>`
        : this.status !== "ready"
          ? html`<p class="error" role="alert">${this.t("timeline.error", { message: this.status })}</p>`
          : this.chart(lang);
    return html`<section class="card">
      <div class="head">
        <div>
          <h3>${this.heading || this.t("range.heading.last_24h")}</h3>
          <div class="muted small">${this.t(this.alone ? "timeline.hint_alone" : "timeline.hint")}</div>
        </div>
        <div class="controls">
          <span class="time">${this.at == null ? "" : this.moment(this.at, lang)}</span>
          <button
            class="play"
            aria-label=${this.playing ? this.t("timeline.pause") : this.t("timeline.play")}
            ?disabled=${this.status !== "ready"}
            @click=${() => this.togglePlay()}
          >
            ${this.playing
              ? html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"></rect><rect x="14" y="5" width="4" height="14" rx="1"></rect></svg>`
              : html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"></path></svg>`}
          </button>
          ${[1, 4].map(
            (speed) => html`<button
              class="pill ${this.speed === speed ? "on" : ""}"
              aria-pressed=${this.speed === speed ? "true" : "false"}
              @click=${() => (this.speed = speed)}
            >
              ×${speed}
            </button>`,
          )}
          <button
            class="pill"
            @click=${() => {
              this.stop();
              this.emit(null);
            }}
          >
            ${this.t("timeline.now")}
          </button>
        </div>
      </div>
      ${body}
    </section>`;
  }

  private chart(lang: string) {
    const installation = this.installation as Installation;
    const history = this.history ?? {};
    const { from, to } = this;
    const signal = (name: string) => history[installation.signals[name] ?? ""];
    const own = (key: string) => history[installation.entities[key] ?? ""];
    // I14.13: each in °C, read in its own unit; drawn in Home Assistant's. The water asked for:
    // as the open page hears it, and before, the confirmed setpoint the recorder keeps (I15.2).
    const requested = own("control_setpoint")
      ? requestedWater(own("control_setpoint"))
      : temperatures(own("control_state"), "target");
    const flow = temperatures(signal("flow"));
    const ret = temperatures(signal("return"));
    // I14.20: the hot water beside the heating water, on the same scale.
    const { temperature: dhw, setpoint: dhwSetpoint } = hotWaterSeries(installation, history);
    if (!known(requested) && !known(flow) && !known(ret) && !known(dhw) && !signal("flame")) {
      return html`<p class="muted">${this.t("timeline.no_history")}</p>`;
    }
    const [low, high] = rangeOf([requested, flow, ret, dhw, dhwSetpoint].map(shownSeries));
    const path = (series: Series) => stepPath(shownSeries(series), from, to, low, high, W, H);
    const share = (t: number) => `${(((t - from) / (to - from)) * 100).toFixed(3)}%`;
    const width = (a: number, b: number) => `${Math.max(0.25, ((b - a) / (to - from)) * 100).toFixed(3)}%`;
    const grid: string[] = [];
    for (let v = low; v <= high; v += 10) grid.push(`M0 ${(((high - v) / (high - low)) * H).toFixed(1)}H${W}`);
    const cursor = share(this.at ?? to);
    // A window in the past: no cursor until a moment is picked, the legend at its end.
    const cursorShown = this.at != null || this.live;
    const moment = this.at ?? to;
    const last = (series: Series) => valueAt(series, moment);
    const lanes = stateLanes(installation, history, from, to, moment);
    return html`
      <div class="legend">
        ${known(requested) ? html`<span><i class="line dash"></i>${this.t("timeline.legend_requested")} ${formatTemperature(last(requested), lang)}</span>` : nothing}
        ${known(flow) ? html`<span><i class="line flow"></i>${this.t("timeline.legend_flow")} ${formatTemperature(last(flow), lang)}</span>` : nothing}
        ${known(ret) ? html`<span><i class="line ret"></i>${this.t("timeline.legend_return")} ${formatTemperature(last(ret), lang)}</span>` : nothing}
        ${known(dhw) ? html`<span><i class="line dhw"></i>${this.t("timeline.legend_dhw")} ${formatTemperature(last(dhw), lang)}</span>` : nothing}
        ${known(dhwSetpoint) ? html`<span><i class="line dhw dash"></i>${this.t("timeline.legend_dhw_setpoint")} ${formatTemperature(last(dhwSetpoint), lang)}</span>` : nothing}
      </div>
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${Array.from({ length: (high - low) / 10 + 1 }, (_, i) => low + i * 10).map(
            (v) => html`<span style="top: ${(((high - v) / (high - low)) * 100).toFixed(2)}%">${v}</span>`,
          )}
        </div>
        <div class="plot-wrap">
          <div class="plot" role="img" aria-label=${this.heading || this.t("range.heading.last_24h")}>
            <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
              ${svg`
                <path class="grid" d=${grid.join("")}></path>
                <path class="dhw-setpoint" d=${path(dhwSetpoint)}></path>
                <path class="dhw" d=${path(dhw)}></path>
                <path class="ret" d=${path(ret)}></path>
                <path class="flow" d=${path(flow)}></path>
                <path class="requested" d=${path(requested)}></path>
              `}
            </svg>
            ${cursorShown ? html`<span class="cursor" style="left: ${cursor}"></span>` : nothing}
          </div>
          ${lanes.map((lane) => {
            const name = this.t(`timeline.lane_${lane.key}`);
            const state = lane.on == null ? "—" : this.t(lane.on ? "timeline.lane_on" : "timeline.lane_off");
            return html`<div class="lane ${lane.key}">
              <div class="lane-name" aria-hidden="true">
                <span>${name}</span><span class="lane-now ${lane.on ? "on" : ""}">${state}</span>
              </div>
              <div class="strip" role="img" aria-label=${`${name}: ${state}`}>
                ${lane.stretches.map(
                  ([a, b]) => html`<span class="burn" style="left: ${share(a)}; width: ${width(a, b)}"></span>`,
                )}
                ${cursorShown ? html`<span class="cursor" style="left: ${cursor}"></span>` : nothing}
              </div>
            </div>`;
          })}
          <input
            class="scrub"
            type="range"
            min="0"
            max=${STEPS}
            step="1"
            .value=${String(this.stepOf(this.at))}
            aria-label=${this.t("timeline.slider")}
            aria-valuetext=${this.at == null ? this.t("timeline.now") : this.moment(this.at, lang)}
            @input=${(e: Event) => {
              this.stop();
              this.emit(this.timeOf(Number((e.target as HTMLInputElement).value)));
            }}
          />
          <div class="xaxis" aria-hidden="true">
            ${axisTicks(from, to, this.offsetWidth < 560, lang, profileZone(this.hass)).map(
              (tick) => html`<span style=${tickStyle(((tick.t - from) / (to - from)) * 100)}>${tick.label}</span>`,
            )}
          </div>
        </div>
      </div>
    `;
  }

  static styles = css`
    :host {
      display: block;
      --sb-requested: #2a78d6;
      --sb-flow: #eb6834;
      --sb-return: #1baf7a;
      --sb-demand: #7f56d9;
      --sb-flame: #e34948;
      --sb-dhw: #c2449f; /* I14.20: hot water, its line, setpoint and lane */
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
    }
    /* VD3: inside a widget of the VTherm Dashboard, which draws the card itself — no box of its
       own (the attribute "plain"). */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px 16px;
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
    .error {
      color: var(--error-color, #db4437);
    }
    .controls {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .time {
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      min-width: 48px;
      text-align: right;
    }
    .play {
      appearance: none;
      border: 0;
      width: 44px;
      height: 44px;
      border-radius: 50%;
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
    }
    .play:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    .play svg {
      width: 20px;
      height: 20px;
      fill: currentColor;
    }
    .pill {
      appearance: none;
      border: 0;
      font: inherit;
      font-size: 13px;
      font-weight: 600;
      min-height: 36px;
      padding: 0 12px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
      cursor: pointer;
    }
    .pill.on {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 6px 16px;
      font-size: 12px;
      color: var(--secondary-text-color);
      margin-bottom: 8px;
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .line {
      display: inline-block;
      width: 14px;
      border-top: 2px solid;
    }
    .line.dash {
      border-top-style: dashed;
      border-color: var(--sb-requested);
    }
    .line.flow {
      border-color: var(--sb-flow);
    }
    .line.ret {
      border-color: var(--sb-return);
    }
    .line.dhw {
      border-color: var(--sb-dhw);
    }
    .lane.demand {
      --sb-lane: var(--sb-demand);
    }
    .lane.flame {
      --sb-lane: var(--sb-flame);
    }
    .lane.ch {
      --sb-lane: var(--sb-requested);
    }
    .lane.dhw {
      --sb-lane: var(--sb-dhw);
    }
    .chart {
      display: flex;
      gap: 8px;
    }
    .yaxis {
      position: relative;
      width: 26px;
      flex: none;
      height: 170px;
    }
    .yaxis span {
      position: absolute;
      right: 0;
      transform: translateY(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
    }
    .plot-wrap {
      flex: 1;
      min-width: 0;
    }
    .plot {
      position: relative;
      height: 170px;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .grid,
    .requested,
    .flow,
    .ret,
    .dhw,
    .dhw-setpoint {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
    }
    .requested {
      stroke: var(--sb-requested);
      stroke-width: 2px;
      stroke-dasharray: 6 4;
    }
    .flow {
      stroke: var(--sb-flow);
      stroke-width: 2px;
    }
    .ret {
      stroke: var(--sb-return);
      stroke-width: 2px;
    }
    .dhw {
      stroke: var(--sb-dhw);
      stroke-width: 2px;
    }
    .dhw-setpoint {
      stroke: var(--sb-dhw);
      stroke-width: 2px;
      stroke-dasharray: 6 4;
    }
    .lane {
      margin-top: 6px;
    }
    .lane-name {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      font-size: 11px;
      line-height: 14px;
      color: var(--secondary-text-color);
    }
    .lane-now.on {
      color: var(--primary-text-color);
      font-weight: 600;
    }
    .strip {
      position: relative;
      height: 14px;
      border-radius: 4px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .burn {
      position: absolute;
      top: 2px;
      bottom: 2px;
      border-radius: 2px;
      min-width: 2px;
      background: var(--sb-lane);
    }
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
    .scrub {
      width: 100%;
      margin: 0;
      height: 28px;
      accent-color: var(--primary-color);
      cursor: pointer;
    }
    .xaxis {
      position: relative;
      height: 16px;
    }
    .xaxis span {
      position: absolute;
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
  `;
}

if (!customElements.get(TIMELINE_TAG)) {
  customElements.define(TIMELINE_TAG, SmartBoilerTimeline);
}
