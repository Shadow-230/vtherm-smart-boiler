import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { localize } from "./localize";
import {
  CONDENSING_BELOW,
  VT_PATH,
  condensingReturn,
  controlStateText,
  heatWords,
  liveView,
  type LiveInputs,
  type StatusView,
} from "./live";
import type { HassEntity, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => followUnit());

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

// ---------------------------------------------------------------------------------- W45

// W45 (docs/en/development/plans/plan-w45-boiler-now-no-call.md, W1): while rooms call and the boiler
// stands, the status line says why — VT's central boiler does not call, it waits its activation
// delay, or the boiler reports a fault —, in the plugin's own texts the page is handed
// (`callReasonText`). Only while the burner is not lit or not seen, only from the Heat call's reason
// (Control state's where the call is read from it), only while Calling for heat is above 0; the cut-off's
// sentence first. On the Overview it opens the detail, and the matching reason of Control state is
// not told twice.
describe("W45: the reason the boiler stands, in the status line", () => {
  const TEXTS = { en: en as unknown, pl: pl as unknown };
  const readerOf = (language: "en" | "pl") => (code: string): string => {
    let node: unknown = TEXTS[language];
    for (const part of ["entity", "binary_sensor", "boiler_called", "state_attributes", "call_reason", "state", code]) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
  const SENTENCES = {
    below_threshold: "Rooms call, VT's central boiler does not",
    activation_delay: "VT's central boiler waits its activation delay",
    boiler_fault: "The boiler reports a fault",
  } as const;
  const NOT_HEATING = "The boiler is not heating";
  /** A reader that gives back what it is asked: the page must not show a code it does not know. */
  const echo = (code: string) => `«${code}»`;
  const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|schematic)\.[a-z_]+|below_threshold|activation_delay|boiler_fault/;

  interface Case {
    flame?: string | null;
    dhw?: string;
    call?: string | null;
    reason?: unknown;
    /** Control state's own `call_reason`, `reasons` and state. */
    control?: string | null;
    controlReason?: unknown;
    reasons?: string[];
    count?: string | null;
    lists?: boolean;
  }

  function states(c: Case): HassEntity[] {
    const out: HassEntity[] = [];
    if (c.flame !== null) out.push(entity("binary_sensor.flame", c.flame ?? "off"));
    out.push(entity("binary_sensor.dhw", c.dhw ?? "off"));
    if (c.call !== null) {
      out.push(entity("binary_sensor.called", c.call ?? "off", c.reason === undefined ? {} : { call_reason: c.reason }));
    }
    if (c.control !== null) {
      out.push(
        entity("sensor.control_state", c.control ?? "idle", {
          ...(c.controlReason === undefined ? {} : { call_reason: c.controlReason }),
          ...(c.reasons ? { reasons: c.reasons } : {}),
        }),
      );
    }
    if (c.count !== null) {
      out.push(
        entity("sensor.calling", c.count ?? "2", c.lists === false ? {} : { calling_zones: ["climate.a"], calling_circuits: ["c1"] }),
      );
    }
    return out;
  }

  const view = (
    c: Case,
    reader: ((code: string) => string) | null = readerOf("en"),
    language = "en",
    installation: Installation = INSTALLATION,
  ) => liveView({ ...inputs(states(c), installation, language), ...(reader ? { callReasonText: reader } : {}) });
  const words = (c: Case, reader: ((code: string) => string) | null = readerOf("en"), language = "en") => {
    const { status } = view(c, reader, language);
    return heatWords(status, (key) => localize(language, key));
  };

  describe("said", () => {
    it.each(Object.entries(SENTENCES))("says %s where the burner is not lit and rooms call", (reason, sentence) => {
      const { status } = view({ reason });
      expect(status.stands).toBe(sentence);
      expect(heatWords(status, (key) => localize("en", key))).toBe(sentence);
      expect(status.heat).toBe("off");
      expect(status.held).toBeUndefined();
    });

    it("says it in Polish, from the plugin's Polish texts, not the English or a key", () => {
      for (const reason of Object.keys(SENTENCES)) {
        const { status } = view({ reason }, readerOf("pl"), "pl");
        expect(status.stands, reason).toBeTruthy();
        expect(status.stands, reason).not.toBe(SENTENCES[reason as keyof typeof SENTENCES]);
        expect(status.stands, reason).toBe(readerOf("pl")(reason));
        expect(status.stands, reason).not.toMatch(NEVER);
      }
    });

    it("says it where the burner is not seen: the flame unavailable, unknown or not picked", () => {
      for (const flame of ["unavailable", "unknown"]) {
        expect(view({ reason: "below_threshold", flame }).status.stands, flame).toBe(SENTENCES.below_threshold);
      }
      const noFlame: Installation = { ...INSTALLATION, signals: { dhw_active: "binary_sensor.dhw" } };
      const { status } = view({ reason: "boiler_fault", flame: null }, null, "en", noFlame);
      expect(status.heat).toBe("unknown");
      expect(view({ reason: "boiler_fault", flame: null }, readerOf("en"), "en", noFlame).status.stands).toBe(SENTENCES.boiler_fault);
    });

    it("says it with hot water on and the burner not lit (row 14)", () => {
      expect(view({ reason: "below_threshold", dhw: "on" }).status.stands).toBe(SENTENCES.below_threshold);
    });

    it("says it with Control state in the place of a Heat call that is not picked, or not usable", () => {
      const noCall: Installation = { ...INSTALLATION, entities: { ...INSTALLATION.entities } };
      delete (noCall.entities as Record<string, string>).boiler_called;
      const fromControl = view({ call: null, control: "idle", controlReason: "activation_delay" }, readerOf("en"), "en", noCall);
      expect(fromControl.status.stands).toBe(SENTENCES.activation_delay);
      for (const call of ["unavailable", "unknown"]) {
        const unusable = view({ call, reason: "boiler_fault", controlReason: "below_threshold" });
        expect(unusable.status.stands, call).toBe(SENTENCES.below_threshold);
      }
    });

    it("takes the Heat call's reason where Control state says another", () => {
      expect(view({ reason: "below_threshold", controlReason: "boiler_fault" }).status.stands).toBe(SENTENCES.below_threshold);
      expect(view({ reason: "no_demand", controlReason: "below_threshold" }).status.stands).toBeUndefined();
    });

    it("leaves the state, the title and the flame as they were", () => {
      const plain = view({ reason: "no_demand" }).status;
      const said = view({ reason: "below_threshold" }).status;
      const apart = { stands: undefined, detail: undefined }; // the reason leads the detail
      expect({ ...said, ...apart }).toEqual({ ...plain, ...apart });
      expect(said.title).toBe("«idle»");
      expect(said.code).toBe("idle");
    });
  });

  describe("not said", () => {
    it("while the burner is lit, for heating or hot water", () => {
      for (const world of [{ flame: "on", dhw: "off" }, { flame: "on", dhw: "on" }]) {
        const c = { reason: "below_threshold", ...world };
        expect(view(c).status.stands, JSON.stringify(world)).toBeUndefined();
        expect(words(c), JSON.stringify(world)).toBe("The burner is lit");
      }
    });

    it("while the boiler is called: the Heat call on", () => {
      const c = { reason: "below_threshold", call: "on" };
      expect(view(c).status.stands).toBeUndefined();
      expect(words(c)).toBe(localize("en", "status.heat_called"));
    });

    it("where the plugin's texts are not loaded, or lack the reason", () => {
      for (const reader of [null, () => "", (code: string) => (code === "below_threshold" ? "" : "x")]) {
        const { status } = view({ reason: "below_threshold" }, reader);
        expect(status.stands).toBeUndefined();
        expect(heatWords(status, (key) => localize("en", key))).toBe(NOT_HEATING);
      }
      expect(words({ reason: "below_threshold", flame: "unavailable" }, null)).toBe(localize("en", "status.heat_unknown"));
    });

    it("where nothing calls: Calling for heat is 0, missing, no number, negative or not known", () => {
      for (const count of ["0", "0.0", null, "unknown", "unavailable", "abc", "", "NaN", "-1", "Infinity"]) {
        for (const reason of Object.keys(SENTENCES)) {
          const c = { reason, count };
          expect(view(c, echo).status.stands, `${count} ${reason}`).toBeUndefined();
          expect(words(c, echo), `${count} ${reason}`).toBe(NOT_HEATING);
        }
      }
    });

    it("where the reason is not one of the three: absent, null, a number, a list, an object or another word", () => {
      for (const reason of [
        undefined, null, 7, 0, true, ["below_threshold"], { r: "below_threshold" }, "", "gremlins", "Below_Threshold",
        "no_demand", "not_controlling", "waiting_data", "constructor", "__proto__", "toString",
      ]) {
        const c = { reason };
        expect(view(c, echo).status.stands, JSON.stringify(reason)).toBeUndefined();
        const said = words(c, echo);
        expect(said, JSON.stringify(reason)).toBe(NOT_HEATING);
        expect(said, JSON.stringify(reason)).not.toMatch(/«/);
      }
    });

    it("tells no raw code, number or key, whatever the reader gives for a word it does not know", () => {
      for (const reason of ["gremlins", 7, null, ["x"]]) {
        const said = words({ reason }, (code) => String(code));
        expect(said).not.toMatch(NEVER);
      }
    });

    it("where Control state's own reason differs from a Heat call that says nothing known", () => {
      expect(view({ reason: "gremlins", controlReason: "below_threshold" }, echo).status.stands).toBeUndefined();
    });

    it("where the plugin does not control: the reason is not_controlling, with Control state off", () => {
      for (const control of ["disabled", "handed_back", "not_allowed"]) {
        const c = { control, reason: "not_controlling" };
        expect(view(c, echo).status.stands, control).toBeUndefined();
      }
    });

    it("without failing on a Heat call or Control state whose attributes are not there", () => {
      const broken = [
        entity("binary_sensor.flame", "off"),
        { ...entity("binary_sensor.called", "off"), attributes: null as never },
        entity("sensor.control_state", "idle"),
        entity("sensor.calling", "2", { calling_zones: "climate.a", calling_circuits: 7 }),
      ];
      const view2 = liveView({ ...inputs(broken), callReasonText: echo });
      expect(view2.status.stands).toBeUndefined();
      expect(heatWords(view2.status, (key) => localize("en", key))).toBe(NOT_HEATING);
    });

  });

  describe("with the outdoor cut-off", () => {
    const HOLDING = {
      outdoor_cutoff: "holding", outdoor_cutoff_since: "2026-12-18T08:00:00+00:00", outdoor_cutoff_threshold: 20,
      outdoor_cutoff_band: 1, curve_outdoor_now: 25.3, outdoor_source: "sensor",
    };

    it("tells the cut-off's sentence first, no stands: the reason outdoor_cutoff is the cut-off's own", () => {
      const all = states({ reason: "outdoor_cutoff", controlReason: "outdoor_cutoff" }).map((e) =>
        e.entity_id === "sensor.control_state" ? entity(e.entity_id, "idle", { ...e.attributes, ...HOLDING }) : e,
      );
      const { status } = liveView({ ...inputs(all), callReasonText: readerOf("en") });
      expect(status.held).toMatch(/held off above/i);
      expect(status.stands).toBeUndefined();
      expect(heatWords(status, (key) => localize("en", key))).toBe(status.held);
    });

    it("says the reason where the Heat call's reason is not the cut-off's, whatever Control state says of the cut-off", () => {
      const all = states({ reason: "below_threshold" }).map((e) =>
        e.entity_id === "sensor.control_state" ? entity(e.entity_id, "idle", { ...e.attributes, ...HOLDING }) : e,
      );
      const { status } = liveView({ ...inputs(all), callReasonText: readerOf("en") });
      // The Heat call's reason is not the cut-off's: the cut-off is not held, the reason is said.
      expect(status.held).toBeUndefined();
      expect(status.stands).toBe(SENTENCES.below_threshold);
    });
  });

  describe("the Overview's detail", () => {
    const reasonText = (code: string) => `«${code}»`;
    const detail = (c: Case) => liveView({ ...inputs(states(c)), reasonText, callReasonText: readerOf("en") }).status.detail;
    const count = (text: string, part: string) => text.split(part).length - 1;

    it("opens with the sentence and tells Control state's other reasons, the matching one not twice", () => {
      const below = detail({ reason: "below_threshold", reasons: ["no_demand", "curve"] });
      expect(below.startsWith(SENTENCES.below_threshold)).toBe(true);
      expect(count(below, SENTENCES.below_threshold)).toBe(1);
      expect(below).toContain("«curve»");
      expect(below).not.toContain("«no_demand»");

      const delay = detail({ reason: "activation_delay", reasons: ["activation_delay", "demand"] });
      expect(delay.startsWith(SENTENCES.activation_delay)).toBe(true);
      expect(delay).toContain("«demand»");
      expect(delay).not.toContain("«activation_delay»");

      const fault = detail({ reason: "boiler_fault", reasons: ["boiler_fault", "demand"] });
      expect(fault.startsWith(SENTENCES.boiler_fault)).toBe(true);
      expect(fault).toContain("«demand»");
      expect(fault).not.toContain("«boiler_fault»");
    });

    it("is the sentence alone where it was Control state's only reason", () => {
      expect(detail({ reason: "activation_delay", reasons: ["activation_delay"] })).toBe(SENTENCES.activation_delay);
    });

    it("keeps a reason that only looks alike: another code than the Heat call's", () => {
      const text = detail({ reason: "below_threshold", reasons: ["activation_delay", "boiler_fault", "no_demand"] });
      expect(text).toContain("«activation_delay»");
      expect(text).toContain("«boiler_fault»");
      expect(text).not.toContain("«no_demand»");
    });

    it("tells every reason as before where the sentence is not said", () => {
      expect(detail({ reason: "below_threshold", flame: "on", reasons: ["no_demand", "curve"] })).toBe("«no_demand», «curve»");
      expect(detail({ reason: "no_demand", reasons: ["no_demand", "curve"] })).toBe("«no_demand», «curve»");
      expect(detail({ reason: "below_threshold", count: "0", reasons: ["no_demand", "curve"] })).toBe("«no_demand», «curve»");
    });

    it("tells what blocks control, not the sentence, while control may not run", () => {
      const all = states({ reason: "not_controlling", control: "not_allowed" }).map((e) =>
        e.entity_id === "sensor.control_state" ? entity(e.entity_id, "not_allowed", { blockers: ["no_flame"] }) : e,
      );
      const { status } = liveView({ ...inputs(all), blockerText: (code) => `«${code}»`, callReasonText: readerOf("en") });
      expect(status.detail).toBe("«no_flame»");
      expect(status.stands).toBeUndefined();
    });
  });
});

// ---------------------------------------------------------------------------------- W46

// W46 (docs/en/development/plans/plan-w46-vt-off-hold-reason.md): while VT's "off" is held, Control
// state's reasons say `vt_off_held` where they said `demand`. The page's code does not change: the
// reason goes through the same reader of the plugin's own texts as every other, so the Overview's
// detail tells it in the user's language — never `demand`'s words, never the raw code.
describe("W46: the hold of VT's off in the status's detail", () => {
  const TEXTS = { en: en as unknown, pl: pl as unknown };
  /** The plugin's text of a Control state reason, as the page's reader gets it from the translations. */
  const reasonOf = (language: "en" | "pl") => (code: string): string => {
    let node: unknown = TEXTS[language];
    for (const part of ["entity", "sensor", "control_state", "state_attributes", "reasons", "state", code]) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
  const RAW = /vt_off_held|undefined|NaN|\[object|Infinity|null/;

  /** The hold: heating, the burner lit, no room calling, the Heat call on. */
  function hold(controlAttributes: Record<string, unknown>, count = "0"): HassEntity[] {
    return [
      entity("sensor.control_state", "heating", controlAttributes),
      entity("switch.control", "on"),
      entity("binary_sensor.flame", "on"),
      entity("binary_sensor.dhw", "off"),
      entity("binary_sensor.called", "on", { call_reason: "demand" }),
      entity("sensor.calling", count, { calling_zones: [], calling_circuits: [] }),
    ];
  }
  const detailOf = (
    states: HassEntity[],
    reader: ((code: string) => string) | null = reasonOf("en"),
    language = "en",
  ) => liveView({ ...inputs(states, INSTALLATION, language), ...(reader ? { reasonText: reader } : {}) }).status.detail;
  const HELD = ["outdoor_sensor", "vt_off_held"];

  it("has the plugin's text for the reason, in both languages, other than demand's", () => {
    for (const language of ["en", "pl"] as const) {
      const text = reasonOf(language)("vt_off_held");
      expect(text, language).toBeTruthy();
      expect(text, language).not.toMatch(RAW);
      expect(text, language).not.toBe(reasonOf(language)("demand"));
    }
    expect(reasonOf("pl")("vt_off_held")).not.toBe(reasonOf("en")("vt_off_held"));
    expect(reasonOf("en")("vt_off_held")).toBe(
      'VT\'s central boiler stopped asking for heat: heating goes on for the hold of its "off"',
    );
  });

  it.each(["en", "pl"] as const)("tells the hold in the user's words, not demand's (%s)", (language) => {
    const detail = detailOf(hold({ reasons: HELD }), reasonOf(language), language);
    const held = reasonOf(language)("vt_off_held");
    expect(detail).toBe(`${reasonOf(language)("outdoor_sensor")}, ${held}`);
    expect(detail).toContain(held);
    expect(detail).not.toContain(reasonOf(language)("demand"));
    expect(detail).not.toMatch(RAW);
  });

  it("tells the hold with no room calling and the burner lit as it does elsewhere: no sentence of the stands", () => {
    const { status } = liveView({
      ...inputs(hold({ reasons: HELD }), INSTALLATION, "en"),
      reasonText: reasonOf("en"),
      callReasonText: () => "",
    });
    expect(status.stands).toBeUndefined();
    expect(status.detail).toContain(reasonOf("en")("vt_off_held"));
  });

  it("tells demand's own text where VT calls, not the hold's", () => {
    const detail = detailOf(hold({ reasons: ["outdoor_sensor", "demand"] }, "2"));
    expect(detail).toContain(reasonOf("en")("demand"));
    expect(detail).not.toContain(reasonOf("en")("vt_off_held"));
  });

  it("falls back to the plugin's written text where the page has none for the code", () => {
    // A reader with no text for the new code (an older translation): the written text of Control state.
    const without = (code: string) => (code === "vt_off_held" ? "" : reasonOf("en")(code));
    const written = "Written by the plugin in Home Assistant's language";
    expect(detailOf(hold({ reasons: HELD, reasons_text: written }), without)).toBe(written);
    // No written text either: nothing, never a raw code.
    expect(detailOf(hold({ reasons: HELD }), without)).toBe("");
  });

  it("falls back as a whole where one of several codes has no text, never half told", () => {
    const written = "Written text";
    const detail = detailOf(hold({ reasons: [...HELD, "a_code_of_a_newer_plugin"], reasons_text: written }));
    expect(detail).toBe(written);
    expect(detailOf(hold({ reasons: [...HELD, "a_code_of_a_newer_plugin"] }))).toBe("");
  });

  it("tells nothing, and no raw code, where the page is given no reader", () => {
    const detail = detailOf(hold({ reasons: HELD }), null);
    expect(detail).not.toMatch(RAW);
    expect(detailOf(hold({ reasons: HELD, reasons_text: "written" }), null)).toBe("written");
  });

  it.each([
    ["missing", undefined],
    ["null", null],
    ["a number", 3],
    ["the code alone, not a list", "vt_off_held"],
    ["an object", { vt_off_held: true }],
    ["an empty list", []],
    ["a list of non-strings", [1, null, {}, true]],
    ["a list with the code twice", ["vt_off_held", "vt_off_held"]],
  ])("does not crash or show a raw code where the reasons are %s", (_name, reasons) => {
    const attributes = reasons === undefined ? {} : { reasons };
    const detail = detailOf(hold(attributes));
    expect(typeof detail).toBe("string");
    expect(detail).not.toMatch(/vt_off_held|undefined|NaN|\[object/);
    if (Array.isArray(reasons) && reasons.length === 2 && reasons[0] === "vt_off_held") {
      // told twice rather than lost: each by its own text
      expect(detail).toBe(`${reasonOf("en")("vt_off_held")}, ${reasonOf("en")("vt_off_held")}`);
    }
  });

  it("does not take the hold's reason for the activation delay's, nor the other way", () => {
    const delay = detailOf(hold({ reasons: ["outdoor_sensor", "activation_delay_held"] }));
    expect(delay).toContain(reasonOf("en")("activation_delay_held"));
    expect(delay).not.toContain(reasonOf("en")("vt_off_held"));
    const held = detailOf(hold({ reasons: HELD }));
    expect(held).not.toContain(reasonOf("en")("activation_delay_held"));
  });

  it("is not told where control may not run: the blockers come first, as before", () => {
    const states = hold({ reasons: HELD, blockers: ["no_flame"] }).map((e) =>
      e.entity_id === "sensor.control_state" ? entity(e.entity_id, "not_allowed", e.attributes) : e,
    );
    const detail = liveView({
      ...inputs(states),
      reasonText: reasonOf("en"),
      blockerText: (code) => `«${code}»`,
    }).status.detail;
    expect(detail).toBe("«no_flame»");
  });
});

// W32 (research/2026-12-24-w32-second-alone-spec.md): the circuit the boiler mixes itself heats alone
// — Control state `heating`, nobody's water sets the boiler's (`water_basis` nobody), the heating
// command off (`heating_on` exactly false), `second_circuit` in its phase waiting or heating. Then the
// status says so, and the "Water — setpoint" tile shows the circuit's own setpoint. Anything wrong,
// missing or contradictory: the page as before.
describe("the second circuit alone", () => {
  const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };
  const NOBODY_EN = "No call sets the boiler's water now; it waits.";
  const NOBODY_PL = "Teraz żadne wołanie nie ustala wody z kotła; woda czeka.";
  const ALONE_EN =
    "The boiler heats only the circuit it mixes itself: Floor, setpoint 32.0 °C. The other circuits get no heat now.";
  const ALONE_PL =
    "Kocioł grzeje tylko obieg, który sam miesza: Floor, zadana 32,0 °C. Pozostałe obiegi teraz nie dostają ciepła.";
  const NO_VALUE_EN =
    "The boiler heats only the circuit it mixes itself: Floor. The other circuits get no heat now.";
  const NO_VALUE_PL =
    "Kocioł grzeje tylko obieg, który sam miesza: Floor. Pozostałe obiegi teraz nie dostają ciepła.";
  const WAITING_EN =
    "Only the circuit the boiler mixes itself is to heat: Floor. Its device has not taken the setpoint yet.";
  const WAITING_PL =
    "Grzać ma tylko obieg, który kocioł sam miesza: Floor. Jego urządzenie nie przyjęło jeszcze zadanej.";
  const DETAIL_EN = "for Floor, which the boiler mixes";
  const DETAIL_PL = "dla obiegu Floor, który miesza kocioł";
  const ANY_ALONE = /mixes itself|is to heat|sam miesza|kocioł sam|which the boiler mixes|miesza kocioł/;

  const NOBODY = {
    heating_on: false,
    water_basis: "nobody",
    water_groups: [],
    water_rooms: [],
    water_unknown_rooms: [],
  };
  const SECOND = { circuit: "c2", phase: "heating", target: 32, read_back: 32, fault: null };
  const ALONE = { ...NOBODY, second_circuit: SECOND };

  interface Setting {
    state?: string;
    language?: string;
    installation?: Installation;
    past?: boolean;
  }

  /** The live view with Control state `attributes` in `state`; everything else as `HEATING`. */
  function view(attributes: Record<string, unknown>, setting: Setting = {}) {
    const states = HEATING.map((e) =>
      e.entity_id === "sensor.control_state" ? entity(e.entity_id, setting.state ?? "heating", attributes) : e,
    );
    const base = inputs(states, setting.installation ?? INSTALLATION, setting.language ?? "en");
    return liveView(setting.past === true ? { ...base, past: true } : base);
  }
  const tile = (shown: ReturnType<typeof view>) => shown.tiles.find((t) => t.key === "water");
  const without = (attributes: Record<string, unknown>, ...keys: string[]) =>
    Object.fromEntries(Object.entries(attributes).filter(([key]) => !keys.includes(key)));

  /** The page as before: the same as without `second_circuit`, and nothing of the sentence. */
  function asBefore(attributes: Record<string, unknown>, setting: Setting = {}, label = "") {
    const found = view(attributes, setting);
    const before = view(without(attributes, "second_circuit"), setting);
    expect(found.status, label).toEqual(before.status);
    expect(found.tiles, label).toEqual(before.tiles);
    expect(found.status.water ?? "", label).not.toMatch(ANY_ALONE);
    expect(tile(found)?.detail ?? "", label).not.toMatch(ANY_ALONE);
  }

  it("tells the status and the tile what the circuit does alone, in English", () => {
    const found = view(ALONE);
    expect(found.status.water).toBe(ALONE_EN);
    expect(found.status.water).not.toBe(NOBODY_EN);
    // The tile gives the circuit's own setpoint, not the first circuit's waiting water (41).
    expect(tile(found)).toMatchObject({ key: "water", value: "32.0 °C", detail: DETAIL_EN });
    // The rest of the status is as it was.
    expect(found.status).toMatchObject({ title: "Calls the boiler for heat", code: "heating" });
  });

  it("tells it in Polish, with the decimal comma", () => {
    const found = view(ALONE, { language: "pl" });
    expect(found.status.water).toBe(ALONE_PL);
    expect(tile(found)).toMatchObject({ value: "32,0 °C", detail: DETAIL_PL });
  });

  it("tells that the circuit's device has not taken the setpoint yet while its phase is waiting", () => {
    const waiting = { ...ALONE, second_circuit: { ...SECOND, phase: "waiting", read_back: null } };
    const found = view(waiting);
    expect(found.status.water).toBe(WAITING_EN);
    expect(tile(found)).toMatchObject({ value: "32.0 °C", detail: DETAIL_EN });
    const polish = view(waiting, { language: "pl" });
    expect(polish.status.water).toBe(WAITING_PL);
    expect(tile(polish)).toMatchObject({ value: "32,0 °C", detail: DETAIL_PL });
  });

  it("leaves the setpoint out of the sentence, and shows no value on the tile, where no target is known", () => {
    for (const target of [null, undefined, "warm", NaN, 300, -90, [32], { value: 32 }]) {
      const found = view({ ...ALONE, second_circuit: { ...SECOND, target } });
      expect(found.status.water, String(target)).toBe(NO_VALUE_EN);
      expect(found.status.water, String(target)).not.toMatch(/undefined|NaN|null|\{\w+\}/);
      expect(tile(found), String(target)).toMatchObject({ value: "—", detail: DETAIL_EN });
      expect(view({ ...ALONE, second_circuit: { ...SECOND, target } }, { language: "pl" }).status.water).toBe(
        NO_VALUE_PL,
      );
    }
    const noKey = view({ ...ALONE, second_circuit: without(SECOND, "target") });
    expect(noKey.status.water).toBe(NO_VALUE_EN);
    expect(tile(noKey)).toMatchObject({ value: "—", detail: DETAIL_EN });
  });

  it("names the circuit as the page does: its name, 'Circuit N' for a number, its id where none is known", () => {
    const named = (id: string, name: string): Installation => ({
      ...INSTALLATION,
      circuits: [{ ...INSTALLATION.circuits[1], id, name }],
    });
    const second = (circuit: string) => ({ ...ALONE, second_circuit: { ...SECOND, circuit } });
    expect(view(second("c2"), { installation: named("c2", "Bath floor") }).status.water).toContain(
      "mixes itself: Bath floor, setpoint",
    );
    // A circuit its user gave no name is its number in the settings.
    const numbered = view(second("c2"), { installation: named("c2", "2") });
    expect(numbered.status.water).toContain("mixes itself: Circuit 2, setpoint");
    expect(tile(numbered)?.detail).toBe("for Circuit 2, which the boiler mixes");
    // A circuit the installation does not list: its id, never "undefined".
    const unknown = view(second("ghost"));
    expect(unknown.status.water).toContain("mixes itself: ghost, setpoint 32.0 °C");
    expect(tile(unknown)?.detail).toBe("for ghost, which the boiler mixes");
    expect(unknown.status.water).not.toMatch(/undefined|null|\{\w+\}/);
  });

  it("tells the temperature in Home Assistant's unit when it runs in °F", () => {
    followUnit(FAHRENHEIT);
    // Control state's attributes are in Home Assistant's unit: 95 °F is 35 °C.
    const found = view({ ...ALONE, second_circuit: { ...SECOND, target: 95, read_back: 95 } });
    expect(found.status.water).toBe(
      "The boiler heats only the circuit it mixes itself: Floor, setpoint 95.0 °F. The other circuits get no heat now.",
    );
    expect(tile(found)).toMatchObject({ value: "95.0 °F", detail: DETAIL_EN });
    expect(found.status.water).not.toContain("°C");
  });

  it("still tells the rooms VT gives nothing for, after the sentence", () => {
    const silent = { ...ALONE, water_unknown_rooms: ["climate.a"] };
    expect(view(silent).status.water).toBe(`${ALONE_EN} VT gives no data for: climate.a.`);
    expect(view(silent, { language: "pl" }).status.water).toBe(`${ALONE_PL} VT nie podaje danych dla: climate.a.`);
    const waiting = { ...silent, second_circuit: { ...SECOND, phase: "waiting" } };
    expect(view(waiting).status.water).toBe(`${WAITING_EN} VT gives no data for: climate.a.`);
  });

  it("changes the tile and the sentence only: the other tiles stay as they are", () => {
    const alone = view(ALONE).tiles.filter((t) => t.key !== "water");
    const before = view(without(ALONE, "second_circuit")).tiles.filter((t) => t.key !== "water");
    expect(alone).toEqual(before);
  });

  // ---- negative: each leaves the page as before ----

  it("keeps the old words for nobody's call where the heating command is not exactly off", () => {
    for (const heating_on of [true, null, undefined, "false", "off", 0, [false]]) {
      const attributes = { ...ALONE, heating_on };
      asBefore(attributes, {}, String(heating_on));
      expect(view(attributes).status.water, String(heating_on)).toBe(NOBODY_EN);
      expect(tile(view(attributes)), String(heating_on)).toMatchObject({ value: "41.0 °C", detail: "confirmed by the boiler" });
    }
    const missing = without(ALONE, "heating_on");
    asBefore(missing);
    expect(view(missing).status.water).toBe(NOBODY_EN);
    expect(view(missing, { language: "pl" }).status.water).toBe(NOBODY_PL);
  });

  it("keeps the old words where the circuit does nothing for the boiler now", () => {
    for (const phase of ["idle", "given_back", "not_held", "out_of_reach", "giving_back", "dancing", "", 7, null]) {
      const attributes = { ...ALONE, second_circuit: { ...SECOND, phase } };
      asBefore(attributes, {}, String(phase));
      expect(view(attributes).status.water, String(phase)).toBe(NOBODY_EN);
    }
    const noPhase = { ...ALONE, second_circuit: without(SECOND, "phase") };
    asBefore(noPhase);
    expect(view(noPhase).status.water).toBe(NOBODY_EN);
  });

  it("keeps its words where a call does set the boiler's water, or the plugin does not say whose", () => {
    const calling = { ...ALONE, water_basis: "calling", water_groups: ["main"], water_rooms: ["climate.a"] };
    const held = { ...ALONE, water_basis: "held", water_groups: ["main"], water_rooms: ["climate.a"] };
    for (const [label, attributes] of [
      ["calling", calling],
      ["held", held],
      ["basis missing", without(ALONE, "water_basis")],
      ["basis unknown", { ...ALONE, water_basis: "dancing" }],
      ["basis of the wrong type", { ...ALONE, water_basis: 1 }],
      ["nobody, yet a group", { ...ALONE, water_groups: ["main"] }],
      ["nobody, yet a room", { ...ALONE, water_rooms: ["climate.a"] }],
      ["groups missing", without(ALONE, "water_groups")],
      ["rooms missing", without(ALONE, "water_rooms")],
      ["unknown rooms missing", without(ALONE, "water_unknown_rooms")],
      ["groups not a list", { ...ALONE, water_groups: "main" }],
    ] as const) {
      asBefore(attributes, {}, label);
    }
    expect(view(calling).status.water).toContain("Boiler water set by: main curve");
    expect(view(held).status.water).toContain("held after the last call");
  });

  it("keeps the old words where the second circuit is missing, no list, or names no circuit", () => {
    const item = SECOND;
    for (const [label, second] of [
      ["absent", undefined],
      ["null", null],
      ["a list of one", [item]],
      ["an empty list", []],
      ["a string", "c2"],
      ["a number", 7],
      ["true", true],
      ["an empty object", {}],
      ["no circuit", without(item, "circuit")],
      ["an empty circuit", { ...item, circuit: "" }],
      ["a circuit of the wrong type", { ...item, circuit: 7 }],
      ["a circuit that is a list", { ...item, circuit: ["c2"] }],
    ] as const) {
      const attributes = second === undefined ? without(ALONE, "second_circuit") : { ...ALONE, second_circuit: second };
      asBefore(attributes, {}, label);
      expect(view(attributes).status.water, label).toBe(NOBODY_EN);
      expect(tile(view(attributes)), label).toMatchObject({ value: "41.0 °C" });
    }
  });

  it("keeps the old words for a past moment, which the recorder does not hold these for", () => {
    asBefore(ALONE, { past: true });
    const found = view(ALONE, { past: true });
    expect(found.status.water ?? "").not.toMatch(ANY_ALONE);
    expect(tile(found)?.detail ?? "").not.toMatch(ANY_ALONE);
  });

  it("keeps the old words where Control state itself is not heating", () => {
    for (const state of ["idle", "unavailable", "unknown", "not_allowed", "handed_back", "fallback", "disabled", ""]) {
      asBefore(ALONE, { state }, state);
      const found = view(ALONE, { state });
      expect(found.status.water ?? "", state).not.toMatch(ANY_ALONE);
      expect(tile(found)?.detail ?? "", state).not.toMatch(ANY_ALONE);
    }
    // Where it is idle the old sentence still tells nobody's call, as before.
    expect(view(ALONE, { state: "idle" }).status.water).toBe(NOBODY_EN);
  });

  it("never throws or shows a raw key for any mix of the wrong values", () => {
    const wrong = [undefined, null, "x", 7, NaN, true, [], {}, [1], { a: 1 }];
    for (const second_circuit of wrong) {
      for (const heating_on of [false, ...wrong]) {
        for (const water_basis of ["nobody", ...wrong]) {
          const attributes = { ...ALONE, second_circuit, heating_on, water_basis };
          const found = view(attributes);
          expect(found.status.water ?? "").not.toMatch(/undefined|NaN|\{\w+\}|water_source\.|tiles\./);
          expect(tile(found)?.detail ?? "").not.toMatch(/undefined|NaN|\{\w+\}|water_source\.|tiles\./);
        }
      }
    }
  });
});

// The water's sentence names the rooms of the group whose water the boiler gives, not all rooms
// that call (the contract of 2027-01-01, "Texts": `water_source.calling`).
describe("the water's sentence while rooms on that water call", () => {
  const attributes = { water_basis: "calling", water_groups: ["main"], water_rooms: ["climate.a"], water_unknown_rooms: [] };
  const water = (language: string) =>
    liveView(
      inputs(
        HEATING.map((e) => (e.entity_id === "sensor.control_state" ? entity(e.entity_id, "heating", attributes) : e)),
        INSTALLATION,
        language,
      ),
    ).status.water ?? "";

  it("says the rooms call on this water, in English and Polish", () => {
    expect(water("en")).toMatch(/^Boiler water set by: main curve\. Calling now on this water: \S+\./);
    expect(water("en")).not.toContain("Calling now: ");
    expect(water("pl")).toMatch(/^Woda z kotła według: .+\. Na tej wodzie wołają teraz: .+\./);
    expect(water("pl")).not.toContain("Wołające teraz");
  });
});

// ---------------------------------------------------------------------------------- Zone Boiler Demand

// The contract of 2027-01-01 ("The page", live.ts): where the boiler stands for `below_threshold`,
// now, and Zone Boiler Demand decides and says no heat, the status line says so in the page's own
// text (`status.stands_zone_boiler_demand`) instead of "VT's central boiler does not". Every other
// case keeps the plugin's own text: Zone Boiler Demand says heat, does not decide now, cannot be
// read, is not there, a past moment, another reason. Display only: nothing else of the status moves.
describe("the reason the boiler stands, beside Zone Boiler Demand", () => {
  const DOMAIN = "vtherm_zone_boiler_demand";
  const ZBD = "binary_sensor.demand_heat_call";
  const WITH_ZBD = { ...INSTALLATION, zone_boiler_demand: { domain: DOMAIN, heat_call: ZBD } } as unknown as Installation;
  const PLUGIN_TEXTS = { en: en as unknown, pl: pl as unknown };
  const readerOf = (language: "en" | "pl") => (code: string): string => {
    let node: unknown = PLUGIN_TEXTS[language];
    for (const part of ["entity", "binary_sensor", "boiler_called", "state_attributes", "call_reason", "state", code]) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
  const OWN = {
    below_threshold: "Rooms call, VT's central boiler does not",
    activation_delay: "VT's central boiler waits its activation delay",
    boiler_fault: "The boiler reports a fault",
  } as const;
  const ZBD_SENTENCE = "Rooms call, Zone Boiler Demand does not ask for heat yet";
  const ZBD_SENTENCE_PL = "Pokoje wołają, Zone Boiler Demand jeszcze nie każe grzać";
  const NOT_HEATING = "The boiler is not heating";

  /** The Heat call off with a reason, two rooms calling, the burner not lit. */
  function states(reason: string, extra: { flame?: string; call?: string; count?: string } = {}): HassEntity[] {
    return [
      entity("binary_sensor.flame", extra.flame ?? "off"),
      entity("binary_sensor.dhw", "off"),
      entity("binary_sensor.called", extra.call ?? "off", { call_reason: reason }),
      entity("sensor.control_state", "idle", { reasons: ["no_demand", "curve"] }),
      entity("sensor.calling", extra.count ?? "2", { calling_zones: ["climate.a"], calling_circuits: ["c1"] }),
    ];
  }
  const NO_HEAT = { control: "active", answer: "idle", reason: "below_limit", asked_w: 200, vt_power_threshold: 400 };

  function view(
    reason: string,
    zbd: HassEntity | null,
    setting: { installation?: Installation; language?: "en" | "pl"; past?: boolean; extra?: Parameters<typeof states>[1] } = {},
  ) {
    const language = setting.language ?? "en";
    const all = [...states(reason, setting.extra), ...(zbd ? [zbd] : [])];
    const base = {
      ...inputs(all, setting.installation ?? WITH_ZBD, language),
      callReasonText: readerOf(language),
      reasonText: (code: string) => `«${code}»`,
    };
    return liveView(setting.past === true ? { ...base, past: true } : base);
  }
  const said = (status: StatusView, language = "en") => heatWords(status, (key) => localize(language, key));

  describe("told as Zone Boiler Demand's", () => {
    it("says it where Zone Boiler Demand decides and says no heat, and the rooms call and the burner is not lit", () => {
      const { status } = view("below_threshold", entity(ZBD, "off", NO_HEAT));
      expect(status.stands).toBe(ZBD_SENTENCE);
      expect(said(status)).toBe(ZBD_SENTENCE);
      expect(status.stands).toBe(localize("en", "status.stands_zone_boiler_demand"));
      expect(status.heat).toBe("off");
      expect(status.held).toBeUndefined();
    });

    it("leads the Overview's detail with it, and keeps Control state's other reasons", () => {
      const { status } = view("below_threshold", entity(ZBD, "off", NO_HEAT));
      expect(status.detail.startsWith(ZBD_SENTENCE)).toBe(true);
      expect(status.detail).toContain("«curve»");
      expect(status.detail).not.toContain(OWN.below_threshold);
    });

    it("says it in Polish, in the page's own Polish text", () => {
      const { status } = view("below_threshold", entity(ZBD, "off", NO_HEAT), { language: "pl" });
      expect(status.stands).toBe(ZBD_SENTENCE_PL);
      expect(status.stands).toBe(localize("pl", "status.stands_zone_boiler_demand"));
      expect(said(status, "pl")).toBe(ZBD_SENTENCE_PL);
    });

    it("says it where the burner is not seen: the flame unavailable or unknown", () => {
      for (const flame of ["unavailable", "unknown"]) {
        expect(view("below_threshold", entity(ZBD, "off", NO_HEAT), { extra: { flame } }).status.stands, flame).toBe(ZBD_SENTENCE);
      }
    });

    it("changes nothing else of the status: the state, the title, the code, the flame", () => {
      const own = view("below_threshold", entity(ZBD, "on", { ...NO_HEAT, answer: "heat" })).status;
      const told = view("below_threshold", entity(ZBD, "off", NO_HEAT)).status;
      const apart = { stands: undefined, detail: undefined };
      expect({ ...told, ...apart }).toEqual({ ...own, ...apart });
    });
  });

  describe("told as the plugin's own text, as before", () => {
    it("where Zone Boiler Demand says heat", () => {
      const { status } = view("below_threshold", entity(ZBD, "on", { ...NO_HEAT, answer: "heat" }));
      expect(status.stands).toBe(OWN.below_threshold);
      expect(said(status)).toBe(OWN.below_threshold);
    });

    it.each([
      ["waiting", "off"], ["waiting", "on"], ["unsupported", "off"], ["taken", "off"], ["taken", "unknown"],
      ["not_configured", "off"], ["active", "unknown"],
    ])("where it does not decide now: control %s, state %s", (control, state) => {
      const { status } = view("below_threshold", entity(ZBD, state, { ...NO_HEAT, control }));
      expect(status.stands, `${control} ${state}`).toBe(OWN.below_threshold);
      expect(status.detail.startsWith(OWN.below_threshold)).toBe(true);
    });

    it.each([
      ["an unavailable state", entity(ZBD, "unavailable", NO_HEAT)],
      ["a state it does not know", entity(ZBD, "maybe", NO_HEAT)],
      ["control that is none of the five", entity(ZBD, "off", { ...NO_HEAT, control: "gremlins" })],
      ["control that is missing", entity(ZBD, "off", { ...NO_HEAT, control: undefined })],
      ["an answer that contradicts the state", entity(ZBD, "off", { ...NO_HEAT, answer: "heat" })],
      ["an answer of defer with a state off", entity(ZBD, "off", { ...NO_HEAT, answer: "defer" })],
      ["attributes that are missing", { ...entity(ZBD, "off"), attributes: null } as unknown as HassEntity],
      ["no entity at all", null],
    ])("where its answer cannot be read: %s", (_name, zbd) => {
      expect(view("below_threshold", zbd).status.stands).toBe(OWN.below_threshold);
    });

    it("where the plugin names no Zone Boiler Demand, or names it wrongly, whatever an entity of that id says", () => {
      const off = entity(ZBD, "off", NO_HEAT);
      for (const field of [
        undefined, null, {}, "x", [DOMAIN], { heat_call: ZBD }, { domain: "", heat_call: ZBD }, { domain: 7, heat_call: ZBD },
        { domain: DOMAIN, heat_call: null }, { domain: DOMAIN, heat_call: 7 },
      ]) {
        const installation = { ...INSTALLATION, zone_boiler_demand: field } as unknown as Installation;
        expect(view("below_threshold", off, { installation }).status.stands, JSON.stringify(field)).toBe(OWN.below_threshold);
      }
      expect(view("below_threshold", off, { installation: INSTALLATION }).status.stands).toBe(OWN.below_threshold);
    });

    it("for a past moment, whatever Zone Boiler Demand's entity says there", () => {
      const off = entity(ZBD, "off", NO_HEAT);
      const past = view("below_threshold", off, { past: true }).status;
      const without = view("below_threshold", off, { past: true, installation: INSTALLATION }).status;
      expect(past.stands).toBe(without.stands);
      expect(past.detail).toBe(without.detail);
      expect(past.stands).not.toBe(ZBD_SENTENCE);
      expect(said(past)).not.toContain("Zone Boiler Demand");
    });

    it("for another reason: the activation delay, or the boiler's fault", () => {
      for (const reason of ["activation_delay", "boiler_fault"] as const) {
        const { status } = view(reason, entity(ZBD, "off", NO_HEAT));
        expect(status.stands, reason).toBe(OWN[reason]);
        expect(said(status), reason).not.toContain("Zone Boiler Demand");
      }
    });

    it("where the Heat call's reason is none the page tells, Zone Boiler Demand adds nothing", () => {
      for (const reason of ["no_demand", "gremlins", "not_controlling"]) {
        const { status } = view(reason, entity(ZBD, "off", NO_HEAT));
        expect(status.stands, reason).toBeUndefined();
        expect(said(status), reason).toBe(NOT_HEATING);
      }
    });

    it("where the boiler does not stand: the burner lit, the boiler called, or no room calling", () => {
      const off = entity(ZBD, "off", NO_HEAT);
      for (const extra of [{ flame: "on" }, { call: "on" }, { count: "0" }, { count: "unknown" }, { count: "-1" }]) {
        const { status } = view("below_threshold", off, { extra });
        expect(status.stands, JSON.stringify(extra)).toBeUndefined();
        expect(said(status), JSON.stringify(extra)).not.toContain("Zone Boiler Demand");
      }
    });

    it("in Polish too, where it does not decide", () => {
      const { status } = view("below_threshold", entity(ZBD, "unknown", NO_HEAT), { language: "pl" });
      expect(status.stands).toBe(readerOf("pl")("below_threshold"));
      expect(status.stands).not.toBe(ZBD_SENTENCE_PL);
    });
  });

  describe("without failing on a wrong Zone Boiler Demand", () => {
    it("never throws or shows a raw key, and tells its own sentence only where it is readable, active and says no heat", () => {
      const wrong = [undefined, null, "x", 7, NaN, true, [], {}, [1], { a: 1 }, "idle", "heat", "defer", "active", "taken"];
      for (const state of ["on", "off", "unknown", "unavailable", ""]) {
        for (const control of wrong) {
          for (const answer of wrong) {
            const { status } = view("below_threshold", entity(ZBD, state, { control, answer, reason: control, asked_w: answer }));
            expect(status.detail).not.toMatch(/undefined|NaN|\[object|status\.stands/);
            const sayingNoHeat = state === "off" && control === "active" && answer !== "heat" && answer !== "defer";
            expect(status.stands, `${state} ${JSON.stringify(control)} ${JSON.stringify(answer)}`).toBe(
              sayingNoHeat ? ZBD_SENTENCE : OWN.below_threshold,
            );
          }
        }
      }
    });
  });
});
