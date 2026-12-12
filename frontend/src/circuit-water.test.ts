// @vitest-environment happy-dom
// I30 (the owner, 2026-12-11: every circuit has a supply and a return): a circuit's own supply and
// return on the last 24 h, in Boiler now and on the installation's drawing — a circuit fed straight
// from the boiler shares the boiler's. Wrong, missing and mixed-up input (CLAUDE.md, the input
// boundary): readings that are no temperature, °F, entities not named, an older plugin's answer.
import { afterEach, describe, expect, it } from "vitest";
import { circuitsNow } from "./dashboard-widgets";
import type { LiveInputs } from "./live";
import { localize } from "./localize";
import { schematicView } from "./schematic";
import { HOUR_MS, circuitDays, watchedEntities, type History, type Sample } from "./timeline";
import { SmartBoilerTimeline } from "./timeline-card";
import type { CircuitInfo, HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const FROM = Date.UTC(2026, 11, 11, 10, 0);
const TO = FROM + 24 * HOUR_MS;

const RADIATORS: CircuitInfo = {
  id: "radiators", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: 70, needed: null,
  zones: [{ entity_id: "climate.living", emitter: "radiator" }],
  supply_sensor: "sensor.flow", return_sensor: "sensor.return",
};
const FLOOR: CircuitInfo = {
  id: "floor", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null,
  zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
  mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "target",
  mixing_sensor: "sensor.floor_mixed", mixing_setpoint: "sensor.floor_setpoint",
  supply_sensor: "sensor.floor_mixed", return_sensor: "sensor.floor_return",
};
const GARAGE: CircuitInfo = {
  id: "garage", name: "Garage", control: "passive_fixed", fixed_temperature: 35, max_flow: 45, needed: null,
  zones: [{ entity_id: "climate.garage", emitter: "underfloor" }],
  supply_sensor: "sensor.garage_flow", return_sensor: "sensor.garage_return",
};
/** As an older plugin answers: none of I30's fields. */
const FLOOR_OLD: CircuitInfo = { ...FLOOR, supply_sensor: undefined, return_sensor: undefined };

const installation = (circuits: CircuitInfo[]): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits,
    signals: { flow: "sensor.flow", return: "sensor.return", flame: "binary_sensor.flame" },
    weather: null,
    entities: { control_state: "sensor.control_state", demand_count: "sensor.calling" },
    curve: { slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70, circuit_max: 70, boiler_max: 80, advanced: false },
    short_burn_min: 10,
  }) as unknown as Installation;

const s = (t: number, state: string, unit = "°C"): Sample => ({ t, state, attributes: { unit_of_measurement: unit } });

const HISTORY: History = {
  "sensor.flow": [s(FROM - 60000, "40")],
  "sensor.return": [s(FROM - 60000, "35")],
  "sensor.floor_mixed": [s(FROM - 60000, "29")],
  "sensor.floor_setpoint": [{ t: FROM - 60000, state: "29.6", attributes: { unit_of_measurement: "°C", drive_state: "regulating" } }],
  "sensor.floor_return": [s(FROM - 60000, "25.5"), s(FROM + HOUR_MS, "unavailable"), s(FROM + 2 * HOUR_MS, "nan"), s(FROM + 3 * HOUR_MS, "77", "°F")],
  "sensor.garage_flow": [s(FROM - 60000, "33")],
  "sensor.garage_return": [s(FROM - 60000, "28")],
};

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = { unit_of_measurement: "°C" }): HassEntity => ({
  entity_id, state, attributes, last_changed: "", last_updated: "",
});

afterEach(() => {
  document.body.innerHTML = "";
  followUnit({ config: { unit_system: { temperature: "°C" } } });
});

describe("every circuit's own water on the last 24 h (I30)", () => {
  it("reads a circuit's own supply and return, never a straight circuit's again", () => {
    const watched = watchedEntities(installation([RADIATORS, FLOOR, GARAGE]));
    expect(watched).toEqual(
      expect.arrayContaining(["sensor.floor_return", "sensor.garage_flow", "sensor.garage_return"]),
    );
    expect(watched.filter((id) => id === "sensor.flow")).toHaveLength(1);
  });

  it("gives every circuit with water of its own a day; the mixing valve first in its colour", () => {
    const days = circuitDays(installation([RADIATORS, GARAGE, FLOOR]), HISTORY, FROM, TO, TO);
    expect(days.map((d) => [d.id, d.colour])).toEqual([["garage", 1], ["floor", 0]]);
    const floor = days[1];
    expect(floor.mixing?.id).toBe("floor");
    expect(floor.ret.map(([, v]) => v)).toEqual([25.5, null, null, 25]); // 77 °F read as 25 °C
    expect(days[0].supply.map(([, v]) => v)).toEqual([33]);
  });

  it("leaves out a circuit with nothing of its own named, and reads an older plugin's floor", () => {
    const bare: CircuitInfo = { ...GARAGE, supply_sensor: null, return_sensor: "" };
    expect(circuitDays(installation([RADIATORS, bare]), HISTORY, FROM, TO, TO)).toEqual([]);
    const [old] = circuitDays(installation([FLOOR_OLD]), HISTORY, FROM, TO, TO);
    expect([old.supplyNamed, old.returnNamed, old.supply.length]).toEqual([true, false, 1]);
  });
});

const hass = (): HomeAssistant =>
  ({
    language: "en",
    locale: { language: "en", time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states: {},
  }) as unknown as HomeAssistant;

async function chart(circuits: CircuitInfo[]): Promise<SmartBoilerTimeline> {
  const card = new SmartBoilerTimeline();
  Object.assign(card, {
    hass: hass(), installation: installation(circuits), history: HISTORY, from: FROM, to: TO, at: FROM + 30 * 60000,
    status: "ready", live: true, plotWidth: 290,
  });
  document.body.append(card);
  await card.updateComplete;
  return card;
}

describe("the circuits' charts (I30)", () => {
  it("draws each circuit's supply and return, its return in the return's colour", async () => {
    const card = await chart([RADIATORS, FLOOR, GARAGE]);
    const root = card.shadowRoot as ShadowRoot;
    const blocks = [...root.querySelectorAll<HTMLElement>('[data-chart="circuit"]')].map((e) => e.dataset.circuit);
    expect(blocks).toEqual(["floor", "garage"]);
    const keys = (id: string) =>
      [...root.querySelectorAll<HTMLElement>(`[data-circuit="${id}"] [data-series]`)].map((e) => e.dataset.series);
    expect(keys("floor")).toEqual(["mixed:floor", "circuit-return:floor", "mixed-setpoint:floor"]);
    expect(keys("garage")).toEqual(["supply:garage", "circuit-return:garage"]);
    const garage = root.querySelector('[data-circuit="garage"]') as HTMLElement;
    expect([...garage.querySelectorAll(".entry .value")].map((e) => e.textContent)).toEqual(["33.0 °C", "28.0 °C"]);
    expect(garage.querySelector(".line.circuit-return")).not.toBeNull();
    expect(garage.querySelector(".line.supply.c1")).not.toBeNull();
    expect(root.querySelector('[data-lane="mixing:garage"]')).toBeNull(); // no valve of the plugin's
  });

  it("draws no chart for a circuit fed straight from the boiler", async () => {
    const card = await chart([RADIATORS]);
    expect((card.shadowRoot as ShadowRoot).querySelector('[data-chart="circuit"]')).toBeNull();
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

const NOW = [
  entity("sensor.flow", "40.6"),
  entity("sensor.return", "34.2"),
  entity("sensor.floor_mixed", "29.1"),
  entity("sensor.floor_return", "25.4"),
  entity("sensor.floor_setpoint", "29.6", { unit_of_measurement: "°C", drive_state: "regulating" }),
  entity("sensor.garage_flow", "33.0"),
  entity("sensor.garage_return", "unavailable", {}),
];

describe("Boiler now: every circuit's supply and return (I30)", () => {
  it("names each circuit's own water; a straight one without its own none — the boiler's, in the water group", () => {
    const [radiators, floor, garage] = circuitsNow(inputs(NOW, [RADIATORS, FLOOR, GARAGE]));
    expect(radiators).not.toHaveProperty("figures"); // the owner, 2026-12-11: no duplicates
    expect(radiators.setting).toBe("the main curve: slope 1.20 · shift 0.0 °C");
    expect(floor.figures).toEqual([
      { key: "mixed", value: "29.1 °C" },
      { key: "return", value: "25.4 °C" },
      { key: "setpoint", value: "29.6 °C" },
    ]);
    expect(garage.figures).toEqual([
      { key: "supply", value: "33.0 °C" },
      { key: "return", value: "—" }, // its sensor unavailable
    ]);
  });

  it("adds nothing to the only circuit fed straight from the boiler: the water group shows it", () => {
    const [only] = circuitsNow(inputs(NOW, [RADIATORS]));
    expect(only).not.toHaveProperty("figures");
  });

  it("in °F where Home Assistant is, and nothing of I30 from an older plugin", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const f = [entity("sensor.garage_flow", "91.4", { unit_of_measurement: "°F" }), entity("sensor.garage_return", "28.0")];
    const [, garage] = circuitsNow(inputs(f, [RADIATORS, GARAGE]));
    expect(garage.figures).toEqual([
      { key: "supply", value: "91.4 °F" },
      { key: "return", value: "82.4 °F" },
    ]);
    followUnit({ config: { unit_system: { temperature: "°C" } } });
    const [, floor] = circuitsNow(inputs(NOW, [{ ...RADIATORS, supply_sensor: undefined, return_sensor: undefined }, FLOOR_OLD]));
    expect(floor.figures?.map((f) => f.key)).toEqual(["mixed", "setpoint"]);
  });
});

describe("the drawing: a circuit's own supply and return (I30)", () => {
  const values = (circuits: CircuitInfo[], states = NOW) =>
    schematicView(inputs(states, circuits)).labels.filter((l) => l.kind === "value").map((l) => [l.y, l.text]);

  it("its return right of its return pipe, its supply at its valve where the plugin does not run it", () => {
    const shown = values([RADIATORS, GARAGE]);
    expect(shown).toEqual(expect.arrayContaining([[448, "—"]])); // its return sensor unavailable
    expect(shown).toEqual(expect.arrayContaining([[205, "33.0 °C"]]));
    const named = values([RADIATORS, FLOOR]);
    expect(named).toEqual(expect.arrayContaining([[448, "25.4 °C"]]));
  });

  it("nothing for a straight circuit, nothing without a sensor, nothing with four circuits", () => {
    expect(values([RADIATORS]).some(([y]) => y === 448)).toBe(false);
    const bare = { ...GARAGE, supply_sensor: null, return_sensor: null };
    expect(values([RADIATORS, bare]).some(([y]) => y === 448 || y === 205)).toBe(false);
    const many = [RADIATORS, GARAGE, { ...GARAGE, id: "g2" }, { ...GARAGE, id: "g3" }];
    expect(values(many).some(([y]) => y === 448)).toBe(false);
  });
});

describe("the narrow card's list: a circuit's own supply and return (I30)", () => {
  it("names them in words for a circuit with its own, none for a straight one", () => {
    const circuits = schematicView(inputs(NOW, [RADIATORS, GARAGE])).circuits;
    expect(circuits.find((c) => c.id === "radiators")).not.toHaveProperty("water");
    expect(circuits.find((c) => c.id === "garage")?.water).toBe("flow 33.0 °C · return —");
    const pl = schematicView(inputs(NOW, [RADIATORS, GARAGE], "pl")).circuits;
    expect(pl.find((c) => c.id === "garage")?.water).toBe("zasilanie 33,0 °C · powrót —");
  });
});

describe("a circuit fed straight from the boiler with sensors of its own (I30: a buffer)", () => {
  const BEHIND_BUFFER: CircuitInfo = {
    ...RADIATORS, supply_sensor: "sensor.garage_flow", return_sensor: "sensor.garage_return", own_water: true,
  };

  it("gets a chart, its figures and its values as any circuit with water of its own", async () => {
    const days = circuitDays(installation([BEHIND_BUFFER]), HISTORY, FROM, TO, TO);
    expect(days.map((d) => d.id)).toEqual(["radiators"]);
    const [only] = circuitsNow(inputs(NOW, [BEHIND_BUFFER]));
    expect(only.figures).toEqual([
      { key: "supply", value: "33.0 °C" },
      { key: "return", value: "—" },
    ]);
    const labels = schematicView(inputs(NOW, [BEHIND_BUFFER, GARAGE])).labels.filter((l) => l.kind === "value");
    expect(labels.filter((l) => l.y === 448)).toHaveLength(2);
    expect(watchedEntities(installation([BEHIND_BUFFER]))).toEqual(expect.arrayContaining(["sensor.garage_flow"]));
  });

  it("without, the boiler's water — and the plugin says so (own_water false)", () => {
    const shared = { ...RADIATORS, own_water: false };
    expect(circuitDays(installation([shared]), HISTORY, FROM, TO, TO)).toEqual([]);
    const [only] = circuitsNow(inputs(NOW, [shared]));
    expect(only).not.toHaveProperty("figures");
  });
});

describe("F36: a circuit by the name its user gave it", () => {
  const named = (name: string): CircuitInfo => ({ ...FLOOR, name });

  it("shows a name given in the settings as it is, everywhere", async () => {
    const card = await chart([RADIATORS, named("Dom")]);
    const root = card.shadowRoot as ShadowRoot;
    expect(root.querySelector('[data-circuit="floor"] .key.title')?.textContent).toBe("Dom");
    expect(root.querySelector('[data-lane="mixing:floor"]')?.textContent).toContain("Dom: valve");
    expect(schematicView(inputs(NOW, [RADIATORS, named("Dom")])).circuits[1].name).toBe("Dom");
  });

  it("names a circuit given no name as the settings do, never by its bare number", async () => {
    const card = await chart([RADIATORS, named("2")]);
    const root = card.shadowRoot as ShadowRoot;
    expect(root.querySelector('[data-circuit="floor"] .key.title')?.textContent).toBe("Circuit 2");
    expect(root.querySelector('[data-lane="mixing:floor"]')?.textContent).toContain("Circuit 2: valve");
    const pl = schematicView(inputs(NOW, [RADIATORS, named("2")], "pl")).circuits[1].name;
    expect(pl).toBe(localize("pl", "schematic.circuit_number", { number: "2" }));
  });
});
