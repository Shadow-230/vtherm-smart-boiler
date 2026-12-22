// @vitest-environment happy-dom
// W33.7 (docs/en/development/plans/plan-w33-outdoor-cutoff.md, W33-D6): the Status tab's "Outdoor cut-off"
// card — where the cut-off's status is told in words: holding, would hold (control does not run
// the boiler), below, no live reading, invalid — with its threshold, band, the value read, where
// it comes from and since when. The Overview and Boiler now say a hold only while it holds; the
// statuses where it does not hold are told here. Nothing where the option is off or the status is
// missing or unknown; a figure that is no number is left out, never invented.
import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };

afterEach(() => followUnit());

/** The integration's texts as the page receives them from Home Assistant: a dotted key under
 * `component.<domain>.`, as in the integration's translation file. */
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

/** Control state "idle" (control runs the boiler) holding the cut-off at 20 °C, 1 K, 25.3 °C read. */
const HOLDING: Record<string, unknown> = {
  outdoor_cutoff: "holding",
  outdoor_cutoff_since: "2026-12-18T08:00:00+00:00",
  outdoor_cutoff_threshold: 20,
  outdoor_cutoff_band: 1,
  curve_outdoor_now: 25.3,
  outdoor_source: "sensor",
};

type Card = { present: boolean; text: string; sentence: string; facts: string; page: string };

/** The Status tab with Control state `state` and `attributes`; the cut-off's card as drawn. */
async function card(
  attributes: Record<string, unknown> | null,
  state = "idle",
  language = "en",
  control: boolean = true,
): Promise<Card> {
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  const states = control
    ? { [CONTROL]: { entity_id: CONTROL, state, attributes, last_changed: "", last_updated: "" } }
    : {};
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
    entities: { control_state: CONTROL },
  } as unknown as Installation;
  element.texts = TEXTS[language as "en" | "pl"];
  document.body.append(element);
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  const section = root.querySelector('section[data-card="cutoff"]');
  const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
  const paragraphs = [...(section?.querySelectorAll("p") ?? [])];
  const result = {
    present: section !== null,
    text: clean(section?.textContent),
    sentence: clean(paragraphs[0]?.textContent),
    facts: clean(section?.querySelector("p.muted.small:not(:last-child)")?.textContent),
    page: clean(root.textContent),
  };
  element.remove();
  return result;
}

/** What the card may never carry: a figure that is none, a raw key or a code. */
const NEVER = /NaN|undefined|null|\[object|Infinity|\bchecks\.[a-z_]+|\b(no_live_reading|would_hold|outdoor_cutoff)\b/;

const words = (key: string, language = "en") => localize(language, `checks.${key}`);

describe("the Status tab's outdoor cut-off card (W33.7)", () => {
  it("tells each status in words of its own: holding, would hold, below, no live reading, invalid", async () => {
    const told = {
      holding: await card({ ...HOLDING }, "idle"),
      would_hold: await card({ ...HOLDING }, "disabled"),
      below: await card({ ...HOLDING, outdoor_cutoff: "below" }),
      no_live_reading: await card({ ...HOLDING, outdoor_cutoff: "no_live_reading", outdoor_source: "held" }),
      invalid: await card({ ...HOLDING, outdoor_cutoff: "invalid", outdoor_cutoff_threshold: null, outdoor_cutoff_band: null }),
    };
    for (const [status, shown] of Object.entries(told)) {
      expect(shown.present, status).toBe(true);
      expect(shown.sentence, status).not.toBe("");
      expect(shown.text, status).not.toMatch(NEVER);
      expect(shown.text, status).toContain(words(`cutoff_${status}`));
    }
    const sentences = Object.values(told).map((shown) => shown.sentence);
    expect(new Set(sentences).size).toBe(5);
  });

  it("says 'would hold' while control does not run the boiler, in every such state, and 'holding' where it does", async () => {
    for (const state of ["disabled", "handed_back", "not_allowed", "waiting_data", "boiler_fault", "unavailable", "unknown"]) {
      const shown = await card({ ...HOLDING }, state);
      expect(shown.sentence, state).toBe(words("cutoff_would_hold"));
    }
    for (const state of ["heating", "idle", "fallback"]) {
      const shown = await card({ ...HOLDING }, state);
      expect(shown.sentence, state).toBe(words("cutoff_holding"));
    }
  });

  it("gives the threshold, the band, the outdoor value, where it comes from and since when", async () => {
    const shown = await card({ ...HOLDING });
    expect(shown.facts).toMatch(/threshold 20(\.0)? °C/);
    expect(shown.facts).toMatch(/band 1(\.0)? °C/);
    expect(shown.facts).toMatch(/outdoors 25\.3 °C/);
    expect(shown.facts).toContain("Boiler's outdoor sensor"); // the integration's own words for the source
    expect(shown.facts).toMatch(/since \S/); // the moment, in the user's way of writing it
    expect(shown.text).not.toMatch(NEVER);
  });

  it("tells each source in its own words, from the integration's texts", async () => {
    const seen: string[] = [];
    for (const source of ["sensor", "weather", "held", "average_24h", "cold_day"]) {
      const shown = await card({ ...HOLDING, outdoor_source: source });
      expect(shown.facts, source).toMatch(/from: \S/);
      expect(shown.text, source).not.toMatch(/\b(average_24h|cold_day)\b/);
      seen.push(shown.facts);
    }
    expect(new Set(seen).size).toBe(5);
  });

  it("says no source it does not know, nor one of the wrong type", async () => {
    for (const source of ["gremlins", "", null, 5, ["sensor"], { s: 1 }]) {
      const shown = await card({ ...HOLDING, outdoor_source: source });
      expect(shown.present, String(source)).toBe(true);
      expect(shown.facts, String(source)).not.toMatch(/from:/);
      expect(shown.text, String(source)).not.toMatch(NEVER);
    }
  });

  it("gives the figures in Home Assistant's unit: °F, the band as a difference", async () => {
    followUnit(FAHRENHEIT);
    // The plugin's attributes are in Home Assistant's unit: 68 °F is 20 °C, a band of 1.8 is 1 K.
    const shown = await card({ ...HOLDING, outdoor_cutoff_threshold: 68, outdoor_cutoff_band: 1.8, curve_outdoor_now: 77.5 });
    expect(shown.facts).toMatch(/threshold 68(\.0)? °F/);
    expect(shown.facts).toMatch(/band 1\.8 °F/);
    expect(shown.facts).toMatch(/outdoors 77\.5 °F/);
    expect(shown.text).not.toMatch(/°C/);
  });

  it("tells it in Polish, with the decimal comma and no raw key", async () => {
    for (const status of ["holding", "below", "no_live_reading", "invalid"]) {
      const shown = await card({ ...HOLDING, outdoor_cutoff: status }, "idle", "pl");
      const english = await card({ ...HOLDING, outdoor_cutoff: status }, "idle", "en");
      expect(shown.sentence, status).toBe(words(`cutoff_${status}`, "pl"));
      expect(shown.sentence, status).not.toBe(english.sentence);
      expect(shown.text, status).not.toMatch(NEVER);
    }
    const holding = await card({ ...HOLDING }, "idle", "pl");
    expect(holding.facts).toMatch(/próg 20(,0)? °C/);
    expect(holding.facts).toMatch(/na zewnątrz 25,3 °C/);
    expect((await card({ ...HOLDING }, "disabled", "pl")).sentence).toBe(words("cutoff_would_hold", "pl"));
  });
});

describe("the Status tab's outdoor cut-off card: no card, nothing invented", () => {
  it("is not there while the option is off", async () => {
    expect((await card({ ...HOLDING, outdoor_cutoff: "off" })).present).toBe(false);
    expect((await card({ outdoor_cutoff: "off", outdoor_cutoff_threshold: null, outdoor_cutoff_band: null })).present).toBe(false);
  });

  it("is not there from a plugin that gives no status, or control that has not run yet", async () => {
    expect((await card({ curve_outdoor_now: 25.3 })).present).toBe(false);
    expect((await card({})).present).toBe(false);
    expect((await card({ outdoor_cutoff: null, outdoor_cutoff_threshold: null })).present).toBe(false);
  });

  it("is not there from a status it does not know or of the wrong type", async () => {
    for (const status of ["gremlins", "HOLDING", "", 1, true, ["holding"], { status: "holding" }]) {
      const shown = await card({ ...HOLDING, outdoor_cutoff: status });
      expect(shown.present, JSON.stringify(status)).toBe(false);
      expect(shown.page, JSON.stringify(status)).not.toMatch(/NaN|undefined|\[object/);
    }
  });

  it("is not there without Control state, or while it is unavailable with no attributes", async () => {
    expect((await card(null, "idle", "en", false)).present).toBe(false);
    expect((await card({}, "unavailable")).present).toBe(false);
    expect((await card(null, "unavailable")).present).toBe(false);
  });

  it("leaves out a figure that is no number, and tells the rest", async () => {
    const bad: [string, unknown[]][] = [
      ["outdoor_cutoff_threshold", [null, "abc", "", Number.NaN, Number.POSITIVE_INFINITY, [20], { v: 20 }, true]],
      ["outdoor_cutoff_band", [null, "abc", "", Number.NaN, Number.POSITIVE_INFINITY, -1, [1], true]],
      ["curve_outdoor_now", [null, "abc", "", Number.NaN, Number.POSITIVE_INFINITY, [25], { v: 25 }, true]],
      ["outdoor_cutoff_since", [null, "abc", "", 5, [1], "2026-13-45T99:00:00Z"]],
    ];
    const word: Record<string, RegExp> = {
      outdoor_cutoff_threshold: /threshold/,
      outdoor_cutoff_band: /band/,
      curve_outdoor_now: /outdoors/,
      outdoor_cutoff_since: /since/,
    };
    for (const [field, values] of bad) {
      for (const value of values) {
        const shown = await card({ ...HOLDING, [field]: value });
        const label = `${field} ${JSON.stringify(value)}`;
        expect(shown.present, label).toBe(true);
        expect(shown.sentence, label).toBe(words("cutoff_holding"));
        expect(shown.facts, label).not.toMatch(word[field]);
        expect(shown.text, label).not.toMatch(NEVER);
      }
    }
  });

  it("is not told a threshold or a band from the wrong unit: nothing is made of a figure the page cannot place", async () => {
    // A threshold of 500 or -300 is no outdoor threshold in either unit.
    for (const value of [500, -300]) {
      const shown = await card({ ...HOLDING, outdoor_cutoff_threshold: value });
      expect(shown.facts, String(value)).not.toMatch(/(^|[^\d])(500|300)(\.0)? °C/);
    }
  });

  it("draws nothing odd with every attribute of the wrong type at once", async () => {
    const shown = await card({
      outdoor_cutoff: "holding",
      outdoor_cutoff_since: {},
      outdoor_cutoff_threshold: "x",
      outdoor_cutoff_band: [],
      curve_outdoor_now: null,
      outdoor_source: 7,
    });
    expect(shown.present).toBe(true);
    expect(shown.text).not.toMatch(NEVER);
  });
});
