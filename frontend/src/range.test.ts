import { describe, expect, it } from "vitest";
import {
  DAY_MS,
  DEFAULT_RANGE,
  JOURNAL_DAYS,
  JOURNAL_PRESETS,
  PRESETS,
  RANGE_DAYS,
  burnsFields,
  byDays,
  dayRange,
  daysIn,
  ownRange,
  pickableDays,
  sameRange,
  windowOf,
  type Range,
} from "./range";

const at = (iso: string) => Date.parse(iso);
const HOUR_MS = 3600000;
const preset = (name: (typeof JOURNAL_PRESETS)[number]): Range => ({ kind: "preset", preset: name });
const WARSAW = "Europe/Warsaw";

describe("the presets", () => {
  it("shows the last 24 h by default, then today, yesterday and 7 days", () => {
    expect(DEFAULT_RANGE).toEqual(preset("last_24h"));
    expect(PRESETS).toEqual(["last_24h", "today", "yesterday", "days_7"]);
  });

  it("turns each into a window at the very first moment of a day", () => {
    const now = at("2026-11-30T23:00:00Z"); // midnight in Warsaw
    expect(windowOf(preset("last_24h"), now, WARSAW)).toEqual({ start: now - DAY_MS, end: now, live: true });
    expect(windowOf(preset("today"), now, WARSAW)).toEqual({ start: now, end: now, live: true });
    expect(windowOf(preset("yesterday"), now, WARSAW)).toEqual({
      start: at("2026-11-29T23:00:00Z"),
      end: now,
      live: false,
    });
    // Today and the six days before it, from their midnight.
    expect(windowOf(preset("days_7"), now, WARSAW)).toEqual({ start: at("2026-11-24T23:00:00Z"), end: now, live: true });
  });

  it("turns each into a window at the last moment of a day", () => {
    const now = at("2026-11-30T23:00:00Z") - 1;
    expect(windowOf(preset("today"), now, WARSAW)).toEqual({ start: at("2026-11-29T23:00:00Z"), end: now, live: true });
    expect(windowOf(preset("yesterday"), now, WARSAW)).toEqual({
      start: at("2026-11-28T23:00:00Z"),
      end: at("2026-11-29T23:00:00Z"),
      live: false,
    });
  });

  it("counts the days of Home Assistant's zone, not of UTC", () => {
    const now = at("2026-12-05T03:00:00Z"); // 12:00 in Tokyo, still the 4th in UTC
    expect(windowOf(preset("today"), now, "Asia/Tokyo").start).toBe(at("2026-12-04T15:00:00Z"));
    expect(windowOf(preset("today"), now, "UTC").start).toBe(at("2026-12-05T00:00:00Z"));
  });

  it("keeps the last 24 h at 24 h, and a day at 23 or 25 h, as the clocks change", () => {
    const spring = at("2026-03-30T10:00:00Z"); // the day after the clocks went forward
    expect(windowOf(preset("last_24h"), spring, WARSAW).start).toBe(spring - DAY_MS);
    const short = windowOf(preset("yesterday"), spring, WARSAW);
    expect(short).toEqual({ start: at("2026-03-28T23:00:00Z"), end: at("2026-03-29T22:00:00Z"), live: false });
    expect(short.end - short.start).toBe(23 * HOUR_MS);
    expect(windowOf(preset("today"), spring, WARSAW).start).toBe(at("2026-03-29T22:00:00Z"));
    expect(windowOf(preset("days_7"), spring, WARSAW).start).toBe(at("2026-03-23T23:00:00Z"));
    const autumn = at("2026-10-26T10:00:00Z"); // the day after the clocks went back
    const long = windowOf(preset("yesterday"), autumn, WARSAW);
    expect(long).toEqual({ start: at("2026-10-24T22:00:00Z"), end: at("2026-10-25T23:00:00Z"), live: false });
    expect(long.end - long.start).toBe(25 * HOUR_MS);
  });

  it("starts a day where the clocks skip its midnight at the moment they land on", () => {
    const now = at("2026-03-08T17:00:00Z"); // 13:00 in Havana, whose clocks skipped midnight
    expect(windowOf(preset("today"), now, "America/Havana").start).toBe(at("2026-03-08T05:00:00Z"));
    expect(windowOf(preset("yesterday"), now, "America/Havana")).toEqual({
      start: at("2026-03-07T05:00:00Z"),
      end: at("2026-03-08T05:00:00Z"),
      live: false,
    });
  });
});

describe("the days one can pick", () => {
  it("are today and the seven days before it, each where the one before ends", () => {
    const now = at("2026-10-27T10:00:00Z");
    const days = pickableDays(now, WARSAW);
    expect(days).toHaveLength(RANGE_DAYS);
    expect(days.map((day) => day.date)).toEqual([
      "2026-10-20",
      "2026-10-21",
      "2026-10-22",
      "2026-10-23",
      "2026-10-24",
      "2026-10-25",
      "2026-10-26",
      "2026-10-27",
    ]);
    for (let k = 1; k < days.length; k += 1) expect(days[k].start).toBe(days[k - 1].end);
    expect(days[5].end - days[5].start).toBe(25 * HOUR_MS); // the clocks went back that night
    expect(days[7]).toEqual({ date: "2026-10-27", start: at("2026-10-26T23:00:00Z"), end: at("2026-10-27T23:00:00Z") });
  });
});

describe("the Journal's ranges (the owner's decision 1 of 2026-12-07)", () => {
  const now = at("2026-12-05T10:00:00Z");

  it("are the same presets and 14 days, as only the journal keeps that much", () => {
    expect(JOURNAL_DAYS).toBe(14);
    expect(JOURNAL_PRESETS).toEqual([...PRESETS, "days_14"]);
  });

  it("reach 14 days back: today and the 13 days before", () => {
    const days = pickableDays(now, "UTC", JOURNAL_DAYS);
    expect(days).toHaveLength(JOURNAL_DAYS);
    expect([days[0].date, days[13].date]).toEqual(["2026-11-22", "2026-12-05"]);
    expect(windowOf(preset("days_14"), now, "UTC", JOURNAL_DAYS)).toEqual({ start: at("2026-11-22T00:00:00Z"), end: now, live: true });
    expect(ownRange("2026-11-01", "2026-11-23", now, "UTC", JOURNAL_DAYS)).toEqual({ kind: "days", from: "2026-11-22", to: "2026-11-23" });
    expect(windowOf({ kind: "days", from: "2026-11-22", to: "2026-11-23" }, now, "UTC", JOURNAL_DAYS)).toEqual({
      start: at("2026-11-22T00:00:00Z"),
      end: at("2026-11-24T00:00:00Z"),
      live: false,
    });
  });

  it("keep within the history where it is shorter: 14 days are the 8 the plugin keeps", () => {
    expect(windowOf(preset("days_14"), now, "UTC")).toEqual({ start: at("2026-11-28T00:00:00Z"), end: now, live: true });
  });
});

describe("a range of one's own", () => {
  const now = at("2026-12-05T10:00:00Z");

  it("takes the days in either order, within the days one can pick", () => {
    expect(ownRange("2026-12-03", "2026-12-01", now, "UTC")).toEqual({ kind: "days", from: "2026-12-01", to: "2026-12-03" });
    expect(ownRange("2026-11-20", "2026-12-09", now, "UTC")).toEqual({ kind: "days", from: "2026-11-28", to: "2026-12-05" });
  });

  it("ends now where it holds today, else at the midnight after its last day", () => {
    expect(windowOf({ kind: "days", from: "2026-11-28", to: "2026-12-05" }, now, "UTC")).toEqual({
      start: at("2026-11-28T00:00:00Z"),
      end: now,
      live: true,
    });
    expect(windowOf({ kind: "days", from: "2026-12-01", to: "2026-12-04" }, now, "UTC")).toEqual({
      start: at("2026-12-01T00:00:00Z"),
      end: at("2026-12-05T00:00:00Z"),
      live: false,
    });
  });

  it("never reaches further back than the history, though a night of 25 h puts its first day partly out", () => {
    const late = at("2026-10-31T22:30:00Z"); // 23:30 in Warsaw, a week after the clocks went back
    const window = windowOf({ kind: "days", from: "2026-10-24", to: "2026-10-31" }, late, WARSAW);
    expect(pickableDays(late, WARSAW)[0].start).toBe(at("2026-10-23T22:00:00Z"));
    expect(window).toEqual({ start: late - RANGE_DAYS * DAY_MS, end: late, live: true });
  });

  it("kept while the page stays open, slides into the days one can pick as they pass", () => {
    const old: Range = { kind: "days", from: "2026-01-01", to: "2026-01-02" };
    const first = pickableDays(now, "UTC")[0];
    expect(windowOf(old, now, "UTC")).toEqual({ start: first.start, end: first.end, live: false });
  });
});

describe("every window", () => {
  it("ends at now at the latest and starts within the history", () => {
    const ranges: Range[] = [
      ...PRESETS.map(preset),
      { kind: "days", from: "2026-03-22", to: "2026-03-30" },
      { kind: "days", from: "2026-03-29", to: "2026-03-29" },
    ];
    for (let hour = 0; hour < 48; hour += 1) {
      const now = at("2026-03-28T12:00:00Z") + hour * HOUR_MS + 17 * 60000;
      for (const range of ranges) {
        const window = windowOf(range, now, WARSAW);
        expect(window.end).toBeLessThanOrEqual(now);
        expect(window.start).toBeLessThanOrEqual(window.end);
        expect(window.start).toBeGreaterThanOrEqual(now - RANGE_DAYS * DAY_MS);
        expect(window.live).toBe(window.end === now);
      }
    }
  });
});

describe("what the burns command is asked", () => {
  const now = at("2026-12-05T10:00:00Z");

  it("nothing more for the last 24 h: the monitor's own analysis", () => {
    expect(burnsFields(preset("last_24h"), windowOf(preset("last_24h"), now, "UTC"))).toEqual({});
  });

  it("the window in Unix seconds for any other range", () => {
    expect(burnsFields(preset("today"), windowOf(preset("today"), now, "UTC"))).toEqual({
      start: at("2026-12-05T00:00:00Z") / 1000,
      end: now / 1000,
    });
    const days: Range = { kind: "days", from: "2026-12-01", to: "2026-12-02" };
    expect(burnsFields(days, windowOf(days, now, "UTC"))).toEqual({
      start: at("2026-12-01T00:00:00Z") / 1000,
      end: at("2026-12-03T00:00:00Z") / 1000,
    });
  });

  it("nothing at all for an empty window", () => {
    const midnight = at("2026-12-05T00:00:00Z");
    expect(burnsFields(preset("today"), windowOf(preset("today"), midnight, "UTC"))).toBeNull();
  });
});

describe("the days of a window", () => {
  it("are its local days, each cut to the window", () => {
    const now = at("2026-10-27T10:00:00Z");
    const days = daysIn(windowOf(preset("days_7"), now, WARSAW), WARSAW);
    expect(days.map((day) => day.date)).toEqual([
      "2026-10-21",
      "2026-10-22",
      "2026-10-23",
      "2026-10-24",
      "2026-10-25",
      "2026-10-26",
      "2026-10-27",
    ]);
    expect(days[4].end - days[4].start).toBe(25 * HOUR_MS);
    expect(days[6]).toEqual({ date: "2026-10-27", start: at("2026-10-26T23:00:00Z"), end: now });
    const last24 = daysIn(windowOf(preset("last_24h"), now, WARSAW), WARSAW);
    expect(last24).toEqual([
      { date: "2026-10-26", start: now - DAY_MS, end: at("2026-10-26T23:00:00Z") },
      { date: "2026-10-27", start: at("2026-10-26T23:00:00Z"), end: now },
    ]);
    expect(daysIn({ start: now, end: now, live: true }, WARSAW)).toEqual([]);
  });
});

describe("two ranges", () => {
  it("are the same only with the same preset, or the same days", () => {
    expect(sameRange(preset("today"), preset("today"))).toBe(true);
    expect(sameRange(preset("today"), preset("yesterday"))).toBe(false);
    const days: Range = { kind: "days", from: "2026-12-01", to: "2026-12-02" };
    expect(sameRange(days, { ...days })).toBe(true);
    expect(sameRange(days, { ...days, to: "2026-12-03" })).toBe(false);
    expect(sameRange(days, preset("today"))).toBe(false);
    expect(sameRange(preset("today"), days)).toBe(false);
  });
});

describe("the Burner tab's ranges (I18.4)", () => {
  const now = at("2026-12-05T10:00:00Z");
  const shown = (range: Range) => byDays(range, windowOf(range, now, WARSAW), WARSAW);

  it("draws the burns for a day or less, bars day by day over several days", () => {
    expect(shown(preset("last_24h"))).toBe(false); // two local days, but the monitor's own 24 h
    expect(shown(preset("today"))).toBe(false);
    expect(shown(preset("yesterday"))).toBe(false);
    expect(shown(preset("days_7"))).toBe(true);
    expect(shown(dayRange("2026-12-02"))).toBe(false);
    expect(shown({ kind: "days", from: "2026-12-02", to: "2026-12-03" })).toBe(true);
  });

  it("makes a day picked on the bars a range of that one day", () => {
    expect(dayRange("2026-12-02")).toEqual({ kind: "days", from: "2026-12-02", to: "2026-12-02" });
    const window = windowOf(dayRange("2026-12-02"), now, WARSAW);
    expect(window).toEqual({ start: at("2026-12-01T23:00:00Z"), end: at("2026-12-02T23:00:00Z"), live: false });
  });
});

