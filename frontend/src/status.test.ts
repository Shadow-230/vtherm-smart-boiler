import { describe, expect, it } from "vitest";
import { localize } from "./localize";
import {
  alarmList,
  breakBand,
  breaksOther,
  buildingValue,
  daysReadBack,
  diagnosisBasis,
  diagnosisBreaks,
  diagnosisReasons,
  diagnosisSizing,
  entityText,
  lowestWaterWhy,
  reasonCause,
  reasonFigures,
  reasonSentence,
  signalList,
  windowDays,
  type ReasonFormat,
  type ReasonInfo,
} from "./status";
import type { HassEntity } from "./types";

const entity = (entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id,
  state,
  attributes,
  last_changed: "",
  last_updated: "",
});

describe("the plugin's own texts", () => {
  it("reads a key from the plugin's translations, else the fallback", () => {
    const texts: Record<string, string> = {
      "component.vtherm_smart_boiler.entity.sensor.verdict.state.fine": "Fine",
    };
    const localize = (key: string) => texts[key] ?? "";
    expect(entityText(localize, "sensor", "verdict", "state.fine", "fine")).toBe("Fine");
    expect(entityText(localize, "sensor", "verdict", "state.other", "other")).toBe("other");
    expect(entityText(null, "sensor", "verdict", "state.fine", "fine")).toBe("fine");
  });
});

describe("the boiler diagnosis's reasons", () => {
  it("puts problems first, then information, what is missing, the data and what is fine", () => {
    const diagnosis = entity("sensor.verdict", "worth_a_look", {
      reasons: [
        { code: "start_loss_low", kind: "fine", value: 0.004, limit: 0.01 },
        { code: "load_unknown", kind: "missing", value: null, limit: null, detail: "house_not_measured" },
        { code: "some_condensing", kind: "info", value: 0.7, limit: 0.5, upper: 0.9 },
        { code: "frequent_starts", kind: "problem", value: 4.2, limit: 3 },
        { code: "odd", kind: "something else" },
        "not a reason",
      ],
    });
    expect(diagnosisReasons(diagnosis)).toEqual([
      { code: "frequent_starts", kind: "problem", value: 4.2, limit: 3 },
      { code: "some_condensing", kind: "info", value: 0.7, limit: 0.5, upper: 0.9 },
      { code: "load_unknown", kind: "missing", value: null, limit: null, detail: "house_not_measured" },
      { code: "start_loss_low", kind: "fine", value: 0.004, limit: 0.01 },
    ]);
  });

  it("keeps the figures beside a reason, numbers only", () => {
    const diagnosis = entity("sensor.verdict", "worth_a_look", {
      reasons: [
        { code: "start_loss_high", kind: "problem", value: 0.012, limit: 0.01, short_share: 0.6, very_short_share: 0.2 },
        { code: "good_condensing", kind: "fine", value: 0.95, limit: 0.9, mean_return: 41.5, condensing_return: 55 },
        {
          code: "load_often_below_min_power",
          kind: "info",
          value: 0.35,
          limit: 0.3,
          min_to_design: "x",
          crossover: 4,
          min_power_kw: 3,
          mean_burn_min: 19.2,
          season_days: 29,
          window_days: "7",
        },
      ],
    });
    expect(diagnosisReasons(diagnosis)).toEqual([
      { code: "start_loss_high", kind: "problem", value: 0.012, limit: 0.01, short_share: 0.6, very_short_share: 0.2 },
      {
        code: "load_often_below_min_power",
        kind: "info",
        value: 0.35,
        limit: 0.3,
        crossover: 4,
        min_power_kw: 3,
        mean_burn_min: 19.2,
        season_days: 29,
      },
      { code: "good_condensing", kind: "fine", value: 0.95, limit: 0.9, mean_return: 41.5, condensing_return: 55 },
    ]);
  });

  it("says what it rests on: provisional, its days, the days under control, the hot-water guess", () => {
    const seen = {
      provisional: true,
      heating_days: 9,
      season_unseen: 0.45,
      season_reference: "average_climate",
      days_under_control: 3,
      burn_split_guessed: true,
    };
    expect(diagnosisBasis(entity("sensor.verdict", "fine", seen))).toEqual({
      provisional: true,
      heatingDays: 9,
      unseen: 0.45,
      reference: "average_climate",
      underControl: 3,
      splitGuessed: true,
      provisionalCause: null,
      startsMethod: null,
      daysReadBack: null,
    });
    expect(diagnosisBasis(entity("sensor.verdict", "fine", { provisional: false, heating_days: 25 }))).toEqual({
      provisional: false,
      heatingDays: 25,
      unseen: null,
      reference: null,
      underControl: null,
      splitGuessed: false,
      provisionalCause: null,
      startsMethod: null,
      daysReadBack: null,
    });
    expect(diagnosisBasis(entity("sensor.verdict", "fine", { burn_split_guessed: true }))?.splitGuessed).toBe(true);
    expect(diagnosisBasis(entity("sensor.verdict", "fine", { provisional: false }))).toBeNull();
    expect(diagnosisBasis(undefined)).toBeNull();
  });

  it("keeps the starts by trigger and their cause beside the starts (I16.4)", () => {
    const split = { call: 41, restart: 9, hot_water: 4, unknown: 2, short_calls: 30 };
    const diagnosis = entity("sensor.verdict", "worth_a_look", {
      reasons: [
        { code: "some_starts", kind: "info", value: 2.4, limit: 1.5, upper: 3, triggers: split, cause: "vt_setup" },
        { code: "few_starts", kind: "fine", value: 1, limit: 1.5, triggers: { call: "many" }, cause: 3 },
      ],
    });
    expect(diagnosisReasons(diagnosis)).toEqual([
      {
        code: "some_starts",
        kind: "info",
        value: 2.4,
        limit: 1.5,
        upper: 3,
        triggers: { ...split, interface_restart: 0, hold: 0, pause: 0 }, // an older plugin's split: none counted
        cause: "vt_setup",
      },
      { code: "few_starts", kind: "fine", value: 1, limit: 1.5 },
    ]);
  });

  it("keeps a restart of the boiler's interface among the triggers, and each figure's days (I22.12, I22.19)", () => {
    const split = { call: 41, restart: 9, hot_water: 4, interface_restart: 2, unknown: 2, short_calls: 30 };
    const diagnosis = entity("sensor.verdict", "fine", {
      reasons: [
        { code: "some_starts", kind: "info", value: 2.4, limit: 1.5, triggers: split, triggers_days: 8, window_days: 29 },
        { code: "good_condensing", kind: "fine", value: 0.95, limit: 0.9, mean_return: 41.2, mean_return_days: 12 },
        // Wrong: a count of another type or below 0 — the split dropped, or the interface's read as none.
        { code: "few_starts", kind: "fine", value: 1, limit: 1.5, triggers: { ...split, call: -1 } },
        { code: "frequent_starts", kind: "problem", value: 9, limit: 3, triggers: { ...split, interface_restart: "2" } },
      ],
    });
    const [frequent, some, good, few] = diagnosisReasons(diagnosis);
    expect(some).toMatchObject({ triggers: split, triggers_days: 8, window_days: 29 });
    expect(good).toMatchObject({ mean_return: 41.2, mean_return_days: 12 });
    expect(few.triggers).toBeUndefined();
    expect(frequent.triggers?.interface_restart).toBe(0);
  });

  it("says why it is provisional, how the starts are taken and the days read back (I22.10, I22.14)", () => {
    const attributes = {
      provisional: true,
      heating_days: 30,
      provisional_cause: "days_without_bands",
      starts_method: "plain",
      days_read_back: 6,
    };
    expect(diagnosisBasis(entity("sensor.verdict", "fine", attributes))).toMatchObject({
      provisionalCause: "days_without_bands",
      startsMethod: "plain",
      daysReadBack: 6,
    });
    for (const cause of ["season_not_seen", "too_few_days"]) {
      const basis = diagnosisBasis(entity("sensor.verdict", "fine", { ...attributes, provisional_cause: cause }));
      expect(basis?.provisionalCause).toBe(cause);
    }
    expect(diagnosisBasis(entity("sensor.verdict", "fine", { ...attributes, starts_method: "season" }))?.startsMethod).toBe(
      "season",
    );
    // Wrong or unknown: read as not said — the page then names no method and the general text.
    const wrong = { ...attributes, provisional_cause: "moon", starts_method: 1, days_read_back: -2 };
    expect(diagnosisBasis(entity("sensor.verdict", "fine", wrong))).toMatchObject({
      provisionalCause: null,
      startsMethod: null,
      daysReadBack: null,
    });
    expect(daysReadBack(entity("sensor.verdict", "fine", { days_read_back: 6 }))).toBe(6);
    expect(daysReadBack(entity("sensor.verdict", "fine", { days_read_back: 0 }))).toBeNull();
    expect(daysReadBack(entity("sensor.verdict", "fine", { days_read_back: "6" }))).toBeNull();
    expect(daysReadBack(entity("sensor.verdict", "fine", {}))).toBeNull();
    expect(daysReadBack(undefined)).toBeNull();
  });

  it("has none without the sensor or its reasons", () => {
    expect(diagnosisReasons(undefined)).toEqual([]);
    expect(diagnosisReasons(entity("sensor.verdict", "unknown"))).toEqual([]);
  });
});

/** The page's English and Polish texts, numbers as the page writes them, °C. */
const formatIn = (language: string): ReasonFormat => ({
  t: (key, values) => localize(language, key, values),
  number: (value, digits) =>
    new Intl.NumberFormat(language, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value),
  temperature: (value) => `${Math.round(value)} °C`,
});
const EN = formatIn("en");
const PL = formatIn("pl");
const SIZING = {
  minPower: 3,
  maxPower: 24,
  designLoad: 10.1,
  designOutdoor: -15,
  minToDesign: 0.3,
  largeFrom: 0.5,
  tooLarge: false,
};

describe("what each figure means (I15.3)", () => {
  const load: ReasonInfo = {
    code: "load_often_below_min_power",
    kind: "info",
    value: 0.54,
    limit: 0.3,
    min_to_design: 0.3,
    crossover: 4.2,
    min_power_kw: 3,
    mean_burn_min: 19.2,
    season_days: 29,
    window_days: 7,
  };

  it("says above which outdoor temperature the boiler heats in rounds, and why that is fine", () => {
    expect(reasonSentence(load, SIZING, EN)).toBe(
      "Above about 4 °C the house needs less than the boiler's smallest flame (3.0 kW), so the boiler heats " +
        "in rounds: 54 % of the heating time over the days kept (29). In the last days the boiler went out under a " +
        "call mostly above that temperature. Fine while the rounds are long: here about 19 min each on average " +
        "over the last days (7).",
    );
    expect(reasonSentence(load, SIZING, PL)).toContain("Powyżej około 4 °C dom potrzebuje mniej");
    expect(reasonSentence(load, SIZING, PL)).toContain("w zachowanych dniach (29)");
  });

  it("names the cause that leads the last days' breaks where it is not mild days (I20.2)", () => {
    const rooms = { ...load, code: "load_below_min_room_control" };
    expect(reasonSentence(rooms, SIZING, EN)).toContain(
      "over the days kept (29). But in the last days most breaks came from the rooms' control",
    );
    expect(reasonSentence(rooms, SIZING, EN)).not.toContain("mostly above that temperature");
    const water = { ...load, code: "load_below_min_warm_water", kind: "problem" as const };
    expect(reasonSentence(water, SIZING, EN)).toContain("the rooms at their setpoint");
    expect(reasonSentence(water, SIZING, EN)).toContain("the water is warmer than the rooms take");
    expect(reasonSentence(water, SIZING, PL)).toContain("woda jest cieplejsza, niż pomieszczenia odbierają");
    // The owner's decision of 2026-12-06: a room short while the boiler went out under a call is
    // the water too cold — never "warmer than the rooms take"; it points to the I20.6 sensor.
    const cold = { ...load, code: "load_below_min_cold_water", kind: "problem" as const };
    const coldText = reasonSentence(cold, SIZING, EN);
    expect(coldText).toContain("the water is too cold for the boiler to run without breaks");
    expect(coldText).toContain("Minimum flow temperature for mild weather");
    expect(coldText).not.toContain("warmer");
    const coldPl = reasonSentence(cold, SIZING, PL);
    expect(coldPl).toContain("woda jest za zimna");
    expect(coldPl).toContain("Minimalna temperatura zasilania na łagodne dni");
    expect(coldPl).not.toContain("cieplejsza");
    const unknown = { ...load, code: "load_below_min_cause_unknown" };
    expect(reasonSentence(unknown, SIZING, EN)).toContain("What ended the burns of the last days is not known");
    const bare: ReasonInfo = { code: "load_often_below_min_power", kind: "info", value: 0.4, limit: 0.3 };
    expect(reasonSentence(bare, null, EN)).toContain("over the days kept (—)");
  });

  it("says a boiler too large with its share of the design load, from the sizing", () => {
    const large = { ...load, code: "load_below_min_large_boiler", kind: "problem" as const, min_to_design: 0.6 };
    expect(reasonSentence(large, { ...SIZING, tooLarge: true }, EN)).toContain(
      "Its smallest output is 60 % of what the house needs at -15 °C: too large for mild days (from 50 %).",
    );
  });

  it("gives a few starts' limit as a band, not as a limit close by", () => {
    const few: ReasonInfo = { code: "few_starts", kind: "fine", value: 1.16, limit: 1.5 };
    expect(reasonSentence(few, null, EN)).toBe("1.2 starts an hour of heating: few up to 1.5.");
    const some: ReasonInfo = { code: "some_starts", kind: "info", value: 2, limit: 1.5, upper: 3 };
    expect(reasonSentence(some, null, EN)).toBe("2.0 starts an hour of heating: few up to 1.5, frequent above 3.0.");
  });

  it("judges short burns by the fuel their starts cost, with the burns under 10 and 3 minutes beside", () => {
    const loss: ReasonInfo = {
      code: "start_loss_low",
      kind: "fine",
      value: 0.0018,
      limit: 0.01,
      short_share: 0.26,
      very_short_share: 0.04,
    };
    expect(reasonSentence(loss, null, EN)).toBe(
      "About 0.2 % of the fuel goes on starting and stopping: little below 1.0 %. Short burns are judged by this loss.",
    );
    expect(reasonFigures(loss, EN)).toEqual(["burns under 10 min: 26 %", "under 3 min: 4 %"]);
  });

  it("splits the starts by trigger and names their likely cause, with what to look at (I16.4)", () => {
    const some: ReasonInfo = {
      code: "some_starts",
      kind: "info",
      value: 2.4,
      limit: 1.5,
      upper: 3,
      triggers: { call: 41, restart: 9, hot_water: 4, interface_restart: 0, hold: 0, unknown: 2, short_calls: 30 },
      cause: "vt_setup",
    };
    expect(reasonFigures(some, EN)).toEqual(["VT called 41 · lit again 9 · after hot water 4 · not told 2"]);
    expect(reasonCause(some, EN)).toBe(
      "Likely cause: VT's set-up: short calls from one or two rooms. Raise VT's device or power threshold, set " +
        "its activation delay, or lengthen the rooms' cycle — see the VT thresholds tile on the Overview tab.",
    );
    expect(reasonCause(some, PL)).toContain("kafelek „Progi VT” w zakładce Przegląd");
    const zero = { call: 0, restart: 0, hot_water: 0, interface_restart: 0, hold: 0, unknown: 0, short_calls: 0 };
    const none = { ...some, triggers: zero };
    expect(reasonFigures({ ...none, cause: undefined }, EN)).toEqual([]);
    expect(reasonCause({ ...none, cause: undefined }, EN)).toBe("");
    // I22.19: a start after a restart of the boiler's interface, apart from the burner's own.
    const interfaceOnly = { ...some, triggers: { ...zero, interface_restart: 1 } };
    expect(reasonFigures(interfaceOnly, EN)).toEqual([
      "VT called 0 · lit again 0 · after hot water 0 · after the boiler's interface restarted 1 · not told 0",
    ]);
    expect(reasonFigures(interfaceOnly, PL)[0]).toContain("po restarcie interfejsu kotła 1");
  });

  it("names each figure's span and how the starts are taken, with the last 24 h's (I22.10, I22.12)", () => {
    const frequent: ReasonInfo = {
      code: "frequent_starts",
      kind: "problem",
      value: 4.2,
      limit: 3,
      triggers: { call: 41, restart: 9, hot_water: 4, interface_restart: 0, hold: 0, unknown: 2, short_calls: 30 },
      triggers_days: 8,
    };
    const season = { window: 29, method: "season" as const, day: 2.1 };
    expect(reasonSentence(frequent, null, EN, season)).toBe(
      "4.2 starts an hour of heating (days: 29): frequent above 3.0. Each start costs a little fuel " +
        "and wears the boiler. Weighted to a whole heating season by the outdoor temperature.",
    );
    expect(reasonSentence(frequent, null, EN, { ...season, method: "plain" })).toContain(
      "(days: 29): frequent above 3.0. Each start costs a little fuel and wears the boiler. Not weighted to a season:",
    );
    // An older plugin names no method: none is said — never "weighted" as a given.
    const older = reasonSentence(frequent, null, EN, { ...season, method: null });
    expect(older).not.toMatch(/weighted/i);
    expect(reasonFigures(frequent, EN, season)).toEqual([
      "in the last 24 h: 2.1 an hour",
      "days: 8 — VT called 41 · lit again 9 · after hot water 4 · not told 2",
    ]);
    // The window not known: the sentence as before, without a span.
    expect(reasonSentence(frequent, null, EN, { window: null, method: null, day: null })).toBe(
      "4.2 starts an hour of heating: frequent above 3.0. Each start costs a little fuel and wears the boiler.",
    );
    const good: ReasonInfo = { code: "good_condensing", kind: "fine", value: 0.95, limit: 0.9, mean_return: 41.2, mean_return_days: 12 };
    expect(reasonSentence(good, null, EN, season)).toContain("for 95 % of the burn time (days: 29): good from");
    expect(reasonSentence(good, null, EN, season)).not.toMatch(/weighted/i); // the method is the starts' only
    expect(reasonFigures(good, EN, season)).toEqual(["mean return 41 °C (days: 12)"]);
    const loss: ReasonInfo = { code: "start_loss_low", kind: "fine", value: 0.0018, limit: 0.01 };
    expect(reasonSentence(loss, null, PL, season)).toContain("(dni: 29)");
    // A reason not over the window names none, and has no 24 h figure.
    const days: ReasonInfo = { code: "monitored_days", kind: "data", value: 5, limit: 7 };
    expect(reasonSentence(days, null, EN, season)).not.toContain("29");
    expect(reasonFigures(days, EN, season)).toEqual([]);
  });

  it("takes the diagnosis's window from the reason, else from another reason over it", () => {
    const starts: ReasonInfo = { code: "few_starts", kind: "fine", value: 1, limit: 1.5 };
    const load: ReasonInfo = { code: "load_rarely_below_min_power", kind: "fine", value: 0.05, limit: 0.1, window_days: 29 };
    expect(windowDays(starts, [starts, load])).toBe(29);
    expect(windowDays({ ...starts, window_days: 30 }, [starts, load])).toBe(30);
    expect(windowDays(starts, [starts])).toBeNull();
  });

  it("says below which return the boiler condenses, and the mean return beside", () => {
    const good: ReasonInfo = {
      code: "good_condensing",
      kind: "fine",
      value: 0.998,
      limit: 0.9,
      mean_return: 45.4,
      condensing_return: 55,
    };
    expect(reasonSentence(good, null, EN)).toBe(
      "The water came back below 55 °C, cool enough for the boiler to condense, for 100 % of the burn time: " +
        "good from 90 % for this fuel.",
    );
    expect(reasonFigures(good, EN)).toEqual(["mean return 45 °C"]);
  });

  it("counts the checks made, and a figure the sensor does not give reads as a dash", () => {
    const checks: ReasonInfo = { code: "checks_made", kind: "data", value: 2, limit: 3 };
    expect(reasonSentence(checks, null, EN)).toBe(
      "Only 2 of the checks below could be made; 3 are needed to call the boiler fine.",
    );
    const bare: ReasonInfo = { code: "load_rarely_below_min_power", kind: "fine", value: 0.05, limit: 0.1 };
    expect(reasonSentence(bare, null, EN)).toContain("Above about — the house needs less");
  });

  it("has a text for every reason the plugin gives, in every language, without a source code", () => {
    const codes = [
      "monitored_days",
      "heating_burns",
      "no_burner_signal",
      "checks_made",
      "frequent_starts",
      "some_starts",
      "few_starts",
      "start_loss_high",
      "start_loss_low",
      "low_condensing",
      "some_condensing",
      "good_condensing",
      "condensing_unknown",
      "load_often_below_min_power",
      "load_below_min_fast_cycles",
      "load_below_min_large_boiler",
      "load_below_min_room_control",
      "load_below_min_warm_water",
      "load_below_min_cold_water",
      // W32, step 1b: the same two of the main curve's water, where the house has more than one.
      "load_below_min_warm_water_main_curve",
      "load_below_min_cold_water_main_curve",
      "load_below_min_cause_unknown",
      "load_sometimes_below_min_power",
      "load_rarely_below_min_power",
      "load_unknown",
    ];
    for (const format of [EN, PL]) {
      for (const code of codes) {
        const text = reasonSentence({ code, kind: "info", value: 0.5, limit: 0.3 }, SIZING, format);
        expect(text, code).not.toContain("checks.");
        expect(text, code).not.toMatch(/HEM-VAL|GASTEC|Butcher|Bennett|\{\w+\}/);
        expect(text.toLowerCase(), code).not.toMatch(/enabl|włącz sterowani|verdict|werdykt/);
      }
    }
  });
});

describe("the breaks by outdoor band (I20.2)", () => {
  const band = (low: number | null, counts: Record<string, unknown> = {}) => ({
    low,
    high: low == null ? null : low + 5,
    burn_h: 0,
    rest: 0,
    cycling_rooms_short: 0,
    cycling_at_setpoint: 0,
    short_gap: 0,
    hot_water: 0,
    restart: 0,
    unknown: 0,
    crossover: false,
    ...counts,
  });

  it("reads each band with its hours and counts, the crossover's marked, the others summed", () => {
    const diagnosis = entity("sensor.verdict", "fine", {
      breaks: {
        span_h: 192,
        crossover: 4.2,
        lead: "rooms",
        bands: [
          band(-10, { burn_h: 140, rest: 27, hot_water: 2 }),
          band(0, { crossover: true }),
          band(null, { cycling_rooms_short: 1, cycling_at_setpoint: 2, unknown: 3, restart: 1 }),
          { low: 5, burn_h: "x" },
          { low: 10, high: 15, burn_h: 1, rest: 0, cycling: 4, short_gap: 0, hot_water: 0, restart: 0, unknown: 0 },
        ],
      },
    });
    const table = diagnosisBreaks(diagnosis);
    expect(table).not.toBeNull();
    expect(table?.days).toBe(8);
    expect(table?.crossover).toBe(4.2);
    expect(table?.rows.map((row) => [row.low, row.burnHours, row.rest, row.hotWater, row.crossover])).toEqual([
      [-10, 140, 27, 2, false],
      [0, 0, 0, 0, true],
      [null, 0, 0, 0, false],
    ]);
    expect(table?.rows.map((row) => [row.cyclingRoomsShort, row.cyclingAtSetpoint])).toEqual([
      [0, 0],
      [0, 0],
      [1, 2],
    ]);
    expect([table?.unknown, table?.restart]).toEqual([3, 1]);
    const rows = table?.rows ?? [];
    expect(breakBand(rows[0], EN)).toBe("-10 °C to -5 °C");
    expect(breakBand(rows[0], PL)).toBe("od -10 °C do -5 °C");
    expect(breakBand(rows[2], EN)).toBe("not known");
  });

  it("counts a restart of the boiler's interface apart from Home Assistant's, and words the others (I22.19)", () => {
    const diagnosis = entity("sensor.verdict", "fine", {
      breaks: {
        span_h: 192,
        bands: [
          band(-5, { burn_h: 10, restart: 1, interface_restart: 2 }),
          band(0, { burn_h: 5, interface_restart: 1, unknown: 1 }),
          // Wrong: of another type, or below 0 — the interface's read as none; a band count below 0 drops the band.
          band(5, { burn_h: 2, interface_restart: "3" }),
          band(10, { burn_h: 2, rest: -1 }),
        ],
      },
    });
    const table = diagnosisBreaks(diagnosis);
    expect(table?.rows.map((row) => row.interfaceRestart)).toEqual([2, 1, 0]);
    expect([table?.restart, table?.interfaceRestart, table?.unknown]).toEqual([1, 3, 1]);
    expect(breaksOther(table!, EN)).toBe(
      "Not told: 1 · across a restart of Home Assistant: 1 · across a restart of the boiler's interface: 3",
    );
    expect(breaksOther(table!, PL)).toContain("przez restart interfejsu kotła: 3");
    // An older plugin's bands, without the interface's count: none counted.
    const older = diagnosisBreaks(entity("sensor.verdict", "fine", { breaks: { span_h: 24, bands: [band(0, { burn_h: 1 })] } }));
    expect(older?.interfaceRestart).toBe(0);
    expect(breaksOther(older!, EN)).toBe("");
    // A band of nothing but interface restarts still makes a table.
    const only = diagnosisBreaks(entity("sensor.verdict", "fine", { breaks: { bands: [band(0, { interface_restart: 1 })] } }));
    expect(only?.interfaceRestart).toBe(1);
    expect(only?.days).toBeNull();
  });

  it("has none without the sensor, its breaks, or a band with anything in it", () => {
    expect(diagnosisBreaks(undefined)).toBeNull();
    expect(diagnosisBreaks(entity("sensor.verdict", "fine", { breaks: null }))).toBeNull();
    const empty = entity("sensor.verdict", "fine", { breaks: { span_h: 1, bands: [band(0, { crossover: true })] } });
    expect(diagnosisBreaks(empty)).toBeNull();
    expect(diagnosisBreaks(entity("sensor.verdict", "fine", { breaks: { bands: "x" } }))).toBeNull();
  });

  it("words the table in English and Polish", () => {
    for (const format of [EN, PL]) {
      const keys = ["title", "band", "burning", "rest", "cycling_rooms_short", "cycling_at_setpoint"];
      for (const key of [...keys, "short_gap", "hot_water", "no_outdoor"]) {
        expect(format.t(`checks.breaks_${key}`), key).not.toContain("checks.");
      }
      const hint = format.t("checks.breaks_hint", { days: "8" });
      expect(hint).toContain("8");
      expect(hint).not.toMatch(/\{\w+\}/);
    }
  });
});

describe("the boiler against the house (I13.4)", () => {
  it("reads the outputs and the design load where known, and whether it is too large", () => {
    const diagnosis = entity("sensor.verdict", "fine", {
      sizing: {
        min_power_kw: 4,
        max_power_kw: 25,
        design_load_kw: 8.8,
        design_outdoor: -15,
        min_to_design: 0.45,
        large_from: 0.5,
        too_large: false,
      },
    });
    expect(diagnosisSizing(diagnosis)).toEqual({
      minPower: 4,
      maxPower: 25,
      designLoad: 8.8,
      designOutdoor: -15,
      minToDesign: 0.45,
      largeFrom: 0.5,
      tooLarge: false,
    });
    const partial = entity("sensor.verdict", "fine", { sizing: { min_power_kw: 4, max_power_kw: "x" } });
    expect(diagnosisSizing(partial)).toEqual({
      minPower: 4,
      maxPower: null,
      designLoad: null,
      designOutdoor: null,
      minToDesign: null,
      largeFrom: null,
      tooLarge: null,
    });
  });

  it("has none without any of them", () => {
    expect(diagnosisSizing(undefined)).toBeNull();
    expect(diagnosisSizing(entity("sensor.verdict", "unknown", { sizing: null }))).toBeNull();
    expect(diagnosisSizing(entity("sensor.verdict", "unknown", { sizing: { design_outdoor: -15 } }))).toBeNull();
  });
});

describe("the alarms", () => {
  const entities = {
    alarm_pressure_low: "binary_sensor.pressure_low",
    alarm_flue_gas_rising: "binary_sensor.flue_rising",
    alarm_write_failed: "binary_sensor.write_failed",
    alarm_handed_back_in_frost: "binary_sensor.in_frost",
    connection: "binary_sensor.signals",
    long_burn: "binary_sensor.long_burn",
    outdoor_sensor_problem: "binary_sensor.outdoor_problem",
    verdict: "sensor.verdict",
  };

  it("lists alarms, then warnings, then the unknown ones, then the clear ones", () => {
    const states = Object.fromEntries(
      [
        entity("binary_sensor.pressure_low", "on", { level: "alarm", limit: 0.8 }),
        entity("binary_sensor.flue_rising", "on", { level: "warning" }),
        entity("binary_sensor.write_failed", "off"),
        entity("binary_sensor.in_frost", "unknown"),
        entity("binary_sensor.signals", "on", { problems: [] }),
        entity("binary_sensor.long_burn", "on", { reason: "water_too_cool" }),
        entity("binary_sensor.outdoor_problem", "off", { status: "ok" }),
        entity("sensor.verdict", "worth_it"),
      ].map((e) => [e.entity_id, e]),
    );
    expect(alarmList(entities, states).map((a) => [a.key, a.severity, a.reason, a.limit])).toEqual([
      ["alarm_pressure_low", "alarm", null, 0.8],
      ["alarm_flue_gas_rising", "warning", null, null],
      ["long_burn", "warning", "water_too_cool", null],
      ["alarm_handed_back_in_frost", "unknown", null, null],
      ["alarm_write_failed", "clear", null, null],
      ["connection", "clear", null, null],
      ["outdoor_sensor_problem", "clear", "ok", null],
    ]);
  });

  it("reads the boiler link as an alarm while it is off", () => {
    const states = { "binary_sensor.signals": entity("binary_sensor.signals", "off", { problems: ["flame"] }) };
    expect(alarmList({ connection: "binary_sensor.signals" }, states)[0].severity).toBe("alarm");
  });

  it("says why one cannot be judged, and skips an entity not in the states", () => {
    const states = {
      "binary_sensor.pressure_low": entity("binary_sensor.pressure_low", "unknown", { reason: "unknown_input" }),
    };
    expect(alarmList(entities, states)).toEqual([
      {
        key: "alarm_pressure_low",
        entityId: "binary_sensor.pressure_low",
        severity: "unknown",
        reason: "unknown_input",
        limit: null,
        cause: null,
        shortfall: null,
      },
    ]);
  });

  it("tells an alarm that does not apply from a clear one, after the unknown ones (I31.10)", () => {
    // ISA-18.2's "suppressed by design": off because it cannot apply here, not because all is well.
    const shown = {
      alarm_hysteresis_drift: "binary_sensor.drift",
      alarm_low_flow: "binary_sensor.low_flow",
      alarm_circuit_too_hot: "binary_sensor.too_hot",
      alarm_pressure_falling: "binary_sensor.falling",
      alarm_pressure_low: "binary_sensor.low",
    };
    const states = Object.fromEntries(
      [
        entity("binary_sensor.drift", "off", { reason: "burns_follow_call", limit: 3 }),
        entity("binary_sensor.low_flow", "off", { reason: "no_fresh_zone" }),
        entity("binary_sensor.too_hot", "off", { reason: "circuit_not_measured" }),
        entity("binary_sensor.falling", "unknown", { reason: "unknown_input" }),
        entity("binary_sensor.low", "off", { reason: "held" }),
      ].map((e) => [e.entity_id, e]),
    );
    expect(alarmList(shown, states).map((a) => [a.key, a.severity])).toEqual([
      ["alarm_pressure_falling", "unknown"],
      ["alarm_circuit_too_hot", "not_applicable"],
      ["alarm_hysteresis_drift", "not_applicable"],
      ["alarm_low_flow", "clear"],
      ["alarm_pressure_low", "clear"],
    ]);
    // Negative: off with any other reason is clear; such a reason on an alarm that is on, or one
    // that is no text, is no "does not apply".
    const drift = (state: string, attributes: Record<string, unknown>) =>
      alarmList({ alarm_hysteresis_drift: "binary_sensor.drift" }, { "binary_sensor.drift": entity("binary_sensor.drift", state, attributes) })[0].severity;
    expect(drift("on", { reason: "burns_follow_call", level: "warning" })).toBe("warning");
    expect(drift("off", { reason: ["burns_follow_call"] })).toBe("clear");
  });

  it("says which window a trend lacks samples in, and how many (I31.10)", () => {
    const shown = { alarm_pressure_falling: "binary_sensor.falling" };
    const short = (attributes: Record<string, unknown>) =>
      alarmList(shown, { "binary_sensor.falling": entity("binary_sensor.falling", "unknown", attributes) })[0].shortfall;
    const recent = { reason: "unknown_input", samples: 7, samples_needed: 15, samples_window: "recent", samples_hours: 72 };
    expect(short(recent)).toEqual({ window: "recent", samples: 7, needed: 15, hours: 72 });
    const baseline = { samples: 0, samples_needed: 20, samples_window: "baseline" };
    expect(short(baseline)).toEqual({ window: "baseline", samples: 0, needed: 20, hours: null });
    // Negative: none said; a wrong window; a count that is no whole number or a text; needing
    // no more than it has; hours that are no number — each read as not said.
    expect(short({ reason: "unknown_input" })).toBeNull();
    expect(short({ ...recent, samples_window: "today" })).toBeNull();
    expect(short({ ...recent, samples: 7.5 })).toBeNull();
    expect(short({ ...recent, samples: "7" })).toBeNull();
    expect(short({ ...recent, samples: -1 })).toBeNull();
    expect(short({ ...recent, samples_needed: 7 })).toBeNull();
    expect(short({ ...recent, samples_hours: "72" })).toBeNull();
    expect(short({ ...recent, samples_hours: Number.NaN })).toBeNull();
  });

  it("leaves out an alarm whose feature is off now, never one only unknown (F39)", () => {
    // The testing session, 2026-12-12: "Low flow" read "Unknown" on the Status tab where no room
    // reports its valve opening — its entity unavailable as its feature is off (F37's case).
    const features = { alarm_low_flow: "low_flow", alarm_pressure_falling: "pressure_trend" };
    const shown = { ...entities, alarm_low_flow: "binary_sensor.low_flow", alarm_pressure_falling: "binary_sensor.falling", features: "sensor.features" };
    const states = Object.fromEntries(
      [
        entity("binary_sensor.low_flow", "unavailable"),
        entity("binary_sensor.falling", "unavailable"),
        entity("sensor.features", "5", { low_flow: "inactive", pressure_trend: "available" }),
      ].map((e) => [e.entity_id, e]),
    );
    const keys = (found: ReturnType<typeof alarmList>) => found.map((a) => [a.key, a.severity]);
    // The falling pressure is unknown for a while (its feature works): it stays.
    expect(keys(alarmList(shown, states, features))).toEqual([["alarm_pressure_falling", "unknown"]]);
    // Without the plugin's map (an older plugin) or the features sensor, as before: unknown.
    expect(keys(alarmList(shown, states))).toEqual([
      ["alarm_low_flow", "unknown"],
      ["alarm_pressure_falling", "unknown"],
    ]);
    const { features: _gone, ...withoutSensor } = shown;
    expect(keys(alarmList(withoutSensor, states, features))).toHaveLength(2);
    // Its feature back, its entity known: listed as it reads.
    const back = { ...states, "binary_sensor.low_flow": entity("binary_sensor.low_flow", "off") };
    expect(keys(alarmList(shown, back, features))).toContainEqual(["alarm_low_flow", "clear"]);
  });

  it("carries frequent starts' likely cause while they are raised (I16.4)", () => {
    const states = {
      "binary_sensor.frequent_starts": entity("binary_sensor.frequent_starts", "on", {
        level: "warning",
        limit: 3,
        window_h: 3,
        cause: "vt_setup",
      }),
    };
    const [found] = alarmList({ alarm_frequent_starts: "binary_sensor.frequent_starts" }, states);
    expect([found.severity, found.cause]).toEqual(["warning", "vt_setup"]);
  });

  // W32, step 1b: "circuit's water too hot" names its circuits; a long burn says whose water it was.
  const tooHot = (attributes: Record<string, unknown>, state = "on") => {
    const states = {
      "binary_sensor.too_hot": entity("binary_sensor.too_hot", state, { level: "warning", ...attributes }),
    };
    return alarmList({ alarm_circuit_too_hot: "binary_sensor.too_hot" }, states)[0];
  };

  it("names the circuits that are too hot, in the order given", () => {
    expect(tooHot({ circuits: ["Floor", "Bath"] }).circuits).toEqual(["Floor", "Bath"]);
    expect(tooHot({ circuits: ["Floor"] }).circuits).toEqual(["Floor"]);
  });

  it("names no circuits in a house with one (the plugin sends none)", () => {
    expect(tooHot({}).circuits).toBeUndefined();
    expect(tooHot({ circuits: [] }).circuits).toBeUndefined();
  });

  it("leaves out a circuit name that is not text, and a list that is no list", () => {
    expect(tooHot({ circuits: ["Floor", 7, null, { name: "x" }, ["y"], "Bath"] }).circuits).toEqual([
      "Floor",
      "Bath",
    ]);
    for (const wrong of ["Floor", 7, null, { Floor: true }, true, [1, 2], [null]]) {
      expect(tooHot({ circuits: wrong }).circuits, JSON.stringify(wrong)).toBeUndefined();
    }
  });

  it("keeps the circuits through a clear alarm for the page to hide, and breaks nothing", () => {
    const clear = tooHot({ circuits: ["Floor"] }, "off");
    expect(clear.severity).toBe("clear");
    const unknown = tooHot({ circuits: ["Floor"] }, "unknown");
    expect(unknown.severity).toBe("unknown");
  });

  it("carries whose water a long burn was of, as text only", () => {
    const burn = (attributes: Record<string, unknown>) =>
      alarmList(
        { long_burn: "binary_sensor.long_burn" },
        { "binary_sensor.long_burn": entity("binary_sensor.long_burn", "on", attributes) },
      )[0];
    expect(burn({ reason: "water_too_cool", water_of: "main_curve" }).waterOf).toBe("main_curve");
    expect(burn({ reason: "water_too_cool", water_of: "Floor" }).waterOf).toBe("Floor");
    expect(burn({ reason: "water_too_cool" }).waterOf).toBeUndefined(); // a house with one water
    for (const wrong of [7, null, ["Floor"], { name: "Floor" }, true]) {
      expect(burn({ reason: "water_too_cool", water_of: wrong }).waterOf, JSON.stringify(wrong)).toBeUndefined();
    }
  });

  it("keeps every other alarm as it was where nothing is named", () => {
    const plain = tooHot({ limit: 5 });
    expect(plain).not.toHaveProperty("circuits");
    expect(plain).not.toHaveProperty("waterOf");
    expect([plain.severity, plain.limit]).toEqual(["warning", 5]);
  });
});

describe("whose water the texts speak of (W32, step 1b)", () => {
  const texts: Record<string, string> = {
    "component.vtherm_smart_boiler.entity.binary_sensor.long_burn.state_attributes.water_of.state.main_curve":
      "The main curve",
  };
  const localizer = (key: string) => texts[key] ?? "";

  it("words the main curve from the plugin's translations, else gives the name as it is", () => {
    const water = (name: string) =>
      entityText(localizer, "binary_sensor", "long_burn", `state_attributes.water_of.state.${name}`, name);
    expect(water("main_curve")).toBe("The main curve");
    expect(water("Floor")).toBe("Floor"); // a circuit's name is the user's: never translated
    expect(water("")).toBe("");
    expect(
      entityText(null, "binary_sensor", "long_burn", "state_attributes.water_of.state.main_curve", "main_curve"),
    ).toBe("main_curve");
  });

  it("says the main curve's water in the reasons of the breaks, in English and Polish", () => {
    const warm = { code: "load_below_min_warm_water_main_curve", kind: "problem" as const, value: 0.4, limit: 0.3 };
    const cold = { code: "load_below_min_cold_water_main_curve", kind: "problem" as const, value: 0.4, limit: 0.3 };
    const warmEn = reasonSentence(warm, SIZING, EN);
    expect(warmEn).toContain("main curve's water");
    expect(warmEn).toContain("warmer than its rooms take");
    expect(warmEn).not.toContain("the heating curve may be set too high");
    const coldEn = reasonSentence(cold, SIZING, EN);
    expect(coldEn).toContain("main curve's water");
    expect(coldEn).toContain("too cold");
    expect(coldEn).toContain("Minimum flow temperature for mild weather");
    expect(coldEn).not.toContain("warmer");
    expect(reasonSentence(warm, SIZING, PL)).toContain("krzywej głównej");
    expect(reasonSentence(warm, SIZING, PL)).toContain("cieplejsza");
    expect(reasonSentence(cold, SIZING, PL)).toContain("krzywej głównej");
    expect(reasonSentence(cold, SIZING, PL)).toContain("za zimna");
    expect(reasonSentence(cold, SIZING, PL)).not.toContain("cieplejsza");
  });

  it("keeps the older reasons' texts word for word (a house with one water)", () => {
    const water = { code: "load_below_min_warm_water", kind: "problem" as const, value: 0.4, limit: 0.3 };
    expect(reasonSentence(water, SIZING, EN)).not.toContain("main curve");
    expect(reasonSentence(water, SIZING, EN)).toContain("the water is warmer than the rooms take");
    expect(reasonSentence(water, SIZING, PL)).not.toContain("głównej");
  });

  it("names the likely cause of the starts by whose water it is", () => {
    const some = (cause: string): ReasonInfo => ({ code: "some_starts", kind: "info", value: 2.4, limit: 1.5, cause });
    const main = reasonCause(some("water_main_curve"), EN);
    expect(main).toContain("main curve");
    expect(main).toContain("may be set too high");
    const other = reasonCause(some("water_other"), EN);
    expect(other).toContain("not known to be");
    expect(other).toContain("circuits with water of their own");
    expect(other).not.toContain("main curve may be set too high");
    expect(reasonCause(some("water_main_curve"), PL)).toContain("krzywej głównej");
    expect(reasonCause(some("water_other"), PL)).not.toContain("{");
    // The older cause is word for word as it was.
    const plain = reasonCause(some("water"), EN);
    expect(plain).toBe(
      "Likely cause: The water warmer than the rooms take. The burner stops on its own water temperature: the heating curve may be set too high.",
    );
  });

  it("has no text left open for a cause it is given, in either language", () => {
    for (const format of [EN, PL]) {
      for (const cause of ["water", "water_main_curve", "water_other"]) {
        const text = reasonCause({ code: "some_starts", kind: "info", value: 1, limit: 1, cause }, format);
        expect(text, cause).not.toMatch(/\{\w+\}|why\.|checks\./);
        expect(text.length, cause).toBeGreaterThan(20);
      }
    }
  });

  it("says nothing of a cause that is not there", () => {
    expect(reasonCause({ code: "some_starts", kind: "info", value: 1, limit: 1 }, EN)).toBe("");
    expect(reasonCause({ code: "some_starts", kind: "info", value: 1, limit: 1, cause: "" }, EN)).toBe("");
  });
});

describe("the signals' health", () => {
  it("puts the problems first and the signals not mapped last", () => {
    const sensor = entity("sensor.signal_problems", "1", {
      signals: { flame: "ok", flow: "stale", pressure: "not_mapped", return: "unavailable", outdoor: "ok", odd: "?" },
    });
    expect(signalList(sensor)).toEqual([
      { signal: "return", status: "unavailable" },
      { signal: "flow", status: "stale" },
      { signal: "flame", status: "ok" },
      { signal: "outdoor", status: "ok" },
      { signal: "pressure", status: "not_mapped" },
    ]);
    expect(signalList(undefined)).toEqual([]);
    expect(signalList(entity("sensor.signal_problems", "0", { signals: ["flame"] }))).toEqual([]);
  });
});

describe("a building value", () => {
  it("reads the value in use with its source and the measured one beside it", () => {
    const sensor = entity("sensor.loss", "0.182", {
      unit_of_measurement: "kW/K",
      source: "entered",
      confidence: 1,
      entered: 0.182,
      measured: 0.214,
      measured_confidence: 0.71,
      measured_range: [0.171, 0.257],
      mismatch: true,
    });
    expect(buildingValue(sensor)).toEqual({
      value: 0.182,
      unit: "kW/K",
      source: "entered",
      confidence: 1,
      entered: 0.182,
      measured: 0.214,
      measuredConfidence: 0.71,
      measuredRange: [0.171, 0.257],
      mismatch: true,
      // W34: a plugin that says nothing of waiting, of an early value or of a reset gives none.
      early: false,
      progress: null,
      reset: null,
    });
  });

  it("keeps unknowns unknown", () => {
    expect(buildingValue(entity("sensor.threshold", "unknown"))).toEqual({
      value: null,
      unit: "",
      source: null,
      confidence: null,
      entered: null,
      measured: null,
      measuredConfidence: null,
      measuredRange: null,
      mismatch: false,
      early: false,
      progress: null,
      reset: null,
    });
    expect(buildingValue(undefined)).toBeNull();
  });
});

describe("the minimum flow temperature for mild weather (I20.6)", () => {
  const sensor = (state: unknown) =>
    entity("sensor.minimum_flow", "unknown", state === undefined ? {} : { state });

  it("says why it proposes nothing now, for each state", () => {
    // W53: a boiler that stops early at every water seen often enough has its own reason.
    for (const state of ["no_data", "inactive", "good_enough", "not_applicable", "short_everywhere"]) {
      expect(lowestWaterWhy(sensor(state))).toBe(`checks.lowest_water_why.${state}`);
    }
  });

  it("gives no reason while it proposes a value, or its state is not known", () => {
    expect(lowestWaterWhy(sensor("suggestion"))).toBeNull();
    expect(lowestWaterWhy(sensor("odd"))).toBeNull();
    expect(lowestWaterWhy(sensor(undefined))).toBeNull();
    expect(lowestWaterWhy(undefined)).toBeNull();
  });

  it("words each reason and what the value is, in English and Polish", () => {
    expect(localize("en", "checks.lowest_water_why.no_data")).toBe(
      "Nothing proposed yet: too few complete heating burns counted to judge.",
    );
    expect(localize("en", "checks.lowest_water_why.inactive")).toBe("Nothing proposed: a signal it needs is missing.");
    expect(localize("en", "checks.lowest_water_why.good_enough")).toBe(
      "Nothing proposed: most heating burns last long enough, so the boiler does not keep stopping.",
    );
    expect(localize("en", "checks.lowest_water_why.not_applicable")).toBe(
      "Nothing proposed now: nothing heats, or no higher value fits under the water's maximum.",
    );
    expect(localize("pl", "checks.lowest_water_why.no_data")).toBe(
      "Na razie bez propozycji: policzono za mało pełnych cykli grzania, by ocenić.",
    );
    expect(localize("pl", "checks.lowest_water_why.inactive")).toBe("Bez propozycji: brakuje potrzebnego sygnału.");
    expect(localize("pl", "checks.lowest_water_why.good_enough")).toBe(
      "Bez propozycji: większość cykli grzania trwa dość długo, więc kocioł nie wyłącza się raz za razem.",
    );
    expect(localize("pl", "checks.lowest_water_why.not_applicable")).toBe(
      "Teraz bez propozycji: nic nie grzeje albo wyższa wartość nie mieści się pod maksimum wody.",
    );
    expect(localize("en", "checks.lowest_water_why.short_everywhere")).toBe(
      "The boiler stops early at every water temperature seen often enough. See the breaks in the diagnosis.",
    );
    expect(localize("pl", "checks.lowest_water_why.short_everywhere")).toBe(
      "Kocioł wyłącza się za wcześnie przy każdej temperaturze wody widzianej dość często. Zobacz przerwy w diagnozie.",
    );
    expect(localize("en", "checks.lowest_water_hint")).toBe(
      "The flow temperature below which the radiators cannot take the boiler's minimum output, so on mild days the boiler must keep stopping and starting. A value to consider for the curve's lowest water temperature in the settings; the plugin never sets it.",
    );
    expect(localize("pl", "checks.lowest_water_hint")).toBe(
      "Temperatura zasilania, poniżej której grzejniki nie odbiorą minimalnej mocy kotła, więc w łagodne dni kocioł musi się raz za razem wyłączać i włączać. Wartość do rozważenia jako najniższa temperatura wody krzywej w ustawieniach; wtyczka nigdy jej sama nie ustawia.",
    );
  });
});
