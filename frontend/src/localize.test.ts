import { describe, expect, it } from "vitest";
import { LANGUAGES, keysOf, localize, pluralOf, textsFor } from "./localize";

/** The texts whose changing word has four plural forms (W63): the count a day or a week of the
 * burner's starts is written with, a form to each of `one`, `few`, `many` and `other`. */
const PLURAL_FAMILIES = ["analyses.starts_week", "analyses.starts_week_before", "analyses.day_starts"];
const PLURAL_FORMS = ["one", "few", "many", "other"] as const;
const FAMILY_KEYS = PLURAL_FAMILIES.flatMap((family) => PLURAL_FORMS.map((form) => `${family}_${form}`));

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
    // The burner's starts of a day or a week take a form of their own for each of the four plural
    // forms (W63), so their count may stand before the noun.
    const allowed = new Set([
      ...FAMILY_KEYS, "checks.why_few_starts", "checks.why_frequent_starts",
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

describe("pluralOf (W63)", () => {
  it.each([
    // English: one and other; a count shown with a decimal is no "one".
    ["en", 1, 0, "one"],
    ["en", 0, 0, "other"],
    ["en", 2, 0, "other"],
    ["en", 22, 0, "other"],
    ["en", 1, 1, "other"],
    ["en", 1.5, 1, "other"],
    // Polish: one, few, many and, for a fraction, other.
    ["pl", 1, 0, "one"],
    ["pl", 2, 0, "few"],
    ["pl", 4, 0, "few"],
    ["pl", 5, 0, "many"],
    ["pl", 12, 0, "many"],
    ["pl", 21, 0, "many"],
    ["pl", 22, 0, "few"],
    ["pl", 46, 0, "many"],
    ["pl", 0, 0, "many"],
    ["pl", 1, 1, "other"],
    ["pl", 3, 1, "other"],
    ["pl", 9.9, 1, "other"],
    // The form is that of the number as it is shown: 9.96 with no decimal reads 10.
    ["pl", 9.96, 0, "many"],
    ["en", 1.04, 0, "one"],
  ] as const)("gives %s %s with %s decimals: %s", (language, value, digits, expected) => {
    expect(pluralOf(value, language, digits)).toBe(expected);
  });

  it("gives other for a language it does not know", () => {
    expect(pluralOf(1, "xx-not-a-language-%%", 0)).toBe("other");
    expect(pluralOf(1, "", 0)).toBe("other");
  });

  it("gives other for a form of a language that the texts have no word for", () => {
    // Arabic has "zero" and "two" beside the four forms the texts have.
    expect(pluralOf(0, "ar", 0)).toBe("other");
    expect(pluralOf(2, "ar", 0)).toBe("other");
  });

  it("gives other for a number that is none", () => {
    for (const value of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      expect(pluralOf(value, "en", 0), String(value)).toBe("other");
      expect(pluralOf(value, "pl", 0), String(value)).toBe("other");
    }
  });
});

describe("the texts with a plural form (W63)", () => {
  it("have all four forms in both languages, each different in Polish", () => {
    for (const language of ["en", "pl"]) {
      for (const family of PLURAL_FAMILIES) {
        const keys = PLURAL_FORMS.map((form) => `${family}_${form}`);
        for (const key of keys) expect(keysOf(LANGUAGES[language]), `${language} ${key}`).toContain(key);
        const texts = keys.map((key) => localize(language, key, { count: "5", before: "4", date: "Mon" }));
        if (language === "pl") expect(new Set(texts).size, `${language} ${family}`).toBe(4);
        if (language === "en") expect(texts[0], family).not.toBe(texts[3]); // "1 start", "2 starts"
      }
    }
  });

  it("write the burner's starts of a week in the form the number asks for", () => {
    const week = (language: string, value: number, digits: number, text: string) =>
      localize(language, `analyses.starts_week_${pluralOf(value, language, digits)}`, { count: text });
    expect(week("en", 1, 1, "1.0")).toBe("Last 7 days: 1.0 starts a day on average.");
    expect(week("en", 22, 0, "22")).toBe("Last 7 days: 22 starts a day on average.");
    expect(week("pl", 22, 0, "22")).toBe("Ostatnie 7 dni: średnio 22 starty dziennie.");
    expect(week("pl", 46, 0, "46")).toBe("Ostatnie 7 dni: średnio 46 startów dziennie.");
    expect(week("pl", 1, 1, "1,0")).toBe("Ostatnie 7 dni: średnio 1,0 startu dziennie.");
    expect(week("pl", 1, 0, "1")).toBe("Ostatnie 7 dni: średnio 1 start dziennie.");
  });
});

describe("the Analyses tab's texts (W63)", () => {
  /** One text: its key in `analyses`, in English and in Polish. */
  type Row = [key: string, english: string, polish: string];

  const START_EN = ["start", "starts", "starts", "starts"]; // one, few, many, other
  const START_PL = ["start", "starty", "startów", "startu"];

  /** A text with four plural forms: its sentence in each language with the changing word put in. */
  function plural(key: string, english: (word: string) => string, polish: (word: string) => string): Row[] {
    return PLURAL_FORMS.map((form, k) => [`${key}_${form}`, english(START_EN[k]), polish(START_PL[k])] as Row);
  }

  const ROWS: Row[] = [
    ["sections.label", "Parts of the analyses", "Części analiz"],
    ["sections.burner", "Burner activity", "Praca palnika"],
    ["sections.energy", "Energy", "Energia"],
    ["sections.diagnostics", "Diagnostics", "Diagnostyka"],
    ["starts", "Burner starts", "Starty palnika"],
    [
      "starts_hint",
      "Starts for heating, without hot water. Point at a day, or pick it, to see its hours below.",
      "Starty na ogrzewanie, bez ciepłej wody. Wskaż dzień albo go wybierz, a niżej zobaczysz jego godziny.",
    ],
    ...plural(
      "starts_week",
      (word) => `Last 7 days: {count} ${word} a day on average.`,
      (word) => `Ostatnie 7 dni: średnio {count} ${word} dziennie.`,
    ),
    ...plural(
      "starts_week_before",
      (word) => `Last 7 days: {count} ${word} a day on average, {before} the week before.`,
      (word) => `Ostatnie 7 dni: średnio {count} ${word} dziennie, tydzień wcześniej {before}.`,
    ),
    [
      "starts_too_few_days",
      "Not enough whole days in the last 7 for an average: {days}, and {need} are needed.",
      "Za mało pełnych dni z ostatnich 7, by podać średnią: {days}, a potrzeba {need}.",
    ],
    [
      "starts_weather",
      "Outdoors {now} on average in these days, {before} the week before. The weather alone changes the number of starts.",
      "Na zewnątrz średnio {now}, tydzień wcześniej {before}. Sama pogoda zmienia liczbę startów.",
    ],
    ["starts_weather_only", "The weather alone changes the number of starts.", "Sama pogoda zmienia liczbę startów."],
    ["legend_recent", "Last 7 days", "Ostatnie 7 dni"],
    ["legend_earlier", "Earlier days", "Wcześniejsze dni"],
    ["legend_mean", "Average: {count}", "Średnia: {count}"],
    ["legend_part", "Part of the data missing", "Brak części danych"],
    ["legend_none", "No data", "Brak danych"],
    ["days_label", "Starts of each day", "Starty każdego dnia"],
    ...plural(
      "day_starts",
      (word) => `{date}: {count} ${word}`,
      (word) => `{date}: {count} ${word}`,
    ),
    ["day_outdoor", "outdoors {outdoor} on average", "na zewnątrz średnio {outdoor}"],
    ["day_part", "data for part of the day only", "dane tylko z części dnia"],
    ["day_none", "{date}: no data", "{date}: brak danych"],
    [
      "hours_mean",
      "Average starts by hour, last 4 weeks",
      "Średnia liczba startów w każdej godzinie, ostatnie 4 tygodnie",
    ],
    ["hours_day", "Starts by hour, {date}", "Starty według godzin, {date}"],
    ["hour", "{date} {hour}:00 — starts: {count}", "{date} {hour}:00 — starty: {count}"],
    [
      "hour_part",
      "{date} {hour}:00 — starts: {count}, data for part of the hour only",
      "{date} {hour}:00 — starty: {count}, dane tylko z części godziny",
    ],
    ["hour_none", "{date} {hour}:00 — no data", "{date} {hour}:00 — brak danych"],
    ["hour_mean", "{hour}:00 — starts on average: {count}", "{hour}:00 — starty, średnio: {count}"],
    [
      "hour_mean_none",
      "{hour}:00 — not enough days with data for an average",
      "{hour}:00 — za mało dni z danymi, by podać średnią",
    ],
    ["observing", "Without control", "Bez sterowania"],
    ["signature_summary", "Days: {count}. {result}", "Dni: {count}. {result}"],
    [
      "y_no_unit",
      "Up: heating gas per day, by the gas meter. Across: the day's mean outdoor temperature.",
      "W górę: gaz na grzanie na dzień, z licznika gazu. W poprzek: średnia temperatura zewnętrzna dnia.",
    ],
    [
      "slope_observing",
      "Without control: {gas} more gas a day for each degree colder.",
      "Bez sterowania: o {gas} więcej gazu na dzień na każdy stopień chłodniej.",
    ],
    [
      "slope_control",
      "Under control: {gas} more gas a day for each degree colder.",
      "Pod sterowaniem: o {gas} więcej gazu na dzień na każdy stopień chłodniej.",
    ],
    [
      "result_less",
      "Under control the house takes about {percent} % less gas than without it at similar outdoor temperatures.",
      "Pod sterowaniem dom zużywa około {percent} % mniej gazu niż bez niego przy podobnej temperaturze na zewnątrz.",
    ],
    [
      "result_more",
      "Under control the house takes about {percent} % more gas than without it at similar outdoor temperatures.",
      "Pod sterowaniem dom zużywa około {percent} % więcej gazu niż bez niego przy podobnej temperaturze na zewnątrz.",
    ],
    ["result_range_less", "Likely {from}–{to} % less.", "Prawdopodobnie o {from}–{to} % mniej."],
    ["result_range_more", "Likely {from}–{to} % more.", "Prawdopodobnie o {from}–{to} % więcej."],
    [
      "result_none",
      "So far no clear difference in gas with and without control.",
      "Na razie nie widać wyraźnej różnicy w zużyciu gazu ze sterowaniem i bez niego.",
    ],
    [
      "result_no_overlap",
      "No comparison yet: the days without control and under control had no outdoor temperature in common.",
      "Jeszcze bez porównania: dni bez sterowania i pod sterowaniem nie miały wspólnych temperatur zewnętrznych.",
    ],
    ["result_unknown", "No comparison yet.", "Jeszcze bez porównania."],
    [
      "result_too_few_days_both",
      "Not enough heating days to compare: without control {observing}, under control {control}, and each needs {need}. A day without control comes only while control is off or not set up.",
      "Za mało dni grzania, by porównać: bez sterowania {observing}, pod sterowaniem {control}, a po każdej stronie potrzeba {need}. Dzień bez sterowania przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione.",
    ],
    [
      "result_too_few_days_observing",
      "Not enough heating days without control to compare: {observing}, and {need} are needed. Such a day comes only while control is off or not set up.",
      "Za mało dni grzania bez sterowania, by porównać: {observing}, a potrzeba {need}. Taki dzień przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione.",
    ],
    [
      "result_too_few_days_control",
      "Not enough heating days under control to compare: {control}, and {need} are needed. Such a day comes only when the plugin controls the boiler for an hour or more.",
      "Za mało dni grzania pod sterowaniem, by porównać: {control}, a potrzeba {need}. Taki dzień przybywa tylko, gdy wtyczka steruje kotłem godzinę lub dłużej.",
    ],
    [
      "result_too_little_spread_observing",
      "The days without control are too alike to compare: their outdoor temperatures spread over {spread}, and {need} is needed.",
      "Dni bez sterowania są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o {spread}, a potrzeba {need}.",
    ],
    [
      "result_too_little_spread_control",
      "The days under control are too alike to compare: their outdoor temperatures spread over {spread}, and {need} is needed.",
      "Dni pod sterowaniem są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o {spread}, a potrzeba {need}.",
    ],
    [
      "result_not_heating_observing",
      "No comparison: on the colder days without control the boiler took no more gas than on the milder ones.",
      "Bez porównania: w chłodniejsze dni bez sterowania kocioł nie zużył więcej gazu niż w cieplejsze.",
    ],
    [
      "result_not_heating_control",
      "No comparison: on the colder days under control the boiler took no more gas than on the milder ones.",
      "Bez porównania: w chłodniejsze dni pod sterowaniem kocioł nie zużył więcej gazu niż w cieplejsze.",
    ],
    [
      "result_too_scattered_observing",
      "No comparison: the days without control differ too much in gas at similar outdoor temperatures.",
      "Bez porównania: dni bez sterowania za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej.",
    ],
    [
      "result_too_scattered_control",
      "No comparison: the days under control differ too much in gas at similar outdoor temperatures.",
      "Bez porównania: dni pod sterowaniem za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej.",
    ],
    [
      "left_out",
      "Days left out: {count}. Their gas was measured with another meter or other gas settings.",
      "Pominięte dni: {count}. Ich gaz zmierzono innym licznikiem albo przy innych ustawieniach gazu.",
    ],
    [
      "empty_no_flame",
      "The plugin does not see the burner. In the settings, under “Heating”, pick “Flame”.",
      "Wtyczka nie widzi palnika. W ustawieniach, w „Ogrzewanie”, wybierz „Płomień”.",
    ],
    [
      "empty_gas_off",
      "Gas use is not estimated. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power”, switch on “Gas use estimates”, then pick the “Gas meter”.",
      "Zużycie gazu nie jest szacowane. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc”, włącz „Szacowanie zużycia gazu”, a potem wybierz „Licznik gazu”.",
    ],
    [
      "empty_gas_none",
      "The gas has no source yet. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power” and pick the “Gas meter”.",
      "Gaz nie ma jeszcze źródła. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc” i wybierz „Licznik gazu”.",
    ],
    [
      "empty_gas_rates",
      "Without a meter: pick “Modulation” under “Heating”, then enter “Gas at minimum power” and “Gas at maximum power” under “Gas and power”.",
      "Bez licznika: wybierz „Modulacja” w „Ogrzewanie”, a potem podaj „Gaz przy mocy minimalnej” i „Gaz przy mocy maksymalnej” w „Gaz i moc”.",
    ],
    [
      "empty_gas_not_offered",
      "The plugin does not work out the fuel of an oil boiler, so there is nothing to compare here.",
      "Wtyczka nie wylicza paliwa kotła olejowego, więc nie ma tu czego porównać.",
    ],
    [
      "empty_no_outdoor",
      "The outdoor temperature is not known. In the settings, under “Heating”, pick the “Outdoor temperature sensor” or the “Weather entity”.",
      "Nie jest znana temperatura zewnętrzna. W ustawieniach, w „Ogrzewanie”, wybierz „Czujnik temperatury zewnętrznej” albo „Encja pogody”.",
    ],
  ];

  it("say what the plan says, in English and in Polish", () => {
    for (const [key, english, polish] of ROWS) {
      expect(localize("en", `analyses.${key}`), `en ${key}`).toBe(english);
      expect(localize("pl", `analyses.${key}`), `pl ${key}`).toBe(polish);
    }
  });

  it("have each of those texts in both languages' files, not only as a fallback", () => {
    for (const language of ["en", "pl"]) {
      const own = new Set(keysOf(LANGUAGES[language]));
      for (const [key] of ROWS) expect(own.has(`analyses.${key}`), `${language} ${key}`).toBe(true);
    }
  });

  it("have dropped the texts of the old drawing and the old lines", () => {
    const gone = [
      "line",
      "no_line_too_few_days",
      "no_line_too_little_spread",
      "no_line_not_heating",
      "no_line_too_scattered",
      "compare_less",
      "compare_more",
      "compare_none",
      "not_kept",
      "hour_not_kept",
      "mean",
    ];
    for (const key of gone) {
      for (const language of ["en", "pl"]) {
        expect(keysOf(LANGUAGES[language]), `${language} ${key}`).not.toContain(`analyses.${key}`);
      }
    }
  });
});
