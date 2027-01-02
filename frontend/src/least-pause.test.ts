// @vitest-environment happy-dom
// W4 (docs/en/development/plans/plan-w61-enough-flow.md, R15 to R20; the contract
// research/2026-12-31-plan-w61/contract-pause.md, B): the least pause after heating on the Overview
// and the Status tab — the reason `least_pause` in the status line, in Boiler now and in the
// drawing, and the card "Open valves" saying the pause holds instead. Written from the plan and the
// contract, not from the code.
//
// What the plugin gives: the Heat call's and Control state's `call_reason` `least_pause` (the
// plugin's other hold, told where the limit of open valves is told) and "Heating held"'s `reason`
// `least_pause`. The page says one sentence, with no figure of the valves: the pause is no sum.
// The reason is not told twice, never "VT does not call" beside it; a reason the page does not know
// is no hold; a past moment keeps the plain sentence.
import { describe, expect, it } from "vitest";
import integrationEn from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import integrationPl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { boilerNow, heatStateOf } from "./boiler-now";
import { liveView, type LiveInputs } from "./live";
import { localize } from "./localize";
import { schematicView } from "./schematic";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";
import { VALVE_REASONS, valveGuard, valveReason, valvesHeld } from "./valves";

function entity(entity_id: string, state: string, attributes: unknown = {}): HassEntity {
  return { entity_id, state, attributes, last_changed: "", last_updated: "" } as unknown as HassEntity;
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
  ],
  signals: SIGNALS,
  weather: null,
  entities: ENTITIES,
  curve: null,
  short_burn_min: 10,
};

/** "Heating held" with the limit of open valves on beside the pause: 30 % of 50 % needed. */
const GUARD: Record<string, unknown> = {
  reason: "least_pause",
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
  held?: [string, unknown] | null;
  calling?: number | null;
}

/** Control holds heating off for `reason`, the burner out, the pump on. */
function heldFor(reason: string, held: World["held"] = ["on", { ...GUARD, reason }]): World {
  return {
    flame: "off", dhw: "off", ch: "off", pump: "on", call: "off", control: "idle",
    attributes: { call_reason: reason, reasons: [reason] },
    held,
  };
}

const PAUSE = heldFor("least_pause");
const CLOSED = heldFor("valves_too_closed");

function statesOf(world: World): HassEntity[] {
  const out: HassEntity[] = [];
  const put = (id: string, state: string | null | undefined, attributes: unknown = {}) => {
    if (typeof state === "string") out.push(entity(id, state, attributes));
  };
  put(SIGNALS.flame, world.flame);
  put(SIGNALS.dhw_active, world.dhw);
  put(SIGNALS.ch_active, world.ch);
  put(SIGNALS.pump_running, world.pump);
  put(ENTITIES.boiler_called, world.call, world.callAttributes ?? { call_reason: world.attributes?.call_reason });
  put(ENTITIES.control_state, world.control, world.attributes);
  if (world.held) put(ENTITIES.heating_held, world.held[0], world.held[1]);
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

/** What no text may carry: a figure that is none, a raw key or a code. */
const NEVER =
  /NaN|undefined|null|\[object|Infinity|\b(status|journal|schematic|checks)\.[a-z_]+|\b(valves_(too_closed|not_known|opening)|least_pause)\b|\(\)/;
/** What must never stand beside a hold: VT does not call, nothing calls. */
const NO_CALL = /VT does not call|no demand|Nothing calls|no room calls|VT's central boiler does not/i;

const SENTENCE = localize("en", "status.least_pause");

// ------------------------------------------------------------------------ what valves.ts reads

describe("valves.ts: the least pause among the plugin's holds", () => {
  it("knows `least_pause` first among the reasons, in the order of 'Who wins'", () => {
    expect(VALVE_REASONS[0]).toBe("least_pause");
    expect(valveReason("least_pause")).toBe("least_pause");
    expect([...VALVE_REASONS].sort()).toContain("least_pause");
  });

  it("takes no other spelling for it", () => {
    for (const wrong of ["pause", "least-pause", "Least_Pause", "least_pause ", " least_pause", "least_pauses", "", null, undefined, 7, true, ["least_pause"], {}]) {
      expect(valveReason(wrong), String(wrong)).toBeNull();
    }
  });

  it("reads `least_pause` as the reason of 'Heating held' where the limit is on beside it", () => {
    const guard = valveGuard(entity("binary_sensor.h", "on", GUARD));
    expect(guard?.reason).toBe("least_pause");
    expect(guard?.held).toBe(true);
  });

  it("reads another spelling of it as no reason, not as a pause", () => {
    for (const reason of ["pause", "Least_Pause", "least_pauses", "", 3, null, ["least_pause"]]) {
      expect(valveGuard(entity("binary_sensor.h", "on", { ...GUARD, reason }))?.reason, String(reason)).toBeNull();
    }
  });

  it("tells the pause with no figure of the valves, whatever the sensor holds", () => {
    expect(valvesHeld("least_pause", undefined, undefined)).toEqual({ reason: "least_pause", sum: null, start: null, valves: [] });
    const held = entity("binary_sensor.h", "on", { ...GUARD, openings_sum: 10 });
    expect(valvesHeld("least_pause", held, undefined)).toEqual({ reason: "least_pause", sum: null, start: null, valves: [] });
    const lock = entity("binary_sensor.l", "on", { valves: ["Valve A"] });
    expect(valvesHeld("least_pause", held, lock)?.valves).toEqual([]);
  });

  it("tells no figure of the sum for the limit where the sensor says the pause holds", () => {
    const held = entity("binary_sensor.h", "on", GUARD);
    const told = valvesHeld("valves_too_closed", held, undefined);
    expect(told?.sum).toBeNull();
    expect(told?.start).toBeNull();
  });
});

// ------------------------------------------------------------------------------ the status line

describe("the least pause: the status line", () => {
  it("says heating waits for the least pause, with no figure and not that VT does not call", () => {
    const line = heldLine(PAUSE);
    expect(line).toBe(SENTENCE);
    expect(line).toMatch(/least pause/i);
    expect(line).toMatch(/waits/i);
    expect(line).not.toMatch(/\d/);
    expect(said(PAUSE)).toContain(SENTENCE);
    expect(said(PAUSE)).not.toMatch(NEVER);
    expect(said(PAUSE)).not.toMatch(NO_CALL);
  });

  it("says it with VT calling and the burner out, not that the burner waits", () => {
    const inputs = inputsOf(PAUSE);
    const { status } = liveView(inputs);
    expect(status.stands).toBeUndefined();
    expect(["burning", "called", "called_unknown"]).not.toContain(status.heat);
    expect(said(PAUSE)).not.toMatch(/burner is not lit/i);
    expect(said(PAUSE)).not.toMatch(/Called for heat/i);
    const now = boilerNow(inputs, true);
    expect(now.noRoomCalls).toBe(false);
    expect(now.burner).not.toBe("waiting");
    expect(heatStateOf(now)).not.toBe("burning");
  });

  it("is a sentence of its own: not the limit's, the lock's or the opening's", () => {
    const sentences = [PAUSE, CLOSED, heldFor("valves_not_known"), heldFor("valves_opening")].map((world) => heldLine(world));
    expect(new Set(sentences).size).toBe(4);
    expect(heldLine(PAUSE)).not.toMatch(/valves/i);
  });

  it("says it with a room calling, with none, and with Calling for heat missing", () => {
    for (const calling of [0, 2, null]) {
      const text = said({ ...PAUSE, calling });
      expect(text, String(calling)).toContain(SENTENCE);
      expect(text, String(calling)).not.toMatch(NO_CALL);
      expect(boilerNow(inputsOf({ ...PAUSE, calling }), true).noRoomCalls, String(calling)).toBe(false);
    }
  });

  it("says it whether the limit of open valves is on beside it or off (no 'Heating held' at all)", () => {
    expect(heldLine({ ...PAUSE, held: null })).toBe(SENTENCE);
    expect(heldLine({ ...PAUSE, held: ["on", { reason: "least_pause", may_start: false }] })).toBe(SENTENCE);
    for (const state of ["off", "unavailable", "unknown", ""]) {
      expect(heldLine({ ...PAUSE, held: [state, GUARD] }), state).toBe(SENTENCE);
    }
  });

  it("tells the pause's sentence and none of the limit's figures, with the limit on and below its sum", () => {
    const world = heldFor("least_pause", ["on", { ...GUARD, reason: "valves_too_closed", openings_sum: 10 }]);
    expect(heldLine(world)).toBe(SENTENCE);
    expect(said(world)).not.toMatch(/openings together/);
  });

  it("goes first where the sensor names the limit and the call names the pause: the upper row is shown", () => {
    const world: World = { ...PAUSE, held: ["on", { ...GUARD, reason: "valves_too_closed" }] };
    expect(heldLine(world)).toBe(SENTENCE);
  });

  it("tells the limit's plain sentence, with no figure, where the sensor names the pause and the call the limit", () => {
    const world: World = { ...CLOSED, held: ["on", { ...GUARD, reason: "least_pause" }] };
    const text = heldLine(world);
    expect(text).toMatch(/^Heating waits/);
    expect(text).not.toMatch(/\d/);
    expect(text).not.toMatch(NEVER);
  });

  it("says it in Polish, in plain words, with no raw key", () => {
    const pl = heldLine(PAUSE, "pl");
    expect(pl).toBeDefined();
    expect(pl).not.toBe(SENTENCE);
    expect(pl).toMatch(/przerw/i);
    expect(pl).toMatch(/czeka/i);
    expect(said(PAUSE, "pl")).not.toMatch(NEVER);
    expect(said(PAUSE, "pl")).not.toMatch(NO_CALL);
  });

  it("does not repeat the control reason beside its sentence, and keeps the other reasons", () => {
    const withOthers: World = { ...PAUSE, attributes: { call_reason: "least_pause", reasons: ["least_pause", "demand"] } };
    const { status } = liveView(inputsOf(withOthers));
    expect(status.held).toBeDefined();
    expect(status.detail).not.toContain(reasonsOf("least_pause"));
    expect(status.detail).toContain(reasonsOf("demand"));
    expect(status.detail.split(status.held as string).length - 1).toBe(1);
  });

  it("does not put the reason of a boiler that stands over it", () => {
    const { status } = liveView(inputsOf({ ...PAUSE, calling: 2 }));
    expect(status.stands).toBeUndefined();
    // The plugin's own words for the reason exist in the integration's texts: what is not said twice.
    expect(reasonsOf("least_pause")).not.toBe("");
    expect(callReasonOf("least_pause")).not.toBe("");
    for (const reason of ["below_threshold", "activation_delay", "boiler_fault", "least_pause"]) {
      expect(`${status.title} ${status.detail}`).not.toContain(callReasonOf(reason));
    }
  });

  it("keeps a lit flame for heating: the pause never stops a burn, whatever a stale reason says", () => {
    const burning: World = { ...PAUSE, flame: "on", ch: "on" };
    expect(liveView(inputsOf(burning)).status.heat).toBe("burning");
    expect(boilerNow(inputsOf(burning), true).burner).toBe("heating");
    expect(drawn(burning).words).toBe("burning · heating");
  });

  it("says nothing of the pause while the flame burns for hot water, and takes heat to no circuit", () => {
    const hotWater: World = { ...PAUSE, flame: "on", dhw: "on", ch: "off" };
    const inputs = inputsOf(hotWater);
    expect(liveView(inputs).status.held).toBeUndefined();
    const now = boilerNow(inputs, true);
    expect(now.burner).toBe("hot_water");
    for (const circuit of now.circuits) expect(circuit.state, circuit.id).not.toBe("heat");
  });

  it("does not tell a hold where the call reads on: heating goes on, whatever a stale reason says", () => {
    const world: World = { ...PAUSE, call: "on", control: "heating" };
    expect(heldLine(world)).toBeUndefined();
    expect(drawn(world).words).not.toMatch(/waits|least pause/i);
  });
});

// ----------------------------------------------------------------------------------- Boiler now

describe("the least pause: Boiler now", () => {
  it("carries the reason with no figure of the valves", () => {
    const now = boilerNow(inputsOf(PAUSE), true);
    expect(now.valves).toEqual({ reason: "least_pause", sum: null, start: null, valves: [] });
  });

  it("takes heat to no circuit", () => {
    const now = boilerNow(inputsOf(PAUSE), true);
    expect(now.heatingHeated).toBe(false);
    expect(now.tankHeated).toBe(false);
    for (const circuit of now.circuits) {
      expect(circuit.state, circuit.id).not.toBe("heat");
      expect(circuit.heated, circuit.id).toBe(false);
    }
  });

  it("carries no valves where the reason is not the plugin's", () => {
    expect(boilerNow(inputsOf({ ...PAUSE, attributes: { call_reason: "no_demand" }, callAttributes: { call_reason: "no_demand" } }), true).valves).toBeNull();
  });
});

// --------------------------------------------------------------------------------- the drawing

describe("the least pause: the drawing's Boiler words", () => {
  it("say heating waits for the least pause, in place of 'called, the burner is not lit' and of the pump's words", () => {
    const words = drawn(PAUSE).words;
    expect(words).toMatch(/waits/i);
    expect(words).toMatch(/least pause/i);
    expect(words).not.toBe("called · the burner is not lit");
    expect(words).not.toBe("idle · the pump runs");
    expect(words).not.toMatch(NEVER);
    expect(words).not.toMatch(NO_CALL);
    expect(words).not.toBe(drawn(CLOSED).words);
  });

  it("say it in Polish, no raw key", () => {
    const pl = drawn(PAUSE, "pl").words;
    expect(pl).not.toBe(drawn(PAUSE, "en").words);
    expect(pl).toMatch(/przerw/i);
    expect(pl).not.toMatch(NEVER);
    expect(pl).not.toBe("stoi · pompa pracuje");
  });

  it("draw no flame and no circuit that takes heat", () => {
    const view = drawn(PAUSE);
    expect(view.flame).toBe(false);
    expect(view.all).not.toMatch(/takes heat/);
  });

  it("draw the plain words at a past moment, and invent no flame", () => {
    const view = drawn({ ...PAUSE, held: null }, "en", true);
    expect(view.words).toMatch(/least pause/i);
    expect(view.flame).toBe(false);
  });

  it("say nothing of the pause where the reason is another: the pump's words stand", () => {
    const text = drawn({ ...PAUSE, attributes: { call_reason: "no_demand" }, held: ["off", GUARD] });
    expect(text.words).toBe("idle · the pump runs");
  });
});

// -------------------------------------------------------------------- wrong, missing, mixed up

describe("the least pause: wrong, missing and mixed-up input", () => {
  it("an unknown reason of a newer plugin, or a near miss of the pause's: no hold told, no crash, no raw code", () => {
    for (const reason of ["least_pauses", "Least_Pause", "least-pause", "pause", "least_pause ", "", null, 7, ["least_pause"], {}]) {
      const world: World = { ...PAUSE, attributes: { call_reason: reason }, callAttributes: { call_reason: reason } };
      expect(() => said(world), String(reason)).not.toThrow();
      expect(heldLine(world), String(reason)).toBeUndefined();
      expect(said(world), String(reason)).not.toMatch(/least pause/i);
      expect(drawn(world).words, String(reason)).toBe("idle · the pump runs");
    }
  });

  it("only Control state is picked, with no Heat call: the pause is told as well", () => {
    expect(heldLine({ ...PAUSE, call: null })).toBe(SENTENCE);
  });

  it("Control state unavailable or unknown, the Heat call's reason alone: no crash, no junk", () => {
    for (const control of ["unavailable", "unknown"]) {
      const world: World = { ...PAUSE, control, attributes: {}, callAttributes: { call_reason: "least_pause" } };
      expect(() => said(world)).not.toThrow();
      expect(said(world), control).not.toMatch(NEVER);
    }
  });

  it("the Heat call unavailable and no Control state: nothing told, no crash", () => {
    const world: World = { ...PAUSE, call: "unavailable", control: undefined, attributes: undefined };
    expect(() => said(world)).not.toThrow();
    expect(heldLine(world)).toBeUndefined();
  });

  it("the Heat call and Control state disagree: the Heat call's reason counts, as for the limit", () => {
    const world: World = { ...PAUSE, attributes: { call_reason: "no_demand" }, callAttributes: { call_reason: "least_pause" } };
    expect(heldLine(world)).toBe(SENTENCE);
  });

  it("every malformed attribute of 'Heating held' leaves the sentence as it is and breaks nothing", () => {
    for (const value of [null, "abc", Number.NaN, [], {}, 500, true, -1]) {
      for (const name of Object.keys(GUARD)) {
        const world: World = { ...PAUSE, held: ["on", { ...GUARD, [name]: value }] };
        expect(() => said(world), `${name} ${String(value)}`).not.toThrow();
        expect(() => drawn(world), `${name} ${String(value)}`).not.toThrow();
        expect(said(world), `${name} ${String(value)}`).not.toMatch(NEVER);
      }
    }
  });

  it("'Heating held' with attributes of the wrong type: no crash", () => {
    for (const attributes of ["on", 3, null, [], true]) {
      const world: World = { ...PAUSE, held: ["on", attributes] };
      expect(() => said(world)).not.toThrow();
      expect(said(world)).not.toMatch(NEVER);
    }
  });
});

// -------------------------------------------------------------------------------- a past moment

describe("the least pause: a past moment", () => {
  it("has no attributes: the same sentence, never a figure of today's sensor", () => {
    const past: World = { ...PAUSE, held: ["on", {}] };
    expect(heldLine(past, "en", true)).toBe(SENTENCE);
    expect(said(past, "en", true)).not.toMatch(NO_CALL);
    expect(said(past, "en", true)).not.toMatch(NEVER);
  });

  it("says it with no sensor recorded at all, in Polish too", () => {
    const past: World = { ...PAUSE, held: null };
    expect(heldLine(past, "en", true)).toBe(SENTENCE);
    const pl = heldLine(past, "pl", true);
    expect(pl).toBeDefined();
    expect(pl).toMatch(/przerw/i);
    expect(pl).not.toMatch(NEVER);
  });

  it("says nothing where the recorded states hold no reason", () => {
    expect(heldLine({ ...PAUSE, attributes: {}, callAttributes: {} }, "en", true)).toBeUndefined();
  });
});

// ------------------------------------------------------------------------------------- the card

const CONTROL = "sensor.control_state";
const HELD = "binary_sensor.heating_held";
const CALL = "binary_sensor.heat_call";

function textsOf(tree: unknown): (key: string) => string {
  return (key) => {
    let node: unknown = tree;
    for (const part of key.split(".").slice(2)) {
      if (typeof node !== "object" || node === null) return "";
      node = (node as Record<string, unknown>)[part];
    }
    return typeof node === "string" ? node : "";
  };
}
const TEXTS = { en: textsOf(integrationEn), pl: textsOf(integrationPl) };
const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const words = (key: string, language = "en") => localize(language, `checks.${key}`);

/** The Status tab with "Heating held" in `state` and `attributes`, the Heat call asking for
 * `asked`; the valves' card as drawn. */
async function card(attributes: unknown, state = "on", asked: unknown = "least_pause", language = "en") {
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  const reason = { call_reason: asked };
  // As Home Assistant gives it: only a state that reads "on" or "off" has attributes of its own.
  const given = state === "on" || state === "off" ? attributes : {};
  element.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    user: { is_admin: true },
    states: {
      [CONTROL]: entity(CONTROL, "idle", reason),
      [HELD]: entity(HELD, state, given),
      [CALL]: entity(CALL, "off", reason),
    },
  } as unknown as HomeAssistant;
  // The lock's alarm is the plugin's own entity where the limit is on: the page knows it by it.
  element.installation = {
    entry_id: "e", title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [], signals: {}, weather: null, curve: null, short_burn_min: 10,
    entities: {
      control_state: CONTROL,
      boiler_called: CALL,
      heating_held: HELD,
      alarm_valves_not_known: "binary_sensor.valves_not_known",
    },
  } as unknown as Installation;
  element.texts = TEXTS[language as "en" | "pl"];
  document.body.append(element);
  await element.updateComplete;
  const section = (element.shadowRoot as ShadowRoot).querySelector('section[data-card="valves"]');
  const paragraphs = [...(section?.querySelectorAll("p") ?? [])];
  const shown = {
    present: section !== null,
    text: fold(section?.textContent),
    sentence: fold(paragraphs[0]?.textContent),
  };
  element.remove();
  followUnit();
  return shown;
}

describe("the Status tab's card 'Open valves' with the least pause", () => {
  it("says the pause holds instead, in words of its own, as it says of the cut-off", async () => {
    const shown = await card({ ...GUARD });
    expect(shown.present).toBe(true);
    expect(shown.sentence).toBe(words("valves_pause"));
    expect(shown.sentence).toMatch(/least pause/i);
    expect(shown.sentence).toMatch(/not by the valves/i);
    for (const other of ["valves_holding", "valves_locked", "valves_cutoff", "valves_open", "valves_unknown", "valves_held"]) {
      expect(shown.sentence, other).not.toBe(words(other));
    }
    expect(shown.text).not.toMatch(NEVER);
  });

  it("says it whether a room asks or nobody does: the pause is no sum the rooms' valves decide", async () => {
    for (const asked of ["least_pause", "no_demand", "below_threshold", null]) {
      const shown = await card({ ...GUARD }, "on", asked);
      expect(shown.sentence, String(asked)).toBe(words("valves_pause"));
    }
  });

  it("says it in Polish, no raw key", async () => {
    const shown = await card({ ...GUARD }, "on", "least_pause", "pl");
    expect(shown.sentence).toBe(words("valves_pause", "pl"));
    expect(shown.sentence).not.toBe(words("valves_pause", "en"));
    expect(shown.sentence).toMatch(/przerw/i);
    expect(shown.text).not.toMatch(NEVER);
  });

  it("does not say 'holding' for the valves while the pause holds", async () => {
    const shown = await card({ ...GUARD }, "on", "least_pause");
    expect(shown.sentence).not.toBe(words("valves_holding"));
  });

  it("says 'unknown' for an unavailable or unknown sensor, never the pause", async () => {
    for (const state of ["unavailable", "unknown", "", "gremlins"]) {
      // Home Assistant gives such an entity no attributes of its own.
      const shown = await card({}, state);
      expect(shown.present, state).toBe(true);
      expect(shown.sentence, state).toBe(words("valves_unknown"));
    }
  });

  it("says 'not holding' for a sensor that is off, whatever a reason of an older state says", async () => {
    const shown = await card({ ...GUARD, reason: null }, "off", "least_pause");
    expect(shown.sentence).toBe(words("valves_open"));
  });

  it("tells a reason that is a near miss of the pause's as unknown, not as the pause", async () => {
    for (const reason of ["least_pauses", "Least_Pause", "pause", "", 7, ["least_pause"], {}]) {
      const shown = await card({ ...GUARD, reason });
      expect(shown.present, String(reason)).toBe(true);
      expect(shown.sentence, String(reason)).not.toBe(words("valves_pause"));
      expect(shown.text, String(reason)).not.toMatch(NEVER);
    }
  });

  it("draws with no crash for every malformed attribute", async () => {
    for (const value of [null, "abc", Number.NaN, [], {}, true, -1]) {
      for (const name of ["may_start", "stop_below", "openings_sum", "openings_not_known"]) {
        const shown = await card({ ...GUARD, [name]: value });
        expect(shown.text, `${name} ${String(value)}`).not.toMatch(NEVER);
      }
    }
  });
});

// ------------------------------------------------------------------- the texts, both languages

describe("the least pause's words: no key is left raw in either language", () => {
  const KEYS = ["status.least_pause", "schematic.held_pause", "checks.valves_pause"];
  it("has an English and a Polish text for each place, told differently", () => {
    for (const key of KEYS) {
      const en = localize("en", key);
      const pl = localize("pl", key);
      expect(en, key).not.toBe(key);
      expect(pl, key).not.toBe(key);
      expect(pl, key).not.toBe(en);
      expect(en, key).not.toMatch(/\{\w+\}/);
      expect(pl, key).not.toMatch(/\{\w+\}/);
      expect(en.length, key).toBeGreaterThan(10);
    }
  });
});
