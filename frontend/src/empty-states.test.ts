// @vitest-environment happy-dom
// The Analyses and Use tabs with nothing to show yet (docs/en/development/plans/
// plan-u-dashboard-ui.md, U2; plan-w63-analyses-tab.md, W63-D12): each part says so in a short
// line under its title — not a card the whole width holding one line —; the burner's starts say
// why in their own words (the starts need no gas), and the energy signature says what is missing:
// the flame, the gas source, the outdoor temperature, or the days left out. The Analyses tab is
// mounted and read through its shadow root; the Use tab's templates are read as before.
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import pluginEn from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pluginPl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";

const NOW = Date.UTC(2026, 11, 5, 10);
const DAY_S = 86400;

interface Template {
  strings: readonly string[];
  values: readonly unknown[];
}

/** The text and markup a template would draw: its parts and the texts and templates in it. */
function drawn(value: unknown): string {
  if (Array.isArray(value)) return value.map(drawn).join("");
  if (typeof value === "string" || typeof value === "number") return String(value);
  const template = value as Template | null;
  if (template && Array.isArray(template.strings) && Array.isArray(template.values)) {
    return template.strings.map((part, i) => part + (i < template.values.length ? drawn(template.values[i]) : "")).join("");
  }
  return "";
}

const INSTALLATION = { entry_id: "abc", entities: {}, signals: {}, circuits: [] } as unknown as Installation;

function hassWith(answer: unknown, language = "en", states: Record<string, unknown> = {}) {
  return {
    language,
    locale: { language },
    config: { time_zone: "UTC" },
    states,
    callWS: async () => answer,
  } as unknown as HomeAssistant;
}

type View = Record<string, unknown> & { render(): unknown };

async function shown(path: string, name: string, fetch: string, answer: unknown, language = "en", states = {}) {
  const module = (await import(path)) as Record<string, new () => View>;
  const made = new module[name]();
  made.hass = hassWith(answer, language, states);
  made.installation = INSTALLATION;
  await (made[fetch] as () => Promise<void>).call(made);
  return drawn(made.render());
}

/** The short lines of the parts with nothing to show, each its title then its text. */
function emptyLines(out: string): string[] {
  return [...out.matchAll(/<p class="empty"[^>]*>([\s\S]*?)<\/p>/g)].map((match) =>
    match[1].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim(),
  );
}

beforeAll(() => {
  vi.stubGlobal("window", globalThis);
});

afterAll(() => void vi.unstubAllGlobals());

beforeEach(() => void vi.spyOn(Date, "now").mockReturnValue(NOW));
afterEach(() => {
  vi.restoreAllMocks();
  document.body.innerHTML = "";
});

// ---------------------------------------------------------------------------------- Analyses

const NO_DAYS = {
  en: "No day yet: a day shows once its gas and outdoor temperature are known.",
  pl: "Jeszcze żadnego dnia: dzień pojawia się, gdy znany jest jego gaz i temperatura zewnętrzna.",
};
const NO_STARTS = {
  en: "No day yet: a day shows once it is over and the plugin has kept its summary.",
  pl: "Jeszcze żadnego dnia: dzień pojawia się, gdy się skończy i wtyczka zapisze jego podsumowanie.",
};
const NO_FLAME = {
  en: "The plugin does not see the burner. In the settings, under “Heating”, pick “Flame”.",
  pl: "Wtyczka nie widzi palnika. W ustawieniach, w „Ogrzewanie”, wybierz „Płomień”.",
};
const GAS_OFF = {
  en: "Gas use is not estimated. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power”, switch on “Gas use estimates”, then pick the “Gas meter”.",
  pl: "Zużycie gazu nie jest szacowane. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc”, włącz „Szacowanie zużycia gazu”, a potem wybierz „Licznik gazu”.",
};
const GAS_NONE = {
  en: "The gas has no source yet. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power” and pick the “Gas meter”.",
  pl: "Gaz nie ma jeszcze źródła. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc” i wybierz „Licznik gazu”.",
};
const GAS_RATES = {
  en: "Without a meter: pick “Modulation” under “Heating”, then enter “Gas at minimum power” and “Gas at maximum power” under “Gas and power”.",
  pl: "Bez licznika: wybierz „Modulacja” w „Ogrzewanie”, a potem podaj „Gaz przy mocy minimalnej” i „Gaz przy mocy maksymalnej” w „Gaz i moc”.",
};
const NOT_OFFERED = {
  en: "The plugin does not work out the fuel of an oil boiler, so there is nothing to compare here.",
  pl: "Wtyczka nie wylicza paliwa kotła olejowego, więc nie ma tu czego porównać.",
};
const NO_OUTDOOR = {
  en: "The outdoor temperature is not known. In the settings, under “Heating”, pick the “Outdoor temperature sensor” or the “Weather entity”.",
  pl: "Nie jest znana temperatura zewnętrzna. W ustawieniach, w „Ogrzewanie”, wybierz „Czujnik temperatury zewnętrznej” albo „Encja pogody”.",
};
const LEFT_OUT = (count: number) => ({
  en: `Days left out: ${count}. Their gas was measured with another meter or other gas settings.`,
  pl: `Pominięte dni: ${count}. Ich gaz zmierzono innym licznikiem albo przy innych ustawieniach gazu.`,
});

type Text = { en: string; pl: string };
const ALL_TEXTS: Text[] = [NO_DAYS, NO_FLAME, GAS_OFF, GAS_NONE, GAS_RATES, NOT_OFFERED, NO_OUTDOOR, LEFT_OUT(2), LEFT_OUT(3)];

const SIGNALS = { flame: "binary_sensor.flame", outdoor: "sensor.outdoor" };

type Mounted = HTMLElement & { hass: unknown; installation: unknown; updateComplete: Promise<boolean> };

/** The Analyses tab given `answer`, in `language`, for an installation with `signals` and `weather`. */
async function analyses(
  answer: unknown,
  { language = "en", signals = SIGNALS, weather = null }: { language?: string; signals?: Record<string, string>; weather?: string | null } = {},
) {
  await import("./analyses-view");
  const element = document.createElement("vtherm-smart-boiler-analyses") as Mounted;
  element.hass = {
    language,
    locale: { language, time_zone: "server" },
    config: { time_zone: "UTC" },
    themes: { darkMode: false },
    states: {},
    user: { is_admin: false },
    callWS: async (message: { type: string }) => (message.type.endsWith("/gateway") ? { at: NOW / 1000, gateway: null } : answer),
  } as unknown as HomeAssistant;
  element.installation = { ...INSTALLATION, signals, weather } as unknown as Installation;
  document.body.append(element);
  for (let n = 0; n < 4; n++) {
    await new Promise((resolve) => setTimeout(resolve, 0));
    await element.updateComplete;
  }
  return element.shadowRoot as ShadowRoot;
}

const clean = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const linesIn = (root: ShadowRoot, section: string) =>
  [...root.querySelectorAll(`div.box[data-section="${section}"] .empty`)].map((node) => clean(node.textContent));

/** All the text of a box: with nothing to show, its title and the lines that say why. */
const emptyIn = (root: ShadowRoot, section: string) => clean(root.querySelector(`div.box[data-section="${section}"]`)?.textContent);

/** `expected` stand in `text` in that order, and no other of the page's empty-line texts stands there. */
function expectOnly(text: string, expected: Text[], language: "en" | "pl") {
  let at = -1;
  for (const one of expected) {
    const found = text.indexOf(one[language]);
    expect(found, one[language]).toBeGreaterThan(at);
    at = found;
  }
  for (const other of ALL_TEXTS.filter((t) => !expected.some((e) => e[language] === t[language]))) {
    expect(text, other[language]).not.toContain(other[language]);
  }
  expect(text).not.toMatch(/NaN|undefined|null|\[object|\banalyses\./);
}

const SIGNATURE = { days: [], observing: { line: null, reason: "too_few_days", days: 0, spread_k: null }, control: { line: null, reason: "too_few_days", days: 0, spread_k: null }, comparison: null, min_days: 7, min_spread_k: 8, left_out: 0 };
const NOTHING = { days: [], signature: SIGNATURE, gas_unit: null, gas_source: "meter", gas_rates_offered: false };
const nothing = (change: Record<string, unknown> = {}, signature: Record<string, unknown> = {}) => ({
  ...NOTHING,
  ...change,
  signature: { ...SIGNATURE, ...signature },
});

describe("the Analyses tab with nothing to show yet", () => {
  it("says so in a short line for each part, under its title", async () => {
    const root = await analyses({ days: [] });
    expect(linesIn(root, "energy")).toEqual([`Energy signature ${NO_DAYS.en}`]);
    expect(linesIn(root, "burner")).toEqual([`Burner starts ${NO_STARTS.en}`]);
    expect(root.querySelector(".card")).toBeNull();
  });

  it("speaks Home Assistant's language", async () => {
    const root = await analyses({ days: [] }, { language: "pl" });
    expect(linesIn(root, "energy")).toEqual([`Sygnatura energetyczna ${NO_DAYS.pl}`]);
    expect(linesIn(root, "burner")).toEqual([`Starty palnika ${NO_STARTS.pl}`]);
  });

  it("draws the starts of a day without gas, the signature still a short line", async () => {
    const start = NOW / 1000 - 2 * DAY_S;
    const day = { start, end: start + DAY_S, starts: 3, observed_s: DAY_S, hourly_starts: Array(24).fill(0).fill(1, 5, 8) };
    const root = await analyses({ days: [day] });
    expect(linesIn(root, "energy")).toEqual([`Energy signature ${NO_DAYS.en}`]);
    expect(root.querySelector(".starts-card")).not.toBeNull();
    expect(linesIn(root, "burner")).toEqual([]);
  });
});

describe("the energy signature's empty line (W63-D12)", () => {
  const CASES: [string, Record<string, unknown>, Record<string, unknown>, Text[], { signals?: Record<string, string>; weather?: string | null }?][] = [
    ["with everything in place, the line it always had", {}, {}, [NO_DAYS]],
    [
      "with no flame, that alone — also where the gas, the outdoor temperature and left-out days are missing too",
      { gas_source: "off", gas_rates_offered: true },
      { left_out: 2 },
      [NO_FLAME],
      { signals: {} },
    ],
    ["with the gas use switched off", { gas_source: "off" }, {}, [GAS_OFF]],
    ["with the gas use switched off and the rates offered", { gas_source: "off", gas_rates_offered: true }, {}, [GAS_OFF, GAS_RATES]],
    ["with no gas source picked", { gas_source: "none" }, {}, [GAS_NONE]],
    ["with no gas source picked and the rates offered", { gas_source: "none", gas_rates_offered: true }, {}, [GAS_NONE, GAS_RATES]],
    ["with an oil boiler, the rates not named even where offered", { gas_source: "not_offered", gas_rates_offered: true }, {}, [NOT_OFFERED]],
    ["with a meter and rates offered, the rates not named", { gas_source: "meter", gas_rates_offered: true }, {}, [NO_DAYS]],
    ["with no outdoor temperature from a sensor or the weather", {}, {}, [NO_OUTDOOR], { signals: { flame: "binary_sensor.flame" } }],
    ["with the weather alone for the outdoor temperature", {}, {}, [NO_DAYS], { signals: { flame: "binary_sensor.flame" }, weather: "weather.home" }],
    [
      "with the gas and the outdoor temperature both missing, the gas first",
      { gas_source: "off", gas_rates_offered: true },
      {},
      [GAS_OFF, GAS_RATES, NO_OUTDOOR],
      { signals: { flame: "binary_sensor.flame" } },
    ],
    ["with days left out only, after the plain line", {}, { left_out: 3 }, [NO_DAYS, LEFT_OUT(3)]],
    ["with days left out and the gas off, the left-out days last", { gas_source: "off" }, { left_out: 2 }, [GAS_OFF, LEFT_OUT(2)]],
    ["with the new keys missing from the answer", { gas_source: undefined, gas_rates_offered: undefined }, { left_out: undefined }, [NO_DAYS]],
    ["with a gas source it does not know and rates that are no boolean", { gas_source: "weird", gas_rates_offered: "yes" }, {}, [NO_DAYS]],
    ["with a gas source that is a number", { gas_source: 5, gas_rates_offered: 1 }, {}, [NO_DAYS]],
    ["with days left out that are no count", {}, { left_out: "3" }, [NO_DAYS]],
    ["with a negative number of days left out", {}, { left_out: -1 }, [NO_DAYS]],
  ];

  it.each(CASES)("says, %s", async (_name, answer, signature, expected, installation = {}) => {
    for (const language of ["en", "pl"] as const) {
      const root = await analyses(nothing(answer, signature), { language, ...installation });
      const text = emptyIn(root, "energy");
      expectOnly(text, expected, language);
      document.body.innerHTML = "";
    }
  });

  it("counts a signature that is missing or has no list of days as no day", async () => {
    for (const change of [{ signature: undefined }, { signature: null }, { signature: "x" }, { signature: { days: "x" } }, { signature: { days: null, left_out: 2 } }]) {
      const root = await analyses({ ...NOTHING, ...change });
      const text = emptyIn(root, "energy");
      expect(text, JSON.stringify(change)).toContain(NO_DAYS.en);
      expect(text).not.toMatch(/NaN|undefined|null|\[object|\banalyses\./);
      expect(root.querySelector(".signature-card")).toBeNull();
      document.body.innerHTML = "";
    }
  });

  it("puts the line in the energy box only, never in the burner's", async () => {
    const root = await analyses(nothing({ gas_source: "off", gas_rates_offered: true }));
    expect(emptyIn(root, "burner")).not.toContain("Gas use is not estimated");
    expect(emptyIn(root, "burner")).not.toContain("Without a meter");
  });

  it("is not drawn once a day has a dot: the card stands, with no empty line", async () => {
    const dot = { start: NOW / 1000 - 3 * DAY_S, outdoor: 3, gas: 9.1, controlled: false, fitted: true };
    const root = await analyses(nothing({ gas_source: "off" }, { days: [dot] }));
    expect(root.querySelector(".signature-card")).not.toBeNull();
    expect(linesIn(root, "energy")).toEqual([]);
  });
});

describe("the burner's starts' empty line", () => {
  it("names the missing flame too, where the card is empty", async () => {
    const root = await analyses({ days: [] }, { signals: {} });
    expect(emptyIn(root, "burner")).toContain(NO_FLAME.en);
    const polish = await analyses({ days: [] }, { signals: {}, language: "pl" });
    expect(emptyIn(polish, "burner")).toContain(NO_FLAME.pl);
  });

  it("does not name the flame where it is picked", async () => {
    const root = await analyses({ days: [] });
    expect(emptyIn(root, "burner")).not.toContain(NO_FLAME.en);
    expect(emptyIn(root, "burner")).toContain(NO_STARTS.en);
  });
});

describe("the names the empty lines quote", () => {
  const names = (plugin: typeof pluginEn) => {
    const step = plugin.options.step as unknown as Record<string, { title: string; data: Record<string, string> }>;
    const level = (plugin as unknown as { selector: { level: { options: Record<string, string> } } }).selector.level.options;
    return {
      heating: step.heating.title,
      flame: step.heating.data.flame,
      modulation: step.heating.data.modulation,
      outdoor: step.heating.data.outdoor,
      weather: step.heating.data.weather,
      general: step.level.title,
      advanced: level.advanced,
      gasPower: step.gas_power.title,
      gasUse: step.gas_power.data.gas_use,
      gasMeter: step.gas_power.data.gas_meter,
      gasMin: step.gas_power.data.gas_at_min_power,
      gasMax: step.gas_power.data.gas_at_max_power,
    };
  };
  /** What stands in the quotation marks of a text, in order. */
  const quoted = (text: string) => [...text.matchAll(/[“„]([^”“„]+)”/g)].map((m) => m[1]);

  it.each([
    ["en", pluginEn],
    ["pl", pluginPl],
  ] as const)("are those of the plugin's own settings in %s, in the order the text names them", (language, plugin) => {
    const n = names(plugin);
    const expected: Record<string, string[]> = {
      empty_no_flame: [n.heating, n.flame],
      empty_gas_off: [n.advanced, n.general, n.gasPower, n.gasUse, n.gasMeter],
      empty_gas_none: [n.advanced, n.general, n.gasPower, n.gasMeter],
      empty_gas_rates: [n.modulation, n.heating, n.gasMin, n.gasMax, n.gasPower],
      empty_no_outdoor: [n.heating, n.outdoor, n.weather],
    };
    for (const [key, list] of Object.entries(expected)) {
      expect(quoted(localize(language, `analyses.${key}`)), `${language} ${key}`).toEqual(list);
    }
  });

  it("are not made up where the plugin's names are missing: each is a text", () => {
    for (const plugin of [pluginEn, pluginPl]) {
      for (const [name, value] of Object.entries(names(plugin))) expect(value, name).toEqual(expect.any(String));
    }
  });
});

// ------------------------------------------------------------------------------------------ Use

describe("the Use tab with nothing to show yet", () => {
  const use = (answer: unknown, states = {}) => shown("./use-view", "SmartBoilerUse", "fetchWeeks", answer, "en", states);

  it("says so in a short line for each part", async () => {
    const out = await use({ weeks: [] });
    expect(emptyLines(out)).toEqual([
      "Gas per degree-day — 12 weeks No week yet: the daily summaries are filled day by day.",
      "Use against yesterday No report yet: it needs two days of data.",
    ]);
    expect(out).not.toContain('class="card wide"');
    expect(out).not.toContain('class="card side"');
  });

  it("keeps a part's card once it shows something", async () => {
    const week = { start: NOW / 1000 - 7 * DAY_S, end: NOW / 1000, days: 7, gas: 10, degree_days: 25, per_degree_day: 0.4 };
    const out = await use({ weeks: [week] });
    expect(out).toContain('class="card wide"');
    expect(emptyLines(out)).toEqual(["Use against yesterday No report yet: it needs two days of data."]);
  });
});
