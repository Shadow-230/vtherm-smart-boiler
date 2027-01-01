// Zone Boiler Demand's data on the Overview, read by the page (the contract of 2027-01-01, "The
// three cases" and "The page"): the entity the plugin names, read from Home Assistant's states into
// a view — "decides", "aside" (it does not decide now) or "unseen" (its answer cannot be read) —,
// with the figures it may show. Display only: a wrong, missing or contradictory entity gives no
// figure of its own and never fails. Every name, id and value here is a stand-in.
import { describe, expect, it } from "vitest";
import type { HassEntity, Installation } from "./types";
import { demandShare, zoneBoilerDemand, type DemandView } from "./zone-boiler-demand";

const DOMAIN = "vtherm_zone_boiler_demand";
const ID = "binary_sensor.demand_heat_call";

function entity(state: unknown, attributes: unknown = {}): HassEntity {
  return { entity_id: ID, state, attributes, last_changed: "", last_updated: "" } as unknown as HassEntity;
}

const BASE = { entry_id: "e", title: "Boiler", circuits: [], signals: {}, weather: null, entities: {}, curve: null, short_burn_min: 10 };

function installation(zone_boiler_demand: unknown): Installation {
  return { ...BASE, boiler: { type: null, dhw: "none", condensing: false }, zone_boiler_demand } as unknown as Installation;
}

const NAMED = installation({ domain: DOMAIN, heat_call: ID });

/** The view of an entity with this state and attributes, under the installation that names it. */
function read(state: unknown, attributes: unknown = {}): DemandView {
  const view = zoneBoilerDemand(NAMED, { [ID]: entity(state, attributes) });
  expect(view).not.toBeNull();
  return view as DemandView;
}

/** What a working Zone Boiler Demand says while it decides. */
const ACTIVE = { control: "active", answer: "heat", reason: "together", asked_w: 500, vt_power_threshold: 400, end_w: 350 };

const FIGURES = ["askedW", "startW", "endW"] as const;

describe("the installation's field", () => {
  it("is null where the plugin names no Zone Boiler Demand: missing, null, or of a wrong shape", () => {
    const states = { [ID]: entity("on", ACTIVE) };
    const wrong: unknown[] = [
      undefined, null, "", "vtherm_zone_boiler_demand", 0, 7, true, false, [], [DOMAIN], [{ domain: DOMAIN }],
      {}, { heat_call: ID }, { domain: "", heat_call: ID }, { domain: null, heat_call: ID },
      { domain: 7, heat_call: ID }, { domain: true, heat_call: ID }, { domain: ["x"], heat_call: ID },
      { domain: { d: 1 }, heat_call: ID },
    ];
    for (const field of wrong) {
      expect(zoneBoilerDemand(installation(field), states), JSON.stringify(field)).toBeNull();
    }
    // A field missing from an older plugin: no key at all.
    const older = { ...BASE, boiler: { type: null, dhw: "none", condensing: false } } as unknown as Installation;
    expect(zoneBoilerDemand(older, states)).toBeNull();
  });

  it("names the domain, whichever of the two integrations it is, and reads the heat call by its entity id", () => {
    for (const domain of [DOMAIN, "vtherm_fine_grained_demand"]) {
      const view = zoneBoilerDemand(installation({ domain, heat_call: ID }), { [ID]: entity("on", ACTIVE) });
      expect(view?.domain).toBe(domain);
      expect(view?.kind).toBe("decides");
    }
  });

  it("is unseen, not absent, where the installation names the integration but no entity, a wrong id or one Home Assistant lacks", () => {
    for (const heat_call of [null, undefined, "", "   ", 7, true, [ID], { id: ID }, "binary_sensor.nowhere"]) {
      const view = zoneBoilerDemand(installation({ domain: DOMAIN, heat_call }), { [ID]: entity("on", ACTIVE) });
      expect(view?.kind, JSON.stringify(heat_call)).toBe("unseen");
      expect(view?.domain).toBe(DOMAIN);
      expect(view?.zones).toEqual([]);
      for (const key of FIGURES) expect(view?.[key], `${JSON.stringify(heat_call)} ${key}`).toBeNull();
    }
    expect(zoneBoilerDemand(NAMED, {})?.kind).toBe("unseen");
  });
});

describe("the three cases, in their order", () => {
  it("is unseen where the state cannot be read: missing, unavailable or anything but on, off and unknown", () => {
    for (const state of [undefined, null, "unavailable", "", " ", "ON", "Off", "true", "1", "heat", "idle", 1, true, {}, []]) {
      const view = read(state, ACTIVE);
      expect(view.kind, JSON.stringify(state)).toBe("unseen");
      expect(view.zones).toEqual([]);
      for (const key of FIGURES) expect(view[key], `${JSON.stringify(state)} ${key}`).toBeNull();
    }
  });

  it("is unseen where control is none of the five codes: missing, null, another word, or of another type", () => {
    for (const control of [undefined, null, "", "Active", "ACTIVE", "on", "off", "idle", "constructor", "__proto__", 1, true, ["active"], { a: 1 }]) {
      for (const state of ["on", "off", "unknown"]) {
        expect(read(state, { ...ACTIVE, control }).kind, `${JSON.stringify(control)} ${state}`).toBe("unseen");
      }
    }
  });

  it("is unseen where control is active and the answer contradicts the state", () => {
    for (const [state, answer] of [["on", "idle"], ["on", "defer"], ["off", "heat"], ["off", "defer"]]) {
      expect(read(state, { ...ACTIVE, answer }).kind, `${state} ${answer}`).toBe("unseen");
    }
  });

  it("contradicts nothing where the answer is missing, or any other value", () => {
    for (const state of ["on", "off"]) {
      for (const answer of [undefined, null, "", "Heat", "maybe", 1, true, ["heat"], {}]) {
        expect(read(state, { ...ACTIVE, answer }).kind, `${state} ${JSON.stringify(answer)}`).toBe("decides");
      }
    }
    // The answer that agrees.
    expect(read("on", { ...ACTIVE, answer: "heat" }).kind).toBe("decides");
    expect(read("off", { ...ACTIVE, answer: "idle" }).kind).toBe("decides");
  });

  it("is aside where control is known and not active, whatever the state and the answer", () => {
    for (const control of ["waiting", "unsupported", "taken", "not_configured"]) {
      for (const state of ["on", "off", "unknown"]) {
        for (const answer of ["heat", "idle", "defer", undefined]) {
          const view = read(state, { ...ACTIVE, control, answer });
          expect(view.kind, `${control} ${state} ${answer}`).toBe("aside");
          expect(view.control, `${control} ${state} ${answer}`).toBe(control);
        }
      }
    }
  });

  it("is aside where control is active and the state is unknown, with any answer", () => {
    for (const answer of ["heat", "idle", "defer", undefined, 7]) {
      const view = read("unknown", { ...ACTIVE, answer });
      expect(view.kind, String(answer)).toBe("aside");
      expect(view.control).toBe("active");
    }
  });

  it("is decides where control is active and the state is on or off: heat, or no heat", () => {
    expect(read("on", ACTIVE)).toMatchObject({ kind: "decides", heat: true, control: "active", domain: DOMAIN });
    expect(read("off", { ...ACTIVE, answer: "idle" })).toMatchObject({ kind: "decides", heat: false, control: "active" });
  });

  it("looks at the state first: an unreadable state is unseen even where control says taken or waiting", () => {
    for (const control of ["waiting", "taken", "unsupported", "not_configured"]) {
      expect(read("unavailable", { ...ACTIVE, control }).kind, control).toBe("unseen");
      expect(read(undefined, { ...ACTIVE, control }).kind, control).toBe("unseen");
    }
  });

  it("is unseen, never an error, where the attributes are missing or are no record", () => {
    for (const attributes of [undefined, null, "active", 7, true, [], ["control"], () => 1]) {
      for (const state of ["on", "off", "unknown", "unavailable"]) {
        const view = zoneBoilerDemand(NAMED, { [ID]: entity(state, attributes) });
        expect(view?.kind, `${state} ${JSON.stringify(attributes)}`).toBe("unseen");
      }
    }
    // An entity with no attributes key at all.
    const bare = { entity_id: ID, state: "on", last_changed: "", last_updated: "" } as unknown as HassEntity;
    expect(zoneBoilerDemand(NAMED, { [ID]: bare })?.kind).toBe("unseen");
  });
});

describe("the figures, only where Zone Boiler Demand decides", () => {
  it("reads the watts asked, the start and the end from a working entity", () => {
    expect(read("on", ACTIVE)).toMatchObject({ askedW: 500, startW: 400, endW: 350, reason: "together" });
    expect(read("off", { ...ACTIVE, answer: "idle", asked_w: 120, vt_power_threshold: 400 })).toMatchObject({
      askedW: 120, startW: 400,
    });
  });

  it("knows a figure only if it is a finite number, not a boolean or a string, and not below 0", () => {
    for (const bad of ["300", "", "abc", "NaN", NaN, Infinity, -Infinity, -1, -0.5, true, false, null, undefined, [], [300], {}, { w: 300 }]) {
      const view = read("off", { ...ACTIVE, answer: "idle", asked_w: bad, vt_power_threshold: bad, end_w: bad });
      expect(view.kind).toBe("decides");
      expect(view.askedW, `asked ${JSON.stringify(bad)}`).toBeNull();
      expect(view.startW, `start ${JSON.stringify(bad)}`).toBeNull();
      const on = read("on", { ...ACTIVE, asked_w: bad, vt_power_threshold: bad, end_w: bad });
      expect(on.endW, `end ${JSON.stringify(bad)}`).toBeNull();
    }
  });

  it("does not let one wrong figure spoil another: each is read on its own", () => {
    const view = read("on", { ...ACTIVE, asked_w: "many", vt_power_threshold: 400, end_w: 350 });
    expect(view).toMatchObject({ askedW: null, startW: 400, endW: 350 });
    const other = read("on", { ...ACTIVE, asked_w: 300, vt_power_threshold: -5, end_w: 100 });
    expect(other).toMatchObject({ askedW: 300, startW: null, endW: 100 });
  });

  it("knows 0 watts asked, but not a start of 0", () => {
    expect(read("off", { ...ACTIVE, answer: "idle", asked_w: 0 }).askedW).toBe(0);
    const zeroStart = read("off", { ...ACTIVE, answer: "idle", asked_w: 100, vt_power_threshold: 0 });
    expect(zeroStart.startW).toBeNull();
    expect(demandShare(zeroStart)).toBeNull();
  });

  it("keeps the end only while the state is on, and only if it is not above the start", () => {
    expect(read("on", { ...ACTIVE, end_w: 400 }).endW).toBe(400); // not above: equal is kept
    expect(read("on", { ...ACTIVE, end_w: 401 }).endW).toBeNull();
    expect(read("on", { ...ACTIVE, end_w: 0 }).endW).toBe(0);
    // Off: an end is nothing (nothing is to end), whatever it holds.
    expect(read("off", { ...ACTIVE, answer: "idle", end_w: 350 }).endW).toBeNull();
    expect(read("off", { ...ACTIVE, answer: "idle", end_w: 9999 }).endW).toBeNull();
    // The start not known: the end above nothing is still kept.
    expect(read("on", { ...ACTIVE, vt_power_threshold: null, end_w: 350 }).endW).toBe(350);
    expect(read("on", { ...ACTIVE, vt_power_threshold: 0, end_w: 350 })).toMatchObject({ startW: null, endW: 350 });
  });

  it("keeps the reason only as a non-empty word of a-z and underscores", () => {
    for (const reason of ["below_limit", "together", "not_open", "evaluation_failed", "a"]) {
      expect(read("on", { ...ACTIVE, reason }).reason, reason).toBe(reason);
    }
    for (const reason of [
      "", " ", "Below_limit", "below-limit", "below limit", "below2", "2", "below_limit\n", " below_limit", "below.limit",
      "<b>x</b>", "reasón", null, undefined, 7, true, ["below_limit"], { r: "below_limit" },
    ]) {
      const view = read("on", { ...ACTIVE, reason });
      expect(view.kind).toBe("decides");
      expect(view.reason, JSON.stringify(reason)).toBeNull();
    }
  });

  it("keeps a reason in aside, and no figure", () => {
    const view = read("unknown", { ...ACTIVE, control: "taken", reason: "another_decider", answer: "defer" });
    expect(view).toMatchObject({ kind: "aside", control: "taken", reason: "another_decider", askedW: null, startW: null, endW: null });
    expect(view.zones).toEqual([]);
    expect(read("on", { ...ACTIVE, control: "waiting", reason: "Not A Word" }).reason).toBeNull();
    // The same for an entity that is active but gives no answer now.
    const unknown = read("unknown", ACTIVE);
    expect(unknown).toMatchObject({ kind: "aside", reason: "together", askedW: null, startW: null, endW: null });
  });

  it("shows no figure and no reason where it is unseen", () => {
    const view = read("on", { ...ACTIVE, answer: "idle" });
    expect(view.kind).toBe("unseen");
    for (const key of FIGURES) expect(view[key]).toBeNull();
    expect(view.zones).toEqual([]);
  });

  it("never invents a figure from what it is given, whatever the attributes hold", () => {
    const junk: unknown[] = [undefined, null, "x", "300", -3, NaN, Infinity, true, [], {}, 0, 12.5, 1e9];
    for (const a of junk) {
      for (const b of junk) {
        for (const c of junk) {
          for (const state of ["on", "off", "unknown"]) {
            const view = read(state, { control: "active", answer: a, reason: b, asked_w: c, vt_power_threshold: a, end_w: b, zones_calling: c });
            for (const key of FIGURES) {
              const figure = view[key];
              expect(figure === null || (typeof figure === "number" && Number.isFinite(figure) && figure >= 0), `${key} ${JSON.stringify([a, b, c])}`).toBe(true);
            }
            if (view.kind !== "decides") for (const key of FIGURES) expect(view[key]).toBeNull();
            if (view.startW === null) expect(demandShare(view)).toBeNull();
            expect(Array.isArray(view.zones)).toBe(true);
          }
        }
      }
    }
  });
});

describe("the zones that count", () => {
  const view = (zones_calling: unknown, extra: Record<string, unknown> = {}) =>
    read("off", { ...ACTIVE, answer: "idle", ...extra, zones_calling });

  it("reads each zone's watts for the way percent, its shortfall for the others, with the unit", () => {
    const found = view(
      [
        { zone: "Zone A", way: "percent", asked_w: 120 },
        { zone: "Zone B", way: "temperature", shortfall: 0.3 },
        { zone: "Zone C", way: "not_chosen", shortfall: 1.5 },
      ],
      { temperature_unit: "°C" },
    );
    expect(found.zones).toHaveLength(3);
    expect(found.zones[0]).toMatchObject({ name: "Zone A", watts: 120, short: null });
    expect(found.zones[1]).toMatchObject({ name: "Zone B", watts: null, short: 0.3, unit: "°C" });
    expect(found.zones[2]).toMatchObject({ name: "Zone C", watts: null, short: 1.5, unit: "°C" });
  });

  it("gives a shortfall only with the unit °C or °F, and the unit the entity gives", () => {
    const zone = [{ zone: "Zone B", way: "temperature", shortfall: 0.3 }];
    expect(view(zone, { temperature_unit: "°F" }).zones[0]).toMatchObject({ short: 0.3, unit: "°F" });
    for (const unit of [undefined, null, "", "K", "C", "celsius", "°c", "%", 7, true, ["°C"], { u: "°C" }]) {
      const found = view(zone, { temperature_unit: unit }).zones[0];
      expect(found.short, JSON.stringify(unit)).toBeNull();
      expect(found.watts).toBeNull();
      expect(found.name).toBe("Zone B");
    }
  });

  it("gives a zone's figure only if it is a number that counts: finite, not below 0, no string or boolean", () => {
    for (const bad of ["120", "", NaN, Infinity, -1, true, null, undefined, [], {}]) {
      const found = view(
        [
          { zone: "Zone A", way: "percent", asked_w: bad },
          { zone: "Zone B", way: "temperature", shortfall: bad },
        ],
        { temperature_unit: "°C" },
      ).zones;
      expect(found[0].watts, JSON.stringify(bad)).toBeNull();
      expect(found[1].short, JSON.stringify(bad)).toBeNull();
    }
    const zero = view([{ zone: "Zone A", way: "percent", asked_w: 0 }, { zone: "Zone B", way: "temperature", shortfall: 0 }], {
      temperature_unit: "°C",
    }).zones;
    expect(zero[0].watts).toBe(0);
    expect(zero[1].short).toBe(0);
  });

  it("never gives a percent zone a shortfall, nor another way watts", () => {
    const found = view(
      [
        { zone: "Zone A", way: "percent", asked_w: 120, shortfall: 2 },
        { zone: "Zone B", way: "temperature", asked_w: 90, shortfall: 0.3 },
        { zone: "Zone C", way: "not_chosen", asked_w: 90, shortfall: 0.3 },
      ],
      { temperature_unit: "°C" },
    ).zones;
    expect(found[0]).toMatchObject({ watts: 120, short: null });
    expect(found[1]).toMatchObject({ watts: null, short: 0.3 });
    expect(found[2]).toMatchObject({ watts: null, short: 0.3 });
  });

  it("leaves out an entry that is no record or has no name, and keeps the order of the rest", () => {
    const found = view(
      [
        null, undefined, 7, "Zone X", true, [], ["Zone X"],
        { way: "percent", asked_w: 10 },
        { zone: "", way: "percent", asked_w: 10 },
        { zone: null, way: "percent", asked_w: 10 },
        { zone: 5, way: "percent", asked_w: 10 },
        { zone: ["Zone X"], way: "percent", asked_w: 10 },
        { zone: "Zone B", way: "percent", asked_w: 20 },
        { zone: "Zone A", way: "percent", asked_w: 30 },
      ],
      { temperature_unit: "°C" },
    ).zones;
    expect(found.map((zone) => zone.name)).toEqual(["Zone B", "Zone A"]);
  });

  it("has no zones where the list is missing or is no list", () => {
    for (const list of [undefined, null, "Zone A", 7, true, {}, { zone: "Zone A", way: "percent", asked_w: 1 }, { 0: { zone: "Zone A" } }]) {
      const found = view(list);
      expect(found.kind, JSON.stringify(list)).toBe("decides");
      expect(found.zones, JSON.stringify(list)).toEqual([]);
    }
    expect(view([]).zones).toEqual([]);
  });

  it("has no zones in aside or unseen, though the list is there", () => {
    const list = [{ zone: "Zone A", way: "percent", asked_w: 120 }];
    for (const control of ["waiting", "taken", "unsupported", "not_configured"]) {
      expect(read("off", { ...ACTIVE, control, answer: "idle", zones_calling: list }).zones, control).toEqual([]);
    }
    expect(read("unknown", { ...ACTIVE, zones_calling: list }).zones).toEqual([]);
    expect(read("unavailable", { ...ACTIVE, zones_calling: list }).zones).toEqual([]);
    expect(read("on", { ...ACTIVE, answer: "idle", zones_calling: list }).zones).toEqual([]);
  });

  it("does not fail on a zone whose way is missing or another word", () => {
    const found = view([{ zone: "Zone A" }, { zone: "Zone B", way: "weird", asked_w: 5, shortfall: 1 }, { zone: "Zone C", way: 7 }], {
      temperature_unit: "°C",
    }).zones;
    for (const zone of found) {
      for (const figure of [zone.watts, zone.short]) {
        expect(figure === null || (Number.isFinite(figure) && figure >= 0)).toBe(true);
      }
      expect(typeof zone.name).toBe("string");
    }
  });
});

describe("the share of the start that the zones ask for", () => {
  const share = (state: "on" | "off", asked: unknown, start: unknown) =>
    demandShare(read(state, { ...ACTIVE, answer: state === "on" ? "heat" : "idle", asked_w: asked, vt_power_threshold: start }));

  it("is the watts asked against the start, 0 to 1", () => {
    expect(share("off", 200, 400)).toBeCloseTo(0.5);
    expect(share("off", 0, 400)).toBe(0);
    expect(share("on", 400, 400)).toBe(1);
  });

  it("stays at 1 where the zones ask for more than the start", () => {
    expect(share("on", 900, 400)).toBe(1);
  });

  it("is null where either is not known, and never a NaN or an infinity", () => {
    for (const [asked, start] of [
      [null, 400], [200, null], [null, null], [undefined, 400], [200, undefined], [200, 0], [0, 0], ["200", 400], [200, "400"],
      [NaN, 400], [200, NaN], [Infinity, 400], [200, Infinity], [-5, 400], [200, -400], [true, 400], [200, true],
    ]) {
      expect(share("off", asked, start), JSON.stringify([asked, start])).toBeNull();
    }
  });

  it("is null for a view that is aside or unseen, which holds no figure", () => {
    for (const view of [
      read("unknown", ACTIVE),
      read("off", { ...ACTIVE, control: "taken", answer: "idle" }),
      read("on", { ...ACTIVE, answer: "idle" }),
      read("unavailable", ACTIVE),
    ]) {
      expect(demandShare(view), view.kind).toBeNull();
    }
  });
});
