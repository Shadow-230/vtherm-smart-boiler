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

  it("never puts a count that may be 1 or 2 before a noun that must agree with it", () => {
    // "1 krótkich", "1 paleń", "1 dni", "1 burns" (the testing session's screenshot, 2026-12-12):
    // a noun changes with the number — in Polish for 1, for 2 to 4 and for 5 and more — and a
    // text has one form, so a count goes after its words, after a colon or in brackets. Allowed:
    // a number that is never 1 nor 2 to 4 — a constant (the days kept, the journal's days and
    // entries, the request's 5 minutes), a minimum (3 charges, the days a line needs), a limit of
    // the diagnosis's, the heating days a building value needs (3 and 21), the burns a band needs (20), or a
    // decimal (starts an hour).
    const nouns: Record<string, RegExp> = {
      pl: /\{\w+\} (dni|dniach|dniami|godzin|godziny|minut|minuty|minutach|sekund|paleń|pokoi|sygnałów|startów|wpisów|ładowań)\b/u,
      en: /\{\w+\} (days|hours|minutes|seconds|entries|alarms|starts|burns|rooms|charges|reasons|signals|heating burns|heat calls)\b/,
    };
    const allowed = new Set([
      "analyses.line", "analyses.no_line_too_few_days", "checks.why_few_starts", "checks.why_frequent_starts",
      "checks.lowest_water_counting_band", "checks.lowest_water_undecided_band", "checks.progress_days", "checks.progress_first_threshold", "checks.progress_first_value",
      "checks.progress_first_value_plain", "checks.why_heating_burns", "checks.why_monitored_days", "checks.why_some_starts", "hot_water.request_hint",
      "hot_water.request_state.asked", "hot_water.request_state.no_charge", "hot_water.request_state.unknown",
      "hot_water.seen_detail", "hot_water.seen_none", "journal.hint", "range.own_hint",
      "range.refused.window_outside", "range.refused.window_too_long",
    ]); // prettier-ignore
    for (const language of ["pl", "en"] as const) {
      const agreeing = keysOf(LANGUAGES[language]).filter(
        (key) => nouns[language].test(localize(language, key)) && !allowed.has(key),
      );
      expect(agreeing, language).toEqual([]);
    }
    expect(localize("pl", "burner.short", { count: "1", value: "10" })).toBe("krótkie (poniżej 10 min): 1");
    expect(localize("en", "burner.day_button", { day: "Mon", starts: "1", short: "0", mean: "20" })).toBe(
      "Mon: starts 1, short burns 0, mean burn 20 min. Show its burns.",
    );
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
