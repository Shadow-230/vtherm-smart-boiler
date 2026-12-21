// W31.1 (docs/en/development/plans/plan-w31-boiler-now.md): the one pure reading of what the boiler
// does now — the burner, where the three-way valve sends the water, which circuits have a room
// device open, and each circuit's state — from the states alone. Written from the plan's rules
// R1–R5, not from the code; generic circuits "A", "B" only.
import { describe, expect, it } from "vitest";
import { boilerNow, heatStateOf, type BoilerNow, type CircuitHeat } from "./boiler-now";
import type { LiveInputs } from "./live";
import { localize } from "./localize";
import type { CircuitInfo, HassEntity, Installation } from "./types";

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
};
const ENTITIES = {
  demand_count: "sensor.calling",
  boiler_called: "binary_sensor.called",
  control_state: "sensor.control_state",
  signal_problems: "sensor.problems",
};

/** Two circuits, a tank: A radiators (two rooms), B an underfloor loop (one room). */
const BASE: Installation = {
  entry_id: "e", title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [
    circuit("A", "unmixed_shared", [["climate.a", "radiator"], ["climate.b", "radiator"]]),
    circuit("B", "unmixed_shared", [["climate.c", "underfloor"]]),
  ],
  signals: SIGNALS,
  weather: null,
  entities: ENTITIES,
  curve: null,
  short_burn_min: 10,
};

/** A value for an entity: its state, or `null` for an entity the states do not hold. */
type Value = string | null | undefined;

interface Rooms {
  state: string;
  circuits?: unknown;
  zones?: unknown;
  emitters?: unknown;
}

interface Problems {
  state?: string;
  /** Left out of the attributes when the key is not there; any value otherwise. */
  signals?: unknown;
}

interface World {
  flame?: Value;
  dhw?: Value;
  ch?: Value;
  pump?: Value;
  /** The plugin's Heat call. */
  call?: Value;
  /** Control state. */
  control?: Value;
  controlAttributes?: Record<string, unknown>;
  calling?: Rooms | null;
  problems?: Problems | null;
}

const present = (value: Value): value is string => typeof value === "string";

function statesOf(world: World, ids = { ...SIGNALS, ...ENTITIES }): HassEntity[] {
  const out: HassEntity[] = [];
  const put = (id: string, value: Value, attributes: Record<string, unknown> = {}) => {
    if (present(value)) out.push(entity(id, value, attributes));
  };
  put(ids.flame, world.flame);
  put(ids.dhw_active, world.dhw);
  put(ids.ch_active, world.ch);
  put(ids.pump_running, world.pump);
  put(ids.boiler_called, world.call);
  put(ids.control_state, world.control, world.controlAttributes);
  if (world.calling) {
    const { state, circuits, zones, emitters } = world.calling;
    const attributes: Record<string, unknown> = {};
    if ("circuits" in world.calling) attributes.calling_circuits = circuits;
    if ("zones" in world.calling) attributes.calling_zones = zones;
    if ("emitters" in world.calling) attributes.calling_emitters = emitters;
    out.push(entity(ids.demand_count, state, attributes));
  }
  if (world.problems) {
    const attributes: Record<string, unknown> = {};
    if ("signals" in world.problems) attributes.signals = world.problems.signals;
    out.push(entity(ids.signal_problems, world.problems.state ?? "off", attributes));
  }
  return out;
}

function inputsOf(installation: Installation, states: HassEntity[]): LiveInputs {
  return {
    installation,
    language: "en",
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    t: (key, values) => localize("en", key, values),
    stateText: (e) => e.state,
  };
}

/** The reading of a world: now (`live`), or as a past moment's states. */
function now(world: World, installation: Installation = BASE, live = true): BoilerNow {
  return boilerNow(inputsOf(installation, statesOf(world)), live);
}

const circuitOf = (reading: BoilerNow, id: string): CircuitHeat => {
  const found = reading.circuits.find((c) => c.id === id);
  if (!found) throw new Error(`no circuit ${id}`);
  return found;
};

/** "Calling for heat" with a number and the circuits (and the rooms) it names. */
function rooms(circuits: string[], zones?: unknown, emitters?: unknown): Rooms {
  return {
    state: String(circuits.length),
    circuits,
    ...(zones === undefined ? {} : { zones }),
    ...(emitters === undefined ? {} : { emitters }),
  };
}

/** The boiler heating: the flame on, hot water off, CH mode on. */
const HEATING: World = { flame: "on", dhw: "off", ch: "on" };

/** A circuit that is not in a plain installation's list: its rooms are on no other circuit. */
const SPLIT: Installation = {
  ...BASE,
  circuits: [
    circuit("A", "unmixed_shared", [["climate.r", "radiator"], ["climate.s", "radiator"]]),
    circuit("B", "unmixed_shared", [["climate.r", "radiator"], ["climate.t", "radiator"]]),
    circuit("C", "unmixed_shared", [["climate.u", "radiator"]]),
  ],
};

/** One circuit that feeds both kinds, wholly: a floor room and a radiator room. */
const BOTH: Installation = {
  ...BASE,
  circuits: [circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.d", "radiator"]])],
};

// ------------------------------------------------------------------------------------- R1

const SIGNAL_FIELDS = [
  ["flame", "flame"],
  ["dhw_active", "hotWater"],
  ["ch_active", "chMode"],
  ["pump_running", "pump"],
] as const;

type Field = (typeof SIGNAL_FIELDS)[number][1];

/** One signal's reading, its entity's state as given (`null`: not in the states). */
function reading(signal: string, field: Field, state: string | null, extra: World = {}, live = true) {
  const key = { flame: "flame", dhw_active: "dhw", ch_active: "ch", pump_running: "pump" }[signal] as keyof World;
  return now({ ...extra, [key]: state }, BASE, live)[field];
}

describe.each(SIGNAL_FIELDS)("R1: the signal %s, read as on, off, not known or not picked", (signal, field) => {
  it("reads on and off, and nothing else", () => {
    expect(reading(signal, field, "on")).toBe("on");
    expect(reading(signal, field, "off")).toBe("off");
  });

  it.each(["unavailable", "unknown", "", "ON", "Off", "true", "false", "1", "0", " on", "on ", "heat", "NaN"])(
    "does not know it where its state is %j",
    (state) => {
      expect(reading(signal, field, state)).toBe("unknown");
    },
  );

  it("does not know it where its entity is not among the states", () => {
    expect(reading(signal, field, null)).toBe("unknown");
  });

  it.each([
    ["absent", undefined],
    ["an empty string", ""],
    ["a number", 5],
    ["null", null],
    ["a list", ["binary_sensor.x"]],
    ["an object", { id: "binary_sensor.x" }],
    ["true", true],
  ])("reads it as not picked where the installation's entry is %s", (_, entry) => {
    const signals = { ...SIGNALS } as Record<string, unknown>;
    if (entry === undefined) delete signals[signal];
    else signals[signal] = entry;
    const installation = { ...BASE, signals: signals as Record<string, string> };
    // The states hold an entity under the old id: it must not be read for a signal not picked.
    const read = now({ flame: "on", dhw: "on", ch: "on", pump: "on" }, installation)[field];
    expect(read).toBe("none");
  });
});

describe("O10: whether the settings offer a pump signal (pump_offered)", () => {
  const withOffered = (value: unknown): Installation => ({ ...BASE, pump_offered: value }) as unknown as Installation;

  it("is true where the installation does not say, and where it does not say false", () => {
    expect(now(HEATING).pumpOffered).toBe(true); // the field absent
    for (const value of [true, null, undefined, "false", "", 0, 1, "no", [], {}]) {
      expect(now(HEATING, withOffered(value)).pumpOffered, JSON.stringify(value)).toBe(true);
    }
  });

  it("is false only for an explicit false", () => {
    expect(now(HEATING, withOffered(false)).pumpOffered).toBe(false);
    // The same whatever the pump signal says, now or in a past moment.
    for (const pump of ["on", "off", "unavailable", null] as const) {
      expect(now({ ...HEATING, pump }, withOffered(false)).pumpOffered, String(pump)).toBe(false);
      expect(now({ ...HEATING, pump }, withOffered(false), false).pumpOffered, String(pump)).toBe(false);
    }
  });

  it("does not change what the pump reads", () => {
    expect(now({ ...HEATING, pump: "on" }, withOffered(false)).pump).toBe("on");
    const unpicked = { ...BASE, signals: { flame: SIGNALS.flame }, pump_offered: false } as unknown as Installation;
    expect(now(HEATING, unpicked)).toMatchObject({ pump: "none", pumpOffered: false });
  });
});

describe("R1: Signal problems, now", () => {
  const withProblem = (signal: string, entry: unknown, state = "on") => {
    const key = { flame: "flame", dhw_active: "dhw", ch_active: "ch", pump_running: "pump" }[signal] as keyof World;
    return now({ [key]: state, problems: { signals: { [signal]: entry } } });
  };

  describe.each(SIGNAL_FIELDS)("for %s", (signal, field) => {
    it.each(["stale", "unavailable", "not_mapped", "weird", 3, null, true, ["ok"], {}, ""])(
      "does not know a signal whose entry is %j, though its state is on",
      (entry) => {
        expect(withProblem(signal, entry)[field]).toBe("unknown");
      },
    );

    it("reads it from its state where the entry says ok", () => {
      expect(withProblem(signal, "ok", "on")[field]).toBe("on");
      expect(withProblem(signal, "ok", "off")[field]).toBe("off");
      expect(withProblem(signal, "ok", "unavailable")[field]).toBe("unknown");
    });

    it("reads it from its state where the map has no entry for it (an older plugin)", () => {
      const other = signal === "flame" ? "pump_running" : "flame";
      const reading = now({ flame: "on", dhw: "on", ch: "on", pump: "on", problems: { signals: { [other]: "ok" } } });
      expect(reading[field]).toBe("on");
    });

    it.each([
      ["an array", ["flame", "stale"]],
      ["a string", "stale"],
      ["null", null],
      ["a number", 3],
      ["a boolean", true],
    ])("reads it from its state where the signals are %s", (_, signals) => {
      const reading = now({ flame: "on", dhw: "on", ch: "on", pump: "on", problems: { signals } });
      expect(reading[field]).toBe("on");
    });

    it("reads it from its state where Signal problems has no signals, is absent or is itself not known", () => {
      const all = { flame: "on", dhw: "on", ch: "on", pump: "on" };
      expect(now({ ...all, problems: {} })[field]).toBe("on");
      expect(now({ ...all })[field]).toBe("on");
      for (const state of ["unavailable", "unknown"]) {
        // Its own state says nothing: the stale entry in it is not believed.
        const stale = { [signal]: "stale" };
        expect(now({ ...all, problems: { state, signals: stale } })[field]).toBe("on");
      }
    });
  });

  it("holds each signal to its own entry only", () => {
    const reading = now({
      flame: "on", dhw: "off", ch: "on", pump: "on",
      problems: { signals: { flame: "ok", pump_running: "stale", dhw_active: "ok", ch_active: "ok" } },
    });
    expect([reading.flame, reading.hotWater, reading.chMode, reading.pump]).toEqual(["on", "off", "on", "unknown"]);
  });

  it("is not read where the installation names no Signal problems", () => {
    const installation = { ...BASE, entities: { ...ENTITIES } } as Installation;
    delete (installation.entities as Record<string, string>).signal_problems;
    const reading = now({ flame: "on", problems: { signals: { flame: "stale" } } }, installation);
    expect(reading.flame).toBe("on");
  });
});

describe("R1: Signal problems, a past moment", () => {
  it("is not read: a pump it calls stale, recorded on, runs the water", () => {
    const world: World = {
      ...HEATING, pump: "on", call: "on",
      calling: rooms(["A"]),
      problems: { signals: { pump_running: "stale" } },
    };
    const past = now(world, BASE, false);
    expect(past.live).toBe(false);
    expect(past.pump).toBe("on");
    expect(past.heatingMoving).toBe(true);
    expect(circuitOf(past, "A").moving).toBe(true);
    // The same states now: the pump is not known, nothing moves.
    const live = now(world);
    expect(live.live).toBe(true);
    expect(live.pump).toBe("unknown");
    expect(live.heatingMoving).toBe(false);
    expect(circuitOf(live, "A").moving).toBe(false);
  });

  it("is not read: a flame it calls unavailable, recorded on, gives the burner", () => {
    const world: World = { flame: "on", dhw: "off", ch: "on", problems: { signals: { flame: "unavailable" } } };
    expect(now(world, BASE, false)).toMatchObject({ flame: "on", burner: "heating" });
    expect(now(world, BASE, true)).toMatchObject({ flame: "unknown", burner: "unknown" });
  });

  it("is not read for any of the four, whatever the entry", () => {
    for (const entry of ["stale", "unavailable", "not_mapped", "weird", 3, null]) {
      const all = { flame: "on", dhw: "on", ch: "off", pump: "on" };
      const past = now(
        { ...all, problems: { signals: { flame: entry, dhw_active: entry, ch_active: entry, pump_running: entry } } },
        BASE,
        false,
      );
      expect([past.flame, past.hotWater, past.chMode, past.pump]).toEqual(["on", "on", "off", "on"]);
    }
  });

  it("still reads each state as the recorder kept it: unknown before a first record, unavailable", () => {
    expect(now({ flame: "unknown" }, BASE, false).flame).toBe("unknown");
    expect(now({ flame: "unavailable" }, BASE, false).flame).toBe("unknown");
    expect(now({ flame: "ON" }, BASE, false).flame).toBe("unknown");
  });
});

describe("R1: one entity feeding two signals (a mix-up the settings refuse, but a store may hold)", () => {
  const shared = (a: keyof typeof SIGNALS, b: keyof typeof SIGNALS, over: Record<string, string> = {}) =>
    ({ ...BASE, signals: { ...SIGNALS, [b]: SIGNALS[a], ...over } }) as Installation;

  it("does not know either: flame and the pump, state on — no burner seen, nothing moves", () => {
    const installation = shared("flame", "pump_running");
    const reading = now({ flame: "on", dhw: "off", ch: "on", call: "on", calling: rooms(["A"]) }, installation);
    expect(reading.flame).toBe("unknown");
    expect(reading.pump).toBe("unknown");
    expect(reading.burner).toBe("unknown");
    expect(reading.heatingMoving).toBe(false);
    expect(reading.tankMoving).toBe(false);
    expect(circuitOf(reading, "A").moving).toBe(false);
    expect(circuitOf(reading, "A").heated).toBe(false);
  });

  it("does not know either: flame and hot water — the burner is not seen, never hot water", () => {
    const installation = shared("flame", "dhw_active");
    const reading = now({ flame: "on", ch: "on", call: "on" }, installation);
    expect(reading.flame).toBe("unknown");
    expect(reading.hotWater).toBe("unknown");
    expect(reading.burner).toBe("unknown");
    expect(reading.tankHeated).toBe(false);
    // The same where the shared entity says off.
    expect(now({ flame: "off", ch: "on", call: "on" }, installation).burner).toBe("unknown");
  });

  it("does not know CH mode and the pump sharing one: the burner heats on CH not known, nothing moves", () => {
    const installation = shared("ch_active", "pump_running");
    const reading = now({ flame: "on", dhw: "off", ch: "on", call: "on", calling: rooms(["A"]) }, installation);
    expect(reading.chMode).toBe("unknown");
    expect(reading.pump).toBe("unknown");
    expect(reading.burner).toBe("heating");
    expect(reading.heatingMoving).toBe(false);
    expect(circuitOf(reading, "A").moving).toBe(false);
  });

  it("leaves the signals not sharing it as they are, and holds all four sharing one", () => {
    const installation = shared("flame", "pump_running");
    const partly = now({ flame: "on", dhw: "on", ch: "off" }, installation);
    expect([partly.hotWater, partly.chMode]).toEqual(["on", "off"]);
    const one = "binary_sensor.same";
    const all = {
      ...BASE,
      signals: { flame: one, dhw_active: one, ch_active: one, pump_running: one },
    } as Installation;
    const reading = boilerNow(inputsOf(all, [entity(one, "on")]), true);
    expect([reading.flame, reading.hotWater, reading.chMode, reading.pump]).toEqual([
      "unknown", "unknown", "unknown", "unknown",
    ]);
    expect(reading.burner).toBe("unknown");
  });

  it("does not take two different entities for one", () => {
    const reading = now({ flame: "on", dhw: "off", ch: "on", pump: "on" });
    expect([reading.flame, reading.hotWater, reading.chMode, reading.pump]).toEqual(["on", "off", "on", "on"]);
  });
});

describe("R1: the call", () => {
  it.each([
    ["on", "on"],
    ["off", "off"],
  ] as const)("reads the Heat call %s", (state, expected) => {
    expect(now({ call: state, control: "idle" }).call).toBe(expected);
    expect(now({ call: state }).call).toBe(expected);
  });

  it("lets the Heat call win over Control state", () => {
    expect(now({ call: "off", control: "heating" }).call).toBe("off");
    expect(now({ call: "on", control: "idle" }).call).toBe("on");
  });

  it.each([
    ["heating", "on"],
    ["fallback", "on"],
    ["idle", "off"],
    ["not_allowed", "off"],
    ["handed_back", "off"],
    ["some_new_code", "off"],
    ["unavailable", "unknown"],
    ["unknown", "unknown"],
    ["", "unknown"],
  ] as const)("reads Control state %j as the call %s where there is no Heat call", (state, expected) => {
    expect(now({ control: state }).call).toBe(expected);
  });

  it.each(["unknown", "unavailable"])("falls back to Control state where the Heat call is %s", (state) => {
    expect(now({ call: state, control: "heating" }).call).toBe("on");
    expect(now({ call: state, control: "idle" }).call).toBe("off");
    expect(now({ call: state, control: "unavailable" }).call).toBe("unknown");
  });

  it("is not picked without either entity", () => {
    expect(now({}).call).toBe("none");
  });

  it("is not picked where the installation names neither", () => {
    const installation = { ...BASE, entities: { demand_count: ENTITIES.demand_count } } as Installation;
    expect(now({ call: "on", control: "heating" }, installation).call).toBe("none");
  });

  it.each(["ON", "true", "1", "heat", "yes"])("does not take %j for a call", (state) => {
    expect(now({ call: state, control: "idle" }).call).not.toBe("on");
  });
});

// ------------------------------------------------------------------------------------- R2

describe("R2: what the burner does", () => {
  type Row = [flame: string | null, dhw: string | null, ch: string | null, call: string | null, burner: string];
  // Every row of the plan's table, hot water on the boiler; null: the entity is absent.
  const rows: Row[] = [
    // flame on, hot water on: hot water, whatever CH mode says
    ["on", "on", "on", "on", "hot_water"],
    ["on", "on", "off", "off", "hot_water"],
    ["on", "on", "unknown", null, "hot_water"],
    ["on", "on", null, "on", "hot_water"],
    // flame on, hot water off
    ["on", "off", "on", "on", "heating"],
    ["on", "off", "unavailable", "off", "heating"],
    ["on", "off", null, null, "heating"],
    ["on", "off", "off", "on", "lit_unknown"],
    // flame on, hot water not known (or not picked: the entity absent is "not known"; a not picked below)
    ["on", "unavailable", "on", "on", "heating"],
    ["on", "unknown", "off", "on", "lit_unknown"],
    ["on", "unavailable", "unavailable", "on", "lit_unknown"],
    // flame off
    ["off", "on", "on", "on", "hot_water_unlit"],
    ["off", "on", "off", "off", "hot_water_unlit"],
    ["off", "on", null, null, "hot_water_unlit"],
    ["off", "off", "on", "on", "waiting"],
    ["off", "off", "off", "on", "waiting"],
    ["off", "off", "on", "off", "idle"],
    ["off", "off", "on", "unknown", "idle"],
    ["off", "off", "on", null, "idle"],
    ["off", "unknown", "on", "on", "waiting"],
    ["off", "unavailable", "off", "off", "idle"],
    // flame not known: not seen, whatever the rest
    ["unavailable", "off", "on", "on", "unknown"],
    ["unavailable", "off", "on", "off", "unknown"],
    ["unknown", "on", "on", "on", "unknown"],
    ["", "off", "off", null, "unknown"],
    ["ON", "off", "on", "on", "unknown"],
    [null, "off", "on", "on", "unknown"],
    [null, "on", "on", "off", "unknown"],
  ];

  it.each(rows)("flame %j, hot water %j, CH mode %j, call %j: %s", (flame, dhw, ch, call, burner) => {
    expect(now({ flame, dhw, ch, call }).burner).toBe(burner);
  });

  it("reads hot water first where both modes are set", () => {
    expect(now({ flame: "on", dhw: "on", ch: "on", call: "on" }).burner).toBe("hot_water");
  });

  it("does not make heating from the call alone: called, no flame picked, is not seen", () => {
    const none = { ...BASE, signals: { dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active } } as Installation;
    expect(now({ call: "on", dhw: "off", ch: "on" }, none).burner).toBe("unknown");
    expect(now({ call: "on", dhw: "off", ch: "on", control: "heating" }, none).burner).toBe("unknown");
    expect(now({ call: "on", dhw: "off", ch: "on", flame: "on" }, none).burner).toBe("unknown"); // an entity not picked is not read
  });

  it("reads the burner of a flame not known, with the call on and off alike, as not seen", () => {
    for (const call of ["on", "off"]) expect(now({ flame: "unavailable", call }).burner).toBe("unknown");
  });

  it("reads the flame on with hot water and CH mode not picked, on a boiler with hot water: lit, not reported", () => {
    const installation = { ...BASE, signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running } } as Installation;
    const reading = now({ flame: "on", call: "on", pump: "on" }, installation);
    expect(reading).toMatchObject({ hotWater: "none", chMode: "none", burner: "lit_unknown" });
  });

  describe("a boiler surely without hot water", () => {
    const lit = (boiler: unknown) =>
      now({ flame: "on", call: "on" }, {
        ...BASE,
        boiler: boiler as Installation["boiler"],
        signals: { flame: SIGNALS.flame },
      } as Installation);

    it("is heating where the flame is on with nothing else reported: type single", () => {
      const reading = lit({ type: "single", dhw: "none", condensing: true });
      expect(reading).toMatchObject({ noHotWater: true, burner: "heating", valve: "heating" });
    });

    it("is heating with no type and dhw none", () => {
      expect(lit({ type: null, dhw: "none", condensing: true })).toMatchObject({ noHotWater: true, burner: "heating" });
    });

    it("is not so where the type says it has hot water, whatever dhw says", () => {
      for (const type of ["single_tank", "combi", "combi_tank"]) {
        const reading = lit({ type, dhw: "none", condensing: true });
        expect(reading, type).toMatchObject({ noHotWater: false, burner: "lit_unknown", valve: "unknown" });
      }
    });

    it.each([
      ["no boiler", undefined],
      ["a null boiler", null],
      ["an empty boiler", {}],
      ["a type in capitals and no dhw", { type: "SINGLE" }],
      ["a number as the type and no dhw", { type: 3 }],
      ["a number as the type and dhw storage", { type: 3, dhw: "storage" }],
      ["a null type and no dhw", { type: null }],
      ["a null type and dhw storage", { type: null, dhw: "storage" }],
      ["a null type and dhw combi", { type: null, dhw: "combi" }],
      ["a null type and dhw a number", { type: null, dhw: 3 }],
      ["a null type and dhw empty", { type: null, dhw: "" }],
      ["a null type and dhw in capitals", { type: null, dhw: "NONE" }],
      ["a type that is a list and no dhw", { type: ["single"] }],
      ["a string for the whole boiler", "single"],
    ])("is not proof of no hot water: %s — lit, for what not reported, the valve not known", (_, boiler) => {
      const reading = lit(boiler);
      expect(reading.noHotWater).toBe(false);
      expect(reading.burner).toBe("lit_unknown");
      expect(reading.valve).toBe("unknown");
    });
  });
});

// ------------------------------------------------------------------------------------- R3

describe("R3: where the three-way valve sends the water", () => {
  it("sends it to the tank with hot water on", () => {
    expect(now({ flame: "on", dhw: "on", pump: "on" }).valve).toBe("hot_water");
    expect(now({ flame: "off", dhw: "on", pump: "on" }).valve).toBe("hot_water");
  });

  it("sends it to the heating with hot water off, whatever the burner does", () => {
    for (const flame of ["on", "off", "unavailable"]) {
      expect(now({ flame, dhw: "off", pump: "on" }).valve, flame).toBe("heating");
    }
  });

  it("does not know where it goes: hot water not picked or not known, the burner not heating", () => {
    const notPicked = { ...BASE, signals: { flame: SIGNALS.flame, ch_active: SIGNALS.ch_active, pump_running: SIGNALS.pump_running } } as Installation;
    for (const world of [
      { flame: "off", call: "on", pump: "on" },
      { flame: "off", call: "off", pump: "on" },
      { flame: "on", ch: "off", pump: "on" },
      { flame: "unavailable", pump: "on" },
    ] as World[]) {
      const reading = now(world, notPicked);
      expect(reading.valve, JSON.stringify(world)).toBe("unknown");
      expect(reading.heatingMoving).toBe(false);
      expect(reading.tankMoving).toBe(false);
    }
    for (const dhw of ["unavailable", "unknown", "", "ON"]) {
      expect(now({ flame: "off", call: "on", dhw, pump: "on" }).valve, dhw).toBe("unknown");
    }
  });

  it("sends it to the heating where the burner heats, hot water not reported", () => {
    const notPicked = { ...BASE, signals: { flame: SIGNALS.flame, ch_active: SIGNALS.ch_active, pump_running: SIGNALS.pump_running } } as Installation;
    expect(now({ flame: "on", ch: "on", pump: "on" }, notPicked).valve).toBe("heating");
  });

  it("sends it to the heating on a boiler without hot water, hot water not reported", () => {
    const single = {
      ...BASE,
      boiler: { type: "single", dhw: "none", condensing: true },
      signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running },
    } as Installation;
    expect(now({ flame: "off", call: "on", pump: "on" }, single).valve).toBe("heating");
    expect(now({ flame: "on", pump: "on" }, single).valve).toBe("heating");
  });
});

describe("R3: heated and moving", () => {
  it("heats the heating side only while the burner heats, the tank's loop only on hot water", () => {
    expect(now({ ...HEATING })).toMatchObject({ heatingHeated: true, tankHeated: false });
    expect(now({ flame: "on", dhw: "on" })).toMatchObject({ heatingHeated: false, tankHeated: true });
    for (const world of [
      { flame: "off", dhw: "off", call: "on" },
      { flame: "off", dhw: "on" },
      { flame: "off", dhw: "off", call: "off" },
      { flame: "on", dhw: "off", ch: "off" },
      { flame: "unavailable", dhw: "off", ch: "on", call: "on" },
    ] as World[]) {
      expect(now({ ...world, pump: "on" }), JSON.stringify(world)).toMatchObject({
        heatingHeated: false, tankHeated: false,
      });
    }
  });

  it("moves the water only with the pump on, on the valve's side", () => {
    expect(now({ ...HEATING, pump: "on" })).toMatchObject({ heatingMoving: true, tankMoving: false });
    expect(now({ flame: "on", dhw: "on", pump: "on" })).toMatchObject({ heatingMoving: false, tankMoving: true });
    // Hot water with the flame off: the tank's loop moves, not heated.
    expect(now({ flame: "off", dhw: "on", pump: "on" })).toMatchObject({ tankMoving: true, tankHeated: false });
    // Waiting, the pump running on: the headers move, unheated.
    expect(now({ flame: "off", dhw: "off", call: "on", pump: "on" })).toMatchObject({
      heatingMoving: true, heatingHeated: false,
    });
  });

  it.each(["off", "unavailable", "unknown", "", "ON", null, undefined])(
    "moves nothing with the pump %j",
    (pump) => {
      for (const world of [{ ...HEATING }, { flame: "on", dhw: "on" }, { flame: "off", dhw: "off", call: "on" }] as World[]) {
        const reading = now({ ...world, pump, calling: rooms(["A"]) });
        expect(reading.heatingMoving, JSON.stringify(world)).toBe(false);
        expect(reading.tankMoving).toBe(false);
        expect(reading.circuits.some((c) => c.moving)).toBe(false);
      }
    },
  );

  // W35-D1 changed these two: before, no pump signal meant nothing moved; now the water is drawn
  // moving while the burner burns, whatever an entity left in the states says.
  it("does not read an entity of a pump not picked, though the states hold one: the water moves by the burner (W35)", () => {
    const installation = { ...BASE, signals: { flame: SIGNALS.flame, dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active } } as Installation;
    const reading = now({ ...HEATING, pump: "off", calling: rooms(["A"]) }, installation);
    expect(reading.pump).toBe("none");
    // The leftover entity says off; it is not read: the burner burns for heating, the water moves.
    expect(reading.heatingMoving).toBe(true);
    expect(circuitOf(reading, "A").moving).toBe(true);
    expect(circuitOf(reading, "B").moving).toBe(false);
  });

  it("does not take EMS-ESP's or OpenTherm's CH-active for the pump, and draws the water by the burner (W35)", () => {
    // CH mode on, the flame on, no pump signal: heated, and the water moves because the burner burns.
    const reading = now({ ...HEATING, calling: rooms(["A"], ["climate.a"]) }, { ...BASE, signals: { flame: SIGNALS.flame, dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active } } as Installation);
    expect(reading.pump).toBe("none");
    expect(reading.heatingHeated).toBe(true);
    expect(reading.heatingMoving).toBe(true);
  });

  it("does not move the heating where the valve's side is not known", () => {
    const notPicked = { ...BASE, signals: { flame: SIGNALS.flame, ch_active: SIGNALS.ch_active, pump_running: SIGNALS.pump_running } } as Installation;
    const reading = now({ flame: "off", call: "on", pump: "on", calling: rooms(["A"], ["climate.a"]) }, notPicked);
    expect(reading.pump).toBe("on");
    expect(reading.valve).toBe("unknown");
    expect(reading.heatingMoving).toBe(false);
    expect(reading.tankMoving).toBe(false);
    expect(reading.circuits.map((c) => c.state)).toEqual(["none", "none"]);
  });

  it("moves the heating with the burner heating, the valve's side from CH mode", () => {
    const notPicked = { ...BASE, signals: { flame: SIGNALS.flame, ch_active: SIGNALS.ch_active, pump_running: SIGNALS.pump_running } } as Installation;
    const reading = now({ flame: "on", ch: "on", pump: "on" }, notPicked);
    expect(reading).toMatchObject({ burner: "heating", valve: "heating", heatingMoving: true });
  });
});

// ------------------------------------------------------------------------------------- R3: rooms

describe("R3: are the rooms known", () => {
  it.each([
    ["absent", null],
    ["unknown", { state: "unknown", circuits: ["A"] }],
    ["unavailable", { state: "unavailable", circuits: ["A"] }],
    ["not a number", { state: "abc", circuits: ["A"] }],
    ["empty", { state: "", circuits: ["A"] }],
    ["NaN", { state: "NaN", circuits: ["A"] }],
    ["infinite", { state: "Infinity", circuits: ["A"] }],
  ])("is not known where Calling for heat is %s: every circuit not known", (_, calling) => {
    const reading = now({ ...HEATING, pump: "on", calling: calling as Rooms | null });
    expect(reading.roomsKnown).toBe(false);
    expect(reading.circuits.map((c) => c.open)).toEqual(["unknown", "unknown"]);
    expect(reading.circuits.map((c) => c.state)).toEqual(["rooms_unknown", "rooms_unknown"]);
  });

  it("is not known where the installation names no Calling for heat", () => {
    const installation = { ...BASE, entities: { boiler_called: ENTITIES.boiler_called } } as Installation;
    const reading = now({ ...HEATING, calling: rooms(["A"]) }, installation);
    expect(reading.roomsKnown).toBe(false);
    expect(reading.circuits.map((c) => c.open)).toEqual(["unknown", "unknown"]);
  });

  it("is known with a number as its state, even 0", () => {
    expect(now({ ...HEATING, calling: { state: "0", circuits: [] } }).roomsKnown).toBe(true);
    expect(now({ ...HEATING, calling: rooms(["A"]) }).roomsKnown).toBe(true);
  });

  it.each([
    ["missing", { state: "1" }],
    ["a string", { state: "1", circuits: "A" }],
    ["an object", { state: "1", circuits: { A: true } }],
    ["null", { state: "1", circuits: null }],
    ["a number", { state: "1", circuits: 1 }],
  ])("reads the rooms as known with no circuit named where calling_circuits is %s: every circuit closed", (_, calling) => {
    const reading = now({ ...HEATING, pump: "on", calling: calling as Rooms });
    expect(reading.roomsKnown).toBe(true);
    expect(reading.circuits.map((c) => c.open)).toEqual(["closed", "closed"]);
    expect(reading.circuits.map((c) => c.state)).toEqual(["bypass", "bypass"]);
  });

  it("names only the installation's circuits, each once: non-strings, unknown ids and duplicates left out", () => {
    const reading = now({
      ...HEATING,
      pump: "on",
      calling: { state: "3", circuits: [7, null, "Z", "A", "A", ["B"], {}, "a"], zones: ["climate.a"] },
    });
    expect(reading.circuits.map((c) => [c.id, c.open])).toEqual([["A", "open"], ["B", "closed"]]);
  });

  it("keeps the installation's order and every circuit once", () => {
    const reading = now({ ...HEATING, calling: rooms(["B", "A"]) });
    expect(reading.circuits.map((c) => c.id)).toEqual(["A", "B"]);
  });

  it("closes a circuit the plugin's list does not name, whatever calling_zones or calling_emitters say", () => {
    const reading = now({
      ...HEATING,
      calling: rooms(["A"], ["climate.a", "climate.c"], { A: ["radiator"], B: ["floor"] }),
    });
    expect(circuitOf(reading, "A").open).toBe("open");
    expect(circuitOf(reading, "B").open).toBe("closed");
    expect(circuitOf(reading, "B").branches).toEqual({ radiator: "closed", floor: "closed" });
  });

  it("reads an installation without circuits without a crash", () => {
    const reading = now({ ...HEATING, pump: "on", calling: rooms([]) }, { ...BASE, circuits: [] });
    expect(reading.circuits).toEqual([]);
    expect(reading.burner).toBe("heating");
  });
});

describe("R3: a mixing valve the plugin closed for safety", () => {
  const MIXER = { ...circuit("M", "mixing_valve", [["climate.m", "underfloor"]]), mixing_drive: "position" as const };
  const installation: Installation = { ...BASE, circuits: [BASE.circuits[0], MIXER] };
  const drive = (extra: Record<string, unknown>) => ({
    controlAttributes: {
      mixing_circuits: [
        {
          circuit: "M", drive: "position", target: 32, mixed_water: 48, command: 0, read_back: 0,
          state: "safety", safety: "too_hot", valve_not_closing: false, drive_failed: false, ...extra,
        },
      ],
    },
  });
  const heating: World = { ...HEATING, pump: "on", control: "heating", calling: rooms(["A", "M"], ["climate.a", "climate.m"]) };

  it("closes the circuit though the rooms call: never heat, never flows", () => {
    const reading = now({ ...heating, ...drive({}) }, installation);
    const m = circuitOf(reading, "M");
    expect(m).toMatchObject({ open: "closed", safetyClosed: true, heated: false, moving: false });
    expect(m.state).toBe("bypass");
    expect(circuitOf(reading, "A")).toMatchObject({ state: "heat", safetyClosed: false });
  });

  it("closes it with the burner waiting too: nothing flows into it", () => {
    const waiting: World = { flame: "off", dhw: "off", call: "on", pump: "on", control: "heating", calling: rooms(["M"], ["climate.m"]) };
    const m = circuitOf(now({ ...waiting, ...drive({ safety: "sensor_lost" }) }, installation), "M");
    expect(m).toMatchObject({ open: "closed", state: "bypass", moving: false });
    expect(m.state).not.toBe("flows");
  });

  it("closes it with the pump not running: no room, or none", () => {
    const m = circuitOf(now({ ...heating, pump: "off", ...drive({}) }, installation), "M");
    expect(m).toMatchObject({ open: "closed", state: "no_room" });
  });

  // R3: rule 1 applies only where the rooms are known; rooms not known → every circuit not known.
  it.each([
    ["Calling for heat absent", null],
    ["Calling for heat unavailable", { state: "unavailable", circuits: ["A", "M"] }],
    ["Calling for heat unknown", { state: "unknown", circuits: ["A", "M"] }],
    ["Calling for heat not a number", { state: "abc", circuits: ["A", "M"] }],
  ])("reads every circuit as not known while the rooms are not known, a closed valve too (%s)", (_, calling) => {
    const reading = now(
      { ...HEATING, pump: "on", control: "heating", calling: calling as Rooms | null, ...drive({}) },
      installation,
    );
    expect(reading.roomsKnown).toBe(false);
    expect(reading.burner).toBe("heating");
    const m = circuitOf(reading, "M");
    expect(m).toMatchObject({ open: "unknown", state: "rooms_unknown", heated: false, moving: false });
    expect(circuitOf(reading, "A")).toMatchObject({ open: "unknown", state: "rooms_unknown" });
  });

  it("reads the closed valve as closed again once the rooms are known", () => {
    const reading = now({ ...heating, ...drive({}) }, installation);
    expect(reading.roomsKnown).toBe(true);
    expect(circuitOf(reading, "M")).toMatchObject({ open: "closed", safetyClosed: true });
  });

  it("reads a circuit named twice in Calling for heat once: the closed valve stays closed, the rest as said", () => {
    const named = now(
      { ...heating, calling: rooms(["M", "A", "M", "A"], ["climate.a", "climate.m"]), ...drive({}) },
      installation,
    );
    expect(named.circuits.map((c) => c.id)).toEqual(["A", "M"]);
    expect(circuitOf(named, "M")).toMatchObject({ open: "closed", safetyClosed: true, heated: false, moving: false });
    expect(circuitOf(named, "A")).toMatchObject({ open: "open", state: "heat" });
    // A valve that does not close, named twice, is open once.
    const open = now(
      { ...heating, calling: rooms(["M", "M"], ["climate.m"]), ...drive({ valve_not_closing: true }) },
      installation,
    );
    expect(circuitOf(open, "M")).toMatchObject({ open: "open", state: "heat" });
    expect(circuitOf(open, "A").open).toBe("closed");
  });

  it("reads a circuit named twice in the drive's list, both closed for safety, as closed once", () => {
    const entry = {
      circuit: "M", drive: "position", state: "safety", safety: "too_hot", valve_not_closing: false, drive_failed: false,
    };
    const m = circuitOf(
      now({ ...heating, controlAttributes: { mixing_circuits: [entry, { ...entry }] } }, installation),
      "M",
    );
    expect(m).toMatchObject({ open: "closed", safetyClosed: true, heated: false, moving: false });
    expect(now({ ...heating, controlAttributes: { mixing_circuits: [entry, { ...entry }] } }, installation).circuits).toHaveLength(2);
  });

  it.each(["too_hot", "sensor_lost"])(
    "does not read a controller that takes no low enough value (%s) as closed: the plugin closes nothing through it",
    (safety) => {
      // W41: the safety asks, but the controller cannot go low enough: the circuit is as its rooms say.
      const m = circuitOf(now({ ...heating, ...drive({ drive: "target", state: "no_value", safety }) }, installation), "M");
      expect(m).toMatchObject({ open: "open", safetyClosed: false, state: "heat", heated: true, moving: true });
    },
  );

  it("still reads a valve of a real safety close as closed beside one that takes no value", () => {
    const two = {
      controlAttributes: {
        mixing_circuits: [
          { circuit: "M", drive: "position", state: "safety", safety: "too_hot", valve_not_closing: false, drive_failed: false },
          { circuit: "N", drive: "target", state: "no_value", safety: "too_hot", valve_not_closing: false, drive_failed: false },
        ],
      },
    };
    const other = { ...circuit("N", "mixing_valve", [["climate.n", "underfloor"]]), mixing_drive: "target" as const };
    const both: Installation = { ...BASE, circuits: [BASE.circuits[0], MIXER, other] };
    const reading = now(
      { ...heating, calling: rooms(["A", "M", "N"], ["climate.a", "climate.m", "climate.n"]), ...two },
      both,
    );
    expect(circuitOf(reading, "M")).toMatchObject({ open: "closed", safetyClosed: true });
    expect(circuitOf(reading, "N")).toMatchObject({ open: "open", safetyClosed: false });
  });

  it("reads a valve that does not close as its rooms say: open, taking the water", () => {
    const m = circuitOf(now({ ...heating, ...drive({ valve_not_closing: true }) }, installation), "M");
    expect(m).toMatchObject({ open: "open", safetyClosed: false, state: "heat", heated: true, moving: true });
  });

  it("reads a valve not in safety as its rooms say", () => {
    const m = circuitOf(now({ ...heating, ...drive({ state: "regulating", safety: null }) }, installation), "M");
    expect(m).toMatchObject({ open: "open", safetyClosed: false, state: "heat" });
  });

  it("reads wrong drive data as not closed: a safety of no known cause, a non-object", () => {
    for (const mixing of [
      "safety", 7, [null, 3, "M"], [{ circuit: 3, state: "safety", safety: "too_hot" }], [{ state: "safety" }],
    ]) {
      const m = circuitOf(now({ ...heating, controlAttributes: { mixing_circuits: mixing } }, installation), "M");
      expect(m.safetyClosed, JSON.stringify(mixing)).toBe(false);
      expect(m.state).toBe("heat");
    }
  });

  it("does not read it on a circuit that is no mixing valve of the plugin's", () => {
    const wrong = { circuit: "A", drive: "position", state: "safety", safety: "too_hot", valve_not_closing: false };
    const a = circuitOf(now({ ...heating, controlAttributes: { mixing_circuits: [wrong] } }, installation), "A");
    expect(a.safetyClosed).toBe(false);
    expect(a.state).toBe("heat");
  });
});

// ------------------------------------------------------------------------------------- R3: split rooms and branches

describe("R3: a room split across two circuits", () => {
  it("does not know either circuit where only the split room calls", () => {
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.r"]) }, SPLIT);
    expect(circuitOf(reading, "A").open).toBe("unknown");
    expect(circuitOf(reading, "B").open).toBe("unknown");
    expect(circuitOf(reading, "C").open).toBe("closed");
    expect(circuitOf(reading, "A").state).toBe("heat_unknown");
    expect(circuitOf(reading, "B").state).toBe("heat_unknown");
    expect(circuitOf(reading, "A")).toMatchObject({ heated: false, moving: false });
  });

  it("opens the circuit holding another calling room wholly, and does not know the other", () => {
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.r", "climate.s"]) }, SPLIT);
    expect(circuitOf(reading, "A").open).toBe("open");
    expect(circuitOf(reading, "B").open).toBe("unknown");
  });

  it("opens a circuit holding no split room, named, with a past moment's states lacking the rooms", () => {
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["A", "B", "C"]) }, SPLIT, false);
    expect(circuitOf(reading, "A").open).toBe("unknown");
    expect(circuitOf(reading, "B").open).toBe("unknown");
    expect(circuitOf(reading, "C").open).toBe("open");
  });

  it("does not know a circuit named while no calling room is on it (a contradiction)", () => {
    const reading = now({ ...HEATING, calling: rooms(["A"], ["climate.u"]) }, SPLIT);
    expect(circuitOf(reading, "A").open).toBe("unknown");
    // And the same without a room that explains the name.
    expect(now({ ...HEATING, calling: rooms(["A"], []) }, SPLIT).circuits[0].open).toBe("unknown");
  });

  it("reads calling_zones that is not a list as absent: the past moment's rule", () => {
    for (const zones of ["climate.s", 3, null, { s: true }]) {
      const reading = now({ ...HEATING, calling: rooms(["A", "C"], zones) }, SPLIT);
      expect(circuitOf(reading, "A").open, JSON.stringify(zones)).toBe("unknown"); // A holds the split room
      expect(circuitOf(reading, "C").open).toBe("open");
    }
  });

  it("ignores calling_zones entries that are no string, and rooms that are on no circuit", () => {
    const reading = now({ ...HEATING, calling: rooms(["A", "C"], [7, null, "climate.nowhere", "climate.u"]) }, SPLIT);
    expect(circuitOf(reading, "C").open).toBe("open");
    expect(circuitOf(reading, "A").open).toBe("unknown");
  });

  it("counts the room once, whichever of its devices: both circuits are named, neither is claimed", () => {
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.r"]) }, SPLIT);
    expect(reading.circuits.filter((c) => c.open === "open")).toEqual([]);
    expect(reading.circuits.filter((c) => c.heated)).toEqual([]);
  });
});

describe("R3: the branches of a circuit that feeds both kinds", () => {
  const live = (zones?: unknown, emitters?: unknown, extra: World = {}) =>
    now({ ...HEATING, pump: "on", calling: rooms(["main"], zones, emitters), ...extra }, BOTH);
  const main = (reading: BoilerNow) => circuitOf(reading, "main");

  it("opens the floor alone where a floor room wholly on the circuit calls", () => {
    expect(main(live(["climate.f"])).branches).toEqual({ radiator: "closed", floor: "open" });
    expect(main(live(["climate.f"])).open).toBe("open");
  });

  it("opens the radiator alone where a radiator room calls, and both where both do", () => {
    expect(main(live(["climate.d"])).branches).toEqual({ radiator: "open", floor: "closed" });
    expect(main(live(["climate.f", "climate.d"])).branches).toEqual({ radiator: "open", floor: "open" });
  });

  it("reads a zone without an emitter as a radiator", () => {
    const missing = {
      ...BASE,
      circuits: [
        {
          ...circuit("main", "unmixed_shared", [["climate.f", "underfloor"]]),
          zones: [{ entity_id: "climate.f", emitter: "underfloor" }, { entity_id: "climate.z" }],
        },
      ],
    } as unknown as Installation;
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["main"], ["climate.z"]) }, missing);
    expect(circuitOf(reading, "main").branches).toEqual({ radiator: "open", floor: "closed" });
  });

  it("does not know either branch where only a split room calls", () => {
    const split: Installation = {
      ...BASE,
      circuits: [
        circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.x", "radiator"]]),
        circuit("other", "unmixed_shared", [["climate.x", "radiator"]]),
      ],
    };
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["main", "other"], ["climate.x"]) }, split);
    expect(circuitOf(reading, "main").branches).toEqual({ radiator: "unknown", floor: "unknown" });
    // The floor room calls too: the floor is open, the radiator (a split room) is not known.
    const both = now({ ...HEATING, pump: "on", calling: rooms(["main", "other"], ["climate.x", "climate.f"]) }, split);
    expect(circuitOf(both, "main").branches).toEqual({ radiator: "unknown", floor: "open" });
    expect(circuitOf(both, "main").open).toBe("open");
  });

  it("does not know either branch with no calling_zones and no calling_emitters (a past moment)", () => {
    const reading = live(undefined, undefined, {});
    expect(main(reading).branches).toEqual({ radiator: "unknown", floor: "unknown" });
  });

  it("gives a circuit of one kind its kind's branch as its state and the other closed", () => {
    const reading = now({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
    expect(circuitOf(reading, "A")).toMatchObject({ open: "open", branches: { radiator: "open", floor: "closed" } });
    expect(circuitOf(reading, "B")).toMatchObject({ open: "open", branches: { radiator: "closed", floor: "open" } });
    const closed = now({ ...HEATING, pump: "on", calling: rooms([]) });
    expect(circuitOf(closed, "A").branches).toEqual({ radiator: "closed", floor: "closed" });
    expect(circuitOf(closed, "B").branches).toEqual({ radiator: "closed", floor: "closed" });
  });

  it("closes both branches of a circuit that is closed, and does not know them while the rooms are not known", () => {
    expect(main(now({ ...HEATING, calling: rooms([]) }, BOTH)).branches).toEqual({ radiator: "closed", floor: "closed" });
    const unknown = main(now({ ...HEATING, calling: { state: "unknown", circuits: ["main"] } }, BOTH));
    expect(unknown.open).toBe("unknown");
    expect(unknown.branches.radiator).not.toBe("open");
    expect(unknown.branches.floor).not.toBe("open");
  });

  describe("from calling_emitters (the recorded attribute)", () => {
    it("opens what it lists", () => {
      expect(main(live(undefined, { main: ["floor"] })).branches).toEqual({ radiator: "closed", floor: "open" });
      expect(main(live(undefined, { main: ["radiator"] })).branches).toEqual({ radiator: "open", floor: "closed" });
      expect(main(live(undefined, { main: ["floor", "radiator"] })).branches).toEqual({ radiator: "open", floor: "open" });
      expect(main(live(undefined, { main: ["floor"] })).open).toBe("open");
    });

    it("does not know the kind not listed where unknown is listed", () => {
      expect(main(live(undefined, { main: ["floor", "unknown"] })).branches).toEqual({ radiator: "unknown", floor: "open" });
      expect(main(live(undefined, { main: ["radiator", "unknown"] })).branches).toEqual({ radiator: "open", floor: "unknown" });
    });

    it("does not know the circuit where only unknown is listed", () => {
      const reading = main(live(undefined, { main: ["unknown"] }));
      expect(reading.open).toBe("unknown");
      expect(reading.branches).toEqual({ radiator: "unknown", floor: "unknown" });
    });

    it("is read with the same result on a past moment", () => {
      const reading = now({ ...HEATING, pump: "on", calling: rooms(["main"], undefined, { main: ["floor"] }) }, BOTH, false);
      expect(main(reading).branches).toEqual({ radiator: "closed", floor: "open" });
    });

    it("leaves a circuit the plugin did not name closed, though calling_emitters lists it", () => {
      const reading = now({ ...HEATING, calling: rooms([], undefined, { main: ["floor"] }) }, BOTH);
      expect(main(reading)).toMatchObject({ open: "closed", branches: { radiator: "closed", floor: "closed" } });
    });

    it.each([
      ["an array", []],
      ["an array of pairs", [["main", ["floor"]]]],
      ["a string", "floor"],
      ["a number", 3],
      ["null", null],
    ])("reads calling_emitters that is %s by the rooms: the branches not known, never open from it", (_, emitters) => {
      const reading = main(live([], emitters));
      expect(reading.open, "no calling room is named: not known").toBe("unknown");
      expect(reading.branches).toEqual({ radiator: "unknown", floor: "unknown" });
    });

    it.each([
      ["a string for the kinds", { main: "floor" }],
      ["a non-string kind", { main: [3] }],
      ["a null kind", { main: [null] }],
      ["an unknown word", { main: ["convector"] }],
      ["a kind in capitals", { main: ["Floor"] }],
      ["a duplicated kind", { main: ["floor", "floor"] }],
      ["a kind among good ones", { main: ["floor", "boiler"] }],
      ["an object for the kinds", { main: { floor: true } }],
      ["null for the kinds", { main: null }],
    ])("reads an entry that is %s by the rooms: not open from it, the branches not known", (_, emitters) => {
      const reading = main(live([], emitters));
      expect(reading.open).toBe("unknown");
      expect(reading.branches).toEqual({ radiator: "unknown", floor: "unknown" });
      expect(reading.heated).toBe(false);
      // Without calling_zones as well, still not open from it.
      const bare = main(live(undefined, emitters));
      expect(bare.branches).toEqual({ radiator: "unknown", floor: "unknown" });
    });

    it("reads one circuit's wrong entry apart from another's good one", () => {
      const two: Installation = {
        ...BASE,
        circuits: [
          BOTH.circuits[0],
          circuit("second", "unmixed_shared", [["climate.f2", "underfloor"], ["climate.d2", "radiator"]]),
        ],
      };
      const reading = now({
        ...HEATING, pump: "on",
        calling: rooms(["main", "second"], [], { main: ["convector"], second: ["floor"] }),
      }, two);
      expect(circuitOf(reading, "main").branches).toEqual({ radiator: "unknown", floor: "unknown" });
      expect(circuitOf(reading, "second").branches).toEqual({ radiator: "closed", floor: "open" });
    });
  });
});

// ------------------------------------------------------------------------------------- R4

describe("R4: each circuit's state", () => {
  /** A open (one of its rooms calls), B closed; the pump as given. */
  const aOpen = (world: World, installation: Installation = BASE, live = true) =>
    now({ pump: "on", calling: rooms(["A"], ["climate.a"]), ...world }, installation, live);
  const states = (reading: BoilerNow) => reading.circuits.map((c) => c.state);

  it("row 1: hot water, or hot water with the burner not lit: no circuit takes heat", () => {
    for (const flame of ["on", "off"]) {
      const reading = aOpen({ flame, dhw: "on", ch: "on", call: "on" });
      expect(states(reading), flame).toEqual(["none", "none"]);
      expect(reading.circuits.some((c) => c.heated || c.moving)).toBe(false);
    }
    expect(now({ flame: "on", dhw: "on", pump: "on", calling: { state: "unknown" } }).circuits.map((c) => c.state)).toEqual(["none", "none"]);
  });

  describe("rows 2–4: the burner waiting or idle", () => {
    const waiting: World = { flame: "off", dhw: "off", call: "on" };
    const idle: World = { flame: "off", dhw: "off", call: "off" };

    it.each([["waiting", waiting], ["idle", idle]])("row 2, %s, pump on, a room open: flows, unheated", (_, world) => {
      const reading = aOpen(world);
      const a = circuitOf(reading, "A");
      expect(a).toMatchObject({ state: "flows", heated: false, moving: true, open: "open" });
    });

    it.each([["waiting", waiting], ["idle", idle]])("row 3, %s, pump on, none open: bypass, the headers move", (_, world) => {
      const reading = aOpen(world, BASE, true);
      expect(circuitOf(reading, "B")).toMatchObject({ state: "bypass", heated: false, moving: false });
      expect(reading.heatingMoving).toBe(true);
      expect(reading.heatingHeated).toBe(false);
      const none = now({ ...world, pump: "on", calling: rooms([]) });
      expect(states(none)).toEqual(["bypass", "bypass"]);
    });

    it.each(["off", "unavailable", "unknown", "", null])("row 4, pump %j: takes no heat", (pump) => {
      const reading = aOpen({ ...waiting, pump });
      expect(states(reading)).toEqual(["none", "none"]);
      expect(reading.circuits.some((c) => c.heated || c.moving)).toBe(false);
    });

    it("row 4, rooms not known with the pump on: takes no heat", () => {
      const reading = now({ ...waiting, pump: "on", calling: null });
      expect(states(reading)).toEqual(["none", "none"]);
    });

    it("row 4, the valve's side not known: takes no heat, nothing past the boiler moves", () => {
      const notPicked = { ...BASE, signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running } } as Installation;
      const reading = aOpen({ flame: "off", call: "on" }, notPicked);
      expect(states(reading)).toEqual(["none", "none"]);
      expect(reading.circuits.some((c) => c.moving)).toBe(false);
    });
  });

  describe("rows 5–8: the burner heating", () => {
    it("row 5: pump reported off, a room open: not seen, never heat; the headers heated, nothing moves", () => {
      const reading = aOpen({ ...HEATING, pump: "off", call: "on" });
      const a = circuitOf(reading, "A");
      expect(a).toMatchObject({ state: "heat_unknown", heated: false, moving: false });
      expect(a.state).not.toBe("heat");
      expect(reading.heatingHeated).toBe(true);
      expect(reading.heatingMoving).toBe(false);
      expect(circuitOf(reading, "B").state).toBe("no_room"); // row 8
    });

    it("row 6: pump on, a room open: heat, heated and moving", () => {
      const reading = aOpen({ ...HEATING, call: "on" });
      expect(circuitOf(reading, "A")).toMatchObject({ state: "heat", heated: true, moving: true, open: "open" });
    });

    it.each(["unavailable", "unknown", "", null])("row 6, pump %j (not known or not picked): heat, heated, not moving", (pump) => {
      const a = circuitOf(aOpen({ ...HEATING, pump }), "A");
      expect(a).toMatchObject({ state: "heat", heated: true, moving: false });
    });

    it("row 7: pump on, none open: bypass — the circuit still, the headers move", () => {
      const reading = aOpen({ ...HEATING });
      expect(circuitOf(reading, "B")).toMatchObject({ state: "bypass", heated: false, moving: false });
      expect(reading.heatingMoving).toBe(true);
    });

    it.each(["off", "unavailable", "unknown", null])("row 8, pump %j, none open: no room the plugin sees takes heat", (pump) => {
      const reading = aOpen({ ...HEATING, pump });
      expect(circuitOf(reading, "B")).toMatchObject({ state: "no_room", heated: false, moving: false });
    });
  });

  describe("rows 9–11: the burner lit for what is not reported, or not seen", () => {
    const litUnknown: World = { flame: "on", dhw: "off", ch: "off" };
    const notSeen: World = { flame: "unavailable", dhw: "off", call: "on" };

    it.each([["lit, not reported", litUnknown], ["not seen", notSeen]])("row 9, %s, a room open: not seen; moving only with the pump on and the valve on the heating", (_, world) => {
      const on = circuitOf(aOpen(world), "A");
      expect(on).toMatchObject({ state: "heat_unknown", heated: false, moving: true });
      const off = circuitOf(aOpen({ ...world, pump: "off" }), "A");
      expect(off).toMatchObject({ state: "heat_unknown", heated: false, moving: false });
      const unknown = circuitOf(aOpen({ ...world, pump: "unavailable" }), "A");
      expect(unknown).toMatchObject({ state: "heat_unknown", moving: false });
    });

    it("row 9, the valve's side not known: not seen, nothing moves past the boiler", () => {
      const reading = aOpen({ flame: "on", call: "on" }, {
        ...BASE, signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running },
      } as Installation);
      expect(reading).toMatchObject({ burner: "lit_unknown", valve: "unknown" });
      expect(circuitOf(reading, "A")).toMatchObject({ state: "heat_unknown", moving: false });
      expect(reading.heatingMoving).toBe(false);
    });

    it.each([["lit, not reported", litUnknown], ["not seen", notSeen]])("row 10, %s, none open, pump on: bypass", (_, world) => {
      const reading = aOpen(world);
      expect(circuitOf(reading, "B")).toMatchObject({ state: "bypass", heated: false, moving: false });
    });

    it.each([["lit, not reported", litUnknown], ["not seen", notSeen]])("row 11, %s, none open, no pump on: no room", (_, world) => {
      for (const pump of ["off", "unavailable", null]) {
        expect(circuitOf(aOpen({ ...world, pump }), "B").state, String(pump)).toBe("no_room");
      }
    });

    it("row 11, the valve's side not known: no room, though the pump runs", () => {
      const reading = aOpen({ flame: "on", call: "on" }, {
        ...BASE, signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running },
      } as Installation);
      expect(circuitOf(reading, "B")).toMatchObject({ state: "no_room", moving: false });
    });
  });

  describe("rows 12–13: the circuit's rooms not known", () => {
    it.each([
      ["heating", { ...HEATING }],
      ["lit, not reported", { flame: "on", dhw: "off", ch: "off" }],
      ["not seen", { flame: "unknown", dhw: "off", call: "on" }],
    ])("row 12, %s, the rooms not known: the plugin does not see this circuit's rooms", (_, world) => {
      const reading = now({ ...world, pump: "on", calling: { state: "unknown" } });
      expect(states(reading)).toEqual(["rooms_unknown", "rooms_unknown"]);
      expect(reading.circuits.some((c) => c.heated || c.moving)).toBe(false);
      const missing = now({ ...world, pump: "on", calling: null });
      expect(states(missing)).toEqual(["rooms_unknown", "rooms_unknown"]);
    });

    it("row 13, a split room calling, the rooms known: not seen whether the circuit takes heat", () => {
      const reading = now({ ...HEATING, pump: "on", calling: rooms(["A", "B"], ["climate.r"]) }, SPLIT);
      expect(states(reading)).toEqual(["heat_unknown", "heat_unknown", "bypass"]);
    });
  });

  it("is only ever heated in the state heat, and moves only with the pump on, the valve on the heating and the circuit open", () => {
    const flames = ["on", "off", "unavailable", null];
    const dhws = ["on", "off", "unknown", null];
    const chs = ["on", "off", "unknown", null];
    const pumps = ["on", "off", "unknown", null];
    const calls = ["on", "off", null];
    const callings: (Rooms | null)[] = [null, rooms([]), rooms(["A"], ["climate.a"]), rooms(["A", "B"]), { state: "unknown" }];
    for (const flame of flames) for (const dhw of dhws) for (const ch of chs) for (const pump of pumps) for (const call of calls) {
      for (const calling of callings) {
        const reading = now({ flame, dhw, ch, pump, call, calling });
        for (const c of reading.circuits) {
          const where = JSON.stringify({ flame, dhw, ch, pump, call, calling, state: c.state });
          expect(c.heated, where).toBe(c.state === "heat");
          expect(c.moving, where).toBe(reading.pump === "on" && reading.valve === "heating" && c.open === "open");
          if (c.state === "heat") expect(reading.burner, where).toBe("heating");
          if (c.state === "heat") expect(c.open, where).toBe("open");
          if (reading.pump === "off") expect(c.state, where).not.toBe("heat");
          if (["hot_water", "hot_water_unlit"].includes(reading.burner)) expect(c.state, where).toBe("none");
        }
        // Heated headers only while the burner heats; the tank's loop only on hot water.
        expect(reading.heatingHeated).toBe(reading.burner === "heating");
        expect(reading.tankHeated).toBe(reading.burner === "hot_water");
        expect(reading.heatingMoving).toBe(reading.pump === "on" && reading.valve === "heating");
        expect(reading.tankMoving).toBe(reading.pump === "on" && reading.valve === "hot_water");
        // Never both sides moving.
        expect(reading.heatingMoving && reading.tankMoving).toBe(false);
      }
    }
  });
});

describe("the case: VT's call, met with no room device open, the burner off for minutes", () => {
  const case0: World = { call: "on", flame: "off", dhw: "off", calling: rooms([]), control: "heating" };

  it("is called and waiting, nothing heated, the water circulating through the bypass, with the pump on", () => {
    const reading = now({ ...case0, pump: "on" });
    expect(reading.burner).toBe("waiting");
    expect(reading.circuits.map((c) => c.state)).toEqual(["bypass", "bypass"]);
    expect(reading.circuits.some((c) => c.heated)).toBe(false);
    expect(reading.heatingHeated).toBe(false);
    expect(reading.heatingMoving).toBe(true);
    expect(heatStateOf(reading)).toBe("called");
  });

  it.each([
    ["picked, its entity not among the states", null],
    ["not known", "unavailable"],
    ["reported off", "off"],
  ])("moves nothing with the pump %s: takes no heat", (_, pump) => {
    const reading = now({ ...case0, pump });
    expect(reading.burner).toBe("waiting");
    expect(reading.circuits.map((c) => c.state)).toEqual(["none", "none"]);
    expect(reading.heatingMoving).toBe(false);
    expect(reading.circuits.some((c) => c.heated || c.moving)).toBe(false);
  });

  it("is the same with generic circuits, whichever hot-water kind the boiler has", () => {
    for (const boiler of [
      { type: "single", dhw: "none", condensing: true },
      { type: "combi", dhw: "combi", condensing: true },
      { type: "single_tank", dhw: "storage", condensing: true },
    ]) {
      const reading = now({ ...case0, pump: "on" }, { ...BASE, boiler });
      expect(reading.burner, boiler.type).toBe("waiting");
      expect(reading.circuits.some((c) => c.heated)).toBe(false);
    }
  });
});

describe("pump on while the burner heats", () => {
  it("heats and moves the open circuit, passes the closed one by", () => {
    const reading = now({ ...HEATING, call: "on", pump: "on", calling: rooms(["A"], ["climate.a"]) });
    expect(circuitOf(reading, "A")).toMatchObject({ state: "heat", heated: true, moving: true });
    expect(circuitOf(reading, "B")).toMatchObject({ state: "bypass", heated: false, moving: false });
    expect(reading).toMatchObject({ burner: "heating", heatingHeated: true, heatingMoving: true });
    expect(heatStateOf(reading)).toBe("burning");
  });

  it("does the same for the only circuit: it takes heat only where a room is open (N22 is gone)", () => {
    const one: Installation = { ...BASE, circuits: [BASE.circuits[0]] };
    const open = now({ ...HEATING, pump: "on", calling: rooms(["A"], ["climate.a"]) }, one);
    expect(circuitOf(open, "A").state).toBe("heat");
    const none = now({ ...HEATING, pump: "on", calling: rooms([]) }, one);
    expect(circuitOf(none, "A")).toMatchObject({ state: "bypass", heated: false });
    const unknown = now({ ...HEATING, pump: "on", calling: { state: "unknown" } }, one);
    expect(circuitOf(unknown, "A")).toMatchObject({ state: "rooms_unknown", heated: false });
    const missing = now({ ...HEATING, pump: "on", calling: null }, one);
    expect(circuitOf(missing, "A").heated).toBe(false);
  });
});

describe("relays without a flame signal", () => {
  const noFlame = { ...BASE, signals: { pump_running: SIGNALS.pump_running } } as Installation;

  it("is called, the burner not seen: a circuit with a room open is not known to take heat", () => {
    const reading = now({ call: "on", pump: "on", calling: rooms(["A"], ["climate.a"]) }, noFlame);
    expect(reading).toMatchObject({ flame: "none", burner: "unknown", call: "on" });
    expect(circuitOf(reading, "A").state).toBe("heat_unknown");
    expect(circuitOf(reading, "A").heated).toBe(false);
    expect(heatStateOf(reading)).toBe("called_unknown");
  });

  it("is not seen, not called: the burner not seen and the flame icon unknown", () => {
    const reading = now({ call: "off", pump: "on", calling: rooms([]) }, noFlame);
    expect(reading.burner).toBe("unknown");
    expect(heatStateOf(reading)).toBe("unknown");
  });
});

describe("a flame on with hot water and CH mode not picked, on a boiler with hot water", () => {
  it("is lit, not reported: the circuit with a room open is not known, nothing past the boiler moves", () => {
    const installation = { ...BASE, signals: { flame: SIGNALS.flame, pump_running: SIGNALS.pump_running } } as Installation;
    const reading = now({ flame: "on", pump: "on", call: "on", calling: rooms(["A"], ["climate.a"]) }, installation);
    expect(reading.burner).toBe("lit_unknown");
    expect(circuitOf(reading, "A").state).toBe("heat_unknown");
    expect(reading.heatingMoving).toBe(false);
    expect(reading.tankMoving).toBe(false);
    expect(reading.circuits.some((c) => c.moving)).toBe(false);
    expect(heatStateOf(reading)).toBe("burning");
  });
});

// ------------------------------------------------------------------------------------- R5

describe("R5: the flame icon, from the reading", () => {
  const icon = (world: World, installation: Installation = BASE) => heatStateOf(now(world, installation));

  it.each([
    ["heating", { flame: "on", dhw: "off", ch: "on" }, "burning"],
    ["hot water", { flame: "on", dhw: "on" }, "burning"],
    ["lit, for what is not reported", { flame: "on", dhw: "off", ch: "off" }, "burning"],
    ["hot water, the burner not lit", { flame: "off", dhw: "on", call: "on" }, "off"],
    ["waiting, the call on", { flame: "off", dhw: "off", call: "on" }, "called"],
    ["idle, the call off", { flame: "off", dhw: "off", call: "off" }, "off"],
    ["idle, no call picked", { flame: "off", dhw: "off" }, "off"],
    ["not seen, the call on", { flame: "unavailable", call: "on" }, "called_unknown"],
    ["not seen, the call off", { flame: "unavailable", call: "off" }, "unknown"],
    ["not seen, the call not known", { flame: "unavailable", call: "unknown" }, "unknown"],
    ["not seen, no call picked", { flame: "unavailable" }, "unknown"],
  ] as [string, World, string][])("%s: %s", (_, world, expected) => {
    expect(icon(world)).toBe(expected);
  });

  it("says burning for a flame that burns, whatever the call says", () => {
    for (const call of ["on", "off", "unavailable", null]) expect(icon({ flame: "on", dhw: "off", ch: "on", call }), String(call)).toBe("burning");
  });

  it("does not say called where the flame is on or hot water is on", () => {
    expect(icon({ flame: "off", dhw: "on", call: "on" })).not.toBe("called");
  });
});

// ------------------------------------------------------------------------------------- W35

// W35-D1 (docs/en/development/plans/plan-0.2.6.md): with no pump signal picked the boiler's water
// is drawn moving while the burner burns — to the heating side on burner "heating", to the tank on
// "hot_water" — and into a circuit (each branch of one feeding both) only where a room device
// there is open. A pump signal picked is used as in 0.2.5. Nothing else changes. Written from the
// plan's decision, not from the code.
describe("W35: no pump signal picked — the water is drawn moving while the burner burns", () => {
  const { pump_running: _pump, ...WITHOUT_PUMP } = SIGNALS;
  const NO_PUMP: Installation = { ...BASE, signals: WITHOUT_PUMP };
  const noPump = (world: World, installation: Installation = NO_PUMP, live = true) => now(world, installation, live);
  const A_CALLS = rooms(["A"], ["climate.a"]);
  const moving = (reading: BoilerNow) => reading.circuits.filter((c) => c.moving).map((c) => c.id);

  describe("the burner burns for heating", () => {
    it("moves the heating side, not the tank's, and each circuit only where a room device is open", () => {
      const reading = noPump({ ...HEATING, calling: A_CALLS });
      expect(reading).toMatchObject({
        pump: "none", burner: "heating", valve: "heating",
        heatingHeated: true, heatingMoving: true, tankHeated: false, tankMoving: false,
      });
      expect(circuitOf(reading, "A")).toMatchObject({ open: "open", state: "heat", heated: true, moving: true });
      // B has no room open: not moving, and the states and their words are 0.2.5's.
      expect(circuitOf(reading, "B")).toMatchObject({ open: "closed", state: "no_room", heated: false, moving: false });
      expect(heatStateOf(reading)).toBe("burning");
    });

    it("moves both circuits where both have a room device open, and neither where none has", () => {
      expect(moving(noPump({ ...HEATING, calling: rooms(["A", "B"], ["climate.a", "climate.c"]) }))).toEqual(["A", "B"]);
      const none = noPump({ ...HEATING, calling: rooms([]) });
      expect(moving(none)).toEqual([]);
      // The boiler's own pipes move: the water goes through the boiler, its way beyond not known.
      expect(none.heatingMoving).toBe(true);
      expect(none.circuits.map((c) => c.state)).toEqual(["no_room", "no_room"]);
      expect(none.circuits.some((c) => c.heated)).toBe(false);
    });

    it("does not read a pump entity that is not picked, whatever the states hold under it", () => {
      for (const pump of ["on", "off", "unavailable", "unknown", "ON", ""]) {
        const reading = noPump({ ...HEATING, pump, calling: A_CALLS });
        expect(reading.pump, pump).toBe("none");
        expect(reading.heatingMoving, pump).toBe(true);
        expect(moving(reading), pump).toEqual(["A"]);
      }
    });

    it("is the burner heating for CH mode on with hot water not known, and with no hot water on the boiler", () => {
      const reading = noPump({ flame: "on", dhw: "unavailable", ch: "on", calling: A_CALLS });
      expect(reading).toMatchObject({ burner: "heating", valve: "heating", heatingMoving: true, tankMoving: false });
      const single = {
        ...BASE,
        boiler: { type: "single", dhw: "none", condensing: true },
        signals: { flame: SIGNALS.flame },
      } as Installation;
      const lit = noPump({ flame: "on", calling: A_CALLS }, single);
      expect(lit).toMatchObject({ burner: "heating", heatingMoving: true, tankMoving: false });
      expect(moving(lit)).toEqual(["A"]);
    });

    it("moves the boiler's pipes, not a circuit, where the rooms are not known", () => {
      for (const calling of [null, { state: "unknown" }, { state: "unavailable", circuits: ["A"] }, { state: "abc", circuits: ["A"] }, { state: "", circuits: ["A"] }]) {
        const reading = noPump({ ...HEATING, calling });
        const where = JSON.stringify(calling);
        expect(reading.roomsKnown, where).toBe(false);
        expect(reading.heatingMoving, where).toBe(true);
        expect(moving(reading), where).toEqual([]);
        expect(reading.circuits.map((c) => c.state), where).toEqual(["rooms_unknown", "rooms_unknown"]);
        expect(reading.circuits.some((c) => c.heated), where).toBe(false);
      }
    });

    it("moves the boiler's pipes, not a circuit, where Calling for heat is not picked at all", () => {
      const installation = { ...NO_PUMP, entities: { boiler_called: ENTITIES.boiler_called } } as Installation;
      const reading = noPump({ ...HEATING, calling: rooms(["A"]) }, installation);
      expect(reading.roomsKnown).toBe(false);
      expect(reading.heatingMoving).toBe(true);
      expect(moving(reading)).toEqual([]);
    });

    it("keeps a mixing valve closed for safety out of the water, the others moving", () => {
      const MIXER = { ...circuit("M", "mixing_valve", [["climate.m", "underfloor"]]), mixing_drive: "position" as const };
      const installation: Installation = { ...NO_PUMP, circuits: [BASE.circuits[0], MIXER] };
      const reading = noPump(
        {
          ...HEATING, control: "heating", calling: rooms(["A", "M"], ["climate.a", "climate.m"]),
          controlAttributes: {
            mixing_circuits: [{
              circuit: "M", drive: "position", target: 32, mixed_water: 48, command: 0, read_back: 0,
              state: "safety", safety: "too_hot", valve_not_closing: false, drive_failed: false,
            }],
          },
        },
        installation,
      );
      expect(circuitOf(reading, "M")).toMatchObject({ open: "closed", safetyClosed: true, moving: false, heated: false });
      expect(circuitOf(reading, "A")).toMatchObject({ moving: true, heated: true });
      expect(reading.heatingMoving).toBe(true);
    });

    it("draws a past moment's burn the same, from the recorded states alone", () => {
      const world: World = { ...HEATING, calling: rooms(["A"]) }; // as the recorder kept it: no calling_zones
      const past = noPump(world, NO_PUMP, false);
      const live = noPump(world);
      expect(past.live).toBe(false);
      expect(past.heatingMoving).toBe(true);
      expect(moving(past)).toEqual(["A"]);
      expect(past.circuits).toEqual(live.circuits);
      // A recorded stale pump verdict is nothing to a pump not picked; today's stale flame is not
      // believed for a past moment, as before.
      const stale = noPump({ ...world, problems: { signals: { flame: "stale", pump_running: "stale" } } }, NO_PUMP, false);
      expect(stale.flame).toBe("on");
      expect(stale.heatingMoving).toBe(true);
    });
  });

  describe("the burner burns for hot water", () => {
    it("moves the tank's loop, not the heating side, and no circuit", () => {
      for (const ch of ["on", "off", "unavailable", undefined]) {
        const reading = noPump({ flame: "on", dhw: "on", ch, calling: A_CALLS });
        expect(reading, String(ch)).toMatchObject({
          burner: "hot_water", valve: "hot_water",
          tankHeated: true, tankMoving: true, heatingHeated: false, heatingMoving: false,
        });
        expect(reading.circuits.map((c) => c.state), String(ch)).toEqual(["none", "none"]);
        expect(moving(reading), String(ch)).toEqual([]);
        expect(reading.circuits.some((c) => c.heated)).toBe(false);
        expect(heatStateOf(reading)).toBe("burning");
      }
    });

    it("moves it with the rooms not known too", () => {
      const reading = noPump({ flame: "on", dhw: "on", calling: null });
      expect(reading).toMatchObject({ tankMoving: true, heatingMoving: false });
      expect(reading.circuits.map((c) => c.state)).toEqual(["none", "none"]);
    });
  });

  describe("a circuit that feeds both kinds, each branch on its own", () => {
    const BOTH_NO_PUMP: Installation = { ...BOTH, signals: WITHOUT_PUMP };
    const main = (calling: Rooms | null, live = true) => circuitOf(noPump({ ...HEATING, calling }, BOTH_NO_PUMP, live), "main");

    it("opens the floor's branch only where the floor's room calls", () => {
      const c = main(rooms(["main"], ["climate.f"]));
      expect(c).toMatchObject({ open: "open", moving: true, state: "heat" });
      expect(c.branches).toEqual({ radiator: "closed", floor: "open" });
    });

    it("opens the radiator's branch only where the radiator's room calls", () => {
      const c = main(rooms(["main"], ["climate.d"]));
      expect(c).toMatchObject({ open: "open", moving: true });
      expect(c.branches).toEqual({ radiator: "open", floor: "closed" });
    });

    it("opens both where both call", () => {
      const c = main(rooms(["main"], ["climate.f", "climate.d"]));
      expect(c.branches).toEqual({ radiator: "open", floor: "open" });
      expect(c.moving).toBe(true);
    });

    it("moves no branch where the circuit is closed", () => {
      const c = main(rooms([]));
      expect(c).toMatchObject({ open: "closed", moving: false });
      expect(c.branches).toEqual({ radiator: "closed", floor: "closed" });
    });

    it("reads the recorded kinds, and a malformed record never opens a branch", () => {
      const floor = main(rooms(["main"], undefined, { main: ["floor"] }));
      expect(floor).toMatchObject({ moving: true });
      expect(floor.branches).toEqual({ radiator: "closed", floor: "open" });
      const unknown = main(rooms(["main"], undefined, { main: ["unknown"] }));
      expect(unknown).toMatchObject({ open: "unknown", moving: false });
      expect(unknown.branches).toEqual({ radiator: "unknown", floor: "unknown" });
      for (const bad of ["floor", [], ["convector"], ["floor", "floor"], [7], null, {}]) {
        const c = main(rooms(["main"], [], { main: bad }));
        expect(c.branches, JSON.stringify(bad)).toEqual({ radiator: "unknown", floor: "unknown" });
        expect(c.open, JSON.stringify(bad)).not.toBe("open");
        expect(c.moving, JSON.stringify(bad)).toBe(false);
      }
    });

    it("does not know a branch where a split room calls, and moves neither", () => {
      const split: Installation = {
        ...NO_PUMP,
        circuits: [
          circuit("main", "unmixed_shared", [["climate.f", "underfloor"], ["climate.x", "radiator"]]),
          circuit("other", "unmixed_shared", [["climate.x", "radiator"]]),
        ],
      };
      const reading = noPump({ ...HEATING, calling: rooms(["main", "other"], ["climate.x"]) }, split);
      expect(circuitOf(reading, "main")).toMatchObject({ open: "unknown", moving: false, state: "heat_unknown" });
      expect(circuitOf(reading, "main").branches).toEqual({ radiator: "unknown", floor: "unknown" });
      expect(reading.heatingMoving).toBe(true);
    });
  });

  describe("nothing moves where the burner does not burn for what the page draws", () => {
    const worlds: [string, World][] = [
      ["idle, the call off", { flame: "off", dhw: "off", call: "off" }],
      ["idle, no call picked", { flame: "off", dhw: "off" }],
      ["waiting, called", { flame: "off", dhw: "off", call: "on" }],
      ["waiting, called, Control state heating", { flame: "off", dhw: "off", call: "on", control: "heating" }],
      ["hot water, the burner not lit", { flame: "off", dhw: "on", call: "on" }],
      ["hot water, the burner not lit, not called", { flame: "off", dhw: "on", call: "off" }],
      ["the flame unavailable", { flame: "unavailable", dhw: "off", ch: "on", call: "on" }],
      ["the flame unknown", { flame: "unknown", dhw: "off", ch: "on", call: "on" }],
      ["the flame empty", { flame: "", dhw: "off", ch: "on", call: "on" }],
      ["the flame in capitals", { flame: "ON", dhw: "off", ch: "on", call: "on" }],
      ["the flame not among the states", { dhw: "off", ch: "on", call: "on" }],
      ["lit, CH mode off and hot water off", { flame: "on", dhw: "off", ch: "off", call: "on" }],
      ["lit, hot water and CH mode not known", { flame: "on", dhw: "unavailable", ch: "unavailable", call: "on" }],
    ];

    it.each(worlds)("%s: no water is drawn moving", (_, world) => {
      const reading = noPump({ ...world, calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
      expect(reading.pump).toBe("none");
      expect(reading.heatingMoving).toBe(false);
      expect(reading.tankMoving).toBe(false);
      expect(moving(reading)).toEqual([]);
      expect(reading.heatingHeated).toBe(false);
    });

    it("does not move a call alone, called or not, whatever the rooms say", () => {
      for (const call of ["on", "off", "unavailable", undefined]) {
        for (const control of ["heating", "fallback", "idle", undefined]) {
          const reading = noPump({ flame: "off", dhw: "off", call, control, calling: rooms(["A", "B"], ["climate.a", "climate.c"]) });
          const where = `${call} ${control}`;
          expect(reading.heatingMoving, where).toBe(false);
          expect(moving(reading), where).toEqual([]);
          expect(reading.circuits.some((c) => c.heated), where).toBe(false);
        }
      }
    });

    it("does not believe a flame that Signal problems calls stale, unavailable or off the map, now", () => {
      for (const verdict of ["stale", "unavailable", "weird", 3, null]) {
        const reading = noPump({ ...HEATING, calling: A_CALLS, problems: { signals: { flame: verdict } } });
        expect(reading.flame, String(verdict)).toBe("unknown");
        expect(reading.heatingMoving, String(verdict)).toBe(false);
        expect(moving(reading), String(verdict)).toEqual([]);
      }
      // A verdict that says ok changes nothing; a verdict on a pump that is not picked is nothing.
      const ok = noPump({ ...HEATING, calling: A_CALLS, problems: { signals: { flame: "ok", pump_running: "stale" } } });
      expect(ok.heatingMoving).toBe(true);
    });

    it("does not move the water where the flame shares its entity with CH mode or with hot water", () => {
      for (const two of ["ch_active", "dhw_active"] as const) {
        const installation = { ...NO_PUMP, signals: { ...WITHOUT_PUMP, [two]: WITHOUT_PUMP.flame } } as Installation;
        const reading = noPump({ flame: "on", dhw: "on", ch: "on", calling: A_CALLS }, installation);
        expect(reading.flame, two).toBe("unknown");
        expect(reading.heatingMoving, two).toBe(false);
        expect(reading.tankMoving, two).toBe(false);
        expect(moving(reading), two).toEqual([]);
      }
    });

    it("does not move the water where no flame is picked at all", () => {
      const installation = { ...NO_PUMP, signals: { dhw_active: SIGNALS.dhw_active, ch_active: SIGNALS.ch_active } } as Installation;
      const reading = noPump({ dhw: "off", ch: "on", call: "on", calling: A_CALLS }, installation);
      expect(reading.burner).toBe("unknown");
      expect(reading.heatingMoving).toBe(false);
      expect(moving(reading)).toEqual([]);
    });

    it("does not move the water with no signals picked at all, or malformed ones", () => {
      for (const signals of [{}, null, undefined, "x", [], { flame: 3 }, { flame: "" }]) {
        const installation = { ...BASE, signals } as unknown as Installation;
        const reading = noPump({ ...HEATING, call: "on", calling: A_CALLS }, installation);
        const where = JSON.stringify(signals);
        expect(reading.heatingMoving, where).toBe(false);
        expect(reading.tankMoving, where).toBe(false);
        expect(moving(reading), where).toEqual([]);
      }
    });
  });

  describe("a pump signal picked is used as in 0.2.5, not instead of the burner but as well", () => {
    it("on: the water moves as the signal says, also with the flame out", () => {
      const waiting = now({ flame: "off", dhw: "off", call: "on", pump: "on", calling: A_CALLS });
      expect(waiting).toMatchObject({ heatingMoving: true, heatingHeated: false });
      expect(circuitOf(waiting, "A")).toMatchObject({ state: "flows", moving: true, heated: false });
      expect(circuitOf(waiting, "B")).toMatchObject({ state: "bypass", moving: false });
      // The same world with no pump signal picked: no flame, nothing moves, nothing flows.
      const without = noPump({ flame: "off", dhw: "off", call: "on", calling: A_CALLS });
      expect(without.heatingMoving).toBe(false);
      expect(without.circuits.map((c) => c.state)).toEqual(["none", "none"]);
      const hot = now({ flame: "off", dhw: "on", pump: "on" });
      expect(hot).toMatchObject({ tankMoving: true, tankHeated: false });
    });

    it.each(["off", "unavailable", "unknown", "", "ON", null])("%j while the burner burns for heating: nothing moves", (pump) => {
      const reading = now({ ...HEATING, pump, calling: A_CALLS });
      expect(reading.heatingMoving).toBe(false);
      expect(reading.tankMoving).toBe(false);
      expect(moving(reading)).toEqual([]);
      expect(reading.heatingHeated).toBe(true);
    });

    it.each(["off", "unavailable", null])("%j while the burner burns for hot water: nothing moves", (pump) => {
      const reading = now({ flame: "on", dhw: "on", pump, calling: A_CALLS });
      expect(reading.tankMoving).toBe(false);
      expect(reading.heatingMoving).toBe(false);
      expect(reading.tankHeated).toBe(true);
    });

    it("not known by Signal problems, now: nothing moves; a past moment believes what was recorded", () => {
      const world: World = { ...HEATING, pump: "on", calling: A_CALLS, problems: { signals: { pump_running: "stale" } } };
      const live = now(world);
      expect(live.pump).toBe("unknown");
      expect(live.heatingMoving).toBe(false);
      expect(moving(live)).toEqual([]);
      const past = now(world, BASE, false);
      expect(past.pump).toBe("on");
      expect(past.heatingMoving).toBe(true);
      expect(moving(past)).toEqual(["A"]);
    });

    it("shared with another signal: nothing moves, the burner burning or not", () => {
      for (const other of ["flame", "dhw_active", "ch_active"] as const) {
        const installation = { ...BASE, signals: { ...SIGNALS, pump_running: SIGNALS[other] } } as Installation;
        for (const world of [{ ...HEATING }, { flame: "on", dhw: "on" }] as World[]) {
          const reading = now({ ...world, ch: "on", calling: A_CALLS }, installation);
          const where = `${other} ${JSON.stringify(world)}`;
          expect(reading.pump, where).toBe("unknown");
          expect(reading.heatingMoving, where).toBe(false);
          expect(reading.tankMoving, where).toBe(false);
          expect(moving(reading), where).toEqual([]);
        }
      }
    });

    it("a pump picked as an empty or malformed entry is not picked: the water moves by the burner", () => {
      for (const entry of ["", null, 5, [], {}, true]) {
        const installation = { ...BASE, signals: { ...WITHOUT_PUMP, pump_running: entry } } as unknown as Installation;
        const reading = now({ ...HEATING, pump: "off", calling: A_CALLS }, installation);
        expect(reading.pump, JSON.stringify(entry)).toBe("none");
        expect(reading.heatingMoving, JSON.stringify(entry)).toBe(true);
      }
    });
  });

  describe("nothing else changes", () => {
    const callings: (Rooms | null)[] = [
      null,
      { state: "unknown" },
      rooms([]),
      rooms(["A"]),
      rooms(["A"], ["climate.a"]),
      rooms(["A", "B"], ["climate.a", "climate.c"]),
      rooms(["A", "B"], [], { A: ["convector"], B: ["floor", "floor"] }),
      { state: "1", circuits: "A" },
    ];
    const flames = ["on", "off", "unavailable", "", undefined];
    const dhws = ["on", "off", "unknown", undefined];
    const chs = ["on", "off", "unknown", undefined];
    const calls = ["on", "off", undefined];

    it("reads everything but the water as with the pump signal not known (0.2.5's reading of both)", () => {
      // A pump not picked and a pump picked but not known were one reading in 0.2.5; the states,
      // the words' inputs and the heated colours must still be one — only the water differs.
      let worlds = 0;
      for (const flame of flames) for (const dhw of dhws) for (const ch of chs) for (const call of calls) {
        for (const calling of callings) {
          const world: World = { flame, dhw, ch, call, calling };
          const picked = now(world);
          const without = noPump(world);
          const where = JSON.stringify(world);
          expect(picked.pump, where).toBe("unknown");
          expect(without.pump, where).toBe("none");
          const strip = (r: BoilerNow) => ({
            ...r,
            pump: null,
            heatingMoving: null,
            tankMoving: null,
            circuits: r.circuits.map((c) => ({ ...c, moving: null })),
          });
          expect(strip(without), where).toEqual(strip(picked));
          worlds += 1;
        }
      }
      expect(worlds).toBe(flames.length * dhws.length * chs.length * calls.length * callings.length);
    });

    it("draws the water moving exactly where the burner burns and a room device is open", () => {
      for (const flame of flames) for (const dhw of dhws) for (const ch of chs) for (const call of calls) {
        for (const calling of callings) {
          const reading = noPump({ flame, dhw, ch, call, calling });
          const where = JSON.stringify({ flame, dhw, ch, call, calling, burner: reading.burner });
          expect(reading.heatingMoving, where).toBe(reading.burner === "heating");
          expect(reading.tankMoving, where).toBe(reading.burner === "hot_water");
          // Never both sides, and the moving side is the one the three-way valve sends to.
          expect(reading.heatingMoving && reading.tankMoving, where).toBe(false);
          if (reading.heatingMoving) expect(reading.valve, where).toBe("heating");
          if (reading.tankMoving) expect(reading.valve, where).toBe("hot_water");
          for (const c of reading.circuits) {
            expect(c.moving, where).toBe(reading.burner === "heating" && c.open === "open");
            // Water in a circuit means water in the boiler's pipes, and a circuit moves only
            // where its rooms are known and open.
            if (c.moving) expect(reading.heatingMoving, where).toBe(true);
            if (c.moving) expect(reading.roomsKnown, where).toBe(true);
            // Heat is still only the state "heat": the burner heating and a room device open.
            expect(c.heated, where).toBe(c.state === "heat");
            if (c.heated) expect(c.moving, where).toBe(true);
          }
        }
      }
    });
  });
});
