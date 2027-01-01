// @vitest-environment happy-dom
// The "VT thresholds" tile beside Zone Boiler Demand (the contract of 2027-01-01, "The page"): with
// no Zone Boiler Demand the tile is as it was; where it decides, the tile is its own — the answer,
// the reason in its own words, the watts asked against the start, the zones that count, VT's power
// threshold with its field and the device threshold in one sentence; where it does not decide now
// or cannot be read, today's tile with a note first. Display only: the one write the tile makes is
// the administrator's own `number.set_value`, as before. Names, ids and words here are stand-ins.
import { describe, expect, it, vi } from "vitest";
import { localize } from "./localize";
import "./thresholds-tile";
import type { HassEntity, HomeAssistant, Installation } from "./types";

const DOMAIN = "vtherm_zone_boiler_demand";
const FIRST_BETA_DOMAIN = "vtherm_fine_grained_demand";
const HEAT_CALL = "binary_sensor.demand_heat_call";
const POWER = "number.power_threshold";
const DEVICE = "number.device_threshold";

type Tile = HTMLElement & { hass: unknown; installation: unknown; past: boolean; updateComplete: Promise<boolean> };

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id, state, attributes, last_changed: "", last_updated: "",
});

const numbers = (power = "400", device = "2"): Record<string, HassEntity> => ({
  [POWER]: entity(POWER, power, { min: 0, max: 10000, step: 50, unit_of_measurement: "W" }),
  [DEVICE]: entity(DEVICE, device, { min: 0, max: 9, step: 1 }),
});

/** A room that waited while VT did not call: today's list of rooms that cannot start the boiler alone. */
const ROOM_X = {
  entity_id: "climate.x", name: "Room X", answer: "never" as const, from_percent: null, decided_by: null, partial: false,
  day: { known_s: 3600, full_s: 3600, waiting_s: 600 }, week: { known_s: 86400, full_s: 7200, waiting_s: 1800 },
};

function installation(over: Record<string, unknown> = {}): Installation {
  return {
    entry_id: "e", title: "Boiler", boiler: { type: null, dhw: "none", condensing: false },
    circuits: [], signals: {}, weather: null, entities: {}, curve: null, short_burn_min: 10,
    vt_thresholds: { devices: DEVICE, power: POWER },
    zones_call: { devices: 2, power_w: 400, zones: [ROOM_X] },
    zone_boiler_demand: { domain: DOMAIN, heat_call: HEAT_CALL },
    ...over,
  } as unknown as Installation;
}

/** ZBD's own words, as Home Assistant's translation function gives them: the key, else "". */
const wordKey = (domain: string, kind: "reason" | "control", code: string) =>
  `component.${domain}.entity.binary_sensor.heat_call.state_attributes.${kind}.state.${code}`;
const WORDS: Record<string, string> = {
  [wordKey(DOMAIN, "reason", "below_limit")]: "The zones ask for less than the start",
  [wordKey(DOMAIN, "reason", "together")]: "The zones ask together for enough",
  [wordKey(DOMAIN, "control", "waiting")]: "Waiting for its first reading",
  [wordKey(DOMAIN, "control", "taken")]: "Another plugin holds the decision",
  [wordKey(DOMAIN, "control", "not_configured")]: "The central boiler is not ready for it",
  [wordKey(DOMAIN, "reason", "evaluation_failed")]: "Its last look failed",
  [wordKey(FIRST_BETA_DOMAIN, "reason", "below_limit")]: "Beta words: below the start",
};

const ACTIVE_OFF = {
  control: "active", answer: "idle", reason: "below_limit", asked_w: 200, vt_power_threshold: 400, end_w: 350,
  temperature_unit: "°C",
  zones_calling: [
    { zone: "Zone A", way: "percent", asked_w: 120 },
    { zone: "Zone B", way: "temperature", shortfall: 0.3 },
  ],
};
const ACTIVE_ON = { ...ACTIVE_OFF, answer: "heat", reason: "together", asked_w: 500 };

interface Setup {
  zbd?: HassEntity | null;
  states?: Record<string, HassEntity>;
  admin?: boolean;
  language?: string;
  installation?: Installation;
  /** `"missing"`: no `loadBackendTranslation`; `"fails"`: it rejects; else the reader's words. */
  words?: Record<string, string> | "missing" | "fails" | ((key: string) => unknown);
  callService?: (...args: unknown[]) => Promise<unknown>;
}

function hassOf(setup: Setup, load = vi.fn()): HomeAssistant {
  const language = setup.language ?? "en";
  const words = setup.words ?? WORDS;
  if (words !== "missing") {
    load.mockImplementation(async () => {
      if (words === "fails") throw new Error("no texts");
      return (key: string) => (typeof words === "function" ? words(key) : (words[key] ?? ""));
    });
  }
  return {
    language, locale: { language }, user: { is_admin: setup.admin ?? true },
    states: { ...numbers(), ...(setup.zbd === null || setup.zbd === undefined ? {} : { [HEAT_CALL]: setup.zbd }), ...(setup.states ?? {}) },
    callWS: vi.fn(), callService: setup.callService ?? vi.fn(async () => undefined),
    ...(words === "missing" ? {} : { loadBackendTranslation: load }),
  } as unknown as HomeAssistant;
}

async function settle(element: Tile): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 0));
  await element.updateComplete;
  await new Promise((resolve) => setTimeout(resolve, 0));
  await element.updateComplete;
}

async function mount(setup: Setup = {}) {
  const load = vi.fn();
  const hass = hassOf(setup, load);
  const element = document.createElement("vtherm-smart-boiler-vt-thresholds") as Tile;
  element.hass = hass;
  element.installation = setup.installation ?? installation();
  document.body.append(element);
  await settle(element);
  const root = element.shadowRoot as ShadowRoot;
  return { element, root, hass, load };
}

const flat = (text: string | null | undefined) => (text ?? "").replace(/[  ]/g, " ").replace(/\s+/g, " ").trim();
const textOf = (root: ParentNode) => flat(root.textContent);
const titleOf = (root: ShadowRoot) => flat(root.querySelector("#vt-title, .label, .title, h2, h3")?.textContent);

/** The fixed words of a translated sentence, its placeholders cut out. */
function fragments(language: string, key: string): string[] {
  const text = localize(language, key);
  expect(text, `${language} ${key} has no text`).not.toBe(key);
  return text.split(/\{\w+\}/).map((part) => part.trim()).filter(Boolean);
}
function expectSentence(text: string, language: string, key: string, values: string[] = []): void {
  for (const part of fragments(language, key)) expect(text, `${language} ${key}: "${part}"`).toContain(part);
  for (const value of values) expect(text, `${language} ${key}: ${value}`).toContain(value);
}
function expectNoSentence(text: string, language: string, key: string): void {
  // The sentence with any values: another one may share some of its words.
  const escaped = fragments(language, key).map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  expect(text, `${language} ${key}`).not.toMatch(new RegExp(escaped.join(".*")));
}

const RAW = /undefined|NaN|\[object|Infinity|\bnull\b|\{\w+\}|zone_boiler_demand\.|vt_thresholds\./;
/** A snake_case word left on the page is a bare code. */
const BARE_CODE = /\b[a-z]+(?:_[a-z]+)+\b/;

function barWidth(root: ShadowRoot): number | null {
  const bar = root.querySelector(".bar");
  if (!bar) return null;
  const widths = [bar, ...bar.querySelectorAll("*")]
    .map((node) => /width:\s*([\d.]+)%/.exec(node.getAttribute("style") ?? "")?.[1])
    .filter((value): value is string => value != null);
  return widths.length ? Number(widths[widths.length - 1]) : null;
}

const inputs = (root: ShadowRoot) => [...root.querySelectorAll("input")] as HTMLInputElement[];
const setButtons = (root: ShadowRoot) => [...root.querySelectorAll("button.set")] as HTMLButtonElement[];

describe("without Zone Boiler Demand: today's tile", () => {
  const TODAY = async (over: Record<string, unknown>) => {
    const { root } = await mount({ installation: installation(over) });
    const text = textOf(root);
    expect(titleOf(root)).toBe(localize("en", "vt_thresholds.title"));
    expect(root.querySelectorAll(".rows > .row")).toHaveLength(2);
    expect(inputs(root)).toHaveLength(2);
    expect(setButtons(root)).toHaveLength(2);
    expectSentence(text, "en", "vt_thresholds.hint");
    expectSentence(text, "en", "vt_thresholds.alone_title");
    expect(text).toContain("Room X");
    expect(text).toContain("400 W");
    expect(root.querySelector(".demand-note")).toBeNull();
    expect(root.querySelector(".bar")).toBeNull();
    expect(text).not.toContain("Zone Boiler Demand");
    return root;
  };

  it.each([
    ["missing", { zone_boiler_demand: undefined }],
    ["null", { zone_boiler_demand: null }],
    ["an empty record", { zone_boiler_demand: {} }],
    ["with no domain", { zone_boiler_demand: { heat_call: HEAT_CALL } }],
    ["with an empty domain", { zone_boiler_demand: { domain: "", heat_call: HEAT_CALL } }],
    ["a domain that is no string", { zone_boiler_demand: { domain: 7, heat_call: HEAT_CALL } }],
    ["a string", { zone_boiler_demand: DOMAIN }],
    ["a list", { zone_boiler_demand: [DOMAIN] }],
  ])("is unchanged where the plugin's field is %s", async (_name, over) => {
    await TODAY(over);
  });

  it("is unchanged too where an entity of that name exists but the plugin names none", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "on", ACTIVE_ON), installation: installation({ zone_boiler_demand: null }) });
    expect(root.querySelector(".demand-note")).toBeNull();
    expect(textOf(root)).not.toContain("Zone Boiler Demand");
    expect(root.querySelectorAll(".rows > .row")).toHaveLength(2);
  });

  it("asks Home Assistant for no texts of Zone Boiler Demand", async () => {
    const { load } = await mount({ installation: installation({ zone_boiler_demand: null }) });
    for (const call of load.mock.calls) expect(call[1]).not.toBe(DOMAIN);
  });

  it("says nothing at all where VT's thresholds are not asked (null or missing), with or without Zone Boiler Demand", async () => {
    for (const vt_thresholds of [null, undefined]) {
      for (const zbd of [null, entity(HEAT_CALL, "on", ACTIVE_ON)]) {
        const { root, element } = await mount({ zbd, installation: installation({ vt_thresholds }) });
        expect(root.querySelector(".card"), `${vt_thresholds} ${zbd?.state}`).toBeNull();
        expect(textOf(root)).toBe("");
        element.remove();
      }
    }
  });
});

// W66 (docs/en/development/plans/plan-w66-small-rooms.md): among the rooms that cannot start the
// boiler alone, one the user marked as too small to heat alone is told by its mark.
describe("a room marked as too small to heat alone", () => {
  const SAID: Record<string, string> = { en: "only with others (your mark)", pl: "tylko z innymi (Twoje oznaczenie)" };
  const shown = async (zone: Record<string, unknown>, language = "en") => {
    const zones = [{ ...ROOM_X, ...zone }];
    const { root, element } = await mount({
      language, installation: installation({ zone_boiler_demand: null, zones_call: { devices: 2, power_w: 400, zones } }),
    });
    const text = textOf(root);
    element.remove();
    return text;
  };

  it.each(["en", "pl"])("is told by the mark and with its wait, whatever VT's answer (%s)", async (language) => {
    for (const answer of ["yes", "from", "above", "never"]) {
      const text = await shown({ answer, from_percent: answer === "from" || answer === "above" ? 54 : null, marked: true }, language);
      expect(text, answer).toContain("Room X");
      expect(text, answer).toContain(SAID[language]);
      expect(text, answer).not.toContain("54 %");
      expect(text, answer).not.toMatch(RAW);
    }
  });

  it("is told as today without a mark or from an older plugin, and not at all where VT's answer is not known", async () => {
    for (const marked of [false, undefined, null, "yes"]) {
      const text = await shown({ answer: "from", from_percent: 54, marked });
      expect(text, String(marked)).toContain("54 %");
      expect(text, String(marked)).not.toContain(SAID.en);
      expect(await shown({ answer: "yes", marked }), String(marked)).not.toContain("Room X");
    }
    expect(await shown({ answer: "unknown", marked: true })).not.toContain("Room X");
  });
});

describe("where Zone Boiler Demand decides", () => {
  it("says Heat where it says on, and No heat where it says off, under its own title", async () => {
    const on = await mount({ zbd: entity(HEAT_CALL, "on", ACTIVE_ON) });
    expect(titleOf(on.root)).toBe(localize("en", "zone_boiler_demand.title"));
    expect(titleOf(on.root)).toContain("Zone Boiler Demand");
    expect(textOf(on.root)).toContain(localize("en", "zone_boiler_demand.heat"));
    expect(textOf(on.root)).not.toContain(localize("en", "zone_boiler_demand.no_heat"));
    on.element.remove();

    const off = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    expect(titleOf(off.root)).toBe(localize("en", "zone_boiler_demand.title"));
    expect(textOf(off.root)).toContain(localize("en", "zone_boiler_demand.no_heat"));
    expect(off.root.querySelector(".demand-note")).toBeNull();
    expect(titleOf(off.root)).not.toBe(localize("en", "vt_thresholds.title"));
  });

  it("does not show the hints of VT's thresholds nor the list of the rooms that cannot start the boiler alone", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    const text = textOf(root);
    expectNoSentence(text, "en", "vt_thresholds.hint");
    expectNoSentence(text, "en", "vt_thresholds.alone_title");
    expectNoSentence(text, "en", "vt_thresholds.alone_hint");
    expect(text).not.toContain("Room X");
    expect(root.querySelector(".alone")).toBeNull();
    const hintOne = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), states: numbers("400", "1") });
    expectNoSentence(textOf(hintOne.root), "en", "vt_thresholds.hint_one");
  });

  it("tells the reason in Zone Boiler Demand's own words, asked of Home Assistant for its domain", async () => {
    const { root, load } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    expect(load).toHaveBeenCalledWith("entity", DOMAIN);
    expect(textOf(root)).toContain(WORDS[wordKey(DOMAIN, "reason", "below_limit")]);
    expect(textOf(root)).not.toContain("below_limit");
  });

  it("asks for the domain the plugin names: the first beta's too", async () => {
    const { root, load } = await mount({
      zbd: entity(HEAT_CALL, "off", ACTIVE_OFF),
      installation: installation({ zone_boiler_demand: { domain: FIRST_BETA_DOMAIN, heat_call: HEAT_CALL } }),
    });
    expect(load).toHaveBeenCalledWith("entity", FIRST_BETA_DOMAIN);
    expect(textOf(root)).toContain(WORDS[wordKey(FIRST_BETA_DOMAIN, "reason", "below_limit")]);
    // Not the other domain's words.
    expect(textOf(root)).not.toContain(WORDS[wordKey(DOMAIN, "reason", "below_limit")]);
  });

  it("leaves the reason out, never the bare code, where Home Assistant has no text for it", async () => {
    const withWords = (words: Setup["words"], reason: unknown = "below_limit") =>
      mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, reason }), words });
    for (const [name, words] of [
      ["no texts", {}],
      ["a reader that gives an empty text", () => ""],
      ["a reader that gives nothing", () => undefined],
      ["a reader that gives null", () => null],
      ["a reader that gives a number", () => 7],
      ["no loadBackendTranslation", "missing"],
      ["a loadBackendTranslation that fails", "fails"],
    ] as const) {
      const { root, element } = await withWords(words);
      const text = textOf(root);
      expect(text, name).not.toContain("below_limit");
      expect(text, name).not.toMatch(RAW);
      expect(text, name).not.toMatch(BARE_CODE);
      // The rest of the tile is there.
      expect(text, name).toContain(localize("en", "zone_boiler_demand.no_heat"));
      expect(text, name).toContain("Zone A");
      element.remove();
    }
    // A code with a text in Home Assistant's own words stays the same as a word it does not know.
    const unknown = await withWords(WORDS, "gremlins");
    expect(textOf(unknown.root)).not.toContain("gremlins");
    expect(textOf(unknown.root)).not.toMatch(BARE_CODE);
  });

  it("leaves out a reason that is not a word of a-z and underscores, whatever the reader would say", async () => {
    const reader = (key: string) => (key.endsWith("state.Below") || key.endsWith("state.x y") ? "a word" : "");
    for (const reason of ["Below", "x y", "", 7, null, ["below_limit"]]) {
      const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, reason }), words: reader });
      expect(textOf(root), JSON.stringify(reason)).not.toContain("a word");
      expect(textOf(root), JSON.stringify(reason)).not.toMatch(RAW);
      element.remove();
    }
  });

  it("tells the watts asked against the start in a sentence, with a bar as wide as the share", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    expectSentence(textOf(root), "en", "zone_boiler_demand.asked_start", ["200", "400"]);
    expect(barWidth(root)).toBeCloseTo(50, 1);
  });

  it("tells the watts asked against the end while it heats, and the bar stops at its full width above the start", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "on", ACTIVE_ON) });
    expectSentence(textOf(root), "en", "zone_boiler_demand.asked_end", ["500", "350"]);
    expect(barWidth(root)).toBeCloseTo(100, 1);
  });

  it("tells the watts asked alone where the start is not known, and no bar wider than it can be", async () => {
    for (const vt_power_threshold of [null, 0, "400", -1, NaN, undefined]) {
      const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, vt_power_threshold }) });
      const text = textOf(root);
      expectSentence(text, "en", "zone_boiler_demand.asked", ["200"]);
      expectNoSentence(text, "en", "zone_boiler_demand.asked_start");
      expect(text).not.toMatch(RAW);
      const width = barWidth(root);
      expect(width === null || (width >= 0 && width <= 100), JSON.stringify(vt_power_threshold)).toBe(true);
      element.remove();
    }
  });

  it("tells no sentence of the watts and draws no bar where the watts asked are not known", async () => {
    for (const asked_w of [null, undefined, "200", -5, NaN, Infinity, true, [], {}]) {
      const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, asked_w }) });
      const text = textOf(root);
      for (const key of ["asked", "asked_start", "asked_end"]) expectNoSentence(text, "en", `zone_boiler_demand.${key}`);
      expect(root.querySelector(".bar"), JSON.stringify(asked_w)).toBeNull();
      expect(text).not.toMatch(RAW);
      element.remove();
    }
  });

  it("names the zones that count, each with its figure: watts, and the shortfall in the language's decimals", async () => {
    const en = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    const enText = textOf(en.root);
    expectSentence(enText, "en", "zone_boiler_demand.zones");
    expect(enText).toContain("Zone A");
    expect(enText).toContain("120");
    expect(enText).toContain("Zone B");
    expect(enText).toContain("0.3 °C");
    en.element.remove();

    const pl = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), language: "pl" });
    const plText = textOf(pl.root);
    expectSentence(plText, "pl", "zone_boiler_demand.zones");
    expect(plText).toContain("Zone B");
    expect(plText).toContain("0,3 °C");
    expect(plText).not.toContain("0.3");
    expect(plText).not.toMatch(RAW);
  });

  it("writes a shortfall in the unit Zone Boiler Demand gives, and leaves out one that has no valid unit", async () => {
    const fahrenheit = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, temperature_unit: "°F" }) });
    expect(textOf(fahrenheit.root)).toContain("0.3 °F");
    expect(textOf(fahrenheit.root)).not.toContain("0.3 °C");
    fahrenheit.element.remove();
    for (const temperature_unit of ["K", undefined, null, 7]) {
      const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, temperature_unit }) });
      expect(textOf(root), String(temperature_unit)).not.toContain("0.3");
      expect(textOf(root)).toContain("Zone B"); // the zone stays, its figure is not known
      expect(textOf(root)).not.toMatch(RAW);
      element.remove();
    }
  });

  it("leaves out a zone without a name or no record, and every zone where the list is no list", async () => {
    const zones = [null, 5, "Zone X", { way: "percent", asked_w: 10 }, { zone: "", way: "percent", asked_w: 10 }, { zone: 3, way: "percent", asked_w: 10 },
      { zone: "Zone A", way: "percent", asked_w: 120 }];
    const some = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, zones_calling: zones }) });
    expect(textOf(some.root)).toContain("Zone A");
    expect(textOf(some.root)).not.toContain("Zone X");
    expect(textOf(some.root)).not.toMatch(RAW);
    some.element.remove();
    for (const list of [undefined, null, "Zone A", 7, {}, []]) {
      const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, zones_calling: list }) });
      expect(textOf(root), JSON.stringify(list)).not.toContain("Zone A");
      expectNoSentence(textOf(root), "en", "zone_boiler_demand.zones");
      expect(textOf(root)).toContain(localize("en", "zone_boiler_demand.no_heat")); // the rest of the tile stands
      element.remove();
    }
  });

  it("shows VT's power threshold with its value and, for an administrator, its field and Set", async () => {
    const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    expect(textOf(root)).toContain("400 W");
    const [field] = inputs(root);
    expect(inputs(root)).toHaveLength(1); // the device threshold has none
    expect(field.getAttribute("min")).toBe("0");
    expect(field.getAttribute("max")).toBe("10000");
    expect(setButtons(root)).toHaveLength(1);
    expect(setButtons(root)[0].disabled).toBe(true); // nothing typed yet
    element.remove();
  });

  it("sets the power threshold through number.set_value with what was typed, and nothing else", async () => {
    const { root, element, hass } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    const events: Event[] = [];
    element.addEventListener("installation-changed", (event) => events.push(event));
    const [field] = inputs(root);
    field.value = "450";
    field.dispatchEvent(new Event("input"));
    await element.updateComplete;
    const [set] = setButtons(root);
    expect(set.disabled).toBe(false);
    set.click();
    await settle(element);
    expect(hass.callService).toHaveBeenCalledTimes(1);
    expect(hass.callService).toHaveBeenCalledWith("number", "set_value", { entity_id: POWER, value: 450 });
    expect(events).toHaveLength(1); // the plugin judges the rooms again
  });

  it("takes no value the entity would refuse: out of its range, not a number, the same, empty", async () => {
    const { root, element, hass } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    const [field] = inputs(root);
    for (const typed of ["-5", "10001", "abc", "", "400", "NaN", "1e999"]) {
      field.value = typed;
      field.dispatchEvent(new Event("input"));
      await element.updateComplete;
      const [set] = setButtons(root);
      expect(set.disabled, `"${typed}"`).toBe(true);
      set.click();
      field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
      await settle(element);
    }
    expect(hass.callService).not.toHaveBeenCalled();
  });

  it("says Home Assistant's refusal and does not fail, the typed value kept", async () => {
    const callService = vi.fn(async () => {
      throw new Error("refused by the entity");
    });
    const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), callService });
    const [field] = inputs(root);
    field.value = "450";
    field.dispatchEvent(new Event("input"));
    await element.updateComplete;
    setButtons(root)[0].click();
    await settle(element);
    expect(callService).toHaveBeenCalledTimes(1);
    expect(root.querySelector("[role=alert]")?.textContent).toContain("refused by the entity");
    expect(textOf(root)).not.toMatch(RAW);
  });

  it("shows the power threshold without a field to another user, whoever is not an administrator", async () => {
    const other = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), admin: false });
    expect(textOf(other.root)).toContain("400 W");
    expect(inputs(other.root)).toHaveLength(0);
    expect(setButtons(other.root)).toHaveLength(0);
    other.element.remove();
    // No user at all in the hass object.
    const bare = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    bare.element.hass = { ...bare.hass, user: undefined };
    await settle(bare.element);
    expect(inputs(bare.root)).toHaveLength(0);
    expect(setButtons(bare.root)).toHaveLength(0);
    expect(textOf(bare.root)).toContain("400 W");
  });

  it("has no field for the power threshold where it is not found or not picked", async () => {
    const cases: [string, Setup][] = [
      ["not found", { states: { [POWER]: undefined as unknown as HassEntity } }],
      ["not picked", { installation: installation({ vt_thresholds: { devices: DEVICE, power: null } }) }],
    ];
    for (const [name, setup] of cases) {
      const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), ...setup });
      expect(inputs(root), name).toHaveLength(0);
      expect(setButtons(root), name).toHaveLength(0);
      expect(textOf(root), name).not.toMatch(RAW);
      element.remove();
    }
  });

  it("tells the device threshold in one sentence, with no field: a number", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), states: numbers("400", "3") });
    expectSentence(textOf(root), "en", "zone_boiler_demand.device", ["3"]);
    expect(inputs(root)).toHaveLength(1); // the power threshold's only
  });

  it("tells the device threshold as off, or as not found", async () => {
    const off = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), states: numbers("400", "0") });
    expectSentence(textOf(off.root), "en", "zone_boiler_demand.device");
    expect(textOf(off.root)).toContain(localize("en", "vt_thresholds.off"));
    off.element.remove();
    const gone = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), states: { [DEVICE]: undefined as unknown as HassEntity } });
    expectSentence(textOf(gone.root), "en", "zone_boiler_demand.device");
    expect(textOf(gone.root)).toContain(localize("en", "vt_thresholds.missing"));
    expect(inputs(gone.root)).toHaveLength(1);
    gone.element.remove();
    const unread = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), states: { [DEVICE]: entity(DEVICE, "unavailable") } });
    expect(textOf(unread.root)).not.toMatch(RAW);
  });

  it("tells no sentence of the device threshold where it is not picked", async () => {
    const { root } = await mount({
      zbd: entity(HEAT_CALL, "off", ACTIVE_OFF),
      installation: installation({ vt_thresholds: { devices: null, power: POWER } }),
    });
    expectNoSentence(textOf(root), "en", "zone_boiler_demand.device");
    expect(inputs(root)).toHaveLength(1);
  });

  it("shows neither threshold, and no field, where none is picked", async () => {
    const { root } = await mount({
      zbd: entity(HEAT_CALL, "off", ACTIVE_OFF),
      installation: installation({ vt_thresholds: { devices: null, power: null } }),
    });
    expect(inputs(root)).toHaveLength(0);
    expectNoSentence(textOf(root), "en", "zone_boiler_demand.device");
    expect(textOf(root)).toContain(localize("en", "zone_boiler_demand.no_heat"));
    expect(textOf(root)).not.toMatch(RAW);
  });

  it("tells its words in Polish, from the page's own Polish texts", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF), language: "pl", words: {} });
    const text = textOf(root);
    expect(text).toContain(localize("pl", "zone_boiler_demand.no_heat"));
    expectSentence(text, "pl", "zone_boiler_demand.asked_start", ["200", "400"]);
    expect(localize("pl", "zone_boiler_demand.no_heat")).not.toBe(localize("en", "zone_boiler_demand.no_heat"));
    expect(text).not.toMatch(RAW);
  });
});

describe("a past moment picked on the Overview", () => {
  it("does not tell what Zone Boiler Demand answers now as that moment's; the thresholds stay", async () => {
    const { root, element } = await mount({ zbd: entity(HEAT_CALL, "on", ACTIVE_ON) });
    element.past = true;
    await settle(element);
    const text = textOf(root);
    expect(titleOf(root)).toBe(localize("en", "zone_boiler_demand.title"));
    expect(text).toContain(localize("en", "zone_boiler_demand.past"));
    expect(root.querySelector(".answer")).toBeNull();
    expect(root.querySelector(".bar")).toBeNull();
    expect(text).not.toContain("Zone A");
    expect(text).not.toContain(WORDS[wordKey(DOMAIN, "reason", "together")]);
    expect(inputs(root)).toHaveLength(1);
    expectSentence(text, "en", "zone_boiler_demand.device", ["2"]);
    element.past = false;
    await settle(element);
    expect(root.querySelector(".answer")).not.toBeNull();
    expect(textOf(root)).not.toContain(localize("en", "zone_boiler_demand.past"));
  });
});

describe("where Zone Boiler Demand does not decide now, or cannot be read", () => {
  const ASIDE = { ...ACTIVE_OFF, control: "waiting", reason: "together" };

  /** Today's tile below the note: VT's title, both thresholds with their fields, the hint — but where
   * VT's thresholds do not decide either — and the rooms. */
  function expectTodaysTile(root: ShadowRoot, hint = true): void {
    const text = textOf(root);
    expect(titleOf(root)).toBe(localize("en", "vt_thresholds.title"));
    expect(root.querySelectorAll(".rows > .row")).toHaveLength(2);
    expect(inputs(root)).toHaveLength(2);
    if (hint) expectSentence(text, "en", "vt_thresholds.hint");
    else expectNoSentence(text, "en", "vt_thresholds.hint");
    expect(text).toContain("Room X");
    expect(root.querySelector(".bar")).toBeNull();
    expect(text).not.toContain(localize("en", "zone_boiler_demand.no_heat"));
  }

  /** The note comes before today's rows. */
  function expectNoteFirst(root: ShadowRoot): Element {
    const note = root.querySelector(".demand-note");
    expect(note).not.toBeNull();
    const rows = root.querySelector(".rows") as Element;
    expect(Boolean((note as Element).compareDocumentPosition(rows) & Node.DOCUMENT_POSITION_FOLLOWING)).toBe(true);
    return note as Element;
  }

  it.each([
    ["waiting", "off"], ["waiting", "on"], ["waiting", "unknown"], ["unsupported", "off"],
    ["active", "unknown"],
  ])("says it does not decide, and leaves VT's thresholds to decide: control %s, state %s", async (control, state) => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, state, { ...ASIDE, control }) });
    const note = expectNoteFirst(root);
    expect(flat(note.textContent)).toContain("Zone Boiler Demand does not decide now; VT's thresholds do.");
    expectSentence(flat(note.textContent), "en", "zone_boiler_demand.aside");
    expectTodaysTile(root);
    // It gives no figure here.
    expectNoSentence(textOf(root), "en", "zone_boiler_demand.asked_start");
    expect(textOf(root)).not.toContain("Zone A");
  });

  it("says why in Zone Boiler Demand's own words, and never a bare code", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ASIDE) });
    const note = flat(expectNoteFirst(root).textContent);
    // VT does not ask it: that is why, not the reason of an answer nobody takes.
    expect(note).toContain(WORDS[wordKey(DOMAIN, "control", "waiting")]);
    expect(note).not.toContain(WORDS[wordKey(DOMAIN, "reason", "together")]);
    expect(note).not.toMatch(BARE_CODE);

    // VT asks it and it has no answer: its reason says why.
    const failed = { ...ASIDE, control: "active", answer: "defer", reason: "evaluation_failed" };
    const silent = await mount({ zbd: entity(HEAT_CALL, "unknown", failed) });
    expect(flat(expectNoteFirst(silent.root).textContent)).toContain(WORDS[wordKey(DOMAIN, "reason", "evaluation_failed")]);
    silent.element.remove();

    for (const words of [{}, "missing", "fails"] as const) {
      const bare = await mount({ zbd: entity(HEAT_CALL, "off", { ...ASIDE, reason: "probe_code" }), words });
      const text = flat(expectNoteFirst(bare.root).textContent);
      expect(text).toContain("Zone Boiler Demand does not decide now");
      expect(text).not.toMatch(BARE_CODE);
      expect(text).not.toMatch(RAW);
      expect(text).not.toMatch(/\bwaiting\b/i);
      expect(textOf(bare.root)).not.toContain("probe_code");
      bare.element.remove();
    }
  });

  it.each([["taken", "unknown"], ["taken", "off"], ["not_configured", "on"]])(
    "does not say that VT's thresholds decide where they do not either: control %s, state %s",
    async (control, state) => {
      const { root } = await mount({ zbd: entity(HEAT_CALL, state, { ...ASIDE, control }) });
      const note = flat(expectNoteFirst(root).textContent);
      expectSentence(note, "en", "zone_boiler_demand.aside_plain");
      expectNoSentence(note, "en", "zone_boiler_demand.aside");
      expect(note).not.toContain("VT's thresholds do");
      expect(note).toContain(WORDS[wordKey(DOMAIN, "control", control)]);
      expectTodaysTile(root, false);
    },
  );

  it.each([
    ["an unavailable state", entity(HEAT_CALL, "unavailable", ACTIVE_OFF)],
    ["a state it does not know", entity(HEAT_CALL, "maybe", ACTIVE_OFF)],
    ["control that is none of the five", entity(HEAT_CALL, "off", { ...ACTIVE_OFF, control: "gremlins" })],
    ["an answer that contradicts the state", entity(HEAT_CALL, "off", { ...ACTIVE_OFF, answer: "heat" })],
    ["attributes that are missing", { ...entity(HEAT_CALL, "off"), attributes: null } as unknown as HassEntity],
  ])("says its answer cannot be read: %s", async (_name, zbd) => {
    const { root } = await mount({ zbd });
    const note = flat(expectNoteFirst(root).textContent);
    expectSentence(note, "en", "zone_boiler_demand.unseen");
    expectNoSentence(note, "en", "zone_boiler_demand.aside");
    expectTodaysTile(root);
    expect(textOf(root)).not.toMatch(RAW);
  });

  it("says its answer cannot be read where the entity is missing from Home Assistant, or the plugin names none", async () => {
    for (const heat_call of [null, HEAT_CALL]) {
      const { root, element } = await mount({
        zbd: null,
        installation: installation({ zone_boiler_demand: { domain: DOMAIN, heat_call } }),
      });
      expectSentence(flat(expectNoteFirst(root).textContent), "en", "zone_boiler_demand.unseen");
      expectTodaysTile(root);
      element.remove();
    }
  });

  it("keeps the two thresholds' fields working, as in today's tile", async () => {
    const { root, element, hass } = await mount({ zbd: entity(HEAT_CALL, "off", ASIDE) });
    const [devices, power] = inputs(root);
    devices.value = "3";
    devices.dispatchEvent(new Event("input"));
    power.value = "450";
    power.dispatchEvent(new Event("input"));
    await element.updateComplete;
    const [setDevices, setPower] = setButtons(root);
    setDevices.click();
    await settle(element);
    setPower.click();
    await settle(element);
    expect(hass.callService).toHaveBeenNthCalledWith(1, "number", "set_value", { entity_id: DEVICE, value: 3 });
    expect(hass.callService).toHaveBeenNthCalledWith(2, "number", "set_value", { entity_id: POWER, value: 450 });
  });

  it("tells the note in Polish, in the page's own texts", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ASIDE), language: "pl", words: {} });
    const note = flat(expectNoteFirst(root).textContent);
    expectSentence(note, "pl", "zone_boiler_demand.aside");
    expect(localize("pl", "zone_boiler_demand.aside")).not.toBe(localize("en", "zone_boiler_demand.aside"));
    expect(note).not.toMatch(RAW);
  });

  it("draws no note where the tile itself is not drawn (VT's thresholds not asked)", async () => {
    const { root } = await mount({ zbd: entity(HEAT_CALL, "off", ASIDE), installation: installation({ vt_thresholds: null }) });
    expect(root.querySelector(".demand-note")).toBeNull();
    expect(textOf(root)).toBe("");
  });
});

describe("as Home Assistant's states change", () => {
  it("goes from Zone Boiler Demand's own tile to today's with a note, and back", async () => {
    const { root, element, hass } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    expect(titleOf(root)).toBe(localize("en", "zone_boiler_demand.title"));
    expect(root.querySelector(".demand-note")).toBeNull();

    const change = async (zbd: HassEntity) => {
      element.hass = { ...hass, states: { ...hass.states, [HEAT_CALL]: zbd } };
      await settle(element);
    };

    await change(entity(HEAT_CALL, "unknown", { ...ACTIVE_OFF, control: "taken" }));
    expect(titleOf(root)).toBe(localize("en", "vt_thresholds.title"));
    expectSentence(flat(root.querySelector(".demand-note")?.textContent), "en", "zone_boiler_demand.aside_plain");
    expect(inputs(root)).toHaveLength(2);
    expect(textOf(root)).toContain("Room X");
    expect(root.querySelector(".bar")).toBeNull();

    await change(entity(HEAT_CALL, "unavailable"));
    expectSentence(flat(root.querySelector(".demand-note")?.textContent), "en", "zone_boiler_demand.unseen");
    expect(inputs(root)).toHaveLength(2);

    await change(entity(HEAT_CALL, "on", ACTIVE_ON));
    expect(titleOf(root)).toBe(localize("en", "zone_boiler_demand.title"));
    expect(root.querySelector(".demand-note")).toBeNull();
    expect(textOf(root)).toContain(localize("en", "zone_boiler_demand.heat"));
    expect(textOf(root)).not.toContain("Room X");
    expect(inputs(root)).toHaveLength(1);
    expect(barWidth(root)).toBeCloseTo(100, 1);

    await change(entity(HEAT_CALL, "off", ACTIVE_OFF));
    expect(textOf(root)).toContain(localize("en", "zone_boiler_demand.no_heat"));
    expect(barWidth(root)).toBeCloseTo(50, 1);
  });

  it("drops Zone Boiler Demand's tile at once where the entity disappears, and keeps the fields it typed for VT's thresholds", async () => {
    const { root, element, hass } = await mount({ zbd: entity(HEAT_CALL, "off", { ...ACTIVE_OFF, control: "waiting" }) });
    const [devices] = inputs(root);
    devices.value = "5";
    devices.dispatchEvent(new Event("input"));
    await element.updateComplete;
    const states = { ...hass.states };
    delete states[HEAT_CALL];
    element.hass = { ...hass, states };
    await settle(element);
    expectSentence(flat(root.querySelector(".demand-note")?.textContent), "en", "zone_boiler_demand.unseen");
    expect(inputs(root)[0].value).toBe("5");
  });

  it("stays where it was where the installation stops naming Zone Boiler Demand", async () => {
    const { root, element } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    element.installation = installation({ zone_boiler_demand: null });
    await settle(element);
    expect(titleOf(root)).toBe(localize("en", "vt_thresholds.title"));
    expect(root.querySelector(".demand-note")).toBeNull();
    expect(textOf(root)).toContain("Room X");
  });

  it("reads the words again once the page's language changes, and does not fail while they load", async () => {
    const { root, element, hass, load } = await mount({ zbd: entity(HEAT_CALL, "off", ACTIVE_OFF) });
    const english = WORDS[wordKey(DOMAIN, "reason", "below_limit")];
    expect(load).toHaveBeenCalledTimes(1);
    expect(textOf(root)).toContain(english);
    let arrive: (texts: (key: string) => string) => void = () => undefined;
    load.mockImplementation(() => new Promise((resolve) => (arrive = resolve)));
    element.hass = { ...hass, language: "pl", locale: { language: "pl" } };
    await settle(element);
    expect(load).toHaveBeenCalledTimes(2);
    expect(textOf(root)).toContain(localize("pl", "zone_boiler_demand.no_heat"));
    expect(textOf(root)).not.toContain(english); // no words of the other language meanwhile
    arrive((key) => (key === wordKey(DOMAIN, "reason", "below_limit") ? "Strefy proszą o mniej" : ""));
    await settle(element);
    expect(textOf(root)).toContain("Strefy proszą o mniej");
    expect(textOf(root)).not.toMatch(RAW);
  });
});
