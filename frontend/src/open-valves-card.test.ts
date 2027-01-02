// @vitest-environment happy-dom
// W61.11 (docs/en/development/plans/plan-w61-enough-flow.md, R17 to R20, "What Smart Boiler gives
// out"; the fifth wave's contract, section 1, points 2 and 3): the Status tab's card "Open valves"
// beside the outdoor cut-off's — there only where "Heating held" gives a number for the sum to
// start from —, and the lock's alarm `alarm_valves_not_known` with the rooms, valves and circuits
// it names. Written from the plan and the contract, not from the code.
//
// The card says: whether heating is held (too few valves open, locked, held by the cut-off, not
// held, not known), the sum now, the sum to start from and the sum to stop below (percent), how
// many valves cannot be read, whether the boiler would start if VT called. A figure the entity
// does not give is left out, never guessed.
import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { localize } from "./localize";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => followUnit());

/** The integration's texts as the page receives them from Home Assistant. */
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
const TEXTS = { en: textsOf(en), pl: textsOf(pl) };

const CONTROL = "sensor.control_state";
const HELD = "binary_sensor.heating_held";
const LOCK = "binary_sensor.alarm_valves_not_known";
const CUTOFF_CONTROL = {
  outdoor_cutoff: "holding",
  outdoor_cutoff_threshold: 20,
  outdoor_cutoff_band: 1,
  curve_outdoor_now: 25.3,
  outdoor_source: "sensor",
};

const entity = (id: string, state: string, attributes: unknown = {}): HassEntity =>
  ({ entity_id: id, state, attributes, last_changed: "", last_updated: "" }) as unknown as HassEntity;

/** "Heating held" while too few valves are open: 30 % of 50 % needed, stops below 20 %. */
const CLOSED: Record<string, unknown> = {
  reason: "valves_too_closed",
  may_start: false,
  start_above: 50,
  stop_below: 20,
  openings_sum: 30,
  openings_not_known: 0,
};

const words = (key: string, language = "en", values?: Record<string, string>) => localize(language, `checks.${key}`, values);
const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();

interface Shown {
  present: boolean;
  /** The card's text, whole. */
  text: string;
  /** The first line: what the limit does now. */
  sentence: string;
  /** The figures' line. */
  facts: string;
  page: string;
  /** The data-card names of the cards on the tab, in their order. */
  cards: string[];
}

interface Options {
  state?: string;
  language?: string;
  /** Extra states on the page. */
  more?: HassEntity[];
  /** Leave the entity out of the installation's list: the plugin has none. */
  unpicked?: boolean;
  /** Leave the entity's state out of Home Assistant's. */
  missing?: boolean;
  control?: Record<string, unknown>;
  /** The Heat call's `call_reason`: a value, `NO_REASON` to leave the attribute out. Default: the
   * limit's own reason where "Heating held" names one (a room asks), else "no_demand". */
  asked?: unknown;
  /** The Heat call's state; `null` leaves the entity out, so Control state's reason counts. */
  call?: string | null;
  /** The plugin has the lock's alarm, which it has only where the limit is on (default). */
  alarm?: boolean;
  /** Give an entity that is not "on" or "off" the attributes the test passes. Home Assistant never
   * does: an unavailable or unknown entity has none of its own, so by default they are dropped. */
  keepAttributes?: boolean;
}

/** The Heat call's reason left out. */
const NO_REASON = Symbol("no reason");
const CALL = "binary_sensor.heat_call";

/** The Status tab with "Heating held" in `state` and `attributes`; the valves' card as drawn. */
async function card(attributes: unknown, options: Options = {}): Promise<Shown> {
  const { state = "on", language = "en", more = [], unpicked = false, missing = false, call = "off" } = options;
  const { alarm = true, keepAttributes = false } = options;
  // As Home Assistant gives it: only a state that reads "on" or "off" has attributes of its own.
  const given = state === "on" || state === "off" || keepAttributes ? attributes : {};
  const wanted = (attributes as { reason?: unknown } | null)?.reason;
  const asked =
    "asked" in options ? options.asked : typeof wanted === "string" && wanted.startsWith("valves_") ? wanted : "no_demand";
  const reasonAttribute = asked === NO_REASON ? {} : { call_reason: asked };
  const control = { ...reasonAttribute, ...(options.control ?? {}) };
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  const states: Record<string, HassEntity> = { [CONTROL]: entity(CONTROL, "idle", control) };
  if (!missing) states[HELD] = entity(HELD, state, given);
  if (call !== null) states[CALL] = entity(CALL, call, reasonAttribute);
  for (const extra of more) states[extra.entity_id] = extra;
  element.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    user: { is_admin: true },
    states,
  } as unknown as HomeAssistant;
  element.installation = {
    entry_id: "e", title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [], signals: {}, weather: null, curve: null, short_burn_min: 10,
    entities: {
      control_state: CONTROL,
      boiler_called: CALL,
      ...(unpicked ? {} : { heating_held: HELD }),
      ...(alarm ? { alarm_valves_not_known: LOCK } : {}),
    },
  } as unknown as Installation;
  element.texts = TEXTS[language as "en" | "pl"];
  document.body.append(element);
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  const section = root.querySelector('section[data-card="valves"]');
  const paragraphs = [...(section?.querySelectorAll("p") ?? [])];
  const result: Shown = {
    present: section !== null,
    text: fold(section?.textContent),
    sentence: fold(paragraphs[0]?.textContent),
    facts: fold(paragraphs[1]?.textContent),
    page: fold(root.textContent),
    cards: [...root.querySelectorAll("section.card[data-card]")].map((s) => s.getAttribute("data-card") ?? ""),
  };
  element.remove();
  return result;
}

/** What the card may never carry: a figure that is none, a raw key or a code. */
const NEVER =
  /NaN|undefined|null|\[object|Infinity|\bchecks\.[a-z_]+|\bvalves_(too_closed|not_known|opening)\b|\boutdoor_cutoff\b|°C|°F/;

// ----------------------------------------------------------------------------- each state

describe("the Status tab's card 'Open valves' tells whether heating is held", () => {
  it("tells each state in words of its own: holding, locked, held by the cut-off, not held, not known", async () => {
    const told = {
      holding: await card({ ...CLOSED }),
      locked: await card({ ...CLOSED, reason: "valves_not_known", openings_not_known: 2 }),
      cutoff: await card({ ...CLOSED, reason: "outdoor_cutoff" }),
      open: await card({ ...CLOSED, reason: null }, { state: "off" }),
      // Home Assistant gives an unavailable entity no attributes of its own.
      unknown: await card({}, { state: "unavailable" }),
      // Held, but nobody asks for heat: the warm house's usual state.
      held: await card({ ...CLOSED }, { asked: "no_demand" }),
    };
    for (const [name, shown] of Object.entries(told)) {
      expect(shown.present, name).toBe(true);
      expect(shown.sentence, name).not.toBe("");
      expect(shown.text, name).not.toMatch(NEVER);
    }
    expect(told.holding.sentence).toBe(words("valves_holding"));
    expect(told.locked.sentence).toBe(words("valves_locked"));
    expect(told.open.sentence).toBe(words("valves_open"));
    expect(told.unknown.sentence).toBe(words("valves_unknown"));
    expect(told.held.sentence).toBe(words("valves_held"));
    expect(new Set(Object.values(told).map((shown) => shown.sentence)).size).toBe(6);
  });

  it("says in plain words that a valve that cannot be read counts as shut", async () => {
    const shown = await card({ ...CLOSED, reason: "valves_not_known", openings_not_known: 2 });
    expect(shown.sentence).toMatch(/cannot be read/i);
    expect(shown.sentence).toMatch(/shut|closed/i);
  });

  it("says the cut-off holds, not the valves, while the outdoor cut-off is what holds", async () => {
    const shown = await card({ ...CLOSED, reason: "outdoor_cutoff" });
    expect(shown.sentence).toMatch(/outdoor cut-off/i);
    expect(shown.sentence).not.toBe(words("valves_holding"));
  });

  it("says 'unknown' for an unavailable or unknown sensor, never 'not holding'", async () => {
    for (const state of ["unavailable", "unknown", "", "gremlins"]) {
      const shown = await card({}, { state });
      expect(shown.present, state).toBe(true);
      expect(shown.sentence, state).toBe(words("valves_unknown"));
    }
  });

  it("never says 'not holding' while the sensor is on, whatever its reason says", async () => {
    for (const reason of [null, "gremlins", 7, ["valves_too_closed"], {}, "valves_opening", undefined]) {
      const shown = await card({ ...CLOSED, reason });
      expect(shown.present, String(reason)).toBe(true);
      expect(shown.sentence, String(reason)).not.toBe(words("valves_open"));
      expect(shown.text, String(reason)).not.toMatch(NEVER);
    }
  });

  it("says whether the boiler would start if VT called: yes, no, and nothing where it is not said", async () => {
    expect((await card({ ...CLOSED, may_start: true }, { state: "off" })).facts).toContain(words("valves_would_start"));
    expect((await card({ ...CLOSED, may_start: false })).facts).toContain(words("valves_would_not_start"));
    expect((await card({ ...CLOSED, may_start: false })).facts).not.toContain(words("valves_would_start"));
    for (const wrong of [null, undefined, "true", "false", 1, 0, ["x"], {}]) {
      const shown = await card({ ...CLOSED, may_start: wrong });
      expect(shown.facts, String(wrong)).not.toContain(words("valves_would_start"));
      expect(shown.facts, String(wrong)).not.toContain(words("valves_would_not_start"));
    }
  });
});

// --------------------------------------------------------------------------------- the figures

describe("the card's figures", () => {
  it("gives the sum now, the sum to start from, the sum to stop below, in percent", async () => {
    const shown = await card({ ...CLOSED });
    expect(shown.facts).toContain(words("valves_sum", "en", { value: "30" }));
    expect(shown.facts).toContain(words("valves_start", "en", { value: "50" }));
    expect(shown.facts).toContain(words("valves_stop", "en", { value: "20" }));
    expect(shown.text).not.toMatch(NEVER);
  });

  it("gives them in Home Assistant's own way whatever its temperature unit: percent, never degrees", async () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const shown = await card({ ...CLOSED });
    expect(shown.facts).toContain("30 %");
    expect(shown.facts).toContain("50 %");
    expect(shown.text).not.toMatch(/°/);
  });

  it("says how many valves cannot be read: none, one, many", async () => {
    const none = await card({ ...CLOSED, openings_not_known: 0 });
    expect(none.facts).not.toMatch(/cannot be read: [1-9]/);
    expect(none.text).not.toMatch(NEVER);
    const one = await card({ ...CLOSED, openings_not_known: 1, reason: "valves_not_known" });
    expect(one.facts).toContain(words("valves_not_read", "en", { count: "1" }));
    const many = await card({ ...CLOSED, openings_not_known: 7, reason: "valves_not_known" });
    expect(many.facts).toContain(words("valves_not_read", "en", { count: "7" }));
    expect(many.facts).not.toContain(words("valves_not_read", "en", { count: "1" }));
  });

  it("leaves out each figure that is missing, and tells the rest", async () => {
    const without = async (name: string) => {
      const attributes = { ...CLOSED };
      delete attributes[name];
      return card(attributes);
    };
    expect((await without("openings_sum")).facts).not.toContain("openings together");
    expect((await without("openings_sum")).facts).toContain(words("valves_start", "en", { value: "50" }));
    expect((await without("stop_below")).facts).not.toContain(words("valves_stop", "en", { value: "20" }));
    expect((await without("stop_below")).facts).toContain(words("valves_sum", "en", { value: "30" }));
    expect((await without("openings_not_known")).facts).not.toMatch(/cannot be read/);
    expect((await without("may_start")).facts).not.toMatch(/would (not )?start/);
    for (const name of Object.keys(CLOSED).filter((key) => key !== "start_above")) {
      const shown = await without(name);
      expect(shown.present, name).toBe(true);
      expect(shown.text, name).not.toMatch(NEVER);
    }
  });

  it("leaves out a figure that is no number: null, text, NaN, a flag, negative, a list", async () => {
    const wrong: [string, unknown][] = [
      ["null", null],
      ["a text", "30"],
      ["a word", "abc"],
      ["empty", ""],
      ["NaN", Number.NaN],
      ["Infinity", Number.POSITIVE_INFINITY],
      ["a flag", true],
      ["negative", -5],
      ["a list", [30]],
      ["an object", { value: 30 }],
    ];
    const figure: [string, RegExp][] = [
      ["openings_sum", /openings together/],
      ["stop_below", /stops below/],
      ["openings_not_known", /cannot be read: \d/],
    ];
    for (const [field, pattern] of figure) {
      for (const [label, value] of wrong) {
        const shown = await card({ ...CLOSED, [field]: value });
        expect(shown.present, `${field} ${label}`).toBe(true);
        expect(shown.facts, `${field} ${label}`).not.toMatch(pattern);
        expect(shown.text, `${field} ${label}`).not.toMatch(NEVER);
      }
    }
  });

  it("does not count a fraction of a valve: a count that is not whole is left out", async () => {
    for (const value of [1.5, -1, "2", Number.NaN]) {
      const shown = await card({ ...CLOSED, openings_not_known: value });
      expect(shown.facts, String(value)).not.toMatch(/cannot be read: \d/);
    }
  });

  it("tells it in Polish, with no raw key and the same figures", async () => {
    const shown = await card({ ...CLOSED }, { language: "pl" });
    const english = await card({ ...CLOSED });
    expect(shown.sentence).toBe(words("valves_holding", "pl"));
    expect(shown.sentence).not.toBe(english.sentence);
    expect(shown.facts).toContain(words("valves_sum", "pl", { value: "30" }));
    expect(shown.facts).toContain(words("valves_start", "pl", { value: "50" }));
    expect(shown.facts).toContain(words("valves_stop", "pl", { value: "20" }));
    expect(shown.text).not.toMatch(NEVER);
    for (const reason of ["valves_not_known", "outdoor_cutoff"]) {
      const other = await card({ ...CLOSED, reason }, { language: "pl" });
      expect(other.sentence, reason).not.toBe(shown.sentence);
      expect(other.text, reason).not.toMatch(NEVER);
    }
    expect((await card({ ...CLOSED, may_start: true }, { state: "off", language: "pl" })).facts).toContain(
      words("valves_would_start", "pl"),
    );
  });
});

// ------------------------------------------------------- a room too small to heat alone (W66)

describe("the card while a room too small to heat alone waits for others", () => {
  const SMALL = { ...CLOSED, reason: "small_rooms_wait", openings_sum: 0 };
  const CALLED = { en: "Heating waits: a room too small to heat alone waits for other rooms.", pl: "Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne." };
  const NOBODY = {
    en: "Too little is open beside rooms too small to heat alone: heating would wait if it were called now.",
    pl: "Poza pokojami za małymi na samodzielne grzanie otwarte jest za mało: gdyby teraz zawołano o ciepło, grzanie by czekało.",
  };

  it("says it in words of its own, called and not called, in both languages", async () => {
    for (const language of ["en", "pl"] as const) {
      const called = await card(SMALL, { asked: "small_rooms_wait", language });
      expect(called.sentence, language).toBe(CALLED[language]);
      expect(called.sentence, language).toBe(words("valves_small", language));
      const nobody = await card(SMALL, { asked: "no_demand", language });
      expect(nobody.sentence, language).toBe(NOBODY[language]);
      expect(nobody.sentence, language).toBe(words("valves_small_held", language));
      for (const shown of [called, nobody]) {
        expect(shown.present, language).toBe(true);
        expect(shown.text, language).not.toMatch(NEVER);
        expect(shown.text, language).not.toMatch(/small_rooms/);
      }
    }
  });

  it("gives neither the sum nor the start nor the stop: 0 % beside an open relay would puzzle", async () => {
    for (const asked of ["small_rooms_wait", "no_demand"]) {
      for (const openings_sum of [0, 24, 48, Number.NaN, null]) {
        const shown = await card({ ...SMALL, openings_sum }, { asked });
        expect(shown.text, `${asked} ${openings_sum}`).not.toMatch(/%/);
        expect(shown.facts, `${asked} ${openings_sum}`).not.toMatch(/openings together|stops below/);
      }
    }
  });

  it("keeps today's figures once the hold is the valves' own again", async () => {
    const shown = await card({ ...CLOSED });
    expect(shown.sentence).toBe(words("valves_holding"));
    expect(shown.facts).toContain(words("valves_sum", "en", { value: "30" }));
  });

  it("says 'not known' for an unavailable sensor, whatever the call's reason says", async () => {
    const shown = await card({}, { state: "unavailable", asked: "small_rooms_wait" });
    expect(shown.sentence).toBe(words("valves_unknown"));
  });

  it("does not take a code nearly the same for it, and shows none raw", async () => {
    for (const reason of ["small_rooms", "small_rooms_waits", "SMALL_ROOMS_WAIT"]) {
      const shown = await card({ ...SMALL, reason }, { asked: "no_demand" });
      expect(shown.sentence, reason).not.toBe(words("valves_small_held"));
      expect(shown.text, reason).not.toContain(reason);
      expect(shown.text, reason).not.toMatch(NEVER);
    }
  });
});

// ------------------------------------------------------------------ while nobody asks for heat

// "Heating held" is on whenever the openings are below the sum to start from, whoever calls: in a
// warm house that is the usual state. The card says "Heating waits" only while the Heat call's own
// reason is one of the limit's; otherwise it says heating would wait if it were called now.
describe("the card while nobody asks for heat, and while it is held for real", () => {
  const HELD_TEXT = "Too few valves are open: heating would wait if it were called now.";

  it("says 'would wait if it were called now' while the Heat call's reason is another", async () => {
    for (const asked of ["no_demand", "below_threshold", "activation_delay", "outdoor_cutoff", "boiler_fault", "not_controlling", "waiting_data", "gremlins", "", null, 7, ["valves_too_closed"], {}, NO_REASON]) {
      const shown = await card({ ...CLOSED }, { asked });
      const label = asked === NO_REASON ? "no reason" : JSON.stringify(asked);
      expect(shown.sentence, label).toBe(HELD_TEXT);
      expect(shown.sentence, label).toBe(words("valves_held"));
      expect(shown.sentence, label).not.toBe(words("valves_holding"));
      expect(shown.text, label).not.toMatch(NEVER);
    }
  });

  it("says 'Heating waits' while the reason is one of the limit's", async () => {
    for (const asked of ["valves_too_closed", "valves_not_known", "valves_opening"]) {
      const shown = await card({ ...CLOSED }, { asked });
      expect(shown.sentence, asked).toBe(words("valves_holding"));
    }
  });

  it("tells the same held state in the same figures either way", async () => {
    for (const asked of ["no_demand", "valves_too_closed"]) {
      const shown = await card({ ...CLOSED }, { asked });
      expect(shown.facts, asked).toContain(words("valves_sum", "en", { value: "30" }));
      expect(shown.facts, asked).toContain(words("valves_start", "en", { value: "50" }));
    }
  });

  it("reads the reason from Control state where the Heat call is missing, unavailable or unknown", async () => {
    // The Heat call's own reason says it is asked; Control state's says nobody asks.
    for (const call of [null, "unavailable", "unknown"]) {
      const shown = await card({ ...CLOSED }, { asked: "valves_too_closed", call, control: { call_reason: "no_demand" } });
      expect(shown.sentence, String(call)).toBe(words("valves_held"));
      const asks = await card({ ...CLOSED }, { asked: "no_demand", call, control: { call_reason: "valves_too_closed" } });
      expect(asks.sentence, String(call)).toBe(words("valves_holding"));
    }
  });

  it("reads the reason from the Heat call where it reads on or off, whatever Control state says", async () => {
    for (const call of ["on", "off"]) {
      const shown = await card({ ...CLOSED }, { asked: "valves_too_closed", call, control: { call_reason: "no_demand" } });
      expect(shown.sentence, call).toBe(words("valves_holding"));
    }
  });

  it("says the same in Polish, in plain words", async () => {
    const quiet = await card({ ...CLOSED }, { asked: "no_demand", language: "pl" });
    expect(quiet.sentence).toBe("Za mało otwartych zaworów: gdyby teraz zawołano o ciepło, grzanie by czekało.");
    expect(quiet.sentence).toBe(words("valves_held", "pl"));
    const asked = await card({ ...CLOSED }, { asked: "valves_too_closed", language: "pl" });
    expect(asked.sentence).toBe(words("valves_holding", "pl"));
    expect(quiet.text).not.toMatch(NEVER);
  });

  it("says the lock as locked whoever asks: the reason names a lock only where a room asks", async () => {
    for (const asked of ["no_demand", "valves_not_known", NO_REASON]) {
      const shown = await card({ ...CLOSED, reason: "valves_not_known", openings_not_known: 2 }, { asked });
      expect(shown.sentence).toBe(words("valves_locked"));
    }
  });

  it("does not turn 'held' into 'open': the sensor being on is never 'not holding'", async () => {
    for (const asked of ["no_demand", NO_REASON, "valves_too_closed"]) {
      expect((await card({ ...CLOSED }, { asked })).sentence).not.toBe(words("valves_open"));
    }
  });
});

// ------------------------------------------------ a lock with no valve that cannot be read

describe("the card's lock with a count of valves not read of 0", () => {
  const lock = (count: unknown): Record<string, unknown> => {
    const attributes: Record<string, unknown> = { ...CLOSED, reason: "valves_not_known" };
    if (count === undefined) delete attributes.openings_not_known;
    else attributes.openings_not_known = count;
    return attributes;
  };
  const UNREAD = "Heating is locked: the plugin cannot tell whether a valve is open.";

  it("says the plugin cannot tell whether a valve is open, and leaves the count of valves out", async () => {
    const shown = await card(lock(0));
    expect(shown.sentence).toBe(UNREAD);
    expect(shown.sentence).toBe(words("valves_locked_unread"));
    expect(shown.facts).not.toMatch(/cannot be read/);
    expect(shown.facts).toContain(words("valves_sum", "en", { value: "30" }));
    expect(shown.facts).toContain(words("valves_start", "en", { value: "50" }));
    expect(shown.text).not.toMatch(NEVER);
  });

  it("says it in Polish", async () => {
    const shown = await card(lock(0), { language: "pl" });
    expect(shown.sentence).toBe("Grzanie zablokowane: wtyczka nie wie, czy jakiś zawór jest otwarty.");
    expect(shown.sentence).not.toBe(words("valves_locked", "pl"));
    expect(shown.facts).not.toMatch(/nie da się odczytać/);
  });

  it("says it whoever asks for heat", async () => {
    for (const asked of ["no_demand", NO_REASON, "valves_not_known"]) {
      expect((await card(lock(0), { asked })).sentence, String(asked)).toBe(words("valves_locked_unread"));
    }
  });

  it("keeps 'a valve cannot be read' and its count for one valve and for many", async () => {
    for (const count of [1, 7]) {
      const shown = await card(lock(count));
      expect(shown.sentence, String(count)).toBe(words("valves_locked"));
      expect(shown.facts, String(count)).toContain(words("valves_not_read", "en", { count: String(count) }));
    }
  });

  it("keeps the first sentence where the count is missing, a text, not whole or below 0: no claim of 'none'", async () => {
    for (const count of [undefined, null, "0", "abc", "", Number.NaN, -1, 0.5, true, false, [0], { n: 0 }]) {
      const shown = await card(lock(count));
      expect(shown.sentence, JSON.stringify(count)).toBe(words("valves_locked"));
      expect(shown.facts, JSON.stringify(count)).not.toMatch(/cannot be read: \d/);
      expect(shown.text, JSON.stringify(count)).not.toMatch(NEVER);
    }
  });

  it("does not tell 'cannot tell' while the sensor is off, unavailable or holds no lock", async () => {
    expect((await card({ ...lock(0), reason: null }, { state: "off" })).sentence).toBe(words("valves_open"));
    expect((await card({}, { state: "unavailable" })).sentence).toBe(words("valves_unknown"));
    expect((await card({ ...CLOSED, openings_not_known: 0 })).sentence).not.toBe(words("valves_locked_unread"));
  });
});

// ------------------------------------------------------------------------ no card, no invention

describe("the card is there only with a number for the sum to start from, or a limit that is on", () => {
  it("is there with a sum to start from where the sensor reads on or off", async () => {
    for (const state of ["on", "off"]) {
      expect((await card({ start_above: 50 }, { state })).present, state).toBe(true);
    }
  });

  it("is not there where the sum to start from is missing: the limit is off", async () => {
    const attributes = { ...CLOSED };
    delete attributes.start_above;
    expect((await card(attributes)).present).toBe(false);
    expect((await card({}, { state: "off" })).present).toBe(false);
    expect((await card({ may_start: null, start_above: null, stop_below: null, openings_sum: null, openings_not_known: null }, { state: "off" })).present).toBe(false);
  });

  it("is not there where the sum to start from is no number: text, NaN, a flag, negative, a list", async () => {
    for (const value of [null, "50", "abc", "", Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, true, false, -50, [50], { v: 50 }, "unavailable"]) {
      const shown = await card({ ...CLOSED, start_above: value });
      expect(shown.present, JSON.stringify(value)).toBe(false);
      expect(shown.page, JSON.stringify(value)).not.toMatch(/NaN|undefined|\[object/);
    }
  });

  it("is not there for an older plugin that has no such sensor, or where the page has none picked", async () => {
    for (const alarm of [true, false]) {
      expect((await card({ ...CLOSED }, { unpicked: true, alarm })).present, String(alarm)).toBe(false);
    }
    // Where the sensor's state is not given at all and the plugin has no lock's alarm, the limit
    // is off: there is nothing to say of it.
    expect((await card({ ...CLOSED }, { missing: true, alarm: false })).present).toBe(false);
  });

  it("is not there and the page stands where the attributes are of the wrong type", async () => {
    for (const attributes of [null, "on", 7, [], true]) {
      const shown = await card(attributes);
      expect(shown.present, JSON.stringify(attributes)).toBe(false);
      expect(shown.page, JSON.stringify(attributes)).not.toBe("");
      expect(shown.page, JSON.stringify(attributes)).not.toMatch(/NaN|undefined|\[object/);
    }
  });

  it("stands beside the outdoor cut-off's card, after it", async () => {
    const shown = await card({ ...CLOSED }, { control: CUTOFF_CONTROL });
    expect(shown.cards).toContain("cutoff");
    expect(shown.cards).toContain("valves");
    expect(shown.cards.indexOf("valves")).toBe(shown.cards.indexOf("cutoff") + 1);
  });

  it("stands alone where the outdoor cut-off has no card", async () => {
    const shown = await card({ ...CLOSED });
    expect(shown.cards).not.toContain("cutoff");
    expect(shown.cards).toContain("valves");
  });
});

// ----------------------------------------------- "Heating held" that cannot be read (W68, U66)

// Home Assistant gives an entity that is unavailable or unknown no attributes of its own, so the
// page cannot tell from "Heating held" that the limit is on. It knows from the lock's alarm: the
// plugin has that entity only where the limit is on. Then the card says it is not known now, with
// its hint; where the plugin has no such alarm, or "Heating held" is not there, no card.
describe("the card while 'Heating held' cannot be read", () => {
  const UNREADABLE = ["unavailable", "unknown", ""];

  it("says 'not known now' with its hint where the limit is on: unavailable, unknown, empty", async () => {
    for (const state of UNREADABLE) {
      const shown = await card({}, { state });
      expect(shown.present, state).toBe(true);
      expect(shown.sentence, state).toBe(words("valves_unknown"));
      expect(shown.facts, state).toBe(words("valves_hint"));
      expect(shown.text, state).not.toMatch(NEVER);
      expect(shown.text, state).not.toMatch(/%/); // no figure: none is known
      expect(shown.sentence, state).not.toBe(words("valves_open"));
    }
  });

  it("says it where the entity's state is missing from Home Assistant altogether", async () => {
    const shown = await card({}, { missing: true });
    expect(shown.present).toBe(true);
    expect(shown.sentence).toBe(words("valves_unknown"));
    expect(shown.facts).toBe(words("valves_hint"));
  });

  it("says it in both languages, each its own and with no raw key", async () => {
    const english = await card({}, { state: "unavailable" });
    const polish = await card({}, { state: "unavailable", language: "pl" });
    expect(polish.present).toBe(true);
    expect(polish.sentence).toBe(words("valves_unknown", "pl"));
    expect(polish.facts).toBe(words("valves_hint", "pl"));
    expect(polish.sentence).not.toBe(english.sentence);
    expect(polish.text).not.toMatch(NEVER);
    expect(words("valves_unknown", "pl")).not.toBe("");
    expect(words("valves_hint", "pl")).not.toBe("");
  });

  it("stands with the card's own title, beside the other cards of the tab", async () => {
    const shown = await card({}, { state: "unknown" });
    expect(shown.cards).toContain("valves");
    expect(shown.page).toContain(words("valves_title"));
  });

  it("is not there where the plugin has no lock's alarm: the limit is off", async () => {
    for (const state of [...UNREADABLE, "gremlins"]) {
      expect((await card({}, { state, alarm: false })).present, state).toBe(false);
    }
    expect((await card({}, { missing: true, alarm: false })).present).toBe(false);
  });

  it("is not there where the page has no 'Heating held' at all, alarm or none", async () => {
    for (const alarm of [true, false]) {
      for (const state of UNREADABLE) {
        const shown = await card({}, { state, unpicked: true, alarm });
        expect(shown.present, `${state} ${alarm}`).toBe(false);
        expect(shown.page, `${state} ${alarm}`).not.toMatch(/NaN|undefined|\[object/);
      }
    }
  });

  it("is not there and not 'not known' where the sensor reads off with no sum to start from", async () => {
    // The limit's stored values cannot be used: the limit is off, whatever the alarm says.
    for (const attributes of [{}, { start_above: null, stop_below: null }, { may_start: true }]) {
      const shown = await card(attributes, { state: "off" });
      expect(shown.present, JSON.stringify(attributes)).toBe(false);
    }
    expect((await card({}, { state: "on" })).present).toBe(false);
  });

  it("does not take a readable state for an unreadable one: on and off keep their own words", async () => {
    expect((await card({ ...CLOSED })).sentence).not.toBe(words("valves_unknown"));
    expect((await card({ ...CLOSED, reason: null }, { state: "off" })).sentence).toBe(words("valves_open"));
  });

  it("does no harm where such attributes come after all: the card still says it is not known", async () => {
    const attributes = { ...CLOSED };
    for (const state of UNREADABLE) {
      const shown = await card(attributes, { state, keepAttributes: true });
      expect(shown.present, state).toBe(true);
      expect(shown.sentence, state).toBe(words("valves_unknown"));
      expect(shown.text, state).not.toMatch(NEVER);
    }
  });
});

// ------------------------------------------------------------------------------- the lock's alarm

describe("the lock's alarm in the Status tab's list", () => {
  const LOCK_ATTRIBUTES = { rooms: ["Room A", "Room B"], valves: ["Valve A"], circuits: ["Circuit 1"] };

  /** The Status tab with the lock's alarm in `state` and `attributes`; the page's text. */
  async function page(state: string, attributes: unknown, language = "en", installed = true): Promise<string> {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; texts: unknown; updateComplete: Promise<boolean>;
    };
    element.hass = {
      language, locale: { language, time_zone: "server", time_format: "24" }, config: { time_zone: "UTC" },
      user: { is_admin: true },
      states: { [CONTROL]: entity(CONTROL, "idle", {}), [LOCK]: entity(LOCK, state, attributes) },
    } as unknown as HomeAssistant;
    element.installation = {
      entry_id: "e", title: "Boiler", boiler: { type: "single_tank", dhw: "storage", condensing: true },
      circuits: [], signals: {}, weather: null, curve: null, short_burn_min: 10,
      entities: { control_state: CONTROL, ...(installed ? { alarm_valves_not_known: LOCK } : {}) },
    } as unknown as Installation;
    element.texts = TEXTS[language as "en" | "pl"];
    document.body.append(element);
    await element.updateComplete;
    const text = fold((element.shadowRoot as ShadowRoot).textContent);
    element.remove();
    return text;
  }
  const count = (text: string, part: string): number => text.split(part).length - 1;
  const BAD = /NaN|undefined|null|\[object|\{\w+\}|checks\.[a-z_]+/;

  it("names the rooms without heat, the valves and the circuits, once each, in English and in Polish", async () => {
    const text = await page("on", LOCK_ATTRIBUTES);
    expect(text).toContain("Rooms it is about: Room A, Room B");
    expect(text).toContain("Valves that cannot be read: Valve A");
    expect(text).toContain("Circuits whose way cannot be read: Circuit 1");
    expect(count(text, "Circuit 1")).toBe(1);
    expect(text).not.toMatch(BAD);
    const polish = await page("on", LOCK_ATTRIBUTES, "pl");
    expect(polish).toContain("Pokoje, których to dotyczy: Room A, Room B");
    expect(polish).toContain("Zawory, których nie da się odczytać: Valve A");
    expect(polish).toContain("Obiegi, których drogi nie da się odczytać: Circuit 1");
    expect(count(polish, "Circuit 1")).toBe(1);
  });

  it("names every name of a long list, as the alarm gives them", async () => {
    const valves = ["V1", "V2", "V3", "V4", "V5", "V6"];
    const text = await page("on", { ...LOCK_ATTRIBUTES, valves });
    expect(text).toContain(`Valves that cannot be read: ${valves.join(", ")}`);
  });

  it("names only what it has: a part that is missing, empty or of the wrong type is left out", async () => {
    const onlyValves = await page("on", { valves: ["Valve A"] });
    expect(onlyValves).toContain("Valves that cannot be read: Valve A");
    expect(onlyValves).not.toContain("Rooms it is about");
    expect(onlyValves).not.toContain("Circuits whose way cannot be read");
    for (const wrong of [[], null, "Room A", 7, true, { 0: "Room A" }, [1, null, "", "  "]]) {
      const text = await page("on", { rooms: wrong, valves: wrong, circuits: wrong });
      expect(text, JSON.stringify(wrong)).not.toContain("Rooms it is about");
      expect(text, JSON.stringify(wrong)).not.toContain("Valves that cannot be read:");
      expect(text, JSON.stringify(wrong)).not.toContain("Circuits whose way cannot be read");
      expect(text, JSON.stringify(wrong)).not.toMatch(BAD);
    }
  });

  it("keeps the names among a list that holds a number or a blank", async () => {
    const text = await page("on", { rooms: [7, "Room A", null, "", "Room B"], valves: [], circuits: [] });
    expect(text).toContain("Rooms it is about: Room A, Room B");
    expect(text).not.toMatch(BAD);
  });

  it("names nothing once the alarm is off, unavailable or unknown, though its entity still holds names", async () => {
    for (const state of ["off", "unavailable", "unknown", ""]) {
      const text = await page(state, LOCK_ATTRIBUTES);
      expect(text, state).not.toContain("Rooms it is about: Room A");
      expect(text, state).not.toContain("Valves that cannot be read: Valve A");
      expect(text, state).not.toContain("Circuit 1");
    }
  });

  it("says nothing of it where the plugin has no such alarm, and the page stands", async () => {
    const text = await page("on", LOCK_ATTRIBUTES, "en", false);
    expect(text).not.toContain("Rooms it is about");
    expect(text).not.toContain("Valve A");
    expect(text).not.toMatch(BAD);
  });

  it("says 'Rooms it is about', never 'Rooms without heat', also once the lock has gone and the alarm stays on", async () => {
    // The alarm stays on for a while after the lock has gone: it names the rooms it is about, and
    // says nothing of rooms that have no heat now.
    const gone = await page("on", { rooms: ["Room A"], valves: [], circuits: [] });
    expect(gone).toContain("Rooms it is about: Room A");
    expect(gone).not.toContain("Rooms without heat");
    const polish = await page("on", { rooms: ["Room A"], valves: [], circuits: [] }, "pl");
    expect(polish).toContain("Pokoje, których to dotyczy: Room A");
    expect(polish).not.toContain("Pokoje bez ciepła");
    expect(await page("on", LOCK_ATTRIBUTES)).not.toContain("Rooms without heat");
  });

  it("has the new words in both languages, each different from the other", () => {
    for (const key of ["valves_lock_rooms", "valves_lock_valves", "valves_lock_circuits"]) {
      const en = localize("en", `checks.${key}`, { names: "N" });
      const pl = localize("pl", `checks.${key}`, { names: "N" });
      expect(en, key).toMatch(/: N$/);
      expect(pl, key).toMatch(/: N$/);
      expect(pl, key).not.toBe(en);
    }
    expect(localize("en", "checks.valves_lock_rooms", { names: "N" })).toBe("Rooms it is about: N");
    expect(localize("pl", "checks.valves_lock_rooms", { names: "N" })).toBe("Pokoje, których to dotyczy: N");
  });

  it("shows no junk for the attributes of the wrong type", async () => {
    // (An entity with no attributes object at all never comes from Home Assistant; the list of
    // alarms, for every alarm alike, is not this change's.)
    for (const attributes of ["x", 3, [], true]) {
      const text = await page("on", attributes);
      expect(text, JSON.stringify(attributes)).not.toMatch(BAD);
      expect(text, JSON.stringify(attributes)).not.toContain("Rooms it is about");
    }
  });
});
