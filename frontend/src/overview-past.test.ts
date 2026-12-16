// @vitest-environment happy-dom
// W31.3/W31.4 (docs/en/development/plans/plan-0.2.5-w31.md): the Overview's status and drawing now
// and at a picked moment of the last 24 h. A past moment reads the states as the recorder kept
// them; Signal problems is not among the recorded entities, so it is today's and must not apply
// (R1); the card is told it shows a past moment (`past`). Written from the plan.
import { afterEach, describe, expect, it } from "vitest";
import type { SmartBoilerOverview } from "./overview";
import "./overview";
import type { History } from "./timeline";
import type { CircuitInfo, HassEntity, HomeAssistant, Installation } from "./types";

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

function circuit(id: string, zones: [string, string][]): CircuitInfo {
  return {
    id, name: id, control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
    zones: zones.map(([entity_id, emitter]) => ({ entity_id, emitter: emitter as "radiator" | "underfloor" })),
  };
}

const FLAME = "binary_sensor.flame";
const DHW = "binary_sensor.dhw";
const PUMP = "binary_sensor.pump";
const CALL = "binary_sensor.called";
const DEMAND = "sensor.calling";
const CONTROL_STATE = "sensor.control_state";
const PROBLEMS = "sensor.problems";

const INSTALLATION: Installation = {
  entry_id: "e", title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [circuit("A", [["climate.a", "radiator"]]), circuit("B", [["climate.b", "underfloor"]])],
  signals: { flame: FLAME, dhw_active: DHW, pump_running: PUMP },
  hot_water_controls: {}, weather: null,
  entities: { boiler_called: CALL, demand_count: DEMAND, control_state: CONTROL_STATE, signal_problems: PROBLEMS },
  curve: null, short_burn_min: 10,
} as unknown as Installation;

const HOUR = 3600 * 1000;
const T = Date.now();
const at = T - 2 * HOUR;

/** What the recorder kept at `at`: as the plugin's recorded attributes are (Calling for heat's
 * circuits; none of `calling_zones`, no Signal problems, no `heating_on`). */
const RECORDED: History = {
  [FLAME]: [{ t: T - 3 * HOUR, state: "on", attributes: {} }],
  [DHW]: [{ t: T - 3 * HOUR, state: "off", attributes: {} }],
  [PUMP]: [{ t: T - 3 * HOUR, state: "on", attributes: {} }],
  [CALL]: [{ t: T - 3 * HOUR, state: "on", attributes: {} }],
  [DEMAND]: [{ t: T - 3 * HOUR, state: "1", attributes: { calling_circuits: ["A"] } }],
  [CONTROL_STATE]: [{ t: T - 3 * HOUR, state: "heating", attributes: {} }],
};

/** Today's states: the burner off and the plugin calling it, and Signal problems saying `problems`. */
function today(problems: unknown, extra: HassEntity[] = []): Record<string, HassEntity> {
  return Object.fromEntries(
    [
      entity(FLAME, "off"), entity(DHW, "off"), entity(PUMP, "on"), entity(CALL, "on"),
      entity(DEMAND, "0", { calling_circuits: [] }),
      entity(CONTROL_STATE, "heating"),
      entity(PROBLEMS, "on", { signals: problems }),
      ...extra,
    ].map((e) => [e.entity_id, e]),
  );
}

async function mount(states: Record<string, HassEntity>, options: { at?: number | null; history?: History; language?: string } = {}) {
  const language = options.language ?? "en";
  const element = document.createElement("vtherm-smart-boiler-overview") as SmartBoilerOverview & {
    updateComplete: Promise<boolean>;
    history: History | null;
    at: number | null;
  };
  element.hass = { language, locale: { language }, states } as unknown as HomeAssistant;
  element.installation = INSTALLATION;
  element.parts = ["status", "schematic"];
  if (options.history) element.history = options.history;
  if (options.at !== undefined) element.at = options.at;
  document.body.append(element);
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  const card = root.querySelector("vtherm-smart-boiler-schematic") as (HTMLElement & { past?: boolean; updateComplete: Promise<boolean> }) | null;
  await card?.updateComplete;
  return {
    element,
    root,
    card,
    flame: [...(root.querySelector(".hero .flame")?.classList ?? [])].filter((c) => c !== "flame"),
    flameLabel: root.querySelector(".hero .flame")?.getAttribute("aria-label"),
    title: root.querySelector(".hero h2")?.textContent?.trim(),
    aria: card?.shadowRoot?.querySelector(".drawing")?.getAttribute("aria-label"),
    legend: [...(card?.shadowRoot?.querySelectorAll(".legend span") ?? [])].map((s) => s.textContent?.trim()),
  };
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("the Overview now", () => {
  it("shows the status and the drawing as today's states say, and tells the card it is not a past moment", async () => {
    const shown = await mount(today({ flame: "ok", dhw_active: "ok", pump_running: "ok" }));
    expect(shown.flame).toEqual(["called"]);
    expect(shown.flameLabel).toBe("Called for heat — the burner is not lit right now");
    expect(shown.title).toBe("Calls the boiler for heat");
    expect(shown.aria).toBe("Installation: called · the burner is not lit. Circuits taking heat: none.");
    expect(shown.card?.past ?? false).toBe(false);
  });

  it("does not know the burner while Signal problems calls the flame stale", async () => {
    const states = { ...today({ flame: "stale" }), [FLAME]: entity(FLAME, "on") };
    const shown = await mount(states);
    expect(shown.flame).toEqual(["called_unknown"]);
    expect(shown.flameLabel).toBe("Called for heat — the plugin does not see the burner");
    expect(shown.aria).toContain("called · the plugin does not see the burner");
    expect(shown.card?.past ?? false).toBe(false);
  });

  it("does not move the water while Signal problems calls the pump stale", async () => {
    const shown = await mount({ ...today({ pump_running: "stale" }), [DEMAND]: entity(DEMAND, "0", { calling_circuits: [] }) });
    const flow = shown.card?.shadowRoot?.querySelector("path.flow")?.getAttribute("d") ?? "";
    expect(flow).toBe("");
    expect(shown.legend.join(" | ")).toContain("The pump signal is not known now");
  });
});

describe("the Overview at a picked moment of the last 24 h", () => {
  it("reads the recorded states: the burner heating, the room's circuit taking heat — today's stale flame not believed", async () => {
    const states = today({ flame: "stale", pump_running: "stale", dhw_active: "unavailable" });
    const shown = await mount(states, { history: RECORDED, at });
    expect(shown.flame).toEqual(["burning"]);
    expect(shown.flameLabel).toBe("The burner is lit");
    expect(shown.title).toBe("Calls the boiler for heat");
    expect(shown.aria).toBe("Installation: burning · heating. Circuits taking heat: A.");
    expect(shown.card?.past).toBe(true);
    // The recorded pump runs: the water is drawn moving though today's Signal problems says stale.
    expect(shown.card?.shadowRoot?.querySelector("path.flow")?.getAttribute("d") ?? "").not.toBe("");
    expect(shown.legend.join(" | ")).not.toContain("not known now");
  });

  it("is the same with Signal problems of today absent, not a map, or empty", async () => {
    for (const problems of [undefined, null, "stale", ["flame"], {}]) {
      const shown = await mount(today(problems), { history: RECORDED, at });
      expect(shown.flame, JSON.stringify(problems)).toEqual(["burning"]);
      expect(shown.aria).toBe("Installation: burning · heating. Circuits taking heat: A.");
    }
  });

  it("draws a moment before the first record as the burner not seen, never as off", async () => {
    const early: History = { ...RECORDED, [FLAME]: [{ t: T - 90 * 60 * 1000, state: "on", attributes: {} }] };
    const shown = await mount(today({}), { history: early, at });
    expect(shown.flame).toEqual(["called_unknown"]);
    expect(shown.aria).toContain("the plugin does not see the burner");
  });

  it("reads a recorded `unavailable` flame as not seen", async () => {
    const lost: History = { ...RECORDED, [FLAME]: [{ t: T - 3 * HOUR, state: "unavailable", attributes: {} }] };
    const shown = await mount(today({}), { history: lost, at });
    expect(shown.flame).toEqual(["called_unknown"]);
  });

  it("reads the recorded call with the burner off as called, the circuits taking no heat", async () => {
    const waiting: History = { ...RECORDED, [FLAME]: [{ t: T - 3 * HOUR, state: "off", attributes: {} }] };
    const shown = await mount(today({}), { history: waiting, at });
    expect(shown.flame).toEqual(["called"]);
    expect(shown.aria).toBe("Installation: called · the burner is not lit. Circuits taking heat: none.");
  });

  it("does not know the rooms where Calling for heat was not a number, and says so in the drawing", async () => {
    const lost: History = { ...RECORDED, [DEMAND]: [{ t: T - 3 * HOUR, state: "unavailable", attributes: { calling_circuits: ["A"] } }] };
    const shown = await mount(today({}), { history: lost, at });
    expect(shown.flame).toEqual(["burning"]);
    expect(shown.aria).toMatch(/Circuits taking heat: none\.$/);
  });

  it("is told in Polish with no raw key", async () => {
    const shown = await mount(today({ flame: "stale" }), { history: RECORDED, at, language: "pl" });
    for (const text of [shown.flameLabel, shown.title, shown.aria]) {
      expect(text).toBeTruthy();
      expect(text).not.toMatch(/\b(status|schematic)\.[a-z_]+/);
    }
    expect(shown.flame).toEqual(["burning"]);
  });

  it("goes back to now where the moment is let go: Signal problems applies again", async () => {
    const states = { ...today({ flame: "stale" }), [FLAME]: entity(FLAME, "on") };
    const shown = await mount(states, { history: RECORDED, at });
    expect(shown.flame).toEqual(["burning"]);
    shown.element.at = null;
    await shown.element.updateComplete;
    await shown.card?.updateComplete;
    expect(shown.root.querySelector(".hero .flame")?.classList.contains("called_unknown")).toBe(true);
    expect(shown.card?.past ?? false).toBe(false);
  });
});
