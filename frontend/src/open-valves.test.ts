// W61.11 (docs/en/development/plans/plan-w61-enough-flow.md, R17 to R20, "What Smart Boiler gives
// out"): the limit of open valves on the Overview — the status line, Boiler now and the drawing.
// Written from the plan and the fifth wave's contract, not from the code.
//
// What the plugin gives: the Heat call's and Control state's `call_reason` — `valves_too_closed`,
// `valves_not_known`, `valves_opening` —, the binary sensor "Heating held" (`heating_held`: on / off
// / unavailable; `reason`, `may_start`, `start_above`, `stop_below`, `openings_sum`,
// `openings_not_known`) and the alarm `alarm_valves_not_known` (`rooms`, `valves`, `circuits`).
// The page says, in the place and manner of the outdoor cut-off's sentence:
//   too few valves open: "Heating waits: openings together 30 %, 50 % needed to start";
//   a valve that cannot be read: "Heating is locked: a valve cannot be read" (+ the valves' names);
//   a valve still opening: "Heating starts once the valve is open".
// A figure the states do not give is left out, never guessed; a past moment keeps no attributes:
// the plain sentence; never "VT does not call" or "no demand" beside it; the reason not told twice.
import { describe, expect, it } from "vitest";
import integrationEn from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import { boilerNow, heatStateOf } from "./boiler-now";
import { liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { schematicView } from "./schematic";
import { statesAt, type History } from "./timeline";
import type { HassEntity, Installation } from "./types";
import {
  LOCK_ALARM,
  heatCallReason,
  NAMES_SHOWN,
  VALVE_REASONS,
  namesOf,
  namesShort,
  valveGuard,
  valveLock,
  valveLockLines,
  valveReason,
  valvesHeld,
} from "./valves";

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
  heating_held: "binary_sensor.heating_held",
  alarm_valves_not_known: "binary_sensor.valves_not_known",
};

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

/** "Heating held" as the plugin gives it while too few valves are open: 30 % of 50 % needed. */
const GUARD: Record<string, unknown> = {
  reason: "valves_too_closed",
  may_start: false,
  start_above: 50,
  stop_below: 30,
  openings_sum: 30,
  openings_not_known: 0,
};

interface World {
  flame?: string;
  dhw?: string;
  ch?: string;
  pump?: string;
  /** The Heat call: its state; `null` leaves the entity out. */
  call?: string | null;
  callAttributes?: Record<string, unknown>;
  control?: string;
  attributes?: Record<string, unknown>;
  /** "Heating held": its state and attributes; `null` leaves the entity out. */
  held?: [string, Record<string, unknown>] | null;
  /** The lock's alarm: its state and attributes; `null` leaves the entity out. */
  lock?: [string, Record<string, unknown>] | null;
  /** The number of rooms calling, with Calling for heat. */
  calling?: number | null;
}

/** Control holds heating off for `reason`, the burner out, the pump on. */
function heldFor(
  reason: string,
  held: World["held"] = ["on", { ...GUARD, reason }],
  lock: World["lock"] = null,
): World {
  return {
    flame: "off", dhw: "off", ch: "off", pump: "on", call: "off", control: "idle",
    attributes: { call_reason: reason, reasons: [reason] },
    held, lock,
  };
}

const CLOSED = heldFor("valves_too_closed");
const LOCKED = heldFor("valves_not_known", ["on", { ...GUARD, reason: "valves_not_known", openings_not_known: 2 }], ["on", { valves: ["Valve A", "Valve B"], rooms: ["Room A"], circuits: ["A"] }]);
const OPENING = heldFor("valves_opening", ["off", { ...GUARD, reason: null, may_start: false, openings_sum: 60 }]);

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
  if (world.held) put(ENTITIES.heating_held, world.held[0], world.held[1]);
  if (world.lock) put(ENTITIES.alarm_valves_not_known, world.lock[0], world.lock[1]);
  if (typeof world.calling === "number") {
    put(ENTITIES.demand_count, String(world.calling), {
      calling_zones: world.calling ? ["climate.a"] : [],
      calling_circuits: world.calling ? ["A"] : [],
    });
  }
  return out;
}

type Tree = { entity: Record<string, Record<string, { state_attributes: Record<string, { state?: Record<string, string> }> }>> };
const reasonsOf = (code: string): string =>
  (integrationEn as unknown as Tree).entity.sensor.control_state.state_attributes.reasons.state?.[code] ?? "";
const callReasonOf = (code: string): string =>
  (integrationEn as unknown as Tree).entity.binary_sensor.boiler_called.state_attributes.call_reason.state?.[code] ?? "";

function inputsOf(world: World, language = "en", past = false): LiveInputs {
  return {
    installation: INSTALLATION,
    language,
    states: Object.fromEntries(statesOf(world).map((s) => [s.entity_id, s])),
    t: (key, values) => localize(language, key, values),
    stateText: (e) => e.state,
    reasonText: reasonsOf,
    callReasonText: callReasonOf,
    ...(past ? { past: true } : {}),
  };
}

/** The status line's sentence for the hold; `undefined` where the page tells none. */
const heldLine = (world: World, language = "en", past = false): string | undefined =>
  liveView(inputsOf(world, language, past)).status.held;

/** Everything the Overview's status and tiles say, in one string. */
function said(world: World, language = "en", past = false): string {
  const inputs = inputsOf(world, language, past);
  const { status, tiles } = liveView(inputs);
  return [
    status.title,
    status.detail,
    status.held ?? "",
    status.stands ?? "",
    inputs.t(`status.heat_${status.heat}`),
    ...tiles.map((tile) => `${tile.label} ${tile.value} ${tile.detail}`),
  ].join(" | ");
}

/** The drawing's boiler words and what it draws. */
function drawn(world: World, language = "en", past = false) {
  const view = schematicView(inputsOf(world, language, past));
  return {
    words: view.labels.find((l) => l.wrap)?.text,
    flame: view.flame,
    circuits: view.circuits,
    all: view.labels.map((l) => l.text).join(" | "),
  };
}

const withHeld = (over: Record<string, unknown>, base: World = CLOSED): World => ({
  ...base,
  held: ["on", { ...(base.held?.[1] ?? GUARD), ...over }],
});
const withoutAttribute = (name: string, base: World = CLOSED): World => {
  const attributes = { ...(base.held?.[1] ?? GUARD) };
  delete attributes[name];
  return { ...base, held: [base.held?.[0] ?? "on", attributes] };
};

/** What no text may carry: a figure that is none, a raw key or a code. */
const NEVER =
  /NaN|undefined|null|\[object|Infinity|\b(status|journal|schematic|checks)\.[a-z_]+|\bvalves_(too_closed|not_known|opening)\b|\bsmall_rooms(_wait)?\b|\(\)/;
/** What must never stand beside a hold: VT does not call, nothing calls. */
const NO_CALL = /VT does not call|no demand|Nothing calls|no room calls|VT's central boiler does not/i;

const WAITS = "Heating waits: openings together 30 %, 50 % needed to start";

// -------------------------------------------------------------------------------- the reasons

describe("too few valves open: the status line", () => {
  it("says the sum now and the sum needed, in the contract's words", () => {
    expect(heldLine(CLOSED)).toBe(WAITS);
    expect(said(CLOSED)).toContain(WAITS);
    expect(said(CLOSED)).not.toMatch(NEVER);
  });

  it("says it with VT calling and the burner out, not that the burner waits or nothing calls", () => {
    const inputs = inputsOf(CLOSED);
    const { status } = liveView(inputs);
    expect(status.stands).toBeUndefined();
    expect(["burning", "called", "called_unknown"]).not.toContain(status.heat);
    const text = said(CLOSED);
    expect(text).not.toMatch(/burner is not lit/i);
    expect(text).not.toMatch(/Called for heat/i);
    expect(text).not.toMatch(NO_CALL);
    const now = boilerNow(inputs, true);
    expect(now.noRoomCalls).toBe(false);
    expect(now.stands).toBeNull();
    expect(now.burner).not.toBe("waiting");
    expect(heatStateOf(now)).not.toBe("burning");
  });

  it("is said with a room calling, with none, and with Calling for heat missing: never 'no demand'", () => {
    for (const calling of [0, 2, null]) {
      const text = said({ ...CLOSED, calling });
      expect(text, String(calling)).toContain(WAITS);
      expect(text, String(calling)).not.toMatch(NO_CALL);
      expect(boilerNow(inputsOf({ ...CLOSED, calling }), true).noRoomCalls, String(calling)).toBe(false);
    }
  });

  it("takes heat to no circuit and draws no flame", () => {
    const now = boilerNow(inputsOf(CLOSED), true);
    expect(now.heatingHeated).toBe(false);
    expect(now.tankHeated).toBe(false);
    for (const circuit of now.circuits) {
      expect(circuit.state, circuit.id).not.toBe("heat");
      expect(circuit.heated, circuit.id).toBe(false);
    }
    expect(drawn(CLOSED).flame).toBe(false);
  });

  it("says it with the figures rounded to whole percent", () => {
    expect(heldLine(withHeld({ openings_sum: 40, start_above: 75 }))).toBe(
      "Heating waits: openings together 40 %, 75 % needed to start",
    );
    expect(heldLine(withHeld({ openings_sum: 0 }))).toBe("Heating waits: openings together 0 %, 50 % needed to start");
  });

  it("says it in Polish, in plain words, with the same figures and no raw key", () => {
    const pl = heldLine(CLOSED, "pl");
    expect(pl).toBeDefined();
    expect(pl).not.toBe(WAITS);
    expect(pl).toMatch(/30\s*%/);
    expect(pl).toMatch(/50\s*%/);
    expect(pl).toMatch(/czeka/i);
    expect(said(CLOSED, "pl")).not.toMatch(NEVER);
    expect(said(CLOSED, "pl")).not.toMatch(NO_CALL);
  });

  it("leaves the sum out where the sensor does not give it, and tells what is needed", () => {
    const text = heldLine(withoutAttribute("openings_sum"));
    expect(text).toMatch(/^Heating waits/);
    expect(text).toMatch(/50\s*%/);
    expect(text).not.toMatch(/openings together \d/);
    expect(text).not.toMatch(NEVER);
  });

  it("leaves both figures out where the sum needed is not given: the plain sentence", () => {
    const text = heldLine(withoutAttribute("start_above"));
    expect(text).toMatch(/^Heating waits/);
    expect(text).not.toMatch(/\d/);
  });

  it("keeps the same hold's sentence while the sum changes", () => {
    expect(heldLine(withHeld({ openings_sum: 10 }))).toContain("openings together 10 %");
    expect(heldLine(withHeld({ openings_sum: 49 }))).toContain("openings together 49 %");
  });
});

describe("a valve that cannot be read: the status line", () => {
  it("says heating is locked and names the valves where the alarm is on", () => {
    const text = heldLine(LOCKED);
    expect(text).toMatch(/^Heating is locked: a valve cannot be read/);
    expect(text).toContain("Valve A");
    expect(text).toContain("Valve B");
    expect(text).not.toMatch(NEVER);
    expect(said(LOCKED)).not.toMatch(NO_CALL);
  });

  it("says it with no names where the alarm is off, unavailable, unknown or missing", () => {
    for (const lock of [["off", { valves: ["Valve A"] }], ["unavailable", { valves: ["Valve A"] }], ["unknown", {}], null] as World["lock"][]) {
      const text = heldLine({ ...LOCKED, lock });
      expect(text, JSON.stringify(lock)).toBe("Heating is locked: a valve cannot be read");
    }
  });

  it("says it with no names and no empty brackets where the list is empty, missing or of the wrong type", () => {
    const wrong: unknown[] = [[], undefined, null, "Valve A", 7, true, { 0: "Valve A" }, [null, 3, "", "  ", {}]];
    for (const valves of wrong) {
      const attributes: Record<string, unknown> = { rooms: ["Room A"], circuits: ["A"] };
      if (valves !== undefined) attributes.valves = valves;
      const text = heldLine({ ...LOCKED, lock: ["on", attributes] });
      expect(text, JSON.stringify(valves)).toBe("Heating is locked: a valve cannot be read");
    }
  });

  it("names only the valves among a list that holds a number, a blank and a null", () => {
    const text = heldLine({ ...LOCKED, lock: ["on", { valves: [7, "Valve A", null, "", "Valve B", Number.NaN] }] });
    expect(text).toContain("Valve A, Valve B");
    expect(text).not.toMatch(NEVER);
  });

  it("names the first few valves and counts the rest: three, then 'and N more'", () => {
    expect(NAMES_SHOWN).toBe(3);
    const four = heldLine({ ...LOCKED, lock: ["on", { valves: ["V1", "V2", "V3", "V4"] }] });
    expect(four).toContain("V1, V2, V3");
    expect(four).not.toContain("V4");
    expect(four).toMatch(/and 1 more/);
    const six = heldLine({ ...LOCKED, lock: ["on", { valves: ["V1", "V2", "V3", "V4", "V5", "V6"] }] });
    expect(six).toMatch(/V1, V2, V3 and 3 more/);
    expect(six).not.toMatch(/V[456]/);
    const three = heldLine({ ...LOCKED, lock: ["on", { valves: ["V1", "V2", "V3"] }] });
    expect(three).toContain("V1, V2, V3");
    expect(three).not.toMatch(/more/);
  });

  it("counts the rest in Polish", () => {
    const six = heldLine({ ...LOCKED, lock: ["on", { valves: ["V1", "V2", "V3", "V4", "V5", "V6"] }] }, "pl");
    expect(six).toMatch(/V1, V2, V3 i jeszcze 3/);
    expect(six).not.toMatch(NEVER);
    expect(heldLine(LOCKED, "pl")).not.toBe(heldLine(LOCKED, "en"));
  });

  it("says no figure of the sum: a lock is not told as 'too few open'", () => {
    const text = heldLine(LOCKED);
    expect(text).not.toMatch(/openings together/);
    expect(text).not.toMatch(/needed/);
  });

  it("is told although the sensor is off, unavailable or missing: the Heat call's reason alone is enough", () => {
    for (const held of [["off", GUARD], ["unavailable", {}], null] as World["held"][]) {
      expect(heldLine({ ...LOCKED, held }), JSON.stringify(held)).toMatch(/^Heating is locked/);
    }
  });
});

describe("a valve still opening: the status line", () => {
  it("says heating starts once the valve is open", () => {
    expect(heldLine(OPENING)).toBe("Heating starts once the valve is open");
    expect(said(OPENING)).not.toMatch(NO_CALL);
    expect(said(OPENING)).not.toMatch(NEVER);
  });

  it("says it with no sensor at all, and in Polish", () => {
    expect(heldLine({ ...OPENING, held: null })).toBe("Heating starts once the valve is open");
    const pl = heldLine(OPENING, "pl");
    expect(pl).toBeDefined();
    expect(pl).not.toBe(heldLine(OPENING));
    expect(pl).not.toMatch(NEVER);
  });

  it("tells no figure: the sum is no part of waiting for a relay", () => {
    expect(heldLine(OPENING)).not.toMatch(/\d/);
  });
});

describe("the three reasons are three different sentences", () => {
  it("in both languages, each of them said once", () => {
    for (const language of ["en", "pl"]) {
      const lines = [CLOSED, LOCKED, OPENING].map((world) => heldLine(world, language));
      expect(lines.every((line) => typeof line === "string" && line !== ""), language).toBe(true);
      expect(new Set(lines).size, language).toBe(3);
    }
  });
});

// ---------------------------------------------------------------------- the reason is not told twice

describe("the reason is not told twice", () => {
  it("does not repeat the hold's control reason beside its sentence, and keeps the other reasons", () => {
    for (const [world, code] of [[CLOSED, "valves_too_closed"], [LOCKED, "valves_not_known"], [OPENING, "valves_opening"]] as [World, string][]) {
      const withOthers: World = { ...world, attributes: { call_reason: code, reasons: [code, "demand"] } };
      const { status } = liveView(inputsOf(withOthers));
      expect(status.held, code).toBeDefined();
      expect(status.detail, code).not.toContain(reasonsOf(code));
      expect(status.detail, code).toContain(reasonsOf("demand"));
      // The sentence itself is told once.
      expect(status.detail.split(status.held as string).length - 1, code).toBe(1);
    }
  });

  it("does not put the reason a boiler stands over it", () => {
    for (const world of [CLOSED, LOCKED, OPENING]) {
      const { status } = liveView(inputsOf({ ...world, calling: 2 }));
      expect(status.stands).toBeUndefined();
      for (const reason of ["below_threshold", "activation_delay", "boiler_fault", "valves_too_closed", "valves_not_known", "valves_opening"]) {
        expect(`${status.title} ${status.detail}`).not.toContain(callReasonOf(reason));
      }
    }
  });
});

// ------------------------------------------------------------------------ the burner, the flame

describe("the burner as it is seen", () => {
  it("keeps a lit flame for heating: the flame is a flame, the hold notwithstanding", () => {
    const burning: World = { ...CLOSED, flame: "on", ch: "on" };
    expect(liveView(inputsOf(burning)).status.heat).toBe("burning");
    expect(boilerNow(inputsOf(burning), true).burner).toBe("heating");
    expect(drawn(burning).words).toBe("burning · heating");
  });

  it("says nothing of the hold while the flame burns for hot water, and takes heat to no circuit", () => {
    for (const world of [CLOSED, LOCKED, OPENING]) {
      const hotWater: World = { ...world, flame: "on", dhw: "on", ch: "off" };
      const inputs = inputsOf(hotWater);
      expect(liveView(inputs).status.held).toBeUndefined();
      const now = boilerNow(inputs, true);
      expect(now.burner).toBe("hot_water");
      for (const circuit of now.circuits) expect(circuit.state, circuit.id).not.toBe("heat");
    }
  });

  it("does not tell a hold where the call reads on: heating goes on, whatever a stale reason says", () => {
    for (const reason of ["valves_too_closed", "valves_not_known", "valves_opening"]) {
      const world: World = { ...heldFor(reason), call: "on", control: "heating" };
      expect(heldLine(world), reason).toBeUndefined();
      expect(drawn(world).words, reason).not.toMatch(/heating waits|locked|once the valve/i);
    }
  });
});

// ------------------------------------------------------------------------------ the drawing

describe("the drawing's Boiler words", () => {
  it("say the hold in the drawing, in place of 'called, the burner is not lit' and of the pump's words", () => {
    const closed = drawn(CLOSED).words;
    const locked = drawn(LOCKED).words;
    const opening = drawn(OPENING).words;
    expect(closed).toMatch(/waits/i);
    expect(closed).toMatch(/valves/i);
    expect(locked).toMatch(/locked/i);
    expect(opening).toMatch(/once the valve is open/i);
    expect(new Set([closed, locked, opening]).size).toBe(3);
    for (const words of [closed, locked, opening]) {
      expect(words).not.toBe("called · the burner is not lit");
      expect(words).not.toBe("idle · the pump runs");
      expect(words).not.toBe("idle");
      expect(words).not.toMatch(NEVER);
      expect(words).not.toMatch(NO_CALL);
    }
  });

  it("say them in Polish, no raw key", () => {
    for (const world of [CLOSED, LOCKED, OPENING]) {
      const pl = drawn(world, "pl").words;
      expect(pl).not.toBe(drawn(world, "en").words);
      expect(pl).not.toMatch(NEVER);
      expect(pl).not.toBe("stoi · pompa pracuje");
    }
  });

  it("draw no flame and no circuit that takes heat", () => {
    for (const world of [CLOSED, LOCKED, OPENING]) {
      const view = drawn(world);
      expect(view.flame).toBe(false);
      expect(view.all).not.toMatch(/takes heat/);
    }
  });

  it("say nothing of a hold where the reason is another: the pump's words stand", () => {
    const text = drawn({ ...CLOSED, attributes: { call_reason: "no_demand" }, held: ["off", GUARD] });
    expect(text.words).toBe("idle · the pump runs");
  });

  it("draw without failing with every malformed 'Heating held' attribute", () => {
    for (const value of [null, "abc", Number.NaN, [], {}, 500, true, -1]) {
      for (const name of Object.keys(GUARD)) {
        expect(() => drawn(withHeld({ [name]: value })), `${name} ${String(value)}`).not.toThrow();
      }
    }
  });
});

// ------------------------------------------------------------ wrong, missing and mixed-up input

describe("wrong, missing and mixed-up input: a figure left out, never a guess", () => {
  const BAD: [string, unknown][] = [
    ["null", null],
    ["a text", "30"],
    ["a word", "abc"],
    ["empty text", ""],
    ["NaN", Number.NaN],
    ["Infinity", Number.POSITIVE_INFINITY],
    ["a flag", true],
    ["negative", -5],
    ["a list", [30]],
    ["an object", { value: 30 }],
    ["unavailable", "unavailable"],
  ];

  it("a sum that is no sum: no sum told, the sentence kept", () => {
    for (const [name, value] of BAD) {
      const world = withHeld({ openings_sum: value });
      const text = heldLine(world);
      expect(text, name).toMatch(/^Heating waits/);
      expect(text, name).not.toMatch(/openings together \d/);
      expect(text, name).not.toMatch(NEVER);
      expect(said(world), name).not.toMatch(NEVER);
    }
  });

  it("a sum needed that is no sum: no figure told at all", () => {
    for (const [name, value] of [...BAD, ["zero", 0] as [string, unknown]]) {
      const text = heldLine(withHeld({ start_above: value }));
      expect(text, name).toMatch(/^Heating waits/);
      expect(text, name).not.toMatch(/\d/);
      expect(text, name).not.toMatch(NEVER);
    }
  });

  it("the other attributes wrong: the sentence is as with the right ones, and nothing breaks", () => {
    for (const name of ["may_start", "stop_below", "openings_not_known", "reason"]) {
      for (const [label, value] of BAD) {
        const attributes = name === "reason" && value === "abc" ? { reason: value } : { [name]: value };
        const world = withHeld(attributes);
        expect(() => said(world), `${name} ${label}`).not.toThrow();
        const text = heldLine(world);
        if (name === "reason") continue;
        expect(text, `${name} ${label}`).toBe(WAITS);
      }
    }
  });

  it("each attribute missing: no crash, the sentence kept", () => {
    for (const name of Object.keys(GUARD)) {
      const world = withoutAttribute(name);
      expect(() => said(world), name).not.toThrow();
      expect(heldLine(world), name).toMatch(/^Heating waits/);
      expect(said(world), name).not.toMatch(NEVER);
    }
  });

  it("the sum at or above the sum needed contradicts 'too few open': no figures told", () => {
    for (const sum of [50, 80, 300]) {
      const text = heldLine(withHeld({ openings_sum: sum }));
      expect(text, String(sum)).toMatch(/^Heating waits/);
      expect(text, String(sum)).not.toMatch(/openings together \d+ %, \d+ % needed/);
    }
  });

  it("the attributes themselves of the wrong type: no crash, the plain sentence at most", () => {
    for (const attributes of ["on", 3, null, [], true]) {
      const world: World = { ...CLOSED, held: ["on", attributes as unknown as Record<string, unknown>] };
      expect(() => said(world)).not.toThrow();
      const text = heldLine(world);
      if (text !== undefined) expect(text).not.toMatch(/\d/);
      expect(said(world)).not.toMatch(NEVER);
    }
  });

  it("the sensor off, unavailable, unknown or missing while the reason says held: the sentence, no figures", () => {
    for (const held of [["off", GUARD], ["unavailable", GUARD], ["unknown", GUARD], ["", GUARD], ["gremlins", GUARD], null] as World["held"][]) {
      const text = heldLine({ ...CLOSED, held });
      expect(text, JSON.stringify(held)).toMatch(/^Heating waits/);
      expect(text, JSON.stringify(held)).not.toMatch(/\d/);
    }
  });

  it("the sensor's reason is another: the outdoor cut-off or the lock or nothing — no figures of this hold", () => {
    for (const reason of ["outdoor_cutoff", "valves_not_known", "valves_opening", "gremlins", null, 7]) {
      const text = heldLine(withHeld({ reason }));
      expect(text, String(reason)).toMatch(/^Heating waits/);
      expect(text, String(reason)).not.toMatch(/\d/);
    }
  });

  it("an unknown reason of a newer plugin: no hold told, no crash, no raw code", () => {
    for (const reason of ["valves_gremlins", "Valves_Too_Closed", "valves", "", "valves_too_closed ", null, 7, ["valves_too_closed"], {}]) {
      const world: World = { ...CLOSED, attributes: { call_reason: reason }, callAttributes: { call_reason: reason } };
      expect(() => said(world), String(reason)).not.toThrow();
      expect(heldLine(world), String(reason)).toBeUndefined();
      expect(said(world), String(reason)).not.toMatch(/Heating waits|Heating is locked|once the valve/);
      expect(drawn(world).words, String(reason)).toBe("idle · the pump runs");
    }
  });

  it("only Control state is picked, with no Heat call: the hold is told as well", () => {
    expect(heldLine({ ...CLOSED, call: null })).toBe(WAITS);
    expect(heldLine({ ...LOCKED, call: null })).toMatch(/^Heating is locked/);
    expect(heldLine({ ...OPENING, call: null })).toBe("Heating starts once the valve is open");
  });

  it("Control state unavailable or unknown, the Heat call's reason alone: no hold is told as if known", () => {
    for (const control of ["unavailable", "unknown"]) {
      const world: World = { ...CLOSED, control, attributes: {}, callAttributes: { call_reason: "valves_too_closed" } };
      expect(() => said(world)).not.toThrow();
      expect(said(world), control).not.toMatch(NEVER);
    }
  });

  it("the Heat call unavailable and no Control state: nothing told, no crash", () => {
    const world: World = { ...CLOSED, call: "unavailable", control: undefined, attributes: undefined };
    expect(() => said(world)).not.toThrow();
    expect(heldLine(world)).toBeUndefined();
  });

  it("the Heat call and Control state disagree: the Heat call's reason counts, as for the cut-off", () => {
    const world: World = { ...CLOSED, attributes: { call_reason: "no_demand" }, callAttributes: { call_reason: "valves_too_closed" } };
    expect(heldLine(world)).toBe(WAITS);
  });
});

// ------------------------------------------------------------------------------ a past moment

describe("a past moment", () => {
  it("has no attributes: the plain sentence, without the figures of today's sensor", () => {
    const past: World = { ...CLOSED, held: ["on", {}] };
    const text = heldLine(past, "en", true);
    expect(text).toBe("Heating waits: too few valves are open");
    expect(said(past, "en", true)).not.toMatch(NO_CALL);
    expect(said(past, "en", true)).not.toMatch(NEVER);
  });

  it("says the lock and the opening plainly, with no names and no figures", () => {
    expect(heldLine({ ...LOCKED, held: ["on", {}], lock: ["on", {}] }, "en", true)).toBe("Heating is locked: a valve cannot be read");
    expect(heldLine({ ...OPENING, held: null }, "en", true)).toBe("Heating starts once the valve is open");
  });

  it("says it with no sensor recorded at all, in Polish too", () => {
    const past: World = { ...CLOSED, held: null };
    expect(heldLine(past, "en", true)).toBe("Heating waits: too few valves are open");
    const pl = heldLine(past, "pl", true);
    expect(pl).toBeDefined();
    expect(pl).not.toMatch(/\d/);
    expect(pl).not.toMatch(NEVER);
  });

  it("says nothing where the recorded states hold no reason", () => {
    const text = heldLine({ ...CLOSED, attributes: {}, callAttributes: {} }, "en", true);
    expect(text).toBeUndefined();
  });

  it("draws the plain words too, and invents no flame", () => {
    const view = drawn({ ...CLOSED, held: null }, "en", true);
    expect(view.words).toMatch(/waits/i);
    expect(view.flame).toBe(false);
  });
});

// ------------------------------------------------------- a room too small to heat alone (W66)

// docs/en/development/plans/plan-w66-small-rooms.md, "Page": the reason `small_rooms_wait` in each
// place of the limit's others, and never a figure with it: "together 0 %" beside an open relay
// would puzzle.
describe("a room too small to heat alone waits for others", () => {
  const SMALL = heldFor("small_rooms_wait", ["on", { ...GUARD, reason: "small_rooms_wait", openings_sum: 0 }]);
  const LINE = {
    en: "Heating waits: a room too small to heat alone waits for other rooms",
    pl: "Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne",
  };
  const BOILER = {
    en: "heating waits · a small room waits for others",
    pl: "grzanie czeka · mały pokój czeka na inne",
  };

  it("is told in the status line and the drawing in the plan's words, with no figure", () => {
    for (const language of ["en", "pl"] as const) {
      expect(heldLine(SMALL, language)).toBe(LINE[language]);
      expect(drawn(SMALL, language).words).toBe(BOILER[language]);
      expect(said(SMALL, language)).not.toMatch(NEVER);
      expect(said(SMALL, language)).not.toMatch(NO_CALL);
      expect(said(SMALL, language)).not.toMatch(/%/);
    }
  });

  it("gives no figure whatever 'Heating held' holds: another sum, wrong ones, none, no sensor", () => {
    const sensors: World["held"][] = [
      ["on", { ...GUARD, reason: "small_rooms_wait", openings_sum: 48 }],
      ["on", { ...GUARD, reason: "small_rooms_wait", openings_sum: Number.NaN, start_above: "abc", stop_below: null }],
      ["on", { ...GUARD }], // the sensor already says too few open
      ["on", {}], ["off", GUARD], ["unavailable", {}], ["unknown", {}], null,
    ];
    for (const held of sensors) {
      expect(heldLine({ ...SMALL, held }), JSON.stringify(held)).toBe(LINE.en);
      expect(said({ ...SMALL, held }), JSON.stringify(held)).not.toMatch(NEVER);
    }
  });

  it("is a hold: no flame, no circuit that takes heat, not 'the burner is not lit' nor 'nothing calls'", () => {
    for (const calling of [0, 1, null]) {
      const inputs = inputsOf({ ...SMALL, calling });
      const now = boilerNow(inputs, true);
      expect(now.noRoomCalls, String(calling)).toBe(false);
      expect(now.stands, String(calling)).toBeNull();
      expect(now.burner, String(calling)).not.toBe("waiting");
      expect(now.heatingHeated, String(calling)).toBe(false);
      for (const circuit of now.circuits) expect(circuit.state, circuit.id).not.toBe("heat");
      expect(said({ ...SMALL, calling }), String(calling)).not.toMatch(NO_CALL);
    }
    expect(drawn(SMALL).flame).toBe(false);
    expect(drawn(SMALL).all).not.toMatch(/takes heat/);
  });

  it("is told once: control's own reason is not put beside it, another one is", () => {
    const { status } = liveView(inputsOf({ ...SMALL, attributes: { call_reason: "small_rooms_wait", reasons: ["small_rooms_wait", "demand"] } }));
    expect(status.held).toBe(LINE.en);
    expect(status.detail).not.toContain("A room too small to heat alone waits for other rooms");
    expect(status.detail).toContain(reasonsOf("demand"));
    expect(status.detail.split(LINE.en).length - 1).toBe(1);
  });

  it("is told by Control state alone too, and in a past moment", () => {
    expect(heldLine({ ...SMALL, call: null })).toBe(LINE.en);
    expect(heldLine({ ...SMALL, held: null }, "en", true)).toBe(LINE.en);
    expect(heldLine({ ...SMALL, held: null }, "pl", true)).toBe(LINE.pl);
  });

  it("is not told where the call reads on, or while the flame burns for hot water", () => {
    expect(heldLine({ ...SMALL, call: "on", control: "heating" })).toBeUndefined();
    expect(liveView(inputsOf({ ...SMALL, flame: "on", dhw: "on" })).status.held).toBeUndefined();
  });

  it("is no other word: a code nearly the same tells no hold", () => {
    for (const reason of ["small_rooms", "Small_Rooms_Wait", "small_rooms_wait ", ["small_rooms_wait"], {}]) {
      const world: World = { ...SMALL, attributes: { call_reason: reason }, callAttributes: { call_reason: reason } };
      expect(heldLine(world), JSON.stringify(reason)).toBeUndefined();
      expect(said(world), JSON.stringify(reason)).not.toMatch(/too small/);
    }
  });

  it("gives the helpers the reason and no figures", () => {
    const sensor = entity("binary_sensor.h", "on", { ...GUARD, reason: "small_rooms_wait", openings_sum: 20 });
    expect(valvesHeld("small_rooms_wait", sensor, undefined)).toMatchObject({ reason: "small_rooms_wait", sum: null, start: null, valves: [] });
    expect(valvesHeld("small_rooms_wait", undefined, undefined)).toMatchObject({ reason: "small_rooms_wait", sum: null, start: null });
    expect(valveGuard(sensor)?.reason).toBe("small_rooms_wait");
    expect(valveGuard(sensor)?.held).toBe(true);
    // Too few open by themselves, while the sensor already names the small room: no figures of its.
    expect(valvesHeld("valves_too_closed", sensor, undefined)).toMatchObject({ sum: null, start: null });
  });
});

// --------------------------------------------------------------------------- the plain helpers

describe("valves.ts: what the page reads of the plugin's words", () => {
  it("knows the reasons of the plugin's holds and no other word", () => {
    // W4: the least pause after heating is the plugin's other hold, told in the same places.
    // W9: so is that only valves held open for the boiler's pump would call.
    // W66: and a room too small to heat alone that waits for others.
    expect([...VALVE_REASONS].sort()).toEqual([
      "least_pause", "only_held_valves", "small_rooms_wait", "valves_not_known", "valves_opening", "valves_too_closed",
    ]);
    for (const code of VALVE_REASONS) expect(valveReason(code)).toBe(code);
    for (const wrong of ["outdoor_cutoff", "no_demand", "", "Valves_Too_Closed", null, undefined, 7, true, ["valves_opening"], {}]) {
      expect(valveReason(wrong), String(wrong)).toBeNull();
    }
  });

  it("names the texts of a list: non-blank, trimmed; a list that is none gives none", () => {
    expect(namesOf(["A", " B ", "", "  ", 3, null, {}, ["C"]])).toEqual(["A", "B"]);
    for (const wrong of [undefined, null, "A", 3, true, { 0: "A" }, []]) expect(namesOf(wrong)).toEqual([]);
  });

  it("shortens a list of names: up to three, then 'and N more'", () => {
    const t = (key: string, values?: Record<string, string>) => localize("en", key, values);
    expect(namesShort(t, [])).toBe("");
    expect(namesShort(t, ["A"])).toBe("A");
    expect(namesShort(t, ["A", "B", "C"])).toBe("A, B, C");
    expect(namesShort(t, ["A", "B", "C", "D"])).toBe("A, B, C and 1 more");
    expect(namesShort(t, ["A", "B", "C", "D", "E", "F", "G"])).toBe("A, B, C and 4 more");
  });

  it("'Heating held' is read only with a number for the sum to start from", () => {
    const sensor = (state: string, attributes: Record<string, unknown>) => entity("binary_sensor.h", state, attributes);
    expect(valveGuard(sensor("on", GUARD))).toMatchObject({ held: true, reason: "valves_too_closed", mayStart: false, start: 50, stop: 30, sum: 30, notKnown: 0 });
    expect(valveGuard(sensor("off", { start_above: 50 }))).toMatchObject({ held: false, reason: null, mayStart: null, stop: null, sum: null, notKnown: null });
    expect(valveGuard(sensor("unavailable", { start_above: 50 }))?.held).toBeNull();
    expect(valveGuard(sensor("unknown", { start_above: 50 }))?.held).toBeNull();
    expect(valveGuard(undefined)).toBeNull();
    for (const wrong of [undefined, null, "50", "abc", Number.NaN, Number.POSITIVE_INFINITY, true, -50, [50], { v: 50 }]) {
      expect(valveGuard(sensor("on", { ...GUARD, start_above: wrong })), String(wrong)).toBeNull();
    }
    const noStart = { ...GUARD };
    delete noStart.start_above;
    expect(valveGuard(sensor("on", noStart))).toBeNull();
    expect(valveGuard({ ...sensor("on", GUARD), attributes: null } as unknown as HassEntity)).toBeNull();
  });

  it("'Heating held' leaves a wrong figure out and keeps the others", () => {
    const sensor = (attributes: Record<string, unknown>) => entity("binary_sensor.h", "on", { start_above: 50, ...attributes });
    expect(valveGuard(sensor({ openings_sum: "30" }))?.sum).toBeNull();
    expect(valveGuard(sensor({ openings_sum: -1 }))?.sum).toBeNull();
    expect(valveGuard(sensor({ openings_sum: Number.NaN }))?.sum).toBeNull();
    expect(valveGuard(sensor({ stop_below: -1, openings_sum: 20 }))).toMatchObject({ stop: null, sum: 20 });
    expect(valveGuard(sensor({ openings_not_known: 1.5 }))?.notKnown).toBeNull();
    expect(valveGuard(sensor({ openings_not_known: -1 }))?.notKnown).toBeNull();
    expect(valveGuard(sensor({ openings_not_known: "2" }))?.notKnown).toBeNull();
    expect(valveGuard(sensor({ openings_not_known: 3 }))?.notKnown).toBe(3);
    expect(valveGuard(sensor({ may_start: "true" }))?.mayStart).toBeNull();
    expect(valveGuard(sensor({ may_start: true }))?.mayStart).toBe(true);
    expect(valveGuard(sensor({ reason: "valves_opening" }))?.reason).toBeNull();
    expect(valveGuard(sensor({ reason: "outdoor_cutoff" }))?.reason).toBe("outdoor_cutoff");
  });

  it("the lock's names only while the alarm is on", () => {
    const alarm = (state: string, attributes: unknown) => entity("binary_sensor.l", state, attributes as Record<string, unknown>);
    expect(valveLock(alarm("on", { rooms: ["R"], valves: ["V"], circuits: ["C"] }))).toEqual({ rooms: ["R"], valves: ["V"], circuits: ["C"] });
    expect(valveLock(alarm("on", { rooms: ["R"] }))).toEqual({ rooms: ["R"], valves: [], circuits: [] });
    for (const state of ["off", "unavailable", "unknown", ""]) expect(valveLock(alarm(state, { valves: ["V"] })), state).toBeNull();
    expect(valveLock(undefined)).toBeNull();
    expect(valveLock(alarm("on", null))).toBeNull();
    expect(valveLock(alarm("on", "text"))).toBeNull();
    expect(valveLock(alarm("on", { rooms: 5, valves: "V", circuits: { 0: "C" } }))).toEqual({ rooms: [], valves: [], circuits: [] });
  });

  it("'valvesHeld' tells the figures only for the reason the sensor itself holds, below the sum needed", () => {
    const held = (state: string, attributes: Record<string, unknown>) => entity("binary_sensor.h", state, attributes);
    expect(valvesHeld("valves_too_closed", held("on", GUARD), undefined)).toEqual({ reason: "valves_too_closed", sum: 30, start: 50, valves: [] });
    expect(valvesHeld("valves_too_closed", held("off", GUARD), undefined)).toEqual({ reason: "valves_too_closed", sum: null, start: null, valves: [] });
    expect(valvesHeld("valves_too_closed", undefined, undefined)).toEqual({ reason: "valves_too_closed", sum: null, start: null, valves: [] });
    expect(valvesHeld("valves_too_closed", held("on", { ...GUARD, reason: "valves_not_known" }), undefined)?.sum).toBeNull();
    expect(valvesHeld("valves_too_closed", held("on", { ...GUARD, openings_sum: 70 }), undefined)?.sum).toBeNull();
    expect(valvesHeld("valves_opening", held("on", GUARD), undefined)).toEqual({ reason: "valves_opening", sum: null, start: null, valves: [] });
    expect(valvesHeld("outdoor_cutoff", held("on", GUARD), undefined)).toBeNull();
    expect(valvesHeld(undefined, held("on", GUARD), undefined)).toBeNull();
    expect(valvesHeld("valves_not_known", undefined, entity("binary_sensor.l", "on", { valves: ["V"] }))?.valves).toEqual(["V"]);
    expect(valvesHeld("valves_not_known", undefined, entity("binary_sensor.l", "off", { valves: ["V"] }))?.valves).toEqual([]);
  });

  it("the lock's lines: rooms, valves and circuits, one line each, only for the lock's alarm", () => {
    const t = (key: string, values?: Record<string, string>) => localize("en", key, values);
    const states = { "binary_sensor.l": entity("binary_sensor.l", "on", { rooms: ["R1", "R2"], valves: ["V1"], circuits: ["C1", "C2", "C3", "C4"] }) };
    const lines = valveLockLines(t, states, LOCK_ALARM, "binary_sensor.l");
    expect(lines).toEqual([
      "Rooms it is about: R1, R2",
      "Valves that cannot be read: V1",
      "Circuits whose way cannot be read: C1, C2, C3, C4",
    ]);
    expect(valveLockLines(t, states, "alarm_low_flow", "binary_sensor.l")).toEqual([]);
    expect(valveLockLines(t, states, "", "binary_sensor.l")).toEqual([]);
    expect(valveLockLines(t, states, LOCK_ALARM, null)).toEqual([]);
    expect(valveLockLines(t, states, LOCK_ALARM, undefined)).toEqual([]);
    expect(valveLockLines(t, states, LOCK_ALARM, "binary_sensor.gone")).toEqual([]);
    const off = { "binary_sensor.l": entity("binary_sensor.l", "off", { rooms: ["R1"] }) };
    expect(valveLockLines(t, off, LOCK_ALARM, "binary_sensor.l")).toEqual([]);
    const partial = { "binary_sensor.l": entity("binary_sensor.l", "on", { rooms: [], valves: ["V1"], circuits: 3 }) };
    expect(valveLockLines(t, partial, LOCK_ALARM, "binary_sensor.l")).toEqual(["Valves that cannot be read: V1"]);
    const bare = { "binary_sensor.l": entity("binary_sensor.l", "on", {}) };
    expect(valveLockLines(t, bare, LOCK_ALARM, "binary_sensor.l")).toEqual([]);
  });
});

// ------------------------------------------------- a past moment, through `statesAt` itself

// "Heating held" and the lock's alarm are not in the timeline: a past moment, read through
// `statesAt`, would show their present state. The sentence of the hold is told from the recorded
// reason alone then: no sum, no start sum, no valve names of today.
describe("a past moment through statesAt: none of today's figures and names", () => {
  const RECORDED_ONLY = [ENTITIES.heating_held, ENTITIES.alarm_valves_not_known];

  /** The states at a past moment: what the recorder kept of `then`, everything else as `today` has it. */
  function pastInputs(then: World, today: World, language = "en"): LiveInputs {
    const history: History = {};
    for (const s of statesOf(then)) {
      if (RECORDED_ONLY.includes(s.entity_id)) continue; // the recorder keeps neither
      history[s.entity_id] = [{ t: 1000, state: s.state, attributes: s.attributes }];
    }
    const now = Object.fromEntries(statesOf(today).map((s) => [s.entity_id, s]));
    return { ...inputsOf(then, language, true), states: statesAt(history, 2000, now) };
  }

  /** Today: the limit holds with figures and names of its own, the call on. */
  const TODAY_CLOSED: World = {
    ...CLOSED, call: "on", control: "heating", attributes: { call_reason: "heating" },
    held: ["on", { ...GUARD, openings_sum: 12, start_above: 77, stop_below: 66 }],
  };
  const TODAY_LOCKED: World = {
    ...LOCKED,
    held: ["on", { ...GUARD, reason: "valves_not_known", openings_not_known: 0, start_above: 77 }],
    lock: ["on", { valves: ["Today valve"], rooms: ["Today room"], circuits: ["Today circuit"] }],
  };
  const THEN_CLOSED: World = { ...CLOSED, held: null, lock: null };
  const THEN_LOCKED: World = { ...LOCKED, held: null, lock: null };
  const THEN_OPENING: World = { ...OPENING, held: null, lock: null };

  const told = (inputs: LiveInputs) => {
    const { status } = liveView(inputs);
    const view = schematicView(inputs);
    return { held: status.held, detail: status.detail, drawing: view.labels.map((l) => l.text).join(" | "), now: boilerNow(inputs, false) };
  };

  it("tells the plain sentence of too few valves, with none of today's sums", () => {
    const shown = told(pastInputs(THEN_CLOSED, TODAY_CLOSED));
    expect(shown.held).toBe("Heating waits: too few valves are open");
    expect(`${shown.held} ${shown.detail} ${shown.drawing}`).not.toMatch(/\b(12|77|66)\b/);
    expect(shown.now.valves).toEqual({ reason: "valves_too_closed", sum: null, start: null, valves: [] });
  });

  it("tells the plain sentence of a lock, with none of today's valve names and not 'cannot tell'", () => {
    const shown = told(pastInputs(THEN_LOCKED, TODAY_LOCKED));
    expect(shown.held).toBe("Heating is locked: a valve cannot be read");
    expect(`${shown.held} ${shown.detail} ${shown.drawing}`).not.toMatch(/Today/);
    expect(shown.now.valves?.valves).toEqual([]);
    expect(shown.now.valves?.notKnown).toBeUndefined();
  });

  it("tells the valve still opening as it was recorded", () => {
    const shown = told(pastInputs(THEN_OPENING, { ...TODAY_CLOSED, held: ["on", { ...GUARD, openings_sum: 12 }] }));
    expect(shown.held).toBe("Heating starts once the valve is open");
  });

  it("tells a small room's wait of then, with none of today's sums (W66)", () => {
    const then: World = { ...heldFor("small_rooms_wait"), held: null, lock: null };
    const shown = told(pastInputs(then, TODAY_CLOSED));
    expect(shown.held).toBe("Heating waits: a room too small to heat alone waits for other rooms");
    expect(`${shown.held} ${shown.detail} ${shown.drawing}`).not.toMatch(/\b(12|77|66)\b/);
  });

  it("tells the same in Polish", () => {
    const closed = told(pastInputs(THEN_CLOSED, TODAY_CLOSED, "pl"));
    expect(closed.held).toBe(heldLine({ ...THEN_CLOSED }, "pl", true));
    expect(`${closed.held} ${closed.drawing}`).not.toMatch(/\b(12|77)\b/);
    const locked = told(pastInputs(THEN_LOCKED, TODAY_LOCKED, "pl"));
    expect(locked.held).not.toMatch(/Today/);
    expect(locked.held).toBe(heldLine({ ...THEN_LOCKED }, "pl", true));
  });

  it("says nothing of a hold that today has but the recorder's reason of then does not", () => {
    const quiet: World = { ...CLOSED, call: "off", attributes: { call_reason: "no_demand" }, held: null, lock: null };
    const shown = told(pastInputs(quiet, TODAY_CLOSED));
    expect(shown.held).toBeUndefined();
    expect(shown.now.valves).toBeNull();
  });

  it("says the figures of today when the page shows the present, with the same states", () => {
    const today: World = { ...TODAY_CLOSED, call: "off", control: "idle", attributes: { call_reason: "valves_too_closed" } };
    expect(liveView(inputsOf(today)).status.held).toBe("Heating waits: openings together 12 %, 77 % needed to start");
  });
});

// ------------------------------------------- a lock with no valve that cannot be read (count 0)

describe("a lock with a count of valves not read of 0: the plugin cannot tell whether a valve is open", () => {
  const UNREAD_EN = "Heating is locked: the plugin cannot tell whether a valve is open";
  const lockWith = (count: unknown, lock: World["lock"] = null): World => {
    const attributes: Record<string, unknown> = { ...GUARD, reason: "valves_not_known" };
    if (count === undefined) delete attributes.openings_not_known;
    else attributes.openings_not_known = count;
    return { ...LOCKED, held: ["on", attributes], lock };
  };

  it("is said by a plain head that never tells its opening, and by a circuit whose way cannot be read", () => {
    // The lock's alarm names no valve: a head and a circuit's way are not "a valve that cannot be read".
    for (const lock of [null, ["on", { valves: [], rooms: ["Room A"], circuits: [] }], ["on", { valves: [], rooms: [], circuits: ["A"] }]] as World["lock"][]) {
      expect(heldLine(lockWith(0, lock)), JSON.stringify(lock)).toBe(UNREAD_EN);
    }
  });

  it("is said in Polish, apart from the other sentence", () => {
    const pl = heldLine(lockWith(0), "pl");
    expect(pl).toBe(localize("pl", "status.valves_locked_unread"));
    expect(pl).not.toBe(heldLine(lockWith(2), "pl"));
    expect(pl).not.toMatch(NEVER);
  });

  it("keeps 'a valve cannot be read' for one valve and for many, and where the count is not told", () => {
    for (const count of [1, 2, 9]) {
      expect(heldLine(lockWith(count)), String(count)).toBe("Heating is locked: a valve cannot be read");
    }
    for (const count of [undefined, null, "0", "abc", "", Number.NaN, Number.POSITIVE_INFINITY, -1, 0.5, true, false, [0], { n: 0 }]) {
      expect(heldLine(lockWith(count)), JSON.stringify(count)).toBe("Heating is locked: a valve cannot be read");
    }
  });

  it("names the valves where the alarm names them, whatever the count", () => {
    const named = heldLine(lockWith(0, ["on", { valves: ["Valve A"] }]));
    expect(named).toContain("Valve A");
    expect(named).not.toMatch(NEVER);
  });

  it("leaves the count out where 'Heating held' is not on with the lock's own reason", () => {
    for (const held of [["off", { ...GUARD, reason: "valves_not_known", openings_not_known: 0 }], ["on", { ...GUARD, reason: "valves_too_closed", openings_not_known: 0 }], ["unavailable", {}]] as World["held"][]) {
      expect(heldLine({ ...LOCKED, held, lock: null }), JSON.stringify(held)).toBe("Heating is locked: a valve cannot be read");
    }
    expect(heldLine({ ...LOCKED, held: null, lock: null })).toBe("Heating is locked: a valve cannot be read");
  });

  it("keeps the drawing's short words", () => {
    expect(drawn(lockWith(0)).words).toBe(drawn(lockWith(2)).words);
    expect(drawn(lockWith(0)).words).toMatch(/locked/i);
  });

  it("tells the count in valvesHeld only for the lock, only from an 'on' sensor of that reason, whole and not below 0", () => {
    const held = (state: string, attributes: Record<string, unknown>) => entity("binary_sensor.h", state, attributes);
    const lock = { ...GUARD, reason: "valves_not_known" };
    expect(valvesHeld("valves_not_known", held("on", { ...lock, openings_not_known: 0 }), undefined)?.notKnown).toBe(0);
    expect(valvesHeld("valves_not_known", held("on", { ...lock, openings_not_known: 3 }), undefined)?.notKnown).toBe(3);
    for (const wrong of [undefined, null, "1", -1, 1.5, Number.NaN, true]) {
      expect(valvesHeld("valves_not_known", held("on", { ...lock, openings_not_known: wrong }), undefined)?.notKnown, String(wrong)).toBeUndefined();
    }
    expect(valvesHeld("valves_not_known", held("off", { ...lock, openings_not_known: 0 }), undefined)?.notKnown).toBeUndefined();
    expect(valvesHeld("valves_too_closed", held("on", GUARD), undefined)?.notKnown).toBeUndefined();
    expect(valvesHeld("valves_opening", held("on", GUARD), undefined)?.notKnown).toBeUndefined();
  });
});

describe("the Heat call's reason as the call is read (heatCallReason)", () => {
  const call = (state: string, call_reason: unknown) => entity("binary_sensor.c", state, { call_reason });
  const control = (call_reason: unknown) => entity("sensor.s", "idle", { call_reason });

  it("takes the Heat call's where it reads on or off, else Control state's", () => {
    expect(heatCallReason(call("off", "a"), control("b"))).toBe("a");
    expect(heatCallReason(call("on", "a"), control("b"))).toBe("a");
    for (const state of ["unavailable", "unknown", "", "gremlins"]) expect(heatCallReason(call(state, "a"), control("b")), state).toBe("b");
    expect(heatCallReason(undefined, control("b"))).toBe("b");
    expect(heatCallReason(call("off", "a"), undefined)).toBe("a");
  });

  it("gives none where neither entity is there or holds no attributes", () => {
    expect(heatCallReason(undefined, undefined)).toBeUndefined();
    expect(heatCallReason(entity("b", "off", {}), undefined)).toBeUndefined();
    expect(heatCallReason({ ...call("off", "a"), attributes: null } as unknown as HassEntity, undefined)).toBeUndefined();
  });
});
