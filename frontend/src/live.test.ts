import { describe, expect, it } from "vitest";
import { localize } from "./localize";
import {
  CONDENSING_BELOW,
  VT_PATH,
  condensingReturn,
  controlStateText,
  liveView,
  type LiveInputs,
} from "./live";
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
    // W31, D1.1 (a): the two calling states are worded as the command they are, not "Heating";
    // every other state keeps Home Assistant's own text.
    expect(view.status).toEqual({
      title: "Calls the boiler for heat", detail: "rooms call for heat", heat: "burning", code: "heating",
    });
    const idle = HEATING.map((e) => (e.entity_id === "sensor.control_state" ? entity(e.entity_id, "idle") : e));
    expect(liveView(inputs(idle)).status.title).toBe("«idle»");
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
    // W31: no flame picked, no call: the plugin does not see the burner (it was "not heating").
    expect(view.status).toMatchObject({ code: "monitoring", heat: "unknown" });
    expect(view.status.detail).toContain("Control is not set up");
  });

  it("tells the burner lit from the boiler called for heat between burns", () => {
    const status = (states: HassEntity[]) => liveView(inputs(states)).status.heat;
    const heating = entity("sensor.control_state", "heating");
    const off = entity("binary_sensor.flame", "off");
    // Called — by the plugin's heat call, else by a mode that calls — the burner known off.
    expect(status([heating, entity("binary_sensor.called", "on"), off])).toBe("called");
    expect(status([heating, off])).toBe("called");
    expect(status([entity("sensor.control_state", "fallback"), off])).toBe("called");
    // Lit: whatever control says, the burner burns (hot water too).
    expect(status([entity("sensor.control_state", "idle"), entity("binary_sensor.flame", "on")])).toBe("burning");
    // Not heating: idle, handed back, or a heat call that says no — the burner known off.
    expect(status([entity("sensor.control_state", "idle"), off])).toBe("off");
    expect(status([heating, entity("binary_sensor.called", "off"), off])).toBe("off");
    expect(status([entity("sensor.control_state", "handed_back"), off])).toBe("off");
    // W31: the burner not seen (its entity gone from the states) is not "not heating".
    expect(status([heating, entity("binary_sensor.called", "on")])).toBe("called_unknown");
    expect(status([entity("sensor.control_state", "fallback")])).toBe("called_unknown");
    expect(status([heating, entity("binary_sensor.called", "off")])).toBe("unknown");
    expect(status([entity("sensor.control_state", "handed_back")])).toBe("unknown");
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

  // W31 (R1, R5): without Control state the detail line must say what the flame icon says — never
  // "The burner is off" where the plugin does not see the burner.
  describe("the status's detail agrees with the flame icon where control is not set up", () => {
    const MONITOR: Installation = {
      ...INSTALLATION,
      entities: { signal_problems: "sensor.problems" },
    };
    const t = (key: string) => localize("en", key);
    const problems = (flameState: string) =>
      entity("sensor.problems", "1", { signals: { flame: flameState } });
    const status = (states: HassEntity[], installation = MONITOR, past = false) =>
      liveView({ ...inputs(states, installation), ...(past ? { past: true } : {}) }).status;

    it.each([
      ["on", "burning", "status.burner_on"],
      ["off", "off", "status.burner_off"],
    ] as [string, string, string][])("flame %s: detail and icon agree (%s)", (state, heat, key) => {
      const s = status([entity("binary_sensor.flame", state)]);
      expect(s).toMatchObject({ code: "monitoring", heat });
      expect(s.detail).toBe(t(key));
    });

    it.each([["unavailable"], ["unknown"], ["ON"], [""], ["true"]])(
      "flame %j: not seen, never worded as off",
      (state) => {
        const s = status([entity("binary_sensor.flame", state)]);
        expect(s.heat).toBe("unknown");
        expect(s.detail).not.toBe(t("status.burner_off"));
        expect(s.detail).not.toBe(t("status.burner_on"));
        expect(s.detail).toBe(t("status.burner_not_seen"));
      },
    );

    it("a flame entity missing from the states is not seen", () => {
      const s = status([]);
      expect(s.heat).toBe("unknown");
      expect(s.detail).toBe(t("status.burner_not_seen"));
    });

    it("flame on while Signal problems says the flame is stale: not seen, now", () => {
      for (const word of ["stale", "unavailable", "weird"]) {
        const s = status([entity("binary_sensor.flame", "on"), problems(word)]);
        expect(s.heat).toBe("unknown");
        expect(s.detail).toBe(t("status.burner_not_seen"));
      }
    });

    it("flame off while Signal problems says stale: not seen, never 'off'", () => {
      const s = status([entity("binary_sensor.flame", "off"), problems("stale")]);
      expect(s.heat).toBe("unknown");
      expect(s.detail).not.toBe(t("status.burner_off"));
    });

    it("flame on with Signal problems ok: on", () => {
      const s = status([entity("binary_sensor.flame", "on"), problems("ok")]);
      expect(s.heat).toBe("burning");
      expect(s.detail).toBe(t("status.burner_on"));
    });

    it("the same stale flame on a past moment: on, Signal problems is not read there", () => {
      const s = status([entity("binary_sensor.flame", "on"), problems("stale")], MONITOR, true);
      expect(s.heat).toBe("burning");
      expect(s.detail).toBe(t("status.burner_on"));
    });

    it("a flame not picked: the icon says not seen and the detail never says on or off", () => {
      const noFlame: Installation = { ...MONITOR, signals: { dhw_active: "binary_sensor.dhw" } };
      const s = status([entity("binary_sensor.dhw", "off")], noFlame);
      expect(s.heat).toBe("unknown");
      expect(s.detail).not.toBe(t("status.burner_off"));
      expect(s.detail).not.toBe(t("status.burner_on"));
    });

    it("the Polish words agree too", () => {
      const pl = (states: HassEntity[]) => liveView(inputs(states, MONITOR, "pl")).status;
      const tp = (key: string) => localize("pl", key);
      const lost = pl([entity("binary_sensor.flame", "unavailable")]);
      expect(lost.detail).toBe(tp("status.burner_not_seen"));
      expect(lost.detail).not.toBe(tp("status.burner_off"));
      expect(pl([entity("binary_sensor.flame", "off")]).detail).toBe(tp("status.burner_off"));
    });
  });

  it("marks an unavailable Control switch", () => {
    const view = liveView(inputs([entity("switch.control", "unavailable")]));
    expect(view.control).toMatchObject({ on: false, available: false });
  });
});

// ----------------------------------------------------------------------- W31.4: the status's flame

describe("the status's flame, from what the boiler does (W31.4, R5)", () => {
  const WITH_SIGNALS: Installation = {
    ...INSTALLATION,
    signals: {
      ...INSTALLATION.signals,
      ch_active: "binary_sensor.ch",
      pump_running: "binary_sensor.pump",
    },
    entities: { ...INSTALLATION.entities, signal_problems: "sensor.problems" },
  };
  const flameOf = (states: HassEntity[], installation = WITH_SIGNALS, past = false) =>
    liveView({ ...inputs(states, installation), ...(past ? { past: true } : {}) }).status.heat;
  const call = (state: string) => entity("binary_sensor.called", state);
  const flame = (state: string) => entity("binary_sensor.flame", state);
  const dhw = (state: string) => entity("binary_sensor.dhw", state);

  it.each([
    ["heating", [flame("on"), dhw("off")], "burning"],
    ["hot water", [flame("on"), dhw("on")], "burning"],
    ["lit, for what is not reported", [flame("on"), dhw("off"), entity("binary_sensor.ch", "off")], "burning"],
    ["hot water, the burner not lit", [flame("off"), dhw("on"), call("on")], "off"],
    ["waiting, called", [flame("off"), dhw("off"), call("on")], "called"],
    ["idle, not called", [flame("off"), dhw("off"), call("off")], "off"],
    ["not seen, called", [flame("unavailable"), call("on")], "called_unknown"],
    ["not seen, not called", [flame("unavailable"), call("off")], "unknown"],
    ["not seen, no call at all", [flame("unavailable")], "unknown"],
  ] as [string, HassEntity[], string][])("%s", (_, states, heat) => {
    expect(flameOf(states)).toBe(heat);
  });

  it("does not make the flame called from the call where hot water is on and the burner is not lit", () => {
    expect(flameOf([flame("off"), dhw("on"), call("on"), entity("sensor.control_state", "heating")])).toBe("off");
  });

  it("reads a flame not picked as not seen: called_unknown with a call, unknown without", () => {
    const noFlame: Installation = { ...WITH_SIGNALS, signals: { dhw_active: "binary_sensor.dhw" } };
    expect(flameOf([call("on"), dhw("off")], noFlame)).toBe("called_unknown");
    expect(flameOf([entity("sensor.control_state", "heating")], noFlame)).toBe("called_unknown");
    expect(flameOf([call("off"), dhw("off")], noFlame)).toBe("unknown");
    expect(flameOf([], noFlame)).toBe("unknown");
    // A flame entity in the states that the installation does not name is not read.
    expect(flameOf([flame("on"), call("off")], noFlame)).toBe("unknown");
  });

  it.each(["unavailable", "unknown", "", "ON", "true", "1", "garbage"])(
    "reads a flame whose state is %j as not seen, never as lit or off",
    (state) => {
      expect(flameOf([flame(state), call("on")])).toBe("called_unknown");
      expect(flameOf([flame(state), call("off")])).toBe("unknown");
    },
  );

  it("reads a flame stale now as not seen: Signal problems calls it stale though its state is on", () => {
    const stale = entity("sensor.problems", "on", { signals: { flame: "stale" } });
    expect(flameOf([flame("on"), dhw("off"), call("on"), stale])).toBe("called_unknown");
    expect(flameOf([flame("on"), dhw("off"), call("off"), stale])).toBe("unknown");
    const unavailable = entity("sensor.problems", "on", { signals: { flame: "unavailable" } });
    expect(flameOf([flame("on"), dhw("off"), unavailable])).toBe("unknown");
  });

  it("reads a flame stale on a past moment as the recorder kept it", () => {
    const stale = entity("sensor.problems", "on", { signals: { flame: "stale" } });
    expect(flameOf([flame("on"), dhw("off"), call("on"), stale], WITH_SIGNALS, true)).toBe("burning");
    expect(flameOf([flame("off"), dhw("off"), call("on"), stale], WITH_SIGNALS, true)).toBe("called");
    expect(flameOf([flame("off"), dhw("off"), call("off"), stale], WITH_SIGNALS, true)).toBe("off");
    // Today's Signal problems, whatever it says, is not believed on a past moment — nor is the
    // recorder's own "unknown" turned into a flame.
    expect(flameOf([flame("unknown"), call("on"), stale], WITH_SIGNALS, true)).toBe("called_unknown");
  });

  it("reads a flame and a pump sharing one entity as not seen", () => {
    const shared: Installation = {
      ...WITH_SIGNALS,
      signals: { ...WITH_SIGNALS.signals, pump_running: "binary_sensor.flame" },
    };
    expect(flameOf([flame("on"), dhw("off"), call("on")], shared)).toBe("called_unknown");
  });

  it("does not let a call alone light the flame: called with the burner off is not burning", () => {
    expect(flameOf([flame("off"), dhw("off"), call("on"), entity("sensor.control_state", "heating")])).toBe("called");
  });

  it("carries the flame's class on to the status in a monitoring-only installation (no control entities)", () => {
    const monitorOnly: Installation = { ...WITH_SIGNALS, entities: {} };
    expect(flameOf([flame("on"), dhw("off")], monitorOnly)).toBe("burning");
    expect(flameOf([flame("off"), dhw("off")], monitorOnly)).toBe("off");
    expect(flameOf([flame("unavailable")], monitorOnly)).toBe("unknown");
  });
});

describe("Control state in the user's words (D1.1 a)", () => {
  const t = (key: string, values?: Record<string, string>) => localize("en", key, values);
  const tPl = (key: string, values?: Record<string, string>) => localize("pl", key, values);

  it("words the two calling states as the command they are", () => {
    expect(controlStateText("heating", "Heating", t)).toBe("Calls the boiler for heat");
    expect(controlStateText("fallback", "Fallback", t)).toBe("Calls the boiler for heat — fallback setpoint");
    // Whatever Home Assistant's own text is, in whatever language.
    expect(controlStateText("heating", "Ogrzewanie", t)).toBe("Calls the boiler for heat");
    expect(controlStateText("heating", "", t)).toBe("Calls the boiler for heat");
  });

  it("keeps Home Assistant's own text for every other state", () => {
    for (const code of ["idle", "not_allowed", "handed_back", "off", "Heating", "HEATING", "heating ", "some_new_code"]) {
      expect(controlStateText(code, `«${code}»`, t), code).toBe(`«${code}»`);
    }
  });

  it("keeps Home Assistant's text for an empty code, and does not crash for an odd one", () => {
    expect(controlStateText("", "Unknown", t)).toBe("Unknown");
    expect(controlStateText("", "", t)).toBe("");
    for (const odd of ["unavailable", "unknown", "constructor", "__proto__", "toString", "0"]) {
      expect(controlStateText(odd, "text", t), odd).toBe("text");
    }
  });

  it("is told in Polish, in plain words, with no raw key", () => {
    for (const code of ["heating", "fallback"]) {
      const text = controlStateText(code, "x", tPl);
      expect(text).not.toBe("x");
      expect(text).not.toContain("status.");
      expect(text).not.toBe(controlStateText(code, "x", t));
    }
  });

  it("gives the status's title through the helper, and a monitoring-only title as before", () => {
    const fallback = HEATING.map((e) => (e.entity_id === "sensor.control_state" ? entity(e.entity_id, "fallback") : e));
    expect(liveView(inputs(fallback)).status.title).toBe("Calls the boiler for heat — fallback setpoint");
    expect(liveView(inputs(HEATING, INSTALLATION, "pl")).status.title).toBe(
      controlStateText("heating", "x", (key, values) => localize("pl", key, values)),
    );
    const unavailable = HEATING.map((e) => (e.entity_id === "sensor.control_state" ? entity(e.entity_id, "unavailable") : e));
    expect(liveView(inputs(unavailable)).status.code).toBe("monitoring");
  });
});
