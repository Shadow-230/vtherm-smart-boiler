// The plugin's widgets on the VTherm Dashboard's Overview (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, "The screens", VD3): the boiler's alarms and warnings, Boiler now
// with the installation's drawing (plan-b-dashboard-boiler-now.md), the heating curve
// (plan-w57-dashboard-curve.md, the page's own curve card, view-only) and the last 24 h. They live in the page's module, as the dashboard's views
// do (`dashboard-views.ts`), each defined once behind `customElements.get`. The dashboard draws
// the card around each and hands it its props — `hass`, `narrow`, `language` … (T1,
// `dashboard/mount.test.ts`), each of which an element must accept: a widget reads what it needs
// itself — the plugin's alarms (`vtherm_smart_boiler/alarms`) and its installation — and draws
// no card or border of its own, "—" for a value it cannot read, and the theme's colours. Inside
// the dashboard's card it keeps the inner spacing and the title of the dashboard's own tiles
// (its `vtherm-widget-card`, 0.3.1: 16 px all round, a 1rem title in semi-bold), which the host
// leaves to each widget. Each only shows; none changes anything. W38: the last 24 h holds the
// burner's modulation at its bottom where a modulation signal is picked.
import { LitElement, css, html, nothing, type ReactiveController, type TemplateResult } from "lit";
import {
  alarmsOf,
  counts,
  shortfallText,
  summaryOf,
  type AlarmNow,
  type AlarmsView,
  type CheckPoint,
  type Summary,
} from "./alarms";
import { circuitSettings } from "./circuit-groups";
import { DashboardView } from "./dashboard-views";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, CURVE_WIDGET_TAG, DAY_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { errorInfo, errorText } from "./errors";
import { formatDifference, formatNumber, formatTemperature, numberOf, pickedId } from "./format";
import { hotWaterShown } from "./hot-water";
import type { CircuitState } from "./boiler-now";
import { controlStateText, heatWords, liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { isMixing, mixingFor, mixingNow, mixingValues, ownWater, waterReading } from "./mixing";
import "./overview";
import { Reconnect } from "./reconnect";
import { circuitFed, circuitWords, schematicView, viewBoxOf, type WaterNow } from "./schematic";
import { drawingSize, WIDGET_SCALE } from "./schematic-card";
import { sentSetpoint, sentWhyText, type SentSetpoint } from "./sent-setpoint";
import { DOMAIN, circuitsFound, entityText, outdoorSilenceLines, type Localize } from "./status";
import { profileZone, userLocale } from "./time";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { entityCelsius, followUnit } from "./units";
import { roomsHeldOpen, valveLockLines } from "./valves";
import { factLabel, factValue, momentLabel, splitFacts, type WhyWords } from "./why";

const FLAME_PATH =
  "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";

/** The schematic names its circuits on the drawing only in a card wider than 480 px
 * (`schematic-card.ts`): Boiler now's drawing column is at least this wide beside the groups —
 * and at most WIDEST_DRAWING_PX, the size the page draws two or three circuits at (the owner,
 * 2026-12-13: the same drawing here as on the dashboard's Smart Boiler tab). */
const NAMED_DRAWING_PX = 500;
const WIDEST_DRAWING_PX = 820;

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
    return userLocale(this.hass);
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
    // I31.10: a trend short of samples says which window lacks how many.
    const unknown = view.unknown
      .map((key) => {
        const short = view.shortfalls[key];
        const name = this.alarmName(key);
        return short ? `${name} (${shortfallText((k, v) => this.t(k, v), key, short)})` : name;
      })
      .join(", ");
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
        : this.summaryText(kind, view);
    const mark = kind === "well" ? "✓" : kind === "unknown" ? "?" : "!";
    const markKind = kind === "attention" ? "problem" : kind;
    return html`<p class="summary ${kind}" role="status">
      <span class="mark ${markKind}" aria-hidden="true">${mark}</span><span>${text}</span>
    </p>`;
  }

  /** I31.2 (the owner, 2026-12-11): with no alarm on, the summary says where to look — each check
   * point that needs a look with what it found, else each that cannot be checked now; the
   * alarms that cannot be judged are listed below it. */
  private summaryText(kind: Summary, view: AlarmsView): string {
    const label = (check: CheckPoint) => this.t(`dashboard.widget.alarms.check_${check.key}`);
    if (kind === "attention") {
      const names = view.checks
        .filter((check) => check.state === "problem")
        .map((check) => `${label(check)} (${this.checkDetail(check)})`)
        .join("; ");
      return this.t("dashboard.widget.alarms.summary_attention", { names });
    }
    if (kind === "unknown") {
      const names = view.checks.filter((check) => check.state === "unknown").map(label).join(", ");
      if (names) return this.t("dashboard.widget.alarms.summary_unknown_checks", { names });
    }
    return this.t(`dashboard.widget.alarms.summary_${kind}`);
  }

  private alarmRow(alarm: AlarmNow): TemplateResult {
    const open = this.open.has(alarm.key);
    const id = `why-${alarm.key}`;
    // W21: which outdoor sensor is silent and the rooms VT has cut so far, told without "Why?".
    const silence = outdoorSilenceLines((k, v) => this.t(k, v), this.hass?.states ?? {}, alarm.key, alarm.entity_id);
    // W61: the rooms without heat, the valves and the circuits the lock names.
    const lock = valveLockLines((k, v) => this.t(k, v), this.hass?.states ?? {}, alarm.key, alarm.entity_id);
    return html`<li class="alarm ${alarm.level}" data-key=${alarm.key}>
      <div class="line">
        <span class="mark ${alarm.level}" aria-hidden="true">!</span>
        <span class="name">${this.alarmName(alarm.key, alarm.entity_id)}</span>
        <span class="chip ${alarm.level}">${this.t(`checks.severity_${alarm.level}`)}</span>
        <button class="why" aria-expanded=${open ? "true" : "false"} aria-controls=${id} @click=${() => this.toggle(alarm.key)}>
          ${this.t("dashboard.widget.alarms.why")}
        </button>
      </div>
      ${silence.map((line) => html`<p class="found muted small">${line}</p>`)}
      ${lock.map((line) => html`<p class="found muted small">${line}</p>`)}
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
        ? (circuitsFound(this.texts, key, alarm.finding) ??
          this.known(`why.finding_${alarm.finding}`) ??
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
      return controlStateText(
        codes[0],
        entityText(this.texts, "sensor", "control_state", `state.${codes[0]}`, codes[0]),
        (key, values) => this.t(key, values),
      );
    }
    if (key === "verdict" && codes.length) {
      // I31.2: worth a look names, after its verdict, the problems the diagnosis found.
      const verdict = entityText(this.texts, "sensor", "verdict", `state.${codes[0]}`, codes[0]);
      const found = codes
        .slice(1)
        .map((code) => entityText(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${code}`, code));
      return found.length ? `${verdict}: ${found.join(", ")}` : verdict;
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
      .found {
        margin: 2px 0 2px 30px;
        overflow-wrap: anywhere;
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

/** A circuit as Boiler now names it: its name, how it is fed, what it does now (R4: only "heat"
 * says it takes the heating water, `active`), and its rooms, each once, with whether it calls
 * (`null`: not known). */
export interface CircuitNow {
  id: string;
  name: string;
  fed: string;
  state: CircuitState;
  active: boolean;
  /** `heldOpen` (W9): no call, but a valve of it is held open for the boiler's pump; absent else. */
  rooms: { name: string; calls: boolean | null; heldOpen?: true }[];
  /** I28.5: a mixing valve the plugin runs that needs the user's eye — closed for safety, not
   * closing, a write that failed — in words; absent otherwise. */
  warning?: string;
  /** I29.4, I30: the circuit's water now as figures ("—" where not known): its supply — a mixing
   * valve the plugin runs: its mixed water — and its return, and that valve's setpoint; only where
   * they are its own — a straight circuit's otherwise are the boiler's, in the water group. */
  figures?: { key: "mixed" | "supply" | "return" | "setpoint"; value: string }[];
  /** I29.4, W32: what the circuit's water follows, in words, where the house has any water beyond
   * the main curve's: the main curve, a curve of its own or fixed water, as the user answered;
   * absent where that is not known (`circuit-groups.ts`). */
  setting?: string;
  /** W32: the same of the floor rooms sharing the circuit, where their water is another. */
  floorSetting?: string;
  /** W32 (R8): the boiler's water is set for this circuit, or its floor rooms, now, or held for
   * it after the last call; absent otherwise. */
  waterNow?: WaterNow;
}

/** The circuits now, in the settings' order: the drawing's own (`schematicView`) — its names,
 * the circuits taking water —, each with its rooms by the names the plugin gives them (one a
 * parent drives once, under the parent's name) and, where the plugin lists the thermostats
 * calling, which call. */
export function circuitsNow(inputs: LiveInputs): CircuitNow[] {
  const { installation, states, language, t } = inputs;
  const calling = states[installation.entities.demand_count ?? ""]?.attributes.calling_zones;
  const callingZones = Array.isArray(calling) ? new Set(calling.filter((z): z is string => typeof z === "string")) : null;
  const names = installation.room_names ?? {};
  // W9: as the drawing has it, a room on two circuits marked under neither; read only now — a past
  // moment does not hold which valves were held open.
  const heldRooms = inputs.past === true ? new Set<string>() : roomsHeldOpen(installation, states);
  const drives = mixingNow(states[installation.entities.control_state ?? ""]);
  const main = mainCurveWords(inputs);
  return schematicView(inputs).circuits.map((drawn) => {
    const circuit = installation.circuits.find((c) => c.id === drawn.id);
    const zones = circuit?.zones ?? [];
    const rooms = new Map<string, boolean | null>();
    const held = new Set<string>();
    for (const zone of zones) {
      const name = names[zone.entity_id] ?? zone.entity_id;
      if (heldRooms.has(zone.entity_id)) held.add(name);
      const calls = callingZones ? callingZones.has(zone.entity_id) : null;
      const before = rooms.get(name);
      rooms.set(name, before === true || calls === true ? true : (calls ?? before ?? null));
    }
    const warning = drawn.mixing?.warning ?? drawn.second?.warning;
    // I29.4: a mixing circuit — its kind and its valve's state in words, its mixed water and
    // setpoint as figures. W32: what every circuit's water follows, and its floor rooms'.
    let fed = circuitFed(drawn, language, t);
    let figures: CircuitNow["figures"];
    const setting = circuit
      ? circuitSettings(circuit, installation, main, language, t)
      : { water: null, floor: null };
    const back = circuit?.return_sensor ? formatTemperature(waterReading(states, circuit.return_sensor), language) : null;
    if (circuit && isMixing(circuit)) {
      const values = mixingValues(circuit, states, mixingFor(drives, circuit.id));
      fed = [t("mixing.kind"), values.state ? t(`mixing.short_${values.state}`) : null].filter(Boolean).join(" · ");
      figures = [
        { key: "mixed", value: formatTemperature(values.mixed, language) },
        ...(back == null ? [] : [{ key: "return" as const, value: back }]),
        { key: "setpoint", value: formatTemperature(values.setpoint, language) },
      ];
    } else if (circuit && (circuit.supply_sensor || circuit.return_sensor) && ownWater(circuit)) {
      // I30: a circuit's own flow and return; a straight one without its own shows none — they
      // are the boiler's, in the water group beside (the owner, 2026-12-11: no duplicates).
      const supply = circuit.supply_sensor ? formatTemperature(waterReading(states, circuit.supply_sensor), language) : null;
      figures = [
        ...(supply == null ? [] : [{ key: "supply" as const, value: supply }]),
        ...(back == null ? [] : [{ key: "return" as const, value: back }]),
      ];
    }
    return {
      id: drawn.id,
      name: drawn.name,
      fed,
      state: drawn.state,
      active: drawn.active,
      // A room with another thermostat that calls, calls.
      rooms: [...rooms].map(([name, calls]) => ({
        name,
        calls,
        ...(held.has(name) && calls !== true ? { heldOpen: true as const } : {}),
      })),
      ...(warning ? { warning } : {}),
      ...(figures ? { figures } : {}),
      ...(setting.water ? { setting: setting.water } : {}),
      ...(setting.floor ? { floorSetting: setting.floor } : {}),
      ...(drawn.waterNow ? { waterNow: drawn.waterNow } : {}),
    };
  });
}

/** I29.4: the main curve's slope and shift in words; `null` without a curve or with a value that
 * is no number. */
function mainCurveWords(inputs: LiveInputs): string | null {
  const curve = inputs.installation.curve;
  const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
  if (!curve || !finite(curve.slope) || !finite(curve.shift)) return null;
  return inputs.t("mixing.main_curve", {
    slope: formatNumber(curve.slope, inputs.language, 2),
    shift: formatDifference(curve.shift, inputs.language, 1),
  });
}

/** Boiler now, the whole width after VT's central-boiler power, as tall as what it shows: the
 * installation's drawing on the left — the page's own schematic without its heading, drawn larger
 * than on the page so its words read (WIDGET_SCALE) —, and beside it what the boiler does now in
 * four groups: the boiler (whether it heats, control's state, the burner, the curve's water now,
 * the alarms' count), the water (flow, return, pressure, hot water), outdoors and the rooms
 * calling, and the circuits with their rooms. One card for
 * both, so no value shows twice and a wide screen is not left empty (the owner, 2026-12-07,
 * option 1); on a phone the groups go under the drawing. The overview's own status and tiles
 * (`live.ts`), so the widget and the page say the same. */
export class DashboardBoilerNow extends WidgetView {
  static properties = { ...WidgetView.properties, texts: { state: true } };

  /** The plugin's own texts — its entities' states — in the user's language: the Heat call's reasons
   * for the line that says why the boiler stands (W45). `null` until they are loaded, or where
   * Home Assistant gives none: the line then stays as without a reason. */
  declare texts: Localize | null;
  private textsFor = "";
  private readonly feed = new AlarmsFeed(this);

  constructor() {
    super();
    this.texts = null;
  }

  protected willUpdate(): void {
    super.willUpdate();
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.textsFor !== hass.language) {
      this.textsFor = hass.language;
      hass.loadBackendTranslation("entity", DOMAIN).then(
        (texts) => (this.texts = texts),
        () => (this.texts = null),
      );
    }
  }

  protected waitingHeading(): string {
    return this.t("dashboard.widget.boiler_now.title");
  }

  /** The user's language for numbers and dates. Not `language`: the dashboard sets a prop of
   * that name on the element, which a getter alone would refuse (F33). */
  private get userLanguage(): string {
    return userLocale(this.hass);
  }

  private entity(id: string | null | undefined): HassEntity | undefined {
    return id ? this.hass?.states[id] : undefined;
  }

  /** The values shown, by key, each only where its entity is picked; "—" where it is not known. */
  private values(
    installation: Installation,
    tiles: ReturnType<typeof liveView>["tiles"],
    sent: SentSetpoint | null,
  ): Map<string, [string, string]> {
    const t = (key: string, values?: Record<string, string>) => this.t(key, values);
    const lang = this.userLanguage;
    const tile = (key: string) => tiles.find((found) => found.key === key)?.value;
    const signals = installation.signals;
    const rows: [string, string, string | undefined][] = [];
    if (pickedId(signals.modulation)) {
      const value = numberOf(this.entity(signals.modulation)?.state);
      rows.push(["modulation", t("dashboard.widget.boiler_now.modulation"), value == null ? "—" : `${formatNumber(value, lang, 0)} %`]);
    }
    const curve = installation.entities.curve_water_now;
    if (curve) {
      rows.push(["curve", t("dashboard.widget.boiler_now.curve"), formatTemperature(entityCelsius(this.entity(curve)), lang)]);
    }
    if (sent) rows.push(["sent", t("dashboard.widget.boiler_now.sent"), formatTemperature(sent.value, lang)]);
    rows.push(["flow", t("tiles.flow"), tile("flow")], ["return", t("tiles.return"), tile("return")]);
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
    rows.push(["outdoor", t("tiles.outdoor"), tile("outdoor")]);
    const rooms = tile("rooms");
    if (rooms !== undefined) {
      // How many call of how many the plugin counts — each room once, by its name.
      const total = new Set(
        installation.circuits.flatMap((c) => c.zones.map((z) => installation.room_names?.[z.entity_id] ?? z.entity_id)),
      ).size;
      const value =
        rooms === "—" || !total
          ? rooms
          : t("dashboard.widget.boiler_now.rooms_of", { calling: rooms, total: formatNumber(total, lang, 0) });
      rows.push(["rooms", t("dashboard.widget.boiler_now.rooms_calling"), value]);
    }
    const out = new Map<string, [string, string]>();
    for (const [key, label, value] of rows) if (value !== undefined) out.set(key, [label, value]);
    return out;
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
    // Broken only between its parts ("Alarms: 1 ·" | "Warnings: 0"), never inside one.
    const parts = text.split(" · ");
    return html`<p class="alarms-line ${markKind}">
      <span class="mark ${markKind}" aria-hidden="true">${any ? "!" : "✓"}</span
      ><span
        >${parts.map(
          (part, i) => html`<span class="nobreak">${part}${i < parts.length - 1 ? " ·" : ""}</span>${i < parts.length - 1 ? " " : ""}`,
        )}</span
      >
    </p>`;
  }

  /** Label-and-value pairs of the keys given, in that order, those shown only. */
  private pairs(values: Map<string, [string, string]>, keys: string[]): TemplateResult | typeof nothing {
    const shown = keys.filter((key) => values.has(key));
    if (!shown.length) return nothing;
    return html`<dl class="pairs">
      ${shown.map((key) => {
        const [label, value] = values.get(key) as [string, string];
        return html`<div class="pair" data-key=${key}>
          <dt class="muted small">${label}</dt>
          <dd>${value}</dd>
        </div>`;
      })}
    </dl>`;
  }

  private circuitsGroup(circuits: CircuitNow[]): TemplateResult | typeof nothing {
    if (!circuits.length) return nothing;
    return html`<section class="group circuits" data-group="circuits">
      <h4>${this.t("dashboard.widget.boiler_now.group_circuits")}</h4>
      <ul class="circuit-list">
        ${circuits.map(
          (circuit) => html`<li class="circuit ${circuit.active ? "on" : ""}" data-circuit=${circuit.id}>
            <div class="circuit-head">
              <strong>${circuit.name}</strong>
              <span class="pill ${circuit.active ? "on" : ""}"
                >${this.t(circuitWords(circuit.state))}</span
              >
            </div>
            <div class="muted small">${circuit.fed}</div>
            ${circuit.figures?.length
              ? html`<dl class="figures">
                  ${circuit.figures.map(
                    (figure) => html`<div data-figure=${figure.key}>
                      <dt>${this.t(`mixing.${figure.key}_label`)}</dt>
                      <dd>${figure.value}</dd>
                    </div>`,
                  )}
                </dl>`
              : nothing}
            ${circuit.setting ? html`<div class="muted small setting">${circuit.setting}</div>` : nothing}
            ${circuit.floorSetting
              ? html`<div class="muted small setting" data-floor-setting>${circuit.floorSetting}</div>`
              : nothing}
            ${circuit.waterNow
              ? html`<div class="small water-now" data-water-now=${circuit.waterNow.basis}>${circuit.waterNow.text}</div>`
              : nothing}
            ${circuit.warning
              ? html`<p class="mixing-warning small" role="status">
                  <span class="mark" aria-hidden="true">!</span><span>${circuit.warning}</span>
                </p>`
              : nothing}
            <ul class="rooms">
              ${circuit.rooms.length
                ? circuit.rooms.map(
                    (room) => html`<li class=${room.calls ? "calls" : ""}>
                      ${room.calls ? html`<span class="dot" aria-hidden="true"></span>` : nothing}${room.name}${room.calls
                        ? html`<span class="calls-word"> · ${this.t("dashboard.widget.boiler_now.room_calls")}</span>`
                        : room.heldOpen
                          ? html`<span class="held-open"> · ${this.t("schematic.held_open")}</span>`
                          : nothing}
                    </li>`,
                  )
                : html`<li class="muted">${this.t("dashboard.widget.boiler_now.no_rooms")}</li>`}
            </ul>
          </li>`,
        )}
      </ul>
    </section>`;
  }

  protected content(installation: Installation) {
    const hass = this.hass as HomeAssistant;
    const inputs: LiveInputs = {
      installation,
      states: hass.states,
      language: this.userLanguage,
      t: (key, values) => this.t(key, values),
      stateText: (entity) => hass.formatEntityState?.(entity) ?? entity.state,
      // W45: the line that says why the boiler stands, in the plugin's words for the Heat call.
      callReasonText: (code) =>
        entityText(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${code}`, ""),
    };
    const { status, tiles } = liveView(inputs);
    // The setpoint the boiler was sent, side by side with the curve's water, and why they differ.
    const own = installation.entities;
    const sent = sentSetpoint(
      this.entity(own.control_setpoint),
      this.entity(own.control_state),
      entityCelsius(this.entity(own.curve_water_now)),
    );
    const why = sent
      ? sentWhyText(inputs.t, sent, installation.curve, this.userLanguage, (code) =>
          entityText(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${code}`, ""),
        )
      : "";
    const values = this.values(installation, tiles, sent);
    // The drawing's column: at least as wide as the schematic needs to name its circuits on the
    // drawing (above its 480-px narrow card), else its size in the widget, at most the widest.
    const drawn = Math.ceil(drawingSize(viewBoxOf(installation), WIDGET_SCALE).width);
    const column = Math.min(WIDEST_DRAWING_PX, Math.max(NAMED_DRAWING_PX, drawn));
    return html`
      <h3>${this.t("dashboard.widget.boiler_now.title")}</h3>
      <div class="now" style=${`--sb-drawing: ${column}px`}>
        <div class="drawing">
          <vtherm-smart-boiler-schematic
            plain
            bare
            style="--sb-value-min: 10px"
            .scale=${WIDGET_SCALE}
            .hass=${hass}
            .installation=${installation}
          ></vtherm-smart-boiler-schematic>
        </div>
        <div class="facts">
          <div class="groups">
          <section class="group" data-group="boiler">
            <h4>${this.t("dashboard.widget.boiler_now.group_boiler")}</h4>
            <div class="status">
              <span class="flame ${status.heat}" aria-hidden="true">
                <svg viewBox="0 0 24 24"><path d=${FLAME_PATH}></path></svg>
              </span>
              <span class="words">
                <strong>${heatWords(status, (key) => this.t(key))}</strong>
                <span class="muted small">${this.t("dashboard.widget.boiler_now.control")}: ${status.title}</span>
                ${status.water ? html`<span class="muted small" data-water-source>${status.water}</span>` : nothing}
              </span>
            </div>
            ${this.pairs(values, sent ? ["curve", "sent"] : ["modulation", "curve"])}
            ${why ? html`<p class="muted small sent-why" data-sent-why>${why}</p>` : nothing}
            ${sent ? this.pairs(values, ["modulation"]) : nothing} ${this.alarmsLine()}
          </section>
          <section class="group" data-group="water">
            <h4>${this.t("dashboard.widget.boiler_now.group_water")}</h4>
            ${this.pairs(values, ["flow", "return", "pressure", "hot_water"])}
          </section>
          <section class="group" data-group="outside">
            <h4>${this.t(values.has("rooms") ? "dashboard.widget.boiler_now.group_outside_rooms" : "dashboard.widget.boiler_now.group_outside")}</h4>
            ${this.pairs(values, ["outdoor", "rooms"])}
          </section>
          </div>
          ${this.circuitsGroup(circuitsNow(inputs))}
        </div>
      </div>
    `;
  }

  static styles = css`
    ${WidgetView.styles}
    :host {
      container: sb-now / inline-size;
    }
    /* The drawing above the groups; side by side where both fit — a wide screen: the drawing up to
       820 px and the groups beside it (2026-12-13; at 1080 px the groups were left too little). */
    .now {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 20px 32px;
      align-items: start;
    }
    @container sb-now (min-width: 1300px) {
      .now {
        grid-template-columns: minmax(0, var(--sb-drawing, 500px)) minmax(0, 1fr);
      }
    }
    .drawing {
      min-width: 0;
    }
    /* The three groups share the width (as many a row as fit, none left empty), the circuits
       under them. */
    .facts {
      display: flex;
      flex-direction: column;
      gap: 20px;
      min-width: 0;
    }
    .groups {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
      gap: 20px 32px;
    }
    .group {
      min-width: 0;
    }
    h4 {
      margin: 0 0 10px;
      font-size: 12px;
      font-weight: 600;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--secondary-text-color);
    }
    .status {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 10px;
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
    .flame.called_unknown,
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
    /* Two pairs a row; a value keeps its unit on its line. */
    .pairs {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px 16px;
      margin: 0;
    }
    .pair {
      min-width: 0;
    }
    .pairs + .pairs,
    .sent-why + .pairs {
      margin-top: 10px;
    }
    .sent-why {
      margin: 4px 0 0;
    }
    dd {
      margin: 0;
      font-size: 18px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    /* Under the flame and the words: its mark centred under the flame, its words in line with
       the state's. */
    .alarms-line {
      display: flex;
      align-items: center;
      gap: 22px;
      margin: 10px 0 0;
      padding-inline-start: 10px;
    }
    .alarms-line.alarm {
      color: var(--error-color, #db4437);
    }
    .alarms-line.warning {
      color: var(--warning-color, #ffa600);
    }
    .nobreak {
      white-space: nowrap;
    }
    .circuit-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
      gap: 10px;
    }
    .circuit {
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      border-radius: 10px;
      padding: 10px 12px;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    /* I29.4: a mixing circuit's mixed water and setpoint, as the water group's figures. */
    .figures {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 24px;
      margin: 6px 0 2px;
    }
    .figures dt {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .figures dd {
      margin: 0;
      font-size: 18px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .setting {
      margin-bottom: 2px;
    }
    /* W32: whose water the boiler gives now: a bar beside the words, broken where it is only held. */
    .water-now {
      margin: 4px 0 2px;
      padding-inline-start: 8px;
      border-inline-start: 3px solid var(--primary-color, #03a9f4);
      color: var(--primary-text-color);
      font-weight: 600;
    }
    .water-now[data-water-now="held"] {
      border-inline-start-style: dashed;
    }
    .circuit-head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 4px 8px;
    }
    .pill {
      font-size: 12px;
      padding: 1px 8px;
      border-radius: 10px;
      background: color-mix(in srgb, var(--secondary-text-color, #727272) 16%, transparent);
      color: var(--secondary-text-color);
    }
    .pill.on {
      background: color-mix(in srgb, var(--state-climate-heat-color, #ff8100) 18%, transparent);
      color: var(--state-climate-heat-color, #ff8100);
    }
    .rooms {
      list-style: none;
      margin: 6px 0 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 2px 14px;
      font-size: 14px;
    }
    .rooms li.calls {
      color: var(--state-climate-heat-color, #ff8100);
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: currentColor;
      margin-inline-end: 6px;
      vertical-align: 1px;
    }
    /* I28.5: a mixing valve closed for safety, not closing, or a write that failed — plainly. */
    .mixing-warning {
      display: flex;
      align-items: baseline;
      gap: 6px;
      margin: 6px 0 0;
      color: var(--error-color, #db4437);
      font-weight: 600;
    }
    .mixing-warning .mark {
      flex: none;
    }
  `;
}

/** W57: the heating curve, the whole width: the page's own curve card — where we are, each
 * circuit's water, the chart and the curve's settings — without its box, and only showing: no
 * Preview, sliders, handle, save or link to the settings. */
export class DashboardCurve extends WidgetView {
  protected waitingHeading(): string {
    return this.t("curve.title");
  }

  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-curve
      plain
      view-only
      .hass=${this.hass}
      .installation=${installation}
    ></vtherm-smart-boiler-curve>`;
  }
}

/** The last 24 h, the whole width: the page's own day, read from the recorder as the overview
 * reads it, without its box. W38: where a modulation signal is picked (`pickedId`), the burner's
 * modulation card sits at its bottom, under the day's charts and their scrubber, and follows the
 * moment picked or played; the recorder is read once, as before. Without the signal the widget
 * holds the day alone. */
export class DashboardDay extends WidgetView {
  protected waitingHeading(): string {
    return this.t("range.heading.last_24h");
  }

  protected content(installation: Installation) {
    const parts = pickedId(installation.signals.modulation) ? ["timeline", "modulation"] : ["timeline"];
    return html`<vtherm-smart-boiler-overview
      plain
      modulation-below
      .parts=${parts}
      .hass=${this.hass}
      .installation=${installation}
    ></vtherm-smart-boiler-overview>`;
  }
}

const ELEMENTS: [string, CustomElementConstructor][] = [
  [ALARMS_WIDGET_TAG, DashboardAlarms],
  [BOILER_NOW_WIDGET_TAG, DashboardBoilerNow],
  [CURVE_WIDGET_TAG, DashboardCurve],
  [DAY_WIDGET_TAG, DashboardDay],
];
for (const [tag, element] of ELEMENTS) {
  if (!customElements.get(tag)) customElements.define(tag, element);
}
