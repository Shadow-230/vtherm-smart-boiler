// W32 step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8): one more house for the
// browser tests, the page's sample with water by callers — `?waters=<case>` on the preview
// (frontend/preview/index.html) or on the VTherm Dashboard's harness. The server (server.mjs)
// hands the preview's `installation`, `states` and `hass` to `apply` once the sample is built, so
// the preview itself holds no case of it; with no `waters` in the address nothing here runs.
//
// The house, generic sample data: radiators on the main curve (two rooms); a hall on a curve of
// its own (one room); a ground floor on the main curve whose underfloor room has a fixed water of
// its own (a kitchen radiator and a bathroom floor share the circuit); and a second circuit the
// boiler mixes (through the boiler), on a curve of its own. The cases say whose water the boiler
// gives now (Control state's `water_basis`, `water_groups`, `water_rooms`, `water_unknown_rooms`).
//
// The module is plain, with no effect when imported, so the tests (now.mjs) read the same names
// and cases from it.

/** The circuits' names, [Polish, English], by id. */
export const NAMES = {
  radiators: ["Grzejniki", "Radiators"],
  hall: ["Korytarz", "Hall"],
  ground: ["Parter", "Ground floor"],
  second: ["Drugi obieg", "Second circuit"],
};

/** The rooms' names, by entity (the plugin's own names for them). */
export const ROOMS = {
  "climate.living_room": "Living room",
  "climate.bedroom": "Bedroom",
  "climate.kids_room": "Kids' room",
  "climate.kitchen": "Kitchen",
  "climate.bathroom": "Bathroom",
  "climate.attic": "Attic",
};

/** What the cases say of the water (Control state's attributes); `marks`, for the tests: the
 * circuits the page must mark now, each as `[circuit, "water" | "floor"]`, and with what basis
 * (`basis`). The rooms that call (`calling`) are those whose circuits take heat. */
export const WATER_CASES = {
  // The hall calls: its own curve's water is set for it.
  calling: {
    basis: "calling",
    groups: ["hall"],
    rooms: ["climate.living_room"],
    unknown: [],
    calling: ["climate.living_room"],
    marks: [["hall", "water"]],
  },
  // The call is over; the hall's water is held for it a while longer.
  held: {
    basis: "held",
    groups: ["hall"],
    rooms: ["climate.living_room"],
    unknown: [],
    calling: [],
    marks: [["hall", "water"]],
  },
  // The hall calls while VT gives no data for the bedroom: the mark stays, the status says it.
  silent: {
    basis: "calling",
    groups: ["hall"],
    rooms: ["climate.living_room"],
    unknown: ["climate.bedroom"],
    calling: ["climate.living_room"],
    marks: [["hall", "water"]],
  },
  // The bathroom's floor on the ground floor calls: the water of the floor rooms alone.
  floor: {
    basis: "calling",
    groups: ["ground:floor"],
    rooms: ["climate.bathroom"],
    unknown: [],
    calling: ["climate.bathroom"],
    marks: [["ground", "floor"]],
  },
  // The hall and the ground floor's floor rooms call: two marks at once.
  two: {
    basis: "calling",
    groups: ["hall", "ground:floor"],
    rooms: ["climate.living_room", "climate.bathroom"],
    unknown: [],
    calling: ["climate.living_room", "climate.bathroom"],
    marks: [
      ["hall", "water"],
      ["ground", "floor"],
    ],
  },
  // The main curve's rooms call: every circuit on the main curve with rooms is marked, the ground
  // floor too (its floor room has water of its own, so that is not the main curve's).
  main: {
    basis: "calling",
    groups: ["main"],
    rooms: ["climate.bedroom", "climate.kids_room"],
    unknown: [],
    calling: ["climate.bedroom", "climate.kids_room"],
    marks: [
      ["radiators", "water"],
      ["ground", "water"],
    ],
  },
  // The circuit the boiler mixes: its water is held.
  second: {
    basis: "held",
    groups: ["second"],
    rooms: ["climate.attic"],
    unknown: [],
    calling: [],
    marks: [["second", "water"]],
  },
  // No call sets the water: the boiler waits, nothing is marked.
  nobody: { basis: "nobody", groups: [], rooms: [], unknown: [], calling: [], marks: [] },
};

/** The circuits of the house, by language. */
function circuits(pl) {
  const name = (id) => NAMES[id][pl ? 0 : 1];
  const zone = (entity_id, emitter) => ({ entity_id, emitter });
  return [
    {
      id: "radiators",
      name: name("radiators"),
      control: "unmixed_shared",
      fixed_temperature: null,
      max_flow: null,
      needed: null,
      water_choice: "main_curve",
      supply_sensor: "sensor.flow",
      return_sensor: "sensor.return",
      zones: [zone("climate.bedroom", "radiator"), zone("climate.kids_room", "radiator")],
    },
    {
      id: "hall",
      name: name("hall"),
      control: "unmixed_shared",
      fixed_temperature: null,
      max_flow: 60,
      needed: null,
      water_choice: "own_curve",
      water_slope: 0.8,
      water_shift: 0.5,
      zones: [zone("climate.living_room", "radiator")],
    },
    {
      id: "ground",
      name: name("ground"),
      control: "unmixed_shared",
      fixed_temperature: null,
      max_flow: 45,
      needed: null,
      water_choice: "main_curve",
      floor_choice: "fixed",
      floor_temperature: 33,
      zones: [zone("climate.kitchen", "radiator"), zone("climate.bathroom", "underfloor")],
    },
    {
      id: "second",
      name: name("second"),
      control: "through_boiler",
      fixed_temperature: null,
      max_flow: 45,
      needed: null,
      water_choice: "own_curve",
      water_slope: 0.7,
      water_shift: 0,
      zones: [zone("climate.attic", "radiator")],
    },
  ];
}

/** Puts the house and the case into the preview's sample, in place. `query`: the address's
 * parameters; `lang`: the sample's language. Nothing without a known `waters`; a name that is no
 * case fails loudly, so a mistyped address never shows the plain sample. */
export function apply({ installation, states, query, lang }) {
  const name = query.get("waters");
  if (!name) return;
  const found = WATER_CASES[name];
  if (!found) throw new Error(`waters=${name} is no case of the house with water by callers`);
  installation.circuits = circuits(lang === "pl");
  installation.room_names = { ...installation.room_names, ...ROOMS };
  const control = states["sensor.control_state"];
  control.attributes = {
    ...control.attributes,
    water_basis: found.basis,
    water_groups: found.groups,
    water_rooms: found.rooms,
    water_unknown_rooms: found.unknown,
    unknown_zones: found.unknown,
  };
  const ids = installation.circuits
    .filter((circuit) => circuit.zones.some((zone) => found.calling.includes(zone.entity_id)))
    .map((circuit) => circuit.id);
  states["sensor.calling"] = {
    ...states["sensor.calling"],
    state: String(found.calling.length),
    attributes: { calling_zones: found.calling, calling_circuits: ids },
  };
}
