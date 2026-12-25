// @vitest-environment happy-dom
// W32 step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8; research contract "Step
// 11", A and B): Boiler now's list of circuits and the installation's drawing tell what water each
// circuit has — a straight circuit with a curve of its own or fixed water beside a mixing valve never
// says "main curve" —, that of the floor rooms sharing a circuit, and mark, in words, the circuit the
// boiler's water is now set for or held for. Wrong, missing and mixed-up input: an older plugin
// that sends none of the keys, a source that names no circuit, contradicts itself, is nobody's or a
// past moment's — nothing is marked, nothing throws, the rest stands. A house with the main curve
// alone is drawn and listed exactly as before.
//
// Written from the plan and the contract, not from the code. The markup's names are the contract's:
// `.water-now[data-water-now="calling|held"]` in the list and the drawing, `[data-floor-setting]` in
// the list, `circuitsNow()`'s `setting`, `floorSetting` and `waterNow`.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";
import { circuitsNow, DashboardBoilerNow } from "./dashboard-widgets";
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { BOILER_NOW_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import type { LiveInputs } from "./live";
import { localize } from "./localize";
import { schematicView } from "./schematic";
import { SmartBoilerSchematic } from "./schematic-card";
import type { CircuitInfo, HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => {
  document.body.innerHTML = "";
  followUnit({ config: { unit_system: { temperature: "°C" } } });
});

const circuit = (id: string, name: string, control: CircuitInfo["control"], more: Partial<CircuitInfo> = {}): CircuitInfo => ({
  id,
  name,
  control,
  fixed_temperature: null,
  max_flow: 60,
  needed: null,
  zones: [{ entity_id: `climate.${id}`, emitter: "radiator" }],
  ...more,
});

const RADIATORS = circuit("rad", "Radiators", "unmixed_shared", { water_choice: "main_curve" });
const HALL = circuit("hall", "Hall", "unmixed_shared", { water_choice: "own_curve", water_slope: 0.8, water_shift: 0.5 });
const GROUND = circuit("ground", "Ground", "unmixed_shared", {
  water_choice: "main_curve", floor_choice: "fixed", floor_temperature: 33,
  zones: [
    { entity_id: "climate.ground_a", emitter: "radiator" },
    { entity_id: "climate.ground_b", emitter: "underfloor" },
  ],
});
const MIXED = circuit("mixed", "Mixed", "mixing_valve", {
  max_flow: 45, mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
});
/** The house: radiators on the main curve, a hall on a curve of its own, a ground floor whose floor
 * rooms have fixed water, and a mixing valve the plugin runs. */
const HOUSE = [RADIATORS, HALL, GROUND, MIXED];
/** The same with the main curve alone: nobody has water of their own. */
const PLAIN = [
  RADIATORS,
  circuit("hall", "Hall", "unmixed_shared", { water_choice: "main_curve" }),
  circuit("ground", "Ground", "unmixed_shared", { water_choice: "main_curve", floor_choice: "main_curve" }),
];

const CURVE = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false,
};
const installation = (circuits: CircuitInfo[]): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits,
    signals: { flame: "binary_sensor.flame", dhw_active: "binary_sensor.dhw" },
    weather: null,
    entities: { control_state: "sensor.control_state", demand_count: "sensor.calling" },
    curve: CURVE, short_burn_min: 10, room_names: {},
  }) as unknown as Installation;

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id, state, attributes, last_changed: "", last_updated: "",
});

/** Control state telling whose water the boiler gives. */
const told = (basis: string, groups: unknown, rooms: unknown = [], unknown: unknown = []) =>
  entity("sensor.control_state", "heating", {
    water_basis: basis, water_groups: groups, water_rooms: rooms, water_unknown_rooms: unknown,
  });

const states = (more: HassEntity[]): Record<string, HassEntity> =>
  Object.fromEntries(
    [entity("binary_sensor.flame", "on"), entity("binary_sensor.dhw", "off"), ...more].map((e) => [e.entity_id, e]),
  );

function inputs(more: HassEntity[], circuits: CircuitInfo[] = HOUSE, language = "en", past = false): LiveInputs {
  return {
    installation: installation(circuits),
    states: states(more),
    language,
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
    ...(past ? { past: true } : {}),
  };
}
const now = (more: HassEntity[], circuits?: CircuitInfo[], language = "en", past = false) =>
  circuitsNow(inputs(more, circuits, language, past));
const byId = (list: ReturnType<typeof circuitsNow>, id: string) => {
  const found = list.find((item) => item.id === id);
  if (!found) throw new Error(id);
  return found;
};

const LEAKS = [/undefined/i, /\bnull\b/i, /NaN/, /\[object/, /\{\w+\}/, /\bwater_source\./];

// ----------------------------------------------------------- the list's data (circuitsNow)

describe("what each circuit's water follows in Boiler now's list (circuitsNow)", () => {
  it("tells every circuit its real choice: the main curve, its own curve, fixed", () => {
    const list = now([]);
    expect(byId(list, "rad").setting).toContain("main curve");
    expect(byId(list, "hall").setting).toContain("its own curve");
    expect(byId(list, "hall").setting).not.toMatch(/main curve/i);
    expect(byId(list, "ground").setting).toContain("main curve");
    expect(byId(list, "mixed").setting).toContain("its own curve");
  });

  it("tells the floor rooms of a circuit beside its water, where theirs is another", () => {
    const list = now([]);
    expect(byId(list, "ground").floorSetting).toMatch(/underfloor.*fixed water.*33/);
    for (const id of ["rad", "hall", "mixed"]) expect(byId(list, id).floorSetting, id).toBeUndefined();
  });

  it("tells a fixed valve, another automation's circuit and the circuit the boiler mixes, as answered", () => {
    const valve = circuit("valve", "Valve", "passive_fixed", { fixed_temperature: 45, water_choice: "own_curve", water_slope: 0.6, water_shift: 0 });
    const fan = circuit("fan", "Fan", "separate", { has_mixer: true, water_choice: "fixed", water_temperature: 50 });
    const second = circuit("second", "Second", "through_boiler", { water_choice: "own_curve", water_slope: 0.7, water_shift: 0, max_flow: 45 });
    const list = now([], [RADIATORS, valve, fan, second]);
    expect(byId(list, "valve").setting).toContain("its own curve");
    expect(byId(list, "fan").setting).toContain("fixed water");
    expect(byId(list, "second").setting).toContain("its own curve");
    for (const id of ["valve", "fan", "second"]) expect(byId(list, id).setting, id).not.toMatch(/main curve/i);
  });

  it("keeps the main curve's words for a straight circuit beside a mixing valve where it was answered so", () => {
    const list = now([], [RADIATORS, MIXED]);
    expect(byId(list, "rad").setting).toContain("main curve");
  });

  it("tells the floor rooms left on the main curve so, beside a circuit with water of its own", () => {
    const annex = circuit("annex", "Annex", "unmixed_shared", {
      water_choice: "fixed", water_temperature: 50, floor_choice: "main_curve",
      zones: [{ entity_id: "climate.annex_a", emitter: "radiator" }, { entity_id: "climate.annex_b", emitter: "underfloor" }],
    });
    const found = byId(now([], [RADIATORS, annex]), "annex");
    expect(found.setting).toContain("fixed water");
    expect(found.floorSetting).toMatch(/underfloor.*main curve/);
  });

  it("says it in Polish", () => {
    const list = now([], HOUSE, "pl");
    expect(byId(list, "hall").setting).toContain("własna krzywa");
    expect(byId(list, "ground").floorSetting).toContain("stała woda");
    expect(byId(list, "ground").floorSetting).not.toBe(byId(now([]), "ground").floorSetting);
  });

  it("looks exactly as before in a house of the main curve alone", () => {
    const list = now([], PLAIN); // the plugin sends none of the four keys there
    for (const item of list) {
      expect(item.setting, item.id).toBeUndefined();
      expect(item.floorSetting, item.id).toBeUndefined();
      expect(item.waterNow, item.id).toBeUndefined();
      expect(Object.keys(item).sort(), item.id).toEqual(["active", "fed", "id", "name", "rooms", "state"]);
    }
    // And as an older plugin that sends no answer of any choice would have it listed.
    const old = PLAIN.map(({ water_choice: _w, floor_choice: _f, ...rest }) => rest as CircuitInfo);
    expect(now([], old)).toEqual(list);
  });

  it("does not throw or show junk where a circuit's choice or numbers are of the wrong type", () => {
    for (const wrong of [Number.NaN, "1.2", null, undefined, Infinity, {}, [1], true]) {
      const hall = { ...HALL, water_slope: wrong as never, water_choice: wrong === true ? ("lukewarm" as never) : HALL.water_choice };
      const ground = { ...GROUND, floor_temperature: wrong as never };
      const list = now([told("calling", ["hall"], ["climate.hall"])], [RADIATORS, hall, ground, MIXED]);
      for (const item of list) {
        for (const text of [item.setting, item.floorSetting, item.waterNow?.text]) {
          if (text === undefined) continue;
          for (const leak of LEAKS) expect(text, `${String(wrong)} ${item.id}`).not.toMatch(leak);
        }
      }
      expect(byId(list, "hall").setting ?? "").not.toMatch(/main curve/i);
    }
  });

  it("does not change the installation or the states it is given", () => {
    const run = inputs([told("calling", ["hall"], ["climate.hall"])]);
    const before = JSON.stringify([run.installation, run.states]);
    circuitsNow(run);
    expect(JSON.stringify([run.installation, run.states])).toBe(before);
  });
});

describe("whose water the boiler gives now in Boiler now's list (circuitsNow)", () => {
  it("marks the circuit named, set for it where a call sets the water", () => {
    const list = now([told("calling", ["hall"], ["climate.hall"])]);
    expect(byId(list, "hall").waterNow).toMatchObject({ basis: "calling" });
    for (const id of ["rad", "ground", "mixed"]) expect(byId(list, id).waterNow, id).toBeUndefined();
  });

  it("marks the circuit named, held for it after the last call, in other words than a call", () => {
    const calling = byId(now([told("calling", ["hall"], ["climate.hall"])]), "hall").waterNow;
    const held = byId(now([told("held", ["hall"], ["climate.hall"])]), "hall").waterNow;
    expect(held).toMatchObject({ basis: "held" });
    expect(held?.text).not.toBe(calling?.text);
    for (const text of [calling?.text ?? "", held?.text ?? ""]) {
      expect(text.length).toBeGreaterThan(5);
      for (const leak of LEAKS) expect(text).not.toMatch(leak);
    }
  });

  it("marks the mixing valve and the main curve's circuits where they are named", () => {
    expect(byId(now([told("calling", ["mixed"])]), "mixed").waterNow).toMatchObject({ basis: "calling" });
    const main = now([told("calling", ["main"], ["climate.rad"])]);
    expect(byId(main, "rad").waterNow).toMatchObject({ basis: "calling" });
    expect(byId(main, "hall").waterNow).toBeUndefined();
    expect(byId(main, "mixed").waterNow).toBeUndefined();
  });

  it("marks the floor rooms of a circuit, not the circuit, where their group is named", () => {
    const list = now([told("calling", ["ground:floor"], ["climate.ground_b"])]);
    const found = byId(list, "ground").waterNow;
    expect(found).toMatchObject({ basis: "calling" });
    // The floor rooms in other words than the whole circuit.
    const whole = byId(now([told("calling", ["main"], ["climate.ground_a"])]), "ground").waterNow;
    expect(whole).toMatchObject({ basis: "calling" });
    expect(found?.text).not.toBe(whole?.text);
    expect(byId(list, "rad").waterNow).toBeUndefined();
  });

  it("marks two circuits at once", () => {
    const list = now([told("calling", ["hall", "ground:floor", "mixed"], ["climate.hall", "climate.ground_b"])]);
    expect(list.filter((item) => item.waterNow).map((item) => item.id).sort()).toEqual(["ground", "hall", "mixed"]);
    expect(byId(list, "rad").waterNow).toBeUndefined();
  });

  it("marks nobody for nobody", () => {
    const list = now([told("nobody", [])]);
    expect(list.filter((item) => item.waterNow)).toEqual([]);
  });

  it("marks nothing for a past moment, whatever the states say", () => {
    const list = now([told("calling", ["hall"], ["climate.hall"])], HOUSE, "en", true);
    expect(list.filter((item) => item.waterNow)).toEqual([]);
    // The settings' words are not the moment's: they stay.
    expect(byId(list, "hall").setting).toContain("its own curve");
  });

  it("marks nothing where Control state says nothing: an older plugin, no entity, an entity unavailable", () => {
    expect(now([]).filter((item) => item.waterNow)).toEqual([]);
    expect(now([entity("sensor.control_state", "heating", {})]).filter((item) => item.waterNow)).toEqual([]);
    expect(now([entity("sensor.control_state", "unavailable", {})]).filter((item) => item.waterNow)).toEqual([]);
    expect(circuitsNow({ ...inputs([]), states: {} }).filter((item) => item.waterNow)).toEqual([]);
  });

  it("marks nothing for a source of the wrong type, a missing part or a contradiction", () => {
    const wrongs: Record<string, unknown>[] = [
      { water_basis: "calling", water_groups: "hall", water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: ["hall", 7], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: [], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "nobody", water_groups: ["hall"], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "held", water_groups: ["hall"], water_rooms: "climate.hall", water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: ["hall"], water_rooms: [], water_unknown_rooms: null },
      { water_basis: "yes", water_groups: ["hall"], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: 1, water_groups: ["hall"], water_rooms: [], water_unknown_rooms: [] },
      { water_groups: ["hall"], water_rooms: [], water_unknown_rooms: [] },
      { water_basis: "calling", water_groups: ["hall"] },
    ];
    for (const attributes of wrongs) {
      const list = now([entity("sensor.control_state", "heating", attributes)]);
      expect(list.filter((item) => item.waterNow), JSON.stringify(attributes)).toEqual([]);
      expect(list).toHaveLength(HOUSE.length); // the rest stands
    }
  });

  it("marks nothing for a group that is no circuit of the house, or one named twice that is", () => {
    expect(now([told("calling", ["ghost"], ["climate.ghost"])]).filter((item) => item.waterNow)).toEqual([]);
    const twice = now([told("calling", ["hall", "hall"], ["climate.hall"])]);
    expect(twice.filter((item) => item.waterNow).map((item) => item.id)).toEqual(["hall"]);
  });
});

// -------------------------------------------------------------------------- Boiler now (widget)

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** The dashboard's Boiler now widget for this installation, Control state as given. */
async function widget(circuits: CircuitInfo[], control: HassEntity[], language = "en", narrow = false) {
  const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  host.hass.setLanguage(language);
  const shown = { ...installation(circuits), entities: { control_state: "sensor.control_state", demand_count: "sensor.calling", alarm_x: "binary_sensor.x" } };
  host.hass.setWebSocketHandler((message) => {
    if (message.type === "vtherm_smart_boiler/installation") return shown;
    if (message.type === "vtherm_smart_boiler/alarms") {
      return { alarms: [], unknown: [], shortfalls: {}, checks: [] };
    }
    throw { code: "unknown_command", message: String(message.type) };
  });
  host.hass.setState("binary_sensor.flame", "on");
  host.hass.setState("binary_sensor.dhw", "off");
  for (const state of control) host.hass.setState(state.entity_id, state.state, state.attributes);
  const entry = host
    .resolved("global_widget")
    .find((found) => (found.contribution as { component: string }).component === BOILER_NOW_WIDGET_TAG) as PlacedEntry;
  const element = (await host.render(entry, { narrow })) as unknown as DashboardBoilerNow & { updateComplete: Promise<unknown> };
  await settle();
  await element.updateComplete;
  return { element, root: element.shadowRoot as ShadowRoot };
}

const row = (root: ShadowRoot, id: string): Element => {
  const found = root.querySelector(`li.circuit[data-circuit="${id}"]`);
  if (!found) throw new Error(`no row for ${id}`);
  return found;
};
const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();

describe("Boiler now's list of circuits in the dashboard", () => {
  it("tells each circuit's water, and its floor rooms' beside it", async () => {
    const { root } = await widget(HOUSE, []);
    expect(fold(row(root, "hall").querySelector(".setting")?.textContent)).toContain("its own curve");
    expect(fold(row(root, "hall").querySelector(".setting")?.textContent)).not.toMatch(/main curve/i);
    expect(fold(row(root, "rad").querySelector(".setting")?.textContent)).toContain("main curve");
    const floor = row(root, "ground").querySelector("[data-floor-setting]");
    expect(fold(floor?.textContent)).toMatch(/underfloor.*fixed water/);
    expect(row(root, "rad").querySelector("[data-floor-setting]")).toBeNull();
    expect(row(root, "hall").querySelector("[data-floor-setting]")).toBeNull();
  });

  it("marks the circuit set for, in words and by a data mark, the others not", async () => {
    const { root } = await widget(HOUSE, [told("calling", ["hall"], ["climate.hall"])]);
    const mark = row(root, "hall").querySelector(".water-now");
    expect(mark?.getAttribute("data-water-now")).toBe("calling");
    expect(fold(mark?.textContent)).toBe(localize("en", "water_source.set_calling"));
    for (const id of ["rad", "ground", "mixed"]) expect(row(root, id).querySelector(".water-now"), id).toBeNull();
    expect(root.querySelectorAll(".water-now")).toHaveLength(1);
  });

  it("tells a held water in other words than a set one", async () => {
    const held = await widget(HOUSE, [told("held", ["hall"], ["climate.hall"])]);
    const mark = row(held.root, "hall").querySelector(".water-now");
    expect(mark?.getAttribute("data-water-now")).toBe("held");
    expect(fold(mark?.textContent)).toBe(localize("en", "water_source.set_held"));
    expect(fold(mark?.textContent)).not.toBe(localize("en", "water_source.set_calling"));
  });

  it("marks the floor rooms alone, and two circuits at once, in Polish too", async () => {
    const { root } = await widget(HOUSE, [told("calling", ["hall", "ground:floor"], ["climate.hall", "climate.ground_b"])], "pl");
    const floor = row(root, "ground").querySelector(".water-now");
    expect(fold(floor?.textContent)).toBe(localize("pl", "water_source.set_calling_floor"));
    expect(fold(row(root, "hall").querySelector(".water-now")?.textContent)).toBe(localize("pl", "water_source.set_calling"));
    expect(root.querySelectorAll(".water-now")).toHaveLength(2);
    expect(localize("pl", "water_source.set_calling_floor")).not.toBe("water_source.set_calling_floor");
  });

  it("marks nobody for nobody, and nothing for a source it refuses", async () => {
    for (const control of [
      told("nobody", []),
      told("calling", []), // contradiction
      told("calling", ["ghost"]),
      entity("sensor.control_state", "heating", { water_basis: "calling" }),
    ]) {
      const { root } = await widget(HOUSE, [control]);
      expect(root.querySelectorAll(".water-now"), JSON.stringify(control.attributes)).toHaveLength(0);
      expect(root.querySelectorAll("li.circuit")).toHaveLength(HOUSE.length);
    }
  });

  it("looks as before in a house of the main curve alone: no setting line, no mark", async () => {
    const { root } = await widget(PLAIN, []);
    expect(root.querySelectorAll("li.circuit")).toHaveLength(PLAIN.length);
    expect(root.querySelectorAll(".setting")).toHaveLength(0);
    expect(root.querySelectorAll("[data-floor-setting]")).toHaveLength(0);
    expect(root.querySelectorAll(".water-now")).toHaveLength(0);
  });

  it("shows no junk where a number is wrong, and the other circuits stand", async () => {
    const hall = { ...HALL, water_slope: Number.NaN, water_shift: "x" as never };
    const { root } = await widget([RADIATORS, hall, GROUND, MIXED], [told("calling", ["hall"], ["climate.hall"])]);
    const text = fold(root.textContent);
    for (const leak of LEAKS) expect(text).not.toMatch(leak);
    expect(fold(row(root, "rad").querySelector(".setting")?.textContent)).toContain("main curve");
    expect(row(root, "hall").querySelector(".water-now")).not.toBeNull(); // the mark does not depend on the numbers
  });
});

// ------------------------------------------------------------------------------ the drawing

async function drawing(circuits: CircuitInfo[], control: HassEntity[], opts: { language?: string; bare?: boolean; past?: boolean } = {}) {
  const language = opts.language ?? "en";
  const hass = {
    language,
    locale: { language },
    states: states(control),
    callService: () => undefined,
    callWS: async () => undefined,
  } as unknown as HomeAssistant;
  const element = new SmartBoilerSchematic() as SmartBoilerSchematic & { updateComplete: Promise<boolean> };
  element.hass = hass;
  element.installation = installation(circuits);
  if (opts.bare) element.bare = true;
  if (opts.past) element.past = true;
  document.body.append(element);
  await element.updateComplete;
  return element.shadowRoot as ShadowRoot;
}

describe("the installation's drawing marks whose water the boiler gives", () => {
  it("puts the words under the circuit's name in the drawing, calling and held told apart", async () => {
    const calling = await drawing(HOUSE, [told("calling", ["hall"], ["climate.hall"])]);
    const marks = [...calling.querySelectorAll(".text.named .water-now")];
    expect(marks).toHaveLength(1);
    expect(marks[0].getAttribute("data-water-now")).toBe("calling");
    expect(fold(marks[0].textContent)).toBe(localize("en", "water_source.brief_calling"));
    expect(marks[0].closest(".named")?.textContent).toContain("Hall");
    document.body.innerHTML = "";
    const held = await drawing(HOUSE, [told("held", ["hall"], ["climate.hall"])]);
    const heldMark = held.querySelector(".text.named .water-now");
    expect(heldMark?.getAttribute("data-water-now")).toBe("held");
    expect(fold(heldMark?.textContent)).toBe(localize("en", "water_source.brief_held"));
    expect(fold(heldMark?.textContent)).not.toBe(fold(marks[0].textContent));
  });

  it("puts it in the list of circuits beside the drawing, and in the drawing's text alternative", async () => {
    const root = await drawing(HOUSE, [told("calling", ["hall", "ground:floor"], ["climate.hall", "climate.ground_b"])]);
    const listed = [...root.querySelectorAll(".circuits li .water-now")];
    expect(listed.map((e) => e.getAttribute("data-water-now"))).toEqual(["calling", "calling"]);
    expect(listed.map((e) => fold(e.textContent))).toEqual([
      localize("en", "water_source.set_calling"),
      localize("en", "water_source.set_calling_floor"),
    ]);
    expect(root.querySelector(".circuits li.marked")).not.toBeNull();
    const aria = root.querySelector(".drawing")?.getAttribute("aria-label") ?? "";
    expect(aria).toContain(`Hall: ${localize("en", "water_source.set_calling")}`);
    for (const leak of LEAKS) expect(aria).not.toMatch(leak);
  });

  it("leaves the list out in the dashboard's bare drawing but keeps the words in the drawing", async () => {
    const root = await drawing(HOUSE, [told("calling", ["hall"], ["climate.hall"])], { bare: true });
    expect(root.querySelector(".circuits")).toBeNull();
    expect(root.querySelectorAll(".text.named .water-now")).toHaveLength(1);
  });

  it("marks nobody for nobody, a past moment, an older plugin and a refused source", async () => {
    for (const [control, opts] of [
      [[told("nobody", [])], {}],
      [[told("calling", ["hall"], ["climate.hall"])], { past: true }],
      [[], {}],
      [[told("calling", ["hall", "hall", 7], ["climate.hall"])], {}],
      [[told("calling", ["ghost"])], {}],
    ] as const) {
      document.body.innerHTML = "";
      const root = await drawing(HOUSE, [...control], opts);
      expect(root.querySelectorAll(".water-now"), JSON.stringify(control)).toHaveLength(0);
      expect(root.querySelector(".circuits li.marked")).toBeNull();
      // The drawing itself stands: the circuits are named.
      expect(root.textContent).toContain("Hall");
    }
  });

  it("tells it in Polish", async () => {
    const root = await drawing(HOUSE, [told("held", ["hall"], ["climate.hall"])], { language: "pl" });
    expect(fold(root.querySelector(".text.named .water-now")?.textContent)).toBe(localize("pl", "water_source.brief_held"));
    expect(localize("pl", "water_source.brief_held")).not.toBe(localize("en", "water_source.brief_held"));
  });

  it("is drawn exactly as before in a house of the main curve alone", async () => {
    const plain = await drawing(PLAIN, []);
    expect(plain.querySelectorAll(".water-now")).toHaveLength(0);
    expect(plain.querySelector(".circuits li.marked")).toBeNull();
    // The view's labels carry no mark either, and the list's lines no setting.
    const view = schematicView(inputs([], PLAIN));
    expect(view.circuits.every((c) => c.waterNow === undefined)).toBe(true);
    expect(view.labels.every((label) => label.waterNow === undefined)).toBe(true);
  });

  it("does not mark in the drawing what the list does not mark", async () => {
    const control = [told("calling", ["hall"], ["climate.hall"])];
    const view = schematicView(inputs(control));
    const marked = view.circuits.filter((c) => c.waterNow).map((c) => c.id);
    expect(marked).toEqual(["hall"]);
    expect(view.labels.filter((l) => l.waterNow).map((l) => l.text)).toEqual(["Hall"]);
    expect(circuitsNow(inputs(control)).filter((c) => c.waterNow).map((c) => c.id)).toEqual(marked);
  });
});
