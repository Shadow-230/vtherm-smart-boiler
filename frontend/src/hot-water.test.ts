import { describe, expect, it } from "vitest";
import {
  CONFIRM_WITHIN_MS,
  ENABLE_WITHIN_MS,
  band,
  enableAction,
  enableNotTaken,
  enableSays,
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
import { LANGUAGES, localize } from "./localize";
import type { HassEntity, HeatNowView, Installation } from "./types";

function entity(
  entity_id: string,
  state: string,
  attributes: Record<string, unknown> = {},
  changed = "2026-11-30T10:00:00Z",
): HassEntity {
  return { entity_id, state, attributes, last_changed: changed, last_updated: changed };
}

const INSTALLATION: Installation = {
  entry_id: "e1",
  title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true, dhw_priority: true },
  circuits: [],
  signals: { dhw_active: "binary_sensor.dhw", dhw_setpoint: "sensor.dhw_setpoint" },
  hot_water_controls: { dhw_setpoint_control: "number.dhw_setpoint" },
  weather: null,
  entities: {},
  curve: null,
  short_burn_min: 10,
};

describe("the hot-water tile", () => {
  it("shows where the boiler heats hot water and something of it is picked", () => {
    expect(hotWaterShown(INSTALLATION)).toBe(true);
    expect(hotWaterShown({ ...INSTALLATION, boiler: { ...INSTALLATION.boiler, dhw: "none" } })).toBe(false);
    const nothing = { ...INSTALLATION, signals: { flame: "binary_sensor.flame" }, hot_water_controls: undefined };
    expect(hotWaterShown(nothing)).toBe(false);
    expect(hotWaterShown({ ...nothing, hot_water_controls: { dhw_setpoint_control: "number.x" } })).toBe(true);
  });

  it("counts the charging time as the rooms waiting only for a tank with priority", () => {
    expect(roomsWait(INSTALLATION)).toBe(true);
    expect(roomsWait({ ...INSTALLATION, boiler: { ...INSTALLATION.boiler, dhw_priority: false } })).toBe(false);
    expect(roomsWait({ ...INSTALLATION, boiler: { ...INSTALLATION.boiler, dhw: "combi" } })).toBe(false);
    const older = { ...INSTALLATION, boiler: { type: null, dhw: "storage", condensing: true } };
    expect(roomsWait(older)).toBe(true); // an older plugin: priority, as the setup's default
  });
});

describe("the setpoint", () => {
  it("is the boiler's confirmed one where picked, else the writable entity's own value", () => {
    const states = {
      "sensor.dhw_setpoint": entity("sensor.dhw_setpoint", "55"),
      "number.dhw_setpoint": entity("number.dhw_setpoint", "58"),
      "water_heater.boiler": entity("water_heater.boiler", "eco", { temperature: 52 }),
    };
    expect(shownSetpoint(INSTALLATION, states)).toEqual({ value: 55, confirmed: true });
    const alone = { ...INSTALLATION, signals: { dhw_setpoint: "number.dhw_setpoint" } };
    expect(shownSetpoint(alone, states)).toEqual({ value: 58, confirmed: false });
    const heater = { ...INSTALLATION, signals: {}, hot_water_controls: { dhw_setpoint_control: "water_heater.boiler" } };
    expect(shownSetpoint(heater, states)).toEqual({ value: 52, confirmed: false });
    expect(shownSetpoint({ ...heater, hot_water_controls: {} }, states)).toEqual({ value: null, confirmed: false });
    expect(shownSetpoint(heater, {})).toEqual({ value: null, confirmed: false });
    const number = { ...heater, hot_water_controls: { dhw_setpoint_control: "number.dhw_setpoint" } };
    expect(shownSetpoint(number, states)).toEqual({ value: 58, confirmed: false });
  });

  it("is changed within the entity's own bounds, through its domain's own action", () => {
    const number = setpointControl(entity("number.dhw", "50", { min: 40, max: 65, step: 1, unit_of_measurement: "°C" }));
    expect(number).toMatchObject({ domain: "number", min: 40, max: 65, step: 1, value: 50, unit: "°C" });
    expect(setpointAction(number!, 70)).toEqual({
      domain: "number",
      service: "set_value",
      data: { entity_id: "number.dhw", value: 65 },
    });
    const helper = setpointControl(entity("input_number.dhw", "45", { min: "30", max: "65" }));
    expect(helper).toMatchObject({ domain: "input_number", step: 1, value: 45, unit: "°C" });
    expect(setpointAction(helper!, 20).data).toEqual({ entity_id: "input_number.dhw", value: 30 });
    const heater = setpointControl(
      entity("water_heater.boiler", "eco", { supported_features: 1, min_temp: 30, max_temp: 70, temperature: 55 }),
    );
    expect(heater).toMatchObject({ domain: "water_heater", step: 0.5, value: 55 });
    expect(setpointAction(heater!, 50)).toEqual({
      domain: "water_heater",
      service: "set_temperature",
      data: { entity_id: "water_heater.boiler", temperature: 50 },
    });
  });

  it("is a climate's target too — the OTGW firmware's own — changed with its set_temperature", () => {
    const climate = setpointControl(
      entity("climate.dhw_control", "auto", {
        supported_features: 1, min_temp: 40, max_temp: 65, target_temp_step: 1, temperature: 55,
      }),
    );
    expect(climate).toMatchObject({ domain: "climate", min: 40, max: 65, step: 1, value: 55 });
    expect(setpointAction(climate!, 70)).toEqual({
      domain: "climate",
      service: "set_temperature",
      data: { entity_id: "climate.dhw_control", temperature: 65 },
    });
    expect(setpointControl(entity("climate.dhw_control", "auto", { supported_features: 0, min_temp: 40, max_temp: 65 }))).toBeNull();
    const alone = { ...INSTALLATION, signals: {}, hot_water_controls: { dhw_setpoint_control: "climate.dhw_control" } };
    const states = { "climate.dhw_control": entity("climate.dhw_control", "auto", { temperature: 53 }) };
    expect(shownSetpoint(alone, states)).toEqual({ value: 53, confirmed: false });
  });

  it("is not offered where the entity cannot be changed", () => {
    expect(setpointControl(undefined)).toBeNull();
    expect(setpointControl(entity("number.dhw", "unavailable", { min: 40, max: 65 }))).toBeNull();
    expect(setpointControl(entity("number.dhw", "50", { min: 60, max: 40 }))).toBeNull();
    expect(setpointControl(entity("number.dhw", "50", {}))).toBeNull();
    expect(setpointControl(entity("water_heater.b", "eco", { supported_features: 0, min_temp: 30, max_temp: 70 }))).toBeNull();
    expect(setpointControl(entity("sensor.dhw", "50", { min: 40, max: 65 }))).toBeNull();
  });

  it("waits for the boiler after a change, and says when it does not follow", () => {
    expect(setpointWait(55, 0, 50, 1000)).toBe("waiting");
    expect(setpointWait(55, 0, null, 1000)).toBe("waiting");
    expect(setpointWait(55, 0, 54.5, 1000)).toBeNull();
    expect(setpointWait(55, 0, 50, CONFIRM_WITHIN_MS + 1)).toBe("not_confirmed");
    expect(setpointWait(55, 0, 55, CONFIRM_WITHIN_MS + 1)).toBeNull();
  });

  it("draws the boiler's band below the setpoint, whatever the sign of its difference", () => {
    expect(band(55, -5)).toEqual([50, 55]);
    expect(band(55, 6)).toEqual([49, 55]);
    expect(band(null, 4)).toBeNull();
    expect(band(55, null)).toBeNull();
  });
});

describe("hot water's on/off", () => {
  it("reads a switch, an input boolean or a select's plain options", () => {
    expect(enableSays(entity("switch.hw", "on"))).toBe(true);
    expect(enableSays(entity("input_boolean.hw", "off"))).toBe(false);
    expect(enableSays(entity("select.hw", "Off"))).toBe(false);
    expect(enableSays(entity("select.hw", "1"))).toBe(true);
    expect(enableSays(entity("select.hw", "Auto"))).toBeNull(); // the thermostat's own choice
    expect(enableSays(undefined)).toBeNull();
  });

  it("says the command was not taken once the boiler's bit disagrees for over a minute", () => {
    const at = Date.parse("2026-11-30T10:00:00Z");
    const control = entity("switch.hw", "off", {}, "2026-11-30T10:00:00Z");
    const bit = entity("binary_sensor.dhw_enabled", "on", {}, "2026-11-30T08:00:00Z");
    expect(enableNotTaken(control, bit, at + ENABLE_WITHIN_MS - 1)).toBe(false);
    expect(enableNotTaken(control, bit, at + ENABLE_WITHIN_MS + 1)).toBe(true);
    const agrees = entity("binary_sensor.dhw_enabled", "off", {}, "2026-11-30T10:00:16Z");
    expect(enableNotTaken(control, agrees, at + 10 * ENABLE_WITHIN_MS)).toBe(false);
    const unknown = entity("binary_sensor.dhw_enabled", "unavailable");
    expect(enableNotTaken(control, unknown, at + 10 * ENABLE_WITHIN_MS)).toBe(false);
    expect(enableNotTaken(entity("select.hw", "Auto"), bit, at + 10 * ENABLE_WITHIN_MS)).toBe(false);
    expect(enableNotTaken(control, undefined, at)).toBe(false);
  });

  it("is switched through its domain's own action", () => {
    expect(enableAction("switch.hw", { on: true })).toEqual({
      domain: "switch",
      service: "turn_on",
      data: { entity_id: "switch.hw" },
    });
    expect(enableAction("input_boolean.hw", { on: false })?.service).toBe("turn_off");
    expect(enableAction("select.hw", { option: "Off" })).toEqual({
      domain: "select",
      service: "select_option",
      data: { entity_id: "select.hw", option: "Off" },
    });
    expect(enableAction("select.hw", {})).toBeNull();
    expect(enableAction("switch.hw", {})).toBeNull();
    expect(enableAction("light.hw", { on: true })).toBeNull();
  });
});

describe("heat now", () => {
  it("runs the user's script or presses the user's button, nothing else", () => {
    expect(heatNowAction("script.heat")).toEqual({ domain: "script", service: "turn_on", data: { entity_id: "script.heat" } });
    expect(heatNowAction("button.heat")?.service).toBe("press");
    expect(heatNowAction("switch.heat")).toBeNull();
  });
});

// I14.21: the built-in "heat now" as the plugin answers it — sample values.
const VIEW: HeatNowView = {
  available: true,
  refusal: null,
  phase: "idle",
  runs_left: 5,
  runs_max: 5,
  possible_at: null,
  cooldown_s: 1800,
  wait_s: 180,
  pause_s: 15,
  tries_max: 3,
  retry_s: 180,
  difference: { kelvin: 5, source: "default" },
  plan: { original: 55, raised: 61, unit: "°C" },
  run: null,
  next_try_at: null,
  failed_since: null,
  outcome: null,
};
const RUN = { original: 55, raised: 61, unit: "°C", started_at: 1000, tries: 0 };
const OUTCOME: NonNullable<HeatNowView["outcome"]> = {
  at: 1200, started: true, raise_confirmed: true, left: false, recovered: false, seen_back: false, original: 55, unit: "°C",
};

describe("the built-in heat now", () => {
  it("is the button's where no script or button of the user's is picked, for a tank with the setpoint's entity", () => {
    expect(heatNowKind(INSTALLATION)).toBe("builtin");
    const script = { ...INSTALLATION, hot_water_controls: { ...INSTALLATION.hot_water_controls, dhw_heat_now: "script.x" } };
    expect(heatNowKind(script)).toBe("script");
    expect(heatNowKind({ ...INSTALLATION, boiler: { ...INSTALLATION.boiler, dhw: "combi" } })).toBeNull();
    expect(heatNowKind({ ...INSTALLATION, hot_water_controls: {} })).toBeNull();
  });

  it("is under way until the setpoint is back", () => {
    expect(heatNowBusy(null)).toBe(false);
    for (const phase of ["raising", "waiting", "started", "returning", "retrying"] as const) {
      expect(heatNowBusy({ ...VIEW, phase, run: RUN })).toBe(true);
    }
    expect(heatNowBusy(VIEW)).toBe(false);
    expect(heatNowBusy({ ...VIEW, phase: "done", outcome: OUTCOME })).toBe(false);
    // The tries spent: no run under way — the setpoint's own form is the user's to set it back.
    expect(heatNowBusy({ ...VIEW, phase: "not_returned", run: { ...RUN, tries: 3 } })).toBe(false);
  });

  it("says where a run stands and how the last one ended", () => {
    expect(heatNowStatus(null)).toBeNull();
    expect(heatNowStatus(VIEW)).toBeNull();
    expect(heatNowStatus({ ...VIEW, phase: "waiting", run: RUN })).toEqual({
      key: "waiting", value: 55, unit: "°C", at: null, alert: false, left: 3, max: 3,
    });
    // A failed return: the next try's time, and the tries left of the three.
    expect(heatNowStatus({ ...VIEW, phase: "retrying", run: { ...RUN, tries: 1 }, next_try_at: 1500 })).toEqual({
      key: "retrying", value: 55, unit: "°C", at: 1500, alert: true, left: 2, max: 3,
    });
    expect(heatNowStatus({ ...VIEW, phase: "not_returned", run: { ...RUN, tries: 3 } })).toMatchObject({
      key: "not_returned", value: 55, at: null, alert: true, left: 0,
    });
    expect(heatNowStatus({ ...VIEW, phase: "returning", run: null })).toMatchObject({ value: null, left: null });
    // An older answer without the limits: three tries all the same.
    const older = { ...VIEW, phase: "retrying" as const, run: { original: 55, raised: 61, unit: "°C", started_at: 1 } };
    delete older.tries_max;
    delete older.next_try_at;
    expect(heatNowStatus(older)).toMatchObject({ at: null, left: 3, max: 3 });
    const done = (changes: Partial<typeof OUTCOME>) =>
      heatNowStatus({ ...VIEW, phase: "done", outcome: { ...OUTCOME, ...changes } })?.key;
    expect(done({})).toBe("done_started");
    expect(done({ started: false })).toBe("done_no_charge");
    expect(done({ started: false, raise_confirmed: false })).toBe("done_not_taken");
    expect(done({ left: true, recovered: true })).toBe("done_left");
    expect(done({ recovered: true, started: null })).toBe("done_recovered");
    expect(done({ seen_back: true, recovered: true, started: null })).toBe("done_seen_back");
    expect(done({ seen_back: true, left: true })).toBe("done_left");
    expect(heatNowStatus({ ...VIEW, phase: "done", outcome: OUTCOME })).toMatchObject({ value: 55, at: 1200 });
    expect(heatNowStatus({ ...VIEW, phase: "done" })).toBeNull();
  });

  it("has every text it names, in every language", () => {
    const keys = [
      "raising", "waiting", "started", "returning", "retrying", "not_returned",
      "done_started", "done_no_charge", "done_not_taken", "done_left", "done_recovered", "done_seen_back",
    ];
    for (const language of Object.keys(LANGUAGES)) {
      for (const key of keys) {
        const text = localize(language, `hot_water.heat_now_state.${key}`, { value: "55 °C", time: "10:00", left: "2", max: "3" });
        expect(text).not.toContain("hot_water.");
        expect(text).not.toContain("{");
      }
      // Why a run cannot start: the limit and the time between runs say when it can again.
      for (const key of ["limit", "cooldown", "not_back"]) {
        const text = localize(language, `hot_water.heat_now_refusal.${key}`, { max: "5", minutes: "30", time: "14:30" });
        expect(text).not.toContain("{");
        if (key !== "not_back") expect(text).toContain("14:30");
      }
    }
  });
});

describe("the day and its lengths", () => {
  it("starts today at the zone's own midnight", () => {
    const now = Date.parse("2026-11-30T10:30:00Z");
    expect(startOfToday(now, "UTC")).toBe(Date.parse("2026-11-30T00:00:00Z"));
    expect(startOfToday(now, "Europe/Warsaw")).toBe(Date.parse("2026-11-29T23:00:00Z"));
    const justAfter = Date.parse("2026-11-30T00:00:30Z");
    expect(startOfToday(justAfter, "UTC")).toBe(Date.parse("2026-11-30T00:00:00Z"));
    const dst = Date.parse("2026-03-29T00:30:00Z"); // 01:30 in Warsaw, the night the clocks skip
    expect(startOfToday(dst, "Europe/Warsaw")).toBe(Date.parse("2026-03-28T23:00:00Z"));
  });

  it("gives whole minutes and hours", () => {
    expect(minutes(65 * 60 + 20)).toEqual({ hours: 1, minutes: 5 });
    expect(minutes(-5)).toEqual({ hours: 0, minutes: 0 });
  });
});
