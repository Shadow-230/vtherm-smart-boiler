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

  // W45: the boiler's own pipes move with no room device open only while no circuit is known
  // closed — here Control state's `unknown_zones` cannot be read; with it, the W45 tests below.
  it("moves the boiler's own pipes, no circuit, where no room device is open and nothing is known closed (W45)", () => {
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

// ------------------------------------------------------------------------------ W45

// W45 (docs/en/development/plans/plan-w45-boiler-now-no-call.md): once the rooms stop calling. The
// headers' dashes end at the last circuit the water moves into; where every circuit is known
// closed, nothing moves on the heating side and only the pump's green mark says it runs; the boiler
// says "burning · no room calls" or "idle · the pump runs". Written from the plan's rules M1–M4, B1,
// B2 and the table "The states" (rows 1 to 15), not from the code.
describe("W45: the drawing once the rooms stop calling", () => {
  const HELPER = "input_boolean.vt_helper";
  interface W45 extends World {
    control?: Value;
    controlAttributes?: Record<string, unknown>;
    helper?: Value;
  }
  const withHelper = (installation: Installation): Installation => ({ ...installation, heat_demand: HELPER });
  const VT_TANK = withHelper(TANK);

  function statesW45(world: W45): HassEntity[] {
    const states = statesOf(world);
    if (typeof world.control === "string") states.push(entity(ENTITIES.control_state, world.control, world.controlAttributes ?? {}));
    if (typeof world.helper === "string") states.push(entity(HELPER, world.helper));
    return states;
  }
  function inputsW45(world: W45, installation: Installation, language: string, past: boolean): LiveInputs {
    return {
      installation, language,
      states: Object.fromEntries(statesW45(world).map((s) => [s.entity_id, s])),
      t: (key, values) => localize(language, key, values),
      stateText: (e) => e.state,
      ...(past ? { past: true } : {}),
    };
  }
  const drawn = (world: W45, installation: Installation = VT_TANK, language = "en", past = false): Schematic =>
    schematicView(inputsW45(world, installation, language, past));

  /** The burner heating, the pump on, no room calls, every room known, VT's helper off. */
  const NONE: W45 = {
    ...HEATING, pump: "on", call: "off", control: "idle", controlAttributes: { unknown_zones: [] },
    helper: "off", calling: rooms([], []),
  };
  /** Only A's room calls. */
  const A_CALLS: W45 = { ...NONE, call: "on", control: "heating", helper: "on", calling: rooms(["A"], ["climate.a"]) };
  const OUT: Partial<W45> = { flame: "off", dhw: "off", ch: "off", call: "off" };

  const NO_PORT = { left: false, right: false, bottom: false };
  const ports = (v: Schematic) => ({
    left: v.paths.valveOn.includes(THREE_WAY.left),
    right: v.paths.valveOn.includes(THREE_WAY.right),
    bottom: v.paths.valveOn.includes(THREE_WAY.bottom),
  });
  const pumpGreen = (v: Schematic) => v.paths.pumpOn.includes(BOILER_PUMP);
  const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|schematic)\.[a-z_]+/;
  const allText = (v: Schematic) => v.labels.map((l) => l.text).join(" | ");

  const BURNING_NO_CALL = "burning · no room calls";
  const IDLE_PUMP = "idle · the pump runs";

  const numbers = (source: string, pattern: RegExp) => [...source.matchAll(pattern)].map((m) => Number(m[1]));
  /** Where the dashes of the heating side run, and where the whole headers run: the supply header's
   * end, the return header's start, the circuits' supplies and returns with dashes. */
  function reach(v: Schematic) {
    const flow = v.paths.flow;
    return {
      supplyEnd: numbers(flow, /M300 150H([\d.]+)/g)[0] ?? null,
      returnStart: numbers(flow, /M([\d.]+) 470H300/g)[0] ?? null,
      supplies: numbers(flow, /M([\d.]+) 150V/g),
      returns: numbers(flow, /M([\d.]+) \d+V470/g),
      fullSupply: numbers(v.paths.gray + v.paths.red, /M300 150H([\d.]+)/g)[0],
      fullReturn: numbers(v.paths.gray + v.paths.blue, /M([\d.]+) 470H300/g)[0],
    };
  }
  const supplyOf = (v: Schematic, id: string) => circuitOf(v, id).cx - 25;

  describe("the states (rows 1 to 15), as drawn and said", () => {
    it("row 1: a circuit open: heated, the water moves to the last open circuit, the boiler says heating", () => {
      const v = drawn(A_CALLS);
      expect(boilerWords(v)).toBe("burning · heating");
      expect(v.paths.red).not.toBe("");
      expect(v.paths.flow).toMatch(HEADERS_MOVE);
      expect(reach(v).supplyEnd).toBeCloseTo(supplyOf(v, "A"));
      expect(ports(v)).toMatchObject({ left: true, right: true, bottom: false });
      expect(pumpGreen(v)).toBe(true);
      expect(circuitOf(v, "A")).toMatchObject({ active: true, state: "heat" });
    });

    it("row 2: every circuit closed, none calls, VT's helper off: headers heated, nothing moves, pump green, no room calls", () => {
      const v = drawn(NONE);
      expect(boilerWords(v)).toBe(BURNING_NO_CALL);
      expect(v.paths.red).not.toBe(""); // the headers stay heated (M4)
      expect(v.paths.blue).not.toBe("");
      expect(v.paths.flow).toBe("");
      expect(ports(v)).toEqual(NO_PORT);
      expect(pumpGreen(v)).toBe(true);
      expect(v.paths.pumpOff).not.toContain(BOILER_PUMP);
      // The circuits' words stay (M4): the water circulates through no room.
      expect(v.circuits.map((c) => c.state)).toEqual(["bypass", "bypass"]);
    });

    it("row 2, in Polish", () => {
      expect(boilerWords(drawn(NONE, VT_TANK, "pl"))).toBe("pali · żaden pokój nie woła");
    });

    it("row 3: VT's helper not off, or a room calling behind a valve closed for safety: the same, the words 'heating'", () => {
      for (const helper of ["on", "unavailable", "unknown"]) {
        const v = drawn({ ...NONE, helper });
        expect(boilerWords(v), helper).toBe("burning · heating");
        expect(v.paths.flow, helper).toBe("");
        expect(ports(v), helper).toEqual(NO_PORT);
        expect(pumpGreen(v), helper).toBe(true);
        expect(v.paths.red, helper).not.toBe("");
      }
      const M1 = { ...circuit("M1", "mixing_valve", [["climate.m1", "underfloor"]]), mixing_drive: "position" as const };
      const M2 = { ...circuit("M2", "mixing_valve", [["climate.m2", "underfloor"]]), mixing_drive: "position" as const };
      const safety = (id: string) => ({
        circuit: id, drive: "position", target: 32, mixed_water: 48, command: 0, read_back: 0,
        state: "safety", safety: "too_hot", valve_not_closing: false, drive_failed: false,
      });
      const mixers: Installation = { ...VT_TANK, circuits: [M1, M2] };
      const world: W45 = {
        ...NONE, calling: rooms(["M1", "M2"], ["climate.m1", "climate.m2"]),
        controlAttributes: { unknown_zones: [], mixing_circuits: [safety("M1"), safety("M2")] },
      };
      const v = drawn(world, mixers);
      expect(boilerWords(v)).toBe("burning · heating");
      expect(v.paths.flow).toBe("");
      expect(ports(v)).toEqual(NO_PORT);
      expect(pumpGreen(v)).toBe(true);
      // Also with the rooms not known: the closed valves still let no water in.
      expect(drawn({ ...world, calling: null }, mixers).paths.flow).toBe("");
    });

    it("row 4: none open, one not known — a split room calls alone, or a room is not known: the headers move to the last circuit", () => {
      const split: Installation = withHelper({
        ...TANK,
        circuits: [
          circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.x", "radiator"]]),
          circuit("other", "unmixed_shared", [["climate.x", "radiator"]]),
        ],
      });
      const splitting = drawn({ ...NONE, calling: rooms(["main", "other"], ["climate.x"]) }, split);
      const unknown = drawn({ ...NONE, controlAttributes: { unknown_zones: ["climate.c"] } });
      for (const [name, v, last] of [["split", splitting, "other"], ["unknown room", unknown, "B"]] as const) {
        const r = reach(v);
        expect(r.supplyEnd, name).toBeCloseTo(supplyOf(v, last));
        expect(r.supplyEnd, name).toBeCloseTo(r.fullSupply);
        expect(r.returnStart, name).toBeCloseTo(r.fullReturn);
        expect(r.supplies, name).toEqual([]);
        expect(boilerWords(v), name).toBe("burning · heating");
        expect(ports(v).right, name).toBe(true);
        expect(pumpGreen(v), name).toBe(true);
        expect(v.paths.red, name).not.toBe("");
      }
    });

    it("row 4: a room in its grace period (Calling for heat 1, both lists empty, the room in unknown_zones): the headers move, 'burning · heating'", () => {
      const grace: W45 = {
        ...NONE,
        calling: { state: "1", circuits: [], zones: [] },
        controlAttributes: { unknown_zones: ["climate.a"] },
      };
      for (const language of ["en", "pl"]) {
        const v = drawn(grace, VT_TANK, language);
        const r = reach(v);
        // The dashes run to the installation's last circuit, as before W45.
        expect(r.supplyEnd, language).toBeCloseTo(supplyOf(v, "B"));
        expect(r.supplyEnd, language).toBeCloseTo(r.fullSupply);
        expect(r.returnStart, language).toBeCloseTo(r.fullReturn);
        expect(r.supplies, language).toEqual([]);
        expect(ports(v).right, language).toBe(true);
        expect(pumpGreen(v), language).toBe(true);
        expect(v.paths.red, language).not.toBe("");
        expect(allText(v), language).not.toMatch(NEVER);
      }
      expect(boilerWords(drawn(grace))).toBe("burning · heating");
      expect(boilerWords(drawn(grace, VT_TANK, "pl"))).toBe(localize("pl", "schematic.burning_heating"));
      expect(boilerWords(drawn(grace))).not.toBe(BURNING_NO_CALL);
    });

    it("row 5: no room known, or Monitoring only: as row 4", () => {
      const monitoring = withHelper({ ...TANK, entities: { boiler_called: ENTITIES.boiler_called, signal_problems: ENTITIES.signal_problems } });
      for (const [name, v] of [
        ["Calling for heat missing", drawn({ ...NONE, calling: null })],
        ["Calling for heat unavailable", drawn({ ...NONE, calling: { state: "unavailable" } })],
        ["monitoring only", drawn({ ...HEATING, pump: "on", call: "off", helper: "off" }, monitoring)],
      ] as const) {
        const r = reach(v);
        expect(r.supplyEnd, name).toBeCloseTo(r.fullSupply);
        expect(boilerWords(v), name).toBe("burning · heating");
        expect(ports(v).right, name).toBe(true);
        expect(pumpGreen(v), name).toBe(true);
      }
    });

    it("row 6: the pump stands, or its signal is not known: heated, nothing moves, grey; the words by the rooms", () => {
      const cases: [string, W45, string][] = [
        ["no room calls", NONE, BURNING_NO_CALL],
        ["a room calls", A_CALLS, "burning · heating"],
        ["rooms not known", { ...NONE, calling: null }, "burning · heating"],
        ["helper on", { ...NONE, helper: "on" }, "burning · heating"],
      ];
      for (const pump of ["off", "unavailable", "unknown", "", "ON", null]) {
        for (const [name, world, words] of cases) {
          const v = drawn({ ...world, pump });
          const where = `${name}, pump ${String(pump)}`;
          expect(boilerWords(v), where).toBe(words);
          expect(v.paths.flow, where).toBe("");
          expect(ports(v), where).toEqual(NO_PORT);
          expect(v.paths.pumpOn, where).not.toContain(BOILER_PUMP);
          expect(v.paths.pumpOff, where).toContain(BOILER_PUMP);
          expect(v.paths.red, where).not.toBe("");
        }
      }
    });

    it("row 7: hot water: the heating side still and grey, the tank's loop as before, with every room state", () => {
      for (const world of [NONE, A_CALLS, { ...NONE, calling: null }, { ...NONE, helper: "on" }, { ...NONE, controlAttributes: { unknown_zones: ["climate.a"] } }]) {
        const v = drawn({ ...world, flame: "on", dhw: "on", ch: "off" });
        const where = JSON.stringify(world.calling);
        expect(boilerWords(v), where).toBe("burning · hot water");
        expect(v.paths.coilOn, where).not.toBe("");
        expect(v.paths.flow, where).toContain(v.paths.coilOn);
        expect(v.paths.flow, where).not.toMatch(HEADERS_MOVE);
        expect(v.paths.flow, where).not.toMatch(RETURN_MOVES);
        expect(ports(v), where).toEqual({ left: true, right: false, bottom: true });
        expect(pumpGreen(v), where).toBe(true);
        expect(v.paths.red.includes("M300 150H"), where).toBe(false);
        expect(v.circuits.every((c) => c.state === "none"), where).toBe(true);
      }
    });

    it("row 8: lit for what is not reported, the pump on, the valve known to stand to heating: unheated, moves as 1, 2 or 4", () => {
      const lit = { flame: "on", dhw: "off", ch: "off" };
      const closed = drawn({ ...NONE, ...lit });
      expect(boilerWords(closed)).toBe("burning · heating or hot water not reported");
      expect(closed.paths.flow).toBe("");
      expect(pumpGreen(closed)).toBe(true);
      expect(closed.paths.red).toBe(""); // unheated
      const open = drawn({ ...A_CALLS, ...lit });
      expect(reach(open).supplyEnd).toBeCloseTo(supplyOf(open, "A"));
      expect(open.paths.red).toBe("");
      const unknown = drawn({ ...NONE, ...lit, calling: null });
      expect(reach(unknown).supplyEnd).toBeCloseTo(reach(unknown).fullSupply);
    });

    it("row 9: called, the burner not lit, the pump on: unheated, moves as 1, 2 or 4", () => {
      const waiting = { flame: "off", dhw: "off", ch: "off", call: "on" };
      const closed = drawn({ ...NONE, ...waiting });
      expect(boilerWords(closed)).toBe("called · the burner is not lit");
      expect(closed.paths.flow).toBe("");
      expect(pumpGreen(closed)).toBe(true);
      expect(heatedPaths(closed)).toBe("");
      const open = drawn({ ...A_CALLS, ...waiting });
      expect(boilerWords(open)).toBe("called · the burner is not lit");
      expect(reach(open).supplyEnd).toBeCloseTo(supplyOf(open, "A"));
      expect(heatedPaths(open)).toBe("");
      const unknown = drawn({ ...NONE, ...waiting, calling: null });
      expect(reach(unknown).supplyEnd).toBeCloseTo(reach(unknown).fullSupply);
    });

    it("row 10: not called, the pump on, some room calls: 'idle · the pump runs', the water moves into the open circuit", () => {
      const v = drawn({ ...A_CALLS, ...OUT });
      expect(boilerWords(v)).toBe(IDLE_PUMP);
      expect(heatedPaths(v)).toBe("");
      expect(reach(v).supplyEnd).toBeCloseTo(supplyOf(v, "A"));
      expect(pumpGreen(v)).toBe(true);
      expect(ports(v).right).toBe(true);
      const split = drawn({ ...NONE, ...OUT, calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
      expect(boilerWords(split)).toBe(IDLE_PUMP);
      expect(reach(split).supplyEnd).toBeCloseTo(reach(split).fullSupply);
    });

    it("row 11: not called, the pump on, none calls: the same words, nothing moves, the pump green; rooms not known: as 4", () => {
      const v = drawn({ ...NONE, ...OUT });
      expect(boilerWords(v)).toBe(IDLE_PUMP);
      expect(v.paths.flow).toBe("");
      expect(ports(v)).toEqual(NO_PORT);
      expect(pumpGreen(v)).toBe(true);
      expect(heatedPaths(v)).toBe("");
      const unknown = drawn({ ...NONE, ...OUT, calling: null });
      expect(boilerWords(unknown)).toBe(IDLE_PUMP);
      expect(reach(unknown).supplyEnd).toBeCloseTo(reach(unknown).fullSupply);
      expect(heatedPaths(unknown)).toBe("");
    });

    it("row 11, in Polish", () => {
      expect(boilerWords(drawn({ ...NONE, ...OUT }, VT_TANK, "pl"))).toBe("stoi · pompa pracuje");
    });

    it("row 12: not called, the pump stands, is not known, or no signal is picked: 'idle', nothing moves, the pump grey", () => {
      const { pump_running: _pump, ...withoutPump } = SIGNALS;
      const noSignal = withHelper({ ...TANK, signals: withoutPump });
      for (const world of [NONE, A_CALLS, { ...NONE, calling: null }]) {
        for (const pump of ["off", "unavailable", "unknown", "", null]) {
          const v = drawn({ ...world, ...OUT, pump });
          expect(boilerWords(v), String(pump)).toBe("idle");
          expect(v.paths.flow, String(pump)).toBe("");
          expect(v.paths.pumpOn, String(pump)).not.toContain(BOILER_PUMP);
        }
        const v = drawn({ ...world, ...OUT, pump: "on" }, noSignal);
        expect(boilerWords(v)).toBe("idle");
        expect(v.paths.flow).toBe("");
        expect(v.paths.pumpOn).not.toContain(BOILER_PUMP);
        expect(v.paths.pumpOff).toContain(BOILER_PUMP);
      }
    });

    it("row 14: hot water on, the burner out: the words as before, the heating side still, the tank's loop as before", () => {
      for (const world of [NONE, A_CALLS]) {
        const v = drawn({ ...world, flame: "off", dhw: "on", ch: "off", call: "off" });
        expect(boilerWords(v)).toBe("hot water · the burner is not lit");
        expect(v.paths.flow).toContain(v.paths.coilOff);
        expect(v.paths.flow).not.toMatch(HEADERS_MOVE);
        expect(ports(v).right).toBe(false);
        expect(v.paths.coilOn).toBe("");
      }
    });

    it("row 15: the burner not seen, the pump on, the valve known to stand to heating: the words as today, moves as 1, 2 or 4", () => {
      const noFlame = withHelper({ ...TANK, signals: { dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active, pump_running: SIGNALS.pump_running } });
      for (const [name, world, installation] of [
        ["flame unavailable", { ...NONE, flame: "unavailable", call: "off" }, VT_TANK],
        ["flame unknown, called", { ...NONE, flame: "unknown", call: "on" }, VT_TANK],
        ["no flame signal", { ...NONE, flame: undefined, call: "off" }, noFlame],
      ] as [string, W45, Installation][]) {
        const closed = drawn(world, installation);
        const words = boilerWords(closed);
        expect(words, name).not.toBe(BURNING_NO_CALL);
        expect(words, name).not.toBe(IDLE_PUMP);
        expect(words, name).toBe(world.call === "on" ? "called · the plugin does not see the burner" : "the plugin does not see the burner");
        expect(closed.paths.flow, name).toBe("");
        expect(pumpGreen(closed), name).toBe(true);
        const open = drawn({ ...world, calling: rooms(["A"], ["climate.a"]) }, installation);
        expect(reach(open).supplyEnd, name).toBeCloseTo(supplyOf(open, "A"));
        expect(boilerWords(open), name).toBe(words);
        const unknown = drawn({ ...world, calling: null }, installation);
        expect(reach(unknown).supplyEnd, name).toBeCloseTo(reach(unknown).fullSupply);
      }
    });
  });

  describe("M1: where the dashes end", () => {
    const THREE: Installation = withHelper({
      ...TANK,
      circuits: [
        circuit("A", "unmixed_shared", [["climate.a", "radiator"]]),
        circuit("B", "unmixed_shared", [["climate.b", "radiator"]]),
        circuit("C", "unmixed_shared", [["climate.c", "radiator"]]),
      ],
    });
    const open = (...ids: string[]): W45 => ({
      ...NONE,
      calling: rooms(ids, ids.map((id) => `climate.${id.toLowerCase()}`)),
    });
    const sx = (v: Schematic, id: string) => supplyOf(v, id);

    it("ends at the first circuit where only it is open: the others still", () => {
      const v = drawn(open("A"), THREE);
      const r = reach(v);
      expect(r.supplyEnd).toBeCloseTo(sx(v, "A"));
      expect(r.fullSupply).toBeCloseTo(sx(v, "C"));
      expect(r.supplyEnd).toBeLessThan(r.fullSupply);
      expect(r.supplies).toEqual([r.supplyEnd]);
      expect(r.returns).toHaveLength(1);
      expect(r.returnStart).toBeCloseTo(r.returns[0]);
      expect(r.returnStart).toBeLessThan(r.fullReturn);
    });

    it("ends at the middle one where only it is open: the headers pass the first, which stays still", () => {
      const v = drawn(open("B"), THREE);
      const r = reach(v);
      expect(r.supplyEnd).toBeCloseTo(sx(v, "B"));
      expect(r.supplyEnd).toBeGreaterThan(sx(v, "A"));
      expect(r.supplyEnd).toBeLessThan(r.fullSupply);
      expect(r.supplies).toEqual([r.supplyEnd]);
      expect(r.returnStart).toBeLessThan(r.fullReturn);
    });

    it("runs to the last one where only it is open, passing the closed ones, which stay still", () => {
      const v = drawn(open("C"), THREE);
      const r = reach(v);
      expect(r.supplyEnd).toBeCloseTo(sx(v, "C"));
      expect(r.supplyEnd).toBeCloseTo(r.fullSupply);
      expect(r.returnStart).toBeCloseTo(r.fullReturn);
      expect(r.supplies).toEqual([sx(v, "C")]);
      expect(r.returns).toHaveLength(1);
    });

    it("runs to the last where the first and the last are open, the middle one still", () => {
      const v = drawn(open("A", "C"), THREE);
      const r = reach(v);
      expect(r.supplyEnd).toBeCloseTo(sx(v, "C"));
      expect(r.supplies).toHaveLength(2);
      expect(r.supplies[0]).toBeCloseTo(sx(v, "A"));
      expect(r.supplies[1]).toBeCloseTo(sx(v, "C"));
      expect(r.returns).toHaveLength(2);
    });

    it("runs to the last where all are open, and ends at the middle where the first two are", () => {
      const all = reach(drawn(open("A", "B", "C"), THREE));
      expect(all.supplies).toHaveLength(3);
      expect(all.supplyEnd).toBeCloseTo(all.fullSupply);
      const v = drawn(open("A", "B"), THREE);
      expect(reach(v).supplyEnd).toBeCloseTo(sx(v, "B"));
    });

    it("draws no dashes where none is open and all are known closed; to the last where one is not known", () => {
      expect(drawn(open(), THREE).paths.flow).toBe("");
      const v = drawn({ ...NONE, controlAttributes: { unknown_zones: ["climate.a"] } }, THREE);
      const r = reach(v);
      expect(r.supplyEnd).toBeCloseTo(sx(v, "C"));
      expect(r.supplies).toEqual([]);
      expect(r.returns).toEqual([]);
    });

    it("is the same on the unheated water: waiting or idle with the pump on", () => {
      for (const out of [{ flame: "off", ch: "off", call: "on" }, OUT] as Partial<W45>[]) {
        const v = drawn({ ...open("B"), ...out }, THREE);
        expect(reach(v).supplyEnd, JSON.stringify(out)).toBeCloseTo(sx(v, "B"));
        expect(heatedPaths(v), JSON.stringify(out)).toBe("");
      }
    });

    it("ends at the circuit behind a mixer or a thermostatic valve (its own pump) as at a direct one", () => {
      // TANK: A is straight from the boiler, B an underfloor loop behind a thermostatic valve.
      const onlyA = drawn(open("A"), VT_TANK);
      expect(reach(onlyA).supplyEnd).toBeCloseTo(supplyOf(onlyA, "A"));
      expect(reach(onlyA).supplyEnd).toBeLessThan(reach(onlyA).fullSupply);
      const onlyB = drawn({ ...NONE, calling: rooms(["B"], ["climate.c"]) }, VT_TANK);
      expect(reach(onlyB).supplyEnd).toBeCloseTo(supplyOf(onlyB, "B"));
      expect(reach(onlyB).supplyEnd).toBeCloseTo(reach(onlyB).fullSupply);
      expect(reach(onlyB).supplies).toEqual([supplyOf(onlyB, "B")]);
    });

    it("ends at a circuit that feeds both kinds as at the others", () => {
      const BOTH: Installation = withHelper({
        ...TANK,
        circuits: [
          circuit("A", "unmixed_shared", [["climate.a", "radiator"]]),
          circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.d", "radiator"]]),
        ],
      });
      const first = drawn({ ...NONE, calling: rooms(["A"], ["climate.a"]) }, BOTH);
      expect(reach(first).supplyEnd).toBeCloseTo(supplyOf(first, "A"));
      expect(reach(first).supplyEnd).toBeLessThan(reach(first).fullSupply);
      const last = drawn({ ...NONE, calling: rooms(["main"], ["climate.f", "climate.d"]) }, BOTH);
      expect(reach(last).supplyEnd).toBeCloseTo(supplyOf(last, "main"));
      expect(reach(last).supplyEnd).toBeCloseTo(reach(last).fullSupply);
      expect(reach(last).supplies).toEqual([supplyOf(last, "main")]);
      expect(reach(last).returns).toHaveLength(1);
      // Both closed: nothing at all.
      expect(drawn(NONE, BOTH).paths.flow).toBe("");
    });

    it("draws one circuit's headers to it where it is open, and nothing where it is closed", () => {
      const ONE: Installation = withHelper({ ...TANK, circuits: [circuit("A", "unmixed_shared", [["climate.a", "radiator"]])] });
      const open1 = drawn({ ...NONE, calling: rooms(["A"], ["climate.a"]) }, ONE);
      expect(reach(open1).supplyEnd).toBeCloseTo(supplyOf(open1, "A"));
      expect(reach(open1).supplyEnd).toBeCloseTo(reach(open1).fullSupply);
      expect(drawn(NONE, ONE).paths.flow).toBe("");
    });

    it("ends alike with a combi and with a boiler without hot water", () => {
      for (const boiler of [
        { type: "combi", dhw: "combi", condensing: true },
        { type: "single", dhw: "none", condensing: true },
      ]) {
        const installation = { ...THREE, boiler } as Installation;
        const v = drawn(open("A"), installation);
        expect(reach(v).supplyEnd, boiler.type).toBeCloseTo(sx(v, "A"));
        expect(reach(v).supplyEnd, boiler.type).toBeLessThan(reach(v).fullSupply);
        expect(drawn(open(), installation).paths.flow, boiler.type).toBe("");
        expect(pumpGreen(drawn(open(), installation)), boiler.type).toBe(true);
      }
    });

    it("draws a circuit named that does not exist, named twice, or out of order, as the circuits that do", () => {
      const ghost = drawn({ ...NONE, calling: rooms(["ghost", "ghost"], []) }, THREE);
      expect(ghost.paths.flow).toBe("");
      const reordered = drawn({ ...NONE, calling: rooms(["C", "A", "A"], ["climate.a", "climate.c"]) }, THREE);
      expect(reach(reordered).supplies).toHaveLength(2);
      expect(reach(reordered).supplyEnd).toBeCloseTo(supplyOf(reordered, "C"));
    });

    it("draws an installation without circuits without failing", () => {
      const none = withHelper({ ...TANK, circuits: [] });
      for (const world of [NONE, { ...NONE, calling: null }, A_CALLS]) {
        expect(() => drawn(world, none)).not.toThrow();
        const v = drawn(world, none);
        expect(allText(v)).not.toMatch(NEVER);
      }
    });
  });

  describe("M2, M3: ports and the pump's mark", () => {
    it("draws no port of the three-way valve green where every circuit is known closed, also with a bypass or low-loss header ticked", () => {
      // The page does not read these settings (the plugin keeps `bypass` in its boiler settings,
      // and the page's installation need not carry it): they must change nothing here.
      for (const extra of [{}, { bypass: true }, { low_loss_header: true }, { hydraulic_separator: true }] as Record<string, unknown>[]) {
        const v = drawn(NONE, { ...VT_TANK, boiler: { ...VT_TANK.boiler, ...extra } } as Installation);
        expect(ports(v), JSON.stringify(extra)).toEqual(NO_PORT);
        expect(v.paths.flow, JSON.stringify(extra)).toBe("");
        expect(pumpGreen(v), JSON.stringify(extra)).toBe(true);
      }
    });

    it("keeps the boiler's pump green with a signal on, whatever else", () => {
      for (const world of [NONE, A_CALLS, { ...NONE, ...OUT }, { ...NONE, calling: null }, { ...NONE, flame: "unavailable" }]) {
        expect(pumpGreen(drawn({ ...world, pump: "on" })), JSON.stringify(world)).toBe(true);
      }
    });

    it("no pump signal picked, burning, every circuit closed: no dashes, no port green, the pump still green", () => {
      const { pump_running: _pump, ...withoutPump } = SIGNALS;
      const noPump = withHelper({ ...TANK, signals: withoutPump });
      const v = drawn(NONE, noPump);
      expect(v.paths.flow).toBe("");
      expect(ports(v)).toEqual(NO_PORT);
      expect(pumpGreen(v)).toBe(true);
      expect(boilerWords(v)).toBe(BURNING_NO_CALL);
      // With a room open it moves as in W35, to that circuit.
      const open = drawn({ ...NONE, calling: rooms(["A"], ["climate.a"]) }, noPump);
      expect(reach(open).supplyEnd).toBeCloseTo(supplyOf(open, "A"));
      expect(ports(open).right).toBe(true);
      expect(pumpGreen(open)).toBe(true);
      // Burning for hot water: the pump's mark is green, the loop moves.
      const hot = drawn({ ...NONE, dhw: "on" }, noPump);
      expect(pumpGreen(hot)).toBe(true);
      expect(hot.paths.flow).toContain(hot.paths.coilOn);
      // The burner out: grey, and the words "idle", never the pump's.
      const out = drawn({ ...NONE, ...OUT }, noPump);
      expect(pumpGreen(out)).toBe(false);
      expect(boilerWords(out)).toBe("idle");
    });

    it("keeps a combi's tap and the tank's loop as before with every room state", () => {
      const COMBI_VT = withHelper(COMBI);
      for (const world of [NONE, A_CALLS, { ...NONE, calling: null }]) {
        const hot = drawn({ ...world, flame: "on", dhw: "on", ch: "off" }, COMBI_VT);
        expect(hot.paths.flow).toContain("M60 300H30");
        expect(hot.paths.flow).not.toMatch(HEADERS_MOVE);
        expect(pumpGreen(hot)).toBe(true);
        expect(boilerWords(hot)).toBe("burning · hot water");
      }
    });
  });

  describe("a past moment", () => {
    it("never says no room calls, nor the pump's words from today's states; the recorded circuits decide the dashes", () => {
      // As the recorder keeps them: no unknown_zones, no VT helper's state.
      const recorded: W45 = { ...HEATING, pump: "on", call: "off", calling: rooms([]) };
      const v = drawn(recorded, VT_TANK, "en", true);
      expect(boilerWords(v)).toBe("burning · heating");
      expect(v.paths.flow).toBe("");
      expect(pumpGreen(v)).toBe(true);
      // Today's attributes in the entity of a past moment: the words are still not said.
      const today = drawn({ ...NONE }, VT_TANK, "en", true);
      expect(boilerWords(today)).toBe("burning · heating");
      expect(today.paths.flow).toBe("");
      const open = drawn({ ...recorded, calling: rooms(["A"]) }, VT_TANK, "en", true);
      expect(reach(open).supplyEnd).toBeCloseTo(supplyOf(open, "A"));
    });
  });

  describe("negative: the words 'no room calls' and 'the pump runs' are never said on wrong or missing input", () => {
    const burningNoCall = (v: Schematic) => allText(v).includes(BURNING_NO_CALL);
    const idlePump = (v: Schematic) => allText(v).includes(IDLE_PUMP);

    it("never says 'no room calls' where VT's helper is on, unavailable, unknown, any other word, missing or not picked", () => {
      for (const helper of ["on", "unavailable", "unknown", "maybe", "OFF", "", "0", null]) {
        const v = drawn({ ...NONE, helper });
        expect(burningNoCall(v), String(helper)).toBe(false);
        expect(allText(v), String(helper)).not.toMatch(NEVER);
      }
      for (const picked of [undefined, null, "", 3]) {
        const installation = { ...TANK, ...(picked === undefined ? {} : { heat_demand: picked }) } as unknown as Installation;
        expect(burningNoCall(drawn(NONE, installation)), String(picked)).toBe(false);
      }
    });

    it("never says it where Calling for heat is missing, no number, negative or above 0, or the lists are not empty lists", () => {
      const lists = (circuits: unknown, zones: unknown) => ({ state: "0", circuits, zones });
      for (const calling of [
        null, { state: "unknown" }, { state: "unavailable" }, { state: "" }, { state: "NaN" }, { state: "abc" },
        { state: "-1", circuits: [], zones: [] }, { state: "1", circuits: [], zones: [] }, { state: "2", circuits: ["A"], zones: ["climate.a"] },
        lists(["A"], []), lists([], ["climate.a"]), lists(undefined, []), lists([], undefined), lists("A", []), lists([], "x"),
        lists(null, []), lists({}, []), lists([], {}), lists(0, 0),
      ] as unknown[]) {
        const v = drawn({ ...NONE, calling: calling as never });
        expect(burningNoCall(v), JSON.stringify(calling)).toBe(false);
        expect(allText(v), JSON.stringify(calling)).not.toMatch(NEVER);
      }
    });

    it("never says it where unknown_zones holds a room, is missing, null, a string or an object, or Control state is missing or unavailable", () => {
      for (const value of [["climate.a"], undefined, null, "climate.a", { a: 1 }, 0, true]) {
        const attributes = value === undefined ? {} : { unknown_zones: value };
        expect(burningNoCall(drawn({ ...NONE, controlAttributes: attributes })), JSON.stringify(value)).toBe(false);
      }
      expect(burningNoCall(drawn({ ...NONE, control: null }))).toBe(false);
      expect(burningNoCall(drawn({ ...NONE, control: "unavailable" }))).toBe(false);
    });

    it("keeps the dashes where a list K needs is missing or no list: no circuit is known closed", () => {
      for (const circuits of [undefined, "A", null, { A: true }, 7]) {
        const calling = { state: "0", zones: [], ...(circuits === undefined ? {} : { circuits }) };
        const v = drawn({ ...NONE, calling });
        expect(reach(v).supplyEnd, JSON.stringify(circuits)).toBeCloseTo(reach(v).fullSupply);
      }
      for (const value of [undefined, null, "climate.a", { a: 1 }, 0]) {
        const attributes = value === undefined ? {} : { unknown_zones: value };
        const v = drawn({ ...NONE, controlAttributes: attributes });
        expect(reach(v).supplyEnd, JSON.stringify(value)).toBeCloseTo(reach(v).fullSupply);
      }
      expect(reach(drawn({ ...NONE, control: null })).supplyEnd).toBeCloseTo(reach(drawn({ ...NONE, control: null })).fullSupply);
    });

    it("never says 'the pump runs' where the pump signal is off, not picked, unavailable, unknown, stale or shared", () => {
      const { pump_running: _pump, ...withoutPump } = SIGNALS;
      for (const pump of ["off", "unavailable", "unknown", "", "ON", null]) {
        for (const world of [NONE, A_CALLS]) expect(idlePump(drawn({ ...world, ...OUT, pump })), String(pump)).toBe(false);
      }
      expect(idlePump(drawn({ ...NONE, ...OUT }, withHelper({ ...TANK, signals: withoutPump })))).toBe(false);
      expect(idlePump(drawn({ ...NONE, ...OUT, problems: { pump_running: "stale" } }))).toBe(false);
      const shared = withHelper({ ...TANK, signals: { ...SIGNALS, ch_active: SIGNALS.pump_running } });
      expect(idlePump(drawn({ ...NONE, ...OUT }, shared))).toBe(false);
    });

    it("never says 'the pump runs' while the burner burns, is called, heats hot water or is not seen", () => {
      for (const world of [
        NONE, { ...NONE, flame: "off", call: "on" }, { ...NONE, flame: "on", dhw: "on" }, { ...NONE, flame: "off", dhw: "on" },
        { ...NONE, flame: "unavailable" }, { ...NONE, flame: "on", dhw: "off", ch: "off" },
      ] as W45[]) {
        expect(idlePump(drawn(world)), JSON.stringify(world)).toBe(false);
      }
    });

    it("draws and says everything without a raw key, NaN or undefined, in both languages, with junk in every new input", () => {
      const junk: W45[] = [
        { ...NONE, helper: "garbage", controlAttributes: { unknown_zones: { x: NaN } } },
        { ...NONE, calling: { state: "0", circuits: [null, 3, {}], zones: [undefined] } as never },
        { ...NONE, controlAttributes: { unknown_zones: [null, 7, {}] } },
        { ...NONE, controlAttributes: { unknown_zones: [], mixing_circuits: "x" } },
        { ...NONE, ...OUT, pump: "on", calling: { state: "NaN" } },
      ];
      for (const language of ["en", "pl"]) {
        for (const world of junk) {
          const v = drawn(world, VT_TANK, language);
          expect(allText(v), JSON.stringify(world)).not.toMatch(NEVER);
        }
      }
    });
  });

  describe("the card sends nothing", () => {
    it("calls no service and asks for nothing in the new states", async () => {
      for (const world of [NONE, { ...NONE, ...OUT }, A_CALLS, { ...NONE, calling: null }]) {
        const callService = vi.fn(() => {
          throw new Error("the page must send nothing");
        });
        const callWS = vi.fn(() => {
          throw new Error("the page must ask for nothing here");
        });
        const hass = {
          language: "en",
          locale: { language: "en" },
          states: Object.fromEntries(statesW45(world).map((s) => [s.entity_id, s])),
          callService,
          callWS,
        } as unknown as HomeAssistant;
        const element = new SmartBoilerSchematic() as SmartBoilerSchematic & { updateComplete: Promise<boolean> };
        element.hass = hass;
        element.installation = VT_TANK;
        document.body.append(element);
        await element.updateComplete;
        expect(callService).not.toHaveBeenCalled();
        expect(callWS).not.toHaveBeenCalled();
        const aria = element.shadowRoot?.querySelector(".drawing")?.getAttribute("aria-label") ?? "";
        expect(aria).not.toMatch(NEVER);
      }
    });
  });

  describe("the legend's no-pump text (The texts)", () => {
    it("says the water is drawn into the circuits where a room is open, or for hot water, in both languages", () => {
      const en = text("schematic.legend_no_pump");
      const relay = text("schematic.legend_no_pump_relay");
      for (const own of [en, relay]) {
        expect(own).toContain("No pump signal: water moves only while the burner burns, to circuits with an open room or to hot water, if the page knows which.");
        expect(own).not.toContain("water is drawn moving while the burner burns");
      }
      expect(en).toContain("Pick one in Settings → Heating and circuits → Pump running (Advanced settings).");
      expect(relay).toContain("For a relay, Advanced settings offer Pump running once you read the boiler through another integration.");
      const pl = text("schematic.legend_no_pump", "pl");
      const plRelay = text("schematic.legend_no_pump_relay", "pl");
      for (const own of [pl, plRelay]) {
        expect(own).toContain("Brak sygnału pompy: woda płynie tylko, gdy palnik pali: do obiegów z otwartym pokojem lub na c.w.u., jeśli wiadomo, dokąd.");
        expect(own).not.toContain("woda płynie na rysunku, gdy palnik pali");
      }
      expect(pl).toContain("Wybierz go w Ustawieniach → Ogrzewanie i obiegi → Pompa pracuje (Ustawienia zaawansowane).");
    });

    it("has the two new boiler texts in both languages, plain and not the key", () => {
      expect(text("schematic.burning_no_call")).toBe(BURNING_NO_CALL);
      expect(text("schematic.idle_pump")).toBe(IDLE_PUMP);
      expect(text("schematic.burning_no_call", "pl")).toBe("pali · żaden pokój nie woła");
      expect(text("schematic.idle_pump", "pl")).toBe("stoi · pompa pracuje");
    });
  });

  // W46 (docs/en/development/plans/plan-w46-vt-off-hold-reason.md): while VT's "off" is held, Control
  // state's reasons say `vt_off_held`. The drawing reads the reasons nowhere: B1's words come from the
  // readings of Calling for heat, its lists, the rooms known and VT's helper, whatever the reasons say.
  describe("W46: the drawing does not read Control state's reasons", () => {
    /** The hold as the plugin shows it: Control state heating, the Heat call on, VT's helper off,
     * no room calling, the burner lit. */
    const HOLD: W45 = { ...NONE, call: "on", control: "heating", helper: "off" };
    const withReasons = (world: W45, reasons: unknown): W45 => ({
      ...world,
      controlAttributes: { ...world.controlAttributes, ...(reasons === undefined ? {} : { reasons }) },
    });
    const REASONS: [string, unknown][] = [
      ["vt_off_held", ["outdoor_sensor", "vt_off_held"]],
      ["demand", ["outdoor_sensor", "demand"]],
      ["none", undefined],
      ["empty", []],
      ["a code of a newer plugin", ["a_code_of_a_newer_plugin"]],
      ["not a list", "vt_off_held"],
      ["null", null],
      ["a number", 7],
      ["junk in the list", [null, 1, {}, "vt_off_held"]],
    ];

    it("says 'burning · no room calls' for the hold, with the reason vt_off_held, demand or none", () => {
      for (const [name, reasons] of REASONS) {
        const v = drawn(withReasons(HOLD, reasons));
        expect(boilerWords(v), name).toBe(BURNING_NO_CALL);
        expect(allText(v), name).not.toMatch(NEVER);
      }
    });

    it("draws the hold alike whatever the reasons say: the same words, water, pump and ports", () => {
      const reference = drawn(withReasons(HOLD, undefined));
      for (const [name, reasons] of REASONS) {
        const v = drawn(withReasons(HOLD, reasons));
        expect(v.labels.map((l) => l.text), name).toEqual(reference.labels.map((l) => l.text));
        expect(v.paths, name).toEqual(reference.paths);
        expect(v.circuits, name).toEqual(reference.circuits);
      }
    });

    it("says the same in Polish, from the plugin's own words, with no key", () => {
      for (const [name, reasons] of REASONS) {
        const v = drawn(withReasons(HOLD, reasons), VT_TANK, "pl");
        expect(boilerWords(v), name).toBe("pali · żaden pokój nie woła");
        expect(allText(v), name).not.toMatch(NEVER);
      }
    });

    it("does not say 'no room calls' where a room calls, whatever the reasons say", () => {
      for (const [name, reasons] of REASONS) {
        const calling = withReasons({ ...A_CALLS, helper: "off" }, reasons);
        expect(boilerWords(drawn(calling)), name).not.toBe(BURNING_NO_CALL);
      }
    });

    it("does not take the reason vt_off_held for VT calling: the helper's state decides, not the reason", () => {
      for (const helper of ["on", "unavailable", "unknown"]) {
        const v = drawn(withReasons({ ...HOLD, helper }, ["outdoor_sensor", "vt_off_held"]));
        expect(boilerWords(v), helper).toBe("burning · heating");
      }
    });

    it("draws the same where the reasons are told and where the rooms are not known", () => {
      const unknown = { ...HOLD, controlAttributes: { unknown_zones: ["climate.a"], reasons: ["vt_off_held"] } };
      const without = { ...HOLD, controlAttributes: { unknown_zones: ["climate.a"] } };
      expect(boilerWords(drawn(unknown))).toBe(boilerWords(drawn(without)));
      expect(boilerWords(drawn(unknown))).not.toBe(BURNING_NO_CALL);
    });
  });
});
