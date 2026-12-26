// @vitest-environment happy-dom
// W32 (research/2026-12-24-w32-second-alone-spec.md): the Status tab's card "Whose water the boiler
// gives" says, where the circuit the boiler mixes itself heats alone, the same sentence as the status
// line (Control state `heating`, `water_basis` nobody, `heating_on` exactly false, `second_circuit` in
// its phase waiting or heating). Anything wrong, missing or contradictory: the card as before. Written
// from the spec, not from the code.
import { afterEach, describe, expect, it } from "vitest";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const FAHRENHEIT = { config: { unit_system: { temperature: "°F" } } };

afterEach(() => followUnit());

const CONTROL = "sensor.control_state";
const NOBODY_EN = "No call sets the boiler's water now; it waits.";
const NOBODY_PL = "Teraz żadne wołanie nie ustala wody z kotła; woda czeka.";
const ALONE_EN =
  "The boiler heats only the circuit it mixes itself: Floor, setpoint 32.0 °C. The other circuits get no heat now.";
const ALONE_PL =
  "Kocioł grzeje tylko obieg, który sam miesza: Floor, zadana 32,0 °C. Pozostałe obiegi teraz nie dostają ciepła.";
const NO_VALUE_EN = "The boiler heats only the circuit it mixes itself: Floor. The other circuits get no heat now.";
const WAITING_EN =
  "Only the circuit the boiler mixes itself is to heat: Floor. Its device has not taken the setpoint yet.";
const WAITING_PL = "Grzać ma tylko obieg, który kocioł sam miesza: Floor. Jego urządzenie nie przyjęło jeszcze zadanej.";
const ANY_ALONE = /mixes itself|is to heat|sam miesza|kocioł sam/;
const LEAKS = /undefined|NaN|null|\[object|water_source\.|\{\w+\}/;

const NOBODY = {
  heating_on: false,
  water_basis: "nobody",
  water_groups: [],
  water_rooms: [],
  water_unknown_rooms: [],
};
const SECOND = { circuit: "c2", phase: "heating", target: 32, read_back: 32, fault: null };
const ALONE = { ...NOBODY, second_circuit: SECOND };

const without = (attributes: Record<string, unknown>, ...keys: string[]) =>
  Object.fromEntries(Object.entries(attributes).filter(([key]) => !keys.includes(key)));

interface Card {
  present: boolean;
  /** The card's paragraph, whitespace made single. */
  text: string;
}

/** The Status tab with Control state `attributes` in `state`; the card of whose water it is. */
async function card(attributes: Record<string, unknown>, language = "en", state = "heating"): Promise<Card> {
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
    updateComplete: Promise<boolean>;
  };
  element.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    user: { is_admin: true },
    states: { [CONTROL]: { entity_id: CONTROL, state, attributes, last_changed: "", last_updated: "" } },
  } as unknown as HomeAssistant;
  element.installation = {
    entry_id: "e",
    title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [
      { id: "c1", name: "Radiators", control: "unmixed_shared", fixed_temperature: null, max_flow: null, needed: null, zones: [] },
      { id: "c2", name: "Floor", control: "boiler_mixed", fixed_temperature: 32, max_flow: 40, needed: null, zones: [] },
    ],
    signals: {},
    weather: null,
    curve: null,
    short_burn_min: 10,
    entities: { control_state: CONTROL },
  } as unknown as Installation;
  element.texts = () => "";
  document.body.append(element);
  await element.updateComplete;
  const section = (element.shadowRoot as ShadowRoot).querySelector('section[data-card="water-source"]');
  const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
  const result = { present: section !== null, text: clean(section?.querySelector("p")?.textContent) };
  element.remove();
  return result;
}

describe("the card of whose water the boiler gives, while the second circuit heats alone", () => {
  it("says the status line's sentence, in English and in Polish", async () => {
    const found = await card(ALONE);
    expect(found.present).toBe(true);
    expect(found.text).toBe(ALONE_EN);
    expect(found.text).not.toBe(NOBODY_EN);
    expect(found.text).not.toMatch(LEAKS);
    expect((await card(ALONE, "pl")).text).toBe(ALONE_PL);
  });

  it("says it waits for the circuit's device while its phase is waiting", async () => {
    const waiting = { ...ALONE, second_circuit: { ...SECOND, phase: "waiting", read_back: null } };
    expect((await card(waiting)).text).toBe(WAITING_EN);
    expect((await card(waiting, "pl")).text).toBe(WAITING_PL);
  });

  it("leaves the setpoint out where no target is known", async () => {
    for (const target of [null, "warm", NaN, 300]) {
      const found = await card({ ...ALONE, second_circuit: { ...SECOND, target } });
      expect(found.text, String(target)).toBe(NO_VALUE_EN);
      expect(found.text, String(target)).not.toMatch(LEAKS);
    }
  });

  it("names a circuit the installation does not list by its id", async () => {
    const found = await card({ ...ALONE, second_circuit: { ...SECOND, circuit: "ghost" } });
    expect(found.text).toContain("mixes itself: ghost, setpoint 32.0 °C");
    expect(found.text).not.toMatch(LEAKS);
  });

  it("writes the setpoint in Home Assistant's unit", async () => {
    followUnit(FAHRENHEIT);
    const found = await card({ ...ALONE, second_circuit: { ...SECOND, target: 95 } });
    expect(found.text).toContain("setpoint 95.0 °F");
    expect(found.text).not.toContain("°C");
  });

  it("still tells the rooms VT gives nothing for, after the sentence", async () => {
    const found = await card({ ...ALONE, water_unknown_rooms: ["climate.a"] });
    expect(found.text).toBe(`${ALONE_EN} VT gives no data for: climate.a.`);
  });

  // ---- negative: the card as before ----

  it("keeps the old words where the heating command is not exactly off", async () => {
    for (const heating_on of [true, null, undefined, "false", 0]) {
      const found = await card({ ...ALONE, heating_on });
      expect(found.text, String(heating_on)).toBe(NOBODY_EN);
    }
    expect((await card(without(ALONE, "heating_on"))).text).toBe(NOBODY_EN);
    expect((await card(without(ALONE, "heating_on"), "pl")).text).toBe(NOBODY_PL);
  });

  it("keeps the old words where the circuit does nothing for the boiler now", async () => {
    for (const phase of ["idle", "given_back", "not_held", "out_of_reach", "giving_back", "dancing", 7, null]) {
      const found = await card({ ...ALONE, second_circuit: { ...SECOND, phase } });
      expect(found.text, String(phase)).toBe(NOBODY_EN);
    }
    expect((await card({ ...ALONE, second_circuit: without(SECOND, "phase") })).text).toBe(NOBODY_EN);
  });

  it("keeps its own words where a call sets the boiler's water, and none where it is not said", async () => {
    const calling = { ...ALONE, water_basis: "calling", water_groups: ["main"], water_rooms: ["climate.a"] };
    const held = { ...ALONE, water_basis: "held", water_groups: ["main"], water_rooms: ["climate.a"] };
    expect((await card(calling)).text).toContain("Boiler water set by: main curve");
    expect((await card(held)).text).toContain("held after the last call");
    for (const [label, attributes] of [
      ["calling", calling],
      ["held", held],
      ["basis missing", without(ALONE, "water_basis")],
      ["basis unknown", { ...ALONE, water_basis: "dancing" }],
      ["nobody, yet a group", { ...ALONE, water_groups: ["main"] }],
      ["nobody, yet a room", { ...ALONE, water_rooms: ["climate.a"] }],
      ["groups missing", without(ALONE, "water_groups")],
    ] as const) {
      const found = await card(attributes);
      expect(found.text, label).not.toMatch(ANY_ALONE);
      // the same card as without the second circuit's attribute
      expect(found, label).toEqual(await card(without(attributes, "second_circuit")));
    }
  });

  it("keeps the old words where the second circuit is missing, no object, or names no circuit", async () => {
    for (const [label, second] of [
      ["null", null],
      ["a list of one", [SECOND]],
      ["an empty list", []],
      ["a string", "c2"],
      ["a number", 7],
      ["an empty object", {}],
      ["no circuit", without(SECOND, "circuit")],
      ["an empty circuit", { ...SECOND, circuit: "" }],
      ["a circuit of the wrong type", { ...SECOND, circuit: 7 }],
    ] as const) {
      const found = await card({ ...ALONE, second_circuit: second });
      expect(found.text, label).toBe(NOBODY_EN);
    }
    expect((await card(without(ALONE, "second_circuit"))).text).toBe(NOBODY_EN);
  });

  it("keeps the old words where Control state is not heating", async () => {
    for (const state of ["idle", "unavailable", "unknown", "not_allowed", "handed_back"]) {
      const found = await card(ALONE, "en", state);
      expect(found.text, state).not.toMatch(ANY_ALONE);
      expect(found, state).toEqual(await card(without(ALONE, "second_circuit"), "en", state));
    }
  });
});
