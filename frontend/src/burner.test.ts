import { describe, expect, it } from "vitest";
import {
  CUT_EDGE_S,
  FULL_BURNS_NEEDED,
  cutCauses,
  dayFigures,
  histogram,
  minutesOf,
  recentBurns,
  tileBasis,
  tooFewBurns,
  veryShortShare,
  type BurnInfo,
} from "./burner";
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

describe("what the tiles count (the owner's decision 2 of 2026-12-07)", () => {
  const cut = (start: number, minutes: number, seen: Partial<BurnInfo>): BurnInfo => ({ ...burn(start, minutes), ...seen });

  it("counts the monitor's own burns as it does: heating starts seen, complete heating burns", () => {
    const burns = [
      burn(1000, 12), // complete
      cut(0, 8, { start_seen: false }), // running as the time shown began: no start, no length
      cut(80000, 9, { end_seen: false }), // still running: a start, no length
      burn(5000, 4, "dhw"), // hot water: not a heating burn
      burn(9000, 6, "unknown"),
    ];
    expect(tileBasis({ at: 86400, burns }, 5)).toEqual({ starts: 2, complete: 1, shown: 5 });
  });

  it("takes the plugin's own counts for a window it worked out", () => {
    const heating = { starts: 3, complete_burns: 1, short_burns: 0, very_short_burns: 0, burn_s: 600 };
    expect(tileBasis({ at: 86400, burns: [burn(0, 10)], heating }, 3)).toEqual({ starts: 3, complete: 1, shown: 3 });
  });

  it("counts none without a burn", () => {
    expect(tileBasis({ at: 86400, burns: [] }, 0)).toEqual({ starts: 0, complete: 0, shown: 0 });
  });

  it("gives the lengths of complete heating burns only, as the tiles do, and counts the cut ones apart", () => {
    // Three heating burns cut by the time shown — each under 3 min of it — and none complete: the
    // tiles say "—", and the lengths must not say "3 short" beside them (the owner, 2026-12-07).
    const cutOnly = [cut(0, 2, { start_seen: false }), cut(500, 1, { start_seen: false, end_seen: false }), cut(80000, 2, { end_seen: false })];
    expect(histogram(cutOnly, 5).every((b) => b.count === 0)).toBe(true);
    expect(cutCauses(cutOnly, 0, 86400)).toEqual({ window: 1, gap: 2 });
    expect(tileBasis({ at: 86400, burns: cutOnly }, 3).complete).toBe(0);
    // Complete burns counted, cut ones and other kinds not; a cut hot-water burn is not a heating one.
    const mixed = [...cutOnly, burn(1000, 2), burn(2000, 12), cut(3000, 1, { kind: "dhw", end_seen: false }), burn(4000, 1, "unknown")];
    const buckets = histogram(mixed, 5);
    expect(buckets.reduce((n, b) => n + b.count, 0)).toBe(2);
    expect(buckets.filter((b) => b.short).reduce((n, b) => n + b.count, 0)).toBe(1);
    expect(cutCauses(mixed, 0, 86400)).toEqual({ window: 1, gap: 2 });
    expect(cutCauses([], 0, 86400)).toEqual({ window: 0, gap: 0 });
  });

  it("tells a burn cut by the time shown from one cut by a gap in the record (F34)", () => {
    // J4 on qas 26fea48: 8 burns without a length, 7 of them cut by Home Assistant's restarts —
    // the page said all 8 were cut by the time shown. The monitor cuts a burn at its window
    // exactly; an edge not seen anywhere else is a gap, where the flame's state is not known.
    const day = [1000, 1000 + 86400] as const;
    const at = (start: number, minutes: number, seen: Partial<BurnInfo>) => cut(start, minutes, seen);
    const running = at(day[0], 5, { start_seen: false }); // running as the time shown began
    const still = at(day[1] - 300, 5, { end_seen: false }); // still running as it ended
    const afterRestart = at(40000, 4, { start_seen: false }); // burning when Home Assistant came back
    const beforeStop = at(50000, 3, { end_seen: false }); // burning as Home Assistant stopped
    const both = at(60000, 2, { start_seen: false, end_seen: false }); // between two gaps
    const nearEdge = at(day[0] + CUT_EDGE_S, 5, { start_seen: false }); // within the edge
    const pastEdge = at(day[0] + CUT_EDGE_S + 1, 5, { start_seen: false });
    expect(cutCauses([running, still], ...day)).toEqual({ window: 2, gap: 0 });
    expect(cutCauses([afterRestart, beforeStop, both], ...day)).toEqual({ window: 0, gap: 3 });
    expect(cutCauses([nearEdge, pastEdge], ...day)).toEqual({ window: 1, gap: 1 });
    // A burn running as the time began and lost to a gap before it ended: the gap is the cause.
    expect(cutCauses([at(day[0], 5, { start_seen: false, end_seen: false })], ...day)).toEqual({ window: 0, gap: 1 });
    // Hot water and unknown kinds are not heating burns, complete ones have a length.
    const others = [cut(40000, 4, { kind: "dhw", start_seen: false }), cut(40000, 4, { kind: "unknown", end_seen: false }), burn(70000, 9)];
    expect(cutCauses(others, ...day)).toEqual({ window: 0, gap: 0 });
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

describe("too few full burns (I31.1)", () => {
  it("holds back the typical burn and the short burns below 5 complete burns, never the others", () => {
    expect(FULL_BURNS_NEEDED).toBe(5);
    const basis = (complete: number) => ({ starts: 9, complete, shown: 9 });
    expect(tooFewBurns("median_burn", basis(4))).toBe(true);
    expect(tooFewBurns("short_burn_share", basis(0))).toBe(true);
    expect(tooFewBurns("median_burn", basis(5))).toBe(false);
    expect(tooFewBurns("starts_per_hour", basis(0))).toBe(false);
    expect(tooFewBurns("burner_hours", basis(1))).toBe(false);
    // Counts not known yet: nothing held back.
    expect(tooFewBurns("median_burn", null)).toBe(false);
  });
});
