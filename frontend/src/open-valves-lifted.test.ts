// @vitest-environment happy-dom
// W67 (docs/en/development/plans/plan-w67-limits-near-freezing.md, "Told"): the Status tab's card
// "Open valves" while the limits are lifted near freezing. "Heating held" carries the attribute
// `limits_lifted_by` (climate entity IDs; empty where none; null where the sensor knows nothing);
// the card then says one line, `checks.valves_lifted` with {sum} and {rooms}, in place of "not
// holding" and of any hold's line, with no start or stop sum beside it.
//
// Written from the plan, not from the code. The card never says "lifted" on what it cannot read:
// an attribute that is no list of rooms, or names none, leaves the card as it was.
import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { localize } from "./localize";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => followUnit());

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
const CALL = "binary_sensor.heat_call";
const BATH = "climate.bathroom";
const CELLAR = "climate.cellar";

const entity = (id: string, state: string, attributes: unknown = {}): HassEntity =>
  ({ entity_id: id, state, attributes, last_changed: "", last_updated: "" }) as unknown as HassEntity;

const rooms = (): HassEntity[] => [
  entity(BATH, "heat", { friendly_name: "Bathroom" }),
  entity(CELLAR, "heat", { friendly_name: "Cellar" }),
];

/** Free: the sum 10 % is short of the 50 % a start needs, and the limits are lifted by a room. */
const LIFTED: Record<string, unknown> = {
  reason: null,
  may_start: true,
  start_above: 50,
  stop_below: 25,
  openings_sum: 10,
  openings_not_known: 0,
  limits_lifted_by: [BATH],
};

const words = (key: string, language = "en", values?: Record<string, string>) => localize(language, `checks.${key}`, values);
const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();

interface Shown {
  present: boolean;
  text: string;
  sentence: string;
  facts: string;
}

async function card(attributes: unknown, options: { state?: string; language?: string; more?: HassEntity[]; asked?: string } = {}): Promise<Shown> {
  const { state = "off", language = "en", more = rooms(), asked = "no_demand" } = options;
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  const states: Record<string, HassEntity> = {
    [CONTROL]: entity(CONTROL, "idle", { call_reason: asked }),
    [HELD]: entity(HELD, state, attributes),
    [CALL]: entity(CALL, "off", { call_reason: asked }),
  };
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
    entities: { control_state: CONTROL, boiler_called: CALL, heating_held: HELD },
  } as unknown as Installation;
  element.texts = TEXTS[language as "en" | "pl"];
  document.body.append(element);
  await element.updateComplete;
  const section = (element.shadowRoot as ShadowRoot).querySelector('section[data-card="valves"]');
  const paragraphs = [...(section?.querySelectorAll("p") ?? [])];
  const result: Shown = {
    present: section !== null,
    text: fold(section?.textContent),
    sentence: fold(paragraphs[0]?.textContent),
    facts: fold(paragraphs[1]?.textContent),
  };
  element.remove();
  return result;
}

/** What the card may never carry: a figure that is none, a raw key or a code or a placeholder. */
const NEVER = /NaN|undefined|null|\[object|Infinity|\bchecks\.[a-z_]+|\bvalves_(too_closed|not_known|opening|lifted)\b|\{\w+\}|climate\./;

describe("the card 'Open valves' while the limits are lifted near freezing (W67)", () => {
  it("says it in one line with the sum and the room, in both languages", async () => {
    for (const language of ["en", "pl"]) {
      const shown = await card({ ...LIFTED }, { language });
      expect(shown.present, language).toBe(true);
      expect(shown.sentence, language).toBe(words("valves_lifted", language, { sum: "10", rooms: "Bathroom" }));
      expect(shown.text, language).not.toMatch(NEVER);
      expect(shown.sentence, language).not.toBe(words("valves_open", language));
    }
    expect(words("valves_lifted", "en", { sum: "10", rooms: "Bathroom" })).toBe("10 % open. The limits do not hold now: near freezing (Bathroom).");
  });

  it("has no start or stop sum beside it", async () => {
    const shown = await card({ ...LIFTED });
    expect(shown.text).not.toMatch(/50 ?%|25 ?%/);
    expect(shown.facts).not.toMatch(/starts from|stops below/);
  });

  it("stands in place of the limit's own line: too few valves, a lock, the small rooms", async () => {
    for (const reason of ["valves_too_closed", "valves_not_known", "small_rooms_wait", null]) {
      const shown = await card({ ...LIFTED, reason }, { state: reason === null ? "off" : "on" });
      expect(shown.sentence, String(reason)).toBe(words("valves_lifted", "en", { sum: "10", rooms: "Bathroom" }));
    }
  });

  it("leaves another hold of the plugin's its own sentence, the lifted line beside it", async () => {
    const own: Record<string, string> = { outdoor_cutoff: "valves_cutoff", least_pause: "valves_pause", only_held_valves: "valves_only_held" };
    for (const [reason, key] of Object.entries(own)) {
      const shown = await card({ ...LIFTED, reason, may_start: false }, { state: "on" });
      expect(shown.sentence, reason).toBe(words(key));
      expect(shown.text, reason).toContain(words("valves_lifted", "en", { sum: "10", rooms: "Bathroom" }));
      expect(shown.text, reason).not.toMatch(NEVER);
    }
  });

  it("leaves out 'would not start now if VT called' while a cold room's relay is still opening", async () => {
    const wouldNot = words("valves_would_not_start");
    const opening = await card({ ...LIFTED, may_start: false });
    expect(opening.present).toBe(true);
    expect(opening.text).not.toContain(wouldNot);
    expect(opening.sentence).toBe(words("valves_lifted", "en", { sum: "10", rooms: "Bathroom" }));
    // Not lifted: the sentence is told as before.
    const held = await card({ ...LIFTED, limits_lifted_by: [], reason: "valves_too_closed", may_start: false }, { state: "on", asked: "valves_too_closed" });
    expect(held.text).toContain(wouldNot);
    // Lifted and may start: the other sentence, as before.
    const free = await card({ ...LIFTED, may_start: true });
    expect(free.text).toContain(words("valves_would_start"));
  });

  it("with another hold beside it, still tells that the boiler would not start", async () => {
    const shown = await card({ ...LIFTED, reason: "least_pause", may_start: false }, { state: "on" });
    expect(shown.text).toContain(words("valves_would_not_start"));
  });

  it("names every room that lifts them", async () => {
    const shown = await card({ ...LIFTED, limits_lifted_by: [BATH, CELLAR] });
    expect(shown.sentence).toContain("Bathroom");
    expect(shown.sentence).toContain("Cellar");
    expect(shown.text).not.toMatch(NEVER);
  });

  it("names a room Home Assistant has no state for by something readable, never a raw key or a hole", async () => {
    const shown = await card({ ...LIFTED, limits_lifted_by: ["climate.gone_room"] }, { more: [] });
    expect(shown.present).toBe(true);
    expect(shown.sentence).not.toBe(words("valves_open"));
    expect(shown.text).not.toMatch(/NaN|undefined|null|\[object|\{\w+\}/);
  });

  it("does not say it of a sum it cannot read, and never shows a figure that is none", async () => {
    for (const sum of [undefined, null, Number.NaN, "abc", Number.POSITIVE_INFINITY]) {
      const shown = await card({ ...LIFTED, openings_sum: sum });
      expect(shown.present, String(sum)).toBe(true);
      expect(shown.text, String(sum)).not.toMatch(/NaN|undefined|null|\[object|Infinity|\{\w+\}/);
    }
  });
});

describe("the card leaves the limits as they were where it cannot tell they are lifted", () => {
  const HOLDING = { ...LIFTED, reason: "valves_too_closed", may_start: false };
  const holding = words("valves_holding");

  it("for no room, a null, a missing attribute or anything that is no list of rooms", async () => {
    for (const lifted of [[], null, undefined, "climate.bathroom", 7, true, {}, { 0: BATH }, [null], [7], [""], [["climate.bathroom"]], [{}]]) {
      const shown = await card({ ...HOLDING, limits_lifted_by: lifted }, { state: "on", asked: "valves_too_closed" });
      expect(shown.sentence, JSON.stringify(lifted)).toBe(holding);
      expect(shown.text, JSON.stringify(lifted)).not.toMatch(NEVER);
    }
  });

  it("where the sensor is unavailable or unknown, whatever it says of the rooms", async () => {
    for (const state of ["unavailable", "unknown", ""]) {
      // Home Assistant keeps no attributes of an entity that is unavailable or unknown.
      const shown = await card({}, { state });
      // No card at all, or one that says it is not known: never that the limits are lifted.
      expect(shown.text, state).not.toContain("near freezing");
      if (shown.present) expect(shown.sentence, state).toBe(words("valves_unknown"));
    }
  });

  it("where nobody lifts them: the usual words, free or holding", async () => {
    expect((await card({ ...LIFTED, limits_lifted_by: [] })).sentence).toBe(words("valves_open"));
    const shown = await card({ ...HOLDING, limits_lifted_by: [] }, { state: "on", asked: "valves_too_closed" });
    expect(shown.sentence).toBe(holding);
  });
});
