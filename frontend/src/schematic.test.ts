import { describe, expect, it } from "vitest";
import type { LiveInputs } from "./live";
import { localize } from "./localize";
import {
  circuitKind,
  drawSchematic,
  emittersOf,
  hotWaterOf,
  modeOf,
  schematicView,
} from "./schematic";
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

// The plugin's "Calling for heat": how many rooms call, and the circuits they are on.
const calling = (...circuits: string[]) =>
  entity("sensor.calling", String(circuits.length), { calling_zones: [], calling_circuits: circuits });
const called = (state: string) => entity("binary_sensor.called", state);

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

describe("what the water does now", () => {
  it("is hot water while the boiler reports it", () => {
    expect(modeOf(inputs([entity("binary_sensor.dhw", "on"), called("on"), calling("radiators")]))).toBe("dhw");
  });
  it("is heating while the plugin calls the boiler, or the burner burns for heating", () => {
    expect(modeOf(inputs([called("on"), calling()]))).toBe("heat");
    // The plugin not holding the boiler: the flame alone says it heats.
    expect(modeOf(inputs([called("unknown"), entity("binary_sensor.flame", "on")]))).toBe("heat");
  });
  it("is still otherwise — rooms calling alone do not make the water flow", () => {
    expect(modeOf(inputs([calling("radiators"), called("off")]))).toBe("idle");
    expect(modeOf(inputs([calling("radiators")]))).toBe("idle");
    expect(modeOf(inputs([]))).toBe("idle");
  });
});

describe("the drawing", () => {
  it("lets the water flow only to the circuits taking it", () => {
    const { paths, circuits } = drawSchematic(INSTALLATION, "heat", new Set(["radiators"]));
    expect(circuits.map((c) => [c.id, c.active])).toEqual([["radiators", true], ["floor", false]]);
    expect(paths.radOn).not.toBe("");
    expect(paths.floorOff).not.toBe("");
    expect(paths.floorOn).toBe("");
    expect(paths.pumpOn).not.toBe("");
    expect(paths.pumpOff).not.toBe("");
    expect(paths.flow).not.toBe("");
  });

  it("charges the tank and stills the circuits while hot water has priority", () => {
    const { paths, circuits } = drawSchematic(INSTALLATION, "dhw", new Set(["radiators"]));
    expect(circuits.every((c) => !c.active)).toBe(true);
    expect(paths.coilOn).not.toBe("");
    expect(paths.coilOff).toBe("");
  });

  it("moves no water while idle", () => {
    const { paths } = drawSchematic(INSTALLATION, "idle", new Set());
    expect(paths.flow).toBe("");
    expect(paths.red).toBe("");
    expect(paths.tapHot).not.toBe(""); // the tank's stored hot water, in its own pipe
  });

  it("gives a combi its hot water at the boiler and draws no tank", () => {
    const combi = { ...INSTALLATION, boiler: { type: "combi", dhw: "combi", condensing: true } };
    const { paths, hotWater } = drawSchematic(combi, "dhw", new Set());
    expect(hotWater).toBe("instant");
    expect(paths.coilOn + paths.coilOff).toBe("");
    expect(paths.flow).toContain("M60 300H30");
  });

  it("spreads the circuits across their room", () => {
    const three = { ...INSTALLATION, circuits: [INSTALLATION.circuits[0], INSTALLATION.circuits[1], circuit("x", "separate", [])] };
    const xs = drawSchematic(three, "idle", new Set()).circuits.map((c) => c.cx);
    expect(xs).toEqual([530, 710, 890]);
  });

  it("draws a radiator and a floor side by side on a circuit that feeds both, moving together (N31)", () => {
    const both = {
      ...INSTALLATION,
      circuits: [circuit("main", "unmixed_shared", [["a", "radiator"], ["b", "underfloor"]])],
    };
    const on = drawSchematic(both, "heat", new Set(["main"]));
    expect(on.circuits[0].emitters).toEqual(["radiator", "floor"]);
    expect(on.paths.radOn).not.toBe("");
    expect(on.paths.floorOn).not.toBe("");
    expect(on.paths.flow).toContain(on.paths.floorOn);
    const off = drawSchematic(both, "heat", new Set());
    expect(off.paths.radOff).not.toBe("");
    expect(off.paths.floorOff).not.toBe("");
    expect(off.paths.radOn + off.paths.floorOn).toBe("");
    // Side by side: the radiator's bars all left of the circuit's centre, the floor right of it.
    const cx = on.circuits[0].cx;
    const barsAt = [...on.paths.radOn.matchAll(/M([\d.]+) 296/g)].map((m) => Number(m[1]));
    expect(Math.max(...barsAt) + 10).toBeLessThanOrEqual(cx);
    const floorAt = [...on.paths.floorOn.matchAll(/H([\d.]+)/g)].map((m) => Number(m[1]));
    expect(Math.min(...floorAt)).toBeGreaterThanOrEqual(cx);
  });

  it("keeps two emitters clear of a mixer's bypass and of the next circuit", () => {
    const both = (id: string) => circuit(id, "separate", [["a", "radiator"], ["b", "underfloor"]]);
    const four = { ...INSTALLATION, circuits: [both("a"), both("b"), both("c"), both("d")] };
    const { paths, circuits } = drawSchematic(four, "idle", new Set());
    const width = 540 / 4;
    const xs = [...(paths.radOff + paths.floorOff).matchAll(/[MH]([\d.]+)/g)].map((m) => Number(m[1]));
    for (const c of circuits) {
      const mine = xs.filter((x) => Math.abs(x - c.cx) < width / 2);
      expect(Math.min(...mine)).toBeGreaterThan(c.cx - 68); // the bypass runs at x − 68
      expect(Math.max(...mine)).toBeLessThan(c.cx + width / 2);
    }
  });

  it("moves a radiator's water down its bars while it takes it (N22)", () => {
    const { paths } = drawSchematic(INSTALLATION, "heat", new Set(["radiators"]));
    expect(paths.flow).toMatch(/M[\d.]+ 300V380/);
    const still = drawSchematic(INSTALLATION, "heat", new Set());
    expect(still.paths.flow).not.toMatch(/M[\d.]+ 300V380/);
  });

  it("draws a boiler with no circuits", () => {
    const none = { ...INSTALLATION, circuits: [] };
    const { paths, circuits } = drawSchematic(none, "idle", new Set());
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
  ["valveOff", 0.5], ["pumps", 0.75],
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
  it("is drawn and named exactly as before the split branches (2026-11-30)", () => {
    // Recorded from dev's drawing before a circuit feeding both was split into two branches.
    const drawn = SINGLE_LAYOUTS.map((layout) => {
      const all = new Set(layout.circuits.map((c) => c.id));
      return [
        drawSchematic(layout, "heat", all),
        drawSchematic(layout, "heat", new Set()),
        drawSchematic(layout, "dhw", all),
        drawSchematic(layout, "idle", new Set()),
        schematicView(inputs([called("on"), calling(...all)], layout, "en")).labels,
        schematicView(inputs([], layout, "pl")).labels,
      ];
    });
    expect(fingerprint(drawn)).toBe("33120b0b");
  });
});

describe("the tank's own water (I14)", () => {
  it("joins the tank's wall: hot out near its top, cold in near its bottom, each with its arrow", () => {
    const { paths } = drawSchematic(INSTALLATION, "idle", new Set());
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
        const { paths } = drawSchematic(layout, mode, new Set(all));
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
      const { paths, circuits } = drawSchematic(layout, "heat", new Set());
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
  it("are those the plugin names with the rooms calling, while the boiler heats", () => {
    const view = schematicView(inputs([called("on"), calling("floor")]));
    expect(view.circuits.map((c) => [c.id, c.active])).toEqual([["radiators", false], ["floor", true]]);
    const still = schematicView(inputs([called("off"), calling("floor")]));
    expect(still.circuits.every((c) => !c.active)).toBe(true);
  });

  it("are none where the plugin does not say, whatever VT's thermostats show", () => {
    const vt = [
      entity("climate.a", "heat", { hvac_action: "heating", on_percent: 0.9 }),
      entity("climate.c", "heat", { hvac_action: "heating", valve_open_percent: 80 }),
    ];
    const view = schematicView(inputs([called("on"), entity("sensor.calling", "2"), ...vt]));
    expect(view.circuits.every((c) => !c.active)).toBe(true);
    expect(view.mode).toBe("heat");
  });

  it("include the only circuit whenever the boiler heats, even with no room named (N22)", () => {
    const one = { ...INSTALLATION, circuits: [INSTALLATION.circuits[0]] };
    const unknown = entity("sensor.calling", "unknown"); // VT has handed no rooms over
    const heating = schematicView(inputs([called("on"), unknown], one));
    expect(heating.circuits[0].active).toBe(true);
    expect(heating.paths.radOn).not.toBe("");
    const idle = schematicView(inputs([called("off"), unknown], one));
    expect(idle.circuits[0].active).toBe(false);
    const hotWater = schematicView(inputs([entity("binary_sensor.dhw", "on"), unknown], one));
    expect(hotWater.circuits[0].active).toBe(false);
  });
});

describe("the labels", () => {
  const heating = [
    called("on"),
    calling("radiators"),
    entity("binary_sensor.flame", "on"),
    entity("sensor.modulation", "34"),
    entity("sensor.flow", "41.2"),
    entity("sensor.return", "34.0"),
    entity("sensor.pressure", "1.6"),
    entity("sensor.outdoor", "3.8"),
  ];

  it("show the boiler's state and every measured value picked", () => {
    const view = schematicView(inputs(heating, INSTALLATION, "pl"));
    const texts = view.labels.map((l) => l.text);
    expect(texts).toContain("pali · ogrzewanie");
    expect(texts).toContain("modulacja 34 %");
    expect(texts).toContain("41,2 °C");
    expect(texts).toContain("1,6 bar");
    expect(texts).toContain("3,8 °C");
    expect(texts).toContain("zawór termostatyczny 35 °C");
    expect(texts).toContain("prosto z kotła");
    expect(view.flame).toBe(true);
    expect(view.mode).toBe("heat");
  });

  it("say a pause, hot water or idle", () => {
    const pause = schematicView(inputs([called("on"), entity("binary_sensor.flame", "off")]));
    expect(pause.labels.map((l) => l.text)).toContain("pause between burns");
    const hot = schematicView(inputs([entity("binary_sensor.dhw", "on"), entity("binary_sensor.flame", "on")]));
    expect(hot.labels.map((l) => l.text)).toContain("burning · hot water");
    const idle = schematicView(inputs([]));
    expect(idle.labels.map((l) => l.text)).toContain("idle");
  });

  it("leave out what is not picked", () => {
    const bare = { ...INSTALLATION, signals: {} };
    const texts = schematicView(inputs([], bare)).labels.map((l) => l.text);
    expect(texts.some((t) => t.includes("°C") && !t.includes("valve"))).toBe(false);
    expect(texts.some((t) => t.includes("bar"))).toBe(false);
  });

  it("show a pressure that cannot be read as a dash, and other automation's need", () => {
    const other = {
      ...INSTALLATION,
      circuits: [circuit("fan", "separate", [], { needed: 55 }), circuit("mixer", "separate", [])],
    };
    const texts = schematicView(inputs([entity("sensor.pressure", "unavailable")], other)).labels.map((l) => l.text);
    expect(texts).toContain("—");
    expect(texts).toContain("other automation · needs 55 °C");
    expect(texts).toContain("other automation");
  });

  it("name the tank's hot and cold water at their own pipes, apart from the tank's name (I14)", () => {
    const { paths } = drawSchematic(INSTALLATION, "idle", new Set());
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
