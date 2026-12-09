import { describe, expect, it } from "vitest";
import {
  CHARGE_MATCH_S,
  CONFIRM_WITHIN_MS,
  ENABLE_WITHIN_MS,
  REQUEST_LIMIT_S,
  REQUEST_SHOWN_S,
  band,
  enableAction,
  enableNotTaken,
  enableSays,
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
import { LANGUAGES, localize } from "./localize";
import type { HassEntity, HotWaterRequestView, Installation } from "./types";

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

describe("the setpoint's form not shown (I22.3)", () => {
  const states = {
    "number.dhw_setpoint": entity("number.dhw_setpoint", "50", { min: 40, max: 65, step: 1 }),
    "number.no_range": entity("number.no_range", "50", {}),
    "number.gone": entity("number.gone", "unavailable", { min: 40, max: 65 }),
    "water_heater.plain": entity("water_heater.plain", "eco", { supported_features: 0, min_temp: 30, max_temp: 70 }),
  };
  const picked = (id: string | undefined): Installation => ({
    ...INSTALLATION,
    hot_water_controls: id ? { dhw_setpoint_control: id } : {},
  });

  it("is shown where the entity can be changed: nothing to say", () => {
    expect(setpointMissing(INSTALLATION, states)).toBeNull();
  });

  it("says why: no entity picked, the entity unavailable or not there, or giving no range", () => {
    expect(setpointMissing(picked(undefined), states)).toBe("no_entity");
    expect(setpointMissing({ ...INSTALLATION, hot_water_controls: undefined }, states)).toBe("no_entity");
    expect(setpointMissing(picked("number.gone"), states)).toBe("unavailable");
    expect(setpointMissing(picked("number.renamed"), states)).toBe("unavailable");
    expect(setpointMissing(picked("number.no_range"), states)).toBe("no_range");
    expect(setpointMissing(picked("water_heater.plain"), states)).toBe("no_range");
  });

  it("has its texts in every language", () => {
    for (const language of Object.keys(LANGUAGES)) {
      for (const key of ["no_entity", "unavailable", "no_range"]) {
        const text = localize(language, `hot_water.setpoint_why.${key}`, { name: "number.dhw" });
        expect(text).not.toContain("hot_water.");
        expect(text).not.toContain("{");
      }
    }
  });
});

// I22: the hot-water request as the plugin answers it — sample values, Unix seconds.
const ASKED = 1_765_200_000;
const REQUEST: HotWaterRequestView = {
  available: true,
  on: false,
  asked_at: null,
  until: null,
  limit_s: 300,
  refusal: null,
  last: null,
};

describe("the hot-water request's answer (I22.3)", () => {
  it("reads the view, and the view beside `refused` in a press's answer, flat or nested", () => {
    const view = {
      available: true,
      on: true,
      asked_at: ASKED,
      until: ASKED + 300,
      limit_s: 300,
      refusal: "already_on",
      last: { asked_at: ASKED - 3600, ended_at: ASKED - 3500, outcome: "charge_started", charge_at: ASKED - 3500 },
    };
    expect(requestView(view)).toEqual(view);
    expect(requestView({ refused: null, ...view })).toEqual(view);
    expect(requestView({ refused: "charging", view })).toEqual(view);
    expect(requestRefused({ refused: "charging", view })).toBe("charging");
    expect(requestRefused({ refused: null, ...view })).toBeNull();
  });

  it("is no view where the answer is none (missing)", () => {
    for (const answer of [null, undefined, "garbage", 5, [], true]) expect(requestView(answer)).toBeNull();
    expect(requestRefused(null)).toBeNull();
    expect(requestRefused("charging")).toBeNull();
  });

  it("reads an empty answer as nothing offered and nothing on", () => {
    expect(requestView({})).toEqual({ ...REQUEST, available: false });
  });

  it("reads parts of the wrong type as not there: the button not offered, no time, the plugin's limit", () => {
    const wrong = requestView({
      available: "yes",
      on: "on",
      asked_at: "14:35",
      until: Number.NaN,
      limit_s: -5,
      refusal: 7,
      last: { asked_at: Number.POSITIVE_INFINITY, outcome: "charge_started" },
    });
    expect(wrong).toEqual({ ...REQUEST, available: false, limit_s: REQUEST_LIMIT_S });
    expect(requestView({ ...REQUEST, limit_s: "300" })?.limit_s).toBe(REQUEST_LIMIT_S);
    expect(requestView({ ...REQUEST, refusal: "  " })?.refusal).toBeNull();
    expect(requestView({ ...REQUEST, last: ["charge_started"] })?.last).toBeNull();
    expect(requestView({ ...REQUEST, asked_at: 0, until: -1 })).toMatchObject({ asked_at: null, until: null });
  });

  it("reads an outcome it does not know, or none, as not known; the charge's time only where it is one", () => {
    const last = (changes: Record<string, unknown>) =>
      requestView({ ...REQUEST, last: { asked_at: ASKED, ended_at: ASKED + 300, ...changes } })?.last;
    expect(last({ outcome: "exploded" })?.outcome).toBe("unknown");
    expect(last({})?.outcome).toBe("unknown");
    expect(last({ outcome: "no_charge", charge_at: "soon" })).toEqual({
      asked_at: ASKED,
      ended_at: ASKED + 300,
      outcome: "no_charge",
      charge_at: null,
    });
  });
});

describe("what the tile says of the request (I22.3)", () => {
  const now = ASKED + 120;
  const ended = (outcome: string, changes: Record<string, unknown> = {}) =>
    requestView({ ...REQUEST, last: { asked_at: ASKED, ended_at: ASKED + 60, outcome, charge_at: null, ...changes } });

  it("says nothing before any request, or without an answer", () => {
    expect(requestStatus(null, null, now)).toBeNull();
    expect(requestStatus(REQUEST, null, now)).toBeNull();
  });

  it("says when it was asked while it is on, with the limit in minutes", () => {
    const on = { ...REQUEST, on: true, asked_at: ASKED, until: ASKED + 300 };
    expect(requestStatus(on, null, now)).toEqual({ key: "asked", asked: ASKED, charge: null, minutes: 5 });
    // A request on beside an older outcome (mixed up): the one on is told.
    const both = { ...on, last: ended("no_charge")?.last ?? null };
    expect(requestStatus(both, null, now)?.key).toBe("asked");
    // On without its time (missing): still told, its time not known.
    expect(requestStatus({ ...on, asked_at: null }, null, now)).toMatchObject({ key: "asked", asked: null });
    expect(requestStatus({ ...on, limit_s: 20 }, null, now)?.minutes).toBe(1);
  });

  it("says the charge it brought runs while it does, and when it began once it is over", () => {
    const started = ended("charge_started", { charge_at: ASKED + 60 });
    expect(requestStatus(started, ASKED + 61, now)).toEqual({ key: "charging", asked: ASKED, charge: ASKED + 60, minutes: 5 });
    expect(requestStatus(started, null, now)?.key).toBe("charge_started");
    // Another charge, begun long after it: not the request's own.
    expect(requestStatus(started, ASKED + 60 + CHARGE_MATCH_S + 1, now)?.key).toBe("charge_started");
    // The charge's time missing: the request's end stands for it.
    expect(requestStatus(ended("charge_started"), ASKED + 60, now)).toMatchObject({ key: "charging", charge: ASKED + 60 });
  });

  it("says no charge, not known, or cut short by a stop", () => {
    expect(requestStatus(ended("no_charge"), null, now)?.key).toBe("no_charge");
    expect(requestStatus(ended("unknown"), null, now)?.key).toBe("unknown");
    expect(requestStatus(ended("cut_by_stop"), null, now)?.key).toBe("cut_by_stop");
  });

  it("says nothing of a request that ended over a day ago; a clock gone back still tells it", () => {
    const old = ended("no_charge");
    expect(requestStatus(old, null, ASKED + 60 + REQUEST_SHOWN_S + 1)).toBeNull();
    expect(requestStatus(old, null, ASKED + 60 + REQUEST_SHOWN_S)).not.toBeNull();
    expect(requestStatus(old, null, ASKED - 3600)?.key).toBe("no_charge");
  });

  it("offers the button only where a press would ask: never while one is on or being asked", () => {
    expect(requestOffered(REQUEST, false)).toBe(true);
    expect(requestOffered(null, false)).toBe(false);
    expect(requestOffered({ ...REQUEST, available: false }, false)).toBe(false);
    expect(requestOffered({ ...REQUEST, on: true }, false)).toBe(false);
    expect(requestOffered(REQUEST, true)).toBe(false);
    for (const refusal of ["already_on", "charging", "no_hot_water", "something_new"]) {
      expect(requestOffered({ ...REQUEST, refusal }, false)).toBe(false);
    }
  });

  it("has every text it names, in every language", () => {
    for (const language of Object.keys(LANGUAGES)) {
      for (const key of ["asked", "charging", "charge_started", "no_charge", "unknown", "cut_by_stop"]) {
        const text = localize(language, `hot_water.request_state.${key}`, { asked: "14:35", charge: "14:36", minutes: "5" });
        expect(text).not.toContain("hot_water.");
        expect(text).not.toContain("{");
      }
      for (const key of ["no_hot_water", "already_on", "charging", "other"]) {
        const text = localize(language, `hot_water.request_refusal.${key}`, { code: "x" });
        expect(text).not.toContain("hot_water.");
        expect(text).not.toContain("{");
      }
      expect(localize(language, "hot_water.request_hint", { minutes: "5" })).toContain("5");
      // The built-in run and the own script are gone, with their texts (I22.4).
      expect(localize(language, "hot_water.heat_now_state.waiting")).toBe("hot_water.heat_now_state.waiting");
      expect(localize(language, "hot_water.heat_now_hint")).toBe("hot_water.heat_now_hint");
    }
    expect(localize("en", "hot_water.request_state.no_charge", { asked: "14:35", minutes: "5" })).toContain(
      "within 5 minutes",
    );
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
