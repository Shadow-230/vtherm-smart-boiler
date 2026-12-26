// W34 and W53 (docs/en/development/plans/plan-w34-measured-values.md, "Settled: what the page says
// (F)"): the page's reading of the measured building values while they do not count yet — how
// far the measuring has got, the early value, a reset that can be undone — and of the minimum
// flow temperature's evidence by water band. Each reading is checked as the plugin states it, and
// against attributes that are missing or of the wrong type, as an older plugin gives them: a
// figure that is no finite number is never shown, and nothing throws.
import { describe, expect, it } from "vitest";
import {
  buildingValue,
  hasSomethingToReset,
  lowestWaterLook,
  lowestWaterWhy,
  lowestWaterWords,
} from "./status";
import type { HassEntity } from "./types";

const entity = (state: string, attributes: Record<string, unknown> = {}): HassEntity => ({
  entity_id: "sensor.under_test",
  state,
  attributes,
  last_changed: "",
  last_updated: "",
});

/** What a plugin that counts the days gives while the loss waits for its days. */
const WAITING = {
  waits_for: "days",
  heating_days: 2,
  heating_days_needed: 21,
  outdoor_spread: 3,
  outdoor_spread_needed: 8,
};

/** Values that are no finite number, a text, a list or a switch: none of them may be shown. */
const NOT_A_NUMBER: unknown[] = [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, "5", "x", null, true, [], {}, [3]];

describe("a building value that does not count yet (W34)", () => {
  it("reads how far the measuring has got", () => {
    const value = buildingValue(entity("unknown", { unit_of_measurement: "kW/K", ...WAITING }));
    expect(value?.value).toBeNull();
    expect(value?.progress).toEqual({
      waitsFor: "days",
      days: 2,
      daysNeeded: 21,
      spread: 3,
      spreadNeeded: 8,
      accuracy: null,
      likelyRange: null,
      early: null,
    });
    expect(value?.early).toBe(false);
  });

  it("reads the early loss with its accuracy and range, and says it is early", () => {
    const value = buildingValue(
      entity("0.25", {
        source: "early",
        ...WAITING,
        heating_days: 5,
        outdoor_spread: 6,
        accuracy: 60,
        likely_range: [0.1, 0.4],
      }),
    );
    expect(value?.early).toBe(true);
    expect(value?.value).toBe(0.25);
    expect(value?.progress).toMatchObject({ days: 5, spread: 6, accuracy: 60, likelyRange: [0.1, 0.4] });
  });

  it("reads the threshold's own early temperature beside the one in use", () => {
    const value = buildingValue(
      entity("15", { source: "default", ...WAITING, heating_days: 6, early: 16, accuracy: 4, likely_range: [12, 20] }),
    );
    expect(value?.value).toBe(15);
    expect(value?.early).toBe(false); // the state is the one in use: it is no early value
    expect(value?.progress).toMatchObject({ early: 16, accuracy: 4, likelyRange: [12, 20] });
  });

  it("puts a range the wrong way round the right way, and takes no half of one", () => {
    expect(buildingValue(entity("0.2", { ...WAITING, likely_range: [0.4, 0.1] }))?.progress?.likelyRange).toEqual([0.1, 0.4]);
    expect(buildingValue(entity("0.2", { ...WAITING, likely_range: [0.1] }))?.progress?.likelyRange).toBeNull();
    expect(buildingValue(entity("0.2", { ...WAITING, likely_range: [0.1, 0.2, 0.3] }))?.progress?.likelyRange).toBeNull();
    expect(buildingValue(entity("0.2", { ...WAITING, likely_range: "0.1-0.4" }))?.progress?.likelyRange).toBeNull();
  });

  it("does not give a fit that does not count as measured", () => {
    // A two-value fit can lie far off; the plugin keeps it in its attributes, the page does not tell it.
    const value = buildingValue(
      entity("unknown", { ...WAITING, measured: 0.9, measured_confidence: 0.2, measured_range: [0.1, 1.7] }),
    );
    expect(value?.measured).toBeNull();
    expect(value?.measuredConfidence).toBeNull();
    expect(value?.measuredRange).toBeNull();
  });

  it("gives a fit that counts as measured, whatever else the sensor says", () => {
    // No `waits_for`: the value counts (an older plugin says nothing of waiting either).
    const value = buildingValue(
      entity("0.21", {
        source: "measured",
        measured: 0.21,
        measured_confidence: 0.8,
        measured_range: [0.18, 0.24],
        heating_days: 30,
        heating_days_needed: 21,
      }),
    );
    expect(value?.progress).toBeNull();
    expect(value?.measured).toBe(0.21);
    expect(value?.measuredRange).toEqual([0.18, 0.24]);
  });

  it("has no progress where the plugin names no waiting, with or without the days", () => {
    for (const attributes of [{}, { heating_days: 4 }, { waits_for: null }, { waits_for: 7 }, { waits_for: ["days"] }]) {
      expect(buildingValue(entity("0.2", attributes))?.progress, JSON.stringify(attributes)).toBeNull();
    }
  });

  it("reads a waiting it does not know as no known reason, and still gives the figures", () => {
    const value = buildingValue(entity("unknown", { ...WAITING, waits_for: "weather" }));
    expect(value?.progress?.waitsFor).toBeNull();
    expect(value?.progress?.days).toBe(2);
    for (const known of ["days", "spread", "accuracy"]) {
      expect(buildingValue(entity("unknown", { ...WAITING, waits_for: known }))?.progress?.waitsFor).toBe(known);
    }
  });

  it("takes no figure that is missing or no finite number, nor a count below zero", () => {
    for (const wrong of [...NOT_A_NUMBER, -1, -0.5]) {
      const progress = buildingValue(
        entity("unknown", {
          waits_for: "accuracy",
          heating_days: wrong,
          heating_days_needed: wrong,
          outdoor_spread: wrong,
          outdoor_spread_needed: wrong,
          accuracy: wrong,
        }),
      )?.progress;
      expect(progress, JSON.stringify(wrong)).toEqual({
        waitsFor: "accuracy",
        days: null,
        daysNeeded: null,
        spread: null,
        spreadNeeded: null,
        accuracy: null,
        likelyRange: null,
        early: null,
      });
    }
  });

  it("takes the threshold's early temperature only where it is a finite number", () => {
    for (const wrong of NOT_A_NUMBER) {
      expect(buildingValue(entity("15", { ...WAITING, early: wrong }))?.progress?.early, JSON.stringify(wrong)).toBeNull();
    }
  });

  it("takes a range only of two finite numbers", () => {
    for (const wrong of NOT_A_NUMBER) {
      expect(buildingValue(entity("0.2", { ...WAITING, likely_range: [wrong, 1] }))?.progress?.likelyRange).toBeNull();
      expect(buildingValue(entity("0.2", { ...WAITING, likely_range: [1, wrong] }))?.progress?.likelyRange).toBeNull();
    }
  });

  it("takes a negative early temperature, which is a temperature, and a zero count", () => {
    const progress = buildingValue(entity("15", { ...WAITING, heating_days: 0, early: -2 }))?.progress;
    expect(progress?.days).toBe(0);
    expect(progress?.early).toBe(-2);
  });

  it("takes a measured figure only where it is a finite number", () => {
    for (const wrong of NOT_A_NUMBER) {
      const value = buildingValue(
        entity("0.2", { measured: wrong, measured_confidence: wrong, measured_range: [wrong, wrong], confidence: wrong, entered: wrong }),
      );
      expect(value?.measured, JSON.stringify(wrong)).toBeNull();
      expect(value?.measuredConfidence).toBeNull();
      expect(value?.measuredRange).toBeNull();
      expect(value?.confidence).toBeNull();
      expect(value?.entered).toBeNull();
    }
  });
});

describe("a reset that can be undone (W34)", () => {
  const RESET = { reset_at: "2026-12-20T10:00:00+00:00", reset_days_before: 40, reset_days_since: 6 };

  it("reads when it was made and the days that would count again", () => {
    const value = buildingValue(entity("0.2", RESET));
    expect(value?.reset).toEqual({ at: Date.parse("2026-12-20T10:00:00+00:00"), daysBefore: 40, daysSince: 6 });
  });

  it("has none where the plugin gives no moment", () => {
    expect(buildingValue(entity("0.2", {}))?.reset).toBeNull();
    expect(buildingValue(entity("0.2", { reset_days_before: 40, reset_days_since: 6 }))?.reset).toBeNull();
  });

  it("has none for a moment that is no date: a text, a number, a switch, nothing", () => {
    for (const wrong of ["", "yesterday", "not a date", 1_766_000_000, 1_766_000_000_000, null, true, [], {}, Number.NaN]) {
      expect(buildingValue(entity("0.2", { ...RESET, reset_at: wrong }))?.reset, JSON.stringify(wrong)).toBeNull();
    }
  });

  it("tells no days for a count that is wrong, and keeps the moment", () => {
    for (const wrong of [...NOT_A_NUMBER, -3]) {
      const reset = buildingValue(entity("0.2", { ...RESET, reset_days_before: wrong, reset_days_since: wrong }))?.reset;
      expect(reset, JSON.stringify(wrong)).toEqual({ at: Date.parse(RESET.reset_at), daysBefore: null, daysSince: null });
    }
  });

  it("keeps no days that were not given, and gives no zero for them", () => {
    const reset = buildingValue(entity("0.2", { reset_at: RESET.reset_at }))?.reset;
    expect(reset?.daysBefore).toBeNull();
    expect(reset?.daysSince).toBeNull();
  });
});

describe("whether a value has something to reset (W34)", () => {
  const read = (state: string, attributes: Record<string, unknown>) => {
    const value = buildingValue(entity(state, attributes));
    if (!value) throw new Error("no value");
    return value;
  };

  it("has a fit that counts", () => {
    expect(hasSomethingToReset(read("0.2", { measured: 0.2 }))).toBe(true);
  });

  it("has an early value that is shown: the reset works while only that is there", () => {
    expect(hasSomethingToReset(read("0.25", { source: "early", ...WAITING, heating_days: 5 }))).toBe(true);
  });

  it("has heating days counted since the last reset", () => {
    expect(hasSomethingToReset(read("unknown", { ...WAITING, heating_days: 1 }))).toBe(true);
  });

  it("has the threshold's own early temperature", () => {
    expect(hasSomethingToReset(read("15", { ...WAITING, heating_days: 0, early: 16 }))).toBe(true);
  });

  it("has nothing where no day was counted, nothing is early and nothing is measured", () => {
    expect(hasSomethingToReset(read("unknown", { ...WAITING, heating_days: 0 }))).toBe(false);
    expect(hasSomethingToReset(read("unknown", {}))).toBe(false);
    expect(hasSomethingToReset(read("unknown", { ...WAITING, heating_days: null }))).toBe(false);
  });

  it("has nothing in a fit that does not count, kept only in the attributes", () => {
    expect(hasSomethingToReset(read("unknown", { ...WAITING, heating_days: 0, measured: 0.9 }))).toBe(false);
  });

  it("counts no days that are no finite number", () => {
    for (const wrong of NOT_A_NUMBER) {
      expect(hasSomethingToReset(read("unknown", { ...WAITING, heating_days: wrong })), JSON.stringify(wrong)).toBe(false);
    }
  });
});

describe("the minimum flow temperature, judged by water band (W53)", () => {
  const sensor = (attributes: Record<string, unknown>, state = "unknown") => entity(state, attributes);

  it("says why nothing is proposed in each of its states, the new one too", () => {
    for (const state of ["good_enough", "no_data", "short_everywhere", "undecided"]) {
      expect(lowestWaterWhy(sensor({ state }))).toBe(`checks.lowest_water_why.${state}`);
    }
  });

  it("puts words in the value's place for each state that proposes nothing", () => {
    expect(lowestWaterWords(sensor({ state: "good_enough" }))).toBe("checks.lowest_water_no_change");
    expect(lowestWaterWords(sensor({ state: "no_data" }))).toBe("checks.lowest_water_counting");
    expect(lowestWaterWords(sensor({ state: "short_everywhere" }))).toBe("checks.lowest_water_no_value");
    expect(lowestWaterWords(sensor({ state: "undecided" }))).toBe("checks.lowest_water_cannot_tell");
    expect(lowestWaterWords(sensor({ state: "inactive" }))).toBe("checks.lowest_water_none");
    expect(lowestWaterWords(sensor({ state: "not_applicable" }))).toBe("checks.lowest_water_none");
  });

  it("has no words where it proposes a value, the state is not known, or there is none", () => {
    expect(lowestWaterWords(sensor({ state: "suggestion" }))).toBeNull();
    expect(lowestWaterWords(sensor({ state: "odd" }))).toBeNull();
    expect(lowestWaterWords(sensor({}))).toBeNull();
    expect(lowestWaterWords(undefined)).toBeNull();
    for (const wrong of [7, null, true, ["good_enough"], { state: "good_enough" }, Number.NaN]) {
      expect(lowestWaterWords(sensor({ state: wrong })), JSON.stringify(wrong)).toBeNull();
      expect(lowestWaterWhy(sensor({ state: wrong })), JSON.stringify(wrong)).toBeNull();
    }
  });

  it("reads the judged band and its burns", () => {
    const look = lowestWaterLook(
      sensor({
        reference: 30,
        reference_to: 32,
        band_burns_needed: 20,
        undecided_burns: 5,
        bands: [
          { from: 28, to: 30, counted: 3, short: 1, undecided: 0 },
          { from: 30, to: 32, counted: 12, short: 4, undecided: 5 },
        ],
        estimate_outdoor: 3,
      }),
    );
    expect(look).toEqual({ band: [30, 32], counted: 12, needed: 20, outdoor: 3, undecided: 5 });
  });

  it("reads no undecided burns from a plugin that does not tell them, and a zero as zero", () => {
    // A house on a plugin before W54: the bands have only `counted` and `short`.
    const older = lowestWaterLook(
      sensor({ reference: 30, reference_to: 32, band_burns_needed: 20, bands: [{ from: 30, to: 32, counted: 12, short: 4 }] }),
    );
    expect(older.undecided).toBeNull();
    expect(older.counted).toBe(12);
    const none = lowestWaterLook(
      sensor({
        reference: 30,
        reference_to: 32,
        undecided_burns: 0,
        bands: [{ from: 30, to: 32, counted: 12, short: 4, undecided: 0 }],
      }),
    );
    expect(none.undecided).toBe(0);
  });

  it("reads no undecided count that is no finite number or is below zero, and keeps the others", () => {
    for (const wrong of [...NOT_A_NUMBER, -4]) {
      const look = lowestWaterLook(
        sensor({
          reference: 30,
          reference_to: 32,
          band_burns_needed: 20,
          undecided_burns: wrong,
          bands: [{ from: 30, to: 32, counted: 12, short: 4, undecided: wrong }],
        }),
      );
      expect(look.undecided, JSON.stringify(wrong)).toBeNull();
      expect(look.counted, JSON.stringify(wrong)).toBe(12);
      expect(look.band).toEqual([30, 32]);
    }
  });

  it("reads no undecided burns where there is no band to read them from", () => {
    expect(lowestWaterLook(sensor({ state: "undecided" })).undecided).toBeNull();
    expect(lowestWaterLook(undefined).undecided).toBeNull();
  });

  it("reads no band where the plugin names none (a house on an older plugin)", () => {
    const nothing = { band: null, counted: null, needed: null, outdoor: null, undecided: null };
    expect(lowestWaterLook(sensor({ reference: 30 }))).toEqual(nothing);
    expect(lowestWaterLook(sensor({}))).toEqual(nothing);
    expect(lowestWaterLook(undefined)).toEqual(nothing);
  });

  it("reads no band from edges that are no finite numbers, equal, or the wrong way round", () => {
    for (const wrong of NOT_A_NUMBER) {
      expect(lowestWaterLook(sensor({ reference: wrong, reference_to: 32 })).band, JSON.stringify(wrong)).toBeNull();
      expect(lowestWaterLook(sensor({ reference: 30, reference_to: wrong })).band, JSON.stringify(wrong)).toBeNull();
    }
    expect(lowestWaterLook(sensor({ reference: 30, reference_to: 30 })).band).toBeNull();
    expect(lowestWaterLook(sensor({ reference: 32, reference_to: 30 })).band).toBeNull();
  });

  it("reads no burns where the bands are missing, not a list, or hold no entry for the band", () => {
    const base = { reference: 30, reference_to: 32, band_burns_needed: 20 };
    for (const bands of [undefined, null, "30-32", 7, {}, [], [null], ["x"], [[30, 32]], [{ from: 34, to: 36, counted: 30, short: 2 }]]) {
      const look = lowestWaterLook(sensor({ ...base, bands }));
      expect(look.band, JSON.stringify(bands)).toEqual([30, 32]);
      expect(look.counted, JSON.stringify(bands)).toBeNull();
    }
  });

  it("reads no count that is no finite number or is below zero, and keeps the others", () => {
    for (const wrong of [...NOT_A_NUMBER, -4]) {
      const look = lowestWaterLook(
        sensor({ reference: 30, reference_to: 32, band_burns_needed: wrong, bands: [{ from: 30, to: 32, counted: wrong, short: 0 }] }),
      );
      expect(look.counted, JSON.stringify(wrong)).toBeNull();
      expect(look.needed, JSON.stringify(wrong)).toBeNull();
      expect(look.band).toEqual([30, 32]);
    }
  });

  it("reads no outdoor temperature that is no finite number, and takes a negative one", () => {
    for (const wrong of NOT_A_NUMBER) {
      expect(lowestWaterLook(sensor({ estimate_outdoor: wrong })).outdoor, JSON.stringify(wrong)).toBeNull();
    }
    expect(lowestWaterLook(sensor({ estimate_outdoor: -3 })).outdoor).toBe(-3);
    expect(lowestWaterLook(sensor({ estimate_outdoor: 0 })).outdoor).toBe(0);
  });
});
