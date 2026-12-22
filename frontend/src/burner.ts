// The burner tab's arithmetic (docs/en/development/plans/plan-i10-boiler-page.md, I10.5): the burns are
// the monitor's own, as its last analysis classified them (vtherm_smart_boiler/burns); this only
// sorts them for drawing. Pure.
import type { StoredDay } from "./analyses";
import { dateKey } from "./time";
import type { LocalDay } from "./range";
import type { HassEntity } from "./types";

export type BurnKind = "ch" | "dhw" | "unknown";

export interface BurnInfo {
  start: number; // s
  end: number; // s
  kind: BurnKind;
  start_seen: boolean;
  end_seen: boolean;
}

/** A Burner tab tile for a window, as its sensor computes it for the last 24 h (I18.1). */
export interface WindowMetric {
  value: number | null;
  unit: string;
  attributes: Record<string, number | null>;
}

/** The `burns` command's answer: the monitor's last analysis, or (I18.1) the window asked for,
 * worked out at `at` — then with the window used, cut to the history and to now, its heating
 * burns counted as a day's summary counts them, and the tiles by their sensors' keys. */
export interface BurnsAnswer {
  at: number | null;
  burns: BurnInfo[];
  start?: number; // s
  end?: number; // s
  heating?: {
    starts: number;
    complete_burns: number;
    short_burns: number;
    very_short_burns: number;
    burn_s: number;
  };
  metrics?: Record<string, WindowMetric>;
}

export interface Bucket {
  from: number; // minutes
  to: number; // minutes; Infinity for the last
  count: number;
  /** Shorter than the monitor's short-burn length. */
  short: boolean;
}

const EDGES = [0, 5, 10, 15, 20, 30, 45];

/** The burns within the last `windowS` seconds before `now`, oldest first. */
export function recentBurns(burns: BurnInfo[], now: number, windowS: number): BurnInfo[] {
  return burns
    .filter((burn) => burn.end > now - windowS && burn.start <= now)
    .sort((a, b) => a.start - b.start);
}

/** I13.5: the share of heating burns under 3 minutes (%), as the short burns' sensor gives it
 * beside its own; `null` where it gives none. */
export function veryShortShare(entity: HassEntity | undefined): number | null {
  const value = entity?.attributes.under_3_min;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** A burn with both its ends seen: the only kind with a true length. One running as the time
 * shown began, or still running, is cut by it (the owner's decision 2 of 2026-12-07). */
export function complete(burn: BurnInfo): boolean {
  return burn.start_seen && burn.end_seen;
}

/** How near the time shown's start or end a burn's unseen edge is the time's own cut, s: the
 * monitor cuts a burn at its window exactly (``core.cycles.find_burns``). */
export const CUT_EDGE_S = 60;

/** Why the heating burns without a true length have none — each drawn on the timeline and left out
 * of the lengths: cut by the time shown (running as it began, or still running as it ended), or by
 * a gap in the boiler's record in between, where the flame's state is not known — as while Home
 * Assistant restarts (J4 on qas 26fea48, F34: 7 of 8 were, and the page said all 8 were cut by the
 * time shown). ``from`` and ``to``: the window the burns were found in, s. */
export function cutCauses(burns: BurnInfo[], from: number, to: number): { window: number; gap: number } {
  let window = 0;
  let gap = 0;
  for (const burn of burns) {
    if (burn.kind !== "ch" || complete(burn)) continue;
    const byGap = (!burn.start_seen && burn.start > from + CUT_EDGE_S) || (!burn.end_seen && burn.end < to - CUT_EDGE_S);
    if (byGap) gap += 1;
    else window += 1;
  }
  return { window, gap };
}

/** How long the complete heating burns lasted, in buckets of minutes; the monitor's short-burn
 * length always an edge, so a bucket is short or not. Hot water and burns of unknown kind are
 * left out, as the monitor counts heating burns apart; so is a burn cut by the time shown, whose
 * part in it would pass for a short burn — the tiles leave it out too, and the two must agree
 * (the owner, 2026-12-07: "Short burns —" beside "3 short"). */
export function histogram(burns: BurnInfo[], shortMin: number): Bucket[] {
  const edges = [...new Set([...EDGES, shortMin])].filter((e) => e >= 0).sort((a, b) => a - b);
  const buckets: Bucket[] = edges.map((from, i) => ({
    from,
    to: i + 1 < edges.length ? edges[i + 1] : Number.POSITIVE_INFINITY,
    count: 0,
    short: from < shortMin,
  }));
  for (const burn of burns) {
    if (burn.kind !== "ch" || !complete(burn)) continue;
    const minutes = (burn.end - burn.start) / 60;
    const bucket = buckets.find((b) => minutes >= b.from && minutes < b.to);
    if (bucket) bucket.count += 1;
  }
  return buckets;
}

/** What the Burner tab's tiles count (the owner's decision 2 of 2026-12-07): the heating starts
 * seen and the complete heating burns — a burn cut by the time shown has no true length, so the
 * typical and short burns leave it out —, beside the burns shown, of every kind. */
export interface TileBasis {
  starts: number;
  complete: number;
  shown: number;
}

/** I31.1 (the owner, 2026-12-11): below this many complete heating burns the typical burn and
 * the share of short burns rest on too few to say anything — one burn would read "100 %". The
 * tiles say so instead of a figure; the sensors keep theirs. */
export const FULL_BURNS_NEEDED = 5;

/** The tiles worked out from the complete heating burns alone. */
export const FROM_FULL_BURNS = new Set(["median_burn", "short_burn_share"]);

/** Whether a tile of `key` rests on too few complete burns to show its figure, the counts
 * known; never before they are. */
export function tooFewBurns(key: string, basis: TileBasis | null): boolean {
  return basis != null && FROM_FULL_BURNS.has(key) && basis.complete < FULL_BURNS_NEEDED;
}

/** The plugin's own counts for a window it worked out; for the monitor's last analysis, counted
 * from its burns as the monitor counts them — each found within its window, so a burn running as
 * the window began has no start seen. */
export function tileBasis(answer: BurnsAnswer, shown: number): TileBasis {
  if (answer.heating) return { starts: answer.heating.starts, complete: answer.heating.complete_burns, shown };
  const heating = answer.burns.filter((burn) => burn.kind === "ch");
  return {
    starts: heating.filter((burn) => burn.start_seen).length,
    complete: heating.filter(complete).length,
    shown,
  };
}

/** I22.8: of the burns the timeline shows, how many began before the time shown (`from`, s) —
 * drawn from its start, counted among the burns shown, but not a start of it. The sentence under
 * the tiles says so, as it says the burns shown are of every kind. */
export function begunBefore(burns: BurnInfo[], from: number): number {
  return burns.filter((burn) => burn.start < from).length;
}

/** Minutes, rounded, at least one. */
export function minutesOf(burn: BurnInfo): number {
  return Math.max(1, Math.round((burn.end - burn.start) / 60));
}

/** A day of the Burner tab's bars (I18.4): its heating starts, its short burns and its mean burn
 * (minutes) — `null` each where the plugin kept no summary of that day. */
export interface DayFigures {
  date: string;
  start: number; // ms
  /** Today, so far: from the window's burns, not a day's summary. */
  today: boolean;
  starts: number | null;
  short: number | null;
  meanMin: number | null;
}

/** The figures of each day of a window, from the plugin's day summaries — found by their date in
 * Home Assistant's zone —, and today's, so far, from the `burns` command's answer for it. The
 * mean burn is the heating burn time over the starts, as the diagnosis reckons it. */
export function dayFigures(
  days: LocalDay[],
  stored: StoredDay[],
  today: BurnsAnswer | null,
  todayDate: string,
  zone?: string,
): DayFigures[] {
  const byDate = new Map(stored.map((day) => [dateKey(day.start * 1000, zone), day]));
  return days.map((day) => {
    const isToday = day.date === todayDate;
    const counts = isToday ? today?.heating : byDate.get(day.date);
    const starts = counts?.starts ?? null;
    const burnS = counts?.burn_s ?? null;
    return {
      date: day.date,
      start: day.start,
      today: isToday,
      starts,
      short: counts?.short_burns ?? null,
      meanMin: starts && burnS != null ? burnS / starts / 60 : null,
    };
  });
}

