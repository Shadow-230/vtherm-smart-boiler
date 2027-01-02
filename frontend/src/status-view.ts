// The Status and alarms tab (docs/en/development/plans/plan-i10-boiler-page.md, I10.5): the boiler
// diagnosis with what each of its figures means (I15.3), the alarms, the signals' health, the
// building values and the lowest water temperature suggested — the rest from the plugin's own
// entities, in its own words (its translations, loaded through Home Assistant). An administrator
// can forget a measured building value with the plugin's own buttons, after confirming; nothing
// else changes here.
import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { shortfallText } from "./alarms";
import { boilerSetpoint, boilerSetpointText } from "./boiler-setpoint";
import { errorText } from "./errors";
import { formatDifference, formatNumber, formatTemperature, numberOf } from "./format";
import { circuitName } from "./circuit-name";
import { localize } from "./localize";
import { mixingSignals, type MixingSignal } from "./mixing";
import {
  SAYS_STATUS,
  alarmList,
  breakBand,
  breaksOther,
  buildingValue,
  daysReadBack,
  diagnosisBasis,
  diagnosisBreaks,
  diagnosisReasons,
  diagnosisSizing,
  entityText,
  EARLY_MIN_DAYS,
  THRESHOLD_VAGUE_K,
  hasSomethingToReset,
  houseWait,
  lowestWaterLook,
  lowestWaterWhy,
  lowestWaterWords,
  outdoorCutoff,
  outdoorSilenceLines,
  reasonCause,
  reasonFigures,
  reasonSentence,
  signalList,
  windowDays,
  type AlarmInfo,
  type BreakRow,
  type BuildingProgress,
  type BuildingValue,
  type DiagnosisBasis,
  type Localize,
  type ReasonFormat,
  type ReasonInfo,
  type Severity,
  type SignalStatus,
  type Sizing,
} from "./status";
import { profileZone, userLocale } from "./time";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { attributeCelsius, differenceFromShown, entityCelsius, temperatureUnit } from "./units";
import { secondAlone, secondAloneText } from "./second-circuit";
import { heatCallReason, limitNotKnown, LOCK_ALARM, namesShort, valveGuard, valveLockLines, valveReason } from "./valves";
import { waterSource, waterSourceNames, waterSourceText } from "./water-source";
import { momentLabel } from "./why";

export const STATUS_TAG = "vtherm-smart-boiler-status";

/** The building values: the sensor, its reset button, the button that undoes the reset (W34), the
 * digits shown. */
const BUILDING: [sensor: string, button: string, restore: string, digits: number][] = [
  ["loss_coefficient", "reset_loss_coefficient", "restore_loss_coefficient", 3],
  ["heating_threshold", "reset_heating_threshold", "restore_heating_threshold", 1],
];

/** The confirmation each button asks for: what a reset costs (W34), or what its undo brings back. */
const CONFIRM_TEXT: Record<string, string> = {
  reset_loss_coefficient: "checks.reset_confirm_loss",
  reset_heating_threshold: "checks.reset_confirm_threshold",
};

const ICONS: Record<Severity | SignalStatus | ReasonInfo["kind"], string> = {
  alarm: "!",
  warning: "!",
  unknown: "?",
  not_applicable: "–",
  clear: "✓",
  ok: "✓",
  stale: "!",
  unavailable: "!",
  not_mapped: "–",
  problem: "!",
  info: "i",
  missing: "?",
  data: "…",
  fine: "✓",
};

export class SmartBoilerStatus extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    texts: { attribute: false },
    confirming: { state: true },
    error: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** The plugin's own texts, once Home Assistant has loaded them (the panel asks). */
  declare texts: Localize | null;
  /** The building value whose reset waits for confirmation. */
  declare confirming: string;
  declare error: string;

  constructor() {
    super();
    this.texts = null;
    this.confirming = "";
    this.error = "";
  }

  protected willUpdate(): void {
    // Home Assistant's dark theme: the status colours have their own steps there.
    this.toggleAttribute("dark", this.hass?.themes?.darkMode === true);
  }

  updated(): void {
    const dialog = this.renderRoot.querySelector("dialog");
    if (!dialog) return;
    if (this.confirming && !dialog.open) dialog.showModal();
    if (!this.confirming && dialog.open) dialog.close();
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  private entity(key: string): HassEntity | undefined {
    const id = this.installation?.entities[key];
    return id ? this.hass?.states[id] : undefined;
  }

  /** An entity's name in the plugin's words, else its friendly name, else its key. */
  private nameOf(platform: "sensor" | "binary_sensor" | "button", key: string): string {
    const friendly = this.entity(key)?.attributes.friendly_name;
    return entityText(this.texts, platform, key, "name", typeof friendly === "string" ? friendly : key);
  }

  /** A room's name as the plugin gives it, else its thermostat's in Home Assistant, else its ID. */
  private roomName(id: string): string {
    const friendly = this.hass?.states[id]?.attributes?.friendly_name;
    const names = [this.installation?.room_names?.[id], friendly];
    return names.find((name): name is string => typeof name === "string" && name.trim() !== "") ?? id;
  }

  private moreInfo(entityId: string | undefined): void {
    if (!entityId) return;
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }

  private number(value: number | null, digits: number): string {
    return formatNumber(value, this.language, digits);
  }

  // ---------------------------------------------------------------------- the boiler diagnosis

  /** How the page writes a reason's figures: its texts, numbers in the user's language, and
   * temperatures in Home Assistant's unit. */
  private get format(): ReasonFormat {
    return {
      t: (key, values) => this.t(key, values),
      number: (value, digits) => this.number(value, digits),
      temperature: (value) => formatTemperature(attributeCelsius(value), this.language, 0),
    };
  }

  /** I15.3: the boiler's own condition — fine, worth a look, or not enough data — with what each
   * figure means; never a word on control. */
  private diagnosisCard(): TemplateResult | typeof nothing {
    const sensor = this.entity("verdict");
    if (!sensor) return nothing;
    const state = sensor.state;
    const known = ["fine", "worth_a_look", "not_enough_data"].includes(state);
    const stateText = known
      ? entityText(this.texts, "sensor", "verdict", `state.${state}`, this.hass?.formatEntityState?.(sensor) ?? state)
      : this.t("checks.not_known");
    const reasons = diagnosisReasons(sensor);
    const basis = known ? diagnosisBasis(sensor) : null;
    const sizing = diagnosisSizing(sensor);
    const format = this.format;
    // I22.10: the starts of the last 24 h beside the window's — the Burner tab's tile.
    const day = numberOf(this.entity("starts_per_hour")?.state);
    return html`<section class="card">
      <div class="head">
        <h3>${this.t("checks.diagnosis_title")}</h3>
        <button class="link" @click=${() => this.moreInfo(sensor.entity_id)}>${this.t("checks.history")}</button>
      </div>
      <div class="verdict ${known ? state : "none"}">${stateText}</div>
      ${basis?.provisional && state !== "not_enough_data"
        ? html`<p class="muted small">
            ${this.t(basis.provisionalCause ? `checks.provisional_${basis.provisionalCause}` : "checks.provisional")}
          </p>`
        : nothing}
      ${this.seasonLine(basis)} ${this.sinceLine(sensor)}
      <p class="muted small">
        ${this.t("checks.diagnosis_hint")}${basis?.splitGuessed ? html` ${this.t("checks.split_guessed")}` : nothing}
      </p>
      ${reasons.length
        ? html`<ul class="rows">
            ${reasons.map((reason) => {
              const detail = reason.detail
                ? entityText(this.texts, "sensor", "verdict", `state_attributes.detail.state.${reason.detail}`, "")
                : "";
              const context = { window: windowDays(reason, reasons), method: basis?.startsMethod ?? null, day };
              const waits = this.waitText(houseWait(reason.detail, (key) => buildingValue(this.entity(key))));
              const sentence = detail
                ? [waits, `${detail}.`].filter(Boolean).join(" ")
                : reasonSentence(reason, sizing, format, context);
              const figures = reasonFigures(reason, format, context).join(" · ");
              const cause = reasonCause(reason, format);
              return html`<li class="row">
                <span class="mark ${reason.kind}" aria-hidden="true">${ICONS[reason.kind]}</span>
                <span class="what">
                  <span>${entityText(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${reason.code}`, reason.code)}</span>
                  <span class="muted small">${sentence}</span>
                  ${figures ? html`<span class="muted small value">${figures}</span>` : nothing}
                  ${cause ? html`<span class="small cause">${cause}</span>` : nothing}
                </span>
                <span class="sr">${this.t(`checks.kind_${reason.kind}`)}</span>
              </li>`;
            })}
          </ul>`
        : nothing}
      ${this.breaksTable(sensor)} ${this.sizingLine(sizing)}
    </section>`;
  }

  /** I20.2: the burner's breaks of the last days by outdoor band — the flame's hours on, the
   * rests, the boiler going out under a call, the short gaps in the call and hot water — the
   * band holding the crossover marked; the breaks not told and across a restart below. */
  private breaksTable(sensor: HassEntity): TemplateResult | typeof nothing {
    const table = diagnosisBreaks(sensor);
    if (!table) return nothing;
    const format = this.format;
    const count = (value: number) => this.number(value, 0);
    const days = table.days == null ? "—" : this.number(table.days, 0);
    const marked = table.rows.some((row) => row.crossover) && table.crossover != null;
    // U4 (the owner, 2026-12-07: the table wider than its card): short headers, a band that may
    // wrap between its temperatures, each kept with its unit; where the card is narrow, each band
    // a line of values labelled by their columns' headers (the styles), the table's roles kept.
    const kept = (text: string) => text.replace(/ /g, "\u00a0");
    const bandOf = (row: BreakRow) => {
      // One break only, before its upper end: "od -10 °C" over "do -5 °C".
      if (row.low == null || row.high == null) return breakBand(row, format);
      const low = kept(format.temperature(row.low));
      const text = kept(this.t("checks.breaks_range", { low, high: kept(format.temperature(row.high)) }));
      return text.replace(`${low}\u00a0`, `${low} `);
    };
    const headers = ["burning", "rest", "cycling_rooms_short", "cycling_at_setpoint", "short_gap", "hot_water"].map(
      (key) => this.t(`checks.breaks_${key}`),
    );
    const cell = (column: number, value: string) => html`<td role="cell" data-label=${headers[column]}>${value}</td>`;
    return html`<div class="breaks">
      <h4>${this.t("checks.breaks_title")}</h4>
      <p class="muted small">${this.t("checks.breaks_hint", { days })}</p>
      <div class="scroll">
        <table class="small value" role="table">
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">${this.t("checks.breaks_band")}</th>
              ${headers.map((header) => html`<th scope="col" role="columnheader">${header}</th>`)}
            </tr>
          </thead>
          <tbody role="rowgroup">
            ${table.rows.map(
              (row) => html`<tr role="row" class=${row.crossover ? "crossover" : ""}>
                <th scope="row" role="rowheader">${bandOf(row)}${row.crossover ? "\u00a0◆" : ""}</th>
                ${cell(0, this.t("checks.breaks_hours", { value: this.number(row.burnHours, 1) }))}
                ${cell(1, count(row.rest))} ${cell(2, count(row.cyclingRoomsShort))}
                ${cell(3, count(row.cyclingAtSetpoint))} ${cell(4, count(row.shortGap))} ${cell(5, count(row.hotWater))}
              </tr>`,
            )}
          </tbody>
        </table>
      </div>
      ${marked
        ? html`<p class="muted small">
            ${this.t("checks.breaks_crossover", { crossover: format.temperature(table.crossover as number) })}
          </p>`
        : nothing}
      ${table.unknown || table.restart || table.interfaceRestart
        ? html`<p class="muted small">${breaksOther(table, format)}</p>`
        : nothing}
    </div>`;
  }

  /** I22.14: the day monitoring began and, where the diagnosis keeps days from before it, that
   * they were read back from Home Assistant's history — so more days kept than days monitored
   * reads as it is. */
  private sinceLine(sensor: HassEntity): TemplateResult | typeof nothing {
    const since = sensor.attributes.monitoring_since;
    const date = typeof since === "string" ? new Date(since) : null;
    if (!date || Number.isNaN(date.getTime())) return nothing;
    const shown = date.toLocaleDateString(this.language, {
      day: "numeric",
      month: "long",
      year: "numeric",
      timeZone: profileZone(this.hass),
    });
    const readBack = daysReadBack(sensor);
    return html`<p class="muted small">
      ${readBack == null
        ? this.t("checks.since", { date: shown })
        : this.t("checks.since_read_back", { date: shown, count: String(readBack) })}
    </p>`;
  }

  /** The days with heating the diagnosis rests on, the days under control among them and the
   * share of the heating season it has not seen yet, with the season it weighs to. */
  private seasonLine(basis: DiagnosisBasis | null): TemplateResult | typeof nothing {
    if (!basis) return nothing;
    const parts: string[] = [];
    if (basis.heatingDays != null) parts.push(this.t("checks.heating_days", { count: String(basis.heatingDays) }));
    if (basis.underControl) parts.push(this.t("checks.under_control", { count: String(basis.underControl) }));
    if (basis.unseen != null)
      parts.push(
        this.t("checks.season_unseen", {
          value: `${this.number(basis.unseen * 100, 0)} %`,
          reference: this.t(`checks.reference_${basis.reference ?? "average_climate"}`),
        }),
      );
    return parts.length ? html`<p class="muted small">${parts.join(" · ")}</p>` : nothing;
  }

  /** I13.4: the boiler's outputs against the house's design load, each where known, and whether
   * its smallest output suits the house. */
  private sizingLine(sizing: Sizing | null): TemplateResult | typeof nothing {
    if (!sizing) return nothing;
    const parts: string[] = [];
    if (sizing.minPower != null) parts.push(this.t("checks.sizing_min", { value: this.number(sizing.minPower, 1) }));
    if (sizing.maxPower != null) parts.push(this.t("checks.sizing_max", { value: this.number(sizing.maxPower, 1) }));
    const outdoor = sizing.designOutdoor == null ? "—" : this.format.temperature(sizing.designOutdoor);
    if (sizing.designLoad != null)
      parts.push(this.t("checks.sizing_load", { value: this.number(sizing.designLoad, 1), outdoor }));
    const percent = (v: number | null) => (v == null ? "—" : `${this.number(v * 100, 0)} %`);
    const judged =
      sizing.tooLarge == null
        ? ""
        : this.t(sizing.tooLarge ? "checks.sizing_too_large" : "checks.sizing_fits", {
            ratio: percent(sizing.minToDesign),
            outdoor,
            large: percent(sizing.largeFrom),
          });
    return html`<p class="muted small"><b>${this.t("checks.sizing")}:</b> ${parts.join(" · ")}</p>
      ${judged ? html`<p class="muted small">${judged}</p>` : nothing}`;
  }

  // -------------------------------------------------------------------------------- the alarms

  private alarmReason(alarm: AlarmInfo): string {
    if (!alarm.reason) return "";
    const path =
      SAYS_STATUS.has(alarm.key)
        ? `state_attributes.status.state.${alarm.reason}`
        : `state_attributes.reason.state.${alarm.reason}`;
    return entityText(this.texts, "binary_sensor", alarm.key, path, "");
  }

  private alarmRow(alarm: AlarmInfo): TemplateResult {
    const reason = alarm.severity === "clear" ? "" : this.alarmReason(alarm);
    const limitName = entityText(this.texts, "binary_sensor", alarm.key, "state_attributes.limit.name", "");
    const judged = alarm.severity !== "clear" && alarm.severity !== "not_applicable";
    const limit =
      alarm.limit != null && judged && limitName
        ? `${limitName}: ${this.number(alarm.limit, alarm.limit % 1 === 0 ? 0 : 1)}`
        : "";
    // I16.4: frequent starts' likely cause, as their why names it.
    const cause = alarm.cause && alarm.severity !== "clear" ? this.t(`why.finding_${alarm.cause}`) : "";
    // I31.10: a trend short of samples, which window lacks how many.
    const short =
      alarm.shortfall && alarm.severity !== "clear"
        ? shortfallText((k, v) => this.t(k, v), alarm.key, alarm.shortfall)
        : "";
    // W32: which circuits, and whose water it was, where the house has more than one.
    const named = (attribute: string, value: string) =>
      `${entityText(this.texts, "binary_sensor", alarm.key, `state_attributes.${attribute}.name`, attribute)}: ${value}`;
    // W61: the lock's alarm names its circuits among its own lines (below), not here.
    const circuits =
      alarm.circuits && alarm.severity !== "clear" && alarm.key !== LOCK_ALARM
        ? named("circuits", alarm.circuits.join(", "))
        : "";
    const waterOf =
      alarm.waterOf && alarm.severity !== "clear"
        ? named(
            "water_of",
            entityText(
              this.texts,
              "binary_sensor",
              alarm.key,
              `state_attributes.water_of.state.${alarm.waterOf}`,
              alarm.waterOf,
            ),
          )
        : "";
    // W21: which outdoor sensor is silent, and the rooms VT has cut so far.
    const silence = outdoorSilenceLines((k, v) => this.t(k, v), this.hass?.states ?? {}, alarm.key, alarm.entityId);
    // W61: the rooms without heat, the valves and the circuits the lock names.
    const lock = valveLockLines((k, v) => this.t(k, v), this.hass?.states ?? {}, alarm.key, alarm.entityId);
    const detail = [circuits, waterOf, ...silence, ...lock, reason, short, limit, cause].filter(Boolean).join(" · ");
    return html`<li>
      <button class="row action" @click=${() => this.moreInfo(alarm.entityId)}>
        <span class="mark ${alarm.severity}" aria-hidden="true">${ICONS[alarm.severity]}</span>
        <span class="what">
          <span>${this.nameOf("binary_sensor", alarm.key)}</span>
          ${detail ? html`<span class="muted small">${detail}</span>` : nothing}
        </span>
        <span class="chip ${alarm.severity}">${this.t(`checks.severity_${alarm.severity}`)}</span>
      </button>
    </li>`;
  }

  private alarmsCard(): TemplateResult {
    const alarms = alarmList(this.installation?.entities ?? {}, this.hass?.states ?? {}, this.installation?.features_of);
    // I31.10: one that does not apply is neither shown with the rest nor among the clear ones.
    const shown = alarms.filter((a) => a.severity !== "clear" && a.severity !== "not_applicable");
    const notApplicable = alarms.filter((a) => a.severity === "not_applicable");
    const clear = alarms.filter((a) => a.severity === "clear");
    const active = shown.filter((a) => a.severity === "alarm" || a.severity === "warning").length;
    return html`<section class="card">
      <div class="head">
        <h3>${this.t("checks.alarms")}</h3>
        <span class="muted small">${this.t("checks.alarms_count", { active: String(active), all: String(alarms.length) })}</span>
      </div>
      ${active === 0
        ? html`<p class="calm"><span class="mark clear" aria-hidden="true">✓</span>${this.t("checks.no_alarm")}</p>`
        : nothing}
      ${shown.length ? html`<ul class="rows">${shown.map((a) => this.alarmRow(a))}</ul>` : nothing}
      ${notApplicable.length
        ? html`<details class="not-applicable">
            <summary>${this.t("checks.not_applicable", { count: String(notApplicable.length) })}</summary>
            <ul class="rows">${notApplicable.map((a) => this.alarmRow(a))}</ul>
          </details>`
        : nothing}
      ${clear.length
        ? html`<details>
            <summary>${this.t("checks.clear", { count: String(clear.length) })}</summary>
            <ul class="rows">${clear.map((a) => this.alarmRow(a))}</ul>
          </details>`
        : nothing}
      <p class="muted small">${this.t("checks.alarms_hint")}</p>
    </section>`;
  }

  // ------------------------------------------------------------------------------- the signals

  private signalsCard(): TemplateResult | typeof nothing {
    const sensor = this.entity("signal_problems");
    if (!sensor) return nothing;
    const signals = signalList(sensor);
    const mapped = signals.filter((s) => s.status !== "not_mapped");
    const unmapped = signals.filter((s) => s.status === "not_mapped");
    const name = (signal: string) =>
      entityText(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${signal}`, signal);
    const link = this.entity("connection");
    // I29.6: each mixing circuit's mixed water's sensor, whose loss closes its valve.
    const mixing = this.installation
      ? mixingSignals(this.installation.circuits, this.entity("control_state"), this.hass?.states ?? {})
      : [];
    const mixingRow = (m: MixingSignal) => html`<li data-mixing-signal=${m.id}>
      <button class="row action" @click=${() => this.moreInfo(m.entity ?? undefined)}>
        <span class="mark ${m.status}" aria-hidden="true">${ICONS[m.status]}</span>
        <span class="what"
          ><span>${this.t("checks.mixing_signal", { name: circuitName(m.name, (k, v) => this.t(k, v)) })}</span></span
        >
        <span class="chip ${m.status}">${this.t(
          m.status === "ok" ? "checks.signal_ok" : m.status === "unavailable" ? "checks.mixing_lost" : "checks.not_known",
        )}</span>
      </button>
    </li>`;
    return html`<section class="card">
      <div class="head">
        <h3>${this.t("checks.signals")}</h3>
        ${link
          ? html`<span class="chip ${link.state === "on" ? "ok" : link.state === "off" ? "unavailable" : "unknown"}">
              ${this.t(link.state === "on" ? "checks.link_on" : link.state === "off" ? "checks.link_off" : "checks.not_known")}
            </span>`
          : nothing}
      </div>
      ${mapped.length || mixing.length
        ? html`<ul class="rows">
            ${mapped.map(
              (s) => html`<li>
                <button class="row action" @click=${() => this.moreInfo(this.installation?.signals[s.signal])}>
                  <span class="mark ${s.status}" aria-hidden="true">${ICONS[s.status]}</span>
                  <span class="what"><span>${name(s.signal)}</span></span>
                  <span class="chip ${s.status}">${this.t(`checks.signal_${s.status}`)}</span>
                </button>
              </li>`,
            )}
            ${mixing.map(mixingRow)}
          </ul>`
        : html`<p class="muted">${this.t("checks.no_signal")}</p>`}
      ${unmapped.length
        ? html`<p class="muted small">${this.t("checks.not_mapped", { names: unmapped.map((s) => name(s.signal)).join(", ") })}</p>`
        : nothing}
    </section>`;
  }

  // ------------------------------------------------------------------------- the outdoor cut-off

  /** W33: the outdoor cut-off's status in words — holding (or, while control does not run the
   * boiler, only would hold), not holding for want of warmth or of a live reading, or its stored
   * threshold or band unusable —, with its threshold, band, the outdoor value read and where it
   * comes from, and since when. Nothing where the option is off or Control state gives no
   * status; a figure it does not give is left out. */
  private cutoffCard(): TemplateResult | typeof nothing {
    const cutoff = outdoorCutoff(this.entity("control_state"));
    if (!cutoff || cutoff.status === "off") return nothing;
    const word = cutoff.status === "holding" && !cutoff.controlling ? "would_hold" : cutoff.status;
    const from = cutoff.source
      ? entityText(this.texts, "sensor", "control_state", `state_attributes.outdoor_source.state.${cutoff.source}`, "")
      : "";
    const facts = [
      cutoff.threshold == null ? "" : this.t("checks.cutoff_threshold", { value: formatTemperature(cutoff.threshold, this.language) }),
      cutoff.band == null ? "" : this.t("checks.cutoff_band", { value: formatDifference(cutoff.band, this.language) }),
      cutoff.outdoor == null ? "" : this.t("checks.cutoff_outdoors", { value: formatTemperature(cutoff.outdoor, this.language) }),
      from ? this.t("checks.cutoff_source", { source: from }) : "",
      cutoff.since == null
        ? ""
        : this.t("checks.cutoff_since", { time: momentLabel(cutoff.since, this.language, profileZone(this.hass)) }),
    ].filter(Boolean);
    return html`<section class="card" data-card="cutoff">
      <div class="head"><h3>${this.t("checks.cutoff_title")}</h3></div>
      <p>${this.t(`checks.cutoff_${word}`)}</p>
      ${facts.length ? html`<p class="muted small">${facts.join(" · ")}</p>` : nothing}
      <p class="muted small">${this.t("checks.cutoff_hint")}</p>
    </section>`;
  }

  // ----------------------------------------------------------------------- the open valves

  /** W61: the limit of open valves in words — holding heating off (too few valves open), locked (a
   * valve cannot be read), not holding, held by the outdoor cut-off or (W4) the least pause
   * instead, (W9) only held valves that would call, or not known —, with the openings together
   * now, the sums it starts from and stops below, how many valves cannot be read, and whether
   * heating would start were VT to call. Nothing where the limit is off (`start_above` is no
   * number), but "not known" where it is on and "Heating held" cannot be read (`limitNotKnown`); a
   * figure the entity does not give is left out. */
  private valvesCard(): TemplateResult | typeof nothing {
    const guard = valveGuard(this.entity("heating_held"));
    if (!guard) {
      if (!limitNotKnown(this.installation, this.hass?.states ?? {})) return nothing;
      return html`<section class="card" data-card="valves">
        <div class="head"><h3>${this.t("checks.valves_title")}</h3></div>
        <p>${this.t("checks.valves_unknown")}</p>
        <p class="muted small">${this.t("checks.valves_hint")}</p>
      </section>`;
    }
    // W67: near freezing, rooms that ask for heat lift the limits: that is told in place of the
    // limit's own sentence and its sums, as none holds, and beside another hold of the plugin's.
    const rooms = namesShort(
      (key, values) => this.t(key, values),
      guard.liftedBy.map((id) => this.roomName(id)),
    );
    const lifted =
      guard.liftedBy.length === 0
        ? null
        : guard.sum == null
          ? this.t("checks.valves_lifted_plain", { rooms })
          : this.t("checks.valves_lifted", { sum: this.number(guard.sum, 0), rooms });
    const otherHold =
      guard.held === true && ["outdoor_cutoff", "least_pause", "only_held_valves"].includes(guard.reason ?? "");
    // "Heating held" is on whenever the openings are below the start sum, whoever calls: the card
    // says "waits" only while the Heat call's own reason is one of the limit's (W4: not the least
    // pause's, W9: nor held valves alone, which the card names instead).
    const callReason = valveReason(heatCallReason(this.entity("boiler_called"), this.entity("control_state")));
    const asked = callReason != null && callReason !== "least_pause" && callReason !== "only_held_valves";
    // A lock with no valve that cannot be read: a plain head that never tells its opening, or a
    // circuit whose way cannot be read. "Valves that cannot be read: 0" is no fact to tell then.
    const unread = guard.held === true && guard.reason === "valves_not_known" && guard.notKnown === 0;
    const word =
      guard.held === false
        ? "open"
        : guard.held !== true
          ? "unknown"
          : guard.reason === "valves_too_closed"
            ? asked
              ? "holding"
              : "held"
            : guard.reason === "small_rooms_wait"
              ? asked
                ? "small"
                : "small_held"
              : guard.reason === "valves_not_known"
                ? unread
                  ? "locked_unread"
                  : "locked"
                : guard.reason === "outdoor_cutoff"
                  ? "cutoff"
                  : guard.reason === "least_pause"
                    ? "pause"
                    : guard.reason === "only_held_valves"
                      ? "only_held"
                      : "unknown";
    const percent = (value: number) => this.number(value, 0);
    // W66: with rooms too small to heat alone no sum, start or stop is told: "together 0 %" beside
    // an open relay would puzzle.
    const figures = guard.reason !== "small_rooms_wait" && lifted == null;
    // W67: a cold room's relay that is still opening: the limits are ignored, and heating starts
    // within minutes, so "would not start now" beside it would only contradict.
    const opening = lifted != null && !otherHold && guard.mayStart === false;
    const facts = [
      figures && guard.sum != null ? this.t("checks.valves_sum", { value: percent(guard.sum) }) : "",
      figures ? this.t("checks.valves_start", { value: percent(guard.start) }) : "",
      figures && guard.stop != null ? this.t("checks.valves_stop", { value: percent(guard.stop) }) : "",
      guard.notKnown == null || unread ? "" : this.t("checks.valves_not_read", { count: percent(guard.notKnown) }),
      guard.mayStart == null || opening ? "" : this.t(guard.mayStart ? "checks.valves_would_start" : "checks.valves_would_not_start"),
    ].filter(Boolean);
    return html`<section class="card" data-card="valves">
      <div class="head"><h3>${this.t("checks.valves_title")}</h3></div>
      ${lifted == null || otherHold ? html`<p>${this.t(`checks.valves_${word}`)}</p>` : nothing}
      ${lifted == null ? nothing : html`<p>${lifted}</p>`}
      ${facts.length ? html`<p class="muted small">${facts.join(" · ")}</p>` : nothing}
      <p class="muted small">${this.t("checks.valves_hint")}</p>
    </section>`;
  }

  // ----------------------------------------------------------------- whose water the boiler gives

  /** W32 (R8): the circuits whose need sets the boiler's water now, with their rooms, and each
   * room of which VT gives nothing. Nothing where Control state does not say: no mixing valve the
   * plugin runs, or control not setting the water. */
  private waterSourceCard(): TemplateResult | typeof nothing {
    const control = this.entity("control_state");
    const source = waterSource(control);
    if (!source || !this.installation) return nothing;
    const words = (key: string, values?: Record<string, string>) => this.t(key, values);
    const names = waterSourceNames(this.installation, words);
    // The circuit the boiler mixes itself heats alone (R6.3): its sentence, not "nobody calls".
    const alone = secondAlone(control, names);
    const aloneText = alone == null ? null : secondAloneText(words, alone, this.language);
    return html`<section class="card" data-card="water-source">
      <div class="head"><h3>${this.t("water_source.title")}</h3></div>
      <p>${waterSourceText(words, source, names, aloneText)}</p>
    </section>`;
  }

  /** W32 (Q2): a check of the boiler's water temperature that runs, or the boiler's own lowest
   * water while it holds it. Nothing where Control state says neither. */
  private boilerSetpointCard(): TemplateResult | typeof nothing {
    const found = boilerSetpoint(this.entity("control_state"));
    if (!found) return nothing;
    const words = (key: string, values?: Record<string, string>) => this.t(key, values);
    return html`<section class="card" data-card="boiler-setpoint">
      <div class="head"><h3>${this.t("boiler_setpoint.title")}</h3></div>
      <p>${boilerSetpointText(words, found, this.language)}</p>
    </section>`;
  }

  // ----------------------------------------------------------------------- the building values

  /** W34: a date as the user's language writes it, in the zone the profile asks for. */
  private dateText(ms: number): string {
    try {
      return new Intl.DateTimeFormat(this.language, {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: profileZone(this.hass),
      }).format(ms);
    } catch {
      return new Date(ms).toISOString().slice(0, 10);
    }
  }

  /** W34: an outdoor spread to one decimal, rounded DOWN — 7.96 of 8 must not read as 8 of 8. */
  private spreadNumber(value: number): string {
    const down = Math.floor(value * 10 + 1e-9) / 10;
    try {
      return new Intl.NumberFormat(this.language, { maximumFractionDigits: 1 }).format(down);
    } catch {
      return String(down);
    }
  }

  /** The heating days so far of those a value needs; "" where the plugin does not say. */
  private daysText({ days, daysNeeded }: BuildingProgress): string {
    if (days == null || daysNeeded == null) return "";
    return this.t("checks.progress_days", { days: this.number(days, 0), needed: this.number(daysNeeded, 0) });
  }

  /** The spread of those days' outdoor temperatures of the one needed; "" as above. */
  private spreadText({ spread, spreadNeeded }: BuildingProgress): string {
    if (spread == null || spreadNeeded == null) return "";
    return this.t("checks.progress_spread", {
      spread: this.spreadNumber(spread),
      needed: this.spreadNumber(spreadNeeded),
      unit: temperatureUnit(),
    });
  }

  /** What the load check waits for while the house is measured: the days and the spread still
   * short, or, with both there, a measurement that is not certain enough yet. After a reset the
   * days from before it do not count, while the diagnosis's own count of days goes on. */
  private waitText(value: BuildingValue | null): string {
    const progress = value?.progress;
    if (!progress || progress.days == null) return "";
    const short = (have: number | null, needed: number | null) => have != null && needed != null && have < needed;
    const parts = [
      short(progress.days, progress.daysNeeded) ? this.daysText(progress) : "",
      progress.waitsFor === "spread" || short(progress.spread, progress.spreadNeeded) ? this.spreadText(progress) : "",
    ].filter(Boolean);
    let text = "";
    if (parts.length) text = this.t("checks.load_waits", { progress: parts.join(", ") });
    else if (progress.waitsFor === "accuracy")
      text = this.t("checks.load_waits_accuracy", { days: this.number(progress.days, 0) });
    if (!text || !value?.reset) return text;
    return `${text} ${this.t("checks.load_waits_reset", { date: this.dateText(value.reset.at) })}`;
  }

  /** W34: how far the measuring of a building value has got, in words — the early threshold on
   * its own (it stands under the value in use), the rest in lines of the muted text under it.
   * Nothing where the value counts, or the plugin (an older one) does not say. */
  private progressText(key: string, value: BuildingValue, digits: number): { early: string; lines: string[] } {
    const progress = value.progress;
    if (!progress) return { early: "", lines: [] };
    const isLoss = key === "loss_coefficient";
    const lines: string[] = [];
    let early = "";
    const days = progress.days;
    const needed = progress.daysNeeded;
    const daysLine = this.daysText(progress);
    const first = this.number(EARLY_MIN_DAYS, 0);
    const spreadLine = this.spreadText(progress);
    if (isLoss) {
      if (value.early && value.value != null) {
        // The early value is in the state: its range and accuracy, then how far the days have got.
        const range = progress.likelyRange;
        const accuracy = progress.accuracy == null ? null : this.number(progress.accuracy, 0);
        if (range && accuracy != null) {
          lines.push(
            this.t("checks.early_range_accuracy", {
              from: this.number(range[0], digits),
              to: this.number(range[1], digits),
              accuracy,
            }),
          );
        } else if (range) {
          lines.push(this.t("checks.early_range", { from: this.number(range[0], digits), to: this.number(range[1], digits) }));
        } else if (accuracy != null) {
          lines.push(this.t("checks.early_accuracy", { accuracy }));
        }
        if (daysLine) lines.push(daysLine);
        if (spreadLine) lines.push(spreadLine);
        lines.push(this.t("checks.early_shown_only"));
      } else if (value.value == null && days != null) {
        // No value at all yet: too few days, or days that cannot tell it.
        const counts = needed == null ? "" : this.number(needed, 0);
        lines.push(
          days < EARLY_MIN_DAYS
            ? this.t(counts ? "checks.progress_first_value" : "checks.progress_first_value_plain", {
                days: this.number(days, 0),
                first,
                needed: counts,
              })
            : this.t("checks.progress_too_mild", { days: this.number(days, 0) }),
        );
      } else {
        if (daysLine) lines.push(daysLine);
        if (spreadLine) lines.push(spreadLine);
      }
    } else {
      // The threshold: the days' own estimate beside the one in use, which stays in use.
      const unit = temperatureUnit();
      if (progress.early != null) {
        const at = `${this.number(progress.early, digits)} ${unit}`;
        early =
          progress.accuracy == null
            ? this.t("checks.early_threshold_plain", { value: at })
            : this.t("checks.early_threshold", { value: at, accuracy: `${this.number(progress.accuracy, digits)} ${unit}` });
        const range = progress.likelyRange;
        if (range && differenceFromShown(range[1] - range[0]) >= THRESHOLD_VAGUE_K) {
          early = `${early} ${this.t("checks.early_threshold_usual")}`;
        }
      }
      if (days != null && days < EARLY_MIN_DAYS) {
        lines.push(this.t("checks.progress_first_threshold", { days: this.number(days, 0), first }));
      } else if (daysLine) {
        lines.push(daysLine);
      }
      if (spreadLine) lines.push(spreadLine);
      if (progress.early != null) lines.push(this.t("checks.early_shown_only"));
    }
    if (progress.waitsFor === "spread") lines.push(this.t("checks.progress_waits_spread"));
    if (progress.waitsFor === "accuracy") lines.push(this.t("checks.progress_waits_accuracy"));
    return { early, lines };
  }

  private buildingRow([key, button, restore, digits]: (typeof BUILDING)[number]): TemplateResult | typeof nothing {
    const sensor = this.entity(key);
    const value = buildingValue(sensor);
    if (!sensor || !value) return nothing;
    const unit = value.unit ? ` ${value.unit}` : "";
    const source = value.source
      ? entityText(this.texts, "sensor", key, `state_attributes.source.state.${value.source}`, value.source)
      : "";
    const parts: string[] = [];
    if (value.entered != null) parts.push(this.t("checks.entered", { value: `${this.number(value.entered, digits)}${unit}` }));
    if (value.measured != null) {
      const confidence = value.measuredConfidence == null ? "" : this.number(value.measuredConfidence * 100, 0);
      parts.push(
        value.measuredRange
          ? this.t("checks.measured_range", {
              value: `${this.number(value.measured, digits)}${unit}`,
              from: this.number(value.measuredRange[0], digits),
              to: this.number(value.measuredRange[1], digits),
              confidence,
            })
          : this.t("checks.measured", { value: `${this.number(value.measured, digits)}${unit}`, confidence }),
      );
    } else if (!value.progress) {
      parts.push(this.t("checks.not_measured"));
    }
    // W34: a fit that does not count is not given as measured; how far the measuring has got is.
    const { early, lines } = this.progressText(key, value, digits);
    if (value.early && !value.progress) lines.push(this.t("checks.early_shown_only"));
    parts.push(...lines);
    const resetId = this.installation?.entities[button];
    const canReset = this.isAdmin && resetId != null && hasSomethingToReset(value);
    // The undo stands beside the reset only while the plugin has a reset to undo: its button is
    // then available.
    const restoreId = this.installation?.entities[restore];
    const restoreState = this.entity(restore)?.state;
    const canRestore = restoreId != null && restoreState != null && restoreState !== "unavailable";
    return html`<div class="building">
      <div class="head">
        <span class="label">${this.nameOf("sensor", key)}</span>
        ${source ? html`<span class="chip source">${source}</span>` : nothing}
      </div>
      <div class="big">${value.value == null ? "—" : `${this.number(value.value, digits)}${unit}`}</div>
      ${early ? html`<p class="small">${early}</p>` : nothing}
      ${parts.length ? html`<p class="muted small">${parts.join(" · ")}</p>` : nothing}
      ${value.reset
        ? html`<p class="muted small">${this.t("checks.reset_on", { date: this.dateText(value.reset.at) })}</p>`
        : nothing}
      ${value.mismatch
        ? html`<p class="small warn-text">
            <span class="mark warning" aria-hidden="true">!</span>${entityText(this.texts, "sensor", key, "state_attributes.mismatch.name", this.t("checks.mismatch"))}
          </p>`
        : nothing}
      ${resetId
        ? html`<button class="outline" ?disabled=${!canReset} @click=${() => this.ask(button)}>
            ${this.nameOf("button", button)}
          </button>`
        : nothing}
      ${canRestore
        ? html`<button class="outline" ?disabled=${!this.isAdmin} @click=${() => this.ask(restore)}>
            ${this.t("checks.restore")}
          </button>`
        : nothing}
    </div>`;
  }

  /** W34: what a button's confirmation says — what a reset costs, or what its undo brings back,
   * with the days before the reset and since it, and the date. */
  private confirmText(button: string): string {
    const known = CONFIRM_TEXT[button];
    if (known) return this.t(known);
    const row = BUILDING.find(([, , restore]) => restore === button);
    const reset = row ? buildingValue(this.entity(row[0]))?.reset : null;
    if (!reset || reset.daysBefore == null || reset.daysSince == null) return this.t("checks.restore_confirm_plain");
    return this.t("checks.restore_confirm", {
      before: this.number(reset.daysBefore, 0),
      since: this.number(reset.daysSince, 0),
      date: this.dateText(reset.at),
    });
  }

  private buildingCard(): TemplateResult {
    return html`<section class="card">
      <div class="head"><h3>${this.t("checks.building")}</h3></div>
      <p class="muted small">${this.t("checks.building_hint")}</p>
      <div class="buildings">${BUILDING.map((row) => this.buildingRow(row))}</div>
      ${this.isAdmin ? nothing : html`<p class="muted small">${this.t("checks.admin_only")}</p>`}
      ${this.error ? html`<p class="error" role="alert">${this.error}</p>` : nothing}
    </section>`;
  }

  private ask(button: string): void {
    this.error = "";
    this.confirming = button;
  }

  private async decide(go: boolean): Promise<void> {
    const button = this.confirming;
    this.confirming = "";
    const entityId = this.installation?.entities[button];
    if (!go || !entityId || !this.hass || !this.isAdmin) return;
    try {
      await this.hass.callService("button", "press", { entity_id: entityId });
    } catch (err) {
      this.error = this.t(button in CONFIRM_TEXT ? "checks.reset_failed" : "checks.restore_failed", {
        message: errorText(err, this.hass?.language),
      });
    }
  }

  // ------------------------------------------ the minimum flow temperature for mild weather

  private lowestWaterCard(): TemplateResult | typeof nothing {
    const key = "lowest_water_suggestion";
    const sensor = this.entity(key);
    if (!sensor) return nothing;
    const a = sensor.attributes;
    // I14.13: the state in its own unit, the attributes in Home Assistant's; shown in its.
    const value = entityCelsius(sensor);
    const degrees = (shown: unknown, digits: number) =>
      typeof shown === "number" ? formatTemperature(attributeCelsius(shown), this.language, digits) : null;
    const attr = (name: string, state: unknown) =>
      typeof state === "string" ? entityText(this.texts, "sensor", key, `state_attributes.${name}.state.${state}`, state) : "";
    const label = (name: string) => entityText(this.texts, "sensor", key, `state_attributes.${name}.name`, name);
    const facts: string[] = [];
    const add = (name: string, shown: string | null) => shown && facts.push(`${label(name)}: ${shown}`);
    // W32: whose water the evidence is of, where the house has more than one.
    if (typeof a.water_of === "string") add("water_of", attr("water_of", a.water_of));
    add("counted_burns", typeof a.counted_burns === "number" ? this.number(a.counted_burns, 0) : null);
    add("short_share", typeof a.short_share === "number" ? `${this.number(a.short_share, 0)} %` : null);
    // W54: the burns that could not be judged, wherever there are any.
    const look = lowestWaterLook(sensor);
    add("undecided_burns", look.undecided != null && look.undecided > 0 ? this.number(look.undecided, 0) : null);
    // W53: the judged water band, as "30–32 °C"; the old single reference where there is no band.
    const band = look.band ? `${this.number(look.band[0], 0)}–${this.number(look.band[1], 0)} ${temperatureUnit()}` : null;
    add("reference", band ?? degrees(a.reference, 1));
    add("window_days", typeof a.window_days === "number" ? this.number(a.window_days, 0) : null);
    if (typeof a.source === "string") add("source", attr("source", a.source));
    const estimate = degrees(a.estimate_from_power, 0);
    const missing = Array.isArray(a.missing) ? a.missing.filter((m): m is string => typeof m === "string") : [];
    // I20.6: why nothing is proposed now, where nothing is; the evidence's state otherwise.
    // W53: where there is no value, words stand in its place (a temperature sensor takes no text),
    // and the band's own burns are told.
    const why = lowestWaterWhy(sensor);
    const words = value == null ? lowestWaterWords(sensor) : null;
    const state = typeof a.state === "string" ? a.state : null;
    const bandWhy =
      band == null
        ? null
        : state === "good_enough"
          ? this.t("checks.lowest_water_good_band", { band })
          : state === "undecided" && look.undecided != null && look.counted != null
            ? this.t("checks.lowest_water_undecided_band", {
                undecided: this.number(look.undecided, 0),
                counted: this.number(look.counted, 0),
                band,
              })
            : state === "no_data" && look.counted != null && look.needed != null
              ? this.t("checks.lowest_water_counting_band", {
                  counted: this.number(look.counted, 0),
                  needed: this.number(look.needed, 0),
                  band,
                })
              : null;
    const outdoor = look.outdoor == null ? null : `${this.number(look.outdoor, 0)} ${temperatureUnit()}`;
    return html`<section class="card">
      <div class="head"><h3>${this.nameOf("sensor", key)}</h3></div>
      <div class="big">${words ? this.t(words) : formatTemperature(value, this.language, 0)}</div>
      ${bandWhy
        ? html`<p>${bandWhy}</p>`
        : why
          ? html`<p>${this.t(why)}</p>`
          : typeof a.state === "string"
            ? html`<p>${attr("state", a.state)}</p>`
            : nothing}
      ${facts.length ? html`<p class="muted small">${facts.join(" · ")}</p>` : nothing}
      ${estimate
        ? html`<p class="muted small">
            ${label("estimate_from_power")}: ${estimate}
            ${this.t(outdoor ? "checks.lowest_water_estimate_at" : "checks.lowest_water_estimate_if", { outdoor: outdoor ?? "" })}
          </p>`
        : typeof a.estimate_gap === "string"
          ? html`<p class="muted small">${label("estimate_gap")} ${attr("estimate_gap", a.estimate_gap)}</p>`
          : nothing}
      ${missing.length
        ? html`<p class="muted small">${label("missing")}: ${missing.map((m) => attr("missing", m)).join(", ")}</p>`
        : nothing}
      <p class="muted small">${this.t("checks.lowest_water_hint")}</p>
    </section>`;
  }

  render() {
    if (!this.hass || !this.installation) return nothing;
    const confirming = this.confirming;
    return html`
      <div class="grid">
        ${this.diagnosisCard()} ${this.alarmsCard()} ${this.signalsCard()}
        ${this.waterSourceCard()} ${this.boilerSetpointCard()}
        ${this.cutoffCard()} ${this.valvesCard()}
        ${this.buildingCard()} ${this.lowestWaterCard()}
      </div>
      ${confirming
        ? html`<dialog aria-labelledby="reset-title" @cancel=${() => (this.confirming = "")}>
            <h2 id="reset-title">
              ${confirming in CONFIRM_TEXT ? this.nameOf("button", confirming) : this.t("checks.restore")}
            </h2>
            <p>${this.confirmText(confirming)}</p>
            <div class="actions">
              <button class="text" @click=${() => void this.decide(false)}>${this.t("checks.cancel")}</button>
              <button class="primary" @click=${() => void this.decide(true)}>
                ${this.t(confirming in CONFIRM_TEXT ? "checks.reset" : "checks.restore")}
              </button>
            </div>
          </dialog>`
        : nothing}
    `;
  }

  static styles = css`
    :host {
      display: block;
      --sb-good: #2e7d32;
      --sb-warn: #a35f00;
      --sb-bad: #c62828;
      --sb-on-mark: #fff;
    }
    :host([dark]) {
      --sb-good: #66bb6a;
      --sb-warn: #f0a030;
      --sb-bad: #ef6a5e;
      --sb-on-mark: #111;
    }
    /* U4 (the owner, 2026-12-07: cards of very different heights side by side left big gaps):
       the cards flow in columns, each under the one before 16 px apart, as in a masonry — their
       heights follow their data, so rows could never align them —; at least 440 px wide, three at
       most, one on a phone, the diagnosis first. */
    .grid {
      columns: 440px 3;
      column-gap: 16px;
    }
    .grid > .card {
      break-inside: avoid;
      margin: 0 0 16px;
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
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 6px 12px;
      margin-bottom: 8px;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    p {
      margin: 6px 0;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .error {
      color: var(--sb-bad);
    }
    .verdict {
      font-size: 22px;
      font-weight: 600;
      margin: 4px 0;
    }
    .verdict.worth_a_look {
      color: var(--sb-warn);
    }
    .big {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.2;
      font-variant-numeric: tabular-nums;
    }
    .breaks {
      container: sb-breaks / inline-size;
    }
    .breaks h4 {
      margin: 12px 0 0;
      font-size: 14px;
      font-weight: 600;
    }
    .breaks .scroll {
      overflow-x: auto;
    }
    .breaks table {
      width: 100%;
      border-collapse: collapse;
    }
    .breaks th,
    .breaks td {
      padding: 4px 6px;
      text-align: end;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .breaks thead th {
      font-weight: 500;
      color: var(--secondary-text-color);
      border-top: 0;
      vertical-align: bottom;
    }
    .breaks th:first-child {
      text-align: start;
    }
    .breaks tr.crossover {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.04));
    }
    /* A card too narrow for the table's words (540 px holds the Polish ones): each band a line —
       its name, then each value after its column's header. */
    @container sb-breaks (max-width: 539px) {
      .breaks thead {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
      .breaks table,
      .breaks tbody {
        display: block;
      }
      .breaks tr {
        display: flex;
        flex-wrap: wrap;
        gap: 2px 12px;
        padding: 6px 4px;
        border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      }
      .breaks th,
      .breaks td {
        display: inline;
        padding: 0;
        border: 0;
        text-align: start;
      }
      .breaks th[scope="row"] {
        flex-basis: 100%;
      }
      .breaks td::before {
        content: attr(data-label) ": ";
        color: var(--secondary-text-color);
      }
    }
    .rows {
      list-style: none;
      margin: 8px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
    }
    .rows li {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .row {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 8px 0;
      width: 100%;
      box-sizing: border-box;
    }
    .rows li.row {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    button.action {
      appearance: none;
      border: 0;
      background: transparent;
      color: inherit;
      font: inherit;
      text-align: start;
      cursor: pointer;
      border-radius: 6px;
      padding: 8px 4px;
    }
    button.action:hover {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    button.action:focus-visible,
    button.link:focus-visible,
    button.outline:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .what {
      display: flex;
      flex-direction: column;
      gap: 2px;
      flex: 1;
      min-width: 0;
    }
    .value {
      font-variant-numeric: tabular-nums;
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
      color: var(--sb-on-mark);
      background: var(--disabled-color, #9c9a93);
      margin-top: 1px;
    }
    .mark.alarm,
    .mark.unavailable {
      background: var(--sb-bad);
    }
    .mark.warning,
    .mark.stale,
    .mark.problem {
      background: var(--sb-warn);
    }
    .mark.clear,
    .mark.ok,
    .mark.fine {
      background: var(--sb-good);
    }
    .mark.info {
      background: var(--info-color, var(--primary-color));
    }
    .chip {
      flex: none;
      font-size: 12px;
      font-weight: 500;
      padding: 2px 8px;
      border-radius: 999px;
      border: 1px solid currentColor;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .chip.alarm,
    .chip.unavailable {
      color: var(--sb-bad);
    }
    .chip.warning,
    .chip.stale {
      color: var(--sb-warn);
    }
    .chip.ok,
    .chip.clear {
      color: var(--sb-good);
    }
    .chip.source {
      color: var(--primary-color);
    }
    .calm {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .warn-text {
      display: flex;
      align-items: center;
      gap: 8px;
      color: var(--sb-warn);
    }
    details {
      margin-top: 8px;
    }
    summary {
      cursor: pointer;
      color: var(--secondary-text-color);
      font-size: 13px;
      padding: 4px 0;
    }
    .buildings {
      display: grid;
      gap: 16px;
      margin-top: 8px;
    }
    .building + .building {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding-top: 12px;
    }
    .label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    button.link {
      appearance: none;
      border: 0;
      background: transparent;
      color: var(--primary-color);
      font: inherit;
      font-size: 13px;
      cursor: pointer;
      padding: 4px;
    }
    button.outline {
      appearance: none;
      border: 1px solid var(--primary-color);
      background: transparent;
      color: var(--primary-color);
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      margin-top: 4px;
    }
    button.outline:disabled {
      border-color: var(--disabled-color, #bdbdbd);
      color: var(--disabled-color, #bdbdbd);
      cursor: default;
    }
    .sr {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
    }
    dialog {
      border: 0;
      border-radius: var(--ha-dialog-border-radius, 16px);
      padding: 24px;
      max-width: 440px;
      width: calc(100% - 32px);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    dialog::backdrop {
      background: rgba(0, 0, 0, 0.45);
    }
    dialog h2 {
      font-size: 20px;
      margin: 0 0 8px;
    }
    dialog p {
      margin: 0;
      color: var(--secondary-text-color);
    }
    .actions {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
      margin-top: 20px;
    }
    .actions button {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 40px;
      padding: 0 16px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
    }
    .actions .text {
      background: transparent;
      color: var(--primary-color);
    }
    .actions .primary {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
  `;
}

if (!customElements.get(STATUS_TAG)) {
  customElements.define(STATUS_TAG, SmartBoilerStatus);
}
