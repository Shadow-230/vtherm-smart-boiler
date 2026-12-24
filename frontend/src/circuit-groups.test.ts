// W32 step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8; research contract "Step
// 11", A and B): what water each circuit was answered to take — the main curve, a curve of its own,
// a fixed temperature — and of its floor rooms where that is another, and whether the boiler's water
// is now set or held for it. Wrong, missing and mixed-up input: an older plugin that sends none of
// the keys, a choice of the wrong type, a source that names a circuit nobody has, twice, or that
// contradicts itself — each says nothing: no mark, no line, nothing thrown, never "undefined".
//
// Written from the plan and the contract, not from the code. The function names are the contract's
// (`severalWaters`, `circuitSettings`, `circuitWaterNow`, `waterNowWords`); the shapes of what they
// return ({ water, floor } and { basis, of }) are assumed from the interface list given with the
// task, to be checked against the code.
import { describe, expect, it } from "vitest";
import { circuitSettings, circuitWaterNow, severalWaters, waterNowWords } from "./circuit-groups";
import { LANGUAGES, keysOf, localize } from "./localize";
import type { CircuitInfo, Installation } from "./types";
import { MAIN_GROUP, circuitGroup, floorGroup, waterSource, type WaterSource } from "./water-source";

const base = (id: string, name: string, control: CircuitInfo["control"], more: Partial<CircuitInfo> = {}): CircuitInfo => ({
  id,
  name,
  control,
  fixed_temperature: null,
  max_flow: 60,
  needed: null,
  zones: [{ entity_id: `climate.${id}`, emitter: "radiator" }],
  ...more,
});

/** Radiators on the main curve. */
const RADIATORS = base("rad", "Radiators", "unmixed_shared", { water_choice: "main_curve" });
/** A straight circuit on a curve of its own. */
const OWN_CURVE = base("hall", "Hall", "unmixed_shared", {
  water_choice: "own_curve", water_slope: 0.8, water_shift: 0.5,
});
/** A straight circuit on fixed water. */
const OWN_FIXED = base("loft", "Loft", "unmixed_shared", { water_choice: "fixed", water_temperature: 48 });
/** A straight circuit whose rooms are on the main curve and whose floor rooms have fixed water. */
const WITH_FLOOR = base("ground", "Ground", "unmixed_shared", {
  water_choice: "main_curve", floor_choice: "fixed", floor_temperature: 33,
  zones: [
    { entity_id: "climate.ground_a", emitter: "radiator" },
    { entity_id: "climate.ground_b", emitter: "underfloor" },
  ],
});
/** The same, the floor on a curve of its own. */
const FLOOR_CURVE = { ...WITH_FLOOR, id: "ground2", name: "Ground 2", floor_choice: "own_curve" as const, floor_slope: 0.5, floor_shift: -1 };
/** A straight circuit with its own water whose floor rooms stay on the main curve. */
const OWN_FLOOR_MAIN = base("annex", "Annex", "unmixed_shared", {
  water_choice: "fixed", water_temperature: 50, floor_choice: "main_curve",
  zones: [
    { entity_id: "climate.annex_a", emitter: "radiator" },
    { entity_id: "climate.annex_b", emitter: "underfloor" },
  ],
});
/** A mixing valve the plugin runs. */
const MIXED = base("mixed", "Mixed", "mixing_valve", {
  max_flow: 45, mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
});
/** A fixed valve (thermostatic) on a curve of its own; its setting is its highest water. */
const VALVE = base("valve", "Valve", "passive_fixed", {
  fixed_temperature: 45, water_choice: "own_curve", water_slope: 0.6, water_shift: 0,
});
/** Another automation's circuit with its mixer answered, on fixed water. */
const FAN = base("fan", "Fan", "separate", { has_mixer: true, water_choice: "fixed", water_temperature: 50 });
/** The circuit the boiler mixes itself, on a curve of its own. */
const THROUGH = base("second", "Second", "through_boiler", {
  water_choice: "own_curve", water_slope: 0.7, water_shift: 0, max_flow: 45,
});

const CURVE = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false,
};

/** `curve: null`: an installation where control sets no water at all. */
const installation = (circuits: CircuitInfo[], curve: object | null = CURVE): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits, signals: { flame: "binary_sensor.flame" }, weather: null,
    entities: { control_state: "sensor.control_state" },
    curve: curve ?? undefined, short_burn_min: 10, room_names: {},
  }) as unknown as Installation;

const MAIN_WORDS = "the main curve: slope 1.20 · shift 0.0";
const en = (key: string, values?: Record<string, string>) => localize("en", key, values);
const pl = (key: string, values?: Record<string, string>) => localize("pl", key, values);

const LEAKS = [/undefined/i, /\bnull\b/i, /NaN/, /\[object/, /\{\w+\}/, /\b(water_source|mixing)\./];
function clean(text: string | null): void {
  if (text === null) return;
  expect(text.trim()).not.toBe("");
  for (const leak of LEAKS) expect(text).not.toMatch(leak);
}

const settings = (circuit: CircuitInfo, house: CircuitInfo[], main: string | null = MAIN_WORDS, language = "en") =>
  circuitSettings(circuit, installation(house), main, language, language === "pl" ? pl : en);

// ------------------------------------------------------------------ a house with several waters

describe("whether the house has any water beyond the main curve's (severalWaters)", () => {
  it("is false in a house of the main curve alone: straight circuits, a fixed valve left unanswered", () => {
    expect(severalWaters(installation([RADIATORS]))).toBe(false);
    expect(severalWaters(installation([RADIATORS, base("b", "B", "unmixed_shared", { water_choice: "main_curve" })]))).toBe(false);
    expect(severalWaters(installation([RADIATORS, base("v", "V", "passive_fixed", { fixed_temperature: 40 })]))).toBe(false);
    expect(severalWaters(installation([base("u", "U", "unmixed_shared")]))).toBe(false); // nothing answered
    // Floor rooms answered the main curve too: still the main curve alone.
    expect(severalWaters(installation([{ ...WITH_FLOOR, floor_choice: "main_curve" }]))).toBe(false);
  });

  it("is false with no circuit at all", () => {
    expect(severalWaters(installation([]))).toBe(false);
  });

  it("is true with a mixing valve the plugin runs", () => {
    expect(severalWaters(installation([RADIATORS, MIXED]))).toBe(true);
  });

  it("is true with a straight circuit on a curve of its own or on fixed water", () => {
    expect(severalWaters(installation([RADIATORS, OWN_CURVE]))).toBe(true);
    expect(severalWaters(installation([RADIATORS, OWN_FIXED]))).toBe(true);
  });

  it("is true with floor rooms that have water of their own, whatever their circuit takes", () => {
    expect(severalWaters(installation([RADIATORS, WITH_FLOOR]))).toBe(true);
    expect(severalWaters(installation([RADIATORS, FLOOR_CURVE]))).toBe(true);
  });

  it("is true with a fixed valve, another automation's circuit or the circuit the boiler mixes, once answered", () => {
    expect(severalWaters(installation([RADIATORS, VALVE]))).toBe(true);
    expect(severalWaters(installation([RADIATORS, FAN]))).toBe(true);
    expect(severalWaters(installation([RADIATORS, THROUGH]))).toBe(true);
  });

  it("is false for another automation's circuit whose mixer was not answered (it is not an answer yet)", () => {
    for (const mixer of [null, undefined, "yes", 1]) {
      const fan = { ...FAN, has_mixer: mixer as unknown as boolean };
      expect(severalWaters(installation([RADIATORS, fan]))).toBe(false);
    }
  });

  it("is false where control sets no water at all (no curve), whatever the circuits were answered", () => {
    expect(severalWaters(installation([RADIATORS, OWN_CURVE, VALVE], null))).toBe(false);
  });

  it("takes a choice of the wrong type or one it does not know as not answered", () => {
    for (const wrong of ["lukewarm", "", "OWN_CURVE", 1, true, ["own_curve"], {}, null, undefined, Number.NaN]) {
      const circuit = { ...OWN_CURVE, water_choice: wrong as never, floor_choice: wrong as never };
      expect(severalWaters(installation([RADIATORS, circuit])), JSON.stringify(wrong)).toBe(false);
    }
  });

  it("does not count a floor choice stored for a circuit that is not asked about one", () => {
    // A fixed valve has no floor rooms of its own to answer for.
    const stale = { ...VALVE, water_choice: "main_curve" as const, floor_choice: "fixed" as const };
    expect(severalWaters(installation([RADIATORS, stale]))).toBe(false);
  });

  it("counts another automation's circuit as a water of its own once it is answered, as control does", () => {
    // Control gives it a group of its own, whatever it was answered (core: `own_water`).
    const answered = { ...FAN, water_choice: "main_curve" as const };
    expect(severalWaters(installation([RADIATORS, answered]))).toBe(true);
  });
});

// ----------------------------------------------------------- what each circuit's water follows

describe("what a circuit's water follows, in words (circuitSettings)", () => {
  it("tells nothing in a house of the main curve alone, whatever a circuit holds", () => {
    const house = [RADIATORS, base("b", "B", "unmixed_shared", { water_choice: "main_curve" })];
    for (const circuit of house) expect(settings(circuit, house)).toEqual({ water: null, floor: null });
    // No curve: control sets no water, so none is told.
    const none = [RADIATORS, OWN_CURVE];
    expect(circuitSettings(OWN_CURVE, installation(none, null), MAIN_WORDS, "en", en)).toEqual({ water: null, floor: null });
  });

  it("tells a straight circuit with a curve of its own beside a mixing valve its own curve, never the main curve", () => {
    const house = [RADIATORS, OWN_CURVE, MIXED];
    const { water, floor } = settings(OWN_CURVE, house);
    expect(water).toContain("its own curve");
    expect(water).toContain("0.80"); // its slope
    expect(water).not.toMatch(/main curve/i);
    expect(floor).toBeNull();
    clean(water);
  });

  it("tells a straight circuit on fixed water its fixed water, never the main curve", () => {
    const { water } = settings(OWN_FIXED, [RADIATORS, OWN_FIXED, MIXED]);
    expect(water).toContain("fixed water");
    expect(water).toContain("48");
    expect(water).not.toMatch(/main curve/i);
  });

  it("tells a straight circuit answered the main curve the main curve", () => {
    expect(settings(RADIATORS, [RADIATORS, OWN_CURVE, MIXED]).water).toBe(MAIN_WORDS);
  });

  it("tells a straight circuit nobody answered the main curve, while it is the only straight one", () => {
    const open = base("open", "Open", "unmixed_shared");
    expect(settings(open, [open, MIXED]).water).toBe(MAIN_WORDS);
  });

  it("tells no water for a straight circuit nobody answered where several are straight: it is not known", () => {
    const one = base("one", "One", "unmixed_shared");
    const two = base("two", "Two", "unmixed_shared");
    const found = settings(one, [one, two, OWN_CURVE]);
    expect(found.water).not.toBe(MAIN_WORDS);
    expect(found.water ?? "").not.toMatch(/main curve/i);
  });

  it("tells the floor rooms of a circuit that have their own water, beside the circuit's", () => {
    const house = [RADIATORS, WITH_FLOOR, MIXED];
    const { water, floor } = settings(WITH_FLOOR, house);
    expect(water).toBe(MAIN_WORDS);
    expect(floor).toContain("underfloor");
    expect(floor).toContain("fixed water");
    expect(floor).toContain("33");
    const curved = settings(FLOOR_CURVE, [RADIATORS, FLOOR_CURVE]);
    expect(curved.water).toBe(MAIN_WORDS);
    expect(curved.floor).toContain("its own curve");
    expect(curved.floor).toContain("0.50");
    clean(floor);
    clean(curved.floor);
  });

  it("tells the floor rooms left on the main curve so, while their circuit has water of its own", () => {
    const { water, floor } = settings(OWN_FLOOR_MAIN, [RADIATORS, OWN_FLOOR_MAIN]);
    expect(water).toContain("fixed water");
    expect(water).not.toMatch(/main curve/i);
    expect(floor).toContain(MAIN_WORDS);
    expect(floor).toContain("underfloor");
  });

  it("tells a fixed valve its own curve or fixed water as answered, and the main curve where it was not asked", () => {
    expect(settings(VALVE, [RADIATORS, VALVE]).water).toContain("its own curve");
    const fixed = { ...VALVE, water_choice: "fixed" as const, water_temperature: 40 };
    expect(settings(fixed, [RADIATORS, fixed]).water).toContain("fixed water");
    // A valve whose water was not answered takes the main curve's (the settings' default).
    const unanswered = { ...VALVE, water_choice: null };
    expect(settings(unanswered, [unanswered, MIXED]).water).toBe(MAIN_WORDS);
    // A valve has no floor rooms of its own to answer for.
    expect(settings(VALVE, [RADIATORS, VALVE]).floor).toBeNull();
  });

  it("tells another automation's circuit its answer, and nothing until its mixer is answered", () => {
    expect(settings(FAN, [RADIATORS, FAN]).water).toContain("fixed water");
    const unanswered = { ...FAN, has_mixer: null };
    const found = settings(unanswered, [RADIATORS, unanswered, MIXED]);
    expect(found.water ?? "").not.toMatch(/fixed water|its own curve/);
    expect(found.water ?? "").not.toMatch(/main curve/i);
  });

  it("tells the circuit the boiler mixes the water it was answered", () => {
    expect(settings(THROUGH, [RADIATORS, THROUGH]).water).toContain("its own curve");
    expect(settings(THROUGH, [RADIATORS, THROUGH]).floor).toBeNull();
  });

  it("tells a mixing valve its own settings, and no floor rooms", () => {
    const { water, floor } = settings(MIXED, [RADIATORS, MIXED]);
    expect(water).toContain("its own curve");
    expect(floor).toBeNull();
  });

  it("tells it in Polish too", () => {
    const { water } = settings(OWN_CURVE, [RADIATORS, OWN_CURVE, MIXED], "krzywa główna", "pl");
    expect(water).toContain("własna krzywa");
    const { floor } = settings(WITH_FLOOR, [RADIATORS, WITH_FLOOR], "krzywa główna", "pl");
    expect(floor).toContain("stała woda");
    expect(floor).not.toBe(settings(WITH_FLOOR, [RADIATORS, WITH_FLOOR]).floor);
    clean(water);
    clean(floor);
  });

  it("leaves a line out where its numbers are no numbers, and never throws or shows junk", () => {
    for (const bad of [Number.NaN, "1.2", null, undefined, Infinity, {}, [1]]) {
      const curve = { ...OWN_CURVE, water_slope: bad as never };
      const fixed = { ...OWN_FIXED, water_temperature: bad as never };
      const floor = { ...FLOOR_CURVE, floor_shift: bad as never };
      for (const circuit of [curve, fixed, { ...VALVE, water_shift: bad as never }]) {
        const found = settings(circuit, [RADIATORS, circuit, MIXED]);
        clean(found.water);
        clean(found.floor);
        // Its water has no numbers: nothing is told, and it is not the main curve's either.
        expect(found.water ?? "", String(bad)).not.toMatch(/main curve/i);
      }
      // The floor rooms' curve has none: their line is left out, the circuit's own stands.
      const found = settings(floor, [RADIATORS, floor, MIXED]);
      expect(found.floor, String(bad)).toBeNull();
      expect(found.water).toBe(MAIN_WORDS);
    }
  });

  it("leaves the main curve's line out where the main curve is not told (a curve with no numbers)", () => {
    const house = [RADIATORS, WITH_FLOOR, OWN_FLOOR_MAIN, MIXED];
    for (const circuit of house) {
      const found = settings(circuit, house, null);
      clean(found.water);
      clean(found.floor);
    }
    expect(settings(RADIATORS, house, null).water).toBeNull();
    expect(settings(OWN_FLOOR_MAIN, house, null).floor).toBeNull();
  });

  it("does not change what it was given", () => {
    const house = [RADIATORS, OWN_CURVE, WITH_FLOOR, MIXED];
    const before = JSON.stringify(house);
    for (const circuit of house) settings(circuit, house);
    expect(JSON.stringify(house)).toBe(before);
  });
});

// ------------------------------------------------------------------- whose water the boiler gives

const source = (basis: string, groups: string[], rooms: string[] = [], unknown: string[] = []): WaterSource => {
  const read = waterSource({
    attributes: { water_basis: basis, water_groups: groups, water_rooms: rooms, water_unknown_rooms: unknown },
  });
  if (!read) throw new Error(`not a source: ${basis} ${groups}`);
  return read;
};

describe("whether the boiler's water is set or held for a circuit now (circuitWaterNow)", () => {
  it("marks the circuit the source names, calling or held", () => {
    expect(circuitWaterNow(OWN_CURVE, source("calling", [circuitGroup("hall")], ["climate.hall"]))).toMatchObject({ basis: "calling", of: "water" });
    expect(circuitWaterNow(OWN_CURVE, source("held", [circuitGroup("hall")], ["climate.hall"]))).toMatchObject({ basis: "held", of: "water" });
    expect(circuitWaterNow(MIXED, source("calling", ["mixed"], ["climate.mixed"]))).toMatchObject({ basis: "calling", of: "water" });
    expect(circuitWaterNow(VALVE, source("calling", ["valve"]))).toMatchObject({ of: "water" });
    expect(circuitWaterNow(FAN, source("calling", ["fan"]))).toMatchObject({ of: "water" });
    expect(circuitWaterNow(THROUGH, source("held", ["second"]))).toMatchObject({ basis: "held", of: "water" });
  });

  it("marks the circuit whose id is the main curve's group by the group of its own", () => {
    const first = base(MAIN_GROUP, "First", "unmixed_shared", { water_choice: "own_curve", water_slope: 1, water_shift: 0 });
    expect(circuitWaterNow(first, source("calling", [circuitGroup(MAIN_GROUP)]))).toMatchObject({ of: "water" });
    // The group "main" is the main curve's, not this circuit's own water.
    expect(circuitWaterNow(first, source("calling", [MAIN_GROUP]))).toBeNull();
  });

  it("marks the circuits on the main curve where the source names the main curve", () => {
    const named = source("calling", [MAIN_GROUP], ["climate.rad"]);
    expect(circuitWaterNow(RADIATORS, named)).toMatchObject({ basis: "calling", of: "water" });
    // A circuit with water of its own and a mixing valve are not on the main curve.
    expect(circuitWaterNow(OWN_CURVE, named)).toBeNull();
    expect(circuitWaterNow(MIXED, named)).toBeNull();
    expect(circuitWaterNow(FAN, named)).toBeNull();
    // A circuit answered nothing is on it too; the floor rooms of a circuit are its own group's.
    expect(circuitWaterNow(base("open", "Open", "unmixed_shared"), named)).toMatchObject({ of: "water" });
    expect(circuitWaterNow(base("v", "V", "passive_fixed", { fixed_temperature: 40 }), named)).toMatchObject({ of: "water" });
  });

  it("does not mark a circuit with no rooms by the main curve's calls", () => {
    const empty = { ...RADIATORS, id: "empty", zones: [] };
    expect(circuitWaterNow(empty, source("calling", [MAIN_GROUP]))).toBeNull();
  });

  it("marks the floor rooms of a circuit where the source names their group, not the circuit", () => {
    const named = source("calling", [floorGroup("ground")], ["climate.ground_b"]);
    expect(circuitWaterNow(WITH_FLOOR, named)).toMatchObject({ basis: "calling", of: "floor" });
    expect(circuitWaterNow(WITH_FLOOR, source("held", [floorGroup("ground")]))).toMatchObject({ basis: "held", of: "floor" });
    expect(circuitWaterNow(RADIATORS, named)).toBeNull();
  });

  it("marks the floor rooms left on the main curve where the main curve is named", () => {
    const found = circuitWaterNow(OWN_FLOOR_MAIN, source("calling", [MAIN_GROUP], ["climate.annex_b"]));
    expect(found).toMatchObject({ basis: "calling", of: "floor" });
    // Its own water is not the main curve's.
    expect(circuitWaterNow(OWN_FLOOR_MAIN, source("calling", [circuitGroup("annex")]))).toMatchObject({ of: "water" });
  });

  it("marks two circuits at once where the source names both", () => {
    const both = source("calling", [circuitGroup("hall"), floorGroup("ground")], ["climate.hall", "climate.ground_b"]);
    expect(circuitWaterNow(OWN_CURVE, both)).toMatchObject({ of: "water" });
    expect(circuitWaterNow(WITH_FLOOR, both)).toMatchObject({ of: "floor" });
    expect(circuitWaterNow(RADIATORS, both)).toBeNull();
    const withMain = source("calling", [MAIN_GROUP, circuitGroup("hall")]);
    expect(circuitWaterNow(RADIATORS, withMain)).toMatchObject({ of: "water" });
    expect(circuitWaterNow(OWN_CURVE, withMain)).toMatchObject({ of: "water" });
  });

  it("marks nobody for nobody", () => {
    const nobody = source("nobody", []);
    for (const circuit of [RADIATORS, OWN_CURVE, WITH_FLOOR, MIXED, VALVE, FAN, THROUGH]) {
      expect(circuitWaterNow(circuit, nobody)).toBeNull();
    }
  });

  it("marks nothing where there is no source: an older plugin, a past moment, a source the page refuses", () => {
    for (const circuit of [RADIATORS, OWN_CURVE, WITH_FLOOR, MIXED]) expect(circuitWaterNow(circuit, null)).toBeNull();
    // The refusals are `waterSource`'s: a wrong, missing or contradictory source reads as none.
    const refused = [
      { water_basis: "calling", water_groups: [], water_rooms: [], water_unknown_rooms: [] }, // calls, names nobody
      { water_basis: "nobody", water_groups: ["hall"], water_rooms: [], water_unknown_rooms: [] }, // nobody, yet a group
      { water_basis: "nobody", water_groups: [], water_rooms: ["climate.hall"], water_unknown_rooms: [] },
      { water_basis: "dancing", water_groups: ["hall"], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: "hall", water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: ["hall", 7], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: [null], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: ["hall"] }, // the other two missing
      {},
    ];
    for (const attributes of refused) {
      const read = waterSource({ attributes });
      expect(read, JSON.stringify(attributes)).toBeNull();
      for (const circuit of [OWN_CURVE, RADIATORS]) expect(circuitWaterNow(circuit, read)).toBeNull();
    }
  });

  it("marks nothing for a group that is no circuit of the house, and does not throw", () => {
    const ghost = source("calling", ["ghost", "ghost:floor", "circuit:ghost"]);
    for (const circuit of [RADIATORS, OWN_CURVE, WITH_FLOOR, MIXED, VALVE, FAN, THROUGH]) {
      expect(circuitWaterNow(circuit, ghost)).toBeNull();
    }
  });

  it("marks a circuit once where its group is named twice", () => {
    const twice = source("calling", ["hall", "hall", circuitGroup("hall")]);
    expect(circuitWaterNow(OWN_CURVE, twice)).toMatchObject({ of: "water" });
  });

  it("does not take a floor group for a circuit that has no floor rooms of its own to answer for", () => {
    // Only a straight circuit has floor rooms with water of their own; a valve's group is its id.
    expect(circuitWaterNow(VALVE, source("calling", [floorGroup("valve")]))).toBeNull();
    expect(circuitWaterNow(MIXED, source("calling", [floorGroup("mixed")]))).toBeNull();
  });
});

describe("a set and a held water in words (waterNowWords)", () => {
  const WORDS = [
    { basis: "calling", of: "water" },
    { basis: "held", of: "water" },
    { basis: "calling", of: "floor" },
    { basis: "held", of: "floor" },
  ] as const;

  it("tells calling and held in different words, the circuit's and its floor's too, never by a colour", () => {
    for (const t of [en, pl]) {
      const found = WORDS.map((now) => waterNowWords(now, t));
      const texts = found.map((f) => f.text);
      const briefs = found.map((f) => f.brief);
      expect(new Set(texts).size).toBe(4);
      expect(new Set(briefs).size).toBe(4);
      for (const { text, brief } of found) {
        clean(text);
        clean(brief);
        expect(brief.length).toBeLessThan(text.length); // a few words for under the drawing
      }
    }
  });

  it("names the floor where it is the floor rooms, and not where it is the circuit", () => {
    expect(waterNowWords({ basis: "calling", of: "floor" }, en).text).toMatch(/underfloor/);
    expect(waterNowWords({ basis: "calling", of: "water" }, en).text).not.toMatch(/underfloor/);
    expect(waterNowWords({ basis: "held", of: "water" }, en).text).toMatch(/held/);
    expect(waterNowWords({ basis: "calling", of: "water" }, en).text).toMatch(/set/);
  });

  it("is in Polish different from English, with no English left in it", () => {
    for (const now of WORDS) {
      expect(waterNowWords(now, pl)).not.toEqual(waterNowWords(now, en));
    }
  });
});

describe("the page's texts for it", () => {
  const KEYS = [
    "water_source.floor_setting",
    "water_source.set_calling", "water_source.set_calling_floor", "water_source.set_held", "water_source.set_held_floor",
    "water_source.brief_calling", "water_source.brief_calling_floor", "water_source.brief_held", "water_source.brief_held_floor",
    "mixing.main_curve", "mixing.own_curve", "mixing.own_curve_max", "mixing.own_fixed", "mixing.own_fixed_max",
  ];

  it("has every key it uses in English and in Polish", () => {
    for (const key of KEYS) {
      for (const language of Object.keys(LANGUAGES)) {
        const text = localize(language, key);
        expect(text, `${language}: ${key}`).not.toBe(key);
        expect(text.trim()).not.toBe("");
      }
    }
  });

  it("holds the same keys in both languages", () => {
    const english = keysOf(LANGUAGES.en).sort();
    expect(keysOf(LANGUAGES.pl).sort()).toEqual(english);
  });
});
