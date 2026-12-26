// @vitest-environment happy-dom
// The Overview's widgets drawn in the SDK's fake dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD3), with only what the dashboard gives them: all well, an alarm
// above a warning with its "Why?", the check points, "—" for a missing value, and no card of
// their own — the dashboard draws it.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it, vi } from "vitest";
import enPlugin from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import plPlugin from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { alarmsOf, counts, summaryOf, type AlarmsView, type CheckPoint } from "./alarms";
import { circuitsNow, DashboardAlarms, DashboardBoilerNow, DashboardCurve, DashboardDay } from "./dashboard-widgets";
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, DAY_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { pickedId } from "./format";
import { localize } from "./localize";
import { modulationNow } from "./modulation";
import { viewBoxOf } from "./schematic";
import { watchedEntities } from "./timeline";
import { drawingSize, WIDGET_SCALE } from "./schematic-card";
import type { Installation } from "./types";
import { followUnit } from "./units";

const ENTITIES = {
  connection: "binary_sensor.boiler_signals",
  alarm_pressure_low: "binary_sensor.boiler_pressure_low",
  long_burn: "binary_sensor.boiler_long_burn",
  control_state: "sensor.boiler_control_state",
  curve_water_now: "sensor.boiler_curve_water_now",
};

const INSTALLATION = {
  entry_id: "abc",
  title: "Boiler",
  entities: ENTITIES,
  signals: {
    flame: "binary_sensor.otgw_flame",
    flow: "sensor.otgw_flow",
    return: "sensor.otgw_return",
    modulation: "sensor.otgw_modulation",
    pressure: "sensor.otgw_pressure",
    dhw_active: "binary_sensor.otgw_dhw",
  },
  boiler: { type: null, dhw: "combi", condensing: true },
  circuits: [],
  weather: null,
} as unknown as Installation;

function checks(over: Partial<Record<string, Partial<CheckPoint>>> = {}): CheckPoint[] {
  return ["link", "signals", "boiler_fault", "pressure", "control", "verdict"].map((key) => ({
    key,
    state: "ok",
    codes: [],
    value: null,
    ...over[key],
  }));
}

const ALL_WELL: AlarmsView = {
  alarms: [],
  unknown: [],
  shortfalls: {},
  checks: checks({ pressure: { value: 1.5 }, control: { codes: ["heating"] }, verdict: { codes: ["fine"] } }),
};

const ALARM_AND_WARNING: AlarmsView = {
  alarms: [
    {
      key: "alarm_pressure_low",
      level: "alarm",
      entity_id: ENTITIES.alarm_pressure_low,
      reason: null,
      finding: null,
      limit: 0.8,
      since: 1764990000,
      why: { facts: [["flow", 42, "temperature"]], rows: [] },
    },
    {
      key: "long_burn",
      level: "warning",
      entity_id: ENTITIES.long_burn,
      reason: null,
      finding: "water_too_cool",
      limit: null,
      since: null,
      why: null,
    },
  ],
  unknown: ["alarm_pressure_falling"],
  shortfalls: {},
  checks: checks({ pressure: { state: "problem", value: 0.5, codes: ["alarm_pressure_low"] } }),
};

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** The dashboard's Overview with the plugin's widgets, the plugin answering with `answer`. */
function overview(answer: (message: Readonly<Record<string, unknown>>) => unknown, language = "en") {
  const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  host.hass.setLanguage(language);
  const asked: string[] = [];
  host.hass.setWebSocketHandler((message) => {
    asked.push(String(message.type));
    return answer(message);
  });
  const widget = (tag: string): PlacedEntry => {
    const found = host.resolved("global_widget").find((entry) => (entry.contribution as { component: string }).component === tag);
    if (!found) throw new Error(tag);
    return found;
  };
  async function show<T extends HTMLElement>(tag: string, narrow = false): Promise<{ element: T; root: ShadowRoot }> {
    const element = (await host.render(widget(tag), { narrow })) as unknown as T & { updateComplete: Promise<unknown> };
    await settle();
    await element.updateComplete;
    return { element, root: element.shadowRoot as ShadowRoot };
  }
  return { host, asked, show };
}

function answering(view: AlarmsView | (() => never), installation: Installation = INSTALLATION) {
  return (message: Readonly<Record<string, unknown>>) => {
    if (message.type === "vtherm_smart_boiler/alarms") return typeof view === "function" ? view() : view;
    if (message.type === "vtherm_smart_boiler/installation") return installation;
    throw { code: "unknown_command", message: String(message.type) };
  };
}

/** No card, border or box of a widget's own: the dashboard draws them. */
function noBoxOfItsOwn(root: ShadowRoot): void {
  expect(root.querySelector("ha-card")).toBeNull();
  expect(root.querySelector(".card")).toBeNull();
}

describe("the alarms' answer", () => {
  it("is read whole, else told as incomplete", () => {
    expect(alarmsOf(ALL_WELL)).toEqual(ALL_WELL);
    expect(() => alarmsOf({ alarms: [] })).toThrow("unknown");
    expect(() => alarmsOf({ alarms: [{ key: "x", level: "loud" }], unknown: [], checks: [] })).toThrow("alarms");
  });

  it("keeps what each unknown trend lacks, and leaves out a wrong one (I31.10)", () => {
    const short = { window: "recent", samples: 7, needed: 15, hours: 72 };
    const base = { ...ALL_WELL, unknown: ["alarm_pressure_falling", "alarm_hysteresis_drift"] };
    const read = (shortfalls: unknown) => alarmsOf({ ...base, shortfalls }).shortfalls;
    expect(read({ alarm_pressure_falling: short })).toEqual({ alarm_pressure_falling: short });
    // A plugin from before sends none; a wrong part is no list of them.
    const { shortfalls: _none, ...before } = base;
    expect(alarmsOf(before).shortfalls).toEqual({});
    expect(read([short])).toEqual({});
    expect(read(null)).toEqual({});
    // Negative: one for an alarm that is not unknown; a wrong window; counts that are no whole
    // numbers; needing no more than it has; hours that are no number.
    expect(read({ alarm_frequent_starts: short })).toEqual({});
    expect(read({ alarm_pressure_falling: { ...short, window: "week" } })).toEqual({});
    expect(read({ alarm_pressure_falling: { ...short, samples: true } })).toEqual({});
    expect(read({ alarm_pressure_falling: { ...short, needed: 1.5 } })).toEqual({});
    expect(read({ alarm_pressure_falling: { ...short, needed: 7 } })).toEqual({});
    expect(read({ alarm_pressure_falling: { ...short, hours: "72" } })).toEqual({});
    expect(read({ alarm_pressure_falling: { ...short, hours: -24 } })).toEqual({});
    // A good one beside a wrong one is kept.
    const both = read({ alarm_pressure_falling: short, alarm_hysteresis_drift: { ...short, samples: -1 } });
    expect(both).toEqual({ alarm_pressure_falling: short });
  });

  it("is summed up: all well only when nothing is on, wrong or unknown", () => {
    expect(summaryOf(ALL_WELL)).toBe("well");
    expect(counts(ALARM_AND_WARNING)).toEqual({ alarms: 1, warnings: 1 });
    expect(summaryOf(ALARM_AND_WARNING)).toBe("alarm");
    expect(summaryOf({ ...ALARM_AND_WARNING, alarms: ALARM_AND_WARNING.alarms.slice(1) })).toBe("warning");
    expect(summaryOf({ ...ALL_WELL, checks: checks({ link: { state: "problem" } }) })).toBe("attention");
    expect(summaryOf({ ...ALL_WELL, checks: checks({ verdict: { state: "unknown" } }) })).toBe("unknown");
    expect(summaryOf({ ...ALL_WELL, unknown: ["alarm_pressure_falling"] })).toBe("unknown");
    expect(summaryOf({ ...ALL_WELL, checks: checks({ boiler_fault: { state: "not_set_up" } }) })).toBe("well");
  });
});

describe("the alarms and warnings widget", () => {
  it("says everything works as it should, in the user's language, with the check points", async () => {
    const { show, asked } = overview(answering(ALL_WELL), "pl");
    const { element, root } = await show<DashboardAlarms>(ALARMS_WIDGET_TAG);
    expect(element).toBeInstanceOf(DashboardAlarms);
    expect(asked).toEqual(["vtherm_smart_boiler/alarms"]);
    expect(root.querySelector("h3")?.textContent).toBe("Kocioł: alarmy i ostrzeżenia");
    const summary = root.querySelector(".summary");
    expect(summary?.classList.contains("well")).toBe(true);
    expect(summary?.textContent).toContain("Wszystko działa jak należy");
    expect(root.querySelectorAll(".alarm")).toHaveLength(0);
    const checkLabels = [...root.querySelectorAll(".check .label")].map((label) => label.textContent);
    expect(checkLabels).toEqual([
      "Łączność z kotłem", "Sygnały", "Usterka kotła", "Ciśnienie wody", "Sterowanie", "Diagnoza kotła",
    ]);  // prettier-ignore
    expect(root.textContent).toContain("1,5 bar");
    noBoxOfItsOwn(root);
  });

  it("shows an alarm above a warning, each unfolding to why", async () => {
    const { show } = overview(answering(ALARM_AND_WARNING));
    const { element, root } = await show<DashboardAlarms>(ALARMS_WIDGET_TAG, true);
    const summary = root.querySelector(".summary");
    expect(summary?.classList.contains("alarm")).toBe(true);
    expect(summary?.textContent).toContain("Alarms: 1 · Warnings: 1");
    const rows = [...root.querySelectorAll("li.alarm")];
    expect(rows.map((row) => row.getAttribute("data-key"))).toEqual(["alarm_pressure_low", "long_burn"]);
    expect(rows.map((row) => row.querySelector(".chip")?.textContent?.trim())).toEqual(["Alarm", "Warning"]);
    expect(root.textContent).toContain("Cannot be judged now");

    // "Why?" unfolds in place: what it watches, its limit's time, its evidence; folds again.
    const why = rows[0].querySelector("button.why") as HTMLButtonElement;
    expect(why.getAttribute("aria-expanded")).toBe("false");
    expect(root.querySelector(".why-part")).toBeNull();
    why.click();
    await element.updateComplete;
    expect(why.getAttribute("aria-expanded")).toBe("true");
    const part = root.querySelector(`#${why.getAttribute("aria-controls")}`);
    expect(part?.textContent).toContain("On since");
    expect(part?.textContent).toContain("42.0 °C");
    why.click();
    await element.updateComplete;
    expect(root.querySelector(".why-part")).toBeNull();

    // The warning's finding, in words.
    (rows[1].querySelector("button.why") as HTMLButtonElement).click();
    await element.updateComplete;
    expect(root.querySelector(".why-part")?.textContent?.length).toBeGreaterThan(0);
    // The pressure's check point names its value and its alarm.
    const pressure = [...root.querySelectorAll(".check")][3];
    expect(pressure.querySelector(".mark")?.classList.contains("problem")).toBe(true);
    expect(pressure.textContent).toContain("0.5 bar");
    noBoxOfItsOwn(root);
  });

  it("says in its summary which check point needs a look and what it found, else which cannot be checked", async () => {
    // I31.2 (the owner, 2026-12-11): never just "a check point needs a look".
    const worth: AlarmsView = {
      ...ALL_WELL,
      unknown: ["alarm_pressure_falling"],
      checks: checks({
        pressure: { value: 1.5 },
        control: { codes: ["heating"] },
        verdict: { state: "problem", codes: ["worth_a_look", "frequent_starts", "start_loss_high"] },
      }),
    };
    const backend: Record<string, string> = {
      "component.vtherm_smart_boiler.entity.sensor.verdict.state.worth_a_look": "Warto się przyjrzeć",
      "component.vtherm_smart_boiler.entity.sensor.verdict.state_attributes.reasons.state.frequent_starts": "Częste starty",
      "component.vtherm_smart_boiler.entity.sensor.verdict.state_attributes.reasons.state.start_loss_high":
        "Dużo paliwa traconego na starty",
    };
    const { element, root } = await show(worth, "pl");
    (element as unknown as { texts: (key: string) => string }).texts = (key) => backend[key] ?? "";
    await element.updateComplete;
    const summary = root.querySelector(".summary");
    expect(summary?.classList.contains("attention")).toBe(true);
    expect(summary?.textContent).toContain(
      "Brak alarmów i ostrzeżeń — wymaga uwagi: Diagnoza kotła (Warto się przyjrzeć: Częste starty, Dużo paliwa traconego na starty)",
    );
    const verdict = root.querySelector('.check[data-key="verdict"]');
    expect(verdict?.textContent).toContain("Warto się przyjrzeć: Częste starty, Dużo paliwa traconego na starty");

    // Two check points, each named; a problem of the signals by the signals it names.
    const two = await show({ ...worth, checks: checks({ signals: { state: "problem", codes: ["flame"] }, verdict: { state: "problem", codes: ["worth_a_look"] } }) });
    expect(two.root.querySelector(".summary")?.textContent).toMatch(
      /No alarm or warning — needs a look: Signals \(flame\); Boiler diagnosis \(worth_a_look\)/,
    );

    // Nothing wrong, a check point not known: it is named; alarms alone not judged keep the
    // summary as it was, their list right below.
    const unknown = await show({ ...ALL_WELL, checks: checks({ verdict: { state: "unknown" }, pressure: { state: "unknown" } }) });
    expect(unknown.root.querySelector(".summary")?.textContent).toContain(
      "No alarm or warning — cannot be checked now: Water pressure, Boiler diagnosis",
    );
    const alarmsOnly = await show({ ...ALL_WELL, unknown: ["alarm_pressure_falling"] });
    expect(alarmsOnly.root.querySelector(".summary")?.textContent).toContain("some things cannot be checked now");

    // I31.10 (the owner, 2026-12-13): each trend says which window lacks how many.
    const lacking: AlarmsView = {
      ...ALL_WELL,
      unknown: ["alarm_frequent_starts", "alarm_hysteresis_drift", "alarm_pressure_falling"],
      shortfalls: {
        alarm_pressure_falling: { window: "recent", samples: 7, needed: 15, hours: 72 },
        alarm_hysteresis_drift: { window: "baseline", samples: 4, needed: 10, hours: null },
      },
    };
    const english = (await show(lacking)).root.textContent ?? "";
    expect(english).toContain("still readings in the last 72 h: 7, needed: 15");
    expect(english).toContain("burner pauses while asked, 4 to 8 days ago: 4, needed: 10");
    const polish = (await show(lacking, "pl")).root.textContent ?? "";
    expect(polish).toContain("spokojne odczyty z ostatnich 72 h: 7, potrzeba: 15");
    expect(polish).toContain("przerwy palnika w trakcie wezwania sprzed 4–8 dni: 4, potrzeba: 10");

    async function show(view: AlarmsView, language = "en") {
      const { show: render } = overview(answering(view), language);
      return render<DashboardAlarms>(ALARMS_WIDGET_TAG);
    }
  });

  it("shows its title and a spinner while it waits, and asks again only when the plugin's alarms change", async () => {
    let release: (view: AlarmsView) => void = () => {};
    const { show, asked, host } = overview((message) =>
      message.type === "vtherm_smart_boiler/alarms" ? new Promise((done) => (release = done)) : INSTALLATION,
    );
    host.hass.setEntity({ entity_id: ENTITIES.alarm_pressure_low, platform: PLUGIN_ID });
    host.hass.setState(ENTITIES.alarm_pressure_low, "off");
    const { element, root } = await show<DashboardAlarms>(ALARMS_WIDGET_TAG);
    expect(root.querySelector("h3")).not.toBeNull();
    expect(root.querySelector("ha-spinner")).not.toBeNull();
    release(ALL_WELL);
    await settle();
    await element.updateComplete;
    expect(root.querySelector("ha-spinner")).toBeNull();
    expect(asked).toHaveLength(1);

    element.hass = { ...host.hass } as typeof element.hass; // another state elsewhere
    await element.updateComplete;
    await settle();
    expect(asked).toHaveLength(1);
    host.hass.setState(ENTITIES.alarm_pressure_low, "on");
    element.hass = { ...host.hass } as typeof element.hass;
    await element.updateComplete;
    await settle();
    expect(asked).toHaveLength(2);
    release(ALARM_AND_WARNING);
    await settle();
    await element.updateComplete;
    expect(root.querySelectorAll("li.alarm")).toHaveLength(2);
  });

  it("says when the plugin is not running, and tells an error as one", async () => {
    const stopped = overview(answering(() => {
      throw { code: "not_running", message: "Smart Boiler is not running" };
    }));
    const { root } = await stopped.show<DashboardAlarms>(ALARMS_WIDGET_TAG);
    expect(root.textContent).toContain("Smart Boiler is not running");
    const failed = overview(answering(() => {
      throw { code: "unknown_error", message: "boom" };
    }));
    const shown = await failed.show<DashboardAlarms>(ALARMS_WIDGET_TAG);
    expect(shown.root.querySelector('[role="alert"]')?.textContent).toContain("boom");
  });
});

/** Two circuits: one without a name of its own, straight from the boiler, with a room a parent
 * thermostat drives twice and another; the other a thermostatic valve's floor, with a room that
 * is on both circuits. The plugin's "Calling for heat" names one of the parent's thermostats. */
const DEMAND = "sensor.boiler_demand";
const WITH_CIRCUITS = {
  ...INSTALLATION,
  entities: { ...ENTITIES, demand_count: DEMAND },
  circuits: [
    {
      id: "1", name: "1", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
      zones: [
        { entity_id: "climate.living_a", emitter: "radiator" },
        { entity_id: "climate.living_b", emitter: "radiator" },
        { entity_id: "climate.bedroom", emitter: "radiator" },
        { entity_id: "climate.bathroom", emitter: "radiator" },
      ],
    },
    {
      id: "2", name: "Floor", control: "passive_fixed", fixed_temperature: 35, max_flow: null, needed: null,
      zones: [{ entity_id: "climate.bathroom", emitter: "underfloor" }],
    },
  ],
  room_names: {
    "climate.living_a": "Living room",
    "climate.living_b": "Living room",
    "climate.bedroom": "Bedroom",
    "climate.bathroom": "Bathroom",
  },
} as unknown as Installation; // prettier-ignore

/** The values shown, by key. */
function valuesOf(root: ShadowRoot): Record<string, string | undefined> {
  return Object.fromEntries(
    [...root.querySelectorAll(".pair")].map((row) => [row.getAttribute("data-key"), row.querySelector("dd")?.textContent?.trim()]),
  );
}

/** Each group's keys, by group. */
function groupsOf(root: ShadowRoot): Record<string, (string | null)[]> {
  return Object.fromEntries(
    [...root.querySelectorAll(".group")].map((group) => [
      group.getAttribute("data-group"),
      [...group.querySelectorAll(".pair")].map((row) => row.getAttribute("data-key")),
    ]),
  );
}

describe("the Boiler now widget", () => {
  it("shows the installation's drawing beside the boiler's values, grouped, with the alarms' line", async () => {
    const { show, host } = overview(answering(ALARM_AND_WARNING));
    host.hass.setState("binary_sensor.otgw_flame", "on");
    host.hass.setState("sensor.otgw_flow", "45.0", { unit_of_measurement: "°C" });
    host.hass.setState("sensor.otgw_return", "38.0", { unit_of_measurement: "°C" });
    host.hass.setState("sensor.otgw_modulation", "35");
    host.hass.setState("sensor.otgw_pressure", "1.5", { unit_of_measurement: "bar" });
    host.hass.setState("binary_sensor.otgw_dhw", "off");
    host.hass.setState(ENTITIES.curve_water_now, "41.0", { unit_of_measurement: "°C" });
    const { element, root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect(element).toBeInstanceOf(DashboardBoilerNow);
    expect(root.querySelector("h3")?.textContent).toBe("Boiler now");
    expect(root.textContent).toContain("The burner is lit");
    expect(valuesOf(root)).toEqual({
      modulation: "35 %",
      curve: "41.0 °C",
      flow: "45.0 °C",
      return: "38.0 °C",
      pressure: "1.5 bar",
      hot_water: "Not now",
    });
    expect(groupsOf(root)).toEqual({
      boiler: ["modulation", "curve"],
      water: ["flow", "return", "pressure", "hot_water"],
      outside: [],
    });
    expect([...root.querySelectorAll(".group h4")].map((h) => h.textContent)).toEqual(["Boiler", "Water", "Outdoor"]);
    expect(root.querySelector('[data-group="boiler"] .alarms-line')?.textContent?.replace(/\s+/g, " ")).toContain("Alarms: 1 · Warnings: 1");
    // Broken only between its parts, never inside one ("Warnings: / 1").
    expect([...root.querySelectorAll(".alarms-line .nobreak")].map((s) => s.textContent)).toEqual(["Alarms: 1 ·", "Warnings: 1"]);
    // The page's own schematic, without its box, its heading or its list of circuits: the card
    // names the circuits itself.
    const schematic = root.querySelector(".now > .drawing > vtherm-smart-boiler-schematic") as HTMLElement & {
      installation: unknown;
    };
    expect(schematic.installation).toBe(INSTALLATION);
    for (const attribute of ["plain", "bare"]) expect(schematic.hasAttribute(attribute)).toBe(true);
    // Larger than on the page, so its words read; its values at least 10 px on a phone.
    expect((schematic as unknown as { scale: number }).scale).toBe(WIDGET_SCALE);
    expect(schematic.getAttribute("style")).toContain("--sb-value-min: 10px");
    // No circuits, no group for them; the instalation's own widget is gone.
    expect(root.querySelector('[data-group="circuits"]')).toBeNull();
    noBoxOfItsOwn(root);
  });

  it("lays the drawing and the groups side by side on a wide card, one under the other on a phone", async () => {
    const { show } = overview(answering(ALL_WELL));
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG, true);
    // The drawing's column: the drawing's size in the widget, at least 500 px for the schematic to
    // name its circuits on the drawing (no circuit: a narrow box), at most 820 px — the page's size
    // for two or three circuits (the owner, 2026-12-13: the same as the dashboard's tab).
    // No circuit: a narrow box, 580 px wide at the page's scale — above the 500 the names need.
    const narrow = Math.max(500, Math.ceil(drawingSize(viewBoxOf(INSTALLATION), WIDGET_SCALE).width));
    expect(narrow).toBe(580);
    expect((root.querySelector(".now") as HTMLElement).getAttribute("style")).toContain(`--sb-drawing: ${narrow}px`);
    for (const [count, width] of [
      [2, Math.ceil(drawingSize(viewBoxOf(WITH_CIRCUITS), WIDGET_SCALE).width)],
      [5, 820],
    ] as const) {
      const circuits = Array.from({ length: count }, (_, i) => ({ ...WITH_CIRCUITS.circuits[0], id: `c${i}`, name: `C${i}` }));
      const many = overview(answering(ALL_WELL, { ...WITH_CIRCUITS, circuits } as Installation));
      const shown = await many.show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
      expect((shown.root.querySelector(".now") as HTMLElement).getAttribute("style")).toContain(`--sb-drawing: ${width}px`);
    }
    expect(drawingSize(viewBoxOf(WITH_CIRCUITS), WIDGET_SCALE).width).toBeGreaterThan(500);
    const css = String(DashboardBoilerNow.styles);
    expect(css).toMatch(/:host \{[^}]*container: sb-now \/ inline-size/);
    expect(css).toMatch(/\.now \{[^}]*grid-template-columns: minmax\(0, 1fr\)/);
    expect(css).toMatch(/@container sb-now \(min-width: 1300px\) \{\s*\.now \{[^}]*grid-template-columns: minmax\(0, var\(--sb-drawing, 500px\)\) minmax\(0, 1fr\)/);
    // A value never breaks across lines, nor runs out of its card: it ends with an ellipsis.
    expect(css).toMatch(/dd \{[^}]*white-space: nowrap;[^}]*overflow: hidden;[^}]*text-overflow: ellipsis/);
    // The three groups in a grid of their own, none of its columns left empty; the circuits under it.
    expect(css).toMatch(/\.groups \{[^}]*grid-template-columns: repeat\(auto-fit, minmax\(min\(100%, 220px\), 1fr\)\)/);
    expect(root.querySelector(".facts > .groups > [data-group=\"boiler\"]")).not.toBeNull();
  });

  it("shows the setpoint sent beside the curve's water, and why they differ", async () => {
    const entities = { ...ENTITIES, control_setpoint: "sensor.boiler_control_setpoint" };
    const curve = { ramp_k_per_min: 1 };
    const { show, host } = overview(answering(ALL_WELL, { ...INSTALLATION, entities, curve } as unknown as Installation), "pl");
    host.hass.setState(ENTITIES.curve_water_now, "45.6", { unit_of_measurement: "°C" });
    host.hass.setState(entities.control_setpoint, "unknown", { requested: 33.5, read_back: 33 });
    host.hass.setState(ENTITIES.control_state, "heating", { heating_on: true, target: 45.6, reasons: ["outdoor_sensor", "demand", "ramp"] });
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect(valuesOf(root)).toMatchObject({ curve: "45,6 °C", sent: "33,5 °C" });
    expect(groupsOf(root).boiler).toEqual(["curve", "sent", "modulation"]);
    expect(root.querySelector('[data-key="sent"] dt')?.textContent).toBe("Nastawa wysłana do kotła");
    expect(root.querySelector("[data-sent-why]")?.textContent).toBe("Nastawa dochodzi do 45,6 °C stopniowo, najwyżej o 1,0 °C na minutę.");
  });

  it("shows no setpoint sent while control does not run", async () => {
    const entities = { ...ENTITIES, control_setpoint: "sensor.boiler_control_setpoint" };
    const { show, host } = overview(answering(ALL_WELL, { ...INSTALLATION, entities } as unknown as Installation));
    host.hass.setState(entities.control_setpoint, "unknown", { requested: 33.5 });
    host.hass.setState(ENTITIES.control_state, "disabled", { reasons: ["control_off"] });
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect("sent" in valuesOf(root)).toBe(false);
    expect(root.querySelector("[data-sent-why]")).toBeNull();
  });

  it("shows — for a value it cannot read, never 0, and leaves out what is not set up", async () => {
    const { show, host } = overview(answering(ALL_WELL));
    host.hass.setState("sensor.otgw_flow", "unavailable");
    host.hass.setState("sensor.otgw_pressure", "unknown");
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    const values = valuesOf(root);
    expect(values.flow).toBe("—");
    expect(values.pressure).toBe("—");
    expect(values.modulation).toBe("—");
    expect(values.hot_water).toBe("—");
    expect(Object.values(values)).not.toContain("0");
    expect("outdoor" in values).toBe(false); // no outdoor sensor or weather picked
    expect("rooms" in values).toBe(false); // no "Calling for heat" sensor in the installation
    expect(root.querySelector(".alarms-line")?.textContent).toContain("No alarm or warning");
  });

  it("names each circuit, how it is fed, whether it takes heat, and its rooms, those calling marked", async () => {
    const { show, host } = overview(answering(ALL_WELL, WITH_CIRCUITS), "pl");
    // A circuit takes the heating water only while the burner burns for heating (the flame on,
    // hot water reported off) and a room device in it is open.
    host.hass.setState("binary_sensor.otgw_flame", "on");
    host.hass.setState("binary_sensor.otgw_dhw", "off");
    host.hass.setState(DEMAND, "1", { calling_zones: ["climate.living_b"], calling_circuits: ["1"] });
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    const circuits = [...root.querySelectorAll('[data-group="circuits"] li.circuit')];
    expect(root.querySelector('[data-group="circuits"] h4')?.textContent).toBe("Obiegi");
    expect(circuits.map((c) => c.querySelector("strong")?.textContent)).toEqual(["Obieg 1", "Floor"]);
    expect(circuits.map((c) => c.querySelector(".muted.small")?.textContent)).toEqual(["prosto z kotła", "zawór termostatyczny 35 °C"]);
    // W31: the second circuit is not named by the rooms calling: no room the plugin sees takes heat.
    expect(circuits.map((c) => c.querySelector(".pill")?.textContent?.trim())).toEqual([
      "bierze ciepło",
      localize("pl", "schematic.no_room_takes_heat"),
    ]);
    expect(localize("pl", "schematic.no_room_takes_heat")).not.toBe("schematic.no_room_takes_heat");
    expect(circuits[0].classList.contains("on")).toBe(true);
    // The parent's two thermostats are one room, calling since one of them calls.
    const rooms = [...circuits[0].querySelectorAll(".rooms li")];
    expect(rooms.map((r) => r.textContent?.replace(/\s+/g, " ").trim())).toEqual(["Living room · woła", "Bedroom", "Bathroom"]);
    expect(rooms.map((r) => r.classList.contains("calls"))).toEqual([true, false, false]);
    // How many call of how many rooms — each once, the bathroom on both circuits counted once.
    expect(valuesOf(root).rooms).toBe("1 z 3");
    expect(groupsOf(root).outside).toEqual(["rooms"]);
    expect(root.querySelector('[data-group="outside"] h4')?.textContent).toBe("Na zewnątrz i pokoje");
  });

  it("keeps to what it knows: no list of thermostats calling, an unknown count, no rooms, an older plugin", async () => {
    // The sensor without its list: the rooms shown, none marked; the count still from its state.
    const unmarked = overview(answering(ALL_WELL, WITH_CIRCUITS));
    unmarked.host.hass.setState(DEMAND, "2", { calling_zones: "climate.living_b" });
    const a = await unmarked.show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect(a.root.querySelectorAll(".rooms li.calls")).toHaveLength(0);
    expect(a.root.querySelectorAll(".rooms li")).toHaveLength(4);
    expect(valuesOf(a.root).rooms).toBe("2 of 3");

    // The sensor unavailable: "—", never "0 of 3".
    const unknown = overview(answering(ALL_WELL, WITH_CIRCUITS));
    unknown.host.hass.setState(DEMAND, "unavailable");
    const b = await unknown.show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect(valuesOf(b.root).rooms).toBe("—");

    // VT has handed no room over yet: "—", and a circuit without rooms says so.
    const empty = {
      ...WITH_CIRCUITS,
      vt_reload_needed: true,
      circuits: WITH_CIRCUITS.circuits.map((c) => ({ ...c, zones: [] })),
    } as Installation;
    const reload = overview(answering(ALL_WELL, empty));
    reload.host.hass.setState(DEMAND, "0", { calling_zones: [] });
    const c = await reload.show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect(valuesOf(c.root).rooms).toBe("—");
    expect([...c.root.querySelectorAll(".rooms li")].map((r) => r.textContent?.trim())).toEqual(["No room", "No room"]);

    // An older plugin, without the rooms' names: the thermostats as they are, each once; a list
    // with something that is not a thermostat in it keeps the thermostats only.
    const older = { ...WITH_CIRCUITS, room_names: undefined } as Installation;
    const old = overview(answering(ALL_WELL, older));
    old.host.hass.setState(DEMAND, "1", { calling_zones: ["climate.bedroom", 7, null] });
    const d = await old.show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    const names = [...d.root.querySelectorAll('li.circuit[data-circuit="1"] .rooms li')].map((r) => r.textContent?.replace(/\s+/g, " ").trim());
    expect(names).toEqual(["climate.living_a", "climate.living_b", "climate.bedroom · calls", "climate.bathroom"]);
  });

  it("works its circuits out from the plugin's data alone", () => {
    const states = { [DEMAND]: { entity_id: DEMAND, state: "1", attributes: { calling_zones: ["climate.bathroom"] } } };
    const now = circuitsNow({
      installation: WITH_CIRCUITS,
      states: states as never,
      language: "en",
      t: (key, values) => localize("en", key, values),
      stateText: (entity) => entity.state,
    });
    expect(now.map((c) => [c.id, c.name, c.fed, c.active])).toEqual([
      ["1", "Circuit 1", "straight from the boiler", false],
      ["2", "Floor", "thermostatic valve 35 °C", false],
    ]);
    // A room on both circuits calls on both.
    expect(now.map((c) => c.rooms.find((r) => r.name === "Bathroom")?.calls)).toEqual([true, true]);
  });
});

// ---------------------------------------------------------------------------- W31.4: what the boiler does

/** The same two circuits, with a pump signal, Signal problems and the plugin's Heat call. */
const FLAME = "binary_sensor.otgw_flame";
const DHW = "binary_sensor.otgw_dhw";
const PUMP = "binary_sensor.otgw_pump";
const CALL = "binary_sensor.boiler_called";
const PROBLEMS = "sensor.boiler_signal_problems";
const PUMPED = {
  ...WITH_CIRCUITS,
  signals: { ...INSTALLATION.signals, ch_active: "binary_sensor.otgw_ch", pump_running: PUMP },
  entities: { ...WITH_CIRCUITS.entities, boiler_called: CALL, signal_problems: PROBLEMS },
} as unknown as Installation;

type Setup = Record<string, string | [string, Record<string, unknown>]>;

/** Boiler now with the states given, in `language`; the control state "heating" unless set. */
async function showNow(setup: Setup, language = "en", installation: Installation = PUMPED) {
  const { show, host } = overview(answering(ALL_WELL, installation), language);
  const all: Setup = { [ENTITIES.control_state]: "heating", ...setup };
  for (const [id, value] of Object.entries(all)) {
    if (typeof value === "string") host.hass.setState(id, value);
    else host.hass.setState(id, value[0], value[1]);
  }
  const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
  return {
    root,
    strong: root.querySelector(".status strong")?.textContent?.trim(),
    control: root.querySelector(".status .muted.small")?.textContent?.replace(/\s+/g, " ").trim(),
    flame: [...(root.querySelector(".status .flame")?.classList ?? [])].filter((c) => c !== "flame"),
    pills: [...root.querySelectorAll('[data-group="circuits"] li.circuit')].map((c) => ({
      text: c.querySelector(".pill")?.textContent?.trim(),
      on: c.classList.contains("on"),
    })),
  };
}

const calling = (zones: string[], circuits: string[]): [string, Record<string, unknown>] => [
  String(zones.length),
  { calling_zones: zones, calling_circuits: circuits },
];

describe("the Boiler now widget says what the boiler does (W31.4)", () => {
  it("says called with the burner not lit, the flame outlined, the call worded as the command, no circuit taking heat", async () => {
    // VT's call, met with no room device open, the burner off.
    const shown = await showNow({
      [FLAME]: "off", [DHW]: "off", [CALL]: "on", [PUMP]: "on", [DEMAND]: calling([], []),
    });
    expect(shown.strong).toBe("Called for heat — the burner is not lit right now");
    expect(shown.flame).toEqual(["called"]);
    expect(shown.control).toBe("Control: Calls the boiler for heat");
    expect(shown.pills).toEqual([
      { text: "circulates, no room the plugin sees takes heat", on: false },
      { text: "circulates, no room the plugin sees takes heat", on: false },
    ]);
  });

  it("draws the flame filled while the burner heats, and only the open circuit taking heat", async () => {
    const shown = await showNow({
      [FLAME]: "on", [DHW]: "off", [CALL]: "on", [PUMP]: "on", [DEMAND]: calling(["climate.living_b"], ["1"]),
    });
    expect(shown.strong).toBe("The burner is lit");
    expect(shown.flame).toEqual(["burning"]);
    expect(shown.control).toBe("Control: Calls the boiler for heat");
    expect(shown.pills).toEqual([
      { text: "takes heat", on: true },
      { text: "circulates, no room the plugin sees takes heat", on: false },
    ]);
  });

  it("says a circuit's heat is not seen where the pump is reported off, and does not mark it taking heat", async () => {
    const shown = await showNow({
      [FLAME]: "on", [DHW]: "off", [CALL]: "on", [PUMP]: "off", [DEMAND]: calling(["climate.living_b"], ["1"]),
    });
    expect(shown.pills).toEqual([
      { text: "the plugin does not see whether this circuit takes heat", on: false },
      { text: "no room the plugin sees takes heat", on: false },
    ]);
  });

  it("says the circuits' rooms are not seen where Calling for heat is not known", async () => {
    for (const state of ["unavailable", "unknown", "abc"]) {
      const shown = await showNow({ [FLAME]: "on", [DHW]: "off", [PUMP]: "on", [DEMAND]: state });
      expect(shown.pills, state).toEqual([
        { text: "the plugin does not see this circuit's rooms now", on: false },
        { text: "the plugin does not see this circuit's rooms now", on: false },
      ]);
    }
  });

  it("takes no heat with hot water, or with the burner off and no pump signal", async () => {
    const hot = await showNow({ [FLAME]: "off", [DHW]: "on", [CALL]: "on", [PUMP]: "on", [DEMAND]: calling(["climate.living_b"], ["1"]) });
    expect(hot.flame).toEqual(["off"]);
    expect(hot.strong).toBe("The boiler is not heating");
    expect(hot.pills.map((p) => p.text)).toEqual(["takes no heat", "takes no heat"]);
    const still = await showNow({ [FLAME]: "off", [DHW]: "off", [CALL]: "on", [PUMP]: "off", [DEMAND]: calling(["climate.living_b"], ["1"]) });
    expect(still.flame).toEqual(["called"]);
    expect(still.pills.map((p) => p.text)).toEqual(["takes no heat", "takes no heat"]);
  });

  it("says the plugin does not see the burner where there is no flame, or it is unavailable", async () => {
    const { flame: _flame, ...withoutFlame } = PUMPED.signals;
    const noFlame = { ...PUMPED, signals: withoutFlame } as unknown as Installation;
    const called = await showNow({ [CALL]: "on", [PUMP]: "on", [DEMAND]: calling([], []) }, "en", noFlame);
    expect(called.strong).toBe("Called for heat — the plugin does not see the burner");
    expect(called.flame).toEqual(["called_unknown"]);
    const idle = await showNow({ [CALL]: "off", [PUMP]: "on", [DEMAND]: calling([], []) }, "en", noFlame);
    expect(idle.strong).toBe("The plugin does not see the burner");
    expect(idle.flame).toEqual(["unknown"]);
    for (const state of ["unavailable", "unknown", "garbage"]) {
      const lost = await showNow({ [FLAME]: state, [CALL]: "on", [DEMAND]: calling([], []) });
      expect(lost.flame, state).toEqual(["called_unknown"]);
      expect(lost.pills.every((p) => !p.on)).toBe(true);
    }
  });

  it("does not believe a flame that Signal problems calls stale", async () => {
    const shown = await showNow({
      [FLAME]: "on", [DHW]: "off", [CALL]: "on", [PUMP]: "on", [DEMAND]: calling(["climate.living_b"], ["1"]),
      [PROBLEMS]: ["on", { signals: { flame: "stale" } }],
    });
    expect(shown.flame).toEqual(["called_unknown"]);
    expect(shown.strong).toBe("Called for heat — the plugin does not see the burner");
    expect(shown.pills.every((p) => !p.on)).toBe(true);
    // Signal problems with nothing usable in it changes nothing.
    for (const signals of ["stale", ["flame"], null, 3]) {
      const same = await showNow({
        [FLAME]: "on", [DHW]: "off", [PUMP]: "on", [DEMAND]: calling(["climate.living_b"], ["1"]),
        [PROBLEMS]: ["on", { signals }],
      });
      expect(same.flame, JSON.stringify(signals)).toEqual(["burning"]);
    }
  });

  it("words the control line as the command for the two calling states, Home Assistant's text for the others", async () => {
    const fallback = await showNow({ [FLAME]: "off", [DHW]: "off", [ENTITIES.control_state]: "fallback" });
    expect(fallback.control).toBe("Control: Calls the boiler for heat — fallback setpoint");
    for (const code of ["idle", "not_allowed", "handed_back", "some_new_code"]) {
      const other = await showNow({ [FLAME]: "off", [DHW]: "off", [ENTITIES.control_state]: code });
      expect(other.control, code).toContain("Control:");
      expect(other.control, code).not.toContain("Calls the boiler for heat");
      expect(other.control, code).not.toContain("Heating");
    }
  });

  it("says it all in Polish, in plain words, with no raw key", async () => {
    const shown = await showNow(
      { [FLAME]: "off", [DHW]: "off", [CALL]: "on", [PUMP]: "on", [DEMAND]: calling([], []) },
      "pl",
    );
    expect(shown.strong).toBe(localize("pl", "status.heat_called"));
    expect(shown.strong).not.toBe(localize("en", "status.heat_called"));
    expect(shown.control).toBe(`${localize("pl", "dashboard.widget.boiler_now.control")}: ${localize("pl", "status.control_heating")}`);
    for (const pill of shown.pills) {
      expect(pill.text).toBe(localize("pl", "schematic.circulates_no_room"));
      expect(pill.text).not.toContain("schematic.");
    }
    const text = shown.root.textContent ?? "";
    expect(text).not.toMatch(/\b(status|schematic|dashboard)\.[a-z_]+/);
  });

  it("draws the drawing and the circuits from the same reading", async () => {
    const shown = await showNow({
      [FLAME]: "off", [DHW]: "off", [CALL]: "on", [PUMP]: "on", [DEMAND]: calling([], []),
    });
    const drawing = shown.root.querySelector("vtherm-smart-boiler-schematic") as HTMLElement & { hass?: unknown };
    expect(drawing).not.toBeNull();
    expect(drawing.hasAttribute("bare")).toBe(true);
  });

  // W35 (docs/en/development/plans/plan-0.2.6.md): with no pump signal picked, the drawing in
  // Boiler now shows the water moving while the burner burns.
  describe("the drawing with no pump signal picked (W35)", () => {
    const { pump_running: _pump, ...withoutPump } = PUMPED.signals;
    const NO_PUMP = { ...PUMPED, signals: withoutPump } as unknown as Installation;

    async function water(setup: Setup, installation: Installation) {
      const shown = await showNow(setup, "en", installation);
      const drawing = shown.root.querySelector("vtherm-smart-boiler-schematic") as HTMLElement & { updateComplete: Promise<boolean> };
      await drawing.updateComplete;
      const of = (css: string) => drawing.shadowRoot?.querySelector(css)?.getAttribute("d") ?? "";
      return { shown, flow: of("path.flow"), valveOn: of("path.valve.on"), pumpOn: of("path.pump-mark.on") };
    }
    const calls = calling(["climate.living_b"], ["1"]);

    it("draws the dashes and the boiler's pump green while the burner burns for heating", async () => {
      const burning = await water({ [FLAME]: "on", [DHW]: "off", [CALL]: "on", [PUMP]: "off", [DEMAND]: calls }, NO_PUMP);
      // The circuits' words are those of a pump not known: the circuit with a room open takes heat.
      expect(burning.shown.pills).toEqual([
        { text: "takes heat", on: true },
        { text: "no room the plugin sees takes heat", on: false },
      ]);
      expect(burning.flow).not.toBe("");
      expect(burning.pumpOn).not.toBe("");
      // The sample installation is a combi: it has no valve of its own to turn green.
    });

    it("draws nothing moving while the burner is not lit, or the flame is not known", async () => {
      for (const setup of [
        { [FLAME]: "off", [DHW]: "off", [CALL]: "on", [DEMAND]: calls },
        { [FLAME]: "unavailable", [DHW]: "off", [CALL]: "on", [DEMAND]: calls },
        { [FLAME]: "garbage", [DHW]: "off", [CALL]: "on", [DEMAND]: calls },
        { [DHW]: "off", [CALL]: "on", [DEMAND]: calls },
      ] as Setup[]) {
        const shown = await water(setup, NO_PUMP);
        expect(shown.flow, JSON.stringify(setup)).toBe("");
        expect(shown.valveOn, JSON.stringify(setup)).toBe("");
        expect(shown.pumpOn, JSON.stringify(setup)).toBe("");
      }
    });

    it("draws nothing moving where Signal problems calls the flame stale", async () => {
      const shown = await water({
        [FLAME]: "on", [DHW]: "off", [CALL]: "on", [DEMAND]: calls,
        [PROBLEMS]: ["on", { signals: { flame: "stale" } }],
      }, NO_PUMP);
      expect(shown.flow).toBe("");
      expect(shown.shown.flame).toEqual(["called_unknown"]);
    });

    it("keeps to the pump signal where one is picked: off draws nothing moving though the burner burns", async () => {
      const shown = await water({ [FLAME]: "on", [DHW]: "off", [CALL]: "on", [PUMP]: "off", [DEMAND]: calls }, PUMPED);
      expect(shown.flow).toBe("");
      expect(shown.pumpOn).toBe("");
    });
  });

  it("works its circuits out as taking heat only in the state heat", () => {
    const make = (states: Record<string, [string, Record<string, unknown>?]>) =>
      circuitsNow({
        installation: PUMPED,
        states: Object.fromEntries(
          Object.entries(states).map(([id, [state, attributes]]) => [id, { entity_id: id, state, attributes: attributes ?? {} }]),
        ) as never,
        language: "en",
        t: (key, values) => localize("en", key, values),
        stateText: (entity) => entity.state,
      });
    const burning = {
      [FLAME]: ["on"], [DHW]: ["off"], [PUMP]: ["on"],
      [DEMAND]: ["1", { calling_zones: ["climate.living_b"], calling_circuits: ["1"] }],
    } as Record<string, [string, Record<string, unknown>?]>;
    expect(make(burning).map((c) => [c.id, c.active])).toEqual([["1", true], ["2", false]]);
    expect(make({ ...burning, [PUMP]: ["off"] }).map((c) => c.active)).toEqual([false, false]);
    expect(make({ ...burning, [FLAME]: ["off"], [CALL]: ["on"] }).map((c) => c.active)).toEqual([false, false]);
    expect(make({ ...burning, [DHW]: ["on"] }).map((c) => c.active)).toEqual([false, false]);
    expect(make({ ...burning, [FLAME]: ["unavailable"] }).map((c) => c.active)).toEqual([false, false]);
    expect(make({ ...burning, [DEMAND]: ["unknown"] }).map((c) => c.active)).toEqual([false, false]);
  });
});

describe("the alarms widget words Control state's code as the helper does (D1.1 a)", () => {
  async function controlCheck(code: string, texts: Record<string, string>, language = "en") {
    const view = { ...ALL_WELL, checks: checks({ pressure: { value: 1.5 }, control: { codes: [code] } }) };
    const { show } = overview(answering(view), language);
    const { element, root } = await show<DashboardAlarms>(ALARMS_WIDGET_TAG);
    (element as unknown as { texts: (key: string) => string }).texts = (key) => texts[key] ?? "";
    await element.updateComplete;
    return (root.querySelector('.check[data-key="control"]')?.textContent ?? "").replace(/\s+/g, " ").trim();
  }
  const stateKey = (code: string) => `component.vtherm_smart_boiler.entity.sensor.control_state.state.${code}`;

  it("says the command for heating and fallback, whatever Home Assistant's text is", async () => {
    expect(await controlCheck("heating", { [stateKey("heating")]: "Heating" })).toContain("Calls the boiler for heat");
    expect(await controlCheck("heating", { [stateKey("heating")]: "Heating" })).not.toContain("Heating");
    expect(await controlCheck("heating", {})).toContain("Calls the boiler for heat");
    expect(await controlCheck("fallback", { [stateKey("fallback")]: "Fallback" })).toContain("Calls the boiler for heat — fallback setpoint");
  });

  it("keeps Home Assistant's text for every other code, and the code itself where it has none", async () => {
    expect(await controlCheck("idle", { [stateKey("idle")]: "Idle (HA)" })).toContain("Idle (HA)");
    expect(await controlCheck("not_allowed", { [stateKey("not_allowed")]: "Not allowed (HA)" })).toContain("Not allowed (HA)");
    expect(await controlCheck("new_code", {})).toContain("new_code");
  });

  it("is in Polish where the page is", async () => {
    const text = await controlCheck("heating", { [stateKey("heating")]: "Ogrzewanie" }, "pl");
    expect(text).toContain(localize("pl", "status.control_heating"));
    expect(text).not.toContain("Ogrzewanie");
  });
});

describe("the last 24 h", () => {
  it("draws the page's own day, without its box (the timeline alone where no modulation signal is picked)", async () => {
    // W38: with a modulation signal the widget adds that part under the timeline (below).
    const { modulation: _picked, ...signals } = INSTALLATION.signals;
    const { show, asked } = overview(answering(ALL_WELL, { ...INSTALLATION, signals }));
    const day = await show<DashboardDay>(DAY_WIDGET_TAG, true);
    const overviewPart = day.root.querySelector("vtherm-smart-boiler-overview") as HTMLElement & { parts: unknown };
    expect(overviewPart.parts).toEqual(["timeline"]);
    expect(overviewPart.hasAttribute("plain")).toBe(true);
    noBoxOfItsOwn(day.root);
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
  });

  it("drop their box only where they are told to: the page and the cards keep theirs", async () => {
    const { SmartBoilerSchematic } = await import("./schematic-card");
    const { SmartBoilerTimeline } = await import("./timeline-card");
    const { SmartBoilerModulation } = await import("./modulation-card");
    const { SmartBoilerCurve } = await import("./curve-card");
    for (const element of [SmartBoilerSchematic, SmartBoilerTimeline, SmartBoilerModulation, SmartBoilerCurve]) {
      expect(String(element.styles)).toContain(":host([plain]) .card");
      expect(new element().hasAttribute("plain")).toBe(false);
    }
  });
});

describe("the widgets' look, as the dashboard's own tiles", () => {
  const sheets = [DashboardAlarms, DashboardBoilerNow, DashboardCurve, DashboardDay].map((element) =>
    String((element as unknown as { styles: unknown }).styles),
  );

  it("draw their title and content 16 px inside the dashboard's box, which has no padding of its own", () => {
    for (const css of sheets) {
      expect(css).toMatch(/:host \{[^}]*padding: 16px/);
      expect(css).toMatch(/:host \{[^}]*box-sizing: border-box/);
      expect(css).toMatch(/h3 \{[^}]*margin: 0 0 8px;[^}]*font-size: 1rem;[^}]*font-weight: 600;[^}]*line-height: 1\.3/);
    }
  });

  it("colour their marks with Home Assistant's theme, and its default where a theme lacks one", () => {
    for (const css of sheets) {
      expect(css).not.toMatch(/var\(--(error|warning|success|text-primary|state-climate-heat)-color\)/);
    }
  });
});

// ---------------------------------------------------------------------------- W33.7: the outdoor cut-off

// docs/en/development/plans/plan-w33-outdoor-cutoff.md, "What the user sees": the widget says "VT calls —
// heating held off above {threshold} (outdoors {value})" in Home Assistant's unit, not that the
// burner waits, with no flame; nothing of it from data that does not hold it.
describe("the Boiler now widget and the outdoor cut-off (W33.7)", () => {
  afterEach(() => followUnit());

  const HOLDING: Record<string, unknown> = {
    call_reason: "outdoor_cutoff",
    outdoor_cutoff: "holding",
    outdoor_cutoff_since: "2026-12-18T08:00:00+00:00",
    outdoor_cutoff_threshold: 20,
    outdoor_cutoff_band: 1,
    curve_outdoor_now: 25.3,
    outdoor_source: "sensor",
  };

  /** VT calls, control holds heating off, the burner out: Control state "idle", the Heat call off. */
  function held(over: Record<string, unknown> = {}, extra: Setup = {}): Setup {
    const attributes = { ...HOLDING, ...over };
    return {
      [FLAME]: "off", [DHW]: "off", [PUMP]: "on", [DEMAND]: calling([], []),
      [CALL]: ["off", { call_reason: attributes.call_reason }],
      [ENTITIES.control_state]: ["idle", attributes],
      ...extra,
    };
  }

  /** The widget's boiler group in `language`, the page in °F or °C. */
  async function show(setup: Setup, language = "en", fahrenheit = false) {
    const { show: render, host } = overview(answering(ALL_WELL, PUMPED), language);
    if (fahrenheit) (host.hass as unknown as { config: unknown }).config = { unit_system: { temperature: "°F" } };
    for (const [id, value] of Object.entries(setup)) {
      if (typeof value === "string") host.hass.setState(id, value);
      else host.hass.setState(id, value[0], value[1]);
    }
    const { root } = await render<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    const group = root.querySelector('[data-group="boiler"]');
    return {
      root,
      text: (group?.textContent ?? "").replace(/\s+/g, " ").trim(),
      whole: (root.textContent ?? "").replace(/\s+/g, " ").trim(),
      flame: [...(root.querySelector(".status .flame")?.classList ?? [])].filter((c) => c !== "flame"),
      pills: [...root.querySelectorAll('[data-group="circuits"] li.circuit')].map((c) => ({
        text: c.querySelector(".pill")?.textContent?.trim(),
        on: c.classList.contains("on"),
      })),
    };
  }

  const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|schematic|dashboard)\.[a-z_]+/;
  const HELD_OFF = /held off above/i;

  it("says VT calls and heating is held off above the threshold, with the outdoor value, not that the burner waits", async () => {
    const shown = await show(held());
    expect(shown.text).toMatch(/VT calls/i);
    expect(shown.text).toMatch(HELD_OFF);
    expect(shown.text).toMatch(/(^|[^\d.])20(\.0)? °C/);
    expect(shown.text).toMatch(/(^|[^\d.])25\.3 °C/);
    expect(shown.text).not.toMatch(/burner is not lit/i);
    expect(shown.text).not.toMatch(/Called for heat/i);
    expect(shown.text).not.toMatch(NEVER);
  });

  it("draws no flame and takes no heat to any circuit", async () => {
    const shown = await show(held());
    expect(shown.flame).not.toContain("called");
    expect(shown.flame).not.toContain("called_unknown");
    expect(shown.flame).not.toContain("burning");
    expect(shown.pills.every((p) => !p.on)).toBe(true);
    expect(shown.pills.map((p) => p.text)).not.toContain("takes heat");
  });

  it("says it in Home Assistant's unit, °F where the page runs in °F", async () => {
    const flow = ["45", { unit_of_measurement: "°C" }] as [string, Record<string, unknown>];
    const shown = await show(
      held({ outdoor_cutoff_threshold: 68, outdoor_cutoff_band: 1.8, curve_outdoor_now: 77.5 }, { "sensor.otgw_flow": flow }),
      "en",
      true,
    );
    // The page does run in °F here (an ordinary reading is shown in it).
    expect(shown.whole).toMatch(/113(\.0)? °F/);
    expect(shown.text).toMatch(HELD_OFF);
    expect(shown.text).toMatch(/(^|[^\d.])68(\.0)? °F/);
    expect(shown.text).toMatch(/(^|[^\d.])77\.5 °F/);
    expect(shown.text).not.toMatch(/°C/);
  });

  it("says it in Polish, with the decimal comma and no raw key", async () => {
    const pl = await show(held(), "pl");
    const en = await show(held(), "en");
    expect(pl.text).not.toBe(en.text);
    expect(pl.text).not.toMatch(HELD_OFF);
    expect(pl.text).toMatch(/(^|[^\d.,])20(,0)? °C/);
    expect(pl.text).toMatch(/(^|[^\d.,])25,3 °C/);
    expect(pl.root.textContent ?? "").not.toMatch(/\b(status|schematic|dashboard)\.[a-z_]+/);
  });

  it("keeps the burner as it is seen: a lit flame is drawn lit", async () => {
    const shown = await show(held({}, { [FLAME]: "on", [DHW]: "off", [PUMPED.signals.ch_active as string]: "on" }));
    expect(shown.flame).toEqual(["burning"]);
  });

  // The cut-off does not hold under these two and heating follows VT: the widget says nothing of a
  // hold. Their own words are on the Status tab's card (status-cutoff.test.ts).
  it("says nothing of a hold for no_live_reading and invalid, and no raw code", async () => {
    for (const status of ["no_live_reading", "invalid"]) {
      const shown = await show(held({ call_reason: "no_demand", outdoor_cutoff: status, outdoor_source: "held" }));
      expect(shown.whole, status).not.toMatch(HELD_OFF);
      expect(shown.whole, status).not.toMatch(NEVER);
      expect(shown.whole, status).not.toMatch(/\b(no_live_reading|invalid|outdoor_cutoff)\b/);
    }
  });

  it("says nothing of a hold for off, below, an older plugin or a plugin that does not control", async () => {
    for (const over of [
      { call_reason: "no_demand", outdoor_cutoff: "off" },
      { call_reason: "no_demand", outdoor_cutoff: "below" },
      { call_reason: "not_controlling", outdoor_cutoff: "holding" }, // "would hold"
    ]) {
      const shown = await show(held(over));
      expect(shown.whole, JSON.stringify(over)).not.toMatch(HELD_OFF);
      expect(shown.whole, JSON.stringify(over)).not.toMatch(NEVER);
    }
    const older = await show({ ...held(), [ENTITIES.control_state]: ["idle", { call_reason: "no_demand", curve_outdoor_now: 25.3 }] });
    expect(older.whole).not.toMatch(HELD_OFF);
  });

  it("shows nothing for the cut-off from a threshold that is no temperature, a status it does not know, or one that contradicts the reason", async () => {
    const bad: Record<string, unknown>[] = [
      { outdoor_cutoff_threshold: null },
      { outdoor_cutoff_threshold: "abc" },
      { outdoor_cutoff_threshold: Number.NaN },
      { outdoor_cutoff_threshold: [20] },
      { outdoor_cutoff_threshold: 500 },
      { outdoor_cutoff_threshold: -300 },
      { outdoor_cutoff: "gremlins" },
      { outdoor_cutoff: 7 },
      { outdoor_cutoff: null },
      { outdoor_cutoff: "below" }, // the reason says it holds, the status says it does not
      { call_reason: "no_demand" }, // the status says it holds, VT does not call
    ];
    for (const over of bad) {
      const shown = await show(held(over));
      expect(shown.whole, JSON.stringify(over)).not.toMatch(HELD_OFF);
      expect(shown.whole, JSON.stringify(over)).not.toMatch(NEVER);
    }
  });

  it("does not fail on a value read that is no temperature, nor invent a figure for it", async () => {
    for (const value of [null, "abc", Number.NaN, [25], { v: 25 }, "unavailable"]) {
      const shown = await show(held({ curve_outdoor_now: value }));
      expect(shown.whole, String(value)).not.toMatch(NEVER);
      if (HELD_OFF.test(shown.text)) expect(shown.text).toMatch(/(^|[^\d.])20(\.0)? °C/);
    }
  });

  it("says nothing of the cut-off while Control state is unavailable, the Heat call's reason alone being no proof", async () => {
    for (const state of ["unavailable", "unknown"]) {
      const shown = await show(held({}, { [ENTITIES.control_state]: [state, {}] }));
      expect(shown.whole, state).not.toMatch(HELD_OFF);
    }
  });
});

// ---------------------------------------------------------------------------- W45: once the rooms stop calling

// W45 (docs/en/development/plans/plan-w45-boiler-now-no-call.md): Boiler now's drawing says
// "burning · no room calls" or "idle · the pump runs", draws no water into a dead end, and its strong
// line says why the boiler stands while rooms call — in the plugin's own texts the widget loads, as
// the alarms' widget does (`texts`). Until they are loaded, or where one is missing, the line is
// "The boiler is not heating".
describe("W45: the Boiler now widget once the rooms stop calling", () => {
  const HELPER = "input_boolean.vt_helper";
  const VT = { ...PUMPED, heat_demand: HELPER } as unknown as Installation;
  const NOT_HEATING = "The boiler is not heating";
  const REASONS = {
    below_threshold: "Rooms call, VT's central boiler does not",
    activation_delay: "VT's central boiler waits its activation delay",
    boiler_fault: "The boiler reports a fault",
  } as const;
  const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|schematic|dashboard)\.[a-z_]+|below_threshold|activation_delay|boiler_fault/;

  /** The plugin's own texts as Home Assistant hands them out: a dotted key under `component.<domain>.`. */
  function textsOfTree(tree: unknown): (key: string) => string {
    return (key) => {
      let node: unknown = tree;
      for (const part of key.split(".").slice(2)) {
        if (typeof node !== "object" || node === null) return "";
        node = (node as Record<string, unknown>)[part];
      }
      return typeof node === "string" ? node : "";
    };
  }
  const PLUGIN_TEXTS = { en: textsOfTree(enPlugin), pl: textsOfTree(plPlugin) };
  const reasonKey = (code: string) =>
    `component.vtherm_smart_boiler.entity.binary_sensor.boiler_called.state_attributes.call_reason.state.${code}`;

  /** No room calls: the burner heats, the pump runs, every room known, VT's helper off. */
  const NO_CALL: Setup = {
    [FLAME]: "on", [DHW]: "off", [PUMP]: "on", [CALL]: "off",
    [DEMAND]: ["0", { calling_zones: [], calling_circuits: [] }],
    [ENTITIES.control_state]: ["idle", { unknown_zones: [] }],
    [HELPER]: "off",
  };
  const OUT: Setup = { [FLAME]: "off", [DHW]: "off" };
  const standing = (reason: unknown, extra: Setup = {}): Setup => ({
    ...OUT, [PUMP]: "on", [HELPER]: "off",
    [CALL]: ["off", reason === undefined ? {} : { call_reason: reason }],
    [DEMAND]: calling(["climate.living_b"], ["1"]),
    [ENTITIES.control_state]: ["idle", { unknown_zones: [] }],
    ...extra,
  });

  type Texts = (key: string) => string;
  /** Home Assistant's `loadBackendTranslation`: what the widget asks for the plugin's texts with. */
  type Loader = (category: string, integration?: string) => Promise<Texts>;

  async function boilerNow(
    setup: Setup,
    options: { language?: string; texts?: Texts | null; installation?: Installation; load?: Loader } = {},
  ) {
    const { show, host } = overview(answering(ALL_WELL, options.installation ?? VT), options.language ?? "en");
    for (const [id, value] of Object.entries(setup)) {
      if (typeof value === "string") host.hass.setState(id, value);
      else host.hass.setState(id, value[0], value[1]);
    }
    // The fake `hass` has no `loadBackendTranslation`, as an older Home Assistant; a test may give one.
    if (options.load) (host.hass as unknown as { loadBackendTranslation: Loader }).loadBackendTranslation = options.load;
    const { element, root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    if (options.texts !== undefined) {
      (element as unknown as { texts: Texts | null }).texts = options.texts;
      await element.updateComplete;
    }
    /** What the widget shows now, once what it waits for has settled. */
    async function read() {
      await settle();
      await element.updateComplete;
      const drawing = root.querySelector("vtherm-smart-boiler-schematic") as HTMLElement & { updateComplete: Promise<boolean> };
      await drawing.updateComplete;
      const of = (css: string) => drawing.shadowRoot?.querySelector(css)?.getAttribute("d") ?? "";
      return {
        root,
        strong: root.querySelector(".status strong")?.textContent?.trim(),
        drawingText: (drawing.shadowRoot?.textContent ?? "").replace(/\s+/g, " ").trim(),
        flow: of("path.flow"),
        pumpOn: of("path.pump-mark.on"),
        pills: [...root.querySelectorAll('[data-group="circuits"] li.circuit .pill')].map((p) => p.textContent?.trim()),
      };
    }
    return { ...(await read()), host, element, again: read };
  }

  it("draws no water into a dead end and says 'burning · no room calls', the pump's mark green", async () => {
    const shown = await boilerNow(NO_CALL);
    expect(shown.drawingText).toContain("burning · no room calls");
    expect(shown.flow).toBe("");
    expect(shown.pumpOn).not.toBe("");
    expect(shown.strong).toBe("The burner is lit");
    expect(shown.pills).toEqual(["circulates, no room the plugin sees takes heat", "circulates, no room the plugin sees takes heat"]);
    const pl = await boilerNow(NO_CALL, { language: "pl" });
    expect(pl.drawingText).toContain("pali · żaden pokój nie woła");
    expect(pl.drawingText).not.toMatch(/\bschematic\./);
  });

  it("says 'burning · heating' where VT's helper is not off, or a room calls, and draws the water as before", async () => {
    for (const helper of ["on", "unavailable", "unknown"]) {
      const shown = await boilerNow({ ...NO_CALL, [HELPER]: helper });
      expect(shown.drawingText, helper).toContain("burning · heating");
      expect(shown.drawingText, helper).not.toContain("no room calls");
    }
    const open = await boilerNow({ ...NO_CALL, [DEMAND]: calling(["climate.living_b"], ["1"]), [HELPER]: "on" });
    expect(open.drawingText).toContain("burning · heating");
    expect(open.flow).not.toBe("");
    expect(open.pills.map((p) => p)).toEqual(["takes heat", "circulates, no room the plugin sees takes heat"]);
  });

  it("says 'idle · the pump runs' while the burner is out and the pump runs, nothing drawn moving where no room calls", async () => {
    const shown = await boilerNow({ ...NO_CALL, ...OUT });
    expect(shown.drawingText).toContain("idle · the pump runs");
    expect(shown.flow).toBe("");
    expect(shown.pumpOn).not.toBe("");
    expect(shown.strong).toBe(NOT_HEATING);
    const pl = await boilerNow({ ...NO_CALL, ...OUT }, { language: "pl" });
    expect(pl.drawingText).toContain("stoi · pompa pracuje");
    // The pump stands, or its signal is not known: plain "idle", never the pump's words.
    for (const pump of ["off", "unavailable", "unknown"]) {
      const still = await boilerNow({ ...NO_CALL, ...OUT, [PUMP]: pump });
      expect(still.drawingText, pump).not.toContain("the pump runs");
      expect(still.pumpOn, pump).toBe("");
    }
  });

  it("never says 'no room calls' where the plugin cannot be sure: wrong, missing or contradicting input", async () => {
    const cases: [string, Setup][] = [
      ["VT's helper unavailable", { ...NO_CALL, [HELPER]: "unavailable" }],
      ["VT's helper on", { ...NO_CALL, [HELPER]: "on" }],
      ["a room is calling", { ...NO_CALL, [DEMAND]: ["1", { calling_zones: ["climate.living_b"], calling_circuits: ["1"] }] }],
      ["a count that is no number", { ...NO_CALL, [DEMAND]: ["abc", { calling_zones: [], calling_circuits: [] }] }],
      ["the lists missing", { ...NO_CALL, [DEMAND]: ["0", {}] }],
      ["a list that is no list", { ...NO_CALL, [DEMAND]: ["0", { calling_zones: "", calling_circuits: {} }] }],
      ["a room not known", { ...NO_CALL, [ENTITIES.control_state]: ["idle", { unknown_zones: ["climate.living_b"] }] }],
      ["unknown_zones missing", { ...NO_CALL, [ENTITIES.control_state]: ["idle", {}] }],
      ["unknown_zones a string", { ...NO_CALL, [ENTITIES.control_state]: ["idle", { unknown_zones: "none" }] }],
      ["Control state unavailable", { ...NO_CALL, [ENTITIES.control_state]: ["unavailable", { unknown_zones: [] }] }],
    ];
    for (const [name, setup] of cases) {
      const shown = await boilerNow(setup);
      expect(shown.drawingText, name).not.toContain("no room calls");
      expect(shown.drawingText, name).not.toMatch(NEVER);
      expect(shown.root.textContent ?? "", name).not.toMatch(/NaN|undefined|\[object/);
    }
    // VT's helper not picked at all.
    const notPicked = await boilerNow(NO_CALL, { installation: PUMPED });
    expect(notPicked.drawingText).not.toContain("no room calls");
  });

  describe("the line that says why the boiler stands", () => {
    it.each(Object.entries(REASONS))("says %s in the strong line once the plugin's texts are loaded", async (reason, sentence) => {
      const before = await boilerNow(standing(reason));
      expect(before.strong).toBe(NOT_HEATING);
      const shown = await boilerNow(standing(reason), { texts: PLUGIN_TEXTS.en });
      expect(shown.strong).toBe(sentence);
      // The drawing says the pump's words, the sentence is not put inside the boiler.
      expect(shown.drawingText).toContain("idle · the pump runs");
      expect(shown.drawingText).not.toContain(sentence);
    });

    it("says it in Polish, from the plugin's Polish texts", async () => {
      for (const reason of Object.keys(REASONS)) {
        const shown = await boilerNow(standing(reason), { language: "pl", texts: PLUGIN_TEXTS.pl });
        expect(shown.strong, reason).toBe(PLUGIN_TEXTS.pl(reasonKey(reason)));
        expect(shown.strong, reason).toBeTruthy();
        expect(shown.strong, reason).not.toBe(REASONS[reason as keyof typeof REASONS]);
        expect(shown.root.textContent ?? "", reason).not.toMatch(NEVER);
      }
    });

    it("keeps 'The boiler is not heating' where the texts are not loaded or lack the reason", async () => {
      for (const texts of [null, () => "", (key: string) => (key.endsWith("below_threshold") ? "" : "x")]) {
        const shown = await boilerNow(standing("below_threshold"), { texts });
        expect(shown.strong).toBe(NOT_HEATING);
      }
    });

    describe("the widget's own loader of the plugin's texts (loadBackendTranslation)", () => {
      const DOMAIN = "vtherm_smart_boiler";
      /** The element's `hass` as the dashboard hands it on a change: a new object. */
      const withHass = async (
        shown: Awaited<ReturnType<typeof boilerNow>>,
        change: { language?: string; load?: Loader },
      ) => {
        const { host, element } = shown;
        const language = change.language ?? host.hass.language;
        (element as unknown as { hass: unknown }).hass = {
          ...host.hass,
          language,
          locale: { language },
          ...(change.load ? { loadBackendTranslation: change.load } : {}),
        };
        return shown.again();
      };

      it("asks for the plugin's entity texts, and says the sentence once they have arrived", async () => {
        let arrive!: (texts: Texts) => void;
        const load = vi.fn<Loader>(() => new Promise<Texts>((resolve) => { arrive = resolve; }));
        const shown = await boilerNow(standing("below_threshold"), { load });
        expect(load).toHaveBeenCalledTimes(1);
        expect(load).toHaveBeenCalledWith("entity", DOMAIN);
        // While the texts are on their way: the plain line, never an empty one or a raw code.
        expect(shown.strong).toBe(NOT_HEATING);
        arrive(PLUGIN_TEXTS.en);
        const after = await shown.again();
        expect(after.strong).toBe(REASONS.below_threshold);
        expect(after.root.textContent ?? "").not.toMatch(NEVER);
        expect(load).toHaveBeenCalledTimes(1);
      });

      it("says each of the three reasons from the loaded texts, and 'The boiler is not heating' for the others", async () => {
        const load = vi.fn<Loader>(async () => PLUGIN_TEXTS.en);
        for (const [reason, sentence] of Object.entries(REASONS)) {
          expect((await boilerNow(standing(reason), { load })).strong, reason).toBe(sentence);
        }
        for (const reason of ["no_demand", "not_controlling", "waiting_data", "gremlins", undefined]) {
          const shown = await boilerNow(standing(reason), { load });
          expect(shown.strong, String(reason)).toBe(NOT_HEATING);
        }
      });

      it("says 'The boiler is not heating' where loading the texts fails: no crash, no unhandled rejection", async () => {
        const unhandled: unknown[] = [];
        const watch = (reason: unknown) => void unhandled.push(reason);
        // Node's `process`, which the page's types do not know.
        const nodeProcess = (globalThis as unknown as { process: { on(e: string, f: (r: unknown) => void): void; off(e: string, f: (r: unknown) => void): void } }).process;
        nodeProcess.on("unhandledRejection", watch);
        try {
          const load = vi.fn<Loader>(() => Promise.reject(new Error("no texts")));
          const shown = await boilerNow(standing("below_threshold"), { load });
          expect(load).toHaveBeenCalledTimes(1);
          expect(shown.strong).toBe(NOT_HEATING);
          expect(shown.drawingText).toContain("idle · the pump runs");
          expect(shown.root.textContent ?? "").not.toMatch(NEVER);
          await new Promise((resolve) => setTimeout(resolve, 0));
          expect((await shown.again()).strong).toBe(NOT_HEATING);
        } finally {
          nodeProcess.off("unhandledRejection", watch);
        }
        expect(unhandled).toEqual([]);
      });

      it.each([
        ["nothing", undefined],
        ["null", null],
      ])("says 'The boiler is not heating' where Home Assistant resolves with %s", async (_, value) => {
        const load = vi.fn(async () => value) as unknown as Loader;
        const shown = await boilerNow(standing("below_threshold"), { load });
        expect(shown.strong).toBe(NOT_HEATING);
        expect(shown.root.textContent ?? "").not.toMatch(NEVER);
      });

      it("takes no texts where Home Assistant has no loader: the plain line, nothing asked", async () => {
        const shown = await boilerNow(standing("below_threshold"));
        expect(shown.strong).toBe(NOT_HEATING);
      });

      it("asks again when the language changes, and says the sentence in the new language", async () => {
        const load = vi.fn<Loader>(async () => PLUGIN_TEXTS.en);
        const shown = await boilerNow(standing("below_threshold"), { load });
        expect(shown.strong).toBe(REASONS.below_threshold);
        expect(load).toHaveBeenCalledTimes(1);
        // The same language again, with a new `hass`: not asked again.
        await withHass(shown, {});
        expect(load).toHaveBeenCalledTimes(1);
        // Polish: asked once more, and the Polish sentence is the line.
        const polish = vi.fn<Loader>(async () => PLUGIN_TEXTS.pl);
        const after = await withHass(shown, { language: "pl", load: polish });
        expect(polish).toHaveBeenCalledTimes(1);
        expect(polish).toHaveBeenCalledWith("entity", DOMAIN);
        expect(after.strong).toBe(PLUGIN_TEXTS.pl(reasonKey("below_threshold")));
        expect(after.strong).toBeTruthy();
        expect(after.strong).not.toBe(REASONS.below_threshold);
        expect(after.root.textContent ?? "").not.toMatch(NEVER);
      });

      it("goes back to 'The boiler is not heating' where the new language's texts fail to load", async () => {
        const shown = await boilerNow(standing("below_threshold"), { load: async () => PLUGIN_TEXTS.en });
        expect(shown.strong).toBe(REASONS.below_threshold);
        const after = await withHass(shown, { language: "pl", load: () => Promise.reject(new Error("no texts")) });
        expect(after.strong).not.toBe(REASONS.below_threshold);
        expect(after.strong).not.toMatch(NEVER);
        expect(after.strong).toBeTruthy();
      });
    });

    it("says nothing where the burner is lit, or the boiler is called", async () => {
      const lit = await boilerNow(standing("below_threshold", { [FLAME]: "on" }), { texts: PLUGIN_TEXTS.en });
      expect(lit.strong).toBe("The burner is lit");
      const called = await boilerNow(standing("below_threshold", { [CALL]: ["on", { call_reason: "below_threshold" }] }), { texts: PLUGIN_TEXTS.en });
      expect(called.strong).not.toContain(REASONS.below_threshold);
    });

    it("says nothing where no room calls, or the count is missing or no number", async () => {
      for (const count of [["0", { calling_zones: [], calling_circuits: [] }], ["unknown"], ["unavailable"], ["abc"], ["-1", { calling_circuits: ["1"] }]] as [string, Record<string, unknown>?][]) {
        for (const reason of Object.keys(REASONS)) {
          const shown = await boilerNow(standing(reason, { [DEMAND]: count as [string, Record<string, unknown>] }), { texts: PLUGIN_TEXTS.en });
          expect(shown.strong, `${count[0]} ${reason}`).toBe(NOT_HEATING);
        }
      }
    });

    it("says nothing for a reason that is not one of the three, and never a raw word", async () => {
      for (const reason of [undefined, null, 7, ["below_threshold"], "", "gremlins", "no_demand", "not_controlling", "waiting_data", "BELOW_THRESHOLD"]) {
        const shown = await boilerNow(standing(reason), { texts: (key) => key.split(".").pop() ?? "" });
        expect(shown.strong, JSON.stringify(reason)).toBe(NOT_HEATING);
        expect(shown.root.textContent ?? "", JSON.stringify(reason)).not.toMatch(/gremlins|NaN|undefined/);
      }
    });

    it("takes the Heat call's reason where Control state says another", async () => {
      const setup = standing("below_threshold", { [ENTITIES.control_state]: ["idle", { unknown_zones: [], call_reason: "boiler_fault" }] });
      expect((await boilerNow(setup, { texts: PLUGIN_TEXTS.en })).strong).toBe(REASONS.below_threshold);
      const other = standing("no_demand", { [ENTITIES.control_state]: ["idle", { unknown_zones: [], call_reason: "below_threshold" }] });
      expect((await boilerNow(other, { texts: PLUGIN_TEXTS.en })).strong).toBe(NOT_HEATING);
    });

    it("leaves the cut-off's sentence first where VT calls and the cut-off holds", async () => {
      const holding = standing("outdoor_cutoff", {
        [ENTITIES.control_state]: ["idle", {
          unknown_zones: [], call_reason: "outdoor_cutoff", outdoor_cutoff: "holding",
          outdoor_cutoff_since: "2026-12-18T08:00:00+00:00", outdoor_cutoff_threshold: 20, outdoor_cutoff_band: 1,
          curve_outdoor_now: 25.3, outdoor_source: "sensor",
        }],
      });
      const shown = await boilerNow(holding, { texts: PLUGIN_TEXTS.en });
      expect(shown.strong).toMatch(/held off above/i);
      expect(shown.strong).not.toContain(REASONS.below_threshold);
      expect(shown.drawingText).toContain("VT calls · held off, warm outdoors");
    });
  });
});

// ---------------------------------------------------------------------------- W38: the modulation in the last 24 h

// docs/en/development/plans/plan-w38-dashboard-modulation.md, "Unit tests": the widget "The last
// 24 h" puts the burner's modulation card at its bottom, under the day's charts, where a modulation
// signal is picked; it follows the scrubber and play, and the recorder is read once. Written from
// the plan: what the user sees, in the SDK's fake host, the recorder's read answered by the test.
const HOUR = 3600 * 1000;
const MOD = "sensor.otgw_modulation"; // FLAME, the flame's id, is declared above
const FLOW = "sensor.otgw_flow";
const OVERVIEW_TAG = "vtherm-smart-boiler-overview";
const MODULATION_TAG = "vtherm-smart-boiler-modulation";
const TIMELINE_TAG = "vtherm-smart-boiler-timeline";

type Part = HTMLElement & { updateComplete: Promise<unknown> };
type Reads = Record<string, unknown>[];

/** A recorded state `hoursAgo` before now, as the recorder's compact answer holds it. */
function rec(hoursAgo: number, s: string, a?: Record<string, unknown>) {
  return { lu: (Date.now() - hoursAgo * HOUR) / 1000, s, ...(a ? { a } : {}) };
}

/** A day with two burns (the flame on 8–6 h and 3–2 h ago): modulation 60 then 20, 90 then 40;
 * highest 90, mean (60 + 20 + 45 + 20) / 3 = 48.3 while burning. */
function recordedDay(): Record<string, unknown[]> {
  return {
    [FLAME]: [rec(24.5, "off"), rec(8, "on"), rec(6, "off"), rec(3, "on"), rec(2, "off")],
    [MOD]: [rec(24.5, "0"), rec(8, "60"), rec(7, "20"), rec(6, "0"), rec(3, "90"), rec(2.5, "40"), rec(2, "0")],
    [FLOW]: [rec(24.5, "30", { unit_of_measurement: "°C" }), rec(8, "50", { unit_of_measurement: "°C" }), rec(6, "35", { unit_of_measurement: "°C" })],
  };
}

/** The installation without one of its signals, or with the modulation's id as given. */
function installationWith(signals: Record<string, unknown>): Installation {
  return { ...INSTALLATION, signals } as unknown as Installation;
}
function withoutSignal(name: string): Installation {
  const { [name]: _left, ...signals } = INSTALLATION.signals;
  return installationWith(signals);
}
function withModulation(id: unknown): Installation {
  return installationWith({ ...INSTALLATION.signals, modulation: id });
}

/** The plugin's answers: the installation, and the recorder's read (`history`, or what it calls). */
function dayAnswering(history: unknown, installation: Installation = INSTALLATION, reads: Reads = []) {
  return (message: Readonly<Record<string, unknown>>) => {
    if (message.type === "vtherm_smart_boiler/installation") return installation;
    if (message.type === "history/history_during_period") {
      reads.push(message);
      return typeof history === "function" ? history() : history;
    }
    throw { code: "unknown_command", message: String(message.type) };
  };
}

/** What a part shows: its shadow root's text, whitespace squeezed. */
const squash = (text: string | null | undefined): string => (text ?? "").replace(/\s+/g, " ").trim();

/** The widget's overview and its two parts, once everything has settled. */
async function inside(root: ShadowRoot) {
  const overview = root.querySelector(OVERVIEW_TAG) as Part | null;
  const find = (tag: string) => (overview?.shadowRoot?.querySelector(tag) ?? null) as Part | null;
  for (let i = 0; i < 6; i += 1) {
    await settle();
    await overview?.updateComplete;
    await find(MODULATION_TAG)?.updateComplete;
    await find(TIMELINE_TAG)?.updateComplete;
  }
  const modulation = find(MODULATION_TAG);
  const timeline = find(TIMELINE_TAG);
  return { overview, modulation, timeline, mroot: modulation?.shadowRoot ?? null, troot: timeline?.shadowRoot ?? null };
}
type Inside = Awaited<ReturnType<typeof inside>>;

/** The modulation card as the user reads it. */
function cardOf(mroot: ShadowRoot | null) {
  const text = (selector: string) => squash(mroot?.querySelector(selector)?.textContent);
  return {
    text: squash(mroot?.textContent),
    title: text("h3"),
    hint: text(".muted.small"),
    big: text(".big"),
    figures: Object.fromEntries(
      [...(mroot?.querySelectorAll("dl > div") ?? [])].map((row) => [squash(row.querySelector("dt")?.textContent), squash(row.querySelector("dd")?.textContent)]),
    ) as Record<string, string>,
    chart: mroot?.querySelector(".chart") ?? null,
    line: mroot?.querySelector("path.line")?.getAttribute("d") ?? "",
    mark: mroot?.querySelector(".mark")?.getAttribute("style") ?? "",
    dot: mroot?.querySelector(".dot:not(.now)")?.getAttribute("style") ?? "",
    cursor: mroot?.querySelector(".cursor") ?? null,
    moment: text(".moment"),
    alerts: [...(mroot?.querySelectorAll('[role="alert"]') ?? [])].map((alert) => squash(alert.textContent)),
  };
}

/** The timeline's hint and alerts. */
function timelineOf(troot: ShadowRoot | null) {
  return {
    text: squash(troot?.textContent),
    hint: squash(troot?.querySelector(".head .muted.small")?.textContent),
    alerts: [...(troot?.querySelectorAll('[role="alert"]') ?? [])].map((alert) => squash(alert.textContent)),
  };
}

interface DayOptions {
  installation?: Installation;
  history?: unknown;
  states?: Record<string, string>;
  language?: string;
  narrow?: boolean;
  connection?: unknown;
}

/** The widget "The last 24 h" shown, its states set first (the flame on and 34 % by default). */
async function day(options: DayOptions = {}) {
  const reads: Reads = [];
  const history = "history" in options ? options.history : recordedDay();
  const { show, host, asked } = overview(dayAnswering(history, options.installation ?? INSTALLATION, reads), options.language ?? "en");
  const states = options.states ?? { [FLAME]: "on", [MOD]: "34" };
  for (const [id, state] of Object.entries(states)) host.hass.setState(id, state);
  if (options.connection) (host.hass as unknown as { connection: unknown }).connection = options.connection;
  const shown = await show<DashboardDay>(DAY_WIDGET_TAG, options.narrow ?? false);
  const parts = await inside(shown.root);
  return { ...shown, host, asked, reads, ...parts };
}

/** No raw key and no stray value in what a card shows. */
function expectPlain(text: string): void {
  expect(text).not.toMatch(/\b(modulation|timeline|range|panel)\.[a-z_0-9]+/);
  expect(text).not.toContain("undefined");
  expect(text).not.toContain("[object Object]");
  expect(text).not.toContain("NaN");
}

const REASONS_NOT_PICKED: [string, () => Installation][] = [
  ["a missing key", () => withoutSignal("modulation")],
  ["undefined", () => withModulation(undefined)],
  ["an empty string", () => withModulation("")],
  ["blanks", () => withModulation("   ")],
  ["a tab", () => withModulation("\t")],
  ["null", () => withModulation(null)],
  ["a number", () => withModulation(5)],
  ["zero", () => withModulation(0)],
  ["true", () => withModulation(true)],
  ["an object", () => withModulation({})],
  ["a list", () => withModulation([])],
];

describe("the last 24 h with the burner's modulation (W38)", () => {
  it("shows the modulation card under the timeline, plain, in the widget's one box", async () => {
    const shown = await day();
    const overviewPart = shown.overview as unknown as HTMLElement & { parts: unknown; modulationBelow: unknown };
    expect(overviewPart.parts).toEqual(["timeline", "modulation"]);
    expect(overviewPart.hasAttribute("plain")).toBe(true);
    expect(overviewPart.hasAttribute("modulation-below")).toBe(true);
    expect(overviewPart.modulationBelow).toBe(true);
    expect(shown.modulation).not.toBeNull();
    expect(shown.timeline).not.toBeNull();
    // The modulation follows the timeline in the overview's shadow root.
    const follows = (shown.timeline as Node).compareDocumentPosition(shown.modulation as Node) & Node.DOCUMENT_POSITION_FOLLOWING;
    expect(follows).toBeTruthy();
    expect(shown.modulation?.hasAttribute("plain")).toBe(true);
    expect(shown.timeline?.hasAttribute("plain")).toBe(true);
    noBoxOfItsOwn(shown.root);
    // One installation read and one read of the recorder, asking for the modulation's entity.
    expect(shown.asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
    expect(shown.reads).toHaveLength(1);
    expect(shown.reads[0].type).toBe("history/history_during_period");
    expect(shown.reads[0].entity_ids).toContain(MOD);
    // No service is called.
    expect(shown.host.hass.serviceCalls).toEqual([]);
  });

  it("says Burner modulation, the hint of the last 24 h, the value now, the highest and the mean, and draws the chart", async () => {
    const shown = await day();
    const card = cardOf(shown.mroot);
    expect(card.title).toBe("Burner modulation");
    expect(card.hint).toBe(localize("en", "modulation.hint", { range: "The last 24 h" }));
    expect(card.hint).toContain("The last 24 h");
    expect(card.big).toBe("34 %");
    expect(card.figures).toEqual({ Highest: "90 %", "Mean while burning": "48 %" });
    expect(card.chart).not.toBeNull();
    expect(card.line.startsWith("M")).toBe(true);
    expect(card.line.match(/M/g)).toHaveLength(2); // two burns, two pieces; the line breaks between
    expect(card.alerts).toEqual([]);
    expectPlain(card.text);
  });

  it("says it all in Polish, from the Polish texts, with no raw key", async () => {
    const shown = await day({ language: "pl", narrow: true });
    const card = cardOf(shown.mroot);
    expect(card.title).toBe("Modulacja palnika");
    expect(card.hint).toBe(localize("pl", "modulation.hint", { range: "Ostatnie 24 h" }));
    expect(card.hint).toContain("Ostatnie 24 h");
    expect(card.big).toBe("34 %");
    expect(card.figures).toEqual({ Najwyższa: "90 %", "Średnia przy paleniu": "48 %" });
    expect(card.chart).not.toBeNull();
    expectPlain(card.text);
    expect(card.text).not.toContain("Highest");
  });

  it("leaves the modulation out where no signal is picked: the timeline as today, nothing of the card", async () => {
    const shown = await day({ installation: withoutSignal("modulation") });
    const overviewPart = shown.overview as unknown as HTMLElement & { parts: unknown };
    expect(overviewPart.parts).toEqual(["timeline"]);
    expect(overviewPart.hasAttribute("plain")).toBe(true);
    expect(shown.modulation).toBeNull();
    expect(shown.timeline).not.toBeNull();
    const everything = squash(shown.root.textContent) + squash(shown.overview?.shadowRoot?.textContent) + timelineOf(shown.troot).text;
    expect(everything).not.toContain("Burner modulation");
    expect(everything).not.toContain(localize("en", "modulation.not_mapped"));
    expect(shown.overview?.shadowRoot?.querySelector(MODULATION_TAG)).toBeNull();
    noBoxOfItsOwn(shown.root);
    expect(shown.reads).toHaveLength(1);
    expect(shown.reads[0].entity_ids).not.toContain(MOD);
    expect(shown.asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
  });

  for (const [name, installation] of REASONS_NOT_PICKED) {
    it(`leaves the modulation out for a signal that is ${name} (a broken answer): no error, no crash`, async () => {
      const shown = await day({ installation: installation() });
      const overviewPart = shown.overview as unknown as HTMLElement & { parts: unknown };
      expect(overviewPart.parts).toEqual(["timeline"]);
      expect(shown.modulation).toBeNull();
      expect(shown.timeline).not.toBeNull();
      expect(shown.root.querySelector('[role="alert"]')).toBeNull();
      expect(timelineOf(shown.troot).alerts).toEqual([]);
      const everything = squash(shown.root.textContent) + squash(shown.overview?.shadowRoot?.textContent) + timelineOf(shown.troot).text;
      expect(everything).not.toContain("Burner modulation");
      expect(everything).not.toContain(localize("en", "modulation.not_mapped"));
      expect(shown.overview?.shadowRoot?.querySelector(MODULATION_TAG)).toBeNull();
      // The read the recorder gets holds no id that is blank or no text.
      expect(shown.reads).toHaveLength(1);
      const ids = shown.reads[0].entity_ids as unknown[];
      expect(ids.every((id) => typeof id === "string" && id.trim().length > 0)).toBe(true);
    });
  }

  describe("the value now, for a signal that is picked", () => {
    for (const state of ["unavailable", "unknown", "", "abc", "NaN", "Infinity", "-Infinity"]) {
      it(`is — and never 0 % for the state "${state}"`, async () => {
        const shown = await day({ states: { [FLAME]: "on", [MOD]: state } });
        const card = cardOf(shown.mroot);
        expect(card.big).toBe("—");
        expect(card.big).not.toContain("0 %");
        expect(card.text).not.toContain("NaN");
        expect(card.text).not.toContain("Infinity");
        expect(card.alerts).toEqual([]);
        // The day is still drawn from the recorder.
        expect(card.chart).not.toBeNull();
      });
    }

    it("is — where the entity is missing from the states", async () => {
      const shown = await day({ states: { [FLAME]: "on" } });
      const card = cardOf(shown.mroot);
      expect(card.big).toBe("—");
      expect(card.chart).not.toBeNull();
    });

    it("is the number with a percent sign for a number, 34 % for 34", async () => {
      expect(cardOf((await day({ states: { [FLAME]: "on", [MOD]: "34" } })).mroot).big).toBe("34 %");
      expect(cardOf((await day({ states: { [FLAME]: "on", [MOD]: "0" } })).mroot).big).toBe("0 %");
    });

    it("is Burner off where the flame is off, whatever the signal says", async () => {
      for (const state of ["0", "34", "unavailable"]) {
        const shown = await day({ states: { [FLAME]: "off", [MOD]: state } });
        const card = cardOf(shown.mroot);
        expect(card.big, state).toBe("Burner off");
        expect(card.big).not.toContain("%");
      }
    });
  });

  describe("outside 0–100 %, as the page does", () => {
    it("shows 130 as reported and draws the line and the highest mark at the chart's top edge", async () => {
      const history = { [FLAME]: [rec(24.5, "on")], [MOD]: [rec(24.5, "20"), rec(6, "130")] };
      const shown = await day({ history, states: { [FLAME]: "on", [MOD]: "130" } });
      const card = cardOf(shown.mroot);
      expect(card.big).toBe("130 %");
      expect(card.figures.Highest).toBe("130 %");
      expect(card.mark).toContain("top: 0.00%");
      expect(card.dot).toContain("top: 0.00%");
      expect(card.line).toMatch(/ 0\.0(?=L|M|$)/);
    });

    it("draws -5 at the bottom edge, never above it", async () => {
      const history = { [FLAME]: [rec(24.5, "on")], [MOD]: [rec(6, "-5")] };
      const shown = await day({ history, states: { [FLAME]: "on", [MOD]: "-5" } });
      const card = cardOf(shown.mroot);
      expect(card.big).toBe("-5 %");
      expect(card.figures.Highest).toBe("-5 %");
      expect(card.mark).toContain("top: 100.00%");
      expect(card.line).toMatch(/ 140\.0(?=L|M|$)/);
      expect(card.line).not.toMatch(/ -\d/);
    });
  });

  describe("the history", () => {
    it("says Nothing recorded for an answer with nothing for the modulation: no chart, no alert, the timeline drawn", async () => {
      const full = recordedDay();
      const history = { [FLAME]: full[FLAME], [FLOW]: full[FLOW] };
      const shown = await day({ history });
      const card = cardOf(shown.mroot);
      expect(card.text).toContain("Nothing recorded in the time shown.");
      expect(card.chart).toBeNull();
      expect(card.alerts).toEqual([]);
      expect(timelineOf(shown.troot).alerts).toEqual([]);
      expect(timelineOf(shown.troot).text).not.toContain(localize("en", "timeline.no_history"));
    });

    it("says Nothing recorded for an empty answer, and the timeline its own no-history line", async () => {
      const shown = await day({ history: {} });
      const card = cardOf(shown.mroot);
      expect(card.text).toContain("Nothing recorded in the time shown.");
      expect(card.chart).toBeNull();
      expect(card.alerts).toEqual([]);
      expect(timelineOf(shown.troot).text).toContain(localize("en", "timeline.no_history"));
      expect(timelineOf(shown.troot).alerts).toEqual([]);
      // The value now is still the state's.
      expect(card.big).toBe("34 %");
    });

    it("breaks the line at recorded values that are no numbers, with no dive to 0", async () => {
      const history = {
        [FLAME]: [rec(24.5, "on")],
        [MOD]: [rec(10, "60"), rec(8, "abc"), rec(6, "40"), rec(5, "unavailable"), rec(4, "NaN"), rec(3, "20")],
      };
      const shown = await day({ history });
      const card = cardOf(shown.mroot);
      expect(card.chart).not.toBeNull();
      expect(card.line.match(/M/g)).toHaveLength(3); // three pieces, broken at each value that is no number
      expect(card.line).not.toMatch(/ 140\.0/); // no point at 0 %, the chart's bottom edge
      expect(card.figures.Highest).toBe("60 %");
      expect(card.figures["Mean while burning"]).toBe("37 %"); // (60·2 + 40·1 + 20·3) / 6 h
      expectPlain(card.text);
    });

    it("says the history could not be read, in both parts, for a refused read — nothing else", async () => {
      const shown = await day({
        history: () => {
          throw { code: "unknown_error", message: "boom" };
        },
      });
      const card = cardOf(shown.mroot);
      expect(card.alerts).toEqual([localize("en", "modulation.error", { message: "boom" })]);
      expect(timelineOf(shown.troot).alerts).toEqual([localize("en", "timeline.error", { message: "boom" })]);
      expect(card.chart).toBeNull();
      expect(card.text).not.toContain("Nothing recorded");
      expect(shown.root.querySelector('[role="alert"]')).toBeNull(); // the widget's own is not one
      expect(shown.reads).toHaveLength(1);
    });

    it("says it is reconnecting after a dropped connection, and reads again once it is back, once", async () => {
      const connection = {
        listeners: [] as Array<() => void>,
        addEventListener(_event: string, listener: () => void) {
          this.listeners.push(listener);
        },
        removeEventListener(_event: string, listener: () => void) {
          const at = this.listeners.indexOf(listener);
          if (at >= 0) this.listeners.splice(at, 1);
        },
        ready() {
          this.listeners.slice().forEach((listener) => listener());
        },
      };
      let attempts = 0;
      const shown = await day({
        connection,
        history: () => {
          attempts += 1;
          if (attempts === 1) throw { code: 3, message: "Connection lost" };
          return recordedDay();
        },
      });
      const waiting = localize("en", "panel.reconnecting");
      expect(cardOf(shown.mroot).text).toContain(waiting);
      expect(timelineOf(shown.troot).text).toContain(waiting);
      expect(cardOf(shown.mroot).alerts).toEqual([]);
      expect(timelineOf(shown.troot).alerts).toEqual([]);
      expect(cardOf(shown.mroot).chart).toBeNull();
      connection.ready(); // the connection is back
      const back: Inside = await inside(shown.root);
      expect(attempts).toBe(2);
      expect(cardOf(back.mroot).text).not.toContain(waiting);
      expect(timelineOf(back.troot).text).not.toContain(waiting);
      expect(cardOf(back.mroot).chart).not.toBeNull();
      expect(cardOf(back.mroot).big).toBe("34 %");
      await inside(shown.root);
      expect(attempts).toBe(2); // one read per connection, not one for each part
      expect(shown.asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
    });
  });

  describe("the flame not shown", () => {
    it("says the hint without the flame, no mean, and the value as reported, never Burner off", async () => {
      const history = { [MOD]: [rec(24.5, "0"), rec(8, "60"), rec(6, "0")] };
      const shown = await day({ installation: withoutSignal("flame"), history, states: { [MOD]: "0" } });
      const card = cardOf(shown.mroot);
      expect(card.hint).toBe(localize("en", "modulation.hint_no_flame", { range: "The last 24 h" }));
      expect(card.figures["Mean while burning"]).toBe("—");
      expect(card.figures.Highest).toBe("60 %");
      expect(card.big).toBe("0 %");
      expect(card.text).not.toContain("Burner off");
      expect(card.chart).not.toBeNull();
    });

    it("shows the value, as the page does, where the flame is unavailable", async () => {
      const shown = await day({ states: { [FLAME]: "unavailable", [MOD]: "34" } });
      const card = cardOf(shown.mroot);
      expect(card.big).toBe("34 %");
      expect(card.text).not.toContain("Burner off");
    });

    it("shows the value for a flame id that is blank or no text", async () => {
      for (const flame of ["", "   ", null, 5]) {
        const installation = installationWith({ ...INSTALLATION.signals, flame });
        const shown = await day({ installation, history: { [MOD]: [rec(8, "60")] }, states: { [MOD]: "34" } });
        const card = cardOf(shown.mroot);
        expect(card.big, String(flame)).toBe("34 %");
        expect(card.alerts).toEqual([]);
      }
    });
  });

  describe("the scrubber and play", () => {
    it("draws the cursor and the moment's chip with the value then, from the timeline's at-change", async () => {
      const shown = await day();
      const at = Date.now() - 7.5 * HOUR; // inside the first burn, at 60 %
      shown.timeline?.dispatchEvent(new CustomEvent("at-change", { detail: at }));
      const moved = await inside(shown.root);
      expect((moved.modulation as unknown as { at: unknown }).at).toBe(at);
      const card = cardOf(moved.mroot);
      expect(card.cursor).not.toBeNull();
      expect(card.moment).toContain("60 %");
      expect(card.big).toBe("60 %"); // the states at that moment
      expect(shown.reads).toHaveLength(1); // the recorder is not asked again
    });

    it("says Burner off for a moment the flame was off", async () => {
      const shown = await day();
      const at = Date.now() - 5 * HOUR; // between the burns
      shown.timeline?.dispatchEvent(new CustomEvent("at-change", { detail: at }));
      const moved = await inside(shown.root);
      const card = cardOf(moved.mroot);
      expect(card.cursor).not.toBeNull();
      expect(card.moment).toContain("Burner off");
      expect(card.big).toBe("Burner off");
      expect(card.moment).not.toContain("0 %");
    });

    it("draws no cursor for at-change null: back to now", async () => {
      const shown = await day();
      shown.timeline?.dispatchEvent(new CustomEvent("at-change", { detail: Date.now() - 7.5 * HOUR }));
      expect(cardOf((await inside(shown.root)).mroot).cursor).not.toBeNull();
      shown.timeline?.dispatchEvent(new CustomEvent("at-change", { detail: null }));
      const back = await inside(shown.root);
      const card = cardOf(back.mroot);
      expect(card.cursor).toBeNull();
      expect(card.moment).toBe("");
      expect(card.big).toBe("34 %");
    });

    it("hands the modulation the moment the timeline sends while it plays", async () => {
      const shown = await day();
      const sent: unknown[] = [];
      shown.root.addEventListener("at-change", (event) => sent.push((event as CustomEvent).detail));
      const play = shown.troot?.querySelector("button.play") as HTMLButtonElement;
      play.click(); // the timeline sends its first moment at once, and goes on by itself
      const playing = await inside(shown.root);
      play.click(); // pause: no timer is left running
      expect(sent.length).toBeGreaterThan(0);
      expect(typeof sent[0]).toBe("number");
      expect((playing.modulation as unknown as { at: unknown }).at).toBe(sent[0]);
      expect(cardOf(playing.mroot).cursor).not.toBeNull();
      expect(shown.reads).toHaveLength(1);
    });
  });

  it("goes on with the day while open: a new state of the signal shows at once and joins the history, with no new read", async () => {
    const shown = await day();
    expect(cardOf(shown.mroot).big).toBe("34 %");
    shown.host.hass.setState(MOD, "57");
    shown.element.hass = { ...(shown.element.hass as object) } as typeof shown.element.hass;
    const later = await inside(shown.root);
    expect(cardOf(later.mroot).big).toBe("57 %");
    const history = (later.overview as unknown as { history: Record<string, { state: string }[]> }).history;
    expect(history[MOD].at(-1)?.state).toBe("57");
    expect(shown.reads).toHaveLength(1);
    expect(shown.asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(1);
  });

  describe("the timeline's hint (W38-D4)", () => {
    for (const language of ["en", "pl"]) {
      for (const [name, installation] of [
        ["with the modulation", INSTALLATION],
        ["without it", withoutSignal("modulation")],
      ] as const) {
        it(`stays "the charts, the boiler's states and the legends" ${name}, in ${language}`, async () => {
          const shown = await day({ installation, language });
          const hint = timelineOf(shown.troot).hint;
          expect(hint).toBe(squash(localize(language, "timeline.hint_alone")));
          expect(hint).not.toBe(squash(localize(language, "timeline.hint")));
          if (language === "en") {
            expect(hint).toContain("the charts, the boiler's states and the legends show that moment");
            expect(hint).not.toContain("the tiles, the schematic");
          } else {
            expect(hint).toContain("wykresy, stany kotła i legendy");
            expect(hint).not.toContain("kafelki");
          }
        });
      }
    }
  });

  describe("a broken signal elsewhere (W38-D2)", () => {
    for (const bad of ["", "   ", 5, {}, null]) {
      it(`reads once, asks for ids with content only, and shows no alert, for a flow signal ${JSON.stringify(bad)}`, async () => {
        const installation = installationWith({ ...INSTALLATION.signals, flow: bad });
        const shown = await day({ installation });
        expect(shown.reads).toHaveLength(1);
        const ids = shown.reads[0].entity_ids as unknown[];
        expect(ids.every((id) => typeof id === "string" && id.trim().length > 0)).toBe(true);
        expect(ids).toContain(MOD);
        expect(ids).toContain(FLAME);
        expect(cardOf(shown.mroot).alerts).toEqual([]);
        expect(timelineOf(shown.troot).alerts).toEqual([]);
        expect(cardOf(shown.mroot).chart).not.toBeNull();
      });
    }

    it("asks for no id that is blank where a plugin entity, the weather or the heat demand is blank", async () => {
      const installation = {
        ...INSTALLATION,
        entities: { ...ENTITIES, control_state: "   ", control_setpoint: 5 },
        weather: "  ",
        heat_demand: {},
        hot_water_controls: { dhw_setpoint_control: "", dhw_enable_control: null },
      } as unknown as Installation;
      const shown = await day({ installation });
      expect(shown.reads).toHaveLength(1);
      const ids = shown.reads[0].entity_ids as unknown[];
      expect(ids.every((id) => typeof id === "string" && id.trim().length > 0)).toBe(true);
      expect(cardOf(shown.mroot).alerts).toEqual([]);
      expect(timelineOf(shown.troot).alerts).toEqual([]);
    });
  });
});

describe("Boiler now's Modulation row (W38-D2)", () => {
  for (const [name, installation] of REASONS_NOT_PICKED) {
    it(`has no Modulation row for a signal that is ${name}, and the other rows stay`, async () => {
      const { show, host } = overview(answering(ALL_WELL, installation()));
      host.hass.setState("sensor.otgw_flow", "45.0", { unit_of_measurement: "°C" });
      host.hass.setState(MOD, "34");
      const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
      const values = valuesOf(root);
      expect("modulation" in values).toBe(false);
      expect(values.flow).toBe("45.0 °C");
      expect(groupsOf(root).boiler ?? []).not.toContain("modulation");
      expect(squash(root.textContent)).not.toContain("[object Object]");
    });
  }

  for (const state of ["unavailable", "unknown", "", "abc", "NaN", "Infinity"]) {
    it(`shows the row with — for a picked signal whose state is "${state}", never 0 %`, async () => {
      const { show, host } = overview(answering(ALL_WELL));
      host.hass.setState(MOD, state);
      const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
      expect(valuesOf(root).modulation).toBe("—");
    });
  }

  it("shows the row with 34 % for 34, and the row's place in the boiler's group as before", async () => {
    const { show, host } = overview(answering(ALL_WELL));
    host.hass.setState(MOD, "34");
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    expect(valuesOf(root).modulation).toBe("34 %");
    expect(groupsOf(root).boiler?.[0]).toBe("modulation");
  });
});

describe("every place agrees on whether the modulation signal is picked (W38-D2)", () => {
  const CASES: [string, () => Installation, boolean][] = [
    ["an entity id", () => withModulation(MOD), true],
    ...REASONS_NOT_PICKED.map(([name, installation]) => [name, installation, false] as [string, () => Installation, boolean]),
  ];

  for (const [name, installation, picked] of CASES) {
    it(`for ${name}: the rule, the card, the widget, Boiler now and the read say the same`, async () => {
      const inst = installation();
      // The rule and the card.
      expect(pickedId((inst.signals as Record<string, unknown>).modulation)).toBe(picked);
      expect(modulationNow(inst, {}).kind === "not_mapped").toBe(!picked);
      const { SmartBoilerModulation } = await import("./modulation-card");
      expect(SmartBoilerModulation).toBeDefined();
      const card = document.createElement(MODULATION_TAG) as Part & { hass: unknown; installation: unknown };
      card.hass = { language: "en", states: {} };
      card.installation = inst;
      document.body.append(card);
      await card.updateComplete;
      const notPicked = localize("en", "modulation.not_mapped");
      expect(squash(card.shadowRoot?.textContent).includes(notPicked), "the card").toBe(!picked);
      card.remove();
      // The widget.
      const shown = await day({ installation: inst });
      expect(shown.modulation !== null, "the widget").toBe(picked);
      // The read.
      const ids = shown.reads[0].entity_ids as unknown[];
      expect(ids.includes(MOD), "the read").toBe(picked);
      expect(ids.every((id) => typeof id === "string" && id.trim().length > 0)).toBe(true);
      expect(watchedEntities(inst).includes(MOD)).toBe(picked);
      // Boiler now.
      const { show, host } = overview(answering(ALL_WELL, inst));
      host.hass.setState(MOD, "34");
      const now = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
      expect("modulation" in valuesOf(now.root), "Boiler now").toBe(picked);
    });
  }
});
