// The last 24 h card (docs/en/development/plans/plan-i10-boiler-page.md, I10.3d), drawn as three charts
// on one time axis since I27 (plan-i27-overview-chart.md, the owner's approved mock-up of 2026-12-09): the
// boiler's water — flow as a band from its lowest to its highest with its mean, return as its
// mean, the setpoint (the water the plugin asks) dashed, hot water's charges shaded —, hot water —
// the tank and its setpoint —, and the boiler's work, one lane each: VT's call, the flame, heating,
// hot water (plan-i14-first-configuration.md, I14.16, I14.20). One moment for all three: a vertical line, its time
// above the first chart, each legend's values at it; a scrubber with play picks it for the whole
// overview, told with an `at-change` event: a time, or `null` for now. I18.3: it draws the window
// of the page's time range — the last 24 h on a card —, its title the range's; a window in the
// past has no "now" on it. A chart whose entities are not picked is left out.
import { LitElement, css, html, nothing, svg, type TemplateResult } from "lit";
import { fittedAxis, hourMarks, sliceCount, slicePaths, slices, type Slice } from "./chart-slices";
import { formatTemperature } from "./format";
import { circuitName } from "./circuit-name";
import { localize } from "./localize";
import { hourOf, profileZone, userLocale, uses12Hours } from "./time";
import {
  BAR_MIN_PX,
  HOUR_MS,
  barStyle,
  circuitDays,
  mixingDays,
  mixingLane,
  clock,
  dayLabel,
  hotWaterSeries,
  known,
  momentLabel,
  requestedWater,
  shownSeries,
  stateLanes,
  stepPath,
  temperatures,
  tickStyle,
  valueAt,
  type History,
  type Lane,
  type Series,
} from "./timeline";
import type { HomeAssistant, Installation } from "./types";
import { temperatureUnit, type TemperatureUnit } from "./units";

export const TIMELINE_TAG = "vtherm-smart-boiler-timeline";

const STEPS = 720; // the scrubber's steps over the window: two minutes each over a day
const TICK_MS = 100;

/** The charts' heights, px: the boiler's water, and hot water's and each mixing circuit's lower
 * ones. */
export const WATER_HEIGHT = 150;
export const HOT_WATER_HEIGHT = 80;
export const MIXING_HEIGHT = 80;
/** The least room between two hour marks' starts, px: "08:00 PM" never touches the next. */
export const MARK_GAP_PX = 40;

/** An hour mark's label: the hour alone where the clock is 12-hour ("3 PM"), so a phone's axis
 * fits a mark every 3 hours; "15:00" elsewhere. */
export function hourMarkLabel(t: number, lang: string, zone?: string): string {
  if (!uses12Hours(lang)) return clock(t, lang, zone);
  try {
    return new Intl.DateTimeFormat(lang, { hour: "numeric", timeZone: zone }).format(t);
  } catch {
    return clock(t, lang, zone);
  }
}
/** The plot's width before the card is laid out, px. */
const FALLBACK_WIDTH = 600;

/** What a line of the temperature charts is: its colour, its name and how it is drawn. I29.3: a
 * mixing circuit's mixed water and setpoint, in the circuit's colour. */
export type SeriesKind =
  | "flow"
  | "return"
  | "setpoint"
  | "tank"
  | "tank-setpoint"
  | "mixed"
  | "mixed-setpoint"
  | "supply"
  | "circuit-return";
/** A line as its legend button names it (`data-series`): its kind, and for a mixing circuit's
 * line its kind and the circuit's ID ("mixed:floor"), so each hides alone. */
export type SeriesKey = string;
type TemperatureChart = "water" | "hot-water" | "circuit";

const NAMES: Record<SeriesKind, string> = {
  flow: "timeline.legend_flow",
  return: "timeline.legend_return",
  setpoint: "timeline.legend_setpoint",
  tank: "timeline.legend_dhw",
  "tank-setpoint": "timeline.legend_dhw_setpoint",
  mixed: "timeline.legend_mixed",
  "mixed-setpoint": "timeline.legend_setpoint",
  // I30: a circuit's own supply and return, named as the boiler's.
  supply: "timeline.legend_flow",
  "circuit-return": "timeline.legend_return",
};

/** The setpoints: a dashed step line, as Home Assistant holds each value until the next. */
const DASHED: ReadonlySet<SeriesKind> = new Set(["setpoint", "tank-setpoint", "mixed-setpoint"]);

export interface AxisOptions {
  round: number;
  minSpan: number;
  tickStep: number;
  fallback: [number, number];
}

/** A temperature chart's axis in Home Assistant's unit (I27.2, I27.3): the boiler's water rounded
 * out to 5 °C, at least 20 K tall, lines every 10 °C; hot water to 5 °C, at least 10 K, lines every
 * 5 °C. In °F the same scaled by 9/5, rounded to whole tens: 9 → 10, 36 → 40, 18 → 20. With
 * nothing to show, 20–60 °C and 30–60 °C (68–140 °F and 86–140 °F, rounded out). */
export function axisOptions(chart: TemperatureChart, unit: TemperatureUnit): AxisOptions {
  // I29.3, I30: a circuit's own water as hot water's: at least 10 K, lines every 5 °C.
  if (chart === "circuit") {
    return unit === "°F"
      ? { round: 10, minSpan: 20, tickStep: 10, fallback: [70, 110] }
      : { round: 5, minSpan: 10, tickStep: 5, fallback: [20, 40] };
  }
  if (unit === "°F") {
    return chart === "water"
      ? { round: 10, minSpan: 40, tickStep: 20, fallback: [60, 140] }
      : { round: 10, minSpan: 20, tickStep: 10, fallback: [80, 140] };
  }
  return chart === "water"
    ? { round: 5, minSpan: 20, tickStep: 10, fallback: [20, 60] }
    : { round: 5, minSpan: 10, tickStep: 5, fallback: [30, 60] };
}

/** One line: its values in °C, in the unit shown, and in slices of the window. */
interface Line {
  key: SeriesKey;
  kind: SeriesKind;
  /** I29.3: a mixing circuit's colour (`mixing.ts`); none for the boiler's and hot water's. */
  colour?: number;
  celsius: Series;
  shown: Series;
  slices: Slice[];
}

/** What the window's charts draw, worked out once per history, window, width and unit — not at
 * each step of the scrubber. */
interface Drawing {
  water: Line[];
  hotWater: Line[];
  /** I29.3, I30: each circuit's own chart — its ID, name and colour, and its lines. */
  mixing: { id: string; name: string; colour: number; lines: Line[] }[];
}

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
    hiddenLines: { state: true },
    plotWidth: { state: true },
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
  /** I27.5: the lines hidden by a tap on their legend entry — for the open card only, nothing
   * stored. */
  declare hiddenLines: ReadonlySet<SeriesKey>;
  /** The plot's width as the card lays it out, px; 0 before it is measured. */
  declare plotWidth: number;
  private timer: number | undefined;
  private resize?: ResizeObserver;
  private measured?: Element;
  private drawn?: { key: unknown[]; drawing: Drawing };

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
    this.hiddenLines = new Set();
    this.plotWidth = 0;
  }

  connectedCallback(): void {
    super.connectedCallback();
    if (this.hasUpdated) this.requestUpdate(); // measured again once put back
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this.stop();
    this.resize?.disconnect();
    this.measured = undefined;
  }

  protected willUpdate(): void {
    // I29.3: Home Assistant's dark theme — the mixing circuits' colours have their own steps there.
    this.toggleAttribute("dark", this.hass?.themes?.darkMode === true);
  }

  protected updated(): void {
    // The plot's width, from the time axis, which spans it: the slices and the hour marks follow
    // it (I27.2, I27.6).
    const axis = this.renderRoot.querySelector(".xaxis") ?? undefined;
    if (axis === this.measured || typeof ResizeObserver === "undefined") return;
    this.resize ??= new ResizeObserver((entries) => {
      const width = Math.round(entries[entries.length - 1].contentRect.width);
      if (width > 0 && Math.abs(width - this.plotWidth) >= 1) this.plotWidth = width;
    });
    if (this.measured) this.resize.unobserve(this.measured);
    this.measured = axis;
    if (axis) this.resize.observe(axis);
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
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

  private toggle(key: SeriesKey): void {
    const hidden = new Set(this.hiddenLines);
    if (hidden.has(key)) hidden.delete(key);
    else hidden.add(key);
    this.hiddenLines = hidden;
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

  /** The two temperature charts' lines, each only where its entity is picked: flow, return and
   * hot water by the signals; hot water's setpoint by its signal or the control the user picked;
   * the setpoint — the plugin's own entity, always there — where the window knows one (none while
   * control was off throughout). */
  private drawing(installation: Installation, history: History, width: number): Drawing {
    const key = [history, installation, this.from, this.to, width, temperatureUnit()];
    if (this.drawn && this.drawn.key.every((part, i) => part === key[i])) return this.drawn.drawing;
    const { from, to } = this;
    const count = sliceCount(width);
    const signals = installation.signals;
    const own = (name: string) => history[installation.entities[name] ?? ""];
    const signal = (name: string) => (signals[name] ? temperatures(history[signals[name]]) : []);
    const line = (kind: SeriesKind, celsius: Series, circuit?: { id: string; colour: number }): Line => {
      const shown = shownSeries(celsius);
      const key = circuit ? `${kind}:${circuit.id}` : kind;
      return { key, kind, colour: circuit?.colour, celsius, shown, slices: slices(shown, from, to, count) };
    };
    // I14.13: each in °C, read in its own unit; drawn in Home Assistant's. The setpoint: as the
    // open page hears it, and before, the confirmed setpoint the recorder keeps (I15.2).
    const setpoint = own("control_setpoint")
      ? requestedWater(own("control_setpoint"))
      : temperatures(own("control_state"), "target");
    const { temperature: tank, setpoint: tankSetpoint } = hotWaterSeries(installation, history);
    const water: Line[] = [];
    if (signals.flow) water.push(line("flow", signal("flow")));
    if (signals.return) water.push(line("return", signal("return")));
    if (known(setpoint)) water.push(line("setpoint", setpoint));
    const hotWater: Line[] = [];
    if (signals.dhw_temperature) hotWater.push(line("tank", tank));
    if (signals.dhw_setpoint || tankSetpoint.length) hotWater.push(line("tank-setpoint", tankSetpoint));
    // I29.3, I30: each circuit with water of its own — its supply (a mixing valve the plugin
    // runs: its mixed water), its return and, for that valve, its setpoint — where named.
    const mixing = circuitDays(installation, history, from, to, to).map((day) => {
      const lines: Line[] = [];
      if (day.supplyNamed) lines.push(line(day.mixing ? "mixed" : "supply", day.supply, day));
      if (day.returnNamed) lines.push(line("circuit-return", day.ret, day));
      if (day.mixing?.recorded) lines.push(line("mixed-setpoint", day.mixing.setpoint, day));
      return { id: day.id, name: day.name, colour: day.colour, lines };
    });
    const drawing = { water, hotWater, mixing };
    this.drawn = { key, drawing };
    return drawing;
  }

  private chart(lang: string) {
    const installation = this.installation as Installation;
    const history = this.history ?? {};
    const { from, to } = this;
    const width = this.plotWidth > 0 ? this.plotWidth : FALLBACK_WIDTH;
    const { water, hotWater, mixing } = this.drawing(installation, history, width);
    // A window in the past: no line until a moment is picked, the legends at its end.
    const moment = this.at ?? to;
    // I29.3: each mixing circuit's lane after the boiler's, its safety closes shaded on its chart.
    const days = mixingDays(installation, history, from, to, moment);
    const lanes = [...stateLanes(installation, history, from, to, moment), ...days.filter((day) => day.recorded).map(mixingLane)];
    // Nothing known in the window — or a window of no length — draws no empty charts.
    const anything =
      [...water, ...hotWater, ...mixing.flatMap((m) => m.lines)].some((line) => known(line.celsius)) ||
      lanes.some((lane) => lane.stretches.length || lane.on != null);
    if (!anything || !(to > from)) return html`<p class="muted">${this.t("timeline.no_history")}</p>`;

    const span = Math.max(1, to - from);
    const share = (t: number) => Math.min(100, Math.max(0, ((t - from) / span) * 100));
    const zone = profileZone(this.hass);
    const marks = hourMarks(from, to, width, MARK_GAP_PX, zone);
    // Over more than a day and a half, a midnight is named by its day ("Thu 3").
    const long = to - from > 36 * HOUR_MS;
    const label = (t: number) => (long && hourOf(t, zone) === 0 ? dayLabel(t, lang, zone) : hourMarkLabel(t, lang, zone));
    const view: View = {
      from,
      to,
      width,
      moment,
      lang,
      marks,
      cursor: this.at != null || this.live ? `${share(moment).toFixed(3)}%` : null,
    };
    const momentRow = html`<div class="rowgrid moment-row">
      <span></span>
      <div class="moment-at">
        <span class="time" data-moment-label style=${tickStyle(share(moment))}>${this.at == null ? "" : this.moment(this.at, lang)}</span>
      </div>
    </div>`;
    const charges = lanes.find((lane) => lane.key === "dhw")?.stretches ?? [];
    const blocks: (() => TemplateResult)[] = [];
    if (water.length) blocks.push(() => this.plotBlock("water", water, WATER_HEIGHT, view, null, charges));
    for (const chart of mixing) {
      if (!chart.lines.length) continue;
      const safety = days.find((day) => day.id === chart.id)?.safety ?? [];
      blocks.push(() => this.plotBlock("circuit", chart.lines, MIXING_HEIGHT, view, null, safety, chart));
    }
    if (hotWater.length) blocks.push(() => this.plotBlock("hot-water", hotWater, HOT_WATER_HEIGHT, view, null, []));
    if (lanes.length) blocks.push(() => this.workBlock(lanes, view, null));
    return html`
      <div class="charts">
        ${blocks.length ? momentRow : nothing}
        ${blocks.map((block) => block())}
        <div class="rowgrid">
          <span></span>
          <div class="axis-col">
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
              ${marks.map((t) => html`<span data-hour-mark style=${tickStyle(share(t))}>${label(t)}</span>`)}
            </div>
            ${this.live
              ? html`<div class="xaxis-now" aria-hidden="true">
                  <span class="now" data-now>${this.t("timeline.axis_now")}</span>
                </div>`
              : nothing}
          </div>
        </div>
      </div>
    `;
  }

  /** A temperature chart: its legend — one button a line, its value at the moment —, its axis
   * fitted to the lines shown, the lines, and the moment's line. `charges`: hot water's charges
   * on the boiler's water; on a mixing circuit's (`circuit`, I29.3), its safety closes. */
  private plotBlock(
    chart: TemperatureChart,
    lines: Line[],
    height: number,
    view: View,
    momentRow: TemplateResult | null,
    charges: [number, number][],
    circuit?: { id: string; name: string; colour: number },
  ) {
    const { from, to, width, moment, lang, marks } = view;
    const shown = lines.filter((line) => !this.hiddenLines.has(line.key));
    const values = shown.flatMap((line) =>
      line.slices.flatMap((slice) => [slice.low, slice.high]).filter((v): v is number => v != null),
    );
    const { low, high, ticks } = fittedAxis(values, axisOptions(chart, temperatureUnit()));
    const span = Math.max(1, to - from);
    const x = (t: number) => ((Math.min(to, Math.max(from, t)) - from) / span) * width;
    const y = (v: number) => ((high - v) / (high - low)) * height;
    const grid =
      ticks.map((v) => `M0 ${y(v).toFixed(1)}H${width}`).join("") +
      marks.map((t) => `M${x(t).toFixed(1)} 0V${height}`).join("");
    const title = circuit
      ? this.t("timeline.chart_circuit", { name: circuitName(circuit.name, (k, v) => this.t(k, v)) })
      : this.t(chart === "water" ? "timeline.chart_water" : "timeline.chart_hot_water");
    const valueOf = (line: Line) => formatTemperature(valueAt(line.celsius, moment), lang);
    const nameOf = (line: Line) => this.t(NAMES[line.kind]);
    const tone = (line: Line) => (line.colour == null ? "" : ` c${line.colour}`);
    const shade = circuit ? "safety" : "charge";
    const drawn = [...shown.filter((line) => !DASHED.has(line.kind)), ...shown.filter((line) => DASHED.has(line.kind))];
    return html`<div class="block" data-chart=${chart} data-circuit=${circuit?.id ?? nothing}>
      <div class="legend" role="group" aria-label=${title}>
        ${circuit ? html`<span class="key title">${circuitName(circuit.name, (k, v) => this.t(k, v))}</span>` : nothing}
        ${lines.map((line) => {
          const on = !this.hiddenLines.has(line.key);
          return html`<button
            class="entry"
            data-series=${line.key}
            aria-pressed=${on ? "true" : "false"}
            @click=${() => this.toggle(line.key)}
          >
            <i class="swatch ${line.kind}${tone(line)}" aria-hidden="true"></i>
            <span class="text">
              <span class="name">${nameOf(line)}</span>
              <span class="value">${valueOf(line)}</span>
            </span>
          </button>`;
        })}
        ${charges.length
          ? html`<span class="key"><i class="swatch ${shade}" aria-hidden="true"></i>${this.t(
              circuit ? "timeline.legend_safety" : "timeline.legend_dhw_charge",
            )}</span>`
          : nothing}
      </div>
      ${momentRow ?? nothing}
      <div class="rowgrid">
        <div class="yaxis" aria-hidden="true">
          ${ticks.map((v) => html`<span style="top: ${(((high - v) / (high - low)) * 100).toFixed(2)}%">${v}</span>`)}
        </div>
        <div
          class="plot"
          style="height: ${height}px"
          role="img"
          aria-label=${`${title}: ${lines.map((line) => `${nameOf(line)} ${valueOf(line)}`).join(", ")}`}
        >
          <svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true">
            ${charges.map(([a, b]) => {
              const w = Math.max(1, x(b) - x(a));
              return svg`<rect class=${shade} x=${Math.min(x(a), width - w).toFixed(1)} y="0" width=${w.toFixed(1)} height=${height}></rect>`;
            })}
            ${svg`<path class="grid" d=${grid}></path>`}
            ${drawn.map((line) => {
              if (DASHED.has(line.kind)) {
                return svg`<path class="line dashed${tone(line)}" data-line=${line.key} d=${stepPath(line.shown, from, to, low, high, width, height)}></path>`;
              }
              const paths = slicePaths(line.slices, x, y);
              return line.kind === "flow"
                ? svg`<path class="band" data-line="flow-band" d=${paths.band}></path><path class="line flow" data-line="flow" d=${paths.mean}></path>`
                : svg`<path class="line ${line.kind}${tone(line)}" data-line=${line.key} d=${paths.mean}></path>`;
            })}
          </svg>
          ${view.cursor ? html`<span class="cursor" data-moment style="left: ${view.cursor}"></span>` : nothing}
        </div>
      </div>
    </div>`;
  }

  /** The boiler's work: a lane each, its state at the moment at its right end. */
  private workBlock(lanes: Lane[], view: View, momentRow: TemplateResult | null) {
    const { from, to } = view;
    return html`<div class="block" data-chart="work">
      ${momentRow ?? nothing}
      <div class="rowgrid">
        <span></span>
        <div class="lanes" role="group" aria-label=${this.t("timeline.chart_work")}>
          ${lanes.map((lane) => {
            const own = lane.circuit;
            // I29.3: a mixing circuit's valve, named by its circuit, its drive's state at the end.
            const name = own
              ? this.t("timeline.lane_mixing", { name: circuitName(own.name, (k, v) => this.t(k, v)) })
              : this.t(`timeline.lane_${lane.key}`);
            const state = own
              ? own.state == null
                ? "—"
                : this.t(`mixing.short_${own.state}`)
              : lane.on == null
                ? "—"
                : this.t(lane.on ? "timeline.lane_on" : "timeline.lane_off");
            return html`<div
              class="lane ${lane.key}${own ? ` c${own.colour}` : ""}"
              data-lane=${own ? `mixing:${own.id}` : lane.key}
            >
              <div class="lane-name" aria-hidden="true">
                <span>${name}</span
                ><span class="lane-now ${lane.on ? "on" : ""} ${own?.state === "safety" ? "alert" : ""}">${state}</span>
              </div>
              <div class="strip" role="img" aria-label=${`${name}: ${state}`}>
                ${lane.stretches.map(
                  ([a, b]) => html`<span class="burn" style=${barStyle(a, b, from, to, BAR_MIN_PX)}></span>`,
                )}
                ${(own?.safety ?? []).map(
                  ([a, b]) => html`<span class="burn safety" style=${barStyle(a, b, from, to, BAR_MIN_PX)}></span>`,
                )}
              </div>
            </div>`;
          })}
          ${view.cursor ? html`<span class="cursor" data-moment style="left: ${view.cursor}"></span>` : nothing}
        </div>
      </div>
    </div>`;
  }

  static styles = css`
    :host {
      display: block;
      /* I27.7: flow orange, return blue, the setpoints neutral and dashed, the tank magenta, hot
         water's charges the tank's colour, light; checked for colour-blind readers on the dark and
         the light theme. The lanes keep their colours. */
      --sb-flow: #d9722a;
      --sb-return: #3b8fdb;
      --sb-setpoint: var(--secondary-text-color, #727272);
      --sb-tank: #d0569b;
      --sb-demand: #7f56d9;
      --sb-flame: #e34948;
      --sb-ch: #2a78d6;
      --sb-dhw: #c2449f; /* I14.20: hot water's lane */
      /* I29.3: the mixing circuits' colours, as on the curve card (I28.5); a safety close red. */
      --sb-mixing-0: #1baf7a;
      --sb-mixing-1: #7f56d9;
      --sb-mixing-2: #c2449f;
      --sb-safety: #e34948;
    }
    :host([dark]) {
      --sb-mixing-1: #a68af0;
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
      margin-bottom: 6px;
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
    .block + .block {
      margin-top: 8px;
    }
    /* One column for the temperatures' axis, one for the plots: every plot, lane, the scrubber
       and the time axis share their left and right ends, so the moment's line is one. */
    .rowgrid {
      display: grid;
      grid-template-columns: 28px minmax(0, 1fr);
      column-gap: 6px;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0 2px;
    }
    .entry,
    .key {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 0 8px;
      font-size: 11px;
      line-height: 1.25;
      color: var(--secondary-text-color);
    }
    /* I27.5: a real button, at least 44 px to touch; its name over its value, so three fit in a
       row on a phone. */
    .entry {
      appearance: none;
      border: 0;
      border-radius: 8px;
      background: none;
      font-family: inherit;
      text-align: left;
      min-height: 44px;
      min-width: 44px;
      cursor: pointer;
    }
    /* Hot water's charges: a key, not a button — no taller than its text where it wraps alone. */
    .key {
      min-height: 28px;
    }
    .entry .text {
      display: flex;
      flex-direction: column;
    }
    .entry:hover {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .entry:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: -2px;
    }
    .entry .value {
      color: var(--primary-text-color);
      font-size: 13px;
      font-weight: 600;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .entry[aria-pressed="false"] {
      opacity: 0.55;
    }
    .entry[aria-pressed="false"] .name {
      text-decoration: line-through;
    }
    .swatch {
      position: relative;
      display: inline-block;
      flex: none;
      width: 16px;
      height: 0;
      border-top: 2px solid;
    }
    .swatch.flow {
      height: 8px;
      border: 0;
    }
    .swatch.flow::before,
    .swatch.charge::before {
      content: "";
      position: absolute;
      inset: 0;
      border-radius: 2px;
      background: var(--sb-flow);
      opacity: 0.3;
    }
    .swatch.flow::after {
      content: "";
      position: absolute;
      left: 0;
      right: 0;
      top: 3px;
      height: 2px;
      background: var(--sb-flow);
    }
    .swatch.return {
      border-color: var(--sb-return);
    }
    .swatch.tank {
      border-color: var(--sb-tank);
    }
    .swatch.setpoint,
    .swatch.tank-setpoint {
      border-top-style: dashed;
      border-color: var(--sb-setpoint);
    }
    .swatch.charge {
      width: 12px;
      height: 12px;
      border: 0;
    }
    .swatch.charge::before {
      background: var(--sb-tank);
      opacity: 0.25;
    }
    /* I29.3: a mixing circuit's chart — its name first, its lines in its colour, the setpoint
       dashed, a safety close shaded red. */
    .key.title {
      color: var(--primary-text-color);
      font-size: 13px;
      font-weight: 600;
    }
    .c0 {
      --sb-mixing: var(--sb-mixing-0);
    }
    .c1 {
      --sb-mixing: var(--sb-mixing-1);
    }
    .c2 {
      --sb-mixing: var(--sb-mixing-2);
    }
    .swatch.mixed,
    .swatch.supply {
      border-color: var(--sb-mixing);
    }
    /* I30: a circuit's return in the return's colour, as on the boiler's water. */
    .swatch.circuit-return {
      border-color: var(--sb-return);
    }
    .swatch.mixed-setpoint {
      border-top-style: dashed;
      border-color: var(--sb-mixing);
    }
    .swatch.safety {
      width: 12px;
      height: 12px;
      border: 0;
      border-radius: 2px;
      background: var(--sb-safety);
      opacity: 0.3;
    }
    .moment-at {
      position: relative;
      height: 18px;
    }
    .time {
      position: absolute;
      bottom: 2px;
      font-size: 12px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    .yaxis {
      position: relative;
    }
    .yaxis span {
      position: absolute;
      right: 0;
      transform: translateY(-50%);
      font-size: 11px;
      line-height: 1;
      font-variant-numeric: tabular-nums;
      color: var(--secondary-text-color);
    }
    .plot {
      position: relative;
      min-width: 0;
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
      stroke-linejoin: round;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
    }
    .line {
      stroke-width: 2px;
    }
    .line.flow {
      stroke: var(--sb-flow);
    }
    .band {
      fill: var(--sb-flow);
      fill-opacity: 0.3;
      stroke: none;
    }
    .line.return {
      stroke: var(--sb-return);
    }
    .line.tank {
      stroke: var(--sb-tank);
    }
    .line.dashed {
      stroke: var(--sb-setpoint);
      stroke-dasharray: 6 4;
    }
    .line.circuit-return {
      stroke: var(--sb-return);
    }
    .line.mixed,
    .line.supply,
    .line.dashed.c0,
    .line.dashed.c1,
    .line.dashed.c2 {
      stroke: var(--sb-mixing);
    }
    .safety {
      fill: var(--sb-safety);
      fill-opacity: 0.25;
    }
    .charge {
      fill: var(--sb-tank);
      fill-opacity: 0.25;
    }
    .lanes {
      position: relative;
      min-width: 0;
    }
    .lane + .lane {
      margin-top: 6px;
    }
    .lane.demand {
      --sb-lane: var(--sb-demand);
    }
    .lane.flame {
      --sb-lane: var(--sb-flame);
    }
    .lane.ch {
      --sb-lane: var(--sb-ch);
    }
    .lane.dhw {
      --sb-lane: var(--sb-dhw);
    }
    .lane.mixing {
      --sb-lane: var(--sb-mixing);
    }
    .burn.safety {
      background: var(--sb-safety);
    }
    .lane-now.alert {
      color: var(--sb-safety);
      font-weight: 600;
    }
    /* Its state at its right end, clear of the moment's line when that stands at now. */
    .lane-name {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      padding-right: 6px;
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
      min-width: ${BAR_MIN_PX}px;
      background: var(--sb-lane);
    }
    .cursor {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 2px;
      margin-left: -1px;
      background: var(--primary-text-color);
      border-radius: 1px;
      pointer-events: none;
    }
    .axis-col {
      min-width: 0;
    }
    .scrub {
      display: block;
      width: 100%;
      margin: 4px 0 0;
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
    /* "Now" on its own row under the hour marks: a mark near the end never meets it, whatever the
       language or the clock's format. */
    .xaxis-now {
      height: 14px;
      text-align: right;
    }
    .xaxis-now .now {
      font-size: 11px;
      line-height: 14px;
      color: var(--primary-text-color);
      font-weight: 600;
      white-space: nowrap;
    }
  `;
}

/** What the three charts share: the window, the plot's width, the moment and its line's place
 * (`null`: none drawn), the hour marks. */
interface View {
  from: number;
  to: number;
  width: number;
  moment: number;
  lang: string;
  marks: number[];
  cursor: string | null;
}

if (!customElements.get(TIMELINE_TAG)) {
  customElements.define(TIMELINE_TAG, SmartBoilerTimeline);
}
