// The plugin's widgets on the VTherm Dashboard's Overview (docs/en/development/plans/
// plan-vtherm-dashboard.md, "The screens", VD3): the boiler's alarms and warnings, Boiler now,
// the installation and the last 24 h. They live in the page's module, as the dashboard's views
// do (`dashboard-views.ts`), each defined once behind `customElements.get`. The dashboard draws
// the card around each and hands it its props — `hass`, `narrow`, `language` … (T1,
// `dashboard/mount.test.ts`), each of which an element must accept: a widget reads what it needs
// itself — the plugin's alarms (`vtherm_smart_boiler/alarms`) and its installation — and draws
// no card or border of its own, "—" for a value it cannot read, and the theme's colours. Inside
// the dashboard's card it keeps the inner spacing and the title of the dashboard's own tiles
// (its `vtherm-widget-card`, 0.3.1: 16 px all round, a 1rem title in semi-bold), which the host
// leaves to each widget. Each only shows; none changes anything.
import { LitElement, css, html, nothing, type ReactiveController, type TemplateResult } from "lit";
import { alarmsOf, counts, summaryOf, type AlarmNow, type AlarmsView, type CheckPoint } from "./alarms";
import { DashboardView } from "./dashboard-views";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, DAY_WIDGET_TAG, INSTALLATION_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { errorInfo, errorText } from "./errors";
import { formatNumber, formatTemperature, numberOf } from "./format";
import { hotWaterShown } from "./hot-water";
import { liveView } from "./live";
import { localize } from "./localize";
import "./overview";
import { Reconnect } from "./reconnect";
import "./schematic-card";
import { DOMAIN, entityText, type Localize } from "./status";
import { profileZone } from "./time";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { entityCelsius, followUnit } from "./units";
import { factLabel, factValue, momentLabel, splitFacts, type WhyWords } from "./why";

const FLAME_PATH =
  "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";

/** Asked again at least this often while the dashboard hands a new `hass`: the pressure and the
 * verdict change without an alarm's state changing. */
const ASK_AGAIN_MS = 60000;

/** The registry's entries Home Assistant gives its frontend (`hass.entities`). */
type Registry = Record<string, { platform?: string } | undefined>;

/** The states of the plugin's binary sensors — its alarms, the link — as one text: when it
 * changes, the alarms are asked again at once. */
function alarmStates(hass: HomeAssistant): string {
  const registry = (hass as { entities?: Registry }).entities ?? {};
  let seen = "";
  for (const [entityId, entry] of Object.entries(registry)) {
    if (entry?.platform === PLUGIN_ID && entityId.startsWith("binary_sensor.")) {
      seen += `${entityId}=${hass.states[entityId]?.state ?? ""};`;
    }
  }
  return seen;
}

type Feed =
  | { kind: "loading" }
  | { kind: "ready"; view: AlarmsView }
  | { kind: "not_running" }
  | { kind: "error"; message: string };

interface FeedHost extends HTMLElement {
  hass?: HomeAssistant;
  addController(controller: ReactiveController): void;
  removeController(controller: ReactiveController): void;
  requestUpdate(): void;
  readonly updateComplete: Promise<boolean>;
}

/** The plugin's alarms for a widget: asked when it first gets `hass`, again when one of the
 * plugin's alarms changes state and at least every minute while Home Assistant sends states; a
 * read caught in a dropped connection keeps what is shown and is read again once it is back. */
class AlarmsFeed implements ReactiveController {
  state: Feed = { kind: "loading" };
  private asking = false;
  private askedAt = 0;
  private seen = "";
  private readonly retry: Reconnect;

  constructor(private readonly host: FeedHost) {
    host.addController(this);
    this.retry = new Reconnect(host, () => host.hass?.connection);
  }

  hostUpdate(): void {
    const hass = this.host.hass;
    if (!hass || this.asking) return;
    const seen = alarmStates(hass);
    if (this.askedAt && seen === this.seen && Date.now() - this.askedAt < ASK_AGAIN_MS) return;
    this.seen = seen;
    void this.ask();
  }

  private async ask(): Promise<void> {
    const hass = this.host.hass;
    if (!hass) return;
    this.asking = true;
    this.askedAt = Date.now();
    try {
      const view = alarmsOf(await hass.callWS<unknown>({ type: "vtherm_smart_boiler/alarms" }));
      this.retry.done("alarms");
      this.state = { kind: "ready", view };
    } catch (err) {
      if (!this.retry.dropped(err, "alarms", () => this.ask())) {
        this.state =
          errorInfo(err).code === "not_running"
            ? { kind: "not_running" }
            : { kind: "error", message: errorText(err, hass.language) };
      }
    } finally {
      this.asking = false;
      this.host.requestUpdate();
    }
  }
}

const SPINNER = html`<ha-spinner size="small" aria-hidden="true"></ha-spinner>`;

/** What every widget shares: the dashboard's tile spacing and title, a spinner under it while it
 * waits, the theme's colours for the marks — each with Home Assistant's own as its fallback, so a
 * mark shows the same where a page lacks the theme (the browser tests' fake Home Assistant). */
const WIDGET_STYLES = css`
  :host {
    display: block;
    box-sizing: border-box;
    min-width: 0;
    padding: 16px;
    color: var(--primary-text-color);
  }
  h3 {
    margin: 0 0 8px;
    font-size: 1rem;
    font-weight: 600;
    line-height: 1.3;
    color: var(--primary-text-color);
    overflow-wrap: anywhere;
  }
  .waiting {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 40px;
    color: var(--secondary-text-color);
  }
  .muted {
    color: var(--secondary-text-color);
  }
  .small {
    font-size: 13px;
  }
  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
  .mark {
    flex: none;
    display: inline-grid;
    place-items: center;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    font-size: 12px;
    font-weight: 700;
    color: var(--text-primary-color, #fff);
    background: var(--disabled-color, var(--secondary-text-color, #727272));
  }
  .mark.alarm {
    background: var(--error-color, #db4437);
  }
  .mark.warning,
  .mark.problem {
    background: var(--warning-color, #ffa600);
  }
  .mark.ok,
  .mark.well {
    background: var(--success-color, #43a047);
  }
  .error {
    color: var(--error-color, #db4437);
  }
`;

// ------------------------------------------------------------------- alarms and warnings

const CHECK_MARKS: Record<CheckPoint["state"], string> = {
  ok: "✓",
  problem: "!",
  unknown: "?",
  off: "–",
  not_set_up: "–",
};

/** The boiler's alarms and warnings, first on the Overview and the whole width: a summary, the
 * alarms on above the warnings — each unfolding in place to why —, the ones that cannot be
 * judged now, and the check points. */
export class DashboardAlarms extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { attribute: false },
    open: { state: true },
    texts: { state: true },
  };

  declare hass?: HomeAssistant;
  declare narrow: boolean;
  /** The alarms unfolded into their why, by key. */
  declare open: ReadonlySet<string>;
  /** The plugin's own texts — its entities' names and states — in the user's language. */
  declare texts: Localize | null;
  private textsFor = "";
  private readonly feed = new AlarmsFeed(this);

  constructor() {
    super();
    this.narrow = false;
    this.open = new Set();
    this.texts = null;
  }

  protected willUpdate(): void {
    followUnit(this.hass); // Home Assistant's unit, before anything renders (I14.13)
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.textsFor !== hass.language) {
      this.textsFor = hass.language;
      hass.loadBackendTranslation("entity", DOMAIN).then(
        (texts) => (this.texts = texts),
        () => (this.texts = null),
      );
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  /** The page's text for `key`, else `null`. */
  private known(key: string, values?: Record<string, string>): string | null {
    const text = this.t(key, values);
    return text === key ? null : text;
  }

  /** The user's language for numbers and dates. Not `language`: the dashboard sets a prop of
   * that name on the element, which a getter alone would refuse (F33). */
  private get userLanguage(): string {
    return this.hass?.locale?.language ?? this.hass?.language ?? "en";
  }

  private alarmName(key: string, entityId?: string | null): string {
    const friendly = entityId ? this.hass?.states[entityId]?.attributes.friendly_name : undefined;
    return entityText(this.texts, "binary_sensor", key, "name", typeof friendly === "string" ? friendly : key);
  }

  private signalName(signal: string): string {
    return entityText(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${signal}`, signal);
  }

  private toggle(key: string): void {
    const open = new Set(this.open);
    if (open.has(key)) open.delete(key);
    else open.add(key);
    this.open = open;
  }

  render() {
    const heading = html`<h3>${this.t("dashboard.widget.alarms.title")}</h3>`;
    const feed = this.feed.state;
    switch (feed.kind) {
      case "loading":
        return html`${heading}<div class="waiting" role="status">${SPINNER}<span>${this.t("panel.loading")}</span></div>`;
      case "not_running":
        return html`${heading}<p class="muted">${this.t("panel.not_running")}</p>`;
      case "error":
        return html`${heading}<p class="error" role="alert">${this.t("panel.error", { message: feed.message })}</p>`;
      case "ready":
        return html`${heading}${this.content(feed.view)}`;
    }
    return nothing;
  }

  private content(view: AlarmsView): TemplateResult {
    const unknown = view.unknown.map((key) => this.alarmName(key)).join(", ");
    return html`
      ${this.summary(view)}
      ${view.alarms.length ? html`<ul class="alarms">${view.alarms.map((alarm) => this.alarmRow(alarm))}</ul>` : nothing}
      ${unknown ? html`<p class="muted small">${this.t("dashboard.widget.alarms.unknown_alarms", { names: unknown })}</p>` : nothing}
      <h4 class="muted small">${this.t("dashboard.widget.alarms.checks")}</h4>
      <ul class="checks">
        ${view.checks.map((check) => this.checkRow(check))}
      </ul>
    `;
  }

  private summary(view: AlarmsView): TemplateResult {
    const kind = summaryOf(view);
    const { alarms, warnings } = counts(view);
    const text =
      kind === "alarm" || kind === "warning"
        ? this.t("dashboard.widget.alarms.summary_counts", { alarms: String(alarms), warnings: String(warnings) })
        : this.t(`dashboard.widget.alarms.summary_${kind}`);
    const mark = kind === "well" ? "✓" : kind === "unknown" ? "?" : "!";
    const markKind = kind === "attention" ? "problem" : kind;
    return html`<p class="summary ${kind}" role="status">
      <span class="mark ${markKind}" aria-hidden="true">${mark}</span><span>${text}</span>
    </p>`;
  }

  private alarmRow(alarm: AlarmNow): TemplateResult {
    const open = this.open.has(alarm.key);
    const id = `why-${alarm.key}`;
    return html`<li class="alarm ${alarm.level}" data-key=${alarm.key}>
      <div class="line">
        <span class="mark ${alarm.level}" aria-hidden="true">!</span>
        <span class="name">${this.alarmName(alarm.key, alarm.entity_id)}</span>
        <span class="chip ${alarm.level}">${this.t(`checks.severity_${alarm.level}`)}</span>
        <button class="why" aria-expanded=${open ? "true" : "false"} aria-controls=${id} @click=${() => this.toggle(alarm.key)}>
          ${this.t("dashboard.widget.alarms.why")}
        </button>
      </div>
      ${open ? this.whyPart(alarm, id) : nothing}
    </li>`;
  }

  /** Why the alarm is on, in the plugin's own words: what it watches, why it is held, what it
   * found, its limit, since when, and the evidence it kept. */
  private whyPart(alarm: AlarmNow, id: string): TemplateResult {
    const key = alarm.key;
    const lines = [
      this.known(`journal.about_${key}`),
      alarm.reason ? entityText(this.texts, "binary_sensor", key, `state_attributes.reason.state.${alarm.reason}`, "") : "",
      alarm.finding
        ? (this.known(`why.finding_${alarm.finding}`) ??
          entityText(this.texts, "binary_sensor", key, `state_attributes.status.state.${alarm.finding}`, alarm.finding))
        : "",
      this.limitLine(alarm),
      alarm.since != null
        ? this.t("dashboard.widget.alarms.since", {
            time: momentLabel(alarm.since * 1000, this.userLanguage, profileZone(this.hass)),
          })
        : "",
    ].filter((line): line is string => Boolean(line));
    const words: WhyWords = {
      language: this.userLanguage,
      timeZone: profileZone(this.hass),
      t: (k, values) => this.t(k, values),
    };
    const facts = alarm.why ? splitFacts(alarm.why).told : [];
    return html`<div class="why-part" id=${id}>
      ${lines.map((line) => html`<p>${line}</p>`)}
      ${facts.length
        ? html`<dl class="facts">
            ${facts.map(
              (fact) => html`<div>
                <dt>${factLabel(fact, words)}</dt>
                <dd>${factValue(fact, words, alarm.why?.rows ?? [])}</dd>
              </div>`,
            )}
          </dl>`
        : nothing}
      ${!lines.length && !facts.length ? html`<p class="muted">${this.t("dashboard.widget.alarms.why_none")}</p>` : nothing}
    </div>`;
  }

  private limitLine(alarm: AlarmNow): string {
    if (alarm.limit == null) return "";
    const name = entityText(this.texts, "binary_sensor", alarm.key, "state_attributes.limit.name", "");
    return name ? `${name}: ${formatNumber(alarm.limit, this.userLanguage, alarm.limit % 1 === 0 ? 0 : 1)}` : "";
  }

  private checkRow(check: CheckPoint): TemplateResult {
    return html`<li class="check" data-key=${check.key}>
      <span class="mark ${check.state}" aria-hidden="true">${CHECK_MARKS[check.state] ?? "?"}</span>
      <span class="what">
        <span class="label">${this.t(`dashboard.widget.alarms.check_${check.key}`)}</span>
        <span class="muted small">${this.checkDetail(check)}</span>
      </span>
      <span class="sr">${this.t(`dashboard.widget.alarms.state_${check.state}`)}</span>
    </li>`;
  }

  /** A check point in words: what it names where it names something, else its state. */
  private checkDetail(check: CheckPoint): string {
    const names = (list: string[]) => list.map((code) => this.signalName(code)).join(", ");
    const { key, state, codes } = check;
    if (key === "pressure" && state !== "not_set_up") {
      const value = check.value == null ? "—" : `${formatNumber(check.value, this.userLanguage, 1)} bar`;
      const raised = codes.map((code) => this.alarmName(code)).join(", ");
      return raised ? `${value} · ${raised}` : value;
    }
    if (key === "control" && codes.length) {
      return entityText(this.texts, "sensor", "control_state", `state.${codes[0]}`, codes[0]);
    }
    if (key === "verdict" && codes.length) {
      return entityText(this.texts, "sensor", "verdict", `state.${codes[0]}`, codes[0]);
    }
    if (state === "not_set_up") return key === "control" ? this.t("status.monitoring") : this.t("dashboard.widget.alarms.not_set_up");
    if (state === "unknown") return this.t("checks.not_known");
    if (key === "link") {
      return state === "ok"
        ? this.t("dashboard.widget.alarms.link_ok")
        : [this.t("dashboard.widget.alarms.link_lost"), names(codes)].filter(Boolean).join(": ");
    }
    if (state === "problem" && codes.length) return names(codes);
    if (key === "signals" && state === "ok") return this.t("dashboard.widget.alarms.signals_ok");
    if (key === "boiler_fault" && state === "ok") return this.t("dashboard.widget.alarms.boiler_fault_ok");
    return this.t(`dashboard.widget.alarms.state_${state}`);
  }

  static styles = [
    WIDGET_STYLES,
    css`
      .summary {
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 0 0 8px;
        font-weight: 600;
      }
      .summary.alarm {
        color: var(--error-color, #db4437);
      }
      .summary.warning,
      .summary.attention {
        color: var(--warning-color, #ffa600);
      }
      .summary.well {
        color: var(--success-color, #43a047);
      }
      ul {
        list-style: none;
        margin: 0;
        padding: 0;
      }
      .alarms > li {
        border-top: 1px solid var(--divider-color);
        padding: 6px 0;
      }
      .line {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 10px;
      }
      .name {
        flex: 1 1 140px;
        min-width: 0;
        overflow-wrap: anywhere;
      }
      .chip {
        flex: none;
        font-size: 12px;
        font-weight: 500;
        padding: 2px 8px;
        border-radius: 999px;
        border: 1px solid currentColor;
        white-space: nowrap;
      }
      .chip.alarm {
        color: var(--error-color, #db4437);
      }
      .chip.warning {
        color: var(--warning-color, #ffa600);
      }
      button.why {
        appearance: none;
        border: 0;
        background: transparent;
        color: var(--primary-color);
        font: inherit;
        font-weight: 600;
        min-height: 32px;
        padding: 0 6px;
        border-radius: 6px;
        cursor: pointer;
      }
      button.why:focus-visible {
        outline: 2px solid var(--primary-color);
        outline-offset: 2px;
      }
      .why-part {
        margin: 4px 0 4px 30px;
        font-size: 13px;
        color: var(--secondary-text-color);
      }
      .why-part p {
        margin: 2px 0;
      }
      .facts {
        display: grid;
        gap: 2px;
        margin: 4px 0 0;
      }
      .facts div {
        display: flex;
        flex-wrap: wrap;
        gap: 0 8px;
      }
      .facts dt::after {
        content: ":";
      }
      .facts dd {
        margin: 0;
        color: var(--primary-text-color);
        font-variant-numeric: tabular-nums;
      }
      h4 {
        margin: 10px 0 4px;
        font-weight: 500;
      }
      .checks {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 8px 16px;
      }
      .check {
        display: flex;
        align-items: flex-start;
        gap: 8px;
        min-width: 0;
      }
      .check .mark {
        margin-top: 1px;
      }
      .what {
        display: flex;
        flex-direction: column;
        min-width: 0;
        overflow-wrap: anywhere;
      }
    `,
  ];
}

// ------------------------------------------------------------------- the installation's widgets

/** A widget that reads the installation: its heading and a spinner while it waits, then what
 * the dashboard's view draws (`DashboardView`). */
class WidgetView extends DashboardView {
  /** The heading shown while the installation is read: the one the part draws itself once it
   * is shown, so nothing moves. */
  protected waitingHeading(): string {
    return "";
  }

  render() {
    if (this.load.kind !== "loading") return super.render();
    const heading = this.waitingHeading();
    return html`${heading ? html`<h3>${heading}</h3>` : nothing}
      <div class="waiting" role="status">${SPINNER}<span>${this.t("panel.loading")}</span></div>`;
  }

  // One sheet, as the view's own is (a subclass's styles keep its type).
  static styles = css`
    ${DashboardView.styles}
    ${WIDGET_STYLES}
  `;
}

/** Boiler now, the whole width after VT's central-boiler power and as tall as what it shows:
 * whether the boiler heats, control's state and the alarms' count on the left; the burner, the
 * water, the curve's water now, outdoors, the pressure and hot water in one line beside them —
 * under them on a phone. The overview's own status and tiles (`live.ts`), so the widget and the
 * page say the same. */
export class DashboardBoilerNow extends WidgetView {
  private readonly feed = new AlarmsFeed(this);

  protected waitingHeading(): string {
    return this.t("dashboard.widget.boiler_now.title");
  }

  /** The user's language for numbers and dates. Not `language`: the dashboard sets a prop of
   * that name on the element, which a getter alone would refuse (F33). */
  private get userLanguage(): string {
    return this.hass?.locale?.language ?? this.hass?.language ?? "en";
  }

  private entity(id: string | null | undefined): HassEntity | undefined {
    return id ? this.hass?.states[id] : undefined;
  }

  /** The values shown, each only where its entity is picked; "—" where it is not known. */
  private values(installation: Installation, tiles: ReturnType<typeof liveView>["tiles"]): [string, string, string][] {
    const t = (key: string) => this.t(key);
    const lang = this.userLanguage;
    const tile = (key: string) => tiles.find((found) => found.key === key)?.value;
    const signals = installation.signals;
    const rows: [string, string, string | undefined][] = [];
    if (signals.modulation) {
      const value = numberOf(this.entity(signals.modulation)?.state);
      rows.push(["modulation", t("dashboard.widget.boiler_now.modulation"), value == null ? "—" : `${formatNumber(value, lang, 0)} %`]);
    }
    rows.push(["flow", t("tiles.flow"), tile("flow")], ["return", t("tiles.return"), tile("return")]);
    const curve = installation.entities.curve_water_now;
    if (curve) {
      rows.push(["curve", t("dashboard.widget.boiler_now.curve"), formatTemperature(entityCelsius(this.entity(curve)), lang)]);
    }
    rows.push(["outdoor", t("tiles.outdoor"), tile("outdoor")]);
    if (signals.pressure) rows.push(["pressure", t("dashboard.widget.boiler_now.pressure"), this.pressure(signals.pressure)]);
    if (signals.dhw_active && hotWaterShown(installation)) {
      const state = this.entity(signals.dhw_active)?.state;
      const text =
        state === "on"
          ? t("dashboard.widget.boiler_now.hot_water_on")
          : state === "off"
            ? t("dashboard.widget.boiler_now.hot_water_off")
            : "—";
      rows.push(["hot_water", t("dashboard.widget.boiler_now.hot_water"), text]);
    }
    return rows.filter((row): row is [string, string, string] => row[2] !== undefined);
  }

  /** The pressure as Home Assistant shows the user's own entity, in its own unit. */
  private pressure(entityId: string): string {
    const entity = this.entity(entityId);
    const value = numberOf(entity?.state);
    if (!entity || value == null) return "—";
    const unit = entity.attributes.unit_of_measurement;
    return this.hass?.formatEntityState?.(entity) ?? `${formatNumber(value, this.userLanguage, 1)}${typeof unit === "string" ? ` ${unit}` : ""}`;
  }

  private alarmsLine(): TemplateResult | typeof nothing {
    const feed = this.feed.state;
    if (feed.kind !== "ready") return nothing;
    const kind = summaryOf(feed.view);
    const { alarms, warnings } = counts(feed.view);
    const any = alarms + warnings > 0;
    const text = any
      ? this.t("dashboard.widget.alarms.summary_counts", { alarms: String(alarms), warnings: String(warnings) })
      : this.t("dashboard.widget.boiler_now.no_alarm");
    const markKind = any ? kind : "well";
    return html`<p class="alarms-line ${markKind}">
      <span class="mark ${markKind}" aria-hidden="true">${any ? "!" : "✓"}</span><span>${text}</span>
    </p>`;
  }

  protected content(installation: Installation) {
    const hass = this.hass as HomeAssistant;
    const { status, tiles } = liveView({
      installation,
      states: hass.states,
      language: this.userLanguage,
      t: (key, values) => this.t(key, values),
      stateText: (entity) => hass.formatEntityState?.(entity) ?? entity.state,
    });
    return html`
      <h3>${this.t("dashboard.widget.boiler_now.title")}</h3>
      <div class="now">
        <div class="state">
          <div class="status">
            <span class="flame ${status.heat}" aria-hidden="true">
              <svg viewBox="0 0 24 24"><path d=${FLAME_PATH}></path></svg>
            </span>
            <span class="words">
              <strong>${this.t(`status.heat_${status.heat}`)}</strong>
              <span class="muted small">${this.t("dashboard.widget.boiler_now.control")}: ${status.title}</span>
            </span>
          </div>
          ${this.alarmsLine()}
        </div>
        <dl class="values">
          ${this.values(installation, tiles).map(
            ([key, label, value]) => html`<div class="value-row" data-key=${key}>
              <dt class="muted small">${label}</dt>
              <dd>${value}</dd>
            </div>`,
          )}
        </dl>
      </div>
    `;
  }

  static styles = css`
    ${WidgetView.styles}
    /* The state and the values side by side; the values under the state where the two do not fit
       (a phone). */
      .now {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px 32px;
      }
      .state {
        flex: 0 1 auto;
        min-width: 0;
      }
      .status {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .words {
        display: flex;
        flex-direction: column;
        min-width: 0;
      }
      .flame {
        flex: none;
        display: grid;
        place-items: center;
        width: 40px;
        height: 40px;
        border-radius: 50%;
        color: var(--disabled-color, var(--secondary-text-color, #727272));
      }
      .flame.called,
      .flame.burning {
        color: var(--state-climate-heat-color, #ff8100);
      }
      .flame svg {
        width: 26px;
        height: 26px;
        fill: none;
        stroke: currentColor;
        stroke-width: 2;
        stroke-linejoin: round;
      }
      .flame.burning svg {
        fill: currentColor;
      }
      /* One line where there is room; a label on two lines keeps its value on the line of the
         others. */
      .values {
        flex: 1 1 480px;
        min-width: 0;
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(96px, 1fr));
        align-items: end;
        gap: 8px 12px;
        margin: 0;
      }
      .value-row {
        min-width: 0;
        overflow-wrap: anywhere;
      }
      dd {
        margin: 0;
        font-size: 18px;
        font-weight: 600;
        font-variant-numeric: tabular-nums;
      }
      /* Under the flame and the words: its mark centred under the flame, its words in line with
         the state's. */
      .alarms-line {
        display: flex;
        align-items: center;
        gap: 22px;
        margin: 8px 0 0;
        padding-inline-start: 10px;
      }
      .alarms-line.alarm {
        color: var(--error-color, #db4437);
      }
      .alarms-line.warning {
        color: var(--warning-color, #ffa600);
      }
  `;
}

/** The installation, the whole width: the page's own schematic, without its box, in its compact
 * variant for a widget (U4). */
export class DashboardInstallation extends WidgetView {
  protected waitingHeading(): string {
    return this.t("schematic.title");
  }

  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-schematic
      plain
      compact
      .hass=${this.hass}
      .installation=${installation}
    ></vtherm-smart-boiler-schematic>`;
  }
}

/** The last 24 h, the whole width: the page's own day, read from the recorder as the overview
 * reads it, without its box. */
export class DashboardDay extends WidgetView {
  protected waitingHeading(): string {
    return this.t("range.heading.last_24h");
  }

  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-overview
      plain
      .parts=${["timeline"]}
      .hass=${this.hass}
      .installation=${installation}
    ></vtherm-smart-boiler-overview>`;
  }
}

const ELEMENTS: [string, CustomElementConstructor][] = [
  [ALARMS_WIDGET_TAG, DashboardAlarms],
  [BOILER_NOW_WIDGET_TAG, DashboardBoilerNow],
  [INSTALLATION_WIDGET_TAG, DashboardInstallation],
  [DAY_WIDGET_TAG, DashboardDay],
];
for (const [tag, element] of ELEMENTS) {
  if (!customElements.get(tag)) customElements.define(tag, element);
}
