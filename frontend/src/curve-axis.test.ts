// @vitest-environment happy-dom
// W30 (docs/en/development/plans/plan-w30-curve-axes.md; the owner, 2026-12-15/16): the heating curve
// drawn with the usual axes — the outdoor temperature rising to the right, the water up, so the
// curve falls to the right — and the drawn axis stretched to a mark past its ends (the boiler's
// own water in summer, a last day's dot in a hard frost), never past ±40 °C. A drawing only:
// nothing reaches control or the boiler, so what is asserted is what is drawn and said.
// Wrong, missing and mixed-up input: marks beyond ±40 °C, NaN, unavailable, control on against off,
// °F, no curve settings, a single point, an empty list.
import { afterEach, describe, expect, it, vi } from "vitest";
import { SmartBoilerCurve } from "./curve-card";
import { localize } from "./localize";
import type { CircuitInfo, CurveSettings, HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => {
  followUnit(undefined);
  document.body.innerHTML = "";
});

const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id, state, attributes, last_changed: "", last_updated: "",
});

const RADIATORS: CircuitInfo = {
  id: "main", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: 70, needed: null,
  zones: [{ entity_id: "climate.living", emitter: "radiator" }],
};
const FLOOR: CircuitInfo = {
  id: "floor", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null,
  zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
  mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
};
const FLOOR_NOW = {
  circuit: "floor", drive: "position", target: 32, mixed_water: 31.6, command: 40, read_back: 40,
  state: "regulating", safety: null, valve_not_closing: false, drive_failed: false,
};

const PAGE = {
  slope: { min: 0.2, max: 4, step: 0.05, unit: null, value: 1.2 },
  shift: { min: -15, max: 15, step: 0.5, unit: "°C", value: 0 },
};
// The chart of this card: −20…+20 °C outdoors, water 15…75 °C.
const CURVE: CurveSettings = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false, page: PAGE,
};

// The plugin's points: the main curve's, and a mixing circuit's own — both fall to the right.
const MAIN = [[-20, 66], [0, 45], [20, 20]];
const OWN = [[-20, 38], [0, 30], [20, 20]];

interface Options {
  circuits?: CircuitInfo[];
  curve?: CurveSettings | null;
  /** The control state's attributes (the plugin's). */
  attributes?: Record<string, unknown>;
  /** The control switch: "on" (control decides) or "off". */
  control?: "on" | "off" | null;
  /** The boiler's own heating setpoint (a state and its unit), where the boiler reports one. */
  boiler?: { state: string; unit: string } | null;
  /** The recorder's last days: the control state's decisions (outdoor °C, water °C, hours ago). */
  dots?: { outdoor: unknown; water: number; hoursAgo: number }[];
  language?: string;
  fahrenheit?: boolean;
  points?: unknown;
  admin?: boolean;
}

function installation(options: Options): Installation {
  return {
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits: options.circuits ?? [RADIATORS],
    signals: { flame: "binary_sensor.flame", outdoor: "sensor.outdoor", ch_setpoint: "sensor.ch_setpoint" },
    weather: null,
    entities: { control_state: "sensor.control_state", control: "switch.control" },
    curve: "curve" in options ? options.curve : CURVE,
    short_burn_min: 10,
  } as unknown as Installation;
}

function made(options: Options) {
  const states: HassEntity[] = [
    entity("sensor.control_state", options.control === "off" ? "disabled" : "heating", options.attributes ?? {}),
  ];
  if (options.control) states.push(entity("switch.control", options.control));
  if (options.boiler) {
    states.push(entity("sensor.ch_setpoint", options.boiler.state, { unit_of_measurement: options.boiler.unit }));
  }
  const asked: Record<string, unknown>[] = [];
  const now = Date.now() / 1000;
  const hass = {
    language: options.language ?? "en",
    locale: { language: options.language ?? "en" },
    user: { is_admin: options.admin ?? true },
    config: options.fahrenheit ? FAHRENHEIT.config : { unit_system: { temperature: "°C" } },
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    callWS: vi.fn(async (message: Record<string, unknown>) => {
      asked.push(message);
      if (message.type === "vtherm_smart_boiler/curve") {
        return { points: "hard_max" in message ? OWN : (options.points ?? MAIN), problems: [] };
      }
      if (message.type === "history/history_during_period") {
        return {
          "sensor.control_state": (options.dots ?? []).map((d) => ({
            s: "heating",
            a: { curve_outdoor: d.outdoor, target: d.water },
            lu: now - d.hoursAgo * 3600,
          })),
        };
      }
      return {};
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

async function drawn(options: Options = {}) {
  if (options.fahrenheit) followUnit(FAHRENHEIT);
  const { hass, asked } = made(options);
  const element = new SmartBoilerCurve();
  element.hass = hass;
  element.installation = installation(options);
  document.body.append(element);
  await settle(element);
  return { element, root: element.shadowRoot as ShadowRoot, asked };
}

async function openPreview(element: SmartBoilerCurve, root: ShadowRoot): Promise<void> {
  [...root.querySelectorAll("button")].find((b) => b.textContent?.includes("Preview changes"))?.click();
  await settle(element);
}

const text = (node: Node | null | undefined) => node?.textContent?.replace(/\s+/g, " ").trim() ?? "";

/** A style's percentage ("left: 92.00%"), or `null` where the element has none. */
function percent(node: Element | null | undefined, property: "left" | "top"): number | null {
  const found = (node?.getAttribute("style") ?? "").match(new RegExp(`${property}:\\s*(-?[\\d.]+)%`));
  return found ? Number(found[1]) : null;
}

/** The x-axis labels in DOM order: the number, the classes, the place. */
function labels(root: ShadowRoot) {
  return [...root.querySelectorAll(".xaxis span")].map((span) => ({
    value: Number(text(span).replace(/[−–]/g, "-")),
    classes: (span.getAttribute("class") ?? "").split(/\s+/).filter(Boolean),
    left: percent(span, "left") as number,
  }));
}

/** The `d` of a path's points: [x, y] in order. */
function pointsOf(path: Element | null): number[][] {
  return [...(path?.getAttribute("d") ?? "").matchAll(/[ML]\s*(-?[\d.]+)[ ,](-?[\d.]+)/g)].map((m) => [
    Number(m[1]), Number(m[2]),
  ]);
}

/** The main curve's line: the one `line` path with points. */
const mainLine = (root: ShadowRoot) =>
  [...root.querySelectorAll("path.line, path.saved")].find((p) => (p.getAttribute("d") ?? "") !== "") ?? null;

const limitLabel = (root: ShadowRoot, word: "highest" | "lowest") =>
  [...root.querySelectorAll(".limit-label")].find((span) => text(span).startsWith(word)) as HTMLElement;

/** The water axis' labels as drawn, top to bottom. */
const waterLabels = (root: ShadowRoot) => [...root.querySelectorAll(".yaxis span")].map((span) => text(span));

const lastLabel = (root: ShadowRoot) => labels(root).at(-1) as ReturnType<typeof labels>[number];

/** The rules of the card's styles that name `selector` (whitespace-normalised, as listed). */
function declarations(selector: string): Record<string, string> {
  const css = String(SmartBoilerCurve.styles).replace(/\/\*[\s\S]*?\*\//g, "");
  const found: Record<string, string> = {};
  for (const [, selectors, body] of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!selectors.split(",").some((one) => one.trim().replace(/\s+/g, " ") === selector)) continue;
    for (const line of body.split(";")) {
      const at = line.indexOf(":");
      if (at > 0) found[line.slice(0, at).trim()] = line.slice(at + 1).trim();
    }
  }
  return found;
}

const SUMMER = { curve_outdoor_now: 26 };
const OFF = { control: "off", boiler: { state: "48", unit: "°C" } } as const;

describe("the axes: the outdoor temperature rises to the right, the curve falls to the right", () => {
  it("labels the outdoor axis in rising order, rising places, the first at 0 % and the last at 100 %", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 } });
    const found = labels(root);
    expect(found.map((l) => l.value)).toEqual([-20, -10, 0, 10, 20]);
    expect(found.map((l) => l.left)).toEqual([0, 25, 50, 75, 100]);
    expect(found.map((l) => l.classes)).toEqual([["first"], [], [], [], ["last"]]);
  });

  it("draws the main curve from its cold end at the left to its warm end at the right, falling", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 } });
    const points = pointsOf(mainLine(root));
    expect(points).toHaveLength(3);
    expect(points[0][0]).toBe(0);
    expect(points[2][0]).toBe(1000);
    expect(points[0][1]).toBeLessThan(points[1][1]);
    expect(points[1][1]).toBeLessThan(points[2][1]); // lower on the screen to the right
  });

  it("draws a mixing circuit's own line falling to the right too", async () => {
    const { root } = await drawn({
      control: "on", circuits: [RADIATORS, FLOOR], attributes: { curve_outdoor: 3, target: 40, mixing_circuits: [FLOOR_NOW] },
    });
    const points = pointsOf(root.querySelector("path.mixing"));
    expect(points).toHaveLength(3);
    expect(points[0][0]).toBe(0);
    expect(points[2][0]).toBe(1000);
    expect(points[2][1]).toBeGreaterThan(points[0][1]);
  });

  it("puts 'where we are' at +3 °C right of the middle, and the handle at the hardest frost left of it", async () => {
    const { element, root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 } });
    expect(percent(root.querySelector(".now"), "left")).toBeCloseTo(57.5, 1);
    await openPreview(element, root);
    const handle = percent(root.querySelector(".handle"), "left") as number;
    expect(handle).toBeCloseTo(12.5, 1); // −15 °C on −20…+20
    expect(handle).toBeLessThan(percent(root.querySelector(".now"), "left") as number);
  });

  it("puts the 0 °C grid line at 60 % of the width where the design frost widens the chart to −30 °C", async () => {
    const { root } = await drawn({
      control: "on", attributes: { curve_outdoor: 3, target: 40 }, curve: { ...CURVE, design_outdoor: -22 },
    });
    const width = Number((root.querySelector("svg")?.getAttribute("viewBox") ?? "").split(/\s+/)[2]);
    const zero = (root.querySelector("path.grid")?.getAttribute("d") ?? "").match(/M\s*([\d.]+)\s+0V/);
    expect(zero).not.toBeNull();
    expect(Number(zero?.[1]) / width).toBeCloseTo(0.6, 3);
    expect(labels(root)[0]).toMatchObject({ value: -30, left: 0, classes: ["first"] });
    expect(lastLabel(root)).toMatchObject({ value: 20, left: 100, classes: ["last"] });
  });
});

describe("the axis text", () => {
  it("says 'warmer to the right' in English, word for word", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 } });
    const axis = text(root.querySelector(".xaxis ~ .muted"));
    expect(axis).toBe("Outdoor temperature (°C), warmer to the right — up: water (°C)");
    expect(axis).not.toContain("colder to the right");
  });

  it("says 'cieplej w prawo' in Polish, word for word", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 }, language: "pl" });
    const axis = text(root.querySelector(".xaxis ~ .muted"));
    expect(axis).toBe("Temperatura na zewnątrz (°C), cieplej w prawo — w górę: woda (°C)");
    expect(axis).not.toContain("zimniej w prawo");
  });

  it("is the same in the texts the page loads, and names the unit shown", () => {
    expect(localize("en", "curve.axis", { unit: "°F" })).toBe("Outdoor temperature (°F), warmer to the right — up: water (°F)");
    expect(localize("pl", "curve.axis", { unit: "°F" })).toBe(
      "Temperatura na zewnątrz (°F), cieplej w prawo — w górę: woda (°F)",
    );
  });
});

describe("the limit labels stay clear of the lines' ends", () => {
  it("marks the lowest label 'low' and not the highest, and the styles put it at the left", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 } });
    expect(text(limitLabel(root, "highest"))).toContain("70");
    expect(text(limitLabel(root, "lowest"))).toContain("25");
    expect(limitLabel(root, "lowest").classList.contains("low")).toBe(true);
    expect(limitLabel(root, "highest").classList.contains("low")).toBe(false);
    const low = declarations(".limit-label.low");
    expect(low.left).toBe("2px");
    expect(low.right).toBe("auto");
    expect(declarations(".limit-label").right).toBe("2px"); // the highest stays at the right
  });

  it("keeps the 'low' class where no lowest water is entered", async () => {
    const { root } = await drawn({
      control: "on", attributes: { curve_outdoor: 3, target: 40 }, curve: { ...CURVE, hard_min: null },
    });
    const lowest = limitLabel(root, "lowest");
    expect(text(lowest)).toContain("—");
    expect(lowest.classList.contains("low")).toBe(true);
    expect(limitLabel(root, "highest").classList.contains("low")).toBe(false);
  });

  it("draws both labels, at opposite ends, where the water limits are crossed", async () => {
    // A lowest above every cap: the plugin's own rule makes the lowest equal the highest.
    const { root } = await drawn({
      control: "on", attributes: { curve_outdoor: 3, target: 40 }, curve: { ...CURVE, hard_min: 90 },
    });
    const high = limitLabel(root, "highest");
    const low = limitLabel(root, "lowest");
    expect(high).toBeTruthy();
    expect(low).toBeTruthy();
    expect(percent(high, "top")).toBe(percent(low, "top")); // on one line…
    expect(low.classList.contains("low")).toBe(true); // …one at each end
    expect(high.classList.contains("low")).toBe(false);
  });
});

describe("the axis stretches to a mark past its ends (control off, the boiler's own water)", () => {
  it("reaches +30 °C for the boiler's water at +26 °C, the diamond inside the plot", async () => {
    const { root } = await drawn({ ...OFF, attributes: SUMMER });
    expect(lastLabel(root)).toMatchObject({ value: 30, left: 100, classes: ["last"] });
    expect(labels(root).map((l) => l.value)).toEqual([-20, -10, 0, 10, 20, 30]);
    const diamond = percent(root.querySelector(".boiler"), "left") as number;
    expect(diamond).toBeCloseTo(92, 1); // (26 + 20) / 50
    expect(diamond).toBeLessThan(100);
  });

  it("asks the plugin for the same points over the same range as before: only the drawing stretches", async () => {
    const { asked } = await drawn({ ...OFF, attributes: SUMMER, circuits: [RADIATORS, FLOOR] });
    const curves = asked.filter((m) => m.type === "vtherm_smart_boiler/curve");
    expect(curves.length).toBeGreaterThan(0);
    for (const ask of curves) expect(ask).toMatchObject({ outdoor_from: -20, outdoor_to: 20 });
  });

  it("keeps the lines' ends at +20 °C: the stretched axis leaves them short of the right edge", async () => {
    const { root } = await drawn({ ...OFF, attributes: SUMMER });
    const points = pointsOf(mainLine(root));
    expect(points.at(-1)?.[0]).toBeCloseTo(800, 0); // (20 + 20) / 50 of 1000
  });

  it("reaches +30 °C for a mixing circuit's mark and keeps it inside, drops it past +40 °C", async () => {
    const circuits = [RADIATORS, FLOOR];
    const near = await drawn({ ...OFF, circuits, attributes: { ...SUMMER, mixing_circuits: [FLOOR_NOW] } });
    expect(lastLabel(near.root)).toMatchObject({ value: 30, classes: ["last"] });
    expect(percent(near.root.querySelector(".mixing-now"), "left")).toBeLessThan(100);
    document.body.innerHTML = "";
    const far = await drawn({ ...OFF, circuits, attributes: { curve_outdoor_now: 55, mixing_circuits: [FLOOR_NOW] } });
    expect(far.root.querySelector(".mixing-now")).toBeNull();
    expect(lastLabel(far.root)).toMatchObject({ value: 20, classes: ["last"] });
  });

  it("keeps the first label at the left where nothing is colder than the chart", async () => {
    const { root } = await drawn({ ...OFF, attributes: SUMMER });
    expect(labels(root)[0]).toMatchObject({ value: -20, left: 0, classes: ["first"] });
  });
});

describe("a mark colder than the chart starts the axis colder, a last day's dot included", () => {
  const dot = (outdoor: unknown, hoursAgo = 3) => [{ outdoor, water: 52, hoursAgo }];

  it("starts at −30 °C for a dot at −28 °C, the dot inside the plot", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 }, dots: dot(-28) });
    expect(labels(root)[0]).toMatchObject({ value: -30, left: 0, classes: ["first"] });
    const past = [...root.querySelectorAll(".past")];
    expect(past).toHaveLength(1);
    const left = percent(past[0], "left") as number;
    expect(left).toBeGreaterThanOrEqual(0);
    expect(left).toBeCloseTo(4, 1); // (−28 + 30) / 50
  });

  it("stretches to +30 °C for a dot at +26 °C", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 }, dots: dot(26) });
    expect(lastLabel(root)).toMatchObject({ value: 30, classes: ["last"] });
    expect(percent(root.querySelector(".past"), "left")).toBeLessThan(100);
  });

  it("leaves a dot beyond ±40 °C out, and the axis as it was", async () => {
    for (const outdoor of [55, -55, 41, -41]) {
      document.body.innerHTML = "";
      const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 }, dots: dot(outdoor) });
      expect(root.querySelectorAll(".past")).toHaveLength(0);
      expect(labels(root).map((l) => l.value)).toEqual([-20, -10, 0, 10, 20]);
    }
  });

  it("draws the others where one dot is a broken reading", async () => {
    const { root } = await drawn({
      control: "on", attributes: { curve_outdoor: 3, target: 40 },
      dots: [...dot(55, 30), ...dot("unavailable", 20), ...dot(-28, 10), ...dot(Number.NaN, 5)],
    });
    expect(root.querySelectorAll(".past")).toHaveLength(1);
    expect(labels(root)[0].value).toBe(-30);
  });
});

describe("with control off and the outdoor temperature far out (a broken sensor)", () => {
  it("draws no diamond at +55 °C, keeps the axis at +20 °C and names the boiler's own water", async () => {
    const { root } = await drawn({ ...OFF, attributes: { curve_outdoor_now: 55 } });
    expect(root.querySelector(".boiler")).toBeNull();
    expect(lastLabel(root)).toMatchObject({ value: 20, left: 100, classes: ["last"] });
    expect(Math.max(...labels(root).map((l) => l.value))).toBe(20);
    const line = text(root.querySelector(".off"));
    expect(line).toBe(`Control off: ${localize("en", "curve.where_boiler", { water: "48.0 °C" })}.`);
    expect(line).not.toContain("55");
    expect(root.querySelector(".now")).toBeNull();
  });

  it("draws no diamond at −55 °C, keeps the axis starting at −20 °C", async () => {
    const { root } = await drawn({ ...OFF, attributes: { curve_outdoor_now: -55 } });
    expect(root.querySelector(".boiler")).toBeNull();
    expect(labels(root)[0]).toMatchObject({ value: -20, left: 0, classes: ["first"] });
    expect(text(root.querySelector(".off"))).toContain("the boiler sets 48.0 °C itself");
  });

  it("draws nothing wrong at NaN, unavailable, missing or infinite: no diamond, the axis unchanged, no throw", async () => {
    for (const value of [Number.NaN, "unavailable", "unknown", null, undefined, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      document.body.innerHTML = "";
      const { root } = await drawn({ ...OFF, attributes: { curve_outdoor_now: value } });
      expect(root.querySelector(".plot"), String(value)).not.toBeNull();
      expect(root.querySelector(".boiler"), String(value)).toBeNull();
      expect(labels(root).map((l) => l.value), String(value)).toEqual([-20, -10, 0, 10, 20]);
      expect(text(root.querySelector(".off")), String(value)).toContain("the boiler sets 48.0 °C itself");
    }
  });

  it("draws no diamond where the boiler's own water is not known, but still stretches nothing wrong", async () => {
    for (const boiler of [null, { state: "unavailable", unit: "°C" }, { state: "NaN", unit: "°C" }]) {
      document.body.innerHTML = "";
      const { root } = await drawn({ control: "off", boiler, attributes: SUMMER });
      expect(root.querySelector(".boiler")).toBeNull();
      expect(root.querySelector(".plot")).not.toBeNull();
      expect(labels(root).map((l) => l.value), JSON.stringify(boiler)).toEqual([-20, -10, 0, 10, 20]);
    }
  });
});

describe("a mark that is not drawn leaves the water axis as it was, whatever its water says (W30)", () => {
  // A broken outdoor sensor: the mark is left out of the chart on both axes. The water it would
  // have stood at — far below or far above every line — must stretch nothing either.
  const WATERS = [95, 3];
  const MIXING_OFF = (target: number, outdoor?: number) => ({
    ...OFF,
    circuits: [RADIATORS, FLOOR],
    attributes: {
      ...(outdoor === undefined ? {} : { curve_outdoor_now: outdoor }),
      mixing_circuits: [{ ...FLOOR_NOW, target }],
    },
  });

  it("draws no dot for a mixing circuit's mark beyond ±40 °C and keeps the water axis as without it", async () => {
    for (const target of WATERS) {
      for (const outdoor of [55, -55, 41, Number.POSITIVE_INFINITY]) {
        document.body.innerHTML = "";
        const without = await drawn(MIXING_OFF(target));
        expect(without.root.querySelector(".mixing-now"), `${target}`).toBeNull();
        const baseline = waterLabels(without.root);
        document.body.innerHTML = "";
        const { root } = await drawn(MIXING_OFF(target, outdoor));
        const why = `water ${target}, outdoor ${outdoor}`;
        expect(root.querySelector(".mixing-now"), why).toBeNull();
        expect(waterLabels(root), why).toEqual(baseline);
        expect(labels(root).map((l) => l.value), why).toEqual([-20, -10, 0, 10, 20]);
      }
    }
  });

  it("control case: the same low water on a mark that may be drawn does reach the water axis down", async () => {
    // So the test above fails were a dropped mark's water still counted.
    const without = await drawn(MIXING_OFF(3));
    const baseline = waterLabels(without.root);
    document.body.innerHTML = "";
    const { root } = await drawn(MIXING_OFF(3, 10));
    expect(root.querySelector(".mixing-now")).not.toBeNull();
    expect(waterLabels(root)).not.toEqual(baseline);
  });

  it("draws no 'where we are' dot for the shown mark at +55 °C and keeps the water axis", async () => {
    const baseline = waterLabels((await drawn({ control: "on", attributes: {} })).root);
    for (const target of WATERS) {
      document.body.innerHTML = "";
      const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 55, target } });
      expect(root.querySelector(".now"), `${target}`).toBeNull();
      expect(waterLabels(root), `${target}`).toEqual(baseline);
      expect(labels(root).map((l) => l.value), `${target}`).toEqual([-20, -10, 0, 10, 20]);
    }
  });

  it("draws no diamond for the boiler's own water at +55 °C and keeps the water axis", async () => {
    const baseline = waterLabels((await drawn({ control: "off", boiler: { state: "48", unit: "°C" } })).root);
    for (const state of ["95", "3"]) {
      document.body.innerHTML = "";
      const { root } = await drawn({ control: "off", boiler: { state, unit: "°C" }, attributes: { curve_outdoor_now: 55 } });
      expect(root.querySelector(".boiler"), state).toBeNull();
      expect(waterLabels(root), state).toEqual(baseline);
      expect(labels(root).map((l) => l.value), state).toEqual([-20, -10, 0, 10, 20]);
    }
  });

  it("draws no past dot beyond ±40 °C and keeps the water axis, whatever its water", async () => {
    const baseline = waterLabels((await drawn({ control: "on", attributes: { curve_outdoor: 3, target: 40 } })).root);
    for (const water of [95, 3]) {
      for (const outdoor of [55, -55]) {
        document.body.innerHTML = "";
        const { root } = await drawn({
          control: "on", attributes: { curve_outdoor: 3, target: 40 }, dots: [{ outdoor, water, hoursAgo: 3 }],
        });
        const why = `water ${water}, outdoor ${outdoor}`;
        expect(root.querySelectorAll(".past"), why).toHaveLength(0);
        expect(waterLabels(root), why).toEqual(baseline);
        expect(labels(root).map((l) => l.value), why).toEqual([-20, -10, 0, 10, 20]);
      }
    }
  });
});

describe("with control on and the outdoor temperature far out (a broken sensor)", () => {
  it("draws no 'where we are' dot at +55 °C, keeps the axis at +20 °C, and still says +55 °C and the water in words", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: 55, target: 45 } });
    expect(root.querySelector(".now")).toBeNull();
    expect(lastLabel(root)).toMatchObject({ value: 20, left: 100, classes: ["last"] });
    expect(Math.max(...labels(root).map((l) => l.value))).toBe(20);
    expect(text(root.querySelector(".big"))).toBe("55.0 °C → 45.0 °C");
    expect(text(root.querySelector(".where"))).toContain("Where we are");
  });

  it("draws no dot at −55 °C, keeps the axis starting at −20 °C, and still says it", async () => {
    const { root } = await drawn({ control: "on", attributes: { curve_outdoor: -55, target: 45 } });
    expect(root.querySelector(".now")).toBeNull();
    expect(labels(root)[0]).toMatchObject({ value: -20, left: 0, classes: ["first"] });
    expect(text(root.querySelector(".big"))).toMatch(/^[-−]55\.0 °C → 45\.0 °C$/);
  });

  it("stretches for a decision at +26 °C and −28 °C and draws its dot inside", async () => {
    const warm = await drawn({ control: "on", attributes: { curve_outdoor: 26, target: 30 } });
    expect(lastLabel(warm.root)).toMatchObject({ value: 30, classes: ["last"] });
    expect(percent(warm.root.querySelector(".now"), "left")).toBeCloseTo(92, 1);
    document.body.innerHTML = "";
    const cold = await drawn({ control: "on", attributes: { curve_outdoor: -28, target: 60 } });
    expect(labels(cold.root)[0]).toMatchObject({ value: -30, classes: ["first"] });
    expect(percent(cold.root.querySelector(".now"), "left")).toBeCloseTo(4, 1);
  });

  it("is not moved by the outdoor temperature control off would use, once control decides", async () => {
    // Contradictory: a decision at +3 °C and a 'now' reading at +55 °C: the decision is shown.
    const { root } = await drawn({
      control: "on", ...{ boiler: { state: "48", unit: "°C" } }, attributes: { curve_outdoor: 3, target: 40, curve_outdoor_now: 55 },
    });
    expect(percent(root.querySelector(".now"), "left")).toBeCloseTo(57.5, 1);
    expect(root.querySelector(".boiler")).toBeNull();
    expect(lastLabel(root)).toMatchObject({ value: 20, classes: ["last"] });
  });
});

describe("in °F (Home Assistant's unit)", () => {
  it("stretches for 80 °F (26.7 °C): labels in °F rise to the right, the diamond inside", async () => {
    const { root } = await drawn({
      fahrenheit: true, control: "off", boiler: { state: "118", unit: "°F" }, attributes: { curve_outdoor_now: 80 },
    });
    const found = labels(root);
    const values = found.map((l) => l.value);
    expect(values).toEqual([...values].sort((a, b) => a - b));
    expect(new Set(values).size).toBe(values.length);
    expect(found.map((l) => l.left)).toEqual([...found.map((l) => l.left)].sort((a, b) => a - b));
    // A label on 80 °F exists only on the stretched axis (+30 °C = 86 °F); the usual one ends at 68 °F.
    expect(values.at(-1)).toBe(80);
    expect(found.at(-1)?.left).toBeLessThanOrEqual(100);
    const diamond = percent(root.querySelector(".boiler"), "left") as number;
    // 80 °F is 26.7 °C: the diamond stands on the last label's tick, (26.7 + 20) / 50 of the width.
    expect(diamond).toBeCloseTo(found.at(-1)?.left as number, 0);
    expect(diamond).toBeCloseTo(93.3, 0);
    expect(diamond).toBeLessThan(100);
    expect(text(root.querySelector(".xaxis ~ .muted"))).toBe(
      "Outdoor temperature (°F), warmer to the right — up: water (°F)",
    );
  });

  it("draws no diamond at 131 °F (+55 °C) and keeps the axis at its usual warm end, 68 °F", async () => {
    const { root } = await drawn({
      fahrenheit: true, control: "off", boiler: { state: "118", unit: "°F" }, attributes: { curve_outdoor_now: 131 },
    });
    expect(root.querySelector(".boiler")).toBeNull();
    const values = labels(root).map((l) => l.value);
    expect(Math.max(...values)).toBeLessThanOrEqual(68);
    expect(values).not.toContain(80);
    expect(text(root.querySelector(".off"))).toContain("118.0 °F");
  });

  it("judges a mark in °C after the conversion: 80 °F is drawn though the number is above 40", async () => {
    const { root } = await drawn({
      fahrenheit: true, control: "on", attributes: { curve_outdoor: 80, target: 113 },
    });
    expect(root.querySelector(".now")).not.toBeNull();
    expect(percent(root.querySelector(".now"), "left")).toBeCloseTo(93.3, 1);
  });
});

describe("a card with no curve or an odd answer still draws without a throw", () => {
  it("says there is no curve and draws no axis without the curve's settings", async () => {
    for (const curve of [null, undefined]) {
      document.body.innerHTML = "";
      const { root } = await drawn({ control: "off", curve, attributes: SUMMER });
      expect(root.querySelector(".xaxis")).toBeNull();
      expect(root.querySelector(".boiler")).toBeNull();
      expect(text(root)).toContain(localize("en", "curve.no_curve"));
    }
  });

  it("draws a single point as one move, and an empty list as nothing, with the summer mark stretching nothing wrong", async () => {
    const one = await drawn({ ...OFF, attributes: SUMMER, points: [[0, 45]] });
    const path = one.root.querySelector("path.line")?.getAttribute("d") ?? "";
    expect(path).toMatch(/^M400\.0 [\d.]+$/); // 0 °C at (0 + 20) / 50 of the stretched axis; no L
    document.body.innerHTML = "";
    const none = await drawn({ ...OFF, attributes: SUMMER, points: [] });
    expect(mainLine(none.root)).toBeNull();
    expect(none.root.querySelector(".plot")).not.toBeNull();
    expect(lastLabel(none.root)).toMatchObject({ value: 30, classes: ["last"] });
  });

  it("does not throw where the chart's own range is not a number", async () => {
    const { root } = await drawn({ ...OFF, attributes: SUMMER, curve: { ...CURVE, design_outdoor: Number.NaN } });
    expect(root.querySelector(".plot")).not.toBeNull();
  });
});
