// The Analyses tab's pure part (docs/en/development/plans/plan-w63-analyses-tab.md, W63-D3, D4,
// D12): the axes and the comparison's range as before; the 28 day slots with their means, the
// hours of a day and of the average, and the verdict the energy signature gives first. Written
// from the plan; the sample figures are made up.
import { describe, expect, it } from "vitest";
import {
  SLOTS,
  WEEK_DAYS,
  WHOLE_DAY,
  WHOLE_DAYS_NEEDED,
  axisTicks,
  changeRange,
  dayHours,
  daySlots,
  hourProfile,
  lastWeek,
  meanDigits,
  meansOf,
  niceAxis,
  signatureRanges,
  tickDigits,
  verdictOf,
  weekBefore,
  type Comparison,
  type DaySlot,
  type Signature,
  type StoredDay,
} from "./analyses";

describe("the axes", () => {
  it("round out to a nice step", () => {
    expect(niceAxis(-7.2, 9.1)).toEqual({ low: -10, high: 10, step: 5 });
    expect(niceAxis(0, 13.4)).toEqual({ low: 0, high: 15, step: 5 });
    expect(niceAxis(0, 0.42)).toEqual({ low: 0, high: 0.5, step: 0.1 });
    expect(niceAxis(3, 3)).toEqual({ low: 3, high: 4, step: 0.2 });
    expect(axisTicks(-10, 10)).toEqual([-10, -5, 0, 5, 10]);
    expect(Object.is(axisTicks(0, 20)[0], -0)).toBe(false);
  });

  it("hold every day, the lines and zero gas", () => {
    const signature = {
      days: [
        { start: 0, outdoor: -4, gas: 14.8, controlled: false, fitted: true },
        { start: 1, outdoor: 9, gas: 4.1, controlled: true, fitted: true },
      ],
      observing: { line: { slope: -0.8, intercept: 12, low: -6, high: 8, days: 8, r_squared: 0.9, balance: 15 }, reason: null },
      control: { line: null, reason: "too_few_days" },
      comparison: null,
    } as unknown as Signature;
    expect(signatureRanges(signature)).toEqual({ x: [-10, 10], y: [0, 20] });
    const bare = { ...signature, days: [], observing: { line: null, reason: "too_few_days" } } as unknown as Signature;
    expect(signatureRanges(bare)).toEqual({ x: [-10, 20], y: [0, 10] });
  });
});

describe("the decimals of an axis (W63-D12)", () => {
  it.each([
    [10, 0],
    [5, 0],
    [2, 0],
    [1, 0],
    [2.5, 1],
    [0.5, 1],
    [0.2, 1],
    [0.1, 1],
    [0.25, 2],
    [0.05, 2],
  ])("writes a step of %s with %s decimals", (step, digits) => {
    expect(tickDigits(step)).toBe(digits);
  });

  it("gives every tick of a step its own text, whatever the step", () => {
    for (const [low, high] of [
      [-4.4, 10],
      [0, 1.2],
      [0, 0.42],
      [0, 14.8],
      [-7.2, 9.1],
    ]) {
      const { step } = niceAxis(low, high, 6);
      const digits = tickDigits(step);
      const ticks = axisTicks(low, high, 6).map((v) => v.toFixed(digits));
      expect(new Set(ticks).size, ticks.join(" ")).toBe(ticks.length);
    }
  });
});

describe("the decimals of a mean (W63-D6)", () => {
  it.each([
    [0, 0],
    [0.036, 2],
    [0.049, 2],
    [0.05, 1],
    [1, 1],
    [9.94, 1],
    [9.95, 0],
    [46, 0],
  ])("writes a mean of %s with %s decimals", (mean, digits) => {
    expect(meanDigits(mean)).toBe(digits);
  });

  it("never lets a drawn bar read as 0: one start in 28 days is 0.04", () => {
    const mean = 1 / 28;
    expect(mean.toFixed(meanDigits(mean))).toBe("0.04");
    expect(mean.toFixed(meanDigits(mean))).not.toBe("0.0");
  });
});

// ---------------------------------------------------------------------------------- the days

const DAY_S = 86400;
/** Saturday 2026-12-05, 10:00 UTC: "today" of these tests; its zone is UTC unless one is named. */
const NOW = Date.UTC(2026, 11, 5, 10);
const TODAY_S = Date.UTC(2026, 11, 5) / 1000;

/** The date `k` days before today, "YYYY-MM-DD". */
const dated = (k: number) => new Date(Date.UTC(2026, 11, 5 - k)).toISOString().slice(0, 10);
const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);

/** The summary of the day `k` days before today: whole, 3 starts, no hour with a start. */
function day(k: number, change: Record<string, unknown> = {}): StoredDay {
  const start = TODAY_S - k * DAY_S;
  return {
    start,
    end: start + DAY_S,
    starts: 3,
    observed_s: DAY_S,
    outdoor_mean: 4,
    unseen_hours: [],
    hourly_starts: Array<number>(24).fill(0),
    ...change,
  } as unknown as StoredDay;
}

const kept = (ks: number[], change: Record<string, unknown> = {}) => ks.map((k) => day(k, change));
const slotsOf = (days: StoredDay[], zone = "UTC", now = NOW) => daySlots(days, now, zone);

/** The one slot a single day makes, yesterday's. */
function yesterday(change: Record<string, unknown> = {}, zone = "UTC"): DaySlot {
  const slots = slotsOf([day(1, change)], zone);
  return slots[slots.length - 1];
}

describe("the numbers of the starts calendar", () => {
  it("are 28 slots, 7 days a week, 4 whole days and 90 %", () => {
    expect([SLOTS, WEEK_DAYS, WHOLE_DAYS_NEEDED, WHOLE_DAY]).toEqual([28, 7, 4, 0.9]);
  });
});

describe("the day slots", () => {
  it("are 28, oldest first, the last yesterday where its summary is kept", () => {
    const slots = slotsOf(kept(range(1, 28)));
    expect(slots).toHaveLength(28);
    expect(slots.map((s) => s.date)).toEqual(range(1, 28).reverse().map(dated));
    expect(slots.at(-1)?.date).toBe("2026-12-04");
    expect(slots.at(0)?.date).toBe("2026-11-07");
    expect(slots.every((s) => s.state === "whole" && s.starts === 3 && s.day !== null)).toBe(true);
    expect(slots.at(-1)?.start).toBe(Date.UTC(2026, 11, 4));
  });

  it("end at the day before where yesterday's summary is not kept yet", () => {
    const slots = slotsOf(kept(range(2, 29)));
    expect(slots).toHaveLength(28);
    expect(slots.at(-1)?.date).toBe(dated(2));
    expect(slots.at(0)?.date).toBe(dated(29));
  });

  it("leave today out", () => {
    const slots = slotsOf(kept(range(0, 28)));
    expect(slots.map((s) => s.date)).not.toContain("2026-12-05");
    expect(slots.at(-1)?.date).toBe("2026-12-04");
    expect(slots).toHaveLength(28);
  });

  it("begin at the oldest day kept where that is inside the 28", () => {
    const five = slotsOf(kept(range(1, 5)));
    expect(five).toHaveLength(5);
    expect(five.at(0)?.date).toBe(dated(5));
    const three = slotsOf(kept([20, 19, 18]));
    expect(three.at(0)?.date).toBe(dated(20));
    expect(three.filter((s) => s.state === "whole").map((s) => s.date)).toEqual([dated(20), dated(19), dated(18)]);
  });

  it("are none where no day is kept, and where every day kept is older than the 28", () => {
    expect(slotsOf([])).toEqual([]);
    expect(slotsOf(kept([30, 31, 40]))).toEqual([]);
  });

  it("drop the days older than the 28 beside newer ones", () => {
    const slots = slotsOf(kept(range(1, 40)));
    expect(slots).toHaveLength(28);
    expect(slots.at(0)?.date).toBe(dated(28));
  });

  it("show a gap as a slot with no data", () => {
    const slots = slotsOf(kept([1, 2, 4, 5]));
    expect(slots.map((s) => s.state)).toEqual(["whole", "whole", "none", "whole", "whole"]);
    const gap = slots[2];
    expect(gap.date).toBe(dated(3));
    expect(gap.starts).toBeNull();
    expect(gap.outdoor).toBeNull();
    expect(gap.day).toBeNull();
  });

  it("tell 0 starts from no data", () => {
    const slots = slotsOf([day(1, { starts: 0 }), day(3, { starts: 0 })]);
    expect(slots.map((s) => [s.state, s.starts])).toEqual([
      ["whole", 0],
      ["none", null],
      ["whole", 0],
    ]);
  });

  it("call a day whole from exactly 90 % observed, part just below", () => {
    expect(yesterday({ observed_s: 0.9 * DAY_S }).state).toBe("whole");
    expect(yesterday({ observed_s: 0.9 * DAY_S - 1 }).state).toBe("part");
    expect(yesterday({ observed_s: DAY_S }).state).toBe("whole");
    expect(yesterday({ observed_s: 0 }).state).toBe("part");
    const part = yesterday({ observed_s: 40000, starts: 6 });
    expect(part.state).toBe("part");
    expect(part.starts).toBe(6); // a part day keeps its count: the chart hatches it
  });

  it("take 90 % of the day's own length, 23 hours at a change of the clocks", () => {
    // Warsaw, Sunday 2026-03-29: the clocks skip an hour.
    const start = Date.UTC(2026, 2, 28, 23) / 1000;
    const short = { start, end: start + 23 * 3600, starts: 2, observed_s: 23 * 3600, hourly_starts: Array(23).fill(0) };
    const now = Date.UTC(2026, 2, 30, 12); // yesterday is the day kept
    const slots = slotsOf([short as unknown as StoredDay], "Europe/Warsaw", now);
    expect(slots.at(-1)?.date).toBe("2026-03-29");
    expect(slots.at(-1)?.state).toBe("whole");
    const less = { ...short, observed_s: 0.9 * 23 * 3600 - 1 };
    expect(slotsOf([less as unknown as StoredDay], "Europe/Warsaw", now).at(-1)?.state).toBe("part");
  });

  it.each([
    ["no observed time", { observed_s: undefined }],
    ["an observed time that is null", { observed_s: null }],
    ["an observed time that is a text", { observed_s: "86400" }],
    ["an observed time that is NaN", { observed_s: Number.NaN }],
    ["an observed time that is a list", { observed_s: [86400] }],
    ["no end", { end: undefined }],
    ["an end that is a text", { end: "later" }],
    ["an end that is NaN", { end: Number.NaN }],
    ["an end before the start", { end: TODAY_S - 3 * DAY_S }],
  ])("keep a day with %s as a part day, never a whole one", (_name, change) => {
    const slot = yesterday(change);
    expect(slot.state).toBe("part");
    expect(slot.starts).toBe(3);
  });

  it.each([
    ["a negative count", -1],
    ["a count with a fraction", 1.5],
    ["a count that is a text", "3"],
    ["a count that is NaN", Number.NaN],
    ["a count that is infinite", Number.POSITIVE_INFINITY],
    ["a count that is null", null],
    ["a count that is true", true],
    ["a count that is a list", [3]],
  ])("show a day with %s as no data", (_name, starts) => {
    const slots = slotsOf([day(1), day(2, { starts }), day(3)]);
    expect(slots.map((s) => s.state)).toEqual(["whole", "none", "whole"]);
    expect(slots[1].starts).toBeNull();
    expect(slots[1].day).toBeNull();
  });

  it("leave out an entry that is no day, and one whose start is no time", () => {
    const broken = [
      null,
      7,
      "yesterday",
      [1, 2],
      day(2, { start: Number.NaN }),
      day(2, { start: Number.POSITIVE_INFINITY }),
      day(2, { start: 1e14 }), // seconds: past the last time a browser can show
      day(2, { start: -1e14 }),
      day(2, { start: "2026-12-03" }),
      day(2, { start: null }),
      day(2, { start: undefined }),
    ] as unknown as StoredDay[];
    const slots = slotsOf([day(1), ...broken]);
    expect(slots.map((s) => s.date)).toEqual([dated(1)]);
    expect(slotsOf(broken)).toEqual([]);
  });

  it("read the outdoor mean only where it is a number", () => {
    const slots = slotsOf([
      day(1, { outdoor_mean: 4.5 }),
      day(2, { outdoor_mean: null }),
      day(3, { outdoor_mean: "4" }),
      day(4, { outdoor_mean: Number.NaN }),
      day(5, { outdoor_mean: undefined }),
      day(6, { outdoor_mean: Number.POSITIVE_INFINITY }),
    ]);
    expect(slots.map((s) => s.outdoor).reverse()).toEqual([4.5, null, null, null, null, null]);
  });

  it("find a day by its date: of two with one date, the one that starts at the slot's start, else the later", () => {
    const at = TODAY_S - DAY_S;
    const early = day(1, { starts: 5 });
    const late = day(1, { start: at + 3600, end: at + 3600 + DAY_S, starts: 9 });
    expect(slotsOf([early, late]).at(-1)?.starts).toBe(5);
    expect(slotsOf([late, early]).at(-1)?.starts).toBe(5);
    const later = day(1, { start: at + 7200, end: at + 7200 + DAY_S, starts: 2 });
    expect(slotsOf([late, later]).at(-1)?.starts).toBe(2);
    expect(slotsOf([later, late]).at(-1)?.starts).toBe(2);
    expect(slotsOf([early, late, later])).toHaveLength(1);
  });

  it("do not mind the order the days come in", () => {
    const days = kept(range(1, 12)).map((d, k) => ({ ...d, starts: k }));
    const shuffled = [days[5], days[0], days[11], days[3], days[8], days[1], days[10], days[2], days[7], days[4], days[9], days[6]];
    expect(slotsOf(shuffled)).toEqual(slotsOf(days));
  });

  it("belong to Home Assistant's zone: a day counted in Tokyo is a Tokyo date", () => {
    const start = Date.UTC(2026, 11, 3, 15) / 1000; // 2026-12-04 00:00 in Tokyo
    const tokyo = { start, end: start + DAY_S, starts: 4, observed_s: DAY_S, outdoor_mean: 1 } as unknown as StoredDay;
    const slots = daySlots([tokyo], NOW, "Asia/Tokyo");
    expect(slots).toHaveLength(1);
    expect(slots[0].date).toBe("2026-12-04");
    expect(slots[0].start).toBe(Date.UTC(2026, 11, 3, 15));
    expect(slots[0].starts).toBe(4);
  });
});

describe("the means", () => {
  const whole = (starts: number, outdoor: number | null = 4) =>
    ({ state: "whole", starts, outdoor, day: {} }) as unknown as DaySlot;
  const part = (starts: number) => ({ state: "part", starts, outdoor: 1, day: {} }) as unknown as DaySlot;
  const none = () => ({ state: "none", starts: null, outdoor: null, day: null }) as unknown as DaySlot;

  it("take whole days only, from 4 on", () => {
    expect(meansOf([whole(2), whole(4), whole(6), whole(8)])).toEqual({ whole: 4, starts: 5, outdoor: 4 });
    expect(meansOf([whole(2), whole(4), whole(6)])).toEqual({ whole: 3, starts: null, outdoor: null });
    expect(meansOf([whole(2), whole(4), whole(6), part(100), none(), part(100)]).starts).toBeNull();
    expect(meansOf([whole(2), whole(4), whole(6), whole(8), part(100), none()])).toEqual({ whole: 4, starts: 5, outdoor: 4 });
  });

  it("mean 0 starts, not no data", () => {
    expect(meansOf([whole(0), whole(0), whole(0), whole(0)]).starts).toBe(0);
  });

  it("have none for no slot", () => {
    expect(meansOf([])).toEqual({ whole: 0, starts: null, outdoor: null });
  });

  it("take the outdoor mean over the whole days that have one, from 4 on", () => {
    const days = (known: number) => Array.from({ length: 7 }, (_, k) => whole(3, k < known ? 2 + k : null));
    expect(meansOf(days(3)).outdoor).toBeNull();
    expect(meansOf(days(3)).starts).toBe(3); // the starts' mean stands apart from the outdoor's
    expect(meansOf(days(4)).outdoor).toBeCloseTo((2 + 3 + 4 + 5) / 4);
    expect(meansOf(days(7)).outdoor).toBeCloseTo(5);
  });

  it("leave a part day's outdoor out of the outdoor mean", () => {
    const slots = [whole(3, 2), whole(3, 2), whole(3, 2), part(3), part(3)];
    expect(meansOf(slots).outdoor).toBeNull();
  });
});

describe("the two weeks", () => {
  it("are the last 7 slots and the 7 before them", () => {
    const slots = slotsOf(kept(range(1, 28)));
    expect(lastWeek(slots).map((s) => s.date)).toEqual(range(1, 7).reverse().map(dated));
    expect(weekBefore(slots).map((s) => s.date)).toEqual(range(8, 14).reverse().map(dated));
  });

  it("are as many as there are where the days are fewer", () => {
    const five = slotsOf(kept(range(1, 5)));
    expect(lastWeek(five)).toHaveLength(5);
    expect(weekBefore(five)).toEqual([]);
    expect(lastWeek([])).toEqual([]);
    expect(weekBefore([])).toEqual([]);
  });
});

// --------------------------------------------------------------------------------- the hours

/** `hourly_starts` of a day with the counts given by hour. */
const counts = (by: Record<number, number>, length = 24) => Array.from({ length }, (_, h) => by[h] ?? 0);

describe("the hours of a day", () => {
  it("are 24, each known with its count on a whole day without unseen hours", () => {
    const hours = dayHours(yesterday({ hourly_starts: counts({ 6: 2, 18: 1 }) }), "UTC");
    expect(hours).toHaveLength(24);
    expect(hours[6]).toEqual({ count: 2, state: "known" });
    expect(hours[18]).toEqual({ count: 1, state: "known" });
    expect(hours[0]).toEqual({ count: 0, state: "known" });
  });

  it("are all without data where the day has no summary", () => {
    const empty: DaySlot = { date: dated(3), start: Date.UTC(2026, 11, 2), state: "none", starts: null, outdoor: null, day: null };
    const hours = dayHours(empty, "UTC");
    expect(hours).toHaveLength(24);
    expect(hours.every((h) => h.state === "none" && h.count === null)).toBe(true);
  });

  it("show an unseen hour as part with its count where it has starts, else as no data", () => {
    const slot = yesterday({ hourly_starts: counts({ 5: 2 }), unseen_hours: [5, 6] });
    const hours = dayHours(slot, "UTC");
    expect(hours[5]).toEqual({ count: 2, state: "part" });
    expect(hours[6]).toEqual({ count: null, state: "none" });
    expect(hours[7]).toEqual({ count: 0, state: "known" });
    expect(hours[4]).toEqual({ count: 0, state: "known" });
  });

  it("take the unseen hours as they are named, also on a part day", () => {
    const slot = yesterday({ observed_s: 40000, hourly_starts: counts({ 3: 1 }), unseen_hours: [3] });
    const hours = dayHours(slot, "UTC");
    expect(hours[3]).toEqual({ count: 1, state: "part" });
    expect(hours[4]).toEqual({ count: 0, state: "known" });
  });

  it("know every hour of a whole day that has no field of unseen hours", () => {
    const change = { hourly_starts: counts({ 9: 4 }), unseen_hours: undefined };
    const hours = dayHours(yesterday(change), "UTC");
    expect(hours.every((h) => h.state === "known")).toBe(true);
    expect(hours[9].count).toBe(4);
  });

  it("know no hour of a part day that has no field of unseen hours", () => {
    const change = { observed_s: 40000, hourly_starts: counts({ 9: 4 }), unseen_hours: undefined };
    const hours = dayHours(yesterday(change), "UTC");
    expect(hours[9]).toEqual({ count: 4, state: "part" });
    expect(hours[10]).toEqual({ count: null, state: "none" });
    expect(hours.filter((h) => h.state === "known")).toEqual([]);
  });

  it.each([
    ["missing", undefined],
    ["null", null],
    ["a text", "0,0,0"],
    ["a mapping", { 0: 1 }],
    ["27 entries, one too many", counts({ 3: 1 }, 27)],
    ["an entry with a fraction", counts({ 3: 1.5 })],
    ["a negative entry", counts({ 3: -1 })],
    ["an entry that is a text", counts({}).map((n, h) => (h === 3 ? "2" : n))],
    ["an entry that is NaN", counts({ 3: Number.NaN })],
    ["an entry that is infinite", counts({ 3: Number.POSITIVE_INFINITY })],
    ["an entry that is null", counts({}).map((n, h) => (h === 3 ? null : n))],
    ["an entry that is true", counts({}).map((n, h) => (h === 3 ? true : n))],
  ])("know no hour where hourly_starts is %s", (_name, hourly) => {
    const hours = dayHours(yesterday({ hourly_starts: hourly }), "UTC");
    expect(hours).toHaveLength(24);
    expect(hours.every((h) => h.state === "none" && h.count === null)).toBe(true);
  });

  it("leave the hours a short list lacks without data", () => {
    const hours = dayHours(yesterday({ hourly_starts: [1, 0, 2] }), "UTC");
    expect(hours.slice(0, 3)).toEqual([
      { count: 1, state: "known" },
      { count: 0, state: "known" },
      { count: 2, state: "known" },
    ]);
    expect(hours.slice(3).every((h) => h.state === "none" && h.count === null)).toBe(true);
  });

  it.each([
    ["a text", "5"],
    ["a number", 5],
    ["a mapping", { 0: 5 }],
    ["null", null],
    ["a list with a fraction", [5.5]],
    ["a list with a text", ["5"]],
    ["a list with null", [null]],
  ])("take unseen hours that are %s as missing: a whole day knows every hour", (_name, unseen) => {
    const hours = dayHours(yesterday({ hourly_starts: counts({ 5: 2 }), unseen_hours: unseen }), "UTC");
    expect(hours.every((h) => h.state === "known")).toBe(true);
  });

  it.each([
    ["a text", "5"],
    ["a mapping", { 0: 5 }],
    ["a list with a text", ["5"]],
  ])("take unseen hours that are %s as missing: a part day knows none", (_name, unseen) => {
    const slot = yesterday({ observed_s: 40000, hourly_starts: counts({ 5: 2 }), unseen_hours: unseen });
    const hours = dayHours(slot, "UTC");
    expect(hours.some((h) => h.state === "known")).toBe(false);
    expect(hours[5]).toEqual({ count: 2, state: "part" });
  });

  it("files a day's starts under the clock hours of the zone it was counted in", () => {
    const start = Date.UTC(2026, 0, 9, 15) / 1000; // midnight in Tokyo
    const stored = { start, end: start + DAY_S, starts: 3, observed_s: DAY_S, hourly_starts: counts({ 6: 3 }) } as unknown as StoredDay;
    const now = Date.UTC(2026, 0, 11, 12);
    const kept = (zone: string) => daySlots([stored], now, zone).find((slot) => slot.day !== null) as DaySlot;
    const tokyo = kept("Asia/Tokyo");
    expect(dayHours(tokyo, "Asia/Tokyo")[6].count).toBe(3);
    const york = kept("America/New_York");
    // The day's first hour is 10:00 in New York: the hour at index 6 is 16:00 there.
    expect(dayHours(york, "America/New_York")[6].count).toBe(0);
    expect(dayHours(york, "America/New_York")[16].count).toBe(3);
  });

  describe("on a day of 23 or 25 hours", () => {
    // Warsaw: 2026-03-29 has 23 hours (02:00 does not exist), 2026-10-25 has 25 (02:00 twice).
    const MARCH = { start: Date.UTC(2026, 2, 28, 23), now: Date.UTC(2026, 2, 30, 12) };
    const OCTOBER = { start: Date.UTC(2026, 9, 24, 22), now: Date.UTC(2026, 9, 26, 12) };
    const numbered = (n: number) => Array.from({ length: n }, (_, i) => i + 1);

    const warsaw = (when: { start: number; now: number }, hours: number, hourly: number[], change: Record<string, unknown> = {}) => {
      const stored = {
        start: when.start / 1000,
        end: when.start / 1000 + hours * 3600,
        starts: 5,
        observed_s: hours * 3600,
        hourly_starts: hourly,
        ...change,
      };
      return daySlots([stored as unknown as StoredDay], when.now, "Europe/Warsaw").at(-1) as DaySlot;
    };

    it("leave the hour the clocks skip without data, not 0, and carry the rest on", () => {
      const hours = dayHours(warsaw(MARCH, 23, numbered(23)), "Europe/Warsaw");
      expect(hours[1]).toEqual({ count: 2, state: "known" });
      expect(hours[2]).toEqual({ count: null, state: "none" });
      expect(hours[3]).toEqual({ count: 3, state: "known" });
      expect(hours[23]).toEqual({ count: 23, state: "known" });
    });

    it("add up the repeated hour", () => {
      const hours = dayHours(warsaw(OCTOBER, 25, numbered(25)), "Europe/Warsaw");
      expect(hours[1]).toEqual({ count: 2, state: "known" });
      expect(hours[2]).toEqual({ count: 3 + 4, state: "known" });
      expect(hours[3]).toEqual({ count: 5, state: "known" });
      expect(hours[23]).toEqual({ count: 25, state: "known" });
    });

    it("know the repeated hour only where both of its hours are known", () => {
      for (const unseen of [[2], [3], [2, 3]]) {
        const slot = warsaw(OCTOBER, 25, numbered(25), { unseen_hours: unseen });
        expect(dayHours(slot, "Europe/Warsaw")[2], String(unseen)).toEqual({ count: 7, state: "part" });
      }
    });

    it("leave a repeated hour without data where it is not known and has no starts", () => {
      const slot = warsaw(OCTOBER, 25, Array<number>(25).fill(0), { unseen_hours: [3] });
      expect(dayHours(slot, "Europe/Warsaw")[2]).toEqual({ count: null, state: "none" });
    });
  });
});

describe("the average of the hours", () => {
  /** Whole days `ks`, each with the counts `hourCounts` gives for it. */
  const week = (
    ks: number[],
    hourCounts: (k: number) => Record<number, number>,
    change: (k: number) => Record<string, unknown> = () => ({}),
  ) => slotsOf(ks.map((k) => day(k, { hourly_starts: counts(hourCounts(k)), ...change(k) })));

  it("is the mean of the hours known on 4 whole days or more", () => {
    const profile = hourProfile(week([1, 2, 3, 4], (k) => ({ 5: [1, 2, 3, 6][k - 1] })), "UTC");
    expect(profile).toHaveLength(24);
    expect(profile[5]).toEqual({ count: 3, state: "known" });
    expect(profile[6]).toEqual({ count: 0, state: "known" });
  });

  it("has no hour on 3 whole days", () => {
    const profile = hourProfile(week([1, 2, 3], () => ({ 5: 2 })), "UTC");
    expect(profile).toHaveLength(24);
    expect(profile.every((h) => h.state === "none" && h.count === null)).toBe(true);
  });

  it("counts an hour on the days that knew it: known on 3, none; on 4, a mean", () => {
    const slots = week(
      range(1, 5),
      (k) => ({ 7: k, 8: k }),
      (k) => ({ unseen_hours: k <= 2 ? [7] : k === 3 ? [8] : [] }),
    );
    const profile = hourProfile(slots, "UTC");
    expect(profile[7]).toEqual({ count: null, state: "none" }); // known on days 3, 4 and 5 only
    expect(profile[8]).toEqual({ count: (1 + 2 + 4 + 5) / 4, state: "known" });
    expect(profile[9]).toEqual({ count: 0, state: "known" });
  });

  it("leaves a part day out of it, whatever its hours say", () => {
    const slots = week(
      range(1, 7),
      (k) => ({ 5: k <= 4 ? 2 : 100 }),
      (k) => ({ observed_s: k <= 4 ? DAY_S : 40000 }),
    );
    expect(hourProfile(slots, "UTC")[5]).toEqual({ count: 2, state: "known" });
    const three = week(
      range(1, 7),
      () => ({ 5: 2 }),
      (k) => ({ observed_s: k <= 3 ? DAY_S : 40000 }),
    );
    expect(hourProfile(three, "UTC")[5].state).toBe("none");
  });

  it("leaves a whole day with broken hours out of it", () => {
    const slots = week(
      range(1, 4),
      () => ({ 5: 2 }),
      (k) => (k === 1 ? { hourly_starts: "garbage" } : {}),
    );
    expect(hourProfile(slots, "UTC").every((h) => h.state === "none")).toBe(true);
  });

  it("has no hour for no day", () => {
    const profile = hourProfile([], "UTC");
    expect(profile).toHaveLength(24);
    expect(profile.every((h) => h.state === "none")).toBe(true);
    expect(hourProfile(slotsOf(kept([30])), "UTC").every((h) => h.state === "none")).toBe(true);
  });
});

// ------------------------------------------------------------------------------ the verdict

const compared = (change: number, low: number | null, high: number | null, shown: boolean): Comparison => ({
  outdoor: 1,
  observing: 10,
  control: 10 * (1 + change),
  change,
  observing_low: 9,
  observing_high: 11,
  control_low: 8,
  control_high: 9,
  change_low: low,
  change_high: high,
  shown,
});

describe("the comparison's range (I13.4)", () => {
  it("reads less as two shares less, smaller first", () => {
    expect(changeRange(compared(-0.15, -0.27, -0.03, true))).toEqual([0.03, 0.27]);
  });

  it("reads more as it stands", () => {
    expect(changeRange(compared(0.2, 0.05, 0.4, true))).toEqual([0.05, 0.4]);
  });

  it("gives none where no difference is shown or the change is unbounded", () => {
    expect(changeRange(compared(-0.03, -0.2, 0.15, false))).toBeNull();
    expect(changeRange(compared(-0.5, null, null, true))).toBeNull();
  });
});

describe("the verdict of the energy signature (W63-D12)", () => {
  /** A fit with a line over the outdoor temperatures `low` to `high`. */
  const fitted = (days = 8, low = -6, high = 8) => ({
    line: { slope: -0.8, intercept: 12, low, high, days, r_squared: 0.9, balance: 15 },
    reason: null,
    days,
    spread_k: high - low,
  });
  /** A fit with no line, for `reason`, with the numbers the answer gives. */
  const lacking = (reason: string | null, change: Record<string, unknown> = {}) => ({
    line: null,
    reason,
    days: 3,
    spread_k: 4.5,
    ...change,
  });
  const signature = (observing: unknown, control: unknown, comparison: Comparison | null = null) =>
    ({ days: [], observing, control, comparison }) as unknown as Signature;

  describe("with a comparison", () => {
    it("says less, with the percents of the change and of its range", () => {
      const verdict = verdictOf(signature(fitted(), fitted(), compared(-0.15, -0.27, -0.03, true)));
      expect(verdict.kind).toBe("less");
      if (verdict.kind !== "less") return;
      expect(verdict.percent).toBeCloseTo(15, 6);
      expect(verdict.from).toBeCloseTo(3, 6);
      expect(verdict.to).toBeCloseTo(27, 6);
    });

    it("says more", () => {
      const verdict = verdictOf(signature(fitted(), fitted(), compared(0.2, 0.05, 0.4, true)));
      expect(verdict.kind).toBe("more");
      if (verdict.kind !== "more") return;
      expect(verdict.percent).toBeCloseTo(20, 6);
      expect(verdict.from).toBeCloseTo(5, 6);
      expect(verdict.to).toBeCloseTo(40, 6);
    });

    it("ends the percents of a less at 100, where the range passes 100 %", () => {
      const verdict = verdictOf(signature(fitted(), fitted(), compared(-0.6, -1.3, -0.1, true)));
      expect(verdict.kind).toBe("less");
      if (verdict.kind !== "less") return;
      expect(verdict.percent).toBeCloseTo(60, 6);
      expect(verdict.from).toBeCloseTo(10, 6);
      expect(verdict.to).toBe(100);
    });

    it("ends the change itself at 100 too, where it passes 100 %", () => {
      const verdict = verdictOf(signature(fitted(), fitted(), compared(-1.2, -1.5, -0.9, true)));
      expect(verdict.kind).toBe("less");
      if (verdict.kind !== "less") return;
      expect(verdict.percent).toBe(100);
      expect(verdict.from).toBeCloseTo(90, 6);
      expect(verdict.to).toBe(100);
    });

    it("does not cap a more, which can pass 100 %", () => {
      const verdict = verdictOf(signature(fitted(), fitted(), compared(1.5, 0.8, 2.4, true)));
      expect(verdict.kind).toBe("more");
      if (verdict.kind !== "more") return;
      expect(verdict.percent).toBeCloseTo(150, 6);
      expect(verdict.to).toBeCloseTo(240, 6);
    });

    it("says no clear difference for a change that rounds to 0 %", () => {
      expect(verdictOf(signature(fitted(), fitted(), compared(-0.004, -0.01, -0.001, true)))).toEqual({ kind: "none" });
      expect(verdictOf(signature(fitted(), fitted(), compared(0.0049, 0.001, 0.009, true)))).toEqual({ kind: "none" });
    });

    it("says no clear difference where the ranges do not part", () => {
      expect(verdictOf(signature(fitted(), fitted(), compared(-0.15, -0.27, -0.03, false)))).toEqual({ kind: "none" });
    });

    it("says no clear difference where the change has no range to show", () => {
      expect(verdictOf(signature(fitted(), fitted(), compared(-0.5, null, null, true)))).toEqual({ kind: "none" });
    });
  });

  describe("with two lines and no comparison", () => {
    it("says the lines share no temperature", () => {
      expect(verdictOf(signature(fitted(8, -6, 0), fitted(8, 5, 12)))).toEqual({ kind: "no_overlap" });
      expect(verdictOf(signature(fitted(8, 5, 12), fitted(8, -6, 0)))).toEqual({ kind: "no_overlap" });
    });

    it("says nothing is known where they share temperatures", () => {
      expect(verdictOf(signature(fitted(8, -6, 8), fitted(8, 0, 12)))).toEqual({ kind: "unknown" });
    });
  });

  describe("with a line missing", () => {
    it("says too few days for both groups together where both lack them", () => {
      const verdict = verdictOf(signature(lacking("too_few_days", { days: 3 }), lacking("too_few_days", { days: 2 })));
      expect(verdict).toEqual({ kind: "too_few_days", group: "both", observing: 3, control: 2 });
    });

    it("says too few days for the one group that lacks them, with both counts", () => {
      expect(verdictOf(signature(lacking("too_few_days", { days: 3 }), fitted(10)))).toEqual({
        kind: "too_few_days",
        group: "observing",
        observing: 3,
        control: 10,
      });
      expect(verdictOf(signature(fitted(9), lacking("too_few_days", { days: 2 })))).toEqual({
        kind: "too_few_days",
        group: "control",
        observing: 9,
        control: 2,
      });
    });

    it("says too little spread with the spread in kelvin", () => {
      expect(verdictOf(signature(lacking("too_little_spread", { spread_k: 5.5 }), fitted()))).toEqual({
        kind: "too_little_spread",
        group: "observing",
        spread: 5.5,
      });
      expect(verdictOf(signature(fitted(), lacking("too_little_spread", { spread_k: 7.96 })))).toEqual({
        kind: "too_little_spread",
        group: "control",
        spread: 7.96,
      });
    });

    it("says not heating and too scattered with the group", () => {
      expect(verdictOf(signature(fitted(), lacking("not_heating")))).toEqual({ kind: "not_heating", group: "control" });
      expect(verdictOf(signature(lacking("too_scattered"), fitted()))).toEqual({ kind: "too_scattered", group: "observing" });
    });

    it("takes the reasons in order: too few days, too little spread, not heating, too scattered", () => {
      expect(verdictOf(signature(lacking("too_little_spread"), lacking("too_few_days", { days: 2 })))).toEqual({
        kind: "too_few_days",
        group: "control",
        observing: 3,
        control: 2,
      });
      expect(verdictOf(signature(lacking("not_heating"), lacking("too_little_spread", { spread_k: 4.5 })))).toEqual({
        kind: "too_little_spread",
        group: "control",
        spread: 4.5,
      });
      expect(verdictOf(signature(lacking("too_scattered"), lacking("not_heating")))).toEqual({ kind: "not_heating", group: "control" });
      expect(verdictOf(signature(lacking("too_few_days"), lacking("too_little_spread")))).toMatchObject({
        kind: "too_few_days",
        group: "observing",
      });
    });

    it("takes the days without control first within one reason", () => {
      expect(verdictOf(signature(lacking("not_heating"), lacking("not_heating")))).toEqual({ kind: "not_heating", group: "observing" });
      expect(verdictOf(signature(lacking("too_scattered"), lacking("too_scattered")))).toEqual({
        kind: "too_scattered",
        group: "observing",
      });
      expect(
        verdictOf(signature(lacking("too_little_spread", { spread_k: 3 }), lacking("too_little_spread", { spread_k: 6 }))),
      ).toEqual({ kind: "too_little_spread", group: "observing", spread: 3 });
    });

    it("says no comparison yet for a reason it does not know", () => {
      expect(verdictOf(signature(lacking("weather_was_odd"), fitted()))).toEqual({ kind: "unknown" });
      expect(verdictOf(signature(fitted(), lacking("")))).toEqual({ kind: "unknown" });
      expect(verdictOf(signature(lacking(null), fitted()))).toEqual({ kind: "unknown" });
    });

    it("says no comparison yet where the reason's number is missing", () => {
      expect(verdictOf(signature(lacking("too_few_days", { days: undefined }), fitted()))).toEqual({ kind: "unknown" });
      expect(verdictOf(signature(lacking("too_little_spread", { spread_k: undefined }), fitted()))).toEqual({ kind: "unknown" });
      expect(verdictOf(signature(lacking("too_little_spread", { spread_k: null }), fitted()))).toEqual({ kind: "unknown" });
      expect(verdictOf(signature(fitted(), lacking("too_little_spread", { spread_k: Number.NaN })))).toEqual({ kind: "unknown" });
    });
  });
});
