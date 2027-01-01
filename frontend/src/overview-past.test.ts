// @vitest-environment happy-dom
// W31.3/W31.4 (docs/en/development/plans/plan-w31-boiler-now.md): the Overview's status and drawing now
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
const CONTROL = "switch.control";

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

async function mount(
  states: Record<string, HassEntity>,
  options: { at?: number | null; history?: History; language?: string; control?: boolean; installation?: Installation } = {},
) {
  const language = options.language ?? "en";
  const element = document.createElement("vtherm-smart-boiler-overview") as SmartBoilerOverview & {
    updateComplete: Promise<boolean>;
    history: History | null;
    at: number | null;
  };
  element.hass = { language, locale: { language }, states, user: { is_admin: true } } as unknown as HomeAssistant;
  element.installation =
    options.installation ??
    (options.control
      ? ({ ...INSTALLATION, entities: { ...INSTALLATION.entities, control: CONTROL } } as unknown as Installation)
      : INSTALLATION);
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
    flow: card?.shadowRoot?.querySelector("path.flow")?.getAttribute("d") ?? "",
    settingsButton: root.querySelector(".hero .control button") !== null,
    controlHint: root.querySelector(".hero .control .muted")?.textContent?.trim(),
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

  it("tells the tile of VT's thresholds, where Zone Boiler Demand answers only for now", async () => {
    for (const [options, past] of [[{}, false], [{ history: RECORDED, at }, true]] as const) {
      const shown = await mount(today({}), options);
      const tile = shown.root.querySelector("vtherm-smart-boiler-vt-thresholds") as HTMLElement & { past: boolean };
      expect(tile.past).toBe(past);
      shown.element.remove();
    }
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

// The final review of 0.2.5: while the picked moment's history has not loaded, or was dropped at a
// reconnect, the page shows today's states; Signal problems, today's too, must then apply as at
// "now" — a stale or unavailable pump or flame is never drawn as plainly on or off. Written from
// the description of the fix.
describe("the Overview at a picked moment whose history is not there", () => {
  /** Today's states with a circuit calling: the flame as `flameState`, the pump as `pumpState`,
   * and Signal problems calling the flame and the pump `signal`. */
  function live(flameState: string, pumpState: string, signal: string): Record<string, HassEntity> {
    return {
      ...today({ flame: signal, pump_running: signal }),
      [FLAME]: entity(FLAME, flameState),
      [PUMP]: entity(PUMP, pumpState),
      [DEMAND]: entity(DEMAND, "1", { calling_circuits: ["A"] }),
    };
  }

  /** Two ways of not knowing, as they look at "now": the page the picked moment must match. */
  const UNKNOWN: [string, string, string][] = [
    ["Signal problems calls both stale", "on", "stale"],
    ["both entities unavailable", "unavailable", "ok"],
  ];

  for (const [name, entityState, signal] of UNKNOWN) {
    it(`pending: shows the live states with the same checks as now — ${name}`, async () => {
      const states = live(entityState, entityState, signal);
      const now = await mount(states);
      const pending = await mount(states, { at });
      expect(now.flame).toEqual(["called_unknown"]);
      expect(pending.flame).toEqual(now.flame);
      expect(pending.flameLabel).toBe("Called for heat — the plugin does not see the burner");
      expect(pending.aria).toBe(now.aria);
      expect(pending.aria).toContain("the plugin does not see the burner");
      expect(pending.flow).toBe(now.flow);
      expect(pending.flow).toBe("");
      expect(pending.legend.join(" | ")).toContain("The pump signal is not known now");
      expect(pending.legend).toEqual(now.legend);
    });

    it(`dropped at a reconnect: the same, the moment still picked — ${name}`, async () => {
      const states = live(entityState, entityState, signal);
      const now = await mount(states);
      const shown = await mount(states, { history: RECORDED, at });
      // With the history there, the recorded moment is shown.
      expect(shown.flame).toEqual(["burning"]);
      shown.element.history = null;
      await shown.element.updateComplete;
      await shown.card?.updateComplete;
      const hero = shown.root.querySelector(".hero .flame");
      const drawing = shown.card?.shadowRoot?.querySelector(".drawing");
      expect([...(hero?.classList ?? [])].filter((c) => c !== "flame")).toEqual(now.flame);
      expect(hero?.getAttribute("aria-label")).toBe("Called for heat — the plugin does not see the burner");
      expect(drawing?.getAttribute("aria-label")).toBe(now.aria);
      expect(shown.card?.shadowRoot?.querySelector("path.flow")?.getAttribute("d") ?? "").toBe("");
      const legend = [...(shown.card?.shadowRoot?.querySelectorAll(".legend span") ?? [])].map((s) => s.textContent?.trim());
      expect(legend).toEqual(now.legend);
      expect(legend.join(" | ")).toContain("The pump signal is not known now");
    });
  }

  it("pending: a flame and a pump that Signal problems calls ok are drawn as they are, on", async () => {
    const states = live("on", "on", "ok");
    const now = await mount(states);
    const pending = await mount(states, { at });
    expect(pending.flame).toEqual(["burning"]);
    expect(pending.flame).toEqual(now.flame);
    expect(pending.aria).toBe(now.aria);
    expect(pending.flow).toBe(now.flow);
  });

  it("pending: never draws a stale burner or pump as plainly on or off", async () => {
    for (const state of ["on", "off"]) {
      const shown = await mount(live(state, state, "stale"), { at });
      expect(shown.flame, state).toEqual(["called_unknown"]);
      expect(shown.aria, state).not.toMatch(/burning|the burner is not lit/);
      expect(shown.flow, state).toBe("");
    }
  });

  it("goes from the live checks to the recorded moment once the history loads, and back when it is dropped", async () => {
    const shown = await mount(live("on", "on", "stale"), { at });
    const hero = () => [...(shown.root.querySelector(".hero .flame")?.classList ?? [])].filter((c) => c !== "flame");
    const flow = () => shown.card?.shadowRoot?.querySelector("path.flow")?.getAttribute("d") ?? "";
    expect(hero()).toEqual(["called_unknown"]);
    shown.element.history = RECORDED;
    await shown.element.updateComplete;
    await shown.card?.updateComplete;
    expect(hero()).toEqual(["burning"]);
    expect(shown.card?.past).toBe(true);
    expect(flow()).not.toBe("");
    shown.element.history = null;
    await shown.element.updateComplete;
    await shown.card?.updateComplete;
    expect(hero()).toEqual(["called_unknown"]);
    expect(flow()).toBe("");
  });
});

// W35 (docs/en/development/plans/plan-0.2.6.md): with no pump signal picked, the water is drawn
// moving while the burner burns — now and at a picked moment, from the states that moment recorded
// — and not otherwise. Written from the plan's decision.
describe("the Overview with no pump signal picked (W35)", () => {
  const { pump_running: _pump, ...signals } = INSTALLATION.signals;
  const NO_PUMP = { ...INSTALLATION, signals } as unknown as Installation;
  const burning = (problems: unknown = {}): Record<string, HassEntity> => ({
    ...today(problems),
    [FLAME]: entity(FLAME, "on"),
    [PUMP]: entity(PUMP, "off"), // an entity of a pump not picked is not read
    [DEMAND]: entity(DEMAND, "1", { calling_circuits: ["A"] }),
  });
  const AT_BURNING = "Installation: burning · heating. Circuits taking heat: A.";

  it("draws the water moving now while the burner burns, whatever a pump entity left in the states says", async () => {
    const shown = await mount(burning(), { installation: NO_PUMP });
    expect(shown.flame).toEqual(["burning"]);
    expect(shown.aria).toBe(AT_BURNING);
    expect(shown.flow).not.toBe("");
    expect(shown.legend.join(" | ")).not.toContain("The pump signal is not known now");
    // The usual dashes line and the no-pump note are both shown.
    expect(shown.legend).toContain("white dashes — the water flows · green — a pump or valve at work");
    expect(shown.legend.join(" | ")).toContain("No pump signal:");
  });

  it("draws no water moving now while the burner is not lit, the plugin calling for heat", async () => {
    const shown = await mount({ ...burning(), [FLAME]: entity(FLAME, "off") }, { installation: NO_PUMP });
    expect(shown.flame).toEqual(["called"]);
    expect(shown.flow).toBe("");
  });

  it("does not believe a flame that Signal problems calls stale: no water moving, as now", async () => {
    const shown = await mount(burning({ flame: "stale" }), { installation: NO_PUMP });
    expect(shown.flame).toEqual(["called_unknown"]);
    expect(shown.flow).toBe("");
    for (const state of ["unavailable", "unknown", "garbage"]) {
      const lost = await mount({ ...burning(), [FLAME]: entity(FLAME, state) }, { installation: NO_PUMP });
      expect(lost.flow, state).toBe("");
    }
  });

  it("draws a picked moment's burn moving, and one with the burner out not", async () => {
    const recorded = await mount(burning({ flame: "stale" }), { history: RECORDED, at, installation: NO_PUMP });
    expect(recorded.card?.past).toBe(true);
    expect(recorded.aria).toBe(AT_BURNING);
    expect(recorded.flow).not.toBe("");
    const waiting: History = { ...RECORDED, [FLAME]: [{ t: T - 3 * HOUR, state: "off", attributes: {} }] };
    const out = await mount(today({}), { history: waiting, at, installation: NO_PUMP });
    expect(out.flame).toEqual(["called"]);
    expect(out.flow).toBe("");
    const lost: History = { ...RECORDED, [FLAME]: [{ t: T - 3 * HOUR, state: "unavailable", attributes: {} }] };
    const unseen = await mount(today({}), { history: lost, at, installation: NO_PUMP });
    expect(unseen.flow).toBe("");
  });

  it("draws a moment before the first record as the burner not seen: no water moving", async () => {
    const early: History = { ...RECORDED, [FLAME]: [{ t: T - 90 * 60 * 1000, state: "on", attributes: {} }] };
    const shown = await mount(today({}), { history: early, at, installation: NO_PUMP });
    expect(shown.flame).toEqual(["called_unknown"]);
    expect(shown.flow).toBe("");
  });

  it("while the moment's history has not loaded, draws today's states with Signal problems applying as now", async () => {
    const pending = await mount(burning({ flame: "stale" }), { at, installation: NO_PUMP });
    expect(pending.flame).toEqual(["called_unknown"]);
    expect(pending.flow).toBe("");
    const loaded = await mount(burning({ flame: "stale" }), { at, history: RECORDED, installation: NO_PUMP });
    expect(loaded.flow).not.toBe("");
  });

  it("with a pump signal picked, a recorded pump that says off draws no water moving though the burner burned", async () => {
    const off: History = { ...RECORDED, [PUMP]: [{ t: T - 3 * HOUR, state: "off", attributes: {} }] };
    const shown = await mount(today({}), { history: off, at });
    expect(shown.flame).toEqual(["burning"]);
    expect(shown.flow).toBe("");
  });
});

describe("changes at a picked moment", () => {
  const states = (): Record<string, HassEntity> => ({ ...today({}), [CONTROL]: entity(CONTROL, "on") });
  const REFUSED = "A past moment: nothing can be changed.";

  it("are offered at now, to an administrator", async () => {
    const shown = await mount(states(), { control: true });
    expect(shown.settingsButton).toBe(true);
    expect(shown.controlHint).not.toBe(REFUSED);
  });

  it("stay refused while the history has not loaded", async () => {
    const shown = await mount(states(), { control: true, at });
    expect(shown.settingsButton).toBe(false);
    expect(shown.controlHint).toBe(REFUSED);
  });

  it("stay refused with the history loaded", async () => {
    const shown = await mount(states(), { control: true, history: RECORDED, at });
    expect(shown.settingsButton).toBe(false);
    expect(shown.controlHint).toBe(REFUSED);
  });

  it("stay refused after the history was dropped, and come back with the moment let go", async () => {
    const shown = await mount(states(), { control: true, history: RECORDED, at });
    shown.element.history = null;
    await shown.element.updateComplete;
    expect(shown.root.querySelector(".hero .control button")).toBeNull();
    expect(shown.root.querySelector(".hero .control .muted")?.textContent?.trim()).toBe(REFUSED);
    shown.element.at = null;
    await shown.element.updateComplete;
    expect(shown.root.querySelector(".hero .control button")).not.toBeNull();
  });
});
