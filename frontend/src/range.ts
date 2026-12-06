// One time range for the Boiler page (docs/en/development/plans/plan-0.2-i18.md, I18.2): a preset
// — the last 24 h, today, yesterday, 7 days — or days of one's own, turned into a window of time.
// Days are Home Assistant's local days, as the plugin counts them (time.ts `homeZone`), a change
// of the clocks included; no range reaches further back than the plugin's history, nor past now.
// The page holds one range while it is open; the Overview and the Burner tab both follow it. Pure;
// times in milliseconds, as `Date.now()` gives them.
import { dateKey, nextMidnight, startOfDay } from "./time";

/** How far back the plugin keeps its history, in days (`HISTORY_DAYS`): no range reaches further. */
export const RANGE_DAYS = 8;
export const DAY_MS = 24 * 3600000;

/** The buttons, in their order; "last_24h" is the default. */
export const PRESETS = ["last_24h", "today", "yesterday", "days_7"] as const;
export type Preset = (typeof PRESETS)[number];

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

/** The days a range of one's own can hold, oldest first: today and the `RANGE_DAYS - 1` before.
 * Today ends at its midnight, though only its part up to now can be shown. */
export function pickableDays(now: number, zone?: string): LocalDay[] {
  const days: LocalDay[] = [];
  let start = startOfDay(now, zone);
  let end = nextMidnight(now, zone);
  for (let k = 0; k < RANGE_DAYS; k += 1) {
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
export function ownRange(a: string, b: string, now: number, zone?: string): Range {
  const days = pickableDays(now, zone);
  const [first, last] = [pickable(a, days).date, pickable(b, days).date].sort();
  return { kind: "days", from: first, to: last };
}

/** The window a range covers at `now`, in `zone` (Home Assistant's): never before the history's
 * first moment, never past now. Today at its very first moment is an empty window. */
export function windowOf(range: Range, now: number, zone?: string): TimeWindow {
  const days = pickableDays(now, zone);
  const today = days[days.length - 1];
  if (range.kind === "days") {
    const [from, to] = [pickable(range.from, days), pickable(range.to, days)].sort((x, y) => x.start - y.start);
    const live = to === today;
    return { start: Math.max(from.start, now - RANGE_DAYS * DAY_MS), end: live ? now : to.end, live };
  }
  switch (range.preset) {
    case "today":
      return { start: today.start, end: now, live: true };
    case "yesterday": {
      const yesterday = days[days.length - 2];
      return { start: yesterday.start, end: yesterday.end, live: false };
    }
    case "days_7":
      return { start: days[days.length - 7].start, end: now, live: true };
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
