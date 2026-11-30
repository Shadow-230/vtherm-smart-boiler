// The hot-water tile (docs/en/development/plans/plan-0.2-i14.md, I14.20): the boiler heats hot
// water by its own setpoint and switch-on difference; the plugin writes to it only in its built-in
// "heat now" (I14.21). The tile shows the temperature, the setpoint the boiler confirms, its band, whether it heats hot
// water now and its charges; an administrator can use the user's own entities — the setpoint's,
// the on/off, "heat now" — through Home Assistant's own actions, as a dashboard card would, or
// start the plugin's built-in "heat now" (I14.21), whose run the plugin makes and the tile follows.
import { LitElement, css, html, nothing } from "lit";
import { errorText } from "./errors";
import { formatDifference, formatNumber, formatTemperature } from "./format";
import {
  band,
  bitSays,
  differenceKelvin,
  enableAction,
  enableNotTaken,
  heatNowAction,
  heatNowBusy,
  heatNowKind,
  heatNowStatus,
  hotWaterShown,
  minutes,
  roomsWait,
  setpointAction,
  setpointControl,
  setpointWait,
  shownSetpoint,
  startOfToday,
} from "./hot-water";
import { localize } from "./localize";
import { Reconnect } from "./reconnect";
import { DOMAIN } from "./status";
import { homeZone, profileZone } from "./time";
import { clock } from "./timeline";
import type {
  HassEntity,
  HeatNowView,
  HomeAssistant,
  HotWaterCharge,
  HotWaterCharges,
  Installation,
} from "./types";
import { celsiusOf, entityCelsius, toShown } from "./units";

export const HOT_WATER_TAG = "vtherm-smart-boiler-hot-water";

const REFRESH_MS = 5 * 60000;
const TICK_MS = 5000;
/** The built-in "heat now" asked again this often while no run is under way (the runs left move
 * with the clock); every tick while one is. */
const HEAT_NOW_IDLE_MS = 60000;
/** The time between runs where the plugin's answer does not say (the owner, 2026-11-30). */
const COOLDOWN_S = 1800;

type Action = { domain: string; service: string; data: Record<string, unknown> } | null;

export class SmartBoilerHotWater extends LitElement {
  static properties = {
    hass: { attribute: false },
    states: { attribute: false },
    installation: { attribute: false },
    replay: { attribute: false },
    charges: { state: true },
    asked: { state: true },
    draft: { state: true },
    error: { state: true },
    tick: { state: true },
    heatNow: { state: true },
    starting: { state: true },
  };

  /** Home Assistant now: its actions, the user, the language. */
  declare hass?: HomeAssistant;
  /** The states shown: now, or at the moment picked on the last 24 h. */
  declare states?: Record<string, HassEntity>;
  declare installation?: Installation;
  /** A moment of the day is shown: nothing can be changed. */
  declare replay: boolean;
  declare charges: HotWaterCharges | null;
  /** The setpoint an administrator asked from this page, and when (ms). */
  declare asked: { value: number; at: number; unit: string } | null;
  declare draft: string;
  declare error: string;
  declare tick: number;
  /** The built-in "heat now" as the plugin tells it (I14.21); `null` before the first answer. */
  declare heatNow: HeatNowView | null;
  /** A start asked from this page, not answered yet. */
  declare starting: boolean;
  private timer: number | undefined;
  private activeSeen = "";
  private heatNowSeen = "";
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.replay = false;
    this.charges = null;
    this.asked = null;
    this.draft = "";
    this.error = "";
    this.tick = 0;
    this.heatNow = null;
    this.starting = false;
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => {
      this.tick += 1;
      if ((this.tick * TICK_MS) % REFRESH_MS === 0) void this.askCharges();
      if (heatNowBusy(this.heatNow) || (this.tick * TICK_MS) % HEAT_NOW_IDLE_MS === 0) void this.askHeatNow();
    }, TICK_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    if (this.timer !== undefined) window.clearInterval(this.timer);
    this.timer = undefined;
  }

  protected willUpdate(): void {
    // The charges again whenever "hot water active" changes now — a charge begins or ends.
    const active = this.installation?.signals.dhw_active;
    const entity = active ? this.hass?.states[active] : undefined;
    const seen = entity ? `${entity.state}@${entity.last_changed}` : "none";
    if (this.hass && this.installation && seen !== this.activeSeen) {
      this.activeSeen = seen;
      void this.askCharges();
    }
    // The built-in "heat now" again whenever what it is judged by changes now.
    const seenNow = this.heatNowSignature();
    if (this.hass && seenNow !== this.heatNowSeen) {
      this.heatNowSeen = seenNow;
      void this.askHeatNow();
    }
    // A change the boiler's setpoint now matches: nothing more to say about it.
    if (this.asked && this.installation && this.hass && this.wait() == null) this.asked = null;
  }

  /** Where a change asked from this page stands against the setpoint Home Assistant shows now. */
  private wait() {
    if (!this.asked || !this.installation || !this.hass) return null;
    const shown = shownSetpoint(this.installation, this.hass.states).value;
    // I14.13: both in °C — the value asked in its entity's unit, the one shown in its own.
    const asked = celsiusOf(this.asked.value, this.asked.unit);
    return asked == null ? null : setpointWait(asked, this.asked.at, shown, Date.now());
  }

  private async askCharges(): Promise<void> {
    const hass = this.hass;
    if (!hass || !this.installation?.signals.dhw_active) return;
    try {
      this.charges = await hass.callWS<HotWaterCharges>({
        type: `${DOMAIN}/hot_water`,
        since: startOfToday(Date.now(), profileZone(hass)) / 1000,
      });
      this.retry.done("charges");
    } catch (err) {
      // A dropped connection keeps the charges shown and reads them again once it is back.
      if (this.retry.dropped(err, "charges", () => this.askCharges())) return;
      this.charges = null; // an older plugin, or none running: the charges show "—"
    }
  }

  /** The states the built-in "heat now" is judged by, as one text; empty where it does not
   * apply. */
  private heatNowSignature(): string {
    const installation = this.installation;
    if (!installation || !this.hass || heatNowKind(installation) !== "builtin") return "";
    const signals = installation.signals;
    const watched = [
      signals.dhw_active,
      signals.dhw_temperature,
      signals.dhw_setpoint,
      signals.dhw_enabled,
      signals.dhw_hysteresis,
      installation.hot_water_controls?.dhw_setpoint_control,
    ];
    return watched
      .map((id) => {
        const entity = id ? this.hass?.states[id] : undefined;
        return entity ? `${entity.state}:${String(entity.attributes.temperature ?? "")}` : "-";
      })
      .join("|");
  }

  private async askHeatNow(): Promise<void> {
    const hass = this.hass;
    if (!hass || !this.installation || heatNowKind(this.installation) !== "builtin") return;
    try {
      this.heatNow = await hass.callWS<HeatNowView>({ type: `${DOMAIN}/heat_now` });
      this.retry.done("heat_now");
    } catch (err) {
      // A dropped connection keeps the run shown and reads it again once it is back.
      if (this.retry.dropped(err, "heat_now", () => this.askHeatNow())) return;
      this.heatNow = null; // an older plugin, or none running: the button is not offered
    }
  }

  private async startHeatNow(): Promise<void> {
    const hass = this.hass;
    if (!hass || this.starting) return;
    this.starting = true;
    this.error = "";
    try {
      const answer = await hass.callWS<HeatNowView>({ type: `${DOMAIN}/heat_now/start` });
      this.heatNow = answer;
      if (answer.refused) this.error = this.refusalText(answer.refused, answer);
    } catch (err) {
      this.error = this.t("failed", { message: errorText(err, this.hass?.language) });
    } finally {
      this.starting = false;
    }
  }

  /** Why a run cannot start; where it waits for the day's limit or the time between runs, when
   * it is possible again — on Home Assistant's clock, as the action says it. */
  private refusalText(code: string, view: HeatNowView): string {
    const at = view.possible_at;
    return this.t(`heat_now_refusal.${code}`, {
      max: String(view.runs_max),
      minutes: String(Math.round((view.cooldown_s ?? COOLDOWN_S) / 60)),
      time: at == null ? "—" : clock(at * 1000, this.language, homeZone(this.hass)),
    });
  }

  /** A setpoint the built-in "heat now" names — the raise, the original — in the entity's own
   * unit, shown in Home Assistant's (I14.13): whole where it is whole. */
  private setpointText(value: number | null, unit: string | null): string {
    const celsius = celsiusOf(value, unit);
    if (celsius == null) return "—";
    const shown = toShown(celsius);
    return formatTemperature(celsius, this.language, Math.abs(shown - Math.round(shown)) < 0.05 ? 0 : 1);
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, `hot_water.${key}`, values);
  }

  private get language(): string {
    return this.hass?.locale?.language ?? this.hass?.language ?? "en";
  }

  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  private duration(seconds: number): string {
    const { hours, minutes: m } = minutes(seconds);
    return hours
      ? this.t("hours", { hours: String(hours), minutes: String(m).padStart(2, "0") })
      : this.t("minutes", { minutes: String(m) });
  }

  private time(seconds: number): string {
    return clock(seconds * 1000, this.language, profileZone(this.hass));
  }

  private name(entityId: string): string {
    const entity = this.hass?.states[entityId];
    const friendly = entity?.attributes.friendly_name;
    return typeof friendly === "string" && friendly ? friendly : entityId;
  }

  private async call(action: Action): Promise<boolean> {
    if (!action || !this.hass) return false;
    this.error = "";
    try {
      await this.hass.callService(action.domain, action.service, action.data);
      return true;
    } catch (err) {
      this.error = this.t("failed", { message: errorText(err, this.hass?.language) });
      return false;
    }
  }

  render() {
    const installation = this.installation;
    const states = this.states ?? this.hass?.states;
    if (!installation || !states || !this.hass || !hotWaterShown(installation)) return nothing;
    const lang = this.language;
    const signals = installation.signals;
    const controls = installation.hot_water_controls ?? {};
    const tank = installation.boiler.dhw === "storage";
    const active = bitSays(signals.dhw_active ? states[signals.dhw_active] : undefined);
    // I14.13: each read in its own unit, in °C; shown in Home Assistant's.
    const temperature = signals.dhw_temperature ? entityCelsius(states[signals.dhw_temperature]) : null;
    const setpoint = shownSetpoint(installation, states);
    const wait = this.replay ? null : this.wait();
    const difference = signals.dhw_hysteresis ? differenceKelvin(states[signals.dhw_hysteresis]) : null;
    const boilerBand = band(setpoint.value, difference);
    const enabled = bitSays(signals.dhw_enabled ? states[signals.dhw_enabled] : undefined);
    const enableEntity = controls.dhw_enable_control ? this.hass.states[controls.dhw_enable_control] : undefined;
    const notTaken =
      !this.replay &&
      enableNotTaken(enableEntity, signals.dhw_enabled ? this.hass.states[signals.dhw_enabled] : undefined, Date.now());
    return html`<section class="card" aria-label=${this.t("title")}>
      <div class="head">
        <h3>${this.t("title")}</h3>
        ${active == null
          ? nothing
          : html`<span class="chip ${active ? "on" : ""}" role="status">${this.t(active ? "heating" : "idle")}</span>`}
      </div>
      <div class="facts">
        ${this.fact(this.t("now"), formatTemperature(temperature, lang), this.t(tank ? "now_tank" : "now_combi"))}
        ${signals.dhw_setpoint || controls.dhw_setpoint_control
          ? this.fact(
              this.t("setpoint"),
              formatTemperature(setpoint.value, lang),
              wait ? this.t(wait) : this.t(setpoint.confirmed ? "confirmed" : "from_entity"),
              wait === "not_confirmed",
            )
          : nothing}
        ${this.bandFact(boilerBand, tank, signals.dhw_hysteresis)}
        ${signals.dhw_active ? this.lastFact(tank) : nothing}
        ${signals.dhw_active ? this.todayFact(installation, tank) : nothing}
      </div>
      ${enabled === false ? html`<p class="warning" role="alert">${this.t("disabled")}</p>` : nothing}
      ${notTaken && enableEntity
        ? html`<p class="warning" role="alert">
            ${this.t("not_taken", { state: this.hass.formatEntityState?.(enableEntity) ?? enableEntity.state })}
          </p>`
        : nothing}
      ${this.actions(installation, controls)}
      ${this.replay ? nothing : this.heatNowLine()}
      ${this.error ? html`<p class="warning" role="alert">${this.error}</p>` : nothing}
    </section>`;
  }

  private fact(label: string, value: string, detail: string, alert = false) {
    return html`<div class="fact">
      <div class="label">${label}</div>
      <div class="value">${value}</div>
      <div class="detail ${alert ? "alert" : ""}">${detail}</div>
    </div>`;
  }

  private bandFact(boilerBand: [number, number] | null, tank: boolean, mapped: string | undefined) {
    const lang = this.language;
    if (mapped) {
      return this.fact(
        this.t("band"),
        boilerBand
          ? this.t("band_value", { low: formatTemperature(boilerBand[0], lang), high: formatTemperature(boilerBand[1], lang) })
          : "—",
        boilerBand ? this.t("band_detail", { low: formatTemperature(boilerBand[0], lang) }) : "",
      );
    }
    if (!tank || !this.installation?.signals.dhw_active || !this.installation.signals.dhw_temperature) return nothing;
    const seen = this.charges?.start_difference;
    return this.fact(
      this.t("seen"),
      seen ? this.t("seen_value", { value: formatDifference(Math.round(seen.kelvin * 2) / 2, lang, 1) }) : "—",
      seen
        ? this.t("seen_detail", { count: String(seen.charges) })
        : this.t("seen_none", { count: String(this.charges?.min_charges ?? 3) }),
    );
  }

  private lastFact(tank: boolean) {
    const lang = this.language;
    const ongoing: HotWaterCharge | null = this.charges?.ongoing ?? null;
    const last: HotWaterCharge | null = this.charges?.last ?? null;
    if (ongoing) {
      // Running now: how long so far, since when, from what temperature.
      const text = this.t(tank ? "ongoing_tank" : "ongoing_combi", {
        time: this.time(ongoing.start),
        from: formatTemperature(ongoing.temperature_start, lang),
      });
      const label = this.t(tank ? "ongoing_tank_label" : "ongoing_combi_label");
      return this.fact(label, this.duration(Date.now() / 1000 - ongoing.start), text);
    }
    const label = this.t(tank ? "last_tank" : "last_combi");
    if (!last || last.end == null) return this.fact(label, "—", "");
    // How long it took only where both its ends were seen; the temperatures where known.
    const temperatures =
      last.temperature_start == null && last.temperature_end == null
        ? ""
        : this.t("temperatures", {
            from: formatTemperature(last.temperature_start, lang),
            to: formatTemperature(last.temperature_end, lang),
          });
    const duration = last.start_seen && last.end_seen ? this.duration(last.seconds) : "";
    return this.fact(label, this.time(last.start), [duration, temperatures].filter(Boolean).join(" · "));
  }

  private todayFact(installation: Installation, tank: boolean) {
    const charges = this.charges;
    if (!charges) return this.fact(this.t("today"), "—", "");
    if (!charges.count) return this.fact(this.t("today"), this.t("none"), "");
    const text = this.t(tank ? "today_tank" : "today_combi", { count: String(charges.count) });
    return this.fact(this.t("today"), this.duration(charges.seconds), roomsWait(installation) ? `${text} — ${this.t("today_rooms")}` : text);
  }

  private actions(installation: Installation, controls: Record<string, string>) {
    const hass = this.hass as HomeAssistant;
    const setpointEntity = controls.dhw_setpoint_control;
    const control = setpointEntity ? setpointControl(hass.states[setpointEntity]) : null;
    const enable = controls.dhw_enable_control;
    const heatNow = controls.dhw_heat_now;
    const builtin = heatNowKind(installation) === "builtin" && this.heatNow?.available === true;
    const readOnly = Boolean(installation.signals.dhw_setpoint) && !setpointEntity;
    if (!control && !enable && !heatNow && !builtin) {
      return readOnly ? html`<p class="muted small">${this.t("change_elsewhere")}</p>` : nothing;
    }
    if (!this.isAdmin || this.replay) {
      return this.replay ? nothing : html`<p class="muted small">${this.t("admin_only")}</p>`;
    }
    return html`<div class="actions">
      ${control ? this.setpointForm(control) : nothing}
      ${enable ? this.enableControl(enable) : nothing}
      ${heatNow
        ? html`<div class="action">
            <button class="filled" @click=${() => this.call(heatNowAction(heatNow))}>${this.t("heat_now")}</button>
            <span class="muted small">${this.t("heat_now_hint", { name: this.name(heatNow) })}</span>
          </div>`
        : nothing}
      ${builtin && this.heatNow ? this.builtinHeatNow(this.heatNow) : nothing}
    </div>`;
  }

  /** The built-in "heat now" (I14.21): its button — an administrator's — with the raise it makes
   * and the runs left, or why it cannot run now. */
  private builtinHeatNow(view: HeatNowView) {
    const busy = heatNowBusy(view);
    const refused = !busy && view.refusal ? this.refusalText(view.refusal, view) : "";
    const plan = view.plan;
    const hint = plan
      ? this.t("heat_now_builtin_hint", {
          raised: this.setpointText(plan.raised, plan.unit),
          original: this.setpointText(plan.original, plan.unit),
        })
      : "";
    return html`<div class="action">
      <button class="filled" ?disabled=${busy || this.starting || view.refusal != null} @click=${() => this.startHeatNow()}>
        ${this.t("heat_now")}
      </button>
      ${refused ? html`<span class="muted small">${refused}</span>` : hint ? html`<span class="muted small">${hint}</span>` : nothing}
      <span class="muted small">
        ${this.t("heat_now_runs_left", { left: String(view.runs_left), max: String(view.runs_max) })}
      </span>
    </div>`;
  }

  /** Where the built-in run stands, for anyone who sees the tile. */
  private heatNowLine() {
    if (!this.installation || heatNowKind(this.installation) !== "builtin") return nothing;
    const status = heatNowStatus(this.heatNow);
    if (!status) return nothing;
    const text = this.t(`heat_now_state.${status.key}`, {
      value: this.setpointText(status.value, status.unit),
      time: status.at == null ? "—" : this.time(status.at),
      left: status.left == null ? "—" : String(status.left),
      max: String(status.max),
    });
    return html`<p class="${status.alert ? "warning" : "muted small"}" role="status">${text}</p>`;
  }

  private setpointForm(control: NonNullable<ReturnType<typeof setpointControl>>) {
    const lang = this.language;
    const range = (v: number) => `${formatNumber(v, lang, control.step < 1 ? 1 : 0)} ${control.unit}`;
    const submit = async (e: Event) => {
      e.preventDefault();
      const value = Number(this.draft.replace(",", "."));
      if (!Number.isFinite(value)) return;
      const action = setpointAction(control, value);
      const asked = Number((action.data.value ?? action.data.temperature) as number);
      if (await this.call(action)) {
        this.asked = { value: asked, at: Date.now(), unit: control.unit };
        this.draft = "";
      }
    };
    return html`<form class="action" @submit=${submit}>
      <label>
        <span class="label">${this.t("change")}</span>
        <span class="field">
          <input
            type="number"
            inputmode="decimal"
            min=${control.min}
            max=${control.max}
            step=${control.step}
            .value=${this.draft}
            placeholder=${control.value == null ? "" : String(control.value)}
            @input=${(e: Event) => (this.draft = (e.target as HTMLInputElement).value)}
          />
          <span class="unit">${control.unit}</span>
          <button class="filled" type="submit" ?disabled=${this.draft === "" || heatNowBusy(this.heatNow)}>
            ${this.t("set")}
          </button>
        </span>
      </label>
      <span class="muted small">
        ${this.t("change_hint", { name: this.name(control.entityId), min: range(control.min), max: range(control.max) })}
      </span>
    </form>`;
  }

  private enableControl(entityId: string) {
    const hass = this.hass as HomeAssistant;
    const entity = hass.states[entityId];
    const domain = entityId.split(".", 1)[0];
    const label = html`<span class="label">${this.t("enable")}</span>`;
    if (domain === "select") {
      const options = Array.isArray(entity?.attributes.options) ? (entity.attributes.options as unknown[]).map(String) : [];
      return html`<label class="action">
        ${label}
        <select
          .value=${entity?.state ?? ""}
          ?disabled=${!options.length}
          @change=${(e: Event) => this.call(enableAction(entityId, { option: (e.target as HTMLSelectElement).value }))}
        >
          ${options.map((option) => html`<option value=${option} ?selected=${option === entity?.state}>${option}</option>`)}
        </select>
      </label>`;
    }
    const on = entity?.state === "on";
    const off = entity?.state === "off";
    return html`<div class="action">
      ${label}
      <span class="pills" role="group" aria-label=${this.t("enable")}>
        <button class="pill ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this.call(enableAction(entityId, { on: true }))}>
          ${this.t("on")}
        </button>
        <button class="pill ${off ? "on" : ""}" aria-pressed=${off ? "true" : "false"} @click=${() => this.call(enableAction(entityId, { on: false }))}>
          ${this.t("off")}
        </button>
      </span>
    </div>`;
  }

  static styles = css`
    :host {
      display: block;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px 12px;
      flex-wrap: wrap;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .chip {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--secondary-text-color);
    }
    .chip.on {
      background: color-mix(in srgb, var(--sb-dhw, #c2449f) 18%, transparent);
      color: var(--primary-text-color);
    }
    .facts {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 12px 16px;
    }
    .fact {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }
    .label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .value {
      font-size: 20px;
      font-weight: 600;
      line-height: 1.2;
      font-variant-numeric: tabular-nums;
    }
    .detail,
    .small {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .detail.alert,
    .warning {
      color: var(--error-color, #db4437);
    }
    .warning {
      margin: 0;
      font-weight: 500;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    p.small {
      margin: 0;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 24px;
      padding-top: 12px;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .action {
      display: flex;
      flex-direction: column;
      gap: 6px;
      min-width: 0;
      margin: 0;
    }
    label {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .field {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    input,
    select {
      font: inherit;
      min-height: 36px;
      padding: 0 10px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.24));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      box-sizing: border-box;
    }
    input {
      width: 90px;
    }
    .unit {
      color: var(--secondary-text-color);
    }
    button {
      appearance: none;
      border: 0;
      font: inherit;
      font-weight: 600;
      min-height: 36px;
      padding: 0 14px;
      border-radius: 10px;
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    button:focus-visible,
    input:focus-visible,
    select:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .filled {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
      align-self: flex-start;
    }
    .pills {
      display: flex;
      gap: 6px;
    }
    .pill {
      border-radius: 999px;
      font-size: 13px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
    }
    .pill.on {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
  `;
}

if (!customElements.get(HOT_WATER_TAG)) {
  customElements.define(HOT_WATER_TAG, SmartBoilerHotWater);
}
