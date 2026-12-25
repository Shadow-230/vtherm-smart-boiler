// W32, step 10 (docs/en/development/plans/plan-w32-water-by-callers.md, R6.3): the circuit the boiler
// mixes itself, as the page reads it from Control state's `second_circuit` and says it — with the
// negative cases at the boundary: a wrong, missing or mixed-up value reads as not known, never as
// a figure, and nothing fails. Written from the plan and the interface sheet.
import { afterEach, describe, expect, it } from "vitest";
import { localize } from "./localize";
import type { LiveInputs } from "./live";
import { schematicView } from "./schematic";
import { SECOND_PHASES, secondCircuitNow, secondDetail, type SecondCircuitNow } from "./second-circuit";
import type { CircuitInfo, HassEntity, Installation } from "./types";
import { followUnit } from "./units";

const ITEM = { circuit: "floor", phase: "heating", target: 32.5, read_back: 32.5, fault: null };

const control = (second: unknown): HassEntity => ({
  entity_id: "sensor.control_state",
  state: "heating",
  attributes: second === undefined ? {} : { second_circuit: second },
  last_changed: "",
  last_updated: "",
});

const en = (key: string, values?: Record<string, string>) => localize("en", key, values);
const pl = (key: string, values?: Record<string, string>) => localize("pl", key, values);

const now = (extra: Partial<SecondCircuitNow> = {}): SecondCircuitNow => ({
  circuit: "floor",
  phase: "heating",
  target: 32.5,
  readBack: 32.5,
  lost: false,
  ...extra,
});

afterEach(() => followUnit(undefined));

describe("what Control state says of the circuit the boiler mixes", () => {
  it("reads its circuit, phase, water, read-back and whether it was given back", () => {
    expect(secondCircuitNow(control(ITEM))).toEqual(now());
    expect(secondCircuitNow(control({ ...ITEM, phase: "given_back", target: null, fault: "not_shown" }))).toEqual(
      now({ phase: "given_back", target: null, lost: true }),
    );
  });

  it("reads its temperatures in Home Assistant's unit", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const read = secondCircuitNow(control({ ...ITEM, target: 95, read_back: 86 }));
    expect(read?.target).toBeCloseTo(35);
    expect(read?.readBack).toBeCloseTo(30);
  });

  it("reads none where Control state does not say: no such circuit, an older plugin, a past moment", () => {
    expect(secondCircuitNow(undefined)).toBeNull();
    for (const missing of [undefined, null, [], [ITEM], "floor", 7, true, {}]) {
      expect(secondCircuitNow(control(missing))).toBeNull();
    }
  });

  it("reads none where it names no circuit", () => {
    for (const circuit of [undefined, null, "", 7, ["floor"]]) {
      expect(secondCircuitNow(control({ ...ITEM, circuit }))).toBeNull();
    }
  });

  it("takes a wrong value as not known: a text, NaN, infinite, implausible, an unknown code", () => {
    for (const wrong of ["32.5", Number.NaN, Number.POSITIVE_INFINITY, 400, -90, null, undefined, [32], true]) {
      const read = secondCircuitNow(control({ ...ITEM, target: wrong, read_back: wrong }));
      expect(read).toEqual(now({ target: null, readBack: null }));
    }
    for (const phase of ["dancing", "", 3, null, undefined, "toString"]) {
      expect(secondCircuitNow(control({ ...ITEM, phase }))?.phase).toBeNull();
    }
    for (const fault of [null, undefined, "", 0, false, {}]) {
      expect(secondCircuitNow(control({ ...ITEM, fault }))?.lost).toBe(false);
    }
  });

  it("still warns of a reason this page does not know", () => {
    expect(secondCircuitNow(control({ ...ITEM, fault: "a_later_version_s_reason" }))?.lost).toBe(true);
  });
});

describe("the circuit in words", () => {
  it("knows every phase the plugin can be in, in English and Polish", () => {
    expect([...SECOND_PHASES].sort()).toEqual(
      ["given_back", "giving_back", "heating", "idle", "not_held", "out_of_reach", "waiting"],
    );
    for (const phase of SECOND_PHASES) {
      const said = [en, pl].map((t) => secondDetail(now({ phase }), "en", t).fed);
      for (const words of said) {
        expect(words).toContain("32.5");
        expect(words).not.toContain("second_circuit.");
        expect(words).not.toContain(phase.includes("_") ? phase : "phase_");
      }
      expect(said[0]).not.toBe(said[1]);
    }
  });

  it("says each phase in words of its own", () => {
    const said = SECOND_PHASES.map((phase) => secondDetail(now({ phase }), "en", en).fed);
    expect(new Set(said).size).toBe(SECOND_PHASES.length);
  });

  it("says its device's own value only where it is another than the one asked for", () => {
    const reports = (readBack: number | null, target: number | null = 32.5) =>
      secondDetail(now({ readBack, target }), "en", en).fed.includes("reports");
    expect(reports(32.5)).toBe(false);
    expect(reports(32.4)).toBe(false); // the entity's own rounding
    expect(reports(45)).toBe(true);
    expect(reports(null)).toBe(false);
    expect(reports(20, null)).toBe(true); // nothing asked for: what it has is worth saying
  });

  it("says what it is, and no figure, where nothing is known", () => {
    for (const t of [en, pl]) {
      const said = secondDetail(now({ phase: null, target: null, readBack: null }), "en", t);
      expect(said.fed).toBe(t("schematic.boiler_mixed"));
      expect(said.fed).not.toMatch(/\d|null|undefined|NaN/);
      expect(said.warning).toBeNull();
    }
  });

  it("warns only once the circuit was given back, in both languages", () => {
    expect(secondDetail(now(), "en", en).warning).toBeNull();
    for (const t of [en, pl]) {
      const { warning } = secondDetail(now({ phase: "given_back", lost: true }), "en", t);
      expect(warning).toBeTruthy();
      expect(warning).not.toContain("second_circuit.");
    }
  });

  it("speaks Home Assistant's unit", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    expect(secondDetail(now({ target: 35, readBack: 35 }), "en", en).fed).toContain("95.0 °F");
  });
});

// ------------------------------------------------------------------------------- the drawing

function circuit(id: string, kind: CircuitInfo["control"]): CircuitInfo {
  return {
    id, name: id, control: kind, fixed_temperature: null, max_flow: null, needed: null,
    zones: [{ entity_id: `climate.${id}`, emitter: "radiator" }],
  };
}

const INSTALLATION: Installation = {
  entry_id: "e", title: "Boiler",
  boiler: { type: "combi", dhw: "combi", condensing: true },
  circuits: [circuit("upstairs", "unmixed_shared"), circuit("floor", "through_boiler")],
  signals: {}, weather: null, entities: { control_state: "sensor.control_state" },
  curve: null, short_burn_min: 10,
};

const drawn = (second: unknown, installation: Installation = INSTALLATION) =>
  schematicView({
    installation,
    states: { "sensor.control_state": control(second) },
    language: "en",
    t: en,
  } as unknown as LiveInputs);

describe("the drawing's words for the circuit", () => {
  const said = (second: unknown, installation?: Installation) =>
    drawn(second, installation).circuits.map((c) => c.second ?? null);

  it("puts them on the circuit named, and on no other", () => {
    expect(said(ITEM)).toEqual([null, secondDetail(now(), "en", en)]);
    const label = (name: string) => drawn(ITEM).labels.find((one) => one.text === name)?.detail;
    expect(label("floor")).toBe(secondDetail(now(), "en", en).fed);
    expect(label("upstairs")).not.toContain("32.5");
  });

  it("leaves the drawing as it was where nothing is said, or of a circuit that is not there", () => {
    for (const nothing of [undefined, null, "floor", [ITEM], { ...ITEM, circuit: "attic" }]) {
      expect(said(nothing)).toEqual([null, null]);
      expect(drawn(nothing).warnings).toEqual([]);
    }
  });

  it("never says it of a circuit that is of another kind now", () => {
    const changed = {
      ...INSTALLATION,
      circuits: [circuit("upstairs", "unmixed_shared"), circuit("floor", "unmixed_shared")],
    };
    expect(said(ITEM, changed)).toEqual([null, null]);
  });

  it("warns under the circuit's own name once it was given back", () => {
    const lost = drawn({ ...ITEM, phase: "given_back", fault: "not_active" });
    expect(lost.warnings).toHaveLength(1);
    expect(lost.warnings[0]).toMatchObject({ id: "floor", name: "floor", text: en("second_circuit.lost") });
    expect(drawn(ITEM).warnings).toEqual([]);
  });
});
