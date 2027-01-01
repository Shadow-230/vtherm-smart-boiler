// The parts of Home Assistant's frontend objects the page reads, and what the plugin's WebSocket
// commands answer (custom_components/vtherm_smart_boiler/websocket_api.py). Home Assistant passes
// a sidebar page `hass`, `narrow`, `route` and `panel`.

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
  last_changed: string;
  last_updated: string;
}

/** The part of Home Assistant's WebSocket connection (home-assistant-js-websocket's
 * `Connection`) the page listens to: "ready" when it is back after a drop. */
export interface ConnectionEvents {
  addEventListener(event: "ready", listener: () => void): void;
  removeEventListener?(event: "ready", listener: () => void): void;
}

export interface HomeAssistant {
  language: string;
  connection?: ConnectionEvents;
  /** `time_zone`: the profile's choice, the browser's ("local") or Home Assistant's ("server").
   * `time_format`: the profile's "Time format" — as its language has it ("language"), as the
   * browser's ("system"), 12 hours with AM/PM ("12") or 24 hours ("24"). */
  locale?: { language: string; time_zone?: "local" | "server"; time_format?: string };
  /** `unit_system.temperature`: Home Assistant's unit, °C or °F (I14.13). */
  config?: { time_zone?: string; unit_system?: { temperature?: string } };
  user?: { is_admin: boolean; name?: string };
  themes?: { darkMode?: boolean };
  states: Record<string, HassEntity>;
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  callService(domain: string, service: string, data?: Record<string, unknown>): Promise<unknown>;
  formatEntityState?(entity: HassEntity, state?: string): string;
  /** An integration's own texts in the user's language ("entity": its entities' names, states
   * and attribute states), as `component.<domain>.entity.…` keys. */
  loadBackendTranslation?(category: string, integration?: string): Promise<(key: string) => string>;
}

export interface PanelInfo {
  config?: { entry_id?: string };
}

export interface ZoneInfo {
  entity_id: string;
  emitter: "radiator" | "underfloor" | "convector";
  /** W9: a valve of the room is held open for the boiler's pump, or being closed by the plugin, as
   * the plugin answered; missing from an older one. Read through `valves.ts`'s `roomsHeldOpen`. */
  held_open?: boolean;
}

export interface CircuitInfo {
  id: string;
  name: string;
  /** I28: `mixing_valve`, a mixing valve the plugin runs (plan-i28-mixing-control.md). */
  control: "unmixed_shared" | "through_boiler" | "separate" | "passive_fixed" | "mixing_valve";
  fixed_temperature: number | null;
  max_flow: number | null;
  needed: number | null;
  zones: ZoneInfo[];
  /** I28.1: a mixing valve the plugin runs — what its water follows (one temperature, or a
   * curve of its own), the temperature (°C), its curve's slope and shift (K), and how the valve
   * is driven (A: a target written; B: a position). Read through `mixing.ts`'s
   * `mixingSettings`; missing from a plugin that does not hand them over. */
  mixing_target?: "fixed" | "curve" | null;
  mixing_temperature?: number | null;
  mixing_slope?: number | null;
  mixing_shift?: number | null;
  mixing_drive?: "target" | "position" | null;
  /** W32: how much warmer the boiler's water is asked to be than the water after its mixer, K. */
  water_excess?: number | null;
  /** W32: the water the user chose for a circuit the plugin runs no mixing valve on — whether
   * another automation's circuit has a mixer of its own, what the water follows, and only where
   * the choice uses it its curve's slope and shift (K) or its fixed temperature (°C); then the
   * same of the floor rooms that share a straight circuit. `null` for what is not answered;
   * missing from an older plugin. Read through `mixing.ts`'s `ownWaterSettings`. */
  has_mixer?: boolean | null;
  water_choice?: "main_curve" | "own_curve" | "fixed" | null;
  water_slope?: number | null;
  water_shift?: number | null;
  water_temperature?: number | null;
  floor_choice?: "main_curve" | "own_curve" | "fixed" | null;
  floor_slope?: number | null;
  floor_shift?: number | null;
  floor_temperature?: number | null;
  /** I29.2: a mixing circuit's mixed water's sensor (the user's own) and its setpoint's sensor
   * (the plugin's, recorded), whose histories the chart draws; missing from an older plugin. */
  mixing_sensor?: string | null;
  mixing_setpoint?: string | null;
  /** I30 (the owner, 2026-12-11: every circuit has a supply and a return): the entities whose
   * readings are its supply and return — a straight circuit's the boiler's, any other's its own
   * sensors; `null` for one not picked; missing from an older plugin. */
  supply_sensor?: string | null;
  return_sensor?: string | null;
  /** I30: whether they are the circuit's own (not the boiler's, as a straight circuit's are). */
  own_water?: boolean;
}

export interface CurveSettings {
  /** I14.11: the curve as boiler makers set it — water at `room` + `shift` at 20 °C outdoors,
   * rising by `slope` per degree colder. */
  slope: number;
  shift: number;
  /** The fixed reference (20 °C) and the design point the slope is read at (−15 °C). */
  room: number;
  design_outdoor: number;
  /** The water at the design point, the shift in it. */
  design_flow: number;
  /** The lowest water temperature; `null` where none is entered and none is assumed — a
   * standard boiler without its manual's value (the owner's decision of 2026-11-30). */
  hard_min: number | null;
  hard_max: number;
  circuit_max: number | null;
  boiler_max: number | null;
  advanced: boolean;
  /** I14.12: control's pace — the fastest setpoint change (K/min) and how often the water is
   * decided (min). Missing from an older plugin. */
  ramp_k_per_min?: number | null;
  /** W55: the setpoint's own rate on its way down after a warmer circuit (K/min); `null` where it
   * follows the ramp. Missing from an older plugin. */
  fall_k_per_min?: number | null;
  decision_interval_min?: number;
  /** I14.12: what the page may change now, each with the settings' bounds. Missing from an
   * older plugin. */
  page?: Record<string, PageBound>;
}

/** A number the page may change, with the settings' own bounds, step and unit (I14.12) — in
 * Home Assistant's unit, as the settings' form shows them, with the value it shows (I14.13;
 * `value` missing from an older plugin). */
export interface PageBound {
  min: number;
  max: number;
  step: number;
  unit: string | null;
  value?: number | null;
}

export interface Installation {
  entry_id: string;
  title: string;
  /** The version of the page the plugin serves now; absent from an older plugin. */
  page_version?: string | null;
  /** `dhw_priority`: hot water takes the rooms' heat while it runs (I14.20; missing from an
   * older plugin). `condensing_return`: the return below which the heat source condenses, °C,
   * by its fuel (plan-i22-heat-now.md, I22.9; missing from an older plugin, `null` where not known). */
  boiler: {
    type: string | null;
    dhw: string;
    condensing: boolean;
    dhw_priority?: boolean;
    condensing_return?: number | null;
  };
  circuits: CircuitInfo[];
  signals: Record<string, string>;
  /** O10: the settings offer the Pump running signal (not for a relay that reads nothing else);
   * missing from an older plugin, which the page takes as offered. */
  pump_offered?: boolean;
  /** The user's own hot-water controls by field — `dhw_setpoint_control`, `dhw_enable_control`
   * —, used through Home Assistant's own actions (I14.20). Missing from an older plugin; an older
   * one may still name `dhw_heat_now`, which the page no longer uses (I22.3). */
  hot_water_controls?: Record<string, string>;
  weather: string | null;
  /** The helper VT's central boiler switches, where control picked one: when VT asked for heat
   * (I14.16). Missing from an older plugin. */
  heat_demand?: string | null;
  entities: Record<string, string>;
  /** F39: each of the plugin's entities that belongs to a feature, by key, and that feature (the
   * Features sensor's attribute); absent from an older plugin. */
  features_of?: Record<string, string>;
  curve: CurveSettings | null;
  /** The monitor's short-burn length, minutes. */
  short_burn_min: number;
  /** VT has handed no room over and needs reloading once (I14.4). Missing from an older plugin. */
  vt_reload_needed?: boolean;
  /** Each room's name as the plugin gives it, by its thermostat — one a parent drives by the
   * parent's (I14.8). Missing from an older plugin. */
  room_names?: Record<string, string>;
  /** VT's central boiler's two thresholds as the user picked them in the settings (I14.12, N30):
   * the page reads their states itself. `null` where the settings do not ask them (no control);
   * missing from an older plugin. */
  vt_thresholds?: { devices: string | null; power: string | null } | null;
  /** The rooms against VT's thresholds as the plugin read them (I16.3); `null` without control,
   * missing from an older plugin. */
  zones_call?: ZonesCall | null;
  /** Where the plugin Zone Boiler Demand is set up: its domain and its heat call, the binary sensor
   * whose state the page reads itself (`zone-boiler-demand.ts`; `null`: none to read); `null` where
   * it is not set up, missing from an older plugin. */
  zone_boiler_demand?: { domain: string; heat_call: string | null } | null;
}

/** Over a window, seconds: the zone's demand and VT's call both known, at full demand, and of
 * that, VT not calling the boiler (I16.3). */
export interface ZoneWait {
  known_s: number;
  full_s: number;
  waiting_s: number;
}

/** One room's answer: can it call the boiler by itself (I16.3). `from_percent`: the share of
 * its demand it calls from ("from": that share included, VT's `>=`; "above": only above it, as
 * for switches VT spreads over its cycle); `partial`: one threshold is not known and the other
 * does not let it call; `marked` (W66): the user marked it as too small to heat alone and the mark
 * holds, whatever `answer`, VT's own, says; an older plugin gives none. */
export interface ZoneCallInfo {
  entity_id: string;
  name: string;
  answer: "yes" | "from" | "above" | "never" | "unknown";
  from_percent: number | null;
  decided_by: "devices" | "power" | null;
  partial: boolean;
  marked?: boolean;
  day: ZoneWait | null;
  week: ZoneWait | null;
}

/** VT's thresholds as the plugin read them — the device count, the power in watts; `null`
 * where not known — and each room's answer (I16.3). */
export interface ZonesCall {
  devices: number | null;
  power_w: number | null;
  /** VT's activation delay in seconds, left out of each wait (the owner, 2026-12-05); `null`
   * where not known, absent from an older plugin. */
  activation_delay_s?: number | null;
  zones: ZoneCallInfo[];
}

/** One run of the boiler heating hot water, as the plugin's `hot_water` command answers it:
 * Unix times in seconds, `end` `null` while it runs. */
export interface HotWaterCharge {
  start: number;
  end: number | null;
  seconds: number;
  start_seen: boolean;
  end_seen: boolean;
  temperature_start: number | null;
  temperature_end: number | null;
}

/** The boiler's hot-water charges (I14.20): the last one ended, the one running, those since
 * the page's midnight, and for a tank the start difference the last charges show. */
export interface HotWaterCharges {
  mapped: boolean;
  last: HotWaterCharge | null;
  ongoing: HotWaterCharge | null;
  since: number;
  count: number;
  seconds: number;
  start_difference: { kelvin: number; charges: number } | null;
  min_charges: number;
}

/** How the last hot-water request ended (plan-i22-heat-now.md, I22.1): the boiler started charging,
 * no charge within the limit, not known (no hot-water signal), or cut short by a stop of Home
 * Assistant or the plugin. */
export type RequestOutcome = "charge_started" | "no_charge" | "unknown" | "cut_by_stop";

/** The last request: when it was asked and ended, how, and when its charge began (Unix
 * seconds; `null` where not known). */
export interface HotWaterRequestLast {
  asked_at: number;
  ended_at: number | null;
  outcome: RequestOutcome;
  charge_at: number | null;
}

/** "Heat hot water now" as a request (I22.3), as the plugin's `hot_water_request` command answers
 * it, read through `hot-water.ts`'s `requestView`: whether the boiler type heats hot water
 * (`available`), whether a request is on, when it was asked and when it goes off at the latest
 * (Unix seconds), the limit (s), why a press would be refused now (`no_hot_water`, `already_on`,
 * `charging`; `null`: it would not be), and the last request. The answer to a press adds
 * `refused`, a code or `null`. */
export interface HotWaterRequestView {
  available: boolean;
  on: boolean;
  asked_at: number | null;
  until: number | null;
  limit_s: number;
  refusal: string | null;
  last: HotWaterRequestLast | null;
}
