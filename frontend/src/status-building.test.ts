// @vitest-environment happy-dom
// W34 and W53 (docs/en/development/plans/plan-w34-measured-values.md, "Settled: what the page says
// (F)" and "Settled: the reset and its undo (C)"): the Status tab's building card — a value that
// does not count yet shown with how far the measuring has got, an early value with its chip, its
// range and "shown only", the heating threshold's own early temperature beside the one in use,
// a reset that can be undone — and the minimum flow card judged by water band. Each row of (F) is
// checked in English and in Polish; the page is also given attributes that are missing or of the
// wrong type (as an older plugin gives them), Fahrenheit, and a user who is not an administrator.
// A figure that is no finite number is never shown, and a button a user may not press does nothing.
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { keysOf, localize, LANGUAGES } from "./localize";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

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

// The entities the page is given, by the key the plugin's installation names them with.
const IDS: Record<string, string> = {
  loss_coefficient: "sensor.loss",
  heating_threshold: "sensor.threshold",
  reset_loss_coefficient: "button.reset_loss",
  reset_heating_threshold: "button.reset_threshold",
  restore_loss_coefficient: "button.restore_loss",
  restore_heating_threshold: "button.restore_threshold",
  lowest_water_suggestion: "sensor.minimum_flow",
  verdict: "sensor.verdict",
};
const LOSS = IDS.loss_coefficient;
const THRESHOLD = IDS.heating_threshold;
const MIN_FLOW = IDS.lowest_water_suggestion;

type Attributes = Record<string, unknown>;
type State = { entity_id: string; state: string; attributes: Attributes; last_changed: string; last_updated: string };
const state = (id: string, value: string, attributes: Attributes = {}): State => ({
  entity_id: id,
  state: value,
  attributes,
  last_changed: "",
  last_updated: "",
});

/** The two buttons of each value as the plugin has them: the reset, and the undo while there is one. */
const BUTTONS = [
  state(IDS.reset_loss_coefficient, "unknown"),
  state(IDS.reset_heating_threshold, "unknown"),
  state(IDS.restore_loss_coefficient, "unknown"),
  state(IDS.restore_heating_threshold, "unknown"),
];

const NEVER = /undefined|NaN|Infinity|\[object|\bnull\b|\{\w+\}|checks\.|journal\./;

interface Mounted {
  element: HTMLElement & { updateComplete: Promise<boolean> };
  root: ShadowRoot;
  calls: Array<[string, string, unknown]>;
  /** The page's text, whitespace made single. */
  text(): string;
  /** The text of each building row, loss first. */
  rows(): string[];
  /** Each building row's buttons. */
  buttons(row: number): HTMLButtonElement[];
  /** The confirmation's text, or null where none is asked. */
  dialog(): string | null;
  click(button: HTMLElement | undefined): Promise<void>;
  /** The last card: the minimum flow temperature's, where its sensor is given. */
  lowestCard(): { big: string; text: string };
  done(): void;
}

interface Options {
  language?: "en" | "pl";
  /** `true` an administrator, `false` a user who is not, `undefined` no user known at all. */
  admin?: boolean | undefined;
  unit?: "°C" | "°F";
  /** The keys the installation names; every one of `IDS` by default. */
  declared?: string[];
  fail?: unknown;
}

beforeAll(() => {
  // happy-dom may lack a modal dialog's methods; the page opens its confirmation with them.
  const dialog = HTMLDialogElement.prototype as unknown as Record<string, unknown>;
  if (typeof dialog.showModal !== "function") {
    dialog.showModal = function (this: HTMLDialogElement) {
      this.setAttribute("open", "");
    };
  }
  if (typeof dialog.close !== "function") {
    dialog.close = function (this: HTMLDialogElement) {
      this.removeAttribute("open");
    };
  }
});

const mounted: Mounted[] = [];
afterEach(() => {
  while (mounted.length) mounted.pop()?.done();
});

async function mount(entities: State[], options: Options = {}): Promise<Mounted> {
  const { language = "en", unit = "°C", declared = Object.keys(IDS), fail } = options;
  const admin = "admin" in options ? options.admin : true;
  // The heat loss row comes first and the threshold's second: a threshold alone gets a bare loss row.
  if (entities.some((e) => e.entity_id === THRESHOLD) && !entities.some((e) => e.entity_id === LOSS)) {
    entities = [state(LOSS, "unknown", { unit_of_measurement: "kW/K" }), ...entities];
  }
  await import("./status-view");
  const element = document.createElement("vtherm-smart-boiler-status") as Mounted["element"] & {
    hass: unknown;
    installation: unknown;
    texts: unknown;
  };
  const calls: Mounted["calls"] = [];
  const hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC", unit_system: { temperature: unit } },
    user: admin === undefined ? undefined : { is_admin: admin },
    states: Object.fromEntries(entities.map((entity) => [entity.entity_id, entity])),
    callService: async (domain: string, service: string, data: unknown) => {
      calls.push([domain, service, data]);
      if (fail !== undefined) throw fail;
    },
  };
  followUnit(hass as unknown as HomeAssistant);
  element.hass = hass as unknown as HomeAssistant;
  element.installation = {
    entry_id: "e",
    title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [],
    signals: {},
    weather: null,
    curve: null,
    short_burn_min: 10,
    entities: Object.fromEntries(declared.map((key) => [key, IDS[key]])),
  } as unknown as Installation;
  element.texts = TEXTS[language];
  document.body.append(element);
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  const flat = (node: Element | null | undefined) => (node?.textContent ?? "").replace(/\s+/g, " ").trim();
  const page: Mounted = {
    element,
    root,
    calls,
    text: () => flat(root as unknown as Element),
    rows: () => [...root.querySelectorAll(".building")].map((row) => flat(row)),
    buttons: (row) => [...(root.querySelectorAll(".building")[row]?.querySelectorAll("button") ?? [])] as HTMLButtonElement[],
    dialog: () => {
      const found = root.querySelector("dialog");
      return found ? flat(found) : null;
    },
    click: async (button) => {
      button?.click();
      await element.updateComplete;
      await new Promise((resolve) => setTimeout(resolve, 0));
      await element.updateComplete;
    },
    lowestCard: () => {
      const card = [...root.querySelectorAll("section.card")].at(-1);
      return { big: flat(card?.querySelector(".big")), text: flat(card) };
    },
    done: () => element.remove(),
  };
  mounted.push(page);
  return page;
}

/** What a plugin that counts the days gives while the loss waits for them. */
const WAITING = {
  waits_for: "days",
  heating_days: 2,
  heating_days_needed: 21,
  outdoor_spread: 3,
  outdoor_spread_needed: 8,
};

const loss = (value: string, attributes: Attributes = {}) =>
  state(LOSS, value, { unit_of_measurement: "kW/K", ...attributes });
const threshold = (value: string, attributes: Attributes = {}) =>
  state(THRESHOLD, value, { unit_of_measurement: "°C", ...attributes });

const SOURCE = (language: "en" | "pl", sensor: string, source: string) =>
  TEXTS[language](`component.vtherm_smart_boiler.entity.sensor.${sensor}.state_attributes.source.state.${source}`);

// ------------------------------------------------------------------------ the loss, row by row

describe("the heat loss while it does not count (F)", () => {
  it("under 3 heating days: a dash, and how far the days have got, in English and Polish", async () => {
    const entities = [loss("unknown", { source: "default", ...WAITING, heating_days: 1 }), ...BUTTONS];
    const english = await mount(entities);
    const [row] = english.rows();
    expect(row).toContain("—");
    expect(row).toContain("1 of 3 heating days for a first value; the plugin uses it from 21 days");
    expect(row).not.toContain("not measured yet");
    expect(row).not.toMatch(NEVER);
    const polish = (await mount(entities, { language: "pl" })).rows()[0];
    expect(polish).toContain("1 z 3 dni grzania na pierwszą wartość; wtyczka używa jej od 21 dni");
    expect(polish).not.toMatch(NEVER);
  });

  it("from 3 heating days with a value: the chip Early, the range with its accuracy, the days, the spread, and that nothing uses it", async () => {
    const entities = [
      loss("0.250", {
        source: "early",
        ...WAITING,
        heating_days: 5,
        outdoor_spread: 6,
        accuracy: 60,
        likely_range: [0.1, 0.4],
      }),
      ...BUTTONS,
    ];
    const english = await mount(entities);
    const row = english.rows()[0];
    expect(row).toContain("0.250 kW/K");
    expect(row).toMatch(/likely 0\.10\d?–0\.40\d? \(±60 %\) · 5 of 21 heating days · outdoors 6 of 8 °C apart · shown only, nothing uses it yet/);
    expect(row).not.toContain("Measured");
    expect(row).not.toMatch(NEVER);
    const chip = english.root.querySelector(".building .chip.source")?.textContent?.trim();
    expect(chip).toBe("Early"); // the integration's translation of the source `early`

    const polish = await mount(entities, { language: "pl" });
    const polishRow = polish.rows()[0];
    expect(polishRow).toContain("0,250 kW/K");
    expect(polishRow).toMatch(/prawdopodobnie 0,10\d?–0,40\d? \(±60 %\) · 5 z 21 dni grzania · na zewnątrz 6 z 8 °C różnicy · tylko do wglądu, nic jeszcze z tego nie korzysta/);
    expect(polishRow).not.toMatch(NEVER);
    expect(polish.root.querySelector(".building .chip.source")?.textContent?.trim()).toBe(SOURCE("pl", "loss_coefficient", "early"));
  });

  it("an early value is told with its range alone, or its accuracy alone, where the plugin gives only that", async () => {
    const range = (await mount([loss("0.250", { source: "early", ...WAITING, likely_range: [0.1, 0.4] }), ...BUTTONS])).rows()[0];
    expect(range).toMatch(/likely 0\.10\d?–0\.40\d?/);
    expect(range).not.toContain("±");
    const accuracy = (await mount([loss("0.250", { source: "early", ...WAITING, accuracy: 45 }), ...BUTTONS])).rows()[0];
    expect(accuracy).toContain("±45 %");
    expect(accuracy).not.toContain("likely");
    for (const row of [range, accuracy]) expect(row).toContain("shown only, nothing uses it yet");
  });

  it("an early value from an older reading of the plugin (no progress) still says it is shown only", async () => {
    const row = (await mount([loss("0.250", { source: "early" }), ...BUTTONS])).rows()[0];
    expect(row).toContain("0.250 kW/K");
    expect(row).toContain("shown only, nothing uses it yet");
  });

  it("3 heating days or more with a range still ±100 % or wider: a dash, and the weather too mild or too even", async () => {
    const entities = [loss("unknown", { source: "default", ...WAITING, heating_days: 5 }), ...BUTTONS];
    const row = (await mount(entities)).rows()[0];
    expect(row).toContain("—");
    expect(row).toContain("5 heating days so far; the weather was too mild or too even for a first value");
    expect(row).not.toContain("scatter");
    expect(row).not.toMatch(NEVER);
    const polish = (await mount(entities, { language: "pl" })).rows()[0];
    expect(polish).toContain("Dni grzania do tej pory: 5; pogoda była za łagodna albo za równa na pierwszą wartość");
  });

  it("enough days but not counted: the same, and why — the measurement is not certain enough, or colder or milder days are needed", async () => {
    const scattered = [loss("unknown", { ...WAITING, waits_for: "accuracy", heating_days: 21, outdoor_spread: 9 }), ...BUTTONS];
    const spread = [loss("unknown", { ...WAITING, waits_for: "spread", heating_days: 21, outdoor_spread: 3 }), ...BUTTONS];
    const scatteredRow = (await mount(scattered)).rows()[0];
    expect(scatteredRow).toContain("21 heating days so far; the weather was too mild or too even for a first value");
    expect(scatteredRow).toContain("The measurement is not certain enough yet: more days help, colder and milder ones.");
    expect(scatteredRow).not.toContain("Colder or milder");
    const spreadRow = (await mount(spread)).rows()[0];
    expect(spreadRow).toContain("Colder or milder days are needed.");
    expect(spreadRow).not.toContain("scatter");
    expect((await mount(scattered, { language: "pl" })).rows()[0]).toContain(
      "Pomiar nie jest jeszcze dość pewny: pomogą kolejne dni, chłodniejsze i cieplejsze.",
    );
    expect((await mount(spread, { language: "pl" })).rows()[0]).toContain("Potrzeba chłodniejszych albo cieplejszych dni.");
  });

  it("an early value that waits for the days' spread or accuracy says so beside its range", async () => {
    const row = (
      await mount([
        loss("0.25", { source: "early", ...WAITING, waits_for: "spread", heating_days: 12, outdoor_spread: 4, accuracy: 30, likely_range: [0.2, 0.3] }),
        ...BUTTONS,
      ])
    ).rows()[0];
    expect(row).toContain("12 of 21 heating days");
    expect(row).toContain("outdoors 4 of 8 °C apart");
    expect(row).toContain("Colder or milder days are needed.");
  });

  it("a value that counts is shown as today: measured, its range and confidence, no waiting, no early chip", async () => {
    const entities = [
      loss("0.214", {
        source: "measured",
        confidence: 0.71,
        measured: 0.214,
        measured_confidence: 0.71,
        measured_range: [0.171, 0.257],
      }),
      ...BUTTONS,
    ];
    const row = (await mount(entities)).rows()[0];
    expect(row).toContain("0.214 kW/K");
    expect(row).toContain("measured 0.214 kW/K (likely 0.171–0.257), confidence 71 %");
    expect(row).not.toContain("heating days");
    expect(row).not.toContain("shown only");
    expect(row).not.toContain("Early");
    expect((await mount(entities, { language: "pl" })).rows()[0]).toContain("zmierzona 0,214 kW/K (prawdopodobnie 0,171–0,257), pewność 71 %");
  });

  it("a fit that does not count is not told as measured, though its attributes are there", async () => {
    // The early two-value fit can lie far off: the page tells the days, never "measured 0.9".
    const row = (
      await mount([
        loss("unknown", { ...WAITING, heating_days: 5, measured: 0.9, measured_confidence: 0.2, measured_range: [0.1, 1.7] }),
        ...BUTTONS,
      ])
    ).rows()[0];
    expect(row).not.toContain("0.9");
    expect(row).not.toContain("measured 0.");
    expect(row).not.toContain("confidence");
  });

  it("an older plugin, that says nothing of the days: not measured yet, as before", async () => {
    const row = (await mount([loss("unknown", { source: "default" }), ...BUTTONS])).rows()[0];
    expect(row).toContain("not measured yet");
    expect(row).not.toContain("heating days");
  });
});

// ------------------------------------------------------------------- the threshold, row by row

describe("the heating threshold while it does not count (F)", () => {
  const SOURCE_DEFAULT = { source: "default" };

  it("under 3 heating days: 15 °C in use, the chip, and the days before the days can point", async () => {
    const entities = [threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 2 }), ...BUTTONS];
    const english = await mount(entities);
    const row = english.rows()[1];
    expect(row).toContain("15.0 °C");
    expect(row).toContain("2 of 3 heating days before the days can point to a threshold");
    expect(row).not.toContain("so far the days point");
    expect(row).not.toMatch(NEVER);
    expect(english.root.querySelectorAll(".building .chip.source")[0]?.textContent?.trim()).toBe(
      SOURCE("en", "heating_threshold", "default"),
    );
    const polish = (await mount(entities, { language: "pl" })).rows()[1];
    expect(polish).toContain("15,0 °C");
    expect(polish).toContain("2 z 3 dni grzania, zanim dni wskażą próg");
  });

  it("from 3 heating days: where the days point and how closely, the state still the one in use", async () => {
    const entities = [
      threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 6, early: 16, accuracy: 4, likely_range: [13, 19] }),
      ...BUTTONS,
    ];
    const english = await mount(entities);
    const row = english.rows()[1];
    expect(row).toContain("15.0 °C");
    expect(row).toMatch(/so far the days point to about 16\.0 °C, ±4\.0 °C/);
    expect(row).toContain("6 of 21 heating days");
    expect(row).toContain("shown only, nothing uses it yet");
    // A range of 6 K is not "mostly what is usual for houses".
    expect(row).not.toContain("what is usual for houses");
    // The big figure is the one in use, never the days' own.
    expect(english.root.querySelectorAll(".building .big")[1]?.textContent?.trim()).toBe("15.0 °C");
    const polish = (await mount(entities, { language: "pl" })).rows()[1];
    expect(polish).toMatch(/na razie dni wskazują około 16,0 °C, ±4,0 °C/);
  });

  it("says it rests mostly on what is usual for houses while the range is 8 K wide or more", async () => {
    const wide = [threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 3, early: 16, accuracy: 5, likely_range: [11, 21] }), ...BUTTONS];
    const edge = [threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 3, early: 16, accuracy: 4, likely_range: [12, 20] }), ...BUTTONS];
    const narrow = [threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 21, early: 16, accuracy: 3.5, likely_range: [12.5, 19.4] }), ...BUTTONS];
    expect((await mount(wide)).rows()[1]).toContain("This rests mostly on what is usual for houses: few days yet.");
    expect((await mount(edge)).rows()[1]).toContain("This rests mostly on what is usual for houses");
    expect((await mount(narrow)).rows()[1]).not.toContain("what is usual for houses");
    expect((await mount(wide, { language: "pl" })).rows()[1]).toContain("Opiera się głównie na tym, co zwykle w domach: dni jest jeszcze mało.");
  });

  it("tells where the days point without an accuracy, where the plugin gives none", async () => {
    const row = (await mount([threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 4, early: 16 }), ...BUTTONS])).rows()[1];
    expect(row).toContain("so far the days point to about 16.0 °C");
    expect(row).not.toContain("±");
  });

  it("a threshold that counts is shown as today, with its measured value", async () => {
    const row = (
      await mount([
        threshold("14.2", { source: "measured", confidence: 0.8, measured: 14.2, measured_confidence: 0.8, measured_range: [12.9, 15.5] }),
        ...BUTTONS,
      ])
    ).rows()[1];
    expect(row).toContain("14.2 °C");
    expect(row).toContain("measured 14.2 °C (likely 12.9–15.5), confidence 80 %");
    expect(row).not.toContain("heating days");
  });

  it("chip: the days' own estimate never changes the source, which stays the one in use", async () => {
    const chip = (await mount([threshold("15.0", { ...SOURCE_DEFAULT, ...WAITING, heating_days: 6, early: 16, accuracy: 4 }), ...BUTTONS])).root
      .querySelectorAll(".building .chip.source")[0]?.textContent?.trim();
    expect(chip).toBe(SOURCE("en", "heating_threshold", "default"));
    expect(chip).not.toBe(SOURCE("en", "loss_coefficient", "early"));
  });
});

// ----------------------------------------------------------------------------- the reset and undo

describe("a reset in force, and its undo (C)", () => {
  const RESET = { reset_at: "2026-12-20T10:00:00+00:00", reset_days_before: 40, reset_days_since: 6 };
  const early = () => [loss("0.250", { source: "early", ...WAITING, heating_days: 6, accuracy: 60, likely_range: [0.1, 0.4], ...RESET }), ...BUTTONS];

  it("says when the reset was made and puts the undo beside the reset, in English and Polish", async () => {
    const english = await mount(early());
    expect(english.rows()[0]).toMatch(/Reset on .*20.*2026/);
    const labels = english.buttons(0).map((b) => b.textContent?.trim());
    expect(labels).toEqual([TEXTS.en("component.vtherm_smart_boiler.entity.button.reset_loss_coefficient.name"), "Undo the reset"]);
    const polish = await mount(early(), { language: "pl" });
    expect(polish.rows()[0]).toMatch(/Reset: .*20.*2026/);
    expect(polish.buttons(0).map((b) => b.textContent?.trim())[1]).toBe("Cofnij reset");
  });

  it("shows neither the date nor the undo where no reset can be undone", async () => {
    const page = await mount([loss("0.250", { source: "early", ...WAITING, heating_days: 6 }), state(IDS.reset_loss_coefficient, "unknown"), state(IDS.restore_loss_coefficient, "unavailable")]);
    expect(page.rows()[0]).not.toContain("Reset on");
    expect(page.buttons(0)).toHaveLength(1);
    expect(page.text()).not.toContain("Undo the reset");
  });

  it("the undo is unavailable, so not shown, where the plugin's undo button is unavailable", async () => {
    const page = await mount([loss("0.250", { source: "early", ...WAITING, heating_days: 6, ...RESET }), state(IDS.reset_loss_coefficient, "unknown"), state(IDS.restore_loss_coefficient, "unavailable")]);
    expect(page.buttons(0).map((b) => b.textContent?.trim())).not.toContain("Undo the reset");
  });

  it("the undo is not shown where its button is missing from Home Assistant, or the installation does not name it", async () => {
    const missing = await mount([loss("0.250", { source: "early", ...WAITING, heating_days: 6, ...RESET }), state(IDS.reset_loss_coefficient, "unknown")]);
    expect(missing.buttons(0)).toHaveLength(1);
    const unnamed = await mount(early(), { declared: ["loss_coefficient", "heating_threshold", "reset_loss_coefficient", "reset_heating_threshold"] });
    expect(unnamed.buttons(0)).toHaveLength(1);
    expect(unnamed.buttons(0)[0]?.textContent).not.toContain("Undo");
  });

  it("a reset made while only an early value is shown can be pressed, and the value after it too", async () => {
    const page = await mount(early());
    expect(page.buttons(0)[0]?.disabled).toBe(false);
    expect(page.buttons(0)[1]?.disabled).toBe(false);
  });

  it("the reset waits where nothing is there to forget: no day counted, nothing early, nothing measured", async () => {
    const page = await mount([loss("unknown", { ...WAITING, heating_days: 0 }), threshold("15.0", { source: "default", ...WAITING, heating_days: 0 }), ...BUTTONS]);
    expect(page.buttons(0)[0]?.disabled).toBe(true);
    expect(page.buttons(1)[0]?.disabled).toBe(true);
    await page.click(page.buttons(0)[0]);
    expect(page.dialog()).toBeNull();
    expect(page.calls).toEqual([]);
  });

  it("the reset can be pressed with heating days counted since the last one, and where only the threshold's days are early", async () => {
    const page = await mount([loss("unknown", { ...WAITING, heating_days: 1 }), threshold("15.0", { source: "default", ...WAITING, heating_days: 0, early: 16 }), ...BUTTONS]);
    expect(page.buttons(0)[0]?.disabled).toBe(false);
    expect(page.buttons(1)[0]?.disabled).toBe(false);
  });

  it("asks before a reset and says what it costs: the loss, in English and Polish", async () => {
    const page = await mount(early());
    await page.click(page.buttons(0)[0]);
    const text = page.dialog() ?? "";
    expect(text).toContain("The measured heat loss is set aside, and only days from now on are used.");
    expect(text).toContain("A first, rough value comes back after 3 heating days at the earliest");
    expect(text).toContain("one the plugin uses after 3 weeks of heating at the earliest, often later");
    expect(text).toContain("Until then the diagnosis cannot check the mild days.");
    expect(text).toContain("Nothing changes in control or in the settings");
    expect(text).toContain("You can undo this for a year.");
    expect(text).not.toMatch(NEVER);
    expect(page.calls).toEqual([]);
    const polish = await mount(early(), { language: "pl" });
    await polish.click(polish.buttons(0)[0]);
    expect(polish.dialog()).toContain("Możesz to cofnąć przez rok.");
    expect(polish.dialog()).toContain("najwcześniej po 3 dniach grzania");
  });

  it("asks before a reset and says what it costs: the threshold uses 15 °C meanwhile, also for the degree-days", async () => {
    const page = await mount([threshold("15.0", { source: "default", ...WAITING, heating_days: 4, early: 16, accuracy: 4 }), ...BUTTONS]);
    await page.click(page.buttons(1)[0]);
    const text = page.dialog() ?? "";
    expect(text).toContain("The measured heating threshold is set aside");
    expect(text).toContain("Until then the default threshold is used, also for the degree-days.");
    expect(text).toContain("A first, rough estimate comes back after 3 heating days at the earliest");
    expect(text).toContain("You can undo this for a year.");
    expect(text).toContain("3 weeks of heating");
    expect(text).not.toMatch(NEVER);
  });

  it("a reset presses the plugin's reset button once confirmed, and nothing else", async () => {
    const page = await mount(early());
    await page.click(page.buttons(0)[0]);
    const confirm = page.root.querySelector("dialog button.primary") as HTMLButtonElement;
    expect(confirm.textContent?.trim()).toBe("Reset");
    await page.click(confirm);
    expect(page.calls).toEqual([["button", "press", { entity_id: IDS.reset_loss_coefficient }]]);
    expect(page.dialog()).toBeNull();
  });

  it("a cancelled reset presses nothing and closes the question", async () => {
    const page = await mount(early());
    await page.click(page.buttons(0)[0]);
    await page.click(page.root.querySelector("dialog button.text") as HTMLButtonElement);
    expect(page.calls).toEqual([]);
    expect(page.dialog()).toBeNull();
  });

  it("the undo says how many earlier days would count again, how many came since, and since when", async () => {
    const page = await mount(early());
    await page.click(page.buttons(0)[1]);
    const text = page.dialog() ?? "";
    expect(text).toMatch(/The heating days from before the reset will be used again: 40, and 6 since .*20.*2026\./);
    expect(text).toContain("Do not undo it if the house has changed since: insulation, windows, an extension.");
    expect(page.root.querySelector("dialog h2")?.textContent?.trim()).toBe("Undo the reset");
    expect(page.root.querySelector("dialog button.primary")?.textContent?.trim()).toBe("Undo the reset");
    expect(text).not.toMatch(NEVER);
    expect(page.calls).toEqual([]);
    const polish = await mount(early(), { language: "pl" });
    await polish.click(polish.buttons(0)[1]);
    expect(polish.dialog()).toMatch(/Dni grzania sprzed resetu będą znów brane pod uwagę: 40, oraz 6 od .*20.*2026\./);
    expect(polish.dialog()).toContain("Nie cofaj, jeśli dom się od tego czasu zmienił: ocieplenie, okna, rozbudowa.");
  });

  it("the undo of the threshold takes the threshold's own days", async () => {
    const page = await mount([
      threshold("15.0", { source: "default", ...WAITING, heating_days: 2, reset_at: RESET.reset_at, reset_days_before: 55, reset_days_since: 2 }),
      loss("0.250", { source: "early", ...WAITING, heating_days: 6, ...RESET }),
      ...BUTTONS,
    ]);
    await page.click(page.buttons(1)[1]);
    expect(page.dialog()).toMatch(/will be used again: 55, and 2 since/);
    await page.click(page.root.querySelector("dialog button.primary") as HTMLButtonElement);
    expect(page.calls).toEqual([["button", "press", { entity_id: IDS.restore_heating_threshold }]]);
  });

  it("the undo says what it can where the days are not given, with no figure made up", async () => {
    for (const days of [{}, { reset_days_before: 40 }, { reset_days_since: 6 }, { reset_days_before: Number.NaN, reset_days_since: 6 }, { reset_days_before: "40", reset_days_since: "6" }, { reset_days_before: -1, reset_days_since: 6 }]) {
      const page = await mount([loss("0.250", { source: "early", ...WAITING, heating_days: 6, reset_at: RESET.reset_at, ...days }), ...BUTTONS]);
      await page.click(page.buttons(0)[1]);
      const text = page.dialog() ?? "";
      expect(text, JSON.stringify(days)).toContain("The heating days from before the reset will be used again, with those since.");
      expect(text, JSON.stringify(days)).not.toMatch(NEVER);
      expect(text).not.toContain("40");
    }
  });

  it("an undo presses the plugin's undo button once confirmed", async () => {
    const page = await mount(early());
    await page.click(page.buttons(0)[1]);
    await page.click(page.root.querySelector("dialog button.primary") as HTMLButtonElement);
    expect(page.calls).toEqual([["button", "press", { entity_id: IDS.restore_loss_coefficient }]]);
  });

  it("a cancelled undo presses nothing", async () => {
    const page = await mount(early());
    await page.click(page.buttons(0)[1]);
    await page.click(page.root.querySelector("dialog button.text") as HTMLButtonElement);
    expect(page.calls).toEqual([]);
  });

  it("a refused reset or undo says so in the user's language, with the reason, and no crash", async () => {
    const failing = { fail: new Error("Not allowed") };
    const reset = await mount(early(), failing);
    await reset.click(reset.buttons(0)[0]);
    await reset.click(reset.root.querySelector("dialog button.primary") as HTMLButtonElement);
    expect(reset.root.querySelector(".error")?.textContent).toContain("The value could not be reset: Not allowed");
    const undo = await mount(early(), failing);
    await undo.click(undo.buttons(0)[1]);
    await undo.click(undo.root.querySelector("dialog button.primary") as HTMLButtonElement);
    expect(undo.root.querySelector(".error")?.textContent).toContain("The reset could not be undone: Not allowed");
    const polish = await mount(early(), { ...failing, language: "pl" });
    await polish.click(polish.buttons(0)[1]);
    await polish.click(polish.root.querySelector("dialog button.primary") as HTMLButtonElement);
    expect(polish.root.querySelector(".error")?.textContent).toContain("Nie udało się cofnąć resetu: Not allowed");
  });

  it("a reset moment that is no date says nothing of a reset, and never a date made up", async () => {
    for (const wrong of ["", "never", "2026-13-45", 12345, null, true, {}]) {
      const page = await mount([loss("0.250", { source: "early", ...WAITING, heating_days: 6, reset_at: wrong }), ...BUTTONS]);
      expect(page.rows()[0], JSON.stringify(wrong)).not.toContain("Reset on");
      expect(page.rows()[0], JSON.stringify(wrong)).not.toMatch(NEVER);
      expect(page.rows()[0]).not.toMatch(/Invalid|1970/);
    }
  });
});

// -------------------------------------------------------------------- a user who is not an administrator

describe("a user who is not an administrator (W34-D2)", () => {
  const RESET = { reset_at: "2026-12-20T10:00:00+00:00", reset_days_before: 40, reset_days_since: 6 };
  const entities = () => [loss("0.250", { source: "early", ...WAITING, heating_days: 6, ...RESET }), threshold("15.0", { source: "default", ...WAITING, heating_days: 4, early: 16, ...RESET }), ...BUTTONS];

  it("has no working reset or undo: both are shown disabled, with the reason", async () => {
    for (const admin of [false, undefined] as const) {
      const page = await mount(entities(), { admin });
      for (const row of [0, 1]) {
        const buttons = page.buttons(row);
        expect(buttons).toHaveLength(2);
        expect(buttons.every((b) => b.disabled), String(admin)).toBe(true);
      }
      expect(page.text()).toContain("Only an administrator can reset a measured value or undo a reset.");
    }
  });

  it("says it in Polish", async () => {
    const page = await mount(entities(), { admin: false, language: "pl" });
    expect(page.text()).toContain("Tylko administrator może zresetować zmierzoną wartość albo cofnąć reset.");
  });

  it("presses nothing when a disabled button is pressed", async () => {
    const page = await mount(entities(), { admin: false });
    for (const row of [0, 1]) {
      for (const button of page.buttons(row)) {
        await page.click(button);
        expect(page.calls).toEqual([]);
        if (page.dialog() !== null) await page.click(page.root.querySelector("dialog button.primary") as HTMLButtonElement);
        expect(page.calls).toEqual([]);
      }
    }
  });

  it("still sees the value, the chip and the days as an administrator does", async () => {
    const admin = await mount(entities());
    const other = await mount(entities(), { admin: false });
    expect(other.rows()).toEqual(admin.rows());
  });

  it("an administrator sees no such note", async () => {
    expect((await mount(entities())).text()).not.toContain("Only an administrator");
  });
});

// ------------------------------------------------------------------------------ wrong and missing

describe("attributes that are missing, of the wrong type, or no finite number (an older plugin)", () => {
  const WRONG: unknown[] = [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, "5", "NaN", "", null, true, false, [], {}, [1, 2], -5];
  const FIGURES = ["heating_days", "heating_days_needed", "outdoor_spread", "outdoor_spread_needed", "accuracy", "early", "likely_range", "reset_at", "reset_days_before", "reset_days_since", "waits_for"];

  it.each(FIGURES)(
    "shows no NaN, no undefined, no bare key and no crash, for either value, whatever %s holds",
    async (figure) => {
      for (const wrong of WRONG) {
        const full = { source: "early", ...WAITING, accuracy: 40, likely_range: [0.1, 0.4], early: 16, reset_at: "2026-12-20T10:00:00+00:00", reset_days_before: 4, reset_days_since: 2, heating_days: 6 };
        const page = await mount([loss("0.250", { ...full, [figure]: wrong }), threshold("15.0", { ...full, source: "default", [figure]: wrong }), ...BUTTONS]);
        const label = `${figure}=${JSON.stringify(wrong)}`;
        const text = page.rows().join(" | ");
        expect(text, label).not.toMatch(NEVER);
        expect(text, label).not.toMatch(/Invalid/);
        // The dialog of the undo stays clean as well.
        await page.click(page.buttons(0)[1]);
        expect(page.dialog() ?? "", label).not.toMatch(NEVER);
        page.done();
      }
    },
    30_000,
  );

  it("shows a state that is no number as a dash", async () => {
    for (const odd of ["NaN", "Infinity", "-Infinity", "", "abc", "unavailable", "unknown", "none"]) {
      const page = await mount([loss(odd, { ...WAITING }), threshold(odd, { ...WAITING }), ...BUTTONS]);
      for (const row of page.rows()) {
        expect(row, odd).toContain("—");
        expect(row, odd).not.toMatch(NEVER);
      }
    }
  });

  it("shows an early figure of a plugin that leaves out every attribute of the days, as before", async () => {
    const page = await mount([loss("0.2", { source: "measured", measured: 0.2 }), threshold("15.0", { source: "default" }), ...BUTTONS]);
    expect(page.rows()[0]).toContain("0.200 kW/K");
    expect(page.rows()[1]).toContain("not measured yet");
    expect(page.rows().join(" ")).not.toMatch(NEVER);
  });

  it("shows nothing for a value whose sensor is missing, and no crash without any of the entities", async () => {
    const page = await mount([]);
    expect(page.rows()).toEqual([]);
    expect(page.text()).not.toMatch(NEVER);
    const buttons = await mount([...BUTTONS]);
    expect(buttons.rows()).toEqual([]);
  });

  it("does not crash where the reset's button is missing from the installation", async () => {
    const page = await mount([loss("0.250", { source: "early", ...WAITING, heating_days: 6 }), ...BUTTONS], { declared: ["loss_coefficient"] });
    expect(page.buttons(0)).toHaveLength(0);
    expect(page.rows()[0]).toContain("0.250 kW/K");
  });
});

// ----------------------------------------------------------------------------------- Fahrenheit

describe("temperatures and differences in Fahrenheit", () => {
  const fahrenheit = { unit: "°F" } as const;
  const inF = (value: string, attributes: Attributes = {}) => state(THRESHOLD, value, { unit_of_measurement: "°F", ...attributes });

  it("tells the threshold's early temperature, its accuracy and the spread in °F, as Home Assistant gives them", async () => {
    const row = (
      await mount([inF("59.0", { source: "default", ...WAITING, heating_days: 6, outdoor_spread: 10.8, outdoor_spread_needed: 14.4, early: 60.8, accuracy: 7.2, likely_range: [56, 66] }), ...BUTTONS], fahrenheit)
    ).rows()[1];
    expect(row).toContain("59.0 °F");
    expect(row).toMatch(/so far the days point to about 60\.8 °F, ±7\.2 °F/);
    expect(row).toContain("outdoors 10.8 of 14.4 °F apart");
    expect(row).not.toContain("°C");
    expect(row).not.toContain("°K");
  });

  it("judges the 8 K width in kelvin, whatever unit is shown: 15 °F is 8.3 K, 13 °F is 7.2 K", async () => {
    const wide = (await mount([inF("59.0", { source: "default", ...WAITING, heating_days: 6, early: 60.8, accuracy: 7.5, likely_range: [54, 69] }), ...BUTTONS], fahrenheit)).rows()[1];
    const narrow = (await mount([inF("59.0", { source: "default", ...WAITING, heating_days: 6, early: 60.8, accuracy: 6.5, likely_range: [55, 68] }), ...BUTTONS], fahrenheit)).rows()[1];
    expect(wide).toContain("what is usual for houses");
    expect(narrow).not.toContain("what is usual for houses");
    // The same numbers are a much narrower range in °C: no mistaken "wide".
    const inC = (await mount([threshold("15.0", { source: "default", ...WAITING, heating_days: 6, early: 16, accuracy: 7.5, likely_range: [54, 61] }), ...BUTTONS])).rows()[1];
    expect(inC).not.toContain("what is usual for houses");
  });

  it("counts a range of exactly 8 K as wide in °F too: 14.4 °F wide, from 50 to 64.4", async () => {
    // The plan: "while the range is 8 K wide or more". Rounding in the conversion must not turn 8 K into less.
    const edge = (await mount([inF("59.0", { source: "default", ...WAITING, heating_days: 6, early: 57, accuracy: 7.2, likely_range: [50, 64.4] }), ...BUTTONS], fahrenheit)).rows()[1];
    expect(edge).toContain("what is usual for houses");
  });

  it("tells the loss per °F as the plugin gives it, with its range, and no °C anywhere", async () => {
    const row = (
      await mount([state(LOSS, "0.139", { unit_of_measurement: "kW/°F", source: "early", ...WAITING, heating_days: 5, outdoor_spread: 10.8, outdoor_spread_needed: 14.4, accuracy: 60, likely_range: [0.056, 0.222] }), ...BUTTONS], fahrenheit)
    ).rows()[0];
    expect(row).toContain("0.139 kW/°F");
    expect(row).toMatch(/likely 0\.056–0\.222 \(±60 %\)/);
    expect(row).toContain("outdoors 10.8 of 14.4 °F apart");
    expect(row).not.toContain("°C");
  });

  it("tells the spread in °C where Home Assistant runs in °C, whatever a K in the plugin's own words", async () => {
    const row = (await mount([loss("0.25", { source: "early", ...WAITING, heating_days: 5, outdoor_spread: 6, accuracy: 60 }), ...BUTTONS])).rows()[0];
    expect(row).toContain("outdoors 6 of 8 °C apart");
    expect(row).not.toContain(" K apart");
  });

  it("tells no Fahrenheit figure that is wrong or missing", async () => {
    for (const wrong of [Number.NaN, Number.POSITIVE_INFINITY, "60.8", null, [], true]) {
      const row = (await mount([inF("59.0", { source: "default", ...WAITING, heating_days: 6, early: wrong, accuracy: wrong, likely_range: [wrong, 66], outdoor_spread: wrong }), ...BUTTONS], fahrenheit)).rows()[1];
      expect(row, JSON.stringify(wrong)).not.toMatch(NEVER);
      expect(row).not.toContain("so far the days point");
    }
  });
});

// --------------------------------------------------------------- the minimum flow temperature (W53)

describe("the minimum flow card, judged by water band (F)", () => {
  const BAND = { reference: 30, reference_to: 32, band_burns_needed: 20 };
  const sensor = (value: string, attributes: Attributes = {}) =>
    state(MIN_FLOW, value, { unit_of_measurement: "°C", ...attributes });

  it("good enough: No change needed, in the value's place, and the band said", async () => {
    const page = await mount([sensor("unknown", { state: "good_enough", ...BAND, bands: [{ from: 30, to: 32, counted: 25, short: 5 }] })]);
    const card = page.lowestCard();
    expect(card.big).toBe("No change needed");
    expect(card.text).toContain("At the coldest water seen often enough, 30–32 °C, most burns are long enough.");
    expect(card.text).not.toMatch(NEVER);
    const polish = (await mount([sensor("unknown", { state: "good_enough", ...BAND, bands: [{ from: 30, to: 32, counted: 25, short: 5 }] })], { language: "pl" })).lowestCard();
    expect(polish.big).toBe("Bez zmian");
    expect(polish.text).toContain("Przy najzimniejszej wodzie widzianej dość często, 30–32 °C, większość cykli trwa dość długo.");
  });

  it("too few burns: Counting, and how many of those needed are there at the band", async () => {
    const entities = [sensor("unknown", { state: "no_data", ...BAND, bands: [{ from: 30, to: 32, counted: 12, short: 3 }] })];
    const card = (await mount(entities)).lowestCard();
    expect(card.big).toBe("Counting");
    expect(card.text).toContain("12 of 20 burns at 30–32 °C.");
    const polish = (await mount(entities, { language: "pl" })).lowestCard();
    expect(polish.big).toBe("Liczenie");
    expect(polish.text).toContain("12 z 20 cykli przy 30–32 °C.");
  });

  it("too few burns with no band told: Counting, and the plain reason", async () => {
    const card = (await mount([sensor("unknown", { state: "no_data" })])).lowestCard();
    expect(card.big).toBe("Counting");
    expect(card.text).toContain("Nothing proposed yet: too few complete heating burns counted to judge.");
    expect(card.text).not.toMatch(/\d+ of \d+ burns/);
  });

  it("short everywhere: No value to propose, and the way to the breaks in the diagnosis", async () => {
    for (const bands of [undefined, [{ from: 38, to: 40, counted: 30, short: 24 }]]) {
      const entities = [sensor("unknown", { state: "short_everywhere", ...(bands ? { reference: 38, reference_to: 40, band_burns_needed: 20, bands } : {}) })];
      const card = (await mount(entities)).lowestCard();
      expect(card.big).toBe("No value to propose");
      expect(card.text).toContain("The boiler stops early at every water temperature seen often enough. See the breaks in the diagnosis.");
      expect(card.text).not.toMatch(NEVER);
      const polish = (await mount(entities, { language: "pl" })).lowestCard();
      expect(polish.big).toBe("Brak wartości do zaproponowania");
      expect(polish.text).toContain("Zobacz przerwy w diagnozie.");
    }
  });

  // W54: the burns that cannot be judged.
  const UNDECIDED = {
    state: "undecided",
    ...BAND,
    counted_burns: 30,
    short_share: 40,
    undecided_burns: 7,
    bands: [{ from: 30, to: 32, counted: 30, short: 12, undecided: 7 }],
  };

  it("undecided: Cannot tell in the value's place, and how many of the band's burns could not be judged", async () => {
    const card = (await mount([sensor("unknown", UNDECIDED)])).lowestCard();
    expect(card.big).toBe("Cannot tell");
    expect(card.text).toMatch(/\b7\b/);
    expect(card.text).toMatch(/\b30\b/);
    expect(card.text).toContain("30–32 °C");
    expect(card.text).not.toMatch(NEVER);
    expect(card.text).not.toContain("undecided_burns");
    const polish = (await mount([sensor("unknown", UNDECIDED)], { language: "pl" })).lowestCard();
    expect(polish.big).not.toBe("Cannot tell");
    expect(polish.big).not.toBe("");
    expect(polish.big).not.toMatch(NEVER);
    expect(polish.text).toMatch(/\b7\b/);
    expect(polish.text).toContain("30–32 °C");
    expect(polish.text).not.toMatch(NEVER);
  });

  it("undecided with no band or count told: Cannot tell with the plain reason, and no figure made up", async () => {
    const card = (await mount([sensor("unknown", { state: "undecided" })])).lowestCard();
    expect(card.big).toBe("Cannot tell");
    expect(card.text).not.toMatch(NEVER);
    expect(card.text).not.toMatch(/\d+ of \d+/);
    expect(card.text.trim()).not.toBe("");
  });

  it("undecided tells the band in °F as Home Assistant gives it", async () => {
    const entities = [state(MIN_FLOW, "unknown", { unit_of_measurement: "°F", ...UNDECIDED, reference: 86, reference_to: 89.6, bands: [{ from: 86, to: 89.6, counted: 30, short: 12, undecided: 7 }] })];
    const card = (await mount(entities, { unit: "°F" })).lowestCard();
    expect(card.big).toBe("Cannot tell");
    expect(card.text).toContain("86–90 °F");
    expect(card.text).not.toContain("°C");
  });

  it("undecided tells no count that is missing or wrong, and shows no junk", async () => {
    for (const wrong of [undefined, Number.NaN, Number.POSITIVE_INFINITY, "7", null, -4, [], {}, true]) {
      const attributes = {
        ...UNDECIDED,
        undecided_burns: wrong,
        bands: [{ from: 30, to: 32, counted: 30, short: 12, undecided: wrong }],
      };
      const card = (await mount([sensor("unknown", attributes)])).lowestCard();
      expect(card.big, JSON.stringify(wrong)).toBe("Cannot tell");
      expect(card.text, JSON.stringify(wrong)).not.toMatch(NEVER);
      expect(card.text).not.toContain("-4");
      expect(card.text).not.toContain("true");
      expect(card.text).not.toMatch(/\b7\b/);
    }
  });

  it("the count of undecided burns stands beside the other facts wherever it is above zero, and only there", async () => {
    for (const stateName of ["suggestion", "good_enough", "no_data", "short_everywhere"]) {
      const value = stateName === "suggestion" ? "32" : "unknown";
      const base = { state: stateName, ...BAND, counted_burns: 25, short_share: 20, bands: [{ from: 30, to: 32, counted: 25, short: 5 }] };
      const above = (await mount([sensor(value, { ...base, undecided_burns: 7 })])).lowestCard();
      expect(above.text, stateName).toMatch(/\b7\b/);
      expect(above.text).not.toMatch(NEVER);
      expect(above.text).not.toContain("undecided_burns");
      const zero = (await mount([sensor(value, { ...base, undecided_burns: 0 })])).lowestCard();
      const absent = (await mount([sensor(value, base)])).lowestCard();
      expect(zero.text, stateName).toBe(absent.text);
      expect(zero.big).toBe(absent.big);
    }
  });

  it("the count of undecided burns that is wrong stands nowhere", async () => {
    const base = { state: "good_enough", ...BAND, counted_burns: 25, bands: [{ from: 30, to: 32, counted: 25, short: 5 }] };
    const absent = (await mount([sensor("unknown", base)])).lowestCard();
    for (const wrong of [Number.NaN, Number.POSITIVE_INFINITY, "7", null, -4, [], {}, true]) {
      const card = (await mount([sensor("unknown", { ...base, undecided_burns: wrong })])).lowestCard();
      expect(card.text, JSON.stringify(wrong)).toBe(absent.text);
    }
  });

  it("good enough with no band told: No change needed with the plain reason", async () => {
    const card = (await mount([sensor("unknown", { state: "good_enough" })])).lowestCard();
    expect(card.big).toBe("No change needed");
    expect(card.text).toContain("Nothing proposed: most heating burns last long enough");
  });

  it("a suggestion shows its value, and no words in its place", async () => {
    const card = (await mount([sensor("32", { state: "suggestion", ...BAND, counted_burns: 30, short_share: 83, bands: [{ from: 30, to: 32, counted: 30, short: 25 }] })])).lowestCard();
    expect(card.big).toBe("32 °C");
    expect(card.text).toContain("30–32 °C");
    expect(card.text).not.toContain("No change needed");
    expect(card.text).not.toContain("Counting");
  });

  it("the state's own words stand in the value's place only where there is no value", async () => {
    // A temperature sensor never holds the words; were a value there with such a state, it is shown.
    const card = (await mount([sensor("34", { state: "good_enough", ...BAND })])).lowestCard();
    expect(card.big).toBe("34 °C");
  });

  it("inactive and not applicable: Nothing to propose", async () => {
    for (const state of ["inactive", "not_applicable"]) {
      expect((await mount([sensor("unknown", { state })])).lowestCard().big).toBe("Nothing to propose");
    }
  });

  it("an unknown state or none shows a dash and no raw key", async () => {
    for (const odd of [undefined, "weird", 7, null, ["good_enough"]]) {
      const card = (await mount([sensor("unknown", odd === undefined ? {} : { state: odd })])).lowestCard();
      expect(card.big, JSON.stringify(odd)).toBe("—");
      expect(card.text, JSON.stringify(odd)).not.toMatch(NEVER);
    }
  });

  it("tells the band in °F as Home Assistant gives it", async () => {
    const entities = [state(MIN_FLOW, "unknown", { unit_of_measurement: "°F", state: "no_data", reference: 86, reference_to: 89.6, band_burns_needed: 20, bands: [{ from: 86, to: 89.6, counted: 9, short: 2 }] })];
    const card = (await mount(entities, { unit: "°F" })).lowestCard();
    expect(card.text).toContain("9 of 20 burns at 86–90 °F.");
    expect(card.text).not.toContain("°C");
  });

  it("tells no band whose edges are wrong, equal or swapped, and no number that is none", async () => {
    const wrong: Array<Attributes> = [
      { reference: Number.NaN, reference_to: 32 },
      { reference: 30, reference_to: Number.POSITIVE_INFINITY },
      { reference: "30", reference_to: "32" },
      { reference: 30, reference_to: 30 },
      { reference: 32, reference_to: 30 },
      { reference: null, reference_to: null },
      { reference: 30 },
      { reference_to: 32 },
    ];
    for (const edges of wrong) {
      for (const state of ["good_enough", "no_data", "short_everywhere"]) {
        const card = (await mount([sensor("unknown", { state, band_burns_needed: 20, bands: [{ from: 30, to: 32, counted: 12, short: 3 }], ...edges })])).lowestCard();
        expect(card.text, `${state} ${JSON.stringify(edges)}`).not.toMatch(NEVER);
        expect(card.text).not.toContain("–NaN");
        expect(card.text).not.toMatch(/\d+ of 20 burns at/);
        expect(card.text).not.toContain("At the coldest water seen often enough");
      }
    }
  });

  it("tells no burns where the bands, their counts or the needed number are missing or wrong", async () => {
    const cases: Array<Attributes> = [
      { bands: undefined },
      { bands: "30-32" },
      { bands: [] },
      { bands: [null, "x", [30, 32]] },
      { bands: [{ from: 30, to: 32, counted: Number.NaN }] },
      { bands: [{ from: 30, to: 32, counted: "12" }] },
      { bands: [{ from: 30, to: 32, counted: -4 }] },
      { band_burns_needed: Number.NaN },
      { band_burns_needed: "20" },
      { band_burns_needed: -1 },
      { band_burns_needed: undefined },
    ];
    for (const change of cases) {
      const attributes = { state: "no_data", ...BAND, bands: [{ from: 30, to: 32, counted: 12, short: 3 }], ...change };
      const card = (await mount([sensor("unknown", attributes)])).lowestCard();
      expect(card.text, JSON.stringify(change)).not.toMatch(NEVER);
      expect(card.text).not.toMatch(/\d+ of \d+ burns at/);
      expect(card.big).toBe("Counting");
    }
  });

  it("tells the estimate from the boiler's power as about, with its outdoor temperature, and never as the value", async () => {
    const entities = [sensor("unknown", { state: "no_data", estimate_from_power: 38.6, estimate_outdoor: 3 })];
    const card = (await mount(entities)).lowestCard();
    expect(card.text).toMatch(/39 °C at 3 °C outdoors, if the curve just keeps the rooms warm with the valves open/);
    expect(card.big).toBe("Counting");
    expect(card.big).not.toContain("39");
    const polish = (await mount(entities, { language: "pl" })).lowestCard();
    expect(polish.text).toContain("przy 3 °C na zewnątrz, jeśli krzywa po prostu utrzymuje ciepło w pokojach przy otwartych zaworach");
  });

  it("tells the estimate without an outdoor temperature where the plugin gives none or a wrong one", async () => {
    for (const outdoor of [undefined, Number.NaN, Number.POSITIVE_INFINITY, "3", null, []]) {
      const card = (await mount([sensor("unknown", { state: "no_data", estimate_from_power: 38.6, ...(outdoor === undefined ? {} : { estimate_outdoor: outdoor }) })])).lowestCard();
      expect(card.text, JSON.stringify(outdoor)).toMatch(/39 °C if the curve just keeps the rooms warm with the valves open/);
      expect(card.text).not.toMatch(NEVER);
      expect(card.text).not.toContain(" at ");
    }
  });

  it("tells the outdoor temperature of the estimate in °F, and a negative one", async () => {
    const f = (await mount([state(MIN_FLOW, "unknown", { unit_of_measurement: "°F", state: "no_data", estimate_from_power: 101.5, estimate_outdoor: 37.4 })], { unit: "°F" })).lowestCard();
    expect(f.text).toMatch(/102 °F at 37 °F outdoors/);
    const cold = (await mount([sensor("unknown", { state: "no_data", estimate_from_power: 38.6, estimate_outdoor: -3 })])).lowestCard();
    expect(cold.text).toMatch(/at -3 °C outdoors|at −3 °C outdoors/);
  });

  it("still tells a gap in the estimate, and no estimate beside it", async () => {
    const card = (await mount([sensor("unknown", { state: "no_data", estimate_gap: "no_power" })])).lowestCard();
    expect(card.text).not.toContain("if the curve just keeps");
    expect(card.text).not.toMatch(NEVER);
  });
});

// ------------------------------------------------------------- what the diagnosis's load check waits for

const VERDICT = IDS.verdict;
const unchecked = (detail?: unknown) =>
  state(VERDICT, "fine", {
    reasons: [{ code: "load_unknown", kind: "missing", value: null, limit: null, ...(detail === undefined ? {} : { detail }) }],
  });
const DETAIL = (language: "en" | "pl", detail: string) =>
  TEXTS[language](`component.vtherm_smart_boiler.entity.sensor.verdict.state_attributes.detail.state.${detail}`);

/** The diagnosis card's sentence under "Mild days not checked". */
async function loadSentence(entities: State[], options: Options = {}): Promise<string> {
  const page = await mount(entities, options);
  const row = [...page.root.querySelectorAll(".row")].find((found) => found.querySelector(".mark.missing"));
  return (row?.querySelector(".what .muted.small")?.textContent ?? "").replace(/\s+/g, " ").trim();
}

describe("what the check of the mild days waits for", () => {
  const building = (attributes: Attributes) => [loss("unknown", attributes), threshold("15.0", { source: "default", ...attributes })];

  it("tells how far the measuring has got and what is missing, in English and Polish", async () => {
    const entities = [unchecked("house_not_measured"), ...building({ ...WAITING, heating_days: 13, outdoor_spread: 7.4 })];
    expect(await loadSentence(entities)).toBe(
      `Waiting for the house to be measured: 13 of 21 heating days, outdoors 7.4 of 8 °C apart. ${DETAIL("en", "house_not_measured")}.`,
    );
    expect(await loadSentence(entities, { language: "pl" })).toBe(
      `Czekam na pomiar domu: 13 z 21 dni grzania, na zewnątrz 7,4 z 8 °C różnicy. ${DETAIL("pl", "house_not_measured")}.`,
    );
  });

  it("tells only what is still short: the days, the spread, or a measurement not certain enough", async () => {
    const text = (attributes: Attributes) => loadSentence([unchecked("house_not_measured"), ...building({ ...WAITING, ...attributes })]);
    const days = await text({ heating_days: 13, outdoor_spread: 9 });
    expect(days).toContain("measured: 13 of 21 heating days. ");
    expect(days).not.toContain("apart");
    const spread = await text({ waits_for: "spread", heating_days: 25, outdoor_spread: 7.4 });
    expect(spread).toContain("measured: outdoors 7.4 of 8 °C apart. ");
    expect(spread).not.toContain("heating days");
    const accuracy = await text({ waits_for: "accuracy", heating_days: 24, outdoor_spread: 9 });
    expect(accuracy).toContain("not certain enough yet (heating days: 24). More days help");
    expect(accuracy).not.toContain(" of ");
  });

  it("of two values reset on different days tells the one with the fewer days", async () => {
    const entities = [
      unchecked("house_not_measured"),
      loss("unknown", { ...WAITING, heating_days: 13 }),
      threshold("15.0", { source: "default", ...WAITING, heating_days: 4 }),
    ];
    expect(await loadSentence(entities)).toContain("4 of 21 heating days");
  });

  it("after a reset says from when the days count, with the reset of the value it tells", async () => {
    const entities = [
      unchecked("house_not_measured"),
      loss("unknown", { ...WAITING, heating_days: 13, outdoor_spread: 7.4, reset_at: "2026-12-15T10:00:00+00:00" }),
      threshold("15.0", { source: "default", ...WAITING, heating_days: 20, reset_at: "2026-11-02T10:00:00+00:00" }),
    ];
    const english = await loadSentence(entities);
    expect(english).toMatch(/apart\. Days from before the reset on .*15.* do not count\. The house's/);
    expect(english).toContain("2026");
    expect(english).not.toMatch(NEVER);
    expect(await loadSentence(entities, { language: "pl" })).toMatch(/różnicy\. Dni sprzed resetu 15 .*2026.* się nie liczą\. Brakuje/);
    // A reset that cannot be read, or one of a value that is not waited for, says nothing.
    for (const reset_at of [undefined, "not a date", 3, null]) {
      const text = await loadSentence([unchecked("house_not_measured"), ...building({ ...WAITING, heating_days: 13, reset_at })]);
      expect(text, String(reset_at)).not.toContain("reset");
      expect(text, String(reset_at)).toContain("13 of 21 heating days");
    }
    const other = await loadSentence([unchecked("heating_threshold_not_measured"), entities[1], threshold("15.0", { source: "default", ...WAITING })]);
    expect(other).not.toContain("reset");
  });

  it("says nothing of a reset where no progress is told", async () => {
    const text = await loadSentence([unchecked("house_not_measured"), ...building({ reset_at: "2026-12-15T10:00:00+00:00" })]);
    expect(text).toBe(`${DETAIL("en", "house_not_measured")}.`);
  });

  it("with one value counting already tells the other's days", async () => {
    const entities = [
      unchecked("house_not_measured"),
      loss("0.214", { source: "measured", confidence: 0.7 }),
      threshold("15.0", { source: "default", ...WAITING, heating_days: 4 }),
    ];
    expect(await loadSentence(entities)).toContain("4 of 21 heating days");
  });

  it("with one value missing tells that one, never the other's days", async () => {
    const entities = [
      loss("unknown", { ...WAITING, heating_days: 13 }),
      threshold("15.0", { source: "default", ...WAITING, heating_days: 4 }),
    ];
    const lossText = await loadSentence([unchecked("heat_loss_not_measured"), ...entities]);
    expect(lossText).toContain("13 of 21 heating days");
    expect(lossText).toContain(DETAIL("en", "heat_loss_not_measured"));
    const thresholdText = await loadSentence([unchecked("heating_threshold_not_measured"), ...entities]);
    expect(thresholdText).toContain("4 of 21 heating days");
    expect(thresholdText).toContain(DETAIL("en", "heating_threshold_not_measured"));
  });

  it("waits for no measuring where something else is missing first", async () => {
    for (const detail of ["min_power_missing", "outdoor_missing", "heat_not_known"]) {
      const text = await loadSentence([unchecked(detail), ...building({ ...WAITING, heating_days: 13 })]);
      expect(text, detail).toBe(`${DETAIL("en", detail)}.`);
      expect(DETAIL("en", detail), detail).not.toBe("");
    }
  });

  it("names what is missing alone where the plugin tells no days, or wrong ones", async () => {
    const wrong: Attributes[] = [
      {},
      { waits_for: "days" },
      { ...WAITING, heating_days: undefined },
      { ...WAITING, heating_days: "13" },
      { ...WAITING, heating_days: Number.NaN },
      { ...WAITING, heating_days: -1 },
      { ...WAITING, heating_days: 21, outdoor_spread: "7" },
    ];
    for (const attributes of wrong) {
      const text = await loadSentence([unchecked("house_not_measured"), ...building(attributes)]);
      expect(text, JSON.stringify(attributes)).toBe(`${DETAIL("en", "house_not_measured")}.`);
    }
    // Neither of the two values' entities is there at all.
    expect(await loadSentence([unchecked("house_not_measured")])).toBe(`${DETAIL("en", "house_not_measured")}.`);
  });

  it("falls back to the plain text for a detail that is not known, missing or of a wrong type", async () => {
    for (const detail of [undefined, "estimate_only", "toString", "", 3, null, {}]) {
      const text = await loadSentence([unchecked(detail), ...building({ ...WAITING, heating_days: 13 })]);
      expect(text, String(detail)).toBe(localize("en", "checks.why_load_unknown"));
    }
  });

  it("tells the spread in °F", async () => {
    const entities = [unchecked("house_not_measured"), ...building({ ...WAITING, heating_days: 13, outdoor_spread: 13.3, outdoor_spread_needed: 14.4 })];
    expect(await loadSentence(entities, { unit: "°F" })).toMatch(/outdoors 13\.3 of 14\.4 °F apart/);
  });

  it("nowhere tells the user to enter a value of the house, or that an entered one wins", () => {
    for (const language of ["en", "pl"] as const) {
      const words = [
        ...["house_not_measured", "heat_loss_not_measured", "heating_threshold_not_measured"].map((detail) => DETAIL(language, detail)),
        ...["building_hint", "why_load_unknown", "reset_confirm_loss", "reset_confirm_threshold"].map((key) => localize(language, `checks.${key}`)),
        TEXTS[language]("component.vtherm_smart_boiler.entity.sensor.lowest_water_suggestion.state_attributes.estimate_gap.state.design_load"),
      ];
      for (const text of words) {
        expect(text).not.toBe("");
        expect(text).not.toMatch(/\bentered\b|(?<!nothing to )\benter\b|wpisan|wpisz/i);
      }
    }
  });
});

// ------------------------------------------------------------------------------------- the words

describe("the page's new words, in both languages", () => {
  const NEW = [
    "checks.restore",
    "checks.restore_failed",
    "checks.reset_on",
    "checks.reset_confirm_loss",
    "checks.reset_confirm_threshold",
    "checks.restore_confirm",
    "checks.restore_confirm_plain",
    "checks.early_range_accuracy",
    "checks.early_range",
    "checks.early_accuracy",
    "checks.early_shown_only",
    "checks.early_threshold",
    "checks.early_threshold_plain",
    "checks.early_threshold_usual",
    "checks.progress_days",
    "checks.progress_spread",
    "checks.progress_first_value",
    "checks.progress_first_value_plain",
    "checks.progress_first_threshold",
    "checks.progress_too_mild",
    "checks.progress_waits_spread",
    "checks.progress_waits_accuracy",
    "checks.load_waits",
    "checks.load_waits_accuracy",
    "checks.load_waits_reset",
    "checks.why_load_unknown",
    "checks.building_hint",
    "checks.lowest_water_why.short_everywhere",
    "checks.lowest_water_why.undecided",
    "checks.lowest_water_cannot_tell",
    "checks.lowest_water_undecided_band",
    "checks.lowest_water_no_change",
    "checks.lowest_water_counting",
    "checks.lowest_water_no_value",
    "checks.lowest_water_none",
    "checks.lowest_water_good_band",
    "checks.lowest_water_counting_band",
    "checks.lowest_water_estimate_at",
    "checks.lowest_water_estimate_if",
    "journal.building_reset",
    "journal.building_restored",
    "journal.building_of.loss_coefficient",
    "journal.building_of.heating_threshold",
    "journal.building_unknown",
    "journal.building_was",
    "journal.building_was_none",
    "journal.building_by",
    "journal.building_by_automation",
    "journal.building_by_removed",
  ];
  const holes = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

  it("has every key in English and in Polish, with the same places to fill in", () => {
    const english = new Set(keysOf(LANGUAGES.en));
    const polish = new Set(keysOf(LANGUAGES.pl));
    for (const key of NEW) {
      expect(english.has(key), `en ${key}`).toBe(true);
      expect(polish.has(key), `pl ${key}`).toBe(true);
      expect(holes(localize("pl", key)), key).toEqual(holes(localize("en", key)));
      expect(localize("en", key).trim(), key).not.toBe("");
      expect(localize("pl", key).trim(), key).not.toBe("");
    }
  });

  it("fills the undecided band's text with the count, the band's burns and the band, in both languages", () => {
    for (const language of ["en", "pl"] as const) {
      const text = localize(language, "checks.lowest_water_undecided_band", { undecided: "7", counted: "30", band: "30–32 °C" });
      expect(text, language).toContain("7");
      expect(text, language).toContain("30");
      expect(text, language).toContain("30–32 °C");
      expect(text, language).not.toMatch(/\{\w+\}/);
    }
    expect(holes(localize("en", "checks.lowest_water_undecided_band"))).toEqual(["band", "counted", "undecided"]);
    // The undecided count may be 1 or 2 to 4: no noun that must agree with it comes right after it
    // (the `counted` figure is 20 or more, and may stand before its noun).
    expect(localize("en", "checks.lowest_water_undecided_band")).not.toMatch(/\{undecided\} (burns|heating burns)\b/);
    expect(localize("pl", "checks.lowest_water_undecided_band")).not.toMatch(/\{undecided\} (paleń|cykli|cykle|cykl|pale|palenia)\b/u);
    expect(localize("en", "checks.lowest_water_cannot_tell")).toBe("Cannot tell");
  });

  it("leaves no English in the Polish words, except where the words are alike", () => {
    for (const key of NEW) {
      const same = localize("pl", key) === localize("en", key);
      // Only a text made of its places and symbols alone reads the same in both.
      if (same) expect(localize("en", key).replace(/\{\w+\}|[±%\s]/g, ""), key).toBe("");
    }
  });

  it("states in the reset's confirmation the 3 days of a first value and the 3 weeks of one that counts, as the plan says", () => {
    for (const key of ["checks.reset_confirm_loss", "checks.reset_confirm_threshold"]) {
      expect(localize("en", key)).toContain("3 heating days");
      expect(localize("en", key)).toContain("3 weeks");
      expect(localize("en", key)).toContain("a year");
      expect(localize("pl", key)).toContain("3 dniach grzania");
      expect(localize("pl", key)).toContain("3 tygodniach");
      expect(localize("pl", key)).toContain("rok");
    }
  });

  it("calls an early value early and the one in use assumed, in the integration's own words", () => {
    // Plan (F): the loss's chip says Early, the threshold's says Assumed.
    expect(SOURCE("en", "loss_coefficient", "early")).toBe("Early");
    expect(SOURCE("en", "heating_threshold", "default")).toMatch(/assumed/i);
    expect(SOURCE("pl", "loss_coefficient", "early")).not.toBe("");
    expect(SOURCE("pl", "loss_coefficient", "early")).not.toBe(SOURCE("en", "loss_coefficient", "early"));
  });
});
