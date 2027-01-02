// @vitest-environment happy-dom
// W9 (docs/en/development/plans/plan-w61-enough-flow.md, R40, R41): a room's valve held open until
// the boiler's pump stops, as the page shows it — which rooms it is (the sensor "Valve held open",
// `valve_held`, with its `rooms`, or the installation's `held_open` where that sensor tells none),
// each circuit's state and the drawing, and the reason `only_held_valves` in the status line, the
// drawing and the card "Open valves". Written from the plan and the contract, not from the code.
//
// A room held open is no call: its circuit is never drawn in the heated colours, yet the water moves
// there while the pump runs. A room that calls is never shown as held; a past moment shows no hold;
// a room on two circuits is drawn as held on neither. Generic rooms and circuits only.
import { describe, expect, it } from "vitest";
import integrationEn from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import integrationPl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { boilerNow, heatStateOf, type BoilerNow, type CircuitHeat } from "./boiler-now";
import { liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { schematicView, type Schematic } from "./schematic";
import { SmartBoilerSchematic } from "./schematic-card";
import { statesAt, type History } from "./timeline";
import type { CircuitInfo, HassEntity, HomeAssistant, Installation } from "./types";
import { NOT_CLOSED_ALARM, roomsHeldOpen, valveGuard, valveLockLines, valveReason, valvesHeld } from "./valves";

function entity(entity_id: string, state: string, attributes: unknown = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" } as unknown as HassEntity;
}

type Zone = [id: string, emitter: string, held_open?: unknown];
function circuit(id: string, control: CircuitInfo["control"], zones: Zone[], more: Partial<CircuitInfo> = {}): CircuitInfo {
  return {
    id, name: id, control, fixed_temperature: null, max_flow: null, needed: null,
    zones: zones.map(([entity_id, emitter, ...held]) => ({
      entity_id, emitter, ...(held.length ? { held_open: held[0] } : {}),
    })) as CircuitInfo["zones"],
    ...more,
  };
}

const SIGNALS = {
  flame: "binary_sensor.flame",
  dhw_active: "binary_sensor.dhw",
  ch_active: "binary_sensor.ch",
  pump_running: "binary_sensor.pump",
};
const ENTITIES = {
  demand_count: "sensor.calling",
  boiler_called: "binary_sensor.called",
  control_state: "sensor.control_state",
  heating_held: "binary_sensor.heating_held",
  valve_held: "binary_sensor.valve_held",
};
const NAMES = {
  "climate.a": "Room A",
  "climate.b": "Room B",
  "climate.c": "Room C",
};

/** Two circuits, a tank: A radiators (two rooms), B an underfloor loop (one room). */
const BASE: Installation = {
  entry_id: "e", title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [
    circuit("A", "unmixed_shared", [["climate.a", "radiator", false], ["climate.b", "radiator", false]]),
    circuit("B", "unmixed_shared", [["climate.c", "underfloor", false]]),
  ],
  room_names: NAMES,
  signals: SIGNALS, weather: null, entities: ENTITIES, curve: null, short_burn_min: 10,
};
/** One circuit that feeds both kinds: a radiator room and a floor room. */
const BOTH: Installation = {
  ...BASE,
  circuits: [circuit("A", "unmixed_shared", [["climate.a", "radiator", false], ["climate.c", "underfloor", false]])],
};
/** The plugin without the sensor's entity — switched off in Home Assistant, or an older plugin. */
const without = (installation: Installation, key: string): Installation => {
  const entities = { ...installation.entities };
  delete entities[key];
  return { ...installation, entities };
};
/** The same installation with `held_open` for one room, as the plugin answered. */
const answered = (installation: Installation, room: string, held_open: unknown): Installation => ({
  ...installation,
  circuits: installation.circuits.map((c) => ({
    ...c, zones: c.zones.map((z) => (z.entity_id === room ? { ...z, held_open } : z)) as CircuitInfo["zones"],
  })),
});

interface World {
  flame?: string; dhw?: string; ch?: string; pump?: string;
  call?: string; control?: string; attributes?: Record<string, unknown>;
  /** "Calling for heat": the rooms and the circuits calling; `null` leaves it out. */
  calling?: { state?: string; zones?: unknown; circuits?: unknown } | null;
  /** "Valve held open": its state and its attributes; `null` leaves the entity's state out. */
  valve?: [state: string, attributes?: unknown] | null;
  /** "Heating held". */
  held?: [string, unknown];
}

/** The rooms have stopped calling, the burner is out, the pump runs on. */
const AFTER: World = {
  flame: "off", dhw: "off", ch: "off", pump: "on", call: "off", control: "idle",
  attributes: { call_reason: "no_demand", reasons: ["no_demand"], unknown_zones: [] },
  calling: { state: "0", zones: [], circuits: [] },
};
/** `rooms` are held open, as the sensor names them. */
const holding = (rooms: unknown, world: World = AFTER): World => ({ ...world, valve: ["on", { rooms, valves: ["Valve"], since: null }] });
/** These rooms call, on these circuits. */
const calling = (zones: string[], circuits: string[]) => ({ state: String(zones.length), zones, circuits });

function statesOf(world: World): Record<string, HassEntity> {
  const out: HassEntity[] = [];
  const put = (id: string, state: string | undefined, attributes: unknown = {}) => {
    if (typeof state === "string") out.push(entity(id, state, attributes));
  };
  put(SIGNALS.flame, world.flame);
  put(SIGNALS.dhw_active, world.dhw);
  put(SIGNALS.ch_active, world.ch);
  put(SIGNALS.pump_running, world.pump);
  put(ENTITIES.boiler_called, world.call, { call_reason: world.attributes?.call_reason });
  put(ENTITIES.control_state, world.control, world.attributes);
  if (world.calling) {
    const { state = "0", zones, circuits } = world.calling;
    put(ENTITIES.demand_count, state, { calling_zones: zones, calling_circuits: circuits });
  }
  if (world.valve) put(ENTITIES.valve_held, world.valve[0], world.valve[1]);
  if (world.held) put(ENTITIES.heating_held, world.held[0], world.held[1]);
  return Object.fromEntries(out.map((s) => [s.entity_id, s]));
}

const inputsOf = (world: World, installation = BASE, language = "en", past = false): LiveInputs => ({
  installation, language,
  states: statesOf(world),
  t: (key, values) => localize(language, key, values),
  stateText: (e) => e.state,
  reasonText: (code: string) => code,
  ...(past ? { past: true } : {}),
});
const heldIn = (world: World, installation = BASE) => [...roomsHeldOpen(installation, statesOf(world))].sort();
const now = (world: World, installation = BASE, live = true): BoilerNow => boilerNow(inputsOf(world, installation), live);
const circuitOf = (reading: BoilerNow, id: string): CircuitHeat => {
  const found = reading.circuits.find((c) => c.id === id);
  if (!found) throw new Error(`no circuit ${id}`);
  return found;
};
const drawn = (world: World, installation = BASE, language = "en", past = false): Schematic =>
  schematicView(inputsOf(world, installation, language, past));

const HEATED = ["red", "blue", "mix", "radOn", "floorOn", "coilOn", "branchRadOn", "branchFloorOn"] as const;
const heatedPaths = (view: Schematic) => HEATED.map((key) => view.paths[key]).join("");
const labelOf = (view: Schematic, name: string) => view.labels.find((l) => l.text === name);
const wordsIn = (view: Schematic) => view.labels.find((l) => l.wrap)?.text;

const WRONG = [undefined, null, "Room A", 3, true, { 0: "Room A" }, Number.NaN];

// ------------------------------------------------------------------------- which rooms are held

describe("which rooms have a valve held open: the sensor 'Valve held open' says it now", () => {
  it("takes the rooms it names while it is on, by the plugin's own names", () => {
    expect(heldIn(holding(["Room A"]))).toEqual(["climate.a"]);
    expect(heldIn(holding(["Room C", "Room A"]))).toEqual(["climate.a", "climate.c"]);
    expect(heldIn(holding([" Room A "]))).toEqual(["climate.a"]);
  });

  it("takes none while it is off, unavailable, unknown or anything else, whatever it still names", () => {
    for (const state of ["off", "unavailable", "unknown", "", "ON", "gremlins"]) {
      const world: World = { ...AFTER, valve: [state, { rooms: ["Room A"] }] };
      expect(heldIn(world), state).toEqual([]);
      // The installation is read once: its `held_open` is as old as the page, so the sensor wins.
      expect(heldIn(world, answered(BASE, "climate.a", true)), state).toEqual([]);
    }
  });

  it("wins over the installation's older 'held_open' while it is on, both ways", () => {
    const older = answered(BASE, "climate.b", true);
    expect(heldIn(holding(["Room A"]), older)).toEqual(["climate.a"]);
    expect(heldIn(holding([]), older)).toEqual([]);
  });

  it("takes the installation's 'held_open' where the sensor is not there, or its state is gone", () => {
    const older = answered(BASE, "climate.b", true);
    expect(heldIn({ ...AFTER, valve: null }, older)).toEqual(["climate.b"]);
    expect(heldIn(holding(["Room A"]), without(older, "valve_held"))).toEqual(["climate.b"]);
    expect(heldIn({ ...AFTER, valve: null })).toEqual([]);
  });

  it("takes it too where the sensor is on without a list: attributes missing or 'rooms' of a wrong type", () => {
    const older = answered(BASE, "climate.b", true);
    for (const rooms of WRONG) {
      expect(heldIn(holding(rooms), older), String(rooms)).toEqual(["climate.b"]);
      expect(heldIn(holding(rooms)), String(rooms)).toEqual([]);
    }
    for (const attributes of [undefined, null, "text", 7, []]) {
      const world: World = { ...AFTER, valve: ["on", attributes] };
      expect(() => heldIn(world, older), String(attributes)).not.toThrow();
      expect(heldIn(world, older), String(attributes)).toEqual(["climate.b"]);
    }
  });

  it("leaves out an entry of the list that is no name, and a room the page does not know", () => {
    expect(heldIn(holding([7, null, "", "  ", {}, ["Room B"], "Room A"]))).toEqual(["climate.a"]);
    expect(heldIn(holding(["Room Z", "room a", "climate.zz"]))).toEqual([]);
    expect(heldIn(holding([null, 3]), answered(BASE, "climate.b", true))).toEqual([]);
  });

  it("takes 'held_open' only as a plain yes: missing or no yes or no is none", () => {
    for (const value of [false, undefined, null, "true", "on", 1, [], {}]) {
      expect(heldIn(AFTER, answered(BASE, "climate.a", value)), JSON.stringify(value)).toEqual([]);
    }
    const older: Installation = { ...BASE, circuits: [circuit("A", "unmixed_shared", [["climate.a", "radiator"]])] };
    expect(heldIn(AFTER, older)).toEqual([]); // an older plugin gives no such key
  });

  it("never takes a room that calls: it takes heat, whatever another valve of it does", () => {
    const world = holding(["Room A", "Room B"], { ...AFTER, calling: calling(["climate.a"], ["A"]) });
    expect(heldIn(world)).toEqual(["climate.b"]);
    const answeredOnly: World = { ...AFTER, calling: calling(["climate.b"], ["A"]) };
    expect(heldIn(answeredOnly, answered(BASE, "climate.b", true))).toEqual([]);
  });

  it("names a room by its thermostat where the plugin gives no names", () => {
    const nameless = { ...BASE, room_names: undefined } as Installation;
    expect(heldIn(holding(["climate.a"]), nameless)).toEqual(["climate.a"]);
    expect(heldIn(holding(["Room A"]), nameless)).toEqual([]);
  });

  it("does not crash on an installation that is broken", () => {
    for (const circuits of [undefined, null, "x", [null], [{ id: "A" }], [{ id: "A", zones: "x" }], [{ id: "A", zones: [null, {}, { entity_id: 7 }] }]]) {
      const broken = { ...BASE, circuits } as unknown as Installation;
      expect(() => heldIn(holding(["Room A"]), broken), JSON.stringify(circuits)).not.toThrow();
      expect(heldIn(holding(["Room A"]), broken), JSON.stringify(circuits)).toEqual([]);
    }
  });
});

describe("which rooms have a valve held open: by their thermostats, the sensor's 'zones'", () => {
  /** The sensor on, with its thermostats beside its rooms. */
  const by = (zones: unknown, rooms: unknown = ["Room A"], world: World = AFTER): World => ({ ...world, valve: ["on", { rooms, zones }] });
  /** Two thermostats of one name on two circuits: a parent's radiator and its floor. */
  const TWINS: Installation = { ...BASE, room_names: { ...NAMES, "climate.c": "Room A" } };

  it("tells two thermostats of one name apart: only the circuit of the held valve is drawn so", () => {
    const states = (world: World) => now(world, TWINS).circuits.map((c) => [c.id, c.state, c.moving]);
    expect(heldIn(by(["climate.a"]), TWINS)).toEqual(["climate.a"]);
    expect(states(by(["climate.a"]))).toEqual([["A", "held_open", true], ["B", "bypass", false]]);
    expect(states(by(["climate.c"]))).toEqual([["A", "bypass", false], ["B", "held_open", true]]);
    const view = drawn(by(["climate.a"]), TWINS);
    expect([labelOf(view, "A")?.heldOpen, labelOf(view, "B")?.heldOpen]).toEqual(["held open for the pump", undefined]);
    expect(heldIn(by(["climate.a", "climate.c"]), TWINS)).toEqual(["climate.a", "climate.c"]);
  });

  it("goes before the names and the installation's older answer, also where they disagree or it is empty", () => {
    const older = answered(BASE, "climate.b", true);
    expect(heldIn(by(["climate.c"], ["Room A"]), older)).toEqual(["climate.c"]);
    expect(heldIn(by(["climate.c"], undefined), older)).toEqual(["climate.c"]);
    expect(heldIn(by([], ["Room A"]), older)).toEqual([]);
  });

  it("goes by the names where 'zones' is missing or of a wrong type", () => {
    expect(heldIn(holding(["Room A"]), TWINS)).toEqual(["climate.a", "climate.c"]); // a name may be two's
    for (const zones of [undefined, null, "climate.b", 7, true, { 0: "climate.b" }]) {
      expect(heldIn(by(zones)), JSON.stringify(zones)).toEqual(["climate.a"]);
      // Without a list of names too: the installation's answer.
      expect(heldIn(by(zones, 7), answered(BASE, "climate.b", true)), JSON.stringify(zones)).toEqual(["climate.b"]);
    }
  });

  it("leaves out what is no thermostat of the page's, and a name in place of one", () => {
    expect(heldIn(by([7, null, {}, "", ["climate.b"], "Room B", "climate.zz", "climate.a", "climate.a"]))).toEqual(["climate.a"]);
  });

  it("takes none while the sensor is not on, nor a thermostat that calls", () => {
    for (const state of ["off", "unavailable", "unknown"]) {
      expect(heldIn({ ...AFTER, valve: [state, { rooms: ["Room A"], zones: ["climate.a"] }] }), state).toEqual([]);
    }
    const world = by(["climate.a", "climate.b"], ["Room A", "Room B"], { ...AFTER, calling: calling(["climate.a"], ["A"]) });
    expect(heldIn(world)).toEqual(["climate.b"]);
  });

  it("takes none while 'Calling for heat' has no number, by any of the three ways", () => {
    const older = answered(BASE, "climate.a", true);
    for (const called of [null, ...["unavailable", "unknown", "", " ", "x", "NaN", "Infinity"].map((state) => ({ state, zones: [], circuits: [] }))]) {
      const world: World = { ...AFTER, calling: called };
      for (const one of [by(["climate.a"], ["Room A"], world), holding(["Room A"], world), { ...world, valve: null }]) {
        expect(heldIn(one, older), JSON.stringify(called)).toEqual([]);
      }
    }
    expect(heldIn(by(["climate.a"]), without(BASE, "demand_count"))).toEqual([]);
    expect(heldIn(by(["climate.a"]))).toEqual(["climate.a"]); // with a number, 0 too
  });

  it("takes no room on two circuits, in the drawing and the lists alike", () => {
    const split: Installation = {
      ...BASE,
      circuits: [
        circuit("A", "unmixed_shared", [["climate.a", "radiator", true], ["climate.b", "radiator", true]]),
        circuit("B", "unmixed_shared", [["climate.a", "underfloor", true]]),
      ],
    };
    for (const world of [by(["climate.a", "climate.b"]), holding(["Room A", "Room B"]), { ...AFTER, valve: null } as World]) {
      expect(heldIn(world, split)).toEqual(["climate.b"]);
      expect(now(world, split).circuits.map((c) => c.state)).toEqual(["held_open", "bypass"]);
    }
  });
});

// ------------------------------------------------------------------- a circuit's state, and its water

describe("a circuit with only a held valve: open to the water, never heated", () => {
  it("moves while the pump runs, and says it is held open", () => {
    const a = circuitOf(now(holding(["Room A"])), "A");
    expect(a).toMatchObject({ state: "held_open", open: "open", heated: false, moving: true, knownClosed: false });
    expect(a.branches).toEqual({ radiator: "open", floor: "closed" });
    const b = circuitOf(now(holding(["Room A"])), "B");
    expect(b).toMatchObject({ state: "bypass", open: "closed", heated: false, moving: false, knownClosed: true });
    expect(b.heldOpen).toBeUndefined();
  });

  it("does not move with the pump off, not known or not picked, the burner out, and still says it", () => {
    const unpicked = { ...BASE, signals: { ...SIGNALS, pump_running: undefined } } as unknown as Installation;
    for (const [world, installation] of [
      [holding(["Room A"], { ...AFTER, pump: "off" }), BASE],
      [holding(["Room A"], { ...AFTER, pump: "unavailable" }), BASE],
      [holding(["Room A"], { ...AFTER, pump: undefined }), BASE],
      [holding(["Room A"]), unpicked],
    ] as [World, Installation][]) {
      const reading = now(world, installation);
      expect(circuitOf(reading, "A"), world.pump).toMatchObject({ state: "held_open", heated: false, moving: false });
      expect(reading.heatingMoving, world.pump).toBe(false);
    }
  });

  it("is never heated, whatever the burner does", () => {
    for (const burner of [
      { flame: "on", ch: "on" }, { flame: "on", ch: "off" }, { flame: "on", dhw: "on" },
      { flame: "off", call: "on" }, { flame: "unavailable" }, { flame: undefined, ch: undefined, dhw: undefined },
    ] as World[]) {
      const world = holding(["Room A"], { ...AFTER, ...burner });
      const a = circuitOf(now(world), "A");
      expect(a.heated, JSON.stringify(burner)).toBe(false);
      expect(a.state, JSON.stringify(burner)).not.toBe("heat");
      // No heated path that is not there without the hold too (the boiler's own headers).
      const without = drawn({ ...world, valve: ["off", {}] });
      expect(heatedPaths(drawn(world)), JSON.stringify(burner)).toBe(heatedPaths(without));
      expect(drawn(world).paths.radOn, JSON.stringify(burner)).toBe("");
    }
  });

  it("beside a room that calls on it: the circuit takes heat as ever, the held room is not told apart there", () => {
    const world = holding(["Room A"], { ...AFTER, flame: "on", ch: "on", call: "on", calling: calling(["climate.b"], ["A"]) });
    const a = circuitOf(now(world), "A");
    expect(a).toMatchObject({ state: "heat", heated: true, moving: true });
    expect(a.heldOpen).toBeUndefined();
  });

  it("beside a room that calls on the other circuit: each circuit as its own rooms say", () => {
    const world = holding(["Room A"], { ...AFTER, flame: "on", ch: "on", call: "on", calling: calling(["climate.c"], ["B"]) });
    const reading = now(world);
    expect(circuitOf(reading, "A")).toMatchObject({ state: "held_open", heated: false, moving: true });
    expect(circuitOf(reading, "B")).toMatchObject({ state: "heat", heated: true, moving: true });
  });

  it("a room that calls, though the sensor still names it: it takes heat", () => {
    const world = holding(["Room A"], { ...AFTER, flame: "on", ch: "on", call: "on", calling: calling(["climate.a"], ["A"]) });
    expect(circuitOf(now(world), "A")).toMatchObject({ state: "heat", heated: true });
  });

  it("is as it was before W9 with the sensor off, unavailable or naming nobody", () => {
    const plain = now(AFTER);
    expect(circuitOf(plain, "A")).toMatchObject({ state: "bypass", open: "closed", moving: false });
    for (const valve of [["off", { rooms: ["Room A"] }], ["unavailable", {}], ["on", { rooms: [] }], ["on", { rooms: 7 }]] as World["valve"][]) {
      expect(now({ ...AFTER, valve }), JSON.stringify(valve)).toEqual(plain);
    }
  });
});

describe("a circuit that feeds both kinds: each branch on its own", () => {
  it("a held radiator alone: its branch is open, the floor's is not", () => {
    const a = circuitOf(now(holding(["Room A"]), BOTH), "A");
    expect(a).toMatchObject({ state: "held_open", heated: false, moving: true });
    expect(a.branches).toEqual({ radiator: "open", floor: "closed" });
    expect(a.heldOpen).toEqual({ radiator: true, floor: false });
    const floor = circuitOf(now(holding(["Room C"]), BOTH), "A");
    expect(floor.branches).toEqual({ radiator: "closed", floor: "open" });
  });

  it("a held radiator beside a floor that calls: only the floor is drawn heated, the water moves in both", () => {
    const world = holding(["Room A"], { ...AFTER, flame: "on", ch: "on", call: "on", calling: calling(["climate.c"], ["A"]) });
    const a = circuitOf(now(world, BOTH), "A");
    expect(a).toMatchObject({ state: "heat", heated: true, moving: true });
    expect(a.branches).toEqual({ radiator: "open", floor: "open" });
    const view = drawn(world, BOTH);
    expect(view.paths.branchFloorOn).not.toBe("");
    expect(view.paths.branchRadOn).toBe("");
    expect(view.paths.branchRadOff).not.toBe("");
    expect(view.paths.flow).toContain(view.paths.branchFloorOn);
    expect(view.paths.flow).toMatch(/M[\d.]+ 302V358/); // down the radiator's bars
    expect(labelOf(view, "A")?.heldOpen).toBeUndefined(); // the circuit takes heat
  });

  it("a held floor beside a radiator that calls: the other way round", () => {
    const world = holding(["Room C"], { ...AFTER, flame: "on", ch: "on", call: "on", calling: calling(["climate.a"], ["A"]) });
    const view = drawn(world, BOTH);
    expect(view.paths.branchRadOn).not.toBe("");
    expect(view.paths.branchFloorOn).toBe("");
    expect(view.paths.flow).toContain(view.paths.branchFloorOff);
  });
});

describe("where no hold is drawn", () => {
  it("a mixing valve the plugin closed for safety: closed stays closed", () => {
    const mixing: Installation = {
      ...BASE,
      circuits: [circuit("A", "mixing_valve", [["climate.a", "underfloor", true]], { mixing_drive: "position" })],
    };
    const world: World = {
      ...holding(["Room A"]),
      attributes: {
        ...AFTER.attributes,
        mixing_circuits: [
          {
            circuit: "A", drive: "position", target: 32, mixed_water: 48, command: 0, read_back: 0,
            state: "safety", safety: "too_hot", valve_not_closing: false, drive_failed: false,
          },
        ],
      },
    };
    const reading = circuitOf(now(world, mixing), "A");
    expect(reading.safetyClosed).toBe(true); // the case is set up as meant
    expect(reading).toMatchObject({ open: "closed", heated: false, moving: false });
    expect(reading.state).not.toBe("held_open");
    expect(labelOf(drawn(world, mixing), "A")?.heldOpen).toBeUndefined();
  });

  it("the rooms not known: 'Calling for heat' missing, unavailable, unknown or no number", () => {
    for (const called of [null, { state: "unavailable" }, { state: "unknown" }, { state: "x", zones: [], circuits: [] }] as World["calling"][]) {
      const world = holding(["Room A"], { ...AFTER, calling: called });
      const a = circuitOf(now(world, answered(BASE, "climate.a", true)), "A");
      expect(a.open, JSON.stringify(called)).toBe("unknown");
      expect(a.state, JSON.stringify(called)).not.toBe("held_open");
      expect(a.heated, JSON.stringify(called)).toBe(false);
    }
  });

  it("a past moment: the sensor of today and the installation's answer say nothing of then", () => {
    const installation = answered(BASE, "climate.a", true);
    for (const world of [holding(["Room A"]), { ...AFTER, valve: null } as World]) {
      const past = circuitOf(now(world, installation, false), "A");
      expect(past.state).not.toBe("held_open");
      expect(past).toMatchObject({ open: "closed", moving: false });
      const view = drawn(world, installation, "en", true);
      expect(view.labels.map((l) => `${l.text} ${l.heldOpen ?? ""}`).join(" ")).not.toMatch(/held open/);
    }
  });

  it("a past moment through the recorded states, with a hold of today", () => {
    const then: History = {};
    for (const s of Object.values(statesOf({ ...AFTER, valve: null }))) {
      then[s.entity_id] = [{ t: 1000, state: s.state, attributes: s.attributes }];
    }
    const inputs = { ...inputsOf(AFTER, BASE, "en", true), states: statesAt(then, 2000, statesOf(holding(["Room A"]))) };
    expect(boilerNow(inputs, false).circuits.map((c) => c.state)).not.toContain("held_open");
    expect(schematicView(inputs).labels.some((l) => l.heldOpen)).toBe(false);
  });

  it("a room on two circuits: its valve may be on either, so neither is drawn as held", () => {
    const split: Installation = {
      ...BASE,
      circuits: [
        circuit("A", "unmixed_shared", [["climate.a", "radiator", true]]),
        circuit("B", "unmixed_shared", [["climate.a", "underfloor", true], ["climate.c", "underfloor", false]]),
      ],
    };
    for (const world of [holding(["Room A"]), { ...AFTER, valve: null } as World]) {
      expect(now(world, split).circuits.map((c) => [c.state, c.moving])).toEqual([["bypass", false], ["bypass", false]]);
    }
    // Another room, held on one circuit only, is drawn there all the same.
    expect(now(holding(["Room A", "Room C"]), split).circuits.map((c) => c.state)).toEqual(["bypass", "held_open"]);
  });
});

// ------------------------------------------------------------------------------------- the drawing

describe("the drawing with a held valve", () => {
  it("moves the water into the held circuit and no further, in no heated colour", () => {
    const view = drawn(holding(["Room A"]));
    expect(view.paths.flow).toMatch(/M300 150H[\d.]+/); // the headers
    expect(view.paths.flow).toMatch(/M[\d.]+ 300V380/); // down the radiator's bars
    expect(view.paths.flow).not.toContain(view.paths.floorOff); // not through the other's floor
    expect(heatedPaths(view)).toBe("");
    expect(view.circuits.map((c) => c.active)).toEqual([false, false]);
    expect(view.flame).toBe(false);
    const nobody = drawn(AFTER);
    expect(nobody.paths.flow).not.toMatch(/M300 150H[\d.]+/); // without it, every circuit is closed
  });

  it("moves nothing with the pump off", () => {
    expect(drawn(holding(["Room A"], { ...AFTER, pump: "off" })).paths.flow).toBe("");
  });

  it("says it under its circuit, in English and in Polish, and nothing under the other", () => {
    const en = drawn(holding(["Room A"]));
    expect(labelOf(en, "A")?.heldOpen).toBe("held open for the pump");
    expect(labelOf(en, "B")?.heldOpen).toBeUndefined();
    expect(labelOf(drawn(holding(["Room A"]), BASE, "pl"), "A")?.heldOpen).toBe("otwarty dla pompy");
  });

  async function card(world: World, past = false, language = "en") {
    const element = new SmartBoilerSchematic() as SmartBoilerSchematic & { past?: boolean; updateComplete: Promise<boolean> };
    const nothing = () => {
      throw new Error("the page must ask for and send nothing here");
    };
    element.hass = { language, locale: { language }, states: statesOf(world), callService: nothing, callWS: nothing } as unknown as HomeAssistant;
    element.installation = BASE;
    if (past) element.past = true;
    document.body.append(element);
    await element.updateComplete;
    const root = element.shadowRoot as ShadowRoot;
    const shown = {
      aria: root.querySelector(".drawing")?.getAttribute("aria-label") ?? "",
      items: [...root.querySelectorAll(".circuits li")].map((li) => ({
        on: li.classList.contains("on"),
        text: (li.textContent ?? "").replace(/\s+/g, " ").trim(),
      })),
      marked: [...root.querySelectorAll("[data-held-open]")].map((m) => m.textContent?.trim()),
      whole: (root.textContent ?? "").replace(/\s+/g, " "),
    };
    element.remove();
    return shown;
  }

  it("says it on the card, in its list and in its text alternative, with no circuit taking heat", async () => {
    const shown = await card(holding(["Room A"]));
    expect(shown.marked).toEqual(["held open for the pump"]);
    expect(shown.items[0]).toEqual({ on: false, text: "A held open for the pump" });
    expect(shown.items[1].text).not.toMatch(/held open/);
    expect(shown.aria).toContain("Circuits taking heat: none.");
    expect(shown.aria).toContain("A: held open for the pump.");
    expect(shown.whole).not.toMatch(/undefined|\[object|\bheld_open\b/);
    const polish = await card(holding(["Room A"]), false, "pl");
    expect(polish.marked).toEqual(["otwarty dla pompy"]);
    expect(polish.whole).not.toMatch(/held open/);
  });

  it("says nothing of it on the card for a past moment, or with nobody held", async () => {
    for (const shown of [await card(holding(["Room A"]), true), await card(AFTER)]) {
      expect(shown.marked).toEqual([]);
      expect(`${shown.aria} ${shown.whole}`).not.toMatch(/held open/);
    }
  });
});

// ---------------------------------------------------------------------- the reason only_held_valves

/** "Heating held" with the limit of open valves on beside it. */
const GUARD = { reason: "only_held_valves", may_start: false, start_above: 50, stop_below: 30, openings_sum: 60, openings_not_known: 0 };
const ONLY: World = {
  ...holding(["Room A"]),
  attributes: { call_reason: "only_held_valves", reasons: ["only_held_valves"], unknown_zones: [] },
  held: ["on", GUARD],
};
const NO_CALL = /VT does not call|no demand|Nothing calls|no room calls/i;
const NEVER = /NaN|undefined|\[object|\b(status|schematic|checks)\.[a-z_]+|\bonly_held_valves\b/;

describe("the reason 'only valves held open for the pump would call' (R40)", () => {
  const line = (world: World, language = "en", past = false) => liveView(inputsOf(world, BASE, language, past)).status;

  it("is a hold of the plugin's own, told with no figure of the valves", () => {
    expect(valveReason("only_held_valves")).toBe("only_held_valves");
    for (const near of ["only_held_valve", "Only_Held_Valves", "only_held_valves ", "held_valves"]) expect(valveReason(near)).toBeNull();
    const sensor = entity("binary_sensor.h", "on", GUARD);
    expect(valveGuard(sensor)).toMatchObject({ held: true, reason: "only_held_valves", mayStart: false });
    expect(valvesHeld("only_held_valves", sensor, undefined)).toEqual({ reason: "only_held_valves", sum: null, start: null, valves: [] });
    // The limit's own reason, while the sensor names the held valves: no sum of this hold.
    expect(valvesHeld("valves_too_closed", sensor, undefined)).toMatchObject({ sum: null, start: null });
  });

  it("is the status line's sentence while the call is off, in English and in Polish, and not told twice", () => {
    const en = line(ONLY);
    expect(en.held).toBe("Only valves held open for the pump would call");
    expect(`${en.held} ${en.detail}`).not.toMatch(NO_CALL);
    expect(`${en.held} ${en.detail}`).not.toMatch(NEVER);
    expect(`${en.held} ${en.detail}`).not.toMatch(/\d/);
    expect(heatStateOf(now(ONLY))).toBe("off");
    const pl = line(ONLY, "pl").held;
    expect(pl).toBe("Wołają już tylko zawory trzymane otwarte dla pompy");
  });

  it("is said with no 'Heating held' sensor, and with one that is off or broken: the same sentence", () => {
    for (const held of [undefined, ["off", GUARD], ["unavailable", {}], ["on", null], ["on", { start_above: "x", reason: 7 }]] as World["held"][]) {
      expect(line({ ...ONLY, held }).held, JSON.stringify(held)).toBe("Only valves held open for the pump would call");
    }
  });

  it("is not told while the call reads on, whatever a stale reason says, nor over a lit flame", () => {
    const on = line({ ...ONLY, call: "on", flame: "on", ch: "on" });
    expect(on.held).toBeUndefined();
    expect(now({ ...ONLY, call: "on" }).valves).toBeNull();
    expect(line({ ...ONLY, flame: "on", dhw: "on" }).held).toBeUndefined();
    expect(heatStateOf(now({ ...ONLY, flame: "on", ch: "on" }))).toBe("burning");
  });

  it("is the drawing's words inside the boiler, the held circuit drawn beside it", () => {
    const view = drawn(ONLY);
    expect(wordsIn(view)).toBe("only valves held open for the pump would call");
    expect(labelOf(view, "A")?.heldOpen).toBe("held open for the pump");
    expect(view.flame).toBe(false);
    expect(wordsIn(drawn(ONLY, BASE, "pl"))).toBe("wołają już tylko zawory trzymane otwarte dla pompy");
    expect(wordsIn(drawn({ ...ONLY, attributes: { call_reason: "no_demand" } }))).toBe("idle · the pump runs");
  });

  it("is said of a past moment by its recorded reason alone, with no circuit drawn as held", () => {
    expect(line(ONLY, "en", true).held).toBe("Only valves held open for the pump would call");
    expect(drawn(ONLY, BASE, "en", true).labels.some((l) => l.heldOpen)).toBe(false);
  });
});

// --------------------------------------------------------------- the Status tab: the card, the alarm

describe("the Status tab", () => {
  const CALL = ENTITIES.boiler_called;
  const words = (key: string, language = "en") => localize(language, `checks.${key}`);
  const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
  function textsOf(tree: unknown): (key: string) => string {
    return (key) => {
      let node: unknown = tree;
      for (const part of key.split(".").slice(2)) {
        if (typeof node !== "object" || node === null) return "";
        node = (node as Record<string, unknown>)[part];
      }
      return typeof node === "string" ? node : "";
    };
  }
  const TEXTS = { en: textsOf(integrationEn), pl: textsOf(integrationPl) };

  /** The card "Open valves": its first line, the Heat call asking for `asked`. */
  async function sentence(attributes: unknown, { state = "on", asked = "only_held_valves", language = "en" as "en" | "pl" } = {}) {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; texts: unknown; updateComplete: Promise<boolean>;
    };
    const reason = { call_reason: asked };
    // As Home Assistant gives it: only a state that reads "on" or "off" has attributes of its own.
    const given = state === "on" || state === "off" ? attributes : {};
    element.hass = {
      language, locale: { language, time_zone: "server", time_format: "24" }, config: { time_zone: "UTC" }, user: { is_admin: true },
      states: {
        [ENTITIES.control_state]: entity(ENTITIES.control_state, "idle", reason),
        [ENTITIES.heating_held]: entity(ENTITIES.heating_held, state, given),
        [CALL]: entity(CALL, "off", reason),
      },
    } as unknown as HomeAssistant;
    // The lock's alarm is the plugin's own entity where the limit is on: the page knows it by it.
    element.installation = {
      ...BASE, circuits: [], signals: {},
      entities: { ...BASE.entities, alarm_valves_not_known: "binary_sensor.valves_not_known" },
    };
    element.texts = TEXTS[language];
    document.body.append(element);
    await element.updateComplete;
    const section = (element.shadowRoot as ShadowRoot).querySelector('section[data-card="valves"]');
    const found = { first: fold(section?.querySelector("p")?.textContent), text: fold(section?.textContent) };
    element.remove();
    return found;
  }

  it("says in the card 'Open valves' that only held valves would call, whoever asks", async () => {
    for (const asked of ["only_held_valves", "no_demand"]) {
      const shown = await sentence(GUARD, { asked });
      expect(shown.first, asked).toBe("Only valves held open for the pump would call now: heating waits until a room calls.");
      expect(shown.text, asked).not.toMatch(NEVER);
    }
    const pl = await sentence(GUARD, { language: "pl" });
    expect(pl.first).toBe(words("valves_only_held", "pl"));
    expect(pl.first).not.toBe(words("valves_only_held"));
  });

  it("does not say the limit holds a call back where only held valves would call", async () => {
    const shown = await sentence({ ...GUARD, reason: "valves_too_closed", openings_sum: 20 });
    expect(shown.first).toBe(words("valves_held")); // too few valves open, but no room asks
    expect(shown.first).not.toBe(words("valves_holding"));
  });

  it("says nothing of held valves for a sensor that is off or not known, or a near miss of the reason", async () => {
    expect((await sentence(GUARD, { state: "off" })).first).toBe(words("valves_open"));
    expect((await sentence({}, { state: "unavailable" })).first).toBe(words("valves_unknown"));
    for (const reason of ["only_held", "Only_Held_Valves", 7, null]) {
      expect((await sentence({ ...GUARD, reason })).first, String(reason)).toBe(words("valves_unknown"));
    }
  });

  it("names the rooms and the valves under 'A held valve did not close', and no circuits", () => {
    const t = (key: string, values?: Record<string, string>) => localize("en", key, values);
    const pl = (key: string, values?: Record<string, string>) => localize("pl", key, values);
    const id = "binary_sensor.not_closed";
    const alarm = (state: string, attributes: unknown) => ({ [id]: entity(id, state, attributes) });
    const names = { rooms: ["Room A", "Room B"], valves: ["Valve A"], circuits: ["A"] };
    expect(NOT_CLOSED_ALARM).toBe("alarm_valve_not_closed");
    expect(valveLockLines(t, alarm("on", names), NOT_CLOSED_ALARM, id)).toEqual([
      "Rooms it is about: Room A, Room B",
      "Valves it is about: Valve A",
    ]);
    expect(valveLockLines(pl, alarm("on", names), NOT_CLOSED_ALARM, id)).toEqual([
      "Pokoje, których to dotyczy: Room A, Room B",
      "Zawory, których to dotyczy: Valve A",
    ]);
    for (const state of ["off", "unavailable", "unknown"]) expect(valveLockLines(t, alarm(state, names), NOT_CLOSED_ALARM, id), state).toEqual([]);
    expect(valveLockLines(t, {}, NOT_CLOSED_ALARM, id)).toEqual([]);
    expect(valveLockLines(t, alarm("on", names), NOT_CLOSED_ALARM, null)).toEqual([]);
    expect(valveLockLines(t, alarm("on", { rooms: [7, "", "Room A"], valves: "Valve A" }), NOT_CLOSED_ALARM, id)).toEqual(["Rooms it is about: Room A"]);
    for (const wrong of [null, "x", 7, {}, { rooms: {}, valves: null }]) {
      expect(valveLockLines(t, alarm("on", wrong), NOT_CLOSED_ALARM, id), JSON.stringify(wrong)).toEqual([]);
    }
  });

  it("has a sentence on that alarm in both languages, and it names both cases of R38a and R39", () => {
    const en = localize("en", "journal.about_alarm_valve_not_closed");
    const pl = localize("pl", "journal.about_alarm_valve_not_closed");
    expect(en).toMatch(/did not close/);
    expect(en).toMatch(/shut/);
    expect(pl).toMatch(/nie zamknął/);
    expect(pl).not.toBe(en);
  });
});
