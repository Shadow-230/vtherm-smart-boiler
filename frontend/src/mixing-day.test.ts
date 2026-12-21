// @vitest-environment happy-dom
// I29 (docs/en/development/plans/plan-i29-mixing-views.md): a circuit behind a mixing valve the plugin
// runs, shown on every view — its own chart and its valve's lane on the last 24 h (I29.3), a tile
// on the Overview and its water and curve in Boiler now (I29.4), its sensor among the signals
// (I29.6). Wrong, missing and mixed-up input (CLAUDE.md, the input boundary): readings that are no
// temperature, an unknown state, an entity not named or with no history, °F; an installation
// without a mixing valve looks exactly as before.
import { afterEach, describe, expect, it } from "vitest";
import { circuitsNow } from "./dashboard-widgets";
import { liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { mixingSignals, mixingValues, settingWords, mixingSettings } from "./mixing";
import { HOUR_MS, mixingDays, mixingLane, watchedEntities, type History, type Sample } from "./timeline";
import { SmartBoilerTimeline } from "./timeline-card";
import type { CircuitInfo, HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const FROM = Date.UTC(2026, 11, 10, 10, 0);
const TO = FROM + 24 * HOUR_MS;
const MIN = 60000;

const RADIATORS: CircuitInfo = {
  id: "radiators", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: 70, needed: null,
  zones: [{ entity_id: "climate.living", emitter: "radiator" }],
};
const FLOOR: CircuitInfo = {
  id: "floor", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null,
  zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
  mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "target",
  mixing_sensor: "sensor.floor_mixed", mixing_setpoint: "sensor.mixed_water_setpoint_circuit_2",
};
/** As an older plugin answers: no entities named. */
const FLOOR_OLD: CircuitInfo = { ...FLOOR, mixing_sensor: undefined, mixing_setpoint: undefined };

const installation = (circuits: CircuitInfo[]): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits,
    signals: { flow: "sensor.flow", flame: "binary_sensor.flame", outdoor: "sensor.outdoor" },
    weather: null,
    entities: { control_state: "sensor.control_state", demand_count: "sensor.calling" },
    curve: { slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70, circuit_max: 70, boiler_max: 80, advanced: false },
    short_burn_min: 10,
  }) as unknown as Installation;

const s = (t: number, state: string, attributes: Record<string, unknown> = { unit_of_measurement: "°C" }): Sample => ({
  t,
  state,
  attributes,
});
const own = (t: number, state: string, drive: unknown, safety: unknown = null): Sample =>
  s(t, state, { unit_of_measurement: "°C", drive_state: drive, safety });

const HISTORY: History = {
  "sensor.flow": [s(FROM - MIN, "40")],
  "sensor.floor_mixed": [
    s(FROM - 10 * MIN, "28"),
    s(FROM + 60 * MIN, "29.5"),
    s(FROM + 2 * HOUR_MS, "unavailable"),
    s(FROM + 3 * HOUR_MS, "NaN"),
    s(FROM + 4 * HOUR_MS, "30"),
  ],
  "sensor.mixed_water_setpoint_circuit_2": [
    own(FROM - HOUR_MS, "29.6", "regulating"),
    own(FROM + 2 * HOUR_MS, "29.6", "safety", "sensor_lost"),
    own(FROM + 3 * HOUR_MS, "unknown", "off"),
    own(FROM + 5 * HOUR_MS, "30.1", "regulating"),
    own(FROM + 6 * HOUR_MS, "30.1", "bogus"),
  ],
};

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id, state, attributes, last_changed: "", last_updated: "",
});

afterEach(() => {
  document.body.innerHTML = "";
  followUnit({ config: { unit_system: { temperature: "°C" } } });
});

describe("the mixing circuit's day (I29.3)", () => {
  it("reads both entities' history only for a mixing circuit that names them", () => {
    expect(watchedEntities(installation([RADIATORS, FLOOR]))).toEqual(
      expect.arrayContaining(["sensor.floor_mixed", "sensor.mixed_water_setpoint_circuit_2"]),
    );
    const plain = watchedEntities(installation([RADIATORS]));
    expect(watchedEntities(installation([RADIATORS, FLOOR_OLD]))).toEqual(plain);
    const blank = { ...FLOOR, mixing_sensor: "", mixing_setpoint: null };
    expect(watchedEntities(installation([RADIATORS, blank]))).toEqual(plain);
  });

  it("draws its mixed water and setpoint, a gap where a reading is no temperature", () => {
    const [day] = mixingDays(installation([RADIATORS, FLOOR]), HISTORY, FROM, TO, FROM + 30 * MIN);
    expect(day.id).toBe("floor");
    expect(day.colour).toBe(0);
    expect(day.mixed.map(([, v]) => v)).toEqual([28, 29.5, null, null, 30]);
    expect(day.setpoint.map(([, v]) => v)).toEqual([29.6, 29.6, null, 30.1, 30.1]);
    expect(day.state).toBe("regulating");
  });

  it("finds the stretches the valve was driven and closed for safety; a state it does not know is none", () => {
    const at = FROM + 6.5 * HOUR_MS;
    const [day] = mixingDays(installation([FLOOR]), HISTORY, FROM, TO, at);
    expect(day.driven).toEqual([
      [FROM, FROM + 2 * HOUR_MS],
      [FROM + 5 * HOUR_MS, FROM + 6 * HOUR_MS],
    ]);
    expect(day.safety).toEqual([[FROM + 2 * HOUR_MS, FROM + 3 * HOUR_MS]]);
    expect(day.state).toBeNull(); // "bogus"
    const lane = mixingLane(day);
    expect(lane.key).toBe("mixing");
    expect(lane.on).toBeNull();
    expect(lane.circuit?.safety).toEqual(day.safety);
  });

  it("is empty where the entities have no history yet, or none is named", () => {
    const [fresh] = mixingDays(installation([FLOOR]), {}, FROM, TO, TO);
    expect(fresh).toMatchObject({ mixed: [], setpoint: [], driven: [], safety: [], state: null });
    const [old] = mixingDays(installation([FLOOR_OLD]), HISTORY, FROM, TO, TO);
    expect(old).toMatchObject({ mixed: [], setpoint: [], driven: [], safety: [], state: null });
    expect(mixingDays(installation([RADIATORS]), HISTORY, FROM, TO, TO)).toEqual([]);
  });

  it("reads a sensor in °F as °C", () => {
    const f: History = { "sensor.floor_mixed": [s(FROM, "86", { unit_of_measurement: "°F" })] };
    const [day] = mixingDays(installation([FLOOR]), f, FROM - MIN, TO, TO);
    expect(day.mixed[0][1]).toBeCloseTo(30);
  });
});

const hass = (): HomeAssistant =>
  ({
    language: "en",
    locale: { language: "en", time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states: {},
  }) as unknown as HomeAssistant;

async function chart(circuits: CircuitInfo[], at: number | null = null): Promise<SmartBoilerTimeline> {
  const card = new SmartBoilerTimeline();
  Object.assign(card, {
    hass: hass(), installation: installation(circuits), history: HISTORY, from: FROM, to: TO, at,
    status: "ready", live: true, plotWidth: 290,
  });
  document.body.append(card);
  await card.updateComplete;
  return card;
}

describe("the last 24 h with a mixing circuit (I29.3)", () => {
  const root = (card: SmartBoilerTimeline) => card.shadowRoot as ShadowRoot;

  it("draws the circuit's own chart under the boiler's water, and its valve's lane", async () => {
    const card = await chart([RADIATORS, FLOOR], FROM + 30 * MIN);
    const charts = [...root(card).querySelectorAll<HTMLElement>("[data-chart]")].map((e) => e.dataset.chart);
    expect(charts).toEqual(["water", "circuit", "work"]);
    const block = root(card).querySelector('[data-chart="circuit"][data-circuit="floor"]') as HTMLElement;
    expect(block.querySelector(".key.title")?.textContent).toBe("Floor");
    const keys = [...block.querySelectorAll<HTMLElement>("[data-series]")].map((e) => e.dataset.series);
    expect(keys).toEqual(["mixed:floor", "mixed-setpoint:floor"]);
    const values = [...block.querySelectorAll(".entry .value")].map((e) => e.textContent);
    expect(values).toEqual(["28.0 °C", "29.6 °C"]);
    expect(block.querySelectorAll("rect.safety")).toHaveLength(1);
    expect(block.querySelector(".line.mixed.c0")).not.toBeNull();
    expect(block.querySelector(".line.dashed.c0")).not.toBeNull();
    const lane = root(card).querySelector('[data-lane="mixing:floor"]') as HTMLElement;
    expect(lane.textContent?.replace(/\s+/g, " ")).toContain("Floor: valve");
    expect(lane.textContent).toContain("regulating");
    expect(lane.querySelectorAll(".burn.safety")).toHaveLength(1);
  });

  it("hides each of its lines alone", async () => {
    const card = await chart([RADIATORS, FLOOR]);
    const button = root(card).querySelector<HTMLButtonElement>('[data-series="mixed:floor"]') as HTMLButtonElement;
    button.click();
    await card.updateComplete;
    expect(button.getAttribute("aria-pressed")).toBe("false");
    expect(root(card).querySelector('[data-line="mixed:floor"]')).toBeNull();
    expect(root(card).querySelector('[data-line="mixed-setpoint:floor"]')).not.toBeNull();
  });

  it("draws nothing of it for an installation without one, or an older plugin's answer", async () => {
    for (const circuits of [[RADIATORS], [RADIATORS, FLOOR_OLD]]) {
      const card = await chart(circuits);
      expect(root(card).querySelector('[data-chart="circuit"]')).toBeNull();
      expect(root(card).querySelector('[data-lane^="mixing"]')).toBeNull();
      document.body.innerHTML = "";
    }
  });
});

function inputs(states: HassEntity[], circuits: CircuitInfo[], language = "en"): LiveInputs {
  return {
    installation: installation(circuits),
    states: Object.fromEntries(states.map((e) => [e.entity_id, e])),
    language,
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
    reasonText: () => "",
  };
}

const told = (item: Record<string, unknown>) => entity("sensor.control_state", "heating", { mixing_circuits: [item] });
const NOW = { circuit: "floor", drive: "target", target: 31, mixed_water: 30.2, command: 31, state: "held", safety: null };

describe("the Overview's tile and Boiler now (I29.4)", () => {
  const sensors = [
    entity("sensor.floor_mixed", "29.1", { unit_of_measurement: "°C" }),
    entity("sensor.mixed_water_setpoint_circuit_2", "29.6", { unit_of_measurement: "°C", drive_state: "regulating" }),
  ];

  it("a tile with its mixed water, its setpoint and its valve's state, from its sensors", () => {
    const tiles = liveView(inputs([...sensors, told(NOW)], [RADIATORS, FLOOR])).tiles;
    expect(tiles.find((t) => t.key === "mixing:floor")).toMatchObject({
      label: "Floor — mixed water",
      value: "29.1 °C",
      detail: "setpoint 29.6 °C · regulating",
    });
  });

  it("from Control state where the plugin names no sensors", () => {
    const tiles = liveView(inputs([told(NOW)], [RADIATORS, FLOOR_OLD])).tiles;
    expect(tiles.find((t) => t.key === "mixing:floor")).toMatchObject({ value: "30.2 °C", detail: "setpoint 31.0 °C · held" });
  });

  it("says nothing wrong: readings that are no water, an unknown state, entities missing", () => {
    const wrong = [
      entity("sensor.floor_mixed", "unavailable"),
      entity("sensor.mixed_water_setpoint_circuit_2", "999", { unit_of_measurement: "°C", drive_state: 7 }),
    ];
    const tile = liveView(inputs(wrong, [FLOOR])).tiles.find((t) => t.key === "mixing:floor");
    expect(tile).toMatchObject({ value: "—", detail: "" });
    const none = liveView(inputs([], [FLOOR])).tiles.find((t) => t.key === "mixing:floor");
    expect(none).toMatchObject({ value: "—", detail: "" });
    expect(mixingValues(FLOOR, {}, null)).toEqual({ mixed: null, setpoint: null, state: null });
  });

  it("in °F where Home Assistant is", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const f = [
      entity("sensor.floor_mixed", "86", { unit_of_measurement: "°F" }),
      entity("sensor.mixed_water_setpoint_circuit_2", "87.8", { unit_of_measurement: "°F", drive_state: "regulating" }),
    ];
    const tile = liveView(inputs(f, [FLOOR])).tiles.find((t) => t.key === "mixing:floor");
    expect(tile).toMatchObject({ value: "86.0 °F", detail: "setpoint 87.8 °F · regulating" });
  });

  it("adds no tile and no curve words without a mixing valve", () => {
    const tiles = liveView(inputs([], [RADIATORS])).tiles;
    expect(tiles.some((t) => t.key.startsWith("mixing"))).toBe(false);
    const [straight] = circuitsNow(inputs([], [RADIATORS]));
    expect(straight).not.toHaveProperty("setting");
    expect(straight).not.toHaveProperty("figures");
  });

  it("Boiler now: its figures, its curve or fixed water, the straight circuit's main curve", () => {
    const [straight, floor] = circuitsNow(inputs([...sensors, told(NOW)], [RADIATORS, FLOOR]));
    expect(floor).toMatchObject({
      fed: "mixing valve · regulating",
      figures: [
        { key: "mixed", value: "29.1 °C" },
        { key: "setpoint", value: "29.6 °C" },
      ],
      setting: "its own curve: slope 0.50 · shift 0.0 °C · up to 45 °C",
    });
    expect(straight.setting).toBe("the main curve: slope 1.20 · shift 0.0 °C");
    const fixed = { ...FLOOR, mixing_target: "fixed" as const, mixing_temperature: 35 };
    expect(circuitsNow(inputs(sensors, [RADIATORS, fixed]))[1].setting).toBe("fixed water 35 °C · up to 45 °C");
    const pl = circuitsNow(inputs([...sensors, told(NOW)], [RADIATORS, FLOOR], "pl"));
    expect(pl[1].setting).toBe("własna krzywa: nachylenie 0,50 · przesunięcie 0,0 °C · do 45 °C");
    expect(pl[0].setting).toBe("krzywa główna: nachylenie 1,20 · przesunięcie 0,0 °C");
  });

  it("Boiler now: figures as dashes and no words for what is not known", () => {
    const [, floor] = circuitsNow(inputs([], [RADIATORS, { ...FLOOR, mixing_slope: Number.NaN }]));
    expect(floor.figures).toEqual([
      { key: "mixed", value: "—" },
      { key: "setpoint", value: "—" },
    ]);
    expect(floor.fed).toBe("mixing valve");
    expect(floor).not.toHaveProperty("setting");
    const t = (key: string, values?: Record<string, string>) => localize("en", key, values);
    expect(settingWords(null, "en", t)).toBeNull();
    expect(settingWords(mixingSettings({ ...FLOOR, max_flow: null }), "en", t)).toBe("its own curve: slope 0.50 · shift 0.0 °C");
  });
});

describe("the mixed water's sensor among the signals (I29.6)", () => {
  it("fine while the drive reads it, lost when the valve closed for it or it is unavailable", () => {
    const fine = mixingSignals([RADIATORS, FLOOR], told(NOW), {});
    expect(fine).toEqual([{ id: "floor", name: "Floor", entity: "sensor.floor_mixed", status: "ok" }]);
    const lost = mixingSignals([FLOOR], told({ ...NOW, mixed_water: null, state: "safety", safety: "sensor_lost" }), {});
    expect(lost[0].status).toBe("unavailable");
    const gone = mixingSignals([FLOOR], undefined, { "sensor.floor_mixed": entity("sensor.floor_mixed", "unavailable") });
    expect(gone[0].status).toBe("unavailable");
  });

  it("not known without a drive or a reading; none without a mixing circuit", () => {
    expect(mixingSignals([FLOOR], undefined, {})[0].status).toBe("unknown");
    expect(mixingSignals([FLOOR_OLD], told({ ...NOW, mixed_water: "warm" }), {})[0]).toMatchObject({ entity: null, status: "unknown" });
    expect(mixingSignals([RADIATORS], told(NOW), {})).toEqual([]);
  });
});
