// @vitest-environment happy-dom
// W9 (docs/en/development/plans/plan-w61-enough-flow.md, R39 to R41): the VTherm Dashboard's widgets
// and a room's valve held open until the boiler's pump stops — "Boiler now" says of the room "held
// open for the pump" in place of "calls", its circuit takes no heat, and the reason
// `only_held_valves` is told; the alarms' widget names the rooms and the valves of "A held valve did
// not close". Drawn in the SDK's fake dashboard, with only what the dashboard gives them. Written
// from the plan and the contract, not from the code.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { describe, expect, it } from "vitest";
import enPlugin from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import plPlugin from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import type { AlarmsView } from "./alarms";
import { circuitsNow, type DashboardAlarms, type DashboardBoilerNow } from "./dashboard-widgets";
import "./dashboard-widgets"; // defines the widgets' elements
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ALARMS_WIDGET_TAG, BOILER_NOW_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { localize } from "./localize";
import type { HassEntity, HomeAssistant, Installation } from "./types";

const FLAME = "binary_sensor.flame";
const DHW = "binary_sensor.dhw";
const PUMP = "binary_sensor.pump";
const CALL = "binary_sensor.boiler_called";
const CONTROL = "sensor.control_state";
const DEMAND = "sensor.demand";
const VALVE = "binary_sensor.valve_held";
const NOT_CLOSED = "binary_sensor.valve_not_closed";

const zone = (entity_id: string, emitter = "radiator", held_open: unknown = false) => ({ entity_id, emitter, held_open });
const INSTALLATION = {
  entry_id: "abc",
  title: "Boiler",
  entities: {
    control_state: CONTROL, boiler_called: CALL, demand_count: DEMAND, valve_held: VALVE,
    alarm_valve_not_closed: NOT_CLOSED,
  },
  signals: { flame: FLAME, dhw_active: DHW, pump_running: PUMP },
  boiler: { type: null, dhw: "combi", condensing: true },
  circuits: [
    {
      id: "1", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
      // Room A has two thermostats under one parent: one room, one line.
      zones: [zone("climate.a1"), zone("climate.a2"), zone("climate.b")],
    },
    {
      id: "2", name: "Floor", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
      zones: [zone("climate.c", "underfloor")],
    },
  ],
  room_names: { "climate.a1": "Room A", "climate.a2": "Room A", "climate.b": "Room B", "climate.c": "Room C" },
  weather: null,
} as unknown as Installation;

type Setup = Record<string, string | [string, Record<string, unknown>]>;

/** Nobody calls, the burner is out, the pump runs on; `rooms` are held open. */
function after(rooms: unknown, extra: Setup = {}): Setup {
  return {
    [FLAME]: "off", [DHW]: "off", [PUMP]: "on",
    [DEMAND]: ["0", { calling_zones: [], calling_circuits: [] }],
    [CALL]: ["off", { call_reason: "no_demand" }],
    [CONTROL]: ["idle", { call_reason: "no_demand", reasons: ["no_demand"] }],
    [VALVE]: ["on", { rooms, valves: ["Valve"] }],
    ...extra,
  };
}

const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const NEVER = /NaN|undefined|null|\[object|\b(status|schematic|dashboard|checks)\.[a-z_]+|\bonly_held_valves\b|\bheld_open\b/;

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

function host(language: string, alarms: AlarmsView, installation: Installation) {
  const made = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) made.registerPlugin(native);
  made.registerPlugin(definition);
  made.hass.setLanguage(language);
  made.hass.setWebSocketHandler((message) => {
    if (message.type === "vtherm_smart_boiler/alarms") return alarms;
    if (message.type === "vtherm_smart_boiler/installation") return installation;
    throw { code: "unknown_command", message: String(message.type) };
  });
  const placed = (tag: string) =>
    made.resolved("global_widget").find((found) => (found.contribution as { component: string }).component === tag) as PlacedEntry;
  return { made, placed };
}

/** "Boiler now": each circuit with its state and its rooms' lines, and the boiler's words. */
async function show(setup: Setup, language = "en", installation = INSTALLATION) {
  const { made, placed } = host(language, { alarms: [], unknown: [], shortfalls: {}, checks: [] }, installation);
  for (const [id, value] of Object.entries(setup)) {
    if (typeof value === "string") made.hass.setState(id, value);
    else made.hass.setState(id, value[0], value[1]);
  }
  const element = (await made.render(placed(BOILER_NOW_WIDGET_TAG), {})) as unknown as DashboardBoilerNow & { updateComplete: Promise<unknown> };
  await settle();
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  return {
    boiler: fold(root.querySelector('[data-group="boiler"]')?.textContent),
    whole: fold(root.textContent),
    circuits: [...root.querySelectorAll('[data-group="circuits"] li.circuit')].map((c) => ({
      on: c.classList.contains("on"),
      state: fold(c.querySelector(".pill")?.textContent),
      rooms: [...c.querySelectorAll(".rooms li")].map((r) => fold(r.textContent)),
      calls: c.querySelectorAll(".rooms li.calls").length,
    })),
  };
}

describe("the Boiler now widget and a valve held open for the pump (R41)", () => {
  it("says it of the room in place of 'calls', once for a room of two thermostats, and its circuit takes no heat", async () => {
    const shown = await show(after(["Room A"]));
    expect(shown.circuits).toEqual([
      { on: false, state: "held open for the pump", rooms: ["Room A · held open for the pump", "Room B"], calls: 0 },
      { on: false, state: localize("en", "schematic.circulates_no_room"), rooms: ["Room C"], calls: 0 },
    ]);
    expect(shown.whole).not.toMatch(NEVER);
  });

  it("says it in Polish", async () => {
    const shown = await show(after(["Room C"]), "pl");
    expect(shown.circuits[1]).toMatchObject({ on: false, state: "otwarty dla pompy", rooms: ["Room C · otwarty dla pompy"] });
    expect(shown.whole).not.toMatch(/held open/);
  });

  it("a held room beside a calling one: the circuit takes heat, each room is told as it is", async () => {
    const shown = await show(after(["Room A"], {
      [FLAME]: "on", [CALL]: "on", [CONTROL]: "heating",
      [DEMAND]: ["1", { calling_zones: ["climate.b"], calling_circuits: ["1"] }],
    }));
    expect(shown.circuits[0]).toEqual({ on: true, state: "takes heat", rooms: ["Room A · held open for the pump", "Room B · calls"], calls: 1 });
  });

  it("a room that calls is never told as held, also by the other thermostat of it", async () => {
    for (const caller of ["climate.a1", "climate.a2"]) {
      const shown = await show(after(["Room A"], {
        [FLAME]: "on", [CALL]: "on", [CONTROL]: "heating",
        [DEMAND]: ["1", { calling_zones: [caller], calling_circuits: ["1"] }],
      }));
      expect(shown.circuits[0].rooms, caller).toEqual(["Room A · calls", "Room B"]);
      expect(shown.whole, caller).not.toMatch(/held open/);
    }
  });

  it("says nothing of it with the sensor off, unavailable, naming nobody or of a wrong type", async () => {
    for (const valve of [["off", { rooms: ["Room A"] }], ["unavailable", {}], ["unknown", {}], ["on", { rooms: [] }], ["on", { rooms: 7 }], ["on", {}]] as [string, Record<string, unknown>][]) {
      const shown = await show(after([], { [VALVE]: valve }));
      expect(shown.circuits.flatMap((c) => c.rooms), JSON.stringify(valve)).toEqual(["Room A", "Room B", "Room C"]);
      expect(shown.whole, JSON.stringify(valve)).not.toMatch(/held open/);
      expect(shown.whole, JSON.stringify(valve)).not.toMatch(NEVER);
    }
  });

  it("goes by the plugin's answer where the sensor is switched off in Home Assistant", async () => {
    const { valve_held: _gone, ...entities } = INSTALLATION.entities;
    const answered = {
      ...INSTALLATION, entities,
      circuits: [{ ...INSTALLATION.circuits[0], zones: [zone("climate.a1"), zone("climate.b", "radiator", true)] }, INSTALLATION.circuits[1]],
    } as unknown as Installation;
    const shown = await show(after(["Room A"]), "en", answered);
    expect(shown.circuits[0].rooms).toEqual(["Room A", "Room B · held open for the pump"]);
  });

  it("with the rooms not known, draws no circuit as held or taking heat, and does not crash", async () => {
    const shown = await show(after(["Room A"], { [DEMAND]: "unavailable" }));
    expect(shown.circuits.map((c) => [c.on, c.calls])).toEqual([[false, 0], [false, 0]]);
    expect(shown.circuits.map((c) => c.state)).not.toContain("held open for the pump");
    expect(shown.circuits.flatMap((c) => c.rooms)).toEqual(["Room A", "Room B", "Room C"]); // no room marked
    expect(shown.whole).not.toMatch(NEVER);
  });

  it("marks only the thermostat of the held valve where two on two circuits share a name", async () => {
    const twins = {
      ...INSTALLATION,
      circuits: [{ ...INSTALLATION.circuits[0], zones: [zone("climate.a1")] }, { ...INSTALLATION.circuits[1], zones: [zone("climate.a2", "underfloor")] }],
    } as unknown as Installation;
    const shown = await show(after([], { [VALVE]: ["on", { rooms: ["Room A"], zones: ["climate.a2"] }] }), "en", twins);
    expect(shown.circuits.map((c) => c.rooms)).toEqual([["Room A"], ["Room A · held open for the pump"]]);
    expect(shown.circuits.map((c) => c.state)).toEqual([localize("en", "schematic.circulates_no_room"), "held open for the pump"]);
  });

  it("marks a room on two circuits under neither", async () => {
    const split = {
      ...INSTALLATION,
      circuits: [{ ...INSTALLATION.circuits[0], zones: [zone("climate.b", "radiator", true)] }, { ...INSTALLATION.circuits[1], zones: [zone("climate.b", "underfloor", true)] }],
    } as unknown as Installation;
    for (const attributes of [{ rooms: ["Room B"], zones: ["climate.b"] }, { rooms: ["Room B"] }, {}] as Record<string, unknown>[]) {
      const shown = await show(after([], { [VALVE]: ["on", attributes] }), "en", split);
      expect(shown.circuits.map((c) => c.rooms), JSON.stringify(attributes)).toEqual([["Room B"], ["Room B"]]);
      expect(shown.whole, JSON.stringify(attributes)).not.toMatch(/held open/);
    }
  });

  it("tells no held room of a past moment", () => {
    const states = Object.fromEntries(
      Object.entries(after(["Room A"])).map(([id, value]) => {
        const [state, attributes] = typeof value === "string" ? [value, {}] : value;
        return [id, { entity_id: id, state, attributes, last_changed: "", last_updated: "" } as HassEntity];
      }),
    );
    const inputs = {
      installation: INSTALLATION, states, language: "en",
      t: (key: string, values?: Record<string, string>) => localize("en", key, values),
      stateText: (e: HassEntity) => e.state,
    };
    expect(circuitsNow(inputs)[0].rooms).toEqual([{ name: "Room A", calls: false, heldOpen: true }, { name: "Room B", calls: false }]);
    for (const c of circuitsNow({ ...inputs, past: true })) {
      expect(c.state).not.toBe("held_open");
      for (const room of c.rooms) expect("heldOpen" in room).toBe(false);
    }
  });

  it("tells that only held valves would call, with the call off; not with the call on", async () => {
    const reason = { call_reason: "only_held_valves", reasons: ["only_held_valves"] };
    const off = await show(after(["Room A"], { [CALL]: ["off", reason], [CONTROL]: ["idle", reason] }));
    expect(off.boiler).toContain("Only valves held open for the pump would call");
    expect(off.whole).not.toMatch(NEVER);
    const pl = await show(after(["Room A"], { [CALL]: ["off", reason], [CONTROL]: ["idle", reason] }), "pl");
    expect(pl.boiler).toContain("Wołają już tylko zawory trzymane otwarte dla pompy");
    const on = await show(after(["Room A"], { [CALL]: ["on", reason], [CONTROL]: ["heating", reason] }));
    expect(on.whole).not.toMatch(/Only valves held open/);
  });
});

describe("the alarms' widget and 'A held valve did not close' (R39)", () => {
  const KEY = "alarm_valve_not_closed";
  const textsOf = (tree: unknown) => (key: string): string => {
    let node: unknown = tree;
    for (const part of key.split(".").slice(2)) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
  const TEXTS = { en: textsOf(enPlugin), pl: textsOf(plPlugin) };

  async function widget(state: [string, unknown] | null, language: "en" | "pl" = "en") {
    const alarm = { key: KEY, level: "alarm", entity_id: NOT_CLOSED, reason: null, finding: null, limit: null, since: null, why: null };
    const { made, placed } = host(language, { alarms: [alarm], unknown: [], shortfalls: {}, checks: [] } as unknown as AlarmsView, INSTALLATION);
    const element = (await made.render(placed(ALARMS_WIDGET_TAG), {})) as unknown as DashboardAlarms & {
      hass: HomeAssistant; texts: unknown; updateComplete: Promise<unknown>;
    };
    await settle();
    element.texts = TEXTS[language];
    const states = state ? { [NOT_CLOSED]: { entity_id: NOT_CLOSED, state: state[0], attributes: state[1], last_changed: "", last_updated: "" } } : {};
    element.hass = { ...element.hass, states } as unknown as HomeAssistant;
    await element.updateComplete;
    const item = (element.shadowRoot as ShadowRoot).querySelector(`li.alarm[data-key="${KEY}"]`);
    return { text: fold(item?.textContent), found: [...(item?.querySelectorAll(":scope > .found") ?? [])].map((line) => fold(line.textContent)) };
  }

  it("names the alarm, its rooms and its valves, in English and in Polish", async () => {
    const names = { rooms: ["Room A"], valves: ["Valve A", "Valve B"] };
    const en = await widget(["on", names]);
    expect(en.text).toContain("A held valve did not close");
    expect(en.found).toEqual(["Rooms it is about: Room A", "Valves it is about: Valve A, Valve B"]);
    const pl = await widget(["on", names], "pl");
    expect(pl.text).toContain("Trzymany zawór się nie zamknął");
    expect(pl.found).toEqual(["Pokoje, których to dotyczy: Room A", "Zawory, których to dotyczy: Valve A, Valve B"]);
  });

  it("is told with no names where there are none, once it is off, or where they are of a wrong type", async () => {
    for (const state of [["on", {}], ["on", { rooms: 7, valves: "Valve A" }], ["off", { rooms: ["Room A"] }], ["unavailable", {}], null] as ([string, unknown] | null)[]) {
      const shown = await widget(state);
      expect(shown.text, JSON.stringify(state)).toContain("A held valve did not close");
      expect(shown.found, JSON.stringify(state)).toEqual([]);
      expect(shown.text, JSON.stringify(state)).not.toMatch(/undefined|\[object/);
    }
  });
});
