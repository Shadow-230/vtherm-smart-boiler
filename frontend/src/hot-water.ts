// Hot water as the boiler runs it (docs/en/development/plans/plan-0.2-i14.md, I14.20; the owner's
// decision of 2026-11-30): the boiler heats hot water by its own setpoint and switch-on
// difference. The page shows how the boiler behaves and lets an administrator use the user's own
// entities through Home Assistant's own actions — as a dashboard card would — or start the
// plugin's built-in "heat now" (I14.21), which the plugin runs itself. Pure: what the tile shows,
// and which action a change calls.
import { numberOf } from "./format";
import { nextMidnight } from "./time";
import type { HassEntity, HeatNowView, Installation } from "./types";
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

/** Which "heat now" the tile's button runs (I14.21): the user's own script or button where one
 * is picked; else, for a tank with the setpoint's writable entity, the plugin's built-in one;
 * `null`: none. */
export function heatNowKind(installation: Installation): "script" | "builtin" | null {
  const controls = installation.hot_water_controls ?? {};
  if (controls.dhw_heat_now) return "script";
  if (installation.boiler.dhw === "storage" && controls.dhw_setpoint_control) return "builtin";
  return null;
}

const BUSY = new Set(["raising", "waiting", "started", "returning", "retrying"]);

/** Whether a built-in run is under way — its setpoint not back yet: the tile asks again every
 * few seconds, and the setpoint's own form waits. */
export function heatNowBusy(view: HeatNowView | null): boolean {
  return view != null && BUSY.has(view.phase);
}

/** The plugin's return tries when its answer does not say (the owner's limit of 2026-11-30). */
const TRIES_MAX = 3;

/** What the tile says of the built-in run: a key under `hot_water.heat_now_state`, the value it
 * names (the original setpoint, in the entity's unit), when the last run ended — or, while a
 * failed return waits, when it is tried again —, and the return's tries `left` of `max`; `alert`
 * where the setpoint is not back yet after a failed return, or its tries are spent. `null`:
 * nothing to say (no run yet). */
export function heatNowStatus(view: HeatNowView | null): {
  key: string;
  value: number | null;
  unit: string | null;
  at: number | null;
  alert: boolean;
  left: number | null;
  max: number;
} | null {
  if (!view) return null;
  const run = view.run;
  const max = view.tries_max ?? TRIES_MAX;
  if (BUSY.has(view.phase) || view.phase === "not_returned") {
    const retrying = view.phase === "retrying";
    return {
      key: view.phase,
      value: run?.original ?? null,
      unit: run?.unit ?? null,
      at: retrying ? (view.next_try_at ?? null) : null,
      alert: retrying || view.phase === "not_returned",
      left: run ? Math.max(0, max - (run.tries ?? 0)) : null,
      max,
    };
  }
  const outcome = view.outcome;
  if (view.phase !== "done" || !outcome) return null;
  const key = outcome.left
    ? "done_left"
    : outcome.seen_back
      ? "done_seen_back"
      : outcome.recovered
        ? "done_recovered"
        : outcome.started
          ? "done_started"
          : outcome.raise_confirmed === false
            ? "done_not_taken"
            : "done_no_charge";
  return { key, value: outcome.original, unit: outcome.unit, at: outcome.at, alert: false, left: null, max };
}

/** Home Assistant's own action that runs the user's "heat now" script or presses its button. */
export function heatNowAction(entityId: string): { domain: string; service: string; data: Record<string, unknown> } | null {
  const domain = entityId.split(".", 1)[0];
  if (domain === "script") return { domain, service: "turn_on", data: { entity_id: entityId } };
  if (domain === "button") return { domain, service: "press", data: { entity_id: entityId } };
  return null;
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
  let start = nextMidnight(now - 26 * 3600000, zone);
  for (let next = nextMidnight(start, zone); next <= now; next = nextMidnight(start, zone)) start = next;
  return start;
}

/** A length of time in whole minutes, "1 h 05 min" from an hour on. */
export function minutes(seconds: number): { hours: number; minutes: number } {
  const total = Math.max(0, Math.round(seconds / 60));
  return { hours: Math.floor(total / 60), minutes: total % 60 };
}
