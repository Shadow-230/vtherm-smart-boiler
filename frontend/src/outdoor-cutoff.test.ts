// W33.7 (docs/en/development/plans/plan-w33-outdoor-cutoff.md, "What the user sees" and "The page"): the
// outdoor cut-off — central heating held off above an outdoor temperature — on the Overview, in
// "Boiler now" and in the installation's drawing. Written from the plan, not from the code.
//
// What the plugin gives (Control state's attributes; the Heat call has `call_reason` too):
// `outdoor_cutoff` — off, holding, below, no_live_reading, invalid —, `outdoor_cutoff_threshold`
// and the value read, `curve_outdoor_now`, in Home Assistant's unit. The page says "VT calls —
// heating held off above {threshold} (outdoors {value})" and never what the data does not hold:
// no cut-off text from a missing, malformed, unknown or contradictory attribute, none for a past
// moment whose reason was not recorded, none while control does not control ("would hold").
import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import { boilerNow, heatStateOf } from "./boiler-now";
import { liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { schematicView } from "./schematic";
import type { HassEntity, Installation } from "./types";
import { followUnit } from "./units";

const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };

afterEach(() => followUnit());

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" };
}

const SIGNALS = {
  flame: "binary_sensor.flame",
  dhw_active: "binary_sensor.dhw",
  ch_active: "binary_sensor.ch",
  pump_running: "binary_sensor.pump",
};
const ENTITIES = {
  demand_count: "sensor.calling",
  boiler_called: "binary_sensor.called",
  control_state: "sensor.control_state",
};

/** One tank, two circuits (generic ones). */
const INSTALLATION: Installation = {
  entry_id: "e",
  title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [
    {
      id: "A", name: "A", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
      zones: [{ entity_id: "climate.a", emitter: "radiator" }],
    },
    {
      id: "B", name: "B", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null,
      zones: [{ entity_id: "climate.b", emitter: "radiator" }],
    },
  ],
  signals: SIGNALS,
  weather: null,
  entities: ENTITIES,
  curve: null,
  short_burn_min: 10,
};

/** The cut-off holding in °C: what the plugin gives while it holds heating off and VT calls. */
const HOLDING: Record<string, unknown> = {
  call_reason: "outdoor_cutoff",
  outdoor_cutoff: "holding",
  outdoor_cutoff_since: "2026-12-18T08:00:00+00:00",
  outdoor_cutoff_threshold: 20,
  outdoor_cutoff_band: 1,
  curve_outdoor_now: 25.3,
  outdoor_source: "sensor",
};

interface World {
  /** The burner and the boiler's modes. */
  flame?: string;
  dhw?: string;
  ch?: string;
  pump?: string;
  /** The Heat call: its state; `null` leaves the entity out. */
  call?: string | null;
  callAttributes?: Record<string, unknown>;
  /** Control state: its state and attributes. */
  control?: string;
  attributes?: Record<string, unknown>;
}

/** VT calls, control holds heating off by the cut-off, the burner out. */
const HELD: World = { flame: "off", dhw: "off", ch: "off", pump: "on", call: "off", control: "idle", attributes: HOLDING };

function statesOf(world: World): HassEntity[] {
  const out: HassEntity[] = [];
  const put = (id: string, state: string | null | undefined, attributes: Record<string, unknown> = {}) => {
    if (typeof state === "string") out.push(entity(id, state, attributes));
  };
  put(SIGNALS.flame, world.flame);
  put(SIGNALS.dhw_active, world.dhw);
  put(SIGNALS.ch_active, world.ch);
  put(SIGNALS.pump_running, world.pump);
  put(ENTITIES.boiler_called, world.call, world.callAttributes ?? { call_reason: world.attributes?.call_reason });
  put(ENTITIES.control_state, world.control, world.attributes);
  return out;
}

function inputsOf(world: World, language = "en", past = false): LiveInputs {
  return {
    installation: INSTALLATION,
    language,
    states: Object.fromEntries(statesOf(world).map((s) => [s.entity_id, s])),
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
    ...(past ? { past: true } : {}),
  };
}

/** Everything the Overview's status and tiles say, in one string. */
function said(world: World, language = "en", past = false): string {
  const inputs = inputsOf(world, language, past);
  const { status, tiles } = liveView(inputs);
  return [
    status.title,
    status.detail,
    inputs.t(`status.heat_${status.heat}`),
    ...tiles.map((tile) => `${tile.label} ${tile.value} ${tile.detail}`),
  ].join(" | ");
}

/** The same world with the attributes changed. */
const withAttributes = (over: Record<string, unknown>, base: World = HELD): World => ({
  ...base,
  attributes: { ...base.attributes, ...over },
});

/** A temperature as the page writes it: the digits may or may not carry a ".0". */
function shows(text: string, value: number, unit = "°C", comma = false): boolean {
  const [whole, fraction] = String(value).split(".");
  const point = comma ? "," : "\\.";
  const digits = fraction ? `${whole}${point}${fraction}` : `${whole}(${point}0)?`;
  return new RegExp(`(^|[^\\d.,])${digits} ${unit}`).test(text);
}

/** What no text may carry: a figure that is not one, a raw key or code, the wrong kind of value. */
const NEVER = /NaN|undefined|null|\[object|Infinity|\b(status|journal|schematic)\.[a-z_]+/;

const HELD_OFF = /held off above/i;

describe("the cut-off holding: the Overview", () => {
  it("says VT calls and heating is held off above the threshold, with the value read", () => {
    const text = said(HELD);
    expect(text).toMatch(/VT calls/i);
    expect(text).toMatch(HELD_OFF);
    expect(shows(text, 20)).toBe(true);
    expect(shows(text, 25.3)).toBe(true);
    expect(text).not.toMatch(NEVER);
  });

  it("does not say the burner waits, shows no flame and no circuit taking heat", () => {
    const inputs = inputsOf(HELD);
    const text = said(HELD);
    expect(text).not.toMatch(/burner is not lit/i);
    expect(text).not.toMatch(/Called for heat/i);
    expect(["burning", "called", "called_unknown"]).not.toContain(liveView(inputs).status.heat);
    const now = boilerNow(inputs, true);
    expect(now.burner).not.toBe("waiting");
    expect(now.heatingHeated).toBe(false);
    expect(now.tankHeated).toBe(false);
    expect(heatStateOf(now)).not.toBe("burning");
    for (const circuit of now.circuits) {
      expect(circuit.state, circuit.id).not.toBe("heat");
      expect(circuit.heated, circuit.id).toBe(false);
      expect(circuit.moving, circuit.id).toBe(false);
    }
  });

  it("says it as well where only Control state is picked, without the Heat call", () => {
    const text = said({ ...HELD, call: null });
    expect(text).toMatch(HELD_OFF);
    expect(shows(text, 20)).toBe(true);
    expect(shows(text, 25.3)).toBe(true);
  });

  it("says it in Home Assistant's unit: the threshold and the value, in °F", () => {
    followUnit(FAHRENHEIT);
    // The plugin's attributes are in Home Assistant's unit: 68 °F is 20 °C, 77.5 °F is 25.3 °C.
    const text = said(withAttributes({ outdoor_cutoff_threshold: 68, outdoor_cutoff_band: 1.8, curve_outdoor_now: 77.5 }));
    expect(text).toMatch(HELD_OFF);
    expect(shows(text, 68, "°F")).toBe(true);
    expect(shows(text, 77.5, "°F")).toBe(true);
    expect(text).not.toMatch(/°C/);
  });

  it("says it in Polish, in plain words, with the decimal comma and no raw key", () => {
    const pl = said(HELD, "pl");
    const en = said(HELD, "en");
    expect(pl).not.toBe(en);
    expect(pl).not.toMatch(HELD_OFF);
    expect(pl).not.toMatch(NEVER);
    expect(shows(pl, 20, "°C", true)).toBe(true);
    expect(shows(pl, 25.3, "°C", true)).toBe(true);
  });

  it("keeps the burner as it is seen: a lit flame is a lit flame, the call or the cut-off notwithstanding", () => {
    // The plugin says the cut-off holds, the boiler still burns for heating (the last seconds
    // after the command, or a boiler on its own): the flame is shown as the boiler reports it.
    const burning: World = { ...HELD, flame: "on", ch: "on" };
    expect(liveView(inputsOf(burning)).status.heat).toBe("burning");
    expect(boilerNow(inputsOf(burning), true).burner).toBe("heating");
  });

  it("says nothing of the cut-off while the burner heats hot water, and still no heat for rooms", () => {
    const hotWater: World = { ...HELD, flame: "on", dhw: "on", ch: "off" };
    const now = boilerNow(inputsOf(hotWater), true);
    expect(now.burner).toBe("hot_water");
    for (const circuit of now.circuits) expect(circuit.state, circuit.id).not.toBe("heat");
  });
});

describe("the cut-off's other statuses", () => {
  const baseline = (): string => said({ ...HELD, attributes: { call_reason: "no_demand", curve_outdoor_now: 25.3, outdoor_source: "sensor" } });

  it("off and below say nothing of a hold", () => {
    for (const status of ["off", "below"]) {
      const text = said({ ...HELD, call: "off", attributes: { ...HOLDING, call_reason: "no_demand", outdoor_cutoff: status } });
      expect(text, status).not.toMatch(HELD_OFF);
      expect(text, status).not.toMatch(NEVER);
    }
  });

  it("off, with nothing else of it, reads as a plugin without the cut-off", () => {
    const off = said({
      ...HELD,
      attributes: {
        call_reason: "no_demand", curve_outdoor_now: 25.3, outdoor_source: "sensor",
        outdoor_cutoff: "off", outdoor_cutoff_since: null, outdoor_cutoff_threshold: null, outdoor_cutoff_band: null,
      },
    });
    expect(off).toBe(baseline());
  });

  // The cut-off does not hold under these two and heating follows VT: the Overview says nothing of
  // a hold. Their own words are on the Status tab's card (status-cutoff.test.ts).
  it("no_live_reading and invalid: the Overview says nothing of a hold, as with no cut-off", () => {
    const attributes = (outdoor_cutoff: string) => ({
      call_reason: "no_demand", curve_outdoor_now: 25.3, outdoor_source: "held", outdoor_cutoff,
      outdoor_cutoff_threshold: 20, outdoor_cutoff_band: 1, outdoor_cutoff_since: "2026-12-18T09:00:00+00:00",
    });
    for (const status of ["no_live_reading", "invalid"]) {
      for (const language of ["en", "pl"]) {
        const text = said({ ...HELD, attributes: attributes(status) }, language);
        expect(text, `${status} ${language}`).not.toMatch(HELD_OFF);
        expect(text, `${status} ${language}`).not.toMatch(NEVER);
        expect(text, `${status} ${language}`).not.toMatch(/\b(no_live_reading|invalid|outdoor_cutoff)\b/);
      }
    }
  });
});

describe("a plugin without the cut-off, or a moment it did not record", () => {
  it("an older plugin (no cut-off attribute at all): nothing of it", () => {
    const text = said({ ...HELD, call: "off", attributes: { call_reason: "no_demand", curve_outdoor_now: 25.3 } });
    expect(text).not.toMatch(HELD_OFF);
    expect(text).not.toMatch(/cut-off/i);
    expect(text).not.toMatch(NEVER);
  });

  it("a past moment whose reason was not recorded: the status alone invents no text", () => {
    // The recorder keeps the status, not the reason, the threshold or the value read.
    const recorded: World = { ...HELD, call: "off", callAttributes: {}, attributes: { outdoor_cutoff: "holding" } };
    const text = said(recorded, "en", true);
    expect(text).not.toMatch(HELD_OFF);
    expect(text).not.toMatch(NEVER);
    expect(said({ ...recorded, attributes: {} }, "en", true)).toBe(text);
  });

  it("a past moment with nothing of the cut-off: as before", () => {
    const text = said({ ...HELD, attributes: {} }, "en", true);
    expect(text).not.toMatch(HELD_OFF);
  });

  it("a past moment with no reason says no figure it was not given", () => {
    const text = said({ ...HELD, callAttributes: {}, attributes: { outdoor_cutoff: "holding" } }, "en", true);
    expect(text).not.toMatch(/\d+(\.\d)? °C/);
  });
});

describe("while control does not control, the cut-off only 'would hold'", () => {
  it("says no hold in any state of control that holds nothing", () => {
    // The status reads "holding" there, but nothing is held by it: the call's reason is not it.
    for (const [control, call_reason] of [
      ["disabled", "not_controlling"],
      ["handed_back", "not_controlling"],
      ["not_allowed", "not_controlling"],
      ["waiting_data", "waiting_data"],
      ["boiler_fault", "boiler_fault"],
    ]) {
      const text = said({ ...HELD, call: "unavailable", control, attributes: { ...HOLDING, call_reason } });
      expect(text, control).not.toMatch(HELD_OFF);
      expect(text, control).not.toMatch(NEVER);
    }
  });
});

describe("wrong, missing and mixed-up input: nothing shown for the cut-off, never an invented text", () => {
  const BAD_THRESHOLDS: [string, unknown][] = [
    ["null", null],
    ["missing", undefined],
    ["a word", "abc"],
    ["empty text", ""],
    ["NaN", Number.NaN],
    ["Infinity", Number.POSITIVE_INFINITY],
    ["a list", [20]],
    ["an object", { value: 20 }],
    ["a boolean", true],
    ["unknown", "unknown"],
    ["unavailable", "unavailable"],
    ["far above any threshold", 500],
    ["below absolute zero", -300],
  ];

  it("a threshold that is no temperature: no hold is told, no figure invented", () => {
    for (const [name, value] of BAD_THRESHOLDS) {
      const attributes: Record<string, unknown> = { ...HOLDING };
      if (value === undefined) delete attributes.outdoor_cutoff_threshold;
      else attributes.outdoor_cutoff_threshold = value;
      const text = said({ ...HELD, attributes });
      expect(text, name).not.toMatch(HELD_OFF);
      expect(text, name).not.toMatch(NEVER);
    }
  });

  it("a status the page does not know, or of the wrong type: no hold is told", () => {
    const unknown: [string, unknown][] = [
      ["a new word", "gremlins"],
      ["another case", "HOLDING"],
      ["a number", 1],
      ["a boolean", true],
      ["a list", ["holding"]],
      ["an object", { status: "holding" }],
      ["empty", ""],
      ["null (before control's first step)", null],
      ["unknown", "unknown"],
      ["unavailable", "unavailable"],
    ];
    for (const [name, status] of unknown) {
      const text = said(withAttributes({ outdoor_cutoff: status }));
      expect(text, name).not.toMatch(HELD_OFF);
      expect(text, name).not.toMatch(NEVER);
    }
  });

  it("contradictory: the reason says the cut-off holds, the status says it does not", () => {
    for (const status of ["off", "below", "no_live_reading", "invalid"]) {
      const text = said(withAttributes({ outdoor_cutoff: status }));
      expect(text, status).not.toMatch(HELD_OFF);
    }
  });

  it("the status says it holds, VT does not call: no hold is told", () => {
    for (const call_reason of ["no_demand", "below_threshold", "activation_delay", null, 7, ["x"]]) {
      const text = said(withAttributes({ call_reason }));
      expect(text, String(call_reason)).not.toMatch(HELD_OFF);
    }
  });

  it("a value read that is no temperature: no crash, no figure made up, never the threshold taken for it", () => {
    const values: unknown[] = [null, "abc", "", Number.NaN, Number.POSITIVE_INFINITY, [25], { v: 25 }, true, "unavailable"];
    for (const value of values) {
      const text = said(withAttributes({ curve_outdoor_now: value }));
      expect(text, String(value)).not.toMatch(NEVER);
      // Held off above 20 may be said without the value, never with a value that was not given.
      if (HELD_OFF.test(text)) expect(shows(text, 20)).toBe(true);
      expect(text, String(value)).not.toMatch(/outdoors\s*(NaN|undefined|null)/);
    }
  });

  it("the value read is missing and the source is unknown: no crash, nothing invented", () => {
    const text = said({ ...HELD, attributes: { call_reason: "outdoor_cutoff", outdoor_cutoff: "holding", outdoor_cutoff_threshold: 20 } });
    expect(text).not.toMatch(NEVER);
    for (const source of [null, 5, "gremlins", ["sensor"]]) {
      expect(() => said(withAttributes({ outdoor_source: source }))).not.toThrow();
      expect(said(withAttributes({ outdoor_source: source }))).not.toMatch(NEVER);
    }
  });

  it("the attributes themselves of the wrong type: no crash, nothing shown", () => {
    for (const attributes of ["holding", 3, [], { outdoor_cutoff: { nested: true } }]) {
      const world = { ...HELD, attributes: attributes as unknown as Record<string, unknown> };
      expect(() => said(world)).not.toThrow();
      expect(said(world)).not.toMatch(HELD_OFF);
    }
  });

  it("Control state unavailable or unknown: nothing of the cut-off, the Heat call's reason alone is not enough", () => {
    for (const control of ["unavailable", "unknown"]) {
      const text = said({ ...HELD, control, attributes: {}, callAttributes: { call_reason: "outdoor_cutoff" } });
      expect(text, control).not.toMatch(HELD_OFF);
      expect(text, control).not.toMatch(NEVER);
    }
  });

  it("the attributes of another unit than the page's: a threshold of 68 on a page in °C says nothing", () => {
    // 68 is no outdoor threshold in °C (10 to 30): the unit is wrong, not the temperature.
    expect(said(withAttributes({ outdoor_cutoff_threshold: 68, curve_outdoor_now: 77.5 }))).not.toMatch(HELD_OFF);
  });
});

describe("the drawing's Boiler words", () => {
  const boiler = (world: World, language = "en", past = false) => {
    const view = schematicView(inputsOf(world, language, past));
    return {
      words: view.labels.find((l) => l.wrap)?.text,
      circuits: view.circuits,
      flame: view.flame,
      all: view.labels.map((l) => l.text).join(" | "),
    };
  };

  it("does not say the burner is called and waiting, no circuit takes heat, no flame", () => {
    const drawn = boiler(HELD);
    expect(drawn.words).not.toBe("called · the burner is not lit");
    expect(drawn.flame).toBe(false);
    expect(drawn.all).not.toMatch(/takes heat/);
  });

  it("keeps the burner as it is seen where the flame is lit", () => {
    expect(boiler({ ...HELD, flame: "on", ch: "on" }).words).toBe("burning · heating");
  });

  it("draws without failing with every malformed cut-off attribute", () => {
    for (const value of [null, "abc", Number.NaN, [], {}, 500]) {
      expect(() => boiler(withAttributes({ outdoor_cutoff_threshold: value, curve_outdoor_now: value }))).not.toThrow();
    }
  });
});

// W45 (docs/en/development/plans/plan-w45-boiler-now-no-call.md, row 13 of "The states" and W1): with the
// cut-off holding, the cut-off's own words come first — in the drawing and in the status line —;
// the pump's words ("idle · the pump runs"), the "no room calls" words and the reason a boiler
// stands are not said over them. The reason is said "as for the outdoor cut-off": only where it
// does not hold.
describe("W45: the cut-off's words come first", () => {
  const HELPER = "input_boolean.vt_helper";
  const WITH_HELPER: Installation = { ...INSTALLATION, heat_demand: HELPER };
  const SENTENCE = "VT calls · held off, warm outdoors";
  const IDLE_PUMP = "idle · the pump runs";
  const reasonOf = (code: string): string => {
    const text = (en as unknown as { entity: { binary_sensor: { boiler_called: { state_attributes: { call_reason: { state: Record<string, string> } } } } } })
      .entity.binary_sensor.boiler_called.state_attributes.call_reason.state[code];
    return text ?? "";
  };

  /** The world's states with Calling for heat (`count`, no list unless given) and VT's helper. */
  function statesWith(world: World, count: string | null, helper: string | null, lists = true): HassEntity[] {
    const states = statesOf(world);
    if (count != null) {
      states.push(entity(ENTITIES.demand_count, count, lists ? { calling_zones: count === "0" ? [] : ["climate.a"], calling_circuits: count === "0" ? [] : ["A"] } : {}));
    }
    if (helper != null) states.push(entity(HELPER, helper));
    return states;
  }
  function drawn(world: World, count: string | null, helper: string | null, language = "en", past = false) {
    const states = statesWith(world, count, helper);
    const inputs: LiveInputs = {
      installation: WITH_HELPER, language,
      states: Object.fromEntries(states.map((s) => [s.entity_id, s])),
      t: (key, values) => localize(language, key, values),
      stateText: (e) => e.state,
      callReasonText: reasonOf,
      ...(past ? { past: true } : {}),
    };
    const view = schematicView(inputs);
    return { words: view.labels.find((l) => l.wrap)?.text, status: liveView(inputs).status, now: boilerNow(inputs, !past) };
  }

  it("says the cut-off's sentence, not that the pump runs, with the burner out and the pump on", () => {
    for (const count of ["0", "2"]) {
      const { words } = drawn(HELD, count, "on");
      expect(words, count).toBe(SENTENCE);
      expect(words, count).not.toBe(IDLE_PUMP);
    }
    expect(drawn(HELD, "2", "on", "pl").words).not.toBe("stoi · pompa pracuje");
    expect(drawn(HELD, "2", "on", "pl").words).not.toMatch(/schematic\./);
  });

  it("does not say the reason a boiler stands over the cut-off: held in the status line, no stands, no repeated sentence", () => {
    const { status, now } = drawn(HELD, "2", "on");
    expect(status.held).toMatch(HELD_OFF);
    expect(status.stands).toBeUndefined();
    expect(now.cutoff).not.toBeNull();
    expect(now.stands).toBeNull();
    for (const reason of ["below_threshold", "activation_delay", "boiler_fault"]) {
      expect(`${status.title} ${status.detail}`).not.toContain(reasonOf(reason));
    }
  });

  it("does not say there are no room calls while the cut-off holds: VT's helper is on", () => {
    const { now } = drawn(HELD, "0", "on");
    expect(now.noRoomCalls).toBe(false);
  });

  it("keeps the circuits' water as the rooms say with the cut-off holding (rows 10 to 12 apply)", () => {
    const control = { ...HELD, attributes: { ...HOLDING, unknown_zones: [] } };
    const none = drawn(control, "0", "on").now;
    expect(none.circuits.every((c) => c.knownClosed)).toBe(true);
    expect(none.heatingMoving).toBe(false);
    expect(none.pumpAtWork).toBe(true);
    const calling = drawn(control, "2", "on").now;
    expect(calling.heatingMoving).toBe(true);
    expect(calling.heatingHeated).toBe(false);
  });

  it("says the pump's words where the cut-off does not hold and the burner is out with the pump on", () => {
    for (const over of [
      { call_reason: "no_demand", outdoor_cutoff: "off" },
      { call_reason: "no_demand", outdoor_cutoff: "below" },
      { call_reason: "below_threshold", outdoor_cutoff: "off" },
    ]) {
      const { words, status } = drawn(withAttributes(over), "2", "off");
      expect(words, JSON.stringify(over)).toBe(IDLE_PUMP);
      expect(status.held, JSON.stringify(over)).toBeUndefined();
    }
  });

  it("says the reason, not the cut-off, where the Heat call's reason is not the cut-off's", () => {
    const { status } = drawn(withAttributes({ call_reason: "below_threshold" }), "2", "off");
    expect(status.stands).toBe(reasonOf("below_threshold"));
    expect(status.held).toBeUndefined();
  });

  it("keeps a lit flame's words as they are with the cut-off's attributes in Control state", () => {
    expect(drawn({ ...HELD, flame: "on", ch: "on" }, "2", "on").words).toBe("burning · heating");
  });

  it("says nothing of the cut-off or of the pump in a past moment's recorded states that do not say it", () => {
    const { words, now } = drawn({ ...HELD, attributes: {}, callAttributes: {} }, "0", "on", "en", true);
    expect(words).not.toBe(SENTENCE);
    expect(now.noRoomCalls).toBe(false);
    expect(now.stands).toBeNull();
  });
});
