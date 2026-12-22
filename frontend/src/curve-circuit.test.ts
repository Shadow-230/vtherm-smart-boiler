// @vitest-environment happy-dom
// I28.9 (docs/en/development/plans/plan-i28-mixing-control.md; the owner's decision of 2026-12-10): a mixing
// circuit's own curve is set on the page, as the main curve's (I14.12) — a choice of the curve
// above the sliders, the circuit's draft asked of the plugin and drawn solid in its colour over
// its saved dashed line, its checks holding the save back, and the save sending it by circuit in
// the form's units. Wrong, missing and mixed-up input: an older plugin that names no circuit
// field, a fixed circuit, an unknown slope, a refused draft, °F, a dropped answer.
import { afterEach, describe, expect, it, vi } from "vitest";
import { SmartBoilerCurve } from "./curve-card";
import {
  circuitBound,
  circuitDraftChanges,
  circuitDraftsOf,
  circuitField,
  circuitSaves,
  curveCircuits,
  mixingLines,
  type MixingLine,
} from "./curve";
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

const RADIATORS: CircuitInfo = {
  id: "main", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: 70, needed: null,
  zones: [{ entity_id: "climate.living", emitter: "radiator" }],
};
const FLOOR: CircuitInfo = {
  id: "circuit_2", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null,
  zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
  mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
};
const STUDIO: CircuitInfo = {
  id: "circuit_3", name: "Studio", control: "mixing_valve", fixed_temperature: null, max_flow: 40, needed: null,
  zones: [{ entity_id: "climate.studio", emitter: "underfloor" }],
  mixing_target: "fixed", mixing_temperature: 30, mixing_drive: "target",
};

const SLOPE_BOUND: PageBound = { min: 0.2, max: 4, step: 0.05, unit: null };
const SHIFT_BOUND: PageBound = { min: -15, max: 15, step: 0.5, unit: "°C" };
const PAGE: Record<string, PageBound> = {
  slope: { ...SLOPE_BOUND, value: 1.2 },
  shift: { ...SHIFT_BOUND, value: 0 },
  "mixing_slope.circuit_2": { ...SLOPE_BOUND, value: 0.5 },
  "mixing_shift.circuit_2": { ...SHIFT_BOUND, value: 0 },
};
const CURVE: CurveSettings = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false, page: PAGE,
};

const installation = (circuits: CircuitInfo[], curve: CurveSettings = CURVE): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits, signals: { flame: "binary_sensor.flame", outdoor: "sensor.outdoor" }, weather: null,
    entities: { control_state: "sensor.control_state", control: "switch.control" }, curve, short_burn_min: 10,
  }) as unknown as Installation;

const STATE = entity("sensor.control_state", "heating", { curve_outdoor: 0, target: 45 });

const lines = (circuits: CircuitInfo[]): MixingLine[] => mixingLines(installation(circuits), STATE);

// The plugin's points: the main curve's, and a mixing curve's as its slope gives them.
const MAIN = [[-20, 66], [0, 45], [20, 20]];
const own = (slope: number, shift: number) => [
  [-20, Math.min(45, 20 + slope * 40 + shift)],
  [0, 20 + slope * 20 + shift],
  [20, 20 + shift],
];

interface Fake {
  hass: HomeAssistant;
  asked: Record<string, unknown>[];
}

function fake(answer: (message: Record<string, unknown>) => unknown = () => ({ saved: true, errors: {} })): Fake {
  const asked: Record<string, unknown>[] = [];
  const hass = {
    language: "en",
    locale: { language: "en" },
    user: { is_admin: true },
    states: { [STATE.entity_id]: STATE },
    callWS: vi.fn(async (message: Record<string, unknown>) => {
      asked.push(message);
      if (message.type === "vtherm_smart_boiler/curve") {
        if ("hard_max" in message) {
          const problems = Number(message.slope) > 3 ? ["hard_min_not_below_design_flow"] : [];
          return { points: own(Number(message.slope), Number(message.shift)), problems };
        }
        return { points: MAIN, problems: [] };
      }
      return answer(message);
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
  const root = element.shadowRoot as ShadowRoot;
  return { element, root, asked: made.asked };
}

async function openPreview(element: SmartBoilerCurve, root: ShadowRoot): Promise<void> {
  const open = [...root.querySelectorAll("button")].find((b) => b.textContent?.includes("Preview changes"));
  open?.click();
  await settle(element);
}

async function slide(element: SmartBoilerCurve, input: HTMLInputElement, value: number): Promise<void> {
  input.value = String(value);
  input.dispatchEvent(new Event("input"));
  await settle(element);
}

const text = (node: Element | null | undefined) => node?.textContent?.replace(/\s+/g, " ").trim() ?? "";

describe("a mixing circuit's curve on the page: the arithmetic (I28.9)", () => {
  it("offers a circuit on a curve whose fields the plugin's form names; none from an older plugin", () => {
    const all = lines([RADIATORS, FLOOR, STUDIO]);
    expect(curveCircuits(CURVE, all).map((l) => l.id)).toEqual(["circuit_2"]); // the fixed one is not
    expect(curveCircuits({ ...CURVE, page: undefined }, all)).toEqual([]);
    // One field named, not the other: not offered, so nothing half-saved.
    const half = { ...PAGE };
    delete half["mixing_shift.circuit_2"];
    expect(curveCircuits({ ...CURVE, page: half }, all)).toEqual([]);
    // A slope the plugin does not give (out of bounds, missing): nothing to start a draft from.
    const wrong = lines([{ ...FLOOR, mixing_slope: Number.NaN }, { ...FLOOR, id: "x", mixing_slope: null }]);
    expect(curveCircuits(CURVE, wrong)).toEqual([]);
    expect(circuitField("circuit_2", "slope")).toBe("mixing_slope.circuit_2");
  });

  it("takes the plugin's bounds, else the main curve's", () => {
    expect(circuitBound(CURVE, "circuit_2", "shift")).toEqual({ ...SHIFT_BOUND, value: 0 });
    expect(circuitBound({ ...CURVE, page: undefined }, "circuit_2", "slope")).toEqual({ ...SLOPE_BOUND });
  });

  it("drafts from the saved curve and sends only what changed, by circuit, on the form's steps", () => {
    const [floor] = curveCircuits(CURVE, lines([RADIATORS, FLOOR]));
    const drafts = circuitDraftsOf([floor]);
    expect(drafts).toEqual({ circuit_2: { slope: 0.5, shift: 0 } });
    expect(circuitDraftChanges(floor, drafts.circuit_2)).toEqual({});
    expect(circuitDraftChanges(floor, undefined)).toEqual({});
    expect(circuitSaves(CURVE, [floor], drafts)).toEqual({});
    const moved = { circuit_2: { slope: 0.5500000001, shift: 1.26 } };
    expect(circuitSaves(CURVE, [floor], moved)).toEqual({ circuit_2: { mixing_slope: 0.55, mixing_shift: 1.5 } });
    // A draft for a circuit not offered is not sent.
    expect(circuitSaves(CURVE, [floor], { ...moved, circuit_9: { slope: 2, shift: 0 } })).toEqual({
      circuit_2: { mixing_slope: 0.55, mixing_shift: 1.5 },
    });
  });

  it("sends a shift in °F where the form shows °F", () => {
    const fahrenheit: CurveSettings = {
      ...CURVE,
      page: { ...PAGE, "mixing_shift.circuit_2": { min: -27, max: 27, step: 1, unit: "°F", value: 0 } },
    };
    const [floor] = curveCircuits(fahrenheit, lines([RADIATORS, FLOOR]));
    expect(circuitSaves(fahrenheit, [floor], { circuit_2: { slope: 0.5, shift: 5 } })).toEqual({
      circuit_2: { mixing_shift: 9 },
    });
  });
});

describe("a mixing circuit's curve on the page: the card (I28.9)", () => {
  it("offers the curve to change, and changes the floor's: its draft drawn, said and saved by circuit", async () => {
    const made = fake();
    const { element, root, asked } = await card([RADIATORS, FLOOR, STUDIO], made);
    await openPreview(element, root);
    const choice = root.querySelector(".which");
    expect(text(choice)).toBe("Curve to change Main Floor"); // the fixed studio is not offered
    expect(root.querySelector('[data-curve="main"]')?.getAttribute("aria-pressed")).toBe("true");
    expect(root.querySelector(".handle")).not.toBeNull();
    (root.querySelector('[data-curve="circuit_2"]') as HTMLButtonElement).click();
    await settle(element);
    expect(root.querySelector('[data-curve="circuit_2"]')?.getAttribute("aria-pressed")).toBe("true");
    expect(root.querySelector(".handle")).toBeNull(); // the main curve's handle: not for the floor
    const sliders = [...root.querySelectorAll<HTMLInputElement>('.param[data-circuit="circuit_2"] input')];
    expect(sliders.map((s) => [s.min, s.max, s.step, s.value])).toEqual([
      ["0.2", "4", "0.05", "0.5"],
      ["-15", "15", "0.5", "0"],
    ]);
    expect(text(root.querySelector(".preview"))).toContain("How much warmer this circuit's water gets");
    // Nothing changed yet: no draft line, nothing to save.
    expect(root.querySelector("path.mixing-draft")).toBeNull();
    const save = root.querySelector<HTMLButtonElement>(".actions button.primary");
    expect(save?.disabled).toBe(true);

    await slide(element, sliders[0], 0.6);
    const drafted = asked.filter((m) => m.type === "vtherm_smart_boiler/curve" && m.slope === 0.6);
    expect(drafted).toEqual([expect.objectContaining({ slope: 0.6, shift: 0, hard_min: 10, hard_max: 45 })]);
    expect(root.querySelector('path.mixing-draft[data-circuit-draft="circuit_2"]')?.getAttribute("class")).toBe(
      "mixing-draft c0",
    );
    expect(root.querySelector('path.mixing[data-circuit="circuit_2"]')).not.toBeNull(); // saved, dashed
    expect(text(root.querySelector(".legend"))).toContain("Floor: draft");
    expect(text(root.querySelector(".preview"))).toContain("Floor at 0.0 °C outdoors: water 30.0 °C → 32.0 °C.");
    expect(save?.disabled).toBe(false);

    save?.click();
    await settle(element);
    expect(text(root.querySelector("dialog dl"))).toBe("Floor: Slope 0.50 → 0.60");
    const confirm = [...root.querySelectorAll<HTMLButtonElement>("dialog button.primary")][0];
    confirm.click();
    await settle(element);
    const saved = asked.filter((m) => m.type === "vtherm_smart_boiler/curve/save");
    expect(saved).toEqual([{ type: "vtherm_smart_boiler/curve/save", circuits: { circuit_2: { mixing_slope: 0.6 } } }]);
    expect(element.draft).toBeNull();
    expect(element.circuitDrafts).toEqual({});
    expect(root.querySelector(".which")).toBeNull();
  });

  it("saves the main curve's change with the floor's in one save", async () => {
    const made = fake();
    const { element, root, asked } = await card([RADIATORS, FLOOR], made);
    await openPreview(element, root);
    const main = root.querySelectorAll<HTMLInputElement>(".param input");
    await slide(element, main[1], 1.5); // the main curve's shift
    (root.querySelector('[data-curve="circuit_2"]') as HTMLButtonElement).click();
    await settle(element);
    const floor = root.querySelectorAll<HTMLInputElement>('.param[data-circuit="circuit_2"] input');
    await slide(element, floor[1], -2);
    root.querySelector<HTMLButtonElement>(".actions button.primary")?.click();
    await settle(element);
    expect(text(root.querySelector("dialog dl"))).toContain("Floor: Shift 0.0 °C → -2.0 °C");
    root.querySelector<HTMLButtonElement>("dialog button.primary")?.click();
    await settle(element);
    expect(asked.filter((m) => m.type === "vtherm_smart_boiler/curve/save")).toEqual([
      { type: "vtherm_smart_boiler/curve/save", shift: 1.5, circuits: { circuit_2: { mixing_shift: -2 } } },
    ]);
  });

  it("holds the save back while the plugin's checks refuse the floor's draft, and says why", async () => {
    const { element, root } = await card([RADIATORS, FLOOR]);
    await openPreview(element, root);
    (root.querySelector('[data-curve="circuit_2"]') as HTMLButtonElement).click();
    await settle(element);
    const slope = root.querySelector<HTMLInputElement>('.param[data-circuit="circuit_2"] input') as HTMLInputElement;
    await slide(element, slope, 3.5);
    expect(root.querySelector(".preview .problem")).not.toBeNull();
    expect(root.querySelector<HTMLButtonElement>(".actions button.primary")?.disabled).toBe(true);
    // Back to the saved values: nothing to save, no draft line.
    const reset = [...root.querySelectorAll<HTMLButtonElement>(".actions button.text")][0];
    reset.click();
    await settle(element);
    expect(root.querySelector("path.mixing-draft")).toBeNull();
    expect(element.circuitDrafts).toEqual({ circuit_2: { slope: 0.5, shift: 0 } });
  });

  it("says a refused save plainly and keeps the draft", async () => {
    const made = fake(() => ({ saved: false, errors: { "mixing_slope.circuit_2": "out_of_range" } }));
    const { element, root } = await card([RADIATORS, FLOOR], made);
    await openPreview(element, root);
    (root.querySelector('[data-curve="circuit_2"]') as HTMLButtonElement).click();
    await settle(element);
    const slope = root.querySelector<HTMLInputElement>('.param[data-circuit="circuit_2"] input') as HTMLInputElement;
    await slide(element, slope, 0.7);
    root.querySelector<HTMLButtonElement>(".actions button.primary")?.click();
    await settle(element);
    root.querySelector<HTMLButtonElement>("dialog button.primary")?.click();
    await settle(element);
    expect(text(root.querySelector(".note"))).toMatch(/^Not saved/);
    expect(element.circuitDrafts.circuit_2.slope).toBe(0.7);
  });

  it("offers no choice to an older plugin, a fixed circuit or no mixing valve: as before", async () => {
    for (const [circuits, curve] of [
      [[RADIATORS, FLOOR], { ...CURVE, page: { slope: PAGE.slope, shift: PAGE.shift } }],
      [[RADIATORS, STUDIO], CURVE],
      [[RADIATORS], CURVE],
    ] as [CircuitInfo[], CurveSettings][]) {
      const { element, root, asked } = await card(circuits, fake(), curve);
      await openPreview(element, root);
      expect(root.querySelector(".which")).toBeNull();
      expect(root.querySelector(".handle")).not.toBeNull();
      expect(asked.some((m) => m.type === "vtherm_smart_boiler/curve" && "hard_max" in m && m.slope !== 0.5)).toBe(false);
      document.body.innerHTML = "";
    }
  });

  it("drops an answer for a draft changed since: the newer one's is drawn", async () => {
    const made = fake();
    const { element, root } = await card([RADIATORS, FLOOR], made);
    await openPreview(element, root);
    (root.querySelector('[data-curve="circuit_2"]') as HTMLButtonElement).click();
    await settle(element);
    const slope = root.querySelector<HTMLInputElement>('.param[data-circuit="circuit_2"] input') as HTMLInputElement;
    slope.value = "0.6";
    slope.dispatchEvent(new Event("input"));
    slope.value = "0.8";
    slope.dispatchEvent(new Event("input"));
    await settle(element);
    const path = root.querySelector("path.mixing-draft")?.getAttribute("d") ?? "";
    expect(element.circuitAnswers.circuit_2.points).toEqual(own(0.8, 0));
    expect(path).not.toBe("");
  });
});
