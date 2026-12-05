import { describe, expect, it } from "vitest";
import { dayFigures, histogram, minutesOf, recentBurns, veryShortShare, type BurnInfo } from "./burner";
import { daysIn } from "./range";

const burn = (start: number, minutes: number, kind: BurnInfo["kind"] = "ch"): BurnInfo => ({
  start, end: start + minutes * 60, kind, start_seen: true, end_seen: true,
});

describe("the burns", () => {
  it("keeps the last day's, oldest first", () => {
    const burns = [burn(90000, 10), burn(1000, 10), burn(50000, 5)];
    expect(recentBurns(burns, 100000, 86400).map((b) => b.start)).toEqual([50000, 90000]);
  });

  it("counts heating burns by length, the short ones marked", () => {
    const burns = [burn(0, 3), burn(0, 7), burn(0, 9.9), burn(0, 12), burn(0, 50), burn(0, 4, "dhw"), burn(0, 2, "unknown")];
    const buckets = histogram(burns, 10);
    expect(buckets.map((b) => [b.from, b.count, b.short])).toEqual([
      [0, 1, true], [5, 2, true], [10, 1, false], [15, 0, false], [20, 0, false], [30, 0, false], [45, 1, false],
    ]);
    expect(buckets[buckets.length - 1].to).toBe(Number.POSITIVE_INFINITY);
  });

  it("makes the monitor's short-burn length an edge", () => {
    const buckets = histogram([burn(0, 6), burn(0, 8)], 7);
    expect(buckets.map((b) => [b.from, b.to, b.count, b.short]).slice(0, 4)).toEqual([
      [0, 5, 0, true], [5, 7, 1, true], [7, 10, 1, false], [10, 15, 0, false],
    ]);
  });

  it("gives a burn's minutes, at least one", () => {
    expect(minutesOf(burn(0, 0.2))).toBe(1);
    expect(minutesOf(burn(0, 22.4))).toBe(22);
  });
});

describe("the share under 3 minutes (I13.5)", () => {
  const sensor = (attributes: Record<string, unknown>) => ({
    entity_id: "sensor.short",
    state: "40",
    attributes,
    last_changed: "",
    last_updated: "",
  });
  it("is read from the short burns' sensor", () => {
    expect(veryShortShare(sensor({ under_3_min: 12.5 }))).toBe(12.5);
  });
  it("is none where the sensor gives none", () => {
    expect(veryShortShare(undefined)).toBeNull();
    expect(veryShortShare(sensor({ under_3_min: null }))).toBeNull();
    expect(veryShortShare(sensor({}))).toBeNull();
  });
});

describe("the days of several (I18.4)", () => {
  const at = (iso: string) => Date.parse(iso);
  const window = { start: at("2026-12-02T00:00:00Z"), end: at("2026-12-05T10:00:00Z"), live: true };
  const days = daysIn(window, "UTC");
  const stored = (iso: string, starts: number, short: number, burnS: number) => ({
    start: at(iso) / 1000, end: at(iso) / 1000 + 86400, starts, short_burns: short, burn_s: burnS,
  });

  it("takes each past day from its summary, by its date, and today from its burns so far", () => {
    const figures = dayFigures(
      days,
      // Oldest first as the plugin answers; one day the plugin kept no summary of.
      [stored("2026-12-01T00:00:00Z", 99, 9, 9999), stored("2026-12-02T00:00:00Z", 24, 6, 24 * 900), stored("2026-12-04T00:00:00Z", 0, 0, 0)],
      { at: 0, burns: [], heating: { starts: 5, complete_burns: 4, short_burns: 1, very_short_burns: 0, burn_s: 3000 } },
      "2026-12-05",
      "UTC",
    );
    expect(figures).toEqual([
      { date: "2026-12-02", start: at("2026-12-02T00:00:00Z"), today: false, starts: 24, short: 6, meanMin: 15 },
      { date: "2026-12-03", start: at("2026-12-03T00:00:00Z"), today: false, starts: null, short: null, meanMin: null },
      // No start: no mean burn.
      { date: "2026-12-04", start: at("2026-12-04T00:00:00Z"), today: false, starts: 0, short: 0, meanMin: null },
      { date: "2026-12-05", start: at("2026-12-05T00:00:00Z"), today: true, starts: 5, short: 1, meanMin: 10 },
    ]);
  });

  it("knows nothing of today before its burns are read", () => {
    const figures = dayFigures(days, [], null, "2026-12-05", "UTC");
    expect(figures.at(-1)).toMatchObject({ today: true, starts: null, short: null, meanMin: null });
  });
});

