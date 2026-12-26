// @vitest-environment happy-dom
// W32 step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8; research contract "Step
// 11", C): the thermostat widget "This room and the boiler" in the VTherm Dashboard tells, where the
// house has any water beyond the main curve's, the room's own water group and what its water is
// (the main curve, a curve of its own, a fixed temperature), whether the boiler's water is now set
// for that group, held for it, or set for another, and that VT gives nothing for the room now. The
// `zone` answer's two new keys, `room_waters` and `water_source`, are optional: absent (an older
// plugin) or of a wrong type, a line is left out and nothing else changes; a house with the main
// curve alone is told exactly as before.
//
// Written from the plan and the contract, not from the code. The line markup is the contract's:
// `[data-line="water" | "boiler_water" | "vt_data"]`; the shapes of `roomWaters` and `roomWaterNow`
// results are read only as far as the contract says (null where the answer does not fit).
import { createFakeHost, type FakeHost } from "@vtherm/dashboard-sdk/testing";
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { describe, expect, it } from "vitest";
import { RoomWidget, roomWaterNow, roomWaters, type ZoneAnswer } from "./dashboard-room";
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ROOM_WIDGET_ID } from "./dashboard/room";
import { PLUGIN_ID } from "./dashboard/tags";
import { LANGUAGES, keysOf, localize } from "./localize";

const RAD = { id: "rad", name: "Radiators", control: "unmixed_shared" as const, critical: true };
const HALL = { id: "hall", name: "Hall", control: "unmixed_shared" as const, critical: false };
const GROUND = { id: "ground", name: "Ground", control: "unmixed_shared" as const, critical: false };

const SOURCE = (basis: string, groups: string[], rooms: string[] = [], unknown: string[] = []) => ({
  water_basis: basis, water_groups: groups, water_rooms: rooms, water_unknown_rooms: unknown,
});

const ROOM: ZoneAnswer = {
  role: "room",
  entity_id: "climate.living",
  calling: true,
  circuits: [RAD],
  critical: true,
  deficit: 1.0,
  window: "closed",
  on_purpose: false,
  children: [],
};
const MAIN = { group: "main", choice: "main_curve", own_setpoint: false };
const OWN = { group: "hall", choice: "own_curve", own_setpoint: false };
const FLOOR = { group: "ground:floor", choice: "fixed", own_setpoint: false };

/** A room on the radiators, the main curve's; the boiler's water set by its call. */
const ON_MAIN: ZoneAnswer = { ...ROOM, room_waters: [MAIN], water_source: SOURCE("calling", ["main"], ["climate.living"]) };
/** A room on a circuit with a curve of its own. */
const ON_OWN: ZoneAnswer = {
  ...ROOM, entity_id: "climate.hall", circuits: [HALL],
  room_waters: [OWN], water_source: SOURCE("calling", ["hall"], ["climate.hall"]),
};
/** A floor room on a circuit whose floor rooms have water of their own. */
const ON_FLOOR: ZoneAnswer = {
  ...ROOM, entity_id: "climate.ground_b", circuits: [GROUND],
  room_waters: [FLOOR], water_source: SOURCE("calling", ["ground:floor"], ["climate.ground_b"]),
};
/** A room on two circuits: the radiators' and the hall's. */
const ON_TWO: ZoneAnswer = {
  ...ROOM, entity_id: "climate.both", circuits: [RAD, HALL],
  room_waters: [MAIN, OWN], water_source: SOURCE("calling", ["hall"], ["climate.both"]),
};

// --------------------------------------------------------------------------- the pure reading

describe("the waters a room is of (roomWaters)", () => {
  it("reads nothing where the answer has none: an older plugin, an empty list", () => {
    expect(roomWaters(ROOM)).toBeNull();
    expect(roomWaters({ ...ROOM, room_waters: [] })).toBeNull();
    expect(roomWaters({ ...ROOM, room_waters: undefined })).toBeNull();
    expect(roomWaters({ ...ROOM, room_waters: null })).toBeNull();
  });

  it("reads a room on the main curve, on a curve of its own, a floor room and a room on two circuits", () => {
    expect(roomWaters(ON_MAIN)?.map((w) => [w.group, w.choice])).toEqual([["main", "main_curve"]]);
    expect(roomWaters(ON_OWN)?.map((w) => [w.group, w.choice])).toEqual([["hall", "own_curve"]]);
    expect(roomWaters(ON_FLOOR)?.map((w) => [w.group, w.choice])).toEqual([["ground:floor", "fixed"]]);
    expect(roomWaters(ON_TWO)?.map((w) => w.group)).toEqual(["main", "hall"]);
  });

  it("does not change what it was given", () => {
    const before = JSON.stringify(ON_TWO);
    roomWaters(ON_TWO);
    roomWaterNow(ON_TWO, roomWaters(ON_TWO));
    expect(JSON.stringify(ON_TWO)).toBe(before);
  });

  it("reads nothing for a list of the wrong type or with a part of the wrong type", () => {
    const wrong: unknown[] = [
      "main", 7, true, {}, { group: "main" }, Number.NaN,
      [null], [7], ["main"], [[]], [{}],
      [{ group: "main" }],
      [{ group: "main", choice: "main_curve" }], // own_setpoint missing
      [{ group: "main", choice: "main_curve", own_setpoint: "no" }],
      [{ group: "main", choice: "main_curve", own_setpoint: 0 }],
      [{ group: "main", choice: "main_curve", own_setpoint: Number.NaN }],
      [{ group: 5, choice: "main_curve", own_setpoint: false }],
      [{ group: null, choice: "main_curve", own_setpoint: false }],
      [{ group: "", choice: "main_curve", own_setpoint: false }],
      [{ group: "main", choice: "lukewarm", own_setpoint: false }],
      [{ group: "main", choice: "MAIN_CURVE", own_setpoint: false }],
      [{ group: "main", choice: 3, own_setpoint: false }],
      [{ group: "main", choice: null, own_setpoint: false }],
    ];
    for (const room_waters of wrong) {
      expect(() => roomWaters({ ...ROOM, room_waters }), JSON.stringify(room_waters)).not.toThrow();
      expect(roomWaters({ ...ROOM, room_waters }), JSON.stringify(room_waters)).toBeNull();
    }
  });

  it("reads nothing for a mixed-up list: a group twice, the main curve with water of its own, a floor on the main curve", () => {
    const wrong: unknown[] = [
      [MAIN, MAIN],
      [OWN, { ...OWN, choice: "fixed" }],
      [{ ...MAIN, choice: "own_curve" }], // the main group is the main curve
      [{ ...MAIN, choice: "fixed" }],
      [{ ...MAIN, own_setpoint: true }], // the main curve is never given apart
      [{ group: "ground:floor", choice: "main_curve", own_setpoint: false }], // those rooms are the main curve's
    ];
    for (const room_waters of wrong) {
      expect(roomWaters({ ...ON_TWO, circuits: [RAD, HALL, GROUND], room_waters }), JSON.stringify(room_waters)).toBeNull();
    }
  });

  it("reads nothing for a group that is none of the room's circuits", () => {
    expect(roomWaters({ ...ROOM, room_waters: [{ group: "ghost", choice: "own_curve", own_setpoint: false }] })).toBeNull();
    // The hall's group on a room that is on the radiators only.
    expect(roomWaters({ ...ROOM, room_waters: [OWN] })).toBeNull();
    expect(roomWaters({ ...ROOM, room_waters: [FLOOR] })).toBeNull();
    // A room on no circuit at all.
    expect(roomWaters({ ...ROOM, circuits: [], room_waters: [OWN] })).toBeNull();
  });
});

describe("the boiler's water as the room is told it (roomWaterNow)", () => {
  const now = (zone: ZoneAnswer) => roomWaterNow(zone, roomWaters(zone));

  it("tells set for the room's water where a call sets it, held where it is held", () => {
    expect(now(ON_MAIN).boiler).toBe("calling");
    expect(now({ ...ON_MAIN, water_source: SOURCE("held", ["main"], ["climate.living"]) }).boiler).toBe("held");
    expect(now(ON_OWN).boiler).toBe("calling");
    expect(now(ON_FLOOR).boiler).toBe("calling");
  });

  it("tells set for another where the source names other groups only", () => {
    const other = { ...ON_MAIN, water_source: SOURCE("calling", ["hall"], ["climate.hall"]) };
    expect(now(other).boiler).toBe("other");
    expect(now({ ...other, water_source: SOURCE("held", ["hall"]) }).boiler).toBe("other");
  });

  it("tells nobody's where nobody sets it", () => {
    expect(now({ ...ON_MAIN, water_source: SOURCE("nobody", []) }).boiler).toBe("nobody");
  });

  it("tells a room on two circuits set for it where either of its waters is named", () => {
    expect(now(ON_TWO).boiler).toBe("calling"); // the hall's, named
    expect(now({ ...ON_TWO, water_source: SOURCE("held", ["main"]) }).boiler).toBe("held");
    expect(now({ ...ON_TWO, water_source: SOURCE("calling", ["ground"]) }).boiler).toBe("other");
  });

  it("never tells the boiler's water for a room whose water is a value given the boiler apart", () => {
    const apart: ZoneAnswer = {
      ...ON_OWN, room_waters: [{ ...OWN, own_setpoint: true }],
      water_source: SOURCE("calling", ["main"], ["climate.living"]),
    };
    expect(["calling", "held"]).not.toContain(now(apart).boiler);
    // The water of that circuit is not the boiler's, whatever the source names.
    expect(["calling", "held"]).not.toContain(now({ ...apart, water_source: SOURCE("calling", ["hall"]) }).boiler);
  });

  it("tells the room has no data from VT only where the plugin says so and knows no call of it", () => {
    const silent = { ...ON_MAIN, calling: null, water_source: SOURCE("calling", ["hall"], ["climate.hall"], ["climate.living"]) };
    expect(now(silent).noData).toBe(true);
    expect(now({ ...silent, water_source: SOURCE("calling", ["hall"], [], ["climate.other"]) }).noData).toBe(false);
    // The plugin knows its call: the two contradict, so nothing is claimed.
    expect(now({ ...silent, calling: true }).noData).toBe(false);
    expect(now({ ...silent, calling: false }).noData).toBe(false);
    // A thermostat with no entity.
    expect(now({ ...silent, entity_id: null }).noData).toBe(false);
  });

  it("tells nothing where the source is absent, of the wrong type, or contradicts itself", () => {
    const wrong: unknown[] = [
      undefined, null, "calling", 7, true, [], [SOURCE("calling", ["main"])], {},
      { water_basis: "calling" },
      SOURCE("dancing", ["main"]),
      SOURCE("calling", []), // calls, names nobody
      SOURCE("nobody", ["main"]), // nobody, yet a group
      { ...SOURCE("calling", ["main"]), water_groups: "main" },
      { ...SOURCE("calling", ["main"]), water_groups: ["main", 3] },
      { ...SOURCE("calling", ["main"]), water_rooms: null },
      { ...SOURCE("calling", ["main"]), water_unknown_rooms: "climate.living" },
      { ...SOURCE("calling", ["main"]), water_basis: 1 },
    ];
    for (const water_source of wrong) {
      const zone = { ...ON_MAIN, water_source };
      expect(() => now(zone), JSON.stringify(water_source)).not.toThrow();
      expect(now(zone), JSON.stringify(water_source)).toEqual({ boiler: null, noData: false });
    }
  });

  it("tells no boiler's water where the room's own water is not known, whatever the source says", () => {
    const zone = { ...ON_MAIN, room_waters: "main" };
    expect(now(zone).boiler).toBeNull();
    expect(now({ ...ON_MAIN, room_waters: undefined }).boiler).toBeNull();
  });
});

// --------------------------------------------------------------------------- the widget

let next = 0;
/** A thermostat's config entry of its own for each test: the widget keeps its last answer by
 * thermostat. */
const thermostat = (): string => `vt-entry-water-${(next += 1)}`;

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

function registered(): FakeHost {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  return host;
}

/** The widget on a thermostat's overview, the plugin answering with `answer`. */
async function shown(answer: unknown, language = "en") {
  const host = registered();
  host.hass.setLanguage(language);
  host.hass.setWebSocketHandler(() => answer);
  const entry = host.resolved("thermostat_widget").find((found) => found.id === ROOM_WIDGET_ID) as PlacedEntry;
  const element = (await host.render<"thermostat_widget">(entry, { thermostatId: thermostat() })) as RoomWidget;
  await settle();
  await element.updateComplete;
  return element.shadowRoot as ShadowRoot;
}

const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const line = (root: ShadowRoot, name: string) => root.querySelector(`[data-line="${name}"]`);
const value = (root: ShadowRoot, name: string) => fold(line(root, name)?.querySelector("dd")?.textContent);
const label = (root: ShadowRoot, name: string) => fold(line(root, name)?.querySelector("dt")?.textContent);
const waterLines = (root: ShadowRoot) => root.querySelectorAll("[data-line]");

/** Each line of the room as label → value. */
function lines(root: ShadowRoot): Record<string, string> {
  const found: Record<string, string> = {};
  for (const item of root.querySelectorAll("dl > div")) {
    found[fold(item.querySelector("dt")?.textContent)] = fold(item.querySelector("dd")?.textContent);
  }
  return found;
}
const LEAKS = [/undefined/i, /\bnull\b/i, /NaN/, /\[object/, /\{\w+\}/, /dashboard\.widget\.room\./, /\b(main_curve|own_curve|boiler_water_\w+)\b/];

/** What the card said before W32, for the room above. */
const BEFORE = {
  "Calls for heat now": "Yes",
  "Counted by VT's central boiler": "Yes",
  Circuit: "Radiators",
  "Needs heat most in its circuit": "Yes",
  "Below its setpoint by": "1.0 °C",
  Window: "Closed",
};

describe("the room card's water lines", () => {
  it("tells a room on the main curve its water and whose water the boiler gives", async () => {
    const root = await shown(ON_MAIN);
    expect(label(root, "water")).toBe("Water for this room");
    expect(value(root, "water")).toBe("The main curve");
    expect(label(root, "boiler_water")).toBe("The boiler's water now");
    expect(value(root, "boiler_water")).toBe("Set for the rooms with this water");
    expect(line(root, "vt_data")).toBeNull();
    // The rest of the card stands, in its place.
    expect(lines(root)).toMatchObject(BEFORE);
  });

  it("tells a room on a circuit with a curve of its own, not the main curve", async () => {
    const root = await shown(ON_OWN);
    expect(value(root, "water")).toBe("A curve of its own");
    expect(value(root, "water")).not.toMatch(/main/i);
  });

  it("tells a fixed temperature, and a floor room's underfloor water as the floor's", async () => {
    const fixed = await shown({ ...ON_OWN, room_waters: [{ ...OWN, choice: "fixed" }] });
    expect(value(fixed, "water")).toBe("A fixed temperature");
    const floor = await shown(ON_FLOOR);
    expect(value(floor, "water")).toBe("Underfloor: a fixed temperature");
    const curved = await shown({ ...ON_FLOOR, room_waters: [{ ...FLOOR, choice: "own_curve" }] });
    expect(value(curved, "water")).toBe("Underfloor: a curve of its own");
  });

  it("tells a room on two circuits each water, by its circuit", async () => {
    const root = await shown(ON_TWO);
    const parts = [...(line(root, "water")?.querySelectorAll("dd .part") ?? [])].map((p) => fold(p.textContent));
    expect(parts).toEqual(["Radiators: The main curve", "Hall: A curve of its own"]);
  });

  it("tells held, set for another and nobody's in different words", async () => {
    const said = async (water_source: unknown) => value(await shown({ ...ON_MAIN, water_source }), "boiler_water");
    const calling = await said(SOURCE("calling", ["main"]));
    const held = await said(SOURCE("held", ["main"]));
    const other = await said(SOURCE("calling", ["hall"]));
    const nobody = await said(SOURCE("nobody", []));
    expect(new Set([calling, held, other, nobody]).size).toBe(4);
    expect(held).toMatch(/held/i);
    expect(nobody).toMatch(/waits/i);
    expect(other).toMatch(/others/i);
  });

  it("says that VT gives nothing for the room now", async () => {
    const root = await shown({
      ...ON_MAIN, calling: null,
      water_source: SOURCE("calling", ["hall"], ["climate.hall"], ["climate.living"]),
    });
    expect(label(root, "vt_data")).toBe("Data from VT");
    expect(value(root, "vt_data")).toBe("None now");
    // The call is not known: the card says so as it did before (a dash), beside it.
    expect(lines(root)["Calls for heat now"]).not.toBe("Yes");
  });

  it("tells it in Polish, in other words than English", async () => {
    const pl = await shown(ON_TWO, "pl");
    const en = await shown(ON_TWO, "en");
    expect(label(pl, "water")).toBe("Woda dla tego pokoju");
    expect(value(pl, "water")).toContain("Krzywa główna");
    expect(value(pl, "water")).toContain("Własna krzywa");
    expect(value(pl, "boiler_water")).not.toBe(value(en, "boiler_water"));
    const silent = await shown({ ...ON_MAIN, calling: null, water_source: SOURCE("calling", ["main"], [], ["climate.living"]) }, "pl");
    expect(value(silent, "vt_data")).toBe("Teraz brak");
  });

  it("leaves a line out for a room on no circuit (the plugin sends the keys, an empty list and no source)", async () => {
    const root = await shown({ ...ROOM, circuits: [], critical: null, room_waters: [], water_source: null });
    expect(waterLines(root)).toHaveLength(0);
    expect(fold(root.textContent)).not.toMatch(/undefined|null|NaN/);
  });

  it("is as before for a house of the main curve alone: no key, no line, the lines as they were", async () => {
    const root = await shown(ROOM);
    expect(waterLines(root)).toHaveLength(0);
    expect(lines(root)).toEqual(BEFORE);
    // The two keys sent with nothing in them are no more than the keys absent.
    const empty = await shown({ ...ROOM, room_waters: [], water_source: null });
    expect(lines(empty)).toEqual(BEFORE);
    expect(waterLines(empty)).toHaveLength(0);
  });

  it("leaves a line out where its field is of the wrong type, and the rest of the card stands", async () => {
    const wrongWaters: unknown[] = ["main", 7, {}, [null], [{ group: "main" }], [{ group: "main", choice: "lukewarm", own_setpoint: false }],
      [MAIN, MAIN], [{ ...MAIN, choice: "fixed" }], [{ group: "ghost", choice: "fixed", own_setpoint: false }], [{ ...MAIN, own_setpoint: "no" }]];
    for (const room_waters of wrongWaters) {
      const root = await shown({ ...ON_MAIN, room_waters });
      expect(line(root, "water"), JSON.stringify(room_waters)).toBeNull();
      // Without the room's water the boiler's cannot be told for it.
      expect(line(root, "boiler_water"), JSON.stringify(room_waters)).toBeNull();
      expect(lines(root)).toMatchObject(BEFORE);
      for (const leak of LEAKS) expect(fold(root.textContent), JSON.stringify(room_waters)).not.toMatch(leak);
    }
    const wrongSource: unknown[] = ["calling", 7, [], null, {}, SOURCE("dancing", ["main"]), SOURCE("calling", []),
      SOURCE("nobody", ["main"]), { ...SOURCE("calling", ["main"]), water_groups: "main" }];
    for (const water_source of wrongSource) {
      const root = await shown({ ...ON_MAIN, water_source });
      expect(value(root, "water"), JSON.stringify(water_source)).toBe("The main curve"); // the water is still told
      expect(line(root, "boiler_water"), JSON.stringify(water_source)).toBeNull();
      expect(line(root, "vt_data"), JSON.stringify(water_source)).toBeNull();
      expect(lines(root)).toMatchObject(BEFORE);
    }
  });

  it("says nothing of water for a thermostat that is no room, whatever the answer holds", async () => {
    for (const role of ["outside", "parent", "unknown"] as const) {
      const root = await shown({
        ...ON_MAIN, role, circuits: [], children: role === "parent" ? ["Living room"] : [], on_purpose: role === "outside",
      });
      expect(waterLines(root), role).toHaveLength(0);
    }
    const purpose = await shown({ ...ON_MAIN, role: "outside", on_purpose: true });
    expect(waterLines(purpose)).toHaveLength(0);
  });

  it("does not crash or show junk with every new field mixed up at once", async () => {
    const root = await shown({
      ...ON_TWO, room_waters: [MAIN, { ...MAIN, choice: "fixed" }, null, 3], water_source: { water_basis: ["calling"], water_groups: {} },
    });
    expect(waterLines(root)).toHaveLength(0);
    expect(lines(root)).toHaveProperty("Circuit");
  });
});

describe("the room card's texts", () => {
  const KEYS = [
    "water", "water_main_curve", "water_own_curve", "water_fixed", "floor_own_curve", "floor_fixed",
    "boiler_water", "boiler_water_calling", "boiler_water_held", "boiler_water_other", "boiler_water_nobody",
    "boiler_water_apart", "vt_data", "vt_data_none",
  ].map((key) => `dashboard.widget.room.${key}`);

  it("has every key the card uses in English and Polish, each in its own words", () => {
    for (const key of KEYS) {
      const english = localize("en", key);
      const polish = localize("pl", key);
      expect(english, key).not.toBe(key);
      expect(polish, key).not.toBe(key);
      expect(polish, key).not.toBe(english);
    }
    expect(keysOf(LANGUAGES.pl).sort()).toEqual(keysOf(LANGUAGES.en).sort());
  });
});
