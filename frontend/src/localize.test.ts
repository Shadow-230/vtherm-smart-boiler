import { describe, expect, it } from "vitest";
import { LANGUAGES, keysOf, localize, textsFor } from "./localize";

describe("localize", () => {
  it("gives the text in Home Assistant's language", () => {
    expect(localize("pl", "panel.loading")).toBe("Wczytywanie…");
    expect(localize("en", "panel.loading")).toBe("Loading…");
  });

  it("takes the language without its region", () => {
    expect(localize("pl-PL", "panel.loading")).toBe("Wczytywanie…");
    expect(textsFor("PL")).toBe(LANGUAGES.pl);
  });

  it("falls back to English for a language it does not have", () => {
    expect(localize("de", "panel.loading")).toBe("Loading…");
    expect(localize(undefined, "panel.loading")).toBe("Loading…");
  });

  it("never puts a count before a Polish noun that must agree with it", () => {
    // "1 krótkich", "1 paleń", "1 dni" (the testing session's screenshot, 2026-12-12): Polish nouns
    // change with the number, and a text has one form; a count goes after a colon or in brackets.
    // Allowed: a count that is never 1 — the hot-water start's charges, at least 3.
    const allowed = new Set(["seen_none"]);
    const agreeing = keysOf(LANGUAGES.pl).filter((key) => {
      const text = localize("pl", key);
      return /\{(count|n|starts|short)\} \p{L}/u.test(text) && !allowed.has(key.split(".").pop() as string);
    });
    expect(agreeing).toEqual([]);
    expect(localize("pl", "burner.short", { count: "1", value: "10" })).toBe("krótkie (poniżej 10 min): 1");
  });

  it("names the page Smart Boiler in every language (the owner, 2026-12-08)", () => {
    for (const language of ["en", "pl", "de", undefined]) {
      expect(localize(language, "panel.title")).toBe("Smart Boiler");
      expect(localize(language, "dashboard.tab.title")).toBe("Smart Boiler");
      expect(localize(language, "dashboard.config.title")).toBe("Smart Boiler");
    }
  });

  it("shows the key itself for a text that does not exist", () => {
    expect(localize("pl", "panel.no_such_text")).toBe("panel.no_such_text");
    expect(localize("pl", "panel")).toBe("panel");
  });

  it("has the same keys in every language", () => {
    const source = keysOf(LANGUAGES.en).sort();
    for (const [code, texts] of Object.entries(LANGUAGES)) {
      expect(keysOf(texts).sort(), code).toEqual(source);
    }
  });

  it("has no empty text", () => {
    for (const [code, texts] of Object.entries(LANGUAGES)) {
      for (const key of keysOf(texts)) {
        expect(localize(code, key).trim(), `${code} ${key}`).not.toBe("");
      }
    }
  });
});

describe("localize with values", () => {
  it("puts the values in", () => {
    expect(localize("pl", "schematic.fixed_valve", { value: "35 °C" })).toBe("zawór termostatyczny 35 °C");
  });
  it("leaves a placeholder it has no value for", () => {
    expect(localize("en", "schematic.aria", { status: "idle" })).toBe(
      "Installation: idle. Circuits taking heat: {circuits}.",
    );
  });
});

describe("the alarms' own texts in the journal (the owner, 2026-12-06)", () => {
  it("says what each alarm watches, in plain words", () => {
    const texts: Record<string, [string, string]> = {
      about_rooms_keep_calling: [
        "A room called for hours and the boiler never rested.",
        "Pokój wołał godzinami, a kocioł ani razu nie odpoczął.",
      ],
      about_alarm_frequent_starts: [
        "The burner starts more often than its limit.",
        "Palnik startuje częściej, niż pozwala granica.",
      ],
      about_alarm_confirmation_missing: ["The boiler does not show the setpoint back.", "Kocioł nie odsyła nastawy."],
      about_alarm_outside_change: [
        "Another device or automation wrote to the boiler.",
        "Inne urządzenie lub automatyka zapisała coś do kotła.",
      ],
      about_alarm_hysteresis_drift: [
        "The boiler's on/off band drifts over time.",
        "Próg włączania i wyłączania kotła przesuwa się z czasem.",
      ],
      about_alarm_handed_back_in_frost: [
        "Control does not hold the boiler and a room is near freezing.",
        "Sterowanie nie trzyma kotła, a w pomieszczeniu grozi zamarznięcie.",
      ],
    };
    for (const [key, [english, polish]] of Object.entries(texts)) {
      expect(localize("en", `journal.${key}`), key).toBe(english);
      expect(localize("pl", `journal.${key}`), key).toBe(polish);
    }
  });
});
