// @vitest-environment happy-dom
// W32 (Q2): the Status tab's card of the boiler's own setpoint — a warmer water asked for once, to
// see whether the boiler follows, and the boiler's own lowest water while it holds that above the
// request, told in words from Control state's `setpoint_probe`, `setpoint_probe_value` and
// `boiler_lowest_water`. Nothing where Control state says neither, or says it wrongly: a wrong or
// missing value shows no card, never a guess, and never "undefined", "NaN" or a bare key.
import { afterEach, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };

afterEach(() => followUnit());

/** The integration's texts as the page receives them: a dotted key under `component.<domain>.`. */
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
const LEAKS = /undefined|null|NaN|\[object|boiler_setpoint\.|\{\w+\}/;

type Card = { present: boolean; text: string; page: string };

/** The Status tab with Control state `attributes` (none: no Control state at all); the card. */
async function card(attributes: Record<string, unknown> | null, language = "en"): Promise<Card> {
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  const states =
    attributes === null
      ? {}
      : { [CONTROL]: { entity_id: CONTROL, state: "heating", attributes, last_changed: "", last_updated: "" } };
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
  const section = root.querySelector('section[data-card="boiler-setpoint"]');
  const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
  const result = { present: section !== null, text: clean(section?.textContent), page: clean(root.textContent) };
  element.remove();
  return result;
}

describe("the card of the boiler's own setpoint", () => {
  it("tells a check that runs, with the warmer water it asks for", async () => {
    const shown = await card({ setpoint_probe: "raised", setpoint_probe_value: 45.5 });
    expect(shown.present).toBe(true);
    expect(shown.text).toContain("45.5");
    expect(shown.text).not.toMatch(LEAKS);
  });

  it("tells the check's return, where control asks for its own water again", async () => {
    const raised = await card({ setpoint_probe: "raised", setpoint_probe_value: 45.5 });
    const returning = await card({ setpoint_probe: "returning", setpoint_probe_value: 45.5 });
    expect(returning.present).toBe(true);
    expect(returning.text).not.toBe(raised.text);
    expect(returning.text).not.toMatch(LEAKS);
  });

  it("tells the boiler's own lowest water, in the user's unit and language", async () => {
    const english = await card({ boiler_lowest_water: 43.3 });
    expect(english.present).toBe(true);
    expect(english.text).toContain("43.3");
    expect(english.text).not.toMatch(LEAKS);
    const polish = await card({ boiler_lowest_water: 43.3 }, "pl");
    expect(polish.text).toContain("43,3");
    expect(polish.text).not.toBe(english.text);
    followUnit(FAHRENHEIT);
    const american = await card({ boiler_lowest_water: 109.9 });
    expect(american.text).toContain("109.9");
    expect(american.text).toContain("°F");
  });

  it("is not there where Control state says neither", async () => {
    expect((await card({})).present).toBe(false);
    expect((await card({ water_basis: "calling" })).present).toBe(false);
    expect((await card(null)).present).toBe(false);
  });

  it.each([
    [{ setpoint_probe: "dancing" }],
    [{ setpoint_probe: 3, setpoint_probe_value: "x" }],
    [{ boiler_lowest_water: "warm" }],
    [{ boiler_lowest_water: Number.NaN }],
    [{ boiler_lowest_water: -3 }],
    [{ boiler_lowest_water: 900 }],
    [{ boiler_lowest_water: null, setpoint_probe: null, setpoint_probe_value: 45.5 }],
  ])("shows no card, and no leak, for a wrong value: %j", async (attributes) => {
    const shown = await card(attributes as Record<string, unknown>);
    expect(shown.present).toBe(false);
    expect(shown.page).not.toMatch(LEAKS);
  });

  it("still tells a check that runs where its warmer water is not a number, without it", async () => {
    const shown = await card({ setpoint_probe: "raised", setpoint_probe_value: "x" });
    expect(shown.present).toBe(true);
    expect(shown.text).not.toMatch(LEAKS);
  });
});
