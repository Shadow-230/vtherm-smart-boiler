// @vitest-environment happy-dom
// W32 steps 7 to 9 (docs/en/development/plans/plan-w32-water-by-callers.md: "What is built", the
// curve card, R8): the page reads what each circuit's water was answered to be — a curve of its
// own, a fixed temperature or the main curve, for a straight circuit, a fixed valve, another
// automation's circuit and the floor rooms that share a straight one — draws it beside the mixing
// circuits' lines, names whose water the boiler gives, and changes a curve of its own by circuit.
// Wrong, missing and mixed-up input: an older plugin that sends none of the keys, a choice the
// page does not know, a number out of the settings' bounds, a circuit asked in the wrong kind, a
// form that names half of a curve's fields. A value that cannot be trusted draws nothing.
//
// Written from the plan, the contract and the settings' own bounds, not from the code.
import { afterEach, describe, expect, it, vi } from "vitest";
import { SmartBoilerCurve } from "./curve-card";
import {
  circuitBound,
  circuitDraftsOf,
  circuitField,
  circuitSaves,
  curveCircuits,
  lineBound,
  lineGroup,
  mainCurveGroups,
  mixingLines,
  ownWaterLines,
  type MixingLine,
} from "./curve";
import { ownWaterSettings, waterChoice } from "./mixing";
import { circuitGroup, floorGroup, waterSourceNames } from "./water-source";
import { localize } from "./localize";
import type { CircuitInfo, CurveSettings, HassEntity, HomeAssistant, Installation, PageBound } from "./types";
import { followUnit } from "./units";

afterEach(() => {
  followUnit(undefined);
  document.body.innerHTML = "";
});

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id,
  state,
  attributes,
  last_changed: "",
  last_updated: "",
});

const base = (id: string, name: string, control: CircuitInfo["control"], more: Partial<CircuitInfo> = {}): CircuitInfo => ({
  id,
  name,
  control,
  fixed_temperature: null,
  max_flow: 70,
  needed: null,
  zones: [{ entity_id: `climate.${id}`, emitter: "radiator" }],
  ...more,
});

/** A straight circuit on a curve of its own. */
const RADIATORS = base("main", "Radiators", "unmixed_shared", {
  water_choice: "own_curve", water_slope: 1.1, water_shift: 0.5, max_flow: 60,
});
/** A circuit behind a fixed valve, on a curve of its own; the valve's temperature is its highest water. */
const VALVE = base("valve", "Valve", "passive_fixed", {
  fixed_temperature: 45, water_choice: "own_curve", water_slope: 0.6, water_shift: 0, water_excess: 10,
});
/** Another automation's circuit with a mixer, on a fixed temperature. */
const FAN = base("fan", "Fan", "separate", {
  has_mixer: true, water_choice: "fixed", water_temperature: 50, water_excess: 5,
});
/** A straight circuit with a floor among its rooms, the floor on a curve of its own. */
const WITH_FLOOR = base("ground", "Ground", "unmixed_shared", {
  water_choice: "main_curve", floor_choice: "own_curve", floor_slope: 0.5, floor_shift: -1, max_flow: 55,
});
const MIXING = base("mixed", "Mixed", "mixing_valve", {
  max_flow: 45, mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
});

const SLOPE_BOUND: PageBound = { min: 0.2, max: 4, step: 0.05, unit: null };
const SHIFT_BOUND: PageBound = { min: -15, max: 15, step: 0.5, unit: "°C" };
const pageFor = (...fields: string[]): Record<string, PageBound> => ({
  slope: { ...SLOPE_BOUND, value: 1.2 },
  shift: { ...SHIFT_BOUND, value: 0 },
  ...Object.fromEntries(fields.map((f) => [f, f.includes("slope") ? { ...SLOPE_BOUND } : { ...SHIFT_BOUND }])),
});
const CURVE: CurveSettings = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false,
  page: pageFor(
    "water_slope.main", "water_shift.main", "water_slope.valve", "water_shift.valve",
    "floor_slope.ground", "floor_shift.ground", "mixing_slope.mixed", "mixing_shift.mixed",
  ),
};

/** `curve: null`: an installation where control sets no water, so that none is told. */
const installation = (circuits: CircuitInfo[], curve: CurveSettings | null = CURVE): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits, signals: { flame: "binary_sensor.flame", outdoor: "sensor.outdoor" }, weather: null,
    entities: { control_state: "sensor.control_state", control: "switch.control" },
    curve: curve ?? undefined, short_burn_min: 10, room_names: {},
  }) as unknown as Installation;

const own = (circuits: CircuitInfo[], after = 0, curve: CurveSettings | null = CURVE): MixingLine[] =>
  ownWaterLines(installation(circuits, curve), after);

// ------------------------------------------------------------------------ what was answered

describe("what a circuit was answered to take as its water (W32)", () => {
  it("reads the choice of each kind the plugin asks, and none of a kind it does not", () => {
    expect(waterChoice(RADIATORS, "water")).toBe("own_curve");
    expect(waterChoice(VALVE, "water")).toBe("own_curve");
    expect(waterChoice(FAN, "water")).toBe("fixed");
    expect(waterChoice(WITH_FLOOR, "water")).toBe("main_curve");
    expect(waterChoice(WITH_FLOOR, "floor")).toBe("own_curve");
    // A kind with no choice of water: whatever stands in the settings is stale.
    expect(waterChoice({ ...MIXING, water_choice: "own_curve" }, "water")).toBeNull();
    // Step 10: a circuit the boiler mixes is asked its water; its floor has no water apart.
    const through = base("t", "T", "through_boiler", { water_choice: "fixed", floor_choice: "own_curve" });
    expect(waterChoice(through, "water")).toBe("fixed");
    expect(waterChoice(through, "floor")).toBeNull();
    expect(waterChoice(base("t", "T", "through_boiler", {}), "water")).toBeNull(); // not answered
  });

  it("asks the floor only of a straight circuit, never of a fixed valve or another automation", () => {
    for (const circuit of [VALVE, FAN]) {
      expect(waterChoice({ ...circuit, floor_choice: "own_curve" }, "floor")).toBeNull();
    }
  });

  it("counts another automation's circuit as answered only with its mixer answered too", () => {
    expect(waterChoice({ ...FAN, has_mixer: false }, "water")).toBe("fixed"); // "no" is an answer
    expect(waterChoice({ ...FAN, has_mixer: null }, "water")).toBeNull();
    expect(waterChoice({ ...FAN, has_mixer: undefined }, "water")).toBeNull();
    expect(waterChoice({ ...FAN, has_mixer: "yes" as unknown as boolean }, "water")).toBeNull(); // not a boolean
  });

  it("takes a choice it does not know, or of the wrong type, as not answered", () => {
    for (const wrong of ["lukewarm", "", "OWN_CURVE", 1, true, ["own_curve"], {}, null, undefined]) {
      expect(waterChoice({ ...RADIATORS, water_choice: wrong as never }, "water")).toBeNull();
      expect(ownWaterSettings({ ...RADIATORS, water_choice: wrong as never }, "water")).toBeNull();
    }
  });

  it("gives the settings of a curve of its own, a fixed water and nothing for the main curve", () => {
    expect(ownWaterSettings(RADIATORS, "water")).toEqual({
      mode: "curve", fixed: null, slope: 1.1, shift: 0.5, drive: null, maximum: 60,
    });
    expect(ownWaterSettings(FAN, "water")).toEqual({
      mode: "fixed", fixed: 50, slope: null, shift: null, drive: null, maximum: 70,
    });
    expect(ownWaterSettings(WITH_FLOOR, "water")).toBeNull(); // on the main curve: no line of its own
    expect(ownWaterSettings(WITH_FLOOR, "floor")).toEqual({
      mode: "curve", fixed: null, slope: 0.5, shift: -1, drive: null, maximum: 55,
    });
    expect(ownWaterSettings(base("x", "X", "unmixed_shared"), "water")).toBeNull(); // not answered
  });

  it("takes a fixed valve's own setting as its highest water", () => {
    expect(ownWaterSettings(VALVE, "water")?.maximum).toBe(45);
    // The valve's temperature is its highest water: the circuit's maximum is not read there.
    expect(ownWaterSettings({ ...VALVE, max_flow: 30 }, "water")?.maximum).toBe(45);
  });

  it("leaves out a number outside the settings' bounds, never draws it as given", () => {
    const wrong = (more: Partial<CircuitInfo>) => ownWaterSettings({ ...RADIATORS, ...more }, "water");
    for (const slope of [0.1, 4.5, 0, -1, Number.NaN, Number.POSITIVE_INFINITY, "1.1", true, null, undefined]) {
      expect(wrong({ water_slope: slope as never })?.slope).toBeNull();
    }
    for (const shift of [-16, 16, Number.NaN, Number.NEGATIVE_INFINITY, "0.5", null, undefined]) {
      expect(wrong({ water_shift: shift as never })?.shift).toBeNull();
    }
    // Other automation's fixed water goes to 90 °C; every other kind's stops at 70 °C.
    const fixed = (more: Partial<CircuitInfo>) =>
      ownWaterSettings({ ...FAN, ...more }, "water")?.fixed;
    for (const temperature of [19, 91, 150, Number.NaN, Number.POSITIVE_INFINITY, "50", null, undefined]) {
      expect(fixed({ water_temperature: temperature as never })).toBeNull();
    }
    for (const temperature of [20, 70, 71, 85, 90]) {
      expect(fixed({ water_temperature: temperature })).toBe(temperature);
    }
    const straight = (more: Partial<CircuitInfo>) =>
      ownWaterSettings({ ...RADIATORS, water_choice: "fixed", ...more }, "water")?.fixed;
    for (const temperature of [19, 71, 85, Number.NaN, "50", null, undefined]) {
      expect(straight({ water_temperature: temperature as never })).toBeNull();
    }
    for (const temperature of [20, 70]) {
      expect(straight({ water_temperature: temperature })).toBe(temperature);
    }
    const valve = (more: Partial<CircuitInfo>) =>
      ownWaterSettings({ ...VALVE, water_choice: "fixed", ...more }, "water")?.fixed;
    expect(valve({ water_temperature: 71 })).toBeNull();
    expect(valve({ water_temperature: 70 })).toBe(70);
    for (const maximum of [5, 100, Number.NaN, "60", null, undefined]) {
      expect(wrong({ max_flow: maximum as never })?.maximum).toBeNull();
    }
    // The edges are inside.
    expect(wrong({ water_slope: 0.2, water_shift: -15 })).toMatchObject({ slope: 0.2, shift: -15 });
    expect(wrong({ water_slope: 4, water_shift: 15 })).toMatchObject({ slope: 4, shift: 15 });
  });

  it("reads nothing from an older plugin, which sends none of the keys", () => {
    const older = base("main", "Radiators", "unmixed_shared");
    expect(waterChoice(older, "water")).toBeNull();
    expect(waterChoice(older, "floor")).toBeNull();
    expect(ownWaterSettings(older, "water")).toBeNull();
    expect(ownWaterSettings(older, "floor")).toBeNull();
  });
});

// -------------------------------------------------------------------- the lines the card draws

describe("the lines of the circuits' own water (W32)", () => {
  it("draws a line for each circuit's own water and each floor's, in the settings' order, by group", () => {
    const lines = own([RADIATORS, VALVE, FAN, WITH_FLOOR]);
    expect(lines.map((l) => [l.id, l.own, l.circuit, l.name])).toEqual([
      ["circuit:main", "water", "main", "Radiators"], // the settings' first circuit has a name of its own
      ["valve", "water", "valve", "Valve"],
      ["fan", "water", "fan", "Fan"],
      ["ground:floor", "floor", "ground", "Ground"], // on the main curve, its floor on its own
    ]);
    expect(lines.map((l) => l.settings.mode)).toEqual(["curve", "curve", "fixed", "curve"]);
    expect(lines.every((l) => l.target === null)).toBe(true); // the plugin does not say a target
  });

  it("gives the circuit's line first and its floor's next, when both have their own", () => {
    const both = { ...WITH_FLOOR, water_choice: "own_curve" as const, water_slope: 1.0, water_shift: 0 };
    expect(own([both]).map((l) => [l.id, l.own])).toEqual([
      ["ground", "water"],
      ["ground:floor", "floor"],
    ]);
  });

  it("goes on in the colours after the mixing circuits', in order", () => {
    const mixing = mixingLines(installation([MIXING, RADIATORS]), undefined);
    expect(mixing).toHaveLength(1);
    const lines = own([MIXING, RADIATORS, VALVE], mixing.length);
    expect(lines.map((l) => l.colour)).toEqual([1, 2]);
    expect(own([RADIATORS, VALVE], 0).map((l) => l.colour)).toEqual([0, 1]);
  });

  it("never draws a mixing valve the plugin runs here, nor one on the main curve or unanswered", () => {
    const main = { ...RADIATORS, water_choice: "main_curve" as const };
    const unanswered = base("u", "U", "separate", { water_choice: "own_curve", water_slope: 1 }); // no mixer
    expect(own([MIXING, main, unanswered])).toEqual([]);
    expect(own([])).toEqual([]);
  });

  it("caps each line at the lowest of its circuit's highest water and the curve's", () => {
    // Circuit 60, valve 45 and the curve's own highest (70): each its own.
    expect(own([RADIATORS, VALVE]).map((l) => l.settings.maximum)).toEqual([60, 45]);
    // The curve's highest is lower than the circuit's: the line never goes above it.
    const low = { ...CURVE, hard_max: 50, circuit_max: 50, boiler_max: 50 };
    expect(own([RADIATORS, VALVE], 0, low).map((l) => l.settings.maximum)).toEqual([50, 45]);
    // A circuit with no highest water known: the curve's.
    expect(own([{ ...RADIATORS, max_flow: null }], 0, low)[0].settings.maximum).toBe(50);
    // No curve at all (control sets no water): the circuit's own, or none.
    expect(own([RADIATORS], 0, null)[0].settings.maximum).toBe(60);
    expect(own([{ ...RADIATORS, max_flow: null }], 0, null)[0].settings.maximum).toBeNull();
  });

  it("names the group of a line as Control state names whose water the boiler gives", () => {
    const [circuit, valve, , floor] = own([RADIATORS, VALVE, FAN, WITH_FLOOR]);
    expect(lineGroup(circuit)).toBe("circuit:main");
    expect(lineGroup(valve)).toBe("valve");
    expect(lineGroup(floor)).toBe("ground:floor");
    // A mixing circuit's line: its id, but for the one the main curve's group is named after.
    const [mixing] = mixingLines(installation([MIXING]), undefined);
    expect(lineGroup(mixing)).toBe("mixed");
    expect(lineGroup({ ...mixing, id: "main" })).toBe("circuit:main");
    expect(circuitGroup("main")).toBe("circuit:main");
    expect(floorGroup("main")).toBe("main:floor");
  });

  it("puts another automation's circuit on the main curve beside the main curve's own group", () => {
    const onMain = { ...FAN, water_choice: "main_curve" as const };
    expect(mainCurveGroups(installation([RADIATORS, onMain]))).toEqual(["main", "fan"]);
    // Step 10: and a circuit the boiler mixes itself, put on the main curve.
    const through = base("t", "T", "through_boiler", { water_choice: "main_curve" });
    expect(mainCurveGroups(installation([RADIATORS, through]))).toEqual(["main", circuitGroup("t")]);
    expect(mainCurveGroups(installation([{ ...through, water_choice: "own_curve" }]))).toEqual(["main"]);
    expect(mainCurveGroups(installation([RADIATORS, FAN]))).toEqual(["main"]); // its own water: its own group
    expect(mainCurveGroups(installation([]))).toEqual(["main"]);
    // Not answered fully (no mixer told), or a kind that has its own line: not on the main curve.
    expect(mainCurveGroups(installation([{ ...onMain, has_mixer: null }]))).toEqual(["main"]);
    expect(mainCurveGroups(installation([{ ...WITH_FLOOR, control: "separate" }]))).toEqual(["main"]);
    // A straight circuit on the main curve is the main group's already.
    expect(mainCurveGroups(installation([{ ...RADIATORS, water_choice: "main_curve" }]))).toEqual(["main"]);
  });
});

// ------------------------------------------------------ a curve of its own changed on the page

describe("a curve of its own changed on the page (W32)", () => {
  it("names the page's fields by whose curve it is", () => {
    expect(circuitField("main", "slope")).toBe("mixing_slope.main"); // as before
    expect(circuitField("main", "slope", "water")).toBe("water_slope.main");
    expect(circuitField("ground", "shift", "floor")).toBe("floor_shift.ground");
  });

  it("offers a line on a curve of its own whose two fields the plugin's form names", () => {
    const lines = own([RADIATORS, VALVE, FAN, WITH_FLOOR]);
    expect(curveCircuits(CURVE, lines).map((l) => l.id)).toEqual(["circuit:main", "valve", "ground:floor"]); // not the fixed one
    expect(curveCircuits({ ...CURVE, page: undefined }, lines)).toEqual([]); // an older plugin: none
    const half = pageFor("water_slope.main", "water_slope.valve", "water_shift.valve");
    expect(curveCircuits({ ...CURVE, page: half }, lines).map((l) => l.id)).toEqual(["valve"]);
  });

  it("does not offer a curve whose slope or shift the plugin does not give, or gives out of bounds", () => {
    const wrong = own([
      { ...RADIATORS, water_slope: Number.NaN },
      { ...VALVE, water_shift: 99 },
      { ...WITH_FLOOR, floor_slope: null },
    ]);
    expect(curveCircuits(CURVE, wrong)).toEqual([]);
  });

  it("does not take one circuit's field for another's, nor a mixing circuit's for a water's", () => {
    const [circuit] = own([RADIATORS]);
    const mixed = pageFor("mixing_slope.main", "mixing_shift.main"); // the mixing fields of that id
    expect(curveCircuits({ ...CURVE, page: mixed }, [circuit])).toEqual([]);
    const floorOnly = pageFor("floor_slope.main", "floor_shift.main");
    expect(curveCircuits({ ...CURVE, page: floorOnly }, [circuit])).toEqual([]);
  });

  it("takes the plugin's bounds for each, else the main curve's", () => {
    const [circuit, , floor] = own([RADIATORS, VALVE, WITH_FLOOR]);
    expect(lineBound(CURVE, circuit, "slope")).toEqual(SLOPE_BOUND);
    expect(lineBound(CURVE, floor, "shift")).toEqual(SHIFT_BOUND);
    expect(circuitBound(CURVE, "main", "shift", "water")).toEqual(SHIFT_BOUND);
    const none = { ...CURVE, page: undefined };
    expect(lineBound(none, circuit, "slope")).toEqual({ ...SLOPE_BOUND });
    // A field the form does not name: the main curve's bound, not another circuit's.
    const other = { ...CURVE, page: { ...CURVE.page, "water_slope.main": { min: 0.5, max: 2, step: 0.1, unit: null } } };
    expect(lineBound(other, circuit, "slope")).toMatchObject({ min: 0.5, max: 2 });
    expect(lineBound(other, floor, "slope")).toEqual(SLOPE_BOUND);
  });

  it("drafts from the saved curve by the line's group and sends what changed under the circuit", () => {
    const lines = curveCircuits(CURVE, own([RADIATORS, VALVE, WITH_FLOOR]));
    const drafts = circuitDraftsOf(lines);
    expect(drafts).toEqual({
      "circuit:main": { slope: 1.1, shift: 0.5 },
      valve: { slope: 0.6, shift: 0 },
      "ground:floor": { slope: 0.5, shift: -1 },
    });
    expect(circuitSaves(CURVE, lines, drafts)).toEqual({}); // nothing changed, nothing to save
    const moved = {
      ...drafts,
      "circuit:main": { slope: 1.2500000001, shift: 0.5 },
      "ground:floor": { slope: 0.5, shift: 2.26 },
    };
    // The circuit's own keys: the circuit's id (not its group's), `water_` for the circuit, `floor_` for its floor.
    expect(circuitSaves(CURVE, lines, moved)).toEqual({
      main: { water_slope: 1.25 },
      ground: { floor_shift: 2.5 },
    });
  });

  it("sends one circuit's own and its floor's together under the one circuit", () => {
    const both = { ...WITH_FLOOR, water_choice: "own_curve" as const, water_slope: 1, water_shift: 0 };
    const page = { ...CURVE, page: pageFor("water_slope.ground", "water_shift.ground", "floor_slope.ground", "floor_shift.ground") };
    const lines = curveCircuits(page, own([both]));
    expect(lines.map((l) => l.id)).toEqual(["ground", "ground:floor"]);
    const drafts = { ground: { slope: 1.5, shift: 0 }, "ground:floor": { slope: 0.5, shift: 1 } };
    expect(circuitSaves(page, lines, drafts)).toEqual({
      ground: { water_slope: 1.5, floor_shift: 1 },
    });
  });

  it("sends a mixing circuit's under its own keys as before, beside the others'", () => {
    const [mixing] = mixingLines(installation([MIXING]), undefined);
    const lines = curveCircuits(CURVE, [mixing, ...own([RADIATORS], 1)]);
    expect(lines.map((l) => l.id)).toEqual(["mixed", "circuit:main"]);
    const saves = circuitSaves(CURVE, lines, {
      mixed: { slope: 0.6, shift: 0 },
      "circuit:main": { slope: 1.1, shift: 1 },
    });
    expect(saves).toEqual({ mixed: { mixing_slope: 0.6 }, main: { water_shift: 1 } });
  });

  it("sends a shift in °F where the form shows °F, a slope as it is", () => {
    const fahrenheit: CurveSettings = {
      ...CURVE,
      page: { ...CURVE.page, "water_shift.main": { min: -27, max: 27, step: 1, unit: "°F", value: 0 } },
    };
    const lines = curveCircuits(fahrenheit, own([RADIATORS], 0, fahrenheit));
    expect(circuitSaves(fahrenheit, lines, { "circuit:main": { slope: 1.1, shift: 5 } })).toEqual({
      main: { water_shift: 9 },
    });
  });

  it("sends nothing for a draft that names no line offered, or a value that is no number", () => {
    const lines = curveCircuits(CURVE, own([RADIATORS]));
    expect(circuitSaves(CURVE, lines, { nowhere: { slope: 2, shift: 0 } })).toEqual({});
    expect(circuitSaves(CURVE, lines, {})).toEqual({});
    // The group's name, not the circuit's, keys a draft: the circuit's id alone is no line.
    expect(circuitSaves(CURVE, lines, { main: { slope: 2, shift: 0 } })).toEqual({});
  });
});

// ------------------------------------------------------------------------------- the names

describe("the names the water's source is told by (W32)", () => {
  const t = (key: string, values?: Record<string, string>) => localize("en", key, values);

  it("names a straight circuit's floor rooms as its underfloor, and the settings' first circuit apart", () => {
    const names = waterSourceNames(installation([RADIATORS, WITH_FLOOR, VALVE, FAN]), t);
    expect(names["circuit:main"]).toBe("Radiators");
    expect(names["ground"]).toBe("Ground");
    expect(names["ground:floor"]).toBe("Ground: underfloor");
    expect(names["main:floor"]).toBe("Radiators: underfloor");
    expect(names["valve"]).toBe("Valve");
    expect(names["fan"]).toBe("Fan");
  });

  it("gives no floor to a kind that has none to ask", () => {
    const names = waterSourceNames(installation([VALVE, FAN, MIXING]), t);
    expect(Object.keys(names).filter((id) => id.endsWith(":floor"))).toEqual([]);
  });

  it("names a circuit with no name by its number, in the user's language", () => {
    const names = waterSourceNames(installation([{ ...WITH_FLOOR, name: "2" }]), t);
    expect(names["ground"]).toBe("Circuit 2");
    expect(names["ground:floor"]).toBe("Circuit 2: underfloor");
    const pl = waterSourceNames(installation([WITH_FLOOR]), (k, v) => localize("pl", k, v));
    expect(pl["ground:floor"]).toBe("Ground: podłogówka");
  });

  it("keeps the rooms' names beside the circuits', and a circuit's name over a room's of the same id", () => {
    const named = { ...installation([RADIATORS]), room_names: { "climate.main": "Living", valve: "Room" } };
    const names = waterSourceNames(named as Installation, t);
    expect(names["climate.main"]).toBe("Living");
    expect(names["valve"]).toBe("Room"); // no circuit of that id: the room's stays
    const clash = waterSourceNames({ ...named, room_names: { "circuit:main": "Room" } } as Installation, t);
    expect(clash["circuit:main"]).toBe("Radiators");
  });

  it("is not thrown by an installation with no circuit, or an older plugin's without room names", () => {
    expect(waterSourceNames(installation([]), t)).toEqual({});
    const older = installation([RADIATORS]) as unknown as { room_names?: unknown };
    delete older.room_names;
    expect(waterSourceNames(older as Installation, t)["circuit:main"]).toBe("Radiators");
  });
});

// -------------------------------------------------------------------------------- the card

const STATE = (groups: string[] | null = null): HassEntity =>
  entity("sensor.control_state", "heating", {
    curve_outdoor: 0,
    target: 45,
    ...(groups
      ? { water_basis: "calling", water_groups: groups, water_rooms: ["climate.main"], water_unknown_rooms: [] }
      : {}),
  });

const MAIN_POINTS = [[-20, 66], [0, 45], [20, 20]];
const pointsOf = (slope: number, shift: number) => [
  [-20, Math.min(60, 20 + slope * 40 + shift)],
  [0, 20 + slope * 20 + shift],
  [20, 20 + shift],
];

interface Fake {
  hass: HomeAssistant;
  asked: Record<string, unknown>[];
}

function fake(state: HassEntity = STATE()): Fake {
  const asked: Record<string, unknown>[] = [];
  const hass = {
    language: "en",
    locale: { language: "en" },
    user: { is_admin: true },
    states: { [state.entity_id]: state },
    callWS: vi.fn(async (message: Record<string, unknown>) => {
      asked.push(message);
      if (message.type === "vtherm_smart_boiler/curve") {
        if ("hard_max" in message) return { points: pointsOf(Number(message.slope), Number(message.shift)), problems: [] };
        return { points: MAIN_POINTS, problems: [] };
      }
      return { saved: true, errors: {} };
    }),
    callService: vi.fn(),
  } as unknown as HomeAssistant;
  return { hass, asked };
}

async function settle(card: SmartBoilerCurve): Promise<void> {
  for (let i = 0; i < 8; i++) {
    await card.updateComplete;
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
}

async function card(circuits: CircuitInfo[], made: Fake = fake(), curve: CurveSettings = CURVE) {
  const element = new SmartBoilerCurve();
  element.hass = made.hass;
  element.installation = installation(circuits, curve);
  document.body.append(element);
  await settle(element);
  return { element, root: element.shadowRoot as ShadowRoot, asked: made.asked };
}

async function openPreview(element: SmartBoilerCurve, root: ShadowRoot): Promise<void> {
  [...root.querySelectorAll("button")].find((b) => b.textContent?.includes("Preview changes"))?.click();
  await settle(element);
}

async function slide(element: SmartBoilerCurve, input: HTMLInputElement, value: number): Promise<void> {
  input.value = String(value);
  input.dispatchEvent(new Event("input"));
  await settle(element);
}

const text = (node: Element | null | undefined) => node?.textContent?.replace(/\s+/g, " ").trim() ?? "";
const line = (root: ShadowRoot, id: string) => root.querySelector(`path.mixing[data-circuit="${id}"]`);

describe("the curve card with the circuits' own water (W32)", () => {
  it("draws each circuit's own water beside the main curve, a floor's too, in colours of their own", async () => {
    const { root, asked } = await card([RADIATORS, VALVE, FAN, WITH_FLOOR]);
    for (const id of ["circuit:main", "valve", "fan", "ground:floor"]) expect(line(root, id)).not.toBeNull();
    const colours = [...root.querySelectorAll("path.mixing")].map((p) => p.getAttribute("class"));
    expect(new Set(colours).size).toBe(3); // three colours, going round: the fourth line takes the first's
    // Asked of the plugin for the curves of its own, with the circuit's highest water; the fixed water is flat.
    const asks = asked.filter((m) => m.type === "vtherm_smart_boiler/curve" && "hard_max" in m);
    expect(asks).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ slope: 1.1, shift: 0.5, hard_max: 60 }),
        expect.objectContaining({ slope: 0.6, shift: 0, hard_max: 45 }),
        expect.objectContaining({ slope: 0.5, shift: -1, hard_max: 55 }),
      ]),
    );
    const legend = text(root.querySelector(".legend"));
    expect(legend).toContain("Radiators");
    expect(legend).toContain("Ground: underfloor");
    expect(legend).toContain("Fan");
  });

  it("draws nothing more for an older plugin, circuits on the main curve or unanswered", async () => {
    const older = [base("main", "Radiators", "unmixed_shared"), base("valve", "Valve", "passive_fixed")];
    const main = { ...RADIATORS, water_choice: "main_curve" as const };
    for (const circuits of [older, [main], [{ ...FAN, has_mixer: null }]]) {
      const { root } = await card(circuits);
      expect(root.querySelectorAll("path.mixing")).toHaveLength(0);
      document.body.innerHTML = "";
    }
  });

  it("offers the curve to change for each circuit on a curve of its own, and saves it by circuit", async () => {
    const { element, root, asked } = await card([RADIATORS, VALVE, FAN, WITH_FLOOR]);
    await openPreview(element, root);
    expect(text(root.querySelector(".which"))).toBe("Curve to change Main Radiators Valve Ground: underfloor");
    (root.querySelector('[data-curve="circuit:main"]') as HTMLButtonElement).click();
    await settle(element);
    const sliders = [...root.querySelectorAll<HTMLInputElement>('.param[data-circuit="circuit:main"] input')];
    expect(sliders.map((s) => [s.min, s.max, s.step, s.value])).toEqual([
      ["0.2", "4", "0.05", "1.1"],
      ["-15", "15", "0.5", "0.5"],
    ]);
    await slide(element, sliders[0], 1.3);
    expect(asked.filter((m) => m.type === "vtherm_smart_boiler/curve" && m.slope === 1.3)).toEqual([
      expect.objectContaining({ shift: 0.5, hard_min: 10, hard_max: 60 }),
    ]);
    // A second curve changed in the same save: the floor's, under the same circuit's id as its own.
    (root.querySelector('[data-curve="ground:floor"]') as HTMLButtonElement).click();
    await settle(element);
    const floor = [...root.querySelectorAll<HTMLInputElement>('.param[data-circuit="ground:floor"] input')];
    await slide(element, floor[1], 2);
    root.querySelector<HTMLButtonElement>(".actions button.primary")?.click();
    await settle(element);
    expect(text(root.querySelector("dialog dl"))).toContain("Radiators: Slope 1.10 → 1.30");
    root.querySelector<HTMLButtonElement>("dialog button.primary")?.click();
    await settle(element);
    expect(asked.filter((m) => m.type === "vtherm_smart_boiler/curve/save")).toEqual([
      {
        type: "vtherm_smart_boiler/curve/save",
        circuits: { main: { water_slope: 1.3 }, ground: { floor_shift: 2 } },
      },
    ]);
  });

  it("offers no curve to change from an older plugin's form, nor for a fixed water", async () => {
    for (const [circuits, curve] of [
      [[RADIATORS, VALVE], { ...CURVE, page: { slope: CURVE.page?.slope, shift: CURVE.page?.shift } }],
      [[FAN], CURVE],
      [[{ ...RADIATORS, water_choice: "fixed" as const, water_temperature: 40 }], CURVE],
    ] as [CircuitInfo[], CurveSettings][]) {
      const { element, root } = await card(circuits, fake(), curve);
      await openPreview(element, root);
      expect(root.querySelector(".which")).toBeNull();
      document.body.innerHTML = "";
    }
  });

  it("marks the curve in use: the circuit whose water the boiler gives, the main curve paler", async () => {
    const { root } = await card([RADIATORS, VALVE], fake(STATE(["circuit:main"])));
    expect(line(root, "circuit:main")?.getAttribute("class")).toContain("in-use");
    expect(line(root, "valve")?.getAttribute("class")).not.toContain("in-use");
    expect(root.querySelector('.legend [data-circuit="circuit:main"]')?.hasAttribute("data-in-use")).toBe(true);
    expect(text(root.querySelector('.legend [data-circuit="circuit:main"]'))).toContain("in use now");
    expect(root.querySelector('.legend [data-circuit="valve"]')?.hasAttribute("data-in-use")).toBe(false);
    expect(root.querySelector('.legend [data-circuit="main"]')?.hasAttribute("data-in-use")).toBe(false);
    expect(root.querySelector("path.line.idle")).not.toBeNull(); // the main curve, while another's water is given
  });

  it("marks the main curve in use where its group, or another automation's circuit put on it, gives the water", async () => {
    const onMain = { ...FAN, water_choice: "main_curve" as const };
    for (const groups of [["main"], ["fan"]]) {
      const { root } = await card([RADIATORS, VALVE, onMain], fake(STATE(groups)));
      expect(root.querySelector('.legend [data-circuit="main"]')?.hasAttribute("data-in-use")).toBe(true);
      expect(root.querySelector("path.line.idle")).toBeNull();
      expect(root.querySelector("path.mixing.in-use")).toBeNull(); // no line of its own is in use
      document.body.innerHTML = "";
    }
  });

  it("marks nothing where Control state does not say whose water it is, or says it wrongly", async () => {
    const wrong = (attributes: Record<string, unknown>) => entity("sensor.control_state", "heating", { curve_outdoor: 0, ...attributes });
    for (const state of [
      STATE(null), // none of the four
      wrong({ water_basis: "calling", water_groups: "circuit:main", water_rooms: [], water_unknown_rooms: [] }),
      wrong({ water_basis: "calling", water_groups: [7], water_rooms: [], water_unknown_rooms: [] }),
      wrong({ water_basis: "nobody", water_groups: ["valve"], water_rooms: [], water_unknown_rooms: [] }),
    ]) {
      const { root } = await card([RADIATORS, VALVE], fake(state));
      expect(root.querySelector("path.mixing.in-use")).toBeNull();
      expect(root.querySelector("path.line.idle")).toBeNull();
      expect(root.querySelector("[data-in-use]")).toBeNull();
      document.body.innerHTML = "";
    }
    // A group that is none of the circuits': nothing of theirs is marked.
    const unknown = STATE(["nowhere"]);
    const { root } = await card([RADIATORS, VALVE], fake(unknown));
    expect(root.querySelector("path.mixing.in-use")).toBeNull();
    expect(root.querySelector("[data-in-use]")).toBeNull();
  });
});
