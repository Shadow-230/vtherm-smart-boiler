import { describe, expect, it } from "vitest";
import { fittedAxis, hourMarks, type Slice, sliceCount, slicePaths, slices } from "./chart-slices";
import { hourOf, wallClock } from "./time";
import type { Series } from "./timeline";

const HOUR = 3600000;
const at = (iso: string) => Date.parse(iso);
const WARSAW = "Europe/Warsaw";

/** The values of the slices, without their times. */
const values = (list: Slice[]) => list.map(({ low, high, mean }) => [low, high, mean]);

describe("slices (I27.2)", () => {
  it("cuts the range into equal slices that meet end to end, the last ending at `to`", () => {
    const list = slices([], 0, 1000, 3);
    expect(list).toHaveLength(3);
    expect(list[0].from).toBe(0);
    expect(list[2].to).toBe(1000);
    for (let i = 1; i < list.length; i++) expect(list[i].from).toBe(list[i - 1].to);
    expect(list[1].to - list[1].from).toBeCloseTo(1000 / 3, 9);
  });

  it.each([
    ["no slices", 0],
    ["a negative count", -4],
    ["NaN", Number.NaN],
    ["less than one", 0.5],
  ])("gives nothing for %s", (_what, count) => {
    expect(slices([[0, 45]], 0, 100, count)).toEqual([]);
  });

  it("takes a fractional count down to whole slices", () => {
    expect(slices([[0, 45]], 0, 100, 2.9)).toHaveLength(2);
  });

  it.each([
    ["from after to", 100, 0],
    ["from equal to to", 50, 50],
    ["from NaN", Number.NaN, 100],
    ["to infinite", 0, Number.POSITIVE_INFINITY],
  ])("gives nothing for %s", (_what, from, to) => {
    expect(slices([[0, 45]], from, to, 4)).toEqual([]);
  });

  it("leaves every slice unknown for an empty series", () => {
    expect(values(slices([], 0, 100, 4))).toEqual(Array(4).fill([null, null, null]));
  });

  it("leaves every slice unknown for a range with no data: all after it, or unknown since before it", () => {
    expect(values(slices([[200, 45]], 0, 100, 2))).toEqual([
      [null, null, null],
      [null, null, null],
    ]);
    expect(values(slices([[-50, 45], [-10, null]], 0, 100, 2))).toEqual([
      [null, null, null],
      [null, null, null],
    ]);
  });

  it("gives the lowest, the highest and the time-weighted mean of each slice", () => {
    const series: Series = [
      [0, 40],
      [30, 60],
      [40, 50],
    ];
    const [slice] = slices(series, 0, 100, 1);
    expect(slice.low).toBe(40);
    expect(slice.high).toBe(60);
    expect(slice.mean).toBeCloseTo((40 * 30 + 60 * 10 + 50 * 60) / 100, 12);
  });

  it("holds one reading until the end, and knows nothing before it", () => {
    expect(values(slices([[0, 45]], 0, 100, 2))).toEqual([
      [45, 45, 45],
      [45, 45, 45],
    ]);
    expect(values(slices([[60, 45]], 0, 100, 4))).toEqual([
      [null, null, null],
      [null, null, null],
      [45, 45, 45], // known only from 60: the mean is of the known time
      [45, 45, 45],
    ]);
  });

  it("gives exactly the value where all values are equal", () => {
    const series: Series = [];
    for (let t = 0; t < 1000; t += 7) series.push([t, 47.3]);
    for (const slice of slices(series, 0, 1000, 13)) {
      expect([slice.low, slice.high, slice.mean]).toEqual([47.3, 47.3, 47.3]);
    }
  });

  it("takes the reading in force at `from` from before it", () => {
    const list = slices(
      [
        [-1000, 45],
        [50, 55],
      ],
      0,
      100,
      2,
    );
    expect(values(list)).toEqual([
      [45, 45, 45],
      [55, 55, 55],
    ]);
  });

  it("puts a reading exactly on a slice's edge in the slice it starts, not the one before", () => {
    const list = slices(
      [
        [0, 40],
        [50, 60],
      ],
      0,
      100,
      2,
    );
    expect(values(list)).toEqual([
      [40, 40, 40],
      [60, 60, 60],
    ]);
  });

  it("counts a reading exactly at `from` from there, and the one before it not at all", () => {
    const list = slices(
      [
        [-10, 10],
        [0, 40],
      ],
      0,
      100,
      1,
    );
    expect(values(list)).toEqual([[40, 40, 40]]);
  });

  it("leaves out readings at `to` or after", () => {
    const list = slices(
      [
        [0, 40],
        [100, 90],
        [150, 10],
      ],
      0,
      100,
      1,
    );
    expect(values(list)).toEqual([[40, 40, 40]]);
  });

  it("catches a short spike in the highest, and weighs it by its time in the mean", () => {
    const [slice] = slices(
      [
        [0, 40],
        [50, 80],
        [51, 40],
      ],
      0,
      100,
      1,
    );
    expect(slice.high).toBe(80);
    expect(slice.low).toBe(40);
    expect(slice.mean).toBeCloseTo(40.4, 12);
  });

  it("leaves a gap where the value is unknown, and means only the known time", () => {
    const list = slices(
      [
        [0, 40],
        [50, null],
        [150, 60],
      ],
      0,
      200,
      4,
    );
    expect(values(list)).toEqual([
      [40, 40, 40],
      [null, null, null],
      [null, null, null],
      [60, 60, 60],
    ]);
    const [half] = slices(
      [
        [0, 40],
        [50, null],
      ],
      0,
      100,
      1,
    );
    expect([half.low, half.high, half.mean]).toEqual([40, 40, 40]);
  });

  it.each([
    ["NaN", Number.NaN],
    ["Infinity", Number.POSITIVE_INFINITY],
    ["-Infinity", Number.NEGATIVE_INFINITY],
    ["a string", "45" as unknown as number],
    ["undefined", undefined as unknown as number],
  ])("takes %s as unknown", (_what, bad) => {
    const list = slices(
      [
        [0, 40],
        [50, bad],
      ],
      0,
      100,
      2,
    );
    expect(values(list)).toEqual([
      [40, 40, 40],
      [null, null, null],
    ]);
  });

  it("leaves out readings with no readable time", () => {
    const list = slices(
      [
        [0, 40],
        [Number.NaN, 90],
        [Number.POSITIVE_INFINITY, 10],
      ],
      0,
      100,
      1,
    );
    expect(values(list)).toEqual([[40, 40, 40]]);
  });

  it("sorts readings given out of order, as Home Assistant's would be", () => {
    const sorted: Series = [
      [0, 40],
      [20, 55],
      [45, null],
      [60, 48],
      [90, 52],
    ];
    const shuffled: Series = [sorted[3], sorted[0], sorted[4], sorted[2], sorted[1]];
    expect(slices(shuffled, 0, 100, 5)).toEqual(slices(sorted, 0, 100, 5));
    expect(shuffled[0]).toEqual([60, 48]); // the caller's series is left as it was
  });

  it("takes the last of two readings at the same moment: the first holds for no time", () => {
    const list = slices(
      [
        [0, 40],
        [50, 90],
        [50, 45],
      ],
      0,
      100,
      2,
    );
    expect(values(list)).toEqual([
      [40, 40, 40],
      [45, 45, 45],
    ]);
  });

  it("works in °F the same: the values as given", () => {
    const [slice] = slices(
      [
        [0, 104],
        [50, 176],
      ],
      0,
      100,
      1,
    );
    expect([slice.low, slice.high, slice.mean]).toEqual([104, 176, 140]);
  });

  it.each([
    ["24 h on a phone", 24, 390],
    ["24 h on a wide screen", 24, 1280],
    ["7 days on a phone", 24 * 7, 390],
  ])("groups a reading a minute over %s into one slice per two pixels", (_what, hours, width) => {
    const from = at("2026-12-01T00:00:00Z");
    const to = from + hours * HOUR;
    const series: Series = [];
    for (let t = from - 60000; t < to; t += 60000) series.push([t, 45 + 10 * Math.sin(t / 3600000)]);
    const count = sliceCount(width);
    const list = slices(series, from, to, count);
    expect(list).toHaveLength(count);
    for (const slice of list) {
      expect(slice.low).not.toBeNull();
      expect(slice.low!).toBeLessThanOrEqual(slice.mean!);
      expect(slice.mean!).toBeLessThanOrEqual(slice.high!);
      expect(slice.low!).toBeGreaterThanOrEqual(35);
      expect(slice.high!).toBeLessThanOrEqual(55);
    }
  });
});

describe("sliceCount (I27.2)", () => {
  it.each([
    [390, 195],
    [1280, 640],
    [3, 1],
    [1, 1],
    [0, 1],
    [-50, 1],
    [Number.NaN, 1],
    [Number.NEGATIVE_INFINITY, 1],
    [4000, 2000],
    [100000, 2000],
    [Number.POSITIVE_INFINITY, 2000],
  ])("gives %s px %s slices", (width, count) => {
    expect(sliceCount(width)).toBe(count);
  });
});

describe("fittedAxis (I27.2, I27.3)", () => {
  const water = { round: 5, minSpan: 20, tickStep: 10, fallback: [20, 60] as [number, number] };
  const tank = { round: 5, minSpan: 10, tickStep: 5, fallback: [30, 60] as [number, number] };
  const fahrenheit = { round: 10, minSpan: 36, tickStep: 20, fallback: [68, 140] as [number, number] };

  it("rounds out the lowest and the highest, with lines every step", () => {
    expect(fittedAxis([32, 51, 68], water)).toEqual({ low: 30, high: 70, ticks: [30, 40, 50, 60, 70] });
    expect(fittedAxis([36, 64], water)).toEqual({ low: 35, high: 65, ticks: [40, 50, 60] });
  });

  it("widens a single value evenly to the least span", () => {
    expect(fittedAxis([47], water)).toEqual({ low: 35, high: 55, ticks: [40, 50] });
  });

  it("widens values all equal, on a round value, evenly around them", () => {
    expect(fittedAxis([45, 45, 45], water)).toEqual({ low: 35, high: 55, ticks: [40, 50] });
  });

  it("widens values closer than the least span around their middle, keeping every value in", () => {
    expect(fittedAxis([45, 52], water)).toEqual({ low: 40, high: 60, ticks: [40, 50, 60] });
    expect(fittedAxis([48, 50, 55], tank)).toEqual({ low: 45, high: 55, ticks: [45, 50, 55] });
    expect(fittedAxis([51], tank)).toEqual({ low: 45, high: 55, ticks: [45, 50, 55] });
  });

  it("fits values below zero", () => {
    expect(fittedAxis([-7, 3], water)).toEqual({ low: -10, high: 10, ticks: [-10, 0, 10] });
  });

  it("fits °F values in °F's own steps", () => {
    expect(fittedAxis([113, 154], fahrenheit)).toEqual({ low: 110, high: 160, ticks: [120, 140, 160] });
    expect(fittedAxis([120], fahrenheit)).toEqual({ low: 100, high: 140, ticks: [100, 120, 140] });
  });

  it.each([
    ["no values", []],
    ["only NaN and infinities", [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]],
    ["non-numbers", ["45", null] as unknown as number[]],
  ])("falls back for %s", (_what, list) => {
    expect(fittedAxis(list, water)).toEqual({ low: 20, high: 60, ticks: [20, 30, 40, 50, 60] });
  });

  it("ignores NaN and infinities among real values", () => {
    expect(fittedAxis([Number.NaN, 32, Number.POSITIVE_INFINITY, 68, Number.NEGATIVE_INFINITY], water)).toEqual(
      fittedAxis([32, 68], water),
    );
  });

  it("leaves no rounding noise with a fractional step", () => {
    expect(fittedAxis([0.15, 0.95], { round: 0.1, minSpan: 0, tickStep: 0.2, fallback: [0, 1] })).toEqual({
      low: 0.1,
      high: 1,
      ticks: [0.2, 0.4, 0.6, 0.8, 1],
    });
  });

  it("keeps a wild reading from drawing a line every step to it", () => {
    const axis = fittedAxis([20, 1e9], water);
    expect(axis.low).toBe(20);
    expect(axis.high).toBe(1e9);
    expect(axis.ticks.length).toBeGreaterThan(0);
    expect(axis.ticks.length).toBeLessThanOrEqual(101);
    for (const tick of axis.ticks) expect(tick % 10).toBe(0);
  });

  it("draws no lines where none fit: a span past numbers, a step of nothing", () => {
    expect(fittedAxis([-1e308, 1e308], water).ticks).toEqual([]);
    expect(fittedAxis([32, 68], { ...water, tickStep: 0 }).ticks).toEqual([]);
    expect(fittedAxis([32, 68], { ...water, tickStep: Number.NaN }).ticks).toEqual([]);
  });

  it("does not round with no rounding step", () => {
    expect(fittedAxis([41.3, 47.9], { round: 0, minSpan: 0, tickStep: 5, fallback: [0, 1] })).toEqual({
      low: 41.3,
      high: 47.9,
      ticks: [45],
    });
  });
});

describe("hourMarks (I27.6)", () => {
  const GAP = 40;
  const hours = (marks: number[], zone: string) => marks.map((t) => hourOf(t, zone));

  /** What every set of marks keeps to: on whole local hours, at least the gap apart, none near the end. */
  function checked(from: number, to: number, width: number, zone: string): number[] {
    const marks = hourMarks(from, to, width, GAP, zone);
    const px = width / (to - from);
    for (const t of marks) {
      expect(t).toBeGreaterThanOrEqual(from);
      expect(t).toBeLessThanOrEqual(to);
      expect(wallClock(t, zone).endsWith(":00")).toBe(true);
      expect(new Date(t).getUTCSeconds()).toBe(0);
      expect((to - t) * px).toBeGreaterThanOrEqual(GAP / 2);
    }
    for (let i = 1; i < marks.length; i++) expect((marks[i] - marks[i - 1]) * px).toBeGreaterThanOrEqual(GAP - 1e-6);
    return marks;
  }

  it("marks the last 24 h every 3 h on a phone, on whole hours of the day", () => {
    const to = at("2026-12-09T13:37:00Z"); // 14:37 in Warsaw
    const marks = checked(to - 24 * HOUR, to, 390, WARSAW);
    expect(hours(marks, WARSAW)).toEqual([15, 18, 21, 0, 3, 6, 9, 12]);
  });

  it("marks the last 24 h every hour on a wide screen", () => {
    const to = at("2026-12-09T13:37:00Z");
    const marks = checked(to - 24 * HOUR, to, 1280, WARSAW);
    expect(marks).toHaveLength(24);
    expect(hours(marks, WARSAW).slice(0, 3)).toEqual([15, 16, 17]);
  });

  it("leaves no mark near the end, where the chart writes now", () => {
    const from = at("2026-12-09T00:00:00Z");
    const near = hourMarks(from, at("2026-12-09T21:15:00Z"), 1144, GAP, "UTC"); // 52 px an hour
    expect(near.at(-1)).toBe(at("2026-12-09T21:00:00Z") - HOUR); // 21:00 is 13 px from the end
    const far = hourMarks(from, at("2026-12-09T21:30:00Z"), 1118, GAP, "UTC");
    expect(far.at(-1)).toBe(at("2026-12-09T21:00:00Z")); // 26 px from the end
  });

  it("marks today from its midnight, every 2 h on a phone", () => {
    const from = at("2026-12-08T23:00:00Z"); // midnight in Warsaw
    const marks = checked(from, at("2026-12-09T14:20:00Z"), 390, WARSAW);
    expect(marks[0]).toBe(from);
    expect(hours(marks, WARSAW)).toEqual([0, 2, 4, 6, 8, 10, 12, 14]);
  });

  it("marks yesterday's midnight but not the next, at the end", () => {
    const from = at("2026-12-07T23:00:00Z");
    expect(hours(checked(from, from + 24 * HOUR, 390, WARSAW), WARSAW)).toEqual([0, 3, 6, 9, 12, 15, 18, 21]);
  });

  it("marks three days at noon and midnight on a phone", () => {
    const to = at("2026-12-09T13:37:00Z");
    const marks = checked(to - 72 * HOUR, to, 390, WARSAW);
    expect(new Set(hours(marks, WARSAW))).toEqual(new Set([0, 12]));
  });

  it("marks seven days at each midnight on a phone, every 6 h on a wide screen", () => {
    const to = at("2026-12-09T13:37:00Z");
    const narrow = checked(to - 168 * HOUR, to, 390, WARSAW);
    expect(narrow).toHaveLength(7);
    expect(new Set(hours(narrow, WARSAW))).toEqual(new Set([0]));
    const wide = checked(to - 168 * HOUR, to, 1280, WARSAW);
    expect(new Set(hours(wide, WARSAW))).toEqual(new Set([0, 6, 12, 18]));
  });

  it("marks thirty days every week, on Mondays", () => {
    const to = at("2026-12-09T13:37:00Z");
    const marks = checked(to - 30 * 24 * HOUR, to, 390, WARSAW);
    expect(marks.length).toBeGreaterThanOrEqual(4);
    for (const t of marks) {
      expect(hourOf(t, WARSAW)).toBe(0);
      expect(new Intl.DateTimeFormat("en", { weekday: "short", timeZone: WARSAW }).format(t)).toBe("Mon");
    }
  });

  it("stays on whole local hours the day the clocks go forward, leaving out a mark too close", () => {
    const from = at("2026-03-28T23:00:00Z"); // midnight in Warsaw; 02:00 is skipped
    const to = at("2026-03-29T22:00:00Z"); // the next midnight: 23 h
    // 3 h a mark, but 00:00 to 03:00 is 2 h that day: 03:00 would touch 00:00.
    expect(hours(checked(from, to, 390, WARSAW), WARSAW)).toEqual([0, 6, 9, 12, 15, 18, 21]);
    const wide = hours(checked(from, to, 1280, WARSAW), WARSAW);
    expect(wide).toEqual([0, 1, ...Array.from({ length: 21 }, (_, i) => i + 3)]);
  });

  it("stays on whole local hours the day the clocks go back", () => {
    const from = at("2026-10-24T22:00:00Z"); // midnight in Warsaw; 02:00 comes twice
    const to = at("2026-10-25T23:00:00Z"); // the next midnight: 25 h
    expect(hours(checked(from, to, 390, WARSAW), WARSAW)).toEqual([0, 3, 6, 9, 12, 15, 18, 21]);
    const wide = hours(checked(from, to, 1280, WARSAW), WARSAW);
    expect(wide).toEqual([0, 1, 2, 2, ...Array.from({ length: 21 }, (_, i) => i + 3)]);
  });

  it("marks whole local hours in a zone half an hour off UTC", () => {
    const to = at("2026-12-09T13:37:00Z");
    const marks = checked(to - 24 * HOUR, to, 390, "Asia/Kolkata"); // to: 19:07 there
    expect(hours(marks, "Asia/Kolkata")).toEqual([21, 0, 3, 6, 9, 12, 15]); // 18:00 is 18 px from now
    for (const t of marks) expect(new Date(t).getUTCMinutes()).toBe(30);
  });

  it("stays on whole local hours where the clocks move by half an hour", () => {
    const zone = "Australia/Lord_Howe"; // 2026-10-04 02:00 becomes 02:30
    const from = at("2026-10-03T13:30:00Z"); // midnight there
    const marks = checked(from, from + 24 * HOUR, 1280, zone);
    expect(hours(marks, zone).slice(0, 5)).toEqual([0, 1, 3, 4, 5]);
  });

  it("uses the browser's zone with none, or with one it does not know", () => {
    const to = at("2026-12-09T13:37:00Z");
    for (const zone of [undefined, "Mars/Olympus"]) {
      const marks = hourMarks(to - 24 * HOUR, to, 390, GAP, zone);
      expect(marks.length).toBeGreaterThan(4);
      for (const t of marks) {
        expect(new Date(t).getMinutes()).toBe(0);
        expect(new Date(t).getSeconds()).toBe(0);
      }
    }
  });

  it.each([
    ["from after to", 100 * HOUR, 0, 390],
    ["from equal to to", 0, 0, 390],
    ["no width", 0, 24 * HOUR, 0],
    ["a negative width", 0, 24 * HOUR, -390],
    ["a width of NaN", 0, 24 * HOUR, Number.NaN],
    ["from NaN", Number.NaN, 24 * HOUR, 390],
    ["to infinite", 0, Number.POSITIVE_INFINITY, 390],
  ])("gives no marks for %s", (_what, from, to, width) => {
    expect(hourMarks(from, to, width, GAP, "UTC")).toEqual([]);
  });

  it("keeps to a few marks on a chart too narrow for one a day", () => {
    const to = at("2026-12-09T13:37:00Z");
    expect(hourMarks(to - 24 * HOUR, to, 1, GAP, WARSAW).length).toBeLessThanOrEqual(1);
    const year = hourMarks(to - 365 * 24 * HOUR, to, 390, GAP, WARSAW);
    expect(year.length).toBeLessThanOrEqual(10);
    expect(year.length).toBeGreaterThan(0);
  });

  it("marks every hour with no gap asked, and never more than a few hundred", () => {
    const to = at("2026-12-09T13:37:00Z");
    expect(hourMarks(to - 24 * HOUR, to, 390, 0, "UTC")).toHaveLength(24);
    expect(hourMarks(to - 365 * 24 * HOUR, to, 390, 0, "UTC").length).toBeLessThanOrEqual(500);
  });
});

describe("slicePaths (I27.2)", () => {
  const x = (t: number) => t / 10;
  const y = (v: number) => 100 - v;
  const slice = (from: number, to: number, low: number | null, high: number | null, mean: number | null): Slice => ({
    from,
    to,
    low,
    high,
    mean,
  });

  it("draws the band from lowest to highest and the mean through each slice's middle", () => {
    const paths = slicePaths([slice(0, 100, 40, 60, 50), slice(100, 200, 45, 45, 45)], x, y);
    expect(paths.band).toBe("M0.0 40.0L10.0 40.0L10.0 55.0L20.0 55.0L10.0 55.0L10.0 60.0L0.0 60.0Z");
    expect(paths.mean).toBe("M0.0 50.0L5.0 50.0L15.0 55.0L20.0 55.0");
  });

  it("draws one slice alone as a box and a level line across it", () => {
    const paths = slicePaths([slice(0, 100, 40, 60, 50)], x, y);
    expect(paths.band).toBe("M0.0 40.0L10.0 40.0L10.0 60.0L0.0 60.0Z");
    expect(paths.mean).toBe("M0.0 50.0L10.0 50.0");
  });

  it("joins level stretches into one segment", () => {
    const flat = [slice(0, 100, 45, 45, 45), slice(100, 200, 45, 45, 45), slice(200, 300, 45, 45, 45)];
    expect(slicePaths(flat, x, y).mean).toBe("M0.0 55.0L30.0 55.0");
  });

  it("breaks both at a slice with no value: no line across missing data", () => {
    const paths = slicePaths(
      [slice(0, 100, 40, 60, 50), slice(100, 200, null, null, null), slice(200, 300, 45, 55, 50)],
      x,
      y,
    );
    expect(paths.band.match(/M/g)).toHaveLength(2);
    expect(paths.mean.match(/M/g)).toHaveLength(2);
    expect(paths.mean).toBe("M0.0 50.0L10.0 50.0M20.0 50.0L30.0 50.0");
    expect(paths.band).toBe("M0.0 40.0L10.0 40.0L10.0 60.0L0.0 60.0ZM20.0 45.0L30.0 45.0L30.0 55.0L20.0 55.0Z");
  });

  it("gives empty paths when nothing is known", () => {
    expect(slicePaths([], x, y)).toEqual({ band: "", mean: "" });
    expect(slicePaths([slice(0, 100, null, null, null)], x, y)).toEqual({ band: "", mean: "" });
  });

  it("takes a slice with a value missing, or one drawn nowhere, as a gap", () => {
    expect(slicePaths([slice(0, 100, 40, 60, null)], x, y)).toEqual({ band: "", mean: "" });
    expect(slicePaths([slice(0, 100, Number.NaN, 60, 50)], x, y)).toEqual({ band: "", mean: "" });
    const paths = slicePaths([slice(0, 100, 40, 60, 50)], x, () => Number.NaN);
    expect(paths).toEqual({ band: "", mean: "" });
  });

  it("draws a day of readings with no NaN in it", () => {
    const from = at("2026-12-01T00:00:00Z");
    const to = from + 24 * HOUR;
    const series: Series = [];
    for (let t = from; t < to; t += 60000) series.push([t, t % (2 * HOUR) < HOUR / 2 ? 65 : null]);
    const list = slices(series, from, to, sliceCount(390));
    const paths = slicePaths(
      list,
      (t) => ((t - from) / (to - from)) * 390,
      (v) => ((70 - v) / 40) * 120,
    );
    expect(paths.band).not.toContain("NaN");
    expect(paths.mean).not.toContain("NaN");
    expect(paths.mean.match(/M/g)?.length).toBe(12); // a burn every 2 h: twelve stretches
  });
});

describe("hour marks every 4 hours (I27.6)", () => {
  it("fall every 4 h where 3 h does not fit and 6 h would leave too few", () => {
    const from = Date.UTC(2026, 11, 9, 0, 0);
    const to = from + 24 * 3600000;
    const marks = hourMarks(from, to, 300, 40, "UTC");
    const steps = marks.slice(1).map((t, i) => (t - marks[i]) / 3600000);
    expect(new Set(steps)).toEqual(new Set([4]));
    expect(marks.length).toBeGreaterThanOrEqual(5);
  });
});
