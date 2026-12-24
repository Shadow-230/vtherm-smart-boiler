// @vitest-environment happy-dom
// W32 step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8 point 4 and R6.3; research
// contract "Step 11", D): every control alarm and reason W32 adds has its words in the dashboard's
// alarms widget, the Status view and the journal, in English and Polish — the alarm "circuit's water
// too hot" names its circuits (by name, never by code), and `alarm_second_circuit_lost` tells why the
// circuit the boiler mixes itself was given back. Wrong, missing and mixed-up input: a reason of the
// wrong type, a code nobody has words for, a list of names that is no list, an alarm that is off, a
// clear alarm that still holds a reason — nothing throws, no raw key or code is shown.
//
// Written from the plan and the contract, not from the code. The plugin's own texts are read from its
// translation files, as Home Assistant hands them to the page.
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import plugin from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pluginPl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { alarmList, circuitsFound, SAYS_STATUS } from "./status";
import type { AlarmsView } from "./alarms";
import "./dashboard-widgets"; // defines the widgets' elements
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ALARMS_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import type { JournalEntry } from "./journal";
import { localize } from "./localize";
import type { HassEntity, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => followUnit());

/** The plugin's texts as Home Assistant hands them to the page: a dotted key under `component.<domain>.`. */
const textsOf = (tree: unknown) => (key: string): string => {
  let node: unknown = tree;
  for (const part of key.split(".").slice(2)) {
    if (typeof node !== "object" || node === null) return "";
    node = (node as Record<string, unknown>)[part];
  }
  return typeof node === "string" ? node : "";
};
const TEXTS = { en: textsOf(plugin), pl: textsOf(pluginPl) };
type Language = "en" | "pl";

const HOT = "alarm_circuit_too_hot";
const LOST = "alarm_second_circuit_lost";
const FAULTS = ["not_shown", "another_controller", "switch_not_taken", "not_active", "not_present", "no_value", "internal_error", "out_of_reach"];
const NEVER = /undefined|NaN|\[object|\bnull\b|state_attributes|binary_sensor\.|journal\.|why\.|\{\w+\}/;

// ------------------------------------------------------------------------------- the pure reading

describe("the circuits too hot told by name (circuitsFound)", () => {
  it("puts the plugin's label before the names, for that alarm alone", () => {
    expect(circuitsFound(TEXTS.en, HOT, "Floor, Bath")).toBe("Circuits too hot: Floor, Bath");
    expect(circuitsFound(TEXTS.pl, HOT, "Podłoga, Łazienka")).toBe("Za gorące obiegi: Podłoga, Łazienka");
    for (const key of [LOST, "long_burn", "alarm_pressure_low", "", "alarm_circuit_too_hot_extra"]) {
      expect(circuitsFound(TEXTS.en, key, "Floor"), key).toBeNull();
    }
  });

  it("gives the names alone where the plugin's texts are not to be had", () => {
    expect(circuitsFound(null, HOT, "Floor, Bath")).toBe("Floor, Bath");
    expect(circuitsFound(() => "", HOT, "Floor")).toBe("Floor");
  });
});

describe("the alarms that say why in their status (SAYS_STATUS, alarmList)", () => {
  it("holds the outdoor sensor's check and the circuit the boiler mixes", () => {
    expect(SAYS_STATUS.has("outdoor_sensor_problem")).toBe(true);
    expect(SAYS_STATUS.has(LOST)).toBe(true);
    expect(SAYS_STATUS.has(HOT)).toBe(false);
    expect(SAYS_STATUS.has("alarm_pressure_low")).toBe(false);
  });

  const entity = (id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
    entity_id: id, state, attributes, last_changed: "", last_updated: "",
  });

  it("reads the reason of a circuit given back from the status, not of another alarm", () => {
    const states = {
      "binary_sensor.lost": entity("binary_sensor.lost", "on", { status: "switch_not_taken" }),
      "binary_sensor.low": entity("binary_sensor.low", "on", { status: "switch_not_taken" }),
    };
    const list = alarmList({ [LOST]: "binary_sensor.lost", alarm_pressure_low: "binary_sensor.low" }, states);
    expect(list.find((a) => a.key === LOST)?.reason).toBe("switch_not_taken");
    expect(list.find((a) => a.key === "alarm_pressure_low")?.reason).toBeNull();
  });

  it("reads no reason from a status of the wrong type", () => {
    for (const wrong of [7, null, true, ["switch_not_taken"], { code: "x" }, Number.NaN]) {
      const states = { "binary_sensor.lost": entity("binary_sensor.lost", "on", { status: wrong }) };
      const list = alarmList({ [LOST]: "binary_sensor.lost" }, states);
      expect(list[0].reason, JSON.stringify(wrong)).toBeNull();
    }
  });

  it("keeps the names of the circuits too hot, whatever else the list holds", () => {
    const states = { "binary_sensor.hot": entity("binary_sensor.hot", "on", { level: "warning", circuits: ["Floor", 7, null, "Bath"] }) };
    const [hot] = alarmList({ [HOT]: "binary_sensor.hot" }, states);
    expect(hot.circuits).toEqual(["Floor", "Bath"]);
    const wrong = { "binary_sensor.hot": entity("binary_sensor.hot", "on", { circuits: "Floor" }) };
    expect(alarmList({ [HOT]: "binary_sensor.hot" }, wrong)[0].circuits).toBeUndefined();
  });
});

describe("the plugin's own texts for the new alarm", () => {
  it("has the circuit given back's name and every reason it can give, in both languages", () => {
    for (const language of ["en", "pl"] as Language[]) {
      const texts = TEXTS[language];
      const path = (rest: string) => `component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.${rest}`;
      expect(texts(path("name")), language).not.toBe("");
      expect(texts(path("state_attributes.status.name")), language).not.toBe("");
      for (const fault of FAULTS) {
        expect(texts(path(`state_attributes.status.state.${fault}`)), `${language} ${fault}`).not.toBe("");
      }
      expect(texts(`component.vtherm_smart_boiler.entity.binary_sensor.${HOT}.state_attributes.circuits.name`), language).not.toBe("");
    }
    // The two languages differ: nothing was left in English.
    const english = TEXTS.en(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.switch_not_taken`);
    const polish = TEXTS.pl(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.switch_not_taken`);
    expect(polish).not.toBe(english);
  });

  it("has the page's own line for each new alarm in the alarms widget and the journal", () => {
    for (const language of ["en", "pl"]) {
      for (const key of [HOT, LOST]) {
        const text = localize(language, `journal.about_${key}`);
        expect(text, `${language} ${key}`).not.toBe(`journal.about_${key}`);
        expect(text.trim()).not.toBe("");
      }
    }
    expect(localize("pl", `journal.about_${LOST}`)).not.toBe(localize("en", `journal.about_${LOST}`));
  });

  it("has a page line for every control alarm the plugin names, so none shows as a raw key", () => {
    const alarms = Object.keys(
      (plugin as unknown as { entity: { binary_sensor: Record<string, unknown> } }).entity.binary_sensor,
    ).filter((key) => key.startsWith("alarm_"));
    expect(alarms).toContain(LOST);
    expect(alarms).toContain(HOT);
    for (const language of ["en", "pl"]) {
      for (const key of alarms) {
        expect(localize(language, `journal.about_${key}`), `${language} ${key}`).not.toBe(`journal.about_${key}`);
      }
    }
  });
});

// ------------------------------------------------------------------------------- the widget

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

const ENTITIES = { [HOT]: "binary_sensor.hot", [LOST]: "binary_sensor.lost", control_state: "sensor.control_state" };
const INSTALLATION = {
  entry_id: "abc", title: "Boiler", entities: ENTITIES, signals: {}, boiler: { type: null, dhw: "combi", condensing: true },
  circuits: [], weather: null,
} as unknown as Installation;

const row = (key: string, finding: unknown, reason: unknown = null) => ({
  key, level: "alarm", entity_id: ENTITIES[key as keyof typeof ENTITIES], reason, finding, limit: null, since: null, why: null,
});
const view = (...alarms: unknown[]): AlarmsView =>
  ({ alarms, unknown: [], shortfalls: {}, checks: [] }) as unknown as AlarmsView;

/** The alarms widget with the alarms given, its texts the plugin's, a row's "Why?" unfolded. */
async function widget(alarms: unknown[], language: Language = "en") {
  const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  host.hass.setLanguage(language);
  host.hass.setWebSocketHandler((message) => {
    if (message.type === "vtherm_smart_boiler/alarms") return view(...alarms);
    if (message.type === "vtherm_smart_boiler/installation") return INSTALLATION;
    throw { code: "unknown_command", message: String(message.type) };
  });
  const entry = host
    .resolved("global_widget")
    .find((found) => (found.contribution as { component: string }).component === ALARMS_WIDGET_TAG) as PlacedEntry;
  const element = (await host.render(entry, {})) as unknown as HTMLElement & { updateComplete: Promise<unknown> };
  await settle();
  (element as unknown as { texts: (key: string) => string }).texts = TEXTS[language];
  await element.updateComplete;
  const root = element.shadowRoot as ShadowRoot;
  for (const why of root.querySelectorAll<HTMLButtonElement>("button.why")) why.click();
  await element.updateComplete;
  return root;
}
const fold = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const whyOf = (root: ShadowRoot, key: string) => fold(root.querySelector(`li.alarm[data-key="${key}"] .why-part`)?.textContent);

describe("the alarms widget tells the new alarms", () => {
  it("names the circuits too hot, in English and in Polish", async () => {
    expect(whyOf(await widget([row(HOT, "Floor, Bath")]), HOT)).toContain("Circuits too hot: Floor, Bath");
    expect(whyOf(await widget([row(HOT, "Podłoga, Łazienka")], "pl"), HOT)).toContain("Za gorące obiegi: Podłoga, Łazienka");
  });

  it("tells why the circuit the boiler mixes was given back, each reason in its own words", async () => {
    const seen = new Set<string>();
    for (const fault of FAULTS) {
      const found = whyOf(await widget([row(LOST, fault)]), LOST);
      const words = TEXTS.en(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.${fault}`);
      expect(found, fault).toContain(words);
      expect(found, fault).not.toContain(fault); // never the bare code
      seen.add(found);
    }
    expect(seen.size).toBe(FAULTS.length);
    const polish = whyOf(await widget([row(LOST, "switch_not_taken")], "pl"), LOST);
    expect(polish).toContain(TEXTS.pl(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.switch_not_taken`));
  });

  it("names the alarm in the plugin's words", async () => {
    const root = await widget([row(LOST, "not_active")]);
    expect(fold(root.querySelector(`li.alarm[data-key="${LOST}"] .name`)?.textContent)).toBe(
      "Control: circuit mixed by the boiler given back",
    );
  });

  // A finding that is no text — the answer's own type is checked by nobody before the widget.
  it.each([
    ["a number", 7],
    ["null", null],
    ["a boolean", true],
    ["a list", ["Floor"]],
    ["an object", {}],
    ["an empty text", ""],
    ["NaN", Number.NaN],
  ])("shows no junk for a finding that is %s", async (_what, finding) => {
    const root = await widget([row(HOT, finding), row(LOST, finding)]);
    expect(root.querySelectorAll("li.alarm")).toHaveLength(2);
    expect(fold(root.textContent)).not.toMatch(NEVER);
  });

  it("shows a code the plugin has no words for as the plugin sent it, never as a path or junk", async () => {
    const root = await widget([row(LOST, "some_new_reason")]);
    expect(fold(root.textContent)).not.toMatch(NEVER);
  });
});

// ------------------------------------------------------------------------------- the Status view

describe("the Status view tells the new alarms", () => {
  const state = (id: string, value: string, attributes: Record<string, unknown> = {}) => ({
    entity_id: id, state: value, attributes, last_changed: "", last_updated: "",
  });

  async function status(entities: Array<ReturnType<typeof state>>, language: Language = "en"): Promise<string> {
    await import("./status-view");
    const element = document.createElement("vtherm-smart-boiler-status") as HTMLElement & {
      hass: unknown; installation: unknown; texts: unknown; updateComplete: Promise<boolean>;
    };
    element.hass = {
      language, locale: { language, time_zone: "server", time_format: "24" }, config: { time_zone: "UTC" },
      user: { is_admin: true },
      states: Object.fromEntries(entities.map((e) => [e.entity_id, e])),
    } as unknown as HomeAssistant;
    element.installation = {
      entry_id: "e", title: "Boiler", boiler: { type: "single_tank", dhw: "storage", condensing: true },
      circuits: [], signals: {}, weather: null, curve: null, short_burn_min: 10,
      entities: { [HOT]: "binary_sensor.hot", [LOST]: "binary_sensor.lost" },
    } as unknown as Installation;
    element.texts = TEXTS[language];
    document.body.append(element);
    await element.updateComplete;
    const text = fold((element.shadowRoot as ShadowRoot).textContent);
    element.remove();
    return text;
  }
  const lost = (attributes: Record<string, unknown>, value = "on") => state("binary_sensor.lost", value, attributes);

  it("gives the reason of a circuit given back, each in the plugin's words, English and Polish", async () => {
    for (const fault of FAULTS) {
      const words = TEXTS.en(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.${fault}`);
      const found = await status([lost({ status: fault })]);
      expect(found, fault).toContain(words);
      expect(found, fault).not.toMatch(NEVER);
    }
    const polish = await status([lost({ status: "no_value" })], "pl");
    expect(polish).toContain(TEXTS.pl(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.no_value`));
  });

  it("gives no reason where the status is of the wrong type or a code nobody has words for", async () => {
    for (const wrong of [7, null, true, ["no_value"], {}, "", "some_new_reason"]) {
      const found = await status([lost({ status: wrong })]);
      expect(found, JSON.stringify(wrong)).not.toMatch(NEVER);
      expect(found, JSON.stringify(wrong)).not.toContain("some_new_reason");
    }
  });

  it("gives no reason once the alarm is off, though the entity still holds one", async () => {
    const words = TEXTS.en(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.no_value`);
    expect(await status([lost({ status: "no_value" }, "off")])).not.toContain(words);
  });

  it("does not take the reason of another alarm for this one's status, nor the reverse", async () => {
    // Another alarm's status is no reason of its own; only the two named say theirs there.
    const found = await status([state("binary_sensor.hot", "on", { level: "warning", status: "no_value", circuits: ["Floor"] })]);
    expect(found).not.toContain(TEXTS.en(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.no_value`));
    expect(found).toContain("Circuits too hot: Floor");
  });
});

// ------------------------------------------------------------------------------- the journal

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  texts: ((key: string) => string) | null;
  entryText(entry: JournalEntry): { title: string; detail: string };
};
let Journal: new () => JournalUnderTest;

beforeAll(async () => {
  vi.stubGlobal("location", { hash: "#journal", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  vi.stubGlobal("history", { state: null, replaceState: () => undefined });
  Journal = (await import("./journal-view")).SmartBoilerJournal as unknown as new () => JournalUnderTest;
});
afterAll(() => void vi.unstubAllGlobals());

describe("the journal tells the new alarms", () => {
  const AT = Date.UTC(2026, 11, 24, 14, 0) / 1000;
  const tab = (language: Language = "en"): JournalUnderTest => {
    const journal = new Journal();
    journal.hass = {
      language, locale: { language, time_zone: "server", time_format: "24" }, config: { time_zone: "UTC" }, states: {},
    } as unknown as HomeAssistant;
    journal.installation = { entities: ENTITIES } as unknown as Installation;
    journal.texts = TEXTS[language];
    return journal;
  };
  const said = (entry: Record<string, unknown>, language: Language = "en") => {
    const { title, detail } = tab(language).entryText({ at: AT, level: "alarm", ...entry } as unknown as JournalEntry);
    return { title, detail, all: `${title} | ${detail}` };
  };

  it("names the circuits too hot where the alarm came on, changed and ended", () => {
    const on = said({ kind: "alarm_on", subject: HOT, reasons: ["Floor, Bath"] });
    expect(on.title).toBe("Circuit water too hot");
    expect(on.detail).toContain("Circuits too hot: Floor, Bath");
    const changed = said({ kind: "alarm_changed", subject: HOT, was_level: "alarm", reasons: ["Floor"], was_reason: "Floor, Bath" });
    expect(changed.detail).toContain("Circuits too hot: Floor, Bath");
    expect(changed.detail).toContain("Circuits too hot: Floor");
    const off = said({ kind: "alarm_off", subject: HOT, reasons: ["Floor"], cause: "cleared" });
    expect(off.detail).toContain("Circuits too hot: Floor");
    expect(on.all).not.toMatch(NEVER);
    expect(said({ kind: "alarm_on", subject: HOT, reasons: ["Podłoga, Łazienka"] }, "pl").detail).toContain("Za gorące obiegi: Podłoga, Łazienka");
  });

  it("tells why the circuit the boiler mixes was given back, each reason in the plugin's words", () => {
    for (const fault of FAULTS) {
      const found = said({ kind: "alarm_on", subject: LOST, reasons: [fault] });
      const words = TEXTS.en(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.${fault}`);
      expect(found.detail, fault).toContain(words);
      expect(found.title).toBe("Control: circuit mixed by the boiler given back");
      expect(found.all, fault).not.toMatch(NEVER);
    }
    expect(said({ kind: "alarm_on", subject: LOST, reasons: ["not_active"] }, "pl").detail).toContain(
      TEXTS.pl(`component.vtherm_smart_boiler.entity.binary_sensor.${LOST}.state_attributes.status.state.not_active`),
    );
  });

  it.each([
    ["missing", undefined],
    ["empty", []],
    ["a null", [null]],
    ["a number", [7]],
    ["an object", [{}]],
    ["a text, not a list", "x"],
  ])("says what the alarm watches where its reasons are %s, never an empty description or junk", (_what, reasons) => {
    for (const subject of [HOT, LOST]) {
      const found = said({ kind: "alarm_on", subject, reasons });
      expect(found.detail.trim(), subject).not.toBe("");
      expect(found.all, subject).not.toMatch(NEVER);
    }
  });

  it("does not crash where the texts are not to be had", () => {
    const journal = tab();
    journal.texts = null;
    for (const subject of [HOT, LOST]) {
      const { title, detail } = journal.entryText({ at: AT, kind: "alarm_on", subject, level: "alarm", reasons: ["Floor"] } as unknown as JournalEntry);
      expect(title.trim()).not.toBe("");
      expect(detail).not.toMatch(/undefined|\[object|NaN/);
    }
  });
});
