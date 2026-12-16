import { describe, expect, it } from "vitest";
import { boilerNow } from "./boiler-now";
import type { LiveInputs } from "./live";
import { localize } from "./localize";
import {
  circuitKind,
  drawSchematic,
  emittersOf,
  hotWaterOf,
  ownPump,
  schematicView,
  viewBoxOf,
} from "./schematic";
import type { Paths } from "./schematic";
import type { CircuitInfo, HassEntity, Installation } from "./types";

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

function circuit(id: string, control: CircuitInfo["control"], zones: [string, string][], extra = {}): CircuitInfo {
  return {
    id, name: id, control, fixed_temperature: null, max_flow: null, needed: null,
    zones: zones.map(([entity_id, emitter]) => ({ entity_id, emitter: emitter as "radiator" | "underfloor" })),
    ...extra,
  };
}

const INSTALLATION: Installation = {
  entry_id: "e", title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [
    circuit("radiators", "unmixed_shared", [["climate.a", "radiator"], ["climate.b", "radiator"]]),
    circuit("floor", "passive_fixed", [["climate.c", "underfloor"]], { fixed_temperature: 35 }),
  ],
  signals: {
    flame: "binary_sensor.flame", flow: "sensor.flow", return: "sensor.return",
    dhw_active: "binary_sensor.dhw", pressure: "sensor.pressure", outdoor: "sensor.outdoor",
    modulation: "sensor.modulation",
  },
  weather: null,
  entities: { demand_count: "sensor.calling", boiler_called: "binary_sensor.called" },
  curve: null,
  short_burn_min: 10,
};

function inputs(states: HassEntity[], installation = INSTALLATION, language = "en"): LiveInputs {
  return {
    installation, language,
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
  };
}

// The plugin's "Calling for heat": how many rooms call, and the circuits they are on. Without
// `calling_zones` (as a past moment's samples hold it): a circuit it names has a room open unless
// it holds a room that is also on another circuit (W31, R3 rule 5).
const calling = (...circuits: string[]) =>
  entity("sensor.calling", String(circuits.length), { calling_circuits: circuits });
const called = (state: string) => entity("binary_sensor.called", state);

/** The drawing of the old "mode" and "circuits taking water" (W31.3: `drawSchematic` now takes the
 * reading `boilerNow` makes of the states): `heat` is the burner heating with the pump running,
 * `dhw` hot water with the pump running, `idle` the burner off with the pump off; the circuits in
 * `active` have a room device open, the others none. Every circuit's rooms are its own, so none is
 * split. The geometry tests below are those of before, kept as they were. */
function drawMode(layout: Installation, mode: "heat" | "dhw" | "idle", active: Set<string>, warn: Set<string> = new Set()) {
  const ids = {
    flame: "binary_sensor.w31_flame",
    dhw_active: "binary_sensor.w31_dhw",
    ch_active: "binary_sensor.w31_ch",
    pump_running: "binary_sensor.w31_pump",
  };
  const own: Installation = {
    ...layout,
    signals: { ...layout.signals, ...ids },
    entities: { ...layout.entities, demand_count: "sensor.w31_calling" },
    circuits: layout.circuits.map((c) => ({ ...c, zones: c.zones.map((z, k) => ({ ...z, entity_id: `${c.id}.${k}` })) })),
  };
  const flag = (on: boolean) => (on ? "on" : "off");
  const states = [
    entity(ids.flame, flag(mode !== "idle")),
    entity(ids.dhw_active, flag(mode === "dhw")),
    entity(ids.ch_active, flag(mode === "heat")),
    entity(ids.pump_running, flag(mode !== "idle")),
    // A circuit with a room open has every kind of device it feeds open (what the old pair meant):
    // the recorded `calling_emitters` says so, as the plugin gives it (R3 rule 3).
    entity("sensor.w31_calling", String(active.size), {
      calling_circuits: [...active],
      calling_emitters: Object.fromEntries(
        layout.circuits
          .filter((c) => active.has(c.id))
          .map((c) => [c.id, [...new Set(c.zones.map((z) => (z.emitter === "underfloor" ? "floor" : "radiator")))].sort()]),
      ),
    }),
  ];
  return drawSchematic(layout, boilerNow(inputs(states, own), true), warn);
}

describe("what the settings say", () => {
  it("draws a tank, the boiler's own hot water, or none, from the boiler's type", () => {
    expect(hotWaterOf({ type: "single_tank", dhw: "storage", condensing: true })).toBe("tank");
    expect(hotWaterOf({ type: "combi", dhw: "combi", condensing: true })).toBe("instant");
    expect(hotWaterOf({ type: "combi_tank", dhw: "storage", condensing: true })).toBe("instant");
    expect(hotWaterOf({ type: "single", dhw: "none", condensing: true })).toBe("none");
  });

  it("falls back to the hot-water kind for an entry without a boiler type", () => {
    expect(hotWaterOf({ type: null, dhw: "storage", condensing: true })).toBe("tank");
    expect(hotWaterOf({ type: null, dhw: "combi", condensing: true })).toBe("instant");
    expect(hotWaterOf({ type: null, dhw: "none", condensing: true })).toBe("none");
  });

  it("names how each circuit is fed", () => {
    expect(circuitKind(circuit("x", "unmixed_shared", []))).toBe("direct");
    expect(circuitKind(circuit("x", "passive_fixed", []))).toBe("fixed_valve");
    expect(circuitKind(circuit("x", "separate", []))).toBe("other");
    expect(circuitKind(circuit("x", "through_boiler", []))).toBe("boiler_mixed");
  });

  it("draws what a circuit's rooms are heated by, both where it feeds both (N31)", () => {
    const both = circuit("x", "unmixed_shared", [["a", "radiator"], ["b", "underfloor"]]);
    expect(emittersOf(both)).toEqual(["radiator", "floor"]);
    expect(emittersOf(circuit("x", "unmixed_shared", [["a", "underfloor"]]))).toEqual(["floor"]);
    expect(emittersOf(circuit("x", "unmixed_shared", [["a", "radiator"]]))).toEqual(["radiator"]);
    expect(emittersOf(circuit("x", "unmixed_shared", [["a", "convector"]]))).toEqual(["radiator"]);
    expect(emittersOf(circuit("x", "unmixed_shared", []))).toEqual(["radiator"]); // rooms not known yet
  });
});

// W31: `modeOf` is gone — a call is not heating. What the water does is the burner's reading
// (`boilerNow`, its own tests in boiler-now.test.ts), carried by the drawing as `now`.
describe("what the water does now", () => {
  const flame = (state: string) => entity("binary_sensor.flame", state);
  const burner = (states: HassEntity[]) => schematicView(inputs(states)).now.burner;

  it("is hot water while the boiler reports it", () => {
    expect(burner([entity("binary_sensor.dhw", "on"), flame("on"), called("on"), calling("radiators")])).toBe("hot_water");
    expect(burner([entity("binary_sensor.dhw", "on"), flame("off"), called("on")])).toBe("hot_water_unlit");
  });
  it("is heating only while the burner burns for heating — the call alone is not heating", () => {
    expect(burner([flame("on"), entity("binary_sensor.dhw", "off"), called("unknown")])).toBe("heating");
    expect(burner([flame("off"), entity("binary_sensor.dhw", "off"), called("on"), calling()])).toBe("waiting");
    expect(burner([called("on"), calling()])).toBe("unknown"); // no flame reading: not seen
  });
  it("is idle or waiting while the burner is known unlit — rooms calling alone do not make the water flow", () => {
    expect(burner([flame("off"), calling("radiators"), called("off")])).toBe("idle");
    expect(burner([flame("off"), calling("radiators")])).toBe("idle");
    expect(burner([])).toBe("unknown");
  });
});

describe("the drawing", () => {
  it("lets the water flow only to the circuits taking it", () => {
    const { paths, circuits } = drawMode(INSTALLATION, "heat", new Set(["radiators"]));
    expect(circuits.map((c) => [c.id, c.active])).toEqual([["radiators", true], ["floor", false]]);
    expect(paths.radOn).not.toBe("");
    expect(paths.floorOff).not.toBe("");
    expect(paths.floorOn).toBe("");
    expect(paths.pumpOn).not.toBe("");
    expect(paths.pumpOff).not.toBe("");
    expect(paths.flow).not.toBe("");
  });

  it("charges the tank and stills the circuits while hot water has priority", () => {
    const { paths, circuits } = drawMode(INSTALLATION, "dhw", new Set(["radiators"]));
    expect(circuits.every((c) => !c.active)).toBe(true);
    expect(paths.coilOn).not.toBe("");
    expect(paths.coilOff).toBe("");
  });

  it("moves no water while idle", () => {
    const { paths } = drawMode(INSTALLATION, "idle", new Set());
    expect(paths.flow).toBe("");
    expect(paths.red).toBe("");
    expect(paths.tapHot).not.toBe(""); // the tank's stored hot water, in its own pipe
  });

  it("gives a combi its hot water at the boiler and draws no tank", () => {
    const combi = { ...INSTALLATION, boiler: { type: "combi", dhw: "combi", condensing: true } };
    const { paths, hotWater } = drawMode(combi, "dhw", new Set());
    expect(hotWater).toBe("instant");
    expect(paths.coilOn + paths.coilOff).toBe("");
    expect(paths.flow).toContain("M60 300H30");
  });

  it("spreads the circuits across their room", () => {
    const three = { ...INSTALLATION, circuits: [INSTALLATION.circuits[0], INSTALLATION.circuits[1], circuit("x", "separate", [])] };
    const xs = drawMode(three, "idle", new Set()).circuits.map((c) => c.cx);
    expect(xs).toEqual([530, 710, 890]);
  });

  it("splits a circuit that feeds both into a radiator and a floor, both moving (N31)", () => {
    const both = {
      ...INSTALLATION,
      circuits: [circuit("main", "unmixed_shared", [["a", "radiator"], ["b", "underfloor"]])],
    };
    const on = drawMode(both, "heat", new Set(["main"]));
    expect(on.circuits[0].emitters).toEqual(["radiator", "floor"]);
    expect(on.paths.branchRadOn).not.toBe("");
    expect(on.paths.branchFloorOn).not.toBe("");
    expect(on.paths.radOn + on.paths.floorOn).toBe(""); // each in a path of its own, its colours its own
    // Water moves down both branches from the tee, through both emitters, and back.
    const sx = on.circuits[0].cx - 25;
    expect(on.paths.flow.split(`M${sx} 255H`)).toHaveLength(3);
    expect(on.paths.flow).toContain(on.paths.branchFloorOn);
    expect(on.paths.flow).toMatch(/M[\d.]+ 302V358/); // down the radiator's bars
    expect(on.paths.flow).toMatch(/V414H/); // both returns
    const off = drawMode(both, "heat", new Set());
    expect(off.paths.branchRadOff).not.toBe("");
    expect(off.paths.branchFloorOff).not.toBe("");
    expect(off.paths.branchRadOn + off.paths.branchFloorOn).toBe("");
    expect(off.paths.flow).not.toContain(off.paths.branchFloorOff);
    expect(off.paths.flow).not.toContain(`M${sx} 255H`);
  });

  it("moves a radiator's water down its bars while it takes it (N22)", () => {
    const { paths } = drawMode(INSTALLATION, "heat", new Set(["radiators"]));
    expect(paths.flow).toMatch(/M[\d.]+ 300V380/);
    const still = drawMode(INSTALLATION, "heat", new Set());
    expect(still.paths.flow).not.toMatch(/M[\d.]+ 300V380/);
  });

  it("draws a boiler with no circuits", () => {
    const none = { ...INSTALLATION, circuits: [] };
    const { paths, circuits } = drawMode(none, "idle", new Set());
    expect(circuits).toEqual([]);
    expect(paths.body).not.toBe("");
  });
});

// The boxes a path's strokes cover, `half` its stroke's half width: straight pieces as drawn, an
// arc as the box of its ends grown up and down by its radius (the drawing's arcs — the pumps'
// circles and the tank's caps — all join two points at one height).
interface Box {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

function boxes(d: string, half: number): Box[] {
  const tokens = d.match(/[A-Za-z]|-?\d*\.?\d+/g) ?? [];
  const out: Box[] = [];
  let i = 0;
  let x = 0;
  let y = 0;
  let startX = 0;
  let startY = 0;
  let command = "";
  const num = () => Number(tokens[i++]);
  const to = (nx: number, ny: number, grow = 0) => {
    out.push({
      x1: Math.min(x, nx) - half, x2: Math.max(x, nx) + half,
      y1: Math.min(y, ny) - half - grow, y2: Math.max(y, ny) + half + grow,
    });
    x = nx;
    y = ny;
  };
  while (i < tokens.length) {
    if (/[A-Za-z]/.test(tokens[i])) command = tokens[i++];
    switch (command) {
      case "M":
        x = startX = num();
        y = startY = num();
        command = "L";
        break;
      case "L":
        to(num(), num());
        break;
      case "H":
        to(num(), y);
        break;
      case "V":
        to(x, num());
        break;
      case "h":
        to(x + num(), y);
        break;
      case "v":
        to(x, y + num());
        break;
      case "a": {
        i += 1; // the x radius: the arcs join two points at one height
        const r = num();
        i += 3; // rotation and flags
        const dx = num();
        const dy = num();
        if (dy !== 0) throw new Error("an arc this test does not measure");
        to(x + dx, y, r);
        break;
      }
      case "Z":
        to(startX, startY);
        break;
      default:
        throw new Error(`unexpected path command ${command}`);
    }
  }
  return out;
}

const meets = (a: Box, b: Box) => a.x1 < b.x2 && b.x1 < a.x2 && a.y1 < b.y2 && b.y1 < a.y2;

// Every pipe, valve, pump and emitter of the heating, with its stroke's half width.
const HEATING = [
  ["gray", 3.5], ["red", 3.5], ["blue", 3.5], ["mix", 3.5], ["coilOn", 2], ["coilOff", 2],
  ["floorOn", 3], ["floorOff", 3], ["radOn", 0.5], ["radOff", 0.5], ["valveOn", 0.5],
  ["valveOff", 0.5], ["pumps", 0.75], ["branchFloorOn", 3], ["branchFloorOff", 3],
  ["branchRadOn", 0.5], ["branchRadOff", 0.5],
] as const;

// One to five circuits of each kind and emitter — the room right of the tank holds that many.
const LAYOUTS: Installation[] = [INSTALLATION];
for (let n = 1; n <= 5; n++) {
  for (const [control, emitters] of [
    ["unmixed_shared", ["radiator"]],
    ["unmixed_shared", ["underfloor"]],
    ["unmixed_shared", ["radiator", "underfloor"]],
    ["separate", ["radiator"]],
    ["separate", ["radiator", "underfloor"]],
  ] as const) {
    const zones = emitters.map((emitter, k): [string, string] => [`climate.${k}`, emitter]);
    LAYOUTS.push({
      ...INSTALLATION,
      circuits: Array.from({ length: n }, (_, k) => circuit(`c${k}`, control, zones)),
    });
  }
}

// A short fingerprint of a drawing (FNV-1a over its JSON): a change anywhere in it changes this.
function fingerprint(value: unknown): string {
  let hash = 0x811c9dc5;
  for (const char of JSON.stringify(value)) {
    hash ^= char.charCodeAt(0);
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash.toString(16).padStart(8, "0");
}

// One to five circuits that each feed one kind of emitter, of every kind of control.
const SINGLE_LAYOUTS: Installation[] = [INSTALLATION];
for (let n = 1; n <= 5; n++) {
  for (const [control, emitter] of [
    ["unmixed_shared", "radiator"],
    ["unmixed_shared", "underfloor"],
    ["separate", "radiator"],
    ["passive_fixed", "underfloor"],
    ["through_boiler", "radiator"],
  ] as const) {
    SINGLE_LAYOUTS.push({
      ...INSTALLATION,
      circuits: Array.from({ length: n }, (_, k) => circuit(`c${k}`, control, [["climate.a", emitter]])),
    });
  }
}

describe("a circuit that feeds one kind of emitter", () => {
  // The paths that came with the split branches are left out, after checking they draw nothing here.
  const before = (drawing: ReturnType<typeof drawSchematic>) => {
    const { branchRadOn, branchRadOff, branchFloorOn, branchFloorOff, ...paths } = drawing.paths;
    expect(branchRadOn + branchRadOff + branchFloorOn + branchFloorOff).toBe("");
    expect(drawing.circuits.some((c) => c.branches)).toBe(false);
    // W31: a circuit's `state` came after these were recorded; what they hold is the rest.
    const circuits = drawing.circuits.map(({ state, ...rest }) => rest);
    return { ...drawing, circuits, paths };
  };
  const drawn = (layouts: Installation[], names = true) =>
    layouts.map((layout) => {
      const all = new Set(layout.circuits.map((c) => c.id));
      // W31 worded the boiler's state afresh; the recorded drawing holds its place and wrapping,
      // so the words it held then stand in for it.
      const labels = (view: ReturnType<typeof schematicView>, recorded: string) =>
        // Each circuit's own name and how it is fed, under the return pipe, left out on request.
        (names ? view.labels : view.labels.filter((l) => !(view.circuits.some((c) => c.cx === l.x) && l.y > 474))).map(
          (l) => (l.wrap ? { ...l, text: recorded } : l),
        );
      return [
        before(drawMode(layout, "heat", all)),
        before(drawMode(layout, "heat", new Set())),
        before(drawMode(layout, "dhw", all)),
        before(drawMode(layout, "idle", new Set())),
        labels(schematicView(inputs([called("on"), calling(...all)], layout, "en")), "pause between burns"),
        labels(schematicView(inputs([], layout, "pl")), "stoi"),
      ];
    });

  it("is drawn exactly as before the split branches, one to three of them (2026-11-30)", () => {
    // Recorded from dev's drawing before a circuit feeding both was split into two branches, the
    // circuits' own names under them left out (they wrap to their share of the width since). It
    // read 1a822fa3 until the pumps followed the owner's rule (I15, decision 11), then 207a46bb
    // until a lone circuit lost its own pump (the owner, 2026-12-01); the drawing without its
    // pumps did not change either time (below). It read 38d4581f until one or two circuits took
    // a share of 180 each, as three do, beside the tank (U4, 2026-12-07); three to five behind a
    // tank were checked unchanged then, drawing and labels.
    expect(fingerprint(drawn(SINGLE_LAYOUTS.filter((l) => l.circuits.length <= 3), false))).toBe("236549f3");
  });

  it("is drawn and named as recorded, one to five of them", () => {
    // Recorded once four and five circuits kept each inside its share of the width (2026-11-30):
    // a mixer's bypass nearer its pump, and with five its emitter moved right; and once each
    // circuit's name and how it is fed became one block wrapping to its share. Before, the whole
    // set read 33120b0b; until the pumps followed the owner's rule (I15), 1a898fbc; until a lone
    // circuit lost its own pump (2026-12-01), 08c366b6; until one or two circuits took a share of
    // 180 beside the tank (U4, 2026-12-07), becb0956.
    expect(fingerprint(drawn(SINGLE_LAYOUTS))).toBe("a3b1258a");
  });
});

describe("the pumps (I15, decision 11; the owner, 2026-11-30)", () => {
  // The pumps' circles, each as its centre and radius.
  const pumpsOf = (paths: Paths) =>
    [...paths.pumps.matchAll(/M(-?[\d.]+) (-?[\d.]+)a(\d+)/g)].map(([, x, y, r]) => ({
      x: Number(x) + Number(r),
      y: Number(y),
      r: Number(r),
    }));

  it("leave every other part of the drawing as it was, one to five circuits of every kind", () => {
    // Recorded from the drawing before the pumps followed the owner's rule, its pumps left out;
    // again once one or two circuits took a share of 180 beside the tank (U4, 2026-12-07; before:
    // fc871d18, 14cb37a5, 76576ea9).
    const withoutPumps = (layouts: Installation[]) =>
      layouts.map((layout) => {
        const all = new Set(layout.circuits.map((c) => c.id));
        return (["heat", "dhw", "idle"] as const).flatMap((mode) =>
          [all, new Set<string>()].map((active) => {
            const { pumps, pumpOn, pumpOff, ...paths } = drawMode(layout, mode, active).paths;
            return paths;
          }),
        );
      });
    expect(fingerprint(withoutPumps(SINGLE_LAYOUTS))).toBe("dd688c6e");
    expect(fingerprint(withoutPumps(MIXED))).toBe("92179b15");
    expect(fingerprint(withoutPumps(LAYOUTS))).toBe("e86ed6ca");
  });

  it("put the boiler's own pump on its supply, between the boiler and the hot-water valve", () => {
    for (const [type, dhw] of [["single_tank", "storage"], ["combi", "combi"], ["single", "none"]]) {
      for (const layout of [INSTALLATION, { ...INSTALLATION, circuits: [] }]) {
        const boiler = { ...layout, boiler: { type, dhw, condensing: true } };
        const { paths } = drawMode(boiler, "idle", new Set());
        const [first] = pumpsOf(paths);
        expect(first).toEqual({ x: 245, y: 150, r: 13 }); // on the supply pipe, y 150
        // Clear of the boiler's body (to x 210) and of the valve's left port (from x 289), with
        // their strokes and its own.
        expect(first.x - first.r - 0.75 - 210.75).toBeGreaterThanOrEqual(20);
        expect(289 - 0.5 - (first.x + first.r + 0.75)).toBeGreaterThanOrEqual(29);
        const supply = boxes(paths.gray, 0).find((b) => b.y1 === 150 && b.y2 === 150 && b.x1 <= 210 && b.x2 >= 289);
        expect(supply, type).toBeDefined();
      }
    }
  });

  it("turn the boiler's pump while it heats the rooms or charges the tank", () => {
    // W31: the mark follows the pump signal (tests in schematic-now.test.ts); here the pump runs
    // in "heat" and "dhw", not in "idle". A combi's "dhw" row is left to those tests: the pump
    // signal alone says whether its pump turns while the tap runs.
    const mark = "M239 143L253 150L239 157Z";
    const combi = { ...INSTALLATION, boiler: { type: "combi", dhw: "combi", condensing: true } };
    for (const [layout, mode, on] of [
      [INSTALLATION, "heat", true],
      [INSTALLATION, "dhw", true], // charging the tank, through the valve
      [INSTALLATION, "idle", false],
      [combi, "heat", true],
      [combi, "idle", false],
    ] as const) {
      const { paths } = drawMode(layout, mode, new Set());
      expect(paths[on ? "pumpOn" : "pumpOff"], `${layout.boiler.type} ${mode}`).toContain(mark);
      expect(paths[on ? "pumpOff" : "pumpOn"], `${layout.boiler.type} ${mode}`).not.toContain(mark);
    }
  });

  it("give a lone circuit no pump of its own: one circuit, one pump, the boiler's", () => {
    for (const control of ["unmixed_shared", "through_boiler", "passive_fixed", "separate"] as const) {
      for (const emitters of [["radiator"], ["underfloor"], ["radiator", "underfloor"]]) {
        const own = circuit("c", control, emitters.map((e, k): [string, string] => [`climate.${k}`, e]));
        expect(ownPump(circuitKind(own), emittersOf(own), true), `${control} ${emitters}`).toBe(false);
        const { paths, circuits } = drawMode({ ...INSTALLATION, circuits: [own] }, "heat", new Set(["c"]));
        expect(circuits[0].pump, `${control} ${emitters}`).toBe(false);
        expect(pumpsOf(paths), `${control} ${emitters}`).toHaveLength(1); // the boiler's
      }
    }
  });

  it("give a circuit its own pump behind a mixer, or straight from the boiler for underfloor alone", () => {
    const cases: [CircuitInfo["control"], string[], boolean][] = [
      ["unmixed_shared", ["radiator"], false],
      ["unmixed_shared", ["underfloor"], true],
      ["unmixed_shared", ["radiator", "underfloor"], false], // the boiler's pump; its tee as before
      ["unmixed_shared", [], false], // rooms not known yet: drawn as a radiator
      ["through_boiler", ["radiator"], true],
      ["through_boiler", ["underfloor"], true],
      ["through_boiler", ["radiator", "underfloor"], true],
      // Not in the owner's rule: drawn with their mixer, so with its pump, as before.
      ["passive_fixed", ["underfloor"], true],
      ["separate", ["radiator"], true],
      ["separate", ["radiator", "underfloor"], true],
    ];
    for (const [control, emitters, pump] of cases) {
      const own = circuit("c", control, emitters.map((e, k): [string, string] => [`climate.${k}`, e]));
      expect(ownPump(circuitKind(own), emittersOf(own)), `${control} ${emitters}`).toBe(pump);
      for (const [mode, active] of [["heat", true], ["idle", false]] as const) {
        // Beside a second circuit: a lone circuit has the boiler's pump only (the test above).
        const other = circuit("d", "unmixed_shared", [["climate.other", "radiator"]]);
        const { paths, circuits } = drawMode({ ...INSTALLATION, circuits: [own, other] }, mode, new Set(active ? ["c"] : []));
        expect(circuits[0].pump).toBe(pump);
        const sx = circuits[0].cx - 25;
        const at = pumpsOf(paths).filter((p) => p.x === sx);
        expect(at, `${control} ${emitters}`).toHaveLength(pump ? 1 : 0);
        // Its mark turns while the circuit takes water.
        const marks = (paths.pumpOn + paths.pumpOff).split(/(?=M)/).filter((d) => d.startsWith(`M${sx - 7} `));
        expect(marks).toHaveLength(pump ? 1 : 0);
        if (pump) expect(paths[active ? "pumpOn" : "pumpOff"]).toContain(marks[0]);
      }
    }
  });

  it("draw the owner's three cases: one circuit with both, separate ones, mixed ones", () => {
    const zones = (...emitters: string[]) => emitters.map((e, k): [string, string] => [`climate.${e}${k}`, e]);
    const count = (circuits: CircuitInfo[]) =>
      pumpsOf(drawMode({ ...INSTALLATION, circuits }, "heat", new Set()).paths).length;
    // One circuit with both kinds: the boiler's pump only.
    expect(count([circuit("one", "unmixed_shared", zones("radiator", "underfloor"))])).toBe(1);
    // Separate circuits without a mixer: the boiler's pump and one before the underfloor.
    expect(count([circuit("r", "unmixed_shared", zones("radiator")), circuit("f", "unmixed_shared", zones("underfloor"))])).toBe(2);
    // With a mixer: the boiler's pump and one before each mixed circuit.
    expect(count([circuit("r", "through_boiler", zones("radiator")), circuit("f", "through_boiler", zones("underfloor"))])).toBe(3);
  });
});

// One to five circuits with one feeding both at each place — direct or behind a mixer — beside
// circuits of every kind, a mixer or another circuit feeding both among them.
const BOTH = [["a", "radiator"], ["b", "underfloor"]] as [string, string][];
const MIXED: Installation[] = [];
for (let n = 1; n <= 5; n++) {
  for (let at = 0; at < n; at++) {
    for (const own of ["unmixed_shared", "separate"] as const) {
      for (const [control, zones] of [
        ["unmixed_shared", [["a", "radiator"]]],
        ["unmixed_shared", [["a", "underfloor"]]],
        ["separate", [["a", "radiator"]]],
        ["passive_fixed", [["a", "underfloor"]]],
        ["unmixed_shared", BOTH],
        ["through_boiler", BOTH],
      ] as const) {
        MIXED.push({
          ...INSTALLATION,
          circuits: Array.from({ length: n }, (_, k) =>
            k === at ? circuit(`c${k}`, own, BOTH) : circuit(`c${k}`, control, zones as [string, string][]),
          ),
        });
      }
    }
  }
}

// A circuit's share of the width: its slot — 180 for one to three, the 540 shared by four or five.
const slotOf = (layout: Installation, cx: number) => {
  const width = Math.min(180, 540 / layout.circuits.length);
  return { from: cx - width / 2, to: cx + width / 2 };
};
const inSlot = (slot: { from: number; to: number }) => (b: Box) =>
  (b.x1 + b.x2) / 2 > slot.from && (b.x1 + b.x2) / 2 < slot.to;
const key = (b: Box) => `${b.x1} ${b.y1} ${b.x2} ${b.y2}`;
const allBoxes = (paths: Paths) => HEATING.flatMap(([name, half]) => boxes(paths[name], half));

// The pipes as lines (their arcs, the tees' dots and the pumps, left out), joined where one's end
// lies on another; the boiler's supply and return headers left out, so each circuit stands alone.
function pipeGroups(paths: Paths) {
  const lines = (["red", "mix", "blue", "gray"] as const)
    .flatMap((name) => boxes(paths[name], 0))
    .filter((b) => b.x1 === b.x2 || b.y1 === b.y2)
    .filter((b) => !(b.y1 === b.y2 && (b.y1 === 150 || b.y1 === 470)));
  const parent = lines.map((_, k) => k);
  const find = (k: number): number => (parent[k] === k ? k : (parent[k] = find(parent[k])));
  const on = (b: Box, x: number, y: number) => x >= b.x1 && x <= b.x2 && y >= b.y1 && y <= b.y2;
  lines.forEach((a, i) =>
    lines.forEach((b, j) => {
      if (on(b, a.x1, a.y1) || on(b, a.x2, a.y2)) parent[find(i)] = find(j);
    }),
  );
  const at = (x: number, y: number) => {
    const k = lines.findIndex((b) => on(b, x, y));
    return k < 0 ? -1 : find(k);
  };
  return { lines, group: (b: Box) => find(lines.indexOf(b)), at };
}

// Where a path of M, H and V starts and ends.
function ends(d: string): [number, number][] {
  const tokens = d.match(/[MHV]|-?\d*\.?\d+/g) ?? [];
  let x = Number(tokens[1]);
  let y = Number(tokens[2]);
  const start: [number, number] = [x, y];
  for (let i = 3; i < tokens.length; i += 2) {
    if (tokens[i] === "H") x = Number(tokens[i + 1]);
    else y = Number(tokens[i + 1]);
  }
  return [start, [x, y]];
}

describe("a circuit that feeds both, split into two branches (the owner, 2026-11-30)", () => {
  it("keeps its radiator and its floor apart, with nothing drawn between them", () => {
    for (const layout of MIXED) {
      for (const [mode, all] of [["heat", true], ["idle", false]] as const) {
        const { paths, circuits } = drawMode(layout, mode, new Set(all ? layout.circuits.map((c) => c.id) : []));
        for (const c of circuits.filter((c) => c.branches)) {
          const mine = inSlot(slotOf(layout, c.cx));
          const radiator = boxes(paths.branchRadOn + paths.branchRadOff, 0.5).filter(mine);
          const floor = boxes(paths.branchFloorOn + paths.branchFloorOff, 3).filter(mine);
          expect(radiator.length).toBeGreaterThanOrEqual(3); // three bars at least
          expect(floor.length).toBeGreaterThan(0);
          const gapFrom = Math.max(...radiator.map((b) => b.x2));
          const gapTo = Math.min(...floor.map((b) => b.x1));
          expect(gapTo - gapFrom, `${layout.circuits.length} circuits`).toBeGreaterThanOrEqual(32 - 0.05);
          expect(gapFrom).toBeCloseTo(c.branches!.radiator[1], 1); // the bars at a tenth
          expect(gapTo).toBeCloseTo(c.branches!.floor[0], 5);
          // Between the two, from the branches' supply to their return, nothing at all.
          const between = { x1: gapFrom, x2: gapTo, y1: 286, y2: 374 };
          for (const b of allBoxes(paths)) expect(meets(b, between)).toBe(false);
        }
      }
    }
  });

  it("feeds both from a tee below its pump, or the boiler's supply, and returns both to its return", () => {
    for (const layout of MIXED) {
      const { paths, circuits } = drawMode(layout, "heat", new Set(layout.circuits.map((c) => c.id)));
      const pipes = pipeGroups(paths);
      for (const c of circuits.filter((c) => c.branches)) {
        const sx = c.cx - 25;
        const mine = inSlot(slotOf(layout, c.cx));
        // The circuit's own return: the pipe in its share that goes down to the boiler's.
        const drop = pipes.lines.find((b) => b.x1 === b.x2 && b.y2 === 470 && mine(b))!;
        // Just below the pump, and below a mixer's valve; straight from the boiler, where it has
        // no pump of its own (I15), just below the boiler's supply.
        const pump = boxes(paths.pumps, 0).filter((b) => Math.abs((b.x1 + b.x2) / 2 - sx) < 1);
        expect(pump.length > 0).toBe(c.pump);
        expect(c.pump).toBe(c.kind !== "direct" && circuits.length > 1); // one circuit: the boiler's
        // A lone circuit behind a mixer has no pump: the water passes its valve, then the tee.
        const valve = boxes(paths.valveOn + paths.valveOff, 0).filter(
          (b) => Math.abs((b.x1 + b.x2) / 2 - sx) < 14 && b.y1 > 153.5 && b.y2 < 290,
        );
        const pumpBottom = pump.length
          ? Math.max(...pump.map((b) => b.y2))
          : valve.length
            ? Math.max(...valve.map((b) => b.y2))
            : 153.5;
        const supply = pipes.at(sx, pumpBottom + 2);
        const back = pipes.group(drop);
        expect(supply).toBeGreaterThanOrEqual(0);
        expect(supply).not.toBe(back); // the water goes through the emitters, nowhere else
        const supplies = pipes.lines.filter((b) => pipes.group(b) === supply);
        const backs = pipes.lines.filter((b) => pipes.group(b) === back);
        // The tee: below the pump, one branch leaves to the left and one to the right.
        const tee = supplies.filter((b) => b.y1 === b.y2 && b.y1 > pumpBottom && (b.x1 === sx || b.x2 === sx));
        expect(tee.some((b) => b.x1 < sx - 10)).toBe(true);
        expect(tee.some((b) => b.x2 > sx + 10)).toBe(true);
        // The radiator: a supply header over its bars, a return header under them.
        const bars = boxes(paths.branchRadOn, 0).filter(mine);
        const [left, right] = [Math.min(...bars.map((b) => b.x1)), Math.max(...bars.map((b) => b.x2))];
        const [top, bottom] = [Math.min(...bars.map((b) => b.y1)), Math.max(...bars.map((b) => b.y2))];
        const across = (b: Box) => b.y1 === b.y2 && b.x1 <= left + 4 && b.x2 >= right - 4;
        expect(supplies.some((b) => across(b) && b.y1 < top && b.y1 > top - 10)).toBe(true);
        expect(backs.some((b) => across(b) && b.y1 > bottom && b.y1 < bottom + 10)).toBe(true);
        // The floor: its loop starts on the supply and ends on the return.
        const loop = paths.branchFloorOn.split(/(?=M)/).find((d) => mine(boxes(d, 0)[0]))!;
        const [[x0, y0], [x1, y1]] = ends(loop);
        expect(pipes.at(x0, y0)).toBe(supply);
        expect(pipes.at(x1, y1)).toBe(back);
      }
    }
  });

  it("stays inside its own share of the width, clear of everything else drawn", () => {
    for (const layout of MIXED) {
      layout.circuits.forEach((own, k) => {
        if (own.zones.length < 2) return;
        // The same installation with this circuit feeding radiators only: what changed is its
        // branches; the trunk above the tee and below the returns' joint left aside.
        const single = { ...layout, circuits: layout.circuits.map((c, j) => (j === k ? { ...c, zones: [c.zones[0]] } : c)) };
        for (const [mode, all] of [["heat", true], ["idle", false]] as const) {
          const active = new Set(all ? layout.circuits.map((c) => c.id) : []);
          const drawn = drawMode(layout, mode, active);
          const before = new Set(allBoxes(drawMode(single, mode, active).paths).map(key));
          const boxesNow = allBoxes(drawn.paths);
          const slot = slotOf(layout, drawn.circuits[k].cx);
          const near = (b: Box) => b.x2 > slot.from - 20 && b.x1 < slot.to + 20;
          const kept = boxesNow.filter((b) => before.has(key(b)) && near(b));
          const branches = boxesNow.filter((b) => !before.has(key(b)) && b.y1 >= 245 && b.y2 <= 425);
          expect(branches.length).toBeGreaterThan(10);
          const where = `${layout.circuits.map((c) => `${c.control}/${c.zones.length}`).join(" ")}, #${k}`;
          expect(branches.filter((b) => b.x1 < slot.from || b.x2 > slot.to), where).toEqual([]);
          expect(branches.filter((b) => kept.some((other) => meets(b, other))), where).toEqual([]);
          // Behind a mixer, its pump and its valve, higher than on a circuit feeding one kind, meet
          // nothing that stayed: the supply pipe, the next circuit's bypass, the other circuits.
          // Straight from the boiler it has neither (I15).
          const moved = [
            ...boxes(drawn.paths.pumps, 0.75),
            ...boxes(drawn.paths.valveOn + drawn.paths.valveOff, 0.5),
          ].filter((b) => !before.has(key(b)));
          expect(moved.length > 0, where).toBe(drawn.circuits[k].kind !== "direct");
          expect(moved.filter((b) => kept.some((other) => meets(b, other))), where).toEqual([]);
        }
      });
    }
  });

  it("takes its water from a tee about 40 above the two, its pump clear of the supply and the tee", () => {
    // The owner's "variant B" (2026-11-30): the tee, the pump and a mixer's valve higher up, the
    // emitters where they were, for one to five circuits.
    const gaps = new Set<number>();
    for (const layout of MIXED) {
      const { paths, circuits } = drawMode(layout, "heat", new Set(layout.circuits.map((c) => c.id)));
      for (const c of circuits.filter((c) => c.branches)) {
        const sx = c.cx - 25;
        const mine = inSlot(slotOf(layout, c.cx));
        const where = `${layout.circuits.map((c) => `${c.control}/${c.zones.length}`).join(" ")}, ${c.id}`;
        // The tee: the highest pipes from the circuit's drop sideways, below the boiler's supply, one
        // each way (a radiator's header can end under the drop too).
        const sideways = boxes(paths.red + paths.mix, 0).filter(
          (b) => b.y1 === b.y2 && b.y1 > 150 && (b.x1 === sx || b.x2 === sx),
        );
        const teeY = Math.min(...sideways.map((b) => b.y1));
        const tee = sideways.filter((b) => b.y1 === teeY);
        expect(tee, where).toHaveLength(2);
        expect(tee.some((b) => b.x1 < sx) && tee.some((b) => b.x2 > sx)).toBe(true);
        // The emitters' tops: where the floor takes its water, the radiator's bars, the floor's
        // first row.
        const bars = boxes(paths.branchRadOn, 0).filter(mine);
        const loop = boxes(paths.branchFloorOn, 0).filter(mine);
        const barsTop = Math.min(...bars.map((b) => b.y1));
        const loopTop = Math.min(...loop.map((b) => b.y1));
        const firstRow = Math.min(...loop.filter((b) => b.y1 === b.y2).map((b) => b.y1));
        expect(barsTop).toBe(298); // where they were
        expect(firstRow).toBe(300);
        const gap = Math.min(barsTop, loopTop) - teeY;
        gaps.add(gap);
        expect(gap, where).toBeGreaterThanOrEqual(36);
        expect(Math.max(barsTop, firstRow) - teeY, where).toBeLessThanOrEqual(46); // about 40
        // The pump, behind a mixer: clear of the boiler's supply pipe over it and of the tee under
        // it, its dot included, by 4 at least. Straight from the boiler, or a lone circuit: none (I15;
        // the owner, 2026-12-01: one circuit, one pump).
        const pump = boxes(paths.pumps, 0.75).filter((b) => Math.abs((b.x1 + b.x2) / 2 - sx) < 1);
        expect(pump.length > 0, where).toBe(c.pump);
        const supply = boxes(paths.red, 3.5).find((b) => b.y1 === 146.5 && b.y2 === 153.5 && b.x1 <= sx && b.x2 >= sx)!;
        expect(supply).toBeDefined();
        const teeParts = boxes(paths.red + paths.mix, 3.5).filter(
          (b) => mine(b) && b.y1 < teeY && b.y2 > teeY && b.y2 - b.y1 <= 13 + 1e-9,
        );
        expect(teeParts.length).toBe(4); // a pipe each way, the dot's two halves
        if (!c.pump) continue;
        const pumpBox = {
          x1: Math.min(...pump.map((b) => b.x1)), x2: Math.max(...pump.map((b) => b.x2)),
          y1: Math.min(...pump.map((b) => b.y1)), y2: Math.max(...pump.map((b) => b.y2)),
        };
        expect(pumpBox.y1 - supply.y2, where).toBeGreaterThanOrEqual(4);
        expect(teeParts.filter((b) => meets(b, pumpBox)), where).toEqual([]);
        expect(Math.min(...teeParts.map((b) => b.y1)) - pumpBox.y2, where).toBeGreaterThanOrEqual(4);
        // A mixer's valve: between the supply and the pump, clear of both by 10 at least; its
        // bypass comes into its middle, and rises well clear of the supply pipe.
        const valve = boxes(paths.valveOn, 0.5).filter((b) => b.x1 >= sx - 12 && b.x2 <= sx + 12 && b.y2 < teeY);
        expect(valve.length).toBeGreaterThan(0);
        const [top, bottom] = [Math.min(...valve.map((b) => b.y1)), Math.max(...valve.map((b) => b.y2))];
        expect(top - supply.y2, where).toBeGreaterThanOrEqual(10);
        expect(pumpBox.y1 - bottom, where).toBeGreaterThanOrEqual(10);
        const bypass = boxes(paths.blue, 0).filter((b) => b.y1 === b.y2 && b.x2 === sx - 11);
        expect(bypass, where).toHaveLength(1);
        expect(bypass[0].y1).toBeCloseTo((top + bottom) / 2, 5);
        // The bypass rises at its circuit's left (x − 68, or nearer with four or five circuits).
        const riser = boxes(paths.blue, 3.5).find(
          (b) => Math.abs((b.x1 + b.x2) / 2 - (c.left + 3.5)) < 0.01 && b.y2 - b.y1 > 100,
        )!;
        expect(riser, where).toBeDefined();
        expect(riser.y1 - supply.y2, where).toBeGreaterThanOrEqual(10);
      }
    }
    expect([...gaps]).toEqual([37]); // the same for one to five circuits
  });

  it("names each emitter under it, between it and the returns, inside its branches", () => {
    for (const [n, rows] of [[1, 1], [2, 1], [3, 2], [5, 2]] as const) {
      const layout = {
        ...INSTALLATION,
        circuits: Array.from({ length: n }, (_, k) => circuit(`c${k}`, k % 2 ? "separate" : "unmixed_shared", BOTH)),
      };
      for (const [language, radiators, underfloor] of [
        ["en", "radiators", "underfloor"],
        ["pl", "grzejniki", "podłogówka"],
      ] as const) {
        const view = schematicView(inputs([], layout, language));
        const radiatorNames = view.labels.filter((l) => l.text === radiators);
        const floorNames = view.labels.filter((l) => l.text === underfloor);
        expect(radiatorNames).toHaveLength(n);
        expect(floorNames).toHaveLength(n);
        view.circuits.forEach((c, k) => {
          const [radiator, floor] = [radiatorNames[k], floorNames[k]];
          for (const name of [radiator, floor]) {
            expect(name.minor).toBe(true); // a narrow card lists the circuits instead
            expect(name.small).toBe(true);
            expect(name.y).toBeGreaterThan(368 + 3.5 + 8); // under the emitters
            expect(name.y).toBeLessThan(414 - 3.5 - 8); // over the returns
          }
          // From the radiator's left, to the floor's right, in from the outer pipes.
          expect(radiator.start).toBe(true);
          expect(radiator.x).toBeGreaterThanOrEqual(c.branches!.radiator[0] + 7 + 3);
          expect(floor.end).toBe(true);
          expect(floor.x).toBeLessThanOrEqual(c.branches!.floor[1] - 7 - 3);
          expect(new Set([radiator.y, floor.y]).size).toBe(rows);
          // The circuit's own name and how it is fed stay under the whole circuit, below the
          // returns (one block, hanging under the return pipe, since 2026-11-30).
          const named = view.labels.find((l) => l.text === c.name);
          expect(named).toMatchObject({ x: c.cx, y: 478 });
          expect(named!.y).toBeGreaterThan(Math.max(radiator.y, floor.y) + 30);
        });
      }
    }
  });
});

// Every kind of circuit: how it is fed, and what it feeds.
const KINDS = (["unmixed_shared", "passive_fixed", "separate", "through_boiler"] as const).flatMap((control) =>
  ([[["a", "radiator"]], [["a", "underfloor"]], BOTH] as [string, string][][]).map((zones) => ({ control, zones })),
);
// One to five circuits: every two kinds side by side at every place, the others of every kind in
// turn. What a circuit draws hangs on its kind, its place and how many share the width alone, so
// this is every order.
const ROWS: Installation[] = [];
for (let n = 1; n <= 5; n++) {
  for (let at = 0; at < Math.max(1, n - 1); at++) {
    KINDS.forEach((a, i) =>
      KINDS.forEach((b, j) => {
        if (n === 1 && j > 0) return;
        ROWS.push({
          ...INSTALLATION,
          circuits: Array.from({ length: n }, (_, k) => {
            const kind = k === at ? a : k === at + 1 ? b : KINDS[(i + j + k) % KINDS.length];
            return circuit(`c${k}`, kind.control, kind.zones);
          }),
        });
      }),
    );
  }
}

describe("circuits side by side, up to five (the owner, 2026-11-30)", () => {
  it("keep every pipe inside its own share of the width, 4 at least from any other circuit's", () => {
    const GAP = 4;
    const near = (a: Box, b: Box) =>
      a.x1 < b.x2 + GAP && b.x1 < a.x2 + GAP && a.y1 < b.y2 + GAP && b.y1 < a.y2 + GAP;
    // The circuits' own: right of the tank, the boiler's supply and return along them left aside.
    const own = (b: Box) =>
      b.x1 > 380 && !(b.y2 - b.y1 === 7 && (b.y1 === 150 - 3.5 || b.y1 === 470 - 3.5));
    // With one circuit taking water, its pipes are coloured and the others' are still.
    const TAKING = new Set(["red", "mix", "blue", "radOn", "floorOn", "branchRadOn", "branchFloorOn", "valveOn"]);
    const STILL = new Set(["gray", "radOff", "floorOff", "branchRadOff", "branchFloorOff", "valveOff"]);
    let checked = 0;
    for (const layout of ROWS) {
      const where = layout.circuits.map((c) => `${c.control}/${c.zones.length > 1 ? "both" : c.zones[0].emitter}`).join(" ");
      layout.circuits.forEach((circuit, k) => {
        const { paths, circuits } = drawMode(layout, "heat", new Set([circuit.id]));
        const pumps = boxes(paths.pumps, 0.75);
        const atPump = (b: Box) => Math.abs((b.x1 + b.x2) / 2 - (circuits[k].cx - 25)) < 0.01;
        const mine = [
          ...HEATING.filter(([name]) => TAKING.has(name)).flatMap(([name, half]) => boxes(paths[name], half)),
          ...pumps.filter(atPump),
        ].filter(own);
        const others = [
          ...HEATING.filter(([name]) => STILL.has(name)).flatMap(([name, half]) => boxes(paths[name], half)),
          ...pumps.filter((b) => !atPump(b)),
        ].filter(own);
        expect(mine.length).toBeGreaterThan(10);
        const slot = slotOf(layout, circuits[k].cx);
        const out = mine.filter((b) => b.x1 < slot.from - 1e-9 || b.x2 > slot.to + 1e-9);
        expect(out, `${where}, #${k} leaves its share`).toEqual([]);
        const close = mine.filter((b) => others.some((other) => near(b, other)));
        expect(close, `${where}, #${k} comes near another circuit`).toEqual([]);
        checked += 1;
      });
    }
    expect(checked).toBeGreaterThan(4000);
  });

  it("name each circuit, and how it is fed, in one block inside its share — smaller with four or five", () => {
    for (const layout of ROWS) {
      const n = layout.circuits.length;
      for (const language of ["en", "pl"]) {
        const view = schematicView(inputs([], layout, language));
        const named = view.labels.filter((l) => l.detail != null);
        expect(named).toHaveLength(n);
        view.circuits.forEach((c, k) => {
          const label = named[k];
          const slot = slotOf(layout, c.cx);
          expect(label.text).toBe(c.name);
          expect(label.detail).not.toBe("");
          // Centred on the circuit, as wide as it wraps to at most: 4 in from either side of its
          // share, so two side by side stay 8 apart.
          expect(label.x).toBe(c.cx);
          expect(label.room).toBeGreaterThan(90);
          expect(label.x - label.room! / 2).toBeGreaterThanOrEqual(slot.from + 4 - 1e-9);
          expect(label.x + label.room! / 2).toBeLessThanOrEqual(slot.to - 4 + 1e-9);
          // Hanging under the return pipe (y 470, 7 wide); a narrow card lists the circuits instead.
          expect(label.y).toBeGreaterThan(470 + 3.5);
          expect(label.minor).toBe(true);
          expect(label.small ?? false, `${n} circuits`).toBe(n >= 4);
        });
      }
    }
  });
});

describe("the tank's own water (I14)", () => {
  it("joins the tank's wall: hot out near its top, cold in near its bottom, each with its arrow", () => {
    const { paths } = drawMode(INSTALLATION, "idle", new Set());
    const [hot] = boxes(paths.tapHot, 0);
    const [cold] = boxes(paths.tapCold, 0);
    // The tank's body runs x 255–345, y 195–420; its straight wall y 205–410.
    for (const pipe of [hot, cold]) {
      expect(pipe.x1).toBe(345);
      expect(pipe.y1).toBe(pipe.y2); // straight out to the side
    }
    expect(hot.y1).toBeGreaterThan(205);
    expect(hot.y1).toBeLessThan(240);
    expect(cold.y1).toBeGreaterThan(360);
    expect(cold.y1).toBeLessThan(410);
    expect(paths.arrRed).toMatch(/Z$/);
    expect(paths.arrBlue).toMatch(/Z$/);
    // Out at the far end of the hot pipe, pointing away; in on the cold one, pointing to the tank.
    const tip = (d: string) => [...d.matchAll(/L([\d.]+) ([\d.]+)L/g)].map((m) => Number(m[1]))[0];
    expect(tip(paths.arrRed)).toBeGreaterThan(Math.max(...boxes(paths.tapHot, 0).map((b) => b.x2)));
    expect(tip(paths.arrBlue)).toBeLessThan(cold.x2);
  });

  it("neither touches nor crosses the heating's supply or return, nor anything else of it", () => {
    for (const layout of LAYOUTS) {
      for (const mode of ["heat", "dhw", "idle"] as const) {
        const all = layout.circuits.map((c) => c.id);
        const { paths } = drawMode(layout, mode, new Set(all));
        const water = [
          ...boxes(paths.tapHot, 2), ...boxes(paths.tapCold, 2),
          ...boxes(paths.arrRed, 0), ...boxes(paths.arrBlue, 0),
        ];
        expect(water.length).toBeGreaterThan(0);
        // The supply runs at y 150 and the return at y 470, both 7 wide.
        for (const box of water) {
          expect(box.y1).toBeGreaterThan(150 + 3.5);
          expect(box.y2).toBeLessThan(470 - 3.5);
        }
        for (const [name, half] of HEATING) {
          for (const heating of boxes(paths[name], half)) {
            for (const box of water) {
              expect(meets(box, heating), `${name} meets the tank's water (${layout.circuits.length} circuits)`).toBe(false);
            }
          }
        }
      }
    }
  });

  it("knows where each circuit's drawing starts, so the pipes' names stop short of it", () => {
    for (const layout of LAYOUTS) {
      const { paths, circuits } = drawMode(layout, "heat", new Set());
      const first = Math.min(...circuits.map((c) => c.left));
      const drawn = HEATING.flatMap(([name, half]) => boxes(paths[name], half))
        // the supply and return headers and the tank's own pipes left aside
        .filter((b) => b.x1 > 380 && !(b.y1 === 150 - 3.5 && b.y2 === 150 + 3.5) && !(b.y1 === 470 - 3.5 && b.y2 === 470 + 3.5));
      expect(Math.min(...drawn.map((b) => b.x1))).toBeCloseTo(first, 5);
      const words = schematicView(inputs([], layout)).labels.filter((l) => l.pipe);
      expect(words).toHaveLength(2);
      for (const word of words) {
        expect(word.x).toBeGreaterThan(345); // off the tank
        expect(word.x + (word.room ?? 0)).toBeLessThan(first);
      }
    }
  });
});

describe("the circuits taking water", () => {
  // W31: a circuit takes heat only while the burner burns for heating and a room device in it is
  // open; the call alone does not make it (the old tests here drew it from the call).
  const burning = [entity("binary_sensor.flame", "on"), entity("binary_sensor.dhw", "off")];

  it("are those the plugin names with the rooms calling, while the burner heats", () => {
    const view = schematicView(inputs([...burning, called("on"), calling("floor")]));
    expect(view.circuits.map((c) => [c.id, c.active])).toEqual([["radiators", false], ["floor", true]]);
    const still = schematicView(inputs([entity("binary_sensor.flame", "off"), called("off"), calling("floor")]));
    expect(still.circuits.every((c) => !c.active)).toBe(true);
  });

  it("are none while the boiler is called and the burner not lit, though the rooms call", () => {
    const view = schematicView(
      inputs([entity("binary_sensor.flame", "off"), entity("binary_sensor.dhw", "off"), called("on"), calling("floor")]),
    );
    expect(view.circuits.every((c) => !c.active)).toBe(true);
    expect(view.now.burner).toBe("waiting");
  });

  it("are none where the plugin does not say, whatever VT's thermostats show", () => {
    const vt = [
      entity("climate.a", "heat", { hvac_action: "heating", on_percent: 0.9 }),
      entity("climate.c", "heat", { hvac_action: "heating", valve_open_percent: 80 }),
    ];
    const view = schematicView(inputs([...burning, called("on"), entity("sensor.calling", "2"), ...vt]));
    expect(view.circuits.every((c) => !c.active)).toBe(true);
    expect(view.now.burner).toBe("heating");
  });

  it("do not include the only circuit by default: no room named, none takes heat (N22 is gone)", () => {
    const one = { ...INSTALLATION, circuits: [INSTALLATION.circuits[0]] };
    const unknown = entity("sensor.calling", "unknown"); // VT has handed no rooms over
    const heating = schematicView(inputs([...burning, called("on"), unknown], one));
    expect(heating.circuits[0].active).toBe(false);
    expect(heating.circuits[0].state).toBe("rooms_unknown");
    expect(heating.paths.radOn).toBe("");
    // The same circuit with a room open takes it.
    const open = schematicView(inputs([...burning, called("on"), calling("radiators")], one));
    expect(open.circuits[0].active).toBe(true);
    expect(open.paths.radOn).not.toBe("");
    const idle = schematicView(inputs([entity("binary_sensor.flame", "off"), called("off"), unknown], one));
    expect(idle.circuits[0].active).toBe(false);
    const hotWater = schematicView(inputs([entity("binary_sensor.dhw", "on"), entity("binary_sensor.flame", "on"), unknown], one));
    expect(hotWater.circuits[0].active).toBe(false);
  });
});

describe("the labels", () => {
  // Every word shown, how each circuit is fed included.
  const words = (view: ReturnType<typeof schematicView>) =>
    view.labels.flatMap((l) => (l.detail == null ? [l.text] : [l.text, l.detail]));
  const heating = [
    called("on"),
    calling("radiators"),
    entity("binary_sensor.flame", "on"),
    entity("binary_sensor.dhw", "off"), // hot water reported off: the burner heats
    entity("sensor.modulation", "34"),
    entity("sensor.flow", "41.2"),
    entity("sensor.return", "34.0"),
    entity("sensor.pressure", "1.6"),
    entity("sensor.outdoor", "3.8"),
  ];

  it("show the boiler's state and every measured value picked", () => {
    const view = schematicView(inputs(heating, INSTALLATION, "pl"));
    const texts = words(view);
    expect(texts).toContain("pali · ogrzewanie");
    expect(texts).toContain("modulacja 34 %");
    expect(texts).toContain("41,2 °C");
    expect(texts).toContain("1,6 bar");
    expect(texts).toContain("3,8 °C");
    expect(texts).toContain("zawór termostatyczny 35 °C");
    expect(texts).toContain("prosto z kotła");
    expect(view.now.flame).toBe("on");
    expect(view.now.burner).toBe("heating");
  });

  it("say called with the burner not lit, hot water or idle (not a pause between burns)", () => {
    const off = entity("binary_sensor.flame", "off");
    const called_ = schematicView(inputs([called("on"), off, entity("binary_sensor.dhw", "off")]));
    expect(called_.labels.map((l) => l.text)).toContain("called · the burner is not lit");
    expect(called_.labels.map((l) => l.text)).not.toContain("pause between burns");
    const hot = schematicView(inputs([entity("binary_sensor.dhw", "on"), entity("binary_sensor.flame", "on")]));
    expect(hot.labels.map((l) => l.text)).toContain("burning · hot water");
    const idle = schematicView(inputs([off]));
    expect(idle.labels.map((l) => l.text)).toContain("idle");
  });

  it("leave out what is not picked", () => {
    const bare = { ...INSTALLATION, signals: {} };
    const texts = words(schematicView(inputs([], bare)));
    expect(texts.some((t) => t.includes("°C") && !t.includes("valve"))).toBe(false);
    expect(texts.some((t) => t.includes("bar"))).toBe(false);
  });

  it("show a pressure that cannot be read as a dash, and other automation's need", () => {
    const other = {
      ...INSTALLATION,
      circuits: [circuit("fan", "separate", [], { needed: 55 }), circuit("mixer", "separate", [])],
    };
    const texts = words(schematicView(inputs([entity("sensor.pressure", "unavailable")], other)));
    expect(texts).toContain("—");
    expect(texts).toContain("other automation · needs 55 °C");
    expect(texts).toContain("other automation");
  });

  it("name the tank's hot and cold water at their own pipes, apart from the tank's name (I14)", () => {
    const { paths } = drawMode(INSTALLATION, "idle", new Set());
    const [hot] = boxes(paths.tapHot, 0);
    const [cold] = boxes(paths.tapCold, 0);
    for (const [language, hotText, coldText] of [
      ["en", "Hot water", "Cold water"],
      ["pl", "Ciepła woda (c.w.u.)", "Zimna woda"],
    ]) {
      const labels = schematicView(inputs([], INSTALLATION, language)).labels;
      const hotWord = labels.find((l) => l.text === hotText);
      const coldWord = labels.find((l) => l.text === coldText);
      expect(hotWord?.pipe).toBe("below"); // hangs just under its pipe
      expect(hotWord!.y - hot.y1).toBeGreaterThan(0);
      expect(hotWord!.y - hot.y1).toBeLessThan(10);
      expect(coldWord?.pipe).toBe("above"); // stands just on its pipe
      expect(cold.y1 - coldWord!.y).toBeGreaterThan(0);
      expect(cold.y1 - coldWord!.y).toBeLessThan(10);
      for (const word of [hotWord!, coldWord!]) expect(word.minor).toBeFalsy(); // a narrow card shows them too
      const tank = labels.find((l) => l.text === (language === "en" ? "Tank" : "Zasobnik"));
      expect(tank!.y).toBeGreaterThan(cold.y1 + 30); // below the cold pipe, not beside a name
    }
  });

  it("name the hot water at a combi", () => {
    const combi = { ...INSTALLATION, boiler: { type: "combi", dhw: "combi", condensing: true } };
    expect(schematicView(inputs([], combi)).labels.map((l) => l.text)).toContain("hot water");
    const none = { ...INSTALLATION, boiler: { type: "single", dhw: "none", condensing: true } };
    expect(schematicView(inputs([], none)).labels.map((l) => l.text)).not.toContain("hot water");
  });

  // F21: in a narrow dashboard column the labels overlapped each other and the boiler.
  it("keep the outdoor temperature and its name in one block", () => {
    const view = schematicView(inputs(heating, INSTALLATION, "pl"));
    expect(view.labels.find((l) => l.text === "3,8 °C")?.caption).toBe("Na zewnątrz");
    expect(view.labels.map((l) => l.text)).not.toContain("Na zewnątrz");
  });

  it("end the words beside a combi before the boiler, and leave them out of a narrow card", () => {
    const combi = { ...INSTALLATION, boiler: { type: "combi", dhw: "combi", condensing: true } };
    const words = schematicView(inputs([], combi)).labels.filter((l) => ["hot water", "cold"].includes(l.text));
    expect(words).toHaveLength(2);
    for (const word of words) {
      expect(word.end).toBe(true);
      expect(word.x).toBeLessThan(60); // the boiler's body starts at 60
      expect(word.minor).toBe(true);
    }
  });

  it("wrap only the boiler's state", () => {
    const view = schematicView(inputs(heating, INSTALLATION, "pl"));
    const wrapping = view.labels.filter((l) => l.wrap).map((l) => l.text);
    expect(wrapping).toEqual(["pali · ogrzewanie"]);
  });
});

describe("the drawing's box, as wide as what it holds (U4, the owner, 2026-12-07)", () => {
  // The owner: one boiler and one radiator drawn at the edges of a box 1000 wide, the middle empty.
  const radiators = (n: number, boiler: Installation["boiler"] = INSTALLATION.boiler): Installation => ({
    ...INSTALLATION,
    boiler,
    circuits: Array.from({ length: n }, (_, k) => circuit(`c${k}`, "unmixed_shared", [["climate.a", "radiator"]])),
  });
  const COMBI = { type: "combi", dhw: "combi", condensing: true } as const;
  const SINGLE = { type: "single", dhw: "none", condensing: true } as const;

  it("grows with the circuits, up to the largest box: 180 wide for each of one to three", () => {
    const widths = [0, 1, 2, 3, 4, 5].map((n) => viewBoxOf(radiators(n)).width);
    expect(widths).toEqual([640, 640, 820, 1000, 1000, 1000]);
    for (const n of [1, 2, 3, 4, 5]) {
      expect(viewBoxOf(radiators(n))).toMatchObject({ x: 0, y: 70, height: 500 });
      expect(viewBoxOf(radiators(n, COMBI)).width).toBeLessThanOrEqual(1000);
      expect(schematicView(inputs([], radiators(n))).box).toEqual(viewBoxOf(radiators(n)));
    }
  });

  it("keeps the circuits next to the tank, or next to the boiler's pump without one", () => {
    // The tank's own water ends at x 416: the one circuit's centre 114 right of it, not 294.
    expect(drawMode(radiators(1), "idle", new Set()).circuits.map((c) => c.cx)).toEqual([530]);
    expect(drawMode(radiators(2), "idle", new Set()).circuits.map((c) => c.cx)).toEqual([530, 710]);
    // No tank: from x 320, 61 right of the boiler's pump (to x 258.75); a combi's box starts at
    // x −60, for the words at its hot water.
    expect(drawMode(radiators(1, SINGLE), "idle", new Set()).circuits.map((c) => c.cx)).toEqual([410]);
    expect(viewBoxOf(radiators(1, SINGLE))).toMatchObject({ x: 0, width: 520 });
    expect(viewBoxOf(radiators(1, COMBI))).toMatchObject({ x: -60, width: 580 });
    expect(viewBoxOf(radiators(5, COMBI))).toMatchObject({ x: -60, width: 940 });
  });

  it("holds every pipe, pump and emitter drawn, and every label's point, one to five circuits", () => {
    const layouts = LAYOUTS.flatMap((layout) => [layout, { ...layout, boiler: COMBI }, { ...layout, boiler: SINGLE }]);
    for (const layout of layouts) {
      const all = new Set(layout.circuits.map((c) => c.id));
      const box = viewBoxOf(layout);
      const [left, right] = [box.x, box.x + box.width];
      for (const mode of ["heat", "dhw", "idle"] as const) {
        const { paths } = drawMode(layout, mode, all);
        // The boiler's body (x 60–210) and the tank's (255–345) always lie inside.
        const drawn = [...allBoxes(paths), ...boxes(paths.arrRed, 0), ...boxes(paths.arrBlue, 0)];
        for (const b of drawn) {
          expect(b.x1, `${layout.circuits.length} circuits, ${layout.boiler.type}`).toBeGreaterThanOrEqual(left);
          expect(b.x2, `${layout.circuits.length} circuits, ${layout.boiler.type}`).toBeLessThanOrEqual(right);
        }
      }
      const view = schematicView(inputs([entity("sensor.outdoor", "3.8"), entity("sensor.flow", "41")], layout));
      for (const label of view.labels) {
        expect(label.x).toBeGreaterThanOrEqual(left);
        expect(label.x + (label.start || label.pipe ? (label.room ?? 0) : 0)).toBeLessThanOrEqual(right);
        expect(label.y).toBeGreaterThanOrEqual(box.y);
        expect(label.y).toBeLessThanOrEqual(box.y + box.height);
      }
      // The outdoor temperature over the last circuit, 75 in from the box's right.
      expect(view.labels.find((l) => l.caption)?.x).toBe(right - 75);
    }
  });

  it("names a circuit without a name of its own by its number, as \"Circuit 1\" (U2)", () => {
    const numbered = { ...INSTALLATION, circuits: INSTALLATION.circuits.map((c, k) => ({ ...c, name: k ? c.name : "1" })) };
    const en = schematicView(inputs([], numbered, "en"));
    expect(en.circuits.map((c) => c.name)).toEqual(["Circuit 1", "floor"]);
    expect(en.labels.filter((l) => l.detail != null).map((l) => l.text)).toEqual(["Circuit 1", "floor"]);
    expect(schematicView(inputs([], numbered, "pl")).circuits[0].name).toBe("Obieg 1");
  });
});
