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
