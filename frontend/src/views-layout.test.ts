// @vitest-environment happy-dom
// The Boiler page's views, shared with the dashboard's widgets and tab, laid out as the page's
// Overview is (docs/en/development/plans/plan-u-dashboard-ui.md, U4; the owner, 2026-12-07:
// "windows apart, without borders … far from our design"). happy-dom lays nothing out: these check
// the structure, the sizes set and the classes; the screenshots (`npm run screenshots`) measure.
import { describe, expect, it } from "vitest";
import { SCALE, SmartBoilerSchematic, WIDGET_SCALE, drawingSize } from "./schematic-card";
import { viewBoxOf } from "./schematic";
import type { CircuitInfo, HomeAssistant, Installation } from "./types";

const circuit = (id: string, name = id): CircuitInfo => ({
  id, name, control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
  zones: [{ entity_id: "climate.a", emitter: "radiator" }],
});

const installation = (circuits: number, name?: string): Installation =>
  ({
    entry_id: "e", title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: Array.from({ length: circuits }, (_, k) => circuit(`c${k}`, name ?? `c${k}`)),
    signals: {}, weather: null, entities: {}, curve: null, short_burn_min: 10,
  }) as unknown as Installation;

const hass = (language = "en") => ({ language, locale: { language }, states: {} }) as unknown as HomeAssistant;

async function mounted<T extends HTMLElement & { updateComplete: Promise<boolean> }>(element: T): Promise<T> {
  document.body.append(element);
  await element.updateComplete;
  return element;
}

describe("the installation's schematic, sized to what it holds", () => {
  it("is at most 500 px high, 640 wide for one circuit and 1000 for four, the same on the page and in the dashboard", () => {
    // The owner, 2026-12-13: too small on a laptop at 300 px, and smaller on the dashboard's Smart
    // Boiler tab than in Boiler now — one size in both places.
    expect(drawingSize(viewBoxOf(installation(1)))).toEqual({ width: 640, height: 500 });
    expect(drawingSize(viewBoxOf(installation(4)))).toEqual({ width: 1000, height: 500 });
    for (const n of [1, 2, 3, 4, 5]) {
      const page = drawingSize(viewBoxOf(installation(n)));
      expect(page.height).toBeLessThanOrEqual(500);
      expect(page.width).toBeLessThanOrEqual(n === 1 ? 667 : 1000);
      expect(drawingSize(viewBoxOf(installation(n)), WIDGET_SCALE)).toEqual(page);
    }
    // Its words at their largest: 15.5 px, the values 17 (15.5 and 17 units).
    expect(15.5 * SCALE).toBeGreaterThanOrEqual(12);
    expect(17 * SCALE).toBeGreaterThanOrEqual(13);
    expect(WIDGET_SCALE).toBe(SCALE);
  });

  it("draws its box, at most its size, centred, its words in its own units", async () => {
    for (const [n, width] of [[1, 640], [4, 1000]] as const) {
      const element = new SmartBoilerSchematic();
      element.hass = hass();
      element.installation = installation(n);
      await mounted(element);
      const root = element.shadowRoot as ShadowRoot;
      expect(root.querySelector("svg")?.getAttribute("viewBox")).toBe(`0 70 ${width} 500`);
      const style = root.querySelector(".drawing")?.getAttribute("style") ?? "";
      expect(style).toContain(`--sb-vbw: ${width}`);
      expect(style).toContain(`max-width: ${width * SCALE}px`);
      element.remove();
    }
    const css = String(SmartBoilerSchematic.styles);
    expect(css).toMatch(/\.drawing \{[^}]*margin: 0 auto/);
    expect(css).toMatch(/\.drawing \{[^}]*container: sb-drawing \/ inline-size/);
    expect(css).toContain("calc(15.5 * var(--sb-u))");
    expect(css).not.toMatch(/\d(\.\d+)?cqw,/); // no word sized by the card's width any more
    // The Boiler page's cards' inner spacing, on all four sides.
    expect(css).toMatch(/\.card \{[^}]*padding: 16px;/);
    // A narrow card's legend is compact, as the widget's is.
    expect(css).toMatch(/@container sb-card \(max-width: 480px\) \{\s*\.legend \{[^}]*font-size: 11px/);
  });

  it("is drawn at the scale it is given — the dashboard's Boiler now, larger —, its values' least size the card's", async () => {
    const element = new SmartBoilerSchematic();
    element.hass = hass();
    element.installation = installation(1);
    expect(element.scale).toBe(SCALE);
    element.scale = WIDGET_SCALE;
    await mounted(element);
    const style = element.shadowRoot?.querySelector(".drawing")?.getAttribute("style") ?? "";
    expect(style).toContain(`max-width: ${640 * WIDGET_SCALE}px`);
    expect(String(SmartBoilerSchematic.styles)).toContain("clamp(var(--sb-value-min, 9px), calc(17 * var(--sb-u)), 13px)");
    element.remove();
  });

  it('names a circuit without a name of its own "Circuit 1", in the list a narrow card shows', async () => {
    const element = new SmartBoilerSchematic();
    element.hass = hass("pl");
    element.installation = installation(1, "1");
    await mounted(element);
    const names = [...(element.shadowRoot?.querySelectorAll(".circuits .strong, .named .name") ?? [])].map((e) => e.textContent);
    expect(names).toEqual(["Obieg 1", "Obieg 1"]);
    element.remove();
  });
});

describe("the Overview's tiles", () => {
  const flame = {
    entity_id: "binary_sensor.flame", state: "on", attributes: {},
    last_changed: "2026-12-07T10:00:00Z", last_updated: "2026-12-07T10:00:00Z",
  };
  const shownWith = async (signals: Record<string, string>, states: Record<string, unknown>) => {
    await import("./overview");
    const element = document.createElement("vtherm-smart-boiler-overview") as HTMLElement & {
      hass: unknown; installation: unknown; parts: string[]; updateComplete: Promise<boolean>;
    };
    element.parts = ["status"];
    element.hass = { ...hass(), states, user: { is_admin: true } };
    element.installation = { ...installation(0), signals };
    await mounted(element);
    return element;
  };

  it("fill their row at any width: as many columns as tiles, or half of them, or two", async () => {
    const states = {
      "binary_sensor.flame": flame,
      "sensor.flow": { ...flame, entity_id: "sensor.flow", state: "41", attributes: { unit_of_measurement: "°C" } },
      "sensor.return": { ...flame, entity_id: "sensor.return", state: "34", attributes: { unit_of_measurement: "°C" } },
    };
    const element = await shownWith({ flame: "binary_sensor.flame", flow: "sensor.flow", return: "sensor.return" }, states);
    const root = element.shadowRoot as ShadowRoot;
    const grid = root.querySelector(".tiles .tile-grid") as HTMLElement;
    const tiles = grid.querySelectorAll(":scope > .tile");
    expect(tiles.length).toBe(3);
    // Three tiles: one row of three, two rows of two (the last one across both) on a phone.
    const style = grid.getAttribute("style") ?? "";
    expect(style).toContain("--tiles: 3");
    expect(style).toContain("--half: 3");
    expect(style).toContain("--last-half: 1");
    expect(style).toContain("--last-two: 2");
    // VT's thresholds below the tiles, a row of their own: never a grid item spanning the tiles'
    // columns, which kept the empty columns of a wide screen open at the row's right.
    expect(grid.querySelector("vtherm-smart-boiler-vt-thresholds")).toBeNull();
    expect(root.querySelector(".tiles > vtherm-smart-boiler-vt-thresholds")).not.toBeNull();
    const css = String((customElements.get("vtherm-smart-boiler-overview") as unknown as { styles: unknown }).styles);
    expect(css).toMatch(/@container sb-tiles \(max-width: 959px\)/);
    expect(css).toMatch(/@container sb-tiles \(max-width: 479px\)/);
    const thresholds = String((customElements.get("vtherm-smart-boiler-vt-thresholds") as unknown as { styles: unknown }).styles);
    expect(thresholds).not.toContain("grid-column");
    element.remove();
  });

  it("span the last row's empty columns with its last tile, for five or six tiles", async () => {
    const { tileColumns } = await import("./overview");
    expect(tileColumns(6)).toEqual({ tiles: 6, half: 3, lastHalf: 1, lastTwo: 1 });
    expect(tileColumns(5)).toEqual({ tiles: 5, half: 3, lastHalf: 2, lastTwo: 2 });
    expect(tileColumns(4)).toEqual({ tiles: 4, half: 2, lastHalf: 1, lastTwo: 1 });
    expect(tileColumns(1)).toEqual({ tiles: 1, half: 1, lastHalf: 1, lastTwo: 2 });
  });
});

describe("VT's thresholds tile", () => {
  it("puts each threshold's label above one line: its value, its box and Set, the value and the box one size", async () => {
    await import("./thresholds-tile");
    const number = (entity_id: string, state: string, attributes: Record<string, unknown>) => ({
      entity_id, state, attributes, last_changed: "", last_updated: "",
    });
    const element = document.createElement("vtherm-smart-boiler-vt-thresholds") as HTMLElement & {
      hass: unknown; installation: unknown; updateComplete: Promise<boolean>;
    };
    element.hass = {
      ...hass(),
      user: { is_admin: true },
      states: {
        "number.devices": number("number.devices", "1", { min: 0, max: 9, step: 1 }),
        "number.power": number("number.power", "4.0", { min: 0, max: 100, step: 0.1, unit_of_measurement: "kW" }),
      },
    };
    element.installation = { ...installation(0), vt_thresholds: { devices: "number.devices", power: "number.power" } };
    await mounted(element);
    const rows = [...(element.shadowRoot?.querySelectorAll(".rows > .row") ?? [])];
    expect(rows).toHaveLength(2);
    for (const row of rows) {
      expect([...row.children].map((child) => child.className)).toEqual(["muted small", "line"]);
      expect([...row.querySelectorAll(".line > *")].map((child) => child.localName + (child.className ? `.${child.className}` : ""))).toEqual([
        "div.value", "input", "button.set",
      ]);
    }
    const css = String((customElements.get("vtherm-smart-boiler-vt-thresholds") as unknown as { styles: unknown }).styles);
    expect(css).toMatch(/\.line \{[^}]*align-items: center/);
    // The value and its box: one height, one font size.
    const rule = (selector: string) => new RegExp(`${selector} \\{[^}]*\\}`).exec(css)?.[0] ?? "";
    for (const selector of ["\\.value", "input"]) {
      expect(rule(selector)).toContain("height: var(--sb-field)");
      expect(rule(selector)).toContain("font-size: var(--sb-field-font)");
    }
    element.remove();
  });
});

describe("Status and alarms", () => {
  const verdict = (language: string) => {
    const band = (low: number | null, high: number | null, crossover = false) => ({
      low, high, burn_h: 12.5, rest: 3, cycling_rooms_short: 1, cycling_at_setpoint: 2, short_gap: 4, hot_water: 5,
      restart: 0, unknown: 1, crossover,
    });
    return {
      ...hass(language),
      user: { is_admin: true },
      states: {
        "sensor.verdict": {
          entity_id: "sensor.verdict", state: "fine", last_changed: "", last_updated: "",
          attributes: { breaks: { span_h: 192, crossover: 4, bands: [band(-10, -5), band(0, 5, true), band(null, null)] } },
        },
      },
    };
  };
  const shown = async (language = "en") => {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; updateComplete: Promise<boolean>;
    };
    element.hass = verdict(language);
    element.installation = { ...installation(0), entities: { verdict: "sensor.verdict" } };
    await mounted(element);
    return element;
  };

  it("flows its cards in columns, each under the one before, so no card leaves a gap beside another", async () => {
    const element = await shown();
    const root = element.shadowRoot as ShadowRoot;
    expect(root.querySelectorAll(".grid > section.card").length).toBeGreaterThanOrEqual(3);
    const css = String((customElements.get("vtherm-smart-boiler-status") as unknown as { styles: unknown }).styles);
    expect(css).toMatch(/\.grid \{[^}]*columns: 440px 3/);
    expect(css).toMatch(/\.grid > \.card \{[^}]*break-inside: avoid/);
    expect(css).not.toMatch(/\.grid \{[^}]*display: grid/);
    element.remove();
  });

  it("lists an alarm that does not apply apart, with why, and no limit (I31.10)", async () => {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; updateComplete: Promise<boolean>;
    };
    const base = verdict("en");
    const drift = { reason: "burns_follow_call", limit: 3, basis: "last_day" };
    element.hass = {
      ...base,
      states: {
        ...base.states,
        "binary_sensor.drift": { entity_id: "binary_sensor.drift", state: "off", attributes: drift, last_changed: "", last_updated: "" },
      },
    };
    element.installation = { ...installation(0), entities: { verdict: "sensor.verdict", alarm_hysteresis_drift: "binary_sensor.drift" } };
    await mounted(element);
    const root = element.shadowRoot as ShadowRoot;
    const group = root.querySelector("details.not-applicable");
    expect(group?.querySelector("summary")?.textContent).toContain("1 not applicable");
    expect(group?.querySelector(".chip.not_applicable")?.textContent).toContain("Does not apply");
    expect(group?.textContent).not.toContain("Limit");
    expect(root.textContent?.replace(/\s+/g, " ")).toContain("0 active of 1");
    element.remove();
  });

  it("says in an unknown trend's row which window lacks how many samples (I31.10)", async () => {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; updateComplete: Promise<boolean>;
    };
    const base = verdict("en");
    const falling = { reason: "unknown_input", samples: 7, samples_needed: 15, samples_window: "recent", samples_hours: 72 };
    element.hass = {
      ...base,
      states: {
        ...base.states,
        "binary_sensor.falling": { entity_id: "binary_sensor.falling", state: "unknown", attributes: falling, last_changed: "", last_updated: "" },
      },
    };
    element.installation = { ...installation(0), entities: { verdict: "sensor.verdict", alarm_pressure_falling: "binary_sensor.falling" } };
    await mounted(element);
    const text = element.shadowRoot?.textContent?.replace(/\s+/g, " ") ?? "";
    expect(text).toContain("still readings in the last 72 h: 7, needed: 15");
    element.remove();
  });

  it("says why it is provisional, the days read back, how the starts are taken and each figure's span (I22.10–14)", async () => {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; updateComplete: Promise<boolean>;
    };
    const base = verdict("en");
    const reasons = [
      { code: "frequent_starts", kind: "problem", value: 4.2, limit: 3, triggers: { call: 30, restart: 5, hot_water: 2, interface_restart: 1, unknown: 0, short_calls: 4 }, triggers_days: 8 },
      { code: "good_condensing", kind: "fine", value: 0.95, limit: 0.9, mean_return: 41.2, mean_return_days: 12, condensing_return: 55 },
      { code: "load_rarely_below_min_power", kind: "fine", value: 0.05, limit: 0.1, window_days: 29, season_days: 40 },
    ];
    const band = { low: 0, high: 5, burn_h: 10, rest: 1, cycling_rooms_short: 0, cycling_at_setpoint: 0, short_gap: 0, hot_water: 0, restart: 1, interface_restart: 2, unknown: 0, crossover: false };
    element.hass = {
      ...base,
      states: {
        "sensor.verdict": {
          entity_id: "sensor.verdict", state: "worth_a_look", last_changed: "", last_updated: "",
          attributes: {
            reasons, provisional: true, provisional_cause: "days_without_bands", starts_method: "plain",
            monitoring_since: "2026-11-20T10:00:00+00:00", days_read_back: 6, heating_days: 26,
            breaks: { span_h: 192, crossover: 4, bands: [band] },
          },
        },
        "sensor.starts_per_hour": { entity_id: "sensor.starts_per_hour", state: "2.1", attributes: {}, last_changed: "", last_updated: "" },
      },
    };
    element.installation = { ...installation(0), entities: { verdict: "sensor.verdict", starts_per_hour: "sensor.starts_per_hour" } };
    await mounted(element);
    const text = element.shadowRoot?.textContent?.replace(/\s+/g, " ") ?? "";
    expect(text).toContain("Provisional: some of its days were read back from Home Assistant's history");
    expect(text).toContain("the days kept from before it (6) were read back from Home Assistant's history");
    expect(text).toContain("4.2 starts an hour of heating (days: 29): frequent above 3.0.");
    expect(text).toContain("Not weighted to a season:");
    expect(text).not.toMatch(/(?<!Not )weighted to a whole/);
    expect(text).toContain("in the last 24 h: 2.1 an hour");
    expect(text).toContain("days: 8 — VT called 30 · lit again 5 · after hot water 2 · after the boiler's interface restarted 1");
    expect(text).toContain("for 95 % of the burn time (days: 29)");
    expect(text).toContain("mean return 41 °C (days: 12)");
    expect(text).toContain("across a restart of Home Assistant: 1 · across a restart of the boiler's interface: 2");
    element.remove();
  });

  it("fits the breaks table in its card: short headers, each value labelled where the card is narrow", async () => {
    const element = await shown();
    const breaks = element.shadowRoot?.querySelector(".breaks") as HTMLElement;
    const headers = [...breaks.querySelectorAll("thead th")].map((th) => th.textContent?.trim());
    expect(headers).toEqual(["Outdoor", "Burning", "Rests", "Out, rooms short", "Out, rooms at setpoint", "Short call gaps", "Hot water"]);
    // A narrow card shows each band as a line of labelled values: the label is the column's header.
    const cells = [...breaks.querySelectorAll("tbody tr:first-child td")];
    expect(cells.map((td) => td.getAttribute("data-label"))).toEqual(headers.slice(1));
    // Its roles kept, whatever the layout.
    expect(breaks.querySelector("table")?.getAttribute("role")).toBe("table");
    expect(breaks.querySelector("tbody tr")?.getAttribute("role")).toBe("row");
    expect(breaks.querySelector("tbody th")?.getAttribute("role")).toBe("rowheader");
    // A band's temperatures keep their unit on their line; the band itself may wrap.
    expect(breaks.querySelector("tbody th")?.textContent).toContain("-10 °C");
    const css = String((customElements.get("vtherm-smart-boiler-status") as unknown as { styles: unknown }).styles);
    expect(css).toMatch(/\.breaks \{[^}]*container: sb-breaks \/ inline-size/);
    expect(css).toMatch(/@container sb-breaks \(max-width: 539px\)/);
    expect(css).not.toMatch(/\.breaks th:first-child \{[^}]*nowrap/);
    element.remove();
  });

  it("breaks a band only before its upper end, and keeps the table's words whole", async () => {
    const element = await shown("pl");
    const root = element.shadowRoot as ShadowRoot;
    expect(root.querySelector(".breaks tbody th")?.textContent).toBe("od\u00a0-10\u00a0°C do\u00a0-5\u00a0°C");
    expect(root.querySelector(".breaks tbody tr.crossover th")?.textContent).toBe("od\u00a00\u00a0°C do\u00a05\u00a0°C\u00a0◆");
    for (const th of root.querySelectorAll(".breaks thead th")) expect(th.textContent).not.toMatch(/\u00ad/);
    element.remove();
  });
});

describe("Analyses", () => {
  it("names each day of the starts by hour by its date alone where the card is narrow, never cut", async () => {
    const { SmartBoilerAnalyses } = await import("./analyses-view");
    const css = String(SmartBoilerAnalyses.styles);
    expect(css).toMatch(/\.day \.short \{\s*display: none/);
    expect(css).toMatch(/@container \(max-width: 600px\) \{[^@]*\.day \.long \{\s*display: none;\s*\}\s*\.day \.short \{\s*display: inline/);
  });
});

describe("Use", () => {
  it("lines up its weeks and its change against yesterday: side by side, equally tall", async () => {
    const { SmartBoilerUse } = await import("./use-view");
    const css = String(SmartBoilerUse.styles);
    expect(css).toMatch(/\.row \{[^}]*flex-wrap: wrap/);
    expect(css).toMatch(/\.row \{[^}]*align-items: stretch/);
    // The newest week's value and date end at its bar's right side: never past the card's inset.
    expect(css).toMatch(/\.bar-count \{[^}]*align-self: flex-end/);
    expect(css).toMatch(/\.bar-labels span:last-child \{[^}]*justify-self: end/);
  });
});

describe("the settings, framed as the page's cards", () => {
  const field = (name: string, label: string, selector: Record<string, unknown> = { text: {} }) => ({
    name, label, helper: `${label}: what it does.`, required: false, selector,
  });
  const circuitItem = (number: number, values: Record<string, unknown>) => ({
    item: `circuit_${number}`, label: `Circuit: ${values.name || number}`, state: "ok", missing: 0,
    forms: [{
      step_id: "circuit", title: `Heating circuit: ${values.name || number}`, description: "", errors: {}, error_texts: {},
      token: `t${number}`, values,
      fields: [field("name", "Name"), field("control", "Circuit type", { select: { options: [], translation_key: "circuit_control" } })],
    }],
  });
  const LONG = "Water temperature sensor of the boiler's flow, as the gateway names it in Home Assistant";
  const settingsView = {
    entry_id: "e", title: "Boiler", running: true, level: "advanced", stored_level: "advanced", hidden_advanced: false,
    selectors: { "circuit_control.options.unmixed_shared": "Unmixed, straight from the boiler" },
    items: [
      { item: "heating", label: "Heating", state: "ok", missing: 0, forms: [{
        step_id: "heating", title: "Heating", description: "", errors: {}, error_texts: {}, token: "h", values: { flow: LONG },
        fields: [field("flow", "Flow temperature")],
      }] },
      circuitItem(1, { name: "", control: "unmixed_shared" }),
      circuitItem(2, { name: "Underfloor", control: "unmixed_shared" }),
    ],
  };
  const shown = async () => {
    const { SmartBoilerSettings } = await import("./settings-view");
    const element = new SmartBoilerSettings();
    element.refetchMs = 0;
    element.hass = { ...hass(), callWS: async () => settingsView } as unknown as HomeAssistant;
    document.body.append(element);
    for (let i = 0; i < 30; i += 1) await Promise.resolve();
    await element.updateComplete;
    return element;
  };

  it("draws each group, the toolbar and the save bar as cards", async () => {
    const element = await shown();
    const root = element.shadowRoot as ShadowRoot;
    expect(root.querySelectorAll("section.group.card").length).toBeGreaterThan(0);
    expect(root.querySelector(".toolbar.card")).not.toBeNull();
    // The save bar: no empty frame while the fields are only shown and nothing is said…
    expect(root.querySelector(".save-bar")).toBeNull();
    // …a card once it says something.
    (element as unknown as { note: unknown }).note = { kind: "info", text: "Not saved." };
    await element.updateComplete;
    expect(root.querySelector(".save-bar.card")?.textContent).toContain("Not saved.");
    const css = String((element.constructor as unknown as { styles: unknown }).styles);
    expect(css).toMatch(/\.card \{[^}]*border: 1px solid var\(--divider-color/);
    expect(css).toMatch(/\.card \{[^}]*border-radius: var\(--ha-card-border-radius, 12px\)/);
    expect(css).toMatch(/\.card \{[^}]*background: var\(--card-background-color/);
    element.remove();
  });

  it("wraps each item's description, never cutting it mid-word", async () => {
    const element = await shown();
    const css = String((element.constructor as unknown as { styles: unknown }).styles);
    const summary = /\.head \.summary \{[^}]*\}/.exec(css)?.[0] ?? "";
    expect(summary).not.toContain("nowrap");
    expect(summary).not.toContain("ellipsis");
    expect(summary).toContain("overflow-wrap: break-word");
    const text = element.shadowRoot?.querySelector('[data-item="heating"] .summary')?.textContent ?? "";
    expect(text).toContain(LONG);
    element.remove();
  });

  it("names a circuit by the name its settings hold, else by its number and what it is (U2)", async () => {
    const element = await shown();
    const root = element.shadowRoot as ShadowRoot;
    const title = (item: string) => root.querySelector(`[data-item="${item}"] .title`)?.textContent?.trim();
    expect(title("circuit_1")).toBe("Circuit 1 · Unmixed, straight from the boiler");
    expect(title("circuit_2")).toBe("Circuit: Underfloor");
    expect(root.textContent).not.toContain("Circuit: 1");
    element.remove();
  });
});
