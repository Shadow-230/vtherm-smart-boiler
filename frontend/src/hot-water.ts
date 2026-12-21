// Hot water as the boiler runs it (docs/en/development/plans/plan-i14-first-configuration.md, I14.20; the owner's
// decision of 2026-11-30): the boiler heats hot water by its own setpoint and switch-on
// difference. The page shows how the boiler behaves and lets an administrator use the user's own
// entities through Home Assistant's own actions — as a dashboard card would — or ask for hot
// water now (plan-i22-heat-now.md, I22.3): the plugin turns its request on, the user's own automation
// acts on it, and the plugin tells what the boiler did; it writes nothing to the boiler. Pure:
// what the tile shows, and which action a change calls.
import { numberOf } from "./format";
import { startOfDay } from "./time";
import type { HassEntity, HotWaterRequestView, Installation, RequestOutcome } from "./types";
import { attributeCelsius, entityCelsius, temperatureUnit } from "./units";

/** A change not matched by the boiler's confirmed setpoint within this long is "not
 * confirmed"; one within this many kelvin is matched (a boiler may round to whole degrees). */
export const CONFIRM_WITHIN_MS = 120000;
export const CONFIRM_TOLERANCE_K = 0.5;
/** Hot water's on/off and the boiler's "enabled" bit disagreeing this long: not taken. */
export const ENABLE_WITHIN_MS = 60000;

/** Whether the page shows the hot-water tile: the boiler heats hot water, and something of it is
 * picked. */
export function hotWaterShown(installation: Installation): boolean {
  if (installation.boiler.dhw === "none") return false;
  const signals = installation.signals;
  const controls = installation.hot_water_controls ?? {};
  return Boolean(
    signals.dhw_active ||
      signals.dhw_temperature ||
      signals.dhw_setpoint ||
      signals.dhw_enabled ||
      controls.dhw_setpoint_control,
  );
}

/** The writable setpoint entity as the page can change it: its action, its bounds and step, its
 * value — `null` where it cannot be changed (a water heater without a target temperature, or
 * bounds not known). */
export interface SetpointControl {
  entityId: string;
  domain: "number" | "input_number" | "water_heater" | "climate";
  min: number;
  max: number;
  step: number;
  value: number | null;
  unit: string;
}

function finite(raw: unknown): number | null {
  const value = typeof raw === "number" ? raw : typeof raw === "string" ? numberOf(raw) : null;
  return value != null && Number.isFinite(value) ? value : null;
}

// WaterHeaterEntityFeature.TARGET_TEMPERATURE and ClimateEntityFeature.TARGET_TEMPERATURE.
const TARGET_TEMPERATURE = 1;

/** The domains whose target is an attribute, `temperature`, set with `set_temperature`: a
 * water heater, and a climate — the OTGW firmware's "DHW Control" (the owner, 2026-11-30: hot
 * water has no VT thermostat; the settings refuse VT's). */
const TARGET_DOMAINS = new Set(["water_heater", "climate"]);

function targetDomain(entityId: string): boolean {
  return TARGET_DOMAINS.has(entityId.split(".", 1)[0]);
}

export function setpointControl(entity: HassEntity | undefined): SetpointControl | null {
  if (!entity || entity.state === "unavailable") return null;
  const domain = entity.entity_id.split(".", 1)[0];
  const a = entity.attributes;
  // The entity's own unit: a water heater's or a climate's target is in Home Assistant's (I14.13).
  const unit = typeof a.unit_of_measurement === "string" ? a.unit_of_measurement : temperatureUnit();
  let found: Omit<SetpointControl, "entityId" | "domain" | "unit"> | null = null;
  if (domain === "number" || domain === "input_number") {
    const min = finite(a.min);
    const max = finite(a.max);
    if (min == null || max == null || min >= max) return null;
    found = { min, max, step: finite(a.step) ?? 1, value: numberOf(entity.state) };
  } else if (targetDomain(entity.entity_id)) {
    const features = finite(a.supported_features) ?? 0;
    const min = finite(a.min_temp);
    const max = finite(a.max_temp);
    if (!(features & TARGET_TEMPERATURE) || min == null || max == null || min >= max) return null;
    found = { min, max, step: finite(a.target_temp_step) ?? 0.5, value: finite(a.temperature) };
  }
  if (!found) return null;
  return { entityId: entity.entity_id, domain: domain as SetpointControl["domain"], unit, ...found };
}

/** Home Assistant's own action that sets the entity to `value`, clamped to its bounds. */
export function setpointAction(
  control: SetpointControl,
  value: number,
): { domain: string; service: string; data: Record<string, unknown> } {
  const clamped = Math.min(control.max, Math.max(control.min, value));
  if (control.domain === "water_heater" || control.domain === "climate") {
    return {
      domain: control.domain,
      service: "set_temperature",
      data: { entity_id: control.entityId, temperature: clamped },
    };
  }
  return { domain: control.domain, service: "set_value", data: { entity_id: control.entityId, value: clamped } };
}

/** The setpoint shown, in °C (I14.13: each read in its own unit): the boiler's confirmed one
 * where picked, else the writable entity's own value. `confirmed`: it is the boiler's own
 * reading, not the entity the page changes. */
export function shownSetpoint(
  installation: Installation,
  states: Record<string, HassEntity>,
): { value: number | null; confirmed: boolean } {
  const read = installation.signals.dhw_setpoint;
  const control = installation.hot_water_controls?.dhw_setpoint_control;
  if (read) return { value: entityCelsius(states[read]), confirmed: read !== control };
  if (!control) return { value: null, confirmed: false };
  const entity = states[control];
  if (!entity) return { value: null, confirmed: false };
  const value = targetDomain(control) ? attributeCelsius(entity.attributes.temperature) : entityCelsius(entity);
  return { value, confirmed: false };
}

/** A difference an entity holds — the boiler's hysteresis — in kelvin, by its own unit (°F: five
 * ninths); in Home Assistant's where it states none. */
export function differenceKelvin(entity: HassEntity | undefined): number | null {
  const value = numberOf(entity?.state);
  if (value == null) return null;
  const unit = entity?.attributes.unit_of_measurement ?? temperatureUnit();
  return unit === "°F" || unit === "F" ? value / 1.8 : value;
}

export type SetpointWait = "waiting" | "not_confirmed" | null;

/** After a change asked at `askedAt` for `asked`: "waiting" for the boiler until the setpoint
 * shown matches it, "not_confirmed" past `CONFIRM_WITHIN_MS`; `null` once matched. */
export function setpointWait(
  asked: number,
  askedAt: number,
  shown: number | null,
  now: number,
): SetpointWait {
  if (shown != null && Math.abs(shown - asked) <= CONFIRM_TOLERANCE_K) return null;
  return now - askedAt > CONFIRM_WITHIN_MS ? "not_confirmed" : "waiting";
}

const ON_WORDS = new Set(["on", "1", "true", "yes", "enabled", "enable"]);
const OFF_WORDS = new Set(["off", "0", "false", "no", "disabled", "disable"]);

/** What the user's hot-water on/off says: on, off, or `null` — unknown, or a select's option
 * that means neither (the thermostat's own choice, a push). */
export function enableSays(entity: HassEntity | undefined): boolean | null {
  if (!entity) return null;
  const state = entity.state.trim().toLowerCase();
  if (ON_WORDS.has(state)) return true;
  if (OFF_WORDS.has(state)) return false;
  return null;
}

/** The "enabled" bit as the boiler shows it: on, off, or `null` where unknown. */
export function bitSays(entity: HassEntity | undefined): boolean | null {
  return entity?.state === "on" ? true : entity?.state === "off" ? false : null;
}

/** Whether the on/off and the boiler's bit have disagreed for over `ENABLE_WITHIN_MS`: the
 * command was not taken. Each known, since the later of their last changes. */
export function enableNotTaken(
  control: HassEntity | undefined,
  bit: HassEntity | undefined,
  now: number,
): boolean {
  const says = enableSays(control);
  const shows = bitSays(bit);
  if (says == null || shows == null || says === shows || !control || !bit) return false;
  const since = Math.max(Date.parse(control.last_changed), Date.parse(bit.last_changed));
  return Number.isFinite(since) && now - since > ENABLE_WITHIN_MS;
}

/** Home Assistant's own action that switches the on/off: `on` for a switch or an input boolean,
 * `option` for a select. */
export function enableAction(
  entityId: string,
  choice: { on?: boolean; option?: string },
): { domain: string; service: string; data: Record<string, unknown> } | null {
  const domain = entityId.split(".", 1)[0];
  if (domain === "select") {
    return choice.option == null
      ? null
      : { domain, service: "select_option", data: { entity_id: entityId, option: choice.option } };
  }
  if ((domain === "switch" || domain === "input_boolean") && choice.on != null) {
    return { domain, service: choice.on ? "turn_on" : "turn_off", data: { entity_id: entityId } };
  }
  return null;
}

/** Why the setpoint's form is not shown (I22.3): no entity picked to change it, the entity
 * unavailable or not in Home Assistant, or giving no range — bounds not known, or a water heater
 * or climate without a target temperature; `null` where the form is shown. */
export type SetpointMissing = "no_entity" | "unavailable" | "no_range";

export function setpointMissing(
  installation: Installation,
  states: Record<string, HassEntity>,
): SetpointMissing | null {
  const id = installation.hot_water_controls?.dhw_setpoint_control;
  if (!id) return "no_entity";
  const entity = states[id];
  if (!entity || entity.state === "unavailable") return "unavailable";
  return setpointControl(entity) ? null : "no_range";
}

// ------------------------------------------------------------------- the hot-water request (I22)

/** How long a request waits for the boiler to start charging where the plugin's answer does
 * not say (the owner, 2026-12-08: 5 minutes). */
export const REQUEST_LIMIT_S = 300;
/** The last request's outcome is told for a day after it ended; then the tile says nothing. */
export const REQUEST_SHOWN_S = 86400;
/** A charge running now is the request's own where it began within this long of the charge the
 * plugin saw start for it. */
export const CHARGE_MATCH_S = 180;

const OUTCOMES: readonly RequestOutcome[] = ["charge_started", "no_charge", "unknown", "cut_by_stop"];

function record(raw: unknown): Record<string, unknown> | null {
  return typeof raw === "object" && raw !== null && !Array.isArray(raw) ? (raw as Record<string, unknown>) : null;
}

/** A moment in Unix seconds: a finite number above 0; else `null`. */
function moment(raw: unknown): number | null {
  return typeof raw === "number" && Number.isFinite(raw) && raw > 0 ? raw : null;
}

/** A code: a text that is not empty; else `null`. */
function code(raw: unknown): string | null {
  return typeof raw === "string" && raw.trim() !== "" ? raw : null;
}

/** The plugin's `hot_water_request` answer as the tile reads it — the view itself, or in an
 * answer to a press the view beside `refused` (flat, or under `view`); `null` where it is no view
 * at all. Each part is checked (I19): a part of the wrong type, or missing, reads as nothing there
 * — the button not offered, no time —, a limit that is not a length as the plugin's 5 minutes, an
 * outcome the page does not know as not known; never a crash. */
export function requestView(raw: unknown): HotWaterRequestView | null {
  const outer = record(raw);
  if (!outer) return null;
  const view = record(outer.view) ?? outer;
  const limit = view.limit_s;
  const lastRaw = record(view.last);
  const askedLast = lastRaw ? moment(lastRaw.asked_at) : null;
  const outcome = lastRaw?.outcome;
  return {
    available: view.available === true,
    on: view.on === true,
    asked_at: moment(view.asked_at),
    until: moment(view.until),
    limit_s: typeof limit === "number" && Number.isFinite(limit) && limit > 0 ? limit : REQUEST_LIMIT_S,
    refusal: code(view.refusal),
    last:
      lastRaw && askedLast != null
        ? {
            asked_at: askedLast,
            ended_at: moment(lastRaw.ended_at),
            outcome: OUTCOMES.includes(outcome as RequestOutcome) ? (outcome as RequestOutcome) : "unknown",
            charge_at: moment(lastRaw.charge_at),
          }
        : null,
  };
}

/** Why a press was refused, from the plugin's answer to it: its `refused` code; `null` where it
 * was not refused. */
export function requestRefused(raw: unknown): string | null {
  return code(record(raw)?.refused);
}

/** What the tile says of the request (I22.3): a key under `hot_water.request_state`, when it was
 * asked and when its charge began (s), and the limit in whole minutes. "asked" while it is on;
 * after it, how the last one ended, for a day: "charging" while the charge it brought runs,
 * "charge_started" once that charge is over, "no_charge" within the limit, "unknown" without a
 * hot-water signal, "cut_by_stop" cut short by a stop of Home Assistant or the plugin. */
export interface RequestStatus {
  key: "asked" | "charging" | RequestOutcome;
  asked: number | null;
  charge: number | null;
  minutes: number;
}

/** `chargingSince`: the start of the charge running now (s), `null` where none runs; `now` in s.
 * `null`: nothing to say. */
export function requestStatus(
  view: HotWaterRequestView | null,
  chargingSince: number | null,
  now: number,
): RequestStatus | null {
  if (!view) return null;
  const minutes = Math.max(1, Math.round(view.limit_s / 60));
  if (view.on) return { key: "asked", asked: view.asked_at, charge: null, minutes };
  const last = view.last;
  if (!last) return null;
  const ended = last.ended_at ?? last.asked_at;
  if (now - ended > REQUEST_SHOWN_S) return null;
  if (last.outcome !== "charge_started") return { key: last.outcome, asked: last.asked_at, charge: null, minutes };
  const charge = last.charge_at ?? last.ended_at;
  const running = chargingSince != null && charge != null && Math.abs(chargingSince - charge) <= CHARGE_MATCH_S;
  return { key: running ? "charging" : "charge_started", asked: last.asked_at, charge, minutes };
}

/** Whether the tile's button may ask now: the plugin offers it, no request is on, none is being
 * asked from this page, and the plugin names no reason to refuse it. */
export function requestOffered(view: HotWaterRequestView | null, asking: boolean): boolean {
  return view != null && view.available && !view.on && !asking && view.refusal == null;
}

/** The boiler's band: from `setpoint − |difference|` (EMS-ESP gives it negative) to the
 * setpoint; `null` where either is unknown. */
export function band(setpoint: number | null, difference: number | null): [low: number, high: number] | null {
  if (setpoint == null || difference == null) return null;
  return [setpoint - Math.abs(difference), setpoint];
}

/** Whether the time charging counts as the rooms standing still: a tank, where hot water takes
 * the rooms' heat (on unless the setup says otherwise). */
export function roomsWait(installation: Installation): boolean {
  return installation.boiler.dhw === "storage" && installation.boiler.dhw_priority !== false;
}

/** The first moment of the calendar day holding `now`, in `zone` (the browser's where none). */
export function startOfToday(now: number, zone?: string): number {
  return startOfDay(now, zone);
}

/** A length of time in whole minutes, "1 h 05 min" from an hour on. */
export function minutes(seconds: number): { hours: number; minutes: number } {
  const total = Math.max(0, Math.round(seconds / 60));
  return { hours: Math.floor(total / 60), minutes: total % 60 };
}
