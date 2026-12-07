// @vitest-environment happy-dom
// The Boiler page's views, shared with the dashboard's widgets and tab, laid out as the page's
// Overview is (docs/en/development/plans/plan-dashboard-ui.md, U4; the owner, 2026-12-07:
// "windows apart, without borders … far from our design"). happy-dom lays nothing out: these check
// the structure, the sizes set and the classes; the screenshots (`npm run screenshots`) measure.
import { describe, expect, it } from "vitest";
import { COMPACT_SCALE, SCALE, SmartBoilerSchematic, drawingSize } from "./schematic-card";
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
  it("is at most 375 px high, 480 wide for one circuit and 750 for four; compact 275 high", () => {
    expect(drawingSize(viewBoxOf(installation(1)))).toEqual({ width: 480, height: 375 });
    expect(drawingSize(viewBoxOf(installation(4)))).toEqual({ width: 750, height: 375 });
    expect(drawingSize(viewBoxOf(installation(1)), true)).toEqual({ width: 352, height: 275 });
    for (const n of [1, 2, 3, 4, 5]) {
      const page = drawingSize(viewBoxOf(installation(n)));
      expect(page.height).toBeLessThanOrEqual(380);
      expect(page.width).toBeLessThanOrEqual(n === 1 ? 500 : 760);
      expect(drawingSize(viewBoxOf(installation(n)), true).height).toBeLessThanOrEqual(280);
    }
    expect(COMPACT_SCALE).toBeLessThan(SCALE);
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
  });

  it("has a compact variant for the dashboard's Installation widget", async () => {
    const element = new SmartBoilerSchematic();
    element.hass = hass();
    element.installation = installation(1);
    element.compact = true;
    await mounted(element);
    expect(element.hasAttribute("compact")).toBe(true);
    const style = element.shadowRoot?.querySelector(".drawing")?.getAttribute("style") ?? "";
    expect(style).toContain(`max-width: ${640 * COMPACT_SCALE}px`);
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
