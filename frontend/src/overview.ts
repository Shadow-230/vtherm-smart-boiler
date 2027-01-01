// The overview (docs/en/development/plans/plan-i10-boiler-page.md, I10.3): the status with its reasons
// and whether control is on, the tiles — VT's thresholds among them (I14.12) —, the installation
// right under them, hot water where shown, then the curve in a row of its own (the owner,
// 2026-12-06), the burner's modulation, and the last 24 h, whose scrubber shows any moment of
// the day in every part above. The status card keeps its own part: the status, the tiles and hot
// water. I18.3: on the page, the modulation and the chart follow the page's time range, picked
// just above them — under the installation and the curve, so it plainly governs both (the owner,
// 2026-12-05); a card on a dashboard keeps the last 24 h. W38: the dashboard's widget "The last
// 24 h" draws the modulation at its bottom, under the day's charts (`modulationBelow`); everywhere
// else it stays above them.
// Control is switched in the plugin's settings, by an administrator (plan-i11-control-switch.md, the user's
// decisions of 2026-11-22): the page shows its state and leads an administrator there. The rooms are VT's: the page counts them and leads an
// administrator to VT's page (plan-i12-vtherm-api.md, decision 6).
import { LitElement, css, html, nothing, type PropertyValues } from "lit";
import { errorText } from "./errors";
import { heatWords, liveView, type LiveView } from "./live";
import { localize } from "./localize";
import { DAY_MS, DEFAULT_RANGE, sameRange, windowOf, type Range } from "./range";
import "./range-picker";
import { rangeHeading } from "./range-picker";
import { Reconnect } from "./reconnect";
import { DOMAIN, entityText, type Localize } from "./status";
import { homeZone, nextMidnight, profileZone, userLocale } from "./time";
import "./curve-card";
import "./hot-water-card";
import { hotWaterShown } from "./hot-water";
import "./modulation-card";
import "./schematic-card";
import "./thresholds-tile";
import "./timeline-card";
import {
  advanceHistory,
  momentLabel,
  parseHistory,
  statesAt,
  watchedEntities,
  type History,
  type RecordedState,
} from "./timeline";
import type { HomeAssistant, Installation } from "./types";

export const OVERVIEW_TAG = "vtherm-smart-boiler-overview";

/** The plugin's page in Home Assistant's settings: its "Configure" opens the options. */
export const SETTINGS_PATH = "/config/integrations/integration/vtherm_smart_boiler";

/** The overview's parts; a card shows one of them (I10.8). */
export const PARTS = ["status", "schematic", "curve", "timeline", "modulation"] as const;
export type Part = (typeof PARTS)[number];

/** The parts drawn from the last 24 h of the recorder. */
const HISTORY_PARTS: readonly Part[] = ["timeline", "modulation"];

const FLAME_PATH =
  "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";

/** U4 (the owner, 2026-12-07: the tiles left the row's right empty): the tiles' columns — all in
 * one row on a wide card, half of them a row below 960 px (three where there are three or fewer),
 * two on a phone below 480 px — and how many columns the last tile spans in the last two, so
 * every row is full. */
export function tileColumns(tiles: number): { tiles: number; half: number; lastHalf: number; lastTwo: number } {
  const half = tiles <= 3 ? Math.max(1, tiles) : Math.ceil(tiles / 2);
  const last = (columns: number) => (tiles % columns ? columns - (tiles % columns) + 1 : 1);
  return { tiles: Math.max(1, tiles), half, lastHalf: last(half), lastTwo: last(2) };
}

export class SmartBoilerOverview extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    parts: { attribute: false },
    range: { attribute: false },
    picker: { attribute: false },
    plain: { type: Boolean },
    modulationBelow: { type: Boolean, attribute: "modulation-below" },
    history: { state: true },
    historyStatus: { state: true },
    at: { state: true },
    texts: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** The parts shown: all of them on the page, one on a card. */
  declare parts: readonly Part[];
  /** I18.2: the page's time range, from the panel; a card on a dashboard keeps the last 24 h. */
  declare range: Range;
  /** I18.3: the range's picker above the modulation and the chart — on the page, not on a card. */
  declare picker: boolean;
  /** VD3: inside a widget of the VTherm Dashboard, which draws the card itself: the schematic
   * and the day without their box. */
  declare plain: boolean;
  /** W38-D1: the modulation after the timeline, not before it; the range's picker stays above
   * both. Only the dashboard's widget "The last 24 h" sets it: the page, the tab and the cards
   * keep the modulation first. */
  declare modulationBelow: boolean;
  declare history: History | null;
  declare historyStatus: string;
  /** The moment shown: `null` for now. */
  declare at: number | null;
  /** The plugin's own texts in the user's language: the reasons of the status. */
  declare texts: Localize | null;
  private textsFor = "";
  private window: [number, number] = [0, 0];
  /** Whether the window ends now: then the states Home Assistant sends keep it current. */
  private live = true;
  /** Until when the start of a window that ends now holds: its next midnight. */
  private startUntil = 0;
  /** The range the history was read for; `null` before the first read. */
  private askedFor: Range | null = null;
  /** Each read's number: an answer for a range no longer shown is dropped. */
  private asking = 0;
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.parts = PARTS;
    this.history = null;
    this.historyStatus = "loading";
    this.at = null;
    this.texts = null;
    this.range = DEFAULT_RANGE;
    this.picker = false;
    this.plain = false;
    this.modulationBelow = false;
  }

  protected willUpdate(changed: PropertyValues<this>): void {
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.textsFor !== hass.language) {
      this.textsFor = hass.language;
      hass.loadBackendTranslation("entity", DOMAIN).then(
        (texts) => (this.texts = texts),
        () => (this.texts = null),
      );
    }
    // The range's window is read from the recorder once, where it is shown: a card of another
    // part does not ask. From then on, while the window ends now, the states Home Assistant sends
    // the browser keep it current — no further query —, so a card left open goes on with the day;
    // a window in the past stays as read. Another range is read anew (I18.3).
    const shown = HISTORY_PARTS.some((name) => this.parts.includes(name));
    if (this.hass && this.installation && shown && !(this.askedFor && sameRange(this.askedFor, this.range))) {
      if (this.askedFor) {
        this.history = null;
        this.historyStatus = "loading";
        this.at = null;
      }
      this.askedFor = this.range;
      void this.askHistory();
    } else if (changed.has("hass") && this.hass && this.installation && this.history && this.live) {
      this.window = this.windowNow(Date.now());
      this.history = advanceHistory(this.history, this.hass.states, watchedEntities(this.installation), this.window[0]);
    }
  }

  /** A window that ends now, as the clock moves on: the last 24 h roll; any other range keeps
   * its start until the next midnight, when its days are counted again — not at every state
   * Home Assistant sends. */
  private windowNow(now: number): [number, number] {
    if (sameRange(this.range, DEFAULT_RANGE)) return [now - DAY_MS, now];
    if (now < this.startUntil) return [this.window[0], now];
    const zone = homeZone(this.hass);
    this.startUntil = nextMidnight(now, zone);
    return [windowOf(this.range, now, zone).start, now];
  }

  /** The range's window of every entity the overview reads, from Home Assistant's recorder: the
   * last 24 h unless another range is picked. */
  private async askHistory(): Promise<void> {
    const hass = this.hass as HomeAssistant;
    const asked = ++this.asking;
    const now = Date.now();
    const { start, end, live } = windowOf(this.range, now, homeZone(hass));
    this.window = [start, end];
    this.live = live;
    this.startUntil = nextMidnight(now, homeZone(hass));
    try {
      const answer = await hass.callWS<Record<string, RecordedState[]>>({
        type: "history/history_during_period",
        start_time: new Date(start).toISOString(),
        end_time: new Date(end).toISOString(),
        entity_ids: watchedEntities(this.installation as Installation),
        include_start_time_state: true,
        significant_changes_only: false,
        minimal_response: false,
        no_attributes: false,
      });
      if (asked !== this.asking) return; // another range was picked meanwhile: its read answers
      this.history = parseHistory(answer);
      this.historyStatus = "ready";
      this.retry.done("history");
    } catch (err) {
      if (asked !== this.asking) return;
      // A dropped connection: the day shown stays, and it is read again once the connection is
      // back; with none read yet, the parts say they are reconnecting.
      if (this.retry.dropped(err, "history", () => this.askHistory())) {
        if (!this.history) this.historyStatus = "reconnecting";
        return;
      }
      this.historyStatus = errorText(err, this.hass?.language);
    }
  }

  /** Home Assistant as the overview shows it: now, or at the moment picked on the chart. */
  private shown(): HomeAssistant | undefined {
    const hass = this.hass;
    if (!hass || this.at == null || !this.history) return hass;
    return { ...hass, states: statesAt(this.history, this.at, hass.states) };
  }

  /** Past states are shown only once the history is there: a picked moment whose history is
   * still loading, or was dropped at a reconnect, shows the live states, with their live checks. */
  private isPast(): boolean {
    return this.at != null && this.history != null;
  }

  private moveTo(at: number | null): void {
    this.at = at;
    // Back to now after the browser heard nothing for 5 minutes (a sleeping tab, a lost link):
    // the states it missed are read once more, as before — in a window that ends now.
    if (at == null && this.live && Date.now() - this.window[1] > 5 * 60000) void this.askHistory();
  }

  /** I16.2: a moment the journal points to, shown in every part as the chart's scrubber shows
   * one, and the chart brought into view — where it lies within the range shown; whether it did. */
  showMoment(at: number): boolean {
    const { start, end } = windowOf(this.range, Date.now(), homeZone(this.hass));
    if (!this.parts.includes("timeline") || !(at >= start && at <= end)) return false;
    this.moveTo(at);
    void this.updateComplete.then(() =>
      this.renderRoot?.querySelector("vtherm-smart-boiler-timeline")?.scrollIntoView?.({ block: "center" }),
    );
    return true;
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  private view(): LiveView | null {
    const hass = this.shown();
    if (!hass || !this.installation) return null;
    return liveView({
      installation: this.installation,
      states: hass.states,
      language: userLocale(hass),
      t: (key, values) => this.t(key, values),
      stateText: (entity) => hass.formatEntityState?.(entity) ?? entity.state,
      // A picked moment of the last 24 h: Signal problems is today's, not read for it.
      past: this.isPast(),
      reasonText: (code) =>
        entityText(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${code}`, ""),
      blockerText: (code) =>
        entityText(this.texts, "sensor", "control_state", `state_attributes.blockers.state.${code}`, ""),
      // W45: why the boiler stands while rooms call, in the plugin's words for the Heat call.
      callReasonText: (code) =>
        entityText(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${code}`, ""),
    });
  }

  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  /** A page of Home Assistant's own, opened in place as its sidebar does: the plugin's page in
   * the settings, where "Configure" opens its options and control is switched ("Control mode",
   * "Control on"), or VT's. */
  private open(path: string): void {
    window.history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  /** A link to a page in Home Assistant's settings — an administrator's only, as the settings
   * are: opened in place, or in a new tab as any link. */
  private link(link: { path: string; text: string }) {
    return html`<a
      class="small"
      href=${link.path}
      @click=${(e: MouseEvent) => {
        if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        this.open(link.path);
      }}
      >${link.text}</a
    >`;
  }

  render() {
    const view = this.view();
    if (!view) return nothing;
    const { status, control, tiles } = view;
    const replay = this.at != null;
    const canChange = control !== null && this.isAdmin && !replay;
    const shown = this.shown();
    const hint = !control
      ? ""
      : replay
        ? this.t("control.replay_hint")
        : !control.available
          ? this.t("control.unavailable")
          : this.isAdmin
            ? this.t("control.hint_settings")
            : this.t("control.admin_only");
    const part = (name: Part) => this.parts.includes(name);
    const schematic = part("schematic");
    const curve = part("curve");
    const heading = rangeHeading(this.range, this.language, (key, values) => this.t(key, values));
    // W38-D1: the two history parts are made once and drawn in one of two orders.
    const modulation = part("modulation")
      ? html`<vtherm-smart-boiler-modulation
          ?plain=${this.plain}
          .hass=${shown}
          .installation=${this.installation}
          .history=${this.history}
          .from=${this.window[0]}
          .to=${this.window[1]}
          .at=${this.at}
          .status=${this.historyStatus}
          .heading=${heading}
          .live=${this.live}
        ></vtherm-smart-boiler-modulation>`
      : nothing;
    // W38-D4: the timeline is alone where no part but the history parts is shown.
    const timeline = part("timeline")
      ? html`<vtherm-smart-boiler-timeline
          ?plain=${this.plain}
          .hass=${this.hass}
          .installation=${this.installation}
          .history=${this.history}
          .from=${this.window[0]}
          .to=${this.window[1]}
          .at=${this.at}
          .status=${this.historyStatus}
          .alone=${this.parts.every((name) => HISTORY_PARTS.includes(name))}
          .heading=${heading}
          .live=${this.live}
          @at-change=${(e: CustomEvent<number | null>) => this.moveTo(e.detail)}
        ></vtherm-smart-boiler-timeline>`
      : nothing;
    return html`
      ${part("status") ? this.statusPart(status, control, tiles, replay, canChange, hint) : nothing}
      ${schematic
        ? html`<div class="row single">
            <vtherm-smart-boiler-schematic
              ?plain=${this.plain}
              .hass=${shown}
              .installation=${this.installation}
              .past=${this.isPast()}
            ></vtherm-smart-boiler-schematic>
          </div>`
        : nothing}
      ${part("status") ? this.hotWaterPart(replay) : nothing}
      ${curve
        ? html`<div class="row single">
            <vtherm-smart-boiler-curve .hass=${shown} .installation=${this.installation}></vtherm-smart-boiler-curve>
          </div>`
        : nothing}
      ${this.picker && HISTORY_PARTS.some(part)
        ? html`<vtherm-smart-boiler-range .hass=${this.hass} .range=${this.range}></vtherm-smart-boiler-range>`
        : nothing}
      ${this.modulationBelow ? [timeline, modulation] : [modulation, timeline]}
    `;
  }

  private statusPart(
    status: LiveView["status"],
    control: LiveView["control"],
    tiles: LiveView["tiles"],
    replay: boolean,
    canChange: boolean,
    hint: string,
  ) {
    return html`
      <section class="card hero">
        <div class="status">
          <div
            class="flame ${status.heat}"
            role="img"
            aria-label=${heatWords(status, (key) => this.t(key))}
            title=${heatWords(status, (key) => this.t(key))}
          >
            <svg viewBox="0 0 24 24"><path d=${FLAME_PATH}></path></svg>
          </div>
          <div class="words">
            <div class="title-row">
              <h2>${status.title}</h2>
              ${replay
                ? html`<span class="chip"
                    >${this.t("control.replay", {
                      time: momentLabel(
                        this.at as number,
                        { from: this.window[0], to: this.window[1], live: this.live },
                        this.language,
                        profileZone(this.hass),
                      ),
                    })}</span
                  >`
                : nothing}
            </div>
            ${status.detail ? html`<p>${status.detail}</p>` : nothing}
            ${status.water ? html`<p data-water-source>${status.water}</p>` : nothing}
          </div>
        </div>
        ${control
          ? html`<div class="control">
              <div class="label">
                <div>${this.t("control.label")}</div>
                <div class="muted small">${hint}</div>
              </div>
              <span class="pill ${control.on ? "on" : ""}" role="status">
                ${control.on ? this.t("control.on") : this.t("control.off")}
              </span>
              ${canChange
                ? html`<button class="text" @click=${() => this.open(SETTINGS_PATH)}>
                    ${this.t("control.settings")}
                  </button>`
                : nothing}
            </div>`
          : nothing}
      </section>

      ${tiles.length
        ? html`<section class="tiles" aria-label=${this.t("panel.title")}>
            <div class="tile-grid" style=${this.tileStyle(tiles.length)}>
              ${tiles.map(
                (tile) => html`<div class="card tile">
                  <div class="tile-label">${tile.label}</div>
                  <div class="tile-value">${tile.value}</div>
                  <div class="muted small">${tile.detail}</div>
                  ${tile.link && this.isAdmin ? this.link(tile.link) : nothing}
                </div>`,
              )}
            </div>
            <vtherm-smart-boiler-vt-thresholds
              .hass=${this.hass}
              .installation=${this.installation}
              .past=${this.isPast()}
            ></vtherm-smart-boiler-vt-thresholds>
          </section>`
        : nothing}
    `;
  }

  private tileStyle(count: number): string {
    const { tiles, half, lastHalf, lastTwo } = tileColumns(count);
    return `--tiles: ${tiles}; --half: ${half}; --last-half: ${lastHalf}; --last-two: ${lastTwo}`;
  }

  /** Hot water, where the boiler heats it and something of it is picked: part of the status
   * card; on the page, under the installation (the owner, 2026-12-06). */
  private hotWaterPart(replay: boolean) {
    return this.installation && hotWaterShown(this.installation)
      ? html`<vtherm-smart-boiler-hot-water
          .hass=${this.hass}
          .states=${this.shown()?.states}
          .installation=${this.installation}
          .replay=${replay}
        ></vtherm-smart-boiler-hot-water>`
      : nothing;
  }

  static styles = css`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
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
    .hero {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 16px 24px;
    }
    .status {
      display: flex;
      align-items: center;
      gap: 16px;
      flex: 999 1 420px;
      min-width: 0;
    }
    .flame {
      width: 54px;
      height: 54px;
      border-radius: 50%;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
      display: flex;
      align-items: center;
      justify-content: center;
      flex: none;
      color: var(--disabled-text-color, #9e9e9e);
    }
    /* Called for heat while the burner is not lit, or called with the burner not seen: the flame in
       the heating colour, outlined; lit: filled, on a warm ground. A burner not seen, with no call,
       is grey as off. */
    .flame.called,
    .flame.called_unknown,
    .flame.burning {
      color: var(--state-climate-heat-color, #ff8100);
      background: color-mix(in srgb, var(--state-climate-heat-color, #ff8100) 14%, transparent);
    }
    .flame.burning {
      background: color-mix(in srgb, var(--state-climate-heat-color, #ff8100) 24%, transparent);
    }
    .flame.burning svg {
      fill: currentColor;
    }
    .flame svg {
      width: 30px;
      height: 30px;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 600;
    }
    .title-row {
      display: flex;
      align-items: baseline;
      gap: 10px;
      flex-wrap: wrap;
    }
    .chip {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    .words p {
      margin: 4px 0 0;
      color: var(--secondary-text-color);
    }
    .control {
      display: flex;
      flex-wrap: wrap; /* on a phone the button goes below, not past the screen's edge */
      align-items: center;
      gap: 8px 14px;
      flex: 1 1 340px;
      justify-content: flex-end;
      text-align: right;
    }
    .label > div:first-child {
      white-space: nowrap;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .pill {
      flex: none;
      border-radius: 14px;
      padding: 4px 12px;
      font-weight: 600;
      background: var(--disabled-color, #bdbdbd);
      color: var(--text-primary-color, #fff);
    }
    .pill.on {
      background: var(--primary-color);
    }
    button.text {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 12px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: transparent;
      color: var(--primary-color);
      flex: none;
    }
    button.text:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: flex-start;
    }
    .row.single > * {
      flex: 1 1 100%;
      min-width: 0;
    }
    /* The tiles fill every row at any width (tileColumns); VT's thresholds below them, a row of
       their own. */
    .tiles {
      display: flex;
      flex-direction: column;
      gap: 12px;
      container: sb-tiles / inline-size;
    }
    .tile-grid {
      display: grid;
      grid-template-columns: repeat(var(--tiles, 6), minmax(0, 1fr));
      gap: 12px;
    }
    @container sb-tiles (max-width: 959px) {
      .tile-grid {
        grid-template-columns: repeat(var(--half, 3), minmax(0, 1fr));
      }
      .tile:last-child {
        grid-column: span var(--last-half, 1);
      }
    }
    @container sb-tiles (max-width: 479px) {
      .tile-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
      .tile:last-child {
        grid-column: span var(--last-two, 1);
      }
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
    .tile a {
      color: var(--primary-color);
      font-weight: 600;
      text-decoration: none;
      align-self: flex-start;
    }
    .tile a:hover {
      text-decoration: underline;
    }
    .tile a:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
      border-radius: 4px;
    }
  `;
}

if (!customElements.get(OVERVIEW_TAG)) {
  customElements.define(OVERVIEW_TAG, SmartBoilerOverview);
}
