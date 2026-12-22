import { describe, expect, it } from "vitest";
import {
  dayLabel,
  shortDayLabel,
  HOUR_MS,
  advanceHistory,
  axisTicks,
  clock,
  hotWaterSeries,
  hourTicks,
  known,
  momentLabel,
  numbers,
  parseHistory,
  rangeOf,
  requestedWater,
  sampleAt,
  statesAt,
  valueAt,
  stepPath,
  stretches,
  stateLanes,
  watchedEntities,
} from "./timeline";
import type { HassEntity, Installation } from "./types";

const INSTALLATION: Installation = {
  entry_id: "e", title: "Boiler", boiler: { type: "combi", dhw: "combi", condensing: true },
  circuits: [{
    id: "c", name: "c", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
    zones: [{ entity_id: "climate.a", emitter: "radiator" }, { entity_id: "climate.a", emitter: "underfloor" }],
  }],
  signals: { flame: "binary_sensor.flame", flow: "sensor.flow" },
  weather: "weather.home",
  entities: { control_state: "sensor.state", control: "switch.control", features: "sensor.features" },
  curve: null,
  short_burn_min: 10,
};

describe("the entities followed", () => {
  it("are the signals, the plugin's own the overview reads and the weather — never VT's rooms", () => {
    expect(watchedEntities(INSTALLATION)).toEqual([
      "binary_sensor.flame", "sensor.flow", "sensor.state", "switch.control", "weather.home",
    ]);
    expect(watchedEntities({ ...INSTALLATION, weather: null })).not.toContain("weather.home");
  });

  it("include the helper VT's central boiler switches, for the heat-demand lane (I14.16)", () => {
    const helped = { ...INSTALLATION, heat_demand: "input_boolean.vt_boiler" };
    expect(watchedEntities(helped)).toContain("input_boolean.vt_boiler");
  });

  it("include the user's hot-water setpoint entity and on/off, never the heat-now (I14.20)", () => {
    const controls = {
      dhw_setpoint_control: "number.dhw", dhw_enable_control: "switch.dhw", dhw_heat_now: "script.heat",
    };
    const watched = watchedEntities({ ...INSTALLATION, hot_water_controls: controls });
    expect(watched).toEqual(expect.arrayContaining(["number.dhw", "switch.dhw"]));
    expect(watched).not.toContain("script.heat");
  });
});

// W38-D2 (Home Assistant refuses the whole read for one wrong id, `invalid_entity_ids`): every id
// the overview asks the recorder for is a string with content other than blanks.
describe("the entities followed, with an id that is not picked (W38-D2)", () => {
  const NOT_PICKED: [string, unknown][] = [
    ["an empty string", ""],
    ["blanks", "   "],
    ["a tab", "\t"],
    ["null", null],
    ["undefined", undefined],
    ["a number", 5],
    ["zero", 0],
    ["true", true],
    ["an object", {}],
    ["a list", []],
  ];
  const GOOD = {
    ...INSTALLATION,
    signals: { flame: "binary_sensor.flame", flow: "sensor.flow", modulation: "sensor.modulation" },
    entities: {
      control_state: "sensor.state", control_setpoint: "sensor.setpoint", demand_count: "sensor.demand",
      boiler_called: "binary_sensor.called", control: "switch.control",
    },
    weather: "weather.home",
    heat_demand: "input_boolean.vt_boiler",
    hot_water_controls: { dhw_setpoint_control: "number.dhw", dhw_enable_control: "switch.dhw" },
  } as unknown as Installation;
  const GOOD_IDS = watchedEntities(GOOD);

  /** `GOOD` with `id` put at one place, as a broken or older answer of the plugin might. */
  const WHERE: [string, (id: unknown) => Installation][] = [
    ["a signal", (id) => ({ ...GOOD, signals: { ...GOOD.signals, flow: id } }) as unknown as Installation],
    ["the modulation signal", (id) => ({ ...GOOD, signals: { ...GOOD.signals, modulation: id } }) as unknown as Installation],
    ["a plugin's own entity", (id) => ({ ...GOOD, entities: { ...GOOD.entities, control_state: id } }) as unknown as Installation],
    ["the weather", (id) => ({ ...GOOD, weather: id }) as unknown as Installation],
    ["the heat demand", (id) => ({ ...GOOD, heat_demand: id }) as unknown as Installation],
    ["a hot-water setpoint control", (id) => ({ ...GOOD, hot_water_controls: { ...GOOD.hot_water_controls, dhw_setpoint_control: id } }) as unknown as Installation],
    ["a hot-water on/off control", (id) => ({ ...GOOD, hot_water_controls: { ...GOOD.hot_water_controls, dhw_enable_control: id } }) as unknown as Installation],
  ];

  it("hold every good id once, as before", () => {
    expect(GOOD_IDS).toEqual(expect.arrayContaining([
      "binary_sensor.flame", "sensor.flow", "sensor.modulation", "sensor.state", "sensor.setpoint", "sensor.demand",
      "binary_sensor.called", "switch.control", "weather.home", "input_boolean.vt_boiler", "number.dhw", "switch.dhw",
    ]));
    expect(new Set(GOOD_IDS).size).toBe(GOOD_IDS.length);
  });

  for (const [place, put] of WHERE) {
    it(`leave out ${place} that is blank or no text, and keep the good ids beside it`, () => {
      for (const [name, bad] of NOT_PICKED) {
        const watched = watchedEntities(put(bad));
        expect(watched.every((id) => typeof id === "string" && id.trim().length > 0), `${place}: ${name}`).toBe(true);
        // Only what was put there goes: every other id of the good installation stays, each once.
        const expected = watchedEntities(put(null));
        expect(watched, `${place}: ${name}`).toEqual(expected);
        expect(new Set(watched).size).toBe(watched.length);
        expect(watched.length, `${place}: ${name}`).toBe(GOOD_IDS.length - 1);
        for (const id of watched) expect(GOOD_IDS).toContain(id);
      }
    });
  }

  it("leave out every kind at once and keep what is picked, each once", () => {
    const broken = {
      ...GOOD,
      signals: { flame: "binary_sensor.flame", flow: "   ", return: 5, pressure: {}, modulation: null },
      entities: { control_state: "", control_setpoint: "\t", control: "switch.control", boiler_called: [] },
      weather: "   ",
      heat_demand: 0,
      hot_water_controls: { dhw_setpoint_control: "", dhw_enable_control: {} },
    } as unknown as Installation;
    expect(watchedEntities(broken)).toEqual(["binary_sensor.flame", "switch.control"]);
  });

  it("leave out a mixing circuit's id that is blank, whitespace or no text, and keep the good one", () => {
    const circuit = (id: unknown) => ({
      id: "m", name: "m", control: "mixing_valve", fixed_temperature: null, max_flow: null, needed: null, own_water: true,
      mixing_sensor: id, mixing_setpoint: "sensor.mix_setpoint", supply_sensor: id, return_sensor: "sensor.mix_return",
      zones: [{ entity_id: "climate.a", emitter: "underfloor" }],
    });
    for (const [name, bad] of NOT_PICKED) {
      const watched = watchedEntities({ ...GOOD, circuits: [circuit(bad)] } as unknown as Installation);
      expect(watched, name).toEqual(expect.arrayContaining(["sensor.mix_setpoint", "sensor.mix_return"]));
      expect(watched.every((id) => typeof id === "string" && id.trim().length > 0), name).toBe(true);
    }
  });

  it("hold no id for a hot-water control that an older answer leaves out, and none for signals that are an empty mapping", () => {
    expect(watchedEntities({ ...GOOD, hot_water_controls: undefined } as unknown as Installation)).not.toContain("number.dhw");
    expect(watchedEntities({ ...GOOD, signals: {} })).not.toContain("sensor.flow");
  });
});

describe("the hot water over the day (I14.20)", () => {
  const history = {
    "sensor.tank": [{ t: 0, state: "50.5", attributes: {} }],
    "sensor.tank_setpoint": [{ t: 0, state: "55", attributes: {} }],
    "water_heater.boiler": [{ t: 0, state: "eco", attributes: { temperature: 52 } }],
  };

  it("is the temperature and the boiler's confirmed setpoint", () => {
    const signals = { ...INSTALLATION.signals, dhw_temperature: "sensor.tank", dhw_setpoint: "sensor.tank_setpoint" };
    expect(hotWaterSeries({ ...INSTALLATION, signals }, history)).toEqual({
      temperature: [[0, 50.5]],
      setpoint: [[0, 55]],
    });
  });

  it("takes a water heater's own target where no setpoint is picked, and nothing without either", () => {
    const heater = { ...INSTALLATION, hot_water_controls: { dhw_setpoint_control: "water_heater.boiler" } };
    expect(hotWaterSeries(heater, history)).toEqual({ temperature: [], setpoint: [[0, 52]] });
    const climate = { ...INSTALLATION, hot_water_controls: { dhw_setpoint_control: "climate.dhw" } };
    const climates = { "climate.dhw": [{ t: 0, state: "auto", attributes: { temperature: 54 } }] };
    expect(hotWaterSeries(climate, climates)).toEqual({ temperature: [], setpoint: [[0, 54]] });
    const number = { ...INSTALLATION, hot_water_controls: { dhw_setpoint_control: "number.dhw" } };
    expect(hotWaterSeries(number, history)).toEqual({ temperature: [], setpoint: [] });
  });
});

describe("the boiler's states, lane by lane (I14.16, N29)", () => {
  const from = 0;
  const to = 10 * HOUR_MS;
  const samples = (...points: [hour: number, state: string][]) =>
    points.map(([hour, state]) => ({ t: hour * HOUR_MS, state, attributes: {} }));
  const full: Installation = {
    ...INSTALLATION,
    heat_demand: "input_boolean.vt_boiler",
    signals: {
      ...INSTALLATION.signals, ch_active: "binary_sensor.ch", dhw_active: "binary_sensor.dhw",
    },
    entities: { ...INSTALLATION.entities, boiler_called: "binary_sensor.called" },
  };
  const history = {
    "input_boolean.vt_boiler": samples([0, "on"], [6, "off"]),
    "binary_sensor.flame": samples([1, "on"], [2, "off"], [3, "on"], [4, "off"]),
    "binary_sensor.ch": samples([1, "on"], [2, "off"]),
    "binary_sensor.dhw": samples([3, "on"], [4, "off"]),
    "binary_sensor.called": samples([0, "off"]),
  };

  it("are demand, flame, heating and hot water in that order, with when each was on", () => {
    const lanes = stateLanes(full, history, from, to, 3.5 * HOUR_MS);
    expect(lanes.map((l) => l.key)).toEqual(["demand", "flame", "ch", "dhw"]);
    expect(lanes[0].stretches).toEqual([[0, 6 * HOUR_MS]]); // the helper, not the plugin's call
    expect(lanes[1].stretches).toEqual([[HOUR_MS, 2 * HOUR_MS], [3 * HOUR_MS, 4 * HOUR_MS]]);
    expect(lanes.map((l) => l.on)).toEqual([true, true, false, true]);
  });

  it("show only what is picked, the plugin's heat call where no helper is", () => {
    const bare = { ...full, heat_demand: null, signals: { flame: "binary_sensor.flame" } };
    const lanes = stateLanes(bare, history, from, to, to);
    expect(lanes.map((l) => l.key)).toEqual(["demand", "flame"]);
    expect(lanes[0].stretches).toEqual([]); // the plugin's call: off all day
    const none = { ...bare, entities: {}, signals: {} };
    expect(stateLanes(none, history, from, to, to)).toEqual([]);
  });

  it("know nothing before the first record or while unknown", () => {
    const lanes = stateLanes(full, { "binary_sensor.flame": samples([5, "unavailable"]) }, from, to, 2 * HOUR_MS);
    expect(lanes.find((l) => l.key === "flame")?.on).toBeNull();
    expect(lanes.find((l) => l.key === "demand")?.stretches).toEqual([]);
  });
});

const HISTORY = parseHistory({
  "sensor.flow": [
    { s: "45.0", lu: 3600 },
    { s: "40.0", lu: 1800 }, // out of order: sorted
    { s: "unavailable", lu: 5400 },
  ],
  "sensor.state": [
    { s: "heating", a: { target: 44, curve_outdoor: 3 }, lu: 1000 },
    { s: "idle", lu: 2000 }, // its attributes carried forward
  ],
});

describe("the history", () => {
  it("is in time order, in milliseconds, with the attributes in force", () => {
    expect(HISTORY["sensor.flow"].map((s) => [s.t, s.state])).toEqual([
      [1800000, "40.0"], [3600000, "45.0"], [5400000, "unavailable"],
    ]);
    expect(HISTORY["sensor.state"][1].attributes).toEqual({ target: 44, curve_outdoor: 3 });
  });

  it("finds the state at any moment", () => {
    const flow = HISTORY["sensor.flow"];
    expect(sampleAt(flow, 1799999)).toBeUndefined();
    expect(sampleAt(flow, 1800000)?.state).toBe("40.0");
    expect(sampleAt(flow, 3599999)?.state).toBe("40.0");
    expect(sampleAt(flow, 9e9)?.state).toBe("unavailable");
    expect(sampleAt([], 1)).toBeUndefined();
    expect(sampleAt(undefined, 1)).toBeUndefined();
  });

  it("gives every recorded entity as it stood, every other one as it is now", () => {
    const now: Record<string, HassEntity> = {
      "sensor.flow": { entity_id: "sensor.flow", state: "50", attributes: { unit: "°C" }, last_changed: "", last_updated: "" },
      "sensor.other": { entity_id: "sensor.other", state: "1", attributes: {}, last_changed: "", last_updated: "" },
    };
    const then = statesAt(HISTORY, 2500000, now);
    expect(then["sensor.flow"].state).toBe("40.0");
    expect(then["sensor.state"]).toMatchObject({ state: "idle", attributes: { target: 44 } });
    expect(then["sensor.other"].state).toBe("1");
    const none = statesAt({ "sensor.flow": [] }, 2500000, now);
    expect(none["sensor.flow"].state).toBe("50"); // the recorder has nothing of it: as it is now
    const before = statesAt(HISTORY, 0, now);
    expect(before["sensor.flow"]).toMatchObject({ state: "unknown", attributes: { unit: "°C" } });
    expect(before["sensor.state"]).toMatchObject({ state: "unknown", attributes: {} });
  });
});

describe("the history kept current from the browser's states", () => {
  const live = (entity_id: string, state: string, at: number | null, attributes: Record<string, unknown> = {}): HassEntity => ({
    entity_id, state, attributes, last_changed: "", last_updated: at == null ? "" : new Date(at).toISOString(),
  });
  const ENTITIES = ["sensor.flow", "sensor.state", "sensor.new"];

  it("appends a state updated after an entity's last sample, with its attributes", () => {
    const states = {
      "sensor.flow": live("sensor.flow", "48.5", 6000000),
      "sensor.state": live("sensor.state", "heating", 7000000, { target: 46 }),
    };
    const next = advanceHistory(HISTORY, states, ENTITIES, 0);
    expect(next["sensor.flow"].map((s) => [s.t, s.state])).toEqual([
      [1800000, "40.0"], [3600000, "45.0"], [5400000, "unavailable"], [6000000, "48.5"],
    ]);
    expect(next["sensor.state"].at(-1)).toEqual({ t: 7000000, state: "heating", attributes: { target: 46 } });
    expect(HISTORY["sensor.flow"]).toHaveLength(3); // the history it was given is left as it was
  });

  it("appends nothing already recorded, nothing without a time, nothing not followed", () => {
    const states = {
      "sensor.flow": live("sensor.flow", "unavailable", 5400000), // the last sample itself
      "sensor.state": live("sensor.state", "idle", null),
      "sensor.other": live("sensor.other", "1", 9000000),
    };
    expect(advanceHistory(HISTORY, states, ENTITIES, 0)).toBe(HISTORY);
  });

  it("starts an entity the recorder had nothing of", () => {
    const next = advanceHistory(HISTORY, { "sensor.new": live("sensor.new", "on", 6000000) }, ENTITIES, 0);
    expect(next["sensor.new"]).toEqual([{ t: 6000000, state: "on", attributes: {} }]);
  });

  it("drops what left the window, but the last state before it: the state at its start", () => {
    const next = advanceHistory(HISTORY, {}, ENTITIES, 4000000);
    expect(next["sensor.flow"].map((s) => s.t)).toEqual([3600000, 5400000]);
    expect(next["sensor.state"].map((s) => s.t)).toEqual([2000000]);
    expect(sampleAt(next["sensor.flow"], 4000000)?.state).toBe("45.0"); // as before the trim
    // A sample exactly at the window's start is that state: the one before it goes.
    expect(advanceHistory(HISTORY, {}, ENTITIES, 3600000)["sensor.flow"].map((s) => s.t)).toEqual([3600000, 5400000]);
    // Nothing older than the window: the same history back.
    expect(advanceHistory(HISTORY, {}, ENTITIES, 1000)).toBe(HISTORY);
  });

  it("appends and trims in one step, as the day moves on", () => {
    const states = { "sensor.flow": live("sensor.flow", "50.0", 9000000) };
    const next = advanceHistory(HISTORY, states, ENTITIES, 6000000);
    expect(next["sensor.flow"].map((s) => [s.t, s.state])).toEqual([[5400000, "unavailable"], [9000000, "50.0"]]);
  });
});

describe("the chart's series", () => {
  it("reads numbers from the state or an attribute, the unknown as gaps", () => {
    expect(numbers(HISTORY["sensor.flow"])).toEqual([[1800000, 40], [3600000, 45], [5400000, null]]);
    expect(known(numbers(HISTORY["sensor.flow"]))).toBe(true);
    expect(known([[1, null]])).toBe(false);
    expect(numbers(HISTORY["sensor.state"], "target")).toEqual([[1000000, 44], [2000000, 44]]);
    expect(numbers(undefined)).toEqual([]);
  });

  // I15.2: the recorder keeps the control setpoint sensor's state — the setpoint the boiler
  // confirmed — but not its `requested` attribute, which changes with every write: the hours
  // before the page opened read the state; the states the open page hears, the attribute.
  it("reads the water asked for from the recorded confirmed setpoint, then from the live states", () => {
    const recorded = parseHistory({
      "sensor.setpoint": [
        { s: "unknown", a: { unit_of_measurement: "°C" }, lu: 1000 }, // control off
        { s: "44.0", lu: 2000 },
        { s: "45.5", lu: 3000 },
      ],
    })["sensor.setpoint"];
    expect(requestedWater(recorded)).toEqual([[1000000, null], [2000000, 44], [3000000, 45.5]]);
    // The page open: each new state Home Assistant sends carries `requested`, which leads the
    // confirmation; one with none asked is a gap, whatever the state.
    const live = (state: string, t: number, requested: number | null): HassEntity => ({
      entity_id: "sensor.setpoint", state, last_changed: "", last_updated: new Date(t).toISOString(),
      attributes: { unit_of_measurement: "°C", requested, read_back: 45.5 },
    });
    let history = advanceHistory({ "sensor.setpoint": recorded }, { "sensor.setpoint": live("45.5", 4000000, 47) }, ["sensor.setpoint"], 0);
    history = advanceHistory(history, { "sensor.setpoint": live("45.5", 5000000, null) }, ["sensor.setpoint"], 0);
    expect(requestedWater(history["sensor.setpoint"]).slice(-3)).toEqual([[3000000, 45.5], [4000000, 47], [5000000, null]]);
    // In Home Assistant's °F: the state in its own unit.
    const fahrenheit = parseHistory({ s: [{ s: "113.0", a: { unit_of_measurement: "°F" }, lu: 1 }] }).s;
    expect(requestedWater(fahrenheit)[0][1]).toBeCloseTo(45);
    expect(requestedWater(undefined)).toEqual([]);
  });

  it("reads a series' value at a moment", () => {
    const series: [number, number][] = [[10, 1], [20, 2]];
    expect(valueAt(series, 5)).toBeNull();
    expect(valueAt(series, 15)).toBe(1);
    expect(valueAt(series, 99)).toBe(2);
    expect(valueAt([[10, 1], [20, null]], 25)).toBeNull();
  });

  it("finds the stretches while the burner is on, cut to the window", () => {
    const flame = parseHistory({
      f: [{ s: "on", lu: 0 }, { s: "off", lu: 10 }, { s: "on", lu: 20 }, { s: "off", lu: 30 }, { s: "on", lu: 40 }],
    }).f;
    expect(stretches(flame, 5000, 50000, (s) => s === "on")).toEqual([
      [5000, 10000], [20000, 30000], [40000, 50000],
    ]);
    expect(stretches(flame, 12000, 18000, (s) => s === "on")).toEqual([]);
    expect(stretches(undefined, 0, 1, () => true)).toEqual([]);
  });

  it("draws steps, each value holding until the next", () => {
    const path = stepPath([[0, 40], [50, 50]], 0, 100, 40, 60, 100, 20);
    expect(path).toBe("M0.0 20.0L50.0 20.0L50.0 10.0L100.0 10.0");
    expect(stepPath([[-50, 40], [-10, 50]], 0, 100, 40, 60, 100, 20)).toBe("M0.0 10.0L100.0 10.0");
    expect(stepPath([], 0, 100, 40, 60, 100, 20)).toBe("");
    // an unknown value breaks the line: no water drawn while nothing is asked
    expect(stepPath([[0, 40], [30, null], [60, 50]], 0, 100, 40, 60, 100, 20)).toBe(
      "M0.0 20.0L30.0 20.0M60.0 10.0L100.0 10.0",
    );
  });

  it("chooses a range in whole tens around the values", () => {
    expect(rangeOf([[[0, 33], [1, 47]], [[0, 29]]])).toEqual([20, 50]);
    expect(rangeOf([[[0, 41], [1, 42]]])).toEqual([30, 50]);
    expect(rangeOf([])).toEqual([20, 60]);
    expect(rangeOf([[[0, null], [1, 45]]])).toEqual([40, 60]);
  });
});

describe("the time axis", () => {
  it("puts ticks on whole hours", () => {
    const from = Date.UTC(2026, 10, 18, 13, 30);
    const ticks = hourTicks(from, from + 24 * HOUR_MS, 4, "en-GB");
    expect(ticks).toHaveLength(6);
    expect(ticks.every((t) => new Date(t.t).getUTCMinutes() === 0)).toBe(true);
  });
  it("writes the clock in the user's language", () => {
    expect(clock(Date.UTC(2026, 0, 1, 6, 5), "pl")).toMatch(/^\d{2}:05$/);
    expect(clock(Date.UTC(2026, 0, 1, 6, 5), "xx-not-a-language-%%")).toMatch(/^\d{2}:05$/);
  });
});

describe("the time axis of a range (I18.3)", () => {
  const day = (iso: string) => Date.parse(iso);

  it("keeps the hours of the last 24 h within a day and a half", () => {
    const from = Date.UTC(2026, 10, 18, 13, 30);
    const to = from + 24 * HOUR_MS;
    expect(axisTicks(from, to, false, "en-GB", "UTC")).toEqual(hourTicks(from, to, 4, "en-GB", "UTC"));
    expect(axisTicks(from, to, true, "en-GB", "UTC")).toEqual(hourTicks(from, to, 8, "en-GB", "UTC"));
  });

  it("puts no hour at the very ends of a day from midnight to midnight", () => {
    const from = day("2026-12-04T00:00:00Z");
    const ticks = axisTicks(from, from + 24 * HOUR_MS, false, "en-GB", "UTC");
    expect(ticks.map((tick) => tick.label)).toEqual(["04:00", "08:00", "12:00", "16:00", "20:00"]);
  });

  it("puts each midnight over more, none at the window's very end", () => {
    const from = day("2026-11-29T00:00:00Z");
    const to = day("2026-12-05T00:00:00Z"); // six whole days, in the past
    const ticks = axisTicks(from, to, false, "en-GB", "UTC");
    expect(ticks.map((tick) => new Date(tick.t).toISOString().slice(0, 10))).toEqual([
      "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04",
    ]);
    expect(ticks[0].label).toBe("Mon 30");
    // On a phone, every other one past 4 days.
    expect(axisTicks(from, to, true, "en-GB", "UTC").map((tick) => tick.label)).toEqual(["Mon 30", "Wed 2", "Fri 4"]);
  });

  it("follows the zone's midnights", () => {
    const ticks = axisTicks(day("2026-12-01T00:00:00Z"), day("2026-12-04T12:00:00Z"), false, "en-GB", "Europe/Warsaw");
    expect(ticks.map((tick) => tick.t)).toEqual([
      day("2026-12-01T23:00:00Z"), day("2026-12-02T23:00:00Z"), day("2026-12-03T23:00:00Z"),
    ]);
  });

  it("names a moment with its day where the window is not the day up to now", () => {
    const t = day("2026-12-03T14:05:00Z");
    const now = day("2026-12-05T10:00:00Z");
    expect(momentLabel(t, { from: now - 24 * HOUR_MS, to: now, live: true }, "en-GB", "UTC")).toBe("14:05");
    expect(momentLabel(t, { from: now - 7 * 24 * HOUR_MS, to: now, live: true }, "en-GB", "UTC")).toBe("Thu 3 14:05");
    const yesterday = { from: day("2026-12-04T00:00:00Z"), to: day("2026-12-05T00:00:00Z"), live: false };
    expect(momentLabel(day("2026-12-04T09:30:00Z"), yesterday, "en-GB", "UTC")).toBe("Fri 4 09:30");
  });
});


describe("a day's label in the starts by hour", () => {
  const sunday = Date.UTC(2026, 10, 29, 12); // Sunday 29 November 2026
  it("names the weekday and the day where there is room", () => {
    expect(dayLabel(sunday, "pl", "UTC")).toBe("niedz., 29");
  });

  it('is short on a narrow screen, never longer than six characters ("29.11." in German; U4: never cut)', () => {
    expect(shortDayLabel(sunday, "pl", "UTC")).toBe("29.11");
    expect(shortDayLabel(sunday, "en", "UTC")).toBe("11/29");
    for (const language of ["en", "pl", "de", "fr"]) expect(shortDayLabel(sunday, language, "UTC").length).toBeLessThanOrEqual(6);
  });
});
