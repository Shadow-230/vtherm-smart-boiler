// The heating curve card (docs/en/development/plans/plan-i10-boiler-page.md, I10.3c and I10.4): the curve
// as the plugin decides the water, "where we are" on it, the last 7 days' decisions, the curve's
// settings, and the panel that changes what the page may change (plan-i14-first-configuration.md, I14.12): the
// curve's slope and shift — each change drawn on the chart before saving, the plugin giving the
// points and its checks — and at the advanced level control's ramp and decision interval, each with
// a short text on what it does and what it risks. An administrator saves them, after confirming:
// the plugin's own settings save them, with their checks and their error texts; the page writes
// nothing itself. The curve always has a slope: its default until changed here (I14.12). With
// control not setting the water (I15.2): "where we are" at the outdoor temperature the curve would
// use now, the boiler's own water beside it, and with control off the boiler's own setpoints as the
// last 7 days' dots. I28.9 (the owner's decision of 2026-12-10): a mixing circuit's own curve is
// changed here too — a choice of the curve above the sliders, its draft drawn in its colour, and
// saved with the main curve's through the same settings. W57: with the attribute "view-only" the
// card only shows, as the VTherm Dashboard's Overview widget draws it (with "plain": no box of its
// own) — no Preview, sliders, handle, save or link to the settings.
import { LitElement, css, html, nothing, svg } from "lit";
import {
  CIRCUIT_PARAMETERS,
  CURVE_PARAMETERS,
  SLOPE,
  axisTicks,
  boilerWaterNow,
  boundOf,
  chartFor,
  chartAcross,
  chartWith,
  circuitDraftChanges,
  circuitDraftsOf,
  circuitSaves,
  curveCircuits,
  curveOff,
  curveOutdoorNow,
  designWater,
  drawable,
  draftChanges,
  draftOf,
  dragTo,
  fixedLine,
  fromBound,
  lineBound,
  lineGroup,
  mainCurveGroups,
  mixingAsk,
  mixingLines,
  mixingWhere,
  ownWaterLines,
  pageParameters,
  pastBoiler,
  pastDecisions,
  pastEntities,
  pastSources,
  pathOf,
  place,
  savedChanges,
  savedValue,
  stepped,
  steppedSlope,
  toBound,
  waterAt,
  waterBounds,
  whereNow,
  type Chart,
  type CircuitDraft,
  type CircuitParameter,
  type CurveOff,
  type Draft,
  type MixingLine,
  type Parameter,
  type Point,
  type Where,
} from "./curve";
import { IncompleteAnswer, errorText } from "./errors";
import { formatDifference, formatNumber, formatTemperature } from "./format";
import { localize } from "./localize";
import { Reconnect } from "./reconnect";
import { circuitTitle } from "./schematic";
import { DOMAIN } from "./status";
import { parseHistory, type RecordedState } from "./timeline";
import type { CurveSettings, HomeAssistant, Installation } from "./types";
import { temperatureUnit } from "./units";
import { userLocale } from "./time";
import { MAIN_GROUP, waterSource } from "./water-source";

export const CURVE_TAG = "vtherm-smart-boiler-curve";

const W = 1000;
const H = 280;
const DAY_MS = 86400000;
/** Each parameter's decimals as the page shows it. */
const DIGITS: Record<Parameter, number> = { slope: 2, shift: 1, ramp_k_per_min: 1, decision_interval_min: 0 };

interface CurveAnswer {
  points: Point[];
  problems: string[];
}

/** The points of the plugin's answer the chart can place: two finite numbers each. */
function placeable(answer: CurveAnswer | null | undefined): Point[] {
  return (Array.isArray(answer?.points) ? answer.points : []).filter(
    (p): p is Point => Array.isArray(p) && p.length === 2 && p.every((v) => typeof v === "number" && Number.isFinite(v)),
  );
}

/** I28.5: a mixing circuit as the card draws it. */
interface MixingDrawn {
  line: MixingLine;
  points: Point[] | null;
  at: Where | null;
  name: string;
}

export class SmartBoilerCurve extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    viewOnly: { type: Boolean, attribute: "view-only" },
    saved: { state: true },
    draft: { state: true },
    draftAnswer: { state: true },
    past: { state: true },
    pastOwn: { state: true },
    error: { state: true },
    confirmSave: { state: true },
    saving: { state: true },
    saveNote: { state: true },
    settingsTexts: { state: true },
    mixingPoints: { state: true },
    circuitDrafts: { state: true },
    circuitAnswers: { state: true },
    circuitAsking: { state: true },
    chosen: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** W57: the card only shows — no Preview, no sliders, no handle, no save, no link to the
   * settings (the VTherm Dashboard's widget; the attribute "view-only"). */
  declare viewOnly: boolean;
  declare saved: Point[] | null;
  declare draft: Draft | null;
  declare draftAnswer: CurveAnswer | null;
  /** Control's decisions of the last days, and the boiler's own setpoints while control left the
   * water to it (I15.2). */
  declare past: Point[];
  declare pastOwn: Point[];
  declare error: string;
  declare confirmSave: boolean;
  declare saving: boolean;
  /** What the last save said: saved, or why not. */
  declare saveNote: string;
  /** The plugin's settings' own texts in the user's language, for their error texts. */
  declare settingsTexts: ((key: string) => string) | null;
  /** I28.5: each mixing circuit's own curve, by its ID, as the plugin gives its points. */
  declare mixingPoints: Record<string, Point[]>;
  /** I28.9: each mixing circuit's drafted curve, by its ID, while the preview is open. */
  declare circuitDrafts: Record<string, CircuitDraft>;
  /** I28.9: the plugin's points and checks for a circuit's draft, by its ID. */
  declare circuitAnswers: Record<string, CurveAnswer>;
  /** I28.9: how many circuit drafts the plugin is still drawing: no save meanwhile. */
  declare circuitAsking: number;
  /** I28.9: the curve the sliders change — "" the main one, else a mixing circuit's ID. */
  declare chosen: string;
  private mixingKey = "";
  private savedKey: string | undefined = undefined;
  private historyAsked = false;
  private asking = false;
  private askAgain = false;
  private textsFor = "";
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.viewOnly = false;
    this.saved = null;
    this.draft = null;
    this.draftAnswer = null;
    this.past = [];
    this.pastOwn = [];
    this.error = "";
    this.confirmSave = false;
    this.saving = false;
    this.saveNote = "";
    this.settingsTexts = null;
    this.mixingPoints = {};
    this.circuitDrafts = {};
    this.circuitAnswers = {};
    this.circuitAsking = 0;
    this.chosen = "";
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  private get settings(): CurveSettings | null {
    return this.installation?.curve ?? null;
  }

  private controlState() {
    const id = this.installation?.entities.control_state;
    return id ? this.hass?.states[id] : undefined;
  }

  protected willUpdate(): void {
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.textsFor !== hass.language) {
      this.textsFor = hass.language;
      hass.loadBackendTranslation("options", DOMAIN).then(
        (texts) => (this.settingsTexts = texts),
        () => (this.settingsTexts = null),
      );
    }
    // I28.5: Home Assistant's dark theme — the mixing circuits' colours have their own steps there.
    this.toggleAttribute("dark", hass?.themes?.darkMode === true);
    const settings = this.settings;
    if (!hass || !settings) return;
    const key = `${settings.slope}:${settings.shift}:${settings.hard_min}:${settings.hard_max}`;
    if (key !== this.savedKey) {
      this.savedKey = key;
      void this.askSaved();
    }
    // I28.5: each mixing circuit's own curve, asked again only when what it is asked with
    // changes; none for an installation without one.
    const asks = this.mixing().flatMap((line) => {
      const fields = mixingAsk(line.settings);
      return fields ? [{ id: line.id, fields }] : [];
    });
    const mixingKey = JSON.stringify([chartFor(settings).outdoorFrom, asks]);
    if (mixingKey !== this.mixingKey) {
      this.mixingKey = mixingKey;
      void this.askMixing(asks);
    }
    if (!this.historyAsked) {
      this.historyAsked = true;
      void this.askHistory();
    }
  }

  private async curve(fields: Record<string, number>): Promise<CurveAnswer> {
    const chart = chartFor(this.settings as CurveSettings);
    return (this.hass as HomeAssistant).callWS<CurveAnswer>({
      type: "vtherm_smart_boiler/curve",
      outdoor_from: chart.outdoorFrom,
      outdoor_to: chart.outdoorTo,
      step: 0.5,
      ...fields,
    });
  }

  private async askSaved(): Promise<void> {
    try {
      const points = placeable(await this.curve({}));
      // An answer with no point to draw is told, not shown as an empty chart.
      if (!points.length) throw new IncompleteAnswer("points");
      this.saved = points;
      this.error = "";
      this.retry.done("saved");
    } catch (err) {
      // A dropped connection: the curve shown stays, and it is read again once it is back.
      if (this.retry.dropped(err, "saved", () => this.askSaved())) return;
      this.error = this.t("curve.loading_error", { message: errorText(err, this.hass?.language) });
    }
  }

  /** I28.5: the mixing circuits, as the curve card draws them, then (W32) every other circuit's
   * or its floor rooms' water of its own, drawn and changed the same way. */
  private mixing(): MixingLine[] {
    if (!this.installation) return [];
    const mixing = mixingLines(this.installation, this.controlState());
    return [...mixing, ...ownWaterLines(this.installation, mixing.length)];
  }

  /** I28.5: each mixing circuit's own curve from the plugin — its points, the plugin's own
   * (`mixingAsk`). One the plugin cannot give is not drawn; its "where we are" stays. */
  private async askMixing(asks: { id: string; fields: Record<string, number> }[]): Promise<void> {
    if (!asks.length) {
      if (Object.keys(this.mixingPoints).length) this.mixingPoints = {};
      return;
    }
    const key = this.mixingKey;
    const found: Record<string, Point[]> = {};
    try {
      for (const { id, fields } of asks) {
        const points = placeable(await this.curve(fields));
        if (points.length > 1) found[id] = points;
      }
      this.retry.done("mixing");
    } catch (err) {
      // A dropped connection: the lines shown stay, and are asked again once it is back.
      if (this.retry.dropped(err, "mixing", () => this.askMixing(asks))) return;
    }
    if (key === this.mixingKey) this.mixingPoints = found;
  }

  /** The last 7 days from the recorder, once: control's decisions, and the boiler's own setpoints
   * while control left the water to it (I15.2) — both, as control may be switched either way
   * while the card is open. */
  private async askHistory(): Promise<void> {
    const sources = this.installation ? pastSources(this.installation) : {};
    const entityIds = pastEntities(sources);
    if (!sources.control || !this.hass) return;
    const end = new Date();
    try {
      const answer = await this.hass.callWS<Record<string, RecordedState[]>>({
        type: "history/history_during_period",
        start_time: new Date(end.getTime() - 7 * DAY_MS).toISOString(),
        end_time: end.toISOString(),
        entity_ids: entityIds,
        include_start_time_state: true,
        significant_changes_only: false,
        minimal_response: false,
        no_attributes: false,
      });
      const history = parseHistory(answer);
      this.past = pastDecisions(history, sources);
      this.pastOwn = pastBoiler(history, sources);
      this.retry.done("past");
    } catch (err) {
      if (this.retry.dropped(err, "past", () => this.askHistory())) return; // the dots shown stay
      // The dots are a help, not a must: without the recorder there are none.
      this.past = [];
      this.pastOwn = [];
    }
  }

  /** I15.2: where the curve stands while control does not set the water, beside the boiler's own
   * water now; `null` while control decides. */
  private offNow(): CurveOff | null {
    const installation = this.installation;
    const states = this.hass?.states ?? {};
    if (!installation) return null;
    const own = (key: string) => states[installation.entities[key] ?? ""];
    const boiler = boilerWaterNow(states[installation.signals.ch_setpoint ?? ""], own("control_setpoint"));
    return curveOff(curveOutdoorNow(this.controlState()), this.saved, boiler);
  }

  /** The one line under "where we are" with control not setting the water: why, where the curve
   * stands, and what the boiler sets itself — each part where it is known. */
  private offText(off: CurveOff): string {
    // Each value keeps its unit on its line.
    const t = (v: number | null) => formatTemperature(v, this.language).replace(/ (?=°)/g, " ");
    const parts = [
      ...(off.outdoor != null && off.water != null
        ? [this.t("curve.where_curve", { water: t(off.water), outdoor: t(off.outdoor) })]
        : []),
      ...(off.boiler != null ? [this.t("curve.where_boiler", { water: t(off.boiler) })] : []),
    ];
    const switchedOff = this.hass?.states[this.installation?.entities.control ?? ""]?.state === "off";
    return this.t(switchedOff ? "curve.where_off" : "curve.where_not_setting", { text: parts.join("; ") });
  }

  private async askDraft(): Promise<void> {
    if (this.asking) {
      this.askAgain = true;
      return;
    }
    const draft = this.draft;
    if (!draft) return;
    this.asking = true;
    try {
      const answer = await this.curve({ slope: draft.slope, shift: draft.shift });
      const problems = Array.isArray(answer?.problems) ? answer.problems.map(String) : [];
      this.draftAnswer = { points: placeable(answer), problems };
      this.retry.done("draft");
    } catch (err) {
      if (!this.retry.dropped(err, "draft", () => this.askDraft())) {
        this.error = this.t("curve.loading_error", { message: errorText(err, this.hass?.language) });
      }
    } finally {
      this.asking = false;
      if (this.askAgain) {
        this.askAgain = false;
        void this.askDraft();
      }
    }
  }

  /** A change to the draft: the curve's own asks the plugin for the new curve; the pace does not
   * move it. */
  private setDraft(change: Partial<Draft>): void {
    if (!this.draft) return;
    this.draft = { ...this.draft, ...change };
    if (CURVE_PARAMETERS.some((key) => key in change)) void this.askDraft();
  }

  private togglePreview(): void {
    if (this.viewOnly) return;
    const settings = this.settings;
    this.chosen = "";
    this.circuitAnswers = {};
    if (this.draft || !settings) {
      this.draft = null;
      this.draftAnswer = null;
      this.circuitDrafts = {};
      return;
    }
    this.draft = draftOf(settings);
    this.circuitDrafts = circuitDraftsOf(curveCircuits(settings, this.mixing()));
    void this.askDraft();
  }

  /** I28.9: the mixing circuits whose curve the preview may change. */
  private editable(settings: CurveSettings): MixingLine[] {
    return this.draft ? curveCircuits(settings, this.mixing()) : [];
  }

  /** I28.9: those whose draft changes their saved curve. */
  private changedCircuits(settings: CurveSettings): MixingLine[] {
    return this.editable(settings).filter(
      (line) => Object.keys(circuitDraftChanges(line, this.circuitDrafts[line.id])).length > 0,
    );
  }

  /** I28.9: a change to a circuit's draft — the plugin asked for its new curve, with its checks. */
  private setCircuitDraft(id: string, change: Partial<CircuitDraft>): void {
    const draft = this.circuitDrafts[id];
    if (!draft) return;
    this.circuitDrafts = { ...this.circuitDrafts, [id]: { ...draft, ...change } };
    void this.askCircuitDraft(id);
  }

  /** I28.9: a circuit's drafted curve from the plugin, asked as its saved one is (`mixingAsk`);
   * an answer for a draft changed since is dropped — the newer one's follows. */
  private async askCircuitDraft(id: string): Promise<void> {
    const line = this.mixing().find((l) => l.id === id);
    const draft = this.circuitDrafts[id];
    const fields = line && draft ? mixingAsk({ ...line.settings, ...draft }) : null;
    if (!fields) return;
    this.circuitAsking += 1;
    try {
      const answer = await this.curve(fields);
      const now = this.circuitDrafts[id];
      if (now && now.slope === draft.slope && now.shift === draft.shift) {
        const problems = Array.isArray(answer?.problems) ? answer.problems.map(String) : [];
        this.circuitAnswers = { ...this.circuitAnswers, [id]: { points: placeable(answer), problems } };
      }
      this.retry.done(`draft-${id}`);
    } catch (err) {
      if (!this.retry.dropped(err, `draft-${id}`, () => this.askCircuitDraft(id))) {
        this.error = this.t("curve.loading_error", { message: errorText(err, this.hass?.language) });
      }
    } finally {
      this.circuitAsking -= 1;
    }
  }

  private onPointer(event: PointerEvent, chart: Chart): void {
    const handle = event.currentTarget as HTMLElement;
    if (event.type === "pointerdown") handle.setPointerCapture(event.pointerId);
    if (!handle.hasPointerCapture(event.pointerId)) return;
    if (event.type === "pointerup" || event.type === "pointercancel") {
      handle.releasePointerCapture(event.pointerId);
      return;
    }
    const box = (handle.parentElement as HTMLElement).getBoundingClientRect();
    const settings = this.settings;
    if (!settings || !this.draft) return;
    this.setDraft(dragTo(chart, (event.clientY - box.top) / box.height, settings, this.draft));
  }

  private onKey(event: KeyboardEvent): void {
    const draft = this.draft;
    if (!draft) return;
    // Up and down: the slope, a step of the form's at a time.
    const step: Record<string, number> = { ArrowUp: SLOPE.step, ArrowDown: -SLOPE.step };
    const move = step[event.key];
    if (!move) return;
    event.preventDefault();
    this.setDraft({ slope: steppedSlope(draft.slope + move) });
  }

  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  /** The draft changes something, the plugin's checks find nothing, and nothing is being saved:
   * an administrator may save it. */
  private canSave(settings: CurveSettings): boolean {
    const draft = this.draft;
    if (!draft || !this.isAdmin || this.saving || this.asking || this.circuitAsking > 0) return false;
    if (this.draftAnswer == null || this.draftAnswer.problems.length) return false;
    // I28.9: a circuit's draft the plugin's checks refuse holds the save back, as the main one's.
    const circuits = this.changedCircuits(settings);
    if (circuits.some((line) => (this.circuitAnswers[line.id]?.problems.length ?? 0) > 0)) return false;
    return Object.keys(draftChanges(settings, draft)).length > 0 || circuits.length > 0;
  }

  /** A check's text: the settings' own where they have one (the form's error), else the
   * page's. */
  private problemText(key: string): string {
    const own = this.settingsTexts?.(`component.${DOMAIN}.options.error.${key}`);
    if (own) return own;
    const page = this.t(`curve.problem.${key}`);
    return page === `curve.problem.${key}` ? this.t("curve.problem.other", { key }) : page;
  }

  private reason(errors: Record<string, string>): string {
    return this.problemText(Object.values(errors)[0] ?? "");
  }

  private async save(go: boolean): Promise<void> {
    this.confirmSave = false;
    const settings = this.settings;
    const draft = this.draft;
    if (!go || this.viewOnly || !settings || !draft || !this.hass) return;
    this.saving = true;
    this.saveNote = "";
    // I28.9: the circuits' changes, by circuit — none sent where none changed.
    const circuits = circuitSaves(settings, this.editable(settings), this.circuitDrafts);
    try {
      const answer = await this.hass.callWS<{ saved: boolean; errors: Record<string, string> }>({
        type: "vtherm_smart_boiler/curve/save",
        ...savedChanges(settings, draft), // I14.13: as the settings' form takes them
        ...(Object.keys(circuits).length ? { circuits } : {}),
      });
      if (answer.saved) {
        this.saveNote = this.t("curve.saved");
        this.draft = null;
        this.draftAnswer = null;
        this.circuitDrafts = {};
        this.circuitAnswers = {};
        this.chosen = "";
        this.dispatchEvent(new CustomEvent("installation-changed", { bubbles: true, composed: true }));
      } else {
        this.saveNote = this.t("curve.refused", { reason: this.reason(answer.errors) });
      }
    } catch (err) {
      this.saveNote = this.t("curve.refused", { reason: errorText(err, this.hass?.language) });
    } finally {
      this.saving = false;
    }
  }

  updated(): void {
    const dialog = this.renderRoot.querySelector("dialog");
    if (!dialog) return;
    if (this.confirmSave && !dialog.open) dialog.showModal();
    if (!this.confirmSave && dialog.open) dialog.close();
  }

  /** A parameter's value as the page shows it, with its unit — Home Assistant's (I14.13). */
  private valueText(settings: CurveSettings, key: Parameter, value: number | null): string {
    const bound = boundOf(settings, key);
    const shown = value == null ? null : toBound(value, bound);
    return `${formatNumber(shown, this.language, DIGITS[key])}${bound.unit && value != null ? ` ${bound.unit}` : ""}`;
  }

  /** One parameter, one control: its slider on the settings' bounds and steps, with what it
   * does and what it risks. */
  private control(settings: CurveSettings, draft: Draft, key: Parameter) {
    const bound = boundOf(settings, key);
    const kept = draft[key] ?? savedValue(settings, key);
    const value = kept == null ? bound.min : stepped(toBound(kept, bound), bound);
    const help = `help-${key}`;
    return html`<div class="param">
      <label class="field">
        <span>${this.t(`curve.param.${key}`)} <b>${this.valueText(settings, key, kept == null ? null : fromBound(value, bound))}</b></span>
        <input
          type="range"
          min=${bound.min}
          max=${bound.max}
          step=${bound.step}
          .value=${String(value)}
          aria-describedby=${help}
          @input=${(e: Event) =>
            this.setDraft({ [key]: fromBound(stepped(Number((e.target as HTMLInputElement).value), bound), bound) })}
        />
      </label>
      <p class="muted small" id=${help}>
        ${this.t(`curve.help.${key}`, { unit: temperatureUnit() })}
      </p>
    </div>`;
  }

  /** I28.9: a circuit's slope or shift as the page shows it, with its unit (I14.13). */
  private circuitValueText(settings: CurveSettings, line: MixingLine, key: CircuitParameter, value: number): string {
    const bound = lineBound(settings, line, key);
    return `${formatNumber(toBound(value, bound), this.language, DIGITS[key])}${bound.unit ? ` ${bound.unit}` : ""}`;
  }

  /** I28.9: a mixing circuit's slope or shift, one slider on the settings' bounds and steps, with
   * what it does and what it risks for that circuit. */
  private circuitControl(settings: CurveSettings, line: MixingLine, key: CircuitParameter) {
    const draft = this.circuitDrafts[line.id];
    if (!draft) return nothing;
    const bound = lineBound(settings, line, key);
    const value = stepped(toBound(draft[key], bound), bound);
    const help = `help-${line.id}-${key}`;
    return html`<div class="param" data-circuit=${line.id}>
      <label class="field">
        <span>${this.t(`curve.param.${key}`)} <b>${this.circuitValueText(settings, line, key, fromBound(value, bound))}</b></span>
        <input
          type="range"
          min=${bound.min}
          max=${bound.max}
          step=${bound.step}
          .value=${String(value)}
          aria-describedby=${help}
          @input=${(e: Event) =>
            this.setCircuitDraft(line.id, {
              [key]: fromBound(stepped(Number((e.target as HTMLInputElement).value), bound), bound),
            })}
        />
      </label>
      <p class="muted small" id=${help}>${this.t(`curve.help_mixing.${key}`)}</p>
    </div>`;
  }

  /** I28.5: each mixing circuit as drawn — its line (a fixed water flat across the chart, else
   * its own curve as the plugin gave it), its "where we are" at `outdoor`, the house's one outdoor
   * temperature, and its name as the user knows it. */
  private mixingDrawn(chart: Chart, outdoor: number | null): MixingDrawn[] {
    const words = (key: string, values?: Record<string, string>) => this.t(key, values);
    return this.mixing().map((line) => {
      const points = fixedLine(chart, line.settings) ?? this.mixingPoints[line.id] ?? null;
      const name = circuitTitle(line.name, line.control, words);
      return {
        line,
        points,
        at: mixingWhere(outdoor, line.target, points),
        name: line.own === "floor" ? this.t("water_source.floor", { name }) : name,
      };
    });
  }

  /** A mixing circuit's "where we are" in words: its name and its water now. */
  private mixingWhereText(m: MixingDrawn): string {
    return this.t("curve.where_mixing", { name: m.name, water: formatTemperature(m.at?.water ?? null, this.language) });
  }

  /** A mixing circuit in the legend: its name, with its fixed water where it has one. */
  private mixingLegend(m: MixingDrawn): string {
    const { mode, fixed } = m.line.settings;
    return mode === "fixed" && fixed != null
      ? this.t("curve.legend_mixing_fixed", { name: m.name, value: formatTemperature(fixed, this.language, 0) })
      : this.t("curve.legend_mixing", { name: m.name });
  }

  /** A mixing circuit's settings in words: its fixed water, or its curve's slope and shift, and
   * its maximum; "—" for what the plugin does not hand over. */
  private mixingSetting(line: MixingLine): string {
    const lang = this.language;
    const { mode, fixed, slope, shift, maximum } = line.settings;
    const own =
      mode === "fixed" && fixed != null
        ? this.t("curve.mixing_fixed", { value: formatTemperature(fixed, lang, 0) })
        : mode === "curve" && slope != null && shift != null
          ? this.t("curve.mixing_curve", { slope: formatNumber(slope, lang, 2), shift: formatDifference(shift, lang, 1) })
          : "—";
    return maximum == null ? own : `${own} · ${this.t("curve.mixing_max", { value: formatTemperature(maximum, lang, 0) })}`;
  }

  render() {
    const settings = this.settings;
    if (!this.hass || !this.installation) return nothing;
    if (!settings) return this.frame(html`<p class="muted">${this.t("curve.no_curve")}</p>`);
    const draft = this.draft;
    const where = whereNow(this.controlState());
    // I15.2: control not setting the water — switched off, or on but not deciding: the curve at
    // the outdoor temperature it would use now, with the boiler's own water beside it as a mark of
    // its own; and with control switched off, the boiler's own setpoints as the last days' dots.
    const off = where ? null : this.offNow();
    const shown = where ?? (off?.outdoor != null && off.water != null ? { outdoor: off.outdoor, water: off.water } : null);
    const switchedOff = this.hass.states[this.installation.entities.control ?? ""]?.state === "off";
    // W30: a mark whose outdoor temperature (°C, already converted) lies outside −40…+40 °C — a
    // broken sensor — is not drawn and does not move the axis; the words still name it.
    const past = (switchedOff ? this.pastOwn : this.past).filter((p) => drawable(p[0]));
    const lang = this.language;
    const t = (v: number | null) => formatTemperature(v, lang);
    // I28.5: each mixing circuit's own line and its "where we are" at the house's one outdoor
    // temperature; the chart reaches down to them. None without a mixing valve: as before.
    const mixing = this.mixingDrawn(chartFor(settings), where?.outdoor ?? off?.outdoor ?? null);
    const shownMark = shown && drawable(shown.outdoor) ? shown : null;
    const boilerMark = off?.outdoor != null && off.boiler != null && drawable(off.outdoor) ? { outdoor: off.outdoor, water: off.boiler } : null;
    const mixingMarks = mixing.flatMap((m) => (m.at && drawable(m.at.outdoor) ? [{ id: m.line.id, at: m.at }] : []));
    // The lines end where the plugin's points end; only the drawn axis widens to the warmest and
    // the coldest mark (W30).
    const chart = chartAcross(
      chartWith(
        chartFor(settings),
        mixing.flatMap((m) => [...(m.points ?? []).map((p) => p[1]), ...(m.at && drawable(m.at.outdoor) ? [m.at.water] : [])]),
      ),
      [...(shownMark ? [shownMark.outdoor] : []), ...(boilerMark ? [boilerMark.outdoor] : []), ...past.map((p) => p[0]), ...mixingMarks.map((m) => m.at.outdoor)],
    );
    const draftPoints = draft ? (this.draftAnswer?.points ?? null) : null;
    const pct = (outdoor: number, water: number) => {
      const p = place(chart, outdoor, water);
      return { left: `${(p.x * 100).toFixed(2)}%`, top: `${(p.y * 100).toFixed(2)}%` };
    };
    // I14.13: the axes on round numbers of Home Assistant's unit.
    const waterTicks = axisTicks(chart.waterFrom + 5, chart.waterTo, 10);
    const gridLines = waterTicks.map((v) => `M0 ${(place(chart, 0, v.at).y * H).toFixed(1)}H${W}`).join("");
    const zero = place(chart, 0, chart.waterFrom).x * W;
    // The lines at the bounds control applies, not its own cap alone (N24).
    const bounds = waterBounds(settings);
    const limits = [bounds.lowest, bounds.highest]
      .filter((v): v is number => v !== null)
      .map((v) => `M0 ${(place(chart, 0, v).y * H).toFixed(1)}H${W}`)
      .join("");
    // W32 (R8): the curve in use — whose water the boiler gives now. Where Control state does not
    // say, nothing is marked and the main curve is drawn as ever.
    const source = waterSource(this.controlState());
    // The main curve is in use for another automation's circuit put on it too.
    const onMain = mainCurveGroups(this.installation);
    const inUse = (id: string) =>
      source != null && (id === MAIN_GROUP ? onMain : [id]).some((one) => source.groups.includes(one));
    const marked = (id: string, text: string) => (inUse(id) ? this.t("water_source.in_use", { name: text }) : text);
    const group = (m: MixingDrawn) => lineGroup(m.line);
    const mainIdle = source != null && !inUse(MAIN_GROUP);
    const now = shownMark ? pct(shownMark.outdoor, shownMark.water) : null;
    const boilerNow = boilerMark ? pct(boilerMark.outdoor, boilerMark.water) : null;
    const handle = draft ? pct(settings.design_outdoor, designWater(settings, draft)) : null;
    const effectAt = shown?.outdoor ?? 0;
    const label = [
      shown
        ? `${this.t("curve.where")}: ${t(shown.outdoor)} → ${t(shown.water)}${off ? `. ${this.offText(off)}` : ""}`
        : this.t("curve.title"),
      ...mixing.map((m) => this.mixingWhereText(m)),
      ...(inUse(MAIN_GROUP) ? [marked(MAIN_GROUP, this.t("water_source.main"))] : []),
      ...mixing.filter((m) => inUse(group(m))).map((m) => marked(group(m), m.name)),
    ].join(". ");
    const savedAt = this.saved ? waterAt(this.saved, effectAt) : null;
    const draftAt = draftPoints ? waterAt(draftPoints, effectAt) : null;
    const parameters = pageParameters(settings);
    const pace = parameters.filter((key) => !CURVE_PARAMETERS.includes(key));
    const changes = draft ? draftChanges(settings, draft) : {};
    // I28.9: the curve the sliders change, and the mixing circuits' drafts drawn.
    const editable = this.editable(settings);
    const chosen = mixing.find((m) => m.line.id === this.chosen && editable.some((l) => l.id === m.line.id)) ?? null;
    const changed = new Set(this.changedCircuits(settings).map((line) => line.id));
    const drafted = mixing.filter((m) => changed.has(m.line.id));
    const chosenSaved = chosen?.points ? waterAt(chosen.points, effectAt) : null;
    const chosenPoints = chosen && changed.has(chosen.line.id) ? (this.circuitAnswers[chosen.line.id]?.points ?? null) : null;
    const chosenDraft = chosen ? (chosenPoints ? waterAt(chosenPoints, effectAt) : changed.has(chosen.line.id) ? null : chosenSaved) : null;
    return this.frame(html`<div class="cols"><div class="col">
      <div class="where">
        <div class="muted small">${this.t("curve.where")}</div>
        ${shown ? html`<div class="big">${t(shown.outdoor)} → ${t(shown.water)}</div>` : nothing}
        ${where
          ? html`<div class="muted small">${this.t("curve.where_detail")}</div>`
          : off
            ? html`<div class="off">${this.offText(off)}</div>`
            : html`<div class="muted">${this.t("curve.where_none")}</div>`}
        ${mixing.length
          ? html`<ul class="mixing-where">
              ${mixing.map(
                (m) => html`<li data-circuit=${m.line.id}>
                  <i class="dot mix-dot c${m.line.colour}" aria-hidden="true"></i><span>${this.mixingWhereText(m)}</span>
                </li>`,
              )}
            </ul>`
          : nothing}
      </div>
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${waterTicks.map((v) => html`<span style="top: ${pct(0, v.at).top}">${v.label}</span>`)}
        </div>
        <div class="plot-wrap">
          <div class="plot" role="img" aria-label=${label}>
            <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
              ${svg`
                <path class="grid" d=${gridLines + `M${zero.toFixed(1)} 0V${H}`}></path>
                <path class="limit" d=${limits}></path>
                <path class=${draft ? "saved" : mainIdle ? "line idle" : "line"} d=${this.saved ? pathOf(chart, this.saved, W, H) : ""}></path>
                <path class="line" d=${draftPoints ? pathOf(chart, draftPoints, W, H) : ""}></path>
              `}
              ${mixing.map((m) =>
                m.points
                  ? svg`<path class="mixing c${m.line.colour}${inUse(group(m)) ? " in-use" : ""}" data-circuit=${m.line.id} d=${pathOf(chart, m.points, W, H)}></path>`
                  : nothing,
              )}
              ${drafted.map((m) => {
                const points = this.circuitAnswers[m.line.id]?.points;
                return points && points.length > 1
                  ? svg`<path class="mixing-draft c${m.line.colour}" data-circuit-draft=${m.line.id} d=${pathOf(chart, points, W, H)}></path>`
                  : nothing;
              })}
            </svg>
            ${past.map((p) => {
              const at = pct(p[0], p[1]);
              return html`<span class="past" style="left: ${at.left}; top: ${at.top}"></span>`;
            })}
            ${mixing.map((m) => {
              if (!m.at || !drawable(m.at.outdoor)) return nothing;
              const at = pct(m.at.outdoor, m.at.water);
              return html`<span
                class="mixing-now c${m.line.colour}"
                data-circuit=${m.line.id}
                style="left: ${at.left}; top: ${at.top}"
              ></span>`;
            })}
            <span class="limit-label" style="top: ${pct(0, bounds.highest).top}"
              >${this.t("curve.highest", { value: t(bounds.highest) })}</span
            >
            <span class="limit-label low" style="top: ${pct(0, bounds.lowest ?? chart.waterFrom).top}"
              >${bounds.lowest === null
                ? this.t("curve.lowest_none")
                : this.t("curve.lowest", { value: t(bounds.lowest) })}</span
            >
            ${now ? html`<span class="now" style="left: ${now.left}; top: ${now.top}"></span>` : nothing}
            ${boilerNow ? html`<span class="boiler" style="left: ${boilerNow.left}; top: ${boilerNow.top}"></span>` : nothing}
            ${handle && draft && !chosen
              ? html`<button
                  class="handle"
                  style="left: ${handle.left}; top: ${handle.top}"
                  aria-label=${this.t("curve.handle", {
                    outdoor: t(settings.design_outdoor),
                    water: t(designWater(settings, draft)),
                  })}
                  @pointerdown=${(e: PointerEvent) => this.onPointer(e, chart)}
                  @pointermove=${(e: PointerEvent) => this.onPointer(e, chart)}
                  @pointerup=${(e: PointerEvent) => this.onPointer(e, chart)}
                  @pointercancel=${(e: PointerEvent) => this.onPointer(e, chart)}
                  @keydown=${(e: KeyboardEvent) => this.onKey(e)}
                ></button>`
              : nothing}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${axisTicks(chart.outdoorFrom, chart.outdoorTo, 10).map((v) => {
              // I15.2: a label at either end of the axis ends there, inside the chart, instead of
              // centring on its tick — centred, the first and the last one were cut at the card's
              // edge.
              const x = place(chart, v.at, chart.waterFrom).x;
              const edge = x < 0.04 ? "first" : x > 0.96 ? "last" : "";
              return html`<span class=${edge} style="left: ${pct(v.at, chart.waterFrom).left}">${formatNumber(v.label, lang, 0)}</span>`;
            })}
          </div>
          <div class="muted small center">${this.t("curve.axis", { unit: temperatureUnit() })}</div>
        </div>
      </div>
      <div class="legend">
        <span><i class="dot now-dot"></i>${this.t("curve.legend_now")}</span>
        ${boilerNow ? html`<span><i class="diamond"></i>${this.t("curve.legend_boiler")}</span>` : nothing}
        ${switchedOff
          ? past.length
            ? html`<span><i class="dot past-dot"></i>${this.t("curve.legend_days_boiler")}</span>`
            : nothing
          : html`<span><i class="dot past-dot"></i>${this.t("curve.legend_days")}</span>`}
        ${draft
          ? html`<span><i class="dash"></i>${this.t("curve.legend_saved")}</span>
              <span><i class="solid"></i>${this.t("curve.legend_draft")}</span>`
          : nothing}
        ${source
          ? html`<span data-circuit=${MAIN_GROUP} ?data-in-use=${inUse(MAIN_GROUP)}
              ><i class="${draft ? "dash" : "solid"} ${mainIdle ? "idle" : ""}"></i>${marked(MAIN_GROUP, this.t("water_source.main"))}</span
            >`
          : nothing}
        ${mixing.map(
          (m) => html`<span data-circuit=${m.line.id} ?data-in-use=${inUse(group(m))}
            ><i class="mix-dash c${m.line.colour}"></i>${marked(group(m), this.mixingLegend(m))}</span
          >`,
        )}
        ${drafted.map(
          (m) => html`<span data-circuit-draft=${m.line.id}
            ><i class="mix-solid c${m.line.colour}"></i>${this.t("curve.legend_mixing_draft", { name: m.name })}</span
          >`,
        )}
      </div>
      </div><div class="col">
      ${draft
        ? html`<div class="preview">
            <p class="muted small">${this.t("curve.preview_hint")}</p>
            ${editable.length
              ? html`<div class="which" role="group" aria-labelledby="which-label">
                  <span class="muted small" id="which-label">${this.t("curve.which")}</span>
                  <button
                    class="outline"
                    data-curve="main"
                    aria-pressed=${chosen ? "false" : "true"}
                    @click=${() => (this.chosen = "")}
                  >
                    ${this.t("curve.which_main")}
                  </button>
                  ${mixing
                    .filter((m) => editable.some((l) => l.id === m.line.id))
                    .map(
                      (m) => html`<button
                        class="outline"
                        data-curve=${m.line.id}
                        aria-pressed=${chosen?.line.id === m.line.id ? "true" : "false"}
                        @click=${() => (this.chosen = m.line.id)}
                      >
                        <i class="dot mix-dot c${m.line.colour}" aria-hidden="true"></i>${m.name}
                      </button>`,
                    )}
                </div>`
              : nothing}
            ${chosen
              ? html`${CIRCUIT_PARAMETERS.map((key) => this.circuitControl(settings, chosen.line, key))}
                  ${chosenSaved != null && chosenDraft != null
                    ? html`<p>
                        ${this.t("curve.preview_effect_mixing", {
                          name: chosen.name,
                          outdoor: t(effectAt),
                          saved: t(chosenSaved),
                          draft: t(chosenDraft),
                        })}
                      </p>`
                    : nothing}
                  ${(changed.has(chosen.line.id) ? (this.circuitAnswers[chosen.line.id]?.problems ?? []) : []).map(
                    (key) => html`<p class="problem" role="alert">${this.problemText(key)}</p>`,
                  )}`
              : html`${parameters.filter((key) => CURVE_PARAMETERS.includes(key)).map((key) => this.control(settings, draft, key))}
                  ${savedAt != null && draftAt != null
                    ? html`<p>${this.t("curve.preview_effect", { outdoor: t(effectAt), saved: t(savedAt), draft: t(draftAt) })}</p>`
                    : nothing}
                  ${(this.draftAnswer?.problems ?? []).map(
                    (key) => html`<p class="problem" role="alert">${this.problemText(key)}</p>`,
                  )}`}
            ${pace.length
              ? html`<h4>${this.t("curve.pace")}</h4>
                  ${pace.map((key) => this.control(settings, draft, key))}`
              : nothing}
            <div class="actions">
              <button
                class="primary"
                ?disabled=${!this.canSave(settings)}
                @click=${() => {
                  this.saveNote = "";
                  this.confirmSave = true;
                }}
              >
                ${this.saving ? this.t("curve.saving") : this.t("curve.save")}
              </button>
              <button
                class="text"
                @click=${() => {
                  this.setDraft(draftOf(settings));
                  this.circuitDrafts = circuitDraftsOf(editable);
                  this.circuitAnswers = {};
                }}
              >
                ${this.t("curve.reset")}
              </button>
            </div>
            ${this.isAdmin ? nothing : html`<p class="muted small">${this.t("curve.admin_only")}</p>`}
            <p class="muted small">${this.t("curve.preview_note")}</p>
            <dialog aria-labelledby="save-title" @cancel=${() => (this.confirmSave = false)}>
              <h2 id="save-title">${this.t("curve.save_title")}</h2>
              <dl>
                ${parameters
                  .filter((key) => key in changes)
                  .map(
                    (key) => html`<dt>${this.t(`curve.param.${key}`)}</dt>
                      <dd>
                        ${this.valueText(settings, key, savedValue(settings, key))}
                        → ${this.valueText(settings, key, changes[key] ?? null)}
                      </dd>`,
                  )}
                ${CURVE_PARAMETERS.some((key) => key in changes)
                  ? html`<dt>${this.t("curve.save_point")}</dt>
                      <dd>${t(settings.design_flow)} → ${t(designWater(settings, draft))}</dd>`
                  : nothing}
                ${drafted.map((m) => {
                  const own = circuitDraftChanges(m.line, this.circuitDrafts[m.line.id]);
                  return CIRCUIT_PARAMETERS.filter((key) => key in own).map(
                    (key) => html`<dt data-circuit=${m.line.id}>
                        ${this.t("curve.param_mixing", { name: m.name, param: this.t(`curve.param.${key}`) })}
                      </dt>
                      <dd>
                        ${this.circuitValueText(settings, m.line, key, m.line.settings[key] ?? 0)}
                        → ${this.circuitValueText(settings, m.line, key, own[key] ?? 0)}
                      </dd>`,
                  );
                })}
              </dl>
              <p class="muted">${this.t("curve.save_body")}</p>
              <div class="actions end">
                <button class="text" @click=${() => this.save(false)}>${this.t("control.cancel")}</button>
                <button class="primary" @click=${() => this.save(true)}>${this.t("curve.save")}</button>
              </div>
            </dialog>
          </div>`
        : html`<dl>
            <dt>${this.t("curve.param.slope")}</dt>
            <dd>${this.valueText(settings, "slope", settings.slope)}</dd>
            <dt>${this.t("curve.param.shift")}</dt>
            <dd>${this.valueText(settings, "shift", settings.shift)}</dd>
            <dt>${this.t("curve.design_point")}</dt>
            <dd>${t(settings.design_outdoor)} → ${t(settings.design_flow)}</dd>
            <dt>${this.t("curve.limits")}</dt>
            <dd>${bounds.lowest === null ? "—" : t(bounds.lowest)} / ${t(bounds.highest)}</dd>
            ${bounds.lowest === null
              ? html`<dd class="hint">${this.t("curve.lowest_missing")}</dd>`
              : nothing}
            ${pace.map(
              (key) => html`<dt>${this.t(`curve.param.${key}`)}</dt>
                <dd>${this.valueText(settings, key, savedValue(settings, key))}</dd>`,
            )}
            ${mixing.map(
              (m) => html`<dt data-circuit=${m.line.id}>${m.name}</dt>
                <dd>${this.mixingSetting(m.line)}</dd>`,
            )}
          </dl>`}
      ${this.saveNote ? html`<p class="note" role="status">${this.saveNote}</p>` : nothing}
      ${this.retry.waiting ? html`<p class="muted small">${this.t("panel.reconnecting")}</p>` : nothing}
      ${this.error ? html`<p class="problem" role="alert">${this.error}</p>` : nothing}
      ${this.viewOnly
        ? nothing
        : html`<a class="settings" href="/config/integrations/integration/vtherm_smart_boiler">${this.t("curve.open_settings")}</a>`}
    </div></div>`);
  }

  private frame(body: unknown) {
    const settings = this.settings;
    // The panel opens for anyone to preview; only an administrator saves.
    const offered = settings != null && !this.viewOnly;
    const label = this.draft ? this.t("curve.preview_close") : this.t("curve.preview");
    return html`<section class="card">
      <div class="head">
        <h3>${this.t("curve.title")}</h3>
        ${offered
          ? html`<button class="outline" aria-pressed=${this.draft ? "true" : "false"} @click=${() => this.togglePreview()}>
              ${label}
            </button>`
          : nothing}
      </div>
      ${body}
    </section>`;
  }

  static styles = css`
    :host {
      display: block;
      /* A row of its own on the Overview (the owner, 2026-12-06): wide, the chart and its
         figures side by side; narrow — a phone, a dashboard column — one under the other. */
      container-type: inline-size;
      --sb-curve: #2a78d6;
      --sb-now: #eb6834;
      --sb-past: #9c9a93;
      --sb-boiler: var(--primary-text-color, #212121);
      /* I28.5: the mixing circuits' lines, from the page's palette (the Overview's return,
         demand and hot-water lines), none of the colours above. */
      --sb-mixing-0: #1baf7a;
      --sb-mixing-1: #7f56d9;
      --sb-mixing-2: #c2449f;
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
    /* W57: inside a widget of the VTherm Dashboard, which draws the card itself — no box of its
       own (the attribute "plain"), and the title as the other widgets' titles. */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    .head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    :host([plain]) h3 {
      margin: 0 0 8px;
      font-size: 1rem;
      line-height: 1.3;
      overflow-wrap: anywhere;
    }
    :host([plain]) .where {
      margin-top: 0;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .center {
      text-align: center;
      margin-top: 4px;
    }
    .where {
      margin: 10px 0 12px;
      padding: 10px 12px;
      border-radius: 10px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
    }
    .big {
      font-size: 22px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }
    /* I15.2: with control not setting the water, one plain line on the curve and the boiler. */
    .off {
      font-size: 13px;
      margin-top: 2px;
    }
    .chart {
      display: flex;
      gap: 6px;
    }
    @container (min-width: 820px) {
      .cols {
        display: grid;
        grid-template-columns: minmax(0, 3fr) minmax(280px, 2fr);
        gap: 24px;
        align-items: start;
      }
      .yaxis,
      .plot {
        height: 340px;
      }
    }
    .yaxis {
      position: relative;
      width: 26px;
      flex: none;
      height: 280px;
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
      height: 280px;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      overflow: visible;
    }
    .grid,
    .limit,
    .line,
    .saved {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
    }
    .limit {
      stroke: var(--secondary-text-color);
      stroke-width: 1px;
      stroke-dasharray: 6 5;
    }
    .line {
      stroke: var(--sb-curve);
      stroke-width: 2.5px;
    }
    /* W32 (R8): the main curve while another circuit's water is given, or nobody's: paler. */
    .line.idle,
    .solid.idle {
      opacity: 0.4;
    }
    .saved {
      stroke: var(--secondary-text-color);
      stroke-width: 2px;
      stroke-dasharray: 6 5;
    }
    /* I28.5: a mixing circuit's own water, dashed in its own colour; its "where we are" a smaller
       dot of that colour, under the main one. */
    .mixing {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
      stroke-linecap: round;
      stroke-width: 2.5px;
      stroke-dasharray: 9 6;
    }
    /* W32 (R8): the circuit whose water the boiler gives now. */
    .mixing.in-use {
      stroke-width: 4px;
    }
    /* I28.9: a mixing circuit's draft, solid in its colour over its saved dashed line. */
    .mixing-draft {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
      stroke-linecap: round;
      stroke-width: 3px;
    }
    .mix-solid {
      display: inline-block;
      width: 16px;
      border-top: 3px solid;
    }
    .mixing-draft.c0,
    .mix-solid.c0 {
      stroke: var(--sb-mixing-0);
      border-top-color: var(--sb-mixing-0);
    }
    .mixing-draft.c1,
    .mix-solid.c1 {
      stroke: var(--sb-mixing-1);
      border-top-color: var(--sb-mixing-1);
    }
    .mixing-draft.c2,
    .mix-solid.c2 {
      stroke: var(--sb-mixing-2);
      border-top-color: var(--sb-mixing-2);
    }
    .which {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      margin: 4px 0 12px;
    }
    .which button {
      min-height: 44px;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .mixing.c0,
    .mix-dash.c0 {
      stroke: var(--sb-mixing-0);
      border-top-color: var(--sb-mixing-0);
    }
    .mixing.c1,
    .mix-dash.c1 {
      stroke: var(--sb-mixing-1);
      border-top-color: var(--sb-mixing-1);
    }
    .mixing.c2,
    .mix-dash.c2 {
      stroke: var(--sb-mixing-2);
      border-top-color: var(--sb-mixing-2);
    }
    .mixing-now {
      position: absolute;
      width: 12px;
      height: 12px;
      margin: -6px 0 0 -6px;
      border-radius: 50%;
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
      pointer-events: none;
    }
    .mixing-now.c0,
    .mix-dot.c0 {
      background: var(--sb-mixing-0);
    }
    .mixing-now.c1,
    .mix-dot.c1 {
      background: var(--sb-mixing-1);
    }
    .mixing-now.c2,
    .mix-dot.c2 {
      background: var(--sb-mixing-2);
    }
    .mix-dash {
      display: inline-block;
      width: 16px;
      border-top: 2.5px dashed;
    }
    .mixing-where {
      list-style: none;
      margin: 6px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 2px;
      font-size: 13px;
    }
    .mixing-where li {
      display: flex;
      align-items: baseline;
      gap: 6px;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .mixing-where .dot {
      flex: none;
    }
    .past {
      position: absolute;
      width: 7px;
      height: 7px;
      margin: -3.5px 0 0 -3.5px;
      border-radius: 50%;
      background: var(--sb-past);
      opacity: 0.7;
      pointer-events: none;
    }
    .now {
      position: absolute;
      width: 16px;
      height: 16px;
      margin: -8px 0 0 -8px;
      border-radius: 50%;
      background: var(--sb-now);
      box-shadow: 0 0 0 3px var(--card-background-color, #fff), 0 0 0 4px var(--sb-now);
      pointer-events: none;
    }
    /* I15.2: the boiler's own water now, with control not setting it: a diamond, apart from
       "where we are" on the curve. */
    .boiler {
      position: absolute;
      width: 11px;
      height: 11px;
      margin: -5.5px 0 0 -5.5px;
      transform: rotate(45deg);
      background: var(--sb-boiler);
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
      pointer-events: none;
    }
    .handle {
      position: absolute;
      width: 28px;
      height: 28px;
      margin: -14px 0 0 -14px;
      border-radius: 50%;
      border: 0;
      padding: 0;
      background: var(--sb-curve);
      box-shadow: 0 0 0 4px var(--card-background-color, #fff), 0 0 0 5px var(--sb-curve), 0 4px 12px rgba(0, 0, 0, 0.25);
      cursor: grab;
      touch-action: none;
      z-index: 2;
    }
    .handle:focus-visible {
      outline: 3px solid var(--primary-text-color);
      outline-offset: 6px;
    }
    .limit-label {
      position: absolute;
      right: 2px;
      transform: translateY(-115%);
      font-size: 11px;
      color: var(--secondary-text-color);
      pointer-events: none;
    }
    /* W30, D2 (a): each label stands at the end of the chart where the curve is far from its
       line — "highest" at the right, the warm end where the curve is low, "lowest" at the left,
       the cold end where the curve is high — so neither sits on the curve's ends. */
    .limit-label.low {
      left: 2px;
      right: auto;
    }
    .xaxis {
      position: relative;
      height: 16px;
      margin-top: 4px;
    }
    .xaxis span {
      position: absolute;
      transform: translateX(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
    }
    .xaxis span.first {
      transform: none;
    }
    .xaxis span.last {
      transform: translateX(-100%);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 14px;
      font-size: 12px;
      color: var(--secondary-text-color);
      margin: 8px 0 12px 32px;
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
    }
    .now-dot {
      background: var(--sb-now);
    }
    .past-dot {
      background: var(--sb-past);
    }
    .diamond {
      display: inline-block;
      width: 7px;
      height: 7px;
      margin: 0 1px;
      transform: rotate(45deg);
      background: var(--sb-boiler);
    }
    .dash,
    .solid {
      display: inline-block;
      width: 16px;
      border-top: 2px solid var(--sb-curve);
    }
    .dash {
      border-top: 2px dashed var(--secondary-text-color);
    }
    dl {
      display: grid;
      /* W32: a long value (a circuit's own curve) breaks into lines before it takes its name's
         room; a short one keeps its line, as the name has all it leaves. */
      grid-template-columns: minmax(110px, 1fr) minmax(0, auto);
      gap: 6px 16px;
      margin: 0;
    }
    dt {
      min-width: 0;
      overflow-wrap: anywhere;
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    dd {
      margin: 0;
      font-weight: 600;
      font-size: 13px;
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    dd.hint {
      grid-column: 1 / -1;
      font-weight: 400;
      text-align: left;
      color: var(--secondary-text-color);
    }
    .preview {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .preview p {
      margin: 0;
    }
    .field {
      display: flex;
      flex-direction: column;
      gap: 2px;
      font-size: 13px;
    }
    .field input {
      width: 100%;
      accent-color: var(--primary-color);
    }
    .param {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .preview h4 {
      margin: 8px 0 0;
      font-size: 14px;
      font-weight: 600;
    }
    .problem {
      color: var(--error-color, #db4437);
      font-size: 13px;
    }
    button.outline,
    button.text {
      appearance: none;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: transparent;
      color: var(--primary-color);
    }
    button.outline {
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
    }
    button.outline[aria-pressed="true"] {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
    }
    button.text {
      border: 0;
      align-self: flex-start;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .actions.end {
      justify-content: flex-end;
      margin-top: 16px;
    }
    button.primary {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 40px;
      padding: 0 16px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    button.primary:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }
    .note {
      font-size: 13px;
      margin: 10px 0 0;
    }
    .settings {
      display: inline-block;
      margin-top: 12px;
      font-size: 13px;
      color: var(--primary-color);
    }
    dialog {
      border: 0;
      border-radius: var(--ha-dialog-border-radius, 16px);
      padding: 24px;
      box-sizing: border-box; /* within a phone's width, padding included */
      max-width: 440px;
      width: calc(100% - 32px);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      font-size: 14px;
    }
    dialog::backdrop {
      background: rgba(0, 0, 0, 0.45);
    }
    dialog h2 {
      margin: 0 0 12px;
      font-size: 20px;
    }
    .preview dialog p {
      margin: 12px 0 0;
    }
  `;
}

if (!customElements.get(CURVE_TAG)) {
  customElements.define(CURVE_TAG, SmartBoilerCurve);
}
