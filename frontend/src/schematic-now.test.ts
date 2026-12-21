// @vitest-environment happy-dom
// W31.3 (docs/en/development/plans/plan-w31-boiler-now.md): the drawing as the boiler really is — the
// heated paths only while the burner burns, the water moving where a pump signal the user mapped
// says a pump runs — or, with none mapped, while the burner burns (W35, docs/en/development/
// plans/plan-0.2.6.md) —, the boiler's words, each circuit's words, the legend and the text
// alternative, and a past moment that does not believe today's Signal problems. Written from the
// plan's rules R3–R6 and "The texts"; generic circuits only.
import { describe, expect, it, vi } from "vitest";
import { localize } from "./localize";
import type { LiveInputs } from "./live";
import { drawSchematic, legendWords, schematicView, type Schematic } from "./schematic";
import { boilerNow } from "./boiler-now";
import { SmartBoilerSchematic } from "./schematic-card";
import type { CircuitInfo, HassEntity, HomeAssistant, Installation } from "./types";

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

function circuit(id: string, control: CircuitInfo["control"], zones: [string, string][]): CircuitInfo {
  return {
    id, name: id, control, fixed_temperature: null, max_flow: null, needed: null,
    zones: zones.map(([entity_id, emitter]) => ({ entity_id, emitter: emitter as "radiator" | "underfloor" })),
  };
}

const SIGNALS = {
  flame: "binary_sensor.flame",
  dhw_active: "binary_sensor.dhw",
  ch_active: "binary_sensor.ch",
  pump_running: "binary_sensor.pump",
  modulation: "sensor.modulation",
};
const ENTITIES = {
  demand_count: "sensor.calling",
  boiler_called: "binary_sensor.called",
  control_state: "sensor.control_state",
  signal_problems: "sensor.problems",
};

/** A tank; A radiators straight from the boiler, B an underfloor loop behind a thermostatic valve
 * (so with a pump of its own). */
const TANK: Installation = {
  entry_id: "e", title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [
    circuit("A", "unmixed_shared", [["climate.a", "radiator"], ["climate.b", "radiator"]]),
    circuit("B", "passive_fixed", [["climate.c", "underfloor"]]),
  ],
  signals: SIGNALS, weather: null, entities: ENTITIES, curve: null, short_burn_min: 10,
};
const COMBI: Installation = { ...TANK, boiler: { type: "combi", dhw: "combi", condensing: true } };

type Value = string | null | undefined;
interface World {
  flame?: Value; dhw?: Value; ch?: Value; pump?: Value; call?: Value; modulation?: Value;
  calling?: { state: string; circuits?: unknown; zones?: unknown; emitters?: unknown } | null;
  problems?: Record<string, unknown> | null;
}

const rooms = (circuits: string[], zones?: unknown, emitters?: unknown) => ({
  state: String(circuits.length),
  circuits,
  ...(zones === undefined ? {} : { zones }),
  ...(emitters === undefined ? {} : { emitters }),
});

function statesOf(world: World): HassEntity[] {
  const out: HassEntity[] = [];
  const put = (id: string, value: Value) => {
    if (typeof value === "string") out.push(entity(id, value));
  };
  put(SIGNALS.flame, world.flame);
  put(SIGNALS.dhw_active, world.dhw);
  put(SIGNALS.ch_active, world.ch);
  put(SIGNALS.pump_running, world.pump);
  put(SIGNALS.modulation, world.modulation);
  put(ENTITIES.boiler_called, world.call);
  if (world.calling) {
    const { state, circuits, zones, emitters } = world.calling;
    const attributes: Record<string, unknown> = {};
    if ("circuits" in world.calling) attributes.calling_circuits = circuits;
    if ("zones" in world.calling) attributes.calling_zones = zones;
    if ("emitters" in world.calling) attributes.calling_emitters = emitters;
    out.push(entity(ENTITIES.demand_count, state, attributes));
  }
  if (world.problems) out.push(entity(ENTITIES.signal_problems, "on", { signals: world.problems }));
  return out;
}

function inputsOf(world: World, installation: Installation, language = "en", past = false): LiveInputs {
  return {
    installation, language,
    states: Object.fromEntries(statesOf(world).map((s) => [s.entity_id, s])),
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
    ...(past ? { past: true } : {}),
  };
}

const view = (world: World, installation: Installation = TANK, language = "en", past = false): Schematic =>
  schematicView(inputsOf(world, installation, language, past));

const HEATING: World = { flame: "on", dhw: "off", ch: "on" };
const WAITING: World = { flame: "off", dhw: "off", call: "on" };
const HOT_WATER: World = { flame: "on", dhw: "on" };
/** A open (a room of it calls), B not. */
const A_OPEN = rooms(["A"], ["climate.a"]);

// ------------------------------------------------------------------------------ path helpers

/** A valve's port, as the drawing makes it: a triangle on the valve at x, y. */
function port(x: number, y: number, side: "left" | "right" | "top" | "bottom"): string {
  const s = 11;
  const h = s * 0.75;
  switch (side) {
    case "left": return `M${x - s} ${y - h}L${x} ${y}L${x - s} ${y + h}Z`;
    case "right": return `M${x + s} ${y - h}L${x} ${y}L${x + s} ${y + h}Z`;
    case "top": return `M${x - h} ${y - s}L${x} ${y}L${x + h} ${y - s}Z`;
    case "bottom": return `M${x - h} ${y + s}L${x} ${y}L${x + h} ${y + s}Z`;
  }
}
const THREE_WAY = { left: port(300, 150, "left"), right: port(300, 150, "right"), bottom: port(300, 150, "bottom") };
const BOILER_PUMP = "M239 143L253 150L239 157Z";
const BOILER_SUPPLY = "M210 150H300";
const RADIATOR_BARS = /M[\d.]+ 300V380/;
const HEADERS_MOVE = /M300 150H[\d.]+/;
const RETURN_MOVES = /M[\d.]+ 470H300/;

const HEATED = ["red", "blue", "mix", "radOn", "floorOn", "coilOn", "branchRadOn", "branchFloorOn"] as const;
const heatedPaths = (v: Schematic) => HEATED.map((k) => v.paths[k]).join("");
const circuitOf = (v: Schematic, id: string) => v.circuits.find((c) => c.id === id)!;
/** The loop of the underfloor circuit B, wherever it is drawn (coloured or still). */
const floorLoop = (v: Schematic) => v.paths.floorOn || v.paths.floorOff;
/** The boiler's state, in words, inside the boiler. */
const boilerWords = (v: Schematic) => v.labels.find((l) => l.wrap)?.text;

// ------------------------------------------------------------------------------ the water

describe("the water: heated only while the burner burns, moving only with a pump that runs", () => {
  it("heats nothing and moves the headers while called with the burner off and the pump running", () => {
    const v = view({ ...WAITING, pump: "on", calling: A_OPEN });
    expect(heatedPaths(v)).toBe("");
    expect(v.paths.flow).toMatch(HEADERS_MOVE);
    expect(v.paths.flow).toMatch(RETURN_MOVES);
    expect(v.paths.flow).toContain(BOILER_SUPPLY);
    // The open circuit's radiators move, still-coloured; the closed circuit's loop does not.
    expect(v.paths.flow).toMatch(RADIATOR_BARS);
    expect(v.paths.radOn).toBe("");
    expect(v.paths.flow).not.toContain(floorLoop(v));
    expect(circuitOf(v, "A").active).toBe(false);
  });

  it("heats the heating side and moves it while the burner heats, the pump runs and a room is open", () => {
    const v = view({ ...HEATING, pump: "on", calling: A_OPEN });
    expect(v.paths.red).not.toBe("");
    expect(v.paths.blue).not.toBe("");
    expect(v.paths.radOn).not.toBe("");
    expect(v.paths.coilOn).toBe(""); // the tank's loop is not heated while the burner heats the rooms
    expect(v.paths.flow).toMatch(HEADERS_MOVE);
    expect(v.paths.flow).toMatch(RADIATOR_BARS);
    expect(v.paths.floorOn).toBe("");
    expect(circuitOf(v, "A")).toMatchObject({ active: true, state: "heat" });
    expect(circuitOf(v, "B")).toMatchObject({ active: false, state: "bypass" });
  });

  it("heats but does not move the water with the pump signal reported off or not known", () => {
    // W35: a pump signal picked is used as in 0.2.5; only a pump not picked draws by the burner.
    for (const pump of ["off", "unavailable", "unknown", "", "ON", null] as const) {
      const v = view({ ...HEATING, pump, calling: A_OPEN }, TANK);
      expect(v.paths.flow, String(pump)).toBe("");
      expect(v.paths.pumpOff, String(pump)).toContain(BOILER_PUMP);
      expect(v.paths.pumpOn).not.toContain(BOILER_PUMP);
      expect(v.paths.valveOn, String(pump)).not.toContain(THREE_WAY.right);
      // The burner heats: what is heated is drawn heated, still.
      expect(v.paths.red, String(pump)).not.toBe("");
    }
  });

  it("draws no water moving while the burner is not lit, hot water apart, with the pump signal off or not known", () => {
    for (const pump of ["off", "unavailable", null] as const) {
      const v = view({ ...WAITING, pump, calling: A_OPEN });
      expect(heatedPaths(v), String(pump)).toBe("");
      expect(v.paths.flow).toBe("");
      expect(v.circuits.every((c) => c.state === "none")).toBe(true);
    }
  });

  it("takes the tank's loop heated on hot water, moving only with the pump, the heating side still", () => {
    const v = view({ ...HOT_WATER, pump: "on", calling: A_OPEN });
    expect(v.paths.coilOn).not.toBe("");
    expect(v.paths.flow).toContain(v.paths.coilOn);
    expect(v.paths.radOn + v.paths.floorOn).toBe("");
    expect(v.paths.flow).not.toMatch(RADIATOR_BARS);
    expect(v.circuits.every((c) => !c.active && c.state === "none")).toBe(true);
    const still = view({ ...HOT_WATER, pump: "off" });
    expect(still.paths.coilOn).not.toBe("");
    expect(still.paths.flow).toBe("");
  });

  it("moves the tank's loop with the burner off while hot water is on and the pump runs: still-coloured", () => {
    const v = view({ flame: "off", dhw: "on", pump: "on" });
    expect(v.paths.coilOn).toBe("");
    expect(v.paths.coilOff).not.toBe("");
    expect(v.paths.red).toBe("");
    expect(v.paths.flow).toContain(v.paths.coilOff);
    const stopped = view({ flame: "off", dhw: "on", pump: "off" });
    expect(stopped.paths.flow).toBe("");
  });

  it("draws a combi's tap moving while hot water is on, whatever the pump says", () => {
    for (const pump of ["on", "off", "unavailable", null] as const) {
      const v = view({ ...HOT_WATER, pump }, COMBI);
      expect(v.paths.flow, String(pump)).toContain("M60 300H30");
      expect(v.paths.flow).toContain("M16 330H50");
    }
    const off = view({ flame: "on", dhw: "off", ch: "on", pump: "on" }, COMBI);
    expect(off.paths.flow).not.toContain("M60 300H30");
    const unreported: Installation = { ...COMBI, signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running } };
    expect(view({ flame: "off", pump: "on" }, unreported).paths.flow).not.toContain("M60 300H30");
  });

  it("a combi heating hot water with the pump signal on: the boiler's pump green, the heating side not moving", () => {
    const v = view({ ...HOT_WATER, pump: "on", calling: A_OPEN }, COMBI);
    // The boiler's own pump mark is green, as its signal says.
    expect(v.paths.pumpOn).toContain(BOILER_PUMP);
    expect(v.paths.pumpOff).not.toContain(BOILER_PUMP);
    // The tap's water moves (the house-water pipes), the heating side does not: no headers, no circuit.
    expect(v.paths.flow).toContain("M60 300H30");
    expect(v.paths.flow).not.toMatch(HEADERS_MOVE);
    expect(v.paths.flow).not.toMatch(RETURN_MOVES);
    expect(v.paths.flow).not.toMatch(RADIATOR_BARS);
    // Heated: the tap's own water only (red and blue hold the two tap pipes), no radiator or floor.
    expect(v.paths.radOn + v.paths.floorOn).toBe("");
    expect(v.paths.red + v.paths.blue).not.toMatch(HEADERS_MOVE);
    expect(v.paths.red + v.paths.blue).not.toMatch(RETURN_MOVES);
    expect(v.paths.valveOn).not.toContain(THREE_WAY.right);
    expect(v.circuits.every((c) => !c.active && c.state === "none")).toBe(true);
    // Hot water with the burner not lit and the pump on: the same, the water not heated.
    const unlit = view({ flame: "off", dhw: "on", pump: "on", calling: A_OPEN }, COMBI);
    expect(unlit.paths.pumpOn).toContain(BOILER_PUMP);
    expect(unlit.paths.flow).not.toMatch(HEADERS_MOVE);
    expect(unlit.circuits.every((c) => c.state === "none")).toBe(true);
  });

  it("does not know where the three-way valve sends the water without a hot-water signal: nothing moves past the boiler", () => {
    const noDhw: Installation = { ...TANK, signals: { flame: SIGNALS.flame, ch_active: SIGNALS.ch_active, pump_running: SIGNALS.pump_running } };
    const v = view({ flame: "off", call: "on", pump: "on", calling: A_OPEN }, noDhw);
    expect(v.paths.flow).toBe("");
    expect(v.paths.pumpOn).toContain(BOILER_PUMP); // the boiler's own pump: as its signal says
    expect(v.paths.valveOn).not.toContain(THREE_WAY.right);
    expect(v.paths.valveOn).not.toContain(THREE_WAY.bottom);
    expect(v.circuits.every((c) => c.state === "none")).toBe(true);
  });

  it("heats and moves a circuit only in the state heat; a pump reported off with the burner heating is not heat", () => {
    const v = view({ ...HEATING, pump: "off", calling: A_OPEN });
    expect(circuitOf(v, "A")).toMatchObject({ state: "heat_unknown", active: false });
    expect(v.paths.radOn).toBe("");
    expect(v.paths.red).not.toBe(""); // the burner heats: the headers are heated
    expect(v.paths.flow).toBe("");
  });

  it("does not claim heat for a circuit when the burner is lit for what is not reported", () => {
    const v = view({ flame: "on", dhw: "off", ch: "off", pump: "on", calling: A_OPEN });
    expect(circuitOf(v, "A").state).toBe("heat_unknown");
    expect(v.paths.radOn).toBe("");
    expect(v.paths.red).toBe("");
    expect(v.paths.flow).toMatch(RADIATOR_BARS); // the valve is on the heating (hot water off), the pump runs
  });
});

describe("the water: a circuit that feeds both kinds", () => {
  const BOTH: Installation = {
    ...TANK,
    circuits: [circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.d", "radiator"]])],
  };
  const SPLIT: Installation = {
    ...TANK,
    circuits: [
      circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.x", "radiator"]]),
      circuit("other", "unmixed_shared", [["climate.x", "radiator"]]),
    ],
  };
  const on = { ...HEATING, pump: "on" };

  it("heats and moves only the open branch: the floor", () => {
    const v = view({ ...on, calling: rooms(["main"], ["climate.f"]) }, BOTH);
    expect(v.paths.branchFloorOn).not.toBe("");
    expect(v.paths.branchRadOn).toBe("");
    expect(v.paths.branchRadOff).not.toBe("");
    expect(v.paths.flow).toContain(v.paths.branchFloorOn);
    expect(v.paths.flow).not.toMatch(/M[\d.]+ 302V358/); // not down the radiator's bars
  });

  it("heats and moves only the open branch: the radiator", () => {
    const v = view({ ...on, calling: rooms(["main"], ["climate.d"]) }, BOTH);
    expect(v.paths.branchRadOn).not.toBe("");
    expect(v.paths.branchFloorOn).toBe("");
    expect(v.paths.flow).toMatch(/M[\d.]+ 302V358/);
    expect(v.paths.flow).not.toContain(v.paths.branchFloorOff);
  });

  it("heats both where both call", () => {
    const v = view({ ...on, calling: rooms(["main"], ["climate.f", "climate.d"]) }, BOTH);
    expect(v.paths.branchRadOn).not.toBe("");
    expect(v.paths.branchFloorOn).not.toBe("");
  });

  it("draws a branch not known still, both still: the supply to the tee as the circuit", () => {
    const v = view({ ...on, calling: rooms(["main", "other"], ["climate.x"]) }, SPLIT);
    expect(circuitOf(v, "main").state).toBe("heat_unknown");
    expect(v.paths.branchRadOn + v.paths.branchFloorOn).toBe("");
    expect(v.paths.branchRadOff).not.toBe("");
    expect(v.paths.branchFloorOff).not.toBe("");
    expect(v.paths.flow).not.toContain(v.paths.branchFloorOff);
  });

  it("reads a past moment's branches from the recorded calling_emitters, else draws neither (D2 b)", () => {
    const recorded = view({ ...on, calling: rooms(["main"], undefined, { main: ["floor"] }) }, BOTH, "en", true);
    expect(recorded.paths.branchFloorOn).not.toBe("");
    expect(recorded.paths.branchRadOn).toBe("");
    const none = view({ ...on, calling: rooms(["main"]) }, BOTH, "en", true);
    expect(none.paths.branchFloorOn + none.paths.branchRadOn).toBe("");
    expect(none.paths.branchFloorOff).not.toBe("");
    expect(none.paths.branchRadOff).not.toBe("");
    // A malformed record never opens a branch.
    const wrong = view({ ...on, calling: rooms(["main"], [], { main: ["convector"] }) }, BOTH, "en", true);
    expect(wrong.paths.branchFloorOn + wrong.paths.branchRadOn).toBe("");
  });
});

describe("the water: a circuit fed through the boiler's mixer", () => {
  const MIXED: Installation = {
    ...TANK,
    circuits: [circuit("A", "unmixed_shared", [["climate.a", "radiator"]]), circuit("M", "through_boiler", [["climate.m", "radiator"]])],
  };
  const both = rooms(["A", "M"], ["climate.a", "climate.m"]);

  it("draws the mixed water's colour only while the burner heats and the circuit is open", () => {
    const heating = view({ ...HEATING, pump: "on", calling: both }, MIXED);
    expect(heating.paths.mix).not.toBe("");
    expect(circuitOf(heating, "M")).toMatchObject({ state: "heat", active: true });
    // The same circuit with the burner not lit: the water circulates, still-coloured, never mixed.
    const waiting = view({ ...WAITING, pump: "on", calling: both }, MIXED);
    expect(waiting.paths.mix).toBe("");
    expect(waiting.paths.red).toBe("");
    expect(circuitOf(waiting, "M")).toMatchObject({ state: "flows", active: false });
    // The pump reported off with the burner heating: not drawn as heat, nor moving.
    const off = view({ ...HEATING, pump: "off", calling: both }, MIXED);
    expect(off.paths.mix).toBe("");
    expect(off.paths.flow).toBe("");
  });

  it("draws nothing of it heated with hot water, or with the burner not seen", () => {
    for (const world of [HOT_WATER, { flame: "unavailable", call: "on" }] as World[]) {
      const v = view({ ...world, pump: "on", calling: both }, MIXED);
      expect(v.paths.mix, JSON.stringify(world)).toBe("");
      expect(v.circuits.every((c) => !c.active)).toBe(true);
    }
  });
});

describe("the pumps' and valves' marks: green only where the water moves", () => {
  const sxOf = (v: Schematic, id: string) => circuitOf(v, id).cx - 25;
  // B's pump (behind its thermostatic valve) and its mixer's valve, at B's supply.
  const bPump = (v: Schematic) => `M${sxOf(v, "B") - 7} 246L${sxOf(v, "B") + 7} 246L${sxOf(v, "B")} 260Z`;
  const bValve = (v: Schematic) => port(sxOf(v, "B"), 205, "top");

  it("turns the boiler's pump with the pump signal only: any burner state", () => {
    for (const world of [HEATING, WAITING, HOT_WATER, { flame: "off", dhw: "on" }, { flame: "off", dhw: "off" }] as World[]) {
      expect(view({ ...world, pump: "on" }).paths.pumpOn, JSON.stringify(world)).toContain(BOILER_PUMP);
    }
    for (const pump of ["off", "unavailable", "ON", "", null]) {
      const v = view({ ...HEATING, pump });
      expect(v.paths.pumpOn, String(pump)).not.toContain(BOILER_PUMP);
      expect(v.paths.pumpOff, String(pump)).toContain(BOILER_PUMP);
    }
  });

  it("turns a circuit's own pump and its mixer's valve only while its water is drawn moving", () => {
    const open = view({ ...WAITING, pump: "on", calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
    expect(open.paths.pumpOn).toContain(bPump(open));
    expect(open.paths.valveOn).toContain(bValve(open));
    const closed = view({ ...WAITING, pump: "on", calling: A_OPEN });
    expect(closed.paths.pumpOn).not.toContain(bPump(closed));
    expect(closed.paths.pumpOff).toContain(bPump(closed));
    expect(closed.paths.valveOn).not.toContain(bValve(closed));
    const stopped = view({ ...HEATING, pump: "off", calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
    expect(stopped.paths.pumpOn).not.toContain(bPump(stopped));
    expect(stopped.paths.valveOn).not.toContain(bValve(stopped));
    const heating = view({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
    expect(heating.paths.pumpOn).toContain(bPump(heating));
    expect(heating.paths.valveOn).toContain(bValve(heating));
  });

  it("turns the three-way valve's ports on the moving side only", () => {
    const heating = view({ ...HEATING, pump: "on", calling: A_OPEN });
    expect(heating.paths.valveOn).toContain(THREE_WAY.right);
    expect(heating.paths.valveOn).not.toContain(THREE_WAY.bottom);
    const hot = view({ ...HOT_WATER, pump: "on" });
    expect(hot.paths.valveOn).toContain(THREE_WAY.bottom);
    expect(hot.paths.valveOn).not.toContain(THREE_WAY.right);
    for (const pump of ["off", "unavailable", null]) {
      for (const world of [HEATING, HOT_WATER]) {
        const v = view({ ...world, pump });
        for (const side of ["left", "right", "bottom"] as const) {
          expect(v.paths.valveOn, `${pump} ${side}`).not.toContain(THREE_WAY[side]);
        }
      }
    }
  });
});

// ------------------------------------------------------------------------------ W35

// W35-D1 (docs/en/development/plans/plan-0.2.6.md): with no pump signal picked, the boiler's water
// is drawn moving while the burner burns — the dashes run, the three-way valve's port on that side
// and the boiler's pump turn green; into a circuit (each branch of one feeding both) only where a
// room device is open. A pump signal picked: as in 0.2.5.
describe("W35: no pump signal picked — the water drawn moving while the burner burns", () => {
  const { pump_running: _pump, ...withoutPump } = SIGNALS;
  const NO_PUMP: Installation = { ...TANK, signals: withoutPump };
  const noPump = (world: World, installation: Installation = NO_PUMP, past = false) => view(world, installation, "en", past);
  const sxOf = (v: Schematic, id: string) => circuitOf(v, id).cx - 25;
  const bPump = (v: Schematic) => `M${sxOf(v, "B") - 7} 246L${sxOf(v, "B") + 7} 246L${sxOf(v, "B")} 260Z`;
  const bValve = (v: Schematic) => port(sxOf(v, "B"), 205, "top");
  const BOTH_CALL = rooms(["A", "B"], ["climate.a", "climate.c"]);
  const noWater = (v: Schematic, where: string) => {
    expect(v.paths.flow, where).toBe("");
    for (const side of ["left", "right", "bottom"] as const) expect(v.paths.valveOn, `${where} ${side}`).not.toContain(THREE_WAY[side]);
    expect(v.paths.pumpOn, where).not.toContain(BOILER_PUMP);
    expect(v.paths.pumpOff, where).toContain(BOILER_PUMP);
  };

  it("moves the heating side while the burner heats: the dashes, the heating port and the boiler's pump green", () => {
    const v = noPump({ ...HEATING, calling: A_OPEN });
    expect(v.paths.flow).toMatch(HEADERS_MOVE);
    expect(v.paths.flow).toMatch(RETURN_MOVES);
    expect(v.paths.flow).toContain(BOILER_SUPPLY);
    expect(v.paths.valveOn).toContain(THREE_WAY.right);
    expect(v.paths.valveOn).not.toContain(THREE_WAY.bottom);
    // The left port is the valve's inlet from the boiler: green whenever any water moves.
    expect(v.paths.valveOn).toContain(THREE_WAY.left);
    expect(v.paths.pumpOn).toContain(BOILER_PUMP);
    expect(v.paths.pumpOff).not.toContain(BOILER_PUMP);
    // The tank's loop is not drawn moving.
    expect(v.paths.coilOn).toBe("");
  });

  it("moves into a circuit only where a room device of it is open, and colours it as before", () => {
    const v = noPump({ ...HEATING, calling: A_OPEN });
    expect(v.paths.flow).toMatch(RADIATOR_BARS);
    expect(v.paths.flow).not.toContain(floorLoop(v));
    expect(v.paths.radOn).not.toBe("");
    expect(v.paths.floorOn).toBe("");
    expect(v.paths.red).not.toBe("");
    expect(circuitOf(v, "A")).toMatchObject({ active: true, state: "heat" });
    // The closed circuit says what it said with no pump signal before: no room takes heat.
    expect(circuitOf(v, "B")).toMatchObject({ active: false, state: "no_room" });
    expect(v.paths.pumpOn).not.toContain(bPump(v));
    expect(v.paths.valveOn).not.toContain(bValve(v));
  });

  it("moves both circuits, with B's own pump and its valve green, where both have a room device open", () => {
    const v = noPump({ ...HEATING, calling: BOTH_CALL });
    expect(v.paths.flow).toMatch(RADIATOR_BARS);
    expect(v.paths.flow).toContain(floorLoop(v));
    expect(v.paths.pumpOn).toContain(bPump(v));
    expect(v.paths.valveOn).toContain(bValve(v));
  });

  it("moves the boiler's own pipes, no circuit, where no room device is open", () => {
    const v = noPump({ ...HEATING, calling: rooms([]) });
    expect(v.paths.flow).toMatch(HEADERS_MOVE);
    expect(v.paths.flow).toMatch(RETURN_MOVES);
    expect(v.paths.flow).not.toMatch(RADIATOR_BARS);
    expect(v.paths.flow).not.toContain(floorLoop(v));
    expect(v.paths.valveOn).toContain(THREE_WAY.right);
    expect(v.paths.pumpOn).toContain(BOILER_PUMP);
    expect(v.circuits.map((c) => c.state)).toEqual(["no_room", "no_room"]);
    expect(v.circuits.some((c) => c.active)).toBe(false);
    expect(v.paths.pumpOn).not.toContain(bPump(v));
  });

  it("moves the boiler's own pipes, no circuit, where the rooms are not known", () => {
    for (const calling of [null, { state: "unknown" }, { state: "abc", circuits: ["A"] }]) {
      const v = noPump({ ...HEATING, calling });
      const where = JSON.stringify(calling);
      expect(v.paths.flow, where).toMatch(HEADERS_MOVE);
      expect(v.paths.flow, where).not.toMatch(RADIATOR_BARS);
      expect(v.paths.flow, where).not.toContain(floorLoop(v));
      expect(v.paths.valveOn, where).toContain(THREE_WAY.right);
      expect(v.circuits.map((c) => c.state), where).toEqual(["rooms_unknown", "rooms_unknown"]);
      expect(v.circuits.some((c) => c.active), where).toBe(false);
    }
  });

  it("moves the tank's loop and the bottom port, not the heating side, while the burner heats hot water", () => {
    const v = noPump({ ...HOT_WATER, calling: A_OPEN });
    expect(v.paths.coilOn).not.toBe("");
    expect(v.paths.flow).toContain(v.paths.coilOn);
    expect(v.paths.valveOn).toContain(THREE_WAY.bottom);
    expect(v.paths.valveOn).not.toContain(THREE_WAY.right);
    expect(v.paths.pumpOn).toContain(BOILER_PUMP);
    expect(v.paths.flow).not.toMatch(HEADERS_MOVE);
    expect(v.paths.flow).not.toMatch(RETURN_MOVES);
    expect(v.paths.flow).not.toMatch(RADIATOR_BARS);
    expect(v.paths.radOn + v.paths.floorOn).toBe("");
    expect(v.circuits.every((c) => !c.active && c.state === "none")).toBe(true);
  });

  it("moves a combi's heating side while it heats, and its tap as before while hot water is on", () => {
    const combi: Installation = { ...COMBI, signals: withoutPump };
    const heating = noPump({ ...HEATING, calling: A_OPEN }, combi);
    expect(heating.paths.flow).toMatch(HEADERS_MOVE);
    // A combi has no three-way valve: none of its ports is drawn.
    expect(heating.paths.pumpOn).toContain(BOILER_PUMP);
    expect(heating.paths.flow).not.toContain("M60 300H30");
    const hot = noPump({ ...HOT_WATER, calling: A_OPEN }, combi);
    for (const v of [heating, hot]) {
      for (const side of ["left", "right", "bottom"] as const) {
        expect(v.paths.valveOn + v.paths.valveOff, side).not.toContain(THREE_WAY[side]);
      }
    }
    expect(hot.paths.flow).toContain("M60 300H30");
    // The tap is drawn moving, and a combi's pump runs through it: the boiler's pump is green.
    expect(hot.paths.pumpOn).toContain(BOILER_PUMP);
    expect(hot.paths.flow).not.toMatch(HEADERS_MOVE);
    expect(hot.circuits.every((c) => c.state === "none")).toBe(true);
  });

  it("moves a mixed circuit's water only where it is open and the burner heats", () => {
    const mixed: Installation = {
      ...NO_PUMP,
      circuits: [circuit("A", "unmixed_shared", [["climate.a", "radiator"]]), circuit("M", "through_boiler", [["climate.m", "radiator"]])],
    };
    const both = rooms(["A", "M"], ["climate.a", "climate.m"]);
    const heating = noPump({ ...HEATING, calling: both }, mixed);
    expect(heating.paths.mix).not.toBe("");
    expect(heating.paths.flow).toMatch(HEADERS_MOVE);
    expect(circuitOf(heating, "M")).toMatchObject({ state: "heat", active: true });
    const waiting = noPump({ ...WAITING, calling: both }, mixed);
    expect(waiting.paths.mix).toBe("");
    expect(waiting.paths.flow).toBe("");
  });

  describe("a circuit that feeds both kinds", () => {
    const BOTH: Installation = {
      ...NO_PUMP,
      circuits: [circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.d", "radiator"]])],
    };

    it("moves only the open branch: the floor", () => {
      const v = noPump({ ...HEATING, calling: rooms(["main"], ["climate.f"]) }, BOTH);
      expect(v.paths.branchFloorOn).not.toBe("");
      expect(v.paths.flow).toContain(v.paths.branchFloorOn);
      expect(v.paths.branchRadOn).toBe("");
      expect(v.paths.flow).not.toMatch(/M[\d.]+ 302V358/);
    });

    it("moves only the open branch: the radiator", () => {
      const v = noPump({ ...HEATING, calling: rooms(["main"], ["climate.d"]) }, BOTH);
      expect(v.paths.branchRadOn).not.toBe("");
      expect(v.paths.flow).toMatch(/M[\d.]+ 302V358/);
      expect(v.paths.branchFloorOn).toBe("");
      expect(v.paths.flow).not.toContain(v.paths.branchFloorOff);
    });

    it("moves neither where the branch is not known or a record of the kinds is malformed", () => {
      const unknown = noPump({ ...HEATING, calling: rooms(["main"], undefined, { main: ["unknown"] }) }, BOTH);
      expect(unknown.paths.branchFloorOn + unknown.paths.branchRadOn).toBe("");
      expect(unknown.paths.flow).not.toContain(unknown.paths.branchFloorOff);
      expect(unknown.paths.flow).not.toMatch(/M[\d.]+ 302V358/);
      for (const bad of [["convector"], [], ["floor", "floor"], "floor", null]) {
        const v = noPump({ ...HEATING, calling: rooms(["main"], [], { main: bad }) }, BOTH, true);
        expect(v.paths.branchFloorOn + v.paths.branchRadOn, JSON.stringify(bad)).toBe("");
        expect(v.paths.flow, JSON.stringify(bad)).not.toMatch(/M[\d.]+ 302V358/);
        expect(v.paths.flow, JSON.stringify(bad)).not.toContain(v.paths.branchFloorOff);
      }
    });

    it("moves no branch where the circuit is closed, the boiler's pipes still", () => {
      const v = noPump({ ...HEATING, calling: rooms([]) }, BOTH);
      expect(v.paths.flow).toMatch(HEADERS_MOVE);
      expect(v.paths.flow).not.toContain(v.paths.branchFloorOff);
      expect(v.paths.flow).not.toMatch(/M[\d.]+ 302V358/);
    });
  });

  describe("draws no water moving", () => {
    const worlds: [string, World][] = [
      ["called, the burner not lit", WAITING],
      ["idle", { flame: "off", dhw: "off", call: "off" }],
      ["idle, no call picked", { flame: "off", dhw: "off" }],
      ["hot water, the burner not lit", { flame: "off", dhw: "on", call: "on" }],
      ["the burner not seen, called", { flame: "unavailable", call: "on" }],
      ["the burner not seen, unknown", { flame: "unknown", dhw: "off", ch: "on" }],
      ["the burner lit for what is not reported", { flame: "on", dhw: "off", ch: "off" }],
      ["the burner lit, hot water and CH mode not known", { flame: "on", dhw: "unavailable", ch: "unavailable" }],
      ["nothing known", {}],
    ];

    it.each(worlds)("%s", (_, world) => {
      for (const calling of [A_OPEN, BOTH_CALL, null]) {
        noWater(noPump({ ...world, calling }), JSON.stringify(calling));
      }
    });

    it("where no flame is picked at all, however the call and the rooms say", () => {
      const noFlame: Installation = { ...NO_PUMP, signals: { dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active } };
      noWater(noPump({ dhw: "off", ch: "on", call: "on", calling: A_OPEN }, noFlame), "no flame");
    });

    it("where Signal problems calls the flame stale or unavailable, today", () => {
      for (const flame of ["stale", "unavailable"]) {
        noWater(noPump({ ...HEATING, calling: A_OPEN, problems: { flame } }), flame);
      }
    });

    it("where the plugin's Heat call is on and the flame is out: a call alone is never moving", () => {
      noWater(noPump({ ...WAITING, calling: BOTH_CALL }), "called");
      expect(heatedPaths(noPump({ ...WAITING, calling: BOTH_CALL }))).toBe("");
    });
  });

  it("draws a past moment's burn moving the same, believing the recorded flame and not today's Signal problems", () => {
    const past = noPump({ ...HEATING, calling: rooms(["A"]), problems: { flame: "stale" } }, NO_PUMP, true);
    expect(past.paths.flow).toMatch(HEADERS_MOVE);
    expect(past.paths.flow).toMatch(RADIATOR_BARS);
    expect(past.paths.valveOn).toContain(THREE_WAY.right);
    expect(past.paths.pumpOn).toContain(BOILER_PUMP);
    const waiting = noPump({ ...WAITING, calling: rooms(["A"]) }, NO_PUMP, true);
    noWater(waiting, "a recorded call with the burner out");
  });

  it("keeps the colours, the circuits' states and every word as with the pump signal not known", () => {
    // 0.2.5 drew a pump not picked and a pump not known alike; only the water moving changes.
    const worlds: World[] = [
      { ...HEATING, calling: A_OPEN },
      { ...HEATING, calling: BOTH_CALL },
      { ...HEATING, calling: rooms([]) },
      { ...HEATING, calling: null },
      { ...HEATING, calling: A_OPEN, call: "on" },
      HOT_WATER,
      { flame: "off", dhw: "on", call: "on", calling: A_OPEN },
      { ...WAITING, calling: A_OPEN },
      { flame: "off", dhw: "off", call: "off" },
      { flame: "on", dhw: "off", ch: "off", calling: A_OPEN },
      { flame: "unavailable", call: "on", calling: A_OPEN },
      {},
    ];
    for (const world of worlds) {
      const without = noPump(world);
      const unknown = view({ ...world, pump: "unavailable" });
      const where = JSON.stringify(world);
      expect(heatedPaths(without), where).toBe(heatedPaths(unknown));
      expect(without.circuits.map((c) => [c.id, c.state, c.active]), where).toEqual(unknown.circuits.map((c) => [c.id, c.state, c.active]));
      expect(without.labels.map((l) => l.text), where).toEqual(unknown.labels.map((l) => l.text));
      expect(without.flame, where).toBe(unknown.flame);
    }
  });
});

// ------------------------------------------------------------------------------ the words

describe("the boiler's words in the drawing (R5)", () => {
  const rows: [string, World, string][] = [
    ["heating", HEATING, "burning · heating"],
    ["hot water", HOT_WATER, "burning · hot water"],
    ["lit, for what is not reported", { flame: "on", dhw: "off", ch: "off" }, "burning · heating or hot water not reported"],
    ["hot water, the burner not lit", { flame: "off", dhw: "on", call: "on" }, "hot water · the burner is not lit"],
    ["called, the burner not lit", WAITING, "called · the burner is not lit"],
    ["idle", { flame: "off", dhw: "off", call: "off" }, "idle"],
    ["idle, no call picked", { flame: "off", dhw: "off" }, "idle"],
    ["not seen, called", { flame: "unavailable", call: "on" }, "called · the plugin does not see the burner"],
    ["not seen, not called", { flame: "unavailable", call: "off" }, "the plugin does not see the burner"],
    ["not seen, no call", { flame: "unknown" }, "the plugin does not see the burner"],
  ];

  it.each(rows)("says, for %s: %s", (_, world, words) => {
    expect(boilerWords(view(world))).toBe(words);
  });

  it("does not say a pause between burns any more", () => {
    for (const [, world] of rows) expect(boilerWords(view(world))).not.toBe("pause between burns");
  });

  it("says the burner is not seen where no flame is picked, with a call or without", () => {
    const noFlame: Installation = { ...TANK, signals: { dhw_active: SIGNALS.dhw_active } };
    expect(boilerWords(view({ call: "on", dhw: "off" }, noFlame))).toBe("called · the plugin does not see the burner");
    expect(boilerWords(view({ dhw: "off" }, noFlame))).toBe("the plugin does not see the burner");
  });

  it.each(["", "ON", "true", "1", "burning", "unavailable"])(
    "says the burner is not seen for a flame whose state is %j, never lit or off",
    (flame) => {
      expect(boilerWords(view({ flame, dhw: "off", call: "off" }))).toBe("the plugin does not see the burner");
    },
  );

  it("has every new text in Polish, in plain words and not the English or the key", () => {
    for (const [name, world] of rows) {
      const pl = boilerWords(view(world, TANK, "pl"));
      const en = boilerWords(view(world));
      expect(pl, name).toBeTruthy();
      expect(pl, name).not.toContain("schematic.");
      expect(pl, name).not.toContain("status.");
      expect(pl, name).not.toBe(en);
    }
  });

  it("shows the modulation only while the flame is on", () => {
    const text = (world: World) => view({ ...world, modulation: "34" }).labels.map((l) => l.text);
    expect(text(HEATING)).toContain("modulation 34 %");
    expect(text(WAITING).some((t) => t.startsWith("modulation"))).toBe(false);
    expect(text({ flame: "unavailable" }).some((t) => t.startsWith("modulation"))).toBe(false);
    expect(text({ flame: "on", dhw: "on" })).toContain("modulation 34 %");
  });

  it("keeps the boiler's words for a past moment as it was recorded", () => {
    const stale = { flame: "stale" };
    expect(boilerWords(view({ ...HEATING, problems: stale }, TANK, "en", true))).toBe("burning · heating");
    expect(boilerWords(view({ ...HEATING, problems: stale }))).toBe("the plugin does not see the burner");
  });
});

describe("each circuit's state and words (R4) in the drawing's data", () => {
  it("carries a state for every circuit, and marks only `heat` as taking heat", () => {
    const worlds: World[] = [
      { ...HEATING, pump: "on", calling: A_OPEN },
      { ...HEATING, pump: "off", calling: A_OPEN },
      { ...WAITING, pump: "on", calling: A_OPEN },
      { ...WAITING, pump: "off", calling: rooms([]) },
      { ...HOT_WATER, pump: "on", calling: A_OPEN },
      { flame: "on", dhw: "off", ch: "off", pump: "on", calling: A_OPEN },
      { ...HEATING, pump: "on", calling: { state: "unknown" } },
    ];
    for (const world of worlds) {
      for (const c of view(world).circuits) {
        expect(c.active, `${JSON.stringify(world)} ${c.id}`).toBe(c.state === "heat");
      }
    }
  });
});

// ------------------------------------------------------------------------------ the card

async function card(world: World, installation: Installation = TANK, extra: { past?: boolean; language?: string } = {}) {
  const language = extra.language ?? "en";
  const callService = vi.fn(() => {
    throw new Error("the page must send nothing");
  });
  const callWS = vi.fn(() => {
    throw new Error("the page must ask for nothing here");
  });
  const hass = {
    language,
    locale: { language },
    states: Object.fromEntries(statesOf(world).map((s) => [s.entity_id, s])),
    callService,
    callWS,
  } as unknown as HomeAssistant;
  const element = new SmartBoilerSchematic() as SmartBoilerSchematic & { past?: boolean; updateComplete: Promise<boolean> };
  element.hass = hass;
  element.installation = installation;
  if (extra.past !== undefined) element.past = extra.past;
  document.body.append(element);
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  return { element, root, callService, callWS };
}

const legend = (root: ShadowRoot) => [...root.querySelectorAll(".legend span")].map((s) => s.textContent?.trim() ?? "");
const text = (key: string, language = "en") => localize(language, key);

describe("the card: the legend (R6)", () => {
  it("says the still colour is not heated, where the burner is known", async () => {
    for (const world of [HEATING, HOT_WATER, WAITING, { flame: "off", dhw: "on" }, { flame: "off", dhw: "off", call: "off" }] as World[]) {
      const { root } = await card({ ...world, pump: "on" });
      const grey = root.querySelector(".legend i.still")?.parentElement?.textContent?.trim();
      expect(grey, JSON.stringify(world)).toBe("not heated");
      expect(legend(root)).not.toContain("heat not seen by the plugin");
    }
  });

  it("says the heat is not seen by the plugin where the burner is lit for what is not reported, or not seen", async () => {
    for (const world of [{ flame: "on", dhw: "off", ch: "off" }, { flame: "unavailable", call: "on" }, { flame: "unknown" }] as World[]) {
      const { root } = await card({ ...world, pump: "on" });
      const grey = root.querySelector(".legend i.still")?.parentElement?.textContent?.trim();
      expect(grey, JSON.stringify(world)).toBe("heat not seen by the plugin");
      expect(legend(root)).not.toContain("not heated");
    }
  });

  it("says what the dashes and the green mean with the pump signal on or off", async () => {
    for (const pump of ["on", "off"]) {
      const { root } = await card({ ...HEATING, pump, calling: A_OPEN });
      expect(legend(root)).toContain("white dashes — the water flows · green — a pump or valve at work");
    }
  });

  const NO_PUMP_CARD: Installation = { ...TANK, signals: { flame: SIGNALS.flame, dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active } };

  it("says, where no pump signal is picked, that the water is drawn moving while the burner burns (W35), and draws the dashes", async () => {
    // W35-D1: the legend no longer says that no water is drawn moving; it says the water is drawn
    // moving while the burner burns, and that a pump signal also shows it after a burn.
    const { root } = await card({ ...HEATING, pump: "on", calling: A_OPEN }, NO_PUMP_CARD);
    const words = legend(root).join(" | ");
    const own = text("schematic.legend_no_pump");
    expect(own).not.toBe("schematic.legend_no_pump"); // the key is there
    expect(words).toContain(own);
    // Both lines are shown: the usual dashes-and-green line, and the no-pump note.
    expect(legend(root)).toContain(text("schematic.legend_moving"));
    // The old text is gone from the card, and from the texts.
    expect(words).not.toContain("No pump signal is picked: the plugin cannot tell");
    expect(words).not.toContain("so none is drawn moving");
    expect(own).not.toContain("so none is drawn moving");
    expect(own).not.toContain("cannot tell when the water flows");
    expect(own).toMatch(/pump signal/i);
    expect(own).toMatch(/burn/i);
    // The dashes run, and the legend does not also say "pump signal not known".
    expect(root.querySelector("path.flow")?.getAttribute("d") ?? "").not.toBe("");
    expect(words).not.toContain(text("schematic.legend_pump_unknown"));
  });

  it("O10: says, for a relay that reads nothing else, that no pump signal can be picked, in both languages", async () => {
    const relay = { ...NO_PUMP_CARD, pump_offered: false } as Installation;
    const { root } = await card({ ...HEATING, pump: "on", calling: A_OPEN }, relay);
    const words = legend(root).join(" | ");
    const own = text("schematic.legend_no_pump_relay");
    expect(own).not.toBe("schematic.legend_no_pump_relay"); // the key is there
    expect(own).toContain("No pump signal:");
    expect(own).toContain("For a relay");
    expect(words).toContain(own);
    // Not the usual note, which sends the user to a setting a relay is not shown.
    expect(words).not.toContain(text("schematic.legend_no_pump"));
    expect(own).not.toContain("Pick one in Settings");
    expect(text("schematic.legend_no_pump_relay", "pl")).not.toBe(own);
    expect(text("schematic.legend_no_pump_relay", "pl")).not.toBe("schematic.legend_no_pump_relay");
    const pl = await card({ ...HEATING, calling: A_OPEN }, relay, { language: "pl" });
    for (const line of legend(pl.root)) expect(line).not.toContain("schematic.");
    expect(legend(pl.root).join(" | ")).toContain(text("schematic.legend_no_pump_relay", "pl"));
  });

  it("says the same without a pump signal whatever the burner does: the text is about the signal, not the burn", async () => {
    for (const world of [HEATING, HOT_WATER, WAITING, { flame: "off", dhw: "off", call: "off" }, { flame: "unavailable" }, {}] as World[]) {
      const { root } = await card({ ...world, calling: A_OPEN }, NO_PUMP_CARD);
      expect(legend(root).join(" | "), JSON.stringify(world)).toContain(text("schematic.legend_no_pump"));
      expect(legend(root), JSON.stringify(world)).toContain(text("schematic.legend_moving"));
    }
  });

  it("draws no dashes with no pump signal where the burner does not burn, and says the same", async () => {
    for (const world of [WAITING, { flame: "off", dhw: "on", call: "on" }, { flame: "unavailable", call: "on" }] as World[]) {
      const { root } = await card({ ...world, calling: A_OPEN }, NO_PUMP_CARD);
      expect(root.querySelector("path.flow")?.getAttribute("d") ?? "", JSON.stringify(world)).toBe("");
      expect(legend(root).join(" | ")).toContain(text("schematic.legend_no_pump"));
      expect(legend(root)).toContain(text("schematic.legend_moving"));
    }
  });

  it("keeps its two other texts: the pump signal picked and on or off, or not known", async () => {
    for (const pump of ["on", "off"]) {
      const { root } = await card({ ...HEATING, pump, calling: A_OPEN });
      expect(legend(root).join(" | ")).not.toContain(text("schematic.legend_no_pump"));
      expect(legend(root).join(" | ")).not.toContain(text("schematic.legend_pump_unknown"));
    }
    // The pump signal not known: only its note, no dashes line.
    for (const pump of ["unavailable", "unknown", "", "ON"]) {
      const { root } = await card({ ...HEATING, pump, calling: A_OPEN });
      expect(legend(root), pump).not.toContain(text("schematic.legend_moving"));
      expect(legend(root), pump).toContain(text("schematic.legend_pump_unknown"));
    }
    expect(text("schematic.legend_moving")).toBe("white dashes — the water flows · green — a pump or valve at work");
    expect(text("schematic.legend_pump_unknown")).toBe("The pump signal is not known now: no water is drawn moving.");
  });

  it("says the pump signal is not known now where it is unavailable, unknown, or stale", async () => {
    for (const pump of ["unavailable", "unknown", "", "ON"]) {
      const { root } = await card({ ...HEATING, pump, calling: A_OPEN });
      expect(legend(root).join(" | "), pump).toContain("The pump signal is not known now: no water is drawn moving.");
      expect(legend(root).join(" | ")).not.toContain("white dashes");
    }
    const stale = await card({ ...HEATING, pump: "on", calling: A_OPEN, problems: { pump_running: "stale" } });
    expect(legend(stale.root).join(" | ")).toContain("The pump signal is not known now");
    expect(stale.root.querySelector("path.flow")?.getAttribute("d") ?? "").toBe("");
  });

  it("has the legend's new texts in Polish, in plain words", async () => {
    const noPump: Installation = { ...TANK, signals: { flame: SIGNALS.flame, dhw_active: SIGNALS.dhw_active } };
    for (const [world, installation] of [
      [{ ...HEATING, pump: "unavailable" }, TANK],
      [{ ...HEATING }, noPump],
      [{ flame: "unknown" }, TANK],
    ] as [World, Installation][]) {
      const { root } = await card(world, installation, { language: "pl" });
      for (const line of legend(root)) {
        expect(line).not.toContain("schematic.");
        expect(line).not.toBe("");
      }
    }
    for (const key of ["legend_idle", "legend_heat_unknown", "legend_no_pump", "legend_pump_unknown"]) {
      expect(text(`schematic.${key}`, "pl"), key).not.toBe(`schematic.${key}`);
      expect(text(`schematic.${key}`, "pl"), key).not.toBe(text(`schematic.${key}`, "en"));
    }
    // W35: the no-pump text no longer says that no water is drawn moving, in either language.
    expect(text("schematic.legend_no_pump", "pl")).not.toContain("nie rysuje płynącej wody");
    expect(text("schematic.legend_no_pump", "pl")).not.toContain("Nie wybrano sygnału pompy: wtyczka nie wie");
  });
});

describe("legendWords: the grey entry, the dashes line and the note (W35)", () => {
  const { pump_running: _pump, ...withoutPump } = SIGNALS;
  const NO_PUMP: Installation = { ...TANK, signals: withoutPump };
  const words = (world: World, installation: Installation = TANK) => legendWords(boilerNow(inputsOf(world, installation), true));

  it("shows the usual dashes line and the no-pump note where no pump signal is picked", () => {
    for (const world of [HEATING, HOT_WATER, WAITING, { flame: "unavailable" }, {}] as World[]) {
      const w = words({ ...world, pump: "on" }, NO_PUMP);
      expect(w.moving, JSON.stringify(world)).toBe("schematic.legend_moving");
      expect(w.note, JSON.stringify(world)).toBe("schematic.legend_no_pump");
    }
  });

  it("shows only the note, no dashes line, where the pump signal is not known", () => {
    for (const pump of ["unavailable", "unknown", "", "ON", null]) {
      const w = words({ ...HEATING, pump });
      expect(w.moving, String(pump)).toBeNull();
      expect(w.note, String(pump)).toBe("schematic.legend_pump_unknown");
    }
    // Stale by Signal problems, now.
    const stale = words({ ...HEATING, pump: "on", problems: { pump_running: "stale" } });
    expect(stale).toMatchObject({ moving: null, note: "schematic.legend_pump_unknown" });
  });

  it("shows the dashes line and no note where the pump signal says on or off", () => {
    for (const pump of ["on", "off"]) {
      expect(words({ ...HEATING, pump }), pump).toMatchObject({ moving: "schematic.legend_moving", note: null });
    }
  });

  it("O10: names the relay's note where no pump signal is picked and the settings do not offer one", () => {
    const relay = { ...NO_PUMP, pump_offered: false } as Installation;
    for (const world of [HEATING, HOT_WATER, WAITING, { flame: "unavailable" }, {}] as World[]) {
      const w = words({ ...world, pump: "on" }, relay);
      expect(w.note, JSON.stringify(world)).toBe("schematic.legend_no_pump_relay");
      expect(w.moving, JSON.stringify(world)).toBe("schematic.legend_moving");
    }
    // The settings do offer it (or say nothing): the usual note, as before.
    for (const offered of [true, undefined]) {
      const w = words(HEATING, { ...NO_PUMP, ...(offered === undefined ? {} : { pump_offered: offered }) } as Installation);
      expect(w.note, String(offered)).toBe("schematic.legend_no_pump");
    }
  });

  it("O10: keeps the other pump notes whether or not the settings offer a pump signal", () => {
    const relay = { ...TANK, pump_offered: false } as Installation;
    for (const pump of ["unavailable", "unknown", "", "ON", null]) {
      expect(words({ ...HEATING, pump }, relay), String(pump)).toMatchObject({
        moving: null, note: "schematic.legend_pump_unknown",
      });
    }
    for (const pump of ["on", "off"]) {
      expect(words({ ...HEATING, pump }, relay), pump).toMatchObject({ moving: "schematic.legend_moving", note: null });
    }
  });

  it("keeps the grey entry as it was: not heated where the burner is seen, not seen otherwise", () => {
    for (const installation of [TANK, NO_PUMP]) {
      for (const world of [HEATING, HOT_WATER, WAITING, { flame: "off", dhw: "off", call: "off" }] as World[]) {
        expect(words({ ...world, pump: "on" }, installation).still).toBe("schematic.legend_idle");
      }
      for (const world of [{ flame: "on", dhw: "off", ch: "off" }, { flame: "unavailable", call: "on" }, {}] as World[]) {
        expect(words({ ...world, pump: "on" }, installation).still).toBe("schematic.legend_heat_unknown");
      }
    }
  });
});

describe("the card: the text alternative and the narrow list", () => {
  const aria = (root: ShadowRoot) => root.querySelector(".drawing")?.getAttribute("aria-label");

  it("names only the circuits taking heat, and the boiler's words", async () => {
    const heating = await card({ ...HEATING, pump: "on", calling: A_OPEN });
    expect(aria(heating.root)).toBe("Installation: burning · heating. Circuits taking heat: A.");
    const both = await card({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
    expect(aria(both.root)).toBe("Installation: burning · heating. Circuits taking heat: A, B.");
  });

  it("says none while called with the burner not lit, though the rooms call", async () => {
    const { root } = await card({ ...WAITING, pump: "on", calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
    expect(aria(root)).toBe("Installation: called · the burner is not lit. Circuits taking heat: none.");
  });

  it.each([
    ["the pump reported off", { ...HEATING, pump: "off", calling: A_OPEN }],
    ["the burner lit for what is not reported", { flame: "on", dhw: "off", ch: "off", pump: "on", calling: A_OPEN }],
    ["hot water", { ...HOT_WATER, pump: "on", calling: A_OPEN }],
    ["the rooms not known", { ...HEATING, pump: "on", calling: null }],
  ] as [string, World][])("says none for %s", async (_, world) => {
    const { root } = await card(world);
    expect(aria(root)).toMatch(/Circuits taking heat: none\.$/);
  });

  it("lists each circuit's words in the narrow card, `on` only for a circuit taking heat", async () => {
    const items = async (world: World) => {
      const { root } = await card(world);
      // Each item: the circuit's name and its words (these two circuits have no other detail).
      return [...root.querySelectorAll(".circuits li")].map((li) => ({
        on: li.classList.contains("on"),
        text: (li.textContent ?? "").replace(/\s+/g, " ").trim(),
      }));
    };
    expect(await items({ ...HEATING, pump: "on", calling: A_OPEN })).toEqual([
      { on: true, text: "A takes heat" },
      { on: false, text: "B circulates, no room the plugin sees takes heat" },
    ]);
    expect(await items({ ...WAITING, pump: "on", calling: A_OPEN })).toEqual([
      { on: false, text: "A circulates, not heated now" },
      { on: false, text: "B circulates, no room the plugin sees takes heat" },
    ]);
    expect(await items({ ...HEATING, pump: "off", calling: A_OPEN })).toEqual([
      { on: false, text: "A the plugin does not see whether this circuit takes heat" },
      { on: false, text: "B no room the plugin sees takes heat" },
    ]);
    expect(await items({ ...HEATING, pump: "on", calling: { state: "unknown" } })).toEqual([
      { on: false, text: "A the plugin does not see this circuit's rooms now" },
      { on: false, text: "B the plugin does not see this circuit's rooms now" },
    ]);
    expect(await items({ ...HOT_WATER, pump: "on", calling: A_OPEN })).toEqual([
      { on: false, text: "A takes no heat" },
      { on: false, text: "B takes no heat" },
    ]);
    expect(await items({ ...WAITING, pump: "off", calling: A_OPEN })).toEqual([
      { on: false, text: "A takes no heat" },
      { on: false, text: "B takes no heat" },
    ]);
  });

  it("lights the card's flame only while the flame is on", async () => {
    for (const [world, lit] of [
      [HEATING, true],
      [HOT_WATER, true],
      [{ flame: "on", dhw: "off", ch: "off" }, true],
      [WAITING, false],
      [{ flame: "off", dhw: "on" }, false],
      [{ flame: "unavailable", call: "on" }, false],
    ] as [World, boolean][]) {
      const { root } = await card({ ...world, pump: "on" });
      expect(root.querySelector("svg.flame")?.classList.contains("lit"), JSON.stringify(world)).toBe(lit);
    }
  });
});

describe("the card: a past moment (the Overview's picked moment)", () => {
  const stalePump: World = { ...HEATING, pump: "on", calling: A_OPEN, problems: { pump_running: "stale" } };
  const flowOf = (root: ShadowRoot) => root.querySelector("path.flow")?.getAttribute("d") ?? "";

  it("believes the recorded pump, not today's Signal problems", async () => {
    const past = await card(stalePump, TANK, { past: true });
    expect(flowOf(past.root)).not.toBe("");
    expect(legend(past.root).join(" | ")).not.toContain("not known now");
  });

  it("is not the past by default: today's Signal problems says the pump is stale", async () => {
    const now = await card(stalePump);
    expect(flowOf(now.root)).toBe("");
    const explicit = await card(stalePump, TANK, { past: false });
    expect(flowOf(explicit.root)).toBe("");
  });

  it("ignores today's `unavailable` for the flame on a past moment too", async () => {
    const world: World = { ...HEATING, pump: "on", calling: A_OPEN, problems: { flame: "unavailable" } };
    const past = await card(world, TANK, { past: true });
    expect(past.root.querySelector(".drawing")?.getAttribute("aria-label")).toContain("burning · heating");
    const now = await card(world);
    expect(now.root.querySelector(".drawing")?.getAttribute("aria-label")).toContain("the plugin does not see the burner");
  });

  it("draws the recorded moment per D2: no calling_zones, no signals, no heating_on", async () => {
    // As the recorder keeps them: Calling for heat with its circuits only; no Signal problems.
    const recorded: World = { ...HEATING, pump: "on", calling: rooms(["A"]) };
    const { root } = await card(recorded, TANK, { past: true });
    expect(root.querySelector(".drawing")?.getAttribute("aria-label")).toBe(
      "Installation: burning · heating. Circuits taking heat: A.",
    );
  });
});

describe("the page sends nothing", () => {
  it("calls no service and asks for nothing in any state it draws", async () => {
    const worlds: World[] = [
      { ...HEATING, pump: "on", calling: A_OPEN },
      { ...WAITING, pump: "on", calling: rooms([]) },
      { flame: "unavailable", call: "on", pump: "unavailable" },
      { ...HOT_WATER, pump: "on" },
      {},
    ];
    for (const world of worlds) {
      const { callService, callWS } = await card(world);
      expect(callService).not.toHaveBeenCalled();
      expect(callWS).not.toHaveBeenCalled();
    }
  });
});

describe("the drawing function takes the reading, not a mode", () => {
  it("draws the same from the reading as the view does", () => {
    const world: World = { ...HEATING, pump: "on", calling: A_OPEN };
    const inputs = inputsOf(world, TANK);
    const direct = drawSchematic(TANK, boilerNow(inputs, true));
    expect(direct.paths).toEqual(schematicView(inputs).paths);
    expect(direct.circuits.map((c) => [c.id, c.state, c.active])).toEqual([
      ["A", "heat", true],
      ["B", "bypass", false],
    ]);
  });

  it("keeps its warning colours for a mixing valve closed for safety", () => {
    const MIXER = { ...circuit("M", "mixing_valve", [["climate.m", "underfloor"]]), mixing_drive: "position" as const };
    const installation: Installation = { ...TANK, circuits: [TANK.circuits[0], MIXER] };
    const reading = boilerNow(inputsOf({ ...HEATING, pump: "on", calling: rooms(["A", "M"], ["climate.a", "climate.m"]) }, installation), true);
    const drawn = drawSchematic(installation, reading, new Set(["M"]));
    expect(drawn.paths.valveWarn).toBeTruthy();
  });
});
