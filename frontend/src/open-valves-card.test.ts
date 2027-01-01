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
}

/** The Heat call's reason left out. */
const NO_REASON = Symbol("no reason");
const CALL = "binary_sensor.heat_call";

/** The Status tab with "Heating held" in `state` and `attributes`; the valves' card as drawn. */
async function card(attributes: unknown, options: Options = {}): Promise<Shown> {
  const { state = "on", language = "en", more = [], unpicked = false, missing = false, call = "off" } = options;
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
  if (!missing) states[HELD] = entity(HELD, state, attributes);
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
    entities: { control_state: CONTROL, boiler_called: CALL, ...(unpicked ? {} : { heating_held: HELD }) },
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
      unknown: await card({ start_above: 50 }, { state: "unavailable" }),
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
      const shown = await card({ start_above: 50 }, { state });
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

// ------------------------------------------------------------------------ no card, no invention

describe("the card is there only with a number for the sum to start from", () => {
  it("is there with a sum to start from, in any state of the sensor", async () => {
    for (const state of ["on", "off", "unavailable", "unknown"]) {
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
    expect((await card({ ...CLOSED }, { unpicked: true })).present).toBe(false);
    expect((await card({ ...CLOSED }, { missing: true })).present).toBe(false);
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
