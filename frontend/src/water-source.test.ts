// W32 step 1a (R8, points 1 and 2): whose water the boiler gives, as the page reads it — Control
// state's `water_basis`, `water_groups`, `water_rooms` and `water_unknown_rooms` — and tells it in
// words, in English and Polish, with the negative cases at the boundary (the owner, 2026-12-05/06):
// a missing, wrong or mixed-up attribute reads as not known (null), a name that is not known is
// told as it is given, and nothing fails and nothing reads "undefined", "null" or a bare key.
//
// Written from the plan and the contract, not from the code. Not fixed by the contract (and so
// assumed here, to be checked against the code): the shape of `WaterSource`
// ({ basis, groups, rooms, unknownRooms }, as `mixingNow` turns `read_back` into `readBack`) and
// that `names` is a record from a circuit's id or a room's entity id to the name shown.
import { describe, expect, it } from "vitest";
import { keysOf, LANGUAGES, localize } from "./localize";
import { waterSource, waterSourceText } from "./water-source";
import type { HassEntity } from "./types";

const control = (attributes: Record<string, unknown>): HassEntity => ({
  entity_id: "sensor.control_state",
  state: "heating",
  attributes,
  last_changed: "",
  last_updated: "",
});

const ATTRIBUTES = {
  water_basis: "calling",
  water_groups: ["floor"],
  water_rooms: ["climate.bath"],
  water_unknown_rooms: [] as unknown[],
};

const NAMES: Record<string, string> = {
  main: "Radiators",
  floor: "Ground floor",
  "climate.living": "Living room",
  "climate.bath": "Bathroom",
  "climate.attic": "Attic",
};

const en = (key: string, values?: Record<string, string>) => localize("en", key, values);
const pl = (key: string, values?: Record<string, string>) => localize("pl", key, values);

// What no text may show, whatever it is given.
const LEAKS = [/undefined/i, /\bnull\b/i, /NaN/, /\[object/, /water_source\./, /\{\w+\}/];

function expectClean(text: string): void {
  expect(typeof text).toBe("string");
  expect(text.trim()).not.toBe("");
  for (const leak of LEAKS) expect(text).not.toMatch(leak);
}

/** A source the page read, or null — the other result a wrong input may give. */
function expectNullOrSafe(value: ReturnType<typeof waterSource>): void {
  if (value === null) return;
  expect(["calling", "held", "nobody"]).toContain(value.basis);
  for (const list of [value.groups, value.rooms, value.unknownRooms]) {
    expect(Array.isArray(list)).toBe(true);
    for (const item of list) expect(typeof item).toBe("string");
  }
}

describe("what Control state says of whose water the boiler gives", () => {
  it("reads the basis, the groups, the rooms and the rooms of which nothing is known", () => {
    expect(waterSource(control(ATTRIBUTES))).toEqual({
      basis: "calling",
      groups: ["floor"],
      rooms: ["climate.bath"],
      unknownRooms: [],
    });
    expect(
      waterSource(
        control({
          water_basis: "held",
          water_groups: ["main", "floor"],
          water_rooms: ["climate.living", "climate.bath"],
          water_unknown_rooms: ["climate.attic"],
        }),
      ),
    ).toEqual({
      basis: "held",
      groups: ["main", "floor"],
      rooms: ["climate.living", "climate.bath"],
      unknownRooms: ["climate.attic"],
    });
  });

  it("reads nobody as a source with no group and no room", () => {
    expect(
      waterSource(control({ water_basis: "nobody", water_groups: [], water_rooms: [], water_unknown_rooms: [] })),
    ).toEqual({ basis: "nobody", groups: [], rooms: [], unknownRooms: [] });
  });

  it("reads a room of which nothing is known beside a group that calls", () => {
    const source = waterSource(
      control({ ...ATTRIBUTES, water_groups: ["main"], water_rooms: [], water_unknown_rooms: ["climate.living"] }),
    );
    expect(source).toEqual({ basis: "calling", groups: ["main"], rooms: [], unknownRooms: ["climate.living"] });
  });

  it("reads none where Control state says nothing: no entity, no attributes, none of the four", () => {
    expect(waterSource(undefined)).toBeNull();
    expect(waterSource(control({}))).toBeNull();
    expect(waterSource(control({ mixing_circuits: [] }))).toBeNull();
  });

  it("does not change what it was given", () => {
    const attributes = structuredClone(ATTRIBUTES);
    const entity = control(attributes);
    waterSource(entity);
    expect(entity.attributes).toEqual(ATTRIBUTES);
  });

  it("takes an unknown, empty or mistyped basis as not known", () => {
    for (const basis of ["dancing", "", "CALLING", "Calling ", "hold", null, 3, true, {}, ["calling"]]) {
      expect(waterSource(control({ ...ATTRIBUTES, water_basis: basis }))).toBeNull();
    }
  });

  it("takes a missing basis as not known, whatever else is told", () => {
    const { water_basis: _basis, ...rest } = ATTRIBUTES;
    expect(waterSource(control(rest))).toBeNull();
  });

  it("takes a list that is no list as not known", () => {
    for (const key of ["water_groups", "water_rooms", "water_unknown_rooms"] as const) {
      for (const wrong of ["floor", 7, null, true, { floor: 1 }]) {
        expect(waterSource(control({ ...ATTRIBUTES, [key]: wrong }))).toBeNull();
      }
    }
  });

  it("takes a list that is missing as not known or as an empty one, never as a failure", () => {
    for (const key of ["water_groups", "water_rooms", "water_unknown_rooms"] as const) {
      const attributes: Record<string, unknown> = { ...ATTRIBUTES };
      delete attributes[key];
      expectNullOrSafe(waterSource(control(attributes)));
    }
  });

  it("takes a list with something that is no text as not known, or leaves it out", () => {
    for (const key of ["water_groups", "water_rooms", "water_unknown_rooms"] as const) {
      for (const list of [[1, 2], [null], [{}], [["floor"]], ["floor", 3], [true], [undefined], ["floor", null, "main"]]) {
        const found = waterSource(control({ ...ATTRIBUTES, [key]: list }));
        expectNullOrSafe(found);
      }
    }
  });

  it("does not take the text of a list for its items, nor an empty name for a group", () => {
    expect(waterSource(control({ ...ATTRIBUTES, water_groups: "floor,main" }))).toBeNull();
    expectNullOrSafe(waterSource(control({ ...ATTRIBUTES, water_groups: [""] })));
  });

  it("takes a basis that contradicts the lists as it is told, or as not known, never as a failure", () => {
    // nobody with a group named, calling with none: a mixed-up answer of an older or newer plugin
    expectNullOrSafe(waterSource(control({ ...ATTRIBUTES, water_basis: "nobody" })));
    expectNullOrSafe(waterSource(control({ ...ATTRIBUTES, water_groups: [], water_rooms: [] })));
    // the same room called, held and unknown at once
    expectNullOrSafe(
      waterSource(control({ ...ATTRIBUTES, water_rooms: ["climate.bath"], water_unknown_rooms: ["climate.bath"] })),
    );
    // a circuit named twice
    expectNullOrSafe(waterSource(control({ ...ATTRIBUTES, water_groups: ["floor", "floor"] })));
  });

  it("is not thrown by attributes that are no record", () => {
    for (const attributes of [null, undefined, "calling", 3, []]) {
      const entity = { ...control({}), attributes } as unknown as HassEntity;
      expect(() => waterSource(entity)).not.toThrow();
      expect(waterSource(entity)).toBeNull();
    }
  });
});

describe("whose water the boiler gives, in words", () => {
  const calling = (extra: Partial<Record<string, unknown>> = {}) =>
    waterSource(control({ ...ATTRIBUTES, ...extra }));

  it("says, in English and Polish, who calls, with the names the user gave", () => {
    const source = calling({ water_groups: ["floor"], water_rooms: ["climate.bath"] });
    expect(source).not.toBeNull();
    for (const t of [en, pl]) {
      const text = waterSourceText(t, source!, NAMES);
      expectClean(text);
      expect(text).toContain("Bathroom");
      expect(text).toContain("Ground floor");
    }
    expect(waterSourceText(pl, source!, NAMES)).not.toBe(waterSourceText(en, source!, NAMES));
  });

  it("names every room that calls, and every group whose need is the same", () => {
    const source = calling({
      water_groups: ["main", "floor"],
      water_rooms: ["climate.living", "climate.bath"],
    });
    for (const t of [en, pl]) {
      const text = waterSourceText(t, source!, NAMES);
      expectClean(text);
      for (const name of ["Living room", "Bathroom", "Ground floor"]) expect(text).toContain(name);
    }
  });

  it("says a hold after a call differently from a call, in both languages", () => {
    const held = calling({ water_basis: "held" });
    for (const t of [en, pl]) {
      const callingText = waterSourceText(t, calling()!, NAMES);
      const heldText = waterSourceText(t, held!, NAMES);
      expectClean(heldText);
      expect(heldText).not.toBe(callingText);
      expect(heldText).toContain("Bathroom"); // the room that called last is named
    }
  });

  it("says that nobody holds the water, with no room and no group named", () => {
    const nobody = waterSource(
      control({ water_basis: "nobody", water_groups: [], water_rooms: [], water_unknown_rooms: [] }),
    );
    for (const t of [en, pl]) {
      const text = waterSourceText(t, nobody!, NAMES);
      expectClean(text);
      for (const name of Object.values(NAMES)) expect(text).not.toContain(name);
      expect(text).not.toBe(waterSourceText(t, calling()!, NAMES));
    }
    expect(waterSourceText(pl, nobody!, NAMES)).not.toBe(waterSourceText(en, nobody!, NAMES));
  });

  it("names a room of which nothing is known as such, beside the one that calls", () => {
    const source = calling({
      water_groups: ["main"],
      water_rooms: [],
      water_unknown_rooms: ["climate.living"],
    });
    for (const t of [en, pl]) {
      const text = waterSourceText(t, source!, NAMES);
      expectClean(text);
      expect(text).toContain("Living room");
      // not the text of the same call with the room known
      const known = calling({ water_groups: ["main"], water_rooms: ["climate.living"], water_unknown_rooms: [] });
      expect(text).not.toBe(waterSourceText(t, known!, NAMES));
    }
  });

  it("names the rooms of which nothing is known also where a group with a mixing valve holds the water", () => {
    const source = calling({ water_unknown_rooms: ["climate.attic"] });
    for (const t of [en, pl]) {
      const text = waterSourceText(t, source!, NAMES);
      expectClean(text);
      expect(text).toContain("Attic");
      expect(text).toContain("Bathroom");
    }
  });

  it("tells a name that is not known as it is given, never as undefined: an unknown circuit, a room gone", () => {
    const source = calling({
      water_groups: ["ghost_circuit"],
      water_rooms: ["climate.ghost"],
      water_unknown_rooms: ["climate.gone"],
    });
    for (const t of [en, pl]) {
      for (const names of [NAMES, {}, { floor: "Ground floor" }]) {
        const text = waterSourceText(t, source!, names);
        expectClean(text);
      }
    }
  });

  it("is told a name that is no text without failing", () => {
    const source = calling();
    const odd = { floor: 3, "climate.bath": null, main: undefined, "climate.living": "" } as unknown as Record<
      string,
      string
    >;
    for (const t of [en, pl]) {
      expect(() => waterSourceText(t, source!, odd)).not.toThrow();
      expectClean(waterSourceText(t, source!, odd));
    }
  });

  it("is given no names at all without failing", () => {
    const source = calling();
    for (const names of [undefined, null, {}]) {
      for (const t of [en, pl]) {
        const text = waterSourceText(t, source!, names as unknown as Record<string, string>);
        expectClean(text);
      }
    }
  });

  it("says every source the page can read, in every language it has, with no key left in it", () => {
    const sources = [
      calling(),
      calling({ water_basis: "held" }),
      calling({ water_groups: ["main"], water_rooms: ["climate.living"] }),
      calling({ water_groups: ["main", "floor"], water_rooms: ["climate.living", "climate.bath"] }),
      calling({ water_groups: ["main"], water_rooms: [], water_unknown_rooms: ["climate.living"] }),
      calling({ water_basis: "held", water_groups: ["main"], water_rooms: ["climate.living"] }),
      waterSource(control({ water_basis: "nobody", water_groups: [], water_rooms: [], water_unknown_rooms: [] })),
    ];
    for (const language of Object.keys(LANGUAGES)) {
      const t = (key: string, values?: Record<string, string>) => localize(language, key, values);
      for (const source of sources) {
        expect(source).not.toBeNull();
        expectClean(waterSourceText(t, source!, NAMES));
      }
    }
  });

  it("tells each source in a text of its own, in English", () => {
    const texts = new Set(
      [
        calling(),
        calling({ water_basis: "held" }),
        waterSource(control({ water_basis: "nobody", water_groups: [], water_rooms: [], water_unknown_rooms: [] })),
      ].map((source) => waterSourceText(en, source!, NAMES)),
    );
    expect(texts.size).toBe(3);
  });
});

describe("the page's texts for the water's source", () => {
  const under = (texts: Parameters<typeof keysOf>[0]) =>
    keysOf(texts)
      .filter((key) => key.startsWith("water_source."))
      .sort();

  it("has them in English and Polish, the same keys, none empty", () => {
    const english = under(LANGUAGES.en);
    expect(english.length).toBeGreaterThan(0);
    expect(under(LANGUAGES.pl)).toEqual(english);
    for (const key of english) {
      expect(en(key).trim()).not.toBe("");
      expect(pl(key).trim()).not.toBe("");
      expect(en(key)).not.toBe(key);
      expect(pl(key)).not.toBe(key);
    }
  });

  it("uses the same placeholders in both languages", () => {
    const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
    for (const key of under(LANGUAGES.en)) {
      expect(placeholders(pl(key))).toEqual(placeholders(en(key)));
    }
  });
});
