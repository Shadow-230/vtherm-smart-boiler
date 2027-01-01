// @vitest-environment happy-dom
// W4 (docs/en/development/plans/plan-w61-enough-flow.md, R17; the contract
// research/2026-12-31-plan-w61/contract-pause.md, B): the VTherm Dashboard's "Boiler now" widget
// says the least pause after heating as the page does — one sentence, with no figure of the valves,
// where VT or a room calls and the pause holds heating off. Drawn in the SDK's fake dashboard, with
// only what the dashboard gives it. Written from the plan and the contract, not from the code.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import type { AlarmsView } from "./alarms";
import type { DashboardBoilerNow } from "./dashboard-widgets";
import "./dashboard-widgets"; // defines the widgets' elements
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { BOILER_NOW_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { localize } from "./localize";
import type { Installation } from "./types";

const FLAME = "binary_sensor.otgw_flame";
const DHW = "binary_sensor.otgw_dhw";
const PUMP = "binary_sensor.otgw_pump";
const CH = "binary_sensor.otgw_ch";
const CALL = "binary_sensor.boiler_called";
const CONTROL = "sensor.boiler_control_state";
const DEMAND = "sensor.boiler_demand";
const HELD = "binary_sensor.boiler_heating_held";

const INSTALLATION = {
  entry_id: "abc",
  title: "Boiler",
  entities: {
    control_state: CONTROL,
    boiler_called: CALL,
    demand_count: DEMAND,
    heating_held: HELD,
  },
  signals: { flame: FLAME, dhw_active: DHW, ch_active: CH, pump_running: PUMP },
  boiler: { type: null, dhw: "combi", condensing: true },
  circuits: [
    {
      id: "1", name: "1", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
      zones: [{ entity_id: "climate.room_a", emitter: "radiator" }],
    },
  ],
  weather: null,
} as unknown as Installation;

const ALL_WELL: AlarmsView = { alarms: [], unknown: [], shortfalls: {}, checks: [] };

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
type Setup = Record<string, string | [string, Record<string, unknown>]>;

/** VT or a room calls, the burner is out, the pump runs: the plugin holds heating off for `reason`. */
function held(reason: unknown, attributes: Record<string, unknown> = {}, extra: Setup = {}): Setup {
  return {
    [FLAME]: "off", [DHW]: "off", [CH]: "off", [PUMP]: "on",
    [DEMAND]: ["1", { calling_zones: ["climate.room_a"], calling_circuits: ["1"] }],
    [CALL]: ["off", { call_reason: reason }],
    [CONTROL]: ["idle", { call_reason: reason, reasons: [reason] }],
    [HELD]: ["on", { reason, may_start: false, start_above: 50, stop_below: 30, openings_sum: 30, openings_not_known: 0, ...attributes }],
    ...extra,
  };
}

function overview(language = "en") {
  const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  host.hass.setLanguage(language);
  host.hass.setWebSocketHandler((message) => {
    if (message.type === "vtherm_smart_boiler/alarms") return ALL_WELL;
    if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
    throw { code: "unknown_command", message: String(message.type) };
  });
  return host;
}

/** The Boiler now widget's boiler group in `language`, with the states given. */
async function show(setup: Setup, language = "en") {
  const host = overview(language);
  for (const [id, value] of Object.entries(setup)) {
    if (typeof value === "string") host.hass.setState(id, value);
    else host.hass.setState(id, value[0], value[1]);
  }
  const entry = host
    .resolved("global_widget")
    .find((found) => (found.contribution as { component: string }).component === BOILER_NOW_WIDGET_TAG) as PlacedEntry;
  const element = (await host.render(entry, {})) as unknown as DashboardBoilerNow & { updateComplete: Promise<unknown> };
  await settle();
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  return {
    text: fold(root.querySelector('[data-group="boiler"]')?.textContent),
    whole: fold(root.textContent),
    flame: [...(root.querySelector(".status .flame")?.classList ?? [])].filter((c) => c !== "flame"),
    pills: [...root.querySelectorAll('[data-group="circuits"] li.circuit')].map((c) => ({
      text: c.querySelector(".pill")?.textContent?.trim(),
      on: c.classList.contains("on"),
    })),
  };
}

const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|schematic|dashboard|checks)\.[a-z_]+|\b(valves_(too_closed|not_known|opening)|least_pause)\b|\(\)/;
const NO_CALL = /VT does not call|no demand|Nothing calls|no room calls/i;
const SENTENCE = localize("en", "status.least_pause");

describe("the Boiler now widget and the least pause (W4)", () => {
  it("says heating waits for the least pause, with no figure of the valves, not that the burner waits", async () => {
    const shown = await show(held("least_pause"));
    expect(shown.text).toContain(SENTENCE);
    expect(shown.text).not.toMatch(/burner is not lit/i);
    expect(shown.text).not.toMatch(/Called for heat/i);
    expect(shown.text).not.toMatch(NO_CALL);
    expect(shown.text).not.toMatch(/openings together/);
    expect(shown.whole).not.toMatch(NEVER);
  });

  it("draws no flame and takes heat to no circuit", async () => {
    const shown = await show(held("least_pause"));
    expect(shown.flame).not.toContain("called");
    expect(shown.flame).not.toContain("called_unknown");
    expect(shown.flame).not.toContain("burning");
    expect(shown.pills.every((p) => !p.on)).toBe(true);
    expect(shown.pills.map((p) => p.text)).not.toContain("takes heat");
  });

  it("says it where the limit of open valves is off, with no 'Heating held' sensor at all", async () => {
    const { [HELD]: _sensor, ...without } = held("least_pause");
    const shown = await show(without);
    expect(shown.text).toContain(SENTENCE);
    expect(shown.whole).not.toMatch(NEVER);
  });

  it("says it with the sensor off, unavailable or carrying wrong attributes: the same sentence, no junk", async () => {
    for (const sensor of [["off", {}], ["unavailable", {}], ["on", { start_above: "abc", openings_sum: Number.NaN }], ["on", { start_above: null }]] as [string, Record<string, unknown>][]) {
      const shown = await show(held("least_pause", {}, { [HELD]: sensor }));
      expect(shown.text, JSON.stringify(sensor)).toContain(SENTENCE);
      expect(shown.whole, JSON.stringify(sensor)).not.toMatch(NEVER);
    }
  });

  it("says it in Polish, in plain words, with no raw key", async () => {
    const pl = await show(held("least_pause"), "pl");
    const en = await show(held("least_pause"), "en");
    expect(pl.text).not.toBe(en.text);
    expect(pl.text).not.toMatch(/Heating waits/);
    expect(pl.text).toMatch(/przerw/i);
    expect(pl.whole).not.toMatch(NEVER);
  });

  it("says nothing of the pause for a reason of a newer plugin, a near miss, or where the call reads on", async () => {
    for (const reason of ["least_pauses", "Least_Pause", "pause", "", null, 7]) {
      const unknown = await show(held(reason));
      expect(unknown.whole, String(reason)).not.toMatch(/least pause/i);
      expect(unknown.whole, String(reason)).not.toMatch(NEVER);
    }
    const calling = await show(held("least_pause", {}, { [CALL]: ["on", { call_reason: "least_pause" }], [CONTROL]: ["heating", { call_reason: "least_pause" }] }));
    expect(calling.text).not.toContain(SENTENCE);
  });

  it("keeps a lit flame drawn lit, and says nothing of the pause while the flame burns for hot water", async () => {
    const burning = await show(held("least_pause", {}, { [FLAME]: "on", [CH]: "on" }));
    expect(burning.flame).toEqual(["burning"]);
    const hotWater = await show(held("least_pause", {}, { [FLAME]: "on", [DHW]: "on" }));
    expect(hotWater.text).not.toContain(SENTENCE);
    expect(hotWater.pills.every((p) => !p.on)).toBe(true);
  });
});
