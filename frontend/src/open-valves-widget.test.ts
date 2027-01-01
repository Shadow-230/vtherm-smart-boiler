// @vitest-environment happy-dom
// W61.11 (docs/en/development/plans/plan-w61-enough-flow.md, R17 to R20; the fifth wave's contract,
// section 1, points 1 and 3): the VTherm Dashboard's widgets — "Boiler now" and the alarms' — say
// the limit of open valves as the page does: one sentence where VT or a room calls and the
// plugin's limit holds heating off, the lock's alarm with the rooms, valves and circuits it names.
// Drawn in the SDK's fake dashboard, with only what the dashboard gives them. Written from the
// plan and the contract, not from the code.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import enPlugin from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import plPlugin from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import type { AlarmsView } from "./alarms";
import type { DashboardAlarms, DashboardBoilerNow } from "./dashboard-widgets";
import "./dashboard-widgets"; // defines the widgets' elements
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import type { HassEntity, HomeAssistant, Installation } from "./types";

const FLAME = "binary_sensor.otgw_flame";
const DHW = "binary_sensor.otgw_dhw";
const PUMP = "binary_sensor.otgw_pump";
const CH = "binary_sensor.otgw_ch";
const CALL = "binary_sensor.boiler_called";
const CONTROL = "sensor.boiler_control_state";
const DEMAND = "sensor.boiler_demand";
const HELD = "binary_sensor.boiler_heating_held";
const LOCK = "binary_sensor.boiler_valves_not_known";

const INSTALLATION = {
  entry_id: "abc",
  title: "Boiler",
  entities: {
    control_state: CONTROL,
    boiler_called: CALL,
    demand_count: DEMAND,
    heating_held: HELD,
    alarm_valves_not_known: LOCK,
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

/** VT or a room calls, the burner is out, the pump runs: the limit holds heating off for `reason`. */
function held(reason: string, attributes: Record<string, unknown> = {}, extra: Setup = {}): Setup {
  return {
    [FLAME]: "off", [DHW]: "off", [CH]: "off", [PUMP]: "on",
    [DEMAND]: ["1", { calling_zones: ["climate.room_a"], calling_circuits: ["1"] }],
    [CALL]: ["off", { call_reason: reason }],
    [CONTROL]: ["idle", { call_reason: reason, reasons: [reason] }],
    [HELD]: ["on", { reason, may_start: false, start_above: 50, stop_below: 30, openings_sum: 30, openings_not_known: 0, ...attributes }],
    ...extra,
  };
}

function overview(language = "en", installation: Installation = INSTALLATION) {
  const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  host.hass.setLanguage(language);
  host.hass.setWebSocketHandler((message) => {
    if (message.type === "vtherm_smart_boiler/alarms") return ALL_WELL;
    if (message.type === "vtherm_smart_boiler/installation") return installation;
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

const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|schematic|dashboard|checks)\.[a-z_]+|\bvalves_(too_closed|not_known|opening)\b|\(\)/;
const NO_CALL = /VT does not call|no demand|Nothing calls|no room calls/i;
const WAITS = "Heating waits: openings together 30 %, 50 % needed to start";

describe("the Boiler now widget and the limit of open valves (W61.11)", () => {
  it("says too few valves are open with the sum now and the sum needed, not that the burner waits", async () => {
    const shown = await show(held("valves_too_closed"));
    expect(shown.text).toContain(WAITS);
    expect(shown.text).not.toMatch(/burner is not lit/i);
    expect(shown.text).not.toMatch(/Called for heat/i);
    expect(shown.text).not.toMatch(NO_CALL);
    expect(shown.whole).not.toMatch(NEVER);
  });

  it("draws no flame and takes heat to no circuit", async () => {
    for (const reason of ["valves_too_closed", "valves_not_known", "valves_opening"]) {
      const shown = await show(held(reason));
      expect(shown.flame, reason).not.toContain("called");
      expect(shown.flame, reason).not.toContain("called_unknown");
      expect(shown.flame, reason).not.toContain("burning");
      expect(shown.pills.every((p) => !p.on), reason).toBe(true);
      expect(shown.pills.map((p) => p.text), reason).not.toContain("takes heat");
    }
  });

  it("says heating is locked and names the valves where the alarm is on", async () => {
    const shown = await show(held("valves_not_known", {}, { [LOCK]: ["on", { valves: ["Valve A", "Valve B"], rooms: ["Room A"], circuits: ["1"] }] }));
    expect(shown.text).toMatch(/Heating is locked: a valve cannot be read/);
    expect(shown.text).toContain("Valve A");
    expect(shown.text).toContain("Valve B");
    expect(shown.text).not.toMatch(NO_CALL);
    expect(shown.whole).not.toMatch(NEVER);
  });

  it("says it without names where the alarm is off, and counts the rest beyond three", async () => {
    const off = await show(held("valves_not_known", { openings_not_known: 2 }, { [LOCK]: ["off", { valves: ["Valve A"] }] }));
    expect(off.text).toContain("Heating is locked: a valve cannot be read");
    expect(off.text).not.toContain("Valve A");
    // No valve cannot be read (a head that never tells its opening, a circuit's way): another sentence.
    const unread = await show(held("valves_not_known", { openings_not_known: 0 }, { [LOCK]: ["on", { valves: [], circuits: ["1"] }] }));
    expect(unread.text).toContain("Heating is locked: the plugin cannot tell whether a valve is open");
    expect(unread.text).not.toContain("a valve cannot be read");
    const many = await show(held("valves_not_known", {}, { [LOCK]: ["on", { valves: ["V1", "V2", "V3", "V4", "V5"] }] }));
    expect(many.text).toMatch(/V1, V2, V3 and 2 more/);
    expect(many.text).not.toMatch(/V[45]/);
    const none = await show(held("valves_not_known", {}, { [LOCK]: ["on", { valves: [] }] }));
    expect(none.text).not.toContain("()");
  });

  it("says heating starts once the valve is open", async () => {
    const shown = await show(held("valves_opening", { reason: null }));
    expect(shown.text).toContain("Heating starts once the valve is open");
    expect(shown.text).not.toMatch(NO_CALL);
  });

  it("says a room too small to heat alone waits for others, with no figure, in both languages (W66)", async () => {
    const LINE = {
      en: "Heating waits: a room too small to heat alone waits for other rooms",
      pl: "Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne",
    };
    for (const language of ["en", "pl"] as const) {
      for (const attributes of [{ openings_sum: 0 }, { openings_sum: 48 }, { openings_sum: "x", start_above: null }]) {
        const shown = await show(held("small_rooms_wait", attributes), language);
        expect(shown.text, language).toContain(LINE[language]);
        expect(shown.text, language).not.toMatch(/%/);
        expect(shown.text, language).not.toMatch(NO_CALL);
        expect(shown.text, language).not.toMatch(/burner is not lit/i);
        expect(shown.whole, language).not.toMatch(NEVER);
        expect(shown.whole, language).not.toMatch(/small_rooms/);
        expect(shown.flame, language).not.toContain("called");
        expect(shown.flame, language).not.toContain("burning");
        expect(shown.pills.every((p) => !p.on), language).toBe(true);
      }
    }
  });

  it("says it in Polish, in plain words, with no raw key", async () => {
    for (const reason of ["valves_too_closed", "valves_not_known", "valves_opening"]) {
      const pl = await show(held(reason), "pl");
      const en = await show(held(reason), "en");
      expect(pl.text, reason).not.toBe(en.text);
      expect(pl.text, reason).not.toMatch(/Heating waits|Heating is locked|Heating starts once/);
      expect(pl.whole, reason).not.toMatch(NEVER);
    }
    const closed = await show(held("valves_too_closed"), "pl");
    expect(closed.text).toMatch(/30\s*%/);
    expect(closed.text).toMatch(/50\s*%/);
  });

  it("tells no figure the sensor does not give: off, unavailable, missing or wrong attributes", async () => {
    for (const sensor of [["off", {}], ["unavailable", {}], ["on", { start_above: "abc", openings_sum: Number.NaN }], ["on", { start_above: null }]] as [string, Record<string, unknown>][]) {
      const shown = await show(held("valves_too_closed", {}, { [HELD]: sensor }));
      expect(shown.text, JSON.stringify(sensor)).toContain("Heating waits: too few valves are open");
      expect(shown.whole, JSON.stringify(sensor)).not.toMatch(NEVER);
    }
    const {
      [HELD]: _sensor,
      ...without
    } = held("valves_too_closed");
    const shown = await show(without);
    expect(shown.text).toContain("Heating waits: too few valves are open");
  });

  it("says nothing of a hold for a reason of a newer plugin, or where the call reads on", async () => {
    const unknown = await show(held("valves_gremlins"));
    expect(unknown.whole).not.toMatch(/Heating waits|Heating is locked|Heating starts once/);
    expect(unknown.whole).not.toMatch(NEVER);
    const calling = await show(held("valves_too_closed", {}, { [CALL]: ["on", { call_reason: "valves_too_closed" }], [CONTROL]: ["heating", { call_reason: "valves_too_closed" }] }));
    expect(calling.text).not.toMatch(/Heating waits/);
  });

  it("keeps a lit flame drawn lit, and says nothing of the hold while the flame burns for hot water", async () => {
    const burning = await show(held("valves_too_closed", {}, { [FLAME]: "on", [CH]: "on" }));
    expect(burning.flame).toEqual(["burning"]);
    const hotWater = await show(held("valves_too_closed", {}, { [FLAME]: "on", [DHW]: "on" }));
    expect(hotWater.text).not.toMatch(/Heating waits/);
    expect(hotWater.pills.every((p) => !p.on)).toBe(true);
  });
});

// ------------------------------------------------------------------------------ the alarms' widget

describe("the alarms' widget and the lock's alarm (W61.11)", () => {
  const KEY = "alarm_valves_not_known";
  const TEXTS = {
    en: textsOf(enPlugin),
    pl: textsOf(plPlugin),
  };
  function textsOf(tree: unknown) {
    return (key: string): string => {
      let node: unknown = tree;
      for (const part of key.split(".").slice(2)) {
        if (typeof node !== "object" || node === null) return "";
        node = (node as Record<string, unknown>)[part];
      }
      return typeof node === "string" ? node : "";
    };
  }
  const entity = (id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
    entity_id: id, state, attributes, last_changed: "", last_updated: "",
  });

  async function widget(states: Record<string, HassEntity>, language: "en" | "pl" = "en", key = KEY) {
    const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
    for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
    host.registerPlugin(definition);
    host.hass.setLanguage(language);
    const alarm = { key, level: "alarm", entity_id: LOCK, reason: null, finding: null, limit: null, since: null, why: null };
    host.hass.setWebSocketHandler((message) => {
      if (message.type === "vtherm_smart_boiler/alarms") {
        return { alarms: [alarm], unknown: [], shortfalls: {}, checks: [] } as unknown as AlarmsView;
      }
      if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
      throw { code: "unknown_command", message: String(message.type) };
    });
    const entry = host
      .resolved("global_widget")
      .find((found) => (found.contribution as { component: string }).component === ALARMS_WIDGET_TAG) as PlacedEntry;
    const element = (await host.render(entry, {})) as unknown as DashboardAlarms & {
      hass: HomeAssistant; texts: unknown; updateComplete: Promise<unknown>;
    };
    await settle();
    element.texts = TEXTS[language];
    element.hass = { ...element.hass, states } as HomeAssistant;
    await element.updateComplete;
    const root = element.shadowRoot as ShadowRoot;
    return {
      root,
      found: () => [...root.querySelectorAll(`li.alarm[data-key="${key}"] > .found`)].map((line) => fold(line.textContent)),
    };
  }
  const states = (state: string, attributes: Record<string, unknown>) => ({ [LOCK]: entity(LOCK, state, attributes) });
  const NAMES = { rooms: ["Room A", "Room B"], valves: ["Valve A"], circuits: ["Circuit 1"] };

  it("names the rooms, the valves and the circuits under the alarm, in English and in Polish", async () => {
    const { found } = await widget(states("on", NAMES));
    expect(found()).toEqual([
      "Rooms it is about: Room A, Room B",
      "Valves that cannot be read: Valve A",
      "Circuits whose way cannot be read: Circuit 1",
    ]);
    const polish = await widget(states("on", NAMES), "pl");
    expect(polish.found()).toEqual([
      "Pokoje, których to dotyczy: Room A, Room B",
      "Zawory, których nie da się odczytać: Valve A",
      "Obiegi, których drogi nie da się odczytać: Circuit 1",
    ]);
  });

  it("leaves out a part that is missing, empty or of the wrong type, and names the names among others", async () => {
    expect((await widget(states("on", { valves: ["Valve A"] }))).found()).toEqual(["Valves that cannot be read: Valve A"]);
    expect((await widget(states("on", { rooms: [7, "Room A", null, ""], valves: [], circuits: "C" }))).found()).toEqual([
      "Rooms it is about: Room A",
    ]);
    for (const wrong of [null, 7, "x", true, [], { 0: "Room A" }]) {
      const { root, found } = await widget(states("on", { rooms: wrong, valves: wrong, circuits: wrong }));
      expect(root.querySelectorAll("li.alarm"), JSON.stringify(wrong)).toHaveLength(1);
      expect(found(), JSON.stringify(wrong)).toEqual([]);
      expect(fold(root.textContent), JSON.stringify(wrong)).not.toMatch(NEVER);
    }
  });

  it("names nothing once the alarm is off, unavailable or gone, and nothing for another alarm", async () => {
    for (const state of ["off", "unavailable", "unknown"]) {
      expect((await widget(states(state, NAMES))).found(), state).toEqual([]);
    }
    expect((await widget({})).found()).toEqual([]);
    expect((await widget(states("on", NAMES), "en", "alarm_pressure_low")).found()).toEqual([]);
  });
});
