import { describe, expect, it } from "vitest";
import { localize } from "./localize";
import { CONDENSING_BELOW, VT_PATH, condensingReturn, liveView, type LiveInputs } from "./live";
import type { HassEntity, Installation } from "./types";

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

const INSTALLATION: Installation = {
  entry_id: "e1",
  title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [
    {
      id: "c1", name: "Radiators", control: "unmixed_shared", fixed_temperature: null,
      max_flow: null, needed: null,
      zones: [
        { entity_id: "climate.a", emitter: "radiator" },
        { entity_id: "climate.b", emitter: "radiator" },
      ],
    },
    {
      id: "c2", name: "Floor", control: "passive_fixed", fixed_temperature: 35, max_flow: 45,
      needed: null,
      zones: [
        { entity_id: "climate.b", emitter: "underfloor" },
        { entity_id: "climate.c", emitter: "underfloor" },
      ],
    },
  ],
  signals: {
    flame: "binary_sensor.flame", flow: "sensor.flow", return: "sensor.return",
    outdoor: "sensor.outdoor", modulation: "sensor.modulation", dhw_active: "binary_sensor.dhw",
  },
  weather: "weather.home",
  entities: {
    control: "switch.control", control_state: "sensor.control_state",
    control_setpoint: "sensor.setpoint", demand_count: "sensor.calling",
    boiler_called: "binary_sensor.called",
  },
  curve: null,
  short_burn_min: 10,
};

function inputs(
  states: HassEntity[],
  installation: Installation = INSTALLATION,
  language = "en",
): LiveInputs {
  return {
    installation,
    states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
    language,
    t: (key, values) => localize(language, key, values),
    stateText: (e) => `«${e.state}»`,
  };
}

const HEATING = [
  entity("sensor.control_state", "heating", { reasons_text: "rooms call for heat" }),
  entity("switch.control", "on"),
  entity("sensor.setpoint", "41.0", { requested: 41.0, read_back: 41.0 }),
  entity("sensor.flow", "40.6"),
  entity("sensor.return", "34.2"),
  entity("sensor.outdoor", "3.8"),
  entity("binary_sensor.flame", "on"),
  entity("sensor.modulation", "34"),
  entity("binary_sensor.dhw", "off"),
  entity("sensor.calling", "2", { calling_zones: ["climate.a", "climate.c"], calling_circuits: ["c1", "c2"] }),
  // VT's own: the page reads none of them.
  entity("climate.a", "heat", { current_temperature: 19.0, temperature: 21.0, on_percent: 0.6 }),
  entity("weather.home", "cloudy", { temperature: 4.4 }),
];

describe("liveView", () => {
  it("shows the control state in Home Assistant's own words, with its reasons", () => {
    const view = liveView(inputs(HEATING));
    expect(view.status).toEqual({
      title: "«heating»", detail: "rooms call for heat", heat: "burning", code: "heating",
    });
    expect(view.control).toEqual({ entityId: "switch.control", on: true, available: true });
  });

  it("tells the reasons in the user's language, Home Assistant's text only without one (F20)", () => {
    const control = entity("sensor.control_state", "heating", {
      reasons: ["demand", "curve"],
      reasons_text: "written by the server",
    });
    const states = HEATING.map((e) => (e.entity_id === control.entity_id ? control : e));
    const detail = (reasonText?: (code: string) => string) =>
      liveView({ ...inputs(states), reasonText }).status.detail;
    expect(detail((code) => `«${code}»`)).toBe("«demand», «curve»");
    expect(detail((code) => (code === "curve" ? "" : code))).toBe("written by the server");
    expect(detail()).toBe("written by the server");
  });

  it("names what blocks control while it may not run, in the user's language (I28)", () => {
    const control = entity("sensor.control_state", "not_allowed", {
      reasons: ["disabled"],
      reasons_text: "the reasons",
      blockers: ["mixing_floor_limiter_not_confirmed", "no_flame_signal"],
      blockers_text: "written by the server",
    });
    const states = HEATING.map((e) => (e.entity_id === control.entity_id ? control : e));
    const detail = (blockerText?: (code: string) => string) =>
      liveView({ ...inputs(states), blockerText }).status.detail;
    expect(detail((code) => `«${code}»`)).toBe("«mixing_floor_limiter_not_confirmed», «no_flame_signal»");
    expect(detail((code) => (code === "no_flame_signal" ? "" : code))).toBe("written by the server");
    expect(detail()).toBe("written by the server");
    const none = entity("sensor.control_state", "not_allowed", { reasons_text: "the reasons" });
    const bare = HEATING.map((e) => (e.entity_id === none.entity_id ? none : e));
    expect(liveView(inputs(bare)).status.detail).toBe("the reasons");  // no blocker told: its reasons
    const heating = entity("sensor.control_state", "heating", {
      reasons_text: "rooms call", blockers_text: "stale",
    });
    const running = HEATING.map((e) => (e.entity_id === heating.entity_id ? heating : e));
    expect(liveView(inputs(running)).status.detail).toBe("rooms call");  // blockers only while blocked
  });

  it("gives every tile its value and what it means", () => {
    const tiles = Object.fromEntries(liveView(inputs(HEATING)).tiles.map((t) => [t.key, t]));
    expect(Object.keys(tiles)).toEqual(["water", "flow", "return", "outdoor", "flame", "rooms"]);
    expect(tiles.water).toMatchObject({ value: "41.0 °C", detail: "confirmed by the boiler" });
    expect(tiles.return.detail).toBe("below 55 °C — the boiler condenses");
    expect(tiles.outdoor).toMatchObject({ value: "3.8 °C", detail: "the boiler's sensor" });
    expect(tiles.flame).toMatchObject({ value: "On", detail: "modulation 34 %" });
  });

  it("judges the return by the heat source's own condensing return, natural gas's only without it (I22.9)", () => {
    const fuel = (condensing_return: unknown) =>
      ({ ...INSTALLATION, boiler: { ...INSTALLATION.boiler, condensing_return } }) as Installation;
    const returnTile = (installation: Installation, value = "34.2") => {
      const states = HEATING.map((e) => (e.entity_id === "sensor.return" ? entity("sensor.return", value, e.attributes) : e));
      return liveView(inputs(states, installation)).tiles.find((t) => t.key === "return")?.detail;
    };
    // Oil condenses below 47 °C: a return of 50 °C does not, which natural gas's 55 °C said it did.
    expect(returnTile(fuel(47), "50")).toBe("water coming back");
    expect(returnTile(fuel(47), "45")).toBe("below 47 °C — the boiler condenses");
    expect(returnTile(fuel(51), "34.2")).toBe("below 51 °C — the boiler condenses");
    // An older plugin, or a value that is no temperature: natural gas's.
    for (const wrong of [undefined, null, "47", Number.NaN, 0, 500]) {
      expect(condensingReturn(fuel(wrong))).toBe(CONDENSING_BELOW);
      expect(returnTile(fuel(wrong), "50")).toBe("below 55 °C — the boiler condenses");
    }
  });

  it("counts the rooms calling as the plugin does, with VT's page for the rooms themselves", () => {
    const rooms = liveView(inputs(HEATING)).tiles.find((t) => t.key === "rooms");
    expect(rooms).toEqual({
      key: "rooms", label: "Rooms", value: "2", detail: "calling for heat",
      link: { path: "/config/integrations/integration/versatile_thermostat", text: "Rooms in Versatile Thermostat" },
    });
    expect(VT_PATH).toBe("/config/integrations/integration/versatile_thermostat");
    // Not known: a gap, never a number filled in.
    const unknown = liveView(inputs([entity("sensor.calling", "unknown")])).tiles;
    expect(unknown.find((t) => t.key === "rooms")?.value).toBe("—");
    // Without the plugin's count — control not set up — no tile, whatever VT holds.
    const noCount = { ...INSTALLATION, entities: {} };
    const states = HEATING.filter((e) => e.entity_id !== "sensor.calling");
    expect(liveView(inputs(states, noCount)).tiles.map((t) => t.key)).not.toContain("rooms");
  });

  it("names each room calling once, a parent's thermostats by the parent (I14.8)", () => {
    const named: Installation = {
      ...INSTALLATION,
      room_names: { "climate.a": "Kitchen", "climate.b": "Kitchen", "climate.c": "Bedroom" },
    };
    const calling = entity("sensor.calling", "3", {
      calling_zones: ["climate.a", "climate.b", "climate.c"],
    });
    const rooms = liveView(inputs([calling], named)).tiles.find((t) => t.key === "rooms");
    expect(rooms).toMatchObject({ value: "2", detail: "calling for heat: Kitchen, Bedroom" });
    // None calling: the count, and the tile's usual words.
    const none = entity("sensor.calling", "0", { calling_zones: [] });
    expect(liveView(inputs([none], named)).tiles.find((t) => t.key === "rooms")).toMatchObject({
      value: "0", detail: "calling for heat",
    });
    // Not known: a gap, whatever the list says.
    const unknown = entity("sensor.calling", "unknown", { calling_zones: [] });
    expect(liveView(inputs([unknown], named)).tiles.find((t) => t.key === "rooms")?.value).toBe("—");
  });

  it("says VT needs a reload while it has handed no room over (I14.4, N23)", () => {
    const reload: Installation = { ...INSTALLATION, vt_reload_needed: true };
    const rooms = liveView(inputs([entity("sensor.calling", "unknown")], reload)).tiles.find(
      (t) => t.key === "rooms",
    );
    expect(rooms).toMatchObject({
      value: "—",
      detail: "Versatile Thermostat has handed no room over yet: reload it once",
      link: { text: "Rooms in Versatile Thermostat" },
    });
    // Shown even before the plugin's count exists.
    const noCount = { ...reload, entities: {} };
    expect(liveView(inputs([], noCount)).tiles.map((t) => t.key)).toContain("rooms");
    const pl = liveView(inputs([], noCount, "pl")).tiles.find((t) => t.key === "rooms");
    expect(pl?.detail).toBe("Versatile Thermostat nie przekazał jeszcze pokoi: przeładuj go raz");
  });

  it("writes the numbers in the user's language", () => {
    const tiles = liveView(inputs(HEATING, INSTALLATION, "pl")).tiles;
    expect(tiles.find((t) => t.key === "flow")?.value).toBe("40,6 °C");
    expect(tiles.find((t) => t.key === "rooms")).toMatchObject({
      value: "2", detail: "wołające o ciepło", link: { text: "Pokoje w Versatile Thermostat" },
    });
  });

  it("says when the boiler has not confirmed, and when nothing is asked", () => {
    const waiting = liveView(inputs([entity("sensor.setpoint", "unknown", { requested: 45, read_back: 41 })]));
    expect(waiting.tiles[0].detail).toBe("waiting for the boiler to confirm");
    const none = liveView(inputs([entity("sensor.setpoint", "unknown", { requested: null })]));
    expect(none.tiles[0]).toMatchObject({ value: "—", detail: "nothing asked now" });
  });

  // I15.2: a past moment of the last 24 h, as the recorder keeps it — the confirmed setpoint as
  // the state, without `requested` and `read_back`.
  it("reads the water asked for at a past moment from the recorded confirmed setpoint", () => {
    const past = liveView(inputs([entity("sensor.setpoint", "44.5", { unit_of_measurement: "°C" })]));
    expect(past.tiles[0]).toMatchObject({ value: "44.5 °C", detail: "confirmed by the boiler" });
    const off = liveView(inputs([entity("sensor.setpoint", "unknown", { unit_of_measurement: "°C" })]));
    expect(off.tiles[0]).toMatchObject({ value: "—", detail: "nothing asked now" });
  });

  it("names hot water and the weather's temperature where the sensor is missing", () => {
    const view = liveView(
      inputs([
        entity("binary_sensor.flame", "on"),
        entity("binary_sensor.dhw", "on"),
        entity("sensor.outdoor", "unavailable"),
        entity("weather.home", "rainy", { temperature: 4.4 }),
        entity("sensor.return", "58"),
      ]),
    );
    const tiles = Object.fromEntries(view.tiles.map((t) => [t.key, t]));
    expect(tiles.flame.detail).toBe("hot water");
    expect(tiles.outdoor).toMatchObject({ value: "4.4 °C", detail: "from the weather" });
    expect(tiles.return.detail).toBe("water coming back");
  });

  it("shows nothing it has no entity for", () => {
    const bare: Installation = { ...INSTALLATION, signals: {}, weather: null, entities: {}, circuits: [] };
    const view = liveView(inputs([], bare));
    expect(view.tiles).toEqual([]);
    expect(view.control).toBeNull();
    expect(view.status).toMatchObject({ code: "monitoring", heat: "off" });
    expect(view.status.detail).toContain("Control is not set up");
  });

  it("tells the burner lit from the boiler called for heat between burns", () => {
    const status = (states: HassEntity[]) => liveView(inputs(states)).status.heat;
    const heating = entity("sensor.control_state", "heating");
    // Called — by the plugin's heat call, else by a mode that calls — the burner off for now.
    expect(status([heating, entity("binary_sensor.called", "on"), entity("binary_sensor.flame", "off")])).toBe("called");
    expect(status([heating, entity("binary_sensor.flame", "off")])).toBe("called");
    expect(status([entity("sensor.control_state", "fallback")])).toBe("called");
    // Lit: whatever control says, the burner burns (hot water too).
    expect(status([entity("sensor.control_state", "idle"), entity("binary_sensor.flame", "on")])).toBe("burning");
    // Not heating: idle, handed back, or a heat call that says no.
    expect(status([entity("sensor.control_state", "idle"), entity("binary_sensor.flame", "off")])).toBe("off");
    expect(status([heating, entity("binary_sensor.called", "off")])).toBe("off");
    expect(status([entity("sensor.control_state", "handed_back")])).toBe("off");
  });

  it("tells the burner's state where control is not set up", () => {
    const monitorOnly: Installation = { ...INSTALLATION, entities: {} };
    expect(liveView(inputs([entity("binary_sensor.flame", "on")], monitorOnly)).status.detail).toBe(
      "The burner is on.",
    );
    expect(liveView(inputs([entity("binary_sensor.flame", "off")], monitorOnly)).status.detail).toBe(
      "The burner is off.",
    );
  });

  it("marks an unavailable Control switch", () => {
    const view = liveView(inputs([entity("switch.control", "unavailable")]));
    expect(view.control).toMatchObject({ on: false, available: false });
  });
});
