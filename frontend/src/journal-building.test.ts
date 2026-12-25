// W34 (docs/en/development/plans/plan-w34-measured-values.md, "Settled: the reset and its undo
// (C)", "The journal", W34-D2): the Journal tab tells the two new kinds — a measured building value
// reset (`building_reset`) and the reset undone (`building_restored`): which value, what it was,
// and who — a person by name, a person since removed, or an automation. Who is told to an
// administrator only: the plugin gives the name to administrators alone, and the page leaves it out
// for anyone else. A part of the wrong type or missing reads as not said, never a crash or a raw key.
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { groupOf, type JournalEntry } from "./journal";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  optionTexts: ((key: string) => string) | null;
  texts: ((key: string) => string) | null;
  answer: unknown;
  entryText(entry: JournalEntry): { title: string; detail: string };
  render(): unknown;
};

let Journal: new () => JournalUnderTest;

beforeAll(async () => {
  vi.stubGlobal("location", { hash: "#journal", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  vi.stubGlobal("history", { state: null, replaceState: () => undefined });
  Journal = (await import("./journal-view")).SmartBoilerJournal as unknown as new () => JournalUnderTest;
});

afterAll(() => void vi.unstubAllGlobals());
afterEach(() => followUnit());

const AT = Date.UTC(2026, 11, 20, 10, 0) / 1000;
const LEAKS = /undefined|null|NaN|Infinity|\[object|\{\w+\}|journal\./;

/** The Journal tab; `admin`: `true` an administrator, `false` a user who is not, `null` none known. */
function tab(language = "en", admin: boolean | null = true): JournalUnderTest {
  const journal = new Journal();
  journal.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    user: admin === null ? undefined : { is_admin: admin },
    states: {},
  } as unknown as HomeAssistant;
  journal.installation = { entities: {} } as unknown as Installation;
  return journal;
}

const reset = (extra: Record<string, unknown> = {}) =>
  ({ at: AT, kind: "building_reset", subject: "loss_coefficient", value: 0.25, ...extra }) as unknown as JournalEntry;
const restored = (extra: Record<string, unknown> = {}) =>
  ({ at: AT, kind: "building_restored", subject: "loss_coefficient", ...extra }) as unknown as JournalEntry;

describe("a measured building value reset, and the reset undone (W34)", () => {
  it("tells the reset: which value, what it was, and who, in English", () => {
    const text = tab().entryText(reset({ user_name: "Ann" }));
    expect(text.title).toBe("Heat loss: measured value reset");
    // The loss is kept per kelvin; in °C Home Assistant's unit is written per °C, never per K.
    expect(text.detail).toBe("was 0.25 kW/°C · by Ann");
  });

  it("tells the undo: which value and who, and nothing of what it was", () => {
    const text = tab().entryText(restored({ user_name: "Ann", value: 0.25 }));
    expect(text.title).toBe("Heat loss: reset undone");
    expect(text.detail).toBe("by Ann");
    expect(text.detail).not.toContain("was");
  });

  it("tells the heating threshold's reset with its temperature", () => {
    const text = tab().entryText(reset({ subject: "heating_threshold", value: 15, user_name: "Ann" }));
    expect(text.title).toBe("Heating threshold: measured value reset");
    expect(text.detail).toBe("was 15 °C · by Ann");
    expect(tab().entryText(restored({ subject: "heating_threshold", user_name: "Ann" })).title).toBe("Heating threshold: reset undone");
  });

  it("tells both in Polish, with the decimal comma", () => {
    const text = tab("pl").entryText(reset({ user_name: "Ania" }));
    expect(text.title).toBe("Strata ciepła: zmierzona wartość zresetowana");
    expect(text.detail).toBe("była 0,25 kW/°C · przez Ania");
    expect(tab("pl").entryText(restored({ user_name: "Ania" })).title).toBe("Strata ciepła: reset cofnięty");
    expect(tab("pl").entryText(reset({ subject: "heating_threshold", value: 15, user_name: "Ania" })).title).toBe(
      "Próg grzania: zmierzona wartość zresetowana",
    );
  });

  it("tells the value in Home Assistant's unit: a threshold in °F, a loss per °F", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    expect(tab().entryText(reset({ subject: "heating_threshold", value: 15 })).detail).toContain("59 °F");
    // 0.25 kW per kelvin is 0.139 kW per °F.
    expect(tab().entryText(reset({ value: 0.25 })).detail).toContain("0.139 kW/°F");
  });

  it("files both with the settings: they are a change made by hand", () => {
    expect(groupOf(reset())).toBe("settings");
    expect(groupOf(restored())).toBe("settings");
  });
});

describe("who is told (W34-D2: the name goes to administrators only)", () => {
  it("names the person to an administrator", () => {
    expect(tab().entryText(reset({ user_name: "Ann" })).detail).toContain("by Ann");
    expect(tab().entryText(restored({ user_name: "Ann" })).detail).toBe("by Ann");
  });

  it("says a user since removed where the name is empty: the ID is known, the user is not any more", () => {
    for (const make of [reset, restored]) {
      expect(tab().entryText(make({ user_name: "" })).detail).toContain("by a user since removed");
      expect(tab().entryText(make({ user_name: "" })).detail).not.toContain("automation");
    }
    expect(tab("pl").entryText(reset({ user_name: "" })).detail).toContain("przez usuniętego już użytkownika");
  });

  it("says an automation where there is no name at all", () => {
    for (const make of [reset, restored]) {
      expect(tab().entryText(make()).detail).toContain("by an automation");
      expect(tab().entryText(make()).detail).not.toContain("removed");
    }
    expect(tab("pl").entryText(reset()).detail).toContain("przez automatyzację");
  });

  it("tells nobody to a user who is not an administrator, whatever the entry holds", () => {
    for (const admin of [false, null]) {
      for (const make of [reset, restored]) {
        for (const extra of [{ user_name: "Ann" }, { user_name: "" }, {}]) {
          const text = tab("en", admin).entryText(make(extra));
          const label = `${String(admin)} ${make.name} ${JSON.stringify(extra)}`;
          expect(text.detail, label).not.toContain("Ann");
          expect(text.detail, label).not.toMatch(/by |automation|removed/);
          // The rest is told: the title, and what it was.
          expect(text.title, label).not.toBe("");
        }
      }
      expect(tab("en", admin).entryText(reset({ user_name: "Ann" })).detail).toBe("was 0.25 kW/°C");
      expect(tab("pl", admin).entryText(reset({ user_name: "Ania" })).detail).toBe("była 0,25 kW/°C");
    }
  });

  it("tells no one who is not told by a name of the wrong type: a number, a list, a switch, nothing", () => {
    for (const wrong of [7, null, true, ["Ann"], { name: "Ann" }, Number.NaN]) {
      const text = tab().entryText(reset({ user_name: wrong }));
      expect(`${text.title} ${text.detail}`, JSON.stringify(wrong)).not.toMatch(LEAKS);
      expect(text.detail, JSON.stringify(wrong)).not.toContain("Ann");
      expect(text.detail, JSON.stringify(wrong)).toContain("by an automation");
    }
  });

  it("trims a name, and reads one of blanks as a user since removed", () => {
    expect(tab().entryText(reset({ user_name: "  Ann  " })).detail).toContain("by Ann");
    expect(tab().entryText(reset({ user_name: "   " })).detail).toContain("by a user since removed");
  });

  it("keeps the name a person gave as it is: no markup is made of it", () => {
    const name = "<b>Ann</b> {value}";
    const text = tab().entryText(reset({ user_name: name }));
    expect(text.detail).toContain(name);
  });
});

describe("a reset that holds little or odd (W34)", () => {
  it("says it had no value where the value is missing, no number or not finite", () => {
    for (const value of [undefined, null, "0.25", Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, true, [], {}]) {
      const text = tab().entryText(reset({ value, user_name: "Ann" }));
      expect(text.detail, JSON.stringify(value)).toBe("had no value · by Ann");
      expect(`${text.title} ${text.detail}`).not.toMatch(LEAKS);
    }
    expect(tab("pl").entryText(reset({ value: null })).detail).toContain("bez wartości");
  });

  it("takes a value of zero or below for a value: it is a figure", () => {
    expect(tab().entryText(reset({ value: 0, user_name: "Ann" })).detail).toBe("was 0 kW/°C · by Ann");
    expect(tab().entryText(reset({ subject: "heating_threshold", value: -2, user_name: "Ann" })).detail).toBe("was -2 °C · by Ann");
  });

  it("calls a value it does not know a measured building value, with no raw key", () => {
    for (const subject of [undefined, null, "", "flow", 7, ["loss_coefficient"], "loss_coefficient "]) {
      const text = tab().entryText(reset({ subject }));
      expect(text.title, JSON.stringify(subject)).toBe("A measured building value: measured value reset");
      expect(`${text.title} ${text.detail}`, JSON.stringify(subject)).not.toMatch(LEAKS);
    }
    expect(tab("pl").entryText(restored({ subject: undefined })).title).toBe("Zmierzona wartość budynku: reset cofnięty");
  });

  it("tells every combination without a leak, a crash or a half sentence", () => {
    const subjects = [undefined, "loss_coefficient", "heating_threshold", "odd"];
    const values = [undefined, 0.25, Number.NaN];
    const names = [undefined, "", "Ann"];
    for (const language of ["en", "pl"]) {
      for (const admin of [true, false]) {
        for (const subject of subjects) {
          for (const value of values) {
            for (const user_name of names) {
              for (const make of [reset, restored]) {
                const text = tab(language, admin).entryText(make({ subject, value, user_name }));
                const said = `${text.title} | ${text.detail}`;
                expect(said).not.toMatch(LEAKS);
                expect(text.title.trim()).not.toBe("");
                expect(text.detail).not.toMatch(/^ ·|· $|· ·/);
              }
            }
          }
        }
      }
    }
  });

  it("draws the list and the lanes with both kinds, well formed or not, without failing", () => {
    const journal = tab();
    journal.answer = {
      entries: [
        reset({ user_name: "Ann" }),
        restored({ user_name: "" }),
        reset({ subject: 7, value: "x", user_name: 5 }),
        restored({ subject: undefined, user_name: undefined }),
      ],
      days: 14,
      max: 2000,
    };
    expect(() => journal.render()).not.toThrow();
  });

  it("words each new key in both languages, with the same places to fill in", () => {
    const keys = [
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
    for (const key of keys) {
      expect(localize("en", key), key).not.toBe(key);
      expect(localize("pl", key), key).not.toBe(key);
      expect(holes(localize("pl", key)), key).toEqual(holes(localize("en", key)));
      expect(localize("pl", key), key).not.toBe(localize("en", key));
    }
  });
});
