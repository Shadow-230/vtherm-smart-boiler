// @vitest-environment happy-dom
// The Overview's widgets drawn in the SDK's fake dashboard (docs/en/development/plans/
// plan-vtherm-dashboard.md, VD3), with only what the dashboard gives them: all well, an alarm
// above a warning with its "Why?", the check points, "—" for a missing value, and no card of
// their own — the dashboard draws it.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import { alarmsOf, counts, summaryOf, type AlarmsView, type CheckPoint } from "./alarms";
import { DashboardAlarms, DashboardBoilerNow, DashboardDay, DashboardInstallation } from "./dashboard-widgets";
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, DAY_WIDGET_TAG, INSTALLATION_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import type { Installation } from "./types";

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

function answering(view: AlarmsView | (() => never)) {
  return (message: Readonly<Record<string, unknown>>) => {
    if (message.type === "vtherm_smart_boiler/alarms") return typeof view === "function" ? view() : view;
    if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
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

describe("the Boiler now widget", () => {
  it("shows the boiler from Home Assistant's states, with the alarms' line", async () => {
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
    const values = Object.fromEntries(
      [...root.querySelectorAll(".value-row")].map((row) => [row.getAttribute("data-key"), row.querySelector("dd")?.textContent?.trim()]),
    );
    expect(values).toEqual({
      modulation: "35 %",
      flow: "45.0 °C",
      return: "38.0 °C",
      curve: "41.0 °C",
      pressure: "1.5 bar",
      hot_water: "Not now",
    });
    expect(root.querySelector(".alarms-line")?.textContent).toContain("Alarms: 1 · Warnings: 1");
    noBoxOfItsOwn(root);
    // The whole width, in one line: the state and the alarms' line beside the values, which
    // wrap under it only where the widget is narrow.
    expect(root.querySelector(".now > .state > .status")).not.toBeNull();
    expect(root.querySelector(".now > .state > .alarms-line")).not.toBeNull();
    expect(root.querySelector(".now > dl.values")).not.toBeNull();
    const css = String(DashboardBoilerNow.styles);
    expect(css).toMatch(/\.now \{[^}]*display: flex;[^}]*flex-wrap: wrap/);
    expect(css).toMatch(/\.values \{[^}]*flex: 1 1/);
  });

  it("shows — for a value it cannot read, never 0, and leaves out what is not set up", async () => {
    const { show, host } = overview(answering(ALL_WELL));
    host.hass.setState("sensor.otgw_flow", "unavailable");
    host.hass.setState("sensor.otgw_pressure", "unknown");
    const { root } = await show<DashboardBoilerNow>(BOILER_NOW_WIDGET_TAG);
    const values = Object.fromEntries(
      [...root.querySelectorAll(".value-row")].map((row) => [row.getAttribute("data-key"), row.querySelector("dd")?.textContent?.trim()]),
    );
    expect(values.flow).toBe("—");
    expect(values.pressure).toBe("—");
    expect(values.modulation).toBe("—");
    expect(values.hot_water).toBe("—");
    expect(Object.values(values)).not.toContain("0");
    expect("outdoor" in values).toBe(false); // no outdoor sensor or weather picked
    expect(root.querySelector(".alarms-line")?.textContent).toContain("No alarm or warning");
  });
});

describe("the installation and the last 24 h", () => {
  it("draw the page's own schematic and day, without their box", async () => {
    const { show, asked } = overview(answering(ALL_WELL));
    const installation = await show<DashboardInstallation>(INSTALLATION_WIDGET_TAG);
    const schematic = installation.root.querySelector("vtherm-smart-boiler-schematic") as HTMLElement & {
      installation: unknown;
    };
    expect(schematic.installation).toBe(INSTALLATION);
    expect(schematic.hasAttribute("plain")).toBe(true);
    expect(schematic.hasAttribute("compact")).toBe(true); // the schematic's variant for a widget
    noBoxOfItsOwn(installation.root);

    const day = await show<DashboardDay>(DAY_WIDGET_TAG, true);
    const overviewPart = day.root.querySelector("vtherm-smart-boiler-overview") as HTMLElement & { parts: unknown };
    expect(overviewPart.parts).toEqual(["timeline"]);
    expect(overviewPart.hasAttribute("plain")).toBe(true);
    noBoxOfItsOwn(day.root);
    expect(asked.filter((type) => type === "vtherm_smart_boiler/installation")).toHaveLength(2);
  });

  it("drop their box only where they are told to: the page and the cards keep theirs", async () => {
    const { SmartBoilerSchematic } = await import("./schematic-card");
    const { SmartBoilerTimeline } = await import("./timeline-card");
    for (const element of [SmartBoilerSchematic, SmartBoilerTimeline]) {
      expect(String(element.styles)).toContain(":host([plain]) .card");
      expect(new element().hasAttribute("plain")).toBe(false);
    }
  });
});

describe("the widgets' look, as the dashboard's own tiles", () => {
  const sheets = [DashboardAlarms, DashboardBoilerNow, DashboardInstallation, DashboardDay].map((element) =>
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
