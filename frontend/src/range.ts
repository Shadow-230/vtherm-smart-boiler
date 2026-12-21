// One time range for the Boiler page (docs/en/development/plans/plan-i18-time-ranges.md, I18.2): a preset
// — the last 24 h, today, yesterday, 7 days — or days of one's own, turned into a window of time.
// Days are Home Assistant's local days, as the plugin counts them (time.ts `homeZone`), a change
// of the clocks included; no range reaches further back than the plugin's history, nor past now.
// The page holds one range while it is open; the Overview and the Burner tab both follow it. The
// Journal picks its own with the same picker, and 14 days besides, as only the journal keeps that
// much (plan-u-dashboard-ui.md, the owner's decision 1). Pure; times in milliseconds, as
// `Date.now()` gives them.
import { dateKey, nextMidnight, startOfDay } from "./time";

/** How far back the plugin keeps its history, in days (`HISTORY_DAYS`): no range reaches further. */
export const RANGE_DAYS = 8;
/** How far back the plugin keeps its journal, in days (`JOURNAL_DAYS`): the Journal's ranges. */
export const JOURNAL_DAYS = 14;
export const DAY_MS = 24 * 3600000;

/** Every preset a picker offers; "last_24h" is the default. */
export type Preset = "last_24h" | "today" | "yesterday" | "days_7" | "days_14";
/** The Overview's and the Burner tab's buttons, in their order. */
export const PRESETS = ["last_24h", "today", "yesterday", "days_7"] as const satisfies readonly Preset[];
/** The Journal's: the same, then 14 days. */
export const JOURNAL_PRESETS = [...PRESETS, "days_14"] as const satisfies readonly Preset[];

/** A preset, or the days from `from` to `to`, both included — dates "YYYY-MM-DD" in Home
 * Assistant's zone (`dateKey`). */
export type Range = { kind: "preset"; preset: Preset } | { kind: "days"; from: string; to: string };

export const DEFAULT_RANGE: Range = { kind: "preset", preset: "last_24h" };

/** The codes the `burns` command refuses a window with (I18.1): it ends before it starts, it is
 * longer than the history, it lies outside it. The page tells each in its own words. */
export const RANGE_REFUSALS = ["window_reversed", "window_too_long", "window_outside"] as const;

/** A window of time, `[start, end)`. `live`: it ends now, so it moves on with the clock. */
export interface TimeWindow {
  start: number;
  end: number;
  live: boolean;
}

/** A local day: its date and its `[start, end)` — 23 or 25 hours long at a change of the clocks. */
export interface LocalDay {
  date: string;
  start: number;
  end: number;
}

/** The days a range of one's own can hold, oldest first: today and the `keep - 1` before — the
 * history's `RANGE_DAYS` unless told otherwise. Today ends at its midnight, though only its part
 * up to now can be shown. */
export function pickableDays(now: number, zone?: string, keep: number = RANGE_DAYS): LocalDay[] {
  const days: LocalDay[] = [];
  let start = startOfDay(now, zone);
  let end = nextMidnight(now, zone);
  for (let k = 0; k < keep; k += 1) {
    days.unshift({ date: dateKey(start, zone), start, end });
    end = start;
    start = startOfDay(start - 1, zone);
  }
  return days;
}

/** A date put within the pickable days: the first one for an earlier date, today for a later. */
function pickable(date: string, days: LocalDay[]): LocalDay {
  return days.find((day) => day.date === date) ?? (date < days[0].date ? days[0] : days[days.length - 1]);
}

/** A range of one's own from two dates picked in either order, kept within the pickable days. */
export function ownRange(a: string, b: string, now: number, zone?: string, keep: number = RANGE_DAYS): Range {
  const days = pickableDays(now, zone, keep);
  const [first, last] = [pickable(a, days).date, pickable(b, days).date].sort();
  return { kind: "days", from: first, to: last };
}

/** The window a range covers at `now`, in `zone` (Home Assistant's): never before the first
 * moment of what is kept — the history's `RANGE_DAYS` unless told otherwise —, never past now.
 * Today at its very first moment is an empty window. */
export function windowOf(range: Range, now: number, zone?: string, keep: number = RANGE_DAYS): TimeWindow {
  const days = pickableDays(now, zone, keep);
  const today = days[days.length - 1];
  /** The day `count - 1` days before today, or the first one kept. */
  const back = (count: number) => days[Math.max(0, days.length - count)];
  if (range.kind === "days") {
    const [from, to] = [pickable(range.from, days), pickable(range.to, days)].sort((x, y) => x.start - y.start);
    const live = to === today;
    return { start: Math.max(from.start, now - keep * DAY_MS), end: live ? now : to.end, live };
  }
  switch (range.preset) {
    case "today":
      return { start: today.start, end: now, live: true };
    case "yesterday": {
      const yesterday = days[days.length - 2];
      return { start: yesterday.start, end: yesterday.end, live: false };
    }
    case "days_7":
      return { start: back(7).start, end: now, live: true };
    case "days_14":
      return { start: back(14).start, end: now, live: true };
    default:
      return { start: now - DAY_MS, end: now, live: true };
  }
}

/** Whether two ranges are the same. */
export function sameRange(a: Range, b: Range): boolean {
  if (a.kind === "preset") return b.kind === "preset" && a.preset === b.preset;
  return b.kind === "days" && a.from === b.from && a.to === b.to;
}

/** The fields the `vtherm_smart_boiler/burns` command takes for a window, in Unix seconds: none
 * for the last 24 h — the monitor's own analysis, as the sensors show it — and `null` for an
 * empty window, which holds no burns and is not asked for. */
export function burnsFields(range: Range, window: TimeWindow): { start: number; end: number } | Record<string, never> | null {
  if (window.end <= window.start) return null;
  if (range.kind === "preset" && range.preset === "last_24h") return {};
  return { start: window.start / 1000, end: window.end / 1000 };
}

/** The local days a window spans, in order, each cut to the window: bars day by day. */
export function daysIn(window: TimeWindow, zone?: string): LocalDay[] {
  const days: LocalDay[] = [];
  for (let start = window.start; start < window.end; ) {
    const end = Math.min(nextMidnight(start, zone), window.end);
    days.push({ date: dateKey(start, zone), start, end });
    start = end;
  }
  return days;
}

/** The range of one day: picked on a bar of the Burner tab's days (I18.4). */
export function dayRange(date: string): Range {
  return { kind: "days", from: date, to: date };
}

/** Whether a range is drawn day by day on the Burner tab (I18.4): a range over several local
 * days. The last 24 h are not: they are the monitor's own analysis, as the sensors show it. */
export function byDays(range: Range, window: TimeWindow, zone?: string): boolean {
  if (range.kind === "preset" && range.preset === "last_24h") return false;
  return daysIn(window, zone).length > 1;
}
