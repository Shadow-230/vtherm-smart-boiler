// @vitest-environment happy-dom
// I28.5 (docs/en/development/plans/plan-i28-mixing-control.md): a circuit behind a mixing valve the plugin
// runs, on the page and in the VTherm Dashboard's views — the curve card draws its own water and
// its "where we are", the installation's drawing its valve, target, mixed water, command and
// state, a safety close and a valve that does not close plainly; Boiler now's circuits likewise;
// the alarms list and the status name its alarms and reason. Unknown, unavailable and missing
// values, °F, both themes; an installation without a mixing valve looks exactly as before.
import { afterEach, describe, expect, it, vi } from "vitest";
import { boilerNow } from "./boiler-now";
import { SmartBoilerCurve } from "./curve-card";
import { chartFor, chartWith, fixedLine, mixingAsk, mixingLines, mixingWhere } from "./curve";
import { circuitsNow } from "./dashboard-widgets";
import { liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { mixingSettings } from "./mixing";
import { circuitKind, circuitTitle, drawSchematic, schematicView } from "./schematic";
import { SmartBoilerSchematic } from "./schematic-card";
import { alarmList } from "./status";
import type { CircuitInfo, CurveSettings, HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => {
  followUnit(undefined);
  document.body.innerHTML = "";
});

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

const RADIATORS: CircuitInfo = {
  id: "radiators", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: 70, needed: null,
  zones: [{ entity_id: "climate.living", emitter: "radiator" }],
};
const FLOOR: CircuitInfo = {
  id: "floor", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null,
  zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
  mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
};
const STUDIO: CircuitInfo = {
  id: "studio", name: "2", control: "mixing_valve", fixed_temperature: null, max_flow: 40, needed: null,
  zones: [{ entity_id: "climate.studio", emitter: "underfloor" }],
  mixing_target: "fixed", mixing_temperature: 30, mixing_drive: "target",
};

const CURVE: CurveSettings = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false,
};

const ENTITIES = {
  control_state: "sensor.control_state", control: "switch.control", demand_count: "sensor.calling",
  boiler_called: "binary_sensor.called",
};

const installation = (circuits: CircuitInfo[], curve: CurveSettings | null = CURVE): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits, signals: { flame: "binary_sensor.flame", outdoor: "sensor.outdoor" }, weather: null,
    entities: ENTITIES, curve, short_burn_min: 10,
  }) as unknown as Installation;

const FLOOR_NOW = {
  circuit: "floor", drive: "position", target: 32, mixed_water: 31.6, command: 40, read_back: 40,
  state: "regulating", safety: null, valve_not_closing: false, drive_failed: false,
};
const STUDIO_NOW = {
  circuit: "studio", drive: "target", target: 30, mixed_water: 29.8, command: 30, read_back: 30,
  state: "regulating", safety: null, valve_not_closing: false, drive_failed: false,
};

const controlState = (mixing: unknown[] | undefined, extra: Record<string, unknown> = {}) =>
  entity("sensor.control_state", "heating", {
    curve_outdoor: 0, target: 45, ...(mixing ? { mixing_circuits: mixing } : {}), ...extra,
  });

// The main curve's points and a mixing circuit's own, as the plugin would give them.
const MAIN = [[-20, 66], [0, 45], [20, 20]];
const OWN = [[-20, 38], [0, 30], [20, 20]];

function hassWith(states: HassEntity[], extra: Partial<HomeAssistant> = {}, own: unknown = OWN) {
  const asked: Record<string, unknown>[] = [];
  const hass = {
    language: "en",
    locale: { language: "en" },
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    callWS: vi.fn(async (message: Record<string, unknown>) => {
      asked.push(message);
      if (message.type === "vtherm_smart_boiler/curve") {
        return { points: "slope" in message ? own : MAIN, problems: [] };
      }
      return {};
    }),
    callService: vi.fn(),
    ...extra,
  } as unknown as HomeAssistant;
  return { hass, asked };
}

async function settle(element: HTMLElement & { updateComplete: Promise<boolean> }): Promise<void> {
  for (let i = 0; i < 6; i++) {
    await element.updateComplete;
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
}

async function curveCard(circuits: CircuitInfo[], states: HassEntity[], extra: Partial<HomeAssistant> = {}, own: unknown = OWN) {
  const { hass, asked } = hassWith(states, extra, own);
  const card = new SmartBoilerCurve();
  card.hass = hass;
  card.installation = installation(circuits);
  document.body.append(card);
  await settle(card);
  return { card, root: card.shadowRoot as ShadowRoot, asked };
}

describe("the curve card (I28.5)", () => {
  it("draws each mixing circuit's own water dashed in its own colour, with its point and its name", async () => {
    const { root, asked } = await curveCard([RADIATORS, FLOOR, STUDIO], [controlState([FLOOR_NOW, STUDIO_NOW])]);
    // The floor's curve is the plugin's: asked with its slope and shift, its maximum the highest.
    const curves = asked.filter((m) => m.type === "vtherm_smart_boiler/curve");
    expect(curves.filter((m) => "slope" in m)).toEqual([
      expect.objectContaining({ slope: 0.5, shift: 0, hard_min: 10, hard_max: 45 }),
    ]);
    const lines = [...root.querySelectorAll("path.mixing")];
    expect(lines.map((p) => [p.getAttribute("data-circuit"), p.getAttribute("class")])).toEqual([
      ["floor", "mixing c0"],
      ["studio", "mixing c1"],
    ]);
    // The fixed water flat across the chart.
    const flat = lines[1].getAttribute("d") ?? "";
    const ys = [...flat.matchAll(/[ML][\d.]+ ([\d.]+)/g)].map((m) => m[1]);
    expect(new Set(ys).size).toBe(1);
    expect(root.querySelectorAll(".mixing-now")).toHaveLength(2);
    const legend = root.querySelector(".legend")?.textContent ?? "";
    expect(legend).toContain("Floor: its own water");
    expect(legend).toContain("Circuit 2 · mixing valve run by the plugin: fixed 30 °C");
    const where = root.querySelector(".mixing-where")?.textContent?.replace(/\s+/g, " ") ?? "";
    expect(where).toContain("Floor: 32.0 °C");
    expect(where).toContain("Circuit 2 · mixing valve run by the plugin: 30.0 °C");
    const settings = root.querySelector("dl")?.textContent?.replace(/\s+/g, " ") ?? "";
    expect(settings).toContain("slope 0.50 · shift 0.0 °C · up to 45 °C");
    expect(settings).toContain("fixed 30 °C · up to 40 °C");
    expect(root.querySelector(".plot")?.getAttribute("aria-label")).toContain("Floor: 32.0 °C");
  });

  it("looks exactly as before without a mixing valve: nothing more drawn, asked or said", async () => {
    const { card, root, asked } = await curveCard([RADIATORS], [controlState(undefined)]);
    expect(root.querySelectorAll(".mixing, .mixing-now, .mixing-where, .mix-dash")).toHaveLength(0);
    expect(asked.filter((m) => m.type === "vtherm_smart_boiler/curve")).toHaveLength(1);
    expect(asked.some((m) => "hard_max" in m)).toBe(false);
    expect(root.querySelector(".plot")?.getAttribute("aria-label")).toBe("Where we are: 0.0 °C → 45.0 °C");
    expect(card.hasAttribute("dark")).toBe(false);
  });

  it("puts a circuit's point on its own line where Control state does not say its target", async () => {
    // Control switched off: no target, no mixing attribute; the outdoor temperature it would use.
    const off = entity("sensor.control_state", "disabled", { curve_outdoor_now: 0 });
    const { root } = await curveCard([RADIATORS, FLOOR, STUDIO], [off, entity("switch.control", "off")]);
    const where = root.querySelector(".mixing-where")?.textContent?.replace(/\s+/g, " ") ?? "";
    expect(where).toContain("Floor: 30.0 °C"); // its curve at 0 °C
    expect(where).toContain("mixing valve run by the plugin: 30.0 °C"); // its fixed water
  });

  it("says a point not known as a dash, and draws no line it cannot have", async () => {
    // Unavailable: no outdoor temperature, no target; the plugin's answer for the floor wrong.
    const unavailable = entity("sensor.control_state", "unavailable", {});
    const { root } = await curveCard([RADIATORS, FLOOR], [unavailable], {}, [["x", 3], [Number.NaN, 1]]);
    expect(root.querySelectorAll("path.mixing")).toHaveLength(0);
    expect(root.querySelectorAll(".mixing-now")).toHaveLength(0);
    expect(root.querySelector(".mixing-where")?.textContent?.replace(/\s+/g, " ")).toContain("Floor: —");
    // An older plugin, which hands over none of the circuit's settings: no line, no ask.
    const older = { ...FLOOR, mixing_target: undefined, mixing_slope: undefined, mixing_shift: undefined };
    const { root: plain, asked } = await curveCard([RADIATORS, older], [controlState([FLOOR_NOW])]);
    expect(plain.querySelectorAll("path.mixing")).toHaveLength(0);
    expect(asked.some((m) => "slope" in m)).toBe(false);
    expect(plain.querySelectorAll(".mixing-now")).toHaveLength(1); // its target now, from Control state
    expect(plain.querySelector("dl")?.textContent?.replace(/\s+/g, " ")).toContain("Floor — · up to 45 °C");
  });

  it("shows °F where Home Assistant does, and its dark theme's colours", async () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const states = [controlState([{ ...STUDIO_NOW, target: 86, mixed_water: 85 }], { curve_outdoor: 32, target: 113 })];
    const { card, root } = await curveCard([RADIATORS, STUDIO], states, { themes: { darkMode: true } });
    const legend = root.querySelector(".legend")?.textContent ?? "";
    expect(legend).toContain("fixed 86 °F");
    expect(root.querySelector(".mixing-where")?.textContent).toContain("86.0 °F");
    expect(card.hasAttribute("dark")).toBe(true);
  });
});

describe("the curve's arithmetic for a mixing circuit (I28.5)", () => {
  const chart = chartFor(CURVE);

  it("finds the mixing circuits only, in the settings' order, each with its colour and target now", () => {
    const lines = mixingLines(installation([RADIATORS, FLOOR, STUDIO]), controlState([STUDIO_NOW]));
    expect(lines.map((l) => [l.id, l.colour, l.target])).toEqual([
      ["floor", 0, null],
      ["studio", 1, 30],
    ]);
    expect(mixingLines(installation([RADIATORS]), controlState(undefined))).toEqual([]);
  });

  it("asks the plugin for a curve only with its slope, shift and maximum known", () => {
    const settings = mixingSettings(FLOOR)!;
    expect(mixingAsk(settings)).toEqual({ slope: 0.5, shift: 0, hard_min: 10, hard_max: 45 });
    expect(mixingAsk({ ...settings, slope: null })).toBeNull();
    expect(mixingAsk({ ...settings, maximum: null })).toBeNull();
    expect(mixingAsk({ ...settings, maximum: 10 })).toBeNull();
    expect(mixingAsk(mixingSettings(STUDIO)!)).toBeNull();
  });

  it("draws a fixed water flat, never above the circuit's maximum", () => {
    expect(fixedLine(chart, mixingSettings(STUDIO)!)).toEqual([[chart.outdoorFrom, 30], [chart.outdoorTo, 30]]);
    expect(fixedLine(chart, { ...mixingSettings(STUDIO)!, fixed: 55 })?.[0][1]).toBe(40);
    expect(fixedLine(chart, mixingSettings(FLOOR)!)).toBeNull();
  });

  it("puts its point at the house's outdoor temperature: its target now, else its line there", () => {
    expect(mixingWhere(0, 32, null)).toEqual({ outdoor: 0, water: 32 });
    expect(mixingWhere(0, null, [[-20, 38], [20, 20]])).toEqual({ outdoor: 0, water: 29 });
    expect(mixingWhere(null, 32, null)).toBeNull();
    expect(mixingWhere(0, null, null)).toBeNull();
  });

  it("reaches down to a mixing line below the chart, and stays as it was otherwise", () => {
    expect(chartWith(chart, [])).toBe(chart);
    expect(chartWith(chart, [30, 40])).toBe(chart);
    expect(chartWith(chart, [8]).waterFrom).toBe(0);
    expect(chartWith(chart, [Number.NaN])).toBe(chart);
  });
});

function inputs(states: HassEntity[], circuits: CircuitInfo[], language = "en"): LiveInputs {
  return {
    installation: installation(circuits),
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    language,
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
    reasonText: (code) => (code === "mixing_only" ? "Only mixed circuits call: their target plus the margin" : ""),
  };
}

// W31: a circuit takes heat only while the burner burns for heating (the installation's boiler has
// no hot water: its flame alone is heating) and a room in it is open; the rooms are named by the
// circuits, without `calling_zones` as a past moment's samples hold them.
const heating = [
  entity("binary_sensor.called", "on"),
  entity("binary_sensor.flame", "on"),
  entity("sensor.calling", "2", { calling_circuits: ["radiators", "floor"] }),
];

/** The drawing of the old "mode" and "circuits taking water" (W31.3: `drawSchematic` now takes the
 * reading `boilerNow` makes of the states): `heat` the burner heating with the pump running; the
 * circuits in `active` have a room open. */
function drawMode(layout: Installation, mode: "heat", active: Set<string>) {
  const own: Installation = {
    ...layout,
    signals: { ...layout.signals, flame: "binary_sensor.w31_flame", pump_running: "binary_sensor.w31_pump" },
    entities: { ...layout.entities, demand_count: "sensor.w31_calling" },
    circuits: layout.circuits.map((c) => ({ ...c, zones: c.zones.map((z, k) => ({ ...z, entity_id: `${c.id}.${k}` })) })),
  };
  const states = [
    entity("binary_sensor.w31_flame", mode === "heat" ? "on" : "off"),
    entity("binary_sensor.w31_pump", "on"),
    // A circuit with a room open has every kind of device it feeds open (R3 rule 3).
    entity("sensor.w31_calling", String(active.size), {
      calling_circuits: [...active],
      calling_emitters: Object.fromEntries(
        layout.circuits
          .filter((c) => active.has(c.id))
          .map((c) => [c.id, [...new Set(c.zones.map((z) => (z.emitter === "underfloor" ? "floor" : "radiator")))].sort()]),
      ),
    }),
  ];
  const live: LiveInputs = {
    installation: own,
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    language: "en",
    t: (key, values) => localize("en", key, values),
    stateText: (e) => e.state,
  };
  return drawSchematic(layout, boilerNow(live, true));
}

describe("the installation's drawing (I28.5)", () => {
  it("draws a mixing valve the plugin runs as a mixer, named by its own kind", () => {
    expect(circuitKind(FLOOR)).toBe("plugin_valve");
    const t = (key: string, values?: Record<string, string>) => localize("en", key, values);
    expect(circuitTitle("2", "mixing_valve", t)).toBe("Circuit 2 · mixing valve run by the plugin");
    const { paths } = drawMode(installation([RADIATORS, FLOOR]), "heat", new Set(["radiators", "floor"]));
    expect(paths.mix).not.toBe("");
    expect(paths.valveWarn).toBeUndefined();
  });

  it("draws it exactly where and as another mixer is drawn, one to five circuits, every emitter", () => {
    for (let n = 1; n <= 5; n++) {
      for (const zones of [
        [{ entity_id: "climate.a", emitter: "underfloor" }],
        [{ entity_id: "climate.a", emitter: "radiator" }],
        [{ entity_id: "climate.a", emitter: "radiator" }, { entity_id: "climate.b", emitter: "underfloor" }],
      ] as CircuitInfo["zones"][]) {
        const of = (control: CircuitInfo["control"]) =>
          installation(Array.from({ length: n }, (_, k) => ({ ...FLOOR, id: `c${k}`, control, zones })));
        for (const active of [new Set<string>(), new Set(["c0"])]) {
          const mine = drawMode(of("mixing_valve"), "heat", active);
          const other = drawMode(of("separate"), "heat", active);
          expect(mine.paths).toEqual(other.paths);
          expect(mine.circuits.map(({ kind, ...rest }) => [kind, rest])).toEqual(
            other.circuits.map(({ kind, ...rest }) => ["plugin_valve", rest]),
          );
        }
      }
    }
  });

  it("names its target, the mixed water, the valve's position and its state, the mixed water at its valve", () => {
    const view = schematicView(inputs([...heating, controlState([FLOOR_NOW])], [RADIATORS, FLOOR]));
    const floor = view.circuits.find((c) => c.id === "floor");
    expect(floor?.active).toBe(true);
    const block = view.labels.find((l) => l.text === "Floor" && l.detail != null);
    // I29.5: the mixed water stands at its valve, so the words under the circuit leave it out.
    expect(block?.detail).toBe("mixing valve · setpoint 32.0 °C · valve open 40 % · regulating");
    const badge = view.labels.find((l) => l.kind === "value" && l.text === "31.6 °C");
    expect(badge).toMatchObject({ x: floor!.cx - 25 + 17, y: 205, start: true, minor: true });
    expect(view.warnings).toEqual([]);
  });

  it("says its state in short words under the drawing, the whole words in the block's tooltip (F38)", () => {
    const off = { ...FLOOR_NOW, state: "off", command: null };
    const view = schematicView(inputs([...heating, controlState([off])], [RADIATORS, FLOOR]));
    const block = view.labels.find((l) => l.text === "Floor" && l.detail != null);
    // Three lines hold it: "control does not drive it" cut the Polish words at the fourth.
    expect(block?.detail).toBe("mixing valve · setpoint 32.0 °C · not driven");
    expect(block?.full).toBe("mixing valve · setpoint 32.0 °C · mixed 31.6 °C · control does not drive it");
    // A circuit not on a mixing valve run by the plugin keeps one text.
    expect(view.labels.find((l) => l.text === "Radiators" && l.detail != null)?.full).toBeUndefined();
  });

  it("shows a safety close plainly: the valve in the warning's colour, no water taken, its words", () => {
    const hot = { ...FLOOR_NOW, state: "safety", safety: "too_hot", mixed_water: 48, command: 0 };
    const view = schematicView(inputs([...heating, controlState([hot])], [RADIATORS, FLOOR]));
    expect(view.circuits.find((c) => c.id === "floor")?.active).toBe(false);
    expect(view.paths.valveWarn).toBeTruthy();
    expect(view.warnings).toEqual([
      { id: "floor", name: "Floor", text: "valve closed for safety: the mixed water is too hot" },
    ]);
    const lost = { ...FLOOR_NOW, state: "safety", safety: "sensor_lost", mixed_water: null };
    const blind = schematicView(inputs([...heating, controlState([lost])], [RADIATORS, FLOOR]));
    expect(blind.warnings[0].text).toBe("valve closed for safety: the mixed water's sensor is lost");
    expect(blind.labels.find((l) => l.kind === "value" && l.y === 205)?.text).toBe("—");
  });

  it("shows a valve that does not close: still taking water, in the warning's colour", () => {
    const stuck = { ...FLOOR_NOW, state: "safety", safety: "too_hot", valve_not_closing: true };
    const view = schematicView(inputs([...heating, controlState([stuck])], [RADIATORS, FLOOR], "pl"));
    expect(view.circuits.find((c) => c.id === "floor")?.active).toBe(true);
    expect(view.paths.valveWarn).toBeTruthy();
    expect(view.warnings[0].text).toBe("zawór się nie zamyka: woda kotła ograniczona do najwyższej temperatury tego obiegu");
  });

  it.each(["too_hot", "sensor_lost"])(
    "does not draw a controller that takes no low enough value (%s) closed: water still taken, still in the warning's colour, its own words",
    (safety) => {
      // W41: the safety asks to close, but the controller's lowest is above the circuit's highest:
      // nothing is closed. The drawing shows the circuit taking water — never "closed for safety" —
      // and still asks for attention.
      const stuck = { ...FLOOR_NOW, drive: "target", state: "no_value", safety, mixed_water: safety === "too_hot" ? 48 : null };
      const floor = { ...FLOOR, mixing_drive: "target" as const };
      const view = schematicView(inputs([...heating, controlState([stuck])], [RADIATORS, floor]));
      expect(view.circuits.find((c) => c.id === "floor")?.active).toBe(true);
      expect(view.paths.valveWarn).toBeTruthy();
      expect(view.warnings).toHaveLength(1);
      expect(view.warnings[0].text).toBe("the controller takes no value up to the circuit's highest temperature");
      expect(view.warnings[0].text).not.toMatch(/closed/);
      const pl = schematicView(inputs([...heating, controlState([stuck])], [RADIATORS, floor], "pl"));
      expect(pl.warnings[0].text).toBe("sterownik nie przyjmuje żadnej wartości do najwyższej temperatury obiegu");
      const now = circuitsNow(inputs([...heating, controlState([stuck])], [RADIATORS, floor]));
      expect(now.find((c) => c.id === "floor")?.warning).toBe(
        "the controller takes no value up to the circuit's highest temperature",
      );
    },
  );

  it("still draws a real safety close closed beside a controller that takes no value", () => {
    const closed = { ...FLOOR_NOW, state: "safety", safety: "too_hot", mixed_water: 48, command: 0 };
    const stuck = { ...STUDIO_NOW, state: "no_value", safety: "too_hot" };
    const calling = [
      entity("binary_sensor.called", "on"),
      entity("binary_sensor.flame", "on"),
      entity("sensor.calling", "3", { calling_circuits: ["radiators", "floor", "studio"] }),
    ];
    const view = schematicView(inputs([...calling, controlState([closed, stuck])], [RADIATORS, FLOOR, STUDIO]));
    expect(view.circuits.find((c) => c.id === "floor")?.active).toBe(false);
    expect(view.circuits.find((c) => c.id === "studio")?.active).toBe(true);
    expect(view.warnings.map((w) => w.id).sort()).toEqual(["floor", "studio"]);
  });

  it("names its setting where Control state says nothing, and puts no value at its valve", () => {
    const view = schematicView(inputs([], [RADIATORS, STUDIO]));
    expect(view.labels.find((l) => l.text === "Circuit 2")?.detail).toBe("mixing valve · setpoint 30 °C");
    expect(view.labels.filter((l) => l.kind === "value" && l.y === 205)).toEqual([]);
  });

  it("leaves the value beside the valve out with four or five circuits: the name's block says it", () => {
    const many = [RADIATORS, FLOOR, { ...STUDIO, id: "a" }, { ...STUDIO, id: "b" }];
    const view = schematicView(inputs([...heating, controlState([FLOOR_NOW])], many));
    expect(view.labels.filter((l) => l.kind === "value" && l.y === 205)).toEqual([]);
    expect(view.labels.find((l) => l.text === "Floor")?.detail).toContain("mixed 31.6 °C");
  });

  it("lists the warning under the drawing, and the drive's words in a narrow card's list", async () => {
    const hot = { ...FLOOR_NOW, state: "safety", safety: "too_hot", mixed_water: 48, command: 0 };
    const { hass } = hassWith([...heating, controlState([hot])]);
    const card = new SmartBoilerSchematic();
    card.hass = hass;
    card.installation = installation([RADIATORS, FLOOR]);
    document.body.append(card);
    await card.updateComplete;
    const root = card.shadowRoot as ShadowRoot;
    expect(root.querySelector(".warnings")?.getAttribute("role")).toBe("status");
    expect(root.querySelector(".warnings li .mark")?.getAttribute("aria-hidden")).toBe("true");
    expect(root.querySelector(".warnings li span:not(.mark)")?.textContent).toBe(
      "Floor: valve closed for safety: the mixed water is too hot",
    );
    expect(root.querySelector("path.valve.warn")).not.toBeNull();
    const item = root.querySelector(".circuits li.mixing .detail")?.textContent ?? "";
    expect(item).toBe("mixing valve · setpoint 32.0 °C · mixed 48.0 °C · valve open 0 %");
    // Bare, in Boiler now: the widget's own circuits say it.
    card.bare = true;
    await card.updateComplete;
    expect(root.querySelector(".warnings")).toBeNull();
  });

  it("draws nothing of a mixing valve without one", async () => {
    const { hass } = hassWith([...heating, controlState(undefined)]);
    const card = new SmartBoilerSchematic();
    card.hass = hass;
    card.installation = installation([RADIATORS]);
    document.body.append(card);
    await card.updateComplete;
    const root = card.shadowRoot as ShadowRoot;
    expect(root.querySelectorAll(".warnings, path.valve.warn, li.mixing, .detail")).toHaveLength(0);
    expect(schematicView(inputs(heating, [RADIATORS])).warnings).toEqual([]);
  });
});

describe("Boiler now's circuits (I28.5)", () => {
  it("say the mixing valve's target and state, and a warning plainly; nothing more elsewhere", () => {
    const stuck = { ...FLOOR_NOW, valve_not_closing: true };
    const now = circuitsNow(inputs([...heating, controlState([stuck])], [RADIATORS, FLOOR]));
    expect(now[0]).not.toHaveProperty("warning");
    // I29.4: its kind and its valve's state in words, its water as figures, its own curve.
    expect(now[1].fed).toBe("mixing valve · regulating");
    expect(now[1].figures).toEqual([
      { key: "mixed", value: "31.6 °C" },
      { key: "setpoint", value: "32.0 °C" },
    ]);
    expect(now[1].setting).toBe("its own curve: slope 0.50 · shift 0.0 °C · up to 45 °C");
    expect(now[0].setting).toBe("the main curve: slope 1.20 · shift 0.0 °C");
    expect(now[1].warning).toMatch(/^the valve does not close/);
    const failed = circuitsNow(inputs([controlState([{ ...FLOOR_NOW, drive_failed: true }])], [RADIATORS, FLOOR]));
    expect(failed[1].warning).toBe("the last command to the valve did not go through");
  });
});

describe("the alarms and the status (I28.5)", () => {
  const ALARMS = ["alarm_mixed_water_too_hot", "alarm_mixed_sensor_lost", "alarm_mixing_valve_not_closing"];

  it("list the three mixing alarms as alarms, active first; unknown while they cannot be judged", () => {
    const entities = Object.fromEntries(ALARMS.map((key) => [key, `binary_sensor.${key}`]));
    const states = {
      "binary_sensor.alarm_mixed_water_too_hot": entity("binary_sensor.alarm_mixed_water_too_hot", "on"),
      "binary_sensor.alarm_mixed_sensor_lost": entity("binary_sensor.alarm_mixed_sensor_lost", "unavailable"),
      "binary_sensor.alarm_mixing_valve_not_closing": entity("binary_sensor.alarm_mixing_valve_not_closing", "off"),
    };
    expect(alarmList(entities, states).map((a) => [a.key, a.severity])).toEqual([
      ["alarm_mixed_water_too_hot", "alarm"],
      ["alarm_mixed_sensor_lost", "unknown"],
      ["alarm_mixing_valve_not_closing", "clear"],
    ]);
  });

  it("say the reason that only mixed circuits call, in the plugin's own words", () => {
    const state = controlState([FLOOR_NOW], { reasons: ["mixing_only", "outdoor_sensor"] });
    const detail = liveView(inputs([state], [RADIATORS, FLOOR])).status.detail;
    // A reason without a text of its own: the plugin's written text instead.
    expect(detail).toBe("");
    const told = liveView({
      ...inputs([state], [RADIATORS, FLOOR]),
      reasonText: (code) => ({ mixing_only: "Only mixed circuits call", outdoor_sensor: "Outdoor sensor" })[code] ?? "",
    }).status.detail;
    expect(told).toBe("Only mixed circuits call, Outdoor sensor");
  });
});
