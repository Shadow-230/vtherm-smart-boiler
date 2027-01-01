// W9 (docs/en/development/plans/plan-w61-enough-flow.md, R37, R41): the Journal tab tells when a
// room's valve began to be held open for the boiler's pump (`valve_hold`) and when that ended
// (`valve_hold_end`) with why (`cause`), the room first (`subject`, its thermostat), in the group of
// control: the plugin's own act. Every cause that ends a hold has words in both languages (that the
// list is whole: tests/test_frontend.py, from the plugin's own causes); one the page does not know
// is not shown. Written from the plan and the contract, not from the code.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import pageEn from "../../custom_components/vtherm_smart_boiler/frontend/translations/en.json";
import { groupOf, shownEntries, type JournalEntry } from "./journal";
import { localize } from "./localize";
import type { HomeAssistant, Installation } from "./types";

type JournalUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  optionTexts: ((key: string) => string) | null;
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

const AT = Date.UTC(2026, 11, 8, 14, 40) / 1000;
const ROOM = "climate.a";

function tab(language = "en", { names = { [ROOM]: "Room A" } as unknown, friendly }: { names?: unknown; friendly?: unknown } = {}) {
  const journal = new Journal();
  journal.hass = {
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states: friendly === undefined ? {} : { [ROOM]: { entity_id: ROOM, state: "heat", attributes: { friendly_name: friendly } } },
  } as unknown as HomeAssistant;
  journal.installation = { entities: {}, room_names: names } as unknown as Installation;
  return journal;
}

type Extra = Record<string, unknown>;
const start = (extra: Extra = {}) => ({ at: AT, kind: "valve_hold", subject: ROOM, ...extra }) as unknown as JournalEntry;
const end = (extra: Extra = {}) =>
  ({ at: AT, kind: "valve_hold_end", subject: ROOM, cause: "pump_stopped", ...extra }) as unknown as JournalEntry;

const PREFIX = "valve_hold_end_";
const CAUSES = Object.keys(pageEn.journal).filter((key) => key.startsWith(PREFIX)).map((key) => key.slice(PREFIX.length));
/** A raw key, a code or a value that is none. */
const NEVER = /undefined|null|NaN|\[object|\bjournal\.[a-z_]+|\bvalve_hold(_end)?\b|\{\w+\}|\bgremlins\b/;

describe("a valve held open for the boiler's pump, in the journal (R41)", () => {
  it("is filed with control, both its start and its end, and both are shown", () => {
    expect(groupOf(start())).toBe("control");
    expect(groupOf(end())).toBe("control");
    const entries = [start(), end({ at: AT + 600 })];
    const during = (group: "control" | "call") =>
      shownEntries(entries, (AT - 60) * 1000, (AT + 3600) * 1000, new Set([group])).map((e) => e.kind);
    expect(during("control")).toEqual(["valve_hold_end", "valve_hold"]); // the newest first
    expect(during("call")).toEqual([]);
  });

  it("tells the start with the room first, and no cause, whatever the entry holds", () => {
    expect(tab().entryText(start())).toEqual({ title: "Room A: Valve held open for the boiler's pump", detail: "" });
    expect(tab().entryText(start({ cause: "pump_stopped" })).detail).toBe("");
    expect(tab("pl").entryText(start()).title).toBe("Room A: Zawór trzymany otwarty dla pompy kotła");
  });

  it("tells the end with the room and why, in both languages", () => {
    expect(tab().entryText(end())).toEqual({
      title: "Room A: Valve no longer held open for the boiler's pump",
      detail: "The pump stopped.",
    });
    expect(tab("pl").entryText(end())).toEqual({
      title: "Room A: Zawór nie jest już trzymany otwarty dla pompy kotła",
      detail: "Pompa się zatrzymała.",
    });
  });

  it("has words of its own for every cause, in English and in Polish", () => {
    // The causes of R37 and of the table after R41, by the plugin's codes.
    for (const cause of ["pump_stopped", "time_up", "others_open", "room_off", "window", "stopped", "shed", "too_warm", "vt_opened", "unloaded"]) {
      expect(CAUSES).toContain(cause);
    }
    for (const language of ["en", "pl"]) {
      const said = CAUSES.map((cause) => tab(language).entryText(end({ cause })).detail);
      for (const [i, text] of said.entries()) {
        expect(text, `${language} ${CAUSES[i]}`).not.toBe("");
        expect(text, `${language} ${CAUSES[i]}`).not.toMatch(NEVER);
        expect(text, `${language} ${CAUSES[i]}`).not.toMatch(/_/);
      }
      expect(new Set(said).size, language).toBe(CAUSES.length);
    }
    for (const cause of CAUSES) {
      expect(tab("pl").entryText(end({ cause })).detail, cause).not.toBe(tab("en").entryText(end({ cause })).detail);
    }
  });

  it("does not show a cause it does not know, of the wrong type, or none: the end is told all the same", () => {
    for (const cause of ["gremlins", "nearly_shut", "Pump_Stopped", "pump_stopped ", "", undefined, null, 7, true, ["pump_stopped"], { cause: "pump_stopped" }]) {
      const entry = end({ cause });
      expect(() => tab().entryText(entry), String(cause)).not.toThrow();
      const { title, detail } = tab().entryText(entry);
      expect(title, String(cause)).toBe("Room A: Valve no longer held open for the boiler's pump");
      expect(detail, String(cause)).not.toMatch(NEVER);
      if (!Array.isArray(cause)) expect(detail, String(cause)).toBe("");
    }
  });

  it("names the room by the plugin's name, else its thermostat's, else its ID", () => {
    expect(tab("en", { friendly: "Thermostat A" }).entryText(start()).title).toMatch(/^Room A: /);
    for (const names of [null, {},{ [ROOM]: "  " }, { [ROOM]: 7 }, "x"]) {
      expect(tab("en", { names, friendly: "Thermostat A" }).entryText(start()).title, JSON.stringify(names)).toMatch(/^Thermostat A: /);
      expect(tab("en", { names }).entryText(start()).title, JSON.stringify(names)).toMatch(/^climate\.a: /);
      expect(tab("en", { names, friendly: 7 }).entryText(start()).title, JSON.stringify(names)).toMatch(/^climate\.a: /);
    }
  });

  it("tells the words alone where the entry names no room", () => {
    for (const subject of [undefined, null, "", "  ", 7, {}, [ROOM]]) {
      expect(() => tab().entryText(start({ subject })), String(subject)).not.toThrow();
      expect(tab().entryText(start({ subject })).title, String(subject)).toBe(localize("en", "journal.valve_hold"));
      expect(tab().entryText(end({ subject })).title, String(subject)).toBe(localize("en", "journal.valve_hold_end"));
    }
  });

  it("does not crash before the page has the installation or Home Assistant's states", () => {
    const bare = tab();
    bare.installation = undefined;
    bare.texts = null;
    expect(bare.entryText(end()).title).toMatch(/^climate\.a: /);
    bare.hass = undefined;
    expect(() => bare.entryText(end())).not.toThrow();
  });
});
