// The hot-water tile (docs/en/development/plans/plan-i14-first-configuration.md, I14.20): the boiler heats hot
// water by its own setpoint and switch-on difference; the plugin writes nothing to it. The tile
// shows the temperature, the setpoint the boiler confirms, its band, whether it heats hot water now
// and its charges; an administrator can use the user's own entities — the setpoint's, the on/off —
// through Home Assistant's own actions, as a dashboard card would. "Heat hot water now" asks
// (plan-i22-heat-now.md, I22.3): the plugin turns its request on, the user's own automation heats the
// water, and the tile tells when it was asked, when the charge began, or that none began within the
// limit — or why a press is refused. Where the setpoint's form is not shown, the tile says why.
import { LitElement, css, html, nothing } from "lit";
import { errorText } from "./errors";
import { formatDifference, formatNumber, formatTemperature } from "./format";
import {
  band,
  bitSays,
  differenceKelvin,
  enableAction,
  enableNotTaken,
  hotWaterShown,
  minutes,
  requestOffered,
  requestRefused,
  requestStatus,
  requestView,
  roomsWait,
  setpointAction,
  setpointControl,
  setpointMissing,
  setpointWait,
  shownSetpoint,
  startOfToday,
} from "./hot-water";
import { localize } from "./localize";
import { Reconnect } from "./reconnect";
import { DOMAIN } from "./status";
import { dateKey, profileZone, userLocale } from "./time";
import { clock, dayLabel } from "./timeline";
import type {
  HassEntity,
  HomeAssistant,
  HotWaterCharge,
  HotWaterCharges,
  HotWaterRequestView,
  Installation,
} from "./types";
import { celsiusOf, entityCelsius } from "./units";

export const HOT_WATER_TAG = "vtherm-smart-boiler-hot-water";

const REFRESH_MS = 5 * 60000;
const TICK_MS = 5000;
/** The request asked again this often while none is on (whether a press would be refused moves
 * with the boiler); every tick while one is, to show its end soon after the plugin clears it. */
const REQUEST_IDLE_MS = 60000;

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
    request: { state: true },
    asking: { state: true },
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
  /** The hot-water request as the plugin tells it (I22.3); `null` before the first answer, or
   * where the plugin has none (an older one, or none running): the button is not offered. */
  declare request: HotWaterRequestView | null;
  /** A press asked from this page, not answered yet. */
  declare asking: boolean;
  private timer: number | undefined;
  private activeSeen = "";
  private requestSeen = "";
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.replay = false;
    this.charges = null;
    this.asked = null;
    this.draft = "";
    this.error = "";
    this.tick = 0;
    this.request = null;
    this.asking = false;
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => {
      this.tick += 1;
      if ((this.tick * TICK_MS) % REFRESH_MS === 0) void this.askCharges();
      if (this.request?.on || (this.tick * TICK_MS) % REQUEST_IDLE_MS === 0) void this.askRequest();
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
    // The request again whenever it, or what it is judged by, changes now.
    const seenRequest = this.requestSignature();
    if (this.hass && this.installation && seenRequest !== this.requestSeen) {
      this.requestSeen = seenRequest;
      void this.askRequest();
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

  /** The states the request is judged by — the plugin's own request entity, hot water active,
   * on or allowed — as one text. */
  private requestSignature(): string {
    const installation = this.installation;
    if (!installation || !this.hass) return "";
    const watched = [
      installation.entities.hot_water_request,
      installation.signals.dhw_active,
      installation.signals.dhw_enabled,
    ];
    return watched
      .map((id) => {
        const entity = id ? this.hass?.states[id] : undefined;
        return entity ? `${entity.state}@${entity.last_changed}` : "-";
      })
      .join("|");
  }

  private async askRequest(): Promise<void> {
    const hass = this.hass;
    if (!hass || !this.installation) return;
    try {
      this.request = requestView(await hass.callWS<unknown>({ type: `${DOMAIN}/hot_water_request` }));
      this.retry.done("hot_water_request");
    } catch (err) {
      // A dropped connection keeps the request shown and reads it again once it is back.
      if (this.retry.dropped(err, "hot_water_request", () => this.askRequest())) return;
      this.request = null; // an older plugin, or none running: the button is not offered
    }
  }

  /** "Heat hot water now" pressed: the plugin turns its request on, or says why not. */
  private async askHotWater(): Promise<void> {
    const hass = this.hass;
    if (!hass || this.asking) return;
    this.asking = true;
    this.error = "";
    try {
      const answer = await hass.callWS<unknown>({ type: `${DOMAIN}/hot_water_request/start` });
      const view = requestView(answer);
      if (view) this.request = view;
      const refused = requestRefused(answer);
      if (refused) this.error = this.refusalText(refused);
    } catch (err) {
      this.error = this.t("failed", { message: errorText(err, this.hass?.language) });
    } finally {
      this.asking = false;
    }
  }

  /** Why a press is refused, in the page's words; a code the page does not know, as it is. */
  private refusalText(code: string): string {
    const key = `request_refusal.${code}`;
    const text = this.t(key);
    return text === `hot_water.${key}` ? this.t("request_refusal.other", { code }) : text;
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, `hot_water.${key}`, values);
  }

  private get language(): string {
    return userLocale(this.hass);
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

  /** A moment of the request: its time of day today, with its day before today. */
  private moment(seconds: number | null): string {
    if (seconds == null) return "—";
    const zone = profileZone(this.hass);
    const t = seconds * 1000;
    const today = dateKey(t, zone) === dateKey(Date.now(), zone);
    return today ? this.time(seconds) : `${dayLabel(t, this.language, zone)} ${this.time(seconds)}`;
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
      ${this.replay ? nothing : this.requestLine()}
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

  /** What an administrator can do here — the setpoint's form, the on/off, "Heat hot water now" —
   * and, where the setpoint's form is not shown, why (I22.3: never silent beside other actions).
   * Someone else is told that only an administrator can. Nothing while a moment of the day is
   * shown. */
  private actions(installation: Installation, controls: Record<string, string>) {
    if (this.replay) return nothing;
    const hass = this.hass as HomeAssistant;
    const setpointEntity = controls.dhw_setpoint_control;
    const control = setpointEntity ? setpointControl(hass.states[setpointEntity]) : null;
    const enable = controls.dhw_enable_control;
    const request = this.request?.available === true ? this.request : null;
    const missing = control ? null : setpointMissing(installation, hass.states);
    const why = missing
      ? html`<p class="muted small why">
          ${this.t(`setpoint_why.${missing}`, { name: setpointEntity ? this.name(setpointEntity) : "" })}
        </p>`
      : nothing;
    if (!control && !enable && !request) return why;
    if (!this.isAdmin) return html`${why}<p class="muted small">${this.t("admin_only")}</p>`;
    return html`<div class="actions">
        ${control ? this.setpointForm(control) : nothing} ${enable ? this.enableControl(enable) : nothing}
        ${request ? this.requestButton(request) : nothing}
      </div>
      ${why}`;
  }

  /** "Heat hot water now" (I22.3): an administrator's press asks; disabled while a request is on,
   * while a press is answered, or where the plugin names why it would refuse one — then that
   * reason beside it, else what a press does. */
  private requestButton(view: HotWaterRequestView) {
    const minutesText = String(Math.max(1, Math.round(view.limit_s / 60)));
    const refusal = !view.on && view.refusal ? this.refusalText(view.refusal) : "";
    return html`<div class="action">
      <button class="filled" ?disabled=${!requestOffered(view, this.asking)} @click=${() => this.askHotWater()}>
        ${this.t("heat_now")}
      </button>
      <span class="muted small">${refusal || this.t("request_hint", { minutes: minutesText })}</span>
    </div>`;
  }

  /** Where the request stands, for anyone who sees the tile: asked, the charge it brought, or how
   * the last one ended. */
  private requestLine() {
    const ongoing = this.charges?.ongoing;
    const status = requestStatus(this.request, ongoing ? ongoing.start : null, Date.now() / 1000);
    if (!status) return nothing;
    const text = this.t(`request_state.${status.key}`, {
      asked: this.moment(status.asked),
      charge: this.moment(status.charge),
      minutes: String(status.minutes),
    });
    const alert = status.key === "no_charge" || status.key === "cut_by_stop";
    return html`<p class="${alert ? "warning" : "muted small"}" role="status">${text}</p>`;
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
          <button class="filled" type="submit" ?disabled=${this.draft === ""}>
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
